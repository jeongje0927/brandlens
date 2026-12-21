"""BrandLens Allocator — AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터 (계산 엔진).

매주 월요일 오전 9시, 1인·소규모 F&B/프랜차이즈 마케터가 이번 주 홍보 예산(예: 200만 원)을
어디에 쓸지 정할 때 여는 도구. 모든 배분 금액은 GenRank.com API v2 실제 데이터로 계산한다.

입력 데이터 (GenRank.com API v2):
  · 지역 타깃: GET /regions + GET /questions/results(지역 질문 배치) + GET /entities/{id}
               → compute_region_gap() 이 계산한 지역별 추천 온도차(약세·0% 지역)에 배분
  · 매체(도메인) 쟁탈: GET /categories/{key}/citations + GET /entities/{id}/graph
               → 빠진 출처 도메인의 쟁탈 ROI(인용 빈도·질문 수·경쟁사 인용·브랜드 답변 인용)로 배분
  · 경쟁사 역전: 질문별 승패(gap/behind) — 브랜드 상세 GET /entities/{id}의 4주 수치
     └ 결과는 /api/allocate, 주간 실행 캘린더(.ics), 매체별 PR·콘텐츠 브리프(.md)에 반영된다.
"""
from __future__ import annotations

import time

from genrank_api import ApiError, CACHE_TTL_LONG, genrank_get
from workflow import (
    _qpath,
    _type_label,
    genrank_category_url,
    genrank_entity_url,
    genrank_question_url,
    site_brand_url,
    site_category_url,
    site_question_url,
)

DEFAULT_BUDGET = 2_000_000
DEFAULT_GOAL = "sources"
MIN_BUDGET = 100_000
MAX_BUDGET = 50_000_000
BUDGET_PRESETS = [500_000, 1_000_000, 2_000_000, 5_000_000]

# 목표별 3개 버킷 배분 비중 (매체 쟁탈 · 지역 상권 · 경쟁사 역전)
GOALS = {
    "sources": {
        "label_ko": "빠진 출처 메우기", "label_en": "Fill missing sources",
        "desc_ko": "AI 답변이 인용하지만 우리 답변엔 없는 도메인을 먼저 확보합니다.",
        "desc_en": "Secure the domains AI answers cite but ours do not.",
        "shares": {"channels": 0.60, "regions": 0.20, "rivals": 0.20},
    },
    "regions": {
        "label_ko": "약세 지역 상권 공략", "label_en": "Win weak regions",
        "desc_ko": "0%로 밀린 지역 상권 질문에 로컬 콘텐츠·지도 리뷰 예산을 집중합니다.",
        "desc_en": "Concentrate budget on regional high-street questions where we sit at 0%.",
        "shares": {"channels": 0.25, "regions": 0.60, "rivals": 0.15},
    },
    "rivals": {
        "label_ko": "경쟁사 역전", "label_en": "Overtake rivals",
        "desc_ko": "공백·열세 질문 중 경쟁사가 앞선 질문을 뒤집는 콘텐츠에 예산을 쏟습니다.",
        "desc_en": "Spend on content that flips gap/behind questions where a rival leads.",
        "shares": {"channels": 0.30, "regions": 0.15, "rivals": 0.55},
    },
}

_VERDICT = {
    "ko": {"gap": "공백", "behind": "열세", "parity": "경합", "lead": "우위", "dominant": "독점 우위", "open": "선점 기회"},
    "en": {"gap": "Gap", "behind": "Behind", "parity": "Close", "lead": "Leading", "dominant": "Dominant", "open": "Open field"},
}

BUCKET_LABELS = {
    "ko": {"channels": "매체(도메인) 쟁탈 예산", "regions": "지역 상권 타깃 예산", "rivals": "경쟁사 역전(질문 공략) 예산"},
    "en": {"channels": "Media / source capture", "regions": "Regional high-street targets", "rivals": "Rival-overtake question pushes"},
}


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S+09:00", time.localtime())


