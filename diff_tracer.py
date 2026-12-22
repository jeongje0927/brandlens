"""BrandLens — 주간 변동·원인 출처 추적 (Weekly Diff & Cause Tracer).

이전 주 판(예: 2026-12-13)과 이번 주 판(2026-12-20)을 GenRank.com API v2 로 비교해
  ① 카테고리 순위 변동           GET /categories/{key}/rankings  (previous_rank · week=)
  ② 질문별 언급 서비스 증감      GET /questions/{slug}/history?entity={id}&weeks=4
  ③ 원인 추적 — 왜 바뀌었나       GET /questions/{slug}/results?week=W1 vs week=W0
       · 서비스별 브랜드 이탈/진입, 새로 인용된 출처 도메인(신규 유입), 사라진 도메인(이탈), 새로 등장한 경쟁 브랜드
  ④ 카테고리 인용 도메인 유입/이탈 GET /categories/{key}/citations?week=W1 vs week=W0
  ⑤ 전국 인용 도메인 주간 증감     GET /sources?week=W1 vs week=W0
  ⑥ 지역 상권 주간 노출률 변동     GET /questions/{slug}/results?week=W0 (지역 질문) vs 이번 주 배치
을 계산하고, 바뀐 항목을 주간 배분표(매체 예산·질문 공략 예산)와 연결한다.

다시 찾아올 이유:
  · 주간 비교 스냅샷 저장 — 브라우저 localStorage + 비교 스냅샷 .md 내려받기(/api/diff?format=md)
  · 변경 알림 .ics — /api/diff.ics (매주 월요일 09:00 반복 알림 + 이번 주 변동 일정)
  · 링크 공유 상태 복원 — /?week=W1&prev=W0#diff , /diff?brand=…&week=…&prev=…
"""
from __future__ import annotations

import html
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

from genrank_api import ApiError, CACHE_TTL, CACHE_TTL_LONG, KST, _cache, _cache_lock, _week_label, completed_weeks, genrank_get, latest_week
from workflow import (
    SITE_BASE,
    _ascii_slug,
    _ics_escape,
    _ics_fold,
    _name_matches,
    _qpath,
    _type_label,
    genrank_category_url,
    genrank_entity_url,
    genrank_question_url,
    site_brand_url,
    site_question_url,
)

_VERDICT = {"ko": {"gap": "공백", "behind": "열세", "parity": "경합", "lead": "우위", "dominant": "독점 우위", "open": "선점 기회"}}


def _e(v) -> str:
    return html.escape("" if v is None else str(v), quote=True)


def _pct(v, digits: int = 1) -> str:
    try:
        return f"{float(v) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return "—"


def _num(v) -> str:
    try:
        return f"{int(v):,}"
    except (TypeError, ValueError):
        return "—"


def _won(n, lang="ko") -> str:
    try:
        v = int(n)
    except (TypeError, ValueError):
        return "—"
    if lang == "en":
        return f"₩{v:,}"
    if v >= 10000 and v % 10000 == 0:
        return f"{v // 10000:,}만 원"
    return f"{v:,}원"


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def _model_names(d: dict) -> dict:
    out = {}
    for s in ((d.get("matrix") or {}).get("surfaces") or []):
        if s.get("model_id"):
            out[s["model_id"]] = s.get("name") or s["model_id"].split("/")[-1]
    return out


def _short_model(mid: str, names: dict) -> str:
    return names.get(mid) or (mid or "").split("/")[-1] or "?"


# --------------------------------------------------------------------------- 주간 이력 파싱
def _week_state(points: list, week: str):
    """GET /questions/{slug}/history?entity={id} 응답 points 에서 한 주의 상태를 뽑는다.
    서비스별 행(model_id 있음)이 있으면 서비스 수를 세고, 없으면 교차 모델 행(model_id null)을 쓴다."""
    per = {}
    cross = None
    for p in points or []:
        if p.get("week_start") != week:
            continue
        if p.get("model_id"):
            per[p["model_id"]] = p
        elif cross is None:
            cross = p
    if per:
        mentioned_ids = [mid for mid, p in per.items() if p.get("mentioned")]
        ranks = [p.get("rank") for p in per.values() if p.get("mentioned") and p.get("rank")]
        return {"ok": True, "per_model": True, "services": mentioned_ids, "n": len(mentioned_ids),
                "mentioned": bool(mentioned_ids), "rank": min(ranks) if ranks else None,
                "by_model": {mid: {"mentioned": bool(p.get("mentioned")), "rank": p.get("rank")} for mid, p in per.items()}}
    if cross:
        m = bool(cross.get("mentioned"))
        return {"ok": True, "per_model": False, "services": [], "n": 1 if m else 0,
                "mentioned": m, "rank": cross.get("rank"), "by_model": {}}
    return {"ok": False, "per_model": False, "services": [], "n": 0, "mentioned": False, "rank": None, "by_model": {}}


def _classify(cur: dict, prev: dict) -> dict:
    """전주 → 이번 주 상태 변화."""
    if not cur.get("ok") and not prev.get("ok"):
        return {"status": "nodata", "delta_n": 0, "delta_rank": None, "score_drop": 0.0, "score_rise": 0.0}
    cn, pn = int(cur.get("n") or 0), int(prev.get("n") or 0)
    c_rank, p_rank = cur.get("rank"), prev.get("rank")
    delta_rank = (c_rank - p_rank) if (c_rank is not None and p_rank is not None) else None
    delta_n = cn - pn
    if prev.get("mentioned") and not cur.get("mentioned"):
        status = "lost"
    elif (not prev.get("mentioned")) and cur.get("mentioned"):
        status = "gained"
    elif delta_n < 0:
        status = "down"
    elif delta_n > 0:
        status = "up"
    elif delta_rank is not None and delta_rank > 0:
        status = "rank_down"
    elif delta_rank is not None and delta_rank < 0:
        status = "rank_up"
    elif cur.get("mentioned"):
        status = "same"
    else:
        status = "absent"
    score_drop = (pn - cn) * 10.0 + (5.0 if status == "lost" else 0.0) + (delta_rank if (delta_rank or 0) > 0 else 0)
    score_rise = (cn - pn) * 10.0 + (5.0 if status == "gained" else 0.0) + (-delta_rank if (delta_rank or 0) < 0 else 0)
    return {"status": status, "delta_n": delta_n, "delta_rank": delta_rank,
            "cur_n": cn, "prev_n": pn, "cur_rank": c_rank, "prev_rank": p_rank,
            "score_drop": round(score_drop, 1), "score_rise": round(score_rise, 1)}


_STATUS_KO = {"lost": "이탈", "gained": "진입", "down": "하락", "up": "상승", "rank_down": "순위 하락", "rank_up": "순위 상승",
              "same": "유지", "absent": "무응답", "nodata": "측정 전"}
_STATUS_EN = {"lost": "Lost", "gained": "Gained", "down": "Down", "up": "Up", "rank_down": "Rank down", "rank_up": "Rank up",
              "same": "Same", "absent": "Absent", "nodata": "No data"}


# --------------------------------------------------------------------------- 원인 추적 (질문 결과 2주 비교)
def _results_for_week(slug: str, lang: str, week: str, latest: str):
    params = {"language": lang}
    if week and week != latest:
        params["week"] = week
    return genrank_get(f"questions/{slug}/results", params, ttl=CACHE_TTL)


