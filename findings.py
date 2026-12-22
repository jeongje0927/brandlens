"""BrandLens — 이번 주 AI 검색 발견 리포트 (GenRank.com API v2 교차 집계).

'이 서비스가 아니면 알 수 없던' 실측 발견을 카테고리·출처·지역·질문·AI 서비스 6종 매트릭스의
교차 집계로 만든다. 모든 수치에는 근거 GenRank.com API v2 경로와 측정 주가 붙는다.

발견 6종:
  1. surface-bias        AI 서비스별 인용 쏠림 — 인용 답변 중 1위 도메인 비율      ← GET /sources
  2. source-shift        전국 인용 도메인 주간 증감 (전주 → 이번 주)               ← GET /sources?week=…
  3. source-dependency   브랜드별 출처 의존도 위험 지수 (단일 도메인 쏠림 랭킹)     ← GET /entities/{id}/graph
  4. regional-blind      전국 1위인데 지역 상권 4주 0% 사각지대                     ← GET /regions + GET /questions/results
  5. zero-citation-media 카테고리 최다 인용 매체인데 우리 답변엔 0회               ← GET /categories/{key}/citations + /entities/{id}/graph
  6. surface-top1-split  6개 AI 서비스가 가장 많이 부른 브랜드가 갈린다             ← GET /categories/{key}/matrix

이 파일은 SSR(홈·/findings)과 /api/home 의 findings.html 로 그대로 들어간다.
"""
from __future__ import annotations

import html
import time
from concurrent.futures import ThreadPoolExecutor

from genrank_api import ApiError, CACHE_TTL_LONG, _week_label, completed_weeks, genrank_get
from workflow import _type_label, genrank_category_url, genrank_entity_url, genrank_question_url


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


def _sources_week(lang: str, week: str | None = None, limit: int = 100):
    """GET /sources — 한 주 전체 출처 지표(서비스별 셀·답변·인용, 출처 유형, 최다 인용 도메인)."""
    params = {"language": lang, "limit": limit}
    if week:
        params["week"] = week
    try:
        data = genrank_get("sources", params, ttl=CACHE_TTL_LONG)
        return data if isinstance(data, dict) and data.get("domains") else None
    except ApiError:
        return None


def _surface_name_map(d: dict):
    names = {}
    for s in ((d.get("matrix") or {}).get("surfaces") or []):
        if s.get("model_id"):
            names[s["model_id"]] = s.get("name") or s["model_id"]
    return names


def _bm_responses(dom: dict, model_id: str) -> int:
    for x in dom.get("by_model") or []:
        if x.get("model_id") == model_id:
            return int(x.get("responses") or 0)
    return 0


def _surface_rows(src: dict, names: dict):
    rows = []
    domains = src.get("domains") or []
    for s in src.get("surfaces") or []:
        mid = s.get("model_id") or ""
        cited = int(s.get("cited_answers") or 0)
        answers = int(s.get("answers") or 0)
        best_dom, best_resp = "", 0
        for dom in domains:
            r = _bm_responses(dom, mid)
            if r > best_resp:
                best_dom, best_resp = dom.get("domain") or "", r
        rows.append({
            "model_id": mid,
            "name": names.get(mid) or mid.split("/")[-1],
            "asked": int(s.get("asked") or 0),
            "answers": answers,
            "cited_answers": cited,
            "cited_rate": (cited / answers) if answers else 0.0,
            "top_domain": best_dom,
            "top_responses": best_resp,
            "top_share": (best_resp / cited) if cited else 0.0,
        })
    rows.sort(key=lambda r: -r["top_share"])
    return rows


def _domain_week_diff(cur_src: dict, prev_src: dict):
    c1 = {d.get("domain"): d for d in (cur_src.get("domains") or []) if d.get("domain")}
    c2 = {d.get("domain"): d for d in (prev_src.get("domains") or []) if d.get("domain")}
    diffs = []
    for dom in set(c1) | set(c2):
        a = int((c1.get(dom) or {}).get("responses") or 0)
        b = int((c2.get(dom) or {}).get("responses") or 0)
        diffs.append({
            "domain": dom,
            "type": (c1.get(dom) or {}).get("type") or (c2.get(dom) or {}).get("type"),
            "prev": b, "cur": a, "delta": a - b,
            "is_new": dom in c1 and dom not in c2,
            "is_gone": dom in c2 and dom not in c1,
        })
    gains = sorted([x for x in diffs if x["delta"] > 0], key=lambda x: -x["delta"])[:5]
    drops = sorted([x for x in diffs if x["delta"] < 0], key=lambda x: x["delta"])[:5]
    new_entries = sorted([x for x in diffs if x["is_new"]], key=lambda x: -x["cur"])[:5]
    gone_entries = sorted([x for x in diffs if x["is_gone"]], key=lambda x: -x["prev"])[:5]
    return {"gains": gains, "drops": drops, "new_entries": new_entries, "gone_entries": gone_entries}


