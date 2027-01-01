"""5.321 — what the Investment Plan may reach, held by reading its source, not its promises.

It is research support. It reads closed daily bars of three tables, does arithmetic, and writes the user's own
plan rows. These tests fail when a later change makes it import a signal, a lane, an executor, the Trading
Terminal, a network client or a language model; when a pure module starts to read the database; when the page
modules write anything but the two plan tables; or when the page is opened to standard users without a decision.
"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PURE = ("rules", "quality", "history", "plan", "judge", "card")
STDLIB = set(sys.stdlib_module_names)
NETWORK = {"httpx", "requests", "urllib3", "aiohttp", "socket", "http", "websockets", "websocket", "smtplib", "ftplib", "subprocess", "asyncio", "xmlrpc", "ssl",
           "telnetlib", "poplib", "imaplib", "nntplib", "socketserver", "multiprocessing", "ctypes"}

# module -> {imported module: names allowed from it (None = any)}; a module not listed here may not be imported at all.
ALLOWED = {
    "investplan/models.py": {"sqlalchemy": None, "sqlalchemy.orm": None, "app.database": {"Base"}, "app.models.user": {"utcnow"}},
    "investplan/adapters.py": {"sqlalchemy": None, "sqlalchemy.orm": None, "investplan.rules": None, "cryptohunter.models": {"ChCandle"},
                               "stockhunter.models": {"ShBar"}, "stockhunter.clock": None, "app.models.trading": {"Candle"},
                               "app.services.broker_clock": {"offset_s"}},
    "investplan/page.py": {"sqlalchemy.orm": None, "investplan": None, "investplan.models": None, "investplan.rules": None},
    "app/routers/investment.py": {"fastapi": None, "fastapi.concurrency": {"run_in_threadpool"}, "fastapi.responses": None, "sqlalchemy.orm": None, "app.database": {"get_db"}, "app.deps": {"current_user"},
                                  "app.models.user": {"User"}, "app.services.audit": {"audit"}, "app.templating": {"templates"}, "investplan.models": None,
                                  "investplan.page": None, "investplan.rules": None, "urllib.parse": {"urlencode"}, "investplan": {"card"},
                                  "app.services.investplan_message": {"send_card"}},
    # 5.322 — the ONE file of it that may reach the platform's sender (his word of 1 Jan 2027: the card goes to his Telegram)
    "app/services/investplan_message.py": {"sqlalchemy.orm": None, "app.services.notify": {"notify_user"}},
    # 5.323 — the sweeper's job that tells the OWNER of a saved plan when it turns (his word of 1 Jan 2027). It sends through the one file above.
    "app/services/investplan_watch.py": {"sqlalchemy.orm": None, "app.services.audit": {"audit"}, "app.services.investplan_message": {"send_card"}, "investplan": {"card"},
                                         "investplan.models": {"IpPlan", "IpPlanRevision"}, "investplan.page": {"card_of", "data_sound", "judge_plan", "near_steps"}, "investplan.rules": {"RULES", "RULES_HASH"}},
    "scripts/investplan_fetch_daily.py": {"app.database": {"SessionLocal"}, "cryptohunter.candles": {"upsert_candles", "validate_coverage"},
                                          "cryptohunter.clock": {"aware"}, "cryptohunter.history": {"page_klines"}, "cryptohunter.models": {"ChCandle"},
                                          "cryptohunter.provider.base": {"ProviderError"}, "cryptohunter.provider.binance": {"BinanceProvider"}},
}
BANNED_NAME = re.compile(r"signal|dispatch|executor|order_send|place_order|intent|candidate|\blane|strateg|anthropic|openai|\bllm\b|gemini|webhook|telegram|notify", re.I)
BANNED_IN_THE_SENDER = re.compile(r"signal|dispatch|executor|order_send|place_order|intent|candidate|\blane|strateg|anthropic|openai|\bllm\b|gemini|webhook", re.I)


def imports(source: str) -> list[tuple[str, str | None]]:
    """[(module, name)] of every import in the source, wherever it stands (top of the file or inside a function)."""
    out = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            out += [(a.name, None) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            out += [(node.module or "", a.name) for a in node.names]
    return out


def violations(source: str, allowed: dict) -> list[str]:
    """Imports that are neither the standard library (network modules excepted) nor on the file's allow list."""
    bad = []
    for mod, name in imports(source):
        top = mod.split(".")[0]
        if mod in allowed:
            if allowed[mod] is not None and name is not None and name not in allowed[mod]:
                bad.append(f"{mod}.{name}")
        elif mod == "urllib.request" or (mod == "urllib" and name in (None, "request")):       # `import urllib.request`, `from urllib import request`
            bad.append("urllib.request")
        elif top in STDLIB and top not in NETWORK:
            continue
        else:
            bad.append(mod if name is None else f"{mod}.{name}")
    return bad


