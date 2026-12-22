"""BrandLens — 월요 마케팅 실행 워크플로우: 지역 상권 온도차 · 주간 실행 플랜 · 매체별 PR/콘텐츠 브리프 · .ics 캘린더.
그리고 GenRank.com/사이트 링크와 측정 주 라벨, 사용자·상황(user_problem) 정의.
"""
from __future__ import annotations

import copy
import html
import json
import math
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone, timedelta
from urllib.parse import quote, urlencode

import requests

import os
import re
from datetime import datetime, timedelta
from urllib.parse import quote

from helpers import (
    _now_iso,
)
from genrank_api import (
    ApiError, CACHE_TTL, KST, genrank_get,
)


SITE_BASE = os.environ.get("BRANDLENS_SITE_BASE", "https://brandlens-jeongje0927.vercel.app").rstrip("/")


LOCALES = {"ko": "ko-kr", "en": "en-us"}


OG_IMAGE_URL = SITE_BASE + "/og.png"


DEMO_BRANDS = {
    "ko": os.environ.get("BRANDLENS_DEMO_BRAND_KO", "스타벅스"),
    "en": os.environ.get("BRANDLENS_DEMO_BRAND_EN", "café-bustelo"),
}


REGION_PRIORITY_SLUGS = [
    "seoul-gangnam", "seoul-mapo", "seoul-songpa", "seoul-yongsan",
    "gg-suwon", "gg-bundang", "busan-haeundae",
    "busan", "daegu", "daejeon", "gwangju", "incheon", "jeju",
]


WEEKDAYS = {"ko": ["화", "수", "목", "금"], "en": ["Tue", "Wed", "Thu", "Fri"]}


TYPE_LABELS = {
    "ko": {"portal": "포털·블로그", "social": "소셜·영상", "community": "커뮤니티", "directory": "디렉터리",
           "shopping": "쇼핑", "media": "미디어", "reference": "레퍼런스", "public": "공공", "other": "기타"},
    "en": {"portal": "Portal · Blog", "social": "Social · Video", "community": "Community", "directory": "Directory",
           "shopping": "Shopping", "media": "Media", "reference": "Reference", "public": "Public", "other": "Other"},
}


def _type_label(t, lang="ko"):
    labels = TYPE_LABELS.get(lang, TYPE_LABELS["ko"])
    return labels.get(t or "other", labels.get("other", t or "other"))


def _qpath(value) -> str:
    return quote(str(value or ""), safe="")


def genrank_entity_url(slug, lang="ko"):
    return f"https://www.genrank.com/{LOCALES.get(lang, 'ko-kr')}/e/{_qpath(slug)}"


def genrank_category_url(key, lang="ko"):
    return f"https://www.genrank.com/{LOCALES.get(lang, 'ko-kr')}/c/{_qpath(key)}"


def genrank_question_url(slug, lang="ko"):
    return f"https://www.genrank.com/{LOCALES.get(lang, 'ko-kr')}/q/{_qpath(slug)}"


def site_brand_url(slug):
    return f"{SITE_BASE}/brand/{_qpath(slug)}"


def site_category_url(key):
    return f"{SITE_BASE}/category/{_qpath(key)}"


def site_question_url(slug):
    return f"{SITE_BASE}/question/{_qpath(slug)}"


def site_regions_url():
    return f"{SITE_BASE}/regions"


def _target_week_dates():
    """이번 주 화~금 날짜 (주말이면 다가오는 다음 주 화~금)."""
    today = datetime.now(KST).date()
    monday = today - timedelta(days=today.weekday())
    if today.weekday() >= 5:
        monday = monday + timedelta(days=7)
    return [monday + timedelta(days=i) for i in (1, 2, 3, 4)], monday


