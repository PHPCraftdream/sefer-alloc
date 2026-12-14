#!/usr/bin/env python3
"""P433 per-function Callgrind window table over the committed P428 archive
(task #433). Stdlib only; run ONLY as
`python -B -I docs/perf/p428/p428_callgrind_function_table.py`.

STRICTLY OFFLINE: this script reads ONLY the already-committed raw Callgrind
profiles `docs/perf/p428/results/{growmix,grow64}/callgrind_<scenario>_<arm>_rep<r>.out`
(8 files: 2 scenarios x OFF/ON x rep1/rep2, all committed verbatim; no archive
needs unpacking and none is unpacked). No measurement, no cargo, no
Valgrind/Callgrind is run here. The parser is IMPORTED from the P426 slot
(`docs/perf/p426/p426_callgrind.py`), never copied: every profile must pass
the imported fail-closed `check_window` oracle (unique marker with an explicit
`calls=1` record, toggle-collect containment, sum of self Ir == summary Ir,
marker inclusive == total, real-profile sanity bound) before any figure is
produced.

TABLE: functions inside the marker window only (toggle-collect: every function
with positive self Ir is the marker or reachable from it through calls>0
records — enforced by check_window; the script additionally restricts rows to
the marker plus that reachable set). Per row: scenario, arm, repeat, object
(basename of the Callgrind object; the full ob= strings are generic CI build
paths preserved byte-exact in the raw artifacts and are NOT reproduced here),
function, self Ir, incoming calls (sum of EXPLICIT `calls=` counts of records
whose callee is the function inside the window), and self-Ir share of the
total marker-window Ir (numerator and denominator named). Inclusive Ir is
NEVER summed.

PER-FREE DENOMINATOR: per cell, the free-call count is the sum of EXPLICIT
`calls=` records inside the marker window whose callee is the profiled free
symbol `<g1_wild_judge::enabled::run::Run>::free` (the window's deallocation
entry). This is the PROFILED call count under the marker — the denominator of
the per-free figures is free calls under the marker, NOT root operations. A
cell with no explicit free `calls=` record has NO reliable denominator and
reports n/a (never an implicit 1). `self Ir per free = self Ir / free calls`
per row, n/a when the denominator is n/a.

INVARIANT: the sum of self Ir over ALL table functions equals the total
marker-window Ir exactly (asserted per cell; a mismatch is an ERROR, not a
warning).

MODES: (default) regenerate the byte-exact generated block between the
BEGIN/END markers in `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md` and
write `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv`; idempotent.
`--check-report P` (P mandatory) byte-compares the generated block against the
block in P and writes nothing. `--print` prints the block and writes nothing.
`--selftest` builds a synthetic profile in a temp dir, checks the table math,
and rejects a corrupted profile whose self-Ir sum disagrees with its total.

No `__pycache__` is produced (`-B`); no output contains a machine path.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_PERF = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(_PERF, "p426"))

from p426_callgrind import (  # noqa: E402
    MARKER_PREFIX,
    SYNTHETIC_CREATOR,
    _reachable_keys,
    check_window,
    parse_callgrind,
)

RESULTS_DIR = os.path.join(_HERE, "results")
REPORT_PATH = os.path.abspath(os.path.join(
    _PERF, "P433_P428_CALLGRIND_FUNCTION_TABLE.md"))
CSV_PATH = os.path.abspath(os.path.join(
    _PERF, "P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv"))
GENERATOR_REL = "docs/perf/p428/p428_callgrind_function_table.py"
REPORT_REL = "docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md"
CSV_REL = "docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv"
CHECK_CMD = f"python -B -I {GENERATOR_REL} --check-report {REPORT_REL}"
SCENARIOS = ("growmix", "grow64")
ARMS = ("sefer_off", "sefer_on")
REPS = (1, 2)
MANIFEST_NAME = "manifest.sha256"
# The profiled deallocation entry of the marker window (the P428 slot free
# route, `Run::free` as symbolized by the diag build). Resolved by exact
# symbol-key matching against this substring; multiple distinct matching
# symbols fail closed, zero matching symbols with explicit calls = n/a.
FREE_SUBSTR = "run::Run>::free"
PCT_TOL = 1e-9

BEGIN_MARK = ("<!-- BEGIN GENERATED P433 P428 CALLGRIND FUNCTION TABLE "
              f"({GENERATOR_REL}, verbatim) -->")
END_MARK = "<!-- END GENERATED P433 P428 CALLGRIND FUNCTION TABLE -->"


class Fail(Exception):
    pass


def fail(msg: str) -> None:
    raise Fail("p428_callgrind_function_table: " + msg)


def read_text(path: str) -> str:
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8")


def read_provenance(scendir: str, scen: str) -> dict:
    """Run id, slot commit and base_main from the committed manifest '#'
    header (derived, never hand-entered; cross-checked across the two
    scenario manifests by the caller)."""
    out: dict[str, str | None] = {"run": None, "slot_commit": None,
                                  "base_main": None}
    for ln in read_text(os.path.join(scendir, MANIFEST_NAME)).splitlines():
        if ln.startswith("#"):
            parts = ln[1:].strip().split(":", 1)
            if len(parts) == 2 and parts[0] in out and out[parts[0]] is None:
                out[parts[0]] = parts[1].strip()
    for k, v in out.items():
        if not v:
            fail(f"{scen}: manifest header missing {k}")
    for k in ("slot_commit", "base_main"):
        if len(out[k]) != 40 or any(c not in "0123456789abcdef" for c in out[k]):
            fail(f"{scen}: manifest {k} is not a 40-hex commit hash")
    return out


def object_basename(obj: str) -> str:
    """Basename of the Callgrind object; full ob= strings embed generic CI
    build paths which are NOT reproduced in any output of this script."""
    return obj.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def analyze_cell(scen: str, arm: str, rep: int) -> dict:
    """Parse one committed profile, run the imported oracle, build the
    marker-window function table and the per-free denominator."""
    name = f"callgrind_{scen}_{arm}_rep{rep}.out"
    path = os.path.join(RESULTS_DIR, scen, name)
    prof = parse_callgrind(path)
    marker = f"{MARKER_PREFIX}{scen}_interval"
    label = f"{scen} {arm} rep{rep}"
    mkey = check_window(prof, marker, label, allow_synthetic=False)
    window = _reachable_keys(prof, mkey)
    window.add(mkey)
    total = prof.total_ir
    # Self Ir of window functions only (containment was verified above; this
    # restriction is the fail-closed belt to the oracle's braces).
    fns = [(k, v) for k, v in prof.self_ir.items() if k in window]
    ssum = sum(v for _k, v in fns)
    if ssum != total:
        fail(f"{label}: sum of window-function self Ir ({ssum}) != total "
             f"marker-window Ir ({total})")
    # Incoming calls: EXPLICIT `calls=` records inside the window only.
    incoming: dict = {}
    free_keys: set = set()
    free_calls = 0
    free_seen = False
    for caller, callee, calls, _incl, _w, explicit in prof.records:
        if not explicit or caller is None or caller not in window:
            continue
        if callee in window:
            incoming[callee] = incoming.get(callee, 0) + calls
        if FREE_SUBSTR in callee[1]:
            free_keys.add(callee)
            free_seen = True
            free_calls += calls
    if len(free_keys) > 1:
        fail(f"{label}: free-symbol substring {FREE_SUBSTR!r} matches "
             f"multiple symbols: {sorted(k[1] for k in free_keys)}")
    rows = []
    for key, self_ir in sorted(fns, key=lambda kv: (-kv[1], kv[0])):
        rows.append({
            "object": object_basename(key[0]),
            "function": key[1],
            "self_ir": self_ir,
            "incoming_calls": incoming.get(key),
            "share_num": self_ir,
            "share_den": total,
        })
    return {
        "scenario": scen, "arm": arm, "repeat": rep, "marker": marker,
        "marker_fn": mkey[1], "total_ir": total,
        "marker_self_ir": prof.self_ir.get(mkey, 0),
        "n_functions": len(rows), "rows": rows,
        "free_fn": (sorted(free_keys)[0][1] if free_keys else None),
        "free_calls": (free_calls if free_seen else None),
    }


def render_cell(cell: dict) -> list[str]:
    scen, arm, rep = cell["scenario"], cell["arm"], cell["repeat"]
    total = cell["total_ir"]
    out = [f"#### {scen} {arm} rep{rep} — marker `{cell['marker_fn']}`", ""]
    if cell["free_calls"] is None:
        fc = ("n/a (no explicit `calls=` record for the free symbol in the "
              "marker window — no reliable denominator)")
        spf = "n/a"
    else:
        fc = str(cell["free_calls"])
    out += [f"- total marker-window Ir (denominator of every share): {total}",
            f"- marker self Ir: {cell['marker_self_ir']}",
            f"- free-symbol function under the marker: {cell['free_fn']}",
            f"- free calls under the marker (sum of explicit `calls=` records "
            f"to `{cell['free_fn']}` inside the window; denominator of the "
            f"per-free figures — NOT root operations): {fc}",
            f"- functions in the window (rows below): {cell['n_functions']}",
            ""]
    out += ["| object | function | self Ir | incoming calls | self Ir share "
            "of window | self Ir per free |",
            "|---|---|---|---|---|---|"]
    for r in cell["rows"]:
        share = f"{100.0 * r['share_num'] / r['share_den']:.4f}% " \
                f"(self Ir {r['self_ir']} / total window Ir {total})"
        inc = str(r["incoming_calls"]) if r["incoming_calls"] is not None \
            else "n/a (no explicit `calls=` record)"
        if cell["free_calls"]:
            spf = f"{r['self_ir'] / cell['free_calls']:.4f} Ir/free call " \
                  f"(self Ir {r['self_ir']} / {cell['free_calls']} free calls)"
        else:
            spf = "n/a"
        out.append(f"| {r['object']} | {r['function']} | {r['self_ir']} | "
                   f"{inc} | {share} | {spf} |")
    out.append("")
    return out


def render_block(per_cell: list[dict], prov: dict) -> str:
    lines = [BEGIN_MARK, "",
             "# P428 Callgrind marker-window per-function table (GENERATED — "
             "task #433)", "",
             f"Generator: `{GENERATOR_REL}` (stdlib only, `python -B -I`, "
             "strictly offline). Verify byte-exactness with: "
             f"`{CHECK_CMD}`.", "",
             "Source: the 8 already-committed raw Callgrind profiles "
             "`docs/perf/p428/results/{growmix,grow64}/"
             "callgrind_<scenario>_<arm>_rep<r>.out` (OFF/ON, rep1/rep2), read "
             "directly by the IMPORTED P426 strict parser "
             "`docs/perf/p426/p426_callgrind.py`; every cell passed the "
             "imported fail-closed window oracle before any figure here was "
             "produced. No mi profile is parsed: the P428 archive contains "
             f"NO Callgrind mi profiles, and the P426 mi profiles are a "
             "DIFFERENT run at a different commit and are never substituted. "
             "Units: **Ir = instruction count** (instrumented diag build at "
             "scale 0.125) — NEVER time, cycles, ns, cache or TLB behavior. "
             "Every table lists only functions inside the marker window "
             "(`callgrind_free_<scenario>_interval` toggle-collect window); "
             "the per-cell invariant sum of self Ir over ALL rows == total "
             "marker-window Ir is ASSERTED per cell (exact, tolerance 0). "
             "Inclusive Ir is never summed. Percentages and per-free figures "
             "always name their numerator and denominator.", "",
             "Provenance (read from the committed "
             "`docs/perf/p428/results/README.md`-accompanying per-scenario `manifest.sha256` '#' headers, "
             "cross-checked to agree between the two scenario manifests, "
             "never hand-entered): archive run id "
             f"{prov['run']}; slot commit `{prov['slot_commit']}`; the raw "
             "profiles were recorded on base `main` "
             f"`{prov['base_main']}`. "
             "The parser reads "
             "the committed files; nothing is downloaded, measured or "
             "re-run. The `object` column shows the basename of the "
             "Callgrind object only: the full `ob=` strings in the raw "
             "artifacts embed generic CI build paths, which are preserved "
             "byte-exact in the raw artifacts but are not reproduced here. "
             "`incoming calls` counts EXPLICIT `calls=` records only; a "
             "function with none shows n/a rather than the format's implicit "
             "1.", ""]
    for scen in SCENARIOS:
        lines += [f"## Scenario {scen}", ""]
        for arm in ARMS:
            for rep in REPS:
                cell = next(c for c in per_cell
                            if (c["scenario"], c["arm"], c["repeat"])
                            == (scen, arm, rep))
                lines += render_cell(cell)
    lines += [END_MARK, ""]
    return "\n".join(lines)


def assert_no_machine_paths(text: str) -> None:
    bad = [t for t in ("/home/", "/Users/", "/mnt/", "D:/", "D:\\", "C:/",
                       "C:\\", os.sep + "dev" + os.sep + "rust")
           if t in text]
    if bad:
        fail(f"generated block contains a machine-path-looking token: {bad}")


def build_csv_rows(per_cell: list[dict], prov: dict) -> list[dict]:
    rows = []
    for cell in per_cell:
        total = cell["total_ir"]
        fc = cell["free_calls"]
        for r in cell["rows"]:
            rows.append({
                "scenario": cell["scenario"],
                "arm": cell["arm"],
                "repeat": cell["repeat"],
                "object": r["object"],
                "function": r["function"],
                "self_ir": r["self_ir"],
                "total_window_ir": total,
                "self_ir_share_pct": f"{100.0 * r['self_ir'] / total:.4f}",
                "incoming_calls": ("n/a" if r["incoming_calls"] is None
                                   else str(r["incoming_calls"])),
                "free_function": cell["free_fn"] or "n/a",
                "free_calls_under_marker": ("n/a" if fc is None else str(fc)),
                "self_ir_per_free": ("n/a" if fc is None
                                     else f"{r['self_ir'] / fc:.4f}"),
                "run_id": prov["run"],
                "slot_commit": prov["slot_commit"],
                "base_main": prov["base_main"],
            })
    return rows


CSV_FIELDS = ["scenario", "arm", "repeat", "object", "function", "self_ir",
              "total_window_ir", "self_ir_share_pct", "incoming_calls",
              "free_function", "free_calls_under_marker", "self_ir_per_free",
              "run_id", "slot_commit", "base_main"]

NARRATIVE = """# P428 Callgrind marker-window per-function table (task #433) — offline analysis of committed profiles; no code and no default changed

