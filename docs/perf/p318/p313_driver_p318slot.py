#!/usr/bin/env python3
"""P313/P314 CI-only launch driver: fault-profile paired slot (Sefer vs mimalloc)
plus the R34-23 direct-realloc gate, one child process per external launch.

Two release example binaries are driven:
  - `p313_fault_probe <sefer|mi> <cell>` — the P313 fault probe (ONE binary for
    both runtime arms, deliberately NOT two compile-time arm builds).
  - `r34_23_realloc_direct_gate --allocator <sefer|mimalloc> --samples 1` — the
    direct `GlobalAlloc::realloc` gate (arm token spelling `sefer|mimalloc`,
    exactly as p308 run_realloc drives it).

Every child is launched via `os.posix_spawn` and reaped with `os.wait4`,
recording rusage (user/system CPU, minor faults, peak RSS) and the captured
stdout as one JSONL record per launch, written and flushed line by line so the
FILE ORDER IS THE ACTUAL LAUNCH ORDER.

Schedule (p314-gate-probe): 9 repetitions; within each repetition the order is
FIXED — the 6 P313 cells in CELL MANIFEST order first, each as a quartet
ABBA/BAAB by rep parity (2 sefer + 2 mi), then the realloc gate as one quartet
with the same parity. 6 x 4 + 1 x 4 = 28 launches per rep, 252 total.

CELL MANIFEST (must be mirrored EXACTLY by the probe; the probe echoes the
cell name and the per-cell op count, and the driver enforces both):
  z1m-warm                 5120 ops — 5120 zeroed 1 MiB alloc/free pairs, warm heap
  z1m-fresh                5120 ops — same, fresh heap per phase
  realloc-x2-4mib-copied     16 ops — ONE realloc chain: 16 x2 steps from 64 B to 4 MiB
  realloc-x1p25-1mib-copied  32 ops — ONE realloc chain: 32 x1.25 steps from 64 B
                             (r34_23 max_steps=32; stops at ~80 KiB, below the
                             1 MiB target — the cap is preserved, not the target)
  realloc-x2-4mib-copied-warm     16 ops — same 16-step x2 chain; SETUP first runs
                                  an untimed partial warmup: one full geometric
                                  x2 realloc chain 64 B -> 1 MiB, no canary (its
                                  faults/CPU are charged to the setup phase)
  realloc-x1p25-1mib-copied-warm  32 ops — same 32-step x1.25 chain with the same
                                  untimed setup warmup; the timed region is still
                                  ONE copied chain seeded at 64 B, as cold
"ops" = number of probe-measured operations: one zeroed alloc/free pair, or
one realloc step of the chain. The probe reports ops in its JSON; anything
else is a hard driver error.

Probe stdout JSON contract (exactly one line):
{arm, workload:"p313_fault_probe", cell, ops, ns_per_op, checksum,
 phases:{setup:{minflt,majflt,utime_us,stime_us,
                rss_kb_delta,anon_huge_kb_delta,anon_huge_kb_end},
         timed:{...same 7 fields...},
         teardown:{...same 7 fields...}},
 sefer_stats:{...}|null,
 realloc:{moved,total,inplace_large,inplace_small,fastpath_decline,
          copied_bytes}}
`sefer_stats` is the sefer alloc-stats counter object for arm=sefer and MUST
be null for arm=mi. Every sefer_stats value is a non-negative integer EXCEPT
`large_cache_misses` which is always null (no such AllocStats counter).
Per-phase minflt/majflt/utime_us/stime_us are integer microseconds (getrusage
around each phase). The THREE NEW phase fields (P313 schema update):
  rss_kb_delta          — RSS delta over the phase in KiB, non-negative int|null
  anon_huge_kb_delta    — AnonHugePages delta over the phase in KiB,
                          non-negative int|null
  anon_huge_kb_end      — AnonHugePages at phase end in KiB, non-negative int|null
(null when the platform cannot report the value; e.g. smaps not available).
The driver's wait4 rusage covers the whole child. `realloc`:
`moved`/`total` are non-negative integers for both arms (zero cells report 0);
`inplace_large`/`inplace_small`/`fastpath_decline` are non-negative integers
for arm=sefer and null for arm=mi (Sefer-only dbg counters); `copied_bytes` is
ALWAYS null (no exact generic copy-bytes counter). `checksum` is a non-empty
workload integrity string echoed by the probe.

Gate stdout contract (exactly the r34_23_realloc_direct_gate protocol with
--samples 1): per (pattern, payload) cell one `SAMPLE,<pattern>,<payload>,
<sample>,<ns>,<rss>,<commit>` line — 6 patterns x 2 payloads = exactly 12
SAMPLE lines per child, each with 7 comma-separated tokens. The driver rejects
unexpected pattern/payload names, duplicate (pattern, payload) pairs,
non-numeric values, a wrong line count and missing/empty output.

Each JSONL record carries family (`p313` or `gate`), arm, rep, pos (0..3
within the quartet), slot_pos (0..27 within the rep), order (ABBA/BAAB), cell
(the P313 cell name, or `realloc_direct_gate` for the gate) and the sha256 of the binary
that was actually launched.

usage: p313_driver.py --bin <p313_fault_probe> --gate-bin <r34_23_realloc_direct_gate>
                      --out raw.jsonl [--reps 9]      # v1/v2 (P313/P314) slot
usage: p313_driver.py --bin <p313_fault_probe> --out raw.jsonl [--reps 9]
                                                      # v3 (P315) slot

P315 v3 schedule (--gate-bin omitted): ONE probe binary handles the arm
tokens `sefer|sefer-thp|mi` (no realloc gate family in this slot). 6 cells,
9 reps. Within each rep the cells run in CELL MANIFEST order; for each
(cell, rep) exactly SIX triplets are launched, one per permutation of the
three arms, in this fixed list:
  0 sefer,sefer-thp,mi     1 sefer,mi,sefer-thp     2 sefer-thp,sefer,mi
  3 sefer-thp,mi,sefer     4 mi,sefer,sefer-thp     5 mi,sefer-thp,sefer
Each triplet launches its 3 arms in listed order, so a (cell, rep) block is
18 records: slot_pos = cell_index*18 + permutation_index*3 + position in
contiguous file order (108 per rep, 972 total at 9 reps). RATIONALE: this
schedule is fully balanced — each arm appears exactly twice in each triplet
position and every ordered pair of arms appears in both relative orders three
times per (cell, rep) — so any positional/warm-up bias cancels symmetrically
across arms instead of correlating with one of them, unlike the parity
quartet of the v1/v2 slot which balances only within a rep, not across
global launch position.

v3 probe stdout adds a top-level `thp_config` field: exactly null for arm
`sefer`/`mi`; for `sefer-thp` a strict object with EXACT keys requested,
resolved, process, config_conflicts_delta, tuple_conflicts_delta,
advised_bytes_delta, charged_bytes_delta. requested/resolved/process are
exact tuples {mode:"Always", min_bytes:1048576, budget_bytes:0, gradient}
with an equal, non-empty gradient string; both conflict deltas MUST be 0
and the advised/charged byte deltas non-negative integers.
"""
import argparse
import json
import os
import sys
import tempfile

