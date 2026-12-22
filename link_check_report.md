# GenRank.com 개별 링크 검증 리포트

- 검증 시각: 2026-12-22 14:00 KST
- 대상: 로컬 Flask + 스냅샷 폴백
- 수집: 페이지 13개에서 렌더된 `https://www.genrank.com/ko-kr/{e|c|q}/…` 개별 링크 **26개** (e/ 23 · c/ 1 · q/ 2)
- 주소 규칙: `trace_engine.py` — `/ko-kr/q/{question.slug}`, `/ko-kr/e/{entity.slug}`, `/ko-kr/c/{category.key}` (API 응답의 slug·key를 그대로 URL 인코딩)
- 화면 곳곳에 **출처: GenRank.com** 표기(마스트헤드 배지·판정 메타표·섹션 머리·각 브리프 근거 문장·푸터·.md·.ics·JSON `source`)

## 1. 검증한 페이지

| 경로 | HTTP | 크기 |
|---|---|---|
| `/` | 200 | 38,147 B |
| `/?brand=블루보틀&q=coffee-brands-ko` | 200 | 38,752 B |
| `/q/coffee-brands-ko/스타벅스` | 200 | 38,529 B |
| `/q/coffee-brands-ko/블루보틀` | 200 | 38,752 B |
| `/q/food-coffee-best-drip-bag/스타벅스` | 200 | 42,063 B |
| `/q/food-coffee-best-drip-bag/테라로사` | 200 | 33,116 B |
| `/q/food-coffee-best-drip-bag` | 200 | 30,064 B |
| `/brand/스타벅스` | 200 | 38,464 B |
| `/category/products-food-coffee` | 200 | 11,090 B |
| `/how` | 200 | 8,488 B |
| `/api/trace?brand=스타벅스&q=coffee-brands-ko` | 200 | 26,414 B |
| `/api/trace?brand=스타벅스&q=coffee-brands-ko&format=md` | 200 | 8,524 B |
| `/api/trace.ics?brand=스타벅스&q=coffee-brands-ko` | 200 | 998 B |

## 2. 개별 링크 목록

| # | 종류 | slug | 링크 |
|---|---|---|---|
| 1 | c/ | products-food-coffee | https://www.genrank.com/ko-kr/c/products-food-coffee |
| 2 | e/ | 맥널티 | https://www.genrank.com/ko-kr/e/%EB%A7%A5%EB%84%90%ED%8B%B0 |
| 3 | e/ | 메가커피 | https://www.genrank.com/ko-kr/e/%EB%A9%94%EA%B0%80%EC%BB%A4%ED%94%BC |
| 4 | e/ | 모모스커피 | https://www.genrank.com/ko-kr/e/%EB%AA%A8%EB%AA%A8%EC%8A%A4%EC%BB%A4%ED%94%BC |
| 5 | e/ | 브리스토트 | https://www.genrank.com/ko-kr/e/%EB%B8%8C%EB%A6%AC%EC%8A%A4%ED%86%A0%ED%8A%B8 |
| 6 | e/ | 블루보틀 | https://www.genrank.com/ko-kr/e/%EB%B8%94%EB%A3%A8%EB%B3%B4%ED%8B%80 |
| 7 | e/ | 빈브라더스 | https://www.genrank.com/ko-kr/e/%EB%B9%88%EB%B8%8C%EB%9D%BC%EB%8D%94%EC%8A%A4 |
| 8 | e/ | 빽다방 | https://www.genrank.com/ko-kr/e/%EB%B9%BD%EB%8B%A4%EB%B0%A9 |
| 9 | e/ | 센터커피 | https://www.genrank.com/ko-kr/e/%EC%84%BC%ED%84%B0%EC%BB%A4%ED%94%BC |
| 10 | e/ | 스타벅스 | https://www.genrank.com/ko-kr/e/%EC%8A%A4%ED%83%80%EB%B2%85%EC%8A%A4 |
| 11 | e/ | 에센티아-팩토리 | https://www.genrank.com/ko-kr/e/%EC%97%90%EC%84%BC%ED%8B%B0%EC%95%84-%ED%8C%A9%ED%86%A0%EB%A6%AC |
| 12 | e/ | 이디야 | https://www.genrank.com/ko-kr/e/%EC%9D%B4%EB%94%94%EC%95%BC |
| 13 | e/ | 커피리브레 | https://www.genrank.com/ko-kr/e/%EC%BB%A4%ED%94%BC%EB%A6%AC%EB%B8%8C%EB%A0%88 |
| 14 | e/ | 커피템플 | https://www.genrank.com/ko-kr/e/%EC%BB%A4%ED%94%BC%ED%85%9C%ED%94%8C |
| 15 | e/ | 컴포즈커피 | https://www.genrank.com/ko-kr/e/%EC%BB%B4%ED%8F%AC%EC%A6%88%EC%BB%A4%ED%94%BC |
| 16 | e/ | 테라로사 | https://www.genrank.com/ko-kr/e/%ED%85%8C%EB%9D%BC%EB%A1%9C%EC%82%AC |
| 17 | e/ | 투썸 | https://www.genrank.com/ko-kr/e/%ED%88%AC%EC%8D%B8 |
| 18 | e/ | 폴바셋 | https://www.genrank.com/ko-kr/e/%ED%8F%B4%EB%B0%94%EC%85%8B |
| 19 | e/ | 프릳츠 | https://www.genrank.com/ko-kr/e/%ED%94%84%EB%A6%B3%EC%B8%A0 |
| 20 | e/ | bacha-coffee | https://www.genrank.com/ko-kr/e/bacha-coffee |
| 21 | e/ | la-colombe | https://www.genrank.com/ko-kr/e/la-colombe |
| 22 | e/ | lavazza | https://www.genrank.com/ko-kr/e/lavazza |
| 23 | e/ | onyx-coffee-lab-2 | https://www.genrank.com/ko-kr/e/onyx-coffee-lab-2 |
| 24 | e/ | peet-s-coffee | https://www.genrank.com/ko-kr/e/peet-s-coffee |
| 25 | q/ | coffee-brands-ko | https://www.genrank.com/ko-kr/q/coffee-brands-ko |
| 26 | q/ | food-coffee-best-drip-bag | https://www.genrank.com/ko-kr/q/food-coffee-best-drip-bag |

