"""v5.224 — THE REGISTRATION GUARD: a bot's form post creates nothing and mails nobody.

Why this file exists. Sixty bot posts in nine days each wrote a `users` row and made the platform send a
verification email through Brevo to an address nobody had proven. 5.223 kept them out; it did not stop the rows or
the mails. Shyam, 2026-11-24: registration stays open for real people; a suspicious post creates no pending
account and spends no email; refusals are logged for the admin; an emergency switch closes registration.

The assertion that matters is repeated for every kind of refusal below: NO user row, NO email, NO admin notice —
one `registration_attempts` row with its reason, and a page.
"""
import re
import secrets
import struct
import time
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.models.platform import Notification, RegistrationAttempt, SystemSetting
from app.models.user import AuditLog, User, utcnow
from app.security import hash_password
from app.services import reg_guard
from tests.conftest import clear_registration_log, registration_fields

PW = "correct-horse-9"


def _client(ip: str = "testclient"):
    from app.main import app

    return TestClient(app, client=(ip, 50000))


def _post(c, email, **extra):
    data = {"email": email, "password": PW, "name": "A Person", "country": "Poland",
            "accept_terms": "1", "accept_risk": "1", **registration_fields()}
    data.update(extra)
    return c.post("/register", data=data, follow_redirects=False)


def _state(email):
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        rows = db.query(RegistrationAttempt).order_by(RegistrationAttempt.id.asc()).all()
        return user, [(r.outcome, r.reason) for r in rows]
    finally:
        db.close()


@pytest.fixture()
def mails(client, monkeypatch):
    """Every verification email this test would have sent. An empty list IS the assertion."""
    import app.services.otp as otp_module

    clear_registration_log()
    sent = []
    monkeypatch.setattr(otp_module, "send_email", lambda to, subject, body: sent.append(to) or True)
    yield sent
    clear_registration_log()


# ── a person gets through; what they get is a code, not an account with access ───────────────────────────


def test_the_form_carries_the_guard_and_a_real_post_passes(mails):
    c = _client()
    page = c.get("/register").text
    assert 'name="ticket"' in page and 'name="pow"' in page and 'name="answer"' in page
    for hp in reg_guard.HONEYPOTS:                       # present, off-screen, out of the tab order, never autofilled
        assert re.search(rf'name="{hp}" tabindex="-1" autocomplete="off"', page), hp
    assert 'class="bb-hp" aria-hidden="true"' in page and "left:-9999px" in page
    assert re.search(r"what is \d+ \+ \d+\?", page) and "<noscript>" in page
    assert 'id="reg-submit" disabled' in page             # the button waits for the page's own script
    t1 = re.search(r'name="ticket" value="([^"]+)"', page).group(1)
    t2 = re.search(r'name="ticket" value="([^"]+)"', c.get("/register").text).group(1)
    assert t1 != t2 and reg_guard.read_ticket(t1) and reg_guard.read_ticket(t2)

    r = _post(c, "person@real-mail.org")
    assert r.status_code == 302 and "/verify?dest=person@real-mail.org" in r.headers["location"]
    user, log = _state("person@real-mail.org")
    assert user is not None and user.approval_status == "PENDING_APPROVAL" and not user.is_verified
    assert log == [("accepted", "")] and mails == ["person@real-mail.org"]
    db = SessionLocal()
    row = db.query(RegistrationAttempt).one()
    assert row.user_id == user.id and row.email == "person@real-mail.org" and row.email_domain == "real-mail.org"
    db.close()


def test_the_route_reads_every_honeypot_and_never_runs_on_the_event_loop():
    """The route sends mail and asks DNS: it must be a plain function (worker pool). And a honeypot the guard
    lists but the route does not declare would never be read."""
    import inspect

    from app.routers import auth

    assert not inspect.iscoroutinefunction(auth.register)
    params = inspect.signature(auth.register).parameters
    for name in ("ticket", "pow", "answer", *reg_guard.HONEYPOTS):
        assert name in params, name


def test_the_proof_is_the_same_sum_in_python_as_in_the_page():
    """FNV-1a 32-bit, the published test vectors — the page's script is these same four lines."""
    assert reg_guard.fnv1a("") == 0x811C9DC5 and reg_guard.fnv1a("a") == 0xE40C292C
    assert reg_guard.fnv1a("foobar") == 0xBF9CF968
    for bits in (8, 12, 18):
        nonce = secrets.token_hex(12)
        answer = reg_guard.solve_pow(nonce, bits)
        assert reg_guard.pow_ok(nonce, answer, bits) and not reg_guard.pow_ok(nonce, answer + "x", bits)
        assert not reg_guard.pow_ok(nonce, "", bits) and not reg_guard.pow_ok(nonce, "-1", bits)


