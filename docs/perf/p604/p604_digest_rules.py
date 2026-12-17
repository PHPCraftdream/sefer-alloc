#!/usr/bin/env python3
"""P604 preregistered decision rules (design
docs/perf/P604_DENSE_THP_VMA_DETAIL_DESIGN.md §8, registered BEFORE any P604
data). Imported by p604_results_digest.py; constants and criteria here are
FINAL — they must not change after this point without a new preregistration.

Decision question (§4): what physically carries the non-THP Rss residual
(Σ(Rss − AnonHugePages)) of a thp arm — the exhaustive three-class split
hg / nh / none of the cross-table (§5, key = D1 bin × class × THPeligible,
priority nh > hg fixed in advance)? One rule, not new numbers:

- A class SUPPORTS on an arm iff its share of the arm's non-THP Rss
  (KiB/KiB, median over the 5 diagnostic reps) >= DOMINANT_SHARE (>=
  semantics), modeled on P603's A1_DOMINANT_SHARE = 0.50
  (docs/perf/p603/p603_digest_rules.py:40-42).
- An OUTCOME requires the class to support on >= MIN_ARMS of the 4 thp arms,
  modeled on P603's A1_MIN_ARMS = 2 (p603_digest_rules.py:41).
- The split is EXHAUSTIVE (per-VMA class fractions sum to 1), so the argmax
  of three classes is always >= 1/3 — strictly below DOMINANT_SHARE = 0.5 —
  i.e. the threshold is NOT trivially true (unlike P603's dead 0.20) and is
  reachable whenever a class really carries a majority (reachability is
  proven programmatically in `reachability_report` / digest --selftest).
- Zero base: an arm with median Σ(Rss−AH) = 0 supports NO outcome (reason
  "zero non-THP Rss"), modeled on P603 (p603_digest_rules.py:66-67).
- Tie: two classes at exactly 0.50 each (or equal top shares) give NO
  dominant class on that arm — recorded as the tie outcome branch.
- TH11 (hg cells with THPeligible = 0) is DESCRIPTIVE ONLY, printed with the
  hg-dominant outcome, NEVER gated on a threshold (design §4).
"""
from __future__ import annotations

THP_ARMS = ("sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
            "sefer_stack_b")
CLASSES = ("hg", "nh", "none")            # exhaustive per-VMA class split (§4)
ELIGS = ("0", "1", "unknown")             # THPeligible {0, 1, unknown} (§4)

# ---------------------------------------------------------------------------
# Preregistered at implementation, before any P604 data (design §8). Each
# threshold is justified by the data model, not fitted to any observed
# outcome: the split is exhaustive, so the argmax class of an arm always
# carries >= 1/3 of the arm's non-THP Rss; 0.5 (strict majority, >=
# semantics) is therefore above the Dirichlet floor — not trivially true —
# and reachable whenever one class really carries a majority. The committed
# fixture (relabeled real P404 records + synthetic cross-table fields) is a
# NEGATIVE CONTROL base and must NOT hit these outcomes as committed.
# ---------------------------------------------------------------------------
DOMINANT_SHARE = 0.50
MIN_ARMS = 2
GAP_MAX_PCT = 5.0

OUTCOME_NEXT_STEP = {
    "none": ("candidate lever: cover no-flag extents with advice; price "
             "estimate per P316/P415 (P415:35: `large` RSS price "
             "sefer_thp2 +153.0 MiB VIOLATION) and card-162 memory rule; "
             "H8/H10 separation is a separate future step (K list, none-VMA "
             "size vs the {2, 4} MiB suffix set of §4.1, advice-telemetry slot)"),
    "hg": ("host/defrag/khugepaged step; re-run the slot with host THP "
           "always (P603 design §9 row a2); THPeligible=0 share printed "
           "descriptively"),
    "nh": ("residual-pin step (audit the sources of the MADV_NOHUGEPAGE pin)"),
    "undecidable": ("attribution UNDECIDABLE at this resolution; read the "
                    "per-arm top class and the K list descriptively; the "
                    "threshold is NOT lowered post-hoc"),
}


def fmt(v):
    """Exact median display: integers without trailing .0, fractional
    medians preserved (never silently rounds a half count to a whole)."""
    return str(int(v)) if float(v).is_integer() else f"{v}"


def class_share_detail(share):
    return f"{share * 100.0:.1f}% >= {DOMINANT_SHARE * 100.0:.0f}%"


def _class_stats(st):
    """Per-class (non-THP Rss KiB, median over reps) and the arm total.
    `st` is the per-arm stats dict built by the digest; per-class medians
    live in st['classes'][cls] = (median, min, max) of Σ(Rss−AH) over the
    cells of that class; st['nonthp_total'] is the median total."""
    return {c: st["classes"][c][0] for c in CLASSES}


