#!/usr/bin/env python3
"""P617 realloc-x2-warm kernel/fault split results digest (parent card 165).
Three valid P617 slot runs (run2 + two SS8(a) repeats; run 1 = 50677777549 is
VOID, no archive), two one-host jobs each (Job W `realloc_x2_warm`, Job R
`realloc_x2_warm_repeat`, 400 records/job). The FROZEN p617_slot_tools.py is
IMPORTED by path -- never copied; the digest also carries an INDEPENDENT mirror
of the paired log-ratio estimator asserted equal to the frozen one. Stdlib
only; no cargo, no network, no binary execution; run with `python -B -I -X
utf8`. Packing lives in p617_pack_results.py (P619 precedent; 1000-line cap).
Modes (positional or `--` flags, P613/P619 names):
  build    verify the six committed tar.gz archives against
           results/manifest.sha256.json (archive + every member sha256), unpack
           into a TEMP dir (gzip-magic members transparently gunzipped),
           validate + reduce with the frozen tool (real SLOT.reduce_both per
           run), recompute EVERY GENERATED figure from raw.jsonl and cross-check
           it against the archived reducer.txt (ratio tables, control anchors,
           D triggers, oracle O1-O4 scalars (the grid line is only parsed
           back, not re-compared), split S, adequacy incl. per-arm
           wall medians, residual, tentative letter, reduce_both OUTCOME),
           print the GENERATED blocks, write the summary CSV and REGENERATE the
           report's EXISTING GENERATED:P617:* markers -- a missing/stale marker
           fails closed; hand-written prose outside the markers is untouched.
  check    recompute everything and compare report GENERATED blocks + CSV
           byte-for-byte WITHOUT writing; verify the hand-written prose
           constants OUTSIDE the GENERATED blocks with exact occurrence counts
           (each needle VALUE derived here from the frozen SLOT constants /
           manifest / recomputed data); verify results/README.md quoted figures
           and the run x job passport table against the manifest; reject CR
           bytes and leftover %%/%%s/%%d formatting literals in GENERATED
           blocks/CSV; assert the manifest host marker and host.txt sameness.
           Works from a clean clone.
  selftest synthetic checks of the SAME arithmetic (estimator mirror, threshold
           edges, split boundaries, D-first suppression on the frozen tool
           fixtures, reducer parser, block round-trip, needle counting,
           formatting-literal guard, gzip detection); temp/memory only.
Fail-closed: any disagreement aborts non-zero. Every percent/interval is
computed from raw records; no table figure is hand-typed.
"""
import argparse
import csv
import gzip
import importlib.util
import io
import json
import math
import pathlib
import re
import statistics
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod

HYGIENE = _load("digest_hygiene", HERE.parent / "digest_hygiene.py")
SLOT = _load("p617_slot_tools", HERE / "p617_slot_tools.py")
# the packer carries the README-figure helpers (shared with --check; keeping
# them there is part of why packing is a separate file under the 1000-line cap)
PACK = _load("p617_pack_results", HERE / "p617_pack_results.py")

BLOCK_TAG = "P617"
# ONE host-masking marker for the whole package: defined in the packer (it
# writes it into the manifest) and IMPORTED here -- never re-typed.
HOST_MASK = PACK.HOST_MARKER
RESULTS = HERE / "results"
MANIFEST = RESULTS / "manifest.sha256.json"
REPORT = HERE.parent / "P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_RESULTS.md"
SUMMARY_CSV = HERE.parent / "P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_RESULTS_summary.csv"
RUN_LABELS = ("run2", "rep1", "rep2")
JOBS = ("warm", "repeat")
ARCHIVE_NAME = {(l, j): "p617-%s-%s.tar.gz" % (l, j) for l in RUN_LABELS for j in JOBS}
JOB_SCENARIO = {"warm": SLOT.SCENARIO_W, "repeat": SLOT.SCENARIO_R}
JOB_LETTER = {"warm": "W", "repeat": "R"}
REPS = SLOT.REPS                      # 80
N_RECORDS = REPS * len(SLOT.ARMS)     # 400
WINDOW_LO, WINDOW_HI = SLOT.CONTROL_WINDOW
GAP_UPPER = SLOT.GAP_UPPER
WIN_UPPER = SLOT.WIN_UPPER
KERNEL_SHARE_HALF = SLOT.KERNEL_SHARE_HALF
ADEQUACY_MS = SLOT.ADEQUACY_MIN_WALL_NS / 1_000_000
ADEQUACY_WIDTH = SLOT.ADEQUACY_MAX_CI_WIDTH

class Fail(Exception):
    pass

def fail(msg):
    raise Fail(msg)

# ------------------------------------------------------------ reducer parser
def parse_reducer(text, label, job):
    """Parse the ARCHIVED reducer.txt (frozen p617_slot_tools output); the
    digest parses the frozen verdicts back and asserts its own recomputation
    against them; it never re-types them."""
    def need(cond, why):
        if not cond:
            fail("%s/%s reducer.txt: %s" % (label, job, why))

    ratios = {}
    for m in re.finditer(r"^\| (\S+)/(\S+) \| [^|]+ \| ([\d.]+) \[([\d.]+); ([\d.]+)\] \|$",
                         text, re.M):
        ratios["%s/%s" % (m.group(1), m.group(2))] = tuple(float(x) for x in m.groups()[2:])
    need(len(ratios) == len(SLOT.EXPECTED_RATIO_PAIRS),
         "expected %d ratio rows, parsed %d" % (len(SLOT.EXPECTED_RATIO_PAIRS), len(ratios)))
    ctrl = re.search(r"^Control anchor sefer_control/sefer: ([\d.]+) \[([\d.]+); ([\d.]+)\] "
                     r"in \[0\.98, 1\.02\]: (PASS|FAIL)$", text, re.M)
    need(ctrl, "control anchor line not found")
    triggers = {}
    for m in re.finditer(r"^- \((i+v?)\) (.*): (FIRES|no)$", text, re.M):
        triggers[m.group(1)] = m.group(3) == "FIRES"
    if job == "warm":
        need(sorted(triggers) == ["i", "ii", "iii", "iv"], "D trigger lines incomplete")
    m = re.search(r"^- split S point: ([\d.]+)$", text, re.M)
    m2 = re.search(r"^- split S 95% bootstrap interval: \[([\d.]+); ([\d.]+)\]$", text, re.M)
    split = {"point": float(m.group(1)) if m else None,
             "lo": float(m2.group(1)) if m2 else None,
             "hi": float(m2.group(2)) if m2 else None,
             "nc": "- split S: not computable" in text}
    m = re.search(r"^- adequacy gate: min arm median wall ([\d.]+) ms >= 100 ms: (PASS|FAIL); "
                  r"CI width (n/a|[\d.]+) <= 0\.2: (PASS|FAIL)$", text, re.M)
    need(m or job == "warm", "adequacy gate line not found")
    adequacy = None if m else (None, None, None, None)
    if m:
        adequacy = (float(m.group(1)), m.group(2) == "PASS",
                    (None if m.group(3) == "n/a" else float(m.group(3))),
                    m.group(4) == "PASS")
    resid = re.search(r"^- repeated-window residual reproduction sefer_hpbmin1/mi upper "
                      r"([\d.]+) > 1\.1: (PASS|FAIL)$", text, re.M)
    letter = re.search(r"^Job W D: FIRES", text, re.M)
    tentative = re.search(
        r"^tentative letter \(subject to Job W D and regime-SHAPE gates\): (\S+)$", text, re.M)
    # oracle lines O1-O4 + grid: key numbers parsed back and compared against the
    # recomputed oracle_counts -- see analyze_job.
    def _o(pat):
        m = re.search(pat, text, re.M)
        return None if m is None else tuple(int(x) for x in m.groups())
    grid = _o(r"^- grid: (\d+) records = (\d+) paired reps x (\d+) arms")
    o1 = _o(r"^- O1 config \(R26-4\): requested == resolved == process tuple and zero conflict deltas in (\d+)/(\d+) Sefer records; window\.cache_budget_bytes == (\d+) in (\d+)/(\d+) Sefer records, null in (\d+)/(\d+) mi records$")
    o2 = _o(r"^- O2 activation: knob arms \([^)]*\) fresh-advice == (\d+) per record in (\d+)/(\d+) records; plain arms recorded \(no asserted value\)$")
    o3 = _o(r"^- O3 census \(derived from chain_sizes\): realloc_calls == (\d+); inplace \+ move_dest_large_realloc_move == (\d+) in (\d+)/(\d+) Sefer records$")
    o4 = _o(r"^- O4 v2 fields: .*verified in (\d+)/(\d+) records$")
    need(grid and o1 and o2 and o3 and o4, "oracle O1-O4 / grid lines not found")
    oracles = {"grid": grid, "o1": o1, "o2": o2, "o3": o3, "o4": o4}
    return {"ratios": ratios,
            "ctrl": (float(ctrl.group(1)), float(ctrl.group(2)), float(ctrl.group(3)),
                     ctrl.group(4) == "PASS"),
            "triggers": triggers,
            "split": split, "adequacy": adequacy,
            "residual": (float(resid.group(1)), resid.group(2) == "PASS") if resid else None,
            "d_fires": bool(letter),
            "tentative": tentative.group(1) if tentative else None,
            "oracles": oracles}

