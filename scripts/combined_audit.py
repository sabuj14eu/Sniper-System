"""v5.86 — the COMBINED MARKET CONTEXT audit: eleven-plus cases through the
pure rule, each printed INPUTS → COMBINED STATE → REASON.

    python -m scripts.combined_audit

The same CASES are asserted by tests/test_combined_context_586.py, so what
this prints is what the suite proves. No database, no network."""
from __future__ import annotations

import sys

from app.services.combined_context import BEARISH, BULLISH, MIXED, NEUTRAL, UNKNOWN, combine, inp


def _facts(struct: str, bias: str | None, ema: str | None, fresh_bias: bool = True):
    s_dir = BULLISH if struct == "HH/HL" else BEARISH if struct == "LH/LL" else NEUTRAL
    out = [inp("structure 1h", "RESPONSE", s_dir, struct, "closed-bar swing structure", counts=s_dir in (BULLISH, BEARISH),
               why_not=f"structure {struct} points nowhere")]
    if bias:
        b = BULLISH if bias == "bullish" else BEARISH
        out.append(inp("measured bias", "FACT", b, "LIVE" if fresh_bias else "STALE", "v18 council push", counts=fresh_bias,
                       why_not="bias STALE — invalid on the market clock"))
    if ema:
        out.append(inp("EMA200 1h", "RESPONSE", BULLISH if ema == "UP" else BEARISH, f"{ema} · TREND", "price vs EMA200", counts=True))
    return out


def _ctx(dxy=UNKNOWN, us10y=UNKNOWN):
    return [inp("DXY", "CONTEXT", dxy, "LIVE" if dxy != UNKNOWN else "NOT TRACKED", "USD up is conventionally a headwind for gold",
                why_not="convention, not validated"),
            inp("US10Y", "CONTEXT", us10y, "LIVE" if us10y != UNKNOWN else "NOT TRACKED", "yields up conventionally weigh on gold",
                why_not="convention, not validated"),
            inp("OIL", "CONTEXT", UNKNOWN, "NOT TRACKED", "OIL is not tracked", why_not="not tracked")]


def _plan(direction=None, status="NONE", order_type=None):
    return {"status": status, "direction": direction, "order_type": order_type}


def _news(active=False, validated=False, vdir=UNKNOWN, polarity="NONE", corroborated="—", n=0, state="LOW"):
    return {"active": active, "validated": validated, "validated_direction": vdir, "polarity": polarity,
            "corroborated": corroborated, "n": n, "state": state, "freshness_min": None}


