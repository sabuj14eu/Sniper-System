{% raw %}
  // ── TRADING TERMINAL · orders: the one flow every order goes through, the ticket, the row dialogs ────────────
  // preview (the server's own calculation and every reason) → one deliberate press → the command's status, read
  // from state.commands until it is final. Success words appear ONLY for CONFIRMED or PARTIAL: the broker's answer.
  var FLOWS = [];
  function flowsOnState() { FLOWS.slice().forEach(function (f) { f.onState(); }); }
  function findCmd(c) {
    var list = (ST && ST.commands) || [];
    for (var i = 0; i < list.length; i++) if ((c.id != null && list[i].id === c.id) || (c.client_id && list[i].client_id === c.client_id)) return list[i];
    return null;
  }
  // What a command's status means, in words. cls: wait | good | bad | unk.
  function cmdWords(c) {
    var d = c.symbol ? digitsOf(c.symbol) : 2, det = c.status_detail ? String(c.status_detail) : '';
    var where = (c.broker_order != null ? ': ticket ' + c.broker_order : '') + (isNum(c.fill_price) ? ' at ' + fPrice(c.fill_price, d) : '');
    switch (c.status) {
      case 'QUEUED': return {cls: 'wait', head: 'Queued — waiting for the execution bridge to take it', text: 'Nothing has reached the broker yet.'};
      case 'SENT': return {cls: 'wait', head: 'Sent — waiting for the broker', text: 'The bridge took it. The broker has not answered yet.'};
      case 'CONFIRMED': return {cls: 'good', head: 'CONFIRMED by the broker' + where, text: (isNum(c.fill_volume) ? 'Volume ' + fVol(c.fill_volume) + '. ' : '') + det};
      case 'PARTIAL': return {cls: 'good', head: 'PARTIAL — the broker filled ' + fVol(c.fill_volume) + ' of ' + fVol(c.volume) + where, text: 'The rest was not filled. ' + det};
      case 'REJECTED': return {cls: 'bad', head: 'REJECTED by the broker', text: (det || 'The broker gave no reason.') + (c.broker_retcode != null ? ' (return code ' + c.broker_retcode + ')' : '')};
      case 'REFUSED': return {cls: 'bad', head: 'REFUSED — it was never sent to the broker', text: det || 'The risk checks said no.'};
      case 'EXPIRED': return {cls: 'bad', head: 'EXPIRED — nobody took it in time; it was never sent', text: det};
      case 'NOT_EXECUTED': return {cls: 'bad', head: 'NOT EXECUTED — nothing was placed', text: det};
      case 'UNKNOWN': return {cls: 'unk', head: 'NOT SETTLED', text: 'not settled — do not send again; the broker\'s history will decide. ' + det};
      default: return {cls: 'unk', head: String(c.status || 'no status'), text: det};
    }
  }
  var CALC_ROWS = {
    entry: ['Entry', function (c, d) { return fPrice(c.entry, d); }],
    volume: ['Volume', function (c) { return fVol(c.volume) + (isNum(c.volume) ? ' lots' : ''); }],
    sl_distance: ['Stop distance', function (c, d) { return fPrice(c.sl_distance, d); }],
    risk: ['Risk if the stop is hit', function (c) { return fMoney(c.risk_money) + (isNum(c.risk_money) ? ' ' + (c.currency || '') : '') + ' · ' + fPct(c.risk_pct); }],
    reward: ['Reward at the target', function (c) { return fMoney(c.reward_money) + (isNum(c.reward_money) ? ' ' + (c.currency || '') : ''); }],
    rr: ['Reward : risk', function (c) { return isNum(c.rr) ? c.rr.toFixed(2) + ' : 1' : '—'; }],
    margin: ['Margin', function (c) { return fMoney(c.margin) + (isNum(c.margin) ? ' ' + (c.currency || '') : '') + ' · used after ' + fPct(c.margin_pct_after, 1); }],
    spread: ['Spread', function (c) { return fInt(c.spread_points) + (isNum(c.spread_points) ? ' pts' : '') + ' · ' + fPct(c.spread_pct, 3); }],
    quote_age: ['Quote age', function (c) { return fAge(c.quote_age_s); }],
    volume_for_risk: ['Volume the risk % gives', function (c) { return fVol(c.volume_for_risk) + (isNum(c.volume_for_risk) ? ' lots' : ''); }]
  };
  var ROWS_OPEN = ['entry', 'volume', 'sl_distance', 'risk', 'reward', 'rr', 'margin', 'spread', 'quote_age', 'volume_for_risk'];

  // o: {calcEl, reasonsEl, statusEl, submitEl, whyEl, body(), sentence(body, calc), newExposure, rows, tone(body)}
  function makeFlow(o) {
    var f = {seq: 0, busy: false, dirty: false, verdict: null, calc: null, reasons: [], err: '', sending: false, frozen: null, neterr: '', cmd: null, note: '', prevAt: 0, timer: null, dead: false};
    var cells = {};
    (o.rows || ROWS_OPEN).forEach(function (k) { var r = el('div'); r.appendChild(el('i', null, CALC_ROWS[k][0])); cells[k] = el('b', null, '—'); r.appendChild(cells[k]); o.calcEl.appendChild(r); });
    f.tracking = function () { return !!(f.cmd && !FINAL[f.cmd.status]); };
    f.idle = function () { return !f.busy && !f.dirty && !f.sending && !f.frozen && !f.tracking(); };
    f.changed = function () { if (f.dead || f.sending || f.frozen) return; clearTimeout(f.timer); f.dirty = true; f.paint(); f.timer = setTimeout(f.preview, 300); };
    f.preview = function () {
      if (f.dead || f.sending || f.frozen) return;
      clearTimeout(f.timer); var b = o.body(), my = ++f.seq;
      if (!b || b.error) { f.busy = false; f.dirty = false; f.verdict = null; f.calc = null; f.reasons = []; f.err = (b && b.error) || ''; f.paint(); return; }
      f.busy = true; f.paint();
      postJSON(P + '/order/preview', b).then(function (r) {
        if (my !== f.seq || f.dead) return;
        f.busy = false; f.dirty = false; f.prevAt = now(); f.err = r && r.ok === false ? (r.error || 'The server refused the preview.') : '';
        f.verdict = (r && r.verdict) || null; f.calc = (r && r.calc) || null; f.reasons = (r && r.reasons) || []; f.paint();
      }).catch(function (e) {
        if (my !== f.seq || f.dead) return;
        f.busy = false; f.dirty = false; f.prevAt = now(); f.verdict = null; f.calc = null; f.reasons = []; f.err = 'The preview was not answered: ' + String(e.message || e); f.paint();
      });
    };
    f.canSubmit = function () { return f.verdict === 'ACCEPT' && f.idle() && !whyNot(o.newExposure); };
    // One press, one client_id. After a network error the SAME body with the SAME client_id is sent again: the
    // platform returns the first command and places nothing new.
    f.submit = function () {
      if (f.dead || f.sending) return;
      var b = f.frozen;
      if (!b) { if (!f.canSubmit()) return; b = o.body(); if (!b || b.error) return; b.client_id = uuid(); }
      f.frozen = b; f.sending = true; f.neterr = ''; f.note = ''; f.cmd = null; f.paint();
      postJSON(P + '/order', b).then(function (r) {
        if (f.dead) return;
        f.sending = false; f.frozen = null;
        if (r && r.reasons) f.reasons = r.reasons; if (r && r.calc) f.calc = r.calc; if (r && r.verdict) f.verdict = r.verdict;
        if (r && r.command) { f.cmd = r.command; f.err = ''; }
        else f.err = (r && r.error) || 'The server stored no order and gave no reason.';
        f.onState();
      }).catch(function (e) { if (f.dead) return; f.sending = false; f.neterr = String(e.message || e); f.paint(); });
    };
    f.giveUp = function () { f.frozen = null; f.neterr = ''; f.note = 'It is NOT KNOWN whether that order was taken. Look at "Orders sent" before sending anything again.'; f.paint(); };
    f.forget = function () { f.cmd = null; f.note = ''; f.paint(); };
    f.reset = function () { f.seq++; clearTimeout(f.timer); f.busy = false; f.dirty = false; f.verdict = null; f.calc = null; f.reasons = []; f.err = ''; if (!f.sending && !f.frozen) { f.cmd = null; f.note = ''; } f.paint(); };
    f.onState = function () { if (f.dead) return; if (f.cmd) { var c = findCmd(f.cmd); if (c) f.cmd = c; } f.paint(); };
    f.paint = function () {
      if (f.dead) return;
      var b = o.body(), ok = b && !b.error, d = ok && b.symbol ? digitsOf(b.symbol) : 2, c = f.calc || {}, why = whyNot(o.newExposure);
      Object.keys(cells).forEach(function (k) { setText(cells[k], f.calc ? CALC_ROWS[k][1](c, d) : '—'); });
      o.calcEl.classList.toggle('busy', f.busy || f.dirty);
      // every reason the server gave, blocking ones first; then what this page itself could not read
      var items = [];
      f.reasons.forEach(function (r) { if (r && r.blocks) items.push(['block', r.text || r.code || 'refused']); });
      f.reasons.forEach(function (r) { if (r && !r.blocks) items.push(['warn', r.text || r.code || 'warning']); });
      if (f.err) items.unshift(['block', f.err]);
      if (!f.err && !items.length && f.verdict === 'ACCEPT' && !f.busy && !f.dirty) items.push(['ok', 'The checks accept this order as it stands now.']);
      var sig = JSON.stringify(items);
      if (o.reasonsEl._sig !== sig) { o.reasonsEl._sig = sig; o.reasonsEl.textContent = ''; items.forEach(function (it) { o.reasonsEl.appendChild(el('li', it[0], it[1])); }); }
      if (o.whyEl) { o.whyEl.classList.toggle('hide', !why); setText(o.whyEl, why ? 'Cannot be sent now: ' + why : ''); }
      var sb = o.submitEl, text = ok ? o.sentence(b, f.calc) : 'Fill in the order';
      if (f.sending) text = 'Sending…'; else if (f.frozen) text = 'Waiting for your choice above'; else if (f.busy || f.dirty) text = 'Checking… ' + text;
      setText(sb, text); sb.disabled = !f.canSubmit();
      setCls(sb, 'submit' + (ok && o.tone ? ' ' + o.tone(b) : ''));
      sb.title = sb.disabled ? (why || (f.verdict === 'REFUSE' ? 'the checks refuse this order — see the reasons' : f.tracking() ? 'the last order is not settled yet' : '')) : '';
      // the status box
      var st = o.statusEl, w = null, acts = [];
      if (f.sending) w = {cls: 'wait', head: 'Sending to the platform…', text: ''};
      else if (f.frozen && f.neterr) {
        w = {cls: 'unk', head: 'No answer from the server', text: 'It is NOT KNOWN whether this order was taken (' + f.neterr + '). "Send the same order again" uses the same order id, so it cannot be placed twice.'};
        acts = [['Send the same order again', f.submit], ['Stop', f.giveUp]];
      } else if (f.cmd) { w = cmdWords(f.cmd); w.text = (w.text || '') + ' (order #' + f.cmd.id + ')'; if (f.tracking()) acts = [['Stop watching this order', f.forget]]; else acts = [['Clear', f.forget]]; }
      else if (f.note) { w = {cls: 'unk', head: 'Not known', text: f.note}; acts = [['Clear', f.forget]]; }
      var ssig = w ? JSON.stringify([w, acts.map(function (a) { return a[0]; })]) : '';
      if (st._sig !== ssig) {
        st._sig = ssig; st.textContent = ''; st.className = 'status' + (w ? ' ' + w.cls : ' hide');
        if (w) { st.appendChild(el('b', null, w.head)); if (w.text) st.appendChild(el('span', null, w.text)); if (acts.length) { var row = el('div', 'row'); acts.forEach(function (a) { row.appendChild(btn(a[0], 'mini', a[1])); }); st.appendChild(row); } }
      }
    };
    return f;
  }

  // ── the order ticket ────────────────────────────────────────────────────────────────────────────────────────
  var TK = {open: false, side: 'BUY', vmode: 'vol', armed: null, flow: null, back: null, dist: {}};
  var TK_D = {'tk-sld': 'tk-sl', 'tk-tpd': 'tk-tp'};                   // 5.314: the distance box of each level
  var TK_HINT = 'Stop Loss and Take Profit are PRICES. Type a price, or a distance in the box beside it';
  var TK_PX = ['tk-price', 'tk-stl', 'tk-sl', 'tk-tp'];
  function ticketIsOpen() { return TK.open; }
  function ticketArmed() { return TK.open && TK.armed && !$('ticket').classList.contains('hide') ? TK.armed : null; }
  function ticketDisarm() { if (TK.armed) TK.armed.classList.remove('armed'); TK.armed = null; setText($('tk-hint'), TK_HINT + (wide.matches ? ', or click a price field and then the chart.' : '.')); $('tk-hint').className = 'fine'; }
  function ticketFill(price) {
    var inp = TK.armed; if (!inp) return;
    if ($('tk-sym').value !== CH.sym) { ticketDisarm(); return; }       // 5.314: the chart's price is never put on another symbol's ticket
    inp.value = price.toFixed(digitsOf($('tk-sym').value)); ticketDisarm(); ticketLevels(inp.id); TK.flow.changed(); tradeLines();
  }
  // 5.314: THE TICKET FOLLOWS THE CHART. An open ticket kept its symbol when the chart went to another one, so the
  // prices read off the new chart were typed onto the old symbol (his report of 30 Dec: silver's 41 and 43 on a gold
  // order; the server refused it). A ticket that is being SENT is not touched: it says which symbol it is for.
  function ticketFollow() {
    if (!TK.open || !CH.sym) return;
    if ($('tk-sym').value !== CH.sym && !TK.flow.sending && !TK.flow.frozen) { ticketSymbols(CH.sym); ticketWipe(); ticketDefaults(true); ticketOnState(); TK.flow.changed(); }
    ticketLevels(null);
  }
  function ticketWipe() { ['tk-price', 'tk-stl', 'tk-sl', 'tk-tp', 'tk-sld', 'tk-tpd'].forEach(function (id) { $(id).value = ''; $(id).classList.remove('bad'); }); TK.dist = {}; }
  function ticketSide() { var t = ticketType(); return t === 'MARKET' ? TK.side : t.split('_')[0]; }
  // The price a distance is measured from: a pending order's own entry (its limit price when it has two), else the
  // quote of this moment on the side the order would fill. Not known: null, and nothing is worked out from it.
  function ticketEntry() {
    var t = ticketType(), x;
    if (t !== 'MARKET') x = parseNum($(/STOP_LIMIT/.test(t) ? 'tk-stl' : 'tk-price').value);
    else { var q = quote($('tk-sym').value); x = q ? (TK.side === 'BUY' ? q.ask : q.bid) : null; }
    return isNum(x) && x > 0 ? x : null;
  }
  // src: the field just changed ('tk-sld', 'tk-tpd', 'tk-sl', 'tk-tp'), or null when the entry or the side changed.
  // A level typed as a distance is worked out again from the new entry or side; a level typed as a price keeps its
  // price and only its distance box is rewritten. Then the two sentences of the ticket: far levels, another symbol.
  function ticketLevels(src) {
    var e = ticketEntry(), side = ticketSide(), dg = digitsOf($('tk-sym').value);
    Object.keys(TK_D).forEach(function (did) {
      var pid = TK_D[did], kind = pid === 'tk-sl' ? 'sl' : 'tp', dbox = $(did), pbox = $(pid);
      if (src === pid) TK.dist[did] = false;
      if (src === did) TK.dist[did] = dbox.value.trim() !== '';
      if (TK.dist[did]) {
        var d = parseNum(dbox.value), p = levelAt(side, kind, e, d, dg);
        dbox.classList.toggle('bad', !(isNum(d) && d > 0)); pbox.value = p == null ? '' : p.toFixed(dg);
      } else {
        var pv = parseNum(pbox.value); dbox.classList.remove('bad');
        if (src === did) pbox.value = '';                               // the distance was emptied: the price it gave goes with it
        else dbox.value = isNum(pv) && pv > 0 && e != null && pv !== e ? Math.abs(pv - e).toFixed(dg) : '';
      }
    });
    var far = [], f = $('tk-far'), o = $('tk-other');
    [['tk-sl', 'Stop Loss'], ['tk-tp', 'Take Profit']].forEach(function (x) {
      var v = parseNum($(x[0]).value);
      if (levelFar(e, v)) far.push(x[1] + ' ' + fPrice(v, dg) + ' is ' + (Math.abs(v - e) / e * 100).toFixed(1) + '% away from the entry ' + fPrice(e, dg));
    });
    setText(f, far.length ? far.join(' · ') + '. These fields are PRICES of ' + $('tk-sym').value + '. For a distance, use the box beside the price.' : ''); f.classList.toggle('hide', !far.length);
    var other = TK.open && CH.sym && $('tk-sym').value && $('tk-sym').value !== CH.sym;
    setText(o, other ? 'This ticket is for ' + $('tk-sym').value + '. The chart shows ' + CH.sym + ': its prices are not this ticket\u2019s.' : ''); o.classList.toggle('hide', !other);
  }
  function ticketType() { return $('tk-type').value; }
  function ticketLayout() {
    var type = ticketType(), mk = type === 'MARKET', sl2 = /STOP_LIMIT/.test(type);
    $('tk-side').classList.toggle('hide', !mk); $('tk-f-price').classList.toggle('hide', mk); $('tk-f-stl').classList.toggle('hide', !sl2);
    $('tk-f-exp').classList.toggle('hide', mk); $('tk-f-dev').classList.toggle('hide', !mk);
    $('tk-expmin').classList.toggle('hide', $('tk-exp').value !== 'c');
    $('tk-f-vol').classList.toggle('hide', TK.vmode !== 'vol'); $('tk-f-risk').classList.toggle('hide', TK.vmode !== 'risk');
    setText($('tk-l-price'), sl2 ? 'Stop price (trigger)' : 'Entry price');
    document.querySelectorAll('#tk-side button').forEach(function (b) { var on = b.dataset.side === TK.side; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    document.querySelectorAll('#tk-vmode button').forEach(function (b) { var on = b.dataset.m === TK.vmode; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    if (TK.armed && TK.armed.closest('.hide')) ticketDisarm();
  }
  function readField(id, name, need, bad) {
    var inp = $(id), v = parseNum(inp.value), wrong = v !== v || (v != null && v < 0);
    inp.classList.toggle('bad', wrong || (need && v == null && inp.value.trim() !== ''));
    if (wrong) bad.push(name + ' is not a number'); else if (need && v == null) bad.push(name + ' is needed');
    return wrong ? null : v;
  }
  function ticketBody() {
    var type = ticketType(), mk = type === 'MARKET', bad = [], sym = $('tk-sym').value;
    if (!sym) bad.push('choose a symbol');
    var vol = TK.vmode === 'vol' ? readField('tk-vol', 'Volume', true, bad) : null, rp = TK.vmode === 'risk' ? readField('tk-risk', 'Risk %', true, bad) : null;
    var price = mk ? null : readField('tk-price', 'Entry price', true, bad), stl = /STOP_LIMIT/.test(type) ? readField('tk-stl', 'Stop-limit price', true, bad) : null;
    var sl = readField('tk-sl', 'Stop Loss', false, bad), tp = readField('tk-tp', 'Take Profit', false, bad), exp = null, ev = $('tk-exp').value;
    if (!mk) exp = ev === '' ? null : ev === 'c' ? readField('tk-expmin', 'Expiration minutes', true, bad) : Number(ev);
    var dev = mk ? readField('tk-dev', 'Deviation', false, bad) : null;
    if (bad.length) return {error: bad.join(' · ')};
    return {account: A.id, client_id: null, kind: mk ? 'open' : 'pending', symbol: sym, side: mk ? TK.side : type.split('_')[0], order_type: type, volume: vol, risk_pct: rp,
            price: price, stoplimit: stl, sl: sl, tp: tp, expire_minutes: exp == null ? null : Math.round(exp), ticket: null, deviation: dev == null ? null : Math.round(dev)};
  }
  function ticketSentence(b, calc) {
    var d = digitsOf(b.symbol), v = b.volume != null ? b.volume : (calc && isNum(calc.volume) ? calc.volume : null);
    var vs = v == null ? '(volume not known yet)' : fVol(v), tail = b.volume == null && b.risk_pct != null ? ' (sized from ' + b.risk_pct + '% risk)' : '';
    if (b.kind === 'open') return b.side + ' ' + vs + ' ' + b.symbol + ' at market' + tail;
    return 'Place ' + b.order_type.replace(/_/g, ' ') + ' ' + vs + ' ' + b.symbol + ' at ' + fPrice(b.price, d) + (b.stoplimit != null ? ', limit ' + fPrice(b.stoplimit, d) : '') + tail;
  }
  // What the open ticket would draw on the chart (only when it is about the chart's own symbol).
  function ticketPreview() {
    if (!TK.open || $('tk-sym').value !== CH.sym || !CH.sym) return null;
    var type = ticketType(), mk = type === 'MARKET', q = quote(CH.sym), side = mk ? TK.side : type.split('_')[0], v = function (id) { var x = parseNum($(id).value); return isNum(x) && x > 0 ? x : null; };
    return {entry: mk ? (q ? (side === 'BUY' ? q.ask : q.bid) : null) : v('tk-price'), stoplimit: /STOP_LIMIT/.test(type) ? v('tk-stl') : null, sl: v('tk-sl'), tp: v('tk-tp'), label: mk ? side + ' at market' : type.replace(/_/g, ' ')};
  }
  function ticketSymbols(keep) {
    var sel = $('tk-sym'), list = ((ST && ST.watch) || []).slice(), cur = keep || sel.value || CH.sym;
    if (cur && list.indexOf(cur) < 0) list.unshift(cur);
    var sig = list.join(',');
    if (sel._sig !== sig) { sel._sig = sig; sel.textContent = ''; list.forEach(function (s) { var op = el('option', null, s); op.value = s; sel.appendChild(op); }); }
    if (cur) sel.value = cur;
  }
  function ticketOpen(o) {
    o = o || {}; var sym = o.symbol || CH.sym || ((ST && ST.watch) || [])[0] || '';
    if (!TK.open) TK.back = document.activeElement;
    TK.open = true; $('ticket').classList.remove('hide'); popsClose();
    ticketSymbols(sym); $('tk-type').value = o.type || 'MARKET'; if (o.side) TK.side = o.side;
    ticketWipe();
    ticketDefaults(false); ticketDisarm(); ticketLayout(); TK.flow.reset(); ticketOnState(); ticketLevels(null); TK.flow.changed(); tradeLines();
    if (wide.matches) { try { $(TK.vmode === 'vol' ? 'tk-vol' : 'tk-risk').focus(); } catch (e) {} }
  }
  // Defaults come from the broker's own rules and the account's risk settings; a number this page does not know stays empty.
  function ticketDefaults(symbolChanged) {
    var sp = spec($('tk-sym').value), rk = (ST && ST.risk) || {};
    if (symbolChanged || $('tk-vol').value.trim() === '') $('tk-vol').value = sp && isNum(sp.volume_min) ? fVol(sp.volume_min) : '';
    if ($('tk-risk').value.trim() === '') $('tk-risk').value = isNum(rk.risk_pct_default) ? String(rk.risk_pct_default) : '';
    if ($('tk-dev').value.trim() === '') $('tk-dev').value = isNum(rk.max_deviation_points) ? String(rk.max_deviation_points) : '';
  }
  function ticketClose(force) {
    if (!TK.open) return;
    if (!force && TK.flow.sending) return;
    TK.open = false; $('ticket').classList.add('hide'); ticketDisarm(); tradeLines();
    try { if (TK.back && TK.back.focus) TK.back.focus(); } catch (e) {}
  }
  function ticketStep(dir) {
    var sp = spec($('tk-sym').value), step = sp && isNum(sp.volume_step) && sp.volume_step > 0 ? sp.volume_step : null, min = sp && isNum(sp.volume_min) ? sp.volume_min : null, max = sp && isNum(sp.volume_max) ? sp.volume_max : null;
    if (step == null) return;                                           // the broker's step is not known: nothing is guessed
    var v = parseNum($('tk-vol').value); if (!isNum(v)) v = min != null ? min - step * dir : 0;
    v = Math.round((v + dir * step) / step) * step; if (min != null) v = Math.max(min, v); if (max != null) v = Math.min(max, v);
    $('tk-vol').value = fVol(+v.toFixed(6)); TK.flow.changed();
  }
  function ticketInit() {
    TK.flow = makeFlow({calcEl: $('tk-calc'), reasonsEl: $('tk-reasons'), statusEl: $('tk-status'), submitEl: $('tk-submit'), whyEl: $('tk-why'), body: ticketBody, sentence: ticketSentence, newExposure: true,
                        tone: function (b) { return b.side === 'BUY' ? 'buy' : 'sell'; }});
    FLOWS.push(TK.flow);
    $('tk-submit').addEventListener('click', function () { TK.flow.submit(); });
    $('tk-close').addEventListener('click', function () { ticketClose(); });
    ['tk-vol', 'tk-risk', 'tk-price', 'tk-stl', 'tk-sl', 'tk-tp', 'tk-sld', 'tk-tpd', 'tk-expmin', 'tk-dev'].forEach(function (id) {
      $(id).addEventListener('input', function () { if (TK_D[id] || TK_PX.indexOf(id) >= 0) ticketLevels(TK_D[id] || id === 'tk-sl' || id === 'tk-tp' ? id : null); TK.flow.changed(); tradeLines(); });
      $(id).addEventListener('focus', function () {
        ticketDisarm();
        if (TK_PX.indexOf(id) >= 0 && wide.matches) { TK.armed = $(id); TK.armed.classList.add('armed'); setText($('tk-hint'), 'Now click the chart to set the ' + $(id).dataset.px + ' price (or type it).'); $('tk-hint').className = 'fine amber'; }
      });
    });
    $('tk-type').addEventListener('change', function () { ticketLayout(); ticketLevels(null); TK.flow.changed(); tradeLines(); });
    $('tk-exp').addEventListener('change', function () { ticketLayout(); TK.flow.changed(); });
    // 5.314: one symbol on the page. Choosing a symbol in the ticket takes the chart to it too.
    $('tk-sym').addEventListener('change', function () { ticketWipe(); ticketDefaults(true); ticketOnState(); if ($('tk-sym').value && $('tk-sym').value !== CH.sym) setSymbol($('tk-sym').value); ticketLevels(null); TK.flow.changed(); tradeLines(); });
    document.querySelectorAll('#tk-side button').forEach(function (b) { b.addEventListener('click', function () { TK.side = b.dataset.side; ticketLayout(); ticketLevels(null); TK.flow.changed(); tradeLines(); }); });
    document.querySelectorAll('#tk-vmode button').forEach(function (b) { b.addEventListener('click', function () { TK.vmode = b.dataset.m; ticketDefaults(false); ticketLayout(); TK.flow.changed(); }); });
    $('tk-vdn').addEventListener('click', function () { ticketStep(-1); }); $('tk-vup').addEventListener('click', function () { ticketStep(1); });
    ticketLayout();
  }
  function ticketOnState() {
    if (!TK.open) return;
    ticketSymbols(); ticketDefaults(false);
    var sym = $('tk-sym').value, q = quote(sym), d = digitsOf(sym), max = ST && ST.risk && ST.risk.max_quote_age_s;
    setText($('tk-bid'), q ? fPrice(q.bid, d) : '—'); setText($('tk-ask'), q ? fPrice(q.ask, d) : '—');
    var old = q && isNum(q.age_s) && isNum(max) && q.age_s > max;
    setText($('tk-spread'), !q ? 'no quote' : (isNum(q.spread_points) ? fInt(q.spread_points) + ' pts' : '— pts') + ' · ' + (isNum(q.age_s) ? (old ? 'stale ' : '') + fAge(q.age_s) : 'age —'));
    $('tk-spread').className = 'fine' + (old ? ' amber' : '');
    // prices move: while the ticket is open and nothing is being typed or sent, the calculation is read again every 5 s
    if (TK.flow.idle() && now() - TK.flow.prevAt > 5000 && !document.hidden) TK.flow.preview();
  }

  // ── row dialogs: modify SL/TP, close, partial close, cancel, change a pending order ─────────────────────────
  function posBy(ticket) { var l = (ST && ST.positions) || []; for (var i = 0; i < l.length; i++) if (l[i].ticket === ticket) return l[i]; return null; }
  function ordBy(ticket) { var l = (ST && ST.orders) || []; for (var i = 0; i < l.length; i++) if (l[i].ticket === ticket) return l[i]; return null; }
  function field(parent, label, value, ph) {
    var f = el('label', 'f'), inp = el('input'); inp.type = 'text'; inp.inputMode = 'decimal'; inp.autocomplete = 'off'; inp.value = value == null ? '' : value; if (ph) inp.placeholder = ph;
    f.appendChild(el('span', null, label)); f.appendChild(inp); parent.appendChild(f); return inp;
  }
  function rd(inp, name, need, bad) {
    var v = parseNum(inp.value), wrong = v !== v || (v != null && v < 0); inp.classList.toggle('bad', wrong);
    if (wrong) bad.push(name + ' is not a number'); else if (need && v == null) bad.push(name + ' is needed');
    return wrong ? null : v;
  }
  // o: {title, summary() → text, build(body, changed) , body(bad) → fields of the order, sentence, rows, tone}
  function actionDialog(o) {
    var d = dlgOpen(o.title), sum = el('p', 'num'), why = el('div', 'msg warn hide'), calc = el('div', 'calc'), reasons = el('ul', 'reasons'), status = el('div', 'status hide');
    status.setAttribute('role', 'status'); status.setAttribute('aria-live', 'polite');
    d.body.appendChild(sum); d.body.appendChild(why);
    var f = null, changed = function () { if (f) f.changed(); };
    if (o.build) o.build(d.body, changed);
    d.body.appendChild(calc); d.body.appendChild(reasons); d.body.appendChild(status);
    var submit = btn('—', 'submit', function () { f.submit(); }), close = btn('Close', null, function () { dlgClose(); });
    d.foot.appendChild(close); d.foot.appendChild(submit);
    f = makeFlow({calcEl: calc, reasonsEl: reasons, statusEl: status, submitEl: submit, whyEl: why, newExposure: false, rows: o.rows, tone: o.tone, sentence: o.sentence,
      body: function () { var bad = [], b = o.body(bad); if (!b) return {error: 'it is no longer in the broker\'s list'}; if (bad.length) return {error: bad.join(' · ')};
        return Object.assign({account: A.id, client_id: null, kind: null, symbol: null, side: null, order_type: null, volume: null, risk_pct: null, price: null, stoplimit: null, sl: null, tp: null, expire_minutes: null, ticket: null, deviation: null}, b); }});
    var base = f.onState; f.onState = function () { setText(sum, o.summary()); base(); };
    FLOWS.push(f); d.lock = function () { return f.sending; };
    d.onClose = function () { f.dead = true; clearTimeout(f.timer); var i = FLOWS.indexOf(f); if (i >= 0) FLOWS.splice(i, 1); };
    setText(sum, o.summary()); f.changed();
    var first = d.body.querySelector('input'); (first || close).focus(); if (first) first.select();
    return d;
  }
  function posLine(p) {
    if (!p) return 'This position is no longer in the broker\'s list.';
    var d = digitsOf(p.symbol);
    return p.type + ' ' + fVol(p.volume) + ' ' + p.symbol + '  #' + p.ticket + ' · opened at ' + fPrice(p.price_open, d) + ' · now ' + fPrice(p.price_current, d) + ' · P/L ' + fSigned(p.profit) + ' ' + ccy();
  }
  function ordLine(o) {
    if (!o) return 'This order is no longer in the broker\'s list.';
    var d = digitsOf(o.symbol);
    return String(o.type || '').replace(/_/g, ' ') + ' ' + fVol(o.volume_current != null ? o.volume_current : o.volume_initial) + ' ' + o.symbol + '  #' + o.ticket + ' · at ' + fPrice(o.price_open, d) + ' · market now ' + fPrice(o.price_current, d);
  }
  function lvWords(v, d) { return v == null ? 'none' : fPrice(v, d); }
  function dlgModify(ticket) {
    var p0 = posBy(ticket); if (!p0) return; var d = digitsOf(p0.symbol), sl, tp;
    actionDialog({title: 'Modify SL / TP', rows: ['sl_distance', 'risk', 'reward', 'rr'], summary: function () { return posLine(posBy(ticket)); },
      build: function (body, ch) { sl = field(body, 'Stop Loss', lvl(p0.sl) == null ? '' : fPrice(p0.sl, d), 'none'); tp = field(body, 'Take Profit', lvl(p0.tp) == null ? '' : fPrice(p0.tp, d), 'none'); sl.addEventListener('input', ch); tp.addEventListener('input', ch);
        body.appendChild(el('div', 'fine', 'An empty field means none: the stop or target is taken off the position.')); },
      body: function (bad) { var p = posBy(ticket); if (!p) return null; return {kind: 'modify', symbol: p.symbol, side: p.type, ticket: ticket, sl: rd(sl, 'Stop Loss', false, bad), tp: rd(tp, 'Take Profit', false, bad)}; },
      sentence: function (b) { return 'Set SL ' + lvWords(b.sl, d) + ' · TP ' + lvWords(b.tp, d) + ' on ' + b.symbol + ' #' + ticket; }});
  }
  function dlgClosePos(ticket, partial) {
    var p0 = posBy(ticket); if (!p0) return; var vol = null, sp = spec(p0.symbol);
    actionDialog({title: partial ? 'Partial close' : 'Close position', rows: ['volume', 'spread', 'quote_age'], tone: function () { return 'sell'; }, summary: function () { return posLine(posBy(ticket)); },
      build: function (body, ch) {
        if (!partial) { body.appendChild(el('p', null, 'This closes ALL of the position at the market price.')); return; }
        var half = sp && isNum(sp.volume_step) && sp.volume_step > 0 ? Math.floor(p0.volume / 2 / sp.volume_step + 1e-9) * sp.volume_step : null;
        vol = field(body, 'Volume to close', half && (!isNum(sp.volume_min) || half >= sp.volume_min) ? fVol(+half.toFixed(6)) : '', 'lots'); vol.addEventListener('input', ch);
        body.appendChild(el('div', 'fine', 'The rest of the position stays open with its stop and target.'));
      },
      body: function (bad) { var p = posBy(ticket); if (!p) return null; var v = null;
        if (partial) { v = rd(vol, 'Volume', true, bad); if (isNum(v) && v >= p.volume) bad.push('for a partial close the volume must be less than ' + fVol(p.volume)); if (isNum(v) && v <= 0) bad.push('Volume must be above 0'); }
        return {kind: 'close', symbol: p.symbol, side: p.type, ticket: ticket, volume: partial ? v : null}; },
      sentence: function (b) { var p = posBy(ticket); return b.volume == null ? 'Close ' + (p ? fVol(p.volume) + ' ' : '') + b.symbol + ' #' + ticket + ' at market' : 'Close ' + fVol(b.volume) + (p ? ' of ' + fVol(p.volume) : '') + ' ' + b.symbol + ' #' + ticket + ' at market'; }});
  }
  function dlgCancel(ticket) {
    var o0 = ordBy(ticket); if (!o0) return;
    actionDialog({title: 'Cancel pending order', rows: [], tone: function () { return 'sell'; }, summary: function () { return ordLine(ordBy(ticket)); },
      build: function (body) { body.appendChild(el('p', null, 'This removes the pending order at the broker. It touches no open position.')); },
      body: function () { var o = ordBy(ticket); if (!o) return null; return {kind: 'cancel', symbol: o.symbol, side: String(o.type || '').split('_')[0], order_type: o.type, ticket: ticket}; },
      sentence: function (b) { return 'Cancel ' + String(b.order_type || '').replace(/_/g, ' ') + ' ' + b.symbol + ' #' + ticket; }});
  }
  function dlgModifyOrder(ticket) {
    var o0 = ordBy(ticket); if (!o0) return; var d = digitsOf(o0.symbol), two = /STOP_LIMIT/.test(o0.type || ''), price, stl = null, sl, tp, exp, expmin;
    // The order's own expiry is a server time; a change is sent as minutes from now. An order that expires is offered its remaining minutes.
    var left = isNum(o0.time_expiration) && o0.time_expiration > 0 && ST && isNum(ST.server_now) ? Math.max(1, Math.ceil((o0.time_expiration - ST.server_now) / 60)) : null;
    actionDialog({title: 'Modify pending order', rows: ['entry', 'sl_distance', 'risk', 'reward', 'rr'], summary: function () { return ordLine(ordBy(ticket)); },
      build: function (body, ch) {
        price = field(body, two ? 'Stop price (trigger)' : 'Entry price', fPrice(o0.price_open, d)); if (two) stl = field(body, 'Stop-limit price', lvl(o0.price_stoplimit) == null ? '' : fPrice(o0.price_stoplimit, d));
        sl = field(body, 'Stop Loss', lvl(o0.sl) == null ? '' : fPrice(o0.sl, d), 'none'); tp = field(body, 'Take Profit', lvl(o0.tp) == null ? '' : fPrice(o0.tp, d), 'none');
        var f = el('div', 'f'), row = el('div', 'row'); exp = el('select'); expmin = el('input'); expmin.type = 'text'; expmin.inputMode = 'numeric'; expmin.placeholder = 'minutes'; expmin.style.maxWidth = '78px';
        [['', 'Good till cancelled'], ['60', '60 min'], ['240', '240 min'], ['1440', '1440 min'], ['c', 'Custom minutes']].forEach(function (x) { var op = el('option', null, x[1]); op.value = x[0]; exp.appendChild(op); });
        if (left != null) { exp.value = 'c'; expmin.value = left; } expmin.classList.toggle('hide', exp.value !== 'c');
        f.appendChild(el('span', null, 'Expiration')); row.appendChild(exp); row.appendChild(expmin); f.appendChild(row); body.appendChild(f);
        if (left != null) body.appendChild(el('div', 'fine', 'This order expires at ' + fSrv(o0.time_expiration) + ' server time: about ' + left + ' min from the newest quote. The minutes are counted again from the moment the change is sent.'));
        [price, stl, sl, tp, expmin].forEach(function (i) { if (i) i.addEventListener('input', ch); });
        exp.addEventListener('change', function () { expmin.classList.toggle('hide', exp.value !== 'c'); ch(); });
      },
      body: function (bad) { var o = ordBy(ticket); if (!o) return null; var ev = exp.value, em = ev === '' ? null : ev === 'c' ? rd(expmin, 'Expiration minutes', true, bad) : Number(ev);
        return {kind: 'modify_order', symbol: o.symbol, side: String(o.type || '').split('_')[0], order_type: o.type, ticket: ticket, volume: null, price: rd(price, 'Price', true, bad), stoplimit: two ? rd(stl, 'Stop-limit price', true, bad) : null,
                sl: rd(sl, 'Stop Loss', false, bad), tp: rd(tp, 'Take Profit', false, bad), expire_minutes: em == null ? null : Math.round(em)}; },
      sentence: function (b) { return 'Change order #' + ticket + ': price ' + fPrice(b.price, d) + (b.stoplimit != null ? ', limit ' + fPrice(b.stoplimit, d) : '') + ' · SL ' + lvWords(b.sl, d) + ' · TP ' + lvWords(b.tp, d) + ' · ' + (b.expire_minutes == null ? 'good till cancelled' : 'expires in ' + b.expire_minutes + ' min'); }});
  }

  // ── the two doors that act on many orders. Each needs its exact phrase typed, every time ────────────────────
  function bulkDialog(action) {
    var close = action === 'close_all_positions', phrase = close ? 'CLOSE ALL' : 'CANCEL ALL', n = ((ST && (close ? ST.positions : ST.orders)) || []).length;
    var d = dlgOpen(close ? 'Close all positions' : 'Cancel all pending orders'), cid = null, sending = false, cmds = null, note = '';
    d.body.appendChild(el('p', null, close ? 'This sends one close order, at market, for EVERY open position of this account (' + n + ' now).' : 'This asks the broker to remove EVERY pending order of this account (' + n + ' now). It touches no open position.'));
    d.body.appendChild(el('p', 'dim', 'Each one is its own order: some may be confirmed and others refused. Nothing is done until the broker says so.'));
    var why = el('div', 'msg warn hide'), f = el('label', 'f'), inp = el('input'), err = el('div', 'msg err hide'), list = el('div');
    inp.type = 'text'; inp.autocomplete = 'off'; inp.autocapitalize = 'characters'; inp.spellcheck = false; inp.style.textAlign = 'left'; inp.setAttribute('aria-label', 'type ' + phrase);
    f.appendChild(el('span', null, 'Type ' + phrase)); f.appendChild(inp); d.body.appendChild(why); d.body.appendChild(f); d.body.appendChild(err); d.body.appendChild(list);
    var go = btn(phrase, 'submit sell', function () {
      if (sending || inp.value !== phrase || whyNot(false)) return;
      cid = cid || uuid(); sending = true; err.classList.add('hide'); paint();
      postJSON(P + '/bulk', {account: A.id, client_id: cid, action: action, confirm: inp.value}).then(function (r) {
        sending = false;
        if (!r || r.ok === false) { cid = null; err.textContent = (r && r.error) || 'The server refused and gave no reason.'; err.classList.remove('hide'); }
        else { cmds = r.commands || []; note = cmds.length + ' order' + (cmds.length === 1 ? '' : 's') + ' stored. None is done until its line reads CONFIRMED.'; }
        paint();
      }).catch(function (e) { sending = false; err.textContent = 'No answer from the server (' + String(e.message || e) + '). It is NOT KNOWN whether the orders were stored. Pressing again sends the same request id, so nothing can be doubled.'; err.classList.remove('hide'); paint(); });
    });
    d.foot.appendChild(btn('Close', null, function () { dlgClose(); })); d.foot.appendChild(go);
    function paint() {
      var w = whyNot(false); why.classList.toggle('hide', !w); setText(why, w ? 'Cannot be sent now: ' + w : '');
      go.disabled = sending || !!cmds || inp.value !== phrase || !!w; inp.disabled = sending || !!cmds;
      setText(go, sending ? 'Sending…' : cmds ? 'Sent to the platform' : phrase + (close ? ' positions' : ' pending orders'));
      if (cmds) {
        list.textContent = ''; list.appendChild(el('p', null, note));
        cmds.forEach(function (c0) { var c = findCmd(c0) || c0, r = el('div', 'opt'), w2 = cmdWords(c); r.appendChild(el('span', 'bdg ' + c.status, c.status)); r.appendChild(el('span', null, (c.symbol || '') + ' #' + (c.ticket != null ? c.ticket : '—'))); r.appendChild(el('span', 'fine', w2.head)); list.appendChild(r); });
        if (!cmds.length) list.appendChild(el('p', 'dim', 'There was nothing to act on.'));
      }
    }
    inp.addEventListener('input', paint);
    var flow = {onState: paint}; FLOWS.push(flow);
    d.lock = function () { return sending; }; d.onClose = function () { var i = FLOWS.indexOf(flow); if (i >= 0) FLOWS.splice(i, 1); };
    paint(); inp.focus();
  }
{% endraw %}
