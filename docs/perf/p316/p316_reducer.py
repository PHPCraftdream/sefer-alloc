#!/usr/bin/env python3
"""P316 THP min-cost reducer (task #316, chunk reducer/selftest). Cargo-free,
dependency-free, git-free: Python 3 stdlib only. Reads ONLY the raw gzip JSONL
written by docs/perf/p316/p316_driver.py and the machine.txt identity file
next to it. Never invokes cargo/git. It IMPORTS the driver (importlib;
side-effect-free at import) and reuses ONLY parse_active_mode,
build_record and williams_row, plus the driver's WILLIAMS_SQUARE constants
for the FIXTURE SCHEDULE (the reducer INDEPENDENTLY recomputes the two
squares and the SEED=1 row permutation for validation — it never consumes a
driver-computed row for its own checks). No dataclasses anywhere.

machine.txt contract (`Key: value` lines written by the driver): Host /
Commit / Compiler / CPU plus exactly ONE `binary sha256: <64 hex>`, followed
by EXACTLY TWO per-mode blocks in the fixed requested order (madvise first,
then always), each keyed by the REQUESTED mode:
  THP requested madvise: madvise
  THP read madvise: always [madvise] never     # full raw sysfs line, verbatim
  THP actual madvise: madvise                  # parsed ACTIVE token
  THP mismatch madvise: true|false
Duplicate/missing mode blocks, wrong ordering or a `mismatch ...: true` block
are hard rejects (a mismatched run must never produce a report).

CLI: `python3 -I p316_reducer.py <raw.jsonl.gz> [--report out.md]
[--csv out.csv]`, add `--check` to re-reduce and byte-compare against
pre-existing report/csv files (never writes them), or `--selftest`.
--selftest builds a synthetic 320-record fixture through the driver's own
build_record API (absolute argv[0], raw stdout JSON line) and runs negative
controls: raw total 160 (a single invocation; two are required), record
count 319, out-of-sequence slot_pos, wrong record/machine binary sha, second
machine sha, argv[0] basename mismatch, mode_mismatch flag, malformed sysfs
raw line, sysfs_raw inconsistent with machine.txt, missing sysfs_after
fields, readback drift (after mode, before mode, after raw line, unflagged
after-token drift), duplicate/missing/
reordered machine mode blocks, missing/invalid smaps_snapshot, Williams row
imbalance, second-square row-design order rotation mismatch, checksum
mismatch, requested/resolved mismatch, nonzero conflict
delta, missing advised bytes, smaps_errors > 0 on a required snapshot
rep-1 wild/phase cell, thp_config on a non-THP arm, malformed JSON,
corrupted report — EVERY mutation must be rejected.

Validates (all strict; bools never accepted as ints; no reliance on `assert`):
  - exactly 320 records = 2 modes (madvise, always) x 5 scenarios
    (wild, phase, large, grow64, growmix) x 8 reps x 4 arms
    (sefer, sefer_thp2, sefer_thp4, mi); seed=1 scale=1 in every launch;
  - THE DRIVER'S WORKING SEQUENCE IS PRESERVED STRICTLY: the raw file is two
    gzip writes back to back — records 0..159 are the madvise invocation and
    records 160..319 the always invocation, with slot_pos GLOBAL across both
    (record i has slot_pos == i, 0..319); a raw total of 160 (one invocation,
    local slot_pos 0..159) is rejected. group g == i//4 (0..79); invocation
    inv == g//40 picks the mode; the local group g%40 decomposes as
    scenario == SCENARIOS[(g%40)//8], rep == (g%40)%8+1, and the 4 arms
    launch as row williams_row(g%40) (reps 1..4: first square rows in order;
    reps 5..8: the SEED=1 row-permuted second square rows in order) with
    `order` == ",".join(ARMS[i] for i in row);
  - requested_mode == mode == sysfs_before_mode == the ACTIVE token of the
    PRE-launch sysfs read for the record's invocation; the driver takes a
    SECOND read immediately after the child returns and records it as
    sysfs_after_raw/sysfs_after_mode; `mode_mismatch` is a bool exactly
    (requested != before_mode OR requested != after_mode OR
    before_mode != after_mode) and any TRUE value rejects the run BEFORE
    any report is generated;
  - `sysfs_raw` == `sysfs_before_raw` (verbatim, INCLUDING the trailing
    newline) and both equal the machine.txt raw line of the record's
    requested mode (that line carries no trailing newline); sysfs_after_raw
    likewise matches it modulo line endings; both raw lines parse (via the
    driver's shared parse_active_mode, which itself rejects malformed lines
    without active brackets) and sysfs_before_mode/sysfs_after_mode equal
    the parsed tokens; `bin` == `argv0_basename` == basename(argv[0])
    (absolute argv[0] path) and argv == [argv[0], scenario, arm, "1", "1"];
  - one binary sha256 everywhere; child exit 0, non-zero wait4 rusage,
    stdout = RESULT diagnostic lines (uniform count) + exactly one JSON
    object line byte-equal to the nested `data`; strict JSON schema (base
    fields exact, build-feature extras uniform across ALL records), finite
    positive ns_per_op, non-negative integer counters with bools excluded,
    scenario/arm echoes, seed/scale;
  - smaps_snapshot is OPTIONAL on every record (absent or null on non-target
    cells) but REQUIRED on repetition 1 of scenarios wild and phase, for
    EVERY arm, in BOTH modes. Schema (produced by the Rust-side agent,
    passed through unvalidated by the driver — this bounded schema is the
    reducer-side contract): exactly the keys {version,
    anon_huge_pages_total_kib, rss_total_kib, vma_count, top_vmas} with
    version == 1, bounded non-negative ints < 2**44, and top_vmas a list of
    at most 8 entries [start_end, size_kib, rss_kib, anon_huge_kib] with a
    non-empty `start-end` string, bounded non-negative ints and rss_kib > 0;
  - `smaps_errors` (Rust-side smaps-collection error counter, emitted as a
    top-level child-JSON field) is a REQUIRED base field, validated as a
    strict non-negative integer (bools excluded). On a REQUIRED snapshot
    cell (rep 1 of wild/phase, every arm, both modes) any smaps_errors > 0
    rejects the run — a snapshot from a run whose smaps collection hit
    errors is not trustworthy evidence. On non-required cells the counter
    may be positive (no snapshot is demanded there) and is reported as-is
    in the smaps table/CSV rows;
  - Williams schedule: the reducer recomputes INDEPENDENTLY the canonical
    balanced Williams 4-row square (first row (0,3,1,2) = low/high
    alternation of the source ARMS, each subsequent row +1 mod 4) and the
    SECOND square as the same square with its ROWS permuted deterministically
    from SEED=1 (random.Random(SEED).shuffle over (0,1,2,3), computed once,
    never taken from the driver), verifies each row of each square is a
    permutation and that within each square's ROW DESIGN every ORDERED pair
    of distinct arms occurs exactly once as an ADJACENT (predecessor,
    successor) step across the rows' arm positions, and then checks the
    records: in EVERY (mode, scenario) cell reps 1..4 use the first square's
    rows 0..3 in order and reps 5..8 the second square's rows 0..3 in order,
    so each row of each square is used exactly once per cell, every arm
    occupies every position exactly 2 times and every ordered within-row
    adjacency occurs exactly 2 times per cell — zero positional/directional
    bias (NOT a predecessor/successor property over repetitions);
  - `checksum` (integer workload sum) IDENTICAL for the 4 arms of every
    (mode, scenario, rep) group — same seeded op stream;
  - thp_config oracle on the THP arms ONLY (absent on sefer/mi): exact
    top-level keys {requested, resolved, process, config_conflicts_delta,
    tuple_conflicts_delta, advised_bytes_delta, charged_bytes_delta}, with
    optional non-negative integer policy_version; tuples accept the legacy
    {mode, min_bytes, budget_bytes, gradient} set or that set plus
    extent/origins. New tuples require PayloadPrefix/Both; requested ==
    resolved == process; both
    conflict deltas exactly 0; advised/charged non-negative; ACTIVATION
    ORACLE: advised_bytes_delta > 0 required per (scenario, arm) cell — both
    THP arms on `large` (log-uniform 64 KiB..32 MiB up to 1 GiB live crosses
    both thresholds) and `sefer_thp2` on `wild` (1% of 1e6 ops via
    r.log_size(1<<20, 4<<20) — log-uniform [1 MiB, 4 MiB), so >= 4 MiB never
    occurs and `sefer_thp4` is NOT asserted there; [2 MiB, 4 MiB) blocks
    appear with very high probability). `phase` (max 1 MiB), `grow64` (64 B)
    and `growmix` (16 B..4 KiB) have no THP-eligible allocations. Basis:
    examples/g1_wild_judge/enabled.rs, seed=1 scale=1.
  - `thp_req`/`thp_res` are NOT unconditional numeric values for P316: the
    new producer emits `thp_req=null, thp_res=null` with
    `thp_req_applies=false` on every P316 arm (sefer/sefer_thp2/sefer_thp4/mi
    — no `sefer_pool` arm exists). These nulls are schema fields, not O2
    (threshold) evidence; legacy records may carry numeric values, but they
    are not used as P316 evidence either. The nested `thp_config` tuple
    (oracle above) remains the P316 THP config evidence.

Statistics (computed in code, never hand-written): per (mode, scenario),
per rep paired log ratios of ns_per_op for the pairs sefer_thp2/sefer,
sefer_thp4/sefer, sefer_thp2/mi, sefer_thp4/mi; geometric mean with 95%
two-sided Student-t interval (n=8, df=7, t=2.365). Medians across the 8 runs
per (mode, scenario, arm) of ns_per_op, peak_rss, end_rss, anon_huge_peak,
anon_huge_end; a SEPARATE peak-RSS THP/base table.
Smaps snapshots (required on rep 1 of wild/phase for every arm in both
modes) are reported from EXACTLY ONE record per (mode, scenario, arm) —
rep 1: anon_huge_pages_total_kib, rss_total_kib, vma_count and the compact
top_vmas list; these are SAMPLED point-in-time peaks captured by the
binary, not continuous measurements; only actual, mismatch-free modes
can appear (mismatched records are rejected before any report).
"""
import argparse
import copy
import gzip
import importlib.util
import io
import json
import math
import os
import random
import re
import sys
import tempfile
from operator import setitem

