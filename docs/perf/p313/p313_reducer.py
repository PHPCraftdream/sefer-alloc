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

v3 (P315): ONE probe binary, arm tokens sefer|sefer-thp|mi, no gate family;
972 records = 9 reps x 108 slot_pos, six permutations of the three arms per
(cell, rep) (slot_pos = cell_index*18 + permutation*3 + position), selected
by the sefer-thp/permutation record signal. Adds a strict top-level
thp_config oracle (exact keys, Always/1048576/0 tuples with equal non-empty
gradient, zero conflict deltas, non-negative advised byte deltas and a
charged_bytes_delta of exactly 0 under the requested budget of 0)
required on sefer-thp and exactly null on sefer/mi; sefer_stats required for
BOTH Sefer arms, exactly null for mi. Statistics: per cell, per-rep paired
log ratios of six-record arm means, sefer-thp/mi and sefer-thp/sefer,
geometric mean + 95% t CI (df 8), per-arm phase medians (minflt / majflt /
RSS delta / anon-huge delta / anon-huge end) and a config oracle summary
(advised bytes do not guarantee huge-page residency; charged_bytes_delta is
exactly 0 under the requested budget of 0 — the ledger charges only for a
nonzero budget).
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
# ── v2 slot (P314) constants ─────────────────────────────────────────────
GATE_CELL = "realloc_direct_gate"
# Mirrors examples/r34_23_realloc_direct_gate.rs main() cell order.
GATE_PATTERNS = ("geometric_x2_4mib", "geometric_x2_1mib", "geometric_x1p5_1mib",
                 "geometric_x1p25_1mib", "shrink_grow_osc", "neighbour_pressure")
GATE_PAYLOADS = ("copied", "untouched")
# Gate parity order, mirroring p313_driver.py GATE_SEQ_ODD/EVEN: the gate's
# raw command arm token is `sefer|mimalloc` (NOT the probe's `mi`); stats are
# normalized to the probe's `mi` key only after validation.
GATE_SEQ = {"ABBA": ("sefer", "mimalloc", "mimalloc", "sefer"),
            "BAAB": ("mimalloc", "sefer", "sefer", "mimalloc")}
# ── v3 slot (P315) constants ────────────────────────────────────────────
ARMS_V3 = ("sefer", "sefer-thp", "mi")
# Fixed lexicographic permutation list; one triplet per permutation per
# (cell, rep). Fully balanced: every arm twice in each triplet position,
# every ordered pair in both relative orders, three times per (cell, rep).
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
THP_MIN_BYTES = 1048576
SLOT_PER_REP_V3 = 18 * len(CELLS)  # 108: six cells x six permutations x 3 arms
PHASE_KEYS_V3 = ("minflt", "majflt", "rss_kb_delta", "anon_huge_kb_delta",
                 "anon_huge_kb_end")

def _validate_thp(tc, where):
    """Strict thp_config oracle for sefer-thp launches (exact keys, exact
    tuple values, equal non-empty gradients, zero conflicts, non-negative
    byte counters)."""
    assert isinstance(tc, dict) and set(tc) == set(THP_CONFIG_KEYS), \
        f"{where}: thp_config keys must be exactly {THP_CONFIG_KEYS}, got {sorted(tc) if isinstance(tc, dict) else tc!r}"
    grads = []
    for k in ("requested", "resolved", "process"):
        t = tc[k]
        assert isinstance(t, dict) and set(t) == set(THP_TUPLE_KEYS), \
            f"{where}: thp_config.{k} keys must be exactly {THP_TUPLE_KEYS}"
        assert isinstance(t["mode"], str) and t["mode"] == "Always", f"{where}: thp_config.{k}.mode must be the string 'Always', got {t['mode']!r}"
        mv = t["min_bytes"]
        assert isinstance(mv, int) and not isinstance(mv, bool) and mv >= 0 and mv == THP_MIN_BYTES, f"{where}: thp_config.{k}.min_bytes must be the integer {THP_MIN_BYTES}, got {t['min_bytes']!r}"
        bv = t["budget_bytes"]
        assert isinstance(bv, int) and not isinstance(bv, bool) and bv >= 0 and bv == 0, f"{where}: thp_config.{k}.budget_bytes must be the integer 0, got {t['budget_bytes']!r}"
        g = t["gradient"]
        assert isinstance(g, str) and g, f"{where}: thp_config.{k}.gradient must be a non-empty string"
        grads.append(g)
    assert len(set(grads)) == 1, f"{where}: thp_config gradients differ: {grads!r}"
    for k in ("config_conflicts_delta", "tuple_conflicts_delta"):
        cv = tc[k]
        assert isinstance(cv, int) and not isinstance(cv, bool) and cv >= 0 and cv == 0, \
            f"{where}: thp_config.{k} must be the integer 0, got {cv!r}"
    for k in ("advised_bytes_delta", "charged_bytes_delta"):
        v = tc[k]
        assert isinstance(v, int) and not isinstance(v, bool) and v >= 0, \
            f"{where}: thp_config.{k} must be a non-negative integer, got {v!r}"
    # Deterministic oracle, not a performance assumption: with the requested
    # budget of 0 the ledger performs no charge at all, so charged_bytes_delta
    # MUST be exactly 0 (only a nonzero budget produces charged bytes).
    assert tc["charged_bytes_delta"] == 0 and isinstance(tc["charged_bytes_delta"], int) \
        and not isinstance(tc["charged_bytes_delta"], bool), \
        f"{where}: thp_config.charged_bytes_delta must be exactly the integer 0 under " \
        f"requested budget 0 (ledger charges only for nonzero budget), got {tc['charged_bytes_delta']!r}"


