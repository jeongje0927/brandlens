#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GenRank.com API v2 마지막 성공 응답 스냅샷 빌더 — `snapshot_data.py` (stale-if-error 폴백 전용).

'어젯잔' 화면이 실제로 호출하는 GenRank.com API v2 응답을 그대로 캡처해 gzip+base64 로 굽는다.
실시간 호출이 성공하면 이 스냅샷은 쓰이지 않는다. API 키 원문은 저장하지 않는다.

사용법 (work_genrank_app 폴더에서):
    GENRANK_API_KEY=... python3 tools/build_snapshot.py               # 전체 캡처(라이브 API)
    python3 tools/build_snapshot.py --from-dir /path/to/json          # 결과 JSON 은 파일에서(쿼터 절약), 목록·메타는 API
    python3 tools/build_snapshot.py --stats

캡처하는 키(엔진이 부르는 것과 같은 ckey 모양):
    runs?language=ko&weeks=8
    models?language=ko
    categories/{key}/questions?language=ko&limit=100        (4개)
    questions/{slug}/results?language=ko                    (이번 측정 주 술·숙취 질문)
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import os
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)

CATS = ["products-food-spirits", "products-food-beer", "products-food-wine", "products-health-hangover"]
PACE = 2.2


def ckey(path: str, params: dict) -> str:
    pairs = [(k, v) for k, v in params.items() if v is not None]
    return path + "?" + urllib.parse.urlencode(pairs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-dir", default="", help="questions/{slug}/results 응답 JSON 파일(q_{slug}.json)이 있는 폴더")
    ap.add_argument("--pace", type=float, default=PACE)
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()

    import snapshot_data
    if args.stats:
        d = snapshot_data.load()
        print(f"snapshot_data.py: {len(d)} keys")
        for k in sorted(d):
            print("  ", k[:160])
        return

    import requests
    key = (os.environ.get("GENRANK_API_KEY") or "").strip()
    if not key:
        raise SystemExit("GENRANK_API_KEY 환경변수가 필요합니다 (목록·메타는 API 로 받습니다).")
    base = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}

    recorded: dict = {}
    last = [0.0]

    def get(path: str, params: dict):
        ck = ckey(path, params)
        if ck in recorded:
            return recorded[ck]
        dt = time.time() - last[0]
        if dt < args.pace:
            time.sleep(args.pace - dt)
        for attempt in range(4):
            r = requests.get(base + "/" + path, params=params, headers=headers, timeout=25)
            last[0] = time.time()
            if r.status_code == 200:
                data = r.json()
                recorded[ck] = data
                return data
            if r.status_code in (429, 502, 503):
                time.sleep(12 if r.status_code == 429 else 4)
                continue
            raise SystemExit(f"{r.status_code} {path} {r.text[:200]}")
        raise SystemExit(f"failed {path}")

    runs = get("runs", {"language": "ko", "weeks": 8})
    get("models", {"language": "ko"})
    done = sorted([x.get("week_start") for x in (runs.get("runs") or [])
                   if x.get("status") == "completed" and x.get("week_start")], reverse=True)
    week = done[0] if done else ""
    print("latest week:", week)

    for cat in CATS:
        qs = get(f"categories/{cat}/questions", {"language": "ko", "limit": 100})
        for q in qs.get("questions") or []:
            slug = q.get("slug")
            ck = ckey(f"questions/{slug}/results", {"language": "ko"})
            if ck in recorded:
                continue
            if args.from_dir:
                fn = os.path.join(args.from_dir, f"q_{slug}.json")
                if not os.path.exists(fn):
                    continue
                res = json.load(open(fn, encoding="utf-8"))
            else:
                res = get(f"questions/{slug}/results", {"language": "ko"})
            if res.get("week_start") != week:
                continue  # 이번 주에 안 잰 질문은 뺀다
            recorded[ck] = res
            print("  +", slug)

    raw = json.dumps(recorded, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    b64 = base64.b64encode(gzip.compress(raw, 9)).decode("ascii")
    lines = "\n".join('    "' + b64[i:i + 120] + '"' for i in range(0, len(b64), 120))
    header = (
        '"""GenRank.com API v2 마지막 성공 응답 스냅샷 (gzip+base64, 측정 주 '
        + (week or "최신") + ' · 어젯잔).\n\n'
        "API 일일 할당량 소진·일시 장애 시 stale-if-error 폴백 전용이다. 실시간 호출이 성공하면 절대 쓰이지 않는다.\n"
        "갱신: `GENRANK_API_KEY=... python3 tools/build_snapshot.py`.\n"
        "API 키 원문은 이 파일에 없다 — GenRank.com API v2 응답 본문만 압축해 둔다.\n"
        '"""\nfrom __future__ import annotations\n\nimport base64\nimport gzip\nimport json\n\n'
        "_B64 = (\n" + lines + "\n)\n\n\ndef load() -> dict:\n"
        "    return json.loads(gzip.decompress(base64.b64decode(_B64)).decode('utf-8'))\n"
    )
    out = os.path.join(APP_DIR, "snapshot_data.py")
    open(out, "w", encoding="utf-8").write(header)
    print("wrote", out, len(header), "chars,", len(recorded), "keys")


if __name__ == "__main__":
    main()
