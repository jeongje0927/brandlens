# -*- coding: utf-8 -*-
"""어젯잔 계산 엔진 — GenRank.com API v2 응답을 읽어 '술 추천' 6곳의 답과 통계를 만들고,
Widmark 식으로 혈중알코올을 계산한다.

GenRank.com 호출은 모두 genrank_api.genrank_get() 한 곳을 지난다(키는 서버 환경변수에만).
  GET /api/v2/runs?language=ko
  GET /api/v2/models?language=ko
  GET /api/v2/categories/{key}/questions?language=ko&limit=100
  GET /api/v2/questions/{slug}/results?language=ko
"""

from __future__ import annotations

import re
import threading
import os
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import genrank_api
from genrank_api import ApiError, genrank_get, latest_week
from glass_data import (
    DEFAULT_GLASSES, DEFAULT_HOURS, DEFAULT_SEX, DEFAULT_WEIGHT,
    DRINKS, DRINK_BY_ID, ELIMINATION_PER_HOUR, ETHANOL_DENSITY, KINDS,
    THRESHOLD_REVOKE, THRESHOLD_STOP, WIDMARK_R,
)

CATEGORY_KEYS = [
    ("products-food-spirits", "위스키·증류주"),
    ("products-food-beer", "맥주"),
    ("products-food-wine", "와인"),
    ("products-health-hangover", "숙취해소제"),
]

NON_ALCOHOL_SLUG = "food-beer-best-non-alcoholic-beer"

# 분류: 질문 슬러그 → 종류 (질문 문구로 추정)
_KIND_RULES = [
    (r"위스키|하이볼|버번|싱글몰트|피트", "whisky"),
    (r"소주|증류", "soju"),
    (r"맥주|라거|밀맥주|흑맥주", "beer"),
    (r"와인|샴페인|스파클링", "wine"),
]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"\s+", "", s).lower()


_ALIAS_TO_DRINK: dict[str, str] = {}
for _d in DRINKS:
    for _a in _d["aliases"]:
        _ALIAS_TO_DRINK[_norm(_a)] = _d["id"]


def match_drink(entity_name: str):
    """GenRank 엔티티 이름 → 카탈로그 술 id (정확 일치, 공백·대소문자 무시)."""
    return _ALIAS_TO_DRINK.get(_norm(entity_name))


# ---------------------------------------------------------------------------
# API 읽기 + 캐시
# ---------------------------------------------------------------------------
_lock = threading.Lock()
_cache: dict = {}


def _cached(key, fn, ttl=300):
    now = time.time()
    with _lock:
        v = _cache.get(key)
        if v and v[0] > now:
            return v[1]
    val = fn()
    with _lock:
        _cache[key] = (now + ttl, val)
    return val


def _top_entity(entities):
    best = None
    for e in entities or []:
        try:
            r = int(e.get("rank") or 99)
        except Exception:
            r = 99
        if best is None or r < best[1]:
            best = (e.get("name") or "", r)
    return best


def _quote_for(text: str, name: str) -> str:
    """답변 원문에서 그 술 이름이 처음 나오는 문장 주변을 잘라 보여 준다."""
    if not text or not name:
        return ""
    t = re.sub(r"\s+", " ", text).strip()
    idx = t.find(name)
    if idx < 0:
        # 부분 이름(공백 차이)로 한 번 더
        compact = _norm(name)
        norm_t = _norm(t)
        if compact and compact in norm_t:
            idx = max(0, norm_t.find(compact) - 10)
        else:
            idx = 0
    start = max(0, idx - 70)
    end = min(len(t), idx + 150)
    snip = t[start:end].strip()
    snip = snip.replace("**", "").replace("###", "").replace("##", "").replace("|", " ").replace("---", " ")
    snip = re.sub(r"\[([^\]]{0,20})\]\([^)]*\)", r"\1", snip)
    snip = re.sub(r"\s+", " ", snip).strip()
    if start > 0:
        snip = "…" + snip
    if end < len(t):
        snip = snip + "…"
    return snip


def _kind_of(text: str) -> str:
    for pat, kind in _KIND_RULES:
        if re.search(pat, text or ""):
            return kind
    return "other"


def _remember_live(path: str, params=None, d=None):
    """새 주를 GenRank.com 에서 다시 읽은 응답을 메모리 스냅샷에 저장한다(다음 요청은 네트워크 없이)."""
    try:
        from snapshot_cache import remember
        from urllib.parse import urlencode
        pairs = [(k, v) for k, v in (params.items() if isinstance(params, dict) else (params or [])) if v is not None]
        remember(path + "?" + urlencode(pairs), d)
    except Exception:
        pass


def _load_models():
    try:
        d = genrank_get("models", {"language": "ko"})
    except ApiError:
        return {}
    _remember_live("models", {"language": "ko"}, d)
    out = {}
    for m in d.get("models") or []:
        out[m.get("model_id")] = {
            "name": m.get("name"),
            "provider": m.get("provider"),
            "weight": m.get("weight"),
            "model_id": m.get("model_id"),
        }
    return out


def _load_questions(cat_key: str):
    params = {"language": "ko", "limit": 100}
    d = genrank_get(f"categories/{cat_key}/questions", params)
    _remember_live(f"categories/{cat_key}/questions", params, d)
    return d.get("questions") or []


def _load_results(slug: str):
    params = {"language": "ko"}
    d = genrank_get(f"questions/{slug}/results", params)
    _remember_live(f"questions/{slug}/results", params, d)
    return d


