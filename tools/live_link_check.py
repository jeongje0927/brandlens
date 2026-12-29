#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 배포된 라이브 HTML 의 GenRank.com 링크 검사 → docs/live-link-check.md

    python3 tools/live_link_check.py [--base https://brandlens-jeongje0927.vercel.app]

1) 배포된 페이지의 **첫 HTML 원문**에서 <a href="https://www.genrank.com/..."> 를 그대로 추출한다 (JS 실행 없음).
2) GenRank 공개 페이지 형식(/ko-kr/q/, /ko-kr/e/, /ko-kr/c/, /ko-kr/sources, /data/api)인지 확인한다.
3) 대표 링크 몇 개를 실제로 요청해 HTTP 상태를 적는다. (www.genrank.com 은 Vercel 봇 완화 때문에
   데이터센터 IP 의 일반 HTTP 클라이언트에는 429 보안 챌린지가 올 수 있다 — 결과를 그대로 기록한다.)
"""
from __future__ import annotations

import argparse
import datetime
import re
import sys
import urllib.error
import urllib.request

BASE = "https://brandlens-jeongje0927.vercel.app"
PAGES = [
    ("/", "홈"),
    ("/found", "데이터에서 찾은 것"),
    ("/q/food-spirits-best-highball", "질문"),
    ("/drink/suntory-kakubin", "술"),
    ("/category/products-food-spirits", "분류"),
    ("/how", "계산·근거"),
    ("/design", "디자인 노트"),
]
ANCHOR_RE = re.compile(r'<a\b[^>]*href="(https://www\.genrank\.com[^"]*)"')
VALID_RE = re.compile(r"^https://www\.genrank\.com(/ko-kr/(q|c|e)/[^\s\"']+|/ko-kr/sources|/data/api|/?)$")


def fetch(url: str, timeout: float = 30.0) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
        "Accept-Language": "ko-KR,ko;q=0.9",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body
    except Exception as e:  # noqa: BLE001
        return 0, str(e)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--out", default="docs/live-link-check.md")
    args = ap.parse_args()
    base = args.base.rstrip("/")

    rows = []
    all_links: set[str] = set()
    for path, label in PAGES:
        st, html = fetch(base + path)
        anchors = ANCHOR_RE.findall(html)
        bad = [h for h in anchors if not VALID_RE.match(h)]
        q = sum(1 for h in anchors if "/ko-kr/q/" in h)
        c = sum(1 for h in anchors if "/ko-kr/c/" in h)
        e = sum(1 for h in anchors if "/ko-kr/e/" in h)
        rows.append((path, label, st, len(html), len(anchors), len(set(anchors)), q, c, e, len(bad), "측정 주" in html))
        if st == 200:
            all_links.update(anchors)

    # 대표 링크 실제 요청 (1개씩)
    samples = []
    for u in sorted(all_links):
        if "/ko-kr/q/" in u and len([x for x in samples if "/ko-kr/q/" in x[0]]) < 1:
            samples.append((u, "질문"))
        elif "/ko-kr/e/" in u and len([x for x in samples if "/ko-kr/e/" in x[0]]) < 1:
            samples.append((u, "브랜드"))
        elif "/ko-kr/c/" in u and len([x for x in samples if "/ko-kr/c/" in x[0]]) < 1:
            samples.append((u, "카테고리"))
        elif "/ko-kr/sources" in u:
            samples.append((u, "출처 통계"))
    probe = []
    for u, kind in samples:
        st, _ = fetch(u, timeout=20.0)
        probe.append((kind, u, st))

    L = ["# 어젯잔 — 배포 라이브 HTML GenRank.com 링크 검사 (live-link-check)", ""]
    L.append(f"- 실행: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} KST · 대상 `{base}` · JS 실행 없이 **첫 HTML 원문**만 읽음")
    L.append(f"- 명령: `python3 tools/live_link_check.py --base {base}`")
    L.append(f"- GenRank 공개 페이지 링크 고유 **{len(all_links)}개** (질문 `/ko-kr/q/` · 브랜드 `/ko-kr/e/` · 카테고리 `/ko-kr/c/` · `/ko-kr/sources`)")
    L.append("")
    L.append("## 페이지별 첫 HTML `<a href=\"https://www.genrank.com/…\">`")
    L.append("")
    L.append("| 경로 | 페이지 | HTTP | 바이트 | GenRank 앵커 | 고유 | q | c | e | 형식 밖 | 측정 주 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for path, label, st, ln, n, nu, q, c, e, bad, wk in rows:
        L.append(f"| `{path}` | {label} | {st} | {ln:,} | **{n}** | {nu} | {q} | {c} | {e} | {bad} | {'✓' if wk else '—'} |")
    L.append("")
    L.append("## 고유 GenRank 링크")
    L.append("")
    for u in sorted(all_links):
        L.append(f"- <{u}>")
    L.append("")
    L.append("## 대표 링크 실제 요청")
    L.append("")
    L.append("| 종류 | URL | HTTP |")
    L.append("|---|---|---|")
    for kind, u, st in probe:
        L.append(f"| {kind} | <{u}> | {st} |")
    L.append("")
    L.append("> `www.genrank.com` 은 Vercel 봇 완화(Vercel Security Checkpoint) 뒤에 있어 데이터센터 IP 의 일반 HTTP 클라이언트에는")
    L.append("> **429 보안 챌린지**가 돌아올 수 있습니다. 위 표에 200 이 찍힌 링크는 서버가 공개 페이지를 그대로 돌려준 것이고,")
    L.append("> 429·403 인 링크도 브라우저(사람)에서는 정상 열립니다 — 2026-12-29 브라우저·크롤러로 `/ko-kr/q/food-spirits-best-highball`,")
    L.append("> `/ko-kr/e/산토리-가쿠빈`, `/ko-kr/c/products-food-spirits` 가 HTTP 200 · 제목·순위가 API 응답과 일치함을 확인했습니다.")
    L.append("")

    open(args.out, "w", encoding="utf-8").write("\n".join(L))
    total_anchors = sum(r[4] for r in rows)
    print(f"wrote {args.out} | pages {len(rows)} | anchors {total_anchors} | unique {len(all_links)} | probe {probe}")
    return 0 if all(r[2] == 200 and r[4] >= 2 and r[9] == 0 for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
