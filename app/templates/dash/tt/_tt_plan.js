{% raw %}
  // ── 5.313: THE PLAN, THE NOTE and THE NEWS CIRCLES. DISPLAY ONLY: nothing in this file sends an order. ─────────
  // The numbers come from TA.plan (closed bars, fixed rules, no AI); the words of the rules are STUDY_DEFS.plan.
  // A plan is drawn as CURRENT only while the bars it was computed from are current (Freshness Law).
  var NEWS = {key: '', at: null, data: null, err: '', busy: false, timer: null}, NOTE = {open: false, body: null};
  var IMPACT_COL = {high: '#ef5350', medium: '#fb923c', low: '#6b7280'};
  // 5.315: the three ATR multiples can be the symbol's OWN (kept in this browser per symbol); else the default of the menu.
  function planK() {
    var o = UI.pk && UI.pk[CH.sym], d = IND.plan;
    return o && isNum(o.sl) && isNum(o.tp1) && isNum(o.tp2) ? {sl: o.sl, tp1: o.tp1, tp2: o.tp2, own: true} : {sl: d.sl, tp1: d.tp1, tp2: d.tp2, own: false};
  }
  function planKSet(key, v) {
    var k = planK(); UI.pk = UI.pk || {};
    if (key === null) delete UI.pk[CH.sym];
    else { var o = {sl: k.sl, tp1: k.tp1, tp2: k.tp2}; o[key] = Math.max(0.2, Math.min(10, v)); UI.pk[CH.sym] = o; }
    keepUI(); indCompute(); legend(null); tradeLines();
  }
  function defOf(key) { var k = planK(); return STUDY_DEFS[key].replace('{sl}', k.sl).replace('{tp1}', k.tp1).replace('{tp2}', k.tp2); }
  function planDef() { return defOf('plan'); }
  function barsAge() { return CH.age == null || CH.gotAt == null ? null : CH.age + (now() - CH.gotAt) / 1000; }
  function planCurrent() { var a = barsAge(); return !!(CH.plan && linkLive() && a !== null && a <= 60); }
  function planNums(p, d, pre) {
    return 'entry ' + fPrice(p.entry, d) + ' · SL ' + fPrice(p.sl, d) + ' · TP1 ' + fPrice(p.tp1, d) + ' · TP2 ' + fPrice(p.tp2, d) + (pre ? ' (preview: fixed only at the break)' : '');
  }
  // One plan in words. `tf` is the chart's timeframe; every price is the broker's, as on the chart.
  function planWords(p, tf, d) {
    var up = p.dir === 1, beyond = up ? 'above' : 'below', arrow = up ? '↑' : '↓', swing = up ? 'swing high' : 'swing low', was = p.before ? ' The plan before it: ' + p.before + '.' : '';
    if (p.state === 'NO LEVEL') return p.side + ' — NO LEVEL. No ' + swing + ' stands that no bar has closed ' + beyond + ': wait for a new swing.' + was;
    if (p.state === 'WAIT') return p.side + ' — WAIT. Only after a ' + tf + ' bar CLOSES ' + beyond + ' ' + fPrice(p.level, d) + ' (a wick is not enough). Then: ' + planNums(p, d, true) + '.' + was;
    var conf = 'confirmed by the ' + p.type + ' ' + arrow + ' of ' + fSrv(p.since, true) + ' server: a ' + tf + ' bar closed ' + beyond + ' ' + fPrice(p.level, d);
    if (p.state === 'CONFIRMED') return p.side + ' — CONFIRMED (' + conf + '). Price has not come back to the entry yet: ' + planNums(p, d) + '.';
    if (p.state === 'IN PLAY') return p.side + ' — IN PLAY (' + conf + '). Price came back to the entry at ' + fSrv(p.touched, true) + ': ' + planNums(p, d) + '.';
    if (p.state === 'TP1') return p.side + ' — TP1 REACHED (' + conf + '). ' + planNums(p, d) + '. TP2 and the stop are still open.';
    if (p.state === 'TP2') return p.side + ' — OVER: TP2 reached at ' + fSrv(p.over, true) + ' (' + conf + '). ' + planNums(p, d) + '.';
    if (p.state === 'STOPPED') return p.side + ' — OVER: the stop was reached at ' + fSrv(p.over, true) + ' (' + conf + '). ' + planNums(p, d) + '.';
    return p.side + ' — MISSED: TP1 was reached at ' + fSrv(p.over, true) + ' with no retest of the entry (' + conf + '). No entry is given after that.';
  }
  function planHead(pl, d) {
    if (pl.head === 'WAIT') {
      var b = pl.buy.state === 'WAIT' ? 'BUY if a bar closes above ' + fPrice(pl.buy.level, d) : 'BUY: no level', s = pl.sell.state === 'WAIT' ? 'SELL if a bar closes below ' + fPrice(pl.sell.level, d) : 'SELL: no level';
      return 'WAIT · ' + b + ' · ' + s;
    }
    var p = pl.head === 'BUY' ? pl.buy : pl.sell;
    return p.side + ' ' + (p.state === 'TP1' ? 'TP1 REACHED' : p.state) + ' · ' + planNums(p, d);
  }
  function planLegend() {
    if (!IND.plan.on) return '';
    var d = digitsOf(CH.sym), pl = CH.plan, a = barsAge();
    if (!pl) return '<div class="dim"><span class="chip" data-note="1">PLAN</span>too few closed bars for a plan</div>';
    if (!planCurrent()) return '<div class="amber"><span class="chip" data-note="1">PLAN</span>NOT CURRENT: ' + (linkLive() ? 'the bars are ' + (a === null ? 'of unknown age' : fAge(a) + ' old') : 'the link to the broker is not live') + '</div>';
    return '<div><span class="chip" data-note="1" title="' + esc(planDef()) + '">PLAN</span><span class="' + (pl.head === 'BUY' ? 'up' : pl.head === 'SELL' ? 'down' : 'dim') + '">' + esc(planHead(pl, d)) + '</span> <span class="dim">· untested</span></div>';
  }
  // ── 5.316: SIGNALMESH, the one indicator with this name. DISPLAY ONLY, untested, never an order. ─────────────
  // The broker's clock minus UTC, from the calendar's answer (the server's own rule, known for one broker only).
  // Rows of [from, seconds] so that each bar is converted by its own season; null when the clock is NOT KNOWN or not read.
  function smOffset() { var d = NEWS.data; return d && d.clock && Array.isArray(d.offsets) && d.offsets.length ? d.offsets : null; }
  var SM_WHY = {TIMEFRAME: 'shown on M15, M30 and H1', 'NO CLOCK': 'this broker\u2019s clock against UTC is NOT KNOWN, so the session rule cannot be applied', 'FEW BARS': 'too few closed bars',
                'NO H1 TREND': 'no H1 trend', 'SWINGS DISAGREE': 'the chart\u2019s swings are not with the H1 trend', 'NO ROOM': 'no level with room'};
  function smCurrent() { return !!(CH.sm && setupsCurrent()); }
  function smNums(p, d) { return 'entry ' + fPrice(p.entry, d) + ' · SL ' + fPrice(p.sl, d) + ' · TP1 ' + fPrice(p.tp1, d) + ' · TP2 ' + fPrice(p.tp2, d) + (isNum(p.need) ? ' · needs ' + p.need.toFixed(0) + ' % wins' : ''); }
  function smLegend() {
    if (!IND.sm.on) return '';
    var chip = '<span class="chip" data-setups="1" title="' + esc(STUDY_DEFS.sm) + '">SIGNALMESH</span>', sm = CH.sm, d = digitsOf(CH.sym);
    if (!sm) return '<div class="dim">' + chip + 'too few closed bars</div>';
    if (sm.why === 'NO CLOCK' && !NEWS.data) return '<div class="dim">' + chip + esc(NEWS.err ? 'the broker\u2019s clock was not read: ' + NEWS.err : 'reading the broker\u2019s clock\u2026') + '</div>';
    if (sm.why === 'TIMEFRAME' || sm.why === 'NO CLOCK' || sm.why === 'FEW BARS') return '<div class="' + (sm.why === 'NO CLOCK' ? 'amber' : 'dim') + '">' + chip + esc(SM_WHY[sm.why]) + '</div>';
    if (!setupsCurrent()) return '<div class="amber">' + chip + 'NOT CURRENT: ' + esc(setupsWhy()) + '</div>';
    var tr = 'now H1 ' + sm.h1 + ' · swings ' + sm.swing, p = sm.plan, l = sm.last;
    if (!p) return '<div class="dim">' + chip + esc('NO PLAN · ' + tr + ' · ' + SM_WHY[sm.why] + (l ? ' · the last plan: ' + l.side + ' ' + l.state : '')) + ' · untested</div>';
    return '<div>' + chip + '<span class="' + (p.dir === 1 ? 'up' : 'down') + '">' + esc(p.side + ' ' + p.state + ' · ' + smNums(p, d)) + '</span> <span class="dim">· ' + esc(tr + (p.asia ? ' · Asia' : '')) + ' · untested</span></div>';
  }
  function smLines(put) {
    if (!IND.sm.on || !smCurrent() || !CH.sm.plan) return;
    var p = CH.sm.plan;
    put('sme', p.entry, '#e2e8f0', 0, 'SignalMesh ' + p.side + (p.state === 'WAITING' ? ' limit' : ' entry'), 2);
    put('sms', p.sl, DOWN, 0, 'SignalMesh SL'); put('smt', p.tp1, UP, 0, 'SignalMesh TP1'); put('smu', p.tp2, UP, 0, 'SignalMesh TP2');
  }
  // ── 5.315: THE SETUPS. One row for each study that is switched on. DISPLAY ONLY, untested, never an order. ────
  var SETUP_NAME = {sm: 'SignalMesh (trend pullback)', plan: 'Structure break (the Plan)', fvg: 'Fair value gap', ob: 'Order block', lq: 'Liquidity sweep', fib: 'Fibonacci 0.618'};
  var SETUP_SHORT = {sm: 'SM', plan: 'PLAN', fvg: 'FVG', ob: 'OB', lq: 'SWEEP', fib: 'FIB'};
  function setupsCurrent() { var a = barsAge(); return !!(linkLive() && a !== null && a <= 60); }
  function setupsWhy() { var a = barsAge(); return linkLive() ? 'the bars are ' + (a === null ? 'of unknown age' : fAge(a) + ' old') : 'the link to the broker is not live'; }
  // The Plan's two sides in the same words as the rest: CONFIRMED is WAITING (entry not reached), IN PLAY is VALID.
  function setupRows() {
    var rows = [], d = digitsOf(CH.sym);
    if (IND.sm.on && CH.sm && CH.sm.plan) { var q = CH.sm.plan;
      rows.push({key: 'sm', src: 'sm', side: q.side, dir: q.dir, state: q.state, entry: q.entry, sl: q.sl, tp1: q.tp1, tp2: q.tp2, since: q.armed, close: CH.sm.close,
                 note: 'now H1 ' + CH.sm.h1 + ', swings ' + CH.sm.swing + (q.asia ? '; armed in Asia' : '') + (isNum(q.need) ? '; needs ' + q.need.toFixed(0) + ' % wins at TP1' : '')}); }
    if (IND.plan.on && CH.plan) [CH.plan.buy, CH.plan.sell].forEach(function (p) {
      if (p.state === 'NO LEVEL') return;
      rows.push({key: 'plan' + p.side, src: 'plan', side: p.side, dir: p.dir, state: p.state === 'WAIT' ? 'NOT CONFIRMED' : p.state === 'CONFIRMED' ? 'WAITING' : p.state === 'IN PLAY' ? 'VALID' : p.state,
                 entry: p.entry, sl: p.sl, tp1: p.tp1, tp2: p.tp2, since: p.since || null, close: CH.plan.close,
                 note: p.state === 'WAIT' ? 'only after a bar CLOSES ' + (p.dir === 1 ? 'above ' : 'below ') + fPrice(p.level, d) + '; a preview until then' : ''});
    });
    if (CH.setups) CH.setups.list.forEach(function (p) {
      if (!IND[p.src] || !IND[p.src].on) return;
      rows.push({key: p.src, src: p.src, side: p.side, dir: p.dir, state: p.state, entry: p.entry, sl: p.sl, tp1: p.tp1, tp2: p.tp2, since: p.since, close: CH.setups.close,
                 note: p.src === 'fib' ? 'moves when the last ZigZag point moves' + (p.late ? '; the entry was reached BEFORE the swing was confirmed' : '') :
                       p.gone ? (p.src === 'fvg' ? 'the gap has been traded all the way through' : 'a bar has closed through the block') + ': the chart no longer draws it' : ''});
    });
    return rows;
  }
  function setupShown() { if (!CH.shown || !setupsCurrent()) return null; var r = setupRows().filter(function (x) { return x.key === CH.shown; })[0]; return r && r.src !== 'plan' && r.src !== 'sm' ? r : null; }
  function setupLines(put) {
    var r = setupShown(); if (!r) return;
    var n = SETUP_SHORT[r.src];
    put('sue', r.entry, '#e2e8f0', 2, n + ' ' + r.side + ' entry'); put('sus', r.sl, DOWN, 2, n + ' SL'); put('sut', r.tp1, UP, 2, n + ' TP1'); put('suu', r.tp2, UP, 2, n + ' TP2');
  }
  function setupsLegend() {
    var rows = setupRows().filter(function (r) { return r.src !== 'plan' && r.src !== 'sm'; });
    if (!rows.length) return '';
    if (!setupsCurrent()) return '<div class="amber"><span class="chip" data-setups="1">SETUPS</span>NOT CURRENT: ' + esc(setupsWhy()) + '</div>';
    var d = digitsOf(CH.sym), h = '', over = 0;                           // a setup that is over (TP2, STOPPED) is counted here and read in the tab
    rows.forEach(function (r) {
      if (r.state === 'TP2' || r.state === 'STOPPED') { over++; return; }
      h += '<span class="' + (r.state === 'VALID' ? (r.dir === 1 ? 'up' : 'down') : 'dim') + '">' + esc(SETUP_SHORT[r.src] + ' ' + r.side + ' ' + r.state + ' ' + fPrice(r.entry, d)) + '</span> · ';
    });
    return '<div><span class="chip" data-setups="1" title="' + esc(defOf('setups')) + '">SETUPS</span>' + h + (over ? '<span class="dim">' + over + ' over · </span>' : '') + '<span class="dim">untested</span></div>';
  }
  // The ZigZag in words: its last confirmed point and the forming leg, which is not confirmed.
  function zzLegend() {
    if (!IND.zz.on || !CH.zz || !CH.zz.points.length) return '';
    var d = digitsOf(CH.sym), z = CH.zz, last = z.points[z.points.length - 1], lv = z.live, ago = CH.bars.length - 2 - last.i;
    return '<div class="dim"><span class="chip" title="' + esc(STUDY_DEFS.zz.replace(/\{n\}/g, IND.sw.n)) + '">ZIGZAG</span>' + esc('last ' + (last.hi ? 'HIGH ' : 'LOW ') + fPrice(last.price, d) + ' confirmed (' + ago + ' bars ago)' +
      (lv ? ' · forming ' + (lv.to.hi ? 'up' : 'down') + ' to ' + fPrice(lv.to.price, d) + ', NOT confirmed' : '') + (lv && lv.beyond ? ' · price is past the last point: it will move' : '')) + '</div>';
  }
  // 5.320: MetaTrader's ZigZag in words. The last point is said to MOVE, every time: it is never called confirmed.
  function zzmDef() { return STUDY_DEFS.zzm.replace(/\{d\}/g, IND.zzm.d).replace(/\{v\}/g, IND.zzm.v).replace(/\{s\}/g, IND.zzm.s); }
  function zzmLegend() {
    if (!IND.zzm.on || !CH.zzm) return '';
    var z = CH.zzm.points, d = digitsOf(CH.sym), head = '<div class="dim"><span class="chip" title="' + esc(zzmDef()) + '">ZIGZAG MT ' + esc(CH.zzm.d + ' / ' + CH.zzm.v + ' / ' + CH.zzm.s) + '</span>';
    if (!z.length) return head + esc(CH.bars.length < 100 ? 'needs 100 bars, ' + CH.bars.length + ' are loaded' : 'no turn in the loaded bars') + '</div>';
    var last = z[z.length - 1], prev = z.length > 1 ? z[z.length - 2] : null, ago = CH.bars.length - 1 - last.i;
    return head + esc('newest turn ' + last.label + ' ' + fPrice(last.price, d) + (ago === 0 ? ' on the forming bar' : ' ' + ago + ' bar' + (ago === 1 ? '' : 's') + ' ago') + ': NOT final, it moves' +
      (prev ? ' · before it ' + prev.label + ' ' + fPrice(prev.price, d) : '')) + '</div>';
  }
  // The plan's lines on the chart. A waiting side draws ONE dotted line (the level a bar must close beyond).
  function planLines(put) {
    if (!IND.plan.on || !planCurrent()) return;
    var pl = CH.plan, live = {CONFIRMED: 1, 'IN PLAY': 1, TP1: 1};
    [pl.buy, pl.sell].forEach(function (p) {
      var k = p.dir === 1 ? 'b' : 's', col = p.dir === 1 ? UP : DOWN;
      if (p.state === 'WAIT') put('plw' + k, p.level, col, 1, p.side + ' if close ' + (p.dir === 1 ? 'above' : 'below'));
      else if (live[p.state]) {
        put('ple' + k, p.entry, '#e2e8f0', 2, 'plan ' + p.side + ' entry');
        put('pls' + k, p.sl, DOWN, 2, 'plan SL'); put('plt' + k, p.tp1, UP, 2, 'plan TP1'); put('plu' + k, p.tp2, UP, 2, 'plan TP2');
      }
    });
  }
  // The numbers of a CONFIRMED plan, put into the ordinary order ticket as a LIMIT order at the entry. Nothing is
  // sent: the ticket, its checks, its preview and its Send button are the same as for any order typed by hand.
  function planToTicket(p) {
    var d = digitsOf(CH.sym);
    dlgClose(true); ticketOpen({symbol: CH.sym, type: p.side + '_LIMIT', side: p.side});
    $('tk-price').value = fPrice(p.entry, d).replace(/,/g, ''); $('tk-sl').value = fPrice(p.sl, d).replace(/,/g, ''); $('tk-tp').value = fPrice(p.tp1, d).replace(/,/g, '');
    ticketLevels(null); TK.flow.changed(); tradeLines();
  }

  // ── the calendar's events (read-only route) ────────────────────────────────────────────────────────────────
  function newsLoad(force) {
    clearTimeout(NEWS.timer);
    if (!sideShown()) { if (!IND.news.on && !NOTE.open && !IND.sm.on) return; }   // 5.316: SignalMesh reads the broker's clock from this answer · 5.317: the side panel's calendar reads it too
    var key = A.id + '|' + CH.sym;
    if (!A.id || !CH.sym) return;
    if (!force && NEWS.key === key && NEWS.at !== null && now() - NEWS.at < 600000) { NEWS.timer = setTimeout(newsLoad, 600000); return; }
    if (NEWS.busy) return;
    if (NEWS.key !== key) { NEWS.data = null; NEWS.err = ''; }
    NEWS.busy = true; NEWS.key = key;
    getJSON(P + '/news.json?account=' + encodeURIComponent(A.id) + '&symbol=' + encodeURIComponent(CH.sym)).then(function (d) {
      if (NEWS.key !== key) return; NEWS.data = d; NEWS.err = ''; NEWS.at = now();
    }).catch(function (e) { if (NEWS.key === key) { NEWS.err = String((e && e.message) || e || 'not read'); NEWS.at = now() - 540000; } })
      .then(function () { NEWS.busy = false; if (NEWS.key !== key) { newsLoad(true); return; } NEWS.timer = setTimeout(newsLoad, 60000); if (IND.sm.on) { indCompute(); tradeLines(); } CH.redraw(); legend(null); noteRender(); sideRender(true); });
  }
  // The second witness of the clock: a quote that changed in the last seconds carries the broker's own time. When
  // it is more than ten minutes away from what the rule gives, no circle is drawn. With no fresh quote the rule stands alone.
  function newsClock() {
    var d = NEWS.data; if (!d || !d.clock || !isNum(d.server_now) || NEWS.at === null) return 'unknown';
    var want = d.server_now + (now() - NEWS.at) / 1000, q = (ST && ST.quotes) || {}, seen = null;
    Object.keys(q).forEach(function (s) { if (q[s] && isNum(q[s].age_s) && q[s].age_s < 15 && isNum(q[s].time) && (seen === null || q[s].time > seen)) seen = q[s].time; });
    if (seen === null || !linkLive()) return 'rule';
    return Math.abs(seen - want) > 600 ? 'disagree' : 'agree';
  }
  function newsDrawn() { var c = newsClock(); return IND.news.on && NEWS.data && (c === 'rule' || c === 'agree') ? NEWS.data.events.filter(function (e) { return isNum(e.server); }) : []; }
  function newsBar(e) { var i = barIndex(e.server); return i == null ? null : Math.floor(i + 1e-9); }
  function newsAt(i) { return newsDrawn().filter(function (e) { return newsBar(e) === i; }); }
  function newsPaint(ctx, w, h) {
    NEWS.hits = [];
    var by = {}, ts = CH.chart.timeScale(), y0 = h - 12 - (($('srvtime') && $('srvtime').offsetHeight) || 0);   // above the clock line, never under it
    newsDrawn().forEach(function (e) { var i = newsBar(e); if (i != null) (by[i] = by[i] || []).push(e); });
    Object.keys(by).forEach(function (i) {
      var x = ts.logicalToCoordinate(Number(i)), list = by[i]; if (x == null || x < 0 || x > w) return;
      var rank = {high: 0, medium: 1, low: 2};
      list.sort(function (a, b) { return (rank[a.impact] == null ? 3 : rank[a.impact]) - (rank[b.impact] == null ? 3 : rank[b.impact]); });
      NEWS.hits.push({x: x, top: y0 - (Math.min(list.length, 3) - 1) * 14, bottom: y0, i: Number(i)});
      list.slice(0, 3).forEach(function (e, k) {
        ctx.beginPath(); ctx.arc(x, y0 - k * 14, 5.5, 0, 2 * Math.PI); ctx.fillStyle = IMPACT_COL[e.impact] || GREY; ctx.fill();
        ctx.lineWidth = 1.5; ctx.strokeStyle = '#e2e8f0'; ctx.stroke();
      });
      if (list.length > 3) { ctx.fillStyle = 'rgba(209,212,220,0.8)'; ctx.font = '9px sans-serif'; ctx.textAlign = 'center'; ctx.fillText('+' + (list.length - 3), x, y0 - 3 * 14 + 3); ctx.textAlign = 'left'; }
    });
  }
  // 5.314: a click (or a tap) on a circle opens the events of that bar. The places are the ones last painted.
  function newsHit(x, y) {
    var best = null;
    (NEWS.hits || []).forEach(function (h) { var dx = Math.abs(x - h.x); if (dx <= 12 && y >= h.top - 12 && y <= h.bottom + 12 && (!best || dx < best.dx)) best = {dx: dx, i: h.i}; });
    return best ? best.i : null;
  }
  function newsClick(x, y) {
    var i = newsHit(x, y); if (i === null) return false;
    var list = newsAt(i); if (!list.length) return false;
    var dg = dlgOpen('News · ' + CH.sym, 'News'), c = newsClock();
    list.forEach(function (e) {
      var row = el('div'); row.style.margin = '6px 0'; row.style.whiteSpace = 'normal';
      var dot = el('span', null, '● '); dot.style.color = IMPACT_COL[e.impact] || GREY; row.appendChild(dot); row.appendChild(el('span', null, newsWords(e))); dg.body.appendChild(row);
    });
    var f = el('div', 'fine', 'From the platform\u2019s calendar. Placed on the chart by the clock rule ' + NEWS.data.clock + (c === 'agree' ? ' (a live quote agrees).' : '.') + ' Missing values were not in the feed.'); f.style.whiteSpace = 'normal'; dg.body.appendChild(f);
    dg.foot.appendChild(btn('Close', 'mini', function () { dlgClose(); }));
    return true;
  }
  // 5.314: THE TICKET. A Stop Loss or Take Profit can be typed as a DISTANCE from the entry, in price (15 = 15.00
  // away). levelAt gives the price of it: a BUY's stop and a SELL's target are below the entry, the other two above.
  // null when it cannot be a price (no entry, no side, a distance that is not above 0, a result at or under 0).
  function levelAt(side, kind, entry, dist, digits) {
    if (!isNum(entry) || !isNum(dist) || !(entry > 0) || !(dist > 0) || (side !== 'BUY' && side !== 'SELL') || (kind !== 'sl' && kind !== 'tp')) return null;
    var p = Number(((side === 'BUY') === (kind === 'sl') ? entry - dist : entry + dist).toFixed(digits));
    return p > 0 ? p : null;
  }
  // A level more than a fifth of the price away from the entry is said aloud: it is most often a distance, or another
  // symbol's price, typed into a PRICE field. It is a sentence on the ticket, never a refusal: the server's rules decide.
  var FAR_SHARE = 0.2;
  function levelFar(entry, price) { return isNum(entry) && isNum(price) && entry > 0 && price > 0 && Math.abs(price - entry) / entry > FAR_SHARE; }
  // 5.314: the Fibonacci levels of the last ZigZag leg, as thin dotted lines. Drawn only from current bars.
  function fibLines(put) {
    if (!IND.fib.on || !CH.fib || !linkLive()) return;
    CH.fib.levels.forEach(function (l, k) { put('fb' + k, l.price, 'rgba(245,158,11,0.8)', 1, 'fib ' + l.r); });
  }
  // 5.314: MARKET WATCH GROUPS. The group of a symbol is the BROKER'S OWN folder for it (the symbol's `path`, without
  // the symbol's name when the path ends in it). No group is invented: a symbol whose folder the broker did not give
  // is under "Other".
  function mwGroup(path, sym) {
    var p = typeof path === 'string' ? path.split(/[\\/]/).filter(function (s) { return s.trim(); }) : [];
    if (p.length && p[p.length - 1] === sym) p.pop();
    return p.join(' › ');
  }
  // list: the watch list in its own order; pathOf(sym); on: grouping wanted; closed: {group: true}. Gives the rows to
  // draw, in order: {g, n, closed} for a group's head, {sym, hide} for a symbol. With no folder known at all: flat.
  function mwOrder(list, pathOf, on, closed) {
    var names = [], by = {};
    list.forEach(function (s) { var g = mwGroup(pathOf(s), s); if (!by[g]) { by[g] = []; names.push(g); } by[g].push(s); });
    if (!on || (names.length === 1 && names[0] === '')) return list.map(function (s) { return {sym: s, hide: false}; });
    var out = [];
    names.forEach(function (g) {
      var name = g || 'Other', shut = !!(closed && closed[name]);
      out.push({g: name, n: by[g].length, closed: shut}); by[g].forEach(function (s) { out.push({sym: s, hide: shut}); });
    });
    return out;
  }
  function newsWords(e) {
    var t = new Date(e.utc * 1000).toISOString(), v = function (name, x) { return x == null || x === '' ? '' : ' · ' + name + ' ' + x; };
    return t.slice(5, 10) + ' ' + t.slice(11, 16) + ' UTC · ' + (e.currency || '—') + ' · ' + e.title + ' · ' + (e.impact || 'impact —') + v('actual', e.actual) + v('expected', e.expected) + v('previous', e.previous);
  }
  function newsLegend(i) {
    var h = ''; newsAt(i).slice(0, 4).forEach(function (e) { h += '<div><span style="color:' + esc(IMPACT_COL[e.impact] || GREY) + '">●</span> ' + esc(newsWords(e)) + '</div>'; });
    return h;
  }

  // ── the note: what the closed bars of this chart say, in words. Opened from PLAN in the legend or the menu. ──
  function noteOpen() {
    var dg = dlgOpen('Plan and reading', 'Plan and reading'); NOTE.open = true; NOTE.body = dg.body; dg.onClose = function () { NOTE.open = false; NOTE.body = null; };
    dg.foot.appendChild(btn('Close', 'mini', function () { dlgClose(); }));
    noteRender(); newsLoad(false);
  }
  function noteRender() {
    if (!NOTE.open || !NOTE.body) return;
    var box = NOTE.body, d = digitsOf(CH.sym), tf = CH.tf, b = CH.bars, n = Math.max(2, Math.min(10, IND.sw.n | 0)), pl = CH.plan, q = quote(CH.sym), a = barsAge();
    box.textContent = '';
    function h(t) { box.appendChild(el('h5', null, t)); }
    function p(t, cls) { var e = el('div', cls || null, t); e.style.margin = '3px 0'; e.style.whiteSpace = 'normal'; box.appendChild(e); return e; }
    p(CH.sym + ' · ' + tf + ' · fixed rules on CLOSED bars · no AI · UNTESTED · not an order, nothing is sent', 'fine');
    if (!b.length || b.length <= 2 * n + 16) { p('Too few closed bars on the chart for a reading.', 'amber'); return; }
    if (!planCurrent()) p('NOT CURRENT: ' + (linkLive() ? 'the bars are ' + (a === null ? 'of unknown age' : fAge(a) + ' old') : 'the link to the broker is not live') + '. What follows is what the last bars read said, not what the market says now.', 'amber');
    var s = TA.structure(b, n), last = b[b.length - 2];
    h('1. What the bars say');
    var hs = s.swings.filter(function (w) { return w.hi; }).slice(-1)[0], ls = s.swings.filter(function (w) { return !w.hi; }).slice(-1)[0], br = s.breaks.slice(-1)[0], sw = s.sweeps.slice(-1)[0];
    p('Last closed bar: ' + fSrv(last.time, true) + ' server, close ' + fPrice(last.close, d) + '.' + (q ? ' Now: bid ' + fPrice(q.bid, d) + ' · ask ' + fPrice(q.ask, d) + (isNum(q.age_s) ? ' · quote ' + fAge(q.age_s) + ' old' : ' · quote age not known') + '.' : ' No quote.'));
    p('Structure: ' + (br ? 'the last break is a ' + br.type + (br.dir === 1 ? ' ↑ (a bar closed above ' : ' ↓ (a bar closed below ') + fPrice(br.level, d) + ') at ' + fSrv(br.time, true) + ' server: ' + (br.dir === 1 ? 'the last word is UP' : 'the last word is DOWN') + '.' : 'no break yet on these bars: NO direction.'));
    p('Swings: ' + (hs ? 'last swing high ' + fPrice(hs.price, d) + ' (' + hs.label + ')' : 'no swing high') + ' · ' + (ls ? 'last swing low ' + fPrice(ls.price, d) + ' (' + ls.label + ')' : 'no swing low') + '.' + (sw ? ' Last sweep: of the ' + (sw.dir === 1 ? 'high ' : 'low ') + fPrice(sw.level, d) + ' at ' + fSrv(sw.time, true) + '.' : ''));
    h('2. Levels near the price');
    var lv = TA.sr(b, n, s.swings), res = lv.filter(function (z) { return z.kind === 'resistance'; }).sort(function (x, y) { return x.level - y.level; })[0], sup = lv.filter(function (z) { return z.kind === 'support'; }).sort(function (x, y) { return y.level - x.level; })[0];
    function z1(name, z) { return name + ': ' + (z ? fPrice(z.low, d) + (z.high !== z.low ? ' – ' + fPrice(z.high, d) : '') + ' (' + z.touches + (z.touches === 1 ? ' swing, weak' : ' swings') + ')' : 'none on these bars'); }
    p(z1('Nearest resistance', res) + ' · ' + z1('nearest support', sup) + '. A level can change when a new swing forms.');
    var fv = s.fvg.filter(function (z) { return !z.filled; }).slice(-2), obs = s.ob.filter(function (z) { return !z.broken; }).slice(-2);
    p('Open fair value gaps: ' + (fv.length ? fv.map(function (z) { return (z.dir === 1 ? 'bullish ' : 'bearish ') + fPrice(z.bottom, d) + ' – ' + fPrice(z.top, d); }).join(' · ') : 'none') + '. Order blocks: ' + (obs.length ? obs.map(function (z) { return (z.dir === 1 ? 'bullish ' : 'bearish ') + fPrice(z.bottom, d) + ' – ' + fPrice(z.top, d); }).join(' · ') : 'none') + '.');
    p('ATR(14) of the last closed bar: ' + (pl && isNum(pl.atr) ? fPrice(pl.atr, d) : '—') + '.', 'fine');
    h('3. The two plans');
    if (!pl) p('No plan: too few closed bars.', 'amber');
    else {
      p('Now: ' + planHead(pl, d) + '.', pl.head === 'BUY' ? 'up' : pl.head === 'SELL' ? 'down' : null).style.fontWeight = '600';
      [pl.buy, pl.sell].forEach(function (x) {
        p(planWords(x, tf, d));
        if (x.state === 'CONFIRMED' && planCurrent()) box.appendChild(btn('Put the ' + x.side + ' numbers in an order ticket (' + x.side + ' LIMIT — nothing is sent)', 'mini', function () { planToTicket(x); }));
      });
      p('"Confirmed" means one ' + tf + ' bar has CLOSED beyond the level. "Retest" means price comes back to that level afterwards. Stop ' + IND.plan.sl + ' × ATR, targets ' + IND.plan.tp1 + ' and ' + IND.plan.tp2 + ' × ATR. These rules are fixed and UNTESTED: nobody has counted whether they win.', 'fine');
    }
    h('4. Calendar');
    var nd = NEWS.data, nowS = nd ? nd.now_utc + (NEWS.at !== null ? (now() - NEWS.at) / 1000 : 0) : null;
    if (!nd) p(NEWS.err ? 'The calendar could not be read: ' + NEWS.err + '. News: UNKNOWN.' : 'Reading the calendar …', NEWS.err ? 'amber' : 'fine');
    else {
      var next = nd.events.filter(function (e) { return e.utc >= nowS; }).slice(0, 6), past = nd.events.filter(function (e) { return e.utc < nowS; }).slice(-3);
      if (!isNum(nd.stored_until) || nd.stored_until < nowS) p('The calendar holds no event after now for any asset: what is coming is UNKNOWN, not "no news".', 'amber');
      else if (!next.length) p('No event stored for ' + nd.asset + ' in the next ' + nd.ahead_days + ' days (the calendar reaches to ' + new Date(nd.stored_until * 1000).toISOString().slice(0, 10) + ').');
      next.forEach(function (e) { p('Next: ' + newsWords(e)); });
      past.reverse().forEach(function (e) { p('Before: ' + newsWords(e), 'fine'); });
      var c = newsClock();
      p(c === 'unknown' ? 'Circles on the chart: none. The clock of this broker\'s server is NOT KNOWN here, so an event has no place on the time axis.' : c === 'disagree' ? 'Circles on the chart: none. The broker\'s live quotes and the clock rule disagree by more than ten minutes.' : 'Circles on the chart are placed by the clock rule ' + nd.clock + (c === 'agree' ? ' (a live quote agrees).' : ' (no live quote to check it against now).'), c === 'rule' || c === 'agree' ? 'fine' : 'amber');
    }
  }
  function planOnBars() { noteRender(); }
  // A plan is shown as current only while its bars are: the moment that changes (fresh bars arrive, the link goes),
  // the legend, the plan's lines and the open note are drawn again. Called after every read of the bars and of the state.
  function planTick() { var pc = planCurrent() + '|' + setupsCurrent(); if (pc === CH.planCur) return; CH.planCur = pc; legend(null); tradeLines(); noteRender(); setupsOnBars(); }
  // 5.315: the Setups tab is drawn again when the bars or their current-ness change.
  function setupsOnBars() { if (typeof tabsRender === 'function' && TB.btn.setups) tabsRender(); }
{% endraw %}
