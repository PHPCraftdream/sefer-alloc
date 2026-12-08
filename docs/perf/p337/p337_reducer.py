#!/usr/bin/env python3
"""P337 judge-arms strict reducer. Cargo-free, dependency-free: reads only the
raw JSONL (raw or gzip-compressed, written by p337_driver.py via
posix_spawn/wait4) and the machine.txt identity file sitting next to it.
Never invokes cargo/git, never touches git state, never writes into the repo
(selftest works in a temp directory only).

machine.txt contract (line-based, `Key: value`, mirrors the P315 slot):
  git HEAD: <sha>
  rustc: <version>
  cargo: <version>
  cpu: <model> (<n> logical cores)
  os: <uname>
  THP enabled: always [madvise] never     # active mode MUST be madvise
  THP defrag: <optional line>
  binary sha256: <64 hex>                 # exactly ONE — single runtime binary
CLI:
  python3 p337_reducer.py <raw.jsonl|raw.jsonl.gz> [--check --report out.md]
  python3 p337_reducer.py --selftest
--check re-reduces and byte-compares against a pre-existing --report (it
never generates one); --selftest builds a synthetic full 32400-record
fixture plus negative controls (schedule, config oracle, wrong arm,
activation, schema, --check byte mismatch, ...) in a temp directory.

Validates (9 reps x 6 cells x 120 lexicographic five-arm permutations x 5
records = 32400 records, contiguous file order):
  - schedule: rep = i//3600+1, slot_pos = i%3600 =
    cell_index*600 + permutation*5 + pos; arm == PERMS[permutation][pos];
    order == ",".join(perm); exit 0; positive wait4 CPU and RSS; ONE binary
    sha256 across every record; stdout exactly one JSON line, parsed equal to
    the nested `data`.
  - probe schema: exact field set {arm, workload:"p337_fault_probe", cell,
    ops, ns_per_op, checksum, arm_catalog, phases, sefer_stats, realloc,
    thp_config, fresh_advice_telemetry}; exact per-cell ops; finite positive
    ns_per_op; non-empty checksum; ops AND checksum stable across each
    five-record permutation block.
  - thp_config: null for mi; strict object for every Sefer arm with
    requested == resolved == process (exact tuple keys {mode, min_bytes,
    budget_bytes, gradient, extent, origins}), mode Always, budget 0,
    gradient CAUTIOUS, zero config/tuple conflict deltas, non-negative
    advised/charged deltas and charged_bytes_delta exactly 0 under the
    requested budget of 0; arm-specific min_bytes/extent/origins:
      sefer                 min 8388608 (8 MiB default tuple), PayloadPrefix,
                            Both (the known Stage-A defaults)
      sefer-usable-prefix   min 1048576, UsablePrefix, Both
      sefer-realloc-move    min 1048576, PayloadPrefix, ReallocMoveOnly
      sefer-alloc-only      min 1048576, UsablePrefix, AllocOnly (config
                            changed alloc-only to UsablePrefix: production
                            has no exact-span-large, so the 1 MiB request
                            rounds header_offset+request up to the 4 MiB
                            SEGMENT and the usable span is 4 MiB)
  - fresh_advice_telemetry: null for mi; strict per-origin object
    {alloc:{attempts,submitted_bytes}, realloc_move:{...}} for every Sefer
    arm; all origin deltas non-negative; attempts > 0 IFF submitted
    bytes > 0. Exact per-cell/per-origin activation oracle derived from the
    Stage-A source geometry (ThpAdvice::GRANULE = 2 MiB, SEGMENT = 4 MiB;
    usable span rounds header_offset+request up to SEGMENT for a 1 MiB
    request; PayloadPrefix advice of the 1 MiB request is 0 because its
    payload_end is below the 2 MiB granule, UsablePrefix advice is exactly
    4 MiB; the x2 chain reaches 1 MiB on step 14, 2 MiB on step 15 and
    4 MiB on step 16). Geometry evidence: default SMALL_MAX is 258752 B
    (40 geometric classes starting 16 with 5/4 growth, 9 extras all
    lower), so x2 sizes run 64 B ... 131072 B, 262144 B, 512 KiB, 1, 2,
    4 MiB; the first Large-classified move is 262144 B (256 KiB, step 12),
    which is BELOW the configured 1 MiB THP request threshold, so advise_fresh_large returns before any
    positive advice; the 4 MiB span is sufficient for in-place realloc
    growth through 1 MiB and 2 MiB, and only the final 4 MiB destination
    does not fit that 4 MiB span (header_offset+4 MiB > 4 MiB) and is the
    sole fresh Large mapping in measured x2: usable-prefix realloc_move is
    exactly ONE attempt of 8 MiB on BOTH cold and warm x2 cells. WARM
    x2's setup already warms to 1 MiB, so the timed 1 MiB step hits the
    cache; the in-place 2 MiB and the fresh 8 MiB span are unchanged.
    PayloadPrefix advice for the 1 MiB and in-place 2 MiB steps floors to
    zero and the fresh 4 MiB destination's payload prefix floors to exactly
    4 MiB, so sefer-realloc-move shows exactly ONE attempt of 4 MiB on BOTH
    x2 cells. x1.25 finals < 1 MiB and every size stays below the
    configured 1 MiB min: the EXPECTED_ATTEMPTS helper
    accepts "zero", "positive" (dynamic fresh-cache count, bytes still
    exact per attempt) or an exact int; per-attempt bytes may be a single
    int (submitted = attempts * bytes) or an exact per-attempt tuple
    (submitted = sum); submitted bytes must match exactly:
      sefer (8 MiB default): BOTH origins zero on EVERY cell
        (default zero controls).
      sefer-alloc-only (UsablePrefix/AllocOnly): alloc zero on z1m-warm
        (every timed replacement reuses the mapping it just freed),
        alloc POSITIVE on z1m-fresh with bytes exactly attempts*4 MiB;
        realloc_move zero EVERYWHERE (AllocOnly has no ReallocMove origin).
      sefer-usable-prefix (UsablePrefix/Both): alloc as alloc-only;
        realloc_move on the COLD x2 cell EXACTLY ONE attempt with bytes
        exactly 8 MiB (the first Large-classified 256 KiB move is below
        the 1 MiB threshold and stays silent; 1 MiB and 2 MiB grow
        in-place inside the fresh 4 MiB span; only the final 4 MiB
        requests the fresh 8 MiB usable span) — identical on the WARM
        x2 cell; zero on z1m and x1.25 cells.
      sefer-realloc-move (PayloadPrefix/ReallocMoveOnly): alloc zero
        everywhere; realloc_move EXACTLY ONE attempt on EACH x2 cell (cold
        and warm alike) with bytes exactly 4 MiB; zero elsewhere. Wrong-
        origin positives and extra/short submitted bytes are rejected.
  - sefer_stats non-null for ALL FOUR Sefer arms, exactly null for mi;
    realloc.copied_bytes always null; inplace_* non-negative ints for Sefer,
    null for mi.

Statistics (computed in code from the raw inputs, never hand-written): per
cell, per-rep paired log ratios of the 120-record arm means of timed
ns_per_op for each Sefer arm vs `mi` and vs `sefer`; geometric mean with 95%
two-sided Student-t interval (n=9, df=8, t=2.306); per-arm phase medians of
all seven phase fields; a config/activation summary (advised bytes do NOT
guarantee huge-page residency).
"""
import argparse
import gzip
import json
import math
import os
import re
import sys
import importlib.util
from itertools import permutations