This report is a **strictly offline, read-only** per-function breakdown of the
already-committed raw Callgrind profiles from the P428 slot archive: the
script reads the committed raw profiles stored under
`docs/perf/p428/results/` for the scenarios growmix and grow64.
Nothing was measured, built or profiled to produce it: the generator imports
the strict P426 parser (`docs/perf/p426/p426_callgrind.py`) and its fail-closed
marker-window oracle, parses the committed profiles, and derives every figure
below from those bytes only.

**Ir is an instruction count, not time.** Callgrind counts executed
instructions (the instrumented diag build); an Ir share says nothing about
wall-clock ns, cycles, cache or TLB behavior, and Ir figures are never
compared against ns figures from the same or any other series.

**No mi arm exists for P428.** The P428 archive contains no Callgrind profiles
for the `mi` arm. The P426 mi profiles are a different run at a different slot
commit with different binaries; they are deliberately NOT substituted here,
and no OFF/ON-vs-mi Callgrind comparison is drawn from this table.

## Sourcing and provenance

- Archive: the committed P428 slot archive (growmix + grow64 scenario
  jobs); the exact archive run id, slot commit and the base `main` commit
  the raw profiles were recorded on are extracted by the script from the
  committed `docs/perf/p428/results/README.md`-accompanying per-scenario
  `manifest.sha256` headers and are stated in the generated block and the
  companion CSV below (this narrative carries no identifiers).
