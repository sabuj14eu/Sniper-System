{% raw %}
  // ── TRADING TERMINAL · indicators: pure arithmetic on the chart's bars ───────────────────────────────────────
  // Every function takes arrays and gives arrays of the same length (null where a value does not exist yet).
  // Nothing here reads the network, nothing here is a signal, and nothing here can place an order.
  var TA = {
    sma: function (v, p) {
      var out = new Array(v.length).fill(null), s = 0;
      for (var i = 0; i < v.length; i++) { s += v[i]; if (i >= p) s -= v[i - p]; if (i >= p - 1) out[i] = s / p; }
      return out;
    },
    // EMA seeded with the simple average of its first p values.
    ema: function (v, p) {
      var out = new Array(v.length).fill(null), k = 2 / (p + 1), s = 0, e = null;
      for (var i = 0; i < v.length; i++) {
        if (i < p) { s += v[i]; if (i === p - 1) { e = s / p; out[i] = e; } }
        else { e = v[i] * k + e * (1 - k); out[i] = e; }
      }
      return out;
    },
    bb: function (v, p, k) {
      var mid = TA.sma(v, p), up = new Array(v.length).fill(null), lo = new Array(v.length).fill(null);
      for (var i = p - 1; i < v.length; i++) { var s = 0; for (var j = i - p + 1; j <= i; j++) s += (v[j] - mid[i]) * (v[j] - mid[i]); var sd = Math.sqrt(s / p); up[i] = mid[i] + k * sd; lo[i] = mid[i] - k * sd; }
      return {mid: mid, up: up, lo: lo};
    },
    // True range, smoothed the way Wilder did (the first value is a simple average).
    atr: function (b, p) {
      var out = new Array(b.length).fill(null), s = 0, a = null;
      for (var i = 0; i < b.length; i++) {
        var tr = i ? Math.max(b[i].high - b[i].low, Math.abs(b[i].high - b[i - 1].close), Math.abs(b[i].low - b[i - 1].close)) : b[i].high - b[i].low;
        if (i < p) { s += tr; if (i === p - 1) { a = s / p; out[i] = a; } } else { a = (a * (p - 1) + tr) / p; out[i] = a; }
      }
      return out;
    },
    rsi: function (v, p) {
      var out = new Array(v.length).fill(null), g = 0, l = 0;
      for (var i = 1; i < v.length; i++) {
        var d = v[i] - v[i - 1], u = d > 0 ? d : 0, dn = d < 0 ? -d : 0;
        if (i <= p) { g += u; l += dn; if (i === p) { g /= p; l /= p; out[i] = l === 0 ? 100 : 100 - 100 / (1 + g / l); } }
        else { g = (g * (p - 1) + u) / p; l = (l * (p - 1) + dn) / p; out[i] = l === 0 ? 100 : 100 - 100 / (1 + g / l); }
      }
      return out;
    },
    macd: function (v, f, s, g) {
      var ef = TA.ema(v, f), es = TA.ema(v, s), n = v.length, m = new Array(n).fill(null), first = -1, vals = [];
      for (var i = 0; i < n; i++) if (ef[i] != null && es[i] != null) { m[i] = ef[i] - es[i]; if (first < 0) first = i; vals.push(m[i]); }
      var sg = TA.ema(vals, g), sig = new Array(n).fill(null), hist = new Array(n).fill(null);
      for (var j = 0; j < vals.length; j++) if (sg[j] != null) { sig[first + j] = sg[j]; hist[first + j] = vals[j] - sg[j]; }
      return {macd: m, signal: sig, hist: hist};
    },
    // VWAP of the typical price, weighted by TICK volume (the only volume the broker gives), started again at
    // every server midnight (the bar's server time divided by 86400). Not drawn on D1 / W1.
    vwap: function (b) {
      var out = new Array(b.length).fill(null), day = null, pv = 0, vv = 0;
      for (var i = 0; i < b.length; i++) {
        var d = Math.floor(b[i].time / 86400); if (d !== day) { day = d; pv = 0; vv = 0; }
        var vol = b[i].volume > 0 ? b[i].volume : 0; pv += (b[i].high + b[i].low + b[i].close) / 3 * vol; vv += vol;
        out[i] = vv > 0 ? pv / vv : null;
      }
      return out;
    },
    supertrend: function (b, p, k) {
      var atr = TA.atr(b, p), n = b.length, line = new Array(n).fill(null), up = new Array(n).fill(null), fu = null, fl = null, dir = 1;
      for (var i = 0; i < n; i++) {
        if (atr[i] == null) continue;
        var mid = (b[i].high + b[i].low) / 2, ub = mid + k * atr[i], lb = mid - k * atr[i];
        if (fu == null) { fu = ub; fl = lb; dir = b[i].close >= mid ? 1 : -1; }
        else {
          var pc = b[i - 1].close, nfu = (ub < fu || pc > fu) ? ub : fu, nfl = (lb > fl || pc < fl) ? lb : fl;
          if (dir === 1 && b[i].close < nfl) dir = -1; else if (dir === -1 && b[i].close > nfu) dir = 1;
          fu = nfu; fl = nfl;
        }
        line[i] = dir === 1 ? fl : fu; up[i] = dir === 1;
      }
      return {line: line, up: up};
    },
    // STRUCTURE, on CLOSED bars only (the newest bar is still forming and is left out). The definitions are the
    // ones printed beside each study in the Indicators menu (STUDY_DEFS): this code and those words must agree.
    structure: function (b, n) {
      var m = b.length - 1, swings = [], breaks = [], sweeps = [], fvg = [], ob = [];
      var lastH = null, lastL = null, prevH = null, prevL = null, trend = 0, i, j, k;
      function pivot(i, hi) {
        for (var q = i - n; q <= i + n; q++) { if (q === i) continue; if (hi ? b[q].high >= b[i].high : b[q].low <= b[i].low) return false; }
        return true;
      }
      for (j = 0; j < m; j++) {
        var c = b[j].close;
        if (lastH && !lastH.broken) {
          if (c > lastH.price) { lastH.broken = true; breaks.push({i: j, time: b[j].time, dir: 1, type: trend === -1 ? 'CHoCH' : 'BOS', level: lastH.price}); trend = 1; }
          else if (!lastH.swept && b[j].high > lastH.price) { lastH.swept = true; sweeps.push({i: j, time: b[j].time, dir: 1, level: lastH.price}); }
        }
        if (lastL && !lastL.broken) {
          if (c < lastL.price) { lastL.broken = true; breaks.push({i: j, time: b[j].time, dir: -1, type: trend === 1 ? 'CHoCH' : 'BOS', level: lastL.price}); trend = -1; }
          else if (!lastL.swept && b[j].low < lastL.price) { lastL.swept = true; sweeps.push({i: j, time: b[j].time, dir: -1, level: lastL.price}); }
        }
        i = j - n;                                    // the bar that bar j confirms as a swing, when it is one
        if (i >= n) {
          if (pivot(i, true)) { prevH = lastH; lastH = {i: i, price: b[i].high, broken: false, swept: false}; swings.push({i: i, time: b[i].time, hi: true, price: b[i].high, label: prevH ? (b[i].high > prevH.price ? 'HH' : 'LH') : 'H'}); }
          if (pivot(i, false)) { prevL = lastL; lastL = {i: i, price: b[i].low, broken: false, swept: false}; swings.push({i: i, time: b[i].time, hi: false, price: b[i].low, label: prevL ? (b[i].low < prevL.price ? 'LL' : 'HL') : 'L'}); }
        }
      }
      for (i = 2; i < m; i++) {
        var z = null;
        if (b[i].low > b[i - 2].high) z = {dir: 1, top: b[i].low, bottom: b[i - 2].high};
        else if (b[i].high < b[i - 2].low) z = {dir: -1, top: b[i - 2].low, bottom: b[i].high};
        if (!z) continue;
        z.time = b[i - 1].time; z.filled = false;
        for (k = i + 1; k < m; k++) if (z.dir === 1 ? b[k].low <= z.bottom : b[k].high >= z.top) { z.filled = true; break; }
        fvg.push(z);
      }
      breaks.forEach(function (br) {
        for (var q = br.i - 1; q >= Math.max(0, br.i - 20); q--) {
          if (br.dir === 1 ? b[q].close < b[q].open : b[q].close > b[q].open) {
            var z = {dir: br.dir, top: b[q].high, bottom: b[q].low, time: b[q].time, broken: false};
            for (var w = br.i + 1; w < m; w++) if (br.dir === 1 ? b[w].close < z.bottom : b[w].close > z.top) { z.broken = true; break; }
            ob.push(z); break;
          }
        }
      });
      return {swings: swings, breaks: breaks, sweeps: sweeps, fvg: fvg, ob: ob};
    },
    // SUPPORT / RESISTANCE (5.311), on CLOSED bars only: the swing prices of `structure`, grouped. Unlike a swing or a
    // break, a level CAN CHANGE LATER: a new swing can join or bridge two groups, the newest ATR sets the distance,
    // and the last closed bar decides which side of the price a level is on. STUDY_DEFS.sr says so in words.
    sr: function (b, n, swings) {
      var m = b.length - 1; if (m < 15) return [];
      var a = TA.atr(b.slice(0, m), 14)[m - 1], ref = b[m - 1].close;
      if (!(a > 0)) return [];
      var pts = (swings || TA.structure(b, n).swings).slice().sort(function (x, y) { return x.price - y.price || x.time - y.time; }), out = [], g = [];
      function flush() {
        if (!g.length) return;
        var lo = g[0].price, hi = g[g.length - 1].price, t0 = g[0].time, t1 = g[0].time;
        g.forEach(function (p) { if (p.time < t0) t0 = p.time; if (p.time > t1) t1 = p.time; });
        var level = (lo + hi) / 2;
        out.push({kind: level < ref ? 'support' : 'resistance', level: level, low: lo, high: hi, touches: g.length, time: t0, last: t1,
                  strength: g.length >= 3 ? 'strong' : g.length === 2 ? 'normal' : 'weak'});
        g = [];
      }
      pts.forEach(function (p) { if (g.length && p.price - g[g.length - 1].price > 0.3 * a) flush(); g.push(p); });
      flush();
      return out;
    },
    // ZIGZAG (5.314): the swings of `structure`, in turn. Of two highs with no low between them the higher is kept (of
    // two lows the lower), so the LAST point can still move to a newer, more extreme swing of its own kind; every point
    // before the last is final. A bar that is both a swing high and a swing low counts as the high.
    zigzag: function (swings) {
      var out = [];
      (swings || []).slice().sort(function (a, c) { return a.i - c.i || (a.hi ? -1 : 1); }).forEach(function (w) {
        var last = out[out.length - 1], p = {i: w.i, time: w.time, hi: w.hi, price: w.price};
        if (!last) { out.push(p); return; }
        if (last.hi === w.hi) { if (w.hi ? w.price > last.price : w.price < last.price) out[out.length - 1] = p; return; }
        if (w.i === last.i) return;
        out.push(p);
      });
      return out;
    },
    // FIBONACCI (5.314): the retracement levels of the LAST ZigZag leg, from its end (0) back to its start (1).
    fib: function (zz) {
      if (!zz || zz.length < 2) return null;
      var a = zz[zz.length - 2], b = zz[zz.length - 1];
      if (!(a.price !== b.price)) return null;
      return {from: a, to: b, up: b.price > a.price,
              levels: [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1].map(function (r) { return {r: r, price: b.price + r * (a.price - b.price)}; })};
    },
    // THE FORMING LEG of the ZigZag (5.315): from its last CONFIRMED point to the most extreme price of the closed bars
    // after it. It is NOT confirmed and moves with every bar. `beyond`: a later bar traded past the last point, so that
    // point will move when a new swing of its kind is confirmed.
    zigzagLive: function (b, zz) {
      var m = b.length - 1; if (!zz || !zz.length) return null;
      var last = zz[zz.length - 1], best = null, beyond = false;
      for (var j = last.i + 1; j < m; j++) {
        if (last.hi ? b[j].high > last.price : b[j].low < last.price) beyond = true;
        var v = last.hi ? b[j].low : b[j].high;
        if (best === null || (last.hi ? v < best.price : v > best.price)) best = {i: j, time: b[j].time, price: v, hi: !last.hi};
      }
      return best ? {from: last, to: best, beyond: beyond} : null;
    },
    // ZIGZAG AS METATRADER DRAWS IT (5.320). Shyam, 31 Dec 2026: "this ZigZag line not work as like mt5 - zigzag colour
    // line because this one is my lovely indicator". This is the rule of MetaTrader 5's own "ZigZag Color" example
    // (Depth, Deviation in points, Backstep), step for step. It was written from the published rule; that file was not
    // open here and the line was NOT compared with a MetaTrader chart. Two things are MetaTrader's and not this page's
    // habit: it runs over ALL the bars, the forming one too, and it needs 100 bars. It starts at the first loaded bar
    // every time, which is what MetaTrader shows after a chart is opened anew.
    //   pass 1  a bar is a candidate LOW when its low is the lowest low of the last `depth` bars, that lowest is not the
    //           value found on the bar before, and the bar's low is within `dev` points of it; a HIGHER candidate low
    //           in the `back` bars before it is dropped. Candidate highs are the mirror.
    //   pass 2  from candidate to candidate in turn: while a HIGH is looked for, a lower candidate low REPLACES the
    //           last low; a candidate high (on a bar that is not also a candidate low) is the next point. And the mirror.
    // So the LAST point is never final: it moves until the opposite point appears. `moves` says so.
    zigzagMT: function (b, depth, dev, back, point) {
      var n = b.length, out = [], s, k, val, res;
      depth = Math.max(2, Math.min(500, depth | 0)); back = Math.max(1, Math.min(back | 0, depth - 1));
      dev = Math.max(0, +dev || 0) * (point > 0 ? point : 0);
      if (n < 100) return out;
      var hm = [], lm = [], pk = [], bt = [], lastLow = 0, lastHigh = 0;
      for (s = 0; s < n; s++) { hm.push(0); lm.push(0); pk.push(0); bt.push(0); }
      for (s = depth - 1; s < n; s++) {
        val = b[s].low; for (k = s - 1; k > s - depth && k >= 0; k--) if (b[k].low < val) val = b[k].low;
        if (val === lastLow) val = 0;
        else {
          lastLow = val;
          if (b[s].low - val > dev) val = 0;
          else for (k = back; k >= 1; k--) { res = lm[s - k]; if (res !== 0 && res > val) lm[s - k] = 0; }
        }
        lm[s] = b[s].low === val ? val : 0;
        val = b[s].high; for (k = s - 1; k > s - depth && k >= 0; k--) if (b[k].high > val) val = b[k].high;
        if (val === lastHigh) val = 0;
        else {
          lastHigh = val;
          if (val - b[s].high > dev) val = 0;
          else for (k = back; k >= 1; k--) { res = hm[s - k]; if (res !== 0 && res < val) hm[s - k] = 0; }
        }
        hm[s] = b[s].high === val ? val : 0;
      }
      var mode = 0, lh = 0, ll = 0, lhp = 0, llp = 0;                    // mode 1: a high is looked for; -1: a low
      for (s = depth - 1; s < n; s++) {
        if (mode === 0) {
          if (hm[s] !== 0) { lh = b[s].high; lhp = s; mode = -1; pk[s] = lh; }
          if (lm[s] !== 0) { ll = b[s].low; llp = s; mode = 1; bt[s] = ll; }
        } else if (mode === 1) {
          if (lm[s] !== 0 && lm[s] < ll && hm[s] === 0) { bt[llp] = 0; llp = s; ll = lm[s]; bt[s] = ll; }
          if (hm[s] !== 0 && lm[s] === 0) { lh = hm[s]; lhp = s; pk[s] = lh; mode = -1; }
        } else {
          if (hm[s] !== 0 && hm[s] > lh && lm[s] === 0) { pk[lhp] = 0; lhp = s; lh = hm[s]; pk[s] = lh; }
          if (lm[s] !== 0 && hm[s] === 0) { ll = lm[s]; llp = s; bt[s] = ll; mode = 1; }
        }
      }
      var prevH = null, prevL = null;
      for (s = 0; s < n; s++) {
        // one bar can be both only as the very first point; the low is the one the line goes on from, so it is kept
        if (bt[s] !== 0) { out.push({i: s, time: b[s].time, hi: false, price: bt[s], label: prevL == null ? 'L' : bt[s] < prevL ? 'LL' : 'HL'}); prevL = bt[s]; }
        else if (pk[s] !== 0) { out.push({i: s, time: b[s].time, hi: true, price: pk[s], label: prevH == null ? 'H' : pk[s] > prevH ? 'HH' : 'LH'}); prevH = pk[s]; }
      }
      if (out.length) out[out.length - 1].moves = true;
      return out;
    },
    // THE WALK (5.315): what the closed bars from..m-1 did to one level plan p {dir, entry, sl, tp1, tp2}. The PLAN's
    // own rules, word for word: the entry is a retest of the level; a stop and a target in one bar count as the stop;
    // no target is counted in the bar of the retest.
    // WAITING (entry not reached) -> VALID (reached; neither stop nor TP1 since) -> TP1 -> TP2, or STOPPED.
    // `miss` is the Plan's rule for a BREAK (price starts at the level): TP1 reached with no retest is MISSED. A setup
    // is a level price has LEFT: it starts beyond TP1 more often than not, so that rule is not asked of it and it waits.
    walk: function (b, from, m, p, miss) {
      var d = p.dir; p.state = 'WAITING'; p.touched = null; p.over = null;
      for (var j = Math.max(0, from); j < m; j++) {
        var hi = b[j].high, lo = b[j].low, first = false;
        if (p.touched === null) {
          if (d === 1 ? lo <= p.entry : hi >= p.entry) { p.touched = b[j].time; p.state = 'VALID'; first = true; }
          else if (miss && (d === 1 ? hi >= p.tp1 : lo <= p.tp1)) { p.state = 'MISSED'; p.over = b[j].time; break; }
          else continue;
        }
        if (d === 1 ? lo <= p.sl : hi >= p.sl) { p.state = 'STOPPED'; p.over = b[j].time; break; }
        if (first) continue;
        if (d === 1 ? hi >= p.tp2 : lo <= p.tp2) { p.state = 'TP2'; p.over = b[j].time; break; }
        if (p.state === 'VALID' && (d === 1 ? hi >= p.tp1 : lo <= p.tp1)) p.state = 'TP1';
      }
      return p;
    },
    // THE SETUPS (5.315), on CLOSED bars only. ONE rule shape for four studies, and no other: the entry is a RETEST of
    // the study's level; stop k.sl x ATR(14) beyond the entry, targets k.tp1 and k.tp2 x ATR(14), all fixed at the bar
    // the level was formed on; then `walk` moves the state. The level of each study:
    //   fvg  the NEWEST fair value gap: its edge nearest to price (top of a bullish gap -> BUY, bottom of a bearish -> SELL)
    //   ob   the order block of the NEWEST break that has one: the same edge of that candle
    //   lq   the NEWEST liquidity sweep: the swept level, traded the other way (a swept high -> SELL)
    //   fib  the 0.618 retracement of the LAST ZigZag leg, traded with the leg. It MOVES when the last point moves, and
    //        it is known only n bars after that point: `late` says the entry was reached before it was known.
    // `gone`: the gap was traded all the way through, or a bar closed through the block: the chart no longer draws it.
    // Support / resistance gives no setup: its levels can change later. Every setup is UNTESTED: no result is counted.
    setups: function (b, n, k, s) {
      var m = b.length - 1; if (m < 2 * n + 16) return null;
      s = s || TA.structure(b, n);
      var atr = TA.atr(b.slice(0, m), 14), at = {}, out = [], i, q, c;
      for (i = 0; i < m; i++) at[b[i].time] = i;
      function make(src, d, level, fi, more) {
        var a = atr[fi]; if (!(a > 0) || !(level > 0)) return null;
        var p = {src: src, side: d === 1 ? 'BUY' : 'SELL', dir: d, level: level, entry: level, sl: level - d * k.sl * a, tp1: level + d * k.tp1 * a, tp2: level + d * k.tp2 * a,
                 atr: a, since: b[fi].time, moves: false, late: false, gone: false};
        for (var x in more) p[x] = more[x];
        out.push(TA.walk(b, fi + 1, m, p, false)); return p;
      }
      var z = s.fvg.length ? s.fvg[s.fvg.length - 1] : null;
      if (z && at[z.time] != null && at[z.time] + 1 < m) make('fvg', z.dir, z.dir === 1 ? z.top : z.bottom, at[z.time] + 1, {top: z.top, bottom: z.bottom, gone: !!z.filled});
      for (q = s.breaks.length - 1, c = -1; q >= 0 && c < 0; q--) {
        var br = s.breaks[q];
        for (i = br.i - 1; i >= Math.max(0, br.i - 20) && c < 0; i--) if (br.dir === 1 ? b[i].close < b[i].open : b[i].close > b[i].open) c = i;
        if (c >= 0) {
          var gone = false; for (i = br.i + 1; i < m && !gone; i++) gone = br.dir === 1 ? b[i].close < b[c].low : b[i].close > b[c].high;
          make('ob', br.dir, br.dir === 1 ? b[c].high : b[c].low, br.i, {top: b[c].high, bottom: b[c].low, zoneTime: b[c].time, gone: gone});
        }
      }
      var sw = s.sweeps.length ? s.sweeps[s.sweeps.length - 1] : null;
      if (sw) make('lq', -sw.dir, sw.level, sw.i, {});
      var f = TA.fib(TA.zigzag(s.swings));
      if (f) {
        var e = f.to, p = make('fib', f.up ? 1 : -1, e.price + 0.618 * (f.from.price - e.price), e.i, {moves: true, known: e.i + n < m ? b[e.i + n].time : null, legFrom: f.from.price, legTo: e.price});
        if (p) p.late = p.touched !== null && (p.known === null || p.touched < p.known);
      }
      return {list: out, atr: atr[m - 1], k: k, lastClosed: b[m - 1].time, close: b[m - 1].close};
    },
    // SIGNALMESH (5.316), rule `signalmesh-pb-v1`, FROZEN: no number of it is a setting. It is the Pine sensor's
    // PULLBACK (the one signal type whose direction the record of 6 Dec 2026 found right more often than not, and
    // which lost by being ENTERED LATE with a market order), shown as a LIMIT plan from the bar it ARMS on:
    //   trend   H1 EMA20 above EMA50 with the H1 close above EMA20 (completed H1 bars only, built from the chart's
    //           own bars), AND the chart's swings (width 5) rising: the newest confirmed swing is an HH or an HL.
    //           The mirror for a SELL. With the trend only; without both there is no plan.
    //   level   the lowest low (BUY) / highest high (SELL) of the last 24 closed bars
    //   arm     entry = level + 0.15 x ATR(14) toward price; only when the close is 0.4 x ATR or more from the entry.
    //           Armed ONCE: every number is frozen at that bar.
    //   stop    1.5 x ATR beyond the LEVEL.  TP1 = 1.0 x ATR from the entry when the arming bar is in the Asia
    //           session (00:00 to 09:00 UTC), else 1.8 x ATR.  TP2 = 1.8 x that distance.
    //   states  WAITING (armed, entry not reached) -> VALID -> TP1 -> TP2, or STOPPED (the walk's rules: a stop and
    //           a target in one bar is the stop; no target in the bar of the touch). Before the touch a plan dies
    //           when the trend is no longer with it (CANCELLED) or after 90 bars (EXPIRED).
    // What is NOT the sensor's: the sensor uses three more levels (previous day, pivot, opening range), fires only
    // on a bar that touches AND closes back, and has a cooldown. Once a plan has reached TP1 the next one may arm
    // and takes its place. `off` = the broker's clock minus UTC: rows of [from (broker's clock), seconds], oldest
    // first, looked up PER BAR (a series can cross a season change), or one number of seconds. Without it the
    // session is NOT KNOWN and no plan is given. UNTESTED in this form: no result has been counted.
    signalmesh: function (b, tfSec, off) {
      var W = 5, LOOK = 24, FRONT = 0.15, ROOM = 0.4, SL = 1.5, EXP = 90, out = {rule: 'signalmesh-pb-v1', plan: null, last: null, h1: 'NONE', swing: 'NONE', why: ''};
      var m = b.length - 1;
      if (!(tfSec === 900 || tfSec === 1800 || tfSec === 3600)) { out.why = 'TIMEFRAME'; return out; }
      var offs = typeof off === 'number' && isFinite(off) ? [[null, off]] : Array.isArray(off) && off.length && off.every(function (r) { return Array.isArray(r) && typeof r[1] === 'number' && isFinite(r[1]); }) ? off : null;
      if (!offs) { out.why = 'NO CLOCK'; return out; }
      function offAt(t) { var s = offs[0][1]; for (var q = 1; q < offs.length; q++) { if (t >= offs[q][0]) s = offs[q][1]; else break; } return s; }
      if (m < 60) { out.why = 'FEW BARS'; return out; }
      var atr = TA.atr(b.slice(0, m), 14), s = TA.structure(b, W), i, j;
      // completed H1 bars from the chart's own closed bars: a bar reads the H1 bar BEFORE the one it is in
      var hk = [], hc = [], hq = new Array(m);
      for (j = 0; j < m; j++) { var key = Math.floor(b[j].time / 3600); if (!hk.length || hk[hk.length - 1] !== key) { hk.push(key); hc.push(b[j].close); } else hc[hc.length - 1] = b[j].close; hq[j] = hk.length - 1; }
      var e20 = TA.ema(hc, 20), e50 = TA.ema(hc, 50);
      function h1(j) { var q = hq[j] - 1; if (q < 0 || e50[q] === null || e20[q] === null) return 0; return e20[q] > e50[q] && hc[q] > e20[q] ? 1 : e20[q] < e50[q] && hc[q] < e20[q] ? -1 : 0; }
      var sw = s.swings.slice().sort(function (x, y) { return x.i - y.i; }), sp = 0, st = 0;
      function need(p) { var risk = Math.abs(p.entry - p.sl), rew = Math.abs(p.tp1 - p.entry); return risk + rew > 0 ? risk / (risk + rew) * 100 : null; }
      var p = null, hNow = 0, sNow = 0, start = -1;
      for (j = 0; j < m; j++) {
        while (sp < sw.length && sw[sp].i + W <= j) { var lab = sw[sp].label; if (lab === 'HH' || lab === 'HL') st = 1; else if (lab === 'LH' || lab === 'LL') st = -1; sp++; }
        var hb = h1(j), dir = hb === 1 && st === 1 ? 1 : hb === -1 && st === -1 ? -1 : 0, ended = false;
        hNow = hb; sNow = st;
        if (j < LOOK || !(atr[j] > 0) || hq[j] < 1 || e50[hq[j] - 1] === null) continue;
        if (start < 0) start = j;
        var hi = b[j].high, lo = b[j].low;
        if (p && p.touched === null) {
          if (p.dir === 1 ? lo <= p.entry : hi >= p.entry) {
            p.touched = b[j].time; p.state = 'VALID';
            if (p.dir === 1 ? lo <= p.sl : hi >= p.sl) { p.state = 'STOPPED'; p.over = b[j].time; }
          } else if (dir !== p.dir) { p.state = 'CANCELLED'; p.over = b[j].time; }
          else if (j - p.armedI > EXP) { p.state = 'EXPIRED'; p.over = b[j].time; }
        } else if (p) {
          if (p.dir === 1 ? lo <= p.sl : hi >= p.sl) { p.state = 'STOPPED'; p.over = b[j].time; }
          else if (p.dir === 1 ? hi >= p.tp2 : lo <= p.tp2) { p.state = 'TP2'; p.over = b[j].time; }
          else if (p.state === 'VALID' && (p.dir === 1 ? hi >= p.tp1 : lo <= p.tp1)) { p.state = 'TP1'; ended = true; }   // the next plan may arm from the NEXT bar
        }
        if (p && p.over !== null) { out.last = p; p = null; ended = true; }
        if ((!p || p.state === 'TP1') && !ended && dir !== 0) {
          var level = null;
          for (i = j - LOOK + 1; i <= j; i++) { var v = dir === 1 ? b[i].low : b[i].high; if (level === null || (dir === 1 ? v < level : v > level)) level = v; }
          var a = atr[j], c = b[j].close, entry = level + dir * FRONT * a;
          if ((dir === 1 ? level < c : level > c) && dir * (c - entry) >= ROOM * a) {
            if (p) { p.over = b[j].time; out.last = p; }             // a plan that reached TP1 gives its place to the next one
            var hour = Math.floor((b[j].time - offAt(b[j].time)) / 3600) % 24; if (hour < 0) hour += 24;
            var asia = hour < 9, mult = asia ? 1.0 : 1.8;
            p = {side: dir === 1 ? 'BUY' : 'SELL', dir: dir, level: level, entry: entry, sl: level - dir * SL * a, tp1: entry + dir * mult * a, tp2: entry + dir * mult * 1.8 * a,
                 atr: a, mult: mult, asia: asia, armed: b[j].time, armedI: j, state: 'WAITING', touched: null, over: null};
            p.need = need(p);
          }
        }
      }
      out.plan = p; out.h1 = hNow === 1 ? 'UP' : hNow === -1 ? 'DOWN' : 'NONE'; out.swing = sNow === 1 ? 'UP' : sNow === -1 ? 'DOWN' : 'NONE';
      out.lastClosed = b[m - 1].time; out.close = b[m - 1].close; out.h1bars = hc.length;
      if (start < 0) out.why = 'FEW BARS';
      else if (!p) out.why = out.h1 === 'NONE' ? 'NO H1 TREND' : out.swing !== out.h1 ? 'SWINGS DISAGREE' : 'NO ROOM';
      return out;
    },
    // THE PLAN (5.313), on CLOSED bars only: one BUY plan and one SELL plan, by fixed rules. It is DISPLAY: nothing
    // here sends, sizes or decides an order, and nothing here has been tested on results. STUDY_DEFS.plan says in
    // words what this computes: the two must agree. k = {sl, tp1, tp2}, distances in ATR(14).
    //   * The side of the LAST break (BOS / CHoCH) has a plan that is CONFIRMED by that break: entry at the broken
    //     level, stop and targets from the ATR of the breaking bar. Those numbers never change afterwards; the bars
    //     after the break only move its state forward (CONFIRMED -> IN PLAY -> TP1 -> TP2 / STOPPED, or MISSED).
    //   * Every other plan WAITS for a bar to CLOSE beyond the newest swing no bar has closed beyond yet. Its numbers
    //     are a preview with the newest ATR and DO change, until the break fixes them.
    plan: function (b, n, k, s) {
      var m = b.length - 1; if (m < 2 * n + 16) return null;
      s = s || TA.structure(b, n);
      var atr = TA.atr(b.slice(0, m), 14), aNow = atr[m - 1], lastBr = s.breaks.length ? s.breaks[s.breaks.length - 1] : null;
      function nums(d, level, a) { return {entry: level, sl: level - d * k.sl * a, tp1: level + d * k.tp1 * a, tp2: level + d * k.tp2 * a, atr: a}; }
      function open(d) {                                // the newest swing on that side, when no bar has closed beyond it
        for (var i = s.swings.length - 1; i >= 0; i--) {
          var w = s.swings[i]; if (w.hi !== (d === 1)) continue;
          for (var q = s.breaks.length - 1; q >= 0; q--) if (s.breaks[q].dir === d && s.breaks[q].level === w.price && s.breaks[q].i > w.i) return null;
          return w;
        }
        return null;
      }
      function waiting(d, before) {
        var w = open(d), p = {side: d === 1 ? 'BUY' : 'SELL', dir: d, before: before || null};
        if (!w || !(aNow > 0)) { p.state = 'NO LEVEL'; return p; }
        var x = nums(d, w.price, aNow); p.state = 'WAIT'; p.level = w.price; p.levelTime = w.time; p.preview = true;
        p.entry = x.entry; p.sl = x.sl; p.tp1 = x.tp1; p.tp2 = x.tp2; p.atr = x.atr;
        return p;
      }
      function confirmed(d) {
        var a = atr[lastBr.i]; if (!(a > 0)) return null;
        var x = nums(d, lastBr.level, a), p = {side: d === 1 ? 'BUY' : 'SELL', dir: d, state: 'CONFIRMED', level: lastBr.level, since: lastBr.time, type: lastBr.type,
                                             entry: x.entry, sl: x.sl, tp1: x.tp1, tp2: x.tp2, atr: a, preview: false, touched: null, over: null};
        for (var j = lastBr.i + 1; j < m; j++) {
          var hi = b[j].high, lo = b[j].low, first = false;
          if (p.touched === null) {
            if (d === 1 ? lo <= p.entry : hi >= p.entry) { p.touched = b[j].time; p.state = 'IN PLAY'; first = true; }
            else if (d === 1 ? hi >= p.tp1 : lo <= p.tp1) { p.state = 'MISSED'; p.over = b[j].time; break; }
            else continue;
          }
          if (d === 1 ? lo <= p.sl : hi >= p.sl) { p.state = 'STOPPED'; p.over = b[j].time; break; }   // stop and target in one bar: the stop is counted
          if (first) continue;                             // in the bar of the retest a target is not counted: which came first is not known
          if (d === 1 ? hi >= p.tp2 : lo <= p.tp2) { p.state = 'TP2'; p.over = b[j].time; break; }
          if (p.state === 'IN PLAY' && (d === 1 ? hi >= p.tp1 : lo <= p.tp1)) p.state = 'TP1';
        }
        return p;
      }
      function side(d) {
        if (lastBr && lastBr.dir === d) {
          var c = confirmed(d);
          if (c && c.over === null) return c;
          var w = waiting(d, c ? c.state : null);
          return w.state === 'WAIT' || !c ? w : c;
        }
        return waiting(d, null);
      }
      var buy = side(1), sell = side(-1), live = {CONFIRMED: 1, 'IN PLAY': 1, TP1: 1};
      return {buy: buy, sell: sell, head: live[buy.state] ? 'BUY' : live[sell.state] ? 'SELL' : 'WAIT', atr: aNow, k: k,
              lastBreak: lastBr, lastClosed: b[m - 1].time, close: b[m - 1].close};
    }
  };
  // The exact definition of every structure study, as the code above computes it. {n} is the swing width.
  var STUDY_DEFS = {
    sw: 'Swing high: a closed bar whose high is above the highs of the {n} bars before it and the {n} bars after it (so it is known only {n} bars late). Swing low: the mirror. HH / LH: a swing high above / not above the swing high before it. HL / LL: a swing low not below / below the swing low before it.',
    bos: 'A closed bar that CLOSES beyond the newest swing high or low (each swing counts once). BOS: the break goes the same way as the break before it, or it is the first one. CHoCH: it goes the other way.',
    fvg: 'Fair value gap: three closed bars in a row where the low of the third is above the high of the first (bullish) or the high of the third is below the low of the first (bearish). The box is the gap between them. Only gaps no later bar has traded all the way through are drawn.',
    ob: 'Order block (simple): for every BOS / CHoCH, the last candle that closed against the break, at most 20 bars before the breaking bar; the box is that candle\'s high and low. It is removed when a later bar closes through its far side.',
    lq: 'Liquidity sweep: the first bar whose wick goes beyond the newest swing high or low and which CLOSES back inside it (a close beyond is a break, not a sweep).',
    zz: 'ZigZag: one line through the swing highs and lows above (width {n}), in turn. Of two swing highs with no swing low between them the higher is kept; of two lows the lower. Every point is a CONFIRMED swing, so the line ends {n} bars or more before the newest bar. Its last point can still move to a newer, more extreme swing of the same kind; the points before it never move. Solid line and a tick: confirmed. The DASHED leg with a question mark runs from the last confirmed point to the most extreme price since: it is NOT confirmed and moves with every bar.',
    zzm: 'ZigZag as MetaTrader draws it: the rule of MetaTrader 5\'s own "ZigZag Color" indicator with Depth {d}, Deviation {v} points and Backstep {s}, calculated in this browser on the bars of THIS chart (this account\'s broker), the forming bar too. A low is a candidate when it is the lowest low of the last {d} bars and the bar is within {v} points of it; a higher candidate low in the {s} bars before it is dropped; highs are the mirror. The line goes from candidate to candidate in turn: while it waits for a high, a lower candidate low REPLACES the last low, and the other way round. Blue leg: up. Red leg: down. HH / LH: a high above / not above the high before it. HL / LL: a low not below / below the low before it. THE LAST POINT IS NOT FINAL: it moves to a more extreme price until the opposite point appears (dashed leg, question mark), as the line in MetaTrader redraws. So a low is never known at the moment it is made, and the line looks better in the past than it could have been traded. On made-up series the point before the last changed too in 4 of 19,200 added bars. It needs 100 bars and starts at the first loaded bar, as MetaTrader after a chart is opened anew. Written from the published rule and NOT compared with a MetaTrader chart: where the two differ on the same symbol and timeframe, that is a fault here.',
    fib: 'Fibonacci: the retracement levels 0.236, 0.382, 0.5, 0.618 and 0.786 of the LAST ZigZag leg, measured from the end of the leg (0) back to its start (1). The levels move when a new swing is confirmed. They are arithmetic on two swing prices: nothing here says price will turn at one of them.',
    sm: 'SignalMesh (rule signalmesh-pb-v1, fixed: none of its numbers is a setting). A with-trend pullback, shown as a LIMIT plan before price reaches the level. Trend: on completed H1 bars EMA20 is above EMA50 and the H1 close is above EMA20, AND the chart\'s swings (width 5) are rising; the mirror for a SELL; with the trend only. Level: the lowest low (BUY) or highest high (SELL) of the last 24 closed bars. Entry: the level plus 0.15 x ATR(14) toward price, armed only when price is 0.4 x ATR or more away, and then frozen. Stop: 1.5 x ATR beyond the level. TP1: 1.0 x ATR from the entry when it armed in the Asia session (00:00 to 09:00 UTC), else 1.8 x ATR; TP2: 1.8 times that distance. WAITING: the entry has not been reached. VALID: it was reached, and neither the stop nor TP1 since. A waiting plan is CANCELLED when the trend is no longer with it and EXPIRED after 90 bars; once a plan has reached TP1, the next one may take its place. The trend words in the line are the trend NOW. "needs N % wins" is arithmetic on the plan\'s own stop and TP1: the share of wins at which it neither earns nor loses, before costs. Why this rule: in the record of 6 Dec 2026 this kind of signal was the one whose direction was right more often than not, and it lost by being entered late with a market order. Whether a limit at this entry does better is NOT measured: UNTESTED, no result has been counted. Shown on M15, M30 and H1, and only for a broker whose clock against UTC is known. On M15 the H1 averages are built from the chart\'s 500 bars (about 125 H1 bars), so they can differ a little from a chart with a longer history. Display only, never an order.',
    setups: 'Setups: one line for each study that is switched on, never an order. ONE rule for all of them: the entry is a RETEST of the study\'s level (fair value gap: the edge of the newest gap; order block: the edge of the newest block; sweep: the swept level, traded the other way; Fibonacci: the 0.618 level of the last ZigZag leg, traded with the leg), the stop is {sl} x ATR(14) beyond the entry, the targets are {tp1} and {tp2} x ATR(14), fixed at the bar the level was formed on. WAITING: the entry has not been reached. VALID: it was reached, and neither the stop nor TP1 has been reached since. Then TP1, TP2 or STOPPED. A setup stands on the NEWEST level of its study: when the study shows a newer one, the line is of the newer one and starts again. VALID says the rule\'s condition is met; it does NOT say the trade wins. Closed bars only. UNTESTED: no result of any of these rules has been counted. Support / resistance gives no setup, because its levels can change later.',
    plan: 'Plan: two conditional plans, never an order. The side of the last BOS / CHoCH is CONFIRMED by that closed bar: entry at the broken level (a retest), stop {sl} x ATR(14) beyond it, targets {tp1} and {tp2} x ATR(14), all fixed at the breaking bar. After that the bars only move its state: CONFIRMED (no retest yet), IN PLAY (price came back to the entry), TP1, TP2, STOPPED, or MISSED (the first target was reached with no retest). A bar that touches the stop and a target counts as the stop; in the bar of the retest no target is counted. The other side WAITS for a bar to CLOSE beyond the newest swing high (BUY) or swing low (SELL) that no bar has closed beyond; a wick is not enough. A waiting plan\'s numbers are a preview with the newest ATR and change until the break fixes them. Fixed rules, no AI. UNTESTED: nobody has counted whether these plans win.',
    news: 'News: the events the platform\'s calendar holds for this asset, drawn as a circle under the bar of their time (red: high impact, orange: medium, grey: low). The calendar is in UTC and the chart is in the broker\'s clock: an event is placed by the rule "New York + 7 hours", and only for a broker that rule was measured on. An event that is still to come is placed by counting bars from the last one, so a market break in between puts it too far right; its exact time is in the note. No circle does not mean no news: when the calendar holds nothing after now, what is coming is UNKNOWN.',
    sr: 'Support / resistance: the swing highs and lows above (width {n}), grouped when the next one is within 0.3 x ATR(14) of the one before it. One swing: weak. Two: normal. Three or more: strong. A level below the close of the last closed bar is support, above it resistance. Up to 8 are drawn: most touches first, then nearest to the price. THESE LEVELS CAN CHANGE LATER: a new swing can join a level or merge two, the ATR moves the distance, and a level changes side when price closes through it.'
  };
{% endraw %}
