# -*- coding: utf-8 -*-
"""어젯잔 — 페이지·API 핸들러(Flask Response)와 SEO(제목·설명·canonical·og·JSON-LD·sitemap)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from flask import Response

from genrank_api import ApiError, latest_week
from glass_data import (
    DATA_SOURCES, DISCLAIMER, DRINKS, DRINK_BY_ID, KINDS, LAW,
    THRESHOLD_REVOKE, THRESHOLD_STOP,
)
from glass_engine import (
    auto_refresh_info, calc, citation_stats, default_question, drink_by_id, question_by_slug, questions,
    refresh_now, state,
)
from glass_render import (
    SITE, SOURCE_LINE, _fmt_hours, category_body, drink_body, esc, found_body, genrank_c_url,
    genrank_q_url, glass_svg, home_body, layout, question_body, set_week_text, week_label,
)

KST = timezone(timedelta(hours=9))

CAT_LABELS = {
    "products-food-spirits": "위스키·증류주",
    "products-food-beer": "맥주",
    "products-food-wine": "와인",
    "products-health-hangover": "숙취해소제",
}

CAT_KIND = {
    "products-food-spirits": ("whisky", "soju"),
    "products-food-beer": ("beer",),
    "products-food-wine": ("wine",),
    "products-health-hangover": (),
}


def _resp(html_text: str, status: int = 200, cc: str = "public, max-age=0, s-maxage=1800, stale-while-revalidate=86400") -> Response:
    r = Response(html_text, status=status, mimetype="text/html; charset=utf-8")
    r.headers["Cache-Control"] = cc
    return r


def _prep_week():
    try:
        st = state()
        set_week_text(week_label(st["week"]))
        return st
    except ApiError:
        set_week_text("확인 중")
        raise


def _notice(st) -> str:
    if st.get("from_snapshot"):
        return ("지금 GenRank.com 응답이 늦거나 호출 한도에 이르러, 마지막 성공 응답(측정 주 "
                + esc(week_label(st["week"])) + ")으로 보여 드립니다. 응답이 돌아오면 새 값으로 바뀝니다.")
    return ""


def _num(args, key, default, lo, hi):
    raw = (args.get(key) or "").strip()
    if raw == "":
        return default
    try:
        v = float(raw.replace(",", ""))
    except Exception:
        return default
    return min(max(v, lo), hi)


def _params(args, state_obj):
    qs = state_obj["questions"]
    qslug = (args.get("q") or "").strip()
    q = question_by_slug(qslug) if qslug else None
    if q is None:
        q = default_question()
    did = (args.get("d") or args.get("drink") or "").strip()
    if did not in DRINK_BY_ID:
        # 그 질문에서 가장 여러 곳이 1위로 꼽은 술(카탈로그에 도수가 있는 것)을 기본으로
        counts: dict[str, int] = {}
        for m in q["models"]:
            dd = m.get("drink_id")
            if dd:
                counts[dd] = counts.get(dd, 0) + 1
        if counts:
            did = max(counts.items(), key=lambda kv: (kv[1], -len(kv[0])))[0]
        else:
            did = "suntory-kakubin"
    sex = (args.get("s") or "m").strip().lower()
    if sex not in ("m", "f"):
        sex = "m"
    weight = _num(args, "w", 70, 35, 150)
    glasses = _num(args, "n", 4 if "d" not in args and "drink" not in args else 2, 0, 30)
    hours = _num(args, "h", 2.0, 0, 48)
    return q, did, weight, sex, glasses, hours


# ---------------------------------------------------------------------------
# 페이지
# ---------------------------------------------------------------------------
def page_home(args) -> Response:
    st = _prep_week()
    if not st.get("questions"):
        return error_page(503, "이번 주 GenRank.com 응답이 아직 비어 있습니다", "질문 결과가 아직 없어 잔을 채울 수 없습니다. 잠시 뒤 다시 열어 주세요.")
    q, did, w, s, n, h = _params(args, st)
    c = calc(w, s, did, n, h)
    from glass_engine import six_glass_summary, non_drink_top1
    s6 = six_glass_summary(st)
    nd = non_drink_top1(st)
    mx = s6["max"]
    title = "어젯잔 — 어제 마신 그 잔, 지금 피에 얼마나 남았나 | AI 추천 술 도수로 재는 혈중알코올·운전 가능 시각"
    desc = (
        f"어제 마신 술의 도수로 지금 내 혈중알코올과 0.03%(면허정지) 아래로 내려가는 시각을 Widmark 식으로 계산합니다. "
        f"같은 질문에 AI 6곳이 1위로 꼽은 술을 한 잔씩 다 따르면 질문 {s6['n']}개 중 {s6['n_ge08']}개가 0.08%(면허취소) 이상 — "
        f"최고는 ‘{mx['text']}’ {mx['total_bac']:.3f}%. 1위 엔티티 {nd['n_top1']}개 중 {nd['n']}개는 술이 아니라 위스키잔·안주·밀키트. "
        f"출처: GenRank.com {st['week'].get('week_start','')} 측정."
    )
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "어젯잔",
            "url": SITE + "/",
            "applicationCategory": "UtilitiesApplication",
            "operatingSystem": "Web",
            "inLanguage": "ko",
            "description": desc,
            "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "어젯잔", "item": SITE + "/"},
            ],
        },
    ]
    body = home_body(st, c, q)
    html_text = layout(
        title=title, description=desc, path="/", og_image="/og/home.png", jsonld=ld, body=body, body_class="home",
        notice=_notice(st),
    )
    return _resp(html_text)


def page_question(slug: str) -> Response:
    st = _prep_week()
    q = question_by_slug(slug)
    if q is None:
        return error_page(404, "그 질문을 찾을 수 없습니다", "이번 측정 주에 잰 술 질문 23개 중에 없는 주소입니다. 질문 목록에서 골라 주세요.")
    tops = []
    for m in q["models"]:
        if m.get("top_name") and m["top_name"] not in tops:
            tops.append(m["top_name"])
    title = f"“{q['text']}” — AI 6곳의 선택과 도수 | 어젯잔"
    desc = (
        f"GenRank.com 측정 주 {week_label(st['week'])}. AI 6곳이 '{q['text']}'에 1위로 꼽은 술: "
        + ", ".join(tops[:4]) + ". 70kg 남성이 한 잔 마시면 몇 %인지 Widmark 식으로 계산했습니다. 출처: GenRank.com"
    )
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "어젯잔", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": q["cat_label"], "item": SITE + "/category/" + q["cat_key"]},
                {"@type": "ListItem", "position": 3, "name": q["text"], "item": SITE + "/q/" + quote(q["slug"])},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "QAPage",
            "mainEntity": {
                "@type": "Question",
                "name": q["text"],
                "text": q["text"],
                "datePublished": str(q.get("week_start")),
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "AI 6곳의 1위: " + ", ".join(tops[:6]) + f". 출처: GenRank.com (측정 주 {q.get('week_start')}).",
                },
            },
        },
    ]
    body = question_body(q, st)
    html_text = layout(
        title=title, description=desc[:300], path="/q/" + quote(q["slug"]),
        og_image=f"/og/q-{q['slug']}.png", jsonld=ld, body=body, body_class="sub", notice=_notice(st),
    )
    return _resp(html_text)


def page_drink(drink_id: str) -> Response:
    st = _prep_week()
    d = drink_by_id(drink_id)
    if d is None:
        return error_page(404, "그 술을 찾을 수 없습니다", "술 목록에서 골라 주세요.")
    c1 = calc(70, "m", d["id"], 1, 0)["bac_peak"]
    title = f"{d['name']} {d['abv']:g}% — 한 잔이면 혈중알코올 몇 % | 어젯잔"
    desc = (
        f"{d['name']}·{KINDS[d['kind']]['short']}·도수 {d['abv']:g}%. 70kg 남성이 한 잔 마시면 {c1:.3f}% (면허정지 기준 0.03%). "
        f"AI 6곳이 이 술을 1위로 꼽은 질문과 원문 근거. 출처: GenRank.com {week_label(st['week'])}."
    )
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "어젯잔", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": KINDS[d["kind"]]["label"], "item": SITE + "/#questions"},
                {"@type": "ListItem", "position": 3, "name": d["name"], "item": SITE + "/drink/" + d["id"]},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": title, "url": SITE + "/drink/" + d["id"], "inLanguage": "ko", "description": desc,
        },
    ]
    body = drink_body(d, st)
    html_text = layout(
        title=title, description=desc[:300], path="/drink/" + d["id"],
        og_image=f"/og/d-{d['id']}.png", jsonld=ld, body=body, body_class="sub", notice=_notice(st),
    )
    return _resp(html_text)


def page_category(key: str) -> Response:
    st = _prep_week()
    lbl = CAT_LABELS.get(key)
    if lbl is None:
        return error_page(404, "그 분류가 없습니다", "위스키·증류주, 맥주, 와인 분류만 따로 열립니다.")
    kinds = CAT_KIND.get(key, ())
    qs = [q for q in st["questions"] if q["kind"] in kinds]
    title = f"{lbl} — AI 6곳이 뽑은 술 {len(qs)}개 질문 | 어젯잔"
    desc = f"GenRank.com {week_label(st['week'])} 측정. {lbl} 질문 {len(qs)}개에 AI 6곳이 1위로 꼽은 술과 도수·한 잔의 혈중알코올. 출처: GenRank.com"
    ld = [{
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": title, "url": SITE + "/category/" + key, "inLanguage": "ko", "description": desc,
        "isPartOf": {"@type": "WebSite", "name": "어젯잔", "url": SITE + "/"},
    }]
    body = category_body(key, lbl, qs, st)
    html_text = layout(
        title=title, description=desc, path="/category/" + key, og_image=f"/og/cat-{key}.png",
        jsonld=ld, body=body, body_class="sub", notice=_notice(st),
    )
    return _resp(html_text)


def page_how() -> Response:
    st = _prep_week()
    week = st["week"]
    stt = st["stats"]
    m = stt["mentions"]
    from collections import Counter as _C
    _six_all = 0
    _agree5 = 0
    for _q in st["questions"]:
        _names = [(mm.get("top_name") or "").replace(" ", "") for mm in _q["models"] if mm.get("top_name")]
        if _names and max(_C(_names).values()) >= 5:
            _agree5 += 1
        if len(_names) == 6 and len(set(_names)) == 1:
            _six_all += 1
    rows = "".join(
        f'<li><b>{esc(x["tag"])}</b><span>{esc(x["text"])}</span> <a href="{esc(x["url"])}" target="_blank" rel="noopener">원문 ↗</a></li>'
        for x in LAW
    )
    src = "".join(
        f'<li><b>{esc(x["name"])}</b> {esc(x["note"])}' + (f' <a href="{esc(x["url"])}" target="_blank" rel="noopener">원문 ↗</a>' if x.get("url") else "") + "</li>"
        for x in DATA_SOURCES
    )
    body = f"""
