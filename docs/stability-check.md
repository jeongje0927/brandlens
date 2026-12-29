# 어젯잔 — 빈 결과·지연·오류 상태 점검 (2026-12-29 · v14)

- 실행: 2026-12-29 15:24 KST · `python3 tools/test_stability.py` (Flask test_client)
- 케이스 **10개** · 통과 **10개** · 결과 **ALL PASS**

| 케이스 | 결과 | 어떻게 만드나 | HTTP | 화면에 나오는 것 |
|---|---|---|---|---|
| 1-a) 429 → 저장 응답으로 200 + 지연 안내 배너 | PASS | genrank_api.genrank_get → ApiError(429 RATE_LIMITED) · 저장 응답(스냅샷) 있음 | HTTP 200 · from_snapshot True · served_by saved API responses (runs 확인 실패 · 안내 배너) | 지금 GenRank.com 응답이 늦거나 호출 한도에 이르러, 마지막 성공 응답(측정 주 …)으로 보여 드립니다. 응답이 돌아오면 새 값으로 바뀝니다. |
| 1-b) 429 + 저장 응답 없음 → 빈 결과 503 안내 | PASS | 같은 429 + snapshot_cache.snapshot_get → None (저장 응답 없음) | HTTP 503 | 이번 주 GenRank.com 응답이 아직 비어 있습니다 — 질문 결과가 아직 없어 잔을 채울 수 없습니다. 잠시 뒤 다시 열어 주세요. |
| 2-a) 빈 목록(질문 0개) → 홈 503 안내 | PASS | glass_pages.state() → questions: [] | HTTP 503 | 이번 주 GenRank.com 응답이 아직 비어 있습니다 — 질문 결과가 아직 없어 잔을 채울 수 없습니다. 잠시 뒤 다시 열어 주세요. |
| 2-b) 빈 목록(분류 0개) → #emptyList 문장으로 200 | PASS | glass_pages.state() → questions: [] · /category/products-food-beer | HTTP 200 | 이번 측정 주에는 이 분류에 결과가 있는 질문이 없습니다. + GenRank.com 카테고리에서 확인 ↗ |
| 3-a) 부분 응답(28문항 중 6문항만) → / · /found · /design · /q 200 (500 없음) | PASS | snapshot_cache.remember() 로 나머지 질문 결과를 빈 responses·entities 로 | HTTP 200/200/200/200 · 질문 23 · 6곳 1위 엔티티 19 | 질문은 남지만 1위 엔티티가 비어도 500 이 나지 않고 폴백 문장으로 그립니다. |
| 3-b) 전부 빈 응답(over03·kinds·max 빈 배열) → 200 + 폴백 문장 | PASS | 모든 질문 결과를 빈 responses·entities 로 (12-27 500 의 glass_render 489·513·905행 조건) | HTTP 200/200/200 | 여섯 잔 합계를 만들지 못했습니다 / 이번 주 1위로 꼽힌 술의 도수 정보가 없습니다 — 폴백 문장 |
| 3-c) 빈 응답에서도 /found 에 폴백 문장이 나온다 | PASS | glass_render.found_body / found_html 가드 | len 64878 | 폴백 문장 존재 |
| 4) 필드 없음(entities·citations·cells_4w·response_text 누락) → 200 · ‘1위 없음’ 폴백 | PASS | responses 에서 entities·citations·response_text 제거, cells_4w 키 없음 | HTTP 200/200/200/200 | 6곳의 1위가 비어 ‘1위 없음’ 으로 그리고, 잔 행은 ‘GenRank 응답 1위 없음’ · 인용 표는 ‘없습니다’ 문장 |
| 4-b) 필드 없음 응답에도 잔 행 폴백(1위 없음) 표시 | PASS | glass_render._est_line |  | GenRank 응답 1위 없음 |
| 5) 3초 지연 안내 — #slowNotice + setTimeout 3000ms | PASS | glass_render.layout() 모든 페이지 | HTTP 200 | 응답이 3초 넘게 걸리고 있습니다 — GenRank.com 응답을 기다리는 중입니다. 잠시만 기다려 주세요. 화면이 준비되면 이 안내는 사라집니다. |

## 설계 (코드)
- **429·지연**: `genrank_api.genrank_get()` 이 429/5xx/연결 실패를 만나면 저장 응답(스냅샷)으로 저하하고, `glass_engine.state()` 가 `degraded` 로 표시 → `from_snapshot: true` → `glass_pages._notice()` 배너. live 로 새 주를 다시 읽은 경우(일괄 1회 `/questions/results?slugs=`)에는 배너를 띄우지 않는다(오탐 수정).
- **빈 목록**: `page_home()` 첫 줄 `if not st.get("questions")` → 503 안내. `/category` 는 질문 0개면 `#emptyList` 문장.
- **부분 응답·빈 배열**: `glass_render.found_html / found_body / sixglass_section` 의 `mx is None` · `og["over03"]` 빈 배열 · `og["kinds"]` 빈 dict · `top1_abv_stats() is None` · `ss is None` 가드 → 폴백 문장.
- **필드 없음**: `entities`·`citations`·`cells_4w` 가 없어도 `.get()` 으로 읽고, 잔 행은 ‘GenRank 응답 1위 없음’ · 시동 버튼은 ‘점검 불가’ 로 그린다.
- **3초 지연 안내**: 모든 페이지 HTML 에 `<p id="slowNotice" class="notice slow-notice" hidden>` + `setTimeout(…, 3000)` — 3초 안에 `window.__eotReady` 가 서지 않으면 보이고 DOMContentLoaded·glass.js 가 숨긴다.
- **신규 주 자동 갱신 호출 수**: `/runs` 1 + `/models` 1 + `/categories/{4}/questions` 4 + `/questions/results?slugs=` 1 = **7회/분** (한도 30회/분 안) — 예전 질문별 28회 개별 호출(45회)이 429 를 불러 부분 데이터 500 을 냈다.

재현: `python3 tools/test_stability.py`