# ── every bot signature: one log row, a page, and NOTHING else ───────────────────────────────────────────


def _forged():
    t = reg_guard.issue_ticket(now=time.time() - 30)["ticket"]
    body, sig = t.split(".")
    return body + "." + ("0" if sig[0] != "0" else "1") + sig[1:]


def _fresh_ticket_fields(age):
    t = reg_guard.issue_ticket(now=time.time() - age)
    return {"ticket": t["ticket"], "pow": reg_guard.solve_pow(t["nonce"], t["pow_bits"]), "answer": str(t["a"] + t["b"])}


def _wrong_proof_fields():
    """A real ticket with a proof CHECKED to be wrong for its nonce.

    This case used to post the fixed text "999999999" against a random nonce. The tests run the proof at 8 bits
    (conftest), so that text is a VALID proof for one nonce in 256 — the form then registers the "bot" and the test
    fails with 302. It did, in CI, on 8 Dec 2026 (one of two runs of the same commit). A wrong answer has to be
    wrong by construction, not by odds."""
    t = reg_guard.issue_ticket(now=time.time() - 30)
    wrong = next(str(n) for n in range(999_999_999, 0, -1) if not reg_guard.pow_ok(t["nonce"], str(n), t["pow_bits"]))
    return {"ticket": t["ticket"], "pow": wrong, "answer": str(t["a"] + t["b"])}


@pytest.mark.parametrize("reason, breakage", [
    ("no_ticket", lambda: {"ticket": ""}),                                   # the old bots: a bare form post
    ("honeypot", lambda: {"website": "http://cheap-pills.example"}),
    ("honeypot", lambda: {"fax_number": "12345"}),
    ("bad_ticket", lambda: {"ticket": _forged()}),
    ("bad_ticket", lambda: {"ticket": "not-a-ticket"}),
    ("too_fast", lambda: _fresh_ticket_fields(0)),
    ("ticket_expired", lambda: _fresh_ticket_fields(reg_guard.TICKET_MAX_AGE_S + 60)),
    ("pow", lambda: {"pow": ""}),                                            # a client that never ran the page's script
    ("pow", lambda: _wrong_proof_fields()),                                  # a proof that is WRONG for this ticket
])
def test_a_bot_signature_creates_nothing_and_mails_nobody(mails, reason, breakage):
    email = f"bot-{secrets.token_hex(4)}@real-mail.org"
    db = SessionLocal()
    users_before, notes_before = db.query(User).count(), db.query(Notification).count()
    db.close()
    r = _post(_client(), email, **breakage())
    assert r.status_code == 200
    user, log = _state(email)
    assert user is None and mails == [] and log == [("rejected", reason)]
    db = SessionLocal()
    assert db.query(User).count() == users_before and db.query(Notification).count() == notes_before
    attempt = db.query(RegistrationAttempt).one()
    db.close()
    # the page names no check — a bot learns nothing — and gives a person a number to quote
    assert "could not be completed" in r.text and f"R-{attempt.id}" in r.text
    for word in ("honeypot", "ticket", "proof", "too fast", "script"):
        assert word not in r.text.split("could not be completed")[1][:200].lower(), word
    assert f'value="{email}"' in r.text and PW not in r.text       # what was typed comes back; the password does not


def test_a_ticket_works_once(mails):
    fields = registration_fields()
    assert _post(_client(), "once@real-mail.org", **fields).status_code == 302
    r = _post(_client(), "twice@real-mail.org", **fields)             # the same ticket, replayed
    assert r.status_code == 200 and _state("twice@real-mail.org")[0] is None
    assert _state("x")[1] == [("accepted", ""), ("rejected", "replay")] and mails == ["once@real-mail.org"]


def test_a_wrong_answer_is_said_in_words_and_can_be_corrected(mails):
    c = _client()
    r = _post(c, "sums@real-mail.org", answer="999")
    assert r.status_code == 200 and "answer to the question was not right" in r.text
    assert _state("sums@real-mail.org") == (None, [("rejected", "captcha")]) and mails == []
    assert _post(c, "sums@real-mail.org").status_code == 302          # a fresh form, the right answer
    assert mails == ["sums@real-mail.org"]