REPS = 9
T95_DF8 = 2.306
FAMILY = "p337"
WORKLOAD = "p337_fault_probe"
ARMS = ("mi", "sefer", "sefer-alloc-only", "sefer-realloc-move",
        "sefer-usable-prefix")
PERMS = tuple(sorted(permutations(ARMS)))
assert len(PERMS) == 120 and PERMS[0] == ARMS
CELLS = [
    ("z1m-warm", 5120),
    ("z1m-fresh", 5120),
    ("realloc-x2-4mib-copied", 16),
    ("realloc-x1p25-1mib-copied", 32),
    ("realloc-x2-4mib-copied-warm", 16),
    ("realloc-x1p25-1mib-copied-warm", 32),
]
CELL_OPS = dict(CELLS)
CELL_NAMES = [c for c, _ in CELLS]
# Realloc chain manifest params per cell (start, num, den, target, max_steps),
# mirroring examples/p337_fault_probe.rs geometric_sizes exactly.
REALLOC_CHAINS = {
    "realloc-x2-4mib-copied": (64, 2, 1, 4 * 1024 * 1024, 16),
    "realloc-x2-4mib-copied-warm": (64, 2, 1, 4 * 1024 * 1024, 16),
    "realloc-x1p25-1mib-copied": (64, 5, 4, 1024 * 1024, 32),
    "realloc-x1p25-1mib-copied-warm": (64, 5, 4, 1024 * 1024, 32),
}
ALIGN = 8


