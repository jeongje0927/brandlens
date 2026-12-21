"""
BrandLens — AI 검색 브랜드 진단 & 경쟁 인텔리전스 대시보드
=============================================================
GenRank.com API v2 (https://www.genrank.com/api/v2) 를 서버에서만 호출하는
Flask 애플리케이션. API 키는 절대 코드/프론트엔드에 들어가지 않으며
서버 환경변수 GENRANK_API_KEY 에서만 읽는다.

로컬 실행:
    GENRANK_API_KEY=... python3 app.py      (기본 http://127.0.0.1:8000)

Vercel 배포:
    api/index.py 가 이 파일의 Flask `app` 을 그대로 노출한다.
"""
from __future__ import annotations

import math
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from urllib.parse import quote, urlencode

import requests
from flask import Flask, jsonify, request, send_from_directory

# --------------------------------------------------------------------------
# 설정 (키는 환경변수에서만)
# --------------------------------------------------------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(APP_DIR, "public")
GENRANK_BASE = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")
CACHE_TTL = int(os.environ.get("GENRANK_CACHE_TTL", "600"))          # 일반 응답 캐시 (초)
CACHE_TTL_LONG = int(os.environ.get("GENRANK_CACHE_TTL_LONG", "3600"))  # 카테고리 목록 등 (초)
UPSTREAM_TIMEOUT = float(os.environ.get("GENRANK_TIMEOUT", "15"))
LANGS = ("ko", "en")
CATEGORY_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,80}$")
MAX_COMPETITORS = 3

# 진단 예시로 쓰는 카테고리 (GenRank 인덱스의 실제 leaf key)
PRESET_CATEGORY_KEYS = [
    "products-food-coffee",
    "products-beauty-skincare",
    "products-home-appliances-major",
    "services-fitness-gyms",
    "services-financial-creditcards",
    "products-fashion-activewear",
    "services-beauty-hair",
    "products-baby-diapering",
]

app = Flask(__name__, static_folder=None)
app.config["JSON_AS_ASCII"] = False
try:  # Flask 2.3+
    app.json.ensure_ascii = False
except Exception:  # pragma: no cover
    pass

# --------------------------------------------------------------------------
# 오류 타입
# --------------------------------------------------------------------------
class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, retry_after=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after


@app.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"error": err.message, "code": err.code}
    if err.retry_after is not None:
        payload["retry_after"] = err.retry_after
    resp = jsonify(payload)
    resp.status_code = err.status
    if err.retry_after is not None:
        resp.headers["Retry-After"] = str(err.retry_after)
    return resp


def _debug_info():
    import os as _os
    return {
        "request_path": request.path,
        "script_root": request.script_root,
        "url_rule": str(request.url_rule),
        "path_info": request.environ.get("PATH_INFO"),
        "script_name": request.environ.get("SCRIPT_NAME"),
        "raw_uri": request.environ.get("RAW_URI"),
        "request_uri": request.environ.get("REQUEST_URI"),
        "x_headers": {k: v for k, v in request.headers.items() if k.lower().startswith("x-")},
        "app_dir": APP_DIR,
        "app_dir_list": sorted(_os.listdir(APP_DIR))[:30],
        "public_dir": PUBLIC_DIR,
        "public_exists": _os.path.isdir(PUBLIC_DIR),
        "public_files": sorted(_os.listdir(PUBLIC_DIR))[:20] if _os.path.isdir(PUBLIC_DIR) else None,
    }


@app.errorhandler(404)
def _handle_404(_err):
    if "__debug" in request.args:
        return jsonify(_debug_info())
    if request.path.startswith("/api/"):
        return jsonify({"error": "알 수 없는 API 경로입니다.", "code": "NOT_FOUND"}), 404
    return send_from_directory(PUBLIC_DIR, "index.html")


@app.errorhandler(500)
def _handle_500(_err):
    return jsonify({"error": "서버 내부 오류가 발생했습니다.", "code": "INTERNAL_ERROR"}), 500


# --------------------------------------------------------------------------
# GenRank.com API 클라이언트 (서버 전용, ETag + TTL 캐시)
# --------------------------------------------------------------------------
_cache_lock = threading.Lock()
_cache: dict[str, dict] = {}


def _api_key() -> str:
    # 키는 오직 서버 환경변수에서만 읽는다. 절대 반환/로깅하지 않는다.
    return (os.environ.get("GENRANK_API_KEY") or "").strip()


def _prune_cache_locked():
    now = time.time()
    for k in [k for k, v in _cache.items() if v["expires"] <= now]:
        _cache.pop(k, None)
    if len(_cache) > 700:
        # 오래된 것부터 절반 제거
        for k, _ in sorted(_cache.items(), key=lambda kv: kv[1]["expires"])[: len(_cache) // 2]:
            _cache.pop(k, None)


def _cache_store(key: str, data, etag, ttl: int):
    with _cache_lock:
        _cache[key] = {"expires": time.time() + ttl, "etag": etag, "data": data}
        if len(_cache) > 900:
            _prune_cache_locked()


def genrank_get(path: str, params=None, ttl: int | None = None):
    """GenRank API v2 GET. params 는 dict 또는 (key, value) 튜플 리스트."""
    key = _api_key()
    if not key:
        raise ApiError(
            503,
            "SERVER_KEY_MISSING",
            "서버에 GENRANK_API_KEY 환경변수가 설정되어 있지 않습니다. 서버 환경변수에 API 키를 넣고 다시 시작하세요.",
        )
    if isinstance(params, dict):
        pairs = [(k, v) for k, v in params.items() if v is not None]
    else:
        pairs = [(k, v) for k, v in (params or []) if v is not None]
    ckey = path + "?" + urlencode(pairs)
    now = time.time()
    with _cache_lock:
        cached = _cache.get(ckey)
    if cached and cached["expires"] > now:
        return cached["data"]

    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": "BrandLens/1.0 (GenRank.com contest dev track)",
    }
    if cached and cached.get("etag"):
        headers["If-None-Match"] = cached["etag"]

    try:
        resp = requests.get(f"{GENRANK_BASE}/{path}", params=pairs, headers=headers, timeout=UPSTREAM_TIMEOUT)
    except requests.RequestException as exc:
        if cached:
            return cached["data"]
        raise ApiError(502, "UPSTREAM_UNREACHABLE", f"GenRank.com API에 연결하지 못했습니다 ({type(exc).__name__}).")

    if resp.status_code == 304 and cached:
        with _cache_lock:
            cached["expires"] = time.time() + (ttl or CACHE_TTL)
        return cached["data"]

    if resp.status_code == 200:
        try:
            data = resp.json()
        except ValueError:
            raise ApiError(502, "BAD_UPSTREAM", "GenRank.com 응답을 해석하지 못했습니다.")
        _cache_store(ckey, data, resp.headers.get("ETag"), ttl or CACHE_TTL)
        return data

    # 오류 응답
    code, message, retry = None, None, None
    try:
        body = resp.json()
        code = body.get("code")
        message = body.get("error")
        retry = body.get("retry_after_seconds")
    except ValueError:
        pass
    if resp.status_code in (301, 302):  # 안전장치 (requests가 보통 자동 추적)
        if cached:
            return cached["data"]
    if resp.status_code in (500, 502, 503, 504) and cached:
        return cached["data"]  # 마지막 성공 응답으로 완만하게 저하
    if retry is None:
        hdr = resp.headers.get("Retry-After")
        if hdr and hdr.isdigit():
            retry = int(hdr)
    code = code or "UPSTREAM_ERROR"
    message = message or f"GenRank.com API 오류 (HTTP {resp.status_code})"
    raise ApiError(resp.status_code, code, message, retry)


