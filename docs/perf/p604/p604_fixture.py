#!/usr/bin/env python3
"""P604 fixture builder + REFERENCE smaps parser (task #489, P604 package).

Builds `fixtures/p604_from_p404_large_dense.jsonl` by reading the REAL
records in `docs/perf/p404/results/raw.jsonl` AT GENERATION TIME (so the
shared record shape is real, never invented) and relabeling them under the
P604 arms (design §6): sefer, sefer_thp2, sefer_thp2_cache2g,
sefer_thp2_cache2g_prefix, sefer_stack_b, mi — 5 diagnostic reps per arm
(30 records). The P404 slot has 3 arms x 10 reps, so P404 record SHAPES
(and values) are REUSED across P604 arms. EVERYTHING P604-SPECIFIC in the
fixtures is SYNTHETIC and explicitly marked: the runtime P604 judge EXISTS
(examples/g1_wild_judge/tail_diag.rs), but these fixtures were generated
BEFORE the slot ran, so `tail_xtable` / `tail_klist` are SYNTHETIC NEW
FIELDS constructed deterministically from each record's REAL D1
`tail_census` bins so that the §7.1 cell-sum oracle holds exactly. FIXTURE, NOT DATA; fixtures
NEVER enter reports.

This module also carries the REFERENCE Python implementation of the smaps
parsing the P604 judge will do (design §5): `parse_smaps_reference(text)`
turns real smaps TEXT into per-VMA rows (start/end/size in BYTES, Rss/
AnonHugePages in KiB, THPeligible, VmFlags, prev_is_hg) plus the two
EXCLUDED category counters (named specials / file-backed), and
`build_xtable(vmas)` folds the ANONYMOUS rows into the cross-table (D1 bin
× class {hg, nh, none} × THPeligible {0, 1, unknown}, priority nh > hg at
BOTH flags, sparse cells, hg-only `hg_zero_ah` counter, fail-closed
ascending-address check). Units: klist start/size are BYTES (start_mod_2mib
= start % (2<<20)); the `Size:` line is kB and is used ONLY to cross-check
against end − start. The digest and the selftests assert against this
reference on the real-format smaps text in `fixtures/smaps_example.txt`; it
is the mirror the Rust judge's `parse_smaps` fold must agree with
(expected cross-table committed alongside).

Run:  python -B -I -X utf8 docs/perf/p604/p604_fixture.py            (build)
      python -B -I -X utf8 docs/perf/p604/p604_fixture.py --selftest (validate)
"""
from __future__ import annotations
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

P404_RAW = os.path.join(os.path.dirname(HERE), "p404", "results", "raw.jsonl")
FIXTURE_PATH = os.path.join(HERE, "fixtures", "p604_from_p404_large_dense.jsonl")
SMAPS_PATH = os.path.join(HERE, "fixtures", "smaps_example.txt")
FIXTURE_BANNER = "fixture, not data"
RELABELED_FIELDS = ("arm", "label", "rep")
ARMS = ("sefer", "sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
        "sefer_stack_b", "mi")
THP_ARMS = ("sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
            "sefer_stack_b")
REPS = 5
BINS = ("lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib")
CLASSES = ("hg", "nh", "none")
ELIGS = ("0", "1", "unknown")
KIB = 1024
TWO_MIB = 2 << 20   # klist start/size are BYTES; mods = % 2 MiB

# P604 arm -> function(rep) -> (p404 rep, p404 label) — the SAME provenance
# map as the P603 fixture (p603 fixture records are themselves relabeled
# p404 records; reading p404 raw.jsonl directly keeps the chain one hop).
PROVENANCE = {
    "sefer": lambda r: (r, "b"),
    "sefer_thp2": lambda r: (r + 5, "b"),
    "sefer_thp2_cache2g": lambda r: (r, "cache2g"),
    "sefer_thp2_cache2g_prefix": lambda r: (r + 5, "cache2g"),
    "sefer_stack_b": lambda r: (r, "cache2g"),
    "mi": lambda r: (r, "mi"),
}

# Deterministic per-bin class assignment for the SYNTHETIC cross-table
# fields (fixture, not data): a fixed scheme so every fixture record's
# cells sum EXACTLY to its real D1 bins (§7.1 oracle holds by construction).
def _class_for_bin(arm, b):
    if arm == "mi":
        return "none", "unknown"
    if arm == "sefer":
        return ("nh", "unknown") if b == "lt_2mib" else ("hg", "1")
    return ("none", "unknown") if b == "lt_2mib" else ("hg", "1")