def identifiers(source: str) -> set[str]:
    """Every name the CODE uses (names, attributes, imports, calls); docstrings and comments are not code."""
    out = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name):
            out.add(node.id)
        elif isinstance(node, ast.Attribute):
            out.add(node.attr)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            out.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            out.update(a.name for a in node.names)
            if isinstance(node, ast.ImportFrom):
                out.add(node.module or "")
    return out


def calls(source: str, on: str = "db") -> set[str]:
    """`db.y(...)` → 'y' for every method called on the database session (every function here names it `db`)."""
    return {n.func.attr for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name) and n.func.value.id == on}


def session_names(source: str) -> set[str]:
    """The names a Session is held under: any parameter annotated `Session`, and any name bound from SessionLocal()."""
    out = set()
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.arg) and n.annotation is not None and "Session" in ast.unparse(n.annotation):
            out.add(n.arg)
        elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and "SessionLocal" in ast.unparse(n.value.func):
            out.update(t.id for t in n.targets if isinstance(t, ast.Name))
    return out


def _src(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_the_guard_itself_catches_what_it_is_for():
    assert violations("import httpx\n", {}) == ["httpx"]
    assert violations("def f():\n    from app.services.tt import gate\n", {}) == ["app.services.tt.gate"]
    assert violations("from cryptohunter.models import ChSignal\n", {"cryptohunter.models": {"ChCandle"}}) == ["cryptohunter.models.ChSignal"]
    assert violations("import urllib.request\nimport math\nfrom datetime import date\n", {}) == ["urllib.request"]
    assert violations("from cryptohunter.models import ChCandle\nimport json\n", {"cryptohunter.models": {"ChCandle"}}) == []
    assert violations("from urllib import request\n", {}) == ["urllib.request"]            # three holes the review of 1 Jan walked through
    assert violations("import asyncio\n", {}) == ["asyncio"] and violations("import xmlrpc.client\n", {}) == ["xmlrpc.client"]
    assert violations("from urllib.parse import urlencode\n", {"urllib.parse": {"urlencode"}}) == []
    assert {"send_order", "mt5"} <= identifiers("def go(mt5):\n    '''no signal here'''\n    return mt5.send_order(1)\n")
    assert "signal" not in " ".join(identifiers("def go():\n    '''no signal here'''\n    return 1  # signal\n")).lower()
    assert calls("db.add(x)\ndb.commit()\nseen.add(1)\n") == {"add", "commit"}
    assert session_names("def f(s: Session, n: int): ...\ndef g(db: Session = Depends(get_db)): ...\n") == {"s", "db"}


def test_the_five_pure_modules_import_only_the_standard_library_and_the_rules():
    for name in PURE:
        bad = violations(_src(f"investplan/{name}.py"), {"investplan.rules": None})
        assert not bad, f"investplan/{name}.py imports {bad}: a pure module takes bars in and gives numbers out, nothing else"


def test_every_other_file_imports_only_what_is_written_down_for_it():
    for rel, allowed in ALLOWED.items():
        bad = violations(_src(rel), allowed)
        assert not bad, f"{rel} imports {bad}: not on its list (tests/test_investplan_guard_5321.py ALLOWED)"
    listed = {f"investplan/{n}.py" for n in PURE} | set(ALLOWED) | {"investplan/__init__.py"}
    found = {f"investplan/{p.name}" for p in (ROOT / "investplan").glob("*.py")}
    assert found <= listed, f"a new file in investplan/ with no import list: {sorted(found - listed)}"
    assert not violations(_src("investplan/__init__.py"), {})


def test_one_file_sends_the_card_and_it_reaches_the_users_own_chat_only():
    """5.322. The sender is `notify_user` and nothing else: it takes ONE user id, so the card of a plan cannot go to another
    user, a channel or a service; the file holds no session call of its own and names nothing of a signal or an executor."""
    src = _src("app/services/investplan_message.py")
    hit = sorted(i for i in identifiers(src) if BANNED_IN_THE_SENDER.search(i))
    assert not hit, f"the sender uses {hit}"
    assert not calls(src), f"the sender calls the session itself: {sorted(calls(src))}"
    sends = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
    assert [n.func.id for n in sends if n.func.id not in ("str", "type")] == ["notify_user"], "one call leaves this file, and it is notify_user"
    only = [rel for rel in list(ALLOWED) + [f"investplan/{n}.py" for n in PURE] if "notify" in _src(rel) and rel != "app/services/investplan_message.py"]
    assert not only, f"{only} names the notifier: only app/services/investplan_message.py may"
    assert _src("app/routers/investment.py").count("send_card(") == 1, "the router sends a card in one place (_send)"


def test_the_job_that_tells_a_plans_owner_appends_one_kind_of_row_and_sends_through_the_one_file():
    """5.323. The sweeper's job reads the plans, sends through `send_card` (so: to the plan's own user, under his own
    switch) and appends a row of kind STATE — since 5.324 also of kind NEAR (the price came to a buying step), and of no
    third kind. It changes no plan's state, removes nothing, and only the sweeper calls it."""
    src = _src("app/services/investplan_watch.py")
    hit = sorted(i for i in identifiers(src) if BANNED_IN_THE_SENDER.search(i))
    assert not hit, f"the job uses {hit}"
    assert session_names(src) == {"db"} and not calls(src) & {"delete", "merge", "execute", "update", "add_all", "bulk_insert_mappings", "bulk_save_objects"}
    tree = ast.parse(src)
    added = [ast.unparse(n.args[0].func) for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add"
             and isinstance(n.func.value, ast.Name) and n.func.value.id == "db"]
    assert added == ["IpPlanRevision"], f"the job adds {added}"
    row = next(n.args[0] for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add"
               and isinstance(n.func.value, ast.Name) and n.func.value.id == "db")
    assert ast.unparse(next(k.value for k in row.keywords if k.arg == "kind")) == "kind", "the row's kind is the one name set just above"
    kinds = sorted(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign) and [ast.unparse(t) for t in n.targets] == ["kind"])
    assert kinds == ["NEAR", "STATE"], f"the job writes rows of kind {kinds}"
    assert src.count("send_card(") == 1 and "p.user_id" in src[src.index("send_card("):][:40], "one message, to the plan's own user"
    assert not re.search(r"\.state\s*=[^=]", src) and "IpPlan(" not in src, "the plan itself is never changed or made here: a review is the user's act"
    assert re.search(r"\.state\s*=[^=]", "p.state = 'REVIEWED'") and not re.search(r"\.state\s*=[^=]", "p.state == 'REVIEWED'")
    users = sorted(str(p.relative_to(ROOT)) for d in ("app", "investplan", "agents", "scripts") for p in (ROOT / d).rglob("*.py")
                   if p.name != "investplan_watch.py" and "investplan_watch" in p.read_text(encoding="utf-8")
                   and any("investplan_watch" in f"{m}.{n}" for m, n in imports(p.read_text(encoding="utf-8"))))      # an import, not a mention in a docstring
    assert users == ["app/services/sweeper.py"], f"called from {users}"
    planted = src.replace("from investplan.rules import RULES, RULES_HASH", "from investplan.rules import RULES, RULES_HASH\nfrom app.services.tt import gate")
    assert violations(planted, ALLOWED["app/services/investplan_watch.py"]) == ["app.services.tt.gate"]
    assert violations(src.replace("from app.services.audit import audit", "from app.services.notify import send_telegram"), ALLOWED["app/services/investplan_watch.py"])


