"""🛡 REGISTRATION GUARD — a bot's form post creates nothing and mails nobody (v5.224).

WHY THIS EXISTS. Between 15 and 24 Nov 2026 the registration form was posted
sixty times by bots: random names, random countries, addresses nobody owned.
5.223 stopped those rows from becoming accounts with access, but each post
still wrote a `users` row and made the platform send one verification email
through Brevo to an address a stranger may own. Shyam, 2026-11-24:
registration stays OPEN for real people; a suspicious post must not create a
pending account and must not spend an email; refused attempts are logged for
the admin; and there is an emergency switch that closes registration.

THE ORDER. Every check below runs BEFORE a user row exists and BEFORE any
email is sent. A refusal writes one `registration_attempts` row and nothing
else. Cheapest and most bot-specific first:

  closed ......... the admin's switch (`registration_open` = off)
  flood .......... an address that already has FLOOD_ROWS rows this hour is
                   refused without another row (the thirty rows tell the story)
  honeypot ....... inputs a person never sees; anything typed in them
  ticket ......... the form's signed ticket: absent, forged, older than
                   TICKET_MAX_AGE_S, posted sooner than a person can type, or
                   already used by an accepted registration
  pow ............ a small computation the form's script does in the browser;
                   a client that does not run the page's script has no answer
  rate_ip ........ too many posts from one address in an hour
  captcha ........ the visible question (a + b), bound into the ticket
  email .......... syntax; reserved and disposable domains; the admin's own
                   block list; and whether the domain can receive mail at all
                   (MX, else A) — asked of DNS, UNKNOWN never blocks
  rate_email ..... one address named too often in a day
  rate_ip_day .... accepted registrations per address per day
  mail_cap ....... verification emails per hour, platform-wide

WHAT IT IS NOT. Not a third-party CAPTCHA: no outside service sees a visitor,
and no key is needed. It stops form-posting bots, which is what the sixty
were; a bot that drives a real browser and reads the question can pass it, and
then the address must still be verified and an admin must still approve.
NOT A TRADING GATE. Nothing here reads a signal or a level.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import socket
import struct
import time
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.platform import RegistrationAttempt, SystemSetting
from app.models.user import utcnow

log = logging.getLogger("brotherbot.reg_guard")

RULE = "reg-guard-v1"

TICKET_MAX_AGE_S = 2 * 3600
# The proof's size is `reg_pow_bits` (18: about 260,000 short hashes in the
# browser — a blink for a person, a cost per post for a bot). Each ticket
# carries the size it was issued with, signed, so page and server cannot differ.
HONEYPOTS = ("website", "fax_number")

IP_ATTEMPTS_HOUR = 8           # posts the guard judged, per address, per hour
IP_ACCEPTED_DAY = 3            # registrations accepted, per address, per day
EMAIL_ATTEMPTS_DAY = 3         # times one address may be named, per day
MAIL_CAP_HOUR = 20             # verification emails for new registrations, platform-wide, per hour
FLOOD_ROWS = 30                # after this many rows in an hour an address gets no further rows

ACCEPTED, REJECTED = "accepted", "rejected"

# Reasons a PERSON can fix are said in words; the rest get one sentence that
# names no check, with the attempt's number so a real person can quote it.
_HUMAN = {
    "closed": "Registration is closed at the moment. Please try again later.",
    "captcha": "The answer to the question was not right. Please try again.",
    "email_syntax": "That email address doesn't look valid.",
    "email_reserved": "That email address cannot receive mail. Please use your real address.",
    "email_disposable": "Temporary or disposable email addresses are not accepted. Please use your regular address.",
    "email_blocked": "That email domain is not accepted here.",
    "email_domain": "That email domain does not exist or cannot receive mail. Please check the address.",
    "rate_ip": "Too many registration attempts from this network. Please try again in an hour.",
    "rate_ip_day": "Too many registrations from this network today. Please try again tomorrow.",
    "rate_email": "This address was used too many times today. Please try again tomorrow.",
    "mail_cap": "Registration is busy right now. Please try again in an hour.",
    "flood": "Too many registration attempts from this network. Please try again in an hour.",
}
REASONS = ("closed", "flood", "honeypot", "no_ticket", "bad_ticket", "ticket_expired", "too_fast", "replay", "pow",
           "rate_ip", "captcha", "email_syntax", "email_reserved", "email_disposable", "email_blocked",
           "email_domain", "rate_email", "rate_ip_day", "mail_cap")

# Domains that exist to be thrown away. A starting list of the well-known
# ones; the admin adds to it on /admin/registrations without a release.
DISPOSABLE = frozenset("""
mailinator.com mailinator.net mailinator.org mailinator2.com guerrillamail.com guerrillamail.net guerrillamail.org
guerrillamail.biz guerrillamail.de guerrillamailblock.com grr.la sharklasers.com spam4.me pokemail.net
10minutemail.com 10minutemail.net 10minutemail.org 10minutemail.co.uk 10minemail.com 20minutemail.com
tempmail.com temp-mail.org temp-mail.io tempmail.net tempmail.dev tempmailo.com tempmail.plus tempinbox.com
tempr.email tempail.com tmpmail.org tmpmail.net tmpeml.com tmail.ws tmails.net minutemail.com
yopmail.com yopmail.fr yopmail.net cool.fr.nf jetable.fr.nf nospam.ze.tc nomail.xl.cx mega.zik.dj speed.1s.fr
trashmail.com trashmail.net trashmail.org trashmail.de trashmail.me trashmail.io trash-mail.com trash-mail.de
throwawaymail.com throwaway.email getnada.com nada.email getairmail.com maildrop.cc dispostable.com
fakeinbox.com fakemail.net fakemailgenerator.com mintemail.com mohmal.com emailondeck.com moakt.com moakt.cc
mytemp.email mail.tm mail.gw inboxkitten.com burnermail.io spamgourmet.com mailnesia.com
mailcatch.com mailsac.com mailnull.com spambox.us spambog.com spamex.com spamfree24.org spaml.com spam.la
discard.email discardmail.com discardmail.de einrot.com wegwerfmail.de wegwerfmail.net wegwerfmail.org
sogetthis.com mailinater.com binkmail.com bobmail.info chammy.info devnullmail.com letthemeatspam.com
safetymail.info suremail.info thisisnotmyrealemail.com tradermail.info veryrealemail.com zippymail.info
emailtemporanea.net emailtemporario.com.br ephemail.net filzmail.com incognitomail.com incognitomail.org
kasmail.com klzlk.com lroid.com mailexpire.com mailforspam.com mailfreeonline.com mailimate.com mailme.lv
mailmetrash.com mailmoat.com mailshell.com mailzilla.com mt2015.com mytrashmail.com nobulk.com noclickemail.com
nowmymail.com objectmail.com obobbo.com oneoffemail.com onewaymail.com owlpic.com pookmail.com proxymail.eu
rcpt.at recode.me rtrtr.com selfdestructingmail.com sendspamhere.com shieldedmail.com smellfear.com
sneakemail.com snkmail.com sofimail.com spamavert.com spamcero.com spamcorptastic.com spamday.com
spamfree.eu spamherelots.com spamhereplease.com spamhole.com spamify.com spaminator.de spamkill.info
spammotel.com spamobox.com spamspot.com spamthis.co.uk spamtrail.com tempemail.net tempemail.com
tempinbox.co.uk temporaryemail.net temporaryinbox.com thankyou2010.com trbvm.com wh4f.org whyspam.me
willselfdestruct.com xagloo.com yep.it zehnminutenmail.de zetmail.com zoemail.org anonbox.net anonymbox.com
harakirimail.com hidemail.de mailtemp.info mvrht.com crazymailing.com dropmail.me emltmp.com 10mail.org
luxusmail.org vomoto.com 1secmail.com 1secmail.net 1secmail.org esiix.com wwjmp.com xojxe.com yoggm.com
cuvox.de dayrep.com einrot.de fleckens.hu gustr.com jourrapide.com rhyta.com superrito.com teleworm.us armyspy.com
""".split())

# RFC 2606 / 6761: names that can never receive mail.
RESERVED_TLDS = ("test", "example", "invalid", "localhost", "local", "internal", "lan")

_EMAIL_RE = re.compile(
    r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    r"@([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")


# --- the switch --------------------------------------------------------------


def is_open(db: Session) -> bool:
    row = db.query(SystemSetting).filter_by(key="registration_open").first()
    return not (row and (row.value or "").strip().lower() == "off")


def _setting_list(db: Session, key: str) -> set[str]:
    row = db.query(SystemSetting).filter_by(key=key).first()
    return {d.strip().lower().lstrip("@") for d in re.split(r"[\s,;]+", (row.value if row else "") or "") if d.strip()}


# --- the ticket, the question and the proof ----------------------------------


def _sign(body: str) -> str:
    return hmac.new(get_settings().secret_key.encode(), ("reg-ticket:" + body).encode(), hashlib.sha256).hexdigest()[:40]


def issue_ticket(now: float | None = None) -> dict:
    """What the form carries: a signed ticket with its issue time, a one-use
    number and the two numbers of the question. Returns the template's values."""
    a, b = secrets.randbelow(8) + 2, secrets.randbelow(8) + 2
    bits = max(1, min(24, int(get_settings().reg_pow_bits)))
    payload = {"n": secrets.token_hex(12), "t": int(now if now is not None else time.time()), "q": [a, b], "w": bits}
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    return {"ticket": f"{body}.{_sign(body)}", "a": a, "b": b, "nonce": payload["n"], "pow_bits": bits,
            "honeypots": HONEYPOTS}