def _dependency_rows(d: dict, lang: str, top_n: int = 5):
    """카테고리 상위 브랜드 + 현재 브랜드의 답변 인용 출처 집중도 (GET /entities/{id}/graph)."""
    brand = d.get("brand") or {}
    rank_rows = ((d.get("rankings") or {}).get("rows") or [])
    picks = []
    if brand.get("id"):
        picks.append({"id": brand.get("id"), "slug": brand.get("slug"), "name": brand.get("name")})
    for r in rank_rows:
        if len(picks) >= top_n:
            break
        if not r or not r.get("id") or r.get("id") == brand.get("id"):
            continue
        if any(p["id"] == r.get("id") for p in picks):
            continue
        picks.append({"id": r.get("id"), "slug": r.get("slug"), "name": r.get("name")})

    def fetch(p):
        try:
            g = genrank_get(f"entities/{p['id']}/graph", {"language": lang}, ttl=CACHE_TTL_LONG)
        except ApiError:
            g = None
        return p, g

    rows = []
    with ThreadPoolExecutor(max_workers=min(5, max(1, len(picks)))) as ex:
        for p, g in ex.map(fetch, picks):
            if not g:
                continue
            src = sorted(g.get("sources") or [], key=lambda s: -(s.get("answers") or 0))
            total = sum(int(s.get("answers") or 0) for s in src)
            if not total or not src:
                continue
            top1 = src[0]
            top3 = sum(int(s.get("answers") or 0) for s in src[:3])
            share1 = int(top1.get("answers") or 0) / total
            share3 = top3 / total
            risk = "높음" if share1 >= 0.15 else ("주의" if share1 >= 0.10 else "낮음")
            rows.append({
                "id": p["id"], "slug": p.get("slug"), "name": p.get("name"),
                "is_brand": p["id"] == brand.get("id"),
                "domains": len(src), "total_answers": total,
                "top_domain": top1.get("domain"), "top_answers": int(top1.get("answers") or 0),
                "share1": share1, "share3": share3, "risk": risk,
                "to_week": (g.get("window") or {}).get("to_week"),
                "genrank_url": genrank_entity_url(p.get("slug") or p["id"], lang),
            })
    rows.sort(key=lambda r: -r["share1"])
    return rows


def _matrix_bias(d: dict, lang: str):
    matrix = d.get("matrix") or {}
    surfaces = matrix.get("surfaces") or []
    rows = matrix.get("rows") or []
    if not surfaces or not rows:
        return None
    brand_id = (d.get("brand") or {}).get("id")
    out = []
    for i, s in enumerate(surfaces):
        best = None
        tot = 0
        for r in rows:
            cells = r.get("cells") or []
            m = int((cells[i] or {}).get("mentions") or 0) if i < len(cells) else 0
            tot += m
            if m > 0 and (best is None or m > best[1]):
                best = (r.get("name") or "", m)
        brand_row = next((r for r in rows if r.get("id") == brand_id), None)
        bm = bt = 0
        if brand_row and i < len(brand_row.get("cells") or []):
            bm = int((brand_row["cells"][i] or {}).get("mentions") or 0)
            bt = int((brand_row["cells"][i] or {}).get("trials") or 0)
        out.append({
            "model_id": s.get("model_id"), "name": s.get("name") or s.get("model_id"),
            "weight": s.get("weight"),
            "top_entity": best[0] if best else "—", "top_mentions": best[1] if best else 0,
            "top_share": (best[1] / tot) if best and tot else 0.0,
            "total_mentions": tot,
            "brand_mentions": bm, "brand_trials": bt,
            "brand_rate": (bm / bt) if bt else 0.0,
        })
    names = {}
    for r in out:
        names.setdefault(r["top_entity"], []).append(r["name"])
    return {"rows": out, "top_entities": names}