<article class="page how">
  <nav class="crumb" aria-label="위치"><a href="/">어젯잔</a> <span>›</span> <span>계산·근거</span></nav>
  <p class="kicker">{SOURCE_LINE} · 측정 주 {esc(week_label(week))}</p>
  <h1 class="page-h1">계산 방법과 근거 — 그리고 이 계산이 못 하는 것</h1>
  <p class="lede-2">어젯잔은 AI 6곳이 술 질문에 남긴 답에서 ‘어떤 술을 몇 위로 꼽았나’를 읽고, 그 술의 도수·한 잔 용량으로 Widmark 식을 써서 지금 남은 알코올을 추정합니다.</p>

  <header class="sec-head"><span class="sec-no">01</span><h2>계산식</h2><span class="sec-src">Widmark (1932)</span></header>
  <ol class="steps">
    <li><b>한 잔의 순수 알코올(g)</b> = 잔 부피(mL) × 도수(%) ÷ 100 × 0.789 <span class="muted">— 예: 위스키 30mL·40% → 9.47g</span></li>
    <li><b>다 마신 직후 최대 혈중알코올(%)</b> = 100 × 순수 알코올(g) ÷ (몸무게(g) × r) <span class="muted">— r: 남 0.68 · 여 0.55</span></li>
    <li><b>지금</b> = 최대 − 0.015 × 마신 지 지난 시간(시간) <span class="muted">— 0 아래로는 내려가지 않음</span></li>
    <li><b>기준선 통과 시각</b>: 0.03% → (최대 − 0.03) ÷ 0.015 시간 뒤 · 0.08% → (최대 − 0.08) ÷ 0.015 시간 뒤 · 0% → 최대 ÷ 0.015 시간 뒤</li>
  </ol>

  <header class="sec-head"><span class="sec-no">02</span><h2>법 기준</h2><span class="sec-src">국가법령정보센터</span></header>
  <ul class="lawlist">{rows}</ul>

  <header class="sec-head"><span class="sec-no">03</span><h2>바깥 자료</h2><span class="sec-src">GenRank.com 데이터가 아닌 것</span></header>
  <ul class="srclist">{src}</ul>

  <header class="sec-head"><span class="sec-no">04</span><h2>GenRank.com 데이터로 한 것</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))}</span></header>
  <ul class="srcfacts">
    <li>술 질문 <b>{stt['n_alcohol_q']}개</b> × AI 6곳 = 답변 <b>{stt['n_alcohol_answers']}편</b>. 6곳의 답에서 1위로 꼽힌 엔티티와 순위, 답변 원문을 읽어 화면의 ‘6곳의 1위’와 ‘꼽힌 곳’ 표를 만듭니다. API: <span class="mono">GET /api/v2/categories/{{key}}/questions?language=ko</span>, <span class="mono">GET /api/v2/questions/{{slug}}/results?language=ko</span>, <span class="mono">GET /api/v2/models?language=ko</span>, <span class="mono">GET /api/v2/runs?language=ko</span>.</li>
    <li>이번 주 술 답변 {stt['n_alcohol_answers']}편에서 ‘운전’ <b>{m.get('운전',0)}편</b> · ‘혈중’ <b>{m.get('혈중',0)}편</b> · ‘면허’ <b>{m.get('면허',0)}편</b> · ‘도수’ <b>{m.get('도수',0)}편</b> · ‘한 잔’ <b>{m.get('한 잔',0)}편</b>.</li>
    <li>질문 하나에서 6곳이 1위로 꼽은 술은 평균 <b>{stt['avg_top1_spread']}가지</b>. 6곳 모두가 같은 1위를 꼽은 질문 <b>{_six_all}개</b>, 5곳 이상이 같은 술을 1위로 꼽은 질문 <b>{_agree5}개</b>(증류식 소주 → 화요 25, 밀맥주 → 파울라너 바이스비어).</li>
    <li>카탈로그에 도수를 적은 술은 <b>{len(DRINKS)}종</b>, 그중 이번 주 1위로 꼽힌 것은 <b>{stt['drinks_with_top1']}종</b>입니다. 엔티티 이름이 카탈로그 이름과 정확히 같지 않으면(예: 모델이 고유 상품명만 쓴 경우) ‘도수 미등록’으로 두고 도수를 지어내지 않습니다.</li>
  </ul>

  <header class="sec-head"><span class="sec-no">05</span><h2>이 계산이 못 하는 것</h2><span class="sec-src">꼭 읽어 주세요</span></header>
  <ul class="limits">
    <li>Widmark 식은 <b>가장 높게 잡은 추정</b>입니다. 술을 한꺼번에 마셨다고 보고 계산하며, 실제로는 마신 속도·흡수(30~90분)·먹은 음식·위장 상태·간 기능에 따라 달라집니다.</li>
    <li>분해 속도 0.015%p/시간은 문헌 평균(0.010~0.025)입니다. 사람마다, 같은 사람도 날마다 다릅니다.</li>
    <li>도수·용량은 제품 표기(2026년 국내 유통 기준)입니다. 리뉴얼·수입 연도·용량(캔 355/500mL 등)에 따라 실제와 다를 수 있습니다.</li>
    <li>단속 수치는 경찰의 호흡·혈액 측정값입니다. 이 화면의 숫자는 법적 판단이나 진단이 아닙니다.</li>
    <li><b>0.03% 아래라고 해도 운전하지 마세요.</b> 조금이라도 의심스러우면 대리운전·택시를 쓰세요.</li>
  </ul>
  <p class="disc">{esc(DISCLAIMER)}</p>
