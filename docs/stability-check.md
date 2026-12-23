# 어젯잔 — 빈 결과·오류·느린 응답 처리 실측 (2026-12-23)

Flask `test_client` 로 상태를 바꿔 실제 응답을 확인한 기록입니다 (`app.py` 오류 처리 + `glass_pages.py`).

| 경우 | 어떻게 만드나 | 응답 | 화면에 나오는 것 |
|---|---|---|---|
| **빈 결과** (질문 0개) | `glass_pages.state()` 가 `questions: []` 를 돌려주게 함 | **503** | `이번 주 GenRank.com 응답이 아직 비어 있습니다` — “질문 결과가 아직 없어 잔을 채울 수 없습니다. 잠시 뒤 다시 열어 주세요.” + 첫 화면으로 링크 (`glass_pages.page_home`) |
| **업스트림 오류** (키 없음·연결 실패·한도) | `state()` 가 `ApiError` 를 던지게 함 | **503** | `지금은 GenRank.com 응답을 받지 못했습니다` + 오류 문구 + 첫 화면으로 링크 (Flask `@app.errorhandler(ApiError)`) |
| **지연·한도 (스냅샷 폴백)** | `GENRANK_API_BASE=http://127.0.0.1:9/api/v2` 로 `/runs` 확인 실패 | **200** | 같은 화면 + 맨 위 호박색 안내 배너 “지금 GenRank.com 응답이 늦거나 호출 한도에 이르러, 마지막 성공 응답(측정 주 …)으로 보여 드립니다.” (`p.notice`, `from_snapshot`) |
| **없는 질문·술·분류 주소** | `/q/no-such-question`, `/drink/nope`, `/category/nope` | **404** | `그 질문을 찾을 수 없습니다` / `그 술을 찾을 수 없습니다` / `그 분류가 없습니다` + 첫 화면 링크 |
| **없는 API 경로** | `/api/nope` | **404** | `{"error": "알 수 없는 API 엔드포인트입니다.", "code": "NOT_FOUND"}` |
| **빈 결과 + 스냅샷 없음** | 질문 0개 상태에서 홈 | **503** | 위 ‘빈 결과’ 안내 (`/api/health` 는 `{"ok": false, ...}` 503) |

- 빈 결과 처리는 `glass_pages.page_home()` 첫 줄 `if not st.get("questions"): return error_page(503, "이번 주 GenRank.com 응답이 아직 비어 있습니다", …)` 이고, 같은 검사가 `/` · `/sitemap.xml` 앞의 `_prep_week()` 를 지납니다.
- 지연 안내 배너 조건: `glass_engine.state()` 의 `from_snapshot` — `/runs` 확인 실패(폴백)이거나 34건 중 12건 이상이 스냅샷으로 답한 경우(`GENRANK_NOTICE_MIN_HITS`, 기본 12).
- `/api/health` 가 `served_by` · `from_snapshot` · `snapshot_hits` · `week_start` 를 그대로 노출합니다.
