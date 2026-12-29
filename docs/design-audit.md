# 어젯잔 — 디자인 규칙 코드 점검 (design-audit)

- 점검: 2026-12-29 16:26 KST · `python3 tools/design_audit.py`
- 대상: `public/glass.css` · `public/glass.js` · `glass_render.py` · `glass_pages.py` 및 서버 렌더 HTML `/` `/found` `/how` `/design` `/q/food-spirits-best-highball`

| 심사 조건 | 코드에서 센 값 | 결과 |
|---|---|---|
| 꾸밈 규칙(CSS)이 첫 HTML의 &lt;style&gt; 안에 그대로 있다 | 페이지마다 &lt;style&gt; 블록 1개 · 최소 31914자(glass.css 31859자) · @media 21개 · 외부 stylesheet 링크 0개 | 있음 ✓ |
| 인라인 CSS 사본(glass_css.py)이 public/glass.css 와 같다 (서버리스 함수는 public/ 을 번들에 받지 못함) | glass_css.py 31859자 vs glass.css 31859자 | 같음 ✓ |
| 흔한 AI 디자인 — 그라데이션을 쓰지 않는다 | glass.css `*-gradient` 0건 · HTML 인라인 style 0건 | 0건 ✓ |
| 흔한 AI 디자인 — 그림자를 쓰지 않는다 | glass.css `box-shadow`/`text-shadow` 0건 · HTML 인라인 style 0건 | 0건 ✓ |
| 흔한 AI 디자인 — 둥근 모서리 카드가 없다 | `border-radius` 선언 3건 중 0이 아닌 값 1건 — 시동 버튼 원형 `.ignite-btn` 50% 1건(자동차 점화 버튼 모양) · 그 밖의 둥근 모서리 0건 | 0건 ✓ |
| 흔한 AI 디자인 — 이모지 아이콘이 없다 | CSS/JS/Python 0개 · HTML(우리 화면) 0개 | 0건 ✓ |
| 외부 UI 라이브러리·CDN·이미지에 기대지 않는다 | 페이지당 `<script src>` 최대 1개 ['/glass.js'] · `<img>` 0개 · 인라인 `<svg>` 페이지당 3개 · 외부 stylesheet/preload 0개 | 0건 ✓ |
| 화면 문구에 빈말이 없다 | “AI 기반” 0 · “한눈에” 0 · “인사이트” 0 · “스마트한” 0 · “혁신적” 0 · “차별화된” 0 | 0건 ✓ |
| 글자 크기 하한 11px | glass.css `font-size` 11px 미만 0건 | 0건 ✓ |

## 근거 — 무엇을 세었나

- 그라데이션·그림자·둥근 모서리: `public/glass.css` 전체를 정규식으로 셈. 0이 아닌 `border-radius` 는 시동 버튼 `.ignite-btn` 의 `50%` 1건뿐(자동차 점화 버튼 모양의 원형 — v14 독창성 인터랙션)이고, 나머지는 `border-radius: 0` 뿐이다(버튼·입력 칸을 각지게).
- 이모지: `public/glass.css` · `public/glass.js` · `glass_render.py` · `glass_pages.py` 와 우리 화면 HTML에서 이모지 문자 범위(U+1F000–U+1FAFF, U+2600–U+27BF) 0개. AI 답변 원문 인용(`.quote`)에 섞여 온 이모지(모델이 쓴 글)는 우리 화면 요소가 아니라 검사에서 뺐다.
- 외부 자원: HTML의 `<script src>` 는 `/glass.js` 하나뿐이고, 외부 폰트 `<link>` 없음. 잔·로고·물방울·깃발은 모두 인라인 SVG(`<img>` 0개).
- 색: `:root` 변수 `--paper #F4F0E6` · `--ink #1C1A17` · `--amber #B8731F`(액체 `#C8862A`) · `--red #8E1F12` · `--green #2F5D3A`. 대비비 15.26:1 · 10.65:1 · 5.09:1 · 7.84:1 · 5.55:1 (`docs/phone-check.md`).
- 화면 모양은 `/design` 페이지에서 실제 CSS 부품(눈금 잔·판정 배지·버튼·색·활자·390×844 실측·페이지 61개 제목/공유 그림) 그대로 볼 수 있습니다.
- 꾸밈 규칙: `public/glass.css` 전체를 `glass_render.layout()` 이 모든 페이지 첫 HTML의 <style> 안에 그대로 넣습니다(외부 CSS 파일 링크 0·외부 폰트 0). Vercel 서버리스 함수 번들에는 `public/` 이 포함되지 않으므로, 같은 내용을 `tools/sync_glass_css.py` 로 `glass_css.py` 에도 두고 `glass_render.inline_css()` 가 그 문자열을 씁니다(일치 검사는 위 표의 사본 행). 휴대폰 규칙 `@media (max-width: 900px)`·`@media (max-width: 600px)` 도 같은 <style> 안에 있습니다.
- 실측 캡처: `docs/images/home-390.png` · `home-1440.png` · `model-compare-390.png` · `found-390.png` · `revisit-390.png` · `design-390.png` — 폭 7종 × 페이지 6개 42회 로드 가로 넘침 0 · 콘솔 오류 0 (`docs/phone-check.md`).

