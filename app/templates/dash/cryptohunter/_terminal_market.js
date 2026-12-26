{% raw %}
  // ── MARKET OVERVIEW (v5.301): every pair of the scanner's newest list, its layer, and what moved ─────────────
  // Read from this server (GET /terminal/market), which reads ONLY the eligibility lists the scanner already stores.
  // A list is rebuilt every few hours: the screen says its time and its age, and says STALE when it is too old — it is
  // never shown as the market now. CORE / ACTIVE is a LABEL for reading results, not a gate; "vol ×" and the short lists
  // are MEASUREMENTS, not a plan and not a call to trade. Nothing here is kept in this browser. An answer
  // that does not arrive shows NOT READ and takes the earlier table and the earlier tags off the screen.
  var MK_PATH = '/terminal/market';
  var mk = {box: null, data: null, err: '', busy: false, tags: null, layer: 'ALL', sort: {k: '', d: -1}, rows: 10, msg: '', seq: 0};
  var MK_CHIPS = [['ALL', 'All'], ['CORE', 'Core'], ['ACTIVE', 'Active'], ['UNUSUAL', 'Unusual today'], ['NOT SCANNED', 'Not scanned'], ['EXCLUDED', 'Excluded']];
  var MK_COLS = [['symbol', 'Pair'], ['layer', 'Layer'], ['last', 'Last'], ['chg_24h_pct', 'Chg ≈24h'], ['quote_volume_24h', '24h volume'], ['vol_x', 'Vol ×'], ['range_24h_pct', '24h range'], ['spread_bps', 'Spread'], ['reason', 'Why not scanned']];
  var MK_LISTS = ['gainers', 'losers', 'volume', 'volatile', 'unusual', 'trades'];
  function mkStamp(iso) { return iso ? iso.slice(5, 16).replace('T', ' ') + 'Z' : '—'; }
  function mkX(v) { return v === null || v === undefined ? '—' : v.toFixed(2) + '×'; }
  function mkPct(v, d) { return v === null || v === undefined ? '—' : v.toFixed(d === undefined ? 2 : d) + '%'; }
  function mkLayerTag(layer, stale) {
    var cls = layer === 'CORE' ? 'core' : layer === 'ACTIVE' ? 'active' : layer === 'EXCLUDED' ? 'excl' : 'none';
    return el('span', 't-lay ' + cls + (stale ? ' old' : ''), layer);
  }

  // ── Market Watch: a one-letter layer tag on each row, C = CORE, A = ACTIVE (both called by renderWl) ──
  function mkTag(host, symbol) {
    var t = mk.tags, layer = t && t.layers ? t.layers[symbol] : null;
    if (layer !== 'CORE' && layer !== 'ACTIVE') return;
    var stale = t.snapshot.state !== 'LIST', n = mkLayerTag(layer, stale);
    n.textContent = layer.charAt(0);
    n.title = layer + ' · ' + t.snapshot.note + ' · ' + t.layer_note;
    host.appendChild(n);
  }
  function mkLegend() {
    var t = mk.tags;
    if (!t || !t.layers || !Object.keys(t.layers).length) return '';
    return ' · C core · A active' + (t.snapshot.state !== 'LIST' ? ' (STALE list)' : '');
  }
  function mkTagsLoad() {
    jsonGet(MK_PATH + '?view=tags')
      .then(function (d) { if (d.error) throw new Error(d.error); mk.tags = d; renderWl(); })
      .catch(function () { if (mk.tags) { mk.tags = null; renderWl(); } });          // no tag rather than an old tag
  }

  // ── the overview itself ──
  function mkBuild() {
    if (mk.box) return;
    var wrap = el('div', 't-market hide'), box = el('div'); wrap.id = 'cht-market'; wrap.setAttribute('role', 'dialog'); wrap.setAttribute('aria-label', 'market overview');
    var head = el('div', 't-mk-head');
    head.appendChild(el('span', 't-mk-title', 'Market overview'));
    var note = el('span', 't-small t-dim'); note.id = 'cht-mk-note'; head.appendChild(note);
    var right = el('span', 't-mk-right');
    var lab = el('label', 't-small t-dim', 'rows in a list '), sel = el('select', 't-sel'); sel.id = 'cht-mk-rows';
    [5, 10, 15].forEach(function (n) { var o = el('option', null, String(n)); o.value = String(n); sel.appendChild(o); });
    sel.value = String(mk.rows); sel.addEventListener('change', function () { mk.rows = parseInt(sel.value, 10) || 10; mkLoad(); });
    lab.appendChild(sel); right.appendChild(lab);
    var again = el('button', 't-mini', '⟳ read again'); again.type = 'button'; again.addEventListener('click', mkLoad); right.appendChild(again);
    var shut = el('button', 't-mini', '✕ close'); shut.type = 'button'; shut.id = 'cht-mk-close'; shut.addEventListener('click', mkClose); right.appendChild(shut);
    head.appendChild(right); box.appendChild(head);
    var body = el('div', 't-mk-body'); body.id = 'cht-mk-body'; box.appendChild(body);
    wrap.appendChild(box); wrap.addEventListener('click', function (ev) { if (ev.target === wrap) mkClose(); });
    root.appendChild(wrap); mk.box = wrap;
  }
  function mkShown() { return !!mk.box && !mk.box.classList.contains('hide'); }
  function mkOpen() { mkBuild(); mk.msg = ''; mk.box.classList.remove('hide'); mkLoad(); }
  function mkClose() { if (mk.box) mk.box.classList.add('hide'); }
  function mkLoad() {
    var my = ++mk.seq; mk.busy = true; mkRender();
    jsonGet(MK_PATH + '?rows=' + mk.rows)
      .then(function (d) { if (my !== mk.seq) return; if (d.error) throw new Error(d.error); mk.data = d; mk.err = ''; mk.busy = false; mkRender(); })
      .catch(function (e) { if (my !== mk.seq) return; mk.data = null; mk.err = (e && e.message) || String(e); mk.busy = false; mkRender(); });      // the earlier table is not left on the screen
  }
  function mkPick(r) {
    if (r.admitted) { mkClose(); if (mq.matches) setMview('chart'); pickSymbol(r.symbol); return; }
    mk.msg = r.symbol + ' — ' + r.layer + ': ' + (r.reason || 'no reason stored') + '. The scanner does not keep the candles of a pair it does not scan, so no chart is opened.';
    var m = $('cht-mk-msg'); if (m) { m.textContent = mk.msg; m.classList.remove('hide'); if (m.scrollIntoView) m.scrollIntoView({block: 'nearest'}); }
  }
  function mkCardFoot(card, at) {
    var f = el('div', 't-note t-mk-foot', 'list ' + mkStamp(at.list) + (at.compared_with ? ' · against ' + mkStamp(at.compared_with) + ' (' + at.compare_hours.toFixed(1) + ' h)' : ' · no comparison list'));
    f.title = 'the stored list this card was read from, and the stored list its change is measured against · ' + at.not_live;
    if (at.state !== 'LIST') { var s = el('b', 'text-rose-400', 'STALE · '); f.insertBefore(s, f.firstChild); }
    card.appendChild(f);
  }
  function mkStat(label, text, cls, title) { var c = el('div'); c.appendChild(el('i', null, label)); c.appendChild(el('b', cls || null, text)); if (title) c.title = title; return c; }
  function mkCards(host, d) {
    var o = d.overview, top = el('div', 't-mk-cards t-mk-top'), grid = el('div', 't-mk-cards'), c, g;
    // 1 — BTC, the stored total, how many pairs rose and fell
    c = el('div', 't-card'); c.appendChild(el('div', 't-h', 'BTC · total stored volume'));
    g = el('div', 't-stat'); g.style.gridTemplateColumns = 'repeat(2, minmax(0, 1fr))';
    g.appendChild(mkStat('BTCUSDT last', o.btc.last === null || o.btc.last === undefined ? '—' : fmt(o.btc.last)));
    g.appendChild(mkStat('BTC ≈24h', o.btc.chg_24h_pct === null || o.btc.chg_24h_pct === undefined ? 'NOT AVAILABLE' : pctText(o.btc.chg_24h_pct), o.btc.chg_24h_pct === null || o.btc.chg_24h_pct === undefined ? 't-dim' : o.btc.chg_24h_pct >= 0 ? 't-up' : 't-down', o.btc.why));
    g.appendChild(mkStat('24h volume, ' + o.volume.pairs + ' pairs', vol(o.volume.total_quote_volume_24h) + ' USDT', null, o.volume.note));
    g.appendChild(mkStat('volume ≈24h', o.volume.chg_pct === null || o.volume.chg_pct === undefined ? 'NOT AVAILABLE' : pctText(o.volume.chg_pct), o.volume.chg_pct === null || o.volume.chg_pct === undefined ? 't-dim' : o.volume.chg_pct >= 0 ? 't-up' : 't-down', o.volume.why || ('against ' + vol(o.volume.then) + ' USDT over ' + o.volume.pairs_then + ' pairs')));
    c.appendChild(g); if (o.btc.why || o.volume.why) c.appendChild(el('div', 't-note text-amber-400', o.btc.why || o.volume.why)); mkCardFoot(c, o.at); top.appendChild(c);
    // breadth
    var b = o.breadth; c = el('div', 't-card'); c.appendChild(el('div', 't-h', 'Breadth — pairs up and down'));
    if (!b.compared) c.appendChild(el('div', 'text-amber-400 t-small', b.why || 'NOT AVAILABLE'));
    else {
      g = el('div', 't-stat');
      g.appendChild(mkStat('up', String(b.up), 't-up')); g.appendChild(mkStat('down', String(b.down), 't-down')); g.appendChild(mkStat('unchanged', String(b.unchanged)));
      g.appendChild(mkStat('average', pctText(b.average_pct), b.average_pct >= 0 ? 't-up' : 't-down')); g.appendChild(mkStat('median', pctText(b.median_pct), b.median_pct >= 0 ? 't-up' : 't-down'));
      g.appendChild(mkStat('compared', b.compared + ' of ' + (b.compared + b.not_compared), null, b.note));
      c.appendChild(g);
      var bar = el('div', 't-mk-bar'), u = el('i'), n = el('i'), dn = el('i');
      u.style.cssText = 'background:var(--up);flex:' + b.up; n.style.cssText = 'background:#5b6272;flex:' + b.unchanged; dn.style.cssText = 'background:var(--down);flex:' + b.down;
      bar.appendChild(u); bar.appendChild(n); bar.appendChild(dn); c.appendChild(bar);
    }
    c.appendChild(el('div', 't-note', b.note)); mkCardFoot(c, o.at); top.appendChild(c);
    // 2 — share of the same total
    var s = o.share; c = el('div', 't-card'); c.appendChild(el('div', 't-h', 'Share of volume'));
    g = el('div', 't-stat');
    g.appendChild(mkStat('BTC', mkPct(s.btc_pct, 1))); g.appendChild(mkStat('ETH', mkPct(s.eth_pct, 1))); g.appendChild(mkStat('all others', mkPct(s.others_pct, 1)));
    c.appendChild(g);
    if (s.others_pct !== null && s.others_pct !== undefined) {
      var sbar = el('div', 't-mk-bar'), x1 = el('i'), x2 = el('i'), x3 = el('i');
      x1.style.cssText = 'background:#f59e0b;flex:' + (s.btc_pct || 0); x2.style.cssText = 'background:#60a5fa;flex:' + (s.eth_pct || 0); x3.style.cssText = 'background:#5b6272;flex:' + Math.max(0, s.others_pct);
      sbar.appendChild(x1); sbar.appendChild(x2); sbar.appendChild(x3); c.appendChild(sbar);
    }
    c.appendChild(el('div', 't-note', s.note + ' · of ' + vol(s.of) + ' USDT')); mkCardFoot(c, o.at); top.appendChild(c);
    // 3 — the six short lists
    MK_LISTS.forEach(function (key) {
      var L = o.lists[key]; c = el('div', 't-card'); c.dataset.mkList = key;
      c.appendChild(el('div', 't-h', L.title)); c.firstChild.title = L.basis;
      if (!L.rows.length) c.appendChild(el('div', L.why ? 'text-amber-400 t-small' : 't-dim t-small', L.why || 'no pair in this list'));
      L.rows.forEach(function (r) {
        var row = el('button', 't-mk-row'); row.type = 'button';
        var nm = el('span', 't-mk-sym'); nm.appendChild(el('span', null, r.symbol.replace(/USDT$/, ''))); nm.appendChild(mkLayerTag(r.layer, false)); row.appendChild(nm);
        var v = r[L.value], txt = L.value === 'quote_volume_24h' ? vol(v) : L.value === 'chg_24h_pct' ? pctText(v) : L.value === 'range_24h_pct' ? mkPct(v, 1) : mkX(v);
        row.appendChild(el('span', 't-dim', L.value === 'quote_volume_24h' ? pctText(r.chg_24h_pct) : vol(r.quote_volume_24h)));
        row.appendChild(el('span', L.value === 'chg_24h_pct' ? (v >= 0 ? 't-up' : 't-down') : null, txt));
        row.title = r.symbol + ' · ' + r.layer + (r.admitted ? '' : ' — ' + r.reason) + ' · ' + L.basis;
        row.addEventListener('click', function () { mkPick(r); });
        c.appendChild(row);
      });
      c.appendChild(el('div', 't-note', L.basis)); mkCardFoot(c, L); grid.appendChild(c);
    });
    host.appendChild(top); host.appendChild(grid);
  }
  function mkRowsShown(d) {
    var f = (($('cht-mk-filter') || {}).value || '').toUpperCase().replace(/[^A-Z0-9]/g, ''), k = mk.sort.k, dir = mk.sort.d;
    var rows = d.rows.filter(function (r) { return (mk.layer === 'ALL' || r.layer === mk.layer || (mk.layer === 'UNUSUAL' && r.unusual)) && (!f || r.symbol.indexOf(f) >= 0); });
    if (!k) return rows;
    return rows.slice().sort(function (a, b) {
      var x = a[k], y = b[k], nx = x === null || x === undefined || x === '', ny = y === null || y === undefined || y === '';
      if (nx || ny) return nx && ny ? 0 : nx ? 1 : -1;                    // a row with no number goes last, whichever way the column is sorted
      return (x < y ? -1 : x > y ? 1 : 0) * dir;
    });
  }
  function mkTable(d) {
    var host = $('cht-mk-table'); if (!host) return; clear(host);
    var rows = mkRowsShown(d), t = el('table', 't-tbl t-mk-tbl'), hr = el('tr');
    MK_COLS.forEach(function (c) {
      var th = el('th', null, c[1] + (mk.sort.k === c[0] ? (mk.sort.d > 0 ? ' ▲' : ' ▼') : '')); th.style.cursor = 'pointer';
      th.title = c[0] === 'vol_x' ? d.unusual_note : c[0] === 'layer' ? d.layer_note : c[0] === 'chg_24h_pct' ? 'the stored price against the list of about 24 hours earlier' : c[0] === 'range_24h_pct' ? '(24h high − 24h low) / last, from the 24h ticker stored with the list' : 'click to sort; a third click gives the first order back';
      th.addEventListener('click', function () { if (mk.sort.k !== c[0]) mk.sort = {k: c[0], d: -1}; else if (mk.sort.d < 0) mk.sort.d = 1; else mk.sort = {k: '', d: -1}; mkTable(d); });
      hr.appendChild(th);
    });
    var thead = el('thead'); thead.appendChild(hr); t.appendChild(thead);
    var tb = el('tbody');
    rows.forEach(function (r) {
      var tr = el('tr', r.admitted ? 't-mk-on' : 't-mk-off'); tr.dataset.symbol = r.symbol;
      var first = el('td'); first.appendChild(el('span', null, r.symbol)); if (r.unusual) { var uu = el('span', 't-lay hot', 'UNUSUAL'); uu.title = d.unusual_note; first.appendChild(uu); } tr.appendChild(first);
      var lt = el('td'); lt.appendChild(mkLayerTag(r.layer, false)); tr.appendChild(lt);
      tr.appendChild(td(r.last === null || r.last === undefined ? '—' : fmt(r.last)));
      tr.appendChild(td(r.chg_24h_pct === null || r.chg_24h_pct === undefined ? '—' : pctText(r.chg_24h_pct), r.chg_24h_pct === null || r.chg_24h_pct === undefined ? 't-dim' : r.chg_24h_pct >= 0 ? 't-up' : 't-down', r.why.chg_24h_pct || ''));
      tr.appendChild(td(vol(r.quote_volume_24h)));
      tr.appendChild(td(mkX(r.vol_x), r.vol_x === null || r.vol_x === undefined ? 't-dim' : r.unusual ? 'text-amber-300' : null, r.why.vol_x || ('against a median of ' + vol(r.vol_median) + ' USDT over ' + r.vol_n + ' earlier lists')));
      tr.appendChild(td(mkPct(r.range_24h_pct, 1), null, r.range_x === null || r.range_x === undefined ? (r.why.range_x || '') : mkX(r.range_x) + ' its own median'));
      tr.appendChild(td(r.spread_bps === null || r.spread_bps === undefined ? '—' : r.spread_bps.toFixed(1) + ' bps'));
      var why = td(r.admitted ? '' : r.reason, 't-mk-why'); why.title = r.admitted ? 'scanned' : r.reason; tr.appendChild(why);
      tr.title = r.admitted ? 'open ' + r.symbol + ' on the chart' : r.layer + ': ' + r.reason;
      tr.addEventListener('click', function () { mkPick(r); });
      tb.appendChild(tr);
    });
    t.appendChild(tb); host.appendChild(t);
    if (!rows.length) host.appendChild(el('div', 't-dim t-small', 'No pair matches.'));
    var n = $('cht-mk-count'); if (n) n.textContent = rows.length + ' of ' + d.counts.total + ' pairs' + (d.shown < d.total ? ' (the answer was cut at ' + d.shown + ')' : '');
  }
  function mkRender() {
    if (!mk.box) return;
    var body = $('cht-mk-body'), note = $('cht-mk-note'), d = mk.data;
    clear(body);
    if (mk.err) { note.textContent = ''; body.appendChild(el('div', 'text-rose-400', 'MARKET OVERVIEW NOT READ (' + mk.err + ') — nothing is shown.')); return; }
    if (!d) { note.textContent = ''; body.appendChild(el('div', 't-dim', 'reading…')); return; }
    note.textContent = (d.snapshot.test_data ? 'TEST DATA — SYNTHETIC · ' : '') + d.snapshot.note + (mk.busy ? ' · reading again…' : '');
    note.className = 't-small ' + (d.snapshot.state !== 'LIST' ? 'text-rose-400' : d.snapshot.test_data ? 'text-amber-300' : 't-dim');
    if (!d.snapshot.snapshot_id) { body.appendChild(el('div', 'text-amber-400', d.snapshot.note)); return; }
    if (d.snapshot.state !== 'LIST') body.appendChild(el('div', 't-mk-stale', d.snapshot.note));
    mkCards(body, d);
    body.appendChild(el('div', 't-note', d.overview.list_rule));
    // the table of every pair
    var bar = el('div', 't-mk-chips');
    MK_CHIPS.forEach(function (c) {
      var n = c[0] === 'ALL' ? d.counts.total : d.counts[c[0]], b = el('button', 't-mini' + (mk.layer === c[0] ? ' on' : ''), c[1] + ' ' + n); b.type = 'button'; b.dataset.mkLayer = c[0];
      b.title = c[0] === 'UNUSUAL' ? d.unusual_note : d.layer_note;
      b.addEventListener('click', function () { mk.layer = c[0]; bar.querySelectorAll('[data-mk-layer]').forEach(function (x) { x.classList.toggle('on', x.dataset.mkLayer === mk.layer); }); mkTable(d); });
      bar.appendChild(b);
    });
    var inp = el('input', 't-in'); inp.id = 'cht-mk-filter'; inp.placeholder = 'filter'; inp.autocomplete = 'off'; inp.setAttribute('aria-label', 'filter the pairs'); inp.addEventListener('input', function () { mkTable(d); });
    inp.addEventListener('keydown', function (ev) { ev.stopPropagation(); if (ev.key === 'Escape') { if (inp.value) { inp.value = ''; mkTable(d); } else mkClose(); } });
    bar.appendChild(inp);
    var cnt = el('span', 't-small t-dim'); cnt.id = 'cht-mk-count'; bar.appendChild(cnt);
    body.appendChild(bar);
    var msg = el('div', 't-mk-msg' + (mk.msg ? '' : ' hide'), mk.msg); msg.id = 'cht-mk-msg'; body.appendChild(msg);
    var scroll = el('div', 't-mk-scroll'); scroll.id = 'cht-mk-table'; body.appendChild(scroll);
    mkTable(d);
    body.appendChild(el('div', 't-note', d.layer_note));
    body.appendChild(el('div', 't-note', d.unusual_note + (d.history.cut.length ? ' · CUT: ' + d.history.cut.join(' · ') : '') + ' · ' + d.history.earlier_lists + ' earlier lists read' + (d.history.oldest ? ', the oldest of ' + mkStamp(d.history.oldest) : '') + ' · ' + d.history.note));
    body.appendChild(el('div', 't-note t-mk-quiet', 'Not built: ' + d.not_built.join(' · ')));
  }
  if ($('cht-mk-open')) $('cht-mk-open').addEventListener('click', function () { if (mkShown()) mkClose(); else mkOpen(); });
  document.addEventListener('keydown', function (ev) {                 // while the overview is open, Esc closes it and a typed letter goes to its filter
    if (!mkShown()) return;
    var tg = ev.target, tag = tg && tg.tagName;
    if (ev.key === 'Escape') { ev.stopPropagation(); mkClose(); return; }
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    ev.stopPropagation();
    if (/^[a-zA-Z0-9]$/.test(ev.key) && $('cht-mk-filter')) $('cht-mk-filter').focus();
  }, true);
  mkTagsLoad();
  setInterval(function () { if (!document.hidden) { mkTagsLoad(); if (mkShown()) mkLoad(); } }, 600000);      // a list changes every few hours: once in ten minutes is enough
{% endraw %}
