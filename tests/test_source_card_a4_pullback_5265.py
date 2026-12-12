"""v5.265 — card A4 ("v7 · raw Pine mirror") reads the switch that decides it, not only the gate.

On 8 Dec 2026 the card said ARMED from 05:04 to 13:18 UTC while v7 traded nobody's PULLBACK: the heartbeat's
`source_gate` said `pine` (the door is open) and the second switch, `V7_PULLBACK_SYSTEMS`, was empty in the
running process. The card read one fact and printed a word that needs two. The bot window added the second
fact to the heartbeat as `pullback_systems` (v7 main 6becc8f, live 15:11:18 UTC; their notes D and E): a sorted
list of upper-cased senders, `[]` = nobody's, `"UNKNOWN"` = the bot could not read it, key absent = a bot older
than the key. Their words: absent is UNKNOWN — not OFF and not ARMED — and `paused: true` beside an armed
switch means "on, but stopped by the pause"."""
from __future__ import annotations

from datetime import datetime, timezone

NOW = datetime(2026, 12, 8, 15, 20, tzinfo=timezone.utc)
A4 = {"slot": "A4", "engine": "", "route": "pine_mirror"}


def _gate(**over):
    return {"state": "MEASURED", "mode": "pine", "age_s": 60, "at": NOW, "independent_engines": ["auto-live-v1"], **over}


def test_armed_needs_both_facts_the_gate_and_the_switch():
    from app.services.source_cards import PAUSE_KEY, PULLBACK_KEY, gate_words

    on = gate_words(A4, _gate(**{PULLBACK_KEY: ["BSV18"], PAUSE_KEY: False}), {})
    assert on["state"] == "ARMED" and "source_gate" in on["state_from"] and PULLBACK_KEY in on["state_from"]
    assert "source_gate=pine" in on["state_note"] and "BSV18" in on["state_note"] and "60 s old" in on["heartbeat"]
    # the sender's word is compared without its case: the bot upper-cases, the platform's constant is BSv18
    assert gate_words(A4, _gate(**{PULLBACK_KEY: ["bsv18", "OTHER"]}), {})["state"] == "ARMED"


def test_the_morning_of_8_dec_gate_open_switch_empty_is_not_armed():
    from app.services.source_cards import PULLBACK_KEY, gate_words

    off = gate_words(A4, _gate(**{PULLBACK_KEY: []}), {})
    assert off["state"] == "GATE OPEN — PULLBACK OFF" and "ARMED" not in off["state"]
    assert "trades nobody's PULLBACK" in off["state_note"]
    other = gate_words(A4, _gate(**{PULLBACK_KEY: ["SOMEONE"]}), {})
    assert other["state"] == "GATE OPEN — PULLBACK OFF" and "SOMEONE" in other["state_note"], "listed, but not Pine's sender"


def test_absent_and_unknown_are_neither_off_nor_armed():
    from app.services.source_cards import PULLBACK_KEY, gate_words

    absent = gate_words(A4, _gate(), {})                       # a heartbeat from before 15:11:18 UTC on 8 Dec
    assert absent["state"] == "GATE OPEN — PULLBACK SWITCH NOT REPORTED"
    assert "does not carry" in absent["state_note"] and "not OFF and not ARMED" in absent["state_note"]
    for word in ("UNKNOWN", "", None, "BSV18", 7, {"BSV18": True}):   # only a LIST is the bot's reading
        said = gate_words(A4, _gate(**{PULLBACK_KEY: word}), {})
        assert said["state"] == "GATE OPEN — PULLBACK SWITCH UNKNOWN", word
        assert "ARMED" not in said["state"] and "OFF" not in said["state"]


def test_the_pause_is_said_beside_an_armed_switch_and_never_invented():
    from app.services.source_cards import PAUSE_KEY, PULLBACK_KEY, gate_words

    paused = gate_words(A4, _gate(**{PULLBACK_KEY: ["BSV18"], PAUSE_KEY: True}), {})
    assert paused["state"] == "ARMED — STOPPED BY v7's PAUSE" and "paused=True" in paused["state_note"]
    silent = gate_words(A4, _gate(**{PULLBACK_KEY: ["BSV18"]}), {})          # the heartbeat says nothing about a pause
    assert silent["state"] == "ARMED" and "carries no `paused` key" in silent["state_note"]
    # a pause beside a switch that is off or unknown does not turn the word into ARMED
    assert gate_words(A4, _gate(**{PULLBACK_KEY: [], PAUSE_KEY: True}), {})["state"] == "GATE OPEN — PULLBACK OFF"