# --------------------------------------------------------------------------
# 공통 헬퍼
# --------------------------------------------------------------------------
def _lang(args) -> str:
    lang = (args.get("language") or args.get("lang") or "ko").lower()
    return lang if lang in LANGS else "ko"


def _int(v, default, lo, hi):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def _q(value: str) -> str:
    """URL 경로 세그먼트 인코딩 (슬래시·상위 경로 차단)."""
    value = str(value or "").strip()
    if not value or len(value) > 140 or "/" in value or "\\" in value or ".." in value:
        raise ApiError(400, "VALIDATION_ERROR", "잘못된 식별자입니다.")
    return quote(value, safe="")


def _cat_key(key) -> str:
    key = str(key or "").strip()
    if not CATEGORY_KEY_RE.match(key):
        raise ApiError(400, "VALIDATION_ERROR", "잘못된 카테고리 키입니다.")
    return key


def _name(obj: dict, lang: str) -> str:
    if not obj:
        return ""
    return obj.get("name_ko") if lang == "ko" else (obj.get("name_en") or obj.get("name_ko"))


def _entity_name(entity: dict, lang: str) -> str:
    return entity.get("name") or entity.get("slug") or ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _optional_future(fut):
    """선택적 호출: 401/403/429 은 그대로 올리고, 나머지 오류는 None 으로 저하."""
    try:
        return fut.result()
    except ApiError as e:
        if e.status in (401, 403, 429):
            raise
        return None


# --------------------------------------------------------------------------
# 카테고리 목록 캐시 (검색·예시용, 길게 캐시)
# --------------------------------------------------------------------------
def _categories_all(lang: str):
    data = genrank_get("categories", {"language": lang, "limit": 1000}, ttl=CACHE_TTL_LONG)
    return data.get("categories") or []


def _cat_public(c: dict, lang: str) -> dict:
    return {
        "key": c.get("key"),
        "name": c.get("name_ko") if lang == "ko" else (c.get("name_en") or c.get("name_ko")),
        "name_ko": c.get("name_ko"),
        "name_en": c.get("name_en"),
        "level": c.get("level"),
        "questions": c.get("questions"),
        "brands": c.get("brands"),
        "parent_key": c.get("parent_key"),
        "leaders": [
            {"id": l.get("id"), "slug": l.get("slug"), "name": l.get("name"), "score": l.get("score")}
            for l in (c.get("leaders") or [])
        ],
    }


# --------------------------------------------------------------------------
# API: health / presets / categories / search
# --------------------------------------------------------------------------
def api_health(_args):
    with _cache_lock:
        n = len(_cache)
    return jsonify({
        "ok": True,
        "service": "BrandLens",
        "api_key_configured": bool(_api_key()),
        "upstream": GENRANK_BASE,
        "cache_entries": n,
        "time": _now_iso(),
    })


def api_presets(args):
    lang = _lang(args)
    cats = _categories_all(lang)
    by_key = {c.get("key"): c for c in cats}
    out = []
    for key in PRESET_CATEGORY_KEYS:
        c = by_key.get(key)
        if not c or not c.get("leaders"):
            continue
        leaders = c["leaders"]
        out.append({
            "key": key,
            "name": _name(c, lang),
            "name_ko": c.get("name_ko"),
            "name_en": c.get("name_en"),
            "questions": c.get("questions"),
            "brands": c.get("brands"),
            "brand": leaders[0],
            "leaders": leaders,
        })
    return jsonify({"language": lang, "presets": out})


def api_categories(args):
    lang = _lang(args)
    q = (args.get("q") or "").strip().lower()
    limit = _int(args.get("limit"), 12, 1, 30)
    cats = _categories_all(lang)
    if q:
        scored = []
        for c in cats:
            if (c.get("questions") or 0) <= 0 and (c.get("brands") or 0) <= 0 and c.get("level", 3) == 3:
                pass
            names = " ".join([str(c.get("key") or ""), str(c.get("name_ko") or ""), str(c.get("name_en") or "")]).lower()
            leader_names = " ".join(str(l.get("name") or "") for l in (c.get("leaders") or [])).lower()
            s = 0
            if names.startswith(q):
                s = 100
            elif q in names:
                s = 70
            elif q in leader_names:
                s = 50
            if not s:
                continue
            s += min(int(c.get("questions") or 0), 20)
            scored.append((s, c))
        scored.sort(key=lambda t: (-t[0], -(t[1].get("brands") or 0)))
        items = [_cat_public(c, lang) for _, c in scored[:limit]]
    else:
        cand = [c for c in cats if (c.get("level") == 3 and (c.get("questions") or 0) >= 5)]
        cand.sort(key=lambda c: -(c.get("brands") or 0))
        items = [_cat_public(c, lang) for c in cand[:limit]]
    return jsonify({"language": lang, "query": q, "categories": items})


def api_search(args):
    lang = _lang(args)
    q = (args.get("q") or "").strip()
    if len(q) < 2 or len(q) > 100:
        raise ApiError(400, "VALIDATION_ERROR", "검색어는 2~100글자여야 합니다.")
    limit = _int(args.get("limit"), 8, 1, 20)
    data = genrank_get("entities/search", {"q": q, "language": lang, "limit": limit})
    out = []
    for e in data.get("entities") or []:
        out.append({
            "id": e.get("id"),
            "slug": e.get("slug"),
            "name": e.get("name"),
            "type": e.get("type"),
            "aliases": (e.get("aliases") or [])[:3],
            "categories": [
                {"key": c.get("key"), "name": _name(c, lang), "level": c.get("level")}
                for c in (e.get("categories") or [])[:3]
            ],
            "score_summary": e.get("score_summary") or {},
            "match": e.get("match") or {},
        })
    return jsonify({"language": lang, "query": q, "entities": out})


