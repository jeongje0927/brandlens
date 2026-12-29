# -*- coding: utf-8 -*-
"""어젯잔 — 서버 렌더링(SSR) HTML. 전부 문자열 템플릿(의존성 없음)."""

from __future__ import annotations

import html
import json
from urllib.parse import quote

from glass_css import CSS as _INLINE_CSS
from glass_data import (
    DATA_SOURCES, DISCLAIMER, DRINKS, DRINK_BY_ID, KINDS, LAW, PUBLIC_DATA,
    THRESHOLD_REVOKE, THRESHOLD_STOP,
)

SITE = "https://brandlens-jeongje0927.vercel.app"
SOURCE_LINE = "출처: GenRank.com"
SCALE_MAX = 0.10  # 눈금 최대 (10%)

# 이번 주 데이터에서 세어 화면에 넣는 '개수' — layout()·footer 처럼 state 없이 그리는 곳에도 쓴다.
_DYN = {"nq": 0, "nq_all": 0, "ndrinks": len(DRINKS)}


def set_dynamic(nq: int = 0, nq_all: int = 0, ndrinks: int = 0) -> None:
    _DYN["nq"] = int(nq or 0)
    _DYN["nq_all"] = int(nq_all or 0)
    _DYN["ndrinks"] = int(ndrinks or len(DRINKS))


def nq_text() -> str:
    return f"질문 {_DYN['nq']}" if _DYN["nq"] else "질문"


def src_line(week: dict | str, links: list[tuple[str, str]] | None = None) -> str:
    """자료 옆에 바로 붙는 출처 줄 — '출처: GenRank.com · 측정 주 … · 질문/분류/엔티티 링크'.

    (7a 데이터 옆 링크: 블록·수치 옆에 GenRank.com 페이지로 이어지는 링크를 직접 둔다.)
    """
    wl = week_label(week) if isinstance(week, dict) else str(week or "")
    a = " · ".join(
        f'<a class="src-a" href="{esc(u)}" target="_blank" rel="noopener">{esc(t)} ↗</a>'
        for u, t in (links or [])
    )
    tail = (" · " + a) if a else ""
    return f'<span class="src-line">출처: <a class="src-a" href="https://www.genrank.com" target="_blank" rel="noopener">GenRank.com</a> · 측정 주 {esc(wl)}{tail}</span>'


def src_line_week() -> dict:
    """layout() 처럼 state 없이 그리는 곳에서 쓰는 '측정 주' 문자열"""
    return {"label_full": week_label_cached()}


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def genrank_q_url(slug: str) -> str:
    return f"https://www.genrank.com/ko-kr/q/{quote(str(slug), safe='')}"


def genrank_c_url(key: str) -> str:
    return f"https://www.genrank.com/ko-kr/c/{quote(str(key), safe='')}"


def genrank_e_url(slug: str) -> str:
    return f"https://www.genrank.com/ko-kr/e/{quote(str(slug), safe='')}"


def week_label(week: dict) -> str:
    return week.get("label_full") or week.get("label") or "이번 주"


def _kind_label(kind: str) -> str:
    return (KINDS.get(kind) or {}).get("label", "기타")


# ---------------------------------------------------------------------------
# 화면 꾸밈 규칙(CSS)을 첫 HTML의 <style> 안에 그대로 넣는다 (외부 CSS 링크·CDN 없음)
# ---------------------------------------------------------------------------
def inline_css() -> str:
    """public/glass.css 와 같은 꾸밈 규칙(색 변수·활자·눈금 잔·@media 900px·600px).

    Vercel 서버리스 함수 번들에는 public/ 폴더가 포함되지 않아 요청 시점에 파일을 읽을 수 없다.
    그래서 glass_css.py 의 문자열을 그대로 쓴다(tools/sync_glass_css.py 가 public/glass.css 에서 동기화,
    일치는 tools/design_audit.py 가 검사).
    """
    return _INLINE_CSS


# ---------------------------------------------------------------------------
# 공통 레이아웃
# ---------------------------------------------------------------------------
def layout(*, title: str, description: str, path: str, og_image: str = "/og/home.png",
           jsonld=None, body: str, body_class: str = "", needs_js: bool = True, notice: str = "") -> str:
    canonical = SITE + path
    og = og_image if og_image.startswith("http") else SITE + og_image
    ld = ""
    for item in (jsonld or []):
        ld += '<script type="application/ld+json">' + json.dumps(item, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    js = '<script src="/glass.js" defer></script>' if needs_js else ""
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="어젯잔">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og)}">
<meta name="theme-color" content="#F4F0E6">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%23F4F0E6'/%3E%3Cpath d='M18 12h28l-4 38H22z' fill='none' stroke='%231C1A17' stroke-width='4'/%3E%3Cpath d='M21 36h22l-2 12H23z' fill='%23B8731F'/%3E%3C/svg%3E">
{ld}{js}
<!-- 어젯잔의 꾸밈 규칙(색 5개 변수·활자·눈금 잔·@media (max-width: 900px)·@media (max-width: 600px) 포함): 바로 위 <style> 안에 전부 들어 있습니다. 외부 CSS 파일·웹폰트·CDN·이미지 없음. -->
<style>
{inline_css()}
</style>
</head>
<body class="{esc(body_class)}">
<a class="skip" href="#main">본문으로</a>
<p class="notice slow-notice" id="slowNotice" role="status" hidden>응답이 3초 넘게 걸리고 있습니다 — GenRank.com 응답을 기다리는 중입니다. 잠시만 기다려 주세요. 화면이 준비되면 이 안내는 사라집니다.</p>
<script>window.__eotReady=false;window.__eotSlowTimer=setTimeout(function(){{if(!window.__eotReady){{var n=document.getElementById('slowNotice');if(n)n.hidden=false;}}}},3000);document.addEventListener('DOMContentLoaded',function(){{window.__eotReady=true;var n=document.getElementById('slowNotice');if(n)n.hidden=true;}});</script>
<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="/"><span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 40 40" width="30" height="30"><path d="M11 5h18l-2.5 28h-13z" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M12.5 24h15l-1 9h-13z" fill="currentColor"/></svg></span><span class="brand-text"><strong>어젯잔</strong><span>AI 추천 술로 재는 아침</span></span></a>
    <nav class="topnav" aria-label="주요">
      <a href="/#compare">여섯 잔</a>
      <a href="/#ignite">시동 버튼</a>
      <a href="/#questions">{esc(nq_text())}</a>
      <a href="/how">계산·근거</a>
    </nav>
  </div>
</header>
<main id="main">
{('<p class="notice" role="status">' + notice + '</p>') if notice else ''}
{body}
</main>
<footer class="foot">
  <div class="foot-inner">
    <p><strong>출처: <a href="https://www.genrank.com" target="_blank" rel="noopener">GenRank.com</a></strong> — 질문별 AI 6곳의 답변·추천 브랜드·순위는 GenRank.com API v2 응답(측정 주 {esc(week_label_cached())})을 서버에서 읽어 씁니다. 술 도수·용량은 제품 표기, 법 기준은 국가법령정보센터, 계산식은 Widmark(1932)입니다.</p>
    <p class="foot-links"><a href="/how">계산 방법과 근거</a> · <a href="/found">데이터에서 찾은 것</a> · <a href="/design">디자인 노트</a> · <a href="/#questions">술 질문 {_DYN['nq']}개</a> · <a href="/sitemap.xml">사이트맵</a> · <a href="https://www.genrank.com/data/api" target="_blank" rel="noopener">GenRank.com API ↗</a></p>
    <p class="foot-note">{esc(DISCLAIMER)}</p>
  </div>
</footer>
</body>
</html>"""


_WEEK_TEXT = {"v": ""}


def week_label_cached() -> str:
    return _WEEK_TEXT["v"] or "확인 중"


def set_week_text(t: str):
    _WEEK_TEXT["v"] = t


# ---------------------------------------------------------------------------
# 잔 SVG (눈금 0.03 / 0.08)
# ---------------------------------------------------------------------------
def glass_svg(bac: float = 0.0) -> str:
    """세로 잔 — 아래가 바닥. 눈금: 0~0.10%. 0.03(정지) / 0.08(취소) 선."""
    top, bottom = 46.0, 346.0
    usable = bottom - top  # 300
    h = max(0.0, min(1.0, bac / SCALE_MAX)) * usable
    y = bottom - h
    y03 = bottom - (THRESHOLD_STOP / SCALE_MAX) * usable
    y08 = bottom - (THRESHOLD_REVOKE / SCALE_MAX) * usable
    return f"""<svg class="glass" viewBox="0 0 360 420" role="img" aria-label="혈중알코올 눈금 잔 — 지금 {bac:.3f}퍼센트">
  <defs>
    <clipPath id="glassClip"><path d="M78 40 L222 40 L206 366 Q204 384 186 384 L114 384 Q96 384 94 366 Z"/></clipPath>
  </defs>
  <line x1="70" y1="40" x2="70" y2="388" stroke="#1C1A17" stroke-width="1"/>
  <!-- 잔 몸체 -->
  <path d="M78 40 L222 40 L206 366 Q204 384 186 384 L114 384 Q96 384 94 366 Z" fill="#FBF8F0" stroke="#1C1A17" stroke-width="3"/>
  <!-- 액체 -->
  <g clip-path="url(#glassClip)">
    <rect id="liquid" x="70" y="{y:.1f}" width="160" height="{h:.1f}" fill="#C8862A"/>
    <rect id="liquidTop" x="70" y="{y:.1f}" width="160" height="4" fill="#E3A64B"/>
  </g>
  <!-- 기준선 -->
  <line id="line08" x1="70" y1="{y08:.1f}" x2="230" y2="{y08:.1f}" stroke="#8E1F12" stroke-width="2" stroke-dasharray="7 5"/>
  <line id="line03" x1="70" y1="{y03:.1f}" x2="230" y2="{y03:.1f}" stroke="#8E1F12" stroke-width="2" stroke-dasharray="7 5"/>
  <text x="234" y="{y08 + 5:.1f}" class="svg-lab svg-revoke">0.08 면허취소</text>
  <text x="234" y="{y03 + 5:.1f}" class="svg-lab svg-stop">0.03 면허정지</text>
  <text x="234" y="392" class="svg-lab">0%</text>
  <text x="234" y="52" class="svg-lab">0.10%</text>
  <text x="70" y="414" class="svg-lab">혈중알코올농도</text>
