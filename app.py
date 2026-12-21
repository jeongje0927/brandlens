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

import copy
import html
import json
import math
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone, timedelta
from urllib.parse import quote, urlencode

import requests
from flask import Flask, Response, jsonify, request, send_from_directory

# --------------------------------------------------------------------------
# 설정 (키는 환경변수에서만)
# --------------------------------------------------------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(APP_DIR, "public")
GENRANK_BASE = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")
CACHE_TTL = int(os.environ.get("GENRANK_CACHE_TTL", "1800"))          # 일반 응답 캐시 (초)
CACHE_TTL_LONG = int(os.environ.get("GENRANK_CACHE_TTL_LONG", "21600"))  # 카테고리 목록 등 (초)
UPSTREAM_TIMEOUT = float(os.environ.get("GENRANK_TIMEOUT", "15"))
LANGS = ("ko", "en")
CATEGORY_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,80}$")
MAX_COMPETITORS = 3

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


@app.after_request
def _common_headers(resp: Response):
    # 검색 색인 허용 (Vercel 플랫폼이 붙이는 noindex 를 덮어쓰기 위한 2차 방어)
    resp.headers["X-Robots-Tag"] = "index, follow"
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return resp


@app.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"error": err.message, "code": err.code}
    if err.retry_after is not None:
        payload["retry_after"] = err.retry_after
    resp = jsonify(payload)
    resp.status_code = err.status
    resp.headers["Cache-Control"] = "no-store"
    if err.retry_after is not None:
        resp.headers["Retry-After"] = str(err.retry_after)
    return resp


@app.errorhandler(404)
def _handle_404(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "알 수 없는 API 경로입니다.", "code": "NOT_FOUND"}), 404
    try:
        return _dispatch_page("home")
    except Exception:
        return jsonify({"error": "페이지를 찾을 수 없습니다.", "code": "NOT_FOUND"}), 404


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
    if resp.status_code == 429 and cached:
        return cached["data"]  # 한도 초과 시 마지막 성공 응답(만료된 캐시라도)으로 저하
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


def compute_presets(lang="ko"):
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
            "genrank_url": genrank_category_url(key, lang),
            "page_url": site_category_url(key),
        })
    return {"language": lang, "presets": out}


def api_presets(args):
    return jsonify(compute_presets(_lang(args)))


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
    payload = {"language": lang, "query": q, "entities": out}
    if not out:
        # 빈 검색 결과 → 추천 브랜드 칩 (인기 카테고리 1위 브랜드)
        suggested = []
        try:
            cats = _categories_all(lang)
            by_key = {c.get("key"): c for c in cats}
            for key in PRESET_CATEGORY_KEYS:
                c = by_key.get(key)
                if not c:
                    continue
                for l in (c.get("leaders") or [])[:1]:
                    suggested.append({"id": l.get("id"), "slug": l.get("slug"), "name": l.get("name"),
                                      "category_key": key, "category_name": _name(c, lang)})
        except ApiError:
            suggested = []
        payload["suggested"] = suggested
    return jsonify(payload)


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
# 월요 마케팅 실행 워크플로우: 지역 온도차 · 주간 실행 플랜 · 매체 브리프 · .ics
# --------------------------------------------------------------------------
def compute_region_gap(d: dict, lang: str = "ko") -> dict:
    """지역 상권별(Regions API) AI 추천 온도차.

    브랜드의 카테고리 중 지역 질문(leaf)이 있는 대표 카테고리를 골라, 서울·경기·부산 등
    주요 지역의 지역 질문({leaf}--{region}) 결과를 한 번의 배치 호출로 읽어
    지역별 자사 노출률·순위·1위 브랜드·전국 대비 격차를 계산한다.
    """
    brand = d.get("brand") or {}
    bname = brand.get("name") or ""
    brand_names = [bname] + [a for a in (brand.get("aliases") or []) if a]
    national_rate = (brand.get("score_summary") or {}).get("inclusion_rate_4w") or 0.0
    out = {"available": False, "language": lang, "national_rate": national_rate,
           "priority_regions": [], "strong_regions": [], "regions": [], "summary": ""}
    try:
        reg_data = genrank_get("regions", {"language": lang}, ttl=6 * 3600)
        regs = reg_data.get("regions") or []
        by_slug = {r.get("slug"): r for r in regs}
        by_id = {r.get("id"): r for r in regs}
        leaf_keys = set()
        for r in regs:
            for l in r.get("leaves") or []:
                if l.get("key"):
                    leaf_keys.add(l["key"])
        cats = d.get("categories_ranked") or []
        cand = [c for c in cats if c.get("key") in leaf_keys]
        if not cand and (d.get("primary_category") or {}).get("key") in leaf_keys:
            cand = [d["primary_category"]]
        if not cand:
            out["reason"] = ("이 브랜드의 카테고리에는 아직 지역별 질문이 없습니다." if lang == "ko"
                             else "No regional questions exist for this brand's categories yet.")
            return out
        leaf = cand[0]
        leaf_key = leaf["key"]
        leaf_name = leaf.get("name") or leaf_key

        def _has_leaf(r):
            return any(l.get("key") == leaf_key for l in (r.get("leaves") or []))

        chosen, seen = [], set()
        for s in REGION_PRIORITY_SLUGS:
            r = by_slug.get(s)
            if r and r.get("id") not in seen and _has_leaf(r):
                chosen.append(r); seen.add(r.get("id"))
        if len(chosen) < 10:
            extra = [r for r in regs if r.get("id") not in seen and _has_leaf(r)]
            extra.sort(key=lambda r: -(len(r.get("leaves") or [])))
            for r in extra:
                chosen.append(r); seen.add(r.get("id"))
                if len(chosen) >= 12:
                    break
        chosen = chosen[:13]
        qslugs = [f"{leaf_key}--{r.get('slug')}" for r in chosen]
        batch = genrank_get("questions/results", {"slugs": ",".join(qslugs), "language": lang}, ttl=CACHE_TTL)
        res_by_slug = {(x.get("question") or {}).get("slug"): x for x in (batch.get("results") or [])}

        rows = []
        for r in chosen:
            qslug = f"{leaf_key}--{r.get('slug')}"
            res = res_by_slug.get(qslug)
            if not res:
                continue
            responses = res.get("responses") or []
            ents = {e.get("id"): e for e in (res.get("entities") or [])}
            matched = {eid for eid, e in ents.items() if _name_matches(brand_names, e.get("name"))}
            hits = trials = 0
            ranks = []
            for resp in responses:
                if resp.get("status") == "failed":
                    continue
                trials += 1
                rh = [e for e in (resp.get("entities") or []) if e.get("id") in matched]
                if rh:
                    hits += 1
                    ranks.append(min((e.get("rank") or 999) for e in rh))
            week_rate = round(hits / trials, 4) if trials else 0.0
            cells = {}
            for c in (res.get("cells_4w") or {}).get("cells") or []:
                eid = c.get("entity_id")
                agg = cells.setdefault(eid, {"m": 0, "t": 0})
                agg["m"] += c.get("mentions") or 0
                agg["t"] += c.get("trials") or 0
            m4 = sum(cells.get(eid, {}).get("m", 0) for eid in matched)
            t4 = sum(cells.get(eid, {}).get("t", 0) for eid in matched)
            rate4 = round(m4 / t4, 4) if t4 else 0.0
            ranked = sorted(((eid, v["m"]) for eid, v in cells.items() if v["m"] > 0), key=lambda kv: -kv[1])
            pos_in_region = None
            for pos, (eid, _m) in enumerate(ranked, 1):
                if eid in matched:
                    pos_in_region = pos; break
            top = [{"id": eid, "slug": (ents.get(eid) or {}).get("slug"),
                    "name": (ents.get(eid) or {}).get("name") or "", "mentions": m}
                   for eid, m in ranked[:3]]
            parent = by_id.get(r.get("parent_id")) or {}
            if r.get("level") == "sido":
                disp = r.get("name_ko") if lang == "ko" else (r.get("name_en") or r.get("name_ko"))
            else:
                pname = (parent.get("name_ko") or "") if lang == "ko" else (parent.get("name_en") or parent.get("name_ko") or "")
                if lang == "ko":
                    pshort = pname.replace("특별자치도", "").replace("특별시", "").replace("광역시", "").replace("도", "")
                else:
                    pshort = pname.split(" ")[0] if pname else ""
                cname = r.get("name_ko") if lang == "ko" else (r.get("name_en") or r.get("name_ko"))
                disp = f"{pshort} {cname}".strip()
            rows.append({
                "region_id": r.get("id"), "region_slug": r.get("slug"), "name": disp,
                "level": r.get("level"), "parent_slug": parent.get("slug"),
                "question_slug": qslug, "question_text": (res.get("question") or {}).get("text"),
                "genrank_url": genrank_question_url(qslug, lang),
                "week_rate": week_rate, "week_hits": hits, "week_trials": trials,
                "rate_4w": rate4, "mentions_4w": m4, "trials_4w": t4,
                "delta_pp": round((rate4 - national_rate) * 100.0, 1),
                "mean_rank": round(sum(ranks) / len(ranks), 1) if ranks else None,
                "rank_in_region": pos_in_region, "total_ranked": len(ranked),
                "top_entities": top, "matched_entities": len(matched),
            })
        if not rows:
            out["reason"] = ("지역 질문 응답을 아직 읽을 수 없습니다." if lang == "ko"
                             else "Regional question results are not readable yet.")
            return out
        rows.sort(key=lambda x: (-x["rate_4w"], -x["week_rate"], x["name"]))
        zero = [x for x in rows if x["rate_4w"] <= 0.0001]
        weak = sorted([x for x in rows if x["rate_4w"] < max(0.02, national_rate * 0.6)],
                      key=lambda x: (x["rate_4w"], x["week_rate"]))[:3]
        strong = [x for x in rows if x["rate_4w"] > 0][:3]
        out.update({
            "available": True,
            "category": {"key": leaf_key, "name": leaf_name, "genrank_url": genrank_category_url(leaf_key, lang)},
            "national_rate": national_rate,
            "regions": rows,
            "priority_regions": weak,
            "strong_regions": strong,
            "zero_regions": len(zero),
            "weeks_window": (res_by_slug.get(qslugs[0], {}).get("cells_4w") or {}).get("to_week"),
        })
        top_r, low_r = rows[0], rows[-1]
        if lang == "en":
            out["summary"] = (f"National AI visibility is {national_rate*100:.1f}%, but in regional high-street questions "
                              f"{len(zero)} of {len(rows)} regions show 0%. Highest: {top_r['name']} ({top_r['rate_4w']*100:.1f}%); "
                              f"lowest: {low_r['name']} ({low_r['rate_4w']*100:.1f}%).")
        else:
            out["summary"] = (f"전국 AI 노출률 {national_rate*100:.1f}% 대비, 지역 상권 질문에서는 {len(rows)}개 지역 중 "
                              f"{len(zero)}개 지역이 0%입니다. 가장 높은 지역은 {top_r['name']}({top_r['rate_4w']*100:.1f}%), "
                              f"가장 낮은 지역은 {low_r['name']}({low_r['rate_4w']*100:.1f}%)입니다.")
        return out
    except ApiError as e:
        out["reason"] = ("지역 데이터를 불러오지 못했습니다: " if lang == "ko" else "Could not load regional data: ") + e.message
        return out


