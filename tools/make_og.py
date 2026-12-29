#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 OG 이미지(1200×630) 생성 — public/og/*.png

사용법 (work_genrank_app 폴더에서):
    GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=offline-snapshot \
        python3 tools/make_og.py            # 스냅샷으로 56장 생성
"""
from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)
OUT_DIR = os.path.join(APP_DIR, "public", "og")

FONT_REG = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
FONT_SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
FONT_MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"

PAPER = (244, 240, 230)
PAPER3 = (251, 248, 240)
INK = (28, 26, 23)
INK2 = (59, 53, 45)
MUTED = (110, 100, 87)
RULE = (213, 204, 186)
AMBER = (184, 115, 31)
RED = (142, 31, 18)
W = 1200
H = 630
WEEK_LABEL = [""]


def font(size: int, kind: str = "sans"):
    path = FONT_SERIF if kind == "serif" else (FONT_MONO if kind == "mono" else FONT_REG)
    if not os.path.exists(path):
        path = FONT_REG
    return ImageFont.truetype(path, size)


def wrap(draw, text, f, width):
    words = list(text)
    lines, cur = [], ""
    for ch in words:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        if draw.textlength(cur + ch, font=f) > width and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def draw_glass(d, x0=860, y0=118, w_top=150, w_bot=110, h=420, level=0.5):
    cx = x0 + w_top / 2

    def lr(y):
        t = (y - y0) / h
        hw = (w_top + (w_bot - w_top) * t) / 2
        return cx - hw, cx + hw

    l_top, r_top = lr(y0)
    l_bot, r_bot = lr(y0 + h)
    d.polygon([(l_top, y0), (r_top, y0), (r_bot, y0 + h), (l_bot, y0 + h)], fill=PAPER3)
    yl = y0 + h - level * h
    ll, rl = lr(yl)
    d.polygon([(ll, yl), (rl, yl), (r_bot, y0 + h), (l_bot, y0 + h)], fill=(200, 134, 42))
    d.line([(l_top, y0), (r_top, y0), (r_bot, y0 + h), (l_bot, y0 + h), (l_top, y0)], fill=INK, width=5)
    for val, col in ((0.08, RED), (0.03, RED)):
        y = y0 + h - val / 0.10 * h
        xl, xr = lr(y)
        x = xl - 26
        while x < xr + 26:
            d.line([(x, y), (min(x + 14, xr + 26), y)], fill=col, width=3)
            x += 24
        d.text((xr + 32, y - 11), f"{val:.2f} " + ("면허취소" if val > 0.05 else "면허정지"), font=font(19, "mono"), fill=col)
    d.text((l_bot - 4, y0 + h + 14), "혈중알코올", font=font(18, "mono"), fill=MUTED)


def base_card(kicker, title_lines, sub_lines, level=0.5, title_size=70):
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=INK)
    d.text((70, 48), kicker, font=font(20, "mono"), fill=AMBER)
    y = 96
    f = font(title_size, "serif")
    for ln in title_lines:
        d.text((70, y), ln, font=f, fill=INK, stroke_width=1, stroke_fill=INK)
        y += int(title_size * 1.22)
    y += 8
    for ln, sz, col in sub_lines:
        ff = font(sz, "sans")
        for part in wrap(d, ln, ff, 690):
            d.text((70, y), part, font=ff, fill=col)
            y += int(sz * 1.42)
    draw_glass(d, level=level)
    d.line([(70, H - 66), (W - 70, H - 66)], fill=RULE, width=2)
    # 측정 주 라벨은 main() 이 이번 주 스냅샷에서 채운다 (WEEK_LABEL[0])
    wk_txt = WEEK_LABEL[0] or "확인 중"
    d.text((70, H - 52), f"출처: GenRank.com · 측정 주 {wk_txt} · 도수는 제품 표기", font=font(19, "mono"), fill=MUTED)
    return img


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    import glass_engine as ge
    from glass_render import week_label

    st = ge.state()
    wk = week_label(st["week"])
    WEEK_LABEL[0] = wk
    n = 0

    # 홈
    base_card(
        f"출처: GenRank.com · {wk}",
        ["어젯잔"],
        [("어제 마신 그 잔, 지금 시동이 걸리나.", 32, INK2),
         ("2초 꾹 누르는 시동 버튼 — 잠김·열림. 잔에 그어진 두 선은 0.03% 면허정지 · 0.08% 면허취소.", 22, MUTED)],
    ).save(os.path.join(OUT_DIR, "home.png")); n += 1

    base_card(
        "어젯잔 · 계산 방법과 근거",
        ["계산식과 법 기준"],
        [("Widmark(1932) 식 · r 남 0.68·여 0.55 · 시간당 0.015%p", 26, INK2),
         ("도로교통법 제44조④(0.03%) · 시행규칙 별표 28(정지·취소) · 제148조의2③(처벌)", 22, MUTED)],
    ).save(os.path.join(OUT_DIR, "how.png")); n += 1

    # 발견 (/found) — 이번 주 숫자로
    try:
        s6 = ge.six_glass_summary(st)
        nd = ge.non_drink_top1(st)
        cs = ge.citation_stats(st)
        mx = s6["max"]
        base_card(
            f"어젯잔 · 데이터에서 찾은 것 · {wk}",
            ["데이터에서 찾은 것"],
            [(f"AI 6곳의 1위를 한 잔씩 다 따르면 질문 {s6['n']}개 중 {s6['n_ge08']}개가 면허취소 0.08% 이상 — 최고 {mx['total_bac']:.3f}%", 25, INK2),
             (f"1위 {nd['n_top1']}개 중 {nd['n']}개는 술이 아니다 · 인용 출처 {cs['citations']}건 중 {cs['naver_total']}건({cs['naver_pct']}%)이 네이버 블로그·카페", 21, MUTED)],
            title_size=64,
        ).save(os.path.join(OUT_DIR, "found.png")); n += 1
    except Exception as e:  # pragma: no cover
        print("found.png skipped:", e)

    # 디자인 노트 (/design)
    base_card(
        "어젯잔 · 디자인 노트",
        ["디자인 노트"],
        [("종이 #F4F0E6 · 먹 #1C1A17 · 호박 #C8862A — 세 가지 뜻만", 27, INK2),
         ("그라데이션 0 · 그림자 0 · 둥근 모서리 0 · 이모지 0 — public/glass.css", 22, MUTED)],
    ).save(os.path.join(OUT_DIR, "design.png")); n += 1

    # 분류 3개 (/category/{key})
    for key, lbl in (("products-food-spirits", "위스키·증류주"), ("products-food-beer", "맥주"), ("products-food-wine", "와인")):
        qs = [q for q in st["questions"] if q.get("cat_key") == key]
        tops = []
        for q in qs:
            for m in q["models"]:
                nm = m.get("top_name")
                if nm and nm not in tops:
                    tops.append(nm)
        base_card(
            f"어젯잔 · {wk}",
            [lbl],
            [(f"AI 6곳이 1위로 꼽은 술 — 질문 {len(qs)}개", 28, INK2),
             (" · ".join(tops[:5]) + (" …" if len(tops) > 5 else ""), 22, MUTED)],
        ).save(os.path.join(OUT_DIR, f"cat-{key}.png")); n += 1

    for q in st["questions"]:
        tops = []
        for m in q["models"]:
            nm = m.get("top_name")
            if nm and nm not in tops:
                tops.append(nm)
        sub = " · ".join(tops[:4])
        base_card(
            f"GenRank.com 질문 · {wk}",
            wrap(ImageDraw.Draw(Image.new("RGB", (10, 10))), f"“{q['text']}”", font(46, "serif"), 660),
            [("AI 6곳의 1위: " + sub, 24, INK2), ("술 이름을 누르면 잔에 따릅니다.", 21, MUTED)],
            title_size=46,
        ).save(os.path.join(OUT_DIR, f"q-{q['slug']}.png")); n += 1

    from glass_data import DRINK_BY_ID
    for d in st["drinks"]:
        if d["top1"] <= 0:
            continue
        c1 = ge.calc(70, "m", d["id"], 1, 0)
        base_card(
            f"어젯잔 · {wk}",
            [d["name"]],
            [(f"{d['abv']:g}% · 한 잔 {d['serving_ml']}mL · 순수 알코올 {c1['per_glass_grams']:g}g", 27, INK2),
             (f"70kg 남성이 한 잔 마시면 {c1['bac_peak']:.3f}% — 면허정지 기준 0.03%", 21, MUTED)],
            level=min(1.0, c1["bac_peak"] / 0.10),
            title_size=52,
        ).save(os.path.join(OUT_DIR, f"d-{d['id']}.png")); n += 1

    # 이번 주에 없는 질문·술의 옛 OG 그림은 지운다 (사이트맵·og:image 와 파일 1:1)
    keep = {"home.png", "how.png", "found.png", "design.png"}
    keep |= {f"cat-{k}.png" for k in ("products-food-spirits", "products-food-beer", "products-food-wine")}
    keep |= {f"q-{q['slug']}.png" for q in st["questions"]}
    keep |= {f"d-{d['id']}.png" for d in st["drinks"] if d.get("top1", 0) > 0}
    removed = 0
    for fn in os.listdir(OUT_DIR):
        if fn.endswith(".png") and fn not in keep:
            os.remove(os.path.join(OUT_DIR, fn))
            removed += 1
    print("wrote", n, "og images to", OUT_DIR, "· removed stale", removed)


if __name__ == "__main__":
    main()