# --------------------------------------------------------------------------
# 점수 · 진단 계산
# --------------------------------------------------------------------------
GRADES = [(85, "A+"), (75, "A"), (60, "B"), (45, "C"), (30, "D"), (0, "E")]


def _grade(value: float) -> str:
    for threshold, label in GRADES:
        if value >= threshold:
            return label
    return "E"


def _rate(mentions, trials):
    if not trials:
        return 0.0
    return mentions / trials


def _brandlens_score(*, entity_id, rank, total, matrix, active_slugs, detail):
    """BrandLens 자체 진단 지수 (0~100). GenRank.com 공식 지수와 무관한 합성 지표."""
    # 1) 업계 순위 (가중치 0.5): 카테고리 내 순위의 로그 백분위
    if rank and total and total > 1:
        standing = max(0.0, min(100.0, (1.0 - math.log(max(rank, 1)) / math.log(total)) * 100.0))
    elif rank == 1:
        standing = 100.0
    else:
        standing = 0.0

    # 2) 점유율 (가중치 0.3): 매트릭스의 4주 언급률을 카테고리 최고치로 정규화
    presence = None
    brand_row = None
    if matrix:
        for r in matrix.get("rows") or []:
            if r.get("id") == entity_id:
                brand_row = r
                break
        if brand_row is not None:
            rates = [
                _rate(r["total"].get("mentions", 0), r["total"].get("trials", 0))
                for r in (matrix.get("rows") or [])
                if r.get("total")
            ]
            top_rate = max(rates) if rates else 0.0
            br = brand_row.get("total") or {}
            my_rate = _rate(br.get("mentions", 0), br.get("trials", 0))
            presence = min(100.0, (my_rate / top_rate * 100.0) if top_rate > 0 else 0.0)

    # 3) 질문 커버리지 (가중치 0.2): 카테고리 활성 질문 중 이 브랜드가 등장한 비율
    detail_qs = {qq.get("slug"): qq for qq in (detail.get("questions") or [])}
    if active_slugs:
        covered = sum(
            1 for s in active_slugs if s in detail_qs and (detail_qs[s].get("inclusion_rate_4w") or 0) > 0
        )
        coverage = covered / len(active_slugs) * 100.0
    else:
        coverage = 0.0

    if presence is None:
        w_standing, w_coverage, w_presence = 0.6, 0.4, 0.0
        presence = 0.0
    else:
        w_standing, w_presence, w_coverage = 0.5, 0.3, 0.2

    value = standing * w_standing + presence * w_presence + coverage * w_coverage
    value = round(max(0.0, min(100.0, value)), 1)
    return {
        "value": value,
        "grade": _grade(value),
        "weights": {"standing": w_standing, "presence": w_presence, "coverage": w_coverage},
        "breakdown": {
            "standing": {"value": round(standing, 1), "weight": w_standing, "rank": rank, "total": total},
            "presence": {
                "value": round(presence, 1),
                "weight": w_presence,
                "mentions": (brand_row or {}).get("total", {}).get("mentions"),
                "trials": (brand_row or {}).get("total", {}).get("trials"),
            },
            "coverage": {
                "value": round(coverage, 1),
                "weight": w_coverage,
                "covered": sum(
                    1 for s in active_slugs if s in detail_qs and (detail_qs[s].get("inclusion_rate_4w") or 0) > 0
                ) if active_slugs else 0,
                "total": len(active_slugs),
            },
        },
    }


VERDICT_ORDER = {"gap": 0, "behind": 1, "parity": 2, "lead": 3, "dominant": 4, "open": 5}


def _verdict(ours_in: float, rival_in: float, ours_rank, rival_rank) -> str:
    if ours_in <= 0 and rival_in <= 0:
        return "open"
    if ours_in > 0 and rival_in <= 0:
        return "dominant"
    if ours_in <= 0 and rival_in > 0:
        return "gap"
    delta = ours_in - rival_in
    if delta >= 0.08:
        return "lead"
    if delta <= -0.08:
        return "behind"
    # 근소한 차이는 평균 순위로 판정 (낮을수록 좋음)
    if ours_rank and rival_rank:
        if rival_rank - ours_rank >= 1.5:
            return "lead"
        if ours_rank - rival_rank >= 1.5:
            return "behind"
    return "parity"


def _slim_question(q: dict) -> dict:
    if not q:
        return None
    return {
        "inclusion": round(q.get("inclusion_rate_4w") or 0.0, 4),
        "mean_rank": q.get("mean_rank"),
        "status": q.get("status"),
        "models": len(q.get("models") or []),
    }


def _build_questions(cat_questions, details_by_id, brand_id, competitors):
    """질문별 승패 레코드 생성."""
    ent_q = {eid: {qq["slug"]: qq for qq in (d.get("questions") or [])} for eid, d in details_by_id.items()}
    cat_map = {qq["slug"]: qq for qq in (cat_questions or [])}
    active_slugs = [qq["slug"] for qq in (cat_questions or []) if qq.get("status") == "active"]
    retired_slugs = [qq["slug"] for qq in (cat_questions or []) if qq.get("status") == "retired"]

    # 후보 질문: 카테고리 질문 ∪ 엔티티 상세 질문(카테고리 질문이 비었을 때 대비)
    slugs = list(active_slugs)
    if len(slugs) < 3:
        for d in details_by_id.values():
            for qq in d.get("questions") or []:
                if qq["slug"] not in slugs and qq.get("status") == "active":
                    slugs.append(qq["slug"])
    if not slugs:
        slugs = list(retired_slugs)

    records = []
    for slug in slugs[:24]:
        cq = cat_map.get(slug)
        ours_raw = ent_q.get(brand_id, {}).get(slug)
        ours = _slim_question(ours_raw) or {"inclusion": 0.0, "mean_rank": None, "status": cq.get("status") if cq else None, "models": 0}
        if ours_raw is None:
            ours["models"] = 0
        rivals = {}
        for c in competitors:
            rq = ent_q.get(c["id"], {}).get(slug)
            rivals[c["id"]] = _slim_question(rq) or {"inclusion": 0.0, "mean_rank": None, "status": None, "models": 0}

        best_rival = None
        for c in competitors:
            r = rivals[c["id"]]
            if r["inclusion"] > 0 and (best_rival is None or r["inclusion"] > best_rival["inclusion"]
                                       or (r["inclusion"] == best_rival["inclusion"]
                                           and (r["mean_rank"] or 99) < (best_rival["mean_rank"] or 99))):
                best_rival = {"id": c["id"], "name": c["name"], "inclusion": r["inclusion"], "mean_rank": r["mean_rank"]}
        verdict = _verdict(ours["inclusion"], best_rival["inclusion"] if best_rival else 0.0,
                           ours.get("mean_rank"), best_rival.get("mean_rank") if best_rival else None)
        if not competitors:
            verdict = "lead" if (ours["inclusion"] or 0) > 0 else "open"
        text = (cq or {}).get("text") or (ours_raw or {}).get("text") or ""
        records.append({
            "slug": slug,
            "text": text,
            "status": (cq or {}).get("status") or (ours_raw or {}).get("status") or "active",
            "intent": (cq or {}).get("intent"),
            "topic": (cq or {}).get("topic"),
            "weeks_measured": (cq or {}).get("weeks_measured"),
            "category_rank_score": ((cq or {}).get("rank") or {}).get("score"),
            "ours": ours,
            "rivals": {c["id"]: {"inclusion": rivals[c["id"]]["inclusion"], "mean_rank": rivals[c["id"]]["mean_rank"],
                                 "models": rivals[c["id"]]["models"]} for c in competitors},
            "best_rival": best_rival,
            "verdict": verdict,
        })
    records.sort(key=lambda q: (VERDICT_ORDER.get(q["verdict"], 9),
                                -(q["best_rival"]["inclusion"] if q["best_rival"] else 0),
                                -(q["ours"]["inclusion"] or 0)))
    return records