def _insight_task(ins, d, lang="ko"):
    """처방전 인사이트 1건 → 주간 실행 항목(제목·행동·근거·질문 링크)."""
    code = ins.get("code") or ""
    p = ins.get("params") or {}
    ko = lang != "en"
    bname = (d.get("brand") or {}).get("name") or ""
    qslug = p.get("slug")
    q = next((x for x in (d.get("questions") or []) if x.get("slug") == qslug), None) if qslug else None
    ev = []
    title = action = ""
    pct0 = lambda v: f"{round((v or 0) * 100, 1)}%"
    if code == "gap_question":
        rivals = ", ".join(f"{r.get('name')} {round((r.get('inclusion') or 0) * 100)}%" for r in (p.get("rivals") or [])[:3])
        title = (f"‘{p.get('question')}’ 질문 공백 메우기" if ko else f"Close the gap on “{p.get('question')}”")
        action = ("이 질문 문장을 그대로 제목·소제목에 쓴 비교·가이드 콘텐츠를 만들어 AI가 자주 인용하는 매체(블로그·커뮤니티·미디어)에 이번 주 안에 발행하세요."
                  if ko else "Publish comparison/guide content that uses this exact question as its title and place it on sources AI cites (blogs, communities, media) this week.")
        if rivals:
            ev.append(("경쟁사 등장: " if ko else "Rivals named: ") + rivals)
        ev.append("우리 브랜드 노출 0%" if ko else "Our visibility 0%")
    elif code == "behind_questions":
        items = p.get("items") or []
        title = (f"열세 질문 {p.get('count')}개 역전" if ko else f"Flip {p.get('count')} losing questions")
        action = ("노출률 격차가 큰 질문부터 경쟁사 대비 차별점·수치·제3자 인용을 보강한 콘텐츠를 발행하세요."
                  if ko else "Start with the biggest gaps and add differentiators, numbers and third-party citations to the content.")
        for it in items[:3]:
            ev.append(f"{it.get('question')} — " + (f"우리 {pct0(it.get('ours'))} vs {it.get('rival_name')} {pct0(it.get('rival'))}"
                                                      if ko else f"us {pct0(it.get('ours'))} vs {it.get('rival_name')} {pct0(it.get('rival'))}"))
    elif code == "weak_surface":
        ours = p.get("ours") or {}; rival = p.get("rival") or {}
        title = (f"{p.get('surface')} 약점 보강" if ko else f"Strengthen your weak spot on {p.get('surface')}")
        action = ("이 AI 서비스가 자주 인용하는 출처 유형과 답변 스타일(표·랭킹·비교)에 맞는 콘텐츠를 우선 준비하세요."
                  if ko else "Prepare content that matches the source types and answer style (tables, rankings, comparisons) this service cites most.")
        ev.append(f"{p.get('surface')}: " + (f"우리 {pct0(ours.get('rate'))} vs {rival.get('name')} {pct0(rival.get('rate'))}"
                                              if ko else f"us {pct0(ours.get('rate'))} vs {rival.get('name')} {pct0(rival.get('rate'))}"))
    elif code == "strong_surface":
        ours = p.get("ours") or {}
        title = (f"{p.get('surface')} 강점 확장" if ko else f"Extend your lead on {p.get('surface')}")
        action = ("강세인 서비스의 성공 메시지·근거를 다른 AI 서비스용 콘텐츠로 재가공하세요."
                  if ko else "Repackage the winning message for the other AI services.")
        ev.append(f"{p.get('surface')}: " + (f"우리 {pct0(ours.get('rate'))} · 격차 +{pct0(p.get('gap'))}" if ko else f"us {pct0(ours.get('rate'))} · +{pct0(p.get('gap'))}"))
    elif code == "source_gap":
        title = (f"{p.get('domain')} 인용 확보" if ko else f"Get cited on {p.get('domain')}")
        action = ("이 도메인에 우리 브랜드가 등장하는 콘텐츠(리뷰·기사·커뮤니티 글·판매 페이지)를 확보하세요."
                  if ko else "Secure content that features your brand on this domain (reviews, articles, community posts, product pages).")
        ev.append(f"{p.get('domain')}: " + (f"응답 {p.get('responses')}·질문 {p.get('questions')}" if ko else f"{p.get('responses')} responses · {p.get('questions')} questions"))
        if p.get("rivals"):
            ev.append(("경쟁사 인용: " if ko else "Rivals cited: ") + ", ".join((f"{r.get('name')} {r.get('answers')}회" if ko else f"{r.get('name')} {r.get('answers')}×") for r in (p.get("rivals") or [])[:3]))
    elif code == "source_mix":
        tl = _type_label(p.get("type"), lang)
        title = (f"{tl} 중심 인용 대응" if ko else f"Answer the {tl} citation mix")
        action = ("인용 비중이 가장 큰 출처 유형과 상위 도메인 접점부터 확보하세요."
                  if ko else "Start with the source type that carries the most citations and the top domains.")
        ev.append((f"{tl} {p.get('share_pct')}% · {p.get('top_domain')} {p.get('top_responses')}회" if ko else f"{tl} {p.get('share_pct')}% · {p.get('top_domain')} {p.get('top_responses')}×"))
    elif code == "rank_slip":
        title = (f"순위 하락 {p.get('prev_rank')}→{p.get('rank')}위 원인 점검" if ko else f"Investigate rank slip {p.get('prev_rank')}→{p.get('rank')}")
        action = ("하락이 시작된 질문의 답변과 경쟁사가 새로 인용된 출처를 확인하세요."
                  if ko else "Review the questions that slipped and the sources rivals newly got cited by.")
        ev.append((f"현재 {p.get('rank')}위 (전주 {p.get('prev_rank')}위)" if ko else f"now #{p.get('rank')} (prev. #{p.get('prev_rank')})"))
    elif code == "rank_up":
        title = (f"순위 상승 {p.get('prev_rank')}→{p.get('rank')}위 요인 확장" if ko else f"Extend the rank gain {p.get('prev_rank')}→{p.get('rank')}")
        action = ("상승을 이끈 질문·서비스·메시지를 찾아 유사 질문으로 확장하세요."
                  if ko else "Find the questions, services and messages behind the rise and extend them.")
        ev.append((f"현재 {p.get('rank')}위 (전주 {p.get('prev_rank')}위)" if ko else f"now #{p.get('rank')} (prev. #{p.get('prev_rank')})"))
    elif code == "strength_question":
        title = (f"‘{p.get('question')}’ 강점 재활용" if ko else f"Reuse the strong answer on “{p.get('question')}”")
        action = ("이 질문에서 통한 차별점·표현·근거를 다른 콘텐츠와 홍보 문구에 재활용하세요."
                  if ko else "Reuse the winning differentiators, wording and evidence in other content and marketing copy.")
        ev.append((f"노출률 {pct0(p.get('inclusion'))} · 평균 {p.get('mean_rank') if p.get('mean_rank') is not None else '—'}위"
                   if ko else f"visibility {pct0(p.get('inclusion'))} · mean rank {p.get('mean_rank') if p.get('mean_rank') is not None else '—'}"))
    elif code == "co_mention":
        title = (f"‘{p.get('name')}’ 공언급 비교 콘텐츠" if ko else f"“{p.get('name')}” comparison content")
        action = (f"‘{p.get('name')} vs {bname}’ 비교 콘텐츠를 만들어 함께 추천되는 흐름을 선점하세요."
                  if ko else f"Build “{p.get('name')} vs {bname}” content to capture the co-recommendation.")
        ev.append((f"공언급 {p.get('answers')}회 · 질문 {p.get('questions')}개" if ko else f"{p.get('answers')} co-mentions · {p.get('questions')} questions"))
    else:
        title = code.replace("_", " ").title()
        action = ""
    return {
        "code": code, "priority": ins.get("priority") or 3, "title": title, "action": action,
        "evidence": [x for x in ev if x],
        "question_slug": qslug, "question_text": (q or {}).get("text") if q else None,
        "site_link": site_question_url(qslug) if qslug else None,
        "genrank_url": genrank_question_url(qslug, lang) if qslug else None,
    }


def _build_weekly_plan(d, lang="ko"):
    insights = d.get("insights") or []
    days, monday = _target_week_dates()
    slots = WEEKDAYS.get(lang, WEEKDAYS["ko"])
    n = min(len(insights), 8)
    plan = []
    day_counts = {}
    for i, ins in enumerate(insights[:n]):
        t = _insight_task(ins, d, lang)
        di = min(3, int(i * 4 / max(n, 1)))
        k = day_counts.get(di, 0); day_counts[di] = k + 1
        start_h = [9, 11, 14][min(k, 2)]
        day_date = days[di]
        t.update({
            "index": i + 1, "day": slots[di], "day_index": di, "date": day_date.isoformat(),
            "date_label": (f"{day_date.month}월 {day_date.day}일" if lang == "ko" else day_date.strftime("%b %-d")),
            "start": f"{start_h:02d}:00", "end": f"{start_h:02d}:30",
        })
        plan.append(t)
    return plan


_BRIEF_CHANNEL_COPY = {
    "ko": {
        "community": {"format": "커뮤니티 체험기·비교 글 (네이버 카페·지역 맘카페·레딧 등)", "what": "직접 써 본 기준으로 비교표와 가격·위치·차별점을 담은 후기형 글"},
        "media": {"format": "보도자료·기고·인터뷰 (미디어)", "what": "업계 비교 데이터와 브랜드의 기준을 제시하는 전문가 코멘트형 기사"},
        "portal": {"format": "포털 정보성 콘텐츠 (네이버 블로그·포스트)", "what": "질문 문장을 제목으로 쓴 정보성 글 + 표·이미지·FAQ"},
        "social": {"format": "숏폼·카드뉴스 (유튜브 쇼츠·인스타 릴스)", "what": "30~60초 비교 포인트 + 고정 댓글에 링크"},
        "directory": {"format": "디렉터리 프로필·설명문 등재", "what": "카테고리·지역·서비스 설명을 최신 정보로 정리한 프로필"},
        "shopping": {"format": "판매 페이지·스토어 상품 설명 보강", "what": "비교표·리뷰 요약·FAQ를 추가한 상품/브랜드 페이지"},
        "reference": {"format": "레퍼런스·백과형 문서", "what": "정의·역사·비교·출처를 갖춘 중립적 문서"},
        "public": {"format": "공공·공식 채널 게시", "what": "공식 자료·보도 배포 채널에 게재"},
        "other": {"format": "인용 가능한 웹 콘텐츠", "what": "질문에 정면으로 답하는 표·수치·출처 포함 콘텐츠"},
    },
    "en": {
        "community": {"format": "Community review / comparison post (cafes, forums, Reddit)", "what": "Hands-on review with comparison table, price, location and differentiators"},
        "media": {"format": "Press release / contributed article / interview (media)", "what": "Expert-comment article with category data and the brand's criteria"},
        "portal": {"format": "Portal informational content (Naver Blog / Post)", "what": "Article titled with the exact question + table, images and FAQ"},
        "social": {"format": "Short video / card news (YouTube Shorts, Instagram Reels)", "what": "30–60s comparison hook + link in pinned comment"},
        "directory": {"format": "Directory profile / description listing", "what": "Up-to-date profile with category, region and service description"},
        "shopping": {"format": "Product / store page upgrade", "what": "Add comparison table, review summary and FAQ to the page"},
        "reference": {"format": "Reference / encyclopedic document", "what": "Neutral document with definition, history, comparison and sources"},
        "public": {"format": "Public / official channel posting", "what": "Publish on official data and press distribution channels"},
        "other": {"format": "Citable web content", "what": "Content with tables, numbers and sources that answers the question directly"},
    },
}


def _build_brief(d, lang="ko"):
    """빠진 출처 도메인 + 열세 질문의 실제 수치로 매체별 PR·콘텐츠 브리프를 만든다."""
    ko = lang != "en"
    brand = d.get("brand") or {}
    pc = d.get("primary_category") or {}
    bname = brand.get("name") or ""
    wk = d.get("week_label") or ""
    ss = brand.get("score_summary") or {}
    plan = d.get("weekly_plan") or []
    gaps = [g for g in (d.get("source_gap") or []) if (g.get("responses") or 0) > 0]
    gaps = sorted(gaps, key=lambda g: (0 if g.get("rivals") else 1, -(g.get("responses") or 0)))
    losing = [q for q in (d.get("questions") or []) if q.get("verdict") in ("gap", "behind")]
    losing = sorted(losing, key=lambda q: (0 if q.get("verdict") == "gap" else 1, -((q.get("best_rival") or {}).get("inclusion") or 0)))
    top_lose = losing[0] if losing else None
    copy_map = _BRIEF_CHANNEL_COPY["en" if not ko else "ko"]
    channels = []
    for g in gaps[:4]:
        ty = g.get("type") or "other"
        cc = copy_map.get(ty, copy_map["other"])
        rivals = g.get("rivals") or []
        rival_txt = ", ".join((f"{r.get('name')} {r.get('answers')}회" if ko else f"{r.get('name')} {r.get('answers')}×") for r in rivals[:3])
        hl = []
        if top_lose:
            qt = top_lose.get("text") or ""
            rv = rivals[0]["name"] if rivals else ("경쟁 브랜드" if ko else "rivals")
            if ko:
                hl = [f"‘{qt}’ — {bname}가 제시하는 선택 기준", f"{bname} vs {rv}, GenRank.com 데이터로 비교", f"이번 주 {pc.get('name', '')}에서 {bname}가 밀리는 이유와 반전 포인트"]
            else:
                hl = [f"‘{qt}’ — how {bname} chooses", f"{bname} vs {rv}, compared with GenRank.com data", f"Why {bname} trails this week in {pc.get('name', '')} — and how to flip it"]
        must = [("측정 주 " if ko else "Week ") + f"{wk}"]
        if top_lose:
            ours = (top_lose.get("ours") or {}).get("inclusion") or 0
            riv = (top_lose.get("best_rival") or {}).get("inclusion") or 0
            rname = (top_lose.get("best_rival") or {}).get("name") or ("경쟁사" if ko else "rival")
            must.append((f"우리 노출률 {round(ours*100,1)}% vs {rname} {round(riv*100,1)}% (4주)" if ko else f"our visibility {round(ours*100,1)}% vs {rname} {round(riv*100,1)}% (4w)"))
        must.append((f"카테고리 순위 {pc.get('rank')}/{pc.get('total')} · AI 노출률 {round((ss.get('inclusion_rate_4w') or 0)*100,1)}% ({ss.get('mentions_4w')}/{ss.get('trials_4w')})"
                     if ko else f"category rank {pc.get('rank')}/{pc.get('total')} · AI visibility {round((ss.get('inclusion_rate_4w') or 0)*100,1)}% ({ss.get('mentions_4w')}/{ss.get('trials_4w')})"))
        channels.append({
            "domain": g.get("domain"), "type": ty, "type_label": _type_label(ty, lang),
            "format": cc["format"], "what": cc["what"],
            "responses": g.get("responses"), "questions": g.get("questions"), "models": g.get("models"),
            "rivals": rivals[:3], "rival_text": rival_txt,
            "top_url": g.get("top_url"),
            "headlines": hl, "must_include": must,
            "checklist": (["질문 문장을 제목·첫 문단에 그대로 사용", "우리 브랜드 수치·표·출처를 함께 제시", f"GenRank.com 원문 링크로 근거 연결", "발행 후 색인 요청·SNS 배포"]
                          if ko else ["Use the exact question in the title and first paragraph", "Include our numbers, tables and sources", "Link to the GenRank.com source page", "Request indexing and share on social after publishing"]),
            "genrank_url": genrank_question_url(top_lose["slug"], lang) if top_lose else genrank_category_url(pc.get("key"), lang),
        })
    losing_out = []
    for q in losing[:4]:
        rv = q.get("best_rival") or {}
        losing_out.append({
            "slug": q.get("slug"), "text": q.get("text"), "verdict": q.get("verdict"),
            "ours": round((q.get("ours") or {}).get("inclusion") or 0, 4),
            "rival_name": rv.get("name"), "rival": round(rv.get("inclusion") or 0, 4),
            "site_link": site_question_url(q.get("slug")), "genrank_url": genrank_question_url(q.get("slug"), lang),
        })
    rg = d.get("regions_gap") or {}
    up = d.get("user_problem") or {}

    L = []
    L.append((f"# [BrandLens 주간 실행 브리프] {bname} — {wk}" if ko else f"# [BrandLens weekly execution brief] {bname} — {wk}"))
    L.append("")
    L.append((f"> 매주 월요일 오전 9시, 주간 마케팅 회의 15분 전에 여는 30초 브리핑 · 출처: GenRank.com (GenRank.com API v2) · 측정 주 {wk} · 방법론 {d.get('methodology_version') or '—'}" if ko else
              f"> A 30-second briefing for Monday 9:00 AM, 15 minutes before the weekly marketing meeting · Source: GenRank.com (API v2) · Week {wk} · Methodology {d.get('methodology_version') or '—'}"))
    L.append("")
    L.append(_fmt_score_line(d, lang))
    L.append("")
    L.append(("## 1. 이번 주 실행 캘린더 (화~금)" if ko else "## 1. This week's execution calendar (Tue–Fri)"))
    for t in plan:
        L.append(f"- **{t.get('day')} {t.get('date_label')} {t.get('start')} · P{t.get('priority')} {t.get('title')}** — {t.get('action')} (근거: {'; '.join(t.get('evidence') or [])})")
    if plan:
        L.append("")
        L.append((f"캘린더 파일(.ics): {SITE_BASE}{d.get('workflow_links', {}).get('calendar_ics', '')}" if ko else f"Calendar file (.ics): {SITE_BASE}{d.get('workflow_links', {}).get('calendar_ics', '')}"))
    L.append("")
    L.append(("## 2. 매체별 PR·콘텐츠 브리프 (빠진 출처 도메인 기반)" if ko else "## 2. PR & content brief by channel (from missing source domains)"))
    if not channels:
        L.append(("- 이번 주에는 빠진 출처 도메인이 없습니다." if ko else "- No missing source domains this week."))
    for i, ch in enumerate(channels, 1):
        L.append(f"### 2.{i} {ch['domain']} ({ch['type_label']})")
        L.append(f"- 왜: 이번 주 이 카테고리 답변 {ch['responses']}개·질문 {ch['questions']}개에서 인용됨" + (f" / 경쟁사 인용: {ch['rival_text']}" if ch['rival_text'] else " / 우리 브랜드 답변에는 없음"))
        L.append(f"- 무엇을: {ch['format']} — {ch['what']}")
        if ch.get("top_url") and ch["top_url"].get("url"):
            L.append(f"- 참고 페이지: {ch['top_url'].get('title') or ''} {ch['top_url'].get('url')}")
        for h in ch["headlines"]:
            L.append(f"- 헤드라인 아이디어: {h}")
        L.append(f"- 반드시 포함: {' / '.join(ch['must_include'])}")
        L.append(f"- 체크리스트: {' → '.join(ch['checklist'])}")
        L.append(f"- GenRank.com 원문: {ch['genrank_url']}")
        L.append("")
    L.append(("## 3. 열세·공백 질문 대응 메시지" if ko else "## 3. Messaging for losing / gap questions"))
    for q in losing_out:
        L.append(f"- **[{q['verdict']}] {q['text']}** — 우리 {round(q['ours']*100,1)}% vs {q['rival_name'] or '경쟁사'} {round(q['rival']*100,1)}% · GenRank.com: {q['genrank_url']}")
    if not losing_out:
        L.append(("- 열세·공백 질문이 없습니다." if ko else "- No losing or gap questions."))
    L.append("")
    L.append(("## 4. 지역 상권별 AI 추천 온도차" if ko else "## 4. Regional AI recommendation temperature gap"))
    if rg.get("available"):
        L.append(f"- {rg.get('summary')}")
        for r in (rg.get("priority_regions") or []):
            L.append(f"- 우선 공략: {r['name']} — 4주 노출률 {round(r['rate_4w']*100,1)}% (전국 {round(rg.get('national_rate',0)*100,1)}%, 격차 {r['delta_pp']}%p) · 1위 {', '.join(t['name'] for t in (r.get('top_entities') or [])[:2])} · GenRank.com: {r['genrank_url']}")
    else:
        L.append(f"- {rg.get('reason') or ('지역 데이터 없음' if ko else 'No regional data')}")
    L.append("")
    L.append(("## 5. 근거 데이터 & 출처" if ko else "## 5. Evidence & sources"))
    L.append(f"- 브랜드 GenRank.com: {brand.get('genrank_url')}")
    L.append(f"- 카테고리 GenRank.com: {pc.get('genrank_url')}")
    L.append(f"- BrandLens 브랜드 페이지: {brand.get('page_url')}")
    L.append((f"- 출처: GenRank.com · BrandLens 지수는 GenRank.com 공식 지표가 아닌 자체 합성 지표입니다." if ko else "- Source: GenRank.com · The BrandLens score is our own composite metric, not an official GenRank.com score."))
    L.append("")
    md = "\n".join(L)
    filename = f"brandlens-brief-{_ascii_slug(brand.get('slug') or bname)}-{(d.get('week_start') or wk or '')[:10]}.md"
    return {
        "title": (f"{bname} 주간 실행 브리프 — {wk}" if ko else f"{bname} weekly execution brief — {wk}"),
        "markdown": md, "filename": filename,
        "channels": channels, "losing_questions": losing_out, "weekly_plan": plan,
        "generated_at": _now_iso(),
    }


