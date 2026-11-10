"""v5.199 — the v7 reporter's IC Markets names land on the platform's canonical symbols.

Bot side, 2026-11-10: DE40, USTEC, US500, VIX_Z6, EURGBP, EURJPY, GBPJPY, ADAUSD, BNBUSD,
DOTUSD, XTIUSD, ETHUSD, XRPUSD, LTCUSD, SOLUSD plus the forex pairs and US30. A broker name
without an alias would open a second, silent series next to the canonical one (the v3.13
macro-ticker fault), so every name the reporter sends is asserted here, and the contract
suffix on dated futures is stripped before the lookup.
"""
from app.routers.webhooks import canonical_symbol


def test_reporter_names_fold_onto_canonical_symbols():
    expected = {
        "DE40": "GER40", "USTEC": "US100", "NAS100": "US100", "US500": "US500",
        "VIX_Z6": "VIX", "VIX_X6": "VIX", "DXY_Z6": "DXY",
        "EURGBP": "EURGBP", "EURJPY": "EURJPY", "GBPJPY": "GBPJPY",
        "ADAUSD": "ADA", "BNBUSD": "BNB", "DOTUSD": "DOT", "XTIUSD": "OIL",
        "ETHUSD": "ETH", "XRPUSD": "XRP", "LTCUSD": "LTC", "SOLUSD": "SOL",
        "XAUUSD": "GOLD", "XAGUSD": "SILVER", "BTCUSD": "BTC", "US30": "US30",
        "EURUSD": "EURUSD", "GBPUSD": "GBPUSD", "USDJPY": "USDJPY", "AUDUSD": "AUDUSD",
        "USDCAD": "USDCAD", "USDCHF": "USDCHF", "NZDUSD": "NZDUSD",
    }
    for broker, canonical in expected.items():
        assert canonical_symbol(broker) == canonical, broker
    # case and exchange prefixes never matter
    assert canonical_symbol("de40") == "GER40" and canonical_symbol("ICM:BNBUSD") == "BNB"