def _cause_for_question(slug: str, text: str, lang: str, week: str, prev_week: str, latest: str,
                        brand_names: list[str], names: dict, alloc: dict | None) -> dict:
    """질문 하나의 이번 주 vs 전주 결과(서비스별 원답·엔티티·인용)를 비교해 원인을 뽑는다."""
    try:
        cur = _results_for_week(slug, lang, week, latest)
        prev = _results_for_week(slug, lang, prev_week, latest)
    except ApiError:
        return None
    if not cur or not prev:
        return None
    cur_resp = {r.get("model_id"): r for r in (cur.get("responses") or [])}
    prev_resp = {r.get("model_id"): r for r in (prev.get("responses") or [])}

    def brand_rank(resp):
        best = None
        for e in resp.get("entities") or []:
            if _name_matches(brand_names, e.get("name") or ""):
                rk = e.get("rank")
                if rk and (best is None or rk < best[0]):
                    best = (rk, e.get("name"))
        return best  # (rank, name) or None

    def dom_counts(resp):
        out = {}
        for c in resp.get("citations") or []:
            dm = c.get("domain")
            if dm:
                out[dm] = out.get(dm, 0) + 1
        return out

    model_changes = []
    agg_new_dom, agg_gone_dom, agg_new_ent = {}, {}, {}
    for mid in list(dict.fromkeys(list(cur_resp.keys()) + list(prev_resp.keys()))):
        rc = cur_resp.get(mid) or {}
        rp = prev_resp.get(mid) or {}
        bc, bp = brand_rank(rc), brand_rank(rp)
        dc, dp = dom_counts(rc), dom_counts(rp)
        new_doms = sorted([d for d in dc if d not in dp], key=lambda d: -dc[d])
        gone_doms = sorted([d for d in dp if d not in dc], key=lambda d: -dp[d])
        c_ents = [(e.get("name") or "", e.get("rank") or 99) for e in (rc.get("entities") or [])]
        p_ents = [(e.get("name") or "", e.get("rank") or 99) for e in (rp.get("entities") or [])]
        p_norm = {_norm(n) for n, _ in p_ents}
        c_norm = {_norm(n) for n, _ in c_ents}
        new_entities = [n for n, _ in c_ents if _norm(n) not in p_norm and not _name_matches(brand_names, n)][:3]
        gone_entities = [n for n, _ in p_ents if _norm(n) not in c_norm and not _name_matches(brand_names, n)][:2]
        for dm in new_doms:
            agg_new_dom.setdefault(dm, {"domain": dm, "models": [], "count": 0})
            agg_new_dom[dm]["models"].append(_short_model(mid, names))
            agg_new_dom[dm]["count"] += dc[dm]
        for dm in gone_doms:
            agg_gone_dom.setdefault(dm, {"domain": dm, "models": [], "count": 0})
            agg_gone_dom[dm]["models"].append(_short_model(mid, names))
            agg_gone_dom[dm]["count"] += dp[dm]
        for n in new_entities:
            agg_new_ent.setdefault(_norm(n), {"name": n, "models": []})
            agg_new_ent[_norm(n)]["models"].append(_short_model(mid, names))

        if bc != bp:
            if bp and not bc:
                change = "lost"
            elif bc and not bp:
                change = "gained"
            elif bc and bp and bc[0] != bp[0]:
                change = "rank_up" if bc[0] < bp[0] else "rank_down"
            else:
                change = None
            if change:
                model_changes.append({
                    "model_id": mid, "model_name": _short_model(mid, names), "change": change,
                    "prev_rank": bp[0] if bp else None, "cur_rank": bc[0] if bc else None,
                    "new_domains": new_doms[:4], "gone_domains": gone_doms[:4], "new_entities": new_entities[:2],
                    "prev_citations": sorted(dp.keys()), "cur_citations": sorted(dc.keys()),
                })
    order = {"lost": 0, "gained": 1, "rank_down": 2, "rank_up": 3}
    model_changes.sort(key=lambda x: order.get(x["change"], 9))

    # 배분표 연결: 원인 도메인 → 02 매체 예산, 이 질문 → 04 공략 예산
    alloc = alloc or {}
    ch_amt = {c.get("domain"): c for c in (alloc.get("channels") or [])}
    rq_amt = {q.get("slug"): q for q in (alloc.get("rival_questions") or [])}
    dom_links = []
    for dm in list(agg_new_dom.keys())[:6]:
        if dm in ch_amt:
            dom_links.append({"domain": dm, "amount_krw": ch_amt[dm].get("amount_krw"), "roi": ch_amt[dm].get("roi_score")})
    return {
        "slug": slug, "text": text,
        "genrank_url": genrank_question_url(slug, lang), "page_url": site_question_url(slug),
        "models": model_changes,
        "domains_added": sorted(agg_new_dom.values(), key=lambda x: -len(x["models"]))[:5],
        "domains_removed": sorted(agg_gone_dom.values(), key=lambda x: -len(x["models"]))[:5],
        "entities_added": sorted(agg_new_ent.values(), key=lambda x: -len(x["models"]))[:5],
        "domain_budget_links": dom_links,
        "question_budget": ({"amount_krw": rq_amt[slug].get("amount_krw"), "verdict": rq_amt[slug].get("verdict_label")} if slug in rq_amt else None),
        "inputs_used": [f"GET /questions/{slug}/results?language={lang}" + (f"&week={week}" if week != latest else ""),
                        f"GET /questions/{slug}/results?language={lang}&week={prev_week}"],
    }


# --------------------------------------------------------------------------- 지역 주간 변동
def _region_week_rate(res: dict, brand_names: list[str]):
    if not res:
        return None
    responses = res.get("responses") or []
    hits = trials = 0
    counts = {}
    ents = {e.get("id"): e for e in (res.get("entities") or [])}
    for r in responses:
        if r.get("status") == "failed":
            continue
        trials += 1
        rh = [e for e in (r.get("entities") or []) if _name_matches(brand_names, e.get("name") or "")]
        if rh:
            hits += 1
        for e in r.get("entities") or []:
            nm = e.get("name") or ""
            counts[nm] = counts.get(nm, 0) + 1
    top = sorted(counts.items(), key=lambda kv: -kv[1])
    top_rival = next((n for n, _ in top if not _name_matches(brand_names, n)), None)
    return {"rate": round(hits / trials, 4) if trials else 0.0, "hits": hits, "trials": trials, "top_rival": top_rival}


def _region_diff(d: dict, lang: str, prev_week: str, brand_names: list[str], max_regions: int = 4) -> list[dict]:
    rg = d.get("regions_gap") or {}
    if not rg.get("available") or not rg.get("regions"):
        return []
    rows = rg["regions"]
    picks, seen = [], set()
    for r in (rg.get("priority_regions") or []) + sorted(rows, key=lambda x: -float(x.get("week_rate") or 0)) + rows:
        key = r.get("question_slug") or r.get("region_slug")
        if key in seen:
            continue
        seen.add(key)
        picks.append(r)
        if len(picks) >= max_regions:
            break
    out = []
    for r in picks:
        slug = r.get("question_slug")
        if not slug:
            continue
        try:
            res = genrank_get(f"questions/{slug}/results", {"language": lang, "week": prev_week}, ttl=CACHE_TTL)
        except ApiError:
            continue
        prv = _region_week_rate(res, brand_names)
        if not prv:
            continue
        cur_rate = float(r.get("week_rate") or 0.0)
        delta = round((cur_rate - prv["rate"]) * 100.0, 1)
        cur_top = (r.get("top_entities") or [{}])[0].get("name") if r.get("top_entities") else None
        out.append({
            "region_slug": r.get("region_slug"), "name": r.get("name"), "question_slug": slug,
            "question_text": r.get("question_text"),
            "prev_rate": prv["rate"], "prev_hits": prv["hits"], "prev_trials": prv["trials"],
            "cur_rate": cur_rate, "cur_hits": r.get("week_hits"), "cur_trials": r.get("week_trials"),
            "delta_pp": delta, "prev_top_rival": prv.get("top_rival"), "cur_top_rival": cur_top,
            "rate_4w": r.get("rate_4w"), "genrank_url": r.get("genrank_url") or genrank_question_url(slug, lang),
            "page_url": r.get("site_link") or site_question_url(slug),
        })
    out.sort(key=lambda x: -abs(x["delta_pp"]))
    return out