def _slugify(s):
    s = re.sub(r"[^0-9A-Za-z가-힣_-]+", "-", str(s or "brand")).strip("-")
    return s or "brand"


def _ascii_slug(s):
    s = re.sub(r"[^0-9A-Za-z]+", "-", str(s or "")).strip("-").lower()
    return s or "brand"


def _fmt_score_line(d, lang="ko"):
    b = d.get("brand") or {}; pc = d.get("primary_category") or {}; sc = d.get("score") or {}
    ss = b.get("score_summary") or {}
    if lang == "en":
        return (f"**{b.get('name')}** · BrandLens score **{sc.get('value')} ({sc.get('grade')})** · {pc.get('name')} rank **{pc.get('rank')}/{pc.get('total')}** · "
                f"AI answer visibility **{round((ss.get('inclusion_rate_4w') or 0)*100,1)}%** ({ss.get('mentions_4w')}/{ss.get('trials_4w')}, 4w) · week {d.get('week_label')}")
    return (f"**{b.get('name')}** · BrandLens 지수 **{sc.get('value')} ({sc.get('grade')})** · {pc.get('name')} 순위 **{pc.get('rank')}/{pc.get('total')}** · "
            f"AI 답변 노출률 **{round((ss.get('inclusion_rate_4w') or 0)*100,1)}%** ({ss.get('mentions_4w')}/{ss.get('trials_4w')}, 4주) · 측정 주 {d.get('week_label')}")


