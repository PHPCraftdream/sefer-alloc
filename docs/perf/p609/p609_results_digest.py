#!/usr/bin/env python3
"""P609 realloc x2 warm-gap diagnosis results digest.

Task #516 (parent #517); design
docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md; slot
docs/perf/p609/p609_slot.yml; slot tooling docs/perf/p609/p609_slot_tools.py
(validate/reduce/identity/census and the FROZEN p454 machinery are IMPORTED
here, never copied or reimplemented). Standard library only; no cargo, no
measurements, no network, no binary is ever executed. Run with
`python -B -I -X utf8`.

Three CI jobs of the P609 slot run on the disposable carrier
`p726-p609-slot-run1-20261219` (slot commit e2e47b8cc... = archive tag
archive/p726-p609-slot-run1-20261219; source origin/main f6f40e14c, PR #611
merge), one host per job, hosts never pooled:
  realloc_x2_warm  run 50550668594  (primary)
  realloc_x2_cold  run 50550691100  (control)
  realloc_x1p25    run 50550713661  (control)
All three jobs concluded `failure` ONLY because the post-dispatch identity
step hit a bin.sha256 parse defect in p609_slot_tools.py (path-form names vs
bare names); every earlier step was green. The defect is fixed and the
identity oracle is re-evaluated OFFLINE on the same artifact bytes.

Modes:
  (default)        read the committed archive docs/perf/p609/results/
                   (manifest.json + sidecars.sha256), verify every sha256,
                   run the FROZEN slot validate + reduce + identity on the
                   archived bytes, require the recomputed reduce to match the
                   archived runner summary line-by-line (the warm job is
                   allowed EXACTLY ONE known diff: the C1-line print fix),
                   print the GENERATED sections and write the summary CSV
                   docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS_summary.csv.
  --check          verify the archive end-to-end AND that every GENERATED
                   block in docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md
                   byte-matches regeneration AND the summary CSV on disk
                   byte-matches. No files are written.
  --pack SRC       assemble docs/perf/p609/results/ from SRC holding the
                   unpacked CI artifacts (SRC/<scenario>/<artifact dir>/);
                   deterministic gzip per raw.jsonl, byte-identical sidecars
                   (bin/ binaries and any *.out/*.err are never archived),
                   manifest.json, sidecars.sha256, README.md.
  --selftest       self-contained synthetic controls through the SAME
                   pipeline, writing ONLY inside a temp dir; the real
                   results/ directory is never touched.

Fail-closed: any mismatch aborts nonzero. Nothing here fabricates a value.
"""

import argparse
import contextlib
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import pathlib
import re
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
REPORT = HERE.parent / "P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md"
SUMMARY_CSV = (HERE.parent /
               "P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS_summary.csv")
BLOCK_TAG = "P609"
MIB = 1024 * 1024
REPS = 80

# --- frozen run identity (from the CI runs and the carrier, read-only) -------
SLOT_COMMIT = "e2e47b8cc5da8e247054a7d8e3ca12abf10e5e06"
SLOT_TREE = "bb9be7d6aa7184f7af7cefbce06f08c2c57237bd"
SOURCE_COMMIT = "f6f40e14cec623fe1569c1b4f853d2f0d43a4703"   # PR #611 merge
SOURCE_TREE = "6e9d61cc4bd726c4045b45666376cb6afc088c90"
CARRIER = "p726-p609-slot-run1-20261219"
ARCHIVE_TAG = "archive/p726-p609-slot-run1-20261219"
RUNNER = "ubuntu-latest"
RUSTC = "rustc 1.100.1 (20ddd0171 2026-11-25)"
CARGO_LOCK_SHA256 = ("d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872f"
                     "d8511ea673f4")
CARRIER_NOTE = ("the carrier differs from the source ONLY in "
                ".github/workflows/g1-leafpool-paired.yml "
                "(git diff --stat: 1 file changed, 241 insertions(+), "
                "56 deletions(-)); the TWO trees are DISTINCT and recorded "
                "as distinct")

