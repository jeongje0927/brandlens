"""왜 우리만 빠졌지? — AI 답변 역추적기 : SSR HTML 렌더링 (에디토리얼 팩트체크/수사 파일 톤)

SSR 첫 HTML에 사건 카드(판정·6개 AI 스탬프) → 원인 추적 체인(01~05) → 투고 가이드·초안 →
다시 찾아올 이유 → 다른 사건까지 모두 들어간다(JS 없이도 읽고 공유 가능).
"""
from __future__ import annotations

from urllib.parse import quote

from trace_engine import SOURCE_LINE, esc, genrank_c_url, genrank_e_url, genrank_q_url, josa_eq
from trace_brief import josa


def _href(url: str) -> str:
    return esc(url or "#")


def _week_badge(case: dict) -> str:
    return (
        f'<a class="week-badge" href="{_href(case["links"]["genrank_question"])}" target="_blank" rel="noopener" title="GenRank.com 주간 측정 주">'
        f'<span class="week-dot" aria-hidden="true"></span>측정 주 {esc(case["week_label"])} · 완료</a>'
    )


def _hero_headline(case: dict) -> str:
    brand = esc(case["brand"])
    total, n_om = case["total_models"], case["omitted_count"]
    if n_om == 0:
        return f'AI {total}곳 모두가 <em>{brand}</em>{josa(case["brand"], "을", "를")} 넣었습니다.'
    if n_om == total:
        return f'AI {total}곳 모두가 <em>{brand}</em>{josa(case["brand"], "을", "를")} 뺐습니다.'
    return (f'AI {total}곳 중 <span class="verdict-num">{n_om}</span>곳이 '
            f'<em>{brand}</em>{josa(case["brand"], "을", "를")} 뺐습니다.')


def _prev_line(case: dict) -> str:
    p = case.get("prev")
    if not p:
        return ""
    bits = [f'전주 {esc(p["week_label"])}: <b>{p["included"]}/{p["total"]}</b> 포함 → 이번 주 <b>{case["included_count"]}/{case["total_models"]}</b>']
    for x in p.get("newly_omitted") or []:
        prev_rank = f' {x["prev_rank"]}위→누락' if x.get("prev_rank") else ' →누락'
        bits.append(f'<span class="chg chg-out">{esc(x["name"])}{prev_rank}</span>')
    for x in p.get("newly_included") or []:
        rank = f' {x["rank"]}위 진입' if x.get("rank") else ' 진입'
        bits.append(f'<span class="chg chg-in">{esc(x["name"])}{rank}</span>')
    for x in p.get("rank_moves") or []:
        bits.append(f'<span class="chg chg-move">{esc(x["name"])} {x.get("prev_rank")}→{x.get("rank")}위</span>')
    return " · ".join(bits)


def _case_bar(case: dict, featured: list[dict]) -> str:
    opts = []
    q_now = case["question"]["slug"]
    for q in case.get("questions") or []:
        sel = " selected" if q["slug"] == q_now else ""
        opts.append(f'<option value="{esc(q["slug"])}"{sel}>{esc(q["text"])}</option>')
    if not any(q["slug"] == q_now for q in case.get("questions") or []):
        opts.insert(0, f'<option value="{esc(q_now)}" selected>{esc(case["question"]["text"])}</option>')
    chips = []
    for f in featured or []:
        chips.append(
            f'<a class="chip" href="{_href(f["href"])}"><span>{esc(f["brand"])} × {esc(f["qtext"])}</span>'
            f'<b>{f["omitted"]}곳 누락</b></a>'
        )
    chips_html = ""
    if chips:
        chips_html = (
            '<div class="case-chips" aria-label="이번 주 주목할 사건">'
            '<span class="chips-label">이번 주 주목할 사건</span>' + "".join(chips) + "</div>"
        )
    case_id = f'0158 · {esc(case["week_label"])} · {esc(case["question"]["slug"])}'
    return f'''
  <section class="casebar" aria-label="사건 선택">
    <div class="casebar-inner">
      <div class="case-id"><span class="kicker">CASE FILE</span><strong>{case_id}</strong></div>
      <form class="case-form" id="case-form" method="get" action="/">
        <label class="cf-field" for="brand-input"><span>브랜드</span>
          <input id="brand-input" name="brand" value="{esc(case["brand_input"])}" maxlength="60" autocomplete="off" spellcheck="false" placeholder="예: 스타벅스">
        </label>
        <span class="cf-x" aria-hidden="true">×</span>
        <label class="cf-field cf-field-q" for="question-select"><span>질문</span>
          <select id="question-select" name="q">{"".join(opts)}</select>
        </label>
        <button class="btn btn-ink" type="submit" id="trace-submit">역추적 →</button>
      </form>
    </div>
    {chips_html}
  </section>'''