# --------------------------------------------------------------------------- 메인 계산
def compute_weekly_diff(d: dict, lang: str = "ko", week: str | None = None, prev: str | None = None,
                        alloc: dict | None = None) -> dict:
    """이전 주 판 대비 주간 변동 + 원인 출처 추적. 모든 수치에 근거 API 경로·측정 주를 남긴다."""
    prev_week = prev
    ko = lang != "en"
    brand = d.get("brand") or {}
    pc = d.get("primary_category") or {}
    cat_key = pc.get("key")
    brand_id = brand.get("id")
    brand_names = [brand.get("name") or ""] + [a for a in (brand.get("aliases") or []) if a]
    names = _model_names(d)
    weeks = completed_weeks(lang, 6)
    latest = weeks[0] if weeks else (d.get("week_start") or "")
    # week/prev 검증 — 완료된 측정 주 목록 안에서만 허용
    if not week or week not in weeks:
        week = latest
        prev_week = weeks[1] if len(weeks) > 1 else None
    elif not prev_week or prev_week not in weeks or prev_week == week:
        i = weeks.index(week) if week in weeks else 0
        prev_week = weeks[i + 1] if i + 1 < len(weeks) else None
    alloc = alloc or d.get("allocation") or {}
    week_label = _week_label(week, lang)
    prev_label = _week_label(prev_week, lang) if prev_week else ""
    out = {
        "available": False, "language": lang, "brand": {"name": brand.get("name"), "slug": brand.get("slug")},
        "category": {"key": cat_key, "name": pc.get("name"), "rank": pc.get("rank"), "total": pc.get("total")},
        "week": week, "prev_week": prev_week, "week_label": week_label, "prev_week_label": prev_label,
        "is_latest_pair": week == latest, "partial": [],
        "rank": None, "rank_movers": {"risers": [], "fallers": []},
        "questions": [], "movers": [], "category_domain_diff": {"inflow": [], "outflow": []},
        "index_domain_diff": {"gains": [], "drops": []}, "regions": [],
        "summary": {}, "alerts": [], "headline": "",
        "inputs_used": [], "source_note": "출처: GenRank.com · GenRank.com API v2",
    }
    if not prev_week:
        out["reason"] = "이전 주 측정 판이 아직 없습니다." if ko else "No previous kept edition yet."
        return out

    # ① 카테고리 순위 변동 ---------------------------------------------------------
    try:
        rows = (d.get("rankings") or {}).get("rows") or []
        if week != latest and cat_key:
            rc = genrank_get(f"categories/{cat_key}/rankings", {"language": lang, "limit": 100, "week": week}, ttl=CACHE_TTL_LONG)
            rp = genrank_get(f"categories/{cat_key}/rankings", {"language": lang, "limit": 100, "week": prev_week}, ttl=CACHE_TTL_LONG)
            prev_map = {r.get("id"): r.get("rank") for r in (rp.get("rankings") or [])}
            rows = [{**r, "previous_rank": prev_map.get(r.get("id"))} for r in (rc.get("rankings") or [])]
        b_row = next((r for r in rows if r.get("id") == brand_id), None)
        if not b_row:
            b_row = {"id": brand_id, "rank": pc.get("rank"), "previous_rank": pc.get("previous_rank")}
        out["rank"] = {"rank": b_row.get("rank"), "prev_rank": b_row.get("previous_rank"),
                       "delta": ((b_row.get("previous_rank") or 0) - (b_row.get("rank") or 0)) if (b_row.get("rank") and b_row.get("previous_rank")) else 0,
                       "total": (d.get("rankings") or {}).get("total") or pc.get("total")}
        movers = [r for r in rows if r.get("rank") and r.get("previous_rank") and r.get("rank") != r.get("previous_rank")]
        risers = sorted([r for r in movers if r["previous_rank"] - r["rank"] > 0], key=lambda r: -(r["previous_rank"] - r["rank"]))[:3]
        fallers = sorted([r for r in movers if r["previous_rank"] - r["rank"] < 0], key=lambda r: (r["previous_rank"] - r["rank"]))[:3]
        out["rank_movers"] = {
            "risers": [{"name": r.get("name"), "prev_rank": r["previous_rank"], "rank": r["rank"], "delta": r["previous_rank"] - r["rank"]} for r in risers],
            "fallers": [{"name": r.get("name"), "prev_rank": r["previous_rank"], "rank": r["rank"], "delta": r["previous_rank"] - r["rank"]} for r in fallers],
        }
        out["inputs_used"].append(f"GET /categories/{cat_key}/rankings?language={lang}&limit=100")
    except ApiError:
        out["partial"].append("rankings")

    # ② 질문별 언급 서비스 증감 ----------------------------------------------------
    q_list = [q for q in (d.get("questions") or []) if q.get("status") != "retired"][:16]

    def fetch_hist(q):
        try:
            h = genrank_get(f"questions/{q['slug']}/history", {"language": lang, "weeks": 4, "entity": brand_id}, ttl=CACHE_TTL)
            return q, h
        except ApiError:
            return q, None

    hist_rows = []
    if q_list and brand_id:
        with ThreadPoolExecutor(max_workers=5) as ex:
            for q, h in ex.map(fetch_hist, q_list):
                if not h:
                    out["partial"].append(f"history:{q['slug']}")
                    continue
                pts = h.get("points") or []
                cur = _week_state(pts, week)
                prev = _week_state(pts, prev_week)
                mv = _classify(cur, prev)
                # 서비스별 이탈·진입을 개별 카운트하고 순위 prestige 로 가중 (하락/상승 우선순위)
                if cur.get("per_model") and prev.get("per_model"):
                    lost_m = [m for m in prev.get("services") or [] if m not in (cur.get("services") or [])]
                    gained_m = [m for m in cur.get("services") or [] if m not in (prev.get("services") or [])]
                else:
                    lost_m, gained_m = [], []
                pr0, cr0 = mv.get("prev_rank"), mv.get("cur_rank")
                mv["lost_models"] = [_short_model(m, names) for m in lost_m]
                mv["gained_models"] = [_short_model(m, names) for m in gained_m]
                mv["score_drop"] = round((mv.get("score_drop") or 0) + 4.0 * len(lost_m) + (max(0, 15 - pr0) * 0.3 if pr0 else 0), 1)
                mv["score_rise"] = round((mv.get("score_rise") or 0) + 4.0 * len(gained_m) + (max(0, 15 - cr0) * 0.3 if cr0 else 0), 1)
                hist_rows.append({
                    "slug": q.get("slug"), "text": q.get("text"), "verdict": q.get("verdict"),
                    "cur_services": [_short_model(m, names) for m in cur.get("services") or []],
                    "prev_services": [_short_model(m, names) for m in prev.get("services") or []],
                    "lost_models": mv.get("lost_models"), "gained_models": mv.get("gained_models"),
                    "cur_n": mv.get("cur_n"), "prev_n": mv.get("prev_n"),
                    "cur_rank": mv.get("cur_rank"), "prev_rank": mv.get("prev_rank"),
                    "delta_n": mv.get("delta_n"), "delta_rank": mv.get("delta_rank"),
                    "status": mv.get("status"), "score_drop": mv.get("score_drop"), "score_rise": mv.get("score_rise"),
                    "per_model": bool(cur.get("per_model") or prev.get("per_model")),
                    "genrank_url": q.get("genrank_url") or genrank_question_url(q.get("slug"), lang),
                    "page_url": q.get("page_url") or site_question_url(q.get("slug")),
                    "cur_by_model": cur.get("by_model") or {}, "prev_by_model": prev.get("by_model") or {},
                })
        out["inputs_used"].append(f"GET /questions/{{slug}}/history?language={lang}&weeks=4&entity={brand_id}")
    out["questions"] = hist_rows
    mentioned_cur = [q for q in hist_rows if (q.get("cur_n") or 0) > 0]
    mentioned_prev = [q for q in hist_rows if (q.get("prev_n") or 0) > 0]
    drops = sorted([q for q in hist_rows if (q.get("score_drop") or 0) > 0], key=lambda q: -(q.get("score_drop") or 0))[:4]
    rises = sorted([q for q in hist_rows if (q.get("score_rise") or 0) > 0], key=lambda q: -(q.get("score_rise") or 0))[:4]
    out["drops"] = drops
    out["rises"] = rises

    # ③ 원인 추적 — 가장 크게 하락·상승한 질문 1~2개 ------------------------------
    mover_picks = []
    if drops:
        mover_picks.append(("drop", drops[0]))
    if rises and (not drops or rises[0]["slug"] != mover_picks[0][1]["slug"]):
        mover_picks.append(("rise", rises[0]))
    elif len(drops) > 1:
        mover_picks.append(("drop", drops[1]))
    for direction, q in mover_picks[:2]:
        cause = _cause_for_question(q["slug"], q["text"], lang, week, prev_week, latest, brand_names, names, alloc)
        if cause:
            cause["direction"] = direction
            cause["movement"] = {k: q.get(k) for k in ("status", "cur_n", "prev_n", "cur_rank", "prev_rank", "delta_rank", "cur_services", "prev_services", "per_model", "lost_models", "gained_models")}
            out["movers"].append(cause)

    # ④ 카테고리 인용 도메인 유입/이탈 ---------------------------------------------
    if cat_key:
        try:
            cur_cit = d.get("citations") if week == latest else genrank_get(f"categories/{cat_key}/citations", {"language": lang, "limit": 15, "urls": 3, "week": week}, ttl=CACHE_TTL_LONG)
            prev_cit = genrank_get(f"categories/{cat_key}/citations", {"language": lang, "limit": 15, "urls": 3, "week": prev_week}, ttl=CACHE_TTL_LONG)
            c1 = {x.get("domain"): x for x in ((cur_cit or {}).get("domains") or []) if x.get("domain")}
            c2 = {x.get("domain"): x for x in ((prev_cit or {}).get("domains") or []) if x.get("domain")}
            inflow, outflow = [], []
            for dom in set(c1) | set(c2):
                a = int((c1.get(dom) or {}).get("responses") or 0)
                b = int((c2.get(dom) or {}).get("responses") or 0)
                if a == b:
                    continue
                item = {"domain": dom, "prev": b, "cur": a, "delta": a - b,
                        "type": (c1.get(dom) or {}).get("type") or (c2.get(dom) or {}).get("type"),
                        "questions": (c1.get(dom) or {}).get("questions"),
                        "models": (c1.get(dom) or {}).get("models") or (c2.get(dom) or {}).get("models")}
                (inflow if a > b else outflow).append(item)
            inflow.sort(key=lambda x: -x["delta"])
            outflow.sort(key=lambda x: x["delta"])
            out["category_domain_diff"] = {"inflow": inflow[:5], "outflow": outflow[:5]}
            out["inputs_used"].append(f"GET /categories/{cat_key}/citations?language={lang}&limit=15&urls=3&week={prev_week}")
        except ApiError:
            out["partial"].append("citations_prev")

    # ⑤ 전국 인용 도메인 주간 증감 (/sources) ------------------------------------
    try:
        from findings import _domain_week_diff, _sources_week
        sc, sp = _sources_week(lang, week), _sources_week(lang, prev_week)
        if sc and sp:
            dd = _domain_week_diff(sc, sp)
            out["index_domain_diff"] = {"gains": dd["gains"][:3], "drops": dd["drops"][:3],
                                        "new_entries": dd["new_entries"][:3], "gone_entries": dd["gone_entries"][:3]}
            out["inputs_used"].append(f"GET /sources?language={lang}&limit=100&week={week} vs week={prev_week}")
    except Exception:
        out["partial"].append("sources")

    # ⑥ 지역 상권 주간 변동 -------------------------------------------------------
    try:
        out["regions"] = _region_diff(d, lang, prev_week, brand_names, 4)
        if out["regions"]:
            out["inputs_used"].append(f"GET /questions/{{region-slug}}/results?language={lang}&week={prev_week}")
    except ApiError:
        out["partial"].append("regions")

    # ⑦ 요약 · 알림 문구 ----------------------------------------------------------
    n_lost = len([q for q in hist_rows if q["status"] == "lost"])
    n_gained = len([q for q in hist_rows if q["status"] == "gained"])
    n_down = len([q for q in hist_rows if q["status"] in ("down", "rank_down")])
    n_up = len([q for q in hist_rows if q["status"] in ("up", "rank_up")])
    out["summary"] = {
        "questions_total": len(hist_rows),
        "mentioned_cur": len(mentioned_cur), "mentioned_prev": len(mentioned_prev),
        "lost": n_lost, "gained": n_gained, "down": n_down, "up": n_up,
        "new_domains_count": len([d0 for m in out["movers"] for d0 in (m.get("domains_added") or [])]),
        "cat_inflow_max": (out["category_domain_diff"]["inflow"][0]["domain"] if out["category_domain_diff"]["inflow"] else None),
    }
    alerts = []
    rk = out.get("rank") or {}
    if rk.get("prev_rank") and rk.get("rank"):
        if rk["prev_rank"] == rk["rank"]:
            alerts.append(f"카테고리 순위 {rk['rank']}위 유지 ({rk.get('total')}개 중)")
        else:
            alerts.append(f"카테고리 순위 {rk['prev_rank']}→{rk['rank']}위 ({rk['delta']:+d})")
    if hist_rows:
        alerts.append(f"질문 {len(hist_rows)}개 중 {len(mentioned_cur)}개 언급 (전주 {len(mentioned_prev)}개) — 이탈 {n_lost}·진입 {n_gained}·하락 {n_down}·상승 {n_up}")
    for m in out["movers"]:
        mv = m.get("movement") or {}
        if m["direction"] == "drop":
            alerts.append(f"하락 원인: ‘{m['text']}’ {mv.get('prev_n')}→{mv.get('cur_n')}개 서비스")
        else:
            alerts.append(f"상승 요인: ‘{m['text']}’ {mv.get('prev_n')}→{mv.get('cur_n')}개 서비스")
        da = [x["domain"] for x in (m.get("domains_added") or [])[:3]]
        if da:
            alerts.append("새로 인용된 원인 도메인: " + ", ".join(da))
        ea = [x["name"] for x in (m.get("entities_added") or [])[:3]]
        if ea:
            alerts.append("새로 등장한 경쟁 브랜드: " + ", ".join(ea))
    ci = out["category_domain_diff"]["inflow"]
    co = out["category_domain_diff"]["outflow"]
    if ci:
        alerts.append("카테고리 신규 유입 도메인: " + ", ".join(f"{x['domain']} {x['delta']:+d}" for x in ci[:3]))
    if co:
        alerts.append("카테고리 인용 이탈 도메인: " + ", ".join(f"{x['domain']} {x['delta']:+d}" for x in co[:3]))
    for r in out["regions"][:2]:
        if abs(r["delta_pp"]) >= 0.1:
            alerts.append(f"지역 {r['name']} 주간 노출률 {r['prev_rate'] * 100:.1f}%→{r['cur_rate'] * 100:.1f}% ({r['delta_pp']:+.1f}%p)")
    out["alerts"] = alerts
    if ko:
        head = f"{prev_label} → {week_label} 주간 변동"
        if drops:
            head += f" — 최대 하락 ‘{drops[0]['text'][:28]}’"
        if out["category_domain_diff"]["inflow"]:
            head += f", 신규 인용 {out['category_domain_diff']['inflow'][0]['domain']}"
        out["headline"] = head
    else:
        out["headline"] = f"Weekly diff {prev_label} → {week_label}"
    out["available"] = bool(hist_rows or out["rank"] or out["category_domain_diff"]["inflow"])
    return out


