#!/usr/bin/env python3
"""P421 small-G1 phase-diagnostic slot: fail-closed validator/reducer.

Subcommands:
  validate FILE...          validate one transformed p421 record (exactly one
                            JSON object whose FIRST key is "rep"; capture mode
                            inferred from the FILENAME: `rec_clean_*` vs
                            `rec_diag_*`, or forced with --capture=clean|diag).
  validate-diag FILE...     shorthand: force capture=diag (phase_deltas checks).
  reduce-clean DIR          pair the raw clean rows by filename; exactly 20
                            paired sefer/mi reps per scenario, matching
                            checksums inside each pair, same host (one dir =
                            one job = one host; nothing is pooled).
  reduce-diag DIR           reduce the diagnostic series; the first-arm
                            rotation is read from an explicit metadata file
                            (DIR/diag_order.txt, written by the slot) when it
                            exists, otherwise from the FILENAME rep parity
                            (rep 1 -> sefer leads, rep 2 -> mi leads). It is
                            NEVER read from injected record fields.
  validate-legacy TREE...   ingestion check over REAL legacy record trees
                            (docs/perf/p380/results, docs/perf/p410/results).

Design notes (match docs/perf/p418/p418_slot.yml):
  - Capture follows the P415-proven pattern: the judge record itself is kept
    byte-identical EXCEPT that the slot injects `"rep":N,` as the FIRST key
    (`sed "s/^{/{\"rep\":$rep,/"`). No other field is injected: `label`,
    `capture` and `order` are NOT injected. The judge RESULT JSON contains no
    `rep` key of its own (verified in `examples/g1_wild_judge/enabled.rs`
    println! format string), so the transformed record never carries a
    duplicate `rep` key; the validator below FAILS on any duplicate key
    rather than relying on last-wins behavior.
  - `phase_deltas` is emitted ONLY by the diagnostic build (built with
    `WJ_PHASE_DIAG` present at build time; `PHASE_DIAG =
    option_env!("WJ_PHASE_DIAG").is_some()` in
    `examples/g1_wild_judge/phase_diag.rs`). A clean record must NOT contain
    the key at all; a diagnostic record must.
  - Phase-boundary labels per scenario are exactly what the judge source
    marks (`phase_diag.rs` / `scenarios.rs` / `enabled.rs`):
      grow64:  post_last_allocation, post_last_free, window_end
      growmix: fill_complete, free_complete, window_end
      regrow:  initial_fill, partial_free, second_fill, final_free,
               window_end
      wild/phase: the absent fill/release entries (deltas null with the
               exact phase_diag.rs reason strings) FIRST, then the
               mixed_ops_{from}_{to} marks actually emitted at scale
               (scale 1 -> nine marks mixed_ops_0_100000 ..
               mixed_ops_800000_900000; scale 2 -> nineteen up to
               mixed_ops_1800000_1900000; P421 runs scale 1), then
               final_free_all, window_end — all enforced as an EXACT,
               ordered sequence (no prefix matching, no extras).
    The FIRST interval of a run is `baseline -> first boundary` (the
    baseline snapshot is taken in `begin` immediately before the timer).
  - IMPORTANT: the phase deltas are cumulative PROCESS-counter deltas
    (getrusage(RUSAGE_SELF) boundary-to-boundary). They are NOT the clean
    paired `ns_per_op` metric. In grow64 the `post_last_free` interval
    includes the existing /proc/self/smaps sampler work, while P324
    `ns_per_op` EXCLUDES sampler time from the timed window — the two
    quantities are never compared as if identical.

Fail-closed: every check exits nonzero on any deviation; nothing is
fabricated. Legacy trees use a DIFFERENT schema (no `phase_deltas`, and a
mid-record `rep` key from the legacy driver); this tool validates only the
fields those records actually carry and explicitly does NOT claim that any
legacy record contains phase deltas.
"""

import gzip
import io
import json
import os
import sys

SMALL_SCENARIOS = ("grow64", "growmix", "regrow", "wild", "phase")
ARMS = ("sefer", "mi")
COUNTER_KEYS = ("minflt", "majflt", "utime_us", "stime_us")

