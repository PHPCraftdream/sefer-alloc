#!/usr/bin/env python3
"""P428 symmetric free-order-fold window slot: strict stdlib-only reducer +
selftest + injection/smoke helpers (fail-closed). Task #413 / P428; design
docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md; slot
docs/perf/p428/p428_slot.yml. Stdlib only; run with `python -B -I`. NOTHING
is copied: strict JSON loader (duplicate-key rejection) + counter validation
BY IMPORT from p426_slot_tools; Callgrind parser + window oracle BY IMPORT
from p426_callgrind; tcrit/paired-ratio machinery, the P395 identity helper
and family/percentage printers BY IMPORT from p427_slot_tools. NO measurement
here. Base arms sefer/mi only; `slot_arm`/`rep` are NEW injected root keys
(subcommand `inject`, fed ONLY the single ^{ JSON line of the judge's stdout,
and it FAILS CLOSED if the raw record already carries either key).Two series with separate TRUE CYCLIC rotations (labels[(rep-1+k) % 4]), same
seed per rep across labels AND identical checksum/seed/ops per rep ACROSS
series: f0 = fold OFF (WJ_FREE_ORDER_FOLD=0 explicit, PRIMARY; sefer_off,
sefer_off_control, sefer_on diverted+replayed, mi), f1 = fold ON
(descriptive equivalent-work cost family, labels prefixed f1_). NO empty env
values: `env -u KEY` when absent, `env KEY=0|1` when set.
PREREGISTERED SCHEMA (design 4.1; fail closed): root free_order_fold (EVERY
arm) = SOLE source of the logical-free fields, EXACTLY {mode, free_op_count,
free_order_fingerprint}; F0 mode "off", BOTH null; F1 mode "on",
free_op_count == ops/2, 16-hex fingerprint EQUAL across the rep.
flush_ablation: null for *_mi; else P461 route set MINUS fold fields PLUS
buffer_bytes = (ops/2 + 1024) * 16 when "on", null when "off". `arm` = BASE
arm; free_window_ns positive int; peak_rss BYTES; `faults` aggregate;
phase_deltas + free_interval_counters via the IMPORTED P426 validator; clean
records carry NO diagnostic keys.
WJ route-activation oracles (inherited P427) enforced per arm in
_check_flush_ablation; route diffs per rep PRINTED and REPORTED as
route_changed, feeding UNKNOWN — never a rejection. CORRECTED RSS:
corrected_ON = peak_rss(sefer_on) − buffer_bytes must be POSITIVE (underflow
fails closed BEFORE any ratio); RISK iff max/min(OFF, corrected) > 1.10 AND
|OFF − corrected| > 64 MiB; raw OFF/ON peak_rss DESCRIPTIVE only.
DECISION RULE (F0 ON/mi ONLY, per scenario per host): lower 95% CI bound >
1.10 (valid oracles, unchanged route, corrected RSS not tripped) =>
INSUFFICIENT; CI crosses 1.10 OR F0 route divergence OR corrected-RSS trip
=> UNKNOWN (measurements kept); upper <= 1.10 => HEADROOM ONLY, NOT a
product win. Other families: REPORTED, NO threshold; every percentage WITH
numerator and denominator; explicit units; Ir = instruction count, not time.
Subcommands: `reduce` (validate ONE job's exact record set, print ALL
decision statistics from raw records); `selftest [WORKDIR]` (synthetic REAL-
SHAPE fixtures from the READ-ONLY real judge records
docs/perf/p426/results/growmix/judge_growmix_{sefer,mi}_rep1.json; negative
controls assert the SPECIFIC diagnostic substring of the intended cause);
`inject` (strict duplicate-key-rejecting JSON — NEVER sed, NEVER jq);
`smoke-guard` (real-schema guard of the smoke records; --fold-mode must
match the mi record). Fail-closed: every deviation exits nonzero. One job,
one host per series; never pooled."""

from __future__ import annotations
import argparse
import io
import json
import math
import os
import re
import shutil
import statistics
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PERF, "p426"))
sys.path.insert(0, os.path.join(PERF, "p427"))

from p426_callgrind import (  # noqa: E402
    MARKER_PREFIX,
    Fail,
    check_window,
    parse_callgrind,
)
from p426_slot_tools import (  # noqa: E402
    check_counters,
    load_judge,
    strict_json_loads,
)
from p427_slot_tools import (  # noqa: E402
    FLUSH_KEYS,
    _cg_identity_with_key,
    _fmt_pct,
    _print_family,
    paired_stats,
    tcrit_975,
)

SERIES = ("f0", "f1")  # F0 = fold OFF (PRIMARY), F1 = ON
# Windows pipes default to cp1252; force UTF-8 for tee/redirect.
for _s in (sys.stdout, sys.stderr):  # force UTF-8 (tee/redirect on cp1252 hosts)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

LABEL_BASE = ("sefer_off", "sefer_off_control", "sefer_on", "mi")
CLEAN_ARMS = ("sefer", "mi")
CG_LABELS = ("sefer_off", "sefer_on")       # P427-style, fold OFF
REPS = 20
BOUND = 1.10           # preregistered parity reference (F0 ON/mi only)
RSS_RATIO_RULE = 1.10  # corrected-RSS dual rule, direction-agnostic
RSS_DELTA_MIB = 64.0
CAP_SLACK = 1024       # FLUSH_ABLATE_CAP_SLACK (slow_path_diag.rs:473)
ENTRY_BYTES = 16       # sizeof AblateEntry (flush_ablate.rs:77-81, 64-bit)
OUTLIER_REL = 0.20     # ±20% of family median, reported, never excluded

# P461 route keys MINUS the two logical free fields PLUS P428 buffer_bytes.
FLUSH_ROUTE_KEYS = tuple(
    k for k in FLUSH_KEYS if k not in ("free_op_count", "free_order_fingerprint")
) + ("buffer_bytes",)
FOLD_KEYS = ("mode", "free_op_count", "free_order_fingerprint")
COUNTER_SCOPE = "per_marker_window"
# P428 pre-registration amendment (B1/B2) diagnostic root fields.
SPLIT_KEYS = ("shuffle_ns", "sample_ns", "free_only_ns", "full_window_ns")
SPLIT_TOL_NS = 100_000  # generous marker-boundary/timing-call tolerance
# Callgrind judge records only: every timing call runs under valgrind, so the
# split sum differs from the window by ~0.5 ms there (native F0/F1 records: single-digit
# microseconds). Callgrind is never a time source; a gross mismatch (>1% of the window) still fails.
SPLIT_TOL_CG_REL = 0.01
WIN_FIELDS = ("full_window_ns", "sample_ns", "free_only_ns")
CG_ROTATION = ("sefer_off", "sefer_on")  # 2-position alternating rotation

def series_of(label: str) -> str:
    if label.startswith(("f0_", "f1_")):
        return label[:2]
    return "f0"  # unprefixed P427-style Callgrind judge cells run fold OFF

def base_of(label: str) -> str:
    return label[3:] if label.startswith(("f0_", "f1_")) else label

def _req_int(rec: dict, key: str, path: str, minimum: int = 0):
    v = rec.get(key)
    if isinstance(v, bool) or not isinstance(v, int) or v < minimum: raise Fail(f"{path}: root {key} must be an integer >= {minimum}, got {v!r}")
    return v

def _req_hex_fp(container: dict, key: str, path: str, what: str) -> str:
    v = container.get(key)
    if not isinstance(v, str) or not re.fullmatch(r"0x[0-9a-f]{16}", v): raise Fail(f"{path}: {what}.{key} must be a 0x-prefixed 16-hex-digit string, got {v!r}")
    return v

def _check_hex_fp(v, path: str, what: str) -> str:
    if not isinstance(v, str) or not re.fullmatch(r"0x[0-9a-f]{16}", v): raise Fail(f"{path}: {what} must be a 0x-prefixed 16-hex-digit string, got {v!r}")
    return v

def _check_diag_surface(rec: dict, scenario: str, base: str, path: str,
                        callgrind: bool = False) -> None:
    """P428 pre-registration amendment diagnostic root fields (bench-internals
    targeted records ONLY): window_split {shuffle_ns, sample_ns, free_only_ns,
    full_window_ns} (nonnegative integer ns; shuffle_ns null EXACTLY for
    grow64), replay_ns (nonnegative integer IFF base label sefer_on — armed —
    including Callgrind sefer_on; null otherwise), order_id_digest (format
    0x + 16 lowercase hex). full_window_ns must equal the existing root
    free_window_ns and the split must sum to it within SPLIT_TOL_NS (observed
    difference surfaced by reduce). The order_id_digest EQUALITY oracle lives
    in run_reduce: same-seed label/cross-series equality ONLY — no
    cross-process addresses and NO independent recomputation from the seed
    (growmix order is shuffle-derived)."""
    ws = rec.get("window_split")
    if not isinstance(ws, dict):
        raise Fail(f"{path}: root window_split object missing")
    if set(ws.keys()) != set(SPLIT_KEYS):
        raise Fail(f"{path}: window_split keys must be EXACTLY {sorted(SPLIT_KEYS)}, "
                   f"got missing={sorted(set(SPLIT_KEYS) - set(ws.keys()))} extra={sorted(set(ws.keys()) - set(SPLIT_KEYS))}")
    for k in ("sample_ns", "free_only_ns", "full_window_ns"):
        _req_int(ws, k, f"{path} (window_split)")
    if scenario == "grow64":
        if ws["shuffle_ns"] is not None:
            raise Fail(f"{path}: grow64 window_split.shuffle_ns must be null, got {ws['shuffle_ns']!r}")
    else:
        _req_int(ws, "shuffle_ns", f"{path} (window_split)")
    full = ws["full_window_ns"]
    if full != rec["free_window_ns"]:
        raise Fail(f"{path}: window_split.full_window_ns {full} != root free_window_ns {rec['free_window_ns']}")
    parts = ((0 if ws["shuffle_ns"] is None else ws["shuffle_ns"])
             + ws["sample_ns"] + ws["free_only_ns"])
    diff = parts - full
    tol = max(SPLIT_TOL_NS, int(SPLIT_TOL_CG_REL * full)) if callgrind else SPLIT_TOL_NS
    if abs(diff) > tol:
        raise Fail(f"{path}: window_split sum {parts} ns differs from full_window_ns "
                   f"{full} ns by {diff} ns (observed difference; generous "
                   f"marker-boundary/timing-call tolerance {tol} ns)")
    rec["_split_diff"] = diff  # surfaced by reduce; never serialized back
    if base == "sefer_on":
        _req_int(rec, "replay_ns", path)  # armed label: nonnegative integer
    elif rec.get("replay_ns") is not None:
        raise Fail(f"{path}: root replay_ns must be null unless the base label is "
                   f"sefer_on (armed; replay happens after the timer, outside the "
                   f"decision), got {rec.get('replay_ns')!r}")
    _check_hex_fp(rec.get("order_id_digest"), path, "root order_id_digest")

