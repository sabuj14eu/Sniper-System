-- integrity_readonly.sql — READ-ONLY integrity probe for the brotherbot Postgres database.
-- SELECT statements only: no DDL, no writes, no credential columns (password_enc, key_hash, code hashes are never read).
-- Every result row is (label, n, example). n = 0 is the clean answer unless the label starts with "INFO".
-- Run (suggested; forces the session read-only as a second lock):
--   docker compose exec -T -e PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=120000' db \
--     psql -U brotherbot -d brotherbot -X -P pager=off -f - < integrity_readonly.sql
-- WHAT THIS CANNOT SEE: every check here compares the database with itself. A series that is uniformly
-- shifted in time (the 1-hour-late weeks) passes all of it. Only the MT5 comparison is an outside witness.
-- Cost notes: [W]=bounded by a time window, [S]=small table, [FULL]=one sequential pass over candles (slow on a big table).

-- ───────────────────────── Q01 [S] are the uniqueness rules the models declare really in THIS database?
-- (create_all never adds an index to an existing table; a missing row here means the rule is Python-only on the box)
SELECT 'Q01 unique index (n=1 means MISSING): ' || e.tbl || '.' || e.idx AS label,
       CASE WHEN i.indexname IS NULL THEN 1 ELSE 0 END AS n,
       COALESCE(i.indexdef, 'NOT FOUND') AS example
FROM (VALUES ('candles','uq_candle'), ('signals','ix_signals_signal_id'), ('trades','uq_trade_ticket'),
             ('market_bias','ix_market_bias_symbol'), ('lane_observations','uq_lane_obs_bar'),
             ('macro_reactions','uq_macro_reaction'), ('quarantined_rows','uq_quarantined_row'),
             ('session_candidates','ix_session_candidates_artifact_id'), ('spread_samples','uq_spread_sample'),
             ('signal_attributions','uq_signal_attribution')) AS e(tbl, idx)
LEFT JOIN pg_indexes i ON i.schemaname = 'public' AND i.tablename = e.tbl AND i.indexname = e.idx
                      AND i.indexdef LIKE 'CREATE UNIQUE%'
ORDER BY 1;

-- Q01b: indexes that exist only after their tool's explicit last step (never created at start-up). INFO.
SELECT 'Q01b INFO optional unique index present (1 = yes): ' || e.tbl || '.' || e.idx AS label,
       CASE WHEN i.indexname IS NULL THEN 0 ELSE 1 END AS n,
       COALESCE(i.indexdef, 'not created — ' || e.how) AS example
FROM (VALUES ('mt5_accounts', 'uq_mt5_account_user_server_login', 'scripts.dedupe_account_twins --create-index user'),
             ('mt5_accounts', 'uq_mt5_account_server_login', 'scripts.dedupe_account_twins --create-index global'),
             ('economic_events', 'uq_economic_event', 'scripts.dedupe_reaction_twins --create-index events'))
     AS e(tbl, idx, how)
LEFT JOIN pg_indexes i ON i.schemaname = 'public' AND i.tablename = e.tbl AND i.indexname = e.idx
ORDER BY 1;

-- ───────────────────────── Q02 [S] foreign keys present per table (0 on trades/signal_events = orphans are possible)
SELECT 'Q02 INFO foreign keys on ' || t.tbl AS label, COUNT(c.conname) AS n,
       COALESCE(string_agg(c.conname, ', ' ORDER BY c.conname), 'NONE') AS example
FROM (VALUES ('trades'), ('signal_events'), ('mt5_accounts'), ('session_candidates'), ('audit_logs'),
             ('event_reactions'), ('macro_reactions'), ('decision_events'), ('executor_states')) AS t(tbl)
LEFT JOIN pg_constraint c ON c.contype = 'f' AND c.conrelid = to_regclass('public.' || t.tbl)
GROUP BY t.tbl ORDER BY 1;

