"""왜 우리만 빠졌지? — AI 답변 역추적기 : 페이지 셸 · SEO · API 핸들러

- GET /                    SSR 사건 카드(기본: 스타벅스 × '가장 좋은 커피 브랜드는?') · ?brand=&q=
- GET /how                 방법론·근거·한계
- GET /api/trace           JSON · format=md · render=1(HTML 조각)
- GET /api/trace.ics       매주 월요일 09:00 재역추적 알림(.ics)
- GET /api/health          키 설정 여부 boolean
- GET /robots.txt · /sitemap.xml
"""
from __future__ import annotations

import json
from urllib.parse import quote

from flask import Response, jsonify

from genrank_api import _api_key, ApiError, latest_week
from trace_engine import (
    DEFAULT_BRAND, DEFAULT_QUESTION, SITE, SOURCE_LINE, compute_case, esc, featured_cases,
    genrank_c_url, genrank_q_url, josa_eq, list_questions, question_top_brands, share_url,
)
from trace_brief import build_briefs, build_watch_ics, next_monday_9kst, render_markdown
from trace_render import render_case_inner, render_how_inner

APP_NAV = (
    '<nav class="topnav" aria-label="주요 메뉴">'
    '<a href="/">역추적기</a>'
    '<a href="/how">방법론</a>'
    '<a href="#briefs">투고 초안</a>'
    '</nav>'
)

LOGO_SVG = (
    '<span class="brand-mark" aria-hidden="true">'
    '<svg viewBox="0 0 40 40" width="34" height="34">'
    '<rect width="40" height="40" fill="#18181B"/>'
    '<rect x="7" y="8" width="20" height="4" fill="#FAFAF7"/>'
    '<rect x="7" y="16" width="26" height="4" fill="#FAFAF7"/>'
    '<rect x="7" y="24" width="14" height="4" fill="#FAFAF7"/>'
    '<rect x="25" y="24" width="8" height="8" fill="#C2410C"/>'
    '</svg></span>'
)


def _head_tail(title: str, desc: str, canonical: str, jsonld: dict, og_title: str = "", og_desc: str = "") -> tuple[str, str]:
    og_title = og_title or title
    og_desc = og_desc or desc
    ld = json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")
    head = f'''
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="왜 우리만 빠졌지? — AI 답변 역추적기">
  <meta property="og:locale" content="ko_KR">
  <meta property="og:title" content="{esc(og_title)}">
  <meta property="og:description" content="{esc(og_desc)}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{SITE}/og.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="왜 우리만 빠졌지? — AI 답변 역추적기">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(og_title)}">
  <meta name="twitter:description" content="{esc(og_desc)}">
  <meta name="twitter:image" content="{SITE}/og.png">
  <link rel="alternate" hreflang="ko" href="{esc(canonical)}">
  <link rel="alternate" hreflang="x-default" href="{esc(canonical)}">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%2318181B'/%3E%3Crect x='11' y='13' width='32' height='7' fill='%23FAFAF7'/%3E%3Crect x='11' y='26' width='42' height='7' fill='%23FAFAF7'/%3E%3Crect x='11' y='39' width='22' height='7' fill='%23FAFAF7'/%3E%3Crect x='40' y='41' width='13' height='13' fill='%23C2410C'/%3E%3C/svg%3E">
  <link rel="stylesheet" href="/styles.css">
  <script type="application/ld+json">{ld}</script>'''
    foot = '''
  <div id="toast" class="toast" role="status" aria-live="polite"></div>
  <script src="/app.js"></script>
</body>
</html>'''
    return head, foot


