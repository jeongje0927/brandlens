#!/usr/bin/env python3
"""BrandLens Allocator OG 이미지(public/og.png, 1200x630) 생성 스크립트 — 에디토리얼 리포트 톤.

따뜻한 종이(#FAFAF7) · 잉크(#18181B) · 1px 괘선 · 딥 포레스트(#14532D)/딥 테라코타(#C2410C).
그라데이션·글래스 효과 없음. Pillow 로 정적 카드 1장을 그린다.
    python3 tools/make_og.py
"""
from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "public", "og.png"))
FONT_REG = os.environ.get("BRANDLENS_OG_FONT", "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf")
FONT_SERIF = os.environ.get("BRANDLENS_OG_SERIF", "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf")
W, H = 1200, 630

PAPER = (250, 250, 247)
INK = (24, 24, 27)
INK2 = (63, 63, 70)
MUTED = (113, 113, 122)
RULE = (228, 228, 231)
FOREST = (20, 83, 45)
TERRA = (194, 65, 12)
WHITE = (255, 255, 255)


def font(size: int, serif: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_SERIF if (serif and os.path.exists(FONT_SERIF)) else FONT_REG
    return ImageFont.truetype(path, size)


def bold(draw: ImageDraw.ImageDraw, xy, text, fnt, fill, stroke=1):
    x, y = xy
    draw.text((x, y), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=fill)


def main():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 상단 딥 포레스트 띠 + 하단 이중 괘선
    d.rectangle((0, 0, W, 14), fill=FOREST)
    d.line((56, 14, W - 56, 14), fill=INK, width=1)
    d.line((56, H - 64, W - 56, H - 64), fill=INK, width=1)

    # 브랜드 마크 (텍스트 라인 4줄, 흰색·테라코타)
    mx, my, ms = 56, 54, 54
    d.rectangle((mx, my, mx + ms, my + ms), fill=FOREST)
    d.rectangle((mx + 9, my + 10, mx + 45, my + 15), fill=PAPER)
    d.rectangle((mx + 9, my + 22, mx + 33, my + 27), fill=PAPER)
    d.rectangle((mx + 9, my + 34, mx + 41, my + 39), fill=PAPER)
    d.rectangle((mx + 9, my + 44, mx + 25, my + 47), fill=TERRA)

    bold(d, (126, 50), "BrandLens", font(52, serif=True), INK, stroke=1)
    d.text((130, 112), "ALLOCATOR", font=font(17), fill=TERRA)
    d.line((130, 138, 252, 138), fill=TERRA, width=2)

    # 키커
    d.text((56, 158), "GENRANK.COM API v2 · AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터", font=font(17), fill=FOREST)

    # 헤드라인
    bold(d, (56, 196), "매주 월요일 오전 9시, 이번 주 홍보 예산 200만 원을", font(40, serif=True), INK, stroke=1)
    bold(d, (56, 250), "어디에 쓸지 정하는 배분표", font(40, serif=True), INK, stroke=1)
    d.text((56, 312), "빠진 출처 도메인 쟁탈 ROI · 약세 지역 상권 · 경쟁사 역전 질문에", font=font(20), fill=INK2)
    d.text((56, 342), "GenRank.com 실제 데이터로 매체별·지역별 집행 금액을 계산하고 .ics·.md에 반영", font=font(20), fill=INK2)

    # 우측 미니 배분표 (에디토리얼 테이블)
    bx, by, bw, bh = 760, 56, 384, 424
    d.rectangle((bx, by, bx + bw, by + bh), fill=WHITE, outline=INK, width=1)
    d.rectangle((bx, by, bx + bw, by + 14), fill=INK)
    d.text((bx + 18, by + 28), "WEEKLY ALLOCATION", font=font(12), fill=FOREST)
    bold(d, (bx + 18, by + 48), "200만 원 배분표", font(24, serif=True), INK, stroke=1)
    d.line((bx + 18, by + 86, bx + bw - 18, by + 86), fill=INK, width=1)
    rows = [
        ("매체 쟁탈 예산", "1,200,000원", "60%", FOREST),
        ("지역 상권 타깃", "400,000원", "20%", TERRA),
        ("경쟁사 역전", "400,000원", "20%", INK2),
    ]
    yy = by + 100
    for label, amt, pct, col in rows:
        d.rectangle((bx + 18, yy + 4, bx + 30, yy + 16), fill=col)
        d.text((bx + 40, yy), label, font=font(18), fill=INK2)
        bold(d, (bx + 40, yy + 26), amt, font(22), INK, stroke=1)
        d.text((bx + bw - 70, yy + 4), pct, font=font(20), fill=MUTED)
        d.line((bx + 18, yy + 66, bx + bw - 18, yy + 66), fill=RULE, width=1)
        yy += 78
    # 비중 바
    bar_x, bar_y, bar_w = bx + 18, yy + 6, bw - 36
    d.rectangle((bx + 18, yy + 6, bx + bar_w, yy + 30), fill=PAPER)
    d.rectangle((bar_x, bar_y, bar_x + int(bar_w * 0.60), bar_y + 24), fill=FOREST)
    d.rectangle((bar_x + int(bar_w * 0.60), bar_y, bar_x + int(bar_w * 0.80), bar_y + 24), fill=TERRA)
    d.rectangle((bar_x + int(bar_w * 0.80), bar_y, bar_x + bar_w, bar_y + 24), fill=INK2)
    d.text((bx + 18, yy + 46), "합계 2,000,000원 = 100% · 측정 주 2026년 12월 20일 주", font=font(14), fill=MUTED)

    # 하단: 출처 + URL
    d.text((56, H - 46), "출처: GenRank.com · GenRank.com API v2 · BrandLens 배분 금액은 자체 분석(공식 지표 아님)", font=font(15), fill=MUTED)
    url = "brandlens-jeongje0927.vercel.app"
    uw = d.textlength(url, font=font(17))
    bold(d, (W - 56 - int(uw), H - 48), url, font(17), FOREST, stroke=0)

    img.save(OUT, "PNG", optimize=True)
    print("saved", OUT, os.path.getsize(OUT))


if __name__ == "__main__":
    main()