def reduce_v3(recs, id_):
    """v3 (P315): 972 records = 9 reps x 108 slot_pos, one probe binary
    (arms sefer|sefer-thp|mi), no gate family, fully balanced six-permutation
    schedule, strict thp_config oracle on sefer-thp."""
    assert not id_.get("gate_sha256"), \
        "v3 slot identity must have exactly ONE bare `binary sha256:` line"
    total = REPS * SLOT_PER_REP_V3
    assert len(recs) == total, f"v3 record count {len(recs)} != {total}"
    single_sha = id_["sha256"]
    cells = [c for c, _ in CELLS]
    by_pair = {}
    oracle = {"advised": [], "charged": []}
    for i, r in enumerate(recs):
        rep = r.get("rep")
        sp = r.get("slot_pos")
        assert rep == i // SLOT_PER_REP_V3 + 1, \
            f"rec {i}: rep {rep!r} out of file order (want {i // SLOT_PER_REP_V3 + 1})"
        assert isinstance(sp, int) and not isinstance(sp, bool) \
            and sp == i % SLOT_PER_REP_V3, \
            f"rec {i}: slot_pos {sp!r} out of file order (want {i % SLOT_PER_REP_V3})"
        where = (f"p313 {r.get('cell')} rep {rep} perm {r.get('permutation')} "
                 f"pos {r.get('pos')} slot {sp} {r.get('arm')}")
        assert r.get("family") == "p313", f"{where}: family"
        _launch(r, single_sha, where)
        lines = [l for l in str(r.get("stdout", "")).split("\n") if l.strip()]
        assert len(lines) == 1, f"{where}: stdout must have exactly one non-empty line, got {len(lines)}"
        try:
            parsed = json.loads(lines[0])
        except json.JSONDecodeError as e:
            raise AssertionError(f"{where}: stdout line is not valid JSON: {e}")
        assert parsed == r.get("data"), f"{where}: parsed stdout != nested data"
        d = r["data"]
        assert isinstance(d, dict), f"{where}: no parsed probe data"
        assert set(d) == PROBE_FIELDS_V3, f"{where}: probe JSON schema {sorted(d)}"
        assert d["workload"] == "p313_fault_probe", f"{where}: workload echo"
        arm = r.get("arm")
        assert arm in ARMS_V3, f"{where}: arm {arm!r}"
        assert d["arm"] == arm, f"{where}: arm echo"
        cell = r.get("cell")
        assert cell in CELL_OPS, f"{where}: unknown cell {cell!r}"
        assert rep in range(1, REPS + 1), f"{where}: rep {rep!r}"
        ci = cells.index(cell)
        pi = r.get("permutation")
        pos = r.get("pos")
        assert pi in range(len(PERMS_V3)), f"{where}: permutation {pi!r}"
        assert pos in range(3), f"{where}: pos {pos!r}"
        perm = PERMS_V3[pi]
        assert arm == perm[pos], \
            f"{where}: arm {arm!r} != permutation {pi} position {pos} arm {perm[pos]!r}"
        assert r.get("order") == ",".join(perm), f"{where}: order label {r.get('order')!r}"
        assert sp == ci * 18 + pi * 3 + pos, \
            f"{where}: slot_pos {sp} != cell_index*18 + permutation*3 + pos"
        assert d["cell"] == cell, f"{where}: cell echo"
        assert d["ops"] == CELL_OPS[cell], \
            f"{where}: cell {cell} ops {d['ops']} != expected {CELL_OPS[cell]}"
        assert isinstance(d["checksum"], str) and d["checksum"], \
            f"{where}: checksum must be a non-empty string"
        nspo = d["ns_per_op"]
        assert isinstance(nspo, (int, float)) and math.isfinite(nspo) and nspo > 0, \
            f"{where}: ns_per_op must be finite and positive, got {nspo!r}"
        _phase_data(d, where, PHASE_FIELDS_V2)
        rr = d["realloc"]
        assert isinstance(rr, dict) and set(rr) == set(REALLOC_FIELDS), \
            f"{where}: realloc fields must be exactly {REALLOC_FIELDS}"
        for k in ("moved", "total"):
            _nonneg_int(rr[k], where, f"realloc.{k}")
        for k in ("inplace_large", "inplace_small", "fastpath_decline"):
            v = rr[k]
            assert v is None or (isinstance(v, int) and not isinstance(v, bool) and v >= 0), \
                f"{where}: realloc.{k} must be null or a non-negative integer, got {v!r}"
            if arm == "mi":
                assert v is None, f"{where}: mi realloc.{k} must be null"
            else:
                assert v is not None, f"{where}: {arm} realloc.{k} must be a non-negative int"
        assert rr["copied_bytes"] is None, f"{where}: realloc.copied_bytes must ALWAYS be null"
        # sefer_stats: required non-null for BOTH Sefer arms, exactly null for mi.
        if arm == "mi":
            assert d["sefer_stats"] is None, f"{where}: mi sefer_stats must be null"
        else:
            c = d["sefer_stats"]
            assert isinstance(c, dict) and c, f"{where}: {arm} sefer_stats must be a non-empty object"
            for k, v in c.items():
                if k == "large_cache_misses":
                    assert v is None, f"{where}: sefer_stats.large_cache_misses must be null"
                else:
                    _nonneg_int(v, where, f"sefer_stats.{k}")
        # thp_config oracle: strict for sefer-thp, exactly null otherwise.
        tc = d["thp_config"]
        if arm == "sefer-thp":
            assert tc is not None, f"{where}: sefer-thp thp_config missing"
            _validate_thp(tc, where)
            oracle["advised"].append(tc["advised_bytes_delta"])
            oracle["charged"].append(tc["charged_bytes_delta"])
        else:
            assert tc is None, f"{where}: thp_config must be null for {arm}, got {tc!r}"
        by_pair.setdefault((cell, rep), []).append(r)
    want = {(c, i + 1) for c, _ in CELLS for i in range(REPS)}
    assert set(by_pair) == want, f"pair grid mismatch: {set(by_pair) ^ want}"
    for (cell, rep), blk in by_pair.items():
        assert len(blk) == 18, f"{cell}#{rep}: {len(blk)} launches, want 18"
        assert len({r["data"]["ops"] for r in blk}) == 1, f"{cell}#{rep}: ops differ across block"
        assert len({r["data"]["checksum"] for r in blk}) == 1, \
            f"{cell}#{rep}: checksum differs across block"
        for pi in range(len(PERMS_V3)):
            trip = [r for r in blk if r["permutation"] == pi]
            assert len(trip) == 3 and [r["pos"] for r in sorted(trip, key=lambda r: r["pos"])] == [0, 1, 2], \
                f"{cell}#{rep}: permutation {pi} triplet"
        for arm in ARMS_V3:
            assert sum(1 for r in blk if r["arm"] == arm) == 6, f"{cell}#{rep}: {arm} count != 6"
            for pos in range(3):
                assert sum(1 for r in blk if r["arm"] == arm and r["pos"] == pos) == 2, \
                    f"{cell}#{rep}: {arm} count at pos {pos} != 2"
    # ── statistics: paired per-rep log ratios of six-record arm means ────
    rows = []
    for cell, ops in CELLS:
        logs_tm, logs_ts = [], []
        sum_t = sum_m = sum_s = 0.0
        for rep in range(1, REPS + 1):
            blk = by_pair[(cell, rep)]
            mean = {a: sum(r["data"]["ns_per_op"] for r in blk if r["arm"] == a) / 6
                    for a in ARMS_V3}
            assert all(v > 0 for v in mean.values()), f"{cell}: arm means"
            sum_t += mean["sefer-thp"]
            sum_m += mean["mi"]
            sum_s += mean["sefer"]
            logs_tm.append(math.log(mean["sefer-thp"] / mean["mi"]))
            logs_ts.append(math.log(mean["sefer-thp"] / mean["sefer"]))
        gm_tm, lo_tm, hi_tm = _gm_ci(logs_tm)
        gm_ts, lo_ts, hi_ts = _gm_ci(logs_ts)
        rows.append({"cell": cell, "ops": ops,
                     "ns_t": sum_t / REPS, "ns_m": sum_m / REPS, "ns_s": sum_s / REPS,
                     "gm_tm": gm_tm, "lo_tm": lo_tm, "hi_tm": hi_tm,
                     "gm_ts": gm_ts, "lo_ts": lo_ts, "hi_ts": hi_ts})
    # Phase medians per (cell, phase) for minflt / RSS delta / anon-huge end,
    # per arm (54 launches per arm per cell; nullable fields median over the
    # non-null samples only).
    phases = []
    for cell, _ops in CELLS:
        rs = [r for r in recs if r["cell"] == cell]
        assert len(rs) == REPS * 18, f"{cell}: launch count {len(rs)}"
        entry = {"cell": cell}
        for arm in ARMS_V3:
            arm_rs = [r for r in rs if r["arm"] == arm]
            assert len(arm_rs) == REPS * 6, f"{cell}/{arm}: launch count {len(arm_rs)}"
            for ph in PHASES:
                for k in PHASE_KEYS_V3:
                    vals = [r["data"]["phases"][ph][k] for r in arm_rs]
                    int_vals = [v for v in vals if v is not None]
                    entry[f"{arm}_{ph}_{k}"] = median(int_vals) if int_vals else None
        phases.append(entry)
    oracle["adv_min"], oracle["adv_max"] = min(oracle["advised"]), max(oracle["advised"])
    oracle["chg_min"], oracle["chg_max"] = min(oracle["charged"]), max(oracle["charged"])
    oracle["n"] = len(oracle["advised"])
    return rows, phases, oracle


