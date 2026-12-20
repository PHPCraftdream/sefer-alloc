#!/usr/bin/env python3
"""P619 decommit_cached_payload results digest (parent card 168).

Three P619 slot runs (run1 + two SS8(a) repeats) of the flag
`LargeCacheConfig::decommit_cached_payload` (design SS3-SS3.4). The FROZEN
tooling p619_slot_tools.py is IMPORTED by path -- never copied. Stdlib only;
no cargo, no network, no binary execution; run with `python -B -I -X utf8`.

Modes:
  (default)  read the COMMITTED archive docs/perf/p619/results/p619-slot-runs-*.tar.gz
             (members unpacked into a temp dir, so --check works from a clean
             clone); optional --run1/--rep1/--rep2 read unpacked dirs instead.
             Byte-checks each run's re-rendered summary against its archived
             p619_reduced_summary.txt; writes the GENERATED blocks into --out
             (default results/p619_results_digest.md) AND into the report
             docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS.md between
             its GENERATED:P619 markers (hand-written prose: key measured figures
             live in GENERATED blocks; the enumerated hand-written prose constants
             are checked by --check); writes the summary CSV
             docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS_summary.csv.
  --check    recompute and compare digest md + report blocks + CSV WITHOUT writing;
             any missing/changed/stale/extra block or row exits non-zero.
  --selftest synthetic checks of the SAME arithmetic (D-band, guard edges,
             anchor window edges, on/off-vs-arm/mi divergence, percentage
             numerator/denominator, block round-trip, summary parser); cases
             8-9 exercise the comparator-column and prose-constant count
             checks over the committed report (READ, never written); temp only.

Fail-closed: any disagreement aborts non-zero. Every percent carries its
numerator and denominator; every statistics name is printed by code.
"""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import pathlib
import re
import sys
import tarfile
import tempfile
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

HYGIENE = _load("digest_hygiene", HERE.parent / "digest_hygiene.py")
SLOT = HYGIENE.load_module("p619_slot_tools", HERE / "p619_slot_tools.py")

SCENARIOS = SLOT.SCENARIOS
ARMS = SLOT.SEFER_ARMS
ON_ARM, OFF_ARM, CONTROL_ARM, BOUNDARY_ARM = (
    SLOT.ON_ARM, SLOT.OFF_ARM, SLOT.CONTROL_ARM, SLOT.BOUNDARY_ARM)
COMPS = SLOT.COMPS
MIB = SLOT.MIB
BLOCK_TAG = "P619"
OUT_DEFAULT = HERE / "results" / "p619_results_digest.md"
REPORT = HERE.parent / "P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS.md"
SUMMARY_CSV = HERE.parent / "P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS_summary.csv"
MANIFEST = HERE / "results" / "manifest.sha256.json"
RUN_IDS = {"run1": "50677677953", "rep1": "50678983706", "rep2": "50680152891"}
RUN_LABELS = ("run1", "rep1", "rep2")
N_CLEAN = SLOT.N_RECORDS                # 1344
N_DIAG = SLOT.N_DIAG                    # 120
# clean records: 7 rounds x 2 comps x 4 arm blocks x 2 arm-side = 112 sefer-family + 112 comparator per scenario
N_FAMILY_CLEAN = 672
N_FAMILY_ALL = N_FAMILY_CLEAN + N_DIAG  # 792
WINDOW_LO, WINDOW_HI = SLOT.CONTROL_WINDOW
RATIO_TOL = 0.01        # tolerance for archived-summary vs recomputed ratios
MIB_DISPLAY_TOL = 0.2   # MiB tolerance for the same

class Fail(Exception):
    pass

def fail(msg):
    raise Fail(msg)

def frac_median(vals):
    """Exact rational median of integers (frozen `_med` re-wrapped)."""
    if not vals:
        fail("median of an empty population")
    return Fraction(*SLOT._med(sorted(vals)))

def pct_str(delta, den, label_num, label_den):
    """A percent is NEVER printed without its numerator and denominator."""
    return "%+.2f%% (numerator = %s = %+d B, denominator = %s = %d B)" % (
        float(delta) / float(den) * 100.0, label_num, int(delta), label_den, int(den))

def gt_band(a, b):
    """True iff exact rational a exceeds exact rational b beyond the 5 bp
    noise band (thin wrapper over the frozen SLOT._gt_band tuple form)."""
    return SLOT._gt_band((a.numerator, a.denominator), (b.numerator, b.denominator))

def anchor_in_window(ci_low, ci_high):
    """SS8(a) window test on the frozen closed interval [WINDOW_LO, WINDOW_HI]
    -- exactly the SLOT.control_status rule; no re-derivation here (that would
    be the same expression). The EXACT interval edges (0.9800/1.0200 pass;
    0.9799/1.0201 fail) and a degenerate interval are asserted in --selftest
    against BOTH this wrapper and SLOT.control_status, so any divergence
    between the two code paths fails the selftest."""
    if ci_low > ci_high:  # degenerate interval: fail closed, never trusted
        return False
    return ci_low >= WINDOW_LO and ci_high <= WINDOW_HI

def guard_flags(info, scenario):
    """The TWO independent time guards of a scenario, computed separately
    (defect-1: the on/off paired guard and the arm/mi guard are DIFFERENT
    estimators over different pairs and must never share a column)."""
    return (scenario in info["on_off_guard_fail"], scenario in info["mi_guard_fail"])

# ------------------------------------------------------------ summary parser
def parse_summary(text, what):
    """Parse the ARCHIVED p619_reduced_summary.txt (frozen tool output) --
    the digest parses, it never re-types the tool's verdicts."""
    def need(cond, why):
        if not cond:
            fail("archived summary %s: %s" % (what, why))
    m = re.search(r"^outcome \(design SS3\.4\): (\w+)$", text, re.M)
    need(m, "outcome letter line not found")
    letter, d_hits = m.group(1), re.findall(r"^- D contradiction: (.*)$", text, re.M)
    subs = re.search(r"^- ON substantial in: (.*)$", text, re.M)
    on_off = re.search(r"^- on/off time guard failed \(> 1\.10\): (.*)$", text, re.M)
    mi = re.search(r"^- arm/mi time guard failed \(> 1\.10\): (.*)$", text, re.M)
    unknown = "- time axis UNKNOWN" in text
    ctrl_m = re.search(r"^control anchor \(sefer_control/sefer.*?$(.*?)^boundary time",
                       text, re.M | re.S)
    need(ctrl_m, "control anchor section not found")
    ctrl = {}
    for sm in re.finditer(r"^- (\w+): CI \[([\d.]+), ([\d.]+)\]: (PASS|timing "
                          r"UNKNOWN)$", ctrl_m.group(1), re.M):
        ctrl[sm.group(1)] = (float(sm.group(2)), float(sm.group(3)), sm.group(4))
    need(set(ctrl) == set(SCENARIOS), "control anchor lines incomplete: %r" % sorted(ctrl))
    # `large` table ratios (read back from the archived render, never typed).
    ratios = {}
    for sm in re.finditer(r"^\| large \| (\w+) \| (?:YES|no) \| \d+ / (\d+) \| "
                          r"([\d.]+) \|", text, re.M):
        ratios[sm.group(1)] = (int(sm.group(2)), float(sm.group(3)))
    for arm in (ON_ARM, BOUNDARY_ARM):
        need(arm in ratios, "large table row for %s not found" % arm)
    return {"letter": letter, "d_hits": d_hits,
            "substantial": [s for s in (subs.group(1).split(", ") if subs else []) if s],
            "on_off_fail": [s for s in on_off.group(1).split(", ")] if on_off else [],
            "mi_fail": [s for s in mi.group(1).split(", ")] if mi else [],
            "unknown": unknown, "control": ctrl, "large_ratios": ratios}

