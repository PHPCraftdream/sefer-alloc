#!/usr/bin/env python3
"""P603 preregistered decision rules (design §9, registered BEFORE any P603
data). Imported by p603_results_digest.py; constants and criteria here are
FINAL — they must not change after this point without a new preregistration."""
from __future__ import annotations

THP_ARMS = ("sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
            "sefer_stack_b")
SUB8_BINS = ("lt_2mib", "2_4mib", "4_8mib")           # sub-8 MiB bins (row a1)
MID_BINS = ("4_8mib", "8_16mib")                      # advice-eligible bins (row b)
THP_FLOOR_KIB = 2048.0                                 # 2 MiB THP granule (row b proxy)

# ---------------------------------------------------------------------------
# Preregistered at implementation, BEFORE any P603 data (design SS9 row a1,
# bin-level form). Each threshold is justified by the data model, not fitted
# to any observed outcome; the committed fixture (two rep-sets of the SAME
# allocator) is the natural NEGATIVE CONTROL and must NOT hit these.
# ---------------------------------------------------------------------------
# A1_SHIFT: "SHIFTED" = the min-max ranges of the 5-rep non-THP Rss in a bin
#   do NOT overlap between the thp arm and the same-slot `sefer`. A range
#   test (not a median test) is required so 5-rep jitter cannot fake a
#   boundary shift: medians can differ while every rep overlaps.
# A1_NH_SHARE: "nh-dominated" = the bucket is nh-flagged on at least HALF its
#   VMAs: nh * NH_DOMINANT_FACTOR >= mappings (`mappings` is the count of
#   VMAs in the bin). A bare nh > 0 is too weak: a single stray nh VMA is not
#   a concentration.
# A1_DOMINANT_SHARE = 0.50: preregistered before any P603 data; with 5 bins a
#   share below 1/5 is impossible (Dirichlet: the argmax of 5 non-negative bins
#   always carries >= 1/5 of the total), so 0.20 was mathematically dead; 0.5
#   is the MAJORITY rule — a bucket is dominant only when it carries at least
#   half (share >= A1_DOMINANT_SHARE, i.e. >= semantics) of the arm's total
#   non-THP Rss. Orientation: P404 `b`
#   (docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md:27) has bin 4-8 MiB
#   at 55.83% and 8-16 MiB at 43.70% of non-THP Rss, so on P404-b-like data a
#   dominant bucket exists yet the threshold is not soft.
# NH_DOMINANT_FACTOR = 2: nh-dominated means nh * NH_DOMINANT_FACTOR >=
#   mappings — the bucket is nh-flagged on at least half its VMAs.
# A1_MIN_ARMS = 2: SUPPORTED requires the criteria above met for >= 2 of the
#   4 thp arms; a single-arm hit could be a one-off host/kernel artifact.
A1_DOMINANT_SHARE = 0.50
A1_MIN_ARMS = 2
NH_DOMINANT_FACTOR = 2


def fmt(v):
    """Exact median display: integers without trailing .0, fractional
    medians preserved (never silently rounds a half count to a whole)."""
    return str(int(v)) if float(v).is_integer() else f"{v}"


def dominant_bucket(st):
    """The ONE 'dominant bucket' definition (preregistered): the argmax bin of
    the arm's per-bin median non-THP Rss, valid only if the arm's total
    non-THP Rss > 0 AND that bucket carries >= A1_DOMINANT_SHARE of the
    total; returns (bucket, share) with bucket=None when the definition fails
    (zero total or share < threshold)."""
    bucket, share, _ = _dominant_parts(st)
    return bucket, share


def _dominant_parts(st):
    """Internal: (bucket, share, miss_reason) for the unified dominant-bucket
    definition. miss_reason is '' when the definition holds, else a
    self-describing fragment naming bucket names and percentages."""
    total = st["nonthp_total"]
    if total == 0:
        return None, 0.0, "zero non-THP Rss"
    top = max(st["bins"], key=lambda b: st["bins"][b]["nonthp"][0])
    share = st["bins"][top]["nonthp"][0] / total
    if share < A1_DOMINANT_SHARE:
        return None, share, (f"top bucket {top} carries only "
                             f"{share * 100.0:.1f}% < "
                             f"{A1_DOMINANT_SHARE * 100.0:.0f}% of non-THP Rss")
    return top, share, ""


