#!/usr/bin/env python3
"""P313 fault-probe paired reducer. Cargo-free, dependency-free: reads only
the raw JSONL (raw or gzip-compressed, from .github/p313/p313_driver.py via
posix_spawn/wait4) and the machine.txt identity file sitting next to it
(written by the p313 slot of .github/workflows/g1-leafpool-paired.yml).
Never invokes cargo/git, never touches git state.

machine.txt contract (line-based, `Key: value`):
  git HEAD: <sha>
  rustc: <version>
  cpu: <model> (<n> logical cores)
  os: <uname>
  THP enabled: always [madvise] never     # active mode MUST be madvise
  binary sha256: <64 hex>                 # exactly ONE — single runtime binary
CLI:
  python3 p313_reducer.py <raw.jsonl|raw.jsonl.gz> [--check --report out.md]
  python3 p313_reducer.py --selftest
--check re-reduces and byte-compares against a pre-existing --report (it never
generates one); --selftest builds a synthetic 216-record fixture plus negative
controls (wrong ops, wrong arm order, wrong sha, missing phase, wrong
realloc/sefer_stats schema, negative counters, ...)

Validates: full grid (6 cells x 9 reps x 4 launches = 216 records), rep
parity rotation (odd sefer,mi,mi,sefer / even mi,sefer,sefer,mi) with
order+pos fields, exit=0, nonzero wait4 rusage, ONE binary sha256 for both
arms (runtime arm argument — differing arm hashes are never claimable),
probe stdout JSON schema/echo, exact per-cell ops (z1m-warm/z1m-fresh 5120,
realloc-x2-4mib-copied[-warm] 16, realloc-x1p25-1mib-copied[-warm] 32),
finite positive ns_per_op, non-empty checksum, all three phases
(setup/timed/teardown) with non-negative integer
minflt/majflt/utime_us/stime_us, exact realloc fields
(moved,total,inplace_large,inplace_small,fastpath_decline,copied_bytes):
moved/total non-negative integers for both arms, inplace_* integers for
sefer and null for mi, copied_bytes ALWAYS null; sefer_stats non-negative
int object for sefer (except large_cache_misses, always null) and exactly
null for mi.

The report adds a realloc final-size column (the chain's ACTUAL endpoint in
bytes) for EVERY realloc cell, computed in code from the manifest chain
params mirroring Rust's geometric_sizes (ceil-multiply, round up to ALIGN=8,
capped max_steps) with `assert(len(chain) == ops)` — never hand-typed.
Zero cells report `—`.

Statistics (computed in code from the raw inputs, never hand-written): per
cell, per-rep paired log ratios of arm means of timed ns_per_op (sefer/mi),
geometric mean, 95% two-sided Student-t interval (n=9, df=8, t=2.306); a
phase table of medians of probe-reported minflt/stime_us/utime_us per
setup/timed/teardown for BOTH arms, plus Sefer sefer_stats medians.
"""
import argparse
import gzip
import io
import json
import math
import os
import re
import sys
import tempfile

REPS = 9
T95_DF8 = 2.306
# CELL MANIFEST — mirrors p313_driver.py and examples/p313_fault_probe.rs.
CELLS = [
    ("z1m-warm", 5120),                 # 5120 zeroed 1 MiB alloc/free pairs, warm heap
    ("z1m-fresh", 5120),                # same, fresh heap per phase
    ("realloc-x2-4mib-copied", 16),     # one realloc chain, 16 x2 steps from 64 B to 4 MiB
    ("realloc-x1p25-1mib-copied", 32),  # one realloc chain, 32 x1.25 steps from 64 B (r34_23 cap)
    ("realloc-x2-4mib-copied-warm", 16),    # same x2 chain, untimed setup warmup first
    ("realloc-x1p25-1mib-copied-warm", 32), # same x1.25 chain, untimed setup warmup first
]
CELL_OPS = dict(CELLS)
# Realloc chain manifest params per cell: (start, num, den, target, max_steps),
# mirroring examples/p313_fault_probe.rs `geometric_sizes` exactly: for each
# step, ceil(cur*num/den) rounded up to ALIGN (forward progress guaranteed),
# stopping early once cur >= target, capped at max_steps. Final sizes are
# COMPUTED in code from these params (never hand-typed per cell).
REALLOC_CHAINS = {
    "realloc-x2-4mib-copied": (64, 2, 1, 4 * 1024 * 1024, 16),
    "realloc-x2-4mib-copied-warm": (64, 2, 1, 4 * 1024 * 1024, 16),
    "realloc-x1p25-1mib-copied": (64, 5, 4, 1024 * 1024, 32),
    "realloc-x1p25-1mib-copied-warm": (64, 5, 4, 1024 * 1024, 32),
}
ALIGN_P313 = 8


