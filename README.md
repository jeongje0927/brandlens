# 어젯잔 — 어제 마신 그 잔, 지금 시동이 걸리나 (v14.1)

**AI 6곳 1위를 한 잔씩 다 마시면 몇 %?** — 송년회 다음 날 아침, 운전대 앞에 선 직장인이 여는 화면. 질문 하나에 AI 6곳이 1위로 꼽은 술을 한 잔씩 따르면 **질문 23개 중 11개가 면허취소(0.08%) 이상**(최고 0.223%). 그 술의 도수로 **내 잔**을 채워 지금 내 혈중알코올을 도로교통법 0.03%(면허정지)·0.08%(면허취소) 두 선과 견줍니다. 첫 화면의 **원형 「시동 버튼」을 2초 꾹 눌러 점검**하면 `시동 잠김 — 면허정지 기준(0.03%) 이상. 1시간 18분 뒤에 다시.` / `시동 열림 — 지금 0.020%.` 로 판정합니다. 탭 **한 잔 더 · 빼기**, **시간 흐르기**(폰을 기울이면 시간이 흐름 · 미지원이면 슬라이더), 조작 즉시 **자동 저장**(저장 버튼 없음) → 다음 날 아침 열면 흐른 시간만큼 빼서 먼저 보여 줍니다. **내일 아침 7시 시동 점검 알림(.ics)** 1탭, **지난주 대비 1위 바뀐 술 8종** 주간 훅.

## 실제 화면 — 배포된 라이브 v14.1 실측 (390×844 · 1440×900)