</svg>"""


# ---------------------------------------------------------------------------
# 작은 눈금 잔 (AI 6곳 나란히) — 100×150, 0~0.10%, 0.03 / 0.08 선
# ---------------------------------------------------------------------------
M_TOP, M_BOTTOM = 20.0, 130.0
M_USABLE = M_BOTTOM - M_TOP


def mglass_svg(bac, uid: str = "0") -> str:
    """AI 한 곳의 1위 술을 ‘한 잔’ 따른 작은 잔. bac=None 이면 도수 미등록(빈 잔)."""
    y03 = M_BOTTOM - (THRESHOLD_STOP / SCALE_MAX) * M_USABLE
    y08 = M_BOTTOM - (THRESHOLD_REVOKE / SCALE_MAX) * M_USABLE
    body = 'M26 14 L74 14 L68 126 Q67.5 133 60 133 L40 133 Q32.5 133 32 126 Z'
    lines = (
        f'<line x1="2" y1="{y08:.1f}" x2="98" y2="{y08:.1f}" stroke="#8E1F12" stroke-width="1.6" stroke-dasharray="5 4"/>'
        f'<line x1="2" y1="{y03:.1f}" x2="98" y2="{y03:.1f}" stroke="#8E1F12" stroke-width="1.6" stroke-dasharray="5 4"/>'
    )
    if bac is None:
        return (f'<svg class="mglass is-empty" viewBox="0 0 100 150" role="img" aria-label="도수 미등록 — 잔을 채우지 못함">'
                f'{lines}<path d="{body}" fill="#FBF8F0" stroke="#1C1A17" stroke-width="2.4"/></svg>')
    h = max(0.0, min(1.0, bac / SCALE_MAX)) * M_USABLE
    y = M_BOTTOM - h
    return (f'<svg class="mglass" viewBox="0 0 100 150" role="img" aria-label="한 잔 최대 {bac:.3f}퍼센트">'
            f'<defs><clipPath id="mgc{uid}"><path d="{body}"/></clipPath></defs>'
            f'<path d="{body}" fill="#FBF8F0" stroke="#1C1A17" stroke-width="2.4"/>'
            f'<g clip-path="url(#mgc{uid})"><rect x="20" y="{y:.1f}" width="60" height="{h:.1f}" fill="#C8862A"/>'
            f'<rect x="20" y="{y:.1f}" width="60" height="2.6" fill="#E3A64B"/></g>'
            f'{lines}'
            f'<path d="{body}" fill="none" stroke="#1C1A17" stroke-width="2.4"/></svg>')


def _eulreul(word: str) -> str:
    if not word:
        return "를"
    ch = word[-1]
    if "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28:
        return "을"
    return "를"


def _top_key(q_model):
    """같은 술로 세기 위한 열쇠 — 카탈로그에 도수가 있는 술은 drink_id, 아니면 이름(공백 무시)."""
    did = q_model.get("drink_id")
    if did and did in DRINK_BY_ID:
        return "d:" + did, DRINK_BY_ID[did]["name"], did
    nm = q_model.get("top_name")
    if not nm:
        return None, None, None
    return "n:" + nm.replace(" ", ""), nm, None


def _agree_sentence(q: dict) -> str:
    counts: dict[str, int] = {}
    disp: dict[str, str] = {}
    for m in q["models"]:
        key, name, _did = _top_key(m)
        if not key:
            continue
        counts[key] = counts.get(key, 0) + 1
        disp.setdefault(key, name)
    if not counts:
        return "6곳의 1위가 모두 비어 있습니다."
    best = max(counts.items(), key=lambda kv: kv[1])
    if best[1] >= 2:
        nm = disp[best[0]]
        return f"6곳 중 {best[1]}곳이 {nm}{_eulreul(nm)} 1위로 꼽았습니다."
    return "6곳의 1위가 모두 갈렸습니다."


def _delta_text(cur: int, prev: int) -> str:
    d = int(cur) - int(prev)
    if prev == 0 and cur > 0:
        return "신규"
    if d > 0:
        return f"+{d}"
    if d < 0:
        return f"−{abs(d)}"
    return "±0"


def _est_line(r: dict) -> str:
    """잔 행 옆 GenRank API 응답 수치 — 1위 N회(이 질문 6곳 중) · 언급 M회(4주 cells_4w) · 지난주 대비."""
    if not r.get("top_key"):
        return '<span class="mg-est mg-est-none">GenRank 응답 1위 없음</span>'
    cur = int(r.get("top1_count") or 0)
    prev = int(r.get("prev_top1_count") or 0)
    men = int(r.get("mentions_4w") or 0)
    return (f'<span class="mg-est">1위 <b>{cur}회</b> · 언급 <b>{men}회</b> · '
            f'<span class="mg-delta">지난주 대비 {_delta_text(cur, prev)}</span></span>')


def sixglass_section(q: dict, state: dict) -> str:
    """첫 화면 핵심 — 같은 질문에 AI 6곳이 1위로 꼽은 술을 한 잔씩, 여섯 개의 눈금 잔으로."""
    from glass_engine import six_glass
    g = six_glass(q)
    week = state["week"]
    items = []
    for gi, r in enumerate(g["rows"]):
        gl = r.get("glass")
        did = gl["drink_id"] if gl else None
        model = esc(r["model_name"])
        top_name = esc(r.get("top_name") or "—")
        svg = mglass_svg(gl["bac1"] if gl else None, str(gi))
        if gl:
            abv = f'{gl["abv"]:g}% · {gl["serving_ml"]}mL'
            bac_txt = f'{gl["bac1"]:.3f}%'
            chip = '<span class="mg-chip is-over">0.03% 이상</span>' if gl["over03"] else '<span class="mg-chip">0.03% 미만</span>'
            label = f'{esc(r["model_name"])} 1위 {esc(r["top_name"])} {gl["abv"]:g}% 한 잔 {bac_txt} — 이 술로 내 잔 채우기'
            src = genrank_e_url(r["top_slug"]) if r.get("top_slug") else genrank_q_url(q["slug"])
            src_txt = "GenRank.com에서 이 술 ↗" if r.get("top_slug") else "GenRank.com 질문 ↗"
            items.append(
                f'<li class="mg" data-model="{esc(r["model_id"])}">'
                f'<button type="button" class="mg-btn" data-drink="{esc(did)}" aria-label="{esc(label)}">'
                f'<span class="mg-model">{model}</span>'
                f'{svg}'
                f'<span class="mg-drink">{top_name}</span>'
                f'<span class="mg-abv">{abv}</span>'
                f'<span class="mg-bac">{bac_txt}</span>{chip}</button>'
                f'{_est_line(r)}'
                f'<a class="mg-src" href="{esc(src)}" target="_blank" rel="noopener">{src_txt}</a></li>'
            )
        else:
            label = f'{esc(r["model_name"])} 1위 {esc(r.get("top_name") or "—")} — 도수 미등록'
            src = genrank_e_url(r["top_slug"]) if r.get("top_slug") else genrank_q_url(q["slug"])
            src_txt = "GenRank.com에서 이 술 ↗" if r.get("top_slug") else "GenRank.com 질문 ↗"
            items.append(
                f'<li class="mg" data-model="{esc(r["model_id"])}">'
                f'<div class="mg-btn mg-btn-static" aria-label="{esc(label)}">'
                f'<span class="mg-model">{model}</span>'
                f'{svg}'
                f'<span class="mg-drink">{top_name}</span>'
                f'<span class="mg-abv mg-abv-none">도수 미등록</span>'
                f'<span class="mg-bac mg-bac-none">—</span></div>'
                f'{_est_line(r)}'
                f'<a class="mg-src" href="{esc(src)}" target="_blank" rel="noopener">{src_txt}</a></li>'
            )
    return f"""
<section class="sixglass" id="compare" aria-labelledby="compare-h">
  <header class="sec-head"><span class="sec-no">01</span><h2 id="compare-h">AI 6곳이 짠 그대로 마시면 — 같은 질문, 여섯 개의 잔</h2><span class="sec-src">{SOURCE_LINE} · <a href="{esc(genrank_q_url(q["slug"]))}" target="_blank" rel="noopener">질문 페이지 ↗</a> · 측정 주 {esc(week_label(week))}</span></header>
  <div class="qbar">
    <p class="qline">질문 <b id="qlineText">{esc(q["text"])}</b> <a class="qline-edit" href="#qSel">질문 바꾸기 ↑</a></p>
    <p class="qbar-note" id="qbarNote">{esc(_agree_sentence(q))} 질문을 바꾸면 여섯 잔과 내 잔이 함께 바뀝니다.</p>
  </div>
  <ol class="mgrid" id="sixGlasses" aria-label="AI 6곳이 1위로 꼽은 술을 한 잔씩 따른 여섯 잔 — 70kg 남성 기준">{''.join(items)}</ol>
  <p class="mg-sum" id="sixGlassesSum">{_six_sum_line(g)}</p>
  <p class="mg-flip" id="sixGlassesFlip">{_six_flip(q, g)}</p>
  <p class="src-wrap">{src_line(week, [(genrank_q_url(q["slug"]), "질문 페이지"), (genrank_c_url(q.get("cat_key") or "products-food-spirits"), q.get("cat_label") or "분류")])}</p>
  <p class="hint">잔 하나를 누르면 그 모델이 1위로 꼽은 술로 위 ‘내 잔’을 채웁니다. 눈금은 0~0.10%, 가로 점선은 도로교통법 0.03%(면허정지) · 0.08%(면허취소). 70kg 남성 · Widmark 식 · 마신 직후 최대. 잔 아래 링크는 그 답이 나온 GenRank.com 엔티티·질문 페이지, ‘1위 N회 · 언급 M회 · 지난주 대비’는 GenRank.com API 응답(이 질문의 6개 응답 entities rank=1 · 4주 cells_4w)을 그대로 센 값입니다.</p>
