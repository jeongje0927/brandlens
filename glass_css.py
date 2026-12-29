# -*- coding: utf-8 -*-
"""어젯잔 꾸밈 규칙(CSS) — public/glass.css 와 같은 내용의 파이썬 문자열. (자동 생성: tools/sync_glass_css.py)

Vercel 서버리스 함수 번들에는 public/ 폴더가 포함되지 않는다(정적 파일로만 서빙).
그래서 glass_render.inline_css() 는 요청 시점에 파일을 읽지 않고 이 문자열을 첫 HTML <style> 안에 넣는다.
원본을 고칠 때는 public/glass.css 를 고치고 `python3 tools/sync_glass_css.py` 를 실행한다.
"""
CSS = """/* ==========================================================================
   어젯잔 — 어제 마신 그 잔, 지금 피에 얼마나 남았나
   디자인: 한 장의 종이 라벨 위에 놓인 '눈금 잔'.
   - 따뜻한 종이 #F4F0E6 · 먹색 #1C1A17 · 호박색(술) #B8731F · 기준선 붉은색 #8E1F12
   - 그라데이션·유리효과·그림자·둥근 카드·이모지 없음. 괘선과 활자로만 나눈다.
   - 세리프 제목 + 산세리프 본문 + 모노 수치(tabular-nums).
   ========================================================================== */
:root {
  --paper: #F4F0E6;
  --paper-2: #ECE5D4;
  --paper-3: #FBF8F0;
  --ink: #1C1A17;
  --ink-2: #3B352D;
  --muted: #6E6457;
  --muted-2: #948875;
  --rule: #D5CCBA;
  --rule-strong: #B4A890;
  --amber: #B8731F;
  --amber-ink: #8A5312;
  --amber-soft: #F2E2C6;
  --red: #8E1F12;
  --red-soft: #F5DCD5;
  --green: #2F5D3A;
  --green-soft: #E2EBDF;
  --serif: "Noto Serif CJK KR", "Noto Serif KR", "Nanum Myeongjo", "Liberation Serif", Georgia, "Times New Roman", serif;
  --sans: "Pretendard Variable", Pretendard, "Noto Sans CJK KR", "Noto Sans KR", -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Malgun Gothic", "Segoe UI", Roboto, sans-serif;
  --mono: "Noto Sans Mono CJK KR", "SFMono-Regular", Menlo, Consolas, "Liberation Mono", monospace;
}

* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: var(--sans);
  color: var(--ink);
  background: var(--paper);
  font-size: 15.5px;
  line-height: 1.62;
  -webkit-font-smoothing: antialiased;
  word-break: keep-all;
  overflow-wrap: anywhere;
}
[hidden] { display: none !important; }
img, svg { max-width: 100%; }
a { color: var(--ink); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 3px; }
a:hover { color: var(--red); }
button { font-family: inherit; cursor: pointer; color: inherit; }
h1, h2, h3, p, ol, ul, li, dl, dt, dd, figure { margin: 0; padding: 0; }
ol, ul { list-style: none; }
h1, h2, h3 { line-height: 1.18; letter-spacing: -0.02em; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.skip { position: absolute; left: -9999px; top: 0; background: var(--ink); color: var(--paper); padding: 8px 12px; z-index: 99; }
.skip:focus { left: 8px; top: 8px; }
.mono { font-family: var(--mono); font-size: 0.92em; }
.muted { color: var(--muted); }

/* ---------- 상단 ---------- */
.topbar { position: sticky; top: 0; z-index: 40; background: var(--paper); border-bottom: 1px solid var(--ink); }
.topbar-inner { max-width: 1120px; margin: 0 auto; padding: 0 28px; height: 58px; display: flex; align-items: center; gap: 26px; }
.brand { display: inline-flex; align-items: center; gap: 10px; text-decoration: none; color: var(--ink); flex-shrink: 0; }
.brand-mark { display: inline-flex; width: 30px; height: 30px; }
.brand-mark svg { display: block; }
.brand-text { display: flex; flex-direction: column; line-height: 1.1; }
.brand-text strong { font-family: var(--serif); font-size: 19px; font-weight: 700; letter-spacing: 0; }
.brand-text span { font-size: 11px; color: var(--muted); letter-spacing: 0.01em; }
.topnav { margin-left: auto; display: flex; gap: 18px; font-size: 13px; }
.topnav a { text-decoration: none; border-bottom: 1px solid transparent; padding: 3px 0; }
.topnav a:hover { border-bottom-color: var(--ink); }

/* ---------- 공통 ---------- */
main { display: block; }
.hero, .bench, .models, .found, .qindex, .howmini, .page { max-width: 1120px; margin: 0 auto; padding-left: 28px; padding-right: 28px; }
.kicker { font-family: var(--mono); font-size: 11px; font-weight: 700; letter-spacing: 0.04em; color: var(--amber-ink); text-transform: uppercase; }
.sec-head { display: flex; align-items: baseline; gap: 12px; border-top: 1px solid var(--ink); padding-top: 12px; margin-bottom: 16px; flex-wrap: wrap; }
.sec-no { font-family: var(--mono); font-size: 11px; font-weight: 700; color: var(--red); letter-spacing: 0.08em; }
.sec-head h2 { font-family: var(--serif); font-size: clamp(22px, 2.6vw, 30px); font-weight: 700; }
.sec-src { margin-left: auto; font-size: 12px; color: var(--muted); }
.sec-src a { color: var(--muted); }
.hint { font-size: 13px; color: var(--muted); margin: 10px 0 0; }
.more { margin-top: 16px; font-size: 14px; }

/* ---------- 히어로 ---------- */
.hero { padding-top: 30px; padding-bottom: 20px; }
.hero h1 { margin: 4px 0 0; }
.h1-ko { display: block; font-family: var(--serif); font-weight: 900; font-size: clamp(60px, 10vw, 118px); letter-spacing: -0.045em; line-height: 0.95; }
.lede { font-family: var(--serif); font-size: clamp(21px, 3vw, 33px); font-weight: 600; letter-spacing: -0.02em; margin-top: 8px; }
.hero-sub { font-size: 15px; color: var(--ink-2); margin-top: 8px; max-width: 46em; }
.who { margin-top: 12px; font-size: 12.5px; color: var(--muted); border-top: 1px solid var(--rule); padding-top: 8px; }
.who span { font-family: var(--mono); font-size: 11px; letter-spacing: 0.04em; color: var(--red); margin-right: 2px; }
.who .dot { font-family: var(--sans); color: var(--muted-2); margin: 0 6px; }

/* ---------- 잔 + 조절 ---------- */
.bench { padding-top: 16px; padding-bottom: 26px; }
.bench-grid { display: grid; grid-template-columns: minmax(360px, 470px) minmax(0, 1fr); gap: 30px; align-items: start; }
.glass-side { display: grid; grid-template-columns: 200px minmax(0, 1fr); align-items: center; gap: 10px 14px; }
.glass { display: block; width: 100%; max-width: 200px; height: auto; margin: 0 auto; }
.svg-lab { font-family: var(--mono); font-size: 13px; fill: var(--muted); }
.svg-revoke { fill: var(--red); font-weight: 700; }
.svg-stop { fill: var(--red); }
.readout { text-align: left; }
.bac-label { font-family: var(--mono); font-size: 11px; letter-spacing: 0.04em; color: var(--muted); }
.bac-label .small { font-size: 11px; }
.bac-big { font-family: var(--serif); font-weight: 900; font-size: clamp(46px, 6vw, 66px); line-height: 1; letter-spacing: -0.03em; font-variant-numeric: tabular-nums; margin: 2px 0 4px; }
.bac-big .pct { font-size: 0.5em; font-weight: 700; margin-left: 2px; }
.band { display: inline-block; font-size: 13.5px; font-weight: 700; padding: 3px 8px; border: 1px solid currentColor; letter-spacing: -0.01em; }
.band.is-revoke { color: var(--red); background: var(--red-soft); }
.band.is-stop { color: var(--red); background: var(--red-soft); }
.band.is-under { color: var(--green); background: var(--green-soft); }
.band.is-zero { color: var(--green); background: var(--green-soft); }
.under { font-size: 13.5px; margin-top: 6px; }
.peak { font-size: 12px; color: var(--muted); margin-top: 3px; }

.controls { display: flex; flex-direction: column; gap: 14px; }
.field { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
.flabel { font-family: var(--mono); font-size: 11px; letter-spacing: 0.03em; color: var(--muted); }
.fnote { color: var(--muted-2); margin-left: 4px; }
.input { width: 100%; font-family: inherit; font-size: 15.5px; padding: 9px 11px; border: 1px solid var(--ink); background: var(--paper-3); color: var(--ink); border-radius: 0; min-height: 44px; }
.input:focus { outline: 2px solid var(--amber); outline-offset: 1px; }
.abvline { font-size: 12.5px; color: var(--ink-2); }
.field-row { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.stepper { display: flex; align-items: stretch; border: 1px solid var(--ink); background: var(--paper-3); }
.stepper .step { width: 38px; min-height: 44px; border: 0; background: var(--paper-2); font-size: 18px; line-height: 1; }
.stepper .step:hover { background: var(--amber-soft); }
.stepper .num { border: 0; border-left: 1px solid var(--rule-strong); border-right: 1px solid var(--rule-strong); text-align: center; min-height: 44px; font-family: var(--mono); font-weight: 700; background: var(--paper-3); -moz-appearance: textfield; }
.stepper .num::-webkit-outer-spin-button, .stepper .num::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
.seg { display: flex; border: 1px solid var(--ink); }
.seg-btn { flex: 1; min-height: 44px; border: 0; background: var(--paper-3); font-size: 12.5px; font-family: var(--mono); }
.seg-btn + .seg-btn { border-left: 1px solid var(--ink); }
.seg-btn.is-on { background: var(--ink); color: var(--paper); }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 2px; }
.btn { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; padding: 0 14px; border: 1px solid var(--ink); background: var(--paper-3); font-size: 13.5px; text-decoration: none; color: var(--ink); border-radius: 0; }
.btn:hover { background: var(--amber-soft); color: var(--ink); }
.btn-main { background: var(--ink); color: var(--paper); }
.btn-main:hover { background: var(--red); color: var(--paper); }
.saved { font-size: 12.5px; color: var(--green); }
.saved.is-warn { color: var(--red); }
.bench-foot { margin-top: 14px; font-size: 12px; color: var(--muted); border-top: 1px solid var(--rule); padding-top: 8px; }

/* ---------- 6곳의 답 ---------- */
.models { padding-top: 6px; padding-bottom: 26px; }
.qtext { font-family: var(--serif); font-size: clamp(20px, 2.4vw, 27px); font-weight: 700; letter-spacing: -0.02em; }
.six { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0; border-top: 1px solid var(--rule); border-left: 1px solid var(--rule); margin-top: 12px; }
.pick { border-right: 1px solid var(--rule); border-bottom: 1px solid var(--rule); padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 5px; min-width: 0; background: var(--paper-3); }
.model { font-family: var(--mono); font-size: 11px; letter-spacing: 0.03em; color: var(--muted); }
.pick-name { font-family: var(--serif); font-size: 19px; font-weight: 700; text-align: left; background: none; border: 0; padding: 0; border-bottom: 1px dashed var(--rule-strong); align-self: flex-start; line-height: 1.25; letter-spacing: -0.02em; }
.pick-name:hover { color: var(--red); border-bottom-color: var(--red); }
.pick-name.is-on { background: var(--amber-soft); border-bottom: 2px solid var(--amber); padding: 0 3px; }
.pick-name-static { border-bottom: 0; cursor: default; }
.abv { font-family: var(--mono); font-size: 11.5px; color: var(--ink-2); }
.abv-none { color: var(--muted-2); }
.quote { font-size: 12.5px; color: var(--muted); line-height: 1.5; }
.models-foot { margin-top: 10px; font-size: 13px; color: var(--ink-2); }

/* ---------- 데이터에서 찾은 것 ---------- */
.found { padding-top: 10px; padding-bottom: 26px; }
.facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0; border-top: 1px solid var(--rule); border-left: 1px solid var(--rule); }
.facts li { border-right: 1px solid var(--rule); border-bottom: 1px solid var(--rule); padding: 14px 16px; background: var(--paper-3); }
.big-num { display: block; font-family: var(--serif); font-weight: 900; font-size: clamp(30px, 4vw, 44px); letter-spacing: -0.03em; line-height: 1.05; color: var(--red); margin-bottom: 6px; font-variant-numeric: tabular-nums; }
.facts p { font-size: 13.5px; }
.facts strong { font-weight: 700; }

/* ---------- 질문 목록 ---------- */
.qindex { padding-top: 10px; padding-bottom: 26px; }
.qgroups { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px 34px; margin-top: 14px; }
.qgroup h3 { font-family: var(--serif); font-size: 19px; border-bottom: 1px solid var(--ink); padding-bottom: 5px; display: flex; justify-content: space-between; align-items: baseline; }
.qcount { font-family: var(--mono); font-size: 11px; color: var(--muted); font-weight: 400; }
.qgroup ul { margin-top: 4px; }
.qgroup li { display: flex; justify-content: space-between; gap: 10px; border-bottom: 1px solid var(--rule); padding: 6px 0; font-size: 13.5px; }
.qgroup a { text-decoration: none; }
.qgroup a:hover { text-decoration: underline; }
.qi-top { display: inline-block; font-family: var(--mono); font-size: 11px; color: var(--muted); text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 42%; flex: 0 1 42%; min-width: 0; }
.qgroup li > a:first-child { flex: 1 1 auto; min-width: 0; }

/* ---------- 근거 요약 ---------- */
.howmini { padding-top: 10px; padding-bottom: 30px; }
.lawlist, .srclist, .srcfacts, .limits { display: flex; flex-direction: column; gap: 6px; }
.lawlist li, .srclist li, .srcfacts li, .limits li { font-size: 13.5px; border-bottom: 1px solid var(--rule); padding-bottom: 6px; }
.lawlist b { font-family: var(--mono); font-size: 11.5px; letter-spacing: 0.02em; color: var(--red); margin-right: 6px; }
.disc { margin-top: 12px; font-size: 12.5px; color: var(--muted); }

/* ---------- 하위 페이지 ---------- */
.page { padding-top: 22px; padding-bottom: 40px; }
.crumb { font-family: var(--mono); font-size: 11px; color: var(--muted); margin-bottom: 8px; }
.crumb a { color: var(--muted); text-decoration: none; }
.crumb a:hover { text-decoration: underline; }
.crumb span { margin: 0 4px; }
.page-h1 { font-family: var(--serif); font-size: clamp(28px, 4.4vw, 46px); font-weight: 900; letter-spacing: -0.03em; margin: 4px 0 8px; }
.lede-2 { font-size: 15.5px; color: var(--ink-2); max-width: 48em; }
.cta-row { margin-top: 12px; }
.page .sec-head { margin-top: 26px; }
.tablewrap { overflow-x: auto; }
.tbl { width: 100%; border-collapse: collapse; font-size: 13.5px; }
.tbl th, .tbl td { text-align: left; border-bottom: 1px solid var(--rule); padding: 8px 10px 8px 0; vertical-align: top; }
.tbl th { font-family: var(--mono); font-size: 11px; letter-spacing: 0.03em; color: var(--muted); font-weight: 700; border-bottom: 1px solid var(--ink); }
.tbl .num { font-family: var(--mono); font-variant-numeric: tabular-nums; white-space: nowrap; }
.tbl .go { font-size: 12.5px; white-space: nowrap; }
.otherq { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 24px; }
.otherq li { border-bottom: 1px solid var(--rule); padding: 6px 0; font-size: 13.5px; }
.catlist li { border-bottom: 1px solid var(--rule); padding: 9px 0; display: flex; flex-direction: column; gap: 3px; }
.catlist a { text-decoration: none; font-family: var(--serif); font-size: 18px; }
.catlist a:hover { text-decoration: underline; }
.cat-tops { font-family: var(--mono); font-size: 11px; color: var(--muted); }
.steps { counter-reset: st; display: flex; flex-direction: column; gap: 6px; }
.steps li { font-size: 13.5px; border-bottom: 1px solid var(--rule); padding-bottom: 6px; }
.steps b { font-weight: 700; }

/* ---------- 바닥 ---------- */
.foot { border-top: 1px solid var(--ink); margin-top: 20px; background: var(--paper-2); }
.foot-inner { max-width: 1120px; margin: 0 auto; padding: 18px 28px 26px; font-size: 12.5px; color: var(--ink-2); display: flex; flex-direction: column; gap: 6px; }
.foot-links { font-size: 12px; }
.foot-note { color: var(--muted); font-size: 12px; }

/* ---------- 모바일 ---------- */
@media (max-width: 900px) {
  .bench-grid { grid-template-columns: 1fr; gap: 18px; }
  .glass-side { grid-template-columns: 150px minmax(0, 1fr); gap: 6px 14px; }
  .glass { max-width: 150px; margin: 0; }
  .readout { text-align: left; }
  .six { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .field-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .facts { grid-template-columns: 1fr; }
  .qgroups { grid-template-columns: 1fr; }
}
@media (max-width: 600px) {
  body { font-size: 15px; }
  .topbar-inner { padding: 0 16px; height: 52px; gap: 12px; }
  .brand-text span { display: none; }
  .topnav { gap: 12px; font-size: 12px; }
  .hero, .bench, .models, .found, .qindex, .howmini, .page { padding-left: 16px; padding-right: 16px; }
  .hero { padding-top: 12px; padding-bottom: 8px; }
  .h1-ko { font-size: 54px; }
  .lede { font-size: 21px; margin-top: 4px; }
  .hero-sub { font-size: 13.5px; margin-top: 6px; }
  .who { font-size: 11.5px; margin-top: 8px; }
  .bench { padding-top: 8px; }
  .glass-side { grid-template-columns: 130px minmax(0, 1fr); gap: 4px 12px; }
  .glass { max-width: 130px; }
  .bac-big { font-size: 44px; }
  .band { font-size: 12.5px; }
  .under { font-size: 12.5px; margin-top: 4px; }
  .peak { font-size: 11px; }
  .controls { gap: 10px; }
  .six { grid-template-columns: 1fr; }
  .pick { padding: 10px 12px 11px; }
  .actions .btn { flex: 1 1 100%; }
  .otherq { grid-template-columns: 1fr; }
  .sec-src { margin-left: 0; flex-basis: 100%; }
  .foot-inner { padding: 16px 16px 22px; }
  .qi-top { max-width: 36%; }
  .page-h1 { font-size: 27px; }
}

/* 6곳의 답 — 작은 출처 링크 */
.pick-src { font-family: var(--mono); font-size: 11px; color: var(--muted); text-decoration: none; border-bottom: 1px dotted var(--rule-strong); align-self: flex-start; margin-top: 2px; }
.pick-src:hover { color: var(--red); border-bottom-color: var(--red); }
.qi-ext { font-family: var(--mono); font-size: 11px; text-decoration: none; color: var(--muted); }
.qi-ext:hover { color: var(--red); }

.glass-col { display: flex; flex-direction: column; align-items: center; }
.glass-legend { display: none; }
@media (max-width: 900px) {
  .glass-side .svg-lab { display: none; }
  .glass-legend { display: flex; flex-direction: column; gap: 1px; font-family: var(--mono); font-size: 11px; line-height: 1.35; margin-top: 2px; }
  .lg-08 { color: var(--red); }
  .lg-03 { color: var(--red); }
}

@media (max-width: 600px) {
  .qi-ext { display: inline; }
  .qi-top { max-width: 50%; flex-basis: 50%; white-space: normal; text-align: right; }
}

@media (max-width: 900px) {
  .pick-name { min-height: 44px; display: inline-flex; align-items: center; }
}

/* 2차 보강: 지연 안내 · 발견 한 줄 · API 기본 잔 · 6잔 합계 · 재방문 안내 */
.notice { max-width: 1120px; margin: 12px auto 0; padding: 9px 14px; border: 1px solid var(--amber); background: var(--amber-soft); font-size: 13px; color: var(--ink); }
@media (max-width: 600px) { .notice { margin: 10px 16px 0; font-size: 12px; } }
.hero-fact { margin-top: 6px; font-size: 13.5px; color: var(--ink-2); border-left: 3px solid var(--red); padding-left: 9px; }
.hero-fact b { color: var(--red); }
.api-note { margin-top: 6px; font-size: 12px; color: var(--muted); border-top: 1px solid var(--rule); padding-top: 5px; }
.api-note b { color: var(--ink); }
.six-sum { margin-top: 10px; font-size: 13px; color: var(--ink-2); border-top: 1px solid var(--rule); padding-top: 8px; }
.six-sum b { color: var(--red); font-family: var(--mono); }
.revisit-note { font-size: 12px; color: var(--muted); border-top: 1px solid var(--rule); padding-top: 6px; }
.revisit-note b { color: var(--ink-2); font-weight: 600; }
.foundpage .tbl td { font-size: 13px; }

@media (max-width: 600px) {
  .api-note { font-size: 11px; }
  .hero-sub { display: none; }
  .who { margin-top: 6px; padding-top: 6px; }
  .hero-fact-row { margin-top: 2px; line-height: 1.5; }
  .hero { padding-top: 6px; }
  .hero-fact { font-size: 12px; margin-top: 4px; }
  .revisit-note { font-size: 11px; }
}

/* ==========================================================================
   v10 — 여섯 잔 (AI 6곳 나란히) · 헤드라인 발견
   ========================================================================== */
.sixglass { max-width: 1120px; margin: 0 auto; padding: 10px 28px 26px; }
.qbar { display: flex; flex-direction: column; gap: 4px; margin-bottom: 14px; }
.qbar .input { max-width: 760px; }
.qbar-note { font-size: 12.5px; color: var(--muted); }
.mgrid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 0; border-top: 1px solid var(--rule); border-left: 1px solid var(--rule); }
.mg { border-right: 1px solid var(--rule); border-bottom: 1px solid var(--rule); background: var(--paper-3); min-width: 0; }
.mg-btn { display: flex; flex-direction: column; align-items: center; gap: 3px; width: 100%; height: 100%; border: 0; background: transparent; padding: 10px 6px 10px; text-align: center; }
.mg-btn:hover { background: var(--amber-soft); }
.mg-btn.is-on { outline: 2px solid var(--amber); outline-offset: -2px; }
.mg-btn-static { cursor: default; }
.mg-model { font-family: var(--mono); font-size: 11px; letter-spacing: 0.02em; color: var(--muted); min-height: 28px; display: flex; align-items: center; justify-content: center; line-height: 1.2; }
.mglass { display: block; width: 100%; max-width: 86px; height: auto; }
.mg-drink { font-family: var(--serif); font-size: 15px; font-weight: 700; line-height: 1.22; letter-spacing: -0.01em; }
.mg-abv { font-family: var(--mono); font-size: 11px; color: var(--ink-2); }
.mg-abv-none { color: var(--muted-2); }
.mg-bac { font-family: var(--mono); font-size: 15px; font-weight: 700; font-variant-numeric: tabular-nums; }
.mg-bac-none { color: var(--muted-2); }
.mg-chip { font-size: 11px; border: 1px solid var(--rule-strong); padding: 1px 5px; color: var(--muted); white-space: nowrap; }
.mg-chip.is-over { color: var(--red); border-color: var(--red); background: var(--red-soft); font-weight: 700; }
.mg-sum { margin-top: 12px; font-size: 14px; border-top: 1px solid var(--ink); padding-top: 8px; }
.mg-sum b { color: var(--red); font-family: var(--mono); }
.mg-flip { margin-top: 4px; font-family: var(--serif); font-size: clamp(17px, 2.1vw, 22px); font-weight: 700; letter-spacing: -0.01em; }
.hero-fact { margin-top: 8px; font-size: 13.5px; color: var(--ink-2); border-left: 3px solid var(--red); padding-left: 9px; }
.hero-fact b { color: var(--red); }
.hero-fact-row { display: block; margin-top: 3px; }
.hf-no { display: inline-block; font-family: var(--mono); font-size: 11px; font-weight: 700; color: var(--paper); background: var(--red); padding: 0 5px; margin-right: 6px; letter-spacing: 0.02em; }
.tbl td.is-over { color: var(--red); }
.quote-cell { font-size: 12.5px; color: var(--ink-2); max-width: 34em; }
@media (max-width: 900px) {
  .mgrid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .mglass { max-width: 78px; }
}
@media (max-width: 600px) {
  .sixglass { padding-left: 16px; padding-right: 16px; }
  .mg-btn { padding: 8px 4px 9px; }
  .mg-drink { font-size: 14px; }
  .mg-bac { font-size: 14px; }
  .mg-sum { font-size: 12.5px; }
  .mg-flip { font-size: 16px; }
  .hero-fact { font-size: 12px; }
  .mg-model { min-height: 26px; }
  .quote-cell { max-width: 16em; }
}

/* 좁은 화면에서 표가 글자 단위로 찌그러지지 않게 — 표 안에서 가로 스크롤 */
@media (max-width: 600px) {
  .tablewrap .tbl { min-width: 560px; }
  .foundpage .tablewrap .tbl { min-width: 760px; }
}

/* v10.1 — 여섯 잔 항목에 GenRank 링크 · 질문 줄 */
.mg { display: flex; flex-direction: column; }
.mg-src { display: block; font-family: var(--mono); font-size: 11px; color: var(--muted); text-decoration: none; border-top: 1px dotted var(--rule-strong); padding: 5px 4px 6px; text-align: center; }
.mg-src:hover { color: var(--red); }
.qline { font-size: 13.5px; color: var(--ink-2); }
.qline b { font-family: var(--serif); font-size: 17px; font-weight: 700; color: var(--ink); }
.qline-edit { font-family: var(--mono); font-size: 11px; margin-left: 6px; white-space: nowrap; }

/* v11 — 디자인 노트 (/design): 실제로 쓰는 색·부품을 그대로 보여 준다 */
.swatches { display: grid; gap: 8px; margin: 10px 0 4px; }
.swatches li { display: flex; align-items: center; gap: 10px; font-size: 14px; flex-wrap: wrap; }
.sw { display: inline-block; width: 34px; height: 24px; border: 1px solid var(--ink); flex: none; }
.design-sample { display: flex; gap: 24px; align-items: flex-start; border: 1px solid var(--rule-strong); background: var(--paper-3); padding: 16px; }
.design-sample .glass-col { flex: none; width: 170px; }
.design-sample .glass { width: 100%; height: auto; display: block; }
.sample-readout { flex: 1; min-width: 0; }
.design-sample .btn { pointer-events: none; }
.design-sample .actions { display: flex; flex-wrap: wrap; gap: 6px; }
@media (max-width: 600px) {
  .design-sample { flex-direction: column; gap: 12px; }
  .design-sample .glass-col { width: 130px; }
}

/* v12 — 히어로 발견 세 줄이 390 첫 화면(844px) 안에 들어오도록 */
@media (max-width: 600px) {
  .hero-fact { font-size: 11.5px; line-height: 1.44; margin-top: 4px; }
  .hero-fact-row { line-height: 1.44; margin-top: 1px; }
  .hero .who { margin-top: 4px; padding-top: 4px; }
}

/* v13 — 꾸밈 규칙을 첫 HTML <style> 안에 인라인(@media 포함) · 발견 줄 옆 GenRank 링크 · 첫 화면 안 '내일 아침 다시 보기' 버튼 */
.hf-link { font-family: var(--mono); font-size: 11px; color: var(--muted); text-decoration: none; border-bottom: 1px dotted var(--rule-strong); white-space: nowrap; }
.hf-link:hover { color: var(--red); border-bottom-color: var(--red); }
.readout-actions { margin-top: 10px; }
.readout-actions .btn { min-height: 44px; }
.btn-revisit { background: var(--amber-soft); border: 2px solid var(--ink); font-weight: 700; }
.btn-revisit:hover { background: var(--amber-soft); }
.qsrc-link { font-family: var(--mono); font-size: 11px; margin-left: 6px; color: var(--muted); text-decoration: none; border-bottom: 1px dotted var(--rule-strong); white-space: nowrap; }
.qsrc-link:hover { color: var(--red); border-bottom-color: var(--red); }
.hero-who { max-width: 1120px; margin: 0 auto; padding: 0 28px 6px; }
@media (max-width: 600px) {
  .hero-who { padding: 0 16px 6px; font-size: 11.5px; }
  .readout-actions { gap: 6px; margin-top: 8px; }
  .readout-actions .btn { font-size: 12.5px; padding: 0 8px; text-align: center; }
}

/* ==========================================================================
   v14 — 시동 버튼(원형) · 한 잔 더/빼기 · 시간 흐르기 · 자동 저장 · 지난주 훅 · 자료 옆 출처
   ========================================================================== */
.calcform { display: block; }
.hero-hook { margin-top: 6px; font-size: 12.5px; color: var(--ink-2); border-left: 3px solid var(--amber); padding-left: 9px; line-height: 1.5; }
.hero-hook b { color: var(--ink); }
.src-wrap { margin-top: 6px; font-family: var(--mono); font-size: 11px; color: var(--muted); line-height: 1.5; }
.src-line { display: inline; }
.src-a { color: var(--amber-ink); text-decoration: none; border-bottom: 1px dotted var(--rule-strong); }
.src-a:hover { color: var(--red); border-bottom-color: var(--red); }

/* ---------- 시동 버튼 ---------- */
.ignite { max-width: 1120px; margin: 0 auto; padding: 4px 28px 10px; }
.ignite-wrap { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 14px 26px; align-items: center; }
.ignite-btn { position: relative; width: 200px; height: 200px; border-radius: 50%; border: 2px solid var(--ink); background: var(--paper-3); padding: 0; display: grid; place-items: center; touch-action: manipulation; user-select: none; -webkit-user-select: none; }
.ignite-btn:focus-visible { outline: 2px solid var(--amber); outline-offset: 3px; }
.ignite-ring { position: absolute; inset: 0; width: 100%; height: 100%; transform: rotate(-90deg); }
.ignite-track { fill: none; stroke: var(--rule); stroke-width: 5; }
.ignite-fill { fill: none; stroke: #C8862A; stroke-width: 7; stroke-linecap: butt; transition: stroke-dashoffset 0.25s linear; }
.ignite-holdring { fill: none; stroke: var(--red); stroke-width: 5; opacity: 0; transition: opacity 0.12s linear; }
.ignite-btn.is-holding .ignite-holdring { opacity: 1; }
.ignite-inner { position: relative; display: flex; flex-direction: column; align-items: center; gap: 1px; line-height: 1.1; pointer-events: none; }
.ignite-cap { font-family: var(--mono); font-size: 11px; letter-spacing: 0.06em; color: var(--muted); }
.ignite-word { font-family: var(--serif); font-size: 34px; font-weight: 900; letter-spacing: -0.03em; }
.ignite-btn.is-locked .ignite-word { color: var(--red); }
.ignite-btn.is-open .ignite-word { color: var(--green); }
.ignite-btn.is-nodata .ignite-word { color: var(--muted); font-size: 22px; }
.ignite-btn.is-nodata .ignite-fill { stroke: var(--rule); }
.ignite-bac { font-family: var(--serif); font-weight: 900; font-size: 34px; letter-spacing: -0.03em; font-variant-numeric: tabular-nums; }
.ignite-bac .pct { font-size: 0.5em; font-weight: 700; margin-left: 2px; }
.ignite-hold { font-family: var(--mono); font-size: 11px; color: var(--muted); margin-top: 2px; }
.ignite-btn.is-checked { border-width: 3px; }
.ignite-side { min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.ignite-verdict { font-family: var(--serif); font-size: clamp(18px, 2.2vw, 24px); font-weight: 700; letter-spacing: -0.02em; line-height: 1.3; }
.ignite-under { font-size: 13px; color: var(--ink-2); }
.quick { display: flex; gap: 8px; }
.quick-btn { flex: 1 1 0; min-height: 50px; font-size: 16px; font-weight: 700; }
.quick-time { display: flex; flex-direction: column; gap: 2px; }
.range { width: 100%; height: 44px; margin: 0; accent-color: var(--amber); }
.tilt-btn { align-self: flex-start; min-height: 44px; }
.btn-morning { background: var(--amber-soft); border: 2px solid var(--ink); font-weight: 700; }
.btn-morning:hover { background: var(--amber-soft); }
.pickbar { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 14px; margin-top: 10px; }
.ignite-src { margin-top: 6px; }
.ignite-auto b { color: var(--ink-2); }
.risk-now { margin-top: 6px; padding-top: 6px; border-top: 1px solid var(--rule); font-size: 12px; color: var(--ink-2); line-height: 1.55; }
.risk-now b { color: var(--ink); }

/* 잔 행 API 응답 수치 */
.mg-est { display: block; font-family: var(--mono); font-size: 11px; color: var(--muted); text-align: center; padding: 0 4px 4px; line-height: 1.35; }
.mg-est b { color: var(--ink-2); font-weight: 700; }
.mg-delta { color: var(--red); }
.mg-est-none { color: var(--muted-2); }

/* /design 시동 버튼 3상태 */
.ignite-samples { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin: 6px 0 12px; }
.ignite-sample { display: flex; flex-direction: column; align-items: center; gap: 4px; border: 1px solid var(--rule-strong); background: var(--paper-3); padding: 12px 10px; text-align: center; }
.ignite-sample .ignite-btn { width: 150px; height: 150px; pointer-events: none; }
.ignite-sample .ignite-word { font-size: 26px; }
.ignite-sample .ignite-bac { font-size: 26px; }
.ignite-sample .ignite-verdict { font-size: 14px; }
.ignite-sample .ignite-under { font-size: 11.5px; color: var(--muted); }
.slow-notice { position: relative; }

@media (max-width: 900px) {
  .ignite-samples { grid-template-columns: 1fr; }
}
@media (max-width: 600px) {
  .ignite { padding: 2px 16px 8px; }
  .ignite-wrap { grid-template-columns: 1fr; gap: 6px; justify-items: center; }
  .ignite-btn { width: 168px; height: 168px; }
  .ignite-word { font-size: 28px; }
  .ignite-bac { font-size: 28px; }
  .ignite-side { width: 100%; gap: 5px; }
  .ignite-verdict { font-size: 17px; }
  .ignite-under { font-size: 12px; }
  .quick-btn { min-height: 46px; font-size: 15px; }
  .pickbar { grid-template-columns: 1fr; gap: 6px; margin-top: 6px; }
  .hero-hook { font-size: 11.5px; margin-top: 4px; padding-left: 7px; }
  .risk-now { font-size: 11px; }
  .ignite-src { font-size: 11px; }
  .ignite-sample .ignite-btn { width: 130px; height: 130px; }
  .ignite-sample .ignite-word { font-size: 22px; }
  .ignite-sample .ignite-bac { font-size: 22px; }
  .mg-est { font-size: 11px; }
}

/* v14-2 휴대폰 첫 화면(390×844) 안에 질문·술 선택까지 — 여백 줄이기 */
@media (max-width: 600px) {
  .ignite-side { gap: 4px; }
  .ignite .quick-time .flabel { font-size: 11px; line-height: 1.3; }
  #abvline { display: none; }
  .pickbar .flabel .fnote { display: none; }
  .ignite-src { display: block; }
  .ignite-src .ignite-auto { display: none; }
  .hero-fact { margin-top: 3px; }
  .hero-hook { margin-top: 3px; }
  .ignite .actions { margin-top: 0; }
}

@media (max-width: 600px) {
  .ignite-btn { width: 150px; height: 150px; }
  .ignite-word { font-size: 25px; }
  .ignite-bac { font-size: 25px; }
  .ignite-verdict { font-size: 16px; line-height: 1.25; }
  .pickbar { gap: 4px; }
  .pickbar .field { gap: 2px; }
  .pickbar .flabel { line-height: 1.2; }
  .ignite { padding-bottom: 4px; }
  .hero { padding-bottom: 4px; }
  .hero-fact { line-height: 1.4; }
}

@media (max-width: 600px) {
  .ignite-btn { width: 136px; height: 136px; }
  .ignite-word { font-size: 23px; }
  .ignite-bac { font-size: 23px; }
  .quick-btn { min-height: 44px; }
}
"""