-- ───────────────────────── Q03 [S/W] duplicate natural keys
SELECT 'Q03a signals: duplicate signal_id' AS label, COUNT(*) AS n, MIN(signal_id)::text AS example
FROM (SELECT signal_id FROM signals GROUP BY signal_id HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03b signals: same pine_signal_id + system + symbol on >1 row (Python-only dedupe, 48h window)',
       COUNT(*), MIN(k)
FROM (SELECT (raw_payload->>'pine_signal_id') || ' / ' || system || ' / ' || symbol AS k
      FROM signals WHERE COALESCE(raw_payload->>'pine_signal_id', '') <> ''
      GROUP BY raw_payload->>'pine_signal_id', system, symbol HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03c trades: duplicate (user_id, account_id, ticket), ticket set', COUNT(*), MIN(k)
FROM (SELECT 'ticket ' || ticket || ' account ' || COALESCE(account_id::text, 'NULL') AS k
      FROM trades WHERE ticket <> '' GROUP BY user_id, account_id, ticket HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03d trades: same ticket on MORE THAN ONE account row (one broker deal counted twice)', COUNT(*), MIN(k)
FROM (SELECT 'ticket ' || ticket || ' accounts ' || string_agg(DISTINCT COALESCE(account_id::text, 'NULL'), ',') AS k
      FROM trades WHERE ticket <> '' GROUP BY ticket HAVING COUNT(DISTINCT COALESCE(account_id, -1)) > 1) d
UNION ALL
SELECT 'Q03e mt5_accounts: same login on >1 row (any user/server)', COUNT(*), MIN(k)
FROM (SELECT 'login ' || login || ' ids ' || string_agg(id::text, ',' ORDER BY id) AS k
      FROM mt5_accounts GROUP BY login HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03f mt5_accounts: same (server, login) on >1 row', COUNT(*), MIN(k)
FROM (SELECT 'login ' || login || ' @ ' || lower(server) || ' ids ' || string_agg(id::text, ',' ORDER BY id) AS k
      FROM mt5_accounts GROUP BY lower(server), login HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03g economic_events: duplicate (title, currency, event_time)', COUNT(*), MIN(k)
FROM (SELECT title || ' @ ' || event_time::text AS k
      FROM economic_events GROUP BY title, currency, event_time HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03h economic_events: same title+currency twice within 30 min (the Python near-duplicate rule)', COUNT(*),
       MIN(k)
FROM (SELECT a.title || ' ids ' || a.id || ',' || b.id AS k
      FROM economic_events a JOIN economic_events b
        ON b.title = a.title AND b.currency = a.currency AND b.id > a.id
       AND b.event_time BETWEEN a.event_time - interval '30 minutes' AND a.event_time + interval '30 minutes') d
UNION ALL
-- Q03i: more than one row per key is BY DESIGN when a macro leg became measurable later (the recorder writes a
-- newer row and never edits the old one) — so this line is INFO. Q03i2 is the fault: the SAME measurement twice.
SELECT 'Q03i INFO event_reactions: (event_id, asset, ruleset) keys with more than one row (includes superseded history, by design)', COUNT(*), MIN(k)
FROM (SELECT 'event ' || event_id || ' ' || asset || ' ' || ruleset AS k
      FROM event_reactions GROUP BY event_id, asset, ruleset HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03i2 event_reactions: EXTRA rows identical to another row of their key in every column but id and created_at',
       COALESCE(SUM(c - 1), 0), MIN(k)
FROM (SELECT COUNT(*) AS c, 'event ' || event_id || ' ' || asset || ' ' || ruleset AS k
      FROM event_reactions r
      GROUP BY event_id, asset, ruleset, (to_jsonb(r) - 'id' - 'created_at') HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03j decision_events (90d): same (signal_ref, status, event_time) twice', COUNT(*), MIN(k)
FROM (SELECT signal_ref || ' ' || status AS k
      FROM decision_events
      WHERE signal_ref <> '' AND event_time IS NOT NULL AND created_at > now() - interval '90 days'
      GROUP BY signal_ref, status, event_time HAVING COUNT(*) > 1) d
UNION ALL
-- Q03j2: which of those twins `scripts/dedupe_decision_twins.py` can see. It removes only rows that carry an
-- identity (executor_outcome by ticket, backfill by ts, a v7 decision_id); "no identity" rows are never touched.
SELECT 'Q03j2 INFO decision_events (90d) twins of Q03j by identity: ' || d.ident, COUNT(*), MIN(d.k)
FROM (SELECT signal_ref || ' ' || status AS k,
             CASE WHEN bool_or(COALESCE(raw_payload->>'signal_id', '') = '') THEN 'no identity (tool never touches)'
                  WHEN bool_and(raw_payload->>'kind' = 'executor_outcome') THEN 'executor_outcome (tool covers)'
                  WHEN bool_and(COALESCE(raw_payload->>'backfill', 'false') NOT IN ('false', '', 'null', '0')) THEN 'backfill (tool covers)'
                  WHEN bool_and(COALESCE(raw_payload->>'decision_id', '') <> '') THEN 'decision_id (tool covers when the ids are equal)'
                  WHEN bool_or(raw_payload->>'kind' = 'executor_outcome' OR COALESCE(raw_payload->>'decision_id', '') <> ''
                               OR COALESCE(raw_payload->>'backfill', 'false') NOT IN ('false', '', 'null', '0')) THEN 'mixed'
                  ELSE 'no identity (tool never touches)' END AS ident
      FROM decision_events
      WHERE signal_ref <> '' AND event_time IS NOT NULL AND created_at > now() - interval '90 days'
      GROUP BY signal_ref, status, event_time HAVING COUNT(*) > 1) d
GROUP BY d.ident
UNION ALL
SELECT 'Q03k market_bias: duplicate symbol, or two rows differing only by letter case', COUNT(*), MIN(k)
FROM (SELECT upper(symbol) AS k FROM market_bias GROUP BY upper(symbol) HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03l lane_observations (30d): duplicate (symbol, engine, bar_ts)', COUNT(*), MIN(k)
FROM (SELECT symbol || ' ' || engine || ' ' || bar_ts::text AS k
      FROM lane_observations WHERE bar_ts > now() - interval '30 days'
      GROUP BY symbol, engine, bar_ts HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q03m quarantined_rows: duplicate (batch, source_table, source_pk)', COUNT(*), MIN(k)
FROM (SELECT batch || ' ' || source_table || ' ' || source_pk AS k
      FROM quarantined_rows GROUP BY batch, source_table, source_pk HAVING COUNT(*) > 1) d;

-- ───────────────────────── Q04 [W] candles (30d): duplicate key, and the "shifted twin" (same OHLCV exactly 1h apart)
SELECT 'Q04a candles (30d): duplicate (symbol, tf, ts)' AS label, COUNT(*) AS n, MIN(k) AS example
FROM (SELECT symbol || ' ' || tf || ' ' || ts::text AS k
      FROM candles WHERE ts > now() - interval '30 days'
      GROUP BY symbol, tf, ts HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Q04b candles (30d): identical open/high/low/close/volume stored again exactly 3600 s later (volume > 0)',
       COUNT(*), MIN(a.symbol || ' ' || a.tf || ' ' || a.ts::text || ' ids ' || a.id || ',' || b.id)
FROM candles a JOIN candles b
  ON b.symbol = a.symbol AND b.tf = a.tf AND b.ts = a.ts + interval '1 hour'
 AND b.open = a.open AND b.high = a.high AND b.low = a.low AND b.close = a.close AND b.volume = a.volume
WHERE a.ts > now() - interval '30 days' AND a.volume > 0 AND a.high > a.low
UNION ALL
SELECT 'Q04c candles (30d): symbol names differing only by letter case or blanks', COUNT(*), MIN(k)
FROM (SELECT string_agg(DISTINCT symbol, ' | ') AS k
      FROM candles WHERE ts > now() - interval '30 days'
      GROUP BY upper(btrim(symbol)) HAVING COUNT(DISTINCT symbol) > 1) d
UNION ALL
SELECT 'Q04d candles (30d): timeframe label outside 1m/5m/15m/30m/1h/4h/1d', COUNT(*), MIN(symbol || ' ' || tf)
FROM candles WHERE ts > now() - interval '30 days' AND tf NOT IN ('1m','5m','15m','30m','1h','4h','1d');

-- ───────────────────────── Q05 orphaned rows [S] (trades, signals and journal tables are small)
SELECT 'Q05a trades: account_id points at no mt5_accounts row' AS label, COUNT(*) AS n, MIN(t.id)::text AS example
FROM trades t WHERE t.account_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM mt5_accounts a WHERE a.id = t.account_id)
UNION ALL
SELECT 'Q05b trades: account_id IS NULL (trade attached to no account)', COUNT(*), MIN(id)::text
FROM trades WHERE account_id IS NULL
UNION ALL
SELECT 'Q05c trades: signal_id points at no signals row', COUNT(*), MIN(t.id)::text
FROM trades t WHERE t.signal_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM signals s WHERE s.id = t.signal_id)
UNION ALL
SELECT 'Q05d trades: user_id points at no users row', COUNT(*), MIN(t.id)::text
FROM trades t WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.id = t.user_id)
UNION ALL
SELECT 'Q05e trades: trade.user_id differs from its account''s user_id', COUNT(*), MIN(t.id)::text
FROM trades t JOIN mt5_accounts a ON a.id = t.account_id WHERE a.user_id <> t.user_id
UNION ALL
-- Q05f compares the stored names only. XAUUSD against GOLD would count here and is one instrument: the alias
-- map lives in Python. `python -m scripts.integrity_report` lists these rows on canonical names.
SELECT 'Q05f trades: linked signal is for ANOTHER symbol (stored names only, the alias-aware list is scripts.integrity_report)', COUNT(*), MIN(t.id)::text
FROM trades t JOIN signals s ON s.id = t.signal_id WHERE upper(s.symbol) <> upper(t.symbol)
UNION ALL
SELECT 'Q05g signal_events: signal_id points at no signals row', COUNT(*), MIN(e.id)::text
FROM signal_events e WHERE NOT EXISTS (SELECT 1 FROM signals s WHERE s.id = e.signal_id)
UNION ALL
SELECT 'Q05h mt5_accounts: user_id points at no users row', COUNT(*), MIN(a.id)::text
FROM mt5_accounts a WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.id = a.user_id)
UNION ALL
SELECT 'Q05i session_candidates: council_signal_id points at no signals row', COUNT(*), MIN(c.id)::text
FROM session_candidates c
WHERE c.council_signal_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM signals s WHERE s.id = c.council_signal_id)
UNION ALL
SELECT 'Q05j event_reactions: event_id points at no economic_events row (no FK by design; reaction to a removed event)',
       COUNT(*), MIN(r.id)::text
FROM event_reactions r WHERE NOT EXISTS (SELECT 1 FROM economic_events e WHERE e.id = r.event_id)
UNION ALL
SELECT 'Q05k macro_reactions: event_id points at no economic_events row (no FK)', COUNT(*), MIN(r.id)::text
FROM macro_reactions r WHERE NOT EXISTS (SELECT 1 FROM economic_events e WHERE e.id = r.event_id)
UNION ALL
SELECT 'Q05l event_reactions: stored event_time differs from the event row''s time now (event was re-timed after measuring)',
       COUNT(*), MIN(r.id)::text
FROM event_reactions r JOIN economic_events e ON e.id = r.event_id WHERE e.event_time <> r.event_time
UNION ALL
SELECT 'Q05m INFO decision_events (90d): signal_ref set but no signals row with that signal_id', COUNT(*), MIN(d.id)::text
FROM decision_events d
WHERE d.signal_ref <> '' AND d.created_at > now() - interval '90 days'
  AND NOT EXISTS (SELECT 1 FROM signals s WHERE s.signal_id = d.signal_ref)
UNION ALL
SELECT 'Q05n executor_states: account_login matches no mt5_accounts.login', COUNT(*), MIN(x.id)::text
FROM executor_states x
WHERE x.account_login <> '' AND NOT EXISTS (SELECT 1 FROM mt5_accounts a WHERE a.login = x.account_login)
UNION ALL
SELECT 'Q05o INFO quarantined_rows: archived trade/signal whose id exists again in the live table (restored, or id reused)',
       COUNT(*), MIN(q.id)::text
FROM quarantined_rows q
WHERE (q.source_table = 'trades'  AND EXISTS (SELECT 1 FROM trades t  WHERE t.id = q.source_pk))
   OR (q.source_table = 'signals' AND EXISTS (SELECT 1 FROM signals s WHERE s.id = q.source_pk));

-- ───────────────────────── Q06 [W] candles, last 30 days: value and clock sanity (one pass over the window)
SELECT v.label, v.n, v.example
FROM (
  SELECT
    COUNT(*) FILTER (WHERE high < low)                                              AS hl_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text) FILTER (WHERE high < low)           AS hl_x,
    COUNT(*) FILTER (WHERE open > high OR open < low OR close > high OR close < low) AS oc_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text)
        FILTER (WHERE open > high OR open < low OR close > high OR close < low)     AS oc_x,
    COUNT(*) FILTER (WHERE LEAST(open, high, low, close) <= 0)                      AS zp_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text) FILTER (WHERE LEAST(open, high, low, close) <= 0) AS zp_x,
    COUNT(*) FILTER (WHERE 'NaN'::float8 IN (open, high, low, close)
                        OR 'Infinity'::float8 IN (open, high, low, close))          AS nan_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text)
        FILTER (WHERE 'NaN'::float8 IN (open, high, low, close)
                   OR 'Infinity'::float8 IN (open, high, low, close))               AS nan_x,
    COUNT(*) FILTER (WHERE volume < 0 OR spread < 0)                                AS neg_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text) FILTER (WHERE volume < 0 OR spread < 0) AS neg_x,
    COUNT(*) FILTER (WHERE ts > now())                                              AS fut_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text) FILTER (WHERE ts > now())           AS fut_x,
    COUNT(*) FILTER (WHERE ts <= now() AND ts + make_interval(secs => p.sec) > now()) AS form_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text)
        FILTER (WHERE ts <= now() AND ts + make_interval(secs => p.sec) > now())    AS form_x,
    COUNT(*) FILTER (WHERE p.sec <= 3600 AND (EXTRACT(EPOCH FROM ts))::bigint % p.sec <> 0) AS grid_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text)
        FILTER (WHERE p.sec <= 3600 AND (EXTRACT(EPOCH FROM ts))::bigint % p.sec <> 0)      AS grid_x,
    COUNT(*) FILTER (WHERE source = '')                                             AS src_n,
    MIN(symbol || ' ' || tf || ' ' || ts::text) FILTER (WHERE source = '')          AS src_x
  FROM candles c
  JOIN (VALUES ('1m',60),('5m',300),('15m',900),('30m',1800),('1h',3600),('4h',14400),('1d',86400)) AS p(ptf, sec)
    ON p.ptf = c.tf
  WHERE c.ts > now() - interval '30 days'
) s
CROSS JOIN LATERAL (VALUES
  ('Q06a candles (30d): high < low',                                             s.hl_n,   s.hl_x),
  ('Q06b candles (30d): open or close outside high..low',                        s.oc_n,   s.oc_x),
  ('Q06c candles (30d): zero or negative price',                                 s.zp_n,   s.zp_x),
  ('Q06d candles (30d): NaN or infinite price',                                  s.nan_n,  s.nan_x),
  ('Q06e candles (30d): negative volume or spread',                              s.neg_n,  s.neg_x),
  ('Q06f candles: ts in the FUTURE',                                             s.fut_n,  s.fut_x),
  ('Q06g candles: bar still forming (ts + timeframe > now) — closed-bar rule',   s.form_n, s.form_x),
  ('Q06h candles (30d): 1m..1h ts off the UTC timeframe grid',                   s.grid_n, s.grid_x),
  ('Q06i candles (30d): blank source (provenance unknown)',                      s.src_n,  s.src_x)
) AS v(label, n, example);

