{% raw %}
  // ── TESTER (v5.301): the FINISHED history test for the pair and timeframe on the chart ──────────────────────────────────
  // "A strategy tester on the screen", the way the Quant Lab Law allows it: this tab SHOWS the research that was already run
  // (GET /terminal/research reads one file made from the reports). It runs nothing, has no parameter to turn, and never
  // touches the bars of this chart — those lie inside or after the final holdout, which is NOT read. Rows come in the plan's
  // order of studies, never by result. SPOT and PERP are two tables. What was not tested says NOT TESTED and what could not
  // be read says NOT READ; an old table is never left on the screen. The tab is not remembered between visits.
  var tester = {on: false, key: '', ok: false};
  var TESTER_CHIP = {'ROBUST': ' live', 'NOT WORTH THE COST': ' warn', 'NOT ROBUST': ' bad', 'CANNOT SEPARATE': ''};
  function testerShow() {                        // called at the end of markControls(): the four panels of the side, one shown
    var on = tester.on;
    $('cht-tester-btn').classList.toggle('on', on);
    $('cht-stab-tester').classList.toggle('hide', !on);
    document.querySelectorAll('#cht-stabs [data-stab]').forEach(function (b) { b.classList.toggle('on', !on && b.dataset.stab === state.stab); });
    ['plans', 'details', 'perf'].forEach(function (k) { $('cht-stab-' + k).classList.toggle('hide', on || k !== state.stab); });
    if (on) loadResearch();
  }
  function tR(v) { return v === null || v === undefined ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(3); }
  function tTri(t) { return !t ? '—' : tR(t[0]) + ' (' + tR(t[1]) + ' … ' + tR(t[2]) + ')'; }
  function tCell(t, title) {                      // the mean, and under it its 95 % interval: a narrow panel still shows both
    var n = el('td', tSide(t), t ? tR(t[0]) : '—'), iv = el('div', 't-dim', t ? tR(t[1]) + ' … ' + tR(t[2]) : '');
    iv.style.cssText = 'font-size:9.5px;line-height:1.2'; n.appendChild(iv); if (title) n.title = title;
    return n;
  }
  function tSide(t) { return !t ? 't-dim' : t[1] > 0 ? 't-up' : t[2] < 0 ? 't-down' : 't-dim'; }     // coloured only when the whole interval is on one side of zero
  function tCounts(c) { return Object.keys(TESTER_CHIP).map(function (k) { return (c[k] || 0) + ' ' + k; }).join(' · '); }     // the four words in one fixed order
  function tTable(rows, meta, pooled) {
    var box = el('div'), tbl = el('table', 't-tbl'), tr = el('tr');
    box.style.cssText = 'overflow-x:auto;max-width:100%;margin-top:4px';
    [['Study', 'in the order of the plan — never sorted by a result'], ['Verdict', 'the report\'s own word, from VALIDATE only — PROVISIONAL'], ['n', 'resolved trades on VALIDATE (2023-09 to 2025-08)'],
     ['Net R', 'mean result per trade AFTER cost; under it its 95 % interval'], ['Gross R', 'mean result per trade BEFORE any cost; under it its 95 % interval'],
     ['Cost R', 'mean cost per trade at the assumed fees, spread and slippage'], ['Real − random', 'net result minus the net result of random entries with the same stop and target; under it its 95 % interval'],
     [pooled ? 'Pairs +' : 'Best of', pooled ? 'pairs whose own net mean is above zero, of the pairs pooled' : 'how many variants the declared family had: the one shown was chosen on TRAIN (selection bias: best of N)']]
      .forEach(function (h) { var th = el('th', null, h[0]); th.title = h[1]; tr.appendChild(th); });
    tbl.appendChild(tr);
    rows.forEach(function (x) {
      var row = el('tr'), name = td(x.label), cell;
      name.style.whiteSpace = 'normal'; name.style.minWidth = '84px';
      name.title = 'plan ' + x.plan + ' · ' + x.study + (x.version ? ' · version ' + x.version : '');
      row.appendChild(name);
      if (x.tested === false) { cell = td(x.note, 't-dim'); cell.colSpan = 7; cell.style.textAlign = 'left'; cell.style.whiteSpace = 'normal'; row.appendChild(cell); tbl.appendChild(row); return; }
      cell = el('td'); var chip = el('span', 't-chip' + (TESTER_CHIP[x.verdict] || ''), x.verdict + (x.thin ? ' · thin' : '')); chip.title = x.why || ''; cell.appendChild(chip); row.appendChild(cell);
      row.appendChild(td(String(x.n), x.n < 20 ? 'text-amber-400' : null, x.evidence + (x.n_weeks ? ' · ' + x.n_weeks + ' weeks' : '') + (x.n_ambiguous ? ' · ' + x.n_ambiguous + ' ambiguous trades left out (net if each were a stop: ' + tR(x.net_if_ambiguous_stop) + ')' : '')));
      row.appendChild(tCell(x.net, 'at twice the cost: ' + tTri(x.net2)));
      row.appendChild(tCell(x.gross));
      row.appendChild(td(x.cost_r === null || x.cost_r === undefined ? '—' : x.cost_r.toFixed(3), null, x.funding_r !== undefined && x.funding_r !== null ? 'funding per trade ' + tR(x.funding_r) + ' R, inside the net result' : ''));
      row.appendChild(tCell(x.diff, 'before cost: ' + tTri(x.diff_gross)));
      if (pooled) row.appendChild(td(x.assets_net_positive + ' / ' + x.n_assets, null, x.candidate_for_holdout ? 'candidate for the one-time holdout read' : 'no candidate for the holdout read'));
      else {
        var how = (meta.picked || {})[x.picked] || x.picked || '', look = x.lookahead || {};
        row.appendChild(td(String(x.best_of), null, (x.param ? x.param + ' = ' + x.variant + ' of ' + (x.variants || []).join(' / ') + ' · ' : '') + how + (x.train_t !== null && x.train_t !== undefined ? ' (TRAIN t = ' + x.train_t.toFixed(2) + ', n ' + x.train_n + ')' : '') +
          (look.plans ? ' · look-ahead check: ' + look.plans[0] + ' plans compared, ' + look.plans[1] + ' differ' : '')));
      }
      tbl.appendChild(row);
    });
    box.appendChild(tbl);
    return box;
  }
  function renderResearch(host, d) {
    clear(host);
    var head = el('div', null), m = d.meta, c = d.counts;
    head.appendChild(el('span', null, (d.symbol || '—') + ' · ' + d.tf)); head.firstChild.style.cssText = 'font-weight:600;color:#fff';
    head.appendChild(el('span', 't-chip warn', 'PROVISIONAL')); head.lastChild.style.marginLeft = '8px';
    head.appendChild(el('span', 't-chip', 'RESEARCH — NON-EXECUTABLE')); head.lastChild.style.marginLeft = '4px';
    host.appendChild(head);
    host.appendChild(el('div', 't-note', d.note)); host.lastChild.style.margin = '4px 0 6px';
    if (d.error) { host.appendChild(el('div', 'text-amber-400', d.error)); host.lastChild.style.margin = '6px 0'; }
    if (!m) return;                                                    // the summary itself could not be read: the line above says so, and nothing else is shown
    if (d.markets) ['SPOT', 'PERP'].forEach(function (k) {
      var mk = d.markets[k], card = el('div', 't-card'), fee = ((m.costs || {})[d.set] || {})[k];
      card.appendChild(el('div', 't-h', k + ' · ' + d.symbol + ' · ' + d.research_tf + (d.set === 'P1c' ? ' · P1c (same frozen studies, nothing re-tuned)' : '')));
      if (!mk.tested) card.appendChild(el('div', 't-dim', mk.note));
      else {
        card.appendChild(el('div', 't-small t-dim', tCounts(mk.counts)));
        card.appendChild(tTable(mk.rows, m, false));
        if (fee) card.appendChild(el('div', 't-note', 'Assumed cost: fee ' + fee.maker_fee_bps + ' / ' + fee.taker_fee_bps + ' bps maker / taker, slippage ' + fee.slippage_bps_round_trip + ' bps a round trip, spread ' + ((fee.spread_bps || {})[d.symbol]) + ' bps. ' + (m.costs_note || '')));
      }
      host.appendChild(card);
    });
    var p = d.pooled, pc = el('div', 't-card');
    pc.appendChild(el('div', 't-h', p.pairs.length + ' other ' + p.market + ' pairs, pooled (P1c)' + (d.research_tf ? ' · ' + d.research_tf : '')));
    pc.firstChild.title = p.pairs.join(', ') + ' · intervals by ' + p.cluster;
    if (p.rows.length) { pc.appendChild(el('div', 't-small t-dim', 'the same frozen studies, nothing re-tuned; not this pair unless it is one of the ' + p.pairs.length)); pc.appendChild(tTable(p.rows, m, true)); }
    else pc.appendChild(el('div', 't-dim', p.note));
    host.appendChild(pc);
    var all = el('div', 't-card');
    all.appendChild(el('div', 't-h', 'The whole research'));
    all.appendChild(el('div', null, c.robust.P1 + c.robust.P1c + ' ROBUST of ' + c.combinations.P1 + ' + ' + c.combinations.P1c + ' combinations · ' + c.robust.pooled + ' ROBUST of ' + c.combinations.pooled + ' pooled cells'));
    all.appendChild(el('div', 't-small t-dim', 'SPOT (' + m.p1.pairs.length + ' pairs): ' + tCounts(c.P1.SPOT)));
    all.appendChild(el('div', 't-small t-dim', 'PERP (' + m.p1.pairs.length + ' pairs): ' + tCounts(c.P1.PERP)));
    all.appendChild(el('div', 't-small t-dim', 'P1c (' + m.p1c.pairs.length + ' pairs, ' + m.p1c.timeframes.join(' / ') + '): ' + tCounts(c.P1c.SPOT)));
    all.appendChild(el('div', 't-note', m.selection + '. ' + m.holdout + '. Candidates for the holdout read: ' + (m.p1c.candidates_for_holdout.length ? m.p1c.candidates_for_holdout.join(', ') : 'none') + '.'));
    all.appendChild(el('div', 't-note', 'Curve of R: ' + m.curve + '. Reports made to ' + hhmm(m.reports_newest_generated_utc) + '.'));
    host.appendChild(all);
  }
  function loadResearch() {
    if (!tester.on || !sideShown() || !state.symbol) return;
    var sym = state.symbol, tf = state.tf, key = sym + '|' + tf, host = $('cht-stab-tester');
    if (tester.key === key && tester.ok) return;                       // finished work: one reading per pair and timeframe
    if (tester.key !== key) { clear(host); host.appendChild(el('div', 't-dim', 'reading…')); }
    tester.key = key; tester.ok = false;
    fetch(PREFIX + '/terminal/research?symbol=' + encodeURIComponent(sym) + '&tf=' + encodeURIComponent(tf), {credentials: 'same-origin', headers: {'Accept': 'application/json'}, cache: 'no-store'})
      .then(function (r) { if (r.redirected || !r.ok || (r.headers.get('content-type') || '').indexOf('application/json') < 0) throw new Error(r.redirected ? 'signed out' : 'HTTP ' + r.status); return r.json(); })
      .then(function (d) { if (tester.key !== key) return; renderResearch(host, d); tester.ok = true; })
      .catch(function (e) { if (tester.key !== key) return; notRead(host, 'TESTER', e); });          // an old table is not left on the screen
  }
  $('cht-tester-btn').addEventListener('click', function () { tester.on = true; testerShow(); });
  document.querySelectorAll('#cht-stabs [data-stab]').forEach(function (b) { b.addEventListener('click', function () { tester.on = false; testerShow(); }); });
  $('cht-reset').addEventListener('click', function () { tester.on = false; testerShow(); });
{% endraw %}
