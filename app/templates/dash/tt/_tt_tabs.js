{% raw %}
  // ── TRADING TERMINAL · the bottom panel: positions, pending orders, history, journal, orders sent ────────────
  // Rows are kept by their key and only the text that changed is rewritten, so a button under the mouse is still
  // the same button a second later and nothing jumps when a number moves.
  var TABS = [['pos', 'Positions'], ['ord', 'Pending Orders'], ['orders', 'Order History'], ['deals', 'Deals'], ['account', 'Account History'], ['exposure', 'Exposure'], ['journal', 'Journal'], ['cmd', 'Orders sent'], ['setups', 'Setups']];
  var HIST_TABS = {orders: 1, deals: 1, account: 1, exposure: 1, journal: 1}, HIST_MAX = 500;
  var TB = {cur: 'pos', btn: {}, cnt: {}, table: null, hist: {}, bar: {}, totals: null};

  function makeTable(cols, keyFn) {
    var t = el('table'), th = el('thead'), hr = el('tr'), tb = el('tbody'), rows = {}, none = null;
    cols.forEach(function (c) { var h = el('th', c.l ? 'l' : null, c.h); if (c.title) h.title = c.title; hr.appendChild(h); });
    th.appendChild(hr); t.appendChild(th); t.appendChild(tb);
    return {el: t, sync: function (list, emptyText) {
      var seen = {};
      if (none) { none.remove(); none = null; }
      list.forEach(function (r, idx) {
        var k = String(keyFn(r, idx)), o = rows[k]; seen[k] = 1;
        if (!o) {
          o = rows[k] = {tr: el('tr'), tds: [], row: r};
          cols.forEach(function (c) { var td = el('td', (c.l ? 'l ' : '') + (c.cls || '')); td.setAttribute('data-h', c.h); if (c.make) c.make(td, function () { return o.row; }); o.tr.appendChild(td); o.tds.push(td); });   // data-h: the phone draws a row as a card and names each figure by its column
        }
        o.row = r;
        cols.forEach(function (c, i) {
          var td = o.tds[i];
          if (c.upd) { c.upd(td, r); return; }
          if (c.make) return;
          var v = c.v(r), text = v && typeof v === 'object' ? v.t : v, cls = v && typeof v === 'object' ? v.c : '';
          setText(td, text == null || text === '' ? '—' : String(text)); setCls(td, ((c.l ? 'l ' : '') + (c.cls || '') + ' ' + (cls || '')).trim());
        });
        if (tb.children[idx] !== o.tr) tb.insertBefore(o.tr, tb.children[idx] || null);
      });
      Object.keys(rows).forEach(function (k) { if (!seen[k]) { rows[k].tr.remove(); delete rows[k]; } });
      if (!list.length) { none = el('tr'); var td = el('td', 'none', emptyText); td.colSpan = cols.length; none.appendChild(td); tb.appendChild(none); }
    }};
  }
  function px(sym, v) { return fPrice(v, digitsOf(sym)); }
  function side(t) { t = String(t || ''); return {t: t.replace(/_/g, ' ') + (/^BUY/.test(t) ? ' ▲' : /^SELL/.test(t) ? ' ▼' : ''), c: /^BUY/.test(t) ? 'up' : /^SELL/.test(t) ? 'down' : ''}; }
  function pl(v) { return {t: fSigned(v), c: arrow(v)}; }
  function actBtns(defs) {
    return {make: function (td, row) { td.className = 'acts'; td._b = defs.map(function (d) { var b = btn(d[0], 'mini', function () { var r = row(); if (r) d[1](r); }); td.appendChild(b); return b; }); },
            upd: function (td) { var why = whyNot(false); td._b.forEach(function (b) { b.disabled = !!why; b.title = why ? 'Cannot be sent now: ' + why : ''; }); }};
  }
  var COLS = {
    pos: [
      {h: 'Symbol', l: 1, v: function (r) { return r.symbol; }}, {h: 'Ticket', v: function (r) { return r.ticket; }}, {h: 'Time (server)', v: function (r) { return fSrv(r.time, true); }},
      {h: 'Type', v: function (r) { return side(r.type); }}, {h: 'Volume', v: function (r) { return fVol(r.volume); }}, {h: 'Open price', v: function (r) { return px(r.symbol, r.price_open); }},
      {h: 'S / L', v: function (r) { return px(r.symbol, lvl(r.sl)); }, title: '— means the position has no stop'}, {h: 'T / P', v: function (r) { return px(r.symbol, lvl(r.tp)); }},
      {h: 'Current', v: function (r) { return px(r.symbol, r.price_current); }}, {h: 'Swap', v: function (r) { return fMoney(r.swap); }}, {h: 'Profit', v: function (r) { return pl(r.profit); }},
      {h: 'Strategy / comment', l: 1, v: function (r) { return r.strategy || r.comment || '—'; }},
      Object.assign({h: ''}, actBtns([['SL / TP', function (r) { dlgModify(r.ticket); }], ['Close', function (r) { dlgClosePos(r.ticket, false); }], ['Partial', function (r) { dlgClosePos(r.ticket, true); }]]))],
    ord: [
      {h: 'Symbol', l: 1, v: function (r) { return r.symbol; }}, {h: 'Ticket', v: function (r) { return r.ticket; }}, {h: 'Set up (server)', v: function (r) { return fSrv(r.time_setup, true); }},
      {h: 'Type', v: function (r) { return side(r.type); }}, {h: 'Volume', v: function (r) { return fVol(r.volume_current != null ? r.volume_current : r.volume_initial); }}, {h: 'Price', v: function (r) { return px(r.symbol, r.price_open); }},
      {h: 'Stop-limit', v: function (r) { return px(r.symbol, lvl(r.price_stoplimit)); }}, {h: 'S / L', v: function (r) { return px(r.symbol, lvl(r.sl)); }}, {h: 'T / P', v: function (r) { return px(r.symbol, lvl(r.tp)); }},
      {h: 'Market now', v: function (r) { return px(r.symbol, r.price_current); }}, {h: 'Expires (server)', v: function (r) { return isNum(r.time_expiration) && r.time_expiration > 0 ? fSrv(r.time_expiration, true) : 'GTC'; }},
      {h: 'Comment', l: 1, v: function (r) { return r.strategy || r.comment || '—'; }},
      Object.assign({h: ''}, actBtns([['Modify', function (r) { dlgModifyOrder(r.ticket); }], ['Cancel', function (r) { dlgCancel(r.ticket); }]]))],
    orders: [
      {h: 'Set up (server)', v: function (r) { return fSrv(r.time_setup, true); }}, {h: 'Done (server)', v: function (r) { return fSrv(r.time_done, true); }}, {h: 'Ticket', v: function (r) { return r.ticket; }},
      {h: 'Position', v: function (r) { return r.position_id; }}, {h: 'Symbol', l: 1, v: function (r) { return r.symbol; }}, {h: 'Type', v: function (r) { return side(r.type); }}, {h: 'State', l: 1, v: function (r) { return r.state; }},
      {h: 'Volume', v: function (r) { return fVol(r.volume_initial); }}, {h: 'Not filled', v: function (r) { return fVol(r.volume_current); }}, {h: 'Price', v: function (r) { return px(r.symbol, lvl(r.price_open)); }, title: '— for an order filled at the market'},
      {h: 'Stop-limit', v: function (r) { return px(r.symbol, lvl(r.price_stoplimit)); }}, {h: 'S / L', v: function (r) { return px(r.symbol, lvl(r.sl)); }}, {h: 'T / P', v: function (r) { return px(r.symbol, lvl(r.tp)); }},
      {h: 'Comment', l: 1, v: function (r) { return r.comment; }}],
    deals: [
      {h: 'Time (server)', v: function (r) { return fSrv(r.time, true); }}, {h: 'Deal', v: function (r) { return r.ticket; }}, {h: 'Order', v: function (r) { return r.order; }}, {h: 'Position', v: function (r) { return r.position_id; }},
      {h: 'Symbol', l: 1, v: function (r) { return r.symbol; }}, {h: 'Type', v: function (r) { return side(r.type); }}, {h: 'Entry', l: 1, v: function (r) { return r.entry; }},
      {h: 'Volume', v: function (r) { return r.symbol ? fVol(r.volume) : '—'; }}, {h: 'Price', v: function (r) { return r.symbol ? px(r.symbol, r.price) : '—'; }},
      {h: 'Commission', v: function (r) { return fMoney(r.commission); }}, {h: 'Swap', v: function (r) { return fMoney(r.swap); }}, {h: 'Fee', v: function (r) { return fMoney(r.fee); }}, {h: 'Profit', v: function (r) { return pl(r.profit); }},
      {h: 'Comment', l: 1, v: function (r) { return r.comment; }}, {h: 'Reason', l: 1, v: function (r) { return r.reason; }}],
    account: [
      {h: 'Time (server)', v: function (r) { return isNum(r.time) ? fSrv(r.time, true) : r.time; }}, {h: 'Kind', l: 1, v: function (r) { return r.kind; }}, {h: 'Symbol', l: 1, v: function (r) { return r.symbol; }},
      {h: 'Volume', v: function (r) { return fVol(r.volume); }}, {h: 'Price in', v: function (r) { return px(r.symbol, r.price_in); }}, {h: 'Price out', v: function (r) { return px(r.symbol, r.price_out); }},
      {h: 'Profit', v: function (r) { return pl(r.profit); }}, {h: 'Commission', v: function (r) { return fMoney(r.commission); }}, {h: 'Swap', v: function (r) { return fMoney(r.swap); }}, {h: 'Net', v: function (r) { return pl(r.net); }},
      {h: 'Balance after', v: function (r) { return fMoney(r.balance_after); }}, {h: 'Position', v: function (r) { return r.position_id; }}, {h: 'Strategy', l: 1, v: function (r) { return r.strategy; }}],
    exposure: [
      {h: 'Symbol', l: 1, v: function (r) { return r.symbol; }}, {h: 'Buy volume', v: function (r) { return fVol(r.buy_volume); }}, {h: 'Sell volume', v: function (r) { return fVol(r.sell_volume); }},
      {h: 'Net volume', v: function (r) { return {t: isNum(r.net_volume) ? (r.net_volume > 0 ? '+' : r.net_volume < 0 ? '−' : '') + fVol(Math.abs(r.net_volume)) : '—', c: arrow(r.net_volume)}; }},
      {h: 'Positions', v: function (r) { return fInt(r.positions); }}, {h: 'Floating P/L', v: function (r) { return pl(r.floating); }}, {h: 'Margin (estimate)', v: function (r) { return fMoney(r.margin_est); }}],
    journal: [
      {h: 'At (platform clock)', l: 1, v: function (r) { return fUtc(r.at); }}, {h: 'Actor', l: 1, v: function (r) { return r.actor; }}, {h: 'Kind', l: 1, v: function (r) { return r.kind; }},
      {h: 'Order', v: function (r) { return r.command_id == null ? '—' : '#' + r.command_id; }}, {h: 'Detail', l: 1, cls: 'wrap', v: function (r) { return r.detail; }}],
    cmd: [
      {h: 'Stored (platform clock)', l: 1, v: function (r) { return fUtc(r.created_at); }}, {h: 'Order', v: function (r) { return '#' + r.id; }},
      {h: 'Status', l: 1, make: function (td) { td._s = el('span', 'bdg'); td._w = el('span', 'fine'); td._w.style.marginLeft = '6px'; td.appendChild(td._s); td.appendChild(td._w); },
       upd: function (td, r) { setText(td._s, String(r.status || '—')); setCls(td._s, 'bdg ' + (r.status || ''));
         setText(td._w, r.status === 'SENT' ? 'waiting for the broker' : r.status === 'QUEUED' ? 'waiting for the bridge' : r.status === 'UNKNOWN' ? 'not settled — do not send again; the broker\'s history will decide' : ''); }},
      {h: 'Kind', l: 1, v: function (r) { return String(r.kind || '').replace(/_/g, ' '); }},
      {h: 'Symbol', l: 1, v: function (r) { return r.symbol; }}, {h: 'Side / type', v: function (r) { return side(r.order_type && r.order_type !== 'MARKET' ? r.order_type : r.side); }},
      {h: 'Volume', v: function (r) { return fVol(r.volume); }}, {h: 'Price', v: function (r) { return px(r.symbol, r.price); }}, {h: 'S / L', v: function (r) { return px(r.symbol, r.sl); }}, {h: 'T / P', v: function (r) { return px(r.symbol, r.tp); }},
      {h: 'On ticket', v: function (r) { return r.ticket; }}, {h: 'From', l: 1, v: function (r) { return (r.source || '—') + (r.strategy ? ' · ' + r.strategy : ''); }},
      {h: 'Broker\'s answer', l: 1, v: function (r) { return (r.broker_order != null ? 'ticket ' + r.broker_order : '') + (isNum(r.fill_price) ? ' at ' + px(r.symbol, r.fill_price) : '') + (isNum(r.fill_volume) ? ' × ' + fVol(r.fill_volume) : '') + (r.broker_retcode != null ? ' · code ' + r.broker_retcode : ''); }},
      {h: 'Detail', l: 1, cls: 'wrap', v: function (r) { return r.status_detail; }}]
  };

  // 5.315: the Setups tab. DISPLAY ONLY. "Ticket" fills the ordinary ticket with a LIMIT order at the entry and sends nothing.
  var SETUP_CLS = {VALID: 1, TP1: 1, TP2: 1};
  COLS.setups = [
    {h: 'From', l: 1, v: function (r) { return SETUP_NAME[r.src]; }}, {h: 'Side', v: function (r) { return side(r.side); }},
    {h: 'State', l: 1, v: function (r) { return {t: r.state, c: SETUP_CLS[r.state] ? (r.dir === 1 ? 'up' : 'down') : r.state === 'STOPPED' ? 'down' : r.state === 'WAITING' ? 'amber' : 'dim'}; }},
    {h: 'Entry', v: function (r) { return px(CH.sym, r.entry); }}, {h: 'S / L', v: function (r) { return px(CH.sym, r.sl); }}, {h: 'TP1', v: function (r) { return px(CH.sym, r.tp1); }}, {h: 'TP2', v: function (r) { return px(CH.sym, r.tp2); }},
    {h: 'Last close from entry', v: function (r) { return isNum(r.close) ? px(CH.sym, Math.abs(r.close - r.entry)) + (r.close > r.entry ? ' above' : r.close < r.entry ? ' below' : '') : '—'; }},
    {h: 'Formed (server)', v: function (r) { return r.since ? fSrv(r.since, true) : '—'; }}, {h: 'Note', l: 1, cls: 'wrap', v: function (r) { return r.note || '—'; }},
    {h: '', make: function (td, row) {
       td.className = 'acts';
       td._s = btn('Show', 'mini', function () { var r = row(); if (!r) return; CH.shown = CH.shown === r.key ? null : r.key; tradeLines(); tabsRender(); }); td.appendChild(td._s);
       td._t = btn('Ticket', 'mini', function () { var r = row(); if (r && r.state === 'WAITING' && setupsCurrent()) planToTicket({side: r.side, entry: r.entry, sl: r.sl, tp1: r.tp1}); }); td.appendChild(td._t);
     }, upd: function (td, r) {
       var plan = r.src === 'plan' || r.src === 'sm'; td._s.disabled = plan; setText(td._s, plan ? 'On chart' : CH.shown === r.key ? 'Hide' : 'Show'); td._s.classList.toggle('on', !plan && CH.shown === r.key);
       td._s.title = plan ? 'its lines are drawn while it is switched on' : 'draw this setup\u2019s entry, stop and targets on the chart';
       var can = r.state === 'WAITING'; td._t.disabled = !can; td._t.title = can ? 'fill the order ticket with a LIMIT order at this entry, its stop and TP1. Nothing is sent.' : 'only while the entry has not been reached (WAITING)';
     }}];
  function setupsBar(bar) {
    var g = el('span', 'grp'); TB.bar.pkl = el('span', 'fine'); g.appendChild(TB.bar.pkl); TB.bar.pk = {};
    [['sl', 'SL'], ['tp1', 'TP1'], ['tp2', 'TP2']].forEach(function (x) {
      g.appendChild(el('span', 'fine', x[1])); var inp = el('input'); inp.type = 'text'; inp.inputMode = 'decimal'; inp.style.width = '46px'; inp.setAttribute('aria-label', x[1] + ' in ATR for this symbol');
      inp.addEventListener('change', function () { var v = parseNum(inp.value); if (isNum(v) && v > 0) planKSet(x[0], v); else setupsBarSync(true); });
      TB.bar.pk[x[0]] = inp; g.appendChild(inp);
    });
    TB.bar.pkd = btn('Default', 'mini', function () { planKSet(null); }); TB.bar.pkd.title = 'use the default multiples of the Indicators menu for this symbol'; g.appendChild(TB.bar.pkd);
    bar.insertBefore(g, TB.bar.info);
  }
  function setupsBarSync(force) {
    if (!TB.bar.pk) return;
    var k = planK(); setText(TB.bar.pkl, 'ATR multiples for ' + (CH.sym || '—') + (k.own ? ' (its own)' : ' (the default)') + ':'); TB.bar.pkd.disabled = !k.own;
    ['sl', 'tp1', 'tp2'].forEach(function (x) { var inp = TB.bar.pk[x]; if (force || document.activeElement !== inp) inp.value = String(k[x]); });
  }
  function tabsInit() {
    var box = $('tabs');
    TABS.forEach(function (t) {
      var b = btn(t[1], null, function () { setTab(t[0]); }); b.setAttribute('role', 'tab'); TB.cnt[t[0]] = el('span', 'n'); b.appendChild(TB.cnt[t[0]]); TB.btn[t[0]] = b; box.appendChild(b);
    });
    setInterval(function () { if (!document.hidden && HIST_TABS[TB.cur]) histLoad(TB.cur); }, 10000);
    setTab(COLS[UI.tab] ? UI.tab : 'pos');
  }
  function histReset() { TB.hist = {}; if (HIST_TABS[TB.cur]) { setTab(TB.cur); } }
  function setTab(k) {
    TB.cur = k; UI.tab = k; keepUI();
    TABS.forEach(function (t) { var on = t[0] === k; TB.btn[t[0]].classList.toggle('on', on); TB.btn[t[0]].setAttribute('aria-selected', on ? 'true' : 'false'); });
    var strip = $('tabs'), tb = TB.btn[k];                             // 5.315: the chosen tab is brought into the strip's view (the strip only, never the page)
    var r1 = tb.getBoundingClientRect(), r0 = strip.getBoundingClientRect();
    if (r0.width > 0 && (r1.left < r0.left || r1.right > r0.right)) strip.scrollLeft += r1.left - r0.left - 8;
    var body = $('tabbody'), bar = $('tabbar'); body.textContent = ''; bar.textContent = ''; TB.bar = {}; TB.totals = null; body.scrollTop = 0;
    if (TB.hist[k]) TB.hist[k].drawn = false;                          // a new table: what was read before is drawn into it again
    TB.table = makeTable(COLS[k], k === 'pos' || k === 'ord' ? function (r) { return r.ticket; } : k === 'cmd' ? function (r) { return r.id; } : k === 'setups' ? function (r) { return r.key; } : function (r, i) { return i; });
    TB.table.el.className = 'tb-' + k; body.appendChild(TB.table.el);
    TB.bar.info = el('span', 'fine'); bar.appendChild(TB.bar.info);
    if (k === 'pos' || k === 'ord') {
      bar.appendChild(el('span', 'sp'));
      TB.bar.bulk = btn(k === 'pos' ? 'Close all positions…' : 'Cancel all pending…', 'mini danger', function () { bulkDialog(k === 'pos' ? 'close_all_positions' : 'cancel_all_pending'); });
      bar.appendChild(TB.bar.bulk);
    }
    if (k === 'pos') { TB.totals = el('div', 'totals'); body.appendChild(TB.totals); }
    if (k === 'setups') { setupsBar(bar); TB.bar.words = el('div', 'fine su-note'); body.insertBefore(TB.bar.words, TB.table.el); }
    if (HIST_TABS[k]) {
      if (k !== 'exposure') {
        var g = el('span', 'grp'); g.appendChild(el('span', 'fine', 'Days'));
        [1, 7, 30, 90].forEach(function (n) { var b = btn(String(n), 'mini' + (UI.days === n ? ' on' : ''), function () { UI.days = n; keepUI(); TB.hist = {}; setTab(k); }); b.setAttribute('aria-pressed', UI.days === n ? 'true' : 'false'); g.appendChild(b); });
        bar.insertBefore(g, TB.bar.info);
      }
      histLoad(k);
    }
    tabsRender();
  }
  function histLoad(k) {
    var h = TB.hist[k] || (TB.hist[k] = {rows: null, note: '', err: '', busy: false, sig: '', at: null});
    if (h.busy || A.id == null || POLL.off) return;
    h.busy = true; var id = A.id, days = UI.days;
    getJSON(P + '/history.json?account=' + encodeURIComponent(id) + '&tab=' + k + '&days=' + days).then(function (d) {
      if (id !== A.id || TB.hist[k] !== h) return;
      if (!d || d.ok === false || !Array.isArray(d.rows)) { h.err = (d && d.error) || 'the answer held no rows'; return; }
      h.err = ''; h.note = d.note || ''; h.at = now(); var sig = JSON.stringify(d.rows); if (sig !== h.sig) { h.sig = sig; h.rows = d.rows; h.drawn = false; }
    }).catch(function (e) { if (TB.hist[k] === h) h.err = String(e.message || e); }).then(function () { h.busy = false; if (TB.cur === k && TB.hist[k] === h) tabsRender(); });
  }
  function tabsRender() {
    var k = TB.cur, a = acct(), pos = ST ? ST.positions : null, ord = ST ? ST.orders : null, cmds = (ST && ST.commands) || [];
    setText(TB.cnt.pos, Array.isArray(pos) ? String(pos.length) : '—'); setText(TB.cnt.ord, Array.isArray(ord) ? String(ord.length) : '—');
    var open = Array.isArray(pos) && Array.isArray(ord) ? pos.length + ord.length : null; setText($('mnav-n'), open === null ? '—' : open ? String(open) : '');   // the phone's Trade tab: open positions + pending orders
    var srows = setupsCurrent() ? setupRows() : []; setText(TB.cnt.setups, srows.length ? String(srows.length) : '');
    var waiting = cmds.filter(function (c) { return !FINAL[c.status]; }).length; setText(TB.cnt.cmd, waiting ? waiting + ' not settled' : '');
    var since = ST && POLL.okAt != null ? (now() - POLL.okAt) / 1000 : 0, live = a && a.link === 'LIVE' && !noAnswer();
    function asOf(what, age) { return !ST ? '' : !isNum(age) ? what + ': the time of this list is not known' : (age + since > 10 || !live) ? what + ' as of ' + fAge(age + since) + ' ago' : ''; }
    if (k === 'pos') {
      TB.table.sync(Array.isArray(pos) ? pos : [], !ST ? 'reading…' : pos === null || pos === undefined ? 'NOT KNOWN — the broker\'s position list has not arrived.' : 'No open position.');
      setText(TB.bar.info, asOf('positions', ST && ST.positions_age_s)); setCls(TB.bar.info, 'fine' + (TB.bar.info.textContent ? ' amber' : ''));
      var why = whyNot(false), n = Array.isArray(pos) ? pos.length : 0; TB.bar.bulk.disabled = !!why || !n; TB.bar.bulk.title = why ? 'Cannot be sent now: ' + why : !n ? 'there is no open position' : 'asks for the phrase CLOSE ALL';
      var i = ST && ST.info, cur = i && i.currency ? ' ' + i.currency : '', sig = JSON.stringify(i || 0);
      if (TB.totals._sig !== sig) {
        TB.totals._sig = sig; TB.totals.textContent = '';
        [['Balance', i && i.balance], ['Equity', i && i.equity], ['Margin', i && i.margin], ['Free margin', i && i.margin_free]].forEach(function (x) { var s = el('span'); s.appendChild(el('i', null, x[0] + ':')); s.appendChild(document.createTextNode(isNum(x[1]) ? fMoney(x[1]) + cur : '—')); TB.totals.appendChild(s); });
        var ml = el('span'); ml.appendChild(el('i', null, 'Margin level:')); ml.appendChild(document.createTextNode(i && isNum(i.margin_level) ? fPct(i.margin_level, 1) : '—')); TB.totals.appendChild(ml);
        var fp = el('span', 'pl ' + arrow(i && i.profit)); fp.appendChild(el('i', null, 'Floating P/L:')); fp.appendChild(document.createTextNode(i && isNum(i.profit) ? fSigned(i.profit) + cur : '—')); TB.totals.appendChild(fp);
      }
    } else if (k === 'ord') {
      TB.table.sync(Array.isArray(ord) ? ord : [], !ST ? 'reading…' : ord === null || ord === undefined ? 'NOT KNOWN — the broker\'s order list has not arrived.' : 'No pending order.');
      setText(TB.bar.info, asOf('orders', ST && ST.orders_age_s)); setCls(TB.bar.info, 'fine' + (TB.bar.info.textContent ? ' amber' : ''));
      var why2 = whyNot(false), n2 = Array.isArray(ord) ? ord.length : 0; TB.bar.bulk.disabled = !!why2 || !n2; TB.bar.bulk.title = why2 ? 'Cannot be sent now: ' + why2 : !n2 ? 'there is no pending order' : 'asks for the phrase CANCEL ALL';
    } else if (k === 'setups') {
      var some = IND.sm.on || IND.plan.on || IND.fvg.on || IND.ob.on || IND.lq.on || IND.fib.on;
      TB.table.sync(srows, !some ? 'No study that gives an entry is switched on. Indicators: SignalMesh, Plan, Fair Value Gaps, Order Blocks, Liquidity Sweeps, Fibonacci.' : !setupsCurrent() ? 'NOT CURRENT: ' + setupsWhy() + '. No setup is shown from bars that are not current.' : 'No setup on these bars yet.');
      setupsBarSync(false);
      setText(TB.bar.info, ''); TB.bar.words.title = defOf('setups');
      setText(TB.bar.words, 'Display only, never an order. WAITING: the entry has not been reached. VALID: the entry was reached and neither the stop nor TP1 since; it does not say the trade wins. Every rule here is UNTESTED: no result has been counted. Closed bars of ' + (CH.sym || '—') + ' ' + CH.tf + '.');
    } else if (k === 'cmd') {
      TB.table.sync(cmds, !ST ? 'reading…' : 'This terminal has stored no order for this account yet.');
      setText(TB.bar.info, 'The newest 30 orders this terminal stored. An order is placed only when its line reads CONFIRMED or PARTIAL — the broker\'s own answer.');
    } else {
      var h = TB.hist[k];
      if (!h || (h.rows === null && !h.err)) { TB.table.sync([], 'reading…'); setText(TB.bar.info, ''); return; }
      if (h.rows === null) { TB.table.sync([], 'NOT READ. ' + h.err); setText(TB.bar.info, ''); return; }
      if (!h.drawn) { h.drawn = true; TB.table.sync(h.rows.slice(0, HIST_MAX), k === 'exposure' ? 'No open exposure.' : k === 'journal' ? 'Nothing was written in these ' + UI.days + ' days.' : 'Nothing in these ' + UI.days + ' days.'); }
      var parts = [h.rows.length > HIST_MAX ? 'the newest ' + HIST_MAX + ' of ' + h.rows.length + ' rows' : h.rows.length + ' row' + (h.rows.length === 1 ? '' : 's')];
      if (h.at != null) parts.push('read ' + fAge((now() - h.at) / 1000) + ' ago'); if (h.err) parts.push('the last reading failed: ' + h.err); if (h.note) parts.push(h.note);
      setText(TB.bar.info, parts.join(' · ')); setCls(TB.bar.info, 'fine' + (h.err ? ' amber' : ''));
    }
  }
{% endraw %}
