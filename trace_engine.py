"""왜 우리만 빠졌지? — AI 답변 역추적기 : 데이터 로딩 · 사건 계산 엔진

GenRank.com API v2 의 '질문 하나의 AI별 원답' 엔드포인트를 역추적합니다.
- GET /categories/{key}/questions      질문 목록(활성 질문)
- GET /questions/results?slugs=…       질문별 6개 AI 서비스 원답(entities·citations·response_text) 일괄
- GET /questions/results?…&week=W0     전주 원답(주간 변화 비교)
- GET /categories/{key}/rankings       카테고리 순위(우리 브랜드 카테고리 순위 수)
- GET /categories/{key}                카테고리 이름
- GET /runs · /categories/…/questions  최신 완료 주간 측정 주

모든 호출은 genrank_api.genrank_get() 하나를 지나며, API 키는 서버 환경변수
GENRANK_API_KEY 에서만 읽습니다. 계산 결과의 모든 수치는 응답 원문의 합산·비교입니다.
"""
from __future__ import annotations

import re
from collections import OrderedDict
from urllib.parse import quote

from genrank_api import ApiError, completed_weeks, genrank_get, latest_week

DEFAULT_CATEGORY = "products-food-coffee"
DEFAULT_QUESTION = "coffee-brands-ko"
DEFAULT_BRAND = "스타벅스"
SITE = "https://brandlens-jeongje0927.vercel.app"
SOURCE_LINE = "출처: GenRank.com"

# 한국어권으로 판단하는 도메인(문서화된 추정 규칙 — 화면에는 '한국 도메인 N건'으로만 표기)
KR_DOMAIN_SUFFIXES = (".kr", ".co.kr", ".or.kr", ".go.kr", ".ac.kr", ".ne.kr", ".re.kr")
KR_KNOWN = {"blog.naver.com", "naver.com", "daum.net", "tistory.com", "clien.net", "fchamall.com", "rankmoa.com", "thinkfood.co.kr", "pickply.com"}

BLOG_DOMAINS = {"blog.naver.com", "m.blog.naver.com", "blog.daum.net", "tistory.com", "brunch.co.kr", "note.com", "blog.alacartemall.com", "pluslife100.blogspot.com", "velog.io", "medium.com"}
COMMUNITY_DOMAINS = {"clien.net", "dcinside.com", "instiz.net", "ppomppu.co.kr", "ruliweb.com", "theqoo.net", "bobaedream.co.kr", "fmkorea.com", "82cook.com", "todayhumor.co.kr", "quora.com", "reddit.com"}
VIDEO_DOMAINS = {"youtube.com", "youtu.be", "instagram.com", "tiktok.com", "facebook.com", "x.com", "twitter.com"}
SHOP_DOMAINS = {"product.shopping.naver.com", "shopping.naver.com", "prod.danawa.com", "danawa.com", "costco.co.kr", "gmarket.co.kr", "coupang.com", "kurly.com", "kurlyglobal.com", "oliveyoung.co.kr", "11st.co.kr", "auction.co.kr", "ssg.com", "emart.com", "fchamall.com", "pickply.com"}
NEWS_HINTS = ("news", "daily", "times", "post", "ilbo", "the-edit", "magazine", "thinkfood", "monthly", "weekly", "report", "journal")


def esc(value) -> str:
    return (str(value if value is not None else "")
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def norm(value) -> str:
    s = str(value or "").strip().lower()
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[\(\)\[\]\{\}\s\-_/·.,'\"&]+", "", s)
    return s


def genrank_q_url(slug: str) -> str:
    return f"https://www.genrank.com/ko-kr/q/{quote(str(slug), safe='')}"


def genrank_e_url(slug: str) -> str:
    return f"https://www.genrank.com/ko-kr/e/{quote(str(slug), safe='')}"


def genrank_c_url(key: str) -> str:
    return f"https://www.genrank.com/ko-kr/c/{quote(str(key), safe='')}"


def share_url(brand: str, q: str) -> str:
    return f"{SITE}/?brand={quote(brand, safe='')}&q={quote(q, safe='')}"


def _week_label(week_start: str) -> str:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(week_start or ""))
    if not m:
        return str(week_start or "")
    y, mo, d = m.groups()
    return f"{int(y)}.{int(mo)}.{int(d)}"


def _week_ko(week_start: str) -> str:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(week_start or ""))
    if not m:
        return str(week_start or "")
    y, mo, d = m.groups()
    return f"{int(y)}년 {int(mo)}월 {int(d)}일 주"