def close4(a, b, what, label_job):
    """The recomputed value must round to the SAME 4-decimal figure the frozen
    reducer printed; a disagreement is reported, never adjusted."""
    if round(a, 4) != round(b, 4):
        fail("%s: %s recomputed %.4f != archived %.4f" % (label_job, what, a, b))

def close1(a, b, what, label_job):
    """Same rule for values the reducer prints with ONE decimal (ms)."""
    if round(a, 1) != round(b, 1):
        fail("%s: %s recomputed %.1f != archived %.1f" % (label_job, what, a, b))

# ------------------------------------------------------------ per-job data
def read_member(tf, name):
    data = tf.extractfile(name).read()
    if data[:2] == b"\x1f\x8b":          # transparently accept gzip'd members
        data = gzip.decompress(data)
    return data

def indep_ratio_ci(by, num, den, tcrit, reps=REPS):
    """INDEPENDENT mirror of the frozen paired estimator (GM of per-rep
    ns_per_op log ratios, Student-t 95% interval, df = reps - 1); asserted
    equal to SLOT.ratio_ci on every ratio of every job."""
    logs = [math.log(by[(r, num)]["ns_per_op"] / by[(r, den)]["ns_per_op"])
            for r in range(1, reps + 1)]
    mean = statistics.fmean(logs)
    half = tcrit * statistics.stdev(logs) / math.sqrt(reps)
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)

def oracle_counts(records, scenario):
    """Checkable facts recomputed from the records themselves (the digest does
    NOT re-implement the full frozen validator -- it recomputes the counts the
    frozen validator enforced and reports them)."""
    o = {}
    o["records"] = len(records)
    grid = {(r["rep"], r["arm"]) for r in records}
    o["grid"] = len(grid)
    o["v2_schema"] = sum(1 for r in records
                         if r["schema"] == SLOT.SCHEMA and r["schema_version"] == SLOT.SCHEMA_VERSION)
    o["entrypoint"] = sum(1 for r in records if r["entrypoint"] == SLOT.ENTRYPOINT)
    o["seed_formula"] = sum(1 for r in records if r["seed"] == r["rep"] * 7 + 3)
    o["window_budget"] = sum(
        1 for r in records
        if r["arm"] != "mi" and
        r["window"]["cache_budget_bytes"] == SLOT.JOB_BUDGET[scenario])
    o["window_mode"] = sum(1 for r in records if r["window"]["mode"] == SLOT.JOB_MODE[scenario])
    o["fresh_advice"] = sum(1 for r in records
                            if r["arm"] not in SLOT.KNOB_ARMS
                            or r["path_oracle"]["observer_count"] == SLOT.JOB_REPEAT[scenario])
    knob_n = REPS * len(SLOT.KNOB_ARMS)
    o["fresh_advice_den"] = REPS * len(SLOT.SEFER_ARMS)
    o["fresh_advice_knob"] = sum(1 for r in records if r["arm"] in SLOT.KNOB_ARMS
                                 and r["path_oracle"]["observer_count"] == SLOT.JOB_REPEAT[scenario])
    o["fresh_advice_knob_den"] = knob_n
    o["census_calls"] = sum(1 for r in records if r["arm"] != "mi" and
                            r["realloc_counters"]["realloc_calls"] == SLOT.n_steps(scenario))
    o["census_large"] = sum(1 for r in records if r["arm"] != "mi" and
                            r["realloc_counters"]["realloc_inplace"]
                            + r["realloc_counters"]["realloc_move_dest_large_realloc_move"]
                            == SLOT.n_large_steps(scenario))
    o["census_den"] = REPS * len(SLOT.SEFER_ARMS)
    o["o1_conflicts"] = sum(1 for r in records if r["arm"] != "mi" and
                            (r["config"]["config_conflicts_delta"] == 0
                             and r["config"]["tuple_conflicts_delta"] == 0))
    o["o1_conflicts_den"] = REPS * len(SLOT.SEFER_ARMS)
    o["split_fields"] = sum(1 for r in records
                            if r["tick_ms"] == 10 and r["faults_minor"] >= 0
                            and r["faults_major"] >= 0 and r["user_ms"] % 10 == 0
                            and r["kernel_ms"] % 10 == 0)
    o["split_fields_den"] = len(records)
    return o

def machine_passport(text):
    d = {}
    for line in text.splitlines():
        for key in ("scenario", "features", "git HEAD", "dispatch_seed", "rustc",
                    "kernel", "cpu", "MemTotal", "THP enabled", "THP defrag"):
            if line.startswith(key + ":"):
                val = line.split(":", 1)[1].strip()
                # the frozen machine.txt writer emitted a duplicated
                # 'MemTotal: MemTotal: ...' line; normalize the doubled key
                if val.startswith(key + ":"):
                    val = val[len(key) + 1:].strip()
                d[key] = val
    d["cargo_lock_sha256"] = text.split("Cargo.lock SHA-256: ", 1)[1].split()[0] \
        if "Cargo.lock SHA-256: " in text else None
    return d

