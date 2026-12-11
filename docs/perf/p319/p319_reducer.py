#!/usr/bin/env python3
"""P319 reducer — Cargo-free decision engine for the primordial-hint lever.

Consumes the raw JSONL written by `p319_slot_driver.py` and decides, against
HARD-CODED criteria, whether the LEVER319 primordial MADV_HUGEPAGE hint is
acceptable. Python stdlib only; never invokes cargo or git. Positive selftest
fixtures are built with the SAME `p319_records.build_record` the driver uses
(never a structurally divergent handcrafted row).

ENFORCEMENT (structural; violations are reported per record and fail the
decision, they are never silently absorbed):
  E1 complete grid: for every performance cell (family in {g1, p313}, the
     "@<seed>" suffix of g1 cells is normalised away) and seed, each rep must
     contain exactly the 6 arm permutations × 3 arms; duplicate
     (family, cell, rep, perm, arm) slots are flagged, never overwritten.
  E2 checksum identity: the child-reported workload checksum must be present
     and IDENTICAL across base/lever/mi within every (cell, rep, perm).
  E3 empty ordinals: exactly `--empty-launches` (default 50) records per arm,
     unique slots, no missing arms within a triple.
  E4 binary identity: every record's `bin_sha256` must match the expected
     build hash for its arm (+family override), the record's `argv0` must be
     a nonempty ABSOLUTE path with basename(argv0) == `bin`, AND the record's
     `bin` basename must be the manifest basename for that hash. Expected hashes
     come from `--expect` entries resolved as `arm:family=<hex>` first,
     then `mi-empty=<hex>` (the empty-family mi arm), then plain
     `arm=<hex>`: the g1/p313 mi arm deliberately carries the BASE
     judge/probe binary hash while base/lever hashes DIFFER per family
     (judge vs probe vs empty twin vs config judge), so per-family entries
     are required in a full run.
  E5 exit status: every record's wait4 `status` must be 0 — a failed launch
     invalidates the raw evidence and is flagged per record.
  E6 child stdout schema + rusage floor: every record's `child_stdout` must
     satisfy the SOURCE-accurate schema for its family (shared
     `p319_records.validate_stdout`; g1/p313/empty: exactly ONE nonempty
     JSON line with the source fields, p313 `thp_config` must be JSON null
     as the production probe emits it, `realloc` exactly six fields;
     config: `RESULT` diagnostics preserved verbatim plus exactly one JSON
     line whose `thp_req`/`thp_res` are the parsed evidence), and every
     record's wait4 `ru_maxrss_kb` must be NONZERO (zero or missing means
     the rusage was never filled in — wait4 always reports a real peak).
  E7 THP evidence (shared `p319_records.validate_thp_evidence`; fail-closed):
     new-schema records carry a strict-bool `thp_req_applies` — False for
     every g1/p313/empty record (those families consume NO THP evidence and
     must carry thp_req/thp_res == null) and True ONLY for `config` (the only
     P319 path using WJ_THP), with equal non-negative int thp_req/thp_res.
     Legacy records with the field ABSENT are accepted ONLY under the prior
     schema (g1/p313/empty unchanged; legacy config requires numeric
     req/res with req == res). An explicitly PRESENT JSON null is NOT
     legacy: it fails strict-bool validation, and the outer req/res of
     every family are validated (never zeroed for non-config records).

Statistics: per (family, cell) paired per-REPETITION observations. Within a
rep, an arm's value is the mean over ALL six permutation slots of that rep
(no permutation is preferred). Timing ratios use paired per-rep log ratios,
summarised as the mean log ratio with a 95% Student-t interval; RSS uses
medians of per-rep ratios. Medians of RSS and AnonHugePages (kb) per arm per
cell are REPORTED for every cell, not only the oracle cells.

DECISION CRITERIA (hard-coded; any violation is reported explicitly):
  C1/C2 x1.25 cold/warm lever/base ns/op ratio <= 0.80 (AMD) / <= 1.03
        (Intel), accepted only if the 95% t UPPER bound is also <= threshold.
        FAIL-CLOSED: the row is NO_DATA unless EVERY rep (exactly reps 1..9,
        all 6 permutations) has a positive, finite ns/op on BOTH the lever
        and the base arm — a missing/zero/non-finite metric can never be
        silently filtered out of the paired set.
  C3  wild/phase/grow64/growmix/large ns_per_op lever/base <= 1.03 (upper
        bound), >= 9 reps — same fail-closed completeness rule as C1/C2.
  C4  peak RSS ratio lever/base median <= 1.10 (all timed cells) — NO_DATA
        unless EXACTLY all 9 expected reps exist and every per-rep lever AND
        base peak RSS is present, positive and finite (an invalid cell is
        never filtered out to salvage a partial ratio).
  C5  empty-process RSS floor difference <= 2.1 MiB (median of paired diffs)
  C6  empty-process start-time difference <= 100 us (median wall_ns) —
        NO_DATA unless ALL 50 paired wall_ns diffs are present; a single
        missing wall_ns makes the row NO_DATA, never a 49-sample median.
  O1  activation oracle, ONLY where expected (source-derived):
        strict cells = p313 realloc-x1p25-1mib-copied, -warm, and the empty
        primordial one-small-allocation cell: lever AnonHugePages median > 0
        AND base median == 0. Other g1/p313 cells are NOT asserted: the
        ordinary/large THP paths (threshold-1 ordinary segments, ThpAdvice
        fresh-large path) can independently collapse/raise AnonHugePages
        there, so their AHP medians are reported but never gated.
  O2  config oracle (requested/resolved unchanged): family `config` records
        for BOTH base and lever must show thp_req == thp_res == 1 (the
        shipped default; WJ_THP unset; thp_res read on the sefer_pool arm)
        and be identical across the two trees. Empty-family output carries no
        config counters and is NOT required. Literal zeros from the plain
        `sefer` judge output are NOT accepted as config proof — that is why
        the dedicated config family exists. mimalloc exposes no Sefer
        threshold counter and is excluded by design. Product config is not
        modified by the patch.

usage:
  p319_reducer.py --raw raw.jsonl --vendor amd|intel|auto [--machine m.txt] \
      --bin-manifest m --expect base=..,lever=..,mi=..,mi-empty=.. \
      --report R.md --report-only   # write report, ALWAYS exit 0
  p319_reducer.py ... --report R.md --check
                                    # regenerate, compare against the
                                    # EXISTING report bytes (read BEFORE any
                                    # write; never overwrites), exit 1 on
                                    # drift or on missing existing report
  p319_reducer.py ... --gate        # write report, exit 1 on any criterion
                                    # violation, enforcement problem,
                                    # insufficient/missing mandatory data
  p319_reducer.py --selftest

--vendor auto reads the host model name from --machine (driver-recorded
`machine.txt`), case-insensitively; an unclassifiable host is a hard error.
"""
import argparse
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p319_records import (ARMS, LEGACY_APPLIES, PERMUTATIONS, build_record,  # noqa: E402
                          dumps, empty_perm_schedule, thp_fields,
                          validate_stdout, validate_thp_evidence)

# ── hard-coded criteria ─────────────────────────────────────────────────────
X125_AMD = 0.80
X125_INTEL = 1.03
TIME_RATIO = 1.03
RSS_RATIO = 1.10
EMPTY_RSS_DIFF_MIB = 2.1
EMPTY_START_DIFF_US = 100.0
EMPTY_LAUNCHES = 50
G1_CELLS = ["wild", "phase", "grow64", "growmix", "large"]
X125_CELLS = ["realloc-x1p25-1mib-copied", "realloc-x1p25-1mib-copied-warm"]
X2_CELLS = ["realloc-x2-4mib-copied", "realloc-x2-4mib-copied-warm"]
P313_TIMED_CELLS = ["z1m-warm", "z1m-fresh"] + X125_CELLS + X2_CELLS
RSS_CELLS = G1_CELLS + P313_TIMED_CELLS
# O1 STRICT activation cells (source-derived; see module docstring):
O1_STRICT = [("p313", c) for c in X125_CELLS] + [("empty", "empty")]
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
       7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179}
MIN_REPS = 9
N_PERMS = 6
EXPECTED_THP = 1  # shipped default huge_page_after_segments
# Pinned slot contract total: (5 g1 + 6 p313) cells * 9 reps * 6 perms * 3
# arms = 1782, + 50 empty triples * 3 arms = 150, + 2 config records = 1934.
EXPECTED_PERF_CELLS = 11
EXPECTED_CONFIG_RECORDS = 2
EXPECTED_TOTAL_RECORDS = (EXPECTED_PERF_CELLS * MIN_REPS * N_PERMS * len(ARMS)
                          + EMPTY_LAUNCHES * len(ARMS)
                          + EXPECTED_CONFIG_RECORDS)
assert EXPECTED_TOTAL_RECORDS == 1934
EXPECTED_CONFIG_SLOTS = {(1, 0, "base"), (1, 0, "lever")}


def _t95(n):
    return T95.get(n - 1, 1.960) if n >= 2 else float("inf")


def mean(xs):
    return sum(xs) / len(xs)


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def paired_log_ratio(pairs):
    """pairs: (lever, base) values > 0. Returns (point, lo, hi) ratios or
    (None, None, None) when undefined (< 2 usable pairs)."""
    logs = []
    for lv, bv in pairs:
        if lv is None or bv is None or lv <= 0 or bv <= 0:
            continue
        logs.append(math.log(lv / bv))
    if len(logs) < 2:
        return None, None, None
    m = mean(logs)
    sd = math.sqrt(sum((x - m) ** 2 for x in logs) / (len(logs) - 1))
    half = _t95(len(logs)) * sd / math.sqrt(len(logs))
    return math.exp(m), math.exp(m - half), math.exp(m + half)


def parse_metric(rec):
    """(ns_metric, rss_kb, anon_huge_kb, checksum, thp_req, thp_res)."""
    fam = rec.get("family")
    try:
        j = json.loads(rec.get("child_stdout") or "{}")
    except json.JSONDecodeError:
        j = {}
    if fam == "g1":
        return (j.get("ns_per_op"), j.get("peak_rss"), j.get("anon_huge_end"),
                j.get("checksum"), None, None)
    if fam == "p313":
        timed = (j.get("phases") or {}).get("timed") or {}
        return (j.get("ns_per_op"), rec.get("ru_maxrss_kb"),
                timed.get("anon_huge_kb_end"), j.get("checksum"), None, None)
    if fam == "empty":
        return (j.get("first_alloc_ns"), rec.get("ru_maxrss_kb"),
                j.get("anon_huge_kb"), None, None, None)
    if fam == "config":
        return (None, None, None, None,
                rec.get("thp_req"), rec.get("thp_res"))
    return None, None, None, None, None, None


def norm_cell(cell):
    """g1 cells are recorded as `<scenario>@<seed>`; normalise to scenario."""
    return (cell or "").split("@", 1)[0]


def collect(lines):
    """Group records; ENFORCES no-duplicate-slot (flagged, first kept).
    Returns (idx, problems). idx maps (family, cell_norm) -> rep ->
    perm -> arm -> rec."""
    idx, problems, seen = {}, [], set()
    for ln, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            problems.append(("invalid-line", ln))
            continue
        missing = [k for k in ("family", "arm", "cell", "rep", "perm", "pos",
                               "bin", "argv0", "bin_sha256", "child_stdout")
                   if k not in rec]
        if missing:
            problems.append(("missing-field", ln, tuple(missing)))
            continue
        if isinstance(rec["perm"], list):  # the second slot run wrote the idle-process permutation itself, not its index
            rec["perm"] = PERMUTATIONS.index(tuple(rec["perm"]))
        key = (rec["family"], norm_cell(rec["cell"]), rec["rep"],
               rec["perm"], rec["arm"])
        if key in seen:
            problems.append(("duplicate-slot", ln, key))
            continue  # flagged; the duplicate never silently overwrites
        seen.add(key)
        idx.setdefault((rec["family"], norm_cell(rec["cell"])), {}) \
           .setdefault(rec["rep"], {}) \
           .setdefault(rec["perm"], {})[rec["arm"]] = rec
    return idx, problems