# --------------------------------------------------------------------------- HTML 렌더
def _status_badge(status: str, lang: str) -> str:
    lab = (_STATUS_EN if lang == "en" else _STATUS_KO).get(status, status)
    return f'<span class="diff-badge d-{_e(status)}">{_e(lab)}</span>'


def _delta_span(mv: dict, lang: str) -> str:
    """전주 → 이번 주 요약 문자열 (예: '5개 → 4개 서비스 · 7위→권외')."""
    ko = lang != "en"
    parts = []
    pn, cn = mv.get("prev_n"), mv.get("cur_n")
    per = mv.get("per_model")
    if pn is not None and cn is not None:
        if per is False:
            if pn and not cn:
                parts.append("언급 → 없음" if ko else "mentioned → none")
            elif (not pn) and cn:
                parts.append("없음 → 언급" if ko else "none → mentioned")
            elif pn and cn:
                parts.append("언급 유지" if ko else "still mentioned")
        elif pn != cn or per is True:
            parts.append((f"{pn}개 → {cn}개 서비스" if ko else f"{pn} → {cn} services"))
    pr, cr = mv.get("prev_rank"), mv.get("cur_rank")
    if (pr is not None or cr is not None) and (pr != cr):
        parts.append(f"{pr if pr is not None else '권외'}위→{cr if cr is not None else '권외'}위" if ko else f"#{pr}→#{cr}")
    return " · ".join(parts)