# ---------------------------------------------------------------------------
# 원인 매체 분류 (citations[].type + 도메인/제목 휴리스틱)
# ---------------------------------------------------------------------------
MEDIA_LABELS = OrderedDict([
    ("brand", "경쟁 브랜드 공식 사이트"),
    ("listicle", "목록·랭킹 리뷰 매체"),
    ("wiki", "백과사전"),
    ("blog", "블로그·포털 블로그"),
    ("community", "커뮤니티"),
    ("news", "언론·매거진"),
    ("video", "영상·SNS"),
    ("shopping", "쇼핑·판매처"),
    ("portal", "포털"),
    ("reference", "참고 자료"),
    ("other", "기타 웹사이트"),
])

LISTICLE_HINTS = ("best ", "top ", "ranking", "ranked", "순위", "추천", "비교", "계급도", "리스트", "선정")


def classify_media(domain: str, ctype: str, title: str, competitor_names=()) -> tuple[str, str]:
    """인용 1건의 매체 유형(media key, 한국어 라벨)을 정한다."""
    domain = (domain or "").lower()
    title_l = (title or "").lower()
    for cn in competitor_names or ():
        if cn and (cn.lower() in title_l or norm(cn) in norm(domain) or norm(cn).replace(" ", "") in norm(title)):
            return "brand", MEDIA_LABELS["brand"]
    if "wikipedia" in domain:
        return "wiki", MEDIA_LABELS["wiki"]
    if domain in BLOG_DOMAINS or "blog" in domain or domain.endswith("blogspot.com"):
        return "blog", MEDIA_LABELS["blog"]
    if domain in COMMUNITY_DOMAINS:
        return "community", MEDIA_LABELS["community"]
    if domain in VIDEO_DOMAINS:
        return "video", MEDIA_LABELS["video"]
    if domain in SHOP_DOMAINS:
        return "shopping", MEDIA_LABELS["shopping"]
    if any(h in title_l for h in LISTICLE_HINTS):
        return "listicle", MEDIA_LABELS["listicle"]
    if any(h in domain for h in NEWS_HINTS) or domain.endswith(".news"):
        return "news", MEDIA_LABELS["news"]
    ctype = (ctype or "other").lower()
    if ctype in ("portal", "community", "social", "shopping", "reference"):
        key = {"social": "video"}.get(ctype, ctype)
        return key, MEDIA_LABELS[key]
    return "other", MEDIA_LABELS["other"]


def is_korean_domain(domain: str) -> bool:
    d = (domain or "").lower()
    return d.endswith(KR_DOMAIN_SUFFIXES) or d in KR_KNOWN


def plain_md(text: str) -> str:
    """원답 마크다운을 화면 발췌용 평문으로 정리."""
    s = str(text or "")
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"^\s{0,3}#{1,6}\s*", "", s, flags=re.M)
    s = s.replace("**", "").replace("__", "").replace("`", "")
    s = re.sub(r"^\s{0,3}[-\*\+]\s+", "· ", s, flags=re.M)
    s = re.sub(r"^\s{0,3}\d+\.\s+", "", s, flags=re.M)
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def _clip(s: str, n: int = 150) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    if len(s) <= n:
        return s
    cut = s[: n - 1]
    if " " in cut[cut.rfind(" ", max(0, n - 30)):]:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,;:·-") + "…"


