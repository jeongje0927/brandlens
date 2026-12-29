#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 새 측정 주 자동 갱신 (GitHub Actions .github/workflows/weekly.yml 이 매일 00:20 KST 실행)

    GENRANK_API_KEY=... python3 tools/weekly_refresh.py [--dry-run] [--force]

1) GET /api/v2/runs?language=ko&weeks=8 로 최신 '완료' 측정 주를 읽는다 (1회 호출).
2) snapshot_data.WEEK 와 같으면 아무것도 하지 않고 로그만 남긴다 (종료 0).
3) 더 새 주면:
   - 현재 snapshot_data.py → snapshot_prev_data.py (지난주 비교용)
   - tools/build_snapshot.py 로 runs·models·categories×4·**questions/results?slugs= 일괄 1회** 재수집 → snapshot_data.py (7회/분, 한도 30/분)
   - tools/build_prev_summary.py → prev_week.py (지난주 1위 요약)
   - tools/make_og.py → public/og/*.png (이번 주 질문·술 기준)
   - docs/weekly-refresh-log.md 에 기록
4) 워크플로가 바뀐 파일을 커밋·푸시 → Vercel 자동 재배포.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)
sys.path.insert(0, HERE)
LOG = os.path.join(APP_DIR, "docs", "weekly-refresh-log.md")
KST = timezone(timedelta(hours=9))


def now_kst():
    return datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")


def check_latest():
    import requests
    key = (os.environ.get("GENRANK_API_KEY") or "").strip()
    if not key:
        raise SystemExit("GENRANK_API_KEY 환경변수가 필요합니다 (GitHub Actions secret).")
    base = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")
    r = requests.get(base + "/runs", params={"language": "ko", "weeks": 8},
                     headers={"Authorization": f"Bearer {key}", "Accept": "application/json"}, timeout=30)
    if r.status_code != 200:
        raise SystemExit(f"/runs HTTP {r.status_code}: {r.text[:200]}")
    runs = (r.json().get("runs") or [])
    done = sorted([x.get("week_start") for x in runs if x.get("scope") == "national" and x.get("status") == "completed" and x.get("week_start")], reverse=True)
    return done[0] if done else None, r.headers.get("x-ratelimit-remaining"), r.headers.get("x-quota-remaining")


def append_log(week_latest, week_snap, action, detail=""):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    new = not os.path.exists(LOG)
    line = f"| {now_kst()} | {week_latest or '—'} | {week_snap or '—'} | {action} | {detail} |"
    with open(LOG, "a", encoding="utf-8") as f:
        if new:
            f.write("# 어젯잔 — 주간 자동 갱신 로그 (.github/workflows/weekly.yml · tools/weekly_refresh.py)\n\n")
            f.write("| 확인 시각 (KST) | GenRank /runs 최신 완료 주 | 저장 스냅샷 주 | 한 일 | 근거 |\n|---|---|---|---|---|\n")
        f.write(line + "\n")


def run(cmd, env):
    print("$", " ".join(cmd))
    p = subprocess.run(cmd, cwd=APP_DIR, env=env)
    if p.returncode != 0:
        raise SystemExit(f"명령 실패: {' '.join(cmd)} (exit {p.returncode})")


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    force = "--force" in args
    import snapshot_data
    snap_week = getattr(snapshot_data, "WEEK", None)
    wk_latest, rate_left, quota_left = check_latest()
    print(f"/runs 최신 완료 주: {wk_latest} · 스냅샷 주: {snap_week} · 분 남은 호출: {rate_left} · 일 남은 질문: {quota_left}")
    if not wk_latest:
        append_log(None, snap_week, "확인 실패", "/runs 에 완료 주 없음")
        return 1
    if wk_latest == snap_week and not force:
        print("이미 최신 주 — 다시 읽지 않습니다.")
        if not dry:
            append_log(wk_latest, snap_week, "변경 없음", "스냅샷이 이미 최신 주 — 커밋할 것 없음")
        return 0
    if dry:
        print("dry-run: 새 주", wk_latest, "를 다시 읽을 예정")
        return 0
    env = dict(os.environ)
    # 1) 지난주 스냅샷 보관
    import shutil
    shutil.copyfile(os.path.join(APP_DIR, "snapshot_data.py"), os.path.join(APP_DIR, "snapshot_prev_data.py"))
    # 2) 새 주 스냅샷 (일괄 1회 호출)
    run([sys.executable, "tools/build_snapshot.py"], env)
    # 3) 지난주 요약
    run([sys.executable, "tools/build_prev_summary.py"], env)
    # 4) OG 그림 재생성 (스냅샷 기준)
    env2 = dict(env)
    env2["GENRANK_SNAPSHOT_ONLY"] = "1"
    env2.setdefault("GENRANK_API_BASE", "http://127.0.0.1:9/api/v2")
    env2.setdefault("GENRANK_API_KEY", "offline-snapshot")
    run([sys.executable, "tools/make_og.py"], env2)
    append_log(wk_latest, snap_week, f"새 주({wk_latest}) 재수집·갱신",
               "build_snapshot(7회: runs 1·models 1·categories 4·questions/results?slugs= 1) → prev_week.py → public/og 재생성 → 커밋 → Vercel 재배포")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
