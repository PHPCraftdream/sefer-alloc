#!/usr/bin/env python3
"""P404 (task #363) results digest.

Reads ONLY the committed evidence in ``results/`` next to this script
(raw.jsonl + machine.txt). Stdlib-only Python 3. No machine-specific paths:
everything is resolved relative to this file. Writes

  ../P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS_summary.csv
  p404_tables.generated.md

and prints every report-bound number. Run only as:

  python -B -I p404_results_digest.py
  python -B -I p404_results_digest.py --check-report ../P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md

``--check-report`` regenerates the deterministic outputs and then verifies the
report's embedded ``<!-- GENERATED BLOCK BEGIN ... END -->`` block byte-for-byte
against the ``=== STABLE REPORT BLOCK BEGIN ... END ===`` segment written to
``p404_tables.generated.md`` (exit code 1 on mismatch).
"""
import argparse
import csv
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "results", "raw.jsonl")
MACHINE = os.path.join(HERE, "results", "machine.txt")
CSV_OUT = os.path.join(os.path.dirname(HERE), "P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS_summary.csv")
MD_OUT = os.path.join(HERE, "p404_tables.generated.md")

LABELS = ["b", "cache2g", "mi"]
ARMS = {"b": "sefer", "cache2g": "sefer_cache2g", "mi": "mi"}
PHASES = ["initial_wave", "replacement_1000", "replacement_2000",
          "replacement_3000", "replacement_4000", "live_peak", "final_frees"]
BINS = ["lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib"]
EXPECTED_HEAD = "104648904bfb1d48b95e8439593fb471dba54e9c"
PAGE_KIB = 4.0
THP_KIB = 2048.0


def fmt(v):
    """Exact median display: integers without trailing .0, fractional medians
    preserved (e.g. 241.5). Never silently rounds a half count to a whole."""
    return str(int(v)) if float(v).is_integer() else f"{v}"


def pct(num, den):
    """Percentage string with explicit numerator and denominator."""
    if den == 0:
        return f"{num}/0 (undefined; zero denominator)"
    return f"{num}/{den} = {num * 100.0 / den:.2f}%"


def validate(recs, want=30):
    """Fail-closed structural validation; returns records keyed by (rep,label)."""
    assert len(recs) == want, f"expected {want} records, got {len(recs)}"
    by = {}
    for r in recs:
        key = (r["rep"], r["label"])
        assert key not in by, f"duplicate (rep,label): {key}"
        assert r["rep"] in range(1, 11), r["rep"]
        assert r["label"] in LABELS, r["label"]
        assert r["arm"] == ARMS[r["label"]], (r["arm"], r["label"])
        assert r["scenario"] == "large_dense", r["scenario"]
        assert r["seed"] == 1, r["seed"]
        assert isinstance(r["ops"], int) and r["ops"] > 0, r["ops"]
        assert r["peak_rss"] > 0 and r["end_rss"] > 0, r["peak_rss"]
        assert r["smaps_errors"] == 0, r["smaps_errors"]
        ph = r["tail_phase_minflt"]
        assert [p["label"] for p in ph] == PHASES, [p["label"] for p in ph]
        assert all(isinstance(p["minflt_delta"], int) and p["minflt_delta"] >= 0 for p in ph)
        c = r["tail_census"]
        assert c["label"] == "live_peak", c["label"]
        assert sorted(c["bins"].keys()) == sorted(BINS), sorted(c["bins"].keys())
        for b in BINS:
            v = c["bins"][b]
            for k in ("mappings", "rss_kib", "anon_huge_kib", "vmflags_hg", "vmflags_nh"):
                assert isinstance(v[k], int) and v[k] >= 0, (b, k, v[k])
        for grp in ("named_special", "file_backed"):
            v = c[grp]
            assert isinstance(v["mappings"], int) and v["mappings"] >= 0
            assert isinstance(v["rss_kib"], int) and v["rss_kib"] >= 0
        ru = r["tail_rollup"]
        assert ru["label"] == "live_peak"
        assert ru["rss_kib"] > 0 and ru["anon_huge_kib"] >= 0
        assert isinstance(ru["rss_gap_pct"], (int, float)) and ru["rss_gap_pct"] >= 0
        assert isinstance(ru["rss_gap_over_5pct"], bool)
        h = r["tail_host_thp"]
        for side in ("begin", "end"):
            assert side in h and "enabled" in h[side] and "defrag" in h[side]
            assert "khugepaged" in h[side]
            for k in ("pages_collapsed", "full_scans", "pages_to_scan", "collapse_failed"):
                assert k in h[side]["khugepaged"], (side, k)
        by[key] = r
    reps = sorted({r["rep"] for r in recs})
    assert reps == list(range(1, max(reps) + 1)), reps
    for rep in reps:
        for lb in LABELS:
            assert (rep, lb) in by, (rep, lb)
    if want == 30:
        assert reps == list(range(1, 11))
    ops = {r["ops"] for r in recs}
    assert len(ops) == 1, f"ops differ across records: {sorted(ops)}"
    return by, ops.pop()


