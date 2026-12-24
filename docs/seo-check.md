# 어젯잔 — 페이지별 제목·설명·canonical·og·JSON-LD 실측

- 측정: 2026-12-24 12:50 KST · 대상 `로컬 Flask(스냅샷)`
- 모든 페이지 서버 렌더링(첫 HTML에 본문·숫자·링크). `X-Robots-Tag: index, follow`.

| 페이지 | 경로 | HTTP | 제목 | 설명 길이 | canonical | og:image | JSON-LD |
|---|---|---|---|---|---|---|---|
| 홈 | `/` | 200 | 어젯잔 — 어제 마신 그 잔, 지금 피에 얼마나 남았나 | AI 추천 술 도수로 재는 혈중알코올·운전 가능 시각 | 233자 | `/` | `home.png` | WebApplication, BreadcrumbList |
| 질문 | `/q/food-spirits-best-highball` | 200 | “하이볼 만들어 마시기 제일 좋은 위스키 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 212자 | `/q/food-spirits-best-highball` | `q-food-spirits-best-highball.png` | BreadcrumbList, QAPage |
| 질문(와인) | `/q/food-wine-best-red-wine` | 200 | “맛있는 레드 와인 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 206자 | `/q/food-wine-best-red-wine` | `q-food-wine-best-red-wine.png` | BreadcrumbList, QAPage |
| 술 | `/drink/suntory-kakubin` | 200 | 산토리 가쿠빈 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 133자 | `/drink/suntory-kakubin` | `d-suntory-kakubin.png` | BreadcrumbList, WebPage |
| 술(맥주) | `/drink/guinness-draught` | 200 | 기네스 드래프트 4.2% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 135자 | `/drink/guinness-draught` | `d-guinness-draught.png` | BreadcrumbList, WebPage |
| 분류 | `/category/products-food-spirits` | 200 | 위스키·증류주 — AI 6곳이 뽑은 술 8개 질문 | 어젯잔 | 99자 | `/category/products-food-spirits` | `cat-products-food-spirits.png` | CollectionPage |
| 분류(맥주) | `/category/products-food-beer` | 200 | 맥주 — AI 6곳이 뽑은 술 7개 질문 | 어젯잔 | 94자 | `/category/products-food-beer` | `cat-products-food-beer.png` | CollectionPage |
| 계산·근거 | `/how` | 200 | 계산 방법과 근거 — Widmark 식·도로교통법 기준 | 어젯잔 | 109자 | `/how` | `how.png` | FAQPage, BreadcrumbList |
| 발견 | `/found` | 200 | AI 6곳의 한 잔을 여섯 잔으로 — 질문 23개 중 12개가 면허취소 0.08% 이상, 1위 122개 중 6개는 술이 아니다 | 어젯잔 | 256자 | `/found` | `found.png` | Article, BreadcrumbList |
| 디자인 노트 | `/design` | 200 | 디자인 노트 — 종이·먹·호박 세 색과 눈금 잔 | 어젯잔 | 133자 | `/design` | `design.png` | WebPage, BreadcrumbList |

## 제목·설명·og 원문 (예: 질문 페이지·술 페이지)

### `/q/food-spirits-best-highball` — 질문
- `<title>` “하이볼 만들어 마시기 제일 좋은 위스키 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔
- `og:title` “하이볼 만들어 마시기 제일 좋은 위스키 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔
- `og:description` GenRank.com 측정 주 2026년 12월 20일 주 · 완료. AI 6곳이 &#x27;하이볼 만들어 마시기 제일 좋은 위스키 추천해 줘&#x27;에 1위로 꼽은 술: 산토리 토키, 조니워커 블랙 라벨, Jim Beam White Label, 산토리 가쿠빈 700ml. 70kg 남성이 한 잔 마시면 몇 %인지 Widmark 식으로 계산했습니다. 출처: GenRank.com
- `og:image` https://brandlens-jeongje0927.vercel.app/og/q-food-spirits-best-highball.png
- `X-Robots-Tag` index, follow

