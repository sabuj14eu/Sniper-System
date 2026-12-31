{% raw %}
  // ── TRADING TERMINAL · toolbar, banners, account bar, Market Watch ───────────────────────────────────────────
  var STATS = {d: null, err: '', at: 0, busy: false, days: 30};
  function statsReset() { STATS.d = null; STATS.err = ''; STATS.at = 0; }
  function statsLoad() {
    if (STATS.busy || A.id == null || document.hidden || POLL.off) return;
    STATS.busy = true; var id = A.id;
    getJSON(P + '/stats.json?account=' + encodeURIComponent(id) + '&days=' + STATS.days).then(function (d) { if (id !== A.id) return; if (d && d.ok === false) { STATS.err = d.error || 'not read'; STATS.d = null; } else { STATS.d = d; STATS.err = ''; } })
      .catch(function (e) { if (id === A.id) { STATS.err = String(e.message || e); } }).then(function () { STATS.busy = false; STATS.at = now(); statsRender(); });
  }
  function statsRender() {
    var box = $('stats'), s = STATS.d; box.textContent = '';
    if (!s) { box.appendChild(el('span', null, STATS.err ? 'statistics not read: ' + STATS.err : '')); return; }
    function part(label, value) { box.appendChild(el('span', null, label + ' ')); box.appendChild(el('b', 'v', value)); box.appendChild(el('span', null, '  ·  ')); }
    box.appendChild(el('span', null, 'Last ' + STATS.days + ' days  ·  '));
    part('closed', fInt(s.closed));
    // the share is worked out here from the two counts, so it cannot be read as a fraction where a per cent was meant
    part('win rate', isNum(s.wins) && isNum(s.closed) && s.closed > 0 ? fPct(s.wins / s.closed * 100, 1) + ' (' + s.wins + ' of ' + s.closed + ')' : '—');
    part('profit factor', isNum(s.profit_factor) ? s.profit_factor.toFixed(2) : '—');
    part('average R', (isNum(s.avg_r) ? (s.avg_r > 0 ? '+' : '') + s.avg_r.toFixed(2) : '—') + ' (n=' + fInt(s.r_n) + ')');
    part('max drawdown', fMoney(s.max_drawdown) + (isNum(s.max_drawdown_pct) ? ' (' + fPct(s.max_drawdown_pct, 1) + ')' : ''));
    var lab = el('b', 'amber', s.label || 'no label'); lab.title = 'what this many closed trades can and cannot show'; box.appendChild(lab);
  }

  function linkAge() { var a = acct(); if (!a || !isNum(a.link_age_s)) return null; return a.link_age_s + (ST && POLL.okAt != null ? (now() - POLL.okAt) / 1000 : 0); }
  function postAccount(what, body) {
    return postJSON(P + '/account/' + encodeURIComponent(A.id) + '/' + what, body).then(function (r) {
      if (!r || r.ok === false) throw new Error((r && r.error) || 'the server refused and gave no reason');
      var a = acct();                                                   // shown at once from the server's own answer; the next reading confirms it
      if (a && what === 'algo' && typeof r.algo_on === 'boolean') a.algo_on = r.algo_on;
      if (a && what === 'emergency' && typeof r.emergency_stop === 'boolean') { a.emergency_stop = r.emergency_stop; a.emergency_reason = r.emergency_stop ? (body.reason || '') : ''; }
      panelsRender(); flowsOnState(); return r;
    });
  }
  function panelsInit() {
    var sel = $('acct-sel');
    sel.addEventListener('change', function () { var v = sel.value; if (v === '+') { location.href = P + '/accounts#connect'; return; }   // 5.319: the way to the connect form; it sends nothing
      for (var i = 0; i < CFG.accounts.length; i++) if (String(CFG.accounts[i].id) === v) { setAccount(CFG.accounts[i].id); return; } });
    $('algo-btn').addEventListener('click', function () {
      var a = acct(); if (!a) return;
      if (a.algo_on) { $('algo-btn').disabled = true; postAccount('algo', {on: false}).catch(function (e) { toast('Algo was NOT changed: ' + String(e.message || e)); }).then(function () { $('algo-btn').disabled = false; }); return; }
      confirmDlg('Turn Algo Trading ON', ['Strategies that are permitted for "' + (a.label || a.login) + '" may then place NEW orders on it by themselves, inside the risk limits.',
        'Turning it OFF again stops new automated orders only. It closes nothing, cancels nothing and changes no stop.'], 'Turn ALGO ON', false, function () { return postAccount('algo', {on: true}); });
    });
    function emg(on) {
      if (on) confirmDlg('EMERGENCY STOP', ['No new order can be placed on this account while it is on — by hand or by a strategy.', 'It closes nothing and cancels nothing. Closing, cancelling and changing stops still work.'], 'Turn EMERGENCY STOP on', true,
        function (reason) { return postAccount('emergency', {on: true, reason: reason}); }, true);
      else confirmDlg('Release the emergency stop', ['New orders can be placed on this account again once it is released.'], 'Release', false, function () { return postAccount('emergency', {on: false, reason: ''}); });
    }
    $('emg-btn').addEventListener('click', function () { var a = acct(); if (a) emg(!a.emergency_stop); });
    $('b-emg-release').addEventListener('click', function () { emg(false); });
    $('q-buy').addEventListener('click', function () { ticketOpen({type: 'MARKET', side: 'BUY'}); });
    $('q-sell').addEventListener('click', function () { ticketOpen({type: 'MARKET', side: 'SELL'}); });
    $('q-new').addEventListener('click', function () { ticketOpen({type: 'MARKET'}); });
    $('mw-toggle').addEventListener('click', function () { mwShow($('mw').classList.contains('shut')); });
    $('mw-close').addEventListener('click', function () { mwShow(false); });
    $('mw-grp').addEventListener('click', function () { UI.mwg = UI.mwg === false; keepUI(); watchRender(); });   // 5.314: groups on or off
    if (!wide.matches || !UI.mw) $('mw').classList.add('shut');
    if (wide.addEventListener) wide.addEventListener('change', function () { $('mw').classList.toggle('shut', !wide.matches || !UI.mw); mview('chart'); });
    Array.prototype.forEach.call($('mnav').children, function (b) { b.addEventListener('click', function () { mview(b.getAttribute('data-mv')); }); });
    mview('chart');
    // the chart symbol popover
    var find = symSearcher(function (list, q, err) { symList(list, q, err); });
    $('sym-btn').addEventListener('click', function () { if (popOpen('pop-sym', $('sym-btn'))) { $('sym-q').value = ''; symList(null, ''); if (wide.matches) $('sym-q').focus(); } });
    $('sym-q').addEventListener('input', function () { find(this.value); });
    // adding a symbol to Market Watch
    var add = symSearcher(function (list, q, err) {
      var box = $('mw-res'); box.textContent = ''; box.classList.toggle('hide', !q);
      if (!q) return;
      if (err) { box.appendChild(el('div', 'fine down', 'the list was not read: ' + err)); return; }
      var have = (ST && ST.watch) || [];
      (list || []).slice(0, 40).forEach(function (s) { var on = have.indexOf(s) >= 0, b = btn(s + (on ? '  · already in the list' : ''), null, function () { watchSet(have.concat([s])); $('mw-q').value = ''; box.classList.add('hide'); }); b.disabled = on; box.appendChild(b); });
      if (!list || !list.length) box.appendChild(el('div', 'fine', 'the broker lists no symbol with "' + q + '"'));
    });
    $('mw-q').addEventListener('input', function () { add(this.value); });
    // the bottom panel's height, by the handle
    var sp = $('split'), bt = $('bottom'), drag = null;
    function setH(h) { h = Math.max(70, Math.min(window.innerHeight - 300, h)); bt.style.height = h + 'px'; return h; }
    if (isNum(UI.bottomH) && wide.matches) setH(UI.bottomH);
    sp.addEventListener('pointerdown', function (e) { drag = {y: e.clientY, h: bt.getBoundingClientRect().height}; sp.classList.add('drag'); try { sp.setPointerCapture(e.pointerId); } catch (x) {} e.preventDefault(); });
    sp.addEventListener('pointermove', function (e) { if (drag) UI.bottomH = setH(drag.h - (e.clientY - drag.y)); });
    function end() { if (drag) { drag = null; sp.classList.remove('drag'); keepUI(); } }
    sp.addEventListener('pointerup', end); sp.addEventListener('pointercancel', end);
    sp.addEventListener('keydown', function (e) { if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { UI.bottomH = setH(bt.getBoundingClientRect().height + (e.key === 'ArrowUp' ? 24 : -24)); keepUI(); e.preventDefault(); } });
    setInterval(function () { if (now() - STATS.at > 60000) statsLoad(); }, 5000);
    statsLoad();
  }
  function toast(text) { var d = dlgOpen('Not done'); d.body.appendChild(el('p', null, text)); d.foot.appendChild(btn('Close', 'submit', function () { dlgClose(); })); d.foot.firstChild.focus(); }
  function mwShow(on) { $('mw').classList.toggle('shut', !on); if (wide.matches) { UI.mw = on; keepUI(); } }
  // 5.312: the button's name. A phone's top row has no room for the two words, so it says E-STOP there (the engineer's word for an
  // emergency stop); the Account view and a desktop say it in full, and so do the confirmation and the red banner.
  function emgName(on) { var short = !wide.matches && document.body.getAttribute('data-mv') !== 'acct'; return short ? (on ? 'E-STOP IS ON' : 'E-STOP') : (on ? 'EMERGENCY STOP IS ON' : 'EMERGENCY STOP'); }
  // 5.312: on a phone the screen shows ONE of four views. It only shows and hides: no control is made or removed here.
  function mview(v) {
    var b = document.body;
    if (wide.matches) { b.removeAttribute('data-mv'); return; }
    if (['watch', 'chart', 'trade', 'acct'].indexOf(v) < 0) v = 'chart';
    b.setAttribute('data-mv', v); popsClose();
    Array.prototype.forEach.call($('mnav').children, function (x) { var on = x.getAttribute('data-mv') === v; x.classList.toggle('on', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    var eb = $('emg-btn'); if (eb) setText(eb, emgName(eb.classList.contains('is-on')));
  }
  function symList(found, q, err) {
    var box = $('sym-list'); box.textContent = '';
    var list = found || ((ST && ST.watch) || []);
    if (err) { box.appendChild(el('div', 'fine down', 'the list was not read: ' + err)); return; }
    if (!found) box.appendChild(el('div', 'fine', 'Market Watch — type to search every symbol the broker offers'));
    list.slice(0, 60).forEach(function (s) {
      var qq = quote(s), b = btn(null, s === CH.sym ? 'cur' : null, function () { setSymbol(s); $('pop-sym').classList.add('hide'); });
      b.appendChild(el('b', null, s)); b.appendChild(el('span', 'v dim', qq && isNum(qq.bid) ? fPrice(qq.bid, digitsOf(s)) : '')); box.appendChild(b);
    });
    if (!list.length) box.appendChild(el('div', 'fine', found ? 'the broker lists no symbol with "' + q + '"' : 'Market Watch is empty.'));
  }

  function panelsRender() {
    var a = acct(), f = flags(), na = noAnswer(), sil = silentFor();
    // account selector: label · login · what the BROKER says it is
    var sel = $('acct-sel'), opts = CFG.accounts.map(function (x) { var y = a && x.id === a.id ? a : x; return [String(x.id), (y.label || y.broker || 'account') + ' · ' + (y.login || '—') + ' · ' + (y.mode || 'NOT KNOWN')]; }).concat([['+', '+ connect another account…']]), sig = JSON.stringify(opts);
    if (sel._sig !== sig) { sel._sig = sig; sel.textContent = ''; opts.forEach(function (o) { var op = el('option', null, o[1]); op.value = o[0]; sel.appendChild(op); }); }
    if (a && sel.value !== String(a.id) && document.activeElement !== sel) sel.value = String(a.id);
    var mode = (a && a.mode) || 'NOT KNOWN', tag = $('acct-mode');
    setText(tag, mode); setCls(tag, 'tag ' + (mode === 'DEMO' ? 'demo' : mode === 'REAL' ? 'real' : 'unk'));
    // link pill: a word and a mark, never colour alone
    var pill = $('link-pill'), link = ST && a ? a.link : null, age = linkAge(), txt, cls;
    if (!ST) { txt = '… reading'; cls = 'none'; }
    else if (link === 'LIVE') { txt = '● LIVE'; cls = 'live'; }
    else if (link === 'STALE') { txt = '▲ STALE ' + fAge(age); cls = 'stale'; }
    else if (link === 'OFFLINE') { txt = '■ OFFLINE'; cls = 'off'; }
    else if (link === 'DISCONNECTED') { txt = '○ DISCONNECTED'; cls = 'none'; }
    else if (link === 'NEVER') { txt = '— NEVER'; cls = 'none'; }
    else { txt = String(link || 'NOT KNOWN'); cls = 'none'; }
    if (ST && na) { txt += ' ?'; cls = 'none'; }
    setText(pill, txt); setCls(pill, 'pill ' + cls);
    pill.title = a ? 'bridge says: ' + (a.conn_status || '—') + (a.conn_detail ? ' — ' + a.conn_detail : '') + ' · bridge ' + (a.bridge_name || '—') + (a.bridge_online === false ? ' (not seen)' : '') + ' · last state ' + fUtc(a.last_sync_at) : '';
    // Algo
    var ab = $('algo-btn'), on = !!(ST && a && a.algo_on);
    setText(ab, !ST ? 'ALGO —' : on ? 'ALGO ON' : 'ALGO OFF'); ab.classList.toggle('is-on', on); ab.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (!ST || na) ab.disabled = true; else if (!DLG) ab.disabled = false;
    // trading buttons: greyed with the reason when an order cannot be sent; the ticket still opens to show the calculation
    var why = whyNot(true);
    ['q-buy', 'q-sell', 'q-new'].forEach(function (id) { var b = $(id); b.classList.toggle('muted', !!why); b.title = why ? 'Cannot be sent now: ' + why + ' (the ticket still opens to show the calculation)' : 'open the order ticket'; });
    // 5.312: the broker's own bid and ask of the chart's symbol on Sell and Buy, and the spread between them. A quote that is old,
    // whose age is not known, or a link that is not LIVE, is drawn dim WITH THE WORD: a price of before must not look like the price of now.
    var q = quote(CH.sym), qd = digitsOf(CH.sym), qmax = ST && ST.risk ? ST.risk.max_quote_age_s : null;
    // a quote's age is as of the service's last report: while the link is not live, the time since that report is added to it
    var qlate = ST && !linkLive() && isNum(ST.quotes_age_s) ? ST.quotes_age_s + (POLL.okAt != null ? (now() - POLL.okAt) / 1000 : 0) : 0;
    var qage = q && isNum(q.age_s) ? q.age_s + qlate : null;
    var qold = !!q && (!linkLive() || qage === null || (isNum(qmax) && qage > qmax)), sp = $('q-spr');
    setText($('q-sell-px'), q ? fPrice(q.bid, qd) : '—'); setText($('q-buy-px'), q ? fPrice(q.ask, qd) : '—');
    $('q-sell-px').classList.toggle('old', qold); $('q-buy-px').classList.toggle('old', qold);
    setText(sp, !ST ? '' : !q ? 'no quote' : qold ? (qage !== null ? 'stale ' + fAge(qage) : 'age —') : isNum(q.spread_points) ? fInt(q.spread_points) + ' pts' : '— pts'); setCls(sp, 'fine' + (ST && (!q || qold) ? ' amber' : ''));
    var eb = $('emg-btn'), es = !!(a && a.emergency_stop);
    setText(eb, emgName(es)); eb.setAttribute('aria-label', es ? 'EMERGENCY STOP IS ON' : 'EMERGENCY STOP'); eb.title = es ? 'The emergency stop is ON. Press to release it.' : 'Blocks every NEW order on this account. It closes nothing and cancels nothing.'; eb.classList.toggle('is-on', es); eb.disabled = !ST || na;
    // banners
    $('b-emg').classList.toggle('hide', !es); setText($('b-emg-why'), es && a.emergency_reason ? 'Reason given: ' + a.emergency_reason : '');
    $('b-sim').classList.toggle('hide', !(f.simulated || (a && a.simulated)));
    $('b-exec').classList.toggle('hide', !!f.execution);
    var bn = $('b-net'), quiet = na || (POLL.okAt == null && sil > 4);
    bn.classList.toggle('hide', !quiet);
    bn.title = quiet ? 'No answer from the server. Everything on this screen is as of the last answer.' : '';
    if (quiet) setText(bn, 'No answer from the server for ' + Math.round(sil) + ' s. ' + (ST ? 'Everything on this screen is as of the last answer.' : 'Nothing has been read yet.') + (POLL.err ? ' (' + POLL.err + ')' : ''));
    var bl = $('b-link'), lt = '';
    if (ST && a) {
      var asof = age != null ? fAge(age) + ' ago' : (a.last_sync_at ? 'at ' + fUtc(a.last_sync_at) : 'a time that is not known');
      if (link === 'STALE') lt = 'Link to the broker is STALE — what is shown is as of ' + asof + '.';
      else if (link === 'OFFLINE') lt = 'Link to the broker is OFFLINE — what is shown is the last state, as of ' + asof + '.';
      else if (link === 'DISCONNECTED') lt = 'This account is DISCONNECTED — what is shown is the last state, as of ' + asof + '. Connect it in the Account Manager.';
      else if (link === 'NEVER') lt = 'No state has ever arrived for this account. Connect it in the Account Manager.';
      // the server's own reason; left out where the sentence above already says all of it
      if (f.execution && !a.can_trade && a.cannot_trade_reason && link !== 'NEVER' && link !== 'DISCONNECTED') lt += (lt ? ' ' : 'Orders cannot be sent: ') + a.cannot_trade_reason;
      if (a.needs_reconcile && link === 'LIVE') lt += (lt ? ' ' : '') + 'Waiting for one full state from the broker after a lost link: automated orders stay blocked until it arrives.';
    }
    bl.classList.toggle('hide', !lt); setText(bl, lt); bl.title = lt; setCls(bl, 'bn bn-link' + (link === 'OFFLINE' || link === 'NEVER' ? ' bad' : '') + (lt ? '' : ' hide'));
    // account bar
    var i = ST && ST.info, cur = i && i.currency ? ' ' + i.currency : '';
    function money(id, v, signed) { var e = $(id); setText(e, isNum(v) ? (signed ? fSigned(v) : fMoney(v)) + cur : '—'); setCls(e, 'v' + (signed && arrow(v) ? ' ' + arrow(v) : '')); }
    money('ac-balance', i && i.balance); money('ac-equity', i && i.equity); money('ac-margin', i && i.margin); money('ac-free', i && i.margin_free);
    setText($('ac-level'), i && isNum(i.margin_level) ? fPct(i.margin_level, 1) : '—'); money('ac-float', i && i.profit, true);
    var day = ST && ST.day; money('ac-day', day && day.total_pnl, true);
    setText($('ac-day-l'), 'Today P/L' + (day && day.server_day ? ' · server day ' + day.server_day : ''));
    $('ac-day').title = day ? 'closed ' + fSigned(day.closed_pnl) + ' · floating ' + fSigned(day.floating_pnl) + ' · ' + fInt(day.trades) + ' trades' : '';
    var ia = i && isNum(i.age_s) ? i.age_s + (POLL.okAt != null ? (now() - POLL.okAt) / 1000 : 0) : null, ae = $('ac-age');
    setText(ae, ia == null ? '—' : fAge(ia) + ' ago'); setCls(ae, 'v' + (ia != null && ia > 10 ? ' amber' : ''));
  }

  // ── Market Watch ────────────────────────────────────────────────────────────────────────────────────────────
  var MW = {rows: {}, last: {}, groups: {}, head: null, busy: false};
  function watchSet(list) {
    if (MW.busy || A.id == null) return;
    MW.busy = true; var msg = $('mw-msg'); msg.classList.add('hide');
    postJSON(P + '/account/' + encodeURIComponent(A.id) + '/watch', {symbols: list}).then(function (r) {
      if (!r || r.ok === false) throw new Error((r && r.error) || 'the server refused and gave no reason');
      if (ST && Array.isArray(r.watch)) ST.watch = r.watch;
      watchRender();
    }).catch(function (e) { msg.textContent = 'Market Watch was NOT changed: ' + String(e.message || e); msg.className = 'fine down'; }).then(function () { MW.busy = false; });
  }
  function watchRender() {
    var box = $('mw-rows'), list = (ST && ST.watch) || [], maxAge = ST && ST.risk ? ST.risk.max_quote_age_s : null;
    if (!MW.head) {
      MW.head = el('div', 'mwr mwh'); ['Symbol', 'Bid', 'Ask', 'Sprd', 'Age', ''].forEach(function (h, i) { MW.head.appendChild(el(i ? 'span' : 'b', null, h)); });
      MW.head.children[3].title = 'spread in points'; MW.head.children[4].title = 'seconds since the bridge last saw this quote change'; box.appendChild(MW.head);
      MW.none = el('div', 'fine'); MW.none.style.padding = '10px 8px'; box.appendChild(MW.none);
    }
    setText(MW.none, !ST ? (POLL.fails ? 'not read yet' : 'reading…') : list.length ? '' : 'Market Watch is empty. Add a symbol below.'); MW.none.classList.toggle('hide', !!(ST && list.length));
    // 5.310: a list nobody edited follows the platform's assets by the broker's names; an asset with no name here is NAMED.
    var note = $('mw-note'), gone = (ST && ST.watch_not_offered) || [];
    if (note) {
      setText(note, ST && ST.watch_auto ? 'SignalMesh assets, by this broker\u2019s names.' + (gone.length ? ' Not offered here under a known name: ' + gone.join(', ') + '.' : '') : '');
      note.classList.toggle('hide', !(ST && ST.watch_auto));
    }
    var qa = ST && isNum(ST.quotes_age_s) ? ST.quotes_age_s : null;
    setText($('mw-as'), ST && qa != null && (qa > 5 || !linkLive()) ? 'quotes as of ' + fAge(qa + (POLL.okAt != null ? (now() - POLL.okAt) / 1000 : 0)) + ' ago' : '');
    box.classList.toggle('asof', !!ST && !linkLive());                 // not live: the quotes are dimmed, with their age in the head
    var seen = {}, grp = UI.mwg !== false, gb = $('mw-grp');
    if (gb) { gb.classList.toggle('on', grp); gb.setAttribute('aria-pressed', grp ? 'true' : 'false'); }
    list.forEach(function (sym, idx) {
      seen[sym] = 1; var r = MW.rows[sym];
      if (!r) {
        r = MW.rows[sym] = {el: el('div', 'mwr'), name: el('b'), nm: el('span', null, sym), dir: el('span'), bid: el('span'), ask: el('span'), sp: el('span', 'dim'), age: el('span', 'age'), dot: el('i', 'dot'), at: el('span')};
        r.name.appendChild(r.nm); r.name.appendChild(r.dir);
        var x = btn('×', 'x', function (e) { e.stopPropagation(); watchSet(((ST && ST.watch) || []).filter(function (s) { return s !== sym; })); }, 'remove ' + sym + ' from Market Watch'); x.setAttribute('aria-label', 'remove ' + sym);
        r.age.appendChild(r.dot); r.age.appendChild(r.at);
        [r.name, r.bid, r.ask, r.sp, r.age, x].forEach(function (c) { r.el.appendChild(c); });
        r.el.tabIndex = 0; r.el.title = 'click: chart ' + sym + ' · double-click: order ticket';
        r.el.addEventListener('click', function () { if (CH.sym !== sym) setSymbol(sym); if (!wide.matches) { mwShow(false); mview('chart'); } });
        r.el.addEventListener('dblclick', function () { ticketOpen({symbol: sym, type: 'MARKET'}); });
        r.el.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target === r.el) setSymbol(sym); });
      }
      var q = quote(sym), d = digitsOf(sym), last = MW.last[sym] || (MW.last[sym] = {bid: null, ask: null, bd: '', ad: ''});
      if (q && isNum(q.bid) && isNum(last.bid) && q.bid !== last.bid) last.bd = q.bid > last.bid ? 'up' : 'down';
      if (q && isNum(q.ask) && isNum(last.ask) && q.ask !== last.ask) last.ad = q.ask > last.ask ? 'up' : 'down';
      if (q) { last.bid = q.bid; last.ask = q.ask; }
      setText(r.dir, last.bd === 'up' ? ' ▲' : last.bd === 'down' ? ' ▼' : ''); setCls(r.dir, last.bd); r.dir.title = last.bd ? 'the last change of the bid was ' + last.bd : '';
      setText(r.bid, q ? fPrice(q.bid, d) : '—'); setCls(r.bid, last.bd); setText(r.ask, q ? fPrice(q.ask, d) : '—'); setCls(r.ask, last.ad);
      setText(r.sp, q ? fInt(q.spread_points) : '—');
      var ag = q ? q.age_s : null, old = isNum(ag) && isNum(maxAge) && ag > maxAge;
      setCls(r.dot, 'dot' + (!isNum(ag) ? '' : old ? ' old' : ' ok')); setText(r.at, !isNum(ag) ? '—' : old ? 'stale ' + fAge(ag) : fAge(ag)); setCls(r.age, 'age' + (old ? ' amber' : !isNum(ag) ? ' dim' : ''));
      r.age.title = !isNum(ag) ? 'the age of this quote is not known' : old ? 'older than the ' + maxAge + ' s this account allows for an order' : 'the bridge saw this quote change ' + fAge(ag) + ' ago';
      r.el.classList.toggle('cur', sym === CH.sym);
    });
    Object.keys(MW.rows).forEach(function (s) { if (!seen[s]) { MW.rows[s].el.remove(); delete MW.rows[s]; delete MW.last[s]; } });
    // 5.314: the rows in their order, under the broker's own folders when grouping is on (mwOrder, _tt_plan.js)
    var used = {}, k = 0;
    mwOrder(list, function (s) { var sp = spec(s); return sp ? sp.path : null; }, grp, UI.mwc || {}).forEach(function (it) {
      var e;
      if (it.sym) { e = MW.rows[it.sym].el; e.classList.toggle('hide', it.hide); }
      else {
        var g = MW.groups[it.g];
        if (!g) {
          g = MW.groups[it.g] = {el: el('div', 'mwr mwg')}; g.el.tabIndex = 0; g.el.setAttribute('role', 'button');
          var flip = function () { UI.mwc = UI.mwc || {}; UI.mwc[it.g] = !UI.mwc[it.g]; keepUI(); watchRender(); };
          g.el.addEventListener('click', flip); g.el.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') flip(); });
        }
        used[it.g] = 1; e = g.el; setText(e, (it.closed ? '▸ ' : '▾ ') + it.g + ' (' + it.n + ')'); e.setAttribute('aria-expanded', it.closed ? 'false' : 'true');
      }
      if (box.children[k + 2] !== e) box.insertBefore(e, box.children[k + 2] || null);
      k++;
    });
    Object.keys(MW.groups).forEach(function (g) { if (!used[g]) { MW.groups[g].el.remove(); delete MW.groups[g]; } });
  }
{% endraw %}
