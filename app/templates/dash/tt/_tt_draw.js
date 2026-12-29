{% raw %}
  // ── TRADING TERMINAL · drawing tools: horizontal line, trend line, rectangle ─────────────────────────────────
  // A drawing is a note a person made for himself. It is kept in THIS BROWSER (localStorage, key prefix
  // "bb-tt-draw", one list per symbol), it is sent nowhere, and nothing reads it but the painter below.
  var DRAW = {tool: '', items: [], sel: null, start: null, hover: null, down: null};
  function drawKey() { return 'bb-tt-draw.' + UID + '.' + CH.sym; }
  function drawLoad() {
    var raw = CH.sym ? lsGet(drawKey(), []) : [];
    DRAW.items = (Array.isArray(raw) ? raw : []).filter(function (d) { return d && (d.type === 'h' ? isNum(d.p) : (d.type === 't' || d.type === 'r') && isNum(d.t1) && isNum(d.p1) && isNum(d.t2) && isNum(d.p2)); });
    DRAW.sel = null; DRAW.start = null; DRAW.hover = null; drawUI(); CH.redraw();
  }
  function drawSave() { if (CH.sym) lsSet(drawKey(), DRAW.items); }
  function drawUI() {
    document.querySelectorAll('#draw-tools [data-tool]').forEach(function (b) { var on = b.dataset.tool === DRAW.tool; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    $('drawpad').classList.toggle('on', !!DRAW.tool);
    $('draw-del').disabled = DRAW.sel == null; $('draw-clear').disabled = !DRAW.items.length;
  }
  function drawSetTool(t) { DRAW.tool = t || ''; DRAW.start = null; DRAW.hover = null; DRAW.down = null; if (t) DRAW.sel = null; drawUI(); CH.redraw(); }
  function drawAdd(d) { d.id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6); DRAW.items.push(d); DRAW.sel = d.id; drawSave(); drawSetTool(''); }
  function drawDeleteSelected() {
    if (DRAW.sel == null) return;
    DRAW.items = DRAW.items.filter(function (d) { return d.id !== DRAW.sel; }); DRAW.sel = null; drawSave(); drawUI(); CH.redraw();
  }
  function drawEscape() {
    if (DRAW.tool || DRAW.start) { drawSetTool(''); return true; }
    if (DRAW.sel != null) { DRAW.sel = null; drawUI(); CH.redraw(); return true; }
    return false;
  }
  function padPoint(e) {
    if (!CH.chart || !CH.bars.length) return null;
    var r = $('drawpad').getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, p = CH.candle.coordinateToPrice(y), t = xToT(x);
    return p == null || t == null ? null : {x: x, y: y, t: t, p: p};
  }
  function drawFinish(pt) {
    var s = DRAW.start; DRAW.start = null; DRAW.hover = null; DRAW.down = null;
    if (!s || (s.t === pt.t && s.p === pt.p)) { CH.redraw(); return; }
    drawAdd({type: DRAW.tool, t1: s.t, p1: s.p, t2: pt.t, p2: pt.p});
  }
  function drawInit() {
    document.querySelectorAll('#draw-tools [data-tool]').forEach(function (b) { b.addEventListener('click', function () { drawSetTool(DRAW.tool === b.dataset.tool ? '' : b.dataset.tool); }); });
    $('draw-del').addEventListener('click', drawDeleteSelected);
    $('draw-clear').addEventListener('click', function () {
      var n = DRAW.items.length; if (!n) return;
      confirmDlg('Clear all drawings', ['This removes the ' + n + ' drawing' + (n === 1 ? '' : 's') + ' on ' + CH.sym + ' from this browser. It touches no order and nothing at the broker.'], 'Clear all ' + n, true,
        function () { DRAW.items = []; DRAW.sel = null; drawSave(); drawUI(); CH.redraw(); return Promise.resolve(); });
    });
    var pad = $('drawpad');
    pad.addEventListener('pointerdown', function (e) {
      var pt = padPoint(e); if (!pt || !DRAW.tool) return; e.preventDefault();
      if (DRAW.tool === 'h') { drawAdd({type: 'h', p: pt.p}); return; }
      if (!DRAW.start) { DRAW.start = pt; DRAW.hover = pt; DRAW.down = pt; try { pad.setPointerCapture(e.pointerId); } catch (x) {} CH.redraw(); }
      else drawFinish(pt);                                   // the second click ends it
    });
    pad.addEventListener('pointermove', function (e) { if (!DRAW.start) return; var pt = padPoint(e); if (pt) { DRAW.hover = pt; CH.redraw(); } });
    pad.addEventListener('pointerup', function (e) {
      if (!DRAW.start || !DRAW.down) return; var pt = padPoint(e), d = DRAW.down; DRAW.down = null;
      if (pt && Math.abs(pt.x - d.x) + Math.abs(pt.y - d.y) > 8) drawFinish(pt);    // a drag ends it at release
    });
    drawUI();
  }
  function drawXY(d) {
    var c = CH.candle;
    if (d.type === 'h') { var y = c.priceToCoordinate(d.p); return y == null ? null : {y: y}; }
    var x1 = tToX(d.t1), x2 = tToX(d.t2), y1 = c.priceToCoordinate(d.p1), y2 = c.priceToCoordinate(d.p2);
    return x1 == null || x2 == null || y1 == null || y2 == null ? null : {x1: x1, y1: y1, x2: x2, y2: y2};
  }
  function drawPaint(ctx, w) {
    if (!CH.chart) return;
    var dg = digitsOf(CH.sym);
    function one(d, sel, ghost) {
      var g = drawXY(d); if (!g) return;
      ctx.save(); ctx.strokeStyle = sel ? '#ffffff' : '#93c5fd'; ctx.lineWidth = sel ? 2 : 1.25; if (ghost) ctx.setLineDash([5, 4]);
      if (d.type === 'h') {
        ctx.beginPath(); ctx.moveTo(0, g.y); ctx.lineTo(w, g.y); ctx.stroke();
        ctx.fillStyle = sel ? '#ffffff' : '#93c5fd'; ctx.font = '10px sans-serif'; ctx.fillText(fPrice(d.p, dg), 4, g.y - 3);
      } else if (d.type === 't') {
        ctx.beginPath(); ctx.moveTo(g.x1, g.y1); ctx.lineTo(g.x2, g.y2); ctx.stroke();
      } else {
        var x = Math.min(g.x1, g.x2), y = Math.min(g.y1, g.y2), ww = Math.abs(g.x2 - g.x1), hh = Math.abs(g.y2 - g.y1);
        ctx.fillStyle = 'rgba(91,156,246,0.10)'; ctx.fillRect(x, y, ww, hh); ctx.strokeRect(x, y, ww, hh);
      }
      if (sel && d.type !== 'h') { ctx.setLineDash([]); ctx.fillStyle = '#ffffff'; [[g.x1, g.y1], [g.x2, g.y2]].forEach(function (p) { ctx.fillRect(p[0] - 3, p[1] - 3, 6, 6); }); }
      ctx.restore();
    }
    DRAW.items.forEach(function (d) { one(d, d.id === DRAW.sel, false); });
    if (DRAW.start && DRAW.hover) one({type: DRAW.tool, t1: DRAW.start.t, p1: DRAW.start.p, t2: DRAW.hover.t, p2: DRAW.hover.p}, false, true);
  }
  // Pointer tool: a click on a drawing selects it; a click on nothing lets go of the selection.
  function drawSelectAt(x, y) {
    var hit = null;
    for (var i = DRAW.items.length - 1; i >= 0 && hit == null; i--) {
      var d = DRAW.items[i], g = drawXY(d); if (!g) continue;
      if (d.type === 'h') { if (Math.abs(y - g.y) <= 5) hit = d.id; }
      else if (d.type === 't') {
        var dx = g.x2 - g.x1, dy = g.y2 - g.y1, len = dx * dx + dy * dy, u = len ? Math.max(0, Math.min(1, ((x - g.x1) * dx + (y - g.y1) * dy) / len)) : 0;
        if (Math.hypot(x - (g.x1 + u * dx), y - (g.y1 + u * dy)) <= 6) hit = d.id;
      } else if (x >= Math.min(g.x1, g.x2) - 4 && x <= Math.max(g.x1, g.x2) + 4 && y >= Math.min(g.y1, g.y2) - 4 && y <= Math.max(g.y1, g.y2) + 4) hit = d.id;
    }
    if (hit !== DRAW.sel) { DRAW.sel = hit; drawUI(); CH.redraw(); }
  }
{% endraw %}