def read_ticket(ticket: str) -> dict | None:
    """The signed payload, or None when the text is not one of ours."""
    try:
        body, sig = (ticket or "").split(".", 1)
        if not hmac.compare_digest(sig, _sign(body)):
            return None
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if not (isinstance(payload.get("n"), str) and isinstance(payload.get("t"), int)
                and isinstance(payload.get("q"), list) and len(payload["q"]) == 2
                and isinstance(payload.get("w"), int) and 1 <= payload["w"] <= 24):
            return None
        return payload
    except Exception:                            # noqa: BLE001 — anything malformed is simply not a ticket
        return None


def fnv1a(text: str) -> int:
    """32-bit FNV-1a — the same few lines in the form's script and here."""
    h = 0x811C9DC5
    for ch in text.encode("utf-8"):
        h = ((h ^ ch) * 0x01000193) & 0xFFFFFFFF
    return h


def pow_ok(nonce: str, answer: str, bits: int) -> bool:
    if not re.fullmatch(r"\d{1,9}", answer or ""):
        return False
    return fnv1a(f"{nonce}:{answer}") & ((1 << bits) - 1) == 0


def solve_pow(nonce: str, bits: int) -> str:
    """What the browser computes. Here for tests and for the admin's own check."""
    c = 0
    while fnv1a(f"{nonce}:{c}") & ((1 << bits) - 1):
        c += 1
    return str(c)


