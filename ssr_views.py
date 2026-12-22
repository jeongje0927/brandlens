"""BrandLens — 서버 렌더링(SSR) 페이지: /, /brand/<slug>, /category/<key>, /question/<slug>, /regions,
/robots.txt, /sitemap.xml. 크롤러가 JS 없이 읽어도 실제 GenRank.com API v2 데이터 기반 진단 결과가 HTML에 들어 있다.
각 경로마다 title·meta description·og:*·canonical·JSON-LD 를 서버가 주입한다.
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

import html
import json
import os
import re
import time
from datetime import datetime
from urllib.parse import quote, urlencode

from flask import Response, request

from helpers import (
    PUBLIC_DIR,
    _lang,
)
from genrank_api import (
    ApiError, KST, latest_week,
)
from workflow import (
    DEMO_BRANDS, OG_IMAGE_URL, SITE_BASE, _build_brief, _build_weekly_plan, _qpath, _type_label, genrank_entity_url, site_brand_url, site_category_url, site_question_url,
)
from allocator import (
    DEFAULT_BUDGET, DEFAULT_GOAL, compute_allocation, norm_budget, norm_goal,
)
from diagnosis import (
    build_home_payload, compute_category, compute_diagnosis, compute_presets, compute_question,
)
from shell_template import (
    SHELL_TEMPLATE,
)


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
            h.append(f'<div class="plan-body"><b>{_e(t.get("title"))}</b>' + (f' <span class="alloc-tag">{"예산 " if ko else "budget "}{_e(t.get("budget_label"))}</span>' if t.get("budget_label") else '') + f'<div class="plan-action">{_e(t.get("action"))}</div>')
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
        h.append(f'<a class="btn btn-primary" href="{_e(wl.get("calendar_ics"))}">{"주간 실행 캘린더(.ics) 다운로드" if ko else "Download weekly calendar (.ics)"}</a>')
    if wl.get("brief_md"):
        h.append(f'<a class="btn btn-outline" href="{_e(wl.get("brief_md"))}">{"실행 브리프(.md) 다운로드" if ko else "Download execution brief (.md)"}</a>')
    if b.get("page_url"):
        h.append(f'<a class="btn btn-text" href="{_e(b.get("page_url"))}">{"전체 진단 대시보드 열기" if ko else "Open full diagnosis"}</a>')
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
                h.append(f'<div class="gmeta">{_e(hl)}</div>')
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


def _won(n, lang="ko"):
    try:
        v = int(n)
    except (TypeError, ValueError):
        return "—"
    if lang == "en":
        return f"₩{v:,}"
    if v >= 10000 and v % 10000 == 0:
        return f"{v // 10000:,}만 원"
    return f"{v:,}원"


_BUCKET_DESC = {
    "ko": {
        "channels": "AI 답변이 인용하지만 우리 답변엔 없는 도메인에 콘텐츠·제휴를 집행",
        "regions": "4주 노출률이 0%로 밀린 약세 상권 질문에 로컬 콘텐츠·지도 리뷰를 집행",
        "rivals": "경쟁사가 앞선 공백·열세 질문을 뒤집는 비교 콘텐츠를 집행",
    },
    "en": {
        "channels": "Content and partnerships on domains AI cites but our answers do not",
        "regions": "Local content and map reviews for weak high-street questions stuck at 0%",
        "rivals": "Comparison content to flip gap/behind questions where a rival leads",
    },
}


def _alloc_findings(a, ko, lang="ko"):
    """이번 주 데이터에서 바로 읽히는 발견 3가지를 금액·수치 근거와 함께 보여 준다."""
    brand = (a.get("brand") or {}).get("name") or ""
    cat = a.get("category") or {}
    channels = a.get("channels") or []
    regions = a.get("regions") or []
    rivals = a.get("rival_questions") or []
    items = []
    if channels:
        c0 = channels[0]
        if ko:
            items.append(f'<b>최다 인용 출처 {_e(c0.get("domain"))}</b> — 카테고리 인용 응답 {int(c0.get("citations_responses") or 0)}개·질문 {int(c0.get("citations_questions") or 0)}개인데 '
                         f'{_e(brand)} 답변 인용은 {int(c0.get("graph_answers") or 0)}회. 이 도메인 탈취가 1순위({_won(int(c0.get("amount_krw") or 0), lang)})입니다.')
        else:
            items.append(f'<b>Most-cited source {_e(c0.get("domain"))}</b> — cited in {int(c0.get("citations_responses") or 0)} category answers and {int(c0.get("citations_questions") or 0)} questions, '
                         f'but {int(c0.get("graph_answers") or 0)} times in {_e(brand)} answers. Capture it first ({_won(int(c0.get("amount_krw") or 0), lang)}).')
    if regions:
        r0 = regions[0]
        nat = round(float(r0.get("rate_4w") or 0) - float(r0.get("delta_pp") or 0), 1)
        delta = float(r0.get("delta_pp") or 0)
        rank = cat.get("rank")
        if ko:
            rank_txt = f'{_e(cat.get("name"))} {rank}위/{cat.get("total")}' if rank else _e(cat.get("name"))
            items.append(f'<b>지역 양극화</b> — {_e(brand)}는 {rank_txt}인데 약세 상권 {len(regions)}곳은 4주 노출 0% (전국 {nat:.1f}% 대비 {delta:+.1f}%p). '
                         f'{_e(r0.get("name"))} 1위는 {_e(r0.get("top_rival") or "—")}.')
        else:
            rank_txt = f'#{rank}/{cat.get("total")} in {_e(cat.get("name"))}' if rank else _e(cat.get("name"))
            items.append(f'<b>Regional split</b> — {_e(brand)} is {rank_txt} but {len(regions)} weak regions sit at 0% for 4 weeks ({delta:+.1f}pp vs national {nat:.1f}%). '
                         f'#1 in {_e(r0.get("name"))} is {_e(r0.get("top_rival") or "—")}.')
    if rivals:
        q0 = rivals[0]
        if ko:
            items.append(f'<b>최대 역전 기회</b> — “{_e(q0.get("text"))}” 우리 {_pct(q0.get("ours"), 1)} vs {_e(q0.get("rival_name") or "—")} {_pct(q0.get("rival_inclusion"), 1)} → '
                         f'{_won(int(q0.get("amount_krw") or 0), lang)} 집행.')
        else:
            items.append(f'<b>Biggest overtake chance</b> — “{_e(q0.get("text"))}” us {_pct(q0.get("ours"), 1)} vs {_e(q0.get("rival_name") or "—")} {_pct(q0.get("rival_inclusion"), 1)} → '
                         f'{_won(int(q0.get("amount_krw") or 0), lang)}.')
    if not items:
        return ""
    head = "이번 주 데이터가 말하는 것 3" if ko else "Three findings from this week&#39;s data"
    return (f'<div class="alloc-findings" aria-label="{head}"><div class="alloc-findings-head">{head}</div><ul>'
            + "".join(f"<li>{it}</li>" for it in items) + "</ul></div>")


def _alloc_html(alloc, lang="ko", brand_ref="", budget=None, goal=None):
    """예산·지역·매체 배분 시뮬레이터 HTML (SSR 기본 시나리오 + JS가 같은 컨테이너를 실시간 재계산)."""
    if not alloc:
        return ""
    ko = lang != "en"
    a = alloc
    budget_krw = int(budget or a.get("budget_krw") or 2000000)
    goal_id = goal or a.get("goal") or "sources"
    brand = a.get("brand") or {}
    brand_slug = brand_ref or brand.get("slug") or ""
    presets = a.get("budget_presets") or []
    goals = a.get("goals") or []
    buckets = [b for b in (a.get("buckets") or []) if (b.get("amount_krw") or 0) > 0 or b.get("active")]
    channels = a.get("channels") or []
    regions = a.get("regions") or []
    rivals = a.get("rival_questions") or []
    bdesc = _BUCKET_DESC["en" if not ko else "ko"]
    h = []
    h.append(f'<section class="alloc" id="allocator" data-brand="{_e(brand_slug)}" data-budget="{budget_krw}" data-goal="{_e(goal_id)}">')
    h.append('<header class="alloc-head">')
    h.append('<div class="kicker">ALLOCATOR — WEEKLY MARKETING BUDGET ALLOCATION</div>')
    h.append(f'<h2 class="alloc-title">{_e(brand.get("name") or "")} · {"주간 예산" if ko else "weekly budget"} {_e(a.get("budget_label") or "")} {"배분표" if ko else "allocation"}</h2>')
    h.append(f'<p class="alloc-sub"><b>{"목표" if ko else "Goal"}:</b> {_e(a.get("goal_label"))} — {_e(a.get("goal_desc"))} '
             f'<span class="alloc-meta">{"측정 주 " if ko else "Week "}{_e(a.get("week_label_full") or a.get("week_label") or "")} · '
             f'{"출처: GenRank.com API v2" if ko else "Source: GenRank.com API v2"}</span></p>')
    h.append('</header>')
    # --- 입력기: 주간 예산(프리셋·슬라이더·직접 입력) + 목표
    h.append('<div class="alloc-controls" role="group" aria-label="주간 예산·목표 입력">')
    h.append(f'<div class="alloc-ctrl"><span class="alloc-ctrl-label">{"주간 마케팅 예산 (원)" if ko else "Weekly marketing budget (KRW)"}</span><div class="alloc-presets">')
    for p in presets:
        val = int(p.get("value") or 0)
        on = " on" if val == budget_krw else ""
        h.append(f'<a class="alloc-chip{on}" href="/?budget={val}&amp;goal={_e(goal_id)}#allocator" data-action="alloc-budget" data-budget="{val}">{_e(p.get("label") or _won(val, lang))}</a>')
    h.append('</div><div class="alloc-slider">')
    h.append(f'<input type="range" id="alloc-range" min="500000" max="5000000" step="100000" value="{budget_krw}" aria-label="주간 예산 슬라이더" data-alloc-range>')
    h.append(f'<label class="alloc-num-wrap"><input type="number" id="alloc-budget" name="budget" min="100000" max="50000000" step="100000" value="{budget_krw}" inputmode="numeric" aria-label="주간 예산 직접 입력" data-alloc-number><span>{"원" if ko else "KRW"}</span></label>')
    h.append('</div></div>')
    h.append(f'<div class="alloc-ctrl"><span class="alloc-ctrl-label">{"목표" if ko else "Goal"}</span><div class="alloc-goals">')
    for g in goals:
        on = " on" if g.get("id") == goal_id else ""
        sh = g.get("shares") or {}
        share_txt = (f"매체 {int(round(sh.get('channels', 0) * 100))}% · 지역 {int(round(sh.get('regions', 0) * 100))}% · 역전 {int(round(sh.get('rivals', 0) * 100))}%" if ko
                     else f"media {int(round(sh.get('channels', 0) * 100))}% · regions {int(round(sh.get('regions', 0) * 100))}% · rivals {int(round(sh.get('rivals', 0) * 100))}%")
        h.append(f'<a class="alloc-goal{on}" href="/?budget={budget_krw}&amp;goal={_e(g.get("id"))}#allocator" data-action="alloc-goal" data-goal="{_e(g.get("id"))}"><b>{_e(g.get("label"))}</b><span>{_e(share_txt)}</span></a>')
    h.append('</div></div></div>')

    h.append('<div class="alloc-report" id="allocator-report">')
    # --- 01 총괄
    h.append('<div class="alloc-block">')
    h.append(f'<div class="alloc-block-head"><span class="alloc-idx">01</span><h3>{"예산 배분 총괄" if ko else "Allocation summary"}</h3>'
             f'<span class="alloc-note">{"합계" if ko else "Total"} {budget_krw:,}{"원" if ko else " KRW"} = 100%</span></div>')
    h.append('<div class="table-scroll"><table class="alloc-table alloc-summary-table"><thead><tr>'
             f'<th>{"버킷" if ko else "Bucket"}</th><th class="num">{"비중" if ko else "Share"}</th><th class="num">{"배분 금액" if ko else "Amount"}</th>'
             f'<th class="num">{"집행 대상" if ko else "Targets"}</th><th>{"집행 내용" if ko else "What it buys"}</th></tr></thead><tbody>')
    for i, b in enumerate(buckets):
        cnt = int(b.get("count") or 0)
        unit = ("개 도메인" if b.get("id") == "channels" else "개 상권" if b.get("id") == "regions" else "개 질문") if ko else ("domains" if b.get("id") == "channels" else "regions" if b.get("id") == "regions" else "questions")
        h.append(f'<tr><td><span class="alloc-swatch sw-{i + 1}"></span><b>{_e(b.get("label"))}</b></td>'
                 f'<td class="num">{float(b.get("share_pct") or 0):.1f}%</td>'
                 f'<td class="num strong">{int(b.get("amount_krw") or 0):,}{"원" if ko else " KRW"}</td>'
                 f'<td class="num">{cnt}{unit}</td><td class="alloc-desc">{_e(bdesc.get(b.get("id"), ""))}</td></tr>')
    h.append(f'</tbody><tfoot><tr><td><b>{"합계" if ko else "Total"}</b></td><td class="num">100%</td>'
             f'<td class="num strong">{budget_krw:,}{"원" if ko else " KRW"}</td><td colspan="2"></td></tr></tfoot></table></div>')
    h.append('<div class="alloc-bars" aria-hidden="true">')
    for i, b in enumerate(buckets):
        w = float(b.get("share_pct") or 0)
        if w <= 0:
            continue
        h.append(f'<div class="alloc-bar bar-{i + 1}" style="width:{w:.1f}%"><span>{_e(b.get("label"))} {w:.0f}%</span></div>')
    h.append('</div></div>')

    # --- 02 매체별 집행 금액 (빠진 출처 도메인 쟁탈 ROI)
    h.append('<div class="alloc-block">')
    h.append(f'<div class="alloc-block-head"><span class="alloc-idx">02</span><h3>{"매체별 집행 금액 — 빠진 출처 도메인 쟁탈 ROI" if ko else "Spend by media domain — missing-source capture ROI"}</h3>'
             f'<span class="alloc-note">GET /categories/{_e((a.get("category") or {}).get("key") or "")}/citations · GET /entities/{_e(brand.get("slug") or "")}/graph</span></div>')
    if channels:
        h.append('<div class="table-scroll"><table class="alloc-table"><thead><tr>'
                 f'<th class="num">#</th><th>{"도메인" if ko else "Domain"}</th><th class="num">ROI</th><th class="num">{"인용 응답" if ko else "Cited answers"}</th>'
                 f'<th class="num">{"인용 질문" if ko else "Cited Qs"}</th><th class="num">{"경쟁사 인용" if ko else "Rival cites"}</th>'
                 f'<th class="num">{"비중" if ko else "Share"}</th><th class="num">{"집행 금액" if ko else "Spend"}</th><th>GenRank.com</th></tr></thead><tbody>')
        for c in channels:
            h.append(f'<tr><td class="num">{int(c.get("rank") or 0)}</td>'
                     f'<td><b class="alloc-domain">{_e(c.get("domain"))}</b> <span class="badge-type">{_e(c.get("type_label"))}</span>'
                     f'<div class="alloc-row-note">{_e(c.get("rationale") or "")}</div></td>'
                     f'<td class="num">{float(c.get("roi_score") or 0):.1f}</td>'
                     f'<td class="num">{int(c.get("citations_responses") or 0)}</td>'
                     f'<td class="num">{int(c.get("citations_questions") or 0)}</td>'
                     f'<td class="num">{int(c.get("rival_answers") or 0)}</td>'
                     f'<td class="num">{float(c.get("share_pct") or 0):.1f}%</td>'
                     f'<td class="num strong">{int(c.get("amount_krw") or 0):,}{"원" if ko else ""}</td>'
                     f'<td><a class="ext-mini" href="{_e(c.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">{"질문 보기" if ko else "View"} ↗</a></td></tr>')
        h.append('</tbody></table></div>')
    else:
        h.append(f'<p class="answers-line">{"이번 주 빠진 출처 도메인이 없어 매체 예산은 다른 버킷에 배분했습니다." if ko else "No missing source domains; this bucket was reallocated."}</p>')
    h.append('</div>')

    # --- 03 지역 타깃 배분 (약세 상권)
    h.append('<div class="alloc-block">')
    h.append(f'<div class="alloc-block-head"><span class="alloc-idx">03</span><h3>{"지역 타깃 배분 — 약세 상권" if ko else "Regional target spend — weak high streets"}</h3>'
             f'<span class="alloc-note">GET /regions · GET /questions/results · GET /entities/{_e(brand.get("slug") or "")}</span></div>')
    if regions:
        h.append('<div class="table-scroll"><table class="alloc-table"><thead><tr>'
                 f'<th class="num">#</th><th>{"지역" if ko else "Region"}</th><th class="num">{"우리 4주 노출률" if ko else "Our 4w vis."}</th>'
                 f'<th class="num">{"전국 대비" if ko else "vs national"}</th><th>{"지역 1위" if ko else "Regional #1"}</th>'
                 f'<th>{"타깃 질문" if ko else "Target question"}</th><th class="num">{"비중" if ko else "Share"}</th>'
                 f'<th class="num">{"지역 예산" if ko else "Region budget"}</th><th>GenRank.com</th></tr></thead><tbody>')
        for r in regions:
            delta = float(r.get("delta_pp") or 0)
            h.append(f'<tr><td class="num">{int(r.get("rank") or 0)}</td><td class="heat-name"><b>{_e(r.get("name"))}</b></td>'
                     f'<td class="num">{_pct(r.get("rate_4w"), 1)}</td>'
                     f'<td class="num {"delta-down" if delta < 0 else "delta-up"}">{delta:+.1f}%p</td>'
                     f'<td>{_e(r.get("top_rival") or "—")}</td>'
                     f'<td class="alloc-q">{_e(r.get("question_text") or "—")}</td>'
                     f'<td class="num">{float(r.get("share_pct") or 0):.1f}%</td>'
                     f'<td class="num strong">{int(r.get("amount_krw") or 0):,}{"원" if ko else ""}</td>'
                     f'<td><a class="ext-mini" href="{_e(r.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">{"질문 보기" if ko else "View"} ↗</a></td></tr>')
        h.append('</tbody></table></div>')
    else:
        h.append(f'<p class="answers-line">{"지역 질문 데이터가 없어 지역 예산은 다른 버킷에 배분했습니다." if ko else "No regional data; this bucket was reallocated."}</p>')
    h.append('</div>')

    # --- 04 경쟁사 역전 질문 공략
    h.append('<div class="alloc-block">')
    h.append(f'<div class="alloc-block-head"><span class="alloc-idx">04</span><h3>{"경쟁사 역전 질문 공략" if ko else "Rival-overtake question pushes"}</h3>'
             f'<span class="alloc-note">{"질문별 승패 · 4주 노출률" if ko else "Question verdicts · 4w visibility"}</span></div>')
    if rivals:
        h.append('<div class="table-scroll"><table class="alloc-table"><thead><tr>'
                 f'<th class="num">#</th><th>{"질문" if ko else "Question"}</th><th>{"판정" if ko else "Verdict"}</th>'
                 f'<th>{"우리 vs 경쟁사" if ko else "Us vs rival"}</th><th class="num">{"비중" if ko else "Share"}</th>'
                 f'<th class="num">{"공략 예산" if ko else "Push budget"}</th><th>GenRank.com</th></tr></thead><tbody>')
        for q in rivals:
            v = q.get("verdict") or ""
            h.append(f'<tr><td class="num">{int(q.get("rank") or 0)}</td>'
                     f'<td><a class="alloc-q-link" href="{_e(q.get("page_url") or "#")}">{_e(q.get("text"))}</a></td>'
                     f'<td><span class="verdict v-{_e(v)}">{_e(q.get("verdict_label") or v)}</span></td>'
                     f'<td class="alloc-vs">{"우리 " if ko else "us "}<b>{_pct(q.get("ours"), 1)}</b> vs {_e(q.get("rival_name") or "—")} <b>{_pct(q.get("rival_inclusion"), 1)}</b></td>'
                     f'<td class="num">{float(q.get("share_pct") or 0):.1f}%</td>'
                     f'<td class="num strong">{int(q.get("amount_krw") or 0):,}{"원" if ko else ""}</td>'
                     f'<td><a class="ext-mini" href="{_e(q.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">{"질문 보기" if ko else "View"} ↗</a></td></tr>')
        h.append('</tbody></table></div>')
    else:
        h.append(f'<p class="answers-line">{"열세·공백 질문이 없어 역전 예산은 다른 버킷에 배분했습니다." if ko else "No losing/gap questions; this bucket was reallocated."}</p>')
    h.append('</div>')

    # --- 실행 산출물 연결 + 계산식
    wl = {}
    h.append('<div class="alloc-actions">')
    h.append(f'<a class="btn btn-primary" href="/api/calendar.ics?brand={quote(str(brand_slug), safe="")}&amp;language={lang}&amp;budget={budget_krw}&amp;goal={_e(goal_id)}">'
             f'{"주간 실행 캘린더(.ics) — 배분 예산·지역 타깃 반영" if ko else "Weekly calendar (.ics) — with budget & regions"}</a>')
    h.append(f'<a class="btn btn-outline" href="/api/brief?brand={quote(str(brand_slug), safe="")}&amp;language={lang}&amp;budget={budget_krw}&amp;goal={_e(goal_id)}&amp;format=md">'
             f'{"매체별 PR·콘텐츠 브리프(.md) — 예산 반영" if ko else "Media & PR brief (.md) — with budget"}</a>')
    h.append(f'<a class="btn btn-text" href="/regions?brand={quote(str(brand_slug), safe="")}">{"지역 상권 전체 표 보기 →" if ko else "All regions →"}</a>')
    h.append(f'<button type="button" class="btn btn-quiet" data-action="copy-alloc-link" data-brand="{_e(brand_slug)}" data-budget="{budget_krw}" data-goal="{_e(goal_id)}">{"배분표 링크 복사" if ko else "Copy allocation link"}</button>')
    h.append(f'<button type="button" class="btn btn-quiet" data-action="save-alloc" data-brand="{_e(brand_slug)}" data-budget="{budget_krw}" data-goal="{_e(goal_id)}">{"이 배분 저장" if ko else "Save this allocation"}</button>')
    h.append('</div>')
    h.append(f'<p class="alloc-sub">{"캘린더(.ics)를 구독하면 매주 월요일 새 측정 주 기준 실행 일정이 자동으로 들어옵니다. 저장한 배분은 이 브라우저에 남아 다음 방문 때 이어서 볼 수 있습니다." if ko else "Subscribe to the .ics calendar to get each Monday&#39;s execution schedule; saved allocations stay in this browser for your next visit."}</p>')
    fm = a.get("formula") or {}
    h.append(f'<p class="alloc-formula"><b>{"계산식" if ko else "Formula"}</b> — '
             f'{"매체 ROI: " if ko else "Media ROI: "}{_e(fm.get("channel_roi") or "")} · '
             f'{"지역 우선도: " if ko else "Region severity: "}{_e(fm.get("region_severity") or "")} · '
             f'{"질문 공략: " if ko else "Question push: "}{_e(fm.get("rival_weight") or "")}. '
             f'{"한 항목에 예산의 50%를 넘기지 않습니다. 데이터: " if ko else "No single item takes more than 50%. Data: "}'
             f'{_e(" · ".join(a.get("inputs_used") or []))} — {"출처: GenRank.com API v2" if ko else "Source: GenRank.com API v2"}</p>')
    h.append('</div></section>')
    return "".join(h)


def _home_change_html(diff, lang, brand_slug):
    """첫 화면 직후 1줄짜리 '주간 변동·원인 추적' 띠배너 — 이번 주 추천이 왜 바뀌었는지와 알림·원인 추적 링크."""
    if not diff or not diff.get("available"):
        return ""
    ko = lang != "en"
    alerts = [str(a) for a in (diff.get("alerts") or [])]
    sm = diff.get("summary") or {}
    if ko:
        stat = next((a for a in alerts if a.startswith("질문 ")), f"질문 {sm.get('questions_total')}개 중 {sm.get('mentioned_cur')}개 언급(전주 {sm.get('mentioned_prev')}개) — 이탈 {sm.get('lost')}·진입 {sm.get('gained')}·하락 {sm.get('down')}·상승 {sm.get('up')}")
        drop = next((a for a in alerts if a.startswith("하락 원인")), "")
        cause = next((a for a in alerts if a.startswith("새로 인용된 원인 도메인")), "")
        rival = next((a for a in alerts if a.startswith("새로 등장한 경쟁 브랜드")), "")
        rise = next((a for a in alerts if a.startswith("상승 요인")), "")
    else:
        stat = next((a for a in alerts if a.lower().startswith("stated ") or "questions" in a), f"mentioned in {sm.get('mentioned_cur')} of {sm.get('questions_total')} questions (prev {sm.get('mentioned_prev')}) — lost {sm.get('lost')} · gained {sm.get('gained')} · down {sm.get('down')} · up {sm.get('up')}")
        drop = next((a for a in alerts if "drop" in a.lower()), "")
        cause = next((a for a in alerts if "newly cited" in a.lower() or "new domain" in a.lower()), "")
        rival = next((a for a in alerts if "new rival" in a.lower() or "new competitor" in a.lower()), "")
        rise = next((a for a in alerts if "rise" in a.lower() or "gained" in a.lower()), "")
    bq = quote(str(brand_slug or ""), safe="")
    wk = diff.get("week") or ""; pw = diff.get("prev_week") or ""
    share_q = f"&amp;week={_e(wk)}&amp;prev={_e(pw)}" if wk and pw else ""
    h = ['<section class="container home-change" id="weekly-change" aria-label="이번 주 주간 변동 요약">']
    h.append('<div class="hc-main">')
    h.append(f'<div class="kicker">WEEKLY DIFF &amp; CAUSE · {_e(pw)} → {_e(wk)} · {"출처: GenRank.com" if ko else "Source: GenRank.com"}</div>')
    h.append(f'<p class="hc-line"><b>{"이번 주 추천은 왜 바뀌었나" if ko else "Why did the answers change?"}</b> — {_e(stat)}' + (f' &nbsp;·&nbsp; {_e(drop)}' if drop else "") + '</p>')
    sub = " · ".join(x for x in (cause, rival) if x)
    if sub:
        h.append(f'<p class="hc-sub">{_e(sub)}' + (f' · {_e(rise)}' if rise else "") + '</p>')
    h.append('</div><div class="hc-actions">')
    h.append(f'<a class="btn btn-primary btn-sm" href="/api/diff.ics?brand={bq}&amp;language={lang}">{"매주 월 09:00 변동 알림 (.ics)" if ko else "Weekly change alert (.ics)"}</a>')
    h.append(f'<a class="btn btn-outline btn-sm" href="/diff?brand={bq}&amp;language={lang}{share_q}">{"주간 변동·원인 추적 전체 →" if ko else "Open weekly diff →"}</a>')
    h.append('</div></section>')
    return "".join(h)


def _home_findings_strip(f, lang):
    """첫 화면용 6열 '이번 주 AI 검색 발견 6' 요약 띠 — 헤드라인 + 대표 수치만, 본문은 아래 발견 리포트/·/findings."""
    items = (f or {}).get("items") or []
    if not items:
        return ""
    ko = lang != "en"
    h = ['<section class="container findings-strip" id="findings-strip" aria-label="이번 주 AI 검색 발견 6 요약">']
    h.append(f'<div class="fs-head"><span class="kicker">FINDINGS — THIS WEEK IN AI SEARCH · {"출처: GenRank.com" if ko else "Source: GenRank.com"}</span>'
             f'<a href="/findings{("" if ko else "?lang=en")}">{"발견 6 전체 리포트 →" if ko else "Full findings report →"}</a></div>')
    h.append('<ol class="fs-grid">')
    for it in items[:6]:
        st = (it.get("stats") or [{}])[0]
        h.append(f'<li class="fs-item"><span class="fs-no">{int(it.get("no") or 0):02d}</span>'
                 f'<b class="fs-headline">{_e(it.get("headline"))}</b>'
                 f'<span class="fs-stat"><em>{_e(st.get("value"))}</em> {_e(st.get("label"))}</span></li>')
    h.append('</ol></section>')
    return "".join(h)


def _home_ssr_main(lang, home, full_diag, error=None, alloc=None):
    up = home.get("user_problem") or {}
    wk = home.get("week_info") or {}
    ko = lang != "en"
    alloc = alloc or (full_diag or {}).get("allocation") or home.get("allocation") or {}
    budget_krw = int(alloc.get("budget_krw") or 2000000)
    goal_id = alloc.get("goal") or "sources"
    goal_label = alloc.get("goal_label") or ("빠진 출처 메우기" if ko else "Fill missing sources")
    bname = ((full_diag or {}).get("brand") or {}).get("name") or (alloc.get("brand") or {}).get("name") or (home.get("demo_brand") or "")
    buckets = alloc.get("buckets") or []
    h = []
    h.append('<div class="ssr-home">')
    h.append('<section class="frontpage"><div class="frontpage-main">')
    h.append(f'<div class="kicker">AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터 · GenRank.com API v2 · 측정 주 {_e(wk.get("label_full") or wk.get("label"))}</div>')
    when_txt = (up.get("when") or "").split(" (")[0]
    h.append(f'<h1 class="front-title">{"매주 월요일 오전 9시, 이번 주 홍보 예산 <em>" + _won(budget_krw, lang) + "</em>을 어디에 쓸지 정하는 배분표" if ko else "Monday 9:00 AM — where does this week&#39;s <em>" + _won(budget_krw, lang) + "</em> marketing budget go?"}</h1>')
    h.append(f'<p class="front-lede"><b>{"누가" if ko else "Who"}</b> {_e(up.get("who"))} &nbsp;·&nbsp; <b>{"언제" if ko else "When"}</b> {_e(when_txt)}</p>')
    h.append(f'<p class="front-lede-sub">{"6개 AI에 질문 20개 복붙 2시간 → 실제 GenRank.com 데이터로 " if ko else "2 hours of copy-pasting questions into 6 AI services → "}'
             f'<b>{"30초 예산 배분표" if ko else "30-second budget allocation"}</b>{" · 예산·목표를 바꾸면 즉시 재계산." if ko else " · recalculates instantly."}</p>')
    h.append('<form class="search-box ssr-search" role="search" action="/" method="get">'
             f'<input type="text" name="q" id="home-search-input" placeholder="{"브랜드 이름을 입력하세요 (예: 스타벅스, 맘스터치, 교촌치킨)" if ko else "Search a brand (e.g. Starbucks)"}" aria-label="{"브랜드 검색" if ko else "Search brand"}">'
             f'<button type="submit" class="btn btn-primary">{"검색" if ko else "Search"}</button></form>')
    h.append('</div><aside class="front-aside">')
    h.append(f'<div class="aside-head"><span>{_e(bname)} · {_e(_won(budget_krw, lang))} {"배분 요약" if ko else "allocation"}</span><b>{_e(goal_label)}</b></div>')
    h.append('<table class="aside-table"><tbody>')
    for i, b in enumerate(buckets):
        if not (b.get("amount_krw") or 0):
            continue
        h.append(f'<tr><th><span class="alloc-swatch sw-{i + 1}"></span>{_e(b.get("label"))}</th>'
                 f'<td class="num"><b>{int(b.get("amount_krw") or 0):,}{"원" if ko else ""}</b></td>'
                 f'<td class="num muted">{float(b.get("share_pct") or 0):.0f}%</td></tr>')
    h.append(f'</tbody><tfoot><tr><th>{"합계" if ko else "Total"}</th><td class="num"><b>{budget_krw:,}{"원" if ko else ""}</b></td><td class="num muted">100%</td></tr></tfoot></table>')
    h.append(f'<p class="aside-foot">{"매체 " if ko else ""}{len(alloc.get("channels") or [])}{"곳 · 지역 " if ko else " channels · "}{len(alloc.get("regions") or [])}{"곳 · 질문 " if ko else " regions · "}{len(alloc.get("rival_questions") or [])}{"개에 배분" if ko else " questions"} · '
             f'<a href="#allocator">{"배분표 내려가기 ↓" if ko else "See allocation ↓"}</a></p>')
    h.append('</aside></section>')
    if error:
        h.append(f'<section class="container"><div class="callout warn">{"실시간 진단 데이터를 불러오지 못했습니다" if ko else "Could not load live diagnosis"}: {_e(error)}</div></section>')
    elif full_diag:
        # v5 순서: 히어로 → 이번 주 변동 1줄 → 예산 배분 시뮬레이터(첫 화면에서 바로 사용) → 발견 6 → 주간 변동 상세
        if home.get("diff") and home["diff"].get("available"):
            h.append(_home_change_html(home["diff"], lang, (alloc.get("brand") or {}).get("slug") or (home.get("diff").get("brand") or {}).get("slug")))
        if home.get("findings") and home["findings"].get("items"):
            h.append(_home_findings_strip(home["findings"], lang))
        h.append(f'<section class="container alloc-wrap home-alloc" id="allocator-wrap">{_alloc_html(alloc, lang, brand_ref=alloc.get("brand", {}).get("slug") or "", budget=budget_krw, goal=goal_id)}</section>')
        if home.get("findings") and home["findings"].get("html"):
            h.append(f'<section class="container findings-wrap">{home["findings"]["html"]}</section>')
        if home.get("diff") and home["diff"].get("html"):
            h.append(f'<section class="container diff-wrap">{home["diff"]["html"]}</section>')
        h.append('<section class="container ssr-briefing">')
        h.append(f'<div class="block-head"><div><div class="kicker">DIAGNOSIS — 배분 근거가 된 이번 주 실제 수치</div>'
                 f'<h2 class="block-title">{"이번 주 AI 검색 진단 — " if ko else "Live diagnosis this week — "}{_e(bname)}</h2>'
                 f'<p class="block-sub">{"GenRank.com API v2 실제 데이터로 서버에서 렌더링한 진단입니다. 검색·경쟁사 비교·질문 상세·예산 재계산은 JavaScript로 이어집니다." if ko else "Server-rendered from real GenRank.com API v2 data."}</p></div></div>')
        h.append(_ssr_diagnosis(full_diag, lang))
        h.append('</section>')
    if home.get("presets"):
        h.append(f'<section class="container home-section"><div class="block-head"><div><div class="kicker">EXPLORE</div><h2 class="block-title">{"인기 카테고리로 바로 배분표 만들기" if ko else "Allocate for a popular category"}</h2></div></div><div class="preset-grid">')
        for p in home["presets"][:8]:
            leaders = " · ".join(_e(l.get("name")) for l in (p.get("leaders") or [])[:3])
            h.append(f'<article class="preset-card"><div class="preset-cat"><h3>{_e(p.get("name"))}</h3><small>{leaders}</small></div>'
                     f'<div class="preset-actions"><a class="btn btn-primary" href="{_e(p.get("page_url"))}">{_e(p.get("name"))} {"카테고리" if ko else "category"}</a>'
                     f'<a class="btn btn-outline" href="{_e(p.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank.com ↗</a></div></article>')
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
    alloc = None
    budget_arg = (request.args.get("budget") or "").strip()
    goal_arg = (request.args.get("goal") or "").strip()
    week_arg = (request.args.get("week") or "").strip()
    prev_arg = (request.args.get("prev") or "").strip()
    if full_diag:
        budget = norm_budget(budget_arg) if budget_arg else DEFAULT_BUDGET
        goal = norm_goal(goal_arg) if goal_arg else DEFAULT_GOAL
        alloc = compute_allocation(full_diag, budget, goal, lang)
        if budget != DEFAULT_BUDGET or goal != DEFAULT_GOAL:
            full_diag["allocation"] = alloc
            full_diag["weekly_plan"] = _build_weekly_plan(full_diag, lang, alloc)
            full_diag["brief"] = _build_brief(full_diag, lang, alloc)
        home["allocation"] = alloc
        if isinstance(home.get("diagnosis"), dict):
            home["diagnosis"]["allocation"] = alloc
        # 교차 집계 발견 리포트 · 주간 변동 추적은 현재 시나리오 예산을 반영해 다시 렌더
        try:
            from findings import compute_findings, render_findings_html
            f = compute_findings(full_diag, lang, alloc)
            f["html"] = render_findings_html(f, lang, compact=True)
            home["findings"] = f
        except Exception:
            pass
        try:
            from diff_tracer import compute_weekly_diff, render_diff_html
            df = compute_weekly_diff(full_diag, lang, week=week_arg or None, prev=prev_arg or None, alloc=alloc)
            df["html"] = render_diff_html(df, lang, compact=True)
            home["diff"] = df
        except Exception:
            pass
    if full_diag:
        b = full_diag.get("brand") or {}; sc = full_diag.get("score") or {}; pc = full_diag.get("primary_category") or {}
        title = (f"{b.get('name')} AI 검색 마케팅 예산 배분표 — 주간 {alloc.get('budget_label')} · {alloc.get('goal_label')} | BrandLens Allocator" if ko else
                 f"{b.get('name')} AI search marketing budget allocation — {alloc.get('budget_label')} · {alloc.get('goal_label')} | BrandLens Allocator")
        desc = (f"매주 월요일 오전 9시, 1인·소규모 F&B/프랜차이즈 브랜드 마케터·대표가 이번 주 홍보 예산({alloc.get('budget_label')})을 어디에 쓸지 정하는 AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터. "
                f"GenRank.com API v2 실제 데이터({full_diag.get('week_label')})로 {b.get('name')}의 빠진 출처 도메인·약세 지역 상권·열세 질문에 매체별·지역별 집행 금액을 자동 배분하고 화~금 .ics 캘린더·매체별 PR 브리프(.md)에 반영합니다. "
                f"BrandLens 지수 {sc.get('value')} {sc.get('grade')} · {pc.get('name')} {pc.get('rank')}위/{pc.get('total')} · AI 답변 노출률 {_pct((b.get('score_summary') or {}).get('inclusion_rate_4w'))}." if ko else
                f"An AI search marketing budget allocation simulator for F&B brand marketers. Allocate a weekly budget across missing source domains, weak regional high streets and rival-overtake questions using real GenRank.com API v2 data.")
    else:
        title = "BrandLens Allocator — AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터 (출처: GenRank.com)" if ko else "BrandLens Allocator — AI search marketing budget allocator"
        desc = "GenRank.com API v2 실제 데이터로 이번 주 홍보 예산을 빠진 출처 도메인·약세 지역 상권·열세 질문에 자동 배분하는 AI 검색 마케팅 예산 시뮬레이터." if ko else "Allocate weekly marketing budget across sources, regions and questions with real GenRank.com data."
    canonical = SITE_BASE + ("/" if lang == "ko" else "/?lang=en")
    ssr_main = _home_ssr_main(lang, home, full_diag, error, alloc)
    ssr_data = {"home": home}
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "BrandLens Allocator", "url": SITE_BASE + "/",
         "description": desc, "inLanguage": "ko" if ko else "en",
         "publisher": {"@type": "Organization", "name": "BrandLens"}},
        {"@type": "SoftwareApplication", "name": "BrandLens Allocator — AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터",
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
    title = (f"{cname} AI 추천 순위·질문 — 카테고리별 순위와 질문 | BrandLens (GenRank.com 데이터)" if ko
             else f"{cname} AI recommendation ranking & questions | BrandLens")
    desc = (f"{cd.get('week_label')} GenRank.com 데이터 기준 {cname} 카테고리: 1위 {leaders[0].get('name') if leaders else '—'}, "
            f"질문 {_num(c.get('questions'))}개·브랜드 {_num(c.get('brands'))}개. 질문별 GenRank.com 원문 링크와 AI 서비스별 점유 히트맵." if ko else
            f"{cname}: top brands, {_num(c.get('questions'))} questions and AI service share heatmap from GenRank.com data.")
    canonical = f"{SITE_BASE}/category/{_qpath(key)}"
    h = []
    h.append('<div class="container diag-wrap ssr-category">')
    h.append(f'<nav class="breadcrumb"><a class="link" href="/">홈</a><span class="sep">/</span><span class="here">{_e(cname)}</span></nav>')
    h.append('<div class="card diag-head"><div class="brand-identity"><div class="brand-avatar" aria-hidden="true">◎</div><div style="min-width:0">')
    h.append(f'<h1 class="brand-name">{_e(cname)} <span style="font-size:16px;font-weight:700;color:var(--muted)">카테고리별 순위와 질문</span></h1>')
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
    alloc = d.get("allocation") or compute_allocation(d, DEFAULT_BUDGET, DEFAULT_GOAL, lang)
    region_budget = {r.get("question_slug"): r for r in (alloc.get("regions") or []) if r.get("question_slug")}
    cname = (rg.get("category") or {}).get("name") or ""
    title = (f"지역 상권별 AI 추천 온도차·권장 지역 예산 — {b.get('name')} {cname} | BrandLens Allocator (GenRank.com)" if ko
             else f"Regional AI recommendation gap & regional budget — {b.get('name')} {cname} | BrandLens Allocator")
    desc = (f"GenRank.com 지역(Regions) 인덱스로 서울·경기·부산 등 {len(rg.get('regions') or [])}개 지역 상권의 AI 추천 온도를 비교하고, "
            f"약세 상권에 배분할 권장 주간 예산(원)을 계산합니다. {rg.get('summary') or ''}" if ko else
            f"Compare AI recommendation temperature across regions using the GenRank.com regional index and see the recommended weekly budget per weak high street.")
    canonical = SITE_BASE + ("/regions" if lang == "ko" else "/regions?lang=en")
    rg_html = ""
    if rg.get("available"):
        rg_html = ('<section class="card section-body"><div class="kicker">REGIONS — HIGH-STREET AI VISIBILITY</div>'
                   f'<h2 class="block-title">{"지역별 AI 추천 온도차" if ko else "Regional AI recommendation gap"} — {_e(b.get("name"))} · {_e(cname)}</h2>'
                   f'<p class="answers-line">{_e(rg.get("summary"))}</p>'
                   f'<p class="callout info"><b>{"기본 배분 시나리오" if ko else "Default allocation"}:</b> '
                   + (f'{"주간 예산 " if ko else "weekly budget "}{_e(alloc.get("budget_label"))} · {"목표" if ko else "goal"}: {_e(alloc.get("goal_label"))} — '
                      f'{"약세 " if ko else ""}{len(region_budget)}{"개 상권에 합계 " if ko else " regions, total "}'
                      f'{sum(int(x.get("amount_krw") or 0) for x in region_budget.values()):,}{"원을 배분했습니다." if ko else " KRW allocated."} '
                      f'<a href="/#allocator">{"홈 시뮬레이터에서 예산·목표 바꾸기 →" if ko else "Change budget/goal in the simulator →"}</a>') + '</p>'
                   f'<div class="heat-scroll"><table class="heat"><thead><tr>'
                   f'<th>{"지역" if ko else "Region"}</th><th>{"질문" if ko else "Question"}</th><th>{"4주 노출률" if ko else "4w vis."}</th>'
                   f'<th>{"전국 대비" if ko else "vs national"}</th><th>{"이번 주" if ko else "This week"}</th><th>{"지역 순위" if ko else "Regional rank"}</th>'
                   f'<th>{"지역 1위" if ko else "Regional #1"}</th><th>{"권장 주간 예산" if ko else "Recommended budget"}</th><th>GenRank.com</th></tr></thead><tbody>')
        for r in (rg.get("regions") or []):
            top = ", ".join(t.get("name") or "" for t in (r.get("top_entities") or [])[:1])
            ab = region_budget.get(r.get("question_slug"))
            btxt = (f'<b>{int(ab.get("amount_krw") or 0):,}{"원" if ko else ""}</b> <small class="muted">{float(ab.get("share_pct") or 0):.1f}%</small>' if ab else "—")
            rg_html += (f'<tr><td class="heat-name">{_e(r.get("name"))}</td><td>{_e(r.get("question_text"))}</td>'
                        f'<td><span class="chip">{_pct(r.get("rate_4w"), 1)}</span></td><td class="{ "delta-up" if (r.get("delta_pp") or 0) > 0 else "delta-down" }">{r.get("delta_pp"):+}%p</td><td>{_pct(r.get("week_rate"), 1)}</td>'
                        f'<td>{_e(str(r.get("rank_in_region")) if r.get("rank_in_region") else "—")}</td><td>{_e(top or "—")}</td>'
                        f'<td class="num">{btxt}</td>'
                        f'<td><a class="ext-mini" href="{_e(r.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">{"질문 페이지" if ko else "Question"} ↗</a></td></tr>')
        rg_html += '</tbody></table></div></section>'
    else:
        rg_html = f'<div class="callout muted">{_e(rg.get("reason") or "지역 데이터가 없습니다.")}</div>'
    main = ('<div class="container diag-wrap ssr-regions">'
            f'<nav class="breadcrumb"><a class="link" href="/">{"홈" if ko else "Home"}</a><span class="sep">/</span><span class="here">{"지역 상권 온도차" if ko else "Regional gap"}</span></nav>'
            f'<div class="card diag-head" style="grid-template-columns:1fr"><div class="brand-identity"><div class="brand-avatar">◎</div><div>'
            f'<h1 class="brand-name">{"지역 상권별 AI 추천 온도차 · 권장 지역 예산" if ko else "Regional AI recommendation gap & budget"}</h1>'
            f'<p class="brand-desc">{"GenRank.com 지역(Regions) API 와 지역 질문 데이터를 엮어, 서울·경기·부산 등 상권별 AI 추천 격차와 로컬 마케팅에 배분할 권장 주간 예산을 보여줍니다." if ko else "Regional AI visibility gaps and the recommended weekly budget for local marketing."} {"측정 주 " if ko else "Week "}{_e(wk.get("label_full") or wk.get("label"))}</p>'
            f'<div class="badge-row"><a class="chip chip--amber" href="{_e(b.get("page_url"))}">{_e(b.get("name"))} {"전체 진단 보기 →" if ko else "full diagnosis →"}</a>'
            f'<a class="chip chip--outline" href="{_e((rg.get("category") or {}).get("genrank_url") or b.get("genrank_url"))}" target="_blank" rel="noopener noreferrer">GenRank.com ↗</a></div>'
            f'</div></div></div>' + rg_html + f'<p class="ssr-source">{"출처: GenRank.com · GenRank.com API v2" if ko else "Source: GenRank.com · GenRank.com API v2"}</p></div>')
    html_out = _render_shell(lang, "regions", title, desc, canonical, main, _week_inner(wk, lang), ssr_data={})
    return Response(html_out, mimetype="text/html; charset=utf-8")


def page_findings(lang="ko"):
    """전체 발견 리포트 — 교차 집계 6종 + 표 + 근거 API 경로·측정 주."""
    ko = lang != "en"
    wk = latest_week(lang)
    demo = DEMO_BRANDS.get(lang, DEMO_BRANDS["ko"])
    d = compute_diagnosis({"brand": demo, "language": lang})
    alloc = d.get("allocation") or compute_allocation(d, DEFAULT_BUDGET, DEFAULT_GOAL, lang)
    from findings import compute_findings, render_findings_html
    f = compute_findings(d, lang, alloc)
    body = render_findings_html(f, lang, compact=False)
    items = f.get("items") or []
    top_head = (items[0].get("headline") if items else "이번 주 AI 검색 발견")
    title = (f"이번 주 AI 검색 발견 리포트 — {top_head[:48]} | BrandLens (GenRank.com 교차 집계)" if ko
             else f"This week in AI search — cross-tabulated findings | BrandLens")
    desc = (
        f"{f.get('week_label')} GenRank.com API v2 교차 집계: AI 서비스 6종 인용 쏠림, 전국 인용 도메인 주간 증감, "
        f"브랜드별 출처 의존도 위험 지수, 전국 1위인데 지역 상권 4주 0% 사각지대, 우리 답변엔 0회인 최다 인용 매체. "
        + (f"{items[0]['headline']}." if items else "")
        if ko else
        f"Cross-tabulated GenRank.com API v2 findings: surface citation bias, weekly source shift, dependency risk, regional blind spots and zero-citation media."
    )
    canonical = SITE_BASE + ("/findings" if lang == "ko" else "/findings?lang=en")
    h = []
    h.append('<div class="container findings-page">')
    h.append(f'<nav class="breadcrumb"><a class="link" href="/">{"홈" if ko else "Home"}</a><span class="sep">/</span>'
             f'<span class="here">{"발견 리포트" if ko else "Findings"}</span></nav>')
    h.append('<div class="findings-page-head"><div class="kicker">FINDINGS REPORT — GENRANK.COM API v2 CROSS-TAB</div>'
             f'<h1>{"이번 주 AI 검색에서 나온 뉴스 같은 발견 " if ko else "News-grade findings from this week&#39;s AI search "}<em>{len(items)}{"가지" if ko else ""}</em></h1>'
             f'<p>{"카테고리·출처·지역·질문·AI 서비스 6종 매트릭스 교차 집계. 모든 수치에 근거 API 경로와 측정 주를 붙였고, 어느 것도 추정·가공이 아닌 GenRank.com API v2 원 응답의 합산·비교입니다." if ko else "Every number is cross-tabulated from raw GenRank.com API v2 responses, with the API path and measured week attached."}</p>'
             f'<div class="findings-meta"><span>측정 주 <b>{_e(wk.get("label_full") or wk.get("label"))}</b></span>'
             f'<span>출처: <b>GenRank.com</b> (GenRank.com API v2)</span>'
             f'<a href="/diff">{"주간 변동·원인 추적 →" if ko else "Weekly diff & cause tracer →"}</a>'
             f'<a href="/#allocator">{"예산 배분 시뮬레이터 →" if ko else "Budget allocator →"}</a></div></div>')
    h.append(body)
    h.append('<div class="findings-cta"><div><h2>' + ("이 발견을 내 브랜드 숫자로 확인하세요" if ko else "Check these for your brand") + '</h2>'
             '<p>' + ("홈에서 브랜드 이름을 검색하면 같은 교차 집계와 주간 변동 추적이 그 브랜드 데이터로 계산됩니다." if ko else "Search a brand on the home page to recompute findings and weekly diff for that brand.") + '</p></div>'
             '<form class="search-box" role="search" action="/" method="get">'
             f'<input type="text" name="q" placeholder="{"브랜드 이름 (예: 스타벅스)" if ko else "Brand name"}" aria-label="브랜드 검색">'
             f'<button type="submit" class="btn btn-primary">{"검색" if ko else "Search"}</button></form></div>')
    h.append(f'<p class="ssr-source">{"출처: GenRank.com · GenRank.com API v2 · 측정 주 " if ko else "Source: GenRank.com · API v2 · week "}{_e(wk.get("label_full") or wk.get("label"))} · '
             f'{"모든 수치는 원 응답의 합산·비교이며 GenRank.com 공식 지표가 아닙니다. AI 추천 순위는 품질·판매 순위를 의미하지 않습니다." if ko else "All figures are our aggregation of raw API responses."}</p>')
    h.append('</div>')
    jsonld = {"@context": "https://schema.org", "@type": "Article",
              "headline": title, "description": desc, "url": canonical,
              "datePublished": wk.get("week_start") or "",
              "publisher": {"@type": "Organization", "name": "BrandLens"},
              "isBasedOn": "https://www.genrank.com/api/v2"}
    html_out = _render_shell(lang, "findings", title, desc, canonical, "".join(h), _week_inner(wk, lang), ssr_data={}, jsonld=jsonld)
    return Response(html_out, mimetype="text/html; charset=utf-8")


def page_diff(lang="ko"):
    """전체 주간 변동·원인 출처 추적 페이지 (/diff?brand=&week=&prev=)."""
    ko = lang != "en"
    wk = latest_week(lang)
    demo = DEMO_BRANDS.get(lang, DEMO_BRANDS["ko"])
    brand = (request.args.get("brand") or "").strip() or demo
    week_arg = (request.args.get("week") or "").strip() or None
    prev_arg = (request.args.get("prev") or "").strip() or None
    d = compute_diagnosis({"brand": brand, "language": lang})
    alloc = d.get("allocation") or compute_allocation(d, DEFAULT_BUDGET, DEFAULT_GOAL, lang)
    from diff_tracer import compute_weekly_diff, render_diff_html
    df = compute_weekly_diff(d, lang, week=week_arg, prev=prev_arg, alloc=alloc)
    body = render_diff_html(df, lang, compact=False)
    b = d.get("brand") or {}
    bname = b.get("name") or brand
    title = (f"{bname} AI 추천 주간 변동·원인 추적 — {df.get('prev_week_label')} → {df.get('week_label')} | BrandLens (GenRank.com)" if ko
             else f"{bname} weekly AI recommendation diff & cause tracer | BrandLens")
    desc = (
        f"{df.get('prev_week_label')} → {df.get('week_label')} 주간 비교: 질문별 언급 서비스 이탈·진입, 원인 인용 도메인(신규 유입·이탈), "
        f"경쟁 브랜드 언급 diff, 지역 상권 주간 노출률 변동을 GenRank.com API v2 실측으로 추적해 주간 예산 배분과 연결합니다. "
        + (f"{df.get('headline')}." if df.get("headline") else "")
        if ko else "Weekly diff and cause tracer across questions, citation domains, rivals and regions."
    )
    canonical = f"{SITE_BASE}/diff" + ("" if lang == "ko" else "?lang=en")
    h = []
    h.append('<div class="container diff-page">')
    h.append(f'<nav class="breadcrumb"><a class="link" href="/">{"홈" if ko else "Home"}</a><span class="sep">/</span>'
             f'<a class="link" href="/findings">{"발견 리포트" if ko else "Findings"}</a><span class="sep">/</span>'
             f'<span class="here">{"주간 변동 추적" if ko else "Weekly diff"}</span></nav>')
    h.append(body or f'<div class="callout muted">{"이번 주 변동 데이터를 불러오지 못했습니다." if ko else "No weekly diff available."}</div>')
    h.append(f'<p class="ssr-source">{"출처: GenRank.com · GenRank.com API v2 · 측정 주 " if ko else "Source: GenRank.com · API v2 · week "}{_e(wk.get("label_full") or wk.get("label"))}</p>')
    h.append('</div>')
    jsonld = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc, "url": canonical,
              "isBasedOn": "https://www.genrank.com/api/v2"}
    html_out = _render_shell(lang, "diff", title, desc, canonical, "".join(h), _week_inner(wk, lang), ssr_data={}, jsonld=jsonld)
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
    add(SITE_BASE + "/findings", "daily", "0.8")
    add(SITE_BASE + "/diff", "daily", "0.8")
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
        if page == "findings":
            return _page_cache_headers(page_findings(lang))
        if page == "diff":
            return _page_cache_headers(page_diff(lang))
        return _page_cache_headers(page_home(lang))
    except ApiError as err:
        # 페이지 렌더 중 업스트림 오류 → 읽을 수 있는 오류 페이지 (상태코드 유지)
        return _error_page(err, lang)


def _error_page(err: ApiError, lang="ko"):
    ko = lang != "en"
    title = "BrandLens — 일시적인 오류" if ko else "BrandLens — temporary error"
    msg = err.message or ""
    hint = ("잠시 후 다시 시도해 주세요." if ko else "Please try again shortly.")
    if err.status == 429:
        hint = (f"요청 한도를 초과했습니다. {err.retry_after or 30}초 후 다시 시도해 주세요." if ko else f"Rate limit reached. Retry in {err.retry_after or 30}s.")
    main = (f'<div class="container diag-wrap"><div class="error-box"><div class="err-icon">!</div>'
            f'<h1>{"진단 데이터를 불러오지 못했습니다" if ko else "Could not load the diagnosis"}</h1>'
            f'<p>{_e(msg)} <span class="chip">{_e(err.code)}</span></p><p>{_e(hint)}</p>'
            f'<div class="error-actions"><a class="btn btn-primary" href="{_e(str(request.path))}">다시 시도</a>'
            f'<a class="btn btn-ghost" href="/">홈으로</a></div></div></div>')
    wk = latest_week(lang)
    html_out = _render_shell(lang, "error", title, msg, SITE_BASE + str(request.path), main, _week_inner(wk, lang), ssr_data={})
    return Response(html_out, status=err.status if 400 <= err.status < 600 else 500, mimetype="text/html; charset=utf-8")
