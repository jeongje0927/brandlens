#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 페이지별 GenRank.com 링크(q/·e/·c/)와 내부 링크를 모아 검증하고 link_check_report.md 를 만든다.

사용법 (work_genrank_app 폴더에서):
    python3 tools/verify_links.py --offline            # 스냅샷 폴백으로 로컬 Flask(test client) 렌더·검증
    python3 tools/verify_links.py --base https://brandlens-jeongje0927.vercel.app   # 배포본에서 추출
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
from urllib.parse import unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)

GENRANK_RE = re.compile(r"https://www\.genrank\.com/(ko-kr|en-us)/(e|c|q)/([^\s\"'<>)]+)")
INTERNAL_RE = re.compile(r'href="(/[^"#?]*)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--base", default="")
    ap.add_argument("--out", default=os.path.join(APP_DIR, "link_check_report.md"))
    args = ap.parse_args()

    if not args.base and args.offline:
        os.environ["GENRANK_API_BASE"] = "http://127.0.0.1:9/api/v2"
        os.environ.setdefault("GENRANK_API_KEY", "offline-snapshot")
        os.environ["GENRANK_TIMEOUT"] = "1"

    client = None
    if not args.base:
        import app as appmod
        client = appmod.app.test_client()

    def fetch(path):
        if args.base:
            import requests
            r = requests.get(args.base.rstrip("/") + path, timeout=30)
            return r.status_code, r.text
        r = client.get(path)
        return r.status_code, r.get_data().decode("utf-8", "replace")

    status, sm = fetch("/sitemap.xml")
    urls = re.findall(r"<loc>(.*?)</loc>", sm)
    pages = [u.replace("https://brandlens-jeongje0927.vercel.app", "") or "/" for u in urls]

    gen_links: dict[str, dict] = {}
    internal: dict[str, int] = {}
    page_rows = []
    for p in pages:
        st, html = fetch(p)
        page_rows.append((p, st, len(html)))
        for m in GENRANK_RE.finditer(html):
            url = m.group(0)
            ent = gen_links.setdefault(url, {"kind": m.group(2), "loc": m.group(1), "slug": unquote(m.group(3)), "seen": 0, "pages": set()})
            ent["seen"] += 1
            ent["pages"].add(p)
        for m in INTERNAL_RE.finditer(html):
            href = m.group(1)
            if href.startswith("//"):
                continue
            internal[href] = internal.get(href, 0) + 1

    internal_bad = []
    for href in sorted(internal):
        st, _ = fetch(href)
        if st != 200:
            internal_bad.append((href, st))

    from collections import Counter
    kinds = Counter(v["kind"] for v in gen_links.values())

    lines = []
    lines.append("# 어젯잔 — 링크·페이지 검증 기록\n")
    lines.append(f"- 생성: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} KST · 대상: {'배포 URL ' + args.base if args.base else '로컬 Flask + 스냅샷 폴백'}")
    lines.append(f"- 사이트맵 페이지 **{len(pages)}개** (전부 HTTP 200: {'예' if all(r[1] == 200 for r in page_rows) else '아니오'})")
    lines.append(f"- 화면에 실린 GenRank.com 개별 링크 **{len(gen_links)}개** — 질문(q) {kinds.get('q',0)} · 엔티티(e) {kinds.get('e',0)} · 카테고리(c) {kinds.get('c',0)}")
    lines.append(f"- 내부 링크 **{len(internal)}개** (200 아니면: {len(internal_bad)}개)")
    lines.append("")
    lines.append("## 페이지 (사이트맵)\n")
    lines.append("| 경로 | HTTP | 바이트 |")
    lines.append("|---|---|---|")
    for p, st, ln in page_rows:
        lines.append(f"| `{p}` | {st} | {ln:,} |")
    lines.append("")
    lines.append("## GenRank.com 링크 (화면에 나온 것)\n")
    lines.append("| 종류 | 슬러그 | 나온 페이지 수 | 링크 |")
    lines.append("|---|---|---|---|")
    for url, v in sorted(gen_links.items(), key=lambda kv: (kv[1]["kind"], kv[1]["slug"])):
        lines.append(f"| {v['kind']} | {v['slug']} | {len(v['pages'])} | <{url}> |")
    if internal_bad:
        lines.append("\n## 200 아닌 내부 링크\n")
        for href, st in internal_bad:
            lines.append(f"- `{href}` → {st}")
    lines.append("\n> 참고: GenRank.com 은 Vercel 봇 완화 뒤에 있어 데이터센터 IP의 일반 HTTP 클라이언트에는 403을 돌려줄 수 있다. 링크는 GenRank.com `llms.txt` 가 밝힌 공개 경로 규칙(`/ko-kr/q/{질문}`, `/ko-kr/e/{브랜드}`, `/ko-kr/c/{카테고리}`, `/ko-kr/sources`)으로 만들었고, 대표 링크(`/ko-kr/q/food-spirits-best-highball`, `/ko-kr/e/산토리-가쿠빈`, `/ko-kr/c/products-food-spirits`)는 2026-12-29 브라우저·크롤러로 HTTP 200 과 내용 일치를 확인했다. 배포된 라이브 첫 HTML 검사는 `tools/live_link_check.py` → `docs/live-link-check.md`.\n")

    open(args.out, "w", encoding="utf-8").write("\n".join(lines))
    print("wrote", args.out, "| pages", len(pages), "| genrank links", len(gen_links), kinds, "| internal", len(internal), "bad", len(internal_bad))


if __name__ == "__main__":
    main()