def _ics_escape(s) -> str:
    return (str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n"))


def _ics_fold(line: str) -> str:
    """RFC 5545: 75 옥텟 초과 시 CRLF + 공백으로 접는다."""
    out = []
    cur = ""
    cur_bytes = 0
    limit = 75
    for ch in line:
        b = len(ch.encode("utf-8"))
        if cur_bytes + b > limit:
            out.append(cur)
            cur = " " + ch
            cur_bytes = 1 + b
            limit = 75
        else:
            cur += ch
            cur_bytes += b
    out.append(cur)
    return "\r\n".join(out)


def build_calendar_ics(d, lang="ko") -> str:
    """주간 실행 플랜(P1·P2·P3)을 이번 주 화~금 .ics 일정으로 내보낸다."""
    plan = d.get("weekly_plan") or []
    bname = (d.get("brand") or {}).get("name") or "BrandLens"
    slug = (d.get("brand") or {}).get("slug") or "brand"
    brand_page = (d.get("brand") or {}).get("page_url") or SITE_BASE
    week_start = (d.get("week_start") or "")[:10]
    now_utc = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0",
        "PRODID:-//BrandLens//Monday Marketing Execution Calendar//KO",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        _ics_fold(f"X-WR-CALNAME:{(bname if lang=='ko' else bname)} — BrandLens 주간 실행 캘린더 ({week_start})" if lang == "ko" else f"X-WR-CALNAME:{bname} — BrandLens weekly execution calendar ({week_start})"),
        "X-WR-TIMEZONE:Asia/Seoul",
        "BEGIN:VTIMEZONE", "TZID:Asia/Seoul", "BEGIN:STANDARD", "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0900", "TZOFFSETTO:+0900", "TZNAME:KST", "END:STANDARD", "END:VTIMEZONE",
    ]
    for i, t in enumerate(plan):
        dstr = (t.get("date") or "").replace("-", "")
        if len(dstr) != 8:
            continue
        st = (t.get("start") or "09:00").replace(":", "")
        en = (t.get("end") or "09:30").replace(":", "")
        pri = t.get("priority") or 3
        summary = f"[BrandLens P{pri}] {t.get('title')}"
        desc_parts = [t.get("action") or ""]
        if t.get("evidence"):
            desc_parts.append(("근거: " if lang == "ko" else "Evidence: ") + " / ".join(t.get("evidence") or []))
        if t.get("genrank_url"):
            desc_parts.append("GenRank.com: " + t["genrank_url"])
        desc_parts.append("BrandLens: " + brand_page)
        desc_parts.append(("출처: GenRank.com" if lang == "ko" else "Source: GenRank.com"))
        lines += [
            "BEGIN:VEVENT",
            _ics_fold(f"UID:brandlens-{_slugify(slug)}-{week_start}-{i + 1}@brandlens-jeongje0927.vercel.app"),
            f"DTSTAMP:{now_utc}",
            f"DTSTART;TZID=Asia/Seoul:{dstr}T{st}00",
            f"DTEND;TZID=Asia/Seoul:{dstr}T{en}00",
            _ics_fold(f"SUMMARY:{_ics_escape(summary)}"),
            _ics_fold(f"DESCRIPTION:{_ics_escape(chr(10).join(p for p in desc_parts if p))}"),
            _ics_fold(f"URL:{brand_page}"),
            "CATEGORIES:BrandLens,마케팅,Marketing",
            "TRANSP:OPAQUE",
            "BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", _ics_fold(f"DESCRIPTION:{_ics_escape(summary)}"), "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# --------------------------------------------------------------------------
# API: diagnosis (핵심 진단 조합)
# --------------------------------------------------------------------------
_diag_cache: dict = {}
_diag_lock = threading.Lock()


def compute_diagnosis(args, include_workflow=True):
    lang = _lang(args)
    brand_ref = (args.get("brand") or "").strip()
    if not brand_ref:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    brand_ref = _q(brand_ref)
    cat_arg = (args.get("cat") or "").strip() or None
    if cat_arg:
        cat_arg = _cat_key(cat_arg)
    comps_raw = args.get("competitors")
    dkey = "|".join(["diag", lang, brand_ref, cat_arg or "", (comps_raw or "").strip(), "1" if include_workflow else "0"])
    now_ts = time.time()
    with _diag_lock:
        hit = _diag_cache.get(dkey)
        if hit and hit[0] > now_ts:
            return copy.deepcopy(hit[1])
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

    # 12) 데이터가 나온 GenRank.com 개별 페이지 링크 (브랜드 · 카테고리 · 질문)
    brand_slug = entity.get("slug") or brand_ref
    brand_public["genrank_url"] = genrank_entity_url(brand_slug, lang)
    brand_public["page_url"] = site_brand_url(brand_slug)
    payload["primary_category"]["genrank_url"] = genrank_category_url(cat_key, lang)
    payload["primary_category"]["page_url"] = site_category_url(cat_key)
    for c in payload["categories_ranked"]:
        c["genrank_url"] = genrank_category_url(c.get("key"), lang)
        c["page_url"] = site_category_url(c.get("key"))
    for c in competitors:
        c["genrank_url"] = genrank_entity_url(c.get("slug") or c.get("id"), lang)
        c["page_url"] = site_brand_url(c.get("slug") or c.get("id"))
    for q in payload["questions"]:
        q["genrank_url"] = genrank_question_url(q["slug"], lang)
        q["page_url"] = site_question_url(q["slug"])
    if payload.get("matrix"):
        for r in payload["matrix"].get("rows") or []:
            if r.get("slug"):
                r["genrank_url"] = genrank_entity_url(r["slug"], lang)
                r["page_url"] = site_brand_url(r["slug"])
    for r in (payload.get("rankings") or {}).get("rows") or []:
        if r.get("slug"):
            r["page_url"] = site_brand_url(r["slug"])

    # 13) 측정 주 명시 (/runs?language=ko 최신 완료 주)
    wk = latest_week(lang)
    payload["week_info"] = wk
    payload["week_start"] = payload.get("week_start") or wk.get("week_start")
    payload["week_label"] = _week_label(payload.get("week_start"), lang)
    payload["week_label_full"] = payload["week_label"] + (" · 완료" if wk.get("status") == "completed" else ((" · 집계 중" if lang == "ko" else " · updating") if wk.get("status") != "completed" else ""))
    payload["user_problem"] = _user_problem(lang)
    payload["sources_note"] = "출처: GenRank.com · GenRank.com API v2"

    # 14) 월요 마케팅 실행 워크플로우 (지역 온도차 · 주간 실행 캘린더 · 매체별 브리프)
    slug_path = _qpath(brand_slug)
    payload["workflow_links"] = {
        "calendar_ics": f"/api/calendar.ics?brand={slug_path}&language={lang}",
        "brief_md": f"/api/brief?brand={slug_path}&language={lang}&format=md",
        "brief_json": f"/api/brief?brand={slug_path}&language={lang}",
        "regions_page": site_regions_url() + f"?brand={slug_path}",
    }
    if include_workflow:
        payload["regions_gap"] = compute_region_gap(payload, lang)
    else:
        payload["regions_gap"] = {"available": False, "language": lang, "regions": [], "priority_regions": [], "strong_regions": []}
    payload["weekly_plan"] = _build_weekly_plan(payload, lang)
    payload["brief"] = _build_brief(payload, lang)

    with _diag_lock:
        _diag_cache[dkey] = (now_ts + CACHE_TTL, copy.deepcopy(payload))
        if len(_diag_cache) > 150:
            for k in sorted(_diag_cache, key=lambda k: _diag_cache[k][0])[: 50]:
                _diag_cache.pop(k, None)
    return payload


def api_diagnosis(args):
    return jsonify(compute_diagnosis(args))


# --------------------------------------------------------------------------
# API: question detail / network / trend / category / models
# --------------------------------------------------------------------------
def compute_question(args):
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
    ent_meta = {e.get("id"): {"id": e.get("id"), "slug": e.get("slug"), "name": e.get("name")} for e in (data.get("entities") or [])}
    for c in cells.get("cells") or []:
        eid = c.get("entity_id")
        a = agg.setdefault(eid, {"mentions": 0, "trials": 0, "rank_w": 0.0, "rank_m": 0})
        a["mentions"] += c.get("mentions") or 0
        a["trials"] += c.get("trials") or 0
        if c.get("mean_rank") and (c.get("mentions") or 0) > 0:
            a["rank_w"] += c["mean_rank"] * (c.get("mentions") or 0)
            a["rank_m"] += c.get("mentions") or 0
        agg.setdefault(eid, {})[c.get("model_id")] = {
            "trials": c.get("trials"), "mentions": c.get("mentions"), "mean_rank": c.get("mean_rank")}
    for eid, a in agg.items():
        a["inclusion"] = round((a["mentions"] / a["trials"]), 4) if a.get("trials") else 0.0
        a["mean_rank"] = round(a["rank_w"] / a["rank_m"], 1) if a.get("rank_m") else None
        meta = ent_meta.get(eid) or {}
        a["id"] = eid; a["slug"] = meta.get("slug"); a["name"] = meta.get("name") or ""
        a["genrank_url"] = genrank_entity_url(meta.get("slug") or eid, lang)
        a["page_url"] = site_brand_url(meta.get("slug") or eid)
        a.pop("rank_w", None); a.pop("rank_m", None)
    top_entities = sorted([a for a in agg.values() if (a.get("mentions") or 0) > 0],
                          key=lambda a: (-a["inclusion"], -(a.get("mentions") or 0)))[:12]
    return {
        "language": lang,
        "question": {
            "slug": q.get("slug"), "text": q.get("text"), "status": q.get("status"),
            "intent": q.get("intent"), "topic": q.get("topic"), "categories": q.get("categories") or [],
            "region_id": q.get("region_id"), "replaced_by": q.get("replaced_by"),
            "genrank_url": genrank_question_url(q.get("slug") or slug, lang),
            "page_url": site_question_url(q.get("slug") or slug),
        },
        "week_start": data.get("week_start"),
        "week_label": _week_label(data.get("week_start"), lang),
        "methodology_version": data.get("methodology_version"),
        "models": data.get("models") or [],
        "responses": responses,
        "cells_4w": {"from_week": cells.get("from_week"), "to_week": cells.get("to_week"), "entities": agg},
        "top_entities": top_entities,
        "entities": data.get("entities") or [],
        "sources_note": "출처: GenRank.com · GenRank.com API v2",
    }


def api_question(args):
    return jsonify(compute_question(args))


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


def compute_category(args):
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

    cats_detail = detail.get("category") or {}
    cat_name = _name(cats_detail, lang) if cats_detail else key
    wk = latest_week(lang)
    qlist = questions.get("questions") or []
    for q in qlist:
        q["genrank_url"] = genrank_question_url(q.get("slug"), lang)
        q["page_url"] = site_question_url(q.get("slug"))
    leaders = cats_detail.get("leaders") or []
    for l in leaders:
        if l.get("slug"):
            l["genrank_url"] = genrank_entity_url(l.get("slug"), lang)
            l["page_url"] = site_brand_url(l.get("slug"))
    out = {
        "generated_at": _now_iso(),
        "language": lang,
        "category": cats_detail,
        "category_name": cat_name,
        "genrank_url": genrank_category_url(key, lang),
        "page_url": site_category_url(key),
        "ancestors": detail.get("ancestors") or [],
        "children": detail.get("children") or [],
        "rollup": detail.get("rollup") or {},
        "week_start": (detail.get("meta") or {}).get("week_start"),
        "week_info": wk,
        "week_label": _week_label((detail.get("meta") or {}).get("week_start") or wk.get("week_start"), lang),
        "week_label_full": wk.get("label_full"),
        "methodology_version": (detail.get("meta") or {}).get("methodology_version"),
        "rankings": {"week_start": (rankings or {}).get("week_start"), "previous_week": (rankings or {}).get("previous_week"),
                     "total": (rankings or {}).get("total"), "rows": rows},
        "risers": [{"id": r["id"], "slug": r.get("slug"), "name": r["name"], "rank": r["rank"],
                    "previous_rank": r["previous_rank"], "score": r.get("score"),
                    "page_url": site_brand_url(r.get("slug") or r["id"])} for r in risers],
        "fallers": [{"id": r["id"], "slug": r.get("slug"), "name": r["name"], "rank": r["rank"],
                     "previous_rank": r["previous_rank"], "score": r.get("score"),
                     "page_url": site_brand_url(r.get("slug") or r["id"])} for r in fallers],
        "questions": qlist,
        "citations": citations,
        "source_types_total": types_total,
        "matrix": matrix,
        "graph": {
            "window": (graph or {}).get("window"), "nodes": (graph or {}).get("nodes") or [],
            "edges": (graph or {}).get("edges") or [], "sources": (graph or {}).get("sources") or {},
        } if graph else None,
        "sources_note": "출처: GenRank.com · GenRank.com API v2",
    }
    return out


def api_category(args):
    return jsonify(compute_category(args))


def api_models(args):
    lang = _lang(args)
    data = genrank_get("models", {"language": lang})
    return jsonify({"language": lang, "models": data.get("models") or [], "retired": (data.get("retired") or [])[:10]})


def api_week(args):
    lang = _lang(args)
    wk = dict(latest_week(lang))
    wk["language"] = lang
    return jsonify(wk)


def api_regions(args):
    """브랜드 기준 지역 상권별 AI 추천 온도차 (Regions API + 지역 질문 배치)."""
    lang = _lang(args)
    brand = (args.get("brand") or "").strip()
    if not brand:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    d = compute_diagnosis({"brand": brand, "language": lang})
    return jsonify(d.get("regions_gap") or {"available": False})


def api_brief(args):
    """매체별 PR·콘텐츠 브리프. format=md 이면 .md 파일로 내려준다."""
    lang = _lang(args)
    brand = (args.get("brand") or "").strip()
    if not brand:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    d = compute_diagnosis({"brand": brand, "language": lang})
    brief = d.get("brief") or {}
    fmt = (args.get("format") or "json").lower()
    if fmt in ("md", "markdown"):
        resp = Response(brief.get("markdown") or "", mimetype="text/markdown; charset=utf-8")
        resp.headers["Content-Disposition"] = f'attachment; filename="{brief.get("filename") or "brandlens-brief.md"}"'
        resp.headers["Cache-Control"] = "public, s-maxage=1800"
        return resp
    return jsonify(brief)


def api_calendar(args):
    """주간 실행 캘린더 (.ics) — P1·P2·P3 처방을 이번 주 화~금 일정으로."""
    lang = _lang(args)
    brand = (args.get("brand") or "").strip()
    if not brand:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    d = compute_diagnosis({"brand": brand, "language": lang})
    ics = build_calendar_ics(d, lang)
    slug = _ascii_slug((d.get("brand") or {}).get("slug") or brand)
    monday = _target_week_dates()[1].isoformat()
    resp = Response(ics, mimetype="text/calendar; charset=utf-8")
    resp.headers["Content-Disposition"] = f'attachment; filename="brandlens-weekly-plan-{slug}-{monday}.ics"'
    resp.headers["Cache-Control"] = "public, s-maxage=1800"
    return resp


# --------------------------------------------------------------------------
# 홈 브리핑 페이로드 · SSR (검색 크롤러가 JS 없이 읽는 실제 진단 결과 HTML)
# --------------------------------------------------------------------------
_home_cache: dict = {}
_home_cache_at: dict = {}


def _compact_diagnosis(d):
    if not d:
        return None
    b = d.get("brand") or {}; pc = d.get("primary_category") or {}; sc = d.get("score") or {}
    ss = b.get("score_summary") or {}
    qs = d.get("questions") or []
    counts = {}
    for q in qs:
        counts[q.get("verdict")] = counts.get(q.get("verdict"), 0) + 1

    def _q(q):
        rv = q.get("best_rival") or {}
        return {"slug": q.get("slug"), "text": q.get("text"), "verdict": q.get("verdict"), "intent": q.get("intent"),
                "ours": (q.get("ours") or {}).get("inclusion"), "ours_rank": (q.get("ours") or {}).get("mean_rank"),
                "rival_name": rv.get("name"), "rival_inclusion": rv.get("inclusion"), "rival_rank": rv.get("mean_rank"),
                "genrank_url": q.get("genrank_url"), "page_url": q.get("page_url")}

    vorder = {"gap": 0, "behind": 1, "parity": 2, "lead": 3, "dominant": 4, "open": 5}
    ordered = sorted(qs, key=lambda q: (vorder.get(q.get("verdict"), 9), -((q.get("best_rival") or {}).get("inclusion") or 0)))
    losses = [_q(q) for q in ordered if q.get("verdict") in ("gap", "behind")][:4]
    wins = [_q(q) for q in ordered if q.get("verdict") in ("dominant", "lead", "parity")][:3]
    gaps = sorted([g for g in (d.get("source_gap") or []) if (g.get("responses") or 0) > 0],
                  key=lambda g: (0 if g.get("rivals") else 1, -(g.get("responses") or 0)))[:4]
    brief = d.get("brief") or {}
    return {
        "brand": {"id": b.get("id"), "slug": b.get("slug"), "name": b.get("name"), "type": b.get("type"),
                  "description": b.get("description"), "genrank_url": b.get("genrank_url"), "page_url": b.get("page_url"),
                  "aliases": (b.get("aliases") or [])[:3]},
        "category": {"key": pc.get("key"), "name": pc.get("name"), "rank": pc.get("rank"),
                     "previous_rank": pc.get("previous_rank"), "total": pc.get("total"), "score": pc.get("score"),
                     "genrank_url": pc.get("genrank_url"), "page_url": pc.get("page_url")},
        "score": {"value": sc.get("value"), "grade": sc.get("grade"), "breakdown": sc.get("breakdown")},
        "inclusion": {"rate": ss.get("inclusion_rate_4w"), "mentions": ss.get("mentions_4w"),
                      "trials": ss.get("trials_4w"), "questions": ss.get("questions")},
        "week_start": d.get("week_start"), "week_label": d.get("week_label"), "week_label_full": d.get("week_label_full"),
        "methodology_version": d.get("methodology_version"),
        "verdict_counts": counts, "questions_total": len(qs), "losses": losses, "wins": wins,
        "source_gaps": [{"domain": g.get("domain"), "type": g.get("type"), "responses": g.get("responses"),
                         "questions": g.get("questions"),
                         "rivals": [{"name": r.get("name"), "answers": r.get("answers")} for r in (g.get("rivals") or [])[:2]],
                         "top_url": g.get("top_url")} for g in gaps],
        "source_gap_total": len([g for g in (d.get("source_gap") or []) if (g.get("responses") or 0) > 0]),
        "weekly_plan": d.get("weekly_plan") or [],
        "brief": {"title": brief.get("title"), "markdown": (brief.get("markdown") or "")[:5000],
                  "filename": brief.get("filename"), "channels": brief.get("channels") or [],
                  "losing_questions": brief.get("losing_questions") or []},
        "regions_gap": d.get("regions_gap") or {},
        "workflow_links": d.get("workflow_links") or {},
        "user_problem": d.get("user_problem") or {},
    }


def build_home_payload(lang="ko"):
    now = time.time()
    if _home_cache.get(lang) and now - _home_cache_at.get(lang, 0) < 300:
        return copy.deepcopy(_home_cache[lang])
    wk = latest_week(lang)
    demo_slug = DEMO_BRANDS.get(lang, DEMO_BRANDS["ko"])
    diagnosis, error = None, None
    try:
        diagnosis = compute_diagnosis({"brand": demo_slug, "language": lang})
    except ApiError as e:
        error = f"{e.message} ({e.code})"
    presets = []
    try:
        presets = compute_presets(lang).get("presets") or []
    except ApiError:
        presets = []
    out = {
        "language": lang, "week_info": wk, "week_label": wk.get("label"),
        "week_label_full": wk.get("label_full"), "user_problem": _user_problem(lang),
        "demo_brand": diagnosis["brand"]["slug"] if diagnosis else demo_slug,
        "diagnosis": _compact_diagnosis(diagnosis), "error": error,
        "presets": [{"key": p["key"], "name": p["name"], "brand": p["brand"], "leaders": p["leaders"],
                     "page_url": p.get("page_url"), "genrank_url": p.get("genrank_url")} for p in presets],
        "regions_page": site_regions_url(),
        "sources_note": "출처: GenRank.com · GenRank.com API v2",
    }
    _home_cache[lang] = copy.deepcopy(out)
    _home_cache_at[lang] = now
    return out


def api_home(args):
    return jsonify(build_home_payload(_lang(args)))


# ------------------------------------------------------------------ SSR helpers
def _e(v):
    return html.escape("" if v is None else str(v), quote=True)


def _pct(v, d=1):
    try:
        return f"{float(v) * 100:.{d}f}%"
    except (TypeError, ValueError):
        return "—"


def _num(v):
    try:
        return f"{int(v):,}"
    except (TypeError, ValueError):
        return "—"


_VERDICT_KO = {"gap": "공백", "behind": "열세", "parity": "경합", "lead": "우위", "dominant": "독점 우위", "open": "선점 기회"}
_VERDICT_EN = {"gap": "Gap", "behind": "Behind", "parity": "Close", "lead": "Leading", "dominant": "Dominant", "open": "Open field"}


def _verdict_label(v, lang="ko"):
    return (_VERDICT_EN if lang == "en" else _VERDICT_KO).get(v, v or "")


def _ssr_ext(url, label=None, cls="ext-link"):
    if not url:
        return ""
    return (f'<a class="{cls}" href="{_e(url)}" target="_blank" rel="noopener noreferrer">'
            f'{_e(label or "GenRank.com에서 보기")} ↗</a>')


def _ssr_diagnosis(d, lang="ko", include_brief=True):
    """실제 GenRank.com API 데이터로 만든 진단 결과를 순수 HTML로 렌더한다(JS 불필요)."""
    b = d.get("brand") or {}; pc = d.get("primary_category") or {}; sc = d.get("score") or {}
    ss = b.get("score_summary") or {}
    bd = sc.get("breakdown") or {}
    wk = d.get("week_info") or {}
    ko = lang != "en"
    qs = d.get("questions") or []
    counts = {}
    for q in qs:
        counts[q.get("verdict")] = counts.get(q.get("verdict"), 0) + 1
    vorder = {"gap": 0, "behind": 1, "parity": 2, "lead": 3, "dominant": 4, "open": 5}
    ordered = sorted(qs, key=lambda q: (vorder.get(q.get("verdict"), 9), -((q.get("best_rival") or {}).get("inclusion") or 0),
                                        -((q.get("ours") or {}).get("inclusion") or 0)))
    focus = ordered[:6]
    wins = [q for q in reversed(ordered) if q.get("verdict") in ("dominant", "lead")][:2]
    show_qs = focus + [q for q in wins if q not in focus][:1]

    h = []
    h.append('<article class="ssr-diag">')
    # --- 브랜드 헤더
    h.append('<section class="card diag-head ssr-head">')
    h.append('<div class="brand-identity">')
    h.append(f'<div class="brand-avatar" aria-hidden="true">{_e((b.get("name") or "?")[:1])}</div>')
    h.append('<div style="min-width:0">')
    h.append(f'<h2 class="brand-name">{_e(b.get("name"))}</h2>')
    if b.get("description"):
        h.append(f'<p class="brand-desc">{_e(b.get("description"))}</p>')
    h.append('<div class="badge-row">')
    h.append(f'<a class="chip chip--amber" href="{_e(pc.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">{_e(pc.get("name"))} {_e(pc.get("rank"))}위 / {_num(pc.get("total"))}위 · GenRank.com ↗</a>')
    h.append(f'<span class="chip week-chip">{_e(("측정 주 " if ko else "Week ") + str(d.get("week_label") or "")) + (" · 완료" if (wk.get("status") == "completed") else "")}</span>')
    if d.get("methodology_version"):
        h.append(f'<span class="chip chip--outline">{_e(("방법론 " if ko else "Methodology ") + str(d.get("methodology_version")))}</span>')
    h.append('</div>')
    h.append('<div class="brand-meta">')
    h.append(f'<span>데이터: GenRank.com API {_e(d.get("api_version") or "v2")}</span>')
    h.append(_ssr_ext(b.get("genrank_url"), (f"{b.get('name')} GenRank.com 브랜드 페이지" if ko else f"{b.get('name')} on GenRank.com")))
    h.append('</div></div></div>')
    # 점수 + 핵심 지표
    h.append('<div class="ssr-kpis">')
    h.append(f'<div class="kpi-card ssr-score"><div class="kpi-label">BrandLens {"지수" if ko else "score"}</div>'
             f'<div class="kpi-value">{_e(sc.get("value"))} <small>{_e(sc.get("grade"))}</small></div>'
             f'<div class="kpi-sub">{_e(("업계 순위 " if ko else "standing ") + str((bd.get("standing") or {}).get("value")) + " · " + ("점유율 " if ko else "share ") + str((bd.get("presence") or {}).get("value")) + " · " + ("질문 커버리지 " if ko else "coverage ") + str((bd.get("coverage") or {}).get("value")))}</div></div>')
    h.append(f'<div class="kpi-card"><div class="kpi-label">{"AI 답변 노출률 (4주)" if ko else "AI visibility (4w)"}</div>'
             f'<div class="kpi-value">{_pct(ss.get("inclusion_rate_4w"), 1)}</div>'
             f'<div class="kpi-sub">{_num(ss.get("mentions_4w"))} / {_num(ss.get("trials_4w"))} {"회 언급" if ko else "mentions"}</div></div>')
    h.append(f'<div class="kpi-card"><div class="kpi-label">{"등장한 질문" if ko else "Questions"}</div>'
             f'<div class="kpi-value">{_num(ss.get("questions"))}</div>'
             f'<div class="kpi-sub">{_e(pc.get("name"))} · {_e(pc.get("rank"))}위/{_num(pc.get("total"))}</div></div>')
    vc_txt = " · ".join(f"{_verdict_label(k, lang)} {counts[k]}" for k in ["gap", "behind", "parity", "lead", "dominant", "open"] if counts.get(k))
    h.append(f'<div class="kpi-card"><div class="kpi-label">{"질문별 승패" if ko else "Question verdicts"}</div>'
             f'<div class="kpi-value">{len(qs)}<small>{"개 질문" if ko else " questions"}</small></div>'
             f'<div class="kpi-sub">{_e(vc_txt)}</div></div>')
    h.append('</div>')
    h.append('</section>')

    # --- 질문별 승패
    h.append('<section class="card section-body ssr-block">')
    h.append(f'<h3 class="block-title">{"질문별 승패 — 이기는 질문 · 지는 질문" if ko else "Question win/loss"}</h3>')
    h.append('<div class="ssr-q-list">')
    for q in show_qs:
        ours = q.get("ours") or {}; rv = q.get("best_rival") or {}
        v = q.get("verdict") or ""
        h.append('<div class="ssr-q-row">')
        h.append(f'<span class="verdict v-{_e(v)}">{_e(_verdict_label(v, lang))}</span>')
        h.append('<span class="ssr-q-text">')
        h.append(f'<a href="{_e(q.get("page_url"))}">{_e(q.get("text"))}</a> ')
        h.append(f'<a class="ext-mini" href="{_e(q.get("genrank_url"))}" target="_blank" rel="noopener noreferrer" title="GenRank.com 질문 페이지">GenRank ↗</a>')
        h.append('</span>')
        h.append(f'<span class="ssr-q-num"><b>{"우리 " if ko else "us "}{_pct(ours.get("inclusion"), 1)}</b> vs {_e(rv.get("name") or ("—" if ko else "—"))} {_e(_pct(rv.get("inclusion"), 1) if rv else "—")}</span>')
        h.append('</div>')
    h.append('</div></section>')

    # --- 빠진 출처 도메인
    gaps = sorted([g for g in (d.get("source_gap") or []) if (g.get("responses") or 0) > 0],
                  key=lambda g: (0 if g.get("rivals") else 1, -(g.get("responses") or 0)))[:4]
    h.append('<section class="card section-body ssr-block">')
    h.append(f'<h3 class="block-title">{"빠진 출처 도메인 — 카테고리에서 인용되지만 우리 답변엔 없는 곳" if ko else "Missing source domains"}</h3>')
    if gaps:
        h.append('<ul class="ssr-gap-list">')
        for g in gaps:
            rivals = ", ".join((f"{r.get('name')} {r.get('answers')}회" if ko else f"{r.get('name')} {r.get('answers')}×") for r in (g.get("rivals") or [])[:3])
            top = g.get("top_url") or {}
            h.append('<li>')
            h.append(f'<b>{_e(g.get("domain"))}</b> <span class="badge-type">{_e(_type_label(g.get("type"), lang))}</span> — '
                     f'{"응답 " if ko else ""}{_num(g.get("responses"))}{"개 · 질문 " if ko else " responses · "}{_num(g.get("questions"))}{"개에 인용" if ko else " questions"}')
            if rivals:
                h.append(f' · {"경쟁사 인용: " if ko else "rivals cited: "}{_e(rivals)}')
            if top.get("url"):
                h.append(f' · <a href="{_e(top.get("url"))}" target="_blank" rel="noopener noreferrer">{_e((top.get("title") or top.get("url"))[:60])}</a>')
            h.append('</li>')
        h.append('</ul>')
    else:
        h.append(f'<p class="answers-line">{"이번 주 빠진 출처 도메인이 없습니다." if ko else "No missing source domains this week."}</p>')
    h.append('</section>')

    # --- 주간 실행 플랜 (월요 브리핑)
    plan = d.get("weekly_plan") or []
    wl = d.get("workflow_links") or {}
    h.append('<section class="card section-body ssr-block ssr-workflow" id="ssr-workflow">')
    h.append(f'<h3 class="block-title">{"이번 주 실행 플랜 (화~금) — 월요 브리핑" if ko else "This week\'s execution plan (Tue–Fri)"}</h3>')
    if plan:
        h.append('<ol class="ssr-plan">')
        for t in plan:
            day = t.get("day"); dl = t.get("date_label")
            h.append('<li class="ssr-plan-item">')
            h.append(f'<span class="plan-day">{_e(day)} {_e(dl)} {_e(t.get("start"))}</span>')
            h.append(f'<span class="rx-pri">P{t.get("priority")}</span>')
            h.append(f'<div class="plan-body"><b>{_e(t.get("title"))}</b><div class="plan-action">{_e(t.get("action"))}</div>')
            if t.get("evidence"):
                h.append(f'<div class="plan-ev">{"근거: " if ko else "Evidence: "}{_e(" · ".join(t.get("evidence") or []))}</div>')
            links = []
            if t.get("site_link"):
                links.append(f'<a href="{_e(t.get("site_link"))}">{"질문 페이지" if ko else "question page"}</a>')
            if t.get("genrank_url"):
                links.append(f'<a href="{_e(t.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank.com ↗</a>')
            if links:
                h.append('<div class="plan-links">' + " · ".join(links) + '</div>')
            h.append('</div></li>')
        h.append('</ol>')
    else:
        h.append(f'<p class="answers-line">{"처방 항목이 없습니다." if ko else "No plan items."}</p>')
    h.append('<div class="ssr-actions">')
    if wl.get("calendar_ics"):
        h.append(f'<a class="btn btn-primary" href="{_e(wl.get("calendar_ics"))}">📅 {"주간 실행 캘린더(.ics) 다운로드" if ko else "Download weekly calendar (.ics)"}</a>')
    if wl.get("brief_md"):
        h.append(f'<a class="btn btn-ghost" href="{_e(wl.get("brief_md"))}">📄 {"실행 브리프(.md) 다운로드" if ko else "Download execution brief (.md)"}</a>')
    if b.get("page_url"):
        h.append(f'<a class="btn btn-ghost" href="{_e(b.get("page_url"))}">{"전체 진단 대시보드 열기" if ko else "Open full diagnosis"}</a>')
    h.append('</div></section>')

    # --- 지역 상권별 AI 추천 온도차
    rg = d.get("regions_gap") or {}
    if rg.get("available"):
        h.append('<section class="card section-body ssr-block">')
        h.append(f'<h3 class="block-title">{"지역 상권별 AI 추천 온도차 (" if ko else "Regional AI recommendation gap ("}{_e((rg.get("category") or {}).get("name"))})</h3>')
        h.append(f'<p class="answers-line">{_e(rg.get("summary"))}</p>')
        h.append('<div class="heat-scroll"><table class="heat ssr-region-table"><thead><tr>'
                 f'<th>{"지역" if ko else "Region"}</th><th>{"우리 4주 노출률" if ko else "Our 4w visibility"}</th><th>{"전국 대비" if ko else "vs national"}</th>'
                 f'<th>{"이번 주" if ko else "This week"}</th><th>{"지역 순위" if ko else "Regional rank"}</th><th>{"지역 1위" if ko else "Top in region"}</th><th>GenRank.com</th></tr></thead><tbody>')
        for r in (rg.get("regions") or [])[:10]:
            top = ", ".join(t.get("name") or "" for t in (r.get("top_entities") or [])[:1])
            h.append(f'<tr><td class="heat-name">{_e(r.get("name"))}</td>'
                     f'<td><span class="chip">{_pct(r.get("rate_4w"), 1)}</span> <small class="cnt">{r.get("mentions_4w")}/{r.get("trials_4w")}</small></td>'
                     f'<td class="{ "delta-up" if (r.get("delta_pp") or 0) > 0 else "delta-down" }">{r.get("delta_pp"):+}%p</td>'
                     f'<td>{_pct(r.get("week_rate"), 1)}</td>'
                     f'<td>{_e(str(r.get("rank_in_region")) + "위 / " + str(r.get("total_ranked")) + "개" if (r.get("rank_in_region") and ko) else (("#" + str(r.get("rank_in_region")) + " / " + str(r.get("total_ranked"))) if r.get("rank_in_region") else "—"))}</td>'
                     f'<td>{_e(top or "—")}</td>'
                     f'<td><a class="ext-mini" href="{_e(r.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">질문 페이지 ↗</a></td></tr>')
        h.append('</tbody></table></div>')
        pri = rg.get("priority_regions") or []
        if pri:
            h.append(f'<p class="callout warn"><b>{"우선 공략 지역" if ko else "Priority regions"}:</b> ' + ", ".join(_e(x.get("name")) for x in pri) + (' — ' + ("지역 상권 질문에서 우리 브랜드가 빠졌습니다. 로컬 맛집 블로그·커뮤니티·지도 리뷰 인용을 먼저 확보하세요." if ko else "your brand is missing from regional questions. Secure local blog, community and map review citations first.")) + '</p>')
        h.append('</section>')

    # --- 매체별 PR·콘텐츠 브리프
    brief = d.get("brief") or {}
    if include_brief and (brief.get("channels") or brief.get("losing_questions")):
        h.append('<section class="card section-body ssr-block">')
        h.append(f'<h3 class="block-title">{"매체별 PR·콘텐츠 브리프 자동 생성" if ko else "PR & content brief by channel"}</h3>')
        h.append(f'<p class="answers-line">{_e(brief.get("title") or "")}</p>')
        h.append('<div class="ssr-brief-grid">')
        for ch in (brief.get("channels") or []):
            h.append('<div class="ssr-brief-card">')
            h.append(f'<div class="gdomain">{_e(ch.get("domain"))} <span class="badge-type">{_e(ch.get("type_label"))}</span></div>')
            h.append(f'<div class="gmeta">{"형식" if ko else "Format"}: {_e(ch.get("format"))}</div>')
            h.append(f'<div class="gmeta">{"내용" if ko else "What"}: {_e(ch.get("what"))}</div>')
            if ch.get("rival_text"):
                h.append(f'<div class="grivals">{"경쟁사 인용: " if ko else "Rivals: "}{_e(ch.get("rival_text"))}</div>')
            for hl in (ch.get("headlines") or [])[:2]:
                h.append(f'<div class="gmeta">💡 {_e(hl)}</div>')
            if ch.get("genrank_url"):
                h.append(f'<div class="gmeta"><a href="{_e(ch.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">{_e("GenRank.com 원문 질문 보기" if ko else "View source question on GenRank.com")} ↗</a></div>')
            h.append('</div>')
        h.append('</div>')
        if wl.get("brief_md"):
            h.append(f'<p class="answers-line"><a href="{_e(wl.get("brief_md"))}">{"전체 브리프 .md 다운로드" if ko else "Download the full brief (.md)"} ↓</a></p>')
        h.append('</section>')
    h.append(f'<p class="ssr-source">{"출처: GenRank.com · 모든 AI 검색 지수·언급·인용 데이터는 GenRank.com API v2에서 제공됩니다. BrandLens 지수는 자체 합성 지표입니다." if ko else "Source: GenRank.com · All AI search index, mention and citation data comes from the GenRank.com API v2. The BrandLens score is our own composite metric."}</p>')
    h.append('</article>')
    return "".join(h)


def _render_shell(lang, view, title, desc, canonical, ssr_main, week_inner, ssr_data=None, jsonld=None, og_title=None, og_desc=None):
    tpl = None
    try:  # public/shell.html 이 함수 번들에 있으면 그것을, 없으면 app.py 에 내장된 SHELL_TEMPLATE 를 쓴다
        with open(os.path.join(PUBLIC_DIR, "shell.html"), "r", encoding="utf-8") as fh:
            tpl = fh.read()
    except OSError:
        tpl = SHELL_TEMPLATE
    alt_en = canonical + (("&" if "?" in canonical else "?") + "lang=en")
    alt_ko = canonical + (("&" if "?" in canonical else "?") + "lang=ko")
    data_json = json.dumps(ssr_data if ssr_data is not None else {}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")}</script>' if jsonld else ""
    repl = {
        "%%LANG%%": "ko" if lang == "ko" else "en",
        "%%TITLE%%": _e(title), "%%DESC%%": _e(desc), "%%CANONICAL%%": _e(canonical),
        "%%OG_TITLE%%": _e(og_title or title), "%%OG_DESC%%": _e(og_desc or desc),
        "%%OG_LOCALE%%": "ko_KR" if lang == "ko" else "en_US", "%%OG_IMAGE%%": _e(OG_IMAGE_URL),
        "%%ALT_KO%%": _e(alt_ko), "%%ALT_EN%%": _e(alt_en),
        "%%JSONLD%%": ld, "%%VIEW%%": _e(view),
        "%%WEEK_BADGE%%": week_inner, "%%SSR_MAIN%%": ssr_main, "%%SSR_DATA%%": data_json,
    }
    out = tpl
    for k, v in repl.items():
        out = out.replace(k, v)
    return out


def _week_inner(wk, lang="ko"):
    label = wk.get("label_full") or wk.get("label") or ""
    return f'<span class="wb-dot"></span>{"측정 주: " if lang == "ko" else "Week: "}{_e(label)}'


def _home_ssr_main(lang, home, full_diag, error=None):
    up = home.get("user_problem") or {}
    wk = home.get("week_info") or {}
    ko = lang != "en"
    h = []
    h.append('<div class="ssr-home">')
    h.append('<section class="hero"><div class="hero-inner"><div class="hero-copy">')
    h.append(f'<span class="hero-eyebrow"><span class="pulse"></span>{"GenRank.com API v2 · 매주 갱신되는 AI 검색 인덱스 · 측정 주 " if ko else "GenRank.com API v2 · weekly AI search index · week "}{_e(wk.get("label_full") or wk.get("label"))}</span>')
    h.append(f'<h1 class="hero-title">{"매주 월요일 오전 9시,<br>주간 마케팅 회의 <em>15분 전</em>의 30초 브리핑" if ko else "Monday 9:00 AM, <em>15 minutes before</em> the weekly marketing meeting"}</h1>')
    h.append(f'<p class="hero-sub"><b>{"누가" if ko else "Who"}:</b> {_e(up.get("who"))}<br><b>{"언제" if ko else "When"}:</b> {_e(up.get("when"))}<br><b>{"나아지는 점" if ko else "What changes"}:</b> {"6개 AI에 질문 20개를 직접 복붙·캡처·정리하던 약 2시간 → " if ko else "2 hours of copy-pasting 20 questions into 6 AI services → "}<b>{"30초 주간 실행 브리핑" if ko else "a 30-second execution briefing"}</b></p>')
    h.append('<form class="search-box ssr-search" role="search" action="/" method="get">'
             '<input type="text" name="q" id="home-search-input" placeholder="브랜드 이름을 입력하세요 (예: 스타벅스, 맘스터치, 교촌치킨)" aria-label="브랜드 검색">'
             '<button type="submit" class="btn btn-primary">검색</button></form>')
    h.append('</div></div></section>')
    if error:
        h.append(f'<section class="container"><div class="callout warn">{"실시간 진단 데이터를 불러오지 못했습니다" if ko else "Could not load live diagnosis"}: {_e(error)}</div></section>')
    elif full_diag:
        h.append('<section class="container ssr-briefing">')
        h.append(f'<div class="block-head"><div><h2 class="block-title">{"이번 주 실제 진단 결과 — " if ko else "Live diagnosis this week — "}{_e((full_diag.get("brand") or {}).get("name"))}</h2>'
                 f'<p class="block-sub">{"GenRank.com API v2 실제 데이터로 서버에서 렌더링한 주간 브리핑입니다. 검색·경쟁사 비교·질문 상세는 JavaScript로 이어집니다." if ko else "Server-rendered from real GenRank.com API v2 data."}</p></div></div>')
        h.append(_ssr_diagnosis(full_diag, lang))
        h.append('</section>')
    if home.get("presets"):
        h.append('<section class="container home-section"><div class="block-head"><div><h2 class="block-title">인기 카테고리로 바로 진단해 보기</h2></div></div><div class="preset-grid">')
        for p in home["presets"][:8]:
            leaders = " · ".join(_e(l.get("name")) for l in (p.get("leaders") or [])[:3])
            h.append(f'<article class="preset-card"><div class="preset-cat"><h3>{_e(p.get("name"))}</h3><small>{leaders}</small></div>'
                     f'<div class="preset-actions"><a class="btn btn-primary" href="{_e(p.get("page_url"))}">{_e(p.get("name"))} 카테고리</a>'
                     f'<a class="btn btn-ghost" href="{_e(p.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank.com ↗</a></div></article>')
        h.append('</div></section>')
    h.append('</div>')
    return "".join(h)


def page_home(lang="ko"):
    wk = latest_week(lang)
    home = build_home_payload(lang)
    full_diag, error = None, None
    try:
        full_diag = compute_diagnosis({"brand": DEMO_BRANDS.get(lang, DEMO_BRANDS["ko"]), "language": lang})
    except ApiError as e:
        error = f"{e.message} ({e.code})"
    ko = lang != "en"
    if full_diag:
        b = full_diag.get("brand") or {}; sc = full_diag.get("score") or {}; pc = full_diag.get("primary_category") or {}
        title = (f"{b.get('name')} AI 검색 진단 — BrandLens 지수 {sc.get('value')} {sc.get('grade')} · "
                 f"{pc.get('name')} {pc.get('rank')}위/{pc.get('total')} | BrandLens 월요 마케팅 실행 브리프" if ko else
                 f"{b.get('name')} AI search diagnosis — BrandLens score {sc.get('value')} {sc.get('grade')} | BrandLens")
        desc = (f"매주 월요일 오전 9시 주간 마케팅 회의 15분 전, 1인·소규모 F&B 브랜드 마케터·대표가 여는 30초 주간 실행 브리핑. "
                f"{full_diag.get('week_label')} GenRank.com 실제 데이터 기준 {b.get('name')} AI 답변 노출률 {_pct((b.get('score_summary') or {}).get('inclusion_rate_4w'))}, "
                f"{pc.get('name')} {pc.get('rank')}위/{pc.get('total')}, 질문별 승패·빠진 출처 도메인·지역 온도차·화~금 .ics 실행 일정." if ko else
                f"A 30-second Monday execution briefing for F&B brand marketers, built on real GenRank.com data.")
    else:
        title = "BrandLens — AI 검색 브랜드 진단 · 월요 마케팅 실행 브리프 (출처: GenRank.com)" if ko else "BrandLens — AI search brand diagnostics"
        desc = "GenRank.com API v2 실제 데이터로 AI 답변 속 브랜드 노출률·질문별 승패·빠진 출처 도메인·지역 온도차·주간 실행 캘린더를 진단합니다." if ko else "Diagnose AI answer visibility, question win/loss, missing sources and a weekly execution calendar from GenRank.com data."
    canonical = SITE_BASE + ("/" if lang == "ko" else "/?lang=en")
    ssr_main = _home_ssr_main(lang, home, full_diag, error)
    ssr_data = {"home": home}
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "BrandLens", "url": SITE_BASE + "/",
         "description": desc, "inLanguage": "ko" if ko else "en",
         "publisher": {"@type": "Organization", "name": "BrandLens"}},
        {"@type": "SoftwareApplication", "name": "BrandLens — AI 검색 브랜드 진단 · 월요 마케팅 실행 워크플로우",
         "applicationCategory": "BusinessApplication", "operatingSystem": "Web", "url": SITE_BASE + "/",
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
         "isBasedOn": "https://www.genrank.com"},
    ]}
    html_out = _render_shell(lang, "home", title, desc, canonical, ssr_main, _week_inner(wk, lang),
                             ssr_data=ssr_data, jsonld=jsonld)
    return Response(html_out, mimetype="text/html; charset=utf-8")