def arm_dominant(st):
    """THE ONE dominant-class definition (preregistered): the argmax class
    of the arm's per-class MEDIAN non-THP Rss, valid only if the arm's total
    median non-THP Rss > 0 AND that class carries >= DOMINANT_SHARE of the
    total (>= semantics) AND it is not an exact 0.50/0.50 tie with another
    class. Returns (class_or_None, share, miss_reason); miss_reason is ''
    when the definition holds, else a self-describing fragment."""
    shares = _class_stats(st)
    total = st["nonthp_total"]
    if total == 0:
        return None, 0.0, "zero non-THP Rss (median Σ(Rss-AH) = 0): the arm supports NO outcome"
    order = sorted(CLASSES, key=lambda c: (-shares[c], c))
    top = order[0]
    share = shares[top] / total
    if share < DOMINANT_SHARE:
        return None, share, (f"no dominant class (top class {top} carries only "
                             f"{share * 100.0:.1f}% < "
                             f"{DOMINANT_SHARE * 100.0:.0f}% of non-THP Rss)")
    tie = any(shares[c] / total >= DOMINANT_SHARE for c in order[1:])
    if tie:
        tied = [c for c in order if shares[c] / total >= DOMINANT_SHARE]
        return None, share, ("tie: classes " + "/".join(tied)
                             + " each carry >= "
                             f"{DOMINANT_SHARE * 100.0:.0f}% of non-THP Rss; "
                             "no dominant class on this arm (tie branch)")
    return top, share, ""


def th11_share(st):
    """TH11 DESCRIPTOR (design §4: no threshold): median share of the arm's
    non-THP Rss carried by hg-class cells with THPeligible = '0'."""
    total = st["nonthp_total"]
    if total == 0:
        return 0.0
    return st["th11"][0] / total


def per_arm_dominants(stats):
    """Per-thp-arm dominant fragments for the decision table; no
    short-circuit: every arm's status (dominant class or its miss reason)
    is computed and reported."""
    frags = []
    for arm in THP_ARMS:
        st = stats[arm]
        dom, share, miss = arm_dominant(st)
        if dom is not None:
            frags.append(f"{arm}: dominant class {dom} "
                         f"({class_share_detail(share)})")
        else:
            frags.append(f"{arm}: {miss} "
                         f"(top share {share * 100.0:.1f}%)")
    return frags


def decision_table(stats, host_mode, all_gap_ok, invalid_reps, gap_max_pct):
    """Automatic application of the preregistered §8 table: one outcome row
    per registered outcome (none/hg/nh dominant, tie/diffuse UNDECIDABLE),
    each verdict GATED on the D5 oracle (§7.2 rss_gap_pct): if
    rss_gap_pct > gap_max_pct in at least one rep of ANY arm, that rep is
    INVALID and every outcome prints VOID. TH11 is printed descriptively
    with the hg branch; the threshold is never lowered post-hoc."""
    void_why = "; ".join(
        f"void: D5 oracle failed in rep {rep} of arm {arm} "
        f"(rss_gap_pct={stats[arm]['gaps'][rep - 1]}% > {gap_max_pct}%: rep INVALID)"
        for arm, rep in invalid_reps)
    VOID = ("VOID (D5 oracle failed in at least one rep; §7.2: that rep is "
            "INVALID and the slot attribution is UNDECIDABLE)")
    counts = {c: 0 for c in CLASSES}
    for arm in THP_ARMS:
        dom = arm_dominant(stats[arm])[0]
        if dom is not None:
            counts[dom] += 1
    detail_arms = "; ".join(per_arm_dominants(stats))
    rows = []
    for cls in ("none", "hg", "nh"):
        if not all_gap_ok:
            verdict, why = VOID, void_why
        elif counts[cls] >= MIN_ARMS:
            verdict = (f"TRIGGERED: {cls}-dominant ({cls} supports on "
                       f"{counts[cls]}/{len(THP_ARMS)} thp arms, "
                       f">= MIN_ARMS = {MIN_ARMS})")
            why = detail_arms
            if cls == "hg":
                why += ("; TH11 descriptive: THPeligible=0 share of non-THP Rss "
                        + ", ".join(f"{a}={th11_share(stats[a]) * 100.0:.1f}%"
                                    for a in THP_ARMS)
                        + " (NO threshold; design §4)")
        else:
            verdict = (f"NOT TRIGGERED ({cls} supports on {counts[cls]}/"
                       f"{len(THP_ARMS)} thp arms, < MIN_ARMS = {MIN_ARMS})")
            why = detail_arms
        rows.append((f"{cls}-dominant",
                     f"{cls} >= {DOMINANT_SHARE:.2f} of non-THP Rss "
                     f"(median KiB/KiB) on >= {MIN_ARMS} of 4 thp arms",
                     verdict, why + " | next step: " + OUTCOME_NEXT_STEP[cls]))
    # tie / diffuse outcome: no class reaches MIN_ARMS.
    undec = (counts["none"] < MIN_ARMS and counts["hg"] < MIN_ARMS
             and counts["nh"] < MIN_ARMS)
    if not all_gap_ok:
        rows.append(("tie-diffuse",
                     "no class >= DOMINANT_SHARE on >= MIN_ARMS thp arms "
                     "(includes the 0.50/0.50 tie branch)",
                     VOID, void_why + " | next step: " + OUTCOME_NEXT_STEP["undecidable"]))
    elif undec:
        rows.append(("tie-diffuse",
                     "no class >= DOMINANT_SHARE on >= MIN_ARMS thp arms "
                     "(includes the 0.50/0.50 tie branch)",
                     "TRIGGERED: UNDECIDABLE at this resolution (threshold "
                     "NOT lowered post-hoc; read per-arm top class and K "
                     "list descriptively)",
                     detail_arms + " | next step: " + OUTCOME_NEXT_STEP["undecidable"]))
    else:
        winner = max(CLASSES, key=lambda c: counts[c])
        rows.append(("tie-diffuse",
                     "no class >= DOMINANT_SHARE on >= MIN_ARMS thp arms "
                     "(includes the 0.50/0.50 tie branch)",
                     f"NOT TRIGGERED (class {winner} reached MIN_ARMS; see "
                     "the class rows above)",
                     detail_arms + " | next step: " + OUTCOME_NEXT_STEP["undecidable"]))
    return rows