def compute_findings(d: dict, lang: str = "ko", alloc: dict | None = None) -> dict:
    """이번 주 교차 집계 발견 리포트(6종). 데이터가 없는 항목은 건너뛴다."""
    ko = lang != "en"
    brand = d.get("brand") or {}
    pc = d.get("primary_category") or {}
    wk = d.get("week_info") or {}
    week_start = d.get("week_start") or wk.get("week_start") or ""
    week_label = d.get("week_label") or _week_label(week_start, lang)
    weeks = completed_weeks(lang, 4)
    prev_week = weeks[1] if len(weeks) > 1 else None
    prev_label = _week_label(prev_week, lang) if prev_week else ""
    names = _surface_name_map(d)
    alloc = alloc or d.get("allocation") or {}
    items: list[dict] = []

    # ---------- 소스 데이터 (전국 /sources 이번 주 · 전주) ----------
    src_cur = _sources_week(lang)
    src_prev = _sources_week(lang, prev_week) if prev_week else None

    # 1) AI 서비스별 인용 쏠림
    if src_cur:
        srows = _surface_rows(src_cur, names)
        if len(srows) >= 2:
            hi, lo = srows[0], srows[-1]
            ratio = (hi["top_share"] / lo["top_share"]) if lo["top_share"] else 0
            if ko:
                headline = (f"{hi['name']} 인용 답변의 {_pct(hi['top_share'])}가 {hi['top_domain']} 한 곳 — "
                            f"가장 분산된 {lo['name']}({_pct(lo['top_share'])})의 {ratio:.1f}배")
                mid_txt = ", ".join(f"{r['name']} {_pct(r['top_share'])}({r['top_domain']})" for r in srows[1:4])
                body = (f"전국 한국어 AI 답변 {_num(sum(r['answers'] for r in srows))}개의 인용 도메인 상위 100개를 서비스별로 교차 집계했습니다. "
                        f"{hi['name']}은 인용 답변의 {_pct(hi['top_share'])}가 {hi['top_domain']}, 이어서 {mid_txt}. "
                        f"반면 {lo['name']}은 1위 인용이 {lo['top_domain']}({_pct(lo['top_share'])})로 상대적으로 분산돼 있습니다. "
                        f"같은 질문에도 AI 서비스가 보는 웹이 다릅니다.")
            else:
                headline = (f"{_pct(hi['top_share'])} of {hi['name']}'s citing answers cite {hi['top_domain']} — "
                            f"{ratio:.1f}× the most dispersed service {lo['name']} ({_pct(lo['top_share'])})")
                body = (f"Cross-tab of the top 100 cited domains across all Korean AI answers by surface. "
                        f"{hi['name']} leans on {hi['top_domain']} for {_pct(hi['top_share'])} of citing answers; "
                        f"{lo['name']} spreads citations, with {lo['top_domain']} at {_pct(lo['top_share'])}.")
            items.append({
                "id": "surface-bias", "no": 1,
                "kicker": "AI 서비스 6종 × 인용 도메인" if ko else "AI surfaces × cited domains",
                "headline": headline, "body": body,
                "stats": [
                    {"label": "1위 쏠림", "value": _pct(hi["top_share"]), "sub": f"{hi['name']} → {hi['top_domain']}"},
                    {"label": "가장 분산", "value": _pct(lo["top_share"]), "sub": f"{lo['name']} → {lo['top_domain']}"},
                    {"label": "최고/최저 격차", "value": f"{ratio:.1f}배" if ko else f"{ratio:.1f}×", "sub": "인용 답변 중 1위 도메인 비율"},
                ],
                "table": {
                    "cols": ["AI 서비스", "인용 답변 / 전체 답변", "1위 인용 도메인", "인용 답변 중 비율"],
                    "rows": [[r["name"], f"{_num(r['cited_answers'])} / {_num(r['answers'])} ({_pct(r['cited_rate'])})",
                              r["top_domain"], _pct(r["top_share"])] for r in srows],
                },
                "evidence": ["GET /sources?language=ko&limit=100", f"측정 주 {week_label}"],
            })

    # 2) 전국 인용 도메인 주간 증감
    if src_cur and src_prev:
        dd = _domain_week_diff(src_cur, src_prev)
        gains, drops = dd["gains"], dd["drops"]
        if gains and drops:
            g1, g2 = gains[0], (gains[1] if len(gains) > 1 else None)
            d1, d2 = drops[0], (drops[1] if len(drops) > 1 else None)
            if ko:
                headline = (f"전주 대비 인용 급감 {d1['domain']} {d1['delta']:+,}"
                            + (f"·{d2['domain']} {d2['delta']:+,}" if d2 else "")
                            + f" — 급증 {g1['domain']} {g1['delta']:+,}"
                            + (f"·{g2['domain']} {g2['delta']:+,}" if g2 else ""))
                body = (f"전국 AI 답변 인용 도메인 상위 100개의 응답 수를 {prev_label} → {week_label}로 비교했습니다. "
                        f"가장 많이 늘어난 곳은 {g1['domain']}({g1['prev']:,}→{g1['cur']:,}응답)이고, 가장 많이 줄어든 곳은 {d1['domain']}({d1['prev']:,}→{d1['cur']:,}응답)입니다. "
                        + (f"이번 주 새로 상위 100에 진입한 도메인은 {', '.join(x['domain'] for x in dd['new_entries'][:3])} 등 {len(dd['new_entries'])}곳." if dd["new_entries"] else ""))
            else:
                headline = (f"Week-over-week citation shift: {d1['domain']} {d1['delta']:+,}, {g1['domain']} {g1['delta']:+,}")
                body = (f"Top 100 cited domains, {prev_label} → {week_label}: biggest gain {g1['domain']} ({g1['prev']:,}→{g1['cur']:,}); "
                        f"biggest drop {d1['domain']} ({d1['prev']:,}→{d1['cur']:,}).")
            tbl_rows = [[x["domain"], _num(x["prev"]), _num(x["cur"]), f"{x['delta']:+,}", "증가" if x["delta"] > 0 else "감소"] for x in (gains[:4] + drops[:4])]
            items.append({
                "id": "source-shift", "no": 2,
                "kicker": "주간 변동 · 전국 인용 도메인" if ko else "Weekly shift · cited domains",
                "headline": headline, "body": body,
                "stats": [
                    {"label": "최대 급증", "value": f"{g1['delta']:+,}", "sub": g1["domain"]},
                    {"label": "최대 급감", "value": f"{d1['delta']:+,}", "sub": d1["domain"]},
                    {"label": "상위 100 신규 진입", "value": f"{len(dd['new_entries'])}곳", "sub": (dd["new_entries"][0]["domain"] if dd["new_entries"] else "—")},
                ],
                "table": {"cols": ["도메인", "전주 응답", "이번 주 응답", "변동", "방향"], "rows": tbl_rows},
                "evidence": [f"GET /sources?language=ko&limit=100&week={week_start}", f"GET /sources?…&week={prev_week}"],
            })

    # 3) 브랜드별 출처 의존도 위험 지수
    try:
        dep = _dependency_rows(d, lang, 5)
    except Exception:
        dep = []
    if dep:
        b_row = next((r for r in dep if r["is_brand"]), None)
        top = dep[0]
        low = dep[-1]
        focus = b_row or top
        pos = next((i + 1 for i, r in enumerate(dep) if r is focus), 1)
        ratio = (focus["share1"] / low["share1"]) if low["share1"] else 0
        window_from = ""
        if wk.get("week_start"):
            try:
                from datetime import date, timedelta
                w0 = date.fromisoformat(str(focus.get("to_week") or week_start)[:10]) - timedelta(days=21)
                window_from = w0.isoformat()
            except Exception:
                window_from = ""
        if ko:
            headline = (f"{focus['name']} 답변 인용의 {_pct(focus['share1'])}가 {focus['top_domain']} 한 곳 — "
                        f"{pc.get('name') or ''} 상위 {len(dep)}개 브랜드 중 단일 도메인 의존 {pos}위")
            body = (f"최근 4주({window_from or '—'}~{focus.get('to_week') or week_start}) 각 브랜드가 언급된 AI 답변이 인용한 출처 도메인을 /entities/{{id}}/graph로 집계했습니다. "
                    f"{focus['name']}은 총 {focus['total_answers']}회 인용 중 {focus['top_domain']} {focus['top_answers']}회({_pct(focus['share1'])}), 상위 3개 도메인이 {_pct(focus['share3'])}. "
                    f"‘{low['name']}’의 {_pct(low['share1'])}보다 {ratio:.1f}배 쏠려 있습니다. 이 도메인이 흔들리면 AI 답변 인용이 한꺼번에 무너집니다.")
        else:
            headline = (f"{_pct(focus['share1'])} of {focus['name']} citations come from {focus['top_domain']} alone — "
                        f"#{pos} most concentrated of the top {len(dep)} brands")
            body = (f"Last 4 weeks via /entities/{{id}}/graph: {focus['name']} has {focus['top_answers']} of {focus['total_answers']} citations from {focus['top_domain']} "
                    f"({_pct(focus['share1'])}); top-3 domains {_pct(focus['share3'])}.")
        trows = []
        for r in dep:
            trows.append([r["name"], r["top_domain"], _pct(r["share1"]), _pct(r["share3"]),
                          f"{r['risk']} ({r['top_answers']}/{r['total_answers']})" if ko else f"{r['risk']} ({r['top_answers']}/{r['total_answers']})"])
        items.append({
            "id": "source-dependency", "no": 3,
            "kicker": "출처 의존도 위험 지수" if ko else "Source dependency risk",
            "headline": headline, "body": body,
            "stats": [
                {"label": f"{focus['name']} 1위 도메인", "value": _pct(focus["share1"]), "sub": focus["top_domain"]},
                {"label": "상위 3개 도메인", "value": _pct(focus["share3"]), "sub": f"{focus['domains']}개 도메인 중"},
                {"label": "최저 브랜드", "value": _pct(low["share1"]), "sub": f"{low['name']} → {low['top_domain']}"},
            ],
            "table": {"cols": ["브랜드", "1위 인용 도메인", "단일 도메인 의존율", "상위 3개 도메인", "위험도 (1위/전체)"], "rows": trows},
            "evidence": [f"GET /entities/{{id}}/graph ×{len(dep)}", f"최근 4주 · {focus.get('to_week') or week_start} 완료"],
        })

    # 4) 지역 상권 사각지대
    rg = d.get("regions_gap") or {}
    if rg.get("available") and rg.get("regions"):
        rrows = rg["regions"]
        zero = [r for r in rrows if float(r.get("rate_4w") or 0) <= 0.0001]
        pri = rg.get("priority_regions") or zero
        if zero:
            nat = float(rg.get("national_rate") or 0)
            names_txt = "·".join(r.get("name") or "" for r in zero[:5])
            r0 = pri[0] if pri else zero[0]
            r0_top = r0.get("top_rival") or ((r0.get("top_entities") or [{}])[0].get("name")) or "—"
            rgcat = (rg.get("category") or {}).get("name") or pc.get("name") or ""
            if ko:
                headline = (f"{pc.get('name') or ''} {pc.get('rank')}위/{_num(pc.get('total'))}인데 지역 상권({rgcat}) {len(rrows)}곳 중 {len(zero)}곳은 4주 노출 0% — {names_txt}")
                body = (f"전국 AI 노출률 {_pct(nat)} 대비 지역 상권 질문(places-cafes--* {len(rrows)}곳)에서 {len(zero)}곳이 4주 내내 0%입니다(전국 대비 −{nat * 100:.1f}%p). "
                        f"{r0.get('name')}의 지역 1위는 {r0_top}, 질문은 “{r0.get('question_text') or '—'}”. "
                        f"전국 1위 브랜드라는 사실이 지역 상권 질문에서는 통하지 않습니다.")
            else:
                headline = (f"#{pc.get('rank')} nationwide in {pc.get('name')}, yet {len(zero)} of {len(rrows)} regional high streets sit at 0% for 4 weeks")
                body = (f"National visibility {_pct(nat)} vs 0% in {len(zero)} regional questions; #1 in {r0.get('name')} is {r0_top}.")
            items.append({
                "id": "regional-blind", "no": 4,
                "kicker": "지역 상권 × 전국 순위 교차" if ko else "Regional blind spots",
                "headline": headline, "body": body,
                "stats": [
                    {"label": "전국 노출률", "value": _pct(nat), "sub": f"{pc.get('name') or ''} {pc.get('rank')}위/{_num(pc.get('total'))}"},
                    {"label": "4주 0% 지역", "value": f"{len(zero)} / {len(rrows)}곳" if ko else f"{len(zero)} / {len(rrows)}", "sub": f"전국 대비 −{nat * 100:.1f}%p"},
                    {"label": f"{r0.get('name')} 1위", "value": r0_top, "sub": f"우리 {_pct(r0.get('rate_4w'))}"},
                ],
                "table": {
                    "cols": ["지역", "우리 4주 노출률", "전국 대비", "지역 1위", "타깃 질문"],
                    "rows": [[r.get("name"), _pct(r.get("rate_4w")), f"{float(r.get('delta_pp') or 0):+.1f}%p",
                              r.get("top_rival") or ((r.get("top_entities") or [{}])[0].get("name")) or "—",
                              r.get("question_text") or "—"] for r in (zero[:5] if len(zero) >= 3 else pri[:5])],
                },
                "evidence": ["GET /regions?language=ko", f"GET /questions/results?slugs=places-cafes--… ({len(rrows)}개 지역 질문)"],
            })

    # 5) 카테고리 최다 인용인데 우리 답변엔 0회인 매체
    gaps = [g for g in (d.get("source_gap") or []) if (g.get("responses") or 0) > 0]
    gaps.sort(key=lambda g: (0 if g.get("rivals") else 1, -(g.get("responses") or 0)))
    if gaps:
        ch_amount = {c.get("domain"): int(c.get("amount_krw") or 0) for c in (alloc.get("channels") or [])}
        g0 = gaps[0]
        r0 = (g0.get("rivals") or [{}])[0]
        rival_txt = ", ".join(f"{r.get('name')} {r.get('answers')}회" for r in (g0.get("rivals") or [])[:2])
        if ko:
            headline = (f"{g0['domain']}는 카테고리 인용 응답 {g0['responses']}개·질문 {g0['questions']}개인데 {brand.get('name')} 답변 인용은 0회 — 가장 많이 비어 있는 매체")
            body = (f"{pc.get('name') or ''} 카테고리 답변이 이번 주 {g0['domain']}을(를) {g0['responses']}개 응답·{g0['questions']}개 질문에서 인용했고, "
                    f"{g0.get('models') or 0}개 AI 서비스가 씁니다. 경쟁사 인용은 {rival_txt or '없음'}인데 "
                    f"{brand.get('name')} 답변에는 한 번도 나오지 않았습니다. 주간 배분표 02에서 이 도메인에 {_won(ch_amount.get(g0['domain']), lang)}을 배정했습니다.")
        else:
            headline = (f"{g0['domain']}: cited in {g0['responses']} category answers and {g0['questions']} questions, but 0 times in {brand.get('name')} answers")
            body = (f"The most missing source domain for {brand.get('name')} this week; the budget table allocates {_won(ch_amount.get(g0['domain']), lang)} to capture it.")
        trows = []
        for g in gaps[:4]:
            trows.append([g.get("domain"), _type_label(g.get("type"), lang), _num(g.get("responses")), _num(g.get("questions")),
                          ", ".join(f"{r.get('name')} {r.get('answers')}회" for r in (g.get("rivals") or [])[:2]) or "—",
                          _won(ch_amount.get(g.get("domain"), 0), lang) if ch_amount.get(g.get("domain")) else "—"])
        items.append({
            "id": "zero-citation-media", "no": 5,
            "kicker": "출처 공백 × 배분 예산" if ko else "Missing sources × budget",
            "headline": headline, "body": body,
            "stats": [
                {"label": "인용 응답", "value": _num(g0.get("responses")), "sub": f"질문 {_num(g0.get('questions'))}개 · AI 서비스 {g0.get('models') or 0}곳"},
                {"label": "경쟁사 인용", "value": f"{sum(int(r.get('answers') or 0) for r in (g0.get('rivals') or []))}회", "sub": r0.get("name") or "—"},
                {"label": "배정 예산", "value": _won(ch_amount.get(g0["domain"]), lang), "sub": "목표: 빠진 출처 메우기 기준"},
            ],
            "table": {"cols": ["빠진 출처 도메인", "유형", "인용 응답", "인용 질문", "경쟁사 인용", "배정 예산"], "rows": trows},
            "evidence": [f"GET /categories/{pc.get('key')}/citations?language=ko&limit=15&urls=3", f"GET /entities/{brand.get('id')}/graph?language=ko"],
        })

    # 6) AI 6개 서비스가 가장 많이 부른 브랜드가 갈린다 (matrix 교차)
    mb = _matrix_bias(d, lang)
    if mb and mb["rows"]:
        mrows = mb["rows"]
        distinct = [k for k in mb["top_entities"].keys() if k and k != "—"]
        bname = brand.get("name") or ""
        brand_top = mb["top_entities"].get(bname, [])
        hi = max(mrows, key=lambda r: r["brand_rate"])
        lo = min(mrows, key=lambda r: r["brand_rate"])
        r_ratio = (hi["brand_rate"] / lo["brand_rate"]) if lo["brand_rate"] else 0
        others = [f"{k}({', '.join(v)})" for k, v in mb["top_entities"].items() if k != bname and k != "—"]
        if ko:
            headline = (f"‘{pc.get('name') or ''}’ 최근 4주 언급 매트릭스에서 6개 AI 서비스가 가장 많이 부른 브랜드는 {len(distinct)}곳 — "
                        f"{bname} {len(brand_top)}곳" + (f", {', '.join(others)}" if others else ""))
            body = (f"카테고리 상위 브랜드 언급 매트릭스(최근 4주)를 서비스별로 교차 집계했습니다. "
                    f"{bname}은 6개 중 {len(brand_top)}개 서비스에서 언급 1위이지만, "
                    f"{bname} 노출률은 {hi['name']} {_pct(hi['brand_rate'])} vs {lo['name']} {_pct(lo['brand_rate'])}로 {r_ratio:.1f}배 차이가 납니다. "
                    f"브랜드 하나만 챙기지 말고 서비스별로 다른 1위 브랜드를 확인해야 합니다.")
        else:
            headline = (f"Across {pc.get('name')} questions, the 6 AI services name {len(distinct)} different #1 brands — "
                        f"{bname} leads on {len(brand_top)}")
            body = (f"Matrix cross-tab: {bname} visibility ranges from {_pct(lo['brand_rate'])} ({lo['name']}) to {_pct(hi['brand_rate'])} ({hi['name']}).")
        trows = [[r["name"], f"{r['top_entity']} ({r['top_mentions']}회 · {_pct(r['top_share'])})",
                  f"{r['brand_mentions']} / {r['brand_trials']}", _pct(r["brand_rate"])] for r in mrows]
        items.append({
            "id": "surface-top1-split", "no": 6,
            "kicker": "AI 서비스 6종 × 브랜드 언급 매트릭스" if ko else "AI surfaces × brand mention matrix",
            "headline": headline, "body": body,
            "stats": [
                {"label": "서로 다른 1위 브랜드", "value": f"{len(distinct)}곳" if ko else str(len(distinct)), "sub": ", ".join(distinct[:4])},
                {"label": f"{bname} 최고 서비스", "value": _pct(hi["brand_rate"]), "sub": hi["name"]},
                {"label": f"{bname} 최저 서비스", "value": _pct(lo["brand_rate"]), "sub": f"{lo['name']} · 격차 {r_ratio:.1f}배" if ko else lo["name"]},
            ],
            "table": {"cols": ["AI 서비스", "언급 1위 브랜드 (점유율)", f"{bname} 언급/시도", f"{bname} 노출률"], "rows": trows},
            "evidence": [f"GET /categories/{pc.get('key')}/matrix?language=ko&limit=10&pin=…", f"최근 4주 · {(d.get('matrix') or {}).get('window', {}).get('to_week') or week_start} 완료"],
        })

    # 번호 재정리
    for i, it in enumerate(items, 1):
        it["no"] = i
    method = (
        "교차 집계 방법 — GenRank.com API v2 응답을 서버에서 결합: "
        "GET /sources(서비스별 인용 답변·도메인 × 100), GET /categories/{key}/matrix(AI 서비스 6종 × 브랜드 언급), "
        "GET /entities/{id}/graph(브랜드 답변 인용 출처), GET /regions + GET /questions/results(지역 상권 질문), "
        "GET /categories/{key}/citations + GET /entities/{id}/graph(출처 공백). "
        "모든 수치는 요청 시점의 GenRank.com 측정 주 데이터이며 BrandLens 지수와 달리 가공 없이 원 응답을 합산·비교만 합니다."
    ) if ko else "Cross-aggregation method: GenRank.com API v2 (/sources, /matrix, /entities/{id}/graph, /regions, /citations) combined server-side."
    return {
        "available": bool(items), "language": lang,
        "week_start": week_start, "week_label": week_label,
        "prev_week": prev_week, "prev_week_label": prev_label,
        "brand": {"name": brand.get("name"), "slug": brand.get("slug")},
        "category": {"key": pc.get("key"), "name": pc.get("name"), "rank": pc.get("rank"), "total": pc.get("total")},
        "items": items, "method": method,
        "source_note": "출처: GenRank.com · GenRank.com API v2",
    }


