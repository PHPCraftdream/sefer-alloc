#!/usr/bin/env python3
"""P606 slot-2 results digest: mechanism diagnostic cross-table (P604 machinery).

Fail-closed, stdlib-only, no cargo, no judge runs. The GENERATED sections
implement the verdict rules of
docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md SS7.2 (slot contract),
SS8(c)/(d) (mechanism + H1 rules), SS9 (outcome 5) and SS14 (synthetic
controls); the rule constants and verdict functions live ONLY in
docs/perf/p606/p606_mech_rules.py (imported, never restated) and the
journal/collect/pack/verify machinery ONLY in docs/perf/p606/p606_s2_tools.py
(imported for the collect/pack/verify-packed helpers and archive negatives).
The section/validator/oracle structure is deliberately the P604 shape
(docs/perf/p604/p604_results_digest.py, frozen, read-only): identity, oracle
block (D5 gap gate, D6 host THP non-null, run-order oracle, SS7.1 Sigma-cells
cell-sum-vs-census oracle, VMA-order flag), per-arm cross-table
(class {hg,nh,none} x THPeligible medians with min-max, non-THP Rss), K-list
of the median rep, decision table, CSV summary.

Record shape (matches p606_s2_tools.collect and fixtures_s2/README.md):
scenario large_dense, one JSON line per run, label p606s2_<arm>_rep<k>,
tail_census (5 D1 bins), tail_rollup (rss_kib + rss_gap_pct), tail_host_thp
(begin/end enabled/defrag non-null), tail_xtable (sparse cells keyed
<bin>|<class>|<elig> with vmas/rss_kib/anon_huge_kib, hg-only hg_zero_ah,
dual_flagged_vmas, fail-closed vma_order_valid + oracle_cells_match_bins
flags), tail_klist (up to 16 examples, non-THP Rss DESCENDING, byte mods).

Share definition (rule (c) condition 2), fixed by the documented fixture
magnitudes (fixtures_s2/README.md: pass control "32768 KiB at ~5% share",
fail control "~100%"): the AnonHugePages-backed portion of hg cells is
THP-covered memory, NOT residual, so the share denominator is the whole
cross-table Rss pool:

    none_share = (class-none non-THP Rss) / (Sum of ALL cell rss_kib)

Under this definition the pass control lands at 1/21 ~= 4.76% (<= 0.10) and
the fail control at 100% (> 0.10), exactly as documented; the base and
p256k arms sit at ~99.99%. The share is computed per rep and the MEDIAN of
the per-rep shares is the rule-(c) input (same median-over-reps discipline
as every other quantity in this digest).

Modes:
  --collect DIR   digest a raw slot OUT dir (the p606_slot2.yml contract:
                  `python3 -B -I -X utf8 docs/perf/p606/p606_s2_digest.py
                  --collect "$OUT"` writes the digest to stdout, redirected
                  to $OUT/digest.txt). Verifies the 20-run journal order
                  exactly, re-verifies every recorded stdout sha256 against
                  manifest.json BEFORE any number is read, then runs the full
                  record-shape/oracle validation. Malformed record => abort
                  nonzero, never tolerated.
  --pack DIR      pack a collected dir via p606_s2_tools.pack into
                  results_s2/ and then digest the PACKED layout (archive +
                  manifest + sidecars sha256 verified before any number).
  (default)       digest docs/perf/p606/results_s2/ if present; if absent,
                  print a short fail-closed "no results yet; slot not run"
                  notice and exit nonzero. Numbers are never fabricated.
  --check         verify a committed results_s2 archive end-to-end (sha256,
                  manifest membership, journal order, oracles) WITHOUT
                  emitting the full digest; report PASS/FAIL.
  --selftest      self-contained, writes ONLY into a tempfile directory:
                  fixture round-trip through the SAME production pipeline,
                  synthetic controls, decision-table selftests via
                  p606_mech_rules, archive negatives, record-shape negatives;
                  verifies at the end that the real results_s2 files and the
                  summary CSV are sha256-identical before/after (a selftest
                  must never write into real results).

Fixture/synthetic content NEVER appears in the GENERATED data sections or
the CSV: those sections are rendered from numbers only, and the selftest
asserts the fixture banners are absent from every GENERATED section.
"""

from __future__ import annotations
import argparse
import csv as csvmod
import hashlib
import io
import json
import math
import os
import pathlib
import statistics
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)   # -I strips it; needed for the same-dir imports

# FROZEN single sources of truth (imported, never restated).
import p606_mech_rules as rules   # noqa: E402  rule (c)/(d) constants + verdicts
import p606_s2_tools as tools     # noqa: E402  journal/collect/pack/verify
import p606_s2_oracles as orc     # noqa: E402  record-shape/journal-order oracles

# Re-exported oracle helpers (single definition lives in p606_s2_oracles.py;
# the digest and its selftest use the SAME production validator/statistics).
from p606_s2_oracles import (  # noqa: E402,F401
    SCENARIO, ARMS, REPS, BINS, BIN_FIELDS, CLASSES, ELIGS, GAP_MAX_PCT,
    PHASES, LABEL_PREFIX,
    fail, need, fin, fmt, med_min_max, no_dup, strict_json_loads, parse_jsonl,
    sha_hex, label_for, validate_rows, arm_stats, zone_fields,
    _strip_fixture_keys)