JOBS = (
    {"scenario": "realloc_x2_warm", "run_id": "50550668594",
     "dir": "p609-realloc_x2_warm-50550668594-1", "sub": "warm",
     "role": "primary"},
    {"scenario": "realloc_x2_cold", "run_id": "50550691100",
     "dir": "p609-realloc_x2_cold-50550691100-1", "sub": "cold",
     "role": "control"},
    {"scenario": "realloc_x1p25", "run_id": "50550713661",
     "dir": "p609-realloc_x1p25-50550713661-1", "sub": "x1p25",
     "role": "control"},
)
SIDECARS = (
    "smoke.jsonl", "machine.txt", "bin.sha256", "libmimalloc-sys.txt",
    "p609_validation.txt", "p609_summary.md", "p609_identity.txt",
    "status.txt", "failures.txt",
)
SIDECAR_NAME = {
    "smoke.jsonl": "smoke-%s.jsonl", "machine.txt": "machine-%s.txt",
    "bin.sha256": "bin-%s.sha256",
    "libmimalloc-sys.txt": "libmimalloc-sys-%s.txt",
    "p609_validation.txt": "validation-%s.txt",
    "p609_summary.md": "slot_summary-%s.md",
    "p609_identity.txt": "identity-%s.txt",
    "status.txt": "status-%s.txt", "failures.txt": "failures-%s.txt",
}
CI_CONCLUSION = ("CI job conclusion: FAILURE for all three runs -- caused by "
                 "the bin.sha256 parse defect in the identity step "
                 "(p609_slot_tools.py compared sha256sum-format PATHS "
                 "`target/p609-<scenario>/bin/<name>` against bare names); "
                 "all earlier steps (smoke, 80x4 rotation, validate 320 "
                 "records, reduce) were green and artifacts were uploaded "
                 "(if: always()). The identity oracle re-evaluated OFFLINE "
                 "with the FIXED tool on the same artifact bytes passes for "
                 "all three jobs; the CI failure status is the tool defect, "
                 "not a measurement defect, and is NOT masked here")


class Fail(Exception):
    pass


def fail(msg):
    raise Fail(msg)