### `/drink/suntory-kakubin` — 술
- `<title>` 산토리 가쿠빈 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔
- `og:title` 산토리 가쿠빈 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔
- `og:description` 산토리 가쿠빈·위스키 30mL·도수 40%. 70kg 남성이 한 잔 마시면 0.020% (면허정지 기준 0.03%). AI 6곳이 이 술을 1위로 꼽은 질문과 원문 근거. 출처: GenRank.com 2026년 12월 20일 주 · 완료.
- `og:image` https://brandlens-jeongje0927.vercel.app/og/d-suntory-kakubin.png
- `X-Robots-Tag` index, follow

### `/found` — 발견
- `<title>` AI 6곳의 한 잔을 여섯 잔으로 — 질문 23개 중 12개가 면허취소 0.08% 이상, 1위 122개 중 6개는 술이 아니다 | 어젯잔
- `og:title` AI 6곳의 한 잔을 여섯 잔으로 — 질문 23개 중 12개가 면허취소 0.08% 이상, 1위 122개 중 6개는 술이 아니다 | 어젯잔
- `og:description` GenRank.com 측정 주 2026년 12월 20일 주 · 완료. 술 질문 23개 × AI 6곳 = 답변 138편에서 6곳이 1위로 꼽은 술을 한 잔씩 다 따르면 도수 표기가 있는 1위만 더해도 23개 질문 중 12개가 0.08%(면허취소) 이상 — 최고는 ‘밀맥주 맛있는 거 추천해 줘’ 0.228%. 1위 엔티티 122개 중 6개는 술이 아니라 위스키잔·안주·밀키트·편의점·술집. ‘운전’ 0편·‘도수’ 44편, 한 잔에 0.03% 이상인 술 14종.
- `og:image` https://brandlens-jeongje0927.vercel.app/og/found.png
- `X-Robots-Tag` index, follow

## 페이지 수 · 사이트맵

- `/sitemap.xml`: HTTP 200 · URL **61개** — 홈 1 · how 1 · found 1 · design 1 · category 3 · q 23 · drink 31
- `/robots.txt`: HTTP 200
```
User-agent: *
Allow: /

Sitemap: https://brandlens-jeongje0927.vercel.app/sitemap.xml
```

- og 그림: 페이지별 PNG 61장 (`public/og/` · home·how·found·design·분류 3·질문 23·술 31). 페이지마다 `og:image` 절대 주소·`og:image:width=1200`·`og:image:height=630`.
- JSON-LD: 홈 WebApplication + BreadcrumbList · 질문 QAPage + BreadcrumbList · 술 BreadcrumbList · 분류 CollectionPage · /how FAQPage + BreadcrumbList · /found Article + BreadcrumbList · /design WebPage + BreadcrumbList.

## 전수 점검 — 사이트맵 URL 61개 하나하나

| 점검 | 결과 |
|---|---|
| HTTP 200 | 61/61 |
| 페이지마다 다른 `<title>` | 서로 다른 제목 **61/61** |
| 페이지마다 다른 meta description | 서로 다른 설명 **61/61** (10~300자 61/61) |
| 페이지마다 자기 주소 canonical | 61/61 |
| 페이지마다 다른 og:image | 서로 다른 그림 **61/61** · PNG 파일 존재 61/61 |
| `X-Robots-Tag: index, follow` | 61/61 |

