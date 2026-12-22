"""BrandLens 페이지에 실제로 렌더링되는 GenRank.com 개별 링크(e/·c/·q/)를 모아 HTTP 200 을 검증한다.

사용법 (work_genrank_app 폴더에서):
    python3 tools/verify_links.py                 # 로컬 Flask(SSR)에서 링크 추출 → 실제 HTTP 요청으로 상태 확인
    python3 tools/verify_links.py --offline       # 업스트림 호출 없이 snapshot_data.py 폴백으로 페이지만 렌더
    python3 tools/verify_links.py --base https://brandlens-jeongje0927.vercel.app   # 배포된 페이지에서 추출
    python3 tools/verify_links.py --no-http       # 링크 목록만 (HTTP 요청 생략)

참고: GenRank.com 은 Vercel Bot Mitigation 뒤에 있어 데이터센터 IP 의 일반 HTTP 클라이언트에는
403/429(x-vercel-mitigated) 를 돌려줄 수 있다. 그런 경우 결과에 `mitigated` 로 표시하고,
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

PAGES = ["/", "/findings", "/diff", "/regions", "/brand/{brand}", "/category/products-food-coffee",
         "/question/coffee-brands-ko", "/api/allocate?brand={brand}&budget=2000000&goal=sources&language=ko",
         "/api/brief?brand={brand}&language=ko&format=md", "/api/diff?brand={brand}&language=ko"]
GENRANK_RE = re.compile(r"https://www\.genrank\.com/(ko-kr|en-us)/(e|c|q)/([^\"'<>\s)\\]+)")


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
    ap.add_argument("--limit", type=int, default=40, help="HTTP 확인 최대 링크 수")
    args = ap.parse_args()

    os.environ.setdefault("BRANDLENS_DEMO_BRAND_KO", "스타벅스")
    if not args.base and args.offline:
        os.environ["GENRANK_API_BASE"] = "http://127.0.0.1:9/api/v2"   # 연결 실패 → snapshot 폴백
        os.environ.setdefault("GENRANK_API_KEY", "offline-snapshot")
        os.environ["GENRANK_TIMEOUT"] = "1"

    links: dict = {}
    brand_ko = unquote(os.environ.get("BRANDLENS_DEMO_BRAND_KO", "스타벅스"))
    if args.base:
        import requests
        for pg in PAGES:
            url = args.base.rstrip("/") + pg.format(brand=brand_ko)
            try:
                r = requests.get(url, timeout=30)
                collect_from_html(r.text, links)
                print(f"{r.status_code} {url}")
            except Exception as e:
                print(f"ERR  {url}  {e}")
    else:
        import app as appmod
        client = appmod.app.test_client()
        for pg in PAGES:
            path = pg.format(brand=brand_ko)
            r = client.get(path)
            collect_from_html(r.get_data(as_text=True), links)
            print(f"{r.status_code} {path}")
    print(f"\nGenRank.com 개별 링크: {len(links)}개 (e/ {sum(1 for v in links.values() if v['kind'] == 'e')} · "
          f"c/ {sum(1 for v in links.values() if v['kind'] == 'c')} · q/ {sum(1 for v in links.values() if v['kind'] == 'q')})")

    results = []
    if not args.no_http:
        import requests
        for i, (url, meta) in enumerate(sorted(links.items())[: args.limit]):
            time.sleep(0.4)
            try:
                r = requests.get(url, timeout=20, allow_redirects=True,
                                 headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
                                          "Accept-Language": "ko-KR,ko;q=0.9"})
                mitigated = bool(r.headers.get("x-vercel-mitigated"))
                results.append({"url": url, "kind": meta["kind"], "status": r.status_code, "mitigated": mitigated})
            except Exception as e:
                results.append({"url": url, "kind": meta["kind"], "status": "ERR", "mitigated": False, "error": str(e)[:80]})
        ok = sum(1 for x in results if x["status"] == 200)
        mit = sum(1 for x in results if x.get("mitigated"))
        print(f"HTTP 200: {ok} / {len(results)} · Vercel bot-mitigation 응답: {mit}")

    # report
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M KST")
    lines = ["# GenRank.com 개별 링크 검증 결과", "",
             f"- 실행: {now} · `tools/verify_links.py`" + (" --offline" if args.offline else "") + (f" --base {args.base}" if args.base else ""),
             f"- 페이지에서 렌더링된 GenRank.com 개별 링크: **{len(links)}개** "
             f"(브랜드 e/ {sum(1 for v in links.values() if v['kind'] == 'e')} · 카테고리 c/ {sum(1 for v in links.values() if v['kind'] == 'c')} · 질문 q/ {sum(1 for v in links.values() if v['kind'] == 'q')})", ""]
    lines.append("## 링크 목록")
    for url, meta in sorted(links.items(), key=lambda kv: (kv[1]["kind"], kv[0])):
        lines.append(f"- `{meta['kind']}/` {url}  (페이지 내 {meta['seen']}회)")
    if results:
        lines += ["", "## HTTP 상태 확인 (스크립트, 요청 간 0.4초)"]
        for x in results:
            tag = "200 OK" if x["status"] == 200 else (f"{x['status']} — Vercel bot-mitigation (일반 HTTP 클라이언트 차단)" if x.get("mitigated") else str(x["status"]))
            lines.append(f"- {tag} · {x['url']}")
    report = os.path.join(APP_DIR, "link_check_report.md")
    with open(report, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote", report)


if __name__ == "__main__":
    main()