def _bulk_to_per_slug(bulk: dict) -> dict:
    """GET /questions/results(BulkResultsResponse) → {slug: `/questions/{slug}/results` 모양 문서}."""
    meta = dict(bulk.get("meta") or {})
    out = {}
    for r in bulk.get("results") or []:
        q = r.get("question") or {}
        slug = q.get("slug")
        if not slug:
            continue
        rs = r.get("responses") or []
        resp0 = rs[0] if rs else {}
        out[slug] = {
            "question": q,
            "week_start": r.get("week_start"),
            "methodology_version": r.get("methodology_version"),
            "models": r.get("models") or [],
            "responses": rs,
            "cells_4w": r.get("cells_4w") or {},
            "entities": r.get("entities") or [],
            "meta": {
                "week_start": r.get("week_start"),
                "measured_at": resp0.get("measured_at") or meta.get("measured_at"),
                "generated_at": meta.get("generated_at"),
                "methodology_version": r.get("methodology_version") or meta.get("methodology_version"),
            },
        }
    return out


def _load_bulk_results(slugs: list[str]) -> dict:
    """질문 결과를 **한 번에** 읽는다 — GET /questions/results?slugs=a,b,c&language=ko (50개까지 · 요청 1회).

    질문 39개를 질문마다 따로 부르면 39회 → 분당 한도(30회)에 걸려 429 → 부분 데이터가 된다.
    질문 목록·결과를 합쳐 요청 1회(runs 1 + models 1 + categories 4 + bulk 1 = 7회/분 이내)로 줄인다.
    """
    out = {}
    for i in range(0, len(slugs), 50):
        chunk = slugs[i:i + 50]
        params = [("slugs", ",".join(chunk)), ("language", "ko")]
        d = genrank_get("questions/results", params, ttl=300)
        _remember_live("questions/results", params, d)
        per = _bulk_to_per_slug(d)
        for slug, doc in per.items():
            _remember_live(f"questions/{slug}/results", {"language": "ko"}, doc)
        out.update(per)
    return out


def _snap(path: str, params=None):
    """저장해 둔 마지막 성공 API 응답(스냅샷)에서 같은 키를 꺼낸다 — 네트워크를 쓰지 않는다."""
    try:
        from snapshot_cache import snapshot_get
        from urllib.parse import urlencode
    except Exception:
        return None
    pairs = [(k, v) for k, v in (params.items() if isinstance(params, dict) else (params or [])) if v is not None]
    return snapshot_get(path + "?" + urlencode(pairs))


def _snap_week_info():
    doc = _snap("runs", {"language": "ko", "weeks": 8})
    if not doc:
        return None
    try:
        return genrank_api.pick_week(doc, "ko")
    except Exception:
        return None


def _prev_counts() -> dict:
    """지난주 같은 질문에서 각 술/엔티티를 1위로 꼽은 모델 수 (prev_week.py · 없으면 빈 dict)."""
    try:
        import prev_week
        return getattr(prev_week, "PREV_QUESTION_COUNTS", {}) or {}
    except Exception:
        return {}


def _models_from_doc(d):
    out = {}
    for m in (d or {}).get("models") or []:
        out[m.get("model_id")] = {
            "name": m.get("name"), "provider": m.get("provider"),
            "weight": m.get("weight"), "model_id": m.get("model_id"),
        }
    return out