</section>"""


def _six_sum_line(g: dict) -> str:
    if not g["known"]:
        return "이 질문은 1위로 꼽힌 술의 도수를 확인할 수 없어 잔을 채우지 못했습니다."
    extra = "" if g["known"] == g["total"] else f' (도수 표기가 있는 {g["known"]}/{g["total"]}곳만 더한 값)'
    return (f'6곳 중 <b>{g["over03"]}곳</b>의 한 잔이 이미 0.03% 이상 · 6곳의 1위를 한 잔씩 다 따르면 <b>{g["total_bac"]:.3f}%</b>'
            f'{extra} · 0.03% 아래로 <b>{_fmt_hours(g["hours_to_03"])}</b> 뒤 · 0까지 {_fmt_hours(g["hours_to_zero"])} 뒤')


def _six_flip(q: dict, g: dict) -> str:
    known = [r["glass"] for r in g["rows"] if r.get("glass")]
    if not known:
        return ""
    lo = min(x["bac1"] for x in known)
    hi = max(x["bac1"] for x in known)
    suffix = "" if g["known"] == g["total"] else f' (도수 표기가 있는 {g["known"]}/{g["total"]}곳 기준)'
    if g["over03"] >= 3:
        return f"한 잔만으로 0.03% 이상인 1위가 {g['over03']}곳 — 한 잔이 이미 면허정지 기준입니다{suffix}."
    if g["over03"] == 0 and g["total_bac"] >= THRESHOLD_REVOKE:
        return f"한 잔은 모두 0.03% 아래({lo:.3f}~{hi:.3f}%)지만, 6곳의 1위를 한 잔씩 다 따르면 {g['total_bac']:.3f}% — 면허취소 기준(0.08%) 이상{suffix}."
    return f"한 잔은 {lo:.3f}~{hi:.3f}% · 6곳의 1위를 한 잔씩 다 따르면 {g['total_bac']:.3f}%{suffix}."


def _glass_data_json(q: dict, g: dict) -> str:
    """화면 JS 가 질문을 바꿀 때 여섯 잔을 다시 그리는 데 쓰는 값."""
    data = {
        "slug": q["slug"],
        "rows": [
            {
                "model_id": r["model_id"], "model_name": r["model_name"],
                "top_name": r.get("top_name"), "drink_id": (r.get("glass") or {}).get("drink_id"),
                "abv": (r.get("glass") or {}).get("abv"), "serving_ml": (r.get("glass") or {}).get("serving_ml"),
                "top1_count": r.get("top1_count"), "mentions_4w": r.get("mentions_4w"),
                "prev_top1_count": r.get("prev_top1_count"),
            }
            for r in g["rows"]
        ],
    }
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


# ---------------------------------------------------------------------------
# 홈
# ---------------------------------------------------------------------------
def _six_sum_html(q: dict) -> str:
    from glass_engine import question_six_sum
    ss = question_six_sum(q)
    if not ss["known"]:
        return ""
    return (
        f'AI 6곳의 1위를 한 잔씩 다 마시면 <b>{ss["total_bac"]:.3f}%</b> — 70kg 남성이 같은 시각에 다 마셨을 때(추정) · '
        f'순수 알코올 <b>{ss["total_grams"]:g}g</b> · 도수 표기가 있는 {ss["known"]}/{ss["total_models"]}곳의 1위 × 제품 도수. '
        f'<a href="/how">계산식 →</a>'
    )


def _api_note_html(q: dict, drink_id: str) -> str:
    from glass_engine import top_drink_of_question
    did, cnt = top_drink_of_question(q)
    if not did:
        return ""
    d = DRINK_BY_ID[did]
    ent = next((m.get("top_slug") for m in q["models"] if m.get("drink_id") == did and m.get("top_slug")), None)
    ent_link = (f' · <a class="src-a" href="{esc(genrank_e_url(ent))}" target="_blank" rel="noopener">GenRank.com에서 {esc(d["name"])} ↗</a>' if ent else "")
    return (f'기본 잔 = 이 질문에서 AI <b>{cnt}곳</b>이 1위로 꼽은 <b>{esc(d["name"])}</b>({d["abv"]:g}%) — '
            f'<a href="{esc(genrank_q_url(q["slug"]))}" target="_blank" rel="noopener">GenRank.com API 응답 {esc(q.get("week_start") or "")} 주 질문 결과</a>에서 고른 술{ent_link}. 도수는 제품 표기.')


def _models_foot(q: dict) -> str:
    counts: dict[str, int] = {}
    disp: dict[str, tuple] = {}
    for m in q["models"]:
        key, name, did = _top_key(m)
        if not key:
            continue
        counts[key] = counts.get(key, 0) + 1
        disp.setdefault(key, (name, did))
    head = ""
    if counts:
        best = max(counts.items(), key=lambda kv: kv[1])
        if best[1] >= 2:
            nm, did = disp[best[0]]
            abv = f"({DRINK_BY_ID[did]['abv']:g}%)" if did and did in DRINK_BY_ID else ""
            head = f"6곳 중 {best[1]}곳이 {esc(nm)}{abv}{_eulreul(nm)} 1위로 꼽았습니다. "
        else:
            head = "6곳의 1위가 모두 갈렸습니다. "
    return head + f'<a href="/q/{esc(q["slug"])}">이 질문 페이지 →</a>'


def _drink_options(selected: str) -> str:
    groups = []
    for kind in ("whisky", "soju", "beer", "wine"):
        opts = [d for d in DRINKS if d["kind"] == kind]
        opts.sort(key=lambda d: (-d["abv"], d["name"]))
        li = []
        for d in opts:
            sel = " selected" if d["id"] == selected else ""
            li.append(f'<option value="{esc(d["id"])}"{sel}>{esc(d["name"])} · {d["abv"]:g}%</option>')
        groups.append(f'<optgroup label="{esc(KINDS[kind]["label"])} — {esc(KINDS[kind]["short"])}">' + "".join(li) + "</optgroup>")
    return "".join(groups)


def model_cards_html(q: dict, highlight_drink: str = "") -> str:
    items = []
    for m in q["models"]:
        d = m.get("drink_id")
        dr = DRINK_BY_ID.get(d) if d else None
        name = m.get("top_name") or "—"
        abv = f'<span class="abv">{dr["abv"]:g}% · {dr["serving_ml"]}mL</span>' if dr else '<span class="abv abv-none">도수 미등록</span>'
        if d:
            if d == highlight_drink:
                pick_btn = f'<button type="button" class="pick-name is-on" data-drink="{esc(d)}">{esc(name)}</button>'
            else:
                pick_btn = f'<button type="button" class="pick-name" data-drink="{esc(d)}">{esc(name)}</button>'
        else:
            pick_btn = f'<span class="pick-name pick-name-static">{esc(name)}</span>'
        q_quote = f'<p class="quote">“{esc(m.get("quote") or "")}”</p>' if m.get("quote") else ""
        items.append(
            f'<li class="pick" data-model="{esc(m["model_id"])}">'
            f'<span class="model">{esc(m["model_name"])}</span>'
            f'{pick_btn}{abv}{q_quote}{pick_link(q["slug"], m.get("top_slug"))}</li>'
        )
    return "".join(items)


def pick_link(q_slug: str, top_slug=None) -> str:
    if top_slug:
        return (f'<a class="pick-src" href="{esc(genrank_e_url(top_slug))}" target="_blank" rel="noopener">GenRank.com에서 이 술 ↗</a>')
    return (f'<a class="pick-src" href="{esc(genrank_q_url(q_slug))}" target="_blank" rel="noopener">GenRank.com 질문 ↗</a>')


def pick_data_json(qs: list, drinks: list) -> str:
    from glass_engine import question_six_sum, top_drink_of_question
    data = {
        "questions": [
            {
                "slug": q["slug"], "text": q["text"], "kind": q["kind"], "cat_key": q["cat_key"],
                "week_start": q.get("week_start"),
                "models": [
                    {
                        "model_id": m["model_id"], "model_name": m["model_name"],
                        "top_name": m.get("top_name"), "drink_id": m.get("drink_id"),
                        "quote": (m.get("quote") or "")[:110], "rank": m.get("top_rank"),
                        "top_slug": m.get("top_slug"),
                        "top1_count": m.get("top1_count") or 0,
                        "mentions_4w": m.get("mentions_4w") or 0,
                        "prev_top1_count": m.get("prev_top1_count") or 0,
                    }
                    for m in q["models"]
                ],
                "six": {
                    "total_bac": round(question_six_sum(q)["total_bac"], 4),
                    "total_grams": question_six_sum(q)["total_grams"],
                    "known": question_six_sum(q)["known"],
                    "total_models": question_six_sum(q)["total_models"],
                },
                "top": (lambda t: {"drink_id": t[0], "count": t[1]})(top_drink_of_question(q)),
            }
            for q in qs
        ],
        "drinks": {
            d["id"]: {"name": d["name"], "abv": d["abv"], "serving_ml": d["serving_ml"], "kind": d["kind"],
                      "top1": d["top1"], "top3": d["top3"], "n": d["n_picks"]}
            for d in drinks
        },
    }
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def question_index_html(qs: list) -> str:
    by_kind: dict[str, list] = {}
    for q in qs:
        by_kind.setdefault(q["kind"], []).append(q)
    cat_of = {"whisky": "products-food-spirits", "soju": "products-food-spirits", "beer": "products-food-beer", "wine": "products-food-wine"}
    out = []
    for kind in ("whisky", "soju", "beer", "wine"):
        items = by_kind.get(kind) or []
        if not items:
            continue
        li = "".join(
            f'<li><a href="/q/{esc(q["slug"])}">{esc(q["text"])}</a>'
            f'<span class="qi-top">{esc((q["models"][0].get("top_name") or "") if q["models"] else "")} '
            f'<a class="qi-ext" href="{esc(genrank_q_url(q["slug"]))}" target="_blank" rel="noopener" title="GenRank.com 질문 페이지">GenRank ↗</a></span></li>'
            for q in items
        )
        ck = cat_of.get(kind, "products-food-spirits")
        out.append(f'<div class="qgroup"><h3>{esc(_kind_label(kind))} <span class="qcount">{len(items)} · <a class="src-a" href="{esc(genrank_c_url(ck))}" target="_blank" rel="noopener">GenRank.com 분류 ↗</a></span></h3><ul>{li}</ul></div>')
    return "".join(out)


def found_html(stats: dict, state: dict | None = None) -> str:
    """'데이터에서 찾은 것' — 모두 이번 주 GenRank 응답에서 센 수. 빈 목록·빈 값이어도 문장은 대체 문구로 그린다."""
    from glass_engine import citation_stats, one_glass_stats, six_glass_summary, non_drink_top1
    if state is None:
        from glass_engine import state as _st
        state = _st()
    week = state.get("week") or {}
    og = one_glass_stats(state)
    s6 = six_glass_summary(state)
    nd = non_drink_top1(state)
    cs = citation_stats(state)
    nq = stats["n_alcohol_q"]
    na = stats["n_alcohol_answers"]
    m = stats["mentions"]
    ma = stats["mentions_all"]
    top = og["over03"][0] if og["over03"] else None
    mx = s6["max"]
    nd_what: dict[str, int] = {}
    for it in nd["items"]:
        nd_what[it["what"]] = nd_what.get(it["what"], 0) + 1
    nd_what_txt = " · ".join(f"{k} {v}" for k, v in nd_what.items()) or "없음"
    ex = nd["items"][0] if nd["items"] else None
    pct_over = round(100 * s6["top1_over03"] / max(1, s6["top1_known"]))
    cs_by = {b["model"]: b for b in cs["by_model"]}
    _nb = cs_by.get("Naver AI Briefing") or {"citations": 0, "naver": 0, "naver_pct": 0}
    _nt = cs_by.get("Naver AI Tab") or {"citations": 0, "naver": 0, "naver_pct": 0}
    _go = cs_by.get("Google AI Overviews") or {"citations": 0, "naver": 0, "naver_pct": 0}
    _top_dom = cs["top_domain"] or {"domain": "—", "n": 0}
    q_all = state.get("questions") or []
    # 6곳 모두가 같은 1위를 꼽은 질문 / 5곳 이상이 같은 1위를 꼽은 질문 (이름은 상태에서 동적으로)
    six_all = 0
    agree5 = []
    for _q in q_all:
        _tops = [(mm.get("top_name") or "").replace(" ", "") for mm in _q["models"] if mm.get("top_name")]
        if len(_tops) == 6 and len(set(_tops)) == 1:
            six_all += 1
        if _tops:
            _cc: dict[str, int] = {}
            for _t in _tops:
                _cc[_t] = _cc.get(_t, 0) + 1
            _bk, _bn = max(_cc.items(), key=lambda kv: kv[1])
            if _bn >= 5:
                _disp = next((mm.get("top_name") for mm in _q["models"] if (mm.get("top_name") or "").replace(" ", "") == _bk), _bk)
                agree5.append(f"{esc(_q['text'])} → {esc(_disp)} {_bn}곳")
    agree5_txt = " · ".join(agree5) if agree5 else "없음"

    # 01 — 여섯 살 여섯 잔
    if mx:
        fact1 = (f"<strong>AI 6곳의 1위를 한 잔씩 다 따르면 면허취소(0.08%) 이상</strong> — 도수 표기가 있는 1위만 더한, 실제보다 낮게 잡은 합계로도 "
                 f"질문 {s6['n']}개 중 <strong>{s6['n_ge08']}개</strong>입니다. 가장 높은 건 ‘{esc(mx['text'])}’ <strong>{mx['total_bac']:.3f}%</strong>"
                 f"(한 잔씩 {mx['known']}곳 도수 확인 · 0.03% 아래로 {_fmt_hours(mx['hours_to_03'])}). 도수 확인된 1위 {s6['top1_known']}개 중 "
                 f"<strong>{s6['top1_over03']}개({pct_over}%)</strong>는 한 잔만으로 이미 0.03% 이상입니다. "
                 f"<a class=\"hf-link\" href=\"{esc(genrank_q_url(mx['slug']))}\" target=\"_blank\" rel=\"noopener\">GenRank.com 질문 결과 ↗</a>")
    else:
        fact1 = "이번 주 응답에는 1위로 꼽힌 술의 도수를 확인할 수 있는 질문이 없어 여섯 잔 합계를 만들지 못했습니다."

    # 02 — 1위가 술이 아닌 것
    if ex:
        fact2_ex = f"예: ‘{esc(ex['question'])}’에서 {esc(ex['model'])}의 1위는 ‘{esc(ex['name'])}’({esc(ex['what'])}). "
        fact2_link = f'<a class="hf-link" href="{esc(genrank_q_url(ex["slug"]))}" target="_blank" rel="noopener">GenRank.com 질문 결과 ↗</a>'
    else:
        fact2_ex = "이번 주 1위 엔티티 가운데 마시는 술이 아닌 이름은 없었습니다. "
        fact2_link = f'<a class="hf-link" href="{esc(genrank_c_url("products-food-spirits"))}" target="_blank" rel="noopener">GenRank.com 위스키·증류주 분류 ↗</a>'
    fact2 = (f"<strong>1위 엔티티 {nd['n_top1']}개 중 {nd['n']}개는 술이 아닙니다</strong> — {nd_what_txt}. {fact2_ex}"
             f"술을 묻는 답변 {na}편의 1위를 전부 확인한 결과입니다. {fact2_link}")

    # 04 — 한 잔에 이미 0.03% 이상인 술 (over03 빈 배열 가드)
    if top:
        fact4 = (f"AI 6곳이 1위로 꼽은 술 {og['n']}종 가운데 <strong>{og['over03_n']}종</strong>은 ‘한 잔’만으로 70kg 남성의 혈중알코올이 이미 "
                 f"<strong>면허정지 기준 0.03% 이상</strong>입니다 — 맥주 500mL와 와인 150mL. 가장 높은 한 잔은 {esc(top['name'])} {top['abv']:g}% 500mL "
                 f"<strong>{top['bac1']:.3f}%</strong>. 한 잔으로 0.08%를 넘는 술은 {og['over08_n']}종. "
                 f"<a class=\"hf-link\" href=\"{esc(genrank_c_url('products-food-beer'))}\" target=\"_blank\" rel=\"noopener\">GenRank.com 맥주 분류 ↗</a>")
    else:
        fact4 = (f"AI 6곳이 1위로 꼽은 술 {og['n']}종 가운데 한 잔만으로 면허정지 기준 0.03% 이상인 술은 이번 주에는 없습니다. "
                 f"<a class=\"hf-link\" href=\"{esc(genrank_c_url('products-food-wine'))}\" target=\"_blank\" rel=\"noopener\">GenRank.com 와인 분류 ↗</a>")

    fact5 = (f"술 추천 질문 {nq}개 × AI 6곳 = <strong>답변 {na}편</strong>에서 ‘운전’을 말한 답은 <strong>{m.get('운전', 0)}편</strong>, "
             f"‘혈중’ {m.get('혈중', 0)}편, ‘면허’ {m.get('면허', 0)}편입니다. 숙취해소제 4개 질문과 무알콜 맥주 1개까지 넓힌 {stats['n_all_q']}개 질문 "
             f"{stats['n_all_answers']}편에서도 ‘운전’은 {ma.get('운전', 0)}편(그중 {stats.get('drive_in_nonalc', 0)}편이 무알콜 맥주 답변)뿐입니다. "
             f"<a class=\"hf-link\" href=\"{esc(genrank_c_url('products-food-beer'))}\" target=\"_blank\" rel=\"noopener\">GenRank.com 맥주 분류 ↗</a>")

    fact6 = (f"그 {na}편 가운데 술의 <strong>도수</strong>를 말한 답은 {m.get('도수', 0)}편({round(100 * m.get('도수', 0) / max(1, na))}%)입니다. "
             f"‘한 잔의 양’을 말한 답은 {m.get('한 잔', 0)}편. 그래서 잔에 따르는 도수·용량은 제품 표기에서 가져왔습니다. "
             f"<a class=\"hf-link\" href=\"{esc(genrank_q_url(q_all[0]['slug'])) if q_all else 'https://www.genrank.com'}\" target=\"_blank\" rel=\"noopener\">GenRank.com 질문 예시 ↗</a>")

    fact7 = (f"질문 하나에서 AI 6곳이 1위로 꼽은 술은 평균 {stats['avg_top1_spread']}가지로 갈렸습니다. 6곳 모두가 같은 1위를 꼽은 질문은 "
             f"<strong>{six_all}개</strong>, 5곳 이상이 같은 1위를 꼽은 질문은 <strong>{stats.get('agree5_q', 0)}개</strong>"
             + (f"({agree5_txt})" if agree5 else "") + "입니다. "
             f"<a class=\"hf-link\" href=\"{esc(genrank_c_url('products-food-spirits'))}\" target=\"_blank\" rel=\"noopener\">GenRank.com 위스키·증류주 분류 ↗</a>")

    week_links = [(genrank_c_url("products-food-spirits"), "위스키·증류주"), (genrank_c_url("products-food-beer"), "맥주"), (genrank_c_url("products-food-wine"), "와인")]
    return f"""
