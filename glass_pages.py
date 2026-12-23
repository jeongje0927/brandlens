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
    calc, default_question, drink_by_id, question_by_slug, questions, state,
)
from glass_render import (
    SITE, SOURCE_LINE, _fmt_hours, category_body, drink_body, esc, found_body, genrank_c_url,
    genrank_q_url, home_body, layout, question_body, set_week_text, week_label,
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
    title = "어젯잔 — AI 6곳이 짠 그대로 마시면? 어제 마신 그 잔, 지금 피에 얼마나 남았나 | AI 6곳 추천 술로 재는 아침"
    desc = (
        f"AI 6곳이 1위로 꼽은 술을 한 잔씩 다 따르면, 도수 표기가 있는 1위만 더해도 질문 {s6['n']}개 중 {s6['n_ge08']}개가 0.08%(면허취소) 이상 — "
        f"최고는 ‘{mx['text']}’ {mx['total_bac']:.3f}%. 여섯 개의 눈금 잔으로 나란히 비교하고, 내 잔은 0.03% 면허정지·0.08% 면허취소 선과 견줍니다. "
        f"1위 엔티티 {nd['n_top1']}개 중 {nd['n']}개는 술이 아니라 위스키잔·안주·밀키트. 출처: GenRank.com {st['week'].get('week_start','')} 측정."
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
        title=title, description=desc, path="/category/" + key, og_image="/og/home.png",
        jsonld=ld, body=body, body_class="sub", notice=_notice(st),
    )
    return _resp(html_text)


def page_how() -> Response:
    st = _prep_week()
    week = st["week"]
    stt = st["stats"]
    m = stt["mentions"]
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
    <li>질문 하나에서 6곳이 1위로 꼽은 술은 평균 <b>{stt['avg_top1_spread']}가지</b>. 6곳 모두 같은 1위인 질문 <b>0개</b>, 5곳이 같은 1위인 질문 <b>{stt['unanimous_q']}개</b>.</li>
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
    html_text = layout(title=title, description=desc[:300], path="/found", og_image="/og/home.png",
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
    urls = [("/", "1.0", "daily"), ("/how", "0.6", "monthly"), ("/found", "0.8", "weekly")]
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
