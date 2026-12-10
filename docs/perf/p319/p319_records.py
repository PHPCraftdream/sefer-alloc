#!/usr/bin/env python3
"""P319 shared raw-record builder — the SINGLE source of the raw JSONL schema.

Both `p319_slot_driver.py` (real launches) and `p319_reducer.py --selftest`
(synthetic fixtures) must build their records through `build_record` so the
positive selftest fixture is structurally IDENTICAL to what the driver writes
(never a separately handcrafted row). Python stdlib only.

Schema (one JSON object per line, keys written sorted):
  family       "g1" | "p313" | "empty" | "config"
  arm          "base" | "lever" | "mi"
  cell         family cell (g1 cells carry "@<seed>"; reducer normalises)
  rep          repetition index (empty family: ordinal triple index)
  perm         permutation index 0..5 (index into PERMUTATIONS)
  pos          arm position inside the permutation 0..2
               (== PERMUTATIONS[perm].index(arm) for every launched family)
  wall_ns      child wall time (driver-measured)
  status       wait4 exit status
  ru_*         wait4 rusage fields
  bin          argv[0] BASENAME (required by the contract; the driver passes
               os.path.basename(cmd[0]), the reducer enforces it against the
               manifest basename)
  argv0        the EXACT absolute argv[0] path the child was spawned with
               (== the executable path passed to posix_spawn; the reducer
               requires it to be nonempty, absolute, and to have
               basename(argv0) == bin)
  bin_sha256   sha256 of the launched binary file
  child_stdout the child's stdout, stripped
  thp_req_applies (new schema) strict bool: False for every g1/p313/empty
               arm (those families consume NO THP evidence and carry
               thp_req/thp_res == null); True ONLY for the `config` family
               (its command explicitly runs sefer_pool and is the only P319
               path using WJ_THP), where thp_req/thp_res are equal
               non-negative ints.
"""
import hashlib
import itertools
import json
import os


# ── child stdout schema (shared by driver and reducer) ──────────────────────
# Source of truth: examples/g1_wild_judge/enabled.rs (~line 985), examples/
# p313_fault_probe.rs emit() (~line 832), docs/perf/p319/
# p319_first_alloc.rs.txt main().

def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# p313 `sefer_stats` shape (source: examples/p313_fault_probe.rs
# stats_delta_json(), ~line 804). The sefer arms (production,alloc-stats,
# internals) ALWAYS emit this object with these EXACT 12 keys; the mi arm
# emits JSON null. `large_cache_misses` is ALWAYS null (no such AllocStats
# counter exists — only `large_cache_hits`); every other counter is a real
# numeric AllocStats/realloc-path delta.
SEFER_STATS_KEYS = (
    "large_cache_hits", "decommit_calls", "large_xthread_reclaimed",
    "tcache_hits", "segments_reserved_total", "segments_released_total",
    "heaps_claimed_high_water", "foreign_or_unroutable_frees",
    "config_conflicts", "thp_tuple_conflicts", "large_cache_misses",
    "large_zero_pass_calls")
SEFER_ARMS = ("sefer", "sefer-thp")


def _require(obj, key, typ, where):
    if key not in obj:
        raise ValueError(f"{where}: missing field {key!r}")
    v = obj[key]
    ok = (_is_num(v) if typ == "num"
          else isinstance(v, str) if typ == "str"
          else isinstance(v, int) and not isinstance(v, bool) if typ == "int"
          else v is None or isinstance(v, dict) if typ == "stats"
          else v is None if typ == "null" else False)
    if not ok:
        raise ValueError(f"{where}: field {key!r} has wrong type "
                         f"(want {typ}): {v!r}")


def _phase_ok(ph, where):
    if not isinstance(ph, dict):
        raise ValueError(f"{where}: phase is not an object")
    for k in ("minflt", "majflt", "utime_us", "stime_us"):
        _require(ph, k, "num", where)
    for k in ("rss_kb_delta", "anon_huge_kb_delta", "anon_huge_kb_end"):
        if k not in ph:
            raise ValueError(f"{where}: missing smaps field {k!r}")
        if ph[k] is not None and not _is_num(ph[k]):
            raise ValueError(f"{where}: {k} must be number-or-null")