SECTIONS = ("identity", "oracles", "xtable", "klist", "decision_table", "csv")
MARK = "<!-- GENERATED:P606-S2:%s %s -->"
RESULTS_DIR = tools.RESULTS_DIR        # docs/perf/p606/results_s2
ARCHIVE_NAME = tools.ARCHIVE_NAME      # p606s2-large_dense.tar.gz
MANIFEST_NAME = "manifest.json"
CSV_OUT = os.path.join(HERE, "P606_S2_MECH_summary.csv")
FIXTURES_DIR = tools.FIXTURES_DIR
# Synthetic INTERMEDIATE-zone control (design SS8(d)): class-none medians
# strictly between the rule-(c) ceiling 65536 KiB and the refutation floor
# 281072 KiB; labeled synthetic in the selftest, never data.
ZONE_NONE_KIB = [140000, 145000, 150000, 155000, 160000]
ZONE_VARIANT = "p606_u256k_zone"       # selftest-only synthetic variant name


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def mbegin(s):
    return MARK % (s, "BEGIN")


def mend(s):
    return MARK % (s, "END")



# ---------------------------------------------------------------------------
# compute: cross-record oracles + frozen rule (c)/(d) verdicts
# ---------------------------------------------------------------------------
def compute(ordered, identity=None):
    """Run the oracles that span records (D6 consistency) and the frozen
    rule (c)/(d) verdicts via p606_mech_rules (imported, never restated)."""
    stats = {}
    for arm in ARMS:
        stats[arm] = arm_stats([r for r in ordered if r["arm"] == arm], arm)
    need(all(s["gap_ok"] for s in stats.values()),
         "D5 gate failed in at least one rep (compute must not be reached)")
    d6_vals = {v for arm in ARMS for v in stats[arm]["d6"]}
    need(len(d6_vals) == 1,
         f"D6 host mode differs across records/reps: {sorted(map(str, d6_vals))}")
    enabled, defrag = next(iter(d6_vals))
    need(enabled is not None and defrag is not None,
         "D6 host THP enabled/defrag is null (SS7.3)")
    # Rule (c) per arm (frozen thresholds + classify_none from p606_mech_rules).
    rule_c = {arm: rules.classify_none(stats[arm]["none"][0],
                                       stats[arm]["none_share"][0])
              for arm in ARMS}
    # Rule (d): p256k geometry band against the base arm, then the H1 verdict
    # with outcome-5 priority (OUTCOME_5_GEOMETRY_WRONG whenever p256k is
    # out_of_band, regardless of the u256k result — p606_mech_rules.h1_verdict).
    base = stats["sefer_stack_b"]
    p256k = stats["p606_p256k"]
    p256k_class = rules.classify_p256k(
        p256k["none"][0], p256k["none"][1], p256k["none"][2],
        base["none"][0], base["none"][1], base["none"][2])
    u = stats["p606_u256k"]
    h1 = rules.h1_verdict(u["none"][0], u["none_share"][0],
                          rule_c["p606_u256k"] == "pass", p256k_class)
    return {"stats": stats, "rule_c": rule_c, "p256k_class": p256k_class,
            "h1": h1, "enabled": enabled, "defrag": defrag,
            "identity": identity or {"slot_commit": "not-recorded",
                                     "features": "not-recorded",
                                     "host": "not-recorded", "cpu": "not-recorded"}}


# ---------------------------------------------------------------------------
# Rendering (GENERATED sections; numbers only — no fixture/synthetic text)
# ---------------------------------------------------------------------------
def _identity_lines(res, source_note):
    ident = res["identity"]
    return [
        f"- Data source: {source_note}",
        f"- slot_commit: {ident.get('slot_commit', 'not-recorded')}; features: "
        f"{ident.get('features', 'not-recorded')}; host: "
        f"{ident.get('host', 'not-recorded')}; cpu: {ident.get('cpu', 'not-recorded')}",
        f"- Arm set (design SS7.2, frozen in p606_mech_rules.SLOT2_ARMS): "
        f"{', '.join(ARMS)}; diagnostic reps n={REPS}; one host, one scenario "
        f"(`{SCENARIO}`); journal order = cyclic rotation by (rep-1) "
        f"(p606_mech_rules.journal_order), labels {LABEL_PREFIX}_<arm>_rep<k>.",
        "- Diag-only slot: no timing oracle — no ns_per_op claim, no clean/diag "
        "comparison, no cross-host ratio is computed or published.",
        "- Oracles: 20-run journal order, D5 rss_gap_pct <= 5% in every rep, D6 "
        "enabled/defrag non-null in every record, SS7.1 Sigma cells == Sigma "
        "census bins per record, VMA order flag literally true in every record.",
        "- Rule constants are imported from p606_mech_rules.py (frozen before "
        "data); this digest never restates them.",
    ]


def _oracle_lines(res):
    stats = res["stats"]
    out = ["### Oracles (all fail-closed; any failure aborts the digest)", ""]
    out += ["#### D5 census-self-consistency (rss_gap_pct <= 5% in EVERY rep)", "",
            "| arm | gap_pct per rep | median (min-max) | all reps <= 5% |",
            "|---|---|---|---|"]
    for arm in ARMS:
        st = stats[arm]
        per = ", ".join(f"rep{i + 1}={g}" for i, g in enumerate(st["gaps"]))
        m, lo, hi = st["gap_med"]
        out.append(f"| {arm} | {per} | {fmt(m)} ({fmt(lo)}-{fmt(hi)}) | "
                   f"{'YES' if st['gap_ok'] else 'NO'} |")
    out += ["", f"#### D6 host THP mode (enabled/defrag non-null in every record)",
            "",
            f"- bracket-selected mode `enabled={res['enabled']}`, "
            f"`defrag={res['defrag']}` (identical in every record's begin and "
            "end, else the digest failed closed).",
            "- VMA-order oracle: vma_order_valid literally true in every record, "
            "else the record failed closed at validation.",
            "- SS7.1 Sigma-cells oracle: per-record Sum(cross-table cells) == "
            "Sum(census bins) for vmas/rss_kib/anon_huge_kib, verified for all "
            "20 records.",
            "- Run-order oracle: the 20 records match "
            "p606_mech_rules.journal_order() exactly (cyclic rotation by "
            "(rep-1), labels p606s2_<arm>_rep<k>).", ""]
    return out


