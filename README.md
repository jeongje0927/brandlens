# BrandLens Allocator — 주간 변동 원인 추적 · AI 검색 마케팅 예산 배분 시뮬레이터

![BrandLens Allocator — 1440×900 첫 화면: 히어로 → 주간 변동 띠 → 예산 입력기·배분표(위쪽 590px) → 발견 6 → #diff](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_allocator.png)

![주간 변동·원인 출처 추적 (/diff) — 질문별 이탈·진입, 원인 인용 도메인, 경쟁 브랜드 diff, 배분 연결, 다시 찾아올 이유](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_diff.png)

![이번 주 AI 검색 발견 리포트 (/findings) — 교차 집계 6종 · 근거 API 경로·측정 주 명시](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_findings.png)

![휴대폰 390×844 — 첫 화면](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_mobile.png)

![휴대폰 390×844 — 주간 변동·원인 추적 (/diff) · 발견 리포트 (/findings)](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_diff_mobile.png)

![지역 상권별 AI 추천 온도차 · 권장 지역 예산 (/regions)](https://raw.githubusercontent.com/jeongje0927/brandlens/main/preview_region.png)

> **출처: GenRank.com** — 모든 AI 검색 지수·언급·인용 데이터는 [GenRank.com](https://www.genrank.com) **API v2**(`https://www.genrank.com/api/v2`)에서 제공됩니다.
> 「GenRank 개발·영상 공모전 2027」 개발 트랙 출품작 (참가 번호 0158) · 체험: **https://brandlens-jeongje0927.vercel.app** · 소스: https://github.com/jeongje0927/brandlens · 시연: https://youtu.be/bitCkBDvw74
> 화면 디자인 명세(색·글꼴·배치·실측): **[DESIGN.md](DESIGN.md)** · GenRank.com 개별 링크 49개 검증: **[link_check_report.md](link_check_report.md)**

**매주 월요일 오전 9시**, 주간 마케팅 회의 15분 전. 1인·소규모 F&B/프랜차이즈 브랜드 마케터·대표가 이번 주 홍보 예산(예: 200만 원)을 어디에 쓸지 정할 때 여는 도구입니다.
GenRank.com API v2 실측 데이터로 **① 이번 주 추천이 왜 바뀌었는지(주간 변동·원인 출처 추적) ② 이 서비스에서만 알 수 있는 발견 6 ③ 주간 예산 배분표**를 만들고, 화~금 실행 캘린더(`.ics`)·매체별 PR 브리프(`.md`)·매주 월요일 09:00 변경 알림(`.ics`)에 반영합니다.
첫 화면 첫 HTML(서버 렌더, `curl`로 확인 가능)에 **예산 입력기**(스타벅스 · 200만 원 · 빠진 출처 메우기)와 **이번 주 변동 띠**가 1440×900 한 화면에 들어옵니다.

---

## 1. 첫 화면 구성 (1440×900 실측 — `preview_allocator.png`)

| 순서 | 섹션 | 1440×900 실측 |
|---|---|---|
| ① | 마스트헤드 — 로고 · 내비 4개(예산 배분/발견 리포트/주간 변동/지역 상권) · `측정 주: 2026년 12월 20일 주 · 완료` · `■ 출처: GenRank.com` · KO/EN | top 0 → 65px |
| ② | 히어로 — "매주 월요일 오전 9시, 이번 주 홍보 예산 **200만 원**을 어디에 쓸지 정하는 배분표" + 누가/언제 1줄 + 브랜드 검색 + 우측 `스타벅스 · 200만 원 배분 요약` 표(매체 1,200,000원 60% / 지역 400,000원 20% / 경쟁사 400,000원 20% = 2,000,000원) | top 65 → 311px |
| ③ | **주간 변동 띠 `#weekly-change`** — `WEEKLY DIFF & CAUSE · 2026-12-13 → 2026-12-20 · 출처: GenRank.com` / "이번 주 추천은 왜 바뀌었나 — 질문 8개 중 5개 언급(전주 6개) · 이탈 1·진입 0·하락 3·상승 1 · 하락 원인 ‘가장 좋은 커피 브랜드는?’ 5→4개 서비스" / 새 인용 도메인·새 경쟁 브랜드 / 버튼 `매주 월 09:00 변동 알림 (.ics)` · `주간 변동·원인 추적 전체 →` | top 315 → 408px |
| ④ | **배분 시뮬레이터 `#allocator-wrap`** — 키커 → "스타벅스 · 주간 예산 200만 원 배분표" → **입력기**(50/100/200/500만 버튼·슬라이더·직접 입력 + 목표 3종 카드) → 01 예산 배분 총합 표(1,200,000 / 400,000 / 400,000 = 2,000,000원) → 매체 5·지역 5·질문 4 상세 → 실행 버튼(`.ics`·`.md`·링크 복사·배분 저장) → 계산식 | top 418px · **입력기 485 → 590px (< 900 ✓)** · 총합 표 ~610 → 900px |
| ⑤ | **이번 주 AI 검색 발견 6** — 3열 괘선 그리드, 테라코타 번호 01–06, 세리프 헤드라인, 3칸 통계, 모노 근거 줄(`근거: GET /sources?language=ko&limit=100 · 측정 주 2026-12-20 · 출처: GenRank.com`) | top 2026 → 2395px |
| ⑥ | **주간 변동·원인 추적 `#diff`** — 4지표 스트립 → 질문별 변동 표 → 원인 추적 2단 카드(하락·상승) → 원인 도메인 유입/이탈 → 지역 변동 → "다음 주에도 다시 찾아올 이유"(비교 저장 · 알림 `.ics` · 공유 링크 · 스냅샷 `.md`) | top 2425px~ |

- `scrollWidth = clientWidth = 1440` (가로 넘침 0px) · 콘솔 오류 0 · 문서 높이 7,876px.
- 390×844: 홈 `390 = 390`(높이 15,277px), `/diff`·`/findings`·`/regions` 모두 390 = 390, 콘솔 오류 0.
- **디자인**: 종이 `#FAFAF7` · 잉크 `#18181B` · 괘선 `#E4E4E7` · 딥 포레스트 `#14532D` · 딥 테라코타 `#C2410C`. 그라데이션·유리효과·그림자·이모지·둥근 카드 0, 1px 괘선 + 세리프 제목 + 모노 수치(`tabular-nums`)의 금융·신문 리포트 레이아웃. 토큰·글꼴·반응형(≤1080/≤960/≤720/≤420px)·인쇄 규칙·빈 결과/오류 문구는 **[DESIGN.md](DESIGN.md)** 와 `public/styles.css`(1–50행 토큰, 862행~ v4·v5 컴팩트) · `public/responsive.css` 에 있습니다.
- 반응형: ≤1080 발견 3→2열·변동 스트립 4→2열, ≤960 히어로 1열·`.home-change` 세로 배치, ≤720(390) 내비 숨김·발견 1열·목표 카드 1열·버튼 100% 폭, 표는 `.table-scroll`(overflow-x:auto) 안에서만 가로 스크롤. 인쇄 시 버튼·입력기 숨김.

## 2. 무엇이 새로운가 — 이번 주 목표(70점대)를 겨냥한 세 가지

| 6차 감점 항목 | 6차 | 이번 버전의 대응 |
|---|---|---|
| 독창성 — "놀랄 만큼 새롭다" 0.8/5 · "다른 참가작과 다른 결과" 1/2 | 3.8 | **Weekly Diff & Cause Tracer**(`diff_tracer.py`) — 단순 예산 계산기가 아니라 **"이번 주 AI 추천이 왜 바뀌었나 → 원인 인용 도메인·경쟁 브랜드 diff → 배분 재조정"** 까지 한 흐름. 첫 화면 직후 띠배너 + `/diff` + `#diff`, 비교 저장·알림 `.ics`·공유 링크(`?week=&prev=`)·스냅샷 `.md` |
| 데이터의 새 쓰임 — "뉴스급 발견" 0.8/5 | 5.8 | **발견 리포트 6**(`findings.py`, 홈 + `/findings`) — 카테고리·출처·지역·질문·AI 서비스 6종 매트릭스 교차 집계. 모든 수치에 근거 API 경로·측정 주·`출처: GenRank.com` 표기 |
| 디자인 — "화면 증거·완성도" 1.7/5 | 6.7 | 실측 스크린샷 7장(1440×900·390×844) README 최상단 raw URL + **DESIGN.md**(토큰·글꼴·배치·실측 치수·반응형 명세) |
| GenRank.com 연결 — "누를 수 있는 링크인지 확인 안 됨" 4.2/5 | 9.2 | 렌더되는 **개별 링크 49개(e/ 15 · c/ 9 · q/ 25)** 수집·검증 스크립트 `tools/verify_links.py` → `link_check_report.md`, 실브라우저 200 확인 |
| 안정성 — 빈 결과/실패 안내 2.5/3 | 9.5 | 빈 결과·3초 지연 배너·25초 타임아웃·429/5xx별 안내+재시도, **최신 스냅샷(ko·en 87키, 측정 주 2026-12-20)** 폴백 + 빌더 `tools/build_snapshot.py` |
| 사용자와 문제 — "다시 찾아올 이유" 3.3/5 | 8.3 | 첫 화면 예산 입력기 즉시 사용 + 비교 저장·변경 알림 `.ics`(매주 월 09:00 반복)·공유 링크·`.md` 스냅샷 |

## 3. 주간 변동·원인 출처 추적 — `diff_tracer.py` (`compute_weekly_diff` 325행 · `render_diff_html` 587행)

전주 판(기본 `completed_weeks()[1]` = 2026-12-13)과 이번 주 판(2026-12-20)을 비교합니다. `?week=&prev=` 로 다른 인접 주 쌍을 복원할 수 있습니다(완료 주 목록 안에서만 허용).

1. **카테고리 순위 변동** — `rankings.previous_rank` → 브랜드 순위·상승/하락 상위.
2. **질문별 변동** — 활성 질문(최대 16개)마다 `GET /questions/{slug}/history?entity={brand_id}&weeks=4` → 서비스별/교차 모델 주별 상태를 만들고 `이탈/진입/하락/상승/순위 하락/순위 상승/유지/무응답` 판정. 이탈·진입 서비스 개별 카운트 + 순위 prestige 로 하락·상승 우선순위를 정합니다.
3. **원인 출처 추적(Cause Tracer)** — 가장 크게 하락·상승한 질문 각각에 대해 `GET /questions/{slug}/results?week=W1` vs `week=W0` 비교:
   - 서비스별 브랜드 순위 변화(이탈/진입/순위), 그 서비스 응답에 **새로 인용된 도메인 · 사라진 도메인 · 새로 등장한 경쟁 브랜드**
   - 전체 **신규 인용 도메인(유입) · 인용 이탈 도메인 · 새 경쟁 브랜드**
   - **배분 연결**: 신규 인용 도메인이 주간 배분표 02 매체 예산에, 질문이 04 공략 예산에 배정된 금액(`domain_budget_links`·`question_budget`)
4. **원인 도메인(카테고리·전국)** — `categories/{key}/citations?week=W1` vs `week=W0` 유입/이탈 top 5, `/sources` 전국 top 100 증감.
5. **지역 상권 주간 변동** — 약세·강세 4개 지역의 `questions/{region-slug}/results?week=W0` vs 이번 주 배치 → 주간 노출률·변동%p·전주/이번 주 지역 1위.
6. **다음 주에도 다시 찾아올 이유**
   - **이번 주 비교 저장** — `data-action="save-diff"` → `localStorage['bl_diff_saved'] = {brand, week, prev, ts}`
   - **변경 알림 `.ics`** — `GET /api/diff.ics?brand=스타벅스&language=ko` → 매주 월요일 09:00 `RRULE:FREQ=WEEKLY;BYDAY=MO` 반복 + 15분 전 VALARM, 이번 주 변동 요약(09:05)·하락·상승 원인 추적(09:15) 일정.
   - **공유 링크 상태 복원** — `/diff?brand=스타벅스&week=2026-12-20&prev=2026-12-13`, `/?week=2026-12-20&prev=2026-12-13#diff`
   - **비교 스냅샷 `.md`** — `GET /api/diff?…&format=md` → `brandlens-weekly-diff-…-2026-12-20.md`
- JSON: `GET /api/diff?brand=…&language=ko[&week=&prev=&budget=&goal=]` (200, 42.8KB). `/diff` SSR 페이지(`page_diff` 913행)와 홈 `#diff` 섹션(`ssr_views.py`·`app.js` `homeChangeHtml`·`renderHome`)이 같은 HTML을 사용합니다.

### 이번 주(2026-12-13 → 2026-12-20) 실제 결과 발췌
- **질문 8개 중 5개 언급(전주 6개) — 이탈 1 · 진입 0 · 하락 3 · 상승 1**, 카테고리 순위 1위 유지(518개 중)
- **하락 원인 — ‘가장 좋은 커피 브랜드는?’**: 5개 → 4개 서비스. **Claude Haiku 5.5 7위→이탈**(새 인용 homegrounds.co·foodnetwork.com·en.wikipedia.org, 새 경쟁 La Colombe·Peet’s Coffee), **GPT-6 Luna 2위→이탈**(새 인용 fritz.co.kr·coffeelibre.kr, 새 경쟁 프릳츠·커피리브레), Naver AI Tab 진입→1위.
- **상승 요인 — ‘드립백 커피 맛있는 브랜드 추천해 줘’**: 2개 → 3개 서비스. Claude Haiku 5.5 진입→1위, Naver AI Tab 9위→2위. 신규 인용 kurlyglobal.com·**food.daily.co.kr**·costco.co.kr → **배분 연결: food.daily.co.kr → 02 매체 예산 30만 원 · 이 질문 → 04 공략 예산 20만 원**
- **원인 도메인(카테고리 인용)**: 유입 kin.naver.com +4 · kurly.com +3 · clien.net +2 · food.daily.co.kr +2 / 이탈 blog.naver.com −3 · news.jkn.co.kr −3 · nespresso.com −3
- **지역 상권 주간 변동**: 부산 해운대구 0.0%→7.7%(+7.7%p) 외 3곳 · **전국 인용 상위 100 주간 증감**: genrank.com +420, kin.naver.com +224 … youtube.com −679, instagram.com −566

## 4. 이번 주 발견 리포트 6 — `findings.py` (`compute_findings` 218행 · `render_findings_html` 498행)

홈(배분 시뮬레이터 아래, `findings-wrap`)과 **`/findings`**(`page_findings` 862행, 전체 표)에 같은 계산 결과를 그립니다. 6종의 입력과 판정:

| # | id | 발견 | 교차 집계 방법 | 근거 API 경로 |
|---|---|---|---|---|
| 01 | `surface-bias` | AI 서비스별 인용 쏠림 — 인용 답변 중 1위 도메인 비율 최고·최저·격차 | 전국 `/sources`의 `surfaces`(asked·answers·cited_answers) × `domains[].by_model` | `GET /sources?language=ko&limit=100` |
| 02 | `source-shift` | 전국 인용 도메인 주간 증감(급증·급감·신규 진입) | 상위 100개 도메인 응답 수 `week=W1` vs `week=W0` | `GET /sources?…&week=2026-12-20` · `week=2026-12-13` |
| 03 | `source-dependency` | 브랜드별 출처 의존도 위험 지수(단일 도메인 의존율·상위 3개·위험도) | 카테고리 상위 5개 브랜드의 `entities/{id}/graph.sources` 합산 | `GET /entities/{id}/graph` ×5 (최근 4주) |
| 04 | `regional-blind` | 전국 1위인데 지역 상권 4주 0% 사각지대 | `regions_gap`(지역 질문 13곳 배치) × 전국 노출률 | `GET /regions` · `GET /questions/results?slugs=places-cafes--…` |
| 05 | `zero-citation-media` | 카테고리 최다 인용인데 우리 답변엔 0회인 매체 + 배분 예산 | `source_gap`(카테고리 인용 도메인 − 브랜드 답변 인용) × `allocation.channels` | `GET /categories/{key}/citations` · `GET /entities/{id}/graph` |
| 06 | `surface-top1-split` | 6개 AI 서비스가 가장 많이 부른 브랜드가 갈린다 + 서비스별 브랜드 노출률 격차 | `matrix.rows × surfaces` 언급 점유율·서비스별 1위·브랜드 노출률 | `GET /categories/{key}/matrix?limit=10&pin=…` |

### 발췌 (2026-12-20 주 · 동적 계산, 아래는 2026-12-22 캡처 기준)
1. **Naver AI Briefing 인용 답변의 86.5%가 blog.naver.com 한 곳** — 가장 분산된 Claude Haiku 5.5(14.6%)의 5.9배.
2. **전주 대비 인용 급감 youtube.com −679·instagram.com −566 — 급증 genrank.com +420·kin.naver.com +224.**
3. **스타벅스 답변 인용의 16.6%가 blog.naver.com 한 곳** — 커피 상위 5개 브랜드 중 단일 도메인 의존 1위(최저 프릳츠 8.3%).
4. **커피 1위/518인데 지역 상권(카페 및 베이커리) 13곳 중 7곳은 4주 노출 0%** — 경기 성남시 분당구·광주광역시·부산광역시·서울 강남구·서울 마포구 등.
5. **food.daily.co.kr는 카테고리 인용 응답 4개·질문 4개인데 스타벅스 답변 인용은 0회** — 배분표 02에서 30만 원 배정.
6. **‘커피’ 최근 4주 언급 매트릭스에서 6개 AI 서비스가 가장 많이 부른 브랜드는 3곳** — 스타벅스 4곳(최고 Gemini 34.4% vs 최저 GPT-6 Luna 9.4%), 프릳츠(GPT-6 Luna), 모모스커피(Naver AI Briefing).

각 발견은 **headline(숫자 포함) · body · stats 3개 · evidence(API 경로 · 측정 주 · 출처: GenRank.com)** 를 갖고, `/findings` 에서는 표(서비스 6행·브랜드 5행·지역·매체·매트릭스)까지 붙습니다. `/api/home` JSON에도 `findings`(`items`·`html`)가 들어가 JS 홈 렌더·언어 전환 때도 동일하게 그립니다.

## 5. 배분 시뮬레이터 — `allocator.py` · `GET /api/allocate`

- **입력**: 주간 예산 프리셋 50/100/200/500만 원 · 슬라이더 · 직접 입력(1,234,567원까지 **합계 정확**: 310,000 + 744,567 + 180,000 = 1,234,567원 실측) × 목표 3종(빠진 출처 메우기 60/20/20 · 약세 지역 상권 공략 25/60/15 · 경쟁사 역전 30/15/55).
- **출력**: 매체(도메인) 5곳 · 지역 상권 5곳 · 경쟁사 역전 질문 4개에 원 단위 배분. 버킷별 합계 = 예산.
- **데이터**: `categories/{key}/citations` · `entities/{id}/graph` · `regions` · `questions/results`(지역 질문 배치) · `entities/{id}`. 계산식·입력 API는 배분표 하단에 공개.
- **실행**: `.ics` 주간 캘린더(`/api/calendar.ics`)·`.md` 매체별 PR 브리프(`/api/brief?format=md`) 첫 장에 버킷 예산·지역 타깃·항목별 배정 금액 자동 반영, `/regions` 표에 '권장 주간 예산' 열.
- **첫 화면 SSR**: 스타벅스 · 200만 원 · 빠진 출처 메우기 기본 시나리오(매체 1,200,000 / 지역 400,000 / 역전 400,000원).

## 6. 쓴 GenRank.com API v2 경로와 호출 코드

**`genrank_api.py` → `genrank_get(path, params, ttl)`** (87행, 요청은 116행) — 모든 GenRank.com 호출이 지나는 유일한 함수:

```python
GENRANK_BASE = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")   # 38행

def genrank_get(path: str, params=None, ttl: int | None = None):        # 87행
    ...
    resp = requests.get(f"{GENRANK_BASE}/{path}", params=pairs,          # 116행
                        headers={"Authorization": f"Bearer {key}", ...},  # 키는 os.environ["GENRANK_API_KEY"]에서만
                        timeout=UPSTREAM_TIMEOUT)
```

- **캐시·갱신**: `ETag(If-None-Match) + TTL 메모리 캐시`(기본 1800s), 304 재사용, 429/5xx는 만료 캐시·스냅샷으로 저하. `latest_week()`(202행)가 `genrank_get("runs", {"language": lang, "weeks": 8})`로 **최신 완료 측정 주**를, `completed_weeks()`(254행)가 **완료 주 목록(최신순)** 을 읽습니다. Vercel CDN `Cache-Control: public, s-maxage=1800, stale-while-revalidate=86400`.
- **호출 경로 전체**:
  - 진단·배분: `GET /runs` · `GET /models` · `GET /categories` · `GET /categories/{key}` · `GET /categories/{key}/questions` · `GET /categories/{key}/rankings` · `GET /categories/{key}/matrix` · `GET /categories/{key}/citations` · `GET /categories/{key}/graph` · `GET /categories/{key}/history` · `GET /entities/search` · `GET /entities/{id}` · `GET /entities/{id}/overview` · `GET /entities/{id}/graph` · `GET /questions/{slug}/results` · `GET /questions/results` · `GET /regions`
  - **발견 리포트**: `GET /sources`(서비스별 인용 답변·도메인 상위 100, `week=` 전주 비교) · `GET /categories/{key}/matrix` · `GET /entities/{id}/graph` · `GET /categories/{key}/citations` · `GET /regions` + `GET /questions/results`
  - **주간 변동·원인 추적**: `GET /categories/{key}/rankings` · `GET /questions/{slug}/history?entity={id}&weeks=4` · `GET /questions/{slug}/results?week=W1` vs `?week=W0` · `GET /categories/{key}/citations?week=W1` vs `week=W0` · `GET /sources?week=W1` vs `week=W0` · `GET /questions/{region-slug}/results?week=W0`
- API 키: `GENRANK_API_KEY` 환경변수에서만 읽습니다(`_api_key()`). 코드·저장소·HTML·JS·`vercel.json`·`snapshot_data.py`에 키 원문 없음(응답 본문만 압축). `/api/health`는 키 존재 여부 boolean만 반환.

## 7. 안정성 — 느린 응답 배너 · 타임아웃 · 빈 결과 · 오류 · 재시도 · 스냅샷 폴백

- **3초 초과 지연 배너**: `public/app.js` 10~11행 `SLOW_MS = 3000`, `SLOW_TEXT = 'GenRank API 응답을 불러오는 중입니다 — 서버 캐시 확인 중…'`, 26행 `armSlowBanner()`, **43행 `api()`** 가 요청 시작 시 3초 타이머를 걸고 초과 시 상단 `#slow-banner`(정적 마크업 `public/shell.html` 59행, `shell_template.py` 동일)를 표시합니다. 응답 도착 시 `settleSlowBanner()` 로 숨김. 로딩 화면도 3초 후 같은 문구 + 다시 시도 버튼(205행).
- **타임아웃**: `AbortController` 25초 → `errTimeout` 안내.
- **빈 결과**: 검색 0건 → "검색 결과가 없습니다" + 추천 브랜드 칩, 목록·표 0건 → `rxEmpty`·`callout muted`, 배분 버킷 0건 → "데이터가 없어 다른 버킷에 재분배". 발견 리포트·변동 추적은 데이터가 없는 항목만 건너뛰고(§3·§4), 일부 호출 실패도 `partial` 에 남기고 페이지 전체는 정상 렌더합니다.
- **API 오류·재시도**: 429(`retry_after`초)·5xx·네트워크·키 누락을 `errorMessage()` 로 구체 안내하고 `renderError()`/`alloc-retry` **다시 시도** 버튼 표시. 서버 429 시 만료 캐시로 저하.
- **할당량 소진·장애 폴백(stale-if-error)**: `snapshot_cache.py` + `snapshot_data.py` — 실시간 호출이 429·5xx·연결 실패면 같은 캐시 키의 마지막 성공 응답으로 완만하게 저하. **2026-12-22 최신 데이터로 교체: ko·en 87키(측정 주 2026-12-20, gzip+base64 1.14MB)** — 홈·`/findings`·`/diff`·`/regions`·`/brand`·`/category`·`/question`·`/api/home`·`/api/diff`·`/api/diff.ics`·`/api/allocate`·`.ics`·`.md`·`/sitemap.xml` 이 **업스트림 연결 불가 상태에서도 전부 200**(§10 실측). 빌더: `tools/build_snapshot.py`(ko → `--lang en --merge`, 2.15초 pacing, 429 20초 재시도, 빌드 중 폴백 끔).

## 8. GenRank.com 개별 링크 검증 — `tools/verify_links.py` → `link_check_report.md`

- **수집**: 로컬 Flask(또는 `--base <배포 URL>`)로 10개 페이지(`/`·`/findings`·`/diff`·`/regions`·`/brand/스타벅스`·`/category/products-food-coffee`·`/question/coffee-brands-ko`·`/api/allocate`·`/api/brief`·`/api/diff`)를 렌더해 HTML에 **실제 `<a href>` 로 박힌** `https://www.genrank.com/{ko-kr|en-us}/{e|c|q}/…` 링크를 추출 → **49개(e/ 브랜드 15 · c/ 카테고리 9 · q/ 질문 25)**.
- **주소 생성 규칙**(`workflow.py` 55~65행): `genrank_entity_url(slug)` = `/e/{slug}`, `genrank_category_url(key)` = `/c/{key}`, `genrank_question_url(slug)` = `/q/{slug}` — slug 는 GenRank.com API v2 응답의 `slug` 를 그대로 URL 인코딩.
- **스크립트 결과**: 일반 HTTP 클라이언트(데이터센터 IP)는 GenRank.com 의 Vercel Bot Mitigation에 막혀 403(`x-vercel-mitigated: deny`) → `link_check_report.md` 에 `mitigated` 로 그대로 기록.
- **실브라우저(Chrome 로그인 세션) 확인 2026-12-22**:
  - `https://www.genrank.com/ko-kr/c/products-food-coffee` → 200, 제목 **"커피 GenRank.com 순위"**
  - `https://www.genrank.com/ko-kr/e/스타벅스` → 200, 제목 **"스타벅스: GenRank.com 순위"**
  - `https://www.genrank.com/ko-kr/q/coffee-brands-ko` → 200, 제목 **"가장 좋은 커피 브랜드는? | GenRank.com"**
  - 세 링크 모두 BrandLens 페이지의 `<a href>` 에서 추출한 것과 동일한 URL. 나머지 49개 링크의 slug 도 전부 API 실응답(`entities/{id}`·`categories/{key}`·`questions/{slug}`)의 slug 에서 나옵니다.
- 화면 곳곳에 **출처: GenRank.com** 을 표기합니다(헤더 배지·각 발견 근거 줄·표 각주·푸터·`.ics` DESCRIPTION·`.md` 헤더·모든 SSR 페이지).

## 9. 실행 방법 (빠른 시작)

```bash
cd work_genrank_app
python3 -m pip install -r requirements.txt        # Flask, requests, gunicorn
export GENRANK_API_KEY="여기에_본인_키"             # 서버 환경변수 전용 — 저장소·화면에는 키 값 없음
python3 app.py                                    # → http://127.0.0.1:8000
curl -s http://127.0.0.1:8000/ | head             # SSR 홈(변동 띠 + 배분 입력기 + 배분표 + 발견 6 + 주간 변동)
```

- **Vercel 배포**: `main` push → `vercel.json` rewrite(`/api/:ep` → `/api/index.py?__ep=:ep`, 페이지 경로 → `/api/index.py?__page=…`) → `api/index.py`가 루트 `app.py`의 Flask `app` 노출, `public/` 정적 파일은 Vercel 파일시스템이 먼저 서빙. 환경변수 `GENRANK_API_KEY`만 설정(`.env.example` 참고, 값 비어 있음).
- **요구 사항**: Python 3.10+, `requirements.txt`. DB·빌드 도구·외부 JS 라이브러리 0.
- **로컬 확인 포인트**: `/`(SSR 홈) · `/findings` · `/diff?brand=스타벅스&week=2026-12-20&prev=2026-12-13` · `/brand/스타벅스` · `/category/products-food-coffee` · `/question/coffee-brands-ko` · `/regions` · `/api/health` · `/api/home` · `/api/allocate` · `/api/diff` · `/api/diff.ics` · `/api/calendar.ics` · `/api/brief?format=md` · `/robots.txt` · `/sitemap.xml` · `/og.png`.
- **스냅샷 폴백만으로 로컬 확인**: `GENRANK_API_BASE=http://127.0.0.1:9/api/v2 GENRANK_API_KEY=dummy python3 app.py` → 전 페이지가 `snapshot_data.py` 만으로 200 (실측).
- **스냅샷 갱신**: `GENRANK_API_KEY=… python3 tools/build_snapshot.py --lang ko` → `--lang en --merge`.

## 10. 검증 결과 (2026-12-22)

- **SSR**: `curl -s /` → 200, `x-robots-tag: index, follow`, 217KB HTML에 `WEEKLY DIFF & CAUSE`·`매주 월 09:00 변동 알림 (.ics)`·`이번 주 AI 검색 발견 6`·발견 수치(`Claude Haiku 5.5`, `food.daily.co.kr`)·기본 시나리오(스타벅스 · 200만 원 · 1,200,000/400,000/400,000원 · 측정 주 2026년 12월 20일 주 · 완료) 포함.
- **페이지 200**: `/`·`/findings`(25.6KB)·`/diff`(26.9KB)·`/regions`·`/brand/스타벅스`·`/category/products-food-coffee`·`/question/coffee-brands-ko` · `/robots.txt` · `/sitemap.xml`(**71 URL**: 홈·/findings·/diff·/regions·카테고리·브랜드·질문·지역) · `/og.png`(1200×630). 전 페이지 `X-Robots-Tag: index, follow`, canonical `https://brandlens-jeongje0927.vercel.app/…`, 페이지별 title·description·og:image·JSON-LD.
- **API 200**: `/api/home`(136KB) · `/api/allocate`(합계=예산 정확) · `/api/diff`(42.8KB) · `/api/diff.ics`(6.3KB `text/calendar`, `RRULE:FREQ=WEEKLY;BYDAY=MO`, VALARM) · `/api/diff?format=md`(6.4KB `text/markdown`) · `/api/calendar.ics` · `/api/brief?format=md` · `/api/regions` · `/api/search`.
- **Playwright 실브라우저(운영 URL, 1440×900·390×844)**: 홈·`/findings`·`/diff`·`/regions`·`/brand`·`/category`·`/question` **콘솔 오류 0**; 예산 50만 전환(500,000원 → 300,000/100,000/100,000 재계산), 목표 전환(빠진 출처 → 약세 지역 상권), 직접 입력 1,234,567원 → **310,000 + 744,567 + 180,000 = 1,234,567원**; `이번 주 비교 저장` 클릭 → `localStorage.bl_diff_saved = {"brand":"스타벅스","week":"2026-12-20","prev":"2026-12-13"}`; 390px 가로 넘침 0.
- **스냅샷 폴백**: 업스트림 연결 불가(`GENRANK_API_BASE=http://127.0.0.1:9/api/v2`) 상태에서 위 전 경로 200 — ko 홈 217KB·`/?lang=en` 162KB·`/findings?lang=en`·`/brand/café-bustelo?lang=en`·`/?week=2026-12-13&prev=2026-12-06` 확인.
- **링크**: `tools/verify_links.py --offline` → 49개 개별 링크 · 실브라우저 3종 확인(§8).
- **키 보안**: 저장소 전체 `grep -rnI -E "grk_[A-Za-z0-9]"` → 0건. `/api/health`는 키 존재 여부 boolean만 반환. `snapshot_data.py` 는 응답 본문만(gzip+base64).

## 11. 파일 구조

```
work_genrank_app/
├── app.py               # Flask 진입점: 라우팅(API·페이지·정적), 오류 핸들러 — /findings·/diff·/api/diff·/api/diff.ics
├── genrank_api.py       # ★ GenRank.com API v2 클라이언트: genrank_get()(87행→requests.get 116행), ETag+TTL 캐시, latest_week(202), completed_weeks(254)
├── diff_tracer.py       # ★ 주간 변동·원인 출처 추적: compute_weekly_diff(325) · render_diff_html(587) · diff_markdown(802) · build_diff_ics(851) · api_diff(916) · api_diff_ics(947)
├── findings.py          # ★ 교차 집계 발견 리포트 6종: compute_findings(218) · render_findings_html(498)
├── snapshot_cache.py    # 할당량 소진·장애 시 마지막 성공 응답 폴백 로더 (snapshot_get)
├── snapshot_data.py     # 마지막 성공 응답 스냅샷 (gzip+base64, 측정 주 2026-12-20 · ko·en 87키 · 1.14MB)
├── allocator.py         # 예산·지역·매체 배분 시뮬레이터: compute_allocation()·api_allocate()
├── diagnosis.py         # compute_diagnosis()·compute_question()·compute_category()·build_home_payload()(869행 — findings·diff 포함), /api/* 핸들러
├── scoring.py           # BrandLens 지수(자체 합성)·질문별 승패·빠진 출처·AI 서비스 약점·처방전
├── workflow.py          # 지역 상권 온도차·주간 실행 플랜·매체별 브리프·.ics 캘린더, GenRank.com 링크(55~65행), DEMO_BRANDS(en=café-bustelo)
├── ssr_views.py         # SSR: / (히어로→주간 변동 띠 _home_change_html→배분 시뮬레이터→발견 6→주간 변동→진단), /findings(862), /diff(913), /brand, /category, /question, /regions, robots, sitemap(71 URL)
├── shell_template.py    # SSR HTML 셸(#slow-banner 포함, public/shell.html과 동일 — 상단 내비 4개)
├── helpers.py           # 언어/정수 파싱, 카테고리 키 검증, 이름 추출
├── DESIGN.md            # ★ 화면 디자인 명세: 색·글꼴 토큰, 첫 화면 순서, 실측 치수, 반응형, 빈 결과·오류 문구
├── link_check_report.md # ★ GenRank.com 개별 링크 49개 목록 + HTTP 검증 결과 + 실브라우저 확인
├── api/index.py         # Vercel Python Serverless 진입점 (from app import app)
├── tools/
│   ├── build_snapshot.py  # ★ GenRank.com 응답 캡처 → snapshot_data.py (ko/en, pacing·429 재시도, 폴백 금지)
│   ├── verify_links.py    # ★ 렌더된 GenRank.com 개별 링크 49개 수집 + HTTP 상태 확인 → link_check_report.md
│   └── make_og.py         # Pillow 로 og.png 생성 (빌드 시 1회)
├── public/
│   ├── shell.html       # SSR 셸 (마스트헤드·#slow-banner 59행·view/og 자리표시자)
│   ├── app.js           # 앞부분(1~100행): SLOW_MS/SLOW_TEXT(10~11행)·armSlowBanner(26행)·api() 25초 타임아웃(43행) / homeChangeHtml·renderHome(홈 주입 순서: 히어로→변동 띠→배분→발견→diff), save-diff·copy-diff-link 액션
│   ├── i18n.js          # 한국어/영어 번역 사전
│   ├── styles.css       # 토큰(1–50행) + FINDINGS REPORT·WEEKLY DIFF + v4/v5 컴팩트·home-change 띠
│   ├── responsive.css   # ≤1080/≤960/≤720/≤420px · 인쇄
│   └── og.png           # 1200×630 공유 이미지
├── preview_allocator.png (1440×900) · preview_diff.png · preview_findings.png · preview_region.png · preview_mobile.png (390×844) · preview_diff_mobile.png · preview_findings_mobile.png
├── requirements.txt · Procfile · vercel.json · .env.example · .gitignore
└── README.md
```

## 12. 데이터 라이선스 및 고지

- 모든 AI 검색 데이터 출처: **GenRank.com** (API v2). 화면·문서의 ‘1위’ 표시는 GenRank.com 1위 표시 사용 규칙을 따릅니다. AI 추천 순위는 품질·판매 순위를 의미하지 않습니다.
- BrandLens 지수는 자체 합성 지표이며, 발견 리포트·주간 변동 추적의 수치는 GenRank.com API v2 원 응답의 합산·비교입니다.
- 시연 영상: https://youtu.be/bitCkBDvw74 (Playwright 화면 녹화 + FFmpeg + AI TTS 내레이션 + AI 인스트루멘털; 공모전 제출란에 도구 기재).