def validate_stdout(family, stdout):
    """Validate one child's stdout against its family schema.

    g1 / p313 / empty: EXACTLY ONE nonempty line, parsed as JSON with the
    source-accurate fields (extra top-level keys in the source shape are
    tolerated; missing or mistyped ones are errors).

    config: the config judge legitimately prints additional `RESULT ...`
    diagnostic lines around its single JSON line; ALL actual lines are
    preserved verbatim in the record, but the JSON line is located, parsed
    and its thp_req/thp_res returned specifically.

    Returns (json_obj, thp_req_or_None, thp_res_or_None).
    Raises ValueError on any violation.

    Zero-trust `thp_req_applies` handling in the CHILD stdout: a PRESENT
    flag is never conflated with an ABSENT one. g1/p313/empty share one
    common strict block (checked immediately after parsing, before the
    family-specific checks): a present flag MUST be the strict bool False
    AND thp_req/thp_res must BOTH be present JSON null; absent flag keeps
    the legacy accepted numeric schema with NO applicability inference.
    An explicit JSON null is rejected exactly like any other non-false
    value (presence != absence, null is never legacy). config: a present
    flag MUST be the strict bool True. An explicit JSON null on
    g1/config is rejected.
    """
    lines = [l for l in (stdout or "").splitlines() if l.strip()]
    if family in ("g1", "p313", "empty"):
        if len(lines) != 1:
            raise ValueError(
                f"{family}: expected exactly one nonempty stdout line, "
                f"got {len(lines)}")
        try:
            j = json.loads(lines[0])
        except json.JSONDecodeError as e:
            raise ValueError(f"{family}: stdout is not valid JSON: {e}")
        where = family
        # Zero-trust stdout flag (common for g1/p313/empty): presence !=
        # absence; null is never legacy. A PRESENT flag MUST be the strict
        # bool false AND requires thp_req/thp_res BOTH present JSON null —
        # uniformly across the three families. An explicit JSON null (or
        # true/1/"yes"/anything else) is rejected.
        if "thp_req_applies" in j:
            if j["thp_req_applies"] is not False:
                raise ValueError(
                    f"{where}: stdout thp_req_applies must be the strict bool "
                    f"false when present, got {j['thp_req_applies']!r}")
            for k in ("thp_req", "thp_res"):
                if k not in j or j[k] is not None:
                    raise ValueError(
                        f"{where}: stdout thp_req_applies false "
                        f"requires thp_req/thp_res both PRESENT null, "
                        f"got {k}={j.get(k)!r}")
        if family == "g1":
            for k in ("scenario", "arm"):
                _require(j, k, "str", where)
            for k in ("seed", "scale", "ops", "ns_per_op", "peak_rss",
                      "end_rss", "checksum", "anon_huge_peak",
                      "anon_huge_end"):
                _require(j, k, "num", where)
        elif family == "p313":
            if j.get("workload") != "p313_fault_probe":
                raise ValueError(f"{where}: workload != p313_fault_probe")
            _require(j, "arm", "str", where)
            _require(j, "cell", "str", where)
            _require(j, "ops", "num", where)
            _require(j, "ns_per_op", "num", where)
            _require(j, "checksum", "str", where)
            _require(j, "sefer_stats", "stats", where)
            _require(j, "thp_config", "null", where)
            phases = j.get("phases")
            if not isinstance(phases, dict) or set(phases) != {
                    "setup", "timed", "teardown"}:
                raise ValueError(f"{where}: phases must be exactly "
                                 f"setup/timed/teardown")
            for name, ph in phases.items():
                _phase_ok(ph, f"{where}.phases.{name}")
            realloc = j.get("realloc")
            if not isinstance(realloc, dict) or set(realloc) != {
                    "moved", "total", "inplace_large", "inplace_small",
                    "fastpath_decline", "copied_bytes"}:
                raise ValueError(f"{where}: realloc must have EXACTLY the "
                                 f"six source fields")
            if realloc.get("copied_bytes") is not None:
                raise ValueError(f"{where}: realloc.copied_bytes is emitted "
                                 f"as JSON null by emit()")
            # Arm-aware Sefer observability (production,alloc-stats,internals):
            # the sefer arms snapshot REAL counter deltas and must NOT be
            # null/empty; the mi arm emits JSON null for every Sefer field
            # (mimalloc exposes no Sefer counters).
            arm_name = j.get("arm")
            stats = j.get("sefer_stats")
            inplace_null = all(realloc.get(k) is None
                               for k in ("inplace_large", "inplace_small",
                                         "fastpath_decline"))
            inplace_int = all(isinstance(realloc.get(k), int)
                              and not isinstance(realloc.get(k), bool)
                              for k in ("inplace_large", "inplace_small",
                                        "fastpath_decline"))
            if arm_name in SEFER_ARMS:
                if not isinstance(stats, dict) or set(stats) != set(
                        SEFER_STATS_KEYS):
                    raise ValueError(
                        f"{where}: sefer arm {arm_name!r} must emit "
                        f"sefer_stats with EXACTLY the 12 source counter "
                        f"keys (missing/null Sefer stats is invalid)")
                for k, v in stats.items():
                    if k == "large_cache_misses":
                        if v is not None:
                            raise ValueError(
                                f"{where}: sefer_stats.large_cache_misses "
                                f"is always JSON null (no such counter)")
                    elif not _is_num(v):
                        raise ValueError(
                            f"{where}: sefer_stats.{k} must be numeric, "
                            f"got {v!r}")
                if not inplace_int:
                    raise ValueError(
                        f"{where}: sefer arm {arm_name!r} at the internals "
                        f"tier must emit integer realloc-path counters "
                        f"(inplace_large/inplace_small/fastpath_decline)")
            elif arm_name == "mi":
                if stats is not None:
                    raise ValueError(
                        f"{where}: mi arm must emit sefer_stats: null")
                if not inplace_null:
                    raise ValueError(
                        f"{where}: mi arm must emit null Sefer realloc "
                        f"counters")
        else:  # empty
            if j.get("workload") != "p319_first_alloc":
                raise ValueError(f"{where}: workload != p319_first_alloc")
            _require(j, "first_alloc_ns", "num", where)
            _require(j, "anon_huge_kb", "num", where)
            _require(j, "vsize_kb", "num", where)
        return j, None, None
    if family == "config":
        json_lines = []
        for l in lines:
            ls = l.strip()
            if ls.startswith("{"):
                json_lines.append(ls)
        if len(json_lines) != 1:
            raise ValueError(
                f"config: expected exactly one JSON line among RESULT "
                f"diagnostics, got {len(json_lines)}")
        try:
            j = json.loads(json_lines[0])
        except json.JSONDecodeError as e:
            raise ValueError(f"config: JSON line is not valid JSON: {e}")
        # New-schema config stdout: if the flag is present it MUST be true;
        # an explicit null (or false) fails strict-bool validation.
        if "thp_req_applies" in j:
            if j["thp_req_applies"] is not True:
                raise ValueError(
                    f"config: stdout thp_req_applies must be true, got "
                    f"{j['thp_req_applies']!r}")
            # New schema: raw req/res must be NON-NEGATIVE INTEGERS (bools
            # and floats fail closed) — validated here BEFORE any int()
            # conversion so 1.5 can never truncate to 1 downstream.
            for k in ("thp_req", "thp_res"):
                v = j[k]
                if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                    raise ValueError(
                        f"config: stdout {k} must be a non-negative int "
                        f"(new schema), got {v!r}")
        else:
            # Legacy config stdout (flag ABSENT): the prior schema accepts
            # any numeric req/res (no applicability inferred).
            _require(j, "thp_req", "num", "config")
            _require(j, "thp_res", "num", "config")
        return j, j["thp_req"], j["thp_res"]
    raise ValueError(f"unknown family {family!r}")