# (cell, expected ops) — mirrors the CELL MANIFEST above and the CELLS/OPS of
# examples/p313_fault_probe.rs.
CELLS = [
    ("z1m-warm", 5120),
    ("z1m-fresh", 5120),
    ("realloc-x2-4mib-copied", 16),
    ("realloc-x1p25-1mib-copied", 32),
    ("realloc-x2-4mib-copied-warm", 16),
    ("realloc-x1p25-1mib-copied-warm", 32),
]
CELL_OPS = dict(CELLS)
PHASES = ("setup", "timed", "teardown")
PHASE_FIELDS = ("minflt", "majflt", "utime_us", "stime_us",
                "rss_kb_delta", "anon_huge_kb_delta", "anon_huge_kb_end")
PHASE_INT_FIELDS = PHASE_FIELDS[:4]          # old fields: non-negative int
PHASE_INT_OR_NULL_FIELDS = PHASE_FIELDS[4:]  # new fields: non-negative int or null
REALLOC_FIELDS = ("moved", "total", "inplace_large", "inplace_small",
                  "fastpath_decline", "copied_bytes")
SEQ_ODD = ("sefer", "mi", "mi", "sefer")
SEQ_EVEN = ("mi", "sefer", "sefer", "mi")
GATE_SEQ_ODD = ("sefer", "mimalloc", "mimalloc", "sefer")
GATE_SEQ_EVEN = ("mimalloc", "sefer", "sefer", "mimalloc")
PROBE_FIELDS = ("arm", "workload", "cell", "ops", "ns_per_op", "checksum",
                "phases", "sefer_stats", "realloc")
