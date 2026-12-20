#!/usr/bin/env python3
"""P615 large_dense fault-path slot results digest (task #527; design
docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md).

Reads ONLY the committed archives under docs/perf/p615/results/ (twelve
deterministic tar.gz, one per (run, job); manifest.json verified first:
archive + member sha256, exact member list, source_identity, binary sha256
sidecars, CR-free). The frozen `p615_slot_tools.py` (and through it the frozen
P607/P610/P601 machinery and P606/P607 rules) is IMPORTED by path; nothing is
copied. Each job's archived reducer.txt is reproduced BYTE FOR BYTE by the
frozen reduce() and reconciled LINE BY LINE against recomputed frozen values.
The three runs and twelve hosts are NEVER pooled or averaged.

Modes: (default) verify + print GENERATED sections + write summary CSV;
--check verify archives, exact GENERATED block set (missing/changed/stale or
extra blocks rejected), summary CSV byte-match and CR-free report/CSV/README/
manifest, no writes; --pack --src DIR build
results/p615-<run>-<scenario>.tar.gz + manifest.json from unpacked artifact
tree DIR/run{1,2,3}/p615-slot-<scenario>/; --selftest synthetic fixture
through the SAME path (temp dir only). Measurement-only; no runtime default
changes; `perf(runtime)` is not used.
"""
from __future__ import annotations
import argparse
from contextlib import redirect_stdout
import csv
import hashlib
import importlib.util
import io
import json
import pathlib
import re
import statistics
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("digest_hygiene", HERE.parent / "digest_hygiene.py")
HYGIENE = importlib.util.module_from_spec(_spec)
sys.modules["digest_hygiene"] = HYGIENE
_spec.loader.exec_module(HYGIENE)
PERF = HERE.parent
ROOT = HERE.parents[2]
RESULTS = HERE / "results"
REPORT = PERF / "P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md"
CSV_OUT = PERF / "P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS_summary.csv"
TAG = "P615-RES"
BLOCK_ORDER = ("identity", "oracles", "time", "memory", "decision",
               "mechanism", "reducer", "runs", "read")
TOOLS = HYGIENE.load_module("p615_slot_tools", HERE / "p615_slot_tools.py")  # frozen tool import under `python -I`
RULES = TOOLS.p607rules
need, Fail = TOOLS.need, TOOLS.Fail
MIB = TOOLS.MIB
SCENS = tuple(TOOLS.SCENARIOS)
ARMS = tuple(TOOLS.ARMS)
NEW = tuple(TOOLS.NEW_ARMS)
TRT = tuple(TOOLS.TREATMENT_ARMS)
CLEAN_REPS, DIAG_REPS = TOOLS.CLEAN_REPS, TOOLS.DIAG_REPS
BASE, CTRL, REF, PRIMARY = (TOOLS.BASE_ARM, TOOLS.CONTROL_ARM,
                            TOOLS.REFERENCE_ARM, TOOLS.PRIMARY_SCENARIO)
RUN_ORDER = ("run1", "run2", "run3")
RUNS = {
    "run1": {"run_id": "50601403744", "carrier": "p739-p615-slot-run1-20261220",
             "archive_tag": "archive/p739-p615-slot-run1-20261220",
             "role": "primary (first preregistered dispatch)"},
    "run2": {"run_id": "50602271899", "carrier": "p740-p615-slot-run2-20261220",
             "archive_tag": "archive/p740-p615-slot-run2-20261220",
             "role": "repeat 1 of 2 (SS8(a); re-dispatched because the run1 wild "
                     "control anchor left [0.98, 1.02])"},
    "run3": {"run_id": "50602935947", "carrier": "p741-p615-slot-run3-20261220",
             "archive_tag": "archive/p741-p615-slot-run3-20261220",
             "role": "repeat 2 of 2 (SS8(a); re-dispatched because the run1 wild "
                     "control anchor left [0.98, 1.02])"},
}
SLOT = "p615"
SLOT_COMMIT = "1ba413c020305abe36ba3b650fc3b1b3cb766fd8"
SLOT_TREE = "6a7cc3f23f2d46fe2b54fc077d5b90b0f01b320f"
SOURCE_COMMIT = "81db2474713a918d70efd89d6b4d359a3c1feb1f"   # origin/main, PR #625 merge
SOURCE_TREE = "ac3e85695597af74aa5da8c7c1a394a35ae76e19"
CARGO_LOCK_SHA256 = ("d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872"
                     "fd8511ea673f4")
RUNNER = "ubuntu-latest"
SIZE_BOUND = 2 * MIB
JOB_OF = {s: "p615-slot-" + s for s in SCENS}
ARCHIVE_OF = lambda r, s: "p615-%s-%s.tar.gz" % (r, s)
CARRIER_DIFF = (".github/workflows/g1-leafpool-paired.yml (read-only `git diff --stat`: "
                "1 file changed)")
CANONICAL = ("clean.jsonl", "diag.jsonl", "clean_order.txt", "diag_order.txt",
             "host.txt", "order.txt", "reducer.txt", "source_identity.txt",
             "commands.txt", "selftest.txt", "thp.txt", "vj-clean.sha256",
             "vj-diag.sha256", "manifest.json", "commands_manifest.txt")
FORBIDDEN_BINARY = ("g1_wild_judge", "vj-clean", "vj-diag")
def mbegin(s): return HYGIENE.begin_marker(TAG, s)
def mend(s): return HYGIENE.end_marker(TAG, s)
def fail(s): raise ValueError(s)
def sha(b): return hashlib.sha256(b).hexdigest()
def rel(p): return pathlib.Path(p).resolve().relative_to(ROOT).as_posix()
def no_dup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            fail("duplicate JSON key " + k)
        d[k] = v
    return d
def strict_json(text, tag):
    return json.loads(text, object_pairs_hook=no_dup,
                      parse_constant=lambda c: fail(f"{tag}: JSON constant {c}"))
def parse_jsonl(blob, tag):
    rows = [strict_json(l, f"{tag} line {i}")
            for i, l in enumerate(blob.decode("utf-8").splitlines(), 1) if l.strip()]
    need(len(rows) > 0, f"{tag}: empty jsonl")
    return rows
def kv_text(blob, tag, required):
    out = {}
    for chunk in blob.decode("utf-8").replace(";", "\n").split("\n"):
        chunk = chunk.strip()
        if chunk:
            if "=" not in chunk:
                fail(f"{tag}: malformed key=value fragment {chunk!r}")
            k, v = chunk.split("=", 1)
            out[k.strip()] = v.strip()
    for k in required:
        if k not in out or not out[k]:
            fail(f"{tag}: missing {k}")
    return out
def check_member_name(name, tag):
    if name.startswith(("/", "\\")) or "\\" in name or \
            any(p in ("", "..", ".") for p in name.split("/")):
        fail(f"{tag}: unsafe member path {name!r}")
def verify_archive(archive_path, meta, tag):
    blob = pathlib.Path(archive_path).read_bytes()
    if len(blob) >= SIZE_BOUND:
        fail(f"{tag}: archive exceeds the {SIZE_BOUND} tier-3 bound "
             "(CLAUDE.md R34-24: not in git)")
    if len(blob) != meta.get("archive_bytes") or sha(blob) != meta.get("archive_sha256"):
        fail(f"{tag}: archive bytes/sha256 mismatch vs manifest")
    got = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        info = tf.getmembers()
        need(all(x.isfile() and not x.issym() and not x.islnk() for x in info),
             f"{tag}: non-regular archive member")
        names = [x.name for x in info]
        for n in names:
            check_member_name(n, tag)
            need(not (n.rsplit(".", 1)[0] in FORBIDDEN_BINARY and not n.endswith(".sha256")),
                 f"{tag}: executable/binary member must never be archived: {n}")
            need(not n.startswith("g1_wild_judge"), f"{tag}: judge binary archived: {n}")
        need(len(names) == len(set(names)) == meta.get("member_count")
             and set(names) == set(meta.get("members", {})),
             f"{tag}: exact member list mismatch vs manifest")
        for i in info:
            b = tf.extractfile(i).read()
            desc = meta["members"][i.name]
            if len(b) != i.size or len(b) != desc.get("bytes") or sha(b) != desc.get("sha256"):
                fail(f"{tag}:{i.name}: member integrity mismatch vs manifest")
            if b"\r" in b:
                fail(f"{tag}:{i.name}: CR byte in archive member")
            got[i.name] = b
    for name in CANONICAL:
        if name not in got:
            fail(f"{tag}: archive missing {name}")
    if "PASS" not in got["selftest.txt"].decode("utf-8"):
        fail(f"{tag}: archived selftest.txt does not report PASS")
    ident = kv_text(got["source_identity.txt"], f"{tag}:source_identity",
                    ("slot_commit", "tree", "cargo_lock_sha256"))
    need(ident["slot_commit"] == SLOT_COMMIT and ident["tree"] == SLOT_TREE
         and ident["cargo_lock_sha256"] == CARGO_LOCK_SHA256,
         f"{tag}: source_identity does not match the frozen run identity")
    if "source_identity" in meta:
        need(meta["source_identity"] == ident,
             f"{tag}: manifest source_identity differs from the archived sidecar")
    for side, key in (("vj-clean.sha256", "vj_clean_sha256"),
                      ("vj-diag.sha256", "vj_diag_sha256")):
        if side in got:
            line = got[side].decode("utf-8").strip().split("\n")[0].split()
            need(len(line) == 2 and len(line[0]) == 64 and
                 line[1].endswith(side.removesuffix(".sha256"))
                 and all(c in "0123456789abcdef" for c in line[0]),
                 f"{tag}:{side}: unexpected binary-sha sidecar shape")
            if key in meta:
                need(line[0] == meta[key], f"{tag}:{side}: manifest binary sha mismatch")
    host = got["host.txt"].decode("utf-8").strip()
    if "host" in meta:
        need(host == meta["host"], f"{tag}: manifest host differs from host.txt")
    return got
