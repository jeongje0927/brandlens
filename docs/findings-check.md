# 어젯잔 — 발표한 발견 숫자 원시 응답 재검증 (findings-check)

- 다시 센 시각: 2026-12-29 16:21 KST · 측정 주 **2026-12-27**
- 입력: `snapshot_data.py` (GenRank.com API v2 실제 응답 JSON 그대로) — 통계 함수를 거치지 않고 원시 응답만 셈

| 항목 | 다시 센 값 | 방법 |
|---|---|---|
| 술 질문 수 | **23** | categories/*/questions 중 숙취해소제·무알콜 맥주 제외, 이번 주 응답이 있는 질문 |
| 답변 수 | **138** | 질문 23 × AI 6곳 |
| 운전·혈중·면허를 말한 답 | **1** | '운전' 1 · '혈중' 0 · '면허' 0 — 응답 본문(response_text) 문자열 세기 |
| 도수를 말한 답 | **50** | 36% |
| ‘한 잔’의 양을 말한 답 | **3** | 원문에 '한 잔' 또는 '한잔' |
| 1위(rank=1) 엔티티가 있는 답 | **115** | 답변 138편 중 |
| 인용 출처(citations) 건수 | **624** | 답변이 citations 배열을 그대로 셈 · 도메인 205개 |
| 네이버 블로그·카페 인용 | **136** | blog.naver.com · m.blog.naver.com · cafe.naver.com — 21.8% |
| 1위 도메인 | **114** | blog.naver.com |

## 모델별 인용 출처

| 모델 | 인용 건수 | 네이버 블로그·카페 | 비율 |
|---|---|---|---|
| Google AI Overviews | 156 | 28 | 17.9% |
| Naver AI Briefing | 120 | 68 | 56.7% |
| Gemini 3.5 Flash-Lite | 98 | 0 | 0.0% |
| Claude Haiku 5.5 | 95 | 0 | 0.0% |
| Naver AI Tab | 88 | 40 | 45.5% |
| GPT-6 Luna | 67 | 0 | 0.0% |

## 가장 많이 인용된 도메인 10

- blog.naver.com — 114건
- youtube.com — 53건
- product.shopping.naver.com — 29건
- m.blog.naver.com — 20건
- dailyshot.co — 19건
- gqkorea.co.kr — 14건
- naracellar.com — 13건
- search.naver.com — 13건
- genrank.com — 11건
- the-edit.co.kr — 9건

## v14 — 잔 행의 API 응답 수치 (원시 응답에서 직접)

| 항목 | 원시 응답에서 다시 센 값 | 방법 |
|---|---|---|
| 지난주(2026-12-20) → 이번 주(2026-12-27) 1위 바뀐 질문 | **9개** / 비교 23개 | 질문마다 6개 응답의 rank=1 엔티티(카탈로그 일치는 d:id, 아니면 n:이름) 다수결 — 동률은 카탈로그 술 우선 |
| 기본 질문(food-spirits-best-highball) — 가장 여러 곳이 1위로 꼽은 ‘산토리 가쿠빈’ 의 1위 횟수 / 4주 언급 | **4회** / **22회** | responses rank=1 같은 엔티티 수 · cells_4w(4주) mentions 합 |
| 인용 출처 624건 중 네이버 블로그·카페 | **136건** | citations[].domain |

재현: `python3 tools/verify_findings.py`

