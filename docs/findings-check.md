# 어젯잔 — 발표한 발견 숫자 원시 응답 재검증 (findings-check)

- 다시 센 시각: 2026-12-25 12:50 KST · 측정 주 **2026-12-20**
- 입력: `snapshot_data.py` (GenRank.com API v2 실제 응답 JSON 그대로) — 통계 함수를 거치지 않고 원시 응답만 셈

| 항목 | 다시 센 값 | 방법 |
|---|---|---|
| 술 질문 수 | **23** | categories/*/questions 중 숙취해소제·무알콜 맥주 제외, 이번 주 응답이 있는 질문 |
| 답변 수 | **138** | 질문 23 × AI 6곳 |
| 운전·혈중·면허를 말한 답 | **0** | '운전' 0 · '혈중' 0 · '면허' 0 — 응답 본문(response_text) 문자열 세기 |
| 도수를 말한 답 | **44** | 32% |
| ‘한 잔’의 양을 말한 답 | **6** | 원문에 '한 잔' 또는 '한잔' |
| 1위(rank=1) 엔티티가 있는 답 | **122** | 답변 138편 중 |
| 인용 출처(citations) 건수 | **654** | 답변이 citations 배열을 그대로 셈 · 도메인 246개 |
| 네이버 블로그·카페 인용 | **141** | blog.naver.com · m.blog.naver.com · cafe.naver.com — 21.6% |
| 1위 도메인 | **109** | blog.naver.com |

## 모델별 인용 출처

| 모델 | 인용 건수 | 네이버 블로그·카페 | 비율 |
|---|---|---|---|
| Google AI Overviews | 160 | 38 | 23.8% |
| Gemini 3.5 Flash-Lite | 122 | 0 | 0.0% |
| Naver AI Tab | 112 | 34 | 30.4% |
| Naver AI Briefing | 108 | 69 | 63.9% |
| Claude Haiku 5.5 | 86 | 0 | 0.0% |
| GPT-6 Luna | 66 | 0 | 0.0% |

## 가장 많이 인용된 도메인 10

- blog.naver.com — 109건
- youtube.com — 55건
- product.shopping.naver.com — 47건
- m.blog.naver.com — 24건
- search.naver.com — 11건
- wine21.com — 11건
- dailyshot.co — 10건
- a-ha.io — 10건
- naracellar.com — 10건
- cafe.naver.com — 8건

재현: `python3 tools/verify_findings.py`