MODES = ("madvise", "always")
SCENARIOS = ("wild", "phase", "large", "grow64", "growmix")
ARMS = ("sefer", "sefer_thp2", "sefer_thp4", "mi")
REPS, SEED, SCALE = 8, 1, 1
GROUPS_PER_MODE = len(SCENARIOS) * REPS   # 40 — one invocation
GROUPS = len(MODES) * GROUPS_PER_MODE     # 80 — global across both writes
LAUNCHES = GROUPS * len(ARMS)             # 320
PAIRS = (("sefer_thp2", "sefer"), ("sefer_thp4", "sefer"),
         ("sefer_thp2", "mi"), ("sefer_thp4", "mi"))
T95_DF7 = 2.365
# smaps_snapshot: optional outer record key (absent/null on non-target
# cells), REQUIRED on rep 1 of wild/phase for every arm in both modes.
# Rust-agent schema: {version, anon_huge_pages_total_kib, rss_total_kib,
# vma_count, top_vmas=[[start-end, size_kib, rss_kib, anon_huge_kib], ...]}
SMAPS_KEYS = frozenset(("version", "anon_huge_pages_total_kib", "rss_total_kib", "vma_count", "top_vmas"))
SMAPS_MAX, SMAPS_TOP_VMAS_MAX = 1 << 44, 8   # bounded ints; max 8 entries
SMAPS_REQUIRED_SCENARIOS = ("wild", "phase")
SMAPS_REQUIRED_REP = 1
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")
KEYVAL_RE = re.compile(r"^([A-Za-z0-9 ]+): (.*)$")
# Mode-block keys are matched BEFORE the generic KEYVAL_RE so that e.g.
# `THP read madvise: always [madvise] never` is never mistaken for a plain
# identity key (and `THP read restore`-style lines cannot shadow a block).
REQ_KEY_RE = re.compile(r"^THP requested (madvise|always): (.+)$")
READ_KEY_RE = re.compile(r"^THP read (madvise|always): (.*)$")
ACTUAL_KEY_RE = re.compile(r"^THP actual (madvise|always): (.+)$")
MISMATCH_KEY_RE = re.compile(r"^THP mismatch (madvise|always): (true|false)$")
BASE_JSON_FIELDS = frozenset(( "scenario", "arm", "seed", "scale", "ops", "ns_per_op", "peak_rss", "end_rss", "checksum", "pool_req", "pool_res", "thp_req", "thp_res", "thp_hinted", "anon_huge_peak", "anon_huge_end", "user_ms", "kernel_ms", "faults", "smaps_errors"))
OPTIONAL_JSON_FIELDS = frozenset((
    "thp_req_applies",
    "seg_reserved", "seg_released", "config_conflicts", "p222_pool_req",
    "p222_pool_res", "p222_adaptive_ceiling_req", "p222_adaptive_ceiling_resolved",
    "p222_reuse_delta", "p222_pool_after_partial_shrink",
    "p222_post_shrink_rss_kib", "p222_seg_reserved_delta",
    "p222_seg_released_delta", "lane_second_chance", "tier1_hits",
    "tier1_misses"))
THP_CONFIG_KEYS = frozenset(("requested", "resolved", "process", "config_conflicts_delta", "tuple_conflicts_delta", "advised_bytes_delta", "charged_bytes_delta"))
THP_TUPLE_OLD_KEYS = frozenset(("mode", "min_bytes", "budget_bytes", "gradient"))
THP_TUPLE_KEYS = THP_TUPLE_OLD_KEYS | frozenset(("extent", "origins"))
THP_ARM_MIN_BYTES = {"sefer_thp2": 2 << 20, "sefer_thp4": 4 << 20}
# Per-(scenario, arm) activation oracle: cells whose workload MUST produce
# fresh THP-eligible allocations at seed=1 scale=1 (see module docstring).
ACTIVATION_ARMS = {"large": ("sefer_thp2", "sefer_thp4"),
                   "wild": ("sefer_thp2",)}
_DRIVER = None

