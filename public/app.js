/* 왜 우리만 빠졌지? — AI 답변 역추적기 (의존성 없는 바닐라 JS)
   - 사건 선택(브랜드 × 질문) → /api/trace?render=1 로 같은 SSR 조각을 받아 교체 + 주소 갱신
   - 복사(공유 링크·초안·전체 .md) · 이 사건 저장(localStorage) · 3초 지연 배너 · 25초 타임아웃 · 재시도 */
(function () {
  "use strict";

  var SLOW_MS = 3000;
  var SLOW_TEXT = "GenRank.com 응답을 불러오는 중입니다 — 서버 캐시 확인 중…";
  var TIMEOUT_MS = 25000;
  var savedTimer = null;
  var inflight = null;

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function toast(msg) {
    var el = $("#toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(savedTimer);
    savedTimer = setTimeout(function () { el.classList.remove("show"); }, 2200);
  }

  function armSlowBanner() {
    var el = $("#slow-banner");
    if (!el) return;
    var b = $("b", el);
    if (b) b.textContent = SLOW_TEXT;
    setTimeout(function () { if (inflight) el.hidden = false; }, SLOW_MS);
  }
  function settleSlowBanner() {
    var el = $("#slow-banner");
    if (el) el.hidden = true;
  }

  function rootState() {
    var r = $("#trace-root");
    return {
      brand: (r && r.dataset.brand) || "스타벅스",
      q: (r && r.dataset.q) || "coffee-brands-ko",
      week: (r && r.dataset.week) || ""
    };
  }

  function traceUrl(brand, q, extra) {
    var p = new URLSearchParams();
    if (brand) p.set("brand", brand);
    if (q) p.set("q", q);
    if (extra) Object.keys(extra).forEach(function (k) { p.set(k, extra[k]); });
    return "/api/trace?" + p.toString();
  }

  function updateHead(data) {
    if (data.title) document.title = data.title;
    var d = $('meta[name="description"]');
    if (d && data.description) d.setAttribute("content", data.description);
    var c = $('link[rel="canonical"]');
    if (c && data.canonical) c.setAttribute("href", data.canonical);
    var og = $('meta[property="og:title"]');
    if (og && data.title) og.setAttribute("content", data.title);
    var ogd = $('meta[property="og:description"]');
    if (ogd && data.description) ogd.setAttribute("content", data.description);
    var ogu = $('meta[property="og:url"]');
    if (ogu && data.canonical) ogu.setAttribute("content", data.canonical);
  }

  function showError(err) {
    var main = $("#app");
    if (!main) return;
    var old = $("#client-error");
    if (old) old.remove();
    var box = document.createElement("section");
    box.id = "client-error";
    box.className = "notfound";
    box.setAttribute("role", "alert");
    var h = document.createElement("h1");
    h.textContent = "역추적 결과를 불러오지 못했습니다";
    var p = document.createElement("p");
    p.textContent = (err && err.message) ? err.message : "네트워크 오류가 발생했습니다.";
    var p2 = document.createElement("p");
    p2.textContent = "잠시 뒤 다시 시도해 주세요. 같은 주소를 새로고침해도 됩니다.";
    var b = document.createElement("button");
    b.type = "button";
    b.className = "btn btn-ink";
    b.textContent = "다시 시도";
    b.addEventListener("click", function () { loadCase(rootState().brand, rootState().q, true); });
    box.appendChild(h); box.appendChild(p); box.appendChild(p2); box.appendChild(b);
    main.appendChild(box);
  }

  function loadCase(brand, q, push) {
    if (inflight) inflight.abort();
    var ctrl = new AbortController();
    inflight = ctrl;
    armSlowBanner();
    var timer = setTimeout(function () { ctrl.abort("timeout"); }, TIMEOUT_MS);
    fetch(traceUrl(brand, q, { render: "1" }), { signal: ctrl.signal, headers: { "Accept": "application/json" } })
      .then(function (r) {
        if (!r.ok) {
          return r.json().catch(function () { return {}; }).then(function (j) {
            throw new Error(j.error || ("서버 오류 (HTTP " + r.status + ")"));
          });
        }
        return r.json();
      })
      .then(function (data) {
        if (!data || !data.html) throw new Error("응답 형식이 올바르지 않습니다.");
        var cur = $("#trace-root");
        if (cur) cur.outerHTML = data.html;
        var old = $("#client-error");
        if (old) old.remove();
        updateHead(data);
        if (push !== false) {
          var url = "/q/" + encodeURIComponent(data.q) + (data.brand ? "/" + encodeURIComponent(data.brand) : "");
          history.pushState({ brand: data.brand, q: data.q }, "", url);
        }
        renderSaved();
        var target = $("#trace-root");
        if (target) window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
      })
      .catch(function (err) {
        if (err && (err.name === "AbortError" || err === "timeout")) {
          if (err === "timeout") showError(new Error("응답이 25초를 넘어 중단했습니다. 다시 시도해 주세요."));
        } else {
          showError(err);
        }
      })
      .finally(function () {
        clearTimeout(timer);
        if (inflight === ctrl) inflight = null;
        settleSlowBanner();
      });
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).catch(function () { return legacyCopy(text); });
    }
    return Promise.resolve(legacyCopy(text));
  }
  function legacyCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (e) { /* noop */ }
    document.body.removeChild(ta);
  }

  /* ---------- 이 사건 저장 (localStorage) ---------- */
  var LS_KEY = "wl_saved_cases";

  function readSaved() {
    try {
      var raw = localStorage.getItem(LS_KEY);
      var arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch (e) { return []; }
  }
  function writeSaved(arr) {
    try { localStorage.setItem(LS_KEY, JSON.stringify(arr.slice(0, 30))); } catch (e) { /* noop */ }
  }

  function renderSaved() {
    var box = $("#saved-cases");
    if (!box) return;
    var arr = readSaved();
    if (!arr.length) {
      box.innerHTML = '<p class="saved-empty">저장한 사건이 없습니다 — ‘이 사건 저장’을 누르면 브라우저에 남습니다.</p>';
      return;
    }
    box.innerHTML = "";
    arr.forEach(function (it, idx) {
      var span = document.createElement("span");
      span.className = "saved-item";
      var a = document.createElement("a");
      a.href = "/q/" + encodeURIComponent(it.q) + "/" + encodeURIComponent(it.brand);
      a.textContent = it.brand + " × " + (it.qtext || it.q);
      var meta = document.createElement("span");
      meta.textContent = (it.week || "") + (typeof it.omitted === "number" ? " · " + it.omitted + "/" + it.total + " 누락" : "");
      var rm = document.createElement("button");
      rm.type = "button";
      rm.setAttribute("aria-label", "저장한 사건 지우기");
      rm.textContent = "×";
      rm.addEventListener("click", function () {
        var next = readSaved();
        next.splice(idx, 1);
        writeSaved(next);
        renderSaved();
      });
      span.appendChild(a); span.appendChild(meta); span.appendChild(rm);
      box.appendChild(span);
    });
  }

  function saveCurrentCase() {
    var st = rootState();
    var root = $("#trace-root");
    var qtextEl = $("#question-select");
    var qtext = "";
    if (qtextEl && qtextEl.selectedOptions && qtextEl.selectedOptions[0]) qtext = qtextEl.selectedOptions[0].textContent;
    var verdictEl = $(".verdict-num");
    var m = qtextEl ? null : null;
    var h = $("#verdict-h");
    var omitted = null, total = null;
    if (h) {
      var txt = h.textContent || "";
      var mm = txt.match(/AI\s*(\d+)\s*곳\s*중\s*(\d+)\s*곳이/);
      if (mm) { total = parseInt(mm[1], 10); omitted = parseInt(mm[2], 10); }
      var m2 = txt.match(/AI\s*(\d+)\s*곳\s*모두가/);
      if (!mm && m2) { total = parseInt(m2[1], 10); omitted = txt.indexOf("넣었습니다") >= 0 ? 0 : total; }
    }
    var arr = readSaved().filter(function (x) { return !(x.brand === st.brand && x.q === st.q); });
    arr.unshift({ brand: st.brand, q: st.q, qtext: qtext, week: st.week, omitted: omitted, total: total, ts: Date.now() });
    writeSaved(arr);
    renderSaved();
    toast("이 사건을 저장했습니다 — 다음에 이 브라우저에서 바로 열 수 있습니다.");
  }

  /* ---------- 클릭 액션 (이벤트 위임) ---------- */
  document.addEventListener("click", function (ev) {
    var actEl = ev.target.closest ? ev.target.closest("[data-action]") : null;
    if (actEl) {
      var action = actEl.getAttribute("data-action");
      if (action === "copy-link") {
        ev.preventDefault();
        var st = rootState();
        var url = actEl.getAttribute("data-url") || (location.origin + "/?" + new URLSearchParams({ brand: st.brand, q: st.q }).toString());
        copyText(url).then(function () { toast("공유 링크를 복사했습니다"); });
        return;
      }
      if (action === "copy-brief") {
        ev.preventDefault();
        var i = actEl.getAttribute("data-brief");
        var ta = document.querySelector('.brief-raw[data-brief="' + i + '"]');
        if (ta) copyText(ta.value).then(function () { toast("초안을 복사했습니다 — 그대로 붙여넣어 쓰세요"); });
        return;
      }
      if (action === "copy-md") {
        ev.preventDefault();
        var s2 = rootState();
        var btn = actEl;
        btn.disabled = true;
        fetch(traceUrl(s2.brand, s2.q, { format: "md", inline: "1" }))
          .then(function (r) { if (!r.ok) throw new Error("초안을 불러오지 못했습니다."); return r.text(); })
          .then(function (t) { return copyText(t); })
          .then(function () { toast("전체 초안(.md)을 복사했습니다"); })
          .catch(function (e) { toast(e.message || "복사하지 못했습니다"); })
          .finally(function () { btn.disabled = false; });
        return;
      }
      if (action === "save-case") {
        ev.preventDefault();
        saveCurrentCase();
        return;
      }
      if (action === "retry") {
        ev.preventDefault();
        var s3 = rootState();
        loadCase(s3.brand, s3.q, false);
        return;
      }
    }
    // 같은 사이트 안의 사건 링크(칩·다른 브랜드 카드·저장 목록)는 페이지 이동 없이 교체
    var a = ev.target.closest ? ev.target.closest("a[href]") : null;
    if (a && !ev.metaKey && !ev.ctrlKey && !ev.shiftKey && !ev.altKey) {
      var href = a.getAttribute("href") || "";
      if (href.indexOf("/?") === 0) {
        try {
          var u = new URL(href, location.origin);
          if (u.origin === location.origin) {
            ev.preventDefault();
            loadCase(u.searchParams.get("brand") || "", u.searchParams.get("q") || "", true);
          }
        } catch (e) { /* noop */ }
      } else if (href.indexOf("/q/") === 0) {
        var segs = href.split("?")[0].split("/").filter(Boolean);
        if (segs[0] === "q" && segs[1]) {
          try {
            ev.preventDefault();
            loadCase(segs[2] ? decodeURIComponent(segs[2]) : "", decodeURIComponent(segs[1]), true);
          } catch (e2) { /* noop */ }
        }
      }
    }
  });

  document.addEventListener("submit", function (ev) {
    var f = ev.target;
    if (f && f.id === "case-form") {
      ev.preventDefault();
      var brand = (f.querySelector("#brand-input") || {}).value || "";
      var q = (f.querySelector("#question-select") || {}).value || "coffee-brands-ko";
      loadCase(brand.trim(), q, true);
    }
  });

  function stateFromLocation() {
    var m = location.pathname.match(/^\/q\/([^\/]+)(?:\/([^\/]+))?\/?$/);
    if (m) {
      return { brand: m[2] ? decodeURIComponent(m[2]) : "", q: decodeURIComponent(m[1]) };
    }
    var p = new URLSearchParams(location.search);
    return { brand: p.get("brand") || "", q: p.get("q") || "coffee-brands-ko" };
  }

  window.addEventListener("popstate", function () {
    var st = stateFromLocation();
    loadCase(st.brand, st.q, false);
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { renderSaved(); });
  } else {
    renderSaved();
  }
})();
