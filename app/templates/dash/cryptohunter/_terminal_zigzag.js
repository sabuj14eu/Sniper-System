{% raw %}
  // ── ZIGZAG STUDY, AS RECORDED (v5.301) ──────────────────────────────────────────────────────────────────
  // RESEARCH — NON-EXECUTABLE. Nothing here computes a pivot: the chart draws the rows the service STORED after each closed
  // 15m candle (GET /terminal/zigzag) — the line through the stored pivots, their HH / HL / LH / LL labels, the BOS / CHoCH
  // marks and the newest open PAPER plan. A stored pivot never changes; what was not recorded says NOT RECORDED with its
  // reason and nothing is drawn in its place. An answer that did not arrive takes the old drawing off the chart. The
  // choice lives in this browser only.
  var ZZ_UP = '#34d399', ZZ_DN = '#fb7185', ZZ_LINE = '#eab308', ZZ_BOS = '#38bdf8', ZZ_CHOCH = '#f59e0b', ZZ_OLD = '#7c8799';
  // 5.305: a plan is open for 15 hours at most, and the lines went with it. While NO plan is open, the newest ENDED plan stays on the
  // chart, grey, with how it ended, for this many hours after it became known (the answer's own clock, never the browser's).
  var ZZ_KEEP_H = 48;
  function zzDropLines(p) { (p.zzLines || []).forEach(function (l) { try { p.candle.removePriceLine(l); } catch (e) {} }); p.zzLines = []; }
  function zzDrop(p) { zzDropLines(p); p.zzData = null; p.zzErr = ''; }
  function zzPlan(d) { return (d && !d.error && d.plans_open && d.plans_open.length) ? d.plans_open[0] : null; }
  function zzLast(d) {
    if (!d || d.error || zzPlan(d) || !d.plans_recent || !d.plans_recent.length) return null;
    var pl = d.plans_recent[0], asOf = Date.parse(d.as_of) / 1000;
    return (pl.known_time && asOf === asOf && asOf - pl.known_time <= ZZ_KEEP_H * 3600) ? pl : null;
  }
  function zzEnd(pl) { return pl.exit_kind || pl.status; }
  function zzApply(p, d) {
    zzDropLines(p); p.zzData = d; p.zzErr = '';
    var old = zzLast(d), pl = zzPlan(d) || old;
    if (pl && p.bars.length) {
      var was = old ? 'ZZ ended ' + zzEnd(old) + ' · ' : '';
      [['entry', old ? was + old.direction + ' entry' : 'ZZ PAPER ' + pl.direction + ' LIMIT', '#e2e8f0'], ['sl', old ? was + 'SL' : 'ZZ SL', ZZ_DN], ['tp1', old ? was + 'TP1' : 'ZZ TP1', ZZ_UP],
        ['tp2', old ? was + 'TP2' : 'ZZ TP2', ZZ_UP]].forEach(function (k) {
        if (pl[k[0]] === null || pl[k[0]] === undefined) return;
        p.zzLines.push(p.candle.createPriceLine({price: pl[k[0]], color: old ? ZZ_OLD : k[2], lineWidth: 1, lineStyle: old ? 1 : 3, axisLabelVisible: true, title: k[1]}));
      });
    }
    p.zzDraw(); drawLegend(p);
  }
  function loadZz() {
    zzRender();
    if (!state.zz || !state.symbol) { panes.forEach(function (p) { zzDrop(p); p.zzDraw(); drawLegend(p); }); return; }
    panes.forEach(function (p) {
      var my = seq, sym = state.symbol;
      fetch(PREFIX + '/terminal/zigzag?symbol=' + encodeURIComponent(sym) + '&tf=' + encodeURIComponent(p.tf) + '&bars=' + state.bars,
        {credentials: 'same-origin', headers: {'Accept': 'application/json'}, cache: 'no-store'})
        .then(function (r) { if (r.redirected || !r.ok || (r.headers.get('content-type') || '').indexOf('application/json') < 0) throw new Error(r.redirected ? 'signed out' : 'HTTP ' + r.status); return r.json(); })
        .then(function (d) {
          if (my !== seq || panes.indexOf(p) < 0) return;
          zzApply(p, d);                                       // an answer that says NOT RECORDED is an answer: it is printed and nothing is drawn
        })
        .catch(function (e) {                                  // an old line or an old plan is not left on the chart
          if (my !== seq || panes.indexOf(p) < 0) return;
          zzDrop(p); p.zzErr = (e && e.message) || String(e); p.zzDraw(); drawLegend(p);
        });
    });
  }
  function zzStamp(iso) { return iso ? iso.slice(5, 16).replace('T', ' ') + 'Z' : '—'; }
  function zzR(x) { return (x === null || x === undefined) ? '—' : (x >= 0 ? '+' : '') + Number(x).toFixed(2) + ' R'; }
  function zzLegend(p, sb) {                   // short lines, the freshness and the verdict first: a narrow chart cuts a line at its end
    if (!state.zz) return;
    if (p.zzErr) { p.legend.appendChild(el('div', 'text-rose-400', 'ZIGZAG NOT READ (' + p.zzErr + ') — nothing of it is drawn')); return; }
    var d = p.zzData; if (!d) return;
    var head = el('div'), a = el('span', null, 'ZIGZAG ' + d.engine + '  '); a.style.color = ZZ_LINE; head.appendChild(a);
    if (d.error) { head.appendChild(el('span', 'text-amber-400', d.error)); p.legend.appendChild(head); return; }
    var st = d.state, w = d.window || {pivots: 0, on_line: 0, seeded: 0, breaks: 0}, rec = d.recorder || {};
    var fresh = rec.state === 'LIVE' && !st.behind && rec.status !== 'FAILED';
    head.appendChild(el('span', fresh ? 't-up' : 'text-rose-400', rec.status === 'FAILED' ? 'RECORDER FAILED at its last run (' + (rec.note || 'no reason stored') + ')' :
      rec.state !== 'LIVE' ? 'RECORDER ' + (rec.state || 'UNKNOWN') + ' — last run ' + (rec.age_min === null || rec.age_min === undefined ? 'never' : rec.age_min + ' min ago') + ' (limit ' + rec.limit_min + '): newer pivots may be missing' :
      st.behind ? 'BEHIND — the last bar read closed ' + st.behind_min + ' min ago: newer pivots may be missing' : 'recorder LIVE · ran ' + rec.age_min + ' min ago'));
    head.appendChild(el('span', 't-dim', '  ' + (st.test_data ? 'TEST DATA · ' : '') + 'STORED pivots, never repainted · read through ' + zzStamp(st.read_through)));
    head.title = d.notes.line + ' First run on this pair ' + zzStamp(st.first_run_at) + '; ' + st.note + '. Rule: ' + d.method + '.';
    p.legend.appendChild(head);
    var v = el('div');
    v.appendChild(el('span', 'text-amber-400', d.research.short + '  '));
    v.appendChild(el('span', 't-dim', d.label));
    v.title = d.research.text + ' — ' + d.research.scope;
    p.legend.appendChild(v);
    var n = el('div', 't-dim', w.pivots + ' pivots on this chart (' + w.seeded + ' seeded from history, ' + (w.pivots - w.seeded) + ' seen live) · ' + w.breaks + ' break' + (w.breaks === 1 ? '' : 's') +
      ' (BOS / CHoCH: a measurement, UNTESTED) · reversal ' + st.reversal_atr + ' × ATR');
    n.title = d.notes.structure;
    p.legend.appendChild(n);
    var c = d.counts, pl = zzPlan(d), row = el('div', 't-dim', 'PAPER plans: ' + c.resolved + ' with a result · ' + c.label + ' · mean net ' + zzR(c.mean_net_r) +
      (c.cost_unknown ? ' (' + c.cost_unknown + ' with cost UNKNOWN, not in the mean)' : '') + ' · open ' + c.open + ' · ambiguous ' + c.ambiguous + ' · not worth the cost ' + c.not_worth_the_cost);
    row.title = 'Since the first run, ' + zzStamp(st.first_run_at) + '. ' + c.note + ' ' + d.notes.life;
    p.legend.appendChild(row);
    if (pl) {
      var o = el('div', null, 'newest open PAPER plan: ' + pl.direction + ' LIMIT ' + fmt(pl.entry, p.digits) + '  SL ' + fmt(pl.sl, p.digits) + '  TP1 ' + fmt(pl.tp1, p.digits) + '  TP2 ' + fmt(pl.tp2, p.digits) + '  ' + pl.status +
        ' · cost ' + (pl.cost_kind === 'ESTIMATE' ? Number(pl.cost_r).toFixed(2) + ' R est.' : 'UNKNOWN') + ' · ends ' + zzStamp(pl.expires_at) + (d.plans_open.length > 1 ? ' · +' + (d.plans_open.length - 1) + ' more open, not drawn' : ''));
      o.style.color = '#d1d4dc'; o.title = pl.reason + ' ' + pl.research_verdict + ' ' + d.notes.life;
      p.legend.appendChild(o);
    }
    var old = zzLast(d);
    if (old) {
      var g = el('div', 't-dim', 'newest PAPER plan ENDED ' + zzEnd(old) + (old.result_r === null || old.result_r === undefined ? ' (no result)' : ' (result ' + zzR(old.result_r) + ', net ' + zzR(old.net_r) + ')') +
        ': ' + old.direction + ' LIMIT ' + fmt(old.entry, p.digits) + '  SL ' + fmt(old.sl, p.digits) + '  TP1 ' + fmt(old.tp1, p.digits) + '  TP2 ' + fmt(old.tp2, p.digits) + ' · known ' + zzStamp(old.known_at) +
        ' · grey lines for ' + ZZ_KEEP_H + ' h after it became known — not an open plan');
      g.title = old.reason + ' ' + old.research_verdict + ' ' + d.notes.life;
      p.legend.appendChild(g);
    }
  }
  function zzPaint(p, ctx, w) {
    var d = p.zzData; if (!state.zz || !d || d.error) return;
    var ts = p.chart.timeScale(), i, q, x, y, pl = zzPlan(d);
    function X(t) { var c = ts.timeToCoordinate(t); return c === null ? null : c; }
    function Y(v) { return p.candle.priceToCoordinate(v); }
    if (pl && pl.zone_low !== null && pl.zone_high !== null) {                 // the paper plan's entry zone, from its pivot to the right edge
      var x0 = X(pl.pivot_time), ya = Y(pl.zone_high), yb = Y(pl.zone_low);
      if (x0 !== null && ya !== null && yb !== null) { ctx.fillStyle = 'rgba(226,232,240,0.07)'; ctx.fillRect(x0, Math.min(ya, yb), Math.max(0, w - x0), Math.max(1, Math.abs(yb - ya))); }
    }
    ctx.lineWidth = 1.5; ctx.strokeStyle = ZZ_LINE; ctx.setLineDash([]);
    d.lines.forEach(function (ln) {                                            // one line per continuous run: never joined across a hole
      var on = false; ctx.beginPath();
      ln.points.forEach(function (pt) { x = X(pt.time); y = Y(pt.value); if (x === null || y === null) return; if (on) ctx.lineTo(x, y); else { ctx.moveTo(x, y); on = true; } });
      ctx.stroke();
    });
    ctx.lineWidth = 1; ctx.font = '10px ui-monospace, Menlo, monospace'; ctx.textAlign = 'center';
    d.events.forEach(function (e) {                                            // a close beyond a confirmed swing
      var xa = X(e.ref_time), xb = X(e.time); y = Y(e.price); if (xb === null || y === null) return;
      if (xa === null) xa = Math.max(0, xb - 40);
      ctx.strokeStyle = ctx.fillStyle = e.event === 'BOS' ? ZZ_BOS : ZZ_CHOCH; ctx.globalAlpha = e.seeded ? 0.55 : 1; ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(xa, Math.round(y) + 0.5); ctx.lineTo(xb, Math.round(y) + 0.5); ctx.stroke(); ctx.setLineDash([]);
      ctx.textBaseline = e.direction === 'UP' ? 'bottom' : 'top'; ctx.fillText(e.event, (xa + xb) / 2, y + (e.direction === 'UP' ? -2 : 2));
    });
    for (i = 0; i < d.pivots.length; i++) {
      q = d.pivots[i]; x = X(q.time); y = Y(q.price); if (x === null || y === null) continue;
      ctx.globalAlpha = q.seeded ? 0.55 : 1;
      if (!q.on_line) { ctx.strokeStyle = '#7d8597'; ctx.beginPath(); ctx.arc(x, y, 2.5, 0, 6.2832); ctx.stroke(); continue; }      // stored, later replaced on the line by a more extreme one
      ctx.fillStyle = (q.label === 'HH' || q.label === 'HL') ? ZZ_UP : (q.label === 'LH' || q.label === 'LL') ? ZZ_DN : '#94a3b8';
      ctx.textBaseline = q.kind === 'H' ? 'bottom' : 'top'; ctx.fillText(q.label, x, y + (q.kind === 'H' ? -5 : 5));
    }
    ctx.globalAlpha = 1;
  }
  function zzPrimitive(p) {
    var req = null;
    var renderer = {draw: function (target) { target.useMediaCoordinateSpace(function (sc) { zzPaint(p, sc.context, sc.mediaSize.width); }); }};
    var view = {zOrder: function () { return 'top'; }, renderer: function () { return renderer; }};
    p.zzDraw = function () { if (req) req(); };
    p.zzLines = []; p.zzData = null; p.zzErr = '';
    return {attached: function (a) { req = a.requestUpdate; }, detached: function () { req = null; }, updateAllViews: function () {}, paneViews: function () { return [view]; }};
  }
  function zzRender() { var c = $('cht-zz'); if (c) c.checked = !!state.zz; }
  $('cht-zz').addEventListener('change', function () { state.zz = $('cht-zz').checked; save(); loadZz(); applyShow(); });
{% endraw %}
