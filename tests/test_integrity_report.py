"""`scripts/integrity_readonly.sql` stays SELECT-only and knows the real vocabularies; `scripts/integrity_report.py`
lists, read-only, the rows the SQL cannot judge (the alias map lives in Python)."""
import re
from datetime import timedelta
from pathlib import Path

from app.database import SessionLocal
from app.models.trading import MT5Account, Signal, Trade
from app.models.user import utcnow

SQL = Path(__file__).resolve().parents[1] / "scripts" / "integrity_readonly.sql"


def test_the_sql_file_is_select_only_and_knows_the_vocabularies():
    from app.routers.webhooks import KNOWN_SIGNAL_STATUSES

    raw = SQL.read_text()
    # comments first (no comment line of this file carries a quote that would open a literal), then literals
    code = "\n".join(line for line in raw.splitlines() if not line.lstrip().startswith("--"))
    text = re.sub(r"'(?:[^']|'')*'", "''", code)
    statements = [s.strip() for s in text.split(";") if s.strip()]
    assert len(statements) >= 24
    for s in statements:
        assert s.upper().startswith("SELECT"), s[:80]
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|ALTER|DROP|CREATE|TRUNCATE|GRANT|COPY)\b", text, re.I)
    assert not re.search(r"password_enc|key_hash|code_hash|bot_token_enc", text)
    listed = re.search(r"'Q11d[^\n]*\n\s*FROM signals WHERE status NOT IN \(([^)]*)\)", raw).group(1)
    assert {w.strip(" '") for w in listed.split(",")} == set(KNOWN_SIGNAL_STATUSES)      # "closed" is vocabulary
    assert "system NOT IN ('v18', 'v7')" not in raw                                     # mt5 and NQ-EA are senders
    text = raw
    assert "Q18a" in text or "'Q18' ||" in text


def test_the_report_lists_wrong_symbol_links_on_canonical_names_and_changes_nothing(client, capsys):
    from scripts import integrity_report

    db = SessionLocal()
    try:
        acc = db.query(MT5Account).order_by(MT5Account.id).first()
        now = utcnow()
        gold = Signal(signal_id="IREP-GOLD", system="v18", symbol="GOLD", direction="BUY", entry=100.0, sl=101.0,
                      raw_payload={}, fired_at=now + timedelta(hours=3))
        db.add(gold)
        db.flush()

        def t(ticket, symbol, **kw):
            row = Trade(user_id=acc.user_id, account_id=acc.id, ticket=ticket, symbol=symbol, direction="BUY",
                        entry_price=100.0, signal_id=gold.id, **kw)
            db.add(row)
            db.flush()
            return row.id

        wrong = t("IREP-1", "SILVER")
        alias = t("IREP-2", "XAUUSD")
        back = t("IREP-3", "GOLD", status="closed", open_time=now, close_time=now - timedelta(minutes=5))
        db.commit()
        before = (db.query(Trade).count(), db.query(Signal).count())
        assert integrity_report.main([]) == 0
        out = capsys.readouterr().out
        assert "READ-ONLY" in out
        line = next(x for x in out.splitlines() if f"trades.id {wrong} " in x)
        assert "SILVER" in line and "GOLD" in line and "IREP-GOLD" in line
        assert f"trades.id {alias} " not in out.split("close before open")[0]       # an alias is the same instrument
        assert "same instrument under another stored name" in out
        assert f"trades.id {back} " in out.split("close before open")[1]
        assert "STRICTLY" in out and "close_time EQUAL to open_time" in out
        assert "FUTURE_DATED" in out and "STOP_WRONG_SIDE" in out and "IREP-GOLD" in out
        assert (db.query(Trade).count(), db.query(Signal).count()) == before
        db.expire_all()
        assert db.get(Trade, wrong).signal_id == gold.id                            # the existing link is not rewritten
    finally:
        db.query(Trade).filter(Trade.ticket.like("IREP-%")).delete(synchronize_session=False)
        db.query(Signal).filter(Signal.signal_id == "IREP-GOLD").delete(synchronize_session=False)
        db.commit()
        db.close()