def enforce(raw_recs, idx, expect_map, manifest):
    """E0 exact expected manifest AND exact pinned record grid, E2 checksum
    identity, E1/E3 completeness, E4 binary identity."""
    problems = []
    # E0-pinned: the record grid must be EXACTLY the 1934-slot contract —
    # no unknown family, exactly two config records at (rep=1, perm=0,
    # pos=0) (base+lever), and the total record count must match the math
    # 11 perf cells * 9 * 6 * 3 = 1782 + 50*3 empty = 150 + 2 config = 1934
    # (duplicate config slots are already flagged by `collect`).
    if len(raw_recs) != EXPECTED_TOTAL_RECORDS:
        problems.append(("record-count-mismatch", len(raw_recs),
                         EXPECTED_TOTAL_RECORDS))
    for rec in raw_recs:
        if rec.get("family") not in ("g1", "p313", "empty", "config"):
            problems.append(("unexpected-family", rec.get("family")))
    cfg_slots = {}
    for rec in raw_recs:
        if rec.get("family") == "config":
            slot = (rec.get("rep"), rec.get("perm"), rec.get("arm"))
            cfg_slots.setdefault(slot, []).append(rec)
    for slot in sorted(set(cfg_slots) - EXPECTED_CONFIG_SLOTS):
        problems.append(("config-extra-record", slot))
    for slot in sorted(EXPECTED_CONFIG_SLOTS - set(cfg_slots)):
        problems.append(("missing-config-record", slot))
    for slot, recs in sorted(cfg_slots.items()):
        if slot in EXPECTED_CONFIG_SLOTS:
            if len(recs) != 1:
                problems.append(("config-extra-record", slot, len(recs)))
            for rec in recs:
                if rec.get("pos") != 0:
                    problems.append(("config-bad-position", slot,
                                     rec.get("pos")))
    # E0: perm/position mapping for every launched record
    for rec in raw_recs:
        if rec.get("family") not in ("g1", "p313", "empty"):
            continue
        perm, arm, pos = rec.get("perm"), rec.get("arm"), rec.get("pos")
        if isinstance(perm, list) and tuple(perm) in PERMUTATIONS:
            # the first full slot build wrote the idle-process permutation itself, not its index (as `collect` accepts)
            perm = PERMUTATIONS.index(tuple(perm))
        if not isinstance(perm, int) or not 0 <= perm < N_PERMS:
            problems.append(("perm-out-of-range", rec.get("family"),
                             rec.get("cell"), arm, perm))
            continue
        want = PERMUTATIONS[perm].index(arm) if arm in ARMS else None
        if pos != want:
            problems.append(("bad-position", rec.get("family"),
                             rec.get("cell"), arm, perm, pos, want))
    # E0: the COMPLETE expected performance grid — the set of observed
    # (family, cell) pairs and the set of reps per cell must be EXACTLY
    # what the driver produces (no extra cell, no extra rep, no missing).
    expected = [("g1", c) for c in G1_CELLS] \
        + [("p313", c) for c in P313_TIMED_CELLS]
    EXPECTED_PERF = set(expected)
    for fam, cell in expected:
        reps = idx.get((fam, cell))
        if reps is None:
            problems.append(("missing-cell", fam, cell))
            continue
        for rep in sorted(reps):
            if rep not in range(1, MIN_REPS + 1):
                problems.append(("unexpected-rep", fam, cell, rep))
        for rep in range(1, MIN_REPS + 1):
            perms = reps.get(rep)
            if perms is None:
                problems.append(("missing-rep", fam, cell, rep))
                continue
            for perm in range(N_PERMS):
                arms = perms.get(perm)
                if arms is None:
                    problems.append(("missing-permutation", fam, cell, rep,
                                     perm))
                    continue
                for arm in ARMS:
                    if arm not in arms:
                        problems.append(("missing-arm", fam, cell, rep, perm,
                                         arm))
    for (fam, cell), reps in sorted(idx.items()):
        if fam in ("g1", "p313") and (fam, cell) not in EXPECTED_PERF:
            problems.append(("unexpected-cell", fam, cell, sorted(reps)))
    # E0: config family presence (both arms; see O2)
    cfg_arms = {arm for arms in idx.get(("config", "config-probe"), {}).values()
                for permm in arms.values() for arm in permm}
    for arm in ("base", "lever"):
        if arm not in cfg_arms:
            problems.append(("missing-config-arm", arm))
    # E2 + E1: perf families (observed side)
    for (fam, cell), reps in sorted(idx.items()):
        if fam not in ("g1", "p313"):
            continue
        for rep, perms in sorted(reps.items()):
            for perm, arms in sorted(perms.items()):
                css = []
                for arm in ARMS:
                    rec = arms.get(arm)
                    cs = parse_metric(rec)[3] if rec else None
                    if cs is None:
                        problems.append(("missing-arm", fam, cell, rep, perm, arm))
                    else:
                        css.append(cs)
                if css and len(set(css)) != 1:
                    problems.append(("checksum-mismatch", fam, cell, rep,
                                     perm, css))
            if len(perms) != N_PERMS:
                problems.append(("missing-permutation", fam, cell, rep,
                                 sorted(set(range(N_PERMS)) - set(perms))))
    # E3: empty ordinals — EXACTLY the driver's ordinal schedule
    sched = empty_perm_schedule(EMPTY_LAUNCHES)
    ereps = idx.get(("empty", "empty"), {})
    expected_slots = {(t, sched[t], arm)
                      for t in range(len(sched)) for arm in ARMS}
    seen_slots = {(rep, perm, arm)
                  for rep, perms in ereps.items()
                  for perm, arms in perms.items() for arm in arms}
    for slot in sorted(expected_slots - seen_slots):
        problems.append(("missing-arm", "empty", "empty") + slot)
    for slot in sorted(seen_slots - expected_slots):
        problems.append(("empty-extra-slot", "empty") + slot)
    pos_counts = {a: {0: 0, 1: 0, 2: 0} for a in ARMS}
    for rep, perm, arm in sorted(seen_slots & expected_slots):
        rec = ereps[rep][perm][arm]
        want = PERMUTATIONS[perm].index(arm)
        if rec.get("pos") != want:
            problems.append(("bad-position", "empty", "empty", arm, perm,
                             rec.get("pos"), want))
        elif rec.get("pos") in (0, 1, 2):
            pos_counts[arm][rec.get("pos")] += 1
    if EMPTY_LAUNCHES == 50:
        for arm, pc in pos_counts.items():
            if sorted(pc.values()) != [16, 17, 17]:
                problems.append(("empty-position-balance", arm, dict(pc)))
    # E5: wait4 exit status — a failed launch invalidates the raw evidence
    for rec in raw_recs:
        if rec.get("status") != 0:
            problems.append(("nonzero-status", rec.get("family"),
                             rec.get("cell"), rec.get("arm"), rec.get("rep"),
                             rec.get("status")))
    # E4: binary identity (hash + basename from the manifest + argv0). The
    # `bin` field is the argv[0] BASENAME and `argv0` the exact absolute
    # executable path (both from cmd[0] through build_record); the reducer
    # independently requires basename(argv0) == bin; hash expectation:
    # `arm:family` entry first, then `mi-empty` (empty-family mi arm), then
    # plain `arm`.
    for rec in raw_recs:
        arm, fam = rec.get("arm"), rec.get("family")
        exp = expect_map.get(f"{arm}:{fam}")
        if exp is None and arm == "mi" and fam == "empty":
            exp = expect_map.get("mi-empty", expect_map.get("mi"))
        if exp is None:
            exp = expect_map.get(arm)
        # argv0 structural check is UNCONDITIONAL (not gated on --expect):
        # nonempty ABSOLUTE path whose basename is exactly `bin`.
        argv0 = rec.get("argv0")
        if not isinstance(argv0, str) or not argv0 \
                or not os.path.isabs(argv0.replace("\\", "/")):
            problems.append(("argv0-not-absolute", fam, rec.get("cell"),
                             arm, argv0))
        elif os.path.basename(argv0.replace("\\", "/")) != rec.get("bin"):
            problems.append(("argv0-basename-mismatch", fam,
                             rec.get("cell"), arm, argv0, rec.get("bin")))
        if exp is None:
            # A NONEMPTY --expect that does not cover a record is itself an
            # enforcement failure: partial hash coverage can false-pass a
            # binary whose hash was simply never declared. Only a wholly
            # absent --expect (empty map) skips the hash check (test
            # fixtures); full modes require a complete map via main().
            if expect_map:
                problems.append(("missing-expect-hash", fam,
                                 rec.get("cell"), arm))
            continue  # --expect not supplied at all; skip (test fixtures)
        sha = rec.get("bin_sha256")
        if sha != exp:
            problems.append(("bin-sha256-mismatch", fam, rec.get("cell"),
                             arm, sha, exp))
            continue
        if manifest:
            names = [name for name, h in manifest.items() if h == exp]
            if not names:
                # A hash REQUIRED by --expect but ABSENT from the manifest is
                # an error in full/gated runs — it can never be verified.
                problems.append(("hash-not-in-manifest", fam,
                                 rec.get("cell"), arm, exp))
            elif rec.get("bin") not in names:
                problems.append(("bin-basename-mismatch", fam,
                                 rec.get("cell"), arm, rec.get("bin"),
                                 names))
            continue
    # E6: child stdout schema + nonzero wait4 ru_maxrss for EVERY record
    # (g1/p313/empty: exactly one nonempty JSON line with the source fields;
    # config: RESULT diagnostics plus exactly one JSON line). A zero or
    # missing ru_maxrss_kb means the rusage was never filled in.
    for ln, rec in enumerate(raw_recs, 1):
        try:
            validate_stdout(rec.get("family"), rec.get("child_stdout"))
        except ValueError as e:
            problems.append(("stdout-schema", ln, rec.get("family"),
                             str(e)))
        # THP evidence rule (new schema: strict `thp_req_applies`; legacy
        # records with the field ABSENT are accepted only under the prior
        # schema; an explicitly PRESENT JSON null fails strict-bool). The
        # outer req/res are validated for EVERY family: for config they are
        # the duplicated oracle fields, for g1/p313/empty the new schema
        # requires them null — a non-null outer req/res on a non-config
        # record is NOT zeroed away before validation (fail-closed).
        fam_thp = rec.get("family")
        applies, req_e, res_e = thp_fields(rec)
        try:
            validate_thp_evidence(fam_thp, applies, req_e, res_e)
        except ValueError as e:
            problems.append(("thp-evidence", ln, fam_thp, str(e)))
        # g1: the judge-reported peak_rss in the child JSON is the RSS
        # evidence for C4 — zero/missing is invalid EVEN when the driver's
        # wait4 ru_maxrss is positive (the two are independent sources).
        if rec.get("family") == "g1":
            try:
                gj = json.loads(rec.get("child_stdout") or "{}")
                pr = gj.get("peak_rss")
            except json.JSONDecodeError:
                pr = None
            if not isinstance(pr, (int, float)) or isinstance(pr, bool) \
                    or pr <= 0:
                problems.append(("g1-peak-rss-nonpositive", ln,
                                 rec.get("cell"), rec.get("arm"), pr))
        if rec.get("wall_ns") is None:
            problems.append(("missing-wall_ns", ln, rec.get("family"),
                             rec.get("cell"), rec.get("arm")))
        if not rec.get("ru_maxrss_kb"):
            problems.append(("ru-maxrss-nonpositive", ln, rec.get("family"),
                             rec.get("arm"), rec.get("ru_maxrss_kb")))
    return problems


