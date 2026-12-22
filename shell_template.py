"""BrandLens Allocator — SSR HTML 셸 템플릿 (public/shell.html 과 동일 내용. 함수 번들에 파일이 없어도 되도록 파이썬 문자열로도 둔다)."""
from __future__ import annotations



SHELL_TEMPLATE = r"""<!doctype html>
<html lang="%%LANG%%">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>%%TITLE%%</title>
  <meta name="description" content="%%DESC%%">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <link rel="canonical" href="%%CANONICAL%%">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="BrandLens Allocator">
  <meta property="og:locale" content="%%OG_LOCALE%%">
  <meta property="og:title" content="%%OG_TITLE%%">
  <meta property="og:description" content="%%OG_DESC%%">
  <meta property="og:url" content="%%CANONICAL%%">
  <meta property="og:image" content="%%OG_IMAGE%%">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="BrandLens Allocator — AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="%%OG_TITLE%%">
  <meta name="twitter:description" content="%%OG_DESC%%">
  <meta name="twitter:image" content="%%OG_IMAGE%%">
  <link rel="alternate" hreflang="ko" href="%%ALT_KO%%">
  <link rel="alternate" hreflang="en" href="%%ALT_EN%%">
  <link rel="alternate" hreflang="x-default" href="%%CANONICAL%%">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%2314532D'/%3E%3Crect x='11' y='11' width='42' height='7' fill='%23FAFAF7'/%3E%3Crect x='11' y='25' width='29' height='7' fill='%23FAFAF7'/%3E%3Crect x='11' y='39' width='36' height='7' fill='%23FAFAF7'/%3E%3Crect x='11' y='52' width='18' height='4' fill='%23C2410C'/%3E%3C/svg%3E">
  <link rel="stylesheet" href="/styles.css">
  <link rel="stylesheet" href="/responsive.css">
  %%JSONLD%%
</head>
<body data-view="%%VIEW%%">
  <header class="topbar" id="topbar">
    <div class="topbar-inner">
      <a class="brand" href="/" data-action="home" aria-label="BrandLens Allocator 홈">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 40 40" width="34" height="34"><rect width="40" height="40" fill="#14532D"/><rect x="7" y="7" width="26" height="4" fill="#FAFAF7"/><rect x="7" y="15" width="18" height="4" fill="#FAFAF7"/><rect x="7" y="23" width="22" height="4" fill="#FAFAF7"/><rect x="7" y="31" width="12" height="3" fill="#C2410C"/></svg>
        </span>
        <span class="brand-text">
          <strong>BrandLens <em class="brand-em">Allocator</em></strong>
          <span class="brand-sub" id="brand-sub">AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터</span>
        </span>
      </a>
      <nav class="topnav" aria-label="주요 메뉴">
        <a href="/#allocator">예산 배분</a>
        <a href="/findings">발견 리포트</a>
        <a href="/diff">주간 변동</a>
        <a href="/regions">지역 상권</a>
      </nav>
      <div class="topbar-right">
        <a class="week-badge" id="top-week-badge" href="/regions" title="GenRank.com 주간 측정 주">%%WEEK_BADGE%%</a>
        <span class="source-badge" id="source-badge">출처: GenRank.com</span>
        <div class="lang-switch" role="group" aria-label="Language / 언어">
          <button type="button" data-action="lang" data-lang="ko" id="lang-ko">KO</button>
          <button type="button" data-action="lang" data-lang="en" id="lang-en">EN</button>
        </div>
      </div>
    </div>
  </header>

  <div id="slow-banner" class="slow-banner" role="status" aria-live="polite" hidden>
    <span class="slow-dot" aria-hidden="true"></span>
    <div class="slow-copy">
      <b>GenRank API 응답을 불러오는 중입니다 — 서버 캐시 확인 중…</b>
      <span class="slow-steps">① 서버 캐시 확인 → ② GenRank.com API v2 응답 대기 → ③ 배분표 계산 · 3초 이상 지연되면 이 배너가 표시됩니다.</span>
    </div>
    <button type="button" class="btn btn-outline btn-sm" data-action="retry">다시 시도</button>
  </div>

  <main id="app" aria-live="polite">%%SSR_MAIN%%</main>

  <footer class="site-footer">
    <div class="footer-inner">
      <div class="footer-top">
        <div class="footer-brand">
          <span class="brand-mark small" aria-hidden="true">
            <svg viewBox="0 0 40 40" width="26" height="26"><rect width="40" height="40" fill="#14532D"/><rect x="7" y="7" width="26" height="4" fill="#FAFAF7"/><rect x="7" y="15" width="18" height="4" fill="#FAFAF7"/><rect x="7" y="23" width="22" height="4" fill="#FAFAF7"/><rect x="7" y="31" width="12" height="3" fill="#C2410C"/></svg>
          </span>
          <div>
            <strong>BrandLens Allocator</strong>
            <p id="footer-tagline">AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터 — 매주 월요일 오전 9시, 주간 마케팅 회의 15분 전</p>
          </div>
        </div>
        <p class="footer-source" id="footer-source"><strong>출처: GenRank.com</strong> — 모든 AI 검색 지수·인용 데이터는 <a href="https://www.genrank.com" target="_blank" rel="noopener">GenRank.com</a> API v2에서 제공됩니다.</p>
      </div>
      <p class="footer-note" id="footer-note">BrandLens Allocator의 배분 금액·지수·처방은 GenRank.com 공식 지표가 아닌 자체 분석이며, AI 추천 순위는 품질·판매 순위를 의미하지 않습니다. 데이터 라이선스: GenRank.com Data (출처 표시).</p>
      <p class="footer-meta" id="footer-meta">GenRank.com API v2 · BrandLens는 서버에서만 API 키를 사용합니다.</p>
    </div>
  </footer>

  <div id="modal-root"></div>
  <div id="toast" class="toast" role="status" aria-live="polite"></div>
  <script>window.__SSR__ = %%SSR_DATA%%;</script>
  <script src="/i18n.js"></script>
  <script src="/app.js"></script>
</body>
</html>
"""