def _verdict(case: dict) -> str:
    rk = case.get("category_rank") or {}
    rank_txt = f'<b>{rk["rank"]}위</b> / {rk["total"]}개 브랜드' if rk.get("rank") else (f'순위권 밖 / {rk["total"]}개 브랜드' if rk.get("total") else "—")
    entity_link = ""
    if case.get("entity_slug"):
        entity_link = (f'<a class="ext" href="{_href(case["links"]["genrank_entity"])}" target="_blank" rel="noopener">GenRank.com에서 보기 ↗</a>')
    else:
        entity_link = '<span class="muted">이 질문의 AI 원답 엔티티에 없음</span>'
    prev = _prev_line(case)
    return f'''
  <section class="verdict" aria-labelledby="verdict-h">
    <div class="verdict-main">
      <div class="verdict-eyebrow">
        <span class="tag tag-om">판정</span>
        <span class="verdict-week">측정 주 {esc(case["week_ko"])} · 완료</span>
        {f'<span class="verdict-prev">{prev}</span>' if prev else ''}
      </div>
      <h1 id="verdict-h" class="verdict-h">{_hero_headline(case)}</h1>
      <p class="verdict-sub">{esc(case["verdict_sub"])}</p>
      <p class="verdict-lede">{esc(case["lede"])}</p>
      <p class="verdict-who"><span><b>쓰는 사람</b> AI 답변에서 우리 브랜드가 빠진 걸 발견한 1인·소규모 브랜드 담당자</span><span><b>여는 순간</b> 매주 월요일 09:00 주간 회의 직전 15분</span><span><b>하는 일</b> 빠진 AI·원인 매체 확인 → 투고 초안 복사</span></p>
      <p class="verdict-links">
        <a class="btn btn-sm" href="{_href(case["links"]["genrank_question"])}" target="_blank" rel="noopener">질문 페이지 ↗</a>
        <a class="btn btn-sm" href="{_href(case["links"]["genrank_category"])}" target="_blank" rel="noopener">카테고리 ‘{esc(case["category"]["name"])}’ ↗</a>
        {entity_link}
      </p>
    </div>
    <aside class="verdict-aside" aria-label="사건 요약">
      <dl class="meta-table">
        <div><dt>질문</dt><dd>“{esc(case["question"]["text"])}” <a class="ext" href="{_href(case["links"]["genrank_question"])}" target="_blank" rel="noopener">GenRank.com ↗</a></dd></div>
        <div><dt>카테고리</dt><dd>{esc(case["category"]["name"])} · {rank_txt}</dd></div>
        <div><dt>브랜드</dt><dd>{esc(case["brand"])} {entity_link}</dd></div>
        <div><dt>근거 API</dt><dd class="mono">{esc(case["evidence"]["api_path"])}</dd></div>
        <div><dt>출처</dt><dd><b>{esc(SOURCE_LINE)}</b> · API v2</dd></div>
      </dl>
    </aside>
  </section>'''


