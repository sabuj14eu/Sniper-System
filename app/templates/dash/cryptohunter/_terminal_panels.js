{% raw %}
  // ── the screen itself (v5.299): panel sizes, the pair's Details and Performance, search, keys, layouts, picture ──
  // Everything here is the person's own arrangement of the screen, kept in this browser. Details and Performance are
  // read from this server (GET, read-only) and show its numbers as they are: no total, no verdict of this screen's own.
  function sizeApply() {
    var desk = !mq.matches, r = $('cht-right'), w = $('cht-watch'), s = $('cht-side'), d = $('cht-toolbox'), z = state.sizes;
    r.style.width = desk && z.right ? clamp(z.right, 260, Math.max(260, window.innerWidth - 420)) + 'px' : '';
    var both = desk && state.panels.watch && state.panels.side && z.watch;
    w.style.flex = both ? '0 0 ' + clamp(z.watch, 15, 85) + '%' : ''; s.style.flex = both ? '1 1 0' : '';
    d.style.height = desk && state.panels.toolbox ? clamp(z.dock || 300, 120, Math.max(120, window.innerHeight - 260)) + 'px' : '';
  }
  [['cht-split-right', function (ev) { state.sizes.right = Math.round(window.innerWidth - ev.clientX - 2); }],
   ['cht-split-watch', function (ev) { var r = $('cht-right').getBoundingClientRect(); if (r.height > 0) state.sizes.watch = Math.round((ev.clientY - r.top) / r.height * 100); }],
   ['cht-split-dock', function (ev) { state.sizes.dock = Math.round($('cht-toolbox').getBoundingClientRect().bottom - ev.clientY); }]
  ].forEach(function (d) {
    var bar = $(d[0]), on = false;
    bar.addEventListener('pointerdown', function (ev) { if (ev.button !== 0) return; on = true; bar.classList.add('drag'); try { bar.setPointerCapture(ev.pointerId); } catch (e) {} ev.preventDefault(); });
    bar.addEventListener('pointermove', function (ev) { if (!on) return; d[1](ev); sizeApply(); });
    var end = function (ev) { if (!on) return; on = false; bar.classList.remove('drag'); try { bar.releasePointerCapture(ev.pointerId); } catch (e) {} save(); setTimeout(function () { panes.forEach(placeSubs); }, 60); };
    bar.addEventListener('pointerup', end); bar.addEventListener('pointercancel', end);
    bar.addEventListener('dblclick', function () { delete state.sizes[d[0].replace('cht-split-', '')]; sizeApply(); save(); });      // back to the first size
  });
  window.addEventListener('resize', sizeApply);

  // ── how the bars are drawn ──
  $('cht-type').addEventListener('change', function () { state.type = TYPES.indexOf($('cht-type').value) >= 0 ? $('cht-type').value : 'candles'; save(); rebuild(); });
  $('cht-dock-toggle').addEventListener('click', function (ev) { ev.stopPropagation(); state.panels.toolbox = !state.panels.toolbox; markControls(); save(); if (state.panels.toolbox) dockOpen(); });
  $('cht-wl-fav').addEventListener('click', function () { state.favOnly = !state.favOnly; save(); renderWl(); });

  // ── the pair's side panel: Plans · Details · Performance ──
  var side = {key: '', at: 0};
  function jsonGet(path) {
    return fetch(PREFIX + path, {credentials: 'same-origin', headers: {'Accept': 'application/json'}, cache: 'no-store'})
      .then(function (r) { if (r.redirected || !r.ok || (r.headers.get('content-type') || '').indexOf('application/json') < 0) throw new Error(r.redirected ? 'signed out' : 'HTTP ' + r.status); return r.json(); });
  }
  function sideShown() { return mq.matches ? state.mview === 'plans' : !!state.panels.side; }
  function notRead(host, what, e) { clear(host); host.appendChild(el('div', 'text-rose-400', what + ' NOT READ (' + ((e && e.message) || e) + ') — nothing is shown.')); }
  function td(text, cls, title) { var n = el('td', cls || null, text); if (title) n.title = title; return n; }
  function pctText(v) { return v === null || v === undefined ? '—' : (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(2) + '%'; }
  function rText(v, d) { return v === null || v === undefined ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d === undefined ? 2 : d) + 'R'; }
  function loadSide() {
    if (!sideShown() || !state.symbol || state.stab === 'plans') return;
    var sym = state.symbol, tab = state.stab, host = $('cht-stab-' + tab), key = tab + '|' + sym;
    if (side.key !== key) { clear(host); host.appendChild(el('div', 't-dim', 'reading…')); }
    side.key = key;
    jsonGet('/terminal/' + (tab === 'details' ? 'overview' : 'performance') + '?symbol=' + encodeURIComponent(sym))
      .then(function (d) { if (side.key !== key) return; if (d.error) throw new Error(d.error); (tab === 'details' ? renderDetails : renderPerf)(host, d); })
      .catch(function (e) { if (side.key !== key) return; notRead(host, tab === 'details' ? 'DETAILS' : 'PERFORMANCE', e); });          // an old reading is not left on the screen
  }
  document.querySelectorAll('#cht-stabs [data-stab]').forEach(function (b) { b.addEventListener('click', function () { state.stab = b.dataset.stab; side.key = ''; markControls(); save(); loadSide(); }); });

  function renderDetails(host, d) {
    clear(host);
    var dg = (mainPane() || {digits: 2}).digits, head = el('div', null);
    head.appendChild(el('span', null, d.symbol)); head.firstChild.style.cssText = 'font-weight:600;color:#fff';
    head.appendChild(el('span', 't-dim t-small', '  stored closed bars · read ' + hhmm(d.as_of).slice(11)));
    if (d.test_data) head.appendChild(el('span', 'text-amber-300 t-small', '  TEST DATA — SYNTHETIC'));
    host.appendChild(head);
    // the move over fixed spans, each from whole stored bars or not at all
    var c1 = el('div', 't-card'), h1 = el('div', 't-h', 'Change — stored closes'); c1.appendChild(h1);
    var grid = el('div', 't-stat'); grid.style.gridTemplateColumns = 'repeat(5, minmax(0, 1fr))';
    d.spans.forEach(function (s) {
      var cell = el('div'), v = el('b', s.pct === null || s.pct === undefined ? 't-dim' : s.pct >= 0 ? 't-up' : 't-down', pctText(s.pct));
      cell.appendChild(el('i', null, s.label)); cell.appendChild(v);
      cell.title = s.pct === null || s.pct === undefined ? 'NOT SHOWN — ' + s.why : 'close of ' + hhmm(s.to) + ' against the close of ' + hhmm(s.from) + ' (' + s.bars + ' stored ' + s.tf + ' bars)';
      grid.appendChild(cell);
    });
    c1.appendChild(grid);
    var missing = d.spans.filter(function (s) { return s.pct === null || s.pct === undefined; });
    if (missing.length) c1.appendChild(el('div', 't-note', 'Not shown: ' + missing.map(function (s) { return s.label + ' (' + s.why + ')'; }).join(' · ')));
    var r = d.range_24h;
    if (r && r.high > r.low) {
      var bar = el('div', 't-range'), mark = el('i'); mark.style.left = 'calc(' + clamp((r.close - r.low) / (r.high - r.low) * 100, 0, 100).toFixed(1) + '% - 1px)'; bar.appendChild(mark); c1.appendChild(bar);
      var ends = el('div', 't-note t-num'); ends.style.cssText = 'display:flex;justify-content:space-between';
      ends.appendChild(el('span', null, 'low ' + fmt(r.low, dg))); ends.appendChild(el('span', null, '24h range')); ends.appendChild(el('span', null, 'high ' + fmt(r.high, dg)));
      bar.title = ends.title = 'from ' + r.source + ', ' + hhmm(r.from) + ' to ' + hhmm(r.to) + '; the mark is the newest stored 1h close';
      c1.appendChild(ends);
    }
    host.appendChild(c1);
    // one row per timeframe
    var c2 = el('div', 't-card'); c2.appendChild(el('div', 't-h', 'Every timeframe — at its newest stored closed bar'));
    var tbl = el('table', 't-tbl'), tr = el('tr');
    [['TF', ''], ['Trend', 'EMA 20 against EMA 50 of the closes'], ['vs E200', 'the close against its EMA 200; n/a = fewer than 200 stored bars, so there is no EMA 200 yet'], ['RSI', 'Wilder RSI ' + RSI_PERIOD], ['MACD', 'side of the MACD histogram (12 / 26 / 9)'], ['ATR %', 'ATR 14 as a share of the close'], ['RVOL', 'the bar\'s quote volume / the median of the ' + RVOL_BASE + ' bars before it'], ['Age', 'how long ago the newest stored bar closed; amber and STALE when that is older than its timeframe allows']]
      .forEach(function (h) { var th = el('th', null, h[0]); if (h[1]) th.title = h[1]; tr.appendChild(th); });
    tbl.appendChild(tr);
    d.rows.forEach(function (x) {
      var row = el('tr', x.freshness.state === 'LIVE' ? null : 'old'), b = el('td');
      var tfb = el('button', 't-mini', x.tf); tfb.type = 'button'; tfb.title = 'chart this timeframe'; tfb.addEventListener('click', function () { if (state.layout === '4') state.layout = '1'; state.tf = x.tf; rebuild(); });
      b.appendChild(tfb); row.appendChild(b);
      row.appendChild(td(x.trend || '—', x.trend === 'UP' ? 't-up' : x.trend === 'DOWN' ? 't-down' : 't-dim'));
      row.appendChild(td(x.vs_ema200 ? x.vs_ema200.toLowerCase() : 'n/a', x.vs_ema200 === 'ABOVE' ? 't-up' : x.vs_ema200 === 'BELOW' ? 't-down' : 't-dim', x.ema200 === null ? 'no EMA 200 yet: fewer than 200 stored bars' : 'EMA 200 = ' + fmt(x.ema200, dg)));
      var rs = td(x.rsi === null ? '—' : x.rsi.toFixed(1)); if (x.rsi !== null) rs.style.color = x.rsi >= 70 ? DOWN : x.rsi <= 30 ? UP : ''; row.appendChild(rs);
      row.appendChild(td(x.macd_side === null ? '—' : x.macd_side === '+' ? '▲' : x.macd_side === '-' ? '▼' : '0', x.macd_side === '+' ? 't-up' : x.macd_side === '-' ? 't-down' : 't-dim'));
      row.appendChild(td(x.atr_pct === null ? '—' : x.atr_pct.toFixed(2) + '%'));
      row.appendChild(td(x.rvol === null ? '—' : x.rvol.toFixed(2) + '×', x.rvol !== null && x.rvol >= 1.5 ? 't-up' : null));
      var f = x.freshness, age = f.age_min !== null && f.age_min !== undefined ? ago(f.age_min) : '', st = td(!x.n ? 'NONE' : f.state === 'LIVE' ? age : f.state + ' ' + age, f.state === 'LIVE' ? 't-up' : 'text-amber-400',
        x.n ? x.n + ' stored bars read' + (x.gaps ? ', ' + x.gaps + ' hole' + (x.gaps === 1 ? '' : 's') : '') + ' · last closed ' + hhmm(x.last_close) : 'no stored candle on this timeframe');
      row.appendChild(st); tbl.appendChild(row);
    });
    c2.appendChild(tbl);
    if (d.rows.some(function (x) { return x.n && x.freshness.state !== 'LIVE'; })) c2.appendChild(el('div', 't-note', 'A greyed row is STALE: its newest stored bar is older than its timeframe allows. Its numbers are of that old bar, not of now.'));
    host.appendChild(c2);
    host.appendChild(el('div', 't-note', d.note));
  }

  function tile(label, value, cls, title) { var n = el('div'); n.appendChild(el('i', null, label)); n.appendChild(el('b', cls || null, value)); if (title) n.title = title; return n; }
  function tone(v) { return v === null || v === undefined ? 't-dim' : v > 0 ? 't-up' : v < 0 ? 't-down' : ''; }
  function statTiles(s) {
    var g = el('div', 't-stat');
    g.appendChild(tile('Resolved', String(s.n), null, s.wins + ' won · ' + s.losses + ' lost · ' + s.breakeven + ' flat (a win or a loss is more than 0.05 R)'));
    g.appendChild(tile('Win rate', s.win_rate_pct === null ? '—' : s.win_rate_pct.toFixed(1) + '%', null, 'wins / every resolved signal'));
    g.appendChild(tile('Mean R', rText(s.mean_r, 3), tone(s.mean_r), 'median ' + rText(s.median_r, 3)));
    g.appendChild(tile('Gross R', rText(s.gross_r), tone(s.gross_r), 'sum of result R before costs'));
    g.appendChild(tile('Net R (est.)', rText(s.net_r), tone(s.net_r), 'after the cost ESTIMATE, over the ' + s.n_with_cost_model + ' signal(s) that carry one'));
    g.appendChild(tile('Profit factor', s.profit_factor === null ? '—' : s.profit_factor.toFixed(2), null, s.profit_factor === null ? s.profit_factor_note : 'sum of wins / sum of losses, gross'));
    g.appendChild(tile('Max drawdown', s.max_drawdown_r === null ? '—' : rText(s.max_drawdown_r), s.max_drawdown_r === null ? 't-dim' : 't-down', s.max_drawdown_r === null ? s.max_drawdown_note : 'deepest fall of the running sum'));
    return g;
  }
  function curveCanvas(host, curve) {              // the running sum of result R, trade by trade — drawn here, no time axis is implied
    var box = el('div', 't-curve'), cv = el('canvas'); box.appendChild(cv); host.appendChild(box);
    var W = Math.max(120, box.clientWidth || 300), H = 130, r = window.devicePixelRatio || 1; cv.width = W * r; cv.height = H * r; cv.style.width = W + 'px'; cv.style.height = H + 'px';
    var ctx = cv.getContext('2d'); ctx.scale(r, r);
    var vals = [0].concat(curve.map(function (c) { return c.cum; })), lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
    if (hi === lo) { hi += 1; lo -= 1; }
    var padL = 6, padR = 46, padT = 8, padB = 8, X = function (i) { return padL + (W - padL - padR) * (vals.length > 1 ? i / (vals.length - 1) : 0); }, Y = function (v) { return padT + (H - padT - padB) * (1 - (v - lo) / (hi - lo)); };
    ctx.strokeStyle = '#2f3646'; ctx.setLineDash([3, 3]); ctx.beginPath(); ctx.moveTo(padL, Y(0)); ctx.lineTo(W - padR, Y(0)); ctx.stroke(); ctx.setLineDash([]);
    var end = vals[vals.length - 1], col = end >= 0 ? UP : DOWN;
    ctx.beginPath(); vals.forEach(function (v, i) { if (i) ctx.lineTo(X(i), Y(v)); else ctx.moveTo(X(i), Y(v)); });
    ctx.strokeStyle = col; ctx.lineWidth = 1.6; ctx.stroke();
    ctx.lineTo(X(vals.length - 1), Y(0)); ctx.lineTo(X(0), Y(0)); ctx.closePath(); ctx.fillStyle = end >= 0 ? 'rgba(38,166,154,0.12)' : 'rgba(239,83,80,0.12)'; ctx.fill();
    ctx.font = '10px ui-monospace, Menlo, Consolas, monospace'; ctx.textBaseline = 'middle'; ctx.fillStyle = '#787b86';
    ctx.fillText((hi > 0 ? '+' : '') + hi.toFixed(1) + 'R', W - padR + 4, Y(hi) + 2); ctx.fillText((lo > 0 ? '+' : '') + lo.toFixed(1) + 'R', W - padR + 4, Y(lo) - 2);
    if (Math.abs(Y(0) - Y(hi)) > 12 && Math.abs(Y(0) - Y(lo)) > 12) ctx.fillText('0', W - padR + 4, Y(0));
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(X(vals.length - 1), Y(end), 2.5, 0, 6.3); ctx.fill();
  }
  function renderPerf(host, d) {
    clear(host);
    var t = d.total, head = el('div'); head.appendChild(el('span', null, 'The scanner\'s paper record')); head.firstChild.style.cssText = 'font-weight:600;color:#fff';
    head.appendChild(el('span', 't-dim t-small', '  read ' + hhmm(d.as_of).slice(11) + ' · real data only, synthetic excluded'));
    host.appendChild(head);
    host.appendChild(el('div', 't-note', d.validation)); host.lastChild.style.cssText = 'color:#fbbf24;margin:4px 0 8px';
    var c1 = el('div', 't-card'), h1 = el('div', 't-h', 'All pairs — resolved signals'); h1.appendChild(chipEv(t.label)); c1.appendChild(h1);
    c1.appendChild(statTiles(t));
    c1.appendChild(el('div', 't-note', t.verdict + ' · ' + d.signals + ' signals in all: ' + d.open + ' open, ' + d.unfilled + ' unfilled, ' + d.ambiguous + ' ambiguous · final holdout: ' + d.holdout)); c1.lastChild.style.marginTop = '6px';
    host.appendChild(c1);
    var c2 = el('div', 't-card'), h2 = el('div', 't-h', 'Running sum of result R'); h2.appendChild(chipEv(d.curve_label)); c2.appendChild(h2);
    if (d.curve.length) {
      var lowest = Math.min.apply(null, d.curve.map(function (c) { return c.dd; }));
      c2.appendChild(el('div', 't-num', 'after ' + d.curve_total + ' resolved: ' + rText(d.curve[d.curve.length - 1].cum) + ' · deepest fall from a high ' + rText(lowest)));
      host.appendChild(c2); curveCanvas(c2, d.curve);
      if (d.curve.length < d.curve_total) c2.appendChild(el('div', 't-note', 'the newest ' + d.curve.length + ' of ' + d.curve_total + ' are drawn'));
    } else { c2.appendChild(el('div', 't-dim', 'No resolved signal yet — there is no line to draw.')); host.appendChild(c2); }
    c2.appendChild(el('div', 't-note', d.note));
    // family × side, in name order — never ranked
    var c3 = el('div', 't-card'); c3.appendChild(el('div', 't-h', 'By family and side — in name order, not ranked'));
    if (d.cells.length) {
      var tbl = el('table', 't-tbl'), tr = el('tr'); ['Family', 'Side', 'n', 'Win %', 'Mean R', 'Evidence'].forEach(function (h) { tr.appendChild(el('th', null, h)); }); tbl.appendChild(tr);
      d.cells.forEach(function (c) {
        var row = el('tr'); row.appendChild(td(c.family)); row.appendChild(td(c.direction, c.direction === 'BUY' ? 't-up' : 't-down')); row.appendChild(td(String(c.n)));
        row.appendChild(td(c.win_rate_pct === null ? '—' : c.win_rate_pct.toFixed(1))); row.appendChild(td(rText(c.mean_r, 3), tone(c.mean_r), 'gross ' + rText(c.gross_r) + ' over ' + c.n));
        row.appendChild(td((c.label || '').split(' — ')[0], 't-dim', c.label + ' · ' + c.verdict)); row.firstChild.style.cssText = 'font-size:10.5px;max-width:120px;overflow:hidden;text-overflow:ellipsis'; row.firstChild.title = c.family; tbl.appendChild(row);
      });
      c3.appendChild(tbl);
    } else c3.appendChild(el('div', 't-dim', 'No resolved signal yet.'));
    host.appendChild(c3);
    // this pair alone
    var c4 = el('div', 't-card'), h4 = el('div', 't-h', d.symbol + ' alone'); c4.appendChild(h4);
    if (d.pair && d.pair.n) {
      h4.appendChild(chipEv(d.pair.label)); c4.appendChild(statTiles(d.pair));
      var t2 = el('table', 't-tbl'), r2 = el('tr'); t2.style.marginTop = '6px'; ['Closed', 'Family', 'Side', 'Result', 'Status'].forEach(function (h) { r2.appendChild(el('th', null, h)); }); t2.appendChild(r2);
      d.pair_rows.forEach(function (s) {
        var row = el('tr'), a = el('a', 'text-brand', new Date(s.time * 1000).toISOString().slice(5, 16).replace('T', ' ')), c0 = el('td'); a.href = PREFIX + '/signal/' + encodeURIComponent(s.signal_id); a.dataset.chtPanel = '1'; c0.appendChild(a); row.appendChild(c0);
        row.appendChild(td(s.family)); row.appendChild(td(s.direction, s.direction === 'BUY' ? 't-up' : 't-down')); row.appendChild(td(rText(s.result_r), tone(s.result_r))); row.appendChild(td(s.status, 't-dim')); t2.appendChild(row);
      });
      c4.appendChild(t2);
    } else c4.appendChild(el('div', 't-dim', 'No resolved real signal of ' + d.symbol + ' yet.'));
    host.appendChild(c4);
  }
  function chipEv(label) { var n = el('span', 't-chip' + (/^SAMPLE OK/.test(label || '') ? ' live' : ' warn'), label || '—'); n.style.marginLeft = 'auto'; n.title = 'Evidence Law: fewer than 20 is luck; judge at about 100'; return n; }

  // ── search a pair: press / or type a letter ──
  var srch = {rows: [], cur: 0};
  function searchOpen(first) {
    indMenu.classList.add('hide'); moreMenu.classList.add('hide');
    $('cht-search').classList.remove('hide'); var inp = $('cht-search-in'); inp.value = first || ''; searchList(); setTimeout(function () { inp.focus(); }, 0);
  }
  function searchClose() { $('cht-search').classList.add('hide'); }
  function searchGo(sym) { searchClose(); if (mq.matches) setMview('chart'); pickSymbol(sym); }
  function searchList() {
    var q = $('cht-search-in').value.toUpperCase().replace(/[^A-Z0-9]/g, ''), host = $('cht-search-list'); clear(host);
    var rows = WL.rows.filter(function (r) { return !q || r.symbol.indexOf(q) >= 0; });
    rows.sort(function (a, b) { return (a.symbol.indexOf(q) === 0 ? 0 : 1) - (b.symbol.indexOf(q) === 0 ? 0 : 1); });
    srch.rows = rows.slice(0, 60); srch.cur = Math.min(srch.cur, Math.max(0, srch.rows.length - 1));
    srch.rows.forEach(function (r, i) {
      var v = wlVal(r), b = el('button', 't-search-row' + (i === srch.cur ? ' cur' : '')); b.type = 'button';
      b.appendChild(el('span', null, (state.favs[r.symbol] ? '★ ' : '') + r.symbol)); b.appendChild(el('span', null, v.last === null || v.last === undefined ? '—' : fmt(v.last)));
      b.appendChild(el('span', v.chg === null || v.chg === undefined ? 't-dim' : v.chg >= 0 ? 't-up' : 't-down', v.chg === null || v.chg === undefined ? '—' : pctText(v.chg)));
      b.appendChild(el('span', 't-dim', (r.status || '').replace(/_/g, ' ').toLowerCase() + (v.live ? '' : ' · scan')));
      b.addEventListener('click', function () { searchGo(r.symbol); });
      host.appendChild(b);
    });
    if (!srch.rows.length) host.appendChild(el('div', 't-note', q ? 'No scanned pair has “' + q + '” in its name. Enter charts ' + q + ' as typed, if the scanner stores candles for it.' : 'No pair in the last complete scan.')), host.lastChild.style.padding = '10px 16px';
  }
  $('cht-search-in').addEventListener('input', function () { srch.cur = 0; searchList(); });
  $('cht-search-in').addEventListener('keydown', function (ev) {
    ev.stopPropagation();
    if (ev.key === 'Escape') searchClose();
    else if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { ev.preventDefault(); srch.cur = clamp(srch.cur + (ev.key === 'ArrowDown' ? 1 : -1), 0, Math.max(0, srch.rows.length - 1)); searchList(); var cur = document.querySelector('#cht-search-list .cur'); if (cur && cur.scrollIntoView) cur.scrollIntoView({block: 'nearest'}); }
    else if (ev.key === 'Enter') { var q = $('cht-search-in').value; if (srch.rows[srch.cur]) searchGo(srch.rows[srch.cur].symbol); else if (q.trim()) searchGo(q); }
  });
  $('cht-search').addEventListener('click', function (ev) { if (ev.target === $('cht-search')) searchClose(); });

  // ── keys ──
  var DRAWKEY = {t: 'trend', h: 'hline', v: 'vline', r: 'rect', f: 'fib', m: 'measure'};
  document.addEventListener('keydown', function (ev) {
    var tg = ev.target, tag = tg && tg.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (tg && tg.isContentEditable)) return;      // a key typed into a field is that field's
    if (ev.ctrlKey || ev.metaKey) return;
    var k = ev.key;
    if (ev.altKey) { var tool = DRAWKEY[(k || '').toLowerCase()] || DRAWKEY[(ev.code || '').replace('Key', '').toLowerCase()]; if (tool) { ev.preventDefault(); if (mq.matches) setMview('chart'); setTool(tool); } return; }
    if (k === 'Delete' || k === 'Backspace') { if (dRemoveSel()) ev.preventDefault(); return; }
    if (k === '/' || /^[a-zA-Z]$/.test(k)) { ev.preventDefault(); srch.cur = 0; searchOpen(k === '/' ? '' : k); return; }
    if (/^[1-9]$/.test(k) && TFS[Number(k) - 1] && state.layout !== '4') { state.tf = TFS[Number(k) - 1]; rebuild(); return; }
    if (k === 'ArrowLeft') { ev.preventDefault(); TOOLS.back(); } else if (k === 'ArrowRight') { ev.preventDefault(); TOOLS.fwd(); }
    else if (k === '+' || k === '=') TOOLS.zin(); else if (k === '-' || k === '_') TOOLS.zout();
  });

  // ── saved layouts (this browser only) ──
  var WKEY = 'bb-ch-terminal-layouts', WS_MAX = 12;
  function wsAll() { var o = {}; try { o = JSON.parse(localStorage.getItem(WKEY) || '{}') || {}; } catch (e) { o = {}; } return (o && typeof o === 'object' && !Array.isArray(o)) ? o : {}; }
  function wsRender() {
    var host = $('cht-ws-list'), all = wsAll(), names = Object.keys(all).sort(); clear(host);
    if (!names.length) host.appendChild(el('div', 't-note', 'None saved. Arrange the screen (timeframe, charts, studies, panels, sizes), name it, press Save.'));
    names.forEach(function (name) {
      var row = el('div', 't-us-row'), go = el('button', null, 'open'), rm = el('button', null, '✕'); go.type = rm.type = 'button'; rm.title = 'forget this layout';
      row.appendChild(el('span', 't-us-name', name)); row.appendChild(go); row.appendChild(rm); host.appendChild(row);
      go.addEventListener('click', function () {                          // the page reads a layout the same careful way it reads its own memory: it is loaded again
        var w = wsAll()[name]; if (!w || typeof w !== 'object') return;
        try { localStorage.setItem(KEY, JSON.stringify(Object.assign({}, w, {v: 2, symbol: state.symbol, tab: state.tab, favs: state.favs, favOnly: state.favOnly, drawHide: state.drawHide}))); } catch (e) { return; }
        location.assign(PREFIX + '/terminal?symbol=' + encodeURIComponent(state.symbol) + '&tf=' + encodeURIComponent(TFSEC[w.tf] ? w.tf : state.tf));
      });
      rm.addEventListener('click', function () { var a = wsAll(); delete a[name]; try { localStorage.setItem(WKEY, JSON.stringify(a)); } catch (e) {} wsRender(); });
    });
  }
  $('cht-ws-save').addEventListener('click', function () {
    var name = $('cht-ws-name').value.replace(/\s+/g, ' ').trim().slice(0, 24), all = wsAll();
    if (!name) { $('cht-ws-name').placeholder = 'a name first'; $('cht-ws-name').focus(); return; }
    if (!all[name] && Object.keys(all).length >= WS_MAX) { $('cht-ws-name').value = ''; $('cht-ws-name').placeholder = 'at most ' + WS_MAX + ' — forget one first'; return; }
    all[name] = JSON.parse(JSON.stringify(layoutOf()));
    try { localStorage.setItem(WKEY, JSON.stringify(all)); } catch (e) {}
    $('cht-ws-name').value = ''; wsRender();
  });
  $('cht-ws-name').addEventListener('keydown', function (ev) { if (ev.key === 'Enter') { ev.preventDefault(); $('cht-ws-save').click(); } });

  // ── a picture of the chart, made in this browser ──
  $('cht-shot').addEventListener('click', function () {
    var p = mainPane(); if (!p) return;
    var shot; try { shot = p.chart.takeScreenshot(true); } catch (e) { shot = null; }
    if (!shot) { setRead(false, 'the picture was NOT made (the chart did not give one)'); return; }
    var k = shot.width / Math.max(1, p.box.clientWidth), bar = 40 * k, cv = el('canvas'); cv.width = shot.width; cv.height = Math.round(shot.height + bar);
    var ctx = cv.getContext('2d'), c = p.c || {}, f = c.freshness || {};
    ctx.fillStyle = '#131722'; ctx.fillRect(0, 0, cv.width, cv.height); ctx.drawImage(shot, 0, Math.round(bar));
    ctx.textBaseline = 'middle'; ctx.font = '600 ' + Math.round(13 * k) + 'px -apple-system, Segoe UI, Roboto, Arial, sans-serif'; ctx.fillStyle = '#d1d4dc';
    ctx.fillText((p.sym || state.symbol) + ' · ' + p.tf + ' · ' + (c.source || '—').toUpperCase() + ' SPOT · stored closed bars ' + (p.notRead ? 'NOT READ' : (f.state || 'UNKNOWN')) + ' · last closed ' + hhmm(c.last_close) +
      (c.test_data ? ' · TEST DATA — SYNTHETIC MARKET' : ''), 10 * k, 12 * k, cv.width - 20 * k);
    ctx.font = Math.round(11 * k) + 'px -apple-system, Segoe UI, Roboto, Arial, sans-serif'; ctx.fillStyle = '#fda4af';
    ctx.fillText('Crypto Hunter Terminal — RESEARCH, NON-EXECUTABLE, display only · picture taken ' + new Date().toISOString().slice(0, 16).replace('T', ' ') + 'Z', 10 * k, 29 * k, cv.width - 20 * k);
    cv.toBlob(function (blob) {
      if (!blob) return;
      var a = el('a'), url = URL.createObjectURL(blob); a.href = url; a.download = (p.sym || state.symbol || 'chart') + '_' + p.tf + '_' + new Date().toISOString().slice(0, 16).replace(/[-:T]/g, '') + 'Z.png';
      document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
    }, 'image/png');
  });
{% endraw %}
