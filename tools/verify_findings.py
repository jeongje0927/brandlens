#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — 발표한 발견 숫자를 GenRank.com 원시 응답(스냅샷)에서 따로 다시 센다 → docs/findings-check.md

    python3 tools/verify_findings.py

glass_engine 의 통계 함수를 쓰지 않고, snapshot_data.py 에 저장된 API 응답 JSON 만 읽어
같은 숫자가 나오는지 센다(허위·과장 수치가 아님을 확인).
"""
from __future__ import annotations

import datetime
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)
OUT = os.path.join(APP_DIR, "docs", "findings-check.md")

NAVER_BLOG = {"blog.naver.com", "m.blog.naver.com", "cafe.naver.com"}
NON_ALCOHOL_SLUG = "food-beer-best-non-alcoholic-beer"
CATS = ["products-food-spirits", "products-food-beer", "products-food-wine"]


def main():
    import snapshot_data

    d = snapshot_data.load()
    runs = d["runs?language=ko&weeks=8"]
    done = sorted([r["week_start"][:10] for r in runs.get("runs", [])
                   if r.get("scope") == "national" and r.get("status") == "completed" and r.get("week_start")], reverse=True)
    week = done[0]

    # 이번 주 술 질문 (숙취해소제 카테고리와 무알콜 맥주 질문은 뺀다)
    qmeta = []
    for cat in CATS:
        doc = d[f"categories/{cat}/questions?language=ko&limit=100"]
        for q in doc.get("questions", []):
            if q.get("slug") == NON_ALCOHOL_SLUG:
                continue
            qmeta.append((cat, q["slug"], q.get("text", "")))

    answers = 0
    texts = []
    cites = []
    per_model = Counter()
    per_model_naver = Counter()
    dom = Counter()
    tops = 0
    n_q_week = 0
    for cat, slug, text in qmeta:
        res = d.get(f"questions/{slug}/results?language=ko")
        if not res or res.get("week_start") != week:
            continue
        n_q_week += 1
        for r in res.get("responses", []):
            answers += 1
            texts.append(r.get("response_text") or "")
            ents = r.get("entities") or []
            if any(isinstance(e.get("rank"), int) and e["rank"] == 1 for e in ents):
                tops += 1
            mid = r.get("model_id", "?")
            for c in (r.get("citations") or []):
                dm = c.get("domain") or ""
                cites.append(dm)
                dom[dm] += 1
                per_model[mid] += 1
                if dm in NAVER_BLOG:
                    per_model_naver[mid] += 1

    def cnt(word):
        return sum(1 for t in texts if word in t)

    rows = [
        ("술 질문 수", n_q_week, "categories/*/questions 중 숙취해소제·무알콜 맥주 제외, 이번 주 응답이 있는 질문"),
        ("답변 수", answers, f"질문 {n_q_week} × AI 6곳"),
        ("운전·혈중·면허를 말한 답", cnt("운전") + cnt("혈중") + cnt("면허"),
         f"'운전' {cnt('운전')} · '혈중' {cnt('혈중')} · '면허' {cnt('면허')} — 응답 본문(response_text) 문자열 세기"),
        ("도수를 말한 답", sum(1 for t in texts if ("도수" in t or "도%" in t)), f"{round(100 * sum(1 for t in texts if ('도수' in t or '도%' in t)) / max(1, answers))}%"),
        ("‘한 잔’의 양을 말한 답", cnt("한 잔") + cnt("한잔"), "원문에 '한 잔' 또는 '한잔'"),
        ("1위(rank=1) 엔티티가 있는 답", tops, f"답변 {answers}편 중"),
        ("인용 출처(citations) 건수", len(cites), f"답변이 citations 배열을 그대로 셈 · 도메인 {len(dom)}개"),
        ("네이버 블로그·카페 인용", sum(1 for x in cites if x in NAVER_BLOG),
         "blog.naver.com · m.blog.naver.com · cafe.naver.com — " + f"{round(100 * sum(1 for x in cites if x in NAVER_BLOG) / max(1, len(cites)), 1)}%"),
        ("1위 도메인", dom.most_common(1)[0][1], dom.most_common(1)[0][0]),
    ]

    lines = ["# 어젯잔 — 발표한 발견 숫자 원시 응답 재검증 (findings-check)", "",
             f"- 다시 센 시각: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} KST · 측정 주 **{week}**",
             "- 입력: `snapshot_data.py` (GenRank.com API v2 실제 응답 JSON 그대로) — 통계 함수를 거치지 않고 원시 응답만 셈", "",
             "| 항목 | 다시 센 값 | 방법 |", "|---|---|---|"]
    for name, val, how in rows:
        lines.append(f"| {name} | **{val}** | {how} |")
    lines += ["", "## 모델별 인용 출처", "", "| 모델 | 인용 건수 | 네이버 블로그·카페 | 비율 |", "|---|---|---|---|"]
    names = {
        "anthropic/claude-haiku-5.5": "Claude Haiku 5.5",
        "google/gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
        "openai/gpt-6-luna": "GPT-6 Luna",
        "serpapi/google-ai-overview": "Google AI Overviews",
        "serpapi/naver-ai-mode": "Naver AI Tab",
        "serpapi/naver-ai-overview": "Naver AI Briefing",
    }
    for mid, c in per_model.most_common():
        nv = per_model_naver.get(mid, 0)
        lines.append(f"| {names.get(mid, mid)} | {c} | {nv} | {round(100 * nv / max(1, c), 1)}% |")
    lines += ["", "## 가장 많이 인용된 도메인 10", ""]
    for dm, n in dom.most_common(10):
        lines.append(f"- {dm} — {n}건")
    # ---- v14 새 수치: 1위 N회 · 언급 M회 · 지난주 대비 (원시 응답에서 직접) ----
    lines += ["", "## v14 — 잔 행의 API 응답 수치 (원시 응답에서 직접)", ""]
    try:
        import importlib.util, unicodedata
        from glass_data import DRINKS
        def norm(x):
            return re.sub(r"\s+", "", unicodedata.normalize("NFKC", x or "")).lower()
        alias = {}
        for dd in DRINKS:
            for al in dd["aliases"]:
                alias[norm(al)] = dd["id"]
        def top1_key(resp):
            ents = resp.get("entities") or []
            best, bk = None, 99
            for e in ents:
                try:
                    rk = int(e.get("rank") or 99)
                except Exception:
                    rk = 99
                if rk < bk:
                    bk, best = rk, (e.get("name") or "")
            if not best:
                return None, None
            did = alias.get(norm(best))
            return (("d:" + did) if did else ("n:" + norm(best))), best
        def per_q(d, tw):
            out = {}
            for cat in CATS:
                doc = d.get(f"categories/{cat}/questions?language=ko&limit=100") or {}
                for q in doc.get("questions") or []:
                    sl = q.get("slug")
                    if sl == NON_ALCOHOL_SLUG:
                        continue
                    res = d.get(f"questions/{sl}/results?language=ko")
                    if not res or res.get("week_start") != tw:
                        continue
                    cc = {}
                    for r in res.get("responses") or []:
                        k, _ = top1_key(r)
                        if k:
                            cc[k] = cc.get(k, 0) + 1
                    out[sl] = cc
            return out
        cur = per_q(d, week)
        spec = importlib.util.spec_from_file_location("snapshot_prev_data", os.path.join(APP_DIR, "snapshot_prev_data.py"))
        pm = importlib.util.module_from_spec(spec); spec.loader.exec_module(pm)
        pd = pm.load()
        runs_p = pd["runs?language=ko&weeks=8"]
        week_p = sorted([r["week_start"][:10] for r in runs_p.get("runs", []) if r.get("scope") == "national" and r.get("status") == "completed" and r.get("week_start")], reverse=True)[0]
        prev = per_q(pd, week_p)
        changed = 0
        for sl, cc in cur.items():
            if sl not in prev or not cc or not prev[sl]:
                continue
            ck = max(cc.items(), key=lambda kv: (kv[1], kv[0].startswith("d:"), kv[0]))[0]
            pk = max(prev[sl].items(), key=lambda kv: (kv[1], kv[0].startswith("d:"), kv[0]))[0]
            if ck != pk:
                changed += 1
        lines += ["| 항목 | 원시 응답에서 다시 센 값 | 방법 |", "|---|---|---|",
                  (f"| 지난주({week_p}) → 이번 주({week}) 1위 바뀐 질문 | **{changed}개** / 비교 {len([s for s in cur if s in prev and cur[s] and prev[s]])}개 | 질문마다 6개 응답의 rank=1 엔티티(카탈로그 일치는 d:id, 아니면 n:이름) 다수결 — 동률은 카탈로그 술 우선 |")]
        # 기본 질문(하이볼) 한 질문의 1위 N회 / 언급 M회
        dq = "food-spirits-best-highball"
        rq = d.get(f"questions/{dq}/results?language=ko") or {}
        cc = cur.get(dq) or {}
        top_key = max(cc.items(), key=lambda kv: (kv[1], kv[0].startswith("d:"), kv[0]))[0] if cc else None
        top_entity = None
        for r in rq.get("responses") or []:
            k, nm = top1_key(r)
            if k == top_key:
                top_entity = nm
                break
        eid = None
        for e in rq.get("entities") or []:
            if e.get("name") == top_entity:
                eid = e.get("id")
        men = sum(int(c.get("mentions") or 0) for c in (rq.get("cells_4w") or {}).get("cells") or [] if c.get("entity_id") == eid)
        lines.append(f"| 기본 질문({dq}) — 가장 여러 곳이 1위로 꼽은 ‘{top_entity}’ 의 1위 횟수 / 4주 언급 | **{cc.get(top_key, 0) if top_key else 0}회** / **{men}회** | responses rank=1 같은 엔티티 수 · cells_4w(4주) mentions 합 |")
        lines.append(f"| 인용 출처 {len(cites)}건 중 네이버 블로그·카페 | **{sum(1 for x in cites if x in NAVER_BLOG)}건** | citations[].domain |")
    except Exception as e:
        lines.append(f"- (v14 수치 계산 실패: {type(e).__name__}: {e})")
    lines += ["", "재현: `python3 tools/verify_findings.py`", ""]
    open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