def _xtable_lines(res):
    out = ["### Per-VMA cross-table at `live_peak` per arm (medians over "
           f"{REPS} diagnostic reps with min-max; non-THP Rss = Rss - "
           "AnonHugePages, KiB; groups = class {hg, nh, none} x THPeligible "
           "{0, 1, unknown}; sparse groups absent in a rep count 0)", ""]
    for arm in ARMS:
        st = res["stats"][arm]
        m, lo, hi = st["nonthp_total"]
        out.append(f"#### {arm} (total non-THP Rss median {fmt(m)} KiB "
                   f"({fmt(lo)}-{fmt(hi)}); dual-flagged hg+nh VMAs med "
                   f"{fmt(st['dual'][0])}; K examples med {fmt(st['n_klist'][0])})")
        out += ["", "| group (class|elig) | non-THP Rss med (min-max) KiB |", "|---|---:|"]
        for g, (gm, glo, ghi) in st["groups"].items():
            out.append(f"| {g} | {fmt(gm)} ({fmt(glo)}-{fmt(ghi)}) |")
        nm, nlo, nhi = st["none"]
        sm, slo, shi = st["none_share"]
        out += ["", f"- class-none non-THP Rss median {fmt(nm)} KiB "
                f"({fmt(nlo)}-{fmt(nhi)}); none share of the Rss pool median "
                f"{fmt(sm)} ({fmt(slo)}-{fmt(shi)}) — the rule-(c) inputs.", ""]
    return out


def _klist_lines(res):
    out = ["### K example list (up to 16 largest non-THP VMAs per rep; sorted "
           "by non-THP Rss DESCENDING, ties by ascending start; start/size in "
           f"BYTES, rss fields KiB; rows of the median rep, rep {REPS // 2 + 1})",
           ""]
    for arm in ARMS:
        st = res["stats"][arm]
        out.append(f"- {arm}: examples med {fmt(st['n_klist'][0])} "
                   f"({fmt(st['n_klist'][1])}-{fmt(st['n_klist'][2])}) per rep:")
        out += ["", "  | start (B) | size (B) | start % 2 MiB | size % 2 MiB | "
                "class | THPeligible | rss KiB | AH KiB | prev hg |",
                "  |---|---:|---:|---:|---|---|---:|---:|---|"]
        for e in st["klist_rows"]:
            out.append(f"  | {e['start']} | {e['size']} | {e['start_mod_2mib']} | "
                       f"{e['size_mod_2mib']} | {e['class']} | "
                       f"{e['thp_eligible']} | {e['rss_kib']} | "
                       f"{e['anon_huge_kib']} | {e['prev_is_hg']} |")
        out.append("")
    out += ["The K list is descriptive evidence only; thresholds are never "
            "lowered post-hoc (design SS8)."]
    return out


def _decision_lines(res):
    """Decision table: rule (c) per arm and rule (d) H1 with outcome-5
    priority; every threshold printed from p606_mech_rules (frozen module),
    never restated here (design SS14 gate)."""
    stats = res["stats"]
    out = ["### Pre-registered decision table (design SS8(c)/(d), applied "
           "AUTOMATICALLY; thresholds imported from p606_mech_rules)", ""]
    out += [f"Rule (c) constants: NONE_MED_MAX_KIB = {rules.NONE_MED_MAX_KIB} KiB "
            f"(64 MiB), NONE_SHARE_MAX = {rules.NONE_SHARE_MAX:.2f} — both must hold "
            "for `pass`.",
            f"Rule (d) constants: BASE_NONE_MEDIAN_KIB = "
            f"{rules.BASE_NONE_MEDIAN_KIB}, P256K_BAND_REL = "
            f"{rules.P256K_BAND_REL} (band = +/-{rules.P256K_BAND_ABS_FRACTION} "
            f"KiB = +/-{rules.P256K_BAND_REL * 100:.0f}% of the base median; "
            f"edges {rules.BASE_NONE_MEDIAN_KIB - rules.P256K_BAND_ABS_FRACTION}-"
            f"{rules.BASE_NONE_MEDIAN_KIB + rules.P256K_BAND_ABS_FRACTION} KiB; "
            "rep min-max ranges must OVERLAP), REFUTED_FLOOR_KIB = "
            f"{rules.REFUTED_FLOOR_KIB} (REFUTED_MARGIN_REL = "
            f"{rules.REFUTED_MARGIN_REL:.2f} of the base median).", "",
            "| arm | none median KiB (min-max) | none share | median <= "
            f"{rules.NONE_MED_MAX_KIB} KiB | share <= {rules.NONE_SHARE_MAX} | "
            "rule (c) |", "|---|---:|---:|---|---|---|"]
    for arm in ARMS:
        st = stats[arm]
        nm, nlo, nhi = st["none"]
        sm = st["none_share"][0]
        ok_m = nm <= rules.NONE_MED_MAX_KIB
        ok_s = sm <= rules.NONE_SHARE_MAX
        out.append(f"| {arm} | {fmt(nm)} ({fmt(nlo)}-{fmt(nhi)}) | {fmt(sm)} | "
                   f"{'YES' if ok_m else 'NO'} | {'YES' if ok_s else 'NO'} | "
                   f"{res['rule_c'][arm]} |")
    p = stats["p606_p256k"]
    b = stats["sefer_stack_b"]
    out += ["", f"Rule (d) p256k geometry band: median {fmt(p['none'][0])} KiB vs "
            f"base median {fmt(b['none'][0])} KiB, ranges "
            f"{fmt(p['none'][1])}-{fmt(p['none'][2])} vs "
            f"{fmt(b['none'][1])}-{fmt(b['none'][2])} -> "
            f"**{res['p256k_class']}** (p606_mech_rules.classify_p256k).",
            f"H1 verdict (p606_mech_rules.h1_verdict; "
            f"OUTCOME_5_GEOMETRY_WRONG takes PRIORITY over any H1 verdict "
            f"whenever p256k is out_of_band — design SS9 outcome 5): "
            f"**{res['h1']}**",
            f"Outcome mapping (design SS9): H1_CONFIRMED -> outcome 1/2 follow-up "
            f"(promote/flag); H1_REFUTED -> outcome 4 (advice telemetry "
            f"diagnostic next); INTERMEDIATE -> partial shrink reported "
            f"descriptively, no post-hoc threshold; OUTCOME_5_GEOMETRY_WRONG -> "
            f"outcome 5 (stop all measurement, re-read the code).", ""]
    return out