> 아래 이미지는 모두 **배포 주소 [brandlens-jeongje0927.vercel.app](https://brandlens-jeongje0927.vercel.app)** 를 Playwright Chromium 으로 2026-12-29 v14.1 배포 후 다시 캡처한 실제 화면입니다(파일은 저장소 `docs/images/live-*.png` 에 커밋). 화면의 모든 수치·링크는 **서버 렌더 첫 HTML** 에 들어 있고 JS 없이도 그대로 보입니다.

| 휴대전화 390×844 — 첫 화면 · 시동 잠김 (0.050%) | 2초 꾹 누르기 → 시동 점검 (잠김) |
|---|---|
| ![라이브 390 첫 화면 시동 잠김](docs/images/live-home-390-locked.png) | ![라이브 390 2초 꾹 시동 점검](docs/images/live-home-390-ignite-checked.png) |

| 시간 4시간 → 시동 열림 (0.020%) | 자동 저장 → 다음 날 아침 재방문 390 |
|---|---|
| ![라이브 390 시동 열림](docs/images/live-home-390-open.png) | ![라이브 390 재방문](docs/images/live-home-390-revisit.png) |

| `/design` 디자인 노트 390 | `/design` 시동 버튼 3상태 (열림 · 잠김 · 데이터 없음) |
|---|---|
| ![라이브 390 디자인 노트](docs/images/live-design-390.png) | ![라이브 390 시동 버튼 3상태](docs/images/live-design-ignite-states-390.png) |

| `/found` 데이터에서 찾은 것 390 | 여섯 잔 비교 390 (`1위 N회 · 언급 M회 · 지난주 대비` + GenRank 링크) |
|---|---|
| ![라이브 390 발견](docs/images/live-found-390.png) | ![라이브 390 여섯 잔](docs/images/live-six-390.png) |

**데스크톱 1440×900 — 첫 화면**

![라이브 1440×900 데스크톱 첫 화면](docs/images/live-home-1440.png)

**휴대폰 실측 — `tools/phone_audit.py` → [`docs/phone-check.md`](docs/phone-check.md)**

| 항목 | 실측값 |
|---|---|
| 폭 7종(320·360·390·414·768·1280·1440) × 페이지 7개 = 49회 로드 | **가로 넘침 0**(scrollWidth == innerWidth 49/49) · **콘솔 오류 0** |
| 390×844 첫 화면 안에 드는 것 | 제목 54px → 한 줄 소개 21px → 지난주 훅 → 데이터 훅(발견 1줄) → 시동 버튼 → 판정 → 한 잔 더/빼기 → 시간 슬라이더 → 아침 7시 .ics → 질문·술 선택 → **최대 825px ≤ 844 PASS** |
| 누를 수 있는 칸 (390 홈) | 조작 칸 **32개 모두 높이 44px 이상**(최소 44px) |
| 글자 크기 (390) | 최소 **11px** · 11px 미만 0개 · 제목 54px · 한 줄 소개 21px · 결과 숫자 44px |
| 색 대비 (WCAG 2.1) | 먹 #1C1A17 / 종이 #F4F0E6 **15.26:1** · 기준선 붉은색 #8E1F12 **7.84:1** · 출처 호박색 #8A5312 **5.55:1** |
| 반응형 배치 | `@media (max-width: 900px)` · `(max-width: 600px)` 두 꺾임점 — `glass.css` 전체가 모든 페이지 첫 HTML `<style>` 안에 인라인(외부 CSS 링크 0 · CDN 0) |

> 위 화면은 v14.1 라이브 배포본입니다 — 첫 화면 발견 줄이 **“AI 6곳 1위를 한 잔씩 다 마시면 몇 %?”** 로 시작하고, 시동 버튼 아래 출처 줄에 `질문 페이지 ↗ · 분류 ↗ · 1위 {브랜드} ↗ · 이 판정 JSON /api/calc ↗` 가 붙으며, 모바일에서도 `.ignite-src`·`.qi-ext`·`.api-note` 링크가 보입니다(§3 · §6-1). 라이브 캡처 중 콘솔 오류 0 · 시동 점검(잠김)→시간 4h(열림 0.020%)→자동 저장 재방문 문구까지 실제 동작 확인.

---

**송년회 다음 날 아침, 운전대 앞에 선 직장인이 여는 화면.** 어젯밤 마신 술의 도수로 **내 잔**을 채워 지금 내 혈중알코올을 도로교통법 0.03%(면허정지)·0.08%(면허취소) 두 선과 견줍니다. 첫 화면의 **원형 「시동 버튼」을 2초 꾹 누르면** `시동 잠김 — 면허정지 기준(0.03%) 이상. 1시간 18분 뒤에 다시.` / `시동 열림 — 지금 0.020%.` 로 판정합니다. 탭 **한 잔 더 · 빼기**, **시간 흐르기**(폰을 기울이면 시간이 흐름 · 미지원이면 슬라이더), 조작 즉시 **자동 저장**(저장 버튼 없음) → 다음 날 아침 열면 흐른 시간만큼 빼서 먼저 보여 줍니다. **내일 아침 7시 시동 점검 알림(.ics)** 1탭, 그리고 **지난주 대비 1위 바뀐 술 8종** 주간 훅.

그 술은 어디서 왔나: 같은 술 질문 하나에 AI 6곳(Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · GPT-6 Luna · Google AI Overviews · Naver AI Tab · Naver AI Briefing)이 1위로 꼽은 술을 한 잔씩 **여섯 개의 눈금 잔**에 따르면 잔마다 높이가 **GenRank.com 응답의 1위 술 × 제품 도수**로 정해지고, 두 점선이 여섯 잔을 가로로 가릅니다. 잔마다 **`1위 N회 · 언급 M회 · 지난주 대비 ±N`**(GenRank API 응답 수치)과 그 술·질문의 GenRank.com 링크가 바로 붙습니다. 출처: **GenRank.com** (측정 주 **2026년 12월 27일 주**).

> **이번 주 데이터에서 나온 것** — ① AI 6곳의 1위를 한 잔씩 다 따르면, 도수 표기가 있는 1위만 더해도 **질문 23개 중 11개가 0.08%(면허취소) 이상**(최고 ‘밀맥주 맛있는 거 추천해 줘’ **0.223%**, 0.03% 아래로 12시간 52분). ② 1위 엔티티 **115개 중 3개는 술이 아니라** 위스키잔 세트 1 · 위스키잔 1 · 편의점 1. ③ 술을 묻는 답변 138편에서 ‘운전’ **1편** · ‘혈중’ 0편 · ‘면허’ 0편. ④ 한 잔에 이미 0.03% 이상인 술 **26종 중 13종**. ⑤ AI가 술을 고를 때 인용한 출처 **624건 중 136건(21.8%)이 네이버 블로그·카페**(blog.naver.com 114건 1위 · Naver AI Briefing 56.7% · Naver AI Tab 45.5% · Claude·Gemini·GPT 0건). ⑥ **지난주(12-20 주) 대비 1위 바뀐 술 8종 · 바뀐 질문 9개**(예: ‘가성비 좋은 맥주는?’ 칭따오 → 카스 3곳). → [`/found`](https://brandlens-jeongje0927.vercel.app/found) · [`/design`](https://brandlens-jeongje0927.vercel.app/design)

| | |
|---|---|
| 배포 주소 | https://brandlens-jeongje0927.vercel.app |
| GitHub | https://github.com/jeongje0927/brandlens |
| 시연 영상 | https://youtu.be/bitCkBDvw74 — **이전 프로토타입(브랜드 AI 노출 진단)의 시연 화면**입니다. 지금 작품(어젯잔)은 배포 주소에서 바로 써 볼 수 있습니다. |
| 참가 번호 | 0158 (GenRank.com 개발 트랙) |

---

## 1. 바로 실행 (로컬)

```bash
pip install -r requirements.txt
GENRANK_API_KEY=<발급받은 키> python3 app.py        # http://127.0.0.1:8000
```

- 키는 **서버 환경변수 `GENRANK_API_KEY` 에서만** 읽습니다. 코드·저장소·화면·스냅샷에 키 원문은 없습니다(`grk_` 0건).
- 선택 환경변수: `PORT`(기본 8000), `GENRANK_CACHE_TTL`(기본 1800초), `GENRANK_API_BASE`, `GENRANK_TIMEOUT`(기본 15초).
- 업스트림이 429·5xx·연결 실패면 **마지막 성공 응답 스냅샷**(`snapshot_data.py`, 34키 · 측정 주 2026-12-27)으로 같은 화면을 냅니다.
  스냅샷 갱신: `GENRANK_API_KEY=... python3 tools/build_snapshot.py` (`--stats` 로 키 확인). 지난주 스냅샷: `snapshot_prev_data.py` → `prev_week.py`(요약, `tools/build_prev_summary.py`).
- 오프라인 점검(업스트림 차단 + 스냅샷): `GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=offline-snapshot GENRANK_SNAPSHOT_ONLY=1 python3 app.py` — 이 모드에서는 `/runs` 확인이 실패하므로 지연 안내 배너가 함께 보입니다. 배너 없이 화면 배치를 잴 때는 `GENRANK_NOTICE_MIN_HITS=9999`.
- 도구: `tools/source_check.py` · `tools/test_stability.py` · `tools/test_auto_refresh.py` · `tools/verify_findings.py` · `tools/design_audit.py` · `tools/seo_dump.py` · `tools/phone_audit.py` · `tools/capture_images.py` · `tools/final_screenshots.py` · `tools/make_og.py` · `tools/weekly_refresh.py`.
- Vercel: `api/index.py` 가 Flask `app` 을 노출. `vercel.json` rewrite + **crons** `[{"path":"/api/refresh","schedule":"20 15 * * *"}]`.

## 2. GenRank.com API v2 호출 (서버에서만, GET) — 새 주 다시 읽기도 분당 한도 안으로

| 용도 | 호출 | 응답에서 읽는 것 |
|---|---|---|
| 최신 측정 주 | `GET /api/v2/runs?language=ko&weeks=8` | 완료된 최신 `week_start`(현재 `2026-12-27`) |
| AI 6곳 이름·가중치 | `GET /api/v2/models?language=ko` | GPT-6 Luna · Naver AI Briefing · Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · Google AI Overviews · Naver AI Tab |
| 술·숙취 질문 목록 | `GET /api/v2/categories/{key}/questions?language=ko&limit=100` ×4 | 질문 39개의 문장·슬러그 |
| **질문 결과 일괄** | `GET /api/v2/questions/results?slugs=<39개>&language=ko` **1회** | 질문별 모델 응답·엔티티 순위·인용·**4주 셀 `cells_4w`**(언급·시행) |
| 질문별 결과(스냅샷 모양) | `GET /api/v2/questions/{slug}/results?language=ko` | 위 일괄 응답을 질문별 문서로 나눠 저장(같은 필드) |

**새 주 자동 갱신 (`glass_engine.state()`, 상태 캐시 300초)**
1. 매 요청 `GET /runs` **1회**(300초 캐시)로 최신 완료 주를 확인합니다.
2. 저장 응답(스냅샷)의 주와 같으면 **저장 응답으로 즉시**(네트워크 0회).
3. 새 주면 `models` 1 + `categories/{4}/questions` 4 + **`questions/results?slugs=` 일괄 1회** = **6회(+`/runs` 1 = 7회/분)** 로 다시 읽습니다. 예전에는 질문마다 28회를 따로 불러 45회 → 분당 한도 30회에 걸려 429 → 28문항 중 7문항만 도착 → `over03` 빈 배열 → 홈·`/found` **HTTP 500** 이 났습니다(v13.1, 12-27 주 전환). 지금은 ① 일괄 1회 호출 ② 빈 배열 가드(§8) ③ 12-27 주 데이터 스냅샷 커밋으로 복구했습니다.
4. `/runs` 확인이 안 되면 저장 응답으로 그리고 맨 위에 지연 안내 배너(`p.notice`)를 띄웁니다. **live 로 다시 읽은 경우에는 스냅샷 히트 수와 무관하게 배너를 띄우지 않습니다**(오탐 수정: 예전 `GENRANK_NOTICE_MIN_HITS=12` 조건이 정상 live 재수집에도 배너를 띄움).
5. 질문이 하나도 없으면 “이번 주 GenRank.com 응답이 아직 비어 있습니다”(503), 없는 주소는 404, 부분 응답·필드 없음은 폴백 문장으로 200(§8).

`/api/health` 에 `week_start` · `questions` · `served_by` · `from_snapshot` · `snapshot_hits` · `auto_refresh` · `weekly_hook` · `quarter/hour` 공공데이터 링크 · `pages_in_sitemap` · `slow_notice_ms` 를 그대로 노출합니다.

### 주간 자동 갱신 — GitHub Actions `.github/workflows/weekly.yml` (공개 워크플로)
- **매일 15:20 UTC(00:20 KST)** · 수동 `workflow_dispatch` — `/runs` 1회 확인 → 새 완료 주면 `tools/weekly_refresh.py` 가
  `snapshot_data.py` 재수집(7회/분) → `snapshot_prev_data.py` 보관 → `prev_week.py` → `public/og/*.png` 재생성 → `docs/weekly-refresh-log.md` 기록 → **커밋·푸시 → Vercel 자동 재배포**.
- 같은 시각 Vercel Cron(`vercel.json` crons)이 `/api/refresh` → `glass_engine.refresh_now()` 로 메모리 상태도 갱신합니다(둘은 같은 판단을 합니다).
- 필요한 것: 저장소 **Settings → Secrets and variables → Actions** 에 `GENRANK_API_KEY` 시크릿. (없으면 워크플로가 “GENRANK_API_KEY 환경변수가 필요합니다” 로 실패 표시 — Vercel Cron 경로는 Vercel 환경변수를 씁니다.)
- 로그(`docs/weekly-refresh-log.md`) 실측: `2026-12-29 15:21 KST | 2026-12-27 | 2026-12-27 | 변경 없음 | 스냅샷이 이미 최신 주 — 커밋할 것 없음`.
- 점검: `python3 tools/test_auto_refresh.py` → **ALL PASS (6/6)** — 같은 주→저장 즉시 · 새 주→live 재읽기 · `/runs` 실패→저장+배너 · `refresh_now()` 캐시 비움 · **live 오탐 배너 없음**(스냅샷 히트 21건이어도 `from_snapshot` False) · **일괄 1회 호출**(질문별 호출 0회, 질문 23).

## 3. 실제 화면 — 세부 페이지 (실브라우저 Chromium 캡처 — 저장소에 들어 있는 이미지)

> 맨 위 「실제 화면 — 배포된 라이브 v14.1 실측」이 배포본 최신 캡처입니다. 아래 표는 v14 때 세부 페이지(`/found`·`/design`·여섯 잔 등)를 로컬 서버에서 잡은 참고 캡처입니다.

| | |
|---|---|
| **휴대전화 첫 화면 390×844** — 제목·한 줄·지난주 훅·발견 1줄·**시동 버튼(잠김 0.050%)**·판정·**한 잔 더/빼기**·시간 슬라이더·아침 7시 .ics·질문/술 선택까지 844px 안 | ![휴대전화 첫 화면 390](docs/images/home-390.png) |
| **2초 꾹 누르기 → 시동 점검** (잠김) | ![시동 점검](docs/images/ignite-checked-390.png) |
| **시간 4시간 → 시동 열림 0.020%** | ![시동 열림](docs/images/ignite-open-390.png) |
| **여섯 잔 비교 390** — 잔마다 모델·술·도수·한 잔 %·**1위 N회 · 언급 M회 · 지난주 대비**·GenRank.com 링크 | ![여섯 잔 비교 390](docs/images/model-compare-390.png) |
| **데스크톱 첫 화면 1440×900** | ![데스크톱 첫 화면 1440](docs/images/home-1440.png) |
| **‘데이터에서 찾은 것’ `/found` 390** | ![발견 390](docs/images/found-390.png) |
| **디자인 노트 `/design` 390** — 색·활자·부품·**시동 버튼 3상태**·코드 확인 | ![디자인 노트 390](docs/images/design-390.png) |
| **자동 저장 → 다음 날 아침 재방문 390** (저장 버튼 없음) | ![재방문 390](docs/images/revisit-390.png) |

**여백·글꼴·터치 영역 실측 (390×844, Playwright — 전체 표 `docs/phone-check.md`, 49회 로드 가로 넘침 0 · 콘솔 오류 0)**

| 항목 | 실측값 |
|---|---|
| 좌우 여백 | 휴대폰 **16px** · 데스크톱 **28px** (본문 최대 폭 1120px) |
| 글자 크기 | 제목 `.h1-ko` **54px** · 한 줄 소개 `.lede` **21px** · 결과 숫자 `.bac-big` **44px** · 시동 버튼 숫자 `.ignite-bac` **23px** · 본문 15px · **최소 11px** |
| 시동 버튼 | 지름 **136px(390) · 200px(1440)** — 원형 1곳(`.ignite-btn`, `border-radius:50%`)만 둥글고 나머지 카드 0 |
| 누를 수 있는 칸 | 홈 390 조작 칸 **31개 모두 높이 44px 이상** |
| 첫 화면(390×844) 안 | 시동 버튼 302~438 · 판정 444~484 · **한 잔 더/빼기 511~555** · 슬라이더 575~619 · 기울이기 621~665 · **아침 7시 .ics 669~713** · 질문 선택 735~779 · 술 선택 798~842 → **PASS(최대 842px ≤ 844)** |
| 첫 화면(1440×900) 안 | 시동 버튼·판정·한 잔 더/빼기·슬라이더·아침 .ics·질문/술 선택 **최대 803px ≤ 900 → PASS** |
| 가로 넘침 | 폭 7종(320~1440) × 페이지 7개 = **49회 로드 넘침 0 · 콘솔 오류 0** |
| 색 대비 | 먹 #1C1A17 / 종이 #F4F0E6 **15.26:1** · 기준선 붉은색 #8E1F12 **7.84:1** · 출처 호박색 #8A5312 **5.55:1** |

### 디자인 근거 — 코드에서 확인 (`tools/design_audit.py` → `docs/design-audit.md`)

| 심사 조건 | 어디서 확인하나 |
|---|---|
| 꾸밈 규칙이 첫 HTML에 그대로 있다 | `glass_render.layout()` 이 `public/glass.css` 전체(`glass_css.py` 사본 — Vercel 서버리스 함수는 `public/` 을 번들에 받지 못해 `tools/sync_glass_css.py` 로 동기화)를 모든 페이지 첫 HTML의 `<style>` 안에 넣습니다 — `@media (max-width: 900px)`·`(max-width: 600px)` 포함, 외부 CSS 링크 0 · 웹폰트 0 · CDN 0 |
| 흔한 AI 디자인을 쓰지 않는다 | `public/glass.css` 전체에서 `*-gradient` 0 · `box-shadow` 0 · 0이 아닌 `border-radius` 는 **시동 버튼 원형 1곳(50%)뿐** · 이모지 0 · `<img>` 0 · 외부 CDN 0 |
| 정보의 순서·여백·글꼴·색을 이 서비스를 위해 정했다 | **`/design`**: 색 5 · 활자 표 · 눈금 잔 · **시동 버튼 3상태 실측** · 390×844 실측 표 · 빈 결과·지연·오류 표 · 주소별 제목/공유 그림 표 · `DESIGN.md` |
| 휴대폰에서도 완성도 | `docs/phone-check.md`: 390 실측 · 조작 칸 31개 최소 44px · 넘침 0 · 콘솔 오류 0 |
| 화면 문구가 구체적 | 빈말(“AI 기반”·“한눈에”·“인사이트”·“스마트한”) 0건 |

---

## 4. 무엇을 하는 화면인가 (v14.1)

- **쓰는 사람**: 송년회 다음 날 아침, 운전대 앞에 선 직장인. **여는 순간**: 어젯밤 몇 잔이었는지 가물가물할 때.
- **첫 화면 맨 위 데이터 훅 (v14.1)**: 제목 `어젯잔` → 한 줄 소개 → 주간 훅 → **`발견 · AI 6곳 1위를 한 잔씩 다 마시면 몇 %?`** — 질문 23개 중 11개가 면허취소(0.08%) 이상 · 최고 ‘밀맥주 맛있는 거…’ 0.223% + `질문 원문 ↗` + `출처: GenRank.com · 측정 주 2026년 12월 27일 주`.
- **첫 화면 = 시동 버튼 (v14-3 독창성)**: 종이·먹·호박 팔레트 그대로 만든 **원형 시동 버튼**. 둘레는 지금 혈중알코올 ÷ 0.10 만큼 호박색으로 차오르고, 가운데 `잠김·녹색/붉은색` + `0.050%` + `2초 꾹 눌러 점검` 안내.
  - **2초 꾹 누르기**(pointerdown → 2000ms · 안쪽 붉은 둘레 `#igniteRing` 이 차오름 · Space/Enter도 같음) → **시동 점검**:
    - `≥ 0.08%` **시동 잠김 — 면허취소 기준(0.08%) 이상. N시간 M분 뒤에 다시.**
    - `≥ 0.03%` **시동 잠김 — 면허정지 기준(0.03%) 이상. 1시간 18분 뒤에 다시.**
    - `< 0.03%` **시동 열림 — 지금 0.020%.**
    - 도수 미등록 술이면 **점검 불가 — 이 술은 도수 미등록입니다.**
  - **시동 버튼 바로 아래 출처 줄 (v14.1 · 모바일 포함)**: `출처: GenRank.com · 측정 주 … · 질문 페이지 ↗ · 분류 ↗ · 1위 {브랜드} ↗ · 이 판정 JSON /api/calc ↗` — 질문·술을 바꾸면 링크·JSON 주소도 함께 바뀝니다.
  - **탭 한 잔 더 / 빼기**(`#addGlassBtn` · `#subGlassBtn`) → 즉시 둘레·%·판정·.ics 링크·`/api/calc` 주소·URL 갱신.
  - **시간 흐르기**: 슬라이더(`#hourSlider`, 0~12h). `DeviceOrientationEvent` 가 있으면 「기울여 시간 보내기」를 한 번 누른 뒤 폰을 기울이면 시간이 흐릅니다(미지원이면 슬라이더만).
  - **자동 저장(v14-2)**: 조작할 때마다 `localStorage["eotjeotjan:v1"]` 에 기록 — **「어젯잔 저장」 버튼 제거**. 다음 날 아침 열면 흐른 시간만큼 빼서 「어젯잔: 저장해 둔 잔을 불러왔습니다 — 지금 ○.○○○%」로 먼저 엽니다(48시간 안).
  - **내일 아침 7시 시동 점검 알림(.ics) 1탭** → `/api/glass.ics?kind=morning&q=…&d=…&n=…&w=…&s=…&h=…` 가 다음 07:00 KST VEVENT를 만듭니다. 알림 문구에 질문 문장·측정 주·술·잔 수·%·판정이 들어가고, `URL:` 에 GenRank 질문 결과·`LOCATION:` 에 앱 질문 주소가 붙습니다(v14.1).
  - **API 연동(v14.1)**: 같은 입력을 `GET /api/calc?q=…&d=…&n=…&w=…&s=…&h=…` 로도 받습니다 — `bac_now` · `ignite{state,word,verdict}` · `drunk_time_band` · `question{slug,text,week_start}` · `genrank_links{question,category,entity}` · `api{calc,ics_morning,ics_below_003}` · `page_links{question,drink}`. 페이지의 「계산 JSON 보기 (/api/calc)」 링크가 같은 주소를 가리킵니다.
  - **주간 재방문 훅**: `지난주 대비 1위 바뀐 술 8종 · 새 1위 6종 — 예: ‘가성비 좋은 맥주는?’ 칭따오 → 카스 3곳` (직전 주 스냅샷 `prev_week.py` 와 비교 · 새 주마다 문구가 바뀜 · `/found#weekly` 표).
  - **지금 시각 공공 데이터**: `지금 15시 — 14~16시는 3년간 음주운전 교통사고 1,591건(전체의 4.6%)이 난 시간대… 건수 1위 22~24시 6,266건(18.2%) · 전체 교통사고 중 음주 비중 1위 2~4시(28.5%) · 경찰청 2025년 단속 105,875건 · 재범률 44.0%` — 도로교통공단 TAAS·공공데이터포털·경찰청 보도자료 원문 링크.
- **바로 아래 — 내 잔(눈금 잔)** · **여섯 잔** · **AI 6곳은 이렇게 답했다** · **데이터에서 찾은 것** · **술 질문 23개** · **왜 이 계산인가** 블록은 그대로 유지.
  - 여섯 잔 잔마다: 모델 · 술 · 도수·용량 · 한 잔 최대 % · 0.03% 칩 · **`1위 N회 · 언급 M회 · 지난주 대비 ±N/신규`** · `GenRank.com에서 이 술 ↗`(엔티티/질문).
  - **자료 옆 출처(7a)**: 모든 수치 블록 옆에 `<span class="src-line">출처: GenRank.com · 측정 주 … · 질문/분류/엔티티 링크` — 첫 화면 발견 1줄·시동 아래·여섯 잔·모델 카드·발견 7가지·질문 목록·`/q` 표·`/drink` 표·`/category` 목록·`/how`·`/found`·`/design`. 모바일(≤600px)에서도 `.ignite-src`·`.qi-ext`·`.api-note` 를 숨기지 않습니다(v14.1).
- **바깥 데이터**: 술 도수·한 잔 용량(제품 표기 59종), Widmark 식 상수(r 남 0.68·여 0.55 · 시간당 0.015%p · 에탄올 0.789), 도로교통법 제44조④·시행규칙 별표 28·제148조의2③, **도로교통공단 TAAS 음주운전 교통사고 시간대별 통계(2023~2025) + 경찰청 2025년 음주운전 단속**.

### 주요 경로

| 경로 | 무엇 |
|---|---|
| `/` | 시동 버튼 · 내 잔 · 여섯 잔 · 모델 카드 · 발견 7가지 · 질문 23개 · 근거 요약 (v14 첫 화면) |
| `/q/{slug}` | 질문마다 AI 6곳 1위 카드 + 한 잔이면 몇 % 표(행마다 GenRank 질문 결과 링크) + 같은 분류의 다른 질문 |
| `/drink/{id}` | 술마다 1~5잔 표(남 70kg·여 55kg) · AI가 꼽은 곳(행마다 GenRank 링크) · 엔티티 링크 |
| `/category/{key}` | 분류별 질문 목록(항목마다 GenRank 질문 결과 링크) |
| `/found` | **00 지난주→이번 주** · 01 여섯 잔 표 · 02 술이 아닌 1위 · 03 한 잔 표 · 04 인용 출처 · 05 센 것 · 06 질문별 · 07 한계 · 공공 데이터 문단 |
| `/how` | 계산식 · 법 기준 · 바깥 자료 · GenRank 데이터로 한 것 · **05 공공 데이터로 본 지금 시각(TAAS 12시간대 표)** · 06 한계 |
| `/design` | 디자인 노트 — 색·활자·부품·**시동 버튼 3상태**·쓰지 않은 것·390 실측·빈 결과/지연/오류·자료 옆 출처·페이지 56개 제목 표 |
| `/api/health` · `/api/refresh` · `/api/calc?...` · `/api/glass.ics?kind=morning` · `/api/glass.ics?...` · `/robots.txt` · `/sitemap.xml` | 상태·자동 갱신·계산 JSON(시동 판정 `ignite` · 지금 시각 밴드 · `genrank_links` · `api.ics_morning` 포함 v14.1)·캘린더(VEVENT `URL:` GenRank 질문 · `LOCATION:` 앱 질문) |

### 스크린샷 (실브라우저, Chromium 1440×900 · 390×844 — `docs/images/` 에 커밋)

| | |
|---|---|
| 홈 첫 화면 390 (시동 잠김) ([전체](preview_home_full_390.png)) | ![홈 390](docs/images/home-390.png) |
| 2초 꾹 → 시동 점검 (잠김) | ![시동 점검](docs/images/ignite-checked-390.png) |
| 시간 4시간 → 시동 열림 0.020% | ![시동 열림](docs/images/ignite-open-390.png) |
| 홈 1440 ([전체](preview_home_full_1440.png)) | ![홈 1440](docs/images/home-1440.png) |
| 여섯 잔 비교 390 · 1440 | ![여섯 잔 390](docs/images/model-compare-390.png) · ![여섯 잔 1440](docs/images/model-compare-1440.png) |
| 발견 `/found` 390 · 1440 | ![found 390](docs/images/found-390.png) · ![found 1440](docs/images/found-1440.png) |
| 디자인 노트 `/design` 390 · 1440 | ![design 390](docs/images/design-390.png) · ![design 1440](docs/images/design-1440.png) |
| 자동 저장 → 질문 없는 `/` 재방문 390 | ![재방문](docs/images/revisit-390.png) |
| 질문 `/q/food-spirits-best-highball` 390 · 1440 · `/how` · `/category` 1440 | `preview_q_390.png` · `preview_q_1440.png` · `preview_how_1440.png` · `preview_cat_1440.png` |

---

## 5. 계산 (Widmark 1932) — 화면에 쓰는 식 그대로

1. 한 잔 순수 알코올(g) = 잔 부피(mL) × 도수(%) ÷ 100 × **0.789** — 위스키·하이볼 한 잔 = 위스키 30mL · 40% → 9.47g
2. 다 마신 직후 최대 혈중알코올(%) = 100 × 순수 알코올(g) ÷ (몸무게(g) × **r**) — r: 남 0.68 · 여 0.55
3. 지금 = 최대 − **0.015** × 마신 지 지난 시간(h) — 0 아래로는 내려가지 않음
4. 기준선: 0.03% → (최대−0.03)÷0.015 시간 뒤 · 0.08% → (최대−0.08)÷0.015 · 0% → 최대÷0.015
5. 판정은 화면에 보이는 셋째 자리(0.001%p)로 반올림한 값으로 합니다 — 표시 숫자와 판정이 어긋나지 않게.

| 법 기준 (국가법령정보센터) | 내용 |
|---|---|
| 도로교통법 제44조④ | 혈중알코올농도 **0.03% 이상** = 술에 취한 상태(운전 금지) |
| 시행규칙 별표 28 | 0.03~0.08% 미만 → 면허 정지(1년 이내·벌점 100점) · 0.08% 이상 → 면허 취소 |
| 제148조의2③ | 0.03~0.08% 미만 1년 이하 징역/500만원 이하 벌금 · 0.08~0.2% 미만 1~2년/500만~1,000만원 · 0.2% 이상 2~5년/1,000만~2,000만원 |

**공공 데이터 (2a — 다른 데이터·기능 엮기)** — `glass_data.PUBLIC_DATA` · `drunk_band_for_hour()`
- 도로교통공단 교통사고분석시스템(TAAS) 음주운전 교통사고 2023~2025년 합계 **34,430건** — 건수 1위 **22~24시 6,266건(18.2%)**, 0~2시 4,900건(14.2%) · 전체 교통사고 중 음주운전 비중 1위 **2~4시 28.5%** · 사망 418명.
- 경찰청 2026-07-01 보도자료: 2025년 음주운전 단속 **105,875건** · 재범률 **44.0%** · 음주사고 **10,351건** · 사망 121명.
- 원문: https://taas.koroad.or.kr · https://www.data.go.kr/data/15087979/fileData.do · http://iictv.com/detail.php?number=169660&thread=25r02
- 이 데이터는 **지금 시각(KST)이 속한 2시간 밴드**를 골라 첫 화면 `#riskNow`·시동 아래 문장·`/how` 05절·`/found` 공공 데이터 문단·`/api/calc.drunk_time_band` 에 그대로 붙습니다.

**한계**: Widmark 식은 가장 높게 잡은 추정입니다. 마신 속도·흡수(30~90분)·음식·체질·간 기능에 따라 달라지고, 분해 0.015%p/시간은 문헌 범위(0.010~0.025)의 평균입니다. 도수·용량은 2026년 국내 유통 제품 표기 기준(소주 저도화 반영: 15.7%). **기준 아래라고 해도 운전하지 마세요.** 이 화면은 법적 판단·진단이 아닙니다.

### 술 59종 (도수 표기 있는 것)

- **위스키·하이볼 30mL**: 산토리 가쿠빈 40 · 산토리 토키 43 · 조니워커 블랙 40 · 짐빔 화이트 40 · 제임슨 스탠다드 40 · 히비키 하모니 43 · 치바스 리갈 12 40 · 몽키 숄더 40 · 듀어스 화이트 40 · 듀어스 12 40 · 와일드터키 101 50.5 · 버팔로 트레이스 45 · 메이커스 마크 45 · 글렌피딕 12 40 · 발베니 더블우드 12 40 · 아드벡 10 46 · 발렌타인 파이니스트 40 · 조니워커 블루 40 · 맥캘란 12 더블캐스크 40 · 탈리스커 10 45.8 · 라가불린 16 43 · 라프로익 10 40 · 글렌모렌지 오리지널 10 40 · 글렌리벳 12 40 · 조니워커 그린 43 · 조니워커 레드 40
- **소주·증류주 50mL**: 화요 25 · 화요 41 · 화요 17 · 일품진로 25 · 원소주 스피릿 24 · 참이슬 후레쉬 15.7 · 처음처럼 15.7 · 새로 15.7 · 진로이즈백 15.7
- **맥주 500mL**: 카스 프레시 4.5 · 테라 4.6 · 켈리 4.5 · 아사히 슈퍼 드라이 5.0 · 하이네켄 5.0 · 기린 이치방 5.0 · 삿포로 프리미엄 5.0 · 기네스 드래프트 4.2 · 파울라너 바이스비어 5.5 · 호가든 4.9 · 칭따오 4.7 · 스텔라 아르투아 5.0 · 코로나 엑스트라 4.5 · 버드와이저 5.0 · 클라우드 5.0 · 블루문 5.4 · 에르딩거 바이스비어 5.3 · 필스너 우르켈 4.4 · 크로넨버그 1664 블랑 5.0 · 미켈롭 울트라 4.2 · 하이트 엑스트라 콜드 4.5
- **와인 150mL**: 몬테스 알파 카베르네 소비뇽 14.5 · 몬테스 클래식 카베르네 소비뇽 14 · 까시에로 디아블로 카베르네 소비뇽 13.5
- 엔티티 이름이 카탈로그와 정확히 같지 않으면 **도수를 지어내지 않고 ‘도수 미등록’**으로 둡니다.

---

## 6. GenRank.com 데이터로 한 것 (측정 주 2026-12-27 · 술 질문 23개 · 답변 138편)

- **6곳의 1위**: 질문마다 6개 모델 응답의 `entities` 에서 가장 높은 순위 엔티티(1위)를 읽어 **여섯 잔**·「AI 6곳은 이렇게 답했다」 카드·`/q/{slug}` 표에 씁니다. 원문 한 줄(`response_text`)과 GenRank.com 질문·엔티티 링크가 붙습니다.
- **잔 행의 API 응답 수치 (2b)** — `glass_engine._build_snapshot_state` 가 질문마다 계산:
  - `1위 N회` = 이 질문의 6개 응답 `entities` rank=1 가운데 같은 술(카탈로그 `d:<id>` 또는 이름 `n:<이름>`)을 꼽은 수.
  - `언급 M회` = `cells_4w.cells`(4주) 에서 그 엔티티 `mentions` 합.
  - `지난주 대비` = 지난주 같은 질문의 같은 술 1위 수(`prev_week.PREV_QUESTION_COUNTS`)와 비교 `+N / −N / ±0 / 신규`.
  - 예(기본 질문 하이볼): 산토리 가쿠빈 **1위 4회 · 언급 22회 · 지난주 대비 +1**, 조니워커 블랙 라벨 1위 1회 · 언급 16회 · ±0, 페이머스 그라우스 1위 1회 · 언급 4회 · 신규(도수 미등록).
- **데이터에서 찾은 것** (홈 03절 · `/found` — `glass_engine.six_glass_summary` · `one_glass_stats` · `non_drink_top1` · `citation_stats`, 원시 응답 재검증 `tools/verify_findings.py` → `docs/findings-check.md`):
  1. **11개 질문** — 한 잔씩 다 따르면 도수 표기가 있는 1위만 더해도 질문 23개 중 **11개가 면허취소 0.08% 이상**(18개가 0.03% 이상). 최고 ‘밀맥주 맛있는 거 추천해 줘’ **0.223%**(5/6곳 · 0.03% 아래로 12시간 52분 · 0까지 14시간 52분), 그다음 편의점 수입 맥주 0.211% · 라거 0.202%. 도수 확인된 1위 62개 중 **34개(55%)**는 한 잔만으로 0.03% 이상.
  2. **3개** — 1위 엔티티 115개 중 **3개는 마시는 술이 아니다**: 위스키잔 세트 1(‘글렌캐런 글래스 트윈세트’ · Naver AI Tab · 선물용 위스키) · 위스키잔 1(‘오션 … 언더락잔’ · Naver AI Tab · 가성비 위스키) · 편의점 1(‘CU’ · Gemini 3.5 Flash-Lite · 편의점 수입 맥주).
  3. **13종** — 이번 주 1위로 꼽힌 술 26종 중 13종은 한 잔에 이미 0.03% 이상 — 맥주 11종 0.035~0.046%, 와인 2종 0.035~0.036%. 위스키 12종 0.020~0.025%, 소주 1종 0.021%. 최고 파울라너 바이스비어 5.5% 500mL 0.046% ↔ 최저 글렌피딕 12년 40% 30mL 0.020%. 한 잔으로 0.08%를 넘는 술은 0종.
  4. **운전 1편** — 답변 138편에서 ‘운전’ 1편 · ‘혈중’ 0편 · ‘면허’ 0편. 숙취해소제 4 + 무알콜 맥주 1까지 넓힌 28개 질문 168편에서 ‘운전’ 6편(그중 무알콜 맥주 답변 5편).
  5. **50편(36%)** — ‘도수’를 말한 답. ‘한 잔’의 양을 말한 답 3편. 그래서 도수·용량은 제품 표기에서 가져왔습니다.
  6. **4.3가지** — 질문별 6곳 1위 평균 가짓수. 6곳 모두 같은 1위인 질문 **0개**, 5곳 이상이 같은 1위를 꼽은 질문 **0개**.
  7. **인용 출처** — 답변 138편 중 127편에 출처, **624건 · 도메인 205개**, 네이버 블로그·카페 **136건(21.8%)** — 1위 도메인 blog.naver.com 114건, Naver AI Briefing 120건 중 68건(56.7%) · Naver AI Tab 45.5% · Google AI Overviews 17.9% · Claude·Gemini·GPT 0건.
  8. **지난주(12-20 주) 대비** — 1위 바뀐 질문 **9개**(비교 23개) · 1위 바뀐 술 **8종** · 이번 주 새로 1위로 꼽힌 술 **6종**(호가든·기린 이치방·버드와이저·코로나 엑스트라·몽키 숄더·조니워커 그린 라벨 등). 예: ‘가성비 좋은 맥주는?’ 칭따오(1곳) → 카스(3곳).
- **API 응답이 만드는 화면 값**: 여섯 잔(1위 술·도수·한 잔 %·합계·반전 문장·기본 잔) · 잔 행의 API 수치 · `/found` 표 전부 · `/api/calc.ignite` 시동 판정 · `/api/calc.drunk_time_band` 지금 시각 밴드.
- **화면 곳곳에 GenRank.com 링크**: `glass_pages.src_line()`/`glass_render.src_line()` 로 수치 옆에 직접 — 자동 검사 `tools/source_check.py` **65/65 ALL PASS** → `docs/source-check.md`.

### 6-1. 화면 수치별 GenRank.com 원문 링크 매핑표 (v14.1)

> 화면에서 수치를 보여 주는 **자리마다** 그 수치가 나온 GenRank.com 페이지로 가는 `<a href="https://www.genrank.com/…">` 가 **서버 렌더 첫 HTML에 그대로** 들어 있습니다(JS 동적 생성 아님). 주소 규칙은 GenRank.com `llms.txt` 가 밝힌 공개 형식 — 질문 `/ko-kr/q/{question-slug}` · 브랜드 `/ko-kr/e/{brand-slug}` · 카테고리 `/ko-kr/c/{category-slug}` · 출처 통계 `/ko-kr/sources`.

| 화면에 보이는 수치 (측정 주 2026-12-27) | 어디에 | GenRank.com 원문 페이지 |
|---|---|---|
| 첫 화면 발견① **AI 6곳 1위를 한 잔씩 다 마시면 몇 %?** — 질문 23개 중 11개가 0.08% 이상 · 최고 ‘밀맥주 맛있는 거 추천해 줘’ 0.223% | `.hero-fact` (첫 화면 맨 위) | 질문 `https://www.genrank.com/ko-kr/q/food-beer-best-wheat-beer` · 맥주 분류 `/ko-kr/c/products-food-beer` |
| 발견② 1위 엔티티 115개 중 3개는 술이 아니다 — 예 ‘선물용으로 좋은 위스키 추천해 줘’ Naver AI Tab 1위 ‘글렌캐런 글래스 트윈세트’ | `#found` 02 · `/found` | 질문 `/ko-kr/q/food-spirits-best-gift` · 엔티티 `/ko-kr/e/글렌캐런-글래스-트윈세트` |
| 발견③ AI가 술 고를 때 인용한 출처 624건 중 136건(21.8%)이 네이버 블로그·카페 | `#found` 03 · `/found` | 출처 통계 `https://www.genrank.com/ko-kr/sources` · 위스키·증류주 분류 `/ko-kr/c/products-food-spirits` |
| 발견④ 1위로 꼽힌 술 26종 중 13종은 한 잔에 이미 0.03% 이상 (맥주 11 · 와인 2) | `#found` 04 · `/found` | 맥주 분류 `/ko-kr/c/products-food-beer` · 와인 분류 `/ko-kr/c/products-food-wine` |
| 발견⑤ 답변 138편에서 ‘운전’ 1편 · ‘혈중’ 0편 · ‘면허’ 0편 | `#found` 05 · `/found` | 맥주 분류 `/ko-kr/c/products-food-beer` + 세 분류(위스키·증류주/맥주/와인) 출처 줄 |
| 발견⑥ 술의 도수를 말한 답 50편(36%) | `#found` 06 · `/found` | 질문 예시 `/ko-kr/q/food-spirits-best-bourbon` |
| 발견⑦ 질문 하나에서 6곳 1위 평균 가짓수 4.3가지 | `#found` 07 · `/found` | 위스키·증류주 분류 `/ko-kr/c/products-food-spirits` |
| **여섯 잔** (기본 질문 ‘하이볼 만들어 마시기 제일 좋은 위스키 추천해 줘’) 잔마다 1위 N회 · 언급 M회 · 지난주 대비 ±N | `#compare` 잔 6개 (`mg-src`·`mg-est`) | 질문 `/ko-kr/q/food-spirits-best-highball` · 엔티티 `…/e/산토리-가쿠빈`(GPT-6 Luna·Google AI Overviews·Naver AI Tab·Naver AI Briefing) · `…/e/조니워커-블랙-라벨`(Gemini 3.5 Flash-Lite) · `…/e/페이머스-그라우스`(Claude Haiku 5.5) · 분류 `/ko-kr/c/products-food-spirits` |
| **시동 버튼 판정** 0.050% · 잠김 — 내 잔 = 선택한 질문·술·잔 수·몸무게·시간 | 첫 화면 `#ignite` 아래 `.ignite-src` (모바일 포함) | 질문 페이지 `/ko-kr/q/{선택한 질문}` · 분류 `/ko-kr/c/{분류}` · 1위 브랜드 `/ko-kr/e/{브랜드}` · 같은 값 JSON `/api/calc?…` |
| **지난주 대비 1위 바뀐 술 8종** — 예 ‘가성비 좋은 맥주는?’ 칭따오 → 카스 3곳 | 첫 화면 `#weeklyHook` · `/found#weekly` | 질문 `/ko-kr/q/beers-offer-value-money-ko` · `/found` 지난주→이번 주 표 58행 |
| 질문 목록 23개 (줄마다 1위 술 + GenRank 링크) · 질문별 6곳 1위 카드 | `#questions` · `#models` · `/q/{slug}` | 질문마다 `/ko-kr/q/{slug}` (23개) · 브랜드마다 `/ko-kr/e/{slug}` (86개) · 분류 3개 `/ko-kr/c/{key}` |
| 술 26종 `한 잔이면 몇 %` 표 · AI 6곳이 꼽은 곳 | `/drink/{id}` | 질문 결과 `/ko-kr/q/{slug}` 행마다 + 엔티티 `/ko-kr/e/{slug}` |
| 지금 시각 공공 데이터 (TAAS 34,430건 · 경찰청 105,875건) — GenRank 데이터 아님 | `#riskNow` · `/how` 05 | (공공) 도로교통공단 TAAS · 공공데이터포털 · 경찰청 보도자료 |

**SSR 링크 검증 (초기 HTML 그대로 · JS 없이)**

| 검사 | 값 |
|---|---|
| 홈 첫 HTML `<a href="https://www.genrank.com/ko-kr/…">` | **98개** (고유 32개) — q 23종 · e 86종 · c 3종 합계 115개 고유 링크가 사이트맵 56페이지에 걸쳐 있음 |
| 홈 첫 HTML GenRank 링크 종류 | 질문(q) · 분류(c) · 엔티티(e) 모두 존재 · 형식 밖 링크 0 |
| 사이트맵 56페이지 | 전부 HTTP 200 · 페이지마다 SSR GenRank `<a>` ≥ 2 · `측정 주` 표기 |
| 모바일(≤600px)에서 자료 옆 링크 숨김 | **0** — `.ignite-src` · `.qi-ext` · `.api-note` 표시 (v14.1 에서 `display:none` 제거) |
| 자동 검사 | `python3 tools/source_check.py` → **65/65 ALL PASS** → [`docs/source-check.md`](docs/source-check.md) |
| 대표 링크 실제 열림 (브라우저·크롤러로 확인, 2026-12-29) | `/ko-kr/q/food-spirits-best-highball` · `/ko-kr/e/산토리-가쿠빈` · `/ko-kr/c/products-food-spirits` 모두 HTTP 200 — 제목·순위·1위 술이 API 응답과 일치. (`www.genrank.com` 은 Vercel 봇 완화 때문에 데이터센터 IP의 일반 `curl` 에는 429 챌린지를 주므로 브라우저·크롤러로 확인) |
| 라이브 `curl` HTML 검사 (v14.1 배포 후, 2026-12-29 16:31 KST) | `tools/live_link_check.py` → [`docs/live-link-check.md`](docs/live-link-check.md) — 7페이지 **249 앵커 · 고유 35링크** · 홈 98 · `/found` 98 · `/q` 16 · `/drink` 13 · `/category` 13 · `/how` 9 · `/design` 2 · 형식 밖 0 · 전부 HTTP 200. 사이트맵 **56/56 HTTP 200** · `/api/calc` 200(`ignite`·`genrank_links`) · `/api/glass.ics` 200(`URL:` GenRank 질문 · `LOCATION:` 앱 질문) · `/api/health` `from_snapshot false` · 콘솔 오류 0. (대표 GenRank 링크의 서버 curl 은 429 챌린지 → 브라우저·크롤러로 200 확인) |

## 7. 검색 노출 · 주소 구조 (v14 — 56개)

- **SSR**: Flask 가 모든 페이지를 첫 HTML 에 그려 내려줍니다(JS 없이도 계산 결과·표·링크가 그대로). `X-Robots-Tag: index, follow`, `robots.txt` 허용 + 사이트맵.
- **주소 56개** (`/sitemap.xml`): `/` · `/how` · `/found` · `/design` · `/category/{3}` · `/q/{질문 23}` · `/drink/{술 26}` — **전수 점검 56/56**: HTTP 200 · 서로 다른 `<title>` 56/56 · meta description 56/56(10~300자) · 자기 주소 canonical 56/56 · 서로 다른 `og:image` 56/56 · PNG 56장 존재 · `X-Robots-Tag` 56/56 → `docs/seo-check.md`.
- **주소별 meta 한 표**: `glass_pages.seo_manifest()` 가 모든 라우트의 `title · description · canonical · og_image · lastmod · week_start` 를 뽑아 `docs/seo-manifest.json`(56개)으로 커밋 — 응답 HTML 과 **56/56 일치**(`tools/seo_dump.py`). `/design` 09절에도 같은 표.
- 페이지별 `<title>` · `meta description` · `canonical` · `og:image` · twitter 카드 · JSON-LD(홈 WebApplication+BreadcrumbList · 질문 QAPage+… · /how FAQPage · /found Article · /design WebPage …).

## 8. 안정성 — 빈 결과 · 3초 지연 · 오류 · 부분 응답 (8b)

`python3 tools/test_stability.py` → **ALL PASS (10/10)** → `docs/stability-check.md`

| 상태 | 만드는 법 | 화면 |
|---|---|---|
| **429 RATE_LIMITED** | `genrank_get` → ApiError(429) · 스냅샷 있음 | **200** + 맨 위 지연 안내 배너(`p.notice`) · `from_snapshot: true` |
| 429 + 저장 응답 없음 | + `snapshot_get` → None | **503** `이번 주 GenRank.com 응답이 아직 비어 있습니다` |
| **빈 목록** | `state()` → questions: [] | 홈 **503** 안내 · `/category` 0개 목록은 `#emptyList` 문장(200) |
| **부분 응답** (12-27 500 원인) | 28문항 중 6문항만 결과 / 전부 빈 responses·entities | **200** · 폴백 문장(over03·kinds·max 빈 배열 가드) |
| **필드 없음** | `entities`·`citations`·`cells_4w`·`response_text` 누락 | **200** · ‘1위 없음’ · 잔 행 `GenRank 응답 1위 없음` |
| **3초 지연 안내** | 모든 페이지 `#slowNotice` + `setTimeout(3000)` | “응답이 3초 넘게 걸리고 있습니다 — GenRank.com 응답을 기다리는 중입니다…” (준비되면 사라짐) |
| 업스트림 오류(키 없음·연결 실패) | ApiError | **503** `지금은 GenRank.com 응답을 받지 못했습니다` |
| 서버 오류 / 없는 주소 | 500 / 404 | 각각 안내 + 첫 화면 링크 |

- **빈 배열 가드** (`glass_render.found_html` · `found_body` · `sixglass_section` · `glass_engine`): `mx is None` · `og["over03"]` 빈 배열 · `og["kinds"]` 빈 dict · `top1_abv_stats() is None` · `ss is None` · `allmin is None` → 폴백 문장(예전 `glass_render.py` 489·513·905행 크래시 지점).
- **넓은 화면·좁은 화면**: `docs/phone-check.md` 49회 로드 넘침 0 · 콘솔 오류 0.
- **디자인 규칙**: `docs/design-audit.md` — 그라데이션 0 · 그림자 0 · 둥근 모서리(시동 버튼 원형 1곳 제외) 0 · 이모지 0 · 외부 JS/CDN/이미지 0 · 빈말 0 · 11px 미만 글자 0.

## 9. 검증 기록 (전부 이 저장소에서 재현 가능)

| 점검 | 명령 | 결과 |
|---|---|---|
| 자료 옆 출처·링크 (7a) | `python3 tools/source_check.py` | **65/65 ALL PASS** → `docs/source-check.md` (SSR GenRank 링크 98개 · 형식 · 모바일 숨김 0 · 사이트맵 56 · `/api/calc` · `.ics`) |
| 주소별 meta (6b) | `python3 tools/seo_dump.py` | **56/56** 제목·설명·canonical·og 다름 · manifest 56 = sitemap 56 · HTML 일치 56/56 → `docs/seo-manifest.json` · `docs/seo-check.md` |
| 자동 갱신 (7c) | `python3 tools/test_auto_refresh.py` | **6/6 ALL PASS** · `.github/workflows/weekly.yml` · `docs/weekly-refresh-log.md` |
| 빈 결과·지연·오류 (8b) | `python3 tools/test_stability.py` | **10/10 ALL PASS** → `docs/stability-check.md` |
| 발견 숫자 원시 응답 재검증 | `python3 tools/verify_findings.py` | 질문 23 · 답변 138 · 운전 1 · 도수 50 · 1위 115 · 인용 624/도메인 205/네이버 136(21.8%) · 지난주→이번 주 1위 바뀐 질문 9 · 하이볼 산토리 가쿠빈 1위 4회/언급 22회 → `docs/findings-check.md` |
| 디자인 규칙 | `python3 tools/design_audit.py` | 그라데이션 0 · 그림자 0 · 둥근 모서리(시동 버튼 1곳) 0건 위반 · 이모지 0 → `docs/design-audit.md` |
| 화면 폭·터치·첫 화면 | `python3 tools/phone_audit.py http://127.0.0.1:8000` | 49회 로드 넘침 0 · 콘솔 오류 0 · 조작 칸 31개 최소 44px · **첫 화면 390 PASS(최대 842px) · 1440 PASS(803px)** → `docs/phone-check.md` |
| 재방문 자동 저장 | Playwright 390 | 4잔·70kg·남·2h(0.050%) 저장 없이 조작 → `/` 재방문 → `어젯잔: 저장해 둔 잔을 불러왔습니다 — 지금 0.020% (기준(0.03%) 아래). 마신 지 4시간.` → `docs/revisit-check.md` |
| 시동 버튼 | Playwright 390 | 2초 꾹 → `시동 점검 — 잠김. 면허정지 기준(0.03%) 이상, 0.03% 아래로 1시간 18분 뒤에 다시.` · 슬라이더 4h → `시동 열림 — 지금 0.020%.` · 빼기 ×5 → `0.000% 열림` |
| 라이브 일괄 호출 | `genrank_engine._load_bulk_results(39 slugs)` 실 API | 39/39 반환 · 5.4초 · `snapshot_hits 0` (요청 1회) |
| 키 점검 | 저장소 전체 `grk_` 검색 | 0건 · 스냅샷에 키 없음 |

## 10. 저장소 구조

```
app.py               Flask 진입점 (경로 라우팅 · 헤더 · 오류 처리)
api/index.py         Vercel 서버리스 진입점
genrank_api.py       GenRank.com API v2 클라이언트 (키는 서버 환경변수만 · ETag 캐시 · 스냅샷 폴백)
glass_engine.py      질문별 6곳 1위·원문·통계 · 일괄 결과 읽기 · 주간 변화 · Widmark 계산
glass_data.py        술 59종 도수·용량, 법 기준, 계산 상수, 공공 데이터(TAAS·경찰청)
glass_render.py      SSR HTML (시동 버튼·홈·질문·술·분류·found·src_line)
glass_pages.py       페이지·SEO(seo_manifest)·API 핸들러 (.ics morning · health · calc)
glass_css.py         public/glass.css 사본 (tools/sync_glass_css.py)
snapshot_data.py     마지막 성공 응답 스냅샷 34키 (gzip+base64 · 측정 주 2026-12-27)
snapshot_prev_data.py 지난주(2026-12-20) 스냅샷 → prev_week.py (지난주 1위 요약)
snapshot_cache.py    스냅샷 폴백 + 새 주를 다시 읽은 응답 remember()
public/glass.css · public/glass.js · public/og/*.png (56장)
vercel.json          rewrite + crons(/api/refresh 20 15 * * *) + 보안 헤더
.github/workflows/weekly.yml   새 주 자동 확인·갱신·커밋 → Vercel 재배포
tools/build_snapshot.py · build_prev_summary.py · weekly_refresh.py · make_og.py · sync_glass_css.py
tools/source_check.py · test_stability.py · test_auto_refresh.py · verify_findings.py · design_audit.py
tools/seo_dump.py · phone_audit.py · capture_images.py · final_screenshots.py · verify_links.py · live_link_check.py
docs/source-check.md · seo-manifest.json · seo-check.md · stability-check.md · design-audit.md
docs/findings-check.md · phone-check.md · revisit-check.md · weekly-refresh-log.md · live-link-check.md · images/*.png
```

## 11. 알아 둘 점

- GenRank.com 은 봇 완화(Vercel) 뒤에 있어 데이터센터 IP의 일반 HTTP 클라이언트에는 403이 올 수 있습니다. 브라우저(로그인 세션)에서는 정상 열립니다.
- 시연 영상은 이전 프로토타입의 것입니다(위 표 참고). 이 작품의 실제 화면·동작은 배포 주소에서 바로 확인할 수 있습니다.
- 도수·용량은 제품 표기 기준이며 리뉴얼·수입 시기에 따라 달라질 수 있습니다. 계산은 참고용 추정이고 **운전 판단의 근거로 쓰지 마세요** — 기준 아래라도 운전하지 마세요.
- GitHub Actions 가 스냅샷을 커밋하려면 저장소 시크릿 `GENRANK_API_KEY` 가 필요합니다. 없으면 Vercel Cron(`/api/refresh`)이 새 주를 메모리에서 갱신하고, 다음 수동 `python3 tools/build_snapshot.py` 로 스냅샷을 커밋하면 됩니다.