# Exact phase-boundary label SEQUENCES the judge source emits per scenario
# (verified against examples/g1_wild_judge/phase_diag.rs, scenarios.rs and
# enabled.rs). For wild/phase the sequence is scale-dependent and is built
# by expected_labels() below: the absent fill/release entries (deltas null
# with the EXACT reason strings from phase_diag.rs `absent_json` calls),
# then the mixed_ops_{from}_{to} marks actually emitted by the 100k cadence
# (`for i in 0..ops` marks at i=100000..ops-100000: scale 1 (1,000,000 ops)
# -> NINE marks mixed_ops_0_100000 .. mixed_ops_800000_900000; scale 2
# (2,000,000 ops) -> nineteen marks up to mixed_ops_1800000_1900000;
# P421 always runs scale 1), then final_free_all and window_end.
FIXED_LABELS = {
    "grow64": ("post_last_allocation", "post_last_free", "window_end"),
    "growmix": ("fill_complete", "free_complete", "window_end"),
    "regrow": ("initial_fill", "partial_free", "second_fill", "final_free",
               "window_end"),
}

# Exact absent-interval entries for wild/phase (label + the exact `reason`
# string phase_diag.rs emits; the entries carry null start/end/deltas and
# come FIRST, before the measured marks, and never advance the boundary
# chain).
ABSENT_ENTRIES = (
    ("fill",
     "mixed operation stream: allocations, frees, reallocs and bursts are "
     "interleaved; no contiguous fill phase exists to bound an interval"),
    ("release",
     "mixed operation stream: frees are interleaved with allocations; no "
     "contiguous release phase exists to bound an interval"),
)


def expected_labels(scenario, scale):
    """Source-exact label sequence for (scenario, scale); fails closed on
    any unknown scenario or non-integral scale."""
    if scenario in FIXED_LABELS:
        return FIXED_LABELS[scenario]
    if scenario not in ("wild", "phase"):
        fail(f"unknown scenario {scenario!r}")
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) \
            or float(scale) != int(scale) or int(scale) < 1:
        fail(f"scale {scale!r} is not a positive integer (wild/phase "
             f"label sequence is scale-dependent)")
    ops = 1_000_000 * int(scale)
    mixed = tuple(f"mixed_ops_{i - 100_000}_{i}"
                  for i in range(100_000, ops, 100_000))
    if not mixed:
        fail(f"scale {scale!r} produces no mixed_ops cadence marks")
    return tuple(lbl for lbl, _ in ABSENT_ENTRIES) + mixed \
        + ("final_free_all", "window_end")


def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def open_text(path):
    if path.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def load_first_object(path):
    """Parse the exactly-one JSON object line from a transformed record.

    Duplicate-key safe: parsed with object_pairs_hook so a duplicate key
    (e.g. two "rep" keys) FAILS here instead of silently last-winning.
    Returns (line_number, dict, ordered_keys)."""
    objs = []
    with open_text(path) as fh:
        for ln, line in enumerate(fh, 1):
            s = line.strip()
            if not s.startswith("{"):
                continue

            def pairs_hook(pairs):
                keys = [k for k, _ in pairs]
                dupes = sorted({k for k in keys if keys.count(k) > 1})
                if dupes:
                    fail(f"{path}:{ln}: duplicate JSON keys {dupes} "
                         f"(last-wins reliance is not allowed)")
                return dict(pairs)

            try:
                d = json.loads(s, object_pairs_hook=pairs_hook)
            except SystemExit:
                raise
            except ValueError as e:
                fail(f"{path}:{ln}: unparseable JSON object: {e}")
            if not isinstance(d, dict):
                fail(f"{path}:{ln}: JSON line is not an object")
            objs.append((ln, s, d))
    if len(objs) != 1:
        fail(f"{path}: expected exactly one JSON object, found {len(objs)}")
    ln, raw, d = objs[0]
    keys = [k for k in json.loads(raw, object_pairs_hook=lambda p: [k for k, _ in p])]
    if not keys or keys[0] != "rep":
        fail(f"{path}: the first JSON key must be the injected 'rep' "
             f"(P415 rep-first pattern), got {keys[:1]!r}")
    return d, keys