-- ───────────────────────── Q07 [W] candles 4h/1d grid, last 180 days: which UTC offsets the bars sit on.
-- A correct EET/EEST broker series has TWO residues over a year (one per season); more per symbol, or a
-- residue used by a handful of bars, is the suspect. This lists the distribution; it does not judge it.
SELECT 'Q07 INFO candles (180d) ' || tf || ' bars opening at +' ||
       ((EXTRACT(EPOCH FROM ts))::bigint % CASE tf WHEN '4h' THEN 14400 ELSE 86400 END) / 60 || ' min on the grid' AS label,
       COUNT(*) AS n,
       COUNT(DISTINCT symbol) || ' symbols, e.g. ' || MIN(symbol) || ' ' || MIN(ts)::text AS example
FROM candles
WHERE tf IN ('4h', '1d') AND ts > now() - interval '180 days'
GROUP BY tf, (EXTRACT(EPOCH FROM ts))::bigint % CASE tf WHEN '4h' THEN 14400 ELSE 86400 END
ORDER BY tf, n DESC;

-- ───────────────────────── Q08 [W] gaps in the 24/7 symbols (BTC, ETH), last 30 days, per timeframe.
-- n = bars missing against a continuous clock; example = bars present, number of holes, the widest hole.
-- A broker's crypto feed can pause for maintenance; a hole is a line to read, not proof of a fault.
SELECT 'Q08 gaps (30d) ' || g.symbol || ' ' || g.tf AS label,
       COALESCE(SUM(g.missing) FILTER (WHERE g.missing > 0), 0)::bigint AS n,
       COUNT(*) || ' bars, ' || COUNT(*) FILTER (WHERE g.missing > 0) || ' holes, widest ' ||
       COALESCE(MAX(g.missing), 0) || ' bars before ' ||
       COALESCE((ARRAY_AGG(g.ts::text ORDER BY g.missing DESC NULLS LAST))[1], '-') AS example