def _stamps(case: dict) -> str:
    cards = []
    for m in case["models"]:
        inc = m["included"]
        cls = "is-inc" if inc else "is-om"
        mark = "포함" if inc else "누락"
        if inc:
            rank_txt = f'우리 {m["rank"]}위' if m.get("rank") else '우리 순위 —'
            alt = f'<p class="stamp-alt">{rank_txt}</p>'
        else:
            alt_name = m["top"][0]["name"] if m.get("top") else "—"
            alt = f'<p class="stamp-alt">대신 1위 <b>{esc(alt_name)}</b></p>'
        cards.append(f'''
      <article class="stamp {cls}" data-model="{esc(m["model_id"])}">
        <div class="stamp-model"><b>{esc(m["name"])}</b><span>{esc(m["provider"])}</span></div>
        <div class="stamp-mark">{mark}</div>
        {alt}
        <p class="stamp-meta">인용 {m["n_citations"]}건 · 엔티티 {m["n_entities"]}개</p>
      </article>''')
    return f'''
  <section class="stamps" aria-label="AI 6개 서비스 판정">
    <header class="sec-head"><span class="sec-no">01</span><h2>6개 AI 서비스 — 누가 넣고, 누가 뺐나</h2><span class="sec-src">측정 주 {esc(case["week_label"])} · {esc(SOURCE_LINE)} · <a class="ext" href="{_href(case["links"]["genrank_question"])}" target="_blank" rel="noopener">원답 페이지 ↗</a></span></header>
    <div class="stamp-grid">{"".join(cards)}
    </div>
  </section>'''


def _chain_step(no: str, sid: str, title: str, body: str) -> str:
    return f'''
      <li class="chain-step" id="{sid}">
        <div class="chain-no">{no}</div>
        <div class="chain-body">
          <h3>{title}</h3>
          {body}
        </div>
      </li>'''