def bin_of_size_kib(size_kib):
    if size_kib < 2048:
        return "lt_2mib"
    if size_kib < 4096:
        return "2_4mib"
    if size_kib < 8192:
        return "4_8mib"
    if size_kib < 16384:
        return "8_16mib"
    return "ge_16mib"


# ---------------------------------------------------------------------------
# REFERENCE smaps parser (the mirror of the judge's parse_smaps fold).
# ---------------------------------------------------------------------------

def parse_smaps_reference(text):
    """Parse real smaps text into (vmas, special, file_backed). Units:
    start/end/size are BYTES; rss_kib/anon_huge_kib are KiB (D1); the
    `Size:` line is kB and converts to bytes ONLY as a cross-check against
    end − start. Each VMA needs a header line (`start-end perms offset dev
    inode [path]`), `Rss:` and `AnonHugePages:`; `THPeligible:` and
    `VmFlags:` are optional — a missing THPeligible line yields
    thp_eligible='unknown' (design §4 operational assumption; review issue
    3: unknown is emitted, never 0). A VMA record is finished at the NEXT
    header line, not at VmFlags (review issue 6). Anonymity (as in the
    judge): a header with NO pathname, or a pathname starting `[anon:` /
    `[anon_shmem:`, is anonymous; any other bracketed name ([heap], [stack],
    [vsyscall], ...) is a NAMED SPECIAL; any other pathname is FILE-BACKED —
    excluded categories get separate counters and are NOT folded into cells
    (D1). prev_is_hg = the IMMEDIATE address predecessor is an anonymous
    hg-class VMA: reset on EVERY header (review issue 4). FAILS CLOSED on a
    VMA whose start < previous VMA's end (design §5.3e: smaps order is a
    kernel property; the implementation is REQUIRED to check
    start >= prev_end, else the rep is INVALID)."""
    vmas = []
    special = {"mappings": 0, "rss_kib": 0}
    file_backed = {"mappings": 0, "rss_kib": 0}
    prev_end = None
    prev_class_hg = False
    cur = None

    def finish(v):
        """Finish one VMA record at the NEXT header (or EOF); set the
        prev_class_hg carry for the FOLLOWING header."""
        nonlocal prev_class_hg
        if v is None:
            return
        for k in ("start", "end", "rss_kib", "anon_huge_kib"):
            if v.get(k) is None:
                raise ValueError(
                    f"smaps: VMA missing required field {k} (a skipped `Rss:`"
                    f"/`AnonHugePages:` line, e.g. on an excluded VMA, leaves "
                    f"it unset): {v!r}")
        v["size"] = v["end"] - v["start"]
        v["start_mod_2mib"] = v["start"] % TWO_MIB
        v["size_mod_2mib"] = v["size"] % TWO_MIB
        vmas.append(v)
        if v["excl"] is not None:
            v["excl"]["mappings"] += 1
            v["excl"]["rss_kib"] += v["rss_kib"]
        # Immediate-predecessor carry: anonymous hg sets it, everything else
        # (incl. excluded categories) RESETS it (review issue 4).
        prev_class_hg = v["anon"] and class_of(v) == "hg"

    for ln in text.splitlines():
        if not ln.strip():
            continue
        if ln[0].isdigit() or ln[0] in "abcdef":
            parts = ln.split()
            if len(parts) < 5 or "-" not in parts[0]:
                raise ValueError(f"smaps: bad VMA header line: {ln!r}")
            finish(cur)   # a VMA record ends at the NEXT header, not VmFlags
            cur = {"start": int(parts[0].split("-")[0], 16),
                   "end": int(parts[0].split("-")[1], 16)}
            path = " ".join(parts[5:]) if len(parts) > 5 else None
            if path is None or path.startswith("[anon:") \
                    or path.startswith("[anon_shmem:"):
                cur["anon"] = True
                cur["excl"] = None
            elif path.startswith("["):
                cur["anon"] = False
                cur["excl"] = special        # named special ([heap], [stack], ...)
            else:
                cur["anon"] = False
                cur["excl"] = file_backed    # ordinary pathname mapping
            cur["rss_kib"] = None
            cur["anon_huge_kib"] = None
            cur["thp_eligible"] = "unknown"  # unknown unless a line appears
            cur["vmflags"] = []
            cur["prev_is_hg"] = prev_class_hg if cur["anon"] else False
            prev_class_hg = False            # reset on EVERY header (issue 4)
            if prev_end is not None and cur["start"] < prev_end:
                raise ValueError(
                    f"smaps: address order violated: start {cur['start']} B "
                    f"< prev_end {prev_end} B (rep INVALID, §5.3e)")
            prev_end = cur["end"]
            continue
        if ":" in ln:
            key, _, val = ln.partition(":")
            key, val = key.strip(), val.strip()
            if key == "Rss":
                cur["rss_kib"] = int(val.split()[0])
            elif key == "AnonHugePages":
                cur["anon_huge_kib"] = int(val.split()[0])
            elif key == "THPeligible":
                # Fail-soft per design §4: the kernel may emit other values;
                # ANY token other than the literal `0`/`1` maps to `unknown`
                # (cell key elig 2), never 0 and never a parse failure.
                tok = val.split()[0]
                cur["thp_eligible"] = tok if tok in ("0", "1") else "unknown"
            elif key == "Size":
                # kB -> bytes, cross-check ONLY (end-start is the size used).
                declared_b = int(val.split()[0]) * 1024
                if declared_b != cur["end"] - cur["start"]:
                    raise ValueError(f"smaps: Size {declared_b} B != end-start "
                                     f"{cur['end'] - cur['start']} B")
            elif key == "VmFlags":
                cur["vmflags"] = val.split()
            elif cur is not None and cur.get("rss_kib") is not None \
                    and cur.get("anon_huge_kib") is not None and val.endswith("kB") is False:
                pass  # other smaps keys are carried but unused at this resolution
    finish(cur)
    return vmas, special, file_backed


