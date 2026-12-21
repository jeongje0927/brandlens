"""BrandLens — 점수·진단 계산: BrandLens 지수(자체 합성 지표), 질문별 승패, 빠진 출처, AI 서비스별 약점, 처방전(인사이트) 코드.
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

GRADES = [(85, "A+"), (75, "A"), (60, "B"), (45, "C"), (30, "D"), (0, "E")]


VERDICT_ORDER = {"gap": 0, "behind": 1, "parity": 2, "lead": 3, "dominant": 4, "open": 5}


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