def test_no_code_of_it_names_a_signal_a_lane_an_executor_a_strategy_a_notifier_or_a_language_model():
    for rel in [f"investplan/{n}.py" for n in PURE] + ["investplan/models.py", "investplan/adapters.py", "investplan/page.py", "app/routers/investment.py"]:
        hit = sorted(i for i in identifiers(_src(rel)) if BANNED_NAME.search(i))
        assert not hit, f"{rel} uses {hit}"
    hit = sorted(i for i in identifiers(_src("scripts/investplan_fetch_daily.py")) if BANNED_NAME.search(i))
    assert not hit, f"the history tool uses {hit}"


def test_only_the_router_writes_and_only_the_two_plan_tables():
    """(Since 5.323 the sweeper's job appends rows of kind STATE too: its own test is above.)"""
    writes = {"add", "add_all", "commit", "flush", "delete", "merge", "execute", "bulk_insert_mappings", "bulk_save_objects", "update"}
    for name in PURE + ("adapters", "page"):
        assert session_names(_src(f"investplan/{name}.py")) <= {"db"}, f"investplan/{name}.py holds a session under another name than db"
        src = _src(f"investplan/{name}.py")
        used = calls(src) & (writes - {"execute"})
        assert not used, f"investplan/{name}.py calls {sorted(used)}: it reads, the router writes"
        for n in ast.walk(ast.parse(src)):                      # db.execute is allowed for a SELECT built right there, and for nothing else
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "execute":
                assert n.args and ast.unparse(n.args[0]).startswith("select("), f"investplan/{name}.py: execute of something that is not a select"
    tree = ast.parse(_src("app/routers/investment.py"))
    bound = {t.id: n.value.func.id for n in ast.walk(tree) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name)
             for t in n.targets if isinstance(t, ast.Name)}                       # item = IpPlan(...)
    made = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add" and isinstance(n.func.value, ast.Name) and n.func.value.id == "db":
            a = n.args[0]
            made.add(a.func.id if isinstance(a, ast.Call) and isinstance(a.func, ast.Name) else bound.get(a.id) if isinstance(a, ast.Name) else ast.unparse(a))
    assert made == {"IpPlan", "IpPlanRevision"}, f"the router adds {made}"
    assert session_names(_src("app/routers/investment.py")) == {"db"}
    assert not calls(_src("app/routers/investment.py")) & {"delete", "merge", "execute", "update", "add_all"}      # append-only: no row is changed or removed
    assert ".delete(" not in _src("app/routers/investment.py") and ".delete(" not in _src("investplan/page.py")
    posts = re.findall(r"@router\.(post|put|patch|delete)\(([^)]*)\)", _src("app/routers/investment.py"))
    assert posts == [("post", 'PREFIX + "/plan"'), ("post", 'PREFIX + "/plan/{plan_id}/send"'), ("post", 'PREFIX + "/plan/{plan_id}/review"')]