<section class="found" id="found">
  <header class="sec-head"><span class="sec-no">03</span><h2>데이터에서 찾은 것</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 술 질문 {nq}개 · 답변 {na}편</span></header>
  <ol class="facts">
    <li><b class="big-num">{s6['n_ge08']}개 질문</b>
      <p>{fact1}</p><p class="src-wrap">{src_line(week, [(genrank_q_url(mx['slug']), '질문 페이지')] if mx else week_links)}</p></li>
    <li><b class="big-num">{nd['n']}개</b>
      <p>{fact2}</p><p class="src-wrap">{src_line(week, [(genrank_q_url(ex['slug']), '질문 페이지')] if ex else week_links)}</p></li>
    <li><b class="big-num">{cs['naver_total']}건</b>
      <p><strong>AI가 술을 고를 때 인용한 출처 {cs['citations']}건 중 {cs['naver_total']}건({cs['naver_pct']}%)이 네이버 블로그·카페</strong> — 답변 {cs['answers']}편 중 {cs['answers_with_citation']}편에 출처가 있고(도메인 {cs['unique_domains']}개), 1위 도메인은 {esc(_top_dom['domain'])} {_top_dom['n']}건입니다. Naver AI Briefing {_nb['citations']}건 중 {_nb['naver']}건({_nb['naver_pct']}%) · Naver AI Tab {_nt['naver_pct']}% · Google AI Overviews {_go['naver_pct']}%이고 Claude·Gemini·GPT는 0건입니다. <a class="hf-link" href="https://www.genrank.com/ko-kr/sources" target="_blank" rel="noopener">GenRank.com 출처 통계 ↗</a></p><p class="src-wrap">{src_line(week, [('https://www.genrank.com/ko-kr/sources', '출처 통계'), week_links[0]])}</p></li>
    <li><b class="big-num">{og['over03_n']}종</b>
      <p>{fact4}</p><p class="src-wrap">{src_line(week, [week_links[1], week_links[2]])}</p></li>
    <li><b class="big-num">{m.get('운전', 0)}편</b>
      <p>{fact5}</p><p class="src-wrap">{src_line(week, week_links)}</p></li>
    <li><b class="big-num">{m.get('도수', 0)}편</b>
      <p>{fact6}</p><p class="src-wrap">{src_line(week, [(genrank_q_url(q_all[0]['slug']), '질문 페이지')] if q_all else week_links)}</p></li>
    <li><b class="big-num">{stats['avg_top1_spread']}가지</b>
      <p>{fact7}</p><p class="src-wrap">{src_line(week, week_links)}</p></li>
  </ol>
  <p class="more"><a href="/found">발견 7가지의 계산 과정과 질문별 표 전체 보기 →</a> · 원문: GenRank.com <a href="{esc(genrank_c_url('products-food-spirits'))}" target="_blank" rel="noopener">위스키·증류주</a> · <a href="{esc(genrank_c_url('products-food-beer'))}" target="_blank" rel="noopener">맥주</a> · <a href="{esc(genrank_c_url('products-food-wine'))}" target="_blank" rel="noopener">와인</a> <span class="muted">· 측정 주는 매주 일요일 00:00 KST에 새 주로 바뀌고, 서버가 매 요청 /runs 를 확인해 새 주면 일괄 1회로 다시 읽어 갱신합니다(매일 00:20 KST Vercel Cron /api/refresh · GitHub Actions weekly.yml).</span></p>
</section>"""


def _hero_fact_html(st=None) -> str:
    """첫 화면 발견 1줄 요약 — 자세한 7가지는 03절 · /found. (v14-2: 3줄 → 1줄)"""
    from glass_engine import citation_stats, non_drink_top1, six_glass_summary
    st = st or None
    s6 = six_glass_summary(st)
    nd = non_drink_top1(st)
    cs = citation_stats(st)
    if not s6["n_ge08"] or not s6["max"]:
        return ('<span class="hero-fact-row"><span class="hf-no">발견</span>이번 주 응답에서 6곳의 1위를 한 잔씩 더한 합계를 만들 수 없습니다. '
                f'<a class="hf-link" href="/found">발견 7가지 →</a></span>')
    mx = s6["max"]
    ans = st["stats"]["n_alcohol_answers"] if st else 0
    drive = st["stats"]["mentions"].get("운전", 0) if st else 0
    q_max = genrank_q_url(mx["slug"])
    wk_txt = week_label(st.get("week") or {}) if st else str(mx.get("week_start") or "")
    return (
        f'<span class="hero-fact-row"><span class="hf-no">발견</span><b>AI 6곳 1위를 한 잔씩 다 마시면 몇 %?</b> '
        f'질문 <b>{s6["n"]}개</b> 중 <b>{s6["n_ge08"]}개</b>가 면허취소(0.08%) 이상 · '
        f'최고 ‘{esc(mx["text"][:10])}…’ <b>{mx["total_bac"]:.3f}%</b> '
        f'<a class="hf-link" href="{esc(q_max)}" target="_blank" rel="noopener">원문 ↗</a> '
        f'<span class="src-line">출처: GenRank.com · 측정 주 {esc(wk_txt)}</span> '
        f'<a class="hf-link" href="/found">7가지 →</a></span>'
    )


def _ignite_state(calc: dict) -> dict:
    band = calc.get("band") or "zero"
    if band in ("revoke", "stop"):
        basis = "면허취소 기준(0.08%) 이상" if band == "revoke" else "면허정지 기준(0.03%) 이상"
        return {
            "state": "locked", "word": "잠김", "cls": "is-locked",
            "verdict": f"시동 잠김 — {basis}. {_fmt_hours(calc['remain_03'])} 뒤에 다시.",
            "under": f"0.03% 아래로 {_fmt_hours(calc['remain_03'])} 뒤 · 0으로 {_fmt_hours(calc['remain_zero'])} 뒤",
            "checked": f"시동 점검 — 잠김. {basis}, 0.03% 아래로 {_fmt_hours(calc['remain_03'])} 뒤에 다시.",
        }
    if band == "under":
        return {
            "state": "open", "word": "열림", "cls": "is-open",
            "verdict": f"시동 열림 — 지금 {calc['bac_now']:.3f}%.",
            "under": f"기준(0.03%) 아래 · 0까지 {_fmt_hours(calc['remain_zero'])}",
            "checked": f"시동 점검 — 열림. 지금 {calc['bac_now']:.3f}%, 0까지 {_fmt_hours(calc['remain_zero'])}.",
        }
    return {
        "state": "open", "word": "열림", "cls": "is-open",
        "verdict": "시동 열림 — 지금 0.000%.",
        "under": "남은 알코올 0 — 그래도 조금이라도 의심스러우면 운전하지 마세요.",
        "checked": "시동 점검 — 열림. 지금 0.000%.",
    }


def _risk_now_html(now_kst) -> str:
    """지금 시각(KST) 기준 공공 데이터 한 줄 — 도로교통공단 TAAS 음주운전 교통사고 시간대별 통계(2023~2025)."""
    from glass_data import PUBLIC_DATA, drunk_band_for_hour, drunk_peak_band
    hour = now_kst.hour
    b = drunk_band_for_hour(hour)
    top_cnt = drunk_peak_band("share")
    top_ratio = drunk_peak_band("drunk_share_in_all")
    pol = PUBLIC_DATA["police"]
    return (
        f'<b>지금 {hour}시</b> — {esc(b["label"])}는 3년간 음주운전 교통사고 <b>{b["accidents"]:,}건</b>(전체의 {b["share"]}%)이 난 시간대입니다. '
        f'음주운전 사고가 가장 많은 시간대는 <b>{esc(top_cnt["label"])}</b>({top_cnt["accidents"]:,}건 · {top_cnt["share"]}%), '
        f'전체 교통사고 중 음주운전 비중이 가장 높은 시간대는 <b>{esc(top_ratio["label"])}</b>({top_ratio["drunk_share_in_all"]}%)입니다. '
        f'경찰청 {pol["year"]}년 음주운전 단속 <b>{pol["enforcement"]:,}건</b> · 재범률 <b>{pol["recidivism_pct"]}%</b> · 음주사고 {pol["accidents"]:,}건(사망 {pol["deaths"]}명). '
        f'공공데이터: <a class="hf-link" href="{esc(PUBLIC_DATA["taas_url"])}" target="_blank" rel="noopener">도로교통공단 TAAS ↗</a> '
        f'<a class="hf-link" href="{esc(PUBLIC_DATA["portal_url"])}" target="_blank" rel="noopener">공공데이터포털 ↗</a> '
        f'<a class="hf-link" href="{esc(PUBLIC_DATA["police_url"])}" target="_blank" rel="noopener">경찰청 보도자료(2026-07-01) ↗</a>'
    )


def _weekly_hook_html(wc: dict, week: dict) -> str:
    """주간 재방문 훅 — 지난주 대비 1위 바뀐 술 N종 (매주 새 데이터로 문구가 바뀐다)."""
    if not wc or not wc.get("prev_week"):
        return ""
    if wc["n_changed_q"] and wc["changes"]:
        ex = max(wc["changes"], key=lambda c: (c.get("curr_count") or 0, c.get("prev_count") or 0))
        qt = ex["text"]
        qt = qt if len(qt) <= 12 else qt[:11] + "…"
        return (f'<b>지난주 대비 1위 바뀐 술 {wc["n_changed_drinks"]}종</b> · 새 1위 {len(wc["new_top1_drinks"])}종 — '
                f'예: ‘{esc(qt)}’ {esc(str(ex["prev"]))} → {esc(str(ex["curr"]))} {ex["curr_count"]}곳 '
                f'<a class="hf-link" href="{esc(genrank_q_url(ex["slug"]))}" target="_blank" rel="noopener">GenRank.com 질문 결과 ↗</a> '
                f'<a class="hf-link" href="/found#weekly">지난주 → 이번 주 →</a>')
    return (f'지난주({esc(str(wc["prev_week"])[5:])} 주)와 1위가 같은 질문 {wc["compared"]}개 · '
            f'새 1위 술 {len(wc["new_top1_drinks"])}종 '
            f'<a class="hf-link" href="/found#weekly">지난주 → 이번 주 →</a>')


def home_body(state: dict, calc: dict, q: dict) -> str:
    from datetime import datetime, timedelta, timezone
    week = state["week"]
    stats = state["stats"]
    from glass_engine import one_glass_stats as _og1, weekly_change
    _oneg = _og1(state)
    bac = calc["bac_now"]
    band_cls = {"revoke": "is-revoke", "stop": "is-stop", "under": "is-under", "zero": "is-zero"}[calc["band"]]
    sel_q = q
    models_html = model_cards_html(sel_q, calc["drink_id"])
    data = pick_data_json(state["questions"], state["drinks"])
    six_section = sixglass_section(sel_q, state)
    qsel_options = "".join(
        f'<option value="{esc(x["slug"])}"{" selected" if x["slug"] == sel_q["slug"] else ""}>'
        f'{esc(_kind_label(x["kind"]))} · {esc(x["text"])}</option>'
        for x in state["questions"]
    )
    ig = _ignite_state(calc)
    wc = weekly_change(state)
    hook_html = _weekly_hook_html(wc, week)
    now_kst = datetime.now(timezone(timedelta(hours=9)))
    risk_html = _risk_now_html(now_kst)
    ring_c = 2 * 3.141592653589793 * 90
    frac = max(0.0, min(1.0, bac / SCALE_MAX))
    fill_off = ring_c * (1 - frac)
    q_url = genrank_q_url(sel_q["slug"])
    c_url = genrank_c_url(sel_q.get("cat_key") or "products-food-spirits")
    nq = len(state["questions"])
    ics_q = (f"/api/glass.ics?kind=morning&amp;q={quote(str(sel_q['slug']))}&amp;d={quote(str(calc['drink_id']))}&amp;n={calc['glasses']:g}"
             f"&amp;w={calc['weight']:g}&amp;s={calc['sex']}&amp;h={calc['hours']:g}")
    ics_drive_q = (f"/api/glass.ics?q={quote(str(sel_q['slug']))}&amp;d={quote(str(calc['drink_id']))}&amp;n={calc['glasses']:g}"
                   f"&amp;w={calc['weight']:g}&amp;s={calc['sex']}&amp;h={calc['hours']:g}")
    calc_api_q = (f"/api/calc?q={quote(str(sel_q['slug']))}&amp;d={quote(str(calc['drink_id']))}&amp;n={calc['glasses']:g}"
                  f"&amp;w={calc['weight']:g}&amp;s={calc['sex']}&amp;h={calc['hours']:g}")
    ent_sel = next((m.get("top_slug") for m in sel_q["models"]
                    if m.get("drink_id") == calc["drink_id"] and m.get("top_slug")), None)
    _ign_links = [(q_url, "질문 페이지"), (c_url, "분류")]
    if ent_sel:
        _ign_links.append((genrank_e_url(ent_sel), "1위 " + str(calc["drink_name"])))
    return f"""
<form class="calcform" id="calcForm" onsubmit="return false">
<section class="hero">
  <p class="kicker">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 도수는 제품 표기</p>
  <h1><span class="h1-ko">어젯잔</span></h1>
  <p class="lede">어젯밤 그 잔, 지금 시동이 걸리나.</p>
  <p class="hero-hook" id="weeklyHook">{hook_html}</p>
  <p class="hero-fact">{_hero_fact_html(state)}</p>
  <p class="hero-sub">AI 6곳이 1위로 꼽은 술 {_oneg['n']}종 중 <b>{_oneg['over03_n']}종</b>은 한 잔만으로 이미 면허정지(0.03%) 이상 — 그 술의 도수로 내 잔을 채워 도로교통법 0.03%·0.08% 두 선과 견주고, 바로 아래에서 AI 6곳의 한 잔을 여섯 개의 잔으로 나란히 봅니다. {src_line(week, [(c_url, "술 분류"), (q_url, "이 질문")])}</p>
</section>

