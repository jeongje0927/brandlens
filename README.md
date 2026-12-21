# BrandLens Allocator — AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터

![BrandLens Allocator — 주간 예산 배분 시뮬레이터 (데스크톱 1280px)](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_allocator.png)

![지역 상권별 AI 추천 온도차 · 권장 지역 예산 (/regions)](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_region.png)

![휴대폰 390px — 배분 시뮬레이터](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_mobile.png)

> **출처: GenRank.com** — 모든 AI 검색 지수·언급·인용 데이터는 [GenRank.com](https://www.genrank.com) **API v2**(`https://www.genrank.com/api/v2`)로 제공됩니다.
> 「GenRank 개발·영상 공모전 2027」 개발 트랙 출품작 (참가 번호 0158).

**매주 월요일 오전 9시, 1인·소규모 F&B/프랜차이즈 브랜드 마케터·대표가 이번 주 홍보 예산(예: 200만 원)을 어디에 쓸지 정할 때 여는 도구**입니다.
흔한 "AI 노출률 진단 대시보드"가 아니라, 실제 GenRank.com API v2 데이터로 **① 빠진 출처 도메인(매체) ② 약세 지역 상권 ③ 경쟁사 역전 질문**에 주간 예산(원)을 자동 배분하고, 그 결과를 화~금 실행 캘린더(`.ics`)와 매체별 PR·콘텐츠 브리프(`.md`)에 그대로 반영하는 **예산 배분 시뮬레이터**입니다. 예산이나 목표를 바꾸면 배분 금액이 실시간으로 다시 계산됩니다.

- 체험: **https://brandlens-jeongje0927.vercel.app** (Vercel Python Serverless · `api/index.py` → `app.py`)
- 소스: https://github.com/jeongje0927/brandlens · 시연 영상: https://youtu.be/bitCkBDvw74

---

## 1. 디자인 판단 근거 (에디토리얼 리포트 톤)

심사평의 "보라·파랑 그라데이션, 유리 효과(backdrop-filter), 이모지 아이콘 카드, 비슷한 카드 격자, 시각 자료 부재"를 정면으로 해결하기 위해 디자인 시스템을 전면 교체했습니다 (`public/styles.css`).

| 토큰 | 값 | 쓰임 |
|---|---|---|
| 종이색 배경 | `#FAFAF7` | 페이지 배경(따뜻한 종이), 보조 면 `#F3F1EA` |
| 잉크 | `#18181B` (보조 `#3F3F46`, muted `#71717A`) | 본문·제목·숫자 |
| 괘선 | `1px solid #E4E4E7` (강조선 `#D4D4D8`, 굵은 머리선 `#18181B`) | 카드·표·구획 구분 |
| 딥 포레스트 | `#14532D` (연한 면 `#E8F0E9`) | 주 포인트(주 버킷·브랜드·출처 배지) |
| 딥 테라코타 | `#C2410C` (연한 면 `#FBEDE6`) | 보조 포인트(지역 버킷·경고·강조 숫자) |

- **그라데이션·유리 효과·둥근 알약 카드·그림자 제거**: `linear-gradient` 배경, `backdrop-filter`, 큰 `border-radius`(20px대), `box-shadow` 카드 모두 삭제. 괘선(`1px`)과 면의 명도차로만 위계를 만듭니다(모서리 반경 0~2px, 버튼·칩·표는 사각).
- **이모지 아이콘 카드 제거**: 히어로 일러스트/이모지(📅·📄·💡·👤 등)를 전부 없애고, 필요한 아이콘만 **1px 선 인라인 SVG**(`ICON_PATHS`)로 통일했습니다.
- **타이포·정보 위계**: 제목·큰 숫자는 세리프(Noto Serif CJK KR), 본문은 산세리프(Noto Sans KR), 키커·표 머리·수치는 모노(`--mono`) + `font-variant-numeric: tabular-nums`. ① 키커(ALLOCATOR — …) → ② 세리프 대제목 → ③ 리드 문단 → ④ 표(총괄 → 매체 → 지역 → 질문) → ⑤ 계산식·출처 각주 순으로 신문·금융 리포트처럼 읽힙니다.
- **표와 숫자 중심 레이아웃**: 예산 배분 총괄표(+비중 막대), 매체별 집행 금액표(ROI·인용 빈도·집행 금액), 지역 타깃표(노출률·전국 대비·권장 예산), 질문 공략표(우리 vs 경쟁사·예산)로 모든 금액을 `1,200,000원` 형태의 표로 보여줍니다.
- **모바일 390px 대응** (`public/responsive.css`): 960px 이하 1열, 720px 이하에서 프론트페이지·컨트롤 1열, 상단 내비 숨김, 표는 `.table-scroll` 가로 스크롤(문서 가로 넘침 0). 390×844 실측에서 `scrollWidth = 390` 확인.

## 2. 배분 시뮬레이터 (핵심 기능)

### 사용자와 여는 순간
- **누가**: 1인·소규모 F&B/프랜차이즈 브랜드 마케터·대표
- **언제**: 매주 월요일 오전 9시, 주간 마케팅 회의 15분 전 (GenRank.com 새 주간 데이터 직후)
- **나아지는 점**: 6개 AI 서비스에 질문 20개를 직접 복붙·캡처·정리하던 약 2시간 → 30초 예산 배분표 + `.ics` 캘린더 + `.md` 브리프

### 입력기
- **주간 마케팅 예산(원)**: 프리셋 `50만` / `100만` / `200만` / `500만 원` + 슬라이더(50만~500만) + 직접 입력(10만~5,000만, 원 단위 정확 계산)
- **목표 3가지** (버킷 비중이 달라짐):
  | 목표 | 매체 쟁탈 | 지역 상권 | 경쟁사 역전 |
  |---|---|---|---|
  | `sources` 빠진 출처 메우기 | 60% | 20% | 20% |
  | `regions` 약세 지역 상권 공략 | 25% | 60% | 15% |
  | `rivals` 경쟁사 역전 | 30% | 15% | 55% |

### 자동 배분표 계산 (실제 GenRank.com API v2 데이터, `allocator.py`)
1. **매체(도메인) 쟁탈 예산** — `GET /categories/{key}/citations`(카테고리 답변의 인용 도메인 빈도) + `GET /entities/{id}/graph`(브랜드 답변이 인용한 도메인) + `source_gap`(빠진 출처 도메인)으로 **쟁탈 ROI**를 계산해 상위 5개 도메인에 집행 금액(원) 배분.
   - `ROI = 인용 응답×1.0 + 인용 질문×0.8 + 빠진 답변×0.5 + 인용 AI 서비스×0.4 + 경쟁사 인용×0.9 + 브랜드 답변 인용×0.2`
   - 스타벅스 예: food.daily.co.kr 9.6 → 310,000원 · kin.naver.com 9.2 → 290,000원 · kurly.com 7.7 → 240,000원 · a-ha.io 6.9 → 210,000원 · blog.alacartemall.com 5.0 → 150,000원 (목표 `sources`·200만 원)
2. **지역 상권 타깃 예산** — `GET /regions` + `GET /questions/results`(지역 질문 배치) + `GET /entities/{id}` 기반 `compute_region_gap()`의 **지역별 추천 온도차**에서 0%·약세 상위 5개 상권에 배분 금액 배정.
   - `우선도 = (전국 노출률−지역 노출률)×100 + 2 + 0% 가산 3 + 이번 주 0% 가산 1.5`
   - 스타벅스 예: 경기 성남시 분당구·광주광역시·부산광역시·서울 강남구·서울 마포구(모두 4주 0%, 전국 19.7% 대비 −19.7%p) 균등 100,000원 (목표 `sources`·200만 원)
3. **경쟁사 역전(질문 공략) 예산** — 질문별 승패의 공백(`gap`)·열세(`behind`) 질문 상위 4개에 공략 예산 배분.
   - `가중치 = (경쟁사 노출률×100 + 2) × 1.5(공백 질문)` · 한 항목에 예산의 50%를 넘기지 않도록 상한을 둠.
   - 스타벅스 예: ‘드립백 커피 맛있는 브랜드 추천해 줘’(열세, 우리 30.8% vs 모모스커피 80.8%) 200,000원 등
4. 데이터가 없는 버킷은 비중을 나머지 버킷에 비례 재분배하고, 원 단위 합계는 항상 입력 예산과 정확히 일치합니다(`_split` 최대잔여법).

### 첫 화면 SSR 기본 시나리오
`/`의 서버 렌더 HTML(JS 없이 `curl`로 확인 가능)에 **스타벅스 · 주간 예산 200만 원 · 빠진 출처 메우기** 기본 시나리오가 바로 들어 있습니다: 버킷 총괄표(매체 1,200,000원 60% · 지역 400,000원 20% · 역전 400,000원 20%) · 매체별 집행 금액표 · 지역 타깃표(권장 예산) · 질문 공략표 · GenRank.com 개별 링크(`/ko-kr/q/...`, `/ko-kr/e/...`, `/ko-kr/c/...`). JS가 로드되면 같은 컨테이너가 검색·예산 슬라이더·목표 전환·실시간 재계산 SPA로 이어집니다. URL 쿼리 `?budget=500000&goal=regions`로 JS 없이도 시나리오를 바꿀 수 있습니다.

### API · 산출물 연동
- `GET /api/allocate?brand=스타벅스&budget=2000000&goal=sources&language=ko` — 배분표 JSON (브랜드 페이지·홈 SPA가 예산/목표 변경 시 호출)
- `GET /api/calendar.ics?brand=스타벅스&budget=2000000&goal=sources&language=ko` — `.ics` 일정 제목·설명에 계산된 버킷 예산·지역 타깃(`지역 타깃: 경기 성남시 분당구 10만 원` 등)과 항목별 배정 예산을 반영, 지역 타깃 공략 일정 2건 추가
- `GET /api/brief?brand=스타벅스&budget=2000000&goal=sources&language=ko&format=md` — `.md` 맨 앞 `## 0. 주간 예산 배분`(버킷·매체·지역·질문 금액)과 매체별 `- 배정 예산:` 줄 자동 반영
- `/regions` — 지역별 AI 추천 온도차 표에 **권장 주간 예산** 열 추가

## 3. GenRank.com API v2 호출 (코드 위치)

**`genrank_api.py` → `genrank_get(path, params, ttl)`** (파일의 81행, 요청은 110행):

```python
GENRANK_BASE = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")  # 32행

def genrank_get(path: str, params=None, ttl: int | None = None):        # 81행 — 모든 GenRank.com 호출이 지나는 한 함수
    ...
    resp = requests.get(f"{GENRANK_BASE}/{path}", params=pairs,
                        headers={"Authorization": f"Bearer {key}", "Accept": "application/json",
                                 "If-None-Match": ...},   # ETag 캐시
                        timeout=UPSTREAM_TIMEOUT)         # 110행
```

- **API 키**: `GENRANK_API_KEY` 환경변수에서만 읽습니다(`_api_key()`). 코드·저장소·HTML·JS·`vercel.json`에 키 값 없음(`.env.example`은 빈 값).
- **캐시·갱신**: `ETag(If-None-Match) + TTL 메모리 캐시`(`CACHE_TTL=1800`s), 429/5xx 시 만료 캐시로 저하(`stale-if-error`). `latest_week()`(185행)가 `genrank_get("runs", {"language": lang})`로 **`/runs?language=ko`의 최신 완료 측정 주**를 읽어 상단 배지·초기 HTML에 표시하고 30분 TTL로 새 주를 다시 읽습니다. Vercel CDN은 `Cache-Control: public, max-age=0, s-maxage=1800, stale-while-revalidate=86400`으로 응답을 캐시합니다.
- **쓰는 GenRank.com API v2 경로**:
  `GET /categories` · `GET /categories/{key}` · `GET /categories/{key}/questions` · `GET /categories/{key}/matrix` · `GET /categories/{key}/citations` · `GET /categories/{key}/graph` · `GET /categories/{key}/rankings` · `GET /categories/{key}/history` · `GET /entities/search` · `GET /entities/{id}` · `GET /entities/{id}/overview` · `GET /entities/{id}/graph` · `GET /questions/{slug}/results` · `GET /questions/results` (지역 질문 배치) · `GET /regions` (지역 온도차) · `GET /runs` (최신 완료 측정 주) · `GET /models`

## 4. 안정성 (느린 응답 배너 · 타임아웃 · 빈 결과 · 재시도)

- **3초 초과 지연 배너**: `public/app.js` 앞부분(43행 `api()`, 10~11행 상수)에서 요청 시작 시 `armSlowBanner(key)`로 3초 타이머를 걸고, **3초를 넘기면 상단 `#slow-banner`에 `GenRank API 응답을 불러오는 중입니다 — 서버 캐시 확인 중…`** 진행 단계 배너(① 서버 캐시 확인 → ② GenRank.com API v2 응답 대기 → ③ 배분표 계산)를 표시합니다. 응답이 오면 `settleSlowBanner()`로 자동 숨김. 로딩 화면(`showLoader`)도 3초 후 같은 문구의 `#loader-slow` 안내와 **다시 시도** 버튼을 보여줍니다. 셸 HTML(`shell.html`·`shell_template.py`)에 `#slow-banner` 마크업이 정적으로 들어 있습니다.
- **타임아웃**: `AbortController` 25초 → `errTimeout` 안내.
- **할당량 소진·장애 폴백 (stale-if-error)**: `snapshot_cache.py` + `snapshot_data.py` — 실시간 호출이 429(일일 할당량 소진)·5xx·연결 실패를 만나면 같은 캐시 키(path?query)의 **마지막 성공 응답**(측정 주 2026-12-20 완료, 데모 브랜드 스타벅스 ko/en, gzip+base64 67KB)으로 완만하게 저하합니다. 실시간 호출이 200/304로 성공하면 이 스냅샷은 쓰이지 않습니다.
- **오류·빈 결과·재시도**: 429(`retry_after` 초)·5xx·네트워크·키 누락별 구체 안내 + **다시 시도** 버튼(`renderError`), 빈 검색 결과에는 추천 브랜드 칩, 배분 계산 실패 시 해당 표 안에 오류 + `alloc-retry` 재시도 버튼, 서버 429 시 만료 캐시 저하.
- **검증**: Playwright로 `/api/allocate` 응답을 4.2초 지연시켜 3.3초 시점에 `#slow-banner`가 `GenRank API 응답을 불러오는 중입니다 — 서버 캐시 확인 중…` 문구로 노출되고 응답 후 숨겨지는 것을 확인했습니다.

## 5. 실행 방법

```bash
cd work_genrank_app
python3 -m pip install -r requirements.txt       # Flask, requests, gunicorn
export GENRANK_API_KEY="grk_..."                  # GenRank.com API 키 (서버 환경변수 전용)
python3 app.py                                    # → http://127.0.0.1:8000
```

Vercel: `main` 브랜치에 push하면 `vercel.json`의 rewrite로 `/api/:ep` → `/api/index.py?__ep=:ep`, `/brand/:id`·`/category/:key`·`/question/:slug`·`/regions`·`/robots.txt`·`/sitemap.xml` → `/api/index.py?__page=...` 로 Flask가 처리합니다. 정적 파일(`/styles.css`, `/responsive.css`, `/i18n.js`, `/app.js`, `/og.png`)은 Vercel 파일시스템이 먼저 서빙합니다. 모든 응답에 `X-Robots-Tag: index, follow` 헤더.

## 6. 주소 (페이지·API)

- 페이지: `/` (예산 배분 시뮬레이터 SSR 홈) · `/brand/<brand_slug>` (진단 + 배분 시뮬레이터) · `/category/<category_key>` · `/question/<question_slug>` · `/regions` (지역 온도차 + 권장 예산)
- 검색·공유: `/robots.txt` · `/sitemap.xml`(69 URL) · `/og.png`(1200×630 PNG — 에디토리얼 톤으로 재생성, `tools/make_og.py`)
- JSON API: `/api/health` `/api/week` `/api/home` `/api/presets` `/api/categories` `/api/search` `/api/diagnosis` `/api/allocate` `/api/question` `/api/network` `/api/trend` `/api/category` `/api/models` `/api/regions` `/api/brief` `/api/calendar.ics`

## 7. 화면·페이지 구성

1. **홈 `/`** — 에디토리얼 프론트페이지(키커 → 세리프 대제목 `매주 월요일 오전 9시, 이번 주 홍보 예산 200만 원을 어디에 쓸지 정하는 배분표` → 누가/언제/2시간→30초 → 검색) + 우측 "스타벅스 · 200만 원 배분 요약" 표 → **Allocator 01 총괄·02 매체·03 지역·04 질문 표** + `.ics`/`.md` 버튼 → 이번 주 AI 검색 진단(질문별 승패·빠진 출처·화~금 실행 플랜·지역 온도차) → 인기 카테고리 · 작동 방식.
2. **브랜드 `/brand/<slug>`** — 전체 진단(경쟁사·질문 승패·AI 서비스 히트맵·출처 공백·공언급 네트워크·12주 추이·처방전·워크플로우) 위에 **주간 예산 배분 시뮬레이터(00번 섹션)**. 브랜드를 검색하면 그 브랜드 데이터로 배분표가 만들어집니다.
3. **페이지별 메타** — `/brand/<slug>`, `/category/<key>`, `/question/<slug>`, `/regions` 마다 서버가 `title`·`meta description`·`og:title/description/image`·`rel="canonical"`·JSON-LD를 그 데이터에 맞게 주입. 전 페이지 `<meta name="robots" content="index, follow...">`, `X-Robots-Tag: index, follow`.
4. **GenRank.com 개별 페이지 링크** — 데이터 옆마다 실제 페이지 링크: 브랜드 `https://www.genrank.com/ko-kr/e/{slug}`, 카테고리 `/ko-kr/c/{key}`, 질문 `/ko-kr/q/{slug}` (영어 `en-us`). 배분표의 매체·지역·질문 표에도 각각 질문 원문 링크.
5. **안정성 UI** — 3초 지연 배너, 25초 타임아웃, 오류/빈 결과 안내·재시도, 검색 추천 칩, 반응형(390px).

## 8. 파일 구조

```
work_genrank_app/
├── app.py               # Flask 진입점: 라우팅(API·페이지·정적), 오류 핸들러 — 8.0KB
├── genrank_api.py       # ★ GenRank.com API v2 클라이언트: genrank_get()(requests.get→GENRANK_BASE), ETag+TTL 캐시, latest_week(/runs) — 9.2KB
├── snapshot_cache.py    # 할당량 소진·장애 시 마지막 성공 응답 폴백 로더 (snapshot_get)
├── snapshot_data.py     # 마지막 성공 응답 스냅샷 데이터 (gzip+base64, 측정 주 2026-12-20 완료 · 스타벅스 ko/en)
├── allocator.py         # ★ NEW 예산·지역·매체 배분 시뮬레이터: compute_allocation()·api_allocate() (ROI·지역 우선도·질문 가중치, _split)
├── diagnosis.py         # compute_diagnosis()·compute_question()·compute_category()·build_home_payload(), /api/* 핸들러
├── scoring.py           # BrandLens 지수(자체 합성)·질문별 승패·빠진 출처·AI 서비스 약점·처방전
├── workflow.py          # 지역 상권 온도차·주간 실행 플랜(예산 연결)·매체별 브리프(0장 예산 배분)·.ics 캘린더, GenRank.com 링크
├── ssr_views.py         # SSR: / (allocator 기본 시나리오) · /brand/<slug> · /category/<key> · /question/<slug> · /regions · /robots.txt · /sitemap.xml
├── shell_template.py    # SSR HTML 셸(#slow-banner 포함) — public/shell.html과 동일
├── helpers.py           # 언어/정수 파싱, 카테고리 키 검증, 이름 추출
├── api/index.py         # Vercel Python Serverless 진입점 (from app import app)
├── public/
│   ├── shell.html       # SSR 셸 (마스트헤드·#slow-banner·view/og 자리표시자)
│   ├── app.js           # 앞부분(1~100행): SLOW_MS/SLOW_TEXT·armSlowBanner·api() 25초 타임아웃·errorMessage / 뒤: Home·Allocator·진단·차트 (외부 라이브러리 없음)
│   ├── i18n.js          # 한국어/영어 번역 사전 (allocator 문구 포함)
│   ├── styles.css       # 에디토리얼 디자인 시스템 (종이 #FAFAF7·잉크 #18181B·괘선 #E4E4E7·포레스트 #14532D·테라코타 #C2410C)
│   ├── responsive.css   # ≤1080/≤960/≤720/≤420px · 인쇄 (휴대폰 390px 대응)
│   └── og.png           # 1200×630 공유 이미지 (tools/make_og.py, 에디토리얼 톤)
├── tools/make_og.py     # Pillow로 og.png 생성 (빌드 시 1회)
├── preview_allocator.png · preview_region.png · preview_mobile.png   # 최신 UI 실측 스크린샷 3장
├── requirements.txt · Procfile · vercel.json · .env.example · .gitignore
└── README.md
```

## 9. 진단 로직 메모 (투명성)

- **BrandLens 지수(자체 합성 지표, 공식 지표 아님)**: 업계 순위 50% + 점유율 30% + 질문 커버리지 20%. 등급 A+~D.
- **질문별 판정**: 우리 브랜드 노출률 vs 경쟁사 최고 노출률로 `gap`(공백) / `behind`(열세) / `parity`(경합) / `lead`(우위) / `dominant`(독점 우위).
- **예산 배분은 자체 계산 규칙**: ROI·우선도·가중치 공식은 배분표 하단에 모두 공개하며, 공식 견적이 아닌 의사결정용 참고 배분입니다.
- **모든 화면에 ‘출처: GenRank.com’ 표기**. 데이터는 GenRank.com API v2 응답을 가공 없이 전달(가공은 지수·판정·배분 계산만).

## 10. 검증 결과 (2026-12-21)

- `curl -sI /` → `HTTP/2 200`, `x-robots-tag: index, follow` (noindex 없음), `content-type: text/html`.
- `curl -s /` → 서버 렌더 HTML에 기본 시나리오(스타벅스 · 200만 원 · 3 버킷 1,200,000/400,000/400,000원 · 매체 5개 도메인 금액 · 지역 5개 상권 100,000원 · 질문 4개 금액 · GenRank.com 개별 링크 · 측정 주 2026년 12월 20일 주 · 완료) 포함.
- `/robots.txt` 200 · `/sitemap.xml` 200(69 URL) · `/og.png` 200(1200×630 PNG).
- `/brand/스타벅스`·`/category/products-food-coffee`·`/question/food-coffee-best-bean-coffee`·`/regions` 200.
- `/api/allocate` 200(예산·목표별 합계=예산 정확 일치) · `/api/calendar.ics` 200 `text/calendar`(예산·지역 타깃 반영) · `/api/brief?...format=md` 200 `text/markdown`(예산 배분 섹션 포함).
- Playwright 실브라우저: 홈·브랜드·지역·카테고리·질문 콘솔 오류 0, 예산 50만 원 전환 시 2,000,000→500,000원 재계산, 목표 전환 시 버킷 비중 변경(60/20/20 → 25/60/15 → 30/15/55), 직접 입력 1,234,567원 합계 일치, 모바일 390px 가로 넘침 0, 느린 응답 배너(3.3초) 노출·응답 후 숨김 확인.
- 업스트림 연결 불가(폴백) 상태에서도 `/` 200(127KB, 지역 13개·69 URL 사이트맵·`/api/allocate`·`.ics`·`.md` 정상) — 스냅샷 폴백 동작 확인.
- 키 보안: 저장소 전체에서 `grk_` 형태의 키 값 0건. `/api/health`는 키 존재 여부만 boolean으로 반환.

## 11. 데이터 라이선스 및 고지

- 모든 AI 검색 데이터 출처: **GenRank.com** (API v2). 화면·문서의 ‘1위’ 표시는 GenRank.com 1위 표시 사용 규칙을 따릅니다.
- 시연 영상: Playwright 화면 녹화 + FFmpeg 편집 + AI TTS 내레이션 8구간 + AI 인스트루멘털 1곡. 쓴 도구·자료는 공모전 제출란에 기재.