def _load(path: str, what: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        rec = strict_json_loads(fh.read(), path)
    if not isinstance(rec, dict): raise Fail(f"{path}: {what} is not a JSON object")
    return rec

def _check_class_array(arr: list, path: str, name: str) -> int:
    if not isinstance(arr, list) or not arr: raise Fail(f"{path}: flush_ablation.{name} must be a non-empty array (SMALL_CLASS_COUNT entries)")
    total = 0
    for i, v in enumerate(arr):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise Fail(f"{path}: flush_ablation.{name}[{i}] must be a non-negative integer, got {v!r}")
        total += v
    return total

def _check_fold(rec: dict, series: str, ops: int, path: str) -> dict:
    """Root free_order_fold oracle (SOLE source of the logical-free fields);
    F0 all null; F1 on + free_op_count == ops/2 + valid fingerprint."""
    fold = rec.get("free_order_fold")
    if not isinstance(fold, dict):
        raise Fail(f"{path}: record {rec.get('slot_arm')!r} missing root free_order_fold object")
    if set(fold.keys()) != set(FOLD_KEYS):
        raise Fail(f"{path}: free_order_fold keys must be EXACTLY {sorted(FOLD_KEYS)}, "
                   f"got missing={sorted(set(FOLD_KEYS) - set(fold.keys()))} extra={sorted(set(fold.keys()) - set(FOLD_KEYS))}")
    want = "on" if series == "f1" else "off"
    if fold["mode"] != want:
        raise Fail(f"{path}: free_order_fold.mode {fold['mode']!r} != {want!r} "
                   f"(series {series}; an asymmetric fold mode within a rep fails the rep)")
    if want == "off":
        if fold["free_op_count"] is not None or fold["free_order_fingerprint"] is not None:
            raise Fail(f"{path}: F0 fold must report null values, got {fold!r}")
    else:
        n = fold["free_op_count"]
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            raise Fail(f"{path}: fold ON free_op_count must be a positive integer, got {n!r}")
        if n != ops // 2:
            raise Fail(f"{path}: fold ON free_op_count {n} != root ops/2 = {ops // 2}")
        _req_hex_fp(fold, "free_order_fingerprint", path, "free_order_fold")
    return fold

def _check_flush_ablation(rec: dict, label: str, ops: int, path: str) -> dict | None:
    """P461 route object MINUS the two fold fields PLUS the P428 buffer_bytes
    key, with the P427 route-activation oracles."""
    base = base_of(label)
    fa = rec.get("flush_ablation")
    if base == "mi":
        if fa is not None:
            raise Fail(f"{path}: mi record must carry flush_ablation null, got {fa!r}")
        return None
    if not isinstance(fa, dict): raise Fail(f"{path}: sefer record missing flush_ablation object")
    if set(fa.keys()) != set(FLUSH_ROUTE_KEYS):
        raise Fail(f"{path}: flush_ablation keys must be EXACTLY the P461 route set "
                   f"minus fold fields plus buffer_bytes, got missing={sorted(set(FLUSH_ROUTE_KEYS) - set(fa.keys()))} extra={sorted(set(fa.keys()) - set(FLUSH_ROUTE_KEYS))}")
    want_env = 1 if base == "sefer_on" else 0
    if fa["env_decision"] != want_env:
        raise Fail(f"{path}: flush_ablation.env_decision {fa['env_decision']!r} != {want_env!r} "
                   f"(WJ route-activation oracle for {label})")
    want_mode = "on" if base == "sefer_on" else "off"
    if fa["ablate_mode"] != want_mode: raise Fail(f"{path}: flush_ablation.ablate_mode {fa['ablate_mode']!r} != {want_mode!r}")
    if not isinstance(fa["window_armed"], bool): raise Fail(f"{path}: flush_ablation.window_armed must be a bool")
    if fa["window_armed"] != (want_mode == "on"):
        raise Fail(f"{path}: window_armed {fa['window_armed']!r} must be {want_mode == 'on'}")
    for k in ("diverted_calls", "diverted_blocks", "real_flush_calls",
              "real_flush_blocks", "flush_events", "replayed", "overflow", "replay_failed"):
        _req_int(fa, k, f"{path} (flush_ablation)")
    _req_hex_fp(fa, "flush_event_fingerprint", path, "flush_ablation")
    if fa["counter_scope"] != COUNTER_SCOPE: raise Fail(f"{path}: flush_ablation.counter_scope {fa['counter_scope']!r} != {COUNTER_SCOPE!r}")
    call_sum = _check_class_array(fa["flush_calls_by_class"], path, "flush_calls_by_class")
    block_sum = _check_class_array(fa["flush_blocks_by_class"], path, "flush_blocks_by_class")
    if len(fa["flush_calls_by_class"]) != len(fa["flush_blocks_by_class"]): raise Fail(f"{path}: class arrays differ in length")
    # P428 buffer_bytes; consistency derived from ROOT ops (ops/2 frees + slack).
    bb = fa["buffer_bytes"]
    if want_mode == "on":
        want_bb = (ops // 2 + CAP_SLACK) * ENTRY_BYTES
        if isinstance(bb, bool) or not isinstance(bb, int) or bb <= 0:
            raise Fail(f"{path}: ON flush_ablation.buffer_bytes must be a positive "
                       f"integer (arm-time buffer bytes), got {bb!r}")
        if bb != want_bb:
            raise Fail(f"{path}: buffer_bytes {bb} != (ops/2 + {CAP_SLACK}) * {ENTRY_BYTES} = {want_bb}")
    elif bb is not None:
        raise Fail(f"{path}: OFF flush_ablation.buffer_bytes must be null (no window "
                   f"armed), got {bb!r}")
    # ON/OFF route-activation + equivalence oracles (inherited P427).
    if want_mode == "on":
        if fa["diverted_calls"] <= 0:
            raise Fail(f"{path}: ON activation oracle: diverted_calls must be > 0")
        if fa["real_flush_calls"] != 0:
            raise Fail(f"{path}: ON equivalence oracle: real_flush_calls must be 0")
        canon = (rec.get("free_interval_counters") or {}).get("flush_lookup", {}) or {}
        if canon.get("flush_canonical_calls") != 0:
            raise Fail(f"{path}: ON oracle: within-window flush_lookup.flush_canonical_calls must be 0")
        if fa["overflow"] != 0 or fa["replay_failed"] != 0:
            raise Fail(f"{path}: ON oracle: overflow/replay_failed must be 0")
        if fa["replayed"] != fa["diverted_blocks"]:
            raise Fail(f"{path}: replayed {fa['replayed']} != diverted_blocks {fa['diverted_blocks']}")
        if call_sum != fa["diverted_calls"] or block_sum != fa["diverted_blocks"]:
            raise Fail(f"{path}: ON class sums ({call_sum}/{block_sum}) != ({fa['diverted_calls']}/{fa['diverted_blocks']})")
    else:
        if fa["real_flush_calls"] <= 0:
            raise Fail(f"{path}: OFF activation oracle: real_flush_calls must be > 0")
        if fa["diverted_calls"] != 0 or fa["replayed"] != 0:
            raise Fail(f"{path}: OFF oracle: diverted_calls/replayed must be 0")
        if fa["overflow"] != 0 or fa["replay_failed"] != 0:
            raise Fail(f"{path}: OFF oracle: overflow/replay_failed must be 0")
        if call_sum != fa["real_flush_calls"] or block_sum != fa["real_flush_blocks"]:
            raise Fail(f"{path}: OFF class sums ({call_sum}/{block_sum}) != ({fa['real_flush_calls']}/{fa['real_flush_blocks']})")
    return fa

def load_win_record(path: str, scenario: str, label: str, rep: int,
                    scale: float = 1.0,
                    callgrind: bool = False) -> tuple[dict, dict | None, dict, int]:
    series = series_of(label)
    rec = _load(path, "diagnostic window record")
    for key, want in (("slot_arm", label),
                      ("arm", "mi" if base_of(label) == "mi" else "sefer"),
                      ("scenario", scenario), ("rep", rep)):
        if rec.get(key) != want:
            raise Fail(f"{path}: {key} mismatch: {rec.get(key)!r} != {want!r}")
    if rec.get("scale") is None or float(rec.get("scale")) != scale: raise Fail(f"{path}: scale mismatch/missing (want {scale})")
    pd = rec.get("phase_deltas")
    if not isinstance(pd, dict) or pd.get("scenario") != scenario:
        raise Fail(f"{path}: diagnostic record must carry a phase_deltas object for "
                   f"scenario {scenario!r}")
    seed = rec.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int): raise Fail(f"{path}: root seed must be an integer")
    wns = rec.get("free_window_ns")
    if isinstance(wns, bool) or not isinstance(wns, int) or wns <= 0:
        raise Fail(f"{path}: root free_window_ns must be a positive INTEGER "
                   "(marker-body-only duration)")
    _req_int(rec, "peak_rss", path, minimum=1)   # BYTES (real judge field)
    _req_int(rec, "faults", path)                # aggregate; no root minflt/majflt
    if rec.get("checksum") is None: raise Fail(f"{path}: checksum missing")
    ops = _req_int(rec, "ops", path, minimum=1)
    fa = _check_flush_ablation(rec, label, ops, path)
    fold = _check_fold(rec, series, ops, path)
    _check_diag_surface(rec, scenario, base_of(label), path, callgrind=callgrind)
    counters = rec.get("free_interval_counters")
    if not isinstance(counters, dict): raise Fail(f"{path}: missing free_interval_counters object")
    check_counters(rec, counters,
                   "mi" if base_of(label) == "mi" else "sefer", scenario, path)
    return rec, fa, fold, seed

def load_clean_record(path: str, scenario: str, arm: str, rep: int) -> tuple[dict, int]:
    rec = _load(path, "clean full-scenario record")
    for key, want in (("slot_arm", arm), ("scenario", scenario),
                      ("arm", arm), ("rep", rep)):
        if rec.get(key) != want:
            raise Fail(f"{path}: {key} mismatch: {rec.get(key)!r} != {want!r}")
    if rec.get("scale") is None or float(rec.get("scale")) != 1.0: raise Fail(f"{path}: clean record must carry scale 1")
    for key in ("phase_deltas", "flush_ablation", "free_order_fold",
                "free_window_ns", "window_split", "replay_ns",
                "order_id_digest"):
        if key in rec:
            raise Fail(f"{path}: CLEAN full-scenario record must NOT carry {key}")
    ns = rec.get("ns_per_op")
    if not isinstance(ns, (int, float)) or isinstance(ns, bool) or ns <= 0: raise Fail(f"{path}: ns_per_op missing/invalid")
    _req_int(rec, "peak_rss", path, minimum=1)
    _req_int(rec, "faults", path)
    if rec.get("checksum") is None: raise Fail(f"{path}: checksum missing")
    _req_int(rec, "ops", path, minimum=1)
    seed = rec.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int): raise Fail(f"{path}: root seed must be an integer")
    return rec, seed