def test_the_page_has_three_forms_that_write_and_runs_no_script_of_its_own():
    html = _src("app/templates/dash/investment/index.html")
    assert re.findall(r'<form method="post" action="([^"]+)"', html) == ["{{ prefix }}/plan", "{{ prefix }}/plan/{{ w.id }}/review", "{{ prefix }}/plan/{{ w.id }}/send"]
    assert "<script" not in html and "fetch(" not in html and "XMLHttpRequest" not in html


def test_the_adapters_read_three_tables_of_closed_daily_bars_and_nothing_else():
    src = _src("investplan/adapters.py")
    models = {name for mod, name in imports(src) if mod.endswith(".models") or mod.startswith("app.models")}
    assert models == {"ChCandle", "ShBar", "Candle"}
    assert src.count('"1d"') >= 3 and "5m" not in src and '"1h"' not in src


def test_the_page_is_not_opened_to_standard_users_without_a_decision():
    """5.321: /investment is closed to `standard` users, like both hunters (the allow list of app/services/access.py).
    Opening it is Shyam's decision; when he makes it, this test changes in the same commit."""
    from app.services import access

    assert "/investment" not in access._GET_EXACT and "/investment/plan" not in access._POST_EXACT
    assert not any("/investment".startswith(p) or p.startswith("/investment") for p in access._GET_PREFIX + access._POST_PREFIX)


def test_the_tables_are_made_at_start_and_carry_no_column_of_another_table():
    import app.models  # noqa: F401  (the import that registers every table)
    from app.database import Base

    assert {"ip_plans", "ip_plan_revisions"} <= set(Base.metadata.tables)
    for t in ("ip_plans", "ip_plan_revisions"):
        assert not Base.metadata.tables[t].foreign_keys, f"{t}: no foreign key, so no other table's delete can cascade into a saved plan"


def _d1() -> str:
    lines = [ln for ln in _src("docs/INVESTMENT_PLAN.md").splitlines() if ln.startswith('cd /srv/brotherbot && echo "== D1')]
    assert len(lines) == 1, "the document holds exactly one D1 block, on one physical line"
    return lines[0]