def pick_snippet(text: str, brand: str, included: bool, substitutes) -> dict:
    """빠진 AI의 답변에서 '대신 추천한 경쟁사' 문장, 넣은 AI의 답변에서 '우리를 부른' 문장을 발췌."""
    plain = plain_md(text)
    lines = [ln.strip() for ln in plain.split("\n") if ln.strip()]
    out = {"quote": "", "caveat": ""}
    if not lines:
        return out
    terms = [brand] if included else [s.get("name", "") for s in (substitutes or [])[:2]]
    for ln in lines:
        low = ln.lower()
        if any(t and t.lower() in low for t in terms if t):
            out["quote"] = _clip(ln, 150)
            break
    if not out["quote"]:
        out["quote"] = _clip(lines[0], 150)
    for ln in lines:
        if ln == out["quote"]:
            continue
        if any(k in ln for k in ("미국 시장", "한국에서", "한국 기준", "국내 기준", "한국 시장", "주로 미국")):
            out["caveat"] = _clip(ln, 150)
            break
    return out


# ---------------------------------------------------------------------------
# 데이터 로딩
# ---------------------------------------------------------------------------
def list_questions(category: str = DEFAULT_CATEGORY, lang: str = "ko") -> list[dict]:
    data = genrank_get(f"categories/{category}/questions", {"language": lang, "limit": 100}, ttl=1800)
    out = []
    for q in data.get("questions") or []:
        if q.get("status") != "active":
            continue
        out.append({"slug": q.get("slug"), "text": q.get("text") or q.get("slug"), "intent": q.get("intent"), "topic": q.get("topic")})
    return out


def _pick_result(bulk: dict, slug: str):
    for r in bulk.get("results") or []:
        if (r.get("question") or {}).get("slug") == slug:
            return r
    return None


def get_question_bundle(q: str, lang: str = "ko") -> dict:
    """질문 하나의 이번 주·전주 원답 결과를 돌려준다. 활성 질문이면 일괄 엔드포인트(1회 호출)로 읽는다."""
    questions = list_questions(lang=lang)
    active = [x["slug"] for x in questions if x.get("slug")]
    weeks = completed_weeks(lang, 6)
    cur_week = latest_week(lang).get("week_start") or (weeks[0] if weeks else None)
    prev_week = weeks[1] if len(weeks) > 1 else None

    cur = prev = None
    if q in active:
        slugs = ",".join(active)
        bulk = genrank_get("questions/results", {"slugs": slugs, "language": lang})
        cur = _pick_result(bulk, q)
    else:
        cur = genrank_get(f"questions/{q}/results", {"language": lang})
    # 전주 원답은 주(week) 지정이 되는 단일 질문 엔드포인트로 읽는다(일괄 엔드포인트는 week 미지원)
    if prev_week:
        try:
            prev = genrank_get(f"questions/{q}/results", {"language": lang, "week": prev_week})
        except ApiError:
            prev = None
    if not cur:
        raise ApiError(404, "QUESTION_NOT_FOUND", "이 질문의 원답을 찾을 수 없습니다.")
    return {"current": cur, "previous": prev, "prev_week": prev_week, "cur_week": cur.get("week_start") or cur_week, "questions": questions}


def _category_name(cat_key: str, lang: str = "ko") -> str:
    try:
        data = genrank_get(f"categories/{cat_key}", {"language": lang}, ttl=21600)
        c = data.get("category") or {}
        return c.get("name_ko") or c.get("name_en") or cat_key
    except ApiError:
        return cat_key


def _category_ranking(cat_key: str, lang: str = "ko") -> dict:
    try:
        return genrank_get(f"categories/{cat_key}/rankings", {"language": lang, "limit": 100}, ttl=1800)
    except ApiError:
        return {}


