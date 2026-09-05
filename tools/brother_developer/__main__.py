from __future__ import annotations

import json
import sys
from pathlib import Path

from . import ledger as L, manifest as M, memory as MEM, repo_map as R, test_engine as T

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]                      # /home/user or /srv — the workspace holding the repos
EVIDENCE = HERE / "evidence"
LEDGER = L.Ledger(HERE / "ledger" / "ledger.jsonl")


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    cmd = a[0] if a else "help"
    if cmd == "manifest":
        m = M.build(ROOT, task=" ".join(a[1:]) or "manifest", tools=["manifest"])
        EVIDENCE.mkdir(exist_ok=True)
        (EVIDENCE / f"{m['run_id']}.json").write_text(json.dumps(m, indent=2, default=str))
        LEDGER.append("manifest", {"run_id": m["run_id"], "fingerprint": m["config_fingerprint"]})
        print(json.dumps({k: m[k] for k in ("run_id", "repos", "config_fingerprint")}, indent=2, default=str))
    elif cmd == "scan":
        out = {r: {k: v for k, v in R.scan_repo(ROOT / r).items() if k != "entries"}
               for r in M.REPOS if (ROOT / r).exists()}
        print(json.dumps(out, indent=2))
    elif cmd == "test":
        res = T.run(ROOT / a[1], python=sys.executable)
        LEDGER.append("test", {"repo": a[1], "verdict": res["verdict"]})
        print(json.dumps({k: v for k, v in res.items() if k != "tail"}, indent=2))
    elif cmd == "ledger":
        print(json.dumps(LEDGER.verify(), indent=2))
    elif cmd == "memory":
        mem = MEM.Memory(HERE / "memory")
        print(json.dumps({"bugs": [b["id"] + " · " + b["problem"][:60] for b in mem.bugs()],
                          "adrs": mem.adrs()}, indent=2))
    else:
        print("usage: manifest | scan | test <repo> | ledger verify | memory list")


if __name__ == "__main__":
    main()