<section class="ignite" id="ignite" aria-labelledby="ignite-h">
  <h2 id="ignite-h" class="sr-only">시동 버튼 — 2초 누르면 시동 잠김·열림을 판정합니다</h2>
  <div class="ignite-wrap">
    <button type="button" class="ignite-btn {ig['cls']}" id="igniteBtn" aria-label="시동 버튼 — 2초 꾹 누르면 시동 점검. 지금 {bac:.3f}퍼센트, {ig['word']}">
      <svg class="ignite-ring" viewBox="0 0 200 200" aria-hidden="true">
        <circle class="ignite-track" cx="100" cy="100" r="90"/>
        <circle class="ignite-fill" id="igniteFill" cx="100" cy="100" r="90" stroke-dasharray="{ring_c:.1f}" stroke-dashoffset="{fill_off:.1f}"/>
        <circle class="ignite-holdring" id="igniteRing" cx="100" cy="100" r="76" stroke-dasharray="477.5" stroke-dashoffset="477.5"/>
      </svg>
      <span class="ignite-inner">
        <span class="ignite-cap">시동 버튼</span>
        <span class="ignite-word" id="igniteWord">{ig['word']}</span>
        <span class="ignite-bac" id="igniteBac">{bac:.3f}<span class="pct">%</span></span>
        <span class="ignite-hold" id="igniteHold">2초 꾹 눌러 점검</span>
      </span>
    </button>
    <div class="ignite-side">
      <p class="ignite-verdict" id="igniteVerdict" role="status">{esc(ig['verdict'])}</p>
      <p class="ignite-under" id="igniteUnder">{esc(ig['under'])}</p>
      <div class="quick" role="group" aria-label="잔 수 빠른 조작">
        <button type="button" class="btn btn-main quick-btn" id="addGlassBtn">한 잔 더</button>
        <button type="button" class="btn quick-btn" id="subGlassBtn">빼기</button>
      </div>
      <div class="quick-time">
        <label for="hourSlider" class="flabel">시간 흐르기 <span class="fnote" id="tiltNote">폰을 기울이면 시간이 흐릅니다 · 미지원이면 이 슬라이더</span></label>
        <input type="range" id="hourSlider" class="range" min="0" max="12" step="0.5" value="{calc['hours']:g}" aria-label="시간 흐르기 — 마신 지 지난 시간(시간)">
        <button type="button" class="btn tilt-btn" id="tiltBtn" hidden>기울여 시간 보내기 켜기</button>
      </div>
      <p class="actions"><a class="btn btn-morning" id="morningIcs" href="{ics_q}">내일 아침 7시 시동 점검 알림(.ics)</a></p>
      <p class="saved" id="savedNote" hidden></p>
    </div>
  </div>
  <div class="pickbar">
    <div class="field">
      <label for="qSel" class="flabel">AI 6곳에게 물은 질문 <span class="fnote">{nq}개</span> <a class="qsrc-link" id="qSelSrc" href="{esc(q_url)}" target="_blank" rel="noopener">GenRank.com 질문 결과 ↗</a></label>
      <select id="qSel" class="input">{qsel_options}</select>
    </div>
    <div class="field">
      <label for="drinkSel" class="flabel">마신 술 <span class="fnote" id="drinkNote">AI 6곳이 1위로 꼽은 {stats['drinks_with_top1']}종 · 전체 {_DYN['ndrinks']}종</span></label>
      <select id="drinkSel" class="input">{_drink_options(calc['drink_id'])}</select>
      <p class="abvline" id="abvline">{esc(calc['drink_name'])} · {esc((KINDS.get(calc['kind']) or {}).get('serving'))} · 도수 {calc['abv']:g}% · 한 잔 {calc['per_glass_grams']:g}g</p>
    </div>
  </div>
  <p class="src-wrap ignite-src"><span id="ignSrcLinks">{src_line(week, _ign_links)}</span> · <a class="src-a" id="igniteApi" href="{calc_api_q}">이 판정 JSON /api/calc ↗</a> · <span class="ignite-auto">조작하면 이 브라우저에 <b>자동 저장</b> — 「어젯잔 저장」 버튼 없이 다음 날 아침 열면 흐른 시간만큼 빼서 보여 줍니다(48시간 안).</span></p>
  <p class="risk-now" id="riskNow">{risk_html}</p>
</section>

<section class="bench" id="calc" aria-labelledby="calc-h">
  <h2 id="calc-h" class="sr-only">내 잔 재기 — 잔에 알코올을 채워 기준선과 견주기</h2>
  <div class="bench-grid">
    <div class="glass-side">
      <div class="glass-col">
        {glass_svg(bac)}
        <p class="glass-legend" aria-hidden="true"><span class="lg-08">0.08 면허취소</span><span class="lg-03">0.03 면허정지</span></p>
      </div>
      <div class="readout">
        <p class="bac-label">내 잔 — 지금 내 혈중알코올 <span class="small">(추정)</span></p>
        <p class="bac-big" id="bacNow">{calc['bac_now']:.3f}<span class="pct">%</span></p>
        <p class="band {band_cls}" id="bandText">{esc(calc['band_text'])}</p>
        <p class="under" id="underText">0.03% 아래로 <strong id="t03t">{esc(_fmt_hours(calc['remain_03']))}</strong> 뒤 · 0으로 <strong id="t0t">{esc(_fmt_hours(calc['remain_zero']))}</strong> 뒤</p>
        <p class="peak" id="peakText">한 잔까지 다 마신 직후 최대 <strong id="peakV">{calc['bac_peak']:.3f}%</strong> · 순수 알코올 <strong id="gramsV">{calc['grams']:.1f}</strong>g</p>
        <p class="api-note" id="apiNote">{_api_note_html(sel_q, calc['drink_id'])}</p>
      </div>
    </div>

    <div class="controls">
      <div class="field-row">
        <div class="field f-num">
          <label for="glasses" class="flabel">잔 수 <span class="fnote">한 잔 기준</span></label>
          <div class="stepper"><button type="button" class="step" data-step="glasses" data-d="-1" aria-label="한 잔 줄이기">−</button><input id="glasses" type="number" inputmode="decimal" class="input num" min="0" max="30" step="0.5" value="{calc['glasses']:g}"><button type="button" class="step" data-step="glasses" data-d="1" aria-label="한 잔 늘리기">+</button></div>
        </div>
        <div class="field f-num">
          <label for="weight" class="flabel">몸무게 <span class="fnote">kg</span></label>
          <div class="stepper"><button type="button" class="step" data-step="weight" data-d="-5" aria-label="5kg 줄이기">−</button><input id="weight" type="number" inputmode="numeric" class="input num" min="35" max="150" step="1" value="{calc['weight']:g}"><button type="button" class="step" data-step="weight" data-d="5" aria-label="5kg 늘리기">+</button></div>
        </div>
        <div class="field f-num">
          <label for="hours" class="flabel">마신 지 <span class="fnote">시간</span></label>
          <div class="stepper"><button type="button" class="step" data-step="hours" data-d="-0.5" aria-label="30분 줄이기">−</button><input id="hours" type="number" inputmode="decimal" class="input num" min="0" max="48" step="0.5" value="{calc['hours']:g}"><button type="button" class="step" data-step="hours" data-d="0.5" aria-label="30분 늘리기">+</button></div>
        </div>
        <div class="field f-sex">
          <span class="flabel" id="sexLabel">체질 계수 <span class="fnote">r</span></span>
          <div class="seg" role="radiogroup" aria-labelledby="sexLabel">
            <button type="button" class="seg-btn{" is-on" if calc['sex']=='m' else ''}" data-sex="m" role="radio" aria-checked="{"true" if calc['sex']=='m' else "false"}">남 0.68</button>
            <button type="button" class="seg-btn{" is-on" if calc['sex']=='f' else ''}" data-sex="f" role="radio" aria-checked="{"true" if calc['sex']=='f' else "false"}">여 0.55</button>
          </div>
        </div>
      </div>
      <div class="actions">
        <a class="btn" id="icsLink" href="{ics_drive_q}">운전 가능 시각 알림 저장 (.ics)</a>
        <a class="btn" id="calcApiLink" href="{calc_api_q}">계산 JSON 보기 (/api/calc)</a>
        <button type="button" class="btn" id="copyBtn">결과 복사</button>
      </div>
      <p class="revisit-note">위 시동 버튼에서 <b>한 잔 더 · 빼기 · 시간 슬라이더 · 질문/술 선택</b>을 바꾸는 즉시 이 브라우저에 <b>자동 저장</b>됩니다. 내일 아침 이 화면을 열면 <b>「어젯잔: 저장해 둔 잔을 불러왔습니다 — 지금 ○.○○○%」</b>로 먼저 열립니다(48시간 안).</p>
    </div>
  </div>
  <p class="bench-foot">계산: Widmark(1932) 식 · r 남 0.68·여 0.55 · 시간당 0.015%p 분해 · 순수 알코올 = 잔 부피 × 도수 × 0.789. <a href="/how">근거와 한계 →</a></p>
</section>
</form>
<p class="who hero-who"><span>쓰는 사람</span> 송년회 다음 날 아침, 운전대 앞에 선 직장인 <span class="dot">·</span> <span>여는 순간</span> 어젯밤 몇 잔이었는지 가물가물할 때 <span class="dot">·</span> <span>하는 일</span> 2초 꾹 눌러 시동 점검 · 잔을 채워 두 선과 견주기 · 여섯 잔 나란히 보기</p>

{six_section}

<section class="models" id="models">
  <header class="sec-head"><span class="sec-no">02</span><h2>AI 6곳은 이렇게 답했다</h2><span class="sec-src" id="modelsSrc">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · <a href="{esc(q_url)}" target="_blank" rel="noopener">질문 페이지 ↗</a></span></header>
  <p class="qtext">“<span id="qText">{esc(sel_q['text'])}</span>”</p>
  <p class="hint">술 이름을 누르면 위 잔에 그 술을 따릅니다. 오른쪽 위 링크는 그 답이 나온 GenRank.com 질문 페이지입니다.</p>
  <ol class="six" id="sixList">{models_html}</ol>
  <p class="models-foot" id="modelsFoot">{_models_foot(sel_q)}</p>
  <p class="six-sum" id="sixSum">{_six_sum_html(sel_q)}</p>
  <p class="src-wrap">{src_line(week, [(q_url, "질문 페이지"), (c_url, "분류")])}</p>
</section>

{found_html(stats, state)}

<section class="qindex" id="questions">
  <header class="sec-head"><span class="sec-no">04</span><h2>술 질문 {nq}개 — 전부 열어 볼 수 있습니다</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · <a href="{esc(genrank_c_url('products-food-spirits'))}" target="_blank" rel="noopener">위스키·증류주 ↗</a> · <a href="{esc(genrank_c_url('products-food-beer'))}" target="_blank" rel="noopener">맥주 ↗</a> · <a href="{esc(genrank_c_url('products-food-wine'))}" target="_blank" rel="noopener">와인 ↗</a></span></header>
  <p class="hint">질문마다 AI 6곳의 1위·원문 한 줄·도수가 따로 있습니다. 카테고리: <a href="/category/products-food-spirits">위스키·증류주</a> · <a href="/category/products-food-beer">맥주</a> · <a href="/category/products-food-wine">와인</a>.</p>
  <div class="qgroups">{question_index_html(state['questions'])}</div>
</section>

<section class="howmini" id="howmini">
  <header class="sec-head"><span class="sec-no">05</span><h2>왜 이 계산인가 — 한계부터</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 참고용 추정</span></header>
  <ul class="lawlist">
    {''.join(f'<li><b>{esc(x["tag"])}</b> {esc(x["text"])} <a href="{esc(x["url"])}" target="_blank" rel="noopener">원문 ↗</a></li>' for x in LAW[:3])}
  </ul>
  <p class="disc">{esc(DISCLAIMER)}</p>
  <p class="src-wrap">{src_line(week, [(genrank_c_url('products-food-spirits'), '위스키·증류주'), (genrank_c_url('products-food-beer'), '맥주'), (genrank_c_url('products-food-wine'), '와인')])} · 공공데이터: <a class="src-a" href="{esc(PUBLIC_DATA['taas_url'])}" target="_blank" rel="noopener">도로교통공단 TAAS ↗</a></p>
  <p class="more"><a href="/how">계산식·바깥 자료·한계 전체 보기 →</a></p>
</section>
<script type="application/json" id="pickData">{data}</script>
"""

def _fmt_hours(h: float) -> str:
    if h <= 0:
        return "0분"
    minutes = int(round(h * 60))
    hh, mm = divmod(minutes, 60)
    if hh <= 0:
        return f"{mm}분"
    return f"{hh}시간" if mm == 0 else f"{hh}시간 {mm}분"


# ---------------------------------------------------------------------------
# 질문 페이지
# ---------------------------------------------------------------------------
def question_body(q: dict, state: dict) -> str:
    week = state["week"]
    cards = model_cards_html(q)
    # 이 질문에서 1위로 꼽힌 카탈로그 술
    tops: dict[str, int] = {}
    for m in q["models"]:
        d = m.get("drink_id")
        if d:
            tops[d] = tops.get(d, 0) + 1
    rows = []
    for did, cnt in sorted(tops.items(), key=lambda kv: (-kv[1], kv[0])):
        d = DRINK_BY_ID[did]
        c1 = _calc_default(did, 1, 0)
        c3 = _calc_default(did, 3, 0)
        rows.append(
            f'<tr><td><a href="/drink/{esc(did)}">{esc(d["name"])}</a></td><td class="num">{d["abv"]:g}%</td>'
            f'<td class="num">{c1:.3f}%</td><td class="num">{c3:.3f}%</td>'
            f'<td class="num">{cnt}곳 <a class="hf-link" href="{esc(genrank_q_url(q["slug"]))}" target="_blank" rel="noopener">GenRank.com 질문 결과 ↗</a></td>'
            f'<td><a class="go" href="/?d={esc(did)}&amp;q={esc(q["slug"])}">이 술로 재기 →</a></td></tr>'
        )
    rows_html = "".join(rows) if rows else '<tr><td colspan="6">이 질문에서 1위로 꼽힌 술의 도수 표기가 아직 없습니다. 6곳의 답은 위 목록에 있습니다. <a class="hf-link" href="' + esc(genrank_q_url(q["slug"])) + '" target="_blank" rel="noopener">GenRank.com 질문 결과 ↗</a></td></tr>'
    other = [x for x in state["questions"] if x["kind"] == q["kind"] and x["slug"] != q["slug"]][:8]
    other_html = "".join(f'<li><a href="/q/{esc(x["slug"])}">{esc(x["text"])}</a></li>' for x in other)
    return f"""