def class_of(v):
    """THE preregistered class rule (design §4): nh has PRIORITY over hg when
    BOTH flags are present; hg otherwise flagged; none = no flag."""
    flags = v["vmflags"]
    if "nh" in flags:
        return "nh"
    if "hg" in flags:
        return "hg"
    return "none"


def build_xtable(vmas):
    """Fold the ANONYMOUS per-VMA rows into the sparse cross-table (§5):
    cells keyed `<bin>|<class>|<elig>` with vmas/rss_kib/anon_huge_kib, the
    hg-only hg_zero_ah counter (VMA count with AnonHugePages == 0 inside an
    hg cell), and the dual-flagged (hg+nh) scalar published separately.
    Excluded categories (named specials / file-backed) are NOT folded here —
    they carry their own counters from parse_smaps_reference (D1)."""
    cells = {}
    dual = 0
    for v in vmas:
        if not v["anon"]:
            continue   # excluded categories are counted separately (D1)
        flags = v["vmflags"]
        if "hg" in flags and "nh" in flags:
            dual += 1
        cls = class_of(v)
        key = f"{bin_of_size_kib(v['size'] // 1024)}|{cls}|{v['thp_eligible']}"
        c = cells.setdefault(key, {"vmas": 0, "rss_kib": 0, "anon_huge_kib": 0})
        c["vmas"] += 1
        c["rss_kib"] += v["rss_kib"]
        c["anon_huge_kib"] += v["anon_huge_kib"]
        if cls == "hg":
            c["hg_zero_ah"] = c.get("hg_zero_ah", 0) + (
                1 if v["anon_huge_kib"] == 0 else 0)
    for key, c in cells.items():
        c["rss_kib"] = int(c["rss_kib"])
        c["anon_huge_kib"] = int(c["anon_huge_kib"])
    return {"cells": cells, "dual_flagged_vmas": dual}


# ---------------------------------------------------------------------------
# Fixture construction (relabel real p404 records + synthetic new fields).
# ---------------------------------------------------------------------------

def load_p404():
    with open(P404_RAW, encoding="utf-8") as f:
        recs = [json.loads(ln) for ln in f if ln.strip()]
    if len(recs) != 30:
        raise SystemExit(f"p404 raw.jsonl: expected 30 real records, got {len(recs)}")
    by = {}
    for r in recs:
        by[(r["rep"], r["label"])] = r
    for rep in range(1, 11):
        for lb in ("b", "cache2g", "mi"):
            if (rep, lb) not in by:
                raise SystemExit(f"p404 raw.jsonl: missing record (rep {rep}, {lb})")
    return by