def _chain(case: dict) -> str:
    omitted = [m for m in case["models"] if not m["included"]]
    included = [m for m in case["models"] if m["included"]]
    # 01 질문
    body01 = (
        f'<p class="chain-h">“{esc(case["question"]["text"])}”</p>'
        f'<p>AI {case["total_models"]}개 서비스 · 카테고리 ‘{esc(case["category"]["name"])}’ · '
        f'<a class="ext" href="{_href(case["links"]["genrank_question"])}" target="_blank" rel="noopener">GenRank.com 질문 페이지 ↗</a> · '
        f'<a class="ext" href="{_href(case["links"]["genrank_category"])}" target="_blank" rel="noopener">카테고리 ↗</a></p>'
        f'<p class="mono evidence">{esc(case["evidence"]["api_path"])} · {esc(SOURCE_LINE)}</p>'
    )
    # 02 빠진 AI
    if not omitted:
        body02 = '<p class="callout">이번 주에는 우리를 뺀 AI가 없습니다. 05단계에서 우리를 넣은 AI가 인용한 매체를 확인하세요.</p>'
    else:
        who_cards = []
        for m in omitted:
            quote_html = f'<p class="who-quote">“{esc(m["quote"])}”</p>' if m.get("quote") else ""
            caveat_html = f'<p class="who-caveat"><span>원답 단서</span> “{esc(m["caveat"])}”</p>' if m.get("caveat") else ""
            media_txt = " · ".join(m.get("cause_media_labels") or []) or "—"
            who_cards.append(f'''
          <article class="who" data-model="{esc(m["model_id"])}">
            <header class="who-head"><b>{esc(m["name"])}</b><span class="who-prov">{esc(m["provider"])}</span><span class="who-tag">누락</span></header>
            {quote_html}
            {caveat_html}
            <p class="who-meta">인용 {m["n_citations"]}건 · 엔티티 {m["n_entities"]}개 · 한국어 도메인 {m.get("cause_kr_count", 0)}건 · 원인 유형: {esc(media_txt)}</p>
          </article>''')
        body02 = f'<p class="chain-h">AI {case["total_models"]}곳 중 {case["omitted_count"]}곳이 {esc(case["brand"])}{josa(case["brand"], "을", "를")} 뺐습니다 — 각 서비스의 원답과 인용 목록:</p><div class="dual">{"".join(who_cards)}</div>'
    # 03 대신 추천된 경쟁사
    if not omitted:
        body03 = '<p class="callout">빠진 AI가 없어 ‘대신 추천된 경쟁사’가 없습니다.</p>'
    else:
        rows = []
        for m in omitted:
            items = []
            for t in m.get("top") or []:
                if t.get("slug"):
                    nm = f'<a href="{_href(genrank_e_url(t["slug"]))}" target="_blank" rel="noopener">{esc(t["name"])}</a>'
                else:
                    nm = esc(t["name"])
                items.append(f'<li><span class="sub-rank">{t["rank"]}위</span> {nm}</li>')
            rows.append(f'<div class="sub-row"><span class="sub-model">{esc(m["name"])}</span><ol class="sub-list">{"".join(items)}</ol></div>')
        body03 = f'<div class="subs">{"".join(rows)}</div><p class="chain-note">우리를 뺀 AI가 답변에서 실제로 나열한 상위 엔티티(순위순) — 이름을 누르면 GenRank.com 엔티티 페이지가 열립니다.</p>'
    # 04 원인 출처 매체
    if not omitted:
        src04 = []
        for m in included:
            doms = ",".join(sorted({c["domain"] for c in m["citations"]})) or "—"
            src04.append(f'<li class="src-group"><div class="src-head"><b>{esc(m["name"])}</b><span>인용 {m["n_citations"]}건 · {esc(doms)}</span></div></li>')
        body04 = f'<p class="callout">우리를 뺀 AI가 없습니다. 아래는 우리를 넣은 AI들의 인용 도메인입니다.</p><ul class="src-list">{"".join(src04)}</ul>'
    else:
        groups = []
        for m in omitted:
            doms = m.get("cause_domains") or []
            lis = []
            for d in doms:
                it = (d.get("items") or [{}])[0]
                url = it.get("url") or ""
                title = it.get("title") or d["domain"]
                label = d.get("media_label") or ""
                if url:
                    link = f'<a href="{_href(url)}" target="_blank" rel="noopener"><b>{esc(d["domain"])}</b> — {esc(title)}</a>'
                else:
                    link = f'<b>{esc(d["domain"])}</b> — {esc(title)}'
                lis.append(f'<li data-media="{esc(d.get("media_key", "other"))}">{link}<span class="src-tag">{esc(label)}</span></li>')
            if not doms:
                lis.append('<li class="muted">이 AI만의 인용 도메인이 없습니다(우리를 넣은 AI와 같은 매체를 인용).</li>')
            head_media = " · ".join(m.get("cause_media_labels") or []) or "—"
            groups.append(f'''
          <div class="src-group">
            <div class="src-head"><b>{esc(m["name"])}</b><span>원인 유형: {esc(head_media)} · 도메인 {len(doms)}곳 · 한국어 도메인 {m.get("cause_kr_count", 0)}건 / 해외 {m.get("cause_foreign_count", 0)}건</span></div>
            <ul class="src-list">{"".join(lis)}</ul>
          </div>''')
        body04 = f'<p class="chain-h">우리를 뺀 AI만 인용한 도메인 — 이 매체들이 그 답변의 근거를 만들었습니다.</p>{"".join(groups)}'
    # 05 우리가 없는 자리
    dd = case["domains"]
    om_items = "".join(
        f'<li><b>{esc(d["domain"])}</b><span class="cnt">×{d["count"]}</span><span class="who-mini">{esc(", ".join(d["models"]))}</span></li>'
        for d in dd["omitted_only"][:14]
    ) or '<li class="muted">없음</li>'
    inc_items = "".join(
        f'<li><b>{esc(d["domain"])}</b><span class="cnt">×{d["count"]}</span><span class="who-mini">{esc(", ".join(d["models"]))}</span></li>'
        for d in dd["included_only"][:14]
    ) or '<li class="muted">없음</li>'
    om_more = f'<li class="muted">외 {len(dd["omitted_only"]) - 14}곳</li>' if len(dd["omitted_only"]) > 14 else ""
    inc_more = f'<li class="muted">외 {len(dd["included_only"]) - 14}곳</li>' if len(dd["included_only"]) > 14 else ""
    if case["omitted_count"] == 0:
        zero_txt = f'우리를 넣은 {case["included_count"]}곳이 함께 인용한 도메인은 {len(dd["included_only"])}개(공유 {len(dd["shared"])}개)입니다.'
    else:
        zero_txt = (f'겹치는 도메인 <b>{len(dd["shared"])}개</b> — 우리를 뺀 {case["omitted_count"]}곳과 넣은 {case["included_count"]}곳은 '
                    f'서로 다른 인용 생태계를 봅니다. (우리를 뺀 AI 인용 {dd["omitted_total_citations"]}건 / 도메인 {dd["omitted_domain_count"]}개, '
                    f'넣은 AI 인용 {dd["included_total_citations"]}건 / 도메인 {dd["included_domain_count"]}개)')
    body05 = (
        f'<div class="diff-grid">'
        f'<div class="diff-col diff-om"><h4>우리를 뺀 AI만 인용 — 도메인 <b>{len(dd["omitted_only"])}</b>개</h4><ul>{om_items}{om_more}</ul></div>'
        f'<div class="diff-col diff-in"><h4>우리를 넣은 AI만 인용 — 도메인 <b>{len(dd["included_only"])}</b>개</h4><ul>{inc_items}{inc_more}</ul></div>'
        f'</div>'
        f'<p class="diff-zero">{zero_txt}</p>'
    )
    return f'''
  <section class="chain" aria-label="원인 추적 체인">
    <header class="sec-head"><span class="sec-no">02</span><h2>원인 추적 체인 — 질문에서 ‘우리가 없는 자리’까지</h2><span class="sec-src">5단계 · 실측 응답 원문</span></header>
    <ol class="chain-steps">
      {_chain_step("01", "chain-01", "질문", body01)}
      {_chain_step("02", "chain-02", f"빠진 AI — {case['omitted_count']}곳", body02)}
      {_chain_step("03", "chain-03", "대신 추천된 경쟁사", body03)}
      {_chain_step("04", "chain-04", "원인 출처 매체", body04)}
      {_chain_step("05", "chain-05", "우리가 없는 자리 — 인용 도메인 diff", body05)}
    </ol>
  </section>'''