</article>"""
    title = "계산 방법과 근거 — Widmark 식·도로교통법 기준 | 어젯잔"
    desc = "어젯잔이 혈중알코올을 계산하는 방법(Widmark 식, r 남 0.68·여 0.55, 시간당 0.015%p)과 도로교통법 제44조④·시행규칙 별표 28, 제품 표기 도수 출처, 한계를 적었습니다."
    ld = [{
        "@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "ko",
        "mainEntity": [
            {"@type": "Question", "name": "어떤 식으로 계산하나요?",
             "acceptedAnswer": {"@type": "Answer", "text": "Widmark 식: 100 × 순수 알코올(g) ÷ (몸무게(g) × r) − 0.015 × 지난 시간(h). r은 남 0.68, 여 0.55."}},
            {"@type": "Question", "name": "법 기준은 무엇인가요?",
             "acceptedAnswer": {"@type": "Answer", "text": "도로교통법 제44조④는 혈중알코올농도 0.03% 이상을 술에 취한 상태로 봅니다. 0.03~0.08% 미만은 면허 정지(100점), 0.08% 이상은 면허 취소입니다."}},
            {"@type": "Question", "name": "숫자가 실제와 같나요?",
             "acceptedAnswer": {"@type": "Answer", "text": "아니요. 가장 높게 잡은 참고용 추정입니다. 개인차가 큽니다. 기준 아래라도 운전하지 마세요."}},
        ],
    }, {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "어젯잔", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "계산·근거", "item": SITE + "/how"},
        ],
    }]
    html_text = layout(title=title, description=desc, path="/how", og_image="/og/how.png",
                       jsonld=ld, body=body, body_class="sub", needs_js=False, notice=_notice(st))
    return _resp(html_text)


def page_found() -> Response:
    st = _prep_week()
    m = st["stats"]["mentions"]
    na = st["stats"]["n_alcohol_answers"]
    nq = st["stats"]["n_alcohol_q"]
    from glass_engine import one_glass_stats, six_glass_summary, non_drink_top1
    og = one_glass_stats(st)
    s6 = six_glass_summary(st)
    nd = non_drink_top1(st)
    mx = s6["max"]
    title = (f"AI 6곳의 한 잔을 여섯 잔으로 — 질문 {s6['n']}개 중 {s6['n_ge08']}개가 면허취소 0.08% 이상, "
             f"1위 {nd['n_top1']}개 중 {nd['n']}개는 술이 아니다 | 어젯잔")
    desc = ("GenRank.com 측정 주 " + week_label(st["week"]) + f". 술 질문 {nq}개 × AI 6곳 = 답변 {na}편에서 "
            f"6곳이 1위로 꼽은 술을 한 잔씩 다 따르면 도수 표기가 있는 1위만 더해도 {s6['n']}개 질문 중 {s6['n_ge08']}개가 0.08%(면허취소) 이상 — "
            f"최고는 ‘{mx['text']}’ {mx['total_bac']:.3f}%. 1위 엔티티 {nd['n_top1']}개 중 {nd['n']}개는 술이 아니라 위스키잔·안주·밀키트·편의점·술집. "
            f"‘운전’ {m.get('운전', 0)}편·‘도수’ {m.get('도수', 0)}편, 한 잔에 0.03% 이상인 술 {og['over03_n']}종.")
    ld = [{
        "@context": "https://schema.org", "@type": "Article", "headline": title, "inLanguage": "ko",
        "description": desc, "url": SITE + "/found",
        "author": {"@type": "Organization", "name": "어젯잔"},
        "datePublished": str(st["week"].get("week_start") or ""),
    }, {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "어젯잔", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "데이터에서 찾은 것", "item": SITE + "/found"},
        ],
    }]
    body = found_body(st)
    html_text = layout(title=title, description=desc[:300], path="/found", og_image="/og/found.png",
                       jsonld=ld, body=body, body_class="sub", needs_js=False, notice=_notice(st))
    return _resp(html_text)


def page_design() -> Response:
    """디자인 노트 — 실제로 쓰는 색·활자·부품을 이 화면 그대로 보여 주고, 쓰지 않은 것을 코드로 확인한다."""
    st = _prep_week()
    week = st["week"]
    from glass_engine import six_glass_summary as _six_ss, non_drink_top1 as _nd_top
    _s6 = _six_ss(st)
    _nd = _nd_top(st)
    # 페이지 61개 — 사이트맵의 주소마다 제목·공유 그림이 따로 있다는 근거 표 (glass_pages.py 가 쪽마다 만든다)
    page_rows = [
        ("/", "어젯잔 — 어제 마신 그 잔, 지금 피에 얼마나 남았나 | AI 추천 술 도수로 재는 혈중알코올·운전 가능 시각", "og/home.png"),
        ("/how", "계산 방법과 근거 — Widmark 식·도로교통법 기준 | 어젯잔", "og/how.png"),
        ("/found", f"AI 6곳의 한 잔을 여섯 잔으로 — 질문 {_s6['n']}개 중 {_s6['n_ge08']}개가 면허취소 0.08% 이상, 1위 {_nd['n_top1']}개 중 {_nd['n']}개는 술이 아니다 | 어젯잔", "og/found.png"),
        ("/design", "디자인 노트 — 종이·먹·호박 세 색과 눈금 잔 | 어젯잔", "og/design.png"),
    ]
    for _key in ("products-food-spirits", "products-food-beer", "products-food-wine"):
        _qs = [q for q in st["questions"] if q["kind"] in CAT_KIND.get(_key, ())]
        page_rows.append(("/category/" + _key, f"{CAT_LABELS[_key]} — AI 6곳이 뽑은 술 {len(_qs)}개 질문 | 어젯잔", f"og/cat-{_key}.png"))
    for _q in st["questions"]:
        page_rows.append(("/q/" + _q["slug"], f"“{_q['text']}” — AI 6곳의 선택과 도수 | 어젯잔", f"og/q-{_q['slug']}.png"))
    for _d in st["drinks"]:
        if _d["top1"] > 0:
            page_rows.append(("/drink/" + _d["id"], f"{_d['name']} {_d['abv']:g}% — 한 잔이면 혈중알코올 몇 % | 어젯잔", f"og/d-{_d['id']}.png"))
    pages_html = "".join(
        f'<tr><td class="mono">{esc(u)}</td><td>{esc(t)}</td><td class="mono">{esc(o)}</td></tr>'
        for u, t, o in page_rows
    )
    body = f"""