def csv_text(res):
    buf = io.StringIO(newline="")
    w = csvmod.writer(buf, lineterminator="\n")
    w.writerow(("scenario", "arm", "slot_commit", "features", "host", "cpu",
                "n_reps", "d5_all_reps_ok", "d6_enabled", "d6_defrag",
                "none_median_kib", "none_share", "rule_c", "p256k_band",
                "h1_verdict"))
    ident = res["identity"]
    for arm in ARMS:
        st = res["stats"][arm]
        w.writerow([SCENARIO, arm, ident.get("slot_commit", "not-recorded"),
                    ident.get("features", "not-recorded"),
                    ident.get("host", "not-recorded"),
                    ident.get("cpu", "not-recorded"), REPS, st["gap_ok"],
                    st["d6"][0][0], st["d6"][0][1],
                    fmt(st["none"][0]), fmt(st["none_share"][0]),
                    res["rule_c"][arm],
                    res["p256k_class"] if arm == "p606_p256k" else "",
                    res["h1"] if arm == "p606_u256k" else ""])
    return buf.getvalue()


def render(res, source_note):
    sec = {
        "identity": _identity_lines(res, source_note),
        "oracles": _oracle_lines(res),
        "xtable": _xtable_lines(res),
        "klist": _klist_lines(res),
        "decision_table": _decision_lines(res),
        "csv": ["```", csv_text(res).rstrip("\n"), "```"],
    }
    for name in SECTIONS:
        need(sec[name], "empty generated section " + name)
    return sec


def render_all(sec):
    out = []
    for name in SECTIONS:
        out += [mbegin(name)] + sec[name] + [mend(name), ""]
    return "\n".join(out)


def digest_rows(rows, identity, source_note, tag="records"):
    """The ONE production pipeline: validate -> compute -> render."""
    _by, ordered = validate_rows(rows, tag)
    res = compute(ordered, identity=identity)
    return render(res, source_note), res


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------
def _identity_of(m):
    ident = m.get("identity") or {}
    return {k: ident.get(k) or "not-recorded"
            for k in ("slot_commit", "features", "host", "cpu")}


def collect_mode(dirpath):
    """--collect DIR: the p606_slot2.yml contract. Reuses
    p606_s2_tools.collect for the raw-OUT normalization + journal-order +
    record-shape fail-closed checks, re-verifies every recorded stdout
    sha256 against manifest.json BEFORE any number is read, then runs the
    production pipeline. Prints the digest to stdout (the slot redirects it
    to $OUT/digest.txt); any malformed record aborts nonzero."""
    d = pathlib.Path(dirpath)
    need(d.is_dir(), f"--collect: not a directory: {dirpath}")
    diag_path = pathlib.Path(tools.collect(str(d)))   # fail-closed collect
    manifest = strict_json_loads((d / MANIFEST_NAME).read_text(encoding="utf-8"),
                                 MANIFEST_NAME)
    need(manifest.get("slot") == "p606s2", "manifest slot must be p606s2")
    need(tuple(manifest.get("arms", ())) == ARMS,
         "manifest arms differ from the slot-2 arm set")
    need(manifest.get("diag_reps") == REPS, "manifest diag_reps must be 5")
    need(manifest.get("series") == "diag_only", "manifest series must be diag_only")
    for rec in manifest.get("records", []):
        where = f"manifest record {rec.get('file')!r}"
        need(isinstance(rec, dict), where + ": must be a JSON object")
        name = rec.get("file")
        need(isinstance(name, str) and "/" not in name and "\\" not in name,
             f"{where}: unsafe file name")
        blob = (d / name).read_bytes()
        need(sha_hex(blob) == rec.get("sha256"),
             f"{name}: sha256 mismatch vs manifest (fail BEFORE any number)")
    rows = parse_jsonl(diag_path.read_bytes(), str(diag_path))
    sec, _res = digest_rows(rows, _identity_of(manifest),
                            f"collected slot OUT dir {dirpath} (journal order + "
                            "record sha256s verified via p606_s2_tools)")
    print(render_all(sec), end="")


def _verify_results(results_dir=RESULTS_DIR):
    """Verify a packed results dir (archive + manifest + sidecars) BEFORE any
    number is read; returns (manifest, members-bytes)."""
    rd = pathlib.Path(results_dir)
    need((rd / MANIFEST_NAME).is_file() and (rd / ARCHIVE_NAME).is_file(),
         f"no archived slot-2 results yet: expected "
         f"{rd / ARCHIVE_NAME} and {rd / MANIFEST_NAME}; the slot has not run "
         "(no results are ever fabricated)")
    return tools.verify_packed(results_dir)


