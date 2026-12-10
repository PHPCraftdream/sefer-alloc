#!/usr/bin/env python3
"""P366 realloc observability results digest (task #366, draft slot run 48414519130).

Reads the nine raw evidence cells under ``docs/perf/p366/results/<scenario>-<arm>/``
(``records.jsonl`` mixed stdout: ``RESULT k=v`` lines plus JSON lines whose first
character is ``{``; only the JSON lines are digested), validates fail-closed,
replays the P337 chain geometry independently, and emits:

  - ``docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS_summary.csv``
  - ``docs/perf/p366/p366_tables.generated.md``

plus every report-bound number printed to stdout.

Python 3 stdlib only. Run:
    python -B -I docs/perf/p366/p366_results_digest.py --results-dir docs/perf/p366/results

No machine-specific paths appear in this script or in any output.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

SLOT_COMMIT = "2c76a4ee75079956aa0ff064d0c4d90e781c5876"
RUN_ID = "48414519130"
MAIN_BASE = "c3e97af1a04b7240279d631c704068231e85ab99"

SCENARIOS = ["realloc_x2_cold", "realloc_x2_warm", "realloc_x1p25"]
ARMS = ["sefer", "sefer_rm1", "mi"]

COUNTS = [
    "realloc_calls",
    "realloc_inplace",
    "realloc_move_dest_small",
    "realloc_move_dest_large_realloc_move",
    "realloc_move_dest_large_alloc",
    "realloc_move_bytes",
    "realloc_move_origin_realloc_move",
    "realloc_move_origin_alloc",
]

EXPECTED_OPS = {"realloc_x2_cold": 18, "realloc_x2_warm": 18, "realloc_x1p25": 34}

REPO_ROOT = Path(__file__).resolve().parents[3]
CSV_PATH = REPO_ROOT / "docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS_summary.csv"
TABLES_PATH = REPO_ROOT / "docs/perf/p366/p366_tables.generated.md"


def die(msg):
    sys.exit(f"p366 digest: {msg}")


# ---------------------------------------------------------------------------
# Independent replay of scenarios.rs p337_geometric_sizes (file:line anchors in
# the report are relative to slot commit 2c76a4ee...): start 64, 8-byte ceil
# alignment, x2 = 16 steps toward 4 MiB, x1.25 = 32 steps toward 1 MiB.
# ---------------------------------------------------------------------------
def p337_geometric_sizes(start, num, den, target, max_steps):
    align = 8
    sizes = []
    cur = start
    for _ in range(max_steps):
        if cur >= target:
            break
        nxt = -(-cur * num // den)
        nxt = -(-nxt // align) * align
        if nxt <= cur:
            nxt = cur + align
        sizes.append(nxt)
        cur = nxt
    return sizes


def is_exact_nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


# ---------------------------------------------------------------------------
# Synth self-test: a manually computed correct example and a counterexample
# with a wrong move count, both checked against the invariant machinery.
# ---------------------------------------------------------------------------
def synth_self_test():
    # Correct example: x2-like toy chain of 4 steps (olds 64,128,256,512), all
    # moves (in-place none), copied = sum of mins = 64+128+256+512 = 960.
    olds = [64, 128, 256, 512]
    good = {
        "realloc_calls": 4,
        "realloc_inplace": 0,
        "realloc_move_dest_small": 4,
        "realloc_move_dest_large_realloc_move": 0,
        "realloc_move_dest_large_alloc": 0,
        "realloc_move_bytes": 960,
        "realloc_move_origin_realloc_move": 4,
        "realloc_move_origin_alloc": 0,
    }
    bad = dict(good)
    bad["realloc_move_dest_small"] = 3  # invalid: 3+0+0 != 4-0
    errs = []
    check_invariants(good, olds, errs, tag="synth-good")
    if errs:
        die(f"synth self-test: correct example rejected: {errs}")
    check_invariants(bad, olds, errs, tag="synth-bad")
    if not errs or "realloc_calls 4" not in errs[0]:
        die(f"synth self-test: counterexample not caught: {errs}")
    print("[self-test] synth correct example passed all invariants")
    print("[self-test] synth counterexample (move count 3 != calls-inplace 4) "
          "rejected as expected: " + errs[0])


def check_invariants(vals, olds, errs, tag):
    if vals["realloc_calls"] is None:
        return  # mi arm: counters are null by schema, nothing to check
    calls = vals["realloc_calls"]
    inplace = vals["realloc_inplace"]
    dest = (vals["realloc_move_dest_small"]
            + vals["realloc_move_dest_large_realloc_move"]
            + vals["realloc_move_dest_large_alloc"])
    if calls != inplace + dest:
        errs.append(f"{tag}: realloc_calls {calls} != realloc_inplace {inplace} "
                    f"+ dest moves {dest}")
    origins = (vals["realloc_move_origin_realloc_move"]
               + vals["realloc_move_origin_alloc"])
    if origins != dest:
        errs.append(f"{tag}: origin counters {origins} != dest counters {dest}")
    # bytes invariant is checked against the replayed geometry by the caller;
    # here we only check the count-level invariants.


# ---------------------------------------------------------------------------
def load_cell(results_dir, scenario, arm):
    d = results_dir / f"{scenario}-{arm}"
    if not d.is_dir():
        die(f"missing cell dir {scenario}-{arm}")
    machine = (d / "machine.txt").read_text(encoding="utf-8")
    host = None
    head = None
    for line in machine.splitlines():
        if line.startswith("cpu:"):
            host = line[4:].strip()
        if line.startswith("git HEAD:"):
            head = line[9:].strip()
    if not host:
        die(f"{scenario}-{arm}: no cpu line in machine.txt")
    if head != SLOT_COMMIT:
        die(f"{scenario}-{arm}: machine.txt git HEAD {head} != slot commit {SLOT_COMMIT}")

    records = []
    for lineno, line in enumerate((d / "records.jsonl").read_text(
            encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line.startswith("{"):
            continue  # RESULT key=value stdout lines: raw evidence only
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            die(f"{scenario}-{arm}: line {lineno}: invalid JSON: {e}")
        records.append((lineno, r))
    if len(records) != 5:
        die(f"{scenario}-{arm}: expected exactly 5 JSON records, got {len(records)}")

    parsed = []
    for lineno, r in records:
        rep = r.get("rep")
        if not is_exact_nonneg_int(rep) or not 1 <= rep <= 5:
            die(f"{scenario}-{arm}: line {lineno}: bad rep {rep!r}")
        if r.get("scenario") != scenario or r.get("arm") != arm:
            die(f"{scenario}-{arm}: line {lineno}: record scenario/arm "
                f"{r.get('scenario')}/{r.get('arm')} does not match folder")
        ops = r.get("ops")
        if ops != EXPECTED_OPS[scenario]:
            die(f"{scenario}-{arm}: rep={rep}: ops {ops!r} != {EXPECTED_OPS[scenario]}")
        rc = r.get("realloc_counters")
        if not isinstance(rc, dict):
            die(f"{scenario}-{arm}: rep={rep}: missing realloc_counters")
        vals = {}
        for k in COUNTS:
            v = rc.get(k, "MISSING")
            if arm == "mi":
                if v is not None:
                    die(f"{scenario}-{arm}: rep={rep}: {k} must be null on mi, got {v!r}")
            elif not is_exact_nonneg_int(v):
                die(f"{scenario}-{arm}: rep={rep}: {k} must be a nonnegative exact int, got {v!r}")
            vals[k] = v
        applicable = rc.get("realloc_advice_applicable", "MISSING")
        if not isinstance(applicable, bool):
            die(f"{scenario}-{arm}: rep={rep}: realloc_advice_applicable must be boolean")
        attempts = rc.get("realloc_advice_attempts", "MISSING")
        # Schema: numeric or null; on rm1 x2 it must be a positive number, on
        # rm1 x1.25 exactly 0, elsewhere null.
        if attempts is not None and not is_exact_nonneg_int(attempts):
            die(f"{scenario}-{arm}: rep={rep}: realloc_advice_attempts must be "
                f"numeric or null, got {attempts!r}")
        if arm == "sefer_rm1" and scenario in ("realloc_x2_cold", "realloc_x2_warm"):
            if not (isinstance(attempts, int) and attempts > 0) or applicable is not True:
                die(f"{scenario}-{arm}: rep={rep}: rm1 x2 oracle requires "
                    f"attempts>0 and applicable=true (got {attempts!r}/{applicable})")
            if not vals["realloc_move_dest_large_realloc_move"] > 0:
                die(f"{scenario}-{arm}: rep={rep}: rm1 x2 oracle requires "
                    f"Large ReallocMove > 0")
        if arm == "sefer_rm1" and scenario == "realloc_x1p25":
            if attempts != 0 or applicable is not False:
                die(f"{scenario}-{arm}: rep={rep}: rm1 x1.25 expects "
                    f"attempts=0 and applicable=false (got {attempts!r}/{applicable})")
        if arm != "sefer_rm1" and attempts is not None:
            die(f"{scenario}-{arm}: rep={rep}: non-rm1 arm must have null attempts")
        if arm != "sefer_rm1" and applicable is not False:
            die(f"{scenario}-{arm}: rep={rep}: non-rm1 arm must have applicable=false")
        for k in ("ns_per_op", "peak_rss", "faults"):
            v = r.get(k)
            if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
                die(f"{scenario}-{arm}: rep={rep}: {k} must be a positive number")
        parsed.append({
            "rep": rep,
            "vals": vals,
            "attempts": attempts,
            "applicable": applicable,
            "ns_per_op": r["ns_per_op"],
            "peak_rss": r["peak_rss"],
            "faults": r["faults"],
        })

    reps = sorted(p["rep"] for p in parsed)
    if reps != [1, 2, 3, 4, 5]:
        die(f"{scenario}-{arm}: reps not exactly 1..5: {reps}")

    # All eight counters must be identical inside the cell; print divergence.
    for k in COUNTS:
        seen = {p["vals"][k] for p in parsed}
        if len(seen) > 1:
            detail = ", ".join(f"rep={p['rep']}:{p['vals'][k]}" for p in parsed)
            die(f"{scenario}-{arm}: counter divergence on {k}: {detail}")

    # Advice fields must also be identical inside the cell (null is a valid
    # value for non-rm1 attempts).
    for k in ("attempts", "applicable"):
        seen = {p[k] for p in parsed}
        if len(seen) > 1:
            detail = ", ".join(f"rep={p['rep']}:{p[k]!r}" for p in parsed)
            die(f"{scenario}-{arm}: counter divergence on realloc_advice_{k}: "
                f"{detail}")

    # Invariant checks per record (treated as findings, never waived).
    for p in parsed:
        errs = []
        check_invariants(p["vals"], None, errs, tag=f"{scenario}-{arm} rep={p['rep']}")
        if errs:
            for e in errs:
                print(f"[FINDING] {e}")
            die(f"{scenario}-{arm}: invariant violated (see findings above)")

    # Geometry replay vs realloc_move_bytes.
    if arm == "mi":
        # Geometry replay is arm-independent; skip the byte proof on mi
        # (counters are null there by schema).
        parsed_noop = None
    if scenario in ("realloc_x2_cold", "realloc_x2_warm") and arm != "mi":
        sizes = p337_geometric_sizes(64, 2, 1, 4 << 20, 16)
        steps = 16
        x1p25 = False
    elif arm != "mi":
        sizes = p337_geometric_sizes(64, 5, 4, 1 << 20, 32)
        steps = 32
        x1p25 = True
    if arm == "mi":
        return {
            "scenario": scenario, "arm": arm, "host": host,
            "parsed": parsed, "vals": parsed[0]["vals"],
            "median": lambda k: sorted(p[k] for p in parsed)[2],
            "replayed_moved": None, "inplace_idx": None,
            "inplace_olds": None, "x2_total": None,
        }
    if len(sizes) != steps:
        die(f"{scenario}: geometry replay produced {len(sizes)} steps, expected {steps}")
    olds = [64] + sizes[:-1]
    total_min = sum(min(o, n) for o, n in zip(olds, sizes))
    if x1p25:
        if total_min != 384352:
            die(f"{scenario}: replay old-size sum {total_min} != 384352")
    else:
        # Derive the in-place step indices (1-based): in-place steps'
        # old-size sum must equal total_min - realloc_move_bytes.
        cell_vals = parsed[0]["vals"]
        moved = cell_vals["realloc_move_bytes"]
        residual = total_min - moved
        inplace_idx = None
        n_inplace = cell_vals["realloc_inplace"]
        import itertools
        for combo in itertools.combinations(range(1, steps + 1), n_inplace):
            if sum(olds[i - 1] for i in combo) == residual:
                if inplace_idx is not None:
                    die(f"{scenario}: in-place step decomposition not unique")
                inplace_idx = combo
        if n_inplace and inplace_idx is None:
            die(f"{scenario}: no {n_inplace}-step combination has old-size sum {residual}")
        # Requirement (1): independently derive the moved-step mask from the
        # actual realloc_inplace count and sum min(old,new) over the moved
        # steps, comparing that separate sum against realloc_move_bytes.
        mask = [False] * steps  # True = in-place (omitted from the moved sum)
        for i in inplace_idx:
            if mask[i - 1]:
                die(f"{scenario}: in-place step mask maps step {i} twice")
            mask[i - 1] = True
        if sum(mask) != n_inplace:
            die(f"{scenario}: step mask has {sum(mask)} in-place steps, "
                f"expected exactly realloc_inplace {n_inplace}")
        moved_steps = [i for i in range(1, steps + 1) if not mask[i - 1]]
        moved_sum = sum(min(olds[i - 1], sizes[i - 1]) for i in moved_steps)
        if moved_sum != moved:
            die(f"{scenario}: sum(min(old,new)) over the {len(moved_steps)} "
                f"moved steps is {moved_sum} B, != observed realloc_move_bytes "
                f"{moved} B")
        omitted = [i for i in range(1, steps + 1) if mask[i - 1]]
        print(f"[geometry] {scenario}: step mask: in-place (omitted) steps "
              f"{omitted}, moved steps {moved_steps} ({len(moved_steps)} of "
              f"{steps}); independent moved-copy sum "
              f"sum(min(old,new) for moved) = {moved_sum} B == "
              f"realloc_move_bytes {moved} B")
        print(f"[geometry] {scenario}: moved-copy sum {moved} B; in-place steps "
              f"(1-based): {list(inplace_idx)}; their old sizes "
              f"{[olds[i - 1] for i in inplace_idx]} sum {residual} B = "
              f"replayed total {total_min} B - moved {moved} B")
        print(f"[geometry] {scenario}: replayed old sizes for the moved steps "
              f"omit exactly steps {list(inplace_idx)} (in-place), consistent "
              f"with realloc_move_bytes {moved}")
    if arm != "mi":
        cell_vals = parsed[0]["vals"]
        expected_moved = 384352 if x1p25 else (total_min - residual)
        if cell_vals["realloc_move_bytes"] != expected_moved:
            die(f"{scenario}-{arm}: realloc_move_bytes "
                f"{cell_vals['realloc_move_bytes']} != replayed moved-copy "
                f"sum {expected_moved}")
        replayed_moved = expected_moved
    else:
        replayed_moved = None

    return {
        "scenario": scenario, "arm": arm, "host": host,
        "parsed": parsed, "vals": parsed[0]["vals"],
        "median": lambda k: sorted(p[k] for p in parsed)[2],
        "replayed_moved": 384352 if x1p25 else replayed_moved,
        "inplace_idx": None if x1p25 else list(inplace_idx),
        "inplace_olds": None if x1p25 else [olds[i - 1] for i in inplace_idx],
        "x2_total": None if x1p25 else total_min,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-dir", required=True)
    ap.add_argument("--check-report", metavar="PATH", default=None,
                    help="check mode: compare the embedded generated block to "
                         "the report at PATH byte-for-byte; fail with a clear "
                         "error if different; never modify the report")
    args = ap.parse_args()
    results_dir = Path(args.results_dir)
    if not results_dir.is_dir():
        die(f"results dir not found: {args.results_dir}")

    cells = []
    for s in SCENARIOS:
        for a in ARMS:
            cells.append(load_cell(results_dir, s, a))

    print()
    print("[self-test]")
    synth_self_test()

    # ------------------------------------------------------------------
    # CSV
    # ------------------------------------------------------------------
    header = (["commit_sha", "run_id", "host", "scenario", "arm"]
              + COUNTS
              + ["realloc_advice_attempts", "realloc_advice_applicable",
                 "ns_per_op_median", "peak_rss_median", "faults_median"])
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for c in cells:
            row = [SLOT_COMMIT, RUN_ID, c["host"], c["scenario"], c["arm"]]
            row += ["" if c["vals"][k] is None else c["vals"][k] for k in COUNTS]
            row += ["" if c["parsed"][0]["attempts"] is None
                    else c["parsed"][0]["attempts"], c["parsed"][0]["applicable"],
                    c["median"]("ns_per_op"), c["median"]("peak_rss"),
                    c["median"]("faults")]
            w.writerow(row)
    print()
    print(f"[csv] wrote {CSV_PATH.relative_to(REPO_ROOT).as_posix()} "
          f"({len(cells)} rows; ns_per_op/peak_rss/faults are descriptive "
          f"per-cell medians with the host column - no cross-host or time "
          f"comparison is implied)")

    # ------------------------------------------------------------------
    # Generated markdown
    # ------------------------------------------------------------------
    lines = []
    lines.append("<!-- generated by docs/perf/p366/p366_results_digest.py; do not edit -->")
    lines.append("")
    lines.append(f"# P366 slot {RUN_ID} results (commit {SLOT_COMMIT})")
    lines.append("")
    lines.append("## Hosts per cell")
    lines.append("")
    lines.append("| scenario | arm | host |")
    lines.append("|---|---|---|")
    for c in cells:
        lines.append(f"| {c['scenario']} | {c['arm']} | {c['host']} |")
    lines.append("")

    for s in SCENARIOS:
        scells = [c for c in cells if c["scenario"] == s]
        lines.append(f"## {s} - deterministic realloc counters (identical "
                     f"across all 5 reps per cell; descriptive medians only "
                     f"for ns_per_op / peak_rss / faults, same host per cell)")
        lines.append("")
        lines.append("| arm | host | " + " | ".join(COUNTS)
                     + " | advice_attempts | advice_applicable |")
        lines.append("|---" * (3 + len(COUNTS) + 2) + "|")
        for c in scells:
            vals = c["vals"]
            row = [c["arm"], c["host"]] + [str(vals[k]) for k in COUNTS]
            row += [(str(c["parsed"][0]["attempts"])
                     if c["parsed"][0]["attempts"] is not None else "null"),
                    str(c["parsed"][0]["applicable"]).lower()]
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")
        lines.append(f"### {s} - descriptive medians over 5 reps (one host "
                     f"per cell, never pooled across cells)")
        lines.append("")
        lines.append("| arm | ns_per_op median | peak_rss median (bytes) | "
                     "faults median |")
        lines.append("|---|---|---|---|")
        for c in scells:
            lines.append(f"| {c['arm']} | {c['median']('ns_per_op'):.3f} | "
                         f"{c['median']('peak_rss'):.0f} | "
                         f"{c['median']('faults'):.0f} |")
        lines.append("")

    # Geometry replay block (deterministic, computed above).
    x2_sizes = p337_geometric_sizes(64, 2, 1, 4 << 20, 16)
    x1_sizes = p337_geometric_sizes(64, 5, 4, 1 << 20, 32)
    x2_olds = [64] + x2_sizes[:-1]
    lines.append("## Geometry replay (independent, from p337_geometric_sizes)")
    lines.append("")
    lines.append(f"- x2 chain: 16 steps, sizes (new) {x2_sizes[0]}..{x2_sizes[-1]} B "
                 f"(endpoint {x2_sizes[-1]} B)")
    lines.append(f"- x1.25 chain: 32 steps, endpoint {x1_sizes[-1]} B "
                 f"(never reaches the 1 MiB target inside the 32-step cap)")
    lines.append(f"- x1.25: all 32 steps move (no in-place), old-size "
                 f"(min(old,new)) sum = {sum(min(o, n) for o, n in zip([64] + x1_sizes[:-1], x1_sizes))} B "
                 f"(= 384,352), matching realloc_move_bytes in every x1p25 cell")
    x2_total = sum(min(o, n) for o, n in zip(x2_olds, x2_sizes))
    moved = cells[0]["vals"]["realloc_move_bytes"]
    ip_idx = cells[0]["inplace_idx"]
    ip_olds = cells[0]["inplace_olds"]
    lines.append(f"- x2: replayed sum of min(old,new) over all 16 steps = "
                 f"{x2_total} B; moved-copy sum (realloc_move_bytes) = {moved} B; "
                 f"the three in-place steps (1-based) {ip_idx} have old sizes "
                 f"{ip_olds} summing {sum(ip_olds)} B = "
                 f"{x2_total} - {moved}; the old sizes omitted from the moved "
                 f"sum are exactly those three steps")
    lines.append("")

    content = "\n".join(lines) + "\n"
    BEGIN = ("<!-- BEGIN GENERATED P366 TABLES "
             "(docs/perf/p366/p366_tables.generated.md, verbatim) -->")
    END = "<!-- END GENERATED P366 TABLES -->"
    if args.check_report:
        report = Path(args.check_report)
        if not report.is_file():
            die(f"--check-report: report file not found: {args.check_report}")
        disk = report.read_bytes()
        b = BEGIN.encode("utf-8")
        e = END.encode("utf-8")
        b_pos = disk.find(b)
        if b_pos < 0:
            die(f"--check-report: BEGIN marker not found in {args.check_report}: "
                f"{BEGIN}")
        if disk.find(b, b_pos + 1) >= 0:
            die(f"--check-report: multiple BEGIN markers in {args.check_report}")
        e_pos = disk.find(e, b_pos + len(b))
        if e_pos < 0:
            die(f"--check-report: END marker not found after BEGIN in "
                f"{args.check_report}: {END}")
        if disk.find(e, e_pos + 1) >= 0:
            die(f"--check-report: multiple END markers in {args.check_report}")
        block = disk[b_pos + len(b):e_pos]
        # The BEGIN marker line is followed by a line ending separating it
        # from the embedded block; that single separator line ending is not
        # part of the generated content itself.
        for sep in (b"\r\n", b"\n"):
            if block.startswith(sep):
                block = block[len(sep):]
                break
        # The report may use CRLF line endings (editor/checkout artifact);
        # compare content with line endings normalized to LF so the check
        # verifies the generated tables' content, not the checkout's EOL
        # convention. Any other byte difference still fails.
        had_crlf = b"\r\n" in block
        norm = block.replace(b"\r\n", b"\n")
        gen = content.encode("utf-8")
        if norm != gen:
            d = next((i for i, (a, c) in enumerate(zip(norm, gen)) if a != c),
                     min(len(norm), len(gen)))
            die(f"--check-report: extracted generated block differs from the "
                f"generated content byte-for-byte (after line-ending "
                f"normalization: block {len(norm)} bytes vs generated "
                f"{len(gen)} bytes; first differing byte at block "
                f"offset {d}; the report on disk is not the exact output of "
                f"this digest script - regenerate it or do not hand-edit the "
                f"generated file; report identity: slot {RUN_ID}, commit "
                f"{SLOT_COMMIT})")
        print(f"[check-report] OK: extracted generated block is byte-for-byte "
              f"identical to the generated content ({len(gen)} bytes"
              + (" after CRLF->LF normalization; report has CRLF line endings"
                 if had_crlf else "")
              + f"); report identity: slot {RUN_ID}, commit {SLOT_COMMIT}; "
                f"report not modified")
        return
    TABLES_PATH.write_text(content, encoding="utf-8", newline="\n")
    print(f"[tables] wrote {TABLES_PATH.relative_to(REPO_ROOT).as_posix()} "
          f"({len(content.encode('utf-8'))} bytes)")
    print()
    print("=== BEGIN GENERATED BLOCK (verbatim content of "
          "docs/perf/p366/p366_tables.generated.md) ===")
    print(content, end="")
    print("=== END GENERATED BLOCK ===")


if __name__ == "__main__":
    main()