- The parser reads the **committed** profile files only; gzip pack containers
  in the archive are not needed for this table and none is unpacked.
- Rows cover the marker window only: the `callgrind_free_<scenario>_interval`
  toggle-collect window, whose containment (every positive-self-Ir function is
  the marker or reachable from it) is enforced fail-closed by the imported
  P426 oracle before any figure is produced.
- The per-free denominator is the number of **free calls under the marker**
  (explicit `calls=` records to the profiled free symbol
  `<g1_wild_judge::enabled::run::Run>::free` inside the window) — not root
  operations and not a wall-clock measurement. A cell without an explicit
  free `calls=` record would report `n/a`; each committed profile contains
  such an explicit free record.
- The invariant that the sum of per-function self Ir equals the total
  marker-window Ir is asserted per cell inside the generator (an error, not a
  warning); inclusive Ir is never summed.

## What is NOT established

- **No ns, cycles or wall-clock attribution per function.** Ir is not time;
  per-function ns (or per-free ns) is not measured here and cannot be derived
  from these profiles.
- **No TLB or cache attribution.** The profiles carry the `Ir` event only; no
  cache-miss, TLB or memory-stall counters were recorded, so no cache or TLB
  claim is possible from this table.
- **No separation of replay-buffer write cost from the real free route.** The
  window includes the diagnostics replay machinery; the table does not
  decompose replay-buffer recording cost from the underlying deallocation
  path, and no such split is claimed.