def a1_bin_level(st_sefer, stats):
    """Bin-level a1 with the PREREGISTERED numeric criteria: per thp arm,
    (i)+(ii) the ONE unified dominant-bucket definition (dominant_bucket:
    argmax of per-bin median non-THP Rss, total > 0, share >=
    A1_DOMINANT_SHARE) and it is sub-8 MiB, (iii) it is nh-dominated
    (nh * NH_DOMINANT_FACTOR >= mappings), and (iv) the 5-rep non-THP Rss
    RANGE in the 4-8 MiB bin is disjoint from same-slot sefer's (SHIFTED;
    range test, not median). NO short-circuit: every criterion's status is
    computed and reported for EVERY arm independently; an arm HITS only if
    all criteria pass; misses still list every criterion's status."""
    hits, misses = [], []
    for arm in THP_ARMS:
        st = stats[arm]
        db, share, dmiss = _dominant_parts(st)
        parts = []
        parts.append(f"dominant={db if db is not None else 'none (' + dmiss + ')'}")
        a_lo, a_hi = st["bins"]["4_8mib"]["nonthp"][1], st["bins"]["4_8mib"]["nonthp"][2]
        s_lo, s_hi = (st_sefer["bins"]["4_8mib"]["nonthp"][1],
                      st_sefer["bins"]["4_8mib"]["nonthp"][2])
        ok_shift = not (a_lo <= s_hi and s_lo <= a_hi)
        parts.append(f"shifted={'YES' if ok_shift else 'NO'} (arm {fmt(a_lo)}-"
                     f"{fmt(a_hi)} vs sefer {fmt(s_lo)}-{fmt(s_hi)}: "
                     + ("SHIFTED" if ok_shift else "OVERLAP: NOT SHIFTED") + ")")
        if db is not None:
            mappings = st["bins"][db]["mappings"][0]
            nh = st["bins"][db]["vmflags_nh"][0]
            ok_nh = nh * NH_DOMINANT_FACTOR >= mappings
            if ok_nh:
                parts.append(f"nh-dominated=YES (nh {fmt(nh)} >= mappings/2 = "
                             f"{fmt(mappings / 2.0)})")
            else:
                parts.append(f"nh-dominated=NO (not nh-dominated: nh {fmt(nh)} < "
                             f"mappings/2 = {fmt(mappings / 2.0)} via "
                             f"NH_DOMINANT_FACTOR={NH_DOMINANT_FACTOR})")
            ok_sub8 = db in SUB8_BINS
            parts.append("dominant sub-8 MiB="
                         + ("YES" if ok_sub8 else f"NO ({db} not sub-8 MiB)"))
        else:
            ok_nh = ok_sub8 = False
            parts.append("nh-dominated=NO (not nh-dominated: no dominant bucket)")
            parts.append("dominant sub-8 MiB=NO (no dominant bucket)")
        frag = f"{arm}: " + "; ".join(parts)
        if db is not None and ok_nh and ok_sub8 and ok_shift:
            hits.append(frag + f" (dominant {db} carries {share * 100.0:.1f}% "
                        f"of non-THP Rss): SHIFTED")
        else:
            misses.append(frag)
    return hits, misses


def row_b_proxy(stats):
    """Row b descriptive proxy ONLY (needs Variant B Rss weights): per thp
    arm, non-THP Rss in the advice-eligible bins (4-8 + 8-16 MiB) and the
    8-16 MiB bin's AnonHugePages median vs the 2 MiB granule."""
    out = []
    for arm in THP_ARMS:
        st = stats[arm]
        mid = sum(st["bins"][b]["nonthp"][0] for b in MID_BINS)
        a816 = st["bins"]["8_16mib"]["anon_huge_kib"][0]
        floors = a816 / THP_FLOOR_KIB
        out.append(f"{arm}: non-THP Rss in 4-8+8-16 MiB bins "
                   f"{fmt(st['bins']['4_8mib']['nonthp'][0])}+{fmt(st['bins']['8_16mib']['nonthp'][0])}"
                   f"={fmt(mid)} KiB; 8-16 MiB AnonHugePages median {fmt(a816)} KiB "
                   f"(= {fmt(floors)} x 2 MiB granule)")
    return out


def _e_dominant_detail(stats):
    """Per-arm dominant-bucket detail for row e: one fragment per thp arm,
    naming the arm and why its dominant bucket is missing (with the top
    share inline) when the unified definition fails."""
    return [f"{arm}: no dominant bucket ({_dominant_parts(stats[arm])[2]}, "
            f"top share {_dominant_parts(stats[arm])[1] * 100.0:.1f}%)"
            for arm in THP_ARMS]


