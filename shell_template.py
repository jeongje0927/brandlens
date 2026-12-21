"""BrandLens — SSR HTML 셸 템플릿 (public/shell.html 과 동일 내용. 함수 번들에 파일이 없어도 되도록 파이썬 문자열로도 둔다).
"""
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
  <meta property="og:site_name" content="BrandLens">
  <meta property="og:locale" content="%%OG_LOCALE%%">
  <meta property="og:title" content="%%OG_TITLE%%">
  <meta property="og:description" content="%%OG_DESC%%">
  <meta property="og:url" content="%%CANONICAL%%">
  <meta property="og:image" content="%%OG_IMAGE%%">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="BrandLens — AI 검색 브랜드 진단 · 월요 마케팅 실행 브리프">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="%%OG_TITLE%%">
  <meta name="twitter:description" content="%%OG_DESC%%">
  <meta name="twitter:image" content="%%OG_IMAGE%%">
  <link rel="alternate" hreflang="ko" href="%%ALT_KO%%">
  <link rel="alternate" hreflang="en" href="%%ALT_EN%%">
  <link rel="alternate" hreflang="x-default" href="%%CANONICAL%%">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%2314182F'/%3E%3Ccircle cx='29' cy='29' r='13' fill='none' stroke='%23FFB020' stroke-width='5'/%3E%3Cpath d='M39 39l12 12' stroke='%23FFB020' stroke-width='6' stroke-linecap='round'/%3E%3Ccircle cx='29' cy='29' r='4' fill='%2360A5FA'/%3E%3C/svg%3E">
  <link rel="stylesheet" href="/styles.css">
  <link rel="stylesheet" href="/responsive.css">
  %%JSONLD%%
</head>
<body data-view="%%VIEW%%">
  <header class="topbar" id="topbar">
    <div class="topbar-inner">
      <a class="brand" href="/" data-action="home" aria-label="BrandLens 홈">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 40 40" width="34" height="34"><defs><linearGradient id="lgm" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFB020"/><stop offset="1" stop-color="#F97316"/></linearGradient></defs><rect width="40" height="40" rx="11" fill="#14182F"/><circle cx="18" cy="18" r="8.5" fill="none" stroke="url(#lgm)" stroke-width="3.4"/><path d="M24.5 24.5L31 31" stroke="url(#lgm)" stroke-width="3.8" stroke-linecap="round"/><circle cx="18" cy="18" r="2.8" fill="#60A5FA"/></svg>
        </span>
        <span class="brand-text">
          <strong>BrandLens</strong>
          <span class="brand-sub" id="brand-sub">AI 검색 브랜드 진단</span>
        </span>
      </a>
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

  <main id="app" aria-live="polite">%%SSR_MAIN%%</main>

  <footer class="site-footer">
    <div class="footer-inner">
      <div class="footer-top">
        <div class="footer-brand">
          <span class="brand-mark small" aria-hidden="true">
            <svg viewBox="0 0 40 40" width="26" height="26"><rect width="40" height="40" rx="11" fill="#232A4D"/><circle cx="18" cy="18" r="8.5" fill="none" stroke="#FFB020" stroke-width="3.4"/><path d="M24.5 24.5L31 31" stroke="#FFB020" stroke-width="3.8" stroke-linecap="round"/><circle cx="18" cy="18" r="2.8" fill="#60A5FA"/></svg>
          </span>
          <div>
            <strong>BrandLens</strong>
            <p id="footer-tagline">AI 검색 시대의 브랜드 진단 · 월요 마케팅 실행 워크플로우</p>
          </div>
        </div>
        <p class="footer-source" id="footer-source"><strong>출처: GenRank.com</strong> — 모든 AI 검색 지수·인용 데이터는 <a href="https://www.genrank.com" target="_blank" rel="noopener">GenRank.com</a> API v2에서 제공됩니다.</p>
      </div>
      <p class="footer-note" id="footer-note">BrandLens의 지수·처방은 GenRank.com 공식 지표가 아닌 자체 분석이며, AI 추천 순위는 품질·판매 순위를 의미하지 않습니다. 데이터 라이선스: GenRank.com Data (출처 표시).</p>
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