- **No portability claim.** The figures come from one hosted-runner
  architecture under an instrumented diag build; nothing here
  extends to the production build, a `global_allocator` deployment, a
  different host, or a different scale. (The build scale is stated in the
  generated block.)

All numbers — self Ir, shares, incoming calls, free calls, per-free figures —
live exclusively in the generated block between the markers below and in the
companion summary CSV `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv`;
the narrative above carries none. Re-verify byte-exactness with:
`python -B -I docs/perf/p428/p428_callgrind_function_table.py --check-report docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md`.
"""

# --- selftest (synthetic fixture only; no committed file is written) -------

SYNTH_TMPL = """# callgrind format
version: 1
creator: {creator}
cmd: synthetic
positions: line
events: Ir
summary: {total}

ob=(1) synth_obj
fn= main
10 0
cfn= callgrind_free_growmix_interval
calls=1 100
100 {rest}
fn= callgrind_free_growmix_interval
100 {marker_ir}
cfn= <g1_wild_judge::enabled::run::Run>::free
calls={free_calls} 200
200 {rest}
fn= <g1_wild_judge::enabled::run::Run>::free
200 {free_ir}
"""


def selftest() -> None:
    with tempfile.TemporaryDirectory(prefix="p433_selftest_") as tmp:
        path = os.path.join(tmp, "synthetic.out")
        # Correct fixture: self-Ir sums to the declared total; check the table
        # math end-to-end (marker window, free calls, per-free, share).
        marker_ir, free_ir = 600_000, 400_000
        total = marker_ir + free_ir
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(SYNTH_TMPL.format(
                creator=SYNTHETIC_CREATOR, total=total, marker_ir=marker_ir,
                free_ir=free_ir, free_calls=7, rest=free_ir))
        prof = parse_callgrind(path)
        mkey = check_window(prof, "callgrind_free_growmix_interval",
                            "selftest", allow_synthetic=True)
        window = _reachable_keys(prof, mkey)
        window.add(mkey)
        ssum = sum(v for k, v in prof.self_ir.items() if k in window)
        if ssum != prof.total_ir:
            fail("selftest: synthetic self-Ir sum != total")
        if len(window) != 2:
            fail(f"selftest: expected 2 window functions, got {len(window)}")
        free_calls = sum(c for caller, callee, c, _i, _w, ex in prof.records
                         if ex and caller in window
                         and FREE_SUBSTR in callee[1])
        if free_calls != 7:
            fail(f"selftest: free calls {free_calls} != 7")
        if abs(prof.self_ir.get(mkey, 0) / free_calls - marker_ir / 7) > 1e-9:
            fail("selftest: per-free figure mismatch")
        # Corrupted fixture: self-Ir sum disagrees with the declared total —
        # must be REJECTED (error), never silently tabled.
        bad = os.path.join(tmp, "bad.out")
        with open(bad, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(SYNTH_TMPL.format(
                creator=SYNTHETIC_CREATOR, total=total + 1,
                marker_ir=marker_ir, free_ir=free_ir, free_calls=7,
                rest=free_ir))
        badprof = parse_callgrind(bad)
        rejected = False
        try:
            check_window(badprof, "callgrind_free_growmix_interval",
                         "selftest-bad", allow_synthetic=True)
        except Exception:
            rejected = True
        if not rejected:
            fail("selftest: corrupted profile (self sum != total) was NOT "
                 "rejected")
        # splice idempotence on a synthetic report (no committed paths).
        rep = os.path.join(tmp, "report.md")
        block = BEGIN_MARK + "\n\nsynthetic\n\n" + END_MARK + "\n"
        for _ in range(2):
            if os.path.isfile(rep):
                text = read_text(rep)
                i = text.index(BEGIN_MARK)
                j = text.index(END_MARK) + len(END_MARK)
                text = text[:i] + block.rstrip("\n") + text[j:]
                with open(rep, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)
            else:
                with open(rep, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write("before\n" + BEGIN_MARK + "\nOLD\n" + END_MARK
                             + "\nafter\n")
        if read_text(rep) != "before\n" + block + "after\n":
            fail("selftest: splice idempotence failed")
    print("OK: p428_callgrind_function_table selftest passed")


# --- modes ------------------------------------------------------------------

def splice_block(report_path: str, block: str, check_only: bool) -> None:
    if check_only and not os.path.isfile(report_path):
        fail(f"{REPORT_REL}: report file missing for --check-report")
    if not os.path.isfile(report_path):
        with open(report_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(NARRATIVE + block)
        print(f"wrote {REPORT_REL} (narrative + generated block; first run)")
        return
    text = read_text(report_path)
    try:
        i = text.index(BEGIN_MARK)
        j = text.index(END_MARK) + len(END_MARK)
        if j < i:
            raise ValueError
    except ValueError:
        fail(f"{REPORT_REL}: BEGIN/END generated markers not found")
    current = text[i:j]
    if check_only:
        if current != block.rstrip("\n"):
            k = next((k for k, (a, b) in enumerate(zip(current, block))
                      if a != b), min(len(current), len(block)))
            fail(f"{REPORT_REL}: generated block differs from committed block "
                 f"at offset {k}")
        print(f"OK: {REPORT_REL} generated block is byte-identical")
        return
    new_text = text[:i] + block.rstrip("\n") + text[j:]
    with open(report_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(new_text)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--check-report", metavar="P", default=None)
    ap.add_argument("--print", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        selftest()
        return 0

    per_cell = []
    prov: dict = {}
    for scen in SCENARIOS:
        scendir = os.path.join(RESULTS_DIR, scen)
        if not os.path.isdir(scendir):
            fail(f"missing committed job dir {RESULTS_DIR}/{scen}")
        p = read_provenance(scendir, scen)
        keys = ("run", "slot_commit", "base_main")
        if prov and tuple(prov[k] for k in keys) != tuple(p[k] for k in keys):
            fail(f"{scen}: manifest run/slot_commit/base_main disagree "
                 "between scenario manifests")
        prov = p
        for arm in ARMS:
            for rep in REPS:
                per_cell.append(analyze_cell(scen, arm, rep))
    block = render_block(per_cell, prov)
    assert_no_machine_paths(block)
    rows = build_csv_rows(per_cell, prov)
    if sum(c["total_ir"] for c in per_cell) <= 0:
        fail("no cell produced a positive window total")

    if args.print:
        sys.stdout.write(block)
        return 0
    if not args.check_report:
        import csv
        with open(CSV_PATH, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=CSV_FIELDS,
                               lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {CSV_REL} ({len(rows)} data rows)")
    splice_block(args.check_report or REPORT_PATH, block,
                 check_only=args.check_report is not None)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as exc:
        print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
        sys.exit(1)