# ── the address: malformed, reserved, disposable, blocked by the admin, or unable to receive mail ────────


@pytest.mark.parametrize("email, reason", [
    ("no-at-sign.real-mail.org", "email_syntax"), ("two@@real-mail.org", "email_syntax"),
    ("spa ce@real-mail.org", "email_syntax"), ("x@nodot", "email_syntax"), ("x@-bad-.org", "email_syntax"),
    ("x@real-mail.123", "email_syntax"), ("a'+alert(1)+'@x.org", "email_syntax"),
    ("someone@whatever.test", "email_reserved"), ("someone@host.invalid", "email_reserved"),
    ("someone@mailinator.com", "email_disposable"), ("someone@sub.yopmail.com", "email_disposable"),
    ("someone@GuerrillaMail.com", "email_disposable"), ("someone@10minutemail.com", "email_disposable"),
])
def test_an_address_that_must_not_be_mailed_is_refused_before_any_mail(mails, email, reason):
    r = _post(_client(), email)
    assert r.status_code == 200 and mails == []
    assert _state(email.lower()) == (None, [("rejected", reason)])
    assert reg_guard._HUMAN[reason] in r.text.replace("&#39;", "'")


def test_the_admin_can_block_a_domain_and_vouch_for_one(mails, admin_client):
    r = admin_client.post("/admin/registrations/domains", data={"blocked": "spammy-corp.com\nother.io", "allowed": "yopmail.com"},
                          follow_redirects=False)
    assert r.status_code == 302
    try:
        assert _post(_client(), "a@spammy-corp.com").status_code == 200
        assert _post(_client(), "a@mail.spammy-corp.com").status_code == 200          # a sub-domain of a blocked one
        assert _post(_client(), "a@yopmail.com").status_code == 302                   # built-in disposable, vouched for
        assert _state("x")[1] == [("rejected", "email_blocked"), ("rejected", "email_blocked"), ("accepted", "")]
        assert mails == ["a@yopmail.com"]
        db = SessionLocal()
        assert db.query(AuditLog).filter_by(action="registration_domains").count() >= 1
        db.close()
    finally:
        admin_client.post("/admin/registrations/domains", data={"blocked": "", "allowed": ""})


def test_a_domain_that_cannot_receive_mail_is_refused_and_unknown_never_blocks(mails, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "reg_dns_check", True)
    answers = {"dead-domain-qzx.com": False, "resolver-down.org": None, "fine.org": True}
    monkeypatch.setattr(reg_guard, "domain_takes_mail", lambda d: answers[d])
    assert _post(_client(), "a@dead-domain-qzx.com").status_code == 200
    assert _post(_client(), "a@resolver-down.org").status_code == 302      # UNKNOWN is not "invalid"
    assert _post(_client(), "a@fine.org").status_code == 302
    assert _state("x")[1] == [("rejected", "email_domain"), ("accepted", ""), ("accepted", "")]
    assert mails == ["a@resolver-down.org", "a@fine.org"]


def _dns_reply(query: bytes, rcode: int, answers: list[tuple[int, bytes]]) -> bytes:
    qid = query[:2]
    question = query[12:]
    out = qid + struct.pack(">HHHHH", 0x8180 | rcode, 1, len(answers), 0, 0) + question
    for rtype, rdata in answers:
        out += b"\xc0\x0c" + struct.pack(">HHIH", rtype, 1, 300, len(rdata)) + rdata
    return out


def _qname(packet: bytes) -> str:
    pos, parts = 12, []
    while packet[pos]:
        parts.append(packet[pos + 1:pos + 1 + packet[pos]].decode())
        pos += 1 + packet[pos]
    return ".".join(parts)