FROM (
  SELECT c.symbol, c.tf, c.ts,
         ((EXTRACT(EPOCH FROM c.ts) - EXTRACT(EPOCH FROM LAG(c.ts) OVER (PARTITION BY c.symbol, c.tf ORDER BY c.ts)))
            / p.sec)::bigint - 1 AS missing
  FROM candles c
  JOIN (VALUES ('1m',60),('5m',300),('15m',900),('30m',1800),('1h',3600),('4h',14400),('1d',86400)) AS p(tf, sec)
    ON p.tf = c.tf
  WHERE c.symbol IN ('BTC', 'ETH') AND c.ts > now() - interval '30 days'
) g
GROUP BY g.symbol, g.tf
ORDER BY g.symbol, MIN(CASE g.tf WHEN '1m' THEN 1 WHEN '5m' THEN 2 WHEN '15m' THEN 3 WHEN '30m' THEN 4
                                 WHEN '1h' THEN 5 WHEN '4h' THEN 6 ELSE 7 END);

-- ───────────────────────── Q09 [W] candles per source, last 7 days (who wrote what)
SELECT 'Q09 INFO candles (7d) source = ' || CASE WHEN source = '' THEN '(blank)' ELSE source END AS label,
       COUNT(*) AS n,
       COUNT(DISTINCT symbol) || ' symbols, ' || COUNT(DISTINCT tf) || ' tfs, newest bar ' || MAX(ts)::text AS example