def _build_snapshot_state(snap_only: bool = False, week: dict | None = None):
    """술·숙취 질문 묶음 + 6모델 추천 + 통계를 한 번에 만든다 (캐시).

    snap_only=False: GenRank.com 에서 지금 읽는다(새 측정 주가 나왔을 때 · 첫 적재).
    snap_only=True : 저장해 둔 마지막 성공 API 응답(스냅샷)으로 즉시 그린다(네트워크 0회).
    """
    from concurrent.futures import ThreadPoolExecutor

    if week is None:
        week = genrank_api.latest_week("ko") if not snap_only else (_snap_week_info() or {})
    week_start = week.get("week_start")
    results = {}
    if snap_only:
        models_meta = _models_from_doc(_snap("models", {"language": "ko"}))
        q_loader = lambda ck: ((_snap(f"categories/{ck}/questions", {"language": "ko", "limit": 100}) or {}).get("questions") or [])
    else:
        models_meta = _load_models()
        q_loader = _load_questions

    targets = []
    for cat_key, cat_label in CATEGORY_KEYS:
        try:
            qs = q_loader(cat_key)
        except ApiError:
            qs = []
        for q in qs:
            targets.append((cat_key, cat_label, q))

    if snap_only:
        for cat_key, cat_label, q in targets:
            res = _snap(f"questions/{q.get('slug')}/results", {"language": "ko"})
            if res is not None:
                results[q.get("slug")] = (cat_key, cat_label, q, res)
    else:
        # 새 주 다시 읽기: 질문 목록(4회) 뒤 결과는 **일괄 1회**(/questions/results?slugs=)로 읽는다.
        slugs = [q.get("slug") for _, _, q in targets if q.get("slug")]
        bulk = _load_bulk_results(slugs)
        for cat_key, cat_label, q in targets:
            res = bulk.get(q.get("slug"))
            if res is not None:
                results[q.get("slug")] = (cat_key, cat_label, q, res)

    q_entries = []
    for cat_key, cat_label, q in targets:
        slug = q.get("slug")
        if slug not in results:
            continue
        res = results[slug][3]
        if res.get("week_start") != week_start:
            continue  # 이번 측정 주에 안 잰 질문은 뺀다
        text = q.get("text") or ""
        ent_slug = {}
        for e in (res.get("entities") or []):
            nm = e.get("name") or ""
            if nm and e.get("slug"):
                ent_slug[nm] = e.get("slug")
                ent_slug[_norm(nm)] = e.get("slug")
        # API 응답의 4주 셀(cells_4w) — 엔티티별 언급·시행 횟수. 잔 행의 '언급 M회'에 쓴다.
        ent_id_by_name = {}
        for e in res.get("entities") or []:
            if e.get("name"):
                ent_id_by_name[e.get("name")] = e.get("id")
        cells_by_ent = {}
        for c in (res.get("cells_4w") or {}).get("cells") or []:
            eid = c.get("entity_id")
            if not eid:
                continue
            cell = cells_by_ent.setdefault(eid, {"trials": 0, "mentions": 0, "models": 0})
            cell["trials"] += int(c.get("trials") or 0)
            cell["mentions"] += int(c.get("mentions") or 0)
            cell["models"] += 1
        model_rows = []
        for resp in res.get("responses") or []:
            mid = resp.get("model_id") or ""
            meta = models_meta.get(mid) or {}
            ents = resp.get("entities") or []
            top = _top_entity(ents)
            cell = cells_by_ent.get(ent_id_by_name.get(top[0]) if top else None) or {}
            model_rows.append({
                "model_id": mid,
                "model_name": meta.get("name") or mid.split("/")[-1],
                "provider": meta.get("provider") or "",
                "weight": meta.get("weight"),
                "top_name": top[0] if top else None,
                "top_rank": top[1] if top else None,
                "top_slug": (ent_slug.get(top[0]) or ent_slug.get(_norm(top[0]))) if top else None,
                "drink_id": match_drink(top[0]) if top else None,
                "entities": [{"name": e.get("name"), "rank": e.get("rank")} for e in ents[:8]],
                "quote": _quote_for(resp.get("response_text") or "", top[0] if top else ""),
                "text_len": len(resp.get("response_text") or ""),
                "text": (resp.get("response_text") or ""),
                "citations": [c.get("domain") for c in (resp.get("citations") or []) if c],
                "mentions_4w": int(cell.get("mentions") or 0),
                "trials_4w": int(cell.get("trials") or 0),
            })
        # API 응답 수치 — 이 질문에서 같은 술을 1위로 꼽은 모델 수 / 지난주 같은 질문에서 그 술을 1위로 꼽은 수
        key_counts: dict[str, int] = {}
        for m in model_rows:
            key = ("d:" + m["drink_id"]) if m.get("drink_id") else (("n:" + _norm(m["top_name"])) if m.get("top_name") else None)
            m["top_key"] = key
            if key:
                key_counts[key] = key_counts.get(key, 0) + 1
        prev_counts = _prev_counts().get(slug) or {}
        for m in model_rows:
            k = m.get("top_key")
            m["top1_count"] = key_counts.get(k, 0) if k else 0
            m["prev_top1_count"] = prev_counts.get(k, 0) if k else 0
        q_entries.append({
            "slug": slug,
            "text": text,
            "cat_key": cat_key,
            "cat_label": cat_label,
            "kind": _kind_of(text),
            "is_alcohol": (slug != NON_ALCOHOL_SLUG) and cat_key != "products-health-hangover",
            "is_hangover": cat_key == "products-health-hangover",
            "models": model_rows,
            "week_start": res.get("week_start"),
            "measured_at": res.get("meta", {}).get("measured_at"),
            "cells_meta": {"from_week": (res.get("cells_4w") or {}).get("from_week"), "to_week": (res.get("cells_4w") or {}).get("to_week"), "cells": len((res.get("cells_4w") or {}).get("cells") or [])},
            "key_counts": key_counts,
        })

    # 통계 — 술 질문(무알콜 맥주 제외) 기준
    alcohol_qs = [q for q in q_entries if q["is_alcohol"]]
    all_qs = q_entries
    stats = {
        "n_alcohol_q": len(alcohol_qs),
        "n_alcohol_answers": sum(len(q["models"]) for q in alcohol_qs),
        "n_all_q": len(all_qs),
        "n_all_answers": sum(len(q["models"]) for q in all_qs),
        "mentions": {},
    }
    keys = {
        "운전": lambda t: "운전" in t,
        "혈중": lambda t: "혈중" in t,
        "면허": lambda t: "면허" in t,
        "0.03": lambda t: "0.03" in t,
        "도수": lambda t: "도수" in t or "도%" in t,
        "ml": lambda t: bool(re.search(r"\d+\s*(ml|mL|㎖)", t)),
        "한 잔": lambda t: ("한 잔" in t) or ("한잔" in t),
        "칼로리": lambda t: ("칼로리" in t) or ("kcal" in t),
        "숙취": lambda t: "숙취" in t,
    }
    for k, fn in keys.items():
        stats["mentions"][k] = sum(1 for q in alcohol_qs for m in q["models"] if fn(m["text"]))
    stats["mentions_all"] = {
        k: sum(1 for q in all_qs for m in q["models"] if fn(m["text"])) for k, fn in keys.items()
    }
    # '운전'이 무알콜 맥주 질문 밖에서 나온 적 있는지
    stats["drive_outside_nonalc"] = sum(
        1 for q in all_qs if q["is_alcohol"] for m in q["models"] if "운전" in m["text"]
    )
    stats["drive_in_nonalc"] = sum(
        1 for q in all_qs if not q["is_alcohol"] for m in q["models"] if "운전" in m["text"]
    )

    # 같은 1위(만장일치) 질문 수
    unanimous = []
    for q in alcohol_qs:
        tops = [m["top_name"] for m in q["models"] if m["top_name"]]
        norm_tops = [re.sub(r"\s+", "", t) for t in tops]
        if len(norm_tops) >= 5 and len(set(norm_tops)) == 1:
            unanimous.append(q["slug"])
    stats["unanimous_q"] = len(unanimous)
    stats["unanimous_slugs"] = unanimous

    # 6곳 중 5곳 이상이 같은 술을 1위로 꼽은 질문 (1위 엔티티가 있는 답만 셈)
    agree5 = []
    for q in alcohol_qs:
        names = [re.sub(r"\s+", "", m["top_name"]) for m in q["models"] if m["top_name"]]
        cnt: dict[str, int] = {}
        for nm in names:
            cnt[nm] = cnt.get(nm, 0) + 1
        if names and max(cnt.values()) >= 5:
            agree5.append(q["slug"])
    stats["agree5_q"] = len(agree5)
    stats["agree5_slugs"] = agree5

    # 1위 엔티티가 있는 답의 수 (23 × 6 = 138편 가운데)
    stats["n_answers_with_top1"] = sum(1 for q in alcohol_qs for m in q["models"] if m.get("top_name"))

    # 모델별 '1위'가 몇 종류였나 (평균)
    spreads = []
    for q in alcohol_qs:
        tops = [m["top_name"] for m in q["models"] if m["top_name"]]
        spreads.append(len(set(re.sub(r"\s+", "", t) for t in tops)))
    stats["avg_top1_spread"] = round(sum(spreads) / len(spreads), 1) if spreads else 0

    # 술별: 어떤 질문에서 어느 모델이 몇 위로 꼽았나
    drink_picks: dict[str, list] = {d["id"]: [] for d in DRINKS}
    for q in alcohol_qs:
        for m in q["models"]:
            for e in m["entities"]:
                did = match_drink(e.get("name") or "")
                if not did:
                    continue
                try:
                    rk = int(e.get("rank") or 99)
                except Exception:
                    rk = 99
                drink_picks[did].append({
                    "slug": q["slug"],
                    "question": q["text"],
                    "kind": q["kind"],
                    "model": m["model_name"],
                    "model_id": m["model_id"],
                    "rank": rk,
                    "entity": e.get("name"),
                    "entity_slug": m.get("top_slug") if (e.get("name") == m.get("top_name")) else None,
                })
    drinks = []
    for d in DRINKS:
        picks = drink_picks.get(d["id"]) or []
        top1 = sum(1 for p in picks if p["rank"] == 1)
        drinks.append({
            "id": d["id"], "name": d["name"], "kind": d["kind"], "abv": d["abv"],
            "serving_ml": d["serving_ml"],
            "picks": sorted(picks, key=lambda p: (p["rank"], p["slug"])),
            "top1": top1,
            "top3": sum(1 for p in picks if p["rank"] <= 3),
            "n_picks": len(picks),
        })
    drinks.sort(key=lambda x: (-x["top1"], -x["top3"], -x["n_picks"], x["name"]))
    stats["drinks_with_picks"] = sum(1 for d in drinks if d["n_picks"] > 0)
    stats["drinks_with_top1"] = sum(1 for d in drinks if d["top1"] > 0)

    # 질문 정렬: 종류(위스키 → 소주 → 맥주 → 와인) → 원래 순서
    kind_order = {"whisky": 0, "soju": 1, "beer": 2, "wine": 3, "other": 4}
    alcohol_qs_sorted = sorted(alcohol_qs, key=lambda q: (kind_order.get(q["kind"], 9), q["slug"]))
    return {
        "week": week,
        "models_meta": models_meta,
        "questions": alcohol_qs_sorted,
        "all_questions": all_qs,
        "drinks": drinks,
        "stats": stats,
    }