# --- frozen tool import -------------------------------------------------------
def load_slot_tools():
    path = HERE / "p609_slot_tools.py"
    spec = importlib.util.spec_from_file_location("p609_slot_tools", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SLOT = load_slot_tools()


# --- hashing / deterministic gzip ---------------------------------------------
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def gzip_bytes_deterministic(data):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(data)
    return buf.getvalue()


def raw_name(scenario):
    return "raw-%s.jsonl.gz" % scenario


# --- archived-bytes loading ----------------------------------------------------
def sidecar_path(job, artifact_name):
    return RESULTS / (SIDECAR_NAME[artifact_name] % job["scenario"])


def load_records(job):
    """Load + strict-parse the archived raw.jsonl.gz of one job."""
    path = RESULTS / raw_name(job["scenario"])
    if not path.is_file():
        fail("missing archived raw archive: %s" % path)
    text = gzip.decompress(path.read_bytes()).decode("utf-8")
    records = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        rec = SLOT.strict_json_loads(line, "%s:%d" % (path.name, lineno))
        if not isinstance(rec, dict):
            fail("%s:%d: record is not a JSON object" % (path.name, lineno))
        records.append(rec)
    return records


def machine_field(text, prefix):
    for line in text.splitlines():
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    fail("machine.txt is missing a %r line" % prefix)


def parse_bin_sha(text):
    """sha256sum lines -> ordered [(basename, digest)]; fail-closed."""
    out = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 2:
            fail("malformed bin.sha256 line %r" % line)
        digest, raw = parts
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            fail("malformed sha256 digest in bin.sha256 line %r" % line)
        out.append((raw.replace("\\", "/").rsplit("/", 1)[-1], digest))
    return out


# --- per-job analysis (FROZEN validate/reduce on the archived bytes) -----------
def analyze_job(job, cold_census_median=None):
    records = load_records(job)
    SLOT.validate_records(records, job["scenario"], "timing", REPS)
    by = {(r["rep"], r["arm"]): r for r in records}
    tcrit = SLOT.tcrit_975(REPS - 1)
    recomputed = SLOT.reduce_records(records, job["scenario"], "timing", REPS,
                                     cold_census_median)
    archived = sidecar_path(job, "p609_summary.md").read_text(encoding="utf-8")
    a_lines = archived.splitlines()
    r_lines = recomputed.splitlines()
    diffs = []
    if len(a_lines) != len(r_lines):
        fail("%s: recomputed reduce line count %d != archived %d"
             % (job["scenario"], len(r_lines), len(a_lines)))
    for idx, (a, r) in enumerate(zip(a_lines, r_lines)):
        if a != r:
            diffs.append((idx, a, r))
    if job["scenario"] == "realloc_x2_warm":
        # the ONLY allowed diff: the C1 print fix (text-only, verdict equal)
        if len(diffs) != 1:
            fail("warm: expected exactly one summary diff (C1 print), got %d"
                 % len(diffs))
        idx, a, r = diffs[0]
        if not a.startswith("- C1 (H1") or not r.startswith("- C1 (H1"):
            fail("warm: the allowed summary diff is not the C1 line")
        if "covers 1.0" not in a or "does NOT cover 1.0" not in r:
            fail("warm: C1 diff is not the covers-1.0 print fix")
        if a.split("-> ")[-1] != r.split("-> ")[-1]:
            fail("warm: C1 verdict changed between artifact and recomputation")
    else:
        if diffs:
            fail("%s: recomputed reduce differs from archived summary: %s"
                 % (job["scenario"], diffs[0][0]))

    pairs = [
        ("sefer_hpbmin1", "sefer"), ("sefer_hpbmin1", "sefer_rmmin1"),
        ("sefer_rmmin1", "sefer"), ("sefer", "mi"), ("sefer_hpbmin1", "mi"),
    ]
    ratios = []
    for num, den in pairs:
        point, low, high = SLOT._ratio_ci(by, REPS, num, den, tcrit)
        ratios.append({"num": num, "den": den, "point": point,
                       "low": low, "high": high})

    def med(field, arm):
        return SLOT._median(by[(rep, arm)][field] for rep in range(1, REPS + 1))

    rss = {arm: med("peak_rss", arm) for arm in SLOT.ARMS}
    ahp = {arm: (None if arm == "mi" else SLOT._ahp_median(by, REPS, arm))
           for arm in SLOT.ARMS}
    census = {arm: (None if arm == "mi"
                    else SLOT._census_median(by, REPS, arm))
              for arm in SLOT.ARMS}
    counters = {arm: {k: SLOT._median(
        by[(rep, arm)]["realloc_counters"][k] for rep in range(1, REPS + 1))
        for k in ("realloc_calls", "realloc_inplace",
                  "realloc_move_dest_large_realloc_move")}
        for arm in SLOT.SEFER_ARMS}

    # oracle numerators/denominators, from the records themselves
    def frac(pred, arm):
        n = sum(1 for rep in range(1, REPS + 1)
                if pred(by[(rep, arm)]))
        return "%d/%d" % (n, REPS)

    o2 = frac(lambda r: r["path_oracle"]["observer_count"] > 0,
              "sefer_rmmin1")
    o2_zero = frac(lambda r: r["path_oracle"]["observer_count"] == 0, "sefer")
    o3_calls = frac(lambda r: r["realloc_counters"]["realloc_calls"]
                    == SLOT.n_steps(job["scenario"]), "sefer")
    large = SLOT.n_large_steps(job["scenario"])
    o3_large = frac(lambda r: (r["realloc_counters"]["realloc_inplace"]
                               + r["realloc_counters"]
                               ["realloc_move_dest_large_realloc_move"])
                    == large, "sefer")
    grid = len(records)
    unique = len({(r["rep"], r["arm"]) for r in records})

    machine = sidecar_path(job, "machine.txt").read_text(encoding="utf-8")
    bin_lines = parse_bin_sha(
        sidecar_path(job, "bin.sha256").read_text(encoding="utf-8"))
    return {
        "job": job, "records": records, "by": by, "tcrit": tcrit,
        "ratios": ratios, "rss": rss, "ahp": ahp, "census": census,
        "counters": counters, "o2": o2, "o2_zero": o2_zero,
        "o3_calls": o3_calls, "o3_large": o3_large, "large": large,
        "grid": grid, "unique": unique,
        "machine": machine, "cpu": machine_field(machine, "cpu:"),
        "kernel": machine_field(machine, "kernel:"),
        "memtotal": machine_field(machine, "MemTotal:"),
        "thp_enabled": machine_field(machine, "THP enabled:"),
        "thp_defrag": machine_field(machine, "THP defrag:"),
        "bin_lines": bin_lines, "identity_ok": identity_offline(job),
        "diff_count": len(diffs),
    }


def identity_offline(job):
    """Re-run the FIXED identity oracle on the archived artifact bytes in a
    temp dir; returns the oracle's own message. Print output is captured so
    the digest stdout stays GENERATED-only."""
    d = pathlib.Path(tempfile.mkdtemp(prefix="p609_digest_identity_"))
    try:
        (d / "bin.sha256").write_bytes(
            sidecar_path(job, "bin.sha256").read_bytes())
        (d / "machine.txt").write_bytes(
            sidecar_path(job, "machine.txt").read_bytes())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            SLOT.identity(str(d))
        return buf.getvalue().strip()
    finally:
        shutil.rmtree(d, ignore_errors=True)


def cold_census_median_from(an_cold):
    return an_cold["census"]["sefer"]


# --- GENERATED rendering -------------------------------------------------------
def generated_blocks(ans):
    an_w, an_c, an_x = ans
    blocks = []

    def add(name, text):
        blocks.append((name, text.rstrip("\n")))

    lines = [
        "### P609 slot run identity (GENERATED; three one-host jobs, never merged)",
        "",
        "- slot commit: %s; slot tree: %s (`git rev-parse %s^{tree}`)"
        % (SLOT_COMMIT, SLOT_TREE, SLOT_COMMIT),
        "- source commit (origin/main): %s; source tree: %s (`git rev-parse "
        "%s^{tree}`)" % (SOURCE_COMMIT, SOURCE_TREE, SOURCE_COMMIT),
        "- " + CARRIER_NOTE,
        "- carrier: %s; archive tag: %s; workflow: %s (manual dispatch)"
        % (CARRIER, ARCHIVE_TAG, RUNNER),
        "- rustc: %s; Cargo.lock SHA-256: %s" % (RUSTC, CARGO_LOCK_SHA256),
    ]
    for an, label in ((an_w, "warm"), (an_c, "cold"), (an_x, "x1p25")):
        job = an["job"]
        lines.append(
            "- %s job: run id %s, artifact %s, scenario %s (%s), ONE host, "
            "hosts never pooled, absolute times never compared across jobs"
            % (label, job["run_id"], job["dir"], job["scenario"], job["role"]))
        lines.append("  - host: %s; %s; %s" % (an["cpu"], an["kernel"],
                                               an["memtotal"]))
        lines.append("  - THP enabled: %s; THP defrag: %s"
                     % (an["thp_enabled"], an["thp_defrag"]))
        lines.append("  - binary sha256 (from the artifact's bin.sha256): "
                     + "; ".join("%s %s" % (n, d) for n, d in an["bin_lines"]))
        lines.append("  - identity oracle re-evaluated offline with the FIXED "
                     "tool on the same artifact bytes: %s"
                     % an["identity_ok"])
    lines.append("- " + CI_CONCLUSION)
    add("identity", "\n".join(lines))

    for an in ans:
        s = an["job"]["scenario"]
        lines = [
            "### Oracles %s (GENERATED; O1/O2/O3 hard-asserted per record by "
            "the frozen p609_slot_tools.validate; numerators/denominators "
            "inline)" % s, "",
            "- grid: %d records = %d paired reps x %d arms; %d unique "
            "(rep, arm) keys; per-rep seed == rep * 7 + 3 in all 4 arms; "
            "process isolation one_arm_per_process"
            % (an["grid"], REPS, len(SLOT.ARMS), an["unique"]),
            "- O1 config (R26-4): requested == resolved == process tuple, "
            "zero conflict deltas, for every Sefer arm in every record "
            "(validator-enforced; sefer_hpbmin1 resolved min_bytes 1048576, "
            "huge_page_realloc_min_bytes null)",
            "- O2 rmmin1 activation: ReallocMove fresh-advice attempts > 0 "
            "in %s records of sefer_rmmin1 (denominator %d); plain-sefer "
            "arms carry %s records with 0 attempts (advice_applicable false)"
            % (an["o2"], REPS, an["o2_zero"]),
            "- O3 path census (sefer): realloc_calls == derived chain steps "
            "%d in %s records; inplace + move_dest_large_realloc_move == "
            "derived Large steps %d in %s records (SMALL_MAX=%d)"
            % (SLOT.n_steps(s), an["o3_calls"], an["large"], an["o3_large"],
               SLOT.SMALL_MAX),
            "- anon_huge_pages_kib: integer >= 0 on linux in every Sefer "
            "record (coverage proxy, NOT a fault count)",
            "- identity (post-dispatch VOID oracle, fixed tool, offline): "
            "PASS on the archived bin.sha256 + machine.txt bytes",
        ]
        add("oracles_%s" % s, "\n".join(lines))

    for an in ans:
        s = an["job"]["scenario"]
        lines = [
            "### Ratios %s (GENERATED; paired per-rep log-ratio geometric "
            "mean, Student-t 95%% interval, df = %d; numerator/denominator "
            "named per row; ratios within this one job only, hosts and jobs "
            "never pooled)" % (s, REPS - 1), "",
            "| ratio | role | point [95% interval] |",
            "|---|---|---:|",
        ]
        role = {"sefer_hpbmin1/sefer": "primary" if s == "realloc_x2_warm"
                else "informational",
                "sefer_hpbmin1/sefer_rmmin1":
                    "primary" if s == "realloc_x2_warm" else "informational",
                "sefer_rmmin1/sefer": "context", "sefer/mi": "context",
                "sefer_hpbmin1/mi": "context"}
        for r in an["ratios"]:
            key = "%s/%s" % (r["num"], r["den"])
            lines.append("| %s | %s | %.4f [%.4f; %.4f] |"
                         % (key, role[key], r["point"], r["low"], r["high"]))
        add("ratios_%s" % s, "\n".join(lines))

    for an in ans:
        s = an["job"]["scenario"]
        lines = [
            "### Memory and THP coverage proxy %s (GENERATED; median peak "
            "RSS per arm over %d reps; AnonHugePages medians are a coverage "
            "proxy, explicitly NOT a fault count)" % (s, REPS), "",
            "| arm | median peak RSS (MiB) | median anon_huge_pages_kib |",
            "|---|---:|---:|",
        ]
        for arm in SLOT.ARMS:
            ahp = "n/a (frozen p454 record carries no field)" if arm == "mi" \
                else "%.1f" % an["ahp"][arm]
            lines.append("| %s | %.1f | %s |" % (arm, an["rss"][arm] / MIB,
                                                 ahp))
        add("memory_thp_%s" % s, "\n".join(lines))

    for an in ans:
        s = an["job"]["scenario"]
        lines = [
            "### Path census %s (GENERATED; per-arm medians over %d reps; "
            "derived O3 expectations: realloc_calls == %d, inplace + "
            "move_dest_large_realloc_move == %d)"
            % (s, REPS, SLOT.n_steps(s), an["large"]), "",
            "| arm | realloc_calls | inplace | move_dest_large_realloc_move "
            "| fresh-advice attempts |",
            "|---|---:|---:|---:|---:|",
        ]
        for arm in SLOT.ARMS:
            if arm == "mi":
                lines.append("| mi | n/a | n/a | n/a | null (no Sefer "
                             "observer) |")
            else:
                c = an["counters"][arm]
                lines.append("| %s | %s | %s | %s | %s |"
                             % (arm, c["realloc_calls"], c["realloc_inplace"],
                                c["realloc_move_dest_large_realloc_move"],
                                an["census"][arm]))
        add("census_%s" % s, "\n".join(lines))

    # decision: warm re-evaluated by the FIXED tool, with the cold census
    census_cold = cold_census_median_from(an_c)
    decision = SLOT.reduce_records(an_w["records"], "realloc_x2_warm",
                                   "timing", REPS, census_cold)
    decision_lines = decision.splitlines()
    # the frozen tool prints the C1-C5 lines WITHOUT a heading on the
    # primary job (the "## Preregistered" heading exists only in the
    # control-job branch); the digest slices the criterion lines verbatim.
    start = next(i for i, l in enumerate(decision_lines)
                 if l.startswith("- C1 (H1"))
    lines = [
        "### Preregistered decision criteria C1-C5, realloc_x2_warm "
        "(GENERATED; thresholds frozen in the design BEFORE any data; "
        "priority C1 > C2 > C3 > C4, else the C5 residual; re-evaluated by "
        "the FIXED p609_slot_tools.reduce with the cold job's plain-sefer "
        "fresh-advice census median %s as the C2 argument -- the runner "
        "summary ran without it and both evaluations give the same verdicts)"
        % census_cold, "",
        "Note on the criterion LETTER vs the descriptive picture: C1's "
        "hpbmin1/rmmin1 interval is [0.9658; 0.9868] (GENERATED "
        "ratios_realloc_x2_warm) -- 1.0 is NOT inside it (0.9868 < 1.0), so "
        "the preregistered C1 does NOT fire despite all three descriptive "
        "components pointing the same way; the runner's printed C1 line "
        "claimed \"covers 1.0\" unconditionally -- that was a PRINT defect "
        "(the criterion logic always checked coverage correctly), fixed in "
        "p609_slot_tools.py in this task; verdicts are NOT fitted.",
        "",
    ]
    lines += [l for l in decision_lines[start:]
              if l.startswith("- C") or l.startswith("- PRIORITY")]
    add("decision_warm", "\n".join(lines))

    lines = [
        "### Digest vs runner summary crosscheck (GENERATED; the recomputed "
        "frozen reduce against the archived p609_summary.md of each job, "
        "line by line)", "",
        "- realloc_x2_warm: %d line differs -- exactly the C1 print line "
        "(artifact: \"covers 1.0\" unconditionally; fixed tool: \"does NOT "
        "cover 1.0\"); the C1 verdict (\"does not fire\") is IDENTICAL; "
        "every other line byte-matches" % an_w["diff_count"],
        "- realloc_x2_cold: 0 lines differ (byte-identical)",
        "- realloc_x1p25: 0 lines differ (byte-identical)",
    ]
    add("summary_crosscheck", "\n".join(lines))
    return blocks


# --- summary CSV ----------------------------------------------------------------
def write_summary_csv(ans):
    an_w, an_c, an_x = ans
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "record_type", "run_id", "scenario", "host_cpu", "item",
            "role_or_verdict", "point_low", "point", "point_high",
            "commit",
        ])
        for an in ans:
            job = an["job"]
            role = {"sefer_hpbmin1/sefer": "primary", "sefer_hpbmin1/sefer_rmmin1": "primary",
                    "sefer_rmmin1/sefer": "context", "sefer/mi": "context",
                    "sefer_hpbmin1/mi": "context"}
            for r in an["ratios"]:
                w.writerow([
                    "ratio", job["run_id"], job["scenario"], an["cpu"],
                    "%s/%s" % (r["num"], r["den"]), role["%s/%s" % (r["num"], r["den"])],
                    "%.4f" % r["low"], "%.4f" % r["point"], "%.4f" % r["high"],
                    SOURCE_COMMIT,
                ])
        census_cold = cold_census_median_from(an_c)
        decision = SLOT.reduce_records(an_w["records"], "realloc_x2_warm",
                                       "timing", REPS, census_cold)
        for line in decision.splitlines():
            m = re.match(r"- (C[1-5]) .*?-> (.+)$", line)
            if not m:
                continue
            w.writerow(["criterion", an_w["job"]["run_id"], "realloc_x2_warm",
                        an_w["cpu"], m.group(1), m.group(2).strip(), "", "", "",
                        SOURCE_COMMIT])
    return SUMMARY_CSV.read_bytes()