def _norm_sp(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def _name_matches(brand_names, cand) -> bool:
    c = _norm_sp(cand)
    if not c:
        return False
    for bn in brand_names:
        b = _norm_sp(bn)
        if len(b) < 2:
            continue
        if c == b or c.startswith(b + " ") or c.startswith(b + "(") or c.startswith(b + "-") or (len(b) >= 4 and c.startswith(b)):
            return True
    return False


def _user_problem(lang="ko") -> dict:
    if lang == "en":
        return {
            "who": "A solo or small F&B / franchise brand marketer or owner",
            "when": "Every Monday 9:00 AM, 15 minutes before the weekly marketing meeting — right after GenRank.com publishes the new weekly index",
            "before": "Copying 20 questions into 6 AI services one by one, screenshotting answers and organising them by hand — about 2 hours every week",
            "after": "A 30-second Monday execution briefing: win/lose questions, missing source domains, regional gaps and a Tue–Fri .ics action calendar",
            "line": "Every Monday 9:00 AM, 15 minutes before the weekly marketing meeting — 2 hours of copy-pasting 20 questions into 6 AI services becomes a 30-second execution briefing.",
        }
    return {
        "who": "1인·소규모 F&B/프랜차이즈 브랜드 마케터·대표",
        "when": "매주 월요일 오전 9시, 주간 마케팅 회의 15분 전 (GenRank.com 새 주간 데이터가 나온 직후)",
        "before": "6개 AI 서비스에 질문 20개를 하나씩 복붙하고 답변을 캡처·정리하던 약 2시간",
        "after": "30초 주간 실행 브리핑: 이긴 질문·진 질문, 빠진 출처 도메인, 지역 온도차, 화~금 .ics 실행 일정",
        "line": "매주 월요일 오전 9시, 주간 마케팅 회의 15분 전 — 6개 AI에 질문 20개를 직접 복붙·캡처하던 2시간을 30초 주간 실행 브리핑으로 줄입니다.",
    }


_BRIEF_CHANNEL_COPY = {
    "ko": {
        "community": {"format": "커뮤니티 체험기·비교 글 (네이버 카페·지역 맘카페·레딧 등)", "what": "직접 써 본 기준으로 비교표와 가격·위치·차별점을 담은 후기형 글"},
        "media": {"format": "보도자료·기고·인터뷰 (미디어)", "what": "업계 비교 데이터와 브랜드의 기준을 제시하는 전문가 코멘트형 기사"},
        "portal": {"format": "포털 정보성 콘텐츠 (네이버 블로그·포스트)", "what": "질문 문장을 제목으로 쓴 정보성 글 + 표·이미지·FAQ"},
        "social": {"format": "숏폼·카드뉴스 (유튜브 쇼츠·인스타 릴스)", "what": "30~60초 비교 포인트 + 고정 댓글에 링크"},
        "directory": {"format": "디렉터리 프로필·설명문 등재", "what": "카테고리·지역·서비스 설명을 최신 정보로 정리한 프로필"},
        "shopping": {"format": "판매 페이지·스토어 상품 설명 보강", "what": "비교표·리뷰 요약·FAQ를 추가한 상품/브랜드 페이지"},
        "reference": {"format": "레퍼런스·백과형 문서", "what": "정의·역사·비교·출처를 갖춘 중립적 문서"},
        "public": {"format": "공공·공식 채널 게시", "what": "공식 자료·보도 배포 채널에 게재"},
        "other": {"format": "인용 가능한 웹 콘텐츠", "what": "질문에 정면으로 답하는 표·수치·출처 포함 콘텐츠"},
    },
    "en": {
        "community": {"format": "Community review / comparison post (cafes, forums, Reddit)", "what": "Hands-on review with comparison table, price, location and differentiators"},
        "media": {"format": "Press release / contributed article / interview (media)", "what": "Expert-comment article with category data and the brand's criteria"},
        "portal": {"format": "Portal informational content (Naver Blog / Post)", "what": "Article titled with the exact question + table, images and FAQ"},
        "social": {"format": "Short video / card news (YouTube Shorts, Instagram Reels)", "what": "30–60s comparison hook + link in pinned comment"},
        "directory": {"format": "Directory profile / description listing", "what": "Up-to-date profile with category, region and service description"},
        "shopping": {"format": "Product / store page upgrade", "what": "Add comparison table, review summary and FAQ to the page"},
        "reference": {"format": "Reference / encyclopedic document", "what": "Neutral document with definition, history, comparison and sources"},
        "public": {"format": "Public / official channel posting", "what": "Publish on official data and press distribution channels"},
        "other": {"format": "Citable web content", "what": "Content with tables, numbers and sources that answers the question directly"},
    },
}


def compute_region_gap(d: dict, lang: str = "ko") -> dict:
    """지역 상권별(Regions API) AI 추천 온도차.

    브랜드의 카테고리 중 지역 질문(leaf)이 있는 대표 카테고리를 골라, 서울·경기·부산 등
    주요 지역의 지역 질문({leaf}--{region}) 결과를 한 번의 배치 호출로 읽어
    지역별 자사 노출률·순위·1위 브랜드·전국 대비 격차를 계산한다.
    """
    brand = d.get("brand") or {}
    bname = brand.get("name") or ""
    brand_names = [bname] + [a for a in (brand.get("aliases") or []) if a]
    national_rate = (brand.get("score_summary") or {}).get("inclusion_rate_4w") or 0.0
    out = {"available": False, "language": lang, "national_rate": national_rate,
           "priority_regions": [], "strong_regions": [], "regions": [], "summary": ""}
    try:
        reg_data = genrank_get("regions", {"language": lang}, ttl=6 * 3600)
        regs = reg_data.get("regions") or []
        by_slug = {r.get("slug"): r for r in regs}
        by_id = {r.get("id"): r for r in regs}
        leaf_keys = set()
        for r in regs:
            for l in r.get("leaves") or []:
                if l.get("key"):
                    leaf_keys.add(l["key"])
        cats = d.get("categories_ranked") or []
        cand = [c for c in cats if c.get("key") in leaf_keys]
        if not cand and (d.get("primary_category") or {}).get("key") in leaf_keys:
            cand = [d["primary_category"]]
        if not cand:
            out["reason"] = ("이 브랜드의 카테고리에는 아직 지역별 질문이 없습니다." if lang == "ko"
                             else "No regional questions exist for this brand's categories yet.")
            return out
        leaf = cand[0]
        leaf_key = leaf["key"]
        leaf_name = leaf.get("name") or leaf_key

        def _has_leaf(r):
            return any(l.get("key") == leaf_key for l in (r.get("leaves") or []))

        chosen, seen = [], set()
        for s in REGION_PRIORITY_SLUGS:
            r = by_slug.get(s)
            if r and r.get("id") not in seen and _has_leaf(r):
                chosen.append(r); seen.add(r.get("id"))
        if len(chosen) < 10:
            extra = [r for r in regs if r.get("id") not in seen and _has_leaf(r)]
            extra.sort(key=lambda r: -(len(r.get("leaves") or [])))
            for r in extra:
                chosen.append(r); seen.add(r.get("id"))
                if len(chosen) >= 12:
                    break
        chosen = chosen[:13]
        qslugs = [f"{leaf_key}--{r.get('slug')}" for r in chosen]
        batch = genrank_get("questions/results", {"slugs": ",".join(qslugs), "language": lang}, ttl=CACHE_TTL)
        res_by_slug = {(x.get("question") or {}).get("slug"): x for x in (batch.get("results") or [])}

        rows = []
        for r in chosen:
            qslug = f"{leaf_key}--{r.get('slug')}"
            res = res_by_slug.get(qslug)
            if not res:
                continue
            responses = res.get("responses") or []
            ents = {e.get("id"): e for e in (res.get("entities") or [])}
            matched = {eid for eid, e in ents.items() if _name_matches(brand_names, e.get("name"))}
            hits = trials = 0
            ranks = []
            for resp in responses:
                if resp.get("status") == "failed":
                    continue
                trials += 1
                rh = [e for e in (resp.get("entities") or []) if e.get("id") in matched]
                if rh:
                    hits += 1
                    ranks.append(min((e.get("rank") or 999) for e in rh))
            week_rate = round(hits / trials, 4) if trials else 0.0
            cells = {}
            for c in (res.get("cells_4w") or {}).get("cells") or []:
                eid = c.get("entity_id")
                agg = cells.setdefault(eid, {"m": 0, "t": 0})
                agg["m"] += c.get("mentions") or 0
                agg["t"] += c.get("trials") or 0
            m4 = sum(cells.get(eid, {}).get("m", 0) for eid in matched)
            t4 = sum(cells.get(eid, {}).get("t", 0) for eid in matched)
            rate4 = round(m4 / t4, 4) if t4 else 0.0
            ranked = sorted(((eid, v["m"]) for eid, v in cells.items() if v["m"] > 0), key=lambda kv: -kv[1])
            pos_in_region = None
            for pos, (eid, _m) in enumerate(ranked, 1):
                if eid in matched:
                    pos_in_region = pos; break
            top = [{"id": eid, "slug": (ents.get(eid) or {}).get("slug"),
                    "name": (ents.get(eid) or {}).get("name") or "", "mentions": m}
                   for eid, m in ranked[:3]]
            parent = by_id.get(r.get("parent_id")) or {}
            if r.get("level") == "sido":
                disp = r.get("name_ko") if lang == "ko" else (r.get("name_en") or r.get("name_ko"))
            else:
                pname = (parent.get("name_ko") or "") if lang == "ko" else (parent.get("name_en") or parent.get("name_ko") or "")
                if lang == "ko":
                    pshort = pname.replace("특별자치도", "").replace("특별시", "").replace("광역시", "").replace("도", "")
                else:
                    pshort = pname.split(" ")[0] if pname else ""
                cname = r.get("name_ko") if lang == "ko" else (r.get("name_en") or r.get("name_ko"))
                disp = f"{pshort} {cname}".strip()
            rows.append({
                "region_id": r.get("id"), "region_slug": r.get("slug"), "name": disp,
                "level": r.get("level"), "parent_slug": parent.get("slug"),
                "question_slug": qslug, "question_text": (res.get("question") or {}).get("text"),
                "genrank_url": genrank_question_url(qslug, lang),
                "week_rate": week_rate, "week_hits": hits, "week_trials": trials,
                "rate_4w": rate4, "mentions_4w": m4, "trials_4w": t4,
                "delta_pp": round((rate4 - national_rate) * 100.0, 1),
                "mean_rank": round(sum(ranks) / len(ranks), 1) if ranks else None,
                "rank_in_region": pos_in_region, "total_ranked": len(ranked),
                "top_entities": top, "matched_entities": len(matched),
            })
        if not rows:
            out["reason"] = ("지역 질문 응답을 아직 읽을 수 없습니다." if lang == "ko"
                             else "Regional question results are not readable yet.")
            return out
        rows.sort(key=lambda x: (-x["rate_4w"], -x["week_rate"], x["name"]))
        zero = [x for x in rows if x["rate_4w"] <= 0.0001]
        weak = sorted([x for x in rows if x["rate_4w"] < max(0.02, national_rate * 0.6)],
                      key=lambda x: (x["rate_4w"], x["week_rate"]))[:3]
        strong = [x for x in rows if x["rate_4w"] > 0][:3]
        out.update({
            "available": True,
            "category": {"key": leaf_key, "name": leaf_name, "genrank_url": genrank_category_url(leaf_key, lang)},
            "national_rate": national_rate,
            "regions": rows,
            "priority_regions": weak,
            "strong_regions": strong,
            "zero_regions": len(zero),
            "weeks_window": (res_by_slug.get(qslugs[0], {}).get("cells_4w") or {}).get("to_week"),
        })
        top_r, low_r = rows[0], rows[-1]
        if lang == "en":
            out["summary"] = (f"National AI visibility is {national_rate*100:.1f}%, but in regional high-street questions "
                              f"{len(zero)} of {len(rows)} regions show 0%. Highest: {top_r['name']} ({top_r['rate_4w']*100:.1f}%); "
                              f"lowest: {low_r['name']} ({low_r['rate_4w']*100:.1f}%).")
        else:
            out["summary"] = (f"전국 AI 노출률 {national_rate*100:.1f}% 대비, 지역 상권 질문에서는 {len(rows)}개 지역 중 "
                              f"{len(zero)}개 지역이 0%입니다. 가장 높은 지역은 {top_r['name']}({top_r['rate_4w']*100:.1f}%), "
                              f"가장 낮은 지역은 {low_r['name']}({low_r['rate_4w']*100:.1f}%)입니다.")
        return out
    except ApiError as e:
        out["reason"] = ("지역 데이터를 불러오지 못했습니다: " if lang == "ko" else "Could not load regional data: ") + e.message
        return out


def _insight_task(ins, d, lang="ko"):
    """처방전 인사이트 1건 → 주간 실행 항목(제목·행동·근거·질문 링크)."""
    code = ins.get("code") or ""
    p = ins.get("params") or {}
    ko = lang != "en"
    bname = (d.get("brand") or {}).get("name") or ""
    qslug = p.get("slug")
    q = next((x for x in (d.get("questions") or []) if x.get("slug") == qslug), None) if qslug else None
    ev = []
    title = action = ""
    pct0 = lambda v: f"{round((v or 0) * 100, 1)}%"
    if code == "gap_question":
        rivals = ", ".join(f"{r.get('name')} {round((r.get('inclusion') or 0) * 100)}%" for r in (p.get("rivals") or [])[:3])
        title = (f"‘{p.get('question')}’ 질문 공백 메우기" if ko else f"Close the gap on “{p.get('question')}”")
        action = ("이 질문 문장을 그대로 제목·소제목에 쓴 비교·가이드 콘텐츠를 만들어 AI가 자주 인용하는 매체(블로그·커뮤니티·미디어)에 이번 주 안에 발행하세요."
                  if ko else "Publish comparison/guide content that uses this exact question as its title and place it on sources AI cites (blogs, communities, media) this week.")
        if rivals:
            ev.append(("경쟁사 등장: " if ko else "Rivals named: ") + rivals)
        ev.append("우리 브랜드 노출 0%" if ko else "Our visibility 0%")
    elif code == "behind_questions":
        items = p.get("items") or []
        title = (f"열세 질문 {p.get('count')}개 역전" if ko else f"Flip {p.get('count')} losing questions")
        action = ("노출률 격차가 큰 질문부터 경쟁사 대비 차별점·수치·제3자 인용을 보강한 콘텐츠를 발행하세요."
                  if ko else "Start with the biggest gaps and add differentiators, numbers and third-party citations to the content.")
        for it in items[:3]:
            ev.append(f"{it.get('question')} — " + (f"우리 {pct0(it.get('ours'))} vs {it.get('rival_name')} {pct0(it.get('rival'))}"
                                                      if ko else f"us {pct0(it.get('ours'))} vs {it.get('rival_name')} {pct0(it.get('rival'))}"))
    elif code == "weak_surface":
        ours = p.get("ours") or {}; rival = p.get("rival") or {}
        title = (f"{p.get('surface')} 약점 보강" if ko else f"Strengthen your weak spot on {p.get('surface')}")
        action = ("이 AI 서비스가 자주 인용하는 출처 유형과 답변 스타일(표·랭킹·비교)에 맞는 콘텐츠를 우선 준비하세요."
                  if ko else "Prepare content that matches the source types and answer style (tables, rankings, comparisons) this service cites most.")
        ev.append(f"{p.get('surface')}: " + (f"우리 {pct0(ours.get('rate'))} vs {rival.get('name')} {pct0(rival.get('rate'))}"
                                              if ko else f"us {pct0(ours.get('rate'))} vs {rival.get('name')} {pct0(rival.get('rate'))}"))
    elif code == "strong_surface":
        ours = p.get("ours") or {}
        title = (f"{p.get('surface')} 강점 확장" if ko else f"Extend your lead on {p.get('surface')}")
        action = ("강세인 서비스의 성공 메시지·근거를 다른 AI 서비스용 콘텐츠로 재가공하세요."
                  if ko else "Repackage the winning message for the other AI services.")
        ev.append(f"{p.get('surface')}: " + (f"우리 {pct0(ours.get('rate'))} · 격차 +{pct0(p.get('gap'))}" if ko else f"us {pct0(ours.get('rate'))} · +{pct0(p.get('gap'))}"))
    elif code == "source_gap":
        title = (f"{p.get('domain')} 인용 확보" if ko else f"Get cited on {p.get('domain')}")
        action = ("이 도메인에 우리 브랜드가 등장하는 콘텐츠(리뷰·기사·커뮤니티 글·판매 페이지)를 확보하세요."
                  if ko else "Secure content that features your brand on this domain (reviews, articles, community posts, product pages).")
        ev.append(f"{p.get('domain')}: " + (f"응답 {p.get('responses')}·질문 {p.get('questions')}" if ko else f"{p.get('responses')} responses · {p.get('questions')} questions"))
        if p.get("rivals"):
            ev.append(("경쟁사 인용: " if ko else "Rivals cited: ") + ", ".join((f"{r.get('name')} {r.get('answers')}회" if ko else f"{r.get('name')} {r.get('answers')}×") for r in (p.get("rivals") or [])[:3]))
    elif code == "source_mix":
        tl = _type_label(p.get("type"), lang)
        title = (f"{tl} 중심 인용 대응" if ko else f"Answer the {tl} citation mix")
        action = ("인용 비중이 가장 큰 출처 유형과 상위 도메인 접점부터 확보하세요."
                  if ko else "Start with the source type that carries the most citations and the top domains.")
        ev.append((f"{tl} {p.get('share_pct')}% · {p.get('top_domain')} {p.get('top_responses')}회" if ko else f"{tl} {p.get('share_pct')}% · {p.get('top_domain')} {p.get('top_responses')}×"))
    elif code == "rank_slip":
        title = (f"순위 하락 {p.get('prev_rank')}→{p.get('rank')}위 원인 점검" if ko else f"Investigate rank slip {p.get('prev_rank')}→{p.get('rank')}")
        action = ("하락이 시작된 질문의 답변과 경쟁사가 새로 인용된 출처를 확인하세요."
                  if ko else "Review the questions that slipped and the sources rivals newly got cited by.")
        ev.append((f"현재 {p.get('rank')}위 (전주 {p.get('prev_rank')}위)" if ko else f"now #{p.get('rank')} (prev. #{p.get('prev_rank')})"))
    elif code == "rank_up":
        title = (f"순위 상승 {p.get('prev_rank')}→{p.get('rank')}위 요인 확장" if ko else f"Extend the rank gain {p.get('prev_rank')}→{p.get('rank')}")
        action = ("상승을 이끈 질문·서비스·메시지를 찾아 유사 질문으로 확장하세요."
                  if ko else "Find the questions, services and messages behind the rise and extend them.")
        ev.append((f"현재 {p.get('rank')}위 (전주 {p.get('prev_rank')}위)" if ko else f"now #{p.get('rank')} (prev. #{p.get('prev_rank')})"))
    elif code == "strength_question":
        title = (f"‘{p.get('question')}’ 강점 재활용" if ko else f"Reuse the strong answer on “{p.get('question')}”")
        action = ("이 질문에서 통한 차별점·표현·근거를 다른 콘텐츠와 홍보 문구에 재활용하세요."
                  if ko else "Reuse the winning differentiators, wording and evidence in other content and marketing copy.")
        ev.append((f"노출률 {pct0(p.get('inclusion'))} · 평균 {p.get('mean_rank') if p.get('mean_rank') is not None else '—'}위"
                   if ko else f"visibility {pct0(p.get('inclusion'))} · mean rank {p.get('mean_rank') if p.get('mean_rank') is not None else '—'}"))
    elif code == "co_mention":
        title = (f"‘{p.get('name')}’ 공언급 비교 콘텐츠" if ko else f"“{p.get('name')}” comparison content")
        action = (f"‘{p.get('name')} vs {bname}’ 비교 콘텐츠를 만들어 함께 추천되는 흐름을 선점하세요."
                  if ko else f"Build “{p.get('name')} vs {bname}” content to capture the co-recommendation.")
        ev.append((f"공언급 {p.get('answers')}회 · 질문 {p.get('questions')}개" if ko else f"{p.get('answers')} co-mentions · {p.get('questions')} questions"))
    else:
        title = code.replace("_", " ").title()
        action = ""
    return {
        "code": code, "priority": ins.get("priority") or 3, "title": title, "action": action,
        "evidence": [x for x in ev if x],
        "question_slug": qslug, "question_text": (q or {}).get("text") if q else None,
        "domain": p.get("domain") if code == "source_gap" else None,
        "site_link": site_question_url(qslug) if qslug else None,
        "genrank_url": genrank_question_url(qslug, lang) if qslug else None,
    }


def _krw_label(n, lang="ko") -> str:
    try:
        v = int(n)
    except (TypeError, ValueError):
        return "—"
    if lang == "en":
        return f"₩{v:,}"
    if v >= 10000 and v % 10000 == 0:
        return f"{v // 10000:,}만 원"
    return f"{v:,}원"


def _build_weekly_plan(d, lang="ko", alloc=None):
    """처방전 인사이트 + 예산 배분의 지역 타깃·질문 공략 금액을 화~금 실행 일정으로 엮는다."""
    insights = d.get("insights") or []
    days, monday = _target_week_dates()
    slots = WEEKDAYS.get(lang, WEEKDAYS["ko"])
    ko = lang != "en"
    tasks = []
    n = min(len(insights), 8)
    for i, ins in enumerate(insights[:n]):
        tasks.append(_insight_task(ins, d, lang))
    if alloc:
        # 약세 지역 상권 타깃 2곳을 실행 항목으로 추가 (계산된 지역 예산 포함)
        for r in (alloc.get("regions") or [])[:2]:
            amt = int(r.get("amount_krw") or 0)
            qtext = r.get("question_text") or ""
            top = r.get("top_rival") or ("경쟁 브랜드" if ko else "rivals")
            rate = round(float(r.get("rate_4w") or 0) * 100, 1)
            title = ((f"{r.get('name')} 상권 공략 — 지역 예산 {_krw_label(amt, lang)}" if ko
                      else f"Win {r.get('name')} high street — {_krw_label(amt, lang)}"))
            action = ((f"지역 질문 ‘{qtext}’에 답하는 로컬 블로그·맘카페·지도 리뷰 3건을 발행하세요. 지역 1위 {top} 대비 우리 4주 노출률 {rate}%." if ko
                       else f"Publish three local blog/community/map-review posts answering ‘{qtext}’. Regional #1 is {top}; our 4w visibility is {rate}%."))
            tasks.append({
                "code": "region_target", "priority": 1, "title": title, "action": action,
                "evidence": [x for x in [r.get("rationale")] if x],
                "question_slug": r.get("question_slug"), "question_text": qtext,
                "domain": None, "region_name": r.get("name"), "budget_krw": amt,
                "site_link": r.get("site_link"), "genrank_url": r.get("genrank_url"),
            })
        # 질문 공략 금액 · 도메인 예산을 기존 항목에 연결
        rq = {q.get("slug"): q for q in (alloc.get("rival_questions") or [])}
        chs = {c.get("domain"): c for c in (alloc.get("channels") or [])}
        for t in tasks:
            if t.get("question_slug") in rq and not t.get("budget_krw"):
                t["budget_krw"] = int(rq[t["question_slug"]].get("amount_krw") or 0)
            if t.get("domain") in chs and not t.get("budget_krw"):
                t["budget_krw"] = int(chs[t["domain"]].get("amount_krw") or 0)
            if t.get("budget_krw") and not t.get("budget_label"):
                t["budget_label"] = _krw_label(t["budget_krw"], lang)
    m = len(tasks)
    day_counts = {}
    for i, t in enumerate(tasks):
        di = min(3, int(i * 4 / max(m, 1)))
        k = day_counts.get(di, 0)
        day_counts[di] = k + 1
        start_h = [9, 11, 14][min(k, 2)]
        day_date = days[di]
        t.update({
            "index": i + 1, "day": slots[di], "day_index": di, "date": day_date.isoformat(),
            "date_label": (f"{day_date.month}월 {day_date.day}일" if ko else day_date.strftime("%b %-d")),
            "start": f"{start_h:02d}:00", "end": f"{start_h:02d}:30",
        })
    return tasks


def _build_brief(d, lang="ko", alloc=None):
    """빠진 출처 도메인 + 열세 질문의 실제 수치로 매체별 PR·콘텐츠 브리프를 만든다.
    alloc(예산 배분표)이 있으면 맨 앞에 주간 예산 배분·지역 타깃·질문 공략 금액을 자동 반영한다."""
    ko = lang != "en"
    alloc = alloc or d.get("allocation") or None
    brand = d.get("brand") or {}
    pc = d.get("primary_category") or {}
    bname = brand.get("name") or ""
    wk = d.get("week_label") or ""
    ss = brand.get("score_summary") or {}
    plan = d.get("weekly_plan") or []
    gaps = [g for g in (d.get("source_gap") or []) if (g.get("responses") or 0) > 0]
    gaps = sorted(gaps, key=lambda g: (0 if g.get("rivals") else 1, -(g.get("responses") or 0)))
    losing = [q for q in (d.get("questions") or []) if q.get("verdict") in ("gap", "behind")]
    losing = sorted(losing, key=lambda q: (0 if q.get("verdict") == "gap" else 1, -((q.get("best_rival") or {}).get("inclusion") or 0)))
    top_lose = losing[0] if losing else None
    copy_map = _BRIEF_CHANNEL_COPY["en" if not ko else "ko"]
    channels = []
    for g in gaps[:4]:
        ty = g.get("type") or "other"
        cc = copy_map.get(ty, copy_map["other"])
        rivals = g.get("rivals") or []
        rival_txt = ", ".join((f"{r.get('name')} {r.get('answers')}회" if ko else f"{r.get('name')} {r.get('answers')}×") for r in rivals[:3])
        hl = []
        if top_lose:
            qt = top_lose.get("text") or ""
            rv = rivals[0]["name"] if rivals else ("경쟁 브랜드" if ko else "rivals")
            if ko:
                hl = [f"‘{qt}’ — {bname}가 제시하는 선택 기준", f"{bname} vs {rv}, GenRank.com 데이터로 비교", f"이번 주 {pc.get('name', '')}에서 {bname}가 밀리는 이유와 반전 포인트"]
            else:
                hl = [f"‘{qt}’ — how {bname} chooses", f"{bname} vs {rv}, compared with GenRank.com data", f"Why {bname} trails this week in {pc.get('name', '')} — and how to flip it"]
        must = [("측정 주 " if ko else "Week ") + f"{wk}"]
        if top_lose:
            ours = (top_lose.get("ours") or {}).get("inclusion") or 0
            riv = (top_lose.get("best_rival") or {}).get("inclusion") or 0
            rname = (top_lose.get("best_rival") or {}).get("name") or ("경쟁사" if ko else "rival")
            must.append((f"우리 노출률 {round(ours*100,1)}% vs {rname} {round(riv*100,1)}% (4주)" if ko else f"our visibility {round(ours*100,1)}% vs {rname} {round(riv*100,1)}% (4w)"))
        must.append((f"카테고리 순위 {pc.get('rank')}/{pc.get('total')} · AI 노출률 {round((ss.get('inclusion_rate_4w') or 0)*100,1)}% ({ss.get('mentions_4w')}/{ss.get('trials_4w')})"
                     if ko else f"category rank {pc.get('rank')}/{pc.get('total')} · AI visibility {round((ss.get('inclusion_rate_4w') or 0)*100,1)}% ({ss.get('mentions_4w')}/{ss.get('trials_4w')})"))
        channels.append({
            "domain": g.get("domain"), "type": ty, "type_label": _type_label(ty, lang),
            "format": cc["format"], "what": cc["what"],
            "responses": g.get("responses"), "questions": g.get("questions"), "models": g.get("models"),
            "rivals": rivals[:3], "rival_text": rival_txt,
            "top_url": g.get("top_url"),
            "headlines": hl, "must_include": must,
            "checklist": (["질문 문장을 제목·첫 문단에 그대로 사용", "우리 브랜드 수치·표·출처를 함께 제시", f"GenRank.com 원문 링크로 근거 연결", "발행 후 색인 요청·SNS 배포"]
                          if ko else ["Use the exact question in the title and first paragraph", "Include our numbers, tables and sources", "Link to the GenRank.com source page", "Request indexing and share on social after publishing"]),
            "genrank_url": genrank_question_url(top_lose["slug"], lang) if top_lose else genrank_category_url(pc.get("key"), lang),
        })
    alloc_ch = {c.get("domain"): c for c in ((alloc or {}).get("channels") or [])} if alloc else {}
    losing_out = []
    for q in losing[:4]:
        rv = q.get("best_rival") or {}
        losing_out.append({
            "slug": q.get("slug"), "text": q.get("text"), "verdict": q.get("verdict"),
            "ours": round((q.get("ours") or {}).get("inclusion") or 0, 4),
            "rival_name": rv.get("name"), "rival": round(rv.get("inclusion") or 0, 4),
            "site_link": site_question_url(q.get("slug")), "genrank_url": genrank_question_url(q.get("slug"), lang),
        })
    for ch in channels:
        ac = alloc_ch.get(ch.get("domain"))
        if ac:
            ch["amount_krw"] = ac.get("amount_krw")
            ch["amount_label"] = _krw_label(ac.get("amount_krw"), lang)
            ch["roi_score"] = ac.get("roi_score")
            ch["share_pct"] = ac.get("share_pct")
    rg = d.get("regions_gap") or {}
    up = d.get("user_problem") or {}

    L = []
    L.append((f"# [BrandLens 주간 실행 브리프] {bname} — {wk}" if ko else f"# [BrandLens weekly execution brief] {bname} — {wk}"))
    L.append("")
    L.append((f"> 매주 월요일 오전 9시, 주간 마케팅 회의 15분 전에 여는 30초 브리핑 · 출처: GenRank.com (GenRank.com API v2) · 측정 주 {wk} · 방법론 {d.get('methodology_version') or '—'}" if ko else
              f"> A 30-second briefing for Monday 9:00 AM, 15 minutes before the weekly marketing meeting · Source: GenRank.com (API v2) · Week {wk} · Methodology {d.get('methodology_version') or '—'}"))
    L.append("")
    L.append(_fmt_score_line(d, lang))
    L.append("")
    if alloc:
        L.append((f"## 0. 주간 예산 배분 — {alloc.get('budget_label')} · 목표: {alloc.get('goal_label')}" if ko else
                  f"## 0. Weekly budget allocation — {alloc.get('budget_label')} · goal: {alloc.get('goal_label')}"))
        for b in (alloc.get("buckets") or []):
            if b.get("amount_krw"):
                L.append((f"- **{b.get('label')}**: {b.get('amount_krw'):,}원 ({_krw_label(b.get('amount_krw'), lang)}, {b.get('share_pct')}%)" if ko else
                          f"- **{b.get('label')}**: {b.get('amount_krw'):,} KRW ({b.get('share_pct')}%)"))
        if alloc.get("channels"):
            L.append("")
            L.append(("### 0.1 매체별 집행 금액 — 빠진 출처 도메인 쟁탈 ROI" if ko else "### 0.1 Spend by media domain — missing-source capture ROI"))
            for c in alloc["channels"]:
                L.append((f"- {c.get('domain')} ({c.get('type_label')}) — **{c.get('amount_krw'):,}원** ({c.get('share_pct')}%) · ROI {c.get('roi_score')} · {c.get('rationale')} · GenRank.com: {c.get('genrank_url')}"))
        if alloc.get("regions"):
            L.append("")
            L.append(("### 0.2 지역 타깃 배분 — 약세 상권" if ko else "### 0.2 Regional target spend — weak high streets"))
            for r in alloc["regions"]:
                L.append((f"- {r.get('name')} — **{r.get('amount_krw'):,}원** ({r.get('share_pct')}%) · {r.get('rationale')} · 질문: {r.get('question_text') or '—'} · GenRank.com: {r.get('genrank_url')}"))
        if alloc.get("rival_questions"):
            L.append("")
            L.append(("### 0.3 경쟁사 역전 질문 공략" if ko else "### 0.3 Rival-overtake question pushes"))
            for q in alloc["rival_questions"]:
                L.append((f"- [{q.get('verdict_label')}] {q.get('text')} — **{q.get('amount_krw'):,}원** ({q.get('share_pct')}%) · {q.get('rationale')} · GenRank.com: {q.get('genrank_url')}"))
        L.append("")
    L.append(("## 1. 이번 주 실행 캘린더 (화~금)" if ko else "## 1. This week's execution calendar (Tue–Fri)"))
    for t in plan:
        L.append(f"- **{t.get('day')} {t.get('date_label')} {t.get('start')} · P{t.get('priority')} {t.get('title')}** — {t.get('action')} (근거: {'; '.join(t.get('evidence') or [])})")
    if plan:
        L.append("")
        L.append((f"캘린더 파일(.ics): {SITE_BASE}{d.get('workflow_links', {}).get('calendar_ics', '')}" if ko else f"Calendar file (.ics): {SITE_BASE}{d.get('workflow_links', {}).get('calendar_ics', '')}"))
    L.append("")
    L.append(("## 2. 매체별 PR·콘텐츠 브리프 (빠진 출처 도메인 기반)" if ko else "## 2. PR & content brief by channel (from missing source domains)"))
    if not channels:
        L.append(("- 이번 주에는 빠진 출처 도메인이 없습니다." if ko else "- No missing source domains this week."))
    for i, ch in enumerate(channels, 1):
        L.append(f"### 2.{i} {ch['domain']} ({ch['type_label']})")
        L.append(f"- 왜: 이번 주 이 카테고리 답변 {ch['responses']}개·질문 {ch['questions']}개에서 인용됨" + (f" / 경쟁사 인용: {ch['rival_text']}" if ch['rival_text'] else " / 우리 브랜드 답변에는 없음"))
        if ch.get("amount_krw") is not None:
            L.append(f"- 배정 예산: {ch['amount_krw']:,}원 ({ch.get('amount_label') or _krw_label(ch['amount_krw'], lang)}, 비중 {ch.get('share_pct')}% · ROI {ch.get('roi_score')})")
        L.append(f"- 무엇을: {ch['format']} — {ch['what']}")
        if ch.get("top_url") and ch["top_url"].get("url"):
            L.append(f"- 참고 페이지: {ch['top_url'].get('title') or ''} {ch['top_url'].get('url')}")
        for h in ch["headlines"]:
            L.append(f"- 헤드라인 아이디어: {h}")
        L.append(f"- 반드시 포함: {' / '.join(ch['must_include'])}")
        L.append(f"- 체크리스트: {' → '.join(ch['checklist'])}")
        L.append(f"- GenRank.com 원문: {ch['genrank_url']}")
        L.append("")
    L.append(("## 3. 열세·공백 질문 대응 메시지" if ko else "## 3. Messaging for losing / gap questions"))
    for q in losing_out:
        L.append(f"- **[{q['verdict']}] {q['text']}** — 우리 {round(q['ours']*100,1)}% vs {q['rival_name'] or '경쟁사'} {round(q['rival']*100,1)}% · GenRank.com: {q['genrank_url']}")
    if not losing_out:
        L.append(("- 열세·공백 질문이 없습니다." if ko else "- No losing or gap questions."))
    L.append("")
    L.append(("## 4. 지역 상권별 AI 추천 온도차" if ko else "## 4. Regional AI recommendation temperature gap"))
    if rg.get("available"):
        L.append(f"- {rg.get('summary')}")
        for r in (rg.get("priority_regions") or []):
            L.append(f"- 우선 공략: {r['name']} — 4주 노출률 {round(r['rate_4w']*100,1)}% (전국 {round(rg.get('national_rate',0)*100,1)}%, 격차 {r['delta_pp']}%p) · 1위 {', '.join(t['name'] for t in (r.get('top_entities') or [])[:2])} · GenRank.com: {r['genrank_url']}")
    else:
        L.append(f"- {rg.get('reason') or ('지역 데이터 없음' if ko else 'No regional data')}")
    if alloc and alloc.get("regions"):
        L.append(("- 배분된 지역 타깃 예산:" if ko else "- Allocated regional target budget:"))
        for r in alloc["regions"]:
            L.append(f"  - {r.get('name')} **{r.get('amount_krw'):,}원** ({r.get('share_pct')}%) — 질문: {r.get('question_text') or '—'} · GenRank.com: {r.get('genrank_url')}")
    L.append("")
    L.append(("## 5. 근거 데이터 & 출처" if ko else "## 5. Evidence & sources"))
    L.append(f"- 브랜드 GenRank.com: {brand.get('genrank_url')}")
    L.append(f"- 카테고리 GenRank.com: {pc.get('genrank_url')}")
    L.append(f"- BrandLens 브랜드 페이지: {brand.get('page_url')}")
    L.append((f"- 출처: GenRank.com · BrandLens 지수는 GenRank.com 공식 지표가 아닌 자체 합성 지표입니다." if ko else "- Source: GenRank.com · The BrandLens score is our own composite metric, not an official GenRank.com score."))
    L.append("")
    md = "\n".join(L)
    filename = f"brandlens-brief-{_ascii_slug(brand.get('slug') or bname)}-{(d.get('week_start') or wk or '')[:10]}.md"
    return {
        "title": (f"{bname} 주간 실행 브리프 — {wk}" if ko else f"{bname} weekly execution brief — {wk}"),
        "markdown": md, "filename": filename,
        "channels": channels, "losing_questions": losing_out, "weekly_plan": plan,
        "allocation": ({"budget_krw": alloc.get("budget_krw"), "budget_label": alloc.get("budget_label"),
                        "goal": alloc.get("goal"), "goal_label": alloc.get("goal_label"),
                        "buckets": alloc.get("buckets")} if alloc else None),
        "generated_at": _now_iso(),
    }


def _slugify(s):
    s = re.sub(r"[^0-9A-Za-z가-힣_-]+", "-", str(s or "brand")).strip("-")
    return s or "brand"


def _ascii_slug(s):
    s = re.sub(r"[^0-9A-Za-z]+", "-", str(s or "")).strip("-").lower()
    return s or "brand"


def _fmt_score_line(d, lang="ko"):
    b = d.get("brand") or {}; pc = d.get("primary_category") or {}; sc = d.get("score") or {}
    ss = b.get("score_summary") or {}
    if lang == "en":
        return (f"**{b.get('name')}** · BrandLens score **{sc.get('value')} ({sc.get('grade')})** · {pc.get('name')} rank **{pc.get('rank')}/{pc.get('total')}** · "
                f"AI answer visibility **{round((ss.get('inclusion_rate_4w') or 0)*100,1)}%** ({ss.get('mentions_4w')}/{ss.get('trials_4w')}, 4w) · week {d.get('week_label')}")
    return (f"**{b.get('name')}** · BrandLens 지수 **{sc.get('value')} ({sc.get('grade')})** · {pc.get('name')} 순위 **{pc.get('rank')}/{pc.get('total')}** · "
            f"AI 답변 노출률 **{round((ss.get('inclusion_rate_4w') or 0)*100,1)}%** ({ss.get('mentions_4w')}/{ss.get('trials_4w')}, 4주) · 측정 주 {d.get('week_label')}")


def _ics_escape(s) -> str:
    return (str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n"))


def _ics_fold(line: str) -> str:
    """RFC 5545: 75 옥텟 초과 시 CRLF + 공백으로 접는다."""
    out = []
    cur = ""
    cur_bytes = 0
    limit = 75
    for ch in line:
        b = len(ch.encode("utf-8"))
        if cur_bytes + b > limit:
            out.append(cur)
            cur = " " + ch
            cur_bytes = 1 + b
            limit = 75
        else:
            cur += ch
            cur_bytes += b
    out.append(cur)
    return "\r\n".join(out)


def build_calendar_ics(d, lang="ko", alloc=None) -> str:
    """주간 실행 플랜(P1·P2·P3)을 이번 주 화~금 .ics 일정으로 내보낸다. 배분 예산·지역 타깃 포함."""
    plan = d.get("weekly_plan") or []
    bname = (d.get("brand") or {}).get("name") or "BrandLens"
    slug = (d.get("brand") or {}).get("slug") or "brand"
    brand_page = (d.get("brand") or {}).get("page_url") or SITE_BASE
    week_start = (d.get("week_start") or "")[:10]
    now_utc = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    budget_head = ""
    if alloc:
        if lang == "ko":
            budget_head = (f"이번 주 예산 {alloc.get('budget_label')} · 목표: {alloc.get('goal_label')} · "
                           + " / ".join(f"{b.get('label')} {_krw_label(b.get('amount_krw'), lang)}" for b in (alloc.get("buckets") or []))
                           + (" · 지역 타깃: " + ", ".join(f"{r.get('name')} {_krw_label(r.get('amount_krw'), lang)}" for r in (alloc.get("regions") or [])[:3]) if alloc.get("regions") else ""))
        else:
            budget_head = (f"Weekly budget {alloc.get('budget_label')} · goal: {alloc.get('goal_label')} · "
                           + " / ".join(f"{b.get('label')} {_krw_label(b.get('amount_krw'), lang)}" for b in (alloc.get("buckets") or [])))
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0",
        "PRODID:-//BrandLens//Monday Marketing Execution Calendar//KO",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        _ics_fold(f"X-WR-CALNAME:{(bname if lang=='ko' else bname)} — BrandLens 주간 실행 캘린더 ({week_start})" if lang == "ko" else f"X-WR-CALNAME:{bname} — BrandLens weekly execution calendar ({week_start})"),
        "X-WR-TIMEZONE:Asia/Seoul",
        "BEGIN:VTIMEZONE", "TZID:Asia/Seoul", "BEGIN:STANDARD", "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0900", "TZOFFSETTO:+0900", "TZNAME:KST", "END:STANDARD", "END:VTIMEZONE",
    ]
    for i, t in enumerate(plan):
        dstr = (t.get("date") or "").replace("-", "")
        if len(dstr) != 8:
            continue
        st = (t.get("start") or "09:00").replace(":", "")
        en = (t.get("end") or "09:30").replace(":", "")
        pri = t.get("priority") or 3
        blabel = t.get("budget_label") or (_krw_label(t.get("budget_krw"), lang) if t.get("budget_krw") else "")
        summary = f"[BrandLens P{pri}] {t.get('title')}" + (f" ({blabel})" if blabel and blabel not in (t.get('title') or '') else "")
        desc_parts = [t.get("action") or ""]
        if budget_head:
            desc_parts.append(budget_head)
        if t.get("budget_krw"):
            desc_parts.append(("이 항목 배정 예산: " if lang == "ko" else "Budget for this item: ") + (blabel or _krw_label(t.get("budget_krw"), lang)))
        if t.get("evidence"):
            desc_parts.append(("근거: " if lang == "ko" else "Evidence: ") + " / ".join(t.get("evidence") or []))
        if t.get("genrank_url"):
            desc_parts.append("GenRank.com: " + t["genrank_url"])
        desc_parts.append("BrandLens: " + brand_page)
        desc_parts.append(("출처: GenRank.com" if lang == "ko" else "Source: GenRank.com"))
        lines += [
            "BEGIN:VEVENT",
            _ics_fold(f"UID:brandlens-{_slugify(slug)}-{week_start}-{i + 1}@brandlens-jeongje0927.vercel.app"),
            f"DTSTAMP:{now_utc}",
            f"DTSTART;TZID=Asia/Seoul:{dstr}T{st}00",
            f"DTEND;TZID=Asia/Seoul:{dstr}T{en}00",
            _ics_fold(f"SUMMARY:{_ics_escape(summary)}"),
            _ics_fold(f"DESCRIPTION:{_ics_escape(chr(10).join(p for p in desc_parts if p))}"),
            _ics_fold(f"URL:{brand_page}"),
            "CATEGORIES:BrandLens,마케팅,Marketing",
            "TRANSP:OPAQUE",
            "BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", _ics_fold(f"DESCRIPTION:{_ics_escape(summary)}"), "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