_state_cache = {"t": 0.0, "v": None}

# 새 측정 주 자동 갱신 기록 — /api/health 와 /api/refresh 가 그대로 노출한다.
KST = timezone(timedelta(hours=9))
AUTO_REFRESH_CRON = {"path": "/api/refresh", "schedule": "20 15 * * *", "utc": "매일 15:20 UTC", "kst": "매일 00:20 KST"}
REFRESH_LOG = {"last_check_at": None, "last_live_week": None, "last_refresh_week": None,
               "last_refresh_at": None, "last_action": None}


def _now_kst() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def state():
    """화면 상태 — 300초 캐시.

    1) 매 요청 /runs?language=ko 로 최신 완료 주를 확인한다(1회 호출 · 300초 캐시).
    2) 그 주가 저장해 둔 API 응답(스냅샷)의 주와 같으면 그 저장 응답으로 즉시 그린다.
    3) 새 측정 주가 나와 있으면 그 주의 결과를 GenRank.com 에서 다시 읽는다.
    4) /runs 확인이 안 되면(연결 실패·지연) 저장 응답으로 그리고 화면 맨 위에 안내 배너를 띄운다.
    """
    import time as _t
    now = _t.time()
    if _state_cache["v"] is not None and now - _state_cache["t"] < 300:
        return _state_cache["v"]
    h0 = genrank_api.SNAPSHOT_HITS["n"]
    try:
        notice_min = int(os.environ.get("GENRANK_NOTICE_MIN_HITS", "12"))
    except Exception:
        notice_min = 12
    force_snap = os.environ.get("GENRANK_SNAPSHOT_ONLY") == "1"
    snap_week = _snap_week_info()
    snap_ok = bool(snap_week and snap_week.get("week_start"))

    live_week, live_ok = None, False
    if not force_snap:
        try:
            w = genrank_api.latest_week("ko")
            live_ok = (genrank_api.SNAPSHOT_HITS["n"] - h0) == 0 and w.get("status") == "completed" and bool(w.get("week_start"))
            if live_ok:
                live_week = w
        except Exception:
            live_ok = False

    degraded = False
    if force_snap or not live_ok:
        degraded = True
        st = _build_snapshot_state(snap_only=True, week=snap_week)
        st["served_by"] = "saved API responses (runs 확인 실패 · 안내 배너)"
    elif snap_ok and live_week["week_start"] == snap_week["week_start"]:
        st = _build_snapshot_state(snap_only=True, week=live_week)
        st["served_by"] = "saved API responses + 이번 요청의 /runs 확인"
    else:
        try:
            st = _build_snapshot_state(snap_only=False, week=live_week)
            st["served_by"] = "live (새 측정 주를 다시 읽음)"
        except ApiError:
            degraded = True
            st = _build_snapshot_state(snap_only=True, week=snap_week)
            st["served_by"] = "saved API responses (새 주 다시 읽기 실패 · 안내 배너)"

    st["snapshot_hits"] = genrank_api.SNAPSHOT_HITS["n"] - h0
    # 지연 안내 배너는 '저장 응답으로 그린 경우(degrated)'에만 — 정상 live 다시 읽기(live 경로)에서는
    # 호출 수/스냅샷 히트 수와 무관하게 뜨지 않는다(예전 45회 호출 → 정상 live 인데도 배너가 뜨던 오탐 수정).
    live_served = str(st.get("served_by") or "").startswith("live")
    st["from_snapshot"] = (bool(degraded) or ((not live_served) and notice_min < 999 and st["snapshot_hits"] >= notice_min)) and notice_min < 999
    REFRESH_LOG["last_check_at"] = _now_kst()
    if live_ok and live_week:
        REFRESH_LOG["last_live_week"] = live_week.get("week_start")
    if st["served_by"].startswith("live"):
        REFRESH_LOG["last_refresh_week"] = (live_week or {}).get("week_start")
        REFRESH_LOG["last_refresh_at"] = REFRESH_LOG["last_check_at"]
        REFRESH_LOG["last_action"] = "새 측정 주를 다시 읽어 화면과 저장 응답을 갱신함"
    elif degraded:
        REFRESH_LOG["last_action"] = "runs 확인 실패 — 저장 응답(측정 주 " + str((snap_week or {}).get("week_start")) + ")으로 그림"
    else:
        REFRESH_LOG["last_action"] = "저장 응답이 최신 주와 같음 — 네트워크 없이 저장 응답으로 그림"
    _state_cache["t"] = now
    _state_cache["v"] = st
    return st


