#!/usr/bin/env python3
"""P419 slot extraction self-test on REAL saved P410/P381 records (DRAFT).

This is NOT a measurement: it verifies the WHOLE actual capture pipeline of
`docs/perf/p419/p419_slot.yml` —

    grep -a '^{' one.out          # take the JSON record from judge stdout
    | sed "s/^{/{\"rep\":N,/"     # inject the rep field
    | jq -e '<capture gate>'      # VALIDATE (verdict to /dev/null, never appended)
    >> raw.jsonl                  # append THE RECORD ITSELF

— end to end on saved REAL records, using the actual grep/sed/jq binaries
(no Python simulation of the stages; Python only materializes the .gz
records into a simulated judge stdout file, drives the subprocesses, and
independently derives the expected output for byte comparison). The gate
exercised here is the slot's GENERIC record-shape gate; the per-arm
`binary_mode` pinning of the slot (`jq --arg mode`) is validated at the
validator level below, together with the build identity itself.

Real sources used (read-only):
- docs/perf/p410/results/timing-realloc_x2_warm-48498280226/raw.jsonl.gz
  (actual P410 warm-x2 run; arms sefer/sefer_rmmin1/sefer_rm1/mi, records
  carry root ns_per_op/peak_rss/checksum/ops + realloc_counters.realloc_wall_ns)
- docs/perf/p381/results/wild/raw.jsonl (arms sefer/sefer_cache*/mi; NO
  realloc_counters block — the P419 capture gate must reject it, fail closed)

Expected outcomes:
1. A real P410 record passes the P419 GENERIC capture gate (positive
   ns_per_op/peak_rss/ops + realloc_counters object) and is appended
   byte-identically to the sed-derived expectation (rep injected, verdict
   discarded).
2. A real P381 record FAILS the same gate (no realloc_counters) — fail
   closed, nothing appended.
3. The appended P410 records do NOT qualify under the P419 two-binary /
   four-arm validator, and the reported reason is the MISSING REQUIRED ARM
   (`sefer_carve0` / `sefer_carve1` never arrive), not merely a record-count
   mismatch — the validator checks required-arm coverage BEFORE the count.
4. A P419-schema DERIVED fixture (real P410 record relabeled to the
   two-binary/four-arm schema with derived carve_first_counters and
   requested/resolved readback fields, clearly marked as derived — no
   measurement claim) passes the P419 validator and drives the reducer end
   to end.
5. Negative cases fail closed: zero activation blocks on a small scenario;
   a requested/resolved carve_first readback mismatch; a wrong
   binary_mode/build identity; a checksum that diverges across the four
   required arms of one repetition.

Run: python -B -I docs/perf/p419/p419_slot_extraction_selftest.py
Exit code 0 iff all expected outcomes hold.
"""

import gzip
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))

P410_GZ = os.path.join(REPO, "docs/perf/p410/results/timing-realloc_x2_warm-48498280226/raw.jsonl.gz")
P381_RAW = os.path.join(REPO, "docs/perf/p381/results/wild/raw.jsonl")
VALIDATOR = os.path.join(HERE, "p419_slot_validator.py")
REDUCER = os.path.join(HERE, "p419_slot_reducer.py")

REP = 7
# The P419 slot's GENERIC capture jq gate (verdict ALWAYS to /dev/null).
JQ_GATE = '(.ns_per_op|type)=="number" and .ns_per_op>0 and ((.peak_rss|type)=="number") and .peak_rss>0 and ((.realloc_counters|type)=="object")'

# The P419 §6 two-binary/four-arm required arms (binary_mode, arm) and the
# requested carve_first readback the judge prints for each.
ARMS = [
    ("feature_off", "sefer", None),
    ("feature_on", "sefer_carve0", False),
    ("feature_on", "sefer_carve1", True),
    ("feature_on", "mi", None),
]

log = []


def say(s=""):
    print(s)
    log.append(s)


def run(cmd, stdin=None):
    say(f"$ {cmd if isinstance(cmd, str) else ' '.join(cmd)}")
    p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, shell=isinstance(cmd, str))
    if p.stdout:
        say(p.stdout.rstrip())
    if p.stderr:
        say(f"[stderr] {p.stderr.rstrip()}")
    return p


def pipe_pipeline(out_path, rep, sedprog):
    """The slot pipeline, stage by stage, NO shell: grep -> sed -> jq -> text.
    Returns (rc, record_text, stderr). The jq VERDICT is discarded here
    exactly as the slot discards it to /dev/null; only the record returns.
    The sed program lives in a file (`sed -f`) because Windows argument
    quoting mangles the inline `s/^{/{"rep":N,/` expression."""
    g = subprocess.run(["grep", "-a", "^{", out_path], capture_output=True, text=True)
    if g.returncode != 0:
        return g.returncode, "", g.stderr
    s = subprocess.run(["sed", "-f", sedprog],
                       input=g.stdout, capture_output=True, text=True)
    if s.returncode != 0:
        return s.returncode, "", s.stderr
    j = subprocess.run(["jq", "-e", JQ_GATE], input=s.stdout,
                       capture_output=True, text=True)
    return j.returncode, s.stdout, j.stderr


