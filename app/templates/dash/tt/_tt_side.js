{% raw %}
  // ── TRADING TERMINAL · the side panel (5.317): the chart symbol's prices, depth of market, calendar ──────────────
  // DISPLAY ONLY. Nothing here builds, checks or sends an order: Sell and Buy open the same ticket as the two buttons
  // of the toolbar, and the prices on them are the state's own quote, exactly as there. The depth of market is the
  // BROKER'S book as the service read it (live.json, `book=1`); a level is never estimated and an old book is dimmed
  // with its age. The calendar is the platform's own table, as in the news circles; a value the feed did not carry
  // is a dash, and when the calendar holds nothing after now, what is coming reads UNKNOWN (Freshness Law).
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
    if (SD.tab === 'sym' || SD.tab === 'cal') sideCal(force);        // the SignalMesh tab is links: it reads nothing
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
{% endraw %}
