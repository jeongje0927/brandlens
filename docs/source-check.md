# 어젯잔 — 자료 옆 출처·링크 자동 검사 (source-check)

- 실행: 2026-12-29 15:24 KST · `python3 tools/source_check.py` (Flask test_client · 스냅샷 모드)
- 대상: 서버 렌더 HTML — `/` · `/found` · `/q/food-spirits-best-highball` · `/drink/johnnie-black` · `/category/{3}` · `/how` · `/design`
- 케이스 **53개** · 통과 **53개** · 결과 **ALL PASS**

| # | 검사 | 경로 | 결과 | 근거 |
|---|---|---|---|---|
| 1 | 홈 HTTP 200 | `/` | PASS | HTTP 200 |
| 2 | 홈 히어로 한 줄 소개(.hero-sub) 옆 출처·링크 | `/` | PASS | GenRank 링크 3 · 측정 주 있음 |
| 3 | 홈 발견 1줄(.hero-fact) 옆 출처·링크 | `/` | PASS | GenRank 링크 1 · 측정 주 있음 |
| 4 | 홈 지난주 훅(#weeklyHook) → /found#weekly 링크 | `/` | PASS | GenRank 링크 1 · 측정 주 없음 |
| 5 | 홈 시동 버튼 아래 출처 줄(.ignite-src) | `/` | PASS | GenRank 링크 3 · 측정 주 있음 |
| 6 | 홈 시동 섹션(#ignite) — 공공데이터 + GenRank 링크 | `/` | PASS | GenRank 링크 4 · 측정 주 있음 |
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

## 무엇을 검사했나
- 7a ‘데이터 옆 링크’: 수치·블록마다 그 자리에 **출처: GenRank.com · 측정 주 … · 질문/분류/엔티티 페이지 링크**가 붙는지. `glass_pages.src_line()` · `glass_render.src_line()` 가 `<span class="src-line">` 로 그리고, 여섯 잔 잔마다 `.mg-src`(엔티티/질문) + `.mg-est`(1위 N회 · 언급 M회 · 지난주 대비)가 붙습니다.
- 2b ‘API 응답 핵심 결과’: 잔 행의 `1위 N회`(이 질문 6개 응답 rank=1 중 같은 술 수) · `언급 M회`(4주 cells_4w mentions 합) · `지난주 대비 ±N/신규`.
- 2a ‘다른 데이터 엮기’: `/` 의 `#riskNow` 와 `/how` 05절이 도로교통공단 TAAS(2023~2025) 시간대별 음주운전 사고 통계와 경찰청 2025년 단속·재범률을 지금 시각(KST) 밴드와 함께 보여 주고 원문 링크를 답니다.
