"""GenRank.com API v2 마지막 성공 응답 스냅샷 빌더 — `snapshot_data.py` (stale-if-error 폴백 전용, 개발 도구).

API 일일 할당량(1,000건) 소진·일시 장애 때도 완전한 SSR 페이지가 나오도록,
데모 경로가 실제로 호출한 GenRank.com API v2 응답을 그대로 캡처해 gzip+base64 로 굽는다.
실시간 호출이 성공하면 이 스냅샷은 쓰이지 않는다. API 키 원문은 저장하지 않는다(응답 본문만).

사용법 (work_genrank_app 폴더에서):
    GENRANK_API_KEY=... python3 tools/build_snapshot.py --lang ko            # 새 파일
    GENRANK_API_KEY=... python3 tools/build_snapshot.py --lang en --merge    # 기존(ko)에 en 추가
    python3 tools/build_snapshot.py --stats                                 # 저장된 키 개수 확인

- --pace: 캐시에 없는 첫 호출 사이 간격(초, 기본 2.15 — 분당 30건 한도 아래로).
- 업스트림 429 는 20초 대기 후 최대 3회 재시도. 스냅샷 폴백은 빌드 중 끈다(신선한 응답만 캡처).
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import os
import sys
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)

DEFAULT_BRANDS = {"ko": "스타벅스", "en": "café-bustelo"}


def _build_paths(lang: str):
    brand = DEFAULT_BRANDS.get(lang, "스타벅스")
    q = urllib.parse.quote(brand, safe="")
    ls = "" if lang == "ko" else f"lang={lang}"
    amp = "?" if lang == "ko" else f"?{ls}&"
    def page(path, extra=""):
        if lang == "ko":
            return path + (("?" + extra.lstrip("&")) if extra else "")
        return path + f"?{ls}" + (("&" + extra.lstrip("&")) if extra else "")
    return [
        page("/"), page("/", "budget=500000&goal=regions"), page("/regions"), page("/findings"), page("/diff"),
        page(f"/brand/{q}"), page("/category/products-food-coffee"),
        page("/question/coffee-brands-ko"), page("/question/food-coffee-best-bean-coffee"),
        f"/api/home?language={lang}",
        f"/api/allocate?brand={q}&budget=1234567&goal=rivals&language={lang}",
        f"/api/diff?brand={q}&language={lang}",
        f"/api/diff.ics?brand={q}&language={lang}",
        f"/api/calendar.ics?brand={q}&language={lang}&budget=2000000&goal=sources",
        f"/api/brief?brand={q}&language={lang}&budget=2000000&goal=sources&format=md",
        f"/api/regions?brand={q}&language={lang}",
        f"/api/search?q={q}&language={lang}&limit=8",
        "/sitemap.xml", "/robots.txt",
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="ko", help="ko 또는 en (기본 ko) — 이 언어로 페이지를 렌더해 응답을 캡처")
    ap.add_argument("--merge", action="store_true", help="기존 snapshot_data.py 키를 유지하고 이번 캡처를 합친다")
    ap.add_argument("--pace", type=float, default=2.15, help="캐시에 없는 첫 호출 사이 간격(초)")
    ap.add_argument("--stats", action="store_true", help="저장된 스냅샷 키만 출력하고 끝낸다")
    args = ap.parse_args()

    import snapshot_data
    existing = snapshot_data.load() if args.merge or args.stats else {}
    if args.stats:
        print(f"snapshot_data.py: {len(existing)} keys")
        for k in sorted(existing):
            print("  ", k[:150])
        return

    os.environ.setdefault("BRANDLENS_DEMO_BRAND_KO", DEFAULT_BRANDS["ko"])
    os.environ.setdefault("BRANDLENS_DEMO_BRAND_EN", DEFAULT_BRANDS["en"])
    if args.lang == "en":
        os.environ["BRANDLENS_DEMO_BRAND_EN"] = DEFAULT_BRANDS["en"]

    # 1) 패치 전에 genrank_api 원본을 잡아 둔다
    import genrank_api
    orig = genrank_api.genrank_get
    genrank_api._snapshot_get = lambda ckey: None  # 빌드 중 폴백 금지 (429 는 재시도)
    genrank_api._cache_lock = threading.Lock()
    recorded = dict(existing)
    seen = set()
    lock = threading.Lock()
    last = [0.0]

    def wrapped(path, params=None, ttl=None):
        pairs = [(k, v) for k, v in (params.items() if isinstance(params, dict) else (params or [])) if v is not None]
        ckey = path + "?" + urllib.parse.urlencode(pairs)
        with lock:
            first = ckey not in seen
            if first:
                seen.add(ckey)
                dt = time.time() - last[0]
                if dt < args.pace:
                    time.sleep(args.pace - dt)
                last[0] = time.time()
        for attempt in range(3):
            try:
                data = orig(path, params, ttl)
                with lock:
                    recorded[ckey] = data
                return data
            except genrank_api.ApiError as e:
                if e.status == 429 and attempt < 2:
                    time.sleep(20)
                    continue
                raise
        return None

    genrank_api.genrank_get = wrapped
    # from-import 를 쓰는 모듈들이 패치된 함수를 잡도록 새로 불러온다
    for mod in [m for m in list(sys.modules) if m in ("workflow", "scoring", "allocator", "diagnosis", "findings", "diff_tracer", "ssr_views", "shell_template", "app")]:
        sys.modules.pop(mod, None)
    import app as appmod
    client = appmod.app.test_client()
    for path in _build_paths(args.lang):
        t = time.time()
        r = client.get(path)
        print(f"{r.status_code} {len(r.get_data()):>7} {time.time() - t:5.1f}s  {path}")
        if r.status_code >= 500:
            print("  !! 500 — snapshot build continues (this path may be missing keys)")
    # 응답 dict 만 저장 (list/str 등 최상위는 genrank_get 이 항상 dict 를 돌려준다)
    recorded = {k: v for k, v in recorded.items() if isinstance(v, dict)}
    raw = json.dumps(recorded, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    b64 = base64.b64encode(gzip.compress(raw, 9)).decode("ascii")
    lines = "\n".join('    "' + b64[i:i + 120] + '"' for i in range(0, len(b64), 120))
    week = ""
    try:
        week = ((recorded.get(f"runs?language={args.lang}&weeks=8") or {}).get("runs") or [{}])[0].get("week_start") or ""
    except Exception:
        pass
    header = (
        '"""GenRank.com API v2 마지막 성공 응답 스냅샷 (gzip+base64, 측정 주 '
        + (week or "최신") + ' · 데모 브랜드 스타벅스/Starbucks ko·en).\n\n'
        "API 일일 할당량 소진·일시 장애 시 stale-if-error 폴백 전용이다. 실시간 호출이 성공하면 절대 쓰이지 않는다.\n"
        "갱신: `GENRANK_API_KEY=... python3 tools/build_snapshot.py --lang ko` 후 `--lang en --merge`.\n"
        "API 키 원문은 이 파일에 없다 — GenRank.com API v2 응답 본문만 압축해 둔다.\n"
        '"""\nfrom __future__ import annotations\n\nimport base64\nimport gzip\nimport json\n\n'
        "_B64 = (\n" + lines + "\n)\n\n\n"
        "def load() -> dict:\n    return json.loads(gzip.decompress(base64.b64decode(_B64)).decode('utf-8'))\n"
    )
    out = os.path.join(APP_DIR, "snapshot_data.py")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(header)
    print(f"wrote {out}: {len(recorded)} keys, {len(raw):,} raw bytes → {os.path.getsize(out):,} bytes")


if __name__ == "__main__":
    main()
