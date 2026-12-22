# 왜 우리만 빠졌지? — AI 답변 역추적기

![왜 우리만 빠졌지? — 1440×900 첫 화면: 판정 "AI 6곳 중 2곳이 스타벅스를 뺐습니다" → 6개 AI 서비스 포함/누락 스탬프 → 원인 추적 체인 시작](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_home.png)

![원인 추적 체인 — 01 질문 → 02 빠진 AI(원답 발췌) → 03 대신 추천된 경쟁사 → 04 원인 출처 매체 → 05 도메인 diff](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_chain.png)

![투고 가이드 & 초안 — 빠진 AI별 원인 매체 유형(목록·랭킹 리뷰 / 경쟁 브랜드 공식 사이트)에 맞춘 제목 3안·3단락·근거 인용 문장·체크리스트](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_briefs.png)

![다시 찾아올 이유 — 매주 월요일 09:00 재역추적 .ics · 이 사건 저장(localStorage) · 공유 링크 복사 · 이 질문의 다른 브랜드(GenRank.com 링크)](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_revisit.png)

![휴대폰 390×844 — 첫 화면](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_mobile.png)

![휴대폰 390×844 — 투고 초안](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_mobile_briefs.png)

![방법론 (/how) — 읽는 API 경로·계산 규칙·한계](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_how.png)

![카테고리 (/category/products-food-coffee) — 질문 8개 × 브랜드 개별 주소](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_category.png)