def refresh_now():
    """새 측정 주 확인을 지금 즉시 한다 — /api/refresh (Vercel Cron 매일 00:20 KST) 가 부른다.

    state() 캐시를 비우고 다시 확인한다: 완료된 최신 주가 저장 응답의 주와 다르면
    그 주의 models·questions·results 를 GenRank.com 에서 다시 읽어 화면과 메모리 저장 응답을 갱신한다.
    """
    _state_cache["t"] = 0.0
    _state_cache["v"] = None
    try:  # /runs 확인 캐시(300초)도 비워 지금 GenRank.com 에 물어본다
        genrank_api._week_cache.clear()
        genrank_api._week_cache_at.clear()
    except Exception:
        pass
    st = state()
    return auto_refresh_info(st, refreshed=None)


def auto_refresh_info(st=None, refreshed=None) -> dict:
    st = st or state()
    snap_week = _snap_week_info() or {}
    try:
        from snapshot_cache import overrides_count
        ov = overrides_count()
    except Exception:
        ov = None
    info = {
        "cron": AUTO_REFRESH_CRON,
        "snapshot_week": snap_week.get("week_start"),
        "served_week": st["week"].get("week_start"),
        "served_by": st.get("served_by"),
        "from_snapshot": bool(st.get("from_snapshot")),
        "live_week": REFRESH_LOG.get("last_live_week"),
        "last_check_at": REFRESH_LOG.get("last_check_at"),
        "last_refresh_week": REFRESH_LOG.get("last_refresh_week"),
        "last_refresh_at": REFRESH_LOG.get("last_refresh_at"),
        "last_action": REFRESH_LOG.get("last_action"),
        "remembered_snapshots": ov,
        "new_week_pending": bool(REFRESH_LOG.get("last_live_week") and snap_week.get("week_start") and REFRESH_LOG.get("last_live_week") != snap_week.get("week_start")),
    }
    if refreshed is not None:
        info["refreshed"] = refreshed
    return info


def bac_from_grams(grams: float, weight: float = 70.0, sex: str = "m") -> float:
    return (grams / (weight * 1000.0 * WIDMARK_R[sex])) * 100.0


def top_drink_of_question(q: dict):
    """질문 하나에서 가장 여러 모델이 1위로 꼽은, 도수 표기가 있는 술."""
    counts: dict[str, int] = {}
    for m in q["models"]:
        did = m.get("drink_id")
        if did and did in DRINK_BY_ID:
            counts[did] = counts.get(did, 0) + 1
    if not counts:
        return None, 0
    did = max(counts.items(), key=lambda kv: kv[1])[0]
    return did, counts[did]


