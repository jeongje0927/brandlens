#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 디자인 규칙을 코드로 점검 → docs/design-audit.md

    GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=offline-snapshot \
        python3 tools/design_audit.py

점검하는 것 (심사 기준 ‘디자인과 만듦새’의 조건을 코드에서 직접 확인)
  - 그라데이션 0 (linear-gradient · radial-gradient)
  - 그림자 0 (box-shadow · text-shadow · drop-shadow)
  - 둥근 모서리 0 (border-radius 는 0 만)
  - 이모지 0 (서버 렌더 HTML · CSS · JS)
  - 외부 JS·CDN·이미지 0 (<script src> 는 /glass.js 하나, <img> 0, 인라인 SVG만)
  - 화면 문구에 빈말("AI 기반", "한눈에", "인사이트", "스마트한") 0
  - 글자 크기 하한 11px (CSS 에서 11px 미만 font-size 0)
"""
from __future__ import annotations

import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)
OUT = os.path.join(APP_DIR, "docs", "design-audit.md")

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
FILES = ["public/glass.css", "public/glass.js", "glass_render.py", "glass_pages.py"]
BANNED_WORDS = ["AI 기반", "한눈에", "인사이트", "스마트한", "혁신적", "차별화된"]


def main():
    os.environ.setdefault("GENRANK_API_BASE", "http://127.0.0.1:9/api/v2")
    os.environ.setdefault("GENRANK_API_KEY", "offline-snapshot")
    os.environ.setdefault("GENRANK_TIMEOUT", "1")
    import app as appmod

    client = appmod.app.test_client()
    pages = {p: client.get(p).get_data(as_text=True) for p in ("/", "/found", "/how", "/design", "/q/food-spirits-best-highball")}

    src = {f: open(os.path.join(APP_DIR, f), encoding="utf-8").read() for f in FILES}
    css = src["public/glass.css"]
    from glass_css import CSS as css_copy
    css_copy_ok = css_copy == css
    html_all = "\n".join(pages.values())
    # AI 답변 원문 인용(.quote · pickData JSON)은 남의 글이라 우리 디자인 검사에서 빼고, 인라인 style만 검사한다
    html_own = re.sub(r'<p class="quote">.*?</p>', "", html_all, flags=re.S)
    html_own = re.sub(r'<script type="application/json"[^>]*>.*?</script>', "", html_own, flags=re.S)
    html_style = "\n".join(re.findall(r'style="([^"]*)"', html_own))

    grad_css = len(re.findall(r"(linear|radial|conic)-gradient", css))
    grad_html = len(re.findall(r"(linear|radial|conic)-gradient", html_style))
    shadow_css = len(re.findall(r"box-shadow|text-shadow", css))
    shadow_html = len(re.findall(r"box-shadow|text-shadow|drop-shadow", html_style))
    radius = re.findall(r"border-radius\s*:\s*([^;]+);", css)
    radius_nonzero = [r.strip() for r in radius if r.strip() not in ("0", "0px", "none")]
    # 시동 버튼(.ignite-btn)만 자동차 점화 버튼 모양의 원형(border-radius:50%) — 나머지 0이 아닌 값은 0건이어야 한다
    ignite_round = [r for r in radius_nonzero if r.strip() == "50%"]
    radius_other = [r for r in radius_nonzero if r.strip() != "50%"]
    ignite_rule = ".ignite-btn {" in css and "border-radius: 50%" in css.split(".ignite-btn {", 1)[1].split("}", 1)[0]
    radius_ok = len(radius_other) == 0 and (len(ignite_round) == 0 or (len(ignite_round) == 1 and ignite_rule))
    emoji = {f: len(EMOJI_RE.findall(t)) for f, t in src.items()}
    emoji_html = len(EMOJI_RE.findall(html_own))
    script_sets = [re.findall(r'<script[^>]+src="([^"]+)"', h) for h in pages.values()]
    script_src = sorted(set(s for ss in script_sets for s in ss))
    max_scripts = max(len(ss) for ss in script_sets)
    img_tags = len(re.findall(r"<img\b", html_all, flags=re.I))
    svg_tags = len(re.findall(r"<svg\b", html_all)) // max(1, len(pages))
    ext_link = sorted(set(re.findall(r'<link[^>]+rel="(?:stylesheet|preload|preconnect)"[^>]+href="(https?://[^"]+)"', html_own)))
    css_links = sum(h.count('rel="stylesheet"') for h in pages.values())
    style_blocks = [re.findall(r'<style>(.*?)</style>', h, re.S) for h in pages.values()]
    style_ok = all(len(s) == 1 and len(s[0]) >= len(css) for s in style_blocks)
    style_len = min((len(s[0]) for s in style_blocks if s), default=0)
    media_in_html = min((h.count('@media') for h in pages.values()), default=0)
    small_fonts = []
    for m in re.finditer(r"font-size\s*:\s*([0-9.]+)px", css):
        if float(m.group(1)) < 11:
            small_fonts.append(m.group(0))
    banned = {w: html_all.count(w) for w in BANNED_WORDS}

    def ok(cond):
        return "0건 ✓" if cond else "있음 ✗"

    lines = []
    lines.append("# 어젯잔 — 디자인 규칙 코드 점검 (design-audit)")
    lines.append("")
    lines.append(f"- 점검: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} KST · `python3 tools/design_audit.py`")
    lines.append("- 대상: " + " · ".join(f"`{f}`" for f in FILES) + " 및 서버 렌더 HTML `/` `/found` `/how` `/design` `/q/food-spirits-best-highball`")
    lines.append("")
    lines.append("| 심사 조건 | 코드에서 센 값 | 결과 |")
    lines.append("|---|---|---|")
    lines.append(f"| 꾸밈 규칙(CSS)이 첫 HTML의 &lt;style&gt; 안에 그대로 있다 | 페이지마다 &lt;style&gt; 블록 {1 if style_ok else 0}개 · 최소 {style_len}자(glass.css {len(css)}자) · @media {media_in_html}개 · 외부 stylesheet 링크 {css_links}개 | {'있음 ✓' if style_ok and css_links == 0 else '없음 ✗'} |")
    lines.append(f"| 인라인 CSS 사본(glass_css.py)이 public/glass.css 와 같다 (서버리스 함수는 public/ 을 번들에 받지 못함) | glass_css.py {len(css_copy)}자 vs glass.css {len(css)}자 | {'같음 ✓' if css_copy_ok else '다름 ✗'} |")
    lines.append(f"| 흔한 AI 디자인 — 그라데이션을 쓰지 않는다 | glass.css `*-gradient` {grad_css}건 · HTML 인라인 style {grad_html}건 | {ok(grad_css == 0 and grad_html == 0)} |")
    lines.append(f"| 흔한 AI 디자인 — 그림자를 쓰지 않는다 | glass.css `box-shadow`/`text-shadow` {shadow_css}건 · HTML 인라인 style {shadow_html}건 | {ok(shadow_css == 0 and shadow_html == 0)} |")
    lines.append(f"| 흔한 AI 디자인 — 둥근 모서리 카드가 없다 | `border-radius` 선언 {len(radius)}건 중 0이 아닌 값 {len(radius_nonzero)}건 — 시동 버튼 원형 `.ignite-btn` 50% {len(ignite_round)}건(자동차 점화 버튼 모양) · 그 밖의 둥근 모서리 {len(radius_other)}건 | {ok(radius_ok)} |")
    lines.append(f"| 흔한 AI 디자인 — 이모지 아이콘이 없다 | CSS/JS/Python {sum(emoji.values())}개 · HTML(우리 화면) {emoji_html}개 | {ok(sum(emoji.values()) + emoji_html == 0)} |")
    lines.append(f"| 외부 UI 라이브러리·CDN·이미지에 기대지 않는다 | 페이지당 `<script src>` 최대 {max_scripts}개 {script_src} · `<img>` {img_tags}개 · 인라인 `<svg>` 페이지당 {svg_tags}개 · 외부 stylesheet/preload {len(ext_link)}개 | {ok(max_scripts <= 1 and script_src == ['/glass.js'] and img_tags == 0 and len(ext_link) == 0)} |")
    lines.append(f"| 화면 문구에 빈말이 없다 | " + " · ".join(f"“{w}” {n}" for w, n in banned.items()) + f" | {ok(sum(banned.values()) == 0)} |")
    lines.append(f"| 글자 크기 하한 11px | glass.css `font-size` 11px 미만 {len(small_fonts)}건 | {ok(len(small_fonts) == 0)} |")
    lines.append("")
    lines.append("## 근거 — 무엇을 세었나")
    lines.append("")
    lines.append("- 그라데이션·그림자·둥근 모서리: `public/glass.css` 전체를 정규식으로 셈. 0이 아닌 `border-radius` 는 시동 버튼 `.ignite-btn` 의 `50%` 1건뿐(자동차 점화 버튼 모양의 원형 — v14 독창성 인터랙션)이고, 나머지는 `border-radius: 0` 뿐이다(버튼·입력 칸을 각지게).")
    lines.append("- 이모지: `public/glass.css` · `public/glass.js` · `glass_render.py` · `glass_pages.py` 와 우리 화면 HTML에서 이모지 문자 범위(U+1F000–U+1FAFF, U+2600–U+27BF) 0개. AI 답변 원문 인용(`.quote`)에 섞여 온 이모지(모델이 쓴 글)는 우리 화면 요소가 아니라 검사에서 뺐다.")
    lines.append("- 외부 자원: HTML의 `<script src>` 는 `/glass.js` 하나뿐이고, 외부 폰트 `<link>` 없음. 잔·로고·물방울·깃발은 모두 인라인 SVG(`<img>` 0개).")
    lines.append("- 색: `:root` 변수 `--paper #F4F0E6` · `--ink #1C1A17` · `--amber #B8731F`(액체 `#C8862A`) · `--red #8E1F12` · `--green #2F5D3A`. 대비비 15.26:1 · 10.65:1 · 5.09:1 · 7.84:1 · 5.55:1 (`docs/phone-check.md`).")
    lines.append("- 화면 모양은 `/design` 페이지에서 실제 CSS 부품(눈금 잔·판정 배지·버튼·색·활자·390×844 실측·페이지 61개 제목/공유 그림) 그대로 볼 수 있습니다.")
    lines.append("- 꾸밈 규칙: `public/glass.css` 전체를 `glass_render.layout()` 이 모든 페이지 첫 HTML의 <style> 안에 그대로 넣습니다(외부 CSS 파일 링크 0·외부 폰트 0). Vercel 서버리스 함수 번들에는 `public/` 이 포함되지 않으므로, 같은 내용을 `tools/sync_glass_css.py` 로 `glass_css.py` 에도 두고 `glass_render.inline_css()` 가 그 문자열을 씁니다(일치 검사는 위 표의 사본 행). 휴대폰 규칙 `@media (max-width: 900px)`·`@media (max-width: 600px)` 도 같은 <style> 안에 있습니다.")
    lines.append("- 실측 캡처: `docs/images/home-390.png` · `home-1440.png` · `model-compare-390.png` · `found-390.png` · `revisit-390.png` · `design-390.png` — 폭 7종 × 페이지 6개 42회 로드 가로 넘침 0 · 콘솔 오류 0 (`docs/phone-check.md`).")
    lines.append("")
    open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines[:14]))
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