FROM candles WHERE ts > now() - interval '7 days'
GROUP BY source ORDER BY n DESC;

SELECT 'Q09b candles (7d): series (symbol, tf) written by MORE THAN ONE source' AS label, COUNT(*) AS n,
       MIN(k) AS example
FROM (SELECT symbol || ' ' || tf || ': ' || string_agg(DISTINCT source, ' | ') AS k
      FROM candles WHERE ts > now() - interval '7 days'
      GROUP BY symbol, tf HAVING COUNT(DISTINCT source) > 1) d;

-- ───────────────────────── Q10 [W] timeframes against each other, last 14 days: a 1h bar versus its four 15m bars.
-- Catches ONE timeframe shifted against another (the 15m-late / 1h-right weeks). Blind when both are shifted alike.
SELECT 'Q10 candles (14d): 1h high/low differs from its four 15m bars by more than 0.01 %' AS label,
       COUNT(*) AS n, MIN(x.symbol || ' ' || x.ts::text) AS example
FROM (
  SELECT h.symbol, h.ts, h.high, h.low, MAX(q.high) AS qh, MIN(q.low) AS ql
  FROM candles h JOIN candles q
    ON q.symbol = h.symbol AND q.tf = '15m' AND q.ts >= h.ts AND q.ts < h.ts + interval '1 hour'
  WHERE h.tf = '1h' AND h.ts > now() - interval '14 days'
  GROUP BY h.symbol, h.ts, h.high, h.low
  HAVING COUNT(*) = 4
) x
WHERE x.high > 0 AND (abs(x.high - x.qh) > x.high * 0.0001 OR abs(x.low - x.ql) > x.high * 0.0001);

-- ───────────────────────── Q11 [S] signals
SELECT 'Q11a signals: symbol blank or the literal NONE/NULL' AS label, COUNT(*) AS n, MIN(id)::text AS example
FROM signals WHERE symbol IS NULL OR btrim(symbol) = '' OR upper(symbol) IN ('NONE', 'NULL')
UNION ALL
SELECT 'Q11b signals: direction not BUY/SELL', COUNT(*), MIN(id)::text
FROM signals WHERE direction IS NULL OR direction NOT IN ('BUY', 'SELL')
UNION ALL
SELECT 'Q11c signals: signal_id blank', COUNT(*), MIN(id)::text FROM signals WHERE btrim(signal_id) = ''
UNION ALL
-- Q11d: the vocabulary is webhooks.KNOWN_SIGNAL_STATUSES. "closed" joined it in v4.18 (the v7 journal backfill);
-- the first version of this query did not know it and counted 18,300 legitimate rows.
SELECT 'Q11d signals: status outside pending/approved/rejected/cancelled/executed/closed', COUNT(*), MIN(status)
FROM signals WHERE status NOT IN ('pending', 'approved', 'rejected', 'cancelled', 'executed', 'closed')
UNION ALL
-- Q11e: `system` is what webhooks.normalize_system stores: 'v7', 'v18', 'mt5' (any label containing "mt5":
-- BSmt5, BS-MT5), and ANY OTHER sender label verbatim (NQ-EA, the NRTR EAs). It is an open vocabulary by design,
-- so only two things are faults: a blank label, and an MT5 spelling stored un-normalised (written before v5.132).
-- Q11k below lists every label with its count.
SELECT 'Q11e signals: system blank, or an MT5 label stored un-normalised (not "mt5")', COUNT(*), MIN(system)
FROM signals WHERE system IS NULL OR btrim(system) = '' OR (lower(system) LIKE '%mt5%' AND system <> 'mt5')
UNION ALL
SELECT 'Q11f signals: created_at or fired_at in the future', COUNT(*), MIN(id)::text
FROM signals WHERE created_at > now() + interval '5 minutes' OR fired_at > now() + interval '5 minutes'
UNION ALL
SELECT 'Q11g signals: fired_at more than 5 min AFTER the platform heard it (sender clock)', COUNT(*), MIN(id)::text
FROM signals WHERE fired_at > created_at + interval '5 minutes'
UNION ALL
SELECT 'Q11h signals: stop on the wrong side of entry (BUY sl >= entry, SELL sl <= entry)', COUNT(*), MIN(id)::text
FROM signals WHERE entry IS NOT NULL AND sl IS NOT NULL
  AND ((direction = 'BUY' AND sl >= entry) OR (direction = 'SELL' AND sl <= entry))
