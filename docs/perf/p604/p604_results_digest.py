#!/usr/bin/env python3
"""P604 results digest: dense `large_dense` THP residual — per-VMA
cross-table attribution (task #489).

Fail-closed, stdlib-only, no cargo, no judge runs. Reads ONLY the archived
slot evidence in `docs/perf/p604/results/`:

  p604-large_dense.tar.gz   (in-memory tar read; extracted to nothing)
  manifest.json             (archive bytes/sha256 + per-member bytes/sha256)

Archive and member sha256s are verified against the manifest BEFORE any
number is computed; any mismatch fails closed. Record fields: the REAL
P404/P603 shared fields (tail_phase_minflt, tail_census D1 bins, tail_rollup
with rss_gap_pct, tail_host_thp) PLUS the new P604 cross-table fields
(design §5, names fixed in advance): `tail_xtable` (sparse `cells` keyed
`<bin>|<class>|<THPeligible>` with vmas/rss_kib/anon_huge_kib and the
hg-only `hg_zero_ah` counter; `dual_flagged_vmas` scalar; fail-closed
`vma_order_valid` flag) and `tail_klist` (up to 16 example VMAs sorted by
non-THP Rss DESCENDING, ties by ascending start; NO address-order
requirement — address order stays mandatory ONLY for the per-VMA fold;
start/size are BYTES, rss fields KiB).
The P604-specific shapes mirror the runtime judge
(examples/g1_wild_judge/tail_diag.rs, which emits `vma_order_valid` and
`oracle_cells_match_bins` inside `tail_xtable` and `tail_klist` as a
SEPARATE top-level record key); the reference smaps parser lives in
p604_fixture.py.

Modes: default (verify archives, print GENERATED sections
`<!-- GENERATED:P604-DIGEST:<section> BEGIN/END -->`, write ONLY the
summary CSV `../P604_DENSE_THP_VMA_DETAIL_RESULTS_summary.csv` — while no
report exists yet, running this mode fails on the missing archives, so no
CSV is created), --collect DIR (digest a collected workspace dir written by
the slot's Normalize collect step — the mode the slot invokes as
`python3 -B -I -X utf8 docs/perf/p604/p604_results_digest.py --collect
"$OUT"`), --pack DIR (build results/p604-large_dense.tar.gz +
manifest.json via p604_slot_tools.pack), --check (byte-compare GENERATED
sections + CSV with the on-disk report/CSV; a missing report or CSV FAILS;
missing archives fail with a clear message), --selftest (the committed
fixture through the SAME validate/compute/render path plus fail-closed
negatives: wrong cell key, NaN, missing record, D6 null, D5 gap over 5%,
VMA order violation, cell-sum-vs-bins violation, corrupted archive/
manifest, and the §8 synthetic controls for EVERY outcome: hg-dominant,
none-dominant, nh-dominant, diffuse/tie, zero-base — plus threshold
reachability and the reference smaps parse).

Executable oracles (design §7, all fail-closed):
1. Σ over the cross-table cells (vmas, Rss, AnonHugePages) == Σ over the 5
   D1 bins of tail_census (the nh>hg priority rule makes the split unique).
2. rss_gap_pct <= 5% in EVERY rep (§7.2), else that rep is INVALID.
3. D6 enabled/defrag non-null in EVERY diagnostic record (§7.3).
4. VMA address order start >= prev_end fail-closed (§7.4/§5.3e).
5. dual_flagged_vmas published in every rep (§7.5).
6. NO timing oracle (§7.6): no ns_per_op, no clean/diag comparison, no
   cross-host ratio.

Preregistered decision rules (§8): DOMINANT_SHARE/MIN_ARMS and the single
dominant-class definition live in p604_digest_rules.py — preregistered at
implementation, before any P604 data.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import math
import pathlib
import statistics
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))   # -I strips it; needed for the rules import
from p604_digest_rules import (CLASSES, ELIGS, THP_ARMS, DOMINANT_SHARE,
                               MIN_ARMS, GAP_MAX_PCT, arm_dominant,
                               decision_table, fmt, parse_cell_key,
                               per_arm_dominants, reachability_report,
                               synthetic_stats_for, th11_share)
PERF = HERE.parent
ROOT = HERE.parents[2]
RESULTS = HERE / "results"
MANIFEST = RESULTS / "manifest.json"
ARCHIVE_NAME = "p604-large_dense.tar.gz"
ARCHIVE = RESULTS / ARCHIVE_NAME
REPORT = PERF / "P604_DENSE_THP_VMA_DETAIL_RESULTS.md"
CSV_OUT = PERF / "P604_DENSE_THP_VMA_DETAIL_RESULTS_summary.csv"
FIXTURE = HERE / "fixtures" / "p604_from_p404_large_dense.jsonl"

SCENARIO = "large_dense"
DIAG_REPS = 5
ARMS = ("sefer", "sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
        "sefer_stack_b", "mi")
BINS = ("lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib")
PHASES = ("initial_wave", "replacement_1000", "replacement_2000",
          "replacement_3000", "replacement_4000", "live_peak", "final_frees")
BIN_FIELDS = ("mappings", "rss_kib", "anon_huge_kib", "vmflags_hg", "vmflags_nh")
SECTION_ORDER = ("identity", "oracle_d5", "d6_host_mode", "xtable",
                 "klist", "decision_table")
MARK = "<!-- GENERATED:P604-DIGEST:%s %s -->"
CSV_HEADER = ("scenario", "arm", "host_mode", "d5_all_reps_ok",
              "slot_commit", "features", "host", "cpu", "n_reps",
              "d6_enabled_begin", "d6_defrag_begin",
              "dominant_class", "dominant_share_pct", "th11_share_pct",
              "dual_flagged_vmas_median", "gap_pct_max")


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


def med_min_max(vals, tag):
    for v in vals:
        fin(v, tag)
    return statistics.median(vals), min(vals), max(vals)


# ---------------------------------------------------------------------------
# Validation (the ONE production validator; fixtures go through it too)
# ---------------------------------------------------------------------------

def validate_records(rows, tag="records"):
    """Fail-closed structural validation over the shared P404/P603 fields
    AND the new P604 cross-table fields; runs the §7.1 cell-sum oracle per
    record; returns records keyed by (rep, arm)."""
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
            need(s_.get("enabled") is not None and s_.get("defrag") is not None,
                 f"{where}: tail_host_thp.{side} enabled/defrag null (§7.3)")
        # --- new P604 cross-table fields (§5) + §7.1 cell-sum oracle ---
        xt = r.get("tail_xtable")
        need(isinstance(xt, dict) and xt.get("label") == "live_peak",
             f"{where}: tail_xtable must exist at live_peak")
        cells = xt.get("cells")
        need(isinstance(cells, dict), f"{where}: tail_xtable.cells must be a dict")
        cell_sum = {"vmas": 0, "rss_kib": 0, "anon_huge_kib": 0}
        for ckey, cell in cells.items():
            b, cls, elig = parse_cell_key(ckey)   # fails closed on bad keys
            need(b in BINS, f"{where}: cell {ckey}: unknown bin {b!r}")
            need(isinstance(cell.get("vmas"), int) and cell["vmas"] > 0,
                 f"{where}: cell {ckey}: vmas must be positive (sparse emission)")
            for k in ("rss_kib", "anon_huge_kib"):
                need(isinstance(cell.get(k), int) and cell[k] >= 0,
                     f"{where}: cell {ckey}: {k} must be a non-negative int")
            need(cell["anon_huge_kib"] <= cell["rss_kib"],
                 f"{where}: cell {ckey}: AnonHugePages must not exceed Rss")
            if cls == "hg":
                need(isinstance(cell.get("hg_zero_ah"), int)
                     and cell["hg_zero_ah"] >= 0,
                     f"{where}: hg cell {ckey}: hg_zero_ah counter required")
                need(cell["hg_zero_ah"] <= cell["vmas"],
                     f"{where}: hg cell {ckey}: hg_zero_ah must not exceed vmas")
            else:
                need("hg_zero_ah" not in cell,
                     f"{where}: non-hg cell {ckey} must not carry hg_zero_ah")
            for k in cell_sum:
                cell_sum[k] += cell[k]
        bin_sum = {"vmas": sum(c["bins"][b]["mappings"] for b in BINS),
                   "rss_kib": sum(c["bins"][b]["rss_kib"] for b in BINS),
                   "anon_huge_kib": sum(c["bins"][b]["anon_huge_kib"] for b in BINS)}
        need(cell_sum == bin_sum,
             f"{where}: §7.1 oracle FAILED: Σ cells {cell_sum} != Σ D1 bins "
             f"{bin_sum} (nh>hg priority rule; rep INVALID)")
        need(xt.get("vma_order_valid") is True,
             f"{where}: vma_order_valid must be literally true (§5.3e/§7.4 "
             f"fail-closed address order: start >= prev_end, else rep "
             f"INVALID), got {xt.get('vma_order_valid')!r}")
        # Fail-closed judge oracle flags (tail_diag.rs): both must be present
        # AND literally true; a missing flag fails closed too (this schema has
        # no off-Linux records without xtable — it is always required).
        need("vma_order_valid" in xt,
             f"{where}: vma_order_valid missing (fail-closed: the judge must "
             "emit it)")
        need("oracle_cells_match_bins" in xt,
             f"{where}: oracle_cells_match_bins missing (fail-closed: the "
             "judge must emit it)")
        need(xt.get("oracle_cells_match_bins") is True,
             f"{where}: oracle_cells_match_bins must be literally true "
             f"(§7.1 per-bin cell sums == D1 bin totals), got "
             f"{xt.get('oracle_cells_match_bins')!r}")
        need(isinstance(xt.get("dual_flagged_vmas"), int)
             and xt["dual_flagged_vmas"] >= 0,
             f"{where}: dual_flagged_vmas scalar must be published (§7.5)")
        kl = r.get("tail_klist")
        need(isinstance(kl, dict) and kl.get("label") == "live_peak",
             f"{where}: tail_klist must exist at live_peak")
        ex = kl.get("examples")
        need(isinstance(ex, list) and len(ex) <= 16,
             f"{where}: tail_klist.examples must be a list of at most 16")
        prev = None   # (non-THP Rss, start) of the previous klist example
        for e in ex:
            for k in ("start", "size", "rss_kib", "anon_huge_kib"):
                need(isinstance(e.get(k), int) and e[k] >= 0,
                     f"{where}: klist field {k} must be a non-negative int")
            need(e.get("start_mod_2mib") == e["start"] % (2 << 20),
                 f"{where}: klist start_mod_2mib must equal start % 2 MiB (bytes)")
            need(e.get("size_mod_2mib") == e["size"] % (2 << 20),
                 f"{where}: klist size_mod_2mib must equal size % 2 MiB (bytes)")
            need(e.get("class") in CLASSES,
                 f"{where}: klist class must be one of {CLASSES}")
            need(e.get("thp_eligible") in ELIGS,
                 f"{where}: klist thp_eligible must be one of {ELIGS}")
            need(isinstance(e.get("prev_is_hg"), bool),
                 f"{where}: klist prev_is_hg must be bool (descriptive)")
            # K-list convention: non-THP Rss DESCENDING, ties by ascending
            # start. NO address-order requirement (the K list is a top-K by
            # Rss, so addresses are generally NOT ascending); the per-VMA
            # fold's start >= prev_end check remains the address oracle.
            nontp = e["rss_kib"] - e["anon_huge_kib"]
            if prev is not None:
                need(prev[0] > nontp or (prev[0] == nontp and prev[1] <= e["start"]),
                     f"{where}: klist must be sorted by non-THP Rss DESCENDING "
                     "(ties by ascending start); violated pair")
            prev = (nontp, e["start"])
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
        fail(f"no archived P604 slot yet: expected {relpath(manifest_path)} and "
             f"{relpath(archive_path)}; the slot has not run (--selftest works on "
             f"the fixtures in {relpath(HERE / 'fixtures')})")
    m = strict_json_loads(manifest_path.read_text(encoding="utf-8"), "manifest.json")
    need(m.get("slot") == "p604", "manifest slot must be p604")
    need(set(m.get("scenarios", {})) == {SCENARIO},
         f"manifest scenarios must be exactly [{SCENARIO}]")
    need(m.get("diag_repeats") == DIAG_REPS, "manifest diag_repeats must be 5")
    need(tuple(m.get("arms", ())) == ARMS, "manifest arms differ from the P604 arm set")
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

def arm_stats(by, arm):
    """Per-arm medians (min-max) over the 5 diagnostic reps: D1 size-bin cut,
    per-CLASS non-THP Rss (the §8 rule input), TH11 descriptor (hg cells with
    THPeligible=0), D5 gap, D6 host fields."""
    rl = [by[(r, arm)] for r in range(1, DIAG_REPS + 1)]
    st = {"arm": arm, "bins": {}, "classes": {}, "th11": (0.0, 0.0, 0.0),
          "gaps": [], "gap_ok": True, "d6": [], "dual": []}
    for b in BINS:
        cols = {}
        for k in BIN_FIELDS:
            cols[k] = med_min_max([r["tail_census"]["bins"][b][k] for r in rl],
                                  f"{arm}/{b}/{k}")
        cols["nonthp"] = med_min_max(
            [r["tail_census"]["bins"][b]["rss_kib"] - r["tail_census"]["bins"][b]["anon_huge_kib"]
             for r in rl], f"{arm}/{b}/nonthp")
        st["bins"][b] = cols
    # per-class median non-THP Rss: Σ(Rss−AH) over the cells of the class,
    # median over the 5 reps (the preregistered §8 rule input, KiB/KiB).
    for cls in CLASSES:
        vals = []
        for r in rl:
            vals.append(sum(c["rss_kib"] - c["anon_huge_kib"]
                            for key, c in r["tail_xtable"]["cells"].items()
                            if key.split("|")[1] == cls))
        st["classes"][cls] = med_min_max(vals, f"{arm}/class_{cls}")
    th11_vals = []
    for r in rl:
        th11_vals.append(sum(c["rss_kib"] - c["anon_huge_kib"]
                             for key, c in r["tail_xtable"]["cells"].items()
                             if key.split("|")[1] == "hg"
                             and key.split("|")[2] == "0"))
    st["th11"] = med_min_max(th11_vals, f"{arm}/th11")
    st["dual"] = med_min_max([r["tail_xtable"]["dual_flagged_vmas"] for r in rl],
                             f"{arm}/dual")
    st["n_cells"] = med_min_max([len(r["tail_xtable"]["cells"]) for r in rl],
                                f"{arm}/n_cells")
    st["n_klist"] = med_min_max([len(r["tail_klist"]["examples"]) for r in rl],
                                f"{arm}/n_klist")
    # Rendered K-list rows: the median rep (rep 3 of 1..5); descriptive only.
    st["klist_rows"] = by[(DIAG_REPS // 2 + 1, arm)]["tail_klist"]["examples"]
    for r in rl:
        ru = r["tail_rollup"]
        st["gaps"].append(ru["rss_gap_pct"])
        if ru["rss_gap_pct"] > GAP_MAX_PCT:
            st["gap_ok"] = False
        st["d6"].append((r["tail_host_thp"]["begin"].get("enabled"),
                         r["tail_host_thp"]["begin"].get("defrag")))
    st["gap_med"] = med_min_max(st["gaps"], f"{arm}/gap")
    st["nonthp_total"] = sum(st["classes"][c][0] for c in CLASSES)
    return st


def compute(by, identity=None):
    stats = {arm: arm_stats(by, arm) for arm in ARMS}
    all_gap_ok = all(stats[a]["gap_ok"] for a in ARMS)
    d6_vals = {v for arm in ARMS for v in stats[arm]["d6"]}
    need(len(d6_vals) == 1,
         f"D6 host mode differs across records/reps: {sorted(map(str, d6_vals))}")
    enabled, defrag = d6_vals.pop()
    need(enabled is not None and defrag is not None,
         "D6 host THP enabled/defrag is null in at least one record (§7.3)")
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
# Rendering (every share carries numerator and denominator inline)
# ---------------------------------------------------------------------------

def render(res, source_note):
    stats = res["stats"]
    sec = {}
    sec["identity"] = [
        f"- Data source: {source_note}",
        "- Arm set (design SS6): " + ", ".join(ARMS) + f"; diagnostic reps n={DIAG_REPS}; "
        "one host, one scenario (`large_dense`); `sefer` and `mi` are IN-SLOT so every "
        "comparison below is intra-run.",
        "- No timing oracle (SS7.6): no `ns_per_op`, no clean/diag comparison, no "
        "cross-host ratio is computed or published.",
        "- Oracles (SS7): Σ cells == Σ D1 bins (nh>hg priority), rss_gap_pct <= 5% in "
        "every rep, D6 enabled/defrag non-null, VMA address order start >= prev_end, "
        "dual_flagged_vmas published in every rep.",
        "- FIXTURE reminder: when the source is the fixture jsonl, everything below is "
        "fixture, not data; fixtures NEVER enter reports.",
    ]
    b = ["### D5 census-self-consistency oracle (SS7.2): rss_gap_pct <= 5% in EVERY rep, "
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
                  f"(all outcome rows print VOID).**"]
    sec["oracle_d5"] = b
    sec["d6_host_mode"] = [
        "### D6 host THP mode (SS7.3: enabled/defrag non-null in EVERY diagnostic record)",
        "",
        f"- bracket-selected mode `enabled={res['host_mode']}`, `defrag={res['defrag']}` "
        "(identical in every record's begin and end, else the digest failed closed above).",
        "- Address-order oracle (SS7.4): vma_order_valid is true in every record, "
        "else the record failed closed at validation.",
    ]
    b = ["### Per-VMA cross-table at `live_peak` per arm (medians over "
         f"{DIAG_REPS} diagnostic reps with min–max; non-THP Rss = Rss − "
         "AnonHugePages, KiB; key = D1 bin × class {hg, nh, none} × "
         "THPeligible {0, 1, unknown}, priority nh > hg; sparse cells)", ""]
    for arm in ARMS:
        st = stats[arm]
        dom, share, miss = arm_dominant(st)
        b.append(f"#### {arm} (dominant class: {dom if dom else 'none — ' + miss}; "
                 f"total non-THP Rss median {fmt(st['nonthp_total'])} KiB; "
                 f"dual-flagged hg+nh VMAs med {fmt(st['dual'][0])} "
                 f"({fmt(st['dual'][1])}–{fmt(st['dual'][2])}); cells med "
                 f"{fmt(st['n_cells'][0])}; K examples med {fmt(st['n_klist'][0])})")
        b.append("")
        b += ["| class | non-THP Rss med (min-max) KiB | share of non-THP Rss |",
              "|---|---:|---|"]
        for cls in CLASSES:
            m, lo, hi = st["classes"][cls]
            b.append(f"| {cls} | {fmt(m)} ({fmt(lo)}–{fmt(hi)}) | "
                     f"{pct(m, st['nonthp_total'])} |")
        b.append("")
        b.append(f"- TH11 descriptor (hg cells with THPeligible=0; NO threshold, "
                 f"design SS4): {fmt(st['th11'][0])} KiB = "
                 f"{pct(st['th11'][0], st['nonthp_total'])} of non-THP Rss")
        b.append("")
    sec["xtable"] = b
    b = ["### K example list (SS5 item 2: up to 16 largest non-THP VMAs per rep; "
         "sorted by non-THP Rss DESCENDING, ties by ascending start; "
         "start/size in BYTES, rss fields KiB; start/size % 2 MiB shown)", ""]
    for arm in ARMS:
        st = stats[arm]
        b.append(f"- {arm}: examples med {fmt(st['n_klist'][0])} "
                 f"({fmt(st['n_klist'][1])}–{fmt(st['n_klist'][2])}) per rep; "
                 f"rows of the median rep (rep {DIAG_REPS // 2 + 1}):")
        b += ["", "  | start (B) | size (B) | start % 2 MiB | size % 2 MiB | class | "
              "THPeligible | rss KiB | AH KiB | prev hg |",
              "  |---|---:|---:|---:|---|---|---:|---:|---|"]
        for e in st["klist_rows"]:
            b.append(f"  | {e['start']} | {e['size']} | {e['start_mod_2mib']} | "
                     f"{e['size_mod_2mib']} | {e['class']} | {e['thp_eligible']} | "
                     f"{e['rss_kib']} | {e['anon_huge_kib']} | {e['prev_is_hg']} |")
        b.append("")
    b += ["", "The K list is descriptive evidence for the tie/diffuse outcome "
          "(design SS8: attribution UNDECIDABLE -> read the per-arm top class "
          "and the K list descriptively; the threshold is NOT lowered post-hoc)."]
    sec["klist"] = b
    b = ["### Pre-registered decision table (design SS8, applied AUTOMATICALLY; "
         "rules preregistered at implementation, before any P604 data)", "",
         "| outcome | registered condition | verdict | computed condition detail |",
         "|---|---|---|---|"]
    for oid, cond, verdict, detail in res["dtable"]:
        b.append(f"| {oid} | {cond} | {verdict} | {detail} |")
    b += ["", f"Host mode for this evaluation: `{res['host_mode']}` (D6). "
          f"D5 oracle (SS7.2): {'PASS in every rep' if res['all_gap_ok'] else 'FAILED in ' + str(len(res['invalid_reps'])) + ' rep(s) -> attribution UNDECIDABLE'}. "
          f"Registered thresholds: DOMINANT_SHARE = {DOMINANT_SHARE}, MIN_ARMS = {MIN_ARMS} "
          "(majority rule; the exhaustive split gives an argmax floor of 1/3, "
          "so 0.5 is not trivially true).", "",
          "Liveness confound applies to every row (cached/non-live mappings "
          "counted; whole-process smaps pass)."]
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
        dom, share, _ = arm_dominant(st)
        w.writerow([SCENARIO, arm, res["host_mode"], st["gap_ok"],
                    ident["slot_commit"], ident["features"], ident["host"],
                    ident["cpu"], DIAG_REPS,
                    st["d6"][0][0], st["d6"][0][1],
                    dom or "", f"{share * 100.0:.2f}",
                    f"{th11_share(st) * 100.0:.2f}",
                    fmt(st["dual"][0]), max(st["gaps"])])
    return buf.getvalue()


def section_of(text, name):
    a = text.find(mbegin(name))
    b = text.find(mend(name))
    if a < 0 or b < 0 or b < a:
        return None
    return text[a + len(mbegin(name)):b]


def sections_match(text, sec):
    for name in sec:
        got = section_of(text, name)
        if got is None or got != "\n" + "\n".join(sec[name]) + "\n":
            return False, name
    return True, None


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------

def archive_identity(m):
    ident = m.get("identity") or {}
    return {k: ident.get(k) or "not-recorded"
            for k in ("slot_commit", "features", "host", "cpu")}


def run_mode():
    m, members, rows = verify_archives()
    by = validate_records(rows, "archive diag.jsonl")
    res = compute(by, identity=archive_identity(m))
    sec = render(res, f"archived slot {relpath(ARCHIVE)} (sha256 verified vs manifest)")
    print(render_all(sec), end="")
    CSV_OUT.write_bytes(csv_text(res).encode("utf-8"))
    print(f"wrote {relpath(CSV_OUT)} (report not written by this mode; paste the "
          f"GENERATED blocks above into {relpath(REPORT)} manually)")


def check_mode(manifest_path=MANIFEST, archive_path=ARCHIVE):
    m, members, rows = verify_archives(manifest_path, archive_path)
    by = validate_records(rows, "archive diag.jsonl")
    res = compute(by, identity=archive_identity(m))
    sec = render(res, f"archived slot {relpath(archive_path)} (sha256 verified vs manifest)")
    if not REPORT.exists():
        fail(f"--check: {relpath(REPORT)} does not exist yet (no P604 slot has run): "
             "nothing to byte-compare. This is the expected state before the slot "
             "runs; --selftest works on the fixtures")
    if not CSV_OUT.exists():
        fail(f"--check: {relpath(CSV_OUT)} does not exist; run the default mode "
             "first to generate it (a missing CSV FAILS --check)")
    text = REPORT.read_text(encoding="utf-8")
    ok, bad = sections_match(text, sec)
    need(ok, f"report GENERATED section does not byte-match regenerated content: {bad}")
    need(CSV_OUT.read_bytes() == csv_text(res).encode("utf-8"),
         "on-disk CSV does not match regenerated digest")
    for name in SECTION_ORDER:
        need(sec[name], "empty generated section " + name)
    print(f"archives verified against manifest (archive + member sha256s)")
    print(f"report GENERATED sections byte-match regenerated content: MATCH")
    print("GENERATED sections:", ", ".join(SECTION_ORDER))


def collect_mode(dirpath):
    """Digest a collected workspace dir (p604_slot_tools.py `collect` output:
    diag.jsonl + manifest.json). Verifies the manifest shape and the sha256
    of every recorded .stdout member, then runs the SAME production
    validate -> compute -> render path as --check/default."""
    d = pathlib.Path(dirpath)
    need(d.is_dir(), f"--collect: not a directory: {dirpath}")
    diag_path = d / "diag.jsonl"
    manifest_path = d / "manifest.json"
    need(diag_path.is_file(), f"--collect: missing {dirpath}/diag.jsonl")
    need(manifest_path.is_file(), f"--collect: missing {dirpath}/manifest.json")
    m = strict_json_loads(manifest_path.read_text(encoding="utf-8"), "manifest.json")
    need(m.get("slot") == "p604", "manifest slot must be p604")
    need(m.get("scenario") == SCENARIO, f"manifest scenario must be {SCENARIO}")
    need(tuple(m.get("arms", ())) == ARMS, "manifest arms differ from the P604 arm set")
    need(m.get("diag_reps") == DIAG_REPS, "manifest diag_reps must be 5")
    need(m.get("series") == "diag_only", "manifest series must be diag_only")
    ident = m.get("identity")
    need(isinstance(ident, dict) and ident.get("slot_commit") and ident.get("host"),
         "manifest identity must carry slot_commit and host")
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
             and name not in (".", ".."), f"{where}: unsafe file name")
        need(name.endswith(".stdout"), f"{where}: must reference a .stdout member")
        need(rec.get("rc") == 0, f"{where}: rc must be 0")
        blob = (d / name).read_bytes()
        need(sha(blob) == rec.get("sha256"), f"{name}: sha256 mismatch vs manifest")
    blob = diag_path.read_bytes()
    need(b"\r" not in blob, "diag.jsonl contains CR bytes")
    by = validate_records(parse_jsonl(blob, f"{dirpath}/diag.jsonl"),
                          f"{dirpath}/diag.jsonl")
    res = compute(by, identity=ident)
    sec = render(res, f"collected slot {dirpath} (diag.jsonl + manifest.json "
                      "sha256-verified)")
    for name in SECTION_ORDER:
        need(sec[name], "empty generated section " + name)
    print(render_all(sec), end="")


def pack_mode(dirpath):
    import p604_slot_tools as tools
    tools.pack_mode(dirpath)


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------

def selftest_mode():
    need(FIXTURE.exists(), f"fixture jsonl missing: {relpath(FIXTURE)}")
    fixture_blob = FIXTURE.read_bytes()
    need(b"\r" not in fixture_blob, "fixture file contains CR bytes")
    rows = parse_jsonl(fixture_blob, "fixture")
    by = validate_records(rows, "fixture")   # SAME production validator
    res = compute(by, identity={"slot_commit": "fixture", "features": "fixture",
                                "host": "fixture", "cpu": "fixture"})
    sec = render(res, f"FIXTURE {relpath(FIXTURE)} (real p404 records relabeled under "
                      f"the P604 arms + synthetic tail_xtable/tail_klist; "
                      f"fixture, not data)")
    text = render_all(sec)
    need("fixture, not data" in text, "fixture provenance banner missing from output")
    ok, bad = sections_match(text, sec)
    need(ok, "self-consistency: regenerated sections must match their own rendering")
    print("PASS fixture validates through the production validate/compute/render path")
    sec_b = render(compute(validate_records(parse_jsonl(fixture_blob, "fixture"),
                                            "fixture")), "x")
    need(all(sec_b[k] == sec[k] for k in SECTION_ORDER if k != "identity"),
         "determinism: non-identity sections must be byte-identical")
    print("PASS compute/render deterministic (all non-identity sections byte-identical)")

    # --- fail-closed negatives -------------------------------------------
    def neg(mut, what):
        rr = json.loads(json.dumps(rows))
        mut(rr)
        try:
            compute(validate_records(rr, "fixture " + what))
        except ValueError:
            return
        fail(what + " must fail closed")

    def _bad_cell(rr):
        next(r for r in rr if r["arm"] == "mi" and r["rep"] == 1)[
            "tail_xtable"]["cells"]["4_8mib|bogus|0"] = {
                "vmas": 1, "rss_kib": 1, "anon_huge_kib": 0}

    neg(_bad_cell, "bad cell key (unknown class)")
    print("PASS wrong cell key (unknown class): hard error, no output")

    def _nan(rr):
        next(r for r in rr if r["arm"] == "mi" and r["rep"] == 1)[
            "tail_rollup"]["rss_gap_pct"] = float("nan")

    neg(_nan, "NaN")
    print("PASS injected NaN in one rollup cell: hard error (ValueError), no output")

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
    print("PASS null D6 enabled in one record: fails closed (§7.3)")

    def _order(rr):
        next(r for r in rr if r["arm"] == "sefer_thp2" and r["rep"] == 1)[
            "tail_xtable"]["vma_order_valid"] = False

    neg(_order, "vma-order-invalid")
    print("PASS vma_order_valid=false in one record: fails closed (§7.4/§5.3e)")

    def _oracle(rr):
        next(r for r in rr if r["arm"] == "sefer_thp2" and r["rep"] == 1)[
            "tail_xtable"]["oracle_cells_match_bins"] = False

    neg(_oracle, "oracle-cells-match-bins-false")
    print("PASS oracle_cells_match_bins=false in one record: fails closed")

    def _oracle_missing(rr):
        next(r for r in rr if r["arm"] == "sefer_thp2" and r["rep"] == 1)[
            "tail_xtable"].pop("oracle_cells_match_bins")

    neg(_oracle_missing, "oracle-cells-match-bins-missing")
    print("PASS oracle_cells_match_bins missing entirely: fails closed")

    def _vacuum_mod(rr):
        # start 0x7f0000100000: % 2048 == 0 but % (2<<20) == 1048576; a
        # start_mod_2mib of 0 proves the mods were computed % 2048 -> fail.
        e = next(r for r in rr if r["arm"] == "sefer_thp2"
                 and r["rep"] == 1)["tail_klist"]["examples"][0]
        e["start"] = 0x7F0000100000
        e["start_mod_2mib"] = 0

    neg(_vacuum_mod, "vacuum-units-start-mod-2048-basis")
    print("PASS vacuum units: start_mod_2mib=0 for start 0x7f0000100000 "
          "(%2048==0, %2MiB==1048576) is rejected (mods must be % 2<<20)")

    def _sums(rr):
        # bump one cell's rss WITHOUT touching the census bins: §7.1 must fail.
        r = next(r for r in rr if r["arm"] == "sefer_thp2" and r["rep"] == 1)
        next(iter(r["tail_xtable"]["cells"].values()))["rss_kib"] += 4096

    neg(_sums, "cell-sum-violation")
    print("PASS cell rss bumped without the census bins: §7.1 sum oracle fails closed")

    def _klist_sort(rr):
        # Positive first: the committed fixture K-list is judge-shaped
        # (non-THP Rss DESCENDING at generally non-ascending addresses) and
        # passed validate_records above.
        e0 = next(r for r in rows if len(r["tail_klist"]["examples"]) >= 2)
        ex = e0["tail_klist"]["examples"]
        need(ex[0]["rss_kib"] - ex[0]["anon_huge_kib"]
             >= ex[-1]["rss_kib"] - ex[-1]["anon_huge_kib"],
             "fixture klist must be Rss-descending")
        # Negative: break the Rss-sort invariant -> validate_records fails.
        t = next(r for r in rr if len(r["tail_klist"]["examples"]) >= 2)
        t["tail_klist"]["examples"].reverse()

    neg(_klist_sort, "klist-rss-sort-violation")
    print("PASS klist convention: Rss-DESCENDING fixture K-list passes; "
          "reversed (Rss-ascending) K-list fails closed (issue 1)")

    # --- D5 gap failure path ----------------------------------------------
    gap_rows = [json.loads(json.dumps(r)) for r in rows]
    t = next(r for r in gap_rows if r["arm"] == "sefer_thp2_cache2g" and r["rep"] == 2)
    t["tail_rollup"]["rss_gap_pct"] = 7.5
    t["tail_rollup"]["rss_gap_over_5pct"] = True
    res_gap = compute(validate_records(gap_rows, "fixture gap"))
    need(not res_gap["all_gap_ok"] and ("sefer_thp2_cache2g", 2) in res_gap["invalid_reps"],
         "gap over 5% must mark that rep INVALID")
    for oid, _c, verdict, detail in res_gap["dtable"]:
        need(verdict.startswith("VOID") and
             "void: D5 oracle failed in rep 2 of arm sefer_thp2_cache2g" in detail,
             f"D5 failure must VOID outcome {oid}, got: {verdict}")
    print("PASS rss_gap_pct=7.5% in one rep: rep INVALID, every outcome row VOID (§7.2)")

    # --- §8 SYNTHETIC CONTROLS (synthetic control, not data) ---------------
    print("§8 controls (synthetic control, not data): reachability of every outcome")
    for name, doms, want in reachability_report():
        st = synthetic_stats_for(doms)
        dt = decision_table(st, "madvise", True, [], GAP_MAX_PCT)
        need(any(v.startswith(want) for _o, _c, v, _d in dt),
             f"reachability {name}: expected verdict {want!r}, got "
             f"{[v for _o, _c, v, _d in dt]}")
        print(f"  PASS {name} -> {want}")
    need(DOMINANT_SHARE > 1.0 / 3.0,
         "DOMINANT_SHARE must sit strictly above the exhaustive-split argmax floor 1/3")
    print(f"  PASS threshold reachability: DOMINANT_SHARE={DOMINANT_SHARE} > 1/3 "
          "argmax floor (not trivially true) and reachable at share 0.6 "
          "(synthetic_stats_for default)")

    def rebuild_cells(rr, arms, scheme):
        """Rebuild every controlled record's cells per bin into up-to-3
        class cells (elig '1' for hg, 'unknown' otherwise) so each class
        carries exactly `scheme` of the bin's non-THP Rss; the census bins'
        AnonHugePages are zeroed for the controlled arms so non-THP == Rss
        and the §7.1 sum oracle still holds exactly (synthetic control,
        not data). Unspecified classes split the remaining fraction equally."""
        for r in rr:
            if r["arm"] not in arms:
                continue
            cells = r["tail_xtable"]["cells"]
            weights = dict(scheme)
            rest_classes = [c for c in CLASSES if c not in weights]
            rest = 1.0 - sum(weights.values())
            for c in rest_classes:
                weights[c] = rest / max(1, len(rest_classes))
            for b in BINS:
                v = r["tail_census"]["bins"][b]
                for k in [k for k in cells if k.startswith(b + "|")]:
                    del cells[k]
                if v["mappings"] == 0 and v["rss_kib"] == 0:
                    continue
                v["anon_huge_kib"] = 0
                # an exact 50/50 tie needs an even Rss total per bin (the
                # rule is >= semantics; an odd total cannot be a tie).
                if (len([c for c in CLASSES if weights[c] > 0]) == 2
                        and abs(weights[CLASSES[0]] - weights[CLASSES[1]]) < 1e-9
                        and v["rss_kib"] % 2 == 1):
                    v["rss_kib"] += 1
                alloc = {}
                assigned = 0
                weighted = [c for c in CLASSES if weights[c] > 0]
                for i, c in enumerate(weighted):
                    if i == len(weighted) - 1:
                        alloc[c] = 1.0 - sum(alloc.values())
                    else:
                        alloc[c] = weights[c]
                top = weighted[0]
                made = {}
                for c in weighted:
                    made[c] = [int(v["mappings"] * alloc[c]),
                               int(v["rss_kib"] * alloc[c])]
                # distribute the integer remainder round-robin so equal
                # weights stay equal (never push a share across the 0.5
                # boundary by rounding); every value stays non-negative.
                for field_idx, total in ((0, v["mappings"]), (1, v["rss_kib"])):
                    rem = total - sum(m_[field_idx] for m_ in made.values())
                    i = 0
                    n = len(weighted)
                    while rem > 0:
                        made[weighted[i % n]][field_idx] += 1
                        rem -= 1
                        i += 1
                # sparse emission: a cell needs vmas >= 1; a zero-vma slice
                # gives its Rss back to the top-weight class BEFORE the
                # cells are built.
                for c in weighted:
                    if c != top and made[c][0] <= 0:
                        made[top][1] += made[c][1]
                        made[c][1] = 0
                for c in weighted:
                    if made[c][0] <= 0:
                        continue
                    key = f"{b}|{c}|{'1' if c == 'hg' else 'unknown'}"
                    cell = {"vmas": made[c][0], "rss_kib": made[c][1],
                            "anon_huge_kib": 0}
                    if c == "hg":
                        cell["hg_zero_ah"] = cell["vmas"]
                    cells[key] = cell

    def control(arms, scheme, tag):
        rr = json.loads(json.dumps(rows))
        rebuild_cells(rr, arms, scheme)
        return compute(validate_records(rr, "fixture " + tag))

    TWO = ("sefer_thp2", "sefer_thp2_cache2g")
    ONE = ("sefer_thp2",)

    def outcome_of(dt):
        for oid, _c, verdict, _d in dt:
            if verdict.startswith("TRIGGERED"):
                return oid, verdict
        return None, "no outcome triggered"

    for cls in ("none", "hg", "nh"):
        # background: diffuse on ALL thp arms so ONLY the controlled two
        # arms carry a dominant class (outcomes stay mutually exclusive).
        rr2 = json.loads(json.dumps(rows))
        rebuild_cells(rr2, set(THP_ARMS), {c: 1.0 / 3.0 for c in CLASSES})
        rebuild_cells(rr2, set(TWO), {cls: 0.6})
        dt2 = compute(validate_records(rr2, f"fixture {cls}-dominant-2-arms"))
        oid, verdict = outcome_of(dt2["dtable"])
        need(oid == f"{cls}-dominant" and verdict.startswith("TRIGGERED"),
             f"{cls}-dominant positive control: got {oid} {verdict}")
        print(f"PASS {cls}-dominant POSITIVE control (2/4 arms at 60%): "
              f"{verdict}")
        # background: diffuse on ALL thp arms (no dominant anywhere), then
        # exactly ONE arm at 60% cls -> cls supports on 1/4 only.
        rr1 = json.loads(json.dumps(rows))
        rebuild_cells(rr1, set(THP_ARMS), {c: 1.0 / 3.0 for c in CLASSES})
        rebuild_cells(rr1, set(ONE), {cls: 0.6})
        dt1 = compute(validate_records(rr1, f"fixture {cls}-dominant-1-arm"))
        row1 = next(r for r in dt1["dtable"] if r[0] == f"{cls}-dominant")
        need(not row1[2].startswith("TRIGGERED"),
             f"{cls}-dominant negative control (1/4 arms < MIN_ARMS="
             f"{MIN_ARMS}) must NOT trigger, got {row1[2]}")
        need(f"{cls} supports on 1/4" in row1[2],
             f"{cls} NOT-TRIGGERED verdict must state the 1/4 count: {row1[2]}")
        print(f"PASS {cls}-dominant NEGATIVE control (1/4 arms < MIN_ARMS): "
              f"NOT TRIGGERED ({cls} supports on 1/4)")
    # diffuse: equal thirds on every thp arm -> no dominant anywhere.
    dt_d = control(set(THP_ARMS), {c: 1.0 / 3.0 for c in CLASSES}, "diffuse")
    oid, verdict = outcome_of(dt_d["dtable"])
    need(oid == "tie-diffuse" and "UNDECIDABLE" in verdict,
         f"diffuse control must be UNDECIDABLE, got {oid} {verdict}")
    for arm in THP_ARMS:
        d, share, miss = arm_dominant(dt_d["stats"][arm])
        need(d is None and abs(share - 1.0 / 3.0) < 0.001,
             f"diffuse: {arm} must have no dominant, top share ~33.3%, "
             f"got {d} {share}")
    print(f"PASS diffuse control (equal thirds, top share 33.3% < 50%): "
          f"{verdict}")
    # tie: exact 0.50/0.50 hg/nh on two arms.
    rr_t = json.loads(json.dumps(rows))
    rebuild_cells(rr_t, set(THP_ARMS), {c: 1.0 / 3.0 for c in CLASSES})
    rebuild_cells(rr_t, set(TWO), {"hg": 0.5, "nh": 0.5})
    dt_t = compute(validate_records(rr_t, "fixture tie"))
    oid, verdict = outcome_of(dt_t["dtable"])
    need(oid == "tie-diffuse" and "UNDECIDABLE" in verdict,
         f"tie control must be UNDECIDABLE, got {oid} {verdict}")
    for arm in TWO:
        d, _s, miss = arm_dominant(dt_t["stats"][arm])
        need(d is None and "tie" in miss,
             f"tie: {arm} must record the tie branch, got {d!r} {miss!r}")
    print(f"PASS tie control (exact 0.50/0.50 on 2 arms): tie branch -> "
          f"{verdict}")
    # zero-base: every cell's AnonHugePages == Rss on two arms -> Σ(Rss−AH)=0,
    # the arm supports NO outcome; the slot stays UNDECIDABLE.
    rr = json.loads(json.dumps(rows))
    rebuild_cells(rr, set(THP_ARMS) - set(TWO), {c: 1.0 / 3.0 for c in CLASSES})
    for r in rr:
        if r["arm"] not in TWO:
            continue
        for cell in r["tail_xtable"]["cells"].values():
            cell["anon_huge_kib"] = cell["rss_kib"]
        for b in BINS:
            r["tail_census"]["bins"][b]["anon_huge_kib"] = \
                r["tail_census"]["bins"][b]["rss_kib"]
    dt_z = compute(validate_records(rr, "fixture zero-base"))
    oid, verdict = outcome_of(dt_z["dtable"])
    need(oid == "tie-diffuse" and "UNDECIDABLE" in verdict,
         f"zero-base control must be UNDECIDABLE, got {oid} {verdict}")
    for arm in TWO:
        d, _s, miss = arm_dominant(dt_z["stats"][arm])
        need(d is None and "zero non-THP Rss" in miss,
             f"zero-base: {arm} miss reason must name zero base, got {miss!r}")
    print(f"PASS zero-base control (Σ(Rss−AH)=0 on 2 arms): arms support NO "
          f"outcome -> {verdict}")
    # TH11 positive (descriptive): hg cells with THPeligible=0 present and
    # printed; hg_zero_ah counter exposed (§8 control list).
    rr = json.loads(json.dumps(rows))
    for r in rr:
        if r["arm"] == "sefer_thp2":
            for k in list(r["tail_xtable"]["cells"]):
                if k.split("|")[1] == "hg":
                    c = r["tail_xtable"]["cells"].pop(k)
                    c["hg_zero_ah"] = c["vmas"] if c["anon_huge_kib"] == 0 else 0
                    r["tail_xtable"]["cells"][k.rsplit("|", 1)[0] + "|0"] = c
    dt_h = compute(validate_records(rr, "fixture th11"))
    share = th11_share(dt_h["stats"]["sefer_thp2"])
    need(share > 0.99,
         f"TH11 control: elig=0 hg share must be ~100%, got {share}")
    txt_h = render_all(render(dt_h, "x"))
    need("TH11 descriptor" in txt_h and "100.00%" in txt_h,
         "TH11 share must be printed descriptively")
    print(f"PASS TH11 control: hg cells with THPeligible=0 printed descriptively "
          f"(share {share * 100.0:.1f}%, NO threshold)")
    # reference smaps parse (committed real-format example).
    import p604_fixture as fx
    vmas, special, file_backed = fx.parse_smaps_reference(
        (HERE / "fixtures" / "smaps_example.txt").read_text(encoding="utf-8"))
    xt = fx.build_xtable(vmas)
    want = fx.expected_example_xtable()
    need({**xt, "named_special": special, "file_backed": file_backed} == want,
         f"reference smaps parse mismatch: {xt} != {want}")
    # excluded categories: cells + excluded == ALL VMAs (review issue 6).
    need(sum(c["rss_kib"] for c in xt["cells"].values()) + special["rss_kib"]
         + file_backed["rss_kib"] == sum(v["rss_kib"] for v in vmas),
         "reference smaps: cells + excluded categories != all VMA rss")
    print("PASS reference smaps parse: real-format example -> expected "
          "cross-table + excluded counters (nh priority at both flags, "
          "THPeligible {0,1,unknown}, cell sums, cells + excluded = all VMAs)")
    # pack/verify round-trip + fail-closed negatives (corrupted archive and
    # manifest both fail).
    import p604_slot_tools as tools
    tools.selftest_pack(fixture_blob)
    print("P604 results digest selftest: PASS")


def main():
    ap = argparse.ArgumentParser(description="P604 results digest (stdlib-only)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--selftest", action="store_true")
    g.add_argument("--check", action="store_true")
    g.add_argument("--collect", metavar="DIR",
                   help="digest a collected workspace dir (diag.jsonl + manifest.json)")
    g.add_argument("--pack", metavar="DIR",
                   help="build results/p604-large_dense.tar.gz + manifest.json "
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
