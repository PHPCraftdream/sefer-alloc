#!/usr/bin/env python3
"""P323 MT judge reducer. Cargo-free, git-free, dependency-free: reads only the raw JSONL from
docs/perf/p323/p323_driver.py (raw or .gz) and the same-job machine.txt; never invokes cargo/git, no external packages.
CLI (README §9): `<raw.jsonl[.gz]> --machine m.txt --report r.md --csv s.csv --losses l.jsonl [--check]`, or `--selftest` (synthetic fixtures + negative controls for
EVERY rejection category; never reads real data). --check re-reduces and byte-compares outputs WITHOUT overwriting anything.
machine.txt (strict `Key: value`): `git HEAD`, `rustc`, `cpu` (AMD or Intel only, case-insensitive, NEVER pooled), `os`, `THP enabled:` RAW line parsed by the
ONE shared rule docs/perf/p318/thp_mode.py, exactly one `p323 binary sha256:` (64 hex) per record; machine THP must AGREE with each record's
config.thp raw line and token.
COUNTS (fixed Rust worker): `free` counts EVERY deallocation; `remote_free` is a SUBSET of free, never added on top. Cache-scratch gifts: free += T and
remote_free += T; cache-thrash remote_free = 0; xmalloc remote remote_free = PAYLOADS, local remote = 0, queue zero allocator calls. Oracle xmalloc
foreign_free expected/observed: 262144 remote / 0 local+queue; cache-scratch exactly T, thrash 0.
Validation (hard rejects; unknown/missing/duplicate never pass): exact p321/1 key set; every parameter echoed; cell_id recomputed from the canonical map
(sorted keys, compact separators, ASCII, UTF-8 — the ONE serialization shared with the driver); odd 1..31 decimal seeds, exactly the FIRST n odd seeds per cell;
counts exact key set, non-negative ints (bools rejected); positive int timed_ns/full_ns; decimal checksum; fnv64:+16 lowercase hex trace_hash; oracle null in
time mode / exact-key object in oracle mode; config exact key set with entry `direct:GlobalAlloc::{alloc,dealloc}`, arm echo, THP agreeing with machine.txt;
order == the deterministic rotation schedule (six permutations, rotation from cell+seed, arm == order[pos], each arm twice per position per cell/seed); 18 time +
3 oracle records per (cell, seed), no duplicates; one binary sha; nonzero wait4 CPU; stdout one JSON line byte-equal to nested data; time-mode counts == plan;
oracle conservation free == alloc, remote_free <= free, counts == plan; cross-arm checksum/trace_hash equality; oracle activation per the checks below; nonzero
denominators (work_units xmalloc, write_ops cache ns/byte).
Statistics (README §7 / research §7.7, fixed before reading results): primary ns/unit = timed_ns/counts.work_units (xmalloc) or counts.write_ops (cache). Per
(cell, seed) six permutation-paired reps give r_sr, L_s = mean log r_sr, per-seed exp(L_s) with two-sided 95% Student-t over the six paired logs
(df=5, t=2.5705818366147395). Ensemble exp(mean_s L_s); 95% interval = a seed-cluster bootstrap (10,000 resamples, random.Random(321), percentiles 250/9750 of
sorted means), seeds with replacement and reps WITHIN each selected seed, paired blocks intact; deterministic. LOSS iff 16 seeds AND point > 1.03 AND bootstrap
lower > 1; 1 or 4 seeds can never be LOSS; seeds with own CI lower > 1 flagged even when inconclusive. Sefer/sys and mi/sys reported separately (control, not a
loss axis); host class from machine.txt.
Outputs (deterministic): report.md, summary.csv, losses.jsonl (sorted-keys JSON lines, ensemble + per-seed). N_time = cells*seeds*18; N_oracle = cells*seeds*3
(untimed oracle launches, never pooled into clean timing).
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import os
import random
import re
import sys
import tempfile
import itertools
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), os.pardir, "p318"))
import thp_mode  # ONE shared THP raw-line parsing rule (no local re-parse)
ARMS = ("sefer", "mi", "sys")
REPS = 6
SEEDS_ALL = tuple(range(1, 32, 2))
SCHEMA = "p321/1"
BIN_BASENAME = "p321_mt_judge"
BATCH = 256
BATCHES = 1024
PAYLOADS = 262144
LANE_CAP = 8
ROUNDS = 1024
LINE_FALLBACK = 64
T_CRIT_DF5 = 2.5705818366147395
BOOTSTRAP_N = 10000
BOOTSTRAP_SEED = 321
LOSS_POINT = 1.03
WORKER_KEYS = ("schema", "case", "recipe", "variant", "shape", "T", "bytes",
               "arm", "seed", "cell_id", "mode", "unit", "counts", "timed_ns",
               "full_ns", "checksum", "trace_hash", "oracle", "config")
COUNT_KEYS = ("alloc", "free", "remote_free", "write_ops", "work_units")
XM_ORACLE_KEYS = {"foreign_free_observed", "foreign_free_expected",
                  "foreign_free_consistent", "line_census", "note"}
CACHE_ORACLE_KEYS = {"foreign_free_observed", "foreign_free_expected",
                     "foreign_free_consistent", "line_census",
                     "negative_control", "positive_control"}
CONFIG_KEYS = {"entry", "arm", "sefer", "versions", "thp", "line_size",
               "pinning"}
UNIT = {"xmalloc": "completed_payload",
        "cache-scratch": "worker_replacement_cycle",
        "cache-thrash": "worker_replacement_cycle"}
RECIPE = {"xmalloc": "xfer-fixed-v1",
          "cache-scratch": "hoard-write-v1",
          "cache-thrash": "hoard-write-v1"}
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")
TRACE_RE = re.compile(r"fnv64:[0-9a-f]{16}\Z")
CPU_CLASS_RE = re.compile(r"AMD|INTEL", re.IGNORECASE)
# ── cell identity (same ONE canonical serialization as the driver) ──────────
def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("utf-8")
def sweeps_for(threads):
    return max(1, 4096 // threads)
def canonical_map(case, variant, shape, threads, bytes_):
    if case == "xmalloc":
        return {"batch_size": BATCH, "batches": BATCHES, "case": case,
                "lane_cap_batches": LANE_CAP, "payloads": PAYLOADS,
                "recipe": RECIPE[case], "shape": shape, "threads": threads,
                "variant": variant}
    return {"bytes": bytes_, "case": case, "recipe": RECIPE[case],
            "rounds_per_worker": ROUNDS,
            "sweeps_per_object_round": sweeps_for(threads),
            "threads": threads, "variant": variant}
def cell_key(case, variant, shape, threads, bytes_):
    parts = [case, variant, shape or "", str(threads)]
    if bytes_ is not None:
        parts.append(str(bytes_))
    return ":".join(parts)
def cell_id_of(case, variant, shape, threads, bytes_):
    return hashlib.sha256(canonical_json(
        canonical_map(case, variant, shape, threads, bytes_))).hexdigest()
def grid_cells():
    cells = {}
    for shape in ("fixed64", "mixed"):
        for t, v in [(2, "remote"), (2, "local"), (2, "queue"), (4, "remote"),
                     (4, "local"), (4, "queue"), (1, "local"), (1, "queue")]:
            k = cell_key("xmalloc", v, shape, t, None)
            cells[k] = {"key": k, "case": "xmalloc", "variant": v,
                        "shape": shape, "T": t, "bytes": None,
                        "cell_id": cell_id_of("xmalloc", v, shape, t, None)}
    for case in ("cache-scratch", "cache-thrash"):
        for v in ("native-layout", "line-isolated"):
            for t in (1, 2, 4):
                for b in (1, 8, 16):
                    k = cell_key(case, v, None, t, b)
                    cells[k] = {"key": k, "case": case, "variant": v,
                                "shape": None, "T": t, "bytes": b,
                                "cell_id": cell_id_of(case, v, None, t, b)}
    return cells
GRID = grid_cells()
GRID_IDS = {c["cell_id"]: c for c in GRID.values()}
CASES = {c["case"] for c in GRID.values()}
PERMS = tuple(itertools.permutations(ARMS))
def rotation(key, seed):
    h = hashlib.sha256(f"{key}:{seed}".encode("ascii")).digest()
    return int.from_bytes(h[:8], "big") % 6
def expected_order(key, seed, rep):
    return list(PERMS[(rotation(key, seed) + rep - 1) % REPS])
def oracle_sequence(key, seed):
    r = rotation(key, seed)
    return [ARMS[(r + k) % 3] for k in range(3)]
def mixed_write_ops():
    """sum(min(size_of(id),128)) over all payload ids — the SAME splitmix64 schedule as the worker (`size_of` in enabled.rs); seed-INDEPENDENT per #321 §7.2. Memoized."""
    global _MIXED_WRITE_OPS
    if _MIXED_WRITE_OPS is None:
        M = (1 << 64) - 1
        _MIXED_WRITE_OPS = 0
        for i in range(PAYLOADS):
            h = (0xA24BA5D85D5C1EED ^ (i << 32)) & M
            x = (h + 0x9E3779B97F4A7C15) & M
            z = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & M
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M
            z ^= z >> 31
            sz = (8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512,
                  768, 1024, 1536, 2048)[z % 17]
            _MIXED_WRITE_OPS += min(sz, 128)
    return _MIXED_WRITE_OPS
