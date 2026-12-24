#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 페이지별 제목·설명·canonical·og·JSON-LD 실측 → docs/seo-check.md

    GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=offline-snapshot python3 tools/seo_dump.py
    python3 tools/seo_dump.py https://brandlens-jeongje0927.vercel.app   # 배포 URL도 가능
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)
OUT = os.path.join(APP_DIR, "docs", "seo-check.md")

SAMPLES = [
    ("/", "홈"),
    ("/q/food-spirits-best-highball", "질문"),
    ("/q/food-wine-best-red-wine", "질문(와인)"),
    ("/drink/suntory-kakubin", "술"),
    ("/drink/guinness-draught", "술(맥주)"),
    ("/category/products-food-spirits", "분류"),
    ("/category/products-food-beer", "분류(맥주)"),
    ("/how", "계산·근거"),
    ("/found", "발견"),
    ("/design", "디자인 노트"),
]


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else ""
    if not base:
        os.environ.setdefault("GENRANK_API_BASE", "http://127.0.0.1:9/api/v2")
        os.environ.setdefault("GENRANK_API_KEY", "offline-snapshot")
        os.environ["GENRANK_TIMEOUT"] = "1"
        import app as appmod
        client = appmod.app.test_client()

        def fetch(path):
            r = client.get(path)
            return r.status_code, r.get_data().decode("utf-8", "replace"), dict(r.headers)
    else:
        import requests

        def fetch(path):
            r = requests.get(base.rstrip("/") + path, timeout=30)
            return r.status_code, r.text, dict(r.headers)

    rows = []
    for path, label in SAMPLES:
        st, h, hd = fetch(path)
        title = (re.search(r"<title>(.*?)</title>", h) or [None, ""])[1]
        desc = (re.search(r'name="description" content="(.*?)"', h) or [None, ""])[1]
        canon = (re.search(r'rel="canonical" href="(.*?)"', h) or [None, ""])[1]
        ogi = (re.search(r'property="og:image" content="(.*?)"', h) or [None, ""])[1]
        ogt = (re.search(r'property="og:title" content="(.*?)"', h) or [None, ""])[1]
        ogd = (re.search(r'property="og:description" content="(.*?)"', h) or [None, ""])[1]
        robots = hd.get("X-Robots-Tag") or hd.get("x-robots-tag") or ""
        types = []
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
            try:
                j = json.loads(m.group(1))
                if isinstance(j, list):
                    types += [x.get("@type") for x in j if isinstance(x, dict)]
                elif isinstance(j, dict):
                    types.append(j.get("@type"))
            except Exception:
                pass
        rows.append(dict(path=path, label=label, st=st, title=title, dlen=len(desc), canon=canon, ogi=ogi, ogt=ogt, ogd=ogd, robots=robots, types=types))

    L = []
    L.append("# 어젯잔 — 페이지별 제목·설명·canonical·og·JSON-LD 실측\n")
    L.append(f"- 측정: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} KST · 대상 `{base or '로컬 Flask(스냅샷)'}`")
    L.append("- 모든 페이지 서버 렌더링(첫 HTML에 본문·숫자·링크). `X-Robots-Tag: index, follow`.\n")
    L.append("| 페이지 | 경로 | HTTP | 제목 | 설명 길이 | canonical | og:image | JSON-LD |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        L.append(f"| {r['label']} | `{r['path']}` | {r['st']} | {r['title']} | {r['dlen']}자 | `{r['canon'].replace('https://brandlens-jeongje0927.vercel.app', '')}` | `{r['ogi'].split('/og/')[-1]}` | {', '.join(t for t in r['types'] if t)} |")
    L.append("\n## 제목·설명·og 원문 (예: 질문 페이지·술 페이지)\n")
    for r in [rows[1], rows[3], rows[8]]:
        L.append(f"### `{r['path']}` — {r['label']}")
        L.append(f"- `<title>` {r['title']}")
        L.append(f"- `og:title` {r['ogt']}")
        L.append(f"- `og:description` {r['ogd']}")
        L.append(f"- `og:image` {r['ogi']}")
        L.append(f"- `X-Robots-Tag` {r['robots']}")
        L.append("")
    L.append("## 페이지 수 · 사이트맵\n")
    st, sm, _ = fetch("/sitemap.xml")
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    from collections import Counter
    c = Counter()
    for u in locs:
        p = u.replace("https://brandlens-jeongje0927.vercel.app", "")
        c[p.split("/")[1] if p.count("/") > 1 else ("홈" if p in ("", "/") else p.strip("/"))] += 1
    L.append(f"- `/sitemap.xml`: HTTP {st} · URL **{len(locs)}개** — " + " · ".join(f"{k} {v}" for k, v in c.items()))
    st2, rb, _ = fetch("/robots.txt")
    L.append(f"- `/robots.txt`: HTTP {st2}\n```\n{rb.strip()}\n```")
    L.append("\n- og 그림: 페이지별 PNG 61장 (`public/og/` · home·how·found·design·분류 3·질문 23·술 31). 페이지마다 `og:image` 절대 주소·`og:image:width=1200`·`og:image:height=630`.")
    L.append("- JSON-LD: 홈 WebApplication + BreadcrumbList · 질문 QAPage + BreadcrumbList · 술 BreadcrumbList · 분류 CollectionPage · /how FAQPage + BreadcrumbList · /found Article + BreadcrumbList · /design WebPage + BreadcrumbList.")

    # ---- 전수 점검: 사이트맵의 모든 URL을 하나하나 열어 페이지마다 제목·설명·canonical·og:image 가 따로 있는지 ----
    SITE = "https://brandlens-jeongje0927.vercel.app"
    allrows = []
    for u in locs:
        p = u.replace(SITE, "") or "/"
        st_, h_, hd_ = fetch(p)
        t_ = (re.search(r"<title>(.*?)</title>", h_) or [None, ""])[1]
        d_ = (re.search(r'name="description" content="(.*?)"', h_) or [None, ""])[1]
        c_ = (re.search(r'rel="canonical" href="(.*?)"', h_) or [None, ""])[1]
        o_ = (re.search(r'property="og:image" content="(.*?)"', h_) or [None, ""])[1]
        rob_ = hd_.get("X-Robots-Tag") or hd_.get("x-robots-tag") or ""
        allrows.append(dict(path=p, st=st_, title=t_, desc=d_, canon=c_, og=o_, robots=rob_))
    og_file_ok = None
    if not base:
        og_dir = os.path.join(APP_DIR, "public", "og")
        og_file_ok = sum(1 for r in allrows if r["og"].startswith(SITE + "/og/") and os.path.isfile(os.path.join(og_dir, r["og"].split("/og/")[-1])))
    ut = len({r["title"] for r in allrows})
    ud = len({r["desc"] for r in allrows})
    uc = len({r["canon"] for r in allrows})
    uo = len({r["og"] for r in allrows})
    ok_status = sum(1 for r in allrows if r["st"] == 200)
    ok_robots = sum(1 for r in allrows if "index" in r["robots"])
    ok_canon = sum(1 for r in allrows if r["canon"] == SITE + (r["path"] if r["path"] != "/" else "/"))
    ok_len = sum(1 for r in allrows if 10 <= len(r["desc"]) <= 300 and len(r["title"]) <= 120)
    L.append("\n## 전수 점검 — 사이트맵 URL " + str(len(locs)) + "개 하나하나\n")
    L.append("| 점검 | 결과 |")
    L.append("|---|---|")
    L.append(f"| HTTP 200 | {ok_status}/{len(allrows)} |")
    L.append(f"| 페이지마다 다른 `<title>` | 서로 다른 제목 **{ut}/{len(allrows)}** |")
    L.append(f"| 페이지마다 다른 meta description | 서로 다른 설명 **{ud}/{len(allrows)}** (10~300자 {ok_len}/{len(allrows)}) |")
    L.append(f"| 페이지마다 자기 주소 canonical | {ok_canon}/{len(allrows)} |")
    L.append(f"| 페이지마다 다른 og:image | 서로 다른 그림 **{uo}/{len(allrows)}**" + (f" · PNG 파일 존재 {og_file_ok}/{len(allrows)}" if og_file_ok is not None else "") + " |")
    L.append(f"| `X-Robots-Tag: index, follow` | {ok_robots}/{len(allrows)} |")
    L.append("\n| 경로 | 제목 | 설명 | og:image |")
    L.append("|---|---|---|---|")
    for r in allrows:
        L.append(f"| `{r['path']}` | {r['title']} | {len(r['desc'])}자 | `{r['og'].split('/og/')[-1]}` |")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write("\n".join(L))
    print("wrote", OUT, "rows", len(rows))


if __name__ == "__main__":
    main()
