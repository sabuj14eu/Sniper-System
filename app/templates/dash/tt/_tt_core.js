{% raw %}
  // ── TRADING TERMINAL · core: helpers, the one state reading, dialogs ───────────────────────────────────────────
  // Every file of this page shares this one closure. Nothing here writes to the page with unescaped server text:
  // el() sets textContent, and esc() is used in the one place a string of HTML is built (the chart legend).
  var CFG = JSON.parse(document.getElementById('cfg').textContent), LW = window.LightweightCharts, P = CFG.prefix, UID = String(CFG.uid || 0);
  var UP = '#26a69a', DOWN = '#ef5350', BLUE = '#5b9cf6', AMBER = '#eab308', GREY = '#6b7280', VIOLET = '#a78bfa';
  var TFS = ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1', 'W1'], TF_SEC = {M1: 60, M5: 300, M15: 900, M30: 1800, H1: 3600, H4: 14400, D1: 86400, W1: 604800};
  var FINAL = {CONFIRMED: 1, PARTIAL: 1, REJECTED: 1, REFUSED: 1, EXPIRED: 1, NOT_EXECUTED: 1};
  // 5.312: "a phone" is a narrow screen OR a touch screen with no height (a phone on its side); the style sheet uses the same rule
  var PHONE = window.matchMedia('(max-width: 899px), (max-height: 520px) and (pointer: coarse)');
  var wide = {addEventListener: function (t, f) { if (PHONE.addEventListener) PHONE.addEventListener(t, f); }};
  Object.defineProperty(wide, 'matches', {get: function () { return !PHONE.matches; }});

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(text, cls, fn, title) { var b = el('button', cls, text); b.type = 'button'; if (title) b.title = title; if (fn) b.addEventListener('click', fn); return b; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  function setText(e, t) { if (e && e.textContent !== t) e.textContent = t; }
  function setCls(e, c) { if (e && e.className !== c) e.className = c; }
  function now() { return performance.now(); }
  function lsGet(k, d) { try { var v = JSON.parse(localStorage.getItem(k) || 'null'); return v == null ? d : v; } catch (e) { return d; } }
  function lsSet(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function uuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    var b = new Uint8Array(16); crypto.getRandomValues(b); b[6] = (b[6] & 15) | 64; b[8] = (b[8] & 63) | 128;
    var h = Array.prototype.map.call(b, function (x) { return (x < 16 ? '0' : '') + x.toString(16); }).join('');
    return h.slice(0, 8) + '-' + h.slice(8, 12) + '-' + h.slice(12, 16) + '-' + h.slice(16, 20) + '-' + h.slice(20);
  }

  // ── numbers: a value that is not known is "—", never 0 ──────────────────────────────────────────────────────
  function isNum(v) { return typeof v === 'number' && isFinite(v); }
  function fPrice(v, d) { return isNum(v) ? v.toFixed(d == null ? 2 : d) : '—'; }
  function fMoney(v) { return isNum(v) ? v.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}) : '—'; }
  function fSigned(v) { return isNum(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + fMoney(Math.abs(v)) : '—'; }
  function fVol(v) { if (!isNum(v)) return '—'; var s = v.toFixed(3); return s.charAt(s.length - 1) === '0' ? s.slice(0, -1) : s; }
  function fPct(v, d) { return isNum(v) ? v.toFixed(d == null ? 2 : d) + '%' : '—'; }
  function fInt(v) { return isNum(v) ? String(Math.round(v)) : '—'; }
  function fAge(s) { if (!isNum(s)) return '—'; s = Math.max(0, s); return s < 120 ? Math.round(s) + ' s' : s < 7200 ? Math.round(s / 60) + ' min' : s < 172800 ? Math.round(s / 3600) + ' h' : Math.round(s / 86400) + ' d'; }
  function arrow(v) { return !isNum(v) || v === 0 ? '' : v > 0 ? 'up' : 'down'; }
  // Broker SERVER time: the seconds are printed as they are (as if they were UTC), never converted.
  function fSrv(t, short) { if (!isNum(t) || t <= 0) return '—'; var s = new Date(t * 1000).toISOString(); return short ? s.slice(5, 10) + ' ' + s.slice(11, 19) : s.slice(0, 10) + ' ' + s.slice(11, 19); }
  // The platform's own clock (every *_at): UTC, and it says so.
  function fUtc(iso) { if (!iso) return '—'; var d = new Date(iso); return isNaN(d) ? '—' : d.toISOString().slice(5, 10) + ' ' + d.toISOString().slice(11, 19) + ' UTC'; }
  function lvl(v) { return isNum(v) && v !== 0 ? v : null; }          // a stop of 0 at the broker means "none"
  function parseNum(s) { s = String(s == null ? '' : s).trim().replace(',', '.'); if (s === '') return null; var v = Number(s); return isFinite(v) ? v : NaN; }

  // An answer of the server. A refusal with words (HTTP 4xx carrying {"ok": false, "error": …}) is handed on as an
  // answer, because it IS one; everything else that is not 2xx is thrown, with the server's own words when it gave any.
  function check(r) {
    if (r.redirected || r.status === 401) { var e1 = new Error('signed out — open the site and sign in again'); e1.code = 401; throw e1; }
    if (r.ok) return r.json();
    return r.json().catch(function () { return null; }).then(function (j) {
      if (j && j.ok === false && r.status >= 400 && r.status < 500) return j;
      var words = j && typeof j.error === 'string' ? j.error : j && typeof j.detail === 'string' ? j.detail : 'the server answered HTTP ' + r.status;
      var e = new Error(r.status === 404 ? 'The Trading Terminal is switched off on this server.' : words); e.code = r.status; throw e;
    });
  }
  function getJSON(url) { return fetch(url, {credentials: 'same-origin', headers: {'Accept': 'application/json'}}).then(check); }
  function postJSON(url, body) { return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-TT': '1'}, body: JSON.stringify(body || {}), credentials: 'same-origin'}).then(check); }

  // ── what this browser remembers (per user): layout, chart symbol per account. Never an account number or a price ──
  var UI = Object.assign({sym: {}, tf: 'M15', bottomH: null, tab: 'pos', days: 7, mw: true}, lsGet('bb-tt-ui.' + UID, {}));
  if (TFS.indexOf(UI.tf) < 0) UI.tf = 'M15';
  function keepUI() { lsSet('bb-tt-ui.' + UID, UI); }

  // ── the state: ONE reading at a time, the newest answer and when it arrived ─────────────────────────────────
  var A = {id: null}, ST = null, POLL = {busy: false, fails: 0, okAt: null, startAt: now(), err: '', off: false, timer: null};
  function acct() { if (ST && ST.account) return ST.account; for (var i = 0; i < CFG.accounts.length; i++) if (CFG.accounts[i].id === A.id) return CFG.accounts[i]; return null; }
  function flags() { return (ST && ST.flags) || CFG.flags || {}; }
  function silentFor() { return (now() - (POLL.okAt == null ? POLL.startAt : POLL.okAt)) / 1000; }   // seconds without an answer
  function noAnswer() { return POLL.fails >= 3 || (POLL.okAt != null && silentFor() > 6); }
  function spec(sym) { return (ST && ST.symbols && ST.symbols[sym]) || null; }
  function quote(sym) { return (ST && ST.quotes && ST.quotes[sym]) || null; }
  function digitsOf(sym) { var s = spec(sym), q = quote(sym); if (s && isNum(s.digits)) return s.digits; if (q && isNum(q.digits)) return q.digits; return 2; }
  function ccy() { var a = acct(); return (ST && ST.info && ST.info.currency) || (a && a.currency) || ''; }
  // Why an order cannot be sent now, in words ('' = it can). `newExposure`: opening or placing, which the emergency stop also blocks.
  function whyNot(newExposure) {
    var a = acct(), f = flags();
    if (!a) return 'no account is selected';
    if (noAnswer()) return 'no answer from the server — what is shown may be old';
    if (!ST) return 'the first reading has not arrived yet';
    if (!f.execution) return 'Order sending is switched off on this server.';
    if (newExposure && a.emergency_stop) return 'EMERGENCY STOP is on: no new order can be placed.';
    if (!a.can_trade) return a.cannot_trade_reason || (a.link !== 'LIVE' ? 'the link to the broker is ' + a.link : 'the server says this account cannot trade now');
    return '';
  }

  function poll() {
    if (document.hidden || POLL.busy || POLL.off || A.id == null) return;
    POLL.busy = true; var id = A.id;
    getJSON(P + '/state.json?account=' + encodeURIComponent(id)).then(function (s) {
      if (id !== A.id) return;
      if (!s || s.ok === false || !s.account) { POLL.fails++; POLL.err = (s && s.error) || 'the answer was not a state'; return; }
      POLL.fails = 0; POLL.err = ''; POLL.okAt = now(); ST = s; onState();
    }).catch(function (e) {
      if (id !== A.id) return;
      POLL.fails++; POLL.err = String(e.message || e);
      if (e.code === 404) { POLL.off = true; moduleOff(); }
    }).then(function () { POLL.busy = false; renderLive(); });
  }
  function loop() { clearTimeout(POLL.timer); poll(); POLL.timer = setTimeout(loop, POLL.fails >= 3 ? 5000 : 1000); }
  // The module was switched off while this page was open: nothing is read any more and only the sentence is shown.
  function moduleOff() {
    POLL.off = true; clearTimeout(POLL.timer); clearTimeout(CH.timer); dlgClose(true);
    var w = el('div', 'blank'), d = el('div'); d.appendChild(el('h1', null, 'The Trading Terminal is switched off on this server.'));
    var p = el('p'), a = el('a', null, '‹ Back to the dashboard'); a.href = '/dashboard'; p.appendChild(a); d.appendChild(p); w.appendChild(d);
    document.body.classList.add('off'); document.body.appendChild(w);
  }
  // A new state arrived: every part of the page reads it.
  function onState() {
    if (!CH.sym) { var w = (ST.watch || []), saved = UI.sym[A.id]; setSymbol(saved || w[0] || '', true); }
    panelsRender(); watchRender(); tabsRender(); chartOnState(); ticketOnState(); flowsOnState();
  }
  // Once a second, with or without an answer: the ages and the "no answer" marker keep counting.
  function renderLive() { if (POLL.off) return; panelsRender(); watchRender(); tabsRender(); chartInfo(); sideRender(); }

  function setAccount(id) {
    if (id === A.id) return;
    A.id = id; ST = null; POLL.fails = 0; POLL.okAt = null; POLL.startAt = now(); POLL.err = '';
    try { history.replaceState(null, '', P + '?account=' + encodeURIComponent(id)); } catch (e) {}
    ticketClose(true); dlgClose(true); histReset(); statsReset(); CH.sym = ''; chartClear('reading the account…');
    panelsRender(); watchRender(); tabsRender(); loop();
  }

  // ── dialogs: Esc closes, Enter in a field does nothing, a click outside does nothing ────────────────────────
  var DLG = null;
  function dlgOpen(title, label) {
    dlgClose(true);
    var m = $('modal'), box = el('div', 'dlg'); box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', label || title);
    var head = el('div', 'tk-head'), body = el('div', 'tk-body'), foot = el('div', 'tk-foot'), x = btn('✕', 'mini', function () { dlgClose(); }); x.setAttribute('aria-label', 'close (Esc)');
    head.appendChild(el('b', null, title)); head.appendChild(x); box.appendChild(head); box.appendChild(body); box.appendChild(foot);
    m.textContent = ''; m.appendChild(box); m.classList.remove('hide');
    DLG = {box: box, body: body, foot: foot, back: document.activeElement, lock: null, onClose: null};
    return DLG;
  }
  function dlgClose(force) {
    if (!DLG) return;
    if (!force && DLG.lock && DLG.lock()) return;
    var d = DLG; DLG = null; $('modal').classList.add('hide'); $('modal').textContent = '';
    if (d.onClose) d.onClose();
    try { if (d.back && d.back.focus) d.back.focus(); } catch (e) {}
  }
  function confirmDlg(title, lines, okText, danger, fn, withReason) {
    var d = dlgOpen(title), reason = null, err = el('div', 'msg err hide');
    lines.forEach(function (t) { d.body.appendChild(el('p', null, t)); });
    if (withReason) { var f = el('label', 'f'); f.appendChild(el('span', null, 'Reason (optional)')); reason = el('input'); reason.type = 'text'; reason.maxLength = 200; reason.style.textAlign = 'left'; f.appendChild(reason); d.body.appendChild(f); }
    d.body.appendChild(err);
    var ok = btn(okText, 'submit' + (danger ? ' sell' : ''), function () {
      ok.disabled = true; err.classList.add('hide');
      fn(reason ? reason.value.trim() : '').then(function () { dlgClose(true); }).catch(function (e) { ok.disabled = false; err.textContent = String(e.message || e); err.classList.remove('hide'); });
    });
    d.foot.appendChild(btn('Cancel', null, function () { dlgClose(); })); d.foot.appendChild(ok);
    (reason || d.foot.firstChild).focus();
    return d;
  }
  // Popovers (symbol list, indicators): one at a time, placed under their button.
  function popOpen(id, anchor) {
    ['pop-sym', 'pop-ind'].forEach(function (p) { if (p !== id) $(p).classList.add('hide'); });
    var p = $(id); if (!p.classList.contains('hide')) { p.classList.add('hide'); return false; }
    p.classList.remove('hide'); var r = anchor.getBoundingClientRect();
    p.style.left = Math.max(6, Math.min(r.left, window.innerWidth - 346)) + 'px'; p.style.top = (r.bottom + 4) + 'px';
    p.style.maxHeight = Math.max(200, window.innerHeight - r.bottom - 14) + 'px';
    return true;
  }
  function popsClose() { var any = false; ['pop-sym', 'pop-ind'].forEach(function (p) { if (!$(p).classList.contains('hide')) { $(p).classList.add('hide'); any = true; } }); return any; }
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      if (DLG) { dlgClose(); e.preventDefault(); return; }
      if (popsClose()) return;
      if (drawEscape()) return;
      if (ticketIsOpen()) { ticketClose(); return; }
      if (!wide.matches && !$('mw').classList.contains('shut')) { mwShow(false); }
      return;
    }
    // Enter in a field never sends anything: only a deliberate press on a button does.
    if (e.key === 'Enter' && e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT')) { e.preventDefault(); return; }
    if ((e.key === 'Delete' || e.key === 'Backspace') && !(e.target && /INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) && !DLG) drawDeleteSelected();
  });
  document.addEventListener('mousedown', function (e) {
    ['pop-sym', 'pop-ind'].forEach(function (p) { var n = $(p); if (!n.classList.contains('hide') && !n.contains(e.target) && !$(p === 'pop-sym' ? 'sym-btn' : 'ind-btn').contains(e.target)) n.classList.add('hide'); });
    if (!$('mw-add').contains(e.target)) $('mw-res').classList.add('hide');
  });
  document.querySelectorAll('[data-close]').forEach(function (b) { b.addEventListener('click', function () { $(b.dataset.close).classList.add('hide'); }); });

  // The broker's own symbol list, searched as it is typed. One question at a time; an older answer is dropped.
  function symSearcher(cb) {
    var seq = 0, t = null;
    return function (q) {
      clearTimeout(t); var my = ++seq; q = String(q || '').trim();
      if (!q || A.id == null) { cb(null, q); return; }
      t = setTimeout(function () {
        getJSON(P + '/symbols.json?account=' + encodeURIComponent(A.id) + '&q=' + encodeURIComponent(q)).then(function (d) { if (my !== seq) return; if (!d || d.ok === false) cb([], q, (d && d.error) || 'no list in the answer'); else cb(d.symbols || [], q); })
          .catch(function (e) { if (my === seq) cb([], q, String(e.message || e)); });
      }, 250);
    };
  }

  function start() {
    if (!LW) { $('veil-text').textContent = 'The chart library did not load from this server. Reload the page.'; }
    var ids = CFG.accounts.map(function (a) { return a.id; });
    A.id = ids.indexOf(CFG.account_id) >= 0 ? CFG.account_id : ids[0];
    panelsInit(); tabsInit(); ticketInit(); drawInit(); if (LW) chartInit(); if (LW) liveSchedule(500); sideInit();
    panelsRender(); watchRender(); tabsRender();
    document.addEventListener('visibilitychange', function () { if (!document.hidden) { loop(); barsKick(); } });
    setInterval(function () { if (!document.hidden) renderLive(); }, 1000);
    loop();
  }
{% endraw %}
