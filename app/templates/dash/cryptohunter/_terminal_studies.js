{% raw %}
  // ── MY STUDIES (v5.299): the studies a person adds and sets himself ─────────────────────────────────────
  // Computed by this server on the same stored closed bars the chart draws (GET /terminal/studies) when the list is not
  // empty. The list lives in this browser only. An item the server could not read is NOT drawn and says why; an answer
  // that did not arrive takes the old lines off the chart. UNTESTED, display only: no rule reads a line.
  var usEditing = null;
  function usKind(kind) { for (var i = 0; i < KINDS.length; i++) { if (KINDS[i].kind === kind) return KINDS[i]; } return null; }
  function usName(key) {                       // what a key says before the server has answered: "ma:ema:34" -> "Moving average ema 34"
    var parts = key.split(':'), k = usKind(parts[0]);
    return (k ? k.label : parts[0]) + (parts.length > 1 ? ' ' + parts.slice(1).join(', ') : '');
  }
  function usPaneCount() { return state.us.filter(function (key) { var k = usKind(key.split(':')[0]); return k && k.where === 'pane'; }).length; }
  function usDrop(p) {
    p.us.forEach(function (u) {
      u.series.forEach(function (x) { try { p.chart.removeSeries(x.s); } catch (e) {} });
      if (u.lab && u.lab.parentNode) u.lab.parentNode.removeChild(u.lab);
    });
    p.us = []; p.usSig = '';
  }
  function usPoints(d, pl) {                   // one plot as points; a bar without a value is an empty point, so no line is drawn across it
    var out = [], n = d.times.length, last = n ? d.times[n - 1] : 0, sh = pl.shift || 0, i, j, t, v, pt;
    for (i = 0; i < n; i++) {
      j = i + sh; if (j < 0) continue;
      t = j < n ? d.times[j] : last + (j - n + 1) * d.step;               // a span drawn AHEAD goes past the newest bar, one step per bar
      v = pl.values[i]; pt = (v === null || v === undefined) ? {time: t} : {time: t, value: v};
      if (pt.value !== undefined && pl.colors && pl.colors[i]) pt.color = pl.colors[i];
      out.push(pt);
    }
    return out;
  }
  function usFormat(p, it) {
    if (it.format === 'volume') return {type: 'volume'};
    var prec = it.where === 'price' ? p.digits : it.range ? 2 : Math.min(8, p.digits + 1);
    return {type: 'price', precision: prec, minMove: Math.pow(10, -prec)};
  }
  function usApply(p, d) {
    var sig = d.symbol + '|' + d.tf + '|' + d.items.map(function (it) { return it.key + '=' + (it.error ? 'E' : it.plots.map(function (x) { return x.name; }).join(',')); }).join(';');
    p.usData = d; p.usErr = ''; p.usIdx = {};
    d.times.forEach(function (t, i) { p.usIdx[t] = i; });
    if (sig !== p.usSig) {                                              // another list: every line of the old one is taken off first
      usDrop(p);
      var pane = SUBS.length;                                           // the scanner's own panes keep their places; a person's panes follow them
      d.items.forEach(function (it) {
        if (it.error) return;
        var u = {key: it.key, series: [], lab: null}, idx = 0;
        if (it.where === 'pane') { pane += 1; idx = pane; u.lab = el('div', 't-sub'); p.wrap.appendChild(u.lab); }
        it.plots.forEach(function (pl) {
          var opt = {color: pl.color, priceFormat: usFormat(p, it), priceLineVisible: false, lastValueVisible: it.where === 'pane' && pl.type !== 'hist', crosshairMarkerVisible: false};
          if (pl.type !== 'hist') { opt.lineWidth = pl.width || 1; opt.lineStyle = pl.dash ? 2 : 0; }
          if (it.range) opt.autoscaleInfoProvider = function () { return {priceRange: {minValue: it.range[0], maxValue: it.range[1]}}; };
          u.series.push({name: pl.name, s: p.chart.addSeries(pl.type === 'hist' ? LW.HistogramSeries : LW.LineSeries, opt, idx)});
        });
        if (u.series.length) (it.levels || []).forEach(function (v) { u.series[u.series.length - 1].s.createPriceLine({price: v, color: 'rgba(149,152,161,0.45)', lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: ''}); });
        p.us.push(u);
      });
      p.usSig = sig;
      var ps = p.chart.panes(), nSub = SUBS.filter(function (s) { return state.show[s[0]]; }).length;
      for (var i = SUBS.length + 1; i < ps.length; i++) ps[i].setStretchFactor(1.4);
      if (ps[0]) ps[0].setStretchFactor(Math.max(5, 4 + nSub + Math.max(0, ps.length - SUBS.length - 1)));
    }
    var byKey = {}; d.items.forEach(function (it) { byKey[it.key] = it; });
    p.us.forEach(function (u) {
      var it = byKey[u.key]; if (!it) return;
      u.series.forEach(function (x) { it.plots.forEach(function (pl) { if (pl.name === x.name) x.s.setData(usPoints(d, pl)); }); });
    });
    p.usDraw(); drawLegend(p);
    setTimeout(function () { placeSubs(p); }, 60);
  }
  function loadUs() {
    if (!state.us.length || !state.symbol) { panes.forEach(function (p) { usDrop(p); p.usData = null; p.usErr = ''; p.usIdx = {}; p.usDraw(); drawLegend(p); placeSubs(p); }); usRender(); return; }
    panes.forEach(function (p) {
      var my = seq, sym = state.symbol;
      fetch(PREFIX + '/terminal/studies?symbol=' + encodeURIComponent(sym) + '&tf=' + encodeURIComponent(p.tf) + '&bars=' + state.bars + '&spec=' + encodeURIComponent(state.us.join(';')),
        {credentials: 'same-origin', headers: {'Accept': 'application/json'}, cache: 'no-store'})
        .then(function (r) { if (r.redirected || !r.ok || (r.headers.get('content-type') || '').indexOf('application/json') < 0) throw new Error(r.redirected ? 'signed out' : 'HTTP ' + r.status); return r.json(); })
        .then(function (d) {
          if (my !== seq || panes.indexOf(p) < 0) return;
          if (d.error) throw new Error(d.error);
          usApply(p, d); usRender();
        })
        .catch(function (e) {                                           // an old answer is not left on the chart
          if (my !== seq || panes.indexOf(p) < 0) return;
          usDrop(p); p.usData = null; p.usIdx = {}; p.usErr = (e && e.message) || String(e); p.usDraw(); drawLegend(p); placeSubs(p); usRender();
        });
    });
  }
  function usValue(p, it, pl, i) {
    var v = i === undefined ? null : pl.values[i];
    if (v === null || v === undefined) return '—';
    return it.format === 'volume' ? vol(v) : fmt(v, usFormat(p, it).precision);
  }
  function usLegend(p, sb) {                   // one line per study on the candles; a pane's own line sits at its top left
    if (p.usErr) { p.legend.appendChild(el('div', 'text-rose-400', 'MY STUDIES NOT READ (' + p.usErr + ') — none of them is drawn')); return; }
    var d = p.usData; if (!d) return;
    var i = sb ? p.usIdx[sb.time] : undefined, byKey = {};
    d.items.forEach(function (it) { byKey[it.key] = it; });
    p.us.forEach(function (u) {
      var it = byKey[u.key]; if (!it) return;
      var line = u.lab || el('div');
      clear(line);
      line.appendChild(el(u.lab ? 'b' : 'span', null, it.label + '  ')); if (!u.lab) line.lastChild.style.color = '#d1d4dc';
      if (it.empty) line.appendChild(el('span', 'text-amber-400', it.note));
      else it.plots.forEach(function (pl) {
        var s = el('span', null, (it.plots.length > 1 ? pl.label.split(' (')[0] + ' ' : '') + usValue(p, it, pl, i) + '  '); s.style.color = pl.color; line.appendChild(s);
      });
      if (!it.empty) line.appendChild(el('span', 't-dim', 'UNTESTED'));                 // what the study is and how it is drawn: in the Indicators list
      if (!u.lab) p.legend.appendChild(line);
    });
  }
  function usPlace(p, tops, hs) {
    p.us.forEach(function (u) {
      if (!u.lab || !u.series.length) return;
      var idx = -1; try { idx = u.series[0].s.getPane().paneIndex(); } catch (e) {}
      u.lab.classList.toggle('hide', idx < 0 || !(hs[idx] >= 16));
      if (idx >= 0) u.lab.style.top = (tops[idx] + 3) + 'px';
    });
  }
  function usCloud(p, ctx) {                   // Ichimoku: the space between the two spans, where both exist on neighbouring bars
    var d = p.usData; if (!d) return;
    var ts = p.chart.timeScale(), n = d.times.length, last = n ? d.times[n - 1] : 0;
    d.items.forEach(function (it) {
      if (it.error || it.empty || !it.cloud) return;
      var a = null, b = null; it.plots.forEach(function (pl) { if (pl.name === it.cloud[0]) a = pl; if (pl.name === it.cloud[1]) b = pl; });
      if (!a || !b) return;
      var sh = a.shift || 0, tAt = function (i) { var j = i + sh; return j < n ? d.times[j] : last + (j - n + 1) * d.step; }, i, x0, x1, q;
      for (i = 1; i < n; i++) {
        if (a.values[i] === null || b.values[i] === null || a.values[i - 1] === null || b.values[i - 1] === null) continue;
        if (d.times[i] - d.times[i - 1] !== d.step) continue;             // nothing is drawn across a hole
        x0 = ts.timeToCoordinate(tAt(i - 1)); x1 = ts.timeToCoordinate(tAt(i));
        if (x0 === null || x1 === null) continue;
        q = [p.candle.priceToCoordinate(a.values[i - 1]), p.candle.priceToCoordinate(a.values[i]), p.candle.priceToCoordinate(b.values[i]), p.candle.priceToCoordinate(b.values[i - 1])];
        if (q.indexOf(null) >= 0) continue;
        ctx.beginPath(); ctx.moveTo(x0, q[0]); ctx.lineTo(x1, q[1]); ctx.lineTo(x1, q[2]); ctx.lineTo(x0, q[3]); ctx.closePath();
        ctx.fillStyle = a.values[i] >= b.values[i] ? 'rgba(52,211,153,0.13)' : 'rgba(248,113,113,0.13)'; ctx.fill();
      }
    });
  }
  function usPrimitive(p) {
    var req = null;
    var renderer = {draw: function (target) { target.useMediaCoordinateSpace(function (sc) { usCloud(p, sc.context); }); }};
    var view = {zOrder: function () { return 'bottom'; }, renderer: function () { return renderer; }};
    p.usDraw = function () { if (req) req(); };
    return {attached: function (a) { req = a.requestUpdate; }, detached: function () { req = null; }, updateAllViews: function () {}, paneViews: function () { return [view]; }};
  }

  // ── the list in the Indicators menu: add, change, remove ──
  function usForm(kind, values) {
    var host = $('cht-us-params'), k = usKind(kind); clear(host);
    if (!k) return;
    k.params.forEach(function (prm, i) {
      var lab = el('label', null, prm.name + ' '), inp;
      if (prm.type === 'choice') {
        inp = el('select', 't-field');
        prm.choices.forEach(function (c) { var o = el('option', null, c.toUpperCase()); o.value = c; inp.appendChild(o); });
      } else {
        inp = el('input', 't-field'); inp.type = 'number'; inp.min = prm.min; inp.max = prm.max; inp.step = prm.type === 'float' ? '0.1' : '1';
        inp.title = prm.min + ' to ' + prm.max;
      }
      inp.value = values && values[i] !== undefined ? values[i] : prm['default'];
      inp.dataset.usParam = prm.name; lab.appendChild(inp); host.appendChild(lab);
    });
    if (!k.params.length) host.appendChild(el('span', 't-note', 'no setting'));
  }
  function usMsg(text, bad) { var n = $('cht-us-msg'); n.textContent = text || ''; n.style.color = bad ? '#fb7185' : ''; }
  function usRender() {
    var host = $('cht-us-list'), p = mainPane(), d = p && p.usData, byKey = {};
    clear(host);
    if (d) d.items.forEach(function (it) { byKey[it.key] = it; });
    if (!state.us.length) host.appendChild(el('div', 't-note', 'None yet. Choose a study, set its numbers, press Add.'));
    state.us.forEach(function (key) {
      var it = byKey[key], row = el('div', 't-us-row'), dot = el('span'), name = el('span', 't-us-name', it && it.label ? it.label : usName(key));
      dot.style.cssText = 'flex:none;width:8px;height:8px;border-radius:2px;background:' + ((it && it.plots && it.plots[0] && it.plots[0].color) || '#5b6272');
      row.appendChild(dot); row.appendChild(name); row.title = (it && it.note ? it.note + ' — ' : '') + 'UNTESTED, display only';
      if (p && p.usErr) row.appendChild(el('span', 'text-rose-400 t-small', 'NOT READ'));
      else if (it && it.error) { row.appendChild(el('span', 'text-rose-400 t-small', 'NOT DRAWN — ' + it.error)); name.style.flex = '0 1 auto'; }
      else if (it && it.empty) row.appendChild(el('span', 'text-amber-400 t-small', 'not enough bars'));
      var ed = el('button', null, 'edit'), rm = el('button', null, '✕'); ed.type = rm.type = 'button'; rm.title = 'remove'; ed.title = 'change its numbers';
      ed.addEventListener('click', function () {
        var parts = key.split(':'); usEditing = key; $('cht-us-kind').value = parts[0]; usForm(parts[0], parts.slice(1)); $('cht-us-add').textContent = 'Change'; usMsg('changing ' + name.textContent);
      });
      rm.addEventListener('click', function () { state.us = state.us.filter(function (x) { return x !== key; }); if (usEditing === key) usReset(); save(); loadUs(); usRender(); usCount(); });
      row.appendChild(ed); row.appendChild(rm); host.appendChild(row);
      if (it && it.note && !it.error) { var nt = el('div', 't-note', it.note); nt.style.margin = '-2px 0 3px 14px'; host.appendChild(nt); }
    });
    usCount();
  }
  function usCount() { $('cht-ind-n').textContent = document.querySelectorAll('#cht-ind-menu [data-show]:checked').length + state.us.length + (state.vp ? 1 : 0) + state.avwap.length + (state.zz ? 1 : 0); }     // the same sum as markControls: the counter was one short after a reload (found 26 Dec, fixed 5.301)
  function usReset() { usEditing = null; $('cht-us-add').textContent = 'Add'; usForm($('cht-us-kind').value); }
  (function () {
    var sel = $('cht-us-kind');
    KINDS.forEach(function (k) { var o = el('option', null, k.label + (k.where === 'pane' ? ' — own pane' : ' — on the candles')); o.value = k.kind; sel.appendChild(o); });
    sel.addEventListener('change', function () { usEditing = null; $('cht-us-add').textContent = 'Add'; usForm(sel.value); usMsg(''); });
    usForm(sel.value);
    $('cht-us-add').addEventListener('click', function () {
      var k = usKind(sel.value), parts = [k.kind], bad = '';
      document.querySelectorAll('#cht-us-params [data-us-param]').forEach(function (inp, i) {
        var prm = k.params[i], v = inp.value.trim().toLowerCase();
        if (prm.type !== 'choice') {                                      // the same ranges the server holds; it refuses what is outside them anyway
          var x = Number(v);
          if (v === '' || !isFinite(x) || x < prm.min || x > prm.max || (prm.type === 'int' && Math.floor(x) !== x)) bad = bad || (prm.name + ' must be ' + (prm.type === 'int' ? 'a whole number ' : '') + 'from ' + prm.min + ' to ' + prm.max);
          v = String(x);
        }
        parts.push(v);
      });
      if (bad) { usMsg(bad, true); return; }
      var key = parts.join(':'), at = usEditing === null ? -1 : state.us.indexOf(usEditing);
      if (state.us.indexOf(key) >= 0 && state.us.indexOf(key) !== at) { usMsg('that study with those numbers is already on the chart', true); return; }
      if (at >= 0) state.us[at] = key;
      else if (state.us.length >= US_MAX) { usMsg('at most ' + US_MAX + ' studies — remove one first', true); return; }
      else state.us.push(key);
      usReset(); usMsg(''); save(); loadUs(); usRender();
    });
  })();
{% endraw %}