def brief_to_text(b: dict) -> str:
    lines = [f"■ {b['model']} 경로 — {b['media_label']}"]
    lines.append(f"어디에: {b['where_title']}")
    for s in b["where"]:
        lines.append(f"- {s}")
    lines.append(f"형식: {b['format']}")
    lines.append("")
    lines.append("제목 3안:")
    for i, t in enumerate(b["titles"], 1):
        lines.append(f"{i}. {t}")
    lines.append("")
    lines.append("초안:")
    for para in b["paragraphs"]:
        lines.append(para)
        lines.append("")
    lines.append(f"근거 인용 문장: {b['evidence']}")
    lines.append("")
    lines.append("체크리스트:")
    for c in b["checklist"]:
        lines.append(f"[ ] {c}")
    return "\n".join(lines)


def _briefs(case: dict, briefs: list[dict]) -> str:
    tools = (
        f'<div class="brief-tools">'
        f'<a class="btn btn-ink" href="{_href(case["links"]["md"])}" download="why-left-out-{esc(case["question"]["slug"])}-{esc(case["week_start"])}.md">전체 초안 .md 내려받기</a>'
        f'<button class="btn" type="button" data-action="copy-md">전체 초안 복사</button>'
        f'<span class="brief-tools-note">출처: GenRank.com · AI 추천 순위는 품질·판매 순위가 아닙니다</span>'
        f'</div>'
    )
    if not briefs:
        body = (
            '<p class="callout">이번 주에는 우리를 뺀 AI가 없어 반박·투고 초안이 필요하지 않습니다. '
            '05단계의 ‘우리를 넣은 AI만 인용’ 도메인을 매주 모니터링하세요. '
            '다음 주에 순위가 바뀌면 같은 주소에서 바로 확인할 수 있습니다.</p>'
        )
        return f'''
  <section class="briefs" aria-label="투고 가이드와 초안">
    <header class="sec-head"><span class="sec-no">03</span><h2>다시 들어가려면 — 투고 가이드 &amp; 초안</h2><span class="sec-src">원인 매체 유형별 · 복사·.md</span></header>
    {body}
  </section>'''
    cards = []
    shown = briefs[:3]
    for i, b in enumerate(shown):
        tag = chr(ord("A") + i)
        doms = ", ".join(d["domain"] for d in b["domains"]) or "—"
        where_lis = "".join(f"<li>{esc(s)}</li>" for s in b["where"])
        titles = "".join(f"<li>{esc(t)}</li>" for t in b["titles"])
        paras = "".join(f"<p>{esc(p)}</p>" for p in b["paragraphs"])
        checks = "".join(f"<li>{esc(c)}</li>" for c in b["checklist"])
        domains_chips = "".join(
            f'<a class="dom-chip" href="{_href((d.get("items") or [{}])[0].get("url") or "#")}" target="_blank" rel="noopener">{esc(d["domain"])}</a>'
            for d in b["domains"][:12]
        )
        cards.append(f'''
      <article class="brief" data-brief="{i}">
        <header class="brief-head">
          <span class="brief-tag">브리프 {tag}</span>
          <h3>{esc(b["model"])} 경로 — {esc(b["media_label"])}</h3>
          <span class="brief-meta">인용 {b["n_citations"]}건 · 원인 도메인 {b["domain_count"]}곳 · 한국어 {b["kr_count"]}건 / 해외 {b["foreign_count"]}건</span>
        </header>
        <div class="brief-domains">{domains_chips}</div>
        <div class="brief-where">
          <h4>어디에 어떤 글을</h4>
          <p class="brief-where-title">{esc(b["where_title"])}</p>
          <ol>{where_lis}</ol>
          <p class="brief-fmt"><b>형식</b> {esc(b["format"])}</p>
        </div>
        <div class="brief-draft">
          <h4>제목 3안</h4>
          <ol class="draft-titles">{titles}</ol>
          <h4>초안 — 3단락</h4>
          <div class="draft-body">{paras}</div>
          <blockquote class="draft-evidence"><span>근거 인용 문장</span>{esc(b["evidence"])}</blockquote>
          <h4>체크리스트</h4>
          <ul class="draft-check">{checks}</ul>
        </div>
        <footer class="brief-actions">
          <button class="btn btn-ink" type="button" data-action="copy-brief" data-brief="{i}">이 초안 복사</button>
        </footer>
        <textarea class="brief-raw" data-brief="{i}" hidden readonly>{esc(brief_to_text(b))}</textarea>
      </article>''')
    more_note = f'<p class="brief-more">빠진 AI {len(briefs)}곳 중 상위 3곳의 브리프를 화면에 표시했습니다. 나머지 {len(briefs) - 3}곳의 브리프는 <b>전체 초안 .md</b>에 들어 있습니다.</p>' if len(briefs) > 3 else ""
    return f'''
  <section class="briefs" id="briefs" aria-label="투고 가이드와 초안">
    <header class="sec-head"><span class="sec-no">03</span><h2>다시 들어가려면 — 투고 가이드 &amp; 초안</h2><span class="sec-src">원인 매체 유형별 · 복사·.md</span></header>
    <p class="briefs-lede">우리를 뺀 AI가 실제로 인용한 매체 유형(목록형 리뷰·공식 사이트·블로그·커뮤니티 등)에 맞춰 <b>어디에 어떤 글을 올릴지</b>와 <b>바로 낼 수 있는 초안</b>을 만들었습니다. 수치는 모두 GenRank.com 응답 원문에서 채웠습니다.</p>
    {tools}
    <div class="brief-grid">{"".join(cards)}
    </div>
    {more_note}
  </section>'''