# ---------------------------------------------------------------------------
# 사건 계산
# ---------------------------------------------------------------------------
def _response_rows(result: dict, brand: str, matched_id: str | None, matched_name: str | None) -> list[dict]:
    """한 주(week)의 응답을 모델별 행으로 정리. 브랜드 포함/누락·순위·인용·대체 브랜드를 계산."""
    models_by_id = {m.get("model_id"): m for m in result.get("models") or []}
    rows = []
    for resp in result.get("responses") or []:
        mm = models_by_id.get(resp.get("model_id")) or {}
        ents = sorted(resp.get("entities") or [], key=lambda e: (e.get("rank") if isinstance(e.get("rank"), int) else 999))
        hits = []
        for e in ents:
            if matched_id and e.get("id") == matched_id:
                hits.append(e)
            elif matched_name and (norm(e.get("name")) == norm(matched_name) or norm(e.get("slug")) == norm(matched_name)):
                hits.append(e)
        included = bool(hits)
        rank = hits[0].get("rank") if included else None
        top = [{"rank": e.get("rank"), "name": e.get("name"), "slug": e.get("slug"), "id": e.get("id")} for e in ents[:3]]
        competitor_names = [s["name"] for s in top if s.get("name")]
        citations = []
        for c in resp.get("citations") or []:
            domain = (c.get("domain") or "").lower()
            title = c.get("title") or domain
            mkey, mlabel = classify_media(domain, c.get("type") or "other", title, competitor_names)
            citations.append({
                "url": c.get("url") or "",
                "domain": domain,
                "title": title,
                "type": c.get("type") or "other",
                "media_key": mkey,
                "media_label": mlabel,
                "korean": is_korean_domain(domain),
            })
        text = resp.get("response_text") or ""
        snip = pick_snippet(text, matched_name or brand, included, top)
        rows.append({
            "model_id": resp.get("model_id"),
            "name": mm.get("name") or resp.get("model_id"),
            "provider": mm.get("provider") or "",
            "collection": mm.get("collection") or "",
            "weight": mm.get("weight"),
            "status": resp.get("status") or "ok",
            "included": included,
            "rank": rank,
            "text_mention": bool(matched_name and matched_name in text) if not included else True,
            "n_entities": len(ents),
            "n_citations": len(citations),
            "top": top,
            "citations": citations,
            "quote": snip["quote"],
            "caveat": snip["caveat"],
        })
    return rows


def _domains(rows: list[dict], want_included: bool) -> dict:
    """모델 행들에서 도메인별 인용 집계(도메인·횟수·모델·대표 페이지)."""
    agg: dict[str, dict] = {}
    for r in rows:
        if bool(r["included"]) != want_included:
            continue
        for c in r["citations"]:
            d = c["domain"] or "(unknown)"
            item = agg.setdefault(d, {
                "domain": d,
                "count": 0,
                "models": [],
                "media_key": c["media_key"],
                "media_label": c["media_label"],
                "korean": c["korean"],
                "items": [],
            })
            item["count"] += 1
            if r["name"] not in item["models"]:
                item["models"].append(r["name"])
            if len(item["items"]) < 3:
                item["items"].append({"url": c["url"], "title": c["title"], "type": c["type"], "model": r["name"], "media_label": c["media_label"]})
    return agg