def _build_source_gap(citations, brand_sources, comp_sources):
    """카테고리 인용 도메인 중 우리 브랜드 답변에는 없는 '출처 공백'."""
    ours = {s.get("domain") for s in (brand_sources or [])}
    gaps = []
    for d in (citations or {}).get("domains") or []:
        domain = d.get("domain")
        if not domain or domain in ours or domain == "genrank.com":
            continue
        rivals = []
        for comp_id, comp in comp_sources.items():
            for s in comp.get("sources") or []:
                if s.get("domain") == domain and (s.get("answers") or 0) > 0:
                    rivals.append({"id": comp_id, "name": comp["name"], "answers": s.get("answers"), "questions": s.get("questions")})
        rival_total = sum(r["answers"] or 0 for r in rivals)
        gaps.append({
            "domain": domain,
            "type": d.get("type"),
            "responses": d.get("responses"),
            "questions": d.get("questions"),
            "models": d.get("models"),
            "rivals": sorted(rivals, key=lambda r: -(r["answers"] or 0)),
            "rival_answers": rival_total,
            "top_url": ((d.get("urls") or [{}])[0]) if d.get("urls") else None,
        })
    gaps.sort(key=lambda g: (0 if g["rivals"] else 1, -(g["responses"] or 0), -(g["rival_answers"] or 0)))
    return gaps


def _build_surface_analysis(matrix, brand_id, competitors):
    if not matrix:
        return []
    rows_by_id = {r.get("id"): r for r in matrix.get("rows") or []}
    brand_row = rows_by_id.get(brand_id)
    if not brand_row:
        return []
    out = []
    for idx, s in enumerate(matrix.get("surfaces") or []):
        def cell(row):
            cells = row.get("cells") or []
            if idx < len(cells):
                c = cells[idx]
                return c.get("mentions", 0), c.get("trials", 0)
            return 0, 0
        om, ot = cell(brand_row)
        orate = _rate(om, ot)
        best = None
        for c in competitors:
            row = rows_by_id.get(c["id"])
            if not row:
                continue
            rm, rt = cell(row)
            rrate = _rate(rm, rt)
            if best is None or rrate > best["rate"] or (rrate == best["rate"] and (best["mentions"] == 0 or rm > best["mentions"])):
                best = {"id": c["id"], "name": c["name"], "mentions": rm, "trials": rt, "rate": rrate}
        out.append({
            "model_id": s.get("model_id"),
            "name": s.get("name"),
            "weight": s.get("weight"),
            "ours": {"mentions": om, "trials": ot, "rate": round(orate, 4)},
            "best_rival": ({**best, "rate": round(best["rate"], 4)} if best else None),
            "gap": round(orate - (best["rate"] if best else 0.0), 4),
        })
    return out