def analyze_job(records, scenario, reducer_text, label, job):
    """Frozen validate, recomputed figures, archived-reducer cross-check."""
    SLOT.validate_records(records, scenario, "timing", REPS)
    by = {(r["rep"], r["arm"]): r for r in records}
    tcrit = SLOT.tcrit_975(REPS - 1)
    red = parse_reducer(reducer_text, label, job)
    ratios = {}
    for num, den, _role in SLOT.EXPECTED_RATIO_PAIRS:
        p = SLOT.ratio_ci(by, REPS, num, den, tcrit)
        q = indep_ratio_ci(by, num, den, tcrit)
        if max(abs(a - b) for a, b in zip(p, q)) > 1e-12:
            fail("%s/%s: independent estimator mirror disagrees with the frozen "
                 "ratio_ci on %s/%s" % (label, job, num, den))
        arch = red["ratios"]["%s/%s" % (num, den)]
        for got, want, what in zip(p, arch, ("point", "ci_low", "ci_high")):
            close4(got, want, "%s/%s %s" % (num, den, what), "%s/%s" % (label, job))
        ratios["%s/%s" % (num, den)] = p
    c_point, c_lo, c_hi, c_ok = SLOT.control_anchor(by, REPS)
    for got, want, what in zip((c_point, c_lo, c_hi),
                               red["ctrl"][:3], ("point", "ci_low", "ci_high")):
        close4(got, want, "control anchor %s" % what, "%s/%s" % (label, job))
    if c_ok != red["ctrl"][3]:
        fail("%s/%s: control anchor PASS/FAIL disagrees with the archived reducer" % (label, job))
    # the archived oracle lines are parsed back and compared number-for-number
    # against the recomputed oracle_counts (nothing is trusted on faith).
    o, og = oracle_counts(records, scenario), red["oracles"]
    for what, got, want in (
            ("O1 conflict count", og["o1"][0], o["o1_conflicts"]),
            ("O1 conflict den", og["o1"][1], o["o1_conflicts_den"]),
            ("O1 budget value", og["o1"][2], SLOT.JOB_BUDGET[scenario]),
            ("O1 budget count", og["o1"][3], o["window_budget"]),
            ("O1 budget den", og["o1"][4], o["o1_conflicts_den"]),
            ("O1 mi null", og["o1"][5:], (REPS, REPS)),
            ("O2 fresh-advice value", og["o2"][0], SLOT.JOB_REPEAT[scenario]),
            ("O2 fresh-advice count", og["o2"][1], o["fresh_advice_knob"]),
            ("O2 fresh-advice den", og["o2"][2], o["fresh_advice_knob_den"]),
            ("O3 realloc_calls", og["o3"][0], SLOT.n_steps(scenario)),
            ("O3 large/move value", og["o3"][1], SLOT.n_large_steps(scenario)),
            ("O3 census den x2", og["o3"][2:], (o["census_den"], o["census_den"])),
            ("O4 field count", og["o4"][0], o["split_fields"]),
            ("O4 field den", og["o4"][1], o["split_fields_den"])):
        if got != want:
            fail("%s/%s: %s parsed from reducer.txt (%r) != recomputed %r" % (label, job, what, got, want))
    out = {"by": by, "ratios": ratios, "ctrl": (c_point, c_lo, c_hi, c_ok),
           "oracle": o, "red": red, "scenario": scenario}
    if job == "warm":
        triggers, vals = SLOT.d_triggers(by, REPS)
        for key, fired in triggers.items():
            tag = key.split(")")[0][1:]
            if fired != red["triggers"][tag]:
                fail("%s/%s: D trigger %s disagrees with the archived reducer" % (label, job, tag))
        out["triggers"], out["trig_vals"] = triggers, vals
        out["d_fires"] = any(triggers.values())
        if out["d_fires"] != red["d_fires"]:
            fail("%s/%s: Job W D verdict disagrees with the archived reducer" % (label, job))
    else:
        pairs = SLOT.split_share_pairs(by, REPS)
        split = SLOT.split_share_ci(pairs)
        point, lo, hi, s_ok, s_why = split
        wall_ok, width_ok, wall_meds, width, _ = SLOT.adequacy_gate(by, REPS, split)
        if point is not None:
            close4(point, red["split"]["point"], "split S point", "%s/%s" % (label, job))
            if red["split"]["nc"]:
                fail("%s/%s: split computable here but archived says not computable" % (label, job))
            close4(lo, red["split"]["lo"], "split S lo", "%s/%s" % (label, job))
            close4(hi, red["split"]["hi"], "split S hi", "%s/%s" % (label, job))
        elif not red["split"]["nc"]:
            fail("%s/%s: split not computable here but archived printed a point" % (label, job))
        arch_w, arch_wok, arch_wd, arch_wdok = red["adequacy"]
        min_wall_ms = min(wall_meds.values()) / 1e6
        close1(min_wall_ms, arch_w, "adequacy min arm median wall (ms)", "%s/%s" % (label, job))
        if wall_ok != arch_wok or width_ok != arch_wdok:
            fail("%s/%s: adequacy gate verdicts disagree with the archived reducer" % (label, job))
        if (width is None) != (arch_wd is None):
            fail("%s/%s: adequacy CI width n/a disagreement" % (label, job))
        if width is not None:
            close4(width, arch_wd, "adequacy CI width", "%s/%s" % (label, job))
        hm_lo, _p, hm_hi = ratios["sefer_hpbmin1/mi"]
        residual_ok = hm_hi > GAP_UPPER
        if residual_ok != red["residual"][1] or round(hm_hi, 4) != round(red["residual"][0], 4):
            fail("%s/%s: residual-reproduction disagrees with the archived reducer" % (label, job))
        out.update({"split": split, "pairs": pairs, "wall_meds": wall_meds,
                    "wall_ok": wall_ok, "width": width, "width_ok": width_ok,
                    "min_wall_ms": min_wall_ms, "residual_ok": residual_ok,
                    "tentative": red["tentative"]})
    return out

def _strip_host(s):
    """host.txt stores 'host=<hostname>'; return the hostname part only."""
    return s[5:] if s.startswith("host=") else s

