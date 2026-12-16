#!/usr/bin/env python3
"""P597 Stage-0 slot helpers.

Subcommands used by the workflow shell blocks (no inline Python in YAML):
  sample      normalize one fake/real judge sample into a strict raw.jsonl record
  oracle      validate one activation-oracle record into oracle.jsonl
  callgrind   extract per-symbol Ir totals from callgrind_annotate output
  provenance  assemble provenance.json from captured commit/tree files
  --selftest  run the digest selftest AND the offline shell emulation
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCENARIOS = ("grow64", "grow1k", "growmix", "regrow", "large", "wild", "phase")
COMPARATORS = ("x", "xa", "b2", "mi")
ARMS = ("b", "x", "xa", "b2", "mi")
CALL_ARMS = {"sefer": ("a_dealloc", "a_alloc", "flush_run", "alloc_small", "pop_free", "find_segment_with_free_impl", "carve_block_with_refill"),
             "sefer-fd": ("a_dealloc", "a_alloc", "flush_run", "alloc_small", "pop_free", "find_segment_with_free_impl", "carve_block_with_refill"),
             "mi": ("mi_free", "mi_malloc_aligned")}
ACTIVATION = ("fd_frees", "own_small_frees", "registry_magazine_pushes", "fd_links", "fd_pending_hits", "fd_scalar_allocs", "directory_sets", "directory_clears", "own_small_free_share", "cfg_active", "compiled_marker")


class Invalid(ValueError):
    pass


def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d: raise Invalid("duplicate JSON key: " + k)
        d[k] = v
    return d


def load(s):
    try:
        return json.loads(s, object_pairs_hook=unique, parse_constant=lambda x: (_ for _ in ()).throw(Invalid("non-finite JSON: " + x)))
    except (json.JSONDecodeError, UnicodeError) as e:
        raise Invalid("invalid JSON: " + str(e))


def fail(msg):
    print("P597 slot tools: " + msg, file=sys.stderr)
    raise SystemExit(2)


def read_single_record(path):
    text = Path(path).read_text(encoding="utf-8")
    if not text.endswith("\n") or text.count("\n") != 1:
        fail("expected exactly one JSON record ending in a single newline: " + str(path))
    r = load(text)
    if type(r) is not dict:
        fail("record is not a JSON object")
    return r


def require_number(r, key):
    x = r.get(key)
    if type(x) not in (int, float) or not math.isfinite(x) or x <= 0:
        fail("invalid or missing judge field: " + key)
    return float(x)


def cmd_sample(a):
    if a.round not in range(7): fail("round must be 0..6")
    if a.comparator not in COMPARATORS: fail("invalid comparator")
    if a.arm not in ARMS: fail("invalid arm")
    if a.position not in range(1, 5): fail("block position must be 1..4")
    expected = "b" if a.position in (1, 4) else a.comparator
    if a.arm != expected:
        fail(f"ABBA identity violated: position {a.position} requires arm {expected}, got {a.arm}")
    r = read_single_record(a.raw)
    if type(r["checksum"]) is not int: fail("checksum is not integer")
    require_number(r, "ns_per_op")
    require_number(r, "peak_rss")
    r.update(scenario=a.scenario, round=a.round, comparator=a.comparator, block_position=a.position, arm=a.arm, seed=1, scale=1)
    print(json.dumps(r, separators=(",", ":"), allow_nan=False))


def cmd_oracle(a):
    if a.arm not in ("x", "xa"): fail("oracle arm must be x or xa")
    r = read_single_record(a.raw)
    o = r.get("p597_activation_oracle")
    if not isinstance(o, dict): fail("missing P597 activation oracle")
    if any(k not in o for k in ACTIVATION): fail("incomplete oracle keys")
    if o["cfg_active"] is not True or o["compiled_marker"] is not True:
        fail("oracle cfg/compiled marker absent")
    for k in ACTIVATION[:8]:
        if type(o[k]) is not int or o[k] < 0: fail("invalid oracle diagnostic counter: " + k)
    share = o["own_small_free_share"]
    if type(share) not in (int, float) or not math.isfinite(share) or share < 0:
        fail("invalid own_small_free_share")
    if o["own_small_frees"] <= 0 or o["fd_frees"] / o["own_small_frees"] < .99 or share < .99:
        fail("FD activation below .99")
    if o["registry_magazine_pushes"] != 0: fail("unexpected registry magazine pushes")
    if type(r["checksum"]) is not int: fail("checksum is not integer")
    o.update(scenario=a.scenario, arm=a.arm, checksum=r["checksum"])
    print(json.dumps(o, separators=(",", ":"), allow_nan=False))


def cmd_callgrind(a):
    if a.arm not in CALL_ARMS: fail("invalid callgrind arm")
    if a.cache not in ("yes", "no"): fail("cache must be yes or no")
    symbols = CALL_ARMS[a.arm]
    r = read_single_record(a.raw)
    if type(r["checksum"]) is not int: fail("raw checksum is not integer")
    text = Path(a.annotate).read_text(encoding="utf-8", errors="replace")
    ir = {}
    # callgrind_annotate self-cost columns begin with the whole-run Ir; require an exact function row.
    for line in text.splitlines():
        for sym in symbols:
            if re.search(r"(?:^|\s)" + re.escape(sym) + r"(?:$|\s|\()", line):
                m = re.match(r"\s*([0-9,]+)\s+.*\b" + re.escape(sym) + r"\b", line)
                if m: ir[sym] = int(m.group(1).replace(",", ""))
    missing = [s for s in symbols if s not in ir]
    if missing: fail("missing callgrind_annotate Ir totals: " + ",".join(missing))
    print(json.dumps({"scenario": a.scenario, "arm": a.arm, "scale": float(a.scale), "cache_sim": a.cache == "yes", "checksum": r["checksum"], "ir": ir}, separators=(",", ":")))


def cmd_provenance(a):
    d = Path(a.dir)
    commit = (d / "commit.txt").read_text(encoding="utf-8").strip()
    tree = (d / "tree.txt").read_text(encoding="utf-8").strip()
    if not commit or not tree: fail("empty provenance identity")
    (d / "provenance.json").write_text(json.dumps({"clean": True, "commit": commit, "tree": tree}, separators=(",", ":")) + "\n", encoding="utf-8")


def selftest():
    sys.path.insert(0, str(HERE))
    import p597_results_digest as digest
    digest.selftest()
    bash = os.environ.get("P597_EMUL_BASH")
    if not bash:
        bash = shutil.which("bash") or "bash"
        def is_wsl(b):
            r = subprocess.run([b, "-c", "uname -r"], capture_output=True, text=True)
            return "microsoft" in r.stdout.lower()
        # A bare "bash" on Windows can resolve to WSL's System32 bash, which cannot
        # map drive-letter paths (no cygpath); prefer an msys/git bash when present.
        if is_wsl(bash):
            for cand in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
                if os.path.exists(cand) and not is_wsl(cand):
                    bash = cand
                    break
    repo = str(HERE.parent.parent.parent)
    scratch = os.path.join(repo, "target", "p597-emul-scratch")
    emul = str(HERE / "p597_shell_emul.py").replace("\\", "/")
    # The emulator runs under this same interpreter (no shebang resolution);
    # it converts paths itself for the target bash where needed.
    p = subprocess.run([sys.executable, emul, repo, scratch, bash], text=True, capture_output=True)
    shutil.rmtree(scratch, ignore_errors=True)
    sys.stdout.write(p.stdout)
    if p.stderr.strip():
        sys.stderr.write("emulation stderr (tail):\n" + p.stderr[-4000:] + "\n")
    if p.returncode != 0:
        fail("offline shell emulation failed with rc=" + str(p.returncode))
    print("P597 slot tools selftest: ok (digest selftest + offline shell emulation)")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--selftest", action="store_true")
    sub = p.add_subparsers(dest="cmd")
    q = sub.add_parser("sample")
    q.add_argument("--raw", required=True)
    q.add_argument("--scenario", required=True)
    q.add_argument("--round", type=int, required=True)
    q.add_argument("--comparator", required=True)
    q.add_argument("--position", type=int, required=True)
    q.add_argument("--arm", required=True)
    q = sub.add_parser("oracle")
    q.add_argument("--raw", required=True)
    q.add_argument("--scenario", required=True)
    q.add_argument("--arm", required=True)
    q = sub.add_parser("callgrind")
    q.add_argument("--arm", required=True)
    q.add_argument("--scenario", required=True)
    q.add_argument("--scale", required=True)
    q.add_argument("--cache", required=True)
    q.add_argument("--annotate", required=True)
    q.add_argument("--raw", required=True)
    q = sub.add_parser("provenance")
    q.add_argument("--dir", required=True)
    a = p.parse_args()
    if a.selftest and a.cmd is None:
        try:
            selftest()
            return 0
        except (Invalid, AssertionError) as e:
            print("P597 slot tools selftest: " + str(e), file=sys.stderr)
            return 2
    if a.cmd is None:
        p.print_usage(sys.stderr)
        return 2
    try:
        {"sample": cmd_sample, "oracle": cmd_oracle, "callgrind": cmd_callgrind, "provenance": cmd_provenance}[a.cmd](a)
        return 0
    except Invalid as e:
        fail(str(e))
    except (OSError, KeyError, TypeError) as e:
        fail(str(e))


if __name__ == "__main__":
    sys.exit(main())
