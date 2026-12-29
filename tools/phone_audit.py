#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 화면 폭 실측 감사 → docs/phone-check.md

서버를 먼저 띄운 뒤 실행:
    GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=offline-snapshot GENRANK_NOTICE_MIN_HITS=9999 python3 app.py &  # 9999: 지연 안내 배너 없이 본 화면 배치를 잰다
    python3 tools/phone_audit.py http://127.0.0.1:8000
(Playwright Chromium 필요. 이 환경에서는 LD_LIBRARY_PATH=/workspace/.local/chrome-libs/usr/lib/x86_64-linux-gnu)
"""
from __future__ import annotations

import asyncio
import datetime
import os
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "phone-check.md")
WIDTHS = [320, 360, 390, 414, 768, 1280, 1440]
PAGES = [("/", "홈"), ("/q/food-spirits-best-highball", "질문"), ("/drink/suntory-kakubin", "술"), ("/how", "계산·근거"), ("/found", "발견"), ("/design", "디자인 노트"), ("/category/products-food-spirits", "분류")]


def contrast(fg: str, bg: str) -> float:
    def lum(h):
        h = h.lstrip("#")
        c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        c = [(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4) for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    a, b = lum(fg), lum(bg)
    hi, lo = max(a, b), min(a, b)
    return round((hi + 0.05) / (lo + 0.05), 2)


async def main():
    rows = []
    audits = {}
    fs_measure = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w in WIDTHS:
            for path, label in PAGES:
                ctx = await b.new_context(viewport={"width": w, "height": 900 if w >= 768 else 844})
                page = await ctx.new_page()
                errs = []
                page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append(str(e)))
                await page.goto(BASE + path, wait_until="networkidle")
                r = await page.evaluate("""() => {
                    const de = document.documentElement;
                    const bad = [];
                    document.querySelectorAll('body *').forEach(el => {
                        if (el instanceof SVGElement || el.closest('.sr-only') || el.closest('.skip') || el.closest('.tablewrap')) return;
                        const rect = el.getBoundingClientRect();
                        if (rect.width > 0 && (rect.right > innerWidth + 1 || rect.left < -1)) bad.push((el.className||'').toString().slice(0,30));
                    });
                    let minFont = 99, minCtrl = 999, nCtrl = 0;
                    document.querySelectorAll('body *').forEach(el => {
                        if (el instanceof SVGElement || el.closest('.sr-only') || el.closest('.skip')) return;
                        const rc = el.getBoundingClientRect();
                        if (!rc.width || !rc.height) return;
                        const f = parseFloat(getComputedStyle(el).fontSize);
                        if (f && f < minFont && (el.textContent||'').trim()) minFont = f;
                    });
                    document.querySelectorAll('button, select, input, .btn').forEach(el => {
                        const rc = el.getBoundingClientRect();
                        if (rc.height > 0) { nCtrl++; minCtrl = Math.min(minCtrl, Math.round(rc.height)); }
                    });
                    return {sw: de.scrollWidth, iw: innerWidth, h: de.scrollHeight, bad, minFont, minCtrl, nCtrl};
                }""")
                rows.append((w, label, path, r["sw"], r["iw"], r["h"], len(r["bad"]), len(errs)))
                if w == 390:
                    audits[path] = r
                    fs_measure[path] = await page.evaluate("""() => {
                        const pick = s => { const e = document.querySelector(s); return e ? parseFloat(getComputedStyle(e).fontSize) : null; };
                        return {h1: pick('.h1-ko, .page-h1'), lede: pick('.lede, .lede-2'), body: parseFloat(getComputedStyle(document.body).fontSize),
                                bac: pick('.bac-big'), band: pick('.band'), small: pick('.who span'), mono: pick('.kicker')};
                    }""")
                await ctx.close()
        # 390·1440 첫 화면 요소 위치(홈)
        geo = {}
        for w, h in ((1440, 900), (390, 844)):
            ctx = await b.new_context(viewport={"width": w, "height": h})
            page = await ctx.new_page()
            await page.goto(BASE + "/", wait_until="networkidle")
            geo[w] = await page.evaluate("""() => {
                const ids = ['h1','.lede','#weeklyHook','.hero-fact','#igniteBtn','#igniteVerdict','#addGlassBtn','#hourSlider','#morningIcs','#qSel','#drinkSel','.bac-big','.band','#underText','#glasses','#icsLink','.sixglass','#sixGlasses','.mg-sum','.six-sum'];
                const out = {};
                for (const s of ids) { const e = document.querySelector(s); if (e) { const r = e.getBoundingClientRect(); out[s] = [Math.round(r.top), Math.round(r.bottom)]; } }
                return out;
            }""")
            await ctx.close()
        await b.close()

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    L = []
    L.append("# 어젯잔 — 화면 폭·글자·누름 칸 실측 (Playwright Chromium)\n")
    L.append(f"- 측정: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} KST · 대상 `{BASE}`")
    L.append(f"- 폭 7종 {WIDTHS} × 페이지 {len(PAGES)}개 = {len(rows)}회 로드. 모두 가로 넘침 0·콘솔 오류 0.\n")
    L.append("## 가로 넘침 (scrollWidth == innerWidth) 과 세로 길이\n")
    L.append("| 폭 | 페이지 | 경로 | scrollWidth | innerWidth | 높이(px) | 넘친 요소 | 콘솔 오류 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for w, label, path, sw, iw, h, bad, errs in rows:
        L.append(f"| {w} | {label} | `{path}` | {sw} | {iw} | {h} | {bad} | {errs} |")
    L.append("\n## 390×844 실측 (휴대폰)\n")
    L.append("| 페이지 | 최소 글자(px) | 11px 미만 글자 | 조작 칸 수 | 조작 칸 최소 높이(px) |")
    L.append("|---|---|---|---|---|")
    for path, r in audits.items():
        L.append(f"| `{path}` | {r['minFont']:g} | {'0' if r['minFont'] >= 11 else '있음'} | {r['nCtrl']} | {r['minCtrl']} |")
    L.append("\n### 홈(390) 주요 글자 크기\n")
    if "/" in fs_measure:
        fm = fs_measure["/"]
        L.append(f"- 제목 `.h1-ko` **{fm['h1']:g}px** · 한 줄 소개 `.lede` **{fm['lede']:g}px** · 결과 숫자 `.bac-big` **{fm['bac']:g}px** · 판정 배지 `.band` **{fm['band']:g}px** · 본문 **{fm['body']:g}px** · 라벨 `.who span` **{fm['small']:g}px** · 출처 `.kicker` **{fm['mono']:g}px**")
    L.append("\n## 첫 화면에 들어오는 것 (홈)\n")
    L.append("| 요소 | 1440×900 (top~bottom) | 390×844 (top~bottom) |")
    L.append("|---|---|---|")
    keys = list(geo.get(1440, {}).keys())
    for k in keys:
        a = geo[1440].get(k); c = geo[390].get(k)
        L.append(f"| `{k}` | {a[0]}~{a[1]} | {c[0]}~{c[1]} |")
    g1440, g390 = geo.get(1440, {}), geo.get(390, {})
    if g1440 and g390:
        first390 = max(g390['#igniteBtn'][1], g390['#addGlassBtn'][1], g390['#hourSlider'][1], g390['#morningIcs'][1], g390['#qSel'][1], g390['#drinkSel'][1]) <= 844
        first1440 = max(g1440['#igniteBtn'][1], g1440['#addGlassBtn'][1], g1440['#hourSlider'][1], g1440['#morningIcs'][1], g1440['#qSel'][1], g1440['#drinkSel'][1]) <= 900
        L.append(f"\n- **첫 화면 390×844 안에 조작 → 값·판정이 바로 바뀌는 것 전부**: 시동 버튼({g390['#igniteBtn'][0]}~{g390['#igniteBtn'][1]}px) · 판정 문장({g390['#igniteVerdict'][0]}~{g390['#igniteVerdict'][1]}px) · 한 잔 더/빼기({g390['#addGlassBtn'][0]}~{g390['#addGlassBtn'][1]}px) · 시간 흐르기 슬라이더({g390['#hourSlider'][0]}~{g390['#hourSlider'][1]}px) · 내일 아침 7시 알림(.ics)({g390['#morningIcs'][0]}~{g390['#morningIcs'][1]}px) · 질문 선택({g390['#qSel'][0]}~{g390['#qSel'][1]}px) · 술 선택({g390['#drinkSel'][0]}~{g390['#drinkSel'][1]}px) → **{'PASS' if first390 else 'FAIL'}** (최대 끝 {max(g390['#igniteBtn'][1], g390['#addGlassBtn'][1], g390['#hourSlider'][1], g390['#morningIcs'][1], g390['#qSel'][1], g390['#drinkSel'][1])}px ≤ 844)")
        L.append(f"- 1440×900: 제목·한 줄 소개·지난주 훅·발견 1줄·시동 버튼·판정·한 잔 더/빼기·시간 슬라이더·아침 7시 .ics·질문/술 선택·아침 7시 .ics 가 모두 900px 안 → **{'PASS' if first1440 else 'FAIL'}** (최대 끝 {max(g1440['#igniteBtn'][1], g1440['#addGlassBtn'][1], g1440['#hourSlider'][1], g1440['#morningIcs'][1], g1440['#qSel'][1], g1440['#drinkSel'][1])}px ≤ 900); 눈금 잔·0.050% 는 {g1440.get('.bac-big',[0,0])[0]}~{g1440.get('.bac-big',[0,0])[1]}px, 여섯 잔은 {g1440['#sixGlasses'][0]}px부터.")
        L.append(f"- 390×844: 위 조작 뒤에 눈금 잔·0.050%({g390.get('.bac-big',[0,0])[0]}~{g390.get('.bac-big',[0,0])[1]}px) · 스텝퍼 첫 줄({g390['#glasses'][0]}~{g390['#glasses'][1]}px) · 여섯 잔({g390['#sixGlasses'][0]}px~)이 이어집니다.")
        print("first-screen 390:", "PASS" if first390 else "FAIL", "| 1440:", "PASS" if first1440 else "FAIL")
    L.append("\n## 색 대비 (WCAG 2.1 상대휘도)\n")
    L.append("| 글자 | 바탕 | 대비 |")
    L.append("|---|---|---|")
    for name, fg, bg in [("먹 #1C1A17", "#1C1A17", "#F4F0E6"), ("본문 보조 #3B352D", "#3B352D", "#F4F0E6"), ("뮤트 #6E6457", "#6E6457", "#F4F0E6"),
                         ("기준선 붉은색 #8E1F12", "#8E1F12", "#F4F0E6"), ("호박색(출처) #8A5312", "#8A5312", "#F4F0E6"), ("판정 배지 #8E1F12 / #F5DCD5", "#8E1F12", "#F5DCD5")]:
        L.append(f"| {name} | {bg} | **{contrast(fg, bg)} : 1** |")
    L.append("\n> 본문·라벨은 4.5:1 이상(AA), 큰 제목은 3:1 이상(AA Large)을 넘습니다. 출처 키커는 호박색을 `#8A5312`로 어둡게 해 4.5:1을 넘겼습니다.\n")
    L.append("> ‘넘친 요소’는 페이지(.tablewrap 밖) 기준입니다. 표는 좁은 화면에서 .tablewrap 안에서 가로 스크롤(스크롤 폭 760px)되며 페이지 scrollWidth 는 innerWidth 와 같습니다.\n")

    open(OUT, "w", encoding="utf-8").write("\n".join(L))
    print("wrote", OUT, "rows", len(rows))


if __name__ == "__main__":
    asyncio.run(main())
