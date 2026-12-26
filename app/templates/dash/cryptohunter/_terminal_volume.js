{% raw %}
  // ── VOLUME PROFILE and ANCHORED VWAP (v5.300) ──────────────────────────────────────────────────────────
  // MEASUREMENTS (plan 5.3, 5.4): levels, not setups — no entry, no stop, no target, and no rule reads them. Computed by
  // this server from stored closed bars (GET /terminal/volume) when one of them is switched on; the choice lives in this
  // browser only. The profile is an APPROXIMATION and says from which bars it was built; the anchored line is exact at a
  // bar close and its bands are not. What cannot be computed says NOT AVAILABLE with its reason and is not drawn; an
  // answer that did not arrive takes the old drawing off the chart.
  var VW_COL = ['#f59e0b', '#38bdf8', '#e879f9', '#a3e635'], VW_MAX = 4, volPicking = false;
  function volOn() { return !!state.vp || state.avwap.length > 0; }
  function volDrop(p) {
    (p.vw || []).forEach(function (a) { a.s.forEach(function (s) { try { p.chart.removeSeries(s); } catch (e) {} }); });
    p.vw = []; p.vwSig = '';
  }
  function volApply(p, d) {
    p.volData = d; p.volErr = '';
    var ok = d.anchors.filter(function (a) { return !a.error && a.points.length; });
    var sig = d.symbol + '|' + d.tf + '|' + ok.map(function (a) { return a.key; }).join(',');
    if (sig !== p.vwSig) {
      volDrop(p);
      ok.forEach(function (a) {
        var col = VW_COL[Math.max(0, state.avwap.indexOf(a.key)) % VW_COL.length];
        var mk = function (width, style) {                     // the lines never squeeze the candles: they take no part in the price scale's fit
          return p.chart.addSeries(LW.LineSeries, {color: col, lineWidth: width, lineStyle: style, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false,
            priceFormat: {type: 'price', precision: p.digits, minMove: Math.pow(10, -p.digits)}, autoscaleInfoProvider: function () { return null; }}, 0);
        };
        p.vw.push({key: a.key, col: col, s: [mk(2, 0), mk(1, 2), mk(1, 2), mk(1, 1), mk(1, 1)]});
      });
      p.vwSig = sig;
    }
    p.vwIdx = {};
    ok.forEach(function (a) {
      var idx = {}; a.points.forEach(function (q) { idx[q.time] = q; }); p.vwIdx[a.key] = idx;
      var u = null; p.vw.forEach(function (x) { if (x.key === a.key) u = x; });
      if (!u) return;
      [0, 1, -1, 2, -2].forEach(function (k, i) { u.s[i].setData(a.points.map(function (q) { return {time: q.time, value: q.vwap + k * q.sd}; })); });
    });
    p.volDraw(); drawLegend(p);
  }
  function loadVol() {
    if (!volOn() || !state.symbol) { panes.forEach(function (p) { volDrop(p); p.volData = null; p.volErr = ''; p.volDraw(); drawLegend(p); }); volRender(); return; }
    panes.forEach(function (p) {
      var my = seq, sym = state.symbol;
      fetch(PREFIX + '/terminal/volume?symbol=' + encodeURIComponent(sym) + '&tf=' + encodeURIComponent(p.tf) + '&bars=' + state.bars + '&profile=' + encodeURIComponent(state.vp) + '&anchors=' + encodeURIComponent(state.avwap.join(',')),
        {credentials: 'same-origin', headers: {'Accept': 'application/json'}, cache: 'no-store'})
        .then(function (r) { if (r.redirected || !r.ok || (r.headers.get('content-type') || '').indexOf('application/json') < 0) throw new Error(r.redirected ? 'signed out' : 'HTTP ' + r.status); return r.json(); })
        .then(function (d) {
          if (my !== seq || panes.indexOf(p) < 0) return;
          if (d.error) throw new Error(d.error);
          volApply(p, d);
        })
        .catch(function (e) {                                  // an old profile or an old line is not left on the chart
          if (my !== seq || panes.indexOf(p) < 0) return;
          volDrop(p); p.volData = null; p.volErr = (e && e.message) || String(e); p.volDraw(); drawLegend(p);
        });
    });
    volRender();
  }
  function volStamp(iso) { return iso ? iso.slice(5, 16).replace('T', ' ') + 'Z' : '—'; }
  function volLegend(p, sb) {
    if (p.volErr) { p.legend.appendChild(el('div', 'text-rose-400', 'VOLUME PROFILE / ANCHORED VWAP NOT READ (' + p.volErr + ') — nothing of them is drawn')); return; }
    var d = p.volData; if (!d) return;
    var pr = d.profile, line;
    if (pr) {
      line = el('div');
      if (pr.error) line.appendChild(el('span', 'text-amber-400', 'VOL PROFILE ' + (pr.label || pr.kind) + ' — ' + pr.error));
      else {
        line.appendChild(el('span', null, 'VOL PROFILE ' + pr.label + '  ')); line.lastChild.style.color = '#d1d4dc';
        line.appendChild(el('span', 't-dim', (pr.test_data ? 'TEST DATA ' : '') + pr.source + ' · quote volume ' + vol(pr.total) + ' USDT · built from ' + pr.bars + ' × ' + pr.built_from + ' bars · ' + volStamp(pr.from) + ' → ' + volStamp(pr.last_close) + '  '));
        var a = el('span', null, 'POC ' + fmt(pr.poc, p.digits) + '  '); a.style.color = '#facc15'; line.appendChild(a);
        var b = el('span', null, 'VAH ' + fmt(pr.vah, p.digits) + '  VAL ' + fmt(pr.val, p.digits) + '  '); b.style.color = '#38bdf8'; line.appendChild(b);
        line.appendChild(el('span', 'text-amber-400', 'APPROXIMATE' + (pr.partial ? ' · ' + pr.partial : '')));
        line.title = pr.note + ' Value area: the rows around the point of control that hold ' + pr.value_area_pct + ' % of the volume (here ' + (pr.va_share * 100).toFixed(1) + ' %). ' + pr.rows_n + ' rows.';
      }
      p.legend.appendChild(line);
    }
    d.anchors.forEach(function (an) {
      var col = VW_COL[Math.max(0, state.avwap.indexOf(an.key)) % VW_COL.length], row = el('div');
      if (an.error) { var eh = el('span', null, (an.label || 'AVWAP ' + an.key) + (an.anchor ? ' from ' + volStamp(an.anchor) : '') + '  '); eh.style.color = col; row.appendChild(eh); row.appendChild(el('span', 'text-amber-400', an.error)); }
      else {
        var q = (sb && p.vwIdx && p.vwIdx[an.key] && p.vwIdx[an.key][sb.time]) || null;
        var head = el('span', null, an.label + ' from ' + volStamp(an.anchor) + '  '); head.style.color = col; row.appendChild(head);
        if (!an.points.length) row.appendChild(el('span', 't-dim', 'no bar of it on this chart yet'));
        else if (!q) row.appendChild(el('span', 't-dim', '— (this bar is before the anchor)  '));
        else row.appendChild(el('span', null, fmt(q.vwap, p.digits) + '  ±1σ ' + fmt(q.vwap - q.sd, p.digits) + ' … ' + fmt(q.vwap + q.sd, p.digits) + '  ±2σ ' + fmt(q.vwap - 2 * q.sd, p.digits) + ' … ' + fmt(q.vwap + 2 * q.sd, p.digits) + '  '));
        row.appendChild(el('span', 't-dim', 'line exact · bands approximate · UNTESTED'));
        row.title = an.note;
      }
      p.legend.appendChild(row);
    });
  }
  function volPaint(p, ctx, w) {                 // the profile: rows at the right edge of the candles' pane
    var d = p.volData, pr = d && d.profile; if (!pr || pr.error || !pr.rows) return;
    var top = Math.max.apply(null, pr.rows), W = Math.min(260, w * 0.28), i, y0, y1, len, y;
    if (!(top > 0)) return;
    for (i = 0; i < pr.rows.length; i++) {
      if (!(pr.rows[i] > 0)) continue;
      y0 = p.candle.priceToCoordinate(pr.low + (i + 1) * pr.step); y1 = p.candle.priceToCoordinate(pr.low + i * pr.step);
      if (y0 === null || y1 === null) continue;
      len = Math.max(1, W * pr.rows[i] / top);
      ctx.fillStyle = i === pr.poc_row ? 'rgba(250,204,21,0.50)' : (i >= pr.va_rows[0] && i <= pr.va_rows[1]) ? 'rgba(56,189,248,0.26)' : 'rgba(148,163,184,0.16)';
      ctx.fillRect(w - len, Math.min(y0, y1) + 0.5, len, Math.max(1, Math.abs(y1 - y0) - 1));
    }
    ctx.font = '10px ui-monospace, Menlo, monospace'; ctx.textBaseline = 'middle'; ctx.textAlign = 'right'; ctx.lineWidth = 1;
    [['POC', pr.poc, '#facc15'], ['VAH', pr.vah, '#38bdf8'], ['VAL', pr.val, '#38bdf8']].forEach(function (t) {
      y = p.candle.priceToCoordinate(t[1]); if (y === null) return;
      ctx.strokeStyle = t[2]; ctx.setLineDash(t[0] === 'POC' ? [] : [4, 3]);
      ctx.beginPath(); ctx.moveTo(w - W, Math.round(y) + 0.5); ctx.lineTo(w, Math.round(y) + 0.5); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = t[2]; ctx.fillText(t[0], w - W - 4, y);
    });
  }
  function volPrimitive(p) {
    var req = null;
    var renderer = {draw: function (target) { target.useMediaCoordinateSpace(function (sc) { volPaint(p, sc.context, sc.mediaSize.width); }); }};
    var view = {zOrder: function () { return 'bottom'; }, renderer: function () { return renderer; }};
    p.volDraw = function () { if (req) req(); };
    return {attached: function (a) { req = a.requestUpdate; }, detached: function () { req = null; }, updateAllViews: function () {}, paneViews: function () { return [view]; }};
  }
  function volBind(p) {                          // "anchor at a bar": the next click on a bar of this chart is the anchor
    p.chart.subscribeClick(function (param) {
      if (!volPicking) return;
      if (!param || param.time === undefined) return;
      volPicking = false;
      var key = 't:' + param.time;
      if (state.avwap.indexOf(key) < 0 && state.avwap.length < VW_MAX) state.avwap.push(key);
      save(); loadVol(); applyShow();
    });
  }
  function volRender() {
    var sel = $('cht-vp'); if (!sel) return;
    sel.value = state.vp;
    document.querySelectorAll('#cht [data-avwap]').forEach(function (c) { c.checked = state.avwap.indexOf(c.dataset.avwap) >= 0; });
    var host = $('cht-avwap-list'); clear(host);
    state.avwap.filter(function (k) { return k.indexOf('t:') === 0; }).forEach(function (k) {
      var chip = el('span', 't-mini', 'bar ' + new Date(parseInt(k.slice(2), 10) * 1000).toISOString().slice(5, 16).replace('T', ' ') + 'Z ✕');
      chip.style.cursor = 'pointer'; chip.title = 'remove this anchor';
      chip.addEventListener('click', function () { state.avwap = state.avwap.filter(function (x) { return x !== k; }); save(); loadVol(); applyShow(); });
      host.appendChild(chip); host.appendChild(document.createTextNode(' '));
    });
    var pick = $('cht-avwap-pick');
    pick.textContent = volPicking ? 'now click a bar on the chart · Esc leaves' : '+ anchor at a bar you click';
    pick.disabled = !volPicking && state.avwap.length >= VW_MAX;
    $('cht-vol-msg').textContent = state.avwap.length >= VW_MAX ? 'At most ' + VW_MAX + ' anchors.' : '';
  }
  $('cht-vp').addEventListener('change', function () { state.vp = $('cht-vp').value; save(); loadVol(); applyShow(); });
  document.querySelectorAll('#cht [data-avwap]').forEach(function (c) {
    c.addEventListener('change', function () {
      var k = c.dataset.avwap;
      state.avwap = state.avwap.filter(function (x) { return x !== k; });
      if (c.checked && state.avwap.length < VW_MAX) state.avwap.push(k);
      save(); loadVol(); applyShow();
    });
  });
  $('cht-avwap-pick').addEventListener('click', function () {
    volPicking = !volPicking; volRender();
    if (volPicking) $('cht-ind-menu').classList.add('hide');
  });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && volPicking) { volPicking = false; volRender(); } });
{% endraw %}