def _build_insights(ctx):
    ins = []
    qs = ctx["questions"]
    brand_name = ctx["brand"]["name"]

    gaps = [q for q in qs if q["verdict"] == "gap"]
    for g in gaps[:2]:
        rivals = []
        for c in ctx["competitors"]:
            r = g["rivals"].get(c["id"])
            if r and r["inclusion"] > 0:
                rivals.append({"name": c["name"], "inclusion": r["inclusion"]})
        rivals.sort(key=lambda r: -r["inclusion"])
        ins.append({"code": "gap_question", "priority": 1,
                    "params": {"slug": g["slug"], "question": g["text"], "rivals": rivals[:3]}})

    behind = [q for q in qs if q["verdict"] == "behind"]
    if behind:
        behind.sort(key=lambda q: -((q["best_rival"]["inclusion"] if q["best_rival"] else 0) - q["ours"]["inclusion"]))
        items = []
        for q in behind[:3]:
            items.append({"slug": q["slug"], "question": q["text"],
                          "ours": round(q["ours"]["inclusion"], 4),
                          "rival_name": q["best_rival"]["name"] if q["best_rival"] else "",
                          "rival": round(q["best_rival"]["inclusion"], 4) if q["best_rival"] else 0})
        ins.append({"code": "behind_questions", "priority": 2 if gaps else 1,
                    "params": {"count": len(behind), "items": items}})

    surf = ctx.get("surface_analysis") or []
    if surf:
        worst = min(surf, key=lambda s: s["gap"])
        if worst["gap"] <= -0.03 and worst.get("best_rival") and worst["best_rival"]["mentions"] > 0:
            ins.append({"code": "weak_surface", "priority": 2, "params": {
                "surface": worst["name"], "weight": worst["weight"],
                "ours": worst["ours"], "rival": worst["best_rival"], "gap": worst["gap"]}})
        best = max(surf, key=lambda s: s["gap"])
        if best["gap"] >= 0.03 and best["ours"]["mentions"] > 0 and best.get("best_rival") is not None:
            ins.append({"code": "strong_surface", "priority": 3, "params": {
                "surface": best["name"], "weight": best["weight"],
                "ours": best["ours"], "rival": best["best_rival"], "gap": best["gap"]}})

    gap_srcs = [g for g in ctx.get("source_gap") or [] if g.get("rivals") or (g.get("responses") or 0) >= 3]
    for g in gap_srcs[:2]:
        top = g.get("top_url") or {}
        ins.append({"code": "source_gap", "priority": 2 if g.get("rivals") else 3, "params": {
            "domain": g["domain"], "type": g["type"], "responses": g["responses"], "questions": g["questions"],
            "rivals": g["rivals"][:3],
            "top_title": top.get("title"), "top_url": top.get("url"),
        }})

    types_total = ctx.get("source_types_total") or []
    if types_total and (ctx.get("citations") or {}).get("domains"):
        top_type = next((x for x in types_total if x["type"] != "other" and x["responses"] > 0), types_total[0])
        top_domain = ctx["citations"]["domains"][0]
        ins.append({"code": "source_mix", "priority": 3, "params": {
            "type": top_type["type"], "share_pct": top_type["share_pct"],
            "top_domain": top_domain.get("domain"), "top_responses": top_domain.get("responses")}})

    # 카테고리 순위 변화
    rank_row = ctx.get("brand_rank_row") or {}
    rank, prev = rank_row.get("rank"), rank_row.get("previous_rank")
    if rank and prev:
        delta = prev - rank
        if delta >= 1:
            ins.append({"code": "rank_up", "priority": 3, "params": {"rank": rank, "prev_rank": prev, "delta": delta}})
        elif delta <= -1:
            ins.append({"code": "rank_slip", "priority": 2, "params": {"rank": rank, "prev_rank": prev, "delta": -delta}})

    # 강점 질문
    strong = [q for q in qs if q["verdict"] in ("dominant", "lead") and q["ours"]["inclusion"] > 0]
    if strong:
        strong.sort(key=lambda q: (-q["ours"]["inclusion"], q["ours"]["mean_rank"] or 99))
        sq = strong[0]
        ins.append({"code": "strength_question", "priority": 3, "params": {
            "slug": sq["slug"], "question": sq["text"], "inclusion": round(sq["ours"]["inclusion"], 4),
            "mean_rank": sq["ours"]["mean_rank"]}})

    co = ctx["brand"].get("co_mentions") or []
    if co:
        c = co[0]
        ins.append({"code": "co_mention", "priority": 3, "params": {
            "name": c["name"], "slug": c.get("slug"), "answers": c["answers"],
            "questions": c.get("questions"), "surfaces": c.get("surfaces")}})

    order = {"gap_question": 0, "behind_questions": 1, "weak_surface": 2, "source_gap": 3, "rank_slip": 4,
             "strong_surface": 5, "strength_question": 6, "source_mix": 7, "rank_up": 8, "co_mention": 9}
    ins.sort(key=lambda i: (i["priority"], order.get(i["code"], 99)))
    return ins