def question_six_sum(q: dict):
    """AI 6곳의 1위 술을 각각 한 잔씩 마시면 — GenRank 응답의 6개 1위 × 제품 도수로 계산."""
    picks = []
    for m in q["models"]:
        did = m.get("drink_id")
        dr = DRINK_BY_ID.get(did) if did else None
        if dr:
            grams = dr["serving_ml"] * (dr["abv"] / 100.0) * ETHANOL_DENSITY
            picks.append({
                "model": m["model_name"], "drink": dr["name"], "abv": dr["abv"],
                "serving_ml": dr["serving_ml"], "grams": round(grams, 2),
                "bac1": bac_from_grams(grams),
            })
        else:
            picks.append({
                "model": m["model_name"], "drink": m.get("top_name"), "abv": None,
                "serving_ml": None, "grams": None, "bac1": None,
            })
    known = [p for p in picks if p["grams"] is not None]
    total = sum(p["grams"] for p in known)
    return {
        "picks": picks, "known": len(known), "total_models": len(picks),
        "total_grams": round(total, 2), "total_bac": bac_from_grams(total),
    }


NAVER_BLOG_DOMAINS = ("blog.naver.com", "m.blog.naver.com", "cafe.naver.com")


def citation_stats(st=None):
    """AI 6곳이 술을 추천하며 단 출처(citations)를 센다 — GenRank.com 응답의 citations 를 그대로 읽는다.

    반환: 답변 수 · 출처가 있는 답 · 출처 건수 · 도메인 수 · 네이버 블로그·카페 건수(도메인별) · 모델별 · 상위 도메인.
    """
    st = st or state()
    n_ans = 0
    n_ans_cit = 0
    n_cit = 0
    dom: dict[str, int] = {}
    naver_dom: dict[str, int] = {}
    by: dict[str, dict] = {}
    for q in st["questions"]:
        for m in q["models"]:
            n_ans += 1
            cs = [c for c in (m.get("citations") or []) if c]
            if cs:
                n_ans_cit += 1
            b = by.setdefault(m.get("model_name") or "?", {"model": m.get("model_name") or "?", "answers": 0,
                                                           "with_citation": 0, "citations": 0, "naver": 0})
            b["answers"] += 1
            if cs:
                b["with_citation"] += 1
            for c in cs:
                n_cit += 1
                dom[c] = dom.get(c, 0) + 1
                b["citations"] += 1
                if c in NAVER_BLOG_DOMAINS:
                    b["naver"] += 1
                    naver_dom[c] = naver_dom.get(c, 0) + 1
    naver_total = sum(naver_dom.values())
    models = sorted(by.values(), key=lambda x: (-x["citations"], x["model"]))
    for b in models:
        b["naver_pct"] = round(100.0 * b["naver"] / b["citations"], 1) if b["citations"] else 0.0
    top = sorted(dom.items(), key=lambda kv: (-kv[1], kv[0]))
    return {
        "answers": n_ans, "answers_with_citation": n_ans_cit, "citations": n_cit,
        "unique_domains": len(dom),
        "naver_total": naver_total,
        "naver_pct": round(100.0 * naver_total / n_cit, 1) if n_cit else 0.0,
        "naver_domains": sorted(naver_dom.items(), key=lambda kv: -kv[1]),
        "by_model": models,
        "top_domains": top[:12],
        "top_domain": ({"domain": top[0][0], "n": top[0][1]} if top else None),
    }


def one_glass_stats(st=None):
    """AI 6곳이 1위로 꼽은 술을 '한 잔'(위스키·하이볼 30mL, 소주 50mL, 맥주 500mL, 와인 150mL) 마셨을 때 —
    70kg 남성 Widmark 식 기준. GenRank 응답(1위 술 목록) × 제품 도수."""
    st = st or state()
    rows = []
    for d in st["drinks"]:
        if d.get("top1", 0) > 0:
            grams = d["serving_ml"] * (d["abv"] / 100.0) * ETHANOL_DENSITY
            rows.append({
                "id": d["id"], "name": d["name"], "kind": d["kind"], "abv": d["abv"],
                "serving_ml": d["serving_ml"], "bac1": bac_from_grams(grams), "top1": d["top1"],
            })
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["kind"], []).append(r)
    kinds = {}
    for k, v in by.items():
        v.sort(key=lambda x: x["bac1"])
        kinds[k] = {"n": len(v), "min": v[0], "max": v[-1]}
    over03 = sorted([r for r in rows if round(r["bac1"], 3) >= 0.03], key=lambda x: -x["bac1"])
    over08 = [r for r in rows if round(r["bac1"], 3) >= 0.08]
    return {"n": len(rows), "kinds": kinds, "over03": over03, "over08": over08,
            "over03_n": len(over03), "over08_n": len(over08)}


def _lead_quote(text: str, limit: int = 170) -> str:
    """답변 원문의 첫 문장(제목·링크 표시를 걷어 낸 것) — 반전 문구 인용용."""
    t = text or ""
    t = re.sub(r"\[([^\]]{0,40})\]\([^)]*\)", r"\1", t)
    t = t.replace("**", "").replace("#", " ").replace("|", " ")
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in t.splitlines()]
    lines = [ln for ln in lines if ln and not re.match(r"^[\[\]\d\s\-–—•*.]*$", ln)]
    s = lines[0] if lines else ""
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > limit:
        s = s[: limit - 1].rstrip() + "…"
    return s