def _get_driver():
    """Import the driver module ONCE via importlib (side-effect-free: the
    driver's top-level code sits behind a `__main__` guard)."""
    global _DRIVER
    if _DRIVER is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p316_driver.py")
        spec = importlib.util.spec_from_file_location("p316_driver", path)
        if spec is None or spec.loader is None:
            raise SystemExit(f"cannot load driver module from {path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _DRIVER = mod
    return _DRIVER

def williams_square():
    """INDEPENDENT recompute of the canonical balanced Williams 4-row square
    (first row (0,3,1,2), each row +1 mod 4): each row is a permutation and
    every ORDERED pair of distinct arms occurs exactly once as an adjacent
    (predecessor, successor) step across the 4 rows (12 ordered pairs = 4
    rows x 3 adjacencies — the balanced design property for n=4)."""
    rows = tuple(tuple((v + k) % 4 for v in (0, 3, 1, 2)) for k in range(4))
    seen = {}
    for row in rows:
        if sorted(row) != [0, 1, 2, 3]:
            raise AssertionError(f"williams row {row!r} is not a permutation")
        for k in range(3):
            key = (row[k], row[k + 1])
            if key[0] == key[1] or key in seen:
                raise AssertionError(f"williams square: ordered adjacency {key} not unique")
            seen[key] = True
    if len(seen) != 12:
        raise AssertionError("williams square: expected 12 ordered adjacencies")
    return rows

WILLIAMS = williams_square()

def second_square_row_perm(seed=SEED):
    """INDEPENDENT recompute of the SEED-driven row permutation of the second
    Williams square (random.Random(seed).shuffle over (0,1,2,3), one draw):
    the result must be a genuine permutation of the 4 rows."""
    perm = list(range(4))
    random.Random(seed).shuffle(perm)
    if sorted(perm) != [0, 1, 2, 3]:
        raise AssertionError(f"second-square row permutation {perm!r} is not "
                             f"a permutation")
    return tuple(perm)

SECOND_PERM = second_square_row_perm()
WILLIAMS2 = tuple(WILLIAMS[k] for k in SECOND_PERM)

def group_row(g_local):
    """Reducer-side expected row for invocation-local group `g_local` =
    scenario_idx*REPS + (rep-1), recomputed INDEPENDENTLY (never consumed
    from the driver): reps 1..4 use the first square's rows 0..3 in order;
    reps 5..8 the row-permuted second square's rows 0..3 in order."""
    r8 = g_local % REPS
    return (WILLIAMS if r8 < REPS // 2 else WILLIAMS2)[r8 % (REPS // 2)]

def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0

def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)

def parse_jsonl_gz(path):
    recs = []
    with gzip.open(path, "rt", encoding="utf8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{i + 1}: {e}")
    return recs

def parse_identity(path):
    """Parse machine.txt: strict identity + the two per-mode blocks, in the
    fixed requested order madvise -> always. Each block's raw sysfs line is
    parsed with the DRIVER's shared parse_active_mode; `THP actual` must
    agree with the parsed token and `THP mismatch` must be false (a
    mismatched run is rejected here, before any report can exist)."""
    driver = _get_driver()
    with open(path, "r", encoding="utf8") as f:
        raw_lines = f.read().splitlines()
    kv, shas = {}, []
    blocks = {m: {} for m in MODES}
    req_order = []
    for line in raw_lines:
        m = REQ_KEY_RE.match(line)
        if m:
            mode, val = m.group(1), m.group(2)
            blk = blocks[mode]
            if blk:
                raise SystemExit(f"{path}: duplicate mode block for {mode!r}")
            if val != mode:
                raise SystemExit(f"{path}: THP requested {mode}: got {val!r}")
            blk["requested"] = val
            req_order.append(mode)
            continue
        hit = False
        for rx, key in ((READ_KEY_RE, "raw"), (ACTUAL_KEY_RE, "actual"),
                        (MISMATCH_KEY_RE, "mismatch")):
            m = rx.match(line)
            if not m:
                continue
            hit, mode = True, m.group(1)
            blk = blocks[mode]
            if not blk:
                raise SystemExit(f"{path}: `THP {key} {mode}` before its `THP requested` line")
            if key in blk:
                raise SystemExit(f"{path}: duplicate THP {key} {mode!r} line")
            blk[key] = m.group(2)
            break
        if hit:
            continue
        m = KEYVAL_RE.match(line)
        if not m:
            continue
        key, val = m.group(1), m.group(2)
        if key == "binary sha256":
            if not SHA_RE.fullmatch(val):
                raise SystemExit(f"{path}: bad binary sha256 {val!r}")
            if val not in shas:  # the driver writes the identity block once per mode invocation
                shas.append(val)
        else:
            if key in kv and kv[key] != val:
                raise SystemExit(f"{path}: conflicting values for key {key!r}")
            kv[key] = val
    for k in ("Host", "Commit", "Compiler", "CPU"):
        if k not in kv or not kv[k]:
            raise SystemExit(f"{path}: missing {k}")
    if len(shas) != 1:
        raise SystemExit(f"{path}: exactly ONE binary sha256 expected, got {len(shas)}")
    if req_order != list(MODES):
        raise SystemExit(f"{path}: requested mode blocks {req_order!r} must be " f"exactly {list(MODES)} in this order (madvise first, then always)")
    id_ = {"host": kv["Host"], "commit": kv["Commit"], "compiler": kv["Compiler"],
           "cpu": kv["CPU"], "sha256": shas[0]}
    for mode in MODES:
        blk = blocks[mode]
        missing = [k for k in ("requested", "raw", "actual", "mismatch")
                   if k not in blk]
        if missing:
            raise SystemExit(f"{path}: mode {mode!r} block missing {missing} " f"(duplicate/missing mode block)")
        if blk["mismatch"] == "true":
            raise SystemExit(f"{path}: requested/actual mismatch recorded for " f"{mode!r} — mismatched runs are rejected")
        active = driver.parse_active_mode(blk["raw"])
        if blk["actual"] != active:
            raise SystemExit(f"{path}: THP actual {mode}: {blk['actual']!r} != " f"parsed active token {active!r}")
        id_[f"active_{mode}"], id_[f"raw_{mode}"] = active, blk["raw"]
    return id_

def reduce_records(recs, id_):
    """Full validation + statistics; every check runs BEFORE any report."""
    if len(recs) != LAUNCHES:
        # The driver emits TWO invocations (madvise 0..159 + always 160..319,
        # slot_pos global). A raw total of 160 means only one invocation was
        # captured — reject, never reduce a half-run.
        raise AssertionError(f"raw record total {len(recs)} != {LAUNCHES}" + (" — exactly ONE invocation captured (the always " "invocation is missing); both mode invocations " "are required" if len(recs) == 160 else ""))
    driver = _get_driver()
    single_sha = id_["sha256"]
    by_group, extra_sets, result_counts = {}, set(), set()
    for i, r in enumerate(recs):
        # ── strict working sequence (global slot_pos, group decomposition) ──
        sp = r.get("slot_pos")
        if sp != i:
            raise AssertionError(f"rec {i}: slot_pos {sp!r} out of file order (want {i})")
        g, pos = i // 4, i % 4
        g_local = g % GROUPS_PER_MODE
        mode = requested = MODES[g // GROUPS_PER_MODE]
        scenario = SCENARIOS[g_local // REPS]
        rep = g_local % REPS + 1
        row = group_row(g_local)
        arm, order = ARMS[row[pos]], ",".join(ARMS[k] for k in row)
        where = f"p316 {requested}/{mode} {scenario} rep {rep} pos {pos} slot {sp} {arm}"
        expect = {"family": "p316", "requested_mode": requested, "mode": mode,
                  "scenario": scenario, "rep": rep, "pos": pos, "arm": arm,
                  "order": order}
        for key, exp in expect.items():
            if r.get(key) != exp:
                raise AssertionError(f"{where}: {key} {r.get(key)!r} != {exp!r}")
        # Honest sysfs metadata: the driver reads sysfs immediately BEFORE
        # the launch (mode/sysfs_raw/sysfs_before_mode/sysfs_before_raw) and
        # again immediately AFTER the child returns
        # (sysfs_after_raw/sysfs_after_mode). Both raw lines must equal the
        # machine.txt raw line of the requested mode (modulo line endings;
        # the record keeps the FULL raw line incl. trailing newline), the
        # before raw must equal sysfs_raw byte-for-byte, and both raws must
        # parse (shared driver parser; malformed lines raise inside the
        # parser) to the recorded before/after tokens.
        machine_raw = id_[f"raw_{requested}"]
        sysfs = r.get("sysfs_raw")
        before_raw = r.get("sysfs_before_raw")
        after_raw = r.get("sysfs_after_raw")
        before_mode = r.get("sysfs_before_mode")
        after_mode = r.get("sysfs_after_mode")
        for name, val in (("sysfs_raw", sysfs),
                          ("sysfs_before_raw", before_raw),
                          ("sysfs_after_raw", after_raw),
                          ("sysfs_before_mode", before_mode),
                          ("sysfs_after_mode", after_mode)):
            if not isinstance(val, str):
                raise AssertionError(f"{where}: {name} {val!r} must be a " f"string (driver record schema)")
        if before_raw != sysfs:
            raise AssertionError(f"{where}: sysfs_before_raw {before_raw!r} != " f"sysfs_raw {sysfs!r}")
        if sysfs.rstrip("\r\n") != machine_raw.rstrip("\r\n"):
            raise AssertionError(f"{where}: sysfs_raw {sysfs!r} != " f"machine.txt raw line {machine_raw!r}")
        if after_raw.rstrip("\r\n") != machine_raw.rstrip("\r\n"):
            raise AssertionError(f"{where}: sysfs_after_raw {after_raw!r} != " f"machine.txt raw line {machine_raw!r}")
        parsed_before = driver.parse_active_mode(before_raw)
        if before_mode != mode or parsed_before != mode:
            raise AssertionError(f"{where}: mode/before_mode {before_mode!r} " f"vs active token {parsed_before!r} parsed from " f"sysfs_before_raw (want {mode!r})")
        parsed_after = driver.parse_active_mode(after_raw)
        if parsed_after != after_mode:
            raise AssertionError(f"{where}: sysfs_after_mode {after_mode!r} != " f"active token {parsed_after!r} parsed from " f"sysfs_after_raw")
        mm = r.get("mode_mismatch")
        expect_mm = (requested != before_mode or requested != after_mode
                     or before_mode != after_mode)
        if not isinstance(mm, bool) or mm is not expect_mm:
            raise AssertionError(f"{where}: mode_mismatch {mm!r} must be a bool " f"equal to (requested != before OR requested != " f"after OR before != after) = {expect_mm}")
        if mm:
            raise AssertionError(f"{where}: mode_mismatch is true (requested " f"{requested!r}, before {before_mode!r}, after " f"{after_mode!r}) — mismatched records are rejected " f"before any report")
        # ── launch shell ──
        if r.get("exit") != 0:
            raise AssertionError(f"{where}: nonzero child exit")
        if r.get("bin_sha256") != single_sha:
            raise AssertionError(f"{where}: binary sha mismatch")
        argv = r.get("argv")
        if not isinstance(argv, list) or len(argv) != 5:
            raise AssertionError(f"{where}: argv {argv!r}")
        bin_base = os.path.basename(argv[0])
        if r.get("bin") != bin_base or r.get("argv0_basename") != bin_base:
            raise AssertionError(f"{where}: bin {r.get('bin')!r} / argv0_basename " f"{r.get('argv0_basename')!r} != basename(argv[0]) " f"{bin_base!r} (argv[0] must stay the recorded binary)")
        if argv != [argv[0], scenario, arm, str(SEED), str(SCALE)]:
            raise AssertionError(f"{where}: argv {argv!r}")
        ru = r.get("rusage")
        if not isinstance(ru, dict):
            raise AssertionError(f"{where}: rusage")
        for k in ("utime_s", "stime_s"):
            if not _num(ru.get(k)) or ru[k] < 0:
                raise AssertionError(f"{where}: rusage.{k}")
        if ru["utime_s"] + ru["stime_s"] <= 0:
            raise AssertionError(f"{where}: zero wait4 CPU")
        if not _num(ru.get("maxrss_kb")) or ru["maxrss_kb"] <= 0:
            raise AssertionError(f"{where}: zero wait4 RSS")
        if not _nonneg_int(ru.get("minflt")):
            raise AssertionError(f"{where}: rusage.minflt")
        # ── smaps_snapshot: optional, REQUIRED on rep 1 of wild/phase ──
        _check_smaps(r, where, rep, scenario)
        # ── stdout: RESULT lines + exactly one JSON object, nested data equal ──
        nonempty = [l for l in str(r.get("stdout", "")).split("\n") if l.strip()]
        json_lines = [l for l in nonempty if not (l.startswith("RESULT ") and "=" in l)]
        if len(json_lines) != 1:
            raise AssertionError(f"{where}: stdout must hold exactly one JSON object line")
        try:
            parsed = json.loads(json_lines[0])
        except json.JSONDecodeError as e:
            raise AssertionError(f"{where}: stdout JSON: {e}")
        if parsed != r.get("data"):
            raise AssertionError(f"{where}: parsed stdout != nested data")
        d = r["data"]
        if not isinstance(d, dict):
            raise AssertionError(f"{where}: no parsed child JSON")
        nrl = r.get("n_result_lines")
        if not _nonneg_int(nrl) or nrl != len(nonempty) - len(json_lines):
            raise AssertionError(f"{where}: n_result_lines {nrl!r}")
        unknown = sorted(set(d) - BASE_JSON_FIELDS - OPTIONAL_JSON_FIELDS - {"thp_config"})
        if unknown:
            raise AssertionError(f"{where}: unexpected JSON fields {unknown}")
        extra_sets.add(tuple(sorted(set(d) - BASE_JSON_FIELDS - {"thp_config"})))
        result_counts.add(nrl)
        for k in BASE_JSON_FIELDS:
            if k not in d:
                raise AssertionError(f"{where}: JSON missing {k}")
        for k, exp in (("scenario", scenario), ("arm", arm), ("seed", SEED)):
            if d[k] != exp:
                raise AssertionError(f"{where}: {k} echo {d[k]!r} != {exp!r}")
        if not _num(d["scale"]) or d["scale"] != SCALE:
            raise AssertionError(f"{where}: scale")
        if not _nonneg_int(d["ops"]) or d["ops"] <= 0:
            raise AssertionError(f"{where}: ops")
        nspo = d["ns_per_op"]
        if not _num(nspo) or not math.isfinite(nspo) or nspo <= 0:
            raise AssertionError(f"{where}: ns_per_op must be finite positive, got {nspo!r}")
        # ── thp_req/thp_res/thp_req_applies schema (strict, fail-closed) ──
        # g1_wild_judge compatibility: key order is legacy-retained and
        # thp_req/thp_res/thp_hinted are always emitted; the appended
        # thp_req_applies flag discriminates legacy vs new schema.
        if "thp_req_applies" not in d:
            # Legacy schema (flag ABSENT): thp_req/thp_res must both be
            # non-negative ints. These fields are NOT P316 scoring inputs.
            if not (_nonneg_int(d["thp_req"]) and _nonneg_int(d["thp_res"])):
                raise AssertionError(f"{where}: legacy thp_req={d['thp_req']!r}/"
                                     f"thp_res={d['thp_res']!r} must be non-negative ints (no bool)")
        else:
            # New schema (flag present): must be a strict bool.
            applies = d["thp_req_applies"]
            if not isinstance(applies, bool):
                raise AssertionError(f"{where}: thp_req_applies={applies!r} must be a bool")
            # Explicit membership checks: applies=false requires thp_req/
            # thp_res to be PRESENT keys (absence is never JSON null).
            for k in ("thp_req", "thp_res"):
                if k not in d:
                    raise AssertionError(f"{where}: thp_req_applies present "
                                         f"requires {k} to be a PRESENT key "
                                         f"(missing keys are never JSON null)")
            req, res = d["thp_req"], d["thp_res"]
            if applies is False:
                # Not applied: req/res must both be JSON null.
                if req is not None or res is not None:
                    raise AssertionError(f"{where}: thp_req_applies=false requires "
                                         f"thp_req/thp_res null, got {req!r}/{res!r}")
            else:
                # P316 judge arms are ONLY sefer/sefer_thp2/sefer_thp4/mi —
                # never sefer_pool — so thp_req_applies=true is IMPOSSIBLE
                # here and must be rejected outright (fail closed, before
                # any req/res matching is even considered).
                raise AssertionError(f"{where}: thp_req_applies=true is "
                                     f"impossible for P316 arms (no "
                                     f"sefer_pool arm exists); got "
                                     f"{applies!r}")
        for k in ("peak_rss", "end_rss", "anon_huge_peak", "anon_huge_end",
                  "checksum", "pool_req", "pool_res",
                  "thp_hinted", "user_ms", "kernel_ms", "faults",
                  "smaps_errors"):
            if not _nonneg_int(d[k]):
                raise AssertionError(f"{where}: {k}={d[k]!r} must be a non-negative int (no bool)")
        # ── smaps_errors honesty: a REQUIRED-cell snapshot must come from an
        # error-free smaps collection (rep SMAPS_REQUIRED_REP of
        # SMAPS_REQUIRED_SCENARIOS; non-required cells may report > 0) ──
        if rep == SMAPS_REQUIRED_REP and scenario in SMAPS_REQUIRED_SCENARIOS \
                and d["smaps_errors"] > 0:
            raise AssertionError(f"{where}: smaps_errors={d['smaps_errors']} " f"> 0 on a REQUIRED snapshot cell (rep {rep} of " f"{scenario!r}) — the snapshot is not trustworthy, run " f"rejected")
        # ── thp_config oracle ──
        tc = d.get("thp_config")
        if arm in THP_ARM_MIN_BYTES:
            if not isinstance(tc, dict) or set(tc) not in (
                    set(THP_CONFIG_KEYS), set(THP_CONFIG_KEYS) | {"policy_version"}):
                raise AssertionError(f"{where}: thp_config keys")
            if "policy_version" in tc and not _nonneg_int(tc["policy_version"]):
                raise AssertionError(f"{where}: thp_config.policy_version must be a non-negative integer")
            grads = []
            for kk in ("requested", "resolved", "process"):
                t = tc[kk]
                if not isinstance(t, dict) or frozenset(t) not in (THP_TUPLE_OLD_KEYS, THP_TUPLE_KEYS):
                    raise AssertionError(f"{where}: thp_config.{kk} keys must be the exact old or new tuple keys")
                has_extent_origins = frozenset(t) == THP_TUPLE_KEYS
                if (t["mode"] != "Always" or not _nonneg_int(t["min_bytes"])
                        or t["min_bytes"] != THP_ARM_MIN_BYTES[arm]
                        or not _nonneg_int(t["budget_bytes"]) or t["budget_bytes"] != 0
                        or not isinstance(t["gradient"], str) or not t["gradient"]
                        or (has_extent_origins and
                            (t["extent"] != "PayloadPrefix" or t["origins"] != "Both"))):
                            raise AssertionError(f"{where}: thp_config.{kk} must be a valid old four-key or new six-key tuple with mode=Always, " f"min_bytes={THP_ARM_MIN_BYTES[arm]}, budget_bytes=0, " f"non-empty gradient and, for new tuples, PayloadPrefix/Both")
                grads.append(t["gradient"])
            if len(set(grads)) != 1:
                raise AssertionError(f"{where}: thp_config gradients differ")
            for kk in ("requested", "resolved", "process"):
                if tc[kk] != tc["requested"]:
                    raise AssertionError(f"{where}: thp_config.{kk} != requested")
            for kk in ("config_conflicts_delta", "tuple_conflicts_delta"):
                if tc[kk] != 0 or not _nonneg_int(tc[kk]):
                    raise AssertionError(f"{where}: thp_config.{kk} must be exactly 0")
            for kk in ("advised_bytes_delta", "charged_bytes_delta"):
                if not _nonneg_int(tc[kk]):
                    raise AssertionError(f"{where}: thp_config.{kk} must be non-negative")
            if arm in ACTIVATION_ARMS.get(scenario, ()) and tc["advised_bytes_delta"] <= 0:
                raise AssertionError(f"{where}: advised_bytes_delta must be > 0 on " f"{scenario} for {arm} (workload produces fresh " f"THP-eligible allocations)")
        elif "thp_config" in d:
            raise AssertionError(f"{where}: thp_config must be absent for {arm}")
        by_group.setdefault((mode, scenario, rep), []).append(r)
    # Build-feature extras and RESULT line count must be uniform (one binary).
    if len(extra_sets) != 1:
        raise AssertionError(f"non-uniform build-feature extras: {sorted(extra_sets)}")
    if len(result_counts) != 1:
        raise AssertionError(f"non-uniform RESULT line counts: {sorted(result_counts)}")
    # Grid closure + per-group invariants.
    want = {(m, s, rp) for m in MODES for s in SCENARIOS for rp in range(1, REPS + 1)}
    if set(by_group) != want:
        raise AssertionError(f"group grid mismatch: {set(by_group) ^ want}")
    for key, blk in by_group.items():
        if len(blk) != 4:
            raise AssertionError(f"{key}: {len(blk)} launches, want 4")
        if sorted(r["pos"] for r in blk) != [0, 1, 2, 3]:
            raise AssertionError(f"{key}: pos sequence within the group")
        if len({r["data"]["checksum"] for r in blk}) != 1:
            raise AssertionError(f"{key}: checksum differs across arms")
    _check_rotation(by_group)
    return _statistics(recs, by_group)

def _check_smaps(rec, where, rep, scenario):
    """smaps_snapshot: optional outer key (absent/null on non-target cells),
    REQUIRED on rep SMAPS_REQUIRED_REP of SMAPS_REQUIRED_SCENARIOS for every
    arm in both modes. Rust-agent schema: exactly {version,
    anon_huge_pages_total_kib, rss_total_kib, vma_count, top_vmas}; version
    == 1; bounded non-negative ints; top_vmas at most SMAPS_TOP_VMAS_MAX
    entries [start_end, size_kib, rss_kib, anon_huge_kib], rss_kib > 0."""
    required = rep == SMAPS_REQUIRED_REP and scenario in SMAPS_REQUIRED_SCENARIOS
    snap = rec.get("smaps_snapshot")
    if snap is None:
        if required:
            raise AssertionError(f"{where}: smaps_snapshot is REQUIRED on rep {rep} " f"of {scenario!r} (every arm, both modes)")
        return
    if not isinstance(snap, dict) or frozenset(snap) != SMAPS_KEYS:
        got = sorted(snap) if isinstance(snap, dict) else snap
        raise AssertionError(f"{where}: smaps_snapshot keys must be exactly " f"{sorted(SMAPS_KEYS)}, got {got!r}")
    if snap["version"] != 1 or isinstance(snap["version"], bool):
        raise AssertionError(f"{where}: smaps_snapshot.version must be 1, got {snap['version']!r}")
    for k in ("anon_huge_pages_total_kib", "rss_total_kib", "vma_count"):
        v = snap[k]
        if not _nonneg_int(v) or v >= SMAPS_MAX:
            raise AssertionError(f"{where}: smaps_snapshot.{k}={v!r} must be a " f"non-negative int < {SMAPS_MAX}")
    tv = snap["top_vmas"]
    if not isinstance(tv, list) or len(tv) > SMAPS_TOP_VMAS_MAX:
        raise AssertionError(f"{where}: smaps_snapshot.top_vmas must be a list of at " f"most {SMAPS_TOP_VMAS_MAX} entries, got " f"{len(tv) if isinstance(tv, list) else tv!r}")
    for e in tv:
        if not isinstance(e, list) or len(e) != 4:
            raise AssertionError(f"{where}: smaps_snapshot.top_vmas entry {e!r} must " f"be [start_end, size_kib, rss_kib, anon_huge_kib]")
        if not isinstance(e[0], str) or not e[0]:
            raise AssertionError(f"{where}: smaps_snapshot.top_vmas start_end {e[0]!r} " f"must be a non-empty `start-end` string")
        for k, v in (("size_kib", e[1]), ("rss_kib", e[2]), ("anon_huge_kib", e[3])):
            if not _nonneg_int(v) or v >= SMAPS_MAX:
                raise AssertionError(f"{where}: smaps_snapshot.top_vmas {k}={v!r} must " f"be a non-negative int < {SMAPS_MAX}")
        if e[2] <= 0:
            raise AssertionError(f"{where}: smaps_snapshot.top_vmas rss_kib must be > 0 (entry {e!r})")
    # Cross-record invariant: the snapshot's huge-page total must agree with
    # the record's own `anon_huge_peak` (bytes) within a 64 KiB tolerance
    # (KiB->B rounding + sampler skew); a larger gap means the snapshot and
    # the parsed stdout don't describe the same process state.
    data = rec.get("data")
    peak = data.get("anon_huge_peak") if isinstance(data, dict) else None
    if not _nonneg_int(peak):
        raise AssertionError(f"{where}: data.anon_huge_peak={peak!r} must be a " f"non-negative int whenever smaps_snapshot is present")
    snapshot_bytes = snap["anon_huge_pages_total_kib"] * 1024
    tolerance = 64 * 1024
    if abs(snapshot_bytes - peak) > tolerance:
        raise AssertionError(f"{where}: smaps_snapshot total {snapshot_bytes} B vs " f"data.anon_huge_peak {peak} B differ by more than the " f"{tolerance} B tolerance")

def _check_rotation(by_group):
    """Two-square Williams balancing per (mode, scenario) cell across the 8
    reps: reps 1..4 use the first square's rows in order and reps 5..8 the
    SEED=1 row-permuted second square's rows in order, so each row of each
    square is used exactly once per cell -> every (arm, position) exactly 2
    and every ordered WITHIN-ROW ADJACENCY (the row-design's adjacent arm
    positions — NOT a predecessor/successor property over repetitions)
    exactly 2, once per square."""
    half = REPS // 2
    distinct = [(a, b) for a in ARMS for b in ARMS if a != b]
    for mode in MODES:
        for si, scenario in enumerate(SCENARIOS):
            rows = [group_row(si * REPS + rp - 1) for rp in range(1, REPS + 1)]
            pos_count = {(a, p): 0 for a in ARMS for p in range(4)}
            pair_count = {}
            for rep in range(1, REPS + 1):
                row = rows[rep - 1]
                if sorted(row) != [0, 1, 2, 3]:
                    raise AssertionError(f"{mode}/{scenario}: row {row!r} is "
                                         f"not a permutation of the 4 arms")
                for pos, arm_idx in enumerate(row):
                    pos_count[(ARMS[arm_idx], pos)] += 1
                for j in range(3):
                    key = (ARMS[row[j]], ARMS[row[j + 1]])
                    pair_count[key] = pair_count.get(key, 0) + 1
            # Two-square completeness: each square contributes each of its
            # 4 rows exactly once per cell.
            for sq, square in enumerate((WILLIAMS, WILLIAMS2)):
                cell = rows[sq * half:(sq + 1) * half]
                for k in range(4):
                    if cell.count(square[k]) != 1:
                        raise AssertionError(f"{mode}/{scenario}: square {sq} "
                                             f"row {k} used "
                                             f"{cell.count(square[k])} times, "
                                             f"want exactly 1 per cell")
            for (a, p), c in pos_count.items():
                if c != 2:
                    raise AssertionError(f"{mode}/{scenario}: arm {a} position {p} " f"count {c} != 2 (two Williams squares must be " f"position-balanced across {REPS} reps)")
            for (a, b), c in pair_count.items():
                if c != 2:
                    raise AssertionError(f"{mode}/{scenario}: ordered row-design " f"adjacency ({a} -> {b}) count {c} != 2 across {REPS} reps")
            if len(pair_count) != 12:
                raise AssertionError(f"{mode}/{scenario}: expected all 12 ordered " f"row-design adjacencies, got {len(pair_count)}")

def median(xs):
    """Median of a non-empty sample; even length averages the two middles."""
    if not xs:
        raise AssertionError("median expects a non-empty sample")
    t, n = sorted(xs), len(xs)
    return (t[n // 2 - 1] + t[n // 2]) / 2 if n % 2 == 0 else t[n // 2]

def gm_ci(logs):
    """Geometric mean + 95% Student-t interval of log-ratios (n=8, df=7, t=2.365)."""
    n = len(logs)
    if n != REPS:
        raise AssertionError(f"gm/ci needs {REPS} paired samples, got {n}")
    m = sum(logs) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in logs) / (n - 1))
    half = T95_DF7 * sd / math.sqrt(n)
    return math.exp(m), math.exp(m - half), math.exp(m + half)

def _statistics(recs, by_group):
    """Paired time ratios, per-cell medians, peak-RSS THP/base table."""
    ratios = []
    for mode in MODES:
        for scenario in SCENARIOS:
            for num, den in PAIRS:
                logs = []
                for rep in range(1, REPS + 1):
                    v = {r["arm"]: r["data"]["ns_per_op"]
                         for r in by_group[(mode, scenario, rep)]}
                    if v[num] <= 0 or v[den] <= 0:
                        raise AssertionError(f"{mode}/{scenario}#{rep}: arm values must be positive")
                    logs.append(math.log(v[num] / v[den]))
                gm, lo, hi = gm_ci(logs)
                ratios.append({"mode": mode, "scenario": scenario, "num": num, "den": den, "gm": gm, "lo": lo, "hi": hi})
    medians = []
    for mode in MODES:
        for scenario in SCENARIOS:
            entry = {"mode": mode, "scenario": scenario}
            for arm in ARMS:
                rs = [r for r in recs if r["mode"] == mode and r["scenario"] == scenario and r["arm"] == arm]
                if len(rs) != REPS:
                    raise AssertionError(f"{mode}/{scenario}/{arm}: {len(rs)} launches, want {REPS}")
                for k in ("ns_per_op", "peak_rss", "end_rss", "anon_huge_peak",
                          "anon_huge_end"):
                    entry[f"{arm}_{k}"] = median([r["data"][k] for r in rs])
                # THP advised/charged byte medians (0 for non-THP arms, which
                # carry no thp_config at all).
                for k in ("advised_bytes_delta", "charged_bytes_delta"):
                    entry[f"{arm}_{k}"] = (median([r["data"]["thp_config"][k] for r in rs]) if arm in THP_ARM_MIN_BYTES else 0)
            medians.append(entry)
    rss_ratios = []
    for e in medians:
        for arm in ("sefer_thp2", "sefer_thp4"):
            base = e[f"sefer_peak_rss"]
            if base <= 0:
                raise AssertionError(f"{e['mode']}/{e['scenario']}: zero base RSS")
            rss_ratios.append({"mode": e["mode"], "scenario": e["scenario"], "num": arm, "den": "sefer", "ratio": e[f"{arm}_peak_rss"] / base})
    smaps_rows = []
    for mode in MODES:
        for scenario in SMAPS_REQUIRED_SCENARIOS:
            for arm in ARMS:
                rs = [r for r in recs if r["mode"] == mode
                      and r["scenario"] == scenario and r["arm"] == arm
                      and r["rep"] == SMAPS_REQUIRED_REP]
                if len(rs) != 1 or not isinstance(rs[0].get("smaps_snapshot"), dict):
                    raise AssertionError(
                        f"{mode}/{scenario}/{arm}: expected exactly ONE "
                        f"smaps snapshot on rep {SMAPS_REQUIRED_REP}")
                snap = rs[0]["smaps_snapshot"]
                smaps_rows.append({"mode": mode, "scenario": scenario,
                                   "arm": arm,
                                   "anon_huge_pages_total_kib": snap["anon_huge_pages_total_kib"],
                                   "rss_total_kib": snap["rss_total_kib"],
                                   "vma_count": snap["vma_count"],
                                   "smaps_errors": rs[0]["data"]["smaps_errors"],
                                   "top_vmas": snap["top_vmas"]})
    return {"ratios": ratios, "medians": medians, "rss_ratios": rss_ratios,
            "smaps_rows": smaps_rows}

def _f(v):
    return f"{v:.6f}"

_REPORT_INTRO = """# P316 THP min-cost — g1_wild_judge paired ratios (sefer / sefer_thp2 / sefer_thp4 / mi)

Derived only from the raw gzip JSONL + machine.txt of the P316 slot
(docs/perf/p316/p316_driver.py, 320 posix_spawn/wait4 launches =
2 sysfs modes x 5 scenarios x 8 reps x 4 arms, seed=1 scale=1, ONE
binary; slot_pos is global across both mode invocations; each mode block
below is reported per its ACTUAL active sysfs mode).
Ratio > 1 means the numerator is slower (ns_per_op).

Host: {host}, Commit: `{commit}`, Compiler: {compiler}, CPU: {cpu},
binary sha256 `{sha256}`.
THP sysfs (honest observations): madvise raw `{raw_madvise}` (actual active
`{active_madvise}`); always raw `{raw_always}` (actual active
`{active_always}`).
Rotation: per (mode, scenario, rep) group the 4 arms launch as one row of
the balanced Williams 4-row square (first row alternates low/high, each row
+1 mod 4); reps 1..4 of every cell use the first square's rows 0..3 in
order, reps 5..8 the SAME square with its ROWS permuted deterministically
from SEED=1 (one random.Random(SEED).shuffle, reused for every cell). Across
the 8 reps of every (mode, scenario) cell each row of each square is used
exactly once: zero positional bias, and every ordered within-row adjacency
(the row-design's adjacent arm positions) occurs exactly twice per cell.
Per-rep paired log ratios;
geometric mean with 95% two-sided Student-t interval (n=8, df=7, t=2.365).

| mode | scenario | pair | gm | 95% CI |
|---|---|---|---:|---:|
"""

_REPORT_ACT = """
Activation oracle: advised_bytes_delta > 0 was required for both THP arms on
`large` (64 KiB..32 MiB log-uniform, 1 GiB live — crosses both thresholds)
and for `sefer_thp2` on `wild` (1% of 1e6 ops drawn log-uniform from
[1 MiB, 4 MiB) via r.log_size(1<<20, 4<<20): sizes are strictly < 4 MiB, so a
>= 4 MiB block never occurs and `sefer_thp4` is NOT asserted on `wild`;
[2 MiB, 4 MiB) blocks appear with very high probability, so the 2 MiB arm
must activate). `phase` (max 1 MiB), `grow64` (64 B) and `growmix`
(16 B..4 KiB) have no THP-eligible allocations. charged_bytes_delta is
non-negative (budget 0); advised bytes do not by themselves guarantee
residency — the anon_huge medians above are the residency evidence.
"""

def report_md(results, id_):
    # Mode labels in every table are the ACTUAL active sysfs read token from
    # machine.txt, never the scheduled requested constant (the reducer only
    # reaches a report when the two are validated equal, so this relabeling
    # is honest reporting, not a semantics change).
    act = {m: id_[f"active_{m}"] for m in MODES}
    md = [_REPORT_INTRO.format(**id_)]
    for r in results["ratios"]:
        md.append(f"| {act[r['mode']]} | {r['scenario']} | {r['num']}/{r['den']} | " f"{_f(r['gm'])} | [{_f(r['lo'])}; {_f(r['hi'])}] |")
    md += ["\nMedians across the 8 runs per (mode, scenario, arm): ns_per_op,",
           "peak RSS, end RSS, AnonHugePages peak and end (bytes; end_rss and",
           "anon_huge_* as reported by the binary from smaps_rollup).", "",
           "| mode | scenario | arm | ns_per_op | peak_rss | end_rss |"
           " anon_huge_peak | anon_huge_end |",
           "|---|---|---|---:|---:|---:|---:|---:|"]
    for e in results["medians"]:
        for arm in ARMS:
            md.append(f"| {act[e['mode']]} | {e['scenario']} | {arm} | " + " | ".join(_f(e[f"{arm}_{k}"]) for k in ("ns_per_op", "peak_rss", "end_rss", "anon_huge_peak", "anon_huge_end")) + " |")
    md += ["\nPeak RSS THP/base table: ratio of medians (sefer_thp2/sefer,",
           "sefer_thp4/sefer) per (mode, scenario).", "",
           "| mode | scenario | pair | peak RSS median ratio |",
           "|---|---|---|---:|"]
    for r in results["rss_ratios"]:
        md.append(f"| {act[r['mode']]} | {r['scenario']} | {r['num']}/{r['den']} | {_f(r['ratio'])} |")
    md += ["\nTHP advised/charged byte medians per (mode, scenario, arm) (bytes;",
           "0 for non-THP arms, which carry no thp_config).", "",
           "| mode | scenario | arm | advised_bytes_delta | charged_bytes_delta |",
           "|---|---|---|---:|---:|"]
    for e in results["medians"]:
        for arm in ARMS:
            md.append(f"| {act[e['mode']]} | {e['scenario']} | {arm} | " + " | ".join(_f(e[f"{arm}_{k}"]) for k in ("advised_bytes_delta", "charged_bytes_delta")) + " |")
    md += ["\nSmaps snapshots (exactly ONE snapshot per (mode, scenario, arm),",
           "from rep 1 of the wild/phase cells; SAMPLED point-in-time peak",
           "captured by the binary at exit, NOT a continuous monitor; the",
           "driver enforces snapshot-file freshness, and only actual,",
           "mismatch-free sysfs modes can appear here; the Rust-side",
           "smaps_errors counter is 0 on every REQUIRED snapshot cell (a",
           "positive counter there rejects the run) and is reported as-is).", "",
           "| mode | scenario | arm | anon_huge_pages_total_kib | rss_total_kib |"
           " vma_count | smaps_errors | top VMAs (start-end: Rss KiB, AnonHuge KiB) |",
           "|---|---|---|---:|---:|---:|---:|---|"]
    for s in results["smaps_rows"]:
        tops = "; ".join(
            f"{e[0]}: Rss {e[2]}, AnonHuge {e[3]}" for e in s["top_vmas"]) or "-"
        md.append(f"| {act[s['mode']]} | {s['scenario']} | {s['arm']} | "
                  f"{s['anon_huge_pages_total_kib']} | {s['rss_total_kib']} | "
                  f"{s['vma_count']} | {s['smaps_errors']} | {tops} |")
    md.append(_REPORT_ACT)
    return "\n".join(md) + "\n"

def report_csv(results):
    """Deterministic summary CSV: every ratio/median names its numerator and
    denominator, every value carries its CI columns, and median rows carry an
    explicit delta_vs_sefer column (no unnamed `lo` slots).
    smaps_snapshot rows carry the per-(mode, scenario, arm) snapshot sums/
    counts (value = the counter, from rep 1 of wild/phase); smaps_top_vma
    rows carry one row per top_vmas entry: metric = `top_vma[j] <start-end>`,
    value = size_kib, ci_lo = rss_kib, ci_hi = anon_huge_kib."""
    out = io.StringIO()
    out.write("kind,mode,scenario,numerator,denominator,metric," "value,ci_lo,ci_hi,delta_vs_sefer\n")
    for r in results["ratios"]:
        out.write(f"time_ratio,{r['mode']},{r['scenario']},{r['num']},{r['den']}," f"ns_per_op,{_f(r['gm'])},{_f(r['lo'])},{_f(r['hi'])},\n")
    for r in results["rss_ratios"]:
        out.write(f"rss_ratio,{r['mode']},{r['scenario']},{r['num']},{r['den']}," f"peak_rss,{_f(r['ratio'])},,,\n")
    for e in results["medians"]:
        for arm in ARMS:
            for k in ("ns_per_op", "peak_rss", "end_rss", "anon_huge_peak",
                      "anon_huge_end"):
                delta = e[f"{arm}_{k}"] - e[f"sefer_{k}"] if arm != "sefer" else 0.0
                out.write(f"median,{e['mode']},{e['scenario']},{arm},,{k}," f"{_f(e[f'{arm}_{k}'])},,,{_f(delta)}\n")
            for k in ("advised_bytes_delta", "charged_bytes_delta"):
                delta = e[f"{arm}_{k}"] - e[f"sefer_{k}"] if arm != "sefer" else 0.0
                out.write(f"thp_bytes_median,{e['mode']},{e['scenario']},{arm},," f"{k},{_f(e[f'{arm}_{k}'])},,,{_f(delta)}\n")
    for s in results["smaps_rows"]:
        for k in ("anon_huge_pages_total_kib", "rss_total_kib", "vma_count",
                  "smaps_errors"):
            out.write(f"smaps_snapshot,{s['mode']},{s['scenario']},{s['arm']},," f"{k},{s[k]},,,\n")
        for j, e in enumerate(s["top_vmas"]):
            out.write(f"smaps_top_vma,{s['mode']},{s['scenario']},{s['arm']},," f"top_vma[{j}] {e[0]},{e[1]},{e[2]},{e[3]},\n")
    return out.getvalue()

def main(argv=None):
    ap = argparse.ArgumentParser( description="P316 THP min-cost reducer (strict raw validation + report)")
    ap.add_argument("raw", nargs="?", help="raw.jsonl.gz from p316_driver.py")
    ap.add_argument("--report", help="write the markdown report here")
    ap.add_argument("--csv", help="write the summary CSV here")
    ap.add_argument("--check", action="store_true", help="regenerate and byte-compare against --report/--csv (never writes them)")
    ap.add_argument("--selftest", action="store_true", help="synthetic fixture + negative controls")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.raw:
        ap.error("raw path or --selftest required")
    machine = os.path.join(os.path.dirname(os.path.abspath(args.raw)), "machine.txt")
    id_ = parse_identity(machine)
    results = reduce_records(parse_jsonl_gz(args.raw), id_)
    md, csv = report_md(results, id_), report_csv(results)
    if args.check:
        for path, text, label in ((args.report, md, "report"), (args.csv, csv, "csv")):
            if not path:
                continue
            if not os.path.isfile(path):
                raise SystemExit(f"--check: {label} {path} does not exist")
            with open(path, "rb") as f:
                if f.read() != text.encode("utf8"):
                    raise SystemExit(f"--check: {label} {path} is not byte-identical " f"to the regenerated one")
        print("p316_reducer: --check passed (report/csv byte-identical)")
        return 0
    for path, text, label in ((args.report, md, "report"), (args.csv, csv, "csv")):
        if path:
            with open(path, "w", encoding="utf8", newline="\n") as f:
                f.write(text)
            print(f"p316_reducer: wrote {path}")
    if not (args.report or args.csv):
        print(md, end="")
    return 0

# ==================================== selftest ====================================
# Fixture builder + negative controls live in the sibling
# p316_reducer_selftest.py (importlib-loaded from this file's directory, so
# `python3 -I p316_reducer.py --selftest` works: -I never adds the script
# dir to sys.path). The loader injects the reducer symbols the sibling's
# controls need into its module globals after exec_module (the sibling's
# module level never touches them, so call-time resolution sees them).

_SELFTEST_SIBLING = "p316_reducer_selftest.py"
_SELFTEST_EXPORTS = ("MODES", "ARMS", "SCENARIOS", "REPS", "GROUPS_PER_MODE",
                     "SEED", "SCALE", "WILLIAMS", "WILLIAMS2",
                     "THP_ARM_MIN_BYTES", "ACTIVATION_ARMS",
                     "SMAPS_REQUIRED_REP", "SMAPS_REQUIRED_SCENARIOS",
                     "SMAPS_TOP_VMAS_MAX", "_get_driver", "report_md",
                     "report_csv", "reduce_records", "parse_jsonl_gz",
                     "parse_identity", "main")

def selftest():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), _SELFTEST_SIBLING)
    spec = importlib.util.spec_from_file_location("p316_reducer_selftest", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load selftest module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for k in _SELFTEST_EXPORTS:
        setattr(mod, k, globals()[k])
    return mod.selftest()


if __name__ == "__main__":
    sys.exit(main())