def verify_results(results=RESULTS):
    mpath = results / "manifest.json"
    if not mpath.exists():
        fail(f"no archived P615 results yet: expected {rel(mpath)}; --selftest "
             "works on synthetic fixtures; --pack builds it from an artifact tree")
    m = strict_json(mpath.read_text(encoding="utf-8"), "manifest.json")
    need(m.get("slot") == SLOT, "manifest slot must be p615")
    need(m.get("slot_commit") == SLOT_COMMIT and m.get("slot_tree") == SLOT_TREE
         and m.get("source_commit") == SOURCE_COMMIT
         and m.get("source_tree") == SOURCE_TREE
         and m.get("cargo_lock_sha256") == CARGO_LOCK_SHA256
         and m.get("runner") == RUNNER, "manifest identity differs from frozen")
    need(tuple(m.get("arms", ())) == ARMS, "manifest arms differ from the frozen arm list")
    need(m.get("clean_repeats") == CLEAN_REPS and m.get("diag_repeats") == DIAG_REPS,
         "manifest repeat counts differ")
    need(set(m.get("runs", {})) == set(RUN_ORDER), "manifest run set differs")
    for r in RUN_ORDER:
        for k in ("run_id", "carrier", "archive_tag", "role"):
            need(m["runs"][r].get(k) == RUNS[r][k], f"manifest {r}.{k} differs from frozen")
    need(set(m.get("scenarios", {})) == set(RUN_ORDER), "manifest scenarios run set differs")
    blobs = {}
    for r in RUN_ORDER:
        need(set(m["scenarios"][r]) == set(SCENS), f"manifest {r} scenario set differs")
        for s in SCENS:
            meta = m["scenarios"][r][s]
            need(meta.get("job") == JOB_OF[s] and meta.get("archive") == ARCHIVE_OF(r, s),
                 f"{r}/{s}: manifest job/archive name mismatch")
            path = results / ARCHIVE_OF(r, s)
            if not path.exists():
                fail(f"{r}/{s}: archive missing: {rel(path)}")
            blobs[(r, s)] = verify_archive(path, meta, f"{r}/{s}")
    return m, blobs
def tr(ci):
    return f"[{ci['ci_lo']:.6f},{ci['ci_hi']:.6f}]"