def _md_v3(recs, id_):
    rows, phases, oracle = reduce_v3(recs, id_)
    md = [
        "# P313 fault probe v3 — P315 THP paired ratios (sefer-thp / mi / sefer)", "",
        "Derived only from the raw JSONL + machine identity of the P315 slot.",
        "ONE probe binary handles the arm tokens `sefer|sefer-thp|mi` (single",
        "sha256; no realloc gate family in this slot). Ratio > 1 means",
        "sefer-thp slower (timed ns/op).", "",
        f"HEAD `{id_['git_head']}`, {id_['rustc']}, CPU: {id_['cpu']}, OS: {id_['os']},",
        f"THP enabled: {id_['thp_enabled']}.",
        f"{REPS} repetitions x 108 linear slot positions, {REPS * SLOT_PER_REP_V3} records:",
        "each rep runs the six cells in manifest order; per (cell, rep) six",
        "triplets, one per permutation of the three arms (slot_pos =",
        "cell_index*18 + permutation*3 + position). Schedule rationale: the",
        "six-permutation design is fully balanced — each arm launches exactly",
        "twice in each triplet position and every ordered arm pair appears in",
        "both relative orders three times per (cell, rep), so positional and",
        "warm-up bias cancels symmetrically across arms instead of correlating",
        "with one of them. Per-rep paired log ratios of six-record arm means;",
        "geometric mean with 95% two-sided Student-t interval (df 8, t=2.306).",
        "All computed in code from the raw inputs.", "",
        "| cell | ops | final B | ns/op sefer-thp | ns/op mi | ns/op sefer | sefer-thp/mi gm [95% CI] | sefer-thp/sefer gm [95% CI] |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        fin = FINAL_SIZES.get(r["cell"], "—")
        md.append(f"| {r['cell']} | {r['ops']} | {fin} | {r['ns_t']:.3f} | {r['ns_m']:.3f} | "
                  f"{r['ns_s']:.3f} | {r['gm_tm']:.3f} [{r['lo_tm']:.3f}; {r['hi_tm']:.3f}] | "
                  f"{r['gm_ts']:.3f} [{r['lo_ts']:.3f}; {r['hi_ts']:.3f}] |")
    x125 = FINAL_SIZES["realloc-x1p25-1mib-copied"]
    md += [
        "",
        f"> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and "
        f"`realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) "
        f"chain ends at {x125} B (~{x125 // 1024} KiB), NOT the 1 MiB endpoint "
        f"labelled in its historical cell name.",
        "", "Phase table: probe-reported per-phase medians per arm",
        "(54 launches per arm per cell): minflt, majflt, RSS KiB Δ",
        "(rss_kb_delta), AnonHugePages Δ (anon_huge_kb_delta) and AnonHugePages",
        "at phase end (anon_huge_kb_end); `—` = no samples.", "",
        "| cell | phase | minflt sefer / sefer-thp / mi | majflt sefer / sefer-thp / mi | RSS KiB Δ sefer / sefer-thp / mi | "
        "anon huge KiB Δ sefer / sefer-thp / mi | anon huge KiB end sefer / sefer-thp / mi |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for e in phases:
        for ph in PHASES:
            md.append(f"| {e['cell']} | {ph} | {_fmt(e[f'sefer_{ph}_minflt'])} / "
                      f"{_fmt(e[f'sefer-thp_{ph}_minflt'])} / {_fmt(e[f'mi_{ph}_minflt'])} | "
                      f"{_fmt(e[f'sefer_{ph}_majflt'])} / "
                      f"{_fmt(e[f'sefer-thp_{ph}_majflt'])} / {_fmt(e[f'mi_{ph}_majflt'])} | "
                      f"{_fmt(e[f'sefer_{ph}_rss_kb_delta'])} / "
                      f"{_fmt(e[f'sefer-thp_{ph}_rss_kb_delta'])} / {_fmt(e[f'mi_{ph}_rss_kb_delta'])} | "
                      f"{_fmt(e[f'sefer_{ph}_anon_huge_kb_delta'])} / "
                      f"{_fmt(e[f'sefer-thp_{ph}_anon_huge_kb_delta'])} / {_fmt(e[f'mi_{ph}_anon_huge_kb_delta'])} | "
                      f"{_fmt(e[f'sefer_{ph}_anon_huge_kb_end'])} / "
                      f"{_fmt(e[f'sefer-thp_{ph}_anon_huge_kb_end'])} / {_fmt(e[f'mi_{ph}_anon_huge_kb_end'])} |")
    md += [
        "", "Config oracle (sefer-thp launches only): all conflict deltas",
        f"(config and tuple) are exactly 0 across the {oracle['n']} sefer-thp",
        f"launches; advised_bytes_delta spans {oracle['adv_min']}..{oracle['adv_max']} B and",
        f"charged_bytes_delta is exactly 0 across all launches (under the",
        f"requested budget of 0 the ledger performs no charge; exact",
        "keys/mode/min_bytes/budget_bytes/equal gradient validated). Note:",
        "advised bytes do NOT guarantee huge-page residency — the charged",
        "counter and the phase RSS/AnonHugePages medians above are the actual",
        "residency evidence.",
    ]
    return "\n".join(md) + "\n"


def _stat_arm(raw):
    """Normalize a validated gate command arm to the probe's stats key."""
    assert raw in ("sefer", "mimalloc"), raw
    return "mi" if raw == "mimalloc" else raw

SAMPLE_FIELDS = ("pattern", "payload", "sample_idx", "ns_per_chain", "rss", "commit")
SLOT_PER_REP = 28  # 24 probe (6 cells x quartet, manifest order) + 4 gate
# Cross-check pairing (see docstring): gate (pattern, payload) vs probe cell.
MAP_GATE = ("geometric_x2_4mib", "copied")
MAP_PROBE_CELL = "realloc-x2-4mib-copied-warm"
# v1 phase fields are REQUIRED non-negative ints; v2 adds NULLABLE
# non-negative ints (absent/None == not recorded by that launch).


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
PHASE_FIELDS_V2 = PHASE_FIELDS + ("rss_kb_delta", "anon_huge_kb_delta",
                                  "anon_huge_kb_end")
REALLOC_FIELDS = ("moved", "total", "inplace_large", "inplace_small",
                  "fastpath_decline", "copied_bytes")
PROBE_FIELDS = {"arm", "workload", "cell", "ops", "ns_per_op", "checksum",
                "phases", "sefer_stats", "realloc"}
PROBE_FIELDS_V3 = PROBE_FIELDS | {"thp_config"}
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
    bare, labeled = [], {}
    with open(path, "r", encoding="utf8") as f:
        for line in f:
            m = re.match(r"^([A-Za-z0-9 ]+): (.*)$", line.rstrip("\n"))
            if not m:
                continue
            key = m.group(1).lower().replace(" ", "_")
            if key in ("binary_sha256", "probe_binary_sha256", "gate_binary_sha256") \
                    and SHA_RE.fullmatch(m.group(2)):
                if key == "binary_sha256":
                    bare.append(m.group(2))
                else:
                    assert key not in labeled, f"{path}: duplicate {key}"
                    labeled[key] = m.group(2)
            else:
                id_[key] = m.group(2)
    for k in ("git_head", "rustc", "cpu", "os", "thp_enabled"):
        assert k in id_, f"{path}: missing {k}"
    assert "[madvise]" in id_["thp_enabled"], \
        f"{path}: THP active mode must be madvise, got {id_['thp_enabled']!r}"
    # v1: exactly one bare `binary sha256:`. v2: a labelled
    # `probe binary sha256:` / `gate binary sha256:` pair and no bare line.
    assert not (bare and labeled), f"{path}: bare and labelled sha256 lines mixed"
    if labeled:
        assert set(labeled) == {"probe_binary_sha256", "gate_binary_sha256"}, \
            f"{path}: need exactly probe + gate labelled sha256, got {sorted(labeled)}"
        assert labeled["probe_binary_sha256"] != labeled["gate_binary_sha256"], \
            f"{path}: probe and gate sha256 must differ"
        id_["sha256"] = labeled["probe_binary_sha256"]
        id_["gate_sha256"] = labeled["gate_binary_sha256"]
    else:
        assert len(bare) == 1, \
            f"{path}: exactly ONE binary sha256 expected, got {len(bare)}"
        id_["sha256"] = bare[0]
        id_["gate_sha256"] = None
    return id_


def median(xs):
    """Median of a NON-EMPTY sample; even length averages the two middles,
    odd length takes the middle element (v2 nullable columns can filter to
    an odd count)."""
    t = sorted(xs)
    assert t, "median expects a non-empty sample"
    return (t[len(t) // 2 - 1] + t[len(t) // 2]) / 2 if len(t) % 2 == 0 \
        else t[len(t) // 2]


def _gm_ci(logs):
    """Geometric mean and 95% two-sided Student-t interval of a log-ratio
    sample (df 8, t=2.306)."""
    n = len(logs)
    assert n >= 2, "gm/ci needs at least two paired samples"
    m = sum(logs) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in logs) / (n - 1))
    half = T95_DF8 * sd / math.sqrt(n)
    return math.exp(m), math.exp(m - half), math.exp(m + half)


def _launch(r, expect_sha, where):
    """Outer-record checks shared by probe and gate launches."""
    assert r.get("exit") == 0, f"{where}: nonzero child exit"
    ru = r["rusage"]
    assert isinstance(ru.get("utime_s"), (int, float)) and ru["utime_s"] >= 0, f"{where}: wait4 utime"
    assert isinstance(ru.get("stime_s"), (int, float)) and ru["stime_s"] >= 0, f"{where}: wait4 stime"
    assert ru["utime_s"] + ru["stime_s"] > 0, f"{where}: zero wait4 CPU"
    assert isinstance(ru.get("maxrss_kb"), (int, float)) and ru["maxrss_kb"] > 0, f"{where}: zero wait4 RSS"
    assert r.get("bin_sha256") == expect_sha, f"{where}: binary sha mismatch"


def _check_pairs(by_pair):
    """Per-(cell, rep) quartet checks shared by v1 and v2 probe records."""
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


def reduce_v1(recs, id_):
    """v1: 216 records, no slot_pos, no gate family, four phase fields."""
    single_sha = id_["sha256"]
    seen = set()
    by_pair = {}
    for r in recs:
        where = f"p313 {r.get('cell')} rep {r.get('rep')} pos {r.get('pos')} {r.get('arm')}"
        assert "slot_pos" not in r, f"{where}: slot_pos outside the v2 slot schema"
        assert r.get("family") == "p313", f"{where}: family"
        _launch(r, single_sha, where)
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
        cell = r.get("cell")
        assert cell in CELL_OPS, f"{where}: unknown cell {cell!r}"
        rep = r.get("rep")
        assert rep in range(1, REPS + 1), f"{where}: rep {rep!r}"
        assert d["cell"] == cell, f"{where}: cell echo"
        assert d["ops"] == CELL_OPS[cell], \
            f"{where}: cell {cell} ops {d['ops']} != expected {CELL_OPS[cell]}"
        assert isinstance(d["checksum"], str) and d["checksum"], \
            f"{where}: checksum must be a non-empty string"
        nspo = d["ns_per_op"]
        assert isinstance(nspo, (int, float)) and math.isfinite(nspo) and nspo > 0, \
            f"{where}: ns_per_op must be finite and positive, got {nspo!r}"
        _phase_data(d, where, PHASE_FIELDS)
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
    want = {(c, i + 1) for c, _ in CELLS for i in range(REPS)}
    assert set(by_pair) == want, f"pair grid mismatch: {set(by_pair) ^ want}"
    _check_pairs(by_pair)
    rows, phases, _rep_lr = _stats(by_pair, recs, PHASE_FIELDS)
    return rows, phases


def _phase_data(d, where, fields):
    """Phase-field validation; v1 fields are required non-negative ints, the
    v2 smaps fields are nullable non-negative ints."""
    assert set(d["phases"]) == set(PHASES), f"{where}: phase set {sorted(d['phases'])}"
    for ph in PHASES:
        p = d["phases"][ph]
        assert set(p) == set(fields), f"{where}: phase {ph} fields"
        for k in fields:
            v = p[k]
            if k in PHASE_FIELDS:
                _nonneg_int(v, where, f"phase {ph}.{k}")
            else:
                assert v is None or (isinstance(v, int) and not isinstance(v, bool) and v >= 0), \
                    f"{where}: phase {ph}.{k} must be null or a non-negative integer, got {v!r}"


def _stats(by_pair, recs, phase_fields):
    """Per-cell paired stats + per-cell phase medians shared by v1/v2."""
    rows = []
    rep_lr = {}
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
            lr = math.log(a / b)
            logs.append(lr)
            rep_lr[(cell, rep)] = lr
        gm, lo, hi = _gm_ci(logs)
        rows.append({"cell": cell, "ops": ops, "ns_a": sum_a / REPS, "ns_b": sum_b / REPS,
                     "gm": gm, "lo": lo, "hi": hi})
    # Per-cell phase table: medians of probe-reported per-phase values for
    # both arms (9 reps x 2 launches per arm per cell), plus medians of the
    # sefer sefer_stats. Nullable v2 fields with no samples report None.
    phases = []
    for cell, _ops in CELLS:
        rs = [r for r in recs if r["cell"] == cell]
        assert len(rs) == REPS * 2 * 2, f"{cell}: launch count {len(rs)}"
        entry = {"cell": cell}
        for arm in ("sefer", "mi"):
            arm_rs = [r for r in rs if r["arm"] == arm]
            assert len(arm_rs) == REPS * 2, f"{cell}/{arm}: launches"
            for ph in PHASES:
                for k in phase_fields:
                    vals = [r["data"]["phases"][ph][k] for r in arm_rs]
                    int_vals = [v for v in vals if v is not None]
                    entry[f"{arm}_{ph}_{k}"] = median(int_vals) if int_vals else None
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
    return rows, phases, rep_lr


def reduce_v2(recs, id_):
    """v2: 252 records = 9 reps x 28 linear slot_pos (24 probe + 4 gate)."""
    gate_sha = id_.get("gate_sha256")
    assert gate_sha, "v2 slot needs a `gate binary sha256:` identity line"
    assert len(recs) == REPS * SLOT_PER_REP, \
        f"v2 record count {len(recs)} != {REPS * SLOT_PER_REP}"
    probe, gate, rep_slots = [], [], {}
    for i, r in enumerate(recs):
        fam = r.get("family")
        assert fam in ("p313", "gate"), f"rec {i}: family {fam!r}"
        rep = r.get("rep")
        assert rep in range(1, REPS + 1), f"rec {i}: rep {rep!r}"
        sp = r.get("slot_pos")
        assert isinstance(sp, int) and not isinstance(sp, bool) and 0 <= sp < SLOT_PER_REP, \
            f"rec {i}: slot_pos {sp!r}"
        # Enforce the driver's fixed file order globally: record i is slot
        # i%28 of rep i//28+1 (contiguous repetition blocks, not just per-rep).
        assert rep == i // SLOT_PER_REP + 1, \
            f"rec {i}: rep {rep!r} out of file order (want {i // SLOT_PER_REP + 1})"
        assert sp == i % SLOT_PER_REP, \
            f"rec {i}: slot_pos {sp!r} out of file order (want {i % SLOT_PER_REP})"
        rep_slots.setdefault(rep, []).append(sp)
        (gate if fam == "gate" else probe).append(r)
    assert set(rep_slots) == set(range(1, REPS + 1)), f"rep set {sorted(rep_slots)}"
    for rep, seq in rep_slots.items():
        assert seq == list(range(SLOT_PER_REP)), \
            f"rep {rep}: slot_pos sequence {seq} is not 0..{SLOT_PER_REP - 1} in file order"
    assert len(probe) == REPS * 24 and len(gate) == REPS * 4, "probe/gate record split"
    single_sha = id_["sha256"]
    seen = set()
    by_pair = {}
    for r in probe:
        where = f"p313 {r.get('cell')} rep {r.get('rep')} pos {r.get('pos')} slot {r.get('slot_pos')} {r.get('arm')}"
        _launch(r, single_sha, where)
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
        cell = r.get("cell")
        assert cell in CELL_OPS, f"{where}: unknown cell {cell!r}"
        rep = r.get("rep")
        assert rep in range(1, REPS + 1), f"{where}: rep {rep!r}"
        pos = r.get("pos")
        assert pos in range(4), f"{where}: pos {pos!r}"
        assert r.get("order") == ("ABBA" if rep % 2 else "BAAB"), f"{where}: order label"
        arm = r["arm"]
        assert r["slot_pos"] == [c for c, _ in CELLS].index(cell) * 4 + pos, \
            f"{where}: slot_pos != cell_index*4+pos"
        assert d["cell"] == cell, f"{where}: cell echo"
        assert d["ops"] == CELL_OPS[cell], \
            f"{where}: cell {cell} ops {d['ops']} != expected {CELL_OPS[cell]}"
        assert isinstance(d["checksum"], str) and d["checksum"], \
            f"{where}: checksum must be a non-empty string"
        nspo = d["ns_per_op"]
        assert isinstance(nspo, (int, float)) and math.isfinite(nspo) and nspo > 0, \
            f"{where}: ns_per_op must be finite and positive, got {nspo!r}"
        _phase_data(d, where, PHASE_FIELDS_V2)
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
            if arm == "mi":
                assert v is None, f"{where}: mi realloc.{k} must be null"
            else:
                assert v is not None, f"{where}: sefer realloc.{k} must be a non-negative int"
        assert rr["copied_bytes"] is None, \
            f"{where}: realloc.copied_bytes must ALWAYS be null, got {rr['copied_bytes']!r}"
        if arm == "sefer":
            c = d["sefer_stats"]
            assert isinstance(c, dict) and c, f"{where}: sefer sefer_stats must be a non-empty object"
            for k, v in c.items():
                if k == "large_cache_misses":
                    assert v is None, f"{where}: sefer_stats.large_cache_misses must be null"
                else:
                    _nonneg_int(v, where, f"sefer_stats.{k}")
        else:
            assert d["sefer_stats"] is None, f"{where}: mi sefer_stats must be null"
        key = (cell, rep, arm, pos)
        assert key not in seen, f"{where}: duplicate launch"
        seen.add(key)
        by_pair.setdefault((cell, rep), []).append(r)
    want = {(c, i + 1) for c, _ in CELLS for i in range(REPS)}
    assert set(by_pair) == want, f"pair grid mismatch: {set(by_pair) ^ want}"
    _check_pairs(by_pair)
    rows, phases, rep_lr = _stats(by_pair, probe, PHASE_FIELDS_V2)
    # ── gate quartet ────────────────────────────────────────────────────
    gate_by_rep = {}
    for r in gate:
        where = f"gate rep {r.get('rep')} pos {r.get('pos')} slot {r.get('slot_pos')} {r.get('arm')}"
        _launch(r, gate_sha, where)
        assert r.get("cell") == GATE_CELL, f"{where}: cell {r.get('cell')!r}"
        rep, pos, arm = r.get("rep"), r.get("pos"), r.get("arm")
        assert rep in range(1, REPS + 1) and pos in range(4), f"{where}: rep/pos"
        # Raw command arm token is exactly sefer|mimalloc (driver spelling).
        assert arm in ("sefer", "mimalloc"), f"{where}: arm {arm!r}"
        assert r.get("order") == ("ABBA" if rep % 2 else "BAAB"), f"{where}: order label"
        assert r["slot_pos"] == 24 + pos, f"{where}: slot_pos != 24+pos"
        assert isinstance(r.get("bin"), str) and r["bin"], f"{where}: bin basename"
        assert isinstance(r.get("argv"), list), f"{where}: argv"
        assert "data" not in r, f"{where}: gate record carries no nested data"
        smp = r.get("samples")
        assert isinstance(smp, list) and len(smp) == len(GATE_PATTERNS) * len(GATE_PAYLOADS), \
            f"{where}: {len(smp) if isinstance(smp, list) else smp!r} SAMPLE rows"
        seen_pp = set()
        for s in smp:
            assert isinstance(s, list) and len(s) == 6, \
                f"{where}: SAMPLE row must be [pattern, payload, sample_idx, " \
                f"ns_per_chain, rss, commit], got {s!r}"
            ptn, pld, s_idx, ns, srss, scommit = s
            assert isinstance(ptn, str) and ptn in GATE_PATTERNS, f"{where}: pattern {ptn!r}"
            assert isinstance(pld, str) and pld in GATE_PAYLOADS, f"{where}: payload {pld!r}"
            kk = (ptn, pld)
            assert kk not in seen_pp, f"{where}: duplicate {kk}"
            seen_pp.add(kk)
            _nonneg_int(s_idx, where, "sample_idx")
            assert s_idx == 0, f"{where}: sample_idx {s_idx!r} != 0"
            assert isinstance(ns, int) and not isinstance(ns, bool) and ns > 0, \
                f"{where}: ns_per_chain must be a positive integer, got {ns!r}"
            for k, v in (("rss", srss), ("commit", scommit)):
                _nonneg_int(v, where, f"SAMPLE.{k}")
        assert seen_pp == {(p, l) for p in GATE_PATTERNS for l in GATE_PAYLOADS}, \
            f"{where}: pattern/payload coverage {sorted(seen_pp)}"
        # stdout echo: exactly the 12 SAMPLE CSV lines, parsed equal.
        slines = [l for l in str(r.get("stdout", "")).split("\n") if l.strip()]
        parsed = []
        for l in slines:
            if not l.startswith("SAMPLE,"):
                continue
            parts = l.split(",")
            assert len(parts) == 7, f"{where}: SAMPLE line fields {l!r}"
            try:
                parsed.append([parts[1], parts[2], int(parts[3]), int(parts[4]),
                               int(parts[5]), int(parts[6])])
            except ValueError as e:
                raise AssertionError(f"{where}: SAMPLE line not integers: {l!r} ({e})")
        assert len(parsed) == len(smp), f"{where}: stdout SAMPLE lines {len(parsed)}"
        assert parsed == smp, f"{where}: stdout SAMPLEs != data.samples"
        gate_by_rep.setdefault(rep, []).append(r)
    assert set(gate_by_rep) == set(range(1, REPS + 1)), "gate rep set"
    for rep, quartet in gate_by_rep.items():
        order = "ABBA" if rep % 2 else "BAAB"
        seq = GATE_SEQ[order]
        assert len(quartet) == 4, f"gate#{rep}: {len(quartet)} launches"
        for pos, r in enumerate(sorted(quartet, key=lambda r: r["pos"])):
            assert r["arm"] == seq[pos], f"gate#{rep}: pos {pos} arm {r['arm']} != {seq[pos]}"
    # Gate stats: per (pattern, payload) per-rep paired log ratios of
    # ns_per_chain (one SAMPLE per arm per rep).
    sample_of = lambda r, kk: next(s for s in r["samples"]
                                   if (s[0], s[1]) == kk)
    # Raw gate arms are sefer|mimalloc; pair under the probe's `mi` key.
    arm_key = lambda r: _stat_arm(r["arm"])
    gate_rows = []
    for ptn in GATE_PATTERNS:
        for pld in GATE_PAYLOADS:
            logs, sum_a, sum_b = [], 0, 0
            for rep in range(1, REPS + 1):
                v = {arm_key(r): sample_of(r, (ptn, pld))[3]
                     for r in gate_by_rep[rep]}
                sum_a += v["sefer"]
                sum_b += v["mi"]
                logs.append(math.log(v["sefer"] / v["mi"]))
            gm, lo, hi = _gm_ci(logs)
            gate_rows.append({"pattern": ptn, "payload": pld, "ns_a": sum_a / REPS,
                              "ns_b": sum_b / REPS, "gm": gm, "lo": lo, "hi": hi})
    # x2 4 MiB cross-check: paired difference of per-rep log ratios,
    # gate geometric_x2_4mib/copied vs probe realloc-x2-4mib-copied-warm.
    logs_map = []
    for rep in range(1, REPS + 1):
        v = {arm_key(r): sample_of(r, MAP_GATE)[3] for r in gate_by_rep[rep]}
        logs_map.append(math.log(v["sefer"] / v["mi"]) - rep_lr[(MAP_PROBE_CELL, rep)])
    gm, lo, hi = _gm_ci(logs_map)
    gate_map = {"gate": [g for g in gate_rows if (g["pattern"], g["payload"]) == MAP_GATE][0],
                "probe": [p for p in rows if p["cell"] == MAP_PROBE_CELL][0],
                "gm": gm, "lo": lo, "hi": hi}
    return rows, phases, gate_rows, gate_map


def _md_v1(recs, id_):
    rows, phases = reduce_v1(recs, id_)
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


def _fmt(v):
    return "—" if v is None else format(v, "g")


def _md_v2(recs, id_):
    rows, phases, gate_rows, gate_map = reduce_v2(recs, id_)
    md = [
        "# P313 fault probe v2 — paired ratios (Sefer / mi)", "",
        "Derived only from the raw JSONL + machine identity of the updated p313",
        "slot (P314). One probe binary and one gate binary (machine.txt",
        "`probe binary sha256:` / `gate binary sha256:`). Ratio > 1 means Sefer",
        "slower (timed ns/op: one zeroed alloc/free pair, one realloc step, or one",
        "gate chain).", "",
        f"HEAD `{id_['git_head']}`, {id_['rustc']}, CPU: {id_['cpu']}, OS: {id_['os']},",
        f"THP enabled: {id_['thp_enabled']}.",
        f"{REPS} repetitions x 28 linear slot positions, 252 records: each rep",
        "runs slot_pos 0..23 as the six probe cells in manifest order x ABBA/BAAB",
        "quartet (odd sefer,mi,mi,sefer; even mi,sefer,sefer,mi), then slot_pos",
        "24..27 as the realloc_direct_gate quartet in the same parity order.",
        "Paired per-rep log ratios of arm means; geometric mean with 95%",
        "two-sided Student-t interval (df 8, t=2.306). Probe phase fields add",
        "nullable rss_kb_delta / anon_huge_kb_delta / anon_huge_kb_end (RSS and",
        "AnonHugePages deltas at the phase boundaries; `—` = no samples). All",
        "computed in code from the raw inputs.", "",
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
        "itself via getrusage around each phase; rss/anon-huge columns are the smaps",
        "deltas at the same boundaries (KiB; `—` when the launch recorded null).",
        "Sefer sefer_stats medians over the 18 sefer launches.", "",
        "| cell | phase | minflt Sefer / mi | stime us Sefer / mi | utime us Sefer / mi | "
        "rss KiB Δ Sefer / mi | anon huge KiB Δ Sefer / mi | anon huge KiB end Sefer / mi |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for e in phases:
        for ph in PHASES:
            md.append(f"| {e['cell']} | {ph} | {e[f'sefer_{ph}_minflt']:g} / "
                      f"{e[f'mi_{ph}_minflt']:g} | {e[f'sefer_{ph}_stime_us']:g} / "
                      f"{e[f'mi_{ph}_stime_us']:g} | {e[f'sefer_{ph}_utime_us']:g} / "
                      f"{e[f'mi_{ph}_utime_us']:g} | {_fmt(e[f'sefer_{ph}_rss_kb_delta'])} / "
                      f"{_fmt(e[f'mi_{ph}_rss_kb_delta'])} | "
                      f"{_fmt(e[f'sefer_{ph}_anon_huge_kb_delta'])} / "
                      f"{_fmt(e[f'mi_{ph}_anon_huge_kb_delta'])} | "
                      f"{_fmt(e[f'sefer_{ph}_anon_huge_kb_end'])} / "
                      f"{_fmt(e[f'mi_{ph}_anon_huge_kb_end'])} |")
        stats = " ".join(f"{k}={'null' if v is None else format(v, 'g')}"
                         for k, v in sorted(e["sefer_stats"].items()))
        md.append(f"| {e['cell']} | sefer stats | {stats} | | | | | |")
    md += [
        "", "Gate table: realloc_direct_gate, one SAMPLE (sample_idx 0) per",
        "(pattern, payload) per process; ns_per_chain is the whole chain; per-rep",
        "paired log ratios, geometric mean with 95% t interval (df 8). The gate",
        "warms every pattern once untimed before its SAMPLE; the probe warm cell",
        "warms only the x2→1 MiB chain, so the cross-check below compares shapes,",
        "not absolute levels.", "",
        "| gate cell | ns/chain Sefer | ns/chain mi | ratio Sefer/mi gm [95% CI] |",
        "|---|---:|---:|---:|",
    ]
    for g in gate_rows:
        md.append(f"| {g['pattern']} / {g['payload']} | {g['ns_a']:.3f} | {g['ns_b']:.3f} | "
                  f"{g['gm']:.3f} [{g['lo']:.3f}; {g['hi']:.3f}] |")
    gm_p, gm_g, gm_x = gate_map["probe"], gate_map["gate"], gate_map
    md += [
        "", f"x2 4 MiB cross-check — gate `geometric_x2_4mib/copied` "
        f"{gm_g['gm']:.3f} [{gm_g['lo']:.3f}; {gm_g['hi']:.3f}] vs probe "
        f"`{MAP_PROBE_CELL}` {gm_p['gm']:.3f} [{gm_p['lo']:.3f}; {gm_p['hi']:.3f}];",
        f"paired gate/probe ratio (difference of per-rep log ratios, 9 reps, df 8): "
        f"{gm_x['gm']:.3f} [{gm_x['lo']:.3f}; {gm_x['hi']:.3f}] — above 1 means the",
        "gate chain is slower than the probe warm cell on the same repetitions.",
    ]
    return "\n".join(md) + "\n"


def build(jsonl_path):
    id_ = parse_identity(os.path.join(os.path.dirname(os.path.abspath(jsonl_path)), "machine.txt"))
    recs = parse_jsonl(jsonl_path)
    if any(r.get("arm") == "sefer-thp" or "permutation" in r for r in recs):
        return _md_v3(recs, id_)
    if any(r.get("family") == "gate" for r in recs):
        return _md_v2(recs, id_)
    return _md_v1(recs, id_)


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

    # ── v2 fixture (P314): slot_pos + smaps phase fields + gate quartet ─────
    gsha = "e" * 64
    V2_ID = [
        f"git HEAD: {'h' * 40}", "rustc: rustc 1.0", "cpu: cpu (4 logical cores)",
        "os: os", "THP enabled: always [madvise] never",
        f"probe binary sha256: {sha}", f"gate binary sha256: {gsha}", "",
    ]

    def synth_v2():
        probe = synth_records(sha)
        cells = [c for c, _ in CELLS]
        for r in probe:
            r["slot_pos"] = cells.index(r["cell"]) * 4 + r["pos"]
            for p in ("setup", "timed", "teardown"):
                r["data"]["phases"][p]["rss_kb_delta"] = 8 + r["rep"]
                r["data"]["phases"][p]["anon_huge_kb_delta"] = \
                    16 * r["rep"] if r["arm"] == "sefer" else None
                r["data"]["phases"][p]["anon_huge_kb_end"] = 2048
            r["stdout"] = json.dumps(r["data"])
        out = []
        for rep in range(1, REPS + 1):
            out += [r for r in probe if r["rep"] == rep]
            seq = SEQ["ABBA" if rep % 2 else "BAAB"]
            for pos, arm in enumerate(seq):
                gate_arm = "mimalloc" if arm == "mi" else arm
                samples = [[p, l, 0, (1100 if gate_arm == "sefer" else 1000) + rep,
                            4096, 8192]
                           for p in GATE_PATTERNS for l in GATE_PAYLOADS]
                out.append({
                    "family": "gate", "arm": gate_arm, "rep": rep, "pos": pos,
                    "order": "ABBA" if rep % 2 else "BAAB", "cell": GATE_CELL,
                    "bin": "r34_23_realloc_direct_gate", "bin_sha256": gsha,
                    "argv": [arm], "exit": 0,
                    "rusage": {"utime_s": 0.02, "stime_s": 0.01, "minflt": 100,
                               "maxrss_kb": 8192},
                    "stdout": "", "samples": samples, "slot_pos": 24 + pos,
                })
        return out

    def dir_of_v2(rs):
        with open(os.path.join(tmp, "machine.txt"), "w", encoding="utf8") as f:
            f.write("\n".join(V2_ID))
        for r in rs:
            if r.get("family") == "gate":
                if r["stdout"]:  # keep an explicitly broken stdout as-is
                    continue
                # otherwise keep gate stdout in sync with (mutated) samples
                r["stdout"] = ("HEADER,pattern,payload,rep,ns_per_chain,"
                               "rss_bytes_before,commit_bytes_before\n"
                               + "".join(f"SAMPLE,{s[0]},{s[1]},{s[2]},"
                                         f"{s[3]},{s[4]},{s[5]}\n"
                                         for s in r["samples"]))
            else:
                # keep probe stdout in sync with (possibly mutated) data
                r["stdout"] = json.dumps(r["data"])
        payload = ("\n".join(json.dumps(r) for r in rs) + "\n").encode()
        with open(jsonl_path, "wb") as f:
            f.write(payload)
        return jsonl_path

    v2 = synth_v2()
    assert len(v2) == REPS * SLOT_PER_REP, "v2 fixture record count"
    md2 = build(dir_of_v2(v2))
    assert "anon huge KiB Δ Sefer / mi" in md2 and "geometric_x2_4mib / copied" in md2 \
        and "realloc-x2-4mib-copied-warm" in md2, "v2 report sections missing"
    print("selftest ok: v2 fixture (252 records) reduces cleanly")

    def v2clone():
        return json.loads(json.dumps(v2))

    def first_gate(rs, rep=1):
        return next(r for r in rs if r.get("family") == "gate" and r["rep"] == rep)

    def first_probe(rs):
        return next(r for r in rs if r.get("family") == "p313")

    p0, g0 = first_probe(v2), first_gate(v2)
    key_of = lambda r: (r.get("family"), r.get("rep"), r.get("pos"), r.get("slot_pos"))

    def swap_rec(rs, target, **over):
        # replace the record with target's identity (deep clones break `is`)
        base = next(r for r in rs if key_of(r) == key_of(target))
        return [dict(base, **over) if key_of(r) == key_of(target) else r for r in rs]

    def mutate_probe(rs, **data_over):
        return swap_rec(rs, p0, data=dict(p0["data"], **data_over))

    def mutate_phase(rs, ph, replace=None, **over):
        phases = dict(p0["data"]["phases"])
        phases[ph] = replace if replace is not None else dict(phases[ph], **over)
        return mutate_probe(rs, phases=phases)

    def mutate_gate_samples(rs, samples):
        # gate records carry `samples` at the TOP level (no nested `data`)
        return swap_rec(rs, g0, samples=samples)

    def gate_sample0(**over):
        s = list(g0["samples"][0])
        for i, k in enumerate(("pattern", "payload", "sample_idx",
                               "ns_per_chain", "rss", "commit")):
            if k in over:
                s[i] = over[k]
        return [s] + g0["samples"][1:]

    def no_slot(rs):
        p = next(r for r in rs if key_of(r) == key_of(p0))
        p.pop("slot_pos")
        return [p if key_of(r) == key_of(p0) else r for r in rs]

    expect_rejects("v2 probe record without slot_pos",
                   lambda: build(dir_of_v2(no_slot(v2clone()))))
    expect_rejects("v2 gate quartet out of rep block (gate first)", lambda: build(dir_of_v2(
        (lambda rs: [rs[24]] + rs[:24] + rs[25:])(v2clone()))))
    expect_rejects("v2 gate arm spelled `mi` (not mimalloc)", lambda: build(dir_of_v2(
        swap_rec(v2clone(), g0, arm="mi"))))
    expect_rejects("v2 wrong slot_pos value",
                   lambda: build(dir_of_v2(swap_rec(v2clone(), p0, slot_pos=7))))
    expect_rejects("v2 slot_pos out of file order", lambda: build(dir_of_v2(
        (lambda rs: [rs[1], rs[0]] + rs[2:])(v2clone()))))
    expect_rejects("v2 dropped gate record (248 records)", lambda: build(dir_of_v2(
        [r for r in v2clone() if not (r.get("family") == "gate" and r["rep"] == 1)])))
    expect_rejects("v2 gate sha mismatch (probe hash on gate)", lambda: build(dir_of_v2(
        swap_rec(v2clone(), g0, bin_sha256=sha))))
    expect_rejects("v2 duplicate gate (pattern, payload)", lambda: build(dir_of_v2(
        mutate_gate_samples(v2clone(), [g0["samples"][1]] + g0["samples"][1:]))))
    expect_rejects("v2 incomplete gate sample coverage", lambda: build(dir_of_v2(
        mutate_gate_samples(v2clone(), g0["samples"][:-1]))))
    expect_rejects("v2 nonzero sample_idx", lambda: build(dir_of_v2(
        mutate_gate_samples(v2clone(), gate_sample0(sample_idx=1)))))
    expect_rejects("v2 zero gate ns_per_chain", lambda: build(dir_of_v2(
        mutate_gate_samples(v2clone(), gate_sample0(ns_per_chain=0)))))
    expect_rejects("v2 float gate ns_per_chain", lambda: build(dir_of_v2(
        mutate_gate_samples(v2clone(), gate_sample0(ns_per_chain=1.5)))))
    expect_rejects("v2 negative gate rss", lambda: build(dir_of_v2(
        mutate_gate_samples(v2clone(), gate_sample0(rss=-1)))))
    expect_rejects("v2 negative smaps delta",
                   lambda: build(dir_of_v2(mutate_phase(v2clone(), "setup", rss_kb_delta=-1))))
    expect_rejects("v2 float smaps delta",
                   lambda: build(dir_of_v2(mutate_phase(v2clone(), "timed", anon_huge_kb_end=1.5))))
    expect_rejects("v2 missing smaps field", lambda: build(dir_of_v2(mutate_phase(
        v2clone(), "setup", replace={k: v for k, v in p0["data"]["phases"]["setup"].items()
                                     if k != "anon_huge_kb_delta"}))))
    # Positive: null smaps deltas are legal (not recorded by that launch).
    rs = v2clone()
    rs[0]["data"]["phases"]["setup"]["rss_kb_delta"] = None
    rs[0]["data"]["phases"]["timed"]["anon_huge_kb_delta"] = None
    rs[0]["data"]["phases"]["teardown"]["anon_huge_kb_end"] = None
    assert build(dir_of_v2(rs)) == md2, "null smaps deltas must reduce identically"
    print("selftest ok: v2 nullable smaps fields reduce identically")

    def swap_gate_arms(rs):
        g_a = next(r for r in rs if r.get("family") == "gate" and r["rep"] == 1 and r["pos"] == 0)
        g_b = next(r for r in rs if r.get("family") == "gate" and r["rep"] == 1 and r["pos"] == 1)
        rs = swap_rec(rs, g_a, arm=g_b["arm"])
        return swap_rec(rs, g_b, arm=g_a["arm"])

    expect_rejects("v2 gate quartet arm order",
                   lambda: build(dir_of_v2(swap_gate_arms(v2clone()))))
    broken = dict(g0, stdout=g0["stdout"].replace(
        f"SAMPLE,geometric_x2_4mib,copied,0,{g0['samples'][0][3]},",
        "SAMPLE,geometric_x2_4mib,copied,0,1,"))
    expect_rejects("v2 stdout SAMPLE echo mismatch", lambda: build(dir_of_v2(
        [broken if key_of(r) == key_of(g0) else r for r in v2clone()])))
    expect_rejects("v2 records without gate sha in identity", lambda: build((lambda: (
        dir_of_v2(v2clone()),
        open(os.path.join(tmp, "machine.txt"), "w", encoding="utf8").write(
            "\n".join(V2_ID[:5]) + "\n"),
        jsonl_path)[-1])()))

    # ── v3 fixture (P315): 972 records, six-permutation schedule, thp oracle ──
    def thp_obj(gradient="4KB..2MB.."):
        t = lambda: {"mode": "Always", "min_bytes": 1048576,
                     "budget_bytes": 0, "gradient": gradient}
        return {"requested": t(), "resolved": t(), "process": t(),
                "config_conflicts_delta": 0, "tuple_conflicts_delta": 0,
                "advised_bytes_delta": 32768, "charged_bytes_delta": 0}

    def synth_v3(sha):
        out = []
        cells = [c for c, _ in CELLS]
        for rep in range(1, REPS + 1):
            for ci, (cell, ops) in enumerate(CELLS):
                for pi, perm in enumerate(PERMS_V3):
                    for pos, arm in enumerate(perm):
                        data = {
                            "arm": arm, "workload": "p313_fault_probe",
                            "cell": cell, "ops": ops,
                            "ns_per_op": (12.0 if arm == "sefer-thp" else
                                          10.0 if arm == "sefer" else 9.0) + rep * 0.01,
                            "checksum": f"chk-{cell}",
                            "phases": {
                                "setup": {"minflt": 10, "majflt": 0,
                                          "utime_us": 1000 + rep, "stime_us": 2000 + rep,
                                          "rss_kb_delta": 8 + rep,
                                          "anon_huge_kb_delta": 16 * rep,
                                          "anon_huge_kb_end": 2048},
                                "timed": {"minflt": 20, "majflt": 1,
                                          "utime_us": 4000 + rep, "stime_us": 3000 + rep,
                                          "rss_kb_delta": 4096, "anon_huge_kb_delta": 0,
                                          "anon_huge_kb_end": 4096},
                                "teardown": {"minflt": 5, "majflt": 0,
                                             "utime_us": 500 + rep, "stime_us": 500 + rep,
                                             "rss_kb_delta": None, "anon_huge_kb_delta": None,
                                             "anon_huge_kb_end": None},
                            },
                            "sefer_stats": ({"allocs": ops, "frees": ops, "zeroed": ops,
                                             "large_cache_misses": None}
                                            if arm != "mi" else None),
                            "realloc": {"moved": ops, "total": ops,
                                        "inplace_large": None if arm == "mi" else 1,
                                        "inplace_small": None if arm == "mi" else 2,
                                        "fastpath_decline": None if arm == "mi" else 0,
                                        "copied_bytes": None},
                            "thp_config": thp_obj() if arm == "sefer-thp" else None,
                        }
                        out.append({
                            "family": "p313", "arm": arm, "rep": rep, "pos": pos,
                            "permutation": pi, "order": ",".join(perm),
                            "slot_pos": ci * 18 + pi * 3 + pos, "cell": cell,
                            "bin": "p313_fault_probe", "bin_sha256": sha,
                            "argv": ["p313_fault_probe", arm, cell], "exit": 0,
                            "rusage": {"utime_s": 0.01, "stime_s": 0.005,
                                       "minflt": 40, "maxrss_kb": 2048},
                            "stdout": json.dumps(data), "data": data,
                        })
        return out

    v3 = synth_v3(sha)
    assert len(v3) == REPS * SLOT_PER_REP_V3, "v3 fixture record count"
    md3 = build(dir_of(v3, sha))
    assert "sefer-thp/mi gm [95% CI]" in md3 and "RSS KiB Δ sefer / sefer-thp / mi" in md3 \
        and "Config oracle" in md3 and "advised bytes do NOT guarantee" in md3, \
        "v3 report sections missing"
    print("selftest ok: v3 fixture (972 records) reduces cleanly")

    def v3clone():
        return json.loads(json.dumps(v3))

    def v3_first(pred=lambda r: r["arm"] == "sefer-thp"):
        return next(r for r in v3 if pred(r))

    def v3_swap(target, **over):
        key = lambda r: (r["slot_pos"], r["rep"])
        tk = key(target)
        return [dict(r, **over) if key(r) == tk else r for r in v3clone()]

    def v3_mutate(target, **data_over):
        return v3_swap(target, data=dict(target["data"], **data_over))

    def v3_mutate_thp(target, **thp_over):
        return v3_mutate(target, thp_config=dict(target["data"]["thp_config"], **thp_over))

    t0 = v3_first()
    # (1) sefer-thp lacking resolved config
    expect_rejects("v3 sefer-thp without resolved thp config", lambda: build(dir_of(
        v3_mutate(t0, thp_config={k: v for k, v in t0["data"]["thp_config"].items()
                                  if k != "resolved"}))))
    expect_rejects("v3 sefer-thp missing thp_config entirely",
                   lambda: build(dir_of(v3_mutate(t0, thp_config=None))))
    expect_rejects("v3 sefer-thp null resolved tuple",
                   lambda: build(dir_of(v3_mutate_thp(t0, resolved=None))))
    expect_rejects("v3 sefer-thp tuple mode not Always",
                   lambda: build(dir_of(v3_mutate_thp(
                       t0, process={"mode": "madvise", "min_bytes": 1048576,
                                    "budget_bytes": 0, "gradient": "4KB..2MB.."}))))
    expect_rejects("v3 sefer-thp wrong min_bytes",
                   lambda: build(dir_of(v3_mutate_thp(
                       t0, requested={"mode": "Always", "min_bytes": 4096,
                                      "budget_bytes": 0, "gradient": "4KB..2MB.."}))))
    expect_rejects("v3 sefer-thp nonzero budget_bytes",
                   lambda: build(dir_of(v3_mutate_thp(
                       t0, resolved={"mode": "Always", "min_bytes": 1048576,
                                     "budget_bytes": 4096, "gradient": "4KB..2MB.."}))))
    expect_rejects("v3 sefer-thp non-equal gradients", lambda: build(dir_of(
        v3_mutate_thp(t0, process={"mode": "Always", "min_bytes": 1048576,
                                   "budget_bytes": 0, "gradient": "other"}))))
    expect_rejects("v3 sefer-thp empty gradient", lambda: build(dir_of(
        v3_mutate_thp(t0, requested={"mode": "Always", "min_bytes": 1048576,
                                     "budget_bytes": 0, "gradient": ""}))))
    expect_rejects("v3 sefer-thp nonzero tuple_conflicts_delta",
                   lambda: build(dir_of(v3_mutate_thp(t0, tuple_conflicts_delta=1))))
    expect_rejects("v3 sefer-thp nonzero config_conflicts_delta",
                   lambda: build(dir_of(v3_mutate_thp(t0, config_conflicts_delta=2))))
    expect_rejects("v3 sefer-thp missing advised_bytes_delta", lambda: build(dir_of(
        v3_mutate(t0, thp_config={k: v for k, v in t0["data"]["thp_config"].items()
                                  if k != "advised_bytes_delta"}))))
    expect_rejects("v3 sefer-thp negative charged_bytes_delta",
                   lambda: build(dir_of(v3_mutate_thp(t0, charged_bytes_delta=-1))))
    expect_rejects("v3 sefer-thp nonzero charged_bytes_delta under budget 0",
                   lambda: build(dir_of(v3_mutate_thp(t0, charged_bytes_delta=65536))))
    expect_rejects("v3 sefer-thp float charged_bytes_delta",
                   lambda: build(dir_of(v3_mutate_thp(t0, charged_bytes_delta=1.5))))
    # strict integer typing: JSON bools must not pass exact-value checks
    expect_rejects("v3 sefer-thp bool charged_bytes_delta",
                   lambda: build(dir_of(v3_mutate_thp(t0, charged_bytes_delta=False))))
    expect_rejects("v3 sefer-thp bool budget_bytes",
                   lambda: build(dir_of(v3_mutate_thp(
                       t0, requested={"mode": "Always", "min_bytes": 1048576,
                                      "budget_bytes": False, "gradient": "4KB..2MB.."}))))
    expect_rejects("v3 sefer-thp bool config_conflicts_delta",
                   lambda: build(dir_of(v3_mutate_thp(t0, config_conflicts_delta=False))))
    expect_rejects("v3 sefer-thp non-string mode",
                   lambda: build(dir_of(v3_mutate_thp(
                       t0, resolved={"mode": True, "min_bytes": 1048576,
                                     "budget_bytes": 0, "gradient": "4KB..2MB.."}))))
    expect_rejects("v3 extra thp_config key",
                   lambda: build(dir_of(v3_mutate_thp(t0, junk=0))))
    # sefer/mi must carry exactly null thp_config
    s0 = v3_first(lambda r: r["arm"] == "sefer")
    m0 = v3_first(lambda r: r["arm"] == "mi")
    expect_rejects("v3 sefer with non-null thp_config",
                   lambda: build(dir_of(v3_mutate(s0, thp_config=thp_obj()))))
    expect_rejects("v3 mi with non-null thp_config",
                   lambda: build(dir_of(v3_mutate(m0, thp_config=thp_obj()))))
    # (2) wrong permutation/order/file schedule
    expect_rejects("v3 wrong permutation field",
                   lambda: build(dir_of(v3_swap(t0, permutation=(t0["permutation"] + 1) % 6))))
    expect_rejects("v3 wrong order label",
                   lambda: build(dir_of(v3_swap(t0, order="mi,sefer,sefer-thp"))))
    expect_rejects("v3 wrong file schedule (two records swapped)", lambda: build(dir_of(
        (lambda rs: [rs[1], rs[0]] + rs[2:])(v3clone()))))
    expect_rejects("v3 missing record (971 records)", lambda: build(dir_of(v3clone()[:-1])))
    expect_rejects("v3 sefer-thp sefer_stats null", lambda: build(dir_of(
        v3_mutate(t0, sefer_stats=None))))
    # (3) foreign sha
    expect_rejects("v3 foreign binary sha",
                   lambda: build(dir_of(v3_swap(t0, bin_sha256="b" * 64))))
    # v3 --check round-trip (re-write the CLEAN fixture: the negative control
    # above left a foreign sha in raw.jsonl)
    dir_of(v3clone(), sha)
    with open(report_path, "w", encoding="utf8", newline="") as f:
        f.write(md3)
    assert check(jsonl_path, report_path), "v3 --check positive failed"
    print("selftest ok: v3 --check positive")
    with open(report_path, "r", encoding="utf8", newline="") as f:
        corrupt3 = f.read().replace("972", "971", 1)
    with open(report_path, "w", encoding="utf8", newline="") as f:
        f.write(corrupt3)
    assert not check(jsonl_path, report_path), "v3 --check did not detect corruption"
    print("selftest ok: v3 --check detects corrupted report")

    # ── Round-trip: rebuild clean fixture as gzip, write the report, byte --check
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