def reachability_report():
    """Reachability of every registered outcome, PROVEN on synthetic arm
    dominance maps (not data): each entry maps a per-arm dominant-class
    assignment to the outcome the rules must produce. Returns a list of
    (name, arm_map, expected_verdicts) tuples the digest selftest asserts
    against decision_table on synthetic stats built by stats_for_dominants."""
    m2 = {"sefer_thp2": "none", "sefer_thp2_cache2g": "none",
          "sefer_thp2_cache2g_prefix": None, "sefer_stack_b": "hg"}
    m1 = {"sefer_thp2": "none", "sefer_thp2_cache2g": None,
          "sefer_thp2_cache2g_prefix": None, "sefer_stack_b": None}
    return [
        ("none-dominant (2/4 arms)", m2, "TRIGGERED: none-dominant"),
        ("hg-dominant (2/4 arms)", {"sefer_thp2": "hg",
                                    "sefer_thp2_cache2g": "hg",
                                    "sefer_thp2_cache2g_prefix": None,
                                    "sefer_stack_b": None},
         "TRIGGERED: hg-dominant"),
        ("nh-dominant (3/4 arms)", {"sefer_thp2": "nh",
                                    "sefer_thp2_cache2g": "nh",
                                    "sefer_thp2_cache2g_prefix": "nh",
                                    "sefer_stack_b": None},
         "TRIGGERED: nh-dominant"),
        ("diffuse (no dominant anywhere)", {a: None for a in THP_ARMS},
         "TRIGGERED: UNDECIDABLE"),
        ("tie/diffuse (1/4 arms < MIN_ARMS)", m1, "TRIGGERED: UNDECIDABLE"),
        ("zero-base arms support nothing", {a: None for a in THP_ARMS},
         "TRIGGERED: UNDECIDABLE"),
    ]


def synthetic_stats_for(doms, share=0.6, zero=False, tie=False):
    """Build minimal synthetic per-arm stats dicts (synthetic control, not
    data) shaped like arm_dominant/decision_table expect: per-class median
    non-THP Rss values that realize `doms[arm]` (None -> diffuse 1/3 split;
    'zero' -> zero base; 'tie' -> exact 0.50/0.50 tie on the first two
    thp arms). Used ONLY by selftests; never by production rendering."""
    stats = {}
    for i, arm in enumerate(THP_ARMS):
        if zero:
            cls = {c: 0 for c in CLASSES}
        elif tie and i < 2:
            cls = {"hg": 50.0, "nh": 50.0, "none": 0.0}
        elif doms.get(arm) is not None:
            d = doms[arm]
            others = [c for c in CLASSES if c != d]
            cls = {d: share * 100.0, others[0]: (1.0 - share) * 100.0,
                   others[1]: 0.0}
        else:
            cls = {c: 100.0 / 3.0 for c in CLASSES}
        total = sum(cls.values())
        st = {"arm": arm, "nonthp_total": total,
              "classes": {c: (cls[c], cls[c], cls[c]) for c in CLASSES},
              "th11": (0.0, 0.0, 0.0), "gaps": [0.0] * 5, "gap_ok": True}
        stats[arm] = st
    return stats


def parse_cell_key(key):
    """Cell key `<bin>|<class>|<elig>` -> (bin, class, elig); fails closed
    on anything outside the preregistered namespaces (design §5 key)."""
    parts = key.split("|")
    if len(parts) != 3:
        raise ValueError(f"bad cell key {key!r}: expected <bin>|<class>|<elig>")
    b, c, e = parts
    if c not in CLASSES:
        raise ValueError(f"bad cell key {key!r}: unknown class {c!r}")
    if e not in ELIGS:
        raise ValueError(f"bad cell key {key!r}: unknown THPeligible {e!r}")
    return b, c, e