def readback_fields(requested):
    """Derived judge readback fields for a fixture arm (NOT measured)."""
    if requested is None:
        return {"carve_first_requested": None, "carve_first_resolved": None,
                "carve_first_readback_scope": "not_applicable_binary_or_arm"}
    return {"carve_first_requested": requested, "carve_first_resolved": requested}


def main():
    say("# P419 extraction self-test transcript (no measurements; saved real records only)")
    say("# date: 2026-12-10, worktree: p420-carve-first-flag-20261210")
    say("# schema: P419 §6 two-binary/four-arm (feature_off sefer / feature_on "
        "sefer_carve0 / feature_on sefer_carve1 / feature_on mi)")
    ok = True

    # Materialize simulated judge stdout files from REAL saved records.
    with tempfile.TemporaryDirectory() as td:
        p410_out = os.path.join(td, "one-p410.out")
        p381_out = os.path.join(td, "one-p381.out")
        rec410 = gzip.open(P410_GZ, "rt", encoding="utf-8").readline().strip()
        # The saved P410 record already carries the rep its own capture
        # pipeline injected; the judge stdout does NOT carry rep. Derive the
        # judge-stdout shape by stripping that injected key (verified prefix).
        assert rec410.startswith('{"rep":1,'), "unexpected P410 record shape"
        rec410_judge = rec410.replace('{"rep":1,', '{', 1)
        rec381 = open(P381_RAW, encoding="utf-8").readline().strip()
        for path, rec in ((p410_out, "RESULT ... (not JSON)\n" + rec410_judge + "\n"),
                          (p381_out, "RESULT ... (not JSON)\n" + rec381 + "\n")):
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(rec)
        r = json.loads(rec410_judge)
        say(f"# source P410 record: rep={r.get('rep')} scenario={r.get('scenario')} "
            f"arm={r.get('arm')} ns_per_op={r.get('ns_per_op')} peak_rss={r.get('peak_rss')} "
            f"realloc_wall_ns={r['realloc_counters']['realloc_wall_ns']}")
        r = json.loads(rec381)
        say(f"# source P381 record: rep={r.get('rep')} scenario={r.get('scenario')} "
            f"arm={r.get('arm')} realloc_counters present: {'realloc_counters' in r}")

        # --- Stage pipeline on the REAL P410 record (expect: appended) ---
        raw = os.path.join(td, "raw-p410.jsonl")
        say(f"\n## Stage 1: grep -> sed -> jq -> append, real P410 record, rep={REP}")
        # count JSON objects first (slot does grep -ac)
        p = run(f'grep -ac "^{{" "{p410_out}"')
        if p.stdout.strip() != "1":
            say("FAIL: expected exactly 1 JSON object"); ok = False
        # sed injection -> jq gate (verdict discarded) -> append record
        sedprog = os.path.join(td, "inject.sed")
        open(sedprog, "w", encoding="utf-8", newline="\n").write(
            's/^{' + f'/{{"rep":{REP},/')  # exact slot sed expression, rep=7
        rc, rec, err = pipe_pipeline(p410_out, REP, sedprog)
        say(f"$ grep -a '^{{' one-p410.out | sed \"s/^{{/{{\\\"rep\\\":{REP},/\" | jq -e '<gate>'   # verdict >/dev/null")
        if rc != 0:
            say(f"FAIL: jq gate rejected the real P410 record (rc={rc}: {err.strip()})"); ok = False
        else:
            say("[jq gate passed; verdict discarded]")
            rec = subprocess.run(["sed", "-f", sedprog],
                                 input=subprocess.run(["grep", "-a", "^{", p410_out],
                                                      capture_output=True, text=True).stdout,
                                 capture_output=True, text=True).stdout
            with open(raw, "a", encoding="utf-8", newline="\n") as f:
                f.write(rec if rec.endswith("\n") else rec + "\n")
            say(f"[RECORD appended to {os.path.basename(raw)}]")
            # Independent derivation: the pipeline injects `"rep":N,` right
            # after the opening brace of the judge record — textually exact.
            expected = '{' + f'"rep":{REP},' + rec410_judge[1:] + "\n"
            got = open(raw, encoding="utf-8").read()
            if got == expected:
                say("[byte-compare vs independent Python derivation: IDENTICAL]")
            else:
                i = next((i for i, (a, b) in enumerate(zip(got, expected)) if a != b), min(len(got), len(expected)))
                say(f"FAIL: appended record differs from independent derivation "
                    f"(first diff at {i}: got {got[max(0, i-30):i+30]!r} vs exp {expected[max(0, i-30):i+30]!r})")
                ok = False
        # Validate the verdict truly never landed in the raw file.
        lines = open(raw, encoding="utf-8").read().splitlines()
        if len(lines) == 1 and json.loads(lines[0]).get("rep") == REP and "true" != lines[0].strip():
            say("[raw file contains exactly the record, never the jq verdict]")
        else:
            say("FAIL: raw file shape wrong"); ok = False

        # --- Stage 2: same pipeline on a real P381 record (expect: rejected) ---
        say(f"\n## Stage 2: same pipeline, real P381 record (expect fail-closed rejection)")
        rc, _, err = pipe_pipeline(p381_out, REP, sedprog)
        say(f"$ grep -a '^{{' one-p381.out | sed ... | jq -e '<gate>'   # verdict >/dev/null   -> rc={rc}")
        if rc == 0:
            say("FAIL: P381 record must be rejected by the P419 capture gate"); ok = False
        else:
            say(f"[jq gate rejected P381 record as expected: {err.strip()}]")
            raw381 = os.path.join(td, "raw-p381.jsonl")
            open(raw381, "w").close()
            say("[nothing appended — fail closed]")

        # --- Stage 3: P419 validator on appended real P410 records ---
        # Two relabeled records with VALID (binary_mode, arm) pairs so the
        # validator reaches the REQUIRED-ARM coverage check: the reason must
        # be the missing required arms (feature_on sefer_carve0 /
        # sefer_carve1), not a bare record-count mismatch.
        say("\n## Stage 3: P419 validator on appended real P410 records relabeled to valid "
            "P419 arm pairs (expect FAIL: missing required arm, NOT a count reason)")
        base = json.loads(lines[0])
        base["scenario"] = "wild"
        base["rep"] = 1
        a = dict(base); a["arm"] = "sefer"; a["binary_mode"] = "feature_off"; a.update(readback_fields(None))
        b = dict(base); b["arm"] = "mi"; b["binary_mode"] = "feature_on"; b.update(readback_fields(None))
        rel2 = os.path.join(td, "one-relabeled.jsonl")
        open(rel2, "w", encoding="utf-8", newline="\n").write(
            json.dumps(a, separators=(",", ":")) + "\n" +
            json.dumps(b, separators=(",", ":")) + "\n")
        p = run([sys.executable, "-B", "-I", VALIDATOR, rel2, "wild", "small", "1"])
        if p.returncode == 0:
            say("FAIL: P410 records must not pass the P419 validator"); ok = False
        elif "missing required arm" in p.stderr and "sefer_carve0" in p.stderr:
            say("[correctly failed closed with the MISSING REQUIRED ARM reason "
                "(feature_on sefer_carve0 / sefer_carve1 never arrive) — not a count reason]")
        else:
            say(f"FAIL: expected the missing-required-arm reason, got: {p.stderr.strip()}"); ok = False

        # --- Stage 4: P419 validator positive path on a DERIVED 4-arm fixture ---
        say("\n## Stage 4: P419 validator + reducer on a DERIVED two-binary/four-arm fixture "
            "(real P410 record relabeled; carve block + readback derived, NOT measured)")
        derived = json.loads(rec410)
        derived["rep"] = 1
        derived["scenario"] = "wild"
        derived["carve_first_counters"] = {
            "carve_first_attempts": 0, "carve_first_issues": 0,
            "carve_first_blocks_before_first_discovery": 1,
            "carve_first_rescue_fallbacks": 0, "carve_first_rollbacks": 0,
            "carve_first_config_conflicts": 0,
            "carve_first_counter_scope": "process_wide_delta_window_timer_start_to_stop",
            "carve_first_instrumentation": "bench_internals_on_times_include_overhead",
        }
        fixture = os.path.join(td, "raw-p419-derived.jsonl")
        with open(fixture, "w", encoding="utf-8", newline="\n") as f:
            for rep in range(1, 13):
                for mode, arm, requested in ARMS:
                    d = dict(derived)
                    d["rep"] = rep
                    d["arm"] = arm
                    d["binary_mode"] = mode
                    d.update(readback_fields(requested))
                    if (mode, arm) != ("feature_on", "sefer_carve1"):
                        d.pop("carve_first_counters", None)
                    f.write(json.dumps(d, separators=(",", ":"), ensure_ascii=False) + "\n")
        p = run([sys.executable, "-B", "-I", VALIDATOR, fixture, "wild", "small", "12"])
        if p.returncode != 0:
            say("FAIL: derived 4-arm P419 fixture must pass the validator"); ok = False
        summ = os.path.join(td, "p419_summary.md")
        p = run([sys.executable, "-B", "-I", REDUCER, fixture, summ, "wild"])
        if p.returncode != 0:
            say("FAIL: reducer failed on derived 4-arm fixture"); ok = False

        # --- Stage 5: activation oracle negative (blocks delta 0, small) ---
        bad = os.path.join(td, "raw-p419-zeroblocks.jsonl")
        txt = open(fixture, encoding="utf-8").read().replace(
            '"carve_first_blocks_before_first_discovery":1',
            '"carve_first_blocks_before_first_discovery":0')
        open(bad, "w", encoding="utf-8", newline="\n").write(txt)
        say("\n## Stage 5: activation oracle negative (blocks delta 0 on small scenario)")
        p = run([sys.executable, "-B", "-I", VALIDATOR, bad, "wild", "small", "12"])
        if p.returncode == 0:
            say("FAIL: zero blocks delta must fail the small-scenario oracle"); ok = False
        else:
            say("[correctly failed closed on zero carve_first_blocks_before_first_discovery]")

        # --- Stage 6: requested/resolved readback mismatch (fail closed) ---
        mismatch = os.path.join(td, "raw-p419-mismatch.jsonl")
        txt = open(fixture, encoding="utf-8").read().replace(
            '"carve_first_requested":true,"carve_first_resolved":true',
            '"carve_first_requested":true,"carve_first_resolved":false')
        open(mismatch, "w", encoding="utf-8", newline="\n").write(txt)
        say("\n## Stage 6: requested/resolved readback mismatch "
            "(sefer_carve1 requested true, resolved false)")
        p = run([sys.executable, "-B", "-I", VALIDATOR, mismatch, "wild", "small", "12"])
        if p.returncode == 0:
            say("FAIL: requested/resolved mismatch must fail closed"); ok = False
        else:
            say("[correctly failed closed on requested/resolved mismatch]")

        # --- Stage 7: wrong build identity (fail closed) ---
        wrongmode = os.path.join(td, "raw-p419-wrongmode.jsonl")
        with open(wrongmode, "w", encoding="utf-8", newline="\n") as f:
            for ln in open(fixture, encoding="utf-8"):
                d = json.loads(ln)
                if d["rep"] == 1 and d["arm"] == "sefer_carve0":
                    d["binary_mode"] = "feature_off"  # sefer_carve0 exists ONLY feature-on
                f.write(json.dumps(d, separators=(",", ":"), ensure_ascii=False) + "\n")
        say("\n## Stage 7: wrong build identity "
            "(sefer_carve0 record claims binary_mode=feature_off)")
        p = run([sys.executable, "-B", "-I", VALIDATOR, wrongmode, "wild", "small", "12"])
        if p.returncode == 0:
            say("FAIL: a (feature_off, sefer_carve0) pair must not be a required arm"); ok = False
        else:
            say("[correctly failed closed on the wrong binary_mode/arm pair]")

        # --- Stage 8: checksum mismatch across the four arms (fail closed) ---
        badck = os.path.join(td, "raw-p419-badchecksum.jsonl")
        txt = open(fixture, encoding="utf-8").read()
        marker = '"checksum":'
        first_ck = txt[txt.index(marker) + len(marker):].lstrip().split(",")[0].strip('"')
        lines_out = []
        for ln in txt.splitlines():
            d = json.loads(ln)
            # Diverge ONE arm of ONE repetition (the mi control of rep 1).
            if d["rep"] == 1 and d["arm"] == "mi":
                d["checksum"] = first_ck + "-divergent"
            lines_out.append(json.dumps(d, separators=(",", ":"), ensure_ascii=False))
        open(badck, "w", encoding="utf-8", newline="\n").write("\n".join(lines_out) + "\n")
        say("\n## Stage 8: checksum mismatch across the four required arms "
            "(rep 1 mi carries a divergent checksum)")
        p = run([sys.executable, "-B", "-I", VALIDATOR, badck, "wild", "small", "12"])
        if p.returncode == 0:
            say("FAIL: a checksum diverging across the four arms of one repetition must fail closed"); ok = False
        elif "checksum must be identical" in p.stderr and "rep=1" in p.stderr:
            say("[correctly failed closed on the cross-arm checksum mismatch for rep=1]")
        else:
            say(f"FAIL: expected the checksum-consistency reason, got: {p.stderr.strip()}"); ok = False

    say("\nSELFTEST " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    rc = main()
    # Persist the transcript next to the self-test (documents the actual commands/output).
    with open(os.path.join(HERE, "p419_slot_extraction_selftest.log.md"), "w",
              encoding="utf-8", newline="\n") as f:
        f.write("\n".join(log) + "\n")
    sys.exit(rc)
