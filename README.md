# BrandLens — AI 검색 브랜드 진단 & 경쟁 인텔리전스 대시보드

> **출처: GenRank.com** — 모든 AI 검색 지수·언급·인용 데이터는 [GenRank.com](https://www.genrank.com) API v2로 제공됩니다.
>
> 「GenRank 개발·영상 공모전 2027」 **개발 트랙** 출품작. 지수를 그대로 옮긴 순위 사이트가 아니라, 브랜드·마케터·창작자가 **AI 검색에서 왜 이기고 왜 지는지**를 데이터로 진단하고 **처방전**까지 주는 분석 서비스입니다.

---

## 0. 빠른 안내 — 무엇이고, GenRank.com API를 어디서 어떻게 호출하며, 어떻게 실행하는가

**BrandLens**는 GenRank.com API v2(`https://www.genrank.com/api/v2`)를 **서버에서만** 호출해, 1인·소규모 F&B 브랜드 마케터가 매주 월요일 오전 9시 주간 마케팅 회의 15분 전에 여는 **30초 주간 실행 브리핑**을 만드는 Flask 앱입니다.

### GenRank.com API v2 호출 지점 (코드)

- **`app.py` → `genrank_get(path, params, ttl)`** (파일 앞부분, 약 130행):
  ```python
  GENRANK_BASE = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")
  resp = requests.get(f"{GENRANK_BASE}/{path}", params=pairs,
                      headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                      timeout=UPSTREAM_TIMEOUT)
  ```
  모든 GenRank.com 호출은 이 한 함수를 지나며, `ETag`(If-None-Match) + TTL 메모리 캐시(`CACHE_TTL=1800`s), 429/5xx 시 만료 캐시로 저하(stale-if-error)합니다. API 키는 `GENRANK_API_KEY` 환경변수에서만 읽습니다(`_api_key()`, 코드·저장소·화면에 키 값 없음).
- **쓰는 GenRank.com API v2 경로**:
  `GET /categories` · `GET /categories/{key}` · `GET /categories/{key}/questions` · `GET /categories/{key}/matrix` · `GET /categories/{key}/citations` · `GET /categories/{key}/graph` · `GET /categories/{key}/rankings` · `GET /categories/{key}/history` · `GET /entities/search` · `GET /entities/{id}` · `GET /entities/{id}/overview` · `GET /questions/{slug}/results` · `GET /questions/results`(지역 질문 배치) · `GET /regions`(지역 온도차) · `GET /runs`(최신 완료 측정 주) · `GET /models`
- **핵심 계산**: `compute_diagnosis()`(진단 조합) · `_build_questions()`(질문별 승패) · `_brandlens_score()`(자체 지수) · `_build_source_gap()`(빠진 출처) · `compute_region_gap()`(지역 상권 온도차) · `_build_weekly_plan()`·`build_calendar_ics()`(.ics 일정) · `_build_brief()`(매체별 PR·콘텐츠 브리프) · `latest_week()`(`/runs` 최신 완료 주)
- **새 주 반영**: `latest_week()`가 `/runs?language=ko`의 최신 완료 주(`2026년 12월 20일 주 · 완료`)를 읽어 상단 배지·초기 HTML에 표시하고, 응답 캐시 TTL(30분) 후 재조회하며 Vercel CDN(`s-maxage=1800`, `stale-while-revalidate=86400`)을 함께 씁니다.
- **실패 처리**: 서버는 `ApiError` JSON(`error`,`code`,`retry_after`)으로 429/503을 전달하고, 화면(`public/app.js` 앞부분 `api()`·`errorMessage()`·`renderError()`·`showLoader()`)은 25초 타임아웃, 429·5xx·네트워크 오류 안내와 **다시 시도** 버튼, 빈 검색 결과의 추천 브랜드 칩, 12초 지연 시 안내를 보여 줍니다.

### 실행 방법 (로컬)

```bash
cd work_genrank_app
python3 -m pip install -r requirements.txt      # Flask, requests, gunicorn
export GENRANK_API_KEY="grk_..."                 # GenRank.com API 키 (서버 환경변수 전용)
python3 app.py                                   # → http://127.0.0.1:8000
```

### 화면 (실제 배포 화면 캡처 · 외부 UI 프레임워크/CDN 없이 직접 작성한 CSS·SVG)

| 홈 — 월요 브리핑(SSR + SPA) | 브랜드 진단 대시보드 | 월요 실행 워크플로우(지역·.ics·브리프) |
|---|---|---|
| ![홈](preview_home.png) | ![진단](preview_main.png) | ![워크플로우](preview_workflow.png) |

| 질문 상세(실제 AI 원답·인용) | 카테고리 인사이트 | 휴대폰(390px, responsive.css) |
|---|---|---|
| ![질문 상세](preview_detail.png) | ![카테고리](preview_category.png) | ![모바일](preview_mobile.png) |

### 주소

- 배포(체험): https://brandlens-jeongje0927.vercel.app (Vercel Python Serverless · `api/index.py` → `app.py`)
- 소스: https://github.com/jeongje0927/brandlens · 시연 영상: https://youtu.be/bitCkBDvw74
- 페이지 경로: `/` (실제 진단 SSR 홈) · `/brand/<brand_slug>` · `/category/<category_key>` · `/question/<question_slug>` · `/regions` · `/robots.txt` · `/sitemap.xml` · `/og.png`
- API 경로: `/api/health` `/api/week` `/api/home` `/api/presets` `/api/categories` `/api/search` `/api/diagnosis` `/api/question` `/api/network` `/api/trend` `/api/category` `/api/models` `/api/regions` `/api/brief?brand=&format=md` `/api/calendar.ics?brand=`

---

## 1. 업그레이드 (v2, 2026-12-21) — 검색 노출 · SSR · 월요 마케팅 실행 워크플로우

- **검색 노출**: 모든 응답에 `X-Robots-Tag: index, follow`(Flask `after_request` + `vercel.json` `headers`), HTML에 `<meta name="robots" content="index, follow">`, `/robots.txt`, `/sitemap.xml`(브랜드·카테고리·질문 URL 포함), `/og.png`(1200×630 PNG, `tools/make_og.py`로 생성·`public/og.png` 서빙).
- **개별 주소 + 서버 렌더링(SSR)**: `/`, `/brand/<entity_id>`, `/category/<category_key>`, `/question/<slug>`, `/regions` — 각 경로에서 Flask가 GenRank.com API v2 실제 데이터로 `<title>`, `<meta name="description">`, `og:title/description/image`, `rel="canonical"`, JSON-LD를 동적으로 주입하고, 초기 HTML `<main>`에 실제 진단 결과(BrandLens 지수·카테고리 순위·AI 노출률·질문별 승패·빠진 출처 도메인·주간 실행 플랜·지역 상권 온도차)를 JS 없이 렌더합니다. JS가 로드되면 같은 화면이 인터랙티브 SPA로 이어집니다.
- **측정 주 명시**: `/runs?language=ko`의 최신 완료 주(예: `2026년 12월 20일 주 · 완료`)를 상단 배지·초기 HTML·진단 페이로드에 표시합니다.
- **GenRank.com 개별 페이지 연결**: 데이터가 나온 곳마다 실제 GenRank.com 페이지 링크를 답니다 — 브랜드 `https://www.genrank.com/ko-kr/e/{slug}`, 카테고리 `/ko-kr/c/{key}`, 질문 `/ko-kr/q/{slug}`(영어는 `en-us`). 브랜드 헤더·카테고리 배지·질문 행·질문 상세 모달·지역 질문 표에 모두 포함됩니다.
- **월요 마케팅 실행 워크플로우** (1인·소규모 F&B 브랜드 마케터·대표가 매주 월요일 오전 9시, 주간 마케팅 회의 15분 전에 여는 30초 주간 실행 브리핑):
  1. **지역 상권별 AI 추천 온도차** — GenRank.com `/regions` + 지역 질문(`{leaf}--{region}`) 배치 결과로 서울·경기·부산 등 13개 지역의 자사 4주 노출률·지역 순위·1위 브랜드·전국 대비 격차를 계산하고 우선 공략 지역을 표시 (`/api/regions?brand=…`, `/regions` 페이지)
  2. **주간 실행 캘린더(.ics)** — P1·P2·P3 처방전을 이번 주 화~금 일정으로 바로 등록 (`/api/calendar.ics?brand=…`)
  3. **매체별 PR·콘텐츠 브리프 자동 생성** — 빠진 출처 도메인과 열세 질문의 실제 수치로 채널별 형식·헤드라인·필수 포함 수치·체크리스트 생성, 복사·`.md` 다운로드 (`/api/brief?brand=…&format=md`)
- **안정성**: 빈 검색 결과에 추천 브랜드 칩, 25초 타임아웃·429/5xx 구체적 안내·재시도 버튼, 업스트림 429 시 만료 캐시로 완만하게 저하(stale-if-error), Vercel CDN `s-maxage=1800` 캐시로 API 한도 보호.
- **버그 수정**: 경쟁사 추가·제거(`reloadWithComps`) 시 주간 순위 추이(`loadTrend`)도 함께 갱신됩니다.

---

## 2. 한눈에 보기

| 홈 (검색 + 카테고리 예시) | 진단 대시보드 |
|---|---|
| ![홈 화면](preview_home.png) | ![진단 메인](preview_main.png) |

| 질문 상세 (실제 AI 답변·인용) | 카테고리 인사이트 |
|---|---|
| ![질문 상세](preview_detail.png) | ![카테고리 인사이트](preview_category.png) |

모바일 반응형(390px)도 지원합니다: [`preview_mobile.png`](preview_mobile.png)

### 왜 단순 순위 사이트가 아닌가

BrandLens는 카테고리 순위표를 보여주지 않고, **브랜드 하나를 중심으로 다음 질문에 답합니다.**

1. **어떤 질문에서 이기고, 어떤 질문에서 지는가** — 고객이 AI에게 묻는 질문별 4주 노출률·평균 순위를 경쟁 브랜드와 대조해 `공백 / 열세 / 경합 / 우위 / 독점 우위 / 선점 기회`로 판정 (`/entities/{id}`, `/categories/{key}/questions`)
2. **어떤 AI 서비스에서 약한가** — GPT-6 Luna, Naver AI Briefing, Claude Haiku 5.5, Gemini 3.5 Flash-Lite, Google AI Overviews, Naver AI Tab 6개 서비스별 언급률 히트맵과 취약/강점 서비스 자동 진단 (`/categories/{key}/matrix`)
3. **왜 지고 있는가 — 출처 도메인 공백** — 카테고리 답변이 어떤 도메인을 인용하는지, 그중 우리 브랜드 답변엔 어떤 출처가 빠졌는지, 그 도메인에 경쟁사가 어떻게 인용되고 있는지 (`/categories/{key}/citations`, `/entities/{id}/overview`의 `sources`)
4. **누구와 함께 추천되는가** — 같은 AI 답변에서 함께 언급되는 브랜드 네트워크와 `도메인 → 브랜드` 인용 흐름 (`/categories/{key}/graph`)
5. **어디로 가고 있는가** — 카테고리 내 주간 순위 추이 (최대 12주, 상위 5개 브랜드 + 우리 브랜드) (`/categories/{key}/history`)
6. **그래서 무엇을 해야 하는가** — 위 데이터를 규칙 기반으로 조합한 **우선순위 처방전(P1·P2·P3)** 카드. 모든 문장에 근거 수치를 함께 붙입니다.
7. **카테고리 인사이트** — 브랜드 없이 카테고리만 탐색: 1~3위 브랜드, 이번 주 상승/하락 브랜드, 인용 도메인, 공언급 네트워크, 질문 목록 (`/categories/{key}/rankings` 등)

추가로:
- **경쟁 브랜드 비교**: 카테고리 peer·공언급(co-mention) 기반 추천 경쟁사 + 직접 검색으로 최대 3개까지 비교. 추가/제거 시 모든 분석이 즉시 재계산됩니다.
- **질문 상세 모달**: 질문 하나를 클릭하면 6개 AI 서비스의 이번 주 **실제 원답(응답 텍스트)**, 서비스별 등장 브랜드·순위, 인용 출처를 한눈에 봅니다 (`/questions/{slug}/results`).
- **공유·확산 기능**: 공유 가능한 진단 URL(`?brand=스타벅스&comp=…&cat=…&lang=ko`), 공유용 요약 텍스트 복사, 인쇄/PDF용 스타일시트, 질문 딥링크(`&openq=coffee-brands-ko`).
- **한국어 / 영어 UI**: 헤더의 `KO | EN` 토글. UI 문자열뿐 아니라 API 호출의 `language=ko|en` 까지 전환합니다. (GenRank 인덱스는 언어별로 엔티티가 분리되어 있어, 영어 인덱스는 영어 브랜드명 검색으로 사용합니다.)
- **자체 진단 지수(BrandLens 지수)**: 공식 GenRank 점수와 무관한 합성 지표임을 화면과 문서에 명시하고, 산출식(업계 순위 50% + 점유율 30% + 질문 커버리지 20%)과 구성값을 그대로 노출합니다.

---

## 3. 아키텍처

```
work_genrank_app/
├── app.py               # Flask 앱: GenRank.com API v2 서버 전용 프록시 + 진단 계산 + SSR 페이지(셸 템플릿 SHELL_TEMPLATE 내장) + 정적 파일 서빙
├── api/
│   └── index.py         # Vercel Python Serverless Function 진입점 (from app import app)
├── public/
│   ├── shell.html       # SSR HTML 셸 템플릿 (title·description·og·canonical·JSON-LD·본문을 서버가 주입; app.py 에도 SHELL_TEMPLATE 내장)
│   ├── og.png           # 1200×630 OG 공유 이미지 (tools/make_og.py 로 생성)
│   ├── styles.css       # 디자인 시스템 (외부 CDN·프레임워크 없음, 직접 작성 CSS·SVG)
│   ├── responsive.css   # 휴대폰(≤720/≤640px)·태블릿(≤960/≤1020px)·인쇄 @media 스타일
│   ├── i18n.js          # 한국어/영어 번역 사전 (window.BRANDLENS_I18N)
│   └── app.js           # 바닐라 JS SPA: api()(타임아웃·오류 처리)→라우터→차트·그래프·처방전·월요 워크플로우(.ics/브리프/지역)
├── requirements.txt     # Flask, requests, gunicorn
├── vercel.json          # Vercel rewrite(/api/:ep→?__ep, /brand/:id·/category/:key·/question/:slug·/regions·/robots.txt·/sitemap.xml→?__page) + X-Robots-Tag: index, follow 헤더
├── Procfile             # Render 등 일반 PaaS용 (gunicorn app:app)
├── .env.example         # 환경변수 예시 (값 없음)
├── .gitignore           # .env, __pycache__, .vercel 등 제외
├── preview_*.png        # 실제 렌더링 스크린샷
└── README.md
```

### API 키 보안 — 절대 규칙

- API 키는 **서버 환경변수 `GENRANK_API_KEY`에서만** 읽습니다: `app.py`의 `_api_key()`가 `os.environ.get("GENRANK_API_KEY")` 한 곳에서만 조회합니다.
- 키는 코드·`vercel.json`·`.env.example`·HTML·JS·Git 저장소 어디에도 들어 있지 않습니다. (`grk_` 문자열로 검색해도 저장소에 0건)
- 브라우저는 GenRank.com을 직접 호출하지 못합니다(CORS 없음). 프론트엔드는 오직 같은 도메인의 `/api/*` 프록시만 호출하고, 프록시는 **허용된 엔드포인트 10개만** 내부 경로를 조립해 호출합니다(임의 URL 프록시 불가). 키 값은 로그·응답·오류 메시지에 절대 포함되지 않습니다.
- 키를 교체·정지하려면 [GenRank.com API 키 페이지](https://www.genrank.com/api-key)를 이용하세요.

### 캐시·한도 보호

- 모든 업스트림 응답은 서버 메모리에서 `ETag(If-None-Match) + TTL 캐시`(기본 600초, 카테고리 목록 3600초)로 재사용합니다. 같은 진단을 다시 열거나 경쟁사만 바꿔 다시 계산할 때의 호출을 크게 줄입니다.
- 진단 1회는 병렬 호출로 조합됩니다: 브랜드 개요+상세(2) · 경쟁사별 상세+개요(2×N) · rankings · citations · questions · matrix (총 약 9회).
- 업스트림 429/503 응답은 `{error, code, retry_after}` JSON으로 그대로 전달해 UI가 “N초 후 다시 시도” 안내를 표시합니다. 공모전 계정 한도(분당 30·일 1,000·월 10,000) 안에서 동작하도록 불필요한 호출을 하지 않습니다.
- 부분 실패(예: citations 일시 오류)는 해당 섹션만 “데이터를 불러오지 못했습니다”로 저하하고 나머지 진단은 계속 보여줍니다(`partial` 목록).

### 사용하는 GenRank.com API v2 엔드포인트

| 엔드포인트 | 쓰임 |
|---|---|
| `GET /categories` | 카테고리 검색·예시 카테고리(홈) |
| `GET /entities/search` | 브랜드·경쟁사 검색 자동완성 |
| `GET /entities/{id}/overview` | 브랜드·경쟁사 개요, 카테고리 순위, 출처, 공언급, 4주 추이 |
| `GET /entities/{id}` | 전체 질문 목록(질문별 승패 계산), peers(경쟁사 추천) |
| `GET /categories/{key}/questions` | 카테고리의 AI 질문 목록 |
| `GET /categories/{key}/matrix` | AI 서비스별 언급/시도 히트맵 (`pin`으로 브랜드·경쟁사 고정) |
| `GET /categories/{key}/citations` | 출처 도메인·유형·대표 인용 페이지 |
| `GET /categories/{key}/rankings` | 카테고리 순위·전주 순위(순위 변동) |
| `GET /categories/{key}/graph` | 공언급 네트워크 + 도메인→엔티티 흐름 |
| `GET /categories/{key}/history` | 주간 순위 추이(12주) |
| `GET /categories/{key}` | 카테고리 인사이트 헤더·리더·측정 주 |
| `GET /questions/{slug}/results` | 질문 상세: 서비스별 원답·등장 브랜드·인용 |
| `GET /questions/results` | 지역 질문 배치 조회(지역 상권 온도차 — 슬러그 50개까지 1회 호출) |
| `GET /regions` | 지역(시도·시군구) 목록과 (카테고리, 지역) 측정 쌍 |
| `GET /runs` | 주별 실행 상태 — 최신 완료 측정 주 표시 |

모든 요청에 `Authorization: Bearer $GENRANK_API_KEY`, `language=ko|en`을 붙이고 `meta`의 `methodology_version`·`week_start`를 화면에 표기합니다.

### 화면의 프론트엔드 API

| 우리 서버 경로 | 설명 |
|---|---|
| `GET /api/health` | 상태 확인(키 설정 여부만 반환, 키 값 없음) |
| `GET /api/presets?language=ko` | 홈 예시 카테고리(각 카테고리 1위 브랜드) |
| `GET /api/categories?q=&language=` | 카테고리 검색 |
| `GET /api/search?q=&language=` | 브랜드 검색 |
| `GET /api/diagnosis?brand=&language=&cat=&competitors=` | **핵심 진단 조합**(점수·경쟁 비교·질문 승패·히트맵·출처 공백·처방전) |
| `GET /api/question?slug=&language=` | 질문 상세(모달) |
| `GET /api/network?category=&language=` | 공언급 네트워크(지연 로딩) |
| `GET /api/trend?category=&entity=&language=` | 주간 순위 추이(지연 로딩) |
| `GET /api/category?key=&language=` | 카테고리 인사이트 조합 |
| `GET /api/models?language=` | AI 서비스 패널·가중치 |
| `GET /api/week?language=` | 최신 완료 측정 주(`/runs?language=ko`) |
| `GET /api/home?language=` | 홈 주간 브리핑(대표 브랜드 실제 진단 요약) |
| `GET /api/regions?brand=&language=` | 지역 상권별 AI 추천 온도차 |
| `GET /api/brief?brand=&language=&format=md` | 매체별 PR·콘텐츠 브리프 (JSON / `.md` 다운로드) |
| `GET /api/calendar.ics?brand=&language=` | 주간 실행 캘린더(.ics, 이번 주 화~금) |
| `GET /robots.txt` · `/sitemap.xml` · `/og.png` | 검색 크롤링·공유 메타 |

---

## 4. 로컬 실행

```bash
cd work_genrank_app
python3 -m pip install -r requirements.txt      # Flask, requests (gunicorn은 배포용)

# 방법 A) 환경변수로 직접 주입 (권장: 셸 히스토리에 남지 않게)
export GENRANK_API_KEY="grk_..."                 # 본인 발급 키
python3 app.py                                   # → http://127.0.0.1:8000

# 방법 B) .env 파일을 쓰는 경우 ( .gitignore에 포함되어 커밋되지 않음 )
cp .env.example .env && nano .env                # GENRANK_API_KEY=... 입력 후
set -a; source .env; set +a; python3 app.py
```

- Python 3.10+ (3.12에서 검증). `Flask`만 있으면 되고 프론트엔드 빌드 도구는 필요 없습니다.
- 첫 화면: `http://127.0.0.1:8000/` → 검색창에 브랜드명(예: `스타벅스`, `LG전자`, `젝시믹스`) 입력 또는 예시 카드 클릭.
- 바로 열어볼 수 있는 주소 예:
  - `/?brand=스타벅스` — 스타벅스 진단 (경쟁사 자동: 모모스커피·프릳츠)
  - `/?brand=스타벅스&comp=메가커피,컴포즈커피` — 비교 브랜드 지정
  - `/?brand=스타벅스&cat=places-cafes` — 다른 카테고리 기준으로 진단
  - `/?cat=products-food-coffee` — 카테고리 인사이트
  - `/?brand=스타벅스&openq=coffee-brands-ko` — 특정 질문 상세 모달 바로 열기

### Vercel 배포 (무료·공개 URL)

1. 이 폴더를 GitHub 공개 저장소에 푸시합니다 (`.gitignore`가 `.env`를 제외합니다. 키가 커밋되지 않았는지 꼭 확인하세요).
2. [Vercel](https://vercel.com/new) → **Import Git Repository** → 저장소 선택.
3. **Settings → Environment Variables** 에 `GENRANK_API_KEY` 추가 (Production·Preview·Development 모두). 값은 GenRank.com에서 발급받은 키.
4. Deploy. `vercel.json`이 `/api/:ep` → `/api/index.py?__ep=:ep`, `/brand/:id` → `?__page=brand`, `/category/:key` → `?__page=category`, `/question/:slug` → `?__page=question`, `/robots.txt`·`/sitemap.xml` → `?__page=robots|sitemap` 로 rewrite 합니다(Flask가 `__page`로 SSR 페이지 디스패치). `public/` 정적 파일(`/styles.css`, `/app.js`, `/og.png`)은 Vercel 파일시스템이 먼저 서빙합니다. 모든 응답에 `X-Robots-Tag: index, follow` 헤더(`headers`)를 붙입니다.
5. 배포 후 `https://<프로젝트>.vercel.app/api/health` → `{"ok":true,"api_key_configured":true,...}` 확인.
   - 현재 공개 배포: **https://brandlens-jeongje0927.vercel.app** (예: `/?brand=스타벅스`) — 소스: https://github.com/jeongje0927/brandlens

CLI로도 가능:

```bash
npm i -g vercel        # 또는 npx vercel
vercel                 # 프로젝트 연결
vercel env add GENRANK_API_KEY production
vercel --prod
```

### Render 배포 (대안)

- New → **Web Service** → 저장소 연결 → Build: `pip install -r requirements.txt` / Start: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60` (`Procfile`과 동일)
- Environment → `GENRANK_API_KEY` 추가.

---

## 5. 진단 로직 메모 (투명성)

### BrandLens 지수 (자체 지표)

GenRank.com 공식 점수가 아닌 BrandLens 자체 합성 지표임을 화면에 명시합니다.

```
BrandLens 지수 = 0.5 × 업계순위 + 0.3 × 점유율 + 0.2 × 질문커버리지   (0~100)

- 업계순위   : 1 − ln(카테고리 순위) / ln(카테고리 전체 브랜드 수)  ⇒ 1위=100
- 점유율     : (브랜드 4주 언급/시도) ÷ (매트릭스 내 최고 언급률)    ⇒ 카테고리 최고=100
- 질문커버리지: 카테고리 활성 질문 중 브랜드가 등장한 질문 비율
```

### 질문별 판정 규칙

- `공백`: 경쟁사는 등장, 우리 브랜드는 4주 노출률 0
- `독점 우위`: 우리 브랜드만 등장
- `우위/열세`: 4주 노출률 차이 8%p 이상 (그 미만이면 평균 순위 1.5위 이상 차이로 판정)
- `경합`: 그 외 양쪽 모두 등장
- `선점 기회`: 아직 어느 브랜드도 등장하지 않은 질문

### 처방전(인사이트) 코드

`gap_question`(완전 공백 질문) · `behind_questions`(열세 질문) · `weak_surface`/`strong_surface`(서비스별 강약) · `source_gap`(출처 공백 도메인) · `source_mix`(인용 출처 유형 편중) · `rank_slip`/`rank_up`(순위 변동) · `strength_question`(강점 질문) · `co_mention`(최다 공언급 브랜드). 각 카드는 우선순위(P1/P2/P3), 근거 수치 칩, 실행 액션을 포함합니다.

---

## 6. 검증 결과 (2026-12-21 실제 API·실제 브라우저)

- **실서버 E2E**: `python3 app.py`를 실제로 띄우고 헤드리스 Chromium(Playwright)으로 조작. 콘솔 오류 0건.
  - `/?brand=스타벅스`: KPI 카드 4 · 질문 행 8 · 히트맵 셀 60 · 인용 도메인 12 · 공언급 노드 18 · 추이 라인 5 · 처방 카드 9 렌더 확인. 페이지에 `출처: GenRank.com` 표기 확인.
  - `&openq=coffee-brands-ko`: 모달에 6개 AI 서비스 카드·모델별 등장 순위표(12행)·브랜드 하이라이트 표시 확인.
  - `/?cat=products-food-coffee`: 리더 3 · 순위 변동 12 · 질문 12 · 그래프 18 노드 확인.
  - 경쟁 브랜드 추가(추천 테라로사) → 비교표 3행→4행, 질문 필터 클릭, 제거 → 3행 복귀 확인. URL의 `comp` 파라미터 갱신 확인.
  - 모바일 390px: 가로 스크롤 초과 0. 영어 홈(`?lang=en`): 예시 카드 8개 정상.
- **보안 확인**: 저장소 전체에서 `grk_` 형태의 키 값 0건. `/api/health`는 키 존재 여부만 boolean으로 반환. 프론트엔드 코드에 키·업스트림 주소 없음.
- **스크린샷**: `preview_main.png`, `preview_detail.png` (요구 산출물) + `preview_home.png`, `preview_category.png`, `preview_mobile.png`.

---

## 7. 데이터 라이선스 및 고지

- **출처: GenRank.com** — 화면 상단 배지, 푸터, 차트 캡션, 공유 요약문, README 전반에 표기합니다.
- GenRank.com Data 라이선스(약관 제3조)에 따라 조회·분석·제품 내 사용은 하며, 지수를 그대로 재배포하는 데이터 상품·순위 사이트가 아니라 **분석·진단·처방**으로 재구성한 결과물입니다.
- BrandLens의 자체 지수·판정·처방은 GenRank.com의 공식 견해가 아니며, AI 추천 순위가 품질·판매 순위를 의미하지 않습니다.
- 데이터 기준 주(`week_start`), 방법론 버전(`methodology_version`), API 버전을 항상 화면에 함께 표시하며, 원본이 정의하지 않은 비율(share)은 “언급/시도”, “응답/답변”처럼 원천 카운트의 비로만 계산합니다.