def test_the_dns_reader_on_real_shaped_replies(monkeypatch):
    """MX, then A: an MX record → yes; NXDOMAIN → no; a null MX (RFC 7505) → no; no MX but an address → yes;
    neither → no; a resolver that does not answer → UNKNOWN (None). And the second witness: a resolver that
    cannot find gmail.com's mail servers is not believed when it says a domain does not exist."""
    mx = struct.pack(">H", 10) + b"\x04mail\xc0\x0c"
    script = {}                       # (domain, qtype) -> (rcode, answers) | Exception
    control = {"reply": (0, [(15, mx)])}

    class FakeSocket:
        def __init__(self, *a):
            self.sent = b""

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def settimeout(self, t):
            pass

        def sendto(self, packet, addr):
            self.sent = packet

        def recvfrom(self, n):
            name, qtype = _qname(self.sent), struct.unpack(">H", self.sent[-4:-2])[0]
            reply = control["reply"] if name == reg_guard.CONTROL_DOMAIN else script[(name, qtype)]
            if isinstance(reply, Exception):
                raise reply
            return _dns_reply(self.sent, *reply), ("127.0.0.11", 53)

    monkeypatch.setattr(reg_guard.socket, "socket", FakeSocket)
    monkeypatch.setattr(reg_guard, "_resolvers", lambda: ["127.0.0.11"])
    reg_guard._control.clear()
    script.update({
        ("has-mx.org", 15): (0, [(15, mx)]),
        ("via-cname.org", 15): (0, [(5, b"\x05alias\xc0\x0c"), (15, mx)]),         # an answer of another type is skipped
        ("nxdomain.org", 15): (3, []),
        ("null-mx.org", 15): (0, [(15, struct.pack(">H", 0) + b"\x00")]),
        ("a-only.org", 15): (0, []), ("a-only.org", 1): (0, [(1, bytes([93, 184, 216, 34]))]),
        ("nothing.org", 15): (0, []), ("nothing.org", 1): (0, []),
        ("resolver-silent.org", 15): TimeoutError("no answer"),
        ("servfail.org", 15): (2, []),                                                # SERVFAIL is not "does not exist"
    })
    expect = {"has-mx.org": True, "via-cname.org": True, "nxdomain.org": False, "null-mx.org": False,
              "a-only.org": True, "nothing.org": False, "resolver-silent.org": None, "servfail.org": None}
    for domain, want in expect.items():
        assert reg_guard.domain_takes_mail(domain) is want, domain

    # THE SECOND WITNESS. The same resolver now says "no such domain" to everything, gmail.com included
    # (this is what a sandboxed or captive network does). Nothing it calls dead is believed dead.
    reg_guard._control.clear()
    control["reply"] = (3, [])
    for domain in ("nxdomain.org", "null-mx.org", "nothing.org"):
        assert reg_guard.domain_takes_mail(domain) is None, domain
    assert reg_guard.domain_takes_mail("has-mx.org") is True            # a positive answer needs no second witness
    reg_guard._control.clear()
    control["reply"] = TimeoutError("control unanswered")
    assert reg_guard.domain_takes_mail("nxdomain.org") is None

    reg_guard._control.clear()
    monkeypatch.setattr(reg_guard, "_resolvers", lambda: [])
    assert reg_guard.domain_takes_mail("no-resolver.org") is None
    reg_guard._control.clear()


# ── limits by address and by email, counted in the database (all four workers see one log) ───────────────


def test_limits_per_network_address_per_email_and_for_the_whole_platform(mails, monkeypatch):
    # one email address named again and again: the third naming is the last
    for _ in range(reg_guard.EMAIL_ATTEMPTS_DAY):
        _post(_client("198.51.100.1"), "victim@real-mail.org", answer="999")       # refused, but the address was named
    r = _post(_client("198.51.100.2"), "Victim+tag@real-mail.org")                 # another address, the same mailbox
    assert r.status_code == 200 and "too many times today" in r.text and mails == []
    assert _state("victim@real-mail.org")[0] is None

    # one network address: IP_ATTEMPTS_HOUR judged posts an hour, whatever they were
    clear_registration_log()
    for i in range(reg_guard.IP_ATTEMPTS_HOUR):
        _post(_client("203.0.113.9"), f"n{i}@real-mail.org", answer="999")
    r = _post(_client("203.0.113.9"), "good@real-mail.org")
    assert r.status_code == 200 and "Too many registration attempts from this network" in r.text
    assert _state("good@real-mail.org")[0] is None and mails == []
    assert _post(_client("203.0.113.10"), "other-network@real-mail.org").status_code == 302     # others are not affected

    # accepted registrations per address per day
    clear_registration_log()
    mails.clear()
    for i in range(reg_guard.IP_ACCEPTED_DAY):
        assert _post(_client("203.0.113.20"), f"acc{i}@real-mail.org").status_code == 302
    r = _post(_client("203.0.113.20"), "acc-too-many@real-mail.org")
    assert r.status_code == 200 and "today" in r.text and _state("acc-too-many@real-mail.org")[0] is None
    assert len(mails) == reg_guard.IP_ACCEPTED_DAY

    # verification emails per hour for the whole platform: the Brevo budget cannot be drained through this form
    clear_registration_log()
    mails.clear()
    monkeypatch.setattr(reg_guard, "MAIL_CAP_HOUR", 2)
    assert _post(_client("203.0.113.31"), "cap1@real-mail.org").status_code == 302
    assert _post(_client("203.0.113.32"), "cap2@real-mail.org").status_code == 302
    r = _post(_client("203.0.113.33"), "cap3@real-mail.org")
    assert r.status_code == 200 and "busy" in r.text and len(mails) == 2
    assert _state("cap3@real-mail.org")[1][-1] == ("rejected", "mail_cap")


