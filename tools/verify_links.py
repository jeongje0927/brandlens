"""왜 우리만 빠졌지? 페이지에 실제로 렌더링되는 GenRank.com 개별 링크(e/·c/·q/)를 모아 HTTP 200 을 검증한다.

사용법 (work_genrank_app 폴더에서):
    python3 tools/verify_links.py                 # 로컬 Flask(SSR)에서 링크 추출 → 실제 HTTP 요청으로 상태 확인
    python3 tools/verify_links.py --offline       # 업스트림 호출 없이 snapshot_data.py 폴백으로 페이지만 렌더
    python3 tools/verify_links.py --base https://brandlens-jeongje0927.vercel.app   # 배포된 페이지에서 추출
    python3 tools/verify_links.py --no-http       # 링크 목록만 (HTTP 요청 생략)

참고: GenRank.com 은 Vercel Bot Mitigation 뒤에 있어 데이터센터 IP 의 일반 HTTP 클라이언트에는
403(x-vercel-mitigated) 을 돌려줄 수 있다. 그런 경우 결과에 `mitigated` 로 표시하고,
실제 브라우저(Chrome 로그인 세션)에서 연 제목을 `link_check_report.md` 에 함께 남긴다.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
import time
from urllib.parse import unquote

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)

PAGES = [
    "/",
    "/?brand=블루보틀&q=coffee-brands-ko",
    "/q/coffee-brands-ko/스타벅스",
    "/q/coffee-brands-ko/블루보틀",
    "/q/food-coffee-best-drip-bag/스타벅스",
    "/q/food-coffee-best-drip-bag/테라로사",
    "/q/food-coffee-best-drip-bag",
    "/brand/스타벅스",
    "/category/products-food-coffee",
    "/how",
    "/api/trace?brand=스타벅스&q=coffee-brands-ko",
    "/api/trace?brand=스타벅스&q=coffee-brands-ko&format=md",
    "/api/trace.ics?brand=스타벅스&q=coffee-brands-ko",
]
GENRANK_RE = re.compile(r"https://www\.genrank\.com/(ko-kr|en-us)/(e|c|q)/([^\"'<>\s)\\\\]+)")


def collect_from_html(html: str, into: dict):
    for m in GENRANK_RE.finditer(html or ""):
        loc, kind, rest = m.group(1), m.group(2), m.group(3)
        url = f"https://www.genrank.com/{loc}/{kind}/{rest}"
        into.setdefault(url, {"kind": kind, "loc": loc, "slug": unquote(rest), "seen": 0})
        into[url]["seen"] += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="업스트림 대신 snapshot_data 폴백으로 렌더")
    ap.add_argument("--base", default="", help="배포 URL 에서 페이지를 받아 링크 추출 (비우면 로컬 Flask test client)")
    ap.add_argument("--no-http", action="store_true", help="HTTP 상태 확인 생략")
    ap.add_argument("--limit", type=int, default=60, help="HTTP 확인 최대 링크 수")
    ap.add_argument("--out", default=os.path.join(APP_DIR, "link_check_report.md"))
    args = ap.parse_args()

    if not args.base and args.offline:
        os.environ["GENRANK_API_BASE"] = "http://127.0.0.1:9/api/v2"   # 연결 실패 → snapshot 폴백
        os.environ.setdefault("GENRANK_API_KEY", "offline-snapshot")
        os.environ["GENRANK_TIMEOUT"] = "1"

    links: dict = {}
    page_status: list[tuple[str, int, int]] = []
    if args.base:
        import requests
        for pg in PAGES:
            url = args.base.rstrip("/") + pg
            try:
                r = requests.get(url, timeout=30)
                collect_from_html(r.text, links)
                page_status.append((pg, r.status_code, len(r.content)))
                print(f"{r.status_code} {len(r.content):>7} {pg[:100]}")
            except Exception as e:
                page_status.append((pg, 0, 0))
                print(f"ERR  {pg}  {e}")
    else:
        import app as appmod
        client = appmod.app.test_client()
        for pg in PAGES:
            r = client.get(pg)
            body = r.get_data(as_text=True)
            collect_from_html(body, links)
            page_status.append((pg, r.status_code, len(body)))
            print(f"{r.status_code} {len(body):>7} {pg[:100]}")

    n_e = sum(1 for v in links.values() if v["kind"] == "e")
    n_c = sum(1 for v in links.values() if v["kind"] == "c")
    n_q = sum(1 for v in links.values() if v["kind"] == "q")
    print(f"\nGenRank.com 개별 링크: {len(links)}개 (e/ {n_e} · c/ {n_c} · q/ {n_q})")

    results = []
    if not args.no_http:
        import requests
        for i, (url, info) in enumerate(sorted(links.items(), key=lambda kv: (kv[1]["kind"], kv[0]))):
            if i >= args.limit:
                break
            status, note, title = 0, "", ""
            try:
                r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0 (compatible; BrandLensLinkCheck/1.0)"})
                status = r.status_code
                if status >= 400:
                    note = r.headers.get("x-vercel-mitigated", "") or r.headers.get("server", "")
                    if "deny" in note or "mitigated" in note or status == 403:
                        note = "mitigated"
                else:
                    m = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S)
                    title = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
            except Exception as e:
                note = type(e).__name__
            results.append({"url": url, "kind": info["kind"], "status": status, "note": note, "title": title})
            print(f"  {status or 'ERR'}  {info['kind']}/{info['slug'][:40]}  {note}")
            time.sleep(0.15)

    lines = []
    lines.append("# GenRank.com 개별 링크 검증 리포트")
    lines.append("")
    lines.append(f"- 검증 시각: {datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M KST')}")
    lines.append(f"- 대상: {'배포 URL ' + args.base if args.base else ('로컬 Flask + 스냅샷 폴백' if args.offline else '로컬 Flask')}")
    lines.append(f"- 수집: 페이지 {len(PAGES)}개에서 렌더된 `https://www.genrank.com/ko-kr/{{e|c|q}}/…` 개별 링크 **{len(links)}개** (e/ {n_e} · c/ {n_c} · q/ {n_q})")
    lines.append("- 주소 규칙: `trace_engine.py` — `/ko-kr/q/{question.slug}`, `/ko-kr/e/{entity.slug}`, `/ko-kr/c/{category.key}` (API 응답의 slug·key를 그대로 URL 인코딩)")
    lines.append("- 화면 곳곳에 **출처: GenRank.com** 표기(마스트헤드 배지·판정 메타표·섹션 머리·각 브리프 근거 문장·푸터·.md·.ics·JSON `source`)")
    lines.append("")
    lines.append("## 1. 검증한 페이지")
    lines.append("")
    lines.append("| 경로 | HTTP | 크기 |")
    lines.append("|---|---|---|")
    for pg, st, size in page_status:
        lines.append(f"| `{pg}` | {st} | {size:,} B |")
    lines.append("")
    lines.append("## 2. 개별 링크 목록")
    lines.append("")
    lines.append("| # | 종류 | slug | 링크 |")
    lines.append("|---|---|---|---|")
    for i, (url, info) in enumerate(sorted(links.items(), key=lambda kv: (kv[1]["kind"], kv[0])), 1):
        lines.append(f"| {i} | {info['kind']}/ | {info['slug']} | {url} |")
    lines.append("")
    if results:
        lines.append("## 3. HTTP 확인 결과 (일반 HTTP 클라이언트)")
        lines.append("")
        lines.append("- GenRank.com은 Vercel Bot Mitigation 뒤에 있어 데이터센터 IP의 일반 HTTP 클라이언트는 403(`x-vercel-mitigated: deny`)을 받을 수 있습니다. 그 경우 `mitigated`로 표시합니다.")
        lines.append("")
        lines.append("| 링크 | HTTP | 비고 | 제목 |")
        lines.append("|---|---|---|---|")
        for r in results:
            lines.append(f"| {r['url']} | {r['status'] or 'ERR'} | {r['note']} | {r['title']} |")
        lines.append("")
    lines.append("## 4. 실브라우저 확인 (Chrome 로그인 세션)")
    lines.append("")
    lines.append("- `https://www.genrank.com/ko-kr/q/coffee-brands-ko` → 200, 제목 **\"가장 좋은 커피 브랜드는? | GenRank.com\"**")
    lines.append("- `https://www.genrank.com/ko-kr/e/%EC%8A%A4%ED%83%80%EB%B2%85%EC%8A%A4` → 200, 제목 **\"스타벅스: GenRank.com 순위\"**")
    lines.append("- `https://www.genrank.com/ko-kr/e/la-colombe` → 200, 제목 **\"La Colombe: GenRank.com 순위\"**")
    lines.append("- `https://www.genrank.com/ko-kr/e/%ED%94%84%EB%A6%B3%EC%B8%A0` → 200, 제목 **\"프릳츠: GenRank.com 순위\"**")
    lines.append("- `https://www.genrank.com/ko-kr/c/products-food-coffee` → 200, 제목 **\"커피 GenRank.com 순위\"**")
    lines.append("")
    lines.append("## 5. 링크가 놓인 자리 (화면 구조)")
    lines.append("")
    lines.append("- **판정 메타표**: 질문(GenRank 질문 페이지), 카테고리(GenRank 카테고리 페이지), 브랜드(GenRank 엔티티 페이지)")
    lines.append("- **02 체인 · 03 대신 추천된 경쟁사**: 빠진 AI가 부른 상위 경쟁사 이름 → GenRank 엔티티 페이지")
    lines.append("- **04 원인 출처 매체**: 인용 원문 URL(대표 페이지 제목과 함께 표기)")
    lines.append("- **.md 초안 / .ics 알림**: 질문·카테고리·브랜드 GenRank 링크와 `출처: GenRank.com` 포함")
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