# --------------------------------------------------------------------------
# API: diagnosis (핵심 진단 조합)
# --------------------------------------------------------------------------
def api_diagnosis(args):
    lang = _lang(args)
    brand_ref = (args.get("brand") or "").strip()
    if not brand_ref:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    brand_ref = _q(brand_ref)
    cat_arg = (args.get("cat") or "").strip() or None
    if cat_arg:
        cat_arg = _cat_key(cat_arg)
    comps_raw = args.get("competitors")
    explicit_comps = comps_raw is not None and comps_raw.strip() != ""
    if explicit_comps and comps_raw.strip() != "__none__":
        comps_arg = [s.strip() for s in comps_raw.split(",") if s.strip()][:MAX_COMPETITORS]
    else:
        comps_arg = []

    # 1) 브랜드 개요 + 상세
    overview = genrank_get(f"entities/{brand_ref}/overview", {"language": lang})
    detail = genrank_get(f"entities/{brand_ref}", {"language": lang})
    entity = overview.get("entity") or {}
    brand_id = entity.get("id")
    if not brand_id or not detail.get("entity"):
        raise ApiError(404, "NOT_FOUND", "브랜드를 찾을 수 없습니다.")

    # 2) 주요 카테고리 선택
    ranked_cats = overview.get("categories") or []
    if not ranked_cats:
        raise ApiError(404, "NOT_RANKED", "이 브랜드는 아직 어떤 카테고리에서도 순위가 집계되지 않았습니다.")
    if cat_arg:
        primary = next((c for c in ranked_cats if c.get("key") == cat_arg), None)
        if primary is None:
            raise ApiError(400, "VALIDATION_ERROR", "해당 카테고리에서 이 브랜드의 순위가 없습니다.")
    else:
        # 1위 동률이면 규모(전체 브랜드 수)가 큰 카테고리를 대표 카테고리로 선택
        primary = min(ranked_cats, key=lambda c: (c.get("rank") or 10 ** 9, -(c.get("total") or 0)))
    cat_key = _cat_key(primary.get("key"))

    # 3) 경쟁 브랜드 결정 (기본: 카테고리 상위 peer 2개, 부족하면 공언급 순)
    peers = detail.get("peers") or []
    co_mentions = overview.get("co_mentions") or []
    suggestions = []
    seen = {brand_id}
    for p in peers[:8]:
        if p.get("id") in seen:
            continue
        suggestions.append({"id": p["id"], "slug": p.get("slug"), "name": p.get("name"), "reason": "peer",
                            "rank": p.get("rank"), "inclusion": p.get("inclusion_rate_4w")})
        seen.add(p["id"])
    for c in co_mentions[:8]:
        if c.get("id") in seen:
            continue
        suggestions.append({"id": c["id"], "slug": c.get("slug"), "name": c.get("name"), "reason": "co_mention",
                            "answers": c.get("answers"), "questions": c.get("questions")})
        seen.add(c["id"])

    if explicit_comps:
        comp_refs = [{"ref": s, "source": "user"} for s in comps_arg]
    else:
        comp_refs = []
        seen_c = {brand_id}
        for p in peers:
            if p.get("id") in seen_c:
                continue
            comp_refs.append({"ref": str(p.get("slug") or p.get("id")), "source": "peer"})
            seen_c.add(p.get("id"))
            if len(comp_refs) >= 2:
                break
        if len(comp_refs) < 2:
            for c in co_mentions:
                if c.get("id") in seen_c:
                    continue
                comp_refs.append({"ref": str(c.get("slug") or c.get("id")), "source": "co_mention"})
                seen_c.add(c.get("id"))
                if len(comp_refs) >= 2:
                    break

    # 4) 병렬 호출: 경쟁사 개요·상세 + 카테고리 데이터
    with ThreadPoolExecutor(max_workers=10) as ex:
        comp_d_futs = [ex.submit(genrank_get, f"entities/{_q(r['ref'])}", {"language": lang}) for r in comp_refs]
        comp_o_futs = [ex.submit(genrank_get, f"entities/{_q(r['ref'])}/overview", {"language": lang}) for r in comp_refs]
        f_rankings = ex.submit(genrank_get, f"categories/{cat_key}/rankings", {"language": lang, "limit": 100})
        f_cit = ex.submit(genrank_get, f"categories/{cat_key}/citations", {"language": lang, "limit": 15, "urls": 3})
        f_questions = ex.submit(genrank_get, f"categories/{cat_key}/questions", {"language": lang, "limit": 100})
        matrix_params = [("language", lang), ("limit", 10), ("pin", brand_id)] + [("pin", r["ref"]) for r in comp_refs]  # pin 은 id/slug 모두 허용
        f_matrix = ex.submit(genrank_get, f"categories/{cat_key}/matrix", matrix_params)

        comp_details = []
        comp_ids = []
        for fd, fo in zip(comp_d_futs, comp_o_futs):
            try:
                cd = fd.result()
            except ApiError as e:
                if e.status in (401, 403, 429):
                    raise
                continue
            ce = cd.get("entity") or {}
            if ce.get("id") and ce.get("id") != brand_id and ce.get("id") not in comp_ids:
                try:
                    co = fo.result()
                except ApiError as e:
                    if e.status in (401, 403, 429):
                        raise
                    co = {}
                cd["_overview"] = co
                comp_details.append(cd)
                comp_ids.append(ce.get("id"))

        # pin 파라미터가 참조 문자열(slug)일 수 있으므로 entity id 로 매트릭스를 다시 요청할 필요는 없음
        # (GenRank matrix pin 은 slug 도 받는다)
        rankings = _optional_future(f_rankings)
        citations = _optional_future(f_cit)
        cat_questions = _optional_future(f_questions) or {}
        matrix = _optional_future(f_matrix)

    partial = []
    if rankings is None:
        partial.append("rankings")
    if citations is None:
        partial.append("citations")
    if not cat_questions.get("questions"):
        partial.append("questions")
    if matrix is None:
        partial.append("matrix")

    competitors = []
    for cd in comp_details:
        ce = cd.get("entity") or {}
        co = cd.get("_overview") or {}
        competitors.append({
            "id": ce.get("id"),
            "slug": ce.get("slug"),
            "name": _entity_name(ce, lang),
            "type": ce.get("type"),
            "description": ce.get("description"),
            "aliases": (ce.get("aliases") or [])[:3],
            "website": ce.get("website"),
            "score_summary": ce.get("score_summary") or {},
            "sources": (co.get("sources") or [])[:20],
            "co_mentions": (co.get("co_mentions") or [])[:6],
            "_detail": cd,
        })

    # 5) 순위표에서 브랜드/경쟁사 행 찾기
    rank_rows = {r.get("id"): r for r in (rankings or {}).get("rankings") or []}
    rank_total = (rankings or {}).get("total")
    brand_rank_row = rank_rows.get(brand_id) or {}
    if not brand_rank_row and primary:
        brand_rank_row = {"id": brand_id, "rank": primary.get("rank"), "score": primary.get("score"),
                          "previous_rank": None}

    # 6) 질문별 승패
    details_by_id = {brand_id: detail}
    for c in competitors:
        details_by_id[c["id"]] = c["_detail"]
    questions = _build_questions(cat_questions.get("questions"), details_by_id, brand_id, competitors)
    active_slugs = {qq["slug"] for qq in (cat_questions.get("questions") or []) if qq.get("status") == "active"}

    # 7) BrandLens 자체 점수 (브랜드 + 경쟁사)
    brand_score = _brandlens_score(
        entity_id=brand_id,
        rank=brand_rank_row.get("rank") or primary.get("rank"),
        total=rank_total or primary.get("total"),
        matrix=matrix, active_slugs=active_slugs, detail=detail,
    )
    for c in competitors:
        rrow = rank_rows.get(c["id"]) or {}
        c_score = _brandlens_score(
            entity_id=c["id"],
            rank=rrow.get("rank") or None,
            total=rank_total or primary.get("total"),
            matrix=matrix, active_slugs=active_slugs, detail=c["_detail"],
        )
        c["rank_in_category"] = rrow.get("rank")
        c["previous_rank"] = rrow.get("previous_rank")
        c["category_score"] = rrow.get("score")
        c["brandlens"] = c_score
        c["questions_count"] = len([q for q in c["_detail"].get("questions") or [] if (q.get("inclusion_rate_4w") or 0) > 0])

    brand_cat_row = brand_rank_row

    # 8) 매트릭스 정리
    matrix_out = None
    if matrix:
        rows_out = []
        comp_ids_set = {c["id"] for c in competitors}
        for r in matrix.get("rows") or []:
            rid = r.get("id")
            cells = []
            for cell in r.get("cells") or []:
                m, t = cell.get("mentions", 0), cell.get("trials", 0)
                cells.append({"model_id": cell.get("model_id"), "mentions": m, "trials": t, "rate": round(_rate(m, t), 4)})
            tr = r.get("total") or {}
            rows_out.append({
                "id": rid, "slug": r.get("slug"), "name": r.get("name"), "rank": r.get("rank"),
                "pinned": r.get("pinned"), "cells": cells,
                "total": {"mentions": tr.get("mentions", 0), "trials": tr.get("trials", 0),
                          "rate": round(_rate(tr.get("mentions", 0), tr.get("trials", 0)), 4)},
                "is_brand": rid == brand_id, "is_competitor": rid in comp_ids_set,
            })
        rows_out.sort(key=lambda r: (0 if r["is_brand"] else 1 if r["is_competitor"] else 2,
                                     r["rank"] if r["rank"] else 10 ** 6))
        matrix_out = {"window": matrix.get("window"), "surfaces": matrix.get("surfaces") or [], "rows": rows_out}

    surface_analysis = _build_surface_analysis(matrix, brand_id, competitors)

    # 9) 인용 출처 유형 합계
    source_types_total = []
    if citations:
        totals = []
        for t in citations.get("types") or []:
            responses = sum((bm.get("responses") or 0) for bm in t.get("by_model") or [])
            totals.append({"type": t.get("type"), "responses": responses})
        all_resp = sum(t["responses"] for t in totals) or 0
        for t in totals:
            t["share_pct"] = round((t["responses"] / all_resp * 100.0) if all_resp else 0.0, 1)
        source_types_total = sorted(totals, key=lambda t: -t["responses"])

    # 10) 출처 공백
    comp_sources = {c["id"]: {"name": c["name"], "sources": c.get("sources")} for c in competitors}
    source_gap = _build_source_gap(citations, overview.get("sources"), comp_sources)

    # 11) 최종 페이로드
    brand_public = {
        "id": brand_id, "slug": entity.get("slug"), "name": _entity_name(entity, lang),
        "type": entity.get("type"), "description": entity.get("description"),
        "aliases": (entity.get("aliases") or [])[:4], "website": entity.get("website"),
        "score_summary": entity.get("score_summary") or {},
        "categories": ranked_cats,
        "co_mentions": co_mentions,
        "sources": (overview.get("sources") or [])[:12],
        "trend": overview.get("trend") or [],
        "region": entity.get("region"),
        "parent": entity.get("parent"),
    }
    for c in competitors:
        c.pop("_detail", None)
        c.pop("_overview", None)

    payload = {
        "generated_at": _now_iso(),
        "language": lang,
        "week_start": (overview.get("meta") or {}).get("week_start"),
        "methodology_version": (overview.get("meta") or {}).get("methodology_version"),
        "api_version": (overview.get("meta") or {}).get("api_version"),
        "brand": brand_public,
        "primary_category": {
            "key": cat_key,
            "name_ko": primary.get("name_ko"), "name_en": primary.get("name_en"),
            "name": _name(primary, lang),
            "level": primary.get("level"),
            "rank": brand_rank_row.get("rank") or primary.get("rank"),
            "previous_rank": brand_rank_row.get("previous_rank"),
            "total": rank_total or primary.get("total"),
            "score": brand_rank_row.get("score") or primary.get("score"),
            "mentions_4w": primary.get("mentions_4w"),
            "questions": primary.get("questions"),
        },
        "categories_ranked": [
            {"key": c.get("key"), "name": _name(c, lang), "name_ko": c.get("name_ko"), "name_en": c.get("name_en"),
             "level": c.get("level"), "rank": c.get("rank"), "total": c.get("total"), "score": c.get("score"),
             "mentions_4w": c.get("mentions_4w"), "questions": c.get("questions")}
            for c in ranked_cats
        ],
        "score": brand_score,
        "competitors": competitors,
        "suggestions": suggestions,
        "rankings": {
            "week_start": (rankings or {}).get("week_start"),
            "previous_week": (rankings or {}).get("previous_week"),
            "total": rank_total,
            "rows": [
                {"id": r.get("id"), "slug": r.get("slug"), "name": r.get("name"), "rank": r.get("rank"),
                 "score": r.get("score"), "previous_rank": r.get("previous_rank")}
                for r in (rankings or {}).get("rankings") or []
            ],
        },
        "questions": questions,
        "matrix": matrix_out,
        "surface_analysis": surface_analysis,
        "citations": citations,
        "source_types_total": source_types_total,
        "source_gap": source_gap,
        "insights": [],
        "partial": partial,
    }
    payload["insights"] = _build_insights({
        "brand": brand_public, "competitors": competitors, "questions": questions,
        "citations": citations, "source_gap": source_gap, "source_types_total": source_types_total,
        "surface_analysis": surface_analysis, "brand_rank_row": brand_rank_row,
    })
    return jsonify(payload)


