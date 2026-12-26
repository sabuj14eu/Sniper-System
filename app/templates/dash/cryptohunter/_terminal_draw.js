{% raw %}
  // ── MY DRAWINGS (v5.299): a person's own lines on the chart ─────────────────────────────────────────────
  // Kept in THIS BROWSER only (localStorage), per pair, as a time and a price: never sent to the server, never stored
  // there, read by no rule. A drawing is the person's own mark; the scanner's plan lines are drawn elsewhere and are
  // never changed by one. A click places a point; dragging still moves the chart, so a second point can be looked for.
  var DKEY = 'bb-ch-terminal-draw', D_MAX = 200;
  var DNEED = {trend: 2, ray: 2, hline: 1, vline: 1, rect: 2, fib: 2, long: 3, short: 3, measure: 2, text: 1};
  var DNAME = {trend: 'trend line', ray: 'ray', hline: 'horizontal line', vline: 'vertical line', rect: 'box', fib: 'Fibonacci retracement', long: 'long position', short: 'short position', measure: 'measure', text: 'note'};
  var DSTEP = {trend: ['click where the line starts', 'click where it ends'], ray: ['click where the ray starts', 'click a second point: the ray runs on through it'],
    hline: ['click the price'], vline: ['click the time'], rect: ['click one corner', 'click the opposite corner'],
    fib: ['click the START of the move', 'click the END of the move'], long: ['click the ENTRY price', 'click the STOP (below the entry)', 'click the TARGET (above the entry)'],
    short: ['click the ENTRY price', 'click the STOP (above the entry)', 'click the TARGET (below the entry)'], measure: ['click the first point', 'click the second point'], text: ['click where the note goes']};
  var ALERT_TYPES = {hline: 1, trend: 1, ray: 1};     // the drawings that have a price at a later bar, so that an alert can hang on them (v5.301)
  var FIBS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.272, 1.618];
  var draw = {all: {}, tool: 'cursor', draft: null, pane: null, cur: null, sel: null, drag: null, measure: null, down: null, eat: false, clearAt: 0, menu: null, input: null};
  (function () {
    var raw = {};
    try { raw = JSON.parse(localStorage.getItem(DKEY) || '{}') || {}; } catch (e) { raw = {}; }
    Object.keys(raw).slice(0, 400).forEach(function (sym) {                    // only what has the shape of a drawing is read back
      if (!Array.isArray(raw[sym])) return;
      var ok = raw[sym].filter(function (d) {
        return d && DNEED[d.type] && d.type !== 'measure' && Array.isArray(d.pts) && d.pts.length === DNEED[d.type] &&
          d.pts.every(function (q) { return q && isFinite(q.t) && isFinite(q.p) && q.p > 0; });
      }).slice(0, D_MAX).map(function (d) { return {type: d.type, pts: d.pts.map(function (q) { return {t: Number(q.t), p: Number(q.p)}; }), text: d.type === 'text' ? String(d.text || '').slice(0, 80) : undefined, alert: aRead(d)}; });
      if (ok.length) draw.all[sym] = ok;
    });
  })();
  function dList() { return draw.all[state.symbol] || []; }
  function dSave() { try { localStorage.setItem(DKEY, JSON.stringify(draw.all)); } catch (e) {} drawNote(); }
  function dRedraw() { panes.forEach(function (p) { p.drawDraw(); }); }
  function dIdx(all, t) { var lo = 0, hi = all.length - 1, r = -1, m; while (lo <= hi) { m = (lo + hi) >> 1; if (all[m].time <= t) { r = m; lo = m + 1; } else hi = m - 1; } return r; }
  function dX(p, t) {                          // where a moment is on this chart: on its bar, or the right share of the way to the next one
    var all = allBars(p), n = all.length; if (!n) return null;
    var ts = p.chart.timeScale(), sp = ts.options().barSpacing, step = TFSEC[p.tf], i = dIdx(all, t), x;
    if (i < 0) { x = ts.timeToCoordinate(all[0].time); return x === null ? null : x - (all[0].time - t) / step * sp; }
    x = ts.timeToCoordinate(all[i].time); if (x === null) return null;
    var f = (t - all[i].time) / step; if (i < n - 1) f = Math.min(f, 0.999);
    return x + f * sp;
  }
  function dT(p, x) {                          // the bar under a point of the screen; past either end, one step per bar width
    var all = allBars(p), n = all.length; if (!n) return null;
    var ts = p.chart.timeScale(), sp = ts.options().barSpacing, step = TFSEC[p.tf];
    var x0 = ts.timeToCoordinate(all[0].time), xn = ts.timeToCoordinate(all[n - 1].time);
    if (x0 === null || xn === null || !sp) return null;
    if (x >= xn + sp / 2) return all[n - 1].time + Math.round((x - xn) / sp) * step;
    if (x <= x0 - sp / 2) return all[0].time - Math.round((x0 - x) / sp) * step;
    var t = ts.coordinateToTime(x); if (t === null || t === undefined) return null;
    return all[Math.max(0, dIdx(all, t))].time;
  }
  function dPoint(p, x, y, magnet) {
    var t = dT(p, x), price = p.candle.coordinateToPrice(y);
    if (t === null || price === null || !(price > 0)) return null;
    if (magnet && state.scale.magnet) {                                       // magnet: the nearest of the bar's open, high, low, close
      var all = allBars(p), i = dIdx(all, t);
      if (i >= 0 && all[i].time === t) {
        var best = null, bd = 1e9;
        [all[i].open, all[i].high, all[i].low, all[i].close].forEach(function (v) { var yy = p.candle.priceToCoordinate(v); if (yy !== null && Math.abs(yy - y) < bd) { bd = Math.abs(yy - y); best = v; } });
        if (best !== null) price = best;
      }
    }
    return {t: t, p: price};
  }
  function dXY(p, pt) { var x = dX(p, pt.t), y = p.candle.priceToCoordinate(pt.p); return (x === null || y === null) ? null : {x: x, y: y}; }
  function dSpan(sec) { sec = Math.abs(sec); return sec < 3600 ? Math.round(sec / 60) + 'm' : sec < 172800 ? (sec / 3600).toFixed(1) + 'h' : (sec / 86400).toFixed(1) + 'd'; }
  function dPct(a, b) { var v = (a - b) / b * 100; return (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(2) + '%'; }

  // ── painting ──
  function dTag(ctx, text, x, y, color, align) {
    var w = ctx.measureText(text).width + 8; ctx.textAlign = 'left';
    var left = align === 'right' ? x - w : align === 'center' ? x - w / 2 : x;
    if (dTag.W) left = Math.max(2, Math.min(left, dTag.W - w - 2));           // a label stays inside the chart
    ctx.fillStyle = 'rgba(19,23,34,0.88)'; ctx.fillRect(left, y - 8, w, 16);
    ctx.fillStyle = color; ctx.fillText(text, left + 4, y + 0.5);
  }
  function dShape(p, ctx, W, H, d, q, sel) {
    var col = d.type === 'long' ? UP : d.type === 'short' ? DOWN : '#5b9cf6', a = q[0], b = q[1], c = q[2], x0, x1, i;
    function line(m, n) { ctx.beginPath(); ctx.moveTo(m.x, m.y); ctx.lineTo(n.x, n.y); ctx.stroke(); }
    ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = sel ? 2 : 1.4; ctx.setLineDash(d.draft ? [4, 3] : []);
    if (d.type === 'trend' || d.type === 'ray') {
      if (b) {
        var e = b, len = Math.hypot(b.x - a.x, b.y - a.y);
        if (d.type === 'ray' && len > 0) { var k = (W + H) * 3 / len; e = {x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k}; }
        line(a, e);
      }
    } else if (d.type === 'hline') {
      line({x: 0, y: a.y}, {x: W, y: a.y}); dTag(ctx, fmt(d.pts[0].p, p.digits), W - 4, a.y - 10, col, 'right');
    } else if (d.type === 'vline') {
      line({x: a.x, y: 0}, {x: a.x, y: H}); dTag(ctx, new Date(d.pts[0].t * 1000).toISOString().slice(5, 16).replace('T', ' ') + 'Z', a.x + 4, H - 12, col);
    } else if (d.type === 'rect') {
      if (b) { ctx.fillStyle = 'rgba(91,156,246,0.10)'; ctx.fillRect(a.x, a.y, b.x - a.x, b.y - a.y); ctx.strokeRect(a.x, a.y, b.x - a.x, b.y - a.y); }
    } else if (d.type === 'fib') {
      if (b) {
        x0 = Math.min(a.x, b.x); x1 = Math.max(a.x, b.x, x0 + 130);
        ctx.save(); ctx.setLineDash([3, 3]); ctx.strokeStyle = 'rgba(149,152,161,0.6)'; ctx.lineWidth = 1; line(a, b); ctx.restore();
        var FC = ['#9598a1', '#ef5350', '#f59e0b', '#eab308', '#26a69a', '#38bdf8', '#9598a1', '#a78bfa', '#a78bfa'];
        FIBS.forEach(function (L, n) {
          var price = d.pts[1].p + (d.pts[0].p - d.pts[1].p) * L, y = p.candle.priceToCoordinate(price); if (y === null) return;
          ctx.strokeStyle = FC[n]; ctx.lineWidth = L === 0 || L === 1 ? 1.4 : 1; ctx.setLineDash(L > 1 ? [4, 3] : []); line({x: x0, y: y}, {x: x1, y: y});
          dTag(ctx, L + '  ' + fmt(price, p.digits), x1 + 4, y, FC[n]);
        });
      }
    } else if (d.type === 'long' || d.type === 'short') {
      x0 = a.x; x1 = Math.max(a.x + 110, b ? b.x : 0, c ? c.x : 0);
      var E = d.pts[0].p, S = d.pts[1] ? d.pts[1].p : null, T = d.pts[2] ? d.pts[2].p : null, lng = d.type === 'long';
      if (b) { ctx.fillStyle = 'rgba(239,83,80,0.18)'; ctx.fillRect(x0, a.y, x1 - x0, b.y - a.y); }
      if (c) { ctx.fillStyle = 'rgba(38,166,154,0.18)'; ctx.fillRect(x0, a.y, x1 - x0, c.y - a.y); }
      ctx.strokeStyle = '#d1d4dc'; ctx.lineWidth = 1.2; line({x: x0, y: a.y}, {x: x1, y: a.y});
      if (b) { ctx.strokeStyle = DOWN; line({x: x0, y: b.y}, {x: x1, y: b.y}); dTag(ctx, 'stop ' + fmt(S, p.digits) + '  ' + dPct(S, E), x1 - 4, b.y + (b.y > a.y ? -9 : 9), '#fb7185', 'right'); }
      if (c) { ctx.strokeStyle = UP; line({x: x0, y: c.y}, {x: x1, y: c.y}); dTag(ctx, 'target ' + fmt(T, p.digits) + '  ' + dPct(T, E), x1 - 4, c.y + (c.y > a.y ? -9 : 9), '#34d399', 'right'); }
      var head = (lng ? 'LONG' : 'SHORT') + ' — YOUR drawing, not the scanner\'s plan · entry ' + fmt(E, p.digits), okShape = true;
      if (S !== null && T !== null) {
        okShape = lng ? (S < E && E < T) : (T < E && E < S);
        head += okShape ? ' · R:R ' + (Math.abs(T - E) / Math.abs(E - S)).toFixed(2) : ' · NOT A ' + (lng ? 'LONG: the stop must be below the entry and the target above it' : 'SHORT: the stop must be above the entry and the target below it');
      }
      dTag(ctx, head, x0 + 4, a.y - 10, okShape ? '#d1d4dc' : '#fbbf24');
    } else if (d.type === 'measure') {
      if (b) {
        var up = d.pts[1].p >= d.pts[0].p, bars = Math.round((d.pts[1].t - d.pts[0].t) / TFSEC[p.tf]);
        ctx.fillStyle = up ? 'rgba(38,166,154,0.14)' : 'rgba(239,83,80,0.14)'; ctx.fillRect(a.x, a.y, b.x - a.x, b.y - a.y);
        ctx.strokeStyle = up ? UP : DOWN; ctx.setLineDash([]); line({x: a.x, y: a.y}, {x: b.x, y: b.y});
        dTag(ctx, (up ? '+' : '−') + fmt(Math.abs(d.pts[1].p - d.pts[0].p), p.digits) + '  (' + dPct(d.pts[1].p, d.pts[0].p) + ')  ·  ' + bars + ' bar' + (Math.abs(bars) === 1 ? '' : 's') + '  ·  ' + dSpan(d.pts[1].t - d.pts[0].t),
          (a.x + b.x) / 2, Math.min(a.y, b.y) - 12 < 10 ? Math.max(a.y, b.y) + 12 : Math.min(a.y, b.y) - 12, up ? '#4fd1c5' : '#fb7185', 'center');
      }
    } else if (d.type === 'text') {
      ctx.beginPath(); ctx.arc(a.x, a.y, 2.5, 0, 6.3); ctx.fill();
      dTag(ctx, d.text || '…', a.x + 7, a.y, '#e2e8f0');
    }
    ctx.setLineDash([]);
    if (sel || d.draft) q.forEach(function (m) { ctx.beginPath(); ctx.arc(m.x, m.y, 4, 0, 6.3); ctx.fillStyle = '#131722'; ctx.fill(); ctx.strokeStyle = sel ? '#fff' : col; ctx.lineWidth = 1.5; ctx.stroke(); });
  }
  function dPaint(p, ctx, W, H) {
    var list = state.drawHide ? [] : dList().slice();
    if (draw.pane === p && draw.draft) list.push({type: draw.draft.type, pts: draw.draft.pts.concat(draw.cur ? [draw.cur] : []), draft: true});
    if (draw.measure && draw.measure.pane === p) list.push({type: 'measure', pts: draw.measure.pts});
    if (!list.length) return;
    ctx.save(); ctx.font = '11px ui-monospace, Menlo, Consolas, monospace'; ctx.textBaseline = 'middle'; dTag.W = W;
    list.forEach(function (d) {
      var q = d.pts.map(function (pt) { return dXY(p, pt); });
      if (!q.length || q.indexOf(null) >= 0) return;
      dShape(p, ctx, W, H, d, q, d === draw.sel);
      if (d.alert) aTag(p, ctx, d, q);
    });
    ctx.restore();
  }
  function drawPrimitive(p) {
    var req = null;
    var renderer = {draw: function (target) { target.useMediaCoordinateSpace(function (sc) { dPaint(p, sc.context, sc.mediaSize.width, sc.mediaSize.height); }); }};
    var view = {zOrder: function () { return 'top'; }, renderer: function () { return renderer; }};
    p.drawDraw = function () { if (req) req(); };
    return {attached: function (a) { req = a.requestUpdate; }, detached: function () { req = null; }, updateAllViews: function () {}, paneViews: function () { return [view]; }};
  }

  // ── choosing with the pointer ──
  function dSeg(x, y, a, b) {
    var dx = b.x - a.x, dy = b.y - a.y, l2 = dx * dx + dy * dy, t = l2 ? Math.max(0, Math.min(1, ((x - a.x) * dx + (y - a.y) * dy) / l2)) : 0;
    return Math.hypot(x - a.x - t * dx, y - a.y - t * dy);
  }
  function dOver(p, d, q, x, y, W, H) {
    var a = q[0], b = q[1], c = q[2], lo, hi, x0, x1;
    if (d.type === 'trend') return dSeg(x, y, a, b) < 6;
    if (d.type === 'ray') { var len = Math.hypot(b.x - a.x, b.y - a.y) || 1, k = (W + H) * 3 / len; return dSeg(x, y, a, {x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k}) < 6; }
    if (d.type === 'hline') return Math.abs(y - a.y) < 6;
    if (d.type === 'vline') return Math.abs(x - a.x) < 6;
    if (d.type === 'rect') return x >= Math.min(a.x, b.x) - 4 && x <= Math.max(a.x, b.x) + 4 && y >= Math.min(a.y, b.y) - 4 && y <= Math.max(a.y, b.y) + 4;
    if (d.type === 'fib') { x0 = Math.min(a.x, b.x); x1 = Math.max(a.x, b.x, x0 + 130); return x >= x0 - 4 && x <= x1 + 4 && y >= Math.min(a.y, b.y) - 4 && y <= Math.max(a.y, b.y) + 4; }
    if (d.type === 'long' || d.type === 'short') { x0 = a.x; x1 = Math.max(a.x + 110, b.x, c.x); lo = Math.min(a.y, b.y, c.y); hi = Math.max(a.y, b.y, c.y); return x >= x0 - 4 && x <= x1 + 4 && y >= lo - 4 && y <= hi + 4; }
    if (d.type === 'text') return x >= a.x - 6 && x <= a.x + 16 + 6.7 * (d.text || '').length && y >= a.y - 10 && y <= a.y + 10;
    return false;
  }
  function dHit(p, x, y) {
    if (state.drawHide) return null;
    var list = dList(), W = 0, H = 0, i, j; try { W = p.chart.timeScale().width(); H = p.chart.paneSize(0).height; } catch (e) {}
    for (i = list.length - 1; i >= 0; i--) {
      var d = list[i], q = d.pts.map(function (pt) { return dXY(p, pt); });
      if (q.indexOf(null) >= 0) continue;
      for (j = 0; j < q.length; j++) { if (Math.hypot(x - q[j].x, y - q[j].y) < 8) return {d: d, h: j}; }
      if (dOver(p, d, q, x, y, W, H)) return {d: d, h: -1};
    }
    return null;
  }
  function dHint() {
    panes.forEach(function (p) {
      if (!p.hint) { p.hint = el('div', 't-hint hide'); p.wrap.appendChild(p.hint); }
      var on = draw.tool !== 'cursor' && (!draw.draft || draw.pane === p);
      p.hint.classList.toggle('hide', !on);
      if (on) p.hint.textContent = DNAME[draw.tool] + ': ' + DSTEP[draw.tool][draw.draft ? draw.draft.pts.length : 0] + ' · Esc leaves';
      p.wrap.classList.toggle('drawing', draw.tool !== 'cursor');
    });
  }
  function setTool(t) {
    draw.tool = DNEED[t] ? t : 'cursor'; draw.draft = null; draw.cur = null; draw.pane = null;
    if (draw.input) { if (draw.input.parentNode) draw.input.parentNode.removeChild(draw.input); draw.input = null; }
    document.querySelectorAll('#cht-draw [data-draw]').forEach(function (b) { b.classList.toggle('on', b.dataset.draw === draw.tool); });
    dHint(); dRedraw(); drawNote();
  }
  function dAdd(d) {
    var list = dList().slice();
    if (list.length >= D_MAX) { $('cht-draw-note').textContent = 'NOT ADDED — ' + D_MAX + ' drawings on this pair already; remove one first'; setTool('cursor'); return; }
    list.push(d); draw.all[state.symbol] = list; draw.sel = d; state.drawHide = false; save(); dSave(); setTool('cursor');
  }
  function dRemove(d) {
    var list = dList().filter(function (x) { return x !== d; });
    if (list.length) draw.all[state.symbol] = list; else delete draw.all[state.symbol];
    if (draw.sel === d) draw.sel = null;
    dSave(); dRedraw();
  }
  function dRemoveSel() { if (!draw.sel) return false; dRemove(draw.sel); return true; }
  function dAskText(p, m, d, old) {                // the words of a note are typed on the chart itself
    var inp = el('input', 't-field'); inp.maxLength = 80; inp.value = old ? (old.text || '') : ''; inp.placeholder = 'the note, then Enter';
    inp.style.cssText = 'position:absolute;z-index:8;width:220px;left:' + Math.max(4, Math.min(m.x, p.box.clientWidth - 300)) + 'px;top:' + Math.max(4, m.y - 12) + 'px';
    var done = false;
    function end(keep) {
      if (done) return; done = true; draw.input = null;
      var words = inp.value.trim(); if (inp.parentNode) inp.parentNode.removeChild(inp);
      if (keep && words) { if (old) { old.text = words; dSave(); dRedraw(); } else { d.text = words; dAdd(d); return; } }
      setTool('cursor');
    }
    inp.addEventListener('keydown', function (ev) { ev.stopPropagation(); if (ev.key === 'Enter') end(true); else if (ev.key === 'Escape') end(false); });
    inp.addEventListener('blur', function () { end(true); });
    ['pointerdown', 'mousedown', 'click'].forEach(function (n) { inp.addEventListener(n, function (ev) { ev.stopPropagation(); }); });
    p.wrap.appendChild(inp); draw.input = inp; setTimeout(function () { inp.focus(); }, 0);
  }
  function dClick(p, m) {
    var pt = dPoint(p, m.x, m.y, true); if (!pt) return;
    if (!draw.draft || draw.pane !== p) { draw.draft = {type: draw.tool, pts: []}; draw.pane = p; draw.measure = null; }
    draw.draft.pts.push(pt); draw.cur = null;
    if (draw.draft.pts.length < DNEED[draw.tool]) { dHint(); drawNote(); p.drawDraw(); return; }
    var d = {type: draw.draft.type, pts: draw.draft.pts}; draw.draft = null;
    if (d.type === 'measure') { draw.measure = {pane: p, pts: d.pts}; setTool('cursor'); return; }
    if (d.type === 'text') { dHint(); dAskText(p, m, d, null); return; }
    dAdd(d);
  }
  function ctxClose() { if (draw.menu) { if (draw.menu.parentNode) draw.menu.parentNode.removeChild(draw.menu); draw.menu = null; } }
  function dMenu(p, ev, hit, m) {
    ctxClose();
    var box = el('div', 't-ctx'), add = function (text, fn) { var b = el('button', null, text); b.type = 'button'; b.addEventListener('click', function (e) { e.stopPropagation(); ctxClose(); fn(); }); box.appendChild(b); };
    add('Remove this ' + DNAME[hit.d.type], function () { dRemove(hit.d); });
    if (hit.d.type === 'text') add('Change the words', function () { dAskText(p, m, null, hit.d); });
    if (ALERT_TYPES[hit.d.type]) {
      if (!hit.d.alert) add('Alert when a closed ' + p.tf + ' bar crosses this line', function () { aArm(p, hit.d); });
      else { if (hit.d.alert.fired || hit.d.alert.ended) add('Watch this line again (' + p.tf + ' closed bars)', function () { aArm(p, hit.d); }); add('Remove the alert of this line', function () { aOff(hit.d); }); }
    }
    add(state.drawHide ? 'Show my drawings' : 'Hide my drawings', function () { state.drawHide = !state.drawHide; save(); dRedraw(); drawNote(); });
    add('Remove every drawing of ' + state.symbol + ' (' + dList().length + ')', function () { delete draw.all[state.symbol]; draw.sel = null; dSave(); dRedraw(); });
    box.style.left = Math.min(ev.clientX, window.innerWidth - 230) + 'px'; box.style.top = Math.min(ev.clientY, window.innerHeight - 150) + 'px';
    box.addEventListener('click', function (e) { e.stopPropagation(); });
    root.appendChild(box); draw.menu = box;
  }
  function drawBind(p) {
    var box = p.box;
    function pos(ev) {                             // inside the candles' own pane, left of the price axis — or nothing
      var r = box.getBoundingClientRect(), x = ev.clientX - r.left, y = ev.clientY - r.top, w = 0, h = 0;
      try { w = p.chart.timeScale().width(); h = p.chart.paneSize(0).height; } catch (e) {}
      return (x < 0 || y < 0 || x > w || y > h) ? null : {x: x, y: y};
    }
    box.addEventListener('pointerdown', function (ev) {
      draw.eat = false;
      if (ev.button !== 0) return;
      var m = pos(ev); draw.down = m ? {x: ev.clientX, y: ev.clientY, pane: p} : null;
      if (!m || draw.tool !== 'cursor') return;
      var hit = dHit(p, m.x, m.y);
      if (!hit) { if (draw.sel) { draw.sel = null; dRedraw(); drawNote(); } return; }
      draw.sel = hit.d;
      var at = dPoint(p, m.x, m.y, false);
      draw.drag = at ? {pane: p, h: hit.h, at: at, orig: hit.d.pts.map(function (o) { return {t: o.t, p: o.p}; }), moved: false} : null;
      draw.eat = true; ev.stopPropagation(); ev.preventDefault();                // the chart itself is not dragged while a drawing is
      try { box.setPointerCapture(ev.pointerId); } catch (e) {}
      dRedraw(); drawNote();
    }, true);
    ['mousedown', 'touchstart'].forEach(function (n) { box.addEventListener(n, function (ev) { if (draw.eat) ev.stopPropagation(); }, true); });
    box.addEventListener('pointermove', function (ev) {
      var g = draw.drag;
      if (g && g.pane === p && draw.sel) {
        var r = box.getBoundingClientRect(), now = dPoint(p, ev.clientX - r.left, ev.clientY - r.top, g.h >= 0);
        if (!now) return;
        if (g.h >= 0) draw.sel.pts[g.h] = now;
        else draw.sel.pts = g.orig.map(function (o) { return {t: o.t + (now.t - g.at.t), p: Math.max(1e-12, o.p + (now.p - g.at.p))}; });
        g.moved = true; ev.stopPropagation(); dRedraw(); return;
      }
      var m = pos(ev);
      if (draw.tool !== 'cursor') { if (draw.draft && draw.pane === p) { draw.cur = m ? dPoint(p, m.x, m.y, true) : null; p.drawDraw(); } }
      else p.wrap.classList.toggle('over', !!(m && dHit(p, m.x, m.y)));
    }, true);
    box.addEventListener('pointerup', function (ev) {
      if (draw.drag) {
        var g = draw.drag; draw.drag = null;
        try { box.releasePointerCapture(ev.pointerId); } catch (e) {}
        if (g.moved) dSave();
        ev.stopPropagation(); setTimeout(function () { draw.eat = false; }, 0); return;
      }
      var dn = draw.down; draw.down = null;
      if (!dn || dn.pane !== p || Math.hypot(ev.clientX - dn.x, ev.clientY - dn.y) > 5) return;       // the chart was dragged: that is not a click
      var m = pos(ev); if (!m) return;
      if (draw.tool === 'cursor') { if (draw.measure) { draw.measure = null; dRedraw(); } return; }
      dClick(p, m);
    }, true);
    box.addEventListener('pointerleave', function () { p.wrap.classList.remove('over'); });
    box.addEventListener('contextmenu', function (ev) {
      var m = pos(ev), hit = m && dHit(p, m.x, m.y);
      if (!hit) return;
      ev.preventDefault(); ev.stopPropagation(); draw.sel = hit.d; dRedraw(); drawNote(); dMenu(p, ev, hit, m);
    }, true);
  }
  function drawEscape() {                          // true when Esc had something of the drawings to leave
    if (draw.menu) { ctxClose(); return true; }
    if (draw.tool !== 'cursor' || draw.draft) { setTool('cursor'); return true; }
    if (draw.measure) { draw.measure = null; dRedraw(); return true; }
    if (draw.sel) { draw.sel = null; dRedraw(); drawNote(); return true; }
    return false;
  }
  // ── AN ALERT ON A DRAWING (v5.301) ─────────────────────────────────────────────────────────────────────
  // Shyam, 26 Dec 2026: "Alerts on a drawing". THIS BROWSER ONLY: the alert lives with the drawing in this browser's own
  // storage and is judged by this page when it receives the STORED CLOSED bars of the timeframe it was set on — never on
  // a live price, never by the server, never sent anywhere. So it rings only while this page is open; bars that closed
  // while it was shut are read at the next opening and the alert then says FOUND LATE. It is the person's own line: not a
  // signal, not a plan, and no rule of the scanner reads it. A line that is moved is watched afresh from that moment.
  var alertBox = null;
  function aRead(d) {                              // only what has the shape of an alert is read back
    var a = d.alert; if (!a || !ALERT_TYPES[d.type] || !TFSEC[a.tf] || !isFinite(a.from)) return undefined;
    var o = {tf: String(a.tf), from: Number(a.from), sig: String(a.sig || '').slice(0, 200), gap: !!a.gap};
    if (a.ended && isFinite(a.ended)) o.ended = Number(a.ended);
    if (a.fired && isFinite(a.fired.t) && isFinite(a.fired.close) && isFinite(a.fired.line)) o.fired = {t: Number(a.fired.t), close: Number(a.fired.close), line: Number(a.fired.line), dir: a.fired.dir === 'UP' ? 'UP' : 'DOWN', late: !!a.fired.late};
    return o;
  }
  function aSig(d) { return d.pts.map(function (q) { return q.t + ':' + q.p; }).join('|') + (state.scale.log ? '|log' : ''); }
  function aStamp(t) { return new Date(t * 1000).toISOString().slice(5, 16).replace('T', ' ') + 'Z'; }
  function aValue(d, t) {                          // the line's price at a bar, as it is drawn on the screen; null where the line is not
    var a = d.pts[0], b = d.pts[1], f;
    if (d.type === 'hline') return a.p;
    if (!b || b.t === a.t) return null;
    f = (t - a.t) / (b.t - a.t);
    if (f < 0 || (d.type === 'trend' && f > 1)) return null;
    return state.scale.log ? Math.exp(Math.log(a.p) + f * (Math.log(b.p) - Math.log(a.p))) : a.p + f * (b.p - a.p);
  }
  function aCount() { return dList().filter(function (d) { return d.alert && !d.alert.fired && !d.alert.ended; }).length; }
  function aWords(d) {
    var a = d.alert;
    if (a.fired) return 'CROSSED ' + (a.fired.dir === 'UP' ? '↑' : '↓') + ' ' + aStamp(a.fired.t) + (a.fired.late ? ' · found late' : '');
    if (a.ended) return 'ALERT ENDED — the line ended ' + aStamp(a.ended) + ', not crossed';
    return 'ALERT ON · ' + a.tf + ' closed bars' + (a.gap ? ' · bars before this screen NOT CHECKED' : '');
  }
  function aTag(p, ctx, d, q) {
    var a = d.alert, col = a.fired ? '#f59e0b' : a.ended ? '#787b86' : '#fde68a';
    if (d.type === 'hline') dTag(ctx, aWords(d), 8, q[0].y - 10, col); else dTag(ctx, aWords(d), q[0].x + 6, q[0].y - 12, col);
  }
  function aOff(d) { delete d.alert; dSave(); dRedraw(); }
  function aArm(p, d) {
    var note = $('cht-draw-note'), last = p && p.bars.length ? p.bars[p.bars.length - 1] : null;
    if (!ALERT_TYPES[d.type]) { note.textContent = 'NO ALERT — only a horizontal line, a trend line or a ray can carry one'; return; }
    if (!last || p.sym !== state.symbol) { note.textContent = 'NO ALERT — this chart has no stored closed bar to start from'; return; }
    if (d.type !== 'hline' && d.pts[1].t === d.pts[0].t) { note.textContent = 'NO ALERT — this line stands upright: it has no price at a later bar'; return; }
    if (d.type === 'ray' && d.pts[1].t < d.pts[0].t) { note.textContent = 'NO ALERT — this ray runs into the past: no later bar can cross it'; return; }
    if (d.type === 'trend' && Math.max(d.pts[0].t, d.pts[1].t) <= last.time) { note.textContent = 'NO ALERT — this line ends before the newest closed bar: draw a ray, or a line that reaches ahead'; return; }
    d.alert = {tf: p.tf, from: last.time, sig: aSig(d), gap: false};
    try { if (window.Notification && Notification.permission === 'default') Notification.requestPermission(); } catch (e) {}
    dSave(); dRedraw();
    note.textContent = 'ALERT ON — rings when a closed ' + p.tf + ' bar crosses this line · only while this page is open in this browser · your own line, not a signal';
  }
  function aFire(p, d) {
    var f = d.alert.fired;
    var words = p.sym + ' ' + p.tf + ' — a closed bar crossed your ' + DNAME[d.type] + ' ' + (f.dir === 'UP' ? 'UPWARD' : 'DOWNWARD') + ' · bar opened ' + aStamp(f.t) + ' · close ' + fmt(f.close, p.digits) + ' · line ' + fmt(f.line, p.digits) +
      (f.late ? ' · FOUND LATE: this page was not reading when it happened' : '');
    if (!alertBox) { alertBox = el('div', 't-alerts'); root.appendChild(alertBox); }
    var row = el('div', 't-alert'), x = el('button', null, '✕'); x.type = 'button'; x.title = 'close this message';
    row.appendChild(el('span', null, words)); row.appendChild(el('span', 't-dim', 'your own line, not a signal · this browser only')); row.appendChild(x);
    x.addEventListener('click', function () { if (row.parentNode) row.parentNode.removeChild(row); });
    alertBox.appendChild(row);
    try { var AC = window.AudioContext || window.webkitAudioContext, ac = new AC(), o = ac.createOscillator(), g = ac.createGain(); o.connect(g); g.connect(ac.destination); o.frequency.value = 880; g.gain.value = 0.08; o.start(); o.stop(ac.currentTime + 0.4); } catch (e) {}
    try { if (window.Notification && Notification.permission === 'granted') new Notification('Crypto Hunter — your line was crossed', {body: words}); } catch (e) {}
  }
  function alertCheck(p) {                         // called when a chart receives its stored closed bars
    var list = draw.all[p.sym] || [], bars = p.bars, changed = false;
    if (!bars.length) return;
    list.forEach(function (d) {
      var a = d.alert, i, k, v0, v1, c0, c1;
      if (!a || a.fired || a.ended || a.tf !== p.tf) return;
      if (a.sig !== aSig(d)) { a.sig = aSig(d); a.from = bars[bars.length - 1].time; a.gap = false; changed = true; return; }      // the line was moved (or the scale changed): watched from now
      i = dIdx(bars, a.from);
      if (i < 0) { i = 0; if (!a.gap) { a.gap = true; changed = true; } }           // bars between the last one read and the first one on this screen were never seen
      for (k = i + 1; k < bars.length; k++) {
        v0 = aValue(d, bars[k - 1].time); v1 = aValue(d, bars[k].time); c0 = bars[k - 1].close; c1 = bars[k].close;
        a.from = bars[k].time; changed = true;
        if (v1 === null) { if (d.type === 'trend' && bars[k].time > Math.max(d.pts[0].t, d.pts[1].t)) { a.ended = bars[k].time; break; } continue; }
        if (v0 === null) v0 = v1;
        if ((c0 < v0 && c1 >= v1) || (c0 > v0 && c1 <= v1)) {
          a.fired = {t: bars[k].time, close: c1, line: v1, dir: c0 < v0 ? 'UP' : 'DOWN', late: Date.now() / 1000 - (bars[k].time + TFSEC[p.tf]) > 2 * TFSEC[p.tf]};
          aFire(p, d); break;
        }
      }
    });
    if (changed) { dSave(); dRedraw(); }
  }
  function drawNote() {
    if (draw.sel && dList().indexOf(draw.sel) < 0) draw.sel = null;            // another pair is on the screen
    var n = dList().length, node = $('cht-draw-note'), hideBtn = document.querySelector('#cht-draw [data-draw-act="hide"]');
    if (hideBtn) hideBtn.classList.toggle('on', !!state.drawHide);
    if (draw.tool !== 'cursor') node.textContent = DNAME[draw.tool] + ': ' + DSTEP[draw.tool][draw.draft ? draw.draft.pts.length : 0];
    else if (draw.sel) node.textContent = 'chosen: ' + DNAME[draw.sel.type] + (draw.sel.alert ? ' · ' + aWords(draw.sel) : '') + ' — drag it or one of its points · Del removes · right-click for more';
    else if (n) node.textContent = n + ' drawing' + (n === 1 ? '' : 's') + ' of yours on ' + state.symbol + (state.drawHide ? ' — HIDDEN' : '') + ' · kept in this browser only' + (aCount() ? ' · ' + aCount() + ' alert' + (aCount() === 1 ? '' : 's') + ' watching, only while this page is open' : '');
    else node.textContent = '';
  }
  document.querySelectorAll('#cht-draw [data-draw]').forEach(function (b) { b.addEventListener('click', function () { setTool(b.dataset.draw === draw.tool ? 'cursor' : b.dataset.draw); }); });
  document.querySelectorAll('#cht-draw [data-draw-act]').forEach(function (b) { b.addEventListener('click', function () {
    var k = b.dataset.drawAct, n = dList().length;
    if (k === 'hide') { state.drawHide = !state.drawHide; save(); dRedraw(); drawNote(); }
    else if (k === 'alert') {
      var sd = draw.sel;
      if (!sd) $('cht-draw-note').textContent = 'click a line of yours first, then the bell';
      else if (sd.alert && !sd.alert.fired && !sd.alert.ended) aOff(sd); else aArm(panes[0], sd);
    }
    else if (k === 'del') { if (!dRemoveSel()) $('cht-draw-note').textContent = n ? 'click a drawing first, then remove it' : 'no drawing on this pair'; }
    else if (k === 'clear') {
      if (!n) { $('cht-draw-note').textContent = 'no drawing on this pair'; return; }
      if (Date.now() - draw.clearAt < 4000) { delete draw.all[state.symbol]; draw.sel = null; draw.clearAt = 0; dSave(); dRedraw(); }
      else { draw.clearAt = Date.now(); $('cht-draw-note').textContent = 'click the bin once more to remove all ' + n + ' drawing' + (n === 1 ? '' : 's') + ' of ' + state.symbol; }
    }
  }); });
  document.querySelector('#cht-draw [data-draw="cursor"]').classList.add('on');
{% endraw %}