def _revisit(case: dict) -> str:
    return f'''
  <section class="revisit" aria-label="다시 찾아올 이유">
    <header class="sec-head"><span class="sec-no">04</span><h2>다음 주 월요일 09:00, 같은 질문을 다시 역추적</h2><span class="sec-src">저장 · 공유 · .ics 알림</span></header>
    <div class="revisit-grid">
      <article class="revisit-card">
        <h3>매주 월요일 재역추적 알림</h3>
        <p>이 사건을 캘린더에 넣으면 매주 월요일 09:00(15분 전 알림) 같은 질문·브랜드를 다시 추적합니다.</p>
        <a class="btn btn-ink" href="{_href(case["links"]["ics"])}">.ics 캘린더에 추가</a>
      </article>
      <article class="revisit-card">
        <h3>이 사건 저장</h3>
        <p>브라우저에 저장해 두면 다음에 열 때 이 목록에서 바로 같은 사건으로 돌아옵니다. (localStorage · 서버 전송 없음)</p>
        <button class="btn btn-ink" type="button" data-action="save-case">이 사건 저장</button>
      </article>
      <article class="revisit-card">
        <h3>비교 링크 복사</h3>
        <p>지금 화면의 주소는 이번 주 사건 결과입니다. 링크를 복사해 동료에게 그대로 보내면 같은 판정이 열립니다.</p>
        <button class="btn btn-ink" type="button" data-action="copy-link" data-url="{_href(case["links"]["share"])}">공유 링크 복사</button>
      </article>
    </div>
    <div id="saved-cases" class="saved" aria-live="polite"><p class="saved-empty">저장한 사건이 없습니다 — ‘이 사건 저장’을 누르면 브라우저에 남습니다.</p></div>
  </section>'''