def render_diff_html(diff: dict, lang: str = "ko", compact: bool = True) -> str:
    """Weekly Diff & Cause Tracer HTML (홈 섹션 + /diff 전체 페이지 공용)."""
    if not diff or not diff.get("available"):
        return ""
    ko = lang != "en"
    bname = (diff.get("brand") or {}).get("name") or ""
    ws = diff.get("week") or ""
    pw = diff.get("prev_week") or ""
    slug = (diff.get("brand") or {}).get("slug") or ""
    q = _qpath(slug)
    sm = diff.get("summary") or {}
    h = ['<section class="diff' + ('' if compact else ' diff--page') + '" id="diff" aria-label="주간 변동·원인 추적">']
    h.append('<header class="diff-head">')
    h.append(f'<div class="kicker">WEEKLY DIFF &amp; CAUSE TRACER — {_e(pw)} → {_e(ws)}</div>')
    h.append(f'<h2 class="diff-title">{_e(bname)} AI 추천은 이번 주 왜 바뀌었나</h2>')
    h.append(f'<p class="diff-sub">전주 판 <b>{_e(diff.get("prev_week_label"))}</b> → 이번 주 판 <b>{_e(diff.get("week_label"))}</b> (완료) · '
             f'근거: <code>GET /questions/{{slug}}/history</code> · <code>GET /questions/{{slug}}/results?week=</code> · '
             f'<code>GET /categories/{_e((diff.get("category") or {}).get("key") or "")}/citations?week=</code> · <code>GET /sources?week=</code> · 출처: GenRank.com</p>')
    h.append('</header>')

    # 요약 지표 4개
    h.append('<div class="diff-summary">')
    rk = diff.get("rank") or {}
    if rk.get("rank"):
        delta = rk.get("delta") or 0
        rk_sub = (f"전주 {rk.get('prev_rank')}위 → 이번 주 {rk.get('rank')}위 ({delta:+d})" if ko else f"prev #{rk.get('prev_rank')} → #{rk['rank']} ({delta:+d})") if rk.get("prev_rank") else (f"{rk.get('total')}개 중" if ko else f"of {rk.get('total')}")
        h.append(f'<div class="dstat"><span>카테고리 순위</span><b>{_e(rk.get("rank"))}위 <small class="{"up" if delta > 0 else "down" if delta < 0 else ""}">{delta:+d}</small></b><em>{_e(rk_sub)}</em></div>')
    if sm.get("questions_total"):
        chg = (sm.get("lost", 0) + sm.get("down", 0)) - (sm.get("gained", 0) + sm.get("up", 0))
        h.append(f'<div class="dstat"><span>질문 언급</span><b>{sm.get("mentioned_cur")} / {sm.get("questions_total")}개</b>'
                 f'<em>전주 {sm.get("mentioned_prev")}개 · 이탈 {sm.get("lost")} · 진입 {sm.get("gained")} · 하락 {sm.get("down")} · 상승 {sm.get("up")}</em></div>')
    inflow = diff.get("category_domain_diff", {}).get("inflow") or []
    outflow = diff.get("category_domain_diff", {}).get("outflow") or []
    if inflow or outflow:
        h.append(f'<div class="dstat"><span>원인 도메인 (카테고리 인용)</span><b>{len(inflow)}곳 유입 · {len(outflow)}곳 이탈</b>'
                 f'<em>{_e(inflow[0]["domain"])} {inflow[0]["delta"]:+d}</em></div>' if inflow else
                 f'<div class="dstat"><span>원인 도메인 (카테고리 인용)</span><b>{len(outflow)}곳 이탈</b><em>—</em></div>')
    ga = (diff.get("index_domain_diff", {}).get("gains") or [])
    if ga:
        h.append(f'<div class="dstat"><span>전국 인용 최대 급증</span><b>{_e(ga[0]["domain"])} {ga[0]["delta"]:+d}</b>'
                 f'<em>{_e(ga[0]["prev"])} → {_e(ga[0]["cur"])}응답</em></div>')
    h.append('</div>')

    # 01 질문별 주간 변동
    h.append('<div class="diff-block">')
    h.append(f'<div class="alloc-block-head"><span class="alloc-idx">01</span><h3>{"질문별 주간 변동 — 떨어진 질문 · 오른 질문" if ko else "Question movement — drops & rises"}</h3>'
             f'<span class="alloc-note">GET /questions/{{slug}}/history?entity={_e(slug)}&amp;weeks=4</span></div>')
    qs = diff.get("questions") or []
    movers = [x for x in qs if x["status"] in ("lost", "gained", "down", "up", "rank_down", "rank_up")]
    rest = [x for x in qs if x not in movers]
    show = movers if compact else (movers + rest)
    if show:
        h.append('<div class="table-scroll"><table class="alloc-table diff-table"><thead><tr>'
                 f'<th>{"판정" if ko else "Status"}</th><th>{"질문" if ko else "Question"}</th><th>{"전주 → 이번 주 (언급 서비스 · 순위)" if ko else "Prev → current"}</th>'
                 f'<th>{"변동" if ko else "Δ"}</th><th>GenRank.com</th></tr></thead><tbody>')
        for x in show[:8]:
            mv = {"prev_n": x.get("prev_n"), "cur_n": x.get("cur_n"), "prev_rank": x.get("prev_rank"), "cur_rank": x.get("cur_rank"), "per_model": x.get("per_model")}
            dn = x.get("delta_n") or 0
            dr = x.get("delta_rank")
            delta_txt = (f"{dn:+d}개 서비스" if dn else "") + ((" · " if dn and dr else "") + (f"순위 {dr:+d}" if dr else "") if dr else "")
            if not delta_txt:
                delta_txt = "변동 없음" if ko else "no change"
            h.append(f'<tr><td>{_status_badge(x.get("status"), lang)}</td>'
                     f'<td><a class="alloc-q-link" href="{_e(x.get("page_url"))}">{_e(x.get("text"))}</a></td>'
                     f'<td class="diff-mv">{_e(_delta_span(mv, lang)) or "—"}</td>'
                     f'<td class="num {"delta-down" if (dn < 0 or (dr or 0) > 0) else "delta-up" if (dn > 0 or (dr or 0) < 0) else ""}">{_e(delta_txt)}</td>'
                     f'<td><a class="ext-mini" href="{_e(x.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">{"질문 보기" if ko else "View"} ↗</a></td></tr>')
        h.append('</tbody></table></div>')
        if compact and len(qs) > len(show[:8]):
            h.append(f'<p class="diff-more">{"나머지 " + str(len(qs) - len(show[:8])) + "개 질문 포함 전체 표 → " if ko else "All questions → "}<a href="/diff?brand={q}">/diff</a></p>')
    else:
        h.append(f'<p class="answers-line">{"질문 이력을 불러오지 못했습니다." if ko else "No question history available."}</p>')
    h.append('</div>')

    # 02 원인 출처 추적 (Cause Tracer)
    h.append('<div class="diff-block">')
    h.append(f'<div class="alloc-block-head"><span class="alloc-idx">02</span><h3>{"원인 출처 추적 — 왜 바뀌었나 (서비스별 이탈·진입, 신규 인용 도메인, 새 경쟁 브랜드)" if ko else "Cause tracer — why it moved"}</h3>'
             f'<span class="alloc-note">GET /questions/{{slug}}/results?week={_e(ws)} vs week={_e(pw)}</span></div>')
    mv_list = diff.get("movers") or []
    if mv_list:
        h.append('<div class="cause-grid">')
        for m in mv_list:
            mv = m.get("movement") or {}
            dir_cls = "drop" if m.get("direction") == "drop" else "rise"
            dir_lab = ("하락 원인" if m.get("direction") == "drop" else "상승 요인") if ko else ("drop cause" if m.get("direction") == "drop" else "rise driver")
            h.append(f'<article class="cause cause--{dir_cls}">')
            h.append(f'<div class="cause-head"><span class="cause-tag">{dir_lab}</span>'
                     f'<a class="cause-q" href="{_e(m.get("page_url"))}">{_e(m.get("text"))}</a>'
                     f'<a class="ext-mini" href="{_e(m.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></div>')
            h.append(f'<p class="cause-move">{_e(_delta_span(mv, lang))}</p>')
            if m.get("models"):
                h.append('<ul class="cause-models">')
                for mc in m["models"]:
                    ch = mc.get("change")
                    if ch == "lost":
                        txt = (f"{mc['model_name']}에서 {mc.get('prev_rank')}위 → 이탈" if ko else f"{mc['model_name']}: #{mc.get('prev_rank')} → lost")
                    elif ch == "gained":
                        txt = (f"{mc['model_name']}에서 진입 → {mc.get('cur_rank')}위" if ko else f"{mc['model_name']}: gained → #{mc.get('cur_rank')}")
                    else:
                        txt = (f"{mc['model_name']} {mc.get('prev_rank')}위 → {mc.get('cur_rank')}위" if ko else f"{mc['model_name']}: #{mc.get('prev_rank')} → #{mc.get('cur_rank')}")
                    extra = []
                    if mc.get("new_domains"):
                        extra.append((f"새 인용: {', '.join(mc['new_domains'][:3])}" if ko else f"new cites: {', '.join(mc['new_domains'][:3])}"))
                    if mc.get("new_entities"):
                        extra.append((f"새 경쟁: {', '.join(mc['new_entities'][:2])}" if ko else f"new rivals: {', '.join(mc['new_entities'][:2])}"))
                    h.append(f'<li><span class="cm-chg c-{_e(ch)}"></span><span class="cm-txt">{_e(txt)}</span>'
                             + (f'<span class="cm-extra">{" · ".join(_e(x) for x in extra)}</span>' if extra else '') + '</li>')
                h.append('</ul>')
            da = m.get("domains_added") or []
            ga2 = m.get("domains_removed") or []
            ea = m.get("entities_added") or []
            if da or ga2 or ea:
                h.append('<div class="cause-facts">')
                if da:
                    h.append(f'<div><span class="cf-label">{"신규 인용 도메인 (유입)" if ko else "Newly cited domains"}</span> '
                             + " · ".join(f'<b>{_e(x["domain"])}</b> <small>({_e(", ".join(x["models"][:3]))})</small>' for x in da[:4]) + '</div>')
                if ga2:
                    h.append(f'<div><span class="cf-label">{"인용 이탈 도메인" if ko else "Dropped citations"}</span> '
                             + " · ".join(f'<b>{_e(x["domain"])}</b> <small>({_e(", ".join(x["models"][:3]))})</small>' for x in ga2[:3]) + '</div>')
                if ea:
                    h.append(f'<div><span class="cf-label">{"새로 등장한 경쟁 브랜드" if ko else "New rival brands"}</span> '
                             + " · ".join(f'<b>{_e(x["name"])}</b> <small>({_e(", ".join(x["models"][:2]))})</small>' for x in ea[:4]) + '</div>')
                h.append('</div>')
            links = m.get("domain_budget_links") or []
            qb = m.get("question_budget")
            if links or qb:
                bits = []
                for l in links[:2]:
                    bits.append(f'{_e(l["domain"])} → 02 매체 예산 <b>{_e(_won(l["amount_krw"], lang))}</b>' if ko else f'{_e(l["domain"])} → media budget <b>{_e(_won(l["amount_krw"], lang))}</b>')
                if qb:
                    bits.append(f'이 질문 → 04 공략 예산 <b>{_e(_won(qb["amount_krw"], lang))}</b>' if ko else f'this question → push budget <b>{_e(_won(qb["amount_krw"], lang))}</b>')
                h.append(f'<p class="cause-alloc"><b>{"배분 연결" if ko else "Linked budget"}:</b> ' + " · ".join(bits) + f' <a href="#allocator">{"배분표에서 보기 →" if ko else "See allocation →"}</a></p>')
            ev = m.get("inputs_used") or []
            h.append(f'<p class="cause-ev">근거: <code>{_e(" · ".join(ev))}</code> · 출처: GenRank.com</p>')
            h.append('</article>')
        h.append('</div>')
    else:
        h.append(f'<p class="answers-line">{"원인 추적 대상 질문이 없습니다." if ko else "No mover question to trace."}</p>')
    h.append('</div>')

    # 03 원인 도메인 — 카테고리 인용 유입/이탈 + 전국 주간 증감
    h.append('<div class="diff-block">')
    h.append(f'<div class="alloc-block-head"><span class="alloc-idx">03</span><h3>{"원인 도메인 — 이번 주 새로 인용되기 시작한 곳 · 끊긴 곳" if ko else "Cause domains — newly cited vs dropped"}</h3>'
             f'<span class="alloc-note">GET /categories/{_e((diff.get("category") or {}).get("key") or "")}/citations?week= · GET /sources?week=</span></div>')
    h.append('<div class="diff-domains">')
    h.append(f'<div><div class="panel-title">{"카테고리 인용 유입" if ko else "Category inflow"}</div><ul class="ssr-gap-list">')
    for x in inflow[:5]:
        h.append(f'<li><b>{_e(x["domain"])}</b> <span class="badge-type">{_e(_type_label(x.get("type"), lang))}</span> — {x["prev"]} → <b>{x["cur"]}</b> (<span class="delta-up">{x["delta"]:+d}</span>)</li>')
    if not inflow:
        h.append(f'<li>{"유입 도메인 없음" if ko else "None"}</li>')
    h.append('</ul></div>')
    h.append(f'<div><div class="panel-title">{"카테고리 인용 이탈" if ko else "Category outflow"}</div><ul class="ssr-gap-list">')
    for x in outflow[:5]:
        h.append(f'<li><b>{_e(x["domain"])}</b> <span class="badge-type">{_e(_type_label(x.get("type"), lang))}</span> — {x["prev"]} → <b>{x["cur"]}</b> (<span class="delta-down">{x["delta"]:+d}</span>)</li>')
    if not outflow:
        h.append(f'<li>{"이탈 도메인 없음" if ko else "None"}</li>')
    h.append('</ul></div>')
    h.append('</div>')
    idx = diff.get("index_domain_diff") or {}
    if idx.get("gains") or idx.get("drops"):
        h.append(f'<p class="diff-index-shift"><b>{"전국 AI 답변 인용 상위 100 · 주간 증감" if ko else "Nationwide top-100 cited domains, weekly change"}:</b> '
                 + " · ".join(f'{_e(x["domain"])} <span class="delta-up">{x["delta"]:+d}</span>' for x in (idx.get("gains") or [])[:3])
                 + (" · " + " · ".join(f'{_e(x["domain"])} <span class="delta-down">{x["delta"]:+d}</span>' for x in (idx.get("drops") or [])[:3]) if idx.get("drops") else "")
                 + ' <span class="muted">(GET /sources?week=)</span></p>')
    h.append('</div>')

    # 04 지역 상권 주간 변동
    regs = diff.get("regions") or []
    if regs:
        h.append('<div class="diff-block">')
        h.append(f'<div class="alloc-block-head"><span class="alloc-idx">04</span><h3>{"지역 상권 주간 변동 — 주간 노출률 전주 대비" if ko else "Regional weekly change"}</h3>'
                 f'<span class="alloc-note">GET /questions/{{region-slug}}/results?week={_e(pw)} vs 이번 주 배치</span></div>')
        h.append('<div class="table-scroll"><table class="alloc-table diff-table"><thead><tr>'
                 f'<th>{"지역" if ko else "Region"}</th><th>{"질문" if ko else "Question"}</th><th class="num">{"전주 주간" if ko else "Prev week"}</th>'
                 f'<th class="num">{"이번 주 주간" if ko else "This week"}</th><th class="num">{"변동" if ko else "Δ"}</th>'
                 f'<th>{"전주 지역 1위 → 이번 주" if ko else "Top rival prev → cur"}</th><th>GenRank.com</th></tr></thead><tbody>')
        for r in regs:
            dl = r.get("delta_pp") or 0
            h.append(f'<tr><td class="heat-name"><b>{_e(r.get("name"))}</b></td><td class="alloc-q">{_e(r.get("question_text") or "—")}</td>'
                     f'<td class="num">{_pct(r.get("prev_rate"))} <small class="muted">({r.get("prev_hits")}/{r.get("prev_trials")})</small></td>'
                     f'<td class="num">{_pct(r.get("cur_rate"))} <small class="muted">({r.get("cur_hits")}/{r.get("cur_trials")})</small></td>'
                     f'<td class="num {"delta-up" if dl > 0 else "delta-down" if dl < 0 else ""}">{dl:+.1f}%p</td>'
                     f'<td>{_e(r.get("prev_top_rival") or "—")} → {_e(r.get("cur_top_rival") or "—")}</td>'
                     f'<td><a class="ext-mini" href="{_e(r.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">질문 ↗</a></td></tr>')
        h.append('</tbody></table></div></div>')

    # 05 다시 찾아올 이유 — 저장 · 알림 · 공유 링크
    share_url = f"{SITE_BASE}/diff?brand={q}&week={_e(ws)}&prev={_e(pw)}" if not compact else f"{SITE_BASE}/?week={_e(ws)}&prev={_e(pw)}#diff"
    ics_url = f"/api/diff.ics?brand={q}&language={lang}&week={_e(ws)}&prev={_e(pw)}"
    md_url = f"/api/diff?brand={q}&language={lang}&week={_e(ws)}&prev={_e(pw)}&format=md"
    h.append('<div class="diff-retain">')
    h.append(f'<h3 class="diff-retain-title">{"다음 주에도 다시 찾아올 이유" if ko else "Why come back next Monday"}</h3>')
    h.append('<div class="diff-actions">')
    h.append(f'<a class="btn btn-primary" href="{_e(ics_url)}">{"변경 알림 .ics — 매주 월요일 09:00 + 이번 주 변동" if ko else "Change-alert .ics — weekly 09:00 + this week&#39;s moves"}</a>')
    h.append(f'<button type="button" class="btn btn-outline" data-action="save-diff" data-brand="{_e(slug)}" data-week="{_e(ws)}" data-prev="{_e(pw)}">{"이번 주 비교 저장" if ko else "Save this week&#39;s diff"}</button>')
    h.append(f'<button type="button" class="btn btn-quiet" data-action="copy-diff-link" data-share="{_e(share_url)}">{"비교 링크 복사" if ko else "Copy diff link"}</button>')
    h.append(f'<a class="btn btn-quiet" href="{_e(md_url)}">{"비교 스냅샷 .md" if ko else "Diff snapshot .md"}</a>')
    if compact:
        h.append(f'<a class="btn btn-text" href="/diff?brand={q}">{"전체 변동 리포트 →" if ko else "Full diff report →"}</a>')
    h.append('</div>')
    h.append(f'<p class="diff-share">{"공유 링크로 이 주 비교 상태가 그대로 복원됩니다" if ko else "The share link restores this exact week comparison"}: <code>{_e(share_url)}</code> · '
             f'{"알림 .ics는 매주 월요일 오전 9시 반복 일정이며 이번 주 변동 항목을 설명에 담습니다." if ko else "The .ics repeats every Monday 09:00 with this week&#39;s moves."}</p>')
    h.append('</div>')

    h.append(f'<p class="alloc-formula"><b>{"판정 기준" if ko else "Method"}</b> — '
             f'{"질문별 언급 서비스 수 변화로 이탈(전주 언급→이번 주 없음)·진입·하락·상승을 판정하고, 원인은 같은 질문의 서비스별 원답(엔티티·인용 도메인)을 두 주 비교해 신규 인용 도메인·이탈 도메인·새 경쟁 브랜드로 뽑습니다. "
             if ko else "Service-level mention changes define lost/gained/down/up; causes come from diffing per-surface entities and citation domains for the same question across the two weeks. "}'
             f'{"입력 API: " if ko else "Inputs: "}{_e(" · ".join(diff.get("inputs_used") or []))} — 출처: GenRank.com API v2</p>')
    if diff.get("partial"):
        h.append(f'<p class="diff-partial">{"일부 항목은 지금 불러올 수 없어 이번 주 스냅샷으로 표시했습니다: " if ko else "Some parts unavailable: "}{_e(", ".join(diff["partial"]))}</p>')
    h.append('</section>')
    return "".join(h)