## 3. HTTP 확인 결과 (일반 HTTP 클라이언트)

- GenRank.com은 Vercel Bot Mitigation 뒤에 있어 데이터센터 IP의 일반 HTTP 클라이언트는 403(`x-vercel-mitigated: deny`)을 받을 수 있습니다. 그 경우 `mitigated`로 표시합니다.

| 링크 | HTTP | 비고 | 제목 |
|---|---|---|---|
| https://www.genrank.com/ko-kr/c/products-food-coffee | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EB%A7%A5%EB%84%90%ED%8B%B0 | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EB%A9%94%EA%B0%80%EC%BB%A4%ED%94%BC | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EB%AA%A8%EB%AA%A8%EC%8A%A4%EC%BB%A4%ED%94%BC | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EB%B8%8C%EB%A6%AC%EC%8A%A4%ED%86%A0%ED%8A%B8 | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EB%B8%94%EB%A3%A8%EB%B3%B4%ED%8B%80 | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EB%B9%88%EB%B8%8C%EB%9D%BC%EB%8D%94%EC%8A%A4 | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EB%B9%BD%EB%8B%A4%EB%B0%A9 | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EC%84%BC%ED%84%B0%EC%BB%A4%ED%94%BC | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EC%8A%A4%ED%83%80%EB%B2%85%EC%8A%A4 | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EC%97%90%EC%84%BC%ED%8B%B0%EC%95%84-%ED%8C%A9%ED%86%A0%EB%A6%AC | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EC%9D%B4%EB%94%94%EC%95%BC | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EC%BB%A4%ED%94%BC%EB%A6%AC%EB%B8%8C%EB%A0%88 | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EC%BB%A4%ED%94%BC%ED%85%9C%ED%94%8C | 429 | challenge |  |
| https://www.genrank.com/ko-kr/e/%EC%BB%B4%ED%8F%AC%EC%A6%88%EC%BB%A4%ED%94%BC | 429 | challenge |  |

## 4. 실브라우저 확인 (Chrome 로그인 세션, 2026-12-22)

| 링크 | HTTP | 페이지 제목 | 확인한 내용 |
|---|---|---|---|
| `https://www.genrank.com/ko-kr/q/coffee-brands-ko` | 200 | **가장 좋은 커피 브랜드는? | GenRank.com** | AI별 답변·인용(claude: homegrounds.co·foodnetwork.com…, GPT-6: fritz.co.kr·coffeelibre.kr), 순위표 |
| `https://www.genrank.com/ko-kr/e/%EC%8A%A4%ED%83%80%EB%B2%85%EC%8A%A4` | 200 | **스타벅스: GenRank.com 순위** | 최고 카테고리 순위 1위 · 커피 518개 중 · 질문별 랭킹 #1 |
| `https://www.genrank.com/ko-kr/c/products-food-coffee` | 200 | **커피 GenRank.com 순위** | 브랜드 518개 · 질문 8개 · 순위 1위 스타벅스 |

- 나머지 엔티티 링크(e/ 23개)는 모두 위 스타벅스 엔티티 페이지와 같은 규칙(`/ko-kr/e/{entity.slug}`)으로, GenRank.com API v2 응답의 `entities[].slug`를 그대로 URL 인코딩한 값입니다. 질문 링크(`/ko-kr/q/{slug}`)와 카테고리 링크(`/ko-kr/c/{key}`)도 같은 규칙입니다.
- 일반 HTTP 클라이언트는 GenRank.com의 Vercel Bot Mitigation에 막혀 429/403(`mitigated`/`challenge`)을 받지만, 실브라우저(Chrome)에서는 200과 제목이 확인됩니다.

## 5. 링크가 놓인 자리 (화면 구조)

- **판정 메타표**: 질문(GenRank 질문 페이지), 카테고리(GenRank 카테고리 페이지), 브랜드(GenRank 엔티티 페이지)
- **02 체인 · 03 대신 추천된 경쟁사**: 빠진 AI가 부른 상위 경쟁사 이름 → GenRank 엔티티 페이지
- **04 원인 출처 매체**: 인용 원문 URL(대표 페이지 제목과 함께 표기)
- **.md 초안 / .ics 알림**: 질문·카테고리·브랜드 GenRank 링크와 `출처: GenRank.com` 포함
