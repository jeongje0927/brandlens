"""BrandLens — 진단 조합(compute_diagnosis)과 JSON API 핸들러(/api/*).
GenRank.com API v2 응답으로 브랜드 점수·순위·노출률·질문 승패·히트맵·출처 공백·지역 온도차·주간 실행 플랜·브리프를 만든다.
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

import copy
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from flask import Response, jsonify, request

from helpers import (
    MAX_COMPETITORS, PRESET_CATEGORY_KEYS, _cat_key, _entity_name, _int, _lang, _name, _now_iso, _optional_future, _q,
)
from genrank_api import (
    ApiError, CACHE_TTL, CACHE_TTL_LONG, GENRANK_BASE, _api_key, _cache, _cache_lock, _week_label, genrank_get, latest_week,
)
from workflow import (
    DEMO_BRANDS, _ascii_slug, _build_brief, _build_weekly_plan, _qpath, _target_week_dates, _user_problem, build_calendar_ics, compute_region_gap, genrank_category_url, genrank_entity_url, genrank_question_url, site_brand_url, site_category_url, site_question_url, site_regions_url,
)
from scoring import (
    _brandlens_score, _build_insights, _build_questions, _build_source_gap, _build_surface_analysis, _rate,
)
from allocator import (
    DEFAULT_BUDGET, DEFAULT_GOAL, compute_allocation, norm_budget, norm_goal,
)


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

    # 14) 월요 마케팅 실행 워크플로우 (지역 온도차 · 예산 배분 · 주간 실행 캘린더 · 매체별 브리프)
    slug_path = _qpath(brand_slug)
    payload["workflow_links"] = {
        "calendar_ics": f"/api/calendar.ics?brand={slug_path}&language={lang}&budget={DEFAULT_BUDGET}&goal={DEFAULT_GOAL}",
        "brief_md": f"/api/brief?brand={slug_path}&language={lang}&budget={DEFAULT_BUDGET}&goal={DEFAULT_GOAL}&format=md",
        "brief_json": f"/api/brief?brand={slug_path}&language={lang}&budget={DEFAULT_BUDGET}&goal={DEFAULT_GOAL}",
        "allocate": f"/api/allocate?brand={slug_path}&language={lang}&budget={DEFAULT_BUDGET}&goal={DEFAULT_GOAL}",
        "regions_page": site_regions_url() + f"?brand={slug_path}",
    }
    if include_workflow:
        payload["regions_gap"] = compute_region_gap(payload, lang)
    else:
        payload["regions_gap"] = {"available": False, "language": lang, "regions": [], "priority_regions": [], "strong_regions": []}
    # 예산·지역·매체 배분 시뮬레이터 (기본 시나리오: 주간 200만 원 · 빠진 출처 메우기)
    payload["allocation"] = compute_allocation(payload, DEFAULT_BUDGET, DEFAULT_GOAL, lang)
    payload["weekly_plan"] = _build_weekly_plan(payload, lang, payload["allocation"])
    payload["brief"] = _build_brief(payload, lang, payload["allocation"])

    with _diag_lock:
        _diag_cache[dkey] = (now_ts + CACHE_TTL, copy.deepcopy(payload))
        if len(_diag_cache) > 150:
            for k in sorted(_diag_cache, key=lambda k: _diag_cache[k][0])[: 50]:
                _diag_cache.pop(k, None)
    return payload


def api_diagnosis(args):
    return jsonify(compute_diagnosis(args))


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
    """매체별 PR·콘텐츠 브리프. budget·goal 을 주면 계산된 예산·지역 타깃을 반영한다. format=md 이면 .md 파일로."""
    lang = _lang(args)
    brand = (args.get("brand") or "").strip()
    if not brand:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    d = compute_diagnosis({"brand": brand, "language": lang})
    budget = norm_budget(args.get("budget")) if args.get("budget") is not None else DEFAULT_BUDGET
    goal = norm_goal(args.get("goal")) if args.get("goal") else DEFAULT_GOAL
    alloc = compute_allocation(d, budget, goal, lang)
    brief = _build_brief(d, lang, alloc)
    fmt = (args.get("format") or "json").lower()
    if fmt in ("md", "markdown"):
        resp = Response(brief.get("markdown") or "", mimetype="text/markdown; charset=utf-8")
        resp.headers["Content-Disposition"] = f'attachment; filename="{brief.get("filename") or "brandlens-brief.md"}"'
        resp.headers["Cache-Control"] = "public, s-maxage=1800"
        return resp
    return jsonify(brief)


def api_calendar(args):
    """주간 실행 캘린더 (.ics) — P1·P2·P3 처방을 이번 주 화~금 일정으로. budget·goal 따라 계산된
    예산과 지역 타깃을 일정 설명·제목에 반영한다."""
    lang = _lang(args)
    brand = (args.get("brand") or "").strip()
    if not brand:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    d = compute_diagnosis({"brand": brand, "language": lang})
    budget = norm_budget(args.get("budget")) if args.get("budget") is not None else DEFAULT_BUDGET
    goal = norm_goal(args.get("goal")) if args.get("goal") else DEFAULT_GOAL
    alloc = compute_allocation(d, budget, goal, lang)
    d_with = dict(d)
    d_with["weekly_plan"] = _build_weekly_plan(d, lang, alloc)
    ics = build_calendar_ics(d_with, lang, alloc)
    slug = _ascii_slug((d.get("brand") or {}).get("slug") or brand)
    monday = _target_week_dates()[1].isoformat()
    resp = Response(ics, mimetype="text/calendar; charset=utf-8")
    resp.headers["Content-Disposition"] = f'attachment; filename="brandlens-weekly-plan-{slug}-{monday}.ics"'
    resp.headers["Cache-Control"] = "public, s-maxage=1800"
    return resp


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
        "allocation": d.get("allocation") or {},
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
    # 교차 집계 발견 리포트 + 주간 변동·원인 추적 (SSR 홈·/api/home 공용)
    findings_payload, diff_payload = None, None
    if diagnosis:
        try:
            from findings import compute_findings, render_findings_html
            f = compute_findings(diagnosis, lang, diagnosis.get("allocation"))
            f["html"] = render_findings_html(f, lang, compact=True)
            findings_payload = f
        except Exception:
            findings_payload = None
        try:
            from diff_tracer import compute_weekly_diff, render_diff_html
            df = compute_weekly_diff(diagnosis, lang, alloc=diagnosis.get("allocation"))
            df["html"] = render_diff_html(df, lang, compact=True)
            diff_payload = df
        except Exception:
            diff_payload = None
    out = {
        "language": lang, "week_info": wk, "week_label": wk.get("label"),
        "week_label_full": wk.get("label_full"), "user_problem": _user_problem(lang),
        "demo_brand": diagnosis["brand"]["slug"] if diagnosis else demo_slug,
        "diagnosis": _compact_diagnosis(diagnosis), "error": error,
        "allocation": (diagnosis.get("allocation") if diagnosis else None) or {},
        "findings": findings_payload, "diff": diff_payload,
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