def test_the_gate_still_outranks_the_switch_and_a_stale_heartbeat_outranks_both():
    from app.services.source_cards import PULLBACK_KEY, gate_words

    council = gate_words(A4, _gate(mode="council", **{PULLBACK_KEY: ["BSV18"]}), {})
    assert council["state"] == "REFUSED BY THE GATE", "the switch cannot open a door the gate refuses"
    stale = gate_words(A4, {"state": "STALE", "mode": "UNKNOWN", "age_s": 9000, "at": NOW, "note": "old",
                            PULLBACK_KEY: ["BSV18"]}, {})
    assert stale["state"] == "UNKNOWN", "a stale heartbeat's last word about the switch is not the current word"
    # no other card's word moved: A2 reads the gate alone, exactly as before
    a2 = {"slot": "A2", "engine": "", "route": "council_forward"}
    assert gate_words(a2, _gate(mode="council"), {})["state"] == "ARMED"
    assert gate_words(a2, _gate(**{PULLBACK_KEY: ["BSV18"]}), {})["state"] == "REFUSED BY THE GATE"


def test_the_page_takes_the_two_keys_from_the_same_fresh_heartbeat(client):
    """End to end: a v7 heartbeat row is stored; `page()` hands its `pullback_systems` and `paused` to the card's
    reader from that SAME fresh row — absent stays absent, never a default."""
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.services.source_cards import NOT_REPORTED, PAUSE_KEY, PULLBACK_KEY, gate_words, page

    made: list[int] = []

    def post(**keys):
        with SessionLocal() as db:
            row = BrainArtifact(kind="v7_heartbeat", title="v7 heartbeat", generated_at=datetime.now(timezone.utc),
                                payload={"system": "BSv7", "source_gate": "pine", "independent_engines": [], **keys})
            db.add(row)
            db.commit()
            made.append(row.id)

    def read():
        with SessionLocal() as db:
            gate = page(db, datetime.now(timezone.utc))["gate"]
        return gate, gate_words(A4, gate, {})["state"]

    try:
        post()                                                   # a bot from before the key
        gate, state = read()
        assert gate["state"] == "MEASURED" and gate[PULLBACK_KEY] == NOT_REPORTED and gate[PAUSE_KEY] == NOT_REPORTED
        assert state == "GATE OPEN — PULLBACK SWITCH NOT REPORTED"
        post(**{PULLBACK_KEY: ["BSV18"], PAUSE_KEY: False})      # the heartbeat of 15:13:19 UTC, 8 Dec
        gate, state = read()
        assert gate[PULLBACK_KEY] == ["BSV18"] and gate[PAUSE_KEY] is False and state == "ARMED"
        post(**{PULLBACK_KEY: [], PAUSE_KEY: False})             # the morning of 8 Dec, had the key existed
        assert read()[1] == "GATE OPEN — PULLBACK OFF"
        post(**{PULLBACK_KEY: ["BSV18"], PAUSE_KEY: True})       # 7 Dec: on, and stopped by the loss pause
        assert read()[1] == "ARMED — STOPPED BY v7's PAUSE"
    finally:
        with SessionLocal() as db:
            db.query(BrainArtifact).filter(BrainArtifact.id.in_(made)).delete(synchronize_session=False)
            db.commit()


def test_a_host_swap_file_does_not_quietly_double_the_sweepers_cap():
    """The 3 GB cap of 5.236 was set on a box with no swap. Docker gives a capped container as much swap again
    as its memory unless told otherwise; `memswap_limit` equal to `mem_limit` keeps the cap at 3 GB in all."""
    import pathlib

    import yaml

    sw = yaml.safe_load((pathlib.Path(__file__).resolve().parent.parent / "docker-compose.yml").read_text())["services"]["sweeper"]
    assert sw["mem_limit"] == "3g" and sw["memswap_limit"] == sw["mem_limit"]