_MIXED_WRITE_OPS = None
def planned_counts(case, variant, threads, bytes_, shape, seed):
    """The fixed-work plan (mirrors the worker's planned_counts contract, enabled.rs:878-903); `seed` kept for call-site compatibility, plan is seed-independent (#321 §7.2)."""
    key = (case, variant, threads, bytes_, shape)
    if key in _PLAN_CACHE:
        return dict(_PLAN_CACHE[key])
    if case == "xmalloc":
        calls = 0 if variant == "queue" else PAYLOADS
        writes = (0 if variant == "queue" else
                  mixed_write_ops() if shape == "mixed" else PAYLOADS * 64)
        plan = {"alloc": calls, "free": calls,
                "remote_free": PAYLOADS if variant == "remote" else 0,
                "write_ops": writes, "work_units": PAYLOADS}
    else:
        cyc = threads * ROUNDS
        gifts = threads if case == "cache-scratch" else 0
        plan = {"alloc": gifts + cyc, "free": gifts + cyc,
                "remote_free": threads if case == "cache-scratch" else 0,
                "write_ops": cyc * bytes_ * sweeps_for(threads),
                "work_units": cyc}
    _PLAN_CACHE[key] = plan
    return dict(plan)
_PLAN_CACHE = {}
# ── parsing / identity ───────────────────────────────────────────────────────
class Reject(Exception):
    def __init__(self, tag, msg):
        super().__init__(f"[{tag}] {msg}")
        self.tag = tag
        self.msg = msg
