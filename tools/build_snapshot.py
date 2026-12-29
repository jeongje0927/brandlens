#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GenRank.com API v2 마지막 성공 응답 스냅샷 빌더 — `snapshot_data.py` (stale-if-error 폴백 + 기본 데이터).

'어젯잔' 화면이 실제로 호출하는 GenRank.com API v2 응답을 그대로 캡처해 gzip+base64 로 굽는다.
실시간 호출이 성공하면 이 스냅샷은 쓰이지 않는다. API 키 원문은 저장하지 않는다.

호출 수(분당 한도 30회 안):
  1) GET /runs?language=ko&weeks=8                          1회
  2) GET /models?language=ko                                1회
  3) GET /categories/{key}/questions?language=ko&limit=100  4회
  4) GET /questions/results?slugs=a,b,c&language=ko         1회 (질문 39개를 한 번에 · 50개까지)
  = 7회. 질문별 결과를 28번 따로 부르지 않는다(그렇게 하면 45회 → 분당 한도 429 → 부분 데이터 500).

사용법 (work_genrank_app 폴더에서):
    GENRANK_API_KEY=... python3 tools/build_snapshot.py               # 라이브 API 로 전체 캡처
    python3 tools/build_snapshot.py --from-dir /path/to/json          # 결과 JSON 은 파일에서(쿼터 절약)
    python3 tools/build_snapshot.py --stats
    python3 tools/build_snapshot.py --keep-prev                      # 쓰기 전에 현재 snapshot_data.py → snapshot_prev_data.py

캡처하는 키(엔진이 부르는 것과 같은 ckey 모양):
    runs?language=ko&weeks=8
    models?language=ko
    categories/{key}/questions?language=ko&limit=100        (4개)
    questions/{slug}/results?language=ko                    (이번 측정 주 결과가 있는 질문)
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import os
import shutil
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


def split_per_slug(bulk: dict, week: str) -> dict:
    """GET /questions/results 응답(BulkResultsResponse) → 질문별 `/questions/{slug}/results` 모양 문서."""
    meta = dict(bulk.get("meta") or {})
    out = {}
    for r in (bulk.get("results") or []):
        if r.get("week_start") != week:
            continue  # 이번 측정 주에 안 잰 질문은 뺀다
        q = r.get("question") or {}
        slug = q.get("slug")
        if not slug:
            continue
        resp0 = (r.get("responses") or [{}])[0] if r.get("responses") else {}
        doc = {
            "question": q,
            "week_start": r.get("week_start"),
            "methodology_version": r.get("methodology_version"),
            "models": r.get("models") or [],
            "responses": r.get("responses") or [],
            "cells_4w": r.get("cells_4w") or {},
            "entities": r.get("entities") or [],
            "meta": {
                "week_start": r.get("week_start"),
                "measured_at": resp0.get("measured_at") or meta.get("measured_at"),
                "generated_at": meta.get("generated_at"),
                "methodology_version": r.get("methodology_version") or meta.get("methodology_version"),
                "source": "GET /api/v2/questions/results (bulk) — 같은 질문의 /questions/{slug}/results 와 같은 필드",
            },
        }
        out[ckey(f"questions/{slug}/results", {"language": "ko"})] = doc
    return out


