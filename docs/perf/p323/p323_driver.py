#!/usr/bin/env python3
"""P323 MT judge CI-only launch driver (docs/perf/p323/README.md §4, §9).

Cargo-free, git-free, dependency-free: the driver only posix_spawn/wait4s the
already-built `p321_mt_judge` binary and appends strict JSONL records to
`--out`, flushed line by line so FILE ORDER IS THE ACTUAL LAUNCH ORDER. All
processes run strictly ONE AT A TIME (sequential, never concurrent).

Grid (52 cells, README §1):
  xmalloc        16 cells: shapes fixed64|mixed x (remote/local/queue at
                 T=2,4  plus  local/queue at T=1; remote is INVALID at T=1)
  cache-scratch  18 cells: native-layout|line-isolated x T=1,2,4 x bytes 1,8,16
  cache-thrash   18 cells: same axes as cache-scratch

Seeds: `--seeds 1|4|16` selects the FIRST n odd seeds of 1,3,5,...,31.
Schedule per (cell, seed): the SIX permutations of (sefer,mi,sys) run once
each across reps 1..6 (rep r uses permutation (rot+r-1) % 6 where rot is a
deterministic sha256-derived offset from cell+seed), so every arm occupies
every position exactly twice per cell/seed. After the 18 clean time launches,
ONE untimed oracle-mode process per arm (3 launches) runs in the same
deterministically rotated arm sequence, kept separate from clean time.
  N_time  = cells * seeds * 18   (52 * 16 * 18 = 14,976 at full grid)
  N_oracle= cells * seeds * 3    (52 * 16 * 3  =  2,496 at full grid)

Cell identity (README §2): cell_id = sha256 over the canonical JSON parameter
map (json.dumps, sort_keys=True, separators=(",",":"), ensure_ascii=True,
UTF-8 bytes), including the immutable recipe revision and fixed workload
parameters. The map is exported by `canonical_map()` / `grid_cells()` here and
recomputed independently by p323_reducer.py; the driver passes `--cell-id` and
the worker validates and echoes it.

COUNTS SEMANTICS (fixed Rust worker, enabled.rs planned_counts:878-903 and
oracle asserts:961-975): `counts.free` counts EVERY allocator deallocation;
`counts.remote_free` is a SUBSET of free (never added on top: conservation is
free == alloc and remote_free <= free). Cache-scratch coordinator gift
deallocs by role-distinct workers count as free += T AND remote_free += T
(planned and observed); cache-thrash has remote_free = 0. xmalloc remote has
free = remote_free = PAYLOADS; local free = PAYLOADS, remote = 0; queue makes
zero allocator calls. Time-mode counts EQUAL the fixed-work plan; oracle-mode
counts must equal it too.

Worker stdout contract (exactly ONE JSON line, schema `p321/1`; diagnostics
to stderr): fields schema, case, recipe, variant, shape (null for cache),
T, bytes (null for xmalloc), arm, seed (DECIMAL STRING), cell_id (64 lowercase
hex), mode, unit, counts{alloc,free,remote_free,write_ops,work_units},
timed_ns, full_ns, checksum (decimal string), trace_hash ("fnv64:"+16 hex),
oracle (null in time mode; object in oracle mode), config (arm version/config
readback incl. THP raw line + token; unavailable values null WITH reason,
never fabricated zero). The driver wraps each worker line with identity:
family, cell key/params, seed, mode, rep/pos/order (time) or oracle sequence,
arm, bin (BASENAME only; the absolute path lives in machine.txt/--bin),
bin_sha256, actual argv, exit, wait4 rusage, raw stdout and the parsed `data`.

THP is READ-ONLY everywhere. When `--machine machine.txt` is given, the
machine's `cpu:` class (AMD vs Intel, case-insensitive) is derived and, if
`--host` was requested, must MATCH it (host input can never override machine
evidence). The raw `THP enabled:` line and its bracketed ACTIVE token are
parsed by the ONE shared strict rule docs/perf/p318/thp_mode.py; the driver
never changes THP and never writes sysfs.

usage:
  p323_driver.py --selftest                       # no child launches
  p323_driver.py --bin /abs/p321_mt_judge --out raw.jsonl
                  [--cases xmalloc,cache-scratch,cache-thrash]
                  [--seeds 1|4|16] [--reps 6] [--arms sefer,mi,sys]
                  [--modes time,oracle] [--cells KEY[,KEY...]]
                  [--host amd|intel] [--machine machine.txt]
`--cells` shards by WHOLE cells (cell key `case:variant:shape:T:bytes` or the
64-hex cell_id); a cell's seeds and repetitions are never split.
"""
import argparse
import hashlib
import itertools
import json
import os
import signal
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), os.pardir, "p318"))
import thp_mode  # ONE shared THP raw-line parsing rule (no local re-parse)