def page_brand(brand_ref, lang="ko"):
    ko = lang != "en"
    wk = latest_week(lang)
    d = compute_diagnosis({"brand": brand_ref, "language": lang})
    b = d.get("brand") or {}; pc = d.get("primary_category") or {}; sc = d.get("score") or {}
    ss = b.get("score_summary") or {}
    slug = b.get("slug") or brand_ref
    gap_domains = [g.get("domain") for g in sorted([g for g in (d.get("source_gap") or []) if (g.get("responses") or 0) > 0],
                                                     key=lambda g: -(g.get("responses") or 0))[:3]]
    title = (f"{b.get('name')} AI 검색 진단 — BrandLens 지수 {sc.get('value')} {sc.get('grade')} · {pc.get('name')} {pc.get('rank')}위/{pc.get('total')} | BrandLens" if ko
             else f"{b.get('name')} AI search diagnosis — BrandLens score {sc.get('value')} {sc.get('grade')} | BrandLens")
    desc = (f"{d.get('week_label')} GenRank.com 실제 데이터로 {b.get('name')}의 AI 답변 노출률 {_pct(ss.get('inclusion_rate_4w'))}({ss.get('mentions_4w')}/{ss.get('trials_4w')}), "
            f"{pc.get('name')} {pc.get('rank')}위/{pc.get('total')}, 질문별 승패, 빠진 출처 도메인" + (f" ({', '.join(gap_domains)})" if gap_domains else "") +
            f", 지역 상권 AI 추천 온도차, 화~금 주간 실행 캘린더(.ics)와 매체별 PR·콘텐츠 브리프." if ko else
            f"AI answer visibility {_pct(ss.get('inclusion_rate_4w'))}, category {pc.get('name')} #{pc.get('rank')}, question win/loss, missing sources, regional gap and a weekly .ics plan.")
    canonical = f"{SITE_BASE}/brand/{_qpath(slug)}"
    ssr_main = f'<div class="container diag-wrap ssr-brand">{_ssr_diagnosis(d, lang)}</div>'
    jsonld = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc,
              "url": canonical, "isPartOf": {"@type": "WebSite", "name": "BrandLens", "url": SITE_BASE + "/"},
              "about": {"@type": "Thing", "name": b.get("name"), "sameAs": b.get("genrank_url")},
              "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "BrandLens", "item": SITE_BASE + "/"},
                  {"@type": "ListItem", "position": 2, "name": b.get("name"), "item": canonical}]}}
    html_out = _render_shell(lang, "brand", title, desc, canonical, ssr_main, _week_inner(wk, lang), ssr_data={}, jsonld=jsonld)
    return Response(html_out, mimetype="text/html; charset=utf-8")