GATE_CELL = "realloc_direct_gate"
GATE_PATTERNS = ("geometric_x2_4mib", "geometric_x2_1mib",
                 "geometric_x1p5_1mib", "geometric_x1p25_1mib",
                 "shrink_grow_osc", "neighbour_pressure")
GATE_PAYLOADS = ("copied", "untouched")
GATE_EXPECTED = {(p, q) for p in GATE_PATTERNS for q in GATE_PAYLOADS}
GATE_SAMPLES = len(GATE_EXPECTED)  # 12 SAMPLE lines per child at --samples 1
# ── v3 slot (P315): one probe binary, arms sefer|sefer-thp|mi ────────────
ARMS_V3 = ("sefer", "sefer-thp", "mi")
PERMS_V3 = (
    ("sefer", "sefer-thp", "mi"),
    ("sefer", "mi", "sefer-thp"),
    ("sefer-thp", "sefer", "mi"),
    ("sefer-thp", "mi", "sefer"),
    ("mi", "sefer", "sefer-thp"),
    ("mi", "sefer-thp", "sefer"),
)
THP_CONFIG_KEYS = ("requested", "resolved", "process", "config_conflicts_delta",
                   "tuple_conflicts_delta", "advised_bytes_delta",
                   "charged_bytes_delta")