def decision_table(stats, host_mode, all_gap_ok, invalid_reps, gap_max_pct):
    """Automatic application of design SS9 rows a1/a2/b/c/d/e, each verdict
    GATED on the D5 oracle (SS8.1): if rss_gap_pct > gap_max_pct in at least
    one rep of ANY arm, that rep is INVALID and rows a1/a2/b/c/d print VOID
    (no SUPPORTED may survive a failed oracle); ONLY row e still prints its
    NO-GO verdict. Otherwise SS7.2's resolution power is enforced in code:
    only host-mode gating, row e and BIN-LEVEL row a1 are resolvable; a2/b/c/d
    print UNDECIDABLE EXPLICITLY regardless of their descriptive condition."""
    st_sefer = stats["sefer"]
    rows = []
    # D5 oracle gate (SS8.1): one failed rep voids every attribution row.
    void_why = "; ".join(f"void: D5 oracle failed in rep {rep} of arm {arm} "
                         f"(rss_gap_pct={stats[arm]['gaps'][rep - 1]}% > "
                         f"{gap_max_pct}%: rep INVALID)"
                         for arm, rep in invalid_reps)
    VOID = ("VOID (D5 oracle failed in at least one rep; SS8.1: that rep is "
            "INVALID and the slot attribution is UNDECIDABLE)")
    # row e: mode never/null, oracle SS8 fails, or no dominant bucket (the
    # ONE unified definition, per arm).
    no_dom = all(dominant_bucket(stats[a])[0] is None for a in THP_ARMS)
    e_triggers = host_mode == "never" or not all_gap_ok or no_dom
    e_why = []
    if host_mode == "never":
        e_why.append(f"D6 host mode {host_mode}")
    if not all_gap_ok:
        e_why.append("D5 rss_gap_pct > 5% in at least one rep (SS8.1: rep INVALID)")
    if no_dom:
        e_why.append("no dominant non-THP bucket on any thp arm: "
                     + "; ".join(_e_dominant_detail(stats)))
    rows.append(("e", "mode never/null, oracle SS8 fails, or no dominant bucket",
                 "TRIGGERED (row-e condition met per §9: attribution UNDECIDABLE "
                 "-> NO-GO from this diagnostic; resolved by Variant A)" if e_triggers else
                 ("NOT SUPPORTED (host mode %s recorded, D5 oracle passes, dominant "
                  "buckets exist)" % host_mode),
                 "; ".join(e_why) if e_why else "conditions not met"))
    # row a1 (BIN-LEVEL only; Rss-weighted form needs Variant B).
    detail = ""
    if not all_gap_ok:
        a1, detail = VOID, void_why
    elif host_mode == "madvise":
        hits, misses = a1_bin_level(st_sefer, stats)
        detail = "; ".join(hits + misses)
        a1 = (f"SUPPORTED at BIN level ({len(hits)}/{len(THP_ARMS)} thp arms meet the "
              "preregistered criteria, >= A1_MIN_ARMS; H4 dominant on a madvise host; "
              "Rss-weighted form UNDECIDABLE-under-Variant-A)"
              if len(hits) >= A1_MIN_ARMS else
              f"NOT SUPPORTED at bin level ({len(hits)}/{len(THP_ARMS)} thp arms meet the "
              "preregistered criteria, < A1_MIN_ARMS = 2)")
    else:
        detail = (f"row a1 requires madvise; D6 recorded {host_mode}")
        a1 = "UNDECIDABLE-under-Variant-A"
    rows.append(("a1", "madvise; nh-flagged sub-8 MiB concentration, boundary shifted "
                 "vs same-slot sefer (bin-level)", a1, detail))
    # row a2: attribution possible at bin level, lever question not resolvable.
    if not all_gap_ok:
        a2, cond = VOID, void_why
    elif host_mode == "always":
        hits, _ = a1_bin_level(st_sefer, stats)
        cond = "nh-dominated census observed" if hits else "nh-dominated census NOT observed"
        a2 = ("UNDECIDABLE-under-Variant-A (attribution recordable at bin level, "
              "but the lever question is NOT resolvable from this slot)")
    else:
        cond = f"requires always; D6 recorded {host_mode}"
        a2 = "UNDECIDABLE-under-Variant-A"
    rows.append(("a2", "always; same nh-dominated census", a2, cond))
    # row b: needs Rss weights (Variant B).
    if not all_gap_ok:
        rows.append(("b", "any non-never mode; non-huge Rss dominated by advice-eligible "
                     "bins' unadvised weight (8-16 MiB, AnonHugePages ~= 2 MiB floor)",
                     VOID, void_why))
    else:
        rows.append(("b", "any non-never mode; non-huge Rss dominated by advice-eligible "
                     "bins' unadvised weight (8-16 MiB, AnonHugePages ~= 2 MiB floor)",
                     "UNDECIDABLE-under-Variant-A (criterion weighs unadvised Rss; "
                     "needs Variant B flag-keyed Rss sub-sums)",
                     "; ".join(row_b_proxy(stats))))
    # row c: bin counts do not separate H4 from H7 (Variant B).
    rows.append(("c", "any non-never mode; non-huge Rss dominated by small-segment "
                 "mappings", VOID if not all_gap_ok else
                 "UNDECIDABLE-under-Variant-A (bin-level counts do not "
                 "separate H4 from H7; needs Variant B)",
                 void_why if not all_gap_ok else
                 "the bin an ordinary small-segment VMA lands in is NOT established "
                 "(design SS9 row c); small segments ARE advised by default (SS4)"))
    # row d: needs flag-keyed AnonHugePages (Variant B).
    hg_sums = {a: sum(stats[a]["bins"][b]["vmflags_hg"][0] for b in stats[a]["bins"])
               for a in THP_ARMS}
    rows.append(("d", "any non-never mode; hg-flagged VMAs show AnonHugePages ~= 0",
                 VOID if not all_gap_ok else
                 "UNDECIDABLE-under-Variant-A (aggregate bins carry hg/nh COUNTS only, "
                 "not flag-conditioned AnonHugePages; needs Variant B)",
                 void_why if not all_gap_ok else
                 "hg counts per thp arm (all bins): "
                 + ", ".join(f"{a}={fmt(v)}" for a, v in sorted(hg_sums.items()))))
    return rows