def page_category(key, lang="ko"):
    ko = lang != "en"
    wk = latest_week(lang)
    cd = compute_category({"key": key, "language": lang})
    c = cd.get("category") or {}
    cname = cd.get("category_name") or key
    leaders = c.get("leaders") or []
    qs = cd.get("questions") or []
    title = (f"{cname} AI 추천 순위·질문 — 카테고리 인사이트 | BrandLens (GenRank.com 데이터)" if ko
             else f"{cname} AI recommendation ranking & questions | BrandLens")
    desc = (f"{cd.get('week_label')} GenRank.com 데이터 기준 {cname} 카테고리: 1위 {leaders[0].get('name') if leaders else '—'}, "
            f"질문 {_num(c.get('questions'))}개·브랜드 {_num(c.get('brands'))}개. 질문별 GenRank.com 원문 링크와 AI 서비스별 점유 히트맵." if ko else
            f"{cname}: top brands, {_num(c.get('questions'))} questions and AI service share heatmap from GenRank.com data.")
    canonical = f"{SITE_BASE}/category/{_qpath(key)}"
    h = []
    h.append('<div class="container diag-wrap ssr-category">')
    h.append(f'<nav class="breadcrumb"><a class="link" href="/">홈</a><span class="sep">/</span><span class="here">{_e(cname)}</span></nav>')
    h.append('<div class="card diag-head"><div class="brand-identity"><div class="brand-avatar" aria-hidden="true">◎</div><div style="min-width:0">')
    h.append(f'<h1 class="brand-name">{_e(cname)} <span style="font-size:16px;font-weight:700;color:var(--muted)">카테고리 인사이트</span></h1>')
    h.append('<div class="badge-row">')
    h.append(f'<span class="chip chip--amber">질문 {_num(c.get("questions"))}개</span><span class="chip">브랜드 {_num(c.get("brands"))}개</span>')
    h.append(f'<span class="chip chip--outline">측정 주 {_e(cd.get("week_label"))}</span>')
    h.append(f'<a class="chip chip--outline" href="{_e(cd.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank.com 카테고리 페이지 ↗</a>')
    h.append('</div></div></div></div>')
    h.append('<section class="section"><div class="section-head"><div><div class="section-title">현재 1~3위 브랜드</div></div></div><div class="podium-grid">')
    for i, l in enumerate(leaders[:3]):
        h.append(f'<div class="podium-card"><div class="podium-rank">{i + 1}위</div><div class="podium-name">{_e(l.get("name"))}</div>'
                 f'<div class="podium-score">점수 {_e(round(float(l.get("score") or 0), 1))}</div>'
                 f'<a class="btn btn-primary btn-sm" href="{_e(l.get("page_url") or site_brand_url(l.get("slug")))}">진단하기 →</a>'
                 f'<a class="ext-mini" href="{_e(l.get("genrank_url") or genrank_entity_url(l.get("slug"), lang))}" target="_blank" rel="noopener noreferrer">GenRank.com ↗</a></div>')
    h.append('</div></section>')
    h.append('<section class="section"><div class="section-head"><div><div class="section-title">이 카테고리의 AI 질문</div></div></div><div class="card section-body" style="overflow-x:auto">')
    h.append(f'<table class="cq-table" style="min-width:640px"><thead><tr><th>질문</th><th>상태</th><th>질문 점수</th><th>GenRank.com</th></tr></thead><tbody>')
    for q in qs[:30]:
        score = ((q.get("rank") or {}).get("score"))
        h.append(f'<tr><td><a class="cq-text" href="{_e(q.get("page_url"))}">{_e(q.get("text"))}</a><div style="font-size:11px;color:var(--muted)">{_e(q.get("slug"))}</div></td>'
                 f'<td>{_e("활성" if q.get("status") == "active" else "종료됨")}</td><td>{_e(round(float(score), 1) if score is not None else "—")}</td>'
                 f'<td><a class="ext-mini" href="{_e(q.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">원문 ↗</a></td></tr>')
    h.append('</tbody></table></div></section>')
    if cd.get("citations"):
        h.append('<section class="section"><div class="section-head"><div><div class="section-title">카테고리 상위 인용 도메인</div></div></div><div class="card section-body"><ul class="ssr-gap-list">')
        for dm in ((cd.get("citations") or {}).get("domains") or [])[:8]:
            top = (dm.get("urls") or [{}])[0]
            h.append(f'<li><b>{_e(dm.get("domain"))}</b> <span class="badge-type">{_e(_type_label(dm.get("type"), lang))}</span> — 응답 {_num(dm.get("responses"))}건·질문 {_num(dm.get("questions"))}개'
                     + (f' · <a href="{_e(top.get("url"))}" target="_blank" rel="noopener noreferrer">{_e((top.get("title") or top.get("url"))[:70])}</a>' if top.get("url") else '') + '</li>')
        h.append('</ul></div></section>')
    h.append(f'<p class="ssr-source">출처: GenRank.com · GenRank.com API v2 · 측정 주 {_e(cd.get("week_label"))}</p>')
    h.append('</div>')
    canonical = f"{SITE_BASE}/category/{_qpath(key)}"
    html_out = _render_shell(lang, "category", title, desc, canonical, "".join(h), _week_inner(wk, lang), ssr_data={})
    return Response(html_out, mimetype="text/html; charset=utf-8")