def _others(case: dict) -> str:
    cards = []
    for b in case.get("other_brands") or []:
        href = f'/q/{quote(case["question"]["slug"], safe="")}/{quote(b["name"], safe="")}'
        rank = f'최고 {b["best_rank"]}위' if b.get("best_rank", 99) < 99 else '순위 —'
        ext = ""
        if b.get("slug"):
            ext = (f'<a class="other-ext" href="{_href(genrank_e_url(b["slug"]))}" target="_blank" rel="noopener">GenRank.com ↗</a>')
        cards.append(
            f'<div class="other-card"><a class="other-main" href="{_href(href)}"><b>{esc(b["name"])}</b>'
            f'<span>{case["total_models"]}곳 중 {b["omitted"]}곳 누락</span><em>{rank}</em></a>{ext}</div>'
        )
    body = "".join(cards) if cards else '<p class="callout">이 질문에 다른 브랜드 사건이 없습니다.</p>'
    return f'''
  <section class="others" aria-label="이 질문의 다른 사건">
    <header class="sec-head"><span class="sec-no">05</span><h2>이 질문에서 다른 브랜드는?</h2><span class="sec-src">누른 브랜드로 바로 역추적 · 이름 옆 GenRank.com 링크</span></header>
    <div class="other-grid">{body}</div>
    <p class="others-note">다른 질문·브랜드는 위 사건 선택에서 바꿀 수 있습니다. 모든 결과 주소는 <span class="mono">/?brand=브랜드&amp;q=질문</span> 형식으로 공유됩니다.</p>
  </section>'''


def render_case_inner(case: dict, briefs: list[dict], featured: list[dict]) -> str:
    return (f'<div id="trace-root" data-brand="{esc(case["brand"])}" data-q="{esc(case["question"]["slug"])}" data-week="{esc(case["week_start"])}">'
            + _case_bar(case, featured)
            + _verdict(case)
            + _stamps(case)
            + _chain(case)
            + _briefs(case, briefs)
            + _revisit(case)
            + _others(case)
            + '</div>')