def synthetic_xtable_for(arm, census_bins, rep):
    """Build `tail_xtable` + `tail_klist` SYNTHETICALLY from the record's
    real D1 bins so the §7.1 oracle (Σ cells = Σ bins) holds exactly.
    FIXTURE, NOT DATA: the class scheme is a deterministic fixture choice,
    NOT an observation."""
    cells = {}
    for b in BINS:
        v = census_bins[b]
        if v["mappings"] == 0 and v["rss_kib"] == 0:
            continue
        cls, elig = _class_for_bin(arm, b)
        key = f"{b}|{cls}|{elig}"
        c = cells.setdefault(key, {"vmas": 0, "rss_kib": 0, "anon_huge_kib": 0})
        c["vmas"] += v["mappings"]
        c["rss_kib"] += v["rss_kib"]
        c["anon_huge_kib"] += v["anon_huge_kib"]
        if cls == "hg":
            c["hg_zero_ah"] = c.get("hg_zero_ah", 0) + (
                v["mappings"] if v["anon_huge_kib"] == 0 else 0)
            c.setdefault("hg_zero_ah", 0)
    # klist: one synthetic example per non-empty bin, in the K-list
    # convention (review issue 1): sorted by non-THP Rss DESCENDING, ties by
    # ascending start. Units (review issue 2): start/size are BYTES; the
    # rss fields stay KiB. Descriptive; fixture only.
    sizes_kib = {"lt_2mib": 128, "2_4mib": 2048, "4_8mib": 4096,
                 "8_16mib": 8192, "ge_16mib": 20480}
    examples = []
    start = rep * TWO_MIB   # bytes; well-separated ascending starts
    for b in BINS:
        v = census_bins[b]
        if v["mappings"] == 0 and v["rss_kib"] == 0:
            continue
        cls, elig = _class_for_bin(arm, b)
        size_b = sizes_kib[b] * 1024
        examples.append({"start": start, "size": size_b,
                         "start_mod_2mib": start % TWO_MIB,
                         "size_mod_2mib": size_b % TWO_MIB,
                         "class": cls, "thp_eligible": elig,
                         "rss_kib": v["rss_kib"], "anon_huge_kib": v["anon_huge_kib"],
                         "prev_is_hg": False})
        start += size_b
    # Rss-DESCENDING, ties by ascending start (the generator produces
    # ascending starts, so a stable sort gives the tie rule for free).
    examples.sort(key=lambda e: e["rss_kib"] - e["anon_huge_kib"], reverse=True)
    return {"label": "live_peak", "cells": cells, "dual_flagged_vmas": 0,
            "vma_order_valid": True,
            "oracle_cells_match_bins": True}, {"label": "live_peak",
            "examples": examples}


def build_rows(p404):
    rows = []
    for rep in range(1, REPS + 1):
        for arm in ARMS:
            src_rep, src_label = PROVENANCE[arm](rep)
            src = p404[(src_rep, src_label)]
            row = dict(src)
            row["arm"] = arm
            row["label"] = f"p604_{arm}_rep{rep}"
            row["rep"] = rep
            xt, kl = synthetic_xtable_for(arm, row["tail_census"]["bins"], rep)
            row["tail_xtable"] = xt
            row["tail_klist"] = kl
            rows.append(row)
    return rows


def rows_to_text(rows):
    return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)


def write_fixture():
    os.makedirs(os.path.dirname(FIXTURE_PATH), exist_ok=True)
    text = rows_to_text(build_rows(load_p404()))
    with open(FIXTURE_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"wrote {os.path.relpath(FIXTURE_PATH, HERE)} "
          f"({len(text.splitlines())} fixture records, relabeled fields: "
          f"{', '.join(RELABELED_FIELDS)}; synthetic new fields: tail_xtable/"
          f"tail_klist; {FIXTURE_BANNER})")


# ---------------------------------------------------------------------------
# Selftest: byte-identical rebuild, production validation, §7.1 oracle, and
# the reference smaps parser against the committed real-format example.
# ---------------------------------------------------------------------------