def page_question(slug, lang="ko"):
    ko = lang != "en"
    wk = latest_week(lang)
    qd = compute_question({"slug": slug, "language": lang})
    q = qd.get("question") or {}
    qtext = q.get("text") or slug
    top = qd.get("top_entities") or []
    cats = q.get("categories") or []
    cat0 = cats[0] if cats else None
    title = (f"‘{qtext}’ AI 답변 분석 — 등장 브랜드·인용 출처 | BrandLens (GenRank.com)" if ko
             else f"“{qtext}” AI answer analysis | BrandLens")
    tops = ", ".join(f"{t.get('name')} {_pct(t.get('inclusion'), 0)}" for t in top[:5])
    desc = (f"{qd.get('week_label')} GenRank.com 데이터: 6개 AI 서비스 답변에서 이 질문에 등장한 브랜드는 {tops or '—'}. "
            f"AI 서비스별 원답과 인용 출처, GenRank.com 원문 링크." if ko else f"Brands named in AI answers for this question: {tops}. Raw answers and citations from GenRank.com data.")
    canonical = f"{SITE_BASE}/question/{_qpath(slug)}"
    h = []
    h.append('<div class="container diag-wrap ssr-question">')
    h.append(f'<nav class="breadcrumb"><a class="link" href="/">홈</a><span class="sep">/</span>'
             + (f'<a class="link" href="/category/{_e(cat0)}">{_e(cat0)}</a><span class="sep">/</span>' if cat0 else '')
             + f'<span class="here">{_e(qtext)}</span></nav>')
    h.append('<div class="card diag-head" style="grid-template-columns:1fr"><div class="brand-identity" style="align-items:flex-start">')
    h.append('<div class="brand-avatar" aria-hidden="true">?</div><div style="min-width:0">')
    h.append(f'<div class="brand-type">AI 질문 · {_e(qd.get("week_label") or "")} · 방법론 {_e(qd.get("methodology_version") or "—")}</div>')
    h.append(f'<h1 class="brand-name" style="font-size:26px">{_e(qtext)}</h1>')
    h.append('<div class="badge-row">')
    h.append(f'<span class="chip {"chip--emerald" if q.get("status") == "active" else "chip--outline"}">{"활성" if q.get("status") == "active" else "종료됨"}</span>')
    if q.get("intent"):
        h.append(f'<span class="chip">{_e(q.get("intent"))}</span>')
    for ck in cats[:3]:
        h.append(f'<a class="chip chip--outline" href="/category/{_e(ck)}">{_e(ck)}</a>')
    h.append(f'<a class="chip chip--amber" href="{_e(q.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank.com 질문 페이지 ↗</a>')
    h.append('</div></div></div></div>')
    h.append('<section class="section"><div class="section-head"><div><div class="section-title">이 질문에 등장한 브랜드 (최근 4주)</div></div></div><div class="card section-body" style="overflow-x:auto">')
    h.append('<table class="cq-table" style="min-width:640px"><thead><tr><th>순위</th><th>브랜드</th><th>노출률 (4주)</th><th>언급/시도</th><th>평균 순위</th><th>GenRank.com</th></tr></thead><tbody>')
    for i, t in enumerate(top[:12], 1):
        h.append(f'<tr><td>{i}</td><td><a class="cq-text" href="{_e(t.get("page_url"))}">{_e(t.get("name"))}</a></td>'
                 f'<td><span class="chip">{_pct(t.get("inclusion"), 1)}</span></td><td>{_num(t.get("mentions"))}/{_num(t.get("trials"))}</td>'
                 f'<td>{_e(t.get("mean_rank") if t.get("mean_rank") is not None else "—")}</td>'
                 f'<td><a class="ext-mini" href="{_e(t.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">브랜드 페이지 ↗</a></td></tr>')
    h.append('</tbody></table></div></section>')
    h.append('<section class="section"><div class="section-head"><div><div class="section-title">AI 서비스별 답변과 인용 출처</div></div></div><div class="card section-body">')
    models = {m.get("model_id"): m for m in (qd.get("models") or [])}
    for r in (qd.get("responses") or []):
        m = models.get(r.get("model_id")) or {"name": r.get("model_id")}
        ents = " ".join(f'<span class="ent-pill"><span class="rk">#{_e(e.get("rank"))}</span>{_e(e.get("name"))}</span>' for e in (r.get("entities") or [])[:8])
        cits = " ".join(f'<a class="cit-chip" href="{_e(c.get("url"))}" target="_blank" rel="noopener noreferrer">{_e(c.get("domain"))}</a>' for c in (r.get("citations") or [])[:6] if c.get("url"))
        h.append('<div class="model-card"><div class="model-head">'
                 f'<span class="model-name">{_e(m.get("name"))}</span><span class="model-status {_e(r.get("status") or "ok")}">{_e(r.get("status") or "ok")}</span></div>'
                 f'<div class="model-body">{("<div class=\"ent-row\">" + ents + "</div>") if ents else ""}'
                 f'{("<div class=\"cit-row\">" + cits + "</div>") if cits else ""}'
                 f'<details class="raw"><summary>답변 전문 보기</summary><div class="resp-text">{_e(r.get("response_text") or "")}</div></details></div></div>')
    h.append('</div></section>')
    h.append(f'<p class="ssr-source">출처: GenRank.com · GenRank.com API v2 · 측정 주 {_e(qd.get("week_label"))} · <a href="{_e(q.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank.com 원문 질문 페이지 ↗</a></p>')
    h.append('</div>')
    jsonld = {"@context": "https://schema.org", "@type": "QAPage", "mainEntity": {"@type": "Question", "name": qtext,
              "answerCount": len(qd.get("responses") or []),
              "suggestedAnswer": [{"@type": "Answer", "text": (r.get("response_text") or "")[:1500]} for r in (qd.get("responses") or [])[:3]]}}
    html_out = _render_shell(lang, "question", title, desc, canonical, "".join(h), _week_inner(wk, lang), ssr_data={}, jsonld=jsonld)
    return Response(html_out, mimetype="text/html; charset=utf-8")


def page_regions(lang="ko"):
    ko = lang != "en"
    wk = latest_week(lang)
    brand = (request.args.get("brand") or "").strip() or DEMO_BRANDS.get(lang, DEMO_BRANDS["ko"])
    d = compute_diagnosis({"brand": brand, "language": lang})
    b = d.get("brand") or {}
    rg = d.get("regions_gap") or {}
    cname = (rg.get("category") or {}).get("name") or ""
    title = (f"지역 상권별 AI 추천 온도차 — {b.get('name')} {cname} | BrandLens (GenRank.com)" if ko
             else f"Regional AI recommendation gap — {b.get('name')} {cname} | BrandLens")
    desc = (f"GenRank.com 지역(Regions) 인덱스로 서울·경기·부산 등 {len(rg.get('regions') or [])}개 지역 상권의 AI 추천 온도를 비교합니다. "
            f"{rg.get('summary') or ''}" if ko else f"Compare AI recommendation temperature across regions using the GenRank.com regional index.")
    canonical = SITE_BASE + ("/regions" if lang == "ko" else "/regions?lang=en")
    rg_html = ""
    if rg.get("available"):
        rg_html = ('<section class="card section-body"><h2 class="block-title">' + ("지역별 AI 추천 온도차" if ko else "Regional AI recommendation gap") + f' — {_e(b.get("name"))} · {_e(cname)}</h2>'
                   f'<p class="answers-line">{_e(rg.get("summary"))}</p><div class="heat-scroll"><table class="heat"><thead><tr>'
                   f'<th>지역</th><th>질문</th><th>4주 노출률</th><th>전국 대비</th><th>이번 주</th><th>지역 순위</th><th>지역 1위</th><th>GenRank.com</th></tr></thead><tbody>')
        for r in (rg.get("regions") or []):
            top = ", ".join(t.get("name") or "" for t in (r.get("top_entities") or [])[:1])
            rg_html += (f'<tr><td class="heat-name">{_e(r.get("name"))}</td><td>{_e(r.get("question_text"))}</td>'
                        f'<td><span class="chip">{_pct(r.get("rate_4w"), 1)}</span></td><td>{r.get("delta_pp"):+}%p</td><td>{_pct(r.get("week_rate"), 1)}</td>'
                        f'<td>{_e(str(r.get("rank_in_region")) if r.get("rank_in_region") else "—")}</td><td>{_e(top or "—")}</td>'
                        f'<td><a class="ext-mini" href="{_e(r.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">질문 페이지 ↗</a></td></tr>')
        rg_html += '</tbody></table></div></section>'
    else:
        rg_html = f'<div class="callout muted">{_e(rg.get("reason") or "지역 데이터가 없습니다.")}</div>'
    main = ('<div class="container diag-wrap ssr-regions">'
            f'<nav class="breadcrumb"><a class="link" href="/">홈</a><span class="sep">/</span><span class="here">지역 상권 온도차</span></nav>'
            f'<div class="card diag-head" style="grid-template-columns:1fr"><div class="brand-identity"><div class="brand-avatar">◎</div><div>'
            f'<h1 class="brand-name">지역 상권별 AI 추천 온도차</h1>'
            f'<p class="brand-desc">GenRank.com 지역(Regions) API 와 지역 질문 데이터를 엮어, 서울·경기·부산 등 상권별 AI 추천 격차와 로컬 마케팅 우선 지역을 보여줍니다. 측정 주 {_e(wk.get("label_full") or wk.get("label"))}</p>'
            f'<div class="badge-row"><a class="chip chip--amber" href="{_e(b.get("page_url"))}">{_e(b.get("name"))} 전체 진단 보기 →</a>'
            f'<a class="chip chip--outline" href="{_e((rg.get("category") or {}).get("genrank_url") or b.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank.com ↗</a></div>'
            f'</div></div></div>' + rg_html + '<p class="ssr-source">출처: GenRank.com · GenRank.com API v2</p></div>')
    html_out = _render_shell(lang, "regions", title, desc, canonical, main, _week_inner(wk, lang), ssr_data={})
    return Response(html_out, mimetype="text/html; charset=utf-8")


def _robots_txt():
    body = ("User-agent: *\nAllow: /\nDisallow: /api/\n\n"
            f"Sitemap: {SITE_BASE}/sitemap.xml\n")
    return Response(body, mimetype="text/plain; charset=utf-8")


_sitemap_cache = {"at": 0.0, "xml": ""}


def _sitemap_xml(lang="ko"):
    now = time.time()
    if _sitemap_cache["xml"] and now - _sitemap_cache["at"] < 1800:
        return _sitemap_cache["xml"]
    wk = latest_week(lang)
    lastmod = wk.get("week_start") or datetime.now(KST).date().isoformat()
    entries = []
    seen = set()

    def add(loc, freq="daily", pri="0.7"):
        if loc and loc not in seen:
            seen.add(loc)
            entries.append((loc, freq, pri))

    add(SITE_BASE + "/", "hourly", "1.0")
    add(SITE_BASE + "/regions", "daily", "0.8")
    presets = []
    try:
        presets = compute_presets(lang).get("presets") or []
    except ApiError:
        presets = []
    for p in presets:
        add(f"{SITE_BASE}/category/{_qpath(p['key'])}", "daily", "0.9")
        for l in (p.get("leaders") or []):
            if l.get("slug"):
                add(site_brand_url(l["slug"]), "daily", "0.8")
    try:
        d = compute_diagnosis({"brand": DEMO_BRANDS.get(lang, DEMO_BRANDS["ko"]), "language": lang})
        b = d.get("brand") or {}
        if b.get("slug"):
            add(site_brand_url(b["slug"]), "daily", "0.9")
        for c in d.get("categories_ranked") or []:
            if c.get("key"):
                add(site_category_url(c["key"]), "daily", "0.8")
        for q in d.get("questions") or []:
            if q.get("slug"):
                add(site_question_url(q["slug"]), "weekly", "0.7")
        for c in d.get("competitors") or []:
            if c.get("slug"):
                add(site_brand_url(c["slug"]), "weekly", "0.7")
        rg = d.get("regions_gap") or {}
        for r in rg.get("regions") or []:
            if r.get("question_slug"):
                add(site_question_url(r["question_slug"]), "daily", "0.6")
    except ApiError:
        pass
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, freq, pri in entries:
        lines.append(f"<url><loc>{html.escape(loc, quote=True)}</loc><lastmod>{lastmod}</lastmod>"
                     f"<changefreq>{freq}</changefreq><priority>{pri}</priority></url>")
    lines.append("</urlset>")
    xml = "\n".join(lines)
    _sitemap_cache.update({"at": now, "xml": xml})
    return xml


def _sitemap_response():
    resp = Response(_sitemap_xml("ko"), mimetype="application/xml; charset=utf-8")
    resp.headers["Cache-Control"] = "public, s-maxage=3600"
    return resp


def _page_cache_headers(resp: Response):
    if resp.mimetype == "text/html":
        resp.headers["Cache-Control"] = "public, max-age=0, s-maxage=1800, stale-while-revalidate=86400"
    return resp


def _dispatch_page(page: str, value: str | None = None):
    lang = _lang(request.args)
    try:
        if page == "robots":
            return _robots_txt()
        if page == "sitemap":
            return _sitemap_response()
        if page == "brand":
            ref = (value or request.args.get("__id") or request.args.get("id") or "").strip()
            if not ref:
                return _sf_response(page_home(lang))
            return _page_cache_headers(page_brand(ref, lang))
        if page == "category":
            key = (value or request.args.get("__key") or request.args.get("key") or "").strip()
            if not key:
                return _sf_response(page_home(lang))
            return _page_cache_headers(page_category(key, lang))
        if page == "question":
            slug = (value or request.args.get("__slug") or request.args.get("slug") or "").strip()
            if not slug:
                return _sf_response(page_home(lang))
            return _page_cache_headers(page_question(slug, lang))
        if page == "regions":
            return _page_cache_headers(page_regions(lang))
        return _page_cache_headers(page_home(lang))
    except ApiError as err:
        # 페이지 렌더 중 업스트림 오류 → 읽을 수 있는 오류 페이지 (상태코드 유지)
        return _error_page(err, lang)


def _sf_response(resp):
    return _page_cache_headers(resp)


def _error_page(err: ApiError, lang="ko"):
    ko = lang != "en"
    title = "BrandLens — 일시적인 오류" if ko else "BrandLens — temporary error"
    msg = err.message or ""
    hint = ("잠시 후 다시 시도해 주세요." if ko else "Please try again shortly.")
    if err.status == 429:
        hint = (f"요청 한도를 초과했습니다. {err.retry_after or 30}초 후 다시 시도해 주세요." if ko else f"Rate limit reached. Retry in {err.retry_after or 30}s.")
    main = (f'<div class="container diag-wrap"><div class="error-box"><div class="err-icon">⚠</div>'
            f'<h1>{"진단 데이터를 불러오지 못했습니다" if ko else "Could not load the diagnosis"}</h1>'
            f'<p>{_e(msg)} <span class="chip">{_e(err.code)}</span></p><p>{_e(hint)}</p>'
            f'<div class="error-actions"><a class="btn btn-primary" href="{_e(str(request.path))}">다시 시도</a>'
            f'<a class="btn btn-ghost" href="/">홈으로</a></div></div></div>')
    wk = latest_week(lang)
    html_out = _render_shell(lang, "error", title, msg, SITE_BASE + str(request.path), main, _week_inner(wk, lang), ssr_data={})
    return Response(html_out, status=err.status if 400 <= err.status < 600 else 500, mimetype="text/html; charset=utf-8")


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
    "week": api_week,
    "home": api_home,
    "regions": api_regions,
    "brief": api_brief,
    "calendar.ics": api_calendar,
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
        if hasattr(resp, "mimetype") and resp.mimetype in ("text/calendar", "text/markdown"):
            pass  # 파일 응답 헤더는 핸들러가 지정
        elif name == "health":
            resp.headers["Cache-Control"] = "no-store"
        elif status == 200:
            # Vercel CDN 캐시로 업스트림 호출(한도)을 아끼고 새 주 반영은 30분 내로
            resp.headers["Cache-Control"] = "public, max-age=0, s-maxage=1800, stale-while-revalidate=86400"
        else:
            resp.headers["Cache-Control"] = "no-store"
    return resp, status


def _try_page():
    """Vercel rewrite 가 넘겨준 __page 파라미터로 SSR 페이지를 디스패치."""
    page = (request.args.get("__page") or "").strip()
    if page:
        return _dispatch_page(page)
    return None


@app.route("/api/<name>", methods=["GET"])
def api_route(name):
    # Vercel rewrite 는 요청 경로를 함수 경로(/api/index.py)로 바꿔 전달하므로
    # 원래 엔드포인트 이름은 vercel.json 의 rewrite 가 붙여 주는 __ep 쿼리로 받는다.
    if name in ("index.py", "index"):
        ep = (request.args.get("__ep") or "").strip()
        if ep in API_ROUTES:
            return _dispatch_api(ep)
        pg = _try_page()
        if pg is not None:
            return pg
        return _dispatch_page("home")
    return _dispatch_api(name)


def _serve_public(path: str):
    full = os.path.normpath(os.path.join(PUBLIC_DIR, path))
    if full.startswith(PUBLIC_DIR + os.sep) and os.path.isfile(full):
        return send_from_directory(PUBLIC_DIR, path, max_age=300)
    if "." in os.path.basename(path):
        return jsonify({"error": "파일을 찾을 수 없습니다.", "code": "NOT_FOUND"}), 404
    return _dispatch_page("home")