# --- email --------------------------------------------------------------------


def normalize_email(email: str) -> str:
    """One mailbox, one spelling, for counting: lower case, no +tag."""
    email = (email or "").strip().lower()
    local, _, domain = email.partition("@")
    return f"{local.split('+', 1)[0]}@{domain}" if domain else email


def _in(domain: str, names) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in names)


def _dns_ask(domain: str, qtype: int, server: str, timeout: float = 2.5) -> tuple[int, list[bytes]]:
    """One DNS question over UDP. Returns (rcode, [rdata of each answer of that type])."""
    qid = secrets.randbelow(65536)
    qname = b"".join(bytes([len(p)]) + p for p in domain.encode("idna").split(b".")) + b"\x00"
    packet = struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0) + qname + struct.pack(">HH", qtype, 1)
    with socket.socket(socket.AF_INET6 if ":" in server else socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        sock.sendto(packet, (server, 53))
        data, _ = sock.recvfrom(4096)
    rid, flags, qd, an, _ns, _ar = struct.unpack(">HHHHHH", data[:12])
    if rid != qid:
        raise ValueError("dns id mismatch")
    if flags & 0x0200 and not an:
        raise ValueError("dns reply truncated with no answer")       # not "no record": unknown

    def skip_name(pos: int) -> int:
        while True:
            n = data[pos]
            if n == 0:
                return pos + 1
            if n & 0xC0 == 0xC0:
                return pos + 2
            pos += 1 + n

    pos = 12
    for _ in range(qd):
        pos = skip_name(pos) + 4
    out = []
    for _ in range(an):
        pos = skip_name(pos)
        rtype, _cls, _ttl, rdlen = struct.unpack(">HHIH", data[pos:pos + 10])
        pos += 10
        if rtype == qtype:
            out.append(data[pos:pos + rdlen])
        pos += rdlen
    return flags & 0x000F, out


def _resolvers() -> list[str]:
    try:
        with open("/etc/resolv.conf") as fh:
            return [ln.split()[1] for ln in fh if ln.startswith("nameserver") and len(ln.split()) > 1][:2]
    except OSError:
        return []


# A RESOLVER NEEDS A SECOND WITNESS TOO. A resolver that answers "no such
# domain" to everything (a captive network, a sandbox, a broken forwarder)
# looks exactly like sixty dead domains in a row, and would close registration
# to every real person without one error line. So a "does not exist" is
# believed only from a resolver that, asked in the same minutes, can find the
# mail servers of a domain known to have them. Otherwise the answer is UNKNOWN.
CONTROL_DOMAIN = "gmail.com"
_control: dict[str, tuple[float, bool]] = {}


def _resolver_trusted(server: str) -> bool:
    hit = _control.get(server)
    if hit and hit[0] > time.monotonic():
        return hit[1]
    try:
        rcode, mx = _dns_ask(CONTROL_DOMAIN, 15, server)
        ok = rcode == 0 and bool(mx)
    except Exception:                            # noqa: BLE001
        ok = False
    _control[server] = (time.monotonic() + 600, ok)
    if not ok:
        log.warning("dns resolver %s cannot find %s's mail servers — its 'no such domain' is not believed",
                    server, CONTROL_DOMAIN)
    return ok


def domain_takes_mail(domain: str) -> bool | None:
    """Can this domain receive mail? True: an MX record, or failing that an
    address record. False: the domain does not exist, declares "no mail"
    (a null MX), or has neither — and the resolver saying so passed its
    control question. None: DNS could not be asked or could not be trusted —
    UNKNOWN, and UNKNOWN never blocks a registration."""
    for server in _resolvers():
        try:
            rcode, mx = _dns_ask(domain, 15, server)
            if rcode == 0 and mx:
                if all(len(r) == 3 and r[2:] == b"\x00" for r in mx):          # RFC 7505 null MX: "no mail here"
                    return False if _resolver_trusted(server) else None
                return True
            if rcode == 0:
                rcode, a = _dns_ask(domain, 1, server)
                if rcode == 0 and a:
                    return True
            if rcode in (0, 3):                  # no such domain, or a domain with neither MX nor address
                if _resolver_trusted(server):
                    return False
                continue
        except Exception as exc:                 # noqa: BLE001 — a resolver hiccup is UNKNOWN, never "invalid"
            log.info("dns check for %s via %s: %s", domain, server, type(exc).__name__)
    return None


def email_problem(db: Session, email: str) -> tuple[str, str] | None:
    """(reason, detail) when the address must not be mailed; None when it may."""
    if len(email) > 254 or not _EMAIL_RE.match(email) or len(email.split("@")[0]) > 64:
        return "email_syntax", ""
    domain = email.rsplit("@", 1)[1]
    if _in(domain, _setting_list(db, "reg_allowed_domains")):
        return None                              # the admin vouched for this domain
    if domain.rsplit(".", 1)[-1] in RESERVED_TLDS:
        return "email_reserved", domain
    if _in(domain, _setting_list(db, "reg_blocked_domains")):
        return "email_blocked", domain
    if _in(domain, DISPOSABLE):
        return "email_disposable", domain
    if get_settings().reg_dns_check:
        takes = domain_takes_mail(domain)
        if takes is False:
            return "email_domain", domain
        if takes is None:
            log.warning("dns UNKNOWN for %s — not blocked on an unknown", domain)
    return None


# --- the log, and the counts read from it -------------------------------------


def _count(db: Session, since_h: float, **eq) -> int:
    q = db.query(func.count(RegistrationAttempt.id)).filter(
        RegistrationAttempt.created_at >= utcnow() - timedelta(hours=since_h))
    for col, val in eq.items():
        q = q.filter(getattr(RegistrationAttempt, col) == val)
    return q.scalar() or 0


def record(db: Session, outcome: str, reason: str, ip: str, email: str = "", nonce: str = "",
           user_agent: str = "", detail: str = "", user_id: int | None = None) -> RegistrationAttempt:
    email = (email or "")[:255]
    row = RegistrationAttempt(outcome=outcome, reason=reason, ip=(ip or "")[:64], email=email,
                              email_domain=email.rsplit("@", 1)[1][:255] if "@" in email else "",
                              nonce=(nonce or "")[:40], user_agent=(user_agent or "")[:255],
                              detail=(detail or "")[:255], user_id=user_id)
    db.add(row)
    db.commit()
    return row


class Refusal:
    """A refused post: the reason for the log, the sentence for the screen."""

    def __init__(self, reason: str, attempt_id: int | None):
        self.reason = reason
        self.attempt_id = attempt_id
        self.message = _HUMAN.get(reason) or (
            "Registration could not be completed. Please reload the page and try again"
            + (f" (reference R-{attempt_id})." if attempt_id else "."))


def judge(db: Session, *, ip: str, user_agent: str, form: dict, email: str) -> Refusal | dict:
    """The whole guard for one form post. Returns a `Refusal` (already logged),
    or {"nonce": …} for a post that may go on to validation and, if that
    passes, to `record(ACCEPTED, …)`. Creates no user and sends no mail."""
    s = get_settings()

    def refuse(reason: str, detail: str = "", nonce: str = "", log_it: bool = True) -> Refusal:
        row = record(db, REJECTED, reason, ip, email, nonce, user_agent, detail) if log_it else None
        return Refusal(reason, row.id if row else None)

    if not is_open(db):
        return refuse("closed")
    if _count(db, 1, ip=ip) >= FLOOD_ROWS:
        return refuse("flood", log_it=False)
    filled = [h for h in HONEYPOTS if (form.get(h) or "").strip()]
    if filled:
        return refuse("honeypot", "filled: " + ", ".join(filled))
    raw = form.get("ticket") or ""
    if not raw:
        return refuse("no_ticket")
    ticket = read_ticket(raw)
    if ticket is None:
        return refuse("bad_ticket")
    nonce, age = ticket["n"], time.time() - ticket["t"]
    if age > TICKET_MAX_AGE_S:
        return refuse("ticket_expired", f"{int(age)} s old", nonce)
    if age < s.reg_min_fill_s:
        return refuse("too_fast", f"posted {age:.1f} s after the form was served", nonce)
    if db.query(RegistrationAttempt.id).filter_by(nonce=nonce, outcome=ACCEPTED).first():
        return refuse("replay", nonce=nonce)
    if not pow_ok(nonce, form.get("pow") or "", ticket["w"]):
        return refuse("pow", nonce=nonce)
    if _count(db, 1, ip=ip) >= IP_ATTEMPTS_HOUR:
        return refuse("rate_ip", nonce=nonce)
    if (form.get("answer") or "").strip() != str(ticket["q"][0] + ticket["q"][1]):
        return refuse("captcha", nonce=nonce)
    if not email:
        return {"nonce": nonce}                  # the form's own "email is required" answers this one
    problem = email_problem(db, email)
    if problem:
        return refuse(problem[0], problem[1], nonce)
    norm = normalize_email(email)
    named = db.query(func.count(RegistrationAttempt.id)).filter(
        RegistrationAttempt.created_at >= utcnow() - timedelta(hours=24),
        RegistrationAttempt.email.in_({email, norm})).scalar() or 0
    if named >= EMAIL_ATTEMPTS_DAY:
        return refuse("rate_email", nonce=nonce)
    if _count(db, 24, ip=ip, outcome=ACCEPTED) >= IP_ACCEPTED_DAY:
        return refuse("rate_ip_day", nonce=nonce)
    if _count(db, 1, outcome=ACCEPTED) >= MAIL_CAP_HOUR:
        return refuse("mail_cap", nonce=nonce)
    return {"nonce": nonce}


# --- the admin's reading -------------------------------------------------------


def summary(db: Session) -> dict:
    """Counts for /admin/registrations, straight from the log."""
    out = {"open": is_open(db), "windows": {}}
    for label, hours in (("24 h", 24), ("7 d", 168)):
        rows = (db.query(RegistrationAttempt.outcome, RegistrationAttempt.reason, func.count(RegistrationAttempt.id))
                .filter(RegistrationAttempt.created_at >= utcnow() - timedelta(hours=hours))
                .group_by(RegistrationAttempt.outcome, RegistrationAttempt.reason).all())
        by = {}
        for outcome, reason, n in rows:
            by[reason if outcome == REJECTED else ACCEPTED] = n
        out["windows"][label] = {"accepted": by.pop(ACCEPTED, 0), "rejected": sum(by.values()),
                                 "reasons": sorted(by.items(), key=lambda kv: -kv[1])}
    out["top_ips"] = (db.query(RegistrationAttempt.ip, func.count(RegistrationAttempt.id))
                      .filter(RegistrationAttempt.created_at >= utcnow() - timedelta(hours=24),
                              RegistrationAttempt.outcome == REJECTED)
                      .group_by(RegistrationAttempt.ip).order_by(func.count(RegistrationAttempt.id).desc())
                      .limit(8).all())
    return out