ARMS = ("sefer", "mi", "sys")
REPS = 6
SEEDS_ALL = tuple(range(1, 32, 2))              # 1,3,...,31
BATCH = 256
BATCHES = 1024
PAYLOADS = 262144
LANE_CAP = 8
ROUNDS = 1024
LINE_FALLBACK = 64
SCHEMA = "p321/1"
BIN_BASENAME = "p321_mt_judge"
WORKER_KEYS = ("schema", "case", "recipe", "variant", "shape", "T", "bytes",
               "arm", "seed", "cell_id", "mode", "unit", "counts", "timed_ns",
               "full_ns", "checksum", "trace_hash", "oracle", "config")
COUNT_KEYS = ("alloc", "free", "remote_free", "write_ops", "work_units")
UNIT = {"xmalloc": "completed_payload",
        "cache-scratch": "worker_replacement_cycle",
        "cache-thrash": "worker_replacement_cycle"}
RECIPE = {"xmalloc": "xfer-fixed-v1",
          "cache-scratch": "hoard-write-v1",
          "cache-thrash": "hoard-write-v1"}
MIXED_SIZES = (8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768,
               1024, 1536, 2048)
PERMS = tuple(itertools.permutations(ARMS))     # six, lex order


def canonical_json(obj):
    """The ONE canonical serialization: compact separators, sorted keys,
    ASCII-escaped, UTF-8 encoded (README §2). Shared definition with the
    reducer, which recomputes cell ids independently."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("utf-8")


def sweeps_for(threads):
    return max(1, 4096 // threads)


def canonical_map(case, variant, shape, threads, bytes_):
    """Canonical cell parameter map incl. the immutable recipe revision and
    the fixed workload parameters (README §2). Deterministic; no arm, seed,
    mode, repetition or host enters the cell identity."""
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


def grid_cells(cases=None):
    """The ordered 52-cell grid (README §1). Order is the canonical grid
    order: xmalloc shapes x (T2 remote,local,queue; T4 same; T1 local,queue),
    then cache-scratch and cache-thrash variants x T x bytes."""
    cases = list(cases) if cases else ["xmalloc", "cache-scratch",
                                       "cache-thrash"]
    cells = []
    for case in cases:
        if case == "xmalloc":
            for shape in ("fixed64", "mixed"):
                plan = [(2, "remote"), (2, "local"), (2, "queue"),
                        (4, "remote"), (4, "local"), (4, "queue"),
                        (1, "local"), (1, "queue")]
                for t, v in plan:
                    cells.append(_mk("xmalloc", v, shape, t, None))
        else:
            for v in ("native-layout", "line-isolated"):
                for t in (1, 2, 4):
                    for b in (1, 8, 16):
                        cells.append(_mk(case, v, None, t, b))
    return cells


def _mk(case, variant, shape, threads, bytes_):
    m = canonical_map(case, variant, shape, threads, bytes_)
    return {"key": cell_key(case, variant, shape, threads, bytes_),
            "case": case, "variant": variant, "shape": shape,
            "T": threads, "bytes": bytes_, "recipe": RECIPE[case],
            "unit": UNIT[case], "map": m,
            "cell_id": hashlib.sha256(canonical_json(m)).hexdigest()}


def find_cell(ident, cells):
    for c in cells:
        if ident in (c["key"], c["cell_id"]):
            return c
    return None


def rotation(cell_key_, seed):
    """Deterministic permutation offset from cell+seed (sha256-derived, so it
    is stable across processes and platforms; never Python's random hash)."""
    h = hashlib.sha256(f"{cell_key_}:{seed}".encode("ascii")).digest()
    return int.from_bytes(h[:8], "big") % 6


def expected_order(cell_key_, seed, rep):
    return list(PERMS[(rotation(cell_key_, seed) + rep - 1) % REPS])


def oracle_sequence(cell_key_, seed):
    r = rotation(cell_key_, seed)
    return [ARMS[(r + k) % 3] for k in range(3)]


def build_argv(exe, cell, arm, seed, mode):
    """Exact worker flag set/order (README §4): each applicable flag exactly
    once; --shape xmalloc-only, --bytes cache-only."""
    argv = [exe, "--case", cell["case"], "--variant", cell["variant"]]
    if cell["case"] == "xmalloc":
        argv += ["--shape", cell["shape"]]
    argv += ["--threads", str(cell["T"])]
    if cell["case"] != "xmalloc":
        argv += ["--bytes", str(cell["bytes"])]
    argv += ["--arm", arm, "--seed", str(seed), "--mode", mode,
             "--cell-id", cell["cell_id"]]
    return argv


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


LAUNCH_TIMEOUT_S = 120


def launch(argv, bin_sha):
    """One sequential posix_spawn/wait4 launch; captures stdout/stderr and
    rusage. Never runs children concurrently."""
    fd_out, p_out = tempfile.mkstemp(prefix="p323_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p323_err_")
    try:
        pid = os.posix_spawn(
            argv[0], argv, os.environ.copy(),
            file_actions=[
                (os.POSIX_SPAWN_OPEN, 1, p_out,
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
                (os.POSIX_SPAWN_OPEN, 2, p_err,
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
            ],
        )
        deadline = time.monotonic() + LAUNCH_TIMEOUT_S
        while True:
            wpid, status, ru = os.wait4(pid, os.WNOHANG)
            if wpid == pid:
                break
            if time.monotonic() > deadline:
                os.kill(pid, signal.SIGKILL)
                os.wait4(pid, 0)
                # a panicking worker thread leaves the others waiting forever: the child's stderr names the panic
                with open(p_err, "r", encoding="utf8", errors="replace") as f:
                    err_tail = f.read()[-3000:]
                raise SystemExit(f"p323_driver: child did not finish within {LAUNCH_TIMEOUT_S}s (hang or deadlock): {argv}\nchild stderr tail: {err_tail!r}")
            time.sleep(0.005)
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
        "family": "p323",
        "case": None, "variant": None, "shape": None, "T": None,
        "bytes": None, "cell_key": None, "cell_id": None,
        "seed": None, "mode": None, "rep": None, "pos": None,
        "order": None, "arm": None,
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


def _dec_str(v):
    return isinstance(v, str) and v.isdigit()


def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _pos_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def _num_pos(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and v > 0 and v != float("inf"))


def validate_worker(rec, cell, arm, seed, mode, where):
    """Strict per-launch validation against the README §4 contract: exit 0,
    ONE stdout JSON line whose parse is byte-equal to the nested `data`,
    exact key set, echoes of every requested parameter, decimal-string
    seed/checksum, trace_hash format, positive integer ns, non-negative
    counts, oracle null/dict per mode, config readback shape and THP
    raw/token (shared rule). Hard-exits on the first violation."""
    def die(msg):
        raise SystemExit(f"{where}: {msg}")

    if rec["exit"] != 0:
        die(f"exit {rec['exit']}: {rec.get('stderr', '')}")
    if rec["bin"] != BIN_BASENAME:
        die(f"bin basename {rec['bin']!r} != {BIN_BASENAME!r}")
    ru = rec["rusage"]
    if not (isinstance(ru, dict) and (_num_pos(ru["utime_s"])
                                      or _num_pos(ru["stime_s"]))
            and _nonneg_int(ru["minflt"]) and _pos_int(ru["maxrss_kb"])):
        die(f"bad wait4 rusage {ru!r}")
    lines = [l for l in rec["stdout"].splitlines() if l.strip()]
    if len(lines) != 1:
        die(f"expected exactly one stdout line, got {len(lines)}")
    try:
        data = json.loads(lines[0])
    except json.JSONDecodeError as e:
        die(f"stdout is not one JSON line: {e}")
    rec["data"] = data
    if not isinstance(data, dict) or set(data) != set(WORKER_KEYS):
        die(f"worker JSON keys must be exactly {WORKER_KEYS}, got "
            f"{sorted(data) if isinstance(data, dict) else data!r}")
    if data["schema"] != SCHEMA:
        die(f"schema {data['schema']!r} != {SCHEMA!r}")
    if data["case"] != cell["case"] or data["recipe"] != cell["recipe"] \
            or data["variant"] != cell["variant"] \
            or data["shape"] != cell["shape"] \
            or data["T"] != cell["T"] or data["bytes"] != cell["bytes"] \
            or data["arm"] != arm or data["mode"] != mode \
            or data["unit"] != cell["unit"]:
        die(f"echo mismatch: {data!r}")
    if not _dec_str(data["seed"]) or int(data["seed"]) != seed:
        die(f"seed must echo {seed} as a decimal string, got {data['seed']!r}")
    if data["cell_id"] != cell["cell_id"]:
        die(f"cell_id echo {data['cell_id']!r} != {cell['cell_id']!r}")
    c = data["counts"]
    if not isinstance(c, dict) or set(c) != set(COUNT_KEYS) \
            or not all(_nonneg_int(c[k]) for k in COUNT_KEYS):
        die(f"counts must be {{alloc,free,remote_free,write_ops,work_units}} "
            f"non-negative ints, got {c!r}")
    plan = planned_counts(cell, seed)
    if tuple(c[k] for k in COUNT_KEYS) != tuple(plan[k] for k in COUNT_KEYS):
        die(f"counts {c!r} != fixed-work plan {plan!r} (time counts ARE the "
            f"validated plan; oracle must equal it too)")
    if c["remote_free"] > c["free"]:
        die(f"remote_free {c['remote_free']} must be a subset of free "
            f"{c['free']} (never added on top)")
    if not _pos_int(data["timed_ns"]) or not _pos_int(data["full_ns"]):
        die(f"timed_ns/full_ns must be positive ints, got "
            f"{data['timed_ns']!r}/{data['full_ns']!r}")
    if not _dec_str(data["checksum"]):
        die(f"checksum must be a decimal string, got {data['checksum']!r}")
    th = data["trace_hash"]
    if not (isinstance(th, str) and th.startswith("fnv64:")
            and len(th) == 22
            and all(ch in "0123456789abcdef" for ch in th[6:])):
        die(f"trace_hash must be fnv64:+16 lowercase hex, got {th!r}")
    if mode == "time":
        if data["oracle"] is not None:
            die("oracle must be null in time mode")
    else:
        if not isinstance(data["oracle"], dict):
            die("oracle must be an object in oracle mode")
    cfg = data["config"]
    if not isinstance(cfg, dict) \
            or set(cfg) != {"entry", "arm", "sefer", "versions", "thp",
                            "line_size", "pinning"}:
        die(f"config must carry entry/arm/sefer/versions/thp/line_size/"
            f"pinning, got {cfg!r}")
    if cfg.get("arm") != arm:
        die(f"config.arm {cfg.get('arm')!r} != {arm!r}")
    thp = cfg.get("thp")
    if not isinstance(thp, dict) or not isinstance(thp.get("raw_line"), str) \
            or not thp["raw_line"]:
        die(f"config.thp must carry a non-null raw_line, got {thp!r}")
    try:
        tok = thp_mode.parse_thp_token(thp["raw_line"])
    except ValueError as e:
        die(f"config.thp raw_line: {e}")
    if thp.get("thp_mode") != tok:
        die(f"config.thp.thp_mode {thp.get('thp_mode')!r} != token {tok!r} "
            "parsed by the shared rule (docs/perf/p318/thp_mode.py)")
    if not isinstance(cfg.get("versions"), dict) \
            or not isinstance(cfg.get("line_size"), dict) \
            or not isinstance(cfg.get("pinning"), dict):
        die("config.versions/line_size/pinning must be objects")


def machine_cpu_class(path):
    """Derive the machine class from machine.txt's `cpu:` line,
    case-insensitively (README §8). Returns 'AMD'|'Intel'|None."""
    cpu = None
    with open(path, "r", encoding="utf8") as f:
        for line in f:
            m = line.rstrip("\n")
            if m.lower().startswith("cpu:"):
                cpu = m.split(":", 1)[1].strip()
                break
    if cpu is None:
        return None
    up = cpu.upper()
    if "AMD" in up:
        return "AMD"
    if "INTEL" in up:
        return "Intel"
    return None


def run(out_path, exe, cells, seeds, arms, modes):
    bin_sha = sha256_file(exe)
    n_time = n_oracle = 0
    exp_time = len(cells) * len(seeds) * REPS * len(arms)
    exp_oracle = len(cells) * len(seeds) * len(arms)
    with open(out_path, "w", encoding="utf8") as fo:
        for cell in cells:
            for seed in seeds:
                for rep in range(1, REPS + 1):
                    order = expected_order(cell["key"], seed, rep)
                    for pos, arm in enumerate(order):
                        mode = "time"
                        argv = build_argv(exe, cell, arm, seed, mode)
                        rec = launch(argv, bin_sha)
                        rec.update(case=cell["case"],
                                   variant=cell["variant"],
                                   shape=cell["shape"], T=cell["T"],
                                   bytes=cell["bytes"],
                                   cell_key=cell["key"],
                                   cell_id=cell["cell_id"], seed=seed,
                                   mode=mode, rep=rep, pos=pos,
                                   order=list(order), arm=arm)
                        validate_worker(rec, cell, arm, seed, mode,
                                        f"p323 {cell['key']} seed {seed} "
                                        f"rep {rep} pos {pos}")
                        fo.write(json.dumps(rec) + "\n")
                        fo.flush()
                        n_time += 1
                if "oracle" in modes:
                    for k, arm in enumerate(oracle_sequence(cell["key"],
                                                            seed)):
                        mode = "oracle"
                        argv = build_argv(exe, cell, arm, seed, mode)
                        rec = launch(argv, bin_sha)
                        rec.update(case=cell["case"],
                                   variant=cell["variant"],
                                   shape=cell["shape"], T=cell["T"],
                                   bytes=cell["bytes"],
                                   cell_key=cell["key"],
                                   cell_id=cell["cell_id"], seed=seed,
                                   mode=mode, rep=None, pos=None,
                                   order=oracle_sequence(cell["key"], seed),
                                   arm=arm, oracle_seq=k)
                        validate_worker(rec, cell, arm, seed, mode,
                                        f"p323 {cell['key']} seed {seed} "
                                        f"oracle {arm}")
                        fo.write(json.dumps(rec) + "\n")
                        fo.flush()
                        n_oracle += 1
            print(f"p323_driver: cell {cell['key']} done "
                  f"({n_time} time + {n_oracle} oracle launches so far)",
                  flush=True)
    print(f"p323_driver: wrote {out_path}: {n_time} time launches "
          f"(expected {exp_time}) + {n_oracle} oracle launches "
          f"(expected {exp_oracle}); cells={len(cells)} seeds={len(seeds)}")
    if n_time != exp_time or n_oracle != exp_oracle:
        raise SystemExit("launch count mismatch vs schedule")
    print("p323_driver: N_time = cells*seeds*18, N_oracle = cells*seeds*3 "
          "(README §1); oracle launches are extra, untimed configuration/"
          "activation processes and are NEVER pooled into clean timing.")


_MIXED_WRITE_OPS = None


def mixed_write_ops():
    """sum(min(size_of(id),128)) over all payload ids — the SAME splitmix64
    schedule as the worker (`size_of` in enabled.rs); seed-INDEPENDENT (#321
    §7.2: the seed affects permutation and payload pattern, never object
    size); cached (262144 iterations)."""
    global _MIXED_WRITE_OPS
    if _MIXED_WRITE_OPS is None:
        m = (1 << 64) - 1
        _MIXED_WRITE_OPS = 0
        for i in range(PAYLOADS):
            h = (0xA24BA5D85D5C1EED ^ ((i << 32) & m)) & m
            x = (h + 0x9E3779B97F4A7C15) & m
            z = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & m
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & m
            z ^= z >> 31
            sz = MIXED_SIZES[z % 17]
            _MIXED_WRITE_OPS += min(sz, 128)
    return _MIXED_WRITE_OPS


def planned_counts(cell, seed):
    """The fixed-work plan (mirrors the worker's `planned_counts`); time-mode
    counts must EQUAL it and oracle counts must equal it too. `seed` is kept
    for call-site compatibility; the plan itself is seed-independent."""
    if cell["case"] == "xmalloc":
        calls = 0 if cell["variant"] == "queue" else PAYLOADS
        writes = (0 if cell["variant"] == "queue" else
                  mixed_write_ops() if cell["shape"] == "mixed" else PAYLOADS * 64)
        return {"alloc": calls, "free": calls,
                "remote_free": PAYLOADS if cell["variant"] == "remote" else 0,
                "write_ops": writes, "work_units": PAYLOADS}
    cyc = cell["T"] * ROUNDS
    gifts = cell["T"] if cell["case"] == "cache-scratch" else 0
    return {"alloc": gifts + cyc, "free": gifts + cyc,
            "remote_free": cell["T"] if cell["case"] == "cache-scratch" else 0,
            "write_ops": cyc * cell["bytes"] * sweeps_for(cell["T"]),
            "work_units": cyc}


def _selftest_record(cell, arm, seed, mode, rep=1, pos=0):
    """One synthetic launch record whose worker JSON passes validate_worker.
    Never spawns anything."""
    counts = planned_counts(cell, seed)
    oracle = None
    if mode == "oracle":
        if cell["case"] == "xmalloc":
            ff = PAYLOADS if cell["variant"] == "remote" else 0
            oracle = {"foreign_free_observed": ff,
                      "foreign_free_expected": ff,
                      "foreign_free_consistent": True, "line_census": None,
                      "note": "fixture"}
        else:
            ff = cell["T"] if cell["case"] == "cache-scratch" else 0
            iso = cell["variant"] == "line-isolated"
            oracle = {
                "foreign_free_observed": ff, "foreign_free_expected": ff,
                "foreign_free_consistent": True,
                "line_census": {"line_granularity_bytes": LINE_FALLBACK,
                                "detected_line_size": LINE_FALLBACK,
                                "rounds": 16,
                                "multiwriter_lines_total": 0,
                                "max_writers_on_a_line": 1, "note": "fx"},
                "negative_control": {"variant": "line-isolated",
                                     "rounds": 16,
                                     "multiwriter_lines_total": 0,
                                     "max_writers_on_a_line": 1},
                "positive_control": {"allocator_independent": True,
                                     "rounds": 4,
                                     "multiwriter_lines_total":
                                     2 if cell["T"] >= 2 else 0,
                                     "max_writers_on_a_line":
                                     2 if cell["T"] >= 2 else 1},
            }
    data = {
        "schema": SCHEMA, "case": cell["case"], "recipe": cell["recipe"],
        "variant": cell["variant"], "shape": cell["shape"], "T": cell["T"],
        "bytes": cell["bytes"], "arm": arm, "seed": str(seed),
        "cell_id": cell["cell_id"], "mode": mode, "unit": cell["unit"],
        "counts": counts, "timed_ns": 1_000_000, "full_ns": 1_100_000,
        "checksum": "12345678901234567890",
        "trace_hash": "fnv64:" + "0123456789abcdef",
        "oracle": oracle,
        "config": {
            "entry": "direct:GlobalAlloc::{alloc,dealloc}", "arm": arm,
            "sefer": None, "versions": {}, "thp": {
                "raw_line": "always [madvise] never",
                "thp_mode": "madvise", "unavailable_reason": None},
            "line_size": {}, "pinning": {},
        },
    }
    rec = {
        "family": "p323", "case": cell["case"], "variant": cell["variant"],
        "shape": cell["shape"], "T": cell["T"], "bytes": cell["bytes"],
        "cell_key": cell["key"], "cell_id": cell["cell_id"], "seed": seed,
        "mode": mode, "rep": rep, "pos": pos,
        "order": expected_order(cell["key"], seed, rep), "arm": arm,
        "bin": BIN_BASENAME, "bin_sha256": "0" * 64,
        "argv": build_argv(BIN_BASENAME, cell, arm, seed, mode), "exit": 0,
        "rusage": {"utime_s": 0.001, "stime_s": 0.001, "minflt": 60,
                   "maxrss_kb": 4096},
        "stdout": json.dumps(data), "data": data,
    }
    return rec


def selftest():
    """Driver schema / identity / schedule selftest. NO child launches."""
    print("p323_driver selftest: thp_mode shared rule")
    thp_mode.selftest()
    grid = grid_cells()
    assert len(grid) == 52, f"grid must be 52 cells, got {len(grid)}"
    per_case = {}
    for c in grid:
        per_case[c["case"]] = per_case.get(c["case"], 0) + 1
    assert per_case == {"xmalloc": 16, "cache-scratch": 18,
                        "cache-thrash": 18}, per_case
    assert not find_cell("xmalloc:remote:fixed64:1", grid), \
        "xmalloc remote at T=1 must not exist"
    assert find_cell("xmalloc:local:fixed64:1", grid)
    ids = {c["cell_id"] for c in grid}
    assert len(ids) == 52, "cell ids must be unique"
    c0 = grid[0]
    assert c0["cell_id"] == hashlib.sha256(
        canonical_json(c0["map"])).hexdigest()
    assert json.loads(json.dumps(c0["map"])) == c0["map"]
    print(f"p323_driver selftest ok: 52 cells (16/18/18), canonical "
          f"cell_id of {c0['key']} = {c0['cell_id'][:16]}...")

    # schedule: rotation deterministic; six perms cover every arm twice in
    # every position; oracle sequence is a rotation of the arms.
    for cell in (grid[0], grid[20], grid[-1]):
        for seed in SEEDS_ALL[:2]:
            seen_pos = {a: {p: 0 for p in range(3)} for a in ARMS}
            for rep in range(1, REPS + 1):
                order = expected_order(cell["key"], seed, rep)
                assert rotation(cell["key"], seed) == \
                    rotation(cell["key"], seed)
                for pos, a in enumerate(order):
                    seen_pos[a][pos] += 1
                assert len(order) == 3 and set(order) == set(ARMS)
            for a in ARMS:
                for p in range(3):
                    assert seen_pos[a][p] == 2, (cell["key"], a, p)
            oseq = oracle_sequence(cell["key"], seed)
            assert sorted(oseq) == sorted(ARMS)
    print("p323_driver selftest ok: rotation deterministic, each arm twice "
          "in each position over 6 reps, oracle sequence is an arm rotation")

    # launch-count formulas (README §1)
    for n in (1, 4, 16):
        assert REPS * 3 * len(grid) * n == len(grid) * n * 18
    print(f"p323_driver selftest ok: N_time(52,16) = {52 * 16 * 18}, "
          f"N_oracle(52,16) = {52 * 16 * 3}")

    # mixed-shape sizes/write_ops are seed-invariant across the whole cohort
    # (#321 §7.2: the seed affects permutation and payload pattern only).
    for cell in grid:
        if cell["case"] == "xmalloc" and cell["shape"] == "mixed":
            base = planned_counts(cell, SEEDS_ALL[0])["write_ops"]
            assert base == mixed_write_ops()
            for seed in SEEDS_ALL:
                assert planned_counts(cell, seed)["write_ops"] == base
            break
    print("p323_driver selftest ok: mixed shape write_ops invariant across "
          f"all seeds (sum(min(size,128)) = {mixed_write_ops()})")

    for cell in (grid[0], grid[8], grid[20], grid[-1]):
        for mode in ("time", "oracle"):
            validate_worker(_selftest_record(cell, "mi", 1, mode),
                            cell, "mi", 1, mode, f"selftest {cell['key']}")
    print("p323_driver selftest ok: positive worker records validate for "
          "xmalloc (T1 local + remote) and both cache cases, time+oracle")

    def neg(name, cell, mode="time", **over):
        rec = _selftest_record(cell, "mi", 1, mode)
        rec["data"].update(over)  # mutate the worker JSON, not the wrapper
        rec["stdout"] = json.dumps(rec["data"])  # validator re-parses stdout
        try:
            validate_worker(rec, cell, "mi", 1, mode, f"selftest {name}")
        except SystemExit:
            print(f"p323_driver selftest ok: {name} rejected")
            return
        raise SystemExit(f"p323_driver selftest: {name} was NOT rejected")

    neg("schema wrong", grid[0], schema="p322/9")
    neg("case echo mismatch", grid[0], case="cache-thrash")
    neg("arm echo mismatch", grid[0], arm="sys")
    neg("oracle non-null in time mode", grid[0], oracle={})
    neg("oracle null in oracle mode", grid[0], mode="oracle", oracle=None)
    neg("timed_ns zero", grid[0], timed_ns=0)
    neg("checksum not decimal string", grid[0], checksum=12345)
    neg("trace_hash bad prefix", grid[0],
        trace_hash="sha256:0123456789abcdef")
    rec = _selftest_record(grid[0], "mi", 1, "time")
    rec["data"]["counts"]["free"] = -1
    rec["stdout"] = json.dumps(rec["data"])
    try:
        validate_worker(rec, grid[0], "mi", 1, "time", "selftest neg-count")
    except SystemExit:
        print("p323_driver selftest ok: negative count rejected")
    else:
        raise SystemExit("p323_driver selftest: negative count NOT rejected")
    rec = _selftest_record(grid[0], "mi", 1, "time")
    rec["data"]["seed"] = 1
    rec["stdout"] = json.dumps(rec["data"])
    try:
        validate_worker(rec, grid[0], "mi", 1, "time", "selftest seed-type")
    except SystemExit:
        print("p323_driver selftest ok: seed as int rejected")
    else:
        raise SystemExit("p323_driver selftest: seed-as-int NOT rejected")
    rec = _selftest_record(grid[0], "mi", 1, "time")
    rec["data"]["config"]["thp"]["thp_mode"] = "always"
    rec["stdout"] = json.dumps(rec["data"])
    try:
        validate_worker(rec, grid[0], "mi", 1, "time", "selftest thp-token")
    except SystemExit:
        print("p323_driver selftest ok: thp token not matching raw rejected")
    else:
        raise SystemExit("p323_driver selftest: thp mismatch NOT rejected")
    print("p323_driver selftest: all controls passed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", help="ABSOLUTE path to the p321_mt_judge binary")
    ap.add_argument("--out", help="raw JSONL output path")
    ap.add_argument("--cases", default="xmalloc,cache-scratch,cache-thrash",
                    help="comma list of cases to run")
    ap.add_argument("--seeds", type=int, default=16, choices=(1, 4, 16),
                    help="how many of the odd seeds 1,3,... to run")
    ap.add_argument("--reps", type=int, default=REPS)
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--modes", default="time,oracle")
    ap.add_argument("--cells", help="comma list of whole-cell keys or cell "
                                    "ids to shard by (never splits a cell)")
    ap.add_argument("--host", choices=("amd", "intel"),
                    help="requested host class; checked against machine.txt "
                         "when --machine is given")
    ap.add_argument("--machine", help="machine.txt path; cpu class is read "
                                      "case-insensitively (read-only)")
    ap.add_argument("--selftest", action="store_true",
                    help="schema/identity/schedule controls; no launches")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.bin or not args.out:
        ap.error("--bin and --out are required (or --selftest)")
    if not os.path.isabs(args.bin):
        raise SystemExit("--bin must be an ABSOLUTE path (README §4)")
    if not os.path.isfile(args.bin):
        raise SystemExit(f"{args.bin}: not a file")
    if args.reps != REPS:
        raise SystemExit(f"--reps must be {REPS} (six permutations)")
    arms = tuple(args.arms.split(","))
    modes = tuple(args.modes.split(","))
    if arms != ARMS or set(modes) - {"time", "oracle"}:
        raise SystemExit("--arms must be sefer,mi,sys and --modes a subset "
                         "of time,oracle")
    cases = args.cases.split(",")
    cells = grid_cells(cases)
    if args.cells:
        picked = []
        for ident in args.cells.split(","):
            c = find_cell(ident, cells)
            if c is None:
                raise SystemExit(f"--cells: unknown cell {ident!r}")
            picked.append(c)
        cells = picked
    seeds = SEEDS_ALL[:args.seeds]
    n_time = len(cells) * len(seeds) * REPS * len(arms)
    n_orc = len(cells) * len(seeds) * len(arms) \
        if "oracle" in modes else 0
    print(f"p323_driver: {len(cells)} whole cells x {len(seeds)} seeds "
          f"({','.join(map(str, seeds))}); planned N_time={n_time} "
          f"(cells*seeds*18), N_oracle={n_orc} (cells*seeds*3, extra untimed "
          "launches, excluded from clean timing); full-grid estimate at 16 "
          f"seeds would be {52 * 16 * 18}+{52 * 16 * 3}; shard share = "
          f"{(len(cells) * len(seeds) * 21)} launches "
          "(whole cells only).")
    if args.machine:
        cls = machine_cpu_class(args.machine)
        if cls is None:
            raise SystemExit(f"{args.machine}: cpu line is neither AMD nor "
                             "Intel (case-insensitive)")
        if args.host and cls != args.host.capitalize():
            raise SystemExit(f"{args.machine}: machine class {cls} does not "
                             f"match requested --host {args.host}")
        print(f"p323_driver: machine class {cls} (read-only check)")
    run(args.out, args.bin, cells, seeds, arms, modes)


if __name__ == "__main__":
    main()