def test_a_flood_stops_writing_rows(mails, monkeypatch):
    monkeypatch.setattr(reg_guard, "FLOOD_ROWS", 5)
    for i in range(9):
        _post(_client("203.0.113.77"), f"f{i}@real-mail.org", ticket="")
    db = SessionLocal()
    assert db.query(RegistrationAttempt).filter_by(ip="203.0.113.77").count() == 5      # the log is not a second target
    db.close()
    assert mails == []


# ── the emergency switch ─────────────────────────────────────────────────────────────────────────────────


def test_registration_closed_closes_the_form_and_the_route(mails, admin_client, user_client):
    assert user_client.post("/admin/registrations/switch", data={"state": "off"}, follow_redirects=False).status_code == 403
    assert reg_guard.is_open(SessionLocal())
    r = admin_client.post("/admin/registrations/switch", data={"state": "off"}, follow_redirects=False)
    assert r.status_code == 302 and "CLOSED" in r.headers["location"]
    try:
        c = _client()
        page = c.get("/register").text
        assert "Registration is closed" in page and 'name="ticket"' not in page and 'name="email"' not in page
        r = _post(c, "late@real-mail.org")                       # a perfect post is refused all the same
        assert r.status_code == 200 and "Registration is closed" in r.text
        assert _state("late@real-mail.org") == (None, [("rejected", "closed")]) and mails == []
        assert "CLOSED" in admin_client.get("/admin/registrations").text
        assert "Open registration" in admin_client.get("/admin/system").text
        # the people who are already in are not touched by it
        assert user_client.get("/dashboard", follow_redirects=False).status_code == 200
        assert _client().get("/login").status_code == 200
    finally:
        r = admin_client.post("/admin/registrations/switch", data={"state": "on"}, follow_redirects=False)
        assert "OPEN" in r.headers["location"]
    assert _post(_client(), "after@real-mail.org").status_code == 302
    db = SessionLocal()
    rows = db.query(AuditLog).filter_by(action="registration_switch").order_by(AuditLog.id.desc()).limit(2).all()
    assert [x.detail for x in rows] == ["OPEN", "CLOSED"] and all(x.actor.startswith("admin:") for x in rows)
    assert admin_client.post("/admin/registrations/switch", data={"state": "maybe"}).status_code == 400
    db.close()


# ── the resend route is not a mail relay ─────────────────────────────────────────────────────────────────


def test_a_code_is_resent_only_to_an_account_still_waiting_to_verify(mails):
    from app.services import ratelimit

    ratelimit.reset_all()
    c = _client()
    # an address nobody registered: until 5.223 this mailed it a code
    r = c.post("/verify/resend", data={"dest": "stranger-victim@real-mail.org"}, follow_redirects=False)
    assert r.status_code == 302 and mails == []
    # an account that is already verified
    db = SessionLocal()
    db.add(User(email="done@real-mail.org", email_verified=True, password_hash=hash_password(PW),
                referral_code=secrets.token_hex(6)))
    db.commit()
    db.close()
    c.post("/verify/resend", data={"dest": "done@real-mail.org"})
    assert mails == []
    # a registration waiting for its code: yes, and the screen answers the same in all three cases
    assert _post(c, "waiting@real-mail.org").status_code == 302
    mails.clear()
    r = c.post("/verify/resend", data={"dest": "waiting@real-mail.org"}, follow_redirects=False)
    assert r.status_code == 302 and "/verify?dest=waiting@real-mail.org" in r.headers["location"]
    assert mails == ["waiting@real-mail.org"]
    # per asking address, whatever mailbox it names
    ratelimit.reset_all()
    db = SessionLocal()
    for i in range(8):
        db.add(User(email=f"w{i}@real-mail.org", password_hash="x", referral_code=secrets.token_hex(6)))
    db.commit()
    db.close()
    mails.clear()
    for i in range(8):
        c.post("/verify/resend", data={"dest": f"w{i}@real-mail.org"})
    assert len(mails) == ratelimit.LIMITS["otp_send_ip"][0]
    ratelimit.reset_all()