# Unique sentinels for ABSENT fields. `LEGACY_APPLIES` marks a record whose
# `thp_req_applies` field is ABSENT (legacy schema). `MISSING_FIELD` marks a
# record whose `thp_req`/`thp_res` is ABSENT — distinct from JSON null: an
# explicitly PRESENT null is a valid new-schema false/applies-null value,
# whereas absence under the new schema (applies false/true) FAILS closed.
LEGACY_APPLIES = object()
MISSING_FIELD = object()


def thp_fields(rec):
    """(applies, req, res) pulled from a raw record dict. `applies` is the
    record's `thp_req_applies` — the LEGACY_APPLIES sentinel when the field
    is ABSENT (legacy record). JSON null present is returned as None and
    must FAIL strict-bool validation; absence and null are never conflated.
    `req`/`res` are the MISSING_FIELD sentinel when thp_req/thp_res are
    ABSENT from the record (distinct from a PRESENT JSON null, returned as
    None) so the new-schema validator can fail-closed on missing req/res
    while the legacy branch keeps ignoring them."""
    applies = rec["thp_req_applies"] if "thp_req_applies" in rec \
        else LEGACY_APPLIES
    return (applies,
            rec["thp_req"] if "thp_req" in rec else MISSING_FIELD,
            rec["thp_res"] if "thp_res" in rec else MISSING_FIELD)