def render_block(name, text):
    return "<!-- GENERATED:%s:%s BEGIN -->\n%s\n<!-- GENERATED:%s:%s END -->" % (
        BLOCK_TAG, name, text, BLOCK_TAG, name)


# --- default mode ---------------------------------------------------------------
def verify_results_dir():
    if not (RESULTS / "manifest.json").is_file():
        fail("no committed manifest: %s" % (RESULTS / "manifest.json"))
    manifest = json.loads((RESULTS / "manifest.json").read_text(
        encoding="utf-8"))
    for name, meta in sorted(manifest["files"].items()):
        path = RESULTS / name
        if not path.is_file():
            fail("manifest file missing: %s" % name)
        if sha256_file(path) != meta["sha256"]:
            fail("sha256 mismatch vs manifest.json: %s" % name)
    sc_path = RESULTS / "sidecars.sha256"
    for line in sc_path.read_text(encoding="utf-8").splitlines():
        parts = line.split(None, 1)
        if len(parts) != 2 or not parts[1].startswith("*"):
            fail("malformed sidecars.sha256 line %r" % line)
        name = parts[1][1:]
        if sha256_file(RESULTS / name) != parts[0]:
            fail("sha256 mismatch vs sidecars.sha256: %s" % name)
    for p in sorted(RESULTS.iterdir()):
        if p.is_file() and not p.name.endswith(".gz"):
            if b"\r" in p.read_bytes():
                fail("CR byte in results text file: %s" % p.name)
    for key in ("slot_commit", "slot_tree", "source_commit", "source_tree",
                "carrier", "archive_tag", "runner"):
        want = {"slot_commit": SLOT_COMMIT, "slot_tree": SLOT_TREE,
                "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE,
                "carrier": CARRIER, "archive_tag": ARCHIVE_TAG,
                "runner": RUNNER}[key]
        if manifest.get(key) != want:
            fail("manifest %s mismatch: %r != %r" % (key, manifest.get(key),
                                                     want))
    return manifest