def geometric_chain(start, num, den, target, max_steps):
    sizes, cur = [], start
    for _ in range(max_steps):
        if cur >= target:
            break
        nxt = -(-cur * num // den)
        nxt = -(-nxt // ALIGN_P313) * ALIGN_P313
        if nxt <= cur:
            nxt = cur + ALIGN_P313  # forward progress, as in Rust
        sizes.append(nxt)
        cur = nxt
    return sizes


FINAL_SIZES = {c: geometric_chain(*p)[-1] for c, p in REALLOC_CHAINS.items()}
# The computed chain length must match the cell's expected timed op count.
for _c, _p in REALLOC_CHAINS.items():
    assert len(geometric_chain(*_p)) == CELL_OPS[_c], f"chain/ops mismatch for {_c}"
# x1.25 sanity: the capped chain must be far below its nominal 1 MiB target.
assert FINAL_SIZES["realloc-x1p25-1mib-copied"] < 1024 * 1024
SEQ = {"ABBA": ("sefer", "mi", "mi", "sefer"), "BAAB": ("mi", "sefer", "sefer", "mi")}
PHASES = ("setup", "timed", "teardown")
PHASE_FIELDS = ("minflt", "majflt", "utime_us", "stime_us")
REALLOC_FIELDS = ("moved", "total", "inplace_large", "inplace_small",
                  "fastpath_decline", "copied_bytes")
PROBE_FIELDS = {"arm", "workload", "cell", "ops", "ns_per_op", "checksum",
                "phases", "sefer_stats", "realloc"}
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")


def _nonneg_int(v, where, what):
    assert isinstance(v, int) and not isinstance(v, bool) and v >= 0, \
        f"{where}: {what} must be a non-negative integer, got {v!r}"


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
                raise SystemExit(f"{path}:{i + 1}: {e}")
    return recs


def parse_identity(path):
    id_ = {}
    shas = []
    with open(path, "r", encoding="utf8") as f:
        for line in f:
            m = re.match(r"^([A-Za-z0-9 ]+): (.*)$", line.rstrip("\n"))
            if not m:
                continue
            key = m.group(1).lower().replace(" ", "_")
            if key == "binary_sha256" and SHA_RE.fullmatch(m.group(2)):
                shas.append(m.group(2))
            else:
                id_[key] = m.group(2)
    for k in ("git_head", "rustc", "cpu", "os", "thp_enabled"):
        assert k in id_, f"{path}: missing {k}"
    assert "[madvise]" in id_["thp_enabled"], \
        f"{path}: THP active mode must be madvise, got {id_['thp_enabled']!r}"
    assert len(shas) == 1, f"{path}: exactly ONE binary sha256 expected, got {len(shas)}"
    id_["sha256"] = shas[0]
    return id_


def median(xs):
    t = sorted(xs)
    assert len(t) % 2 == 0, "median expects an even-length sample"
    return (t[len(t) // 2 - 1] + t[len(t) // 2]) / 2


def reduce(recs, id_):
    single_sha = id_["sha256"]
    seen = set()
    by_pair = {}
    for r in recs:
        where = f"p313 {r.get('cell')} rep {r.get('rep')} pos {r.get('pos')} {r.get('arm')}"
        assert r.get("exit") == 0, f"{where}: nonzero child exit"
        ru = r["rusage"]
        assert isinstance(ru.get("utime_s"), (int, float)) and ru["utime_s"] >= 0, f"{where}: wait4 utime"
        assert isinstance(ru.get("stime_s"), (int, float)) and ru["stime_s"] >= 0, f"{where}: wait4 stime"
        assert ru["utime_s"] + ru["stime_s"] > 0, f"{where}: zero wait4 CPU"
        assert isinstance(ru.get("maxrss_kb"), (int, float)) and ru["maxrss_kb"] > 0, f"{where}: zero wait4 RSS"
        # ONE runtime binary: a second distinct hash anywhere is a hard error.
        assert r.get("bin_sha256") == single_sha, f"{where}: binary sha != single identity binary hash"
        assert r.get("family") == "p313", f"{where}: family"
        cell = r.get("cell")
        assert cell in CELL_OPS, f"{where}: unknown cell {cell!r}"
        rep = r.get("rep")
        assert rep in range(1, REPS + 1), f"{where}: rep {rep!r}"
        # stdout must be exactly one non-empty JSON line, byte-equal to the
        # nested `data` the driver claims to have parsed.
        lines = [l for l in str(r.get("stdout", "")).split("\n") if l.strip()]
        assert len(lines) == 1, f"{where}: stdout must have exactly one non-empty line, got {len(lines)}"
        try:
            parsed = json.loads(lines[0])
        except json.JSONDecodeError as e:
            raise AssertionError(f"{where}: stdout line is not valid JSON: {e}")
        assert parsed == r.get("data"), f"{where}: parsed stdout != nested data"
        d = r["data"]
        assert isinstance(d, dict), f"{where}: no parsed probe data"
        assert set(d) == PROBE_FIELDS, f"{where}: probe JSON schema {sorted(d)}"
        assert d["workload"] == "p313_fault_probe", f"{where}: workload echo"
        assert d["arm"] == r["arm"], f"{where}: arm echo"
        assert d["cell"] == cell, f"{where}: cell echo"
        assert d["ops"] == CELL_OPS[cell], \
            f"{where}: cell {cell} ops {d['ops']} != expected {CELL_OPS[cell]}"
        assert isinstance(d["checksum"], str) and d["checksum"], \
            f"{where}: checksum must be a non-empty string"
        nspo = d["ns_per_op"]
        assert isinstance(nspo, (int, float)) and math.isfinite(nspo) and nspo > 0, \
            f"{where}: ns_per_op must be finite and positive, got {nspo!r}"
        assert set(d["phases"]) == set(PHASES), f"{where}: phase set {sorted(d['phases'])}"
        for ph in PHASES:
            p = d["phases"][ph]
            assert set(p) == set(PHASE_FIELDS), f"{where}: phase {ph} fields"
            for k in PHASE_FIELDS:
                _nonneg_int(p[k], where, f"phase {ph}.{k}")
        rr = d["realloc"]
        assert isinstance(rr, dict) and set(rr) == set(REALLOC_FIELDS), \
            f"{where}: realloc fields must be exactly {REALLOC_FIELDS}, got {sorted(rr) if isinstance(rr, dict) else rr!r}"
        # moved/total: plain non-negative integers for BOTH arms.
        for k in ("moved", "total"):
            _nonneg_int(rr[k], where, f"realloc.{k}")
        # Sefer-only path counters: non-negative int for sefer, null for mi.
        for k in ("inplace_large", "inplace_small", "fastpath_decline"):
            v = rr[k]
            assert v is None or (isinstance(v, int) and not isinstance(v, bool) and v >= 0), \
                f"{where}: realloc.{k} must be null or a non-negative integer, got {v!r}"
            if r["arm"] == "mi":
                assert v is None, f"{where}: mi realloc.{k} must be null"
            else:
                assert v is not None, f"{where}: sefer realloc.{k} must be a non-negative int"
        assert rr["copied_bytes"] is None, \
            f"{where}: realloc.copied_bytes must ALWAYS be null, got {rr['copied_bytes']!r}"
        if r["arm"] == "sefer":
            c = d["sefer_stats"]
            assert isinstance(c, dict) and c, f"{where}: sefer sefer_stats must be a non-empty object"
            for k, v in c.items():
                if k == "large_cache_misses":
                    assert v is None, f"{where}: sefer_stats.large_cache_misses must be null"
                else:
                    _nonneg_int(v, where, f"sefer_stats.{k}")
        else:
            assert d["sefer_stats"] is None, f"{where}: mi sefer_stats must be null"
        key = (cell, rep, r["arm"], r["pos"])
        assert key not in seen, f"{where}: duplicate launch"
        seen.add(key)
        by_pair.setdefault((cell, rep), []).append(r)
    # Full grid: exactly 6 x 9 pairs, 4 launches each, 2 per arm, parity order.
    want = {(c, i + 1) for c, _ in CELLS for i in range(REPS)}
    assert set(by_pair) == want, f"pair grid mismatch: {set(by_pair) ^ want}"
    for (cell, rep), pair in by_pair.items():
        order = "ABBA" if rep % 2 else "BAAB"
        seq = SEQ[order]
        assert len(pair) == 4, f"{cell}#{rep}: {len(pair)} launches, want 4"
        for pos, r in enumerate(pair):
            assert r["arm"] == seq[pos], f"{cell}#{rep}: pos {pos} arm {r['arm']} != {seq[pos]}"
            assert r["pos"] == pos, f"{cell}#{rep}: pos field"
            assert r["order"] == order, f"{cell}#{rep}: order label"
        assert sum(1 for r in pair if r["arm"] == "sefer") == 2, f"{cell}#{rep}: sefer launches != 2"
        assert sum(1 for r in pair if r["arm"] == "mi") == 2, f"{cell}#{rep}: mi launches != 2"
        assert len({r["data"]["ops"] for r in pair}) == 1, f"{cell}#{rep}: ops differ across launches"
        assert len({r["data"]["checksum"] for r in pair}) == 1, f"{cell}#{rep}: checksum differs across launches"
    # Per-cell stats from per-rep paired arm means of timed ns_per_op.
    rows = []
    for cell, ops in CELLS:
        logs = []
        sum_a = sum_b = 0.0
        for rep in range(1, REPS + 1):
            pair = by_pair[(cell, rep)]
            mean = lambda arm: sum(r["data"]["ns_per_op"] for r in pair if r["arm"] == arm) / 2
            a, b = mean("sefer"), mean("mi")
            assert a > 0 and b > 0, f"{cell}: arm means"
            sum_a += a
            sum_b += b
            logs.append(math.log(a / b))
        m = sum(logs) / REPS
        sd = math.sqrt(sum((v - m) ** 2 for v in logs) / (REPS - 1))
        half = T95_DF8 * sd / math.sqrt(REPS)
        rows.append({"cell": cell, "ops": ops, "ns_a": sum_a / REPS, "ns_b": sum_b / REPS,
                     "gm": math.exp(m), "lo": math.exp(m - half), "hi": math.exp(m + half)})
    # Per-cell phase table: medians of probe-reported per-phase minflt /
    # stime_us / utime_us (integer microseconds) for both arms (9 reps x 2
    # launches per arm per cell), plus medians of the sefer sefer_stats.
    phases = []
    for cell, _ops in CELLS:
        rs = [r for r in recs if r["cell"] == cell]
        assert len(rs) == REPS * 2 * 2, f"{cell}: launch count {len(rs)}"
        entry = {"cell": cell}
        for arm in ("sefer", "mi"):
            arm_rs = [r for r in rs if r["arm"] == arm]
            assert len(arm_rs) == REPS * 2, f"{cell}/{arm}: launches"
            for ph in PHASES:
                for k in ("minflt", "stime_us", "utime_us"):
                    entry[f"{arm}_{ph}_{k}"] = median([r["data"]["phases"][ph][k] for r in arm_rs])
        counter_keys = sorted({k for r in rs if r["arm"] == "sefer" for k in r["data"]["sefer_stats"]})
        sefer_rs = [r for r in rs if r["arm"] == "sefer"]
        entry["sefer_stats"] = {}
        for k in counter_keys:
            vals = [r["data"]["sefer_stats"][k] for r in sefer_rs]
            # Null entries (large_cache_misses) are never medians: only
            # available integer samples are; if no samples exist, report null.
            int_vals = [v for v in vals if v is not None]
            entry["sefer_stats"][k] = median(int_vals) if int_vals else None
        phases.append(entry)
    return rows, phases


def build(jsonl_path):
    id_ = parse_identity(os.path.join(os.path.dirname(os.path.abspath(jsonl_path)), "machine.txt"))
    rows, phases = reduce(parse_jsonl(jsonl_path), id_)
    md = [
        "# P313 fault probe — paired ratios (Sefer / mi)", "",
        "Derived only from the raw JSONL + machine identity of the p313 slot of",
        "`.github/workflows/g1-leafpool-paired.yml` (measurement branch). One",
        "release binary built with `--features production,alloc-stats,internals`;",
        "both arms are runtime arguments of the SAME binary (single sha256).",
        "Ratio > 1 means Sefer slower (timed ns/op: one zeroed alloc/free pair or",
        "one realloc step of the chain).", "",
        f"HEAD `{id_['git_head']}`, {id_['rustc']}, CPU: {id_['cpu']}, OS: {id_['os']},",
        f"THP enabled: {id_['thp_enabled']}.",
        f"{REPS} repetitions, 6 cells, 4 launches per (cell, rep): odd reps",
        "sefer,mi,mi,sefer; even reps mi,sefer,sefer,mi. Paired per-rep log ratios",
        "of arm means; geometric mean with 95% two-sided Student-t interval",
        "(df 8, t=2.306). Ratios are computed in code from the raw inputs.",
        "`final B` is the realloc chain's computed ACTUAL endpoint (zero cells:",
        "`—`); see the warning below about the capped x1.25 chains.", "",
        "| cell | ops | final B | ns/op Sefer | ns/op mi | ratio Sefer/mi gm [95% CI] |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        fin = FINAL_SIZES.get(r["cell"], "—")
        md.append(f"| {r['cell']} | {r['ops']} | {fin} | {r['ns_a']:.3f} | {r['ns_b']:.3f} | "
                  f"{r['gm']:.3f} [{r['lo']:.3f}; {r['hi']:.3f}] |")
    x125 = FINAL_SIZES["realloc-x1p25-1mib-copied"]
    md += [
        "",
        f"> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and "
        f"`realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) "
        f"chain ends at {x125} B (~{x125 // 1024} KiB), NOT the 1 MiB endpoint "
        f"labelled in its historical cell name — it is far below P308's 1 MiB "
        f"Large-class cell and must NOT be treated as Large or as matching "
        f"P308's 1 MiB cell.",
        "", "Phase table: probe-reported per-phase medians (setup/timed/teardown)",
        "over the 18 launches of a cell per arm (9 repetitions x 2 launches per arm);",
        "minflt / stime_us / utime_us are integer microseconds measured by the probe",
        "itself via getrusage around each phase. Sefer sefer_stats medians over the",
        "18 sefer launches.", "",
        "| cell | phase | minflt Sefer / mi | stime us Sefer / mi | utime us Sefer / mi |",
        "|---|---|---:|---:|---:|",
    ]
    for e in phases:
        for ph in PHASES:
            md.append(f"| {e['cell']} | {ph} | {e[f'sefer_{ph}_minflt']:g} / "
                      f"{e[f'mi_{ph}_minflt']:g} | {e[f'sefer_{ph}_stime_us']:g} / "
                      f"{e[f'mi_{ph}_stime_us']:g} | {e[f'sefer_{ph}_utime_us']:g} / "
                      f"{e[f'mi_{ph}_utime_us']:g} |")
        stats = " ".join(f"{k}={'null' if v is None else format(v, 'g')}"
                         for k, v in sorted(e["sefer_stats"].items()))
        md.append(f"| {e['cell']} | sefer stats | {stats} | | |")
    return "\n".join(md) + "\n"


# ── Synthetic fixture + negative controls ────────────────────────────────────
def synth_records(sha):
    def mk(**over):
        rec = {
            "family": "p313", "arm": "", "rep": 1, "pos": 0, "order": "", "cell": "",
            "bin": "p313_fault_probe", "bin_sha256": sha, "argv": [], "exit": 0,
            "rusage": {"utime_s": 0.01, "stime_s": 0.005, "minflt": 40, "maxrss_kb": 2048},
            "stdout": "", "data": None,
        }
        rec.update(over)
        return rec
    out = []
    for rep in range(1, REPS + 1):
        for cell, ops in CELLS:
            seq = SEQ["ABBA" if rep % 2 else "BAAB"]
            for pos, arm in enumerate(seq):
                data = {
                    "arm": arm, "workload": "p313_fault_probe", "cell": cell, "ops": ops,
                    "ns_per_op": 10.0 + rep * 0.01 if arm == "sefer" else 9.0 + rep * 0.01,
                    "checksum": f"chk-{cell}",
                    "phases": {
                        "setup": {"minflt": 10, "majflt": 0, "utime_us": 1000 + rep, "stime_us": 2000 + rep},
                        "timed": {"minflt": 20, "majflt": 1, "utime_us": 4000 + rep, "stime_us": 3000 + rep},
                        "teardown": {"minflt": 5, "majflt": 0, "utime_us": 500 + rep, "stime_us": 500 + rep},
                    },
                    "sefer_stats": ({"allocs": ops, "frees": ops, "zeroed": ops,
                                     "realloc_steps": ops if cell.startswith("realloc") else 0,
                                     "large_cache_misses": None,
                                     "large_zero_pass_calls": ops if cell.startswith("realloc") else 0}
                                    if arm == "sefer" else None),
                    "realloc": {"moved": ops, "total": ops,
                                "inplace_large": 1 if arm == "sefer" else None,
                                "inplace_small": 2 if arm == "sefer" else None,
                                "fastpath_decline": 0 if arm == "sefer" else None,
                                "copied_bytes": None},
                }
                out.append(mk(arm=arm, rep=rep, pos=pos,
                              order="ABBA" if rep % 2 else "BAAB", cell=cell,
                              data=data, stdout=json.dumps(data)))
    return out


def selftest():
    sha = "a" * 64
    recs = synth_records(sha)
    assert len(recs) == 216, "fixture record count"
    tmp = tempfile.mkdtemp(prefix="p313-selftest-")
    jsonl_path = os.path.join(tmp, "raw.jsonl")
    report_path = os.path.join(tmp, "report.md")

    def dir_of(rs, sh=sha, resync_stdout=True, gz=False):
        with open(os.path.join(tmp, "machine.txt"), "w", encoding="utf8") as f:
            f.write("\n".join([
                f"git HEAD: {'h' * 40}", "rustc: rustc 1.0", "cpu: cpu (4 logical cores)",
                "os: os", "THP enabled: always [madvise] never",
                f"binary sha256: {sh}", "",
            ]))
        # Default: keep stdout in sync with (possibly mutated) data so negative
        # controls hit their intended assertion, not stdout/data equality.
        if resync_stdout:
            for r in rs:
                r["stdout"] = json.dumps(r["data"])
        path = jsonl_path + (".gz" if gz else "")
        payload = ("\n".join(json.dumps(r) for r in rs) + "\n").encode()
        if gz:
            with gzip.open(path, "wb") as f:
                f.write(payload)
        else:
            with open(path, "wb") as f:
                f.write(payload)
        return path

    def expect_rejects(name, fn):
        try:
            fn()
        except AssertionError as e:
            print(f"selftest ok: {name} rejected ({str(e)[:80]})")
            return
        raise SystemExit(f"selftest: negative control {name} was NOT rejected")

    path = dir_of(recs, sha)
    md = build(path)
    with open(report_path, "w", encoding="utf8", newline="") as f:
        f.write(md)
    print(f"selftest ok: positive fixture ({len(recs)} records) reduces cleanly")

    def clone():
        return json.loads(json.dumps(recs))

    expect_rejects("wrong ops for cell", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], ops=CELL_OPS[r["cell"]] + 1))
         if r["cell"] == "realloc-x2-4mib-copied" else r
         for r in clone()])))
    expect_rejects("ops differ across pair launches", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], ops=CELL_OPS[r["cell"]] + 1))
         if r["cell"] == "realloc-x1p25-1mib-copied" and r["rep"] == 1 and r["pos"] == 3 else r
         for r in clone()])))
    expect_rejects("wrong arm order (parity swap)", lambda: build(dir_of((lambda rs: (
        [dict(rs[0], arm=rs[1]["arm"], data=dict(rs[0]["data"], arm=rs[1]["arm"])),
         dict(rs[1], arm=rs[0]["arm"], data=dict(rs[1]["data"], arm=rs[0]["arm"]))]
        + rs[2:]))(clone()))))
    expect_rejects("wrong order label", lambda: build(dir_of(
        [dict(r, order="BAAB") if r["rep"] == 1 and r["pos"] == 0 else r for r in clone()])))
    expect_rejects("missing launch (one per arm only)", lambda: build(dir_of(
        [r for r in clone() if not (r["cell"] == "z1m-warm" and r["rep"] == 1 and r["pos"] == 2)])))
    expect_rejects("wrong sha (second binary hash for mi)", lambda: build(dir_of(
        [dict(r, bin_sha256="b" * 64) if r["arm"] == "mi" else r for r in clone()])))
    expect_rejects("wrong sha (not in identity)", lambda: build(dir_of(
        [dict(r, bin_sha256="c" * 64) if r["pos"] == 0 and r["rep"] == 1 else r for r in clone()])))
    expect_rejects("missing phase", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], phases={k: v for k, v in r["data"]["phases"].items()
                                              if k != "teardown"})) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("extra phase", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], phases=dict(r["data"]["phases"],
             junk={"minflt": 0, "majflt": 0, "utime_us": 0, "stime_us": 0}))) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("negative phase minor faults", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], phases=dict(r["data"]["phases"],
             setup=dict(r["data"]["phases"]["setup"], minflt=-1)))) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("negative phase major faults", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], phases=dict(r["data"]["phases"],
             timed=dict(r["data"]["phases"]["timed"], majflt=-2)))) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("negative phase utime_us", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], phases=dict(r["data"]["phases"],
             teardown=dict(r["data"]["phases"]["teardown"], utime_us=-5)))) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("negative phase stime_us", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], phases=dict(r["data"]["phases"],
             setup=dict(r["data"]["phases"]["setup"], stime_us=-3)))) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("float phase usec (must be integer)", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], phases=dict(r["data"]["phases"],
             timed=dict(r["data"]["phases"]["timed"], utime_us=1.5)))) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("missing checksum", lambda: build(dir_of(
        [dict(r, data={k: v for k, v in r["data"].items() if k != "checksum"})
         if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("empty checksum", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], checksum="")) if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("checksum differs across the launches of a pair", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], checksum="other")) if r["pos"] == 0 and r["data"]["cell"] == "z1m-warm" else r
         for r in clone()])))
    expect_rejects("missing realloc field", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], realloc={k: v for k, v in r["data"]["realloc"].items()
                                               if k != "copied_bytes"})) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("extra realloc field", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], realloc=dict(r["data"]["realloc"], junk=0)))
         if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("copied_bytes not null", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], realloc=dict(r["data"]["realloc"], copied_bytes=0)))
         if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("negative realloc moved", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], realloc=dict(r["data"]["realloc"], moved=-1)))
         if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("null in integer-only realloc field", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], realloc=dict(r["data"]["realloc"], moved=None)))
         if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("sefer inplace_large null", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], realloc=dict(r["data"]["realloc"], inplace_large=None)))
         if r["arm"] == "sefer" and r["pos"] == 0 else r for r in clone()])))
    expect_rejects("mi inplace_small not null", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], realloc=dict(r["data"]["realloc"], inplace_small=3)))
         if r["arm"] == "mi" and r["pos"] == 0 else r for r in clone()])))
    expect_rejects("missing sefer_stats", lambda: build(dir_of(
        [dict(r, data={k: v for k, v in r["data"].items() if k != "sefer_stats"})
         if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("mi sefer_stats not null", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], sefer_stats={"allocs": 1})) if r["arm"] == "mi" else r
         for r in clone()])))
    expect_rejects("negative sefer_stat", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], sefer_stats=dict(r["data"]["sefer_stats"], allocs=-1)))
         if r["arm"] == "sefer" and r["pos"] == 0 else r for r in clone()])))
    expect_rejects("float sefer_stat (must be integer)", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], sefer_stats=dict(r["data"]["sefer_stats"], allocs=1.5)))
         if r["arm"] == "sefer" and r["pos"] == 0 else r for r in clone()])))
    expect_rejects("null in integer-only sefer_stat", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], sefer_stats=dict(r["data"]["sefer_stats"], zeroed=None)))
         if r["arm"] == "sefer" and r["pos"] == 0 else r for r in clone()])))
    expect_rejects("large_cache_misses not null", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], sefer_stats=dict(r["data"]["sefer_stats"],
             large_cache_misses=7))) if r["arm"] == "sefer" and r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("nonzero child exit", lambda: build(dir_of(
        [dict(r, exit=2) if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("unknown cell", lambda: build(dir_of(
        [dict(r, cell="nope", data=dict(r["data"], cell="nope")) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("probe arm echo mismatch", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], arm="mi")) if r["pos"] == 0 and r["rep"] == 1 else r
         for r in clone()])))
    expect_rejects("missing probe field", lambda: build(dir_of(
        [dict(r, data={k: v for k, v in r["data"].items() if k != "realloc"})
         if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("zero wait4 CPU", lambda: build(dir_of(
        [dict(r, rusage=dict(r["rusage"], utime_s=0, stime_s=0)) if r["pos"] == 0 else r
         for r in clone()])))
    expect_rejects("zero ns_per_op", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], ns_per_op=0)) if r["pos"] == 0 else r for r in clone()])))
    expect_rejects("stdout/data mismatch", lambda: build(dir_of(
        [dict(r, data=dict(r["data"], cell="z1m-warm")) if r["pos"] == 0 else r
         for r in clone()], resync_stdout=False)))
    expect_rejects("extra stdout line", lambda: build(dir_of(
        [dict(r, stdout=r["stdout"] + "\nnoise") if r["pos"] == 0 else r for r in clone()],
        resync_stdout=False)))
    def bad_identity(name_lines):
        # Write a custom (bad) machine.txt over the good one, then build.
        def run():
            dir_of(recs)  # rewrite raw.jsonl against the good identity first
            with open(os.path.join(tmp, "machine.txt"), "w", encoding="utf8") as f:
                f.write("\n".join(name_lines) + "\n")
            return build(jsonl_path)
        return run
    expect_rejects("bad THP mode", bad_identity([
        f"git HEAD: {'h' * 40}", "rustc: rustc 1.0", "cpu: cpu (4 logical cores)",
        "os: os", "THP enabled: madvise [always] never", f"binary sha256: {sha}"]))
    expect_rejects("no sha in identity", bad_identity([
        f"git HEAD: {'h' * 40}", "rustc: rustc 1.0", "cpu: cpu (4 logical cores)",
        "os: os", "THP enabled: always [madvise] never"]))
    expect_rejects("two shas in identity", bad_identity([
        f"git HEAD: {'h' * 40}", "rustc: rustc 1.0", "cpu: cpu (4 logical cores)",
        "os: os", "THP enabled: always [madvise] never",
        f"binary sha256: {sha}", f"binary sha256: {'d' * 64}"]))

    # Round-trip: rebuild clean fixture as gzip, write the report, byte --check
    # against the gz input AND the raw input, then corrupt and expect failure.
    path = dir_of(recs, sha)
    md = build(path)
    with open(report_path, "w", encoding="utf8", newline="") as f:
        f.write(md)
    with open(jsonl_path, "rb") as f:
        payload = f.read()
    with gzip.open(jsonl_path + ".gz", "wb") as f:
        f.write(payload)
    assert build(jsonl_path + ".gz") == md, "gzip path differs"
    assert build(jsonl_path) == md, "raw path differs"
    print("selftest ok: gzip + raw round-trip produce the identical report")
    with open(report_path, "r", encoding="utf8", newline="") as f:
        corrupt = f.read().replace("9 repetitions", "8 repetitions", 1)
    with open(report_path, "w", encoding="utf8", newline="") as f:
        f.write(corrupt)
    ok = check(jsonl_path, report_path)
    assert not ok, "--check did not detect corrupted report"
    print("selftest ok: --check detects corrupted report")
    print("p313 selftest: all controls passed")


def check(jsonl_path, report_path):
    try:
        return build(jsonl_path) == open(report_path, "r", encoding="utf8", newline="").read()
    except (AssertionError, SystemExit):
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", help="raw.jsonl or raw.jsonl.gz")
    ap.add_argument("--check", action="store_true",
                    help="byte-compare the freshly built report against --report")
    ap.add_argument("--report", help="path of the Markdown report to write / compare")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.input:
        ap.error("input raw.jsonl[.gz] required (or --selftest)")
    if args.check:
        assert args.report, "--check requires --report"
        assert check(args.input, args.report), f"--check: report mismatch for {args.input}"
        print(f"p313 --check: ok ({args.input})")
        return
    sys.stdout.write(build(args.input))
    if args.report:
        with open(args.report, "w", encoding="utf8", newline="") as f:
            f.write(build(args.input))


if __name__ == "__main__":
    main()
