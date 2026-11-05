"""STOCK HUNTER RESEARCH — the harness (5.186, research-v1). RESEARCH ONLY, by construction.

Reads the ledger (`sh_signals`, `sh_bars`, `sh_outcomes`) and the pre-registered registry
(`config/stock_hunter_research.yaml`); writes ONLY `sh_research_runs`, `sh_research_holdout_spends`
and `sh_data_manifests`. No module here imports the scanner's write paths, the alerts, the
lifecycle writer or any page; nothing here can create a signal, an alert, an order or an
instruction. The package walk test of 5162 covers this directory like the rest of the package.

Laws carried (CLAUDE.md Quant Lab Law; docs/STOCK_HUNTER_RESEARCH_DESIGN.md):
- the registry is the whole hypothesis space; a variant outside it is never run;
- populations are kept apart (candidates / qualified / filled / resolved);
- splits are chronological with an embargo; the FINAL HOLDOUT is spent once per experiment id,
  recorded with a UNIQUE key so a second spend is refused by the database;
- every number sits beside its n; below the Evidence Law floor the verdict is INCONCLUSIVE;
- costs are modelled in four passes and the delay is modelled, never wished away;
- "NO EDGE" is a successful outcome.
"""
from __future__ import annotations

RULE = "research-v1"