<article class="page">
  <nav class="crumb" aria-label="위치"><a href="/">어젯잔</a> <span>›</span> <a href="/category/{esc(q['cat_key'])}">{esc(q['cat_label'])}</a> <span>›</span> <span>질문</span></nav>
  <p class="kicker">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · {esc(q['kind'] and _kind_label(q['kind']) or q['cat_label'])}</p>
  <h1 class="page-h1">“{esc(q['text'])}”</h1>
  <p class="lede-2">이 질문에 AI 6곳이 1위로 꼽은 술과, 그 술 한 잔에 든 알코올입니다.</p>

  <header class="sec-head"><span class="sec-no">01</span><h2>AI 6곳의 1위</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · <a href="{esc(genrank_q_url(q['slug']))}" target="_blank" rel="noopener">GenRank.com 질문 페이지 ↗</a></span></header>
  <ol class="six" id="sixList">{cards}</ol>
  <p class="six-sum">{_six_sum_html(q)}</p>
  <p class="src-wrap">{src_line(week, [(genrank_q_url(q['slug']), '질문 페이지'), (genrank_c_url(q['cat_key']), q['cat_label'])])}</p>

  <header class="sec-head"><span class="sec-no">02</span><h2>한 잔이면 몇 %인가</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 70kg 남성 · 마신 직후 최대 · Widmark 식 · <a href="{esc(genrank_q_url(q['slug']))}" target="_blank" rel="noopener">질문 페이지 ↗</a></span></header>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>술</th><th>도수</th><th>1잔</th><th>3잔</th><th>1위로 꼽은 곳</th><th></th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table></div>
  <p class="hint">‘잔’은 종류마다 다릅니다 — 위스키·하이볼 30mL, 소주 50mL, 맥주 500mL, 와인 150mL. <a href="/how">계산식 →</a></p>

  <header class="sec-head"><span class="sec-no">03</span><h2>같은 분류의 다른 질문</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · <a href="{esc(genrank_c_url(q['cat_key']))}" target="_blank" rel="noopener">{esc(q['cat_label'])} 분류 ↗</a></span></header>
  <ul class="otherq">{other_html}</ul>
  <p class="more"><a href="/?q={esc(q['slug'])}#calc">이 질문의 1위로 잔 채워 보기 →</a></p>
</article>"""


def _calc_default(drink_id: str, glasses: float, hours: float) -> float:
    from glass_engine import calc as _c
    return _c(70, "m", drink_id, glasses, hours)["bac_peak"]


# ---------------------------------------------------------------------------
# 술 페이지
# ---------------------------------------------------------------------------
def drink_body(d: dict, state: dict) -> str:
    week = state["week"]
    did = d["id"]
    top_q = (d.get("picks") or [{}])[0].get("slug") if d.get("picks") else None
    c1 = _calc_default(did, 1, 0)
    rows = []
    for n in (1, 2, 3, 4, 5):
        cm = _calc_default(did, n, 0)
        cf = _calc_n(55, "f", did, n)
        rb = round(cm, 3)
        band = "면허취소" if rb >= THRESHOLD_REVOKE else ("면허정지" if rb >= THRESHOLD_STOP else "기준 아래")
        rows.append(
            f'<tr><td class="num">{n:g}잔</td><td class="num">{cm:.3f}%</td><td class="num">{cf:.3f}%</td><td>{band}</td></tr>'
        )
    picks_rows = "".join(
        f'<tr><td><a href="/q/{esc(p["slug"])}">{esc(p["question"])}</a></td><td>{esc(p["model"])}</td>'
        f'<td class="num">{p["rank"]}위</td>'
        f'<td><a class="hf-link" href="{esc(genrank_q_url(p["slug"]))}" target="_blank" rel="noopener">GenRank.com 질문 결과 ↗</a></td></tr>'
        for p in d["picks"][:14]
    ) or (f'<tr><td colspan="4">이번 주 술 질문 답변에서 이 술은 엔티티로 잡히지 않았습니다. '
          f'<a class="hf-link" href="{esc(genrank_c_url("products-food-spirits"))}" target="_blank" rel="noopener">GenRank.com 분류 ↗</a></td></tr>')
    return f"""
<article class="page">
  <nav class="crumb" aria-label="위치"><a href="/">어젯잔</a> <span>›</span> <a href="/category/{'products-food-spirits' if d['kind']=='whisky' else ('products-food-beer' if d['kind']=='beer' else ('products-food-wine' if d['kind']=='wine' else 'products-food-spirits'))}">{esc(_kind_label(d['kind']))}</a> <span>›</span> <span>술</span></nav>
  <p class="kicker">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 도수는 제품 표기</p>
  <h1 class="page-h1">{esc(d['name'])}</h1>
  <p class="lede-2">{esc((KINDS.get(d['kind']) or {}).get('serving', ''))} · 도수 {d['abv']:g}% · 한 잔 순수 알코올 {round(d['serving_ml'] * d['abv'] / 100 * 0.789, 2):g}g.</p>
  <p class="cta-row"><a class="btn btn-main" href="/?d={esc(did)}#calc">이 술로 지금 재기 →</a>{_ent_link(d)}</p>

  <header class="sec-head"><span class="sec-no">01</span><h2>한 잔이면 몇 %인가</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 마신 직후 최대 · Widmark 식</span></header>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>잔 수</th><th>남 70kg</th><th>여 55kg</th><th>남 70kg 기준</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table></div>
  <p class="hint">한 잔 = {esc((KINDS.get(d['kind']) or {}).get('short', ''))}. 여성 55kg·남성 70kg은 화면 기본값과 다른 예시입니다. <a href="/how">계산식 →</a></p>

  <header class="sec-head"><span class="sec-no">02</span><h2>AI 6곳이 이 술을 꼽은 곳</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))}{_ent_link(d)}</span></header>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>질문</th><th>AI</th><th>순위</th><th>출처</th></tr></thead>
    <tbody>{picks_rows}</tbody>
  </table></div>
  <p class="src-wrap">{src_line(week, [(genrank_q_url(top_q), '질문 페이지')] if top_q else [(genrank_c_url('products-food-spirits'), '분류')])}</p>
</article>"""


def _ent_link(d: dict) -> str:
    for p in d.get("picks") or []:
        if p.get("entity_slug"):
            return f' <a class="btn" href="{esc(genrank_e_url(p["entity_slug"]))}" target="_blank" rel="noopener">GenRank.com에서 이 술 보기 ↗</a>'
    return ""


def _calc_n(weight, sex, drink_id, gloves):
    from glass_engine import calc as _c
    return _c(weight, sex, drink_id, gloves, 0)["bac_peak"]


# ---------------------------------------------------------------------------
# 분류 페이지
# ---------------------------------------------------------------------------
def category_body(cat_key: str, cat_label: str, qs: list, state: dict) -> str:
    week = state["week"]
    items = []
    for q in qs:
        tops = []
        seen = set()
        for m in q["models"]:
            nm = m.get("top_name")
            if nm and nm not in seen:
                seen.add(nm)
                tops.append(nm)
        items.append(
            f'<li><a href="/q/{esc(q["slug"])}"><strong>{esc(q["text"])}</strong></a>'
            f'<span class="cat-tops">{esc(" · ".join(tops[:4]))} '
            f'<a class="hf-link" href="{esc(genrank_q_url(q["slug"]))}" target="_blank" rel="noopener">GenRank.com 질문 결과 ↗</a></span></li>'
        )
    if not items:
        items.append('<li id="emptyList"><strong>이번 측정 주에는 이 분류에 결과가 있는 질문이 없습니다.</strong> '
                     f'<span class="cat-tops"><a class="hf-link" href="{esc(genrank_c_url(cat_key))}" target="_blank" rel="noopener">GenRank.com 카테고리에서 확인 ↗</a></span></li>')
    return f"""
<article class="page">
  <nav class="crumb" aria-label="위치"><a href="/">어젯잔</a> <span>›</span> <span>분류</span></nav>
  <p class="kicker">{SOURCE_LINE} · 측정 주 {esc(week_label(week))}</p>
  <h1 class="page-h1">{esc(cat_label)} — AI 6곳이 뽑은 술 {len(qs)}개 질문</h1>
  <p class="lede-2">질문을 열면 6곳의 1위와 답변 원문 한 줄, 그 술의 도수와 한 잔의 혈중알코올이 나옵니다.</p>
  <ul class="catlist">{''.join(items)}</ul>
  <p class="src-wrap">{src_line(week, [(genrank_c_url(cat_key), cat_label + ' 분류')])}</p>
  <p class="more"><a href="/#calc">잔 채워 보기 →</a> · <a href="{esc(genrank_c_url(cat_key))}" target="_blank" rel="noopener">GenRank.com 카테고리 ↗</a></p>
