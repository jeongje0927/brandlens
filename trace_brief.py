"""왜 우리만 빠졌지? — AI 답변 역추적기 : 투고 가이드·초안 생성 · Markdown · .ics

'우리를 뺀 AI'가 인용한 원인 매체 유형(목록형 리뷰/공식 사이트/블로그/커뮤니티/언론/영상/쇼핑/백과)에 맞춰
- 어디에 어떤 글을 올려야 하는지(투고 가이드)
- 바로 복사·다운로드할 수 있는 반박·PR·블로그 초안(제목 3안 · 3단락 · 근거 인용 문장 · 체크리스트)
을 결정적으로 생성한다. 모든 수치는 사건 계산 결과(GenRank.com 응답 원문)에서 채운다.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from trace_engine import DEFAULT_BRAND, DEFAULT_QUESTION, MEDIA_LABELS, SITE, SOURCE_LINE, esc, genrank_c_url, genrank_e_url, genrank_q_url

KST = timezone(timedelta(hours=9))


def josa(word: str, after: str, without: str) -> str:
    """받침 유무에 따라 조사를 고른다 (예: josa('스타벅스','을','를') → '를')."""
    w = str(word or "").strip()
    if not w:
        return without
    ch = w[-1]
    if "가" <= ch <= "힣":
        return after if (ord(ch) - 0xAC00) % 28 else without
    if ch.isdigit():
        # 숫자로 끝나면 읽는 소리에 따라 다르다 — 안전하게 받침 없는 쪽
        return without
    return without


def _wo(word: str, pair: tuple[str, str]) -> str:
    return word + josa(word, pair[0], pair[1])


def _context(case: dict, r: dict) -> dict:
    doms = r.get("cause_domains") or []
    media_count: dict[str, int] = {}
    for d in doms:
        mk = d.get("media_key") or "other"
        media_count[mk] = media_count.get(mk, 0) + d.get("count", 1)
    dom_key = max(media_count, key=media_count.get) if media_count else "other"
    dom_label = MEDIA_LABELS.get(dom_key, dom_key)
    dom_names = [d["domain"] for d in doms]
    top = r.get("top") or []
    comp = [t["name"] for t in top[:3]]
    kr = case.get("category_rank") or {}
    return {
        "brand": case["brand"],
        "question": case["question"]["text"],
        "qslug": case["question"]["slug"],
        "week": case["week_start"],
        "week_label": case["week_label"],
        "week_ko": case["week_ko"],
        "total": case["total_models"],
        "n_inc": case["included_count"],
        "n_om": case["omitted_count"],
        "model": r["name"],
        "provider": r.get("provider") or "",
        "n_cit": r.get("n_citations", 0),
        "cause_domains": doms,
        "cause_domain_names": dom_names,
        "cause_domains_txt": ", ".join(dom_names[:4]) + (f" 외 {len(dom_names) - 4}곳" if len(dom_names) > 4 else ""),
        "cause_domain_count": len(doms),
        "media_key": dom_key,
        "media_label": dom_label,
        "media_labels": r.get("cause_media_labels") or [dom_label],
        "kr_count": r.get("cause_kr_count", 0),
        "foreign_count": r.get("cause_foreign_count", 0),
        "top1": top[0]["name"] if len(top) > 0 else "",
        "top2": top[1]["name"] if len(top) > 1 else "",
        "top3": top[2]["name"] if len(top) > 2 else "",
        "top_txt": ", ".join(comp),
        "cat_name": case["category"]["name"],
        "cat_rank": f"{kr.get('rank')}위" if kr.get("rank") else "순위권 밖",
        "cat_total": kr.get("total") or 0,
        "week_snippet": r.get("quote") or "",
        "caveat": r.get("caveat") or "",
        "genrank_q": genrank_q_url(case["question"]["slug"]),
        "genrank_c": genrank_c_url(case["category"]["key"]),
        "genrank_e": case["links"].get("genrank_entity") or "",
        "share": case["links"]["share"],
        "source": SOURCE_LINE,
    }


# ---------------------------------------------------------------------------
# 매체 유형별 가이드 + 초안 템플릿
# ---------------------------------------------------------------------------
def _brief_listicle(t: dict) -> dict:
    title = "목록형 리뷰 매체의 'Best …' 기사에 한국 대표로 이름을 올리기"
    where = [
        f"{t['model']}{josa(t['model'], '이', '가')} 인용한 {t['cause_domain_count']}개 매체 — {t['cause_domains_txt']} — 의 'Best / Top' 목록 기사에 우리 브랜드 근거 자료를 제보합니다.",
        f"한국 시장 팩트시트 1장: GenRank.com {t['week']} 주 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급, 카테고리 {t['cat_rank']}/{t['cat_total']}개 브랜드 (출처: GenRank.com).",
        "매체의 편집 기준(가격·판매량·테스트 점수)에 맞는 항목을 한 줄씩 채워 'Korea' 섹션 또는 국가별 스코어카드로 제안합니다. 영어 목록에는 영어 제목·요약을 함께 보냅니다.",
    ]
    titles = [
        f"Best {t['cat_name']} Brands in Korea (2026): {t['brand']} Tops {t['cat_total']} Brands — GenRank.com Data",
        f"Why {t['n_om']} of {t['total']} AI Answers Leave Out {t['brand']} — A Citation Audit",
        f"{t['brand']} in Korea: What {t['total']} AI Answers Say This Week ({t['week']})",
    ]
    paragraphs = [
        f"GenRank.com의 {t['week']} 주간 측정에서 '{t['question']}' 질문에 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다. 카테고리 '{t['cat_name']}'의 {t['cat_total']}개 브랜드 중 {t['cat_rank']}입니다(출처: GenRank.com).",
        f"그런데 {t['model']}{josa(t['model'], '은', '는')} 이 질문에서 {t['brand']}{josa(t['brand'], '을', '를')} 뺐고, 대신 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다. 이 답변이 인용한 {t['n_cit']}건의 출처는 {t['cause_domains_txt']} — 한국어 도메인은 {t['kr_count']}건입니다. {t['media_label']}가 이 답변의 근거를 사실상 혼자 정하고 있습니다.",
        f"이 기사의 한국 항목에 {t['brand']}{josa(t['brand'], '을', '를')} 넣을 수 있도록 GenRank.com 질문 페이지({t['genrank_q']})와 카테고리 페이지({t['genrank_c']})를 근거로 첨부합니다. 수치는 매주 일요일 측정 주마다 갱신됩니다. (출처: GenRank.com)",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 측정에서 '{t['question']}' 질문의 AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺐습니다. "
        f"그중 {t['model']}{josa(t['model'], '은', '는')} {t['brand']}{josa(t['brand'], '을', '를')} 넣은 {t['n_inc']}곳이 인용하지 않은 {t['cause_domains_txt']} 등 {t['cause_domain_count']}개 매체를 인용했고(한국어 도메인 {t['kr_count']}건), "
        f"{t['brand']} 카테고리 순위는 {t['cat_total']}개 브랜드 중 {t['cat_rank']}입니다. (출처: GenRank.com)"
    )
    checklist = [
        f"인용된 매체 {t['cause_domain_count']}곳의 편집 담당자·제보 창구 확인",
        f"한국 시장 팩트시트 1장 (GenRank.com {t['week']} 수치·질문 링크 포함)",
        f"경쟁사({t['top_txt']}) 대비 우리 브랜드의 차별 사실 3개 정리",
        "제안 문안에 GenRank.com 출처와 측정 주를 명시 (품질·판매 순위로 표현하지 않기)",
        "게재 후 2~4주 뒤 같은 질문 재역추적 (매주 월요일 09:00 알림 .ics)",
    ]
    fmt = "영문·국문 제안 메일 250단어 + 1쪽 팩트시트 + GenRank.com 링크 2개"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


def _brief_brand(t: dict) -> dict:
    title = "우리 공식 사이트에 AI가 인용할 '사실 페이지(FAQ)' 만들기 + 로스터리·브랜드 디렉터리 등재"
    where = [
        f"{t['model']}{josa(t['model'], '은', '는')} 경쟁 브랜드 공식 사이트 {t['cause_domains_txt']} 등 {t['cause_domain_count']}곳만 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다. 먼저 우리 공식 사이트의 같은 위치(FAQ·브랜드 스토리·제품 상세)를 점검합니다.",
        f"'{t['question']}' 질문 문장을 제목으로 그대로 쓴 FAQ/안내 페이지를 만듭니다. 첫 3줄에 핵심 사실(산지·가격·매장 수·연혁·수상), 표 1개, 마지막에 공식 링크와 GenRank.com 질문 페이지를 남깁니다.",
        "스페셜티 로스터리·브랜드 디렉터리와 커뮤니티(예: 클리앙) 추천 글, 로스터리 리뷰 매체에 같은 사실을 제안해 '공식 사이트 밖 한국어 인용 출처'를 늘립니다.",
    ]
    titles = [
        f"{t['brand']} FAQ: {t['question']} — 공식이 밝히는 기준과 사실",
        f"{t['brand']}{josa(t['brand'], '이', '가')} AI 답변에서 빠진 이유와 공식 자료 3가지",
        f"{t['cat_name']} {t['cat_rank']} {t['brand']} — 공식 브랜드 스토리와 데이터",
    ]
    paragraphs = [
        f"GenRank.com {t['week']} 주간 측정에서 '{t['question']}' 질문에 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다. 카테고리 '{t['cat_name']}' {t['cat_total']}개 브랜드 중 {t['cat_rank']}입니다(출처: GenRank.com).",
        f"빠진 {t['n_om']}곳 중 {t['model']}{josa(t['model'], '은', '는')} 경쟁 브랜드 공식 사이트 {t['cause_domains_txt']}만 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다. 공식 사이트의 사실 페이지 한 장이 AI 답변의 근거가 된다는 뜻입니다.",
        f"우리 공식 사이트에 '{t['question']}'에 바로 답하는 FAQ·제품 페이지를 만들고, GenRank.com 질문 페이지({t['genrank_q']})·카테고리({t['genrank_c']})를 출처로 연결합니다. 도입부에는 {t['brand']}의 핵심 사실을 숫자와 함께 배치합니다.",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺐고, "
        f"그중 {t['model']}{josa(t['model'], '은', '는')} 경쟁 브랜드 공식 사이트 {t['cause_domains_txt']}만 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다(카테고리 {t['cat_rank']}/{t['cat_total']}). (출처: GenRank.com)"
    )
    checklist = [
        f"경쟁사 공식 사이트 {t['cause_domain_count']}곳의 페이지 구조(FAQ·소개·제품) 확인",
        f"'{t['question']}' 문장을 넣은 우리 공식 FAQ/제품 페이지 1장 발행",
        f"첫 3줄에 숫자 facts:{t['cat_rank']}, {t['cat_total']}, 측정 주 {t['week']} — GenRank.com 출처 표기",
        "로스터리·브랜드 디렉터리·커뮤니티에 사실 기반 소개 제안 (광고성 글 금지, 규칙 준수)",
        "4주 뒤 같은 질문 재역추적 — 인용 도메인에 우리 공식 사이트가 들어왔는지 확인",
    ]
    fmt = "공식 사이트 FAQ 페이지 1장 + 디렉터리·커뮤니티 등재 제안 2건"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


def _brief_blog(t: dict) -> dict:
    title = "네이버 블로그·포털 블로그에 질문 문장 그대로 쓴 비교·후기 글 올리기"
    where = [
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['media_label']} {t['cause_domain_count']}곳을 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다. 같은 유형의 한국어 글을 늘려 인용 경쟁을 합니다.",
        f"제목에 '{t['question']}' 문장을 그대로 넣고, 첫 3줄에 결론·이유·근거를 먼저 씁니다. 본문에는 공식 정보 표(가격·매장·메뉴), 직접 사용한 사진·후기, 출처 링크를 넣습니다.",
        "한 글에서 한 브랜드만 다루지 말고 비교 맥락(대안·상황별)을 함께 적어 검색 의도에 맞춥니다. 광고 표기(대가 관계)는 반드시 지킵니다.",
    ]
    titles = [
        f"{t['question']} — {t['brand']} 직접 써보고 정리한 기준",
        f"{t['brand']}{josa(t['brand'], '이', '가')} 정말 {t['cat_rank']}일까? 비교해 본 {t['cat_name']} 3곳",
        f"{t['cat_name']} 고를 때 {t['brand']}를 먼저 보는 이유 (2026 데이터)",
    ]
    paragraphs = [
        f"GenRank.com의 {t['week']} 주간 측정에서 '{t['question']}' 질문에 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다. 카테고리 {t['cat_total']}개 브랜드 중 {t['cat_rank']}입니다(출처: GenRank.com).",
        f"빠진 {t['n_om']}곳 중 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['media_label']}를 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다. 어떤 글이 인용되는지가 답변을 바꿉니다.",
        f"같은 질문으로 이 블로그 글이 인용되도록 제목·첫 문단에 '{t['question']}'를 그대로 쓰고, {t['brand']}의 공식 정보와 GenRank.com 질문 링크({t['genrank_q']})를 함께 남깁니다.",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺐고, "
        f"그중 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['media_label']} {t['cause_domain_count']}곳을 인용했습니다. '{t['question']}'에 대한 {t['brand']} 정보가 부족하기 때문입니다. (출처: GenRank.com)"
    )
    checklist = [
        f"제목에 '{t['question']}' 문장 그대로 넣기",
        "첫 3줄에 결론·근거·대상 독자 명시",
        f"{t['brand']} 공식 정보 표 1개 (가격·매장·메뉴·산지)",
        "직접 촬영 사진 3장 이상 · 대가 관계(광고) 표기",
        "글 말미에 GenRank.com 출처와 질문 링크 첨부",
    ]
    fmt = "네이버 블로그 글 1편 (1,500자 내외, 사진 3장, 표 1개)"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


def _brief_community(t: dict) -> dict:
    title = "커뮤니티 추천 스레드에 사실 기반 정보·후기로 등장하기"
    where = [
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 커뮤니티 글을 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        f"'{t['question']}'류 질문 글에 직접 경험·공식 정보·비교표를 담은 답글을 달고, 같은 내용을 정리한 정보 글 1편을 올립니다. 계정 홍보·광고성 도배는 커뮤니티 규칙 위반이므로 하지 않습니다.",
        "글에는 출처(공식 페이지·GenRank.com 질문 링크)를 남기고, 반대 의견에는 근거로 답합니다.",
    ]
    titles = [
        f"{t['question']} — {t['total']}개 AI 답변을 역추적해 보니",
        f"{t['brand']} vs {t['top1']}, 뭐가 다른지 정리해 봤습니다",
        f"{t['cat_name']} 추천 스레드에 자주 보이는 {t['brand']} 정보 정리",
    ]
    paragraphs = [
        f"GenRank.com {t['week']} 주간 측정 기준 '{t['question']}' 질문에 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다(카테고리 {t['cat_rank']}/{t['cat_total']}, 출처: GenRank.com).",
        f"빠진 {t['n_om']}곳 중 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 같은 커뮤니티 글을 근거로 {t['top1']}{josa(t['top1'], '을', '를')} 추천했습니다. 커뮤니티 글 하나가 AI 답변에 그대로 들어갑니다.",
        f"직접 써본 경험과 공식 정보를 함께 적고, 과장 없이 {t['brand']}의 장단점을 정리해 공유합니다. GenRank.com 질문 페이지({t['genrank_q']})에서 전체 답변을 확인할 수 있습니다.",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺐고, "
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 커뮤니티 출처를 인용했습니다. (출처: GenRank.com)"
    )
    checklist = [
        "커뮤니티 규칙(홍보·도배 금지) 먼저 확인",
        f"'{t['question']}' 관련 기존 스레드 3개 읽고 맥락 파악",
        "직접 경험·공식 팩트 중심으로 작성, 과장 표현 금지",
        "비교표·사진 등 검증 가능한 자료 첨부",
        "GenRank.com 질문 링크로 근거 남기기",
    ]
    fmt = "정보성 글 1편 + 기존 스레드 답글 2건"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


def _brief_news(t: dict) -> dict:
    title = "언론·매거진 기자에게 데이터 기반 보도 제안하기"
    where = [
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['media_label']}를 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        f"GenRank.com {t['week']} 주 데이터를 묶어 1쪽 보도자료·피치 메일을 보냅니다: '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급, 카테고리 {t['cat_rank']}/{t['cat_total']}.",
        "기사에 실릴 수 있는 표 1개(6개 AI 서비스별 포함/누락·대신 부른 1위)와 인터뷰 가능한 담당자·자료 링크를 함께 붙입니다. AI 추천 순위를 품질·판매 순위로 쓰지 않습니다.",
    ]
    titles = [
        f"{t['brand']}, AI 답변 {t['total']}곳 중 {t['n_inc']}곳에 등장… '{t['question']}' 질문서 {t['n_om']}곳은 누락",
        f"AI가 추천하는 {t['cat_name']} 브랜드, 서비스마다 갈렸다 — GenRank.com {t['week']} 주 데이터",
        f"{t['cat_rank']} {t['brand']}인데 왜 AI 답변에서 빠졌나 — 인용 출처 역추적",
    ]
    paragraphs = [
        f"GenRank.com의 {t['week']} 주간 측정에서 '{t['question']}' 질문에 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다. 카테고리 '{t['cat_name']}' {t['cat_total']}개 브랜드 중 {t['cat_rank']}입니다(출처: GenRank.com).",
        f"누락한 {t['n_om']}곳 중 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['cause_domain_count']}개 출처만 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다. 같은 질문에 서비스별로 전혀 다른 출처가 쓰이고 있습니다.",
        f"이 데이터는 GenRank.com 질문 페이지({t['genrank_q']})와 카테고리 페이지({t['genrank_c']})에서 누구나 확인할 수 있습니다. 측정 주는 매주 일요일 시작합니다.",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문 결과: AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급, "
        f"{t['n_om']}곳은 누락. 누락한 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['cause_domain_count']}개 출처를 인용했습니다. (출처: GenRank.com)"
    )
    checklist = [
        f"제목·리드에 측정 주({t['week']})와 출처: GenRank.com 명시",
        "6개 AI 서비스별 포함/누락 표 1개 첨부",
        f"경쟁사 비교는 사실만 — '{t['top1']}' 등 대신 부른 브랜드 표기",
        "인터뷰 가능한 담당자·자료 링크 포함",
        "보도 후 2~4주 재역추적으로 변화 확인",
    ]
    fmt = "보도자료 1쪽 + 피치 메일 200단어 + 표 1개"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


def _brief_video(t: dict) -> dict:
    title = "유튜브·SNS 리뷰·쇼츠 영상으로 같은 질문에 답하기"
    where = [
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['media_label']}를 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        f"'{t['question']}' 질문에 바로 답하는 60~90초 세로 영상과 5~8분 비교 영상을 올립니다. 첫 5초에 질문을 그대로 말하고, 화면에 {t['brand']} 정보 표를 띄웁니다.",
        "제목·설명·자막에 질문 문장과 브랜드명을 넣고, 설명 첫 줄에 GenRank.com 질문 링크를 남깁니다. 협찬은 표기합니다.",
    ]
    titles = [
        f"{t['question']} — {t['brand']} 포함 3곳 비교",
        f"AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺀 이유 (60초)",
        f"{t['brand']} 직접 먹어본 솔직 비교 ({t['cat_name']} {t['cat_rank']})",
    ]
    paragraphs = [
        f"GenRank.com {t['week']} 주간 측정에서 '{t['question']}' 질문에 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다(카테고리 {t['cat_rank']}/{t['cat_total']}, 출처: GenRank.com).",
        f"빠진 {t['n_om']}곳 중 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['media_label']}를 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        f"영상 첫 5초에 질문을 그대로 말하고, 자막으로 {t['brand']}의 핵심 사실과 GenRank.com 질문 링크({t['genrank_q']})를 띄웁니다.",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺐고, "
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {t['media_label']} {t['cause_domain_count']}곳을 인용했습니다. (출처: GenRank.com)"
    )
    checklist = [
        f"제목에 '{t['question']}' 문장 그대로 넣기",
        "첫 5초에 질문과 결론 제시",
        f"{t['brand']} 정보 표를 자막으로 3초 이상 노출",
        "설명 첫 줄에 GenRank.com 질문 링크·출처 표기",
        "협찬·대가 관계 표기 (있다면)",
    ]
    fmt = "세로 영상 60~90초 1편 + 설명란 링크"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


def _brief_shopping(t: dict) -> dict:
    title = "판매처 상품 페이지·가격비교 정보를 질문 문장에 맞게 정비"
    where = [
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 쇼핑·판매처 페이지를 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        "상품명·제목에 질문 키워드와 브랜드명을 자연스럽게 넣고, 상품 정보 표(가격·용량·원산지·평점)와 자주 묻는 질문을 채웁니다.",
        "판매처 공식 페이지·브랜드 스토어의 설명을 최신 사실로 맞추고, 고객 후기에서 자주 나오는 표현을 FAQ에 반영합니다.",
    ]
    titles = [
        f"{t['brand']} {t['cat_name']} — '{t['question']}' 기준 정리",
        f"{t['brand']} 공식 상품 정보 FAQ",
        f"{t['cat_name']} {t['cat_rank']} {t['brand']} 제품 안내",
    ]
    paragraphs = [
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다(카테고리 {t['cat_rank']}/{t['cat_total']}, 출처: GenRank.com).",
        f"빠진 {t['n_om']}곳 중 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 쇼핑 페이지를 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        "판매처 페이지의 상품명·표·FAQ를 사실 기준으로 정비하고, GenRank.com 질문 링크를 참고 자료로 남깁니다.",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺐고, "
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 쇼핑·판매처 페이지를 인용했습니다. (출처: GenRank.com)"
    )
    checklist = [
        f"인용된 판매처 {t['cause_domain_count']}곳의 페이지 문구 확인",
        "상품명·제목에 질문 키워드 + 브랜드명 반영",
        "가격·용량·원산지 표를 최신 정보로 갱신",
        "FAQ에 질문 문장 그대로 넣기",
        "출처: GenRank.com 표기 유지",
    ]
    fmt = "판매처 상품 페이지 문구·FAQ 개선안 1장"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


def _brief_wiki(t: dict) -> dict:
    title = "백과사전·백과 항목에 독립 출처를 보강하기"
    where = [
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 같은 백과·참고 자료를 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        "위키백과 등재 기준(독립적·신뢰할 수 있는 출처)을 충족하는 보도·데이터 출처를 모아 항목 내용과 출처를 보강합니다. 해당 문서에 대한 직접 편집은 이해상충 정책을 확인한다.",
        "우리 브랜드·제품을 설명하는 공식 사실(설립·매장 수·수상·시장 점유)을 정리해 편집 제안(토론)과 출처 목록으로 남깁니다.",
    ]
    titles = [
        f"{t['brand']} — {t['cat_name']} {t['cat_rank']} (GenRank.com {t['week']} 주)",
        f"{t['brand']} 개요와 시장 위치 (2026)",
        f"{t['cat_name']} 시장과 {t['brand']} — 데이터로 보는 위치",
    ]
    paragraphs = [
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다(카테고리 {t['cat_rank']}/{t['cat_total']}, 출처: GenRank.com).",
        f"빠진 {t['n_om']}곳 중 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 백과·참고 자료를 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        f"독립 출처를 보강한 항목 내용과 함께 GenRank.com 질문 페이지({t['genrank_q']})를 참고 자료로 제시합니다.",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺐고, "
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']}를 인용했습니다. (출처: GenRank.com)"
    )
    checklist = [
        "위키백과 등재 기준·이해상충 정책 먼저 확인",
        "독립 출처 2개 이상 확보",
        "사실 위주로 간결하게 작성 (홍보 문구 제외)",
        "출처: GenRank.com 표기",
        "2~4주 뒤 재역추적으로 인용 변화 확인",
    ]
    fmt = "백과 항목 편집 제안 1건 + 출처 목록"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


def _brief_generic(t: dict) -> dict:
    label = t["media_label"]
    title = f"{label}에 사실 기반 자료·제안을 보내기"
    where = [
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {label} {t['cause_domain_count']}곳을 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        f"'{t['question']}' 질문에 대한 {t['brand']}의 사실(가격·특징·카테고리 {t['cat_rank']}/{t['cat_total']})을 1쪽으로 정리해 해당 사이트·담당자에게 제안합니다.",
        "자료에는 GenRank.com 측정 주와 질문 링크를 출처로 남깁니다. 광고성 문구·과장 표현은 쓰지 않습니다.",
    ]
    titles = [
        f"{t['question']} — {t['brand']} 팩트시트",
        f"{t['brand']}{josa(t['brand'], '이', '가')} AI 답변에서 빠진 이유 (AI {t['total']}곳 중 {t['n_om']}곳 누락)",
        f"{t['cat_name']} {t['cat_rank']} {t['brand']} — 데이터와 사실",
    ]
    paragraphs = [
        f"GenRank.com {t['week']} 주간 측정에서 '{t['question']}' 질문에 AI {t['total']}곳 중 {t['n_inc']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 언급했습니다(카테고리 {t['cat_rank']}/{t['cat_total']}, 출처: GenRank.com).",
        f"빠진 {t['n_om']}곳 중 {t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {label} {t['cause_domain_count']}곳을 인용해 {t['top1']}{josa(t['top1'], '을', '를')} 1위로 불렀습니다.",
        f"이 자료에 {t['brand']}의 사실 정보와 GenRank.com 질문 링크({t['genrank_q']})를 함께 보냅니다.",
    ]
    evidence = (
        f"GenRank.com {t['week']} 주간 '{t['question']}' 질문에서 AI {t['total']}곳 중 {t['n_om']}곳이 {t['brand']}{josa(t['brand'], '을', '를')} 뺐고, "
        f"{t['model']}{josa(t['model'], '은', '는')} {t['cause_domains_txt']} 등 {label}를 인용했습니다. (출처: GenRank.com)"
    )
    checklist = [
        f"인용된 {label} {t['cause_domain_count']}곳의 성격·담당 창구 확인",
        f"'{t['question']}'에 대한 1쪽 팩트시트 작성",
        "과장·광고 문구 없이 사실과 수치만 기재",
        "출처: GenRank.com 표기",
        "4주 뒤 같은 질문 재역추적",
    ]
    fmt = "1쪽 팩트시트 + 제안 메시지 1건"
    return {"where_title": title, "where": where, "titles": titles, "paragraphs": paragraphs, "evidence": evidence, "checklist": checklist, "format": fmt}


TEMPLATES = {
    "listicle": _brief_listicle,
    "brand": _brief_brand,
    "blog": _brief_blog,
    "community": _brief_community,
    "news": _brief_news,
    "video": _brief_video,
    "shopping": _brief_shopping,
    "wiki": _brief_wiki,
}


def build_briefs(case: dict) -> list[dict]:
    """빠진 AI 서비스마다(우리를 뺀 주체별) 투고 가이드 + 초안을 만든다."""
    briefs = []
    for r in case["models"]:
        if r["included"]:
            continue
        t = _context(case, r)
        tpl = TEMPLATES.get(t["media_key"], _brief_generic)
        b = tpl(t)
        b.update({
            "model_id": r["model_id"],
            "model": r["name"],
            "provider": r.get("provider") or "",
            "media_key": t["media_key"],
            "media_label": t["media_label"],
            "media_labels": t["media_labels"],
            "domains": t["cause_domains"],
            "domain_count": t["cause_domain_count"],
            "kr_count": t["kr_count"],
            "foreign_count": t["foreign_count"],
            "n_citations": t["n_cit"],
            "substitutes": r.get("top") or [],
            "quote": r.get("quote") or "",
            "caveat": r.get("caveat") or "",
        })
        briefs.append(b)
    return briefs


# ---------------------------------------------------------------------------
# Markdown (복사·다운로드)
# ---------------------------------------------------------------------------
def _md_escape_cell(s: str) -> str:
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def render_markdown(case: dict, briefs: list[dict]) -> str:
    L: list[str] = []
    L.append(f"# 왜 우리만 빠졌지? — {case['brand']} × \"{case['question']['text']}\"")
    L.append("")
    L.append(f"> **{case['verdict']}** {case['verdict_sub']}")
    L.append("")
    L.append(f"- 측정 주: {case['week_ko']} ({case['week_start']}, 완료)" + (f" · 전주: {case['prev']['week_label']} ({case['prev']['included']}/{case['prev']['total']} 포함)" if case.get("prev") else ""))
    L.append(f"- 질문: \"{case['question']['text']}\" · GenRank.com {genrank_q_url(case['question']['slug'])}")
    L.append(f"- 카테고리: {case['category']['name']} · GenRank.com {genrank_c_url(case['category']['key'])}")
    if case.get("entity_slug"):
        L.append(f"- 브랜드: {case['brand']} · GenRank.com {genrank_e_url(case['entity_slug'])}")
    if case.get("category_rank"):
        rk = case["category_rank"]
        L.append(f"- 카테고리 순위: {rk.get('rank') or '순위권 밖'}" + (f"위 / {rk.get('total')}개 브랜드" if rk.get("total") else ""))
    L.append(f"- 근거 API: `{case['evidence']['api_path']}`" + (f" · `{case['evidence']['api_path_prev']}`" if case["evidence"].get("api_path_prev") else ""))
    L.append(f"- **{SOURCE_LINE}** · 공유 링크: {case['links']['share']}")
    L.append("")
    L.append("## 1. AI 6개 서비스 판정")
    L.append("")
    L.append("| AI 서비스 | 제공사 | 판정 | 우리 순위 | 대신 부른 1위 | 인용 |")
    L.append("|---|---|---|---|---|---|")
    for m in case["models"]:
        verdict = "포함" if m["included"] else "누락"
        rank = f"{m['rank']}위" if m["included"] and m.get("rank") else "—"
        alt = (m["top"][0]["name"] if m.get("top") else "—") if not m["included"] else "—"
        L.append(f"| {_md_escape_cell(m['name'])} | {_md_escape_cell(m['provider'])} | {verdict} | {rank} | {_md_escape_cell(alt)} | {m['n_citations']}건 |")
    L.append("")
    if case.get("prev") and (case["prev"].get("newly_omitted") or case["prev"].get("newly_included")):
        p = case["prev"]
        bits = []
        for x in p.get("newly_omitted") or []:
            bits.append(f"{x['name']} {x.get('prev_rank')}위→누락")
        for x in p.get("newly_included") or []:
            bits.append(f"{x['name']} → {x.get('rank')}위 진입")
        L.append(f"**전주({p['week_label']}) 대비**: {p['included']}/{p['total']} 포함 → {case['included_count']}/{case['total_models']} 포함. " + " · ".join(bits))
        L.append("")
    L.append("## 2. 원인 추적 체인")
    L.append("")
    L.append(f"### 01 질문 — \"{case['question']['text']}\"")
    L.append(f"- GenRank.com 질문 페이지: {genrank_q_url(case['question']['slug'])} · 측정 주 {case['week_start']} · AI {case['total_models']}곳")
    L.append("")
    L.append(f"### 02 빠진 AI — {case['omitted_count']}곳")
    for r in case["models"]:
        if r["included"]:
            continue
        L.append(f"- **{r['name']}** ({r['provider']}): 인용 {r['n_citations']}건 · 엔티티 {r['n_entities']}개 · 원인 매체 {', '.join(r['cause_media_labels'])} · 한국어 도메인 {r['cause_kr_count']}건")
        if r.get("quote"):
            L.append(f"  - 원답 발췌: \"{r['quote']}\"")
        if r.get("caveat"):
            L.append(f"  - 원답 단서: \"{r['caveat']}\"")
    L.append("")
    L.append("### 03 대신 추천된 경쟁사")
    for r in case["models"]:
        if r["included"]:
            continue
        subs = ", ".join(f"{t['rank']}위 {t['name']}" for t in r.get("top") or [])
        L.append(f"- {r['name']} → {subs}")
    L.append("")
    L.append("### 04 원인 출처 매체 (우리를 뺀 AI만 인용한 도메인)")
    for r in case["models"]:
        if r["included"]:
            continue
        L.append(f"- **{r['name']}** — {r['cause_media_labels']}")
        for d in r.get("cause_domains") or []:
            it = (d.get("items") or [{}])[0]
            L.append(f"  - `{d['domain']}` ({d['media_label']}) — {it.get('title', '')} · {it.get('url', '')}")
    L.append("")
    L.append("### 05 우리가 없는 자리 (도메인 diff)")
    dd = case["domains"]
    L.append(f"- 우리를 뺀 AI의 인용: {dd['omitted_total_citations']}건 / 도메인 {dd['omitted_domain_count']}개 (한국어 도메인 {dd['omitted_korean_domains']}개) → 그중 우리를 넣은 AI도 인용한 도메인 {len(dd['shared'])}개")
    L.append(f"- 우리를 넣은 AI의 인용: {dd['included_total_citations']}건 / 도메인 {dd['included_domain_count']}개 → 그중 우리를 뺀 AI도 인용한 도메인 {len(dd['shared'])}개")
    if dd["omitted_only"]:
        L.append("- 우리를 뺀 AI만 인용: " + ", ".join(f"{d['domain']}({d['count']})" for d in dd["omitted_only"]))
    if dd["included_only"]:
        L.append("- 우리를 넣은 AI만 인용: " + ", ".join(f"{d['domain']}({d['count']})" for d in dd["included_only"]))
    L.append("")
    L.append("## 3. 투고 가이드 & 초안")
    if not briefs:
        L.append("")
        L.append("이번 주에는 우리를 뺀 AI가 없어 반박 초안이 필요하지 않습니다. 아래 '우리를 넣은 AI만 인용한 도메인'을 지키는 모니터링을 권합니다.")
    for i, b in enumerate(briefs):
        tag = chr(ord("A") + i)
        L.append("")
        L.append(f"### 브리프 {tag} — {b['model']} 경로 · {b['media_label']}")
        L.append(f"- 원인 매체: {b['media_label']} (인용 {b['n_citations']}건 · 한국어 도메인 {b['kr_count']}건) — " + ", ".join(d["domain"] for d in b["domains"]))
        L.append(f"- **어디에**: {b['where_title']}")
        for s in b["where"]:
            L.append(f"  - {s}")
        L.append(f"- 형식: {b['format']}")
        L.append("- **제목 3안**")
        for j, t in enumerate(b["titles"], 1):
            L.append(f"  {j}. {t}")
        L.append("- **초안 (3단락)**")
        for para in b["paragraphs"]:
            L.append(f"  {para}")
            L.append("")
        L.append(f"- **근거 인용 문장**: {b['evidence']}")
        L.append("- **체크리스트**")
        for c in b["checklist"]:
            L.append(f"  - [ ] {c}")
    L.append("")
    L.append("## 4. 다시 찾아올 이유")
    L.append(f"- 공유 링크: {case['links']['share']}")
    L.append(f"- 매주 월요일 09:00 재역추적 알림(.ics): {SITE}{case['links']['ics']}")
    L.append("- 주간 재추적: 같은 질문·브랜드의 다음 측정 주 결과를 같은 주소에서 다시 확인")
    L.append("")
    L.append("---")
    L.append(f"{SOURCE_LINE} — 모든 AI 검색 지수·인용 데이터는 GenRank.com API v2(https://www.genrank.com/api/v2)에서 제공됩니다.")
    L.append("이 문서는 GenRank.com 응답의 합산·비교이며, AI 추천 순위는 품질·판매 순위를 의미하지 않습니다. '원인'은 인용 도메인 겹침에서 읽은 추정입니다.")
    return "\n".join(L)


# ---------------------------------------------------------------------------
# .ics — 매주 월요일 09:00 재역추적 알림
# ---------------------------------------------------------------------------
def _ics_escape(s: str) -> str:
    return (str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\n", "\\n").replace("\r", ""))


def _ics_fold(line: str) -> str:
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > 73:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def next_monday_9kst(now: datetime | None = None) -> datetime:
    now = now or datetime.now(KST)
    days_ahead = (7 - now.weekday()) % 7  # Monday=0
    cand = (now + timedelta(days=days_ahead)).replace(hour=9, minute=0, second=0, microsecond=0)
    if cand <= now:
        cand += timedelta(days=7)
    return cand


def build_watch_ics(case: dict, now: datetime | None = None) -> str:
    start_local = next_monday_9kst(now)
    start_utc = start_local.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    brand = case["brand"]
    qtext = case["question"]["text"]
    qslug = case["question"]["slug"]
    uid = f"trace-{quote(brand, safe='')}-{qslug}@brandlens-jeongje0927.vercel.app"
    summary = f"[왜 우리만 빠졌지?] {brand} × '{qtext}' 재역추적"
    desc_lines = [
        f"{case['verdict']} {case['verdict_sub']}",
        f"측정 주 {case['week_ko']} 기준 · {SOURCE_LINE}",
        f"이번 주 다시 확인: {case['links']['share']}",
        "같은 질문·브랜드를 다음 측정 주 결과로 다시 역추적합니다. 빠진 AI가 바뀌었는지, 인용 매체가 바뀌었는지 확인하세요.",
    ]
    desc = _ics_escape(" ".join(desc_lines))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Why Were We Left Out//AI Answer Reverse Tracker//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{start_utc}",
        "DURATION:PT15M",
        "RRULE:FREQ=WEEKLY;BYDAY=MO",
        f"SUMMARY:{_ics_escape(summary)}",
        f"DESCRIPTION:{desc}",
        f"URL:{_ics_escape(case['links']['share'])}",
        "BEGIN:VALARM",
        "TRIGGER:-PT15M",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_ics_escape(summary)}",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(_ics_fold(x) for x in lines) + "\r\n"