def norm_budget(value) -> int:
    """주간 예산(원). 10만~5,000만 원 범위로 정규화한다."""
    try:
        n = int(float(str(value).replace(",", "").strip()))
    except (TypeError, ValueError):
        return DEFAULT_BUDGET
    return max(MIN_BUDGET, min(MAX_BUDGET, n))


def norm_goal(goal) -> str:
    g = str(goal or "").strip().lower()
    return g if g in GOALS else DEFAULT_GOAL


def won_label(amount: int, lang: str = "ko") -> str:
    """2,000,000 → '200만 원' (10,000원 단위일 때) / 그 외 '1,250,000원'."""
    try:
        n = int(amount)
    except (TypeError, ValueError):
        return "—"
    if lang == "en":
        return f"₩{n:,}"
    if n >= 10000 and n % 10000 == 0:
        return f"{n // 10000:,}만 원"
    return f"{n:,}원"


def _cap_weights(weights: list[float], cap: float = 0.5) -> list[float]:
    """한 항목에 예산이 몰리지 않도록 최대 비중을 cap(기본 50%)로 제한한다."""
    ws = [max(0.0, float(w)) for w in weights]
    n = len(ws)
    if n <= 1:
        return ws
    for _ in range(8):
        s = sum(ws) or 1.0
        over = [i for i, w in enumerate(ws) if w / s > cap + 1e-9]
        if not over:
            break
        fixed = set(over)
        fixed_sum = cap * len(fixed)
        rest_idx = [i for i in range(n) if i not in fixed]
        rest_sum = sum(ws[i] for i in rest_idx)
        if not rest_idx or rest_sum <= 0:
            break
        budget_rest = 1.0 - fixed_sum
        for i in rest_idx:
            ws[i] = ws[i] / rest_sum * budget_rest
        for i in fixed:
            ws[i] = cap
    return ws