UNION ALL
SELECT 'Q11i INFO signals approved/executed with no entry or no sl', COUNT(*), MIN(id)::text
FROM signals WHERE status IN ('approved', 'executed') AND (entry IS NULL OR sl IS NULL)
UNION ALL
SELECT 'Q11j INFO signals with no signal_events row at all (no timeline)', COUNT(*), MIN(s.id)::text
FROM signals s WHERE NOT EXISTS (SELECT 1 FROM signal_events e WHERE e.signal_id = s.id);

SELECT 'Q11k INFO signals by system = ' || CASE WHEN btrim(COALESCE(system, '')) = '' THEN '(blank)' ELSE system END
       || ' / status = ' || status AS label,
       COUNT(*) AS n, 'newest ' || MAX(created_at)::text AS example
FROM signals GROUP BY system, status ORDER BY system, status;

-- ───────────────────────── Q12 [S] trades
SELECT 'Q12a trades: closed with no close_time' AS label, COUNT(*) AS n, MIN(id)::text AS example
FROM trades WHERE status = 'closed' AND close_time IS NULL
UNION ALL
SELECT 'Q12b trades: close_time before open_time', COUNT(*), MIN(id)::text
FROM trades WHERE close_time IS NOT NULL AND close_time < open_time
UNION ALL
SELECT 'Q12c trades: open or pending but carrying a close_time', COUNT(*), MIN(id)::text
FROM trades WHERE status IN ('open', 'pending') AND close_time IS NOT NULL
UNION ALL
SELECT 'Q12d trades: closed with no exit_price', COUNT(*), MIN(id)::text
FROM trades WHERE status = 'closed' AND exit_price IS NULL
UNION ALL
-- Q12e: the vocabulary is api_v1.TradeReport.status (open|pending|closed|cancelled); nothing else can be posted.
SELECT 'Q12e trades: status outside open/pending/closed/cancelled', COUNT(*), MIN(status)
FROM trades WHERE status NOT IN ('open', 'pending', 'closed', 'cancelled')
UNION ALL
SELECT 'Q12f trades: direction not BUY/SELL', COUNT(*), MIN(id)::text FROM trades WHERE direction NOT IN ('BUY', 'SELL')
UNION ALL
SELECT 'Q12g trades: lots <= 0 or entry_price <= 0', COUNT(*), MIN(id)::text
FROM trades WHERE lots <= 0 OR entry_price <= 0
UNION ALL
SELECT 'Q12h trades: account-linked row with a blank ticket (escapes the unique index)', COUNT(*), MIN(id)::text
FROM trades WHERE account_id IS NOT NULL AND ticket = ''
UNION ALL
SELECT 'Q12i trades: open_time or close_time in the future', COUNT(*), MIN(id)::text
FROM trades WHERE open_time > now() + interval '5 minutes' OR close_time > now() + interval '5 minutes'
UNION ALL
SELECT 'Q12j trades: open/pending and not touched for 24 h (possible ghost row; updated_at NULL counts)', COUNT(*),
       MIN(id)::text
FROM trades WHERE status IN ('open', 'pending') AND COALESCE(updated_at, open_time) < now() - interval '24 hours'
UNION ALL
SELECT 'Q12k INFO trades: closed with profit exactly 0 and no commission/swap', COUNT(*), MIN(id)::text
FROM trades WHERE status = 'closed' AND profit = 0 AND commission = 0 AND swap = 0
UNION ALL
SELECT 'Q12l INFO trades: closed, with a ticket, linked to no signal (unattributed)', COUNT(*), MIN(id)::text
FROM trades WHERE status = 'closed' AND ticket <> '' AND signal_id IS NULL;

-- ───────────────────────── Q13 [S] trades per account — the journal as the database holds it (compare with MT5 history)
SELECT 'Q13 INFO account id ' || a.id || ' login ' || a.login || ' (' || a.account_name || ')' AS label,
       COUNT(t.id) AS n,
       'closed ' || COUNT(t.id) FILTER (WHERE t.status = 'closed') ||
       ', open ' || COUNT(t.id) FILTER (WHERE t.status = 'open') ||
       ', pending ' || COUNT(t.id) FILTER (WHERE t.status = 'pending') ||
       ', net ' || COALESCE(round((SUM(t.profit + t.commission + t.swap) FILTER (WHERE t.status = 'closed'))::numeric, 2), 0) ||
       ', last heartbeat ' || COALESCE(a.last_heartbeat_at::text, 'never') AS example
FROM mt5_accounts a LEFT JOIN trades t ON t.account_id = a.id
GROUP BY a.id, a.login, a.account_name, a.last_heartbeat_at
ORDER BY a.id;