| 경로 | 제목 | 설명 | og:image |
|---|---|---|---|
| `/` | 어젯잔 — 어제 마신 그 잔, 지금 피에 얼마나 남았나 | AI 추천 술 도수로 재는 혈중알코올·운전 가능 시각 | 233자 | `home.png` |
| `/how` | 계산 방법과 근거 — Widmark 식·도로교통법 기준 | 어젯잔 | 109자 | `how.png` |
| `/found` | AI 6곳의 한 잔을 여섯 잔으로 — 질문 23개 중 12개가 면허취소 0.08% 이상, 1위 122개 중 6개는 술이 아니다 | 어젯잔 | 256자 | `found.png` |
| `/design` | 디자인 노트 — 종이·먹·호박 세 색과 눈금 잔 | 어젯잔 | 133자 | `design.png` |
| `/category/products-food-spirits` | 위스키·증류주 — AI 6곳이 뽑은 술 8개 질문 | 어젯잔 | 99자 | `cat-products-food-spirits.png` |
| `/category/products-food-beer` | 맥주 — AI 6곳이 뽑은 술 7개 질문 | 어젯잔 | 94자 | `cat-products-food-beer.png` |
| `/category/products-food-wine` | 와인 — AI 6곳이 뽑은 술 8개 질문 | 어젯잔 | 94자 | `cat-products-food-wine.png` |
| `/q/food-spirits-best-bourbon` | “맛있는 버번 위스키 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 211자 | `q-food-spirits-best-bourbon.png` |
| `/q/food-spirits-best-gift` | “선물용으로 좋은 위스키 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 221자 | `q-food-spirits-best-gift.png` |
| `/q/food-spirits-best-highball` | “하이볼 만들어 마시기 제일 좋은 위스키 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 212자 | `q-food-spirits-best-highball.png` |
| `/q/food-spirits-best-single-malt-2` | “피트 향 강한 위스키 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 174자 | `q-food-spirits-best-single-malt-2.png` |
| `/q/food-spirits-transactional-gift` | “면세점에서 꼭 사 와야 하는 인기 위스키 뭐 있어?” — AI 6곳의 선택과 도수 | 어젯잔 | 215자 | `q-food-spirits-transactional-gift.png` |
| `/q/whiskeys-beginners-ko` | “위스키 입문자에게 좋은 위스키는?” — AI 6곳의 선택과 도수 | 어젯잔 | 194자 | `q-whiskeys-beginners-ko.png` |
| `/q/whiskeys-offer-value-money-ko` | “가성비 좋은 위스키는?” — AI 6곳의 선택과 도수 | 어젯잔 | 225자 | `q-whiskeys-offer-value-money-ko.png` |
| `/q/food-spirits-best-soju` | “증류식 소주 맛있는 거 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 191자 | `q-food-spirits-best-soju.png` |
| `/q/beers-offer-value-money-ko` | “가성비 좋은 맥주는?” — AI 6곳의 선택과 도수 | 어젯잔 | 161자 | `q-beers-offer-value-money-ko.png` |
| `/q/food-beer-best-convenience-store-beer` | “편의점에서 살 수 있는 맛있는 수입 맥주 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 183자 | `q-food-beer-best-convenience-store-beer.png` |
| `/q/food-beer-best-dark-beer` | “흑맥주 맛있는 거 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 178자 | `q-food-beer-best-dark-beer.png` |
| `/q/food-beer-best-general` | “요즘 인기 있는 맥주 순위 알려줘” — AI 6곳의 선택과 도수 | 어젯잔 | 210자 | `q-food-beer-best-general.png` |
| `/q/food-beer-best-general-2` | “수제맥주 브랜드 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 189자 | `q-food-beer-best-general-2.png` |
| `/q/food-beer-best-lager` | “깔끔한 라거 맥주 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 172자 | `q-food-beer-best-lager.png` |
| `/q/food-beer-best-wheat-beer` | “밀맥주 맛있는 거 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 155자 | `q-food-beer-best-wheat-beer.png` |
| `/q/budget-friendly-wines-ko` | “가성비 좋은 와인은?” — AI 6곳의 선택과 도수 | 어젯잔 | 214자 | `q-budget-friendly-wines-ko.png` |
| `/q/food-wine-best-general` | “편의점에서 사기 좋은 와인 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 227자 | `q-food-wine-best-general.png` |
| `/q/food-wine-best-red-wine` | “맛있는 레드 와인 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 206자 | `q-food-wine-best-red-wine.png` |
| `/q/food-wine-best-sparkling-wine` | “파티나 모임할 때 마시기 좋은 스파클링 와인 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 231자 | `q-food-wine-best-sparkling-wine.png` |
| `/q/food-wine-best-white-wine` | “화이트 와인 맛있는 거 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 209자 | `q-food-wine-best-white-wine.png` |
| `/q/food-wine-best-wine-gift` | “부모님 선물용 와인 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 196자 | `q-food-wine-best-wine-gift.png` |
| `/q/food-wine-best-wine-pairing-2` | “스테이크에 어울리는 레드 와인 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 208자 | `q-food-wine-best-wine-pairing-2.png` |
| `/q/wines-beginners-ko` | “와인 입문자에게 좋은 와인은?” — AI 6곳의 선택과 도수 | 어젯잔 | 199자 | `q-wines-beginners-ko.png` |
| `/drink/guinness-draught` | 기네스 드래프트 4.2% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 135자 | `d-guinness-draught.png` |
| `/drink/asahi-super-dry` | 아사히 슈퍼 드라이 5% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 135자 | `d-asahi-super-dry.png` |
| `/drink/cass-fresh` | 카스 프레시 4.5% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 133자 | `d-cass-fresh.png` |
| `/drink/paulaner-weissbier` | 파울라너 바이스비어 5.5% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 137자 | `d-paulaner-weissbier.png` |
| `/drink/hwayo-25` | 화요 25 25% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 130자 | `d-hwayo-25.png` |
| `/drink/johnnie-black` | 조니워커 블랙 라벨 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 136자 | `d-johnnie-black.png` |
| `/drink/glenfiddich-12` | 글렌피딕 12년 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 134자 | `d-glenfiddich-12.png` |
| `/drink/suntory-kakubin` | 산토리 가쿠빈 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 133자 | `d-suntory-kakubin.png` |
| `/drink/ardbeg-10` | 아드벡 10년 46% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 133자 | `d-ardbeg-10.png` |
| `/drink/montes-classic-cs` | 몬테스 클래식 카베르네 소비뇽 14% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 142자 | `d-montes-classic-cs.png` |
| `/drink/balvenie-doublewood-12` | 발베니 더블우드 12년 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 138자 | `d-balvenie-doublewood-12.png` |
| `/drink/wild-turkey-101` | 와일드터키 101 50.5% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 137자 | `d-wild-turkey-101.png` |
| `/drink/makers-mark` | 메이커스 마크 45% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 133자 | `d-makers-mark.png` |
| `/drink/casillero-del-diablo-cs` | 까시에로 디아블로 카베르네 소비뇽 13.5% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 146자 | `d-casillero-del-diablo-cs.png` |
| `/drink/laphroaig-10` | 라프로익 10년 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 134자 | `d-laphroaig-10.png` |
| `/drink/buffalo-trace` | 버팔로 트레이스 45% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 134자 | `d-buffalo-trace.png` |
| `/drink/montes-alpha-cs` | 몬테스 알파 카베르네 소비뇽 14.5% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 143자 | `d-montes-alpha-cs.png` |
| `/drink/corona-extra` | 코로나 엑스트라 4.5% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 135자 | `d-corona-extra.png` |
| `/drink/terra` | 테라 4.6% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 129자 | `d-terra.png` |
| `/drink/glenmorangie-10` | 글렌모렌지 오리지널 10년 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 140자 | `d-glenmorangie-10.png` |
| `/drink/ballantines-finest` | 발렌타인 파이니스트 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 136자 | `d-ballantines-finest.png` |
| `/drink/heineken` | 하이네켄 5% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 129자 | `d-heineken.png` |
| `/drink/jim-beam-white` | 짐빔 화이트 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 132자 | `d-jim-beam-white.png` |
| `/drink/talisker-10` | 탈리스커 10년 45.8% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 136자 | `d-talisker-10.png` |
| `/drink/tsingtao` | 칭따오 4.7% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 130자 | `d-tsingtao.png` |
| `/drink/johnnie-blue` | 조니워커 블루 라벨 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 136자 | `d-johnnie-blue.png` |
| `/drink/blue-moon` | 블루문 5.4% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 130자 | `d-blue-moon.png` |
| `/drink/chivas-12` | 치바스 리갈 12년 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 136자 | `d-chivas-12.png` |
| `/drink/pilsner-urquell` | 필스너 우르켈 4.4% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 134자 | `d-pilsner-urquell.png` |
| `/drink/michelob-ultra` | 미켈롭 울트라 4.2% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 134자 | `d-michelob-ultra.png` |
| `/drink/suntory-toki` | 산토리 토키 43% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 132자 | `d-suntory-toki.png` |