def _finding_table_html(tbl: dict) -> str:
    if not tbl or not tbl.get("rows"):
        return ""
    h = ['<div class="table-scroll finding-table-wrap"><table class="alloc-table finding-table"><thead><tr>']
    for c in tbl.get("cols") or []:
        h.append(f"<th>{_e(c)}</th>")
    h.append("</tr></thead><tbody>")
    for row in tbl.get("rows") or []:
        h.append("<tr>" + "".join(f"<td>{_e(c)}</td>" for c in row) + "</tr>")
    h.append("</tbody></table></div>")
    return "".join(h)


def render_findings_html(f: dict, lang: str = "ko", compact: bool = True) -> str:
    """발견 리포트 HTML. compact=True 는 홈 첫 화면용(표 숨김, 3열 그리드), False 는 /findings 전체 리포트."""
    if not f or not f.get("items"):
        return ""
    ko = lang != "en"
    head = "이번 주 AI 검색 발견" if ko else "This week in AI search"
    title = (f"이번 주 AI 검색 발견 {len(f['items'])} — <em>이 서비스에서만 알 수 있는</em> 실측 교차 집계" if ko
             else f"{len(f['items'])} findings this week — cross-tabulated from real GenRank.com data")
    h = ['<section class="findings' + (' findings--compact' if compact else ' findings--full') + '" id="findings" aria-label="' + _e(head) + '">']
    h.append('<header class="findings-head">')
    h.append('<div><div class="kicker">FINDINGS — THIS WEEK IN AI SEARCH · GENRANK.COM CROSS-TAB</div>')
    h.append(f'<h2 class="findings-title">{title}</h2></div>')
    h.append('<div class="findings-meta">'
             f'<span>측정 주 <b>{_e(f.get("week_label"))}</b> (완료) · GenRank.com API v2</span>'
             + (f' <span>전주 {_e(f.get("prev_week_label"))} 대비</span>' if f.get("prev_week_label") else "")
             + ('' if compact else '')
             + (f' · <a href="/findings">전체 발견 리포트 →</a>' if compact else ' · <a href="/#findings">홈으로 →</a>')
             + '</div>')
    h.append('</header>')
    h.append('<ol class="findings-grid">')
    for it in f["items"]:
        h.append(f'<li class="finding finding--{_e(it.get("id"))}" id="finding-{_e(it.get("id"))}">')
        h.append(f'<div class="finding-no">{int(it.get("no") or 0):02d}</div>')
        h.append('<div class="finding-main">')
        h.append(f'<div class="finding-kicker">{_e(it.get("kicker"))}</div>')
        h.append(f'<h3 class="finding-headline">{_e(it.get("headline"))}</h3>')
        h.append(f'<p class="finding-body">{_e(it.get("body"))}</p>')
        stats = it.get("stats") or []
        if stats:
            h.append('<div class="finding-stats">')
            for s in stats:
                h.append(f'<div class="fstat"><span class="fstat-label">{_e(s.get("label"))}</span>'
                         f'<b class="fstat-value">{_e(s.get("value"))}</b><span class="fstat-sub">{_e(s.get("sub"))}</span></div>')
            h.append('</div>')
        if not compact:
            h.append(_finding_table_html(it.get("table") or {}))
        ev = it.get("evidence") or []
        if ev:
            h.append(f'<div class="finding-ev">근거: <code>{_e(" · ".join(ev))}</code> · 출처: GenRank.com</div>')
        h.append('</div></li>')
    h.append('</ol>')
    if not compact:
        h.append(f'<p class="findings-method">{_e(f.get("method"))}</p>')
    h.append('</section>')
    return "".join(h)