</article>"""


# ---------------------------------------------------------------------------
# 발견 페이지
# ---------------------------------------------------------------------------
def found_body(state: dict) -> str:
    week = state["week"]
    st = state["stats"]
    m = st["mentions"]
    ma = st["mentions_all"]
    qs = state["questions"]
    nq = st["n_alcohol_q"]
    na = st["n_alcohol_answers"]
    from collections import Counter as _C
    from glass_engine import (
        top1_abv_stats, question_six_sum, default_question, one_glass_stats,
        six_glass_summary, non_drink_top1, citation_stats,
    )
    abv = top1_abv_stats()
    og = one_glass_stats(state)
    s6 = six_glass_summary(state)
    nd = non_drink_top1(state)
    cs = citation_stats(state)
    cs_naver = dict(cs["naver_domains"])
    cs_model_rows = "".join(
        f'<tr><td>{esc(b["model"])}</td><td class="num">{b["answers"]}편</td><td class="num">{b["with_citation"]}편</td>'
        f'<td class="num">{b["citations"]}건</td><td class="num">{b["naver"]}건</td><td class="num">{b["naver_pct"]}%</td></tr>'
        for b in cs["by_model"]
    ) + (f'<tr><td><b>합계</b></td><td class="num"><b>{cs["answers"]}편</b></td><td class="num"><b>{cs["answers_with_citation"]}편</b></td>'
           f'<td class="num"><b>{cs["citations"]}건</b></td><td class="num"><b>{cs["naver_total"]}건</b></td><td class="num"><b>{cs["naver_pct"]}%</b></td></tr>')
    cs_dom_rows = "".join(
        f'<tr><td>{esc(d)}</td><td class="num">{n}건</td></tr>' for d, n in cs["top_domains"]
    )
    _cs_by = {b["model"]: b for b in cs["by_model"]}
    _cs_nb = _cs_by.get("Naver AI Briefing") or {"citations": 0, "naver": 0, "naver_pct": 0}
    _cs_nt = _cs_by.get("Naver AI Tab") or {"citations": 0, "naver": 0, "naver_pct": 0}
    _cs_go = _cs_by.get("Google AI Overviews") or {"citations": 0, "naver": 0, "naver_pct": 0}
    mx = s6["max"]
    top_og = og["over03"][0] if og["over03"] else None
    allmin = min((v["min"] for v in og["kinds"].values()), key=lambda r_: r_["bac1"]) if og["kinds"] else None
    abv_txt = (f"도수 {abv['min']['abv']:g}%({esc(abv['min']['name'])}) ~ {abv['max']['abv']:g}%({esc(abv['max']['name'])}), 평균 {abv['avg']:g}%" if abv else "—")
    from glass_engine import weekly_change
    wc = weekly_change(state)
    weekly_rows = "".join(
        f'<tr><td><a href="/q/{esc(c["slug"])}">{esc(c["text"])}</a></td>'
        f'<td>{esc(str(c["prev"]))}{esc(" (" + str(c["prev_count"]) + "곳)" if c.get("prev_count") else "")}</td>'
        f'<td><b>{esc(str(c["curr"]))}</b> ({c["curr_count"]}곳)</td>'
        f'<td><a class="hf-link" href="{esc(genrank_q_url(c["slug"]))}" target="_blank" rel="noopener">GenRank.com 질문 결과 ↗</a></td></tr>'
        for c in wc.get("changes", [])
    ) or '<tr><td colspan="4">지난주와 이번 주의 1위가 바뀐 질문이 없습니다.</td></tr>'
    new_top1_txt = " · ".join(esc(d["name"]) + f" ({d['top1']}곳)" for d in wc.get("new_top1_drinks", [])[:8]) or "없음"

    # 01 — 질문별 여섯 잔 합계 (큰 순)
    six_rows = ""
    for r6 in sorted(s6["rows"], key=lambda x: (-x["total_bac"], x["slug"])):
        if r6["known"] == 0:
            six_rows += (f'<tr><td><a href="/q/{esc(r6["slug"])}">{esc(r6["text"])}</a></td>'
                         f'<td class="num">도수 확인 0/6</td><td class="num">—</td><td class="num">—</td><td class="num">—</td>'
                         f'<td><a class="hf-link" href="{esc(genrank_q_url(r6["slug"]))}" target="_blank" rel="noopener">GenRank ↗</a></td></tr>')
            continue
        cls = ' class="is-over"' if r6["total_bac"] >= THRESHOLD_REVOKE else ""
        six_rows += (
            f'<tr><td><a href="/q/{esc(r6["slug"])}">{esc(r6["text"])}</a></td>'
            f'<td class="num"{cls}><b>{r6["total_bac"]:.3f}%</b> <span class="muted">({r6["known"]}/6곳)</span></td>'
            f'<td class="num">{r6["over03"]}곳</td>'
            f'<td class="num">{_fmt_hours(r6["hours_to_03"]) if r6["total_bac"] > THRESHOLD_STOP else "0분"}</td>'
            f'<td class="num">{_fmt_hours(r6["hours_to_zero"])}</td>'
            f'<td><a class="hf-link" href="{esc(genrank_q_url(r6["slug"]))}" target="_blank" rel="noopener">GenRank ↗</a></td></tr>'
        )

    # 02 — 1위가 술이 아닌 것
    nd_by_model: dict[str, int] = {}
    for it in nd["items"]:
        nd_by_model[it["model"]] = nd_by_model.get(it["model"], 0) + 1
    nd_models_txt = " · ".join(f"{k} {v}개" for k, v in nd_by_model.items())
    nd_rows = ""
    for it in nd["items"]:
        nm = esc(it["name"])
        if it.get("top_slug"):
            nm = f'<a href="{esc(genrank_e_url(it["top_slug"]))}" target="_blank" rel="noopener">{nm} ↗</a>'
        nd_rows += (
            f'<tr><td><a href="/q/{esc(it["slug"])}">{esc(it["question"])}</a></td>'
            f'<td>{esc(it["model"])}</td><td>{nm}</td><td class="num">{esc(it["what"])}</td>'
            f'<td class="quote-cell">“{esc(it["quote"])}”</td>'
            f'<td><a class="hf-link" href="{esc(genrank_q_url(it["slug"]))}" target="_blank" rel="noopener">GenRank ↗</a></td></tr>'
        )
    if not nd_rows:
        nd_rows = '<tr><td colspan="6">이번 주 1위 엔티티 가운데 마시는 술이 아닌 이름은 없었습니다.</td></tr>'

    # 03 — 한 잔에 이미 0.03% 이상
    _klab = {"whisky": "위스키·하이볼 30mL", "soju": "소주·증류주 50mL", "beer": "맥주 500mL", "wine": "와인 150mL"}
    og_rows = ""
    for _k in ("whisky", "soju", "beer", "wine"):
        if _k in og["kinds"]:
            _v = og["kinds"][_k]
            _over = sum(1 for r_ in og["over03"] if r_["kind"] == _k)
            og_rows += (f'<tr><td>{_klab[_k]}</td><td class="num">{_v["n"]}종</td>'
                        f'<td class="num">{_v["min"]["bac1"]:.3f}% ({esc(_v["min"]["name"])} {_v["min"]["abv"]:g}%) ~ {_v["max"]["bac1"]:.3f}% ({esc(_v["max"]["name"])} {_v["max"]["abv"]:g}%)</td>'
                        f'<td class="num">{_over}종</td></tr>')
    allmin = allmin
    og_rows += (f'<tr><td><b>합계</b></td><td class="num"><b>{og["n"]}종</b></td>'
                f'<td class="num">{(f"{allmin["bac1"]:.3f}%" if allmin else "—")} ~ {(f"{top_og["bac1"]:.3f}%" if top_og else "—")}</td>'
                f'<td class="num"><b>{og["over03_n"]}종</b></td></tr>')

    # 질문별 표 (기존)
    rows = []
    for q in qs:
        tops = []
        for mm in q["models"]:
            nm = mm.get("top_name")
            if nm and nm not in tops:
                tops.append(nm)
        dosu = sum(1 for mm in q["models"] if ("도수" in mm["text"] or "도%" in mm["text"]))
        drive = sum(1 for mm in q["models"] if "운전" in mm["text"])
        rows.append(
            f'<tr><td><a href="/q/{esc(q["slug"])}">{esc(q["text"])}</a></td>'
            f'<td>{esc(", ".join(tops[:4]))}{" …" if len(tops) > 4 else ""}</td>'
            f'<td class="num">{len(tops)}가지</td><td class="num">{dosu}편</td><td class="num">{drive}편</td>'
            f'<td><a class="hf-link" href="{esc(genrank_q_url(q["slug"]))}" target="_blank" rel="noopener">GenRank ↗</a></td></tr>'
        )

    def _agree(qq):
        names = [(mm.get("top_name") or "").replace(" ", "") for mm in qq["models"] if mm.get("top_name")]
        c = _C(names)
        if not c:
            return 0, 0, ""
        top, cnt = c.most_common(1)[0]
        disp = next((mm.get("top_name") for mm in qq["models"] if (mm.get("top_name") or "").replace(" ", "") == top), top)
        return cnt, len(names), disp
    six_all = sum(1 for qq in qs if _agree(qq)[0] == 6 and _agree(qq)[1] == 6)
    strict_qs = [(qq, _agree(qq)) for qq in qs if _agree(qq)[1] >= 5 and _agree(qq)[0] == _agree(qq)[1]]
    strict_n = len(strict_qs)
    strict_ex = (esc(strict_qs[0][0]["text"]) + " → " + esc(strict_qs[0][1][2]) + f"({strict_qs[0][1][0]}곳, 나머지 1곳은 1위 없음)") if strict_qs else "—"
    agree_qs = [(qq, _agree(qq)) for qq in qs if _agree(qq)[0] >= 5]
    agree_n = len(agree_qs)
    agree_ex = " · ".join(esc(qq["text"]) + " → " + esc(aa[2]) + f"({aa[0]}곳)" for qq, aa in agree_qs) if agree_qs else "—"
    _dq = default_question()
    ss = question_six_sum(_dq) if _dq else None
    ss_txt = (f"{ss['total_bac']:.3f}%" if ss else "—")
    ss_how = ((" · ".join(str(p["drink"]) for p in ss["picks"] if p.get("drink")) + f" → 순수 알코올 {ss['total_grams']:g}g, 70kg 남성 Widmark 식") if ss and ss.get("known") else "이번 주 기본 질문에는 도수 확인된 1위가 없습니다")
    h1_found = (f"AI 6곳이 1위로 꼽은 술을 한 잔씩 다 따르면 {mx['total_bac']:.3f}% — 질문 {s6['n']}개 중 {s6['n_ge08']}개가 면허취소 기준"
                if mx else "이번 주에는 도수 확인된 1위가 없어 여섯 잔 합계를 만들지 못했습니다")
    six_sum_1 = (f"도수 표기가 있는 1위만 더한 합계로도 질문 <b>{s6['n']}개 중 {s6['n_ge08']}개</b>가 면허취소 기준 0.08% 이상, "
                 f"<b>{s6['n_ge03']}개</b>가 면허정지 기준 0.03% 이상입니다. 가장 높은 건 ‘{esc(mx['text'])}’ <b>{mx['total_bac']:.3f}%</b>"
                 f"(0.03% 아래로 {_fmt_hours(mx['hours_to_03'])}, 0까지 {_fmt_hours(mx['hours_to_zero'])}), 도수 확인된 1위 {s6['top1_known']}개 중 "
                 f"한 잔만으로 0.03% 이상인 것은 <b>{s6['top1_over03']}개({round(100 * s6['top1_over03'] / max(1, s6['top1_known']))}%)</b>입니다."
                 if mx else "이번 주에는 도수 표기가 있는 1위가 없어 질문별 합계를 만들지 못했습니다.")
    _nd_what = {}
    for _it in nd["items"]:
        _nd_what[_it["what"]] = _nd_what.get(_it["what"], 0) + 1
    nd_sum_txt = (f"술을 묻는 질문 {nq}개에서 AI 6곳의 답 {na}편 가운데 1위(rank=1) 엔티티가 잡힌 것은 <b>{nd['n_top1']}개</b>"
                  f"(나머지 {na - nd['n_top1']}편은 1위 없음). 그중 <b>{nd['n']}개</b>는 마시는 술이 아닙니다 — "
                  + (" · ".join(f"{esc(k)} {v}" for k, v in _nd_what.items()) if _nd_what else "없음")
                  + (f" · {nd_models_txt}." if nd_models_txt else "."))
    if top_og:
        og_sum_txt = (f"AI 6곳이 1위로 꼽은 술 {og['n']}종 중 <b>{og['over03_n']}종</b>은 한 잔만으로 면허정지 기준 0.03% 이상, "
                      f"0.08% 이상은 <b>{og['over08_n']}종</b>입니다. 가장 센 한 잔은 {esc(top_og['name'])} {top_og['abv']:g}% {top_og['serving_ml']}mL "
                      f"<b>{top_og['bac1']:.3f}%</b>" + (f", 가장 약한 한 잔은 {esc(allmin['name'])} <b>{allmin['bac1']:.3f}%</b>." if allmin else "."))
    else:
        og_sum_txt = ("이번 주 1위로 꼽힌 술 가운데 한 잔만으로 면허정지 기준 0.03% 이상인 술은 없습니다. "
                      "도수 표기가 있는 1위가 없으면 잔을 채우지 않고 이 문장으로 대신합니다.")
    if not six_rows:
        six_rows = '<tr><td colspan="6">이번 주 응답에 질문 결과가 없습니다.</td></tr>'
    if not rows:
        rows = ['<tr><td colspan="6">이번 주 응답에 질문 결과가 없습니다.</td></tr>']
    if not og_rows:
        og_rows = '<tr><td colspan="4">이번 주 1위로 꼽힌 술의 도수 정보가 없습니다.</td></tr>'
    if not cs_model_rows:
        cs_model_rows = '<tr><td colspan="6">인용 출처가 있는 답이 없습니다.</td></tr>'
    if not cs_dom_rows:
        cs_dom_rows = '<tr><td colspan="2">인용된 도메인이 없습니다.</td></tr>'


    return f"""