# --------------------------------------------------------------------------- Markdown 스냅샷
def diff_markdown(diff: dict, lang: str = "ko") -> str:
    ko = lang != "en"
    b = (diff.get("brand") or {}).get("name") or ""
    L = [f"# [BrandLens 주간 변동 리포트] {b} — {diff.get('prev_week_label')} → {diff.get('week_label')}", "",
         f"> 출처: GenRank.com (GenRank.com API v2) · 비교: {diff.get('prev_week')} → {diff.get('week')} · "
         f"링크: {SITE_BASE}/diff?brand={_qpath((diff.get('brand') or {}).get('slug') or '')}&week={diff.get('week')}&prev={diff.get('prev_week')}", ""]
    L.append("## 요약")
    for a in diff.get("alerts") or []:
        L.append(f"- {a}")
    L.append("")
    L.append("## 01 질문별 주간 변동")
    for x in diff.get("questions") or []:
        mv = {"prev_n": x.get("prev_n"), "cur_n": x.get("cur_n"), "prev_rank": x.get("prev_rank"), "cur_rank": x.get("cur_rank"), "per_model": x.get("per_model")}
        L.append(f"- [{_STATUS_KO.get(x.get('status'), x.get('status'))}] {x.get('text')} — {_delta_span(mv, lang) or '—'} · GenRank.com: {x.get('genrank_url')}")
    L.append("")
    L.append("## 02 원인 출처 추적")
    for m in diff.get("movers") or []:
        L.append(f"### {'하락 원인' if m.get('direction') == 'drop' else '상승 요인'} — {m.get('text')}")
        mv = m.get("movement") or {}
        L.append(f"- 변동: {_delta_span(mv, lang)}")
        for mc in m.get("models") or []:
            L.append(f"- {mc['model_name']}: {mc.get('change')} (전주 {mc.get('prev_rank')} → 이번 주 {mc.get('cur_rank')}) · 새 인용: {', '.join(mc.get('new_domains') or []) or '—'} · 새 경쟁: {', '.join(mc.get('new_entities') or []) or '—'}")
        if m.get("domains_added"):
            L.append("- 신규 인용 도메인: " + ", ".join(f"{x['domain']}({', '.join(x['models'][:2])})" for x in m["domains_added"][:5]))
        if m.get("domains_removed"):
            L.append("- 인용 이탈 도메인: " + ", ".join(x["domain"] for x in m["domains_removed"][:5]))
        if m.get("entities_added"):
            L.append("- 새로 등장한 경쟁 브랜드: " + ", ".join(x["name"] for x in m["entities_added"][:5]))
        L.append(f"- 근거: {' · '.join(m.get('inputs_used') or [])}")
    L.append("")
    L.append("## 03 원인 도메인 (카테고리 인용 유입/이탈)")
    for x in (diff.get("category_domain_diff") or {}).get("inflow") or []:
        L.append(f"- 유입 {x['domain']}: {x['prev']} → {x['cur']} ({x['delta']:+d})")
    for x in (diff.get("category_domain_diff") or {}).get("outflow") or []:
        L.append(f"- 이탈 {x['domain']}: {x['prev']} → {x['cur']} ({x['delta']:+d})")
    L.append("")
    if diff.get("regions"):
        L.append("## 04 지역 상권 주간 변동")
        for r in diff["regions"]:
            L.append(f"- {r['name']} — 전주 {r['prev_rate'] * 100:.1f}% → 이번 주 {r['cur_rate'] * 100:.1f}% ({r['delta_pp']:+.1f}%p) · 1위 {r.get('prev_top_rival') or '—'} → {r.get('cur_top_rival') or '—'}")
        L.append("")
    L.append("## 입력 API")
    for x in diff.get("inputs_used") or []:
        L.append(f"- {x}")
    L.append("- 출처: GenRank.com · BrandLens 주간 변동 추적은 GenRank.com 공식 지표가 아닌 자체 비교입니다.")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- 변경 알림 .ics