def label_tables(by):
    """All per-label aggregate numbers (medians over the 10 reps)."""
    tables = {}
    for lb in LABELS:
        rl = [by[(rep, lb)] for rep in sorted(set(k[0] for k in by)) if (rep, lb) in by]
        mappings = statistics.median(sum(r["tail_census"]["bins"][b]["mappings"] for b in BINS) for r in rl)
        rss = statistics.median(r["tail_rollup"]["rss_kib"] for r in rl)
        anon = statistics.median(r["tail_rollup"]["anon_huge_kib"] for r in rl)
        hg = statistics.median(sum(r["tail_census"]["bins"][b]["vmflags_hg"] for b in BINS) for r in rl)
        nh = statistics.median(sum(r["tail_census"]["bins"][b]["vmflags_nh"] for b in BINS) for r in rl)
        nonthp = rss - anon
        binrows = []
        for b in BINS:
            bm = statistics.median(r["tail_census"]["bins"][b]["mappings"] for r in rl)
            br = statistics.median(r["tail_census"]["bins"][b]["rss_kib"] for r in rl)
            ba = statistics.median(r["tail_census"]["bins"][b]["anon_huge_kib"] for r in rl)
            bh = statistics.median(r["tail_census"]["bins"][b]["vmflags_hg"] for r in rl)
            bn = statistics.median(r["tail_census"]["bins"][b]["vmflags_nh"] for r in rl)
            bnt = br - ba
            binrows.append({
                "bin": b, "mappings": bm, "rss_kib": br, "anon_huge_kib": ba,
                "vmflags_hg": bh, "vmflags_nh": bn, "nonthp_rss_kib": bnt,
                "share": (bnt * 100.0 / nonthp) if nonthp > 0 else 0.0,
                "eq4k": bnt / PAGE_KIB,
            })
        census_rss = statistics.median(sum(r["tail_census"]["bins"][b]["rss_kib"] for b in BINS) for r in rl)
        census_anon = statistics.median(sum(r["tail_census"]["bins"][b]["anon_huge_kib"] for b in BINS) for r in rl)
        # NOTE: the judge computes rss_gap_pct from the FULL census total
        # (bins + named_special + file_backed RSS) vs the rollup; verified
        # numerically on the raw records. Recompute the same quantity here.
        census_rss_full = statistics.median(
            sum(r["tail_census"]["bins"][b]["rss_kib"] for b in BINS)
            + r["tail_census"]["named_special"]["rss_kib"]
            + r["tail_census"]["file_backed"]["rss_kib"] for r in rl)
        gap_recomp = statistics.median(
            abs(sum(r["tail_census"]["bins"][b]["rss_kib"] for b in BINS)
                + r["tail_census"]["named_special"]["rss_kib"]
                + r["tail_census"]["file_backed"]["rss_kib"]
                - r["tail_rollup"]["rss_kib"])
            * 100.0 / r["tail_rollup"]["rss_kib"] for r in rl)
        gap_stored = statistics.median(r["tail_rollup"]["rss_gap_pct"] for r in rl)
        gap_any_over = any(r["tail_rollup"]["rss_gap_over_5pct"] for r in rl)
        peak_rss = statistics.median(r["peak_rss"] for r in rl)
        anon_peak = statistics.median(r["anon_huge_peak"] for r in rl)
        faults = statistics.median(r["faults"] for r in rl)
        phases = {p["label"]: statistics.median(x["tail_phase_minflt"][i]["minflt_delta"] for x in rl)
                  for i, p in enumerate(rl[0]["tail_phase_minflt"])}
        # Phase sum is the median of EACH RECORD's own phase sum (not the sum
        # of per-phase medians); coverage below uses this same quantity.
        psum = statistics.median(sum(p["minflt_delta"] for p in r["tail_phase_minflt"]) for r in rl)
        # Per-bin VOLUME-DERIVED ceiling ratio: bin eq4k numerator over the
        # label phase sum (median of each record's own phase sum). Ceiling
        # proxy only, NOT row-by-row attributed fault counts.
        for r in binrows:
            r["ceiling_eq4k_over_psum"] = (r["eq4k"] * 100.0 / psum) if psum > 0 else 0.0
        named_m = statistics.median(r["tail_census"]["named_special"]["mappings"] for r in rl)
        named_r = statistics.median(r["tail_census"]["named_special"]["rss_kib"] for r in rl)
        file_m = statistics.median(r["tail_census"]["file_backed"]["mappings"] for r in rl)
        file_r = statistics.median(r["tail_census"]["file_backed"]["rss_kib"] for r in rl)
        # Hypothetical bounds: non-THP RSS in 4-8 and 8-16 MiB bins
        mid_nonthp = statistics.median(
            sum(r["tail_census"]["bins"][b]["rss_kib"] - r["tail_census"]["bins"][b]["anon_huge_kib"]
                for b in ("4_8mib", "8_16mib")) for r in rl)
        upper_eq4k = mid_nonthp / PAGE_KIB       # every such page faults as 4 KiB
        lower_eqthp = mid_nonthp / THP_KIB       # every such page faults as 2 MiB THP
        tables[lb] = {
            "mappings": mappings, "rss": rss, "anon": anon, "hg": hg, "nh": nh,
            "nonthp": nonthp, "binrows": binrows, "census_rss": census_rss,
            "census_rss_full": census_rss_full,
            "census_anon": census_anon, "gap_recomp": gap_recomp, "gap_stored": gap_stored,
            "gap_any_over": gap_any_over, "peak_rss": peak_rss, "anon_peak": anon_peak,
            "faults": faults, "phases": phases, "psum": psum, "named_m": named_m,
            "named_r": named_r, "file_m": file_m, "file_r": file_r,
            "mid_nonthp": mid_nonthp, "upper_eq4k": upper_eq4k, "lower_eqthp": lower_eqthp,
        }
    return tables


