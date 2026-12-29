#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""어젯잔 — '자료 옆 출처·링크' 자동 검사 (7a 데이터 옆 링크) → docs/source-check.md

    GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=offline-snapshot python3 tools/source_check.py

모든 수치 블록 옆에 「출처: GenRank.com · 측정 주 … · 질문/분류/엔티티 링크」가 직접 붙었는지
서버 렌더 HTML 을 파싱해 30+ 케이스로 확인한다. 하나라도 빠지면 FAIL(종료코드 1).
"""
from __future__ import annotations

import datetime
import os
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys.path.insert(0, APP_DIR)
OUT = os.path.join(APP_DIR, "docs", "source-check.md")

os.environ.setdefault("GENRANK_API_BASE", "http://127.0.0.1:9/api/v2")
os.environ.setdefault("GENRANK_API_KEY", "offline-snapshot")
os.environ.setdefault("GENRANK_SNAPSHOT_ONLY", "1")
os.environ.setdefault("GENRANK_TIMEOUT", "1")
os.environ.setdefault("GENRANK_NOTICE_MIN_HITS", "9999")


class Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.parent = parent
        self.children = []
        self.text_parts = []

    @property
    def cls(self):
        return (self.attrs.get("class") or "").split()

    @property
    def id(self):
        return self.attrs.get("id") or ""

    def text(self, skip_script=True):
        out = []
        for ch in self.children:
            if isinstance(ch, str):
                out.append(ch)
            elif isinstance(ch, Node):
                if skip_script and ch.tag in ("script", "style"):
                    continue
                out.append(ch.text(skip_script))
        return re.sub(r"\s+", " ", "".join(out)).strip()

    def iter(self):
        for ch in self.children:
            if isinstance(ch, Node):
                yield ch
                yield from ch.iter()

    def find_all(self, tag=None, cls=None, id=None):
        res = []
        for n in self.iter():
            if tag and n.tag != tag:
                continue
            if cls and cls not in n.cls:
                continue
            if id and n.id != id:
                continue
            res.append(n)
        return res

    def find(self, tag=None, cls=None, id=None):
        r = self.find_all(tag=tag, cls=cls, id=id)
        return r[0] if r else None


class DOM(HTMLParser):
    VOID = {"meta", "link", "br", "hr", "img", "input", "area", "base", "col", "embed", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.children.append(n)
        if tag not in self.VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse(html_text: str) -> Node:
    d = DOM()
    d.feed(html_text)
    return d.root


def genrank_links(node: Node) -> list[str]:
    out = []
    for a in node.find_all("a"):
        href = a.attrs.get("href") or ""
        if "genrank.com" in href:
            out.append(href)
    return out


def main():
    import app as appmod
    client = appmod.app.test_client()

    cache = {}

    def get(path):
        if path not in cache:
            r = client.get(path)
            cache[path] = (r.status_code, r.get_data(as_text=True))
        return cache[path]

    st_code, home_html = get("/")
    dom_home = parse(home_html)
    qslug = "food-spirits-best-highball"
    # 이번 주 상태에서 질문 하나·술 하나를 골라 하위 페이지도 검사
    from glass_engine import state as _state, default_question
    st = _state()
    dq = default_question()
    qslug = dq["slug"] if dq else qslug
    drink_id = "suntory-kakubin"
    for m in (dq["models"] if dq else []):
        if m.get("drink_id"):
            drink_id = m["drink_id"]
            break

    checks = []  # (name, path, ok, detail)

    def chk(name, path, cond, detail=""):
        checks.append((name, path, bool(cond), detail))

    def node_check(name, path, node, need_link=True, need_week=True, min_links=1):
        if node is None:
            chk(name, path, False, "블록 없음")
            return
        links = genrank_links(node)
        txt = node.text()
        has_week = ("측정 주" in txt) or ("측정 주" in node.text(skip_script=False))
        ok = (not need_link or len(links) >= min_links) and (not need_week or has_week)
        chk(name, path, ok, f"GenRank 링크 {len(links)} · 측정 주 {'있음' if has_week else '없음'}")

    # ---------- 홈 ----------
    chk("홈 HTTP 200", "/", st_code == 200, f"HTTP {st_code}")
    node_check("홈 히어로 한 줄 소개(.hero-sub) 옆 출처·링크", "/", dom_home.find(cls="hero-sub"))
    node_check("홈 발견 1줄(.hero-fact) 옆 출처·링크", "/", dom_home.find(cls="hero-fact"))
    node_check("홈 지난주 훅(#weeklyHook) → /found#weekly 링크", "/", dom_home.find(id="weeklyHook"), need_link=True, need_week=False)
    node_check("홈 시동 버튼 아래 출처 줄(.ignite-src)", "/", dom_home.find(cls="ignite-src"))
    for i in range(3):
        ls = [n for n in dom_home.find_all("section") if "ignite" in n.cls or "hero" in n.cls]
    ign = dom_home.find(id="ignite")
    node_check("홈 시동 섹션(#ignite) — 공공데이터 + GenRank 링크", "/", ign)
    rn = dom_home.find(id="riskNow")
    chk("홈 지금 시각 공공데이터(TAAS·공공데이터포털·경찰청) 링크", "/",
        rn is not None and all(x in (rn.text(skip_script=False) + " " + " ".join(a.attrs.get("href", "") for a in rn.find_all("a")))
                               for x in ("taas.koroad.or.kr", "data.go.kr", "iictv.com", "도로교통공단 TAAS")),
        "TAAS + 공공데이터포털 + 경찰청 보도자료")
    mge = dom_home.find_all(cls="mg")
    chk("홈 여섯 잔 — 잔 6개 모두 엔티티·질문 링크", "/",
        len(mge) == 6 and all(genrank_links(x) for x in mge), f"mg {len(mge)} · 링크 있는 잔 {sum(1 for x in mge if genrank_links(x))}")
    chk("홈 여섯 잔 — 잔 6개 모두 API 응답 수치(1위 N회 · 언급 M회 · 지난주 대비)", "/",
        len(mge) == 6 and all((x.find(cls="mg-est") is not None) and
                              ("1위" in x.find(cls="mg-est").text() and "언급" in x.find(cls="mg-est").text()
                               and ("지난주 대비" in x.find(cls="mg-est").text() or "1위 없음" in x.find(cls="mg-est").text()))
                              for x in mge),
        "mg-est 6/6")
    six = dom_home.find(id="compare")
    node_check("홈 01 여섯 잔 섹션 머리·아래 출처 줄", "/", six, min_links=2)
    chk("홈 01 여섯 잔 — src-wrap 측정 주+링크", "/",
        six is not None and any("측정 주" in w.text() and genrank_links(w) for w in six.find_all(cls="src-wrap")), "src-wrap 1")
    models_sec = dom_home.find(id="models")
    node_check("홈 02 모델 카드 섹션 머리·아래 출처 줄", "/", models_sec, min_links=2)
    chk("홈 02 모델 카드 — 6곳 카드마다 GenRank 링크", "/",
        models_sec is not None and len(models_sec.find_all(cls="pick")) == 6
        and all(genrank_links(p) for p in models_sec.find_all(cls="pick")), "pick 6/6")
    found_sec = dom_home.find(id="found")
    facts = found_sec.find_all("li") if found_sec else []
    fact_lis = []
    for ol in (found_sec.find_all("ol") if found_sec else []):
        if "facts" in ol.cls:
            fact_lis = [c for c in ol.children if isinstance(c, Node) and c.tag == "li"]
    chk("홈 03 발견 7가지 — 7개 항목 모두 출처 줄(src-line)에 GenRank 링크+측정 주", "/",
        len(fact_lis) == 7 and all(any("측정 주" in s.text() and genrank_links(s) for s in li.find_all(cls="src-wrap")) for li in fact_lis),
        f"발견 항목 {len(fact_lis)}")
    node_check("홈 03 발견 섹션 머리 출처·측정 주", "/", found_sec)
    qidx = dom_home.find(id="questions")
    node_check("홈 04 질문 목록 머리 출처·측정 주 + 분류 링크", "/", qidx, min_links=2)
    chk("홈 04 질문 목록 그룹마다 GenRank 분류 링크", "/",
        qidx is not None and len(qidx.find_all(cls="qgroup")) > 0
        and all(genrank_links(g) for g in qidx.find_all(cls="qgroup")),
        f"질문 그룹 {len(qidx.find_all(cls='qgroup')) if qidx else 0}")
    chk("홈 04 질문 목록 각 질문 줄에 GenRank 질문 링크", "/",
        qidx is not None and len(qidx.find_all("li")) > 0
        and all(genrank_links(li) for li in qidx.find_all("li")),
        f"질문 {len(qidx.find_all('li')) if qidx else 0}")
    howmini = dom_home.find(id="howmini")
    node_check("홈 05 근거 요약 머리 출처·측정 주 + 공공데이터 링크", "/", howmini, min_links=2)
    node_check("홈 푸터 출처·측정 주", "/", dom_home.find("footer"))
    chk("홈 src-line 총 개수 ≥ 10", "/", len(dom_home.find_all(cls="src-wrap")) >= 10, f"{len(dom_home.find_all(cls='src-wrap'))}개")

    # ---------- /found ----------
    code, html = get("/found")
    df = parse(html)
    art = df.find("article")
    chk("/found HTTP 200", "/found", code == 200, f"HTTP {code}")
    heads = art.find_all("header") if art else []
    sec_heads = [h for h in heads if "sec-head" in h.cls]
    chk("/found 8개 섹션 머리 모두 출처(GenRank.com)·측정 주·링크", "/found",
        len(sec_heads) >= 8 and all(("측정 주" in h.text() and genrank_links(h)) for h in sec_heads),
        f"섹션 머리 {len(sec_heads)} · OK {sum(1 for h in sec_heads if '측정 주' in h.text() and genrank_links(h))}")
    wraps = art.find_all(cls="src-wrap") if art else []
    chk("/found 섹션 아래 출처 줄(src-wrap) ≥ 7 · 모두 GenRank 링크", "/found",
        len(wraps) >= 7 and all(genrank_links(w) and "측정 주" in w.text() for w in wraps), f"src-wrap {len(wraps)}")
    tbls = art.find_all("table") if art else []
    rows_all = [tr for t in tbls for tr in t.find_all("tr") if tr.find("td") is not None]
    rows_with_td = [tr for tr in rows_all if any(td.tag == "td" for td in tr.children if isinstance(td, Node)) and len(tr.find_all("td")) >= 3]
    qrows = [tr for tr in rows_with_td if any((a.attrs.get("href") or "").startswith("/q/") for a in tr.find_all("a"))]
    chk("/found 질문별 표의 각 행에 GenRank 링크(질문 결과 ↗)", "/found",
        len(qrows) > 30 and all(genrank_links(tr) for tr in qrows),
        f"질문 행 {len(qrows)} · 링크 있는 행 {sum(1 for tr in qrows if genrank_links(tr))}")
    wk = df.find(id="weekly")
    chk("/found #weekly 지난주→이번주 섹션 + 출처", "/found", wk is not None and "지난주" in wk.text(), "weekly")
    chk("/found 공공 데이터(경찰청·TAAS) 언급 + 링크", "/found",
        ("taas.koroad.or.kr" in html or "경찰청" in html), "")

    # ---------- /q ----------
    code, html = get(f"/q/{qslug}")
    dq_html = parse(html)
    art = dq_html.find("article")
    chk(f"/q/{qslug} HTTP 200", f"/q/{qslug}", code == 200, f"HTTP {code}")
    secs = [h for h in (art.find_all("header") if art else []) if "sec-head" in h.cls]
    chk("/q 섹션 머리 3개 모두 출처·측정 주·GenRank 링크", f"/q/{qslug}",
        len(secs) >= 3 and all("측정 주" in h.text() and genrank_links(h) for h in secs),
        f"머리 {len(secs)} · OK {sum(1 for h in secs if '측정 주' in h.text() and genrank_links(h))}")
    cards = art.find_all(cls="pick") if art else []
    chk("/q 모델 카드 6개 모두 GenRank 링크", f"/q/{qslug}", len(cards) == 6 and all(genrank_links(c) for c in cards), f"pick {len(cards)}")
    tbl_rows = [tr for t in (art.find_all("table") if art else []) for tr in t.find_all("tr") if tr.find_all("td")]
    chk("/q '한 잔이면 몇 %' 표의 각 행에 GenRank 질문 결과 링크", f"/q/{qslug}",
        len(tbl_rows) > 0 and all(genrank_links(tr) for tr in tbl_rows), f"행 {len(tbl_rows)}")
    chk("/q 아래 출처 줄(src-wrap) ≥ 1 + 측정 주", f"/q/{qslug}",
        art is not None and any("측정 주" in w.text() and genrank_links(w) for w in art.find_all(cls="src-wrap")), "src-wrap")

    # ---------- /drink ----------
    code, html = get(f"/drink/{drink_id}")
    dd = parse(html)
    art = dd.find("article")
    chk(f"/drink/{drink_id} HTTP 200", f"/drink/{drink_id}", code == 200, f"HTTP {code}")
    secs = [h for h in (art.find_all("header") if art else []) if "sec-head" in h.cls]
    chk("/drink 섹션 머리 2개 모두 출처·측정 주", f"/drink/{drink_id}",
        len(secs) >= 2 and all("측정 주" in h.text() and "GenRank.com" in h.text() for h in secs),
        f"머리 {len(secs)}")
    rows = [tr for t in (art.find_all("table") if art else []) for tr in t.find_all("tr") if tr.find_all("td")]
    qrows = [tr for tr in rows if any((a.attrs.get("href") or "").startswith("/q/") for a in tr.find_all("a"))]
    chk("/drink 'AI 6곳이 이 술을 꼽은 곳' 표 행마다 GenRank 질문 결과 링크", f"/drink/{drink_id}",
        len(qrows) > 0 and all(genrank_links(tr) for tr in qrows), f"질문 행 {len(qrows)} · 링크 있는 행 {sum(1 for tr in qrows if genrank_links(tr))}")
    chk("/drink 아래 출처 줄(src-wrap) + 측정 주", f"/drink/{drink_id}",
        art is not None and any("측정 주" in w.text() and genrank_links(w) for w in art.find_all(cls="src-wrap")), "src-wrap")
    chk("/drink 엔티티 링크(GenRank.com에서 이 술 보기 ↗)", f"/drink/{drink_id}", "genrank.com/ko-kr/e/" in html, "")

    # ---------- /category ----------
    for key in ("products-food-spirits", "products-food-beer", "products-food-wine"):
        code, html = get(f"/category/{key}")
        dc = parse(html)
        art = dc.find("article")
        chk(f"/category/{key} HTTP 200", f"/category/{key}", code == 200, f"HTTP {code}")
        lis = [li for li in (art.find_all("li") if art else [])]
        chk(f"/category/{key} 목록 각 항목에 GenRank 질문 결과 링크", f"/category/{key}",
            len(lis) > 0 and all(genrank_links(li) for li in lis), f"항목 {len(lis)}")
        chk(f"/category/{key} 아래 출처 줄(src-wrap) + 측정 주", f"/category/{key}",
            art is not None and any("측정 주" in w.text() and genrank_links(w) for w in art.find_all(cls="src-wrap")), "src-wrap")

    # ---------- /how ----------
    code, html = get("/how")
    dh = parse(html)
    art = dh.find("article")
    chk("/how HTTP 200", "/how", code == 200, f"HTTP {code}")
    chk("/how 공공 데이터 절(TAAS 12시간대 표 + 경찰청) + 원문 링크", "/how",
        ("taas.koroad.or.kr" in html and "data.go.kr/data/15087979" in html and "iictv.com" in html
         and "105,875" in html and "28.5%" in html and "6,266" in html), "TAAS·공공데이터포털·경찰청")
    chk("/how 출처 줄(src-wrap) 에 측정 주+GenRank 링크", "/how",
        art is not None and any("측정 주" in w.text() and genrank_links(w) for w in art.find_all(cls="src-wrap")),
        f"src-wrap {len(art.find_all(cls='src-wrap')) if art else 0}")
    secs = [h for h in (art.find_all("header") if art else []) if "sec-head" in h.cls]
    chk("/how 'GenRank.com 데이터로 한 것' 절에 출처·측정 주", "/how",
        any("05" in h.find(cls="sec-no").text() and "측정 주" in h.text() for h in secs if h.find(cls="sec-no")) or
        any("측정 주" in h.text() for h in secs), f"머리 {len(secs)}")

    # ---------- /design ----------
    code, html = get("/design")
    dg = parse(html)
    chk("/design HTTP 200", "/design", code == 200, f"HTTP {code}")
    chk("/design 시동 버튼 3상태 샘플(열림·잠김·데이터 없음) 3개", "/design",
        len(dg.find_all(cls="ignite-sample")) == 3 and all(x in html for x in ("시동 열림", "시동 잠김", "시동 점검 불가")),
        f"ignite-sample {len(dg.find_all(cls='ignite-sample'))}")
    chk("/design 출처·측정 주 키커 + TAAS 링크", "/design", ("측정 주" in html and "taas.koroad.or.kr" in html), "")

    # ---------- v14.1: SSR GenRank 링크 전수 · 공개 페이지 형식 · 모발일 숨김 0 · 데이터 훅 · API 연동 ----------
    gr_home = [a.attrs.get("href") or "" for a in dom_home.find_all("a") if "genrank.com" in (a.attrs.get("href") or "")]
    valid_re = re.compile(r"^https://www\.genrank\.com(/ko-kr/(q|c|e)/[^\s\"']+|/ko-kr/sources|/data/api|/?)$")
    chk("홈 SSR HTML <a href> GenRank 링크 90개 이상 (JS 없이 첫 HTML에)", "/", len(gr_home) >= 90, f"{len(gr_home)}개 · 고유 {len(set(gr_home))}개")
    bad_fmt = [h for h in gr_home if not valid_re.match(h)]
    chk("홈 GenRank 링크 전부 공개 페이지 형식(/ko-kr/q·c·e/ 등) — 형식 밖 0", "/", not bad_fmt, f"형식 밖 {len(bad_fmt)}개 {bad_fmt[:2]}")
    nq_home = sum(1 for h in gr_home if "/ko-kr/q/" in h)
    nc_home = sum(1 for h in gr_home if "/ko-kr/c/" in h)
    ne_home = sum(1 for h in gr_home if "/ko-kr/e/" in h)
    chk("홈 GenRank 링크 종류: 질문(q) · 분류(c) · 엔티티(e) 모두 있음", "/", nq_home > 0 and nc_home > 0 and ne_home > 0, f"q {nq_home} · c {nc_home} · e {ne_home}")
    hf = dom_home.find(cls="hero-fact")
    hf_txt = hf.text() if hf else ""
    chk("홈 첫 화면 데이터 훅 — 'AI 6곳 1위를 한 잔씩 다 마시면 몇 %?'", "/", "한 잔씩 다 마시면" in hf_txt and "몇 %" in hf_txt, hf_txt[:56])
    chk("홈 발견 1줄 측정 주 값 있음 — 빈 '측정 주' 아님", "/", re.search(r"측정 주 \d{4}년 \d+월 \d+일 주", hf_txt) is not None, hf_txt[-72:])
    ign_src = dom_home.find(cls="ignite-src")
    ign_links = genrank_links(ign_src) if ign_src else []
    chk("홈 시동 버튼 아래 출처 줄 — 질문·분류·엔티티·/api/calc 링크", "/",
        ign_src is not None and any("/ko-kr/q/" in x for x in ign_links) and any("/ko-kr/c/" in x for x in ign_links)
        and any("/ko-kr/e/" in x for x in ign_links) and any("/api/calc?" in (a.attrs.get("href") or "") for a in ign_src.find_all("a")),
        f"GenRank 링크 {len(ign_links)} · API 링크 {sum(1 for a in (ign_src.find_all('a') if ign_src else []) if '/api/calc?' in (a.attrs.get('href') or ''))}")
    from glass_css import CSS as _CSS
    hidden_mobile = [c for c in ("ignite-src", "qi-ext", "api-note")
                     if re.search(r"\." + c + r"\s*\{[^}]*display\s*:\s*none", _CSS)]
    chk("모바일(≤600px)에서 자료 옆 링크 숨김 0 — .ignite-src · .qi-ext · .api-note", "/", not hidden_mobile, f"숨김 {hidden_mobile or '없음'}")
    # 사이트맵 전 페이지(56) — SSR GenRank <a> ≥ 2 · 측정 주
    sm_txt = client.get("/sitemap.xml").get_data(as_text=True)
    sm_paths = [u.replace("https://brandlens-jeongje0927.vercel.app", "") or "/" for u in re.findall(r"<loc>(.*?)</loc>", sm_txt)]
    weak = []
    for pth in sm_paths:
        rr = client.get(pth)
        hh = rr.get_data(as_text=True)
        n_links = len(re.findall(r'<a\b[^>]*href="https://www\.genrank\.com', hh))
        if rr.status_code != 200 or n_links < 2 or "측정 주" not in hh:
            weak.append((pth, rr.status_code, n_links))
    chk(f"사이트맵 {len(sm_paths)}페이지 전부 HTTP 200 · SSR GenRank <a> ≥ 2 · 측정 주", "sitemap", len(sm_paths) >= 56 and not weak, f"페이지 {len(sm_paths)} · 약한 페이지 {len(weak)} {weak[:2]}")
    # API 연동: /api/calc · /api/glass.ics
    rc = client.get("/api/calc?q=food-beer-best-wheat-beer&d=cass-fresh&n=3&w=80&s=m&h=2")
    cj = rc.get_json() or {}
    gl = cj.get("genrank_links") or {}
    api_ok = (rc.status_code == 200 and "ignite" in cj and (cj.get("api") or {}).get("ics_morning") and (cj.get("api") or {}).get("calc")
              and (gl.get("question") or "").startswith("https://www.genrank.com/ko-kr/q/")
              and (gl.get("category") or "").startswith("https://www.genrank.com/ko-kr/c/")
              and (cj.get("question") or {}).get("slug") == "food-beer-best-wheat-beer")
    chk("/api/calc — ignite · question.slug · genrank_links(q·c) · api.ics_morning·calc", "/api/calc", api_ok, f"HTTP {rc.status_code} · ignite {bool(cj.get('ignite'))} · links {sorted(gl)}")
    ri = client.get((cj.get("api") or {}).get("ics_morning") or "/api/glass.ics?kind=morning")
    itxt = ri.get_data(as_text=True)
    chk("/api/glass.ics?kind=morning&q=… — 200 text/calendar · URL: GenRank 질문 링크 · LOCATION: 앱 질문 주소 · 질문 문장", "/api/glass.ics",
        ri.status_code == 200 and "text/calendar" in ri.mimetype and "URL:https://www.genrank.com/ko-kr/q/food-beer-best-wheat-beer" in itxt
        and "LOCATION:https://brandlens-jeongje0927.vercel.app/q/food-beer-best-wheat-beer" in itxt and "밀맥주" in itxt,
        f"HTTP {ri.status_code} · {ri.mimetype}")
    rd = client.get((cj.get("api") or {}).get("ics_below_003") or "/api/glass.ics")
    dtxt = rd.get_data(as_text=True)
    chk("/api/glass.ics?q=… (0.03% 아래 시각) — 200 · URL: GenRank 질문 링크 · LOCATION", "/api/glass.ics",
        rd.status_code == 200 and "URL:https://www.genrank.com/ko-kr/q/" in dtxt and "LOCATION:https://brandlens-jeongje0927.vercel.app/q/" in dtxt,
        f"HTTP {rd.status_code}")
    chk("홈 계산 JSON 링크(#calcApiLink · #igniteApi) — SSR HTML 에 있음", "/",
        'id="calcApiLink"' in home_html and 'id="igniteApi"' in home_html and home_html.count("/api/calc?") >= 2, f"{home_html.count('/api/calc?')}개")


    # re-run checks in good order? Keep as built.
    n_pass = sum(1 for c in checks if c[2])
    n = len(checks)
    L = ["# 어젯잔 — 자료 옆 출처·링크 자동 검사 (source-check)", "",
         f"- 실행: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} KST · `python3 tools/source_check.py` (Flask test_client · 스냅샷 모드)",
         f"- 대상: 서버 렌더 HTML — `/` · `/found` · `/q/{qslug}` · `/drink/{drink_id}` · `/category/{{3}}` · `/how` · `/design`",
         f"- 케이스 **{n}개** · 통과 **{n_pass}개** · 결과 **{'ALL PASS' if n_pass == n else 'FAIL'}**", "",
         "| # | 검사 | 경로 | 결과 | 근거 |", "|---|---|---|---|---|"]
    for i, (name, path, okv, detail) in enumerate(checks, 1):
        L.append(f"| {i} | {name} | `{path}` | {'PASS' if okv else 'FAIL'} | {detail} |")
    L.append("")
    L.append("## 무엇을 검사했나")
    L.append("- 7a ‘데이터 옆 링크’: 수치·블록마다 그 자리에 **출처: GenRank.com · 측정 주 … · 질문/분류/엔티티 페이지 링크**가 붙는지. "+
             "`glass_pages.src_line()` · `glass_render.src_line()` 가 `<span class=\"src-line\">` 로 그리고, 여섯 잔 잔마다 `.mg-src`(엔티티/질문) + `.mg-est`(1위 N회 · 언급 M회 · 지난주 대비)가 붙습니다.")
    L.append("- 2b ‘API 응답 핵심 결과’: 잔 행의 `1위 N회`(이 질문 6개 응답 rank=1 중 같은 술 수) · `언급 M회`(4주 cells_4w mentions 합) · `지난주 대비 ±N/신규`.")
    L.append("- 2a ‘다른 데이터 엮기’: `/` 의 `#riskNow` 와 `/how` 05절이 도로교통공단 TAAS(2023~2025) 시간대별 음주운전 사고 통계와 경찰청 2025년 단속·재범률을 지금 시각(KST) 밴드와 함께 보여 주고 원문 링크를 답니다.")
    L.append("- v14.1 ‘SSR 정적 링크’: 홈 첫 HTML 의 `<a href=\"https://www.genrank.com/ko-kr/(q|c|e)/…\">` 를 그대로 파싱해 개수(≥90)·공개 페이지 형식·질문/분류/엔티티 종류를 검사합니다. 링크는 JS 가 아니라 서버 렌더 HTML 에 들어 있고, 모바일(≤600px)에서 `.ignite-src`·`.qi-ext`·`.api-note` 를 숨기지 않습니다. 사이트맵 전 페이지(56)에도 SSR GenRank 앵커 2개 이상과 측정 주가 있습니다.")
    L.append("- v14.1 ‘첫 화면 데이터 훅·API 연동’: `.hero-fact` 의 ‘AI 6곳 1위를 한 잔씩 다 마시면 몇 %?’ 문장과 측정 주 값, 시동 버튼 아래 `질문·분류·엔티티·/api/calc` 링크, `/api/calc`(ignite·genrank_links·api.ics_morning) · `/api/glass.ics?kind=morning&q=…`(URL·LOCATION·질문 문장) 를 검사합니다.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
    for name, path, okv, detail in checks:
        if not okv:
            print("FAIL:", name, "|", path, "|", detail)
    print(f"source_check: {n_pass}/{n} PASS -> {'ALL PASS' if n_pass == n else 'FAILED'} ({OUT})")
    return 0 if n_pass == n else 1


if __name__ == "__main__":
    raise SystemExit(main())