NO_MT5 = {"state": "NONE", "detail": "no exposure (heartbeat 2 min)"}
CASES = [
    {"name": "normal market / no major news",
     "inputs": _facts("HH/HL", "bullish", "UP") + _ctx(), "plan": _plan(), "news": _news(),
     "war": {"state": "NONE", "detail": "geo QUIET"}, "macro": {"active": False, "validated": False, "title": ""},
     "expect": {"state": "ALIGNED", "direction": BULLISH, "label": "BULLISH / ALIGNED"}},
    {"name": "CPI released hot (fact) — effect not validated",
     "inputs": _facts("HH/HL", "bullish", "UP") + _ctx(dxy=BULLISH), "plan": _plan(), "news": _news(),
     "war": {"state": "NONE", "detail": "geo QUIET"},
     "macro": {"active": True, "validated": False, "title": "CPI y/y", "figure": "actual 3.1 vs previous 3.0"},
     "expect": {"state": "ALIGNED", "direction": BULLISH, "label": "BULLISH / ALIGNED WITH UNKNOWN MACRO EFFECT"}},
    {"name": "PCE released — effect not validated, DXY bullish is context only",
     "inputs": _facts("LH/LL", "bearish", "DOWN") + _ctx(dxy=BULLISH, us10y=BULLISH), "plan": _plan(), "news": _news(),
     "war": {"state": "NONE", "detail": "geo QUIET"},
     "macro": {"active": True, "validated": False, "title": "Core PCE m/m", "figure": "actual 0.3 vs previous 0.2"},
     "expect": {"state": "ALIGNED", "direction": BEARISH, "label": "BEARISH / ALIGNED WITH UNKNOWN MACRO EFFECT"}},
    {"name": "FOMC rate decision — macro fact + policy headlines, neither validated",
     "inputs": _facts("HH/HL", "bullish", "UP") + _ctx(dxy=BEARISH), "plan": _plan(),
     "news": _news(active=True, polarity="EVENT", corroborated="YES", state="HIGH"),
     "war": {"state": "NONE", "detail": "geo QUIET"},
     "macro": {"active": True, "validated": False, "title": "FOMC Statement", "figure": "rate held"},
     "expect": {"state": "ALIGNED", "direction": BULLISH, "label": "BULLISH / ALIGNED WITH UNKNOWN NEWS AND MACRO EFFECT"}},
    {"name": "NFP released — bearish facts, production SELL plan",
     "inputs": _facts("LH/LL", "bearish", "DOWN") + _ctx(dxy=BULLISH), "plan": _plan(BEARISH, "READY", "SELL LIMIT"),
     "news": _news(), "war": {"state": "NONE", "detail": "geo QUIET"},
     "macro": {"active": True, "validated": False, "title": "Non-Farm Employment Change", "figure": "actual 250K vs previous 180K"},
     "expect": {"state": "ALIGNED", "direction": BEARISH, "label": "BEARISH / ALIGNED WITH UNKNOWN MACRO EFFECT"}},
    {"name": "geopolitical / war headline — war never becomes BUY GOLD",
     "inputs": _facts("LH/LL", "bearish", "DOWN") + _ctx(), "plan": _plan(BEARISH, "READY", "SELL LIMIT"),
     "news": _news(active=True, polarity="RISK-OFF", corroborated="YES", state="HIGH"),
     "war": {"state": "ACTIVE", "detail": "geo ACTIVE · CONFLICT"}, "macro": {"active": False, "validated": False},
     "expect": {"state": "ALIGNED", "direction": BEARISH, "label": "BEARISH / ALIGNED WITH UNKNOWN NEWS AND WAR EFFECT"}},
    {"name": "conflicting facts + macro — structure up, bias down",
     "inputs": _facts("HH/HL", "bearish", "DOWN") + _ctx(dxy=BULLISH), "plan": _plan(),
     "news": _news(active=True, polarity="EVENT", corroborated="NO"), "war": {"state": "NONE", "detail": "geo QUIET"},
     "macro": {"active": True, "validated": False, "title": "CPI y/y"},
     "expect": {"state": "MIXED", "direction": UNKNOWN, "label": "MIXED WITH UNKNOWN NEWS AND MACRO EFFECT"}},
    {"name": "stale news — adds nothing, war UNKNOWN is shown not assumed",
     "inputs": _facts("HH/HL", "bullish", "UP") + _ctx(), "plan": _plan(),
     "news": _news(active=False, polarity=UNKNOWN, corroborated=UNKNOWN, state=UNKNOWN),
     "war": {"state": UNKNOWN, "detail": "feed dead"}, "macro": {"active": False, "validated": False},
     "expect": {"state": "ALIGNED", "direction": BULLISH, "label": "BULLISH / ALIGNED"}},
    {"name": "uncorroborated news — one publisher, still no direction",
     "inputs": _facts("LH/LL", "bearish", None) + _ctx(), "plan": _plan(),
     "news": _news(active=True, polarity="RISK-OFF", corroborated="NO", state="HIGH"),
     "war": {"state": "ACTIVE", "detail": "one report"}, "macro": {"active": False, "validated": False},
     "expect": {"state": "ALIGNED", "direction": BEARISH, "label": "BEARISH / ALIGNED WITH UNKNOWN NEWS AND WAR EFFECT"}},
    {"name": "validated event relationship (hypothetical n=120) — counts, no NEWS qualifier",
     "inputs": _facts("LH/LL", "bearish", None) + _ctx()
               + [inp("validated news effect", "VALIDATED", BEARISH, "VALIDATED · n=120", "out-of-sample", counts=True)],
     "plan": _plan(), "news": _news(active=True, validated=True, vdir=BEARISH, polarity="RISK-OFF", corroborated="YES", n=120),
     "war": {"state": "ACTIVE", "detail": "geo ACTIVE"}, "macro": {"active": False, "validated": False},
     "expect": {"state": "ALIGNED", "direction": BEARISH, "label": "BEARISH / ALIGNED"}},
    {"name": "UNKNOWN event relationship — only one fact can count",
     "inputs": _facts("HH/HL", None, None) + _ctx(dxy=BULLISH), "plan": _plan(),
     "news": _news(active=True, polarity="RISK-OFF", corroborated="YES", state="HIGH"),
     "war": {"state": "ACTIVE", "detail": "geo ACTIVE"}, "macro": {"active": False, "validated": False},
     "expect": {"state": UNKNOWN, "direction": UNKNOWN, "label": "UNKNOWN WITH UNKNOWN NEWS AND WAR EFFECT"}},
    {"name": "CONFLICT — production BUY plan against bearish facts",
     "inputs": _facts("LH/LL", "bearish", "DOWN") + _ctx(), "plan": _plan(BULLISH, "READY", "BUY LIMIT"),
     "news": _news(), "war": {"state": "NONE", "detail": "geo QUIET"}, "macro": {"active": False, "validated": False},
     "expect": {"state": "CONFLICT", "direction": UNKNOWN, "label": "CONFLICT"}},
    {"name": "stale bias is not counted — bias STALE, structure + EMA still align",
     "inputs": _facts("HH/HL", "bearish", "UP", fresh_bias=False) + _ctx(), "plan": _plan(),
     "news": _news(), "war": {"state": "NONE", "detail": "geo QUIET"}, "macro": {"active": False, "validated": False},
     "expect": {"state": "ALIGNED", "direction": BULLISH, "label": "BULLISH / ALIGNED"}},
]


def run(case: dict) -> dict:
    return combine("GOLD", case["inputs"], case["plan"], case["news"], case["war"], case["macro"], NO_MT5, "NEW YORK")


def main() -> int:
    ok = True
    for c in CASES:
        r = run(c)
        ins = " · ".join(f"{i['name']}={i['direction'] if i['direction'] != UNKNOWN else i['state']}"
                         + ("" if i["counts"] else "†") for i in c["inputs"])
        extras = (f"plan={c['plan']['status']}{'/' + c['plan']['direction'] if c['plan'].get('direction') else ''} · "
                  f"news={'active' if c['news']['active'] else 'none'}/{c['news']['polarity']}/corr {c['news']['corroborated']}"
                  f"/validated {c['news']['validated']} · war={c['war']['state']} · macro={'released' if c['macro'].get('active') else 'none'}")
        good = all(r[k] == v for k, v in c["expect"].items())
        ok &= good
        print(f"{'PASS' if good else 'FAIL'} · {c['name']}")
        print(f"  INPUTS   {ins}")
        print(f"           {extras}")
        print(f"  STATE    {r['label']}")
        print(f"  REASON   {r['why']}")
        print(f"  SAYS     {r['conclusion']}")
        print()
    print("† = shown, not counted (UNKNOWN / context / stale)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
