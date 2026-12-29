#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 실제 화면 캡처 (README·저장소 docs/images 용)

서버를 먼저 띄운 뒤 실행:
    python3 tools/capture_images.py http://127.0.0.1:8000
"""
from __future__ import annotations

import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(APP, "docs", "images")


async def main():
    os.makedirs(IMG, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()

        # ---- 390×844 (휴대폰) ----
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        page = await ctx.new_page()
        await page.goto(BASE + "/", wait_until="networkidle")
        await page.screenshot(path=os.path.join(IMG, "home-390.png"))
        await page.screenshot(path=os.path.join(APP, "preview_home_390.png"))
        await page.screenshot(path=os.path.join(APP, "preview_home_full_390.png"), full_page=True)
        # 시동 버튼 2초 꾹 누르기 → 점검 결과 (잠김)
        box = await page.locator("#igniteBtn").bounding_box()
        await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        await page.mouse.down()
        await page.wait_for_timeout(2100)
        await page.mouse.up()
        await page.wait_for_timeout(120)
        await page.screenshot(path=os.path.join(IMG, "ignite-checked-390.png"))
        # 시간 슬라이더로 4시간 → 0.020% 시동 열림
        await page.evaluate("() => { const s=document.getElementById('hourSlider'); s.value='4'; s.dispatchEvent(new Event('input',{bubbles:true})); }")
        await page.wait_for_timeout(150)
        await page.screenshot(path=os.path.join(IMG, "ignite-open-390.png"))
        el = page.locator("#compare")
        await el.screenshot(path=os.path.join(IMG, "model-compare-390.png"))
        await page.goto(BASE + "/found", wait_until="networkidle")
        await page.screenshot(path=os.path.join(IMG, "found-390.png"))
        await page.screenshot(path=os.path.join(APP, "preview_found_390.png"))
        await page.goto(BASE + "/q/food-spirits-best-highball", wait_until="networkidle")
        await page.screenshot(path=os.path.join(APP, "preview_q_390.png"))
        await page.goto(BASE + "/design", wait_until="networkidle")
        await page.screenshot(path=os.path.join(IMG, "design-390.png"))
        await page.screenshot(path=os.path.join(APP, "preview_design_390.png"))
        await ctx.close()

        # ---- 1440×900 (데스크톱) ----
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        page = await ctx.new_page()
        await page.goto(BASE + "/", wait_until="networkidle")
        await page.screenshot(path=os.path.join(IMG, "home-1440.png"))
        await page.screenshot(path=os.path.join(APP, "preview_home_1440.png"))
        await page.screenshot(path=os.path.join(APP, "preview_home_full_1440.png"), full_page=True)
        el = page.locator("#compare")
        await el.screenshot(path=os.path.join(IMG, "model-compare-1440.png"))
        await page.goto(BASE + "/found", wait_until="networkidle")
        await page.screenshot(path=os.path.join(IMG, "found-1440.png"))
        await page.screenshot(path=os.path.join(APP, "preview_found_1440.png"))
        await page.goto(BASE + "/q/food-spirits-best-highball", wait_until="networkidle")
        await page.screenshot(path=os.path.join(APP, "preview_q_1440.png"))
        await page.goto(BASE + "/drink/suntory-kakubin", wait_until="networkidle")
        await page.screenshot(path=os.path.join(APP, "preview_drink_1440.png"))
        await page.goto(BASE + "/how", wait_until="networkidle")
        await page.screenshot(path=os.path.join(APP, "preview_how_1440.png"))
        await page.goto(BASE + "/category/products-food-spirits", wait_until="networkidle")
        await page.screenshot(path=os.path.join(APP, "preview_cat_1440.png"))
        await page.goto(BASE + "/design", wait_until="networkidle")
        await page.screenshot(path=os.path.join(IMG, "design-1440.png"))
        await page.screenshot(path=os.path.join(APP, "preview_design_1440.png"))
        await ctx.close()

        # ---- 「어젯잔 저장」 → 질문 없는 / 재방문 (390) ----
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        page = await ctx.new_page()
        await page.goto(BASE + "/", wait_until="networkidle")
        # v14-2: 자동 저장 — 조작하면 localStorage 에 바로 저장된다 (저장 버튼 없음)
        await page.fill("#glasses", "6")
        await page.fill("#hours", "1")
        await page.click(".seg-btn[data-sex='f']")
        await page.wait_for_timeout(200)
        await page.goto(BASE + "/", wait_until="networkidle")
        await page.wait_for_timeout(300)
        note = await page.evaluate("() => [document.getElementById('bacNow').textContent, document.getElementById('savedNote').textContent]")
        print("revisit:", note)
        await page.screenshot(path=os.path.join(IMG, "revisit-390.png"))
        await page.screenshot(path=os.path.join(APP, "preview_revisit_390.png"))
        await ctx.close()
        await b.close()
    print("captured ->", IMG)


asyncio.run(main())