def _shell(view: str, week_label: str, head: str, main_html: str, foot: str, canonical_home: str = SITE + "/") -> str:
    return f'''<!doctype html>
<html lang="ko">
<head>{head}
</head>
<body data-view="{esc(view)}">
  <a class="skip" href="#app">본문 바로가기</a>
  <header class="topbar" id="topbar">
    <div class="topbar-inner">
      <a class="brand" href="/" aria-label="왜 우리만 빠졌지? 홈">
        {LOGO_SVG}
        <span class="brand-text"><strong>왜 우리만 빠졌지?</strong><span class="brand-sub">AI 답변 역추적기</span></span>
      </a>
      {APP_NAV}
      <div class="topbar-right">
        <span class="week-badge" id="top-week-badge"><span class="week-dot" aria-hidden="true"></span>측정 주 {esc(week_label)} · 완료</span>
        <span class="source-badge" id="source-badge">■ 출처: GenRank.com</span>
      </div>
    </div>
  </header>

  <div id="slow-banner" class="slow-banner" role="status" aria-live="polite" hidden>
    <span class="slow-dot" aria-hidden="true"></span>
    <div class="slow-copy">
      <b>GenRank.com 응답을 불러오는 중입니다 — 서버 캐시 확인 중…</b>
      <span class="slow-steps">① 서버 캐시 확인 → ② GenRank.com API v2 응답 대기 → ③ 역추적 계산 · 3초 이상 지연되면 이 배너가 표시됩니다.</span>
    </div>
    <button type="button" class="btn btn-sm" data-action="retry">다시 시도</button>
  </div>

  <main id="app" aria-live="polite">{main_html}</main>

  <footer class="site-footer">
    <div class="footer-inner">
      <div class="footer-top">
        <div class="footer-brand">
          <strong>왜 우리만 빠졌지? <span>AI 답변 역추적기</span></strong>
          <p>질문 → 빠진 AI → 대신 부른 경쟁사 → 원인 출처 매체 → 우리가 없는 자리까지. AI 답변에서 빠진 이유를 GenRank.com 데이터로 역으로 따라갑니다.</p>
        </div>
        <p class="footer-source"><strong>출처: GenRank.com</strong> — 모든 AI 검색 지수·인용 데이터는 <a href="https://www.genrank.com" target="_blank" rel="noopener">GenRank.com</a> API v2(<span class="mono">/api/v2</span>)에서 제공됩니다.</p>
      </div>
      <p class="footer-note">AI 추천 순위는 품질·판매 순위를 의미하지 않습니다. ‘원인’은 우리를 뺀 AI가 인용한 출처 도메인과 우리를 넣은 AI의 인용 도메인 차이에서 읽은 추정이며, GenRank.com 공식 입장이 아닙니다. 투고 가이드·초안은 제안이며 게재를 보장하지 않습니다.</p>
      <p class="footer-meta"><a href="/how">방법론·근거·한계</a> · <a href="https://github.com/jeongje0927/brandlens" target="_blank" rel="noopener">GitHub 소스</a> · <span class="mono">GET /api/trace?brand=스타벅스&amp;q=coffee-brands-ko</span> · API 키는 서버 환경변수에서만 사용합니다.</p>
    </div>
  </footer>
  {foot}'''


def error_page(err) -> Response:
    """업스트림 오류(키 누락·429·5xx·연결 실패) 안내 페이지 — 다시 시도 버튼 포함."""
    msg = getattr(err, "message", None) or "GenRank.com API 응답을 받지 못했습니다."
    code = getattr(err, "code", "UPSTREAM_ERROR")
    status = getattr(err, "status", 502) or 502
    retry = getattr(err, "retry_after", None)
    extra = f" · {retry}초 뒤 다시 시도해 주세요." if retry else ""
    inner = f'''
  <section class="notfound">
    <span class="kicker">{esc(code)} · {status}</span>
    <h1>GenRank.com 응답을 불러오지 못했습니다</h1>
    <p>{esc(msg)}{esc(extra)}</p>
    <p>잠시 뒤 <b>다시 시도</b>를 누르거나, 같은 주소를 새로고침해 주세요. GenRank.com이 일시적으로 응답하지 않을 때는 마지막 성공 스냅샷으로 같은 화면을 보여줍니다.</p>
    <p><button class="btn btn-ink" type="button" onclick="location.reload()">다시 시도</button> <a class="btn" href="/">기본 사건으로</a></p>
  </section>'''
    title = "GenRank.com 응답을 불러오지 못했습니다 — 왜 우리만 빠졌지?"
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": title}
    head, foot = _head_tail(title, "GenRank.com API 오류 안내", SITE + "/", ld)
    try:
        week_label = latest_week("ko").get("label", "")
    except Exception:
        week_label = ""
    html = _shell("home", week_label, head, inner, foot)
    return Response(html, status=int(status), mimetype="text/html; charset=utf-8")