def test_block_d1_is_one_named_line_and_cannot_change_anything():
    """The same proof tests/test_start_here.py gives for S0: read-only connection, SELECT only, nothing written to a file."""
    line = _d1()
    low = line.lower()
    assert line.endswith('echo "== D1 done =="') and "READ-ONLY" in line.split(";")[0] and "default_transaction_read_only=on" in line
    for word in ("git pull", "git checkout", "git merge", "git reset", "git fetch", " up -d", "restart", " build", "insert ", "update ", "delete ",
                 "truncate", "drop ", "alter ", "create ", "docker compose down", "docker compose stop", "chmod", "chown", "--write"):
        assert word not in low, word
    for command in ("rm", "mv", "cp", "tee", "kill", "sudo", "curl", "wget", "pip", "dd", "touch", "mkdir", "sed", "python", "python3"):
        assert not re.search(r"(?<![a-z0-9_.-])" + command + r"(?![a-z0-9_.-])", low), command
    bare = line.replace("2>&1", "").replace(">=", "").replace("< /dev/null", "")
    assert ">" not in bare.replace("date > date", "")          # one SQL comparison: session day > date '2026-12-04'
    assert line.count("psql") == 1
    sqls = re.findall(r'P -Atc "(.*?)" 2>&1', line)
    assert len(sqls) == len(re.findall(r"P -Atc", line)) == 9
    for sql in sqls:
        assert sql.startswith("select "), sql[:40]
    assert "query_to_xml('select count(*) as c from ip_plans'" in line       # the one nested statement is a count


def test_block_d1_reads_daily_bars_of_the_three_stores_only():
    line = _d1()
    tables = set(re.findall(r"\bfrom ([a-z_]+)\b", line)) - {"q"}
    assert tables == {"ch_candles", "sh_bars", "candles", "ip_plans"}, tables
    assert line.count("tf='1d'") == 8 and "2026-12-04" in line


def test_the_document_names_the_rules_and_every_path_it_names_exists():
    from investplan.rules import RULES, RULES_VERSION

    doc = _src("docs/INVESTMENT_PLAN.md")
    assert f"`{RULES_VERSION}`" in doc and RULES["stock_history_cap"] in doc and "stock_after_23x5_witnessed" in doc
    assert RULES["stock_after_23x5_witnessed"] is False, "the flag moved: section 3 of docs/INVESTMENT_PLAN.md and this line move with it, on a D1 paste"
    for path in re.findall(r"`((?:docs|tests|scripts|investplan|app)/[A-Za-z0-9_./\-]+\.(?:md|py))`", doc):
        assert (ROOT / path).exists(), path


def test_the_image_ships_the_package_the_app_imports_at_start():
    """`app/models/__init__.py` imports `investplan.models`: an image without the folder is an app that does not start.
    The Dockerfile copies NAMED folders, so a new top-level package is absent until someone writes its line (found 1 Jan 2027,
    before any update). Read from the Dockerfile, and from every import of a top-level package under app/."""
    copied = {m.group(1) for m in re.finditer(r"^COPY ([A-Za-z0-9_]+) \./\1\s*$", _src("Dockerfile"), re.M)}
    assert "investplan" in copied, "Dockerfile does not COPY investplan/: the app would fail at import on the box"
    # the research image copies app/ too, and `from app.models...` runs app/models/__init__.py (review of 1 Jan)
    research = {m.group(1) for m in re.finditer(r"^COPY ([A-Za-z0-9_]+) \./\1\s*$", _src("Dockerfile.turning_point"), re.M)}
    assert "app" in research and "investplan" in research, "Dockerfile.turning_point copies app/ without investplan/: turning_point.run would not start"
    assert "scripts" in copied and "cryptohunter" in copied          # the history tool runs in the cryptohunter container
    local = {p.name for p in ROOT.iterdir() if p.is_dir() and (p / "__init__.py").exists()}
    used = set()
    for py in (ROOT / "app").rglob("*.py"):
        used |= {mod.split(".")[0] for mod, _ in imports(py.read_text(encoding="utf-8"))}
    missing = (used & local) - copied
    assert not missing, f"app/ imports {sorted(missing)} and the Dockerfile does not COPY it"