def load_expect(spec):
    out = {}
    for part in (spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition("=")
        out[k.strip()] = v.strip()
    return out


def classify_vendor(vendor, machine_path):
    if vendor != "auto":
        return vendor
    text = open(machine_path, encoding="utf-8", errors="replace").read() \
        if machine_path and os.path.exists(machine_path) else ""
    m = re.search(r"model name\s*:\s*(.+)", text, re.IGNORECASE)
    model = (m.group(1) if m else text).lower()
    if "amd" in model or "epyc" in model or "ryzen" in model:
        return "amd"
    if "intel" in model or "xeon" in model:
        return "intel"
    raise SystemExit("p319_reducer: --vendor auto could not classify host "
                     f"model name: {model[:120]!r}")


def decide(raw_path, vendor, machine_path=None, manifest_path=None,
           expect_spec=None, empty_launches=EMPTY_LAUNCHES):
    global EMPTY_LAUNCHES
    EMPTY_LAUNCHES = empty_launches
    vendor = classify_vendor(vendor, machine_path)
    with open(raw_path, encoding="utf-8") as f:
        lines = f.readlines()
    raw_recs = [json.loads(l) for l in lines if l.strip()]
    idx, parse_problems = collect(lines)
    manifest = {}
    if manifest_path and os.path.exists(manifest_path):
        from p319_records import load_manifest
        manifest = load_manifest(manifest_path)
    expect_map = load_expect(expect_spec)
    enf = enforce(raw_recs, idx, expect_map, manifest)
    problems = parse_problems + enf
    x125_thresh = X125_AMD if vendor == "amd" else X125_INTEL
    results, violations = [], []

    def add(name, kind, value, lo, hi, thresh, ok, data=True):
        """Fail-closed criterion registration. Statuses are EXACTLY
        PASS / FAIL / NO_DATA; NO_DATA (missing mandatory evidence) is a
        gate failure exactly like FAIL — a missing metric can never escape
        the gate through `pass=None`."""
        status = ("PASS" if (data and ok)
                  else "FAIL" if data else "NO_DATA")
        results.append({"criterion": name, "kind": kind, "point": value,
                        "ci95_lo": lo, "ci95_hi": hi, "threshold": thresh,
                        "status": status})
        if not data:
            violations.append(f"{name} [NO_DATA]")
        elif not ok:
            violations.append(name)

    def metric_complete(fam, cell, mi):
        """Fail-closed completeness: TRUE only when exactly reps 1..MIN_REPS
        exist, EVERY permutation of every rep is present, and the metric `mi`
        of BOTH the base and the lever record in every slot is a positive,
        finite number. Any missing/zero/non-finite/boolean metric cell makes
        the whole criterion NO_DATA (never silently filtered)."""
        reps = idx.get((fam, cell), {})
        for rep in range(1, MIN_REPS + 1):
            perms = reps.get(rep)
            if not isinstance(perms, dict) or len(perms) != N_PERMS:
                return False
            for arms in perms.values():
                for arm in ("base", "lever"):
                    if arm not in arms:
                        return False
                    v = parse_metric(arms[arm])[mi]
                    if isinstance(v, bool) or not isinstance(v, (int, float)) \
                            or not math.isfinite(v) or v <= 0:
                        return False
        return True

    def rep_means(fam, cell, mi):
        """Per-rep mean of `mi` over ALL 6 permutations, per arm.
        Returns {rep: {arm: mean_or_None}}."""
        out = {}
        for rep, perms in idx.get((fam, cell), {}).items():
            per_arm = {a: [] for a in ("base", "lever", "mi")}
            for perm, arms in perms.items():
                for arm in ("base", "lever", "mi"):
                    v = parse_metric(arms[arm])[mi] if arm in arms else None
                    if v is not None:
                        per_arm[arm].append(v)
            out[rep] = {a: (mean(v) if v else None) for a, v in per_arm.items()}
        return out

    # ── C1/C2: x1.25 time ratios ──
    for cell in X125_CELLS:
        reps = rep_means("p313", cell, 0)
        pairs = [(r.get("lever"), r.get("base")) for r in reps.values()]
        pt, lo, hi = paired_log_ratio(pairs)
        # FAIL-CLOSED: NO_DATA unless every rep 1..9 / every permutation has
        # a positive finite ns/op on both arms; the upper CI must exist too.
        data = metric_complete("p313", cell, 0)
        ok = data and pt is not None and hi is not None \
            and hi <= x125_thresh
        add(f"C1/C2 {cell} lever/base ns/op ratio (AMD<={X125_AMD}, "
            f"Intel<={X125_INTEL})", "time-ratio", pt, lo, hi, x125_thresh,
            ok, data=data)
    # ── C3: g1 time ratios ──
    for cell in G1_CELLS:
        reps = rep_means("g1", cell, 0)
        pairs = [(r.get("lever"), r.get("base")) for r in reps.values()]
        pt, lo, hi = paired_log_ratio(pairs)
        data = metric_complete("g1", cell, 0)
        ok = data and pt is not None and hi is not None and hi <= TIME_RATIO
        add(f"C3 {cell} lever/base ns_per_op <= {TIME_RATIO}", "time-ratio",
            pt, lo, hi, TIME_RATIO, ok, data=data)
    # ── C4: RSS ratios + medians reported for every timed cell ──
    for cell in RSS_CELLS:
        fam = "p313" if ("p313", cell) in idx else "g1"
        reps = rep_means(fam, cell, 1)
        # The criterion's `data` is valid ONLY when the full evidence set
        # exists: all MIN_REPS (9) reps, and every per-rep lever AND base
        # peak RSS is present and > 0 (p313 metric index 1 is the wait4
        # `ru_maxrss_kb`; g1 metric index 1 is the judge-reported
        # `peak_rss` — parse_metric already maps each family correctly).
        # Any nonpositive/missing RSS means the metric cell is NO_DATA,
        # never a silently reduced median (E6/E4 flag it as a problem too).
        # EXACTLY all MIN_REPS expected reps, every permutation, and a
        # positive finite peak RSS for base AND lever in every rep slot.
        # rep_means alone can mask an invalid cell (its per-rep mean silently
        # drops Nones), so `complete` is derived from metric_complete, which
        # inspects the RAW per-record values instead.
        complete = metric_complete(fam, cell, 1)
        ratios = [(r["lever"] / r["base"]) for r in reps.values()
                  if r.get("lever") is not None and r.get("base") is not None
                  and r["lever"] > 0 and r["base"] > 0]
        lrss = [r["lever"] for r in reps.values()
                if r.get("lever") is not None]
        brss = [r["base"] for r in reps.values()
                if r.get("base") is not None]
        lm_rss = median(lrss) if (complete and lrss) else None
        bm_rss = median(brss) if (complete and brss) else None
        ok = complete and bool(ratios) and median(ratios) <= RSS_RATIO
        add(f"C4 {cell} peak RSS lever/base median ratio <= {RSS_RATIO} "
            f"(lever_median_kb={lm_rss}, base_median_kb={bm_rss})",
            "rss-ratio-median", median(ratios) if ratios else None,
            None, None, RSS_RATIO, ok, data=complete)
    # ── C5/C6: empty floor — PAIRED per-ordinal diffs. E3 enforces that
    # every ordinal triple contains exactly the three arms under exactly one
    # permutation, so lever−base is computed WITHIN each ordinal; indexes
    # are never dropped or matched independently.
    ereps_all = idx.get(("empty", "empty"), {})
    diffs, sd_ = [], []
    lm_rss_l, bm_rss_l, mm_rss_l = [], [], []
    for t in sorted(ereps_all):
        arms = {}
        for arms_per_perm in ereps_all[t].values():
            arms.update(arms_per_perm)
        if set(arms) != set(ARMS):
            continue  # E3 flags the incomplete ordinal; not paired here
        lr = parse_metric(arms["lever"])
        br = parse_metric(arms["base"])
        mr = parse_metric(arms["mi"])
        if lr[1] is not None and br[1] is not None:
            diffs.append(lr[1] - br[1])
        if arms["lever"].get("wall_ns") is not None \
                and arms["base"].get("wall_ns") is not None:
            sd_.append(arms["lever"]["wall_ns"]
                       - arms["base"]["wall_ns"])
        for arm, r in (("lever", lr), ("base", br), ("mi", mr)):
            if r[1] is not None:
                {"lever": lm_rss_l, "base": bm_rss_l,
                 "mi": mm_rss_l}[arm].append(r[1])
    lm_rss = median(lm_rss_l) if lm_rss_l else None
    bm_rss = median(bm_rss_l) if bm_rss_l else None
    mm_rss = median(mm_rss_l) if mm_rss_l else None
    ok = bool(diffs) and median(diffs) / 1024.0 <= EMPTY_RSS_DIFF_MIB
    add(f"C5 empty RSS floor paired per-ordinal diff median <= "
        f"{EMPTY_RSS_DIFF_MIB} MiB "
        f"(lever_median_kb={lm_rss}, base_median_kb={bm_rss}, "
        f"mi_median_kb={mm_rss})",
        "rss-diff-median", median(diffs) / 1024.0 if diffs else None,
        None, None, EMPTY_RSS_DIFF_MIB, ok, data=bool(diffs))
    # C6 is NO_DATA unless ALL EMPTY_LAUNCHES paired wall_ns diffs exist: a
    # partial set must never yield a reduced median (E6 also flags each
    # missing wall_ns per record).
    ok = len(sd_) == EMPTY_LAUNCHES \
        and median(sd_) / 1000.0 <= EMPTY_START_DIFF_US
    add(f"C6 empty start-time paired per-ordinal diff median <= "
        f"{EMPTY_START_DIFF_US} us",
        "time-diff-median", median(sd_) / 1000.0 if sd_ else None,
        None, None, EMPTY_START_DIFF_US, ok,
        data=len(sd_) == EMPTY_LAUNCHES)

    # ── AnonHugePages + all-arm peak-RSS medians, per cell, REPORTED for
    # everything (descriptive; p313 RSS is the per-arm ru_maxrss process
    # peak, g1 RSS is the judge-reported peak_rss) ──
    ahp_lines = []
    for fam, cells in (("g1", G1_CELLS), ("p313", P313_TIMED_CELLS),
                       ("empty", ["empty"])):
        for cell in cells:
            flat = [arms for perms in
                    idx.get((fam, cell), {}).values()
                    for arms in perms.values()]
            meds = {}
            for arm in ARMS:
                av = [parse_metric(a[arm])[2] for a in flat
                      if arm in a and parse_metric(a[arm])[2] is not None]
                rv = [parse_metric(a[arm])[1] for a in flat
                      if arm in a and parse_metric(a[arm])[1] is not None]
                meds[arm] = (median(av) if av else None,
                             median(rv) if rv else None)
            if any(m != (None, None) for m in meds.values()):
                ahp_lines.append((fam, cell, meds))

    # ── O1: strict only where expected ──
    o1_ok, o1_notes = True, []
    for fam, cell in O1_STRICT:
        flat = [arms for perms in idx.get((fam, cell), {}).values()
                for arms in perms.values()]
        la = [parse_metric(a["lever"])[2] for a in flat if "lever" in a]
        ba = [parse_metric(a["base"])[2] for a in flat if "base" in a]
        lm = median([x for x in la if x is not None]) if la else None
        bm = median([x for x in ba if x is not None]) if ba else None
        if lm is None or bm is None:
            o1_ok = False
            o1_notes.append(f"{fam} {cell}: missing activation data "
                            f"(lever={lm} base={bm})")
        elif not (lm > 0) or bm != 0:
            o1_ok = False
            o1_notes.append(f"{fam} {cell}: expected lever>0 base==0, "
                            f"got lever={lm} base={bm}")
    add("O1 activation oracle (strict cells only: p313 x1.25 cold/warm + "
        "empty primordial): lever AnonHugePages median > 0, base == 0; other "
        "cells reported, not gated", "oracle", None, None, None, None, o1_ok,
        data=True)

    # ── O2: config family, sefer_pool arm ──
    o2_ok, o2_notes = True, []
    cfg = idx.get(("config", "config-probe"), {})
    seen_arms = {}
    for rep, perms in cfg.items():
        for perm, arms in perms.items():
            for arm, rec in arms.items():
                m = parse_metric(rec)
                # The record DUPLICATES the config judge's thp_req/thp_res;
                # both must agree with the actual child JSON line (the schema
                # validator parses that JSON independently).
                try:
                    cj, jreq, jres = validate_stdout("config",
                                                     rec.get("child_stdout"))
                except ValueError as e:
                    o2_ok = False
                    o2_notes.append(f"config {arm}: child stdout schema "
                                    f"invalid: {e}")
                    continue
                if (m[4], m[5]) != (jreq, jres):
                    o2_ok = False
                    o2_notes.append(
                        f"config {arm}: record thp_req={m[4]} "
                        f"thp_res={m[5]} != child JSON thp_req={jreq} "
                        f"thp_res={jres} (record/JSON drift)")
                # THP evidence rule (new schema strict applies; legacy
                # accepted only with numeric req==res; PRESENT null fails
                # strict-bool — absence vs null are never conflated)
                # — fail-closed.
                applies = thp_fields(rec)[0]
                try:
                    validate_thp_evidence("config", applies, m[4], m[5])
                except ValueError as e:
                    o2_ok = False
                    o2_notes.append(f"config {arm}: thp evidence invalid: "
                                    f"{e}")
                    continue
                # Zero-trust flag agreement: the OUTER record's
                # thp_req_applies and the CHILD stdout's flag must describe
                # the SAME schema — outer true requires the child flag to
                # be strictly present-and-true, and a legacy outer record
                # (flag ABSENT) requires the child stdout to be legacy too
                # (flag ABSENT). Any present/null/false child flag under a
                # true outer flag, or a new-schema child flag under a
                # legacy outer record, is record/JSON schema drift —
                # flagged, never accepted. (A PRESENT null/false child flag
                # is already rejected by validate_stdout above; the check
                # below closes the outer-vs-child drift hole.)
                cj_flag = cj["thp_req_applies"] \
                    if "thp_req_applies" in cj else LEGACY_APPLIES
                if applies is True and cj_flag is not True:
                    o2_ok = False
                    o2_notes.append(
                        f"config {arm}: outer thp_req_applies=true but "
                        f"child stdout flag is "
                        f"{'ABSENT (legacy child)' if cj_flag is LEGACY_APPLIES else cj_flag!r} "
                        f"(record/JSON schema drift)")
                elif applies is LEGACY_APPLIES \
                        and cj_flag is not LEGACY_APPLIES:
                    o2_ok = False
                    o2_notes.append(
                        f"config {arm}: legacy outer record (no "
                        f"thp_req_applies) but child stdout carries flag "
                        f"{cj_flag!r} (record/JSON schema drift)")
                seen_arms[arm] = (m[4], m[5])
    for arm in ("base", "lever"):
        req, res = seen_arms.get(arm, (None, None))
        if arm not in seen_arms:
            o2_ok = False
            o2_notes.append(f"config {arm}: config family missing — O2 has "
                            f"no evidence (insufficient data)")
        elif req != EXPECTED_THP or res != EXPECTED_THP:
            o2_ok = False
            o2_notes.append(f"config {arm}: thp_req={req} thp_res={res} "
                            f"!= default {EXPECTED_THP} (missing or non-"
                            f"sefer_pool config probe)")
    if o2_ok and seen_arms.get("base") != seen_arms.get("lever"):
        o2_ok = False
        o2_notes.append(f"config drift base vs lever: {seen_arms}")
    add("O2 config oracle: config family thp_req==thp_res==1 for base+lever "
        "(sefer_pool arm; WJ_THP default; empty family carries no config and "
        "is not required; mi excluded — mimalloc exposes no Sefer counter)",
        "oracle", None, None, None, None, o2_ok,
        data=True)  # a MISSING config family is itself a gate failure

    # ── report ──
    fmt = lambda v: "n/a" if v is None else f"{v:.4f}"
    rep_lines = ["# P319 lever decision report (generated)", "",
                 f"vendor: {vendor}; violations: {len(violations)}; "
                 f"enforcement problems: {len(problems)}", ""]
    rep_lines.append("## Criteria")
    rep_lines.append("")
    for r in results:
        rep_lines.append(
            f"- {r['criterion']}: point={fmt(r['point'])} "
            f"ci95=[{fmt(r['ci95_lo'])}, {fmt(r['ci95_hi'])}] "
            f"threshold={fmt(r['threshold'])} "
            f"status={r['status']}")
    rep_lines.append("")
    rep_lines.append("## All-arm medians per cell (peak RSS kb; "
                     "AnonHugePages kb) — descriptive, all three arms "
                     "(p313 RSS = ru_maxrss process peak; g1 RSS = "
                     "peak_rss; acceptance ratio remains lever/base)")
    rep_lines.append("")
    for fam, cell, meds in ahp_lines:
        strict = " [O1-strict]" if (fam, cell) in O1_STRICT else ""
        rep_lines.append(
            f"- {fam} {cell}{strict}: "
            + " ".join(f"{arm}=(rss={meds[arm][1]}, ahp={meds[arm][0]})"
                       for arm in ARMS))
    rep_lines.append("")
    if o1_notes:
        rep_lines.append("## O1 notes")
        rep_lines.extend(f"- {n}" for n in o1_notes[:20])
        rep_lines.append("")
    if o2_notes:
        rep_lines.append("## O2 notes")
        rep_lines.extend(f"- {n}" for n in o2_notes[:20])
        rep_lines.append("")
    if problems:
        rep_lines.append("## Enforcement problems")
        rep_lines.extend(f"- {p}" for p in problems[:50])
        rep_lines.append("")
    rep_lines.append(f"decision: {'FAIL' if violations or problems else 'PASS'} "
                     f"({len(violations)} violations)")
    rep_lines.append("")
    return "\n".join(rep_lines), violations, problems, results


# ── selftest ────────────────────────────────────────────────────────────────

def selftest():
    """Synthetic fixtures ONLY (clearly labelled; never written to the repo,
    never presented as measurements). The positive fixture is built with the
    SAME `p319_records.build_record` the driver uses."""
    import tempfile
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    SHA_B, SHA_L, SHA_M = "a" * 64, "b" * 64, "c" * 64
    EXPECT = (f"base={SHA_B},lever={SHA_L},mi={SHA_B},mi-empty={SHA_M}")
    # In-memory FULL basename manifest used by the positive selftest helper:
    # the compliant fixture is ALWAYS evaluated against a complete manifest,
    # never against an absent/empty one (that is a full-mode hard error).
    MANIFEST_MAP = {
        "judge_base": SHA_B, "judge_lever": SHA_L,
        "empty_base": SHA_B, "empty_lever": SHA_L, "empty_mi": SHA_M,
        "config_base": SHA_B, "config_lever": SHA_L}

    from types import SimpleNamespace
    _OMIT = object()  # "field not written" — distinct from JSON null

    def mk_ru(rss_kb):
        """A wait4 rusage stand-in with REAL nonzero magnitudes — the
        kernel always reports a nonzero ru_maxrss, so the positive fixture
        must too (zero/missing ru_maxrss is an E6 rejection)."""
        return SimpleNamespace(ru_maxrss=rss_kb, ru_utime=0.001,
                               ru_stime=0.002, ru_minflt=321, ru_majflt=0)

    def perf_row(family, cell, rep, perm, arm, ns, ah, cs, sha, rss=12000,
                 bad_thp=False, extra_line=False, zero_peak=False,
                 wall_ns=1000, null_sefer=False, applies=False,
                 applies_extra=None, stdout_applies=_OMIT, stdout_thp=_OMIT):
        # `stdout_applies`/`stdout_thp`: when stdout_applies is _OMIT the
        # child stdout carries NO thp_req_applies flag (legacy stdout);
        # otherwise the flag is embedded and thp_req/thp_res are written
        # as `stdout_thp` (None = JSON null, the compliant new g1 shape).
        # pos mirrors the REAL driver: the arm's index inside the permutation
        pos = PERMUTATIONS[perm].index(arm)
        bins = {"base": "/x/judge_base", "lever": "/x/judge_lever",
                "mi": "/x/judge_base"}
        if family == "g1":
            # g1_wild_judge stdout (enabled.rs ~985): ONE line with scenario,
            # arm, seed, scale, ops, ns_per_op, peak_rss, end_rss, checksum
            # (integer), anon_huge_peak, anon_huge_end.
            stdout = json.dumps({
                "scenario": cell.split("@", 1)[0], "arm": arm, "seed": 1,
                "scale": 1, "ops": 1000000, "ns_per_op": ns,
                "peak_rss": 0 if zero_peak else rss, "end_rss": rss - 128,
                "checksum": cs, "anon_huge_peak": ah, "anon_huge_end": ah})
            if stdout_applies is not _OMIT:
                # New-schema g1 stdout: flag present + req/res (null or the
                # explicitly supplied `stdout_thp` pair).
                stdout = json.dumps({
                    "scenario": cell.split("@", 1)[0], "arm": arm, "seed": 1,
                    "scale": 1, "ops": 1000000, "ns_per_op": ns,
                    "peak_rss": 0 if zero_peak else rss, "end_rss": rss - 128,
                    "checksum": cs, "anon_huge_peak": ah, "anon_huge_end": ah,
                    "thp_req_applies": stdout_applies,
                    "thp_req": stdout_thp if stdout_thp is not _OMIT else None,
                    "thp_res": stdout_thp if stdout_thp is not _OMIT else None})
            if extra_line:
                stdout += "\nSECOND LINE: must be rejected"
        else:
            # p313_fault_probe stdout (emit(), ~line 832): ONE line, top-level
            # arm/workload/cell/ops/ns_per_op/checksum(string),
            # phases:{setup,timed,teardown} each with minflt/majflt/utime_us/
            # stime_us + the smaps rss_kb_delta/anon_huge_kb_delta/
            # anon_huge_kb_end, sefer_stats (REAL counter-delta object on the
            # sefer arms under production,alloc-stats,internals — JSON null
            # ONLY on the mi arm), realloc with EXACTLY six fields
            # (integer internals counters on the sefer arms, nulls on mi,
            # copied_bytes always null), and thp_config as JSON null (the
            # production probe build has no alloc-decommit, so emit() prints
            # the literal `null` fallback — never a THP-mode string).
            phase = {"minflt": 12, "majflt": 0, "utime_us": 1500,
                     "stime_us": 900, "rss_kb_delta": rss,
                     "anon_huge_kb_delta": ah, "anon_huge_kb_end": ah}
            if arm == "mi" or null_sefer:
                sefer_stats = None
                realloc = {"moved": 0, "total": 6, "inplace_large": None,
                           "inplace_small": None, "fastpath_decline": None,
                           "copied_bytes": None}
            else:
                # REALISTIC non-null counter deltas, exactly the 12 source
                # keys of stats_delta_json (examples/p313_fault_probe.rs
                # ~line 804); large_cache_misses is ALWAYS null (no such
                # AllocStats counter exists).
                sefer_stats = {
                    "large_cache_hits": 412, "decommit_calls": 3,
                    "large_xthread_reclaimed": 17, "tcache_hits": 9981,
                    "segments_reserved_total": 64,
                    "segments_released_total": 51,
                    "heaps_claimed_high_water": 8,
                    "foreign_or_unroutable_frees": 0,
                    "config_conflicts": 0, "thp_tuple_conflicts": 0,
                    "large_cache_misses": None, "large_zero_pass_calls": 22}
                realloc = {"moved": 1, "total": 6, "inplace_large": 4,
                           "inplace_small": 2, "fastpath_decline": 1,
                           "copied_bytes": None}
            # the probe prints its REAL arm name: base->sefer,
            # lever->sefer-thp, mi->mi (source: Arm::name()).
            probe_arm = {"base": "sefer", "lever": "sefer-thp",
                         "mi": "mi"}[arm]
            stdout = json.dumps({
                "arm": probe_arm, "workload": "p313_fault_probe", "cell": cell,
                "ops": 6, "ns_per_op": ns, "checksum": cs,
                "phases": {"setup": dict(phase), "timed": dict(phase),
                           "teardown": dict(phase)},
                "sefer_stats": sefer_stats,
                "realloc": realloc,
                "thp_config": "always [madvise] never" if bad_thp else None})
        return build_record(
            family, arm, cell, rep, perm, pos, bins[arm], sha, wall_ns, 0,
            ru=mk_ru(rss), child_stdout=stdout,
            extra=dict(applies_extra) if applies_extra
            else ({"thp_req_applies": applies}
                  if applies
                  # New schema (matches the real driver): nonconfig rows carry
                  # applies false WITH explicit outer thp_req/thp_res null.
                  else {"thp_req_applies": applies,
                        "thp_req": None, "thp_res": None}))

    def fixture(violate=False, oracle_fail=False, checksum_flip=False,
                drop_perm=False, duplicate=False, drop_arm=False,
                bad_hash=False, config_drift=False, with_config=True,
                bad_thp=False, zero_ru=False, extra_line=False,
                zero_peak=False, zero_ns=False, no_wall=False,
                no_wall_one=False, json_thp_drift=False,
                null_sefer=False, bad_applies=False, g1_applies_true=False,
                config_applies_false=False, null_applies=False,
                g1_stdout_new=False, g1_stdout_thp_numeric=False,
                config_applies_null=False,
                config_child_flag_absent=False, config_child_flag_null=False,
                config_child_flag_false=False):
        rows = []
        cells = [("g1", f"{c}@1", c) for c in G1_CELLS] \
            + [("p313", c, c) for c in P313_TIMED_CELLS]
        for family, cell, scenario in cells:
            for rep in range(1, 10):
                perms = list(range(6))
                if drop_perm:
                    perms = perms[:-1]
                for perm in perms:
                    arms = ["base", "lever", "mi"]
                    if drop_arm and perm == 0:
                        arms = ["base", "lever"]
                    for arm in arms:
                        ns = 100.0
                        if arm == "lever":
                            ns = 130.0 if violate else 70.0
                        if zero_ns and family == "p313" \
                                and scenario == X125_CELLS[0] \
                                and rep == 1 and perm == 0 and arm == "lever":
                            ns = 0.0  # invalid metric cell: fail-closed
                        ah = (0 if (arm == "lever" and oracle_fail)
                              else 2048 if arm == "lever" else 0)
                        cs = 12345 if family == "g1" else "deadbeef"
                        if checksum_flip and arm == "mi":
                            cs = 67890 if family == "g1" else "feedface"
                        sha = {"base": SHA_B, "lever": SHA_L,
                               "mi": SHA_B}[arm]
                        if bad_hash and arm == "lever" and perm == 0 \
                                and rep == 1:
                            sha = "d" * 64
                        rss = 0 if (zero_ru and arm == "lever"
                                    and rep == 1 and perm == 0) else 12000
                        rows.append(dumps(perf_row(
                            family, cell, rep, perm, arm, ns, ah, cs, sha,
                            rss=rss, bad_thp=bad_thp,
                            extra_line=extra_line, zero_peak=zero_peak,
                            wall_ns=None if no_wall else 1000,
                            null_sefer=null_sefer,
                            # zero-trust negatives: PRESENT null applies on
                            # one g1 row (fails strict bool, unlike absence)
                            applies_extra={"thp_req_applies": None}
                            if (null_applies and family == "g1" and rep == 1
                                and perm == 0 and arm == "base")
                            else {"thp_req_applies": "yes"}
                            if (bad_applies and family == "g1" and rep == 1
                                and perm == 0 and arm == "base") else None,
                            # new-schema g1 stdout flag: false + null req/res
                            # (accepted) or false + numeric req/res (rejected)
                            stdout_applies=False
                            if (family == "g1" and rep == 1 and perm == 0
                                and arm == "base"
                                and (g1_stdout_new or g1_stdout_thp_numeric))
                            else _OMIT,
                            stdout_thp=1 if g1_stdout_thp_numeric else _OMIT,
                            applies=True if (g1_applies_true and family == "g1"
                                             and rep == 1 and perm == 0
                                             and arm == "base") else False)))
                        if duplicate and arm == "base" and perm == 0 \
                                and rep == 1:
                            rows.append(rows[-1])
        schedule = empty_perm_schedule(EMPTY_LAUNCHES)
        for arm in ARMS:
            bin_ = {"base": "/x/empty_base", "lever": "/x/empty_lever",
                    "mi": "/x/empty_mi"}[arm]
            sha = {"base": SHA_B, "lever": SHA_L, "mi": SHA_M}[arm]
            for t, perm in enumerate(schedule):
                rss = 0 if (zero_ru and arm == "lever" and t == 0) else 4600
                rows.append(dumps(build_record(
                    "empty", arm, "empty", t, perm,
                    PERMUTATIONS[perm].index(arm), bin_, sha,
                    None if (no_wall or (no_wall_one and arm == "lever"
                                         and t == 0)) else 900, 0,
                    ru=mk_ru(rss),
                    child_stdout=json.dumps({
                        "workload": "p319_first_alloc", "first_alloc_ns": 500,
                        "anon_huge_kb": 2048 if arm == "lever" else 0,
                        # vsize_kb = /proc/self/statm FIRST field = VIRTUAL
                        # size (NOT resident RSS); C5 RSS evidence comes from
                        # the driver's wait4 ru_maxrss, recorded above.
                        "vsize_kb": 6600}))))
        if with_config:
            for arm, sha, bin_ in (("base", SHA_B, "/x/config_base"),
                                   ("lever", SHA_L, "/x/config_lever")):
                res = 0 if config_drift and arm == "lever" else 1
                # REAL config-judge stdout shape: RESULT diagnostic lines
                # around the single JSON line; thp_req/thp_res are parsed
                # from the JSON line specifically.
                json_res = 0 if (json_thp_drift and arm == "lever") else res
                # Zero-trust child flag (new schema): the COMPLIANT fixture
                # child carries thp_req_applies=true (matching the outer
                # true). The negative-control kwargs below put the lever
                # arm's child into a flag state that must be flagged by O2
                # (schema drift) or rejected by validate_stdout (null/false
                # are never legal child-flag values on config).
                child_flag = True
                child_flag_present = True
                if arm == "lever":
                    if config_child_flag_absent:
                        child_flag_present = False
                    elif config_child_flag_null:
                        child_flag = None
                    elif config_child_flag_false:
                        child_flag = False
                cj_obj = {"scenario": "grow1k", "arm": "sefer_pool",
                          "seed": 1, "scale": 1, "ops": 1000,
                          "ns_per_op": 1.0, "peak_rss": 9000,
                          "end_rss": 8800, "checksum": 1,
                          "thp_req": 1, "thp_res": json_res}
                if child_flag_present:
                    cj_obj["thp_req_applies"] = child_flag
                stdout = (
                    "RESULT pool_req=4\nRESULT pool_res=16384\n"
                    + json.dumps(cj_obj)
                    + "\nRESULT user_ms=0\nRESULT faults=0")
                # json_thp_drift: the RECORD still claims thp_res == res
                # while the child JSON says 0 — O2 must flag the drift.
                cfg_extra = {"thp_req_applies": True,
                             "thp_req": 1, "thp_res": res}
                if config_applies_false and arm == "lever":
                    # negative control: config must carry applies TRUE
                    cfg_extra["thp_req_applies"] = False
                    cfg_extra["thp_req"] = None
                    cfg_extra["thp_res"] = None
                if config_applies_null and arm == "lever":
                    # zero-trust negative control: PRESENT JSON null is not
                    # legacy absence — it must fail strict bool
                    cfg_extra["thp_req_applies"] = None
                rows.append(dumps(build_record(
                    "config", arm, "config-probe", 1, 0, 0, bin_, sha, 0, 0,
                    ru=mk_ru(9000), child_stdout=stdout, extra=cfg_extra)))
        return "\n".join(rows) + "\n"

    def run(text, expect=EXPECT, manifest=None):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False,
                                         encoding="utf-8") as f:
            f.write(text)
            path = f.name
        try:
            with open(path, encoding="utf-8") as f:
                lines = f.readlines()
            idx, pparse = collect(lines)
            enf = enforce([json.loads(l) for l in lines if l.strip()],
                          idx, load_expect(expect),
                          MANIFEST_MAP if manifest is None else manifest)
            return pparse + enf
        finally:
            os.unlink(path)

    # statistics basics
    pt, lo, hi = paired_log_ratio([(1.0, 1.0)] * 9)
    check("identity pairs -> ratio 1 inside CI", pt == 1.0 and lo <= 1.0 <= hi)
    pt, _, _ = paired_log_ratio([(0, 1), (2.0, 1.0)])
    check("zero-value pair skipped (n=1 -> undefined)", pt is None)

    probs_ok = run(fixture())
    check("compliant fixture: zero enforcement problems", not probs_ok)
    listed = []
    for l in fixture().splitlines():
        r = json.loads(l)
        if r.get("family") == "empty":
            r["perm"] = list(PERMUTATIONS[r["perm"]])
        listed.append(dumps(r))
    check("list-valued idle-process perm (first full slot build) accepted",
          not run("\n".join(listed) + "\n"))
    check("checksum mismatch flagged",
          any(p[0] == "checksum-mismatch" for p in run(fixture(checksum_flip=True))))
    check("missing permutation flagged",
          any(p[0] == "missing-permutation" for p in run(fixture(drop_perm=True))))
    check("missing arm flagged",
          any(p[0] == "missing-arm" for p in run(fixture(drop_arm=True))))
    check("duplicate slot flagged",
          any(p[0] == "duplicate-slot" for p in run(fixture(duplicate=True))))
    check("bad binary hash flagged",
          any(p[0] == "bin-sha256-mismatch" for p in run(fixture(bad_hash=True))))

    # E0: wrong position / wrong permutation / missing cell / empty schedule
    wrong_pos = [json.loads(l) for l in fixture().splitlines()]
    for r in wrong_pos:
        if r["family"] == "g1" and r["cell"].startswith("wild@") \
                and r["rep"] == 1 and r["perm"] == 0 and r["arm"] == "mi":
            r["pos"] = 0  # PERMUTATIONS[0].index("mi") == 2
            break
    check("wrong position flagged",
          any(p[0] == "bad-position" for p in run(
              "\n".join(dumps(r) for r in wrong_pos) + "\n")))
    wrong_perm = [json.loads(l) for l in fixture().splitlines()]
    for r in wrong_perm:
        if r["family"] == "p313" and r["rep"] == 2 and r["perm"] == 5:
            r["perm"] = 9  # out of range 0..5
            break
    check("out-of-range permutation flagged",
          any(p[0] == "perm-out-of-range" for p in run(
              "\n".join(dumps(r) for r in wrong_perm) + "\n")))
    # a wrong perm in one empty triple puts the arms outside the schedule
    wrong_empty = []
    for l in fixture().splitlines():
        r = json.loads(l)
        if r.get("family") == "empty" and r.get("rep") == EMPTY_LAUNCHES - 1:
            r["perm"] = 0  # schedule wants EMPTY_EXTRA_PERMS-based index
        wrong_empty.append(dumps(r))
    check("wrong empty perm flagged",
          any(p[0] == "empty-extra-slot" for p in run(
              "\n".join(wrong_empty) + "\n")))
    drop_cell = [l for l in fixture().splitlines()
                 if json.loads(l).get("family") != "p313"
                 or json.loads(l).get("cell") != "z1m-fresh"]
    check("whole missing cell flagged",
          any(p[0] == "missing-cell" and p[1] == "p313"
              and p[2] == "z1m-fresh" for p in run("\n".join(drop_cell) + "\n")))
    # E0 exactness: an EXTRA rep (10) or an EXTRA cell must be rejected.
    extra_rep = [json.loads(l) for l in fixture().splitlines()]
    src = next(r for r in extra_rep
               if r["family"] == "g1" and r["rep"] == 9 and r["perm"] == 0)
    extra_rep.append(build_record(
        src["family"], src["arm"], src["cell"], 10, src["perm"], src["pos"],
        "/" + src["bin"], src["bin_sha256"], src["wall_ns"], src["status"],
        child_stdout=src["child_stdout"]))
    check("extra rep (>9) flagged",
          any(p[0] == "unexpected-rep" and p[3] == 10
              for p in run("\n".join(dumps(r) for r in extra_rep) + "\n")))
    extra_cell = [json.loads(l) for l in fixture().splitlines()]
    src = next(r for r in extra_cell if r["family"] == "p313")
    extra_cell.append(build_record(
        src["family"], src["arm"], "unexpected-extra-cell", src["rep"],
        src["perm"], src["pos"], "/" + src["bin"], src["bin_sha256"],
        src["wall_ns"], src["status"], child_stdout=src["child_stdout"]))
    check("extra cell flagged",
          any(p[0] == "unexpected-cell" and p[1] == "p313"
              and p[2] == "unexpected-extra-cell"
              for p in run("\n".join(dumps(r) for r in extra_cell) + "\n")))
    # E0-pinned 1934-slot contract negatives: an extra config record on an
    # unexpected slot, a DUPLICATE config slot on an expected slot (collect
    # flags it), an unexpected family, and the resulting record-count drift.
    extra_cfg = [json.loads(l) for l in fixture().splitlines()]
    csrc = next(r for r in extra_cfg if r["family"] == "config")
    extra_cfg.append(build_record(
        "config", "base", "config-probe", 2, 0, 0, csrc["argv0"],
        csrc["bin_sha256"], 0, 0, child_stdout=csrc["child_stdout"],
        extra={"thp_req": 1, "thp_res": 1}))
    probs_xc = run("\n".join(dumps(r) for r in extra_cfg) + "\n")
    check("extra config record (unexpected slot) flagged",
          any(p[0] == "config-extra-record" and p[1] == (2, 0, "base")
              for p in probs_xc))
    check("record-count drift flagged (1935 != 1934)",
          any(p[0] == "record-count-mismatch" and p[1] == 1935
              for p in probs_xc))
    dup_cfg = [json.loads(l) for l in fixture().splitlines()]
    dsrc = next(r for r in dup_cfg if r["family"] == "config"
                and r["arm"] == "base")
    dup_cfg.append(dsrc)
    check("duplicate config slot flagged by collect",
          any(p[0] == "duplicate-slot" and p[2] == ("config", "config-probe",
                                                    1, 0, "base")
              for p in run("\n".join(dumps(r) for r in dup_cfg) + "\n")))
    bad_fam = [json.loads(l) for l in fixture().splitlines()]
    fsrc = next(r for r in bad_fam if r["family"] == "g1")
    bad_fam.append(build_record(
        "bogus", "base", "bogus-cell", 1, 0, 0, fsrc["argv0"],
        fsrc["bin_sha256"], 1000, 0, child_stdout=fsrc["child_stdout"]))
    probs_bf = run("\n".join(dumps(r) for r in bad_fam) + "\n")
    check("unexpected family flagged",
          any(p[0] == "unexpected-family" and p[1] == "bogus"
              for p in probs_bf))
    check("record-count mismatch flagged (bogus family row)",
          any(p[0] == "record-count-mismatch" for p in probs_bf))
    # E4 argv0 negatives: basename(argv0) != bin, and a non-absolute argv0.
    rel_argv0 = [json.loads(l) for l in fixture().splitlines()]
    for r in rel_argv0:
        if r["family"] == "g1" and r["arm"] == "base":
            r["argv0"] = "judge_base"  # relative — must be rejected
            break
    check("non-absolute argv0 flagged",
          any(p[0] == "argv0-not-absolute"
              for p in run("\n".join(dumps(r) for r in rel_argv0) + "\n")))
    diff_base = [json.loads(l) for l in fixture().splitlines()]
    for r in diff_base:
        if r["family"] == "p313" and r["arm"] == "lever":
            r["argv0"] = "/x/somewhere_else/judge_lever_renamed"  # basename != bin
            break
    check("argv0 basename != bin flagged",
          any(p[0] == "argv0-basename-mismatch" and p[4] ==
              "/x/somewhere_else/judge_lever_renamed"
              for p in run("\n".join(dumps(r) for r in diff_base) + "\n")))
    # E5: a failed launch (nonzero wait4 status) must be rejected.
    fail_status = [json.loads(l) for l in fixture().splitlines()]
    for r in fail_status:
        if r["family"] == "empty" and r["rep"] == 0:
            r["status"] = 256
            break
    check("nonzero wait4 status flagged",
          any(p[0] == "nonzero-status" and p[5] == 256
              for p in run("\n".join(dumps(r) for r in fail_status) + "\n")))
    # E6 negative controls: source-schema invariants.
    check("non-null p313 thp_config string rejected",
          any(p[0] == "stdout-schema" and "thp_config" in str(p)
              for p in run(fixture(bad_thp=True))))
    check("zero ru_maxrss flagged",
          any(p[0] == "ru-maxrss-nonpositive"
              for p in run(fixture(zero_ru=True))))
    check("extra stdout line flagged (one-JSON-line invariant)",
          any(p[0] == "stdout-schema" and "exactly one nonempty" in str(p)
              for p in run(fixture(extra_line=True))))
    incomplete = [l for l in fixture().splitlines()
                  if not (json.loads(l).get("family") == "empty"
                          and json.loads(l).get("rep") == EMPTY_LAUNCHES - 1)]
    check("incomplete empty schedule flagged",
          any(p[0] == "missing-arm" and p[1] == "empty"
              and p[2] == "empty" and p[3] == EMPTY_LAUNCHES - 1
              for p in run("\n".join(incomplete) + "\n")))

    def write_fix(text):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False,
                                         encoding="utf-8") as f:
            f.write(text)
            return f.name
    # FULL binary manifest (sha256sum format, keyed by basename): the
    # positive decision is evaluated WITH the manifest supplied, never
    # absent — a hash missing from the manifest is an error in full/gated
    # runs.
    MANIFEST = "\n".join([
        f"{MANIFEST_MAP['judge_base']}  judge_base",
        f"{MANIFEST_MAP['judge_lever']}  judge_lever",
        f"{MANIFEST_MAP['empty_base']}  empty_base",
        f"{MANIFEST_MAP['empty_lever']}  empty_lever",
        f"{MANIFEST_MAP['empty_mi']}  empty_mi",
        f"{MANIFEST_MAP['config_base']}  config_base",
        f"{MANIFEST_MAP['config_lever']}  config_lever"]) + "\n"

    def write_manifest(text=MANIFEST):
        with tempfile.NamedTemporaryFile("w", suffix=".sha256", delete=False,
                                         encoding="utf-8") as f:
            f.write(text)
            return f.name
    good = write_fix(fixture())
    bad = write_fix(fixture(violate=True))
    orcf = write_fix(fixture(oracle_fail=True))
    cfgd = write_fix(fixture(config_drift=True))
    nocfg = write_fix(fixture(with_config=False))
    man = write_manifest()
    man_short = write_manifest("\n".join(
        l for l in MANIFEST.splitlines() if SHA_L not in l) + "\n")
    peak0 = write_fix(fixture(zero_peak=True))
    noc3 = write_fix("\n".join(
        l for l in fixture().splitlines()
        if not (json.loads(l).get("family") == "g1"
                and json.loads(l).get("cell").startswith("wild@"))) + "\n")
    noc4 = write_fix("\n".join(
        l for l in fixture().splitlines()
        if not (json.loads(l).get("family") == "p313"
                and json.loads(l).get("cell") == "z1m-warm")) + "\n")
    nowall = write_fix(fixture(no_wall=True))
    nowall1 = write_fix(fixture(no_wall_one=True))
    zns = write_fix(fixture(zero_ns=True))
    zru = write_fix(fixture(zero_ru=True))
    jdrift = write_fix(fixture(json_thp_drift=True))
    nsef = write_fix(fixture(null_sefer=True))
    try:
        rep_good, viol_good, probs_g, res_good = decide(
            good, "amd", expect_spec=EXPECT, manifest_path=man)
        check("compliant fixture passes decision", not viol_good and not probs_g)
        # EXACT criterion families: 2 x1.25 rows + 5 C3 rows + 11 C4 rows
        # (every timed cell) + C5 + C6 + O1 + O2 = 22 rows — no criterion
        # family may be absent from the positive decision.
        want = {"C1/C2": 2, "C3": 5, "C4": 11, "C5": 1, "C6": 1,
                "O1": 1, "O2": 1}
        got = {}
        for rr in res_good:
            for p in want:
                if rr["criterion"].startswith(p):
                    got[p] = got.get(p, 0) + 1
                    break
        check("exact criterion families present (2+5+11+1+1+1+1 = 22)",
              got == want and sum(got.values()) == 22)
        check("every C1-C6/O1/O2 status == PASS (all 22 rows)",
              got == want and all(rr["status"] == "PASS" for rr in res_good
                                  if rr["criterion"].startswith(tuple(want))))
        check("statuses are exactly PASS/FAIL/NO_DATA",
              all(rr["status"] in ("PASS", "FAIL", "NO_DATA")
                  for rr in res_good))
        _, viol_bad, _, res_bad = decide(bad, "amd", expect_spec=EXPECT,
                                         manifest_path=man)
        check("negative-decision case flagged (C1/C2 FAIL, data present)",
              any(v.startswith("C1") and "NO_DATA" not in v
                  for v in viol_bad)
              and any(rr["status"] == "FAIL" and rr["criterion"].startswith("C1/C2")
                      for rr in res_bad))
        _, viol_orc, _, _ = decide(orcf, "amd", expect_spec=EXPECT,
                                   manifest_path=man)
        check("oracle-fail case flagged (O1)",
              any(v.startswith("O1") for v in viol_orc))
        _, viol_cfg, _, _ = decide(cfgd, "amd", expect_spec=EXPECT,
                                   manifest_path=man)
        check("config drift flagged (O2)",
              any(v.startswith("O2") for v in viol_cfg))
        _, viol_nocfg, _, _ = decide(nocfg, "amd", expect_spec=EXPECT,
                                     manifest_path=man)
        check("missing config family flagged (O2 insufficient)",
              any(v.startswith("O2") for v in viol_nocfg))
        # fail-closed NO_DATA: a missing metric is a gate violation
        # C3/C4 criterion-row statuses are tested EXPLICITLY (not only via
        # the enforcement problem): the missing cell must surface as a
        # NO_DATA row in the decision, never PASS.
        _, viol_c3, probs_c3, res_c3 = decide(noc3, "amd", expect_spec=EXPECT,
                                              manifest_path=man)
        check("missing C3 time metric => NO_DATA gate violation",
              any("C3" in v and "NO_DATA" in v for v in viol_c3)
              and any(rr["status"] == "NO_DATA"
                      and rr["criterion"].startswith("C3 wild")
                      for rr in res_c3)
              and any(p[0] == "missing-cell" for p in probs_c3))
        _, viol_c4, probs_c4, res_c4 = decide(noc4, "amd", expect_spec=EXPECT,
                                              manifest_path=man)
        check("missing C4 peak-RSS cell => NO_DATA gate violation",
              any("C4" in v and "NO_DATA" in v for v in viol_c4)
              and any(rr["status"] == "NO_DATA"
                      and rr["criterion"].startswith("C4 z1m-warm")
                      for rr in res_c4)
              and any(p[0] == "missing-cell" for p in probs_c4))
        _, viol_w, probs_w, res_w = decide(nowall, "amd", expect_spec=EXPECT,
                                           manifest_path=man)
        check("missing empty wall_ns => invalid (C6 NO_DATA + problem)",
              any("C6" in v and "NO_DATA" in v for v in viol_w)
              and any(rr["status"] == "NO_DATA"
                      and rr["criterion"].startswith("C6") for rr in res_w)
              and any(p[0] == "missing-wall_ns" for p in probs_w))
        # a SINGLE missing wall_ns already makes C6 NO_DATA (not a reduced
        # 49-sample median)
        _, viol_w1, probs_w1, res_w1 = decide(nowall1, "amd",
                                              expect_spec=EXPECT,
                                              manifest_path=man)
        check("one missing wall_ns => C6 NO_DATA (no partial median)",
              any("C6" in v and "NO_DATA" in v for v in viol_w1)
              and any(rr["status"] == "NO_DATA"
                      and rr["criterion"].startswith("C6") for rr in res_w1)
              and any(p[0] == "missing-wall_ns" for p in probs_w1))
        # a single invalid (zero) ns/op metric cell: rep_means would drop it
        # and the paired ratio would silently shrink — must be C1/C2 NO_DATA
        _, viol_zn, _, res_zn = decide(zns, "amd", expect_spec=EXPECT,
                                       manifest_path=man)
        check("zero ns/op metric cell => C1/C2 NO_DATA (fail-closed)",
              any(v.startswith("C1/C2 realloc-x1p25-1mib-copied ")
                  and "NO_DATA" in v for v in viol_zn)
              and any(rr["status"] == "NO_DATA"
                      and rr["criterion"].startswith(
                          "C1/C2 realloc-x1p25-1mib-copied ")
                      for rr in res_zn)
              and not any(v.startswith("C1/C2 realloc-x1p25-1mib-copied-warm")
                          for v in viol_zn))
        # a single zero ru_maxrss in one rep of z1m-warm: C4 must be NO_DATA
        # (the invalid rep may never be filtered to a partial ratio)
        _, viol_zr, probs_zr, res_zr = decide(zru, "amd", expect_spec=EXPECT,
                                              manifest_path=man)
        check("zero ru_maxrss rep => C4 z1m-warm NO_DATA + flagged",
              any(p[0] == "ru-maxrss-nonpositive" for p in probs_zr)
              and any(rr["status"] == "NO_DATA"
                      and rr["criterion"].startswith("C4 z1m-warm")
                      for rr in res_zr))
        _, viol_p0, probs_p0, res_p0 = decide(peak0, "amd", expect_spec=EXPECT,
                                              manifest_path=man)
        check("all-zero g1 peak_rss cell invalid despite positive ru_maxrss",
              any(p[0] == "g1-peak-rss-nonpositive" for p in probs_p0)
              and any("C4" in v and "NO_DATA" in v for v in viol_p0)
              and any(rr["status"] == "NO_DATA"
                      and rr["criterion"].startswith("C4 wild")
                      for rr in res_p0)
              and not any(rr["status"] == "PASS"
                          and rr["criterion"].startswith("C4 wild")
                          for rr in res_p0))
        # record/JSON thp drift: the record claims 1 but the child JSON
        # says thp_res=0 — O2 must compare the duplicated fields.
        rep_jd, viol_jd, _, _ = decide(jdrift, "amd", expect_spec=EXPECT,
                                       manifest_path=man)
        check("config record/JSON thp drift flagged (O2)",
              any(v.startswith("O2") for v in viol_jd)
              and "record/JSON drift" in rep_jd)
        # missing/null Sefer stats on a sefer arm is a schema error
        probs_ns = run(fixture(null_sefer=True))
        check("null sefer_stats on sefer arm rejected",
              any(p[0] == "stdout-schema" and "sefer_stats" in str(p)
                  for p in probs_ns))
        # config stdout with ONLY RESULT lines (no JSON line) must fail
        result_only = [json.loads(l) for l in fixture().splitlines()]
        csrc2 = next(r for r in result_only if r["family"] == "config")
        csrc2["child_stdout"] = "RESULT pool_req=4\nRESULT pool_res=16384\n"
        check("config stdout without JSON line rejected",
              any(p[0] == "stdout-schema" and "exactly one JSON line" in str(p)
                  for p in run("\n".join(dumps(r) for r in result_only)
                               + "\n")))
        # the COMPLIANT fixture carries sefer_stats JSON null exactly on the
        # mi arm — that must be ACCEPTED (no stdout-schema problem names it)
        check("mi-arm null sefer_stats accepted",
              not any(p[0] == "stdout-schema" and "sefer_stats" in str(p)
                      for p in probs_ok))
        # ── THP evidence (thp_req_applies) positive/negative fixtures ──
        # positive: the compliant fixture IS the new schema (strict bool
        # applies false on g1/p313/empty, true + equal ints on config).
        check("new-schema compliant fixture: zero thp-evidence problems",
              not any(p[0] == "thp-evidence" for p in probs_ok))
        check("non-bool thp_req_applies rejected",
              any(p[0] == "thp-evidence" and "strict bool" in str(p)
                  for p in run(fixture(bad_applies=True))))
        check("g1 thp_req_applies=true rejected",
              any(p[0] == "thp-evidence" and "must be false" in str(p)
                  for p in run(fixture(g1_applies_true=True))))
        probs_caf = run(fixture(config_applies_false=True))
        check("config thp_req_applies=false rejected (enforcement)",
              any(p[0] == "thp-evidence" and "must be true" in str(p)
                  for p in probs_caf))
        _, viol_caf, _, _ = decide(write_fix(fixture(config_applies_false=True)),
                                   "amd", expect_spec=EXPECT,
                                   manifest_path=man)
        check("config thp_req_applies=false flagged (O2)",
              any(v.startswith("O2") for v in viol_caf))
        # legacy record (field absent): g1/p313/empty accepted with the old
        # schema; legacy config accepted with numeric req==res. The config
        # CHILD stdout is made legacy too — the thp_req_applies flag is
        # removed from its JSON line — so the outer record flag and the
        # child JSON flag describe the SAME (legacy) schema; a stripped
        # outer flag over a new-schema child stdout is separately proven
        # to be O2 schema drift ("legacy outer with new-schema child").
        legacy_rows = []
        for l in fixture().splitlines():
            r = json.loads(l)
            r.pop("thp_req_applies", None)  # legacy: field absent
            if r.get("family") == "config":
                lines_ = [x for x in (r.get("child_stdout") or "").splitlines()
                          if x.strip()]
                for i, x in enumerate(lines_):
                    xs = x.strip()
                    if xs.startswith("{"):
                        cj = json.loads(xs)
                        cj.pop("thp_req_applies", None)  # legacy: child too
                        lines_[i] = json.dumps(cj)
                r["child_stdout"] = "\n".join(lines_)
            legacy_rows.append(dumps(r))
        check("legacy records (field absent) accepted under prior schema",
              not any(p[0] == "thp-evidence"
                      for p in run("\n".join(legacy_rows) + "\n")))
        # legacy config with UNequal req/res must fail closed.
        legacy_bad = []
        for l in legacy_rows:
            r = json.loads(l)
            if r.get("family") == "config" and r.get("arm") == "lever":
                r["thp_res"] = 0
            legacy_bad.append(dumps(r))
        check("legacy config req != res rejected",
              any(p[0] == "thp-evidence" and "!=" in str(p)
                  for p in run("\n".join(legacy_bad) + "\n")))
        # a non-config record that wrongly carries THP req/res with applies
        # false must be rejected (applies false => req/res both null).
        thp_on_g1 = [json.loads(l) for l in fixture().splitlines()]
        for r in thp_on_g1:
            if r.get("family") == "g1" and r.get("arm") == "base":
                r["thp_req"] = 1
                r["thp_res"] = 1
                break
        check("g1 thp_req/thp_res with applies=false rejected",
              any(p[0] == "thp-evidence" and "null" in str(p)
                  for p in run("\n".join(dumps(r) for r in thp_on_g1)
                               + "\n")))
        # new-schema nonconfig wrappers MUST carry explicit outer
        # thp_req/thp_res JSON null alongside applies false — a record whose
        # req/res are ABSENT (MISSING_FIELD sentinel) fails closed, while
        # the compliant false/null/null wrapper passes through the FULL
        # reducer (parse + enforce + no thp-evidence problems).
        absent_req = []
        for l in fixture().splitlines():
            r = json.loads(l)
            if r.get("family") == "g1" and r.get("arm") == "base" \
                    and r.get("thp_req_applies") is False:
                del r["thp_req"]
                del r["thp_res"]
            absent_req.append(dumps(r))
        check("nonconfig applies=false with ABSENT req/res rejected",
              any(p[0] == "thp-evidence" and "PRESENT JSON null" in str(p)
                  for p in run("\n".join(absent_req) + "\n")))
        check("new-schema false/null/null wrapper accepted end-to-end",
              all("thp_req" in r and "thp_res" in r
                  and r["thp_req"] is None and r["thp_res"] is None
                  and r["thp_req_applies"] is False
                  for r in (json.loads(l)
                            for l in fixture().splitlines()
                            if json.loads(l).get("family") != "config"
                            and json.loads(l).get("family") != "empty"))
              and not any(p[0] == "thp-evidence" for p in probs_ok))
        # ── zero-trust: field PRESENCE vs JSON null are distinct ──
        # 1. an explicitly PRESENT null thp_req_applies is NOT legacy: it
        #    must fail strict-bool validation.
        check("present-null thp_req_applies rejected (strict bool)",
              any(p[0] == "thp-evidence" and "strict bool" in str(p)
                  for p in run(fixture(null_applies=True))))
        # 2. field ABSENT (the sentinel, not null) is still accepted as
        #    legacy — already proven by "legacy records (field absent)
        #    accepted under prior schema" above, re-asserted here against
        #    the null fixture for contrast.
        check("field absence (not null) accepted as legacy",
              not any(p[0] == "thp-evidence" for p in probs_ok)
              and "thp_req_applies" not in json.loads(legacy_rows[0]))
        # explicit new-schema presence on a fresh fixture: the g1/base
        # record must still carry a strict-bool thp_req_applies (absence
        # above applies ONLY to the stripped legacy_rows).
        fresh_g1 = next(json.loads(l) for l in fixture().splitlines()
                        if json.loads(l).get("family") == "g1"
                        and json.loads(l).get("arm") == "base")
        check("fresh fixture g1/base carries thp_req_applies",
              fresh_g1.get("thp_req_applies") is False)
        # 3. config flag false AND null are both rejected (false existing
        #    check above; null here — enforcement + O2).
        probs_cnull = run(fixture(config_applies_null=True))
        check("config thp_req_applies=null rejected (strict bool)",
              any(p[0] == "thp-evidence" and "strict bool" in str(p)
                  for p in probs_cnull))
        _, viol_cnull, _, _ = decide(write_fix(fixture(config_applies_null=True)),
                                     "amd", expect_spec=EXPECT,
                                     manifest_path=man)
        check("config thp_req_applies=null flagged (O2)",
              any(v.startswith("O2") for v in viol_cnull))
        # 3b. record/JSON schema-drift controls (O2 flag agreement): the
        #     OUTER record flag and the CHILD stdout flag must describe the
        #     SAME schema — outer true requires the child flag strictly
        #     present-and-true; a legacy outer record requires a legacy
        #     child (flag absent). Drift is flagged, never accepted.
        _, viol_cna, _, _ = decide(
            write_fix(fixture(config_child_flag_absent=True)), "amd",
            expect_spec=EXPECT, manifest_path=man)
        check("outer true with LEGACY child (flag absent) flagged (O2 drift)",
              any(v.startswith("O2") for v in viol_cna))
        probs_csn = run(fixture(config_child_flag_null=True))
        check("config child PRESENT-null thp_req_applies rejected (strict bool)",
              any(p[0] == "stdout-schema" and "thp_req_applies" in str(p)
                  for p in probs_csn))
        _, viol_csn, _, _ = decide(
            write_fix(fixture(config_child_flag_null=True)), "amd",
            expect_spec=EXPECT, manifest_path=man)
        check("config child present-null flag flagged (O2)",
              any(v.startswith("O2") for v in viol_csn))
        probs_csf = run(fixture(config_child_flag_false=True))
        check("config child flag=false rejected (outer true, must be true)",
              any(p[0] == "stdout-schema" and "must be true" in str(p)
                  for p in probs_csf))
        # absent-vs-present mismatch the OTHER way: a LEGACY outer config
        # record (field absent) over a NEW-schema child stdout (flag true)
        # is the same drift mirrored — flagged by O2, never accepted.
        legacy_outer_new_child = []
        for l in fixture().splitlines():
            r = json.loads(l)
            if r.get("family") == "config":
                r.pop("thp_req_applies", None)  # legacy outer record
                legacy_outer_new_child.append(dumps(r))
            else:
                legacy_outer_new_child.append(l)
        _, viol_lonc, _, _ = decide(
            write_fix("\n".join(legacy_outer_new_child) + "\n"), "amd",
            expect_spec=EXPECT, manifest_path=man)
        check("legacy outer with new-schema child flagged (O2 drift)",
              any(v.startswith("O2") for v in viol_lonc))
        # 4. new-schema g1 stdout: flag false + PRESENT null thp_req/thp_res
        #    accepted; flag false + numeric req/res rejected (fail-closed).
        probs_gnew = run(fixture(g1_stdout_new=True))
        check("new g1 stdout (flag false + null req/res) accepted",
              not any(p[0] in ("stdout-schema", "thp-evidence")
                      for p in probs_gnew))
        check("new g1 stdout (flag false + numeric req/res) rejected",
              any(p[0] == "stdout-schema" and "thp_req" in str(p)
                  for p in run(fixture(g1_stdout_thp_numeric=True))))
        # 5. explicit JSON null thp_req_applies on p313/empty stdout is
        #    rejected: presence requires the STRICT bool false (never null)
        #    — the g1-branch strict rule covers all three families.
        for nfam in ("p313", "empty"):
            nrec = next(json.loads(l) for l in fixture().splitlines()
                        if json.loads(l).get("family") == nfam)
            nout = json.loads(nrec["child_stdout"])
            nout["thp_req_applies"] = None
            try:
                validate_stdout(nfam, json.dumps(nout))
                nnull_ok = False
            except ValueError:
                nnull_ok = True
            check(f"{nfam} stdout explicit-null thp_req_applies rejected",
                  nnull_ok)
        # 6. common strict block for g1/p313/empty: a PRESENT flag false
        #    requires thp_req/thp_res BOTH PRESENT JSON null — positive
        #    (false + null/null accepted) and negative (one field missing,
        #    or one field numeric, rejected) fixtures for p313/empty.
        for nfam in ("p313", "empty"):
            nrec = next(json.loads(l) for l in fixture().splitlines()
                        if json.loads(l).get("family") == nfam)
            nout = json.loads(nrec["child_stdout"])
            nout["thp_req_applies"] = False
            nout["thp_req"] = None
            nout["thp_res"] = None
            try:
                validate_stdout(nfam, json.dumps(nout))
                pos_ok = True
            except ValueError:
                pos_ok = False
            check(f"{nfam} stdout present false + null req/res accepted",
                  pos_ok)
            for bad_mode in ("missing", "numeric"):
                bout = json.loads(json.dumps(nout))
                if bad_mode == "missing":
                    del bout["thp_res"]
                else:
                    bout["thp_res"] = 0
                try:
                    validate_stdout(nfam, json.dumps(bout))
                    neg_ok = False
                except ValueError:
                    neg_ok = True
                check(f"{nfam} stdout false + {bad_mode} thp_res rejected",
                      neg_ok)
        # a hash required by --expect but absent from the manifest: error
        probs_hm = run(fixture(), manifest={"judge_base": SHA_B,
                                            "empty_mi": SHA_M})
        check("lever hash missing from manifest => hash-not-in-manifest",
              any(p[0] == "hash-not-in-manifest" for p in probs_hm))
        # --gate / --report-only WITHOUT --bin-manifest must be a HARD
        # argument error (exit 2): a missing manifest can never silently
        # skip the E4 hash check in a gated run.
        _argv0 = sys.argv
        try:
            for flag in ("--gate", "--report-only", "--check"):
                sys.argv = ["p319_reducer.py", "--raw", "x", "--vendor",
                            "amd", flag]
                try:
                    code = main()
                except SystemExit as e:
                    code = e.code
                check(f"{flag} without --bin-manifest is a hard argument "
                      f"error (exit 2)", code == 2)
            # full modes: the manifest PATH must EXIST — decide() would
            # otherwise fall back to an empty manifest and skip the E4
            # basename validation.
            sys.argv = ["p319_reducer.py", "--raw", "x", "--vendor", "amd",
                        "--gate", "--bin-manifest",
                        man + ".definitely-missing"]
            try:
                code = main()
            except SystemExit as e:
                code = e.code
            check("gate with ABSENT --bin-manifest path is a hard argument "
                  "error (exit 2)", code == 2)
            # full modes: --expect must be NONEMPTY and cover the family
            # hashes — an empty/absent map silently skips the hash check.
            for expect_spec in ("", "   "):
                sys.argv = ["p319_reducer.py", "--raw", "x", "--vendor",
                            "amd", "--gate", "--bin-manifest", man,
                            "--expect", expect_spec]
                try:
                    code = main()
                except SystemExit as e:
                    code = e.code
                check(f"gate with EMPTY --expect {expect_spec!r} is a hard "
                      f"argument error (exit 2)", code == 2)
        finally:
            sys.argv = _argv0
        # a nonempty --expect that does NOT cover every record: enforcement
        # must flag the missing mappings instead of silently skipping them.
        probs_partial = run(fixture(), expect=f"base={SHA_B}")
        check("partial --expect flagged as missing-expect-hash",
              any(p[0] == "missing-expect-hash" for p in probs_partial))
        rep1, _, _, _ = decide(good, "amd", expect_spec=EXPECT,
                               manifest_path=man)
        rep2, _, _, _ = decide(good, "amd", expect_spec=EXPECT,
                               manifest_path=man)
        check("report regeneration byte-identical", rep1 == rep2)
    finally:
        for p in (good, bad, orcf, cfgd, nocfg, man, man_short, peak0, noc3,
                  noc4, nowall, nowall1, zns, zru, jdrift, nsef):
            os.unlink(p)

    failed = [n for n, ok in checks if not ok]
    for n in failed:
        print("SELFTEST FAIL:", n, file=sys.stderr)
    print(f"selftest: {len(checks) - len(failed)}/{len(checks)} checks passed")
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw")
    ap.add_argument("--vendor", choices=("amd", "intel", "auto"), default=None)
    ap.add_argument("--machine", help="machine.txt for --vendor auto "
                                      "(model-name host classification, "
                                      "case-insensitive)")
    ap.add_argument("--bin-manifest")
    ap.add_argument("--expect", help="arm[:family]=sha256 comma list; "
                                     "resolution order arm:family -> mi-empty "
                                     "(empty-family mi) -> plain arm")
    ap.add_argument("--report")
    ap.add_argument("--check", action="store_true",
                    help="regenerate and require byte-identity with the "
                         "EXISTING --report file; reads the old bytes BEFORE "
                         "any write and never overwrites")
    ap.add_argument("--report-only", action="store_true",
                    help="write the report and ALWAYS exit 0 (violations are "
                         "listed inside the report; gate separately)")
    ap.add_argument("--gate", action="store_true",
                    help="fail (exit 1) on any criterion violation, "
                         "enforcement problem or missing mandatory data")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.raw or not args.vendor:
        ap.error("--raw and --vendor are required (or use --selftest)")
    if (args.gate or args.report_only or args.check) \
            and not args.bin_manifest:
        ap.error("--gate/--report-only/--check REQUIRE --bin-manifest: "
                 "without the binary manifest the E4 hash evidence is "
                 "missing (NO_DATA) and the gate must fail - it is never "
                 "silently skipped")
    if (args.gate or args.report_only or args.check) \
            and args.bin_manifest \
            and not os.path.exists(args.bin_manifest):
        ap.error(f"--bin-manifest file not found: {args.bin_manifest} - a "
                 "full-mode run must verify hashes against the REAL "
                 "manifest, not fall back to an empty one")
    if (args.gate or args.report_only or args.check) \
            and not (args.expect or "").strip():
        ap.error("--gate/--report-only/--check REQUIRE a NONEMPTY --expect "
                 "family-hash list: without declared hashes the E4 binary "
                 "identity check silently skips and can false-pass")
    report, violations, problems, _results = decide(
        args.raw, args.vendor, machine_path=args.machine,
        manifest_path=args.bin_manifest, expect_spec=args.expect)

    def gate_fail():
        print("GATE FAIL: acceptance violated, enforcement problems or "
              "missing evidence; see the uploaded report artifact",
              file=sys.stderr)
        return 1

    if args.check:
        # Read the EXISTING bytes BEFORE anything is written; --check never
        # writes the report.
        if not args.report or not os.path.exists(args.report):
            print("CHECK FAIL: existing report not found at",
                  args.report, file=sys.stderr)
            return 1
        with open(args.report, "rb") as f:
            want = f.read()
        if report.encode() != want:
            print("CHECK FAIL: regenerated report differs from", args.report,
                  file=sys.stderr)
            return 1
        print("check ok: report byte-identical")
        return 0
    out = args.report or "p319_report.generated.md"
    with open(out, "w", encoding="utf-8", newline="") as f:
        f.write(report)
    for p in problems:
        print("enforcement:", p, file=sys.stderr)
    for v in violations:
        print("VIOLATION:", v, file=sys.stderr)
    print(f"decision: {'FAIL' if violations or problems else 'PASS'} "
          f"({len(violations)} violations, {len(problems)} enforcement "
          f"problems); report written to {out}")
    if args.report_only:
        return 0  # upload-then-gate workflow: never mask, gate separately
    if args.gate:
        return gate_fail() if (violations or problems) else 0
    return 1 if violations or problems else 0


if __name__ == "__main__":
    sys.exit(main())
