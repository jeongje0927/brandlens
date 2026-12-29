# 어젯잔 — 자료 옆 출처·링크 자동 검사 (source-check)

- 실행: 2026-12-29 16:24 KST · `python3 tools/source_check.py` (Flask test_client · 스냅샷 모드)
- 대상: 서버 렌더 HTML — `/` · `/found` · `/q/food-spirits-best-highball` · `/drink/johnnie-black` · `/category/{3}` · `/how` · `/design`
- 케이스 **65개** · 통과 **65개** · 결과 **ALL PASS**

| # | 검사 | 경로 | 결과 | 근거 |
|---|---|---|---|---|
| 1 | 홈 HTTP 200 | `/` | PASS | HTTP 200 |
| 2 | 홈 히어로 한 줄 소개(.hero-sub) 옆 출처·링크 | `/` | PASS | GenRank 링크 3 · 측정 주 있음 |
| 3 | 홈 발견 1줄(.hero-fact) 옆 출처·링크 | `/` | PASS | GenRank 링크 1 · 측정 주 있음 |
| 4 | 홈 지난주 훅(#weeklyHook) → /found#weekly 링크 | `/` | PASS | GenRank 링크 1 · 측정 주 없음 |
| 5 | 홈 시동 버튼 아래 출처 줄(.ignite-src) | `/` | PASS | GenRank 링크 4 · 측정 주 있음 |
| 6 | 홈 시동 섹션(#ignite) — 공공데이터 + GenRank 링크 | `/` | PASS | GenRank 링크 5 · 측정 주 있음 |
| 7 | 홈 지금 시각 공공데이터(TAAS·공공데이터포털·경찰청) 링크 | `/` | PASS | TAAS + 공공데이터포털 + 경찰청 보도자료 |
| 8 | 홈 여섯 잔 — 잔 6개 모두 엔티티·질문 링크 | `/` | PASS | mg 6 · 링크 있는 잔 6 |
| 9 | 홈 여섯 잔 — 잔 6개 모두 API 응답 수치(1위 N회 · 언급 M회 · 지난주 대비) | `/` | PASS | mg-est 6/6 |
| 10 | 홈 01 여섯 잔 섹션 머리·아래 출처 줄 | `/` | PASS | GenRank 링크 10 · 측정 주 있음 |
| 11 | 홈 01 여섯 잔 — src-wrap 측정 주+링크 | `/` | PASS | src-wrap 1 |
| 12 | 홈 02 모델 카드 섹션 머리·아래 출처 줄 | `/` | PASS | GenRank 링크 10 · 측정 주 있음 |
| 13 | 홈 02 모델 카드 — 6곳 카드마다 GenRank 링크 | `/` | PASS | pick 6/6 |
| 14 | 홈 03 발견 7가지 — 7개 항목 모두 출처 줄(src-line)에 GenRank 링크+측정 주 | `/` | PASS | 발견 항목 7 |
| 15 | 홈 03 발견 섹션 머리 출처·측정 주 | `/` | PASS | GenRank 링크 30 · 측정 주 있음 |
| 16 | 홈 04 질문 목록 머리 출처·측정 주 + 분류 링크 | `/` | PASS | GenRank 링크 30 · 측정 주 있음 |
| 17 | 홈 04 질문 목록 그룹마다 GenRank 분류 링크 | `/` | PASS | 질문 그룹 4 |
| 18 | 홈 04 질문 목록 각 질문 줄에 GenRank 질문 링크 | `/` | PASS | 질문 23 |
| 19 | 홈 05 근거 요약 머리 출처·측정 주 + 공공데이터 링크 | `/` | PASS | GenRank 링크 4 · 측정 주 있음 |
| 20 | 홈 푸터 출처·측정 주 | `/` | PASS | GenRank 링크 2 · 측정 주 있음 |
| 21 | 홈 src-line 총 개수 ≥ 10 | `/` | PASS | 11개 |
| 22 | /found HTTP 200 | `/found` | PASS | HTTP 200 |
| 23 | /found 8개 섹션 머리 모두 출처(GenRank.com)·측정 주·링크 | `/found` | PASS | 섹션 머리 8 · OK 8 |
| 24 | /found 섹션 아래 출처 줄(src-wrap) ≥ 7 · 모두 GenRank 링크 | `/found` | PASS | src-wrap 8 |
| 25 | /found 질문별 표의 각 행에 GenRank 링크(질문 결과 ↗) | `/found` | PASS | 질문 행 58 · 링크 있는 행 58 |
| 26 | /found #weekly 지난주→이번주 섹션 + 출처 | `/found` | PASS | weekly |
| 27 | /found 공공 데이터(경찰청·TAAS) 언급 + 링크 | `/found` | PASS |  |
| 28 | /q/food-spirits-best-highball HTTP 200 | `/q/food-spirits-best-highball` | PASS | HTTP 200 |
| 29 | /q 섹션 머리 3개 모두 출처·측정 주·GenRank 링크 | `/q/food-spirits-best-highball` | PASS | 머리 3 · OK 3 |
| 30 | /q 모델 카드 6개 모두 GenRank 링크 | `/q/food-spirits-best-highball` | PASS | pick 6 |
| 31 | /q '한 잔이면 몇 %' 표의 각 행에 GenRank 질문 결과 링크 | `/q/food-spirits-best-highball` | PASS | 행 2 |
| 32 | /q 아래 출처 줄(src-wrap) ≥ 1 + 측정 주 | `/q/food-spirits-best-highball` | PASS | src-wrap |
| 33 | /drink/johnnie-black HTTP 200 | `/drink/johnnie-black` | PASS | HTTP 200 |
| 34 | /drink 섹션 머리 2개 모두 출처·측정 주 | `/drink/johnnie-black` | PASS | 머리 2 |
| 35 | /drink 'AI 6곳이 이 술을 꼽은 곳' 표 행마다 GenRank 질문 결과 링크 | `/drink/johnnie-black` | PASS | 질문 행 12 · 링크 있는 행 12 |
| 36 | /drink 아래 출처 줄(src-wrap) + 측정 주 | `/drink/johnnie-black` | PASS | src-wrap |
| 37 | /drink 엔티티 링크(GenRank.com에서 이 술 보기 ↗) | `/drink/johnnie-black` | PASS |  |
| 38 | /category/products-food-spirits HTTP 200 | `/category/products-food-spirits` | PASS | HTTP 200 |
| 39 | /category/products-food-spirits 목록 각 항목에 GenRank 질문 결과 링크 | `/category/products-food-spirits` | PASS | 항목 8 |
| 40 | /category/products-food-spirits 아래 출처 줄(src-wrap) + 측정 주 | `/category/products-food-spirits` | PASS | src-wrap |
| 41 | /category/products-food-beer HTTP 200 | `/category/products-food-beer` | PASS | HTTP 200 |
| 42 | /category/products-food-beer 목록 각 항목에 GenRank 질문 결과 링크 | `/category/products-food-beer` | PASS | 항목 7 |
| 43 | /category/products-food-beer 아래 출처 줄(src-wrap) + 측정 주 | `/category/products-food-beer` | PASS | src-wrap |
| 44 | /category/products-food-wine HTTP 200 | `/category/products-food-wine` | PASS | HTTP 200 |
| 45 | /category/products-food-wine 목록 각 항목에 GenRank 질문 결과 링크 | `/category/products-food-wine` | PASS | 항목 8 |
| 46 | /category/products-food-wine 아래 출처 줄(src-wrap) + 측정 주 | `/category/products-food-wine` | PASS | src-wrap |
| 47 | /how HTTP 200 | `/how` | PASS | HTTP 200 |
| 48 | /how 공공 데이터 절(TAAS 12시간대 표 + 경찰청) + 원문 링크 | `/how` | PASS | TAAS·공공데이터포털·경찰청 |
| 49 | /how 출처 줄(src-wrap) 에 측정 주+GenRank 링크 | `/how` | PASS | src-wrap 3 |
| 50 | /how 'GenRank.com 데이터로 한 것' 절에 출처·측정 주 | `/how` | PASS | 머리 6 |
| 51 | /design HTTP 200 | `/design` | PASS | HTTP 200 |
| 52 | /design 시동 버튼 3상태 샘플(열림·잠김·데이터 없음) 3개 | `/design` | PASS | ignite-sample 3 |
| 53 | /design 출처·측정 주 키커 + TAAS 링크 | `/design` | PASS |  |
| 54 | 홈 SSR HTML <a href> GenRank 링크 90개 이상 (JS 없이 첫 HTML에) | `/` | PASS | 98개 · 고유 32개 |
| 55 | 홈 GenRank 링크 전부 공개 페이지 형식(/ko-kr/q·c·e/ 등) — 형식 밖 0 | `/` | PASS | 형식 밖 0개 [] |
| 56 | 홈 GenRank 링크 종류: 질문(q) · 분류(c) · 엔티티(e) 모두 있음 | `/` | PASS | q 39 · c 29 · e 14 |
| 57 | 홈 첫 화면 데이터 훅 — 'AI 6곳 1위를 한 잔씩 다 마시면 몇 %?' | `/` | PASS | 발견AI 6곳 1위를 한 잔씩 다 마시면 몇 %? 질문 23개 중 11개가 면허취소(0.08%) 이상 |
| 58 | 홈 발견 1줄 측정 주 값 있음 — 빈 '측정 주' 아님 | `/` | PASS | 주 맛있는 거 …’ 0.223% 원문 ↗ 출처: GenRank.com · 측정 주 2026년 12월 27일 주 · 완료 7가지 → |
| 59 | 홈 시동 버튼 아래 출처 줄 — 질문·분류·엔티티·/api/calc 링크 | `/` | PASS | GenRank 링크 4 · API 링크 1 |
| 60 | 모바일(≤600px)에서 자료 옆 링크 숨김 0 — .ignite-src · .qi-ext · .api-note | `/` | PASS | 숨김 없음 |
| 61 | 사이트맵 56페이지 전부 HTTP 200 · SSR GenRank <a> ≥ 2 · 측정 주 | `sitemap` | PASS | 페이지 56 · 약한 페이지 0 [] |
| 62 | /api/calc — ignite · question.slug · genrank_links(q·c) · api.ics_morning·calc | `/api/calc` | PASS | HTTP 200 · ignite True · links ['category', 'entity', 'question'] |
| 63 | /api/glass.ics?kind=morning&q=… — 200 text/calendar · URL: GenRank 질문 링크 · LOCATION: 앱 질문 주소 · 질문 문장 | `/api/glass.ics` | PASS | HTTP 200 · text/calendar |
| 64 | /api/glass.ics?q=… (0.03% 아래 시각) — 200 · URL: GenRank 질문 링크 · LOCATION | `/api/glass.ics` | PASS | HTTP 200 |
| 65 | 홈 계산 JSON 링크(#calcApiLink · #igniteApi) — SSR HTML 에 있음 | `/` | PASS | 2개 |

## 무엇을 검사했나
- 7a ‘데이터 옆 링크’: 수치·블록마다 그 자리에 **출처: GenRank.com · 측정 주 … · 질문/분류/엔티티 페이지 링크**가 붙는지. `glass_pages.src_line()` · `glass_render.src_line()` 가 `<span class="src-line">` 로 그리고, 여섯 잔 잔마다 `.mg-src`(엔티티/질문) + `.mg-est`(1위 N회 · 언급 M회 · 지난주 대비)가 붙습니다.
- 2b ‘API 응답 핵심 결과’: 잔 행의 `1위 N회`(이 질문 6개 응답 rank=1 중 같은 술 수) · `언급 M회`(4주 cells_4w mentions 합) · `지난주 대비 ±N/신규`.
- 2a ‘다른 데이터 엮기’: `/` 의 `#riskNow` 와 `/how` 05절이 도로교통공단 TAAS(2023~2025) 시간대별 음주운전 사고 통계와 경찰청 2025년 단속·재범률을 지금 시각(KST) 밴드와 함께 보여 주고 원문 링크를 답니다.
- v14.1 ‘SSR 정적 링크’: 홈 첫 HTML 의 `<a href="https://www.genrank.com/ko-kr/(q|c|e)/…">` 를 그대로 파싱해 개수(≥90)·공개 페이지 형식·질문/분류/엔티티 종류를 검사합니다. 링크는 JS 가 아니라 서버 렌더 HTML 에 들어 있고, 모바일(≤600px)에서 `.ignite-src`·`.qi-ext`·`.api-note` 를 숨기지 않습니다. 사이트맵 전 페이지(56)에도 SSR GenRank 앵커 2개 이상과 측정 주가 있습니다.
- v14.1 ‘첫 화면 데이터 훅·API 연동’: `.hero-fact` 의 ‘AI 6곳 1위를 한 잔씩 다 마시면 몇 %?’ 문장과 측정 주 값, 시동 버튼 아래 `질문·분류·엔티티·/api/calc` 링크, `/api/calc`(ignite·genrank_links·api.ics_morning) · `/api/glass.ics?kind=morning&q=…`(URL·LOCATION·질문 문장) 를 검사합니다.