def _split(total: int, weights: list[float], unit: int | None = None, cap: float | None = 0.5) -> list[int]:
    """가중치 비례로 total(원)을 나눠 합계가 정확히 total 이 되는 정수 금액 리스트를 만든다."""
    n = len(weights)
    if n == 0:
        return []
    if total <= 0:
        return [0] * n
    if unit is None:
        unit = 10000 if total >= 500000 else 1000
    ws = _cap_weights(weights, cap) if cap else [max(0.0, float(w)) for w in weights]
    s = sum(ws) or 1.0
    raw = [total * w / s for w in ws]
    units = [int(x // unit) for x in raw]
    fracs = [raw[i] / unit - units[i] for i in range(n)]
    diff_units = int(round(total / unit)) - sum(units)
    order = sorted(range(n), key=lambda i: -fracs[i])
    i = 0
    while diff_units > 0:
        units[order[i % n]] += 1
        diff_units -= 1
        i += 1
    while diff_units < 0:
        idx = order[-(1 + (i % n))]
        if units[idx] > 0:
            units[idx] -= 1
            diff_units += 1
        i += 1
    out = [u * unit for u in units]
    # unit 아래 자투리(예: 2,050,000원)는 가장 큰 항목에 붙여 합계를 맞춘다
    out[max(range(n), key=lambda i: out[i])] += total - sum(out)
    return out


def _pct_of(amount: int, total: int) -> float:
    return round(amount * 100.0 / total, 1) if total else 0.0


def _load_citations(d, cat_key, lang):
    """GET /categories/{key}/citations — 카테고리 답변이 인용한 출처 도메인(인용 빈도)."""
    try:
        data = genrank_get(f"categories/{cat_key}/citations", {"language": lang, "limit": 15, "urls": 3}, ttl=CACHE_TTL_LONG)
        if data:
            return data
    except ApiError:
        pass
    return d.get("citations") or {}


def _load_entity_graph(brand_id, lang):
    """GET /entities/{id}/graph — 브랜드가 언급된 답변이 인용한 출처 도메인(최근 4주)."""
    if not brand_id:
        return {}
    try:
        return genrank_get(f"entities/{brand_id}/graph", {"language": lang}, ttl=CACHE_TTL_LONG) or {}
    except ApiError:
        return {}


def _channel_candidates(d, citations, graph, goal, lang):
    ko = lang != "en"
    cit_by_domain = {x.get("domain"): x for x in (citations or {}).get("domains") or []}
    graph_by_domain = {x.get("domain"): x for x in (graph or {}).get("sources") or []}
    brief_ch = {ch.get("domain"): ch for ch in (d.get("brief") or {}).get("channels") or []}
    questions = d.get("questions") or []
    top_lose = None
    losing = [q for q in questions if q.get("verdict") in ("gap", "behind")]
    if losing:
        losing.sort(key=lambda q: (0 if q.get("verdict") == "gap" else 1, -((q.get("best_rival") or {}).get("inclusion") or 0)))
        top_lose = losing[0]
    gaps = [g for g in (d.get("source_gap") or []) if (g.get("responses") or 0) > 0]
    cats = d.get("categories_ranked") or []
    cat_name = (d.get("primary_category") or {}).get("name") or ""
    rows = []
    for g in gaps:
        dom = g.get("domain") or ""
        if not dom:
            continue
        c = cit_by_domain.get(dom) or {}
        gs = graph_by_domain.get(dom) or {}
        cit_resp = int(c.get("responses") or g.get("responses") or 0)
        cit_q = int(c.get("questions") or g.get("questions") or 0)
        gap_resp = int(g.get("responses") or 0)
        gap_q = int(g.get("questions") or 0)
        models = int(g.get("models") or c.get("models") or 0)
        rivals = g.get("rivals") or []
        rival_answers = sum(int(r.get("answers") or 0) for r in rivals)
        graph_answers = int(gs.get("answers") or 0)
        # 빠진 출처 도메인 쟁탈 ROI = 인용 빈도(응답·질문) + 빠진 답변 + AI 서비스 수 + 경쟁사 인용 + 브랜드 답변 인용
        roi = round(cit_resp * 1.0 + cit_q * 0.8 + gap_resp * 0.5 + models * 0.4 + rival_answers * 0.9 + graph_answers * 0.2, 2)
        weight = max(0.1, roi)
        if goal == "rivals" and rival_answers > 0:
            weight *= 1.0 + 0.2 * min(rival_answers, 5)
        if goal == "sources":
            weight *= 1.0 + 0.05 * min(cit_q, 10)
        bch = brief_ch.get(dom) or {}
        q_url = bch.get("genrank_url") or (top_lose.get("genrank_url") if top_lose else None) or genrank_category_url((d.get("primary_category") or {}).get("key"), lang)
        if ko:
            bits = [f"카테고리 인용 응답 {cit_resp}개·질문 {cit_q}개"]
            if rivals:
                bits.append("경쟁사 인용: " + ", ".join(f"{r.get('name')} {r.get('answers')}회" for r in rivals[:2]))
            else:
                bits.append("우리 브랜드 답변엔 없음")
            rationale = " · ".join(bits)
        else:
            bits = [f"cited in {cit_resp} answers / {cit_q} questions"]
            bits.append(("rivals cited: " + ", ".join(f"{r.get('name')} {r.get('answers')}×" for r in rivals[:2])) if rivals else "not in our answers")
            rationale = " · ".join(bits)
        rows.append({
            "domain": dom, "type": g.get("type") or c.get("type") or "other",
            "type_label": _type_label(g.get("type") or c.get("type") or "other", lang),
            "roi_score": roi, "weight": round(weight, 3),
            "citations_responses": cit_resp, "citations_questions": cit_q,
            "responses": gap_resp, "questions": gap_q, "models": models,
            "rivals": rivals[:3], "rival_answers": rival_answers, "graph_answers": graph_answers,
            "top_url": g.get("top_url"),
            "format": bch.get("format"), "headline": (bch.get("headlines") or [None])[0],
            "rationale": rationale, "genrank_url": q_url,
            "category": cat_name,
        })
    rows.sort(key=lambda x: (-x["weight"], -x["roi_score"], x["domain"]))
    return rows[:5]


def _region_candidates(d, goal, lang):
    ko = lang != "en"
    rg = d.get("regions_gap") or {}
    national = float(rg.get("national_rate") or 0.0)
    all_rows = rg.get("regions") or []
    if not rg.get("available") or not all_rows:
        return []
    ordered, seen = [], set()

    def push(r):
        if not r:
            return
        qs = r.get("question_slug") or r.get("region_slug")
        if qs in seen:
            return
        seen.add(qs)
        ordered.append(r)

    for r in rg.get("priority_regions") or []:
        push(r)
    for r in sorted(all_rows, key=lambda x: (float(x.get("rate_4w") or 0), float(x.get("week_rate") or 0), x.get("name") or "")):
        push(r)
    chosen = ordered[:5]
    rows = []
    for r in chosen:
        rate = float(r.get("rate_4w") or 0.0)
        week = float(r.get("week_rate") or 0.0)
        severity = (national - rate) * 100.0 + 2.0
        if rate <= 0.0001:
            severity += 3.0
        if week <= 0.0001:
            severity += 1.5
        if goal == "regions":
            severity *= 1.15
        tops = [t.get("name") for t in (r.get("top_entities") or []) if t.get("name")]
        top_rival = tops[0] if tops else None
        if ko:
            rationale = (f"4주 노출률 {rate * 100:.1f}% (전국 {national * 100:.1f}% 대비 {float(r.get('delta_pp') or 0):+.1f}%p)"
                         + (f" · 지역 1위 {top_rival}" if top_rival else ""))
        else:
            rationale = (f"4w visibility {rate * 100:.1f}% (national {national * 100:.1f}%, {float(r.get('delta_pp') or 0):+.1f}pp)"
                         + (f" · regional #1 {top_rival}" if top_rival else ""))
        qsl = r.get("question_slug")
        rows.append({
            "name": r.get("name"), "region_slug": r.get("region_slug"), "level": r.get("level"),
            "weight": round(severity, 3),
            "rate_4w": round(rate, 4), "week_rate": round(week, 4), "delta_pp": r.get("delta_pp"),
            "rank_in_region": r.get("rank_in_region"), "total_ranked": r.get("total_ranked"),
            "top_rival": top_rival, "top_entities": tops[:3],
            "question_text": r.get("question_text"), "question_slug": qsl,
            "genrank_url": r.get("genrank_url") or (genrank_question_url(qsl, lang) if qsl else genrank_category_url((rg.get("category") or {}).get("key"), lang)),
            "site_link": site_question_url(qsl) if qsl else None,
            "rationale": rationale,
        })
    rows.sort(key=lambda x: (-x["weight"], x["name"] or ""))
    return rows


def _rival_question_candidates(d, goal, lang):
    ko = lang != "en"
    labels = _VERDICT.get("en" if not ko else "ko")
    losing = [q for q in (d.get("questions") or []) if q.get("verdict") in ("gap", "behind")]
    losing.sort(key=lambda q: (0 if q.get("verdict") == "gap" else 1,
                               -float((q.get("best_rival") or {}).get("inclusion") or 0),
                               -float((q.get("ours") or {}).get("inclusion") or 0)))
    rows = []
    for q in losing[:4]:
        ours = q.get("ours") or {}
        rv = q.get("best_rival") or {}
        r_inc = float(rv.get("inclusion") or 0)
        o_inc = float(ours.get("inclusion") or 0)
        weight = (r_inc * 100.0 + 2.0) * (1.5 if q.get("verdict") == "gap" else 1.0)
        if goal == "rivals" and q.get("verdict") == "gap":
            weight *= 1.25
        if ko:
            rationale = (f"우리 {o_inc * 100:.1f}% vs {rv.get('name') or '경쟁사'} {r_inc * 100:.1f}%"
                         + (" — 우리 브랜드 0% 공백 질문" if q.get("verdict") == "gap" else ""))
        else:
            rationale = f"us {o_inc * 100:.1f}% vs {rv.get('name') or 'rival'} {r_inc * 100:.1f}%"
        rows.append({
            "slug": q.get("slug"), "text": q.get("text"), "verdict": q.get("verdict"),
            "verdict_label": labels.get(q.get("verdict") or "", q.get("verdict") or ""),
            "ours": round(o_inc, 4), "rival_name": rv.get("name"), "rival_inclusion": round(r_inc, 4),
            "rival_mean_rank": rv.get("mean_rank"), "weight": round(weight, 3),
            "genrank_url": q.get("genrank_url") or genrank_question_url(q.get("slug"), lang),
            "page_url": q.get("page_url") or site_question_url(q.get("slug")),
            "rationale": rationale,
        })
    rows.sort(key=lambda x: -x["weight"])
    return rows


def compute_allocation(d: dict, budget=DEFAULT_BUDGET, goal=DEFAULT_GOAL, lang: str = "ko") -> dict:
    """주간 예산·목표를 입력하면 실제 GenRank.com 데이터로 지역·매체·질문 배분표를 계산한다."""
    ko = lang != "en"
    budget_krw = norm_budget(budget)
    goal_id = norm_goal(goal)
    gconf = GOALS[goal_id]
    brand = d.get("brand") or {}
    pc = d.get("primary_category") or {}
    cat_key = pc.get("key")

    citations = _load_citations(d, cat_key, lang) if cat_key else (d.get("citations") or {})
    graph = _load_entity_graph(brand.get("id"), lang) if d.get("brand") else {}

    channels_all = _channel_candidates(d, citations, graph, goal_id, lang)
    regions_all = _region_candidates(d, goal_id, lang)
    rivals_all = _rival_question_candidates(d, goal_id, lang)

    items = {"channels": channels_all, "regions": regions_all, "rivals": rivals_all}
    shares = {k: float(gconf["shares"].get(k, 0.0)) for k in ("channels", "regions", "rivals")}
    # 데이터가 없는 버킷은 비중을 나머지 버킷에 비례 재분배
    avail = {k: shares[k] for k in shares if items[k]}
    if not avail:
        avail = {"channels": 1.0}
    if len(avail) < len(shares):
        total_avail = sum(avail.values()) or 1.0
        for k in list(avail.keys()):
            avail[k] = avail[k] / total_avail
    ordered_keys = [k for k in ("channels", "regions", "rivals") if k in avail]
    bucket_amounts = _split(budget_krw, [avail[k] for k in ordered_keys], cap=None)
    bucket_by = dict(zip(ordered_keys, bucket_amounts))

    buckets = []
    for k in ("channels", "regions", "rivals"):
        amt = int(bucket_by.get(k, 0))
        buckets.append({
            "id": k, "label": BUCKET_LABELS["en" if not ko else "ko"][k],
            "amount_krw": amt, "share_pct": _pct_of(amt, budget_krw),
            "count": len(items[k][:5] if k != "rivals" else items[k]),
            "active": k in bucket_by,
        })

    for k in ("channels", "regions", "rivals"):
        rows = items[k]
        amt = int(bucket_by.get(k, 0))
        if not rows or amt <= 0:
            items[k] = []
            continue
        if k == "rivals":
            rows = rows[:4]  # 공백·열세 질문 상위 4개
        else:
            rows = rows[:5]  # 매체 5개 도메인 · 지역 5개 상권
        amounts = _split(amt, [r["weight"] for r in rows], cap=0.5)
        for i, (r, a) in enumerate(zip(rows, amounts)):
            r["rank"] = i + 1
            r["amount_krw"] = a
            r["share_pct"] = _pct_of(a, amt)
            r.pop("weight", None)
        # 표시 순서는 금액(배분) 순
        rows.sort(key=lambda x: (-x["amount_krw"], x.get("rank") or 0))
        for i, r in enumerate(rows):
            r["rank"] = i + 1
        items[k] = rows

    goal_label = gconf["label_en" if not ko else "label_ko"]
    goal_desc = gconf["desc_en" if not ko else "desc_ko"]
    goals_out = [{
        "id": gid, "label": gc["label_en" if not ko else "label_ko"], "desc": gc["desc_en" if not ko else "desc_ko"],
        "selected": gid == goal_id, "shares": gc["shares"],
    } for gid, gc in GOALS.items()]

    out = {
        "available": True,
        "language": lang,
        "generated_at": _now_iso(),
        "brand": {
            "id": brand.get("id"), "name": brand.get("name"), "slug": brand.get("slug"),
            "genrank_url": brand.get("genrank_url") or (genrank_entity_url(brand.get("slug") or brand.get("id") or "", lang)),
            "page_url": brand.get("page_url") or site_brand_url(brand.get("slug") or ""),
        },
        "category": {
            "key": cat_key, "name": pc.get("name"), "rank": pc.get("rank"), "total": pc.get("total"),
            "genrank_url": pc.get("genrank_url") or (genrank_category_url(cat_key, lang) if cat_key else None),
            "page_url": pc.get("page_url") or (site_category_url(cat_key) if cat_key else None),
        },
        "week_label": d.get("week_label"), "week_label_full": d.get("week_label_full"),
        "methodology_version": d.get("methodology_version"),
        "budget_krw": budget_krw, "budget_label": won_label(budget_krw, lang),
        "goal": goal_id, "goal_label": goal_label, "goal_desc": goal_desc,
        "goals": goals_out,
        "budget_presets": [{"value": v, "label": won_label(v, lang)} for v in BUDGET_PRESETS],
        "summary": (f"{brand.get('name') or ''} · 주간 예산 {won_label(budget_krw, lang)} · 목표: {goal_label}" if ko
                    else f"{brand.get('name') or ''} · weekly budget {won_label(budget_krw, lang)} · goal: {goal_label}"),
        "buckets": buckets,
        "channels": items["channels"],
        "regions": items["regions"],
        "rival_questions": items["rivals"],
        "formula": {
            "channel_roi": ("인용 응답×1.0 + 인용 질문×0.8 + 빠진 답변×0.5 + 인용 AI 서비스×0.4 + 경쟁사 인용×0.9 + 브랜드 답변 인용×0.2" if ko
                            else "cited answers×1.0 + cited questions×0.8 + missing answers×0.5 + AI surfaces×0.4 + rival citations×0.9 + brand-answer citations×0.2"),
            "region_severity": ("(전국 노출률−지역 노출률)×100 + 2 + 0% 가산 3 + 이번 주 0% 가산 1.5" if ko
                                else "(national−regional visibility)×100 + 2 + 3 for 0% + 1.5 for 0% this week"),
            "rival_weight": ("(경쟁사 노출률×100 + 2) × 1.5(공백 질문)" if ko else "(rival visibility×100 + 2) × 1.5 for gap questions"),
        },
        "inputs_used": [
            "GET /regions", "GET /questions/results", "GET /entities/{id}",
            "GET /categories/{key}/citations", "GET /entities/{id}/graph",
        ],
        "source_note": ("출처: GenRank.com · GenRank.com API v2" if ko else "Source: GenRank.com · GenRank.com API v2"),
    }
    return out


def api_allocate(args):
    """GET /api/allocate?brand=&budget=2000000&goal=sources&language=ko — 예산 배분 시뮬레이터 JSON."""
    from flask import jsonify

    from diagnosis import compute_diagnosis
    from helpers import _lang

    lang = _lang(args)
    brand = (args.get("brand") or "").strip()
    if not brand:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    d = compute_diagnosis({"brand": brand, "language": lang})
    alloc = compute_allocation(d, args.get("budget"), args.get("goal"), lang)
    return jsonify(alloc)
