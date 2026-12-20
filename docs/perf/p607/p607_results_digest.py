#!/usr/bin/env python3
"""P607 coverage-cache-combinations results digest (P606 slot-1 digest
discipline, task #363).

Stdlib only (`python -B -I -X utf8`); no cargo; never executes a judge or
any artifact binary. Reads ONLY the archived slot evidence committed under
docs/perf/p607/results/ (one deterministic tar.gz per job/scenario +
manifest.json): archives are verified against their manifest (archive
bytes + sha256, exact member set, per-member bytes + sha256) BEFORE any
number is computed; any mismatch fails closed. Validators, statistics and
the reducer are REUSED from the FROZEN p607_slot_tools (which reuses the
P601 machinery and the frozen p606_digest_rules by import) — there is
exactly ONE validate/stats/decision implementation; nothing here copies a
formula. The archived reducer.txt of each job is compared BYTE FOR BYTE
against a fresh run of the same frozen reducer on the archived
clean/diag/host members; any difference fails closed.

Modes:
  (default)   verify docs/perf/p607/results/, print the GENERATED sections
              `<!-- GENERATED:P607-RES:<section> BEGIN/END -->` and write
              ONLY the summary CSV
              docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS_summary.csv
  --check     archives vs manifest, then every GENERATED block embedded in
              docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md
              byte-matches this digest's regeneration and the summary CSV
              byte-matches; no files written
  --pack SRC  build results/p607-<scenario>.tar.gz + manifest.json from an
              unpacked CI artifact directory SRC (deterministic tar.gz:
              sorted names, uid/gid 0, mtime 0, gzip mtime 0; ALL artifact
              files EXCEPT executables — none exist in the artifact: the
              judge binaries are NOT part of it, their sha256 travels in
              the vj-*.sha256 sidecars). Raw-log size policy (CLAUDE.md
              R34-24): the assembled archive must stay under the 2 MiB
              tier-3 bound; a larger archive FAILS the pack (tier 3: hash
              manifest + excerpts, not in git)
  --selftest  synthetic fixture through the SAME production
              verify_archive -> compute -> render path, archive negatives
              (tampered member / missing member / extra member / corrupt
              bytes / manifest sha mismatch / identity mismatch), frozen
              threshold reachability. Writes ONLY inside a temp dir; the
              real results/ directory is NEVER touched (P606 lesson). The
              pass/fail/void §8(e) verdict controls live in the frozen
              p607_slot_tools selftest and are not duplicated here.

Measurement-only: nothing changes any runtime default; `perf(runtime)` is
not used by this task.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import pathlib
import re
import statistics
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.path[:0] = [str(HERE.parent / "p426"), str(HERE.parent / "p427"),
                str(HERE.parent / "p600"), str(HERE.parent / "p601")]
import p607_slot_tools as tools  # noqa: E402 (patches the P601 machinery on import)
import p607_digest_rules as rules  # noqa: E402
from p601_slot_tools import need, Fail  # noqa: E402

PERF = HERE.parent
ROOT = HERE.parents[2]
RESULTS = HERE / "results"
SCEN_ORDER = ("large_dense", "large", "wild", "phase")
CANONICAL = ("clean.jsonl", "diag.jsonl", "host.txt", "reducer.txt",
             "source_identity.txt", "commands.txt", "selftest.txt")
SECTION_ORDER = ("identity", "oracles", "time", "verdicts", "memory",
                 "decision", "session_rule", "reducer")
MARK = "<!-- GENERATED:P607-RES:%s %s -->"
REPORT = PERF / "P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md"
CSV_OUT = PERF / "P607_COVERAGE_CACHE_COMBINATIONS_RESULTS_summary.csv"
CSV_HEADER = ("scenario", "arm", "host_cpu", "run_id", "slot_commit",
              "base_median_ns", "arm_median_ns", "ratio_vs_sefer",
              "interval_lo", "interval_hi", "verdict_vs_sefer",
              "parity_ci_hi_vs_mi", "parity_verdict",
              "memory_ratio_vs_mi", "memory_delta_bytes", "memory_verdict",
              "control_status")
SLOT = "p607"
MIB = 1024 * 1024

# --- frozen run identity (read-only, from the CI run and the carrier) -------
RUN_ID = "50549403130"
SLOT_COMMIT = "58599e6df82e01fc2c809a0ca4cc8d51885b10b7"
SLOT_TREE = "0cb2b6e25009209e0ff5f57e4a4e8fb35871da4a"
SOURCE_COMMIT = "25198ddd5576f383d98e4023433e71b92a4a28cb"   # PR #614 merge
SOURCE_TREE = "45f7aeeb818f4a27adde7080880b3fde95e1456c"
CARRIER = "p724-p607-slot-run1-20261219"
ARCHIVE_TAG = "archive/p724-p607-slot-run1-20261219"
RUNNER = "ubuntu-latest"
CARGO_LOCK_SHA256 = ("d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872"
                     "fd8511ea673f4")
JOB_OF = {"large_dense": "p607-slot-large_dense", "large": "p607-slot-large",
          "wild": "p607-slot-wild", "phase": "p607-slot-phase"}
SIZE_BOUND = 2 * MIB   # CLAUDE.md R34-24 tier-3 bound


def mbegin(s):
    return MARK % (s, "BEGIN")


def mend(s):
    return MARK % (s, "END")


def fail(s):
    raise ValueError(s)


def sha(b):
    return hashlib.sha256(b).hexdigest()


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


def kv_text(blob, tag, required):
    out = {}
    for chunk in blob.decode("utf-8").replace(";", "\n").split("\n"):
        chunk = chunk.strip()
        if chunk:
            if "=" not in chunk:
                fail(f"{tag}: malformed key=value fragment {chunk!r}")
            else:
                k, v = chunk.split("=", 1)
                out[k.strip()] = v.strip()
    for k in required:
        if k not in out or not out[k]:
            fail(f"{tag}: missing {k}")
    return out


def check_member_name(name, scenario):
    if name.startswith(("/", "\\")) or "\\" in name or \
            any(p in ("", "..", ".") for p in name.split("/")):
        fail(f"{scenario}: unsafe member path {name!r}")


def verify_archive(archive_path, meta, scenario):
    """Archive + member sha256 verification BEFORE any number (fail-closed)."""
    blob = archive_path.read_bytes()
    if len(blob) >= SIZE_BOUND:
        fail(f"{scenario}: archive exceeds the {SIZE_BOUND} tier-3 bound "
             "(CLAUDE.md R34-24: not in git)")
    if len(blob) != meta.get("archive_bytes") or sha(blob) != meta.get("archive_sha256"):
        fail(f"{scenario}: archive bytes/sha256 mismatch vs manifest")
    got = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        info = tf.getmembers()
        need(all(x.isfile() and not x.issym() and not x.islnk() for x in info),
             f"{scenario}: non-regular archive member")
        names = [x.name for x in info]
        for n in names:
            check_member_name(n, scenario)
        need(len(names) == len(set(names)) == meta.get("member_count")
             and set(names) == set(meta.get("members", {})),
             f"{scenario}: exact member list mismatch vs manifest")
        for i in info:
            b = tf.extractfile(i).read()
            desc = meta["members"][i.name]
            if len(b) != i.size or len(b) != desc.get("bytes") or sha(b) != desc.get("sha256"):
                fail(f"{scenario}:{i.name}: member integrity mismatch vs manifest")
            if b"\r" in b:
                fail(f"{scenario}:{i.name}: CR byte in archive member")
            got[i.name] = b
    for name in CANONICAL:
        if name not in got:
            fail(f"{scenario}: archive missing {name}")
    if "PASS" not in got["selftest.txt"].decode("utf-8"):
        fail(f"{scenario}: archived selftest.txt does not report PASS")
    ident = kv_text(got["source_identity.txt"], f"{scenario}:source_identity",
                    ("slot_commit", "tree", "cargo_lock_sha256"))
    need(ident["slot_commit"] == SLOT_COMMIT and ident["tree"] == SLOT_TREE
         and ident["cargo_lock_sha256"] == CARGO_LOCK_SHA256,
         f"{scenario}: source_identity does not match the frozen run identity")
    for side in ("vj-clean.sha256", "vj-diag.sha256"):
        if side in got:
            line = got[side].decode("utf-8").strip().split("\n")[0].split()
            need(len(line) == 2 and len(line[0]) == 64
                 and line[1].endswith(side.removesuffix(".sha256")),
                 f"{scenario}:{side}: unexpected binary-sha sidecar shape")
    return got


def verify_results(results=RESULTS):
    manifest_path = results / "manifest.json"
    if not manifest_path.exists():
        fail(f"no archived P607 results yet: expected {relpath(manifest_path)} "
             f"and the per-scenario archives in {relpath(results)}; the slot has "
             "not run (--selftest works on synthetic fixtures)")
    m = strict_json_loads(manifest_path.read_text(encoding="utf-8"), "manifest.json")
    need(m.get("slot") == SLOT, "manifest slot must be p607")
    need(m.get("run_id") == RUN_ID and m.get("slot_commit") == SLOT_COMMIT
         and m.get("slot_tree") == SLOT_TREE and m.get("source_commit") == SOURCE_COMMIT
         and m.get("source_tree") == SOURCE_TREE and m.get("carrier") == CARRIER
         and m.get("archive_tag") == ARCHIVE_TAG and m.get("runner") == RUNNER,
         "manifest identity differs from the frozen run identity")
    need(set(m.get("scenarios", {})) == set(SCEN_ORDER), "manifest scenario set differs")
    need(m.get("clean_repeats") == tools.CLEAN_REPS and m.get("diag_repeats") == tools.DIAG_REPS,
         "manifest repeat counts differ")
    need(tuple(m.get("arms", ())) == rules.ARMS, "manifest arms differ from the P607 arm list")
    blobs = {}
    for s in SCEN_ORDER:
        path = results / f"p607-{s}.tar.gz"
        if not path.exists():
            fail(f"{s}: archive missing: {relpath(path)}")
        blobs[s] = verify_archive(path, m["scenarios"][s], s)
    return m, blobs


# ---------------------------------------------------------------------------
# Frozen reducer reproduction (byte-for-byte vs the archived transcript)
# ---------------------------------------------------------------------------

def reproduce_reducer(got, scenario):
    """Run the FROZEN tools.reduce on the archived clean/diag/host members
    (temp files only) and require it to reproduce the archived reducer.txt
    BYTE FOR BYTE. Returns (transcript, matched)."""
    reducer = got["reducer.txt"].decode("utf-8")
    with tempfile.TemporaryDirectory(prefix="p607-digest-reduce-") as td:
        clean = pathlib.Path(td, "clean.jsonl")
        diag = pathlib.Path(td, "diag.jsonl")
        host = pathlib.Path(td, "host.txt")
        clean.write_bytes(got["clean.jsonl"])
        diag.write_bytes(got["diag.jsonl"])
        host.write_bytes(got["host.txt"])
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            tools.reduce(str(clean), str(diag), scenario, str(host))
        transcript = buf.getvalue()
    need(transcript.endswith("\n") and "RESULT UNDER FLAG" in transcript,
         f"{scenario}: reproduced reducer transcript incomplete")
    return transcript, transcript == reducer


# ---------------------------------------------------------------------------
# Compute + render (one path for archives and the selftest fixture)
# ---------------------------------------------------------------------------

def compute(m, blobs, source_note):
    csvrows = []
    sec = {}
    ident_lines = [
        f"- Data source: {source_note}",
        f"- CI run {RUN_ID} (manual dispatch, runner {RUNNER}); slot commit "
        f"{SLOT_COMMIT} (carrier {CARRIER}, archive tag {ARCHIVE_TAG}, branch "
        "deleted); the binaries are NOT committed — their sha256 travels in each "
        "job's vj-clean.sha256 / vj-diag.sha256 sidecars",
        f"- TWO trees, named separately: source commit {SOURCE_COMMIT} (origin/main, "
        f"PR #614 merge) with ITS tree {SOURCE_TREE}, and the slot-commit tree "
        f"{SLOT_TREE} (the carrier = source + .github/workflows/g1-leafpool-paired.yml "
        "only); they are DISTINCT trees and are recorded as distinct",
        "- Arm list (design §7, WITH the P601-machinery sefer_control anchor): "
        + ", ".join(rules.ARMS),
        f"- clean n={tools.CLEAN_REPS}, diag n={tools.DIAG_REPS} per scenario/job; "
        "paired 95% t intervals on same-repetition log ratios (P601 machinery, one "
        "implementation); diagnostic wall time NEVER used.",
        "- Frozen rules (p607_digest_rules.py reusing p606_digest_rules.py, "
        "preregistered before data): parity upper <= 1.10; dense-win upper <= 0.95; "
        "guard upper <= 1.00 else 'price, remains flag'; control window [0.98, 1.02] "
        "else UNKNOWN (then §8(a): up to two re-dispatches, then the memory rule "
        "decides); memory breach = ratio > 1.10 AND delta > 64 MiB (both parts).",
    ]
    orc_b = ["### Oracles per job (GENERATED; grid/config-readback/path-activation "
             "and the control anchor; diagnostic records never timing evidence)", ""]
    time_b = ["### Paired time ratios vs sefer (geomean ratio; interval = two-sided "
              "95% t on paired log ratios, n=20, df=19)", "",
              "| Scenario | Arm | Arm median ns | Sefer median ns | Geomean ratio | "
              "Interval 95% | Verdict |", "|---|---|---:|---:|---:|---|---|"]
    verd_b = ["### Preregistered verdicts (frozen rules)", "",
              "| Scenario | Arm | Verdict |", "|---|---|---|"]
    mem_b = ["### Clean median peak RSS and the memory dual rule (breach iff "
             "ratio > 1.10 AND delta > 64 MiB; bytes exact, MiB display only)", "",
             "| Scenario | Arm | Median bytes | Ratio vs mi | Delta bytes | Delta MiB "
             "| Breach |", "|---|---|---:|---:|---:|---:|---|"]
    dec_b = ["### Decision table (design §8(d) outcomes; large_dense time part; "
             "the 'no effect' outcome is decided mechanically against the re-run "
             "p606_u256k parity interval of the SAME job)", "",
             "| Scenario | Arm | Parity upper | Win upper | Memory breach | Decision |",
             "|---|---|---:|---:|---|---|"]
    sess_b = ["### Owner session rule on large_dense (GENERATED; time parity upper "
              "<= 1.10 vs mi AND memory not breached vs mi) — this is EXACTLY the "
              "preregistered §8(c) winner rule of the design; NOTHING wider than "
              "the design is applied, so no 'not preregistered' extension exists "
              "in this report", "",
              "| Scenario | Arm | Parity upper vs mi | <= 1.10 | Memory ratio vs mi "
              "| Memory delta MiB | Memory breach | Winner (parity AND no breach) |",
              "|---|---|---:|---|---:|---:|---|---|"]
    red_b = ["### Frozen-reducer reproduction check (GENERATED; the archived "
             "reducer.txt of each job vs a fresh run of the SAME frozen "
             "p607_slot_tools.reduce on the archived clean/diag/host members)", ""]
    control_pass = 0
    order = SCEN_ORDER if set(blobs) == set(SCEN_ORDER) else tuple(sorted(blobs))
    for s in order:
        got = blobs[s]
        host = got["host.txt"].decode("utf-8").strip()
        try:
            cpu = kv_text(got["host.txt"], f"{s}:host.txt", ("host",)).get("cpu",
                                                                          "not-recorded")
        except (ValueError, Fail):
            cpu = "not-recorded"   # synthetic fixture host line has no cpu key
        meta = m["scenarios"][s]
        ident_lines.append(
            f"- {s} (job {JOB_OF[s]}): archive p607-{s}.tar.gz {meta['archive_bytes']} "
            f"bytes, sha256-verified, {meta['member_count']} members (per-run files "
            "included verbatim — the archive is under the 2 MiB tier-3 bound, so "
            "CLAUDE.md R34-24 tiers 1/2 apply, not tier 3); host: " + host)
        ident_lines.append(f"- {s} binary sha256 (from vj-*.sha256, binaries NOT in "
                           f"git): clean {meta['vj_clean_sha256']}, diag "
                           f"{meta['vj_diag_sha256']}")
        clean = tools.check_series(parse_jsonl(got["clean.jsonl"], f"{s}:clean"),
                                   s, tools.CLEAN_REPS, True, host)
        diag = tools.check_series(parse_jsonl(got["diag.jsonl"], f"{s}:diag"),
                                  s, tools.DIAG_REPS, False, host)
        for rep in range(1, tools.DIAG_REPS + 1):
            for arm in rules.ARMS:
                keys = ("seed", "scale", "ops", "checksum")
                need(tuple(clean[rep, arm][k] for k in keys)
                     == tuple(diag[rep, arm][k] for k in keys),
                     f"{s} rep{rep} {arm}: clean/diag workload identity mismatch")
        transcript, matched = reproduce_reducer(got, s)
        need(matched, f"{s}: fresh frozen-reducer run does NOT byte-match the "
                      "archived reducer.txt")
        red_b.append(f"- {s}: archived reducer.txt "
                     f"({meta['members']['reducer.txt']['bytes']} bytes) byte-match "
                     "vs frozen reduce on the archive: MATCH")
        ctl_line = next(l for l in transcript.splitlines() if l.startswith("control CI="))
        act_line = next(l for l in transcript.splitlines()
                        if l.startswith("activation oracles: "))
        ret_line = next(l for l in transcript.splitlines()
                        if l.startswith("mechanism[cache retention]: "))
        ctl_m = re.match(r"control CI=\[([0-9.]+),([0-9.]+)\] in \[0.98,1.02\]: (\w+)",
                         ctl_line)
        need(ctl_m is not None, f"{s}: control line unparsable in reducer transcript")
        ctl_lo, ctl_hi, ctl_word = float(ctl_m.group(1)), float(ctl_m.group(2)), ctl_m.group(3)
        trusted = rules.control_ok(ctl_lo, ctl_hi)
        need(ctl_word == ("PASS" if trusted else "timing"),
             f"{s}: control verdict word inconsistent with the frozen window")
        # headline arithmetic asserts (CLAUDE.md derived-tables rule, point 6)
        need(trusted == (ctl_lo >= 0.98 and ctl_hi <= 1.02), f"{s}: control assert")
        control_pass += 1 if trusted else 0
        orc_b.append(f"- {s}: record grid validated fail-closed by the frozen "
                     f"validator: clean {tools.CLEAN_REPS}x{len(rules.ARMS)} = "
                     f"{tools.CLEAN_REPS * len(rules.ARMS)} records, diag "
                     f"{tools.DIAG_REPS}x{len(rules.ARMS)} = "
                     f"{tools.DIAG_REPS * len(rules.ARMS)} records; "
                     f"{tools.DIAG_REPS}x{len(rules.ARMS)} = "
                     f"{tools.DIAG_REPS * len(rules.ARMS)} clean/diag workload-identity "
                     "pairs matched (seed, scale, ops, checksum)")
        orc_b.append(f"- {s}: control anchor (sefer_control/sefer): {ctl_line}")
        orc_b.append(f"- {s}: config readback / path-activation (frozen reducer line; "
                     "u256k-derived arms are verified judge-internally — the frozen "
                     "enabled.rs emission list gives them NO external thp_config, "
                     f"validated fail-closed): {act_line}")
        orc_b.append(f"- {s}: cache-retention oracle (diagnostic records): {ret_line}")
        times = {a: [clean[r, a]["ns_per_op"] for r in range(1, tools.CLEAN_REPS + 1)]
                 for a in rules.ARMS}
        meds = {a: statistics.median(times[a]) for a in rules.ARMS}
        mem_med = {a: statistics.median([clean[r, a]["peak_rss"]
                                         for r in range(1, tools.CLEAN_REPS + 1)])
                   for a in rules.ARMS}
        rerun = tools.stats(times[rules.RERUN_ARM], times[rules.REFERENCE_ARM],
                            f"{s}:{rules.RERUN_ARM}/mi")
        status = "PASS" if trusted else "UNKNOWN"
        n_dec = 0
        for arm in rules.ARMS:
            if arm == rules.BASE_ARM:
                ratio, lo, hi, verdict = 1.0, 1.0, 1.0, "baseline"
            elif arm == rules.CONTROL_ARM:
                cst = tools.stats(times[arm], times[rules.BASE_ARM], f"{s}:control")
                need(f"control CI=[{cst['ci_lo']:.6f},{cst['ci_hi']:.6f}]"
                     f" in [0.98,1.02]: {'PASS' if trusted else 'timing UNKNOWN'}"
                     == ctl_line,
                     f"{s}: control CI recomputation mismatch")
                ratio, lo, hi = cst["geomean"], cst["ci_lo"], cst["ci_hi"]
                verdict = status
            else:
                st = tools.stats(times[arm], times[rules.BASE_ARM], f"{s}:{arm}/sefer")
                need(st["ci_lo"] <= st["geomean"] <= st["ci_hi"],
                     f"{s}:{arm}: interval must contain the geomean")
                ratio, lo, hi = st["geomean"], st["ci_lo"], st["ci_hi"]
                if s == "large_dense":
                    verdict = ("UNKNOWN" if not trusted else
                               ("win >=5%" if rules.dense_win_pass(hi) else "no >=5% win"))
                else:
                    verdict = rules.guard_verdict(hi, trusted)
            mem_ratio = mem_med[arm] / mem_med[rules.REFERENCE_ARM]
            mem_delta = mem_med[arm] - mem_med[rules.REFERENCE_ARM]
            breach = rules.memory_breach(mem_med[arm], mem_med[rules.REFERENCE_ARM])[0]
            need(breach == (mem_ratio > rules.MEM_RATIO_MAX
                            and mem_delta > rules.MEM_DELTA_MAX_BYTES),
                 f"{s}:{arm}: memory dual-rule assert")
            verdict_m = "breach" if breach else "no breach"
            parity_hi, parity_v, decision = "", "", ""
            if s == "large_dense" and arm in rules.TREATMENT_ARMS:
                pst = tools.stats(times[arm], times[rules.REFERENCE_ARM], f"{s}:{arm}/mi")
                parity_hi = pst["ci_hi"]
                parity_v = ("PASS" if trusted and rules.parity_pass(pst["ci_hi"])
                            else ("UNKNOWN" if not trusted else "NO"))
                win_hi = hi
                decision = rules.time_decision(arm, parity_hi, win_hi, breach, trusted,
                                               rerun["ci_lo"], rerun["ci_hi"])
                # semantic re-derivation assert of the frozen decision string
                if trusted:
                    if rules.parity_pass(parity_hi) and not breach:
                        need("OUTCOME 1" in decision, f"{s}:{arm}: decision assert")
                    elif rules.parity_pass(parity_hi) and breach:
                        need("OUTCOME 2" in decision, f"{s}:{arm}: decision assert")
                    elif rules.dense_win_pass(win_hi):
                        need("OUTCOME 3" in decision, f"{s}:{arm}: decision assert")
                    else:
                        need("knob moved time" in decision or "OUTCOME 4" in decision,
                             f"{s}:{arm}: decision assert")
                    n_dec += 1
                winner = "YES" if (parity_v == "PASS" and not breach) else "no"
                sess_b.append(f"| {s} | {arm} | {parity_hi} | {parity_v} "
                              f"| {mem_ratio:.6f} | {mem_delta / rules.MIB:.6f} "
                              f"| {breach} | {winner} |")
            else:
                winner = ""
                if s == "large_dense":
                    sess_b.append(f"| {s} | {arm} | n/a | n/a | {mem_ratio:.6f} "
                                  f"| {mem_delta / rules.MIB:.6f} | {breach} | "
                                  "n/a (baseline / control anchor / reference)")
            time_b.append(f"| {s} | {arm} | {meds[arm]:.3f} | {meds[rules.BASE_ARM]:.3f} "
                          f"| ratio = {ratio:.6f} | [{lo:.6f}, {hi:.6f}] | {verdict} |")
            verd_b.append(f"| {s} | {arm} | {verdict} |")
            mem_b.append(f"| {s} | {arm} | {mem_med[arm]} | ratio = {mem_ratio:.6f} "
                         f"| {mem_delta} | {mem_delta / rules.MIB:.6f} | {breach} |")
            dec_b.append(f"| {s} | {arm} | {parity_hi or 'n/a'} | "
                         f"{'n/a' if s != 'large_dense' or arm in (rules.BASE_ARM, rules.CONTROL_ARM, rules.REFERENCE_ARM) else f'{hi:.6f}'} "
                         f"| {breach} | {decision or 'n/a (guard scenario / baseline / reference / control anchor)'} |")
            csvrows.append([s, arm, cpu, RUN_ID, SLOT_COMMIT,
                            f"{meds[rules.BASE_ARM]:.6f}", f"{meds[arm]:.6f}",
                            f"{ratio:.6f}", f"{lo:.6f}", f"{hi:.6f}", verdict,
                            parity_hi, parity_v, f"{mem_ratio:.6f}", mem_delta,
                            verdict_m, status])
        if s == "large_dense":
            need(n_dec == len(rules.TREATMENT_ARMS),
                 f"{s}: expected one decision row per treatment arm "
                 f"({len(rules.TREATMENT_ARMS)}), got {n_dec}")
    ident_lines.append(f"- control anchor: PASS in {control_pass}/{len(SCEN_ORDER)} "
                       "jobs (numerator = jobs whose sefer_control/sefer CI sits "
                       "inside [0.98, 1.02], denominator = all 4 jobs); per §8(a) "
                       "no repeat dispatch was required")
    sec["identity"] = ident_lines
    sec["oracles"] = orc_b
    sec["time"] = time_b
    sec["verdicts"] = verd_b
    sec["memory"] = mem_b
    sec["decision"] = dec_b
    sec["session_rule"] = sess_b
    sec["reducer"] = red_b
    return csvrows, sec


def render_all(sec):
    out = []
    for name in SECTION_ORDER:
        need(sec[name], "empty generated section " + name)
        out += [mbegin(name)] + sec[name] + [mend(name), ""]
    return "\n".join(out)


def csv_text(csvrows):
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for row in csvrows:
        w.writerow(row)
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

def run_mode():
    m, blobs = verify_results()
    csvrows, sec = compute(m, blobs, f"archived slot archives in {relpath(RESULTS)} "
                                     "(sha256 verified vs manifest)")
    print(render_all(sec), end="")
    CSV_OUT.write_bytes(csv_text(csvrows).encode("utf-8"))
    print(f"wrote {relpath(CSV_OUT)} (report not written by this mode; paste the "
          f"GENERATED blocks above into {relpath(REPORT)} manually)")


def check_mode():
    m, blobs = verify_results()
    csvrows, sec = compute(m, blobs, f"archived slot archives in {relpath(RESULTS)} "
                                     "(sha256 verified vs manifest)")
    if not REPORT.exists():
        fail(f"--check: {relpath(REPORT)} does not exist yet; run the default mode "
             "and paste the GENERATED blocks first")
    if not CSV_OUT.exists():
        fail(f"--check: {relpath(CSV_OUT)} does not exist; run the default mode first")
    text = REPORT.read_text(encoding="utf-8")
    ok, bad = sections_match(text, sec)
    need(ok, f"report GENERATED section does not byte-match regenerated content: {bad}")
    need(CSV_OUT.read_bytes() == csv_text(csvrows).encode("utf-8"),
         "on-disk CSV does not match regenerated digest")
    total = sum(m["scenarios"][s]["archive_bytes"] for s in SCEN_ORDER)
    print("archives verified against manifest (archive + member sha256s); "
          f"archived reducer.txt byte-matches the frozen reduce in "
          f"{len(SCEN_ORDER)}/{len(SCEN_ORDER)} jobs")
    print("report GENERATED sections byte-match regenerated content: MATCH")
    print(f"summary CSV byte-match: MATCH; total archive bytes {total} "
          f"(each archive < {SIZE_BOUND}, tiers 1/2 of the R34-24 size policy)")
    print("GENERATED sections:", ", ".join(SECTION_ORDER))


# --- pack -------------------------------------------------------------------

FORBIDDEN_BINARY = ("g1_wild_judge", "vj-clean", "vj-diag")
REQUIRED = CANONICAL + ("commands_manifest.txt", "manifest.json",
                        "vj-clean.sha256", "vj-diag.sha256")


def tar_bytes_deterministic(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, data in sorted(members):
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            ti.mtime = 0
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = ""
            ti.mode = 0o644
            tf.addfile(ti, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0, compresslevel=9) as gz:
        gz.write(buf.getvalue())
    return out.getvalue()


def cmd_pack(src_dir):
    src = pathlib.Path(src_dir)
    if not src.is_dir():
        fail(f"--pack: source dir not found: {src_dir}")
    scenario = src.name[len("p607-slot-"):] if src.name.startswith("p607-slot-") else ""
    need(scenario in SCEN_ORDER, f"--pack: cannot derive scenario from dir name {src.name}")
    members = []
    for p in sorted(src.iterdir()):
        if not p.is_file():
            fail(f"--pack: unexpected non-file entry: {p.name}")
        if (p.name not in ("vj-clean.sha256", "vj-diag.sha256")
                and p.name.removesuffix(".sha256") in FORBIDDEN_BINARY):
            fail(f"--pack: executable/binary must never be archived: {p.name} "
                 "(its sha256 sidecar travels instead)")
        data = p.read_bytes()
        if b"\r" in data:
            fail(f"--pack: CR byte in artifact member {p.name}")
        members.append((p.name, data))
    names = {n for n, _ in members}
    for req in REQUIRED:
        if req not in names:
            fail(f"--pack: artifact missing required file: {req}")
    vj = {}
    md = {n: b for n, b in members}
    for side in ("vj-clean.sha256", "vj-diag.sha256"):
        vj[side] = md[side].decode("utf-8").strip().split("\n")[0].split()[0]
    cpu = kv_text(md["host.txt"], "host.txt", ("host",)).get("cpu", "not-recorded")
    gz = tar_bytes_deterministic(members)
    if len(gz) >= SIZE_BOUND:
        fail(f"--pack: archive {len(gz)} bytes exceeds the {SIZE_BOUND} tier-3 bound "
             "(CLAUDE.md R34-24): do NOT commit it — record sha256 of every member "
             "in the manifest plus minimal excerpts instead")
    RESULTS.mkdir(parents=True, exist_ok=True)
    archive_name = f"p607-{scenario}.tar.gz"
    (RESULTS / archive_name).write_bytes(gz)
    mpath = RESULTS / "manifest.json"
    manifest = (strict_json_loads(mpath.read_text(encoding="utf-8"), "results manifest")
                if mpath.exists() else {
                    "slot": SLOT, "run_id": RUN_ID, "slot_commit": SLOT_COMMIT,
                    "slot_tree": SLOT_TREE, "source_commit": SOURCE_COMMIT,
                    "source_tree": SOURCE_TREE, "carrier": CARRIER,
                    "archive_tag": ARCHIVE_TAG, "runner": RUNNER,
                    "cargo_lock_sha256": CARGO_LOCK_SHA256,
                    "arms": list(rules.ARMS), "clean_repeats": tools.CLEAN_REPS,
                    "diag_repeats": tools.DIAG_REPS, "scenarios": {}})
    manifest["scenarios"][scenario] = {
        "job": JOB_OF[scenario],
        "archive": archive_name,
        "archive_bytes": len(gz),
        "archive_sha256": sha(gz),
        "member_count": len(members),
        "host_cpu": cpu,
        "vj_clean_sha256": vj["vj-clean.sha256"],
        "vj_diag_sha256": vj["vj-diag.sha256"],
        "members": {n: {"bytes": len(b), "sha256": sha(b)} for n, b in members},
    }
    mpath.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                     encoding="utf-8", newline="\n")
    print(f"packed {relpath(RESULTS / archive_name)} ({len(gz)} bytes, "
          f"{len(members)} members, under the {SIZE_BOUND} bound) + manifest.json")


# --- selftest ---------------------------------------------------------------

def selftest_mode():
    with tempfile.TemporaryDirectory(prefix="p607-digest-selftest-") as td:
        tdpath = pathlib.Path(td)
        # synthetic fixture through the SAME production path (temp only)
        scenario = "large_dense"
        root = tdpath / scenario
        tools._write_fixtures(str(root), scenario)
        tools.collect(scenario, str(root))
        clean_blob = (root / "clean.jsonl").read_bytes()
        diag_blob = (root / "diag.jsonl").read_bytes()
        host_blob = (root / "host.txt").read_bytes()
        need(b"\r" not in clean_blob and b"\r" not in diag_blob,
             "fixture contains CR bytes")
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            tools.reduce(str(root / "clean.jsonl"), str(root / "diag.jsonl"),
                         scenario, str(root / "host.txt"))
        blobs = {"large_dense": {
            "clean.jsonl": clean_blob, "diag.jsonl": diag_blob,
            "host.txt": host_blob,
            "reducer.txt": buf.getvalue().encode("utf-8"),
            "source_identity.txt": (f"slot_commit={SLOT_COMMIT}\ntree={SLOT_TREE}\n"
                                    f"cargo_lock_sha256={CARGO_LOCK_SHA256}").encode("utf-8"),
            "commands.txt": b"fixture commands\n",
            "selftest.txt": b"PASS synthetic\n",
            "vj-clean.sha256": b"1111111111111111111111111111111111111111111111111111111111111111  fixture-vj-clean\n",
            "vj-diag.sha256": b"2222222222222222222222222222222222222222222222222222222222222222  fixture-vj-diag\n",
        }}
        m = {"slot": SLOT, "run_id": RUN_ID, "slot_commit": SLOT_COMMIT,
             "slot_tree": SLOT_TREE, "source_commit": SOURCE_COMMIT,
             "source_tree": SOURCE_TREE, "carrier": CARRIER,
             "archive_tag": ARCHIVE_TAG, "runner": RUNNER,
             "arms": list(rules.ARMS), "clean_repeats": tools.CLEAN_REPS,
             "diag_repeats": tools.DIAG_REPS, "scenarios": {}}
        ablob = tar_bytes_deterministic(sorted(blobs["large_dense"].items()))
        meta = {"archive_bytes": len(ablob), "archive_sha256": sha(ablob),
                "member_count": len(blobs["large_dense"]),
                "vj_clean_sha256": "1" * 64, "vj_diag_sha256": "2" * 64,
                "members": {n: {"bytes": len(b), "sha256": sha(b)}
                            for n, b in blobs["large_dense"].items()}}
        m["scenarios"]["large_dense"] = meta
        archive = tdpath / "p607-large_dense.tar.gz"
        archive.write_bytes(ablob)
        got = verify_archive(archive, meta, "large_dense")
        need(got == blobs["large_dense"], "fixture archive roundtrip mismatch")
        transcript, matched = reproduce_reducer(got, "large_dense")
        need(matched, "fixture reducer roundtrip mismatch")
        csvrows, sec = compute(m, {"large_dense": got},
                               "SYNTHETIC fixture (temp dir; fixture, not data)")
        text = render_all(sec)
        need("fixture, not data" in text, "fixture provenance banner missing")
        need(len(csvrows) == len(rules.ARMS), "fixture CSV row count")
        print("PASS synthetic fixture through the production verify/reducer/"
              "compute/render path (fixture, not data; temp dir only — the real "
              "results/ directory was never touched)")
        # negatives: each must fail closed
        def neg(mut, what):
            ablob2, meta2 = mut()
            bad = tdpath / ("bad_" + what.replace(" ", "_") + ".tar.gz")
            bad.write_bytes(ablob2)
            try:
                verify_archive(bad, meta2, "large_dense")
            except (ValueError, Fail, tarfile.TarError, OSError, KeyError):
                return
            fail("archive negative accepted: " + what)

        def tamper_member():
            blobs2 = dict(blobs["large_dense"])
            blobs2["diag.jsonl"] = blobs2["diag.jsonl"].replace(b"p607_b1g",
                                                                b"p607_b1gX", 1)
            tb = tar_bytes_deterministic(sorted(blobs2.items()))
            return tb, json.loads(json.dumps(meta))
        neg(tamper_member, "tampered member bytes (real)")

        def missing_member():
            blobs2 = dict(blobs["large_dense"])
            blobs2.pop("reducer.txt")
            tb = tar_bytes_deterministic(sorted(blobs2.items()))
            mt = json.loads(json.dumps(meta))
            mt["members"].pop("reducer.txt")
            mt["member_count"] = len(blobs2)
            return tb, mt
        neg(missing_member, "missing member")

        def extra_member():
            blobs2 = dict(blobs["large_dense"])
            blobs2["extra.txt"] = b"extra\n"
            tb = tar_bytes_deterministic(sorted(blobs2.items()))
            mt = json.loads(json.dumps(meta))
            mt["members"]["extra.txt"] = {"bytes": 6, "sha256": sha(b"extra\n")}
            mt["member_count"] = len(blobs2)
            return tb, mt
        neg(extra_member, "extra member")

        def corrupt():
            return ablob[:-4] + b"AAAA", json.loads(json.dumps(meta))
        neg(corrupt, "corrupt archive bytes")

        def manifest_mismatch():
            mt = json.loads(json.dumps(meta))
            mt["archive_sha256"] = "0" * 64
            return ablob, mt
        neg(manifest_mismatch, "manifest sha mismatch")

        def bad_identity():
            blobs2 = dict(blobs["large_dense"])
            blobs2["source_identity.txt"] = (f"slot_commit={'0' * 64}\ntree={SLOT_TREE}\n"
                                             f"cargo_lock_sha256={CARGO_LOCK_SHA256}").encode("utf-8")
            tb = tar_bytes_deterministic(sorted(blobs2.items()))
            mt = json.loads(json.dumps(meta))
            mt["members"]["source_identity.txt"] = {
                "bytes": len(blobs2["source_identity.txt"]),
                "sha256": sha(blobs2["source_identity.txt"])}
            return tb, mt
        neg(bad_identity, "source_identity mismatch vs frozen identity")
        print("PASS archive negatives fail closed: tampered member, missing member, "
              "extra member, corrupt bytes, manifest sha mismatch, identity mismatch")
    for name, ok in rules.reachability_report():
        need(ok, "reachability control failed: " + name)
    need(rules.PARITY_UPPER_MAX == 1.10 and rules.MEM_DELTA_MAX_BYTES == 64 * rules.MIB
         and rules.CONTROL_WINDOW == (0.98, 1.02), "frozen thresholds drifted")
    print("PASS frozen threshold reachability (p606_digest_rules.reachability_report, "
          "reused by import — one implementation); synthetic control, not data")
    print("P607 results digest selftest: PASS")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack", dest="pack_dir")
    p.add_argument("--check", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    try:
        if a.selftest:
            selftest_mode()
        elif a.pack_dir:
            cmd_pack(a.pack_dir)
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
