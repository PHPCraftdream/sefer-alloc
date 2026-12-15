#!/usr/bin/env python3
"""P429 large-dense lever slot tooling: strict loader, activation/window
validation, per-rep workload identity, rotation journals, and the
preregistered reducer.

Imports the strict JSON loader/reducer support from the landed P426/P427
slot tools (NO code copies):

  - docs/perf/p426/p426_slot_tools.py : strict_json_loads (duplicate-key
    rejection), Fail
  - docs/perf/p427/p427_slot_tools.py : paired_stats / tcrit_975
    (two-sided Student t on log ratios, df = REPS - 1 = 19)

JUDGE DIAGNOSTIC CONTRACT (coordinated with the Rust judge task; this file
is tooling only and does NOT implement the judge). Diagnostic records
(large_dense / large) carry exactly two NEW root objects:

  p429_activation
    sefer arms: object with
      applicable: true
      requested / publication / resolved: exact maps
        {prefault_fresh_large: bool, prefer_used_large_prefix: bool}
      config_conflicts_delta: non-negative integer
      independent_p381_large_cache_hits_delta: non-negative integer
        per-process delta of the #381 BENCH-ONLY `P381_LARGE_CACHE_HITS`
        counter over the timed region: the INDEPENDENT cache-hit oracle
        (own population, NOT derived from the P481 counters). On the
        prefix-enabled label (`sefer_prefer_prefix`, BOTH scenarios) it
        MUST equal `counters.prefix_hits`; elsewhere type-checked only.
      counters: exact map
        {prefault_eligible_calls, prefault_kernel_accepted,
         prefault_refusals, prefix_hits, prefix_deviations}
        non-negative integer per-process deltas
      supported_kernel: bool
    mi / sys: the SAME root object with applicable:false and EVERY map,
    integer, and boolean set to JSON null (explicitly N/A, NEVER zero).

  p429_windows
    exact map {alloc, write, free}; each phase is
    {ns, count, bytes} with non-negative integers. `bytes` NEVER means an
    actual write volume in general:
      alloc.bytes / free.bytes = the SUM OF THE REQUESTED alloc/free
        payload sizes represented by the operations (the judge adds each
        operation's requested size; it does NOT count bytes written);
      write.bytes = the ACTUAL one-byte page stores of `touch_pages`, so
        for large_dense write.count == write.bytes (exactly one written
        byte per touched 4 KiB page) and for `large` the whole write phase
        is EXACTLY zero ns/count/bytes.
    alloc includes the allocator call + `Run::alloc` first/last canary
    writes; write is the separate `touch_pages` phase for large_dense;
    free includes `Run::free`. Invariant pairs enforced on EVERY record:
    alloc.count == free.count, alloc.bytes == free.bytes (both scenarios
    free every allocation) and write.bytes == write.count. These are
    DIAGNOSTIC-series-only records.

Label -> requested configuration (what the slot asked the judge to run):
  sefer               false,false
  sefer_off_control   false,false
  sefer_prefault      true,false
  sefer_prefer_prefix false,true
  mi / sys            N/A (applicable:false, everything else null)

FAIL-CLOSED: the reducer REQUIRES both objects with the exact shapes above.
A missing activation object, missing windows, a shape/type violation, a
requested-configuration mismatch, publication/resolved != requested, a
nonzero config_conflicts_delta, a prefix-enabled
independent_p381_large_cache_hits_delta != counters.prefix_hits, a
violated window invariant pair (alloc.count == free.count,
alloc.bytes == free.bytes, write.bytes == write.count), an IMPOSSIBLE
ZERO window (alloc/free counts > 0; large_dense write.count/write.bytes
> 0; large write stays EXACTLY zero), a permuted diagnostic `arm` (it
must equal BASE_ARM[label], as the clean loader already requires), or a
per-rep workload-identity mismatch
(checksum/seed/scale across all labels, plus `ops` when reported; also
clean vs diag of the same rep, whose seeds must match) is a hard failure
(exit 1). The one support-conditional case is a prefault ON record on an
UNSUPPORTED kernel: the prefault family is classified UNKNOWN with an
explicit reason, never a false win.

ACTIVATION GO CEILING (BLOCKING, design §5.1): the P481 readback has
NO `MADV_POPULATE_WRITE` BYTE count, so populate work is never verified
byte-for-byte. Every activation verdict is capped at ACTIVATION_CEILING
("PLAUSIBLE/INSUFFICIENT по байтам"), no activation GO is ever emitted,
and the reducer carries a global/per-family qualification plus a
BLOCKING blocker. Wall-clock paired statistics stay SEPARATE and are
never promoted to an activation GO. This does NOT permit modifying
product code.

Env-distinction rule: the label env var WJ_P429_LABEL is REQUIRED and
must be NONEMPTY. Absent and present-but-empty are distinct conditions;
present-empty is a hard failure (never treated as absent).

peak_rss is in BYTES in every landed record (P427 commit
"bench(perf): P427 reducer reads the judge's peak_rss as bytes, not KiB");
the memory rule divides by 1,048,576 exactly once.

CLI:
  p429_slot_tools.py collect  <scenario> <outdir>
  p429_slot_tools.py oracle   <scenario> <outdir>   # activation precheck
  p429_slot_tools.py reduce   <scenario> <outdir>
  p429_slot_tools.py --selftest                     # synthetic fixtures

No measured-data results and no default recommendation are produced by
this file; it is measurement-only tooling.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import statistics
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# Isolated mode (-I/-P) does NOT put the script dir on sys.path; inserting it
# lets the LAZY `p429_selftest` import inside run_selftest resolve.
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "p426"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "p427"))

from p426_slot_tools import Fail, strict_json_loads  # noqa: E402
from p427_slot_tools import paired_stats, tcrit_975  # noqa: E402,F401

# --- Slot constants --------------------------------------------------------

SCENARIOS = ("large_dense", "large")   # dense treatment; large = sparse control
SEFER_LABELS = ("sefer", "sefer_off_control", "sefer_prefault",
                "sefer_prefer_prefix")
NON_APPLICABLE_LABELS = ("mi", "sys")
CLEAN_LABELS = SEFER_LABELS + NON_APPLICABLE_LABELS
# Base arm the judge CLI invokes for each label (the judge arm parser is
# NOT extended by a base-arm change; the two lever arms are NEW judge arms).
BASE_ARM = {"sefer": "sefer", "sefer_off_control": "sefer",
            "sefer_prefault": "sefer_prefault",
            "sefer_prefer_prefix": "sefer_prefer_prefix",
            "mi": "mi", "sys": "sys"}
# Label -> (prefault_fresh_large, prefer_used_large_prefix) as REQUESTED.
EXPECTED_REQUEST = {
    "sefer": (False, False),
    "sefer_off_control": (False, False),
    "sefer_prefault": (True, False),
    "sefer_prefer_prefix": (False, True),
}
# `sefer` appears TWICE in the rotation: the FIRST sample is the reference
# `sefer` label, the SECOND is the OFF control (`sefer_off_control`) - an
# identical baseline arm used only as a repeatability/OFF-validity control.
OFF_CONTROL_LABEL = "sefer_off_control"
LEVER_PAIRS = {"sefer_prefault": "sefer", "sefer_prefer_prefix": "sefer"}
CLEAN_REPS = 20
DIAG_REPS = 5
DF = CLEAN_REPS - 1                    # 19, per preregistration

# Preregistered thresholds (P429 design doc, verbatim before any data):
WIN_CEIL = 0.95        # upper 95% CI <= 0.95 AND significant => >=5% win
REJECT_FLOOR = 0.95    # lower CI > 0.95 => reject the >=5% win
OFF_CTRL_BAND = (0.98, 1.02)   # OFF-control/OFF CI must be entirely inside
PARITY_CEIL = 1.10     # parity only if upper CI ON/mi <= 1.10
SPARSE_HARM_CEIL = 1.00  # sparse ON/OFF upper CI must be <= 1.00
RSS_RATIO_RULE = 1.10
RSS_DELTA_MIB = 64.0

# BLOCKING (design §5.1): the P481 readback has NO `MADV_POPULATE_WRITE`
# BYTE count, so populate work is never byte-verified: no activation
# verdict may exceed ACTIVATION_CEILING and no activation GO is emitted.
# This limitation does NOT permit modifying product code.
ACTIVATION_CEILING = "PLAUSIBLE/INSUFFICIENT по байтам"
POPULATE_BYTES_BLOCKER = (
    "байты populate не сверяются: нужен счётчик байтов в продукте или "
    "согласованное изменение критерия")

# Diagnostic root keys attached by the slot. The REAL G1 judge stdout
# record (enabled.rs JSON, :980) carries NEITHER root `rep` NOR root
# `slot_arm` - the slot injects BOTH as NEW root keys. A collision with
# an existing judge key is a hard failure.
INJECTED_KEYS = ("rep", "slot_arm")

LABEL_ENV = "WJ_P429_LABEL"

# --- Judge diagnostic contract ---------------------------------------------

P429_ACTIVATION = "p429_activation"
P429_WINDOWS = "p429_windows"
# Independent oracle: the #381 `P381_LARGE_CACHE_HITS` delta (NOT a P481
# counter); must equal `counters.prefix_hits` on the prefix-enabled label.
P381_FIELD = "independent_p381_large_cache_hits_delta"
ACT_ROOT_KEYS = ("applicable", "requested", "publication", "resolved",
                 P381_FIELD, "config_conflicts_delta", "counters",
                 "supported_kernel")
CONFIG_KEYS = ("prefault_fresh_large", "prefer_used_large_prefix")
COUNTER_KEYS = ("prefault_eligible_calls", "prefault_kernel_accepted",
                "prefault_refusals", "prefix_hits", "prefix_deviations")
PHASES = ("alloc", "write", "free")
PHASE_KEYS = ("ns", "count", "bytes")
# Diagnostic-only keys: the CLEAN series must NOT carry them.
DIAG_ONLY_KEYS = (P429_ACTIVATION, P429_WINDOWS, "phase_deltas")

# Workload identity: the slot uses ONE seed per rep for all six labels
# (BASE_SEED + rep) in BOTH series. The reducer therefore compares the
# checksum/seed/scale of every record and, when the record reports it, the
# operation count `ops`; clean and diagnostic records of the SAME rep are
# compared too, and their seeds must match (a clean/diag seed mismatch is a
# slot/workload identity defect, not two unrelated runs).
IDENTITY_KEYS = ("checksum", "seed", "scale")
IDENTITY_OPT_KEY = "ops"


def _is_nonneg_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _is_bool(v) -> bool:
    return isinstance(v, bool)


def _exact_keys(obj: dict, keys, what: str, field: str) -> None:
    if set(obj.keys()) != set(keys):
        raise Fail(f"{what}: {field} keys {sorted(obj.keys())} != "
                   f"{sorted(keys)} (exact key set required)")


def _neg_int(v, what: str, field: str) -> int:
    if not _is_nonneg_int(v):
        raise Fail(f"{what}: {field} must be a non-negative integer, "
                   f"got {v!r}")
    return v


# --- Slot-label record loading ---------------------------------------------

def parse_judge_stdout(text: str, what: str) -> dict:
    """Parse judge stdout where RESULT lines PRECEDE the single JSON line.

    Only the ONE JSON object line is parsed (strictly, duplicate keys are an
    error); the RESULT lines are preserved verbatim on the record under the
    NEW key `result_lines` and are never interpreted as data.
    """
    lines = text.split("\n")
    json_idx = [i for i, l in enumerate(lines) if l.strip().startswith("{")]
    if len(json_idx) != 1:
        raise Fail(f"{what}: expected exactly one JSON line, "
                   f"found {len(json_idx)}")
    rec = strict_json_loads(lines[json_idx[0]], what)
    if not isinstance(rec, dict):
        raise Fail(f"{what}: record is not a JSON object")
    rec["result_lines"] = [l for l in lines[:json_idx[0]] if l.strip()]
    return rec


def inject_slot_keys(rec: dict, slot_arm: str, rep: int, what: str) -> None:
    """Attach the slot labels.

    The REAL G1 judge stdout record (enabled.rs JSON) carries NEITHER a
    root `rep` NOR a root `slot_arm`: the slot therefore injects BOTH as
    NEW root keys. A collision with EITHER existing judge key is a hard
    failure; `rep` is never validated as preexisting.
    """
    for key, val in (("rep", rep), ("slot_arm", slot_arm)):
        if key in rec:
            raise Fail(f"{what}: {key} {rec[key]!r} already present (an "
                       "injected key colliding with an EXISTING judge key "
                       "is a hard failure; rep and slot_arm must be NEW "
                       "root keys)")
        rec[key] = val


def check_injected_keys(rec: dict, slot_arm: str, rep: int, what: str) -> None:
    """Verify the slot labels on an ALREADY-COLLECTED record."""
    if rec.get("rep") != rep or rec.get("slot_arm") != slot_arm:
        raise Fail(f"{what}: injected labels rep={rec.get('rep')!r} "
                   f"slot_arm={rec.get('slot_arm')!r} do not match the "
                   f"file identity rep={rep!r} slot_arm={slot_arm!r}")


def check_env_label(env_value: str | None, what: str) -> None:
    """Absent != present-empty: present-empty is a hard failure."""
    if env_value is None:
        raise Fail(f"{what}: {LABEL_ENV} is ABSENT (the slot must export it "
                   "for every judge invocation)")
    if env_value == "":
        raise Fail(f"{what}: {LABEL_ENV} is present but EMPTY (present-empty "
                   f"is distinct from absent and is rejected)")


# --- Workload identity validation ------------------------------------------


def record_identity(rec: dict, what: str) -> dict:
    """Extract one record's workload identity.

    `checksum`, `seed`, and `scale` are REQUIRED (a missing or null value is
    a hard failure); `ops` is compared only when the record reports it.
    """
    out = {}
    for k in IDENTITY_KEYS:
        v = rec.get(k)
        if v is None:
            raise Fail(f"{what}: required workload identity key {k!r} is "
                       "missing (same checksum/seed/scale per rep)")
        out[k] = v
    out[IDENTITY_OPT_KEY] = rec.get(IDENTITY_OPT_KEY)
    return out


def compare_identity(idents: dict[str, dict], what: str) -> dict:
    """Every label of ONE series rep must share ONE workload identity.

    Compares checksum, seed, and scale across all labels of the rep and,
    when both records report it, `ops`. Any difference is a hard failure
    (the slot runs the same workload per rep for every label). Returns the
    shared identity.
    """
    labels = list(idents)
    ref_lab = labels[0]
    ref = idents[ref_lab]
    for lab in labels[1:]:
        cur = idents[lab]
        for k in IDENTITY_KEYS:
            if cur[k] != ref[k]:
                raise Fail(f"{what}: workload identity mismatch: {lab} "
                           f"{k}={cur[k]!r} != {ref_lab} {k}={ref[k]!r} "
                           "(same checksum/seed/scale per rep across ALL "
                           "labels)")
        a, b = ref[IDENTITY_OPT_KEY], cur[IDENTITY_OPT_KEY]
        if a is not None and b is not None and a != b:
            raise Fail(f"{what}: workload identity mismatch: {lab} "
                       f"{IDENTITY_OPT_KEY}={b!r} != {ref_lab} "
                       f"{IDENTITY_OPT_KEY}={a!r} (same workload per rep)")
    return ref


def compare_series_identity(clean: dict, diag: dict, rep: int,
                            scenario: str) -> None:
    """Clean vs diagnostic record of the SAME rep.

    The slot passes BASE_SEED + rep to BOTH series, so the seeds MUST be
    equal. A differing clean/diag seed is a slot/workload identity defect
    and fails closed (the two records are never treated as unrelated runs).
    Equal seeds mean the same workload, so the two builds must also agree on
    checksum, scale, and (when both report it) `ops`.
    """
    if clean["seed"] != diag["seed"]:
        raise Fail(f"{scenario}: clean/diag seed mismatch rep{rep}: clean "
                   f"seed={clean['seed']!r} != diag seed={diag['seed']!r} "
                   "(slot passes BASE_SEED + rep to BOTH series)")
    for k in ("checksum", "scale"):
        if clean[k] != diag[k]:
            raise Fail(f"{scenario}: clean/diag workload identity mismatch "
                       f"rep{rep}: clean {k}={clean[k]!r} != diag "
                       f"{k}={diag[k]!r} (same seed must mean the same "
                       "workload)")
    a, b = clean[IDENTITY_OPT_KEY], diag[IDENTITY_OPT_KEY]
    if a is not None and b is not None and a != b:
        raise Fail(f"{scenario}: clean/diag workload identity mismatch "
                   f"rep{rep}: {IDENTITY_OPT_KEY} {a!r} != {b!r}")


def load_clean_record(path: str, scenario: str, label: str, rep: int,
                      env_value: str | None) -> dict:
    """Load one clean-series record with full identity validation."""
    check_env_label(env_value, path)
    if env_value != label:
        raise Fail(f"{path}: {LABEL_ENV}={env_value!r} != label {label!r}")
    rec = strict_json_loads(open(path, encoding="utf-8").read(), path)
    if not isinstance(rec, dict):
        raise Fail(f"{path}: record is not a JSON object")
    check_injected_keys(rec, label, rep, path)
    if rec.get("scenario") != scenario:
        raise Fail(f"{path}: scenario mismatch: {rec.get('scenario')!r} "
                   f"!= {scenario!r}")
    want_arm = BASE_ARM[label]
    if rec.get("arm") != want_arm:
        raise Fail(f"{path}: arm mismatch: {rec.get('arm')!r} != "
                   f"{want_arm!r}")
    if rec.get("scale") is None:
        raise Fail(f"{path}: scale field missing")
    for key in ("ns_per_op", "peak_rss", "checksum", "seed", "ops"):
        if rec.get(key) is None:
            raise Fail(f"{path}: required clean-series key {key!r} missing")
    if not isinstance(rec["peak_rss"], int) or isinstance(
            rec["peak_rss"], bool) or rec["peak_rss"] <= 0:
        raise Fail(f"{path}: peak_rss must be a positive integer in BYTES, "
                   f"got {rec['peak_rss']!r}")
    for key in DIAG_ONLY_KEYS:
        if key in rec:
            raise Fail(f"{path}: clean-series record must NOT carry {key!r} "
                       "(clean build is diagnostic-free)")
    return rec


# --- Activation contract validation ----------------------------------------

def _config_map(obj, what: str, field: str) -> dict:
    if not isinstance(obj, dict):
        raise Fail(f"{what}: p429_activation.{field} must be an object, "
                   f"got {obj!r}")
    _exact_keys(obj, CONFIG_KEYS, what, f"p429_activation.{field}")
    for k in CONFIG_KEYS:
        if not _is_bool(obj[k]):
            raise Fail(f"{what}: p429_activation.{field}.{k} must be a "
                       f"boolean, got {obj[k]!r}")
    return obj


def _counters_map(obj, what: str) -> dict:
    if not isinstance(obj, dict):
        raise Fail(f"{what}: p429_activation.counters must be an object, "
                   f"got {obj!r}")
    _exact_keys(obj, COUNTER_KEYS, what, "p429_activation.counters")
    for k in COUNTER_KEYS:
        _neg_int(obj[k], what, f"p429_activation.counters.{k}")
    return obj


def activation_check(rec: dict, label: str, scenario: str,
                     what: str) -> dict:
    """Validate `p429_activation` against label/scenario; FAIL CLOSED.

    Returns {"applicable", "prefault", "prefix", "supported_kernel",
    "counters", P381_FIELD} where the family statuses are:
      "on_ok" | "off_ok" | "unknown_unsupported_kernel"  (prefault)
      "on_ok" | "off_ok"                                  (prefix)
      None for mi/sys (explicitly N/A, never zero).
    Every schema/type/identity conflict raises Fail.
    """
    if label not in CLEAN_LABELS:
        raise Fail(f"{what}: unknown slot label {label!r}")
    act = rec.get(P429_ACTIVATION)
    if act is None:
        raise Fail(f"{what}: missing activation: root object "
                   f"{P429_ACTIVATION!r} is ABSENT (fail closed)")
    if not isinstance(act, dict):
        raise Fail(f"{what}: {P429_ACTIVATION} must be an object, "
                   f"got {act!r}")
    _exact_keys(act, ACT_ROOT_KEYS, what, P429_ACTIVATION)
    if not _is_bool(act["applicable"]):
        raise Fail(f"{what}: {P429_ACTIVATION}.applicable must be a "
                   f"boolean, got {act['applicable']!r}")
    if label in NON_APPLICABLE_LABELS:
        if act["applicable"] is not False:
            raise Fail(f"{what}: {label} must be N/A with applicable:false, "
                       f"got {act['applicable']!r}")
        for k in ("requested", "publication", "resolved", P381_FIELD,
                  "config_conflicts_delta", "counters", "supported_kernel"):
            if act[k] is not None:
                raise Fail(f"{what}: {label} is N/A: "
                           f"{P429_ACTIVATION}.{k} must be JSON null "
                           f"(explicitly N/A, never zero), got {act[k]!r}")
        return {"applicable": False, "prefault": None, "prefix": None,
                "supported_kernel": None, "counters": None,
                P381_FIELD: None}
    if act["applicable"] is not True:
        raise Fail(f"{what}: sefer arm {label} must report "
                   f"applicable:true, got {act['applicable']!r}")
    requested = _config_map(act["requested"], what, "requested")
    publication = _config_map(act["publication"], what, "publication")
    resolved = _config_map(act["resolved"], what, "resolved")
    want_pf, want_px = EXPECTED_REQUEST[label]
    want = {"prefault_fresh_large": want_pf,
            "prefer_used_large_prefix": want_px}
    if requested != want:
        raise Fail(f"{what}: requested configuration {requested} != "
                   f"label {label} identity {want} (request identity)")
    if publication != requested:
        raise Fail(f"{what}: publication {publication} != requested "
                   f"{requested}")
    if resolved != requested:
        raise Fail(f"{what}: resolved {resolved} != requested {requested} "
                   "(request/resolved mismatch)")
    conf = _neg_int(act["config_conflicts_delta"], what,
                    f"{P429_ACTIVATION}.config_conflicts_delta")
    if conf != 0:
        raise Fail(f"{what}: config_conflicts_delta {conf} != 0")
    indep = _neg_int(act[P381_FIELD], what, f"{P429_ACTIVATION}.{P381_FIELD}")
    counters = _counters_map(act["counters"], what)
    if not _is_bool(act["supported_kernel"]):
        raise Fail(f"{what}: {P429_ACTIVATION}.supported_kernel must be a "
                   f"boolean, got {act['supported_kernel']!r}")
    c = counters
    if c["prefix_deviations"] > c["prefix_hits"]:
        raise Fail(f"{what}: prefix_deviations {c['prefix_deviations']} > "
                   f"prefix_hits {c['prefix_hits']} (deviations <= hits)")
    if requested["prefault_fresh_large"]:
        if act["supported_kernel"] is False:
            prefault = "unknown_unsupported_kernel"
        else:
            if c["prefault_refusals"] > 0:
                raise Fail(f"{what}: prefault ON supported kernel: refusals "
                           f"{c['prefault_refusals']} > 0 (rejected)")
            if c["prefault_eligible_calls"] <= 0:
                raise Fail(f"{what}: prefault ON: eligible calls "
                           f"{c['prefault_eligible_calls']} must be > 0 "
                           "(no activation)")
            if c["prefault_kernel_accepted"] != c["prefault_eligible_calls"]:
                raise Fail(f"{what}: prefault ON: accepted "
                           f"{c['prefault_kernel_accepted']} != eligible "
                           f"{c['prefault_eligible_calls']}")
            prefault = "on_ok"
    else:
        for k in ("prefault_eligible_calls", "prefault_kernel_accepted",
                  "prefault_refusals"):
            if c[k] != 0:
                raise Fail(f"{what}: prefault OFF ({label}): {k} "
                           f"{c[k]} != 0")
        prefault = "off_ok"
    if requested["prefer_used_large_prefix"]:
        # THE independent oracle: the #381 P381 large-cache-hit delta must
        # equal the P481 `counters.prefix_hits` population on the
        # prefix-enabled label (both scenarios). A disagreement means the
        # claimed prefix hits are not corroborated by the independent
        # counter; such a record is a counterfactual (mutated) fixture and
        # is rejected.
        if indep != c["prefix_hits"]:
            raise Fail(
                f"{what}: {P429_ACTIVATION}.{P381_FIELD} {indep} != "
                f"counters.prefix_hits {c['prefix_hits']} on the "
                "prefix-enabled label (the P381 large-cache-hit counter is "
                "the INDEPENDENT oracle; a disagreement is a counterfactual "
                "fixture and is rejected)")
        if scenario == "large_dense":
            if c["prefix_hits"] <= 0:
                raise Fail(f"{what}: prefix ON dense: prefix_hits "
                           f"{c['prefix_hits']} must be > 0")
            if c["prefix_deviations"] <= 0:
                raise Fail(f"{what}: prefix ON dense: prefix_deviations "
                           f"{c['prefix_deviations']} must be > 0 (at least "
                           "one changed selection)")
        # Sparse control (`large`): activation only requires
        # deviations <= hits (already checked); no deviation minimum.
        prefix = "on_ok"
    else:
        for k in ("prefix_hits", "prefix_deviations"):
            if c[k] != 0:
                raise Fail(f"{what}: prefix OFF ({label}): {k} {c[k]} != 0")
        prefix = "off_ok"
    return {"applicable": True, "prefault": prefault, "prefix": prefix,
            "supported_kernel": act["supported_kernel"],
            "counters": dict(c), P381_FIELD: indep}


# --- Window contract validation --------------------------------------------

def windows_check(rec: dict, scenario: str, what: str) -> dict:
    """Validate `p429_windows` exact shape/types; FAIL CLOSED.

    {alloc, write, free} each {ns, count, bytes} non-negative integers.
    `alloc.bytes`/`free.bytes` are the SUM OF THE REQUESTED alloc/free
    payload sizes represented by the operations (never an actual write
    volume); `write.bytes` is the ACTUAL number of one-byte `touch_pages`
    stores. Enforced invariant pairs: alloc.count == free.count,
    alloc.bytes == free.bytes, and write.bytes == write.count.
    IMPOSSIBLE ZERO windows are rejected: both scenarios allocate AND
    free their large objects, so alloc.count > 0 and free.count > 0;
    `large_dense` additionally always stores at least one payload byte,
    so write.count > 0 AND write.bytes > 0.
    For `large` the write phase is EXACTLY zero ns/count/bytes (the sparse
    control has no touch_pages phase).
    """
    w = rec.get(P429_WINDOWS)
    if w is None:
        raise Fail(f"{what}: missing windows: root object {P429_WINDOWS!r} "
                   "is ABSENT (fail closed)")
    if not isinstance(w, dict):
        raise Fail(f"{what}: {P429_WINDOWS} must be an object, got {w!r}")
    _exact_keys(w, PHASES, what, P429_WINDOWS)
    for ph in PHASES:
        cell = w[ph]
        if not isinstance(cell, dict):
            raise Fail(f"{what}: {P429_WINDOWS}.{ph} must be an object, "
                       f"got {cell!r}")
        _exact_keys(cell, PHASE_KEYS, what, f"{P429_WINDOWS}.{ph}")
        for k in PHASE_KEYS:
            _neg_int(cell[k], what, f"{P429_WINDOWS}.{ph}.{k}")
    if scenario == "large":
        for k in PHASE_KEYS:
            if w["write"][k] != 0:
                raise Fail(f"{what}: {P429_WINDOWS}.write.{k} "
                           f"{w['write'][k]} != 0 for sparse control "
                           "`large` (write phase is exactly zero)")
    alloc, write, free = w["alloc"], w["write"], w["free"]
    # IMPOSSIBLE-ZERO rejection: a window where the workload allocated and
    # freed nothing cannot be a real run of either scenario.
    for ph in ("alloc", "free"):
        if w[ph]["count"] <= 0:
            raise Fail(f"{what}: {P429_WINDOWS}.{ph}.count "
                       f"{w[ph]['count']} must be > 0 (the scenario "
                       "allocates and frees its large objects)")
    if scenario == "large_dense":
        for k in ("count", "bytes"):
            if write[k] <= 0:
                raise Fail(f"{what}: {P429_WINDOWS}.write.{k} "
                           f"{write[k]} must be > 0 for large_dense (the "
                           "touch_pages phase always stores >= 1 byte)")
    if alloc["count"] != free["count"]:
        raise Fail(f"{what}: {P429_WINDOWS} invariant alloc.count "
                   f"{alloc['count']} != free.count {free['count']} "
                   "(every allocation is freed)")
    if alloc["bytes"] != free["bytes"]:
        raise Fail(f"{what}: {P429_WINDOWS} invariant alloc.bytes "
                   f"{alloc['bytes']} != free.bytes {free['bytes']} "
                   "(sum of the requested alloc/free payload sizes; both "
                   "scenarios free every allocation)")
    if write["bytes"] != write["count"]:
        raise Fail(f"{what}: {P429_WINDOWS}.write.bytes "
                   f"{write['bytes']} != write.count {write['count']} "
                   "(touch_pages writes exactly one byte per touched page, "
                   "so write.count == write.bytes; alloc/free.bytes are "
                   "SUMMED REQUESTED SIZES, not page-write bytes)")
    return w


# --- Rotation journals (true rotation, modeled after P428) -----------------

def _read_rotation(outdir: str, fname: str, reps: int,
                   what: str) -> dict[str, list[str]]:
    """Validate a rotation JOURNAL: one COMPLETE invocation sequence per
    rep, `rep label1 ... label6` (7 tokens). Filenames are NOT proof of
    order; this journal is. Fail closed on duplicate rep lines, missing/
    extra reps, wrong arity, or a non-exact cyclic sequence
    CLEAN_LABELS[(rep - 1 + k) % 6] for k = 0..5."""
    path = os.path.join(outdir, fname)
    seq: dict[str, list[str]] = {}
    try:
        fh = open(path, encoding="utf-8")
    except OSError as e:
        raise Fail(f"{what}: rotation journal {fname} missing: {e}") from None
    with fh:
        for raw in fh:
            parts = raw.split()
            if not parts:
                continue
            if len(parts) != 1 + len(CLEAN_LABELS):
                raise Fail(f"{what}: {fname} line {raw.strip()!r} must have "
                           f"EXACTLY {1 + len(CLEAN_LABELS)} tokens "
                           "`rep label1 ... label6` (a leader-only record is "
                           "NOT a valid order journal)")
            if parts[0] in seq:
                raise Fail(f"{what}: {fname} duplicate rep line for rep "
                           f"{parts[0]}")
            seq[parts[0]] = parts[1:]
    want_reps = {str(r) for r in range(1, reps + 1)}
    missing = sorted(want_reps - set(seq), key=int)
    if missing:
        raise Fail(f"{what}: {fname} missing reps (incomplete rotation "
                   f"journal): {missing[:8]}")
    extra = sorted(set(seq) - want_reps, key=int)
    if extra:
        raise Fail(f"{what}: {fname} unexpected reps: {extra[:8]}")
    for r in range(1, reps + 1):
        want = [CLEAN_LABELS[(r - 1 + k) % len(CLEAN_LABELS)]
                for k in range(len(CLEAN_LABELS))]
        if seq[str(r)] != want:
            raise Fail(f"{what}: {fname} rep{r} order {seq[str(r)]} != "
                       f"exact expected cyclic sequence {want} "
                       "(labels[(rep - 1 + k) % 6])")
    return seq


# --- Memory rule -----------------------------------------------------------


def rss_mib(peak_rss_bytes: int, what: str) -> float:
    if isinstance(peak_rss_bytes, bool) or not isinstance(peak_rss_bytes,
                                                          int) \
            or peak_rss_bytes <= 0:
        raise Fail(f"{what}: peak_rss must be positive BYTES, "
                   f"got {peak_rss_bytes!r}")
    return peak_rss_bytes / 1048576.0  # divide ONCE


def rss_rule_blocked(on_med_mib: float, off_med_mib: float) -> bool:
    """Preregistered: a cell exceeding BOTH 1.10x AND +64 MiB vs OFF blocks
    any recommendation."""
    return (on_med_mib > off_med_mib * RSS_RATIO_RULE
            and on_med_mib - off_med_mib > RSS_DELTA_MIB)


# --- Diagnostic-series validation ------------------------------------------


def diag_reps_for(scenario: str) -> int:
    return DIAG_REPS


def load_diag_record(outdir: str, scenario: str, label: str, rep: int) -> dict:
    path = os.path.join(outdir, f"diag_{scenario}_{label}_rep{rep}.json")
    rec = strict_json_loads(open(path, encoding="utf-8").read(), path)
    if not isinstance(rec, dict):
        raise Fail(f"{path}: record is not a JSON object")
    check_injected_keys(rec, label, rep, path)
    if rec.get("scenario") != scenario:
        raise Fail(f"{path}: scenario mismatch: {rec.get('scenario')!r} "
                   f"!= {scenario!r}")
    # The ACTUAL invoked arm must be the label's BASE_ARM (a permuted arm
    # record - label and arm disagree - is a hard failure), as for clean.
    want_arm = BASE_ARM[label]
    if rec.get("arm") != want_arm:
        raise Fail(f"{path}: arm mismatch: {rec.get('arm')!r} != "
                   f"{want_arm!r} (diagnostic record must invoke the "
                   "label's BASE_ARM; a permuted arm record is rejected)")
    return rec


def diag_validate(outdir: str, scenario: str) -> dict:
    """Validate activation + windows (+ rotation journal) for every
    diagnostic record, ALL six labels including mi/sys. Any violation is a
    hard Fail; the returned summary carries the family statuses. The
    workload identity (checksum/seed/scale, plus `ops` when reported) is
    compared across ALL labels of each rep and the shared per-rep identity
    is returned under "identity"."""
    reps = diag_reps_for(scenario)
    _read_rotation(outdir, "diag_order.txt", reps, "diag")
    records = []
    identities = {}
    for rep in range(1, reps + 1):
        idents = {}
        for label in CLEAN_LABELS:
            path = os.path.join(outdir, f"diag_{scenario}_{label}_"
                                        f"rep{rep}.json")
            rec = load_diag_record(outdir, scenario, label, rep)
            idents[label] = record_identity(rec, path)
            act = activation_check(rec, label, scenario, path)
            win = windows_check(rec, scenario, path)
            records.append({"rep": rep, "slot_arm": label,
                            "activation": act, "windows": win})
        identities[rep] = compare_identity(idents, f"{scenario}:diag rep{rep}")
    return {"scenario": scenario, "records": records,
            "identity": identities}


def aggregate_families(diag: dict) -> dict:
    """Per-family activation status across the diag reps."""
    out = {"sefer_prefault": {"prefault": "on_ok", "prefix": "off_ok"},
           "sefer_prefer_prefix": {"prefault": "off_ok", "prefix": "on_ok"}}
    unsupported = []
    for r in diag["records"]:
        lab = r["slot_arm"]
        if lab not in out:
            continue
        a = r["activation"]
        if not a["applicable"]:
            raise Fail(f"{diag['scenario']}: lever label {lab} rep{r['rep']} "
                       "reported applicable:false")
        if lab == "sefer_prefault":
            if a["prefix"] != "off_ok":
                raise Fail(f"{diag['scenario']}: sefer_prefault rep{r['rep']} "
                           f"prefix status {a['prefix']!r} != 'off_ok'")
            if a["prefault"] == "unknown_unsupported_kernel":
                unsupported.append(r["rep"])
                out[lab]["prefault"] = "unknown_unsupported_kernel"
        else:  # sefer_prefer_prefix
            if a["prefault"] != "off_ok":
                raise Fail(f"{diag['scenario']}: "
                           f"sefer_prefer_prefix rep{r['rep']} prefault "
                           f"status {a['prefault']!r} != 'off_ok'")
            if a["prefix"] != out[lab]["prefix"]:
                raise Fail(f"{diag['scenario']}: activation status "
                           f"inconsistent for {lab} rep{r['rep']}")
    out["_unsupported_prefault_reps"] = unsupported
    return out


# --- Activation qualification (BLOCKING populate-bytes limitation) ---------


def activation_qualification(fams: dict) -> dict:
    """Global + per-family ACTIVATION qualification (BLOCKING ceiling).

    The P481 readback has NO `MADV_POPULATE_WRITE` BYTE count, so populate
    work is never cross-checked byte-for-byte: every activation verdict is
    capped at ACTIVATION_CEILING, NO activation GO can ever be emitted,
    and the wall-clock statistics stay a separate section.
    """
    per_family = {}
    for lab in fams:
        if lab.startswith("_"):
            continue
        per_family[lab] = {"verdict": ACTIVATION_CEILING,
                           "activation_go": False,
                           "blocker": POPULATE_BYTES_BLOCKER}
    return {"global": ACTIVATION_CEILING, "activation_go": False,
            "families": per_family, "blocker": POPULATE_BYTES_BLOCKER,
            "wall_clock_stats_separate": True}


# --- Reducer summary -------------------------------------------------------


def reduce_clean(outdir: str, scenario: str) -> dict:
    """Preregistered clean-series decision summary (NO recommendation).

    For each lever (sefer_prefault, sefer_prefer_prefix), the paired ON/OFF
    ns_per_op series over the {CLEAN_REPS} reps gives a two-sided t on logs,
    df={DF}. Verbatim criteria:
      upper 95% CI <= 0.95 AND significant => >=5% win
      lower CI > 0.95 => reject the >=5% win
      CI crossing, invalid OFF control => unknown
    Activation/window validity is checked FIRST (fail closed); a valid
    activation contract no longer invalidates the family. Only a prefault
    ON record on an UNSUPPORTED kernel classifies the prefault family
    UNKNOWN with an explicit reason. Workload identity (checksum/seed/
    scale, plus `ops` when reported) must agree across ALL labels of every
    rep, and clean/diag records of the same rep must agree too (their seeds
    must match; a mismatch fails closed). The WALL-CLOCK `verdict_5pct` /
    parity / sparse-harm fields are reported SEPARATELY from activation:
    the activation qualification is capped at ACTIVATION_CEILING and
    `activation_go` is ALWAYS false (BLOCKING populate-bytes limitation,
    design §5.1). `usable_for_decision` reports suitability of the wall-clock
    evidence: it requires a valid OFF control and no unsupported prefault
    family. The populate-bytes blocker blocks activation_go only, not this
    wall-clock evidence suitability. OFF-invalid and unsupported-prefault
    verdicts are UNKNOWN and named in `unusable_reasons`.
    """
    _read_rotation(outdir, "clean_order.txt", CLEAN_REPS, "clean")
    off = []
    ctrl = []
    lever = {lab: [] for lab in LEVER_PAIRS}
    mi = []
    clean_ids = {}
    for rep in range(1, CLEAN_REPS + 1):
        recs = {}
        idents = {}
        for label in CLEAN_LABELS:
            path = os.path.join(outdir, f"clean_{scenario}_{label}_"
                                        f"rep{rep}.json")
            recs[label] = load_clean_record(path, scenario, label, rep,
                                            env_value=label)
            idents[label] = record_identity(recs[label], path)
        clean_ids[rep] = compare_identity(idents,
                                          f"{scenario}:clean rep{rep}")
        off.append(recs["sefer"]["ns_per_op"])
        ctrl.append(recs[OFF_CONTROL_LABEL]["ns_per_op"])
        for lab in lever:
            lever[lab].append(recs[lab]["ns_per_op"])
        mi.append(recs["mi"]["ns_per_op"])
    diag = diag_validate(outdir, scenario)
    for rep in range(1, min(CLEAN_REPS, diag_reps_for(scenario)) + 1):
        compare_series_identity(clean_ids[rep], diag["identity"][rep], rep,
                                scenario)
    fams = aggregate_families(diag)
    actq = activation_qualification(fams)
    summary: dict = {"scenario": scenario, "families": {},
                     "off_control": None, "memory": None,
                     "activation": fams, "blockers": []}
    for lab, nums in lever.items():
        st = paired_stats(nums, off, f"{scenario}:{lab}/sefer")
        verdict = "unknown"
        if st["ci_lo"] > REJECT_FLOOR:
            verdict = "reject_5pct_win"
        elif st["ci_hi"] <= WIN_CEIL:
            verdict = "win_5pct"
        st_mi = paired_stats(nums, mi, f"{scenario}:{lab}/mi")
        parity = True if st_mi["ci_hi"] <= PARITY_CEIL else None
        fam = {"stats": {k: st[k] for k in
                         ("geomean", "ci_lo", "ci_hi", "median")},
               "verdict_5pct": verdict,
               "parity_vs_mi": parity,
               "sparse_harm": (None if scenario != "large" else
                               st["ci_hi"] > SPARSE_HARM_CEIL),
               # Capped at the BLOCKING ceiling; `verdict_5pct` above is
               # WALL-CLOCK ONLY and is never an activation GO.
               "activation": actq["families"][lab],
               "wall_clock_stats_separate": True}
        summary["families"][lab] = fam
    # Global activation qualification + BLOCKING blocker: NO result can be
    # reported as GO for activation (see design §5.1).
    summary["activation_qualification"] = actq
    summary["activation_go"] = False
    summary["activation_go_blockers"] = [POPULATE_BYTES_BLOCKER]
    summary["blockers"].append(POPULATE_BYTES_BLOCKER)
    if fams["sefer_prefault"]["prefault"] == "unknown_unsupported_kernel":
        summary["families"]["sefer_prefault"]["verdict_5pct"] = "unknown"
        summary["families"]["sefer_prefault"]["invalidation"] = (
            "prefault ON on an UNSUPPORTED kernel (supported_kernel:false); "
            "the prefault family is UNKNOWN with this explicit reason - "
            "never a false win")
        summary["blockers"].append(
            "sefer_prefault: unsupported kernel -> prefault family UNKNOWN")
    # OFF-control validity: OFF-control/OFF CI must be entirely [0.98, 1.02].
    stc = paired_stats(ctrl, off, f"{scenario}:{OFF_CONTROL_LABEL}/sefer")
    ok = stc["ci_lo"] >= OFF_CTRL_BAND[0] and stc["ci_hi"] <= OFF_CTRL_BAND[1]
    summary["off_control"] = {"ci_lo": stc["ci_lo"], "ci_hi": stc["ci_hi"],
                              "valid": ok}
    if not ok:
        for fam in summary["families"].values():
            fam["verdict_5pct"] = "unknown"
        summary["blockers"].append("OFF control CI outside [0.98, 1.02]")
    # An unsupported prefault ON arm is an activation uncertainty and also
    # makes the corresponding wall-clock family unsuitable for a decision.
    # Median peak RSS memory rule (bytes -> MiB once) vs OFF.
    on_med = {}
    off_med = None
    for label in CLEAN_LABELS:
        vals = [rss_mib(load_clean_record(
            os.path.join(outdir, f"clean_{scenario}_{label}_rep{r}.json"),
            scenario, label, r, env_value=label)["peak_rss"],
            f"{scenario}:{label}") for r in range(1, CLEAN_REPS + 1)]
        med = statistics.median(vals)
        if label == "sefer":
            off_med = med
        elif label in LEVER_PAIRS:
            on_med[label] = med
    summary["memory"] = {lab: {"median_rss_mib": m,
                               "blocks_recommendation":
                                   rss_rule_blocked(m, off_med)}
                         for lab, m in on_med.items()}
    unusable_reasons = [reason for reason in summary["blockers"]
                        if reason != POPULATE_BYTES_BLOCKER]
    summary["usable_for_decision"] = not unusable_reasons
    summary["unusable_reasons"] = unusable_reasons
    return summary


def reduce_diag(outdir: str, scenario: str) -> dict:
    """Diagnostic-series activation precheck report (fail closed).

    `valid:true` means every hard shape check passed; the ACTIVATION
    verdict is still capped at the BLOCKING ceiling, no GO emitted.
    """
    diag = diag_validate(outdir, scenario)
    fams = aggregate_families(diag)
    actq = activation_qualification(fams)
    return {"scenario": scenario, "activation": fams,
            "activation_qualification": actq, "activation_go": False,
            "blockers": [POPULATE_BYTES_BLOCKER],
            "records": diag["records"], "valid": True}


def collect(outdir: str, scenario: str) -> int:
    """Extract the single JSON line from each judge .stdout file (RESULT
    lines may precede it) into <name>.json, injecting rep/slot_arm NEW
    keys. Env label identity is validated per file (absent != empty)."""
    for prefix, reps in (("clean", CLEAN_REPS), ("diag", DIAG_REPS)):
        for rep in range(1, reps + 1):
            for label in CLEAN_LABELS:
                src = os.path.join(outdir, f"{prefix}_{scenario}_{label}_"
                                            f"rep{rep}.stdout")
                dst = src[:-len(".stdout")] + ".json"
                rec = parse_judge_stdout(
                    open(src, encoding="utf-8").read(), src)
                inject_slot_keys(rec, label, rep, src)
                with open(dst, "w", encoding="utf-8", newline="\n") as fh:
                    json.dump(rec, fh, separators=(",", ":"))
                    fh.write("\n")
    return 0


# --- Selftest (SYNTHETIC fixtures only - no measurements) ------------------
# The fixture builders, synthetic records, mutations and every negative
# control live in the focused `p429_selftest.py` module (extracted verbatim
# so this reducer stays <= 1000 lines). The import is LAZY on purpose:
# p429_selftest imports THIS module at its top level, so importing it here
# at module scope would be a cycle when run as `python -I ... --selftest`.


def run_selftest(workdir: str | None) -> int:
    """Run the synthetic contract selftest (implementation: p429_selftest)."""
    from p429_selftest import run_selftest as _run_selftest
    return _run_selftest(workdir)


# --- CLI -------------------------------------------------------------------


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] in ("--selftest", "selftest"):
        return run_selftest(None)
    if len(argv) != 4 or argv[1] not in ("collect", "reduce", "oracle"):
        print("usage: p429_slot_tools.py collect|reduce|oracle <scenario> "
              "<outdir>\n       p429_slot_tools.py --selftest",
              file=sys.stderr)
        return 2
    cmd, scenario, outdir = argv[1], argv[2], argv[3]
    try:
        if scenario not in SCENARIOS:
            raise Fail(f"unknown scenario {scenario!r}")
        if cmd == "collect":
            collect(outdir, scenario)
            print(f"collected {scenario}")
            return 0
        if cmd == "reduce":
            print(json.dumps(reduce_clean(outdir, scenario), indent=2,
                             default=str))
        else:
            print(json.dumps(reduce_diag(outdir, scenario), indent=2,
                             default=str))
    except Fail as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