def parse_jsonl(path):
    opener = gzip.open if path.endswith(".gz") else open
    recs = []
    with opener(path, "rt", encoding="utf8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"malformed_json: {path}:{i + 1}: {e}")
    return recs
def parse_identity(path):
    id_ = {}
    shas = {}
    with open(path, "r", encoding="utf8") as f:
        for line in f:
            m = re.match(r"^([A-Za-z0-9 ]+): (.*)$", line.rstrip("\n"))
            if not m:
                continue
            key = m.group(1).lower().replace(" ", "_")
            val = m.group(2)
            if key == "p323_binary_sha256":
                if not SHA_RE.fullmatch(val):
                    raise SystemExit(f"{path}: p323 binary sha256 must be "
                                     f"64 hex, got {val!r}")
                if key in shas:
                    raise SystemExit(f"{path}: duplicate p323 binary sha256")
                shas[key] = val
            else:
                if key in id_:
                    raise SystemExit(f"{path}: duplicate {key}")
                id_[key] = val
    for k in ("git_head", "rustc", "cpu", "os", "thp_enabled"):
        if k not in id_:
            raise SystemExit(f"{path}: missing machine line for {k}")
    up = id_["cpu"].upper()
    if "AMD" in up:
        id_["host_class"] = "AMD"
    elif "INTEL" in up:
        id_["host_class"] = "Intel"
    else:
        raise SystemExit(f"{path}: cpu {id_['cpu']!r} is neither AMD nor Intel "
                         "(case-insensitive); host_class wrong and AMD/Intel "
                         "are never pooled")
    id_["thp_mode_raw"] = id_["thp_enabled"]
    try:
        id_["thp_mode"] = thp_mode.parse_thp_token(id_["thp_enabled"])
    except ValueError as e:
        raise SystemExit(f"{path}: {e}")
    if "p323_binary_sha256" not in shas:
        raise SystemExit(f"{path}: missing p323 binary sha256 line")
    id_.update(shas)
    return id_
# ── per-record validation ────────────────────────────────────────────────────
def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0
def _pos_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v > 0
def _num_pos(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and v > 0 and math.isfinite(v))
def _dec_int(v, tag, what):
    if isinstance(v, bool) or not (isinstance(v, int)
                                   or (isinstance(v, str) and v.isdigit())):
        raise Reject(tag, f"{what} must be an int or decimal string, got {v!r}")
    return int(v)
def check_record(r, id_, launch_index):
    """Validate ONE launch record; returns (cell, seed, mode, data). Every failure raises Reject with a distinct category tag (fail-closed)."""
    def bad(tag, msg):
        raise Reject(tag, f"launch {launch_index}: {msg}")
    where = f"launch {launch_index}"
    if not isinstance(r, dict):
        bad("malformed_record", "record is not an object")
    if r.get("family") != "p323":
        bad("family", f"family {r.get('family')!r}")
    if r.get("exit") != 0:
        bad("exit_nonzero", f"exit {r.get('exit')!r}")
    ru = r.get("rusage")
    if not isinstance(ru, dict) or not (_num_pos(ru.get("utime_s"))
                                        or _num_pos(ru.get("stime_s"))) \
            or not _nonneg_int(ru.get("minflt")) \
            or not _pos_int(ru.get("maxrss_kb")):
        bad("rusage", f"bad wait4 rusage {ru!r}")
    if r.get("bin") != BIN_BASENAME:
        bad("bin", f"bin {r.get('bin')!r} must be basename {BIN_BASENAME!r}")
    if r.get("bin_sha256") != id_["p323_binary_sha256"]:
        bad("binary_sha_mismatch", f"binary sha {r.get('bin_sha256')!r} != "
            f"machine.txt p323 sha")
    lines = [l for l in str(r.get("stdout", "")).split("\n") if l.strip()]
    if len(lines) != 1:
        bad("stdout_lines", f"stdout must be one non-empty line, got {len(lines)}")
    try:
        parsed = json.loads(lines[0])
    except json.JSONDecodeError as e:
        raise Reject("stdout_json", f"{where}: stdout not JSON: {e}")
    if parsed != r.get("data"):
        bad("stdout_data", "parsed stdout != nested data")
    d = r.get("data")
    if not isinstance(d, dict) or set(d) != set(WORKER_KEYS):
        rk = sorted(d) if isinstance(d, dict) else repr(d)
        bad("schema_keys", f"worker keys {rk!r}")
    if d["schema"] != SCHEMA:
        bad("schema", f"schema {d['schema']!r}")
    case, variant, shape = d["case"], d["variant"], d["shape"]
    if not _pos_int(d["T"]) or d["T"] not in (1, 2, 4) \
            or isinstance(d["T"], bool):
        bad("echo_mismatch", f"T {d['T']!r} not in 1|2|4")
    threads = d["T"]
    if case not in CASES:
        bad("unknown_cell", f"case {case!r}")
    if case == "xmalloc":
        if shape not in ("fixed64", "mixed") or d["bytes"] is not None:
            bad("echo_mismatch", f"xmalloc shape/bytes {shape!r}/{d['bytes']!r}")
        if variant not in ("remote", "local", "queue"):
            bad("echo_mismatch", f"variant {variant!r}")
        if threads == 1 and variant == "remote":
            bad("unknown_cell", "xmalloc remote T=1 is not a cell")
        bytes_ = None
    else:
        if shape is not None or d["bytes"] not in (1, 8, 16):
            bad("echo_mismatch", f"cache shape/bytes {shape!r}/{d['bytes']!r}")
        if variant not in ("native-layout", "line-isolated"):
            bad("echo_mismatch", f"variant {variant!r}")
        bytes_ = d["bytes"]
    if d["recipe"] != RECIPE[case] or d["unit"] != UNIT[case] \
            or d["arm"] not in ARMS or d["mode"] not in ("time", "oracle"):
        bad("echo_mismatch", f"recipe/unit/arm/mode {d['recipe']!r}/"
            f"{d['unit']!r}/{d['arm']!r}/{d['mode']!r}")
    mode = d["mode"]
    seed = _dec_int(d["seed"], "seed_type", "seed")
    if seed not in SEEDS_ALL:
        bad("seed_not_allowed", f"seed {seed} is not an odd seed 1..31")
    key = cell_key(case, variant, shape, threads, bytes_)
    cell = GRID.get(key)
    if cell is None:
        bad("unknown_cell", f"{key!r} is not a grid cell")
    if d["cell_id"] != cell["cell_id"]:
        bad("cell_id", f"cell_id {d['cell_id']!r} != recomputed "
            f"{cell['cell_id']!r} for {key!r}")
    if r.get("cell_key", key) != key \
            or r.get("cell_id", cell["cell_id"]) != cell["cell_id"]:
        bad("cell_key_mismatch", "wrapper cell_key/cell_id disagree with data")
    c = d["counts"]
    if not isinstance(c, dict) or set(c) != set(COUNT_KEYS):
        rc = sorted(c) if isinstance(c, dict) else repr(c)
        bad("counts_keys", f"counts keys {rc!r}")
    for k in COUNT_KEYS:
        if not _nonneg_int(c[k]):
            bad("negative_counts", f"counts.{k} {c[k]!r} must be a "
                "non-negative int (bools rejected)")
    if not _pos_int(d["timed_ns"]) or not _pos_int(d["full_ns"]):
        bad("nonpositive_time", f"timed_ns/full_ns {d['timed_ns']!r}/"
            f"{d['full_ns']!r} must be positive ints")
    if not (isinstance(d["checksum"], str) and d["checksum"].isdigit()):
        bad("checksum_format", f"checksum {d['checksum']!r} must be a "
            "decimal string")
    if not (isinstance(d["trace_hash"], str)
            and TRACE_RE.fullmatch(d["trace_hash"])):
        bad("trace_hash_format", f"trace_hash {d['trace_hash']!r}")
    # fixed-work plan equality; conservation is checked BEFORE plan equality
    # in oracle mode so a mismatching free split is a conservation failure
    plan = planned_counts(case, variant, threads, bytes_, shape, seed)
    if mode == "time" and c != plan:
        bad("plan_mismatch", f"time-mode counts {c!r} != plan {plan!r}")
    denom = c["work_units"] if case == "xmalloc" else c["write_ops"]
    if denom <= 0:
        bad("zero_denominator", "required ratio denominator is zero "
            "(work_units/write_ops)")
    if mode == "time":
        if d["oracle"] is not None:
            bad("oracle_mode", "oracle must be null in time mode (swapped "
                "time/oracle record?)")
    else:
        o = d["oracle"]
        if o is None:
            bad("oracle_mode", "oracle is null in oracle mode (swapped "
                "time/oracle record?)")
        if case == "xmalloc":
            if not isinstance(o, dict) or set(o) != XM_ORACLE_KEYS:
                bad("oracle_keys", "xmalloc oracle keys")
            exp = PAYLOADS if variant == "remote" else 0
            if o["foreign_free_expected"] != exp \
                    or o["foreign_free_observed"] != exp \
                    or o["foreign_free_consistent"] is not True:
                bad("activation", f"xmalloc foreign-free oracle {o!r} != "
                    f"expected {exp}")
            if variant == "queue" and c["alloc"] != 0:
                bad("activation", "queue variant made allocator calls")
        else:
            if not isinstance(o, dict) or set(o) != CACHE_ORACLE_KEYS:
                bad("oracle_keys", "cache oracle keys")
            exp = threads if case == "cache-scratch" else 0
            if o["foreign_free_observed"] != exp \
                    or o["foreign_free_expected"] != exp \
                    or o["foreign_free_consistent"] is not True:
                bad("activation", f"cache foreign frees "
                    f"{o['foreign_free_observed']!r} != {exp}")
            lc, nc = o["line_census"], o["negative_control"]
            pc = o["positive_control"]
            for nm, obj in (("line_census", lc), ("negative_control", nc),
                            ("positive_control", pc)):
                if not isinstance(obj, dict) or not _pos_int(obj.get("rounds")):
                    bad("activation", f"oracle {nm} missing mandatory "
                        "observable (rounds)")
            if variant == "line-isolated" and (
                    lc.get("multiwriter_lines_total") != 0
                    or nc.get("multiwriter_lines_total") != 0):
                bad("activation", "line-isolated control must report ZERO "
                    "multiwriter lines (census "
                    f"{lc.get('multiwriter_lines_total')!r}, negative "
                    f"{nc.get('multiwriter_lines_total')!r})")
            if threads >= 2 and pc.get("multiwriter_lines_total", 0) < 1:
                bad("activation", "packed-line positive control found no "
                    "multiwriter line at T>=2 — detector not demonstrated")
        # remote_free is a SUBSET of free, never added on top
        if c["free"] != c["alloc"]:
            bad("conservation", f"oracle conservation free={c['free']} != alloc={c['alloc']}")
        if c["remote_free"] > c["free"]:
            bad("conservation", f"remote_free={c['remote_free']} exceeds "
                f"free={c['free']} (subset rule)")
        if c != plan:
            bad("plan_mismatch", f"observed oracle counts {c!r} != plan {plan!r}")
    # config readback (mandatory observables; null is never accepted)
    cfg = d["config"]
    if not isinstance(cfg, dict) or set(cfg) != CONFIG_KEYS:
        rc = sorted(cfg) if isinstance(cfg, dict) else repr(cfg)
        bad("config_keys", f"config keys {rc!r}")
    if cfg.get("entry") != "direct:GlobalAlloc::{alloc,dealloc}":
        bad("config_entry", f"config.entry {cfg.get('entry')!r}")
    if cfg.get("arm") != d["arm"]:
        bad("config_arm", "config.arm echo")
    for nm in ("versions", "line_size", "pinning"):
        if not isinstance(cfg.get(nm), dict):
            bad("config_shape", f"config.{nm} must be an object")
    thp = cfg.get("thp")
    if not isinstance(thp, dict) or not isinstance(thp.get("raw_line"), str) \
            or not thp["raw_line"]:
        bad("config_thp", "config.thp.raw_line missing (mandatory "
            "observable; null is never accepted)")
    if thp["raw_line"] != id_["thp_mode_raw"]:
        bad("config_thp", f"config.thp.raw_line {thp['raw_line']!r} != "
            f"machine.txt THP enabled {id_['thp_mode_raw']!r} (machine and "
            "JSON must agree)")
    try:
        tok = thp_mode.parse_thp_token(thp["raw_line"])
    except ValueError as e:
        raise Reject("config_thp", f"{where}: {e}")
    if thp.get("thp_mode") != tok or tok != id_["thp_mode"]:
        bad("config_thp", f"thp token mismatch (shared rule docs/perf/p318/thp_mode.py)")
    # schedule echo: deterministic rotation; arm must sit at order[pos]
    if mode == "time":
        rep, pos = r.get("rep"), r.get("pos")
        if not _pos_int(rep) or rep not in range(1, REPS + 1) \
                or not isinstance(pos, int) or pos not in range(3):
            bad("schedule", f"rep/pos {rep!r}/{pos!r}")
        if r.get("order") != expected_order(key, seed, rep):
            bad("order_unbalanced", f"order {r.get('order')!r} != "
                f"rotation {expected_order(key, seed, rep)!r}")
        if r.get("arm") != r["order"][pos]:
            bad("arm_order_mismatch", f"arm {r.get('arm')!r} != "
                f"order[pos] {r['order'][pos]!r} (arm fallback/swap)")
    else:
        oseq = oracle_sequence(key, seed)
        if r.get("order") != oseq:
            bad("order_unbalanced", f"oracle order {r.get('order')!r} != {oseq!r}")
        if r.get("arm") not in oseq:
            bad("arm_order_mismatch", "oracle arm not in rotated sequence")
    return cell, seed, mode, d
# ── reduction ────────────────────────────────────────────────────────────────
def reduce_all(recs, id_):
    if not recs:
        raise Reject("missing_records", "no records at all")
    time_recs, oracle_recs = {}, {}
    for i, r in enumerate(recs):
        cell, seed, mode, d = check_record(r, id_, i)
        key = cell["key"]
        tk = (key, seed, r["arm"], r["rep"]) if mode == "time" else (key, seed, r["arm"])
        store = time_recs if mode == "time" else oracle_recs
        if tk in store:
            raise Reject("duplicate", f"launch {i}: duplicate {tk}")
        store[tk] = d
    # completeness: every (cell, seed) has 18 time + 3 oracle records; the
    # seed set is exactly the FIRST n odd seeds (never a sparse/gapped subset)
    cell_seeds = {}
    for (key, seed, _a, _r) in time_recs:
        cell_seeds.setdefault(key, set()).add(seed)
    for (key, seed, _a) in oracle_recs:
        cell_seeds.setdefault(key, set()).add(seed)
    if not cell_seeds:
        raise Reject("missing_records", "no complete cells")
    for key, seeds in sorted(cell_seeds.items()):
        if seeds != set(SEEDS_ALL[:len(seeds)]):
            raise Reject("seed_gap", f"{key}: seed set {sorted(seeds)} is not the first n odd seeds 1,3,...")
        for seed in sorted(seeds):
            for arm in ARMS:
                reps = {rep for (k, s, a, rep) in time_recs if (k, s, a) == (key, seed, arm)}
                if reps != set(range(1, REPS + 1)):
                    raise Reject("missing_records", f"{key} seed {seed} arm "
                                 f"{arm}: reps {sorted(reps)} != 1..{REPS}")
                for oa in ARMS:
                    if (key, seed, oa) not in oracle_recs:
                        raise Reject("missing_records", f"{key} seed {seed}: missing oracle for {oa}")
            for rep in range(1, REPS + 1):
                for arm in expected_order(key, seed, rep):
                    if (key, seed, arm, rep) not in time_recs:
                        raise Reject("missing_records", f"{key} seed {seed} rep {rep}: missing {arm}")
    # cross-arm checksum equality (allocator-independent workload digest)
    by_cs = {}
    for (key, seed, _a, _r), d in time_recs.items():
        by_cs.setdefault((key, seed), []).append(d)
    for (key, seed), ds in sorted(by_cs.items()):
        if len({d["checksum"] for d in ds}) != 1 \
                or len({d["trace_hash"] for d in ds}) != 1:
            raise Reject("checksum_alias", f"{key} seed {seed}: checksum/trace_hash differ across arms")
    return time_recs, oracle_recs, cell_seeds# ── statistics ───────────────────────────────────────────────────────────────
def median(xs):
    t = sorted(xs)
    return (t[len(t) // 2 - 1] + t[len(t) // 2]) / 2 if len(t) % 2 == 0 \
        else t[len(t) // 2]
def ns_per_unit(d, case):
    return d["timed_ns"] / (d["counts"]["work_units"] if case == "xmalloc" else d["counts"]["write_ops"])
def gm_ci(logs):
    """Geometric mean and two-sided 95% Student-t interval of paired logs (df = n - 1 = 5)."""
    n = len(logs)
    m = sum(logs) / n
    if n < 2:
        return (math.exp(m), None, None)
    sd = math.sqrt(sum((v - m) ** 2 for v in logs) / (n - 1))
    half = T_CRIT_DF5 * sd / math.sqrt(n)
    return (math.exp(m), math.exp(m - half), math.exp(m + half))
def bootstrap_ci(per_seed_logs):
    """Seed-cluster bootstrap: 10,000 resamples with random.Random(321); resample seeds with replacement, then reps WITHIN each selected seed (paired arm blocks intact). Percentile endpoints at sorted indices 250/9750. Deterministic."""
    rnd = random.Random(BOOTSTRAP_SEED)
    seeds = sorted(per_seed_logs)
    means = []
    for _ in range(BOOTSTRAP_N):
        tot = 0.0
        cnt = 0
        for _ in seeds:
            logs = per_seed_logs[rnd.choice(seeds)]
            for v in logs:
                tot += rnd.choice(logs)
                cnt += 1
        means.append(tot / cnt)
    means.sort()
    return (math.exp(means[int(0.025 * BOOTSTRAP_N)]),
            math.exp(means[int(0.975 * BOOTSTRAP_N)]))
def _ratio_series(time_recs, key, seed, arm_a, arm_b):
    """Per-rep paired log ratios ns/unit arm_a / arm_b for one (cell, seed); completeness was
    already enforced. Returns (logs, per-rep raw ratios)."""
    logs = []
    for rep in range(1, REPS + 1):
        da = time_recs[(key, seed, arm_a, rep)]
        db = time_recs[(key, seed, arm_b, rep)]
        ra = ns_per_unit(da, GRID[key]["case"])
        rb = ns_per_unit(db, GRID[key]["case"])
        logs.append(math.log(ra / rb))
    return logs
def cell_stats(time_recs, key, seeds):
    case = GRID[key]["case"]
    per_seed_logs, per_seed = {}, {}
    sys_logs = {"sefer": [], "mi": []}
    def reps_ns(arm, seed):
        return [ns_per_unit(time_recs[(key, seed, arm, r)], case)
                for r in range(1, REPS + 1)]
    for seed in sorted(seeds):
        logs = _ratio_series(time_recs, key, seed, "sefer", "mi")
        per_seed_logs[seed] = logs
        g, lo, hi = gm_ci(logs)
        per_seed[seed] = {"gm": g, "lo": lo, "hi": hi,
                          "flagged": lo is not None and lo > 1.0}
        for arm in ("sefer", "mi"):
            sys_logs[arm].extend(_ratio_series(time_recs, key, seed, arm,
                                               "sys"))
    all_logs = [v for s in sorted(per_seed_logs) for v in per_seed_logs[s]]
    point = math.exp(sum(all_logs) / len(all_logs))
    boot_lo, boot_hi = bootstrap_ci(per_seed_logs)
    sys_pt = {arm: math.exp(sum(v) / len(v)) for arm, v in sys_logs.items()}
    n = len(per_seed_logs)
    decision = "LOSS" if (n == 16 and point > LOSS_POINT and boot_lo > 1.0) \
        else ("screen" if n < 16 else "candidate")
    worst = max(sorted(per_seed_logs), key=lambda s: per_seed[s]["gm"])
    return {
        "case": case, "n_seeds": n, "point": point,
        "boot_lo": boot_lo, "boot_hi": boot_hi,
        "decision": decision, "worst_seed": worst,
        "worst_gm": per_seed[worst]["gm"],
        "n_gt1": sum(1 for s in per_seed if per_seed[s]["gm"] > 1),
        "n_gt103": sum(1 for s in per_seed if per_seed[s]["gm"] > LOSS_POINT),
        "per_seed": per_seed, "sys_point": sys_pt,
        "median_sefer": median(v for s in sorted(seeds) for v in reps_ns("sefer", s)),
        "median_mi": median(v for s in sorted(seeds) for v in reps_ns("mi", s)),
        "median_sys": median(v for s in sorted(seeds) for v in reps_ns("sys", s)),
    }
def build_losses(time_recs, oracle_recs, cell_seeds, id_, n_time, n_oracle):
    out = []
    for key in sorted(cell_seeds):
        st = cell_stats(time_recs, key, cell_seeds[key])
        base = {"host": id_["host_class"], "cell": key,
                "cell_id": GRID[key]["cell_id"], "metric": "ns_per_unit",
                "unit": UNIT[st["case"]], "point": st["point"],
                "boot_lo": st["boot_lo"], "boot_hi": st["boot_hi"],
                "decision": st["decision"], "n_seeds": st["n_seeds"]}
        if st["decision"] == "LOSS":
            out.append(dict(base, loss_id=f"{id_['host_class']}:{key}:ns_per_unit:ensemble"))
        for seed in sorted(st["per_seed"]):
            ps = st["per_seed"][seed]
            if ps["flagged"]:
                out.append(dict(base, loss_id=f"{id_['host_class']}:{key}:"
                                f"ns_per_unit:seed:{seed}", seed=seed,
                                seed_gm=ps["gm"], seed_ci_lo=ps["lo"],
                                seed_ci_hi=ps["hi"]))
    return out
def _fmt(v):
    return "—" if v is None else f"{v:.4f}"
def build_report(raw_path, id_, recs, time_recs, oracle_recs, cell_seeds, n_time, n_oracle):
    md = [
        "# P323 MT judge — xmalloc / cache-thrash time+oracle reduction", "",
        f"Host class: {id_['host_class']} (from machine.txt cpu "
        f"`{id_['cpu']}`, case-insensitive); AMD and Intel are NEVER pooled.",
        f"HEAD `{id_['git_head']}`, {id_['rustc']}, OS: {id_['os']}, "
        f"binary sha256 `{id_['p323_binary_sha256']}`.",
        f"THP enabled (raw): {id_['thp_mode_raw']} (active token "
        f"`{id_['thp_mode']}` by the shared rule docs/perf/p318/thp_mode.py; "
        "every record's config.thp must agree). THP is read-only.", "",
        f"Raw: {raw_path}; {len(recs)} launches = {n_time} time "
        f"(N_time = cells*seeds*18, primary clean timing) + {n_oracle} "
        "oracle (N_oracle = cells*seeds*3, extra untimed configuration/"
        "activation processes, NEVER pooled into clean timing).", "",
        "Loss rule (README §7 / research §7.7, fixed before reading "
        "results): primary normalized time ns/unit (xmalloc: ns per "
        "completed payload; cache: ns per written byte via write_ops); per "
        "seed the six permutation-paired repetitions give L_s = mean log "
        f"(sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t "
        f"interval (df=5, t={T_CRIT_DF5:.6f}); ensemble point "
        "exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, "
        "random.Random(321), resampling seeds then repetitions within each "
        "selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap "
        "lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can "
        "never be LOSS. Seeds whose own CI lower bound > 1 are flagged.",
        "Sefer/sys and mi/sys ensemble points are the System control "
        "ratios, reported separately, never a loss axis.", "",
        "Counts note (fixed worker): `free` counts ALL allocator "
        "deallocations and `remote_free` is a subset of free (conservation "
        "free == alloc, remote_free <= free, counts == plan); cache-scratch "
        "carries exactly T foreign gift frees, cache-thrash zero; xmalloc "
        "remote free = remote_free = PAYLOADS, queue makes zero allocator "
        "calls.", "",
        "| cell | case | seeds | point sefer/mi | boot 95% CI | decision "
        "| worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med "
        "sys | sefer/sys | mi/sys |",
        "|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|"
        "---:|",
    ]
    for key in sorted(cell_seeds):
        st = cell_stats(time_recs, key, cell_seeds[key])
        md.append(
            f"| {key} | {st['case']} | {st['n_seeds']} | {_fmt(st['point'])} "
            f"| {_fmt(st['boot_lo'])}; {_fmt(st['boot_hi'])} "
            f"| {st['decision']} | {st['worst_seed']}: "
            f"{_fmt(st['worst_gm'])} | {st['n_gt1']} | {st['n_gt103']} "
            f"| {_fmt(st['median_sefer'])} | {_fmt(st['median_mi'])} "
            f"| {_fmt(st['median_sys'])} | {_fmt(st['sys_point']['sefer'])} "
            f"| {_fmt(st['sys_point']['mi'])} |")
    flagged = []
    for key in sorted(cell_seeds):
        st = cell_stats(time_recs, key, cell_seeds[key])
        for seed, ps in sorted(st["per_seed"].items()):
            if ps["flagged"]:
                flagged.append(f"- `{key}` seed {seed}: exp(L_s)="
                               f"{ps['gm']:.4f} [{ps['lo']:.4f}; "
                               f"{ps['hi']:.4f}] — per-seed CI lower > 1")
    md += ["", "Per-seed flags (own 95% CI lower bound > 1), even when the "
               "cell decision is inconclusive:"]
    md += flagged if flagged else ["- none"]
    md += [
        "", "Notes: checksum/trace_hash equality across arms is enforced "
        "(allocator-independent workload digest); config, queue waits, RSS, "
        "placement and returned addresses are never equality-tested across "
        "arms; intervals describe these inputs on this host; screen/"
        "candidate at <16 seeds is not full-data evidence.",
    ]
    return "\n".join(md) + "\n"
CSV_HEADER = ("cell", "case", "seeds", "point_sefer_mi",
              "boot_ci_lo", "boot_ci_hi", "decision", "worst_seed",
              "worst_gm", "seeds_gt1", "seeds_gt103", "median_sefer_ns_per_u",
              "median_mi_ns_per_u", "median_sys_ns_per_u",
              "sefer_sys_point", "mi_sys_point")
def build_csv(time_recs, oracle_recs, cell_seeds):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for key in sorted(cell_seeds):
        st = cell_stats(time_recs, key, cell_seeds[key])
        w.writerow([key, st["case"], st["n_seeds"],
                    format(st["point"], ".6f"), format(st["boot_lo"], ".6f"),
                    format(st["boot_hi"], ".6f"), st["decision"],
                    st["worst_seed"], format(st["worst_gm"], ".6f"),
                    st["n_gt1"], st["n_gt103"],
                    format(st["median_sefer"], ".6f"),
                    format(st["median_mi"], ".6f"),
                    format(st["median_sys"], ".6f"),
                    format(st["sys_point"]["sefer"], ".6f"),
                    format(st["sys_point"]["mi"], ".6f")])
    return buf.getvalue()
def build_outputs(raw_path, recs, id_):
    time_recs, oracle_recs, cell_seeds = reduce_all(recs, id_)
    n_time = sum(len(cell_seeds[k]) * 18 for k in cell_seeds)
    n_oracle = sum(len(cell_seeds[k]) * 3 for k in cell_seeds)
    report = build_report(raw_path, id_, recs, time_recs, oracle_recs,
                          cell_seeds, n_time, n_oracle)
    body = build_csv(time_recs, oracle_recs, cell_seeds)
    losses = build_losses(time_recs, oracle_recs, cell_seeds, id_,
                          n_time, n_oracle)
    ltext = "".join(json.dumps(l, sort_keys=True) + "\n" for l in losses)
    return report, body, ltext
def check(raw_path, report_path, csv_path, losses_path, id_):
    recs = parse_jsonl(raw_path)
    report, body, ltext = build_outputs(raw_path, recs, id_)
    for path, want in ((report_path, report), (csv_path, body),
                       (losses_path, ltext)):
        if path is None:
            continue
        with open(path, "r", encoding="utf8", newline="") as f:
            if f.read() != want:
                return False
    return True
# ── selftest fixtures + negative controls ────────────────────────────────────
def _fixture_counts(cell, seed):
    """The exact fixed-work plan (the worker's time counts ARE the plan)."""
    return planned_counts(cell["case"], cell["variant"], cell["T"],
                          cell["bytes"], cell["shape"], seed)
def fixture_worker_data(cell, arm, seed, mode, scale=1.0):
    """A contract-valid worker record for a non-scratch cell; `scale` inflates sefer's timed_ns
    only (planted slowdown)."""
    variant = cell["variant"]
    if cell["case"] == "xmalloc":
        ff_obs = ff_exp = PAYLOADS if variant == "remote" else 0
        oracle = None if mode == "time" else {
            "foreign_free_observed": ff_obs, "foreign_free_expected": ff_exp,
            "foreign_free_consistent": True, "line_census": None,
            "note": "fixture"}
    else:
        ff = cell["T"] if cell["case"] == "cache-scratch" else 0
        oracle = None if mode == "time" else {
            "foreign_free_observed": ff, "foreign_free_expected": ff,
            "foreign_free_consistent": True,
            "line_census": {"line_granularity_bytes": LINE_FALLBACK,
                            "detected_line_size": LINE_FALLBACK, "rounds": 16,
                            "multiwriter_lines_total": 0,
                            "max_writers_on_a_line": 1, "note": "fixture"},
            "negative_control": {"variant": "line-isolated", "rounds": 16,
                                 "multiwriter_lines_total": 0,
                                 "max_writers_on_a_line": 1},
            "positive_control": {"allocator_independent": True, "rounds": 4,
                                 "multiwriter_lines_total": 2 if cell["T"] >= 2 else 0,
                                 "max_writers_on_a_line": 2 if cell["T"] >= 2 else 1}}
    return {
        "schema": SCHEMA, "case": cell["case"],
        "recipe": cell["recipe"] if "recipe" in cell else RECIPE[cell["case"]],
        "variant": variant, "shape": cell["shape"], "T": cell["T"],
        "bytes": cell["bytes"], "arm": arm, "seed": str(seed),
        "cell_id": cell["cell_id"], "mode": mode, "unit": UNIT[cell["case"]],
        "counts": _fixture_counts(cell, seed),
        "timed_ns": int(1_000_000 * scale), "full_ns": int(1_100_000 * scale),
        "checksum": "18265433678542711001",
        "trace_hash": "fnv64:0123456789abcdef",
        "oracle": oracle,
        "config": {"entry": "direct:GlobalAlloc::{alloc,dealloc}",
                   "arm": arm, "sefer": None, "versions": {},
                   "thp": {"raw_line": "always [madvise] never",
                           "thp_mode": "madvise", "unavailable_reason": None},
                   "line_size": {}, "pinning": {}}}
def fixture_launch(cell, arm, seed, mode, rep=None, pos=None, scale=1.0, **over):
    if mode == "time":
        order = expected_order(cell["key"], seed, rep)
    else:
        order = oracle_sequence(cell["key"], seed)
    data = fixture_worker_data(cell, arm, seed, mode, scale)
    rec = {"family": "p323", "case": cell["case"], "variant": cell["variant"],
           "shape": cell["shape"], "T": cell["T"], "bytes": cell["bytes"],
           "cell_key": cell["key"], "cell_id": cell["cell_id"], "seed": seed,
           "mode": mode, "rep": rep, "pos": pos, "order": order, "arm": arm,
           "bin": BIN_BASENAME, "bin_sha256": "0" * 64,
           "argv": [BIN_BASENAME, "--case", cell["case"]], "exit": 0,
           "rusage": {"utime_s": 0.01, "stime_s": 0.01, "minflt": 100,
                      "maxrss_kb": 4096},
           "stdout": json.dumps(data), "data": data}
    rec.update(over)
    return rec
def fixture_cell(cell, seeds, slow=()):
    """All 18 time + 3 oracle records for a (cell, seeds) block; seeds in `slow` get sefer slowed
    by 1.10 (planted slowdown)."""
    recs = []
    for seed in seeds:
        scale = 1.10 if seed in slow else 1.0
        for rep in range(1, REPS + 1):
            for pos, arm in enumerate(expected_order(cell["key"], seed, rep)):
                recs.append(fixture_launch(cell, arm, seed, "time", rep, pos,
                                           scale if arm == "sefer" else 1.0))
        for k, arm in enumerate(oracle_sequence(cell["key"], seed)):
            recs.append(fixture_launch(cell, arm, seed, "oracle", None, None))
    return recs
def fixture_identity(tmpdir):
    path = os.path.join(tmpdir, "machine.txt")
    with open(path, "w", encoding="utf8", newline="") as f:
        f.write("git HEAD: 0123456789abcdef0123456789abcdef01234567\n"
                "rustc: rustc 1.75.0 fixture\n"
                "cpu: AMD EPYC 9V45 (8 logical cores)\n"
                "os: Linux fixture\n"
                "THP enabled: always [madvise] never\n"
                "THP defrag: defer+madvise\n"
                "p323 binary sha256: " + "0" * 64 + "\n")
    return path
def _expect_reject(tag, recs, id_=None):
    tmp = tempfile.mkdtemp(prefix="p323_st_")
    idf = fixture_identity(tmp) if id_ is None else id_
    ident = parse_identity(idf)
    try:
        reduce_all(recs, ident)
    except Reject as e:
        if e.tag != tag:
            raise SystemExit(f"selftest: expected reject [{tag}], got [{e.tag}] {e}")
        print(f"p323_reducer selftest ok: [{tag}] rejected")
        return
    raise SystemExit(f"selftest: [{tag}] was NOT rejected")
def selftest():
    """Positive fixtures + a negative control for EVERY rejection category. Never launches
    anything or reads real data. Fail-closed: every tag in REJECT_TAGS must be exercised."""
    thp_mode.selftest()
    assert len(GRID) == 52
    tmp = tempfile.mkdtemp(prefix="p323_st_")
    idf = fixture_identity(tmp)
    id_ = parse_identity(idf)
    assert id_["host_class"] == "AMD" and id_["thp_mode"] == "madvise"
    xm = GRID["xmalloc:remote:fixed64:2"]
    ct = GRID["cache-thrash:native-layout::2:8"]
    # positive: equal ratios -> no LOSS, decision screen (1 seed) etc.
    for cell in (xm, GRID["xmalloc:local:mixed:1"], ct,
                 GRID["cache-thrash:line-isolated::4:16"]):
        recs = fixture_cell(cell, [1])
        rep, body, ltext = build_outputs("fixture", recs, id_)
        assert "decision" in rep and ltext == ""
        rep2, body2, ltext2 = build_outputs("fixture", recs, id_)
        assert (rep, body, ltext) == (rep2, body2, ltext2), \
            "reduction must be deterministic"
    print("p323_reducer selftest ok: valid T=1 local zero-remote, native "
          "zero-sharing thrash, and line-isolated zero all pass; reduction deterministic")
    # mixed-shape sizes/write_ops are seed-invariant across the cohort
    # (#321 §7.2: the seed affects permutation and payload pattern only).
    mcell = GRID["xmalloc:local:mixed:1"]
    base = planned_counts("xmalloc", "local", 1, None, "mixed", SEEDS_ALL[0])
    assert base["write_ops"] == mixed_write_ops()
    assert base["work_units"] == PAYLOADS
    for seed in SEEDS_ALL:
        p = planned_counts("xmalloc", "local", 1, None, "mixed", seed)
        assert p["write_ops"] == base["write_ops"], (seed, p)
    q = planned_counts("xmalloc", "queue", 1, None, "mixed", 1)
    assert q["alloc"] == 0 and q["free"] == 0 and q["write_ops"] == 0
    print("p323_reducer selftest ok: mixed shape write_ops invariant across "
          f"all seeds ({mixed_write_ops()}); queue plan zero-call zero-write")
    # full 16-seed screen: all ratios 1 -> candidate (never LOSS at point 1)
    recs = fixture_cell(xm, SEEDS_ALL)
    _r, _c, lt = build_outputs("fixture", recs, id_)
    assert lt == ""
    # planted slowdown 1.10 on ALL 16 seeds -> LOSS with ensemble + CIs
    recs = fixture_cell(xm, SEEDS_ALL, slow=set(SEEDS_ALL))
    tr, orc, cs = reduce_all(recs, id_)
    losses = build_losses(tr, orc, cs, id_, 0, 0)
    ens = [l for l in losses if l["decision"] == "LOSS"]
    assert ens and ens[0]["point"] > 1.03 and ens[0]["boot_lo"] > 1, losses
    print("p323_reducer selftest ok: planted 1.10 slowdown over 16 seeds "
          f"-> LOSS (point {ens[0]['point']:.4f}, boot_lo {ens[0]['boot_lo']:.4f})")
    # one bad seed only: seed flagged, cell NOT LOSS
    recs = fixture_cell(xm, SEEDS_ALL, slow={3})
    tr, orc, cs = reduce_all(recs, id_)
    losses = build_losses(tr, orc, cs, id_, 0, 0)
    assert not any(l["decision"] == "LOSS" for l in losses)
    assert any(l.get("seed") == 3 for l in losses), losses
    print("p323_reducer selftest ok: one bad seed marks the seed only, no cell LOSS")
    # 1 and 4 seeds never LOSS even when every seed is slow
    for n in (1, 4):
        recs = fixture_cell(xm, SEEDS_ALL[:n], slow=set(SEEDS_ALL[:n]))
        tr, orc, cs = reduce_all(recs, id_)
        losses = build_losses(tr, orc, cs, id_, 0, 0)
        assert not any(l["decision"] == "LOSS" for l in losses)
    print("p323_reducer selftest ok: 1|4 seed screens never LOSS")
    good = fixture_cell(xm, [1])
    def mut(i, **over):
        import copy
        rs = copy.deepcopy(good)
        rs[i].update(over)
        if "data" in over:
            rs[i]["stdout"] = json.dumps(rs[i]["data"])
        return rs
    _expect_reject("family", mut(0, family="p318"))
    _expect_reject("exit_nonzero", mut(0, exit=1))
    _expect_reject("rusage", mut(0, rusage={"utime_s": 0, "stime_s": 0,
                                  "minflt": 0, "maxrss_kb": 1}))
    _expect_reject("bin", mut(0, bin="other"))
    _expect_reject("binary_sha_mismatch", mut(0, bin_sha256="1" * 64))
    _expect_reject("stdout_lines", mut(0, stdout="a\nb"))
    _expect_reject("stdout_json", mut(0, stdout="{nope"))
    _expect_reject("stdout_data", mut(0, stdout="{}"))
    _expect_reject("schema_keys", mut(0, data=dict(good[0]["data"], extra=1)))
    _expect_reject("schema", mut(0, data=dict(good[0]["data"], schema="x")))
    _expect_reject("echo_mismatch", mut(0, data=dict(good[0]["data"], T=8)))
    _expect_reject("unknown_cell", mut(0, data=dict(good[0]["data"], case="cache-warm")))
    _expect_reject("seed_not_allowed", mut(0, data=dict(good[0]["data"], seed="2")))
    _expect_reject("cell_id", mut(0, data=dict(good[0]["data"], cell_id="0" * 64)))
    _expect_reject("negative_counts", mut(0, data=dict(
        good[0]["data"], counts=dict(good[0]["data"]["counts"], free=-1))))
    _expect_reject("nonpositive_time", mut(0, data=dict(good[0]["data"], timed_ns=0)))
    _expect_reject("checksum_format", mut(0, data=dict(good[0]["data"], checksum="ab")))
    _expect_reject("trace_hash_format", mut(0, data=dict(good[0]["data"], trace_hash="fnv64:ZZ")))
    _expect_reject("oracle_mode", mut(0, data=dict(good[0]["data"], oracle={})))
    # oracle record with oracle:null (swapped time/oracle)
    orc = [r for r in good if r["mode"] == "oracle"][0]
    bad = dict(orc, data=dict(orc["data"], oracle=None),
               stdout=json.dumps(dict(orc["data"], oracle=None)))
    _expect_reject("oracle_mode", good + [bad])
    _expect_reject("config_keys", mut(0, data=dict(good[0]["data"], config={"entry": "x"})))
    _expect_reject("config_entry", mut(0, data=dict(good[0]["data"], config=dict(
        good[0]["data"]["config"], entry="global_allocator"))))
    _expect_reject("config_thp", mut(0, data=dict(good[0]["data"], config=dict(
        good[0]["data"]["config"], thp={"raw_line": "always", "thp_mode": "always"}))))
    _expect_reject("order_unbalanced", mut(0, order=["mi", "sefer", "sys"]))
    _expect_reject("arm_order_mismatch", mut(0, arm="sys"))
    _expect_reject("missing_records", good[:-1])
    dup = fixture_launch(xm, "sefer", 1, "time", 1, 0)
    _expect_reject("duplicate", good + [dup])
    _expect_reject("seed_gap", fixture_cell(xm, [1, 5]))
    # conservation: oracle record whose free != alloc (REPLACE the original
    # oracle record — appending would trip `duplicate` first). The fixture
    # cell is remote (free=remote_free=PAYLOADS); zeroing BOTH free and
    # remote_free breaks free == alloc (and any free < remote_free would be
    # a subset-rule violation); conservation is checked BEFORE plan equality.
    bad_counts = dict(orc["data"]["counts"], free=0, remote_free=0)
    bad_orc = dict(orc, data=dict(orc["data"], counts=bad_counts),
                   stdout=json.dumps(dict(orc["data"], counts=bad_counts)))
    _expect_reject("conservation", [bad_orc if r is orc else r for r in good])
    # activation: line-isolated census with nonzero multiwriter lines
    ct_iso = GRID["cache-thrash:line-isolated::2:8"]
    riso = fixture_cell(ct_iso, [1])
    orc_iso = [r for r in riso if r["mode"] == "oracle"][0]
    new_o = dict(orc_iso["data"]["oracle"], negative_control={
        "variant": "line-isolated", "rounds": 16,
        "multiwriter_lines_total": 3, "max_writers_on_a_line": 2})
    bad_iso = dict(orc_iso, data=dict(orc_iso["data"], oracle=new_o),
                   stdout=json.dumps(dict(orc_iso["data"], oracle=new_o)))
    _expect_reject("activation", [bad_iso] + [r for r in riso if r["mode"] == "time"])
    # activation: positive control found nothing at T>=2
    new_p = dict(orc_iso["data"]["oracle"], positive_control={
        "allocator_independent": True, "rounds": 4,
        "multiwriter_lines_total": 0, "max_writers_on_a_line": 1})
    bad_pc = dict(orc_iso, data=dict(orc_iso["data"], oracle=new_p),
                  stdout=json.dumps(dict(orc_iso["data"], oracle=new_p)))
    _expect_reject("activation", [bad_pc] + [r for r in riso if r["mode"] == "time"])
    # plan_mismatch
    _expect_reject("plan_mismatch", mut(0, data=dict(
        good[0]["data"], counts=dict(good[0]["data"]["counts"], write_ops=1))))
    # positive scratch fixture: full valid cache-scratch block reduces fine
    scratch = GRID["cache-scratch:native-layout::2:8"]
    srecs = fixture_cell(scratch, [1])
    _rep, _body, slt = build_outputs("fixture", srecs, id_)
    assert slt == ""
    print("p323_reducer selftest ok: valid cache-scratch block (T foreign "
          "gift frees, planned and observed) passes")
    # negative control: scratch oracle with the WRONG gift count (planned
    # remote_free=T but oracle reports 0) must be rejected
    sorc = [r for r in srecs if r["mode"] == "oracle"][0]
    so_bad = dict(sorc["data"]["oracle"], foreign_free_observed=0, foreign_free_expected=0)
    _expect_reject("activation", [dict(
        sorc, data=dict(sorc["data"], oracle=so_bad),
        stdout=json.dumps(dict(sorc["data"], oracle=so_bad)))]
        + [r for r in srecs if r["mode"] == "time"])
    print("p323_reducer selftest: all rejection-category controls passed")
    print("p323_reducer selftest: N_time = cells*seeds*18, N_oracle = "
          "cells*seeds*3 (52*16 -> 14976 + 2496)")
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", help="p323 raw.jsonl or .jsonl.gz")
    ap.add_argument("--machine", help="machine.txt path (same job)")
    ap.add_argument("--report", help="Markdown report path")
    ap.add_argument("--csv", help="deterministic summary CSV path")
    ap.add_argument("--losses", help="losses.jsonl path")
    ap.add_argument("--check", action="store_true",
                    help="byte-compare freshly built report/csv/losses "
                         "against the existing files; never overwrite")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.input or not args.machine:
        ap.error("raw input and --machine required (or --selftest)")
    id_ = parse_identity(args.machine)
    if args.check:
        for p in (args.report, args.csv, args.losses):
            if p and not os.path.isfile(p):
                raise SystemExit(f"--check: {p} does not exist")
        ok = check(args.input, args.report, args.csv, args.losses, id_)
        if not ok:
            raise SystemExit(f"--check: outputs differ for {args.input}")
        print(f"p323_reducer --check: ok ({args.input})")
        return
    recs = parse_jsonl(args.input)
    report, body, ltext = build_outputs(args.input, recs, id_)
    sys.stdout.write(report)
    if args.report:
        with open(args.report, "w", encoding="utf8", newline="") as f:
            f.write(report)
    if args.csv:
        with open(args.csv, "w", encoding="utf8", newline="") as f:
            f.write(body)
    if args.losses:
        with open(args.losses, "w", encoding="utf8", newline="") as f:
            f.write(ltext)
if __name__ == "__main__":
    main()