def num(d, key, path):
    v = d.get(key)
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        fail(f"{path}: field {key!r} missing or not numeric (got {v!r})")
    return v


def validate_phases(path, d):
    """Schema checks on the diagnostic phase_deltas wrapper (source-exact:
    the label sequence must equal EXACTLY what the judge emits for this
    scenario and scale, in order — no prefix matching, no extras)."""
    pd = d.get("phase_deltas")
    if not isinstance(pd, dict) or pd.get("scenario") != d["scenario"]:
        fail(f"{path}: phase_deltas missing or scenario mismatch")
    phases = pd.get("phases")
    if not isinstance(phases, list) or not phases:
        fail(f"{path}: phase_deltas.phases missing or empty")
    scen = d["scenario"]
    scale = num(d, "scale", path)
    # P421 runs scale 1 ONLY; enforce it fail-closed on every diag record.
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) \
            or float(scale) != int(scale) or int(scale) != 1:
        fail(f"{path}: scale {scale!r} != 1; this slot runs P421 scale 1 only")
    want = expected_labels(scen, scale)
    labels = []
    for ph in phases:
        if not isinstance(ph, dict) or not isinstance(ph.get("label"), str) or not ph["label"]:
            fail(f"{path}: phase entry without a string label")
        labels.append(ph["label"])
        dl = ph.get("deltas")
        if dl is None:
            if not isinstance(ph.get("reason"), str) or not ph["reason"]:
                fail(f"{path}: phase {ph['label']!r}: deltas null without reason")
            for k in ("start", "end"):
                if ph.get(k) is not None:
                    fail(f"{path}: absent phase {ph['label']!r}: {k} must be null")
            continue
        for k in COUNTER_KEYS:
            v = dl.get(k)
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                fail(f"{path}: phase {ph['label']!r} delta {k!r} not numeric")
    # Exact source sequence, in order.
    if labels != list(want):
        fail(f"{path}: phase label sequence for {scen!r} does not match the "
             f"judge source\n  expected: {list(want)}\n  got:      {labels}")
    # wild/phase: the first two entries must be EXACTLY the absent
    # fill/release entries, in order, with the exact source reason strings.
    if scen in ("wild", "phase"):
        for idx, (lbl, reason) in enumerate(ABSENT_ENTRIES):
            ph = phases[idx]
            if ph["label"] != lbl or ph["reason"] != reason:
                fail(f"{path}: absent entry #{idx} must be {lbl!r} with the "
                     f"exact phase_diag.rs reason, got {ph['label']!r} "
                     f"reason {ph.get('reason')!r}")
            if ph.get("deltas") is not None:
                fail(f"{path}: absent entry {lbl!r} must carry null deltas")
    return phases


def infer_capture(path, forced):
    if forced:
        return forced
    base = os.path.basename(path)
    is_clean = base.startswith("rec_clean_") or "_clean_" in base
    is_diag = base.startswith("rec_diag_") or "_diag_" in base
    if is_clean == is_diag:
        fail(f"{path}: cannot infer capture mode from filename "
             f"(expected rec_clean_* or rec_diag_*); pass --capture=clean|diag")
    return "clean" if is_clean else "diag"


