#!/usr/bin/env python3
"""P606 slot-2 oracle/validator helpers for p606_s2_digest.py (stdlib-only).

Owned helper module factored out of the digest generator so the digest stays
under 1000 lines. Everything here is shared with the digest through imports:

- the slot-2 record-shape validator (P604-style: scenario/label/rep, D1
  census bins, D5 rss_gap_pct <= 5% gate, D6 host THP non-null, sparse
  cross-table cells with the SS7.1 Sigma-cells cell-sum-vs-census oracle,
  fail-closed vma_order_valid / oracle_cells_match_bins flags, K-list sort +
  byte mods);
- the 20-run journal-order oracle over p606_mech_rules.journal_order();
- per-arm statistics (class x THPeligible non-THP Rss medians with min-max,
  class-none median + share inputs for rule (c));
- the synthetic INTERMEDIATE-zone field builder and the fixture-key stripper
  used by the digest selftest (SYNTHETIC CONTROLS, NOT DATA — never enters a
  report, table, or CSV).

Share definition (rule (c) condition 2), fixed by the documented fixture
magnitudes (fixtures_s2/README.md: pass control "32768 KiB at ~5% share",
fail control "~100%"): the AnonHugePages-backed portion of hg cells is
THP-covered memory, NOT residual, so the share denominator is the whole
cross-table Rss pool: none_share = (class-none non-THP Rss) / (Sum of ALL
cell rss_kib). The share is computed per rep; the MEDIAN of the per-rep
shares is the rule-(c) input. English comments only; no data, no I/O in the
pure functions.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)   # -I strips it; needed for the same-dir imports

import p606_mech_rules as rules   # noqa: E402
import p606_s2_tools as tools     # noqa: E402

SCENARIO = tools.SCENARIO              # large_dense
ARMS = tuple(rules.SLOT2_ARMS)         # 4 arms, frozen order
REPS = rules.REPETITIONS               # 5 -> 20 runs
BINS = ("lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib")
BIN_FIELDS = ("mappings", "rss_kib", "anon_huge_kib")
CLASSES = ("hg", "nh", "none")
ELIGS = ("0", "1", "unknown")
GAP_MAX_PCT = 5.0                      # D5 gate (design SS7.2/P604 SS7.2)
PHASES = ("initial_wave", "replacement_1000", "replacement_2000",
          "replacement_3000", "replacement_4000", "live_peak", "final_frees")
LABEL_PREFIX = tools.LABEL_PREFIX      # p606s2

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def fail(s):
    raise ValueError(s)


def need(cond, msg):
    if not cond:
        fail(msg)


def fin(x, tag):
    need(isinstance(x, (int, float)) and not isinstance(x, bool)
         and math.isfinite(x), f"{tag}: value must be finite, got {x!r}")
    return x


def fmt(x):
    return ("%.4f" % x).rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def med_min_max(vals, tag):
    for v in vals:
        fin(v, tag)
    return statistics.median(vals), min(vals), max(vals)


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
    text = blob.decode("utf-8") if isinstance(blob, (bytes, bytearray)) else blob
    need("\r" not in text, f"{tag}: contains CR bytes")
    rows = [strict_json_loads(l, f"{tag} line {i}")
            for i, l in enumerate(text.splitlines(), 1) if l.strip()]
    need(rows, f"{tag}: empty jsonl")
    return rows


def sha_hex(blob):
    return hashlib.sha256(blob).hexdigest()


def label_for(rep, arm):
    return tools.label_for(rep, arm)

# ---------------------------------------------------------------------------
# Validation (the ONE production validator; fixtures and synthetic controls
# go through the SAME path — P604 discipline)
# ---------------------------------------------------------------------------

def _validate_one(r, where):
    """Per-record shape checks (P604-style, adapted to the slot-2 record
    shape fixed by p606_s2_tools.collect / fixtures_s2)."""
    need(r.get("scenario") == SCENARIO, f"{where}: scenario must be {SCENARIO}")
    arm = r.get("arm")
    need(arm in ARMS, f"{where}: unknown arm {arm!r}")
    rep = r.get("rep")
    need(isinstance(rep, int) and rep in range(1, REPS + 1),
         f"{where}: rep must be 1..{REPS}")
    need(r.get("label") == label_for(rep, arm),
         f"{where}: label must be {label_for(rep, arm)!r}")
    need(r.get("smaps_errors") == 0, f"{where}: smaps_errors must be 0")
    for k in ("seed", "scale", "ops", "checksum"):
        need(r.get(k) is not None, f"{where}: missing {k}")
    ph = r.get("tail_phase_minflt")
    need(isinstance(ph, list) and tuple(p.get("label") for p in ph) == PHASES,
         f"{where}: tail_phase_minflt labels must be {PHASES}")
    need(all(isinstance(p.get("minflt_delta"), int) and p["minflt_delta"] >= 0
             for p in ph), f"{where}: minflt_delta must be non-negative int")
    # D1 census: exactly the 5 bins, non-negative ints.
    c = r.get("tail_census")
    need(isinstance(c, dict) and c.get("label") == "live_peak",
         f"{where}: tail_census must exist at live_peak")
    need(sorted(c.get("bins", {}).keys()) == sorted(BINS),
         f"{where}: census bins must be exactly {BINS}")
    for b in BINS:
        for k in BIN_FIELDS:
            v = c["bins"][b].get(k)
            need(isinstance(v, int) and v >= 0,
                 f"{where}: bin {b} field {k} must be a non-negative int")
    # D5 rollup: rss_gap_pct finite, >= 0, and the <= 5% gate (fail closed).
    ru = r.get("tail_rollup")
    need(isinstance(ru, dict) and ru.get("label") == "live_peak",
         f"{where}: tail_rollup must exist at live_peak")
    need(isinstance(ru.get("rss_kib"), int) and ru["rss_kib"] > 0,
         f"{where}: rollup rss_kib must be a positive int")
    gap = fin(ru.get("rss_gap_pct"), f"{where}: rss_gap_pct")
    need(gap >= 0, f"{where}: rss_gap_pct must be >= 0")
    need(gap <= GAP_MAX_PCT,
         f"{where}: D5 gate FAILED: rss_gap_pct {gap}% > {GAP_MAX_PCT}% "
         "(rep INVALID; digest aborts, never tolerated)")
    # D6 host THP: begin/end enabled/defrag non-null (SS7.3).
    h = r.get("tail_host_thp")
    need(isinstance(h, dict) and "begin" in h and "end" in h,
         f"{where}: tail_host_thp begin/end required (D6)")
    for side in ("begin", "end"):
        s_ = h[side]
        need(s_.get("enabled") is not None and s_.get("defrag") is not None,
             f"{where}: tail_host_thp.{side} enabled/defrag null (D6)")
    # Cross-table: judge flags + SS7.1 Sigma-cells oracle.
    xt = r.get("tail_xtable")
    need(isinstance(xt, dict) and xt.get("label") == "live_peak",
         f"{where}: tail_xtable must exist at live_peak")
    cells = xt.get("cells")
    need(isinstance(cells, dict), f"{where}: tail_xtable.cells must be a dict")
    cell_sum = {"vmas": 0, "rss_kib": 0, "anon_huge_kib": 0}
    for ckey, cell in cells.items():
        parts = ckey.split("|")
        need(len(parts) == 3 and parts[0] in BINS and parts[1] in CLASSES
             and parts[2] in ELIGS,
             f"{where}: bad cell key {ckey!r} (bin|class|THPeligible)")
        need(isinstance(cell.get("vmas"), int) and cell["vmas"] > 0,
             f"{where}: cell {ckey}: vmas must be positive (sparse emission)")
        for k in ("rss_kib", "anon_huge_kib"):
            need(isinstance(cell.get(k), int) and cell[k] >= 0,
                 f"{where}: cell {ckey}: {k} must be a non-negative int")
        need(cell["anon_huge_kib"] <= cell["rss_kib"],
             f"{where}: cell {ckey}: AnonHugePages must not exceed Rss")
        if parts[1] == "hg":
            need(isinstance(cell.get("hg_zero_ah"), int)
                 and cell["hg_zero_ah"] >= 0,
                 f"{where}: hg cell {ckey}: hg_zero_ah counter required")
        else:
            need("hg_zero_ah" not in cell,
                 f"{where}: non-hg cell {ckey} must not carry hg_zero_ah")
        for k in cell_sum:
            cell_sum[k] += cell[k]
    bin_sum = {"vmas": sum(c["bins"][b]["mappings"] for b in BINS),
               "rss_kib": sum(c["bins"][b]["rss_kib"] for b in BINS),
               "anon_huge_kib": sum(c["bins"][b]["anon_huge_kib"] for b in BINS)}
    need(cell_sum == bin_sum,
         f"{where}: SS7.1 Sigma-cells oracle FAILED: Sum cells {cell_sum} != "
         f"Sum census bins {bin_sum} (rep INVALID)")
    # VMA-order + judge oracle flags: present AND literally true (fail closed
    # on a missing flag too — no silent defaults).
    need("vma_order_valid" in xt and xt["vma_order_valid"] is True,
         f"{where}: vma_order_valid must be present and literally true "
         "(VMA address order start >= prev_end)")
    need("oracle_cells_match_bins" in xt and xt["oracle_cells_match_bins"] is True,
         f"{where}: oracle_cells_match_bins must be present and literally true")
    need(isinstance(xt.get("dual_flagged_vmas"), int)
         and xt["dual_flagged_vmas"] >= 0,
         f"{where}: dual_flagged_vmas scalar must be published")
    # K list: <= 16 examples, non-THP Rss DESCENDING (ties by ascending start),
    # byte mods = value % 2 MiB.
    kl = r.get("tail_klist")
    need(isinstance(kl, dict) and kl.get("label") == "live_peak",
         f"{where}: tail_klist must exist at live_peak")
    ex = kl.get("examples")
    need(isinstance(ex, list) and len(ex) <= 16,
         f"{where}: tail_klist.examples must be a list of at most 16")
    prev = None
    for e in ex:
        need(isinstance(e, dict), f"{where}: klist example must be an object")
        for k in ("start", "size", "rss_kib", "anon_huge_kib"):
            need(isinstance(e.get(k), int) and e[k] >= 0,
                 f"{where}: klist field {k} must be a non-negative int")
        need(e.get("start_mod_2mib") == e["start"] % (2 << 20),
             f"{where}: klist start_mod_2mib must equal start % 2 MiB (bytes)")
        need(e.get("size_mod_2mib") == e["size"] % (2 << 20),
             f"{where}: klist size_mod_2mib must equal size % 2 MiB (bytes)")
        need(e.get("class") in CLASSES, f"{where}: klist class invalid")
        need(e.get("thp_eligible") in ELIGS, f"{where}: klist thp_eligible invalid")
        need(isinstance(e.get("prev_is_hg"), bool),
             f"{where}: klist prev_is_hg must be a bool")
        nontp = e["rss_kib"] - e["anon_huge_kib"]
        if prev is not None:
            need(prev[0] > nontp or (prev[0] == nontp and prev[1] <= e["start"]),
                 f"{where}: klist must be sorted by non-THP Rss DESCENDING "
                 "(ties by ascending start)")
        prev = (nontp, e["start"])


def validate_rows(rows, tag="records", full=True):
    """Fail-closed validation over the record list; returns (by, ordered)
    where `ordered` follows the frozen journal order and `by` is keyed
    (rep, arm). full=True enforces the exact 20-run journal sequence
    (run-order oracle); full=False validates a single arm's 5 reps (the
    per-variant fixture checks in --selftest)."""
    for r in rows:
        _validate_one(r, f"{tag} arm={r.get('arm')} rep={r.get('rep')}")
    by = {}
    for r in rows:
        key = (r["rep"], r["arm"])
        need(key not in by, f"{tag}: duplicate (rep, arm) {key}")
        by[key] = r
    if full:
        expected = rules.journal_order()
        got = [(r.get("arm"), r.get("rep")) for r in rows]
        need(got == expected,
             f"{tag}: run-order oracle FAILED: record sequence {got[:4]}... "
             f"!= frozen journal_order() {expected[:4]}... (20-run order)")
        need(len(rows) == len(ARMS) * REPS,
             f"{tag}: wrong record count {len(rows)}, want {len(ARMS) * REPS}")
        need(len(by) == len(ARMS) * REPS, f"{tag}: duplicate records present")
    else:
        arms = sorted({r["arm"] for r in rows})
        need(len(arms) == 1, f"{tag}: partial validation spans arms {arms}")
        need(sorted(by) == [(rep, arms[0]) for rep in range(1, REPS + 1)],
             f"{tag}: partial validation needs reps 1..{REPS} of one arm")
    ordered = [by[(rep, arm)] for arm, rep in expected] if full \
        else [by[(rep, rows[0]["arm"])] for rep in range(1, REPS + 1)]
    return by, ordered


# ---------------------------------------------------------------------------
# Per-arm statistics (medians over the 5 diagnostic reps, with min-max)
# ---------------------------------------------------------------------------

def arm_stats(ordered, arm):
    """Per-arm medians (min-max): class x THPeligible non-THP Rss, class-none
    non-THP Rss + share (rule (c) inputs), D5 gaps, D6 host fields, K-list of
    the median rep."""
    st = {"arm": arm, "groups": {}, "gaps": [], "gap_ok": True, "d6": [],
          "klist_rows": ordered[REPS // 2]["tail_klist"]["examples"]}
    none_vals, share_vals, total_vals, dual_vals, nk_vals = [], [], [], [], []
    seen_groups = set()
    per_rep = []
    for r in ordered:
        cells = r["tail_xtable"]["cells"]
        groups = {}
        for ckey, cell in cells.items():
            b, cls, elig = ckey.split("|")
            g = f"{cls}|{elig}"
            acc = groups.setdefault(g, [0, 0])
            acc[0] += cell["rss_kib"] - cell["anon_huge_kib"]   # non-THP Rss
            acc[1] += cell["rss_kib"]                           # whole Rss
            seen_groups.add(g)
        none_non = sum(v[0] for g, v in groups.items() if g.split("|")[0] == "none")
        total_rss = sum(v[1] for v in groups.values())
        need(total_rss > 0, f"{arm}: cross-table Rss pool must be positive")
        none_vals.append(none_non)
        share_vals.append(none_non / total_rss)
        total_vals.append(sum(v[0] for v in groups.values()))   # non-THP total
        per_rep.append(groups)
        ru = r["tail_rollup"]
        st["gaps"].append(ru["rss_gap_pct"])
        if ru["rss_gap_pct"] > GAP_MAX_PCT:
            st["gap_ok"] = False
        st["d6"].append((r["tail_host_thp"]["begin"].get("enabled"),
                         r["tail_host_thp"]["begin"].get("defrag")))
        dual_vals.append(r["tail_xtable"]["dual_flagged_vmas"])
        nk_vals.append(len(r["tail_klist"]["examples"]))
    for g in sorted(seen_groups):
        st["groups"][g] = med_min_max([pr.get(g, [0, 0])[0] for pr in per_rep],
                                      f"{arm}/{g}/nonthp")
    st["none"] = med_min_max(none_vals, f"{arm}/none_nonthp")
    st["none_share"] = med_min_max(share_vals, f"{arm}/none_share")
    st["nonthp_total"] = med_min_max(total_vals, f"{arm}/nonthp_total")
    st["dual"] = med_min_max(dual_vals, f"{arm}/dual")
    st["n_klist"] = med_min_max(nk_vals, f"{arm}/n_klist")
    st["gap_med"] = med_min_max(st["gaps"], f"{arm}/gap")
    return st



# ---------------------------------------------------------------------------
# Selftest-only synthetic helpers (SYNTHETIC CONTROLS, NOT DATA)
# ---------------------------------------------------------------------------

def _strip_fixture_keys(rec):
    drop = set(tools.FIXTURE_ONLY_KEYS) | {"fixture_file", "label", "rep",
                                           "slot_arm", "host"}
    return {k: v for k, v in rec.items() if k not in drop}


def zone_fields(none_kib):
    """Synthetic INTERMEDIATE-zone diagnostic fields (design SS8(d)): class-none
    median strictly between the rule-(c) ceiling and the refutation floor.
    SYNTHETIC CONTROL, NOT DATA."""
    cells = {"ge_16mib|none|unknown": {"vmas": 1, "rss_kib": none_kib,
                                       "anon_huge_kib": 0},
             "ge_16mib|hg|1": {"vmas": 1, "rss_kib": 20, "anon_huge_kib": 0,
                               "hg_zero_ah": 1}}
    bin_rss = sum(c["rss_kib"] for c in cells.values())
    bin_ah = sum(c["anon_huge_kib"] for c in cells.values())
    bins = {b: {"mappings": 0, "rss_kib": 0, "anon_huge_kib": 0}
            for b in BINS}
    bins["ge_16mib"] = {"mappings": 2, "rss_kib": bin_rss, "anon_huge_kib": bin_ah}
    xtable = {"label": "live_peak", "cells": cells, "dual_flagged_vmas": 0,
              "vma_order_valid": True, "oracle_cells_match_bins": True}
    klist = {"label": "live_peak", "examples": [
        {"start": 8 * (2 << 20), "size": 20 * (2 << 20), "start_mod_2mib": 0,
         "size_mod_2mib": 0, "class": "none", "thp_eligible": "unknown",
         "rss_kib": none_kib, "anon_huge_kib": 0, "prev_is_hg": False},
        {"start": 2 * (2 << 20), "size": 4 * (2 << 20), "start_mod_2mib": 0,
         "size_mod_2mib": 0, "class": "hg", "thp_eligible": "1",
         "rss_kib": 20, "anon_huge_kib": 0, "prev_is_hg": True}]}
    return {"tail_xtable": xtable, "tail_klist": klist,
            "tail_census": {"label": "live_peak", "bins": bins},
            "tail_rollup": {"label": "live_peak", "rss_kib": bin_rss,
                            "rss_gap_pct": 0.0}}