def write_snapshot(recorded: dict, week: str) -> str:
    raw = json.dumps(recorded, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    b64 = base64.b64encode(gzip.compress(raw, 9)).decode("ascii")
    lines = "\n".join('    "' + b64[i:i + 120] + '"' for i in range(0, len(b64), 120))
    header = (
        '"""GenRank.com API v2 마지막 성공 응답 스냅샷 (gzip+base64, 측정 주 '
        + (week or "최신") + ' · 어젯잔).\n\n'
        "API 일일 할당량 소진·일시 장애 시 stale-if-error 폴백 전용이다. 실시간 호출이 성공하면 절대 쓰이지 않는다.\n"
        "갱신: `GENRANK_API_KEY=... python3 tools/build_snapshot.py` (또는 .github/workflows/weekly.yml 이 매일 00:20 KST 확인).\n"
        "API 키 원문은 이 파일에 없다 — GenRank.com API v2 응답 본문만 압축해 둔다.\n"
        f"키 {len(recorded)}개: runs 1 · models 1 · categories/questions 4 · questions/results {max(0, len(recorded) - 6)}.\n"
        '"""\nfrom __future__ import annotations\n\nimport base64\nimport gzip\nimport json\n\n'
        "WEEK = \"" + week + "\"\n\n"
        "_B64 = (\n" + lines + "\n)\n\n\ndef load() -> dict:\n"
        "    return json.loads(gzip.decompress(base64.b64decode(_B64)).decode('utf-8'))\n"
    )
    out = os.path.join(APP_DIR, "snapshot_data.py")
    open(out, "w", encoding="utf-8").write(header)
    print("wrote", out, len(header), "chars,", len(recorded), "keys, week", week)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-dir", default="", help="runs.json · models.json · cat_{key}.json · bulk_results.json 이 있는 폴더")
    ap.add_argument("--pace", type=float, default=PACE)
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--keep-prev", action="store_true", help="쓰기 전에 현재 snapshot_data.py → snapshot_prev_data.py (지난주 비교용)")
    ap.add_argument("--check-only", action="store_true", help="최신 완료 주만 확인하고 쓰지 않는다")
    args = ap.parse_args()

    import snapshot_data
    if args.stats:
        d = snapshot_data.load()
        print(f"snapshot_data.py: {len(d)} keys · WEEK {getattr(snapshot_data, 'WEEK', '?')}")
        for k in sorted(d):
            print("  ", k[:160])
        return

    import requests

    key = (os.environ.get("GENRANK_API_KEY") or "").strip()
    base = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
    recorded: dict = {}
    last = [0.0]

    def get(path: str, params: dict):
        ck = ckey(path, params)
        if ck in recorded:
            return recorded[ck]
        if not key:
            raise SystemExit("GENRANK_API_KEY 환경변수가 필요합니다.")
        dt = time.time() - last[0]
        if dt < args.pace:
            time.sleep(args.pace - dt)
        for attempt in range(4):
            r = requests.get(base + "/" + path, params=params, headers=headers, timeout=40)
            last[0] = time.time()
            if r.status_code == 200:
                data = r.json()
                recorded[ck] = data
                return data
            if r.status_code in (429, 502, 503):
                wait = int(r.headers.get("Retry-After") or 0) or (12 if r.status_code == 429 else 4)
                print(f"   {r.status_code} {path} — {wait}s 뒤 다시 (시도 {attempt + 1}/4)")
                time.sleep(min(wait + 1, 70))
                continue
            raise SystemExit(f"{r.status_code} {path} {r.text[:200]}")
        raise SystemExit(f"failed {path}")

    def local(name: str):
        fn = os.path.join(args.from_dir, name)
        return json.load(open(fn, encoding="utf-8")) if os.path.exists(fn) else None

    runs = local("runs.json") if args.from_dir else None
    if runs is None:
        runs = get("runs", {"language": "ko", "weeks": 8})
    done = sorted([x.get("week_start") for x in (runs.get("runs") or [])
                   if x.get("scope") == "national" and x.get("status") == "completed" and x.get("week_start")], reverse=True)
    week = done[0] if done else ""
    print("latest completed week:", week)
    if args.check_only:
        print("snapshot week:", getattr(snapshot_data, "WEEK", "?"))
        return

    recorded[ckey("runs", {"language": "ko", "weeks": 8})] = runs
    models = local("models.json") if args.from_dir else None
    if models is None:
        models = get("models", {"language": "ko"})
    recorded[ckey("models", {"language": "ko"})] = models

    slugs = []
    for cat in CATS:
        qs = local(f"cat_{cat}.json") if args.from_dir else None
        if qs is None:
            qs = get(f"categories/{cat}/questions", {"language": "ko", "limit": 100})
        recorded[ckey(f"categories/{cat}/questions", {"language": "ko", "limit": 100})] = qs
        for q in qs.get("questions") or []:
            s = q.get("slug")
            if s and s not in slugs:
                slugs.append(s)

    bulk = local("bulk_results.json") if args.from_dir else None
    all_results = []
    if bulk is not None:
        all_results = bulk.get("results") or []
        meta0 = bulk.get("meta") or {}
    else:
        meta0 = {}
    # 50개 단위로 나눠 GET /questions/results?slugs= (질문 39개 → 1회)
    for i in range(0, len(slugs), 50):
        chunk = slugs[i:i + 50]
        if bulk is not None and i == 0 and len(slugs) <= 50:
            continue
        b = get("questions/results", {"slugs": ",".join(chunk), "language": "ko"})
        all_results += b.get("results") or []
        meta0 = b.get("meta") or meta0
    per = split_per_slug({"meta": meta0, "results": all_results}, week)
    recorded.update(per)
    print("questions with results this week:", len(per), "of", len(slugs))

    if args.keep_prev:
        cur = os.path.join(APP_DIR, "snapshot_data.py")
        prev = os.path.join(APP_DIR, "snapshot_prev_data.py")
        shutil.copyfile(cur, prev)
        print("kept prev ->", prev)

    write_snapshot(recorded, week)


if __name__ == "__main__":
    main()