def validate_record(path, forced_capture=None):
    """Validate ONE transformed p421 record: exactly one JSON object, first
    key is the injected 'rep', no duplicate keys, arm/scenario valid,
    positive peak_rss, numeric ops/ns_per_op. Capture mode is inferred from
    the filename (or forced); `capture`/`label`/`order` are NOT expected in
    the record (the slot injects only `rep`).
    Clean records must NOT carry phase_deltas (the clean build cannot emit
    it — WJ_PHASE_DIAG is absent at build time); diagnostic records must."""
    capture = infer_capture(path, forced_capture)
    d, _ = load_first_object(path)
    rep = d.get("rep")
    if isinstance(rep, bool) or not isinstance(rep, (int, str)) or rep == "":
        fail(f"{path}: injected field 'rep' missing or not scalar")
    for key in ("arm", "scenario"):
        if not isinstance(d.get(key), str) or not d.get(key):
            fail(f"{path}: missing/empty judge field {key!r}")
    if d["arm"] not in ARMS:
        fail(f"{path}: arm {d['arm']!r} not in {ARMS}")
    # `validate` accepts any actual judge JSON object (the P410 fixture's
    # realloc_* records must pass the pipeline check too); membership in the
    # small-five is enforced by the reduce-* subcommands, which only ever see
    # this slot's own records.
    if num(d, "peak_rss", path) <= 0:
        fail(f"{path}: peak_rss not positive")
    for key in ("ns_per_op", "ops"):
        num(d, key, path)
    if capture == "clean":
        if "phase_deltas" in d:
            fail(f"{path}: clean record carries phase_deltas; the clean build "
                 f"(no WJ_PHASE_DIAG at build time) cannot emit it")
        mode = "clean"
    else:
        validate_phases(path, d)
        if d["scenario"] == "grow64" and d["arm"] == "sefer":
            flat = [ph["deltas"][k] for ph in d["phase_deltas"]["phases"]
                    if isinstance(ph.get("deltas"), dict)
                    for k in COUNTER_KEYS if k in ph["deltas"]]
            if not any(isinstance(v, (int, float)) and v > 0 for v in flat):
                fail(f"{path}: grow64 sefer diagnostic record has no positive "
                     f"meaningful counter ({'+'.join(COUNTER_KEYS)})")
        mode = "diag"
    print(f"OK: {path} ({mode}, {d['scenario']}/{d['arm']} rep={d['rep']})")
    return d


def validate_cmd(files, forced=None):
    for f in files:
        if f.startswith("--capture="):
            forced = f.split("=", 1)[1]
            if forced not in ("clean", "diag"):
                fail(f"--capture must be clean or diag, got {forced!r}")
            continue
        validate_record(f, forced)


def validate_named_record(path, capture):
    """validate_record + canonical-filename/content consistency; returns
    (d, scenario, arm, rep)."""
    d = validate_record(path, forced_capture=capture)
    scen = d["scenario"]
    if scen not in SMALL_SCENARIOS:
        fail(f"{path}: scenario {scen!r} not in {SMALL_SCENARIOS}")
    arm = d["arm"]
    rep = rep_i(d)
    parts = os.path.basename(path)[:-len(".json")].split("_")
    if len(parts) != 5 or parts[0] != "rec" or parts[1] != capture \
            or parts[2] != scen or parts[3] != arm \
            or not parts[4].startswith("rep") or not parts[4][3:].isdigit() \
            or int(parts[4][3:]) != rep:
        fail(f"{path}: filename does not match record content "
             f"(expected rec_{capture}_{scen}_{arm}_rep{rep}.json)")
    return d, scen, arm, rep


