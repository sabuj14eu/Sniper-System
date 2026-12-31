{% raw %}
  // ── TRADING TERMINAL · the side panel (5.317): the chart symbol's prices, depth of market, calendar ──────────────
  // DISPLAY ONLY. Nothing here builds, checks or sends an order: Sell and Buy open the same ticket as the two buttons
  // of the toolbar, and the prices on them are the state's own quote, exactly as there. The depth of market is the
  // BROKER'S book as the service read it (live.json, `book=1`); a level is never estimated and an old book is dimmed
  // with its age. The calendar is the platform's own table, as in the news circles; a value the feed did not carry
  // is a dash, and when the calendar holds nothing after now, what is coming reads UNKNOWN (Freshness Law).
  var SM = {key: '', at: null, busy: false, timer: null, radar: null, outlook: null, decision: null, err: {}, sig: ''};
  var SM_BASE = '/terminal/api/terminal', SM_EVERY_MS = 60000, SM_OLD_S = 180, SM_ANSWER_OLD_S = 3600;
  var SD = {tab: UI.sideTab === 'dom' || UI.sideTab === 'cal' || UI.sideTab === 'sm' ? UI.sideTab : 'sym', built: false, sig: ''};
  function sideShown() { return UI.side !== false && wide.matches && !$('side').classList.contains('hide'); }
  function sideInit() {
    var tabs = $('side-tabs');
    [['sym', 'Symbol'], ['dom', 'DoM'], ['cal', 'Calendar'], ['sm', 'SignalMesh']].forEach(function (t) {
      var b = btn(t[1], null, function () { SD.tab = t[0]; UI.sideTab = t[0]; keepUI(); sideRender(true); }); b.dataset.t = t[0]; b.setAttribute('role', 'tab'); tabs.appendChild(b);
    });
    $('side-x').addEventListener('click', function () { sideShow(false); });
    $('side-btn').addEventListener('click', function () { sideShow(UI.side === false); });
    $('sd-sell').addEventListener('click', function () { ticketOpen({type: 'MARKET', side: 'SELL'}); });
    $('sd-buy').addEventListener('click', function () { ticketOpen({type: 'MARKET', side: 'BUY'}); });
    LV.onBook = function () { if (sideShown()) sideBook(); };
    sideShow(UI.side !== false, true);
  }
  function sideShow(on, quiet) {
    UI.side = !!on; if (!quiet) keepUI();
    $('side').classList.toggle('hide', !on); $('side-btn').classList.toggle('on', !!on); $('side-btn').setAttribute('aria-pressed', on ? 'true' : 'false');
    sideRender(true); if (on && !quiet) newsLoad(false);
    if (!on) clearTimeout(SM.timer);
  }
  // The depth is asked of the service only while a part that shows it is on the screen.
  function sideWantsBook() { return sideShown() && (SD.tab === 'sym' || SD.tab === 'dom') && !ticketIsOpen(); }
  function sideRender(force) {
    LV.bookWanted = sideWantsBook();
    if (!sideShown()) return;
    document.querySelectorAll('#side-tabs button').forEach(function (b) { var on = b.dataset.t === SD.tab; b.classList.toggle('on', on); b.setAttribute('aria-selected', on ? 'true' : 'false'); });
    $('sd-sym').classList.toggle('hide', SD.tab !== 'sym'); $('sd-dom').classList.toggle('hide', SD.tab !== 'dom'); $('sd-cal').classList.toggle('hide', SD.tab !== 'cal'); $('sd-sm').classList.toggle('hide', SD.tab !== 'sm');
    if (SD.tab === 'sym') sideQuote();
    if (SD.tab === 'sym' || SD.tab === 'dom') sideBook();
    if (SD.tab === 'sym' || SD.tab === 'cal') sideCal(force);
    if (SD.tab === 'sm') { if (force) smLoad(false); smRender(); }
  }
  // Prices of the chart's symbol: the state's quote (the same numbers as the toolbar's Sell and Buy), its age in words.
  function sideQuote() {
    var sym = CH.sym, q = quote(sym), d = digitsOf(sym), qmax = ST && ST.risk ? ST.risk.max_quote_age_s : null;
    var late = ST && !linkLive() && isNum(ST.quotes_age_s) ? ST.quotes_age_s + (POLL.okAt != null ? (now() - POLL.okAt) / 1000 : 0) : 0;
    var age = q && isNum(q.age_s) ? q.age_s + late : null, old = !!q && (!linkLive() || age === null || (isNum(qmax) && age > qmax)), why = whyNot(true);
    setText($('sd-name'), sym || '—');
    setText($('sd-bid'), q ? fPrice(q.bid, d) : '—'); setText($('sd-ask'), q ? fPrice(q.ask, d) : '—');
    $('sd-sell').classList.toggle('old', old); $('sd-buy').classList.toggle('old', old);
    $('sd-sell').classList.toggle('muted', !!why); $('sd-buy').classList.toggle('muted', !!why);
    $('sd-sell').title = $('sd-buy').title = why ? 'Cannot be sent now: ' + why + ' (the ticket still opens to show the calculation)' : 'open the order ticket';
    var hl = dayRange(), t = !ST ? '' : !q ? 'no quote' : old ? (age !== null ? 'quote stale ' + fAge(age) : 'quote age —') : 'Spread ' + (isNum(q.spread_points) ? fInt(q.spread_points) + ' pts' : '— pts');
    setText($('sd-line'), t + (hl ? ' · High ' + fPrice(hl.high, d) + ' · Low ' + fPrice(hl.low, d) : ''));
    setCls($('sd-line'), 'fine' + (ST && (!q || old) ? ' amber' : ''));
    $('sd-line').title = hl ? 'High and Low of the broker\u2019s server day so far, from the bars on the chart' : 'High and Low of the day are shown when the chart\u2019s bars cover the whole server day';
  }
  // High and low of the newest bar's server day, only when the bars on the chart begin before that day (else part
  // of the day is not on the chart and the two numbers would not be the day's).
  function dayRange() {
    var b = CH.bars, n = b.length; if (n < 2 || TF_SEC[CH.tf] >= 86400) return null;
    var day = Math.floor(b[n - 1].time / 86400) * 86400; if (b[0].time >= day) return null;
    var hi = -Infinity, lo = Infinity;
    for (var i = n - 1; i >= 0 && b[i].time >= day; i--) { if (b[i].high > hi) hi = b[i].high; if (b[i].low < lo) lo = b[i].low; }
    return isFinite(hi) && isFinite(lo) ? {high: hi, low: lo} : null;
  }
  // Depth of market. `rows`: how many levels a side shows (the Symbol tab is short, the DoM tab is long).
  function bookWords() {
    if (!ST || !CH.sym) return 'reading…';
    if (!linkLive()) return 'The link to the broker is not live: no depth of market is shown.';
    if (LV.src !== 'tick') return 'The service beside MetaTrader sends no live chart messages (it needs version 1.1.0 or newer). The depth of market comes with them.';
    if (LV.bookState === 'none') return 'The broker\u2019s terminal gave no depth of market for ' + CH.sym + '.';
    if (LV.bookState !== 'ok') return 'Asked the service for the depth of market of ' + CH.sym + '…';
    if (!LV.book || !LV.book.length) return 'The broker\u2019s book for ' + CH.sym + ' is empty right now.';
    return '';
  }
  function bookAge() { return LV.bookAge == null || LV.bookAt == null ? null : LV.bookAge + (now() - LV.bookAt) / 1000; }
  function sideBook() {
    [['sd-book', 6], ['sd-book-full', 32]].forEach(function (p) {
      var box = $(p[0]); if (!box || box.parentNode.classList.contains('hide')) return;
      var words = bookWords(), age = bookAge(), stale = age !== null && age > LIVE_FRESH_S, d = digitsOf(CH.sym), note = $(p[0] + '-note');
      if (words) { box.textContent = ''; box.dataset.sig = ''; setText(note, words); setCls(note, 'fine'); return; }
      var asks = [], bids = [];
      LV.book.forEach(function (r) { if (r[0] === 'SELL') asks.push(r); else if (r[0] === 'BUY') bids.push(r); });
      asks.sort(function (a, c) { return a[1] - c[1]; }); bids.sort(function (a, c) { return c[1] - a[1]; });
      asks = asks.slice(0, p[1]); bids = bids.slice(0, p[1]);
      var max = 0; asks.concat(bids).forEach(function (r) { if (r[2] > max) max = r[2]; });
      var sig = JSON.stringify([asks, bids, d]);
      if (sig !== box.dataset.sig) {
        box.dataset.sig = sig; box.textContent = '';
        var row = function (r, cls) {
          var e = el('div', 'bk ' + cls), bar = el('i'); bar.style.width = (max > 0 ? Math.max(2, Math.round(r[2] / max * 100)) : 0) + '%';
          e.appendChild(bar); e.appendChild(el('span', 'num', fPrice(r[1], d))); e.appendChild(el('span', 'num dim', bookVol(r[2]))); return e;
        };
        asks.slice().reverse().forEach(function (r) { box.appendChild(row(r, 'ask')); });      // the farthest ask on top, the best ask just above the spread
        var mid = el('div', 'bk mid'), sp = asks.length && bids.length ? asks[0][1] - bids[0][1] : null;
        mid.appendChild(el('span', 'dim', sp == null ? 'one side only' : 'spread ' + fPrice(sp, d))); box.appendChild(mid);
        bids.forEach(function (r) { box.appendChild(row(r, 'bid')); });
      }
      box.classList.toggle('old', stale);
      setText(note, 'The broker\u2019s book, volume in lots · ' + (age === null ? 'age —' : stale ? 'STALE: as of ' + fAge(age) + ' ago' : 'as of ' + fAge(age) + ' ago')); setCls(note, 'fine' + (stale || age === null ? ' amber' : ''));
    });
  }
  function bookVol(v) { return !isNum(v) ? '—' : v >= 100 ? String(Math.round(v)) : v.toFixed(2); }
  // The calendar: the platform's own events for the chart's asset (the same answer the news circles are drawn from).
  function sideCal(force) {
    [['sd-cal-short', 3], ['sd-cal-full', 80]].forEach(function (p) {
      var box = $(p[0]); if (!box || box.parentNode.classList.contains('hide')) return;
      var d = NEWS.data, short = p[1] === 3;
      if (!d) { box.dataset.sig = ''; box.textContent = ''; box.appendChild(el('div', 'fine', NEWS.err ? 'The calendar was not read: ' + NEWS.err : 'reading the calendar…')); return; }
      var nowS = d.now_utc + (NEWS.at !== null ? (now() - NEWS.at) / 1000 : 0), ev = d.events || [], list;
      if (short) {                                                        // the next three, or when nothing is coming the last three
        list = ev.filter(function (e) { return e.utc >= nowS - 3600; }).slice(0, 3);
        if (!list.length) list = ev.slice(-3);
      } else {
        var from = nowS - 2 * 86400; list = ev.filter(function (e) { return e.utc >= from; }).slice(0, p[1]);
      }
      var unknown = !isNum(d.stored_until) || d.stored_until < nowS, sig = JSON.stringify([list, unknown, Math.floor(nowS / 60), d.asset]);
      if (!force && sig === box.dataset.sig) return;
      box.dataset.sig = sig; box.textContent = '';
      if (unknown) box.appendChild(el('div', 'msg warn', 'What is coming is UNKNOWN: the platform\u2019s calendar holds no event after now. An empty list is not "no news".'));
      if (!list.length) box.appendChild(el('div', 'fine', 'The calendar holds no event for ' + (d.asset || CH.sym) + (short ? ' from here on.' : ' in the last two days or the next ' + (d.ahead_days || 7) + '.')));
      var day = '';
      list.forEach(function (e) {
        var iso = new Date(e.utc * 1000).toISOString(), dd = iso.slice(0, 10);
        if (!short && dd !== day) { day = dd; box.appendChild(el('div', 'cal-day', new Date(e.utc * 1000).toLocaleDateString('en-GB', {weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC'}))); }
        var r = el('div', 'cal' + (e.utc < nowS ? ' past' : '')), head = el('div', 'cal-h'), lv = e.impact === 'high' ? 3 : e.impact === 'medium' ? 2 : e.impact === 'low' ? 1 : 0, imp = el('span', 'imp');
        imp.title = e.impact ? 'impact: ' + e.impact : 'impact not in the feed';
        for (var k = 1; k <= 3; k++) { var bar = el('i'); if (k <= lv) bar.style.background = IMPACT_COL[e.impact] || GREY; imp.appendChild(bar); }
        var diff = e.utc - nowS, rel = Math.abs(diff) < 60 ? 'now' : (diff > 0 ? 'in ' + fAge(diff) : fAge(-diff) + ' ago');
        head.appendChild(imp); head.appendChild(el('span', 'num', (short ? iso.slice(5, 10) + ' ' : '') + iso.slice(11, 16) + ' UTC')); head.appendChild(el('span', 'dim', rel)); head.appendChild(el('b', null, e.currency || '—'));
        r.appendChild(head); r.appendChild(el('div', 'cal-t', e.title));
        var vals = el('div', 'cal-v');
        [['Actual', e.actual], ['Consensus', e.expected], ['Previous', e.previous]].forEach(function (v) { var c = el('span'); c.appendChild(el('b', 'num', v[1] == null || v[1] === '' ? '—' : String(v[1]))); c.appendChild(el('i', null, v[0])); vals.appendChild(c); });
        r.appendChild(vals); box.appendChild(r);
      });
      if (!short) box.appendChild(el('div', 'fine', 'From the platform\u2019s calendar, for ' + (d.asset || CH.sym) + '. Times are UTC. A dash: the value was not in the feed.'));
    });
  }
  // ── the SignalMesh tab (5.318) ─────────────────────────────────────────────────────────────────────────────────
  // His word, 31 Dec 2026: "So this not possible to show here? you have permittion take data from terminl window or
  // platform". Asset Radar, Market Outlook and Decision are READ from the main Terminal's own data doors (the same
  // site, the same login, GET only) and PRINTED: every state, word, level and sentence below is the answer's own.
  // Nothing is calculated here, so nothing exists twice. The rules that keep it honest:
  //   · the symbol asked for is the platform's name of the chart's symbol, as news.json gives it (`asset`);
  //   · nothing is asked while this tab is not on the screen; one read a minute while it is;
  //   · an answer that did not come is NOT READ with the reason, and the older answer is REMOVED, never left standing;
  //   · an answer older than SM_OLD_S is dimmed and says STALE; each part prints the time its own answer carries, and
  //     that line is amber when the time is missing or older than SM_ANSWER_OLD_S (a colour only: the age is always printed);
  //   · DISPLAY ONLY: no value of this tab is read by the ticket, by Algo or by anything that can send an order.
  function smAsset() { var d = NEWS.data; return d && NEWS.key === A.id + '|' + CH.sym && d.asset ? String(d.asset) : ''; }
  function smGet(path) {
    return fetch(SM_BASE + path, {credentials: 'same-origin', headers: {'Accept': 'application/json'}}).then(function (r) {
      return r.text().then(function (t) {
        var b = null; try { b = t ? JSON.parse(t) : null; } catch (e) { b = null; }
        var obj = b !== null && typeof b === 'object' && !Array.isArray(b);
        if (r.ok && obj) return b;
        var det = obj && typeof b.detail === 'string' ? b.detail : obj && b.detail && typeof b.detail.error === 'string' ? b.detail.error : '';
        throw new Error(r.status === 401 ? 'the main Terminal did not accept this login (401)' : r.status === 404 ? 'the main Terminal has no such answer on this server (404)' : r.ok ? 'the main Terminal answered, but not with data' : 'the main Terminal answered ' + r.status + (det ? ': ' + det.slice(0, 200) : ''));
      });
    }, function () { throw new Error('the main Terminal did not answer'); });
  }
  function smLoad(force) {
    clearTimeout(SM.timer);
    if (!sideShown() || SD.tab !== 'sm') return;
    var asset = smAsset();
    if (!asset) { SM.timer = setTimeout(smLoad, 2000); return; }               // news.json has not named the asset yet
    if (SM.busy) return;
    if (SM.key !== asset) { SM.key = asset; SM.at = null; SM.radar = SM.outlook = SM.decision = null; SM.err = {}; force = true; }
    if (!force && SM.at !== null && now() - SM.at < SM_EVERY_MS) { SM.timer = setTimeout(smLoad, SM_EVERY_MS - (now() - SM.at) + 50); return; }
    SM.busy = true;
    var q = '?symbol=' + encodeURIComponent(asset), one = function (name, path) {
      return smGet(path).then(function (d) { if (SM.key === asset) { SM[name] = d; delete SM.err[name]; } },
                              function (e) { if (SM.key === asset) { SM[name] = null; SM.err[name] = String((e && e.message) || e || 'not read'); } });
    };
    Promise.all([one('radar', '/early-move'), one('outlook', '/outlook' + q), one('decision', '/decision' + q)]).then(function () {
      SM.busy = false; if (SM.key === asset) SM.at = now();
      smRender(); SM.timer = setTimeout(smLoad, SM.key === smAsset() ? SM_EVERY_MS : 0);
    });
  }
  function smP(box, text, cls) { var e = el('div', 'sm-p' + (cls ? ' ' + cls : ''), text); box.appendChild(e); return e; }
  function smStr(v) { return typeof v === 'string' ? v : ''; }
  function smAge(iso) { if (!iso) return null; var t = Date.parse(iso); return isNaN(t) ? null : Math.max(0, (Date.now() - t) / 1000); }
  function smRender() {
    if (!sideShown() || SD.tab !== 'sm') return;
    var asset = smAsset(), mine = !!asset && SM.key === asset, age = mine && SM.at !== null ? (now() - SM.at) / 1000 : null, old = age !== null && age > SM_OLD_S;
    var head = !A.id || !CH.sym ? 'No chart symbol yet.' : !asset ? (NEWS.err ? 'The platform\u2019s name for ' + CH.sym + ' was not read: ' + NEWS.err : 'reading the platform\u2019s name for ' + CH.sym + '\u2026')
      : 'SignalMesh for ' + asset + (asset !== CH.sym ? ' (this chart: ' + CH.sym + ')' : '') + ' \u00b7 ' + (age === null ? 'asking the main Terminal\u2026' : (old ? 'STALE: the main Terminal was asked ' : 'the main Terminal was asked ') + fAge(age) + ' ago') + '. Display only.';
    setText($('sm-head'), head); setCls($('sm-head'), 'fine' + (old ? ' amber' : ''));
    ['sm-radar-box', 'sm-outlook-box', 'sm-decision-box'].forEach(function (id) { $(id).classList.toggle('old', old); });
    var sig = JSON.stringify([asset, mine, SM.at, SM.err]);
    if (sig === SM.sig) return;
    SM.sig = sig;
    [['radar', smRadar], ['outlook', smOutlook], ['decision', smDecision]].forEach(function (p) {
      var box = $('sm-' + p[0] + '-box'); box.textContent = '';
      if (!mine || (SM[p[0]] === null && !SM.err[p[0]])) { smP(box, asset ? 'reading\u2026' : '\u2014', 'dim'); return; }
      if (SM.err[p[0]]) { smP(box, 'NOT READ: ' + SM.err[p[0]] + '. Nothing is shown in its place.', 'amber'); return; }
      try { p[1](box, SM[p[0]], asset); } catch (e) { box.textContent = ''; smP(box, 'NOT SHOWN: the answer has a shape this page does not know.', 'amber'); }
    });
  }
  // Asset Radar: the attention rows of radar-strip-v1, in SignalMesh's own order. A quiet asset is not on the list.
  function smRadar(box, d, asset) {
    if (d.state !== 'ANSWERED') { smP(box, (d.state === 'OFF' ? 'The radar row is switched off in the main Terminal' : 'NO ANSWER') + (smStr(d.why) ? ': ' + d.why : '.'), 'amber'); return; }
    var rows = Array.isArray(d.rows) ? d.rows : [], live = d.radar_state === 'LIVE', a = isNum(d.platform_age_s) ? d.platform_age_s : null;
    smP(box, 'Radar ' + (smStr(d.radar_state) || 'state not given') + (a !== null ? ' \u00b7 its reading was ' + fAge(a) + ' old when read' : '') + (isNum(d.measured) ? ' \u00b7 measured ' + d.measured : '') + (isNum(d.not_measured) && d.not_measured ? ' \u00b7 not measured ' + d.not_measured : '') + (isNum(d.closed) && d.closed ? ' \u00b7 market closed ' + d.closed : ''), live ? 'dim' : 'amber');
    if (!live) { smP(box, smStr(d.why) || 'A radar that is not LIVE lists nothing.', 'amber'); return; }
    var here = false;
    rows.forEach(function (r) {
      if (!r || typeof r.symbol !== 'string') return;
      var me = r.symbol === asset, e = el('div', 'sm-r' + (me ? ' me' : '')); if (me) here = true;
      e.appendChild(el('b', null, r.symbol));
      var t = el('span'); t.appendChild(el('span', r.state === 'MOVING' || r.state === 'BREAKOUT WATCH' ? 'amber' : null, smStr(r.state) || '\u2014'));
      t.appendChild(document.createTextNode((r.direction === 'UP' ? ' \u2191 UP' : r.direction === 'DOWN' ? ' \u2193 DOWN' : ' \u00b7 direction not given') + (smStr(r.direction_note) ? ' (' + r.direction_note + ')' : '') + (isNum(r.change_pct) ? ' \u00b7 ' + (r.change_pct > 0 ? '+' : '') + r.change_pct.toFixed(2) + '%' : '')));
      if (smStr(r.summary)) t.appendChild(el('div', 'fine', r.summary));
      e.appendChild(t); e.title = (Array.isArray(r.evidence) ? r.evidence.map(function (v) { return (v.on === true ? '\u2713 ' : v.on === false ? '\u00b7 ' : '? ') + smStr(v.label) + (smStr(v.text) ? ': ' + v.text : ''); }).join('\n') : '');
      box.appendChild(e);
    });
    if (!rows.length) smP(box, 'SignalMesh lists no asset for attention now.', 'dim');
    if (!here) smP(box, asset + ' is not on the attention list now. That is not a reading of ' + asset + ': an asset that was not measured is not on the list either.', 'fine');
    if (isNum(d.left_out) && d.left_out) smP(box, d.left_out + ' row(s) left out: a word the main Terminal does not know.', 'fine');
    smP(box, smStr(d.authority) || 'Display only. Not a signal.', 'fine');
  }
  // Market Outlook: the three questions of market-scenarios-v1 for the asset, from closed DAILY candles.
  function smOutlook(box, o, asset) {
    if (o.state !== 'OK') { smP(box, (smStr(o.state) || 'NO ANSWER') + (smStr(o.note) ? ': ' + o.note : ''), 'amber'); return; }
    var r = o.read, dec = isNum(o.decimals) ? o.decimals : 2;
    if (!r || typeof r !== 'object') { smP(box, 'The answer holds no reading for ' + asset + '.', 'amber'); return; }
    if (smStr(r.symbol) && r.symbol !== asset) { smP(box, 'NOT SHOWN: the answer is for ' + r.symbol + ', not for ' + asset + '.', 'amber'); return; }
    var lv = function (l) { return l && isNum(l.value) ? fPrice(l.value, dec) + (smStr(l.name) ? ' (' + l.name + ')' : '') : '\u2014'; };
    var big = el('div', 'sm-big' + (r.state === 'UP' ? ' up' : r.state === 'DOWN' ? ' down' : ' amber'), r.heading && smStr(r.heading.word) ? r.heading.word : smStr(r.state) || 'UNKNOWN'); box.appendChild(big);
    if (r.heading && smStr(r.heading.why)) smP(box, r.heading.why);
    if (smStr(r.reason)) smP(box, r.reason, 'amber');
    (Array.isArray(r.interesting) ? r.interesting : []).slice(0, 3).forEach(function (i) {
      if (!i) return; var e = smP(box, ''); e.appendChild(el('b', null, (smStr(i.kind) || 'LEVEL') + ' ' + lv(i.level))); if (smStr(i.text)) e.appendChild(document.createTextNode(': ' + i.text));
    });
    if (r.wrong && isNum(r.wrong.value)) { var w = smP(box, ''); w.appendChild(el('b', null, 'Wrong ' + (smStr(r.wrong.side) ? r.wrong.side + ' ' : 'at ') + fPrice(r.wrong.value, dec))); if (smStr(r.wrong.text)) w.appendChild(document.createTextNode(': ' + r.wrong.text)); }
    var days = isNum(r.bar_age_days) ? r.bar_age_days : null;
    smP(box, 'Daily bar ' + (smStr(r.bar_day) || 'not given') + (days !== null ? ' \u00b7 ' + (days < 1 ? 'under a day old' : days.toFixed(1) + ' days old') + ' when written' : '') + (isNum(r.close) ? ' \u00b7 close ' + fPrice(r.close, dec) : '') + (smStr(r.structure) ? ' \u00b7 ' + r.structure : ''), 'fine');
    var oa = smAge(o.as_of); smP(box, oa === null ? 'The answer carries no time of its own.' : 'SignalMesh wrote this answer ' + fAge(oa) + ' ago' + (o.is_fixture === true ? ' \u00b7 RECORDED TEST DATA, not the market' : ''), oa === null || oa > SM_ANSWER_OLD_S || o.is_fixture === true ? 'amber' : 'fine');
    var tr = o.track && o.track.here; if (tr && smStr(tr.verdict)) smP(box, 'Its record here: ' + tr.verdict, 'fine');
    smP(box, smStr(o.authority) || 'A state, not a forecast.', 'fine');
  }
  // Decision: the plan state of the main Terminal's decision view. Levels are SignalMesh's, on ITS candles.
  function smDecision(box, d, asset) {
    if (smStr(d.symbol) && d.symbol !== asset) { smP(box, 'NOT SHOWN: the answer is for ' + d.symbol + ', not for ' + asset + '.', 'amber'); return; }
    var dec = isNum(d.decimals) ? d.decimals : 2, sum = smStr(d.summary) || 'UNKNOWN';
    box.appendChild(el('div', 'sm-big' + (sum === 'READY' ? ' up' : sum === 'INVALIDATED' ? ' down' : ' amber'), 'PLAN ' + (smStr(d.summary_label) || sum)));
    var dr = d.desk_read; if (dr && smStr(dr.state) && dr.state !== 'OK') smP(box, 'The desk was NOT READ (' + dr.state + ')' + (smStr(dr.error) ? ': ' + dr.error : '') + '. This is not "no setup".', 'amber');
    if (smStr(d.plan_reason) && sum !== 'READY') { var y = smP(box, ''); y.appendChild(el('b', null, 'Why: ')); y.appendChild(document.createTextNode(d.plan_reason)); }
    if (sum === 'READY' && isNum(d.entry)) {
      smP(box, (smStr(d.order_type) || 'ORDER TYPE NOT GIVEN') + ' \u00b7 entry ' + fPrice(d.entry, dec) + ' \u00b7 SL ' + fPrice(d.sl, dec) + ' \u00b7 TP1 ' + fPrice(d.tp1, dec) + (isNum(d.tp2) ? ' \u00b7 TP2 ' + fPrice(d.tp2, dec) : '') + (isNum(d.rr1) ? ' \u00b7 RR ' + d.rr1.toFixed(2) : ''));
      smP(box, 'These levels are on SignalMesh\u2019s candles, not on this broker\u2019s prices. They are not put into the ticket.', 'amber');
    }
    ['BUY', 'SELL'].forEach(function (k) { var sd = d.sides && d.sides[k]; if (sd && smStr(sd.state)) { var e = smP(box, ''); e.appendChild(el('b', null, k + ' ' + sd.state)); if (smStr(sd.reason)) e.appendChild(document.createTextNode(': ' + sd.reason)); } });
    var g = Array.isArray(d.gates) ? d.gates : [], bad = g.filter(function (x) { return x && x.ok === false; });
    if (g.length) {
      var ge = smP(box, 'Gates: ' + (g.length - bad.length) + ' of ' + g.length + ' pass' + (bad.length ? ' \u00b7 blocked: ' + bad.map(function (x) { return smStr(x.gate) + (x.first_block ? ' (first)' : ''); }).join(', ') : ''), bad.length ? 'amber' : null);
      ge.title = g.map(function (x) { return (x.ok === true ? '\u2713 ' : x.ok === false ? '\u2717 ' : '? ') + smStr(x.gate) + (smStr(x.detail) ? ': ' + x.detail : ''); }).join('\n');
    }
    var ctx = [['bias', d.bias], ['structure', d.structure], ['regime', d.regime], ['news', d.news_risk], ['session', d.session]].filter(function (x) { return smStr(x[1]); }).map(function (x) { return x[0] + ' ' + x[1]; });
    if (ctx.length) smP(box, ctx.join(' \u00b7 '), 'fine');
    (Array.isArray(d.invalidation) ? d.invalidation : []).slice(0, 2).forEach(function (t) { if (smStr(t)) smP(box, t, 'fine'); });
    var f = d.freshness && d.freshness.candles, pa = d.provenance ? smAge(d.provenance.engine_as_of) : null, stale = (f && smStr(f.state) && f.state !== 'LIVE');
    smP(box, 'Its candles: ' + (f && smStr(f.state) ? f.state + (isNum(f.age_min) ? ', newest closed ' + Math.round(f.age_min) + ' min old' : '') : 'freshness not given') + (pa !== null ? ' \u00b7 engine read ' + fAge(pa) + ' ago' : ' \u00b7 engine time not given') + (d.provenance && d.provenance.provider === 'fixture' ? ' \u00b7 RECORDED TEST DATA, not the market' : ''), stale || pa === null || pa > SM_ANSWER_OLD_S || (d.provenance && d.provenance.provider === 'fixture') ? 'amber' : 'fine');
  }
{% endraw %}