# ── the admin's reading ──────────────────────────────────────────────────────────────────────────────────


def test_the_guard_page_shows_what_was_refused_and_is_admin_only(mails, admin_client, user_client):
    _post(_client("203.0.113.50"), "one@real-mail.org", website="x")
    _post(_client("203.0.113.50"), "two@mailinator.com")
    _post(_client("203.0.113.51"), "three@real-mail.org")
    page = admin_client.get("/admin/registrations").text
    for piece in ("Registration guard", "honeypot", "email_disposable", "two@mailinator.com", "203.0.113.50",
                  "three@real-mail.org", "accepted", "Close registration", "address not verified yet"):
        assert piece in page, piece
    s = reg_guard.summary(SessionLocal())
    assert s["windows"]["24 h"]["accepted"] == 1 and s["windows"]["24 h"]["rejected"] == 2
    assert dict(s["windows"]["24 h"]["reasons"]) == {"honeypot": 1, "email_disposable": 1}
    assert ("203.0.113.50", 2) in [tuple(x) for x in s["top_ips"]]
    assert user_client.get("/admin/registrations", follow_redirects=False).status_code == 403
    assert 'href="/admin/registrations"' in admin_client.get("/admin").text


def test_unverified_registrations_are_listed_apart_and_removed_only_by_an_admins_press(mails, admin_client):
    from app.services.user_admin import pending_count, unverified_pending

    db = SessionLocal()
    before = pending_count(db)
    db.close()
    assert _post(_client("203.0.113.60"), "old-unverified@real-mail.org").status_code == 302
    assert _post(_client("203.0.113.61"), "new-unverified@real-mail.org").status_code == 302
    db = SessionLocal()
    old = db.query(User).filter_by(email="old-unverified@real-mail.org").first()
    old.created_at = utcnow() - timedelta(days=5)
    verified = User(email="verified-pending@real-mail.org", email_verified=True, password_hash="x",
                    referral_code=secrets.token_hex(6), created_at=utcnow() - timedelta(days=9))
    db.add(verified)
    db.commit()
    old_id, verified_id = old.id, verified.id
    # the "decide now" count and panel are the verified ones only
    assert pending_count(db) == before + 1
    assert {u.email for u in unverified_pending(db)} >= {"old-unverified@real-mail.org", "new-unverified@real-mail.org"}
    db.close()
    panel = admin_client.get("/admin").text
    assert "verified-pending@real-mail.org" in panel and "old-unverified@real-mail.org" not in panel
    assert "old-unverified@real-mail.org" in admin_client.get("/admin/registrations").text

    r = admin_client.post("/admin/registrations/clear-unverified", data={"days": "3"}, follow_redirects=False)
    assert r.status_code == 302 and "Removed%201%20registration" in r.headers["location"]
    db = SessionLocal()
    assert db.get(User, old_id) is None                                      # older than three days, never verified
    assert db.query(User).filter_by(email="new-unverified@real-mail.org").first() is not None
    assert db.get(User, verified_id) is not None                             # verified: an admin decides, not a broom
    gone = db.query(AuditLog).filter_by(action="user_delete").order_by(AuditLog.id.desc()).first()
    assert "old-unverified@real-mail.org" in gone.detail and gone.actor.startswith("admin:")
    from app.services.user_admin import delete_user

    for email in ("new-unverified@real-mail.org", "verified-pending@real-mail.org"):
        delete_user(db, db.query(User).filter_by(email=email).first(), actor="test")     # with its provisioned rows
    db.close()


def test_the_registration_setting_reads_closed_only_on_the_word_off(client):
    db = SessionLocal()
    row = db.query(SystemSetting).filter_by(key="registration_open").first()
    if row is None:
        row = SystemSetting(key="registration_open", value="on")
        db.add(row)
        db.commit()
    try:
        for word, is_open in (("on", True), ("OFF ", False), ("off", False), ("", True), ("anything-else", True)):
            row.value = word
            db.commit()
            assert reg_guard.is_open(db) is is_open, word
    finally:
        row.value = "on"
        db.commit()
        db.close()