# --------------------------------------------------------------- per-run data
def oracle_counts(rows, diag):
    """R26-4 (config identity) and R30-8 (activation) counts, computed from
    the records themselves (clean + diagnostic)."""
    family = [r for r in rows if r["arm"] in ARMS]
    if len(family) != N_FAMILY_CLEAN:
        fail("clean sefer-family cardinality %d != %d" % (len(family), N_FAMILY_CLEAN))
    if len(diag) != N_DIAG:
        fail("diag cardinality %d != %d" % (len(diag), N_DIAG))
    r26 = 0
    for r in family + diag:
        p = r["p619_stack"]
        expect = r["arm"] == ON_ARM
        if (p["requested"]["decommit_cached_payload"] == expect
                and p["resolved"]["decommit_cached_payload"] == expect
                and p["config_conflicts_delta"] == 0):
            r26 += 1
    platform_vals = {r["p619_stack"]["decommit_platform_reclaims_and_zeroes"]
                     for r in family + diag}
    if len(platform_vals) != 1:
        fail("decommit_platform_reclaims_and_zeroes not constant across records")
    platform = next(iter(platform_vals))
    on_diag = [r for r in diag if r["arm"] == ON_ARM]
    off_diag = [r for r in diag if r["arm"] in (OFF_ARM, CONTROL_ARM, BOUNDARY_ARM)]
    dec_active_den = len([r for r in on_diag
                          if r["scenario"] in SLOT.LARGE_DEPOSIT_SCENARIOS])
    dec_active = sum(1 for r in on_diag if r["scenario"] in SLOT.LARGE_DEPOSIT_SCENARIOS
                     and (r["p619_stack"]["large_payload_decommits_delta"] > 0) == platform)
    if dec_active_den != 3 * SLOT.DIAG_REPS:
        fail("dec_active denominator %d != 3 scenarios x %d diag reps"
             % (dec_active_den, SLOT.DIAG_REPS))
    dec_quiet = sum(1 for r in on_diag if r["scenario"] in SLOT.NO_LARGE_SCENARIOS
                    and r["p619_stack"]["large_payload_decommits_delta"] == 0)
    dec_off_zero = sum(1 for r in off_diag
                       if r["p619_stack"]["large_payload_decommits_delta"] == 0)
    hits_on = sum(1 for r in on_diag if r["scenario"] in SLOT.HIT_CHURN_SCENARIOS
                  and r["p619_stack"]["p381_large_cache_hits_delta"] > 0)
    return {"r26": (r26, N_FAMILY_ALL), "platform": platform,
            "dec_active": (dec_active, dec_active_den),
            "dec_quiet": (dec_quiet, len([r for r in on_diag
                             if r["scenario"] in SLOT.NO_LARGE_SCENARIOS])),
            "dec_off_zero": (dec_off_zero, len(off_diag)),
            "hits_on": (hits_on, len([r for r in on_diag
                        if r["scenario"] in SLOT.HIT_CHURN_SCENARIOS])),
            "on_diag": on_diag, "off_diag": off_diag}

def med_dec(diag, arm, scenario, key):
    vals = [r["p619_stack"][key] for r in diag
            if r["arm"] == arm and r["scenario"] == scenario]
    return frac_median(vals), len(vals)

def analyze_dir(d, label):
    """Frozen validate/reduce on one run dir, byte-check the render against
    the archived summary, derive all GENERATED numbers, fail-closed."""
    d = pathlib.Path(d)
    if not d.is_dir():
        fail("%s: artifact dir not found: %s" % (label, d))
    ident, rows, diag = SLOT.collect(d)
    results = SLOT.reduce_run(rows)
    rendered = SLOT.render(ident, results)
    archived = (d / "p619_reduced_summary.txt").read_bytes().decode("utf-8")
    if rendered != archived:
        fail("%s: slot render does not match the archived p619_reduced_summary.txt byte for byte" % label)
    parsed = parse_summary(archived, label)
    letter, info = SLOT.outcome(results)
    # the COMPUTED letter/forms/guards are asserted equal to the archived
    # summary (never hard-required): this is the frozen-tool equality check
    for key, computed, archived_v in (
            ("letter", letter, parsed["letter"]),
            ("D hits", info["d_hits"], parsed["d_hits"]),
            ("substantial", info["substantial_scenarios"], parsed["substantial"]),
            ("on/off guard fails", info["on_off_guard_fail"], parsed["on_off_fail"]),
            ("arm/mi guard fails", info["mi_guard_fail"], parsed["mi_fail"]),
            ("timing-UNKNOWN", info["timing_unknown"], parsed["unknown"])):
        if computed != archived_v:
            fail("%s: %s %r != archived %r" % (label, key, computed, archived_v))
    _ctrl, trusted = SLOT.control_status(results)
    anchor = {}
    for s in SCENARIOS:
        t = results[s]["control_time"]
        inside = anchor_in_window(t["ci_low"], t["ci_high"])
        if inside != trusted[s] or inside != (parsed["control"][s][2] == "PASS"):
            fail("%s: control anchor status disagreement in %s" % (label, s))
        anchor[s] = {"gm": t["gm"], "ci_low": t["ci_low"], "ci_high": t["ci_high"], "inside": inside}
    # ---- medians over ALL 28 clean records of an arm in a scenario ----
    med, memstats = {}, {}
    for s in SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s]
        for arm in ARMS + tuple(COMPS):
            peaks = [r["peak_rss"] for r in sr if r["arm"] == arm]
            if not peaks:
                fail("no records for %s/%s" % (s, arm))
            med[(s, arm)] = frac_median(peaks)
            memstats[(s, arm)] = {"n": len(peaks), "min": min(peaks),
                                  "max": max(peaks), "median": med[(s, arm)]}
    # ---- on/off + control + boundary paired times (frozen estimator) ----
    paired = {}
    for arm in (ON_ARM, CONTROL_ARM, BOUNDARY_ARM):
        paired[arm] = {s: SLOT.paired_round_time(rows, s, arm, OFF_ARM) for s in SCENARIOS}
    # ---- D-contradiction key numbers in `large`, computed from the data.
    # The digest does NOT hard-require any particular D form in `large`: the
    # letter and its forms are COMPUTED by the frozen SLOT.outcome and
    # asserted equal to the archived summary above; the ratios below are
    # cross-checked against the archived render only as a display tolerance.
    on_med = med[("large", ON_ARM)]
    bnd_med = med[("large", BOUNDARY_ARM)]
    off_med = med[("large", OFF_ARM)]
    r_on = float(on_med) / float(off_med)
    r_bnd = float(bnd_med) / float(off_med)
    # cross-check against the archived summary's block-pairing ratios
    a_on, arch_r_on = parsed["large_ratios"][ON_ARM]
    a_bnd, arch_r_bnd = parsed["large_ratios"][BOUNDARY_ARM]
    if abs(r_on - arch_r_on) > RATIO_TOL or abs(r_bnd - arch_r_bnd) > RATIO_TOL:
        fail("large ratio vs archived summary: %.4f/%.4f vs %.4f/%.4f (tol %.4f)"
             % (r_on, r_bnd, arch_r_on, arch_r_bnd, RATIO_TOL))
    if abs(int(a_on) - int(on_med)) / MIB > MIB_DISPLAY_TOL or \
            abs(int(a_bnd) - int(bnd_med)) / MIB > MIB_DISPLAY_TOL:
        fail("large medians vs archived summary medians disagree beyond display tol")
    orc = oracle_counts(rows, diag)
    # ---- raw counters per record (defect-7 block), from the SAME rows.
    counters = {}
    for s in SCENARIOS:
        for arm in ARMS + tuple(COMPS):
            sr = [r for r in rows if r["scenario"] == s and r["arm"] == arm]
            for k in COUNTER_KEYS:
                if any(k not in r or not isinstance(r[k], int) for r in sr):
                    fail("%s/%s: counter %s missing or non-integer" % (s, arm, k))
            counters[(s, arm)] = {k: frac_median([r[k] for r in sr])
                                  for k in COUNTER_KEYS}
    # ---- arm/mi guard split (defect 8): inherited (the base sefer itself
    # fails vs mi) vs created by the flag (base passes, ON fails).
    mi_split = []
    for s in SCENARIOS:
        on_t = results[s][ON_ARM]["mi"]["time"]
        base_t = results[s][OFF_ARM]["mi"]["time"]
        on_fail = on_t["ci_high"] > SLOT.TIME_MI_GUARD
        base_fail = base_t["ci_high"] > SLOT.TIME_MI_GUARD
        if on_fail:
                mi_split.append({"scenario": s, "kind": "inherited" if base_fail else "created",
                         "on": on_t, "base": base_t})
    if len(mi_split) != len(info["mi_guard_fail"]):
        fail("%s: computed mi-guard split %d != archived mi fails %d"
             % (label, len(mi_split), len(info["mi_guard_fail"])))
    on_lg_dec, n_lg = med_dec(diag, ON_ARM, "large", "large_payload_decommits_delta")
    on_lg_hits, _ = med_dec(diag, ON_ARM, "large", "p381_large_cache_hits_delta")
    # ---- identity / host sidecars ----
    passport = dict(line.split("=", 1) for line in
                    SLOT._read_text(d, "passport.txt").splitlines() if "=" in line)
    if passport.get("tree_clean") != "true" or passport.get("seed") != "1" \
            or passport.get("scale") != "1":
        fail("%s: passport tree_clean/seed/scale mismatch" % label)
    binary = SLOT._read_text(d, "binary.sha256").split()
    if len(binary) != 2:
        fail("%s: binary.sha256 is not sha256sum output" % label)
    if len(list(d.glob("raw-*.json"))) != N_CLEAN:
        fail("%s: raw json count != %d" % (label, N_CLEAN))
    cpu = next((ln.split(":", 1)[1].strip() for ln in
                SLOT._read_text(d, "lscpu.txt").splitlines()
                if ln.startswith("Model name:")), "")
    if not cpu:
        fail("%s: lscpu.txt has no `Model name:` line" % label)
    host = {"host": SLOT._read_text(d, "host.txt").strip(),
            "kernel": SLOT._read_text(d, "kernel.txt").strip(),
            "cpu": cpu,
            "thp": SLOT._read_text(d, "thp.txt").strip(),
            "libc": SLOT._read_text(d, "libc.txt").strip(),
            "rustc": SLOT._read_text(d, "rustc.txt").splitlines()[0].strip(),
            "cargo": SLOT._read_text(d, "cargo.txt").strip(),
            "mimalloc": SLOT._read_text(d, "mimalloc-version.txt").strip(),
            "binary_sha256": binary[0],
            "cargo_lock_sha256": ident["cargo_lock_sha256"]}
    return {"label": label, "run_id": RUN_IDS[label], "dir_name": d.name, "ident": ident,
            "rows": rows, "diag": diag, "results": results, "parsed": parsed,
            "letter": letter, "info": info, "anchor": anchor, "trusted": trusted,
            "med": med, "memstats": memstats, "paired": paired,
            "d_keys": {"on_med": int(on_med), "bnd_med": int(bnd_med),
                       "off_med": int(off_med), "r_on": r_on, "r_bnd": r_bnd,
                       "on_lg_dec": int(on_lg_dec), "n_lg_diag": n_lg,
                       "on_lg_hits": int(on_lg_hits)},
            "oracle": orc, "passport": passport, "host": host,
            "counters": counters, "mi_split": mi_split}