def reduce_clean(outdir):
    """Pair raw clean rows by filename: rec_clean_<scenario>_<arm>_rep<N>.json.
    Fail closed: exactly 40 records, ONE scenario (one dir = one job = one
    host, nothing pooled), exactly reps 1..20 each with one sefer + one mi,
    no duplicate (rep, arm) overwrite, filename matching content, equal
    checksum inside each pair (same workload on both arms)."""
    scen_of_dir = None
    cells = {}
    n = 0
    for name in sorted(os.listdir(outdir)):
        if not (name.startswith("rec_clean_") and name.endswith(".json")):
            continue
        path = os.path.join(outdir, name)
        _d, scen, arm, rep = validate_named_record(path, "clean")
        if scen_of_dir is None:
            scen_of_dir = scen
        elif scen != scen_of_dir:
            fail(f"{path}: scenario {scen!r} in a directory that already "
                 f"holds scenario {scen_of_dir!r} (one dir = one job = one "
                 f"scenario; nothing is pooled)")
        cell = cells.setdefault(rep, {})
        if arm in cell:
            fail(f"{scen} rep {rep}: duplicate {arm} record would overwrite "
                 f"{cell[arm]!r} — fail closed")
        cell[arm] = name
        n += 1
    if n == 0:
        fail(f"reduce-clean: no rec_clean_*.json records in {outdir}")
    if n > 40:
        fail(f"reduce-clean: {n} clean records in {outdir}; a single-job "
             f"directory must hold EXACTLY 40 (20 pairs)")
    if n != 40:
        fail(f"reduce-clean: expected exactly 40 clean records, got {n}")
    scen = scen_of_dir
    if sorted(cells) != list(range(1, 21)):
        fail(f"{scen}: expected exactly reps 1..20, got {sorted(cells)}")
    ratios = []
    rec = lambda nm: load_first_object(os.path.join(outdir, nm))[0]
    for rep in range(1, 21):
        cell = cells[rep]
        if set(cell) != set(ARMS):
            fail(f"{scen} rep {rep}: arms {sorted(cell)} != {sorted(ARMS)}")
        d_sef, d_mi = rec(cell["sefer"]), rec(cell["mi"])
        if d_sef.get("checksum") != d_mi.get("checksum"):
            fail(f"{scen} rep {rep}: checksum mismatch inside the pair "
                 f"(sefer {d_sef.get('checksum')!r} vs mi {d_mi.get('checksum')!r})")
        ratios.append(d_sef["ns_per_op"] / d_mi["ns_per_op"])
    ratios.sort()
    median = ratios[len(ratios) // 2]
    print(f"clean {scen}: n=20 median sefer/mi ns_per_op ratio = "
          f"{median:.4f} (same host, unpooled)")
    return {scen: median}


def rep_i(d):
    r = d["rep"]
    try:
        return int(r)
    except (TypeError, ValueError):
        fail(f"rep {r!r} is not an integer")


def reduce_diag(outdir):
    """Diagnostic records: rec_diag_<scenario>_<arm>_rep<N>.json. Fail
    closed: exactly 4 records for ONE scenario (2 reps x 2 arms), no
    duplicate (rep, arm), filename matching content. The deterministic
    first-arm rotation is read from DIR/diag_order.txt (lines
    '<rep> <leader-arm>', written by the slot) when present, otherwise from
    filename rep parity (rep 1 -> sefer leads, rep 2 -> mi leads). Never
    from record fields."""
    order_file = os.path.join(outdir, "diag_order.txt")
    order = {}
    if os.path.isfile(order_file):
        for ln, line in enumerate(open(order_file, encoding="utf-8"), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 2 or parts[0] not in ("1", "2") or parts[1] not in ARMS:
                fail(f"{order_file}:{ln}: expected '<rep 1|2> <sefer|mi>', "
                     f"got {line!r}")
            order[int(parts[0])] = parts[1]
        print(f"diag order: read from {order_file}: {dict(sorted(order.items()))}")
    scen_of_dir = None
    cells = {}
    n = 0
    for name in sorted(os.listdir(outdir)):
        if not (name.startswith("rec_diag_") and name.endswith(".json")):
            continue
        path = os.path.join(outdir, name)
        _d, scen, arm, rep = validate_named_record(path, "diag")
        if scen_of_dir is None:
            scen_of_dir = scen
        elif scen != scen_of_dir:
            fail(f"{path}: scenario {scen!r} in a directory that already "
                 f"holds scenario {scen_of_dir!r} (one dir = one job = one "
                 f"scenario)")
        cell = cells.setdefault(rep, {})
        if arm in cell:
            fail(f"{scen} rep {rep}: duplicate {arm} diagnostic record would "
                 f"overwrite {cell[arm]!r} — fail closed")
        cell[arm] = name
        n += 1
    if n == 0:
        fail(f"reduce-diag: no rec_diag_*.json records in {outdir}")
    if n != 4:
        fail(f"reduce-diag: expected exactly 4 diagnostic records (2 reps x "
             f"2 arms) for one scenario, got {n}")
    scen = scen_of_dir
    if sorted(cells) != [1, 2]:
        fail(f"{scen}: diagnostic series needs exactly reps 1 and 2, "
             f"got {sorted(cells)}")
    leaders = []
    for rep in (1, 2):
        cell = cells[rep]
        if set(cell) != set(ARMS):
            fail(f"{scen} rep {rep}: diagnostic cell must have exactly one "
                 f"sefer and one mi, got {sorted(cell)}")
        leader = order.get(rep) if order else ("sefer" if rep == 1 else "mi")
        if leader not in ARMS:
            fail(f"{scen} rep {rep}: no first-arm recorded for this rep "
                 f"(metadata file or rep-parity default)")
        leaders.append(leader)
    if len(set(leaders)) != 2:
        fail(f"{scen}: leaders {leaders} — each arm must lead exactly once")
    print(f"diag {scen}: reps 1,2; first arm {leaders[0]} (rep1), "
          f"{leaders[1]} (rep2) — each arm leads exactly once")


def validate_legacy(tree):
    """Ingest REAL legacy records (P380/P410 result trees). Their schema differs
    from p421: no `phase_deltas` (and a driver-written mid-record `rep`). We
    validate only the fields that actually exist and make NO phase-delta claim
    about them."""
    n_files = n_recs = 0
    required_raw = ("arm", "scenario", "rep", "seed", "scale", "ops", "ns_per_op",
                    "peak_rss", "end_rss", "checksum", "user_ms", "kernel_ms", "faults")
    # smoke.jsonl records genuinely lack `rep` (they are pre-series smoke
    # captures); they are validated against the fields they actually carry.
    required_smoke = ("arm", "scenario", "scale", "ops", "ns_per_op",
                      "peak_rss", "end_rss", "checksum", "user_ms", "kernel_ms", "faults")
    scenarios_seen, arms_seen = set(), set()
    for root, _dirs, files in os.walk(tree):
        for fn in files:
            if not (fn.endswith(".jsonl") or fn.endswith(".jsonl.gz")):
                continue
            path = os.path.join(root, fn)
            kind = "smoke" if fn.startswith("smoke") else "raw"
            objs = load_json_lines(path)
            n_files += 1
            required = required_smoke if kind == "smoke" else required_raw
            for ln, d in objs:
                for key in required:
                    if key not in d:
                        fail(f"{path}:{ln}: legacy {kind} record missing actual field {key!r}")
                if num(d, "peak_rss", f"{path}:{ln}") <= 0:
                    fail(f"{path}:{ln}: peak_rss not positive")
                num(d, "ns_per_op", f"{path}:{ln}")
                if "phase_deltas" in d:
                    fail(f"{path}:{ln}: unexpected phase_deltas in legacy record")
                scenarios_seen.add(d["scenario"])
                arms_seen.add(d["arm"])
                n_recs += 1
    if n_recs == 0:
        fail(f"{tree}: no legacy records found")
    print(f"OK: {tree}: {n_recs} records in {n_files} files; "
          f"scenarios={sorted(scenarios_seen)} arms={sorted(arms_seen)}")
    print(f"NOTE: legacy schema carries no 'phase_deltas' field; no phase-delta "
          f"claim is made about these records.")


def load_json_lines(path):
    """Plain line parser for legacy trees (duplicate-key tolerance is NOT a
    p421-slot concern there; legacy records are validated as-is)."""
    out = []
    with open_text(path) as fh:
        for ln, line in enumerate(fh, 1):
            s = line.strip()
            if not s.startswith("{"):
                continue
            try:
                d = json.loads(s)
            except ValueError as e:
                fail(f"{path}:{ln}: unparseable JSON object: {e}")
            if not isinstance(d, dict):
                fail(f"{path}:{ln}: JSON line is not an object")
            out.append((ln, d))
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, rest = argv[1], argv[2:]
    if cmd == "validate":
        validate_cmd(rest)
    elif cmd == "validate-diag":
        validate_cmd(rest, forced="diag")
    elif cmd == "reduce-clean":
        for d in rest:
            reduce_clean(d)
    elif cmd == "reduce-diag":
        for d in rest:
            reduce_diag(d)
    elif cmd == "validate-legacy":
        for t in rest:
            validate_legacy(t)
    else:
        print(f"unknown subcommand {cmd}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