def _expect_exact_set(outdir: str, names: list[str], group: str) -> None:
    present = set(os.listdir(outdir))
    missing = [n for n in names if n not in present]
    if missing: raise Fail(f"{outdir}: {group} missing records: {missing[:8]}...")
    prefixes = tuple(n.split("_rep")[0] for n in names)
    extras = sorted(p for p in present if p.startswith(prefixes) and p not in set(names))
    if extras: raise Fail(f"{outdir}: {group} has EXTRA records: {extras[:8]}...")

def _read_rotation(outdir: str, fname: str, series: str) -> dict[str, list[str]]:
    """Rotation JOURNAL: the log records EVERY actual invocation order, one
    COMPLETE sequence per rep: `rep label1 label2 label3 label4`. Filenames are
    NOT proof of order — this journal is. Fail closed on duplicate rep lines,
    missing reps, wrong arity, or a non-exact cyclic sequence
    labels[(rep - 1 + k) % 4] (an old leader-only 2-token record fails)."""
    seq: dict[str, list[str]] = {}
    with open(os.path.join(outdir, fname), encoding="utf-8") as fh:
        for raw in fh:
            parts = raw.split()
            if not parts:
                continue
            if len(parts) != 5:
                raise Fail(f"{outdir}: {fname} line {raw.strip()!r} must have EXACTLY "
                           f"5 tokens `rep label1 label2 label3 label4` (got {len(parts)}; "
                           f"an old leader-only record is NOT a valid order journal)")
            rep = parts[0]
            if rep in seq:
                raise Fail(f"{outdir}: {fname} duplicate rep line for rep {rep}")
            seq[rep] = parts[1:]
    want_reps = {str(r) for r in range(1, REPS + 1)}
    missing = sorted(want_reps - set(seq), key=int)
    if missing:
        raise Fail(f"{outdir}: {fname} missing reps (incomplete rotation journal): {missing[:8]}")
    extra = sorted(set(seq) - want_reps, key=int)
    if extra:
        raise Fail(f"{outdir}: {fname} unexpected reps: {extra[:8]}")
    for r in range(1, REPS + 1):
        want = [f"{series}_{LABEL_BASE[(r - 1 + k) % 4]}" for k in range(4)]
        if seq[str(r)] != want:
            raise Fail(f"{outdir}: {fname} rep{r} order {seq[str(r)]} != exact expected "
                       f"cyclic sequence {want} (labels[(rep - 1 + k) % 4])")
    return seq

def _read_cg_rotation(outdir: str, fname: str = "callgrind_order.txt") -> dict[str, list[str]]:
    """Callgrind invocation journal: one `rep label1 label2` line per rep,
    EXACT expected 2-position alternating rotation
    (labels[(rep - 1 + k) % 2]); rejects duplicate/missing/incomplete records
    and old leader-only or malformed lines."""
    seq: dict[str, list[str]] = {}
    with open(os.path.join(outdir, fname), encoding="utf-8") as fh:
        for raw in fh:
            parts = raw.split()
            if not parts:
                continue
            if len(parts) != 3:
                raise Fail(f"{outdir}: {fname} line {raw.strip()!r} must have EXACTLY "
                           f"3 tokens `rep label1 label2` (got {len(parts)}; a "
                           f"leader-only record is NOT a valid order journal)")
            rep = parts[0]
            if rep in seq:
                raise Fail(f"{outdir}: {fname} duplicate rep line for rep {rep}")
            seq[rep] = parts[1:]
    want_reps = {"1", "2"}
    missing = sorted(want_reps - set(seq))
    if missing:
        raise Fail(f"{outdir}: {fname} missing reps (incomplete journal): {missing}")
    extra = sorted(set(seq) - want_reps)
    if extra:
        raise Fail(f"{outdir}: {fname} unexpected reps: {extra}")
    for r in (1, 2):
        want = [CG_ROTATION[(r - 1 + k) % 2] for k in range(2)]
        if seq[str(r)] != want:
            raise Fail(f"{outdir}: {fname} rep{r} order {seq[str(r)]} != exact expected "
                       f"alternating sequence {want}")
    return seq

def _route_diffs(off: dict, on: dict) -> list[str]:
    diffs: list[str] = []
    if off["flush_events"] != on["flush_events"]:
        diffs.append(f"flush_events {off['flush_events']} != {on['flush_events']}")
    if off["flush_event_fingerprint"] != on["flush_event_fingerprint"]:
        diffs.append("flush_event_fingerprint "
                     f"{off['flush_event_fingerprint']} != {on['flush_event_fingerprint']}")
    for name in ("flush_calls_by_class", "flush_blocks_by_class"):
        o, n = off[name], on[name]
        if len(o) != len(n):
            diffs.append(f"{name}: lengths differ ({len(o)} vs {len(n)})")
        pair = [f"class{i}: OFF {a} vs ON {b}" for i, (a, b) in enumerate(zip(o, n)) if a != b]
        if pair:
            diffs.append(f"{name}: " + "; ".join(pair))
    return diffs

def _family_report(label: str, nums: list, dens: list, note: str) -> dict:
    # One family: paired log-t CI + outlier report (median with/without
    # outliers; NO observation excluded from the statistics).
    st = paired_stats(list(nums), list(dens), label)
    _print_family(st, note)
    ratios = st["ratios"]
    med = statistics.median(ratios)
    out_idx = [i for i, r in enumerate(ratios)
               if med > 0 and abs(r / med - 1.0) > OUTLIER_REL]
    kept = [r for i, r in enumerate(ratios) if i not in set(out_idx)]
    med_wo = statistics.median(kept) if kept else med
    print(f"  outliers (>±20% of family median; REPORTED, never excluded from "
          f"the statistics): {len(out_idx)}/{len(ratios)}")
    for i in out_idx:
        num, den = ratios[i] - med, med  # actual numerator / denominator
        print(f"    rep{i + 1}: ratio {ratios[i]:.6f}; deviation = "
              f"{_fmt_pct(num, den, '(ratio − median) / median')}")
    print(f"  family median WITH outliers = {med:.6f}; median WITHOUT outliers "
          f"(descriptive only) = {med_wo:.6f}")
    return st