def geometric_chain(start, num, den, target, max_steps):
    sizes, cur = [], start
    for _ in range(max_steps):
        if cur >= target:
            break
        nxt = -(-cur * num // den)
        nxt = -(-nxt // ALIGN) * ALIGN
        if nxt <= cur:
            nxt = cur + ALIGN
        sizes.append(nxt)
        cur = nxt
    return sizes


FINAL_SIZES = {c: geometric_chain(*p)[-1] for c, p in REALLOC_CHAINS.items()}
for _c, _p in REALLOC_CHAINS.items():
    assert len(geometric_chain(*_p)) == CELL_OPS[_c], f"chain/ops mismatch for {_c}"
assert FINAL_SIZES["realloc-x1p25-1mib-copied"] < 1024 * 1024

PHASES = ("setup", "timed", "teardown")
PHASE_FIELDS = ("minflt", "majflt", "utime_us", "stime_us",
                "rss_kb_delta", "anon_huge_kb_delta", "anon_huge_kb_end")
REALLOC_FIELDS = ("moved", "total", "inplace_large", "inplace_small",
                  "fastpath_decline", "copied_bytes")
PROBE_FIELDS = {"arm", "workload", "cell", "ops", "ns_per_op", "checksum",
                "arm_catalog", "phases", "sefer_stats", "realloc",
                "thp_config", "fresh_advice_telemetry"}
THP_CONFIG_KEYS = ("requested", "resolved", "process", "config_conflicts_delta",
                   "tuple_conflicts_delta", "advised_bytes_delta",
                   "charged_bytes_delta")
THP_TUPLE_KEYS = ("mode", "min_bytes", "budget_bytes", "gradient", "extent",
                  "origins")
TELEMETRY_KEYS = ("alloc", "realloc_move")
ORIGIN_KEYS = ("attempts", "submitted_bytes")
SLOT_PER_REP = len(CELLS) * len(PERMS) * len(ARMS)          # 3600
TOTAL = REPS * SLOT_PER_REP                                  # 32400
X2_CELLS = ("realloc-x2-4mib-copied", "realloc-x2-4mib-copied-warm")
X125_CELLS = ("realloc-x1p25-1mib-copied", "realloc-x1p25-1mib-copied-warm")
Z1M_CELLS = ("z1m-warm", "z1m-fresh")
DEFAULT_MIN_BYTES = 8 * 1024 * 1024        # sefer: the 8 MiB default tuple
CONFIGURED_MIN_BYTES = 1024 * 1024         # all three configured arms
ARM_EXPECTED_TUPLE = {
    "sefer": None,  # default tuple: min_bytes 8 MiB; extent/origins are the
                    # DEFAULT tuple's own values (equal non-empty read-back)
    "sefer-usable-prefix": (CONFIGURED_MIN_BYTES, "UsablePrefix", "Both"),
    "sefer-realloc-move": (CONFIGURED_MIN_BYTES, "PayloadPrefix", "ReallocMoveOnly"),
    "sefer-alloc-only": (CONFIGURED_MIN_BYTES, "UsablePrefix", "AllocOnly"),
}
# Exact Rust Debug derive rendering of LargeThpGradient::CAUTIOUS
# (custom(2,5,5,0,214_748_365,5,4,LargeThpCurve::Linear)) as emitted by the
# producer's `{:?}`: fields in declaration order, curve variant `Linear`.
CAUTIOUS_GRADIENT_DEBUG = (
    "LargeThpGradient { down_shift: 2, up_shift: 5, mean_shift: 5, "
    "anchor_raw: 0, floor_raw: 214748365, gain_num: 5, gain_den: 4, "
    "curve: Linear }")
# Stage-A fresh-advice geometry (bytes per submitted advice attempt).
MIB = 1024 * 1024
GRANULE_BYTES = 2 * MIB
SEGMENT_BYTES = 4 * MIB
ALLOC_USABLE_ATTEMPT_BYTES = SEGMENT_BYTES   # z1m UsablePrefix: 4 MiB/attempt
RM_X2_USABLE_BYTES = 2 * SEGMENT_BYTES       # x2 UsablePrefix (cold+warm): 8 MiB once
RM_X2_PAYLOAD_BYTES = GRANULE_BYTES * 2      # x2 PayloadPrefix: 4 MiB once
# x2 cold geometry (SMALL_MAX=258752 B, first Large request 256 KiB below
# the 1 MiB threshold, in-place span 4 MiB): COLD and WARM both see exactly
# one fresh 8 MiB usable-span move — same value as warm by design.
assert RM_X2_USABLE_BYTES == 8 * MIB
X2_COLD_CELL = "realloc-x2-4mib-copied"
ZERO, POSITIVE = "zero", "positive"


def expected_activation(arm, cell):
    """Per-origin (attempt spec, per-attempt submitted bytes) oracle.
    attempt spec is ZERO, POSITIVE (dynamic count allowed, bytes still exact
    per attempt) or an exact int. submitted_bytes must equal
    attempts * per-attempt bytes exactly whenever attempts > 0."""
    exp = {"alloc": (ZERO, None), "realloc_move": (ZERO, None)}
    if arm == "sefer":
        return exp  # 8 MiB default min: no workload reaches the threshold
    if cell in Z1M_CELLS:
        # Only the configured-UsablePrefix arms (Both / AllocOnly origins)
        # issue alloc-origin fresh advice; ReallocMoveOnly alloc is zero.
        if cell == "z1m-fresh" and arm in ("sefer-usable-prefix",
                                           "sefer-alloc-only"):
            exp["alloc"] = (POSITIVE, ALLOC_USABLE_ATTEMPT_BYTES)
        return exp  # z1m-warm: replacements reuse the just-freed mapping
    if cell in X2_CELLS:
        if arm == "sefer-alloc-only":
            return exp  # AllocOnly: no ReallocMove origin anywhere
        if arm == "sefer-realloc-move":
            # PayloadPrefix floors to zero on the 1 MiB and in-place 2 MiB
            # steps; the fresh 4 MiB destination floors to exactly 4 MiB —
            # identical on cold and warm.
            exp["realloc_move"] = (1, RM_X2_PAYLOAD_BYTES)
        else:  # usable-prefix runs Both origins
            # SMALL_MAX=258752 B: the first Large-classified move is 262144 B
            # (256 KiB, step 12), below the 1 MiB request threshold — advise_fresh_large returns
            # before positive advice. The 4 MiB span covers in-place growth
            # through 1 MiB and 2 MiB; only the final 4 MiB destination does
            # not fit (header_offset+4 MiB > 4 MiB) and requests a fresh 8
            # MiB usable span. Identical on cold and warm x2.
            exp["realloc_move"] = (1, RM_X2_USABLE_BYTES)
    return exp  # x1.25 chains end < 1 MiB and stay below the configured min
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
    bare = []
    with open(path, "r", encoding="utf8") as f:
        for line in f:
            m = re.match(r"^([A-Za-z0-9 ]+): (.*)$", line.rstrip("\n"))
            if not m:
                continue
            key = m.group(1).lower().replace(" ", "_")
            if key == "binary_sha256" and SHA_RE.fullmatch(m.group(2)):
                bare.append(m.group(2))
            else:
                assert key not in id_, f"{path}: duplicate {key}"
                id_[key] = m.group(2)
    for k in ("git_head", "rustc", "cargo", "cpu", "os", "thp_enabled"):
        assert k in id_, f"{path}: missing {k}"
    assert "[madvise]" in id_["thp_enabled"], \
        f"{path}: THP active mode must be madvise, got {id_['thp_enabled']!r}"
    assert len(bare) == 1, \
        f"{path}: exactly ONE bare binary sha256 expected, got {len(bare)}"
    id_["sha256"] = bare[0]
    return id_


def validate_thp(tc, arm, where, oracle):
    """Strict per-arm thp_config oracle."""
    assert isinstance(tc, dict) and set(tc) == set(THP_CONFIG_KEYS), \
        f"{where}: thp_config keys must be exactly {THP_CONFIG_KEYS}, got {sorted(tc) if isinstance(tc, dict) else tc!r}"
    tuples = []
    for k in ("requested", "resolved", "process"):
        t = tc[k]
        assert isinstance(t, dict) and set(t) == set(THP_TUPLE_KEYS), \
            f"{where}: thp_config.{k} keys must be exactly {THP_TUPLE_KEYS}"
        assert t["mode"] == "Always", \
            f"{where}: thp_config.{k}.mode must be 'Always', got {t['mode']!r}"
        _nonneg_int(t["min_bytes"], where, f"thp_config.{k}.min_bytes")
        _nonneg_int(t["budget_bytes"], where, f"thp_config.{k}.budget_bytes")
        assert t["budget_bytes"] == 0, \
            f"{where}: thp_config.{k}.budget_bytes must be 0, got {t['budget_bytes']!r}"
        assert t["gradient"] == CAUTIOUS_GRADIENT_DEBUG, \
            f"{where}: thp_config.{k}.gradient must be the exact CAUTIOUS Debug " \
            f"literal, got {t['gradient']!r}"
        for kk in ("extent", "origins"):
            assert isinstance(t[kk], str) and t[kk], \
                f"{where}: thp_config.{k}.{kk} must be a non-empty string"
        tuples.append(t)
    # requested == resolved == process for the FULL tuple.
    assert tuples[0] == tuples[1] == tuples[2], \
        f"{where}: thp_config requested/resolved/process tuples differ"
    t = tuples[0]
    exp = ARM_EXPECTED_TUPLE[arm]
    if exp is None:
        # Default arm: the requested tuple is ThpTuple::DEFAULT; on this Linux
        # slot the known Stage-A defaults are the 8 MiB min, PayloadPrefix
        # extent and Both origins.
        assert t["min_bytes"] == DEFAULT_MIN_BYTES, \
            f"{where}: sefer thp_config min_bytes must be {DEFAULT_MIN_BYTES} (8 MiB default), got {t['min_bytes']!r}"
        assert t["extent"] == "PayloadPrefix", \
            f"{where}: sefer thp_config.extent must be 'PayloadPrefix' (Stage-A default), got {t['extent']!r}"
        assert t["origins"] == "Both", \
            f"{where}: sefer thp_config.origins must be 'Both' (Stage-A default), got {t['origins']!r}"
    else:
        want_min, want_extent, want_origins = exp
        assert t["min_bytes"] == want_min, \
            f"{where}: {arm} thp_config.min_bytes must be {want_min}, got {t['min_bytes']!r}"
        assert t["extent"] == want_extent, \
            f"{where}: {arm} thp_config.extent must be {want_extent!r}, got {t['extent']!r}"
        assert t["origins"] == want_origins, \
            f"{where}: {arm} thp_config.origins must be {want_origins!r}, got {t['origins']!r}"
    for k in ("config_conflicts_delta", "tuple_conflicts_delta"):
        _nonneg_int(tc[k], where, f"thp_config.{k}")
        assert tc[k] == 0, f"{where}: thp_config.{k} must be 0, got {tc[k]!r}"
    for k in ("advised_bytes_delta", "charged_bytes_delta"):
        _nonneg_int(tc[k], where, f"thp_config.{k}")
    # Under the requested budget of 0 the ledger performs no charge.
    assert tc["charged_bytes_delta"] == 0, \
        f"{where}: charged_bytes_delta must be exactly 0 under budget 0, got {tc['charged_bytes_delta']!r}"
    oracle["advised"].append(tc["advised_bytes_delta"])


def validate_telemetry(te, arm, cell, where):
    """Strict per-origin fresh-advice telemetry + activation contract."""
    if arm == "mi":
        assert te is None, f"{where}: mi fresh_advice_telemetry must be null, got {te!r}"
        return
    assert isinstance(te, dict) and set(te) == set(TELEMETRY_KEYS), \
        f"{where}: {arm} fresh_advice_telemetry keys must be exactly {TELEMETRY_KEYS}, got {sorted(te) if isinstance(te, dict) else te!r}"
    vals = {}
    for origin in TELEMETRY_KEYS:
        o = te[origin]
        assert isinstance(o, dict) and set(o) == set(ORIGIN_KEYS), \
            f"{where}: telemetry {origin} keys must be exactly {ORIGIN_KEYS}"
        for k in ORIGIN_KEYS:
            _nonneg_int(o[k], where, f"telemetry {origin}.{k}")
        att, sub = o["attempts"], o["submitted_bytes"]
        # attempts > 0 IFF submitted bytes > 0 (avoid false negatives due to
        # caching / counters that moved without a syscall).
        assert (att > 0) == (sub > 0), \
            f"{where}: telemetry {origin} attempts/submitted_bytes mismatch ({att}, {sub})"
        # Exact EXPECTED_ATTEMPTS oracle: "zero" | "positive" | exact int,
        # with submitted bytes equal to attempts*bytes (int) or the sum of an
        # exact per-attempt bytes tuple.
        spec, per_bytes = expected_activation(arm, cell)[origin]
        if spec == ZERO:
            assert att == 0, \
                f"{where}: telemetry {origin} on {arm}/{cell} must be exactly 0 " \
                f"attempts, got {att}"
        elif spec == POSITIVE:
            assert att > 0, \
                f"{where}: telemetry {origin} on {arm}/{cell} must be positive " \
                f"(dynamic fresh-cache count), got {att}"
        else:
            assert att == spec, \
                f"{where}: telemetry {origin} on {arm}/{cell} must be exactly " \
                f"{spec} attempt(s), got {att}"
        if att > 0 and per_bytes is not None:
            total = sum(per_bytes) if isinstance(per_bytes, tuple) \
                else att * per_bytes
            assert sub == total, \
                f"{where}: telemetry {origin} submitted_bytes {sub} must be " \
                f"exactly {total} (attempts {att}, per-attempt {per_bytes!r})"
        vals[origin] = att
    return vals


def _launch(r, expect_sha, where):
    assert r.get("exit") == 0, f"{where}: nonzero child exit"
    ru = r["rusage"]
    assert isinstance(ru.get("utime_s"), (int, float)) and ru["utime_s"] >= 0, f"{where}: wait4 utime"
    assert isinstance(ru.get("stime_s"), (int, float)) and ru["stime_s"] >= 0, f"{where}: wait4 stime"
    assert ru["utime_s"] + ru["stime_s"] > 0, f"{where}: zero wait4 CPU"
    assert isinstance(ru.get("maxrss_kb"), (int, float)) and ru["maxrss_kb"] > 0, f"{where}: zero wait4 RSS"
    assert r.get("bin_sha256") == expect_sha, f"{where}: binary sha mismatch"


def validate_record(r, i, id_, oracle):
    rep = r.get("rep")
    sp = r.get("slot_pos")
    assert rep == i // SLOT_PER_REP + 1, \
        f"rec {i}: rep {rep!r} out of file order (want {i // SLOT_PER_REP + 1})"
    assert isinstance(sp, int) and not isinstance(sp, bool) and sp == i % SLOT_PER_REP, \
        f"rec {i}: slot_pos {sp!r} out of file order (want {i % SLOT_PER_REP})"
    assert r.get("family") == FAMILY, f"rec {i}: family {r.get('family')!r}"
    ci = sp // 600
    pi = (sp % 600) // 5
    pos = sp % 5
    cell = r.get("cell")
    assert cell == CELL_NAMES[ci], f"rec {i}: cell {cell!r} out of file order"
    perm = PERMS[pi]
    arm = r.get("arm")
    assert arm == perm[pos], \
        f"rec {i}: arm {arm!r} != permutation {pi} position {pos} arm {perm[pos]!r}"
    assert r.get("permutation") == pi, f"rec {i}: permutation field"
    assert r.get("pos") == pos, f"rec {i}: pos field"
    assert r.get("order") == ",".join(perm), f"rec {i}: order label {r.get('order')!r}"
    where = (f"p337 {cell} rep {rep} perm {pi} pos {pos} slot {sp} {arm}")
    _launch(r, id_["sha256"], where)
    lines = [l for l in str(r.get("stdout", "")).split("\n") if l.strip()]
    assert len(lines) == 1, f"{where}: stdout must have exactly one non-empty line"
    try:
        parsed = json.loads(lines[0])
    except json.JSONDecodeError as e:
        raise AssertionError(f"{where}: stdout line is not valid JSON: {e}")
    assert parsed == r.get("data"), f"{where}: parsed stdout != nested data"
    d = r["data"]
    assert isinstance(d, dict), f"{where}: no parsed probe data"
    assert set(d) == PROBE_FIELDS, f"{where}: probe JSON schema {sorted(d)}"
    assert d["workload"] == WORKLOAD, f"{where}: workload echo"
    assert d["arm"] == arm, f"{where}: arm echo"
    assert d["cell"] == cell, f"{where}: cell echo"
    assert d["arm_catalog"] == list(ARMS), f"{where}: arm_catalog"
    assert d["ops"] == CELL_OPS[cell], \
        f"{where}: cell {cell} ops {d['ops']} != expected {CELL_OPS[cell]}"
    assert isinstance(d["checksum"], str) and d["checksum"], \
        f"{where}: checksum must be a non-empty string"
    nspo = d["ns_per_op"]
    assert (isinstance(nspo, (int, float)) and not isinstance(nspo, bool)
            and math.isfinite(nspo) and nspo > 0), \
        f"{where}: ns_per_op must be a finite positive number (not bool), got {nspo!r}"
    ph = d["phases"]
    assert isinstance(ph, dict) and set(ph) == set(PHASES), f"{where}: phase set"
    for p in PHASES:
        pp = ph[p]
        assert set(pp) == set(PHASE_FIELDS), f"{where}: phase {p} fields"
        nullable = ("rss_kb_delta", "anon_huge_kb_delta", "anon_huge_kb_end")
        for k in PHASE_FIELDS:
            v = pp[k]
            if k in nullable:
                ok = v is None or (isinstance(v, int) and not isinstance(v, bool) and v >= 0)
            else:
                ok = isinstance(v, int) and not isinstance(v, bool) and v >= 0
            assert ok, \
                f"{where}: phase {p}.{k} must be {'null or a non-negative integer' if k in nullable else 'a non-null non-negative integer'}, got {v!r}"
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
    # sefer_stats non-null for ALL FOUR Sefer arms, exactly null for mi.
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
    # thp_config: null for mi, strict per-arm oracle otherwise.
    tc = d["thp_config"]
    if arm == "mi":
        assert tc is None, f"{where}: mi thp_config must be null, got {tc!r}"
    else:
        assert tc is not None, f"{where}: {arm} thp_config must not be null"
        validate_thp(tc, arm, where, oracle)
    validate_telemetry(d["fresh_advice_telemetry"], arm, cell, where)
    return rep, sp, ci, pi, pos, cell, arm, d


def median(xs):
    t = sorted(xs)
    assert t, "median expects a non-empty sample"
    return (t[len(t) // 2 - 1] + t[len(t) // 2]) / 2 if len(t) % 2 == 0 \
        else t[len(t) // 2]


def _gm_ci(logs):
    n = len(logs)
    assert n >= 2, "gm/ci needs at least two paired samples"
    m = sum(logs) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in logs) / (n - 1))
    half = T95_DF8 * sd / math.sqrt(n)
    return math.exp(m), math.exp(m - half), math.exp(m + half)


def reduce_all(recs, id_):
    assert len(recs) == TOTAL, f"record count {len(recs)} != {TOTAL}"
    oracle = {"advised": [], "tele": {a: {"alloc": 0, "realloc_move": 0,
                                          "alloc_bytes": 0, "realloc_move_bytes": 0}
                                      for a in ARMS if a != "mi"}}
    blocks = {}
    per_rep = {}
    for i, r in enumerate(recs):
        rep, sp, ci, pi, pos, cell, arm, d = validate_record(r, i, id_, oracle)
        blocks.setdefault((cell, rep, pi), []).append((arm, d))
        per_rep.setdefault((cell, rep), []).append((arm, d))
        if arm != "mi":
            te = d["fresh_advice_telemetry"]
            acc = oracle["tele"][arm]
            acc["alloc"] += te["alloc"]["attempts"]
            acc["alloc_bytes"] += te["alloc"]["submitted_bytes"]
            acc["realloc_move"] += te["realloc_move"]["attempts"]
            acc["realloc_move_bytes"] += te["realloc_move"]["submitted_bytes"]
    # Permutation-block stability: ops AND checksum identical across the
    # five records of every (cell, rep, permutation) quintet.
    for (cell, rep, pi), blk in blocks.items():
        assert len(blk) == 5, f"{cell}#{rep} perm {pi}: {len(blk)} records, want 5"
        assert {d["ops"] for _, d in blk} == {CELL_OPS[cell]}, \
            f"{cell}#{rep} perm {pi}: ops differ across the five-arm block"
        assert len({d["checksum"] for _, d in blk}) == 1, \
            f"{cell}#{rep} perm {pi}: checksum differs across the five-arm block"
    for (cell, rep), blk in per_rep.items():
        assert len(blk) == 600, f"{cell}#{rep}: {len(blk)} records, want 600"
        for arm in ARMS:
            assert sum(1 for a, _ in blk if a == arm) == 120, \
                f"{cell}#{rep}: {arm} count != 120"
    # ── statistics: paired per-rep log ratios of 120-record arm means ────
    ratio_pairs = [(a, b) for a in ARMS for b in ("mi", "sefer") if a != b]
    rows = []
    for cell, ops in CELLS:
        logs = {p: [] for p in ratio_pairs}
        sums = {a: 0.0 for a in ARMS}
        for rep in range(1, REPS + 1):
            blk = per_rep[(cell, rep)]
            mean = {a: sum(d["ns_per_op"] for aa, d in blk if aa == a) / 120
                    for a in ARMS}
            assert all(v > 0 for v in mean.values()), f"{cell}: arm means"
            for a in ARMS:
                sums[a] += mean[a]
            for a, b in ratio_pairs:
                logs[(a, b)].append(math.log(mean[a] / mean[b]))
        row = {"cell": cell, "ops": ops,
               "ns": {a: sums[a] / REPS for a in ARMS},
               "gm": {}, "lo": {}, "hi": {}}
        for p in ratio_pairs:
            gm, lo, hi = _gm_ci(logs[p])
            row["gm"][p], row["lo"][p], row["hi"][p] = gm, lo, hi
        rows.append(row)
    # Phase medians per arm per cell per phase (all 7 fields; nullable fields
    # median over the non-null samples only).
    phases = []
    for cell, _ops in CELLS:
        rs = [r for r in recs if r["cell"] == cell]
        assert len(rs) == REPS * 600, f"{cell}: launch count {len(rs)}"
        entry = {"cell": cell}
        for arm in ARMS:
            arm_rs = [r for r in rs if r["arm"] == arm]
            assert len(arm_rs) == REPS * 120, f"{cell}/{arm}: launch count"
            for p in PHASES:
                for k in PHASE_FIELDS:
                    vals = [r["data"]["phases"][p][k] for r in arm_rs]
                    iv = [v for v in vals if v is not None]
                    entry[f"{arm}_{p}_{k}"] = median(iv) if iv else None
        phases.append(entry)
    oracle["adv_min"] = min(oracle["advised"])
    oracle["adv_max"] = max(oracle["advised"])
    oracle["n"] = len(oracle["advised"])
    return rows, phases, oracle


def _fmt(v):
    return "—" if v is None else format(v, "g")


SEFER_ARMS = ("sefer", "sefer-usable-prefix", "sefer-realloc-move",
              "sefer-alloc-only")


def build_report(recs, id_):
    rows, phases, oracle = reduce_all(recs, id_)
    md = [
        "# P337 judge arms — five-arm paired ratios", "",
        "Derived only from the raw JSONL + machine identity of the P337 slot.",
        "ONE `p337_fault_probe` binary handles the five runtime arm tokens",
        "`mi, sefer, sefer-alloc-only, sefer-realloc-move, sefer-usable-prefix`",
        "(single sha256). Ratio > 1 means the first arm slower (timed ns/op).",
        "",
        f"HEAD `{id_['git_head']}`, {id_['rustc']}, {id_['cargo']}, CPU: {id_['cpu']},",
        f"OS: {id_['os']}, THP enabled: {id_['thp_enabled']}.",
        f"{REPS} repetitions x 3600 linear slot positions, {TOTAL} records: each rep",
        "runs the six cells in manifest order; per (cell, rep) ALL 120",
        "lexicographic permutations of the five arms as five-record quintets",
        "(slot_pos = cell_index*600 + permutation*5 + position). The design is",
        "fully balanced — each arm launches 120 times per cell per rep, exactly",
        "24 times in each quintet position, every ordered arm pair in both",
        "relative orders equally. Paired per-rep log ratios of 120-record arm",
        "means; geometric mean with 95% two-sided Student-t interval (df 8,",
        "t=2.306). `final B` is the realloc chain's computed ACTUAL endpoint.",
        "", "| cell | ops | final B | " +
        " | ".join(f"ns/op {a}" for a in ARMS) +
        " | sefer/mi gm [95% CI] | usable/mi | usable/sefer | realloc-move/mi | realloc-move/sefer | alloc-only/mi | alloc-only/sefer |",
        "|---|---:|---:|" + "---:|" * 5 + "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        fin = FINAL_SIZES.get(r["cell"], "—")
        g = lambda p: f"{r['gm'][p]:.3f} [{r['lo'][p]:.3f}; {r['hi'][p]:.3f}]"
        md.append(
            f"| {r['cell']} | {r['ops']} | {fin} | " +
            " | ".join(f"{r['ns'][a]:.3f}" for a in ARMS) + " | " +
            " | ".join(g(p) for p in (("sefer", "mi"),
                                      ("sefer-usable-prefix", "mi"),
                                      ("sefer-usable-prefix", "sefer"),
                                      ("sefer-realloc-move", "mi"),
                                      ("sefer-realloc-move", "sefer"),
                                      ("sefer-alloc-only", "mi"),
                                      ("sefer-alloc-only", "sefer"))) + " |")
    x125 = FINAL_SIZES["realloc-x1p25-1mib-copied"]
    md += [
        "",
        f"> **WARNING (x1.25 cells):** this r34_23-capped (max_steps=32) chain",
        f"ends at {x125} B (~{x125 // 1024} KiB), NOT the 1 MiB endpoint",
        "labelled in its historical cell name.",
        "", "Phase table: probe-reported per-phase medians per arm (1080",
        "launches per arm per cell; `—` = no samples): page faults (minflt,",
        "majflt), CPU (stime us), RSS KiB Δ, AnonHugePages KiB Δ and",
        "AnonHugePages KiB at phase end; five arms per column, manifest arm",
        "order.", "",
        "| cell | phase | " + " | ".join(
            f"{m} mi / sefer / alloc-only / realloc-move / usable" for m in
            ("minflt", "majflt", "stime us", "RSS KiB Δ",
             "anon huge KiB Δ", "anon huge KiB end")) + " |",
        "|---|---|" + "---|" * 6,
    ]
    _PHASE_METRICS = (("minflt",), ("majflt",), ("stime_us",),
                      ("rss_kb_delta",), ("anon_huge_kb_delta",),
                      ("anon_huge_kb_end",))
    for e in phases:
        for p in PHASES:
            cells = []
            for keys in _PHASE_METRICS:
                k = keys[0]
                cells.append(" / ".join(_fmt(e[f"{a}_{p}_{k}"]) for a in ARMS))
            md.append(f"| {e['cell']} | {p} | " + " | ".join(cells) + " |")
    md += [
        "", "Config oracle: every Sefer launch carries a strict thp_config",
        "(requested == resolved == process, mode Always, budget 0, gradient",
        "CAUTIOUS, zero conflict deltas, charged_bytes_delta exactly 0 under",
        "the requested budget of 0); default sefer min_bytes is the 8 MiB",
        f"default tuple, configured arms 1 MiB. All {oracle['n']} Sefer",
        f"launches validated; advised_bytes_delta spans {oracle['adv_min']}.."
        f"{oracle['adv_max']} B. advised bytes do NOT guarantee huge-page",
        "residency — the phase RSS/AnonHugePages medians above are the",
        "residency evidence.", "",
        "Activation summary (fresh-advice telemetry, all deltas non-negative,",
        "attempts > 0 iff submitted bytes > 0). The EXPECTED_ATTEMPTS oracle is",
        "derived from the Stage-A source geometry (ThpAdvice::GRANULE = 2 MiB,",
        "SEGMENT = 4 MiB, usable span rounds header_offset+request up to SEGMENT):",
        "z1m-fresh configured-UsablePrefix arms submit exactly 4 MiB per alloc",
        "attempt (positive count is cache-dependent); z1m-warm alloc is exactly",
        "zero (every timed replacement reuses the mapping it just freed); the",
        "COLD x2 cell shows UsablePrefix realloc_move EXACTLY ONCE with 8 MiB",
        "(SMALL_MAX=258752 B: the first Large-classified 256 KiB move is below",
        "the 1 MiB request threshold so advise_fresh_large returns before any",
        "positive advice; the 4 MiB span covers in-place growth through 1 MiB",
        "and 2 MiB; only the final 4 MiB destination does not fit that span",
        "and requests the fresh 8 MiB usable span) and the WARM x2 cell shows",
        "the same ONCE with 8 MiB (setup already warmed to 1 MiB);",
        "sefer-realloc-move shows PayloadPrefix realloc_move EXACTLY ONCE",
        "with 4 MiB on BOTH x2 cells (the 1 MiB and in-place 2 MiB steps floor to",
        "zero); every other oracle origin (and",
        "the 8 MiB default sefer everywhere) is exactly zero; AllocOnly has no",
        "realloc_move origin anywhere. The table reports the ACTUAL exact totals:",
        "",
        "| arm | alloc attempts | alloc bytes | realloc_move attempts | realloc_move bytes |",
        "|---|---:|---:|---:|---:|",
    ]
    for arm in SEFER_ARMS:
        t = oracle["tele"][arm]
        md.append(f"| {arm} | {t['alloc']} | {t['alloc_bytes']} | "
                  f"{t['realloc_move']} | {t['realloc_move_bytes']} |")
    md.append("| mi | null | null | null | null |")
    return "\n".join(md) + "\n"


def build(jsonl_path):
    id_ = parse_identity(os.path.join(os.path.dirname(os.path.abspath(jsonl_path)),
                                      "machine.txt"))
    return build_report(parse_jsonl(jsonl_path), id_)


def check(jsonl_path, report_path):
    try:
        with open(report_path, "r", encoding="utf8", newline="") as f:
            expected = f.read()
        return build(jsonl_path) == expected
    except (AssertionError, SystemExit):
        return False


# ── Synthetic fixture + negative controls ────────────────────────────────────
def _gradient_debug(g):
    """Python formatter mirroring the Rust `{:?}` Debug derive on
    LargeThpGradient (fields in declaration order, curve variant last)."""
    return ("LargeThpGradient {{ down_shift: {down_shift}, up_shift: {up_shift}, "
            "mean_shift: {mean_shift}, anchor_raw: {anchor_raw}, "
            "floor_raw: {floor_raw}, gain_num: {gain_num}, gain_den: {gain_den}, "
            "curve: {curve} }}".format(**g))


CAUTIOUS_FIELDS = {"down_shift": 2, "up_shift": 5, "mean_shift": 5,
                   "anchor_raw": 0, "floor_raw": 214748365,
                   "gain_num": 5, "gain_den": 4, "curve": "Linear"}
assert _gradient_debug(CAUTIOUS_FIELDS) == CAUTIOUS_GRADIENT_DEBUG, \
    "formatted CAUTIOUS Debug literal mismatch"


# ==================================== selftest ====================================
# The synthetic fixture builder + negative controls live in the sibling
# p337_reducer_selftest.py (importlib-loaded from this file's directory, so
# `python3 -I p337_reducer.py --selftest` works: -I never adds the script
# dir to sys.path). The loader injects the reducer symbols the sibling's
# controls need into its module globals after exec_module (the sibling's
# module level never touches them, so call-time resolution sees them).

_SELFTEST_SIBLING = "p337_reducer_selftest.py"
_SELFTEST_EXPORTS = (
    "REPS", "FAMILY", "ARMS", "PERMS", "CELLS", "CELL_OPS", "TOTAL",
    "X2_CELLS", "DEFAULT_MIN_BYTES", "CONFIGURED_MIN_BYTES", "GRANULE_BYTES",
    "SEGMENT_BYTES", "ALLOC_USABLE_ATTEMPT_BYTES", "RM_X2_USABLE_BYTES",
    "RM_X2_PAYLOAD_BYTES", "X2_COLD_CELL", "WORKLOAD", "CAUTIOUS_FIELDS",
    "_gradient_debug", "parse_jsonl", "parse_identity", "build_report",
    "build", "check")


def selftest():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        _SELFTEST_SIBLING)
    spec = importlib.util.spec_from_file_location("p337_reducer_selftest", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load selftest module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for k in _SELFTEST_EXPORTS:
        setattr(mod, k, globals()[k])
    return mod.selftest()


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
        print(f"p337 --check: ok ({args.input})")
        return
    report = build(args.input)
    if args.report:
        with open(args.report, "w", encoding="utf8", newline="") as f:
            f.write(report)
    else:
        sys.stdout.write(report)


if __name__ == "__main__":
    main()