def results_mode(results_dir=RESULTS_DIR, check=False):
    """Default / --check: digest (or just verify) the packed results layout.
    sha256 of archive, manifest membership and sidecars are checked by
    p606_s2_tools.verify_packed BEFORE any number is parsed."""
    m, members = _verify_results(results_dir)
    need("diag.jsonl" in members, "archive missing diag.jsonl")
    rows = parse_jsonl(members["diag.jsonl"], f"{results_dir}:diag.jsonl")
    sec, res = digest_rows(rows, _identity_of(m),
                           f"archived slot {pathlib.Path(results_dir).resolve() / ARCHIVE_NAME} "
                           "(sha256 verified vs manifest before any number)")
    if check:
        print(f"PASS archive+members+sidecars sha256 verified vs manifest "
              f"({m['scenarios'][SCENARIO]['member_count']} members)")
        print("PASS journal order + record-shape + D5/D6/Sigma-cells oracles")
        print(f"PASS rule (c) per arm: "
              + ", ".join(f"{a}={res['rule_c'][a]}" for a in ARMS))
        print(f"PASS rule (d): p256k {res['p256k_class']}; H1 verdict "
              f"{res['h1']} (outcome-5 priority per p606_mech_rules.h1_verdict)")
        print("--check: OK")
        return
    print(render_all(sec), end="")
    with open(CSV_OUT, "w", encoding="utf-8", newline="") as f:
        f.write(csv_text(res))
    print(f"wrote docs/perf/p606/{os.path.basename(CSV_OUT)} (paste the "
          "GENERATED blocks into the slot-2 report manually)")


def pack_mode(dirpath):
    """--pack DIR: pack the collected dir via p606_s2_tools.pack, then digest
    the PACKED layout (archive/manifest/sidecars sha256 verified before any
    number)."""
    m = tools.pack(str(dirpath), RESULTS_DIR)
    meta = m["scenarios"][SCENARIO]
    print(f"packed {meta['archive']} ({meta['member_count']} members); "
          "digesting the packed layout with sha256 verified first")
    results_mode()


def default_mode():
    if not (os.path.isfile(os.path.join(RESULTS_DIR, ARCHIVE_NAME))
            and os.path.isfile(os.path.join(RESULTS_DIR, MANIFEST_NAME))):
        print(f"no results yet; slot not run: docs/perf/p606/results_s2/ "
              f"({ARCHIVE_NAME} + {MANIFEST_NAME}) is absent; nothing to "
              "digest and no numbers are fabricated", file=sys.stderr)
        return 2
    results_mode()
    return 0


# ---------------------------------------------------------------------------
# Selftest (self-contained; runs with NO results_s2 present)
# ---------------------------------------------------------------------------
def _roundtrip_records(variant_map):
    """Build 20 fixture-derived records in journal order for the given
    arm -> variant map (variant p606_u256k_zone = synthetic INTERMEDIATE
    zone). Fixture records keep their real relabeled identity fields."""
    fixtures = tools.load_fixtures()
    idx = {(r["fixture_variant"], r["rep"]): r for r in fixtures}
    recs = []
    for arm, rep in rules.journal_order():
        variant = variant_map[arm]
        need((variant, rep) in idx or variant == ZONE_VARIANT,
             f"no fixture records for variant {variant}")
        r = dict(idx[(variant, rep)]) if variant != ZONE_VARIANT \
            else dict(idx[("p606_u256k_pass", rep)])
        if variant == ZONE_VARIANT:
            r.update(zone_fields(ZONE_NONE_KIB[rep - 1]))
            r["checksum"] = f"s2-synthetic-zone-{rep}"
        recs.append(r)
    return recs