# --------------------------------------------------------------------------
# API: question detail / network / trend / category / models
# --------------------------------------------------------------------------
def api_question(args):
    lang = _lang(args)
    slug = _q(args.get("slug") or "")
    data = genrank_get(f"questions/{slug}/results", {"language": lang})
    q = data.get("question") or {}
    responses = []
    for r in data.get("responses") or []:
        cits, seen_d = [], set()
        for c in r.get("citations") or []:
            key = c.get("url") or c.get("domain")
            if key in seen_d:
                continue
            seen_d.add(key)
            cits.append({"url": c.get("url"), "domain": c.get("domain"), "title": c.get("title"), "type": c.get("type")})
            if len(cits) >= 8:
                break
        responses.append({
            "model_id": r.get("model_id"),
            "status": r.get("status"),
            "measured_at": r.get("measured_at"),
            "route": r.get("route"),
            "response_text": (r.get("response_text") or "")[:6000],
            "entities": [{"id": e.get("id"), "slug": e.get("slug"), "name": e.get("name"), "rank": e.get("rank")}
                         for e in (r.get("entities") or [])],
            "citations": cits,
        })
    cells = (data.get("cells_4w") or {})
    agg = {}
    for c in cells.get("cells") or []:
        eid = c.get("entity_id")
        agg.setdefault(eid, {})[c.get("model_id")] = {
            "trials": c.get("trials"), "mentions": c.get("mentions"), "mean_rank": c.get("mean_rank")}
    return jsonify({
        "language": lang,
        "question": {
            "slug": q.get("slug"), "text": q.get("text"), "status": q.get("status"),
            "intent": q.get("intent"), "topic": q.get("topic"), "categories": q.get("categories") or [],
            "replaced_by": q.get("replaced_by"),
        },
        "week_start": data.get("week_start"),
        "methodology_version": data.get("methodology_version"),
        "models": data.get("models") or [],
        "responses": responses,
        "cells_4w": {"from_week": cells.get("from_week"), "to_week": cells.get("to_week"), "entities": agg},
        "entities": data.get("entities") or [],
    })


def api_network(args):
    lang = _lang(args)
    key = _cat_key(args.get("category") or args.get("key") or "")
    nodes = _int(args.get("nodes"), 20, 5, 100)
    domains = _int(args.get("domains"), 10, 1, 30)
    data = genrank_get(f"categories/{key}/graph", {"language": lang, "nodes": nodes, "min_answers": 2, "domains": domains})
    return jsonify({
        "language": lang,
        "category": data.get("category"),
        "window": data.get("window"),
        "nodes": data.get("nodes") or [],
        "edges": data.get("edges") or [],
        "sources": data.get("sources") or {},
    })


def api_trend(args):
    lang = _lang(args)
    key = _cat_key(args.get("category") or args.get("key") or "")
    entity = _q(args.get("entity") or "") if (args.get("entity") or "").strip() else None
    weeks = _int(args.get("weeks"), 12, 2, 52)
    top = _int(args.get("top"), 5, 1, 10)
    params = {"language": lang, "weeks": weeks, "top": top}
    if entity:
        params["entity"] = args.get("entity").strip()  # requests 가 쿼리 인코딩을 처리
    data = genrank_get(f"categories/{key}/history", params)
    return jsonify({
        "language": lang,
        "category": data.get("category"),
        "weeks": data.get("weeks") or [],
        "entities": data.get("entities") or [],
        "points": data.get("points") or [],
    })


