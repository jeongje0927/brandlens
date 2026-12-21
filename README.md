# BrandLens — AI 검색 브랜드 진단 & 월요 마케팅 실행 브리핑

> **출처: GenRank.com** — 모든 AI 검색 지수·언급·인용 데이터는 [GenRank.com](https://www.genrank.com) **API v2**(`https://www.genrank.com/api/v2`)로 제공됩니다.
> 「GenRank 개발·영상 공모전 2027」 개발 트랙 출품작 (참가 번호 0158).

**BrandLens**는 1인·소규모 F&B/프랜차이즈 브랜드 마케터·대표가 **매주 월요일 오전 9시, 주간 마케팅 회의 15분 전**에 여는 30초 주간 실행 브리핑입니다. 6개 AI 서비스에 질문 20개를 하나씩 복붙·캡처·정리하던 약 2시간을, 실제 AI 답변 노출률·질문별 승패·빠진 출처·지역 온도차·화~금 `.ics` 일정·매체별 PR 브리프로 줄입니다.

- 체험: **https://brandlens-jeongje0927.vercel.app** (Vercel Python Serverless · `api/index.py` → `app.py`)
- 소스: https://github.com/jeongje0927/brandlens · 시연 영상: https://youtu.be/bitCkBDvw74

---

## 0. GenRank.com API v2 호출 (코드 위치)

**`genrank_api.py` → `genrank_get(path, params, ttl)`** (파일의 81행, 요청은 110행):

```python
GENRANK_BASE = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")  # 32행

def genrank_get(path, params=None, ttl=None):        # 81행 — 모든 GenRank.com 호출이 지나는 한 함수
    ...
    resp = requests.get(f"{GENRANK_BASE}/{path}", params=pairs,
                        headers={"Authorization": f"Bearer {key}", "Accept": "application/json",
                                 "If-None-Match": ...},   # ETag 캐시
                        timeout=UPSTREAM_TIMEOUT)         # 110행
```

- **API 키**: `GENRANK_API_KEY` 환경변수에서만 읽습니다(`_api_key()`). 코드·저장소·HTML·JS·`vercel.json`에 키 값 없음(`.env.example`은 빈 값).
- **캐시·갱신**: `ETag(If-None-Match) + TTL 메모리 캐시`(`CACHE_TTL=1800`s), 429/5xx 시 만료 캐시로 저하(`stale-if-error`). `latest_week()`(185행)가 `genrank_get("runs", {"language": lang})`로 **`/runs?language=ko`의 최신 완료 측정 주**를 읽어 상단 배지·초기 HTML에 표시하고 30분 TTL로 새 주를 다시 읽습니다. Vercel CDN은 `Cache-Control: public, max-age=0, s-maxage=1800, stale-while-revalidate=86400`으로 응답을 캐시합니다.
- **쓰는 GenRank.com API v2 경로**:
  `GET /categories` · `GET /categories/{key}` · `GET /categories/{key}/questions` · `GET /categories/{key}/matrix` · `GET /categories/{key}/citations` · `GET /categories/{key}/graph` · `GET /categories/{key}/rankings` · `GET /categories/{key}/history` · `GET /entities/search` · `GET /entities/{id}` · `GET /entities/{id}/overview` · `GET /questions/{slug}/results` · `GET /questions/results` (지역 질문 배치) · `GET /regions` (지역 온도차) · `GET /runs` (최신 완료 측정 주) · `GET /models`

## 1. 실행 방법

```bash
cd work_genrank_app
python3 -m pip install -r requirements.txt       # Flask, requests, gunicorn
export GENRANK_API_KEY="grk_..."                  # GenRank.com API 키 (서버 환경변수 전용)
python3 app.py                                    # → http://127.0.0.1:8000
```

Vercel: `main` 브랜치에 push하면 `vercel.json`의 rewrite로 `/api/:ep` → `/api/index.py?__ep=:ep`, `/brand/:id`·`/category/:key`·`/question/:slug`·`/regions`·`/robots.txt`·`/sitemap.xml` → `/api/index.py?__page=...` 로 Flask가 처리합니다. 정적 파일(`/styles.css`, `/responsive.css`, `/i18n.js`, `/app.js`, `/og.png`)은 Vercel 파일시스템이 먼저 서빙합니다. 모든 응답에 `X-Robots-Tag: index, follow` 헤더.

## 2. 주소 (페이지·API)

- 페이지: `/` (실제 진단 SSR 홈) · `/brand/<brand_slug>` · `/category/<category_key>` · `/question/<question_slug>` · `/regions`
- 검색·공유: `/robots.txt` · `/sitemap.xml`(69 URL) · `/og.png`(1200×630 PNG, `tools/make_og.py`로 생성)
- JSON API: `/api/health` `/api/week` `/api/home` `/api/presets` `/api/categories` `/api/search` `/api/diagnosis?brand=&language=&cat=&competitors=` `/api/question?slug=` `/api/network` `/api/trend` `/api/category?key=` `/api/models` `/api/regions?brand=` `/api/brief?brand=&format=md` `/api/calendar.ics?brand=`

## 3. 화면에서 하는 일

1. **첫 화면(`/`) SSR 실제 진단 결과** — 크롤러가 JS 없이 `curl`만 해도 실제 GenRank.com API v2 데이터가 HTML `<main>`에 있습니다: 스타벅스 BrandLens 지수 92.5 A+ · 커피 1위/518 · AI 답변 노출률 19.7%(103/523) · 질문별 승패(‘산미 적고 고소한 원두 추천해 줘’ 공백 등) · 빠진 출처 도메인(food.daily.co.kr, kin.naver.com, kurly.com, a-ha.io) · 화~금 실행 플랜 8개 · 지역 상권 온도차(13개 지역 중 7개 0%, 부산 해운대구 5.8% 최고). 상단 배지에 측정 주 `2026년 12월 20일 주 · 완료`. JS가 로드되면 같은 화면이 검색·경쟁사 비교·질문 모달·차트를 가진 인터랙티브 SPA로 이어집니다.
2. **페이지별 메타** — `/brand/<slug>`, `/category/<key>`, `/question/<slug>`, `/regions` 마다 서버가 `title`·`meta description`·`og:title/description/image`·`rel="canonical"`·JSON-LD를 그 데이터에 맞게 주입. 전 페이지 `<meta name="robots" content="index, follow...">`, `X-Robots-Tag: index, follow`.
3. **GenRank.com 개별 페이지 링크** — 데이터 옆마다 해당 데이터의 실제 페이지로 링크: 브랜드 `https://www.genrank.com/ko-kr/e/{slug}`, 카테고리 `/ko-kr/c/{key}`, 질문 `/ko-kr/q/{slug}` (영어 `en-us`). 브랜드 헤더·카테고리 배지·질문 행·질문 상세 모달·지역 질문 표에 모두.
4. **월요 마케팅 실행 워크플로우** (데이터의 새 쓰임)
   - **지역 상권별 AI 추천 온도차** — `/regions` + 지역 질문 `{leaf}--{region}` 배치(`/questions/results`)로 서울·경기·부산 등 13개 지역의 자사 4주 노출률·지역 순위·1위 브랜드·전국 대비 격차를 계산, 우선 공략/강세 지역 표시 (`/regions` 페이지, `/api/regions`)
   - **주간 실행 캘린더 `.ics`** — P1·P2·P3 처방전을 이번 주 화~금 일정(09:00/11:00/14:00, Asia/Seoul, 알림 포함)으로 다운로드 (`/api/calendar.ics?brand=스타벅스&language=ko`)
   - **매체별 PR·콘텐츠 브리프** — 빠진 출처 도메인과 열세 질문의 실제 수치로 채널별(미디어·커뮤니티·쇼핑 등) 형식·헤드라인·필수 포함 수치·체크리스트 생성, 복사·`.md` 다운로드 (`/api/brief?brand=스타벅스&language=ko&format=md`)
5. **안정성** — 빈 검색 결과에 추천 브랜드 칩, 25초 타임아웃(`AbortController`), 429/5xx·네트워크 오류 시 구체적 안내 + **다시 시도** 버튼, 12초 지연 시 안내(`public/app.js` `api()`·`errorMessage()`·`showLoader()`·`renderError()`), 서버 429 시 만료 캐시 저하.
6. **버그 수정** — 경쟁사 추가·제거(`reloadWithComps`) 시 주간 순위 추이(`loadTrend`)도 함께 갱신.
7. **인터랙션** — 브랜드 검색(자동완성)·진단, 경쟁사 최대 3개 추가/제거, 카테고리 전환, 질문별 승패 필터, 질문 상세 모달(서비스별 원답·인용), 히트맵, 공언급 네트워크, 12주 순위 추이, 카테고리 순위·질문, 한/영(EN) 전환.

| 홈 — 월요 브리핑(SSR + SPA) | 브랜드 진단 대시보드 | 월요 실행 워크플로우(지역·.ics·브리프) |
|---|---|---|
| ![홈](preview_home.png) | ![진단](preview_main.png) | ![워크플로우](preview_workflow.png) |

| 질문 상세(실제 AI 원답·인용) | 카테고리 순위·질문 | 휴대폰(390px, responsive.css) |
|---|---|---|
| ![질문 상세](preview_detail.png) | ![카테고리](preview_category.png) | ![모바일](preview_mobile.png) |

## 4. 파일 구조

```
work_genrank_app/
├── app.py               # Flask 진입점: 라우팅(API·페이지·정적), 오류 핸들러(429/5xx JSON) — 7.9KB
├── genrank_api.py       # ★ GenRank.com API v2 클라이언트: genrank_get()(requests.get→GENRANK_BASE), ETag+TTL 캐시, latest_week(/runs)
├── diagnosis.py         # compute_diagnosis()·compute_question()·compute_category()·build_home_payload(), /api/* 핸들러
├── scoring.py           # BrandLens 지수(자체 합성)·질문별 승패·빠진 출처·AI 서비스 약점·처방전
├── workflow.py          # 지역 상권 온도차·주간 실행 플랜·매체별 브리프·.ics 캘린더, GenRank.com 링크, 사용자/상황 정의
├── ssr_views.py         # SSR: /, /brand/<slug>, /category/<key>, /question/<slug>, /regions, /robots.txt, /sitemap.xml
├── shell_template.py    # SSR HTML 셸 템플릿(meta robots·og·canonical·JSON-LD 자리표시자)
├── helpers.py           # 언어/정수 파싱, 카테고리 키 검증, 이름 추출 등
├── api/index.py         # Vercel Python Serverless 진입점 (from app import app)
├── public/
│   ├── shell.html       # SSR 셸 (viewport 포함, 서버가 title·meta·본문 주입)
│   ├── app.js           # 바닐라 JS SPA: api()(25초 타임아웃·오류 안내)→라우터→차트·그래프·처방전·워크플로우 (외부 라이브러리 없음)
│   ├── i18n.js          # 한국어/영어 번역 사전
│   ├── styles.css       # 디자인 시스템 (직접 작성 CSS·SVG, CDN 없음)
│   ├── responsive.css   # ≤1020/≤960/≤720px·인쇄 @media (휴대폰 390px 대응)
│   └── og.png           # 1200×630 공유 이미지 (tools/make_og.py)
├── tools/make_og.py     # Pillow로 og.png 생성 (빌드 시 1회)
├── preview_*.png        # 실제 배포 화면 캡처 6장
├── requirements.txt · Procfile · vercel.json · .env.example · .gitignore
└── README.md
```

## 5. 진단 로직 메모 (투명성)

- **BrandLens 지수(자체 합성 지표, 공식 지표 아님)**: 업계 순위 50% + 점유율 30% + 질문 커버리지 20%. 등급 A+~D.
- **질문별 판정**: 우리 브랜드 노출률 vs 경쟁사 최고 노출률로 `win`(우세) / `lose`(열세) / `gap`(공백) / `empty`(양쪽 0). `score = inclusion + 0.5×coverage + rank bonus`.
- **처방전(P1/P2/P3)**: 공백 질문(P1) → 열세 질문(P2) → AI 서비스 약점·빠진 출처 도메인(P3) 순. 이를 화~금 `.ics`와 매체별 브리프로 변환.
- **모든 화면에 ‘출처: GenRank.com’ 표기**. 데이터는 GenRank.com API v2 응답을 가공 없이 전달(가공은 지수·판정 계산만).

## 6. 검증 결과 (2026-12-21, 실제 배포 URL)

- `curl -sI https://brandlens-jeongje0927.vercel.app/` → `HTTP/2 200`, `x-robots-tag: index, follow` (noindex 없음), `content-type: text/html`.
- `curl -s /` → 서버 렌더링 HTML에 실제 수치(92.5 A+ · 1위/518 · 19.7% · 측정 주 배지 · 질문 승패 · 빠진 출처 · 실행 플랜 · 지역 온도차 · GenRank.com 개별 링크) 포함.
- `/robots.txt` 200 · `/sitemap.xml` 200(69 URL) · `/og.png` 200(171,125B PNG).
- `/brand/스타벅스`·`/category/services-restaurant-brands`·`/question/food-coffee-best-bean-coffee`·`/regions` 200 + 고유 title/description/canonical/og.
- `/api/calendar.ics?brand=스타벅스&language=ko` 200 `text/calendar` (VEVENT 8개, 12/22~12/25 KST) · `/api/brief?brand=스타벅스&language=ko&format=md` 200 `text/markdown`(약 10KB).
- 키 보안: 저장소 전체에서 `grk_` 형태의 키 값 0건. `/api/health`는 키 존재 여부만 boolean으로 반환.

## 7. 데이터 라이선스 및 고지

- 모든 AI 검색 데이터 출처: **GenRank.com** (API v2). 화면·문서의 ‘1위’ 표시는 GenRank.com 1위 표시 사용 규칙을 따릅니다.
- 시연 영상: Playwright 화면 녹화 + FFmpeg 편집 + AI TTS 내레이션 8구간 + AI 인스트루멘털 1곡. 쓴 도구·자료는 공모전 제출란에 기재.
