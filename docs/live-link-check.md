# 어젯잔 — 배포 라이브 HTML GenRank.com 링크 검사 (live-link-check)

- 실행: 2026-12-29 16:31 KST · 대상 `https://brandlens-jeongje0927.vercel.app` · JS 실행 없이 **첫 HTML 원문**만 읽음
- 명령: `python3 tools/live_link_check.py --base https://brandlens-jeongje0927.vercel.app`
- GenRank 공개 페이지 링크 고유 **35개** (질문 `/ko-kr/q/` · 브랜드 `/ko-kr/e/` · 카테고리 `/ko-kr/c/` · `/ko-kr/sources`)

## 페이지별 첫 HTML `<a href="https://www.genrank.com/…">`

| 경로 | 페이지 | HTTP | 바이트 | GenRank 앵커 | 고유 | q | c | e | 형식 밖 | 측정 주 |
|---|---|---|---|---|---|---|---|---|---|---|
| `/` | 홈 | 200 | 144,748 | **98** | 32 | 39 | 29 | 14 | 0 | ✓ |
| `/found` | 데이터에서 찾은 것 | 200 | 73,833 | **98** | 32 | 58 | 24 | 3 | 0 | ✓ |
| `/q/food-spirits-best-highball` | 질문 | 200 | 44,291 | **16** | 7 | 5 | 2 | 6 | 0 | ✓ |
| `/drink/suntory-kakubin` | 술 | 200 | 41,241 | **13** | 5 | 8 | 0 | 2 | 0 | ✓ |
| `/category/products-food-spirits` | 분류 | 200 | 39,686 | **13** | 11 | 8 | 2 | 0 | 0 | ✓ |
| `/how` | 계산·근거 | 200 | 46,617 | **9** | 5 | 0 | 3 | 0 | 0 | ✓ |
| `/design` | 디자인 노트 | 200 | 62,671 | **2** | 2 | 0 | 0 | 0 | 0 | ✓ |

## 고유 GenRank 링크

- <https://www.genrank.com>
- <https://www.genrank.com/data/api>
- <https://www.genrank.com/ko-kr/c/products-food-beer>
- <https://www.genrank.com/ko-kr/c/products-food-spirits>
- <https://www.genrank.com/ko-kr/c/products-food-wine>
- <https://www.genrank.com/ko-kr/e/%EA%B8%80%EB%A0%8C%EC%BA%90%EB%9F%B0-%EA%B8%80%EB%9E%98%EC%8A%A4-%ED%8A%B8%EC%9C%88%EC%84%B8%ED%8A%B8>
- <https://www.genrank.com/ko-kr/e/%EC%82%B0%ED%86%A0%EB%A6%AC-%EA%B0%80%EC%BF%A0%EB%B9%88>
- <https://www.genrank.com/ko-kr/e/%EC%98%A4%EC%85%98-b00411-%EC%82%B0%EB%A7%88%EB%A6%AC%EB%85%B8-%EC%96%B8%EB%8D%94%EB%9D%BD%EC%9E%94-%EC%96%91%EC%A3%BC%EC%9E%94-11oz-290ml>
- <https://www.genrank.com/ko-kr/e/%EC%A1%B0%EB%8B%88%EC%9B%8C%EC%BB%A4-%EB%B8%94%EB%9E%99-%EB%9D%BC%EB%B2%A8>
- <https://www.genrank.com/ko-kr/e/%ED%8E%98%EC%9D%B4%EB%A8%B8%EC%8A%A4-%EA%B7%B8%EB%9D%BC%EC%9A%B0%EC%8A%A4>
- <https://www.genrank.com/ko-kr/e/cu>
- <https://www.genrank.com/ko-kr/q/beers-offer-value-money-ko>
- <https://www.genrank.com/ko-kr/q/budget-friendly-wines-ko>
- <https://www.genrank.com/ko-kr/q/food-beer-best-convenience-store-beer>
- <https://www.genrank.com/ko-kr/q/food-beer-best-dark-beer>
- <https://www.genrank.com/ko-kr/q/food-beer-best-general>
- <https://www.genrank.com/ko-kr/q/food-beer-best-general-2>
- <https://www.genrank.com/ko-kr/q/food-beer-best-lager>
- <https://www.genrank.com/ko-kr/q/food-beer-best-wheat-beer>
- <https://www.genrank.com/ko-kr/q/food-spirits-best-bourbon>
- <https://www.genrank.com/ko-kr/q/food-spirits-best-gift>
- <https://www.genrank.com/ko-kr/q/food-spirits-best-highball>
- <https://www.genrank.com/ko-kr/q/food-spirits-best-single-malt-2>
- <https://www.genrank.com/ko-kr/q/food-spirits-best-soju>
- <https://www.genrank.com/ko-kr/q/food-spirits-transactional-gift>
- <https://www.genrank.com/ko-kr/q/food-wine-best-general>
- <https://www.genrank.com/ko-kr/q/food-wine-best-red-wine>
- <https://www.genrank.com/ko-kr/q/food-wine-best-sparkling-wine>
- <https://www.genrank.com/ko-kr/q/food-wine-best-white-wine>
- <https://www.genrank.com/ko-kr/q/food-wine-best-wine-gift>
- <https://www.genrank.com/ko-kr/q/food-wine-best-wine-pairing-2>
- <https://www.genrank.com/ko-kr/q/whiskeys-beginners-ko>
- <https://www.genrank.com/ko-kr/q/whiskeys-offer-value-money-ko>
- <https://www.genrank.com/ko-kr/q/wines-beginners-ko>
- <https://www.genrank.com/ko-kr/sources>

## 대표 링크 실제 요청

| 종류 | URL | HTTP |
|---|---|---|
| 카테고리 | <https://www.genrank.com/ko-kr/c/products-food-beer> | 429 |
| 브랜드 | <https://www.genrank.com/ko-kr/e/%EA%B8%80%EB%A0%8C%EC%BA%90%EB%9F%B0-%EA%B8%80%EB%9E%98%EC%8A%A4-%ED%8A%B8%EC%9C%88%EC%84%B8%ED%8A%B8> | 429 |
| 질문 | <https://www.genrank.com/ko-kr/q/beers-offer-value-money-ko> | 429 |
| 출처 통계 | <https://www.genrank.com/ko-kr/sources> | 429 |

> `www.genrank.com` 은 Vercel 봇 완화(Vercel Security Checkpoint) 뒤에 있어 데이터센터 IP 의 일반 HTTP 클라이언트에는
> **429 보안 챌린지**가 돌아올 수 있습니다. 위 표에 200 이 찍힌 링크는 서버가 공개 페이지를 그대로 돌려준 것이고,
> 429·403 인 링크도 브라우저(사람)에서는 정상 열립니다 — 2026-12-29 브라우저·크롤러로 `/ko-kr/q/food-spirits-best-highball`,
> `/ko-kr/e/산토리-가쿠빈`, `/ko-kr/c/products-food-spirits` 가 HTTP 200 · 제목·순위가 API 응답과 일치함을 확인했습니다.