def render_how_inner(default_case: dict) -> str:
    d = default_case
    q_url = d["links"]["genrank_question"]
    return f'''
  <article class="how">
    <header class="how-head">
      <span class="kicker">METHOD — 방법론 · 근거 · 한계</span>
      <h1>AI 답변 역추적기는 어떻게 ‘빠진 이유’를 찾나</h1>
      <p class="how-lede">GenRank.com API v2의 질문별 원답(서비스별 응답 텍스트·엔티티·인용)을 서버에서만 읽어, 한 질문 × 한 브랜드의 ‘포함/누락’을 서비스별로 가른 뒤 <b>우리를 뺀 AI만 인용한 도메인</b>을 역으로 따라갑니다. 모든 수치는 API 원문의 합산·비교이며, ‘원인’은 인용 도메인 겹침에서 읽은 추정입니다.</p>
    </header>
    <section class="how-sec">
      <h2>1. 무엇을 읽는가</h2>
      <table class="how-table">
        <thead><tr><th>단계</th><th>GenRank.com API v2 경로</th><th>쓰는 값</th></tr></thead>
        <tbody>
          <tr><td>질문 목록</td><td class="mono">GET /categories/{{key}}/questions?language=ko</td><td>활성 질문 slug·문장</td></tr>
          <tr><td>AI별 원답(이번 주)</td><td class="mono">GET /questions/results?slugs=…&amp;language=ko</td><td>models·responses[].entities·citations·response_text</td></tr>
          <tr><td>AI별 원답(전주)</td><td class="mono">GET /questions/{{slug}}/results?language=ko&amp;week=W0</td><td>주간 변화(새로 빠진 AI·새로 들어온 AI)</td></tr>
          <tr><td>카테고리 순위</td><td class="mono">GET /categories/{{key}}/rankings?language=ko&amp;limit=100</td><td>우리 브랜드 순위·전체 브랜드 수</td></tr>
          <tr><td>측정 주</td><td class="mono">GET /runs?language=ko&amp;weeks=8</td><td>최신 완료 주·전주 목록</td></tr>
        </tbody>
      </table>
    </section>
    <section class="how-sec">
      <h2>2. 계산 규칙 (재현 가능)</h2>
      <ol class="how-list">
        <li><b>포함/누락</b> — 응답의 <span class="mono">entities</span>에 우리 브랜드 엔티티가 있으면 포함(순위 = <span class="mono">rank</span>), 없으면 누락.</li>
        <li><b>대신 추천된 경쟁사</b> — 빠진 서비스 응답의 <span class="mono">entities</span>를 순위순으로 상위 3개.</li>
        <li><b>원인 출처 매체</b> — 빠진 서비스의 <span class="mono">citations</span> 중 <b>우리를 넣은 서비스가 한 번도 인용하지 않은 도메인</b>. 매체 유형은 인용 제목·도메인·<span class="mono">type</span>으로 분류(목록·랭킹 리뷰 / 경쟁 브랜드 공식 사이트 / 블로그 / 커뮤니티 / 언론 / 영상 / 쇼핑 / 백과).</li>
        <li><b>우리가 없는 자리(diff)</b> — 빠진 AI만 인용한 도메인 vs 넣은 AI만 인용한 도메인, 그리고 양쪽이 함께 인용한 도메인.</li>
        <li><b>한국어 도메인</b> — .kr 계열 및 알려진 한국 서비스 도메인(blog.naver.com·clien.net 등)의 개수(휴리스틱).</li>
        <li><b>주간 변화</b> — 전주 같은 질문의 원답과 서비스별 포함/누락·순위를 비교해 ‘새로 빠진 AI’를 표시.</li>
      </ol>
    </section>
    <section class="how-sec">
      <h2>3. 한계와 해석</h2>
      <ul class="how-list">
        <li>GenRank.com 응답의 인용·엔티티는 ‘그 주의 측정 결과’입니다. 인용 도메인 겹침은 상관이며, 특정 매체를 뺐다고 해서 그 매체가 유일한 원인이라고 단정하지 않습니다.</li>
        <li>AI 추천 순위는 품질·판매 순위가 아닙니다. 이 서비스의 ‘1위’ 표시는 GenRank.com의 순위 표시를 따릅니다.</li>
        <li>매체 유형·한국어 도메인 분류는 위 규칙에 따른 자동 분류이며, 투고 가이드·초안은 공개 정보와 응답 수치를 바탕으로 한 제안입니다.</li>
        <li>API 키는 서버 환경변수 <span class="mono">GENRANK_API_KEY</span>에서만 읽고, 브라우저·저장소·HTML에 넣지 않습니다. GenRank.com 장애·할당량 소진 시에는 마지막 성공 응답 스냅샷으로 같은 화면을 보여줍니다.</li>
      </ul>
    </section>
    <section class="how-sec">
      <h2>4. 출처와 링크</h2>
      <p><b>출처: GenRank.com</b> — 모든 AI 검색 지수·언급·인용 데이터는 <a href="https://www.genrank.com" target="_blank" rel="noopener">GenRank.com</a> API v2(<span class="mono">https://www.genrank.com/api/v2</span>)에서 제공됩니다.</p>
      <p>이번 주 기본 사건의 공식 페이지: <a href="{_href(q_url)}" target="_blank" rel="noopener">질문 — {esc(d["question"]["text"])} ↗</a> · <a href="{_href(d["links"]["genrank_category"])}" target="_blank" rel="noopener">카테고리 — {esc(d["category"]["name"])} ↗</a></p>
      <p class="how-more"><a class="btn btn-ink" href="/">역추적기로 돌아가기 →</a></p>
    </section>
  </article>'''
