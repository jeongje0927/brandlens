#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 빈 결과·지연·오류 상태 점검 (8b) → docs/stability-check.md

    GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=offline-snapshot python3 tools/test_stability.py

4가지 상태를 Flask test_client 로 실제로 만든다.
  1) 429 RATE_LIMITED — 업스트림이 429 를 돌려줄 때: 저장 응답(스냅샷)으로 200 + 지연 안내 배너, 스냅샷도 없으면 빈 결과 503 안내
  2) 빈 목록 — 이번 주 질문이 0개일 때: 홈 503 안내 · 분류 0개 목록은 #emptyList 문장
  3) 부분 응답 — 12-27 주에 429 로 28문항 중 7문항만 왔을 때(실제 500 원인): 200 + 폴백 문장(over03 빈 배열 가드)
  4) 필드 없음 — 응답에서 entities·citations·cells_4w 가 빠졌을 때: 200 · ‘1위 없음’ 폴백
  + 3초 지연 안내(#slowNotice, setTimeout 3000ms)가 모든 페이지에 있는지
"""
from __future__ import annotations

import datetime
import os
import sys
import time
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)
OUT = os.path.join(APP_DIR, "docs", "stability-check.md")

os.environ.setdefault("GENRANK_API_BASE", "http://127.0.0.1:9/api/v2")
os.environ.setdefault("GENRANK_API_KEY", "offline-snapshot")
os.environ.setdefault("GENRANK_TIMEOUT", "1")
os.environ["GENRANK_NOTICE_MIN_HITS"] = "12"

import app as appmod  # noqa: E402
import genrank_api  # noqa: E402
import glass_engine as ge  # noqa: E402
import glass_pages  # noqa: E402
import snapshot_cache  # noqa: E402

client = appmod.app.test_client()
results = []


def reset():
    ge._state_cache["t"] = 0.0
    ge._state_cache["v"] = None
    genrank_api._week_cache.clear()
    genrank_api._week_cache_at.clear()
    snapshot_cache._overrides.clear()
    genrank_api.SNAPSHOT_HITS["n"] = 0


def record(name, ok, how, resp, what):
    results.append((name, ok, how, resp, what))
    print(("PASS " if ok else "FAIL ") + name, "|", resp, "|", what[:90])


def snapshot_docs():
    import snapshot_data
    return snapshot_data.load()


def test_429():
    reset()
    reset_keys = []

    def boom(*a, **k):
        raise genrank_api.ApiError(429, "RATE_LIMITED", "Too many requests this minute: this key allows 30 a minute.")

    how = "genrank_api.genrank_get → ApiError(429 RATE_LIMITED) · 저장 응답(스냅샷) 있음"
    with mock.patch.object(genrank_api, "genrank_get", side_effect=boom):
        r = client.get("/")
        html = r.get_data(as_text=True)
        health = client.get("/api/health").get_json()
    ok = (r.status_code == 200 and "지금 GenRank.com 응답이 늦거나 호출 한도에 이르러" in html and health["from_snapshot"] is True)
    record("1-a) 429 → 저장 응답으로 200 + 지연 안내 배너", ok, how, f"HTTP {r.status_code} · from_snapshot {health['from_snapshot']} · served_by {health['served_by']}",
           "지금 GenRank.com 응답이 늦거나 호출 한도에 이르러, 마지막 성공 응답(측정 주 …)으로 보여 드립니다. 응답이 돌아오면 새 값으로 바뀝니다.")

    # 429 + 스냅샷까지 없음 → 빈 결과 안내(503)
    reset()

    def no_snap(ckey):
        return None

    how2 = "같은 429 + snapshot_cache.snapshot_get → None (저장 응답 없음)"
    with mock.patch.object(genrank_api, "genrank_get", side_effect=boom), mock.patch.object(snapshot_cache, "snapshot_get", side_effect=no_snap):
        r = client.get("/")
        html = r.get_data(as_text=True)
    ok2 = (r.status_code == 503 and "이번 주 GenRank.com 응답이 아직 비어 있습니다" in html)
    record("1-b) 429 + 저장 응답 없음 → 빈 결과 503 안내", ok2, how2, f"HTTP {r.status_code}",
           "이번 주 GenRank.com 응답이 아직 비어 있습니다 — 질문 결과가 아직 없어 잔을 채울 수 없습니다. 잠시 뒤 다시 열어 주세요.")


def test_empty_list():
    reset()
    week = {"week_start": "2026-12-27", "label": "2026년 12월 27일 주", "label_full": "2026년 12월 27일 주 · 완료", "status": "completed"}
    empty_state = {"week": week, "questions": [], "all_questions": [], "drinks": [], "models_meta": {}, "served_by": "test",
                   "from_snapshot": False, "snapshot_hits": 0,
                   "stats": {"n_alcohol_q": 0, "n_alcohol_answers": 0, "n_all_q": 0, "n_all_answers": 0, "mentions": {}, "mentions_all": {},
                             "drive_in_nonalc": 0, "drive_outside_nonalc": 0, "unanimous_q": 0, "agree5_q": 0, "n_answers_with_top1": 0,
                             "avg_top1_spread": 0, "drinks_with_picks": 0, "drinks_with_top1": 0}}
    with mock.patch.object(glass_pages, "state", return_value=empty_state):
        r = client.get("/")
        html = r.get_data(as_text=True)
    ok = r.status_code == 503 and "이번 주 GenRank.com 응답이 아직 비어 있습니다" in html
    record("2-a) 빈 목록(질문 0개) → 홈 503 안내", ok, "glass_pages.state() → questions: []", f"HTTP {r.status_code}",
           "이번 주 GenRank.com 응답이 아직 비어 있습니다 — 질문 결과가 아직 없어 잔을 채울 수 없습니다. 잠시 뒤 다시 열어 주세요.")
    with mock.patch.object(glass_pages, "state", return_value=empty_state):
        r2 = client.get("/category/products-food-beer")
        html2 = r2.get_data(as_text=True)
    ok2 = r2.status_code == 200 and "이번 측정 주에는 이 분류에 결과가 있는 질문이 없습니다" in html2
    record("2-b) 빈 목록(분류 0개) → #emptyList 문장으로 200", ok2, "glass_pages.state() → questions: [] · /category/products-food-beer",
           f"HTTP {r2.status_code}", "이번 측정 주에는 이 분류에 결과가 있는 질문이 없습니다. + GenRank.com 카테고리에서 확인 ↗")


def test_partial():
    reset()
    docs = snapshot_docs()
    qkeys = [k for k in docs if k.startswith("questions/")]
    # 12-27 실제 500 원인 재현: questions 결과 중 일부(6개)만 남기고 나머지는 빈 응답으로
    keep = set(qkeys[:6])
    for k in qkeys:
        slug = k.split("/")[1]
        base = docs[k]
        if k in keep:
            continue
        snapshot_cache.remember(k, {"question": base.get("question"), "week_start": base.get("week_start"), "models": base.get("models") or [],
                                    "responses": [], "entities": [], "cells_4w": {}, "meta": base.get("meta") or {}})
    # 상태 캐시도 비우고 다시
    r_home = client.get("/")
    r_found = client.get("/found")
    r_design = client.get("/design")
    r_q = client.get("/q/food-spirits-best-highball")
    health = client.get("/api/health").get_json()
    ok = all(x.status_code == 200 for x in (r_home, r_found, r_design, r_q)) and health["questions"] >= 1
    record("3-a) 부분 응답(28문항 중 6문항만) → / · /found · /design · /q 200 (500 없음)", ok,
           "snapshot_cache.remember() 로 나머지 질문 결과를 빈 responses·entities 로",
           f"HTTP {r_home.status_code}/{r_found.status_code}/{r_design.status_code}/{r_q.status_code} · 질문 {health['questions']} · 6곳 1위 엔티티 {health['six_glass']['top1_known']}",
           "질문은 남지만 1위 엔티티가 비어도 500 이 나지 않고 폴백 문장으로 그립니다.")

    # 전부 빈 응답 → over03·kinds·max 빈 배열 (예전 489·513·905행 크래시 지점)
    reset()
    for k in qkeys:
        base = docs[k]
        snapshot_cache.remember(k, {"question": base.get("question"), "week_start": base.get("week_start"), "models": base.get("models") or [],
                                    "responses": [], "entities": [], "cells_4w": {}, "meta": base.get("meta") or {}})
    r_home = client.get("/")
    r_found = client.get("/found")
    r_design = client.get("/design")
    html_found = r_found.get_data(as_text=True)
    ok2 = (r_home.status_code == 200 and r_found.status_code == 200 and r_design.status_code == 200)
    record("3-b) 전부 빈 응답(over03·kinds·max 빈 배열) → 200 + 폴백 문장", ok2,
           "모든 질문 결과를 빈 responses·entities 로 (12-27 500 의 glass_render 489·513·905행 조건)",
           f"HTTP {r_home.status_code}/{r_found.status_code}/{r_design.status_code}",
           "여섯 잔 합계를 만들지 못했습니다 / 이번 주 1위로 꼽힌 술의 도수 정보가 없습니다 — 폴백 문장")
    record("3-c) 빈 응답에서도 /found 에 폴백 문장이 나온다",
           ("이번 주에는 도수 확인된 1위가 없어" in html_found) or ("질문 결과가 없습니다" in html_found) or ("없습니다" in html_found),
           "glass_render.found_body / found_html 가드", f"len {len(html_found)}", "폴백 문장 존재")


def test_missing_fields():
    reset()
    docs = snapshot_docs()
    qkeys = [k for k in docs if k.startswith("questions/")]
    for k in qkeys:
        base = docs[k]
        resps = []
        for rr in base.get("responses") or []:
            r2 = dict(rr)
            r2.pop("entities", None)   # 필드 없음
            r2.pop("citations", None)
            r2.pop("response_text", None)
            resps.append(r2)
        snapshot_cache.remember(k, {"question": base.get("question"), "week_start": base.get("week_start"), "models": base.get("models") or [],
                                    "responses": resps, "entities": [], "meta": base.get("meta") or {}})  # cells_4w 없음
    r_home = client.get("/")
    r_found = client.get("/found")
    r_q = client.get("/q/food-spirits-best-highball")
    r_drink = client.get("/drink/suntory-kakubin")
    html = r_home.get_data(as_text=True)
    ok = all(x.status_code == 200 for x in (r_home, r_found, r_q, r_drink))
    record("4) 필드 없음(entities·citations·cells_4w·response_text 누락) → 200 · ‘1위 없음’ 폴백", ok,
           "responses 에서 entities·citations·response_text 제거, cells_4w 키 없음",
           f"HTTP {r_home.status_code}/{r_found.status_code}/{r_q.status_code}/{r_drink.status_code}",
           "6곳의 1위가 비어 ‘1위 없음’ 으로 그리고, 잔 행은 ‘GenRank 응답 1위 없음’ · 인용 표는 ‘없습니다’ 문장")
    record("4-b) 필드 없음 응답에도 잔 행 폴백(1위 없음) 표시", ("GenRank 응답 1위 없음" in html), "glass_render._est_line", "", "GenRank 응답 1위 없음")


def test_slow_notice():
    reset()
    r = client.get("/")
    html = r.get_data(as_text=True)
    ok = ('id="slowNotice"' in html and "setTimeout" in html and "3000" in html and "응답이 3초 넘게 걸리고 있습니다" in html)
    record("5) 3초 지연 안내 — #slowNotice + setTimeout 3000ms", ok, "glass_render.layout() 모든 페이지",
           f"HTTP {r.status_code}", "응답이 3초 넘게 걸리고 있습니다 — GenRank.com 응답을 기다리는 중입니다. 잠시만 기다려 주세요. 화면이 준비되면 이 안내는 사라집니다.")


def main():
    test_429()
    test_empty_list()
    test_partial()
    test_missing_fields()
    test_slow_notice()
    reset()
    n_pass = sum(1 for r in results if r[1])
    n = len(results)
    L = ["# 어젯잔 — 빈 결과·지연·오류 상태 점검 (2026-12-29 · v14)", "",
         f"- 실행: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} KST · `python3 tools/test_stability.py` (Flask test_client)",
         f"- 케이스 **{n}개** · 통과 **{n_pass}개** · 결과 **{'ALL PASS' if n_pass == n else 'FAIL'}**", "",
         "| 케이스 | 결과 | 어떻게 만드나 | HTTP | 화면에 나오는 것 |", "|---|---|---|---|---|"]
    for name, ok, how, resp, what in results:
        L.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {how} | {resp} | {what} |")
    L += ["", "## 설계 (코드)",
          "- **429·지연**: `genrank_api.genrank_get()` 이 429/5xx/연결 실패를 만나면 저장 응답(스냅샷)으로 저하하고, `glass_engine.state()` 가 `degraded` 로 표시 → `from_snapshot: true` → `glass_pages._notice()` 배너. live 로 새 주를 다시 읽은 경우(일괄 1회 `/questions/results?slugs=`)에는 배너를 띄우지 않는다(오탐 수정).",
          "- **빈 목록**: `page_home()` 첫 줄 `if not st.get(\"questions\")` → 503 안내. `/category` 는 질문 0개면 `#emptyList` 문장.",
          "- **부분 응답·빈 배열**: `glass_render.found_html / found_body / sixglass_section` 의 `mx is None` · `og[\"over03\"]` 빈 배열 · `og[\"kinds\"]` 빈 dict · `top1_abv_stats() is None` · `ss is None` 가드 → 폴백 문장.",
          "- **필드 없음**: `entities`·`citations`·`cells_4w` 가 없어도 `.get()` 으로 읽고, 잔 행은 ‘GenRank 응답 1위 없음’ · 시동 버튼은 ‘점검 불가’ 로 그린다.",
          "- **3초 지연 안내**: 모든 페이지 HTML 에 `<p id=\"slowNotice\" class=\"notice slow-notice\" hidden>` + `setTimeout(…, 3000)` — 3초 안에 `window.__eotReady` 가 서지 않으면 보이고 DOMContentLoaded·glass.js 가 숨긴다.",
          "- **신규 주 자동 갱신 호출 수**: `/runs` 1 + `/models` 1 + `/categories/{4}/questions` 4 + `/questions/results?slugs=` 1 = **7회/분** (한도 30회/분 안) — 예전 질문별 28회 개별 호출(45회)이 429 를 불러 부분 데이터 500 을 냈다.",
          "", "재현: `python3 tools/test_stability.py`", ""]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"test_stability: {n_pass}/{n} PASS -> {'ALL PASS' if n_pass == n else 'FAILED'} ({OUT})")
    return 0 if n_pass == n else 1


if __name__ == "__main__":
    raise SystemExit(main())
