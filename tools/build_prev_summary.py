#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지난주 스냅샷(snapshot_prev_data.py) → prev_week.py (지난주 1위 요약, 작은 파이썬 파일)

'지난주 대비 1위 바뀐 술 N종' 재방문 훅과 잔 행의 '지난주 대비' 수치에 쓴다.
    python3 tools/build_prev_summary.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)

CATS = ["products-food-spirits", "products-food-beer", "products-food-wine", "products-health-hangover"]
NON_ALCOHOL_SLUG = "food-beer-best-non-alcoholic-beer"


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"\s+", "", s).lower()


def _kind(text: str) -> str:
    for pat, k in [(r"위스키|하이볼|버번|싱글몰트|피트", "whisky"), (r"소주|증류", "soju"),
                   (r"맥주|라거|밀맥주|흑맥주", "beer"), (r"와인|샴페인|스파클링", "wine")]:
        if re.search(pat, text or ""):
            return k
    return "other"


def main():
    from glass_data import DRINKS
    alias = {}
    for d in DRINKS:
        for a in d["aliases"]:
            alias[_norm(a)] = d["id"]
    spec = importlib.util.spec_from_file_location("snapshot_prev_data", os.path.join(APP_DIR, "snapshot_prev_data.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    d = m.load()
    runs = d["runs?language=ko&weeks=8"]
    done = sorted([r["week_start"][:10] for r in runs.get("runs", [])
                   if r.get("scope") == "national" and r.get("status") == "completed" and r.get("week_start")], reverse=True)
    week = done[0]

    qcounts, qwinner, qtext, qkind, drink_top1 = {}, {}, {}, {}, {}
    for cat in CATS:
        doc = d.get(f"categories/{cat}/questions?language=ko&limit=100") or {}
        for q in doc.get("questions") or []:
            slug = q.get("slug")
            if slug == NON_ALCOHOL_SLUG or cat == "products-health-hangover":
                continue
            res = d.get(f"questions/{slug}/results?language=ko")
            if not res or res.get("week_start") != week:
                continue
            qtext[slug] = q.get("text") or ""
            qkind[slug] = _kind(qtext[slug])
            counts, disp = {}, {}
            for r in res.get("responses") or []:
                ents = r.get("entities") or []
                top = None
                best = 99
                for e in ents:
                    try:
                        rk = int(e.get("rank") or 99)
                    except Exception:
                        rk = 99
                    if rk < best:
                        best, top = rk, e.get("name") or ""
                if not top:
                    continue
                did = alias.get(_norm(top))
                if did:
                    key = "d:" + did
                    disp.setdefault(key, DRINKS[[x["id"] for x in DRINKS].index(did)]["name"])
                    drink_top1[did] = drink_top1.get(did, 0) + 1
                else:
                    key = "n:" + _norm(top)
                    disp.setdefault(key, top)
                counts[key] = counts.get(key, 0) + 1
            qcounts[slug] = counts
            if counts:
                bk = max(counts.items(), key=lambda kv: (kv[1], kv[0].startswith("d:"), kv[0]))[0]
                qwinner[slug] = {"key": bk, "name": disp.get(bk, bk), "count": counts[bk]}
    out = [
        '# -*- coding: utf-8 -*-',
        f'"""지난주({week}) 1위 요약 — tools/build_prev_summary.py 가 snapshot_prev_data.py 에서 생성.',
        '잔 행의 "지난주 대비" 와 첫 화면 "지난주 대비 1위 바뀐 술 N종" 훅에 쓴다."""',
        'from __future__ import annotations',
        '',
        f'PREV_WEEK_START = {week!r}',
        f'PREV_QUESTION_COUNTS = {json.dumps(qcounts, ensure_ascii=False, sort_keys=True)}',
        f'PREV_QUESTION_WINNER = {json.dumps(qwinner, ensure_ascii=False, sort_keys=True)}',
        f'PREV_QUESTION_TEXT = {json.dumps(qtext, ensure_ascii=False, sort_keys=True)}',
        f'PREV_QUESTION_KIND = {json.dumps(qkind, ensure_ascii=False, sort_keys=True)}',
        f'PREV_DRINK_TOP1 = {json.dumps(drink_top1, ensure_ascii=False, sort_keys=True)}',
        '',
    ]
    open(os.path.join(APP_DIR, "prev_week.py"), "w", encoding="utf-8").write("\n".join(out))
    print("wrote prev_week.py ·", week, "· questions", len(qcounts), "· drinks", len(drink_top1))
    print("winners:", {k: v["name"] for k, v in list(qwinner.items())[:5]})


if __name__ == "__main__":
    main()