-- ───────────────────────── Q14 [S] accounts, bias, calendar
SELECT 'Q14a mt5_accounts: blank login, server or broker' AS label, COUNT(*) AS n, MIN(id)::text AS example
FROM mt5_accounts WHERE btrim(login) = '' OR btrim(server) = '' OR btrim(broker) = ''
UNION ALL
SELECT 'Q14b mt5_accounts: status active but no heartbeat for 24 h (or never)', COUNT(*), MIN(id)::text
FROM mt5_accounts WHERE status = 'active' AND (last_heartbeat_at IS NULL OR last_heartbeat_at < now() - interval '24 hours')
UNION ALL
SELECT 'Q14c mt5_accounts: heartbeat in the future', COUNT(*), MIN(id)::text
FROM mt5_accounts WHERE last_heartbeat_at > now() + interval '5 minutes'
UNION ALL
SELECT 'Q14d market_bias: updated_at / council_as_of / spread_at in the future', COUNT(*), MIN(symbol)
FROM market_bias WHERE updated_at > now() + interval '5 minutes' OR council_as_of > now() + interval '5 minutes'
                    OR spread_at > now() + interval '5 minutes'
UNION ALL
SELECT 'Q14e market_bias: trend outside bullish/bearish/neutral', COUNT(*), MIN(symbol || '=' || trend)
FROM market_bias WHERE lower(trend) NOT IN ('bullish', 'bearish', 'neutral')
UNION ALL
SELECT 'Q14f INFO market_bias rows not updated for 24 h (stale = INVALID, Freshness Law)', COUNT(*), MIN(symbol)
FROM market_bias WHERE updated_at < now() - interval '24 hours'
UNION ALL
SELECT 'Q14g INFO candle symbols (7d) with no market_bias row', COUNT(*), MIN(c.symbol)
FROM (SELECT DISTINCT symbol FROM candles WHERE ts > now() - interval '7 days') c
WHERE NOT EXISTS (SELECT 1 FROM market_bias b WHERE b.symbol = c.symbol)
UNION ALL
SELECT 'Q14h economic_events: blank title or impact outside low/medium/high', COUNT(*), MIN(id)::text
FROM economic_events WHERE btrim(title) = '' OR lower(impact) NOT IN ('low', 'medium', 'high')
UNION ALL
SELECT 'Q14i INFO economic_events released in the last 14 d with no actual', COUNT(*), MIN(id)::text
FROM economic_events WHERE event_time BETWEEN now() - interval '14 days' AND now() AND actual IS NULL
UNION ALL
SELECT 'Q14j INFO economic_events in the last 14 d (all)', COUNT(*), MAX(event_time)::text
FROM economic_events WHERE event_time BETWEEN now() - interval '14 days' AND now();

-- ───────────────────────── Q15 [W] lanes / paper outcomes and candidates
SELECT 'Q15a lane_observations (90d): outcome set but evaluated_at NULL' AS label, COUNT(*) AS n, MIN(id)::text AS example
FROM lane_observations WHERE created_at > now() - interval '90 days' AND outcome NOT IN ('PENDING', 'PENDING_V2') AND evaluated_at IS NULL
UNION ALL
SELECT 'Q15b lane_observations (90d): evaluated before its own bar', COUNT(*), MIN(id)::text
FROM lane_observations WHERE created_at > now() - interval '90 days' AND evaluated_at < bar_ts
UNION ALL
SELECT 'Q15c lane_observations (90d): BUY/SELL without entry or sl', COUNT(*), MIN(id)::text
FROM lane_observations WHERE created_at > now() - interval '90 days' AND decision IN ('BUY', 'SELL')
                         AND (entry IS NULL OR sl IS NULL)
UNION ALL
SELECT 'Q15d lane_observations (90d): bar_ts in the future or after created_at', COUNT(*), MIN(id)::text
FROM lane_observations WHERE created_at > now() - interval '90 days'
                         AND (bar_ts > now() OR bar_ts > created_at + interval '5 minutes')
UNION ALL
SELECT 'Q15e lane_observations (90d): PENDING and older than 14 days (never resolved)', COUNT(*), MIN(id)::text
FROM lane_observations WHERE created_at BETWEEN now() - interval '90 days' AND now() - interval '14 days'
                         AND outcome = 'PENDING' AND decision IN ('BUY', 'SELL')
UNION ALL
SELECT 'Q15f INFO lane_observations born 25 Oct–1 Nov 2026 on 15m or lower (the clock-mismatch week; outcomes read shifted bars)',
       COUNT(*), MIN(id)::text
FROM lane_observations
WHERE bar_ts >= timestamptz '2026-10-25 00:00+00' AND bar_ts < timestamptz '2026-11-02 00:00+00'
  AND tf IN ('1m', '5m', '15m', '30m')
UNION ALL
SELECT 'Q15g session_candidates: direction not BUY/SELL or blank symbol', COUNT(*), MIN(id)::text
FROM session_candidates WHERE direction NOT IN ('BUY', 'SELL') OR btrim(symbol) = ''
UNION ALL
SELECT 'Q15h session_candidates: council_status decided but council_at NULL', COUNT(*), MIN(id)::text
FROM session_candidates WHERE council_status <> 'PENDING' AND council_at IS NULL
UNION ALL
SELECT 'Q15i decision_records: an outcome set but evaluated_at NULL', COUNT(*), MIN(id)::text
FROM decision_records
WHERE evaluated_at IS NULL AND (bot_outcome <> 'PENDING' OR ai_outcome <> 'PENDING' OR auto_outcome <> 'PENDING');

-- ───────────────────────── Q16 [S] append-only tables: holes in the id sequence (a deleted row leaves one)
-- A hole is not proof of a deletion (a rolled-back insert burns an id too); a large n is the thing to explain.
SELECT 'Q16 INFO id holes in ' || x.tbl AS label, (x.max_id - x.min_id + 1 - x.cnt) AS n,
       'rows ' || x.cnt || ', ids ' || x.min_id || '..' || x.max_id AS example