def analyze_job(got, run, scenario, meta):
    host = got["host.txt"].decode("utf-8").strip()
    hf = kv_text(got["host.txt"], f"{run}/{scenario}:host.txt", ("host",))
    cpu, kernel = hf.get("cpu", "not-recorded"), hf.get("kernel", "not-recorded")
    with tempfile.TemporaryDirectory(prefix="p615-digest-") as td:
        cp, dp, hp = (pathlib.Path(td, n) for n in ("c.jsonl", "d.jsonl", "h.txt"))
        cp.write_bytes(got["clean.jsonl"]); dp.write_bytes(got["diag.jsonl"]); hp.write_bytes(got["host.txt"])
        clean_rows, diag_rows = TOOLS.load_jsonl(str(cp)), TOOLS.load_jsonl(str(dp))
        clean = TOOLS.p601.check_series(clean_rows, scenario, CLEAN_REPS, True, host)
        diag = TOOLS.p601.check_series(diag_rows, scenario, DIAG_REPS, False, host)
        for rep in range(1, DIAG_REPS + 1):
            for arm in ARMS:
                keys = ("seed", "scale", "ops", "checksum")
                need(tuple(clean[rep, arm][k] for k in keys) == tuple(diag[rep, arm][k] for k in keys),
                     f"{run}/{scenario} rep{rep} {arm}: clean/diag workload identity mismatch")
        buf = io.StringIO()
        with redirect_stdout(buf):
            TOOLS.reduce(str(cp), str(dp), scenario, str(hp))
        transcript = buf.getvalue()
    archived = got["reducer.txt"].decode("utf-8")
    need(transcript.endswith("\n") and "RESULT UNDER FLAG" in transcript,
         f"{run}/{scenario}: reproduced reducer transcript incomplete")
    need(transcript == archived,
         f"{run}/{scenario}: fresh frozen-reducer run does NOT byte-match the archived reducer.txt")
    lines = transcript.splitlines()
    times = {a: [clean[r, a]["ns_per_op"] for r in range(1, CLEAN_REPS + 1)] for a in ARMS}
    meds = {a: statistics.median([clean[r, a]["peak_rss"] for r in range(1, CLEAN_REPS + 1)]) for a in ARMS}
    control = TOOLS.stats(times[CTRL], times["sefer"], f"{run}/{scenario}:control")
    trusted = RULES.control_ok(control["ci_lo"], control["ci_hi"])
    need(trusted == (control["ci_lo"] >= TOOLS.CONTROL_WINDOW[0] and control["ci_hi"] <= TOOLS.CONTROL_WINDOW[1]),
         f"{run}/{scenario}: control window assert")
    base_stats = {a: TOOLS.stats(times[a], times[BASE], f"{run}/{scenario}:{a}/{BASE}") for a in ARMS}
    parity = {a: TOOLS.stats(times[a], times[REF], f"{run}/{scenario}:{a}/{REF}") for a in ARMS}
    mech_entries, faults, counters = {}, {}, {}
    for arm in ARMS:
        recs = [diag[r, arm] for r in range(1, DIAG_REPS + 1)]
        entry = {"faults": [r.get("faults") for r in recs]}
        faults[arm] = entry["faults"]
        need(all(isinstance(v, int) and not isinstance(v, bool) for v in faults[arm]),
             f"{run}/{scenario} {arm}: exact faults counter missing/non-integer in diag")
        if arm in NEW:
            cs = [r["p615_stack"]["counters"] for r in recs]
            counters[arm] = {k: [c[k] for c in cs] for k in TOOLS.P615_COUNTER_KEYS}
            entry["p615_stack"] = counters[arm]
        elif arm in TOOLS.THP_ARMS:
            entry["p481"] = "no external readback (frozen emission list; judge-internal oracles)"
        mech_entries[arm] = entry
    act_summary = {}
    for arm in ARMS:
        if arm == REF:
            act_summary[arm] = "not_applicable"
        else:
            pf, px = TOOLS.P429_EXPECTED[arm]
            act_summary[arm] = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px,
                                "thp_min_256k": arm in TOOLS.THP_ARMS}
    r264_ok = r264_total = 0
    for row in clean_rows + diag_rows:
        lab = row.get("slot_arm")
        if lab in NEW:
            r264_total += 1
            pf, px = TOOLS.P429_EXPECTED[lab]
            want = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px}
            st = row.get("p615_stack", {})
            if (st.get("arm") == lab and st.get("requested") == want and st.get("publication") == want
                    and st.get("resolved") == want and st.get("config_conflicts_delta") == 0):
                r264_ok += 1
    need(r264_total == (CLEAN_REPS + DIAG_REPS) * len(NEW), f"{run}/{scenario}: R26-4 count")
    need(r264_ok == r264_total, f"{run}/{scenario}: R26-4 oracle not complete on every record")
    gates = {}
    for arm in NEW:
        pf, px = TOOLS.P429_EXPECTED[arm]
        c = counters[arm]
        req = ([("prefault_attempts", c["prefault_attempts"])] if pf else []) + \
              ([("prefix_cache_hits", c["prefix_cache_hits"])] if px else [])
        if scenario == PRIMARY:
            ok = sum(1 for i in range(DIAG_REPS) if all(vals[i] > 0 for _, vals in req))
            need(ok == DIAG_REPS, f"{run}/{scenario} {arm}: R30-8 activation gate failed")
            gates[arm] = f"GATE PASS {ok}/{DIAG_REPS} (" + ", ".join(f"{k}>0" for k, _ in req) + ")"
        else:
            gates[arm] = "recorded, not gated (guard)"
    dense = guard = None
    expected = []
    E = expected.append
    E(f"scenario={scenario} host={host}; clean={CLEAN_REPS}, diag={DIAG_REPS}; diagnostic wall time NOT USED")
    for arm in ARMS:
        E(f"mechanism[{arm}]: " + json.dumps(mech_entries[arm], sort_keys=True))
    E("activation oracles: " + json.dumps(act_summary, sort_keys=True))
    E(f"control CI={tr(control)} in [{TOOLS.CONTROL_WINDOW[0]},{TOOLS.CONTROL_WINDOW[1]}]: "
      f"{'PASS' if trusted else 'timing UNKNOWN'}")
    if not trusted:
        E("SS8(a): re-dispatch THIS SAME slot definition up to two additional repeats (same commit, "
          "same arm list) before any verdict is written; if the control still fails, report UNKNOWN "
          "and let the memory rule decide")
    if scenario == PRIMARY:
        rerun = parity[BASE]
        d_contradiction = not (rerun["ci_lo"] <= TOOLS.P607_U256K_PARITY_UPPER <= rerun["ci_hi"])
        tag = "IN-RUN CONTRADICTION with P607 (host-class change is the prime suspect); " if d_contradiction else ""
        E(f"{BASE}/{REF} parity CI={tr(rerun)} vs P607 upper {TOOLS.P607_U256K_PARITY_UPPER}: {tag}"
          f"letter D {'FIRES' if d_contradiction else 'does not fire'}")
        dense = {"_rerun": rerun, "_d": d_contradiction,
                 "_breach_base": bool(RULES.memory_breach(meds[BASE], meds[REF])[0])}
        for arm in TRT:
            bc, par = base_stats[arm], parity[arm]
            med_ratio_base = meds[arm] / meds[BASE]; med_delta_base = meds[arm] - meds[BASE]
            med_ratio_mi = meds[arm] / meds[REF]; med_delta_mi = meds[arm] - meds[REF]
            sub = "PASS" if bc["ci_hi"] <= TOOLS.WIN_UPPER_MAX else "NO"
            if not trusted:
                sub = "UNKNOWN"
            ind = ("INDICATIVE (point <= 0.90, upper > 0.90): below the preregistered bar"
                   if not bc["ci_hi"] <= TOOLS.WIN_UPPER_MAX and bc["geomean"] <= TOOLS.WIN_UPPER_MAX else "")
            rev = med_ratio_base <= TOOLS.MEM_WIN_RATIO_MAX and med_delta_base <= TOOLS.MEM_WIN_DELTA_MAX_BYTES
            need(rev == (med_ratio_base <= 0.90 and med_delta_base <= -32 * MIB), f"{run}/{scenario} {arm}: reverse-rule assert")
            pv = "PASS" if trusted and RULES.parity_pass(par["ci_hi"]) else ("UNKNOWN" if not trusted else "NO")
            breach = bool(RULES.memory_breach(meds[arm], meds[REF])[0])
            need(breach == (med_ratio_mi > TOOLS.MEM_RATIO_MAX and med_delta_mi > TOOLS.MEM_DELTA_MAX_BYTES),
                 f"{run}/{scenario} {arm}: dual-rule assert")
            decision = TOOLS._letter(arm, bc["ci_hi"], bc["geomean"], med_ratio_base,
                                     med_delta_base, par["ci_hi"], meds[arm], meds[REF], trusted)
            substantial = (bc["ci_hi"] <= TOOLS.WIN_UPPER_MAX) or rev
            want_prefix = ("UNKNOWN" if not trusted else "C" if not substantial else
                           "A" if RULES.parity_pass(par["ci_hi"]) and not breach else "B")
            need(decision.startswith(want_prefix), f"{run}/{scenario} {arm}: letter mapping assert")
            E(f"dense {arm} vs {BASE} substantial upper<={TOOLS.WIN_UPPER_MAX}: {sub} CI={tr(bc)} {ind}")
            E(f"dense {arm} vs {BASE} memory reverse rule (ratio<={TOOLS.MEM_WIN_RATIO_MAX} AND "
              f"delta<={TOOLS.MEM_WIN_DELTA_MAX_BYTES / MIB:.0f} MiB): {'PASS' if rev else 'NO'} "
              f"ratio={med_ratio_base:.6f} delta_bytes={med_delta_base:.0f}")
            E(f"dense {arm} vs {REF} parity upper<={TOOLS.PARITY_UPPER_MAX}: {pv} CI={tr(par)}")
            E(f"dense {arm} vs {REF} memory dual rule (ratio>{TOOLS.MEM_RATIO_MAX} AND "
              f"delta>{TOOLS.MEM_DELTA_MAX_BYTES / MIB:.0f} MiB): {'BREACH' if breach else 'no breach'} "
              f"ratio={med_ratio_mi:.6f} delta_bytes={med_delta_mi:.0f}")
            E(f"decision[{arm}]: {decision}")
            dense[arm] = {"base": bc, "par": par, "sub": sub, "ind": ind, "rev": rev, "pv": pv,
                          "breach": breach, "med_ratio_base": med_ratio_base,
                          "med_delta_base": med_delta_base, "med_ratio_mi": med_ratio_mi,
                          "med_delta_mi": med_delta_mi, "decision": decision}
        if d_contradiction:
            E("letter D: the in-run contradiction with P607 is recorded; the P615 arm verdicts "
              "above are still computed in-run (all comparisons are within-job), but the owner "
              "re-scopes before any flag decision")
    else:
        guard = {}
        for arm in TRT:
            gst = base_stats[arm]
            gv = ("within guard" if gst["ci_hi"] <= TOOLS.GUARD_UPPER_MAX
                  else "under a flag (guard time price)") if trusted else "UNKNOWN"
            ratio_mi = meds[arm] / meds[REF]; delta_mi = meds[arm] - meds[REF]
            breach = bool(RULES.memory_breach(meds[arm], meds[REF])[0])
            E(f"{scenario} {arm}/{BASE} upper<={TOOLS.GUARD_UPPER_MAX}: {gv} CI={tr(gst)}")
            E(f"{scenario} {arm}/{REF} memory dual rule (ratio>{TOOLS.MEM_RATIO_MAX} AND "
              f"delta>{TOOLS.MEM_DELTA_MAX_BYTES / MIB:.0f} MiB): "
              f"{'under a flag (guard memory breach)' if breach else 'no breach'} "
              f"ratio={ratio_mi:.6f} delta_bytes={delta_mi:.0f}")
            guard[arm] = {"st": gst, "gv": gv, "ratio_mi": ratio_mi, "delta_mi": delta_mi, "breach": breach}
    for arm in ARMS:
        E(RULES.memory_verdict_line(arm, meds[arm], meds[REF]))
    E("RESULT UNDER FLAG; no default change")
    need(expected == lines, f"{run}/{scenario}: line-by-line reducer reconciliation failed "
         f"(expected {len(expected)} lines, transcript {len(lines)} lines)")
    fstat = {a: (statistics.median(faults[a]), min(faults[a]), max(faults[a])) for a in ARMS}
    cstat = {a: {k: (statistics.median(v), min(v), max(v)) for k, v in counters[a].items()} for a in NEW}
    return {
        "run": run, "scenario": scenario, "host": host, "cpu": cpu, "kernel": kernel,
        "trusted": trusted, "control": control, "times": times,
        "meds_ns": {a: statistics.median(times[a]) for a in ARMS}, "mem": meds,
        "base_stats": base_stats, "parity": parity, "dense": dense, "guard": guard,
        "r264": (r264_ok, r264_total), "gates": gates, "fstat": fstat, "cstat": cstat,
        "mech_entries": mech_entries, "reducer_bytes": len(got["reducer.txt"]),
        "reducer_lines": len(lines), "meta": meta,
        "thp": got["thp.txt"].decode("utf-8").strip(),
    }