def six_glass(q):
    """질문 하나 — AI 6곳이 각자 1위로 꼽은 술을 그 종류의 ‘한 잔’씩 따라서.

    각 잔의 높이 = 그 모델이 1위로 꼽은 술 한 잔의 최대 혈중알코올(70kg 남성 Widmark).
    GenRank.com 응답의 6개 1위(모델·술·도수)가 잔마다의 값과 합계를 직접 정한다.
    """
    rows = []
    raw_total = 0.0
    for m in q["models"]:
        did = m.get("drink_id")
        d = DRINK_BY_ID.get(did) if did else None
        glass = None
        if d:
            grams = d["serving_ml"] * (d["abv"] / 100.0) * ETHANOL_DENSITY
            raw_total += grams
            b1 = bac_from_grams(grams)
            glass = {
                "drink_id": did, "name": d["name"], "abv": d["abv"], "kind": d["kind"],
                "serving_ml": d["serving_ml"], "grams": round(grams, 2), "bac1": b1,
                "over03": round(b1, 3) >= THRESHOLD_STOP,
            }
        rows.append({
            "model_id": m.get("model_id"), "model_name": m.get("model_name"),
            "top_name": m.get("top_name"), "top_slug": m.get("top_slug"),
            "top_key": m.get("top_key"),
            "top1_count": m.get("top1_count") or 0,
            "mentions_4w": m.get("mentions_4w") or 0,
            "trials_4w": m.get("trials_4w") or 0,
            "prev_top1_count": m.get("prev_top1_count") or 0,
            "quote": m.get("quote") or "", "glass": glass,
        })
    known = [r for r in rows if r.get("glass")]
    total_grams = raw_total
    total_bac = bac_from_grams(total_grams)
    return {
        "rows": rows, "known": len(known), "total": len(rows),
        "total_grams": round(total_grams, 2), "total_bac": total_bac,
        "over03": sum(1 for r in known if r["glass"]["over03"]),
        "over08": sum(1 for r in known if round(r["glass"]["bac1"], 3) >= THRESHOLD_REVOKE),
        "hours_to_03": max(0.0, (total_bac - THRESHOLD_STOP) / ELIMINATION_PER_HOUR) if total_bac > 0 else 0.0,
        "hours_to_zero": total_bac / ELIMINATION_PER_HOUR if total_bac > 0 else 0.0,
    }


def weekly_change(st=None) -> dict:
    """지난주(prev_week.PREV_WEEK_START) 대비 이번 주 1위가 바뀐 질문·술 — 첫 화면 재방문 훅.

    질문마다 '가장 여러 모델이 1위로 꼽은 술'(동률이면 키 순)을 지난주와 견준다.
    """
    st = st or state()
    try:
        import prev_week
    except Exception:
        return {"prev_week": None, "n_changed_q": 0, "n_changed_drinks": 0, "changes": [], "new_top1_drinks": [], "compared": 0}
    prev_win = getattr(prev_week, "PREV_QUESTION_WINNER", {}) or {}
    prev_top1 = getattr(prev_week, "PREV_DRINK_TOP1", {}) or {}
    name_by_key = {}
    for q in st["questions"]:
        for m in q["models"]:
            if m.get("top_key"):
                name_by_key.setdefault(m["top_key"], m.get("top_name") or "")
    changes = []
    compared = 0
    for q in st["questions"]:
        pw = prev_win.get(q["slug"])
        if not pw:
            continue
        compared += 1
        kc = q.get("key_counts") or {}
        if not kc:
            continue
        cur_key = max(kc.items(), key=lambda kv: (kv[1], kv[0].startswith("d:"), kv[0]))[0]
        if cur_key != pw.get("key"):
            changes.append({
                "slug": q["slug"], "text": q["text"],
                "prev": pw.get("name"), "prev_count": pw.get("count"),
                "curr": name_by_key.get(cur_key) or cur_key.split(":", 1)[-1], "curr_count": kc[cur_key],
                "curr_key": cur_key,
            })
    changed_keys = {c["curr_key"] for c in changes}
    new_top1 = [d for d in st["drinks"] if d.get("top1", 0) > 0 and not prev_top1.get(d["id"])]
    return {
        "prev_week": getattr(prev_week, "PREV_WEEK_START", None),
        "compared": compared,
        "n_changed_q": len(changes),
        "n_changed_drinks": len(changed_keys),
        "changes": changes,
        "new_top1_drinks": [{"id": d["id"], "name": d["name"], "top1": d["top1"]} for d in new_top1],
    }


def six_glass_summary(st=None):
    """술 질문 전체 — ‘6곳 1위를 한 잔씩’의 합계가 기준선을 넘는 질문 수."""
    st = st or state()
    rows = []
    for q in st["questions"]:
        g = six_glass(q)
        rows.append({"slug": q["slug"], "text": q["text"], "kind": q["kind"], **{k: g[k] for k in (
            "known", "total", "total_grams", "total_bac", "over03", "over08", "hours_to_03", "hours_to_zero")}})
    known_rows = [r for r in rows if r["known"] > 0]
    ge08 = [r for r in rows if r["total_bac"] >= THRESHOLD_REVOKE]
    ge03 = [r for r in rows if r["total_bac"] >= THRESHOLD_STOP]
    full = [r for r in rows if r["known"] >= 5]
    return {
        "rows": rows, "n": len(rows), "n_known": len(known_rows),
        "ge08": ge08, "ge03": ge03, "full": full,
        "n_ge08": len(ge08), "n_ge03": len(ge03), "n_full": len(full),
        "max": max(rows, key=lambda r: r["total_bac"]) if rows else None,
        "top1_known": sum(r["known"] for r in rows),
        "top1_over03": sum(r["over03"] for r in rows),
    }


def non_drink_top1(st=None):
    """AI 6곳의 1위 엔티티 가운데 마시는 술이 아닌 것 — 질문·모델·엔티티·첫 문장."""
    from glass_data import NON_DRINK_TOP1
    st = st or state()
    out = []
    n_top1 = 0
    for q in st["questions"]:
        for m in q["models"]:
            nm = m.get("top_name")
            if not nm or m.get("top_rank") != 1:
                continue
            n_top1 += 1
            info = NON_DRINK_TOP1.get(nm)
            if not info:
                continue
            out.append({
                "slug": q["slug"], "question": q["text"], "kind": q["kind"],
                "model_id": m["model_id"], "model": m["model_name"],
                "name": nm, "what": info["what"], "top_slug": m.get("top_slug"),
                "quote": _lead_quote(m.get("text") or ""),
            })
    return {"items": out, "n": len(out), "n_top1": n_top1}