FROM (
  SELECT 'audit_logs' AS tbl, COUNT(*) AS cnt, COALESCE(MIN(id), 1) AS min_id, COALESCE(MAX(id), 0) AS max_id FROM audit_logs
  UNION ALL SELECT 'quarantined_rows', COUNT(*), COALESCE(MIN(id), 1), COALESCE(MAX(id), 0) FROM quarantined_rows
  UNION ALL SELECT 'signal_events',    COUNT(*), COALESCE(MIN(id), 1), COALESCE(MAX(id), 0) FROM signal_events
  UNION ALL SELECT 'signals',          COUNT(*), COALESCE(MIN(id), 1), COALESCE(MAX(id), 0) FROM signals
  UNION ALL SELECT 'trades',           COUNT(*), COALESCE(MIN(id), 1), COALESCE(MAX(id), 0) FROM trades
) x ORDER BY 1;

SELECT 'Q16b INFO quarantined_rows: ' || batch || ' / ' || source_table AS label, COUNT(*) AS n,
       MIN(quarantined_at)::text || ' by ' || MIN(actor) AS example
FROM quarantined_rows GROUP BY batch, source_table ORDER BY 1;

SELECT 'Q16c audit_logs (30d): blank actor or action' AS label, COUNT(*) AS n, MIN(id)::text AS example
FROM audit_logs WHERE created_at > now() - interval '30 days' AND (btrim(actor) = '' OR btrim(action) = '')
UNION ALL
SELECT 'Q16d audit_logs: created_at in the future', COUNT(*), MIN(id)::text
FROM audit_logs WHERE created_at > now() + interval '5 minutes'
UNION ALL
SELECT 'Q16e INFO audit_logs (30d): rows', COUNT(*), MAX(created_at)::text
FROM audit_logs WHERE created_at > now() - interval '30 days';

-- ───────────────────────── Q17 [FULL] the whole candle table, one sequential pass — run last, may take a while.
-- Per timeframe: rows, first and newest bar, and the all-time count of bars whose values cannot be a bar.
SELECT 'Q17 candles ALL-TIME ' || tf AS label,
       COUNT(*) FILTER (WHERE high < low OR open > high OR open < low OR close > high OR close < low
                           OR LEAST(open, high, low, close) <= 0 OR ts > now()) AS n,
       'rows ' || COUNT(*) || ', symbols ' || COUNT(DISTINCT symbol) || ', ' || MIN(ts)::text || ' .. ' || MAX(ts)::text AS example
FROM candles GROUP BY tf ORDER BY 1;

-- ───────────────────────── Q18 [FULL] candles, ALL TIME, per timeframe and per rule — a second sequential pass, run last.
-- The OHLC and grid rules are enforced in Python at the door (webhooks.upsert_candles_report) and by NO database
-- constraint. This block only COUNTS the rows that would violate each rule if it were one; it adds none.
--   a  high < low                      b  open or close outside low..high
--   c  a price that is zero or negative
--   d  ts off the grid: 1m..1h must sit on a whole multiple of the timeframe (UTC); 4h and 1d open on the broker's
--      clock (two legitimate offsets a year, see Q07), so for them only "not on a whole hour" is counted.
SELECT 'Q18' || v.rule || ' candles ALL-TIME ' || s.tf || ': ' || v.what AS label, v.n, v.example
FROM (
  SELECT c.tf,
    COUNT(*) FILTER (WHERE high < low)                                                AS a_n,
    MIN(symbol || ' ' || ts::text) FILTER (WHERE high < low)                          AS a_x,
    COUNT(*) FILTER (WHERE open > high OR open < low OR close > high OR close < low)  AS b_n,
    MIN(symbol || ' ' || ts::text)
        FILTER (WHERE open > high OR open < low OR close > high OR close < low)       AS b_x,
    COUNT(*) FILTER (WHERE LEAST(open, high, low, close) <= 0)                        AS c_n,
    MIN(symbol || ' ' || ts::text) FILTER (WHERE LEAST(open, high, low, close) <= 0)  AS c_x,
    COUNT(*) FILTER (WHERE (EXTRACT(EPOCH FROM ts))::bigint % LEAST(p.sec, 3600) <> 0) AS d_n,
    MIN(symbol || ' ' || ts::text)
        FILTER (WHERE (EXTRACT(EPOCH FROM ts))::bigint % LEAST(p.sec, 3600) <> 0)      AS d_x
  FROM candles c
  JOIN (VALUES ('1m',60),('5m',300),('15m',900),('30m',1800),('1h',3600),('4h',14400),('1d',86400)) AS p(ptf, sec)
    ON p.ptf = c.tf
  GROUP BY c.tf
) s
CROSS JOIN LATERAL (VALUES
  ('a', 'high < low',                              s.a_n, s.a_x),
  ('b', 'open or close outside low..high',         s.b_n, s.b_x),
  ('c', 'zero or negative price',                  s.c_n, s.c_x),
  ('d', 'ts off the timeframe grid',               s.d_n, s.d_x)
) AS v(rule, what, n, example)
ORDER BY s.tf, v.rule;

SELECT 'Q18e candles ALL-TIME: timeframe label outside 1m/5m/15m/30m/1h/4h/1d (not judged by Q18a-d)' AS label,
       COUNT(*) AS n, MIN(symbol || ' ' || tf) AS example
FROM candles WHERE tf NOT IN ('1m','5m','15m','30m','1h','4h','1d');
