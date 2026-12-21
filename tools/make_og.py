#!/usr/bin/env python3
"""BrandLens OG 이미지(public/og.png, 1200x630) 생성 스크립트.

Pillow 로 그리는 정적 브랜드 카드. 페이지별 og:image 로 공통 사용한다.
    python3 tools/make_og.py
"""
from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "public", "og.png"))
FONT_PATH = os.environ.get("BRANDLENS_OG_FONT", "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf")
W, H = 1200, 630

NAVY_TOP = (13, 17, 42)
NAVY_BOTTOM = (31, 40, 78)
AMBER = (255, 176, 32)
ORANGE = (249, 115, 22)
BLUE = (96, 165, 250)
WHITE = (255, 255, 255)
SOFT = (203, 213, 255)
MUTED = (148, 163, 184)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size)


def bold_text(draw: ImageDraw.ImageDraw, xy, text, fnt, fill, stroke=1):
    """단일 weight CJK 폰트를 굵게 보이도록 stroke 를 겹쳐 그린다."""
    x, y = xy
    draw.text((x, y), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=fill)


def main():
    img = Image.new("RGB", (W, H), NAVY_TOP)
    px = img.load()
    # 세로 그라데이션
    for y in range(H):
        t = y / (H - 1)
        r = int(NAVY_TOP[0] + (NAVY_BOTTOM[0] - NAVY_TOP[0]) * t)
        g = int(NAVY_TOP[1] + (NAVY_BOTTOM[1] - NAVY_TOP[1]) * t)
        b = int(NAVY_TOP[2] + (NAVY_BOTTOM[2] - NAVY_TOP[2]) * t)
        for x in range(W):
            px[x, y] = (r, g, b)

    # 왼쪽 상단 앰버 글로우
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((520, -260, 1120, 340), fill=(120, 74, 10))
    gd.ellipse((-180, 380, 420, 900), fill=(16, 38, 100))
    glow = glow.filter(ImageFilter.GaussianBlur(150))
    img = Image.blend(img, Image.eval(glow, lambda v: v), 0.0)
    # blend 로는 덧셈이 안 되므로 screen 합성
    from PIL import ImageChops
    img = ImageChops.screen(img, glow)

    draw = ImageDraw.Draw(img)

    # 은은한 그리드 점
    for gy in range(40, H, 40):
        for gx in range(40, W, 40):
            draw.point((gx, gy), fill=(52, 62, 108))

    # 브랜드 마크 (돋보기)
    mx, my, ms = 64, 56, 96
    draw.rounded_rectangle((mx, my, mx + ms, my + ms), radius=26, fill=(20, 24, 47), outline=(58, 70, 128), width=2)
    cx, cy, cr = mx + 42, my + 42, 22
    draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), outline=AMBER, width=9)
    draw.line((cx + 15, cy + 15, cx + 30, cy + 30), fill=ORANGE, width=10)
    draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=BLUE)

    # 타이틀
    bold_text(draw, (182, 62), "BrandLens", font(84), WHITE, stroke=2)
    draw.text((188, 162), "AI 검색 브랜드 진단 · 월요 마케팅 실행 브리프", font=font(30), fill=SOFT)

    # 핵심 문장
    bold_text(draw, (64, 238), "매주 월요일 오전 9시, 주간 마케팅 회의 15분 전.", font(40), WHITE, stroke=1)
    draw.text((64, 296), "1인·소규모 F&B 브랜드 마케터·대표를 위한 30초 주간 실행 브리핑.", font=font(28), fill=SOFT)

    # 기능 불릿 (2 x 3)
    items = [
        ("AI 답변 노출률", "6개 AI 서비스 4주 추적"),
        ("질문별 승패", "공백·열세 질문 즉시 확인"),
        ("빠진 출처 도메인", "인용 공백 + 매체별 브리프"),
        ("지역 상권 온도차", "서울·경기·부산 격차 분석"),
        ("주간 실행 캘린더", ".ics 로 화~금 일정 등록"),
        ("GenRank.com 연결", "브랜드·질문 원문 바로가기"),
    ]
    x0, y0 = 64, 368
    for i, (t1, t2) in enumerate(items):
        col, row = i % 3, i // 3
        bx = x0 + col * 372
        by = y0 + row * 96
        draw.rounded_rectangle((bx, by, bx + 348, by + 78), radius=16, fill=(24, 31, 66), outline=(64, 78, 142), width=2)
        draw.ellipse((bx + 18, by + 30, bx + 34, by + 46), fill=AMBER)
        bold_text(draw, (bx + 46, by + 12), t1, font(25), WHITE, stroke=1)
        draw.text((bx + 46, by + 46), t2, font=font(19), fill=MUTED)

    # 우측 상단 출처 뱃지
    badge = "출처: GenRank.com"
    bf = font(24)
    tw = draw.textlength(badge, font=bf)
    bx1 = W - 56 - int(tw) - 44
    draw.rounded_rectangle((bx1, 58, W - 56, 106), radius=24, fill=(42, 34, 14), outline=AMBER, width=2)
    draw.text((bx1 + 22, 66), badge, font=bf, fill=AMBER)

    # 하단 바
    draw.line((56, 566, W - 56, 566), fill=(58, 70, 128), width=2)
    note = "GenRank.com API v2 · 출처: GenRank.com · BrandLens 자체 분석(공식 지수 아님)"
    draw.text((64, 584), note, font=font(17), fill=MUTED)
    url = "brandlens-jeongje0927.vercel.app"
    uw = draw.textlength(url, font=font(19))
    nx = 64 + draw.textlength(note, font=font(17)) + 24
    if nx + uw > W - 56:
        raise SystemExit("bottom line overlap: %d + %d" % (nx, uw))
    bold_text(draw, (W - 64 - int(uw), 582), url, font(19), AMBER, stroke=1)

    img.save(OUT, "PNG", optimize=True)
    print("saved", OUT, os.path.getsize(OUT))


if __name__ == "__main__":
    main()
