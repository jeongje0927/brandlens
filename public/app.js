/* ==========================================================================
   BrandLens Allocator — AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터
   바닐라 JS, 외부 라이브러리 없음. 모든 데이터는 우리 서버(/api/*)를 거쳐 GenRank.com API v2 에서 온다.
   파일 앞부분 핵심: api() 25초 타임아웃 · 3초 초과 지연 시 느린 응답 배너 · 오류/빈 결과 재시도 UI
   ========================================================================== */
(function () {
  'use strict';

  // ------------------------------------------------------------------ 요청·오류 처리 (파일 앞부분: 100줄 이내)
  const SLOW_MS = 3000;   // 3초 초과 지연 → 진행 단계 배너
  const SLOW_TEXT = 'GenRank API 응답을 불러오는 중입니다 — 서버 캐시 확인 중…';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const safeUrl = (u) => (/^https?:\/\//i.test(String(u || '')) ? String(u) : '#');
  const safeHref = (u) => { const s = String(u || ''); return /^(https?:\/\/|\/)/i.test(s) ? s : '#'; };

  const __slowTimers = new Map();
  let __slowPending = 0;
  function showSlowBanner() {
    const el = document.getElementById('slow-banner');
    if (el) { const b = el.querySelector('b'); if (b) b.textContent = SLOW_TEXT; el.hidden = false; }
  }
  function armSlowBanner(key) {
    __slowPending += 1;
    __slowTimers.set(key, setTimeout(showSlowBanner, SLOW_MS));   // 3초 넘게 걸리면 배너 표시
  }
  function settleSlowBanner(key) {
    const timer = __slowTimers.get(key);
    if (!timer) return;
    clearTimeout(timer);
    __slowTimers.delete(key);
    __slowPending = Math.max(0, __slowPending - 1);
    if (__slowPending === 0) { const el = document.getElementById('slow-banner'); if (el) el.hidden = true; }
  }

  function qsOf(params) {
    const p = new URLSearchParams();
    Object.keys(params || {}).forEach((k) => { const v = params[k]; if (v !== undefined && v !== null && v !== '') p.set(k, v); });
    return p.toString();
  }
  // 25초 타임아웃(AbortController) + 3초 지연 시 느린 응답 배너 + 429/5xx/네트워크 오류 안내
  async function api(name, params, opts) {
    const qs = qsOf(params);
    const key = name + '?' + qs;
    if (window.__SSR__ && Object.prototype.hasOwnProperty.call(window.__SSR__, key)) {
      return JSON.parse(JSON.stringify(window.__SSR__[key]));
    }
    if (window.__SNAPSHOT__ && Object.prototype.hasOwnProperty.call(window.__SNAPSHOT__, key)) {
      return JSON.parse(JSON.stringify(window.__SNAPSHOT__[key]));
    }
    if (window.__SNAPSHOT_MODE__) {
      const err = new Error('Snapshot data missing: ' + key); err.status = 503; err.code = 'SNAPSHOT_MISSING'; throw err;
    }
    const timeoutMs = (opts && opts.timeoutMs) || 25000;
    const ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), timeoutMs) : null;
    armSlowBanner(key);
    let res;
    try {
      res = await fetch('/api/' + name + '?' + qs, { headers: { Accept: 'application/json' }, signal: ctrl ? ctrl.signal : undefined });
    } catch (e) {
      if (timer) clearTimeout(timer);
      settleSlowBanner(key);
      const aborted = e && (e.name === 'AbortError' || e.code === 20);
      const err = new Error(aborted ? T().errTimeout : T().errNetwork);
      err.status = aborted ? 408 : 0; err.code = aborted ? 'TIMEOUT' : 'NETWORK';
      throw err;
    }
    if (timer) clearTimeout(timer);
    settleSlowBanner(key);
    let body = null;
    try { body = await res.json(); } catch (e) { /* ignore */ }
    if (!res.ok) {
      const err = new Error((body && body.error) || ('HTTP ' + res.status));
      err.status = res.status; err.code = body && body.code; err.retry_after = body && body.retry_after; throw err;
    }
    return body;
  }

  function errorMessage(err) {
    const t0 = T();
    const status = err && err.status;
    const code = err && err.code;
    if (status === 429) return (err.retry_after ? t0.err429.replace('{s}', err.retry_after) : t0.err429b);
    if (status === 408 || code === 'TIMEOUT') return t0.errTimeout;
    if (status === 0 || code === 'NETWORK') return t0.errNetwork;
    if (code === 'SERVER_KEY_MISSING') return t0.errServerKey;
    if (status === 502 || status === 503 || status === 504) return t0.errUpstream + (err && err.message ? ' (' + err.message + ')' : '');
    return (err && err.message) || t0.errGeneric;
  }

  // ------------------------------------------------------------------ utils / colors / icons
  const nfmt = (n) => (n == null || isNaN(n) ? '—' : Number(n).toLocaleString(state.lang === 'ko' ? 'ko-KR' : 'en-US'));
  const pct = (v, d = 1) => (v == null || isNaN(v) ? '—' : (Number(v) * 100).toFixed(d) + '%');
  const pctp = (v, d = 1) => (v == null || isNaN(v) ? '—' : Number(v).toFixed(d) + '%');
  const weekFmt = (iso) => (iso ? String(iso).slice(0, 10).replace(/-/g, '.') : '—');
  const shortWeek = (iso) => (iso ? String(iso).slice(5, 10).replace('-', '.') : '—');
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const initials = (name) => { const s = String(name || '?').trim(); return s ? s.slice(0, 1).toUpperCase() : '?'; };
  const stripTags = (s) => String(s || '').replace(/<[^>]+>/g, '');
  const wonFmt = (n) => (n == null || isNaN(n) ? '—' : Number(n).toLocaleString(state.lang === 'ko' ? 'ko-KR' : 'en-US') + (state.lang === 'ko' ? '원' : ' KRW'));
  const wonShort = (n) => {
    const v = Number(n) || 0;
    if (state.lang === 'en') return '₩' + v.toLocaleString('en-US');
    return (v >= 10000 && v % 10000 === 0) ? (v / 10000).toLocaleString('ko-KR') + '만 원' : v.toLocaleString('ko-KR') + '원';
  };
  const BRAND_COLOR = '#14532D';
  const COMP_COLORS = ['#C2410C', '#3F3F46', '#92610C'];
  const OTHER_COLOR = '#A1A1AA';
  const TYPE_COLORS = { portal: '#14532D', social: '#C2410C', community: '#92610C', directory: '#3F3F46', shopping: '#6B7280', media: '#18181B', reference: '#71717A', public: '#A1A1AA', other: '#D4D4D8' };

  // ------------------------------------------------------------------ icons (인라인 SVG, 이모지 없음)
  const ICON_PATHS = {
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    close: '<path d="M6 6l12 12M18 6L6 18"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    arrowRight: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    arrowUp: '<path d="M12 19V5M6 11l6-6 6 6"/>',
    arrowDown: '<path d="M12 5v14M6 13l6 6 6-6"/>',
    spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    trophy: '<path d="M8 4h8v5a4 4 0 01-8 0V4zM5 6H3v2a3 3 0 003 3M19 6h2v2a3 3 0 01-3 3M12 13v4M8 21h8M9 17h6"/>',
    chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    link: '<path d="M10 14a5 5 0 007 0l2-2a5 5 0 00-7-7l-1 1M14 10a5 5 0 00-7 0l-2 2a5 5 0 007 7l1-1"/>',
    copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 012-2h9"/>',
    print: '<path d="M6 9V3h12v6M6 18H4a2 2 0 01-2-2v-5a2 2 0 012-2h16a2 2 0 012 2v5a2 2 0 01-2 2h-2M6 14h12v7H6z"/>',
    doc: '<path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
    alert: '<path d="M12 9v4M12 17h.01M10.3 3.9L2.7 17a2 2 0 001.7 3h15.2a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z"/>',
    check: '<path d="M4 12l5 5L20 6"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 010 18M12 3a15 15 0 000 18"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0113 0M16 4.5a3.5 3.5 0 010 7M21.5 20a6.5 6.5 0 00-4.5-6.2"/>',
    radar: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="M12 12l6-6"/>',
    bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    book: '<path d="M4 5a2 2 0 012-2h14v18H6a2 2 0 01-2-2V5zM4 17a2 2 0 012-2h14"/>',
    quote: '<path d="M7 7h4v4c0 3-1.5 5-4 6M15 7h4v4c0 3-1.5 5-4 6"/>',
    external: '<path d="M14 4h6v6M20 4l-9 9M10 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-4"/>',
    layers: '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5M3 17l9 5 9-5"/>',
    compass: '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
    shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>'
  };
  const icon = (name, cls = '') => `<svg class="ic ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[name] || ''}</svg>`;

  // ------------------------------------------------------------------ i18n
  const I18N = (typeof window !== 'undefined' && window.BRANDLENS_I18N) || { ko: {}, en: {} };

  // ------------------------------------------------------------------ state
  const state = {
    lang: 'ko',
    view: 'home',
    brand: null,
    cat: null,
    comps: [],
    data: null,
    catData: null,
    presets: {},
    filter: 'all',
    loaderTimer: null,
    booted: false,
    graph: null,
    trend: null,
    modalSlug: null,
    home: null,
    questionData: null,
    allocBudget: 2000000,
    allocGoal: 'sources',
    allocCache: {},
    allocRetry: null,
    allocTimer: null
  };

  function T() { return I18N[state.lang] || I18N.ko; }
  function t(key, params) {
    const dict = T();
    let s = dict[key];
    if (s === undefined) s = I18N.ko[key];
    if (s === undefined) return key;
    if (typeof s === 'function') return s(params || {});
    if (params) s = String(s).replace(/\{(\w+)\}/g, (m, k) => (params[k] !== undefined && params[k] !== null ? params[k] : m));
    return s;
  }
  const typeLabel = (ty) => t('t' + (ty || 'other'));
  const typeColor = (ty) => TYPE_COLORS[ty] || TYPE_COLORS.other;

  // ------------------------------------------------------------------ toast / loader
  let toastTimer = null;
  function showToast(msg) {
    const el = $('#toast'); if (!el) return;
    el.textContent = msg; el.classList.add('show');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove('show'), 2300);
  }

  function showLoader() {
    const app = $('#app');
    app.innerHTML = `<div class="loader"><div class="spinner"></div><h2>${esc(t('loadingTitle'))}</h2><p class="loader-hint">${esc(t('loadingHint'))}</p><ol class="loader-steps" id="loader-steps">${[1, 2, 3, 4].map((i) => `<li class="${i === 1 ? 'on' : ''}"><span class="bullet"></span>${esc(t('loading' + i))}</li>`).join('')}</ol><div class="loader-slow" id="loader-slow" hidden><p>${esc(SLOW_TEXT)}</p><span class="slow-steps">① 서버 캐시 확인 → ② GenRank.com API v2 응답 대기 → ③ 배분표 계산 · 3초 이상 지연 시 표시</span><div style="margin-top:8px"><button type="button" class="btn btn-outline btn-sm" data-action="retry">${esc(t('retry'))}</button></div></div></div>`;
    clearInterval(state.loaderTimer);
    let i = 1;
    const started = Date.now();
    let slowShown = false;
    state.loaderTimer = setInterval(() => {
      const items = $$('#loader-steps li'); if (!items.length) { clearInterval(state.loaderTimer); return; }
      i = Math.min(i + 1, items.length);
      items.forEach((li, idx) => li.classList.toggle('on', idx < i));
      if (!slowShown && Date.now() - started > SLOW_MS) { slowShown = true; const slow = $('#loader-slow'); if (slow) slow.hidden = false; const sb = document.getElementById('slow-banner'); if (sb) sb.hidden = false; }
    }, 650);
  }
  function stopLoader() { clearInterval(state.loaderTimer); state.loaderTimer = null; }

  function renderError(err) {
    stopLoader();
    const msg = errorMessage(err);
    const status = err && err.status;
    const hint = (status === 429 || status === 502 || status === 503 || status === 504 || status === 408 || status === 0 || (err && err.code === 'TIMEOUT')) ? T().errHint : '';
    $('#app').innerHTML = `<div class="error-box"><div class="err-icon">${icon('alert', 'ic-20')}</div><h2>${esc(t('errorTitle'))}</h2><p>${esc(msg)} ${err && err.code ? `<span class="chip">${esc(err.code)}</span>` : ''}</p>${hint ? `<p class="answers-line">${esc(hint)}</p>` : ''}<div class="error-actions"><button class="btn btn-primary" data-action="retry">${icon('bolt')}${esc(t('retry'))}</button><button class="btn btn-outline" data-action="home">${esc(t('backHome'))}</button></div></div>`;
  }

  // ------------------------------------------------------------------ header/footer lang
  function setMeta(opts) {
    if (!opts) return;
    if (opts.title) document.title = opts.title;
    const setAttr = (sel, attr, val) => { const el = document.querySelector(sel); if (el && val != null) el.setAttribute(attr, val); };
    if (opts.description) {
      setAttr('meta[name="description"]', 'content', opts.description);
      setAttr('meta[property="og:description"]', 'content', opts.description);
      setAttr('meta[name="twitter:description"]', 'content', opts.description);
    }
    if (opts.title) {
      setAttr('meta[property="og:title"]', 'content', opts.title);
      setAttr('meta[name="twitter:title"]', 'content', opts.title);
    }
    if (opts.canonical) {
      setAttr('link[rel="canonical"]', 'href', opts.canonical);
      setAttr('meta[property="og:url"]', 'content', opts.canonical);
    }
  }
  const siteOrigin = () => (location.origin && location.origin.startsWith('http') ? location.origin : 'https://brandlens-jeongje0927.vercel.app');

  function applyChrome() {
    document.documentElement.lang = state.lang;
    const sub = $('#brand-sub'); if (sub) sub.textContent = t('brandSub');
    const sb = $('#source-badge'); if (sb) sb.textContent = t('source');
    const ko = $('#lang-ko'), en = $('#lang-en');
    if (ko) ko.classList.toggle('on', state.lang === 'ko');
    if (en) en.classList.toggle('on', state.lang === 'en');
    const ft = $('#footer-tagline'); if (ft) ft.textContent = t('footerTagline');
    const fs = $('#footer-source'); if (fs) fs.innerHTML = `<strong>${esc(t('footerSourcePre'))}</strong>${esc(t('footerSourceText'))}<a href="https://www.genrank.com" target="_blank" rel="noopener">${esc(t('footerSourceLink'))}</a>${esc(t('footerSourceAfter'))}`;
    const fn = $('#footer-note'); if (fn) fn.textContent = t('footerNote');
    const fm = $('#footer-meta'); if (fm) fm.textContent = t('footerMeta');
  }

  function setLang(lang) {
    state.lang = LANGS.includes(lang) ? lang : 'ko';
    state.home = null;
    state.allocCache = {};
    state.allocRetry = null;
    try { localStorage.setItem('bl_lang', state.lang); } catch (e) { /* ignore */ }
    applyChrome();
  }
  const LANGS = ['ko', 'en'];

  // ------------------------------------------------------------------ router
  function buildUrl(params) {
    const p = params || {};
    const query = new URLSearchParams();
    let path = '/';
    if (p.qslug) path = '/question/' + encodeURIComponent(p.qslug);
    else if (p.page === 'regions') path = '/regions';
    else if (p.brand) {
      path = '/brand/' + encodeURIComponent(p.brand);
      if (p.cat) query.set('cat', p.cat);
    } else if (p.cat && p.page !== 'brand') {
      path = '/category/' + encodeURIComponent(p.cat);
    }
    if (p.lang && p.lang !== 'ko') query.set('lang', p.lang);
    if (p.comp) query.set('comp', p.comp);
    if (p.openq) query.set('openq', p.openq);
    const qs = query.toString();
    return path + (qs ? '?' + qs : '');
  }
  function pushUrl(params, replace) {
    const url = buildUrl(params);
    try { history[replace ? 'replaceState' : 'pushState'](null, '', url); } catch (e) { /* ignore */ }
  }
  function go(params) {
    closeModal(true);
    pushUrl(Object.assign({ lang: state.lang }, params), false);
    route();
  }

  function parseLoc() {
    const p = new URLSearchParams(location.search);
    const path = location.pathname.replace(/\/+$/, '') || '/';
    let page = 'home', brand = null, cat = null, qslug = null, m;
    if ((m = path.match(/^\/brand\/(.+)$/))) { page = 'brand'; brand = decodeURIComponent(m[1]); cat = p.get('cat') || null; }
    else if ((m = path.match(/^\/category\/(.+)$/))) { page = 'category'; cat = decodeURIComponent(m[1]); }
    else if ((m = path.match(/^\/question\/(.+)$/))) { page = 'question'; qslug = decodeURIComponent(m[1]); }
    else if (path === '/regions') { page = 'regions'; brand = p.get('brand') || null; }
    else if (path === '/findings') { page = 'findings'; }
    else if (path === '/diff') { page = 'diff'; brand = p.get('brand') || null; }
    else if (p.get('brand')) { page = 'brand'; brand = p.get('brand'); cat = p.get('cat') || null; }
    else if (p.get('cat')) { page = 'category'; cat = p.get('cat'); }
    return { page, brand, cat, comp: p.get('comp') || null, openq: p.get('openq') || null, lang: p.get('lang') || null, qslug,
      budget: p.get('budget') || null, goal: p.get('goal') || null };
  }

  async function route() {
    stopLoader();
    const q = parseLoc();
    if (q.lang && LANGS.includes(q.lang)) setLang(q.lang);
    // /findings · /diff 는 서버 렌더 정적 리포트 — JS 가 #app 을 덮어쓰지 않고 셸만 맞춘다
    if (q.page === 'findings' || q.page === 'diff') { applyChrome(); return; }
    if (q.budget) state.allocBudget = normBudget(q.budget);
    if (q.goal) state.allocGoal = q.goal;
    applyChrome();
    if (q.page === 'brand' && q.brand) { await loadDiagnosis(q.brand, q.cat, q.comp, q.openq); }
    else if (q.page === 'category' && q.cat) { await loadCategory(q.cat); }
    else if (q.page === 'question' && q.qslug) { await loadQuestionPage(q.qslug); }
    else if (q.page === 'regions') { await renderRegionsPage(q.brand); }
    else { state.view = 'home'; await renderHome(); }
    window.scrollTo({ top: 0, behavior: 'instant' in window ? 'instant' : 'auto' });
  }

  // ------------------------------------------------------------------ search component
  let searchSeq = 0;
  function attachSearch(root, opts) {
    const input = root.querySelector('input');
    const drop = root.querySelector('.suggest');
    if (!input || !drop) return;
    let timer = null, seq = 0, items = [], active = -1, lastFocus = false;

    function close() { drop.classList.add('hidden'); drop.innerHTML = ''; active = -1; items = []; }
    function fallbackSuggested() {
      const pr = state.presets && state.presets[state.lang];
      const out = [];
      if (pr && pr.presets) pr.presets.forEach((p) => { (p.leaders || []).slice(0, 1).forEach((l) => out.push({ slug: l.slug, name: l.name, category_key: p.key, category_name: p.name })); });
      return out;
    }
    function renderList(list, suggested, errMsg) {
      items = list; active = -1;
      if (!list.length) {
        const sugLen = (suggested && suggested.length) ? suggested.length : 0;
        const list2 = sugLen ? suggested : fallbackSuggested();
        const sugg = list2.map((s) => `<button type="button" class="sug" data-action="diagnose-brand" data-slug="${esc(s.slug)}" data-cat="${esc(s.category_key || '')}">${icon('plus')}${esc(s.name)}${s.category_name ? ` <small>· ${esc(s.category_name)}</small>` : ''}</button>`).join('');
        drop.innerHTML = `<div class="suggest-empty">${esc(errMsg || t('searchEmpty2'))}</div>${sugg ? `<div class="suggest-title">${esc(t('searchSuggestTitle'))}</div><div class="suggest-chips">${sugg}</div>` : ''}`;
        drop.classList.remove('hidden'); return;
      }
      drop.innerHTML = list.map((e, i) => {
        const cats = (e.categories || []).slice(0, 2).map((c) => c.name).filter(Boolean).join(' · ');
        const inc = e.score_summary && e.score_summary.inclusion_rate_4w;
        return `<div class="suggest-item" role="option" data-idx="${i}"><div class="suggest-avatar">${esc(initials(e.name))}</div><div class="suggest-main"><div class="suggest-name">${esc(e.name)}</div><div class="suggest-meta">${esc([e.type, cats].filter(Boolean).join(' · ') || '—')}</div></div>${inc != null ? `<span class="suggest-rate">${esc(pct(inc, 1))}</span>` : ''}</div>`;
      }).join('');
      drop.classList.remove('hidden');
    }
    async function runSearch(q) {
      const my = ++seq;
      try {
        const data = await api('search', { q, language: state.lang, limit: 8 });
        if (my !== seq) return;
        // 스냅샷 모드에서 해당 질의 데이터가 없으면 빈 목록으로 처리
        renderList(data.entities || [], data.suggested || []);
      } catch (e) {
        if (my !== seq) return;
        if (e && e.code === 'SNAPSHOT_MISSING') { renderList([]); return; }
        renderList([], [], errorMessage(e));
      }
    }
    input.addEventListener('input', () => {
      const q = input.value.trim();
      clearTimeout(timer);
      if (q.length < 2) { close(); return; }
      timer = setTimeout(() => runSearch(q), 220);
    });
    input.addEventListener('keydown', (e) => {
      if (drop.classList.contains('hidden')) return;
      if (e.key === 'ArrowDown') { e.preventDefault(); active = Math.min(active + 1, items.length - 1); paintActive(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); active = Math.max(active - 1, 0); paintActive(); }
      else if (e.key === 'Enter') { if (active >= 0 && items[active]) { e.preventDefault(); choose(items[active]); } else { e.preventDefault(); const q = input.value.trim(); if (q.length >= 2 && !items.length) runSearch(q); else if (items.length) choose(items[0]); else if (opts.onSubmit) opts.onSubmit(q); } }
      else if (e.key === 'Escape') { close(); }
    });
    function paintActive() { $$('.suggest-item', drop).forEach((el, i) => el.classList.toggle('active', i === active)); }
    drop.addEventListener('mousedown', (e) => {
      const it = e.target.closest('.suggest-item'); if (!it) return;
      e.preventDefault(); const idx = Number(it.dataset.idx); if (items[idx]) choose(items[idx]);
    });
    function choose(entity) { close(); input.value = entity.name; if (opts.onSelect) opts.onSelect(entity); }
    document.addEventListener('click', (e) => { if (!root.contains(e.target)) close(); });
    input.addEventListener('focus', () => { lastFocus = true; });
  }

  // ------------------------------------------------------------------ home view
  function weekBadgeText(wk) {
    if (!wk) return '';
    const prefix = state.lang === 'ko' ? '측정 주: ' : 'Week: ';
    return prefix + (wk.label_full || wk.label || '');
  }
  function updateWeekBadge(wk) {
    const el = $('#top-week-badge');
    if (el && wk) el.innerHTML = `<span class="wb-dot"></span>${esc(weekBadgeText(wk))}`;
  }
  function verdictChip(v) {
    return `<span class="verdict v-${esc(v)}">${esc(t('verdict_' + v))}</span>`;
  }
  function externalLink(url, label) {
    if (!url) return '';
    return `<a class="ext-link" href="${esc(safeUrl(url))}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  }
  function personaHtml(up) {
    if (!up || !up.line) return '';
    return `<div class="persona-box">
      <p class="persona-line">${icon('clock')}<span>${esc(up.line)}</span></p>
      <dl class="persona-grid">
        <div><dt>${esc(t('personaWho'))}</dt><dd>${esc(up.who || '')}</dd></div>
        <div><dt>${esc(t('personaWhen'))}</dt><dd>${esc(up.when || '')}</dd></div>
        <div><dt>${esc(t('personaBefore'))}</dt><dd>${esc(up.before || '')}</dd></div>
        <div><dt>${esc(t('personaAfter'))}</dt><dd><b>${esc(up.after || '')}</b></dd></div>
      </dl>
    </div>`;
  }

  function briefingHtml(home) {
    const d = home && home.diagnosis;
    if (!d) return `<div class="callout warn">${esc(t('errGeneric'))}${home && home.error ? ' — ' + esc(home.error) : ''}</div>`;
    const b = d.brand || {}, c = d.category || {}, sc = d.score || {}, inc = d.inclusion || {};
    const rg = d.regions_gap || {};
    const wl = d.workflow_links || {};
    const vc = d.verdict_counts || {};
    const vcTxt = ['gap', 'behind', 'parity', 'lead', 'dominant', 'open'].filter((k) => vc[k]).map((k) => `${t('verdict_' + k)} ${vc[k]}`).join(' · ');
    const qRows = (d.losses || []).concat(d.wins || []).slice(0, 6).map((q) => `<div class="ssr-q-row">
        ${verdictChip(q.verdict)}
        <span class="ssr-q-text"><a href="/question/${encodeURIComponent(q.slug)}">${esc(q.text)}</a> <a class="ext-mini" href="${esc(safeUrl(q.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></span>
        <span class="ssr-q-num"><b>${esc(state.lang === 'ko' ? '우리 ' : 'us ')}${esc(pct(q.ours, 1))}</b> vs ${esc(q.rival_name || '—')} ${esc(q.rival_inclusion != null ? pct(q.rival_inclusion, 1) : '—')}</span>
      </div>`).join('');
    const gaps = (d.source_gaps || []).map((g) => `<li><b>${esc(g.domain)}</b> <span class="badge-type">${esc(typeLabel(g.type))}</span> — ${esc(t('srcResponses', { n: nfmt(g.responses) }))} · ${esc(t('srcQuestions', { n: nfmt(g.questions) }))}${g.rivals && g.rivals.length ? ` · ${esc(t('briefRivals'))}: ${esc(g.rivals.map((r) => `${r.name} ${r.answers}`).join(', '))}` : ''}</li>`).join('');
    const plan = (d.weekly_plan || []).map((p) => `<li class="ssr-plan-item"><span class="plan-day">${esc(p.day)} ${esc(p.date_label)} ${esc(p.start)}</span><span class="rx-pri">P${esc(p.priority)}</span>
        <div class="plan-body"><b>${esc(p.title)}</b>${p.budget_krw ? ` <span class="alloc-tag">${esc(state.lang === 'ko' ? '예산 ' : 'budget ')}${esc(p.budget_label || wonShort(p.budget_krw))}</span>` : ''}<div class="plan-action">${esc(p.action)}</div>${p.evidence && p.evidence.length ? `<div class="plan-ev">${esc(t('rxEvidence'))}: ${esc(p.evidence.join(' · '))}</div>` : ''}</div></li>`).join('');
    let regionHtml = '';
    if (rg.available) {
      const rows = (rg.regions || []).slice(0, 6).map((r) => `<tr><td class="heat-name">${esc(r.name)}</td><td><span class="chip">${esc(pct(r.rate_4w, 1))}</span></td><td class="${r.delta_pp > 0 ? 'delta-up' : 'delta-down'}">${esc((r.delta_pp > 0 ? '+' : '') + r.delta_pp + '%p')}</td><td>${esc(pct(r.week_rate, 1))}</td><td>${r.rank_in_region ? esc(t('rankOf', { r: r.rank_in_region, t: r.total_ranked })) : '—'}</td><td>${esc((r.top_entities && r.top_entities[0] && r.top_entities[0].name) || '—')}</td><td><a class="ext-mini" href="${esc(safeUrl(r.genrank_url))}" target="_blank" rel="noopener noreferrer">↗</a></td></tr>`).join('');
      regionHtml = `<div class="panel-title">${esc(t('regionTitle'))}</div><p class="answers-line">${esc(rg.summary || '')}</p>
        <div class="heat-scroll"><table class="heat"><thead><tr><th>${esc(t('regionCol'))}</th><th>${esc(t('regionOurRate'))}</th><th>${esc(t('regionDelta'))}</th><th>${esc(t('regionWeek'))}</th><th>${esc(t('regionRank'))}</th><th>${esc(t('regionTop'))}</th><th>GenRank.com</th></tr></thead><tbody>${rows}</tbody></table></div>
        ${rg.priority_regions && rg.priority_regions.length ? `<p class="callout warn"><b>${esc(t('regionPriority'))}:</b> ${esc(rg.priority_regions.map((x) => x.name).join(', '))}</p>` : ''}
        <p class="answers-line"><a href="/regions?brand=${encodeURIComponent(b.slug || '')}">${esc(t('regionOpen'))} →</a></p>`;
    }
    return `
      <article class="card section-body ssr-diag briefing-card">
        <div class="briefing-head">
          <div class="brand-identity">
            <div class="brand-avatar" aria-hidden="true">${esc(initials(b.name))}</div>
            <div style="min-width:0">
              <div class="brand-type">${esc(t('briefingTitle'))} · ${esc(d.week_label_full || d.week_label || '')}</div>
              <h3 class="brand-name">${esc(b.name)}</h3>
              <div class="badge-row">
                <a class="chip chip--amber" href="${esc(safeUrl(c.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(c.name)} ${esc(c.rank)}위 / ${esc(nfmt(c.total))} · GenRank.com ↗</a>
                <span class="chip week-chip">${esc(t('weekChipPrefix'))} ${esc(d.week_label_full || d.week_label || '')}</span>
                <a class="chip chip--outline" href="/category/${encodeURIComponent(c.key || '')}">${esc(t('catExplore'))}</a>
              </div>
            </div>
          </div>
          <a class="btn btn-primary" href="/brand/${encodeURIComponent(b.slug || '')}">${esc(t('briefingOpen', { brand: b.name }))} ${icon('arrowRight')}</a>
        </div>
        <div class="ssr-kpis">
          <div class="kpi-card"><div class="kpi-label">${esc(t('scoreTitle'))}</div><div class="kpi-value">${esc(sc.value != null ? Number(sc.value).toFixed(1) : '—')} <small>${esc(sc.grade || '')}</small></div><div class="kpi-sub">${esc(state.lang === 'ko' ? '업계 순위 50% + 점유율 30% + 질문 커버리지 20% · 자체 합성 지표' : 'standing 50% + share 30% + coverage 20% · own composite metric')}</div></div>
          <div class="kpi-card"><div class="kpi-label">${esc(t('kpiInclusion'))}</div><div class="kpi-value">${esc(pct(inc.rate, 1))}</div><div class="kpi-sub">${esc(t('kpiInclusionSub', { mentions: nfmt(inc.mentions), trials: nfmt(inc.trials) }))}</div></div>
          <div class="kpi-card"><div class="kpi-label">${esc(t('kpiRank'))}</div><div class="kpi-value">${esc(c.rank != null ? c.rank : '—')}<small>/ ${esc(nfmt(c.total))}</small></div><div class="kpi-sub">${esc(c.name)}</div></div>
          <div class="kpi-card"><div class="kpi-label">${esc(t('sumBattle'))}</div><div class="kpi-value">${esc(d.questions_total || 0)}<small>${esc(state.lang === 'ko' ? '개 질문' : ' questions')}</small></div><div class="kpi-sub">${esc(vcTxt)}</div></div>
        </div>
        <div class="panel-title">${esc(t('battleTitle'))}</div>
        <div class="ssr-q-list">${qRows}</div>
        <div class="split-2" style="margin-top:16px">
          <div><div class="panel-title">${esc(t('srcGapTitle'))}</div><ul class="ssr-gap-list">${gaps || `<li>${esc(t('srcNoGap'))}</li>`}</ul></div>
          <div><div class="panel-title">${esc(t('calTitle'))}</div><p class="answers-line">${esc(t('calSub'))}</p>
            <div class="ssr-actions"><a class="btn btn-primary btn-sm" href="${esc(safeHref(wl.calendar_ics))}">${esc(t('calBtn'))}</a>
            <a class="btn btn-outline btn-sm" href="${esc(safeHref(wl.brief_md))}">${esc(t('briefDownload'))}</a></div></div>
        </div>
        <div class="panel-title" style="margin-top:18px">${esc(state.lang === 'ko' ? '이번 주 실행 플랜 (화~금)' : 'This week\'s execution plan (Tue–Fri)')}</div>
        <ol class="ssr-plan">${plan}</ol>
        <div style="margin-top:18px">${regionHtml}</div>
        <p class="ssr-source">${esc(t('genrankSourceLine'))} ${externalLink(b.genrank_url, t('genrankSee'))}</p>
      </article>`;
  }

  // ------------------------------------------------------------------ allocator (AI 검색 마케팅 예산·지역·매체 배분 시뮬레이터)
  function normBudget(v) {
    const raw = Math.round(Number(String(v == null ? '' : v).replace(/[^0-9]/g, '')));
    if (!raw || isNaN(raw)) return 2000000;
    return Math.max(100000, Math.min(50000000, raw));
  }

  function allocControlsHtml(a) {
    const ko = state.lang === 'ko';
    const budget = Number(a.budget_krw) || state.allocBudget || 2000000;
    const goal = a.goal || state.allocGoal || 'sources';
    const presets = a.budget_presets || [];
    const goals = a.goals || [];
    const chips = presets.map((p) => `<a class="alloc-chip${Number(p.value) === budget ? ' on' : ''}" href="?budget=${p.value}&goal=${encodeURIComponent(goal)}#allocator" data-action="alloc-budget" data-budget="${p.value}">${esc(p.label)}</a>`).join('');
    const goalHtml = goals.map((g) => {
      const sh = g.shares || {};
      const shTxt = ko
        ? `매체 ${Math.round((sh.channels || 0) * 100)}% · 지역 ${Math.round((sh.regions || 0) * 100)}% · 역전 ${Math.round((sh.rivals || 0) * 100)}%`
        : `media ${Math.round((sh.channels || 0) * 100)}% · regions ${Math.round((sh.regions || 0) * 100)}% · rivals ${Math.round((sh.rivals || 0) * 100)}%`;
      return `<a class="alloc-goal${g.id === goal ? ' on' : ''}" href="?budget=${budget}&goal=${encodeURIComponent(g.id)}#allocator" data-action="alloc-goal" data-goal="${esc(g.id)}"><b>${esc(g.label)}</b><span>${esc(shTxt)}</span></a>`;
    }).join('');
    return `
      <div class="alloc-controls" role="group" aria-label="${esc(ko ? '주간 예산·목표 입력' : 'Weekly budget and goal')}">
        <div class="alloc-ctrl">
          <span class="alloc-ctrl-label">${esc(ko ? '주간 마케팅 예산 (원)' : 'Weekly marketing budget (KRW)')}</span>
          <div class="alloc-presets">${chips}</div>
          <div class="alloc-slider">
            <input type="range" id="alloc-range" min="500000" max="5000000" step="100000" value="${clamp(budget, 500000, 5000000)}" aria-label="${esc(ko ? '주간 예산 슬라이더' : 'Budget slider')}" data-alloc-range>
            <label class="alloc-num-wrap"><input type="number" id="alloc-budget" min="100000" max="50000000" step="100000" value="${budget}" inputmode="numeric" aria-label="${esc(ko ? '주간 예산 직접 입력' : 'Budget input')}" data-alloc-number><span>${esc(ko ? '원' : 'KRW')}</span></label>
          </div>
        </div>
        <div class="alloc-ctrl">
          <span class="alloc-ctrl-label">${esc(ko ? '목표' : 'Goal')}</span>
          <div class="alloc-goals">${goalHtml}</div>
        </div>
      </div>`;
  }

  function allocReportHtml(a) {
    const ko = state.lang === 'ko';
    const budget = Number(a.budget_krw) || 0;
    const buckets = (a.buckets || []).filter((b) => (b.amount_krw || 0) > 0 || b.active);
    const channels = a.channels || [];
    const regions = a.regions || [];
    const rivals = a.rival_questions || [];
    const bdesc = ko ? {
      channels: 'AI 답변이 인용하지만 우리 답변엔 없는 도메인에 콘텐츠·제휴를 집행',
      regions: '4주 노출률이 0%로 밀린 약세 상권 질문에 로컬 콘텐츠·지도 리뷰를 집행',
      rivals: '경쟁사가 앞선 공백·열세 질문을 뒤집는 비교 콘텐츠를 집행'
    } : {
      channels: 'Content and partnerships on domains AI cites but our answers do not',
      regions: 'Local content and map reviews for weak high-street questions stuck at 0%',
      rivals: 'Comparison content to flip gap/behind questions where a rival leads'
    };
    const brandSlug = (a.brand && a.brand.slug) || '';
    const catKey = (a.category && a.category.key) || '';
    const goalId = a.goal || 'sources';
    const q = encodeURIComponent(brandSlug);
    let h = '';
    // 01 총괄
    h += `<div class="alloc-block"><div class="alloc-block-head"><span class="alloc-idx">01</span><h3>${esc(ko ? '예산 배분 총괄' : 'Allocation summary')}</h3><span class="alloc-note">${esc(ko ? '합계' : 'Total')} ${esc(wonFmt(budget))} = 100%</span></div>`;
    h += `<div class="table-scroll"><table class="alloc-table alloc-summary-table"><thead><tr><th>${esc(ko ? '버킷' : 'Bucket')}</th><th class="num">${esc(ko ? '비중' : 'Share')}</th><th class="num">${esc(ko ? '배분 금액' : 'Amount')}</th><th class="num">${esc(ko ? '집행 대상' : 'Targets')}</th><th>${esc(ko ? '집행 내용' : 'What it buys')}</th></tr></thead><tbody>`;
    buckets.forEach((b, i) => {
      const cnt = Number(b.count) || 0;
      const unit = ko ? (b.id === 'channels' ? '개 도메인' : b.id === 'regions' ? '개 상권' : '개 질문') : (b.id === 'channels' ? 'domains' : b.id === 'regions' ? 'regions' : 'questions');
      h += `<tr><td><span class="alloc-swatch sw-${i + 1}"></span><b>${esc(b.label)}</b></td><td class="num">${Number(b.share_pct || 0).toFixed(1)}%</td><td class="num strong">${esc(wonFmt(b.amount_krw))}</td><td class="num">${cnt}${unit}</td><td class="alloc-desc">${esc(bdesc[b.id] || '')}</td></tr>`;
    });
    h += `</tbody><tfoot><tr><td><b>${esc(ko ? '합계' : 'Total')}</b></td><td class="num">100%</td><td class="num strong">${esc(wonFmt(budget))}</td><td colspan="2"></td></tr></tfoot></table></div>`;
    h += '<div class="alloc-bars" aria-hidden="true">' + buckets.filter((b) => (b.share_pct || 0) > 0).map((b, i) => `<div class="alloc-bar bar-${i + 1}" style="width:${Number(b.share_pct || 0).toFixed(1)}%"><span>${esc(b.label)} ${Math.round(b.share_pct || 0)}%</span></div>`).join('') + '</div></div>';
    // 02 매체
    h += `<div class="alloc-block"><div class="alloc-block-head"><span class="alloc-idx">02</span><h3>${esc(ko ? '매체별 집행 금액 — 빠진 출처 도메인 쟁탈 ROI' : 'Spend by media domain — missing-source capture ROI')}</h3><span class="alloc-note">GET /categories/${esc(catKey)}/citations · GET /entities/${esc(brandSlug)}/graph</span></div>`;
    if (channels.length) {
      h += `<div class="table-scroll"><table class="alloc-table"><thead><tr><th class="num">#</th><th>${esc(ko ? '도메인' : 'Domain')}</th><th class="num">ROI</th><th class="num">${esc(ko ? '인용 응답' : 'Cited answers')}</th><th class="num">${esc(ko ? '인용 질문' : 'Cited Qs')}</th><th class="num">${esc(ko ? '경쟁사 인용' : 'Rival cites')}</th><th class="num">${esc(ko ? '비중' : 'Share')}</th><th class="num">${esc(ko ? '집행 금액' : 'Spend')}</th><th>GenRank.com</th></tr></thead><tbody>`;
      channels.forEach((c) => {
        h += `<tr><td class="num">${Number(c.rank) || 0}</td><td><b class="alloc-domain">${esc(c.domain)}</b> <span class="badge-type">${esc(c.type_label || typeLabel(c.type))}</span><div class="alloc-row-note">${esc(c.rationale || '')}</div></td><td class="num">${Number(c.roi_score || 0).toFixed(1)}</td><td class="num">${Number(c.citations_responses) || 0}</td><td class="num">${Number(c.citations_questions) || 0}</td><td class="num">${Number(c.rival_answers) || 0}</td><td class="num">${Number(c.share_pct || 0).toFixed(1)}%</td><td class="num strong">${esc(wonFmt(c.amount_krw))}</td><td><a class="ext-mini" href="${esc(safeUrl(c.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(ko ? '질문 보기' : 'View')} ↗</a></td></tr>`;
      });
      h += '</tbody></table></div>';
    } else {
      h += `<p class="answers-line">${esc(ko ? '이번 주 빠진 출처 도메인이 없어 매체 예산은 다른 버킷에 배분했습니다.' : 'No missing source domains; this bucket was reallocated.')}</p>`;
    }
    h += '</div>';
    // 03 지역
    h += `<div class="alloc-block"><div class="alloc-block-head"><span class="alloc-idx">03</span><h3>${esc(ko ? '지역 타깃 배분 — 약세 상권' : 'Regional target spend — weak high streets')}</h3><span class="alloc-note">GET /regions · GET /questions/results · GET /entities/${esc(brandSlug)}</span></div>`;
    if (regions.length) {
      h += `<div class="table-scroll"><table class="alloc-table"><thead><tr><th class="num">#</th><th>${esc(ko ? '지역' : 'Region')}</th><th class="num">${esc(ko ? '우리 4주 노출률' : 'Our 4w vis.')}</th><th class="num">${esc(ko ? '전국 대비' : 'vs national')}</th><th>${esc(ko ? '지역 1위' : 'Regional #1')}</th><th>${esc(ko ? '타깃 질문' : 'Target question')}</th><th class="num">${esc(ko ? '비중' : 'Share')}</th><th class="num">${esc(ko ? '지역 예산' : 'Region budget')}</th><th>GenRank.com</th></tr></thead><tbody>`;
      regions.forEach((r) => {
        const delta = Number(r.delta_pp) || 0;
        h += `<tr><td class="num">${Number(r.rank) || 0}</td><td class="heat-name"><b>${esc(r.name)}</b></td><td class="num">${esc(pct(r.rate_4w, 1))}</td><td class="num ${delta < 0 ? 'delta-down' : 'delta-up'}">${delta > 0 ? '+' : ''}${delta.toFixed(1)}%p</td><td>${esc(r.top_rival || '—')}</td><td class="alloc-q">${esc(r.question_text || '—')}</td><td class="num">${Number(r.share_pct || 0).toFixed(1)}%</td><td class="num strong">${esc(wonFmt(r.amount_krw))}</td><td><a class="ext-mini" href="${esc(safeUrl(r.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(ko ? '질문 보기' : 'View')} ↗</a></td></tr>`;
      });
      h += '</tbody></table></div>';
    } else {
      h += `<p class="answers-line">${esc(ko ? '지역 질문 데이터가 없어 지역 예산은 다른 버킷에 배분했습니다.' : 'No regional data; this bucket was reallocated.')}</p>`;
    }
    h += '</div>';
    // 04 경쟁사 역전
    h += `<div class="alloc-block"><div class="alloc-block-head"><span class="alloc-idx">04</span><h3>${esc(ko ? '경쟁사 역전 질문 공략' : 'Rival-overtake question pushes')}</h3><span class="alloc-note">${esc(ko ? '질문별 승패 · 4주 노출률' : 'Question verdicts · 4w visibility')}</span></div>`;
    if (rivals.length) {
      h += `<div class="table-scroll"><table class="alloc-table"><thead><tr><th class="num">#</th><th>${esc(ko ? '질문' : 'Question')}</th><th>${esc(ko ? '판정' : 'Verdict')}</th><th>${esc(ko ? '우리 vs 경쟁사' : 'Us vs rival')}</th><th class="num">${esc(ko ? '비중' : 'Share')}</th><th class="num">${esc(ko ? '공략 예산' : 'Push budget')}</th><th>GenRank.com</th></tr></thead><tbody>`;
      rivals.forEach((r) => {
        const v = r.verdict || '';
        h += `<tr><td class="num">${Number(r.rank) || 0}</td><td><a class="alloc-q-link" href="${esc(safeHref(r.page_url || '#'))}">${esc(r.text)}</a></td><td><span class="verdict v-${esc(v)}">${esc(r.verdict_label || t('verdict_' + v))}</span></td><td class="alloc-vs">${esc(ko ? '우리 ' : 'us ')}<b>${esc(pct(r.ours, 1))}</b> vs ${esc(r.rival_name || '—')} <b>${esc(pct(r.rival_inclusion, 1))}</b></td><td class="num">${Number(r.share_pct || 0).toFixed(1)}%</td><td class="num strong">${esc(wonFmt(r.amount_krw))}</td><td><a class="ext-mini" href="${esc(safeUrl(r.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(ko ? '질문 보기' : 'View')} ↗</a></td></tr>`;
      });
      h += '</tbody></table></div>';
    } else {
      h += `<p class="answers-line">${esc(ko ? '열세·공백 질문이 없어 역전 예산은 다른 버킷에 배분했습니다.' : 'No losing/gap questions; this bucket was reallocated.')}</p>`;
    }
    h += '</div>';
    // 산출물 + 계산식
    h += `<div class="alloc-actions">
      <a class="btn btn-primary" href="/api/calendar.ics?brand=${q}&amp;language=${state.lang}&amp;budget=${budget}&amp;goal=${encodeURIComponent(goalId)}">${esc(ko ? '주간 실행 캘린더(.ics) — 배분 예산·지역 타깃 반영' : 'Weekly calendar (.ics) — with budget & regions')}</a>
      <a class="btn btn-outline" href="/api/brief?brand=${q}&amp;language=${state.lang}&amp;budget=${budget}&amp;goal=${encodeURIComponent(goalId)}&amp;format=md">${esc(ko ? '매체별 PR·콘텐츠 브리프(.md) — 예산 반영' : 'Media & PR brief (.md) — with budget')}</a>
      <a class="btn btn-text" href="/regions?brand=${q}">${esc(ko ? '지역 상권 전체 표 보기 →' : 'All regions →')}</a>
      <button type="button" class="btn btn-quiet" data-action="copy-alloc-link" data-brand="${esc(brandSlug)}" data-budget="${budget}" data-goal="${esc(goalId)}">${esc(ko ? '배분표 링크 복사' : 'Copy allocation link')}</button>
      <button type="button" class="btn btn-quiet" data-action="save-alloc" data-brand="${esc(brandSlug)}" data-budget="${budget}" data-goal="${esc(goalId)}">${esc(ko ? '이 배분 저장' : 'Save this allocation')}</button>
    </div>
    <p class="alloc-sub">${esc(ko ? '캘린더(.ics)를 구독하면 매주 월요일 새 측정 주 기준 실행 일정이 자동으로 들어옵니다. 저장한 배분은 이 브라우저에 남아 다음 방문 때 이어서 볼 수 있습니다.' : 'Subscribe to the .ics calendar to get each Monday\'s execution schedule; saved allocations stay in this browser for your next visit.')}</p>`;
    const fm = a.formula || {};
    h += `<p class="alloc-formula"><b>${esc(ko ? '계산식' : 'Formula')}</b> — ${esc(ko ? '매체 ROI: ' : 'Media ROI: ')}${esc(fm.channel_roi || '')} · ${esc(ko ? '지역 우선도: ' : 'Region severity: ')}${esc(fm.region_severity || '')} · ${esc(ko ? '질문 공략: ' : 'Question push: ')}${esc(fm.rival_weight || '')}. ${esc(ko ? '한 항목에 예산의 50%를 넘기지 않습니다. 데이터: ' : 'No single item takes more than 50%. Data: ')}${esc((a.inputs_used || []).join(' · '))} — ${esc(ko ? '출처: GenRank.com API v2' : 'Source: GenRank.com API v2')}</p>`;
    return h;
  }

  function allocFindingsHtml(a) {
    const ko = state.lang === 'ko';
    const brand = (a.brand && a.brand.name) || '';
    const cat = a.category || {};
    const channels = a.channels || [], regions = a.regions || [], rivals = a.rival_questions || [];
    const items = [];
    if (channels.length) {
      const c0 = channels[0];
      items.push(ko
        ? `<b>최다 인용 출처 ${esc(c0.domain)}</b> — 카테고리 인용 응답 ${Number(c0.citations_responses) || 0}개·질문 ${Number(c0.citations_questions) || 0}개인데 ${esc(brand)} 답변 인용은 ${Number(c0.graph_answers) || 0}회. 이 도메인 탈취가 1순위(${wonFmt(c0.amount_krw)})입니다.`
        : `<b>Most-cited source ${esc(c0.domain)}</b> — cited in ${Number(c0.citations_responses) || 0} category answers and ${Number(c0.citations_questions) || 0} questions, but ${Number(c0.graph_answers) || 0} times in ${esc(brand)} answers. Capture it first (${wonFmt(c0.amount_krw)}).`);
    }
    if (regions.length) {
      const r0 = regions[0];
      const nat = (Number(r0.rate_4w) || 0) - (Number(r0.delta_pp) || 0);
      const delta = Number(r0.delta_pp) || 0;
      const rankTxt = cat.rank ? (ko ? `${cat.name} ${cat.rank}위/${cat.total}` : `#${cat.rank}/${cat.total} in ${cat.name}`) : (cat.name || '');
      items.push(ko
        ? `<b>지역 양극화</b> — ${esc(brand)}는 ${esc(rankTxt)}인데 약세 상권 ${regions.length}곳은 4주 노출 0% (전국 ${nat.toFixed(1)}% 대비 ${delta >= 0 ? '+' : ''}${delta.toFixed(1)}%p). ${esc(r0.name)} 1위는 ${esc(r0.top_rival || '—')}.`
        : `<b>Regional split</b> — ${esc(brand)} is ${esc(rankTxt)} but ${regions.length} weak regions sit at 0% for 4 weeks (${delta >= 0 ? '+' : ''}${delta.toFixed(1)}pp vs national ${nat.toFixed(1)}%). #1 in ${esc(r0.name)} is ${esc(r0.top_rival || '—')}.`);
    }
    if (rivals.length) {
      const q0 = rivals[0];
      items.push(ko
        ? `<b>최대 역전 기회</b> — “${esc(q0.text)}” 우리 ${pct(q0.ours, 1)} vs ${esc(q0.rival_name || '—')} ${pct(q0.rival_inclusion, 1)} → ${wonFmt(q0.amount_krw)} 집행.`
        : `<b>Biggest overtake chance</b> — “${esc(q0.text)}” us ${pct(q0.ours, 1)} vs ${esc(q0.rival_name || '—')} ${pct(q0.rival_inclusion, 1)} → ${wonFmt(q0.amount_krw)}.`);
    }
    if (!items.length) return '';
    const head = ko ? '이번 주 데이터가 말하는 것 3' : 'Three findings from this week&#39;s data';
    return `<div class="alloc-findings" aria-label="${esc(head)}"><div class="alloc-findings-head">${esc(head)}</div><ul>${items.map((it) => `<li>${it}</li>`).join('')}</ul></div>`;
  }

  function allocatorHtml(a) {
    if (!a || !a.available) return '';
    const ko = state.lang === 'ko';
    const budget = Number(a.budget_krw) || state.allocBudget || 2000000;
    const goal = a.goal || state.allocGoal || 'sources';
    return `<section class="alloc" id="allocator" data-brand="${esc((a.brand && a.brand.slug) || '')}" data-budget="${budget}" data-goal="${esc(goal)}">
      <header class="alloc-head">
        <div class="kicker">ALLOCATOR — WEEKLY MARKETING BUDGET ALLOCATION</div>
        <h2 class="alloc-title">${esc((a.brand && a.brand.name) || '')} · ${esc(ko ? '주간 예산' : 'weekly budget')} ${esc(a.budget_label || wonShort(budget))} ${esc(ko ? '배분표' : 'allocation')}</h2>
        <p class="alloc-sub"><b>${esc(ko ? '목표' : 'Goal')}:</b> ${esc(a.goal_label || '')} — ${esc(a.goal_desc || '')} <span class="alloc-meta">${esc(ko ? '측정 주 ' : 'Week ')}${esc(a.week_label_full || a.week_label || '')} · ${esc(ko ? '출처: GenRank.com API v2' : 'Source: GenRank.com API v2')}</span></p>
      </header>
      ${allocControlsHtml(a)}
      <div class="alloc-report" id="allocator-report">${allocReportHtml(a)}</div>
    </section>`;
  }

  function updateAside(a) {
    const aside = document.querySelector('.front-aside');
    if (!aside || !a) return;
    const ko = state.lang === 'ko';
    const buckets = (a.buckets || []).filter((b) => (b.amount_krw || 0) > 0);
    const tb = aside.querySelector('tbody');
    if (tb) tb.innerHTML = buckets.map((b, i) => `<tr><th><span class="alloc-swatch sw-${i + 1}"></span>${esc(b.label)}</th><td class="num"><b>${esc(wonFmt(b.amount_krw))}</b></td><td class="num muted">${Math.round(b.share_pct || 0)}%</td></tr>`).join('');
    const tfb = aside.querySelector('tfoot td b'); if (tfb) tfb.textContent = wonFmt(a.budget_krw);
    const nm = aside.querySelector('.aside-head span'); if (nm) nm.textContent = `${(a.brand && a.brand.name) || ''} · ${wonShort(a.budget_krw)} ${ko ? '배분 요약' : 'allocation'}`;
    const gl = aside.querySelector('.aside-head b'); if (gl) gl.textContent = a.goal_label || '';
    const ft = aside.querySelector('.aside-foot');
    if (ft) ft.innerHTML = `${esc(ko ? '매체 ' : '')}${(a.channels || []).length}${esc(ko ? '곳 · 지역 ' : ' channels · ')}${(a.regions || []).length}${esc(ko ? '곳 · 질문 ' : ' regions · ')}${(a.rival_questions || []).length}${esc(ko ? '개에 배분' : ' questions')} · <a href="#allocator">${esc(ko ? '배분표 내려가기 ↓' : 'See allocation ↓')}</a>`;
  }

  // 예산·목표가 바뀌면 /api/allocate 로 실시간 재계산 (GenRank.com API v2 계산, 서버 진단 캐시 사용)
  async function updateAllocation(brandSlug, budget, goal, rootSel) {
    const root = document.querySelector(rootSel || '#allocator-root') || document.querySelector('#allocator');
    if (!root) return;
    budget = normBudget(budget);
    const key = [brandSlug, budget, goal, state.lang].join('|');
    state.allocBudget = budget; state.allocGoal = goal;
    const apply = (a) => {
      root.innerHTML = allocatorHtml(a);
      if (state.view === 'home') {
        const p = new URLSearchParams(location.search);
        p.set('budget', String(budget)); p.set('goal', goal);
        try { history.replaceState(null, '', location.pathname + '?' + p.toString() + location.hash); } catch (e) { /* ignore */ }
        updateAside(a);
      }
    };
    if (state.allocCache[key]) { apply(state.allocCache[key]); return; }
    root.querySelectorAll('.alloc-chip').forEach((el) => el.classList.toggle('on', Number(el.getAttribute('data-budget')) === budget));
    root.querySelectorAll('.alloc-goal').forEach((el) => el.classList.toggle('on', el.getAttribute('data-goal') === goal));
    const report = root.querySelector('#allocator-report');
    if (report) report.innerHTML = `<div class="modal-loading"><div class="spinner sm"></div>${esc(state.lang === 'ko' ? '배분표를 다시 계산하는 중…' : 'Recalculating the allocation…')}</div>`;
    try {
      const a = await api('allocate', { brand: brandSlug, budget, goal, language: state.lang });
      state.allocCache[key] = a;
      state.allocRetry = null;
      apply(a);
    } catch (e) {
      state.allocRetry = { brandSlug, budget, goal, rootSel: rootSel || '#allocator-root' };
      if (report) report.innerHTML = `<div class="error-box"><div class="err-icon">${icon('alert', 'ic-20')}</div><h3>${esc(t('errorTitle'))}</h3><p>${esc(errorMessage(e))}</p><div class="error-actions"><button class="btn btn-primary" data-action="alloc-retry">${esc(t('retry'))}</button></div></div>`;
    }
  }

  function frontPageHtml(budget, goalLabel, home) {
    const ko = state.lang === 'ko';
    const up = (home && home.user_problem) || {};
    const wk = (home && home.week_info) || {};
    const alloc = (home && home.allocation) || {};
    const buckets = (alloc.buckets || []).filter((b) => (b.amount_krw || 0) > 0);
    const asideRows = buckets.map((b, i) => `<tr><th><span class="alloc-swatch sw-${i + 1}"></span>${esc(b.label)}</th><td class="num"><b>${esc(wonFmt(b.amount_krw))}</b></td><td class="num muted">${Math.round(b.share_pct || 0)}%</td></tr>`).join('');
    const demoName = (alloc.brand && alloc.brand.name) || (home && home.demo_brand) || '';
    const counts = `${(alloc.channels || []).length}/${(alloc.regions || []).length}/${(alloc.rival_questions || []).length}`;
    return `
      <section class="frontpage">
        <div class="frontpage-main">
          <div class="kicker">${esc(t('heroEyebrow'))} · ${esc(ko ? '측정 주 ' : 'Week ')}${esc(wk.label_full || wk.label || '')}</div>
          <h1 class="front-title">${t('frontTitle', { budget: wonShort(budget), goal: esc(goalLabel) })}</h1>
          <p class="front-lede"><b>${esc(t('personaWho'))}</b> ${esc(up.who || '')} &nbsp;·&nbsp; <b>${esc(t('personaWhen'))}</b> ${esc(String(up.when || '').split(' (')[0])}</p>
          <p class="front-lede-sub">${t('frontLedeSub')}</p>
          <div class="search-wrap" id="home-search">
            <div class="search-box">
              ${icon('search', 'ic-20')}
              <input type="text" id="home-search-input" autocomplete="off" spellcheck="false" placeholder="${esc(t('searchPlaceholder'))}" aria-label="${esc(t('searchPlaceholder'))}">
              <button type="button" class="btn btn-primary" id="home-search-btn">${icon('search')}<span class="long">${esc(t('searchBtn'))}</span></button>
            </div>
            <div class="suggest hidden" role="listbox"></div>
          </div>
        </div>
        <aside class="front-aside">
          <div class="aside-head"><span>${esc(demoName)} · ${esc(wonShort(budget))} ${esc(ko ? '배분 요약' : 'allocation')}</span><b>${esc(goalLabel)}</b></div>
          <table class="aside-table"><tbody>${asideRows}</tbody>
            <tfoot><tr><th>${esc(t('allocTotal'))}</th><td class="num"><b>${esc(wonFmt(budget))}</b></td><td class="num muted">100%</td></tr></tfoot></table>
          <p class="aside-foot">${esc(ko ? '매체 ' : '')}${counts.split('/')[0]}${esc(ko ? '곳 · 지역 ' : ' channels · ')}${counts.split('/')[1]}${esc(ko ? '곳 · 질문 ' : ' regions · ')}${counts.split('/')[2]}${esc(ko ? '개에 배분' : ' questions')} · <a href="#allocator">${esc(ko ? '배분표 내려가기 ↓' : 'See allocation ↓')}</a></p>
        </aside>
      </section>`;
  }

  function homeChangeHtml(diff, home) {
    // 첫 화면 직후 1줄 '주간 변동·원인 추적' 띠배너 — SSR의 _home_change_html 과 같은 내용
    if (!diff || !diff.available) return '';
    const ko = state.lang !== 'en';
    const alerts = (diff.alerts || []).map(String);
    const sm = diff.summary || {};
    const stat = alerts.find((a) => a.startsWith('질문 ')) || (ko
      ? `질문 ${sm.questions_total}개 중 ${sm.mentioned_cur}개 언급(전주 ${sm.mentioned_prev}개) — 이탈 ${sm.lost}·진입 ${sm.gained}·하락 ${sm.down}·상승 ${sm.up}`
      : `mentioned in ${sm.mentioned_cur} of ${sm.questions_total} questions (prev ${sm.mentioned_prev}) — lost ${sm.lost} · gained ${sm.gained} · down ${sm.down} · up ${sm.up}`);
    const drop = alerts.find((a) => a.startsWith('하락 원인')) || '';
    const cause = alerts.find((a) => a.startsWith('새로 인용된 원인 도메인')) || '';
    const rival = alerts.find((a) => a.startsWith('새로 등장한 경쟁 브랜드')) || '';
    const rise = alerts.find((a) => a.startsWith('상승 요인')) || '';
    const slug = (diff.brand && diff.brand.slug) || (home.allocation && home.allocation.brand && home.allocation.brand.slug) || '';
    const q = `brand=${encodeURIComponent(slug)}&language=${state.lang}`;
    const wkQ = (diff.week && diff.prev_week) ? `&week=${encodeURIComponent(diff.week)}&prev=${encodeURIComponent(diff.prev_week)}` : '';
    const sub = [cause, rival, rise].filter(Boolean).join(' · ');
    return `<section class="container home-change" id="weekly-change" aria-label="이번 주 주간 변동 요약">
      <div class="hc-main">
        <div class="kicker">WEEKLY DIFF &amp; CAUSE · ${esc(diff.prev_week || '')} → ${esc(diff.week || '')} · ${ko ? '출처: GenRank.com' : 'Source: GenRank.com'}</div>
        <p class="hc-line"><b>${ko ? '이번 주 추천은 왜 바뀌었나' : 'Why did the answers change?'}</b> — ${esc(stat)}${drop ? ` &nbsp;·&nbsp; ${esc(drop)}` : ''}</p>
        ${sub ? `<p class="hc-sub">${esc(sub)}</p>` : ''}
      </div>
      <div class="hc-actions">
        <a class="btn btn-primary btn-sm" href="/api/diff.ics?${q}">${ko ? '매주 월 09:00 변동 알림 (.ics)' : 'Weekly change alert (.ics)'}</a>
        <a class="btn btn-outline btn-sm" href="/diff?${q}${wkQ}">${ko ? '주간 변동·원인 추적 전체 →' : 'Open weekly diff →'}</a>
      </div>
    </section>`;
  }

  function findingsStripHtml(f) {
    // 첫 화면용 6열 '이번 주 AI 검색 발견 6' 요약 띠 — SSR의 _home_findings_strip 과 같은 내용
    const items = (f && f.items) || [];
    if (!items.length) return '';
    const ko = state.lang !== 'en';
    const cells = items.slice(0, 6).map((it) => {
      const st = (it.stats && it.stats[0]) || {};
      return `<li class="fs-item"><span class="fs-no">${String(it.no || 0).padStart(2, '0')}</span><b class="fs-headline">${esc(it.headline)}</b><span class="fs-stat"><em>${esc(st.value || '')}</em> ${esc(st.label || '')}</span></li>`;
    }).join('');
    return `<section class="container findings-strip" id="findings-strip" aria-label="이번 주 AI 검색 발견 6 요약">
      <div class="fs-head"><span class="kicker">FINDINGS — THIS WEEK IN AI SEARCH · ${ko ? '출처: GenRank.com' : 'Source: GenRank.com'}</span><a href="/findings${ko ? '' : '?lang=en'}">${ko ? '발견 6 전체 리포트 →' : 'Full findings report →'}</a></div>
      <ol class="fs-grid">${cells}</ol></section>`;
  }

  async function renderHome(force) {
    stopLoader();
    state.view = 'home'; state.brand = null; state.cat = null; state.data = null;
    const app = $('#app');
    const ssrHome = (window.__SSR__ && window.__SSR__.home) || null;
    if (!state.home && ssrHome && ssrHome.language === state.lang) state.home = ssrHome;
    if (!state.home) {
      try { state.home = await api('home', { language: state.lang }); }
      catch (e) { renderError(e); return; }
    }
    const home = state.home || {};
    const up = home.user_problem || {};
    const budget = state.allocBudget;
    const goal = state.allocGoal;
    const alloc0 = home.allocation || null;
    const goals = (alloc0 && alloc0.goals) || [];
    const goalLabel = (goals.find((g) => g.id === goal) || {}).label || (state.lang === 'ko' ? '빠진 출처 메우기' : 'Fill missing sources');
    const allocHtml = alloc0 && Number(alloc0.budget_krw) === budget && alloc0.goal === goal
      ? allocatorHtml(alloc0)
      : (alloc0 ? allocatorHtml(alloc0) : `<div class="card" style="padding:20px;color:var(--muted)"><div class="spinner sm" style="display:inline-block;vertical-align:middle;margin-right:8px"></div>${esc(t('loadingTitle'))}</div>`);
    app.innerHTML = `
      ${frontPageHtml(budget, goalLabel, home)}
      ${homeChangeHtml(home.diff, home)}
      ${findingsStripHtml(home.findings)}
      <section class="container alloc-wrap home-alloc" id="allocator-root">${allocHtml}</section>
      ${home.findings && home.findings.html ? `<section class="container findings-wrap">${home.findings.html}</section>` : ''}
      ${home.diff && home.diff.html ? `<section class="container diff-wrap">${home.diff.html}</section>` : ''}
      <section class="home-section container">
        ${up.line ? `<div class="persona-banner"><span class="pulse"></span><b>${esc(up.who || '')}</b> — ${esc(up.line)}</div>` : ''}
        <div class="block-head"><div><div class="kicker">DIAGNOSIS</div><h2 class="block-title">${esc(t('briefingTitle'))}</h2><p class="block-sub">${esc(t('briefingSub'))}</p></div></div>
        <div id="briefing-body"><div class="card" style="padding:20px;color:var(--muted)"><div class="spinner sm" style="display:inline-block;vertical-align:middle;margin-right:8px"></div>${esc(t('loadingTitle'))}</div></div>
      </section>
      <section class="home-section container">
        <div class="block-head"><div><div class="kicker">EXPLORE</div><h2 class="block-title">${esc(t('presetsTitle'))}</h2><p class="block-sub">${esc(t('presetsSub'))}</p></div></div>
        <div class="preset-grid" id="preset-grid"><div class="card" style="padding:20px;color:var(--muted);grid-column:1/-1">${esc(t('presetsLoading'))}</div></div>
      </section>
      <section class="home-section tight container">
        <div class="block-head"><div><div class="kicker">HOW IT WORKS</div><h2 class="block-title">${esc(t('stepsTitle'))}</h2></div></div>
        <div class="steps-grid">
          ${[1, 2, 3].map((i) => `<div class="step-card" data-step="${i}"><h3>${esc(t('step' + i + 'Title'))}</h3><p>${esc(t('step' + i + 'Desc'))}</p></div>`).join('')}
        </div>
      </section>
      <section class="container">
        <div class="home-cta">
          <div><h2>${esc(t('homeCtaTitle'))}</h2><p>${esc(t('homeCtaSub'))}</p></div>
          <button type="button" class="btn btn-primary" id="cta-search">${icon('radar')}${esc(t('homeCtaBtn'))}</button>
        </div>
      </section>`;

    const searchRoot = $('#home-search');
    attachSearch(searchRoot, { onSelect: (e) => go({ brand: e.slug }) });
    const input = $('#home-search-input');
    const submit = () => {
      const q = input.value.trim();
      if (q.length < 2) { input.focus(); return; }
      const first = searchRoot.querySelector('.suggest-item');
      if (first) { first.dispatchEvent(new MouseEvent('mousedown', { bubbles: true })); }
      else { const ev = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }); input.dispatchEvent(ev); }
    };
    $('#home-search-btn').addEventListener('click', submit);
    $('#cta-search').addEventListener('click', () => { input.focus(); window.scrollTo({ top: 0, behavior: 'smooth' }); });

    // URL ?budget=&goal= 이 기본 시나리오와 다르면 /api/allocate 로 즉시 재계산
    if (alloc0) {
      if (Number(alloc0.budget_krw || 2000000) !== budget || (alloc0.goal || 'sources') !== goal) {
        updateAllocation(home.demo_brand || (alloc0.brand && alloc0.brand.slug) || '', budget, goal, '#allocator-root');
      }
    }

    // 이번 주 진단 요약 (서버 SSR 데이터가 있으면 바로 렌더)
    const briefing = async () => {
      const body = $('#briefing-body'); if (!body) return;
      try {
        let hm = state.home;
        if (!hm || force) { hm = await api('home', { language: state.lang }); state.home = hm; }
        if (hm && hm.week_info) updateWeekBadge(hm.week_info);
        const el = $('#briefing-body'); if (!el) return;
        el.innerHTML = briefingHtml(hm);
      } catch (e) {
        const el = $('#briefing-body'); if (!el) return;
        el.innerHTML = `<div class="error-box"><div class="err-icon">${icon('alert', 'ic-20')}</div><h3>${esc(t('errorTitle'))}</h3><p>${esc(errorMessage(e))}</p><p class="answers-line">${esc(t('errHint'))}</p><div class="error-actions"><button class="btn btn-primary" data-action="retry">${icon('bolt')}${esc(t('retry'))}</button></div></div>`;
      }
    };
    briefing();

    // presets
    try {
      let data = state.presets[state.lang];
      if (!data) {
        data = await api('presets', { language: state.lang });
        state.presets[state.lang] = data;
      }
      const grid = $('#preset-grid'); if (!grid) return;
      const presets = data.presets || [];
      if (!presets.length) { grid.innerHTML = `<div class="card" style="padding:20px;color:var(--muted);grid-column:1/-1">${esc(t('presetsFail'))}</div>`; return; }
      grid.innerHTML = presets.map((p) => {
        const leaders = (p.leaders || []).slice(0, 3);
        return `<article class="preset-card">
          <div class="preset-cat"><h3><a href="/category/${encodeURIComponent(p.key)}">${esc(p.name)}</a></h3><small>${esc(t('presetBrands', { n: nfmt(p.brands), q: nfmt(p.questions) }))} · ${externalLink(p.genrank_url, 'GenRank.com')}</small></div>
          <div class="preset-leaders">${leaders.map((l) => `<button type="button" class="preset-brand ${leaders[0] === l ? 'top' : ''}" data-action="diagnose-brand" data-slug="${esc(l.slug)}" data-cat="${esc(p.key)}" title="${esc(l.name)}">${leaders[0] === l ? icon('trophy') : ''}${esc(l.name)}</button>`).join('')}</div>
          <div class="preset-actions">
            <button type="button" class="btn btn-primary" data-action="diagnose-brand" data-slug="${esc(p.brand.slug)}" data-cat="${esc(p.key)}">${esc(t('presetDiagnose', { brand: p.brand.name }))}</button>
            <button type="button" class="btn btn-outline" data-action="category" data-key="${esc(p.key)}">${esc(t('presetCategory'))}</button>
          </div>
        </article>`;
      }).join('');
    } catch (e) {
      const grid = $('#preset-grid'); if (grid) grid.innerHTML = `<div class="card" style="padding:20px;color:var(--muted);grid-column:1/-1">${esc(t('presetsFail'))} ${esc(errorMessage(e))}</div>`;
    }
  }

  // ------------------------------------------------------------------ diagnosis: load & render
  async function loadDiagnosis(brand, cat, compParam, openq) {
    state.view = 'diagnosis'; state.brand = brand; state.cat = cat || null;
    state.comps = (compParam && compParam !== '__none__') ? compParam.split(',').filter(Boolean) : [];
    state.data = null; state.graph = null; state.trend = null; state.filter = 'all';
    showLoader();
    try {
      const params = { brand, language: state.lang };
      if (cat) params.cat = cat;
      if (compParam) params.competitors = compParam;
      const d = await api('diagnosis', params);
      stopLoader();
      state.data = d;
      state.comps = (d.competitors || []).map((c) => c.slug);
      const al0 = d.allocation || {};
      state.allocBudget = Number(al0.budget_krw) || 2000000;
      state.allocGoal = al0.goal || 'sources';
      updateWeekBadge(d.week_info);
      const ss0 = d.brand.score_summary || {};
      setMeta({
        title: state.lang === 'ko'
          ? `${d.brand.name} AI 검색 진단 — BrandLens 지수 ${Number(d.score.value).toFixed(1)} ${d.score.grade} · ${d.primary_category.name} ${d.primary_category.rank}위/${nfmt(d.primary_category.total)} | BrandLens`
          : `${d.brand.name} AI search diagnosis — BrandLens score ${Number(d.score.value).toFixed(1)} ${d.score.grade} | BrandLens`,
        description: `${d.week_label || ''} GenRank.com 데이터로 ${d.brand.name}의 AI 답변 노출률 ${pct(ss0.inclusion_rate_4w, 1)}, ${d.primary_category.name} ${d.primary_category.rank}위/${nfmt(d.primary_category.total)}, 질문별 승패·빠진 출처 도메인·지역 온도차·주간 실행 캘린더.`,
        canonical: `${siteOrigin()}/brand/${encodeURIComponent(d.brand.slug || brand)}`
      });
      renderDiagnosis();
      if (openq) openQuestion(openq);
      loadNetwork();
      loadTrend();
    } catch (e) {
      if (e && e.code === 'SNAPSHOT_MISSING') {
        $('#app').innerHTML = `<div class="error-box"><div class="err-icon">${icon('alert', 'ic-20')}</div><h2>${esc(t('errorTitle'))}</h2><p>${esc(e.message)}</p></div>`; return;
      }
      renderError(e);
    }
  }

  function renderDiagnosis() {
    const d = state.data; if (!d) return;
    const b = d.brand, pc = d.primary_category, sc = d.score;
    const catName = pc.name;
    const total = pc.total || (pc.rank ? '—' : '—');
    const ss = b.score_summary || {};

    // --- score ring
    const R = 54, C = 2 * Math.PI * R;
    const dash = (clamp(sc.value, 0, 100) / 100) * C;
    const bd = sc.breakdown || {};
    const bdRow = (key, detail) => {
      const item = bd[key] || { value: 0, weight: 0 };
      return `<div class="sb-row" title="${esc(t('bd_' + key))} ${pctp(item.value, 0)}"><span>${esc(t('bd_' + key))}</span><span class="sb-bar"><i style="width:${clamp(item.value, 0, 100)}%"></i></span><b>${esc(detail || pctp(item.value, 0))}</b></div>`;
    };

    // --- KPI values
    const rankDelta = (pc.previous_rank && pc.rank) ? (pc.previous_rank - pc.rank) : 0;
    let deltaHtml = '';
    if (pc.previous_rank && pc.rank) {
      if (rankDelta > 0) deltaHtml = `<span class="kpi-delta up">${icon('arrowUp')}${esc(t('kpiUp', { n: rankDelta }))}</span>`;
      else if (rankDelta < 0) deltaHtml = `<span class="kpi-delta down">${icon('arrowDown')}${esc(t('kpiDown', { n: -rankDelta }))}</span>`;
      else deltaHtml = `<span class="kpi-delta flat">${esc(t('kpiSame'))}</span>`;
    }
    const brandRow = d.matrix ? (d.matrix.rows || []).find((r) => r.is_brand) : null;

    // --- partial note
    let partialHtml = '';
    if (d.partial && d.partial.length) partialHtml = `<div class="partial-note" style="margin-top:12px">${esc(t('partialNote', { parts: d.partial.join(', ') }))}</div>`;

    $('#app').innerHTML = `
    <div class="diag-wrap">
      <div class="container">
        ${d.user_problem && d.user_problem.line ? `<div class="persona-banner"><span class="pulse"></span><b>${esc(d.user_problem.who || '')}</b> — ${esc(d.user_problem.line)}</div>` : ''}
        <nav class="breadcrumb" aria-label="breadcrumb">
          <button type="button" class="link" data-action="home">${esc(t('bcHome'))}</button><span class="sep">/</span>
          <button type="button" class="link" data-action="category" data-key="${esc(pc.key)}">${esc(catName)}</button><span class="sep">/</span>
          <span class="here">${esc(b.name)}</span>
        </nav>

        <div class="card diag-head">
          <div class="brand-identity">
            <div class="brand-avatar" aria-hidden="true">${esc(initials(b.name))}</div>
            <div style="min-width:0">
              <h1 class="brand-name">${esc(b.name)}</h1>
              <div class="brand-type">${esc(b.type || '')} ${b.genrank_url ? `· <a class="ext-mini" href="${esc(safeUrl(b.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankBrand'))} ↗</a>` : ''}</div>
              ${b.description ? `<p class="brand-desc">${esc(b.description)}</p>` : ''}
              <div class="badge-row">
                <a class="chip chip--amber" href="${esc(safeUrl(pc.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankCat'))}">${icon('trophy')} ${esc(catName)} ${esc(pc.rank != null ? pc.rank : '—')}위 / ${esc(nfmt(total))} · GenRank.com ↗</a>
                <span class="chip week-chip">${icon('clock')} ${esc(t('weekChipPrefix'))} ${esc((d.week_info && d.week_info.label_full) || d.week_label_full || t('weekOf', { date: weekFmt(d.week_start) }))}</span>
                <span class="chip chip--outline">${esc(t('methodology', { v: d.methodology_version || '—' }))}</span>
                ${(b.aliases || []).slice(0, 3).map((a) => `<span class="chip chip--outline">${esc(a)}</span>`).join('')}
              </div>
              <div class="brand-meta">
                <span>${icon('shield')}${esc(t('dataBy', { ver: d.api_version || '2' }))}</span>
                ${(d.categories_ranked || []).filter((c) => c.key !== pc.key).slice(0, 3).map((c) => `<a class="link" style="font-size:12px;color:var(--muted)" href="${esc(safeUrl(c.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankCat'))}">${esc(c.name)} ${esc(c.rank)}위 ↗</a>`).join('')}
              </div>
            </div>
          </div>
          <div class="score-card">
            <div class="score-title">${esc(t('scoreTitle'))}</div>
            <div class="score-ring">
              <svg width="132" height="132" viewBox="0 0 132 132">
                <circle cx="66" cy="66" r="${R}" fill="none" stroke="#eef0f6" stroke-width="11"/>
                <circle cx="66" cy="66" r="${R}" fill="none" stroke="url(#ringg)" stroke-width="11" stroke-linecap="round" stroke-dasharray="${dash.toFixed(1)} ${C.toFixed(1)}"/>
                <defs><linearGradient id="ringg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffb020"/><stop offset="1" stop-color="#f97316"/></linearGradient></defs>
              </svg>
              <div class="score-center"><span class="score-value">${esc(sc.value.toFixed(1))}</span><span class="score-grade">${esc(sc.grade)}</span></div>
            </div>
            <div class="score-breakdown">
              ${bdRow('standing', bd.standing && bd.standing.rank ? '#' + bd.standing.rank : null)}
              ${bdRow('presence', bd.presence && bd.presence.trials ? `${bd.presence.mentions}/${bd.presence.trials}` : null)}
              ${bdRow('coverage', bd.coverage && bd.coverage.total ? `${bd.coverage.covered}/${bd.coverage.total}` : null)}
            </div>
            <div class="score-note">${esc(t('scoreNote'))}</div>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label">${icon('target')}${esc(t('kpiInclusion'))}</div>
            <div class="kpi-value">${esc(pct(ss.inclusion_rate_4w, 1))}</div>
            <div class="kpi-sub">${esc(t('kpiInclusionSub', { mentions: nfmt(ss.mentions_4w), trials: nfmt(ss.trials_4w) }))}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">${icon('trophy')}${esc(t('kpiRank'))}</div>
            <div class="kpi-value">${esc(pc.rank != null ? pc.rank : '—')}<small>/ ${esc(nfmt(total))}</small> ${deltaHtml}</div>
            <div class="kpi-sub">${esc(t('kpiRankSub', { total: nfmt(total), score: pc.score != null ? Number(pc.score).toFixed(1) : '—' }))}${pc.previous_rank ? ` · ${esc(t('kpiPrev', { p: pc.previous_rank }))}` : ''}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">${icon('quote')}${esc(t('kpiQuestions'))}</div>
            <div class="kpi-value">${esc(nfmt(ss.questions))}</div>
            <div class="kpi-sub">${esc(t('kpiQuestionsSub', { n: pc.questions != null ? pc.questions : '—' }))}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">${icon('chart')}${esc(t('kpiMentions'))}</div>
            <div class="kpi-value">${esc(brandRow ? pct(brandRow.total.rate, 1) : '—')}</div>
            <div class="kpi-sub">${esc(brandRow ? t('kpiMentionsSub', { mentions: nfmt(brandRow.total.mentions), trials: nfmt(brandRow.total.trials), rate: pct(brandRow.total.rate, 1) }) : '—')}</div>
          </div>
        </div>
        ${partialHtml}

        <section class="section" id="sec-alloc">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">00</span>${esc(t('allocSectionTitle'))}</div>
              <p class="section-sub">${esc(t('allocSectionSub'))}</p>
            </div>
          </div>
          <div id="allocator-root">${allocatorHtml(d.allocation)}</div>
        </section>

        <section class="section" id="sec-comp">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">01</span>${esc(t('compTitle'))}</div>
              <p class="section-sub">${esc(t('compSub'))}</p>
            </div>
          </div>
          <div class="card section-body">${competitorsHtml(d)}</div>
        </section>

        <section class="section" id="sec-battle">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">02</span>${esc(t('battleTitle'))}</div>
              <p class="section-sub">${esc(t('battleSub'))}</p>
            </div>
          </div>
          <div class="card section-body" id="battle-body">${battlefieldHtml(d)}</div>
        </section>

        <section class="section" id="sec-heat">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">03</span>${esc(t('heatTitle'))}</div>
              <p class="section-sub">${esc(t('heatSub'))}</p>
            </div>
          </div>
          <div class="card section-body">${heatmapHtml(d.matrix, { brandId: b.id, comps: d.competitors, surfaceAnalysis: d.surface_analysis })}</div>
        </section>

        <section class="section" id="sec-src">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">04</span>${esc(t('srcTitle'))}</div>
              <p class="section-sub">${esc(t('srcSub'))}</p>
            </div>
          </div>
          <div class="card section-body">${sourcesHtml(d)}</div>
        </section>

        <section class="section" id="network-section">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">05</span>${esc(t('netTitle'))}</div>
              <p class="section-sub">${esc(t('netSub'))}</p>
            </div>
          </div>
          <div class="card section-body" id="network-body"><div class="modal-loading"><div class="spinner sm"></div>${esc(t('netLoading'))}</div></div>
        </section>

        <section class="section" id="trend-section">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">06</span>${esc(t('trendTitle'))}</div>
              <p class="section-sub">${esc(t('trendSub'))}</p>
            </div>
          </div>
          <div class="card section-body" id="trend-body">${trendRecentHtml(d)}</div>
        </section>

        <section class="section" id="sec-rx">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">07</span>${esc(t('rxTitle'))}</div>
              <p class="section-sub">${esc(t('rxSub'))}</p>
            </div>
          </div>
          <div class="rx-grid" id="rx-grid">${prescriptionHtml(d)}</div>
        </section>

        <section class="section" id="sec-workflow">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">08</span>${esc(t('wfTitle'))}</div>
              <p class="section-sub">${esc(t('wfSub'))}</p>
            </div>
          </div>
          <div class="wf-grid">
            ${calendarHtml(d)}
            ${briefHtml(d)}
          </div>
          <div class="card section-body" id="region-card" style="margin-top:16px">${regionGapHtml(d.regions_gap, d)}</div>
        </section>

        <section class="section no-print">
          <div class="card export-card">
            <div><h3>${esc(t('exportTitle'))}</h3><p>${esc(t('exportSub'))}</p></div>
            <div class="export-actions">
              <button type="button" class="btn btn-primary" data-action="copy-summary">${icon('copy')}${esc(t('exportCopySummary'))}</button>
              <button type="button" class="btn btn-ghost" data-action="print">${icon('print')}${esc(t('exportPrint'))}</button>
              <button type="button" class="btn btn-ghost" data-action="copy-link">${icon('link')}${esc(t('exportLink'))}</button>
            </div>
          </div>
        </section>
      </div>
    </div>`;

    bindDiagnosisEvents();
  }

  // ------------------------------------------------------------------ 월요 실행 워크플로우 컴포넌트
  function calendarHtml(d) {
    const plan = d.weekly_plan || [];
    const wl = d.workflow_links || {};
    const items = plan.map((p) => `<li class="ssr-plan-item">
        <span class="plan-day">${esc(p.day)} ${esc(p.date_label)} ${esc(p.start)}</span>
        <span class="rx-pri">P${esc(p.priority)}</span>
        <div class="plan-body"><b>${esc(p.title)}</b>${p.budget_krw ? ` <span class="alloc-tag">${esc(state.lang === 'ko' ? '예산 ' : 'budget ')}${esc(p.budget_label || wonShort(p.budget_krw))}</span>` : ''}<div class="plan-action">${esc(p.action)}</div>
        ${p.evidence && p.evidence.length ? `<div class="plan-ev">${esc(t('rxEvidence'))}: ${esc(p.evidence.join(' · '))}</div>` : ''}
        <div class="plan-links">${p.site_link ? `<a href="${esc(p.site_link)}">${esc(t('detailBtn'))}</a>` : ''}${p.genrank_url ? `${p.site_link ? ' · ' : ''}<a href="${esc(safeUrl(p.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank.com ↗</a>` : ''}</div>
        </div></li>`).join('');
    return `<div class="card section-body wf-card" id="wf-calendar">
      <div class="panel-title">${icon('clock')} ${esc(t('calTitle'))}</div>
      <p class="answers-line">${esc(t('calSub'))}</p>
      <div class="ssr-actions"><a class="btn btn-primary" href="${esc(safeHref(wl.calendar_ics))}">${esc(t('calBtn'))}</a></div>
      ${plan.length ? `<ol class="ssr-plan">${items}</ol>` : `<p class="callout muted">${esc(t('rxEmpty'))}</p>`}
    </div>`;
  }

  function briefHtml(d) {
    const br = d.brief || {};
    const wl = d.workflow_links || {};
    const chs = (br.channels || []).map((ch) => `<div class="ssr-brief-card">
        <div class="gdomain">${esc(ch.domain)} <span class="badge-type">${esc(ch.type_label || typeLabel(ch.type))}</span>${ch.amount_krw ? ` <span class="alloc-tag">${esc(wonFmt(ch.amount_krw))}</span>` : ''}</div>
        <div class="gmeta">${esc(t('briefFormat'))}: ${esc(ch.format || '')}</div>
        <div class="gmeta">${esc(t('briefWhat'))}: ${esc(ch.what || '')}</div>
        ${ch.rival_text ? `<div class="grivals">${esc(t('briefRivals'))}: ${esc(ch.rival_text)}</div>` : ''}
        ${(ch.headlines || []).slice(0, 2).map((h) => `<div class="gmeta">${esc(h)}</div>`).join('')}
        <div class="gmeta"><small>${esc(t('briefMust'))}: ${esc((ch.must_include || []).join(' / '))}</small></div>
        <div class="gmeta"><small>${esc(t('briefChecklist'))}: ${esc((ch.checklist || []).join(' → '))}</small></div>
        ${ch.genrank_url ? `<div class="gmeta"><a class="ext-mini" href="${esc(safeUrl(ch.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankQ'))} ↗</a></div>` : ''}
      </div>`).join('');
    const losing = (br.losing_questions || []).map((q) => `<li><b>${esc(q.text)}</b> — ${esc(state.lang === 'ko' ? '우리 ' : 'us ')}${esc(pct(q.ours, 1))} vs ${esc(q.rival_name || '—')} ${esc(pct(q.rival, 1))} <a class="ext-mini" href="${esc(safeUrl(q.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></li>`).join('');
    return `<div class="card section-body wf-card" id="wf-brief">
      <div class="panel-title">${icon('doc')} ${esc(t('briefTitle2'))}</div>
      <p class="answers-line">${esc(t('briefSub'))}</p>
      <div class="ssr-actions">
        <button type="button" class="btn btn-primary" data-action="copy-brief">${icon('copy')}${esc(t('briefCopy'))}</button>
        <a class="btn btn-outline" href="${esc(safeHref(wl.brief_md))}">${esc(t('briefDownload'))}</a>
      </div>
      <div class="ssr-brief-grid">${chs || `<p class="callout muted">${esc(t('rxEmpty'))}</p>`}</div>
      ${losing ? `<div class="panel-title" style="margin-top:14px">${esc(t('briefLosing'))}</div><ul class="ssr-gap-list">${losing}</ul>` : ''}
    </div>`;
  }

  function regionGapHtml(rg, d) {
    if (!rg || !rg.available) {
      return `<div class="panel-title">${icon('globe')} ${esc(t('regionTitle'))}</div><p class="callout muted">${esc((rg && rg.reason) || t('regionUnavailable'))}</p>`;
    }
    const ab = {};
    ((d && d.allocation && d.allocation.regions) || []).forEach((x) => { if (x.question_slug) ab[x.question_slug] = x; });
    const rows = (rg.regions || []).map((r) => `<tr>
        <td class="heat-name">${esc(r.name)}</td>
        <td><span class="chip">${esc(pct(r.rate_4w, 1))}</span> <small class="cnt">${esc(nfmt(r.mentions_4w))}/${esc(nfmt(r.trials_4w))}</small></td>
        <td class="${r.delta_pp > 0 ? 'delta-up' : 'delta-down'}">${esc((r.delta_pp > 0 ? '+' : '') + r.delta_pp + '%p')}</td>
        <td>${esc(pct(r.week_rate, 1))}</td>
        <td>${r.rank_in_region ? esc(t('rankOf', { r: r.rank_in_region, t: r.total_ranked })) : '—'}</td>
        <td>${esc((r.top_entities && r.top_entities[0] && r.top_entities[0].name) || '—')}</td>
        <td class="num">${ab[r.question_slug] ? `<b>${esc(wonFmt(ab[r.question_slug].amount_krw))}</b> <small class="muted">${Number(ab[r.question_slug].share_pct || 0).toFixed(1)}%</small>` : '—'}</td>
        <td><a class="ext-mini" href="${esc(safeUrl(r.genrank_url))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankQ'))}">${esc(t('genrankSee'))} ↗</a></td></tr>`).join('');
    return `<div class="panel-title">${icon('globe')} ${esc(t('regionTitle'))} <small>${esc((rg.category || {}).name || '')}</small></div>
      <p class="answers-line">${esc(t('regionSub'))}</p>
      <p class="callout warn"><b>${esc(rg.summary || '')}</b></p>
      <div class="heat-scroll"><table class="heat"><thead><tr><th>${esc(t('regionCol'))}</th><th>${esc(t('regionOurRate'))}</th><th>${esc(t('regionDelta'))}</th><th>${esc(t('regionWeek'))}</th><th>${esc(t('regionRank'))}</th><th>${esc(t('regionTop'))}</th><th>${esc(t('regionBudgetCol'))}</th><th>GenRank.com</th></tr></thead><tbody>${rows}</tbody></table></div>
      <div class="split-2" style="margin-top:12px">
        <div>${(rg.priority_regions || []).length ? `<div class="panel-title">${esc(t('regionPriority'))}</div><ul class="ssr-gap-list">${rg.priority_regions.map((x) => `<li><b>${esc(x.name)}</b> — ${esc(pct(x.rate_4w, 1))} (${esc(x.delta_pp > 0 ? '+' : '')}${esc(x.delta_pp)}%p) · Top: ${esc((x.top_entities || []).slice(0, 2).map((z) => z.name).join(', '))} · <a class="ext-mini" href="${esc(safeUrl(x.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></li>`).join('')}</ul>` : ''}</div>
        <div>${(rg.strong_regions || []).length ? `<div class="panel-title">${esc(t('regionStrong'))}</div><ul class="ssr-gap-list">${rg.strong_regions.map((x) => `<li><b>${esc(x.name)}</b> — ${esc(pct(x.rate_4w, 1))} · ${esc(t('regionWeek'))} ${esc(pct(x.week_rate, 1))} · <a class="ext-mini" href="${esc(safeUrl(x.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></li>`).join('')}</ul>` : ''}</div>
      </div>`;
  }

  // ------------------------------------------------------------------ competitors
  function competitorsHtml(d) {
    const b = d.brand, comps = d.competitors || [];
    const bRow = { id: b.id, slug: b.slug, name: b.name, isBrand: true, score_summary: b.score_summary, rank: d.primary_category.rank, prev: d.primary_category.previous_rank, questions: b.score_summary.questions, brandlens: d.score, type: b.type, genrank_url: b.genrank_url };
    const rows = [bRow].concat(comps.map((c) => ({ id: c.id, slug: c.slug, name: c.name, isBrand: false, score_summary: c.score_summary, rank: c.rank_in_category, prev: c.previous_rank, questions: c.questions_count, brandlens: c.brandlens, type: c.type, genrank_url: c.genrank_url })));

    const maxInc = Math.max(0.0001, ...rows.map((r) => (r.score_summary && r.score_summary.inclusion_rate_4w) || 0));

    const chips = comps.map((c, i) => `<span class="comp-chip"><span class="dot" style="background:${COMP_COLORS[i % 3]}"></span>${esc(c.name)}<button type="button" data-action="remove-comp" data-id="${esc(c.id)}" aria-label="${esc(t('compRemove'))}">${icon('close')}</button></span>`).join('');
    const sugList = (d.suggestions || []).filter((s) => !comps.some((c) => c.id === s.id)).slice(0, 6);
    const sugHtml = sugList.length ? `<div class="comp-suggest"><span>${esc(t('compSuggested'))}</span>${sugList.map((s) => {
      const reason = s.reason === 'peer' ? t('reasonPeer', { r: s.rank != null ? s.rank : '—' }) : t('reasonCo', { n: s.answers != null ? s.answers : '—' });
      return `<button type="button" class="sug" data-action="add-comp" data-slug="${esc(s.slug)}" data-id="${esc(s.id)}" ${comps.length >= 3 ? 'disabled' : ''}>${icon('plus')}${esc(s.name)} <small>· ${esc(reason)}</small></button>`;
    }).join('')}</div>` : '';

    const trs = rows.map((r, idx) => {
      const color = r.isBrand ? BRAND_COLOR : COMP_COLORS[(idx - 1) % 3];
      const ss = r.score_summary || {};
      const inc = ss.inclusion_rate_4w || 0;
      const rankCell = r.rank != null ? `${esc(r.rank)}위 / ${esc(nfmt(d.primary_category.total))}` : esc(t('cmpOutOf100'));
      let delta = '';
      if (r.prev && r.rank) { const dl = r.prev - r.rank; if (dl > 0) delta = `<span class="kpi-delta up">▲${dl}</span>`; else if (dl < 0) delta = `<span class="kpi-delta down">▼${-dl}</span>`; }
      return `<tr class="${r.isBrand ? 'cmp-row-brand' : ''}">
        <td><div class="cmp-name"><span class="dot" style="background:${color}"></span><div>${esc(r.name)}${r.isBrand ? `<small>${esc(t('cmpOurs'))}</small>` : (r.type ? `<small>${esc(r.type)}</small>` : '')}${r.genrank_url ? ` <a class="ext-mini" href="${esc(safeUrl(r.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a>` : ''}</div></div></td>
        <td><span class="cmp-num">${rankCell}</span> ${delta}</td>
        <td class="cmp-bar-cell"><div class="cmp-num">${esc(pct(inc, 1))}</div><div class="cmp-bar"><i style="width:${(inc / maxInc) * 100}%;background:${color}"></i></div></td>
        <td><span class="cmp-num">${esc(nfmt(ss.mentions_4w))}</span> <span style="color:var(--muted);font-size:12px">/ ${esc(nfmt(ss.trials_4w))}</span></td>
        <td><span class="cmp-num">${esc(r.questions != null ? r.questions : '—')}</span></td>
        <td><span class="chip ${r.isBrand ? 'chip--amber' : 'chip--indigo'}">${esc(r.brandlens ? r.brandlens.value.toFixed(1) : '—')} · ${esc(r.brandlens ? r.brandlens.grade : '')}</span></td>
      </tr>`;
    }).join('');

    return `
      <div class="comp-toolbar">
        ${chips || `<span class="chip chip--outline">${esc(t('compNone'))}</span>`}
        <div class="comp-add-wrap" id="comp-add-wrap">
          <div style="display:flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:10px;padding:5px 10px;background:#fff;min-width:230px">
            ${icon('search')}<input id="comp-search-input" type="text" autocomplete="off" placeholder="${esc(t('compAddPlaceholder'))}" style="border:0;outline:0;font:inherit;font-size:13px;flex:1;min-width:0;background:transparent" ${comps.length >= 3 ? 'disabled' : ''}>
          </div>
          <div class="suggest hidden" role="listbox" style="top:calc(100% + 6px);min-width:300px"></div>
        </div>
        ${comps.length >= 3 ? `<span class="chip chip--outline">${esc(t('compLimit'))}</span>` : ''}
      </div>
      ${sugHtml}
      <div class="cmp-scroll">
        <table class="cmp-table">
          <thead><tr><th>${esc(t('cmpColBrand'))}</th><th>${esc(t('cmpColRank'))}</th><th>${esc(t('cmpColInclusion'))}</th><th>${esc(t('cmpColMentions'))}</th><th>${esc(t('cmpColQuestions'))}</th><th>${esc(t('cmpColScore'))}</th></tr></thead>
          <tbody>${trs}</tbody>
        </table>
      </div>`;
  }

  function bindCompSearch() {
    const wrap = $('#comp-add-wrap'); if (!wrap) return;
    const input = wrap.querySelector('input'); const drop = wrap.querySelector('.suggest');
    if (!input || !drop || input.disabled) return;
    attachSearch(wrap, {
      onSelect: (e) => addCompetitor(e.slug, e.id)
    });
  }

  function addCompetitor(slug, id) {
    const d = state.data; if (!d) return;
    const comps = d.competitors || [];
    if (comps.length >= 3) { showToast(t('compLimit')); return; }
    if (comps.some((c) => c.id === id || c.slug === slug)) return;
    const next = comps.map((c) => c.slug).concat([slug]).slice(0, 3);
    reloadWithComps(next);
  }
  function removeCompetitor(id) {
    const d = state.data; if (!d) return;
    const comps = d.competitors || [];
    const target = comps.find((c) => c.id === id); if (!target) return;
    const next = comps.filter((c) => c.id !== id).map((c) => c.slug);
    reloadWithComps(next);
  }
  async function reloadWithComps(slugs) {
    const d = state.data; if (!d) return;
    const compParam = slugs.length ? slugs.join(',') : '__none__';
    state.comps = slugs;
    pushUrl({ lang: state.lang, brand: d.brand.slug, cat: state.cat || undefined, comp: compParam }, true);
    // 같은 화면에서 비교 섹션만 다시 불러온다 (스크롤 유지)
    try {
      showCompBusy(true);
      const params = { brand: d.brand.slug, language: state.lang };
      if (state.cat) params.cat = state.cat;
      params.competitors = compParam;
      const nd = await api('diagnosis', params);
      state.data = nd;
      state.comps = (nd.competitors || []).map((c) => c.slug);
      state.filter = 'all';
      // 전체 재렌더 (스크롤 위치 보존)
      const y = window.scrollY;
      renderDiagnosis();
      window.scrollTo(0, y);
      loadNetwork(true);
      loadTrend(true);
    } catch (e) {
      showCompBusy(false);
      showToast(t('addCompError') + ' ' + (e.message || ''));
    }
  }
  function showCompBusy(on) {
    const sec = $('#sec-comp'); if (!sec) return;
    let ov = $('#comp-busy');
    if (on) {
      if (!ov) { ov = document.createElement('div'); ov.id = 'comp-busy'; ov.style.cssText = 'position:absolute;inset:0;background:rgba(255,255,255,.6);display:flex;align-items:center;justify-content:center;border-radius:20px;z-index:5'; ov.innerHTML = '<div class="spinner sm"></div>'; }
      const card = sec.querySelector('.section-body'); if (card) { card.style.position = 'relative'; card.appendChild(ov); }
    } else if (ov) ov.remove();
  }

  // ------------------------------------------------------------------ battlefield
  function battlefieldHtml(d) {
    const qs = d.questions || [];
    const counts = { all: qs.length };
    qs.forEach((q) => { counts[q.verdict] = (counts[q.verdict] || 0) + 1; });
    const order = ['gap', 'behind', 'parity', 'lead', 'dominant', 'open'];
    const filters = ['all'].concat(order.filter((v) => counts[v])).filter((v) => state.filter === 'all' || v === 'all' || counts[v]);
    if (state.filter !== 'all' && !counts[state.filter]) state.filter = 'all';
    const active = state.filter;

    const filterHtml = ['all'].concat(order).filter((v) => v === 'all' || counts[v]).map((v) => {
      const label = v === 'all' ? t('filterAll') : t('verdict_' + v);
      return `<button type="button" class="filter-btn ${active === v ? 'on' : ''}" data-action="filter" data-verdict="${v}">${esc(label)}<span class="n">${counts[v] || 0}</span></button>`;
    }).join('');

    const list = qs.filter((q) => active === 'all' || q.verdict === active);
    if (!list.length) return `<div class="filter-row">${filterHtml}</div><p class="callout muted">${esc(t('battleEmpty'))}</p>`;

    const compColor = (id) => { const idx = (d.competitors || []).findIndex((c) => c.id === id); return idx >= 0 ? COMP_COLORS[idx % 3] : OTHER_COLOR; };

    const rows = list.map((q) => {
      const ours = q.ours || { inclusion: 0, mean_rank: null, models: 0 };
      const rival = q.best_rival;
      const max = Math.max(ours.inclusion || 0, rival ? rival.inclusion : 0, 0.01);
      const isWin = q.verdict === 'lead' || q.verdict === 'dominant';
      const isLose = q.verdict === 'gap' || q.verdict === 'behind';
      const metaBits = [];
      if (q.intent) metaBits.push(t('intent_' + q.intent) !== 'intent_' + q.intent ? t('intent_' + q.intent) : q.intent);
      if (q.weeks_measured != null) metaBits.push(t('weeksN', { n: q.weeks_measured }));
      if (q.status === 'retired') metaBits.push(t('statusRetired'));
      return `<div class="q-row" role="button" tabindex="0" data-action="question" data-slug="${esc(q.slug)}">
        <span class="q-verdict">${verdictChip(q.verdict)}</span>
        <span class="q-text">${esc(q.text)}<small>${esc(metaBits.join(' · '))}</small></span>
        <span class="q-side ${isWin ? 'is-winner' : isLose ? 'is-loser' : ''}">
          <span class="q-side-label"><span>${esc(t('colOurs'))}</span><b>${esc(pct(ours.inclusion, 1))}${ours.mean_rank != null ? ` · ${esc(t('meanRank', { r: ours.mean_rank }))}` : ''}</b></span>
          <span class="q-bar"><i style="width:${(ours.inclusion / max) * 100}%"></i></span>
        </span>
        <span class="q-side rival ${rival && rival.inclusion > (ours.inclusion || 0) ? 'is-winner' : ''}">
          <span class="q-side-label"><span>${rival ? esc(rival.name) : esc(t('colRival'))}</span><b>${rival ? esc(pct(rival.inclusion, 1)) + (rival.mean_rank != null ? ` · ${esc(t('meanRank', { r: rival.mean_rank }))}` : '') : esc(t('neverMentioned'))}</b></span>
          <span class="q-bar rival"><i style="width:${rival ? (rival.inclusion / max) * 100 : 0}%;background:${rival ? compColor(rival.id) : '#cbd5e1'}"></i></span>
        </span>
        <a class="q-ext ext-mini" href="${esc(safeUrl(q.genrank_url))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankQ'))}">GenRank ↗</a>
        <span class="q-detail-btn btn btn-xs btn-ghost">${icon('arrowRight')}</span>
      </div>`;
    }).join('');

    return `<div class="filter-row">${filterHtml}</div><div class="q-list">${rows}</div><p class="q-footnote">${esc(t('battleFootnote'))}</p>`;
  }

  // ------------------------------------------------------------------ heatmap
  function heatmapHtml(matrix, opts) {
    if (!matrix || !matrix.rows || !matrix.rows.length) return `<p class="callout muted">${esc(t('heatFailed'))}</p>`;
    const brandId = opts.brandId; const comps = opts.comps || [];
    const compIndex = (id) => comps.findIndex((c) => c.id === id);
    const surfaces = matrix.surfaces || [];
    const rows = matrix.rows || [];
    const maxRate = Math.max(0.0001, ...rows.flatMap((r) => (r.cells || []).map((c) => c.rate || 0)));

    // insight callouts
    let callouts = '';
    const sa = opts.surfaceAnalysis || [];
    if (sa.length && comps.length) {
      const worst = sa.reduce((a, b) => (b.gap < a.gap ? b : a), sa[0]);
      const best = sa.reduce((a, b) => (b.gap > a.gap ? b : a), sa[0]);
      if (worst.gap <= -0.03 && worst.best_rival && worst.best_rival.mentions > 0) {
        callouts += `<div class="callout warn"><strong>${esc(t('heatWeak'))}</strong>${esc(t('heatWeakDesc', { surface: worst.name, ours: pct(worst.ours.rate), om: worst.ours.mentions, ot: worst.ours.trials, rival: worst.best_rival.name, rr: pct(worst.best_rival.rate), rm: worst.best_rival.mentions, rt: worst.best_rival.trials, gap: (Math.abs(worst.gap) * 100).toFixed(1) }))}</div>`;
      }
      if (best.gap >= 0.03 && best.ours.mentions > 0) {
        const txt = best.best_rival && best.best_rival.rate > 0
          ? t('heatStrongDesc', { surface: best.name, ours: pct(best.ours.rate), om: best.ours.mentions, ot: best.ours.trials, rival: best.best_rival.name, rr: pct(best.best_rival.rate), gap: (best.gap * 100).toFixed(1) })
          : t('heatStrongAlone', { surface: best.name, ours: pct(best.ours.rate), om: best.ours.mentions, ot: best.ours.trials });
        callouts += `<div class="callout good"><strong>${esc(t('heatStrong'))}</strong>${esc(txt)}</div>`;
      }
    }
    const calloutHtml = callouts ? `<div class="heat-insights">${callouts}</div>` : '';

    const dotFor = (r) => {
      if (brandId && r.id === brandId) return BRAND_COLOR;
      const ci = compIndex(r.id);
      if (ci >= 0) return COMP_COLORS[ci % 3];
      return OTHER_COLOR;
    };

    const head = `<tr><th>${esc(t('heatModel'))}</th>${surfaces.map((s) => `<th>${esc(s.name)}<span class="w">${esc(t('weightN', { w: s.weight }))}</span></th>`).join('')}<th>${esc(t('heatTotal'))}</th></tr>`;
    const body = rows.map((r) => {
      const isBrand = brandId && r.id === brandId;
      const ci = compIndex(r.id);
      const cls = isBrand ? 'is-brand' : ci >= 0 ? 'is-comp' : '';
      const dot = dotFor(r);
      const name = `<div class="heat-name-in"><span class="dot" style="background:${dot}"></span><span>${esc(r.name)}${r.rank ? ` <small>${esc(t('heatRankN', { r: r.rank }))}</small>` : ''}</span></div>`;
      const cells = surfaces.map((s, i) => {
        const c = (r.cells || [])[i] || { mentions: 0, trials: 0, rate: 0 };
        const rate = c.rate || 0;
        if (!rate) return `<td><div class="heat-cell zero ${isBrand ? 'hl' : ''}" title="${esc(t('heatCellTitle', { brand: r.name, model: s.name, m: c.mentions, t: c.trials, rate: pct(rate) }))}"><span class="rate">0%</span><span class="cnt">0/${c.trials || 0}</span></div></td>`;
        const alpha = 0.10 + 0.62 * (rate / maxRate);
        const bg = `rgba(99,102,241,${alpha.toFixed(2)})`;
        return `<td><div class="heat-cell ${isBrand ? 'hl' : ''}" style="background:${bg}" title="${esc(t('heatCellTitle', { brand: r.name, model: s.name, m: c.mentions, t: c.trials, rate: pct(rate) }))}"><span class="rate">${esc(pct(rate, 0))}</span><span class="cnt">${c.mentions}/${c.trials}</span></div></td>`;
      }).join('');
      const tot = r.total || { mentions: 0, trials: 0, rate: 0 };
      return `<tr class="${cls}"><td class="heat-name">${name}</td>${cells}<td><span class="chip ${isBrand ? 'chip--amber' : ''}">${esc(pct(tot.rate, 1))}</span><span class="cnt" style="display:block;font-size:10px;color:var(--muted)">${tot.mentions}/${tot.trials}</span></td></tr>`;
    }).join('');

    return `${calloutHtml}<div class="heat-scroll"><table class="heat"><thead>${head}</thead><tbody>${body}</tbody></table></div>
      <div class="heat-legend"><span>${esc(t('heatLegendLow'))}</span><span class="scale"></span><span>${esc(t('heatLegendHigh'))}</span>${opts.window ? `<span style="margin-left:auto">${esc(opts.window.from_week || '')} ~ ${esc(opts.window.to_week || '')} · ${esc(t('srcWeek', { week: (opts.window.to_week || '').slice(0, 10) }))}</span>` : ''}</div>`;
  }

  // ------------------------------------------------------------------ sources
  function sourcesHtml(d) {
    return sourcesPanelHtml({
      citations: d.citations, types: d.source_types_total, brandSources: d.brand.sources, comps: d.competitors,
      sourceGap: d.source_gap, hasBrand: true
    });
  }

  function sourcesPanelHtml(ctx) {
    const cit = ctx.citations;
    if (!cit) return `<p class="callout muted">${esc(t('srcFail'))}</p>`;
    const types = (ctx.types || []).filter((ty) => ty.responses > 0);
    const typeBar = types.length ? `<div class="type-bar">${types.map((ty) => `<i style="width:${ty.share_pct}%;background:${typeColor(ty.type)}" title="${esc(typeLabel(ty.type))} ${ty.share_pct}%"></i>`).join('')}</div>` : '';
    const typeList = `<ul class="type-list">${(ctx.types || []).map((ty) => `<li><span class="tdot" style="background:${typeColor(ty.type)}"></span><span class="tname">${esc(typeLabel(ty.type))}</span><span class="tnum">${ty.responses}회</span><span class="tpct">${ty.share_pct}%</span></li>`).join('')}</ul>`;

    // answers line
    let ansLine = '';
    if (Array.isArray(cit.answers) && cit.answers.length) {
      const answers = cit.answers.reduce((a, x) => a + (x.answers || 0), 0);
      const cited = cit.answers.reduce((a, x) => a + (x.cited_answers || 0), 0);
      ansLine = `<div class="answers-line">${esc(t('srcAnswersLine', { answers: nfmt(answers), cited: nfmt(cited), p: answers ? ((cited / answers) * 100).toFixed(0) : 0 }))}</div>`;
    }

    // domain list with ours/rivals flags
    const oursMap = {}; (ctx.brandSources || []).forEach((s) => { oursMap[s.domain] = s; });
    const compSources = ctx.comps || [];
    const domains = (cit.domains || []).slice(0, 12);
    const domainRows = domains.map((dm, i) => {
      const inOurs = oursMap[dm.domain];
      const rivalTags = [];
      compSources.forEach((c, ci) => {
        const s = (c.sources || []).find((x) => x.domain === dm.domain && (x.answers || 0) > 0);
        if (s) rivalTags.push(`<span class="src-tag rival">${esc(t('srcRivalCited', { name: c.name, n: s.answers }))}</span>`);
      });
      const oursTag = ctx.hasBrand ? (inOurs ? `<span class="src-tag ok">${icon('check')} ${esc(t('srcOursCited', { n: inOurs.answers }))}</span>` : `<span class="src-tag no">${esc(t('srcNoOurs'))}</span>`) : '';
      const top = (dm.urls || [])[0];
      return `<div class="domain-row">
        <div class="domain-idx">${String(i + 1).padStart(2, '0')}</div>
        <div style="min-width:0">
          <div class="domain-top"><span class="domain-name">${esc(dm.domain)}</span><span class="badge-type" style="background:${typeColor(dm.type)}1a;color:${typeColor(dm.type)}">${esc(typeLabel(dm.type))}</span></div>
          <div class="domain-stats"><span>${esc(t('srcResponses', { n: dm.responses }))}</span><span>${esc(t('srcQuestions', { n: dm.questions }))}</span><span>${esc(t('srcModels', { n: dm.models }))}</span></div>
          ${(oursTag || rivalTags.length) ? `<div class="src-tags">${oursTag}${rivalTags.join('')}</div>` : ''}
          ${top && top.url ? `<a class="domain-url" href="${esc(safeUrl(top.url))}" target="_blank" rel="noopener">${icon('external')} ${esc(top.title || top.url)}</a>` : ''}
        </div>
      </div>`;
    }).join('');

    // source gap
    let gapHtml = '';
    if (ctx.hasBrand) {
      const gaps = (ctx.sourceGap || []).slice().sort((a, b) => (b.rivals.length - a.rivals.length) || (b.responses - a.responses)).slice(0, 3);
      if (gaps.length) {
        gapHtml = `<div class="gap-block">
          <div class="panel-title">${esc(t('srcGapTitle'))}</div>
          <p class="answers-line">${esc(t('srcGapSub'))}</p>
          <div class="gap-list">${gaps.map((g) => `<div class="gap-card">
            <div class="gdomain">${esc(g.domain)} <span class="badge-type">${esc(typeLabel(g.type))}</span></div>
            <div class="gmeta">${esc(t('srcResponses', { n: g.responses }))} · ${esc(t('srcQuestions', { n: g.questions }))} · ${esc(t('srcModels', { n: g.models }))}</div>
            ${g.rivals.length ? `<div class="grivals">${g.rivals.map((r) => esc(t('srcRivalCited', { name: r.name, n: r.answers }))).join(' · ')}</div>` : `<div class="gmeta">${esc(t('srcNoOurs'))}</div>`}
          </div>`).join('')}</div>
        </div>`;
      } else if ((cit.domains || []).length) {
        gapHtml = `<div class="gap-block"><div class="callout good">${esc(t('srcNoGap'))}</div></div>`;
      }
    }

    return `<div class="split-2">
        <div>
          <div class="panel-title">${esc(t('srcTypeTitle'))} <small>${esc(t('srcWeek', { week: weekFmt(cit.week_start) }))}</small></div>
          ${ansLine}${typeBar}${typeList}
        </div>
        <div>
          <div class="panel-title">${esc(t('srcDomainsTitle'))} <small>${esc(t('weekOf', { date: weekFmt(cit.week_start) }))}</small></div>
          <div class="domain-list">${domainRows || `<p class="callout muted">${esc(t('srcFail'))}</p>`}</div>
        </div>
      </div>${gapHtml}`;
  }

  // ------------------------------------------------------------------ network
  async function loadNetwork(silent) {
    const d = state.data; if (!d || state.view !== 'diagnosis') return;
    const body = $('#network-body'); if (!body) return;
    if (!silent) body.innerHTML = `<div class="modal-loading"><div class="spinner sm"></div>${esc(t('netLoading'))}</div>`;
    try {
      const data = await api('network', { category: d.primary_category.key, language: state.lang, nodes: 18, domains: 10 });
      state.graph = data;
      const el = $('#network-body'); if (!el) return;
      el.innerHTML = networkHtml(data, { brandId: d.brand.id, comps: d.competitors });
      bindGraphEvents();
    } catch (e) {
      const el = $('#network-body'); if (el) el.innerHTML = `<p class="callout muted">${esc(t('netFail'))}</p>`;
    }
  }

  function networkHtml(graph, opts) {
    const nodes = graph.nodes || []; const edges = graph.edges || [];
    if (!nodes.length) return `<p class="callout muted">${esc(t('netNone'))}</p>`;
    const brandId = opts.brandId || null;
    const comps = opts.comps || [];
    const compIdx = (id) => comps.findIndex((c) => c.id === id);
    const hasBrand = brandId && nodes.some((n) => n.id === brandId);

    const W = 760, H = 470;
    const pos = layoutGraph(nodes, edges, W, H);
    const posById = {}; nodes.forEach((n, i) => { posById[n.id] = pos[i]; });
    const nodeById = {}; nodes.forEach((n) => { nodeById[n.id] = n; });
    const maxAns = Math.max(1, ...nodes.map((n) => n.answers || 0));
    const maxEdge = Math.max(1, ...edges.map((e) => e.answers || 0));
    const radOf = (n) => 8 + 16 * Math.sqrt((n.answers || 1) / maxAns);

    const edgeSvg = edges.map((e) => {
      const a = posById[e.a], b = posById[e.b]; if (!a || !b) return '';
      const w = 1 + 4 * ((e.answers || 0) / maxEdge);
      const touchesBrand = brandId && (e.a === brandId || e.b === brandId);
      return `<line class="gedge ${touchesBrand ? 'is-brand' : ''}" x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke-width="${w.toFixed(1)}" stroke-opacity="${(0.1 + 0.42 * ((e.answers || 0) / maxEdge)).toFixed(2)}"><title>${esc((nodeById[e.a] || {}).name || '')} × ${esc((nodeById[e.b] || {}).name || '')}: ${e.answers}회</title></line>`;
    }).join('');

    const nodeSvg = nodes.map((n) => {
      const p = posById[n.id];
      const r = radOf(n);
      const isBrand = brandId && n.id === brandId;
      const ci = compIdx(n.id);
      const fill = isBrand ? BRAND_COLOR : ci >= 0 ? COMP_COLORS[ci % 3] : '#cbd5e1';
      const cls = `gnode ${isBrand ? 'is-brand' : ci >= 0 ? 'is-comp' : ''}`;
      const showLabel = true;
      const label = n.name.length > 12 ? n.name.slice(0, 11) + '…' : n.name;
      const ly = p.y - r - 5 < 14 ? p.y + r + 13 : p.y - r - 5;
      return `<g class="${cls}" data-node-id="${esc(n.id)}" tabindex="0" role="button" aria-label="${esc(n.name)}">
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r.toFixed(1)}" fill="${fill}" stroke="#fff" stroke-width="2.5"><title>${esc(n.name)} — ${n.answers}회</title></circle>
        ${showLabel ? `<text x="${p.x.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="middle">${esc(label)}</text>` : ''}
      </g>`;
    }).join('');

    // flows
    const ents = {}; ((graph.sources || {}).entities || []).forEach((e) => { ents[e.id] = e; });
    const links = ((graph.sources || {}).links || []).slice(0, 8);
    const flows = links.map((l) => `<div class="flow-row"><span class="fd">${esc(l.domain)}</span><span class="flow-arrow">→</span><span class="fe">${esc((ents[l.entity_id] || {}).name || '')}</span><span class="fa">${l.answers}회</span></div>`).join('');

    return `<div class="net-layout">
      <div>
        <div class="graph-box">
          <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(t('netTitle'))}">${edgeSvg}${nodeSvg}</svg>
          <div class="graph-legend">
            <span><i class="ldot" style="background:${BRAND_COLOR}"></i>${esc(t('netLegendBrand'))}</span>
            ${comps.map((c, i) => `<span><i class="ldot" style="background:${COMP_COLORS[i % 3]}"></i>${esc(c.name)}</span>`).join('')}
            <span><i class="ldot" style="background:#cbd5e1"></i>${esc(t('netLegendOther'))}</span>
            <span style="margin-left:auto">${esc(t('netInWindow', { from: shortWeek((graph.window || {}).from_week), to: shortWeek((graph.window || {}).to_week) }))}</span>
          </div>
        </div>
        ${brandId && !hasBrand ? `<p class="callout muted" style="margin-top:10px">${esc(t('netOutOfTop', { n: nodes.length }))}</p>` : ''}
      </div>
      <div>
        <div class="graph-info" id="graph-info"><p style="color:var(--muted);font-size:12.5px">${esc(t('netClick'))}</p></div>
        <div class="panel-title" style="margin-top:16px">${esc(t('netFlows'))}</div>
        <p class="answers-line">${esc(t('netFlowsSub'))}</p>
        <div class="flow-list">${flows || `<span class="answers-line">—</span>`}</div>
      </div>
    </div>`;
  }

  function layoutGraph(nodes, edges, W, H) {
    const n = nodes.length; if (!n) return [];
    const idx = new Map(nodes.map((d, i) => [d.id, i]));
    const cx = W / 2, cy = H / 2;
    // 결정적 초기 배치: 순위가 높을수록 중앙에 가깝게 나선형으로
    const pos = nodes.map((d, i) => {
      const ang = i * 2.399963; const rr = Math.min(W, H) * 0.16 + Math.min(W, H) * 0.006 * i * 3.2;
      const r2 = Math.min(rr, Math.min(W, H) * 0.40);
      return { x: cx + r2 * Math.cos(ang), y: cy + r2 * Math.sin(ang) };
    });
    const maxE = Math.max(1, ...edges.map((e) => e.answers || 1));
    const k = Math.sqrt((W * H) / Math.max(n, 1)) * 0.60;
    const ITER = 280;
    for (let it = 0; it < ITER; it++) {
      const disp = pos.map(() => ({ x: 0, y: 0 }));
      for (let i = 0; i < n; i++) {
        for (let j = i + 1; j < n; j++) {
          let dx = pos[i].x - pos[j].x, dy = pos[i].y - pos[j].y;
          let dist = Math.hypot(dx, dy) || 0.01;
          const rep = (k * k) / dist * 1.05;
          const ux = dx / dist, uy = dy / dist;
          disp[i].x += ux * rep; disp[i].y += uy * rep; disp[j].x -= ux * rep; disp[j].y -= uy * rep;
        }
      }
      for (const e of edges) {
        const a = idx.get(e.a), b = idx.get(e.b); if (a == null || b == null) continue;
        const w = 0.35 + 1.65 * ((e.answers || 1) / maxE);
        let dx = pos[a].x - pos[b].x, dy = pos[a].y - pos[b].y;
        let dist = Math.hypot(dx, dy) || 0.01;
        const att = (dist * dist) / k * 0.26 * w;
        const ux = dx / dist, uy = dy / dist;
        disp[a].x -= ux * att; disp[a].y -= uy * att; disp[b].x += ux * att; disp[b].y += uy * att;
      }
      for (let i = 0; i < n; i++) { disp[i].x += (cx - pos[i].x) * 0.014; disp[i].y += (cy - pos[i].y) * 0.014; }
      const temp = 30 * (1 - it / ITER) + 1.2;
      for (let i = 0; i < n; i++) {
        const dx = disp[i].x, dy = disp[i].y; const dl = Math.hypot(dx, dy) || 0.01;
        const lim = Math.min(dl, temp);
        pos[i].x = clamp(pos[i].x + (dx / dl) * lim, 64, W - 64);
        pos[i].y = clamp(pos[i].y + (dy / dl) * lim, 30, H - 30);
      }
    }
    return pos;
  }

  let graphBound = false;
  function bindGraphEvents() {
    if (graphBound) return; graphBound = true;
    document.addEventListener('click', (ev) => {
      const g = ev.target.closest('.gnode'); if (!g) return;
      const id = g.getAttribute('data-node-id'); showGraphInfo(id);
    });
  }
  function showGraphInfo(nodeId) {
    const graph = state.graph; const d = state.data;
    const box = $('#graph-info'); if (!graph || !box) return;
    const node = (graph.nodes || []).find((n) => n.id === nodeId); if (!node) return;
    const brandId = d ? d.brand.id : null;
    const edge = (graph.edges || []).find((e) => (e.a === nodeId && e.b === brandId) || (e.b === nodeId && e.a === brandId));
    const isBrand = brandId && nodeId === brandId;
    const compIdx = d ? (d.competitors || []).findIndex((c) => c.id === nodeId) : -1;
    box.innerHTML = `<h4>${esc(node.name)}</h4>
      <div class="gi-meta">${node.rank ? esc(t('netRank', { r: node.rank })) + ' · ' : ''}${esc(t('netAnswers', { n: node.answers }))}</div>
      ${edge && !isBrand ? `<div>${icon('link')} ${esc(t('netShared', { n: edge.answers, q: edge.questions, s: edge.surfaces }))}</div>` : ''}
      ${node.id !== brandId ? `<button type="button" class="btn btn-sm btn-soft" data-action="diagnose-brand" data-slug="${esc(node.slug)}">${esc(t('netCta'))} ${icon('arrowRight')}</button>` : (compIdx >= 0 ? `<div class="chip chip--indigo">${esc(t('netLegendComp'))}</div>` : `<div class="chip chip--amber">${esc(t('netLegendBrand'))}</div>`)}
    `;
  }

  // ------------------------------------------------------------------ trend
  function trendRecentHtml(d) {
    const tr = (d.brand.trend || []).find((x) => x.category && x.category.key === d.primary_category.key) || (d.brand.trend || [])[0];
    if (!tr || !tr.points || !tr.points.length) return `<div class="modal-loading"><div class="spinner sm"></div>${esc(t('trendLoading'))}</div>`;
    return `<div class="panel-title">${esc(t('trendRecent'))} <small>${esc((tr.category || {}).name_ko ? (state.lang === 'ko' ? tr.category.name_ko : (tr.category.name_en || tr.category.name_ko)) : '')}</small></div>
      <div class="trend-recent">${tr.points.map((p) => `<span class="trend-chip"><small>${esc(weekFmt(p.week_start))}</small> <b>${p.rank != null ? p.rank + '위' : '—'}</b> <small>/ ${esc(nfmt(p.total))}</small></span>`).join('')}</div>
      <div class="modal-loading" id="trend-loading"><div class="spinner sm"></div>${esc(t('trendLoading'))}</div>`;
  }

  async function loadTrend() {
    const d = state.data; if (!d || state.view !== 'diagnosis') return;
    try {
      const data = await api('trend', { category: d.primary_category.key, entity: d.brand.id, language: state.lang, weeks: 12, top: 5 });
      state.trend = data;
      const body = $('#trend-body'); if (!body) return;
      body.innerHTML = trendHtml(data, { brandId: d.brand.id });
    } catch (e) {
      const body = $('#trend-body');
      if (body) {
        const loader = $('#trend-loading'); if (loader) loader.remove();
        body.insertAdjacentHTML('beforeend', `<p class="callout muted" style="margin-top:10px">${esc(t('trendFail'))}</p>`);
      }
    }
  }

  function trendHtml(data, opts) {
    const weeks = data.weeks || []; const points = data.points || []; const entities = data.entities || [];
    if (weeks.length < 2 || !points.length) return `<p class="callout muted">${esc(t('trendNoData'))}</p>`;
    const weekIdx = {}; weeks.forEach((w, i) => { weekIdx[w.week_start] = i; });
    const brandId = opts.brandId;
    // 시리즈: 현재 상위 5 + 우리 브랜드
    const seriesEnts = [];
    const seen = new Set();
    entities.filter((e) => e.current_rank != null && e.current_rank <= 5).sort((a, b) => a.current_rank - b.current_rank).forEach((e) => { if (!seen.has(e.id)) { seen.add(e.id); seriesEnts.push(e); } });
    const brandEnt = entities.find((e) => e.id === brandId);
    if (brandEnt && !seen.has(brandEnt.id)) { seen.add(brandEnt.id); seriesEnts.push(brandEnt); }
    const series = seriesEnts.map((e) => {
      const vals = new Array(weeks.length).fill(null);
      points.forEach((p) => { if (p.entity_id === e.id && weekIdx[p.week_start] != null) vals[weekIdx[p.week_start]] = p.rank; });
      return { id: e.id, name: e.name, isBrand: e.id === brandId, vals };
    }).filter((s) => s.vals.some((v) => v != null));
    if (!series.length) return `<p class="callout muted">${esc(t('trendNoData'))}</p>`;

    const W = 880, H = 330, padL = 48, padR = 150, padT = 20, padB = 36;
    const allVals = series.flatMap((s) => s.vals.filter((v) => v != null));
    const yMax = Math.max(5, Math.min(60, Math.max(...allVals)));
    const x = (i) => padL + (weeks.length === 1 ? 0 : (i / (weeks.length - 1)) * (W - padL - padR));
    const y = (r) => padT + ((clamp(r, 1, yMax) - 1) / (yMax - 1)) * (H - padT - padB);
    const palette = ['#6366f1', '#0ea5e9', '#14b8a6', '#ec4899', '#8b5cf6', '#64748b'];

    // grid
    const ticks = Array.from(new Set([1, Math.max(1, Math.round(yMax / 2)), yMax])).sort((a, b) => a - b);
    const grid = ticks.map((tk) => `<line x1="${padL}" x2="${W - padR}" y1="${y(tk).toFixed(1)}" y2="${y(tk).toFixed(1)}" stroke="#eef0f6" stroke-width="1"/><text x="${padL - 8}" y="${(y(tk) + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#98a2b3">${tk}${state.lang === 'ko' ? '위' : ''}</text>`).join('');
    // x labels
    const xLabels = weeks.map((w, i) => {
      if (weeks.length > 7 && i !== 0 && i !== weeks.length - 1 && i % (weeks.length > 10 ? 3 : 2) !== 0) return '';
      return `<text x="${x(i).toFixed(1)}" y="${H - 12}" text-anchor="middle" font-size="11" fill="#98a2b3">${esc(shortWeek(w.week_start))}</text>`;
    }).join('');

    // lines + end labels
    const endLabels = [];
    let nonBrandColor = 0;
    const lines = series.map((s) => {
      const color = s.isBrand ? '#f97316' : palette[nonBrandColor++ % palette.length];
      let dPath = ''; let pen = false;
      s.vals.forEach((v, i) => {
        if (v == null) { pen = false; return; }
        const X = x(i).toFixed(1), Y = y(v).toFixed(1);
        dPath += `${pen ? 'L' : 'M'}${X} ${Y}`;
        pen = true;
      });
      const dots = s.vals.map((v, i) => (v == null ? '' : `<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="${s.isBrand ? 4.2 : 3}" fill="${color}" stroke="#fff" stroke-width="1.5"><title>${esc(s.name)} · ${esc(weekFmt(weeks[i].week_start))}: ${v}${state.lang === 'ko' ? '위' : ''}</title></circle>`)).join('');
      // last point label
      let li = -1; for (let i = s.vals.length - 1; i >= 0; i--) { if (s.vals[i] != null) { li = i; break; } }
      if (li >= 0) endLabels.push({ name: s.name, y: y(s.vals[li]), x: x(li), color, isBrand: s.isBrand });
      return `<path d="${dPath}" fill="none" stroke="${color}" stroke-width="${s.isBrand ? 3.4 : 2}" stroke-linecap="round" stroke-linejoin="round" opacity="${s.isBrand ? 1 : 0.8}"/>${dots}`;
    }).join('');

    // collision-adjust end labels
    endLabels.sort((a, b) => a.y - b.y);
    for (let i = 1; i < endLabels.length; i++) { if (endLabels[i].y - endLabels[i - 1].y < 15) endLabels[i].y = endLabels[i - 1].y + 15; }
    const labelSvg = endLabels.map((l) => `<text x="${(W - padR + 10).toFixed(1)}" y="${(l.y + 4).toFixed(1)}" font-size="11.5" font-weight="${l.isBrand ? 800 : 600}" fill="${l.isBrand ? '#9a5200' : '#475467'}">${esc(l.name.length > 14 ? l.name.slice(0, 13) + '…' : l.name)}</text>`).join('');

    const legend = series.map((s, i) => {
      const color = s.isBrand ? '#f97316' : palette[series.slice(0, i).filter((q) => !q.isBrand).length % palette.length];
      return `<span><i class="ldot" style="background:${color}"></i>${esc(s.name)}</span>`;
    }).join('');

    return `<div class="trend-legend">${legend}<span style="margin-left:auto;color:var(--muted);font-weight:500">${esc(t('trendTopN', { n: 5 }))}</span></div>
      <div class="trend-box"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(t('trendTitle'))}">${grid}${xLabels}${lines}${labelSvg}</svg></div>
      <p class="trend-note">${esc(t('trendNote'))}</p>`;
  }

  // ------------------------------------------------------------------ prescription
  function insightCtx(d) {
    return {
      brandName: d.brand ? d.brand.name : '',
      typeLabelFor: (ty) => typeLabel(ty)
    };
  }
  function renderInsight(i, d) {
    const Tt = T(); const fn = Tt.rx && Tt.rx[i.code]; if (!fn) return '';
    const p = i.params || {};
    const ctx = insightCtx(d);
    ctx.typeLabel = typeLabel((p.type || 'other'));
    let r; try { r = fn(p, ctx); } catch (e) { return ''; }
    if (!r) return '';
    const pri = t('pri' + i.priority) || '';
    const chips = (r.chips || []).filter(Boolean).map((c) => `<span class="chip">${esc(c)}</span>`).join('');
    return `<article class="rx-card p${i.priority}">
      <div class="rx-top"><span class="rx-pri">${esc(pri)}</span><span class="rx-code">${esc(i.code.toUpperCase().replace(/_/g, ' '))}</span></div>
      <div class="rx-title">${esc(r.title)}</div>
      <div class="rx-desc">${r.desc}</div>
      <div class="rx-action">${icon('bolt')}<span>${esc(r.action)}</span></div>
      ${chips ? `<div class="rx-chips"><span style="font-size:11px;color:var(--muted);font-weight:700">${esc(t('rxEvidence'))}</span>${chips}</div>` : ''}
      ${r.questionSlug ? `<button type="button" class="btn btn-xs btn-ghost rx-link" data-action="question" data-slug="${esc(r.questionSlug)}">${esc(t('rxViewQuestion'))} ${icon('arrowRight')}</button>` : ''}
    </article>`;
  }
  function prescriptionHtml(d) {
    const list = d.insights || [];
    if (!list.length) return `<div class="callout muted">${esc(t('rxEmpty'))}</div>`;
    const html = list.map((i) => renderInsight(i, d)).join('');
    return html || `<div class="callout muted">${esc(t('rxEmpty'))}</div>`;
  }

  // ------------------------------------------------------------------ events for diagnosis
  function bindDiagnosisEvents() {
    bindCompSearch();
  }

  // ------------------------------------------------------------------ question modal
  function findQuestionText(slug) {
    const d = state.data;
    if (d && d.questions) { const q = d.questions.find((x) => x.slug === slug); if (q && q.text) return q.text; }
    if (state.catData && state.catData.questions) { const q = state.catData.questions.find((x) => x.slug === slug); if (q && q.text) return q.text; }
    return slug;
  }

  function openQuestion(slug) {
    state.modalSlug = slug;
    // URL 에 openq 추가
    const cur = parseLoc();
    pushUrl({ lang: state.lang, brand: cur.brand, cat: cur.cat, comp: cur.comp, openq: slug }, true);
    const root = $('#modal-root');
    root.innerHTML = `<div class="modal-backdrop" data-action="modal-backdrop">
      <div class="modal" role="dialog" aria-modal="true" aria-label="${esc(t('detailBtn'))}">
        <div class="modal-head">
          <div><h3>${esc(findQuestionText(slug))}</h3><div class="meta"><span class="chip chip--outline">${esc(slug)}</span></div></div>
          <button type="button" class="modal-close" data-action="close-modal" aria-label="${esc(t('modalClose'))}">${icon('close')}</button>
        </div>
        <div class="modal-body" id="modal-body"><div class="modal-loading"><div class="spinner sm"></div>${esc(t('modalLoading'))}</div></div>
      </div>
    </div>`;
    document.body.style.overflow = 'hidden';

    api('question', { slug, language: state.lang }).then((q) => {
      if (state.modalSlug !== slug) return;
      renderQuestionModal(q);
    }).catch((e) => {
      if (state.modalSlug !== slug) return;
      const body = $('#modal-body');
      if (body) body.innerHTML = `<p class="callout muted">${esc(t('modalFail'))} ${esc(e.message || '')}</p>`;
    });
  }

  function closeModal(silent) {
    const root = $('#modal-root'); if (!root) return;
    if (root.innerHTML) root.innerHTML = '';
    document.body.style.overflow = '';
    if (!silent) {
      const cur = parseLoc();
      if (cur.openq) pushUrl({ lang: state.lang, brand: cur.brand, cat: cur.cat, comp: cur.comp }, true);
    }
    state.modalSlug = null;
  }

  function questionContext() {
    const d = state.data;
    if (d) return { brandId: d.brand.id, brandName: d.brand.name, comps: d.competitors || [], verdict: (d.questions || []).find((q) => q.slug === state.modalSlug) };
    return { brandId: null, brandName: null, comps: [], verdict: null };
  }

  function renderQuestionModal(q) {
    const body = $('#modal-body'); if (!body) return;
    const ctx = questionContext();
    const brandId = ctx.brandId;
    const compIdx = (id) => (ctx.comps || []).findIndex((c) => c.id === id);
    const wrapHead = $('.modal-head');
    if (wrapHead) {
      const bits = [];
      const intent = q.question.intent || (ctx.verdict && ctx.verdict.intent);
      if (intent) bits.push(`<span class="chip">${esc(t('intent_' + intent) !== 'intent_' + intent ? t('intent_' + intent) : intent)}</span>`);
      bits.push(`<span class="chip ${q.question.status === 'retired' ? 'chip--outline' : 'chip--emerald'}">${esc(q.question.status === 'retired' ? t('statusRetired') : t('statusActive'))}</span>`);
      bits.push(`<span class="chip chip--outline">${icon('clock')} ${esc(t('weekOf', { date: weekFmt(q.week_start) }))}</span>`);
      if (q.methodology_version) bits.push(`<span class="chip chip--outline">${esc(t('methodology', { v: q.methodology_version }))}</span>`);
      if (q.question && q.question.genrank_url) bits.push(`<a class="chip chip--amber" href="${esc(safeUrl(q.question.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankQ'))} ↗</a>`);
      if (q.question && q.question.page_url) bits.push(`<a class="chip chip--outline" href="/question/${encodeURIComponent(q.question.slug)}">${esc(t('detailBtn'))} →</a>`);
      const meta = wrapHead.querySelector('.meta'); if (meta) meta.innerHTML = bits.join('');
    }

    const responses = q.responses || [];
    const models = q.models || [];
    const modelById = {}; models.forEach((m) => { modelById[m.model_id] = m; });
    const respByModel = {}; responses.forEach((r) => { respByModel[r.model_id] = r; });

    // ---- summary strip
    let summary = '';
    if (brandId && ctx.verdict) {
      const ours = ctx.verdict.ours || { inclusion: 0, mean_rank: null };
      const rival = ctx.verdict.best_rival;
      summary = `<div class="summary-strip">
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryOurs'))}</div><div class="sum-value">${esc(pct(ours.inclusion, 1))} ${ours.mean_rank != null ? `<small style="font-size:12px;color:var(--muted)">${esc(t('meanRank', { r: ours.mean_rank }))}</small>` : ''}</div></div>
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryRival'))}</div><div class="sum-value">${rival ? `${esc(rival.name)} <small style="font-size:12px;color:var(--muted)">${esc(pct(rival.inclusion, 1))}</small>` : '—'}</div></div>
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryVerdict'))}</div><div class="sum-value">${verdictChip(ctx.verdict.verdict)}</div></div>
      </div>`;
    } else {
      const entCount = new Set(); responses.forEach((r) => (r.entities || []).forEach((e) => entCount.add(e.id)));
      summary = `<div class="summary-strip">
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryMentions'))}</div><div class="sum-value">${entCount.size}</div></div>
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryModels'))}</div><div class="sum-value">${responses.length}</div></div>
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryWeek'))}</div><div class="sum-value">${esc(weekFmt(q.week_start))}</div></div>
      </div>`;
    }

    // ---- model x entity matrix (this week's responses)
    let matrixHtml = '';
    if (responses.length) {
      const entMap = {};
      responses.forEach((r) => (r.entities || []).forEach((e) => { if (!entMap[e.id]) entMap[e.id] = { id: e.id, name: e.name, best: 999, mentions: 0 }; entMap[e.id].mentions += 1; entMap[e.id].best = Math.min(entMap[e.id].best, e.rank || 999); }));
      let ents = Object.values(entMap).sort((a, b) => a.best - b.best || b.mentions - a.mentions);
      // 항상 우리 브랜드·경쟁사 포함
      const mustIds = new Set([brandId].concat((ctx.comps || []).map((c) => c.id)).filter(Boolean));
      ents = ents.filter((e) => e.best <= 10 || mustIds.has(e.id)).slice(0, 12);
      const activeModels = models.filter((m) => respByModel[m.model_id]).concat(responses.filter((r) => !modelById[r.model_id]).map((r) => ({ model_id: r.model_id, name: r.model_id })));
      const mhead = activeModels.map((m) => `<th>${esc(m.name)}</th>`).join('');
      const mrows = ents.map((e) => {
        const isBrand = e.id === brandId; const ci = compIdx(e.id);
        const cls = isBrand ? 'is-brand' : ci >= 0 ? 'is-comp' : '';
        const cells = activeModels.map((m) => {
          const r = respByModel[m.model_id];
          const hit = r && (r.entities || []).find((x) => x.id === e.id);
          return hit ? `<td class="${hit.rank === 1 ? 'rank1' : ''}">#${hit.rank}</td>` : `<td class="none">—</td>`;
        }).join('');
        const pillCls = isBrand ? 'ent-pill is-brand' : ci >= 0 ? 'ent-pill is-comp' : 'ent-pill';
        return `<tr class="${cls}"><td><span class="${pillCls}">${esc(e.name)}</span></td>${cells}</tr>`;
      }).join('');
      matrixHtml = `<div class="panel-title" style="margin-top:18px">${esc(t('modalModelsTable'))}</div>
        <div class="model-matrix-scroll"><table class="mm-table"><thead><tr><th>${esc(t('modalRankLabel'))}</th>${mhead}</tr></thead><tbody>${mrows}</tbody></table></div>`;
    }

    // ---- per-model cards
    const ordered = models.map((m) => ({ m, r: respByModel[m.model_id] })).filter((x) => x.r);
    responses.forEach((r) => { if (!modelById[r.model_id]) ordered.push({ m: { model_id: r.model_id, name: r.model_id, provider: '', weight: null }, r }); });
    const cards = ordered.map(({ m, r }) => {
      const status = r.status || 'ok';
      const statusLabel = status === 'ok' ? t('modalStatusOk') : status === 'empty' ? t('modalStatusEmpty') : t('modalStatusFailed');
      const ents = (r.entities || []).map((e) => {
        const isBrand = e.id === brandId; const ci = compIdx(e.id);
        const cls = isBrand ? 'ent-pill is-brand' : ci >= 0 ? 'ent-pill is-comp' : 'ent-pill';
        return `<span class="${cls}"><span class="rk">#${e.rank}</span>${esc(e.name)}</span>`;
      }).join('');
      const cits = (r.citations || []).map((c) => `<a class="cit-chip" href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener" title="${esc(c.title || c.url || '')}">${esc(c.domain || '')}${c.type ? ` · ${esc(typeLabel(c.type))}` : ''}</a>`).join('');
      return `<div class="model-card">
        <div class="model-head"><span class="model-name">${esc(m.name)}</span><span class="model-provider">${esc([m.provider, m.weight != null ? t('weightN', { w: (m.weight <= 1 ? Math.round(m.weight * 100) : m.weight) }) : ''].filter(Boolean).join(' · '))}</span><span class="model-status ${status}">${esc(statusLabel)}</span></div>
        <div class="model-body">
          ${ents ? `<div class="ent-row">${ents}</div>` : ''}
          ${cits ? `<div class="cit-row"><span style="font-size:11px;color:var(--muted);font-weight:700;align-self:center">${esc(t('modalCitations'))}</span>${cits}</div>` : `<div class="answers-line">${esc(t('modalNoCitations'))}</div>`}
          ${r.response_text ? `<details class="raw"><summary>${esc(t('modalRaw'))}</summary><div class="resp-text">${esc(r.response_text)}</div></details>` : ''}
        </div>
      </div>`;
    }).join('');

    body.innerHTML = `${summary}
      <div class="panel-title">${esc(t('modalModels'))} <small>${esc(t('weekOf', { date: weekFmt(q.week_start) }))}</small></div>
      ${cards || `<p class="callout muted">${esc(t('modalNone'))}</p>`}
      ${matrixHtml}`;
  }

  // ------------------------------------------------------------------ category view
  async function loadCategory(key) {
    state.view = 'category'; state.cat = key; state.brand = null; state.comps = []; state.data = null; state.catData = null;
    showLoader();
    try {
      const data = await api('category', { key, language: state.lang });
      stopLoader();
      state.catData = data;
      state.graph = data.graph || null;
      updateWeekBadge(data.week_info);
      const cname = data.category_name || (data.category && (state.lang === 'ko' ? data.category.name_ko : data.category.name_en)) || key;
      setMeta({
        title: state.lang === 'ko' ? `${cname} AI 추천 순위·질문 — 카테고리별 순위와 질문 | BrandLens (GenRank.com 데이터)` : `${cname} AI recommendation ranking & questions | BrandLens`,
        description: `${data.week_label || ''} GenRank.com 데이터 기준 ${cname} 카테고리 인기 브랜드, 질문 목록, AI 서비스별 점유 히트맵과 인용 도메인.`,
        canonical: `${siteOrigin()}/category/${encodeURIComponent(key)}`
      });
      renderCategory(data);
    } catch (e) {
      renderError(e);
    }
  }

  function renderCategory(cd) {
    const c = cd.category || {};
    const name = state.lang === 'ko' ? (c.name_ko || c.name_en) : (c.name_en || c.name_ko);
    const leaders = c.leaders || [];
    const roll = cd.rollup || {};
    const ancestors = (cd.ancestors || []).map((a) => `${state.lang === 'ko' ? (a.name_ko || a.name_en) : (a.name_en || a.name_ko)}`).join(' › ');

    const moverRow = (r) => {
      const dl = r.previous_rank - r.rank;
      const catKey = (cd.category || {}).key || '';
      return `<button type="button" class="mover-row" style="background:none;border:0;border-bottom:1px solid var(--line-soft);width:100%;text-align:left;cursor:pointer;font:inherit;color:inherit" data-action="diagnose-brand" data-slug="${esc(r.slug)}" data-cat="${esc(catKey)}">
        <span class="mover-rank">${esc(r.rank)}위</span><span class="mover-name">${esc(r.name)}</span><span class="mover-prev">${esc(t('catFromTo', { p: r.previous_rank, r: r.rank }))}</span>
        <span class="mover-delta ${dl > 0 ? 'up' : 'down'}">${dl > 0 ? '▲' + dl : '▼' + (-dl)}</span></button>`;
    };

    const qs = cd.questions || [];
    const qrows = qs.map((q) => {
      const intent = q.intent ? (t('intent_' + q.intent) !== 'intent_' + q.intent ? t('intent_' + q.intent) : q.intent) : '—';
      return `<tr data-action="question" data-slug="${esc(q.slug)}">
        <td><div class="cq-text">${esc(q.text)}</div><div style="font-size:11px;color:var(--muted)">${esc(q.slug)}</div></td>
        <td><span class="chip ${q.status === 'retired' ? 'chip--outline' : 'chip--emerald'}">${esc(q.status === 'retired' ? t('statusRetired') : t('statusActive'))}</span></td>
        <td>${esc(intent)}</td>
        <td><span class="cmp-num">${q.rank && q.rank.score != null ? Number(q.rank.score).toFixed(1) : '—'}</span></td>
        <td>${q.weeks_measured != null ? esc(t('weeksN', { n: q.weeks_measured })) : '—'}</td>
        <td><a class="ext-mini" href="${esc(safeUrl(q.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankQ'))}">GenRank ↗</a></td>
      </tr>`;
    }).join('');

    $('#app').innerHTML = `
    <div class="diag-wrap"><div class="container">
      <nav class="breadcrumb"><button type="button" class="link" data-action="home">${esc(t('bcHome'))}</button><span class="sep">/</span><span class="here">${esc(name)}</span></nav>
      <div class="card diag-head" style="grid-template-columns:1fr">
        <div class="brand-identity">
          <div class="brand-avatar" aria-hidden="true">${icon('compass', 'ic-20')}</div>
          <div style="min-width:0">
            <div class="brand-type">${esc(ancestors)}</div>
            <h1 class="brand-name">${esc(name)} <span style="font-size:16px;font-weight:700;color:var(--muted)">${esc(t('catTitleSuffix'))}</span></h1>
            <div class="badge-row">
              <span class="chip chip--amber">${icon('quote')} ${esc(t('catQuestions', { n: nfmt(c.questions) }))}</span>
              <span class="chip">${icon('users')} ${esc(t('catBrands', { n: nfmt(c.brands) }))}</span>
              <span class="chip chip--outline">${icon('chart')} ${esc(t('catWeeks', { n: roll.weeks_measured != null ? roll.weeks_measured : '—' }))}</span>
              <span class="chip week-chip">${icon('clock')} ${esc(t('weekChipPrefix'))} ${esc(cd.week_label_full || t('catLatest', { week: weekFmt(roll.latest_week || cd.week_start) }))}</span>
              <span class="chip chip--outline">${esc(t('methodology', { v: roll.methodology_version || cd.methodology_version || '—' }))}</span>
              <a class="chip chip--outline" href="${esc(safeUrl(cd.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankCat'))} ↗</a>
            </div>
          </div>
        </div>
      </div>

      <section class="section">
        <div class="section-head"><div><div class="section-title">${icon('trophy')}${esc(t('catLeaders'))}</div></div></div>
        <div class="podium-grid">
          ${leaders.map((l, i) => `<div class="podium-card">
            <div class="podium-rank">${state.lang === 'ko' ? (i + 1) + '위' : '#' + (i + 1)}</div>
            <div class="podium-name">${esc(l.name)}</div>
            <div class="podium-score">${esc(t('catScoreCol'))} ${l.score != null ? Number(l.score).toFixed(1) : '—'}${l.genrank_url ? ` · <a class="ext-mini" href="${esc(safeUrl(l.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a>` : ''}</div>
            <button type="button" class="btn btn-primary btn-sm" data-action="diagnose-brand" data-slug="${esc(l.slug)}" data-cat="${esc(c.key)}">${esc(t('catDiagnose'))} ${icon('arrowRight')}</button>
          </div>`).join('')}
        </div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title">${icon('chart')}${esc(t('catMovers'))}</div></div></div>
        <div class="card section-body movers-grid">
          <div><div class="panel-title">${esc(t('catRisers'))} <small>${esc(t('catRisersDesc'))}</small></div><div class="mover-list">${(cd.risers || []).map(moverRow).join('') || `<p class="answers-line">${esc(t('catNoMovers'))}</p>`}</div></div>
          <div><div class="panel-title">${esc(t('catFallers'))} <small>${esc(t('catFallersDesc'))}</small></div><div class="mover-list">${(cd.fallers || []).map(moverRow).join('') || `<p class="answers-line">${esc(t('catNoMovers'))}</p>`}</div></div>
        </div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title"><span class="num">02</span>${esc(t('catMatrixTitle'))}</div></div></div>
        <div class="card section-body">${heatmapHtml(cd.matrix, { brandId: null, comps: [], surfaceAnalysis: null, window: cd.matrix ? cd.matrix.window : null })}</div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title"><span class="num">03</span>${esc(t('srcTitle'))}</div><p class="section-sub">${esc(t('srcSub'))}</p></div></div>
        <div class="card section-body">${sourcesPanelHtml({ citations: cd.citations, types: cd.source_types_total, brandSources: [], comps: [], sourceGap: [], hasBrand: false })}</div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title"><span class="num">04</span>${esc(t('netTitle'))}</div><p class="section-sub">${esc(t('netSub'))}</p></div></div>
        <div class="card section-body" id="network-body">${cd.graph ? networkHtml(cd.graph, { brandId: null, comps: [] }) : `<p class="callout muted">${esc(t('netNone'))}</p>`}</div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title"><span class="num">05</span>${esc(t('catQuestionsTitle'))}</div><p class="section-sub">${esc(t('catQuestionsSub'))}</p></div></div>
        <div class="card section-body" style="overflow-x:auto">
          <table class="cq-table" style="min-width:640px">
            <thead><tr><th>${esc(t('catQText'))}</th><th>${esc(t('catQStatus'))}</th><th>${esc(t('catQIntent'))}</th><th>${esc(t('catQScore'))}</th><th>${esc(t('modalSummaryWeek'))}</th><th>GenRank.com</th></tr></thead>
            <tbody>${qrows}</tbody>
          </table>
        </div>
      </section>
    </div></div>`;
    bindGraphEvents();
  }

  // ------------------------------------------------------------------ 질문 단독 페이지 / 지역 페이지
  async function loadQuestionPage(slug) {
    state.view = 'question'; state.questionData = null; state.data = null;
    showLoader();
    try {
      const qd = await api('question', { slug, language: state.lang });
      stopLoader();
      state.questionData = qd;
      updateWeekBadge({ label_full: (qd.week_label || '') + (state.lang === 'ko' ? ' · 완료' : ' · completed') });
      const qtext = (qd.question && qd.question.text) || slug;
      setMeta({
        title: state.lang === 'ko' ? `‘${qtext}’ AI 답변 분석 — 등장 브랜드·인용 출처 | BrandLens (GenRank.com)` : `“${qtext}” AI answer analysis | BrandLens`,
        description: `${qd.week_label || ''} GenRank.com 데이터: 6개 AI 서비스 답변에서 이 질문에 등장한 브랜드와 인용 출처.`,
        canonical: `${siteOrigin()}/question/${encodeURIComponent(slug)}`
      });
      renderQuestionPage(qd);
    } catch (e) { renderError(e); }
  }

  function renderQuestionPage(qd) {
    const q = qd.question || {};
    const qtext = q.text || q.slug;
    const top = qd.top_entities || [];
    const models = {}; (qd.models || []).forEach((m) => { models[m.model_id] = m; });
    const topRows = top.map((te, i) => `<tr>
        <td>${i + 1}</td>
        <td><a class="cq-text" href="/brand/${encodeURIComponent(te.slug || te.id)}">${esc(te.name)}</a></td>
        <td><span class="chip">${esc(pct(te.inclusion, 1))}</span></td>
        <td>${esc(nfmt(te.mentions))}/${esc(nfmt(te.trials))}</td>
        <td>${te.mean_rank != null ? esc(te.mean_rank) : '—'}</td>
        <td><a class="ext-mini" href="${esc(safeUrl(te.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankSee'))} ↗</a></td></tr>`).join('');
    const cards = (qd.responses || []).map((r) => {
      const m = models[r.model_id] || { name: r.model_id };
      const status = r.status || 'ok';
      const ents = (r.entities || []).slice(0, 10).map((e) => `<span class="ent-pill"><span class="rk">#${esc(e.rank)}</span>${esc(e.name)}</span>`).join('');
      const cits = (r.citations || []).filter((c) => c.url).slice(0, 8).map((c) => `<a class="cit-chip" href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener noreferrer" title="${esc(c.title || c.url)}">${esc(c.domain || '')}</a>`).join('');
      return `<div class="model-card"><div class="model-head"><span class="model-name">${esc(m.name)}</span><span class="model-provider">${esc(m.provider || '')}</span><span class="model-status ${esc(status)}">${esc(status === 'ok' ? t('modalStatusOk') : status === 'empty' ? t('modalStatusEmpty') : t('modalStatusFailed'))}</span></div>
        <div class="model-body">${ents ? `<div class="ent-row">${ents}</div>` : ''}${cits ? `<div class="cit-row"><span style="font-size:11px;color:var(--muted);font-weight:700;align-self:center">${esc(t('modalCitations'))}</span>${cits}</div>` : `<div class="answers-line">${esc(t('modalNoCitations'))}</div>`}
        ${r.response_text ? `<details class="raw"><summary>${esc(t('modalRaw'))}</summary><div class="resp-text">${esc(r.response_text)}</div></details>` : ''}</div></div>`;
    }).join('');
    $('#app').innerHTML = `<div class="diag-wrap"><div class="container">
      <nav class="breadcrumb"><button type="button" class="link" data-action="home">${esc(t('bcHome'))}</button><span class="sep">/</span>${(q.categories || [])[0] ? `<button type="button" class="link" data-action="category" data-key="${esc(q.categories[0])}">${esc(q.categories[0])}</button><span class="sep">/</span>` : ''}<span class="here">${esc(qtext)}</span></nav>
      <div class="card diag-head" style="grid-template-columns:1fr"><div class="brand-identity" style="align-items:flex-start">
        <div class="brand-avatar" aria-hidden="true">?</div>
        <div style="min-width:0">
          <div class="brand-type">${esc(t('qPageTitle'))} · ${esc(qd.week_label || '')} · ${esc(t('methodology', { v: qd.methodology_version || '—' }))}</div>
          <h1 class="brand-name" style="font-size:26px">${esc(qtext)}</h1>
          <div class="badge-row">
            <span class="chip ${q.status === 'active' ? 'chip--emerald' : 'chip--outline'}">${esc(q.status === 'active' ? t('statusActive') : t('statusRetired'))}</span>
            ${q.intent ? `<span class="chip">${esc(t('intent_' + q.intent) !== 'intent_' + q.intent ? t('intent_' + q.intent) : q.intent)}</span>` : ''}
            ${(q.categories || []).slice(0, 3).map((ck) => `<button type="button" class="chip chip--outline" data-action="category" data-key="${esc(ck)}">${esc(ck)}</button>`).join('')}
            <a class="chip chip--amber" href="${esc(safeUrl(q.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankQ'))} ↗</a>
          </div>
        </div></div></div>
      <section class="section"><div class="section-head"><div><div class="section-title">${esc(t('qTopBrands'))}</div></div></div>
        <div class="card section-body" style="overflow-x:auto"><table class="cq-table" style="min-width:640px"><thead><tr><th>${esc(t('modalRankLabel'))}</th><th>${esc(t('cmpColBrand'))}</th><th>${esc(t('cmpColInclusion'))}</th><th>${esc(t('cmpColMentions'))}</th><th>${state.lang === 'ko' ? '평균 순위' : 'Mean rank'}</th><th>GenRank.com</th></tr></thead><tbody>${topRows}</tbody></table></div></section>
      <section class="section"><div class="section-head"><div><div class="section-title">${esc(t('qResponses'))}</div></div></div><div class="card section-body">${cards || `<p class="callout muted">${esc(t('modalNone'))}</p>`}</div></section>
      <p class="ssr-source">${esc(t('genrankSourceLine'))}</p>
    </div></div>`;
  }

  async function renderRegionsPage(brand) {
    state.view = 'regions';
    showLoader();
    try {
      let home = state.home;
      if (!home) { home = await api('home', { language: state.lang }); state.home = home; }
      const slug = brand || home.demo_brand;
      let d = null;
      if (slug === home.demo_brand && home.diagnosis) d = home.diagnosis;
      if (!d) { d = await api('diagnosis', { brand: slug, language: state.lang }); }
      stopLoader();
      const rg = d.regions_gap || {};
      const b = d.brand || {};
      const alloc = d.allocation || (d.allocation = {});
      setMeta({
        title: state.lang === 'ko' ? `지역 상권별 AI 추천 온도차·권장 지역 예산 — ${b.name} ${(rg.category || {}).name || ''} | BrandLens Allocator (GenRank.com)` : `Regional AI recommendation gap & regional budget — ${b.name} | BrandLens Allocator`,
        description: rg.summary || t('regionPageSub'),
        canonical: `${siteOrigin()}/regions`
      });
      updateWeekBadge(home.week_info);
      const regionAlloc = alloc.regions || [];
      $('#app').innerHTML = `<div class="diag-wrap"><div class="container">
        <nav class="breadcrumb"><button type="button" class="link" data-action="home">${esc(t('bcHome'))}</button><span class="sep">/</span><span class="here">${esc(t('regionPageTitle'))}</span></nav>
        <div class="card diag-head" style="grid-template-columns:1fr"><div class="brand-identity">
          <div class="brand-avatar" aria-hidden="true">◎</div>
          <div style="min-width:0"><div class="kicker">REGIONS — HIGH-STREET AI VISIBILITY</div><h1 class="brand-name">${esc(t('regionPageTitle'))}</h1>
          <p class="brand-desc">${esc(t('regionPageSub'))}</p>
          <div class="badge-row"><a class="chip chip--amber" href="/brand/${encodeURIComponent(b.slug || slug)}">${esc(b.name || slug)} ${esc(t('briefingOpen', { brand: '' }).replace(/\s+/g, ' ').trim())} →</a>
          <a class="chip chip--outline" href="/#allocator">${esc(state.lang === 'ko' ? '홈 배분 시뮬레이터에서 예산·목표 바꾸기 →' : 'Change budget/goal in the simulator →')}</a>
          <a class="chip chip--outline" href="${esc(safeUrl((rg.category || {}).genrank_url || b.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankCat'))} ↗</a></div></div></div></div>
        ${regionAlloc.length ? `<p class="callout info"><b>${esc(state.lang === 'ko' ? '기본 배분 시나리오' : 'Default allocation')}:</b> ${esc(alloc.budget_label || '')} · ${esc(alloc.goal_label || '')} — ${esc(state.lang === 'ko' ? '약세 ' : '')}${regionAlloc.length}${esc(state.lang === 'ko' ? '개 상권에 합계 ' : ' regions, total ')}${esc(wonFmt(regionAlloc.reduce((s, x) => s + (Number(x.amount_krw) || 0), 0)))}${esc(state.lang === 'ko' ? '을 배분했습니다.' : ' allocated.')}</p>` : ''}
        <section class="section"><div class="card section-body">${regionGapHtml(rg, d)}</div></section>
        <p class="ssr-source">${esc(t('genrankSourceLine'))}</p></div></div>`;
    } catch (e) { renderError(e); }
  }

  // ------------------------------------------------------------------ export
  function buildSummaryText(d) {
    const Tt = T();
    const ss = d.brand.score_summary || {};
    const pc = d.primary_category;
    const L = [];
    L.push(Tt.sumHeading);
    L.push(`${Tt.sumBrand}: ${d.brand.name}`);
    L.push(`${Tt.sumCat}: ${pc.name} — ${pc.rank != null ? pc.rank : '—'}/${pc.total != null ? nfmt(pc.total) : '—'}`);
    L.push(`${Tt.sumWeek}: ${weekFmt(d.week_start)} · ${Tt.methodology.replace('{v}', d.methodology_version || '')}`);
    L.push(`${Tt.sumScore}: ${d.score.value.toFixed(1)} (${d.score.grade}) — ${Tt.bd_standing} ${d.score.breakdown.standing.value} · ${Tt.bd_presence} ${d.score.breakdown.presence.value} · ${Tt.bd_coverage} ${d.score.breakdown.coverage.value}`);
    L.push(`${Tt.sumVisibility}: ${pct(ss.inclusion_rate_4w)} (${ss.mentions_4w}/${ss.trials_4w}) · ${Tt.kpiQuestions} ${ss.questions}`);
    if ((d.competitors || []).length) L.push(`${Tt.sumComps}: ` + d.competitors.map((c) => `${c.name}(${c.rank_in_category ? c.rank_in_category + (state.lang === 'ko' ? '위' : '') : '—'}, ${pct((c.score_summary || {}).inclusion_rate_4w)})`).join(' · '));
    const vc = {}; (d.questions || []).forEach((q) => { vc[q.verdict] = (vc[q.verdict] || 0) + 1; });
    L.push(`${Tt.sumBattle}: ` + Object.keys(vc).map((k) => `${Tt['verdict_' + k]} ${vc[k]}`).join(' · '));
    L.push(`${Tt.sumRx}:`);
    let n = 1;
    (d.insights || []).forEach((i) => {
      const fn = Tt.rx && Tt.rx[i.code]; if (!fn) return;
      const ctx = insightCtx(d); ctx.typeLabel = typeLabel((i.params || {}).type || 'other');
      try { const r = fn(i.params || {}, ctx); if (r) { L.push(`${n++}. ${r.title} — ${stripTags(r.desc)} → ${r.action}`); } } catch (e) { /* skip */ }
    });
    L.push(Tt.sumSource);
    L.push(state.lang === 'ko' ? (location.origin && location.origin.startsWith('http') ? '공유 링크: ' + location.href.replace(/[?&]openq=[^&]+/, '') : '') : 'Share link: ' + location.href.replace(/[?&]openq=[^&]+/, ''));
    return L.filter(Boolean).join('\n');
  }
  async function copyText(text) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) { await navigator.clipboard.writeText(text); showToast(t('copied')); return; }
      const ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0'; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); showToast(t('copied'));
    } catch (e) { showToast(t('copyFail')); }
  }

  // ------------------------------------------------------------------ global events
  document.addEventListener('click', (ev) => {
    const el = ev.target.closest('[data-action]');
    if (!el) return;
    const action = el.getAttribute('data-action');
    if (action === 'modal-backdrop') { if (ev.target === el) closeModal(); return; }
    if (action === 'home') { ev.preventDefault(); go({}); return; }
    if (action === 'lang') {
      ev.preventDefault();
      const l = el.getAttribute('data-lang');
      if (l === state.lang) return;
      const view = document.body.getAttribute('data-view');
      if (view === 'findings' || view === 'diff') { window.location.href = window.location.pathname + (l === 'ko' ? '' : '?lang=' + l); return; }
      setLang(l);
      const q = parseLoc();
      pushUrl(Object.assign({}, q, { lang: state.lang, openq: null }), true);
      route();
      return;
    }
    if (action === 'category') { ev.preventDefault(); go({ cat: el.getAttribute('data-key') }); return; }
    if (action === 'retry') { route(); return; }
    if (action === 'diagnose-brand') { ev.preventDefault(); const slug = el.getAttribute('data-slug'); if (slug) { const cat = el.getAttribute('data-cat') || undefined; go({ brand: slug, cat }); } return; }
    if (action === 'switch-cat') { ev.preventDefault(); const d = state.data; if (!d) return; go({ brand: d.brand.slug, cat: el.getAttribute('data-key') }); return; }
    if (action === 'add-comp') { ev.preventDefault(); addCompetitor(el.getAttribute('data-slug'), el.getAttribute('data-id')); return; }
    if (action === 'remove-comp') { ev.preventDefault(); removeCompetitor(el.getAttribute('data-id')); return; }
    if (action === 'filter') {
      ev.preventDefault();
      state.filter = el.getAttribute('data-verdict') || 'all';
      const d = state.data; const body = $('#battle-body');
      if (d && body) body.innerHTML = battlefieldHtml(d);
      return;
    }
    if (action === 'question') {
      ev.preventDefault();
      if (ev.target.closest && ev.target.closest('a[href]')) return;
      const slug = el.getAttribute('data-slug'); if (slug) openQuestion(slug); return;
    }
    if (action === 'close-modal') { ev.preventDefault(); closeModal(); return; }
    if (action === 'print') { ev.preventDefault(); window.print(); return; }
    if (action === 'copy-link') { ev.preventDefault(); copyText(location.href.replace(/[?&]openq=[^&]+/, '')); return; }
    if (action === 'copy-summary') { ev.preventDefault(); if (state.data) copyText(buildSummaryText(state.data)); return; }
    if (action === 'copy-brief') { ev.preventDefault(); const md = state.data && state.data.brief && state.data.brief.markdown; if (md) copyText(md); else showToast(t('rxEmpty')); return; }
    if (action === 'alloc-budget' || action === 'alloc-goal') {
      ev.preventDefault();
      const sec = el.closest('.alloc');
      const brandSlug = (sec && sec.getAttribute('data-brand')) || (state.view === 'home' ? ((state.home && state.home.demo_brand) || '') : (state.data && state.data.brand && state.data.brand.slug) || '');
      const curBudget = (sec && Number(sec.getAttribute('data-budget'))) || state.allocBudget;
      const curGoal = (sec && sec.getAttribute('data-goal')) || state.allocGoal;
      const budget = action === 'alloc-budget' ? normBudget(el.getAttribute('data-budget')) : curBudget;
      const goal = action === 'alloc-goal' ? el.getAttribute('data-goal') : curGoal;
      updateAllocation(brandSlug, budget, goal, '#allocator-root');
      return;
    }
    if (action === 'copy-alloc-link') {
      ev.preventDefault();
      const brand = el.getAttribute('data-brand') || '';
      const budget = el.getAttribute('data-budget') || state.allocBudget;
      const goal = el.getAttribute('data-goal') || state.allocGoal;
      let url;
      if (state.view === 'home' || !brand) url = `${location.origin}/?budget=${budget}&goal=${encodeURIComponent(goal)}#allocator`;
      else url = `${location.origin}/brand/${encodeURIComponent(brand)}?budget=${budget}&goal=${encodeURIComponent(goal)}#allocator`;
      copyText(url);
      return;
    }
    if (action === 'save-alloc') {
      ev.preventDefault();
      const saved = { brand: el.getAttribute('data-brand') || '', budget: Number(el.getAttribute('data-budget')) || state.allocBudget, goal: el.getAttribute('data-goal') || state.allocGoal, ts: Date.now() };
      try { localStorage.setItem('bl_alloc_saved', JSON.stringify(saved)); } catch (e) { /* ignore */ }
      showToast(state.lang === 'ko' ? '저장했습니다 — 다음에 홈에서 이어서 볼 수 있습니다' : 'Saved — pick it up on your next visit');
      return;
    }
    if (action === 'save-diff') {
      ev.preventDefault();
      const saved = { brand: el.getAttribute('data-brand') || '', week: el.getAttribute('data-week') || '', prev: el.getAttribute('data-prev') || '', ts: Date.now() };
      try { localStorage.setItem('bl_diff_saved', JSON.stringify(saved)); } catch (e) { /* ignore */ }
      showToast(state.lang === 'ko' ? '이번 주 비교를 저장했습니다 — 다음 방문 때 이어서 볼 수 있습니다' : 'Saved this week&#39;s diff — pick it up next visit');
      return;
    }
    if (action === 'copy-diff-link') {
      ev.preventDefault();
      copyText(el.getAttribute('data-share') || location.href);
      return;
    }
    if (action === 'alloc-retry') {
      ev.preventDefault();
      const r = state.allocRetry;
      if (r) updateAllocation(r.brandSlug, r.budget, r.goal, r.rootSel || '#allocator-root');
      return;
    }
  });

  function allocRootInfo(el) {
    const sec = el.closest('.alloc');
    const brandSlug = (sec && sec.getAttribute('data-brand')) || (state.view === 'home' ? ((state.home && state.home.demo_brand) || '') : (state.data && state.data.brand && state.data.brand.slug) || '');
    const budget = normBudget(el.value);
    const goal = (sec && sec.getAttribute('data-goal')) || state.allocGoal;
    return { brandSlug, budget, goal, rootSel: '#allocator-root' };
  }
  document.addEventListener('input', (ev) => {
    const el = ev.target;
    if (!el || !(el.matches && (el.matches('[data-alloc-range]') || el.matches('[data-alloc-number]')))) return;
    const info = allocRootInfo(el);
    const num = document.getElementById('alloc-budget');
    if (el.matches('[data-alloc-range]') && num && document.activeElement !== num) num.value = info.budget;
    clearTimeout(state.allocTimer);
    state.allocTimer = setTimeout(() => updateAllocation(info.brandSlug, info.budget, info.goal, info.rootSel), 300);
  });
  document.addEventListener('change', (ev) => {
    const el = ev.target;
    if (!el || !(el.matches && el.matches('[data-alloc-number]'))) return;
    const info = allocRootInfo(el);
    el.value = info.budget;
    clearTimeout(state.allocTimer);
    updateAllocation(info.brandSlug, info.budget, info.goal, info.rootSel);
  });

  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { if (state.modalSlug) closeModal(); }
  });

  window.addEventListener('popstate', () => { closeModal(true); route(); });

  // ------------------------------------------------------------------ boot
  function boot() {
    let savedLang = null;
    try { savedLang = localStorage.getItem('bl_lang'); } catch (e) { /* ignore */ }
    const q = parseLoc();
    if (q.lang && LANGS.includes(q.lang)) setLang(q.lang);
    else if (savedLang && LANGS.includes(savedLang)) setLang(savedLang);
    else setLang('ko');
    state.booted = true;
    route();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