def validate_thp_evidence(family, applies, req, res):
    """THP evidence rule for the consumer/validator phase (FAIL-CLOSED).

    `applies` is the record's `thp_req_applies` field, or the
    LEGACY_APPLIES sentinel when the field is ABSENT (callers pass the
    `thp_fields` result; JSON null present is passed through as None and an
    ABSENT thp_req/thp_res is passed through as the MISSING_FIELD sentinel):
      * LEGACY_APPLIES -> LEGACY record (field absent): accepted ONLY under the prior
                 schema — g1/p313/empty never consume THP evidence (req/res
                 are ignored/None and their old expected numeric schema is
                 unchanged); legacy config REQUIRES numeric thp_req/thp_res
                 with req == res.
      * bool  -> NEW schema: `thp_req_applies` MUST be a strict bool.
                 False (the only legal value for g1/p313/empty) requires
                 req/res to be EXACTLY JSON null — the MISSING_FIELD
                 sentinel (field absent) fails closed; null is only legal
                 when the flag is false. `config` is special — its command
                 explicitly runs sefer_pool and it is the only P319 path
                 using WJ_THP — so applies MUST be True with req/res
                 non-negative ints and req == res.
    Raises ValueError on any violation.
    """
    if applies is LEGACY_APPLIES:  # field ABSENT: legacy (null != absent)
        if family == "config":
            if not _is_num(req) or not _is_num(res):
                raise ValueError(
                    "config legacy record: thp_req/thp_res must be numeric")
            if req != res:
                raise ValueError(
                    f"config legacy record: thp_req {req!r} != thp_res "
                    f"{res!r}")
        return
    if not isinstance(applies, bool):
        raise ValueError(
            f"{family}: thp_req_applies must be a strict bool, got "
            f"{applies!r}")
    if family != "config":
        if applies:
            raise ValueError(
                f"{family}: thp_req_applies must be false (this family "
                f"consumes no THP evidence)")
        if req is MISSING_FIELD or res is MISSING_FIELD \
                or req is not None or res is not None:
            raise ValueError(
                f"{family}: thp_req_applies false requires thp_req/thp_res "
                f"both PRESENT JSON null, got "
                f"{'missing' if req is MISSING_FIELD else req!r}/"
                f"{'missing' if res is MISSING_FIELD else res!r}")
        return
    if not applies:
        raise ValueError(
            "config: thp_req_applies must be true (the only P319 path "
            "using WJ_THP)")
    for name, v in (("thp_req", req), ("thp_res", res)):
        if v is MISSING_FIELD or isinstance(v, bool) \
                or not isinstance(v, int) or v < 0:
            raise ValueError(
                f"config: {name} must be a non-negative int, got "
                f"{'missing' if v is MISSING_FIELD else v!r}")
    if req != res:
        raise ValueError(
            f"config: thp_req {req!r} != thp_res {res!r} (fail-closed)")