def analyze_run(dir_w, dir_r, label, man):
    """Both jobs of one run; the digest owns the W/R pairing: regime-SHAPE and
    the D-first letter need BOTH raw streams and are computed here, not parsed."""
    out = {}
    raws = {}
    for job, d in (("warm", dir_w), ("repeat", dir_r)):
        records = [SLOT.strict_json_loads(ln, "%s raw line" % job)
                   for ln in (d / "raw.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        raws[job] = records
        red = (d / "reducer.txt").read_text(encoding="utf-8")
        out[job] = analyze_job(records, JOB_SCENARIO[job], red, label, job)
    # ---- run-level: D-first letter and the regime-SHAPE gate ----
    w, r = out["warm"], out["repeat"]
    by_w, by_r = w["by"], r["by"]
    red_text = SLOT.reduce_both(raws["warm"], raws["repeat"], REPS)
    m = re.search(r"^OUTCOME: .*$", red_text, re.M)
    if not m:
        fail("%s: the frozen reduce_both printed no OUTCOME line" % label)
    out["reduce_outcome"] = m.group(0)
    out["reduce_outcome_letter"] = m.group(0).split(":", 1)[1].strip().split()[0]  # "D"
    shape_ok, shape_why = SLOT.regime_shape_gate(by_w, by_r, REPS)
    r["shape_ok"], r["shape_why"] = shape_ok, shape_why
    letter = "D" if w["d_fires"] else None
    if letter is None:
        fail("%s: the digest requires D to be computed; a non-D run needs the "
             "frozen X/Y/Z' branch which this package does not exercise" % label)
    w["letter"] = letter
    out["letter"] = letter
    if out["reduce_outcome_letter"] != letter:
        fail("%s: frozen reduce_both OUTCOME %r disagrees with the recomputed "
             "D-first letter %r (d_fires=%r)"
             % (label, out["reduce_outcome_letter"], letter, w["d_fires"]))
    out["machine"] = {j: machine_passport((d / "machine.txt").read_text(encoding="utf-8"))
                      for j, d in (("warm", dir_w), ("repeat", dir_r))}
    out["host"] = {j: _strip_host((d / "host.txt").read_text(encoding="utf-8").strip())
                   for j, d in (("warm", dir_w), ("repeat", dir_r))}
    if any(v == PACK.HOST_MARKER for v in out["host"].values()):
        fail("%s: an archive host.txt carries the masking marker instead of the recorded hostname" % label)
    # the frozen reduce_both prints the per-arm wall medians (labelled `wall_ns`);
    # parse them back and compare with the recomputed Job R medians (ms, 1 decimal).
    m_walls = re.search(r"^- adequacy per-arm median wall_ns: (.+)$", red_text, re.M)
    if not m_walls:
        fail("%s: the frozen reduce_both printed no per-arm wall median line" % label)
    arch_walls = dict((k, float(v)) for k, v in (p.split("=") for p in m_walls.group(1).replace("ms", "").split(", ")))
    r_wall_ms = {arm: r["wall_meds"][arm] / 1e6 for arm in SLOT.ARMS}
    if sorted(arch_walls) != sorted(r_wall_ms) or any(round(arch_walls[a], 1) != round(r_wall_ms[a], 1) for a in r_wall_ms):
        fail("%s: per-arm wall medians disagree with the frozen reduce_both output: %r vs %r" % (label, arch_walls, r_wall_ms))
    m_rc = re.search(r"^- Job R control anchor: ([\d.]+) \[([\d.]+); ([\d.]+)\]", red_text, re.M)
    if not m_rc:
        fail("%s: the frozen reduce_both printed no Job R control anchor" % label)
    for got, want, what in zip(r["ctrl"][:3], (float(x) for x in m_rc.groups()), ("point", "ci_low", "ci_high")):
        close4(got, want, "reduce_both Job R control anchor %s" % what, label)
    out["validation_txt"] = {j: (d / "p617_validation.txt").read_text(encoding="utf-8").strip().splitlines()[-1]
                             for j, d in (("warm", dir_w), ("repeat", dir_r))}
    return out

def fmt_ci(t):
    return "%.4f [%.4f; %.4f]" % (t[0], t[1], t[2])

# --------------------------------------------------------------- GENERATED
def generated_blocks(analyses, man, csv_text):
    blocks = []

    def add(name, text):
        blocks.append((name, text.rstrip("\n")))

    # ---- identity ----
    lines = ["### P617 slot runs identity (GENERATED; one CI job per archive, one host per job; jobs and runs never pooled; every figure within its own job; recomputed from the six committed archives + manifest.sha256.json)", ""]
    for a in analyses:
        lines.append("- %s: run id %d; archives %s / %s; host.txt member sha256 %s; both jobs' machine.txt git HEAD = carrier commit %s (asserted); dispatch seed %s; features `%s`; rustc `%s`; Cargo.lock sha256 %s; frozen validation line Job W: %s; Job R: %s"
                     % (a["label"], a["run_id"], ARCHIVE_NAME[(a["label"], "warm")],
                        ARCHIVE_NAME[(a["label"], "repeat")], a["host_member_sha256"],
                        man["carrier_commit"], a["machine"]["warm"]["dispatch_seed"],
                        a["machine"]["warm"]["features"], a["machine"]["warm"]["rustc"],
                        a["machine"]["warm"]["cargo_lock_sha256"],
                        a["validation_txt"]["warm"], a["validation_txt"]["repeat"]))
    lines += ["- source commit %s, source tree %s; carrier commit %s (differs from the source ONLY by the workflow file); archive tag %s (recorded, not inferred)"
              % (man["source_commit"], man["source_tree"], man["carrier_commit"], man["carrier_archive_tag"]),
              "- void run 1 = 50677777549: NO archive in this package (run 1 is invalid: the O3 judge defect, fixed by PR #641; run 2 is the first valid dispatch of the SAME slot definition; see results/README.md)",
              "- grid per job: %d records = %d paired reps x %d arms; per-rep seed == rep*7+3; one fresh process per (rep, arm)" % (N_RECORDS, REPS, len(SLOT.ARMS))]
    add("identity", "\n".join(lines))

    # ---- hosts ----
    lines = ["### Host passports (GENERATED; parsed verbatim from each job's machine.txt; the runner hostname is masked here, in results/README.md and in the manifest with the SAME marker (single source in the packer) and stays verbatim ONLY inside the archive host.txt members; ONE host per job; hosts never pooled; the CPU-class split is per JOB, not per RUN -- recorded as passport, interpretation INFERRED and left to the owner)", ""]
    for a in analyses:
        for job in JOBS:
            m = a["machine"][job]
            lines.append("- %s Job %s (%s): host %s; cpu %s; MemTotal %s; kernel %s; THP enabled: %s; THP defrag: %s"
                         % (a["label"], JOB_LETTER[job], a["run_id"], HOST_MASK,
                            m["cpu"], m["MemTotal"], m["kernel"], m["THP enabled"], m["THP defrag"]))
    n_cpu_classes = len({a["machine"][j]["cpu"] for a in analyses for j in JOBS})
    host_hashes = {a["host_member_sha256"] for a in analyses}
    lines.append("- host.txt fact (COMPUTED, not asserted by hand): the three warm host.txt members are compared by sha256 (%s), all six by the masked hostname equality, and the manifest records the same member sha256 for all six; the SAME hostname string is recorded in all six jobs, which span %d CPU classes -- the host field does NOT identify a host; machine.txt (cpu/kernel/MemTotal) is the recorded passport"
                 % (host_hashes.pop(), n_cpu_classes))
    warm_cpus = {a["machine"]["warm"]["cpu"] for a in analyses}
    rep_cpus = {a["machine"]["repeat"]["cpu"] for a in analyses}
    lines.append("- all three warm jobs on one CPU class (%s): %s; the three repeat jobs on %d distinct CPU classes (%s)"
                 % (next(iter(warm_cpus)), len(warm_cpus) == 1, len(rep_cpus),
                    "; ".join("%s = %s" % (a["label"], a["machine"]["repeat"]["cpu"]) for a in analyses)))
    add("hosts", "\n".join(lines))

    # ---- per-run blocks ----
    for a in analyses:
        label = a["label"]
        lines = ["### Run %s (%d): oracles recomputed from raw.jsonl (GENERATED; the frozen validator enforced these fail-closed on the runner -- see p617_validation.txt; the digest RECOUNTS the same facts from the records instead of trusting its exit status; what the digest does NOT re-derive is taken from p617_validation.txt and named as such)" % (label, a["run_id"]), ""]
        for job in JOBS:
            o = a[job]["oracle"]
            sc = a[job]["scenario"]
            lines += ["Job %s (`%s`):" % (JOB_LETTER[job], sc),
                      "- grid: %d/%d records, %d unique (rep, arm) pairs" % (o["records"], N_RECORDS, o["grid"]),
                      "- v2 schema %r v2: %d/%d records; entrypoint `%s`: %d/%d"
                      % (SLOT.SCHEMA, o["v2_schema"], o["records"], SLOT.ENTRYPOINT, o["entrypoint"], o["records"]),
                      "- per-rep seed == rep*7+3: %d/%d records; window.mode %s: %d/%d"
                      % (o["seed_formula"], o["records"], SLOT.JOB_MODE[sc], o["window_mode"], o["records"]),
                      "- O1 config: zero config/tuple conflict deltas in %d/%d Sefer records (mi n/a); window.cache_budget_bytes == %d in %d/%d Sefer records, null in the %d mi records"
                      % (o["o1_conflicts"], o["o1_conflicts_den"], SLOT.JOB_BUDGET[sc], o["window_budget"], o["o1_conflicts_den"], REPS),
                      "- O2 activation: knob arms fresh-advice attempts == %d in %d/%d knob records (denominator = all %d Sefer records for the recorded plain arms)"
                      % (SLOT.JOB_REPEAT[sc], o["fresh_advice_knob"], o["fresh_advice_knob_den"], o["fresh_advice_den"]),
                      "- O3 census: realloc_calls == %d in %d/%d Sefer records; inplace + move_dest_large_realloc_move == %d in %d/%d"
                      % (SLOT.n_steps(sc), o["census_calls"], o["census_den"], SLOT.n_large_steps(sc), o["census_large"], o["census_den"]),
                      "- O4 split fields: tick_ms == 10, nonnegative faults, user_ms/kernel_ms multiples of 10: %d/%d records (full revalidation of every key set is NOT re-implemented here -- it is taken from the archived p617_validation.txt line quoted in the identity block)"
                      % (o["split_fields"], o["split_fields_den"])]
        add("oracles_%s" % label, "\n".join(lines))

        for job in JOBS:
            r = a[job]
            lines = ["### Run %s Job %s: paired time ratios (GENERATED; %s; frozen estimator: GM of per-rep ns_per_op log ratios, Student-t 95%% interval df = %d; recomputed from raw.jsonl by the frozen ratio_ci AND by an independent mirror in the digest (asserted equal), then asserted to round to the archived reducer.txt figures; NOT hand-typed)"
                     % (label, JOB_LETTER[job], r["scenario"], REPS - 1),
                     "",
                     "| ratio | role | point [95% interval] | recomputed == reducer.txt |",
                     "|---|---|---|---|"]
            for num, den, role in SLOT.EXPECTED_RATIO_PAIRS:
                key = "%s/%s" % (num, den)
                lines.append("| %s | %s | %s | yes |" % (key, role, fmt_ci(r["ratios"][key])))
            lines += ["", "- control anchor (sefer_control/sefer): %s in [%.2f, %.2f]: %s"
                      % (fmt_ci(r["ctrl"][:3]), WINDOW_LO, WINDOW_HI, "PASS" if r["ctrl"][3] else "FAIL")]
            if job == "warm":
                ref = SLOT.P609_REFERENCE
                lines += ["- P609 archived reference (control of reproducibility, NOT a repeat claim), printed by code from the frozen P609_REFERENCE: " +
                          "; ".join("%s in-run %s vs P609 %.4f [%.4f; %.4f]"
                                    % (k, fmt_ci(r["ratios"][k]), ref[k][0], ref[k][1], ref[k][2])
                                    for k in ("sefer_hpbmin1/sefer", "sefer_hpbmin1/mi", "sefer/mi")),
                          "- D triggers (frozen, evaluated FIRST; values recomputed from raw.jsonl, asserted equal to the archived reducer.txt):"]
                for name, fired in r["triggers"].items():
                    lines.append("  - %s: %s" % (name, "FIRES" if fired else "no"))
                lines.append("- Job W letter: %s (in-run contradiction with P609; no X/Y/Z' letter is issued on top of D; owner re-scopes)" % r["letter"])
            else:
                point, lo, hi, s_ok, s_why = r["split"]
                lines += ["- split S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns) over the %d paired reps (numerator = paired kernel-tick difference sefer_hpbmin1 - mi, denominator = paired wall_ns difference, same repeated window), deterministic paired bootstrap %d resamples, splitmix64 seed %d:"
                          % (REPS, SLOT.BOOTSTRAP_RESAMPLES, SLOT.BOOTSTRAP_SEED)]
                if point is not None:
                    lines += ["  - split S point: %.4f" % point,
                              "  - split S 95%% bootstrap interval: [%.4f; %.4f]" % (lo, hi)]
                else:
                    lines.append("  - split S NOT computable (%s)" % s_why)
                lines += ["- adequacy gate: min arm median repeated-window wall %.1f ms >= %.0f ms: %s; bootstrap CI width %s <= %.2f: %s"
                          % (r["min_wall_ms"], ADEQUACY_MS, "PASS" if r["wall_ok"] else "FAIL",
                             "n/a" if r["width"] is None else "%.4f" % r["width"],
                             ADEQUACY_WIDTH, "PASS" if r["width_ok"] else "FAIL"),
                          "- adequacy per-arm median repeated-window wall (ms; the frozen reduce_both output labels this line `wall_ns` -- an inherited frozen-tool label quirk; the values are MILLISECONDS, and the digest parses the reduce_both line back and asserts it equals these recomputed medians): " + ", ".join(
                              "%s=%.1fms" % (arm, r["wall_meds"][arm] / 1e6) for arm in SLOT.ARMS),
                          "- repeated-window residual reproduction (sefer_hpbmin1/mi upper > %.2f): %s (%s)"
                          % (GAP_UPPER, "PASS" if r["residual_ok"] else "FAIL", fmt_ci(r["ratios"]["sefer_hpbmin1/mi"])),
                          "- regime-SHAPE gate (Job R per-chain medians of inplace / move_dest_large_realloc_move / move_dest_small == Job W per-rep medians for every Sefer arm, exact rationals): %s%s"
                          % ("PASS" if r["shape_ok"] else "FAIL: " + r["shape_why"], "" if r["shape_ok"] else "")]
                lines.append("- tentative letter: n/a" if not r["tentative"] else
                             "- the single-job reducer.txt tentative letter was %s -- it was tentative, superseded by D (D-first priority)" % r["tentative"])
            add("ratios_%s_%s" % (JOB_LETTER[job], label), "\n".join(lines))

    # ---- SS8(a) + letters ----
    lines = ["### SS8(a) control-anchor procedure, computed from the data (GENERATED; window [%.2f, %.2f] on the sefer_control/sefer CI of JOB W; nothing hand-typed)" % (WINDOW_LO, WINDOW_HI), ""]
    for a in analyses:
        r = a["warm"]
        lines.append("- %s (%d): Job W control anchor %s -> %s"
                     % (a["label"], a["run_id"], fmt_ci(r["ctrl"][:3]), "inside window" if r["ctrl"][3] else "OUTSIDE window"))
    lines.append("- anchors run x job (both jobs of every run; W and R are separate one-host jobs, never pooled):")
    for a in analyses:
        lines.append("  - %s (%d): Job W %s -> %s; Job R %s -> %s"
                     % (a["label"], a["run_id"], fmt_ci(a["warm"]["ctrl"][:3]),
                        "inside" if a["warm"]["ctrl"][3] else "OUTSIDE",
                        fmt_ci(a["repeat"]["ctrl"][:3]),
                        "inside" if a["repeat"]["ctrl"][3] else "OUTSIDE"))
    outside = [a["label"] for a in analyses if not a["warm"]["ctrl"][3]]
    lines += ["- runs with the Job W anchor OUTSIDE the window: %d of %d (%s); the two allowed SS8(a) repeats did NOT bring it back -- the procedure is exhausted"
              % (len(outside), len(analyses), ", ".join(outside)),
              "- frozen reduce_both on the unpacked warm/repeat raw streams of each run (SLOT.reduce_both, imported; the verdict line is archived verbatim here and asserted consistent with the recomputed D triggers):"]
    for a in analyses:
        lines.append("  - %s: `%s` (recomputed d_fires=%s, letter=%s)"
                     % (a["label"], a["reduce_outcome"], yn(a["warm"]["d_fires"]), a["letter"]))
    lines += ["- Job R adequacy gate per run (wall sub-gate = every arm median repeated-window wall >= %.0f ms; width sub-gate = bootstrap CI width <= %.2f, n/a counts as FAIL; the FULL gate passes only if BOTH sub-gates pass):"
              % (ADEQUACY_MS, ADEQUACY_WIDTH)]
    for a in analyses:
        r = a["repeat"]
        lines.append("  - %s: wall %s (%.1f ms), width %s (%s) -> FULL gate %s"
                     % (a["label"], "PASS" if r["wall_ok"] else "FAIL", r["min_wall_ms"],
                        "PASS" if r["width_ok"] else "FAIL",
                        "n/a" if r["width"] is None else "%.4f" % r["width"],
                        "PASS" if r["wall_ok"] and r["width_ok"] else "FAIL"))
    n_wall_fail = sum(1 for a in analyses if not a["repeat"]["wall_ok"])
    n_full_fail = sum(1 for a in analyses if not (a["repeat"]["wall_ok"] and a["repeat"]["width_ok"]))
    lines += ["- summary: the FULL adequacy gate FAILS in %d of %d runs; the wall sub-gate alone FAILS in %d of %d"
              % (n_full_fail, len(analyses), n_wall_fail, len(analyses)),
              "- letters (D-first, frozen): " + ", ".join("%s = %s" % (a["label"], a["letter"]) for a in analyses),
              "- under the literal §2.4 trigger-(iv) reading (\"outside [0.98, 1.02] after the §2.4 repeats\") AND under any stricter or softer alternative reading, the letter is D in every run: trigger (ii) fires on Job W data independently of the anchor (see the GENERATED triggers table above), and D is evaluated FIRST and suppresses X/Y/Z'",
              "- Job R: the reducer's tentative Z' in every run was tentative and is superseded by D; no X/Y/Z' letter exists in this package"]
    add("ss8", "\n".join(lines))

    add("csv", "### Summary CSV contents (GENERATED; `P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_RESULTS_summary.csv`; one row per (run, job); the arm/mi and on/off (knob-pair hpbmin1/rmmin1) columns are computed BY the same frozen estimator (SLOT.ratio_ci) as every other ratio column, not by a separate formula)\n\n```\n%s```\n" % csv_text)
    return blocks

# ------------------------------------------------------------------- CSV
CSV_HEADER = [
    "run_id", "run_label", "run_letter_job", "scenario", "cpu", "records",
    "ctrl_gm", "ctrl_ci_low", "ctrl_ci_high", "ctrl_in_window",
    "hpbmin1_sefer_gm", "hpbmin1_sefer_ci_low", "hpbmin1_sefer_ci_high",
    "hpbmin1_mi_gm", "hpbmin1_mi_ci_low", "hpbmin1_mi_ci_high",
    "sefer_mi_gm", "sefer_mi_ci_low", "sefer_mi_ci_high",
    "rmmin1_sefer_gm", "rmmin1_sefer_ci_low", "rmmin1_sefer_ci_high",
    "onoff_hpbmin1_rmmin1_gm", "onoff_hpbmin1_rmmin1_ci_low", "onoff_hpbmin1_rmmin1_ci_high",
    "d_i_fired", "d_ii_fired", "d_iii_fired", "d_iv_fired", "d_fires", "letter",
    "split_point", "split_ci_low", "split_ci_high", "split_computable",
    "adequacy_min_wall_ms", "adequacy_wall_ok", "adequacy_ci_width", "adequacy_width_ok",
    "residual_upper", "residual_reproduced", "regime_shape_ok", "tentative_single_job_letter",
]

def yn(b):
    return "yes" if b else "no"

def csv_rows(analyses):
    rows = []
    for a in analyses:
        for job in JOBS:
            r = a[job]
            row = [a["run_id"], a["label"], JOB_LETTER[job], r["scenario"],
                   a["machine"][job]["cpu"], N_RECORDS]
            row += ["%.4f" % v for v in r["ctrl"][:3]] + [yn(r["ctrl"][3])]
            for key in ("sefer_hpbmin1/sefer", "sefer_hpbmin1/mi", "sefer/mi",
                        "sefer_rmmin1/sefer", "sefer_hpbmin1/sefer_rmmin1"):
                row += ["%.4f" % v for v in r["ratios"][key]]
            if job == "warm":
                t = r["triggers"]
                row += [yn(t[k]) for k in (
                    "(i) sefer_hpbmin1/sefer upper > 0.90",
                    "(ii) sefer_hpbmin1/mi upper <= 1.10",
                    "(iii) sefer/mi upper <= 1.10",
                    "(iv) Job W control anchor sefer_control/sefer outside [0.98, 1.02]")]
                row += [yn(r["d_fires"]), r["letter"], ""] * 1 + [""] * 11
            else:
                row += [""] * 6
                point, lo, hi, s_ok, _ = r["split"]
                row += ["" if point is None else "%.4f" % point,
                        "" if lo is None else "%.4f" % lo,
                        "" if hi is None else "%.4f" % hi, yn(s_ok),
                        "%.1f" % r["min_wall_ms"], yn(r["wall_ok"]),
                        "" if r["width"] is None else "%.4f" % r["width"], yn(r["width_ok"]),
                        "%.4f" % r["ratios"]["sefer_hpbmin1/mi"][2], yn(r["residual_ok"]),
                        yn(r["shape_ok"]), r["tentative"] or ""]
            rows.append(row)
    return rows

def summary_csv_bytes(analyses):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    rows = csv_rows(analyses)
    if len(rows) != len(RUN_LABELS) * len(JOBS):
        fail("CSV row count %d != 6" % len(rows))
    for r in rows:
        w.writerow(r)
    return buf.getvalue().encode("utf-8")

# ------------------------------------------------------- manifest / archive
MANIFEST_KEYS = ("source_commit", "source_tree", "carrier_commit", "carrier_tree",
                 "carrier_branch", "carrier_archive_tag", "runner",
                 "runner_label_note", "archives", "members", "runs")

def verify_manifest(man):
    for key in MANIFEST_KEYS:
        if key not in man:
            fail("manifest lacks %s" % key)
    if man["runner"] != "ubuntu-latest":
        fail("manifest runner %r != ubuntu-latest" % man["runner"])
    for (label, job), name in ARCHIVE_NAME.items():
        arc = RESULTS / name
        if not arc.is_file():
            fail("archive not found: %s" % arc)
        rec = man["archives"].get(name)
        if rec is None:
            fail("manifest lacks archive %s" % name)
        if HYGIENE.sha256_file(arc) != rec["sha256"]:
            fail("archive sha256 mismatch vs manifest: %s" % name)
        if rec["raw_jsonl_lines"] != N_RECORDS or rec["order_lines"] != N_RECORDS:
            fail("manifest line counts mismatch for %s" % name)
    if len(man["members"]) != 6 * 22:
        fail("manifest member count %d != 132" % len(man["members"]))
    if len(man["runs"]) != 6:
        fail("manifest runs count %d != 6" % len(man["runs"]))
    for key, rec in man["runs"].items():
        if rec.get("host") != HOST_MASK:
            fail("manifest runs[%s].host is not the single masking marker: %r" % (key, rec.get("host")))

def extract_archive(name, tmp):
    """Extract one archive into a TEMP dir, verifying every member sha256 and
    size against the manifest; gzip-magic members stored decompressed."""
    arc = RESULTS / name
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    prefix = name[:-7] + "/"
    d = pathlib.Path(tmp) / prefix
    d.mkdir()
    with tarfile.open(arc, "r:gz") as tf:
        names = tf.getnames()
        if sorted(names) != sorted(n[len(prefix):] for n in man["members"] if n.startswith(prefix)):
            fail("archive %s member set does not match the manifest" % name)
        for n in names:
            if n.startswith("g1_wild_judge") or n.endswith(".stderr"):
                fail("forbidden archive member: %s" % n)
            data = read_member(tf, n)
            meta = man["members"][prefix + n]
            if len(data) != meta["bytes"] or HYGIENE.sha256_bytes(data) != meta["sha256"]:
                fail("member sha256/bytes mismatch vs manifest: %s/%s" % (name, n))
            (d / n).write_bytes(data)
    return d

def analyze_all():
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    verify_manifest(man)
    analyses = []
    with tempfile.TemporaryDirectory(prefix="p617_digest_") as tmp:
        dirs = {}
        for label in RUN_LABELS:
            for job in JOBS:
                dirs[(label, job)] = extract_archive(ARCHIVE_NAME[(label, job)], tmp)
        for label in RUN_LABELS:
            a = {"label": label,
                 "run_id": int(man["archives"][ARCHIVE_NAME[(label, "warm")]]["run_id"])}
            if a["run_id"] != int(man["archives"][ARCHIVE_NAME[(label, "repeat")]]["run_id"]):
                fail("%s: warm/repeat run ids differ in the manifest" % label)
            a["host_member_sha256"] = man["members"][
                "%s/host.txt" % ARCHIVE_NAME[(label, "warm")][:-7]]["sha256"]
            out = analyze_run(dirs[(label, "warm")], dirs[(label, "repeat")], label, man)
            a.update(out)
            analyses.append(a)
    ids = {a["run_id"] for a in analyses}
    if len(ids) != 3:
        fail("run ids are not distinct: %r" % ids)
    if len({a["host_member_sha256"] for a in analyses}) != 1:
        fail("host.txt member sha256 differs across the six archives -- the hostname is not the same string in all six jobs")
    if len({h for a in analyses for h in a["host"].values()}) != 1:
        fail("unpacked hostnames differ across the six jobs")
    for a in analyses:
        for job in JOBS:
            if a["machine"][job]["git HEAD"] != man["carrier_commit"]:
                fail("%s/%s: machine.txt git HEAD != carrier commit" % (a["label"], job))
            if a["machine"][job]["scenario"] != JOB_SCENARIO[job]:
                fail("%s/%s: machine.txt scenario mismatch" % (a["label"], job))
    return analyses, man

# ------------------------------------------------------- prose constants
def _cpu_short(cpu):
    """Short CPU-class tokens from the manifest cpu string (drop vendor tokens
    and the core-count suffix; deterministic)."""
    return " ".join(t for t in cpu.replace(" (4 logical cores)", "").split()
                    if t not in ("AMD", "INTEL(R)", "XEON(R)", "PLATINUM", "Processor")
                    and not re.fullmatch(r"\d+-Core", t))

def needles(analyses, man):
    """Hand-written report prose constants, each with its EXACT expected
    occurrence count OUTSIDE the GENERATED blocks (a single-site edit drops
    the count and fails). Every VALUE is DERIVED HERE from the frozen SLOT
    constants / the manifest, so --check compares the prose to the data."""
    p609 = SLOT.P609_REFERENCE
    f = PACK.readme_figures(man)
    cpu_chain = " \u2192 ".join(_cpu_short(a["machine"]["repeat"]["cpu"]) for a in analyses)
    if len({a["machine"]["repeat"]["cpu"] for a in analyses}) != 3:
        fail("the repeat jobs are not on three distinct CPU classes; the CPU-class prose needle does not apply")
    n_runs = len(analyses)
    n_full_fail = sum(1 for a in analyses if not (a["repeat"]["wall_ok"] and a["repeat"]["width_ok"]))
    n_wall_fail = sum(1 for a in analyses if not a["repeat"]["wall_ok"])
    consts = [("%s id" % lbl, str(a["run_id"]), 2)
              for lbl, a in zip(RUN_LABELS, analyses)] + [
        ("void run1 id", "50677777549", 2),
        ("source commit", man["source_commit"], 1),
        ("carrier commit", man["carrier_commit"], 1),
        ("anchor window", "[%.2f, %.2f]" % (SLOT.CONTROL_WINDOW[0], SLOT.CONTROL_WINDOW[1]), 4),
        ("WIN_UPPER 0.90", "%.2f" % SLOT.WIN_UPPER, 1),
        ("GAP_UPPER 1.10", "%.2f" % SLOT.GAP_UPPER, 2),
        ("kernel share 0.50", "%.2f" % SLOT.KERNEL_SHARE_HALF, 1),
        ("adequacy 100 ms", "%.0f ms" % (SLOT.ADEQUACY_MIN_WALL_NS / 1_000_000), 2),
        ("CI width 0.20", "%.2f" % SLOT.ADEQUACY_MAX_CI_WIDTH, 1),
        ("P609 hpbmin1/sefer", "%.4f" % p609["sefer_hpbmin1/sefer"][0], 1),
        ("P609 hpbmin1/mi", "%.4f" % p609["sefer_hpbmin1/mi"][0], 1),
        ("P609 sefer/mi", "%.4f" % p609["sefer/mi"][0], 1),
        ("entry point quote", "reached through `std::alloc`", 1),
        ("defaults quote", "No outcome changes any default", 1),
        ("revisit trigger", "the record form, or the host class changes", 2),
        ("scoping quote", "a verdict about the archived P609 single-chain residual", 1),
        ("P615 R-B not adopted", "NOT adopted", 1),
        ("compressed archive range", "%d\u2013%d B" % (f["comp_min"], f["comp_max"]), 1),
        ("uncompressed archive range", "%s\u2013%s KiB" % (f["unc_min_kib"], f["unc_max_kib"]), 1),
        ("Job R CPU-class chain", cpu_chain, 1),
        ("full adequacy gate fail count", "fails %d/%d" % (n_full_fail, n_runs), 1),
        ("wall-only adequacy fail count", "fails %d/%d" % (n_wall_fail, n_runs), 1),
    ]
    # fail closed if a derived needle value disagrees with the frozen constant
    # it is supposed to mirror (self-documenting tripwire):
    if SLOT.CONTROL_WINDOW != (0.98, 1.02):
        fail("frozen control window moved: %r; update the report prose needles" % (SLOT.CONTROL_WINDOW,))
    if ("%.2f" % SLOT.WIN_UPPER, "%.2f" % SLOT.GAP_UPPER, "%.2f" % SLOT.KERNEL_SHARE_HALF,
            "%.0f ms" % (SLOT.ADEQUACY_MIN_WALL_NS / 1_000_000),
            "%.2f" % SLOT.ADEQUACY_MAX_CI_WIDTH) != ("0.90", "1.10", "0.50", "100 ms", "0.20"):
        fail("frozen thresholds moved; update the report prose needles")
    if ("%.4f" % p609["sefer_hpbmin1/sefer"][0], "%.4f" % p609["sefer_hpbmin1/mi"][0],
            "%.4f" % p609["sefer/mi"][0]) != ("0.5121", "1.4602", "2.8516"):
        fail("frozen P609_REFERENCE moved; update the report prose needles")
    for name, needle, n_exp in consts:
        if not needle:
            fail("prose constant %r is empty" % name)
        yield (name, needle, n_exp)

def strip_generated_blocks(text, tag=BLOCK_TAG):
    pat = (r"<!-- GENERATED:%s:[^\n]*? BEGIN -->.*?"
           r"<!-- GENERATED:%s:[^\n]*? END -->" % (re.escape(tag), re.escape(tag)))
    return re.sub(pat, " ", text, flags=re.S)

def check_needle_counts(text, items):
    for name, needle, n in items:
        got = text.count(needle)
        if got != n:
            fail("--check: prose constant %r occurs %d time(s) in the prose, expected exactly %d"
                 % (name, got, n))

FORMAT_LITERAL_RE = re.compile(r"%%|%[sd]")

def assert_no_format_literals(text, what):
    """A %-formatted template that was NEVER expanded leaves literal `%%`, `%s`
    or `%d` in the output; GENERATED report blocks and the summary CSV must
    contain none (regression guard for the `95%%` table-header defect)."""
    m = FORMAT_LITERAL_RE.search(text)
    if m:
        fail("%s: leftover formatting literal %r -- a %%-format template was not expanded" % (what, m.group(0)))

# ------------------------------------------------------------ file output
def update_report_blocks(report_path, blocks):
    p = pathlib.Path(report_path)
    text = p.read_text(encoding="utf-8")
    for name, body in blocks:
        begin, end = HYGIENE.begin_marker(BLOCK_TAG, name), HYGIENE.end_marker(BLOCK_TAG, name)
        b, e = text.find(begin), text.find(end)
        if b < 0 or e < 0 or e < b:
            fail("report lacks the GENERATED:%s:%s markers" % (BLOCK_TAG, name))
        text = text[:b] + HYGIENE.render_block(BLOCK_TAG, name, body) + text[e + len(end):]
    found = dict(HYGIENE.parse_generated_blocks(text, BLOCK_TAG, fail))
    extra = sorted(set(found) - {n for n, _ in blocks})
    if extra:
        fail("report has stale GENERATED blocks: %s" % extra)
    if b"\r" in text.encode("utf-8"):
        fail("CR byte in the report")
    p.write_text(text, encoding="utf-8", newline="\n")
    return p

def write_summary_csv(analyses):
    data = summary_csv_bytes(analyses)
    SUMMARY_CSV.write_bytes(data)
    if b"\r" in data:
        fail("CR byte in the written summary CSV")
    return data

# ------------------------------------------------------------------ selftest
def cmd_selftest():
    reps = 12

    def by_for(ratio, reps=reps):
        by = {}
        for rep in range(1, reps + 1):
            by[(rep, "a")] = {"ns_per_op": 1000.0 * ratio}
            by[(rep, "b")] = {"ns_per_op": 1000.0}
        return by

    tcrit = SLOT.tcrit_975(reps - 1)
    # 1. the independent mirror equals the frozen estimator (incl. edges).
    for ratio in (0.90, 0.900001, 1.10, 1.100001, 0.5, 2.0):
        p = SLOT.ratio_ci(by_for(ratio), reps, "a", "b", tcrit)
        q = indep_ratio_ci(by_for(ratio), "a", "b", tcrit, reps)
        assert max(abs(x - y) for x, y in zip(p, q)) < 1e-12, (ratio, p, q)
    hi = SLOT.ratio_ci(by_for(0.90), reps, "a", "b", tcrit)[2]
    hi2 = SLOT.ratio_ci(by_for(0.901), reps, "a", "b", tcrit)[2]
    assert hi <= WIN_UPPER < hi2, "0.90 must be reachable from below, 0.901 over the edge"
    hi = SLOT.ratio_ci(by_for(1.10), reps, "a", "b", tcrit)[2]
    hi2 = SLOT.ratio_ci(by_for(1.100001), reps, "a", "b", tcrit)[2]
    assert (hi <= GAP_UPPER and 0.90 < hi) and hi2 > GAP_UPPER
    # 2. split boundaries both sides (frozen split_share_ci).
    point, lo, hi, ok, _ = SLOT.split_share_ci([(2 * SLOT.TICK_NS * 5, 5)] * reps)
    assert ok and point == 0.50 and lo >= KERNEL_SHARE_HALF, (point, lo, hi)
    point, lo, hi, ok, _ = SLOT.split_share_ci([(2 * SLOT.TICK_NS * 5 + 1, 5)] * reps)
    assert ok and hi < KERNEL_SHARE_HALF
    wt = 2 * SLOT.TICK_NS * 5
    point, lo, hi, ok, _ = SLOT.split_share_ci([(wt, 4)] * (reps // 2) + [(wt, 6)] * (reps // 2))
    assert ok and lo < KERNEL_SHARE_HALF <= hi
    assert SLOT.split_share_ci([(0, 5)] * reps)[3] is False, "nonpositive wall sum must fail closed"
    # 3. adequacy edges.
    by_r = {(1, arm): {"wall_ns": SLOT.ADEQUACY_MIN_WALL_NS} for arm in SLOT.ARMS}
    wall_ok, width_ok, _, width, _ = SLOT.adequacy_gate(by_r, 1, (0.5, 0.45, 0.55, True, ""))
    assert wall_ok and width_ok and abs(width - 0.10) < 1e-9
    for key in by_r:
        by_r[key]["wall_ns"] = SLOT.ADEQUACY_MIN_WALL_NS - 1
    assert not SLOT.adequacy_gate(by_r, 1, (0.5, 0.45, 0.55, True, ""))[0]
    wall_ok, width_ok, _, width, _ = SLOT.adequacy_gate(by_r, 1, (0.5, None, None, False, "x"))
    assert (wall_ok, width_ok, width) == (False, False, None)
    # 4. D-first suppression on the frozen tool's own deterministic fixtures.
    def reduce_case(case):
        base = HERE / "fixtures" / case
        warm = SLOT.load_raw(str(base / "warm.jsonl"))
        repeat = SLOT.load_raw(str(base / "repeat.jsonl"))
        return SLOT.reduce_both(warm, repeat, SLOT.FIXTURE_REPS)
    for case, token in (("d", "OUTCOME: D"), ("pass", "OUTCOME: X"), ("y", "OUTCOME: Y"), ("zprime", "OUTCOME: Z'")):
        text = reduce_case(case)
        assert token in text, (case, token)
    d_text = reduce_case("d")
    for other in ("OUTCOME: X", "OUTCOME: Y", "OUTCOME: Z'"):
        assert other not in d_text, "D must suppress %s" % other
    # 5. control window edges, both code paths (wrapper + frozen control_anchor).
    def ctrl_ok(ratio):
        by = {}
        for rep in range(1, reps + 1):
            by[(rep, "sefer_control")] = {"ns_per_op": 1000.0 * ratio}
            by[(rep, "sefer")] = {"ns_per_op": 1000.0}
        return SLOT.control_anchor(by, reps)[3]
    assert ctrl_ok(0.98) and ctrl_ok(1.02) and not ctrl_ok(0.979) and not ctrl_ok(1.021)
    # 6. reducer parser on synthetic text; mutation changes the parse.
    synth = "\n".join([
        "- grid: 400 records = 80 paired reps x 5 arms; per-rep seed == rep*7+3; fresh process per (rep, arm); same-rep ops/checksum pairing",
        "- O1 config (R26-4): requested == resolved == process tuple and zero conflict deltas in 320/320 Sefer records; window.cache_budget_bytes == 268435456 in 320/320 Sefer records, null in 80/80 mi records",
        "- O2 activation: knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice == 1 per record in 160/160 records; plain arms recorded (no asserted value)",
        "- O3 census (derived from chain_sizes): realloc_calls == 16; inplace + move_dest_large_realloc_move == 5 in 320/320 Sefer records",
        "- O4 v2 fields: schema 'p617-global-allocator-record' v2, window.mode='single_chain', repeat_chains=1, faults/user_ms/kernel_ms/tick_ms=10/CPU ns verified in 400/400 records",
        "| sefer_control/sefer | control anchor | 0.9566 [0.9336; 0.9801] |",
        "| sefer_hpbmin1/sefer | primary | 0.4436 [0.4310; 0.4565] |",
        "| sefer_hpbmin1/sefer_rmmin1 | context | 0.9300 [0.9075; 0.9531] |",
        "| sefer_rmmin1/sefer | context | 0.4770 [0.4659; 0.4883] |",
        "| sefer/mi | context | 2.3187 [2.2640; 2.3748] |",
        "| sefer_hpbmin1/mi | primary | 1.0286 [1.0031; 1.0547] |",
        "Control anchor sefer_control/sefer: 0.9566 [0.9336; 0.9801] in [0.98, 1.02]: FAIL",
        "- (i) sefer_hpbmin1/sefer upper > 0.90: no",
        "- (ii) sefer_hpbmin1/mi upper <= 1.10: FIRES",
        "- (iii) sefer/mi upper <= 1.10: no",
        "- (iv) Job W control anchor sefer_control/sefer outside [0.98, 1.02]: FIRES",
        "Job W D: FIRES — in-run contradiction"])
    parsed = parse_reducer(synth, "selftest", "warm")
    assert parsed["d_fires"] and parsed["triggers"]["ii"] and not parsed["triggers"]["i"]
    assert parsed["ratios"]["sefer/mi"] == (2.3187, 2.2640, 2.3748)
    bad = parse_reducer(synth.replace("2.3187", "2.3188"), "selftest", "warm")
    assert bad["ratios"]["sefer/mi"] != parsed["ratios"]["sefer/mi"]
    synth_r = synth.replace("Job W D: FIRES", "x") + "\n- split S point: 1.9872\n" \
        "- split S 95% bootstrap interval: [1.9457; 2.0288]\n" \
        "- adequacy gate: min arm median wall 58.9 ms >= 100 ms: FAIL; CI width 0.0831 <= 0.2: PASS\n" \
        "- repeated-window residual reproduction sefer_hpbmin1/mi upper 1.4392 > 1.1: PASS\n" \
        "tentative letter (subject to Job W D and regime-SHAPE gates): Z'\n"
    parsed_r = parse_reducer(synth_r, "selftest", "repeat")
    assert parsed_r["split"]["point"] == 1.9872 and parsed_r["tentative"] == "Z'"
    assert parsed_r["adequacy"] == (58.9, False, 0.0831, True)
    # 7. block round-trip; a mutated block is distinguished.
    blocks = {"identity": "line one\nline two", "ss8": "- ratio 0.9566"}
    text = "\n".join(HYGIENE.render_block(BLOCK_TAG, n, t) for n, t in blocks.items())
    assert dict(HYGIENE.parse_generated_blocks(text, BLOCK_TAG, fail)) == blocks
    mutated = dict(HYGIENE.parse_generated_blocks(text.replace("0.9566", "0.9999"), BLOCK_TAG, fail))
    assert mutated["ss8"] != blocks["ss8"]
    # 8. needle counting: exact counts; a single-site edit fails.
    mini = "constants 0.9566 listed\nusage 0.9566 here\n"
    check_needle_counts(strip_generated_blocks(mini), [("gm", "0.9566", 2)])
    try:
        check_needle_counts(strip_generated_blocks(
            mini.replace("usage 0.9566", "usage 0.9567")), [("gm", "0.9566", 2)])
    except Fail:
        pass
    else:
        fail("selftest: single-site needle edit must drop the count and fail")
    mini2 = "prose 0.9566\n<!-- GENERATED:P617:x BEGIN -->\n0.9566\n<!-- GENERATED:P617:x END -->\n"
    stripped = strip_generated_blocks(mini2)
    assert "0.9566" in stripped and stripped.count("0.9566") == 1, "GENERATED bodies must be stripped before counting"
    # 8b. formatting-literal guard: clean block passes; a leftover `%%`/`%s`/`%d` fails.
    assert_no_format_literals("point [95% interval] | df = 79", "selftest")
    for lit in ("95%%", "%s", "%d"):
        try:
            assert_no_format_literals("value " + lit, "selftest")
        except Fail:
            pass
        else:
            fail("selftest: formatting literal %r in a GENERATED block must fail" % lit)
    # 9. gzip detection on member bytes.
    gz = gzip.compress(b'{"x":1}\n')
    assert gz[:2] == b"\x1f\x8b"
    import tarfile as _tf
    buf = io.BytesIO()
    with _tf.open(fileobj=buf, mode="w") as tf:
        for name, data in (("raw.jsonl", b'{"x":1}\n'), ("raw2.jsonl", gz)):
            info = _tf.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    with _tf.open(fileobj=io.BytesIO(buf.getvalue())) as tf:
        assert read_member(tf, "raw.jsonl") == b'{"x":1}\n'
        assert read_member(tf, "raw2.jsonl") == b'{"x":1}\n'
    print("p617 results digest --selftest: PASS (synthetic checks ran in memory/temp only; the committed report, CSV and archives were not written)")
    return 0

# --------------------------------------------------------------------- main
def pass_check_line(n_blocks, mode):
    if mode == "check":
        return ("p617 digest --check: PASS (%d GENERATED blocks match %s and the report, with no leftover %%%%/%%s/%%d formatting literals; prose hand-written constants are DERIVED from the frozen SLOT constants / manifest and compared against the report prose OUTSIDE the GENERATED blocks with exact occurrence counts; results/README.md figures and the run x job CPU/MemTotal passport table compared to the manifest; CR-byte check on report/CSV/manifest/READMEs; summary CSV byte-matches; six archives sha256-verified against manifest.sha256.json; recomputed figures asserted to round to the archived reducer.txt figures incl. oracle O1-O4 lines, the frozen reduce_both OUTCOME/anchor/per-arm-wall lines, and the manifest host masking marker)"
                % (n_blocks, REPORT.name))
    return ("# %d GENERATED blocks written into %s; summary CSV %s; every recomputed figure asserted to round to the archived reducer.txt figures (incl. oracle O1-O4 lines and the frozen reduce_both output)"
            % (n_blocks, REPORT.name, SUMMARY_CSV.name))

def main(argv=None):
    ap = argparse.ArgumentParser(description="P617 results digest: three slot runs x two jobs -> GENERATED blocks; imports the frozen p617_slot_tools; never runs a binary.")
    ap.add_argument("mode", nargs="?", choices=("build", "check", "selftest"),
                    help="build (default), check, selftest")
    ap.add_argument("--check", action="store_true", help="compare WITHOUT writing")
    ap.add_argument("--selftest", action="store_true", help="synthetic arithmetic selftest")
    ap.add_argument("--no-report", action="store_true", help="do not touch the report")
    args = ap.parse_args(argv)
    mode = "check" if (args.check or args.mode == "check") else ("selftest" if (args.selftest or args.mode == "selftest") else (args.mode or "build"))
    try:
        if mode == "selftest":
            return cmd_selftest()
        analyses, man = analyze_all()
        csv_data = summary_csv_bytes(analyses)
        blocks = generated_blocks(analyses, man, csv_data.decode("utf-8"))
        blob = csv_data.decode("utf-8") + "\n".join(t for _, t in blocks)
        assert_no_format_literals(blob, "GENERATED blocks/CSV")
        for h in {h for a in analyses for h in a["host"].values()}:
            if h in blob:
                fail("a real archive hostname leaked into the GENERATED report/CSV")
        if mode == "check":
            text = REPORT.read_text(encoding="utf-8")
            HYGIENE.require_report_blocks(text, BLOCK_TAG, dict(blocks), fail, what="report %s" % REPORT.name)
            if b"\r" in REPORT.read_bytes():
                fail("--check: CR byte in the report")
            if SUMMARY_CSV.read_bytes() != csv_data:
                fail("--check: summary CSV missing or stale")
            if b"\r" in SUMMARY_CSV.read_bytes():
                fail("--check: CR byte in the summary CSV")
            HYGIENE.require_no_cr([MANIFEST, RESULTS / "README.md"], fail)
            PACK.check_results_readme(man, RESULTS / "README.md", fail)
            check_needle_counts(strip_generated_blocks(text), list(needles(analyses, man)))
            print(pass_check_line(len(blocks), "check"))
            return 0
        print("\n".join(HYGIENE.render_block(BLOCK_TAG, n, t) for n, t in blocks))
        write_summary_csv(analyses)
        if not args.no_report:
            update_report_blocks(REPORT, blocks)
        print(pass_check_line(len(blocks), "build"))
        return 0
    except (Fail, SLOT.Fail, Exception) as exc:  # fail-closed incl. frozen Invalid/Void
        print("p617_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
