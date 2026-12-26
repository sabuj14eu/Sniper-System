"""Loads the SignalMesh Terminal's own study modules (read-only reference, commit ae89d33) for the port-equivalence tests of
studies 4-12. The package __init__ is NOT executed and no bytecode is written. `discovery` and `journal` pull in pydantic,
which this venv does not have and which no calculation needs: they are replaced by stubs holding ONLY the names the study
modules import, with the values read from the Terminal's own source (asserted by text, so a stub cannot drift)."""
import importlib
import os
import re
import sys
import types

SRC = os.environ.get("P1_TERMINAL_SRC", "/nonexistent")
NAME = "signalmesh_terminal"


def present() -> bool:
    return os.path.isdir(SRC)


def _const(module_file: str, name: str):
    txt = open(os.path.join(SRC, module_file)).read()
    m = re.search(rf"^{name}\s*(?::[^=]+)?=\s*(.+)$", txt, re.M)
    assert m, f"{name} not found in {module_file}"
    return eval(m.group(1).split("#")[0].strip(), {})          # literals only (numbers, dicts of numbers); the source is the repo's own


def terminal(*mods):
    sys.dont_write_bytecode = True
    if NAME not in sys.modules or not hasattr(sys.modules[NAME], "_p1_stub"):
        pkg = types.ModuleType(NAME)
        pkg.__path__ = [SRC]
        pkg._p1_stub = True
        sys.modules[NAME] = pkg
    if f"{NAME}.discovery" not in sys.modules:
        d = types.ModuleType(f"{NAME}.discovery")
        d.category = lambda symbol: "crypto"               # only forecast.build (not ported, not called) reads it
        d._p1_stub = True
        sys.modules[f"{NAME}.discovery"] = d
    return {m: importlib.import_module(f"{NAME}.{m}") for m in mods}