def top1_abv_stats():
    """이번 주 1위로 꼽힌 술(도수 표기 있는 것)의 도수 분포."""
    st = state()
    items = [d for d in st["drinks"] if d["top1"] > 0]
    if not items:
        return None
    abvs = sorted(items, key=lambda d: d["abv"])
    return {
        "n": len(items), "min": abvs[0], "max": abvs[-1],
        "avg": round(sum(d["abv"] for d in abvs) / len(abvs), 1),
    }


def questions():
    return state()["questions"]


def question_by_slug(slug: str):
    for q in state()["questions"]:
        if q["slug"] == slug:
            return q
    return None


def drink_by_id(drink_id: str):
    for d in state()["drinks"]:
        if d["id"] == drink_id:
            return d
    return None


def top_question_for_drink(drink_id: str):
    """그 술이 가장 높게(1위) 꼽힌 질문을 고른다. 없으면 None."""
    d = drink_by_id(drink_id)
    if not d or not d["picks"]:
        return None
    best = sorted(d["picks"], key=lambda p: (p["rank"], p["slug"]))[0]
    return question_by_slug(best["slug"])


def default_question():
    """첫 화면 기본 질문 — 하이볼용 위스키(연말 술자리 대표)."""
    qs = questions()
    for q in qs:
        if q["slug"] == "food-spirits-best-highball":
            return q
    return qs[0] if qs else None


# ---------------------------------------------------------------------------
# Widmark 계산
# ---------------------------------------------------------------------------
def calc(weight_kg: float, sex: str, drink_id: str, glasses: float, hours: float):
    """혈중알코올 추정. hours = 첫 잔을 마신 뒤 지난 시간(시간)."""
    d = DRINK_BY_ID.get(drink_id) or DRINKS[0]
    weight = float(weight_kg or DEFAULT_WEIGHT)
    weight = min(max(weight, 35.0), 150.0)
    sex = sex if sex in WIDMARK_R else DEFAULT_SEX
    glasses = min(max(float(glasses or 0), 0.0), 30.0)
    hours = min(max(float(hours or 0), 0.0), 48.0)
    r = WIDMARK_R[sex]
    ethanol_ml = glasses * d["serving_ml"] * (d["abv"] / 100.0)
    grams = ethanol_ml * ETHANOL_DENSITY
    bac_peak = (grams / (weight * 1000.0 * r)) * 100.0
    bac_now = max(0.0, bac_peak - ELIMINATION_PER_HOUR * hours)

    def _t(level):
        if bac_peak <= level:
            return 0.0
        return (bac_peak - level) / ELIMINATION_PER_HOUR

    t_03 = _t(THRESHOLD_STOP)
    t_08 = _t(THRESHOLD_REVOKE)
    t_zero = bac_peak / ELIMINATION_PER_HOUR

    # 화면에 보이는 셋째 자리(0.001%p)로 반올림한 값으로 판정한다 — 표시 숫자와 판정이 어긋나지 않게.
    rb = round(bac_now, 3)
    if rb >= THRESHOLD_REVOKE:
        band = "revoke"
    elif rb >= THRESHOLD_STOP:
        band = "stop"
    elif rb > 0:
        band = "under"
    else:
        band = "zero"

    band_text = {
        "revoke": "면허취소 기준(0.08%) 이상",
        "stop": "면허정지 기준(0.03%) 이상",
        "under": "기준(0.03%) 아래",
        "zero": "남은 알코올 0",
    }[band]

    return {
        "drink_id": d["id"], "drink_name": d["name"], "kind": d["kind"],
        "abv": d["abv"], "serving_ml": d["serving_ml"],
        "weight": weight, "sex": sex, "glasses": glasses, "hours": hours,
        "grams": round(grams, 2),
        "per_glass_grams": round(d["serving_ml"] * (d["abv"] / 100.0) * ETHANOL_DENSITY, 2),
        "bac_peak": round(bac_peak, 4),
        "bac_now": round(bac_now, 4),
        "band": band, "band_text": band_text,
        "t_03": t_03, "t_08": t_08, "t_zero": t_zero,
        "remain_03": max(0.0, t_03 - hours),
        "remain_zero": max(0.0, t_zero - hours),
    }


def fmt_pct(v: float) -> str:
    return f"{v:.3f}%"


def fmt_hours(h: float) -> str:
    """시간(소수) → '3시간 20분' / '45분'."""
    if h <= 0:
        return "0분"
    minutes = int(round(h * 60))
    hh, mm = divmod(minutes, 60)
    if hh <= 0:
        return f"{mm}분"
    if mm == 0:
        return f"{hh}시간"
    return f"{hh}시간 {mm}분"


def fmt_clock(hours_from_start: float):
    """첫 잔 마신 뒤 hours 시간 → 'HH:MM' (해당 시간에 더하면)."""
    return None


def compare_table(drink_id: str, weight: float = DEFAULT_WEIGHT, sex: str = DEFAULT_SEX):
    """'한 잔이면 몇 %' 표 — 같은 술을 1·2·3·4잔 마셨을 때(마신 직후 최대)."""
    rows = []
    for n in (1, 2, 3, 4, 5):
        c = calc(weight, sex, drink_id, n, 0)
        rows.append({"n": n, "bac": c["bac_peak"], "band": c["band"]})
    return rows