def _materialize(root, recs):
    """Write a fake raw OUT dir (judge-shaped stdout + status + sidecars +
    diag_order.txt) from records already in journal order, then run the
    p606_s2_tools.collect normalization; returns (diag_path, manifest)."""
    need([(r["arm"], r["rep"]) for r in recs] == rules.journal_order(),
         "materialize: records must already be in journal order")
    os.makedirs(root, exist_ok=True)
    for r in recs:
        base = os.path.join(root,
                            f"diag_{SCENARIO}_{r['arm']}_rep{r['rep']}")
        with open(base + ".stdout", "w", encoding="utf-8", newline="\n") as f:
            f.write("RESULT fake_judge=true\n"
                    + json.dumps(_strip_fixture_keys(r), separators=(",", ":"))
                    + "\n")
        with open(base + ".status", "w", encoding="utf-8", newline="\n") as f:
            f.write("0\n")
    with open(os.path.join(root, "host.txt"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write("host=selftest-host; cpu=selftest; kernel=selftest\n")
    with open(os.path.join(root, "host_thp.txt"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write("THP enabled: [always] madvise never\n")
    with open(os.path.join(root, "commands.txt"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write("fixture selftest (no cargo)\n")
    with open(os.path.join(root, "source_identity.txt"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write("slot_commit=selftest-commit\ntree=selftest-tree\n")
    with open(os.path.join(root, "diag_order.txt"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write(tools.diag_order_text())
    diag = tools.collect(root)
    manifest = strict_json_loads(
        open(os.path.join(root, MANIFEST_NAME), encoding="utf-8").read(),
        MANIFEST_NAME)
    return diag, manifest


def _run_pipeline(recs, td, name):
    """Fixture/synthetic records -> fake OUT -> collect -> production digest.
    Returns (sections, res)."""
    root = os.path.join(td, "out_" + name)
    diag, manifest = _materialize(root, recs)
    rows = parse_jsonl(pathlib.Path(diag).read_bytes(), diag)
    sec, res = digest_rows(rows, _identity_of(manifest),
                           "selftest pipeline (selftest-only source; no "
                           "fixture or synthetic text enters these sections)",
                           tag="selftest " + name)
    return sec, res


def _no_banner(sec, csvt):
    """Fixture/synthetic content must NEVER appear in GENERATED data sections
    or the CSV (design SS14)."""
    joined = "\n".join("\n".join(sec[n]) for n in SECTIONS) + csvt
    for bad in ("fixture, not data", "synthetic control, not data",
                "fixture_banner", "fixture_variant", "fixture_note"):
        need(bad not in joined, f"banner/marker {bad!r} leaked into a "
             "GENERATED section or CSV")


def selftest_mode():
    # Temp-only discipline: snapshot every real artifact the selftest must
    # never touch (packed results_s2 contour + the summary CSV); re-verify the
    # hashes at the END of the selftest (fail-closed).
    def _real_snapshot():
        names = (ARCHIVE_NAME, MANIFEST_NAME, "sidecars.sha256",
                 "slot_digest.txt", "source_identity.txt")
        paths = [os.path.join(RESULTS_DIR, n) for n in names] + [CSV_OUT]
        return {p: sha_hex(open(p, "rb").read())
                for p in paths if os.path.isfile(p)}

    real_before = _real_snapshot()
    need(os.path.isdir(FIXTURES_DIR) and tools.FIXTURE_FILES,
         "fixtures_s2 missing")

    # ---- (1) fixture-based selftests: full pipeline over the 20 fixture records
    print("== 1. fixture round-trip through the production pipeline "
          "(fixture, not data; never enters a report) ==")
    fixtures = tools.load_fixtures()
    need(len(fixtures) == 6 * REPS, "fixture record count")
    with tempfile.TemporaryDirectory(prefix="p606s2-digest-selftest-") as td:
        recs = _roundtrip_records({
            "sefer_stack_b": "sefer_stack_b", "p606_u256k": "p606_u256k_pass",
            "p606_p256k": "p606_p256k_in_band", "mi": "mi"})
        sec, res = _run_pipeline(recs, td, "fixture")
        csvt = csv_text(res)
        _no_banner(sec, csvt)
        joined = "\n".join("\n".join(sec[n]) for n in SECTIONS)
        for name in SECTIONS:   # every oracle/identity check passed by construction
            need(sec[name], f"empty section {name}")
        need("fixture, not data" not in joined + csvt,
             "fixture banner leaked into GENERATED sections")
        want_med = {"sefer_stack_b": 562144, "p606_u256k": 32768,
                    "p606_p256k": 562144, "mi": 320}
        for arm, med in want_med.items():
            got = res["stats"][arm]["none"][0]
            need(got == med,
                 f"fixture cross-table median {arm}: got {got}, want {med}")
            print(f"  PASS median class-none non-THP Rss {arm} = {fmt(got)} KiB "
                  f"(documented {med})")
        share_u = res["stats"]["p606_u256k"]["none_share"][0]
        need(0.04 < share_u < 0.06,
             f"u256k pass-control share must be ~5%, got {share_u}")
        print(f"  PASS u256k pass-control none share = {fmt(share_u)} (~5%)")
        need(res["rule_c"]["p606_u256k"] == "pass"
             and res["rule_c"]["sefer_stack_b"] == "fail"
             and res["rule_c"]["p606_p256k"] == "fail"
             and res["rule_c"]["mi"] == "fail",
             f"fixture rule-(c) verdicts wrong: {res['rule_c']}")
        need(res["p256k_class"] == "in_band" and res["h1"] == "H1_CONFIRMED",
             f"fixture H1 wiring wrong: p256k={res['p256k_class']} h1={res['h1']}")
        print(f"  PASS identity/oracles(D5/D6/order/Sigma-cells/VMA)/xtable/klist "
              f"all pass on the 20 fixture records; rule (c) u256k=pass, "
              f"p256k in_band, H1={res['h1']}")
        # per-variant medians (incl. the two controls shipped as separate files)
        for variant in sorted(tools.FIXTURE_FILES.values()):
            vrecs = [r for r in fixtures if r["fixture_variant"] == variant]
            _by, ordered = validate_rows(vrecs, "fixture " + variant, full=False)
            st = arm_stats(ordered, vrecs[0]["arm"])
            med = st["none"][0]
            need(med == tools.FIXTURE_NONE_KIB[variant][2],
                 f"variant {variant}: median {med} != documented "
                 f"{tools.FIXTURE_NONE_KIB[variant][2]}")
            note = "fixture, not data" if variant in ("sefer_stack_b", "mi") \
                else "synthetic control, not data"
            print(f"  PASS variant {variant}: none median {fmt(med)} KiB "
                  f"({note}; never enters a report)")

        # ---- (2) synthetic controls (design SS14): threshold constants verbatim
        print("== 2. synthetic controls (synthetic control, not data; SS14 "
              "gate: constants 65536 and 0.10 verbatim in the verdict lines) ==")
        pass_line = (f"synthetic pass control: none median 32768 KiB <= "
                     f"{rules.NONE_MED_MAX_KIB} KiB AND share 0.05 <= "
                     f"{rules.NONE_SHARE_MAX:.2f} -> "
                     f"{rules.classify_none(32768, 0.05)} "
                     "(synthetic control, not data)")
        fail_line = (f"synthetic fail control: none median 542568 KiB <= "
                     f"{rules.NONE_MED_MAX_KIB} KiB is FALSE AND share 1.00 <= "
                     f"{rules.NONE_SHARE_MAX:.2f} is FALSE -> "
                     f"{rules.classify_none(542568, 1.00)} "
                     "(synthetic control, not data)")
        need("65536" in pass_line and "0.10" in pass_line
             and pass_line.rstrip().endswith("-> pass (synthetic control, not data)")
             and "65536" in fail_line and "0.10" in fail_line
             and fail_line.rstrip().endswith("-> fail (synthetic control, not data)"),
             "SS14 gate FAILED: threshold constants must appear verbatim in the "
             "synthetic pass/fail verdict lines")
        print("  PASS " + pass_line)
        print("  PASS " + fail_line)
        # the same controls through the FULL pipeline (synthetic records)
        sec_p, res_p = _run_pipeline(recs, td, "control_pass")   # pass control
        need(res_p["rule_c"]["p606_u256k"] == "pass", "pass control pipeline")
        zone = _roundtrip_records({
            "sefer_stack_b": "sefer_stack_b", "p606_u256k": ZONE_VARIANT,
            "p606_p256k": "p606_p256k_in_band", "mi": "mi"})
        sec_z, res_z = _run_pipeline(zone, td, "control_zone")
        need(res_z["rule_c"]["p606_u256k"] == "fail"
             and res_z["h1"] == "INTERMEDIATE",
             f"zone control must be rule-(c) fail + INTERMEDIATE, got "
             f"{res_z['rule_c']['p606_u256k']}/{res_z['h1']}")
        need(tools.FIXTURE_NONE_KIB is not None, "tools table reachable")
        print("  PASS full-pipeline pass control: rule (c) pass (synthetic "
              "control, not data)")
        print(f"  PASS full-pipeline zone control: none median "
              f"{fmt(res_z['stats']['p606_u256k']['none'][0])} KiB in "
              f"({rules.NONE_MED_MAX_KIB}, {rules.REFUTED_FLOOR_KIB}) -> "
              f"{res_z['h1']} (synthetic control, not data)")

        # ---- (3) decision table selftests via p606_mech_rules
        print("== 3. decision table via p606_mech_rules (outcome-5 priority; "
              "synthetic where labeled) ==")
        dt_sec = sec["decision_table"]
        need(f"**{res['h1']}**" in "\n".join(dt_sec) and "H1_CONFIRMED" in joined,
             "H1_CONFIRMED must be rendered in the decision table")
        print(f"  PASS H1 CONFIRMED: u256k pass variant + p256k in-band -> "
              f"{res['h1']} (fixture round-trip)")
        fail_recs = _roundtrip_records({
            "sefer_stack_b": "sefer_stack_b", "p606_u256k": "p606_u256k_fail",
            "p606_p256k": "p606_p256k_in_band", "mi": "mi"})
        _sec_f, res_f = _run_pipeline(fail_recs, td, "refuted")
        need(res_f["h1"] == "H1_REFUTED",
             f"u256k fail variant (median "
             f"{fmt(res_f['stats']['p606_u256k']['none'][0])} KiB >= "
             f"{rules.REFUTED_FLOOR_KIB}) must REFUTE H1, got {res_f['h1']}")
        print(f"  PASS H1 REFUTED: u256k fail variant, none median "
              f"{fmt(res_f['stats']['p606_u256k']['none'][0])} KiB >= "
              f"{rules.REFUTED_FLOOR_KIB} (50% of base) -> H1_REFUTED")
        need(res_z["h1"] == "INTERMEDIATE",
             "INTERMEDIATE zone (synthetic, labeled) must be reachable")
        print(f"  PASS INTERMEDIATE: synthetic zone none median "
              f"{fmt(res_z['stats']['p606_u256k']['none'][0])} KiB strictly "
              f"between {rules.NONE_MED_MAX_KIB} and {rules.REFUTED_FLOOR_KIB} "
              f"-> INTERMEDIATE (labeled synthetic)")
        oob_recs = _roundtrip_records({
            "sefer_stack_b": "sefer_stack_b", "p606_u256k": "p606_u256k_pass",
            "p606_p256k": "p606_p256k_out_of_band", "mi": "mi"})
        _sec_o, res_o = _run_pipeline(oob_recs, td, "outcome5")
        need(res_o["p256k_class"] == "out_of_band"
             and res_o["h1"] == "OUTCOME_5_GEOMETRY_WRONG",
             f"outcome 5 must fire with priority over H1, got "
             f"p256k={res_o['p256k_class']} h1={res_o['h1']}")
        need(rules.h1_verdict(1000, 0.01, True, "out_of_band")
             == "OUTCOME_5_GEOMETRY_WRONG",
             "outcome-5 priority must hold even when u256k would CONFIRM H1")
        print(f"  PASS OUTCOME 5: p256k out-of-band variant -> "
              f"{res_o['h1']} with priority over the u256k pass result "
              f"(would-be H1_CONFIRMED; p606_mech_rules.h1_verdict)")

        # ---- (4) archive negatives (fail closed BEFORE any numbers)
        print("== 4. archive negatives (fail closed BEFORE any numbers) ==")
        outdir = os.path.join(td, "out_fixture")   # already collected above
        results = os.path.join(td, "results")
        tools.pack(outdir, results)
        m0, members0 = tools.verify_packed(results)
        need("diag.jsonl" in members0, "packed diag.jsonl missing")

        def expect_archive_fail(mutate, what):
            import shutil
            bad = os.path.join(td, "bad_" + what.replace(" ", "_"))
            shutil.copytree(results, bad)
            mutate(pathlib.Path(bad))
            try:
                _verify_results(bad)
            except (tools.Fail, ValueError, KeyError, OSError,
                    tarfile.TarError):
                print(f"  PASS {what}: fails closed before any number")
                return
            fail("archive negative accepted: " + what)

        def rebuild_tar(rd, keep, substitute=None, extra=None):
            """Rewrite the archive with the given member set/bytes; the
            manifest is left untouched so integrity checks must trip."""
            import gzip as gzipmod
            buf = io.BytesIO()
            with gzipmod.GzipFile(fileobj=buf, mode="wb") as gz:
                with tarfile.open(fileobj=gz, mode="w") as tf:
                    for n in sorted(keep):
                        blob = substitute.get(n, keep[n]) if substitute \
                            else keep[n]
                        ti = tarfile.TarInfo(n)
                        ti.size = len(blob)
                        tf.addfile(ti, io.BytesIO(blob))
                    if extra is not None:
                        for n, blob in sorted(extra.items()):
                            ti = tarfile.TarInfo(n)
                            ti.size = len(blob)
                            tf.addfile(ti, io.BytesIO(blob))
            (rd / ARCHIVE_NAME).write_bytes(buf.getvalue())

        def substitute_member(rd):
            n = sorted(k for k in members0 if k.endswith(".stdout"))[0]
            blob = bytearray(members0[n])
            blob[0] = (blob[0] + 1) % 256   # same size, different bytes
            keep = {k: (bytes(blob) if k == n else v)
                    for k, v in members0.items()}
            rebuild_tar(rd, keep, substitute={n: bytes(blob)})

        def drop_member(rd):
            keep = {k: v for k, v in members0.items() if k != "diag.jsonl"}
            rebuild_tar(rd, keep)

        def extra_member(rd):
            rebuild_tar(rd, members0, extra={"bogus_extra.txt": b"nope\n"})

        def corrupt_bytes(rd):
            b = bytearray((rd / ARCHIVE_NAME).read_bytes())
            b[len(b) // 2] ^= 0xFF
            (rd / ARCHIVE_NAME).write_bytes(bytes(b))

        expect_archive_fail(substitute_member, "substituted member (same size, "
                            "different bytes)")
        expect_archive_fail(drop_member, "missing member (diag.jsonl)")
        expect_archive_fail(extra_member, "extra member")
        expect_archive_fail(corrupt_bytes, "corrupted archive bytes")

        # ---- (5) record-shape negatives (P604-style; fail closed)
        print("== 5. record-shape negatives (fail closed) ==")
        base_rows = parse_jsonl(pathlib.Path(
            os.path.join(outdir, "diag.jsonl")).read_bytes(), "negatives")

        def neg(mut, what, full=True):
            rr = json.loads(json.dumps(base_rows))
            mut(rr)
            try:
                digest_rows(rr, {"slot_commit": "x"}, "neg", tag="neg " + what)
            except ValueError:
                print(f"  PASS {what}: fails closed")
                return
            fail("record-shape negative accepted: " + what)

        def _order(rr):
            rr[0], rr[1] = rr[1], rr[0]   # swap the first two journal runs

        neg(_order, "swapped journal order")
        neg(lambda rr: rr.pop(), "19 runs instead of 20")

        def _vma(rr):
            next(r for r in rr if r["arm"] == "mi"
                 and r["rep"] == 1)["tail_xtable"]["vma_order_valid"] = False

        neg(_vma, "wrong VMA order (vma_order_valid=false)")

        def _d5(rr):
            next(r for r in rr if r["arm"] == "mi"
                 and r["rep"] == 1)["tail_rollup"]["rss_gap_pct"] = 7.5

        neg(_d5, "D5 > 5% (rss_gap_pct=7.5)")

        def _d6(rr):
            next(r for r in rr if r["arm"] == "mi"
                 and r["rep"] == 1)["tail_host_thp"]["begin"]["enabled"] = None

        neg(_d6, "D6 null (enabled=None)")

        def _sums(rr):
            r = next(r for r in rr if r["arm"] == "mi" and r["rep"] == 1)
            next(iter(r["tail_xtable"]["cells"].values()))["rss_kib"] += 4096

        neg(_sums, "Sigma-cells violation (cell rss bumped, census untouched)")

        # determinism: same records -> byte-identical non-identity sections
        sec_b, res_b = _run_pipeline(recs, td, "determinism")
        need(all(sec_b[k] == sec[k] for k in SECTIONS if k != "identity"),
             "digest must be deterministic (non-identity sections)")
        print("  PASS determinism: all non-identity sections byte-identical")
    need(_real_snapshot() == real_before,
         "selftest wrote into real results_s2/CSV (sha256 changed)")
    print(f"  PASS real files untouched: {len(real_before)} file(s) "
          "sha256-identical before/after")
    print("p606_s2_digest selftest: PASS (fixtures + synthetic controls + "
          "decision table + archive negatives + record-shape negatives; "
          "fixture, not data; synthetic control, not data; temp-only)")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="P606 slot-2 results digest (stdlib-only, fail-closed)")
    ap.add_argument("--collect", metavar="DIR",
                    help="digest a raw slot OUT dir (p606_slot2.yml contract)")
    ap.add_argument("--pack", metavar="DIR",
                    help="pack a collected dir into results_s2/ and digest the "
                         "packed layout (sha256 verified before any number)")
    ap.add_argument("--check", action="store_true",
                    help="verify the committed results_s2 archive end-to-end; "
                         "report PASS/FAIL, no full digest")
    ap.add_argument("--selftest", action="store_true",
                    help="self-contained selftest (no results_s2 needed)")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            selftest_mode()
            return 0
        if a.collect:
            collect_mode(a.collect)
            return 0
        if a.pack:
            pack_mode(a.pack)
            return 0
        if a.check:
            results_mode(check=True)
            return 0
        return default_mode()
    except (tools.Fail, ValueError, KeyError, OSError, tarfile.TarError) as e:
        print(f"p606_s2_digest: FAIL: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