def compute_case(brand: str = DEFAULT_BRAND, q: str = DEFAULT_QUESTION, lang: str = "ko") -> dict:
    """브랜드 × 질문 하나의 '왜 빠졌나' 사건을 계산해 반환한다.
    brand 가 비어 있으면 그 질문에서 가장 많이 언급된 브랜드를 자동으로 고른다."""
    brand = (brand or "").strip()[:60]
    q = (q or DEFAULT_QUESTION).strip()[:120] or DEFAULT_QUESTION
    bundle = get_question_bundle(q, lang)
    cur = bundle["current"]
    prev = bundle.get("previous")
    cur_week = cur.get("week_start") or bundle["cur_week"]
    prev_week = prev.get("week_start") if prev else bundle.get("prev_week")
    qmeta = cur.get("question") or {}
    qtext = qmeta.get("text") or q
    cat_key = (qmeta.get("categories") or [DEFAULT_CATEGORY])[0] or DEFAULT_CATEGORY
    cat_name = _category_name(cat_key, lang)

    # 브랜드 엔티티 찾기: 이번 주 응답의 엔티티 목록에서 이름/슬러그 정확 일치 → 부분 일치
    # (브랜드 미지정이면 그 질문에서 가장 많이 언급된 엔티티를 자동 선택)
    bkey = norm(brand)
    matched = None
    all_entities = {}
    mention = {}
    for resp in cur.get("responses") or []:
        for e in resp.get("entities") or []:
            eid = e.get("id")
            all_entities.setdefault(eid, e)
            st = mention.setdefault(eid, {"models": set(), "best_rank": 999, "ent": e})
            st["models"].add(resp.get("model_id"))
            rk = e.get("rank")
            if isinstance(rk, int) and rk < st["best_rank"]:
                st["best_rank"] = rk
            if bkey and (norm(e.get("name")) == bkey or norm(e.get("slug")) == bkey):
                matched = e
    if matched is None and bkey:
        for e in all_entities.values():
            if bkey in norm(e.get("name")) or norm(e.get("slug")) in bkey:
                matched = e
                break
    if not bkey and mention:
        best = max(mention.values(), key=lambda s: (len(s["models"]), -s["best_rank"]))
        matched = best["ent"]
    matched_id = matched.get("id") if matched else None
    matched_name = matched.get("name") if matched else None
    display_brand = matched_name or brand or DEFAULT_BRAND
    entity_slug = matched.get("slug") if matched else None

    rows = _response_rows(cur, brand, matched_id, matched_name)
    total_models = len(rows)
    included_rows = [r for r in rows if r["included"]]
    omitted_rows = [r for r in rows if not r["included"]]
    n_inc, n_om = len(included_rows), len(omitted_rows)

    # 전주 비교
    prev_rows = []
    prev_info = None
    if prev:
        prev_rows = _response_rows(prev, brand, matched_id, matched_name)
        prev_by_mid = {r["model_id"]: r for r in prev_rows}
        newly_omitted, newly_included, rank_moves = [], [], []
        for r in rows:
            pr = prev_by_mid.get(r["model_id"])
            if not pr:
                continue
            if (not r["included"]) and pr["included"]:
                newly_omitted.append({"name": r["name"], "prev_rank": pr["rank"]})
            elif r["included"] and (not pr["included"]):
                newly_included.append({"name": r["name"], "rank": r["rank"]})
            elif r["included"] and pr["included"] and r["rank"] != pr["rank"]:
                rank_moves.append({"name": r["name"], "prev_rank": pr["rank"], "rank": r["rank"]})
        prev_info = {
            "week": prev_week,
            "week_label": _week_label(prev_week),
            "included": sum(1 for x in prev_rows if x["included"]),
            "omitted": sum(1 for x in prev_rows if not x["included"]),
            "total": len(prev_rows),
            "newly_omitted": newly_omitted,
            "newly_included": newly_included,
            "rank_moves": rank_moves,
        }

    # 도메인 비교(diff)
    om_agg = _domains(rows, want_included=False)
    inc_agg = _domains(rows, want_included=True)
    omitted_only = [om_agg[d] for d in om_agg if d not in inc_agg]
    included_only = [inc_agg[d] for d in inc_agg if d not in om_agg]
    shared = [om_agg[d] for d in om_agg if d in inc_agg]
    for lst in (omitted_only, included_only, shared):
        lst.sort(key=lambda x: (-x["count"], x["domain"]))
    omitted_total_cit = sum(r["n_citations"] for r in omitted_rows)
    included_total_cit = sum(r["n_citations"] for r in included_rows)

    # 원인 매체 그룹: '우리를 뺀 AI만 인용한 도메인'을 매체 유형별로 묶는다
    cause_groups_map: dict[str, dict] = OrderedDict()
    for d in omitted_only:
        g = cause_groups_map.setdefault(d["media_key"], {
            "media_key": d["media_key"],
            "media_label": d["media_label"],
            "domains": [],
            "models": [],
            "citation_count": 0,
            "korean_count": 0,
        })
        g["domains"].append(d)
        for m in d["models"]:
            if m not in g["models"]:
                g["models"].append(m)
        g["citation_count"] += d["count"]
        g["korean_count"] += 1 if d["korean"] else 0
    cause_groups = sorted(cause_groups_map.values(), key=lambda g: (-len(g["domains"]), -g["citation_count"]))

    # 모델별 원인 요약(빠진 AI 각각: 인용 도메인·한국 도메인 수·매체 유형)
    for r in omitted_rows:
        own = [c for c in r["citations"] if c["domain"] not in inc_agg]
        r["cause_domains"] = [{"domain": d, "count": om_agg[d]["count"], "media_label": om_agg[d]["media_label"], "media_key": om_agg[d]["media_key"], "items": om_agg[d]["items"]} for d in om_agg if d in {c["domain"] for c in own}]
        r["cause_kr_count"] = sum(1 for c in r["citations"] if c["korean"])
        r["cause_foreign_count"] = sum(1 for c in r["citations"] if not c["korean"])
        mkeys = []
        for c in r["citations"]:
            if c["media_key"] not in mkeys:
                mkeys.append(c["media_key"])
        r["cause_media_keys"] = mkeys
        r["cause_media_labels"] = [MEDIA_LABELS.get(k, k) for k in mkeys]

    # 카테고리 순위(우리 브랜드)
    rank_info = None
    if entity_slug:
        rk = _category_ranking(cat_key, lang)
        for row in rk.get("rankings") or []:
            if (matched_id and row.get("id") == matched_id) or norm(row.get("slug")) == norm(entity_slug) or norm(row.get("name")) == norm(display_brand):
                rank_info = {"rank": row.get("rank"), "previous_rank": row.get("previous_rank"), "score": row.get("score"), "total": rk.get("total")}
                break
        if rank_info is None and rk.get("total"):
            rank_info = {"rank": None, "total": rk.get("total"), "previous_rank": None, "score": None}

    # 이 질문의 다른 사건(다른 브랜드 카드용): 응답 엔티티 등장 횟수 상위
    brand_counts: dict[str, dict] = {}
    for r in rows:
        for e in (next((x for x in cur.get("responses") or [] if x.get("model_id") == r["model_id"]), {}) or {}).get("entities") or []:
            bid = e.get("id")
            b = brand_counts.setdefault(bid, {"id": bid, "name": e.get("name"), "slug": e.get("slug"), "models": set(), "best_rank": 99})
            b["models"].add(r["model_id"])
            if isinstance(e.get("rank"), int) and e["rank"] < b["best_rank"]:
                b["best_rank"] = e["rank"]
    other_brands = []
    for b in brand_counts.values():
        other_brands.append({"name": b["name"], "slug": b["slug"], "included": len(b["models"]), "omitted": total_models - len(b["models"]), "best_rank": b["best_rank"]})
    other_brands.sort(key=lambda x: (-x["included"], x["best_rank"]))
    other_brands = [b for b in other_brands if b["name"] != display_brand and b["included"] < total_models][:8]

    questions = bundle.get("questions") or []
    case = {
        "brand": display_brand,
        "brand_input": brand,
        "brand_matched": bool(matched),
        "entity_slug": entity_slug,
        "entity_id": matched_id,
        "question": {"slug": q, "text": qtext, "intent": qmeta.get("intent"), "topic": qmeta.get("topic")},
        "category": {"key": cat_key, "name": cat_name},
        "week_start": cur_week,
        "week_label": _week_label(cur_week),
        "week_ko": _week_ko(cur_week),
        "prev_week": prev_week,
        "prev_week_label": _week_label(prev_week) if prev_week else "",
        "total_models": total_models,
        "included_count": n_inc,
        "omitted_count": n_om,
        "models": rows,
        "prev": prev_info,
        "domains": {
            "omitted_only": omitted_only,
            "included_only": included_only,
            "shared": shared,
            "omitted_total_citations": omitted_total_cit,
            "included_total_citations": included_total_cit,
            "omitted_domain_count": len(om_agg),
            "included_domain_count": len(inc_agg),
            "omitted_korean_domains": sum(1 for d in om_agg.values() if d["korean"]),
            "omitted_foreign_domains": sum(1 for d in om_agg.values() if not d["korean"]),
        },
        "cause_groups": cause_groups,
        "category_rank": rank_info,
        "other_brands": other_brands,
        "questions": questions,
        "links": {
            "share": share_url(display_brand, q),
            "genrank_question": genrank_q_url(q),
            "genrank_entity": genrank_e_url(entity_slug) if entity_slug else "",
            "genrank_category": genrank_c_url(cat_key),
            "md": f"/api/trace?brand={quote(display_brand, safe='')}&q={quote(q, safe='')}&format=md",
            "ics": f"/api/trace.ics?brand={quote(display_brand, safe='')}&q={quote(q, safe='')}",
            "json": f"/api/trace?brand={quote(display_brand, safe='')}&q={quote(q, safe='')}",
        },
        "evidence": {
            "api_path": f"GET /questions/results?slugs={q}&language={lang}",
            "api_path_prev": (f"GET /questions/{q}/results?language={lang}&week={prev_week}" if prev_week else ""),
            "api_path_rankings": f"GET /categories/{cat_key}/rankings?language={lang}&limit=100",
            "week": cur_week,
            "source": SOURCE_LINE,
        },
    }
    # 판정 문장
    if n_om == 0:
        case["verdict"] = f"AI {total_models}곳 모두가 {display_brand}{josa_eq(display_brand, '이', '가')} 넣었습니다."
        case["verdict_sub"] = f"이번 주에는 빠진 AI가 없습니다. 넣은 {total_models}곳이 각각 어떤 매체를 인용했는지 아래에서 확인하세요."
    elif n_om == total_models:
        case["verdict"] = f"AI {total_models}곳 모두가 {display_brand}{josa_eq(display_brand, '을', '를')} 뺐습니다."
        case["verdict_sub"] = (f"'{qtext}' 질문의 AI {total_models}곳 원답 어디에도 {display_brand}가 없습니다. 대신 불린 1위는 "
                               + " · ".join(f"{r['name']} → {r['top'][0]['name'] if r['top'] else '—'}" for r in omitted_rows[:3])
                               + " 등입니다.")
    else:
        case["verdict"] = f"AI {total_models}곳 중 {n_om}곳이 {display_brand}{josa_eq(display_brand, '을', '를')} 뺐습니다."
        subs = []
        for r in omitted_rows[:4]:
            if r["top"]:
                subs.append(f"{r['name']} → {r['top'][0]['name']}")
        case["verdict_sub"] = "대신 1위로 부른 브랜드: " + " · ".join(subs) + (f" 외 {n_om - 4}곳" if n_om > 4 else "")
    case["has_brief"] = n_om > 0

    # 한 줄 원인 요약(우리를 뺀 AI들의 인용 구성)
    if n_om == 0:
        case["lede"] = f"이번 주에는 빠진 AI가 없습니다. 우리를 넣은 {total_models}곳이 인용한 도메인 {len(inc_agg)}개를 아래 05단계에서 확인하세요."
    else:
        om_cit = sum(r["n_citations"] for r in omitted_rows)
        om_kr = sum(r.get("cause_kr_count", 0) for r in omitted_rows)
        om_fr = om_cit - om_kr
        top_group = cause_groups[0] if cause_groups else None
        txt = f"우리를 뺀 {n_om}곳의 인용 {om_cit}건 중 한국어 도메인은 {om_kr}건, 해외 도메인은 {om_fr}건입니다."
        if top_group:
            txt += f" 가장 큰 원인 매체는 ‘{top_group['media_label']}’ {len(top_group['domains'])}곳({', '.join(top_group['models'])})입니다."
        case["lede"] = txt
    return case