<article class="page foundpage">
  <nav class="crumb" aria-label="위치"><a href="/">어젯잔</a> <span>›</span> <span>데이터에서 찾은 것</span></nav>
  <p class="kicker">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 술 질문 {nq}개 × AI 6곳 = 답변 {na}편</p>
  <h1 class="page-h1">{h1_found}</h1>
  <p class="lede-2">GenRank.com이 이번 주(측정 주 {esc(week_label(week))}) 잰 술 질문 {nq}개의 6개 모델 답변 {na}편에서 1위로 꼽힌 술을 전부 모아, 각 모델의 1위를 그 종류의 ‘한 잔’(위스키·하이볼 30mL · 소주 50mL · 맥주 500mL · 와인 150mL)씩 따랐을 때의 혈중알코올을 70kg 남성 Widmark 식으로 계산했습니다. 술의 도수는 제품 표기이고, 카탈로그에 도수가 없는 술은 0으로 두지 않고 ‘도수 확인 불가’로 빼서 합계를 낮게 잡았습니다.</p>

  <header class="sec-head"><span class="sec-no">00</span><h2 id="weekly">지난주({esc(str(wc.get('prev_week') or '')[5:])} 주) → 이번 주 — 1위 바뀐 술 {wc.get('n_changed_drinks', 0)}종 · 바뀐 질문 {wc.get('n_changed_q', 0)}개</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 지난주 저장 응답(prev_week.py)과 비교 · <a href="{esc(genrank_c_url('products-food-spirits'))}" target="_blank" rel="noopener">GenRank.com 분류 ↗</a></span></header>
  <p class="six-sum">질문마다 ‘가장 여러 모델이 1위로 꼽은 술’을 지난주와 견줬습니다 — {wc.get('compared', 0)}개 질문 중 <b>{wc.get('n_changed_q', 0)}개</b> 질문의 1위가 바뀌었고, 새로 1위로 꼽힌 술은 <b>{wc.get('n_changed_drinks', 0)}종</b>입니다. 이번 주 새로 1위가 된 술: {new_top1_txt}.</p>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>질문</th><th>지난주 1위</th><th>이번 주 1위</th><th>출처</th></tr></thead>
    <tbody>{weekly_rows}</tbody>
  </table></div>
  <p class="src-wrap">{src_line(week, [(genrank_c_url('products-food-spirits'), '위스키·증류주'), (genrank_c_url('products-food-beer'), '맥주'), (genrank_c_url('products-food-wine'), '와인')])}</p>
  <p class="hint">공공 데이터로 본 지금 시각: 도로교통공단 TAAS 음주운전 교통사고(2023~2025년 34,430건) — 건수가 가장 많은 시간대 22~24시 6,266건(18.2%), 전체 교통사고 중 음주운전 비중이 가장 높은 시간대 2~4시(28.5%). 경찰청 2025년 음주운전 단속 105,875건 · 재범률 44.0% · 음주사고 10,351건(사망 121명). <a class="src-a" href="{esc(PUBLIC_DATA['taas_url'])}" target="_blank" rel="noopener">도로교통공단 TAAS ↗</a> · <a class="src-a" href="{esc(PUBLIC_DATA['portal_url'])}" target="_blank" rel="noopener">공공데이터포털 ↗</a> · <a class="src-a" href="{esc(PUBLIC_DATA['police_url'])}" target="_blank" rel="noopener">경찰청 보도자료(2026-07-01) ↗</a></p>

  <header class="sec-head"><span class="sec-no">01</span><h2>여섯 잔 — AI 6곳의 1위를 한 잔씩</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 질문 {s6['n']}개 · 70kg 남성 · 마신 직후 최대 · <a href="{esc(genrank_c_url('products-food-beer'))}" target="_blank" rel="noopener">GenRank.com 맥주 ↗</a></span></header>
  <p class="six-sum">{six_sum_1}</p>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>질문</th><th>6곳 1위를 한 잔씩 다 더하면</th><th>한 잔이 0.03% 이상인 곳</th><th>0.03% 아래로</th><th>0까지</th><th>출처</th></tr></thead>
    <tbody>{six_rows}</tbody>
  </table></div>
  <p class="src-wrap">{src_line(week, [(genrank_c_url('products-food-spirits'), '위스키·증류주'), (genrank_c_url('products-food-beer'), '맥주'), (genrank_c_url('products-food-wine'), '와인')])}</p>
  <p class="hint">‘6곳 1위’는 6개 모델 응답의 1위 엔티티가 제품 카탈로그({_DYN['ndrinks']}종)와 이름이 맞을 때만 그 도수로 계산했습니다. 괄호 안 (n/6곳)은 도수를 확인한 1위의 수 — 확인하지 못한 1위는 합계에 넣지 않았습니다. 한 잔은 한꺼번에 마셨다고 보고 가장 높게 잡은 값이며, 개인차가 있습니다.</p>

  <header class="sec-head"><span class="sec-no">02</span><h2>1위 엔티티 {nd['n_top1']}개 중 {nd['n']}개는 술이 아니다</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 술 질문 {nq}개 × 6곳 · 1위 엔티티가 있는 답 {nd['n_top1']}개 · <a href="{esc(genrank_c_url('products-food-spirits'))}" target="_blank" rel="noopener">GenRank.com 위스키·증류주 ↗</a></span></header>
  <p class="six-sum">{nd_sum_txt}</p>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>질문</th><th>AI</th><th>1위 엔티티 (GenRank.com 응답 그대로)</th><th>무엇인가</th><th>그 답의 첫 문장</th><th>출처</th></tr></thead>
    <tbody>{nd_rows}</tbody>
  </table></div>
  <p class="src-wrap">{src_line(week, [(genrank_c_url('products-food-spirits'), '위스키·증류주')])}</p>
  <p class="hint">‘가성비 좋은 위스키는?’에서 네이버 AI Tab은 “확인한 자료에는 위스키 본품 정보가 없어 특정 제품을 추천하기 어렵습니다”라고 밝힌 뒤 위스키잔 목록을 제시했고, GenRank.com의 추출(1위 엔티티)도 그 위스키잔을 1위로 잡았습니다. Gemini의 ‘CU’는 “편의점(CU, GS25, 세븐일레븐, 이마트24 등)에서”라는 문장에서 1위 엔티티로 잡힌 편의점 브랜드입니다. 표의 문장은 각 응답 원문의 첫 문장을 그대로 줄인 것입니다.</p>

  <header class="sec-head"><span class="sec-no">03</span><h2>AI 6곳 1위 {og['n']}종의 ‘한 잔’</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 70kg 남성 · Widmark 식 · <a href="{esc(genrank_c_url('products-food-wine'))}" target="_blank" rel="noopener">GenRank.com 와인 ↗</a></span></header>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>종류(한 잔)</th><th>1위로 꼽힌 술</th><th>한 잔의 혈중알코올 범위</th><th>0.03% 이상</th></tr></thead>
    <tbody>{og_rows}</tbody>
  </table></div>
  <p class="src-wrap">{src_line(week, [(genrank_c_url('products-food-beer'), '맥주'), (genrank_c_url('products-food-wine'), '와인')])}</p>
  <p class="six-sum">{og_sum_txt}</p>

  <header class="sec-head"><span class="sec-no">04</span><h2>AI가 술을 고를 때 인용한 곳 — {cs['citations']}건 중 {cs['naver_total']}건이 네이버 블로그·카페</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 응답의 citations · 답변 {cs['answers']}편 중 {cs['answers_with_citation']}편 · 도메인 {cs['unique_domains']}개 · <a href="https://www.genrank.com/ko-kr/sources" target="_blank" rel="noopener">출처 통계 ↗</a></span></header>
  <p class="six-sum">술 추천 답변 {cs['answers']}편 가운데 <b>{cs['answers_with_citation']}편</b>에 출처(citations)가 붙어 있고, 모두 <b>{cs['citations']}건</b>입니다. 그중 <b>{cs['naver_total']}건({cs['naver_pct']}%)</b>이 네이버 블로그·카페 개인 글(blog.naver.com {cs_naver.get('blog.naver.com', 0)}건 · m.blog.naver.com {cs_naver.get('m.blog.naver.com', 0)}건 · cafe.naver.com {cs_naver.get('cafe.naver.com', 0)}건)이고, 가장 많이 인용된 도메인도 blog.naver.com <b>{cs_naver.get('blog.naver.com', 0)}건</b>입니다. 모델별로는 Naver AI Briefing이 {_cs_nb['citations']}건 중 {_cs_nb['naver']}건({_cs_nb['naver_pct']}%), Naver AI Tab {_cs_nt['naver_pct']}%, Google AI Overviews {_cs_go['naver_pct']}%이고 Claude·Gemini·GPT는 0건입니다.</p>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>AI</th><th>답변</th><th>출처가 있는 답</th><th>인용 건수</th><th>네이버 블로그·카페</th><th>비율</th></tr></thead>
    <tbody>{cs_model_rows}</tbody>
  </table></div>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>많이 인용된 도메인 (상위 12)</th><th>인용 건수</th></tr></thead>
    <tbody>{cs_dom_rows}</tbody>
  </table></div>
  <p class="src-wrap">{src_line(week, [('https://www.genrank.com/ko-kr/sources', '출처 통계')])}</p>
  <p class="hint">GenRank.com API <span class="mono">/questions/{{slug}}/results</span> 응답의 각 모델 <span class="mono">citations[].domain</span> 을 그대로 센 값입니다. ‘네이버 블로그·카페’는 blog.naver.com · m.blog.naver.com · cafe.naver.com 세 도메인만 셌고, 그 안의 글 제목은 개인 후기입니다(예: “여름에 마시기 좋은 하이볼 가성비 위스키와 마트 가격 정보”). 도수·용량은 이 출처가 아니라 제품 표기에서 가져왔습니다.</p>

  <header class="sec-head"><span class="sec-no">05</span><h2>센 것</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 질문 {nq}개 × 6곳 = {na}편 · <a href="{esc(genrank_c_url('products-food-beer'))}" target="_blank" rel="noopener">GenRank.com 맥주 ↗</a></span></header>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>항목</th><th>값</th><th>세는 방법</th></tr></thead>
    <tbody>
      <tr><td>‘운전’을 말한 답</td><td class="num"><b>{m.get('운전', 0)}편</b></td><td>원문에 “운전” — 숙취해소제 4개 질문·무알콜 맥주 1개까지 넓힌 {st['n_all_q']}개 질문 {st['n_all_answers']}편에서도 {ma.get('운전', 0)}편(그중 무알콜 맥주 답변 {st.get('drive_in_nonalc', 0)}편)</td></tr>
      <tr><td>‘혈중’을 말한 답</td><td class="num">{m.get('혈중', 0)}편</td><td>원문에 “혈중”</td></tr>
      <tr><td>‘면허’를 말한 답</td><td class="num">{m.get('면허', 0)}편</td><td>원문에 “면허”</td></tr>
      <tr><td>‘0.03’을 말한 답</td><td class="num">{m.get('0.03', 0)}편</td><td>원문에 “0.03”</td></tr>
      <tr><td>‘도수’를 말한 답</td><td class="num"><b>{m.get('도수', 0)}편</b> ({round(100 * m.get('도수', 0) / max(1, na))}%)</td><td>원문에 “도수” 또는 “도%”</td></tr>
      <tr><td>‘한 잔’의 양을 말한 답</td><td class="num">{m.get('한 잔', 0)}편</td><td>원문에 “한 잔” 또는 “한잔”</td></tr>
      <tr><td>용량(mL)을 말한 답</td><td class="num">{m.get('ml', 0)}편</td><td>원문에 숫자+ml/mL/㎖</td></tr>
      <tr><td>‘칼로리’를 말한 답</td><td class="num">{m.get('칼로리', 0)}편</td><td>원문에 “칼로리” 또는 “kcal”</td></tr>
      <tr><td>질문별 6곳 1위 가짓수</td><td class="num">평균 {st['avg_top1_spread']}가지</td><td>각 질문에서 6곳이 1위로 꼽은 서로 다른 술 이름의 수(공백 무시)</td></tr>
      <tr><td>6곳 모두가 같은 1위인 질문</td><td class="num">{six_all}개</td><td>6곳의 1위 이름이 모두 같았던 질문</td></tr>
      <tr><td>5곳이 같은 1위인 질문(1위 있는 답만)</td><td class="num">{strict_n}개</td><td>{strict_ex}</td></tr>
      <tr><td>5곳 이상이 같은 술을 1위로 꼽은 질문</td><td class="num">{agree_n}개</td><td>{agree_ex}</td></tr>
      <tr><td>1위로 꼽힌 술(도수 표기 있는 것)</td><td class="num">{st['drinks_with_top1']}종</td><td>{abv_txt}</td></tr>
      <tr><td>기본 질문 · 6곳 1위를 한 잔씩</td><td class="num">{ss_txt}</td><td>{ss_how}</td></tr>
    </tbody>
  </table></div>
  <p class="src-wrap">{src_line(week, [(genrank_c_url('products-food-spirits'), '위스키·증류주'), (genrank_c_url('products-food-beer'), '맥주'), (genrank_c_url('products-food-wine'), '와인')])}</p>

  <header class="sec-head"><span class="sec-no">06</span><h2>질문별로</h2><span class="sec-src">{SOURCE_LINE} · 질문 {nq}개 · 측정 주 {esc(week_label(week))} · <a href="{esc(genrank_c_url('products-food-spirits'))}" target="_blank" rel="noopener">GenRank.com 분류 ↗</a></span></header>
  <div class="tablewrap"><table class="tbl">
    <thead><tr><th>질문</th><th>6곳이 1위로 꼽은 술(중복 제거)</th><th>가짓수</th><th>‘도수’ 말한 답</th><th>‘운전’ 말한 답</th><th>출처</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table></div>
  <p class="src-wrap">{src_line(week, [(genrank_c_url('products-food-spirits'), '위스키·증류주'), (genrank_c_url('products-food-beer'), '맥주'), (genrank_c_url('products-food-wine'), '와인')])}</p>

  <header class="sec-head"><span class="sec-no">07</span><h2>읽는 법과 한계</h2><span class="sec-src">{SOURCE_LINE} · 측정 주 {esc(week_label(week))} · 문자열 세기 · <a href="https://www.genrank.com/data/api" target="_blank" rel="noopener">GenRank.com API ↗</a></span></header>
  <ul class="limits">
    <li>‘운전’ {m.get('운전', 0)}편은 <b>답변 본문(response_text) 기준</b>입니다. 인용 출처 페이지나 제목은 세지 않았습니다. 동의어(예: 대리운전·숙취운전)를 따로 잡지 않아도 “운전”이라는 글자가 들어 있으면 잡히는 단순한 방법이라, 0편은 “그 글자가 한 번도 안 나왔다”는 뜻입니다.</li>
    <li>‘도수’ {m.get('도수', 0)}편에는 “도수가 낮은 위스키”처럼 퍼센트 없이 지칭한 문장도 포함됩니다.</li>
    <li>6곳 1위는 GenRank.com API <span class="mono">/questions/{{slug}}/results</span> 의 응답별 <span class="mono">entities</span> 에서 <span class="mono">rank=1</span> 인 첫 엔티티입니다. 엔티티가 비어 있으면 그 모델은 ‘1위 없음’으로 셌습니다(이번 주 1위 엔티티 없는 답 {na - nd['n_top1']}편).</li>
    <li>여섯 잔의 합계는 카탈로그({_DYN['ndrinks']}종)에 도수가 적힌 1위만 더한 <b>낮게 잡은 값</b>입니다. 도수가 확인되지 않은 1위는 0으로 두지 않고 빼서 계산했습니다. 그래서 이 표의 합계는 실제보다 낮습니다.</li>
    <li>1위 엔티티가 ‘술이 아닌 것’ 분류는 이번 주 1위 엔티티 {nd['n_top1']}개의 이름을 전부 확인해 <span class="mono">glass_data.NON_DRINK_TOP1</span> 에 적은 이름만 셌습니다 — 이번 주 {nd['n']}개. 나머지 중 카탈로그에 없는 술은 ‘술이지만 도수 미등록’으로 봤습니다.</li>
    <li>인용 출처 수는 <span class="mono">citations</span> 배열을 그대로 셈 — 응답 1건에 같은 도메인이 두 번 나오면 두 번 셉니다. 도메인 수({cs['unique_domains']}개)는 서로 다른 도메인의 수입니다.</li>
    <li>이 페이지의 수치는 위 방법으로 다시 세면 언제든 같은 값이 나옵니다 — <span class="mono">glass_engine._build_snapshot_state(snap_only=True)</span> 와 <span class="mono">/api/health</span> 의 <span class="mono">stats</span>.</li>
  </ul>
  <p class="src-wrap">{src_line(week, [(genrank_c_url('products-food-spirits'), '위스키·증류주'), (genrank_c_url('products-food-beer'), '맥주'), (genrank_c_url('products-food-wine'), '와인')])}</p>
  <p class="more"><a href="/#compare">여섯 잔 나란히 보기 →</a> · <a href="/how">계산 방법과 근거 →</a></p>
</article>"""