def run_reduce(scenario: str, outdir: str) -> dict:
    marker = f"{MARKER_PREFIX}{scenario}_interval"
    win_names = [f"rec_win_{scenario}_{s}_{b}_rep{r}.json"
                 for s in SERIES for r in range(1, REPS + 1) for b in LABEL_BASE]
    clean_names = [f"rec_clean_{scenario}_{a}_rep{r}.json"
                   for r in range(1, REPS + 1) for a in CLEAN_ARMS]
    cg_names = [f"callgrind_{scenario}_{lab}_rep{r}.out"
                for r in (1, 2) for lab in CG_LABELS]
    judge_names = [f"judge_{scenario}_{lab}_rep{r}.json"
                   for r in (1, 2) for lab in CG_LABELS]
    _expect_exact_set(outdir, win_names, "diagnostic window series (F0+F1)")
    _expect_exact_set(outdir, clean_names, "clean full-scenario series")
    _expect_exact_set(outdir, cg_names, "Callgrind OFF/ON outputs")
    _expect_exact_set(outdir, judge_names, "Callgrind judge JSON cells")
    for req in ("machine.txt", "bin.sha256", "f0_win_order.txt",
                "f1_win_order.txt", "callgrind_order.txt", "diag_order.txt"):
        if not os.path.isfile(os.path.join(outdir, req)):
            raise Fail(f"{outdir}: required provenance file {req} missing")
    with open(os.path.join(outdir, "bin.sha256"), encoding="utf-8") as fh:
        sha_lines = [l.strip() for l in fh if l.strip()]
    if len(sha_lines) < 2 or any(len(l.split()) != 2 or len(l.split()[0]) != 64
                                 for l in sha_lines):
        raise Fail(f"{outdir}: bin.sha256 must carry >=2 '<64-hex> <path>' lines")
    with open(os.path.join(outdir, "machine.txt"), encoding="utf-8") as fh:
        machine = fh.read().strip()
    if not machine: raise Fail(f"{outdir}: machine.txt is empty (host identity REQUIRED)")
    with open(os.path.join(outdir, "diag_order.txt"), encoding="utf-8") as fh:
        if not fh.read().strip():
            raise Fail(f"{outdir}: diag_order.txt is empty")
    leaders = {s: _read_rotation(outdir, f"{s}_win_order.txt", s) for s in SERIES}
    cg_order = _read_cg_rotation(outdir)

    # ---- diagnostic window series (both series, labels f0_*/f1_*) ----
    win: dict = {s: {b: {} for b in LABEL_BASE} for s in SERIES}
    fas: dict = {s: {b: {} for b in LABEL_BASE} for s in SERIES}
    route_changed: dict = {}
    for s in SERIES:
        for rep in range(1, REPS + 1):
            cks, seeds, ops_set, fold_set = set(), set(), set(), set()
            digests: set = set()
            split_diffs: list = []
            for b in LABEL_BASE:
                label = f"{s}_{b}"
                path = os.path.join(outdir, f"rec_win_{scenario}_{label}_rep{rep}.json")
                rec, fa, fold, seed = load_win_record(path, scenario, label, rep)
                win[s][b][rep], fas[s][b][rep] = rec, fa
                cks.add(str(rec["checksum"]))
                seeds.add(seed)
                ops_set.add(rec["ops"])
                fold_set.add(json.dumps(fold, sort_keys=True))
                digests.add(rec["order_id_digest"])
                split_diffs.append(abs(rec["_split_diff"]))
            for name, vals in (("checksum", cks), ("seed", seeds),
                               ("root ops", ops_set), ("free_order_fold", fold_set),
                               ("order_id_digest (same-seed label equality; no "
                                "cross-process addresses; no recomputation from "
                                "seed for growmix)", digests)):
                if len(vals) != 1:
                    raise Fail(f"{scenario} {s} rep{rep}: {name} mismatch across the "
                               f"4 labels (asymmetric fold mode/value within a rep is "
                               f"fail closed): {sorted(vals)}")
            off, on = fas[s]["sefer_off"][rep], fas[s]["sefer_on"][rep]
            route_changed[(s, rep)] = _route_diffs(off, on)
    # CROSS-SERIES identity: a rep carries the SAME seed/checksum/ops in F0
    # and F1.
    for rep in range(1, REPS + 1):
        for key in ("checksum", "seed", "ops"):
            a = win["f0"]["sefer_off"][rep][key]
            b = win["f1"]["sefer_off"][rep][key]
            if a != b:
                raise Fail(f"{scenario} rep{rep}: cross-series {key} mismatch "
                           f"(F0 {a!r} != F1 {b!r})")
        # order_id_digest cross-series equality: ALL same-seed observations
        # (all 8 labels of the rep across F0/F1) must agree.
        d0 = win["f0"]["sefer_off"][rep]["order_id_digest"]
        d1 = win["f1"]["sefer_off"][rep]["order_id_digest"]
        if d0 != d1:
            raise Fail(f"{scenario} rep{rep}: cross-series order_id_digest mismatch "
                       f"(F0 {d0!r} != F1 {d1!r}; all same-seed observations must agree)")

    # ---- clean full-scenario series ----
    clean: dict = {a: {} for a in CLEAN_ARMS}
    for rep in range(1, REPS + 1):
        cks, seeds, ops_set = set(), set(), set()
        for arm in CLEAN_ARMS:
            path = os.path.join(outdir, f"rec_clean_{scenario}_{arm}_rep{rep}.json")
            clean[arm][rep], seed = load_clean_record(path, scenario, arm, rep)
            cks.add(str(clean[arm][rep]["checksum"]))
            seeds.add(seed)
            ops_set.add(clean[arm][rep]["ops"])
        if len(cks) != 1 or len(seeds) != 1 or len(ops_set) != 1:
            raise Fail(f"{scenario} clean rep{rep}: checksum/seed/ops mismatch inside the sefer/mi pair")

    # ---- families (ALL reported; NO threshold except the F0 ON/mi decision) ----
    # PRIMARY DECISION FAMILY (pre-registration amendment, before any P428
    # data): F0 ON/mi now consumes free_only_ns (window_split) instead of
    # free_window_ns. Thresholds/CI/decision logic are UNCHANGED. The remaining
    # window families stay on the existing full-window free_window_ns.
    rng, fam = range(1, REPS + 1), {}
    for s in SERIES:
        for label, nb, db in (("ON/mi", "sefer_on", "mi"),
                              ("OFF/mi", "sefer_off", "mi"),
                              ("OFF_control/OFF", "sefer_off_control", "sefer_off"),
                              ("ON/OFF", "sefer_on", "sefer_off")):
            fld = "free_only_ns" if (s == "f0" and label == "ON/mi") else "free_window_ns"
            fam[f"{s} {label}"] = paired_stats(
                [win[s][nb][r]["window_split"][fld] if fld == "free_only_ns"
                 else win[s][nb][r][fld] for r in rng],
                [win[s][db][r]["window_split"][fld] if fld == "free_only_ns"
                 else win[s][db][r][fld] for r in rng], f"{s} {label}")
    # Descriptive amendment families: full_window_ns / sample_ns / free_only_ns
    # across the existing label pairs; shuffle_ns only for growmix (null for
    # grow64). NO thresholds.
    for s in SERIES:
        for label, nb, db in (("ON/mi", "sefer_on", "mi"),
                              ("OFF/mi", "sefer_off", "mi"),
                              ("OFF_control/OFF", "sefer_off_control", "sefer_off"),
                              ("ON/OFF", "sefer_on", "sefer_off")):
            for fld in WIN_FIELDS:
                fam[f"{s} {fld} {label}"] = paired_stats(
                    [win[s][nb][r]["window_split"][fld] for r in rng],
                    [win[s][db][r]["window_split"][fld] for r in rng],
                    f"{s} {fld} {label}")
            if scenario == "growmix":
                fam[f"{s} shuffle_ns {label}"] = paired_stats(
                    [win[s][nb][r]["window_split"]["shuffle_ns"] for r in rng],
                    [win[s][db][r]["window_split"]["shuffle_ns"] for r in rng],
                    f"{s} shuffle_ns {label}")
    # Replay (replay_ns, armed sefer_on only): descriptive raw values plus a
    # paired F1/F0 sefer_on family. NO threshold.
    fam["F1/F0 replay sefer_on"] = paired_stats(
        [win["f1"]["sefer_on"][r]["replay_ns"] for r in rng],
        [win["f0"]["sefer_on"][r]["replay_ns"] for r in rng],
        "F1/F0 replay sefer_on")
    for b in LABEL_BASE:  # F1/F0 paired equivalent-work cost, same seed per rep
        fam[f"F1/F0 {b}"] = paired_stats(
            [win["f1"][b][r]["free_window_ns"] for r in rng],
            [win["f0"][b][r]["free_window_ns"] for r in rng], f"F1/F0 {b}")
    fam["clean sefer/mi"] = paired_stats(
        [clean["sefer"][r]["ns_per_op"] for r in rng],
        [clean["mi"][r]["ns_per_op"] for r in rng], "clean sefer/mi (full scenario)")

    # ---- Callgrind OFF/ON cells (fold OFF; P426 parser + oracle reused) ----
    cg: dict = {}
    for lab in CG_LABELS:
        cells = []
        for rep in (1, 2):
            clabel = f"{scenario}/{lab}/cg_rep{rep}"
            prof = parse_callgrind(os.path.join(outdir,
                                   f"callgrind_{scenario}_{lab}_rep{rep}.out"))
            mkey = check_window(prof, marker, clabel, allow_synthetic=False)
            jpath = os.path.join(outdir, f"judge_{scenario}_{lab}_rep{rep}.json")
            rec, fa, _fold, _seed = load_win_record(jpath, scenario, lab, rep,
                                                    scale=0.125, callgrind=True)
            _rec2, counters, _ops = load_judge(jpath, scenario, "sefer", rep, "0.125")
            impl_n = _cg_identity_with_key(prof, mkey, counters, clabel)
            cells.append((prof.total_ir, impl_n, fa, rec))
        cg[lab] = cells

    # ---- corrected RSS (P428) + uncorrected descriptive, per series ----
    rss = {}
    for s in SERIES:
        ratios, deltas, dirs, risks = [], [], [], 0
        corrected, raw_on, raw_off = [], [], []
        for rep in rng:
            on_rss = win[s]["sefer_on"][rep]["peak_rss"]
            bb = fas[s]["sefer_on"][rep]["buffer_bytes"]
            corr = on_rss - bb
            # corrected_ON must be POSITIVE: an underflow means a corrupted
            # record — fail closed BEFORE any ratio/division is formed.
            if corr <= 0:
                raise Fail(f"{scenario} {s} rep{rep}: corrected_ON {corr} (rss {on_rss} − buffer {bb}) not positive — underflow")
            off_rss = win[s]["sefer_off"][rep]["peak_rss"]
            ratio = max(off_rss, corr) / min(off_rss, corr)
            delta_mib = abs(off_rss - corr) / 1048576.0
            direction = ("OFF>ON" if off_rss > corr else
                         "ON>OFF" if corr > off_rss else "equal")
            ratios.append(ratio)
            deltas.append(delta_mib)
            dirs.append(direction)
            corrected.append(corr)
            raw_on.append(on_rss)
            raw_off.append(off_rss)
            if ratio > RSS_RATIO_RULE and delta_mib > RSS_DELTA_MIB:
                risks += 1
        rss[s] = {"ratios": ratios, "deltas": deltas, "dirs": dirs, "risks": risks,
                  "corrected_on": corrected, "raw_on": raw_on, "raw_off": raw_off}
    return {"scenario": scenario, "machine": machine, "sha_lines": sha_lines, "rss": rss,
            "leaders": leaders, "cg_order": cg_order, "win": win, "clean": clean, "fam": fam, "cg": cg,
            "route_changed": route_changed,
            "split_max_diff_ns": max(
                rec.get("_split_diff", 0) for s in SERIES for b in LABEL_BASE
                for rec in win[s][b].values()),
            "route_changed_reps": {s: sum(1 for r in rng if route_changed[(s, r)]) for s in SERIES}}