# Fixed headline statistics expected from the committed raw records. Every
# number the prose/generated table relies on is pinned here and asserted in
# main() against values recomputed from results/raw.jsonl.
EXPECTED = {
    "b": {
        "mappings": 403.5, "rss": 1991040, "anon": 1261568, "hg": 73, "nh": 118,
        "nonthp": 729472, "census_rss": 1988052, "census_anon": 1261568,
        "gap_recomp": 0.007935592034400713, "gap_stored": 0.008,
        "peak_rss": 2038999040, "anon_peak": 1291845632, "faults": 204021.5,
        "psum": 203863, "named_m": 6, "named_r": 124, "file_m": 24, "file_r": 3020,
        "mid_nonthp": 726040, "upper_eq4k": 181510, "lower_eqthp": 354.51171875,
        "binrows": [
            {"bin": "lt_2mib", "mappings": 9, "rss_kib": 418, "anon_huge_kib": 0, "vmflags_hg": 0, "vmflags_nh": 2},
            {"bin": "2_4mib", "mappings": 27, "rss_kib": 24, "anon_huge_kib": 0, "vmflags_hg": 1, "vmflags_nh": 0},
            {"bin": "4_8mib", "mappings": 241.5, "rss_kib": 425670, "anon_huge_kib": 18432, "vmflags_hg": 5, "vmflags_nh": 91},
            {"bin": "8_16mib", "mappings": 85, "rss_kib": 585044, "anon_huge_kib": 266240, "vmflags_hg": 26, "vmflags_nh": 25},
            {"bin": "ge_16mib", "mappings": 41, "rss_kib": 976896, "anon_huge_kib": 976896, "vmflags_hg": 41, "vmflags_nh": 0},
        ],
        "phases": {"initial_wave": 73006, "replacement_1000": 68849, "replacement_2000": 29799,
                   "replacement_3000": 13556, "replacement_4000": 13375, "live_peak": 5278,
                   "final_frees": 0},
    },
    "cache2g": {
        "mappings": 399, "rss": 2008806, "anon": 1257472, "hg": 74, "nh": 122,
        "nonthp": 751334, "census_rss": 2005816, "census_anon": 1257472,
        "gap_recomp": 0.007168501604065928, "gap_stored": 0.007,
        "peak_rss": 2057189376, "anon_peak": 1287651328, "faults": 190198,
        "psum": 190038, "named_m": 6, "named_r": 132, "file_m": 24, "file_r": 3008,
        "mid_nonthp": 747912, "upper_eq4k": 186978, "lower_eqthp": 365.19140625,
        "binrows": [
            {"bin": "lt_2mib", "mappings": 9, "rss_kib": 404, "anon_huge_kib": 0, "vmflags_hg": 0, "vmflags_nh": 2},
            {"bin": "2_4mib", "mappings": 3, "rss_kib": 24, "anon_huge_kib": 0, "vmflags_hg": 1, "vmflags_nh": 0},
            {"bin": "4_8mib", "mappings": 256, "rss_kib": 427888, "anon_huge_kib": 18432, "vmflags_hg": 5, "vmflags_nh": 95},
            {"bin": "8_16mib", "mappings": 91, "rss_kib": 621080, "anon_huge_kib": 282624, "vmflags_hg": 28, "vmflags_nh": 25},
            {"bin": "ge_16mib", "mappings": 40, "rss_kib": 956416, "anon_huge_kib": 956416, "vmflags_hg": 40, "vmflags_nh": 0},
        ],
        "phases": {"initial_wave": 73006.5, "replacement_1000": 66546.5, "replacement_2000": 23200,
                   "replacement_3000": 8837, "replacement_4000": 10944, "live_peak": 7504,
                   "final_frees": 0},
    },
    "mi": {
        "mappings": 11, "rss": 1853738, "anon": 1849344, "hg": 2, "nh": 2,
        "nonthp": 4394, "census_rss": 1849656, "census_anon": 1849344,
        "gap_recomp": 0.0012946813411980774, "gap_stored": 0.001,
        "peak_rss": 1898227712, "anon_peak": 1893728256, "faults": 1139,
        "psum": 979.5, "named_m": 6, "named_r": 58, "file_m": 24, "file_r": 3998,
        "mid_nonthp": 24, "upper_eq4k": 6, "lower_eqthp": 0.01171875,
        "binrows": [
            {"bin": "lt_2mib", "mappings": 7, "rss_kib": 280, "anon_huge_kib": 0, "vmflags_hg": 0, "vmflags_nh": 2},
            {"bin": "2_4mib", "mappings": 1, "rss_kib": 8, "anon_huge_kib": 0, "vmflags_hg": 0, "vmflags_nh": 0},
            {"bin": "4_8mib", "mappings": 1, "rss_kib": 24, "anon_huge_kib": 0, "vmflags_hg": 0, "vmflags_nh": 0},
            {"bin": "8_16mib", "mappings": 0, "rss_kib": 0, "anon_huge_kib": 0, "vmflags_hg": 0, "vmflags_nh": 0},
            {"bin": "ge_16mib", "mappings": 2, "rss_kib": 1849344, "anon_huge_kib": 1849344, "vmflags_hg": 2, "vmflags_nh": 0},
        ],
        "phases": {"initial_wave": 595, "replacement_1000": 258, "replacement_2000": 4,
                   "replacement_3000": 43, "replacement_4000": 70, "live_peak": 9,
                   "final_frees": 0},
    },
}