def check_identity_consistent(analyses):
    base = analyses[0]["ident"]
    for an in analyses[1:]:
        for k in ("commit", "tree", "features", "cargo_lock_sha256"):
            if an["ident"][k] != base[k]:
                fail("%s: identity %s %r != run1 %r" % (an["label"], k, an["ident"][k], base[k]))
        # hosts are asserted identical WITHIN a run only; across runs the CPU
        # class may differ -- printed (host block), not asserted.
    if base["features"] != SLOT.FEATURES:
        fail("features %r != the frozen slot identity %r" % (base["features"], SLOT.FEATURES))
    if base["commit"] == base["tree"]:
        fail("commit and tree must be recorded as distinct")

# ------------------------------------------------------------ generated blocks
def render_block(name, text):
    return HYGIENE.render_block(BLOCK_TAG, name, text)

def fmt_ci(t):
    return "%.4f [%.4f, %.4f]" % (t["gm"], t["ci_low"], t["ci_high"])

def memory_time_block(an):
    n_sefer = an["memstats"][(SCENARIOS[0], ARMS[0])]["n"]
    hdr = ("### Run %s (%s): memory and time, 6 scenarios x 4 arms (GENERATED; medians over ALL %d clean records of an arm in a scenario; bytes exact, MiB display only; time = frozen slot estimator, GM of per-round block-mean ns_per_op log ratios, 95%% Student-t df=6; vs-sefer reduction %% numerator = sefer median minus arm median, denominator = sefer median; substantial = design SS3.3a >= 10%% AND >= 16 MiB in BOTH comparator block pairs, computed by the frozen tool; dual memory rule > 1.10 AND > 64 MiB is the default-safety breach indicator)")
    lines = [hdr % (an["label"], an["run_id"], n_sefer), "",
             "| scenario | arm | n | median peak (B) | median (MiB) | min (B) | max (B) | sefer reduction (num/den) | substantial | mem rule vs sys | mem rule vs mi | time GM vs mi [95% CI] | time GM vs sys [95% CI] | paired GM vs sefer [95% CI] |",
             "|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|"]
    res = an["results"]
    for s in SCENARIOS:
        for arm in ARMS:
            m = an["memstats"][(s, arm)]
            vs = res[s][arm]["vs_sefer"]["mi"]
            t = res[s][arm]
            red = pct_str(Fraction(vs["b"] - vs["a"]), Fraction(vs["b"]),
                          "sefer block median minus arm block median (mi blocks)",
                          "sefer block median (mi blocks)")
            paired = an["paired"].get(arm, {}).get(s)
            lines.append("| %s | %s | %d | %d | %.1f | %d | %d | %s | %s | %s | %s | %s | %s | %s |"
                         % (s, arm, m["n"], int(m["median"]), float(m["median"]) / MIB,
                            m["min"], m["max"], red,
                            "YES" if res[s][arm]["vs_sefer"]["substantial"] else "no",
                            "BREACH" if t["sys"]["rss"]["breach"] else "no breach",
                            "BREACH" if t["mi"]["rss"]["breach"] else "no breach",
                            fmt_ci(t["mi"]["time"]), fmt_ci(t["sys"]["time"]),
                            fmt_ci(paired) if paired else "n/a (base)"))
    lines += ["", "Comparator bases (medians over ALL their clean records per scenario; statistics named by code):"]
    lines += comparator_lines(an["med"], an["memstats"], SCENARIOS[0])
    return "\n".join(lines)

def comparator_lines(med, memstats, scenario):
    """One bullet per comparator over ONE scenario; each takes ITS OWN median
    (the sys line must print sys -- negative selftest case targets this)."""
    return ["- %s: median peak %d B (%.1f MiB) over n=%d per scenario; example %s: %d B over n=%d" % (c, int(med[(scenario, c)]),
            float(med[(scenario, c)]) / MIB, memstats[(scenario, c)]["n"],
            scenario, int(memstats[(scenario, c)]["median"]),
            memstats[(scenario, c)]["n"]) for c in COMPS]

def time_block(an):
    lines = ["### Run %s (%s): on/off time, control anchor SS8(a), boundary time (GENERATED; frozen estimator; the UPPER bound is the on/off decision edge: <= 1.10 not worse, <= 0.90 improvement; control window [%s, %s] on the CI; boundary time is INFORMATIONAL, the upper bound of the flag cost)" % (an["label"], an["run_id"], WINDOW_LO, WINDOW_HI), ""]
    for s in SCENARIOS:
        t = an["results"][s]["on_off_time"]
        st = SLOT.on_off_status(t)
        lines.append("- %s on/off (sefer_decommit_on/sefer): GM %.4f [%.4f, %.4f] -> not_worse=%s improvement=%s%s" % (s, t["gm"], t["ci_low"],
                     t["ci_high"], "PASS" if st["not_worse"] else "FAIL",
                     "YES" if st["improvement"] else "no",
                     " (indicative, below the bar)" if st["indicative"] else ""))
    lines.append("")
    for s in SCENARIOS:
        a = an["anchor"][s]
        lines.append("- %s control anchor (sefer_control/sefer): GM %.4f CI [%.4f, %.4f] -> %s" % (s, a["gm"], a["ci_low"], a["ci_high"],
                     ("in window [%.2f, %.2f] (trusted)" % (WINDOW_LO, WINDOW_HI))
                     if a["inside"] else ("OUTSIDE window [%.2f, %.2f] (timing UNKNOWN for this run)" % (WINDOW_LO, WINDOW_HI))))
    lines.append("")
    lines += ["- %s boundary time (sefer_cache_off/sefer, informational): %.4f [%.4f, %.4f]" % (s, an["results"][s]["boundary_time"]["gm"],
              an["results"][s]["boundary_time"]["ci_low"],
              an["results"][s]["boundary_time"]["ci_high"]) for s in SCENARIOS]
    return "\n".join(lines)

