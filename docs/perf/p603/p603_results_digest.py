#!/usr/bin/env python3
"""P603 results digest: dense THP-backing attribution, Variant A (task #488).

Fail-closed, stdlib-only, no cargo, no judge runs. Reads ONLY the archived
slot evidence in `docs/perf/p603/results/`:

  p603-large_dense.tar.gz   (in-memory tar read; extracted to nothing)
  manifest.json             (archive bytes/sha256 + per-member bytes/sha256)

Archive and member sha256s are verified against the manifest BEFORE any
number is computed; any mismatch fails closed. Expected manifest schema
(a single scenario, 6 arms x 5 diagnostic reps):

  {"slot": "p603", "scenario": "large_dense", "diag_repeats": 5,
   "arms": [six P603 arm names],
   "scenarios": {"large_dense": {
       "archive": "p603-large_dense.tar.gz",
       "archive_bytes": <int>, "archive_sha256": "<hex>",
       "member_count": <int>,
       "members": {"<name>": {"bytes": <int>, "sha256": "<hex>"}, ...}}}}

Record fields are the REAL P404 fields (docs/perf/p404/results/raw.jsonl
shape): per record `scenario`, `arm`, `rep`, `tail_phase_minflt`, `tail_census`
(bins lt_2mib/2_4mib/4_8mib/8_16mib/ge_16mib each with mappings/rss_kib/
anon_huge_kib/vmflags_hg/vmflags_nh + named_special + file_backed),
`tail_rollup` (rss_kib/anon_huge_kib/rss_gap_pct/rss_gap_over_5pct),
`tail_host_thp` (begin/end enabled/defrag/khugepaged). The parser is fitted
to that real shape, never the reverse (P601 lesson).

Modes: default (verify archives, print GENERATED sections
`<!-- GENERATED:P603-DIGEST:<section> BEGIN/END -->`, write ONLY the summary
CSV `../P603_DENSE_THP_BACKING_RESULTS_summary.csv`, never the report — the
human pastes the GENERATED blocks), --collect DIR (digest a collected
workspace dir written by the slot's Normalize collect step — the mode the
slot invokes as `python3 -B -I -X utf8 docs/perf/p603/p603_results_digest.py
--collect "$OUT"`), --pack DIR: pack mode is
`python -B -I -X utf8 docs/perf/p603/p603_results_digest.py --pack <collected-dir>`
where <collected-dir> is the slot's $OUT after `p603_slot_tools.py collect`
ran in it (contains diag.jsonl, the 30 diag_*.stdout, manifest.json); it
writes docs/perf/p603/results/p603-large_dense.tar.gz +
docs/perf/p603/results/manifest.json via p603_slot_tools.pack (archive +
per-member sha256 + identity carried through); afterwards the default mode
verifies against it. Plus --selftest (the committed fixture through the SAME
validate/compute/render path plus fail-closed negatives: corrupted cell, NaN,
missing record, D6 null, D5 gap over 5%, a1 negative/positive controls, pack
round-trip negatives), --check (byte-compare GENERATED sections + CSV with
the on-disk report/CSV; a missing report or CSV FAILS; missing archives fail
with a clear message).

Design reference: docs/perf/P603_DENSE_THP_BACKING_DESIGN.md (SS 7.2, 8, 9).
Per SS8: D5 `rss_gap_pct` must be <= 5% in EVERY rep, else that rep is
INVALID and the slot's attribution is UNDECIDABLE. No timing oracle of any
kind (no ns_per_op, no clean/diag comparison, no cross-host ratio).
Per SS7.2: Variant A resolves host-mode gating, decision row e, and the
BIN-LEVEL form of row a1 only; rows a2/b/c/d print UNDECIDABLE-under-
Variant-A explicitly (b/c/d need Variant B Rss weights; a2's lever
question is not resolvable from this slot).
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import math
import pathlib
import shutil
import statistics
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))   # -I strips it; needed for the tools import
from p603_digest_rules import (A1_DOMINANT_SHARE, A1_MIN_ARMS,
                               a1_bin_level, decision_table, dominant_bucket)
PERF = HERE.parent
ROOT = HERE.parents[2]
RESULTS = HERE / "results"
MANIFEST = RESULTS / "manifest.json"
ARCHIVE_NAME = "p603-large_dense.tar.gz"
ARCHIVE = RESULTS / ARCHIVE_NAME
REPORT = PERF / "P603_DENSE_THP_BACKING_RESULTS.md"
CSV_OUT = PERF / "P603_DENSE_THP_BACKING_RESULTS_summary.csv"
FIXTURE = HERE / "fixtures" / "p603_from_p404_large_dense.jsonl"

SCENARIO = "large_dense"
DIAG_REPS = 5
ARMS = ("sefer", "sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
        "sefer_stack_b", "mi")
THP_ARMS = ("sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
            "sefer_stack_b")
BINS = ("lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib")
PHASES = ("initial_wave", "replacement_1000", "replacement_2000",
          "replacement_3000", "replacement_4000", "live_peak", "final_frees")
BIN_FIELDS = ("mappings", "rss_kib", "anon_huge_kib", "vmflags_hg", "vmflags_nh")
GAP_MAX_PCT = 5.0
# ---------------------------------------------------------------------------
# Preregistered decision constants (design SS9 row a1, bin-level form):
# A1_DOMINANT_SHARE, A1_MIN_ARMS, NH_DOMINANT_FACTOR and the SINGLE
# dominant-bucket definition live in p603_digest_rules.py — registered
# BEFORE any P603 data; they must not change without a new preregistration.
# Each threshold is justified by the data model, not fitted to any observed
# outcome; the committed fixture (two rep-sets of the SAME allocator) is the
# natural NEGATIVE CONTROL and must NOT hit these.
# ---------------------------------------------------------------------------
SECTION_ORDER = ("identity", "oracle_d5", "d6_host_mode", "d1_bins",
                 "out_of_bin", "vs_sefer", "vs_mi", "cross_check",
                 "decision_table")
MARK = "<!-- GENERATED:P603-DIGEST:%s %s -->"
CSV_HEADER = ("scenario", "arm", "host_mode", "d5_all_reps_ok",
              "slot_commit", "features", "host", "cpu", "n_reps",
              "d6_enabled_begin", "d6_defrag_begin",
              "bin4_8mib_mappings_median", "bin4_8mib_rss_kib_median",
              "bin4_8mib_anon_huge_kib_median", "bin4_8mib_vmflags_hg_median",
              "bin4_8mib_vmflags_nh_median", "bin4_8mib_nonthp_rss_kib_median",
              "gap_pct_max",
              "dominant_nonthp_bin")


def mbegin(s):
    return MARK % (s, "BEGIN")


def mend(s):
    return MARK % (s, "END")


def fail(s):
    raise ValueError(s)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def need(cond, msg):
    if not cond:
        fail(msg)


def fin(x, tag):
    need(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x),
         f"{tag}: value must be finite, got {x!r}")
    return x


def fmt(v):
    """Exact median display: integers without trailing .0, fractional
    medians preserved (never silently rounds a half count to a whole)."""
    return str(int(v)) if float(v).is_integer() else f"{v}"


def pct(num, den):
    if den == 0:
        return f"{num}/0 (undefined; zero denominator)"
    return f"{num}/{den} = {num * 100.0 / den:.2f}%"


def relpath(p):
    return pathlib.Path(p).resolve().relative_to(ROOT).as_posix()


def no_dup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            fail("duplicate JSON key " + k)
        d[k] = v
    return d


def strict_json_loads(text, tag):
    return json.loads(text, object_pairs_hook=no_dup,
                      parse_constant=lambda c: fail(f"{tag}: JSON constant {c}"))


def parse_jsonl(blob, tag):
    rows = [strict_json_loads(l, f"{tag} line {i}")
            for i, l in enumerate(blob.decode("utf-8").splitlines(), 1) if l.strip()]
    need(len(rows) > 0, f"{tag}: empty jsonl")
    return rows


# ---------------------------------------------------------------------------
# Validation (the ONE production validator; fixtures go through it too)
# ---------------------------------------------------------------------------

def validate_records(rows, tag="records"):
    """Fail-closed structural validation over the REAL P404 record fields;
    returns records keyed by (rep, arm). Rejects unknown arms, wrong rep
    matrix, missing diag fields, non-finite numbers and D6 nulls."""
    by = {}
    for r in rows:
        where = f"{tag} arm={r.get('arm')} rep={r.get('rep')}"
        need(r.get("scenario") == SCENARIO, f"{where}: scenario must be {SCENARIO}")
        arm = r.get("arm")
        need(arm in ARMS, f"{where}: unknown arm {arm!r}")
        rep = r.get("rep")
        need(isinstance(rep, int) and rep in range(1, DIAG_REPS + 1),
             f"{where}: rep must be 1..{DIAG_REPS}")
        key = (rep, arm)
        need(key not in by, f"{where}: duplicate (rep, arm) {key}")
        need(r.get("smaps_errors") == 0, f"{where}: smaps_errors must be 0")
        ph = r.get("tail_phase_minflt")
        need(isinstance(ph, list) and tuple(p.get("label") for p in ph) == PHASES,
             f"{where}: tail_phase_minflt labels must be {PHASES}")
        need(all(isinstance(p.get("minflt_delta"), int) and p["minflt_delta"] >= 0
                 for p in ph), f"{where}: minflt_delta must be non-negative int")
        c = r.get("tail_census")
        need(isinstance(c, dict) and c.get("label") == "live_peak",
             f"{where}: tail_census must exist at live_peak")
        need(sorted(c.get("bins", {}).keys()) == sorted(BINS),
             f"{where}: census bins must be exactly {BINS}")
        for b in BINS:
            v = c["bins"][b]
            for k in BIN_FIELDS:
                need(isinstance(v.get(k), int) and v[k] >= 0,
                     f"{where}: bin {b} field {k} must be non-negative int")
        for grp in ("named_special", "file_backed"):
            v = c.get(grp)
            need(isinstance(v, dict)
                 and isinstance(v.get("mappings"), int) and v["mappings"] >= 0
                 and isinstance(v.get("rss_kib"), int) and v["rss_kib"] >= 0,
                 f"{where}: census {grp} must have non-negative mappings/rss_kib")
        ru = r.get("tail_rollup")
        need(isinstance(ru, dict) and ru.get("label") == "live_peak",
             f"{where}: tail_rollup must exist at live_peak")
        need(isinstance(ru.get("rss_kib"), int) and ru["rss_kib"] > 0,
             f"{where}: rollup rss_kib must be positive int")
        fin(ru.get("rss_gap_pct"), f"{where}: rss_gap_pct")
        need(ru["rss_gap_pct"] >= 0, f"{where}: rss_gap_pct must be >= 0")
        need(isinstance(ru.get("rss_gap_over_5pct"), bool),
             f"{where}: rss_gap_over_5pct must be bool")
        need(ru["rss_gap_over_5pct"] == (ru["rss_gap_pct"] > GAP_MAX_PCT),
             f"{where}: rss_gap_over_5pct must equal rss_gap_pct > {GAP_MAX_PCT}")
        h = r.get("tail_host_thp")
        need(isinstance(h, dict) and "begin" in h and "end" in h,
             f"{where}: tail_host_thp begin/end required (D6)")
        for side in ("begin", "end"):
            s_ = h[side]
            for k in ("enabled", "defrag"):
                need(k in s_, f"{where}: tail_host_thp.{side}.{k} missing (D6)")
            need("khugepaged" in s_, f"{where}: tail_host_thp.{side}.khugepaged missing")
            for k in ("pages_collapsed", "full_scans", "pages_to_scan", "collapse_failed"):
                need(k in s_["khugepaged"], f"{where}: khugepaged.{k} missing")
        by[key] = r
    reps = sorted({k[0] for k in by})
    arms = sorted({k[1] for k in by})
    need(reps == list(range(1, DIAG_REPS + 1)), f"{tag}: incomplete rep set {reps}")
    need(arms == sorted(ARMS), f"{tag}: incomplete arm set {arms}")
    need(len(by) == len(ARMS) * DIAG_REPS,
         f"{tag}: wrong record count {len(by)}, want {len(ARMS) * DIAG_REPS}")
    return by


# ---------------------------------------------------------------------------
# Archive verification (in-memory; sha256 of archive and every member)
# ---------------------------------------------------------------------------

def verify_archives(manifest_path=MANIFEST, archive_path=ARCHIVE):
    if not manifest_path.exists() or not archive_path.exists():
        fail(f"no archived P603 slot yet: expected {relpath(manifest_path)} and "
             f"{relpath(archive_path)}; the slot has not run (--selftest works on "
             f"the fixtures in {relpath(HERE / 'fixtures')})")
    m = strict_json_loads(manifest_path.read_text(encoding="utf-8"), "manifest.json")
    need(m.get("slot") == "p603", "manifest slot must be p603")
    need(set(m.get("scenarios", {})) == {SCENARIO},
         f"manifest scenarios must be exactly [{SCENARIO}]")
    need(m.get("diag_repeats") == DIAG_REPS, "manifest diag_repeats must be 5")
    need(tuple(m.get("arms", ())) == ARMS, "manifest arms differ from the P603 arm set")
    meta = m["scenarios"][SCENARIO]
    need(meta.get("archive") == archive_path.name, "manifest archive name mismatch")
    blob = archive_path.read_bytes()
    if len(blob) != meta.get("archive_bytes") or sha(blob) != meta.get("archive_sha256"):
        fail(f"{SCENARIO}: archive bytes/sha256 mismatch vs manifest")
    members = {}
    with tarfile.open(archive_path, "r:gz") as tf:
        info = tf.getmembers()
        need(all(x.isfile() and not x.issym() and not x.islnk() for x in info),
             f"{SCENARIO}: non-regular archive member")
        names = [x.name for x in info]
        for n in names:
            if n.startswith(("/", "\\")) or "\\" in n or \
               any(p in ("", "..", ".") for p in n.split("/")):
                fail(f"{SCENARIO}: unsafe member path {n!r}")
        need(len(names) == len(set(names)) == meta.get("member_count")
             and set(names) == set(meta.get("members", {})),
             f"{SCENARIO}: exact member list mismatch vs manifest")
        for i in info:
            b = tf.extractfile(i).read()
            desc = meta["members"][i.name]
            if len(b) != i.size or len(b) != desc.get("bytes") or sha(b) != desc.get("sha256"):
                fail(f"{SCENARIO}:{i.name}: member integrity mismatch vs manifest")
            members[i.name] = b
    need("diag.jsonl" in members, f"{SCENARIO}: archive missing diag.jsonl")
    return m, members, parse_jsonl(members["diag.jsonl"], f"{SCENARIO}:diag.jsonl")


# ---------------------------------------------------------------------------
# Statistics (medians over the 5 diagnostic reps, with min/max)
# ---------------------------------------------------------------------------

def med_min_max(vals, tag):
    for v in vals:
        fin(v, tag)
    return statistics.median(vals), min(vals), max(vals)


def arm_stats(by, arm):
    """Per-arm medians (min-max) over the 5 diagnostic reps: D1 size-bin cut
    (count, Rss, AnonHugePages, hg, nh per bin), out-of-bin summary, D5 gap,
    D6 host fields."""
    rl = [by[(r, arm)] for r in range(1, DIAG_REPS + 1)]
    st = {"arm": arm, "bins": {}, "gaps": [], "gap_ok": True,
          "d6": [], "peak_rss": [], "anon_peak": [], "faults": []}
    for b in BINS:
        cols = {}
        for k in BIN_FIELDS:
            cols[k] = med_min_max([r["tail_census"]["bins"][b][k] for r in rl],
                                  f"{arm}/{b}/{k}")
        cols["nonthp"] = med_min_max(
            [r["tail_census"]["bins"][b]["rss_kib"] - r["tail_census"]["bins"][b]["anon_huge_kib"]
             for r in rl], f"{arm}/{b}/nonthp")
        st["bins"][b] = cols
    st["named"] = med_min_max([r["tail_census"]["named_special"]["rss_kib"] for r in rl],
                              f"{arm}/named")
    st["file"] = med_min_max([r["tail_census"]["file_backed"]["rss_kib"] for r in rl],
                             f"{arm}/file")
    st["named_m"] = med_min_max([r["tail_census"]["named_special"]["mappings"] for r in rl],
                                f"{arm}/named_m")
    st["file_m"] = med_min_max([r["tail_census"]["file_backed"]["mappings"] for r in rl],
                               f"{arm}/file_m")
    for r in rl:
        ru = r["tail_rollup"]
        st["gaps"].append(ru["rss_gap_pct"])
        if ru["rss_gap_pct"] > GAP_MAX_PCT:
            st["gap_ok"] = False
        st["d6"].append((r["tail_host_thp"]["begin"].get("enabled"),
                         r["tail_host_thp"]["begin"].get("defrag"),
                         r["tail_host_thp"]["end"].get("enabled"),
                         r["tail_host_thp"]["end"].get("defrag")))
        st["peak_rss"].append(r["peak_rss"])
        st["anon_peak"].append(r["anon_huge_peak"])
        st["faults"].append(r["faults"])
    st["gap_med"] = med_min_max(st["gaps"], f"{arm}/gap")
    total_nonthp = {b: st["bins"][b]["nonthp"][0] for b in BINS}
    st["nonthp_total"] = sum(total_nonthp.values())
    # The ONE unified dominant-bucket definition (majority-share-gated; the
    # bare argmax was too weak): None -> empty CSV cell / "none" in D1.
    st["dominant_bin"] = dominant_bucket(st)[0] if st["nonthp_total"] > 0 else None
    return st


def compute(by, identity=None):
    stats = {arm: arm_stats(by, arm) for arm in ARMS}
    all_gap_ok = all(stats[a]["gap_ok"] for a in ARMS)
    d6_vals = {v for arm in ARMS for v in stats[arm]["d6"]}
    need(len(d6_vals) == 1,
         f"D6 host mode differs across records/reps: {sorted(map(str, d6_vals))}")
    enabled, defrag = d6_vals.pop()[0], stats["sefer"]["d6"][0][1]
    # Non-null D6 presence oracle (design SS8.3): fail closed on null.
    need(enabled is not None and defrag is not None,
         "D6 host THP enabled/defrag is null in at least one record (SS8.3)")
    host_mode = enabled if enabled in ("always", "madvise", "never") else fail(
        f"D6 enabled value {enabled!r} is not a bracket-selected THP mode")
    invalid_reps = [(a, i + 1) for a in ARMS for i in range(DIAG_REPS)
                    if stats[a]["gaps"][i] > GAP_MAX_PCT]
    dtable = decision_table(stats, host_mode, all_gap_ok, invalid_reps, GAP_MAX_PCT)
    return {"stats": stats, "host_mode": host_mode, "defrag": defrag,
            "all_gap_ok": all_gap_ok, "invalid_reps": invalid_reps,
            "identity": identity or {"slot_commit": "not-recorded",
                                     "features": "not-recorded",
                                     "host": "not-recorded",
                                     "cpu": "not-recorded"},
            "dtable": dtable}


# ---------------------------------------------------------------------------
# Rendering (every ratio/delta carries numerator and denominator inline)
# ---------------------------------------------------------------------------

def bin_table(st, nonthp_total):
    lines = ["| bin | mappings med (min-max) | rss_kib med (min-max) | anon_huge_kib med "
             "(min-max) | hg med (min-max) | nh med (min-max) | non-THP rss_kib med | "
             "share of non-THP Rss |", "|---|---:|---:|---:|---:|---:|---:|---|"]
    for b in BINS:
        cols = st["bins"][b]

        def cell(k):
            m, lo, hi = cols[k]
            return f"{fmt(m)} ({fmt(lo)}–{fmt(hi)})"
        nonthp_med = cols["nonthp"][0]
        lines.append(f"| {b} | {cell('mappings')} | {cell('rss_kib')} | "
                     f"{cell('anon_huge_kib')} | {cell('vmflags_hg')} | {cell('vmflags_nh')} | "
                     f"{fmt(nonthp_med)} | {pct(nonthp_med, nonthp_total)} |")
    return lines


def delta_lines(arm, st, base, base_arm):
    """Intra-slot bin deltas: thp arm vs sefer (or mi), medians and the delta
    with numerator/denominator inline."""
    lines = [f"#### {arm} vs {base_arm} (median per bin; delta = med({arm}) - med({base_arm}); "
             f"ratio = med({arm}) / med({base_arm}) with both medians inline)", ""]
    for b in BINS:
        cells = []
        for k in BIN_FIELDS:
            a_m = st["bins"][b][k][0]
            b_m = base["bins"][b][k][0]
            ratio = (f", ratio {fmt(a_m)}/{fmt(b_m)} = {a_m / b_m:.3f}" if b_m > 0
                     else f", ratio {fmt(a_m)}/0 (undefined; zero denominator)")
            cells.append(f"{k}: {fmt(a_m)} - {fmt(b_m)} = {fmt(a_m - b_m)}{ratio}")
        lines.append(f"- {b}: " + "; ".join(cells))
    return lines


def render(res, source_note):
    stats = res["stats"]
    sec = {}
    sec["identity"] = [
        f"- Data source: {source_note}",
        "- Arm set (SS7.2): " + ", ".join(ARMS) + f"; diagnostic reps n={DIAG_REPS}; "
        "one host, one scenario (`large_dense`); `sefer` and `mi` are IN-SLOT so every "
        "comparison below is intra-run.",
        "- No timing oracle: no `ns_per_op`, no clean/diag comparison, no cross-host "
        "ratio is computed or published (design SS8.4).",
        "- FIXTURE reminder: when the source is the fixture jsonl, everything below is "
        "fixture, not data; fixtures NEVER enter reports.",
    ]
    b = ["### D5 census-self-consistency oracle (SS8.1): rss_gap_pct <= 5% in EVERY rep, "
         "else that rep is INVALID and the slot's attribution is UNDECIDABLE", "",
         "| arm | gap_pct per rep | median (min-max) | all reps <= 5% |", "|---|---|---|---|"]
    for arm in ARMS:
        st = stats[arm]
        per = ", ".join(f"rep{i + 1}={g}" for i, g in enumerate(st["gaps"]))
        m, lo, hi = st["gap_med"]
        b.append(f"| {arm} | {per} | {fmt(m)} ({fmt(lo)}–{fmt(hi)}) | "
                 f"{'YES' if st['gap_ok'] else 'NO -> rep INVALID'} |")
    if res["invalid_reps"]:
        b += ["", f"**INVALID reps: {res['invalid_reps']} -> slot attribution UNDECIDABLE "
                  f"(all attribution rows a1/a2/b/c/d print VOID; ONLY row e still "
                  f"prints its verdict (SS9 row e: oracle failure -> attribution "
                  f"UNDECIDABLE)).**"]
    sec["oracle_d5"] = b
    sec["d6_host_mode"] = [
        "### D6 host THP mode (SS8.3: enabled/defrag non-null in EVERY diagnostic record)",
        "",
        f"- bracket-selected mode `enabled={res['host_mode']}`, `defrag={res['defrag']}` "
        "(identical in every record's begin and end, else the digest failed closed above).",
        "- Resolution: host-mode gating is resolvable by Variant A (SS7.2); the mode "
        f"recorded here gates decision rows a1/a2/b/c/d below (mode is {res['host_mode']}).",
    ]
    b = ["### D1 census at `live_peak` per arm (medians over 5 diagnostic reps with "
         "min–max; non-THP Rss = rss_kib - anon_huge_kib)", ""]
    for arm in ARMS:
        st = stats[arm]
        b.append(f"#### {arm} (dominant non-THP bucket: {st['dominant_bin'] or 'none'}; "
                 f"total non-THP Rss median-of-bins {fmt(st['nonthp_total'])} KiB)")
        b.append("")
        b += bin_table(st, st["nonthp_total"])
        b.append("")
    sec["d1_bins"] = b
    b = ["### Out-of-bin summary (census named_special + file_backed, medians "
         "(min-max); these are the categories the D5 FULL census total includes)", ""]
    for arm in ARMS:
        st = stats[arm]
        nm, nlo, nhi = st["named_m"]
        fm, flo, fhi = st["file_m"]
        b.append(f"- {arm}: named_special mappings {fmt(nm)} ({fmt(nlo)}–{fmt(nhi)}), "
                 f"Rss {fmt(st['named'][0])} KiB ({fmt(st['named'][1])}–{fmt(st['named'][2])}); "
                 f"file_backed mappings {fmt(fm)} ({fmt(flo)}–{fmt(fhi)}), "
                 f"Rss {fmt(st['file'][0])} KiB ({fmt(st['file'][1])}–{fmt(st['file'][2])})")
    b += ["", "Liveness confound (design SS9 note): the `live_peak` census is a "
          "whole-process smaps pass with no allocator-liveness filter, so CACHED "
          "mappings (2 GiB-budget arms keep evicted mappings resident) are counted too."]
    sec["out_of_bin"] = b
    b = ["### Intra-slot comparison of thp arms vs `sefer` (bin deltas; SS7.2: this is "
         "the comparison Variant A resolves, at bin level)", ""]
    for arm in THP_ARMS:
        b += delta_lines(arm, stats[arm], stats["sefer"], "sefer")
        b.append("")
    sec["vs_sefer"] = b
    b = ["### Intra-slot comparison of thp arms vs `mi` (bin deltas; `mi` is the "
         "in-slot near-fully-huge reference)", ""]
    for arm in THP_ARMS:
        b += delta_lines(arm, stats[arm], stats["mi"], "mi")
        b.append("")
    sec["vs_mi"] = b
    # SS8.2 AnonHuge cross-check: REPORTED only, never asserted. Judge-side
    # anon_huge_peak vs the census sum of per-bin AnonHugePages; also peak_rss
    # and faults, which arm_stats collects but nothing else renders.
    b = ["### Cross-check (SS8.2, REPORTED ONLY, never asserted): judge `anon_huge_peak` "
         "(BYTES, per examples/g1_wild_judge/metrics.rs) vs census sum of per-bin "
         "AnonHugePages (KiB); plus peak_rss and faults", "",
         "| arm | judge peak_rss per rep (B -> KiB) | judge anon_huge_peak med "
         "(B = <bytes>; -> KiB) | census sum anon_huge med (KiB) | "
         "ratio census/judge (KiB/KiB) | faults per rep |", "|---|---|---|---|---|---|"]
    for arm in ARMS:
        st = stats[arm]
        census_med = sum(st["bins"][b_]["anon_huge_kib"][0] for b_ in BINS)
        jm, jlo, jhi = med_min_max(st["anon_peak"], f"{arm}/anon_peak")
        ratio = (f"{census_med / (jm / 1024):.3f}" if jm > 0
                 else "undefined (judge peak = 0)")
        per_rss = ", ".join(f"{int(v)} B = {fmt(v / 1024)} KiB" for v in st["peak_rss"])
        b.append(f"| {arm} | {per_rss} | "
                 f"{fmt(jm)} B = {fmt(jm / 1024)} KiB "
                 f"({fmt(jlo / 1024)}–{fmt(jhi / 1024)} KiB) | {fmt(census_med)} | "
                 f"{ratio} | {', '.join(str(int(v)) for v in st['faults'])} |")
    b += ["", "The census is one smaps pass at `live_peak` while `anon_huge_peak` is the "
          "judge's running maximum; they need not agree and are NOT asserted equal "
          "(SS8.2: reported only)."]
    sec["cross_check"] = b
    b = ["### Pre-registered decision table (design SS9, applied AUTOMATICALLY; "
         "resolution power per SS7.2: Variant A resolves host-mode gating, row e and "
         "BIN-LEVEL row a1 ONLY; a2/b/c/d print UNDECIDABLE-under-Variant-A explicitly)", "",
         "| row | registered condition | verdict | computed condition detail |",
         "|---|---|---|---|"]
    for rid, cond, verdict, detail in res["dtable"]:
        b.append(f"| {rid} | {cond} | {verdict} | {detail} |")
    b += ["", f"Host mode for this evaluation: `{res['host_mode']}` (D6). "
          f"D5 oracle (SS8.1): {'PASS in every rep' if res['all_gap_ok'] else 'FAILED in ' + str(len(res['invalid_reps'])) + ' rep(s) -> attribution UNDECIDABLE'}. "
          "Row a1's verdict is a BIN-LEVEL (count-based) result; its Rss-weighted form "
          "stays UNDECIDABLE-under-Variant-A.", "",
          "Liveness confound applies to every row (cached/non-live Large mappings "
          "counted; see out_of_bin section)."]
    sec["decision_table"] = b
    return sec


def render_all(sec):
    out = []
    for name in SECTION_ORDER:
        out += [mbegin(name)] + sec[name] + [mend(name), ""]
    return "\n".join(out)


def csv_text(res):
    buf = io.StringIO(newline="")
    w = __import__("csv").writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    ident = res["identity"]
    for arm in ARMS:
        st = res["stats"][arm]
        w.writerow([SCENARIO, arm, res["host_mode"], st["gap_ok"],
                    ident["slot_commit"], ident["features"], ident["host"],
                    ident["cpu"], DIAG_REPS,
                    st["d6"][0][0], st["d6"][0][1],
                    fmt(st["bins"]["4_8mib"]["mappings"][0]),
                    fmt(st["bins"]["4_8mib"]["rss_kib"][0]),
                    fmt(st["bins"]["4_8mib"]["anon_huge_kib"][0]),
                    fmt(st["bins"]["4_8mib"]["vmflags_hg"][0]),
                    fmt(st["bins"]["4_8mib"]["vmflags_nh"][0]),
                    fmt(st["bins"]["4_8mib"]["nonthp"][0]),
                    max(st["gaps"]), st["dominant_bin"] or ""])   # no dominant bucket -> empty cell
    return buf.getvalue()


def section_of(text, name):
    a = text.find(mbegin(name))
    b = text.find(mend(name))
    if a < 0 or b < 0 or b < a:
        return None
    return text[a + len(mbegin(name)):b]


def sections_match(text, sec):
    """Byte-exact compare of every GENERATED section's content in `text`
    against freshly regenerated content (not just marker presence)."""
    for name in sec:
        got = section_of(text, name)
        if got is None or got != "\n" + "\n".join(sec[name]) + "\n":
            return False, name
    return True, None


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------

def run_mode():
    """Default mode: print every GENERATED section to stdout and write ONLY
    the CSV. NEVER writes the report (the human owns the prose and pastes
    the GENERATED blocks between the markers)."""
    m, members, rows = verify_archives()
    by = validate_records(rows, "archive diag.jsonl")
    res = compute(by, identity=archive_identity(m))
    sec = render(res, f"archived slot {relpath(ARCHIVE)} (sha256 verified vs manifest)")
    print(render_all(sec), end="")
    CSV_OUT.write_bytes(csv_text(res).encode("utf-8"))
    print(f"wrote {relpath(CSV_OUT)} (report not written by this mode; paste the "
          f"GENERATED blocks above into {relpath(REPORT)} manually)")


def archive_identity(m):
    """slot_commit/features/host from the packed manifest's identity block
    (written by --pack from the collected manifest); 'not-recorded' when the
    archive predates identity collection."""
    ident = m.get("identity") or {}
    return {k: ident.get(k) or "not-recorded"
            for k in ("slot_commit", "features", "host", "cpu")}


def check_mode(manifest_path=MANIFEST, archive_path=ARCHIVE):
    m, members, rows = verify_archives(manifest_path, archive_path)
    by = validate_records(rows, "archive diag.jsonl")
    res = compute(by, identity=archive_identity(m))
    sec = render(res, f"archived slot {relpath(archive_path)} (sha256 verified vs manifest)")
    if not REPORT.exists():
        fail(f"--check: {relpath(REPORT)} does not exist yet; nothing to byte-compare "
             "(--selftest works on the fixtures; run the default mode after the report "
             "exists to generate the CSV)")
    if not CSV_OUT.exists():
        fail(f"--check: {relpath(CSV_OUT)} does not exist; run the default mode "
             "first to generate it (a missing CSV FAILS --check)")
    text = REPORT.read_text(encoding="utf-8")
    ok, bad = sections_match(text, sec)
    need(ok, f"report GENERATED section does not byte-match regenerated content: {bad}")
    need(CSV_OUT.read_bytes() == csv_text(res).encode("utf-8"),
         "on-disk CSV does not match regenerated digest (or is missing: missing CSV FAILS --check)")
    for name in SECTION_ORDER:
        need(sec[name], "empty generated section " + name)
    print(f"archives verified against manifest (archive + member sha256s)")
    print(f"report GENERATED sections byte-match regenerated content: MATCH")
    print("GENERATED sections:", ", ".join(SECTION_ORDER))


def collect_mode(dirpath):
    """Digest a collected workspace dir (p603_slot_tools.py `collect` output:
    diag.jsonl + manifest.json). Verifies the manifest shape and the sha256
    of every recorded .stdout member, then runs the SAME production
    validate -> compute -> render path as --check/default. No report/CSV
    writes, no results/ archives required."""
    d = pathlib.Path(dirpath)
    need(d.is_dir(), f"--collect: not a directory: {dirpath}")
    diag_path = d / "diag.jsonl"
    manifest_path = d / "manifest.json"
    need(diag_path.is_file(), f"--collect: missing {dirpath}/diag.jsonl")
    need(manifest_path.is_file(), f"--collect: missing {dirpath}/manifest.json")
    m = strict_json_loads(manifest_path.read_text(encoding="utf-8"), "manifest.json")
    need(m.get("slot") == "p603", "manifest slot must be p603")
    need(m.get("scenario") == SCENARIO, f"manifest scenario must be {SCENARIO}")
    need(tuple(m.get("arms", ())) == ARMS, "manifest arms differ from the P603 arm set")
    need(m.get("diag_reps") == DIAG_REPS, "manifest diag_reps must be 5")
    need(m.get("series") == "diag_only", "manifest series must be diag_only")
    ident = m.get("identity")
    need(isinstance(ident, dict) and ident.get("slot_commit") and ident.get("host"),
         "manifest identity must carry slot_commit and host (CLAUDE.md summary-CSV "
         "rule: commit SHA, feature set, host identification, sample count)")
    need(isinstance(ident.get("features"), str) and ident["features"],
         "manifest identity must carry the build feature set")
    need(isinstance(ident.get("cpu"), str) and ident["cpu"],
         "manifest identity must carry cpu (from host.txt)")
    records = m.get("records")
    need(isinstance(records, list) and len(records) == DIAG_REPS * len(ARMS),
         "manifest records must be the full 5x6 rep/arm matrix")
    for rec in records:
        where = f"manifest record {rec.get('file')!r}"
        need(isinstance(rec, dict), where + ": must be a JSON object")
        name = rec.get("file")
        need(isinstance(name, str) and "/" not in name and "\\" not in name
             and name not in (".", ".."),
             f"{where}: unsafe file name")
        need(name.endswith(".stdout"), f"{where}: must reference a .stdout member")
        need(rec.get("rc") == 0, f"{where}: rc must be 0")
        blob = (d / name).read_bytes()
        need(sha(blob) == rec.get("sha256"), f"{name}: sha256 mismatch vs manifest")
    blob = diag_path.read_bytes()
    need(b"\r" not in blob, "diag.jsonl contains CR bytes")
    by = validate_records(parse_jsonl(blob, f"{dirpath}/diag.jsonl"),
                          f"{dirpath}/diag.jsonl")   # SAME production validator
    res = compute(by, identity=ident)
    sec = render(res, f"collected slot {dirpath} (diag.jsonl + manifest.json "
                      "sha256-verified)")
    for name in SECTION_ORDER:
        need(sec[name], "empty generated section " + name)
    print(render_all(sec), end="")


def pack_mode(dirpath):
    """--pack DIR: build results/p603-large_dense.tar.gz + manifest.json from
    a COLLECTED dir via p603_slot_tools.pack."""
    import p603_slot_tools as tools
    tools.pack_mode(dirpath)


def selftest_mode():
    need(FIXTURE.exists(), f"fixture jsonl missing: {relpath(FIXTURE)}")
    fixture_blob = FIXTURE.read_bytes()
    need(b"\r" not in fixture_blob, "fixture file contains CR bytes")
    rows = parse_jsonl(fixture_blob, "fixture")
    by = validate_records(rows, "fixture")   # SAME production validator as archives
    res = compute(by, identity={"slot_commit": "fixture", "features": "fixture",
                                "host": "fixture", "cpu": "fixture"})
    sec = render(res, f"FIXTURE {relpath(FIXTURE)} (real P404 records relabeled under "
                      f"the P603 arms; fixture, NOT data)")
    text = render_all(sec)
    need("fixture, NOT data" in text, "fixture provenance banner missing from output")
    ok, bad = sections_match(text, sec)
    need(ok, "self-consistency: regenerated sections must match their own rendering")
    print("PASS fixture validates through the production validate/compute/render path")
    # (a0) cross_check units: judge peak_rss/anon_huge_peak are BYTES
    # (examples/g1_wild_judge/metrics.rs); the renderer must convert B->KiB
    # and the ratio must be census_med / (judge_med_bytes / 1024).
    cc = section_of(text, "cross_check").splitlines()
    cc_rows = [l for l in cc if l.startswith("| ") and "---" not in l
               and not l.startswith("| arm |")]
    need(len(cc_rows) == len(ARMS), "cross_check rows: expected one per arm")
    for arm in ARMS:
        st = res["stats"][arm]
        census_med = sum(st["bins"][b_]["anon_huge_kib"][0] for b_ in BINS)
        jm = statistics.median(st["anon_peak"])
        ratio = census_med / (jm / 1024)
        need(0.98 <= ratio <= 1.02,
             f"cross_check units: {arm} census/judge ratio {ratio:.3f} out of "
             f"tolerance 0.98-1.02 (census_med={census_med} KiB, "
             f"judge_med={jm} B)")
        cells = [c.strip() for c in next(l for l in cc_rows
                                         if l.startswith(f"| {arm} ")).split("|")]
        # cells: ['', arm, peak_rss, anon med, census, ratio, faults, '']
        need(cells[-3] == f"{ratio:.3f}",
             f"cross_check units: rendered ratio cell for {arm} is "
             f"{cells[-3]!r}, recomputed {ratio:.3f}")
        need(" B = " in cells[2] and " B = " in cells[3],
             f"cross_check units: judge numbers for {arm} must be shown in "
             f"both B and KiB, got: {cells[2]!r} / {cells[3]!r}")
    print("PASS cross_check units: judge anon_huge_peak converted B->KiB; "
          "census/judge ratio 1.000 for all 6 arms (tolerance 0.98-1.02)")
    # (a) corrupted cell: one census value -> EXACTLY ONE line of the REAL
    # d1_bins GENERATED section changes (mutation discipline).
    mut_rows = [json.loads(json.dumps(r)) for r in rows]
    target = next(r for r in mut_rows if r["arm"] == "sefer_thp2" and r["rep"] == 1)
    old = target["tail_census"]["bins"]["4_8mib"]["rss_kib"]
    target["tail_census"]["bins"]["4_8mib"]["rss_kib"] = old + 4096
    res2 = compute(validate_records(mut_rows, "fixture mutated"))
    sec2 = render(res2, "mutated")
    base_lines = section_of(text, "d1_bins").splitlines()
    mut_lines = section_of(render_all(sec2), "d1_bins").splitlines()
    diff = [(a, b) for a, b in zip(base_lines, mut_lines) if a != b]
    need(len(base_lines) == len(mut_lines), "d1_bins line count changed")
    need(len(diff) == 1, f"mutation must change exactly one d1_bins line, changed "
                         f"{len(diff)}: {diff[:2]}")
    print("PASS corrupted cell (sefer_thp2 rep1 4_8mib rss_kib +4096): exactly 1 line "
          "of the real d1_bins section changed")
    # (b/d) fail-closed negatives via a shared helper (mutation on a deep
    # copy; the production compute must raise, never print).
    def neg(mut, what):
        rr = json.loads(json.dumps(rows))
        mut(rr)
        try:
            compute(validate_records(rr, "fixture " + what))
        except ValueError:
            return
        fail(what + " must fail closed")

    def _nan(rr):
        next(r for r in rr if r["arm"] == "mi" and r["rep"] == 1)[
            "tail_rollup"]["rss_gap_pct"] = float("nan")

    neg(_nan, "NaN")
    print("PASS injected NaN in one rollup cell: hard error (ValueError), no output")
    # (c) missing record -> fail closed on the incomplete matrix.
    short = [r for r in rows if not (r["arm"] == "sefer_stack_b" and r["rep"] == 3)]
    try:
        validate_records(short, "fixture short")
    except ValueError as e:
        need("incomplete" in str(e) or "wrong record count" in str(e),
             f"unexpected missing-record error: {e}")
    else:
        fail("missing record must fail closed")
    print("PASS removed one expected record (sefer_stack_b rep3): fails closed")

    def _d6null(rr):
        next(r for r in rr if r["arm"] == "sefer" and r["rep"] == 1)[
            "tail_host_thp"]["begin"]["enabled"] = None

    neg(_d6null, "d6-null")
    print("PASS null D6 enabled in one record: fails closed (SS8.3)")
    # (e) D5 gap over 5% in one rep -> that rep INVALID, slot UNDECIDABLE.
    gap_rows = [json.loads(json.dumps(r)) for r in rows]
    t = next(r for r in gap_rows if r["arm"] == "sefer_thp2_cache2g" and r["rep"] == 2)
    t["tail_rollup"]["rss_gap_pct"] = 7.5
    t["tail_rollup"]["rss_gap_over_5pct"] = True
    res3 = compute(validate_records(gap_rows, "fixture gap"))
    need(not res3["all_gap_ok"] and ("sefer_thp2_cache2g", 2) in res3["invalid_reps"],
         "gap over 5% must mark that rep INVALID")
    need(any(r[0] == "e" and "UNDECIDABLE" in r[2] for r in res3["dtable"]),
         "D5 failure must trigger row e's UNDECIDABLE/NO-GO verdict")
    for rid in ("a1", "a2", "b", "c", "d"):
        row = next(r for r in res3["dtable"] if r[0] == rid)
        need(row[2].startswith("VOID"),
             f"D5 failure must VOID row {rid}, got: {row[2]}")
        need("void: D5 oracle failed in rep 2 of arm sefer_thp2_cache2g" in row[3],
             f"row {rid} detail must name the failing rep/arm")
    print("PASS rss_gap_pct=7.5% in one rep: rep INVALID, row e UNDECIDABLE (SS8.1), "
          "rows a1/a2/b/c/d VOID")
    # (f) one-line mutation of a REAL generated section must fail the
    # byte-compare (never just marker presence).
    mut_sec = {k: list(v) for k, v in sec.items()}
    name = "decision_table"
    hit = next(i for i, l in enumerate(mut_sec[name]) if l.startswith("| a1 |"))
    mut_sec[name][hit] = mut_sec[name][hit] + "."
    ok, bad = sections_match(text, mut_sec)
    need(not ok, "one-line mutation of a GENERATED section must fail the byte-match")
    print(f"PASS one-line mutation of the {name} section content: byte-compare catches it")
    # Determinism: same input -> identical section bytes (the identity section
    # carries the source note, so every non-identity section must be
    # byte-identical under re-rendering).
    sec_b = render(compute(validate_records(parse_jsonl(fixture_blob, "fixture"), "fixture")), "x")
    need(all(sec_b[k] == sec[k] for k in SECTION_ORDER if k != "identity"),
         "determinism: non-identity sections must be byte-identical")
    print("PASS compute/render deterministic (all non-identity sections byte-identical)")
    # (g) NEGATIVE CONTROLS (synthetic controls, not data): the fixture maps
    # sefer_thp2 to P404 b reps 6-10 and sefer to b reps 1-5 — the SAME
    # allocator, two rep windows. Two rep-sets of one allocator must NOT
    # produce a1 SUPPORTED. Strict host-mode-locked NC0 plus per-criterion
    # controls NC1/NC2/NC3 (each isolates exactly one failing criterion).
    need(res["host_mode"] == "madvise",
         f"negative control requires host_mode=madvise, fixture records "
         f"{res['host_mode']}; the control design depends on it")
    a1_row = next(r for r in res["dtable"] if r[0] == "a1")
    need(a1_row[2].startswith("NOT SUPPORTED at bin level"),
         f"NEGATIVE CONTROL failed: fixture a1 verdict must be NOT SUPPORTED "
         f"(not UNDECIDABLE), got: {a1_row[2]}")

    def arm_frags(a1d, arm):
        """Per-arm a1 fragment (parts are '; '-joined; split on '<arm>: ')."""
        i = a1d.find(f"{arm}: ")
        ends = [a1d.find(f"{a}: ", i + 1) for a in THP_ARMS if a != arm]
        j = min((x for x in ends if x > i), default=len(a1d))
        return [] if i < 0 else [a1d[i:j].rstrip("; ")]

    def print_dt(res_n):
        for rid, cond, verdict, _ in res_n["dtable"]:
            print(f"decision_table[{rid}] condition={cond} verdict={verdict}")
        a1d = next(r for r in res_n["dtable"] if r[0] == "a1")[3]
        for arm in THP_ARMS:
            for frag in arm_frags(a1d, arm): print(f"a1 reason[{arm}]: {frag}")

    def frags(res_n, arm):
        return arm_frags(next(r for r in res_n["dtable"] if r[0] == "a1")[3], arm)

    def per_arm(rr, arms, key, fn):
        """Apply fn to bin `key` of every rep of every arm in `arms`."""
        for r in rr:
            if r["arm"] in arms: fn(r["tail_census"]["bins"][key])

    def nc(name, mut_fn):   # deep-copy the fixture rows, mutate, production path
        rr = [json.loads(json.dumps(r)) for r in rows]; mut_fn(rr)
        return compute(validate_records(rr, f"fixture {name}"))

    def need_a1_ns(res_n, tag):
        a1 = next(r for r in res_n["dtable"] if r[0] == "a1")
        need(a1[2].startswith("NOT SUPPORTED at bin level"), f"{tag}: a1 must be NOT SUPPORTED, got: {a1[2]}")

    def chk(res_n, arm, tag, want, forbid=()):
        """One fragment per arm; assert EVERY criterion status listed."""
        fs = frags(res_n, arm)
        need(len(fs) == 1, f"{tag}: {arm} must have exactly one fragment, got {fs}")
        for s in want:
            need(s in fs[0], f"{tag}: {arm} fragment must list {s!r}: {fs[0]}")
        for bad in forbid:
            need(bad not in fs[0], f"{tag}: {arm} fragment must not contain {bad!r}: {fs[0]}")

    def dbg(res_n, arm, tag):
        db, share = dominant_bucket(res_n["stats"][arm])
        print(f"debug {tag}: {arm} dominant bucket={db} share={share * 100.0:.1f}%")
        return db, share

    print("NEGATIVE CONTROL NC0 (synthetic control, not data): unmodified fixture")
    print_dt(res)

    # NC1: only SHIFTED fails (pair nh-dominated, 4-8 ranges overlap sefer).
    pair = ("sefer_thp2", "sefer_thp2_cache2g")

    res_nc1 = nc("NC1", lambda rr: per_arm(rr, pair, "4_8mib",
                lambda c: c.update(vmflags_nh=c["mappings"])))
    need_a1_ns(res_nc1, "NC1")
    for arm in pair:   # intended fail (NOT SHIFTED) + other criteria PASS
        chk(res_nc1, arm, "NC1", ("NOT SHIFTED", "OVERLAP", "dominant=4_8mib",
            "nh-dominated=YES", "dominant sub-8 MiB=YES", "shifted=NO"),
            ("not nh-dominated", "not sub-8", "carries only"))
    for arm in THP_ARMS:
        if arm not in pair:
            chk(res_nc1, arm, "NC1", ("not nh-dominated", "dominant=", "shifted=",
                "nh-dominated=", "dominant sub-8 MiB="))
    print("NEGATIVE CONTROL NC1 (synthetic control, not data): only SHIFTED fails")
    print_dt(res_nc1)

    # NC2: only nh fails (4-8 shifted disjointly, dominant, original nh).
    res_nc2 = nc("NC2", lambda rr: per_arm(rr, pair, "4_8mib",
                lambda c: c.update(rss_kib=c["rss_kib"] + 10_000_000)))
    for arm in pair:
        db, share = dbg(res_nc2, arm, "NC2")
        need(db == "4_8mib" and share >= A1_DOMINANT_SHARE,
             f"NC2: 4_8mib must stay dominant share >= {A1_DOMINANT_SHARE}, got {db} {share}")
    need_a1_ns(res_nc2, "NC2")
    for arm in pair:   # intended fail (nh) + others PASS (the shift is disjoint)
        chk(res_nc2, arm, "NC2", ("not nh-dominated", "dominant=4_8mib",
            "dominant sub-8 MiB=YES", "shifted=YES"))
    print("NEGATIVE CONTROL NC2 (synthetic control, not data): only nh criterion fails")
    print_dt(res_nc2)

    # NC3: only dominant fails (4-8 nh-dominated + disjoint, ge_16mib argmax).
    def _nc3(rr):
        per_arm(rr, pair, "4_8mib", lambda c: c.update(
            rss_kib=c["rss_kib"] + 10_000_000, vmflags_nh=c["mappings"]))
        # ge_16mib nh = mappings: the NEW dominant stays nh-dominated so
        # ONLY the dominant (not sub-8) criterion fails per pair arm.
        per_arm(rr, pair, "ge_16mib", lambda c: c.update(
            rss_kib=c["rss_kib"] + 100_000_000, vmflags_nh=c["mappings"]))
    res_nc3 = nc("NC3", _nc3)
    need_a1_ns(res_nc3, "NC3")
    for arm in pair:
        db, _share = dbg(res_nc3, arm, "NC3")
        need(db == "ge_16mib", f"NC3: ge_16mib must be argmax dominant, got {db}")
        chk(res_nc3, arm, "NC3", ("not sub-8", "ge_16mib", "dominant=ge_16mib",
                                  "nh-dominated=YES", "shifted=YES"))
    print("NEGATIVE CONTROL NC3 (synthetic control, not data): only dominant criterion fails")
    print_dt(res_nc3)


    # NC4 (synthetic control, not data): DIFFUSE non-THP Rss - equal bins give
    # top share 1/5 = 20% < 0.5 on EVERY thp arm: NO dominant bucket anywhere;
    # host madvise and all reps gap-ok: row e triggers on that cause ALONE
    # (per SS9: UNDECIDABLE -> NO-GO).
    def _nc4(rr):
        for b in BINS:
            per_arm(rr, THP_ARMS, b,
                    lambda c: c.update(rss_kib=5_000_000, anon_huge_kib=0))
    res_nc4 = nc("NC4", _nc4)
    e_nc4 = next(r for r in res_nc4["dtable"] if r[0] == "e")
    need(e_nc4[2].startswith("TRIGGERED") and "UNDECIDABLE" in e_nc4[2] and "NO-GO" in e_nc4[2],
         f"NC4: row e must TRIGGER with UNDECIDABLE -> NO-GO, got: {e_nc4[2]}")
    need("no dominant non-THP bucket" in e_nc4[3] and all(
             f"{arm}: no dominant bucket" in e_nc4[3] for arm in THP_ARMS),
         f"NC4: row e detail must name the cause and every thp arm: {e_nc4[3]}")
    for arm in THP_ARMS:
        db, share = dbg(res_nc4, arm, "NC4")
        need(db is None and abs(share - 0.20) < 1e-9,
             f"NC4: {arm} must have NO dominant bucket, top share ~20%, got {db} {share}")
    need_a1_ns(res_nc4, "NC4")
    for arm in THP_ARMS:
        chk(res_nc4, arm, "NC4", ("dominant=none", "carries only"))
    print("NEGATIVE CONTROL NC4 (synthetic control, not data): diffuse Rss, "
          "no dominant bucket -> row e TRIGGERED (UNDECIDABLE -> NO-GO)")
    print_dt(res_nc4)
    # (h) POSITIVE CONTROL (synthetic control, not data): shift 4-8 MiB Rss
    # disjointly for exactly A1_MIN_ARMS thp arms (nh*2 >= mappings holds too);
    # a1 must print SUPPORTED. Derived from the fixture, clearly labeled.
    pos_rows = [json.loads(json.dumps(r)) for r in rows]
    shifted = ("sefer_thp2", "sefer_thp2_cache2g")   # exactly A1_MIN_ARMS arms
    per_arm(pos_rows, shifted, "4_8mib", lambda c: c.update(
        rss_kib=c["rss_kib"] + 10_000_000, mappings=c["vmflags_nh"]))
    res4 = compute(validate_records(pos_rows, "fixture positive control"))
    a1_row4 = next(r for r in res4["dtable"] if r[0] == "a1")
    need("SUPPORTED at BIN level" in a1_row4[2],
         f"POSITIVE CONTROL failed: synthetically shifted data must produce a1 "
         f"SUPPORTED, got: {a1_row4[2]} | {a1_row4[3]}")
    n_hits = sum(1 for a in THP_ARMS
                 for f in frags(res4, a) if f.endswith(": SHIFTED"))
    need(n_hits == A1_MIN_ARMS,
         f"positive control must hit exactly A1_MIN_ARMS arms, hit {n_hits}")
    print(f"PASS POSITIVE CONTROL (synthetic control, not data): shifted dataset -> "
          f"a1 = {a1_row4[2]}")
    # (i) pack/verify round-trip + fail-closed negatives (selftest_pack).
    import p603_slot_tools as tools

    tools.selftest_pack(fixture_blob)
    print("P603 results digest selftest: PASS")


def main():
    ap = argparse.ArgumentParser(description="P603 results digest (stdlib-only)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--selftest", action="store_true")
    g.add_argument("--check", action="store_true")
    g.add_argument("--collect", metavar="DIR",
                   help="digest a collected workspace dir (diag.jsonl + manifest.json)")
    g.add_argument("--pack", metavar="DIR",
                   help="build results/p603-large_dense.tar.gz + manifest.json "
                        "from a collected dir")
    a = ap.parse_args()
    try:
        if a.selftest:
            selftest_mode()
        elif a.check:
            check_mode()
        elif a.collect:
            collect_mode(a.collect)
        elif a.pack:
            pack_mode(a.pack)
        else:
            run_mode()
    except (ValueError, KeyError, OSError, tarfile.TarError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
