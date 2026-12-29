/* 어젯잔 v14 — 화면 계산(서버 SSR 과 같은 식) · 시동 버튼(2초 꾹) · 한 잔 더/빼기 · 시간 흐르기 ·
   6곳의 답 전환 · 자동 저장(localStorage) · 아침 7시 .ics 링크 */
(function () {
  "use strict";
  var form = document.getElementById("calcForm");
  if (!form) return;
  var dataEl = document.getElementById("pickData");
  if (!dataEl) return;
  var DATA = JSON.parse(dataEl.textContent);

  var TOP = 46, BOTTOM = 346, USABLE = BOTTOM - TOP;
  var T_STOP = 0.03, T_REVOKE = 0.08, ELIM = 0.015, DENSITY = 0.789, SCALE_MAX = 0.10;
  var R = { m: 0.68, f: 0.55 };
  var SAVE_KEY = "eotjeotjan:v1";
  var HOLD_MS = 2000;
  var RING_C = 2 * Math.PI * 90, HOLD_C = 2 * Math.PI * 76;
  var SITE_PATH = "/api/glass.ics";

  var $ = function (id) { return document.getElementById(id); };
  var qSel = $("qSel"), drinkSel = $("drinkSel"), glassesEl = $("glasses"), weightEl = $("weight"), hoursEl = $("hours");
  var hourSlider = $("hourSlider"), addBtn = $("addGlassBtn"), subBtn = $("subGlassBtn"), tiltBtn = $("tiltBtn");
  var igniteBtn = $("igniteBtn"), igniteFill = $("igniteFill"), igniteRing = $("igniteRing");
  var igniteWord = $("igniteWord"), igniteBac = $("igniteBac"), igniteHold = $("igniteHold");
  var igniteVerdict = $("igniteVerdict"), igniteUnder = $("igniteUnder");
  var liq = $("liquid"), liqTop = $("liquidTop");
  var bacNow = $("bacNow"), bandText = $("bandText"), underText = $("underText");
  var t03t = $("t03t"), t0t = $("t0t"), peakV = $("peakV"), gramsV = $("gramsV");
  var abvline = $("abvline"), icsLink = $("icsLink"), morningIcs = $("morningIcs");
  var calcApiLink = $("calcApiLink"), igniteApi = $("igniteApi");
  var sixList = $("sixList"), qText = $("qText"), modelsSrc = $("modelsSrc"), modelsFoot = $("modelsFoot");
  var savedNote = $("savedNote"), copyBtn = $("copyBtn");
  var sex = "m";
  var userTouched = false;

  function num(el, fallback) {
    var v = parseFloat(String(el.value).replace(",", ""));
    return isFinite(v) ? v : fallback;
  }
  function clamp(v, lo, hi) { return Math.min(Math.max(v, lo), hi); }
  function drink() { return DATA.drinks[drinkSel.value] || { name: "", abv: 40, serving_ml: 30, kind: "whisky" }; }

  function calc() {
    var d = drink();
    var n = clamp(num(glassesEl, 0), 0, 30);
    var w = clamp(num(weightEl, 70), 35, 150);
    var h = clamp(num(hoursEl, 0), 0, 48);
    var grams = n * d.serving_ml * (d.abv / 100) * DENSITY;
    var peak = (grams / (w * 1000 * R[sex])) * 100;
    var now = Math.max(0, peak - ELIM * h);
    var t03 = peak > T_STOP ? (peak - T_STOP) / ELIM : 0;
    var t08 = peak > T_REVOKE ? (peak - T_REVOKE) / ELIM : 0;
    var t0 = peak / ELIM;
    var now3 = Math.round(now * 1000) / 1000;
    var band = now3 >= T_REVOKE ? "revoke" : (now3 >= T_STOP ? "stop" : (now3 > 0 ? "under" : "zero"));
    var bandText;
    if (band === "revoke") bandText = "면허취소 기준(0.08%) 이상";
    else if (band === "stop") bandText = "면허정지 기준(0.03%) 이상";
    else if (band === "under") bandText = "기준(0.03%) 아래";
    else bandText = "남은 알코올 0";
    return { d: d, n: n, w: w, h: h, grams: grams, peak: peak, now: now, band: band, bandText: bandText,
      t03: t03, t08: t08, t0: t0, remain03: Math.max(0, t03 - h), remain0: Math.max(0, t0 - h) };
  }

  function fmtPct(v) { return (Math.round(v * 1000) / 1000).toFixed(3); }
  function weekLabel(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s || ""));
    if (!m) return String(s || "");
    return m[1] + "년 " + parseInt(m[2], 10) + "월 " + parseInt(m[3], 10) + "일 주";
  }
  function fmtHours(h) {
    if (h <= 0.0001) return "0분";
    var m = Math.round(h * 60), hh = Math.floor(m / 60), mm = m % 60;
    if (hh <= 0) return mm + "분";
    return mm === 0 ? hh + "시간" : hh + "시간 " + mm + "분";
  }

  /* ---- 시동 버튼 판정 (서버 glass_render._ignite_state 와 같은 문장) ---- */
  function igniteInfo(c) {
    if (c.band === "revoke" || c.band === "stop") {
      var basis = c.band === "revoke" ? "면허취소 기준(0.08%) 이상" : "면허정지 기준(0.03%) 이상";
      return { cls: "is-locked", word: "잠김",
        verdict: "시동 잠김 — " + basis + ". " + fmtHours(c.remain03) + " 뒤에 다시.",
        under: "0.03% 아래로 " + fmtHours(c.remain03) + " 뒤 · 0으로 " + fmtHours(c.remain0) + " 뒤",
        checked: "시동 점검 — 잠김. " + basis + ", 0.03% 아래로 " + fmtHours(c.remain03) + " 뒤에 다시." };
    }
    if (c.band === "under") {
      return { cls: "is-open", word: "열림",
        verdict: "시동 열림 — 지금 " + fmtPct(c.now) + "%.",
        under: "기준(0.03%) 아래 · 0까지 " + fmtHours(c.remain0),
        checked: "시동 점검 — 열림. 지금 " + fmtPct(c.now) + "%, 0까지 " + fmtHours(c.remain0) + "." };
    }
    return { cls: "is-open", word: "열림", verdict: "시동 열림 — 지금 0.000%.",
      under: "남은 알코올 0 — 그래도 조금이라도 의심스러우면 운전하지 마세요.", checked: "시동 점검 — 열림. 지금 0.000%." };
  }

  function icsQuery(c, kind) {
    return SITE_PATH + (kind ? "?kind=" + kind + "&" : "?") + "q=" + encodeURIComponent(qSel.value) + "&d=" + encodeURIComponent(drinkSel.value) +
      "&n=" + c.n + "&w=" + c.w + "&s=" + sex + "&h=" + c.h;
  }
  function apiQuery(c) {
    return "/api/calc?q=" + encodeURIComponent(qSel.value) + "&d=" + encodeURIComponent(drinkSel.value) +
      "&n=" + c.n + "&w=" + c.w + "&s=" + sex + "&h=" + c.h;
  }
  /* 시동 버튼 아래 출처 줄 — 질문·분류·1위 브랜드 원문 링크를 현재 선택에 맞게 다시 그린다 */
  function igniteLinks(q) {
    var el = document.getElementById("ignSrcLinks");
    if (!el || !q) return;
    var cat = q.cat_key || "products-food-spirits";
    var ent = null;
    for (var i = 0; i < q.models.length; i++) {
      if (q.models[i].drink_id === drinkSel.value && q.models[i].top_slug) { ent = q.models[i].top_slug; break; }
    }
    var s = '출처: <a class="src-a" href="https://www.genrank.com" target="_blank" rel="noopener">GenRank.com</a> · 측정 주 ' + esc(weekLabel(q.week_start));
    s += ' · <a class="src-a" href="https://www.genrank.com/ko-kr/q/' + encodeURIComponent(q.slug) + '" target="_blank" rel="noopener">질문 페이지 ↗</a>';
    s += ' · <a class="src-a" href="https://www.genrank.com/ko-kr/c/' + encodeURIComponent(cat) + '" target="_blank" rel="noopener">분류 ↗</a>';
    if (ent) {
      var dn = (DATA.drinks[drinkSel.value] || {}).name || "";
      s += ' · <a class="src-a" href="https://www.genrank.com/ko-kr/e/' + encodeURIComponent(ent) + '" target="_blank" rel="noopener">1위 ' + esc(dn) + ' ↗</a>';
    }
    el.innerHTML = s;
  }

  function render() {
    var c = calc();
    var frac = Math.min(1, c.now / SCALE_MAX);
    var hpx = frac * USABLE, y = BOTTOM - hpx;
    if (liq) { liq.setAttribute("y", y.toFixed(1)); liq.setAttribute("height", Math.max(0, hpx).toFixed(1)); }
    if (liqTop) { liqTop.setAttribute("y", y.toFixed(1)); liqTop.setAttribute("height", hpx > 0 ? "4" : "0"); }
    if (bacNow) bacNow.innerHTML = fmtPct(c.now) + '<span class="pct">%</span>';
    if (bandText) { bandText.textContent = c.bandText; bandText.className = "band is-" + c.band; }
    if (underText) underText.innerHTML = "0.03% 아래로 <strong>" + fmtHours(c.remain03) + "</strong> 뒤 · 0으로 <strong>" + fmtHours(c.remain0) + "</strong> 뒤";
    if (t03t) t03t.textContent = fmtHours(c.remain03);
    if (t0t) t0t.textContent = fmtHours(c.remain0);
    if (peakV) peakV.textContent = fmtPct(c.peak) + "%";
    if (gramsV) gramsV.textContent = c.grams.toFixed(1);
    if (abvline) abvline.textContent = c.d.name + " · " + (c.d.kind === "whisky" ? "하이볼 한 잔 = 위스키 30mL" : (c.d.kind === "soju" ? "소주 한 잔 = 50mL" : (c.d.kind === "beer" ? "맥주 한 캔 = 500mL" : "와인 한 잔 = 150mL"))) + " · 도수 " + c.d.abv + "% · 한 잔 " + (Math.round(c.d.serving_ml * c.d.abv / 100 * DENSITY * 100) / 100) + "g";
    if (icsLink) icsLink.setAttribute("href", icsQuery(c));
    if (morningIcs) morningIcs.setAttribute("href", icsQuery(c, "morning"));
    if (calcApiLink) calcApiLink.setAttribute("href", apiQuery(c));
    if (igniteApi) igniteApi.setAttribute("href", apiQuery(c));
    if (hourSlider && document.activeElement !== hourSlider) hourSlider.value = String(Math.min(12, c.h));
    /* 시동 버튼 — 둘레는 지금 % ÷ 0.10 만큼 호박색으로 채워진다 */
    if (igniteFill) igniteFill.setAttribute("stroke-dashoffset", (RING_C * (1 - frac)).toFixed(1));
    var ig = igniteInfo(c);
    if (igniteBtn) {
      igniteBtn.classList.remove("is-locked", "is-open", "is-checked");
      igniteBtn.classList.add(ig.cls);
      igniteBtn.setAttribute("aria-label", "시동 버튼 — 2초 꾹 누르면 시동 점검. 지금 " + fmtPct(c.now) + "퍼센트, " + ig.word);
    }
    if (igniteWord) igniteWord.textContent = ig.word;
    if (igniteBac) igniteBac.innerHTML = fmtPct(c.now) + '<span class="pct">%</span>';
    if (igniteVerdict) igniteVerdict.textContent = ig.verdict;
    if (igniteUnder) igniteUnder.textContent = ig.under;
    if (igniteHold) igniteHold.textContent = "2초 꾹 눌러 점검";
    igniteLinks(question(qSel.value));
    var picks = sixList ? sixList.querySelectorAll(".pick-name[data-drink]") : [];
    for (var i = 0; i < picks.length; i++) picks[i].classList.toggle("is-on", picks[i].getAttribute("data-drink") === drinkSel.value);
    var mgs = document.querySelectorAll("#sixGlasses .mg-btn[data-drink]");
    for (var k = 0; k < mgs.length; k++) mgs[k].classList.toggle("is-on", mgs[k].getAttribute("data-drink") === drinkSel.value);
    window.__lastCalc = c;
    return c;
  }

  /* ---- 6곳의 답 목록 ---- */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }
  function question(slug) {
    for (var i = 0; i < DATA.questions.length; i++) if (DATA.questions[i].slug === slug) return DATA.questions[i];
    return DATA.questions[0];
  }
  function renderModels(slug) {
    var q = question(slug);
    if (!q) return;
    if (qText) qText.textContent = q.text;
    if (modelsSrc) modelsSrc.innerHTML = '출처: GenRank.com · 측정 주 ' + esc(weekLabel(q.week_start)) + ' · <a href="https://www.genrank.com/ko-kr/q/' + encodeURIComponent(q.slug) + '" target="_blank" rel="noopener">질문 페이지 ↗</a>';
    var qsrcLink = document.getElementById("qSelSrc");
    if (qsrcLink) qsrcLink.setAttribute("href", "https://www.genrank.com/ko-kr/q/" + encodeURIComponent(q.slug));
    var html = "";
    var counts = {};
    for (var i = 0; i < q.models.length; i++) {
      var m = q.models[i];
      var d = m.drink_id ? DATA.drinks[m.drink_id] : null;
      var name = m.top_name || "—";
      var abv = d ? '<span class="abv">' + esc(d.abv) + "% · " + esc(d.serving_ml) + "mL</span>" : '<span class="abv abv-none">도수 미등록</span>';
      var pick = d
        ? '<button type="button" class="pick-name" data-drink="' + esc(m.drink_id) + '">' + esc(name) + "</button>"
        : '<span class="pick-name pick-name-static">' + esc(name) + "</span>";
      var quote = m.quote ? '<p class="quote">“' + esc(m.quote) + '”</p>' : "";
      var pickSrc = m.top_slug
        ? '<a class="pick-src" href="https://www.genrank.com/ko-kr/e/' + encodeURIComponent(m.top_slug) + '" target="_blank" rel="noopener">GenRank.com에서 이 술 ↗</a>'
        : '<a class="pick-src" href="https://www.genrank.com/ko-kr/q/' + encodeURIComponent(q.slug) + '" target="_blank" rel="noopener">GenRank.com 질문 ↗</a>';
      if (m.top_name) counts[m.top_name] = (counts[m.top_name] || 0) + 1;
      html += '<li class="pick" data-model="' + esc(m.model_id) + '"><span class="model">' + esc(m.model_name) + "</span>" + pick + abv + quote + pickSrc + "</li>";
    }
    if (sixList) sixList.innerHTML = html;
    var best = "", bestN = 0;
    for (var k in counts) if (counts[k] > bestN) { bestN = counts[k]; best = k; }
    if (modelsFoot) {
      var txt = "";
      if (bestN >= 2) {
        var bd = null;
        for (var j = 0; j < q.models.length; j++) if (q.models[j].top_name === best) { bd = q.models[j].drink_id ? DATA.drinks[q.models[j].drink_id] : null; break; }
        txt = "6곳 중 " + bestN + "곳이 " + esc(best) + (bd ? "(" + bd.abv + "%)" : "") + "을 1위로 꼽았습니다. ";
      } else {
        txt = "6곳의 1위가 모두 갈렸습니다. ";
      }
      modelsFoot.innerHTML = txt + '<a href="/q/' + encodeURIComponent(q.slug) + '">이 질문 페이지 →</a>';
    }
    var picks = sixList ? sixList.querySelectorAll(".pick-name[data-drink]") : [];
    for (var p = 0; p < picks.length; p++) picks[p].classList.toggle("is-on", picks[p].getAttribute("data-drink") === drinkSel.value);
    var apiNote = document.getElementById("apiNote");
    if (apiNote) {
      var t = q.top || {};
      var td = t.drink_id ? DATA.drinks[t.drink_id] : null;
      if (td && t.count) {
        apiNote.innerHTML = "기본 잔 = 이 질문에서 AI <b>" + t.count + "곳</b>이 1위로 꼽은 <b>" + esc(td.name) + "</b>(" + td.abv + "%) — <a href=\"https://www.genrank.com/ko-kr/q/" + encodeURIComponent(q.slug) + "\" target=\"_blank\" rel=\"noopener\">GenRank.com API 응답 " + esc(q.week_start || "이번 주") + " 주 질문 결과</a>에서 고른 술. 도수는 제품 표기.";
      }
    }
    var sixSum = document.getElementById("sixSum");
    if (sixSum && q.six && q.six.known) {
      sixSum.innerHTML = "AI 6곳의 1위를 한 잔씩 다 마시면 <b>" + (Math.round(q.six.total_bac * 1000) / 1000).toFixed(3) + "%</b> — 70kg 남성이 같은 시각에 다 마셨을 때(추정) · 순수 알코올 <b>" + q.six.total_grams + "g</b> · 도수 표기가 있는 " + q.six.known + "/" + q.six.total_models + "곳의 1위 × 제품 도수. <a href=\"/how\">계산식 →</a>";
    }
    renderSix(q);
  }

  /* ---- 여섯 잔: AI 6곳의 1위를 한 잔씩 + API 응답 수치 ---- */
  function eulreul(word) {
    var t = String(word || "");
    if (!t) return "를";
    var ch = t.charAt(t.length - 1);
    var c = ch.charCodeAt(0);
    if (c >= 0xAC00 && c <= 0xD7A3 && ((c - 0xAC00) % 28) !== 0) return "을";
    return "를";
  }
  function deltaText(cur, prev) {
    var d = cur - prev;
    if (prev === 0 && cur > 0) return "신규";
    if (d > 0) return "+" + d;
    if (d < 0) return "−" + Math.abs(d);
    return "±0";
  }
  function estLine(m) {
    if (!m.top_name) return '<span class="mg-est mg-est-none">GenRank 응답 1위 없음</span>';
    var cur = m.top1_count || 0, prev = m.prev_top1_count || 0, men = m.mentions_4w || 0;
    return '<span class="mg-est">1위 <b>' + cur + '회</b> · 언급 <b>' + men + '회</b> · <span class="mg-delta">지난주 대비 ' + deltaText(cur, prev) + '</span></span>';
  }
  function mgSvg(bac, uid) {
    var TOP = 20, BOTTOM = 130, USABLE = BOTTOM - TOP, SMAX = 0.10;
    var y03 = BOTTOM - (T_STOP / SMAX) * USABLE;
    var y08 = BOTTOM - (T_REVOKE / SMAX) * USABLE;
    var body = "M26 14 L74 14 L68 126 Q67.5 133 60 133 L40 133 Q32.5 133 32 126 Z";
    var lines = '<line x1="2" y1="' + y08.toFixed(1) + '" x2="98" y2="' + y08.toFixed(1) + '" stroke="#8E1F12" stroke-width="1.6" stroke-dasharray="5 4"/>' +
                '<line x1="2" y1="' + y03.toFixed(1) + '" x2="98" y2="' + y03.toFixed(1) + '" stroke="#8E1F12" stroke-width="1.6" stroke-dasharray="5 4"/>';
    if (bac == null) {
      return '<svg class="mglass is-empty" viewBox="0 0 100 150" role="img" aria-label="도수 미등록 — 잔을 채우지 못함">' + lines +
             '<path d="' + body + '" fill="#FBF8F0" stroke="#1C1A17" stroke-width="2.4"/></svg>';
    }
    var h = Math.max(0, Math.min(1, bac / SMAX)) * USABLE, y = BOTTOM - h;
    return '<svg class="mglass" viewBox="0 0 100 150" role="img" aria-label="한 잔 최대 ' + bac.toFixed(3) + '퍼센트">' +
           '<defs><clipPath id="mgc' + uid + '"><path d="' + body + '"/></clipPath></defs>' +
           '<path d="' + body + '" fill="#FBF8F0" stroke="#1C1A17" stroke-width="2.4"/>' +
           '<g clip-path="url(#mgc' + uid + ')"><rect x="20" y="' + y.toFixed(1) + '" width="60" height="' + h.toFixed(1) + '" fill="#C8862A"/>' +
           '<rect x="20" y="' + y.toFixed(1) + '" width="60" height="2.6" fill="#E3A64B"/></g>' + lines +
           '<path d="' + body + '" fill="none" stroke="#1C1A17" stroke-width="2.4"/></svg>';
  }
  function renderSix(q) {
    var el = document.getElementById("sixGlasses");
    if (!el || !q) return;
    var html = "", over03 = 0, known = 0, grams = 0, lo = null, hi = null;
    for (var i = 0; i < q.models.length; i++) {
      var m = q.models[i];
      var d = m.drink_id ? DATA.drinks[m.drink_id] : null;
      var model = esc(m.model_name), nm = esc(m.top_name || "—");
      if (d) {
        var g = d.serving_ml * (d.abv / 100) * DENSITY;
        var b = (g / (70 * 1000 * R.m)) * 100;
        var b3 = Math.round(b * 1000) / 1000;
        known++; grams += g;
        if (b3 >= T_STOP) over03++;
        lo = (lo == null) ? b : Math.min(lo, b);
        hi = (hi == null) ? b : Math.max(hi, b);
        var on = (m.drink_id === drinkSel.value) ? " is-on" : "";
        var label = m.model_name + " 1위 " + (m.top_name || "—") + " " + d.abv + "% 한 잔 " + b3.toFixed(3) + "% — 이 술로 내 잔 채우기";
        var srcHref = m.top_slug ? ("https://www.genrank.com/ko-kr/e/" + encodeURIComponent(m.top_slug)) : ("https://www.genrank.com/ko-kr/q/" + encodeURIComponent(q.slug));
        var srcTxt = m.top_slug ? "GenRank.com에서 이 술 ↗" : "GenRank.com 질문 ↗";
        html += '<li class="mg" data-model="' + esc(m.model_id) + '">' +
                '<button type="button" class="mg-btn' + on + '" data-drink="' + esc(m.drink_id) + '" aria-label="' + esc(label) + '">' +
                '<span class="mg-model">' + model + '</span>' + mgSvg(b, String(i)) +
                '<span class="mg-drink">' + nm + '</span>' +
                '<span class="mg-abv">' + d.abv + '% · ' + d.serving_ml + 'mL</span>' +
                '<span class="mg-bac">' + b3.toFixed(3) + '%</span>' +
                (b3 >= T_STOP ? '<span class="mg-chip is-over">0.03% 이상</span>' : '<span class="mg-chip">0.03% 미만</span>') +
                '</button>' + estLine(m) +
                '<a class="mg-src" href="' + esc(srcHref) + '" target="_blank" rel="noopener">' + srcTxt + '</a></li>';
      } else {
        var label2 = m.model_name + " 1위 " + (m.top_name || "—") + " — 도수 미등록";
        var srcHref2 = m.top_slug ? ("https://www.genrank.com/ko-kr/e/" + encodeURIComponent(m.top_slug)) : ("https://www.genrank.com/ko-kr/q/" + encodeURIComponent(q.slug));
        var srcTxt2 = m.top_slug ? "GenRank.com에서 이 술 ↗" : "GenRank.com 질문 ↗";
        html += '<li class="mg" data-model="' + esc(m.model_id) + '">' +
                '<div class="mg-btn mg-btn-static" aria-label="' + esc(label2) + '">' +
                '<span class="mg-model">' + model + '</span>' + mgSvg(null, String(i)) +
                '<span class="mg-drink">' + nm + '</span>' +
                '<span class="mg-abv mg-abv-none">도수 미등록</span>' +
                '<span class="mg-bac mg-bac-none">—</span></div>' + estLine(m) +
                '<a class="mg-src" href="' + esc(srcHref2) + '" target="_blank" rel="noopener">' + srcTxt2 + '</a></li>';
      }
    }
    el.innerHTML = html;
    var tb = known ? (grams / (70 * 1000 * R.m)) * 100 : 0;
    var sumEl = document.getElementById("sixGlassesSum");
    if (sumEl) {
      if (!known) {
        sumEl.textContent = "이 질문은 1위로 꼽힌 술의 도수를 확인할 수 없어 잔을 채우지 못했습니다.";
      } else {
        var extra = known === q.models.length ? "" : " (도수 표기가 있는 " + known + "/" + q.models.length + "곳만 더한 값)";
        var h03 = tb > T_STOP ? (tb - T_STOP) / ELIM : 0, h0 = tb / ELIM;
        sumEl.innerHTML = "6곳 중 <b>" + over03 + "곳</b>의 한 잔이 이미 0.03% 이상 · 6곳의 1위를 한 잔씩 다 따르면 <b>" + tb.toFixed(3) + "%</b>" + extra +
          " · 0.03% 아래로 <b>" + fmtHours(h03) + "</b> 뒤 · 0까지 " + fmtHours(h0) + " 뒤";
      }
    }
    var flipEl = document.getElementById("sixGlassesFlip");
    if (flipEl) {
      var flip = "";
      if (known) {
        var suffix = known === q.models.length ? "" : " (도수 표기가 있는 " + known + "/" + q.models.length + "곳 기준)";
        if (over03 >= 3) flip = "한 잔만으로 0.03% 이상인 1위가 " + over03 + "곳 — 한 잔이 이미 면허정지 기준입니다" + suffix + ".";
        else if (over03 === 0 && tb >= T_REVOKE) flip = "한 잔은 모두 0.03% 아래(" + lo.toFixed(3) + "~" + hi.toFixed(3) + "%)지만, 6곳의 1위를 한 잔씩 다 따르면 " + tb.toFixed(3) + "% — 면허취소 기준(0.08%) 이상" + suffix + ".";
        else flip = "한 잔은 " + lo.toFixed(3) + "~" + hi.toFixed(3) + "% · 6곳의 1위를 한 잔씩 다 따르면 " + tb.toFixed(3) + "%" + suffix + ".";
      }
      flipEl.textContent = flip;
    }
    var noteEl = document.getElementById("qbarNote");
    if (noteEl) {
      var counts = {}, disp = {}, best = null, bn = 0;
      for (var k = 0; k < q.models.length; k++) {
        var mm = q.models[k];
        var dm = (mm.drink_id && DATA.drinks[mm.drink_id]) ? DATA.drinks[mm.drink_id] : null;
        var key = dm ? ("d:" + mm.drink_id) : (mm.top_name ? ("n:" + String(mm.top_name).replace(/\s+/g, "")) : null);
        if (!key) continue;
        counts[key] = (counts[key] || 0) + 1;
        if (counts[key] === 1) disp[key] = dm ? dm.name : mm.top_name;
        if (counts[key] > bn) { bn = counts[key]; best = disp[key]; }
      }
      var ag = bn >= 2 ? ("6곳 중 " + bn + "곳이 " + best + eulreul(best) + " 1위로 꼽았습니다.") : "6곳의 1위가 모두 갈렸습니다.";
      noteEl.textContent = ag + " 질문을 바꾸면 여섯 잔과 내 잔이 함께 바뀝니다.";
    }
    var qline = document.getElementById("qlineText");
    if (qline) qline.textContent = q.text;
  }

  /* ---- 자동 저장 · URL 동기화 ---- */
  function saveNow() {
    try {
      var c = window.__lastCalc || calc();
      localStorage.setItem(SAVE_KEY, JSON.stringify({ d: drinkSel.value, n: c.n, w: c.w, s: sex, h: c.h, savedAt: Date.now() }));
    } catch (e) {}
  }
  function note(msg, warn) {
    if (!savedNote) return;
    savedNote.hidden = false;
    savedNote.textContent = msg;
    savedNote.className = "saved" + (warn ? " is-warn" : "");
  }
  function loadSaved() {
    try { return JSON.parse(localStorage.getItem(SAVE_KEY) || "null"); } catch (e) { return null; }
  }
  function syncUrl() {
    try {
      var u = new URL(window.location.href);
      u.searchParams.set("q", qSel.value);
      u.searchParams.set("d", drinkSel.value);
      u.searchParams.set("n", String(num(glassesEl, 0)));
      u.searchParams.set("w", String(num(weightEl, 70)));
      u.searchParams.set("s", sex);
      u.searchParams.set("h", String(num(hoursEl, 0)));
      window.history.replaceState(null, "", u.pathname + "?" + u.searchParams.toString() + (u.hash || ""));
    } catch (e) {}
  }
  function changed() {
    userTouched = true;
    syncUrl();
    var c = render();
    saveNow();
    note("자동 저장됨 — 내일 아침 다시 열면 흐른 시간만큼 빼서 보여 드립니다 (지금 " + fmtPct(c.now) + "% · " + c.bandText + ").", false);
    return c;
  }

  /* ---- 입력 이벤트 ---- */
  form.addEventListener("input", function (ev) {
    var t = ev.target;
    if (t === qSel) { renderModels(qSel.value); changed(); return; }
    if (t === hourSlider) { hoursEl.value = String(num(hourSlider, 0)); changed(); return; }
    changed();
  });
  form.addEventListener("change", function () { changed(); });
  qSel.addEventListener("change", function () { renderModels(qSel.value); changed(); });

  Array.prototype.forEach.call(document.querySelectorAll(".step"), function (b) {
    b.addEventListener("click", function () {
      var step = b.getAttribute("data-step"), d = parseFloat(b.getAttribute("data-d"));
      var el = step === "glasses" ? glassesEl : (step === "weight" ? weightEl : hoursEl);
      var min = parseFloat(el.getAttribute("min")), max = parseFloat(el.getAttribute("max"));
      var v = clamp((parseFloat(el.value) || 0) + d, min, max);
      el.value = String(Math.round(v * 100) / 100);
      if (step === "hours" && hourSlider) hourSlider.value = String(Math.min(12, v));
      changed();
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll(".seg-btn"), function (b) {
    b.addEventListener("click", function () {
      sex = b.getAttribute("data-sex");
      Array.prototype.forEach.call(document.querySelectorAll(".seg-btn"), function (x) {
        var on = x === b;
        x.classList.toggle("is-on", on);
        x.setAttribute("aria-checked", on ? "true" : "false");
      });
      changed();
    });
  });

  /* ---- 한 잔 더 / 빼기 (첫 화면 큰 탭 버튼) ---- */
  if (addBtn) addBtn.addEventListener("click", function () {
    var v = clamp((parseFloat(glassesEl.value) || 0) + 1, 0, 30);
    glassesEl.value = String(Math.round(v * 100) / 100);
    changed();
  });
  if (subBtn) subBtn.addEventListener("click", function () {
    var v = clamp((parseFloat(glassesEl.value) || 0) - 1, 0, 30);
    glassesEl.value = String(Math.round(v * 100) / 100);
    changed();
  });

  /* ---- 시동 버튼: 2초 꾹 누르기 ---- */
  var holdTimer = null, holdRaf = null, holdStart = 0, holding = false;
  function holdStep() {
    var t = Math.min(1, (performance.now() - holdStart) / HOLD_MS);
    if (igniteRing) igniteRing.setAttribute("stroke-dashoffset", (HOLD_C * (1 - t)).toFixed(1));
    if (t < 1 && holding) holdRaf = requestAnimationFrame(holdStep);
  }
  function holdBegin(ev) {
    if (ev && ev.preventDefault) ev.preventDefault();
    if (holding) return;
    holding = true;
    holdStart = performance.now();
    if (igniteBtn) { igniteBtn.classList.add("is-holding"); igniteBtn.classList.remove("is-checked"); }
    if (igniteHold) igniteHold.textContent = "누르는 중…";
    holdRaf = requestAnimationFrame(holdStep);
    holdTimer = setTimeout(holdComplete, HOLD_MS);
  }
  function holdEnd() {
    holding = false;
    clearTimeout(holdTimer);
    if (holdRaf) cancelAnimationFrame(holdRaf);
    if (igniteBtn) igniteBtn.classList.remove("is-holding");
    if (igniteRing) igniteRing.setAttribute("stroke-dashoffset", String(HOLD_C));
    if (igniteHold) igniteHold.textContent = "2초 꾹 눌러 점검";
  }
  function holdComplete() {
    holding = false;
    clearTimeout(holdTimer);
    if (holdRaf) cancelAnimationFrame(holdRaf);
    var c = render();
    var ig = igniteInfo(c);
    if (igniteBtn) { igniteBtn.classList.remove("is-holding"); igniteBtn.classList.add("is-checked"); }
    if (igniteRing) igniteRing.setAttribute("stroke-dashoffset", "0");
    if (igniteVerdict) igniteVerdict.textContent = ig.checked;
    if (igniteHold) igniteHold.textContent = "점검 완료";
    window.__igniteChecked = { state: ig.word, pct: fmtPct(c.now), text: ig.checked };
    userTouched = true; syncUrl(); saveNow();
  }
  if (igniteBtn) {
    igniteBtn.addEventListener("pointerdown", holdBegin);
    igniteBtn.addEventListener("pointerup", holdEnd);
    igniteBtn.addEventListener("pointerleave", holdEnd);
    igniteBtn.addEventListener("pointercancel", holdEnd);
    igniteBtn.addEventListener("keydown", function (ev) {
      if ((ev.key === " " || ev.key === "Enter") && !ev.repeat) holdBegin(ev);
    });
    igniteBtn.addEventListener("keyup", function (ev) {
      if (ev.key === " " || ev.key === "Enter") holdEnd();
    });
    igniteBtn.addEventListener("contextmenu", function (ev) { ev.preventDefault(); });
  }

  /* ---- 폰 기울여 시간 흐르기 (DeviceOrientation · 미지원이면 슬라이더만) ---- */
  var tiltSupported = (typeof window.DeviceOrientationEvent !== "undefined");
  var tiltOn = false, tilted = false, lastTiltTick = 0;
  if (tiltSupported && tiltBtn) {
    tiltBtn.hidden = false;
    tiltBtn.addEventListener("click", function () {
      function enable() {
        tiltOn = true;
        tiltBtn.textContent = "기울여 시간 보내기 켜짐 — 폰을 기울이면 시간이 흐릅니다";
        window.addEventListener("deviceorientation", onOrient);
      }
      if (typeof window.DeviceOrientationEvent.requestPermission === "function") {
        window.DeviceOrientationEvent.requestPermission().then(function (res) {
          if (res === "granted") enable();
          else tiltBtn.textContent = "기울기 권한이 거부됨 — 슬라이더를 쓰세요";
        }).catch(function () { tiltBtn.textContent = "기울기를 켤 수 없음 — 슬라이더를 쓰세요"; });
      } else enable();
    });
  }
  function onOrient(ev) {
    var g = Math.abs(ev.gamma || 0), b = ev.beta || 0;
    tilted = g > 25 || b < 20 || b > 110;
  }
  setInterval(function () {
    if (!tiltOn || !tilted) return;
    var now = performance.now();
    if (now - lastTiltTick < 100) return;
    lastTiltTick = now;
    var v = clamp((parseFloat(hoursEl.value) || 0) + 0.1, 0, 48);
    hoursEl.value = String(Math.round(v * 100) / 100);
    if (hourSlider) hourSlider.value = String(Math.min(12, v));
    changed();
  }, 100);

  /* ---- 6곳 잔·카드 클릭 → 내 잔 채우기 ---- */
  var sixGlasses = document.getElementById("sixGlasses");
  function pickDrinkFrom(ev) {
    var b = ev.target.closest ? ev.target.closest(".mg-btn[data-drink], .pick-name[data-drink]") : null;
    if (!b) return false;
    drinkSel.value = b.getAttribute("data-drink");
    if (drinkSel.selectedIndex < 0) return false;
    changed();
    var bench = document.getElementById("calc");
    if (bench && window.innerWidth < 900) bench.scrollIntoView({ behavior: "smooth", block: "start" });
    return true;
  }
  if (sixGlasses) sixGlasses.addEventListener("click", pickDrinkFrom);
  if (sixList) sixList.addEventListener("click", pickDrinkFrom);

  /* ---- 복사 ---- */
  function copyText() {
    var c = render();
    return "어젯잔 — " + c.d.name + " · " + c.n + "잔 · " + c.w + "kg " + (sex === "m" ? "남" : "여") + " · 마신 지 " + c.h + "시간 → 지금 " + fmtPct(c.now) + "% (" + c.bandText + "). 0.03% 아래로 " + fmtHours(c.remain03) + " 뒤, 0으로 " + fmtHours(c.remain0) + " 뒤. Widmark 식 참고값 · 출처: GenRank.com";
  }
  if (copyBtn) copyBtn.addEventListener("click", function () {
    var text = copyText();
    var done = function () { copyBtn.textContent = "복사됨"; setTimeout(function () { copyBtn.textContent = "결과 복사"; }, 1600); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, function () { window.prompt("복사할 문구", text); });
    else window.prompt("복사할 문구", text);
  });

  /* ---- 첫 로드 ---- */
  (function init() {
    window.__eotReady = true;
    var slow = document.getElementById("slowNotice");
    if (slow) slow.hidden = true;
    var sp = new URLSearchParams(window.location.search);
    var hasQuery = sp.toString().length > 0;
    if (hasQuery) {
      if (sp.get("q")) { qSel.value = sp.get("q"); renderModels(qSel.value); }
      if (sp.get("d") && DATA.drinks[sp.get("d")]) drinkSel.value = sp.get("d");
      if (sp.get("n")) glassesEl.value = sp.get("n");
      if (sp.get("w")) weightEl.value = sp.get("w");
      if (sp.get("h")) hoursEl.value = sp.get("h");
      if (sp.get("s") === "f" || sp.get("s") === "m") sex = sp.get("s");
      Array.prototype.forEach.call(document.querySelectorAll(".seg-btn"), function (x) {
        var on = x.getAttribute("data-sex") === sex;
        x.classList.toggle("is-on", on);
        x.setAttribute("aria-checked", on ? "true" : "false");
      });
      render();
      return;
    }
    var saved = loadSaved();
    if (saved && DATA.drinks[saved.d]) {
      var elapsed = saved.h + (Date.now() - saved.savedAt) / 3600000;
      if (elapsed >= 0 && elapsed < 48) {
        drinkSel.value = saved.d;
        glassesEl.value = String(saved.n);
        weightEl.value = String(saved.w);
        hoursEl.value = String(Math.round(elapsed * 10) / 10);
        sex = saved.s === "f" ? "f" : "m";
        Array.prototype.forEach.call(document.querySelectorAll(".seg-btn"), function (x) {
          var on = x.getAttribute("data-sex") === sex;
          x.classList.toggle("is-on", on);
          x.setAttribute("aria-checked", on ? "true" : "false");
        });
        var c = render();
        note("어젯잔: 저장해 둔 잔을 불러왔습니다 — 지금 " + fmtPct(c.now) + "% (" + c.bandText + "). 마신 지 " + (Math.round(elapsed * 10) / 10) + "시간.", false);
        return;
      }
    }
    render();
  })();

  var qFromUrl = (new URLSearchParams(window.location.search)).get("q");
  if (qFromUrl) renderModels(qFromUrl);
})();
