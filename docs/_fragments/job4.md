## JOB 4, first build -- strategy logic: the v2 lane engines (auto-v2, scalp-v2, session-v2, swing-v2)

MIGRATION NOTE: NONE. No schema change. v2 rows live in `lane_observations` under their own engine names; their
reading uses the five lane-resolve-v2 columns that scripts/migrate_resolve_v2.py (5.248) already added. Recording
needs those columns (it records nothing and logs a warning if they are missing).

- NEW `app/services/lanes_v2.py`. Each v2 lane is its v1 twin with exactly two declared differences: structure read
  by `structure.classify_v2` (flat top = one swing; equal high is not a lower high) and the row's session word by
  `market_time.session_of_v3` (Sunday evening is not WEEKEND). v1 functions are CALLED, not edited (`tf_candidate`,
  `autonomous_candidate`, `_rules`, `distance_note`); only a v1 STRUCTURE refusal can become a setup; every other
  gate, level, stop, target, R:R floor and horizon is v1's. Hash pins of the frozen sources: tests/test_lanes_v2.py.
- RECORDING IS OFF BY DEFAULT: `BB_LANES_V2_RECORD=true` (setting `lanes_v2_record`) turns it on; off, the sweeper
  step `record_all_v2` returns before any query. Idempotent per (symbol, engine, closed bar).
- SCORING: a v2 trade row is stored with `outcome = PENDING_V2` and `ruleset = lane-resolve-v2`, so the frozen v1
  sweep (it only touches outcome == 'PENDING') never scores it. The ONLY reading is lane-resolve-v2 in the
  outcome_v2 columns, with the v1 twin's horizon (12/24/48/120 h). The v1 `outcome` of a v2 row stays PENDING_V2.
- DISPLAY (Part B): the desk page's verdict-board payload gains a NEW key `v2_lanes` (added by `routers.intel._desk_verdict_board`, cached 5 min; `desk.verdict_board` itself is unchanged) and a box listing each v2 engine x setup class as
  its own row (n < 20 = luck, ~100 to judge, CANNOT SEPARATE first-class), never pooled with v1; /evidence gains a
  section `lane_v2`. The 'v1 beside v2' table and the Phase-1 tape (`/api/v1/evidence/lanes`) list v1 engines only.
  No v1 headline number changes.
- PART C: new desk-payload key `entry_state` on every lane candidate (`desk.price_vs_entry`, rule
  price-vs-entry-v1): PAST / AHEAD / UNKNOWN / NOT_APPLICABLE, with `beyond_stop` and `r_if_filled`. The old keys
  (`distance`, `live_distance`) are unchanged.
- TESTS: tests/test_structure_v2.py and tests/test_session_clock_v3.py asserted "wired into nothing"; they now name
  lanes_v2.py as the one allowed caller.
- FENCE (review): every v1 reader of `lane_observations` that had no engine filter is now limited to the four v1
  engines (`lane_words.LANE_ENGINES`): desk.distance_confounders / fill_rate_by_distance, the seven
  evidence_integrity readers, adaptive_profile.symbol_card, workspace.radar_rows, lane_cells.compute /
  compute_plans, source_cards (_plan_rows, _plans_proposed, last-written), market_behaviour.evidence,
  collector.coverage, plus scripts/outcome_replay.py, health_report.py, reply_witness.py; integrity_readonly.sql
  Q15a no longer counts PENDING_V2 as "outcome set but not evaluated". tests/test_lane_readers_fence.py.