def expected_example_xtable():
    """Hand-written expected cross-table + excluded counters for
    fixtures/smaps_example.txt (the oracle for the reference parser): the
    ANONYMOUS VMAs cover THPeligible {0, 1, unknown}, an hg VMA with
    AnonHugePages = 0 (TH11), an hg+nh double-flagged VMA (priority nh +
    dual scalar) and no-flag (none-class) VMAs; the file-backed VMA and the
    [heap]/[stack] named specials are EXCLUDED from cells and carry their
    own counters (D1, review issue 6). Anonymous sizes: 8 KiB, 5 MiB, 1 MiB,
    3 MiB, 6 MiB, 100 KiB, 16 MiB; excluded: 1 MiB file-backed (Rss 64),
    256 KiB [heap] (Rss 96), 256 KiB [stack] (Rss 16)."""
    return {
        "cells": {
            "lt_2mib|none|0": {"vmas": 1, "rss_kib": 8, "anon_huge_kib": 0},
            "lt_2mib|none|1": {"vmas": 1, "rss_kib": 32, "anon_huge_kib": 0},
            "lt_2mib|none|unknown": {"vmas": 1, "rss_kib": 100, "anon_huge_kib": 0},
            "4_8mib|hg|0": {"vmas": 1, "rss_kib": 5120, "anon_huge_kib": 0,
                            "hg_zero_ah": 1},
            "2_4mib|hg|1": {"vmas": 1, "rss_kib": 2048, "anon_huge_kib": 2048,
                            "hg_zero_ah": 0},
            "4_8mib|nh|1": {"vmas": 1, "rss_kib": 2048, "anon_huge_kib": 0},
            "ge_16mib|hg|1": {"vmas": 1, "rss_kib": 16384, "anon_huge_kib": 16384,
                              "hg_zero_ah": 0},
        },
        "dual_flagged_vmas": 1,
        "named_special": {"mappings": 2, "rss_kib": 112},
        "file_backed": {"mappings": 1, "rss_kib": 64},
    }