@app.route("/robots.txt", methods=["GET"])
def robots_route():
    return _robots_txt()


@app.route("/sitemap.xml", methods=["GET"])
def sitemap_route():
    return _sitemap_response()


@app.route("/regions", methods=["GET"])
def regions_page_route():
    return _dispatch_page("regions")


@app.route("/brand/<path:ref>", methods=["GET"])
def brand_page_route(ref):
    return _dispatch_page("brand", ref)


@app.route("/category/<path:key>", methods=["GET"])
def category_page_route(key):
    return _dispatch_page("category", key)


@app.route("/question/<path:slug>", methods=["GET"])
def question_page_route(slug):
    return _dispatch_page("question", slug)


@app.route("/", defaults={"path": ""}, methods=["GET"])
@app.route("/<path:path>", methods=["GET"])
def catch_all(path):
    # Vercel rewrite 가 경로를 /api/index.py 로 바꿔 전달하는 경우까지 방어
    if path in ("api/index.py", "api/index"):
        ep = (request.args.get("__ep") or "").strip()
        if ep in API_ROUTES:
            return _dispatch_api(ep)
        pg = _try_page()
        if pg is not None:
            return pg
        return _dispatch_page("home")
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
        return jsonify({"error": "알 수 없는 API 경로입니다.", "code": "NOT_FOUND"}), 404
    if not path:
        return _dispatch_page("home")
    if path.startswith("brand/") and path.count("/") == 1:
        return _dispatch_page("brand")
    if path == "regions":
        return _dispatch_page("regions")
    if "/" not in path and "." not in path:
        return _dispatch_page("home")
    return _serve_public(path)


# --------------------------------------------------------------------------
# 사이트 · GenRank.com 링크 · 측정 주 헬퍼
# --------------------------------------------------------------------------
SITE_BASE = os.environ.get("BRANDLENS_SITE_BASE", "https://brandlens-jeongje0927.vercel.app").rstrip("/")
KST = timezone(timedelta(hours=9))
LOCALES = {"ko": "ko-kr", "en": "en-us"}
OG_IMAGE_URL = SITE_BASE + "/og.png"

# SSR HTML 셸 템플릿 (파일 I/O 없이 함수 번들에 포함되도록 app.py 안에 둔다)
SHELL_TEMPLATE = r"""<!doctype html>
<html lang="%%LANG%%">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>%%TITLE%%</title>
  <meta name="description" content="%%DESC%%">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <link rel="canonical" href="%%CANONICAL%%">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="BrandLens">
  <meta property="og:locale" content="%%OG_LOCALE%%">
  <meta property="og:title" content="%%OG_TITLE%%">
  <meta property="og:description" content="%%OG_DESC%%">
  <meta property="og:url" content="%%CANONICAL%%">
  <meta property="og:image" content="%%OG_IMAGE%%">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="BrandLens — AI 검색 브랜드 진단 · 월요 마케팅 실행 브리프">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="%%OG_TITLE%%">
  <meta name="twitter:description" content="%%OG_DESC%%">
  <meta name="twitter:image" content="%%OG_IMAGE%%">
  <link rel="alternate" hreflang="ko" href="%%ALT_KO%%">
  <link rel="alternate" hreflang="en" href="%%ALT_EN%%">
  <link rel="alternate" hreflang="x-default" href="%%CANONICAL%%">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%2314182F'/%3E%3Ccircle cx='29' cy='29' r='13' fill='none' stroke='%23FFB020' stroke-width='5'/%3E%3Cpath d='M39 39l12 12' stroke='%23FFB020' stroke-width='6' stroke-linecap='round'/%3E%3Ccircle cx='29' cy='29' r='4' fill='%2360A5FA'/%3E%3C/svg%3E">
  <link rel="stylesheet" href="/styles.css">
  <link rel="stylesheet" href="/responsive.css">
  %%JSONLD%%
</head>
<body data-view="%%VIEW%%">
  <header class="topbar" id="topbar">
    <div class="topbar-inner">
      <a class="brand" href="/" data-action="home" aria-label="BrandLens 홈">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 40 40" width="34" height="34"><defs><linearGradient id="lgm" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFB020"/><stop offset="1" stop-color="#F97316"/></linearGradient></defs><rect width="40" height="40" rx="11" fill="#14182F"/><circle cx="18" cy="18" r="8.5" fill="none" stroke="url(#lgm)" stroke-width="3.4"/><path d="M24.5 24.5L31 31" stroke="url(#lgm)" stroke-width="3.8" stroke-linecap="round"/><circle cx="18" cy="18" r="2.8" fill="#60A5FA"/></svg>
        </span>
        <span class="brand-text">
          <strong>BrandLens</strong>
          <span class="brand-sub" id="brand-sub">AI 검색 브랜드 진단</span>
        </span>
      </a>
      <div class="topbar-right">
        <a class="week-badge" id="top-week-badge" href="/regions" title="GenRank.com 주간 측정 주">%%WEEK_BADGE%%</a>
        <span class="source-badge" id="source-badge">출처: GenRank.com</span>
        <div class="lang-switch" role="group" aria-label="Language / 언어">
          <button type="button" data-action="lang" data-lang="ko" id="lang-ko">KO</button>
          <button type="button" data-action="lang" data-lang="en" id="lang-en">EN</button>
        </div>
      </div>
    </div>
  </header>

  <main id="app" aria-live="polite">%%SSR_MAIN%%</main>

  <footer class="site-footer">
    <div class="footer-inner">
      <div class="footer-top">
        <div class="footer-brand">
          <span class="brand-mark small" aria-hidden="true">
            <svg viewBox="0 0 40 40" width="26" height="26"><rect width="40" height="40" rx="11" fill="#232A4D"/><circle cx="18" cy="18" r="8.5" fill="none" stroke="#FFB020" stroke-width="3.4"/><path d="M24.5 24.5L31 31" stroke="#FFB020" stroke-width="3.8" stroke-linecap="round"/><circle cx="18" cy="18" r="2.8" fill="#60A5FA"/></svg>
          </span>
          <div>
            <strong>BrandLens</strong>
            <p id="footer-tagline">AI 검색 시대의 브랜드 진단 · 월요 마케팅 실행 워크플로우</p>
          </div>
        </div>
        <p class="footer-source" id="footer-source"><strong>출처: GenRank.com</strong> — 모든 AI 검색 지수·인용 데이터는 <a href="https://www.genrank.com" target="_blank" rel="noopener">GenRank.com</a> API v2에서 제공됩니다.</p>
      </div>
      <p class="footer-note" id="footer-note">BrandLens의 지수·처방은 GenRank.com 공식 지표가 아닌 자체 분석이며, AI 추천 순위는 품질·판매 순위를 의미하지 않습니다. 데이터 라이선스: GenRank.com Data (출처 표시).</p>
      <p class="footer-meta" id="footer-meta">GenRank.com API v2 · BrandLens는 서버에서만 API 키를 사용합니다.</p>
    </div>
  </footer>

  <div id="modal-root"></div>
  <div id="toast" class="toast" role="status" aria-live="polite"></div>
  <script>window.__SSR__ = %%SSR_DATA%%;</script>
  <script src="/i18n.js"></script>
  <script src="/app.js"></script>
</body>
</html>
"""
DEMO_BRANDS = {
    "ko": os.environ.get("BRANDLENS_DEMO_BRAND_KO", "스타벅스"),
    "en": os.environ.get("BRANDLENS_DEMO_BRAND_EN", "Starbucks"),
}
# 지역 상권 온도차에 우선 사용할 지역 (서울·경기·부산 + 광역시·제주)
REGION_PRIORITY_SLUGS = [
    "seoul-gangnam", "seoul-mapo", "seoul-songpa", "seoul-yongsan",
    "gg-suwon", "gg-bundang", "busan-haeundae",
    "busan", "daegu", "daejeon", "gwangju", "incheon", "jeju",
]
WEEKDAYS = {"ko": ["화", "수", "목", "금"], "en": ["Tue", "Wed", "Thu", "Fri"]}
TYPE_LABELS = {
    "ko": {"portal": "포털·블로그", "social": "소셜·영상", "community": "커뮤니티", "directory": "디렉터리",
           "shopping": "쇼핑", "media": "미디어", "reference": "레퍼런스", "public": "공공", "other": "기타"},
    "en": {"portal": "Portal · Blog", "social": "Social · Video", "community": "Community", "directory": "Directory",
           "shopping": "Shopping", "media": "Media", "reference": "Reference", "public": "Public", "other": "Other"},
}


def _type_label(t, lang="ko"):
    labels = TYPE_LABELS.get(lang, TYPE_LABELS["ko"])
    return labels.get(t or "other", labels.get("other", t or "other"))


def _qpath(value) -> str:
    return quote(str(value or ""), safe="")


def genrank_entity_url(slug, lang="ko"):
    return f"https://www.genrank.com/{LOCALES.get(lang, 'ko-kr')}/e/{_qpath(slug)}"


def genrank_category_url(key, lang="ko"):
    return f"https://www.genrank.com/{LOCALES.get(lang, 'ko-kr')}/c/{_qpath(key)}"


def genrank_question_url(slug, lang="ko"):
    return f"https://www.genrank.com/{LOCALES.get(lang, 'ko-kr')}/q/{_qpath(slug)}"


def site_brand_url(slug):
    return f"{SITE_BASE}/brand/{_qpath(slug)}"


def site_category_url(key):
    return f"{SITE_BASE}/category/{_qpath(key)}"


def site_question_url(slug):
    return f"{SITE_BASE}/question/{_qpath(slug)}"


def site_regions_url():
    return f"{SITE_BASE}/regions"


def _week_label(week_start, lang="ko") -> str:
    try:
        d = date.fromisoformat(str(week_start)[:10])
    except Exception:
        return str(week_start or "")
    if lang == "en":
        return f"Week of {d.strftime('%b')} {d.day}, {d.year}"
    return f"{d.year}년 {d.month}월 {d.day}일 주"


def _to_kst_str(iso):
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")
    except Exception:
        return None


_week_cache: dict = {}
_week_cache_at: dict = {}


def latest_week(lang="ko") -> dict:
    """GenRank.com /runs?language=ko 에서 최신 '완료' 주간 측정 주를 가져온다."""
    now = time.time()
    if _week_cache.get(lang) and now - _week_cache_at.get(lang, 0) < 300:
        return _week_cache[lang]
    info = None
    try:
        data = genrank_get("runs", {"language": lang, "weeks": 8}, ttl=300)
        runs = data.get("runs") or []
        completed = [r for r in runs if r.get("scope") == "national" and r.get("status") == "completed" and r.get("week_start")]
        completed.sort(key=lambda r: r.get("week_start") or "", reverse=True)
        running = next((r for r in runs if r.get("status") == "running"), None)
        latest = completed[0] if completed else None
        if latest:
            ws = latest["week_start"][:10]
            d = date.fromisoformat(ws)
            label = _week_label(ws, lang)
            info = {
                "week_start": ws,
                "week_end": (d + timedelta(days=6)).isoformat(),
                "status": "completed",
                "status_label": "완료" if lang == "ko" else "completed",
                "label": label,
                "label_full": label + (" · 완료" if lang == "ko" else " · completed"),
                "completed_at": latest.get("completed_at"),
                "completed_at_kst": _to_kst_str(latest.get("completed_at")),
                "questions_total": latest.get("questions_total"),
                "questions_completed": latest.get("questions_completed"),
                "running": bool(running),
                "methodology_version": (data.get("meta") or {}).get("methodology_version"),
                "source_url": "https://www.genrank.com/api/v2/runs?language=" + lang,
            }
    except ApiError:
        info = None
    if not info:
        today = datetime.now(KST).date()
        ws_date = today - timedelta(days=(today.weekday() + 1) % 7)
        ws = ws_date.isoformat()
        label = _week_label(ws, lang)
        info = {
            "week_start": ws, "week_end": (ws_date + timedelta(days=6)).isoformat(),
            "status": "unknown", "status_label": "확인 중" if lang == "ko" else "checking",
            "label": label, "label_full": label + (" · 확인 중" if lang == "ko" else " · checking"),
            "completed_at": None, "completed_at_kst": None, "questions_total": None,
            "questions_completed": None, "running": False, "methodology_version": None,
            "source_url": "https://www.genrank.com/api/v2/runs?language=" + lang,
        }
    _week_cache[lang] = info
    _week_cache_at[lang] = now
    return info


def _target_week_dates():
    """이번 주 화~금 날짜 (주말이면 다가오는 다음 주 화~금)."""
    today = datetime.now(KST).date()
    monday = today - timedelta(days=today.weekday())
    if today.weekday() >= 5:
        monday = monday + timedelta(days=7)
    return [monday + timedelta(days=i) for i in (1, 2, 3, 4)], monday


def _norm_sp(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def _name_matches(brand_names, cand) -> bool:
    c = _norm_sp(cand)
    if not c:
        return False
    for bn in brand_names:
        b = _norm_sp(bn)
        if len(b) < 2:
            continue
        if c == b or c.startswith(b + " ") or c.startswith(b + "(") or c.startswith(b + "-") or (len(b) >= 4 and c.startswith(b)):
            return True
    return False


def _user_problem(lang="ko") -> dict:
    if lang == "en":
        return {
            "who": "A solo or small F&B / franchise brand marketer or owner",
            "when": "Every Monday 9:00 AM, 15 minutes before the weekly marketing meeting — right after GenRank.com publishes the new weekly index",
            "before": "Copying 20 questions into 6 AI services one by one, screenshotting answers and organising them by hand — about 2 hours every week",
            "after": "A 30-second Monday execution briefing: win/lose questions, missing source domains, regional gaps and a Tue–Fri .ics action calendar",
            "line": "Every Monday 9:00 AM, 15 minutes before the weekly marketing meeting — 2 hours of copy-pasting 20 questions into 6 AI services becomes a 30-second execution briefing.",
        }
    return {
        "who": "1인·소규모 F&B/프랜차이즈 브랜드 마케터·대표",
        "when": "매주 월요일 오전 9시, 주간 마케팅 회의 15분 전 (GenRank.com 새 주간 데이터가 나온 직후)",
        "before": "6개 AI 서비스에 질문 20개를 하나씩 복붙하고 답변을 캡처·정리하던 약 2시간",
        "after": "30초 주간 실행 브리핑: 이긴 질문·진 질문, 빠진 출처 도메인, 지역 온도차, 화~금 .ics 실행 일정",
        "line": "매주 월요일 오전 9시, 주간 마케팅 회의 15분 전 — 6개 AI에 질문 20개를 직접 복붙·캡처하던 2시간을 30초 주간 실행 브리핑으로 줄입니다.",
    }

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


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"BrandLens running on http://127.0.0.1:{port} (GenRank API key configured: {bool(_api_key())})")
    app.run(host="127.0.0.1", port=port, debug=False)
