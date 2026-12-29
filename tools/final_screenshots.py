#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 v14 — 390×844 실측 스크린샷 (배포 URL·로컬 어디든) → 지정 폴더에 저장

    python3 tools/final_screenshots.py http://127.0.0.1:8000 /workspace/downloads/contests/genrank genrank_1229_v14_local
    python3 tools/final_screenshots.py https://brandlens-jeongje0927.vercel.app /workspace/downloads/contests/genrank genrank_1229_v14_live
"""
from __future__ import annotations

import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/contests/genrank"
PREFIX = sys.argv[3] if len(sys.argv) > 3 else "genrank_1229_v14"


async def hold_ignite(page, ms=2100):
    box = await page.locator("#igniteBtn").bounding_box()
    await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    await page.mouse.down()
    await page.wait_for_timeout(ms)
    await page.mouse.up()
    await page.wait_for_timeout(150)


async def main():
    os.makedirs(OUT, exist_ok=True)
    out = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        # ---- 390×844 ----
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        page = await ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(str(e)))
        await page.goto(BASE + "/", wait_until="networkidle")
        f = os.path.join(OUT, f"{PREFIX}_home_390_locked.png")
        await page.screenshot(path=f); out.append(f)
        # 2초 꾹 → 시동 점검 (잠김)
        await hold_ignite(page)
        f = os.path.join(OUT, f"{PREFIX}_home_390_ignite_checked.png")
        await page.screenshot(path=f); out.append(f)
        checked = await page.evaluate("() => window.__igniteChecked || null")
        # 시간 슬라이더 4시간 → 0.020% 시동 열림
        await page.evaluate("() => { const s=document.getElementById('hourSlider'); s.value='4'; s.dispatchEvent(new Event('input',{bubbles:true})); }")
        await page.wait_for_timeout(200)
        f = os.path.join(OUT, f"{PREFIX}_home_390_open.png")
        await page.screenshot(path=f); out.append(f)
        open_state = await page.evaluate("() => [document.getElementById('igniteWord').textContent, document.getElementById('igniteBac').textContent, document.getElementById('igniteVerdict').textContent]")
        # 자동 저장 → 질문 없는 / 재방문
        await page.goto(BASE + "/", wait_until="networkidle")
        await page.wait_for_timeout(300)
        revisit = await page.evaluate("() => [document.getElementById('savedNote').textContent, document.getElementById('savedNote').hidden]")
        f = os.path.join(OUT, f"{PREFIX}_home_390_revisit.png")
        await page.screenshot(path=f); out.append(f)
        # 여섯 잔 (잔 행 API 수치)
        await page.goto(BASE + "/", wait_until="networkidle")
        el = page.locator("#compare")
        await el.scroll_into_view_if_needed()
        await page.wait_for_timeout(120)
        f = os.path.join(OUT, f"{PREFIX}_six_390.png")
        await el.screenshot(path=f); out.append(f)
        # /found, /design
        await page.goto(BASE + "/found", wait_until="networkidle")
        f = os.path.join(OUT, f"{PREFIX}_found_390.png")
        await page.screenshot(path=f); out.append(f)
        await page.goto(BASE + "/design", wait_until="networkidle")
        f = os.path.join(OUT, f"{PREFIX}_design_390.png")
        await page.screenshot(path=f); out.append(f)
        el = page.locator(".ignite-samples")
        await el.scroll_into_view_if_needed()
        await page.wait_for_timeout(100)
        f = os.path.join(OUT, f"{PREFIX}_design_ignite_states_390.png")
        await el.screenshot(path=f); out.append(f)
        await ctx.close()

        # ---- 1440×900 ----
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        page = await ctx.new_page()
        await page.goto(BASE + "/", wait_until="networkidle")
        f = os.path.join(OUT, f"{PREFIX}_home_1440.png")
        await page.screenshot(path=f); out.append(f)
        await ctx.close()
        await b.close()
    print("checked:", checked)
    print("open:", open_state)
    print("revisit:", revisit)
    print("console errors:", errs)
    print("saved:")
    for f in out:
        print("  ", f)


asyncio.run(main())
