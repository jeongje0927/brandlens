#!/usr/bin/env python3
"""왜 우리만 빠졌지? — AI 답변 역추적기 OG 이미지(public/og.png, 1200x630) 생성 스크립트.

따뜻한 종이(#FAFAF7) · 잉크(#18181B) · 1px 괘선 · 딥 포레스트(#14532D, 포함) · 딥 테라코타(#B4330B, 누락·강조).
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
FONT_MONO = os.environ.get("BRANDLENS_OG_MONO", "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf")
W, H = 1200, 630

PAPER = (250, 250, 247)
INK = (24, 24, 27)
INK2 = (63, 63, 70)
MUTED = (113, 113, 122)
RULE = (228, 228, 231)
RULE2 = (201, 201, 206)
FOREST = (20, 83, 45)
FOREST_SOFT = (232, 240, 233)
STAMP = (180, 51, 11)
STAMP_SOFT = (251, 237, 230)
WHITE = (255, 255, 255)


def font(size: int, kind: str = "sans") -> ImageFont.FreeTypeFont:
    path = FONT_SERIF if kind == "serif" else (FONT_MONO if kind == "mono" else FONT_REG)
    if not os.path.exists(path):
        path = FONT_REG
    return ImageFont.truetype(path, size)


def text_bold(d: ImageDraw.ImageDraw, xy, text, fnt, fill, stroke=1):
    x, y = xy
    d.text((x, y), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=fill)


def fit_text(d: ImageDraw.ImageDraw, text: str, kind: str, size: int, max_w: int, stroke: int = 1) -> ImageFont.FreeTypeFont:
    while size > 12:
        f = font(size, kind)
        box = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
        if box[2] - box[0] <= max_w:
            return f
        size -= 1
    return font(size, kind)


def main():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 상단 잉크 띠 + 하단 괘선
    d.rectangle((0, 0, W, 12), fill=INK)
    d.line((56, H - 66, W - 56, H - 66), fill=INK, width=1)

    # 로고 마크 (잉크 사각 + 종이색 줄 + 테라코타 사각)
    mx, my, ms = 56, 46, 52
    d.rectangle((mx, my, mx + ms, my + ms), fill=INK)
    d.rectangle((mx + 9, my + 10, mx + 35, my + 15), fill=PAPER)
    d.rectangle((mx + 9, my + 22, mx + 43, my + 27), fill=PAPER)
    d.rectangle((mx + 9, my + 34, mx + 26, my + 39), fill=PAPER)
    d.rectangle((mx + 33, my + 33, mx + 43, my + 43), fill=STAMP)

    text_bold(d, (122, 38), "왜 우리만 빠졌지?", font(40, "serif"), INK)
    d.text((124, 92), "AI 답변 역추적기", font=font(16, "mono"), fill=STAMP)

    # 우측 상단 측정 주 + 출처
    d.text((W - 56 - 268, 52), "측정 주 2026.12.20 · 완료", font=font(14, "mono"), fill=INK2)
    d.rectangle((W - 56 - 190, 78, W - 56, 106), outline=INK, width=2)
    text_bold(d, (W - 56 - 180, 83), "■ 출처: GenRank.com", font(13, "mono"), INK, stroke=0)

    # 판정 헤드라인
    d.rectangle((56, 148, 118, 176), fill=STAMP)
    text_bold(d, (66, 152), "판정", font(14), WHITE, stroke=0)
    d.text((130, 154), "측정 주 2026년 12월 20일 주 · 완료 · 전주 5/6 → 4/6", font=font(15, "mono"), fill=MUTED)

    head = "AI 6곳 중 2곳이 스타벅스를 뺐습니다."
    f_head = fit_text(d, head, "serif", 62, W - 112, stroke=1)
    # '2'만 테라코타로: 앞/뒤 분리
    pre, num, post = "AI 6곳 중 ", "2", "곳이 스타벅스를 뺐습니다."
    x = 56
    y = 188
    for seg, col in ((pre, INK), (num, STAMP), (post, INK)):
        d.text((x, y), seg, font=f_head, fill=col, stroke_width=1, stroke_fill=col)
        x += d.textlength(seg, font=f_head)
    d.line((56, 272, 56 + d.textlength("스타벅스", font=f_head) + 10, 272), fill=STAMP, width=4)

    sub = "대신 1위로 부른 브랜드: Claude Haiku 5.5 → La Colombe · GPT-6 Luna → 프릳츠"
    d.text((56, 292), sub, font=font(19), fill=INK)
    d.text((56, 324), "우리를 뺀 2곳의 인용 11건 중 한국어 도메인 2건, 해외 도메인 9건 — 원인 매체는 ‘목록·랭킹 리뷰 매체’ 8곳",
           font=font(16), fill=INK2)

    # 6개 AI 스탬프
    marks = [("Claude Haiku 5.5", "누락", False), ("Gemini 3.5 Flash-Lite", "포함", True), ("GPT-6 Luna", "누락", False),
             ("Google AI Overviews", "포함", True), ("Naver AI Tab", "포함", True), ("Naver AI Briefing", "포함", True)]
    x0, y0, bw, bh, gap = 56, 368, 174, 150, 8
    for i, (name, mark, inc) in enumerate(marks):
        bx = x0 + i * (bw + gap)
        col = FOREST if inc else STAMP
        bg = WHITE if inc else STAMP_SOFT
        d.rectangle((bx, y0, bx + bw, y0 + bh), fill=bg, outline=RULE2, width=1)
        d.rectangle((bx, y0, bx + bw, y0 + 5), fill=col)
        text_bold(d, (bx + 10, y0 + 14), name, fit_text(d, name, "sans", 15, bw - 20), INK)
        # 스탬프 박스
        sx, sy = bx + 10, y0 + 48
        fw = d.textlength(mark, font=font(28, "serif")) + 22
        d.rectangle((sx, sy, sx + fw, sy + 44), outline=col, width=3)
        text_bold(d, (sx + 11, sy + 4), mark, font(28, "serif"), col)
        if inc:
            d.text((bx + 10, y0 + 108), "우리 1위" if i in (1, 3, 4) else "우리 5위", font=font(14), fill=INK2)
        else:
            alt = "대신 1위 La Colombe" if i == 0 else "대신 1위 프릳츠"
            d.text((bx + 10, y0 + 108), alt, font=font(14), fill=INK2)

    # 하단
    d.text((56, H - 48), "질문 → 빠진 AI → 대신 부른 경쟁사 → 원인 출처 매체 → 우리가 없는 자리", font=font(15), fill=INK)
    d.text((W - 56 - d.textlength("GenRank.com API v2 · 출처: GenRank.com", font=font(13, "mono")), H - 46),
           "GenRank.com API v2 · 출처: GenRank.com", font=font(13, "mono"), fill=MUTED)

    img.save(OUT, "PNG", optimize=True)
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