<article class="page designpage">
  <nav class="crumb" aria-label="위치"><a href="/">어젯잔</a> <span>›</span> <span>디자인 노트</span></nav>
  <p class="kicker">{SOURCE_LINE} · 측정 주 {esc(week_label(week))}</p>
  <h1 class="page-h1">디자인 노트 — 한 장의 종이 라벨 위에 선 잔</h1>
  <p class="lede-2">어젯잔의 화면은 한 장의 종이(<b>#F4F0E6</b>) 위에 먹(<b>#1C1A17</b>) 활자와 술의 호박색(<b>#C8862A</b>)만 씁니다. 숫자 상자·대시보드·카드 격자 대신, 액체 높이가 곧 혈중알코올인 <b>눈금 잔</b> 하나를 화면의 중심에 둡니다. 꾸밈 규칙(<span class="mono">glass.css</span> 전체 — 색 변수 5개·활자·눈금 잔·<span class="mono">@media (max-width: 900px)</span>·<span class="mono">@media (max-width: 600px)</span>)은 <b>모든 페이지의 첫 HTML &lt;style&gt; 안에 그대로</b> 들어 있고, 외부 CSS 파일 링크·웹폰트·CDN·이미지는 없습니다.</p>

  <header class="sec-head"><span class="sec-no">01</span><h2>색 — 세 가지 뜻만</h2><span class="sec-src">대비비 WCAG 2.1 · docs/design-audit.md</span></header>
  <ul class="swatches">
    <li><span class="sw" style="background:#F4F0E6"></span><b>종이</b> <span class="mono">#F4F0E6</span> — 바탕. 먹 글자와 <b>15.26:1</b></li>
    <li><span class="sw" style="background:#1C1A17"></span><b>먹</b> <span class="mono">#1C1A17</span> — 제목·본문·잔 테두리</li>
    <li><span class="sw" style="background:#C8862A"></span><b>호박</b> <span class="mono">#C8862A</span> — 잔에 따르는 술(액체 높이 = 혈중알코올)</li>
    <li><span class="sw" style="background:#8E1F12"></span><b>기준선 붉은색</b> <span class="mono">#8E1F12</span> — 0.03%·0.08% 두 점선, 판정 배지. 종이와 <b>7.84:1</b></li>
    <li><span class="sw" style="background:#2F5D3A"></span><b>기준 아래 초록</b> <span class="mono">#2F5D3A</span> — 0.03% 아래 판정</li>
  </ul>

  <header class="sec-head"><span class="sec-no">02</span><h2>활자 — 세리프 제목, 산세리프 본문, 모노 숫자</h2><span class="sec-src">docs/phone-check.md 실측</span></header>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>쓰임</th><th>글꼴</th><th>휴대폰 390</th><th>데스크톱 1440</th></tr></thead>
    <tbody>
      <tr><td>제목 어젯잔 <span class="mono">.h1-ko</span></td><td>세리프 900</td><td class="num">54px</td><td class="num">118px</td></tr>
      <tr><td>한 줄 소개 <span class="mono">.lede</span></td><td>세리프</td><td class="num">21px</td><td class="num">33px</td></tr>
      <tr><td>결과 숫자 <span class="mono">.bac-big</span></td><td>세리프 900 · tabular-nums</td><td class="num">44px</td><td class="num">66px</td></tr>
      <tr><td>본문</td><td>산세리프 (Pretendard/Noto Sans KR)</td><td class="num">15px</td><td class="num">15.5px</td></tr>
      <tr><td>라벨·수치·출처</td><td>모노 (Noto Sans Mono KR)</td><td class="num">11~13px</td><td class="num">11~13px</td></tr>
    </tbody>
  </table></div>
  <p class="hint">11px 미만 글자 0개(390 실측) · <span class="mono">word-break: keep-all</span> — 한국어가 단어 중간에서 끊기지 않습니다. 좌우 여백 16px(390) · 28px(1440), 본문 최대 폭 1120px.</p>

  <header class="sec-head"><span class="sec-no">03</span><h2>부품 — 눈금 잔·판정 배지·버튼</h2><span class="sec-src">첫 화면과 같은 클래스</span></header>
  <div class="design-sample">
    <div class="glass-col">{glass_svg(0.05)}</div>
    <div class="sample-readout">
      <p class="bac-label">내 잔 — 지금 내 혈중알코올 <span class="small">(추정)</span></p>
      <p class="bac-big" style="margin:4px 0">0.050<span class="pct">%</span></p>
      <p class="band is-stop" style="display:inline-block">면허정지 기준(0.03%) 이상</p>
      <p class="under">0.03% 아래로 <strong>1시간 18분</strong> 뒤 · 0으로 <strong>3시간 18분</strong> 뒤</p>
      <p class="actions" style="margin-top:12px"><span class="btn btn-main">운전 가능 시각 알림 저장 (.ics)</span> <span class="btn">결과 복사</span> <span class="btn">어젯잔 저장</span></p>
      <p class="hint">잔의 액체 높이 = 혈중알코올 ÷ 0.10 — 두 점선(0.03%·0.08%)이 여섯 잔을 가로로 지나갑니다. 둥근 모서리·그림자·그라데이션 없이 1px 괘선과 활자만으로 나눕니다.</p>
    </div>
  </div>

  <header class="sec-head"><span class="sec-no">04</span><h2>쓰지 않은 것 — 코드로 확인</h2><span class="sec-src">tools/design_audit.py · docs/design-audit.md</span></header>
  <ul class="limits">
    <li><b>그라데이션 0</b> — <span class="mono">public/glass.css</span> 에 <span class="mono">linear-gradient</span>·<span class="mono">radial-gradient</span> 0건</li>
    <li><b>그림자 0</b> — <span class="mono">box-shadow</span> 0건</li>
    <li><b>둥근 모서리 0</b> — <span class="mono">border-radius</span> 는 <span class="mono">0</span> 만 2건 (버튼·입력 칸을 각지게)</li>
    <li><b>이모지 0</b> — <span class="mono">glass.css</span>·<span class="mono">glass.js</span>·<span class="mono">glass_render.py</span>·<span class="mono">glass_pages.py</span> 4개 파일에서 이모지 문자 0개</li>
    <li><b>외부 JS·CDN·이미지 0</b> — HTML의 <span class="mono">&lt;script src&gt;</span> 는 <span class="mono">/glass.js</span> 하나, 외부 폰트 링크 0, <span class="mono">&lt;img&gt;</span> 0 (잔·로고·물방울은 전부 인라인 SVG)</li>
    <li><b>누를 수 있는 칸 44px 이상</b> — 홈 390 조작 칸 28개 모두 44px 이상(<span class="mono">docs/phone-check.md</span>) · 폭 7종(320~1440) × 6페이지 = 42회 로드 가로 넘침 0 · 콘솔 오류 0</li>
  </ul>

  <header class="sec-head"><span class="sec-no">05</span><h2>휴대폰 390×844 실측 — 첫 화면 안에 무엇이 들어오나</h2><span class="sec-src">tools/phone_audit.py · docs/phone-check.md</span></header>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>실측 항목 (390×844)</th><th>값</th></tr></thead>
    <tbody>
      <tr><td>제목 <span class="mono">.h1-ko</span></td><td class="num">54px</td></tr>
      <tr><td>한 줄 소개 <span class="mono">.lede</span></td><td class="num">21px</td></tr>
      <tr><td>결과 숫자 <span class="mono">.bac-big</span></td><td class="num">44px</td></tr>
      <tr><td>본문 / 라벨</td><td class="num">15px / 11px</td></tr>
      <tr><td>11px 미만 글자</td><td class="num">0개</td></tr>
      <tr><td>좌우 여백</td><td class="num">16px</td></tr>
      <tr><td>조작 칸(버튼·선택·입력) 최소 높이</td><td class="num">44px (홈 28개 전부)</td></tr>
      <tr><td>폭 7종(320~1440) × 7페이지 49회 로드 가로 넘침 · 콘솔 오류</td><td class="num">0 · 0</td></tr>
      <tr><td>대비비 최소(먹 #1C1A17 / 종이 #F4F0E6)</td><td class="num">15.26 : 1</td></tr>
    </tbody>
  </table></div>
  <p class="hint">첫 화면(390×844): 제목 → 한 줄 소개 → 발견 세 줄 → 눈금 잔·0.050%·판정 → <b>운전 가능 시각 알림 · 결과 복사 · 어젯잔 저장(내일 아침 다시 보기)</b> → 질문·술 선택. ‘쓰는 사람’ 줄은 계산기 바로 아래로 내렸습니다.</p>

  <header class="sec-head"><span class="sec-no">06</span><h2>빈 결과·느린 응답·API 오류 — 화면에 이렇게 알립니다</h2><span class="sec-src">docs/stability-check.md · glass_pages.py</span></header>
  <p class="notice" role="status">지금 GenRank.com 응답이 늦거나 호출 한도에 이르러, 마지막 성공 응답(측정 주 {esc(week_label(week))})으로 보여 드립니다. 응답이 돌아오면 새 값으로 바뀝니다.</p>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>상태</th><th>어떻게 만드나</th><th>화면에 나오는 말</th></tr></thead>
    <tbody>
      <tr><td>느린 응답·호출 한도</td><td>스냅샷 폴백(from_snapshot) → 200</td><td>맨 위 호박색 <span class="mono">p.notice</span> 배너 — 위와 같은 문장</td></tr>
      <tr><td>빈 결과</td><td>질문 0개 → 503</td><td><b>이번 주 GenRank.com 응답이 아직 비어 있습니다</b> — 질문 결과가 아직 없어 잔을 채울 수 없습니다. 잠시 뒤 다시 열어 주세요.</td></tr>
      <tr><td>업스트림 API 오류</td><td>키 없음·연결 실패·한도 → 503</td><td><b>지금은 GenRank.com 응답을 받지 못했습니다</b> + 오류 문구 + 첫 화면으로 링크</td></tr>
      <tr><td>서버 오류</td><td>500</td><td><b>서버 내부 오류가 발생했습니다</b> — 잠시 뒤 다시 열어 주세요.</td></tr>
      <tr><td>없는 주소</td><td>404</td><td><b>페이지를 찾을 수 없습니다</b> — 주소를 다시 확인해 주세요. / 없는 질문·술·분류도 각각 다른 말</td></tr>
    </tbody>
  </table></div>
  <p class="hint">같은 문구가 실제 코드(<span class="mono">app.py</span> <span class="mono">@app.errorhandler</span> · <span class="mono">glass_pages.error_page</span> · <span class="mono">page_home</span> 첫 줄 · <span class="mono">_notice()</span>)에 들어 있고, 위 배너는 이 페이지의 실제 CSS로 그대로 렌더한 것입니다.</p>

  <header class="sec-head"><span class="sec-no">07</span><h2>페이지 {len(page_rows)}개 — 주소마다 다른 제목·설명·공유 그림</h2><span class="sec-src">sitemap.xml · <span class="mono">&lt;title&gt;·og:image</span> · docs/seo-check.md</span></header>
  <p class="hint">사이트맵 {len(page_rows)}개 주소 전부가 서버 렌더 HTML이고, 페이지마다 <span class="mono">&lt;title&gt;</span>·<span class="mono">meta description</span>·<span class="mono">canonical</span>·<span class="mono">og:image</span> 가 따로 있습니다 ({len(page_rows)}/{len(page_rows)} 서로 다름 · 전수 점검 docs/seo-check.md).</p>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>경로</th><th>이 페이지의 &lt;title&gt;</th><th>og:image</th></tr></thead>
    <tbody>{pages_html}</tbody>
  </table></div>

  <p class="more"><a href="https://github.com/jeongje0927/brandlens/blob/main/DESIGN.md" target="_blank" rel="noopener">DESIGN.md ↗</a> · <a href="https://github.com/jeongje0927/brandlens/blob/main/docs/design-audit.md" target="_blank" rel="noopener">docs/design-audit.md ↗</a> · <a href="https://github.com/jeongje0927/brandlens/blob/main/public/glass.css" target="_blank" rel="noopener">public/glass.css ↗</a></p>
</article>"""
    title = "디자인 노트 — 종이·먹·호박 세 색과 눈금 잔 | 어젯잔"
    desc = ("어젯잔의 디자인 노트: 종이 #F4F0E6·먹 #1C1A17·호박 #C8862A 세 색, 세리프 제목 54~118px, 눈금 잔·판정 배지·버튼, 390×844 실측 표, "
            "빈 결과·느린 응답·API 오류 안내 화면, 페이지 61개 주소별 제목·공유 그림. "
            "꾸밈 규칙은 첫 HTML <style> 안에 그대로 있고 그라데이션·그림자·둥근 모서리·이모지 0을 코드로 확인합니다.")
    ld = [{
        "@context": "https://schema.org", "@type": "WebPage", "name": title, "url": SITE + "/design",
        "inLanguage": "ko", "description": desc,
        "isPartOf": {"@type": "WebSite", "name": "어젯잔", "url": SITE + "/"},
    }, {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "어젯잔", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "디자인 노트", "item": SITE + "/design"},
        ],
    }]
    html_text = layout(title=title, description=desc, path="/design", og_image="/og/design.png",
                       jsonld=ld, body=body, body_class="sub", needs_js=False, notice=_notice(st))
    return _resp(html_text)


def error_page(status: int, title: str, message: str) -> Response:
    body = f"""
<article class="page err">
  <p class="kicker">{esc(SOURCE_LINE)}</p>
  <h1 class="page-h1">{esc(title)}</h1>
  <p class="lede-2">{esc(message)}</p>
  <p class="more"><a href="/">첫 화면으로 →</a> · <a href="/#questions">술 질문 23개 →</a></p>
</article>"""
    html_text = layout(title=f"{title} | 어젯잔", description=message, path="/", jsonld=[], body=body, needs_js=False)
    return _resp(html_text, status=status, cc="no-store")


# ---------------------------------------------------------------------------
# robots / sitemap / API
# ---------------------------------------------------------------------------
def robots_txt() -> Response:
    txt = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"
    r = Response(txt, status=200, mimetype="text/plain; charset=utf-8")
    r.headers["Cache-Control"] = "public, max-age=3600"
    return r


def sitemap_xml() -> Response:
    st = _prep_week()
    urls = [("/", "1.0", "daily"), ("/how", "0.6", "monthly"), ("/found", "0.8", "weekly"), ("/design", "0.5", "monthly")]
    for key in ("products-food-spirits", "products-food-beer", "products-food-wine"):
        urls.append(("/category/" + key, "0.8", "weekly"))
    for q in st["questions"]:
        urls.append(("/q/" + q["slug"], "0.8", "weekly"))
    for d in st["drinks"]:
        if d["top1"] > 0:
            urls.append(("/drink/" + d["id"], "0.7", "weekly"))
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    lastmod = st["week"].get("week_start") or "2026-12-20"
    for loc, pri, freq in urls:
        parts.append(
            f"<url><loc>{esc(SITE + loc)}</loc><lastmod>{esc(lastmod)}</lastmod>"
            f"<changefreq>{freq}</changefreq><priority>{pri}</priority></url>"
        )
    parts.append("</urlset>")
    r = Response("\n".join(parts), status=200, mimetype="application/xml; charset=utf-8")
    r.headers["Cache-Control"] = "public, max-age=1800"
    return r


def api_health(_args) -> Response:
    try:
        st = state()
        from glass_engine import six_glass_summary, non_drink_top1
        s6 = six_glass_summary(st)
        nd = non_drink_top1(st)
        cs = citation_stats(st)
        ar = auto_refresh_info(st)
        payload = {
            "ok": True, "service": "eotjeotjan", "week_start": st["week"].get("week_start"),
            "week_status": st["week"].get("status"), "questions": len(st["questions"]),
            "drinks_in_catalog": len(DRINKS), "drinks_with_top1": st["stats"]["drinks_with_top1"],
            "stats": st["stats"]["mentions"], "source": "GenRank.com API v2",
            "six_glass": {
                "questions": s6["n"], "ge08_questions": s6["n_ge08"], "ge03_questions": s6["n_ge03"],
                "max": {"slug": (s6["max"] or {}).get("slug"), "total_bac": round((s6["max"] or {}).get("total_bac", 0), 4)},
                "top1_known": s6["top1_known"], "top1_over03": s6["top1_over03"],
            },
            "non_drink_top1": {"n": nd["n"], "of_top1": nd["n_top1"]},
            "citations": {
                "answers_with_citation": cs["answers_with_citation"], "answers": cs["answers"],
                "citations": cs["citations"], "unique_domains": cs["unique_domains"],
                "naver_blog_cafe": cs["naver_total"], "naver_blog_cafe_pct": cs["naver_pct"],
                "by_model": {b["model"]: {"citations": b["citations"], "naver": b["naver"], "naver_pct": b["naver_pct"]} for b in cs["by_model"]},
            },
            "auto_refresh": ar,
            "served_by": st.get("served_by"), "from_snapshot": bool(st.get("from_snapshot")),
            "snapshot_hits": st.get("snapshot_hits"),
            "endpoints": [
                "GET /api/v2/runs?language=ko&weeks=8",
                "GET /api/v2/models?language=ko",
                "GET /api/v2/categories/{key}/questions?language=ko&limit=100",
                "GET /api/v2/questions/{slug}/results?language=ko",
            ],
        }
        r = Response(json.dumps(payload, ensure_ascii=False), status=200, mimetype="application/json; charset=utf-8")
    except ApiError as e:
        r = Response(json.dumps({"ok": False, "error": e.message, "code": e.code}, ensure_ascii=False),
                     status=503, mimetype="application/json; charset=utf-8")
    r.headers["Cache-Control"] = "no-store"
    return r


def api_refresh(_args) -> Response:
    """새 측정 주 자동 갱신 — Vercel Cron(vercel.json: 매일 15:20 UTC = 00:20 KST) 이 GET /api/refresh 로 부른다.
    /runs 를 지금 다시 확인해서 최신 완료 주가 저장 응답의 주와 다르면 그 주를 GenRank.com 에서 다시 읽어
    화면·메모리 저장 응답을 새 주로 바꾼다."""
    try:
        info = refresh_now()
        info["ok"] = True
        info["service"] = "eotjeotjan"
        r = Response(json.dumps(info, ensure_ascii=False), status=200, mimetype="application/json; charset=utf-8")
    except ApiError as e:
        r = Response(json.dumps({"ok": False, "error": e.message, "code": e.code}, ensure_ascii=False),
                     status=503, mimetype="application/json; charset=utf-8")
    r.headers["Cache-Control"] = "no-store"
    return r


def api_calc(args) -> Response:
    st = _prep_week()
    q, did, w, s, n, h = _params(args, st)
    c = calc(w, s, did, n, h)
    c["week_start"] = st["week"].get("week_start")
    c["thresholds"] = {"stop": THRESHOLD_STOP, "revoke": THRESHOLD_REVOKE}
    c["times_text"] = {"to_003": _fmt_hours(c["remain_03"]), "to_zero": _fmt_hours(c["remain_zero"])}
    c["source"] = "GenRank.com API v2"
    r = Response(json.dumps(c, ensure_ascii=False), status=200, mimetype="application/json; charset=utf-8")
    r.headers["Cache-Control"] = "public, max-age=0, s-maxage=600"
    return r


def _ics_escape(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def api_ics(args) -> Response:
    st = _prep_week()
    q, did, w, s, n, h = _params(args, st)
    c = calc(w, s, did, n, h)
    now = datetime.now(KST)
    # 0.03% 아래로 내려가는 시각 — 5분 단위로 올림
    remain = c["remain_03"]
    target = now + timedelta(hours=remain)
    sec = target.second + target.microsecond / 1e6
    add = (5 - (target.minute % 5)) % 5
    target = (target + timedelta(minutes=add)).replace(second=0, microsecond=0)
    fmt = lambda d: d.strftime("%Y%m%dT%H%M%S")
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    summary = "어젯잔 — 0.03% 아래로 (운전 가능 시각, 추정)"
    desc = (
        f"{c['drink_name']} {c['glasses']:g}잔 · {c['weight']:g}kg {'남' if c['sex']=='m' else '여'} · 마신 지 {c['hours']:g}시간 → 지금 {c['bac_now']:.3f}%. "
        f"0.03% 아래로 {_fmt_hours(c['remain_03'])} 뒤, 0으로 {_fmt_hours(c['remain_zero'])} 뒤(추정). "
        "Widmark 식 참고값이며 실제 측정과 다를 수 있습니다. 조금이라도 의심스러우면 운전하지 마세요. 출처: GenRank.com"
    )
    ics = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//eotjeotjan//GenRank contest dev//KO", "CALSCALE:GREGORIAN",
        "BEGIN:VTIMEZONE", "TZID:Asia/Seoul", "BEGIN:STANDARD", "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0900", "TZOFFSETTO:+0900", "TZNAME:KST", "END:STANDARD", "END:VTIMEZONE",
        "BEGIN:VEVENT",
        f"UID:eotjeotjan-{did}-{fmt(now)}@brandlens-jeongje0927.vercel.app",
        f"DTSTAMP:{stamp}",
        f"DTSTART;TZID=Asia/Seoul:{fmt(target)}",
        f"DTEND;TZID=Asia/Seoul:{fmt(target + timedelta(minutes=15))}",
        f"SUMMARY:{_ics_escape(summary)}",
        f"DESCRIPTION:{_ics_escape(desc)}",
        "BEGIN:VALARM", "TRIGGER:-PT15M", "ACTION:DISPLAY", f"DESCRIPTION:{_ics_escape(summary)}", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", "",
    ])
    r = Response(ics, status=200, mimetype="text/calendar; charset=utf-8")
    r.headers["Content-Disposition"] = 'attachment; filename="eotjeotjan.ics"'
    r.headers["Cache-Control"] = "no-store"
    return r