def assert_expected(t):
    """Assert every fixed headline statistic against the recomputed tables.
    Fails closed if raw.jsonl no longer reproduces the published numbers."""
    for lb, exp in EXPECTED.items():
        d = t[lb]
        for k, want in exp.items():
            if k in ("binrows", "phases"):
                continue
            got = d[k]
            if isinstance(want, float):
                assert abs(got - want) < 1e-9, (lb, k, got, want)
            else:
                assert got == want, (lb, k, got, want)
        for i, brow in enumerate(exp["binrows"]):
            for k, want in brow.items():
                got = d["binrows"][i][k]
                assert got == want, (lb, "binrows", i, k, got, want)
        for p, want in exp["phases"].items():
            got = d["phases"][p]
            assert got == want, (lb, "phases", p, got, want)
        # Coverage uses the same per-record phase sum asserted above.
        assert d["psum"] == exp["psum"], (lb, "psum-coverage", d["psum"])
        assert d["psum"] <= d["faults"], (lb, "coverage", d["psum"], d["faults"])
        # Per-bin non-THP consistency and mid-bin bound arithmetic.
        for brow in d["binrows"]:
            assert brow["nonthp_rss_kib"] == brow["rss_kib"] - brow["anon_huge_kib"], (lb, brow)
            # Ceiling ratio: numerator is the bin's non-THP 4-KiB equivalents,
            # denominator is the label's phase-sum median, both from raw.
            assert brow["eq4k"] == brow["nonthp_rss_kib"] / PAGE_KIB, (lb, "eq4k", brow)
            assert brow["ceiling_eq4k_over_psum"] == brow["eq4k"] * 100.0 / d["psum"], (lb, "ceiling", brow)
        assert d["upper_eq4k"] == d["mid_nonthp"] / PAGE_KIB, (lb, "upper_eq4k")
        assert d["lower_eqthp"] == d["mid_nonthp"] / THP_KIB, (lb, "lower_eqthp")
    return True


