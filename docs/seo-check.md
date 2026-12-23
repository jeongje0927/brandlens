# 어젯잔 — 페이지별 제목·설명·canonical·og·JSON-LD 실측

- 측정: 2026-12-23 14:34 KST · 대상 `로컬 Flask(스냅샷)`
- 모든 페이지 서버 렌더링(첫 HTML에 본문·숫자·링크). `X-Robots-Tag: index, follow`.

| 페이지 | 경로 | HTTP | 제목 | 설명 길이 | canonical | og:image | JSON-LD |
|---|---|---|---|---|---|---|---|
| 홈 | `/` | 200 | 어젯잔 — AI 6곳이 짠 그대로 마시면? 어제 마신 그 잔, 지금 피에 얼마나 남았나 | AI 6곳 추천 술로 재는 아침 | 235자 | `/` | `home.png` | WebApplication, BreadcrumbList |
| 질문 | `/q/food-spirits-best-highball` | 200 | “하이볼 만들어 마시기 제일 좋은 위스키 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 212자 | `/q/food-spirits-best-highball` | `q-food-spirits-best-highball.png` | BreadcrumbList, QAPage |
| 질문(와인) | `/q/food-wine-best-red-wine` | 200 | “맛있는 레드 와인 추천해 줘” — AI 6곳의 선택과 도수 | 어젯잔 | 206자 | `/q/food-wine-best-red-wine` | `q-food-wine-best-red-wine.png` | BreadcrumbList, QAPage |
| 술 | `/drink/suntory-kakubin` | 200 | 산토리 가쿠빈 40% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 133자 | `/drink/suntory-kakubin` | `d-suntory-kakubin.png` | BreadcrumbList, WebPage |
| 술(맥주) | `/drink/guinness-draught` | 200 | 기네스 드래프트 4.2% — 한 잔이면 혈중알코올 몇 % | 어젯잔 | 135자 | `/drink/guinness-draught` | `d-guinness-draught.png` | BreadcrumbList, WebPage |
| 분류 | `/category/products-food-spirits` | 200 | 위스키·증류주 — AI 6곳이 뽑은 술 8개 질문 | 어젯잔 | 99자 | `/category/products-food-spirits` | `home.png` | CollectionPage |
| 분류(맥주) | `/category/products-food-beer` | 200 | 맥주 — AI 6곳이 뽑은 술 7개 질문 | 어젯잔 | 94자 | `/category/products-food-beer` | `home.png` | CollectionPage |
| 계산·근거 | `/how` | 200 | 계산 방법과 근거 — Widmark 식·도로교통법 기준 | 어젯잔 | 109자 | `/how` | `how.png` | FAQPage, BreadcrumbList |
| 발견 | `/found` | 200 | AI 6곳의 한 잔을 여섯 잔으로 — 질문 23개 중 12개가 면허취소 0.08% 이상, 1위 122개 중 6개는 술이 아니다 | 어젯잔 | 256자 | `/found` | `home.png` | Article, BreadcrumbList |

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
- `og:image` https://brandlens-jeongje0927.vercel.app/og/home.png
- `X-Robots-Tag` index, follow

## 페이지 수 · 사이트맵

- `/sitemap.xml`: HTTP 200 · URL **60개** — 홈 1 · how 1 · found 1 · category 3 · q 23 · drink 31
- `/robots.txt`: HTTP 200
```
User-agent: *
Allow: /

Sitemap: https://brandlens-jeongje0927.vercel.app/sitemap.xml
```

- og 그림: 페이지별 PNG 56장 (`public/og/` · home·how·질문 23·술 31). 페이지마다 `og:image` 절대 주소·`og:image:width=1200`·`og:image:height=630`.
- JSON-LD: 홈 WebApplication + BreadcrumbList · 질문 QAPage + BreadcrumbList · 술 BreadcrumbList · 분류 CollectionPage · /how FAQPage + BreadcrumbList · /found Article + BreadcrumbList.