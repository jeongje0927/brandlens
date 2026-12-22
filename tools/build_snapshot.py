"""GenRank.com API v2 마지막 성공 응답 스냅샷 빌더 — `snapshot_data.py` (stale-if-error 폴백 전용, 개발 도구).

API 일일 할당량(1,000건) 소진·일시 장애 때도 '왜 우리만 빠졌지? — AI 답변 역추적기'의 전 경로가
완전한 SSR 페이지를 내도록, 화면이 실제로 호출한 GenRank.com API v2 응답을 그대로 캡처해
gzip+base64 로 굽는다. 실시간 호출이 성공하면 이 스냅샷은 쓰이지 않는다. API 키 원문은 저장하지 않는다.

사용법 (work_genrank_app 폴더에서):
    GENRANK_API_KEY=... python3 tools/build_snapshot.py           # 새 파일(전체 캡처)
    python3 tools/build_snapshot.py --stats                      # 저장된 키 개수 확인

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

DEFAULT_BRAND = "스타벅스"


def _q(s: str) -> str:
    return urllib.parse.quote(s, safe="")


def _build_paths():
    q_enc = _q(DEFAULT_BRAND)
    pages = [
        "/",                                          # 기본 사건: 스타벅스 × '가장 좋은 커피 브랜드는?' + 주목할 사건
        f"/?brand={_q('블루보틀')}&q=coffee-brands-ko",
        f"/?brand={_q('메가커피')}&q=coffee-brands-ko",
        f"/?brand={q_enc}&q=food-coffee-best-drip-bag",
        f"/?q=food-coffee-best-drip-bag",             # 브랜드 자동(모모스커피)
        f"/?brand={_q('테라로사')}&q=food-coffee-best-drip-bag",
        "/?brand=%EC%95%84%EB%AC%B4%EA%B0%9C%EB%B8%8C%EB%9E%9C%EB%93%9C&q=coffee-brands-ko",  # 6곳 모두 누락(빈 사건)
        "/how",
        "/api/trace?brand=" + q_enc + "&q=coffee-brands-ko",
        "/api/trace?brand=" + q_enc + "&q=coffee-brands-ko&format=md",
        "/api/trace?brand=" + q_enc + "&q=coffee-brands-ko&render=1",
        "/api/trace.ics?brand=" + q_enc + "&q=coffee-brands-ko",
        "/api/health",
        "/sitemap.xml",
        "/robots.txt",
    ]
    # 나머지 활성 질문의 전주 비교(개별 week 호출)까지 스냅샷에 담는다
    for slug in ("food-coffee-best-capsule-coffee", "food-coffee-best-bean-coffee", "food-coffee-best-decaf-coffee",
                 "coffees-home-brewing-ko", "food-coffee-best-instant-coffee", "food-coffee-best-rtd-coffee"):
        pages.append(f"/?q={slug}")
    return pages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--merge", action="store_true", help="기존 snapshot_data.py 키를 유지하고 이번 캡처를 합친다")
    ap.add_argument("--pace", type=float, default=2.15, help="캐시에 없는 첫 호출 사이 간격(초)")
    ap.add_argument("--stats", action="store_true", help="저장된 스냅샷 키만 출력하고 끝낸다")
    args = ap.parse_args()

    import snapshot_data
    existing = snapshot_data.load() if args.merge or args.stats else {}
    if args.stats:
        print(f"snapshot_data.py: {len(existing)} keys")
        for k in sorted(existing):
            print("  ", k[:170])
        return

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
    for mod in ("trace_engine", "trace_brief", "trace_render", "trace_pages", "app"):
        sys.modules.pop(mod, None)
    import app as appmod
    client = appmod.app.test_client()
    for path in _build_paths():
        t = time.time()
        r = client.get(path)
        print(f"{r.status_code} {len(r.get_data()):>7} {time.time() - t:5.1f}s  {urllib.parse.unquote(path)[:90]}")
        if r.status_code >= 500:
            print("  !! 500 — snapshot build continues (this path may be missing keys)")

    recorded = {k: v for k, v in recorded.items() if isinstance(v, dict)}
    raw = json.dumps(recorded, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    b64 = base64.b64encode(gzip.compress(raw, 9)).decode("ascii")
    lines = "\n".join('    "' + b64[i:i + 120] + '"' for i in range(0, len(b64), 120))
    week = ""
    try:
        runs = (recorded.get("runs?language=ko&weeks=8") or {}).get("runs") or []
        done = sorted([r.get("week_start") for r in runs if r.get("status") == "completed" and r.get("week_start")], reverse=True)
        week = done[0] if done else ""
    except Exception:
        pass
    header = (
        '"""GenRank.com API v2 마지막 성공 응답 스냅샷 (gzip+base64, 측정 주 '
        + (week or "최신") + ' · 왜 우리만 빠졌지? — AI 답변 역추적기).\n\n'
        "API 일일 할당량 소진·일시 장애 시 stale-if-error 폴백 전용이다. 실시간 호출이 성공하면 절대 쓰이지 않는다.\n"
        "갱신: `GENRANK_API_KEY=... python3 tools/build_snapshot.py`.\n"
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