# 받침 기반 조사 (문자열 끝 글자 기준)
def josa_eq(word: str, after: str, without: str) -> str:
    w = str(word or "").strip()
    if not w:
        return without
    ch = w[-1]
    if "가" <= ch <= "힣":
        return after if (ord(ch) - 0xAC00) % 28 else without
    return without


def find_brand_question(brand: str, lang: str = "ko") -> str | None:
    """브랜드 페이지(/brand/<브랜드>)용 — 그 브랜드가 가장 높은 순위로 등장하는 활성 질문을 찾는다."""
    bkey = norm(brand)
    if not bkey:
        return None
    best = None
    try:
        qs = list_questions(lang=lang)
    except ApiError:
        return None
    for item in qs:
        try:
            cur = get_question_bundle(item["slug"], lang)["current"]
        except ApiError:
            continue
        for resp in cur.get("responses") or []:
            for e in resp.get("entities") or []:
                if norm(e.get("name")) == bkey or norm(e.get("slug")) == bkey:
                    rk = e.get("rank") if isinstance(e.get("rank"), int) else 999
                    if best is None or rk < best[1]:
                        best = (item["slug"], rk)
    return best[0] if best else None


def question_top_brands(q: str, lang: str = "ko", limit: int = 4) -> list[dict]:
    """질문 하나의 이번 주 원답만 읽어 언급 상위 브랜드를 돌려준다(사이트맵·자동 브랜드용, 전주 호출 없음)."""
    bundle = get_question_bundle(q, lang)
    cur = bundle["current"]
    mention: dict[str, dict] = {}
    for resp in cur.get("responses") or []:
        for e in resp.get("entities") or []:
            eid = e.get("id")
            st = mention.setdefault(eid, {"name": e.get("name"), "slug": e.get("slug"), "models": set(), "best_rank": 999})
            st["models"].add(resp.get("model_id"))
            rk = e.get("rank")
            if isinstance(rk, int) and rk < st["best_rank"]:
                st["best_rank"] = rk
    rows = sorted(mention.values(), key=lambda s: (-len(s["models"]), s["best_rank"], s["name"] or ""))
    return [{"name": r["name"], "slug": r["slug"], "included": len(r["models"]), "best_rank": r["best_rank"]} for r in rows[:limit] if r.get("name")]


FEATURED_CANDIDATES = [
    ("스타벅스", "food-coffee-best-drip-bag"),
    ("블루보틀", "coffee-brands-ko"),
    ("테라로사", "food-coffee-best-drip-bag"),
    ("메가커피", "coffee-brands-ko"),
    ("모모스커피", "food-coffee-best-drip-bag"),
]


def featured_cases(lang: str = "ko", exclude: tuple[str, str] | None = None, limit: int = 4) -> list[dict]:
    """이번 주 주목할 다른 사건(브랜드 × 질문)을 실시간 계산해 고른다."""
    out = []
    for brand, q in FEATURED_CANDIDATES:
        if exclude and (norm(brand) == norm(exclude[0]) and q == exclude[1]):
            continue
        try:
            c = compute_case(brand, q, lang)
        except ApiError:
            continue
        out.append({
            "brand": c["brand"],
            "q": c["question"]["slug"],
            "qtext": c["question"]["text"],
            "omitted": c["omitted_count"],
            "total": c["total_models"],
            "verdict": c["verdict"],
            "href": f"/q/{quote(c['question']['slug'], safe='')}/{quote(c['brand'], safe='')}",
        })
        if len(out) >= limit:
            break
    return out