> **출처: GenRank.com** — 모든 AI 검색 지수·언급·인용 데이터는 [GenRank.com](https://www.genrank.com) **API v2**(`https://www.genrank.com/api/v2`)에서 제공됩니다.
> 「GenRank 개발·영상 공모전 2027」 개발 트랙 출품작 (참가 번호 0158) · 체험: **https://brandlens-jeongje0927.vercel.app** · 소스: https://github.com/jeongje0927/brandlens · 시연: https://youtu.be/bitCkBDvw74
> 화면 디자인 명세(색·글꼴·배치·실측): **[DESIGN.md](DESIGN.md)** · GenRank.com 개별 링크 검증: **[link_check_report.md](link_check_report.md)**

**매주 월요일 오전 9시, 주간 PR 회의 직전 15분.** AI 답변에서 우리 브랜드가 빠진 걸 처음 발견한 **1인·소규모 브랜드 담당자**가 “이번 주 어디에 무슨 글을 써야 다시 들어가지?”를 정할 때 여는 화면입니다.
질문 하나 × 브랜드 하나를 고르면 GenRank.com API v2의 **AI 6개 서비스별 원답(엔티티·인용·응답 텍스트)**을 역으로 따라가
**AI 6곳 중 몇 곳이 우리를 뺐는지 → 대신 1위로 부른 경쟁사 → 그 AI만 인용한 원인 출처 매체 → 우리가 없는 자리(도메인 diff) → 어디에 어떤 글을 올려야 다시 들어가는지(투고 가이드·초안)**까지 한 화면에서 보여주고, 바로 **복사·`.md` 내려받기**로 이어집니다.

- **첫 화면이 곧 결과입니다.** 서버 렌더 첫 HTML에 판정·6개 AI 스탬프·체인 01~04가 들어 있어 JS 없이도 `curl`로 읽힙니다. 기본 사건은 **스타벅스 × “가장 좋은 커피 브랜드는?” (2026-12-20 주)** — “AI 6곳 중 2곳이 스타벅스를 뺐습니다. 전주 5/6→4/6, Claude Haiku 5.5 7위→누락·GPT-6 Luna 2위→누락·Naver AI Tab 1위 진입”.
- **항목별 개별 주소** — 질문 `/q/{질문}`, 질문×브랜드 `/q/{질문}/{브랜드}`, 브랜드 `/brand/{브랜드}`, 카테고리 `/category/{key}`, 방법론 `/how`, 쿼리 `/?brand=…&q=…`도 같은 화면. 모두 canonical·sitemap·JSON-LD를 갖습니다.
- **다시 찾아올 이유** — 매주 월요일 09:00 재역추적 `.ics`(RRULE+VALARM), 사건 저장(localStorage), 공유 링크 복사, 주간 변화(전주 대비 새로 빠진 AI·새로 들어온 AI·순위 이동).

---

## 0. 한 화면 요약 (텍스트 와이어프레임 — 1440×900 실측)

```
┌─ 마스트헤드 0~61px: [마크] 왜 우리만 빠졌지? / AI 답변 역추적기 · 역추적기·방법론·투고 초안 · 측정 주 2026.12.20·완료 · ■ 출처: GenRank.com ┐
├─ ① 사건 바 61~179px: CASE FILE 0158 · 2026.12.20 · coffee-brands-ko   [브랜드: 스타벅스] × [질문: 가장 좋은 커피 브랜드는? ▾] [역추적 →] │
│     이번 주 주목할 사건: 스타벅스×드립백(3곳 누락) · 블루보틀×커피 브랜드(3곳 누락) · 테라로사×드립백(2곳 누락) · 메가커피×커피 브랜드(2곳 누락)  │
├─ 02 판정 179~602px: [판정] 측정 주 2026년 12월 20일 주 · 완료 · 전주 5/6 → 이번 주 4/6 [Claude Haiku 5.5 7위→누락] [GPT-6 Luna 2위→누락] [Naver AI Tab 1위 진입] │
│     # AI 6곳 중 2곳이 스타벅스를 뺐습니다.          │ 메타표: 질문↗ · 카테고리 커피 1위/518 ↗ · 브랜드 스타벅스 ↗ · 근거 API GET /questions/results?slugs=coffee-brands-ko&language=ko · 출처: GenRank.com · API v2 │
│     대신 1위로 부른 브랜드: Claude Haiku 5.5 → La Colombe · GPT-6 Luna → 프릳츠 │                                             │
│     우리를 뺀 2곳의 인용 11건 중 한국어 도메인 2건, 해외 도메인 9건 — 가장 큰 원인 매체 ‘목록·랭킹 리뷰 매체’ 8곳 │                                             │
│     [쓰는 사람] AI 답변에서 우리 브랜드가 빠진 걸 발견한 1인·소규모 브랜드 담당자 [여는 순간] 매주 월요일 09:00 주간 회의 직전 15분 [하는 일] 빠진 AI·원인 매체 확인 → 투고 초안 복사 │
│     [질문 페이지 ↗] [카테고리 '커피' ↗] GenRank.com에서 보기 ↗ │                                             │
├─ 01 · 6개 AI 서비스 스탬프 602~850px (6열): [누락 Claude Haiku 5.5 · 대신 1위 La Colombe] [포함 Gemini 3.5 Flash-Lite · 우리 1위] [누락 GPT-6 Luna · 대신 1위 프릳츠] [포함 Google AI Overviews · 우리 1위] [포함 Naver AI Tab · 우리 1위] [포함 Naver AI Briefing · 우리 5위] │
├─ 02 · 원인 추적 체인 850~2510px (5단계, 1px 세로선 연결) │
│     01 질문 “가장 좋은 커피 브랜드는?” · GenRank.com 질문/카테고리 링크 · GET /questions/results?slugs=coffee-brands-ko&language=ko │
│     02 빠진 AI — 2곳: Claude 원답 발췌 + 단서(“주로 미국 시장 기준이라…”) · GPT-6 원답 발췌(“하나만 고르라면 프릳츠…”)          │
│     03 대신 추천된 경쟁사: Claude → 1위 La Colombe · 4위 Peet’s Coffee · 7위 Onyx Coffee Lab / GPT-6 → 1위 프릳츠 · 2위 커피리브레 (GenRank 엔티티 링크) │
│     04 원인 출처 매체: Claude — 목록·랭킹 리뷰 8곳 + 백과 1곳 (homegrounds.co, foodnetwork.com, ringly.io, en.wikipedia.org … 한국어 0건) / GPT-6 — 경쟁 브랜드 공식 사이트 2곳 (fritz.co.kr, coffeelibre.kr) │
│     05 우리가 없는 자리: 우리를 뺀 AI만 인용 11개 도메인 ↔ 우리를 넣은 AI만 인용 10개 도메인 · 겹치는 도메인 0개 (인용 11건 ↔ 20건) │
├─ 03 · 다시 들어가려면 — 투고 가이드 & 초안 2510~3771px: 브리프 A(Claude·목록형 리뷰 매체) / 브리프 B(GPT-6·공식 사이트) — 어디에 어떤 글을(3단계) · 형식 · 제목 3안 · 3단락 초안 · 근거 인용 문장 · 체크리스트 5 · [이 초안 복사] · [전체 초안 .md 내려받기] · [전체 초안 복사] │
├─ 04 · 다시 찾아올 이유 3771~4015px: 매주 월 09:00 재역추적 .ics · 이 사건 저장 · 공유 링크 복사 · 저장한 사건 목록 │
└─ 05 · 이 질문에서 다른 브랜드는? 4015~4367px: 8개 브랜드 카드(6곳 중 N곳 누락·최고 순위·GenRank.com 링크) → 누르면 /q/{질문}/{브랜드}로 바로 역추적 · 푸터 4367~4551px
```

- 실측(2026-12-22, 로컬 Playwright 1440×900): `scrollWidth = clientWidth = 1440`(가로 넘침 0), 콘솔 오류 0, 문서 높이 **4,551px**, `a[href^="https://www.genrank.com/"]` 21개(질문 4·카테고리 2·엔티티 15). 첫 화면(0–900px)에 ①②③과 01 섹션 머리까지 노출(스탬프 하단 850px).

### 휴대폰 390×844 화면 (텍스트 와이어프레임 — 실측)

```
0~57    마스트헤드(내비 숨김 · 출처 배지 유지)
57~439  사건 바: 브랜드 [스타벅스] / 질문 [가장 좋은 커피 브랜드는? ▾] / [역추적 →] 각각 100% 폭 세로 배치 · 주목할 사건 칩 4개 줄바꿈
439~1032 판정: [판정] 측정 주 … 완료 · 전주 5/6→4/6 칩 2줄 · "AI 6곳 중 / 2곳이 스타벅스를 뺐습니다." 2줄(557~637) · 대신 1위 · 원인 한 줄 · 쓰는 사람/여는 순간/하는 일 3줄 · 버튼 3개
1032~1600 스탬프 2열×3행 (Claude·Gemini / GPT-6·Google AIO / Naver AI Tab·Briefing)
1600~4678 원인 추적 체인 5단계 (번호 상자 32px·세로선 left 16px · 02 빠진 AI 카드 1열 · 03 경쟁사 1행씩 · 04 원인 매체 도메인 줄바꿈 · 05 diff 1열)
4678~8130 투고 가이드 & 초안 (브리프 1열, 폭 358px · 제목 3안·3단락·근거 인용·체크리스트)
8130~8732 다시 찾아올 이유 (카드 1열 · 버튼 100% 폭)
8732~9799 이 질문에서 다른 브랜드는? (2열 카드 → ≤420px 1열)
9799~10239 푸터
```

- 390×844 실측: `scrollWidth = clientWidth = 390`(가로 넘침 0), 높이 10,239px, 콘솔 오류 0. `/category/products-food-coffee` 390=390(높이 1,776px), `/how` 390=390(높이 2,145px).

---

## 1. 실행 방법 (빠른 시작)과 GenRank.com API v2 경로 (5개)

```bash
cd work_genrank_app
python3 -m pip install -r requirements.txt        # Flask, requests, gunicorn
export GENRANK_API_KEY="여기에_본인_키"             # 서버 환경변수 전용 — 저장소·화면에는 키 값 없음
python3 app.py                                    # → http://127.0.0.1:8000
curl -s "http://127.0.0.1:8000/q/coffee-brands-ko/스타벅스" | head -c 400   # SSR 첫 HTML에 판정·스탬프·체인
```

### GenRank.com API v2 경로 (이 앱이 호출하는 전부)

| # | 호출 (Base: `https://www.genrank.com/api/v2`) | 쓰는 곳 | 응답에서 쓰는 값 |
|---|---|---|---|
| 1 | `GET /questions/results?slugs=coffee-brands-ko,food-coffee-best-capsule-coffee,…&language=ko` | 이번 주 AI 6개 서비스별 원답(활성 질문 8개 일괄, 1질문=1건) | `responses[].entities`(포함/누락·순위) · `responses[].citations`(도메인·URL·제목·type) · `responses[].response_text`(발췌) · `models[]` |
| 2 | `GET /questions/{slug}/results?language=ko&week=2026-12-13` | 전주 원답 — 주간 변화(새로 빠진 AI·새로 들어온 AI·순위 이동) | 전주 `entities`·`rank` |
| 3 | `GET /categories/products-food-coffee/questions?language=ko&limit=100` | 질문 목록(활성 8개) | `questions[].slug`·`text`·`status` |
| 4 | `GET /categories/products-food-coffee/rankings?language=ko&limit=100` | 카테고리 순위 문맥(“1위 / 518개 브랜드”) | `rankings[].rank`·`total` |
| 5 | `GET /categories/{key}?language=ko` · `GET /runs?language=ko&weeks=8` | 카테고리 이름 · 최신 완료 측정 주 | `category.name_ko` · `runs[].week_start`·`status` |

- **Vercel 배포**: `main` push → `vercel.json` rewrite(`/api/:ep` → `/api/index.py?__ep=:ep`, `/q/:slug/:brand`·`/q/:slug`·`/brand/:brand`·`/category/:key`·`/how`·`/` → `?__page=…`) → `api/index.py`가 루트 `app.py`의 Flask `app` 노출, `public/` 정적 파일(`styles.css`·`app.js`·`og.png`)은 Vercel 파일시스템이 먼저 서빙. 환경변수 `GENRANK_API_KEY`만 설정(`.env.example` 참고, 값 비어 있음).
- **요구 사항**: Python 3.10+, `requirements.txt`. DB·빌드 도구·외부 JS/CSS 라이브러리 0.
- **로컬 확인 포인트**: `/` · `/q/coffee-brands-ko` · `/q/coffee-brands-ko/스타벅스` · `/q/coffee-brands-ko/블루보틀` · `/q/food-coffee-best-drip-bag/스타벅스` · `/brand/모모스커피` · `/category/products-food-coffee` · `/how` · `/?brand=스타벅스&q=coffee-brands-ko` · `/api/trace?brand=스타벅스&q=coffee-brands-ko` · `…&format=md` · `…&render=1` · `/api/trace.ics?brand=스타벅스&q=coffee-brands-ko` · `/api/health` · `/robots.txt` · `/sitemap.xml` · `/og.png`.
- **스냅샷 폴백만으로 로컬 확인**: `GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=dummy GENRANK_TIMEOUT=1 python3 app.py` → 전 경로 200 (`snapshot_data.py` 13키, 측정 주 2026-12-20).
- **스냅샷 갱신**: `GENRANK_API_KEY=… python3 tools/build_snapshot.py` (2.15초 pacing, 429 20초 재시도).
- **API 키**: `genrank_api.py`의 `genrank_get()` 한 곳에서 `os.environ["GENRANK_API_KEY"]`만 읽습니다. 코드·저장소·HTML·JS·`vercel.json`·`snapshot_data.py`에 키 원문 없음(`grk_` 0건). `/api/health`는 키 존재 여부 boolean만 반환. ETag+TTL(1800s) 캐시, 304 재사용, 429/5xx/연결 실패는 만료 캐시·스냅샷으로 저하, Vercel CDN `Cache-Control: public, max-age=0, s-maxage=1800, stale-while-revalidate=86400`.

---

## 2. 사건 계산 — `trace_engine.py` (`compute_case`)

입력 `(brand, q)`(브랜드가 비면 그 질문에서 가장 많이 언급된 엔티티 자동 선택) → 출력은 판정·모델 6행·원인 그룹·도메인 diff·전주 비교·카테고리 순위·링크입니다.

1. **포함/누락** — 이번 주 응답 `responses[].entities`에 우리 브랜드 엔티티(이름/슬러그 정규화 일치 → 부분 일치)가 있으면 포함(`rank`), 없으면 누락. 응답에 브랜드 이름이 보여도 엔티티에 없으면 `text_mention`으로만 표시합니다.
2. **대신 추천된 경쟁사** — 빠진 서비스 응답의 `entities`를 `rank` 순 상위 3개(엔티티 이름 → GenRank.com `/ko-kr/e/{slug}` 링크).
3. **원인 출처 매체** — 빠진 서비스의 `citations` 중 **우리를 넣은 서비스가 한 번도 인용하지 않은 도메인**. 매체 유형은 인용 제목·도메인·`type` 휴리스틱(`classify_media`): `listicle`(목록·랭킹 리뷰), `brand`(경쟁 브랜드 공식 사이트 — 상위 경쟁사 이름이 인용 제목·도메인에 있는 경우), `blog`, `community`, `news`, `video`, `shopping`, `wiki`, `portal`, `reference`, `other`.
4. **우리가 없는 자리(도메인 diff)** — `omitted_only`(빠진 AI만 인용) · `included_only`(넣은 AI만 인용) · `shared`(공유). `한국어 도메인`은 `.kr` 계열 + 알려진 한국 도메인 목록(`KR_KNOWN`)의 개수.
5. **주간 변화** — 전주 `/questions/{slug}/results?week=W0`와 서비스별 포함/누락·순위를 비교해 `새로 빠진 AI`(전주 순위→누락) · `새로 들어온 AI` · 순위 이동을 계산.
6. **원답 발췌** — 빠진 AI는 대신 추천한 경쟁사가 나오는 문장(`quote`), 포함된 AI는 우리 브랜드가 나오는 문장, 그리고 “미국 시장·한국 기준” 같은 답변 단서(`caveat`)를 마크다운을 걷어낸 평문에서 뽑습니다.

### 기본 사건 실제 계산값 (2026-12-20 주 · 스타벅스 × “가장 좋은 커피 브랜드는?”)

| AI 서비스 | 제공사 | 판정 | 우리 순위 | 대신 1위 | 인용 | 원인 유형 |
|---|---|---|---|---|---|---|
| Claude Haiku 5.5 | Anthropic | **누락** (전주 7위→누락) | — | La Colombe | 9건 | 목록·랭킹 리뷰 8곳 + 백과 1곳 · 한국어 도메인 0건 |
| Gemini 3.5 Flash-Lite | Google | 포함 | 1위 | — | 4건 | — |
| GPT-6 Luna | OpenAI | **누락** (전주 2위→누락) | — | 프릳츠 | 2건 | 경쟁 브랜드 공식 사이트 2곳 · 한국어 2건 |
| Google AI Overviews | Google | 포함 | 1위 | — | 6건 | — |
| Naver AI Tab | Naver | 포함 (전주 누락→1위 진입) | 1위 | — | 4건 | — |
| Naver AI Briefing | Naver | 포함 (4→5위) | 5위 | — | 6건 | — |

- **판정**: “AI 6곳 중 2곳이 스타벅스를 뺐습니다.” · 전주 5/6 → 4/6 · 카테고리 순위 1위/518개 브랜드.
- **원인 출처 매체**: Claude → `homegrounds.co`, `foodnetwork.com`, `ringly.io`, `en.wikipedia.org`, `adspo.co`, `smarterranking.com`, `globalbrandsmagazine.com`, `myhomeespresso.com`, `raisevegan.com` / GPT-6 Luna → `fritz.co.kr`, `coffeelibre.kr`. 원답 단서: Claude “참고로 이 자료들은 주로 미국 시장 기준이라, 한국에서 구하기 쉬운 제품과는 차이가 있을 수 있습니다.”
- **도메인 diff**: 우리를 뺀 AI만 인용 11개 도메인 ↔ 우리를 넣은 AI만 인용 10개 도메인(`blog.naver.com ×9`, `clien.net ×2`, `fchamall.com ×2`, `thinkfood.co.kr`, `rankmoa.com`, `youtube.com`, `blog.alacartemall.com`, `pluslife100.blogspot.com`, `pickply.com`, `genrank.com`) · **겹치는 도메인 0개** (인용 11건 ↔ 20건).

> ‘원인’은 인용 도메인 겹침에서 읽은 추정이며 GenRank.com 공식 입장이 아닙니다. AI 추천 순위는 품질·판매 순위를 의미하지 않습니다. — `/how`에 계산 규칙과 한계를 그대로 공개합니다.

---

## 3. 투고 가이드·초안 생성기 — `trace_brief.py` (`build_briefs`)

빠진 AI 서비스마다 **원인 매체 유형**(인용 도메인의 지배적 `media_key`)을 고르고 템플릿(`TEMPLATES`: listicle · brand · blog · community · news · video · shopping · wiki + generic)으로 결정적 생성합니다. 외부 AI 호출 없음 — 모든 수치는 사건 계산값으로 채웁니다.

- **어디에 어떤 글을** — 인용된 실제 도메인 이름을 넣은 3단계(① 인용 매체 목록 · ② 한국 시장 팩트시트 · ③ 편집 기준에 맞춘 제안), 형식(예: “영문·국문 제안 메일 250단어 + 1쪽 팩트시트 + GenRank.com 링크 2개”).
- **제목 3안** — 예: “Best Coffee Brands in Korea (2026): 스타벅스 Tops 518 Brands — GenRank.com Data” 등.
- **초안 3단락** — ① GenRank.com 수치·측정 주·카테고리 순위 ② 원인(인용 출처·경쟁사·한국어 도메인 수) ③ 요청과 근거 링크.
- **근거 인용 문장** — “GenRank.com 2026-12-20 주간 측정에서 … (출처: GenRank.com)” 형식으로 그대로 붙일 수 있는 1문장.
- **체크리스트 5** — 매체 담당자 확인 → 팩트시트 → 차별 사실 3개 → 출처 표기(품질·판매 순위로 표현하지 않기) → 2~4주 뒤 재역추적.
- **바로 이어서 하는 동작** — 브리프별 `이 초안 복사`(클립보드) · `전체 초안 .md 내려받기`(=`/api/trace?brand=…&q=…&format=md`, `download` 속성) · `전체 초안 복사` · `/api/trace.ics`(매주 월요일 09:00 `RRULE:FREQ=WEEKLY;BYDAY=MO` + 15분 전 `VALARM`).
- 브리프는 빠진 AI가 4곳 이상이면 화면에 상위 3곳만 표시하고 나머지는 `.md`에 담습니다.

---

## 4. 화면 구조 · 디자인 — `DESIGN.md` · `public/styles.css` · `public/app.js`

- 편집실 팩트체크/수사 파일 톤: 종이 `#FAFAF7` · 잉크 `#18181B` · 1px 괘선 `#E4E4E7` · 포함=딥 포레스트 `#14532D` · 누락·강조=딥 테라코타 `#B4330B`. 그라데이션·유리효과·그림자·둥근 카드·이모지 0. 세리프 제목 + 산세리프 본문 + 모노 키커/수치.
- **스탬프**: 6개 AI 서비스 열마다 테두리 스탬프(`누락` 테라코타 / `포함` 포레스트, −2° 회전) + 대신 1위 또는 우리 순위.
- **체인**: 44px 번호 상자 + 1px 세로선, 01~05 단계가 `질문 → 빠진 AI → 대신 부른 경쟁사 → 원인 출처 → 우리가 없는 자리`로 이어짐.
- **반응형**: ≤1120(히어로 1열·스탬프 3열·브리프 1열·다른 브랜드 2열) · ≤960(2단→1단) · ≤760(내비 숨김·스탬프 2열·폼 100% 폭·체인 번호 32px·`.how-table` 가로 스크롤) · ≤420. 인쇄 규칙(버튼·입력기 숨김, `.brief` 분할 금지).
- **JS(의존성 0)**: 사건 선택·칩·다른 브랜드·저장 목록 클릭 → `/api/trace?render=1`(같은 SSR 조각)로 교체 + `history.pushState`(`/q/{질문}/{브랜드}`) + title·description·canonical·OG 갱신, `popstate` 복원. 3초 지연 배너(`#slow-banner`)·25초 `AbortController` 타임아웃·오류 상자와 **다시 시도**. 클립보드 복사·localStorage(`wl_saved_cases`) 저장·삭제.
- **빈 결과/실패 안내**: 브랜드가 어떤 답변에도 없으면 “AI 6곳 모두가 {브랜드}를 뺐습니다”(6/6 누락 사건으로 정상 렌더), 모두 넣었으면 “AI 6곳 모두가 {브랜드}를 넣었습니다” + 방어 모니터링 안내, 질문을 찾지 못하면 404 안내 페이지와 기본 사건 링크, 업스트림 오류는 코드·재시도 안내 페이지.

---

## 5. 검색 노출(SEO) · GenRank.com 연결 · 안정성

- **개별 주소(경로형 + 쿼리)**: `/q/{질문 slug}` · `/q/{질문 slug}/{브랜드}` · `/brand/{브랜드}` · `/category/{key}` · `/how` · `/?brand=…&q=…` — 모두 같은 SSR 화면. canonical은 경로형 주소(`/q/coffee-brands-ko/%EC%8A%A4%ED%83%80%EB%B2%85%EC%8A%A4` 등)로 통일.
- **SEO**: 전 페이지 SSR — `X-Robots-Tag: index, follow`, `<meta name="robots" content="index, follow, …">`, 페이지별 `<title>`·`description`·`canonical`·`og:*`·`twitter:*`·`hreflang=ko/x-default`·JSON-LD(`WebApplication` + `BreadcrumbList`(역추적기→질문→브랜드) + `Article`/`citation`), `/robots.txt`(Sitemap), `/sitemap.xml`(**69 URL** = 홈·`/how`·`/category/products-food-coffee`·8개 질문 `/q/{slug}`·질문별 상위 4개 브랜드 `/q/{slug}/{브랜드}`·브랜드 `/brand/{브랜드}`), `/og.png`(1200×630, `tools/make_og.py`).
- **GenRank.com 개별 링크** (`trace_engine.py` 56~62행): `/ko-kr/q/{질문 slug}`, `/ko-kr/e/{엔티티 slug}`, `/ko-kr/c/{카테고리 key}`. 위치: 판정 메타표·01 섹션 머리(“원답 페이지 ↗”)·03 경쟁사 이름·05 다른 브랜드 카드·`.md`·`.ics`. 첫 화면에만 21개, 저장소 검증은 `tools/verify_links.py` → `link_check_report.md` (13개 페이지에서 26개 개별 링크 수집 e/23·c/1·q/2, 일반 HTTP는 Vercel Bot Mitigation으로 429 → `mitigated` 기록, 실브라우저 Chrome에서 질문·스타벅스 엔티티·카테고리 200 제목 확인). 모든 화면에 **출처: GenRank.com** 배지.
- **안정성**: `snapshot_cache.py` + `snapshot_data.py`(13키 gzip+base64 360KB, 측정 주 2026-12-20) — 업스트림 연결 불가 상태에서도 `/`·`/how`·`/q/…`·`/brand/…`·`/category/…`·`/api/trace`·`format=md`·`render=1`·`/api/trace.ics`·`/api/health`·`/robots.txt`·`/sitemap.xml`·정적 3종 **전부 200**(실측). 429·5xx는 만료 캐시·스냅샷으로 저하, 키 누락은 503 `SERVER_KEY_MISSING` 안내.
- **키 보안**: 저장소 전체 `grep -rnI -E "grk_[A-Za-z0-9]"` → 0건. `/api/health`는 `api_key_configured` boolean만. `snapshot_data.py`는 응답 본문만 압축.

---

## 6. 검증 결과 (2026-12-22)

- **SSR**: `curl -s /q/coffee-brands-ko/스타벅스` → 200, `x-robots-tag: index, follow`, 49KB HTML에 “AI 6곳 중 2곳이 스타벅스를 뺐습니다”·6개 서비스 이름·`homegrounds.co`·`fritz.co.kr`·“투고 가이드”·“쓰는 사람/여는 순간”·“출처: GenRank.com”·GenRank 링크 3종 포함.
- **경로 200**: `/` · `/q/coffee-brands-ko` · `/q/coffee-brands-ko/스타벅스` · `/q/coffee-brands-ko/블루보틀`(“3곳이 블루보틀을 뺐습니다”) · `/q/food-coffee-best-drip-bag/스타벅스` · `/q/food-coffee-best-drip-bag`(자동: 모모스커피) · `/brand/스타벅스` · `/brand/모모스커피`(→ 드립백 질문) · `/category/products-food-coffee`(질문 8개) · `/how` · `/?brand=아무개브랜드&q=…`(6/6 누락) · `/api/trace`(JSON 33KB) · `format=md`(8.5KB `text/markdown`) · `render=1`(43KB) · `/api/trace.ics`(1.3KB `text/calendar`, `RRULE:FREQ=WEEKLY;BYDAY=MO`, `VALARM`) · `/api/health` · `/robots.txt` · `/sitemap.xml`(69 URL). 없는 질문은 404/오류 안내 페이지.
- **Playwright 실브라우저(로컬 1440×900·390×844, 스냅샷 모드)**: 콘솔 오류 0; 칩 클릭 → `/q/food-coffee-best-drip-bag/스타벅스`, 브랜드 변경 → `/q/coffee-brands-ko/블루보틀`(3곳 누락), 저장 목록 클릭 → 같은 주소로 즉시 교체 확인; `이 사건 저장` → `localStorage.wl_saved_cases`, 새로고침 후 유지; 공유 링크·브리프·전체 `.md`(8,524자) 클립보드 복사; 1440·390 가로 넘침 0.
- **스냅샷 폴백**: 업스트림 차단(`GENRANK_API_BASE=http://127.0.0.1:9/api/v2`) 상태에서 위 전 경로 200 (13키).
- **운영 배포 확인**: `https://brandlens-jeongje0927.vercel.app` — 이번 커밋 배포 후 curl/Playwright로 새 빌드(판정·스탬프·체인·경로형 주소·`.md`·`.ics`) 확인 뒤 제출.

---

## 7. 파일 구조

```
work_genrank_app/
├── app.py               # Flask 진입점: 라우팅(/ · /q/… · /brand/… · /category/… · /how · /api/trace · /api/trace.ics · /api/health · robots · sitemap · 정적), 오류 처리
├── genrank_api.py       # ★ GenRank.com API v2 클라이언트: genrank_get()(87행→requests.get 116행), ETag+TTL 캐시, latest_week, completed_weeks
├── trace_engine.py      # ★ 사건 계산: compute_case()·classify_media()·pick_snippet()·get_question_bundle()·question_top_brands()·featured_cases()·find_brand_question()
├── trace_brief.py       # ★ 투고 가이드·초안: build_briefs()·render_markdown()·build_watch_ics()
├── trace_render.py      # ★ SSR HTML: render_case_inner()(사건 바·판정·스탬프·체인·브리프·재방문·다른 브랜드)·render_how_inner()
├── trace_pages.py       # ★ 페이지·SEO·API: _trace_page()·page_trace_path()·page_brand_path()·page_category()·page_how()·api_trace()·api_trace_ics()·sitemap_xml()·robots_txt()·error_page()
├── snapshot_cache.py    # stale-if-error 스냅샷 폴백 로더
├── snapshot_data.py     # 마지막 성공 응답 스냅샷 (gzip+base64, 측정 주 2026-12-20 · 13키 · 360KB)
├── api/index.py         # Vercel Python Serverless 진입점 (from app import app)
├── tools/
│   ├── build_snapshot.py  # ★ GenRank.com 응답 캡처 → snapshot_data.py (pacing·429 재시도, 폴백 금지)
│   ├── verify_links.py    # ★ 렌더된 GenRank.com 개별 링크 수집 + HTTP 확인 → link_check_report.md
│   └── make_og.py         # Pillow og.png(1200×630) 생성
├── public/
│   ├── styles.css       # 디자인 시스템(토큰·레이아웃·컴포넌트·반응형·인쇄)
│   ├── app.js           # 사건 전환(fetch render=1·history `/q/…`)·복사·저장(localStorage)·지연 배너·타임아웃·재시도
│   └── og.png           # 1200×630 공유 이미지
├── preview_home.png · preview_chain.png · preview_briefs.png · preview_revisit.png (1440×900)
├── preview_mobile.png · preview_mobile_briefs.png (390×844) · preview_how.png · preview_category.png
├── DESIGN.md            # ★ 디자인 명세: 토큰·첫 화면 순서·실측·반응형·빈 결과/오류 문구
├── link_check_report.md # ★ GenRank.com 개별 링크 26개(e/23·c/1·q/2) + HTTP 결과 + 실브라우저 확인
├── requirements.txt · Procfile · vercel.json · .env.example · .gitignore
└── README.md
```

## 8. 데이터 라이선스 및 고지

- 모든 AI 검색 데이터 출처: **GenRank.com** (API v2). 화면·문서의 ‘1위’ 표시는 GenRank.com 1위 표시 사용 규칙을 따릅니다. AI 추천 순위는 품질·판매 순위를 의미하지 않습니다.
- ‘원인 출처 매체’와 ‘우리가 없는 자리’는 GenRank.com API v2 원 응답의 인용 도메인 비교이며, 인과를 단정하지 않는 추정입니다. 투고 가이드·초안은 제안이며 게재를 보장하지 않습니다.
- 시연 영상: https://youtu.be/bitCkBDvw74 (공모전 제출란에 기재한 공개 영상 — Playwright 화면 녹화 + FFmpeg + AI TTS 내레이션; 도구는 제출란에 기재).