def guard_flag(an, arm):
    g = an["guard"][arm]
    flags = []
    if not an["trusted"]:
        flags.append("time UNKNOWN (control outside [0.98, 1.02])")
    elif g["st"]["ci_hi"] > TOOLS.GUARD_UPPER_MAX:
        flags.append("guard time price (upper > 1.10)")
    if g["breach"]:
        flags.append("guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)")
    if not flags:
        return "within guard"
    if not an["trusted"] and not g["breach"]:
        return "time UNKNOWN; no memory breach"
    return "under a flag (" + "; ".join(flags) + ")"
def inrun_inline(an):
    s = an["scenario"]
    ctl = "control %s" % ("PASS" if an["trusted"] else "UNKNOWN")
    if s == PRIMARY:
        letters = "; ".join("%s %s" % (a, an["dense"][a]["decision"]) for a in TRT)
        return "%s; outcomes: %s; letter D %s" % (
            ctl, letters, "FIRES" if an["dense"]["_d"] else "does not fire")
    return ctl + "; " + "; ".join("%s %s" % (a, guard_flag(an, a)) for a in TRT)
def scenario_verdict(an_by_run, run, s):
    an = an_by_run[(run, s)]
    if run != "run1":
        return "REPEAT %s (descriptive; not the primary dispatch): %s" % (run, inrun_inline(an))
    if s == "wild" and not an["trusted"]:
        reps_unknown = all(not an_by_run[(r, s)]["trusted"] for r in ("run2", "run3"))
        mem = "; ".join("%s %s" % (a, "guard memory breach vs mi"
                                   if an["guard"][a]["breach"] else "no memory breach vs mi")
                        for a in TRT)
        return ("PRIMARY run 1: control UNKNOWN; repeat runs 2 and 3 control %s -> "
                "SS8(a) TIME UNKNOWN; the memory rule decides: %s" % (
                    "still UNKNOWN" if reps_unknown else "mixed", mem))
    return "PRIMARY run 1 (decisive): " + inrun_inline(an)