def self_test():
    """Embedded synthetic self-test: manual exact answers + adversarial
    counterexample. Pure in-memory; writes no files."""
    def mk(rep, label, phase_faults, bins, rollup_rss, faults):
        return {
            "rep": rep, "label": label, "arm": ARMS[label], "scenario": "large_dense",
            "seed": 1, "ops": 100, "peak_rss": 1, "end_rss": 1, "smaps_errors": 0,
            "faults": faults, "anon_huge_peak": 1,
            "tail_phase_minflt": [{"label": p, "minflt_delta": v} for p, v in zip(PHASES, phase_faults)],
            "tail_census": {"label": "live_peak",
                            "bins": {b: dict(mappings=1, rss_kif=0, rss_kib=v, anon_huge_kib=0,
                                             vmflags_hg=0, vmflags_nh=0) for b, v in bins.items()},
                            "named_special": {"mappings": 0, "rss_kib": 0},
                            "file_backed": {"mappings": 0, "rss_kib": 0}},
            "tail_rollup": {"label": "live_peak", "rss_kib": rollup_rss,
                            "anon_huge_kib": 0, "rss_gap_pct": 0.0, "rss_gap_over_5pct": False},
            "tail_host_thp": {"begin": {"enabled": None, "defrag": None,
                                        "khugepaged": {"pages_collapsed": 0, "full_scans": 0,
                                                       "pages_to_scan": 0, "collapse_failed": None}},
                              "end": {"enabled": None, "defrag": None,
                                      "khugepaged": {"pages_collapsed": 0, "full_scans": 0,
                                                     "pages_to_scan": 0, "collapse_failed": None}}},
        }
    # Hand-calculated: 3 records (one per label, rep 1..3 semantics simplified to
    # reps 1..3 via three labels x three reps with identical per-rep values).
    # Faults 1000 = 400+300+200+100+0+0+0. bins sum 1000 KiB, rollup 1000 KiB -> gap 0.
    recs = []
    for rep in (1, 2, 3):
        for lb in LABELS:
            recs.append(mk(rep, lb, [400, 300, 200, 100, 0, 0, 0],
                           {b: 200 for b in BINS}, 1000, 1000))
    by, ops = validate(recs, want=9)
    t = label_tables(by)
    b = t["b"]
    assert b["phases"]["initial_wave"] == 400 and b["phases"]["replacement_2000"] == 200
    assert b["psum"] == 1000
    assert b["psum"] * 100.0 / b["faults"] == 100.0
    assert b["census_rss"] == 1000 and b["gap_recomp"] == 0.0
    assert b["binrows"][0]["eq4k"] == 200 / 4  # manual: 200 KiB of 4-KiB pages = 50 (P425 unit fix: values are already KiB)
    assert b["binrows"][0]["share"] == 20.0           # manual: 200/1000 = 20%
    # Adversarial counterexample: a record with a WRONG phase list must fail.
    bad = mk(4, "b", [1, 2, 3, 4, 5, 6, 7], {bb: 1 for bb in BINS}, 7, 28)
    bad["tail_phase_minflt"] = bad["tail_phase_minflt"][:6]  # drops final_frees
    try:
        validate(recs + [bad], want=10)
    except AssertionError:
        pass
    else:
        raise AssertionError("adversarial record was NOT rejected")
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="P404 results digest (stdlib-only)")
    ap.add_argument("--check-report", metavar="REPORT", default=None,
                    help="regenerate outputs, then verify the report's embedded "
                         "GENERATED BLOCK byte-for-byte against p404_tables.generated.md")
    args = ap.parse_args(argv)
    _run(args)