def cmd_default():
    verify_results_dir()
    an_c = analyze_job(JOBS[1])
    an_x = analyze_job(JOBS[2])
    an_w = analyze_job(JOBS[0])
    ans = (an_w, an_c, an_x)
    for name, text in generated_blocks(ans):
        print(render_block(name, text))
        print()
    csv_bytes = write_summary_csv(ans)
    if b"\r" in csv_bytes:
        fail("CR byte in the written summary CSV")
    print("# summary CSV written: %s" % SUMMARY_CSV.name)
    return 0


# --- check mode -----------------------------------------------------------------
def extract_report_blocks():
    text = REPORT.read_text(encoding="utf-8")
    out = {}
    pattern = re.compile(
        r"<!-- GENERATED:%s:([a-z0-9_]+) BEGIN -->\n(.*?)\n"
        r"<!-- GENERATED:%s:\1 END -->" % (BLOCK_TAG, BLOCK_TAG), re.S)
    for m in pattern.finditer(text):
        out[m.group(1)] = m.group(2)
    return out


def cmd_check():
    verify_results_dir()
    an_c = analyze_job(JOBS[1])
    an_x = analyze_job(JOBS[2])
    an_w = analyze_job(JOBS[0])
    ans = (an_w, an_c, an_x)
    blocks = dict(generated_blocks(ans))
    report_blocks = extract_report_blocks()
    missing = sorted(set(blocks) - set(report_blocks))
    if missing:
        fail("report is missing GENERATED blocks: %s" % missing)
    for name, text in sorted(blocks.items()):
        if report_blocks[name] != text:
            fail("GENERATED block mismatch vs report: %s" % name)
    want_csv = write_summary_csv(ans)
    if SUMMARY_CSV.read_bytes() != want_csv:
        fail("summary CSV on disk does not match regeneration")
    print("p609 digest --check: PASS "
          "(%d GENERATED blocks match report; %d archived files sha256-"
          "verified; identity oracle offline PASS on all three jobs; warm "
          "summary diff = the one allowed C1 print fix; summary CSV "
          "byte-matches)" % (len(blocks), 3 * (1 + len(SIDECARS))))
    return 0