def selftest():
    import p604_results_digest as digest  # noqa: E402 (same-directory import)
    # (1) reference smaps parser: real-format text -> expected cross-table
    #     + excluded counters.
    need_txt = open(SMAPS_PATH, encoding="utf-8", newline="").read()
    vmas, special, file_backed = parse_smaps_reference(need_txt)
    xt = build_xtable(vmas)
    want = expected_example_xtable()
    got_all = {**xt, "named_special": special, "file_backed": file_backed}
    if got_all != want:
        raise SystemExit(f"reference smaps parse mismatch:\n got {got_all}\nwant {want}")
    # prev_is_hg = IMMEDIATE predecessor (review issue 4): the 1-MiB anon
    # none VMA at 0x7f0001800000 follows the FILE-BACKED VMA, so its bit is
    # False even though an hg VMA precedes the file-backed one.
    v1mib = next(v for v in vmas if v["start"] == 0x7F0001800000)
    if v1mib["prev_is_hg"] is not False or class_of(v1mib) != "none":
        raise SystemExit(f"prev_is_hg not reset across the file-backed VMA: {v1mib!r}")
    hg_vma = next(v for v in vmas if v["start"] == 0x7F0001000000)
    if hg_vma["prev_is_hg"] is not False:
        raise SystemExit("first hg VMA must not inherit a predecessor bit")
    print("PASS reference smaps parser: real-format fixtures/smaps_example.txt "
          "-> expected cross-table + excluded counters (nh priority at both "
          "flags, THPeligible {0,1,unknown}, hg_zero_ah counter, dual-flagged "
          "scalar, prev_is_hg reset across the file-backed VMA)")
    # (1b) sums: cells == anonymous totals; cells + excluded == ALL VMAs
    #      (review issue 6: the split is exhaustive incl. the categories).
    anon = [v for v in vmas if v["anon"]]
    if sum(c["rss_kib"] for c in xt["cells"].values()) != sum(
            v["rss_kib"] for v in anon):
        raise SystemExit("reference: cell rss sum != anonymous VMA rss sum")
    if sum(c["anon_huge_kib"] for c in xt["cells"].values()) != sum(
            v["anon_huge_kib"] for v in anon):
        raise SystemExit("reference: cell AH sum != anonymous VMA AH sum")
    all_rss = sum(v["rss_kib"] for v in vmas)
    if sum(c["rss_kib"] for c in xt["cells"].values()) + special["rss_kib"] \
            + file_backed["rss_kib"] != all_rss:
        raise SystemExit("reference: cells + excluded categories != all VMA rss")
    print("PASS reference sums: Σ cells == Σ anonymous VMAs and "
          "Σ cells + named_special + file_backed == Σ ALL VMAs (exhaustive)")
    # (1c) units (review issue 2): start/size BYTES; Size cross-check in
    #      bytes; mods are byte values % 2 MiB.
    v16 = next(v for v in vmas if v["start"] == 0x7F0013000000)
    if (v16["start"], v16["size"], v16["start_mod_2mib"], v16["size_mod_2mib"]) \
            != (0x7F0013000000, 16 * 1024 * 1024, 0x3000000 % TWO_MIB, 0):
        raise SystemExit(f"reference units wrong (bytes/2MiB mods): {v16!r}")
    print("PASS reference units: klist start/size BYTES, Size cross-check "
          "kB->bytes, mods = byte value % 2 MiB; rss fields stay KiB")
    # (1d) review issue 3: NO THPeligible line anywhere -> every cell unknown.
    no_elig = ("7f0000000000-7f0000200000 rw-p 00000000 00:00 0 \n"
               "Size:               2048 kB\nRss:                128 kB\n"
               "AnonHugePages:        0 kB\nVmFlags: rd mr mw me ac\n"
               "7f0001000000-7f0002000000 rw-p 00000000 00:00 0 \n"
               "Size:              16384 kB\nRss:               512 kB\n"
               "AnonHugePages:      512 kB\nVmFlags: rd mr mw me dc ac hg\n")
    vmas2, sp2, fb2 = parse_smaps_reference(no_elig)
    xt2 = build_xtable(vmas2)
    if not all(key.split("|")[2] == "unknown" for key in xt2["cells"]):
        raise SystemExit(f"missing THPeligible must yield unknown cells: {xt2!r}")
    if sp2 != {"mappings": 0, "rss_kib": 0} or fb2 != {"mappings": 0, "rss_kib": 0}:
        raise SystemExit("unexpected excluded counters on an all-anon input")
    print("PASS unknown THPeligible: an smaps with NO THPeligible lines "
          "yields only '|unknown' cells (never 0/1)")
    # (1e) negative: descending addresses must fail closed (§5.3e).
    bad = ("7f0013000000-7f0013100000 rw-p 00000000 00:00 0 \n"
           "Size:              1024 kB\nRss:                128 kB\n"
           "AnonHugePages:        0 kB\nVmFlags: rd mr mw me ac\n"
           "7f0012000000-7f0012100000 rw-p 00000000 00:00 0 \n"
           "Size:              1024 kB\nRss:                128 kB\n"
           "AnonHugePages:        0 kB\nVmFlags: rd mr mw me ac\n")
    try:
        parse_smaps_reference(bad)
    except ValueError as e:
        if "address order" not in str(e):
            raise SystemExit(f"wrong order-negative message: {e}")
    else:
        raise SystemExit("descending-address smaps accepted (order check broken)")
    print("PASS order negative: descending smaps addresses fail closed (§5.3e)")
    # (1f) review issue 3 (negatives): ANY THPeligible token other than the
    #      literal `0`/`1` maps to `unknown` — no crash, only '|unknown' cells.
    for tok in ("9", "abc", "2", "-1"):
        t = ("7f0000000000-7f0000200000 rw-p 00000000 00:00 0 \n"
             "Size:               2048 kB\nRss:                128 kB\n"
             "AnonHugePages:        0 kB\nVmFlags: rd mr mw me ac\n"
             f"THPeligible:        {tok}\n")
        vmas3, _sp3, _fb3 = parse_smaps_reference(t)
        xt3 = build_xtable(vmas3)
        if list(xt3["cells"]) != ["2_4mib|none|unknown"]:
            raise SystemExit(f"THPeligible {tok!r} must map to unknown: {xt3!r}")
    print("PASS THPeligible negatives: tokens 9/abc/2/-1 map to '|unknown'")
    # (1g) vacuum units: a 2-KiB-multiple start that is NOT 2-MiB aligned
    #      (start % 2048 == 0 but start % (2<<20) == 1048576) proves the mods
    #      are % (2<<20), not % 2048 (which would give 0 for both).
    vac = ("7f0000100000-7f0000101000 rw-p 00000000 00:00 0 \n"
           "Size:                  4 kB\nRss:                  4 kB\n"
           "AnonHugePages:        0 kB\nVmFlags: rd mr mw me ac\n")
    vvac = parse_smaps_reference(vac)[0][0]
    if vvac["start"] % 2048 != 0 or vvac["start"] % TWO_MIB != 1048576 \
            or vvac["start_mod_2mib"] != 1048576:
        raise SystemExit(f"vacuum-units start_mod_2mib wrong: {vvac!r}")
    if vvac["size"] % 2048 == 0 and vvac["size_mod_2mib"] != vvac["size"] % TWO_MIB:
        raise SystemExit("vacuum-units size_mod_2mib not on a 2-MiB basis")
    print("PASS vacuum units: start 0x7f0000100000 (%2048==0, %2MiB==1048576) "
          "yields start_mod_2mib=1048576 (mods are % 2<<20, not % 2048)")
    # (1h) Д negative: an excluded VMA (named special) whose record lacks a
    #      `Rss:` line must raise a CLEAR ValueError, not TypeError.
    no_rss = ("7f0000000000-7f0000040000 rw-p 00000000 00:00 0 [heap]\n"
              "Size:                256 kB\nAnonHugePages:        0 kB\n")
    try:
        parse_smaps_reference(no_rss)
    except ValueError as e:
        if "missing required field rss_kib" not in str(e):
            raise SystemExit(f"wrong clear message for skipped Rss: {e}")
    else:
        raise SystemExit("excluded VMA without Rss: accepted (finish() not "
                         "failing closed)")
    print("PASS skipped-Rss negative: excluded VMA lacking `Rss:` raises a "
          "clear ValueError naming the missing field")
    # (2) the committed fixture file is byte-identical to a fresh rebuild.
    p404 = load_p404()
    fresh = rows_to_text(build_rows(p404))
    with open(FIXTURE_PATH, encoding="utf-8", newline="") as f:
        committed = f.read()
    if committed != fresh:
        raise SystemExit("committed fixture differs from a fresh rebuild from "
                         f"{os.path.relpath(P404_RAW, HERE)}; re-run without --selftest")
    print("PASS committed fixture byte-identical to fresh relabel of the real "
          "p404 raw.jsonl (30 records)")
    # (3) every fixture record passes the digest's PRODUCTION validator.
    rows = [json.loads(l) for l in committed.splitlines() if l.strip()]
    by = digest.validate_records(rows, "fixture")
    print("PASS all 30 fixture records pass the digest's production "
          "validate_records (real p404 shape + synthetic tail_xtable/"
          "tail_klist, 6 arms x 5 reps)")
    # (4) provenance: shared fields equal the p404 source record.
    for rep in range(1, REPS + 1):
        for arm in ARMS:
            src_rep, src_label = PROVENANCE[arm](rep)
            src = p404[(src_rep, src_label)]
            row = by[(rep, arm)]
            for k in set(src) | set(row):
                if k in RELABELED_FIELDS or k in ("tail_xtable", "tail_klist"):
                    continue
                if json.dumps(src.get(k), sort_keys=True) != json.dumps(row.get(k), sort_keys=True):
                    raise SystemExit(f"fixture {arm} rep{rep}: field {k} differs "
                                     "from p404 source")
    print("PASS provenance: every fixture record equals its p404 source record "
          "on all shared fields except " + ", ".join(RELABELED_FIELDS))
    # (5) synthetic new fields: §7.1 oracle holds; banner present.
    res = digest.compute(by)
    print("PASS synthetic tail_xtable/tail_klist satisfy the §7.1 cell-sum "
          "oracle for every record (exact Σ cells == Σ D1 bins)")
    print(f"PASS digest compute runs on fixtures (host_mode={res['host_mode']}, "
          f"d5_all_reps_ok={res['all_gap_ok']}) — {FIXTURE_BANNER}")
    print(f"P604 fixture selftest: PASS ({FIXTURE_BANNER}; fixtures never enter reports)")


def need(cond, msg):
    if not cond:
        raise SystemExit(msg)


def main():
    ap = argparse.ArgumentParser(description="P604 fixture builder (stdlib-only)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
    else:
        write_fixture()


if __name__ == "__main__":
    main()