def page_home(args) -> Response:
    brand_raw = (args.get("brand") or "").strip()
    q_raw = (args.get("q") or "").strip()
    q = q_raw or DEFAULT_QUESTION
    brand = brand_raw or ("" if q_raw else DEFAULT_BRAND)
    try:
        case = compute_case(brand, q)
    except ApiError as e:
        # 잘못된 질문·브랜드 → 홈 기본 사건으로 안내하며 404는 내지 않는다(검색 로봇·공유 링크 대비)
        if e.status in (400, 404):
            return _not_found_page(str(e.message))
        raise
    briefs = build_briefs(case)
    featured = featured_cases(exclude=(case["brand"], case["question"]["slug"]), limit=4)
    inner = render_case_inner(case, briefs, featured)
    canonical = (SITE + "/?" + ("brand=" + quote(case["brand"], safe="") + "&" if brand_raw else "") + "q=" + quote(case["question"]["slug"], safe=""))
    if not brand_raw and not q_raw:
        canonical = SITE + "/"
    title = f"왜 우리만 빠졌지? — {case['brand']} × \"{case['question']['text']}\" · AI {case['total_models']}곳 중 {case['omitted_count']}곳 누락 ({case['week_label']} 주)"
    desc = (f"{case['verdict']} {case['verdict_sub']} GenRank.com {case['week_label']} 주 실측 — "
            f"원인 출처 매체와 투고 초안까지. 출처: GenRank.com.")
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebApplication",
                "name": "왜 우리만 빠졌지? — AI 답변 역추적기",
                "url": SITE + "/",
                "applicationCategory": "BusinessApplication",
                "operatingSystem": "Web",
                "inLanguage": "ko",
                "description": "GenRank.com API v2로 AI 6개 서비스 답변에서 브랜드가 빠진 이유를 인용 출처 역추적으로 추적하고 투고 초안을 만드는 도구.",
                "isBasedOn": {"@type": "Dataset", "name": "GenRank.com AI Search Index", "url": "https://www.genrank.com", "creator": {"@type": "Organization", "name": "GenRank.com"}},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "역추적기", "item": SITE + "/"},
                    {"@type": "ListItem", "position": 2, "name": case["question"]["text"], "item": canonical},
                ],
            },
            {
                "@type": "Article",
                "headline": title,
                "inLanguage": "ko",
                "datePublished": case["week_start"],
                "isAccessibleForFree": True,
                "about": {"@type": "Thing", "name": case["brand"]},
                "citation": [genrank_q_url(case["question"]["slug"]), genrank_c_url(case["category"]["key"])],
                "publisher": {"@type": "Organization", "name": "왜 우리만 빠졌지?"},
            },
        ],
    }
    head, foot = _head_tail(title, desc, canonical, ld)
    html = _shell("home", case["week_label"], head, inner, foot)
    return Response(html, mimetype="text/html; charset=utf-8")


def _not_found_page(message: str) -> Response:
    inner = f'''
  <section class="notfound">
    <span class="kicker">404 — 사건을 찾을 수 없습니다</span>
    <h1>이 질문의 원답을 찾지 못했습니다</h1>
    <p>{esc(message)}</p>
    <p>아래 질문 중 하나를 골라 다시 역추적해 보세요.</p>
    <p><a class="btn btn-ink" href="/?brand=스타벅스&amp;q=coffee-brands-ko">기본 사건 — 스타벅스 × 가장 좋은 커피 브랜드는? →</a></p>
  </section>'''
    title = "사건을 찾을 수 없습니다 — 왜 우리만 빠졌지?"
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": title}
    head, foot = _head_tail(title, "질문을 찾을 수 없습니다.", SITE + "/", ld)
    html = _shell("home", latest_week("ko").get("label", ""), head, inner, foot)
    return Response(html, status=404, mimetype="text/html; charset=utf-8")


def page_how(args) -> Response:
    base = compute_case(DEFAULT_BRAND, DEFAULT_QUESTION)
    inner = render_how_inner(base)
    canonical = SITE + "/how"
    title = "방법론 — 왜 우리만 빠졌지? AI 답변 역추적기"
    desc = "GenRank.com API v2 질문별 원답에서 포함/누락·원인 출처 매체·도메인 diff를 계산하는 규칙과 한계, 출처: GenRank.com."
    ld = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": title,
        "inLanguage": "ko",
        "about": {"@type": "Thing", "name": "AI 답변 역추적"},
        "citation": "GenRank.com API v2",
    }
    head, foot = _head_tail(title, desc, canonical, ld, og_title="방법론 — 왜 우리만 빠졌지?", og_desc=desc)
    html = _shell("how", base["week_label"], head, inner, foot)
    return Response(html, mimetype="text/html; charset=utf-8")