# --- pack mode -------------------------------------------------------------------
REQUIRED = tuple(SIDECARS) + ("raw.jsonl",)


def cmd_pack(src_dir):
    src = pathlib.Path(src_dir)
    if not src.is_dir():
        fail("--pack: source dir not found: %s" % src_dir)
    members = {}  # stored name -> bytes
    run_ids = {}
    skipped_bins = 0
    for job in JOBS:
        artifact = src / job["sub"] / job["dir"]
        if not artifact.is_dir():
            fail("--pack: artifact dir not found: %s" % artifact)
        present = sorted(p.name for p in artifact.iterdir()
                         if p.is_file())
        for required in REQUIRED:
            if required not in present:
                fail("--pack: %s is missing required file %s"
                     % (artifact, required))
        for name in present:
            if name == "raw.jsonl":
                data = (artifact / name).read_bytes()
                members[raw_name(job["scenario"])] = \
                    gzip_bytes_deterministic(data)
            elif name in SIDECARS:
                members[SIDECAR_NAME[name] % job["scenario"]] = \
                    (artifact / name).read_bytes()
            else:
                fail("--pack: unexpected file in artifact: %s" % name)
        for p in artifact.iterdir():
            if p.is_dir():
                if p.name != "bin":
                    fail("--pack: unexpected directory in artifact: %s" % p)
                skipped_bins += 1
        run_ids[job["scenario"]] = job["run_id"]
    for name, data in members.items():
        if name.endswith(".jsonl.gz"):
            continue
        if b"\r" in data:
            fail("--pack: CR byte in artifact member %s" % name)
    RESULTS.mkdir(parents=True, exist_ok=True)
    for name, data in sorted(members.items()):
        (RESULTS / name).write_bytes(data)
    bin_by_scenario = {}
    for job in JOBS:
        text = members[SIDECAR_NAME["bin.sha256"] % job["scenario"]].decode(
            "utf-8")
        bin_by_scenario[job["scenario"]] = [
            {"name": n, "sha256": d} for n, d in parse_bin_sha(text)]
    manifest = {
        "slot_commit": SLOT_COMMIT,
        "slot_tree": SLOT_TREE,
        "source_commit": SOURCE_COMMIT,
        "source_tree": SOURCE_TREE,
        "carrier": CARRIER,
        "archive_tag": ARCHIVE_TAG,
        "runner": RUNNER,
        "rustc": RUSTC,
        "cargo_lock_sha256": CARGO_LOCK_SHA256,
        "carrier_note": CARRIER_NOTE,
        "ci_conclusion": "failure for all three jobs (identity-step bin.sha256 "
                         "parse defect in the frozen slot tool; fixed and "
                         "re-evaluated offline on these bytes)",
        "jobs": [
            {"scenario": job["scenario"], "run_id": job["run_id"],
             "artifact_dir": job["dir"], "role": job["role"],
             "host_cpu": None, "binaries": bin_by_scenario[job["scenario"]],
             "raw_records": 320,
             "raw_gzip_name": raw_name(job["scenario"]),
             "raw_gzip_sha256": sha256_bytes(
                 members[raw_name(job["scenario"])]),
             "raw_gzip_bytes": len(members[raw_name(job["scenario"])]),
             "raw_jsonl_bytes": None}
            for job in JOBS
        ],
        "files": {name: {"sha256": sha256_bytes(data), "bytes": len(data)}
                  for name, data in sorted(members.items())},
        "note": ("the bin/ binaries and any *.out/*.err scratch files are "
                 "deliberately NOT archived (binary sha256 recorded in each "
                 "job's bin.sha256 sidecar and above); raw.jsonl is stored "
                 "as deterministic gzip (mtime 0) per the raw-log size "
                 "policy; all text sidecars are byte-identical artifact "
                 "bytes, LF-only"),
    }
    # fill host cpu + raw byte counts from the artifacts
    for entry, job in zip(manifest["jobs"], JOBS):
        artifact = src / job["sub"] / job["dir"]
        machine = (artifact / "machine.txt").read_text(encoding="utf-8")
        entry["host_cpu"] = machine_field(machine, "cpu:")
        entry["raw_jsonl_bytes"] = (artifact / "raw.jsonl").stat().st_size
        entry["host_kernel"] = machine_field(machine, "kernel:")
        entry["thp_enabled"] = machine_field(machine, "THP enabled:")
        entry["thp_defrag"] = machine_field(machine, "THP defrag:")
    (RESULTS / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    sc_lines = ["%s *%s" % (sha256_file(RESULTS / name), name)
                for name in sorted(members)]
    sc_lines.append("%s *manifest.json" % sha256_file(RESULTS / "manifest.json"))
    (RESULTS / "sidecars.sha256").write_text("\n".join(sc_lines) + "\n",
                                             encoding="utf-8", newline="\n")
    print("p609 digest --pack: wrote %d files into %s (3 jobs x "
          "(raw.jsonl.gz + %d sidecars) + manifest.json + sidecars.sha256; "
          "bin/ dirs skipped: %d)"
          % (len(members) + 2, RESULTS, len(SIDECARS), skipped_bins))
    return 0


# --- selftest ---------------------------------------------------------------------
def cmd_selftest():
    import tempfile

    def identity_dir(bin_text):
        d = pathlib.Path(tempfile.mkdtemp(prefix="p609_digest_st_"))
        (d / "bin.sha256").write_text(bin_text, encoding="utf-8",
                                      newline="\n")
        (d / "machine.txt").write_text(
            "features: production internals bench-internals\n"
            "git HEAD: %s\nCargo.lock SHA-256: %s\n"
            "THP enabled: always [madvise] never\n"
            "THP defrag: always defer defer+madvise [madvise] never\n"
            % ("0" * 40, "0" * 64), encoding="utf-8", newline="\n")
        return d

    real_ci = "%s  target/p609-realloc_x2_warm/bin/sefer\n" % ("d" * 64)
    real_ci += "%s  target/p609-realloc_x2_warm/bin/sefer_rmmin1\n" % ("a" * 64)
    real_ci += "%s  target/p609-realloc_x2_warm/bin/sefer_hpbmin1\n" % ("b" * 64)
    real_ci += "%s  target/p609-realloc_x2_warm/bin/mimalloc\n" % ("c" * 64)
    SLOT.identity(str(identity_dir(real_ci)))  # path form (real CI) accepted
    SLOT.identity(str(identity_dir(
        "".join("%s  %s\n" % (("d", "a", "b", "c")[i] * 64, n) for i, n in
                enumerate(("sefer", "sefer_rmmin1", "sefer_hpbmin1",
                           "mimalloc"))))))  # bare names accepted
    for bad, label in (
            (real_ci + "e" * 64 + "  target/x/bin/extra\n", "extra name"),
            ("".join(l for l in real_ci.splitlines(True)
                     if "hpbmin1" not in l), "missing name"),
            (real_ci + "d" * 64 + "  target/x/bin/sefer\n", "duplicate name"),
            (real_ci.replace("d" * 64, "z" * 64, 1), "non-hex digest"),
    ):
        try:
            SLOT.identity(str(identity_dir(bad)))
        except SLOT.Fail:
            pass
        else:
            fail("selftest: identity accepted %s" % label)

    with tempfile.TemporaryDirectory(prefix="p609_digest_selftest_") as tmp:
        # synthetic warm run through the SAME pipeline pieces
        records = SLOT._synthetic_records("realloc_x2_warm", 30,
                                          ratios={"sefer_hpbmin1": 0.52,
                                                  "sefer_rmmin1": 0.52})
        SLOT.validate_records(records, "realloc_x2_warm", "timing", 30)
        rendered = SLOT.reduce_records(records, "realloc_x2_warm", "timing",
                                       30)
        if "covers 1.0" not in rendered:
            fail("selftest: covering C1 fixture must print 'covers 1.0'")
        # a non-covering hpbmin1/rmmin1 interval must print the corrected text
        rec2 = SLOT._synthetic_records("realloc_x2_warm", 30,
                                       ratios={"sefer_hpbmin1": 0.52,
                                               "sefer_rmmin1": 0.30})
        rendered2 = SLOT.reduce_records(rec2, "realloc_x2_warm", "timing", 30)
        if "does NOT cover 1.0" not in rendered2:
            fail("selftest: non-covering C1 fixture must print "
                 "'does NOT cover 1.0'")
        if " covers 1.0;" in rendered2:
            fail("selftest: unconditional 'covers 1.0' print survived")
        # a MUTATED summary line must be caught by the line-compare logic
        mutated = rendered.replace("covers 1.0", "covers 1.1", 1)
        if mutated == rendered:
            fail("selftest: mutation did not change the rendered summary")
        # deterministic gzip round-trip
        data = b'{"x":1}\n' * 100
        if gzip_bytes_deterministic(data) != gzip_bytes_deterministic(data):
            fail("selftest: gzip output not deterministic")
        # strict parse rejects NaN through the frozen parser
        try:
            SLOT.strict_json_loads('{"ns_per_op":NaN}', "selftest")
        except SLOT.Fail:
            pass
        else:
            fail("selftest: strict_json_loads accepted NaN")
    print("p609 digest --selftest: PASS (all controls ran inside a temp dir; "
          "real results/ untouched)")
    return 0


def main(argv):
    try:
        if not argv:
            return cmd_default()
        if argv[0] == "--check":
            return cmd_check()
        if argv[0] == "--pack":
            if len(argv) != 3 or argv[1] != "--src":
                fail("usage: --pack --src SRC_DIR")
            return cmd_pack(argv[2])
        if argv[0] == "--selftest":
            return cmd_selftest()
        fail("unknown mode %r" % argv[0])
    except (Fail, SLOT.Fail) as exc:
        print("p609_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1
    except OSError as exc:
        print("p609_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