def cmd_reduce(args) -> int:
    res = run_reduce(args.scenario, args.out_dir)
    print(f"P428 symmetric-window reduce — scenario {res['scenario']} (ONE job, ONE host, never pooled; ALL numbers computed from the raw records in {args.out_dir}; no analysis table exists; MEASUREMENT-ONLY diagnostic)")
    print(f"host identity (machine.txt):\n{res['machine']}")
    print("binary SHA-256 (clean + diagnostic):")
    for l in res["sha_lines"]:
        print(f"  {l}")
    for s in SERIES:
        print(f"{s} rotation journal ({s}_win_order.txt, EVERY actual invocation "
              f"order, one complete sequence per rep): "
              + str({r: " ".join(res["leaders"][s][r]) for r in sorted(res["leaders"][s], key=int)}))
    print(f"callgrind rotation journal (callgrind_order.txt, exact 2-position "
          f"alternating rotation): "
          + str({r: " ".join(res["cg_order"][r]) for r in sorted(res["cg_order"])}))
    print("workload equality (verified, fail closed): checksum, seed and ops equal across the 4 labels of every rep in BOTH series AND identical across F0/F1 for every rep; F1 free_order_fold equal across labels (root fold is the sole source of free_op_count/fingerprint); order_id_digest format-valid and EQUAL across all four labels of every rep in F0 and F1 AND across F0/F1 same rep/seed (same-seed label/cross-series equality ONLY — no cross-process addresses, no independent recomputation from seed for growmix); route fields compared per rep and REPORTED, never rejected; clean pairs agree on checksum, seed AND ops")
    print(f"window_split sum-vs-full check: max observed |sum − full_window_ns| across all "
          f"{len(SERIES) * len(LABEL_BASE) * REPS} diagnostic records = "
          f"{res['split_max_diff_ns']} ns (generous marker-boundary/timing-call "
          f"tolerance {SPLIT_TOL_NS} ns; larger differences fail closed)")
    print("replay_ns (armed sefer_on records only; taken after the timer, outside "
          "the decision): raw per-rep values f0 = "
          + str([res["win"]["f0"]["sefer_on"][r]["replay_ns"] for r in range(1, REPS + 1)])
          + "; f1 = "
          + str([res["win"]["f1"]["sefer_on"][r]["replay_ns"] for r in range(1, REPS + 1)]))
    print("\n=== detailed OFF/ON route differences (per rep; REPORTED, never rejected; feeds UNKNOWN) ===")
    for s in SERIES:
        for rep in range(1, REPS + 1):
            diffs = res["route_changed"][(s, rep)]
            detail = "; ".join(diffs) if diffs else "route identical (all compared route fields equal)"
            print(f"  {s} rep{rep}: {detail}")

    rss_bad = res["rss"]["f0"]["risks"] > 0
    route_bad = res["route_changed_reps"]["f0"] > 0
    why = (f"F0 corrected RSS: {res['rss']['f0']['risks']}/{REPS} reps trip the dual "
           f"rule; F0 route: {res['route_changed_reps']['f0']}/{REPS} reps diverge")
    print("\n=== ALL families (paired log-t CI; every family REPORTED with outlier repeats and the median with/without outliers; NO observation ever excluded; NO threshold except the F0 ON/mi decision) ===")
    fam_keys = ([f"{s} ON/mi" for s in SERIES]
                + [f"{s} OFF/mi" for s in SERIES]
                + [f"{s} OFF_control/OFF" for s in SERIES]
                + [f"{s} ON/OFF" for s in SERIES]
                + [f"F1/F0 {b}" for b in LABEL_BASE]
                + [f"{s} {fld} {label}" for s in SERIES for fld in WIN_FIELDS
                   for label in ("ON/mi", "OFF/mi", "OFF_control/OFF", "ON/OFF")]
                + ([f"{s} shuffle_ns {label}" for s in SERIES
                    for label in ("ON/mi", "OFF/mi", "OFF_control/OFF", "ON/OFF")]
                   if res["scenario"] == "growmix" else [])
                + ["F1/F0 replay sefer_on"])
    for key in fam_keys:
        note = {"f0 ON/mi": "sefer_on / mi window free_only_ns (PRIMARY — "
                            "pre-registration amendment: the decision consumes "
                            "free_only_ns, thresholds/CI/decision logic unchanged)",
                "f0 OFF/mi": "sefer_off / mi window ns (real route vs mi; no threshold)",
                "f0 OFF_control/OFF": "repeatability control, CI SHOULD cover 1.0",
                "f0 ON/OFF": "diverted vs real route, fold OFF (no threshold)",
                "F1/F0 replay sefer_on": "F1/F0 paired replay_ns, armed sefer_on only (no threshold)",
                }.get(key)
        if note is None:
            if key.startswith(("f0 full_window_ns", "f1 full_window_ns")):
                note = "descriptive full-window family (amendment; no threshold)"
            elif key.startswith(("f0 free_only_ns", "f1 free_only_ns")):
                note = "descriptive free-only family (amendment; no threshold)"
            elif key.startswith(("f0 sample_ns", "f1 sample_ns")):
                note = "descriptive smaps-sample family (amendment; no threshold)"
            elif key.endswith("shuffle_ns ON/mi") or "shuffle_ns" in key:
                note = "descriptive growmix shuffle family (amendment; null for grow64; no threshold)"
            else:
                note = "F1 fold-on family / F1/F0 equivalent-work cost, same seed per rep (no threshold)"
        st = _family_report(key, res["fam"][key]["nums"], res["fam"][key]["dens"], note)
        if key.endswith("ON/OFF"):
            # flush-share family: the paired ratio AND the percentage
            # difference (OFF − ON)/OFF per rep, with the ACTUAL numerator
            # (OFF − ON) and denominator (OFF) printed every time.
            for i, (n, d) in enumerate(zip(res["fam"][key]["nums"], res["fam"][key]["dens"]), 1):
                print(f"    rep{i} flush-share: ON {n:.6g} ns / OFF {d:.6g} ns -> {_fmt_pct(d - n, d, '(OFF − ON) / OFF')}")
        if key == "f0 ON/mi":
            _print_decision_p428(st, rss_bad or route_bad, why)
        elif key == "f0 OFF/mi":
            print("  OFF/mi: REPORTED ratio only — NO threshold, NO preregistered verdict (the rule is F0 ON/mi only)")
        elif key == "f0 OFF_control/OFF":
            cov = st["ci_lo"] <= 1.0 <= st["ci_hi"]
            print(f"  OFF_control/OFF CI covers 1.0: {cov} (if false, OFF-vs-OFF repeatability is poor — a VALIDITY risk)")

    print("\n=== Callgrind OFF/ON (diag build, scale 0.125, fold OFF; Ir = instruction count, NEVER time; P426 window oracle PASSED per cell; P395 §5.1.1 identity checked; INFORMATIONAL only) ===")
    cg_pairs = []
    for rep in (1, 2):
        off_ir = res["cg"]["sefer_off"][rep - 1][0]
        on_ir = res["cg"]["sefer_on"][rep - 1][0]
        cg_pairs.append(off_ir / on_ir)
        print(f"  cg rep{rep}: OFF {off_ir} Ir / ON {on_ir} Ir = {off_ir / on_ir:.6f} (UNITLESS Ir/Ir; NOT time)")
    print(f"  median OFF/ON window-Ir ratio = {statistics.median(cg_pairs):.6f} (2 deterministic-capable reps; INFORMATIONAL only)")

    _family_report("clean sefer/mi", res["fam"]["clean sefer/mi"]["nums"],
                   res["fam"]["clean sefer/mi"]["dens"],
                   "clean sefer / mi full-scenario ns_per_op (CLEAN production binary; judged SEPARATELY by the owner — NO threshold here)")

    for s in SERIES:
        kind = "decision-relevant (corrected)" if s == "f0" else "descriptive"
        print(f"\n=== {s.upper()} corrected RSS ({kind}; corrected_ON = raw ON peak_rss bytes − flush_ablation.buffer_bytes bytes, must be POSITIVE (underflow fails closed); RISK iff max(OFF, corrected)/min(OFF, corrected) > 1.10 AND |OFF − corrected| > 64 MiB; direction-agnostic; RISK feeds UNKNOWN, never a closure) ===")
        rr = res["rss"][s]
        for rep in range(1, REPS + 1):
            off_rss, on_rss = rr["raw_off"][rep - 1], rr["raw_on"][rep - 1]
            corr = rr["corrected_on"][rep - 1]
            bb = on_rss - corr
            flag = "RISK" if (rr["ratios"][rep - 1] > RSS_RATIO_RULE
                              and rr["deltas"][rep - 1] > RSS_DELTA_MIB) else "ok"
            raw_ratio = max(off_rss, on_rss) / min(off_rss, on_rss)
            raw_delta_mib = abs(off_rss - on_rss) / 1048576.0
            print(f"  rep{rep}: OFF {off_rss} bytes, raw ON {on_rss} bytes, buffer_bytes {bb} bytes, corrected ON {corr} bytes; corrected max/min ratio = {rr['ratios'][rep - 1]:.6f} (numerator {max(off_rss, corr)} bytes, denominator {min(off_rss, corr)} bytes); corrected |OFF−ON| = {rr['deltas'][rep - 1]:.1f} MiB -> {flag}; UNcorrected RAW (descriptive only): max/min ratio = {raw_ratio:.6f} (numerator {max(off_rss, on_rss)} bytes, denominator {min(off_rss, on_rss)} bytes), raw |OFF−ON| = {raw_delta_mib:.1f} MiB, raw rule halves: ratio > 1.10 = {raw_ratio > RSS_RATIO_RULE}, |delta| > 64 MiB = {raw_delta_mib > RSS_DELTA_MIB} (both descriptive; NEITHER raw half feeds the decision)")
        print(f"  {s}: reps tripping BOTH corrected-rule halves = {rr['risks']}/{REPS}")
        print("  UNCORRECTED comparison is descriptive ONLY (the ON arm legitimately holds the arm-time buffer during the window); the decision uses the CORRECTED numbers (F0 only)")

    print("\n=== fault accounting (explicit units and scopes) ===")
    for s in SERIES:
        for b in LABEL_BASE:
            tot_f = sum(res["win"][s][b][r]["faults"] for r in range(1, REPS + 1))
            print(f"  {s}_{b}: total root faults = {tot_f} ({REPS} reps; aggregate process-wide counter, never compared to phase deltas)")
    held = sum(res["win"]["f0"]["sefer_on"][r]["flush_ablation"]["diverted_blocks"]
               for r in range(1, REPS + 1))
    print(f"  f0_sefer_on total diverted_blocks = {held} (raw sum; all replayed post-window)")

    print("\nDECISION SCOPE: the preregistered rule is evaluated ONLY on the F0 (fold OFF) ON/mi family, THIS host and scenario: UNKNOWN if the CI crosses 1.10 or the F0 route changed or the F0 corrected RSS tripped; lower bound > 1.10 with valid oracles and unchanged route/corrected RSS => INSUFFICIENT; upper bound <= 1.10 => HEADROOM ONLY, NOT a product win (diverted blocks are returned). F0 ON/OFF, F1 families, the four F1/F0 paired cost families, F0 OFF/mi, F0 OFF_control/OFF, clean sefer/mi and Callgrind cells carry NO threshold. The clean sefer/mi comparison is judged SEPARATELY by the owner. MEASUREMENT-ONLY: nothing here is a product claim; OFF/ON are a diagnostic ablation, not a shipping mode.")
    return 0

def _print_decision_p428(st: dict, materially_changed: bool, why: str) -> None:
    lo, hi = st["ci_lo"], st["ci_hi"]
    print(f"  preregistered rule vs parity reference {BOUND} (F0 ON/mi ONLY; valid oracles are fail-closed — reaching this line means they held):")
    print("  " + _fmt_pct(lo - BOUND, BOUND,
                          "lower bound minus reference, relative to reference"))
    print("  " + _fmt_pct(hi - BOUND, BOUND,
                          "upper bound minus reference, relative to reference"))
    if materially_changed:
        verdict = f"UNKNOWN: route changed or corrected RSS tripped ({why}); the measurements are kept, not discarded"
    elif lo > BOUND:
        verdict = (f"INSUFFICIENT: with valid oracles, unchanged route and non-tripped corrected RSS, whole flush removal does not reach window parity (lower 95% CI bound above {BOUND})")
    elif hi > BOUND:
        verdict = f"UNKNOWN: the 95% CI crosses {BOUND}"
    else:
        verdict = ("HEADROOM ONLY — NOT a product win: the diverted blocks must be (and are) returned after the window")
    print(f"  verdict: {verdict}")

# --- selftest (synthetic REAL-SHAPE fixtures ONLY — no measurements) -------

FIXTURE_DIR = os.path.join(PERF, "p426", "results", "growmix")
BASE_SEFER = os.path.join(FIXTURE_DIR, "judge_growmix_sefer_rep1.json")
BASE_MI = os.path.join(FIXTURE_DIR, "judge_growmix_mi_rep1.json")
SYNTH_CG_TMPL = ("version: 1\ncreator: callgrind-3.22\npid: 428\ncmd: synthetic-p428\npositions: line\nevents: Ir\n"
                 "ob= judge\nfn= main\n10 0\ncfn= callgrind_free_{scenario}_interval\ncalls=1 100\n100 {total}\n"
                 "fn= callgrind_free_{scenario}_interval\n100 {marker_ir}\ncfn= flush_run\ncalls=1 200\n200 {rest_ir}\n"
                 "fn= flush_run\n200 {rest_ir}\nsummary: {total}\ntotals: {total}\n")
def _digest_for(seed: int) -> str:
    # Deterministic stand-in for the judge's real 4-byte-LE FNV-1a over the
    # stable allocation-ID vector: format-only oracle here (the reducer does
    # NOT recompute growmix digests from the seed).
    return "0x%016x" % ((seed * 2654435761 + 0x9e3779b9) % (1 << 64))