def oracle_block(an):
    o = an["oracle"]
    lines = ["### Run %s (%s): oracles R26-4 / R30-8 (GENERATED; counts computed from the records; the frozen tool enforced them fail-closed at collect time)"
             % (an["label"], an["run_id"]), "",
             "- R26-4 config identity: %d/%d sefer-family records (clean %d + diagnostic %d) with p619_stack requested == resolved decommit_cached_payload == the arm's label (true only on sefer_decommit_on) AND config_conflicts_delta == 0"
             % (o["r26"][0], o["r26"][1], N_FAMILY_CLEAN, N_DIAG),
             "- platform gate decommit_platform_reclaims_and_zeroes: %s (constant across all %d records; on a query-false platform the R30-8 > 0 assertions are gated, never silently waived)"
             % (o["platform"], N_FAMILY_ALL),
             "- R30-8 ON-arm LARGE_PAYLOAD_DECOMMITS: %d/%d diagnostic records in large/wild/phase show delta > 0 (== platform gate %s)"
             % (o["dec_active"][0], o["dec_active"][1], o["platform"]),
             "- R30-8 ON-arm in growmix/regrow/grow1k: %d/%d diagnostic records with delta == 0 (no Large deposits there - the EXPECTED reading)"
             % (o["dec_quiet"][0], o["dec_quiet"][1]),
             "- R30-8 inverse on OFF arms (sefer/sefer_control/sefer_cache_off): %d/%d diagnostic records with delta == 0" % o["dec_off_zero"],
             "- R30-8 hit-side: P381_LARGE_CACHE_HITS > 0 on the ON arm in large/wild: %d/%d diagnostic records" % o["hits_on"],
             "- `large` ON-arm diagnostic medians over n=%d reps: large_payload_decommits_delta = %d, p381_large_cache_hits_delta = %d (mechanism evidence only, never timing evidence, design SS3.2; NOTE the top-level p381_large_cache_hits_delta field on ON-arm diag records is a stub zero -- the real value lives in the p619_stack records; see results/README.md)"
             % (an["d_keys"]["n_lg_diag"], an["d_keys"]["on_lg_dec"],
                an["d_keys"]["on_lg_hits"])]
    return "\n".join(lines)

def outcome_block(an):
    info, parsed = an["info"], an["parsed"]
    lines = ["### Run %s (%s): frozen tool outcome (GENERATED; parsed from the archived p619_reduced_summary.txt and independently re-derived via the frozen p619_slot_tools.outcome - the two are asserted equal, never re-typed by hand)" % (an["label"], an["run_id"]), "",
             "- outcome (design SS3.4, precedence Z' > D > A/B/C): %s" % an["letter"],
             "- ON substantial in: %s" % (", ".join(parsed["substantial"]) or "none")]
    lines += ["- D contradiction: %s" % h for h in parsed["d_hits"]]
    lines += ["- on/off time guard failed (upper > %.2f): %s"
              % (SLOT.TIME_ON_OFF_GUARD, ", ".join(parsed["on_off_fail"]) or "none"),
              "- arm/mi time guard failed (upper > %.2f): %s"
              % (SLOT.TIME_MI_GUARD, ", ".join(parsed["mi_fail"]) or "none"),
              "- new dual-rule breach created by ON vs mi/sys: %s"
              % (", ".join(info["new_dual_rule_breach"]) or "none"),
              "- control anchor trusted in all six scenarios: %s; time axis UNKNOWN: %s" % (all(an["trusted"].values()), info["timing_unknown"]),
              "- D = stop and reconcile before any flag/default conclusion; the default is untouched (frozen rule; not overridden here)."]
    return "\n".join(lines)

COUNTER_KEYS = ("seg_reserved", "thp_advised_bytes_delta", "faults",
                "anon_huge_peak", "peak_rss")

