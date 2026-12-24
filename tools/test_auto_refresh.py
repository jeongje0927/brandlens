#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 새 측정 주 자동 갱신 점검 (오프라인 · 네트워크 없음)

    GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=offline-snapshot \
        python3 tools/test_auto_refresh.py

점검하는 것
  1) 저장 응답의 측정 주와 GenRank.com /runs 의 최신 완료 주가 같으면 → 저장 응답으로 즉시 (네트워크 0회)
  2) 최신 완료 주가 더 새로우면            → 그 주를 GenRank.com 에서 다시 읽는다 (served_by "live (새 측정 주를 다시 읽음)")
  3) /runs 확인이 실패하면                  → 저장 응답 + 지연 안내 배너 (서비스는 계속 열림)
  4) refresh_now() (/api/refresh · Vercel Cron 매일 00:20 KST) → 캐시를 비우고 1)~3) 을 다시 판단
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)
os.environ.setdefault("GENRANK_API_BASE", "http://127.0.0.1:9/api/v2")
os.environ.setdefault("GENRANK_API_KEY", "offline-snapshot")
os.environ.setdefault("GENRANK_TIMEOUT", "1")

import genrank_api  # noqa: E402
import glass_engine as ge  # noqa: E402


def _reset():
    ge._state_cache["t"] = 0.0
    ge._state_cache["v"] = None
    genrank_api._week_cache.clear()
    genrank_api._week_cache_at.clear()


def main():
    real_latest = genrank_api.latest_week
    real_build = ge._build_snapshot_state
    snap_week = (ge._snap_week_info() or {}).get("week_start")
    print("저장 응답(snapshot_data.py)의 측정 주:", snap_week)

    # 1) 같은 주 — /runs 가 저장 주와 같은 완료 주를 돌려주면 저장 응답으로 즉시
    calls = []

    def build_spy(snap_only=False, week=None):
        calls.append(bool(snap_only))
        return real_build(snap_only=True, week=week)

    ge._build_snapshot_state = build_spy
    genrank_api.latest_week = lambda lang="ko": {"week_start": snap_week, "status": "completed", "label": "같은 주"}
    _reset()
    st = ge.state()
    ok1 = (st["served_by"].startswith("saved API responses") and st["week"]["week_start"] == snap_week
           and calls == [True])
    print("1) 같은 주        :", "PASS" if ok1 else "FAIL", "|", st["served_by"], "| snap_only 호출", calls[-1:])

    # 2) 새 주 — /runs 가 더 새 주를 돌려주면 live 로 다시 읽기 (여기서는 재읽기 함수를 가짜로 바꿔 호출만 확인)
    new_week = {"week_start": "2026-12-27", "status": "completed", "label": "2026년 12월 27일 주"}

    def build_fake(snap_only=False, week=None):
        calls.append(bool(snap_only))
        if snap_only:
            return real_build(snap_only=True, week=week)
        return {"week": new_week, "questions": [], "drinks": [], "stats": {}, "models_meta": {}}

    ge._build_snapshot_state = build_fake
    genrank_api.latest_week = lambda lang="ko": dict(new_week)
    _reset()
    calls.clear()
    st2 = ge.state()
    info2 = ge.auto_refresh_info(st2)
    ok2 = (st2["served_by"] == "live (새 측정 주를 다시 읽음)" and st2["week"]["week_start"] == "2026-12-27"
           and calls == [False] and info2["last_refresh_week"] == "2026-12-27" and info2["new_week_pending"] is True)
    print("2) 새 주          :", "PASS" if ok2 else "FAIL", "|", st2["served_by"], "| snap_only 호출", calls,
          "| last_refresh_week", info2["last_refresh_week"], "| pending", info2["new_week_pending"])

    # 3) /runs 실패 — 저장 응답 + 안내 배너
    def fail_latest(lang="ko"):
        raise genrank_api.ApiError(503, "UPSTREAM", "offline test")

    ge._build_snapshot_state = real_build
    genrank_api.latest_week = fail_latest
    _reset()
    os.environ["GENRANK_NOTICE_MIN_HITS"] = "0"
    st3 = ge.state()
    info3 = ge.auto_refresh_info(st3)
    ok3 = (st3["served_by"].startswith("saved API responses") and st3["week"]["week_start"] == snap_week
           and "runs 확인 실패" in (info3["last_action"] or ""))
    print("3) /runs 실패     :", "PASS" if ok3 else "FAIL", "|", st3["served_by"], "|", info3["last_action"])

    # 4) refresh_now() — 캐시를 비우고 다시 판단 (여기서는 같은 주를 돌려주는 /runs)
    genrank_api.latest_week = lambda lang="ko": {"week_start": snap_week, "status": "completed", "label": "같은 주"}
    _reset()
    ge._state_cache["t"] = 9e18  # 캐시가 살아 있는 것처럼 꾸며도 refresh_now 가 비우는지 확인
    info4 = ge.refresh_now()
    ok4 = (info4["served_week"] == snap_week and info4["last_check_at"] is not None
           and info4["served_by"].startswith("saved API responses"))
    print("4) refresh_now()  :", "PASS" if ok4 else "FAIL", "|", info4["served_by"], "|", info4["last_check_at"])
    print("   cron:", info4["cron"])

    genrank_api.latest_week = real_latest
    ge._build_snapshot_state = real_build
    all_ok = ok1 and ok2 and ok3 and ok4
    print("\nRESULT:", "ALL PASS" if all_ok else "FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