def build_diff_ics(diff: dict, lang: str = "ko") -> str:
    """매주 월요일 09:00 반복 '주간 변동 알림' + 이번 주 변동 항목 일정 (.ics)."""
    bname = (diff.get("brand") or {}).get("name") or "BrandLens"
    slug = (diff.get("brand") or {}).get("slug") or "brand"
    sslug = quote(str(slug), safe="")
    ws, pw = diff.get("week") or "", diff.get("prev_week") or ""
    now_utc = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    # 다음 월요일 09:00 KST (반복 알림 시작)
    today = datetime.now(KST).date()
    d_monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
    share = f"{SITE_BASE}/diff?brand={_qpath(slug)}&week={ws}&prev={pw}"
    alerts = diff.get("alerts") or []
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0",
        "PRODID:-//BrandLens//Weekly Diff Cause Tracer Alerts//KO",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        _ics_fold(f"X-WR-CALNAME:{bname} — BrandLens 주간 변동 알림 ({ws})"),
        "X-WR-TIMEZONE:Asia/Seoul",
        "BEGIN:VTIMEZONE", "TZID:Asia/Seoul", "BEGIN:STANDARD", "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0900", "TZOFFSETTO:+0900", "TZNAME:KST", "END:STANDARD", "END:VTIMEZONE",
    ]

    def vevent(uid, dtstart, dtend, summary, desc, alarm=True, rrule=None):
        lines.append("BEGIN:VEVENT")
        lines.append(_ics_fold(f"UID:{uid}@brandlens-jeongje0927.vercel.app"))
        lines.append(f"DTSTAMP:{now_utc}")
        lines.append(f"DTSTART;TZID=Asia/Seoul:{dtstart}")
        lines.append(f"DTEND;TZID=Asia/Seoul:{dtend}")
        if rrule:
            lines.append(f"RRULE:{rrule}")
        lines.append(_ics_fold(f"SUMMARY:{_ics_escape(summary)}"))
        lines.append(_ics_fold(f"DESCRIPTION:{_ics_escape(desc)}"))
        lines.append(_ics_fold(f"URL:{share}"))
        lines.append("CATEGORIES:BrandLens,주간변동,WeeklyDiff")
        lines.append("TRANSP:OPAQUE")
        if alarm:
            lines.extend(["BEGIN:VALARM", "TRIGGER:-PT15M", "ACTION:DISPLAY", _ics_fold(f"DESCRIPTION:{_ics_escape(summary)}"), "END:VALARM"])
        lines.append("END:VEVENT")

    # 1) 매주 월요일 09:00 반복 — 새 측정 주 확인 알림
    md = d_monday.strftime("%Y%m%d")
    repeat_desc = ("매주 월요일 오전 9시, GenRank.com 새 측정 주가 공개되면 BrandLens 주간 변동 추적을 엽니다.\n"
                   f"이번 주({pw} → {ws}) 변동 요약:\n" + "\n".join(f"· {a}" for a in alerts[:6]) +
                   f"\n\n열기: {share}\n출처: GenRank.com · GenRank.com API v2")
    vevent(f"brandlens-diff-{sslug}-weekly", f"{md}T090000", f"{md}T093000",
           f"[BrandLens 주간 변동 알림] {bname} — AI 검색 추천이 이번 주 어떻게 바뀌었나",
           repeat_desc, alarm=True, rrule="FREQ=WEEKLY;BYDAY=MO")
    # 2) 이번 주 변동 항목 — 다가오는 월요일 09:05 변동 요약, 09:15 원인 도메인
    if alerts:
        vevent(f"brandlens-diff-{sslug}-{ws}-summary", f"{md}T090500", f"{md}T091500",
               f"[BrandLens 변동 {ws}] {alerts[0]} (+{max(0, len(alerts) - 1)})",
               "\n".join(f"· {a}" for a in alerts) + f"\n\n{share}\n출처: GenRank.com", alarm=False)
    for m in (diff.get("movers") or [])[:2]:
        mv = m.get("movement") or {}
        ms = (m.get("models") or [])
        desc = (_delta_span(mv, lang) + "\n" + "\n".join(
            f"· {mc['model_name']}: {mc.get('change')} (전주 {mc.get('prev_rank')} → {mc.get('cur_rank')}) · 새 인용: {', '.join(mc.get('new_domains') or []) or '—'}"
            for mc in ms) + "\n신규 인용 도메인: " + ", ".join(x["domain"] for x in (m.get("domains_added") or [])[:5]) +
            f"\n근거: {' · '.join(m.get('inputs_used') or [])}\n{share}\n출처: GenRank.com")
        vevent(f"brandlens-diff-{sslug}-{ws}-{_ascii_slug(m.get('slug'))}", f"{md}T091500", f"{md}T092500",
               f"[BrandLens 원인 추적] {'하락' if m.get('direction') == 'drop' else '상승'} — {m.get('text')}", desc, alarm=False)
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# --------------------------------------------------------------------------- Flask API 핸들러
def api_diff(args):
    from flask import Response, jsonify

    from allocator import compute_allocation, norm_budget, norm_goal
    from diagnosis import compute_diagnosis
    from helpers import _lang

    lang = _lang(args)
    brand = (args.get("brand") or "").strip()
    if not brand:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    d = compute_diagnosis({"brand": brand, "language": lang})
    alloc = compute_allocation(d, norm_budget(args.get("budget")) if args.get("budget") else None,
                               norm_goal(args.get("goal")) if args.get("goal") else None, lang)
    diff = compute_weekly_diff(d, lang, (args.get("week") or "").strip() or None,
                               (args.get("prev") or "").strip() or None, alloc=alloc)
    fmt = (args.get("format") or "json").lower()
    if fmt in ("md", "markdown"):
        md = diff_markdown(diff, lang)
        slug = quote(str((d.get("brand") or {}).get("slug") or brand), safe="")
        resp = Response(md, mimetype="text/markdown; charset=utf-8")
        resp.headers["Content-Disposition"] = f'attachment; filename="brandlens-weekly-diff-{slug}-{diff.get("week") or ""}.md"'
        resp.headers["Cache-Control"] = "public, s-maxage=1800"
        return resp
    out = dict(diff)
    out["html"] = render_diff_html(diff, lang, compact=True)
    out["ical_url"] = f"/api/diff.ics?brand={_qpath((d.get('brand') or {}).get('slug') or brand)}&language={lang}&week={diff.get('week')}&prev={diff.get('prev_week')}"
    out["md_url"] = f"/api/diff?brand={_qpath((d.get('brand') or {}).get('slug') or brand)}&language={lang}&week={diff.get('week')}&prev={diff.get('prev_week')}&format=md"
    return jsonify(out)


def api_diff_ics(args):
    from flask import Response

    from allocator import compute_allocation, norm_budget, norm_goal
    from diagnosis import compute_diagnosis
    from helpers import _lang

    lang = _lang(args)
    brand = (args.get("brand") or "").strip()
    if not brand:
        raise ApiError(400, "VALIDATION_ERROR", "brand 파라미터가 필요합니다.")
    d = compute_diagnosis({"brand": brand, "language": lang})
    alloc = compute_allocation(d, norm_budget(args.get("budget")) if args.get("budget") else None,
                               norm_goal(args.get("goal")) if args.get("goal") else None, lang)
    diff = compute_weekly_diff(d, lang, (args.get("week") or "").strip() or None,
                               (args.get("prev") or "").strip() or None, alloc=alloc)
    ics = build_diff_ics(diff, lang)
    slug = quote(str((d.get("brand") or {}).get("slug") or brand), safe="")
    resp = Response(ics, mimetype="text/calendar; charset=utf-8")
    resp.headers["Content-Disposition"] = f'attachment; filename="brandlens-weekly-diff-{slug}-{diff.get("week") or ""}.ics"'
    resp.headers["Cache-Control"] = "public, s-maxage=1800"
    return resp