def api_category(args):
    lang = _lang(args)
    key = _cat_key(args.get("key") or args.get("category") or "")
    with ThreadPoolExecutor(max_workers=6) as ex:
        f_detail = ex.submit(genrank_get, f"categories/{key}", {"language": lang})
        f_rank = ex.submit(genrank_get, f"categories/{key}/rankings", {"language": lang, "limit": 30})
        f_q = ex.submit(genrank_get, f"categories/{key}/questions", {"language": lang, "limit": 100})
        f_cit = ex.submit(genrank_get, f"categories/{key}/citations", {"language": lang, "limit": 15, "urls": 3})
        f_matrix = ex.submit(genrank_get, f"categories/{key}/matrix", {"language": lang, "limit": 10})
        f_graph = ex.submit(genrank_get, f"categories/{key}/graph", {"language": lang, "nodes": 18, "min_answers": 2, "domains": 10})
        detail = f_detail.result()
        rankings = _optional_future(f_rank)
        questions = _optional_future(f_q) or {}
        citations = _optional_future(f_cit)
        matrix = _optional_future(f_matrix)
        graph = _optional_future(f_graph)

    rows = (rankings or {}).get("rankings") or []
    movers = [r for r in rows if r.get("previous_rank")]
    risers = sorted([r for r in movers if (r["previous_rank"] - r["rank"]) > 0],
                    key=lambda r: -(r["previous_rank"] - r["rank"]))[:6]
    fallers = sorted([r for r in movers if (r["previous_rank"] - r["rank"]) < 0],
                     key=lambda r: (r["previous_rank"] - r["rank"]))[:6]

    types_total = []
    if citations:
        totals = []
        for t in citations.get("types") or []:
            resp = sum((bm.get("responses") or 0) for bm in t.get("by_model") or [])
            totals.append({"type": t.get("type"), "responses": resp})
        all_resp = sum(t["responses"] for t in totals) or 0
        for t in totals:
            t["share_pct"] = round(t["responses"] / all_resp * 100.0, 1) if all_resp else 0.0
        types_total = sorted(totals, key=lambda t: -t["responses"])

    return jsonify({
        "generated_at": _now_iso(),
        "language": lang,
        "category": detail.get("category"),
        "ancestors": detail.get("ancestors") or [],
        "children": detail.get("children") or [],
        "rollup": detail.get("rollup") or {},
        "week_start": (detail.get("meta") or {}).get("week_start"),
        "methodology_version": (detail.get("meta") or {}).get("methodology_version"),
        "rankings": {"week_start": (rankings or {}).get("week_start"), "previous_week": (rankings or {}).get("previous_week"),
                     "total": (rankings or {}).get("total"), "rows": rows},
        "risers": [{"id": r["id"], "slug": r.get("slug"), "name": r["name"], "rank": r["rank"],
                    "previous_rank": r["previous_rank"], "score": r.get("score")} for r in risers],
        "fallers": [{"id": r["id"], "slug": r.get("slug"), "name": r["name"], "rank": r["rank"],
                     "previous_rank": r["previous_rank"], "score": r.get("score")} for r in fallers],
        "questions": questions.get("questions") or [],
        "citations": citations,
        "source_types_total": types_total,
        "matrix": matrix,
        "graph": {
            "window": (graph or {}).get("window"), "nodes": (graph or {}).get("nodes") or [],
            "edges": (graph or {}).get("edges") or [], "sources": (graph or {}).get("sources") or {},
        } if graph else None,
    })


def api_models(args):
    lang = _lang(args)
    data = genrank_get("models", {"language": lang})
    return jsonify({"language": lang, "models": data.get("models") or [], "retired": (data.get("retired") or [])[:10]})


# --------------------------------------------------------------------------
# 라우팅 (API + 정적 파일)
# --------------------------------------------------------------------------
API_ROUTES = {
    "health": api_health,
    "presets": api_presets,
    "categories": api_categories,
    "search": api_search,
    "diagnosis": api_diagnosis,
    "question": api_question,
    "network": api_network,
    "trend": api_trend,
    "category": api_category,
    "models": api_models,
}


def _dispatch_api(name: str):
    fn = API_ROUTES.get(name)
    if fn is None:
        return jsonify({"error": "알 수 없는 API 엔드포인트입니다.", "code": "UNKNOWN_ENDPOINT"}), 404
    resp = fn(request.args)
    if isinstance(resp, tuple):
        resp, status = resp[0], resp[1]
    else:
        status = 200
    if hasattr(resp, "headers"):
        resp.headers["Cache-Control"] = "no-store"
    return resp, status


@app.route("/api/<name>", methods=["GET"])
def api_route(name):
    # Vercel rewrite 가 경로를 보존하지 못하고 /api/index.py 로 넘기는 경우의 방어
    if name in ("index.py", "index"):
        return send_from_directory(PUBLIC_DIR, "index.html", max_age=0)
    return _dispatch_api(name)


def _serve_public(path: str):
    full = os.path.normpath(os.path.join(PUBLIC_DIR, path))
    if full.startswith(PUBLIC_DIR + os.sep) and os.path.isfile(full):
        return send_from_directory(PUBLIC_DIR, path, max_age=300)
    if "." in os.path.basename(path):
        return jsonify({"error": "파일을 찾을 수 없습니다.", "code": "NOT_FOUND"}), 404
    return send_from_directory(PUBLIC_DIR, "index.html", max_age=0)


@app.route("/", defaults={"path": ""}, methods=["GET"])
@app.route("/<path:path>", methods=["GET"])
def catch_all(path):
    if "__debug" in request.args:
        d = _debug_info()
        d["path"] = path
        return jsonify(d)
    # Vercel rewrite 가 경로를 /api/index.py 로 바꿔 전달하는 경우까지 방어
    if path in ("api/index.py", "api/index"):
        return send_from_directory(PUBLIC_DIR, "index.html", max_age=0)
    if path.startswith("api/index.py/"):
        rest = path[len("api/index.py/"):].strip("/")
        if rest.startswith("api/"):
            rest = rest[4:]
        head = rest.split("/")[0]
        if head in API_ROUTES:
            return _dispatch_api(head)
        return _serve_public(rest)
    if path.startswith("api/"):
        name = path[4:].strip("/")
        if name in API_ROUTES:
            return _dispatch_api(name)
    if not path:
        return send_from_directory(PUBLIC_DIR, "index.html", max_age=0)
    return _serve_public(path)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"BrandLens running on http://127.0.0.1:{port} (GenRank API key configured: {bool(_api_key())})")
    app.run(host="127.0.0.1", port=port, debug=False)