def _case_payload(case: dict, briefs: list[dict]) -> dict:
    return {
        "ok": True,
        "source": SOURCE_LINE,
        "brand": case["brand"],
        "question": case["question"],
        "category": case["category"],
        "week_start": case["week_start"],
        "week_label": case["week_label"],
        "verdict": case["verdict"],
        "verdict_sub": case["verdict_sub"],
        "lede": case["lede"],
        "total_models": case["total_models"],
        "included_count": case["included_count"],
        "omitted_count": case["omitted_count"],
        "prev": case.get("prev"),
        "category_rank": case.get("category_rank"),
        "models": [
            {
                "model_id": m["model_id"], "name": m["name"], "provider": m["provider"],
                "included": m["included"], "rank": m["rank"], "n_citations": m["n_citations"], "n_entities": m["n_entities"],
                "top": m.get("top"), "quote": m.get("quote"), "caveat": m.get("caveat"),
                "cause_media_labels": m.get("cause_media_labels"), "cause_kr_count": m.get("cause_kr_count"),
                "cause_domains": [{"domain": d["domain"], "count": d["count"], "media_label": d["media_label"], "items": d.get("items")} for d in (m.get("cause_domains") or [])],
                "citations": [{"domain": c["domain"], "url": c["url"], "title": c["title"], "type": c["type"], "media_label": c["media_label"]} for c in m["citations"]],
            }
            for m in case["models"]
        ],
        "domains": case["domains"],
        "cause_groups": [
            {"media_key": g["media_key"], "media_label": g["media_label"], "models": g["models"], "citation_count": g["citation_count"],
             "domains": [{"domain": d["domain"], "count": d["count"], "models": d["models"]} for d in g["domains"]]}
            for g in case["cause_groups"]
        ],
        "briefs": [
            {"model": b["model"], "media_label": b["media_label"], "where_title": b["where_title"], "where": b["where"], "format": b["format"],
             "titles": b["titles"], "paragraphs": b["paragraphs"], "evidence": b["evidence"], "checklist": b["checklist"],
             "domains": [d["domain"] for d in b["domains"]]}
            for b in briefs
        ],
        "evidence": case["evidence"],
        "links": case["links"],
    }


def api_trace(args) -> Response:
    brand = (args.get("brand") or "").strip()
    q = (args.get("q") or DEFAULT_QUESTION).strip()
    fmt = (args.get("format") or "json").lower()
    case = compute_case(brand, q)
    briefs = build_briefs(case)
    if fmt == "md":
        md = render_markdown(case, briefs)
        if args.get("inline"):
            return Response(md, mimetype="text/markdown; charset=utf-8")
        fn = f"why-left-out-{case['question']['slug']}-{case['week_start']}.md"
        return Response(md, mimetype="text/markdown; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{fn}"'})
    if args.get("render"):
        featured = featured_cases(exclude=(case["brand"], case["question"]["slug"]), limit=4)
        inner = render_case_inner(case, briefs, featured)
        title = f"왜 우리만 빠졌지? — {case['brand']} × \"{case['question']['text']}\" · AI {case['total_models']}곳 중 {case['omitted_count']}곳 누락 ({case['week_label']} 주)"
        desc = f"{case['verdict']} {case['verdict_sub']} GenRank.com {case['week_label']} 주 실측 — 원인 출처 매체와 투고 초안까지. 출처: GenRank.com."
        canonical = SITE + "/?" + ("brand=" + quote(case["brand"], safe="") + "&" if brand else "") + "q=" + quote(case["question"]["slug"], safe="")
        return jsonify({"ok": True, "html": inner, "title": title, "description": desc, "canonical": canonical,
                        "brand": case["brand"], "q": case["question"]["slug"], "week_label": case["week_label"],
                        "verdict": case["verdict"]})
    return jsonify(_case_payload(case, briefs))


def api_trace_ics(args) -> Response:
    brand = (args.get("brand") or "").strip()
    q = (args.get("q") or DEFAULT_QUESTION).strip()
    case = compute_case(brand, q)
    ics = build_watch_ics(case)
    fn = f"why-left-out-{case['question']['slug']}-{case['week_start']}.ics"
    return Response(ics, mimetype="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'inline; filename="{fn}"'})


def api_health(args) -> Response:
    return jsonify({"ok": True, "service": "why-left-out", "source": SOURCE_LINE,
                    "api_key_configured": bool(_api_key()),
                    "latest_week": latest_week("ko").get("week_start"),
                    "endpoints": ["/api/trace", "/api/trace.ics", "/api/health"]})


def robots_txt() -> Response:
    body = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"
    return Response(body, mimetype="text/plain; charset=utf-8")


def sitemap_xml() -> Response:
    urls: list[tuple[str, str]] = [(SITE + "/", "1.0"), (SITE + "/how", "0.8")]
    week = latest_week("ko").get("week_start")
    try:
        qs = list_questions()
    except ApiError:
        qs = []
    for q in qs[:12]:
        slug = q["slug"]
        urls.append((f"{SITE}/?q={quote(slug, safe='')}", "0.8"))
        try:
            tops = question_top_brands(slug, limit=4)
        except ApiError:
            tops = []
        for b in tops:
            urls.append((share_url(b["name"], slug), "0.7"))
    items = []
    for loc, pri in urls:
        lastmod = f"<lastmod>{week}</lastmod>" if week else ""
        items.append(f"<url><loc>{esc(loc)}</loc>{lastmod}<priority>{pri}</priority></url>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(items) + "\n</urlset>\n")
    resp = Response(xml, mimetype="application/xml; charset=utf-8")
    resp.headers["Cache-Control"] = "public, max-age=0, s-maxage=3600"
    return resp