def counters_block(an):
    nf = an["memstats"][(SCENARIOS[0], ARMS[0])]["n"]
    nc = an["memstats"][(SCENARIOS[0], COMPS[0])]["n"]
    # assert the header claim: numerically the boundary arm's thp ledger
    # is the largest of the four sefer-family arms in `large` (this run).
    b_thp = an["counters"][("large", BOUNDARY_ARM)]["thp_advised_bytes_delta"]
    if any(an["counters"][("large", a)]["thp_advised_bytes_delta"] >= b_thp
           for a in ARMS if a != BOUNDARY_ARM):
        fail("counters: boundary thp ledger not the largest of the sefer-family "
             "arms in `large` (header claim would be false)")
    lines = ["### Run %s (%s): raw process counters, medians over ALL clean records of an arm in a scenario (sefer-family arms n=%d, comparator arms mi/sys n=%d; GENERATED; same validated records as every other block; thp_advised_bytes = fresh-reservation MADV_HUGEPAGE advice delta, the huge-page LEDGER, not RSS; the boundary arm's ledger is numerically the largest of the four sefer-family arms in `large` in this run (asserted above); advice is fresh-reservation-only, design §1.5)"
             % (an["label"], an["run_id"], nf, nc), "",
             "| scenario | arm | seg_reserved | thp_advised_bytes (MiB) | faults | anon_huge_peak (MiB) | peak_rss (MiB) |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for s in SCENARIOS:
        for arm in ARMS + tuple(COMPS):
            v = an["counters"][(s, arm)]
            lines.append("| %s | %s | %d | %d (%.1f) | %d | %d (%.1f) | %d (%.1f) |"
                         % (s, arm, int(v["seg_reserved"]),
                            int(v["thp_advised_bytes_delta"]),
                            v["thp_advised_bytes_delta"] / MIB, int(v["faults"]),
                            int(v["anon_huge_peak"]), v["anon_huge_peak"] / MIB,
                            int(v["peak_rss"]), v["peak_rss"] / MIB))
    return "\n".join(lines)

def mi_split_block(an):
    lines = ["### Run %s (%s): arm/mi guard failures split into INHERITED vs CREATED (GENERATED; INHERITED = the BASELINE sefer arm itself fails the same guard (sefer/mi upper > %.2f) in the same scenario; CREATED = the baseline passes but ON fails; frozen estimator, same data as time_%s)" % (an["label"], an["run_id"], SLOT.TIME_MI_GUARD,
             an["label"]), ""]
    inh = [x for x in an["mi_split"] if x["kind"] == "inherited"]
    cre = [x for x in an["mi_split"] if x["kind"] == "created"]
    lines += ["- INHERITED (baseline sefer/mi upper already > %.2f): %s"
              % (SLOT.TIME_MI_GUARD, ", ".join(
                  "%s (sefer/mi %.4f [%.4f, %.4f])" % (x["scenario"], x["base"]["gm"],
                  x["base"]["ci_low"], x["base"]["ci_high"]) for x in inh) or "none"),
              "- CREATED by the flag (baseline passes, ON fails): %s"
              % (", ".join(
                  "%s (sefer/mi %.4f [%.4f, %.4f] -> ON/mi %.4f [%.4f, %.4f])"
                  % (x["scenario"], x["base"]["gm"], x["base"]["ci_low"],
                  x["base"]["ci_high"], x["on"]["gm"], x["on"]["ci_low"],
                  x["on"]["ci_high"]) for x in cre) or "none")]
    return "\n".join(lines)

def ss8_block(analyses):
    lines = ["### SS8(a) control-anchor procedure, computed from the data (GENERATED; window [%.2f, %.2f] on the sefer_control/sefer CI; per run the scenarios whose anchor is INSIDE the window are counted -- nothing here is hand-typed)" % (WINDOW_LO, WINDOW_HI), ""]
    for a in analyses:
        inside = [s for s in SCENARIOS if a["anchor"][s]["inside"]]
        outside = [s for s in SCENARIOS if not a["anchor"][s]["inside"]]
        lines.append("- %s (%s): anchors inside window %d/6 scenarios (numerator = scenarios with CI inside [%.2f, %.2f], denominator = all 6); outside: %s%s" % (a["label"], a["run_id"], len(inside),
                     WINDOW_LO, WINDOW_HI, ", ".join(outside) or "none",
                     "" if outside else " -> time axis TRUSTED for this run"))
    clean = [a["label"] for a in analyses if all(a["anchor"][s]["inside"] for s in SCENARIOS)]
    lines.append("- repeats consumed: run1 failed in %s -> re-dispatch 1 (rep1) failed in %s -> re-dispatch 2 (rep2); runs with ALL anchors clean: %s (numerator = fully clean runs, denominator = 3 runs); ADOPTED READING (P615 precedent): the last clean repeat carries the verdict; under the alternative stricter reading (any failed anchor keeps the time axis UNKNOWN) that reading is recorded and NOT adopted (the report prose lists it; the per-run letters stay whatever SLOT.outcome computes above)"
                 % (", ".join(s for s in SCENARIOS if not analyses[0]["anchor"][s]["inside"]),
                    ", ".join(s for s in SCENARIOS if not analyses[1]["anchor"][s]["inside"]),
                    ", ".join(clean) or "none"))
    return "\n".join(lines)

def d_keys_block(analyses):
    an = analyses[0]  # the key numbers are computed per run; quote run 1
    dk = an["d_keys"]
    on_med, bnd_med, off_med = dk["on_med"], dk["bnd_med"], dk["off_med"]
    letters = ", ".join("%s = %s" % (a["label"], a["letter"]) for a in analyses)
    beyond_band = gt_band(Fraction(bnd_med), Fraction(on_med))
    if not beyond_band:  # APPLY the band here
        fail("d_keys_large: ON median not below the boundary beyond the noise band")
    lines = ["### D-contradiction key numbers in `large` (GENERATED; run %s; medians over ALL %d clean records of the arm; per-run letters %s, computed by the frozen SLOT.outcome and asserted equal to the archived summaries; per-run D forms at the bottom)"
             % (an["run_id"], SLOT.ROUNDS * len(COMPS) * 2, letters), "",
             "- ON (sefer_decommit_on) median peak: %d B (%.1f MiB)"
             % (on_med, on_med / MIB),
             "- boundary (sefer_cache_off) median peak: %d B (%.1f MiB)"
             % (bnd_med, bnd_med / MIB),
             "- baseline (sefer) median peak: %d B (%.1f MiB)" % (off_med, off_med / MIB),
             "- ON/baseline ratio (numerator = ON median = %d B, denominator = baseline median = %d B): %.4f" % (on_med, off_med, dk["r_on"]),
             "- boundary/baseline ratio (numerator = boundary median = %d B, denominator = baseline median = %d B): %.4f"
             % (bnd_med, off_med, dk["r_bnd"]),
             "- ON boundary gap (numerator = boundary median - ON median = %d B, denominator = baseline median = %d B): %.4f%%; ON median strictly below the boundary beyond the %d bp noise band: %s (computed HERE by the frozen SLOT._gt_band wrapper gt_band on exact rationals; False would fail the block)"
             % (bnd_med - on_med, off_med, (bnd_med - on_med) / off_med * 100.0,
                SLOT.NOISE_BAND_BP, str(beyond_band)),
             "- per-run letters (D forms per run; no outcome changes any default, design SS3.4; D = stop and reconcile before any flag/default conclusion): %s" % "; ".join(
                 "%s = %s (beyond band: %s; %s)" % (a["label"], a["letter"],
                                   gt_band(Fraction(a["d_keys"]["bnd_med"]), Fraction(a["d_keys"]["on_med"])),
                                   "; ".join(h.split(":")[0] for h in a["parsed"]["d_hits"]) or "no D hit")
                 for a in analyses)]
    return "\n".join(lines)

def identity_block(analyses):
    an = analyses[0]
    lines = ["### P619 slot runs identity (GENERATED; one CI job per run, one host per run; runs never pooled; every figure within-run; the three runs share the frozen slot identity, asserted equal)", ""]
    for a in analyses:
        lines.append("- %s: run id %s (artifact dir %s); commit %s; tree %s; features `%s`; cargo_lock_sha256 %s; binary sha256 %s"
                     % (a["label"], a["run_id"], a["dir_name"], a["ident"]["commit"],
                        a["ident"]["tree"], a["ident"]["features"],
                        a["ident"]["cargo_lock_sha256"], a["host"]["binary_sha256"]))
    lines += ["- grid per run: %d clean records (%d scenarios x 7 rounds x 2 comparators x 4 ABBA arm blocks x 4) + %d diagnostic records (n=5 per sefer-family arm x scenario); sefer-family clean %d"
              % (N_CLEAN, len(SCENARIOS), N_DIAG, N_FAMILY_CLEAN),
              "- SS8(a) procedure (computed from the anchors): "
              + ss8_block(analyses).splitlines()[2].lstrip("- "),
              "- outcome letters across the three runs: %s (see d_keys_large for the per-run D forms)"
              % ", ".join("%s = %s" % (a["label"], a["letter"]) for a in analyses)]
    return "\n".join(lines)

def host_block(analyses):
    lines = ["### Host facts (GENERATED; ONE host per run; hosts are never pooled and every figure is within-run only; the three runs of the SS8(a) repeat procedure landed on runner VMs whose CPU model may differ ACROSS runs -- recorded per run, not pooled)", ""]
    for an in analyses:
        runner_hostname = an["host"]["host"]
        lines.append("- %s (%s):" % (an["label"], an["run_id"]))
        for k in ("host", "kernel", "cpu", "thp", "libc", "rustc", "cargo",
                  "mimalloc"):
            # Runner hostnames are ephemeral and must not reach the repo:
            # P619 REDACTS them in every repo-visible text (its own choice,
            # stricter than the P613 package, whose manifest stores the hostname
            # openly -- no precedent claim is made); the full hostname lives
            # only inside the committed tar.gz members.
            value = an["host"][k]
            if runner_hostname:
                value = value.replace(runner_hostname, "<redacted-runner-hostname>")
            lines.append("  - %s: %s" % (k, value))
    lines.append("- CPU model identical across the three runs: %s (%s)"
                 % (len({a["host"]["cpu"] for a in analyses}) == 1,
                    "; ".join("%s = %s" % (a["label"], a["host"]["cpu"])
                              for a in analyses)))
    return "\n".join(lines)

def generated_blocks(analyses):
    blocks = [("identity", identity_block(analyses)),
              ("host", host_block(analyses)),
              ("ss8_procedure", ss8_block(analyses))]
    per_run = (("memory_time_%s", memory_time_block), ("time_%s", time_block),
               ("oracles_%s", oracle_block), ("outcome_%s", outcome_block),
               ("counters_%s", counters_block),
               ("mi_guard_split_%s", mi_split_block))
    for pat, fn in per_run:
        for an in analyses:
            blocks.append((pat % an["label"], fn(an)))
    blocks.append(("d_keys_large", d_keys_block(analyses)))
    return [(n, t.rstrip("\n")) for n, t in blocks]

# ------------------------------------------------------------------- file IO
def write_blocks(out_path, blocks):
    text = "\n".join(render_block(n, t) for n, t in blocks) + "\n"
    if b"\r" in text.encode("utf-8"):
        fail("CR byte in generated blocks")
    out_path = pathlib.Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(text, encoding="utf-8", newline="\n")
    return out_path

def update_report_blocks(report_path, blocks):
    """Replace each GENERATED block BETWEEN its markers in the report, leaving
    all hand-written prose untouched; every block must already have both
    markers in the report (fail closed otherwise)."""
    p = pathlib.Path(report_path)
    text = p.read_text(encoding="utf-8")
    for name, body in blocks:
        begin, end = HYGIENE.begin_marker(BLOCK_TAG, name), HYGIENE.end_marker(BLOCK_TAG, name)
        b, e = text.find(begin), text.find(end)
        if b < 0 or e < 0 or e < b:
            fail("report lacks the GENERATED:%s:%s markers" % (BLOCK_TAG, name))
        text = text[:b] + render_block(name, body) + text[e + len(end):]
    found = dict(HYGIENE.parse_generated_blocks(text, BLOCK_TAG, fail))
    extra = sorted(set(found) - {n for n, _ in blocks})
    if extra:
        fail("report has stale GENERATED blocks: %s" % extra)
    if b"\r" in p.read_bytes():
        fail("CR byte in the report")
    p.write_text(text, encoding="utf-8", newline="\n")
    return p

def summary_csv_rows(analyses):
    """One row per (run, scenario, arm); the on/off and arm/mi guard columns
    are computed SEPARATELY from the two independent frozen guards."""
    rows = []
    for an in analyses:
        ident, host = an["ident"], an["host"]
        for s in SCENARIOS:
            onoff_fail, armmi_fail = guard_flags(an["info"], s)
            for arm in ARMS:
                m = an["memstats"][(s, arm)]
                vs = an["results"][s][arm]["vs_sefer"]["mi"]
                t = an["results"][s][arm]
                a, pr = an["anchor"][s], an["paired"].get(arm, {}).get(s)
                red = float(Fraction(vs["b"] - vs["a"])) / float(vs["b"]) * 100.0
                rows.append([an["run_id"], an["label"], ident["commit"], ident["tree"],
                    an["source_commit"], an["source_tree"], ident["features"],
                    host["cpu"], host["kernel"].split()[2], m["n"], s, arm,
                    int(m["median"]),
                    "%+.2f" % red,
                    "yes" if an["results"][s][arm]["vs_sefer"]["substantial"] else "no",
                    "BREACH" if t["sys"]["rss"]["breach"] else "no breach",
                    "BREACH" if t["mi"]["rss"]["breach"] else "no breach",
                    "%.4f" % t["mi"]["time"]["gm"], "%.4f" % t["mi"]["time"]["ci_low"],
                    "%.4f" % t["mi"]["time"]["ci_high"], "%.4f" % t["sys"]["time"]["gm"],
                    "%.4f" % t["sys"]["time"]["ci_low"], "%.4f" % t["sys"]["time"]["ci_high"],
                    pr["gm"] if pr else "", pr["ci_low"] if pr else "",
                    pr["ci_high"] if pr else "",
                    "%.4f" % a["gm"], "%.4f" % a["ci_low"], "%.4f" % a["ci_high"],
                    "yes" if a["inside"] else "no", an["letter"],
                    "yes" if onoff_fail else "no", "yes" if armmi_fail else "no"])
    return rows

CSV_HEADER = ["run_id", "run_label", "slot_commit", "slot_tree", "source_commit",
    "source_tree", "features", "cpu", "kernel_release", "records_per_arm",
    "scenario", "arm", "median_peak_rss_bytes", "sefer_reduction_pct",
    "substantial_vs_sefer", "mem_rule_vs_sys", "mem_rule_vs_mi", "time_gm_vs_mi",
    "time_ci_low_vs_mi", "time_ci_high_vs_mi", "time_gm_vs_sys", "time_ci_low_vs_sys",
    "time_ci_high_vs_sys", "paired_gm_vs_sefer", "paired_ci_low", "paired_ci_high",
    "control_anchor_gm", "control_anchor_ci_low", "control_anchor_ci_high",
    "control_anchor_in_window", "outcome_letter", "onoff_time_guard_failed",
    "armmi_time_guard_failed"]

def summary_csv_bytes(analyses):
    for an in analyses:
        for k in ("commit", "tree"):
            if not re.fullmatch(r"[0-9a-f]{40}", an["ident"][k]):
                fail("CSV identity column is not 40-hex: %s" % an["ident"][k])
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    rows = summary_csv_rows(analyses)
    if len(rows) != 3 * len(SCENARIOS) * len(ARMS):
        fail("CSV row count %d != 72" % len(rows))
    for r in rows:
        w.writerow(r)
    return buf.getvalue().encode("utf-8")

def write_summary_csv(analyses):
    data = summary_csv_bytes(analyses)
    SUMMARY_CSV.write_bytes(data)
    if b"\r" in data:
        fail("CR byte in the written summary CSV")
    return data

def verify_summary_csv(analyses):
    current = SUMMARY_CSV.read_bytes() if SUMMARY_CSV.is_file() else None
    if current != summary_csv_bytes(analyses):
        fail("summary CSV missing or stale: %s" % SUMMARY_CSV)

def load_manifest():
    if not MANIFEST.is_file():
        fail("manifest not found: %s" % MANIFEST)
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for k in ("source_commit", "source_tree", "runner", "carrier_commit",
              "carrier_tree", "run_ids", "archive"):
        if k not in man:
            fail("manifest lacks %s (re-run the packer)" % k)
    return man

def analyze_archive():
    """Default source: the COMMITTED tar.gz (each run's members are unpacked
    into a temp dir, never into the repository; no external dirs needed)."""
    man = load_manifest()
    name = man["archive"]["name"]
    arc = HERE / "results" / name
    if not arc.is_file():
        fail("archive not found: %s" % arc)
    if hashlib.sha256(arc.read_bytes()).hexdigest() != man["archive"]["sha256"]:
        fail("archive sha256 mismatch vs manifest")
    analyses = []
    with tempfile.TemporaryDirectory(prefix="p619_digest_archive_") as tmp:
        with tarfile.open(arc) as tf:
            for label in RUN_LABELS:
                d = pathlib.Path(tmp) / label
                d.mkdir()
                prefix = "p619-%s/" % RUN_IDS[label]
                members = [m for m in tf.getmembers()
                           if m.isfile() and m.name.startswith(prefix)]
                if len(members) != man["members_per_run"][label]:
                    fail("%s: archive members %d != manifest %d" % (
                        label, len(members), man["members_per_run"][label]))
                for m in members:
                    (d / m.name[len(prefix):]).write_bytes(tf.extractfile(m).read())
                an = analyze_dir(d, label)
                # keep blocks IDENTICAL in both source modes: the artifact
                # dir name comes from the manifest, not the temp dir name
                an["dir_name"] = man["runs"][label]["artifact_dir"]
                an["source_commit"] = man["source_commit"]
                an["source_tree"] = man["source_tree"]
                analyses.append(an)
    check_identity_consistent(analyses)
    return analyses

def check_blocks(out_path, blocks):
    p = pathlib.Path(out_path)
    if not p.is_file():
        fail("--check: output file not found: %s (run the default mode first)" % p)
    text = p.read_text(encoding="utf-8")
    HYGIENE.require_report_blocks(text, BLOCK_TAG, dict(blocks), fail)
    if b"\r" in p.read_bytes():
        fail("--check: CR byte in %s" % p)

def verify_no_cr_bytes(paths):
    """REAL byte-level CR check (read_text would normalize CRLF away)."""
    for p in paths:
        if not p.is_file() or b"\r" in p.read_bytes():
            fail("--check: missing file or CR byte: %s" % p)

def strip_generated_blocks(text, tag=BLOCK_TAG):
    """Remove every GENERATED:TAG:<name> BEGIN/END block (markers AND body);
    the residue is the hand-written prose the constant needles are counted
    in, so a needle that exists only inside a GENERATED block cannot pass."""
    pat = (r"<!-- GENERATED:%s:[^\n]*? BEGIN -->.*?"
           r"<!-- GENERATED:%s:[^\n]*? END -->" % (re.escape(tag), re.escape(tag)))
    return re.sub(pat, " ", text, flags=re.S)

def check_needle_counts(text, needles, fail):
    """Count-based prose check: each needle must occur EXACTLY `n` times in
    the stripped prose (the constants-list entry AND every usage site);
    `n` is computed at generation and stored next to the needle, so editing
    ANY single occurrence drops the count and fails."""
    for name, needle, n in needles:
        if text.count(needle) != n:
            fail("--check: prose constant %r occurs %d time(s) in the prose, expected exactly %d" % (name, text.count(needle), n))

def verify_prose_constants(analyses, man, report=REPORT):
    """Report-prose constants: each needle must occur in the prose OUTSIDE
    the GENERATED blocks EXACTLY as many times as expected (computed at
    generation, stored next to the needle — a single-site edit fails) and
    equal the COMPUTED value."""
    text = strip_generated_blocks(report.read_text(encoding="utf-8"))
    gm = lambda a: float(analyses[a]["paired"][ON_ARM]["large"]["gm"])
    p1, p2 = gm(0), gm(2)  # ON/sefer paired GM in `large`, run1 / rep2
    cn = analyses[2]["counters"]
    seg_b = int(cn[("large", BOUNDARY_ARM)]["seg_reserved"])
    seg_n = int(cn[("large", ON_ARM)]["seg_reserved"])
    seg_o = int(cn[("large", OFF_ARM)]["seg_reserved"])
    huges = {arm: float(cn[("large", arm)]["anon_huge_peak"]) / MIB
             for arm in (BOUNDARY_ARM, ON_ARM, OFF_ARM)}
    ident0 = analyses[0]["ident"]
    journal = max(v["bytes"] for k, v in man["members"].items() if k.endswith("journal.jsonl"))
    G = "2 comparators × 4 sefer-family arm blocks × 4 records"
    seg_needle = "boundary %d vs baseline/ON %d" % (seg_b, seg_n) if seg_n == seg_o else ""
    needles = []
    for name, needle, n_exp, ok, actual in (  # count == n_exp in stripped prose AND computed-value agreement
            ("run1 id", RUN_IDS["run1"], 2, True, RUN_IDS["run1"]), ("grid", G, 1, N_CLEAN == 1344, "6x7x2x4x4"),
            ("rep2 ON/sefer paired GM", "1.40×", 2, abs(p2 - 1.40) < 0.005, "%.4f" % p2), ("run1 ON/sefer paired GM", "2.04", 3, abs(p1 - 2.04) < 0.005, "%.4f" % p1),
            ("boundary/sefer segs", "about 18×", 2, abs(seg_b / seg_n - 18.0) < 0.5, "%.2f" % (seg_b / seg_n)),
            ("boundary seg counts", seg_needle, 2, bool(seg_needle), seg_needle or "baseline/ON seg counts differ"),
            ("journal MiB", "4.55 MiB", 2, abs(journal / MIB - 4.55) < 0.005, "%.4f" % (journal / MIB)), ("archive bytes", "%d-byte" % man["archive"]["bytes"], 2, True, "%d" % man["archive"]["bytes"])):
        needles.append((name, needle, n_exp))
        if not ok:
            fail("--check: prose constant %r != computed %s" % (name, actual))
    for arm, n_exp in ((BOUNDARY_ARM, 2), (ON_ARM, 2), (OFF_ARM, 1)):
        needles.append(("%s anon_huge_peak MiB" % arm, "about %d MiB" % round(huges[arm]), n_exp))
    for h in (ident0["commit"], ident0["tree"], man["source_commit"], man["source_tree"]):
        needles.append(("identity hash", h, 2))
    check_needle_counts(text, needles, fail)

def cmd_selftest():
    # 1. D noise-band arithmetic on synthetic numbers shaped like `large`.
    on, bnd, off = Fraction(114208768), Fraction(149979136), Fraction(551569408)
    assert gt_band(bnd, on), "boundary must exceed ON beyond 5 bp"
    assert not gt_band(on, bnd)
    assert on < bnd < off
    r_on, r_bnd = float(on / off), float(bnd / off)
    assert abs(r_on - 0.2071) < 0.005 and abs(r_bnd - 0.2719) < 0.005, (r_on, r_bnd)
    assert abs(r_on - r_bnd) > 0.02, "the two ratios must be distinguishable"
    # 2. on/off decision edges reachable from BOTH sides (frozen tool).
    def const_time(r):
        return SLOT.round_stats([[1000.0 * r] * 4 for _ in range(SLOT.ROUNDS)],
                                [[1000.0] * 4 for _ in range(SLOT.ROUNDS)])
    assert SLOT.on_off_status(const_time(1.10))["not_worse"] is True
    assert SLOT.on_off_status(const_time(1.101))["not_worse"] is False
    assert SLOT.on_off_status(const_time(0.90))["improvement"] is True
    assert SLOT.on_off_status(const_time(0.901))["improvement"] is False
    # 3. anchor window EXACT edges; SLOT.control_status must agree (two
    #    code paths, one rule).
    assert anchor_in_window(0.98, 1.02) and anchor_in_window(0.99, 1.01)
    assert not anchor_in_window(0.9799, 1.01) and not anchor_in_window(0.99, 1.0201)
    assert not anchor_in_window(0.9799, 1.0201) and not anchor_in_window(1.02, 0.98)
    def fake_results(lo, hi):
        return {s: {"control_time": {"ci_low": lo, "ci_high": hi}}
                for s in SCENARIOS}
    _st, tr = SLOT.control_status(fake_results(0.98, 1.02))
    assert all(tr[s] == anchor_in_window(0.98, 1.02) for s in SCENARIOS)
    _st, tr = SLOT.control_status(fake_results(0.9799, 1.02))
    assert all(tr[s] == anchor_in_window(0.9799, 1.02) for s in SCENARIOS)
    # 3b. NEGATIVE divergence (defect 1): on/off PASS + arm/mi FAIL in the
    #     same scenario -- the two flags must DIFFER (never share a column).
    assert guard_flags({"on_off_guard_fail": [], "mi_guard_fail": ["large"]},
                       "large") == (False, True)
    assert guard_flags({"on_off_guard_fail": [], "mi_guard_fail": ["large"]},
                       "growmix") == (False, False)
    assert guard_flags({"on_off_guard_fail": ["wild"], "mi_guard_fail": ["wild"]},
                       "wild") == (True, True)
    assert guard_flags({"on_off_guard_fail": ["grow1k"], "mi_guard_fail": []},
                       "grow1k") == (True, False)
    # 4. percentage printing always carries numerator and denominator.
    s = pct_str(Fraction(-100000000), Fraction(500000000), "num", "den")
    assert "num = -100000000 B" in s and "den = 500000000 B" in s and "-20.00%" in s, s
    # 5. the archived-summary parser on synthetic text; a MUTATED summary
    #    must parse differently.
    synth = ("\n".join([
        "| large | %s | YES | 551569408 / %d | %.4f | -417.1 | BREACH | no breach | 1.4 [1.3, 1.5] | 6.3 [5.8, 6.9] |"
        % (arm, med, ratio)
        for arm, med, ratio in ((ON_ARM, 114208768, 0.2071), (BOUNDARY_ARM, 149979136, 0.2719))])
        + "\n- ON substantial in: large, wild\n- D contradiction: D form (a): large: x\n- on/off time guard failed (> 1.10): large\n- arm/mi time guard failed (> 1.10): wild\n- time axis UNKNOWN (control anchor outside [0.98, 1.02])\ncontrol anchor (sefer_control/sefer; window [0.98, 1.02], P607 SS8(a) procedure):\n"
        + "".join("- %s: CI [0.9900, 1.0100]: PASS\n" % s for s in SCENARIOS)
        + "boundary time (sefer_cache_off/sefer; INFORMATIONAL, the upper bound of the flag time cost):\noutcome (design SS3.4): D\n")
    p = parse_summary(synth, "selftest-synth")
    assert p["letter"] == "D" and p["d_hits"] == ["D form (a): large: x"]
    assert p["on_off_fail"] == ["large"] and p["mi_fail"] == ["wild"]
    assert p["substantial"] == ["large", "wild"] and p["unknown"] is True
    assert p["control"]["large"] == (0.99, 1.01, "PASS")
    assert abs(p["large_ratios"][ON_ARM][1] - 0.2071) < 1e-9
    assert abs(p["large_ratios"][BOUNDARY_ARM][1] - 0.2719) < 1e-9
    bad = parse_summary(synth.replace("0.2071", "0.2072"), "selftest-mutated")
    assert bad["large_ratios"][ON_ARM][1] != p["large_ratios"][ON_ARM][1], \
        "mutated ratio must parse differently"
    # 6. block render/parse round-trip; mutated blocks are distinguished.
    blocks = {"identity": "line one\nline two", "d_keys_large": "- ratio 0.2071"}
    text = "\n".join(render_block(n, t) for n, t in blocks.items())
    if dict(HYGIENE.parse_generated_blocks(text, BLOCK_TAG, fail)) != blocks:
        fail("selftest: block round-trip failed")
    mutated = text.replace("0.2071", "0.9999")
    if dict(HYGIENE.parse_generated_blocks(mutated, BLOCK_TAG, fail))["d_keys_large"] \
            == blocks["d_keys_large"]:
        fail("selftest: mutated block not distinguished")
    # 7. CR rejection + stale-block rejection (temp only).
    with tempfile.TemporaryDirectory(prefix="p619_digest_selftest_") as tmp:
        cr = pathlib.Path(tmp) / "cr.md"
        cr.write_bytes(b"x\r\n")
        stale = pathlib.Path(tmp) / "stale.md"
        stale.write_text(text + "\n" + render_block("extra", "old") + "\n",
                         encoding="utf-8", newline="\n")
        for fn, why in ((lambda: HYGIENE.require_no_cr([cr], fail),
                         "selftest: CR byte accepted"),
                        (lambda: HYGIENE.require_report_blocks(
                            stale.read_text(encoding="utf-8"), BLOCK_TAG,
                            blocks, fail),
                         "selftest: extra GENERATED block accepted")):
            try:
                fn()
            except Fail:
                pass
            else:
                fail(why)
    # 8. NEGATIVE: comparator-base lines must give each comparator ITS OWN
    #    median -- the sys line prints sys, never a neighbouring comparator.
    med = {("large", "mi"): Fraction(1218969600), ("large", "sys"): Fraction(1122721792)}
    ms = {("large", c): {"n": 56, "min": 0, "max": 0, "median": med[("large", c)]}
          for c in COMPS}
    by_c = {ln[2:ln.index(":")]: ln for ln in comparator_lines(med, ms, "large")}
    assert "1122721792" in by_c["sys"] and "1218969600" not in by_c["sys"] and \
        "1218969600" in by_c["mi"] and "1122721792" not in by_c["mi"], by_c
    # 9. prose-constant needles are searched OUTSIDE the GENERATED blocks:
    #    a prose hand-edit removes the needle from the stripped prose and
    #    fails; a GENERATED-internal edit is caught by the byte-comparison.
    mini = ("prose paired GM 2.04 here\n<!-- GENERATED:P619:x BEGIN -->\n"
            "ratio 2.0410\n<!-- GENERATED:P619:x END -->\n")
    st = strip_generated_blocks(mini)
    assert "2.04" in st and "2.0410" not in st, st
    assert "2.04" not in strip_generated_blocks(mini.replace("2.04", "2.05")), \
        "prose 2.04 -> 2.05 must remove the needle from the stripped prose"
    real_text = REPORT.read_text(encoding="utf-8")
    real = strip_generated_blocks(real_text)
    assert "2.04" in real and "2.0410" not in real, "report strip broken"
    assert strip_generated_blocks(real_text.replace("2.0410", "9.9999")) == real, \
        "GENERATED-internal edit must not change the stripped prose"
    mini2 = "constants: 2.04 listed\nusage: paired GM 2.04 here\n"
    check_needle_counts(strip_generated_blocks(mini2), [("gm", "2.04", 2)], fail)
    try:
        check_needle_counts(strip_generated_blocks(
            mini2.replace("paired GM 2.04", "paired GM 2.05")), [("gm", "2.04", 2)], fail)
    except Fail: pass
    else: fail("selftest: single-site 2.04 -> 2.05 substitution must drop the count and fail")
    # 10. the --check PASS wording is truthful in BOTH source modes.
    for rep, fa, want, banned in (
            ("REPORT.md", True, ("archive sha256 verified",), ("archive NOT read",)),
            ("REPORT.md", False, ("archive NOT read (unpacked dirs)",), ("archive sha256 verified",)),
            (None, True, ("PASS --no-report", "archive sha256 verified"), ("archive NOT read",)),
            (None, False, ("PASS --no-report", "archive NOT read (unpacked dirs)"), ("archive sha256 verified",))):
        line = pass_check_line(1, "out.md", rep, from_archive=fa)
        assert all(w in line for w in want) and all(b not in line for b in banned), line
    print("p619 results digest --selftest: PASS (all synthetic checks ran in memory/temp only; no artifact dir or results file touched; the committed report was only READ (never written) to demonstrate GENERATED-stripping of the prose constants)")
    return 0

# ---------------------------------------------------------------------- main
def analyze_all(args):
    """Three runs from optional external dirs, or (default) the committed archive; fail-closed."""
    if args.run1 or args.rep1 or args.rep2:
        paths = [("run1", args.run1), ("rep1", args.rep1), ("rep2", args.rep2)]
        man = load_manifest()
        analyses = []
        for label, p in paths:
            if not p:
                fail("missing --%s PATH (or drop all three to read the committed archive)" % label)
            an = analyze_dir(p, label)
            an["source_commit"] = man["source_commit"]
            an["source_tree"] = man["source_tree"]
            if pathlib.Path(p).name != man["runs"][label]["artifact_dir"]:
                print("# WARNING: --%s dir name %r != manifest artifact_dir %r; --check equality with the committed-archive mode holds only when the two names are equal"
                      % (label, pathlib.Path(p).name, man["runs"][label]["artifact_dir"]), file=sys.stderr)
            analyses.append(an)
        check_identity_consistent(analyses)
        return analyses
    return analyze_archive()
def pass_check_line(n_blocks, out, report_name, from_archive):
    """Truthful in BOTH modes: default reads + verifies the archive; --run1/rep1/rep2 does NOT."""
    arch = "archive sha256 verified" if from_archive else "archive NOT read (unpacked dirs)"
    if report_name is None:
        return "p619 digest --check: PASS --no-report (%d GENERATED blocks match %s; summary CSV byte-matches; %s; three runs re-rendered byte-identical to their archived p619_reduced_summary.txt; report prose constants NOT checked: the report was not read in this mode)" % (n_blocks, out, arch)
    return "p619 digest --check: PASS (%d GENERATED blocks match %s and the report %s; prose hand-written constants checked against the data OUTSIDE the GENERATED blocks; CR-byte check on report/digest/CSV/READMEs (raw bytes); summary CSV byte-matches; %s; three runs re-rendered byte-identical to their archived p619_reduced_summary.txt)" % (n_blocks, out, report_name, arch)

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="P619 results digest: three slot runs -> GENERATED blocks; imports the frozen p619_slot_tools; never runs a binary.")
    for lbl in RUN_LABELS:
        ap.add_argument("--" + lbl, metavar="PATH",
                        help="OPTIONAL unpacked artifact dir (default: the COMMITTED archive in results/)")
    ap.add_argument("--out", metavar="PATH", default=str(OUT_DEFAULT),
                    help="target markdown file (default: %s)" % OUT_DEFAULT)
    ap.add_argument("--no-report", action="store_true",
                    help="do not write the GENERATED blocks into the report")
    ap.add_argument("--check", action="store_true",
                    help="compare digest md + report blocks + CSV WITHOUT writing")
    ap.add_argument("--selftest", action="store_true",
                    help="synthetic relation-arithmetic selftest (temp only)")
    args = ap.parse_args(argv)
    try:
        if args.selftest:
            return cmd_selftest()
        analyses = analyze_all(args)
        blocks = generated_blocks(analyses)
        if args.check:
            check_blocks(args.out, blocks)
            if not args.no_report:
                HYGIENE.require_report_blocks(REPORT.read_text(encoding="utf-8"),
                                              BLOCK_TAG, dict(blocks), fail,
                                              what="report %s" % REPORT.name)
                verify_no_cr_bytes([REPORT, pathlib.Path(args.out), SUMMARY_CSV,
                                    HERE / "README.md", HERE / "results" / "README.md"])
                verify_prose_constants(analyses, load_manifest())
            verify_summary_csv(analyses)
            print(pass_check_line(len(blocks), args.out,
                                  None if args.no_report else REPORT.name,
                                  from_archive=not (args.run1 or args.rep1 or args.rep2)))
            return 0
        print("\n".join(render_block(n, t) for n, t in blocks))
        out = write_blocks(args.out, blocks)
        if not args.no_report:
            out = update_report_blocks(REPORT, blocks)
        csv_data = write_summary_csv(analyses)
        print("# %d GENERATED blocks written: %s (+ report %s, summary CSV %.0f B)" % (len(blocks), out, REPORT.name, len(csv_data)))
        print("# all three runs' re-rendered summaries matched their archived p619_reduced_summary.txt byte for byte")
        return 0
    except (Fail, SLOT.Invalid, SLOT.Void, Exception) as exc:  # fail-closed
        print("p619_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