def _fake_record(series_label: str, rep: int, win_ns: int, raw_rss: int,
                 buffer_bytes: int | None, checksum: str = "ck", seed: int = 7,
                 fold: str | None = None, scenario: str = "growmix") -> dict:
    """One fake record from the REAL judge shape: base real fields (ops,
    checksum, peak_rss, faults, phase_deltas, free_interval_counters)
    UNCHANGED; only new keys / scale+rep+seed+slot_arm replaced (strict JSON,
    no sed/jq). Root free_order_fold on every arm; flush_ablation carries the
    route keys + buffer_bytes and NO fold duplication."""
    base_path = BASE_MI if base_of(series_label) == "mi" else BASE_SEFER
    with open(base_path, encoding="utf-8") as fh:
        rec = strict_json_loads(fh.read(), base_path)
    base_arm = base_of(series_label)
    rec.update({"scenario": scenario,
                "arm": "mi" if base_arm == "mi" else "sefer",
                "slot_arm": series_label, "rep": rep, "seed": seed,
                "scale": 1.0, "checksum": checksum,
                "free_window_ns": win_ns, "peak_rss": raw_rss})
    ops, is_f1 = rec["ops"], series_label.startswith("f1")
    # window_split (pre-registration amendment): full_window_ns EXACTLY equals
    # free_window_ns; parts sum to it exactly (diff 0, well within tolerance);
    # shuffle_ns is an integer for growmix (null EXACTLY for grow64); free_only
    # is a constant 88% share so the free_only ratios track the full ones.
    sample_ns = win_ns * 8 // 100
    shuffle_ns = None if scenario == "grow64" else win_ns * 4 // 100
    free_only_ns = win_ns - sample_ns - (0 if shuffle_ns is None else shuffle_ns)
    rec["window_split"] = {"shuffle_ns": shuffle_ns, "sample_ns": sample_ns,
                           "free_only_ns": free_only_ns,
                           "full_window_ns": win_ns}
    # replay_ns: nonnegative integer IFF the base label is armed sefer_on
    # (replay after the timer); null otherwise.
    rec["replay_ns"] = 777 + rep if base_arm == "sefer_on" else None
    rec["order_id_digest"] = _digest_for(seed)
    rec["free_order_fold"] = {"mode": "on" if is_f1 else "off",
                              "free_op_count": ops // 2 if is_f1 else None,
                              "free_order_fingerprint":
                              "0x0011223344556677" if is_f1 else None}
    if base_arm == "mi":
        rec["flush_ablation"] = None
        return rec
    mode = "on" if base_arm == "sefer_on" else "off"
    calls, blocks = 3 + rep, 6 + 2 * rep
    fa = {
        "env_decision": 1 if mode == "on" else 0, "ablate_mode": mode,
        "window_armed": mode == "on",
        "diverted_calls": calls if mode == "on" else 0, "diverted_blocks": blocks if mode == "on" else 0,
        "real_flush_calls": 0 if mode == "on" else calls, "real_flush_blocks": 0 if mode == "on" else blocks,
        "flush_calls_by_class": [2, calls - 2], "flush_blocks_by_class": [4, blocks - 4],
        "flush_event_fingerprint": "0x0102030405060708", "flush_events": 2 * rep,
        "replayed": blocks if mode == "on" else 0, "overflow": 0, "replay_failed": 0,
        "buffer_bytes": (ops // 2 + CAP_SLACK) * ENTRY_BYTES if mode == "on" else None,
        "counter_scope": "per_marker_window",
    }
    if buffer_bytes is not None:
        fa["buffer_bytes"] = buffer_bytes
    if base_arm == "sefer_on" and fold == "route_diff":
        fa["flush_calls_by_class"], fa["flush_blocks_by_class"] = [1, calls - 1], [2, blocks - 2]
        fa["flush_events"], fa["flush_event_fingerprint"] = 2 * rep + 1, "0x1112030405060708"
    rec["flush_ablation"] = fa
    if base_arm == "sefer_on":
        # The real judge fails closed BEFORE any JSON on a nonzero
        # within-window canonical call under diversion: zero window delta.
        rec["free_interval_counters"]["flush_lookup"] = {
            k: 0 for k in rec["free_interval_counters"]["flush_lookup"]}
    if is_f1 and fold == "fp_mismatch" and base_arm == "sefer_off_control":
        rec["free_order_fold"]["free_order_fingerprint"] = "0x00112233445566ff"
    if not is_f1 and fold == "nonnull_f0":
        rec["free_order_fold"]["free_op_count"] = ops // 2
    return rec
def _fake_clean(arm: str, rep: int, ns_per_op: float, checksum: str = "ck",
                seed: int = 7) -> dict:
    return {"scenario": "growmix", "slot_arm": arm, "arm": arm, "rep": rep,
            "seed": seed, "scale": 1.0, "ns_per_op": ns_per_op,
            "peak_rss": 200000000 + rep, "faults": 40000 + rep,
            "checksum": checksum, "ops": 365020}
def _write_fixture(outdir: str, on_rss_offset: int, route_diff: bool,
                   fp_mismatch: bool, nonnull_f0: bool) -> None:
    """Materialize a full P428 fixture tree from REAL-SHAPE fake records."""
    os.makedirs(outdir, exist_ok=True)
    def put(name: str, text: str) -> None:
        with open(os.path.join(outdir, name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def dump(name: str, obj: dict) -> None:
        with open(os.path.join(outdir, name), "w", encoding="utf-8") as fh:
            json.dump(obj, fh)

    put("machine.txt", "scenario: growmix\nhost: synthetic-p428-host\n")
    put("bin.sha256", "".join(f"{i:064x} vj-{n}\n" for i, n in enumerate(("clean", "diag"))))
    for s in SERIES:
        put(f"{s}_win_order.txt",
            "".join(f"{r} " + " ".join(f"{s}_{LABEL_BASE[(r - 1 + k) % 4]}"
                                       for k in range(4)) + "\n"
                    for r in range(1, REPS + 1)))
    put("callgrind_order.txt",
        "1 sefer_off sefer_on\n2 sefer_on sefer_off\n")
    put("diag_order.txt", "1 f0_sefer_off\n2 f0_sefer_on\n(fold 0/1 per series)\n")
    for rep in range(1, REPS + 1):
        cks = f"ck{rep:02d}"
        for s in SERIES:
            for b in LABEL_BASE:
                label = f"{s}_{b}"
                off_rss = 180_000_000
                bb = (365020 // 2 + CAP_SLACK) * ENTRY_BYTES
                # raw ON rss = OFF + buffer_bytes + on_rss_offset so the
                # CORRECTED ON = OFF + on_rss_offset (the buffer cancels).
                raw_on = off_rss + bb + on_rss_offset
                fold = ("fp_mismatch" if fp_mismatch else
                        "nonnull_f0" if nonnull_f0 else
                        "route_diff" if (route_diff and b == "sefer_on") else None)
                dump(f"rec_win_growmix_{label}_rep{rep}.json",
                     _fake_record(label, rep, 10000 * (12 if b == "sefer_on" else 10),
                                  raw_on if b == "sefer_on" else off_rss,
                                  None, cks, fold=fold))
        for arm in CLEAN_ARMS:
            dump(f"rec_clean_growmix_{arm}_rep{rep}.json",
                 _fake_clean(arm, rep, 1.15 if arm == "sefer" else 1.0, cks))
    for rep in (1, 2):
        for lab in CG_LABELS:
            put(f"callgrind_growmix_{lab}_rep{rep}.out",
                SYNTH_CG_TMPL.format(scenario="growmix", marker_ir=600_000,
                                     rest_ir=400_000, total=1_000_000))
            rec = _fake_record(lab, rep, 1, 200_000_000, None, f"ck{rep:02d}")
            rec["scale"] = 0.125
            rec["arm"] = "sefer"  # P427-style Callgrind judge cell: base arm only
            dump(f"judge_growmix_{lab}_rep{rep}.json", rec)
def _expect_fail(outdir: str, what: str, want_sub: str, negs: list[str]) -> None:
    try:
        run_reduce("growmix", outdir)
    except Fail as e:
        if want_sub not in str(e):
            raise Fail(f"negative control {what} WRONG cause: expected {want_sub!r} in {str(e)[:160]!r}")
        negs.append(f"{what}: OK (Fail: {str(e)[:90]}; cause substring matched)")
        return
    raise Fail("negative control DID NOT fail: " + what)
def _tamper(tmp: str, name: str, base_dir: str, fname: str, mut=None, raw=None) -> str:
    d = os.path.join(tmp, name)
    shutil.copytree(base_dir, d)
    p = os.path.join(d, fname)
    if raw is not None:
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(raw)
    else:
        rec = _load(p, "x")
        mut(rec)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
    return d
def run_selftest(workdir: str | None) -> int:
    for p in (BASE_SEFER, BASE_MI):
        if not os.path.isfile(p):
            raise Fail(f"real-shape fixture missing (read-only external input): {p}")
    with open(BASE_SEFER, encoding="utf-8") as fh:
        base = strict_json_loads(fh.read(), BASE_SEFER)
    assert isinstance(base.get("peak_rss"), int) and base["peak_rss"] > 0, "fixture peak_rss must be BYTES"
    assert isinstance(base.get("faults"), int) and isinstance(base.get("phase_deltas"), dict)
    oks: list[str] = ["real-shape base records verified (read-only import from docs/perf/p426/results/growmix): peak_rss BYTES, root faults, phase_deltas, free_interval_counters"]
    for df, want in ((19, 2.093024), (39, 2.022691), (1, 12.70620), (2, 4.30265)):
        assert abs(tcrit_975(df) - want) < 2e-5, df
    oks.append("tcrit anchors: df19=2.093024 df39=2.022691 df1=12.70620 df2=4.30265")

    tmp = workdir or tempfile.mkdtemp(prefix="p428-selftest-")
    os.makedirs(tmp, exist_ok=True)
    try:
        d1 = os.path.join(tmp, "const")
        _write_fixture(d1, on_rss_offset=0, route_diff=False, fp_mismatch=False,
                       nonnull_f0=False)
        st = run_reduce("growmix", d1)
        f = st["fam"]
        assert abs(f["f0 ON/mi"]["geomean"] - 1.2) < 1e-12
        assert abs(f["f0 ON/mi"]["ci_lo"] - 1.2) < 1e-9 and abs(f["f0 ON/mi"]["ci_hi"] - 1.2) < 1e-9
        assert abs(f["f0 OFF/mi"]["geomean"] - 1.0) < 1e-12
        assert abs(f["f0 ON/OFF"]["geomean"] - 1.2) < 1e-12 and abs(f["f1 ON/OFF"]["geomean"] - 1.2) < 1e-12
        assert all(abs(f[f"F1/F0 {b}"]["geomean"] - 1.0) < 1e-12 for b in LABEL_BASE)
        assert abs(f["clean sefer/mi"]["geomean"] - 1.15) < 1e-12
        assert st["rss"]["f0"]["risks"] == 0, "corrected ON == OFF must not trip"
        assert st["rss"]["f0"]["raw_on"][0] > st["rss"]["f0"]["raw_off"][0]
        # amendment families (descriptive; realistic new JSON fields)
        assert abs(f["f0 full_window_ns ON/mi"]["geomean"] - 1.2) < 1e-12
        assert abs(f["f0 free_only_ns ON/mi"]["geomean"] - 1.2) < 1e-12
        assert abs(f["f0 sample_ns ON/mi"]["geomean"] - 1.2) < 1e-12
        assert abs(f["f0 shuffle_ns ON/mi"]["geomean"] - 1.2) < 1e-12
        assert abs(f["F1/F0 replay sefer_on"]["geomean"] - 1.0) < 1e-12
        assert st["split_max_diff_ns"] <= 100  # fixture parts sum EXACTLY
        oks.append(f"constant fixture: F0/F1 ON/mi geomean==CI==1.2; F0/F1 ON/OFF==1.2; all four F1/F0 cost families==1.0; corrected RSS risks 0/{REPS} (buffer_bytes cancels exactly); uncorrected raw ON > OFF descriptively")
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_reduce(argparse.Namespace(scenario="growmix", out_dir=d1))
        out1 = buf.getvalue()
        assert "verdict: INSUFFICIENT" in out1, out1[-500:]
        assert "median WITHOUT outliers" in out1
        assert "(OFF − ON) / OFF" in out1  # flush-share family numerator/denominator
        assert "UNcorrected RAW (descriptive only)" in out1
        assert "raw rule halves: ratio > 1.10" in out1 and "|delta| > 64 MiB" in out1
        assert "numerator" in out1 and "denominator" in out1
        oks.append("constant fixture verdict: INSUFFICIENT (F0 ON/mi point CI above 1.10 with valid oracles, unchanged route, corrected RSS ok); every family printed median with/without outliers with numerator/denominator")

        # positive route-diff fixture (F0): verdict UNKNOWN, reduce succeeds
        d2 = os.path.join(tmp, "routediff")
        _write_fixture(d2, 0, route_diff=True, fp_mismatch=False, nonnull_f0=False)
        st2 = run_reduce("growmix", d2)
        assert st2["route_changed_reps"]["f0"] == REPS
        assert st2["rss"]["f0"]["risks"] == 0
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_reduce(argparse.Namespace(scenario="growmix", out_dir=d2))
        assert "verdict: UNKNOWN" in buf.getvalue()
        oks.append(f"route-diff fixture: all {REPS}/{REPS} F0 reps route_changed; verdict UNKNOWN")

        # positive corrected-RSS-trip fixture: corrected ON = 2x OFF
        d3 = os.path.join(tmp, "rsstrip")
        _write_fixture(d3, on_rss_offset=180_000_000, route_diff=False, fp_mismatch=False, nonnull_f0=False)
        st3 = run_reduce("growmix", d3)
        assert st3["rss"]["f0"]["risks"] == REPS
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_reduce(argparse.Namespace(scenario="growmix", out_dir=d3))
        assert "verdict: UNKNOWN" in buf.getvalue()
        oks.append(f"corrected-RSS fixture: corrected ON = 2x OFF -> {REPS}/{REPS} RISK reps; verdict UNKNOWN")

        # COUNTERFACTUAL (pre-registration amendment): the primary decision
        # family consumes window_split.free_only_ns, NOT free_window_ns.
        # Mutating free_only_ns moves the family; mutating free_window_ns
        # (with full_window_ns kept consistent) does NOT.
        def _cf(name: str, fld: str, factor_num: int, factor_den: int):
            d = os.path.join(tmp, name)
            shutil.copytree(d1, d)
            p = os.path.join(d, "rec_win_growmix_f0_sefer_on_rep5.json")
            rec = _load(p, "x")
            rec["window_split"][fld] = rec["window_split"][fld] * factor_num // factor_den
            if fld == "full_window_ns":
                # keep the schema consistent: full must still equal free_window_ns
                rec["free_window_ns"] = rec["window_split"][fld]
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(rec, fh)
            stcf = run_reduce("growmix", d)
            return stcf["fam"]["f0 ON/mi"]["geomean"]
        g_fo = _cf("cf-free-only", "free_only_ns", 3, 2)
        assert abs(g_fo - 1.2 * 1.5 ** (1 / REPS)) < 1e-9, g_fo
        g_fw = _cf("cf-free-window", "full_window_ns", 3, 2)
        assert abs(g_fw - 1.2) < 1e-9, g_fw
        oks.append("counterfactual: mutating window_split.free_only_ns (x1.5 on one rep) moves the F0 ON/mi primary geomean to 1.2*1.5^(1/20); mutating free_window_ns+full_window_ns the same way leaves it EXACTLY 1.2 — the decision consumes free_only_ns")

        # negative controls (each must Fail with the right cause)
        negs: list[str] = []
        d = os.path.join(tmp, "neg-missing")
        shutil.copytree(d1, d)
        os.remove(os.path.join(d, "rec_win_growmix_f0_sefer_off_rep20.json"))
        _expect_fail(d, "missing record", "missing records", negs)
        cases = [  # NEW P428 oracles first, then P427-class; each targets ONE
            # specific cause (substring-checked)
            ("neg-checksum", "rec_win_growmix_f0_sefer_on_rep5.json", lambda r: r.update(checksum="tampered"), "checksum mismatch"),
            ("neg-seed", "rec_win_growmix_f0_mi_rep5.json", lambda r: r.update(seed=8), "seed mismatch"),
            ("neg-f1fp", "rec_win_growmix_f1_sefer_off_control_rep3.json", lambda r: r["free_order_fold"].update(free_order_fingerprint="0x00112233445566ff"), "free_order_fold"),
            # F0 non-null must trip via the FINGERPRINT (not the op count):
            ("neg-nonnull-f0", "rec_win_growmix_f0_sefer_off_rep2.json", lambda r: r["free_order_fold"].update(free_order_fingerprint="0xdeadbeefdeadbeef"), "F0 fold must report null values"),
            ("neg-mi-fold-missing", "rec_win_growmix_f1_mi_rep1.json", lambda r: r.pop("free_order_fold"), "missing root free_order_fold"),
            ("neg-buffer", "rec_win_growmix_f0_sefer_on_rep3.json", lambda r: r["flush_ablation"].update(buffer_bytes=12345), "buffer_bytes 12345 !="),
            ("neg-asym-mode", "rec_win_growmix_f0_mi_rep4.json", lambda r: r["free_order_fold"].update(mode="on"), "free_order_fold.mode"),
            # Corrected-RSS underflow: buffer stays SIZE-VALID (==
            # (ops/2 + 1024) * 16) but peak_rss sits BELOW it, so the
            # intended POSITIVITY check is the one that fires.
            ("neg-underflow", "rec_win_growmix_f0_sefer_on_rep3.json", lambda r: r.update(peak_rss=(365020 // 2 + CAP_SLACK) * ENTRY_BYTES - 1), "not positive"),
            ("neg-on-real", "rec_win_growmix_f0_sefer_on_rep3.json", lambda r: r["flush_ablation"].update(real_flush_calls=4), "real_flush_calls must be 0"),
            ("neg-off-div", "rec_win_growmix_f0_sefer_off_rep3.json", lambda r: r["flush_ablation"].update(diverted_calls=4), "diverted_calls/replayed must be 0"),
            ("neg-replay", "rec_win_growmix_f0_sefer_on_rep2.json", lambda r: r["flush_ablation"].update(replayed=999), "replayed 999 != diverted_blocks"),
            ("neg-clsum", "rec_win_growmix_f0_sefer_off_rep2.json", lambda r: r["flush_ablation"]["flush_calls_by_class"].__setitem__(0, 99), "OFF class sums"),
            ("neg-fpfmt", "rec_win_growmix_f1_sefer_on_rep2.json", lambda r: r["free_order_fold"].update(free_order_fingerprint="not-hex"), "0x-prefixed 16-hex"),
            ("neg-fa-oldfold", "rec_win_growmix_f0_sefer_off_rep1.json", lambda r: r["flush_ablation"].update(free_op_count=7), "flush_ablation keys must be EXACTLY"),
            ("neg-scope", "rec_win_growmix_f0_sefer_on_rep6.json", lambda r: r["flush_ablation"].update(counter_scope="whole_run"), "counter_scope"),
            ("neg-mifa", "rec_win_growmix_f0_mi_rep1.json", lambda r: r.update(flush_ablation={}), "flush_ablation null"),
            ("neg-cleanpd", "rec_clean_growmix_mi_rep3.json", lambda r: r.update(phase_deltas={"scenario": "growmix", "phases": []}), "must NOT carry phase_deltas"),
            ("neg-cleanfold", "rec_clean_growmix_sefer_rep2.json", lambda r: r.update(free_order_fold={"mode": "off", "free_op_count": None, "free_order_fingerprint": None}), "must NOT carry free_order_fold"),
            ("neg-slotarm", "rec_win_growmix_f0_sefer_on_rep1.json", lambda r: r.update(slot_arm="sefer"), "slot_arm mismatch"),
            ("neg-scale", "judge_growmix_sefer_on_rep2.json", lambda r: r.pop("scale"), "scale mismatch/missing"),
            ("neg-armed", "rec_win_growmix_f0_sefer_on_rep7.json", lambda r: r["flush_ablation"].update(window_armed=False), "window_armed"),
            # pre-registration amendment fields (B1/B2)
            ("neg-split-keys", "rec_win_growmix_f0_sefer_off_rep1.json", lambda r: r["window_split"].pop("free_only_ns"), "window_split keys must be EXACTLY"),
            ("neg-split-full", "rec_win_growmix_f0_sefer_off_rep2.json", lambda r: r["window_split"].update(full_window_ns=r["window_split"]["full_window_ns"] + 1), "!= root free_window_ns"),
            ("neg-split-neg", "rec_win_growmix_f0_mi_rep2.json", lambda r: r["window_split"].update(sample_ns=-5), "must be an integer >= 0"),
            ("neg-split-tol", "rec_win_growmix_f0_sefer_on_rep4.json", lambda r: r["window_split"].update(free_only_ns=r["window_split"]["free_only_ns"] + 200_000), "window_split sum"),
            ("neg-shuffle-null", "rec_win_growmix_f0_sefer_off_rep5.json", lambda r: r["window_split"].update(shuffle_ns=None), "shuffle_ns must be an integer"),
            ("neg-replay-on-null", "rec_win_growmix_f0_sefer_on_rep8.json", lambda r: r.update(replay_ns=None), "replay_ns must be an integer"),
            ("neg-replay-off-nonnull", "rec_win_growmix_f0_sefer_off_rep8.json", lambda r: r.update(replay_ns=5), "must be null unless the base label is sefer_on"),
            ("neg-digest-fmt", "rec_win_growmix_f1_mi_rep9.json", lambda r: r.update(order_id_digest="0XYZ"), "order_id_digest"),
            ("neg-digest-eq", "rec_win_growmix_f1_sefer_on_rep3.json", lambda r: r.update(order_id_digest="0x00112233445566ff"), "same-seed label equality"),
            ("neg-clean-winsplit", "rec_clean_growmix_mi_rep3.json", lambda r: r.update(window_split={"shuffle_ns": 1, "sample_ns": 1, "free_only_ns": 1, "full_window_ns": 1}), "must NOT carry window_split"),
            ("neg-clean-digest", "rec_clean_growmix_sefer_rep4.json", lambda r: r.update(order_id_digest="0x0011223344556677"), "must NOT carry order_id_digest"),
        ]
        for name, fname, mut, want_sub in cases:
            _expect_fail(_tamper(tmp, name, d1, fname, mut=mut), name, want_sub, negs)

        # Callgrind judge records: the split sum may differ from the window by up to
        # SPLIT_TOL_CG_REL of it (valgrind-slowed timing calls); a gross mismatch fails.
        def _cg_split(delta):
            def mut(r):
                full = 50_000_000
                r["free_window_ns"] = full
                r["window_split"] = {"shuffle_ns": 1_000_000, "sample_ns": 2_000_000,
                                     "free_only_ns": full - 3_000_000 + delta,
                                     "full_window_ns": full}
            return mut
        run_reduce("growmix", _tamper(tmp, "cg-split-relaxed", d1, "judge_growmix_sefer_off_rep1.json",
                                      mut=_cg_split(-300_000)))
        negs.append("cg-split-relaxed (-300 us on a 50 ms Callgrind window, inside 1%): OK (passes)")
        _expect_fail(_tamper(tmp, "cg-split-gross", d1, "judge_growmix_sefer_off_rep1.json",
                             mut=_cg_split(-1_000_000)), "cg-split-gross", "window_split sum", negs)

        # ROTATION JOURNAL negatives (the log records EVERY actual invocation
        # order; filenames are NOT proof of order).
        def _rot(s: str) -> str:
            return "".join(f"{r} " + " ".join(f"{s}_{LABEL_BASE[(r - 1 + k) % 4]}"
                                               for k in range(4)) + "\n"
                           for r in range(1, REPS + 1))
        _expect_fail(_tamper(tmp, "neg-rot-old", d1, "f0_win_order.txt",
                             raw="".join(f"{r} f0_{LABEL_BASE[(r - 1) % 4]}\n"
                                         for r in range(1, REPS + 1))),
                     "F0 old leader-only rotation journal", "5 tokens", negs)
        _expect_fail(_tamper(tmp, "neg-rot-dup", d1, "f0_win_order.txt",
                             raw=_rot("f0") + _rot("f0").splitlines(True)[2]),
                     "F0 duplicate rep line", "duplicate rep", negs)
        _expect_fail(_tamper(tmp, "neg-rot-short", d1, "f1_win_order.txt",
                             raw=_rot("f1").replace(
                                 "3 f1_sefer_on f1_mi",
                                 "3 f1_sefer_on")),
                     "F1 incomplete sequence (arity 3)", "5 tokens", negs)
        _expect_fail(_tamper(tmp, "neg-rot-miss", d1, "f1_win_order.txt",
                             raw="".join(l for l in _rot("f1").splitlines(True)
                                         if not l.startswith("7 "))),
                     "F1 missing rep", "missing reps", negs)
        _expect_fail(_tamper(tmp, "neg-cg-rot-old", d1, "callgrind_order.txt",
                             raw="1 sefer_off\n2 sefer_on\n"),
                     "Callgrind old leader-only journal", "3 tokens", negs)
        _expect_fail(_tamper(tmp, "neg-cg-rot-dup", d1, "callgrind_order.txt",
                             raw="1 sefer_off sefer_on\n1 sefer_on sefer_off\n"),
                     "Callgrind duplicate rep", "duplicate rep", negs)
        _expect_fail(_tamper(tmp, "neg-cg-rot-miss", d1, "callgrind_order.txt",
                             raw="1 sefer_off sefer_on\n"),
                     "Callgrind incomplete journal", "missing reps", negs)
        oks.append("rotation-journal negatives: F0 old leader-only, F0 duplicate rep, F1 incomplete sequence, F1 missing rep, Callgrind leader-only/duplicate/incomplete — all fail closed")
        _expect_fail(_tamper(tmp, "neg-dupkey", d1, "rec_win_growmix_f0_sefer_on_rep1.json",
                             raw='{"rep": 1, "rep": 2, "scenario": "growmix"}'),
                     "duplicate JSON key (strict loader)", "duplicate JSON key", negs)
        _expect_fail(_tamper(tmp, "neg-calls2", d1, "callgrind_growmix_sefer_on_rep1.out",
                             raw=SYNTH_CG_TMPL.format(scenario="growmix", marker_ir=600_000,
                                                      rest_ir=400_000, total=1_000_000
                                                      ).replace("calls=1 100", "calls=2 100")),
                     "marker calls=2", "calls=2", negs)
        # inject must REJECT (never overwrite) a raw record already carrying
        # `slot_arm` or `rep` — otherwise-valid real-shape record otherwise.
        _sin = sys.stdin
        try:
            for key, val in (("slot_arm", "sefer"), ("rep", 1)):
                _rec = _load(os.path.join(d1, "rec_win_growmix_f0_sefer_off_rep1.json"), "x")
                _rec.pop("slot_arm", None); _rec.pop("rep", None)
                _rec[key] = val  # the ONLY pre-existing injection key
                _buf = io.StringIO(); json.dump(_rec, _buf)
                _outp = os.path.join(tmp, f"neg-inject-{key}.json")
                sys.stdin = io.StringIO(_buf.getvalue())
                try:
                    cmd_inject(argparse.Namespace(out=_outp, slot_arm="f0_sefer_off", rep=1))
                    raise Fail(f"inject overwrite control ({key}) did not fail")
                except Fail as e:
                    if "already carries root key" not in str(e) or key not in str(e):
                        raise Fail(f"inject overwrite control ({key}) wrong cause: {str(e)[:120]!r}")
                finally:
                    sys.stdin = _sin
                    if os.path.exists(_outp):
                        raise Fail(f"inject overwrite control ({key}) wrote an output file")
                negs.append(f"inject rejects pre-existing root {key}={val!r}: OK (cause substring matched)")
        finally:
            sys.stdin = _sin
        # P395 §5.1.1 identity mismatch
        d17 = _tamper(tmp, "neg-identity", d1, "judge_growmix_sefer_off_rep1.json",
                      lambda r: r["free_interval_counters"]["slow_path"]
                      .__setitem__("slow_find_segment_calls", 7))
        try:
            run_reduce("growmix", d17)
            raise Fail("P395 identity mismatch control did not fail")
        except Fail as e:
            if "identity" not in str(e):
                raise
        negs.append("P395 identity mismatch: OK")
        oks.extend(negs)
        print("P428 selftest PASS — synthetic REAL-SHAPE fixtures only, no measurements, no binaries:")
        for line in oks:
            print(f"  - {line}")
        return 0
    finally:
        if not workdir:
            shutil.rmtree(tmp, ignore_errors=True)
def cmd_inject(args) -> int:
    """Slot injection helper: reads the RAW judge record on stdin (strict
    duplicate-key-rejecting JSON), attaches the NEW root keys `slot_arm`/`rep`,
    writes to --out; NEVER sed, NEVER jq. Fail closed: a raw record ALREADY
    carrying either key is rejected, never silently overwritten."""
    rec = strict_json_loads(sys.stdin.read(), "raw judge record (stdin)")
    for key, val in (("slot_arm", args.slot_arm), ("rep", args.rep)):
        if key in rec:  # fail closed — NEVER silently overwrite judge input
            raise Fail(f"inject: raw judge record already carries root key {key!r} ({rec.get(key)!r}); refusing overwrite with {val!r}")
    rec["slot_arm"] = args.slot_arm
    rec["rep"] = args.rep
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    return 0

def cmd_smoke_guard(args) -> int:
    """Smoke schema guard (slot smoke step): two real injected records —
    f0_sefer_off and f0_mi — must already match the preregistered schema
    BEFORE any series runs. The mi record's free_order_fold.mode must equal
    the REQUESTED fold mode (--fold-mode); when off, BOTH fold values must
    be null."""
    sefer = _load(args.sefer, "smoke sefer record")
    mi = _load(args.mi, "smoke mi record")
    fold = sefer["free_order_fold"]
    if set(fold) != set(FOLD_KEYS): raise Fail(f"smoke: free_order_fold keys {sorted(fold)} != {sorted(FOLD_KEYS)}")
    if fold["mode"] != args.fold_mode:
        raise Fail(f"smoke: sefer free_order_fold.mode {fold['mode']!r} != requested {args.fold_mode!r}")
    if args.fold_mode == "off" and (fold["free_op_count"] is not None \
            or fold["free_order_fingerprint"] is not None):
        raise Fail(f"smoke: F0 fold must be all null, got {fold!r}")
    mfold = mi["free_order_fold"]
    if set(mfold) != set(FOLD_KEYS): raise Fail("smoke: mi free_order_fold key set wrong")
    if mfold["mode"] != args.fold_mode:
        raise Fail(f"smoke: mi free_order_fold.mode {mfold['mode']!r} != requested {args.fold_mode!r}")
    if args.fold_mode == "off" and (mfold["free_op_count"] is not None \
            or mfold["free_order_fingerprint"] is not None):
        raise Fail(f"smoke: mi F0 fold must be all null, got {mfold!r}")
    if mi["flush_ablation"] is not None: raise Fail("smoke: mi flush_ablation must be null")
    fa = sefer["flush_ablation"]
    if not isinstance(fa, dict) or "buffer_bytes" not in fa: raise Fail("smoke: sefer flush_ablation must carry buffer_bytes")
    wns = sefer["free_window_ns"]
    if isinstance(wns, bool) or not isinstance(wns, int) or wns <= 0: raise Fail(f"smoke: free_window_ns must be a positive integer, got {wns!r}")
    rss = sefer["peak_rss"]
    if isinstance(rss, bool) or not isinstance(rss, int) or rss <= 0: raise Fail(f"smoke: peak_rss must be BYTES (positive int), got {rss!r}")
    if not isinstance(sefer["phase_deltas"], dict) \
            or not isinstance(sefer["free_interval_counters"], dict):
        raise Fail("smoke: phase_deltas/free_interval_counters missing")
    print("smoke schema guard OK")
    return 0

def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reduce", help="validate raw records; print ALL decision statistics (fail closed)")
    r.add_argument("--scenario", required=True)
    r.add_argument("--out-dir", required=True)
    r.set_defaults(func=cmd_reduce)
    s = sub.add_parser("selftest", help="synthetic real-shape fixture selftest")
    s.add_argument("workdir", nargs="?", default=None)
    s.set_defaults(func=lambda a: run_selftest(a.workdir))
    i = sub.add_parser("inject", help="attach slot_arm/rep to a raw judge record (strict JSON)")
    i.add_argument("--out", required=True)
    i.add_argument("--slot-arm", required=True)
    i.add_argument("--rep", required=True, type=int)
    i.set_defaults(func=cmd_inject)
    g = sub.add_parser("smoke-guard", help="guard two smoke records against the real schema")
    g.add_argument("--sefer", required=True)
    g.add_argument("--mi", required=True)
    g.add_argument("--fold-mode", default="off", choices=("off", "on"))
    g.set_defaults(func=cmd_smoke_guard)
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except Fail as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