def compute(m, blobs, source_note):
    an_by_run = {(r, s): analyze_job(blobs[(r, s)], r, s, m["scenarios"][r][s])
                 for r in RUN_ORDER for s in SCENS}
    csvrows = []
    ident = ["- Data source: %s" % source_note,
             "- Slot %s: THREE CI runs of ONE slot definition (slot commit %s; runner %s; "
             "workflow_dispatch; workflow input seed = 0 (base), per-repeat record seed = base + rep (1..%d clean / "
             "1..%d diag), scale 1; never pooled, never averaged)" % (SLOT, SLOT_COMMIT, RUNNER, CLEAN_REPS, DIAG_REPS)]
    for r in RUN_ORDER:
        ident.append("- %s: run id %s; carrier %s; archive tag %s; role %s" % (
            r, RUNS[r]["run_id"], RUNS[r]["carrier"], RUNS[r]["archive_tag"], RUNS[r]["role"]))
    ident += [
        "- TWO trees, named separately: source commit %s (origin/main, PR #625 merge) with ITS "
        "tree %s; slot commit %s with ITS tree %s; carrier differs from the source ONLY in %s; "
        "the trees are DISTINCT" % (SOURCE_COMMIT, SOURCE_TREE, SLOT_COMMIT, SLOT_TREE, CARRIER_DIFF),
        "- Arms (design SS2, frozen order): " + ", ".join(ARMS),
        "- clean n=%d, diag n=%d per (run, job); paired 95%% t intervals on same-repetition log "
        "ratios (frozen P601 machinery); diagnostic wall time NEVER used" % (CLEAN_REPS, DIAG_REPS),
        "- cargo_lock_sha256: %s; each job's archived source_identity.txt matches the slot "
        "commit, the slot tree and this Cargo.lock sha256 (verified fail-closed)" % CARGO_LOCK_SHA256]
    for r in RUN_ORDER:
        for s in SCENS:
            an = an_by_run[(r, s)]; meta = an["meta"]
            ident.append("- %s %s (job %s): archive %s %d bytes, sha256 %s, %d members (under "
                "the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); "
                "host: %s; host_cpu: %s; host_kernel: %s; thp: %s; binaries sha256: clean %s, "
                "diag %s" % (r, s, JOB_OF[s], ARCHIVE_OF(r, s), meta["archive_bytes"],
                meta["archive_sha256"], meta["member_count"], an["host"], an["cpu"], an["kernel"],
                an["thp"], meta["vj_clean_sha256"], meta["vj_diag_sha256"]))
    orc = ["### Oracles per (run, job) (GENERATED; control anchor, R26-4 config readback, "
           "R30-8 activation counters; diagnostic records never timing evidence)", ""]
    for r in RUN_ORDER:
        for s in SCENS:
            an = an_by_run[(r, s)]; ok, total = an["r264"]
            gate_txt = "; ".join("%s %s" % (a, an["gates"][a]) for a in NEW)
            orc.append("- %s %s (job %s; host_cpu %s): control anchor (sefer_control/sefer) CI=%s "
                "in [0.98, 1.02]: %s; R26-4 p615_stack requested==publication==resolved==arm pair "
                "with config_conflicts_delta==0 in %d/%d p615-arm records (numerator = complete "
                "oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); "
                "R30-8: %s" % (r, s, JOB_OF[s], an["cpu"], tr(an["control"]),
                "PASS" if an["trusted"] else "timing UNKNOWN", ok, total, gate_txt))
    orc += ["", "| run | scenario | arm | n | prefault_attempts | prefault_activations | "
            "prefault_refusals | prefix_cache_hits | prefix_tie_deviations | R30-8 gate |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for r in RUN_ORDER:
        for s in SCENS:
            an = an_by_run[(r, s)]
            for a in NEW:
                c = an["cstat"][a]
                cells = " | ".join("%d [%d..%d]" % c[k] for k in (
                    "prefault_attempts", "prefault_activations", "prefault_refusals",
                    "prefix_cache_hits", "prefix_tie_deviations"))
                orc.append("| %s | %s | %s | %d | %s | %s |" % (r, s, a, DIAG_REPS, cells, an["gates"][a]))
    orc += ["", "Counter cells are median [min..max] over the %d diagnostic repeats of the arm "
            "(exact P481 deltas); gate applies in large_dense only, guard scenarios record the "
            "counters without gating them." % DIAG_REPS]
    tm = ["### Paired time ratios (GENERATED; arm/p606_u256k and arm/mi: geomean ratio, two-sided "
          "95%% t interval on same-repetition log ratios, n=%d, df=%d; SS3 rules: substantial upper "
          "<= 0.90 vs p606_u256k on large_dense, guard upper <= 1.10 vs p606_u256k, parity upper "
          "<= 1.10 vs mi is a separate column)" % (CLEAN_REPS, CLEAN_REPS - 1), "",
          "| run | scenario | arm | median ns | ratio vs p606_u256k | 95%% CI vs p606_u256k | "
          "verdict vs p606_u256k | ratio vs mi | 95%% CI vs mi | parity upper <= 1.10 vs mi |",
          "|---|---|---|---:|---:|---|---|---:|---|---|"]
    mem = ["### Clean median peak RSS and the SS3 memory rules (GENERATED; bytes exact, MiB "
           "display only; medians over the %d clean reps; dual rule vs mi: BREACH iff ratio > 1.10 "
           "AND delta > 64 MiB; memory reverse rule vs p606_u256k for the three treatment arms: "
           "WIN iff ratio <= 0.90 AND delta <= -32 MiB)" % CLEAN_REPS, "",
           "| run | scenario | arm | median bytes | ratio vs mi | delta vs mi (bytes) | delta "
           "vs mi (MiB) | dual breach vs mi | reverse ratio vs p606_u256k | reverse delta vs "
           "p606_u256k (bytes) | reverse rule vs p606_u256k |",
           "|---|---|---|---:|---:|---:|---:|---|---:|---:|---|"]
    dec = ["### Decisions (GENERATED; SS3 outcomes letter A/B/C/D for the three treatment arms on "
           "large_dense, guard flag status on large/wild/phase, and the scenario verdict under the "
           "adopted SS8(a) reading; the primary dispatch is run 1, runs 2-3 are descriptive repeats "
           "launched only because the run1 wild control anchor left [0.98, 1.02])", ""]
    mech = ["### Mechanism table (GENERATED; exact diagnostics faults counter, medians [min..max] "
            "over the %d diagnostic repeats; DESCRIPTIVE MECHANISM ONLY — never time evidence; "
            "delta = arm median minus reference median, ratio numerator = arm median faults, "
            "denominator = reference median faults)" % DIAG_REPS, "",
            "| run | scenario | arm | n | faults median [min..max] | delta vs p606_u256k "
            "(median diff) | faults ratio arm/p606_u256k | delta vs mi (median diff) | faults "
            "ratio arm/mi |", "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    red = ["### Frozen-reducer reproduction and line-by-line reconciliation (GENERATED; the "
           "archived reducer.txt of each job vs a fresh run of the SAME frozen p615_slot_tools."
           "reduce on the archived clean/diag/host members, and every reducer line vs "
           "independently recomputed frozen values)", ""]
    runs = ["### Cross-run descriptive comparison (GENERATED; runs and hosts are NEVER pooled or "
            "averaged — one row per (run, job), descriptive only; hosts differ across runs for "
            "large/wild/phase and are recorded per job; large_dense ran on the same CPU class in "
            "all three runs)", "",
            "| run | scenario | host_cpu | host_kernel | control CI | control | p606_u256k/mi "
            "parity CI | letter D | p615_a vs p606_u256k | p615_b | p615_ab | memory p615_a/b/ab "
            "ratio vs mi | scenario verdict |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    f6 = lambda x: "%.6f" % x
    f0 = lambda x: "%.0f" % x
    for r in RUN_ORDER:
        for s in SCENS:
            an = an_by_run[(r, s)]
            for a in ARMS:
                bc, par = an["base_stats"][a], an["parity"][a]
                if a == BASE:
                    vb = "base"
                elif a not in TRT:
                    vb = "context"
                elif s == PRIMARY:
                    vb = ("UNKNOWN" if not an["trusted"] else "PASS (upper<=0.90)"
                          if an["dense"][a]["sub"] == "PASS" else "INDICATIVE (point<=0.90, "
                          "upper>0.90)" if an["dense"][a]["ind"] else "NO")
                else:
                    vb = an["guard"][a]["gv"]
                pv = ("PASS" if an["trusted"] and RULES.parity_pass(par["ci_hi"])
                      else ("UNKNOWN" if not an["trusted"] else "NO"))
                tm.append("| %s | %s | %s | %.3f | %.6f | %s | %s | %.6f | %s | %s |" % (
                    r, s, a, an["meds_ns"][a], bc["geomean"], tr(bc), vb, par["geomean"], tr(par), pv))
                ratio_mi = an["mem"][a] / an["mem"][REF]; delta_mi = an["mem"][a] - an["mem"][REF]
                breach = bool(RULES.memory_breach(an["mem"][a], an["mem"][REF])[0])
                rev_s = rev_d = rev_v = "n/a"
                if a in TRT:
                    rev_r = an["mem"][a] / an["mem"][BASE]; rev_dd = an["mem"][a] - an["mem"][BASE]
                    rev_s, rev_d = f6(rev_r), f0(rev_dd)
                    rev_v = "PASS" if (rev_r <= TOOLS.MEM_WIN_RATIO_MAX
                                       and rev_dd <= TOOLS.MEM_WIN_DELTA_MAX_BYTES) else "NO"
                mem.append("| %s | %s | %s | %.0f | %s | %s | %s | %s | %s | %s | %s |" % (
                    r, s, a, an["mem"][a], f6(ratio_mi), f0(delta_mi), f6(delta_mi / MIB),
                    breach, rev_s, rev_d, rev_v))
                f_med, f_min, f_max = an["fstat"][a]
                fb, fm = an["fstat"][BASE][0], an["fstat"][REF][0]
                mech.append("| %s | %s | %s | %d | %.1f [%d..%d] | %+.1f | %s | %+.1f | %s |" % (
                    r, s, a, DIAG_REPS, f_med, f_min, f_max, f_med - fb, f6(f_med / fb),
                    f_med - fm, f6(f_med / fm)))
                cs = [("%.1f" % an["cstat"][a][k][0]) if a in NEW else "" for k in (
                    "prefault_attempts", "prefault_activations", "prefault_refusals",
                    "prefix_cache_hits", "prefix_tie_deviations")]
                csvrows.append([r, RUNS[r]["run_id"], RUNS[r]["carrier"], RUNS[r]["archive_tag"],
                    RUNS[r]["role"], s, JOB_OF[s], an["host"], an["cpu"], an["kernel"],
                    f6(an["control"]["ci_lo"]), f6(an["control"]["ci_hi"]),
                    "PASS" if an["trusted"] else "UNKNOWN", a, BASE, f6(bc["geomean"]),
                    f6(bc["ci_lo"]), f6(bc["ci_hi"]), vb, f6(par["geomean"]), f6(par["ci_lo"]),
                    f6(par["ci_hi"]), pv, f0(an["mem"][a]), f6(ratio_mi), f0(delta_mi),
                    f6(delta_mi / MIB), breach, rev_s, rev_d, rev_v,
                    an["dense"][a]["decision"] if s == PRIMARY and a in TRT else "",
                    guard_flag(an, a) if s != PRIMARY and a in TRT else "",
                    scenario_verdict(an_by_run, r, s), DIAG_REPS, "%.1f" % f_med, f_min, f_max,
                    "%+.1f" % (f_med - fb), "%+.1f" % (f_med - fm)] + cs +
                    [SLOT_COMMIT, SOURCE_COMMIT])
            if s == PRIMARY:
                for a in TRT:
                    dec.append("- %s %s %s: decision %s" % (r, s, a, an["dense"][a]["decision"]))
                dec.append("- %s %s letter D: %s (in-run p606_u256k/mi parity CI=%s vs P607 upper "
                           "1.1209)" % (r, s, "FIRES" if an["dense"]["_d"] else "does not fire",
                                        tr(an["dense"]["_rerun"])))
            else:
                for a in TRT:
                    g = an["guard"][a]
                    dec.append("- %s %s %s: time %s (upper CI=%s); memory %s (ratio %.6f, delta "
                               "%.0f bytes); combined: %s" % (
                                   r, s, a, g["gv"], tr(g["st"]),
                                   "BREACH" if g["breach"] else "no breach", g["ratio_mi"],
                                   g["delta_mi"], guard_flag(an, a)))
            dec.append("- %s %s SCENARIO VERDICT (adopted rule): %s" % (
                r, s, scenario_verdict(an_by_run, r, s)))
            red.append("- %s %s: archived reducer.txt %d bytes / %d lines: fresh frozen reduce "
                       "byte-match MATCH; line-by-line reconciliation %d/%d lines match "
                       "recomputed frozen values; mechanism[arm] faults/P481 counters equal "
                       "diag.jsonl records %d/%d arms; memory lines %d/%d" % (
                           r, s, an["reducer_bytes"], an["reducer_lines"], an["reducer_lines"],
                           an["reducer_lines"], len(ARMS), len(ARMS), len(ARMS), len(ARMS)))
            par_r = an["parity"][BASE]
            bs = [an["base_stats"][a] for a in TRT]
            runs.append("| %s | %s | %s | %s | %s | %s | %s | %s | %.6f %s | %.6f %s | "
                        "%.6f %s | %.4f / %.4f / %.4f | %s |" % (
                            r, s, an["cpu"], an["kernel"], tr(an["control"]),
                            "PASS" if an["trusted"] else "UNKNOWN", tr(par_r),
                            ("FIRES" if an["dense"]["_d"] else "does not fire")
                            if s == PRIMARY else "n/a (large_dense only)",
                            bs[0]["geomean"], tr(bs[0]), bs[1]["geomean"], tr(bs[1]),
                            bs[2]["geomean"], tr(bs[2]), *[an["mem"][a] / an["mem"][REF] for a in TRT],
                            scenario_verdict(an_by_run, r, s)))
    read = read_block(an_by_run)
    need(len(csvrows) == len(RUN_ORDER) * len(SCENS) * len(ARMS), "CSV row count assert")
    need(len(mech) == 4 + len(csvrows), "mechanism row count assert")
    return csvrows, {"identity": ident, "oracles": orc, "time": tm, "memory": mem,
                     "decision": dec, "mechanism": mech, "reducer": red, "runs": runs, "read": read}
def read_block(an_by_run):
    L = ["### Read of the table (GENERATED; computed from the SAME verified analysis the "
         "other blocks print; the prose report, card 162 and the CHANGELOG entry may quote "
         "headline numbers ONLY from this block; runs and hosts are never pooled)", ""]
    ld = {r: an_by_run[(r, PRIMARY)] for r in RUN_ORDER}
    pass_n = sum(1 for r in RUN_ORDER if ld[r]["trusted"])
    d_n = sum(1 for r in RUN_ORDER if ld[r]["dense"]["_d"])
    r1 = ld["run1"]
    outs = "; ".join("%s %s" % (a, r1["dense"][a]["decision"]) for a in TRT)
    same_c = all(ld[r]["dense"][a]["decision"].startswith("C") for r in RUN_ORDER for a in TRT)
    sub_txt = "; ".join("%s %s CI=%s" % (a, r1["dense"][a]["sub"], tr(r1["dense"][a]["base"])) for a in TRT)
    rev_txt = "; ".join("%s %s (ratio %.6f)" % (a, "PASS" if r1["dense"][a]["rev"] else "NO",
                                                r1["dense"][a]["med_ratio_base"]) for a in TRT)
    par_txt = "; ".join("%s %s CI=%s" % (a, r1["dense"][a]["pv"], tr(r1["dense"][a]["par"])) for a in TRT)
    def mtxt(r, a):
        br = bool(RULES.memory_breach(ld[r]["mem"][a], ld[r]["mem"][REF])[0])
        return "%s %s (ratio %.6f)" % (a, "BREACH" if br else "no breach",
                                       ld[r]["mem"][a] / ld[r]["mem"][REF])
    dual_txt = "; ".join(mtxt("run1", a) for a in (BASE,) + TRT)
    breach_all = all(bool(RULES.memory_breach(ld[r]["mem"][a], ld[r]["mem"][REF])[0])
                     for r in RUN_ORDER for a in (BASE,) + TRT)
    L.append(
        "- large_dense: control anchor PASS in %d/3 runs (numerator = runs whose sefer_control/"
        "sefer CI sits inside [0.98, 1.02], denominator = all 3 runs); %s — the in-run "
        "p606_u256k/mi parity CI is %s (run1), %s (run2), %s (run3) against the P607 published "
        "upper 1.1209. Primary run 1 outcomes: %s%s. Run 1 substantial upper<=0.90: %s; "
        "memory reverse rule run 1: %s; parity vs mi upper<=1.10 run 1: %s; memory dual rule "
        "vs mi run 1: %s (%s). No cross-run pooling." % (
            pass_n, "letter D FIRES in %d/3 runs" % d_n if d_n else
            "letter D does not fire in any of the 3 runs",
            tr(ld["run1"]["parity"][BASE]), tr(ld["run2"]["parity"][BASE]),
            tr(ld["run3"]["parity"][BASE]), outs,
            " (runs 2 and 3 print the same C outcome for all three arms)" if same_c else "",
            sub_txt, rev_txt, par_txt, dual_txt,
            "breach in runs 2 and 3 as well" if breach_all else "not breached in every repeat run"))
    for scen in ("large", "wild", "phase"):
        parts = []
        for r in RUN_ORDER:
            an = an_by_run[(r, scen)]
            if an["trusted"]:
                arms_txt = "; ".join("%s %s (time upper CI=%s, memory ratio %.6f vs mi)" % (
                    a, guard_flag(an, a), tr(an["guard"][a]["st"]), an["guard"][a]["ratio_mi"]) for a in TRT)
            else:
                arms_txt = "; ".join("%s %s (memory ratio %.6f vs mi)" % (
                    a, guard_flag(an, a), an["guard"][a]["ratio_mi"]) for a in TRT)
            parts.append("%s control %s CI=%s [host_cpu %s]: %s" % (
                r, "PASS" if an["trusted"] else "UNKNOWN", tr(an["control"]), an["cpu"], arms_txt))
        if scen == "wild" and all(not an_by_run[(r, scen)]["trusted"] for r in RUN_ORDER):
            lead = "- wild: per SS8(a), after two repeats the time verdict is UNKNOWN; the memory rule decides. "
        elif an_by_run[("run1", scen)]["trusted"]:
            lead = ("- %s: primary run 1 (decisive dispatch; repeats 2-3 are descriptive and were "
                    "dispatched only because the run1 wild control anchor failed). " % scen)
        else:
            lead = "- %s: primary run 1 control UNKNOWN. " % scen
        L.append(lead + "; ".join(parts) + ". Runs and hosts are never pooled.")
    L.append("- Mechanism (description, not a cause): see the `mechanism` block; the diagnostic "
             "faults and P481 counters are exact, recorded per diagnostic repeat, and are never time evidence.")
    return L
def render_all(sec):
    out = []
    for name in BLOCK_ORDER:
        need(sec.get(name), "empty generated section " + name)
        out += [mbegin(name)] + sec[name] + [mend(name), ""]
    return "\n".join(out)

CSV_HEADER = (
    "run", "run_id", "carrier", "archive_tag", "role", "scenario", "job", "host",
    "host_cpu", "kernel", "control_ci_lo", "control_ci_hi", "control_status", "arm",
    "base_arm", "base_ratio_gm", "base_ci_lo", "base_ci_hi", "verdict_vs_base",
    "parity_ratio_gm", "parity_ci_lo", "parity_ci_hi", "parity_upper_le_1_10",
    "memory_median_bytes", "memory_ratio_vs_mi", "memory_delta_bytes",
    "memory_delta_mib", "memory_breach_vs_mi", "memory_reverse_ratio_vs_base",
    "memory_reverse_delta_bytes", "memory_reverse_rule", "outcome_decision",
    "guard_flag_status", "scenario_verdict", "faults_n", "faults_median", "faults_min",
    "faults_max", "faults_delta_vs_base", "faults_delta_vs_mi",
    "prefault_attempts_median", "prefault_activations_median", "prefault_refusals_median",
    "prefix_cache_hits_median", "prefix_tie_deviations_median", "slot_commit",
    "source_commit")
def csv_text(csvrows):
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for row in csvrows:
        need(len(row) == len(CSV_HEADER), "CSV row width assert")
        w.writerow(row)
    return buf.getvalue()
def sections_match(text, sec):
    try:
        HYGIENE.require_report_blocks(text, TAG, {n: "\n".join(sec[n]) for n in sec}, fail)
    except (Fail, ValueError) as e:
        return False, str(e)
    return True, None
tar_bytes_deterministic = HYGIENE.tar_gz_bytes_deterministic
def cmd_pack(src_dir):
    src = pathlib.Path(src_dir)
    if not src.is_dir():
        fail(f"--pack: source dir not found: {src_dir}")
    RESULTS.mkdir(parents=True, exist_ok=True)
    manifest = {
        "slot": SLOT, "slot_commit": SLOT_COMMIT, "slot_tree": SLOT_TREE,
        "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE,
        "carrier_diff": CARRIER_DIFF, "cargo_lock_sha256": CARGO_LOCK_SHA256,
        "runner": RUNNER, "arms": list(ARMS), "clean_repeats": CLEAN_REPS,
        "diag_repeats": DIAG_REPS, "runs": {r: dict(RUNS[r]) for r in RUN_ORDER},
        "source_identity": {"slot_commit": SLOT_COMMIT, "tree": SLOT_TREE,
                            "cargo_lock_sha256": CARGO_LOCK_SHA256},
        "scenarios": {}}
    total = 0
    for r in RUN_ORDER:
        manifest["scenarios"][r] = {}
        for s in SCENS:
            d = src / r / JOB_OF[s]
            if not d.is_dir():
                fail(f"--pack: missing job directory {d}")
            members = []
            for p in sorted(d.iterdir()):
                if not p.is_file():
                    fail(f"--pack: unexpected non-file entry: {p.name}")
                n = p.name
                if n not in ("vj-clean.sha256", "vj-diag.sha256") and (
                        n.rsplit(".", 1)[0] in FORBIDDEN_BINARY or n.startswith("g1_wild_judge")):
                    fail(f"--pack: executable/binary must never be archived: {n} "
                         "(its sha256 sidecar travels instead)")
                data = p.read_bytes()
                if b"\r" in data:
                    fail(f"--pack: CR byte in artifact member {r}/{s}/{n}")
                members.append((n, data))
            md = dict(members)
            for req in CANONICAL:
                if req not in md:
                    fail(f"--pack: {r}/{s}: artifact missing required file: {req}")
            ident = kv_text(md["source_identity.txt"], f"{r}/{s}:source_identity",
                            ("slot_commit", "tree", "cargo_lock_sha256"))
            need(ident["slot_commit"] == SLOT_COMMIT and ident["tree"] == SLOT_TREE
                 and ident["cargo_lock_sha256"] == CARGO_LOCK_SHA256,
                 f"--pack: {r}/{s}: source_identity does not match the frozen run identity")
            if "PASS" not in md["selftest.txt"].decode("utf-8"):
                fail(f"--pack: {r}/{s}: selftest.txt does not report PASS")
            hf = kv_text(md["host.txt"], f"{r}/{s}:host.txt", ("host",))
            vj = {}
            for side in ("vj-clean.sha256", "vj-diag.sha256"):
                line = md[side].decode("utf-8").strip().split("\n")[0].split()
                need(len(line) == 2 and len(line[0]) == 64, f"--pack: bad {side} sidecar")
                vj[side] = line[0]
            gz = tar_bytes_deterministic(members)
            if len(gz) >= SIZE_BOUND:
                fail(f"--pack: {r}/{s}: archive {len(gz)} bytes exceeds the {SIZE_BOUND} "
                     "tier-3 bound (CLAUDE.md R34-24): do NOT commit it")
            (RESULTS / ARCHIVE_OF(r, s)).write_bytes(gz)
            total += len(gz)
            manifest["scenarios"][r][s] = {
                "job": JOB_OF[s], "archive": ARCHIVE_OF(r, s), "archive_bytes": len(gz),
                "archive_sha256": sha(gz), "member_count": len(members),
                "host": md["host.txt"].decode("utf-8").strip(),
                "host_cpu": hf.get("cpu", "not-recorded"),
                "host_kernel": hf.get("kernel", "not-recorded"),
                "thp": md["thp.txt"].decode("utf-8").strip(),
                "vj_clean_sha256": vj["vj-clean.sha256"],
                "vj_diag_sha256": vj["vj-diag.sha256"],
                "source_identity": ident,
                "members": {n: {"bytes": len(b), "sha256": sha(b)} for n, b in members}}
    (RESULTS / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print("p615 digest --pack: wrote %d archives (total %d bytes, largest %d) + "
          "manifest.json in %s" % (
              len(RUN_ORDER) * len(SCENS), total,
              max(manifest["scenarios"][r][s]["archive_bytes"]
                  for r in RUN_ORDER for s in SCENS), rel(RESULTS)))
def run_mode():
    m, blobs = verify_results()
    csvrows, sec = compute(m, blobs, "archived slot archives in %s (sha256 verified "
                                     "against manifest.json)" % rel(RESULTS))
    print(render_all(sec), end="")
    CSV_OUT.write_bytes(csv_text(csvrows).encode("utf-8"))
    print("wrote %s (report not written by this mode; paste the GENERATED blocks "
          "above into %s manually)" % (rel(CSV_OUT), rel(REPORT)))
def verify_summary_csv(csvrows, path=CSV_OUT):
    need(path.read_bytes() == csv_text(csvrows).encode("utf-8"),
         "on-disk CSV does not match regenerated digest")
def verify_text_files(paths=None):
    if paths is None:
        paths = [REPORT, CSV_OUT, HERE / "README.md", RESULTS / "README.md", RESULTS / "manifest.json"]
        paths += [p for p in sorted(RESULTS.iterdir()) if p.is_file() and not p.name.endswith(".tar.gz")]
    HYGIENE.require_no_cr(paths, fail)
def check_mode():
    m, blobs = verify_results()
    csvrows, sec = compute(m, blobs, "archived slot archives in %s (sha256 verified "
                                     "against manifest.json)" % rel(RESULTS))
    if not REPORT.exists():
        fail(f"--check: {rel(REPORT)} missing; run the default mode first")
    if not CSV_OUT.exists():
        fail(f"--check: {rel(CSV_OUT)} missing; run the default mode first")
    ok, bad = sections_match(REPORT.read_text(encoding="utf-8"), sec)
    need(ok, f"report GENERATED sections invalid: {bad}")
    verify_summary_csv(csvrows)
    verify_text_files()
    total = sum(m["scenarios"][r][s]["archive_bytes"] for r in RUN_ORDER for s in SCENS)
    print("archives verified against manifest (archive + member sha256s); archived "
          "reducer.txt byte-matches the frozen reduce and reconciles line by line in "
          "%d/%d jobs" % (len(RUN_ORDER) * len(SCENS), len(RUN_ORDER) * len(SCENS)))
    print("report GENERATED sections byte-match regenerated content: MATCH")
    print("summary CSV byte-match: MATCH; total archive bytes %d (each archive < %d, "
          "tiers 1/2 of the R34-24 size policy)" % (total, SIZE_BOUND))
    print("GENERATED sections:", ", ".join(BLOCK_ORDER))
def synth_members(td, run, scen):
    root = td / f"{run}-{scen}"
    mult_ns = dict(TOOLS.FIXTURE_CASES["pass"][1]) if scen == PRIMARY else {}
    TOOLS._write_fixtures(str(root), scen, mult_ns, {})
    (root / "host.txt").write_text("host=synthetic-host; cpu=synthetic-cpu; "
                                   "kernel=synthetic-kernel\n", encoding="utf-8", newline="\n")
    TOOLS.collect(scen, str(root))
    rows = TOOLS.load_jsonl(str(root / "diag.jsonl"))
    for r in rows:
        r["faults"] = 1000 + 10 * ARMS.index(r["slot_arm"]) + r["rep"]
    (root / "diag.jsonl").write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows),
        encoding="utf-8", newline="\n")
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        TOOLS.reduce(str(root / "clean.jsonl"), str(root / "diag.jsonl"), scen,
                     str(root / "host.txt"))
    return [(n, (root / n).read_bytes()) for n in
            ("clean.jsonl", "diag.jsonl", "clean_order.txt", "diag_order.txt", "host.txt",
             "order.txt")] + [
        ("reducer.txt", buf.getvalue().encode("utf-8")),
        ("source_identity.txt", f"slot_commit={SLOT_COMMIT}\ntree={SLOT_TREE}\n"
                                f"cargo_lock_sha256={CARGO_LOCK_SHA256}\n".encode("utf-8")),
        ("commands.txt", b"synthetic\n"), ("commands_manifest.txt", b"synthetic\n"),
        ("selftest.txt", b"PASS synthetic\n"), ("thp.txt", b"always [madvise] never\n"),
        ("vj-clean.sha256", b"1" * 64 + b"  vj-clean\n"),
        ("vj-diag.sha256", b"2" * 64 + b"  vj-diag\n"), ("manifest.json", b"{}\n")]
def selftest_mode():
    with tempfile.TemporaryDirectory(prefix="p615-digest-selftest-") as td:
        tdpath = pathlib.Path(td)
        m = {"slot": SLOT, "slot_commit": SLOT_COMMIT, "slot_tree": SLOT_TREE,
             "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE,
             "cargo_lock_sha256": CARGO_LOCK_SHA256, "runner": RUNNER,
             "arms": list(ARMS), "clean_repeats": CLEAN_REPS, "diag_repeats": DIAG_REPS,
             "runs": {r: dict(RUNS[r]) for r in RUN_ORDER}, "scenarios": {}}
        blobs, orig_members, meta0 = {}, {}, None
        for r in RUN_ORDER:
            m["scenarios"][r] = {}
            for s in SCENS:
                members = synth_members(tdpath, r, s)
                md = dict(members)
                ablob = tar_bytes_deterministic(members)
                hf = kv_text(md["host.txt"], "host", ("host",))
                meta = {"job": JOB_OF[s], "archive": ARCHIVE_OF(r, s),
                        "archive_bytes": len(ablob), "archive_sha256": sha(ablob),
                        "member_count": len(members),
                        "host": md["host.txt"].decode("utf-8").strip(),
                        "host_cpu": hf.get("cpu", "not-recorded"),
                        "host_kernel": hf.get("kernel", "not-recorded"),
                        "thp": md["thp.txt"].decode("utf-8").strip(),
                        "vj_clean_sha256": "1" * 64, "vj_diag_sha256": "2" * 64,
                        "source_identity": {"slot_commit": SLOT_COMMIT, "tree": SLOT_TREE,
                                            "cargo_lock_sha256": CARGO_LOCK_SHA256},
                        "members": {n: {"bytes": len(b), "sha256": sha(b)} for n, b in members}}
                m["scenarios"][r][s] = meta
                ap = tdpath / ARCHIVE_OF(r, s)
                ap.write_bytes(ablob)
                blobs[(r, s)] = verify_archive(ap, meta, f"{r}/{s}")
                if r == "run1" and s == PRIMARY:
                    orig_members, meta0 = members, meta
        csvrows, sec = compute(m, blobs, "SYNTHETIC fixture (temp dir; fixture, not data)")
        text = render_all(sec)
        need("fixture, not data" in text and len(csvrows) == 84, "selftest row count")
        need(sections_match(text, sec)[0], "selftest sections roundtrip")
        need("large_dense: control anchor PASS in 3/3 runs" in text, "selftest read")
        bad = text.replace("control anchor PASS in 3/3 runs", "control anchor PASS in 1/3 runs", 1)
        need(bad != text and not sections_match(bad, sec)[0], "selftest block mutation")
        extra_text = text + "\n" + mbegin("stale") + "\nold\n" + mend("stale") + "\n"
        need(not sections_match(extra_text, sec)[0], "selftest extra GENERATED block")
        stale_csv = tdpath / "stale.csv"
        stale_csv.write_bytes(csv_text(csvrows).encode("utf-8") + b"stale\n")
        try: verify_summary_csv(csvrows, stale_csv)
        except (Fail, ValueError): pass
        else: fail("selftest: stale CSV accepted")
        cr_file = tdpath / "cr.md"
        cr_file.write_bytes(b"x\r\n")
        try: verify_text_files([cr_file])
        except (Fail, ValueError): pass
        else: fail("selftest: CR byte accepted")

        def mk(members2):
            ab = tar_bytes_deterministic(sorted(members2))
            mt = json.loads(json.dumps(meta0))
            mt["archive_bytes"], mt["archive_sha256"] = len(ab), sha(ab)
            mt["member_count"] = len(members2)
            mt["members"] = {n: {"bytes": len(b), "sha256": sha(b)} for n, b in members2}
            return ab, mt

        def neg(ablob2, meta2, what):
            p = tdpath / "bad.tar.gz"
            p.write_bytes(ablob2)
            try:
                verify_archive(p, meta2, "neg")
            except (ValueError, Fail, tarfile.TarError, OSError, KeyError):
                return
            fail("archive negative accepted: " + what)

        ab, mt = mk([(n, b.replace(b"p615_a", b"p615_aX", 1) if n == "diag.jsonl" else b) for n, b in orig_members])
        mt["members"]["diag.jsonl"] = meta0["members"]["diag.jsonl"]
        neg(ab, mt, "tampered member bytes")
        ab, mt = mk([(n, b) for n, b in orig_members if n != "reducer.txt"])
        neg(ab, mt, "missing member")
        ab, mt = mk(orig_members + [("extra.txt", b"extra\n")])
        mt["members"].pop("extra.txt"); mt["member_count"] -= 1
        neg(ab, mt, "extra member")
        ab0 = (tdpath / ARCHIVE_OF("run1", PRIMARY)).read_bytes()
        neg(ab0[:-4] + b"AAAA", json.loads(json.dumps(meta0)), "corrupt archive bytes")
        mt = json.loads(json.dumps(meta0)); mt["archive_sha256"] = "0" * 64
        neg(ab0, mt, "manifest sha mismatch")
        ab, mt = mk([(n, (f"slot_commit={'0' * 64}\ntree={SLOT_TREE}\n"
                          f"cargo_lock_sha256={CARGO_LOCK_SHA256}\n").encode("utf-8")
                     if n == "source_identity.txt" else b) for n, b in orig_members])
        neg(ab, mt, "source_identity mismatch vs frozen identity")
        ab, mt = mk([(n, b + b"\r\n" if n == "clean.jsonl" else b) for n, b in orig_members])
        neg(ab, mt, "CR byte in archive member")
        big = tdpath / "big.tar.gz"; big.write_bytes(b"\0" * SIZE_BOUND)
        mt = json.loads(json.dumps(meta0))
        mt["archive_bytes"], mt["archive_sha256"] = SIZE_BOUND, sha(b"\0" * SIZE_BOUND)
        try:
            verify_archive(big, mt, "size")
            fail("archive size bound negative accepted")
        except (ValueError, Fail):
            pass
        ab, mt = mk([(n, b.replace(b'"faults":', b'"faultsX":', 1) if n == "reducer.txt" else b)
                     for n, b in orig_members])
        p = tdpath / "badred.tar.gz"; p.write_bytes(ab)
        try:
            analyze_job(verify_archive(p, mt, "red"), "run1", PRIMARY, mt)
            fail("mutated reducer.txt accepted")
        except (ValueError, Fail):
            pass
        need(b"\r" not in text.encode("utf-8"), "CR byte in rendered report")
        need(b"\r" not in csv_text(csvrows).encode("utf-8"), "CR byte in rendered CSV")
        print("PASS synthetic fixture through the production verify/reconcile/compute/render path "
              "(fixture, not data; temp dir only — the real results/ directory was never touched)")
        print("PASS archive negatives fail closed: tampered member, missing member, extra member, "
              "corrupt bytes, manifest sha mismatch, identity mismatch, CR byte, size bound, mutated reducer")
    need(TOOLS.WIN_UPPER_MAX == 0.90 and TOOLS.GUARD_UPPER_MAX == 1.10
         and TOOLS.PARITY_UPPER_MAX == 1.10 and TOOLS.MEM_RATIO_MAX == 1.10
         and TOOLS.MEM_DELTA_MAX_BYTES == 64 * MIB and TOOLS.CONTROL_WINDOW == (0.98, 1.02)
         and TOOLS.P607_U256K_PARITY_UPPER == 1.1209, "frozen thresholds drifted")
    need(RULES.control_ok(0.98, 1.02) and not RULES.control_ok(0.9799, 1.02)
         and not RULES.control_ok(0.98, 1.0201), "control boundary reachability")
    need(RULES.parity_pass(1.10) and not RULES.parity_pass(1.1001), "parity boundary")
    need(not RULES.memory_breach(704 * MIB, 640 * MIB)[0]
         and RULES.memory_breach(704 * MIB + 1, 640 * MIB)[0]
         and not RULES.memory_breach(1065 * MIB, 1000 * MIB)[0], "dual-rule boundary")
    need(not (180 * MIB / (200 * MIB) <= 0.90 and (180 * MIB - 200 * MIB) <= -32 * MIB)
         and (168 * MIB / (200 * MIB) <= 0.90 and (168 * MIB - 200 * MIB) <= -32 * MIB),
         "reverse-rule boundary")
    LT, M = TOOLS._letter, 100 * MIB
    need(LT("p615_a", 0.85, 0.85, 0.85, -40 * M, 1.05, M, M, True).startswith("A"), "letter A")
    need(LT("p615_a", 0.85, 0.85, 1.30, 30 * M, 1.05, 170 * M, M, True).startswith("B"), "letter B")
    ind = LT("p615_a", 0.95, 0.899, 1.0, 0, 1.05, M, M, True)
    need(ind.startswith("C \u2014 ") and "INDICATIVE" in ind, "indicative reachability")
    need(LT("p615_a", 0.95, 0.95, 0.84, -32 * MIB, 1.05, 84 * MIB, M, True).startswith("A"),
         "memory reverse-rule letter A")
    need(LT("p615_a", 0.85, 0.85, 0.85, -40 * M, 1.05, M, M, False).startswith("UNKNOWN"),
         "letter UNKNOWN reachability")
    print("PASS frozen threshold reachability (both sides) and A/B/C/indicative/UNKNOWN letter "
          "mapping (frozen p615_slot_tools._letter, reused by import)")
    print("P615 results digest selftest: PASS")
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack", action="store_true")
    p.add_argument("--src", dest="src_dir")
    p.add_argument("--check", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    try:
        if a.selftest:
            selftest_mode()
        elif a.pack:
            cmd_pack(a.src_dir or fail("--pack requires --src DIR"))
        elif a.check:
            check_mode()
        else:
            run_mode()
    except (Fail, ValueError, OSError, KeyError, TypeError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