THP_TUPLE_KEYS = ("mode", "min_bytes", "budget_bytes", "gradient")
PROBE_FIELDS_V3 = PROBE_FIELDS + ("thp_config",)
THP_MIN_BYTES = 1048576


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def launch(argv, bin_sha):
    fd_out, p_out = tempfile.mkstemp(prefix="p313_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p313_err_")
    try:
        pid = os.posix_spawn(
            argv[0], argv, os.environ.copy(),
            file_actions=[
                (os.POSIX_SPAWN_OPEN, 1, p_out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
                (os.POSIX_SPAWN_OPEN, 2, p_err, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
            ],
        )
        _, status, ru = os.wait4(pid, 0)
        exit_code = os.waitstatus_to_exitcode(status)
        with os.fdopen(fd_out, "r", encoding="utf8", errors="replace") as f:
            out_text = f.read()
        with os.fdopen(fd_err, "r", encoding="utf8", errors="replace") as f:
            err_text = f.read()
    finally:
        for p in (p_out, p_err):
            try:
                os.unlink(p)
            except OSError:
                pass
    rec = {
        "family": None,
        "arm": None,
        "rep": None,
        "pos": None,
        "slot_pos": None,
        "order": None,
        "cell": None,
        "bin": os.path.basename(argv[0]),
        "bin_sha256": bin_sha,
        "argv": argv,
        "exit": exit_code,
        "rusage": {
            "utime_s": ru.ru_utime,
            "stime_s": ru.ru_stime,
            "minflt": ru.ru_minflt,
            "maxrss_kb": ru.ru_maxrss,
        },
        "stdout": out_text,
    }
    if exit_code != 0:
        rec["stderr"] = err_text[-4000:]
    return rec


def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _nonneg_int_or_null(v):
    return v is None or _nonneg_int(v)


def validate_thp_config(tc, where):
    if not isinstance(tc, dict) or set(tc) != set(THP_CONFIG_KEYS):
        raise SystemExit(f"{where}: thp_config keys must be exactly {THP_CONFIG_KEYS}")
    grads = []
    for k in ("requested", "resolved", "process"):
        t = tc[k]
        if not isinstance(t, dict) or set(t) != set(THP_TUPLE_KEYS):
            raise SystemExit(f"{where}: thp_config.{k} keys must be exactly {THP_TUPLE_KEYS}")
        if not isinstance(t["mode"], str) or t["mode"] != "Always":
            raise SystemExit(f"{where}: thp_config.{k}.mode must be the string 'Always', got {t['mode']!r}")
        if not _nonneg_int(t["min_bytes"]) or t["min_bytes"] != THP_MIN_BYTES:
            raise SystemExit(f"{where}: thp_config.{k}.min_bytes must be the integer {THP_MIN_BYTES}, got {t['min_bytes']!r}")
        if not _nonneg_int(t["budget_bytes"]) or t["budget_bytes"] != 0:
            raise SystemExit(f"{where}: thp_config.{k}.budget_bytes must be the integer 0, got {t['budget_bytes']!r}")
        g = t["gradient"]
        if not isinstance(g, str) or not g:
            raise SystemExit(f"{where}: thp_config.{k}.gradient must be a non-empty string")
        grads.append(g)
    if len(set(grads)) != 1:
        raise SystemExit(f"{where}: thp_config gradients differ: {grads!r}")
    for k in ("config_conflicts_delta", "tuple_conflicts_delta"):
        if not _nonneg_int(tc[k]) or tc[k] != 0:
            raise SystemExit(f"{where}: thp_config.{k} must be the integer 0, got {tc[k]!r}")
    for k in ("advised_bytes_delta", "charged_bytes_delta"):
        if not _nonneg_int(tc[k]):
            raise SystemExit(f"{where}: thp_config.{k} must be a non-negative integer")


def validate_probe(rec, where, expected_ops, fields=PROBE_FIELDS, thp=False):
    if rec["exit"] != 0:
        sys.stderr.write(f"{where}: exit {rec['exit']}: {rec.get('stderr', '')}\n")
        raise SystemExit(3)
    lines = [l for l in rec["stdout"].splitlines() if l.strip()]
    if len(lines) != 1:
        raise SystemExit(f"{where}: expected exactly one stdout line, got {len(lines)}")
    try:
        data = json.loads(lines[0])
    except json.JSONDecodeError as e:
        raise SystemExit(f"{where}: stdout is not one JSON line: {e}")
    rec["data"] = data
    if not isinstance(data, dict):
        raise SystemExit(f"{where}: judge JSON is not an object")
    for f in fields:
        if f not in data:
            raise SystemExit(f"{where}: probe JSON missing field {f}")
    if set(data) != set(fields):
        raise SystemExit(f"{where}: unexpected probe fields {sorted(set(data) - set(fields))}")
    if thp:
        tc = data["thp_config"]
        if rec["arm"] == "sefer-thp":
            if tc is None:
                raise SystemExit(f"{where}: sefer-thp thp_config must not be null")
            validate_thp_config(tc, where)
        elif tc is not None:
            raise SystemExit(f"{where}: thp_config must be null for {rec['arm']}, got {tc!r}")
    if data["workload"] != "p313_fault_probe":
        raise SystemExit(f"{where}: workload echo {data['workload']!r}")
    if data["arm"] != rec["arm"] or data["cell"] != rec["cell"]:
        raise SystemExit(f"{where}: arm/cell echo mismatch")
    if data["ops"] != expected_ops:
        raise SystemExit(
            f"{where}: cell {data['cell']} ops {data['ops']} != expected {expected_ops}")
    if not isinstance(data["checksum"], str) or not data["checksum"]:
        raise SystemExit(f"{where}: checksum must be a non-empty string")
    if not (isinstance(data["ns_per_op"], (int, float))
            and data["ns_per_op"] > 0
            and data["ns_per_op"] != float("inf")):
        raise SystemExit(f"{where}: bad ns_per_op {data['ns_per_op']!r}")
    phases = data["phases"]
    if not isinstance(phases, dict) or set(phases) != set(PHASES):
        raise SystemExit(f"{where}: phases must be exactly {PHASES}, got {sorted(phases) if isinstance(phases, dict) else phases!r}")
    for ph in PHASES:
        p = phases[ph]
        if not isinstance(p, dict) or set(p) != set(PHASE_FIELDS):
            raise SystemExit(f"{where}: phase {ph} fields must be exactly {PHASE_FIELDS}, got {sorted(p) if isinstance(p, dict) else p!r}")
        for k in PHASE_INT_FIELDS:
            v = p[k]
            if not _nonneg_int(v):
                raise SystemExit(f"{where}: phase {ph}.{k} must be a non-negative integer, got {v!r}")
        for k in PHASE_INT_OR_NULL_FIELDS:
            v = p[k]
            if not _nonneg_int_or_null(v):
                raise SystemExit(f"{where}: phase {ph}.{k} must be a non-negative integer or null, got {v!r}")
    r = data["realloc"]
    if not isinstance(r, dict) or set(r) != set(REALLOC_FIELDS):
        raise SystemExit(f"{where}: realloc fields must be exactly {REALLOC_FIELDS}")
    # moved/total: plain non-negative integers for BOTH arms.
    for k in ("moved", "total"):
        v = r[k]
        if not _nonneg_int(v):
            raise SystemExit(f"{where}: realloc {k}={v!r} must be a non-negative integer")
    # Sefer-only path counters: non-negative int for sefer/sefer-thp, null for mi.
    is_sefer = rec["arm"] in ("sefer", "sefer-thp")
    for k in ("inplace_large", "inplace_small", "fastpath_decline"):
        v = r[k]
        if rec["arm"] == "mi":
            if v is not None:
                raise SystemExit(f"{where}: realloc {k} must be null for mi, got {v!r}")
        elif not _nonneg_int(v):
            raise SystemExit(f"{where}: realloc {k}={v!r} must be a non-negative int for sefer")
    if r["copied_bytes"] is not None:
        raise SystemExit(f"{where}: realloc copied_bytes must be null, got {r['copied_bytes']!r}")
    # sefer/sefer-thp must report sefer_stats alloc-stats counters; mi must report exactly null.
    if is_sefer:
        c = data["sefer_stats"]
        if not isinstance(c, dict) or not c:
            raise SystemExit(f"{where}: sefer sefer_stats must be a non-empty object")
        for k, v in c.items():
            if k == "large_cache_misses":
                if v is not None:
                    raise SystemExit(f"{where}: sefer_stat large_cache_misses must be null")
            elif not _nonneg_int(v):
                raise SystemExit(f"{where}: sefer_stat {k}={v!r} must be a non-negative integer")
    else:
        if data["sefer_stats"] is not None:
            raise SystemExit(f"{where}: mi sefer_stats must be null, got {data['sefer_stats']!r}")
    if thp and rec["arm"] not in ("sefer", "sefer-thp", "mi"):
        raise SystemExit(f"{where}: unexpected arm {rec['arm']!r} (expected sefer, sefer-thp, or mi)")


def validate_gate(rec, where):
    """Parse the r34_23_realloc_direct_gate stdout at --samples 1.

    Exactly 12 SAMPLE lines (one per (pattern, payload) cell, len-7 tokens),
    no unexpected or duplicate pattern-payload, all numeric fields numeric.
    Parsed samples go to rec["samples"]; the raw stdout is kept as-is.
    """
    if rec["exit"] != 0:
        sys.stderr.write(f"{where}: exit {rec['exit']}: {rec.get('stderr', '')}\n")
        raise SystemExit(3)
    if not rec["stdout"].strip():
        raise SystemExit(f"{where}: missing output (empty stdout)")
    seen = {}
    samples = []
    for line in rec["stdout"].splitlines():
        if not line.startswith("SAMPLE,"):
            continue
        c = line.split(",")
        if len(c) != 7:
            raise SystemExit(f"{where}: bad SAMPLE line (want 7 tokens): {line!r}")
        pattern, payload, sample = c[1], c[2], c[3]
        if (pattern, payload) not in GATE_EXPECTED:
            raise SystemExit(f"{where}: unexpected pattern/payload {pattern!r}/{payload!r}")
        if (pattern, payload) in seen:
            raise SystemExit(f"{where}: duplicate pattern/payload {pattern!r}/{payload!r}")
        if not sample.isdigit():
            raise SystemExit(f"{where}: non-numeric sample index {sample!r}")
        if sample != "0":
            raise SystemExit(f"{where}: sample index must be 0, got {sample!r}")
        nums = []
        for tok in c[4:]:
            try:
                nums.append(int(tok))
            except ValueError:
                raise SystemExit(f"{where}: non-numeric value {tok!r} in {line!r}")
            if nums[-1] < 0:
                raise SystemExit(f"{where}: negative value {tok!r} in {line!r}")
        seen[(pattern, payload)] = True
        samples.append([pattern, payload, int(sample)] + nums)
    if len(samples) != GATE_SAMPLES:
        raise SystemExit(f"{where}: {len(samples)} SAMPLE lines, want {GATE_SAMPLES}")
    rec["samples"] = samples


def run_v3(out, probe_bin, probe_sha, reps):
    """P315 v3: fully balanced six-permutation schedule, no gate family."""
    with open(out, "w", encoding="utf8") as fo:
        n = 0
        for rep in range(1, reps + 1):
            for ci, (cell, ops) in enumerate(CELLS):
                for pi, perm in enumerate(PERMS_V3):
                    for pos, arm in enumerate(perm):
                        argv = [probe_bin, arm, cell]
                        rec = launch(argv, probe_sha)
                        rec.update(family="p313", arm=arm, rep=rep, pos=pos,
                                   permutation=pi,
                                   order=",".join(perm), cell=cell,
                                   slot_pos=ci * 18 + pi * 3 + pos)
                        validate_probe(rec,
                                       f"p313 {cell} rep {rep} perm {pi} pos {pos} {arm}",
                                       ops, fields=PROBE_FIELDS_V3, thp=True)
                        fo.write(json.dumps(rec) + "\n")
                        fo.flush()
                        n += 1
            print(f"p313_driver: rep {rep}/{reps} done ({n} launches)", flush=True)
    want = reps * len(CELLS) * 18
    print(f"p313_driver: wrote {out} ({n} launches = {reps} reps x "
          f"{len(CELLS)} cells x 6 permutations x 3 arms; expect {want})")
    if n != want:
        raise SystemExit(f"launch count {n} != expected {want}")


def run(out, probe_bin, probe_sha, gate_bin, gate_sha, reps):
    with open(out, "w", encoding="utf8") as fo:
        n = 0
        for rep in range(1, reps + 1):
            order = "ABBA" if rep % 2 else "BAAB"
            seq = SEQ_ODD if rep % 2 else SEQ_EVEN
            gseq = GATE_SEQ_ODD if rep % 2 else GATE_SEQ_EVEN
            slot_pos = 0
            # FIXED per-rep schedule: the 6 P313 cells in manifest order first…
            for cell, ops in CELLS:
                for pos, arm in enumerate(seq):
                    argv = [probe_bin, arm, cell]
                    rec = launch(argv, probe_sha)
                    rec.update(family="p313", arm=arm, rep=rep, pos=pos,
                               slot_pos=slot_pos, order=order, cell=cell)
                    validate_probe(rec, f"p313 {cell} rep {rep} pos {pos} {arm}", ops)
                    fo.write(json.dumps(rec) + "\n")
                    fo.flush()
                    slot_pos += 1
                    n += 1
            # …then the realloc gate quartet with the same parity.
            for pos, arm in enumerate(gseq):
                argv = [gate_bin, "--allocator", arm, "--samples", "1"]
                rec = launch(argv, gate_sha)
                rec.update(family="gate", arm=arm, rep=rep, pos=pos,
                           slot_pos=slot_pos, order=order, cell=GATE_CELL)
                validate_gate(rec, f"gate rep {rep} pos {pos} {arm}")
                fo.write(json.dumps(rec) + "\n")
                fo.flush()
                slot_pos += 1
                n += 1
            print(f"p313_driver: rep {rep}/{reps} done ({n} launches)", flush=True)
    print(f"p313_driver: wrote {out} ({n} launches = {reps} reps x "
          f"({len(CELLS)} cells x 4 + 1 gate x 4); expect {reps * (len(CELLS) * 4 + 4)})")
    if n != reps * (len(CELLS) * 4 + 4):
        raise SystemExit(f"launch count {n} != expected {reps * (len(CELLS) * 4 + 4)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True, help="path to the single p313_fault_probe binary")
    ap.add_argument("--gate-bin", default=None,
                    help="path to the r34_23_realloc_direct_gate binary "
                         "(v1/v2 slot); omit for the P315 v3 slot")
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=9)
    ap.add_argument("--cells", default=None,
                    help="P318 slot: comma-separated cell filter (only with "
                         "--arms; enables the balanced filtered schedule)")
    ap.add_argument("--arms", default=None,
                    help="P318 slot: comma-separated arm filter, e.g. sefer,mi "
                         "(only with --cells)")
    args = ap.parse_args()
    if not os.path.isfile(args.bin):
        raise SystemExit(f"{args.bin}: not a file")
    cells = _parse_list(args.cells, "cells")
    arms = _parse_list(args.arms, "arms")
    if (cells is None) != (arms is None):
        raise SystemExit("--cells and --arms must be given together")
    if cells is not None:
        if args.gate_bin is not None:
            raise SystemExit("--gate-bin is not supported with --cells/--arms")
        run_filtered(args.out, args.bin, sha256_file(args.bin), args.reps,
                     cells, arms)
        return
    if args.gate_bin is None:
        run_v3(args.out, args.bin, sha256_file(args.bin), args.reps)
        return
    if not os.path.isfile(args.gate_bin):
        raise SystemExit(f"{args.gate_bin}: not a file")
    run(args.out, args.bin, sha256_file(args.bin),
        args.gate_bin, sha256_file(args.gate_bin), args.reps)




# ── P318 slot addition (backwards compatible): --cells/--arms filtering ──────
# Task #318 measurement slot needs ONLY the two x1.25 cells with the two
# plain arms (sefer|mi), exactly one launch per arm per rep, so the same-job
# p313 raw pairs with p318_reducer.reduce_p313 (exactly 9 sefer + 9 mi per
# cell). Without --cells/--arms the file behaves EXACTLY like the upstream
# docs/perf/p313/p313_driver.py (same launch/validate paths, wait4 rusage,
# one binary sha256 per record).
def run_filtered(out, probe_bin, probe_sha, reps, cells, arms):
    if set(cells) - {c for c, _ in CELLS}:
        raise SystemExit(f"unknown cells: {sorted(set(cells) - {c for c, _ in CELLS})}")
    if set(arms) - {"sefer", "mi"}:
        raise SystemExit(f"filtered slot supports arms sefer|mi only, got {arms}")
    with open(out, "w", encoding="utf8") as fo:
        n = 0
        for rep in range(1, reps + 1):
            ordered = list(arms) if rep % 2 == 1 else list(reversed(arms))
            for ci, cell in enumerate(cells):
                ops = CELL_OPS[cell]
                for pos, arm in enumerate(ordered):
                    rec = launch([probe_bin, arm, cell], probe_sha)
                    rec.update(family="p313", arm=arm, rep=rep, pos=pos,
                               permutation=0, order=",".join(ordered),
                               cell=cell, slot_pos=ci * 2 + pos)
                    validate_probe(rec,
                                   f"p313 {cell} rep {rep} pos {pos} {arm}",
                                   ops, fields=PROBE_FIELDS_V3, thp=True)
                    fo.write(json.dumps(rec) + "\n")
                    fo.flush()
                    n += 1
            print(f"p313_driver(slot): rep {rep}/{reps} done ({n} launches)",
                  flush=True)
    want = reps * len(cells) * len(arms)
    print(f"p313_driver(slot): wrote {out} ({n} launches = {reps} reps x "
          f"{len(cells)} cells x {len(arms)} arms; expect {want})")
    if n != want:
        raise SystemExit(f"launch count {n} != expected {want}")


def _parse_list(s, what):
    """Parse a comma-separated filter list: no blanks, no empty tokens,
    no duplicates; None only when the option itself is absent."""
    if s is None:
        return None
    items = [t.strip() for t in s.split(",")]
    if not items or any(not t for t in items):
        raise SystemExit(f"--{what} must be a non-empty comma-separated list "
                         f"without empty tokens, got {s!r}")
    if len(set(items)) != len(items):
        raise SystemExit(f"--{what} must not contain duplicates, got {s!r}")
    return items


if __name__ == "__main__":
    main()
