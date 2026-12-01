"""What the platform's emergency-stop flag IS — its wording, in one place
(audit RM-01, v5.239). Words only: this module reads and writes nothing.

THE FACT. `RiskLimits.emergency_stop` is a row on this platform. It is
read by the Risk Manager page and by the sweeper (which skips users whose
flag is already on). NO EXECUTOR READS IT: there is no route that serves
it to one, and Iron Rule 1 forbids the platform to instruct an executor.
The v18 executor obeys its own GLOBAL_STOP file and kill switch on the
executor box; v7 obeys its own guard. Until 5.238 the button, the banner,
the notification and the Telegram alert all said "All trading halted" —
on the operator accounts for three and a half months while both executors
kept trading. A person told "halted" does not reach for the real stop.

So the label says what the flag does and what it does not. The flag's
behaviour is unchanged; every set and clear is still written to the audit
log with its actor (Iron Rule 3).
"""
from __future__ import annotations

# Shown on the Risk Manager, set or not.
TRUTH = ("The v18 and v7 executors do not read this flag: "
         "it stops no trading by itself.")
REAL_STOP = ("To actually stop trading, use the executor's own stop on the executor box "
             "(v18: the GLOBAL_STOP file / kill switch; v7: its own halt). "
             "What the executors themselves report is on the Dashboard KILL SWITCH cards.")

# Audit-log detail for NEW events (old rows keep the words they were written with).
NOT_READ = "platform record only; executors do not read it; no trading stopped by this"
AUDIT_SET = f"EMERGENCY-STOP FLAG set ({NOT_READ})"
AUDIT_CLEARED = "emergency-stop flag cleared (platform record only; executors do not read it)"


def audit_auto(reason: str) -> str:
    return f"AUTO EMERGENCY-STOP FLAG set: {reason} ({NOT_READ})"


# In-app notification + Telegram.
NOTIFY_SET_TITLE = "Emergency-stop flag set"
NOTIFY_SET_BODY = ("Platform flag recorded. The v18 and v7 executors do not read it, so NO trading "
                   "has been stopped by this. To stop trading use the executor's own stop "
                   "(GLOBAL_STOP / kill switch). Clear the flag from the Risk Manager.")
NOTIFY_AUTO_TITLE = "🚩 Auto emergency-stop flag set"


def notify_auto_body(reason: str) -> str:
    return (f"Risk limit breached: {reason}. The platform set its emergency-stop flag. "
            "The v18 and v7 executors do not read this flag, so trading has NOT been stopped by it. "
            "To stop trading use the executor's own stop (GLOBAL_STOP / kill switch). "
            "Review and clear the flag from the Risk Manager.")