def extract_stable_block(text):
    """Return the ``=== STABLE REPORT BLOCK BEGIN ... END ===`` segment
    (marker lines inclusive) exactly as it appears in ``text``."""
    begin = text.index("=== STABLE REPORT BLOCK BEGIN")
    begin = text.rindex("\n", 0, begin) + 1
    end = text.index("=== STABLE REPORT BLOCK END ===")
    end = text.index("\n", end) + 1
    return text[begin:end]


def extract_embedded_block(text):
    """Return the ``<!-- GENERATED BLOCK BEGIN ... END -->`` segment
    (marker lines inclusive) exactly as it appears in ``text``."""
    begin = text.index("<!-- GENERATED BLOCK BEGIN")
    begin = text.rindex("\n", 0, begin) + 1
    end = text.index("<!-- GENERATED BLOCK END")
    end = text.index("\n", end) + 1
    return text[begin:end]


def _run(args):
    assert self_test()
    print("self-test: OK (synthetic exact answers verified; adversarial wrong-phase record rejected)")

    with open(MACHINE, encoding="utf8") as f:
        machine = f.read()
    for line in machine.splitlines():
        if line.startswith("git HEAD:"):
            head = line.split(":", 1)[1].strip()
            assert head == EXPECTED_HEAD, f"machine.txt HEAD {head} != expected {EXPECTED_HEAD}"
            print(f"machine.txt HEAD verified: {head}")
        if line.startswith("cpu:"):
            print(f"host/CPU (one-job slot): {line.split(':', 1)[1].strip()}")
        if line.startswith("THP enabled:"):
            print(f"host THP enabled: {line.split(':', 1)[1].strip()}")

    with open(RAW, encoding="utf8") as f:
        recs = [json.loads(ln) for ln in f if ln.strip()]
    by, ops = validate(recs)
    print(f"validated: 30 records, scenario=large_dense, ops={ops} in every record, "
          "rep 1..10 x label b/cache2g/mi exactly once each")

    t = label_tables(by)
    assert_expected(t)
    print("headline assertions: OK (every fixed P404 statistic pinned in EXPECTED matches raw.jsonl)")
    md = []
    md.append("<!-- GENERATED by docs/perf/p404/p404_results_digest.py -- do not edit by hand -->")
    md.append("")
    md.append("=== STABLE REPORT BLOCK BEGIN (embed verbatim) ===")
    md.append("")
    md.append("# P404 `large_dense` tail-diagnostic results (medians over 10 reps; one hosted runner)")
    md.append("")
    md.append("All percentages are given as explicit numerator/denominator. Evidence: "
              "`docs/perf/p404/results/raw.jsonl` (30 records), committed verbatim from the job artifact.")
    md.append("")
    csv_rows = []
    for lb in LABELS:
        d = t[lb]
        md.append(f"## Label `{lb}` (arm {ARMS[lb]})")
        md.append("")
        md.append(f"- mappings (census total, median): {fmt(d['mappings'])}")
        md.append(f"- Rss (rollup, median): {fmt(d['rss'])} KiB; AnonHugePages (rollup, median): {fmt(d['anon'])} KiB")
        md.append(f"- THP fraction of Rss: {pct(d['anon'], d['rss'])}")
        md.append(f"- VmFlags hg count (median): {fmt(d['hg'])}; nh count (median): {fmt(d['nh'])}")
        md.append(f"- Non-THP Rss (Rss - AnonHugePages): {fmt(d['nonthp'])} KiB")
        md.append(f"- Flag overlap (HONEST caveat): raw stores AGGREGATE hg/nh counts only, "
                  f"not per-VMA identity, so the hg/nh INTERSECTION CANNOT be recovered from these "
                  f"aggregates. Test only whether hg+nh exceeds mappings: "
                  f"hg+nh = {fmt(d['hg'] + d['nh'])} vs mappings = {fmt(d['mappings'])} "
                  f"(hg+nh exceeds mappings: {d['hg'] + d['nh'] > d['mappings']}). Under the "
                  f"DISJOINT assumption only, a no-flag residual would be "
                  f"mappings-hg-nh = {fmt(d['mappings'] - d['hg'] - d['nh'])}; this is NOT evidence "
                  f"about the real intersection.")
        md.append(f"- RSS census-to-rollup gap recomputed (FULL census = bins + named_special + file_backed): "
                  f"{pct(abs(d['census_rss_full'] - d['rss']), d['rss'])} "
                  f"(median recomputed {d['gap_recomp']:.3f}%; stored rss_gap_pct median {d['gap_stored']:.3f}%; "
                  f"match: {abs(d['gap_recomp'] - d['gap_stored']) < 0.05}; rss_gap_over_5pct true in >=1/10 reps: {d['gap_any_over']})")
        md.append(f"- Census vs judge totals: census Rss total {fmt(d['census_rss'])} KiB vs judge peak_rss "
                  f"{fmt(d['peak_rss'])} B = {fmt(d['peak_rss'] / 1024.0)} KiB -> {pct(d['census_rss'], d['peak_rss'] / 1024.0)}; "
                  f"census AnonHuge total {fmt(d['census_anon'])} KiB vs judge anon_huge_peak "
                  f"{fmt(d['anon_peak'])} B = {fmt(d['anon_peak'] / 1024.0)} KiB -> {pct(d['census_anon'], d['anon_peak'] / 1024.0)}")
        md.append(f"- Excluded categories (medians): named_special mappings {fmt(d['named_m'])}, Rss {fmt(d['named_r'])} KiB; "
                  f"file_backed mappings {fmt(d['file_m'])}, Rss {fmt(d['file_r'])} KiB")
        md.append("")
        md.append("### D1 census at `live_peak` (medians; shares of total non-THP Rss; 4-KiB fault equivalents; ceiling-vs-phase-sum ratios)\n\n"
                  "WARNING: the `eq4k over phase sum` column is a VOLUME-DERIVED CEILING — the bin's "
                  "non-THP Rss converted to 4-KiB equivalents (median-of-bin non-THP KiB / 4, since the values are already KiB) divided by the "
                  "label's phase-sum median (median of each record's own seven phase deltas). Medians make this a "
                  "computed ceiling PROXY only: it is NOT attribution of actual minflt to any bin or row-by-row "
                  "fault count.")
        md.append("")
        md.append("| bin | mappings | rss_kib | anon_huge_kib | hg | nh | non-THP rss_kib | share of non-THP Rss | 4-KiB fault equivalents | eq4k over phase sum (VOLUME-DERIVED CEILING, not attribution) |")
        md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        tot_eq = 0.0
        for r in d["binrows"]:
            tot_eq += r["eq4k"]
            md.append(f"| {r['bin']} | {fmt(r['mappings'])} | {fmt(r['rss_kib'])} | {fmt(r['anon_huge_kib'])} | "
                      f"{fmt(r['vmflags_hg'])} | {fmt(r['vmflags_nh'])} | {fmt(r['nonthp_rss_kib'])} | "
                      f"{pct(r['nonthp_rss_kib'], d['nonthp'])} | {fmt(r['eq4k'])} | "
                      f"{fmt(r['eq4k'])}/{fmt(d['psum'])} = {r['ceiling_eq4k_over_psum']:.2f}% |")
        md.append("")
        md.append("### D3 phase split (medians; faults and shares)")
        md.append("")
        md.append("| phase | median minflt_delta | share of phase sum | share of full-record faults |")
        md.append("|---|---:|---:|---:|")
        for p in PHASES:
            v = d["phases"][p]
            md.append(f"| {p} | {fmt(v)} | {pct(v, d['psum'])} | {pct(v, d['faults'])} |")
        md.append("")
        md.append(f"- Phase sum (median of each record's own phase sum): {fmt(d['psum'])}; "
                  f"phase-sum vs full-record `faults` ({fmt(d['faults'])}): {pct(d['psum'], d['faults'])}")
        md.append(f"- Total non-THP Rss as 4-KiB fault equivalents: {fmt(tot_eq)} vs full-record faults {fmt(d['faults'])} -> {pct(tot_eq, d['faults'])}")
        md.append(f"- Explicit bound: if ALL non-THP Rss in the 4-8 and 8-16 MiB bins ({fmt(d['mid_nonthp'])} KiB) were "
                  f"huge-backed, those bins would fault as 2-MiB pages = {fmt(d['lower_eqthp'])} fault equivalents "
                  f"(lower); if all were 4-KiB-backed, {fmt(d['upper_eq4k'])} (upper). Comparison: `mi` label's "
                  f"phase fault sum = {fmt(t['mi']['psum'])} (both P404 labels only; no external measurement).")
        md.append("")
        csv_rows.append({
            "label": lb, "mappings_median": fmt(d["mappings"]),
            "rss_kib_median": fmt(d["rss"]), "anon_huge_kib_median": fmt(d["anon"]),
            "thp_fraction": f"{fmt(d['anon'])}/{fmt(d['rss'])}",
            "vmflags_hg_median": fmt(d["hg"]), "vmflags_nh_median": fmt(d["nh"]),
            "nonthp_rss_kib": fmt(d["nonthp"]),
            "census_rollup_gap_pct_recomputed": f"{d['gap_recomp']:.3f}",
            "census_rollup_gap_pct_stored": f"{d['gap_stored']:.3f}",
            "peak_rss_bytes_median": fmt(d["peak_rss"]),
            "anon_huge_peak_bytes_median": fmt(d["anon_peak"]),
            "faults_median": fmt(d["faults"]),
            "phase_sum": fmt(d["psum"]),
            "phase_sum_over_faults": f"{fmt(d['psum'])}/{fmt(d['faults'])}",
            "nonthp_4k_fault_equivalents": fmt(tot_eq),
            **{f"ceiling_eq4k_over_phase_sum_{r['bin']}":
               f"{fmt(r['eq4k'])}/{fmt(d['psum'])} = {r['ceiling_eq4k_over_psum']:.2f}%" for r in d["binrows"]},
            "mid_bins_nonthp_kib": fmt(d["mid_nonthp"]),
            "upper_eq4k_mid_bins": fmt(d["upper_eq4k"]),
            "lower_eqthp_mid_bins": fmt(d["lower_eqthp"]),
        })
        for p in PHASES:
            csv_rows[-1][f"phase_{p}_median"] = fmt(d["phases"][p])
        md.append("")

    md.append("## Declaration")
    md.append("")
    md.append("**None.** This digest reduces evidence only; it declares no mechanism and makes no "
              "GO/NO-GO claim. The +/-25% identification rule is evaluated by the owner against the "
              "raw records. All numbers above derive exclusively from the committed P404 records; "
              "P381 cross-reference, if any, belongs in the report prose and adds no measurement here.")
    md.append("")
    md.append("=== STABLE REPORT BLOCK END ===")

    with open(CSV_OUT, "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        w.writeheader()
        w.writerows(csv_rows)
    with open(MD_OUT, "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(md) + "\n")
    print(f"wrote {CSV_OUT}")
    print(f"wrote {MD_OUT}")

    if args.check_report:
        with open(MD_OUT, encoding="utf8") as f:
            stable = extract_stable_block(f.read())
        with open(args.check_report, encoding="utf8") as f:
            embedded = extract_embedded_block(f.read())
        # Byte-for-byte identity: the report's content between its
        # <!-- GENERATED BLOCK BEGIN/END --> marker lines must equal the full
        # === STABLE REPORT BLOCK BEGIN ... END === segment of the generated
        # file. The report holds one blank padding line just inside each of
        # its outer markers; drop exactly those two newline bytes.
        stable_inner = stable
        embedded_inner = embedded[embedded.index("\n") + 1:embedded.rindex("<!-- GENERATED BLOCK END")]
        assert embedded_inner.startswith("\n") and embedded_inner.endswith("\n")
        embedded_inner = embedded_inner[1:-1]
        if embedded_inner == stable_inner:
            print(f"check-report: PASS (byte-for-byte identity, {len(stable_inner)} bytes)")
        else:
            diff = next((i for i, (a, b) in enumerate(zip(embedded_inner, stable_inner))
                         if a != b), min(len(embedded_inner), len(stable_inner)))
            print(f"check-report: FAIL (embedded block {len(embedded_inner)} bytes vs generated "
                  f"{len(stable_inner)} bytes; first difference at byte {diff})")
            sys.exit(1)


if __name__ == "__main__":
    main()
