{% raw %}
  // ── TRADING TERMINAL · the chart: broker bars, indicators, trading lines ─────────────────────────────────────
  // Bar times are the BROKER'S SERVER TIME. The chart library prints a timestamp as UTC, so the seconds are handed
  // to it unchanged and the axis reads exactly what the broker gave; the corner says "server time".
  var CH = {chart: null, candle: null, marks: null, sym: '', tf: UI.tf, bars: [], sig: '', fit: true, seq: 0, busy: false, timer: null,
            plots: [], lines: {}, zones: [], plan: null, fib: null, setups: null, zz: null, zzm: null, sm: null, shown: null, age: null, gotAt: null, waiting: false, err: '', lastVis: null, redraw: function () {}, hover: null, freshAt: null};
  // 5.317: the chart's newest end, read four times a second (`live.json`). `okAt`: when a reading last agreed with or moved the chart's end.
  var LV = {busy: false, timer: null, sig: '', src: null, tick: null, okAt: null, indAt: 0, indTimer: null, book: null, bookState: '', bookAge: null, bookAt: null, bookWanted: false, onBook: null};
  var LIVE_MS = 250, LIVE_FRESH_S = 3, STALE_ROW_S = 15, FRESH_WAIT_MS = 5000;
  var EMA_COL = ['#f59e0b', '#38bdf8', '#c084fc', '#f472b6'], SMA_COL = ['#e2e8f0', '#94a3b8'];
  var IND_DEF = {ema: [{on: false, p: 20}, {on: false, p: 50}, {on: false, p: 100}, {on: false, p: 200}], sma: [{on: false, p: 50}, {on: false, p: 200}],
                 bb: {on: false, p: 20, k: 2}, vwap: {on: false}, st: {on: false, p: 10, k: 3}, vol: {on: false},
                 atr: {on: false, p: 14}, rsi: {on: false, p: 14}, macd: {on: false, f: 12, s: 26, g: 9},
                 sw: {on: false, n: 3}, bos: {on: false}, fvg: {on: false}, ob: {on: false}, lq: {on: false}, sr: {on: false},
                 plan: {on: true, sl: 1.5, tp1: 1, tp2: 1.8}, news: {on: true}, zz: {on: false}, fib: {on: false}, sm: {on: false}, zzm: {on: true, d: 12, v: 5, s: 3}};   // 5.313: the plan and the news circles are ON until switched off
  var IND = (function () {
    var saved = lsGet('bb-tt-ind.' + UID, {}) || {}, out = JSON.parse(JSON.stringify(IND_DEF));
    Object.keys(out).forEach(function (k) {
      var s = saved[k]; if (!s || typeof s !== 'object') return;
      if (Array.isArray(out[k])) out[k].forEach(function (d, i) { if (s[i] && typeof s[i] === 'object') { d.on = !!s[i].on; if (isNum(s[i].p)) d.p = s[i].p; } });
      else Object.keys(out[k]).forEach(function (f) { if (f === 'on') out[k].on = !!s.on; else if (isNum(s[f])) out[k][f] = s[f]; });
    });
    return out;
  })();
  function linkLive() { var a = acct(); return !!(ST && a && a.link === 'LIVE' && !noAnswer()); }
  function veil(text) { $('veil').classList.toggle('hide', !text); $('veil-text').textContent = text || ''; }
  function lineOpt(color, extra) { return Object.assign({color: color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false}, extra || {}); }

  function chartInit() {
    var chart = LW.createChart($('chart'), {autoSize: true,
      layout: {background: {color: '#131722'}, textColor: '#9aa0ae', fontSize: 11, attributionLogo: true, panes: {separatorColor: '#2a3040', enableResize: true}},
      grid: {vertLines: {color: '#1c2230'}, horzLines: {color: '#1c2230'}}, crosshair: {mode: 0},
      rightPriceScale: {borderColor: '#2a3040'}, timeScale: {borderColor: '#2a3040', timeVisible: true, secondsVisible: false, rightOffset: 6},
      handleScale: {axisPressedMouseMove: true}, kineticScroll: {touch: true, mouse: false}});
    CH.chart = chart;
    CH.candle = chart.addSeries(LW.CandlestickSeries, {upColor: UP, downColor: DOWN, borderVisible: false, wickUpColor: UP, wickDownColor: DOWN, priceLineVisible: false}, 0);
    CH.marks = LW.createSeriesMarkers(CH.candle, []);
    CH.candle.attachPrimitive(overlayPrimitive());
    chart.subscribeCrosshairMove(function (p) { CH.hover = p && p.time != null ? p.time : null; legend(CH.hover); });
    chart.subscribeClick(function (p) {
      if (!p || !p.point || (p.paneIndex != null && p.paneIndex !== 0)) return;
      var price = CH.candle.coordinateToPrice(p.point.y);
      if (ticketArmed()) { if (price != null) ticketFill(price); return; }
      if (newsClick(p.point.x, p.point.y)) return;                        // 5.314: a click on a news circle opens its events
      drawSelectAt(p.point.x, p.point.y);
    });
    TFS.forEach(function (t) {
      var b = btn(t, t === CH.tf ? 'on' : null, function () {
        if (CH.tf === t) return; CH.tf = t; UI.tf = t; keepUI();
        document.querySelectorAll('#tfs button').forEach(function (x) { x.classList.toggle('on', x.dataset.tf === t); x.setAttribute('aria-pressed', x.dataset.tf === t ? 'true' : 'false'); });
        barsLoad(true);
      }); b.dataset.tf = t; b.setAttribute('aria-pressed', t === CH.tf ? 'true' : 'false'); $('tfs').appendChild(b);
    });
    $('auto').addEventListener('click', autoFit);
    $('ind-btn').addEventListener('click', function () { if (popOpen('pop-ind', $('ind-btn'))) indMenu(); });
    $('legend').addEventListener('click', function (e) {
      if (!e.target || !e.target.getAttribute) return;
      if (e.target.getAttribute('data-note')) noteOpen();
      if (e.target.getAttribute('data-setups')) { if (!wide.matches) mview('trade'); setTab('setups'); }      // 5.315: the panel first, so the tab strip can be measured
    });
    indBuild();
  }
  function chartClear(text) {
    CH.seq++; CH.busy = false; clearTimeout(CH.timer); CH.bars = []; CH.sig = ''; CH.fit = true; CH.age = null; CH.err = ''; CH.waiting = false; CH.shown = null; liveReset();
    if (CH.chart) { CH.candle.setData([]); indCompute(); tradeLines(); legend(null); }
    setText($('sym-btn'), (CH.sym || '—') + ' ▾'); veil(text || ''); chartInfo();
  }
  // The chart's symbol. Remembered per account in this browser.
  function setSymbol(sym, quiet) {
    CH.sym = String(sym || '');
    if (A.id != null && CH.sym && !quiet) { UI.sym[A.id] = CH.sym; keepUI(); }
    setText($('sym-btn'), (CH.sym || '—') + ' ▾'); document.title = (CH.sym ? CH.sym + ' — ' : '') + 'Trading Terminal';
    ticketFollow();                                                     // 5.314: an open ticket goes to the chart's symbol
    drawLoad(); barsLoad(true); watchRender(); tradeLines(); newsLoad(false);
  }

  // ── reading the bars: the WHOLE series every 2 s while the link is LIVE, else every 10 s; one request at a time.
  // 5.317: while the newest end arrives by itself (liveLoad, below) the whole series is read every 10 s only, and a
  // chart that was just opened is read every 400 ms until the service's first fresh bars are there. ───────────────
  function liveFresh() { return LV.okAt != null && (now() - LV.okAt) / 1000 <= LIVE_FRESH_S; }
  function freshWait() { return CH.freshAt != null && now() - CH.freshAt < FRESH_WAIT_MS; }
  function barsSchedule() { clearTimeout(CH.timer); CH.timer = setTimeout(function () { barsLoad(false); }, !linkLive() ? 10000 : freshWait() ? 400 : liveFresh() ? 10000 : 2000); }
  function barsKick() { if (CH.chart && CH.sym && !CH.busy) barsLoad(false); liveLoad(); }
  function barsLoad(fresh) {
    clearTimeout(CH.timer);
    if (!CH.chart || POLL.off) return;
    if (!CH.sym || A.id == null) { chartClear(ST ? 'Market Watch is empty. Add a symbol to see its chart.' : 'reading the account…'); return; }
    if (fresh) { CH.seq++; CH.busy = false; CH.bars = []; CH.sig = ''; CH.fit = true; CH.age = null; CH.err = ''; CH.shown = null; CH.freshAt = now(); liveReset(); CH.candle.setData([]); indCompute(); legend(null); veil('reading ' + CH.sym + ' ' + CH.tf + '…'); }
    if (document.hidden) return;
    if (CH.busy) { barsSchedule(); return; }
    var my = CH.seq; CH.busy = true;
    getJSON(P + '/bars.json?account=' + encodeURIComponent(A.id) + '&symbol=' + encodeURIComponent(CH.sym) + '&tf=' + CH.tf).then(function (d) {
      if (my !== CH.seq) return;
      if (!d || d.ok === false) { CH.err = (d && d.error) || 'the answer held no bars'; if (!CH.bars.length) veil(CH.sym + ' ' + CH.tf + ' — NOT READ. ' + CH.err); return; }
      CH.err = ''; CH.waiting = !!d.waiting;
      var age = isNum(d.age_s) ? d.age_s : null;
      // 5.317: bars kept from an EARLIER look at this chart are not drawn first and then replaced a second later (a jump):
      // for up to 5 s the page waits for the service's fresh ones. After that the old ones are drawn, with their age.
      if (!CH.bars.length && linkLive() && freshWait() && age !== null && age > STALE_ROW_S && (d.bars || []).length) { veil('reading ' + CH.sym + ' ' + CH.tf + ' — waiting for fresh bars from the service…'); return; }
      if (age !== null && age <= STALE_ROW_S) CH.freshAt = null;
      CH.age = age; CH.gotAt = now(); applyBars(d.bars || []);
    }).catch(function (e) {
      if (my !== CH.seq) return; CH.err = String(e.message || e);
      if (!CH.bars.length) veil(CH.sym + ' ' + CH.tf + ' — NOT READ. ' + CH.err);
    }).then(function () { if (my !== CH.seq) return; CH.busy = false; chartInfo(); planTick(); barsSchedule(); });
  }
  function cv(b) { return {time: b.time, open: b.open, high: b.high, low: b.low, close: b.close}; }
  function sameBar(a, b) { return a.time === b.time && a.open === b.open && a.high === b.high && a.low === b.low && a.close === b.close && a.volume === b.volume; }
  function applyBars(raw) {
    var nb = [], last = -Infinity, i, r;
    for (i = 0; i < raw.length; i++) {
      r = raw[i];
      if (!r || !isNum(r[0]) || r[0] <= last || !isNum(r[1]) || !isNum(r[2]) || !isNum(r[3]) || !isNum(r[4])) continue;   // a row that is not a bar is dropped, never mended
      nb.push({time: r[0], open: r[1], high: r[2], low: r[3], close: r[4], volume: isNum(r[5]) ? r[5] : null}); last = r[0];
    }
    var n = nb.length, old = CH.bars, o = old.length;
    if (!n) {
      if (o) { CH.bars = []; CH.sig = ''; CH.candle.setData([]); indCompute(); legend(null); }
      veil(CH.waiting ? 'Asked the bridge for ' + CH.sym + ' ' + CH.tf + ' bars. Nothing has arrived yet.' : 'The broker gave no bars for ' + CH.sym + ' ' + CH.tf + '.'); return;
    }
    veil('');
    var t2 = nb[n - 1], t1 = n > 1 ? nb[n - 2] : t2, sig = [n, nb[0].time, t1.time, t1.close, t2.time, t2.open, t2.high, t2.low, t2.close, t2.volume].join('|');
    if (sig === CH.sig) return;                                         // nothing changed: nothing is redrawn
    fmtDigits();
    // 5.317: the answer is laid over what is drawn BY TIME. The service sends the newest 500 bars, so with every new bar
    // the first one changes; compared by position, that redrew the whole series every time (and once a bar had been
    // added by liveApply it always would). Where every bar both hold, but the newest two, is drawn as the answer has
    // it, only the end is touched. And an answer that is OLDER than the drawn end does not step the candle back.
    var off = o && !CH.fit && o <= 6000 ? barAt(old, nb[0].time) : -1, m = off >= 0 ? o - off : -1;      // m: drawn bars the answer overlaps
    var same = n >= 3 && m >= n - 1 && m <= n + 2, cmp = Math.min(n, m) - 2;
    for (i = 0; i < cmp && same; i++) same = sameBar(nb[i], old[off + i]);
    if (same) {
      if (!(m > n || (liveFresh() && nb[n - 1].time <= old[o - 1].time))) {
        var redo = false;
        for (i = Math.max(0, cmp); i < n; i++) {
          if (off + i < old.length) { if (!sameBar(nb[i], old[off + i])) { if (off + i < old.length - 1) redo = true; old[off + i] = nb[i]; if (!redo) CH.candle.update(cv(nb[i])); } }
          else { old.push(nb[i]); if (!redo) CH.candle.update(cv(nb[i])); }
        }
        if (redo) CH.candle.setData(old.map(cv));                         // a bar before the last one changed (its final values): the library takes that only as a whole series
      }
      CH.sig = sig; indCompute();
    } else { CH.candle.setData(nb.map(cv)); CH.bars = nb; CH.sig = sig; LV.sig = ''; indCompute(); }
    if (CH.fit) { CH.fit = false; autoFit(); }
    legend(CH.hover); tradeLines(); CH.redraw();
  }
  function fmtDigits() { var d = digitsOf(CH.sym); if (d !== CH.digits) { CH.digits = d; CH.candle.applyOptions({priceFormat: {type: 'price', precision: d, minMove: Math.pow(10, -d)}}); } }
  function barAt(b, t) { var lo = 0, hi = b.length - 1; while (lo <= hi) { var mid = (lo + hi) >> 1; if (b[mid].time === t) return mid; if (b[mid].time < t) lo = mid + 1; else hi = mid - 1; } return -1; }

  // ── 5.317: the newest end of the chart, four times a second ────────────────────────────────────────────────────
  // Measured before this: the candle moved once in 2 s (4 s when a reading fell between two of the service's messages)
  // and then went to the price in one step. Now the two newest bars and the quote read beside them are read every
  // 250 ms and drawn at once. They are the BROKER'S bars as the service read them; nothing is built from quotes and
  // nothing is smoothed between two readings. An older service sends no small message: the same route then gives the
  // end of the state message's own bars, about once a second.
  function liveReset() { LV.sig = ''; LV.src = null; LV.tick = null; LV.okAt = null; LV.book = null; LV.bookState = ''; LV.bookAge = null; LV.bookAt = null; clearTimeout(LV.indTimer); LV.indTimer = null; }
  function liveSchedule(ms) { clearTimeout(LV.timer); LV.timer = setTimeout(liveLoad, ms); }
  function liveLoad() {
    clearTimeout(LV.timer);
    if (!CH.chart || POLL.off) return;
    if (document.hidden || !CH.sym || A.id == null || (!CH.bars.length && !LV.bookWanted)) { liveSchedule(1000); return; }
    if (LV.busy) return;
    var my = CH.seq, t0 = now(); LV.busy = true;
    getJSON(P + '/live.json?account=' + encodeURIComponent(A.id) + '&symbol=' + encodeURIComponent(CH.sym) + '&tf=' + CH.tf + (LV.bookWanted ? '&book=1' : '')).then(function (d) {
      if (my === CH.seq && d && d.ok !== false) liveApply(d);
    }).catch(function () {}).then(function () { LV.busy = false; liveSchedule(Math.max(40, (linkLive() ? LIVE_MS : 2000) - (now() - t0))); });
  }
  function liveApply(d) {
    if (d.symbol !== CH.sym || d.tf !== CH.tf) return;
    LV.src = d.src || null;
    LV.book = d.book || null; LV.bookState = d.book_state || ''; LV.bookAge = isNum(d.book_age_s) ? d.book_age_s : null; LV.bookAt = now();
    if (LV.onBook) LV.onBook();
    var rows = d.bars || [], b = CH.bars, i, r, k, last, grew = false, moved = false, read = 0;
    if (!rows.length || !b.length || !isNum(d.age_s) || d.age_s > LIVE_FRESH_S) return;      // an old end is not "live": the whole-series reading speaks
    for (i = 0; i < rows.length; i++) {
      r = rows[i]; last = b[b.length - 1];
      if (!r || !isNum(r[0]) || !isNum(r[1]) || !isNum(r[2]) || !isNum(r[3]) || !isNum(r[4]) || r[0] < last.time) continue;
      k = {time: r[0], open: r[1], high: r[2], low: r[3], close: r[4], volume: isNum(r[5]) ? r[5] : null}; read++;
      if (k.time === last.time) { if (!sameBar(k, last)) { b[b.length - 1] = k; CH.candle.update(cv(k)); moved = true; } }
      else if (i > 0 && rows[i - 1] && rows[i - 1][0] === last.time) { b.push(k); CH.candle.update(cv(k)); grew = moved = true; }   // the bar right after the last one, by the broker's own order
      else { barsLoad(false); return; }                                    // bars are missing between the chart's end and this one: the whole series is read, nothing is bridged
    }
    last = b[b.length - 1];
    if (!read || !rows[rows.length - 1] || rows[rows.length - 1][0] !== last.time) return;      // no bar was read, or the chart's end is newer than this answer
    LV.okAt = now(); CH.age = d.age_s; CH.gotAt = LV.okAt; CH.freshAt = null;
    var t = d.tick && isNum(d.tick.bid) && isNum(d.tick.ask) ? d.tick : null, tsig = t ? t.bid + '|' + t.ask : '';
    if (tsig !== LV.sig || !!t !== !!LV.tick) { LV.sig = tsig; LV.tick = t; moved = true; }
    if (!moved) return;
    tradeLines(); legend(CH.hover);
    // The studies are computed again at once when a bar was added, else at most once a second: the candle and the price
    // lines move with every reading, the indicator lines with the next of these.
    if (grew || now() - LV.indAt >= 1000) liveStudies();
    else if (!LV.indTimer) LV.indTimer = setTimeout(liveStudies, Math.max(50, 1000 - (now() - LV.indAt)));
  }
  function liveStudies() { clearTimeout(LV.indTimer); LV.indTimer = null; LV.indAt = now(); if (!CH.bars.length) return; fmtDigits(); indCompute(); legend(CH.hover); tradeLines(); planTick(); }
  // The bid and ask LINES of the chart follow the live end while it is fresh. Every number an order is made from
  // (the ticket, the Sell / Buy buttons, Market Watch, the checks) still reads the state, as before.
  function chartQuote(sym) { var q = quote(sym); return LV.tick && liveFresh() && sym === CH.sym ? {bid: LV.tick.bid, ask: LV.tick.ask} : q; }
  function autoFit() {
    if (!CH.chart) return;
    [CH.candle].concat(CH.plots.map(function (p) { return p.s; })).forEach(function (s) { try { s.priceScale().applyOptions({autoScale: true}); } catch (e) {} });
    var n = CH.bars.length; if (n) CH.chart.timeScale().setVisibleLogicalRange({from: Math.max(-3, n - (wide.matches ? 150 : 60)), to: n + 6});
  }
  // The time axis is the BROKER'S clock, as in MetaTrader. So that nobody has to guess the difference, three clocks are
  // printed side by side (5.311): the time of the newest quote of this account (broker's clock), UTC, and this computer.
  // Nothing is inferred and no offset is stored: each is read where it stands. No quote time: that clock is left out.
  function clocks() {
    function hms(d, utc) { function p(v) { return (v < 10 ? '0' : '') + v; } return utc ? p(d.getUTCHours()) + ':' + p(d.getUTCMinutes()) + ':' + p(d.getUTCSeconds()) : p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds()); }
    var newest = null, q = ST && ST.quotes ? ST.quotes : {}, d = new Date();
    Object.keys(q).forEach(function (s) { var v = q[s] && q[s].time; if (isNum(v) && (newest == null || v > newest)) newest = v; });
    return (newest != null ? ' · newest quote ' + hms(new Date(newest * 1000), true) + ' server' : '') + ' · UTC ' + hms(d, true) + ' · this computer ' + hms(d, false);
  }
  function chartInfo() {
    var age = CH.age == null || CH.gotAt == null ? null : CH.age + (now() - CH.gotAt) / 1000, t = 'server time';
    if (CH.bars.length && age != null) t += ' · bars as of ' + fAge(age) + ' ago';
    t += clocks();
    var e = $('srvtime'); setText(e, t); e.style.color = age != null && age > 30 ? AMBER : '';
    setText($('chart-info'), CH.err ? 'bars not read: ' + CH.err : '');
  }

  // ── indicators: series are made from what is ticked in the menu; the numbers come from TA ───────────────────
  function indBuild() {
    if (!CH.chart) return;
    CH.plots.forEach(function (p) { try { CH.chart.removeSeries(p.s); } catch (e) {} }); CH.plots = [];
    function add(type, opt, pane, fn, label, color, tint) { var s = CH.chart.addSeries(type, opt, pane); CH.plots.push({s: s, fn: fn, label: label, color: color, tint: tint, arr: []}); return s; }
    function memo(x, key, make) { return x.memo[key] || (x.memo[key] = make()); }
    IND.ema.forEach(function (e, i) { if (e.on) add(LW.LineSeries, lineOpt(EMA_COL[i]), 0, function (x) { return TA.ema(x.c, e.p); }, 'EMA ' + e.p, EMA_COL[i]); });
    IND.sma.forEach(function (e, i) { if (e.on) add(LW.LineSeries, lineOpt(SMA_COL[i], {lineStyle: 2}), 0, function (x) { return TA.sma(x.c, e.p); }, 'SMA ' + e.p, SMA_COL[i]); });
    if (IND.bb.on) ['up', 'mid', 'lo'].forEach(function (k) {
      add(LW.LineSeries, lineOpt('#7c8aa5', {lineStyle: k === 'mid' ? 2 : 0}), 0, function (x) { return memo(x, 'bb', function () { return TA.bb(x.c, IND.bb.p, IND.bb.k); })[k]; }, k === 'mid' ? 'BB ' + IND.bb.p + '/' + IND.bb.k : null, '#7c8aa5');
    });
    if (IND.vwap.on) add(LW.LineSeries, lineOpt('#facc15', {lineWidth: 2}), 0, function (x) { return TF_SEC[CH.tf] >= 86400 ? x.b.map(function () { return null; }) : TA.vwap(x.b); }, 'VWAP', '#facc15');
    if (IND.st.on) add(LW.LineSeries, lineOpt(UP, {lineWidth: 2}), 0, function (x) { return memo(x, 'st', function () { return TA.supertrend(x.b, IND.st.p, IND.st.k); }).line; }, 'Supertrend ' + IND.st.p + '/' + IND.st.k, '#9ca3af',
      function (x, i) { return memo(x, 'st', function () { return TA.supertrend(x.b, IND.st.p, IND.st.k); }).up[i] ? UP : DOWN; });
    if (IND.zz.on) add(LW.LineSeries, lineOpt('#22d3ee'), 0, function (x) {
      var a = x.b.map(function () { return null; }), n = Math.max(2, Math.min(10, IND.sw.n | 0));
      if (x.b.length > 2 * n + 3) TA.zigzag(TA.structure(x.b, n).swings).forEach(function (p) { a[p.i] = p.price; });
      return a;
    });
    if (IND.zz.on) add(LW.LineSeries, lineOpt('#22d3ee', {lineStyle: 2}), 0, function (x) {                 // 5.315: the forming leg, dashed: NOT confirmed
      var a = x.b.map(function () { return null; }), n = Math.max(2, Math.min(10, IND.sw.n | 0));
      if (x.b.length > 2 * n + 3) { var lv = TA.zigzagLive(x.b, TA.zigzag(TA.structure(x.b, n).swings)); if (lv) { a[lv.from.i] = lv.from.price; a[lv.to.i] = lv.to.price; } }
      return a;
    });
    // 5.320: the ZigZag as MetaTrader draws it. Blue leg up, red leg down; the leg to the LAST point is dashed, because that point still moves.
    if (IND.zzm.on) {
      var zm = function (x) { return memo(x, 'zzm', function () { return zzmPoints(x.b); }); };
      add(LW.LineSeries, lineOpt(ZZ_UP, {lineWidth: 2}), 0, function (x) { var a = x.b.map(function () { return null; }); zm(x).slice(0, -1).forEach(function (p) { a[p.i] = p.price; }); return a; }, null, null,
        function (x, i) { return zzmLeg(zm(x), i); });
      add(LW.LineSeries, lineOpt(ZZ_UP, {lineWidth: 2, lineStyle: 2}), 0, function (x) { var a = x.b.map(function () { return null; }); zm(x).slice(-2).forEach(function (p) { a[p.i] = p.price; }); return a; }, null, null,
        function (x) { var z = zm(x); return z.length && z[z.length - 1].hi ? ZZ_UP : ZZ_DOWN; });
    }
    if (IND.vol.on) {
      add(LW.HistogramSeries, {priceScaleId: 'vol', priceFormat: {type: 'volume'}, lastValueVisible: false, priceLineVisible: false}, 0, function (x) { return x.b.map(function (k) { return k.volume; }); }, null, null,
        function (x, i) { return x.b[i].close >= x.b[i].open ? 'rgba(38,166,154,0.4)' : 'rgba(239,83,80,0.4)'; });
      CH.chart.priceScale('vol', 0).applyOptions({scaleMargins: {top: 0.86, bottom: 0}});
    }
    CH.candle.priceScale().applyOptions({scaleMargins: {top: IND.plan.on ? 0.14 : 0.08, bottom: IND.vol.on ? 0.18 : IND.news.on ? 0.12 : 0.06}});   // room for the legend's plan line and the news circles
    var pane = 1;
    if (IND.atr.on) { add(LW.LineSeries, lineOpt('#fb923c', {lastValueVisible: true, title: 'ATR ' + IND.atr.p}), pane, function (x) { return TA.atr(x.b, IND.atr.p); }); pane++; }
    if (IND.rsi.on) {
      var rs = add(LW.LineSeries, lineOpt('#c084fc', {lastValueVisible: true, title: 'RSI ' + IND.rsi.p, priceFormat: {type: 'price', precision: 1, minMove: 0.1}}), pane, function (x) { return TA.rsi(x.c, IND.rsi.p); });
      [70, 30].forEach(function (v) { rs.createPriceLine({price: v, color: 'rgba(192,132,252,0.45)', lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: ''}); }); pane++;
    }
    if (IND.macd.on) {
      var mk = function (x) { return memo(x, 'macd', function () { return TA.macd(x.c, IND.macd.f, IND.macd.s, IND.macd.g); }); };
      add(LW.HistogramSeries, {lastValueVisible: false, priceLineVisible: false}, pane, function (x) { return mk(x).hist; }, null, null, function (x, i) { return mk(x).hist[i] >= 0 ? 'rgba(38,166,154,0.6)' : 'rgba(239,83,80,0.6)'; });
      add(LW.LineSeries, lineOpt('#38bdf8', {title: 'MACD ' + IND.macd.f + '/' + IND.macd.s + '/' + IND.macd.g}), pane, function (x) { return mk(x).macd; });
      add(LW.LineSeries, lineOpt('#fb923c'), pane, function (x) { return mk(x).signal; }); pane++;
    }
    indCompute();
    var ps = CH.chart.panes();
    for (var i = 1; i < ps.length; i++) ps[i].setStretchFactor(1.3);
    if (ps[0]) ps[0].setStretchFactor(Math.max(4.5, 3.5 + ps.length));
  }
  // 5.320: MetaTrader's ZigZag on the bars of this chart. The deviation is in POINTS of this symbol, as in MetaTrader.
  var ZZ_UP = '#1e90ff', ZZ_DOWN = '#ff3b30';
  function zzmPoints(b) { return TA.zigzagMT(b, IND.zzm.d, IND.zzm.v, IND.zzm.s, Math.pow(10, -digitsOf(CH.sym))); }
  // the colour of the leg that STARTS at bar i: up when the next point is a high
  function zzmLeg(z, i) { for (var q = 0; q < z.length - 1; q++) if (z[q].i === i) return z[q + 1].hi ? ZZ_UP : ZZ_DOWN; return ZZ_UP; }
  function indCompute() {
    if (!CH.chart) return;
    var b = CH.bars, x = {b: b, c: b.map(function (k) { return k.close; }), memo: {}};
    CH.plots.forEach(function (p) {
      var arr = b.length ? p.fn(x) : [], pts = [];
      for (var i = 0; i < arr.length; i++) if (isNum(arr[i])) { var pt = {time: b[i].time, value: arr[i]}; if (p.tint) pt.color = p.tint(x, i); pts.push(pt); }
      p.arr = arr; p.s.setData(pts);
    });
    var marks = [], zones = [], n = Math.max(2, Math.min(10, IND.sw.n | 0));
    CH.plan = null; CH.fib = null; CH.setups = null; CH.zz = null; CH.zzm = null;
    if (IND.zzm.on && b.length) {                                         // 5.320: HH / LH / HL / LL on MetaTrader's ZigZag; the last point carries a question mark
      CH.zzm = {points: zzmPoints(b), d: IND.zzm.d, v: IND.zzm.v, s: IND.zzm.s};
      CH.zzm.points.slice(-16).forEach(function (p) { marks.push({time: p.time, position: p.hi ? 'aboveBar' : 'belowBar', color: p.moves ? AMBER : p.label === 'HH' || p.label === 'HL' ? UP : p.label === 'LL' || p.label === 'LH' ? DOWN : GREY, shape: 'circle', text: p.label + (p.moves ? ' ?' : ''), size: 0.4}); });
    }
    CH.sm = IND.sm.on && b.length > 2 ? TA.signalmesh(b, TF_SEC[CH.tf], smOffset()) : null;      // 5.316: its own frozen rule; it reads no setting of this menu
    if ((IND.sw.on || IND.bos.on || IND.fvg.on || IND.ob.on || IND.lq.on || IND.sr.on || IND.plan.on || IND.fib.on || IND.zz.on) && b.length > 2 * n + 3) {
      var s = TA.structure(b, n), zz = TA.zigzag(s.swings);
      if (IND.fib.on) CH.fib = TA.fib(zz);
      if (IND.plan.on) CH.plan = TA.plan(b, n, planK(), s);
      if (IND.fvg.on || IND.ob.on || IND.lq.on || IND.fib.on) CH.setups = TA.setups(b, n, planK(), s);
      if (IND.zz.on) {                                                    // 5.315: a tick on every confirmed point, a question mark on the forming one
        CH.zz = {points: zz, live: TA.zigzagLive(b, zz)};
        zz.slice(-14).forEach(function (p) { marks.push({time: p.time, position: p.hi ? 'aboveBar' : 'belowBar', color: '#22d3ee', shape: 'circle', text: '✓', size: 0.4}); });
        if (CH.zz.live) marks.push({time: CH.zz.live.to.time, position: CH.zz.live.to.hi ? 'aboveBar' : 'belowBar', color: AMBER, shape: 'circle', text: '?', size: 0.4});
      }
      if (IND.sw.on) s.swings.slice(-30).forEach(function (w) { marks.push({time: w.time, position: w.hi ? 'aboveBar' : 'belowBar', color: w.label === 'HH' || w.label === 'HL' ? UP : w.label === 'LL' || w.label === 'LH' ? DOWN : GREY, shape: w.hi ? 'arrowDown' : 'arrowUp', text: w.label, size: 0.5}); });
      if (IND.bos.on) s.breaks.slice(-16).forEach(function (k) { marks.push({time: k.time, position: k.dir === 1 ? 'belowBar' : 'aboveBar', color: k.type === 'BOS' ? BLUE : AMBER, shape: 'square', text: k.type + (k.dir === 1 ? ' ↑' : ' ↓'), size: 0.6}); });
      if (IND.lq.on) s.sweeps.slice(-12).forEach(function (k) { marks.push({time: k.time, position: k.dir === 1 ? 'aboveBar' : 'belowBar', color: VIOLET, shape: 'circle', text: 'sweep ' + (k.dir === 1 ? 'high' : 'low'), size: 0.6}); });
      if (IND.fvg.on) s.fvg.filter(function (z) { return !z.filled; }).slice(-12).forEach(function (z) { zones.push({time: z.time, top: z.top, bottom: z.bottom, fill: z.dir === 1 ? 'rgba(38,166,154,0.15)' : 'rgba(239,83,80,0.15)', label: 'FVG ' + (z.dir === 1 ? '↑' : '↓')}); });
      if (IND.ob.on) s.ob.filter(function (z) { return !z.broken; }).slice(-6).forEach(function (z) { zones.push({time: z.time, top: z.top, bottom: z.bottom, fill: z.dir === 1 ? 'rgba(91,156,246,0.17)' : 'rgba(244,114,182,0.17)', label: 'OB ' + (z.dir === 1 ? '↑' : '↓')}); });
      if (IND.sr.on) {
        var ref = b[b.length - 2].close, gap = TA.atr(b.slice(0, b.length - 1), 14)[b.length - 2] || 0;
        TA.sr(b, n, s.swings).sort(function (x, y) { return y.touches - x.touches || Math.abs(x.level - ref) - Math.abs(y.level - ref); }).slice(0, 8).forEach(function (z) {
          var sup = z.kind === 'support', pad = Math.max(0.05 * gap, 0);
          zones.push({time: z.time, top: z.high + pad, bottom: z.low - pad, fill: sup ? 'rgba(59,130,246,' + (z.strength === 'weak' ? '0.10' : '0.20') + ')' : 'rgba(249,115,22,' + (z.strength === 'weak' ? '0.10' : '0.20') + ')',
                      label: (sup ? 'S' : 'R') + ' ×' + z.touches + (z.strength === 'weak' ? ' weak' : z.strength === 'strong' ? ' strong' : '') + ' · can change'});
        });
      }
    }
    LV.indAt = now(); marks.sort(function (a, c) { return a.time - c.time; });
    CH.marks.setMarkers(marks); CH.zones = zones; CH.redraw(); planOnBars(); setupsOnBars();
  }
  function indChanged() { lsSet('bb-tt-ind.' + UID, IND); indBuild(); legend(null); tradeLines(); newsLoad(false); }
  function indMenu() {
    var box = $('ind-body'); box.textContent = '';
    var law = el('div', 'msg', 'Indicators describe the market. None of them is a tested signal and none can place an order.'); law.style.marginTop = '6px'; box.appendChild(law);
    function row(label, o, color, params, def) {
      var r = el('div', 'opt'), cb = el('input'), lb = el('label', null, label); cb.type = 'checkbox'; cb.checked = !!o.on; cb.id = 'ind-' + (++row.n); lb.htmlFor = cb.id;
      cb.addEventListener('change', function () { o.on = cb.checked; indChanged(); });
      r.appendChild(cb); if (color) { var sw = el('span', 'sw'); sw.style.background = color; r.appendChild(sw); } r.appendChild(lb);
      (params || []).forEach(function (p) {
        var inp = el('input'); inp.type = 'text'; inp.inputMode = 'decimal'; inp.value = o[p.k]; inp.title = p.name + ' (' + p.min + '–' + p.max + ')'; inp.setAttribute('aria-label', label + ' ' + p.name);
        inp.addEventListener('change', function () { var v = parseNum(inp.value); if (!isNum(v)) v = o[p.k]; v = Math.max(p.min, Math.min(p.max, p.dec ? v : Math.round(v))); o[p.k] = v; inp.value = v; indChanged(); });
        r.appendChild(inp);
      });
      if (def) { var dd = el('div', 'fine def', def); r.title = def; r.appendChild(dd); }
      box.appendChild(r);
    }
    row.n = 0;
    var per = {k: 'p', name: 'period', min: 2, max: 500};
    box.appendChild(el('h5', null, 'On the price'));
    IND.ema.forEach(function (e, i) { row('EMA ' + (i + 1), e, EMA_COL[i], [per]); });
    IND.sma.forEach(function (e, i) { row('SMA ' + (i + 1), e, SMA_COL[i], [per]); });
    row('Bollinger Bands', IND.bb, '#7c8aa5', [per, {k: 'k', name: 'deviations', min: 0.5, max: 5, dec: true}]);
    row('VWAP', IND.vwap, '#facc15', null, 'Typical price weighted by TICK volume (the broker gives no traded volume), started again at every server midnight. Not drawn on D1 and W1.');
    row('Supertrend', IND.st, UP, [{k: 'p', name: 'ATR period', min: 2, max: 100}, {k: 'k', name: 'multiplier', min: 0.5, max: 10, dec: true}]);
    row('Tick volume', IND.vol, 'rgba(38,166,154,0.6)');
    box.appendChild(el('h5', null, 'Under the price'));
    row('ATR', IND.atr, '#fb923c', [{k: 'p', name: 'period', min: 2, max: 200}]);
    row('RSI', IND.rsi, '#c084fc', [{k: 'p', name: 'period', min: 2, max: 200}]);
    row('MACD', IND.macd, '#38bdf8', [{k: 'f', name: 'fast', min: 2, max: 200}, {k: 's', name: 'slow', min: 3, max: 400}, {k: 'g', name: 'signal', min: 2, max: 100}]);
    box.appendChild(el('h5', null, 'SignalMesh — one rule, fixed; display only, untested, never an order'));
    row('SignalMesh: with-trend pullback, entry / SL / TP', IND.sm, '#e2e8f0', null, STUDY_DEFS.sm);
    box.appendChild(el('h5', null, 'Structure — closed bars only, untested, display only'));
    var nn = IND.sw.n;
    function def(k) { return STUDY_DEFS[k].replace(/\{n\}/g, nn); }
    row('Swing points HH / HL / LH / LL', IND.sw, GREY, [{k: 'n', name: 'swing width in bars', min: 2, max: 10}], def('sw'));
    row('BOS / CHoCH marks', IND.bos, BLUE, null, def('bos'));
    row('Fair Value Gaps', IND.fvg, 'rgba(38,166,154,0.5)', null, def('fvg'));
    row('Order Blocks', IND.ob, 'rgba(91,156,246,0.6)', null, def('ob'));
    row('Liquidity Sweeps', IND.lq, VIOLET, null, def('lq'));
    row('Support / Resistance', IND.sr, 'rgba(59,130,246,0.7)', null, def('sr'));
    row('ZigZag line', IND.zz, '#22d3ee', null, def('zz'));
    row('Fibonacci of the last ZigZag leg', IND.fib, '#f59e0b', null, def('fib'));
    box.appendChild(el('h5', null, 'MetaTrader\'s ZigZag — every bar, the forming one too; its last point moves; display only'));
    row('ZigZag as MetaTrader draws it (ZigZag Color)', IND.zzm, ZZ_UP, [{k: 'd', name: 'Depth', min: 2, max: 500}, {k: 'v', name: 'Deviation in points', min: 0, max: 100000}, {k: 's', name: 'Backstep', min: 1, max: 100}], zzmDef());
    box.appendChild(el('h5', null, 'Plan and news — display only, untested, never an order'));
    var kk = function (k, name) { return {k: k, name: name, min: 0.2, max: 10, dec: true}; };
    row('Plan: BUY / SELL with entry, SL, TP', IND.plan, '#e2e8f0', [kk('sl', 'stop in ATR'), kk('tp1', 'TP1 in ATR'), kk('tp2', 'TP2 in ATR')], planDef());
    row('News circles (the platform\'s calendar)', IND.news, '#ef5350', null, STUDY_DEFS.news);
    box.appendChild(el('div', 'fine', 'Each study with an entry (Plan, Fair Value Gaps, Order Blocks, Liquidity Sweeps, Fibonacci) has a line in the Setups tab: entry, state, SL, TP. A symbol can have its own three ATR multiples there; the three boxes above are the default.')).style.margin = '6px 0';
    box.appendChild(btn('Open the note: plan and reading in words', 'mini', function () { popsClose(); noteOpen(); }));
    box.appendChild(el('div', 'fine', 'Computed in this browser from the bars on the chart. Your choices stay in this browser.')).style.marginTop = '8px';
  }
  function legend(time) {
    var box = $('legend'), b = CH.bars, n = b.length;
    if (!n) { box.textContent = ''; return; }
    var i = n - 1;
    if (time != null) { var lo = 0, hi = n - 1; while (lo < hi) { var mid = (lo + hi + 1) >> 1; if (b[mid].time <= time) lo = mid; else hi = mid - 1; } i = lo; }
    var k = b[i], d = digitsOf(CH.sym), ch = k.open ? (k.close - k.open) / k.open * 100 : null;
    var h = '<div><span class="dim">' + esc(CH.sym) + ' · ' + esc(CH.tf) + ' · </span><span class="' + (k.close >= k.open ? 'up' : 'down') + '">O ' + fPrice(k.open, d) + '  H ' + fPrice(k.high, d) + '  L ' + fPrice(k.low, d) + '  C ' + fPrice(k.close, d) +
      '  ' + (ch == null ? '' : (ch >= 0 ? '+' : '') + ch.toFixed(2) + '%') + '</span>' + (i === n - 1 ? ' <span class="amber">forming</span>' : '') + '</div>', l2 = '';
    CH.plots.forEach(function (p) { if (p.label) l2 += '<span style="color:' + esc(p.color) + '">' + esc(p.label) + ' ' + fPrice(p.arr[i], d) + '</span>  '; });
    if (l2) h += '<div>' + l2 + '</div>';
    var chips = '', nn = IND.sw.n;
    [['sw', 'HH/HL/LH/LL'], ['bos', 'BOS/CHoCH'], ['fvg', 'FVG'], ['ob', 'OB'], ['lq', 'Sweeps'], ['sr', 'S/R'], ['zz', 'ZigZag'], ['fib', 'Fib']].forEach(function (s) { if (IND[s[0]].on) chips += '<span class="chip" title="' + esc(STUDY_DEFS[s[0]].replace(/\{n\}/g, nn)) + '">' + esc(s[1]) + '</span>'; });
    if (chips) h += '<div class="dim">' + chips + '<span>untested · closed bars</span></div>';
    h += smLegend() + zzLegend() + zzmLegend() + setupsLegend() + planLegend() + newsLegend(i);
    box.innerHTML = h;
  }

  // ── time ↔ x. A drawing keeps server seconds, so it stays put when the timeframe changes ────────────────────
  function barIndex(t) {
    var b = CH.bars, n = b.length; if (!n) return null; var step = TF_SEC[CH.tf] || 60;
    if (t <= b[0].time) return (t - b[0].time) / step;
    if (t >= b[n - 1].time) return n - 1 + (t - b[n - 1].time) / step;
    var lo = 0, hi = n - 1; while (lo < hi) { var mid = (lo + hi + 1) >> 1; if (b[mid].time <= t) lo = mid; else hi = mid - 1; }
    return lo + (t - b[lo].time) / (b[lo + 1].time - b[lo].time);
  }
  function tToX(t) { var i = barIndex(t); return i == null ? null : CH.chart.timeScale().logicalToCoordinate(i); }
  function xToT(x) {
    var l = CH.chart.timeScale().coordinateToLogical(x), b = CH.bars, n = b.length; if (l == null || !n) return null;
    var i = Math.round(l), step = TF_SEC[CH.tf] || 60;
    return i < 0 ? b[0].time + i * step : i > n - 1 ? b[n - 1].time + (i - (n - 1)) * step : b[i].time;
  }
  function overlayPrimitive() {
    var req = null;
    function view(z, fn) {
      var r = {draw: function (target) { target.useMediaCoordinateSpace(function (sc) { fn(sc.context, sc.mediaSize.width, sc.mediaSize.height); }); }};
      return {zOrder: function () { return z; }, renderer: function () { return r; }};
    }
    var views = [view('bottom', zonesPaint), view('top', drawPaint), view('top', newsPaint)];
    CH.redraw = function () { if (req) req(); };
    return {attached: function (a) { req = a.requestUpdate; }, detached: function () { req = null; }, updateAllViews: function () {}, paneViews: function () { return views; }};
  }
  function zonesPaint(ctx, w) {
    CH.zones.forEach(function (z) {
      var x = tToX(z.time), y1 = CH.candle.priceToCoordinate(z.top), y2 = CH.candle.priceToCoordinate(z.bottom);
      if (x == null || y1 == null || y2 == null || x > w) return;
      ctx.fillStyle = z.fill; ctx.fillRect(x, Math.min(y1, y2), Math.max(0, w - x), Math.max(1, Math.abs(y2 - y1)));
      ctx.fillStyle = 'rgba(209,212,220,0.7)'; ctx.font = '10px sans-serif'; ctx.textAlign = 'right'; ctx.fillText(z.label, w - 4, Math.min(y1, y2) + 10); ctx.textAlign = 'left';
    });
  }

  // ── trading lines: bid / ask, every position and pending order of this symbol, and the open ticket's preview ──
  function tradeLines() {
    if (!CH.chart) return;
    var want = {}, sym = CH.sym, d = digitsOf(sym), q = chartQuote(sym);
    function put(key, price, color, style, title, width) { if (isNum(price)) want[key] = {price: price, color: color, lineWidth: width || 1, lineStyle: style, axisLabelVisible: true, title: title}; }
    if (ST && sym) {
      if (q) { put('bid', q.bid, 'rgba(139,147,165,0.95)', 0, ''); put('ask', q.ask, 'rgba(239,83,80,0.8)', 0, ''); }
      (ST.positions || []).forEach(function (p) {
        if (p.symbol !== sym) return;
        put('pe' + p.ticket, p.price_open, BLUE, 3, p.type + ' ' + fVol(p.volume) + ' @ ' + fPrice(p.price_open, d) + '  P/L ' + fSigned(p.profit));
        put('ps' + p.ticket, lvl(p.sl), DOWN, 2, 'SL #' + p.ticket); put('pt' + p.ticket, lvl(p.tp), UP, 2, 'TP #' + p.ticket);
      });
      (ST.orders || []).forEach(function (o) {
        if (o.symbol !== sym) return;
        put('oe' + o.ticket, o.price_open, VIOLET, 3, String(o.type || '').replace(/_/g, ' ') + ' ' + fVol(o.volume_current != null ? o.volume_current : o.volume_initial) + ' @ ' + fPrice(o.price_open, d));
        put('ol' + o.ticket, lvl(o.price_stoplimit), VIOLET, 1, 'limit of #' + o.ticket);
        put('os' + o.ticket, lvl(o.sl), DOWN, 1, 'SL of order #' + o.ticket); put('ot' + o.ticket, lvl(o.tp), UP, 1, 'TP of order #' + o.ticket);
      });
    }
    planLines(put); fibLines(put); setupLines(put); smLines(put);
    var t = ticketPreview();
    if (t) { put('te', t.entry, '#f8fafc', 4, 'ticket: ' + t.label, 2); put('tl', t.stoplimit, '#f8fafc', 1, 'ticket: limit'); put('ts', t.sl, DOWN, 4, 'ticket: SL', 2); put('tt', t.tp, UP, 4, 'ticket: TP', 2); }
    Object.keys(CH.lines).forEach(function (k) { if (!want[k]) { try { CH.candle.removePriceLine(CH.lines[k].l); } catch (e) {} delete CH.lines[k]; } });
    Object.keys(want).forEach(function (k) {
      var w = want[k], sig = JSON.stringify(w), cur = CH.lines[k];
      if (!cur) CH.lines[k] = {l: CH.candle.createPriceLine(w), sig: sig}; else if (cur.sig !== sig) { cur.l.applyOptions(w); cur.sig = sig; }
    });
    var vis = !want.bid; if (vis !== CH.lastVis) { CH.lastVis = vis; CH.candle.applyOptions({lastValueVisible: vis}); }
  }
  function chartOnState() {
    if (!CH.chart) return;
    tradeLines(); chartInfo();
    planTick();
    var live = linkLive();                                              // the link came back (or went): the reading pace follows it at once
    if (live !== CH.wasLive) { CH.wasLive = live; if (CH.sym && !CH.busy) barsSchedule(); }
  }
{% endraw %}