ARMS = ("base", "lever", "mi")
# The 6 fixed arm orders, SHARED by driver and reducer so the empty-family
# validation cannot drift from the driver's actual schedule.
PERMUTATIONS = tuple(itertools.permutations(ARMS))

# Extra permutations used by the empty ordinal schedule for the remainder
# triples beyond the full 6-cycles (default 50 = 48 + 2). Indices 0, 3, 4
# are chosen so that, in ANY prefix of them, every arm occupies only
# DISTINCT positions (no arm-position pair repeats within the extras):
#   perm 0: base@0 lever@1 mi@2
#   perm 3: lever@0 mi@1 base@2
#   perm 4: mi@0 base@1 lever@2
EMPTY_EXTRA_PERMS = (0, 3, 4)


def empty_perm_schedule(triples):
    """Permutation index for each empty-family ordinal triple: full 6-cycles
    then `EMPTY_EXTRA_PERMS` for the remainder (the driver's actual order)."""
    full = (triples // 6) * 6
    order = [i % 6 for i in range(full)]
    order.extend(EMPTY_EXTRA_PERMS[i] for i in range(triples - full))
    return order


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(path):
    """sha256sum format `<hex>  <path>`, keyed by basename."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            sha, _, name = line.partition(" ")
            out[os.path.basename(name.strip().replace("\\", "/"))] = sha
    return out


def build_record(family, arm, cell, rep, perm, pos, bin_path, bin_sha256,
                 wall_ns, status, ru=None, child_stdout="", extra=None):
    """One raw record. `bin_path` MUST be absolute (the driver resolves it
    before spawn — posix_spawn needs argv[0] to be a real path anyway).
    `ru` is an os.wait4 rusage tuple or None (fixture/default zeros)."""
    norm = bin_path.replace("\\", "/")
    if not os.path.isabs(norm):
        raise ValueError(f"bin_path must be absolute: {bin_path}")
    # argv0 is the EXACT absolute executable path (the driver's cmd[0]);
    # `bin` stays the basename so the reducer can independently check
    # basename(argv0) == bin == manifest basename.
    rec = {
        "family": family,
        "arm": arm,
        "cell": cell,
        "rep": rep,
        "perm": perm,
        "pos": pos,
        "wall_ns": wall_ns,
        "status": status,
        "ru_maxrss_kb": ru.ru_maxrss if ru is not None else 0,
        "ru_utime_us": int(ru.ru_utime * 1e6) if ru is not None else 0,
        "ru_stime_us": int(ru.ru_stime * 1e6) if ru is not None else 0,
        "ru_minflt": ru.ru_minflt if ru is not None else 0,
        "ru_majflt": ru.ru_majflt if ru is not None else 0,
        "bin": os.path.basename(norm),
        "argv0": norm,
        "bin_sha256": bin_sha256,
        "child_stdout": child_stdout,
    }
    if extra:
        rec.update(extra)
    return rec


def dumps(rec):
    return json.dumps(rec, sort_keys=True)


def assert_record_contract(rec):
    """ENFORCE the record contract on a fully built record BEFORE it is
    written: `argv0` is an ABSOLUTE path, `bin` is its basename, and
    `bin_sha256` is a lowercase hex sha256. Raises ValueError on any
    violation (the driver turns that into a hard run abort)."""
    argv0 = rec.get("argv0", "")
    bin_ = rec.get("bin", "")
    if not argv0 or not os.path.isabs(argv0.replace("\\", "/")):
        raise ValueError(f"record argv0 must be absolute: {argv0!r}")
    if not bin_ or bin_ != os.path.basename(argv0.replace("\\", "/")):
        raise ValueError(
            f"record bin must be basename(argv0): {bin_!r} vs {argv0!r}")
    sha = rec.get("bin_sha256", "")
    if (len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha)):
        raise ValueError(f"record bin_sha256 is not a sha256 hex: {sha!r}")
