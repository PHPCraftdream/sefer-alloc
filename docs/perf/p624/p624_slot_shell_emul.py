#!/usr/bin/env python3
"""P624 slot collection emulator (task #547; adapted from P617, P610/P615).

Runs the REAL `run: |` shell blocks of `.github/workflows/p624_slot.yml`
(extracted from the yml text, never retyped) under a real bash against a
synthetic, cargo-free STUB judge, covering both jobs/scenarios
(`realloc_x2_warm` and `realloc_x2_warm_repeat`): 80 reps x 5 arms = 400 raw
files/order lines per scenario, the RESULT-preamble raw-file contract
(p610.parse_raw), block-local positions 1..5, the ABBA order.txt block
journal, identity by basename, and the shell-quoted reduce of each scenario.
A combined `p624_slot_tools.py reduce --both` run must report INSUFFICIENT
DATA (2 tasks < n_min=3) and no OUTCOME X/Y/Z'/D. Fail-closed negatives:
malformed RESULT preamble, two JSON lines, corrupted order.txt block
journal, and an undefined O5r machine class. Everything runs in a sandbox
OUTSIDE the repo (system temp); no cargo, no network, no repo writes.

Usage:  python -B -I -X utf8 docs/perf/p624/p624_slot_shell_emul.py
        (or via `p624_slot_tools.py --emul`). Optional env P624_EMUL_KEEP=1
        keeps the sandbox; P624_EMUL_BASH overrides bash.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
YML = os.path.join(REPO, ".github", "workflows", "p624_slot.yml")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import p624_slot_core as core  # noqa: E402
import p624_slot_fixtures as fixtures  # noqa: E402

SCENARIOS = core.TIMING_SCENARIOS
ARMS = core.ARMS
REPS = core.REPS
CLASS_9V74 = core.P609_WARM_CLASS
MODULE_DIRS = ("p454", "p608", "p609", "p610", "p624")
MODULE_FILES = {
    "p454": ("p454_slot_tools.py",),
    "p608": ("p608_slot_tools.py",),
    "p609": ("p609_slot_tools.py",),
    "p610": ("p610_slot_tools.py",),
    "p624": (
        "p624_order_audit.py", "p624_slot_core.py", "p624_slot_analysis.py",
        "p624_strata.py", "p624_slot_fixtures.py", "p624_slot_tools.py",
        "p624_slot_shell_emul.py",
    ),
}
STEP_O5R = "Record machine class (O5r; first step, before build/measurement; fail-closed only if class undefined)"
STEP_SOURCE = "Source identity and O5r class (fail-closed only on undefined/unparsed class)"
STEP_BUILD = "Build the four process-isolated arm binaries once"
STEP_SMOKE = "Smoke every arm (strict JSON, fail closed; one process per launch)"
STEP_ROTATE = "Paired rotation (80 reps x 5 ABBA-ordered arms; one fresh process per launch; seed == rep * 7 + 3)"
STEP_COLLECT = "Normalize collect"
STEP_VALIDATE = "Validate records (v2 schema, O1-O4 oracles, fail closed)"
STEP_SELFTEST = "Reducer selftest"
STEP_REDUCE = "Reduce (ratios, fault/CPU, oracles, control anchor, split S)"
STEP_IDENTITY = "Identity oracle (post-dispatch VOID check, basename)"
P624_EXAMPLES = (
    "p624_global_allocator_sefer", "p624_global_allocator_sefer_rmmin1",
    "p624_global_allocator_sefer_hpbmin1", "p624_global_allocator_sefer_b4m",
    "p624_global_allocator_sefer_rmmin1_b4m", "p624_global_allocator_sefer_hpbmin1_b4m",
    "p624_global_allocator_mimalloc",
)
STUB = r'''
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
scenario, arm, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
with open(os.path.join(here, f"stub_{scenario}.json"), encoding="utf-8") as fh:
    table = json.load(fh)
rec = table[f"{seed}|{arm}"]
rec.pop("rep", None)
if scenario == "realloc_x2_warm_repeat":
    sys.stdout.write("RESULT stub=true\nRESULT fake_judge=true\n")
sys.stdout.write(json.dumps(rec, separators=(",", ":"), sort_keys=True) + "\n")
'''


def step_block(yml_path, step_name):
    lines = open(yml_path, encoding="utf-8").read().splitlines()
    hit = None
    marker = "- name: " + step_name
    for i, ln in enumerate(lines):
        if ln.strip() == marker:
            hit = i
            break
    assert hit is not None, "yml: step not found: " + step_name
    j = hit
    while "run: |" not in lines[j]:
        j += 1
    indent = None
    k = j + 1
    while indent is None:
        if lines[k].strip():
            indent = len(lines[k]) - len(lines[k].lstrip())
        k += 1
    body = []
    for ln in lines[j + 1:]:
        if ln.strip() and (len(ln) - len(ln.lstrip())) < indent:
            break
        body.append(ln[indent:] if len(ln) > indent else "")
    while body and not body[-1].strip():
        body.pop()
    return body


def static_checks():
    yml_text = open(YML, encoding="utf-8").read()
    first_name = next(ln.strip() for ln in yml_text.splitlines() if ln.strip().startswith("- name:"))
    assert first_name == "- name: " + STEP_O5R, "first named step is not the O5r recording step"
    o5r = "\n".join(step_block(YML, STEP_O5R))
    for token in ("cpu_model", "cpu_vcpus", "cpu_flags", "cpu_microcode", "kernel",
                  "THP enabled", "THP defrag", "NUMA", "runner_image", "machine.txt"):
        assert token in o5r, "O5r block missing " + token
    source = "\n".join(step_block(YML, STEP_SOURCE))
    assert "p624_slot_tools.py machine" in source
    assert "production internals bench-internals" in source
    build = "\n".join(step_block(YML, STEP_BUILD))
    for name in P624_EXAMPLES + ("production internals bench-internals", "CARGO_TARGET_DIR"):
        assert name in build, "build block missing " + name
    smoke = "\n".join(step_block(YML, STEP_SMOKE))
    assert 'schema == "p617-global-allocator-record"' in smoke
    assert "schema_version == 2" in smoke
    launch = "\n".join(step_block(YML, STEP_ROTATE))
    for token in ("rep * 7 + 3", "((rep - 1) / 2) % 5", "(shift + 4 - k) % 5",
                  "pos=$((k + 1))", "printf 'timing\\t%s\\t%s\\t%s\\n'",
                  "timing_${SCENARIO}_${label}_rep${rep}", ".status"):
        assert token in launch, "rotation block missing " + token
    assert "(rep + si + k) % 5" not in launch, "P617 rotation formula present in P624 rotation"
    collect = "\n".join(step_block(YML, STEP_COLLECT))
    assert 'p624_slot_tools.py collect "$SCENARIO" "$OUT"' in collect
    validate = "\n".join(step_block(YML, STEP_VALIDATE))
    assert 'p624_slot_tools.py validate "$OUT/raw.jsonl" "$SCENARIO" timing "$REPS"' in validate
    selftest = "\n".join(step_block(YML, STEP_SELFTEST))
    assert "p624_slot_tools.py --selftest" in selftest
    reduce_block = "\n".join(step_block(YML, STEP_REDUCE))
    assert 'p624_slot_tools.py reduce "$OUT/raw.jsonl" "$SCENARIO" timing "$REPS"' in reduce_block
    ident = "\n".join(step_block(YML, STEP_IDENTITY))
    assert 'p624_slot_tools.py identity "$OUT" "$SCENARIO"' in ident
    print(
        "PASS yml static checks: O5r machine fields, machine class parse, 7 p624 binaries, "
        "raw contract, ABBA block-local positions 1..5, collect/validate/reduce/identity"
    )


def write_sandbox(root):
    repo = os.path.join(root, "repo")
    for d in MODULE_DIRS:
        os.makedirs(os.path.join(repo, "docs", "perf", d))
        for name in MODULE_FILES[d]:
            shutil.copyfile(
                os.path.join(REPO, "docs", "perf", d, name),
                os.path.join(repo, "docs", "perf", d, name),
            )
    shutil.copytree(
        os.path.join(HERE, "fixtures"),
        os.path.join(repo, "docs", "perf", "p624", "fixtures"),
    )
    wf_dir = os.path.join(repo, ".github", "workflows")
    os.makedirs(wf_dir)
    shutil.copyfile(YML, os.path.join(wf_dir, "p624_slot.yml"))
    for scenario in SCENARIOS:
        out = os.path.join(repo, "target", "p624_" + scenario)
        os.makedirs(os.path.join(out, "bin"))
        with open(os.path.join(out, "stub.py"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(STUB)
        records = fixtures._synthetic_series(
            scenario, REPS, kt_fn=fixtures.kt_const(16),
            pid_base=30000 if scenario == SCENARIOS[1] else 10000,
        )
        table = {f"{rec['seed']}|{rec['arm']}": rec for rec in records}
        with open(os.path.join(out, f"stub_{scenario}.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(table, fh, separators=(",", ":"), sort_keys=True)
        with open(os.path.join(out, "host.txt"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(f"emul-host-{scenario}\n")
        with open(os.path.join(out, "machine.txt"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(fixtures.machine_text(scenario, CLASS_9V74, seed=1000, repeat="1"))
        with open(os.path.join(out, "bin.sha256"), "w", encoding="utf-8", newline="\n") as fh:
            for i, name in enumerate(("sefer", "sefer_rmmin1", "sefer_hpbmin1", "mimalloc")):
                fh.write(f"{str(i + 1) * 64}  target/p624_{scenario}/bin/{name}\n")
    return repo


def write_shims(root, repo):
    py = sys.executable.replace("\\", "/")
    bin_ = os.path.join(root, "shims")
    os.makedirs(bin_)
    for name in ("python3", "python"):
        shim = os.path.join(bin_, name)
        with open(shim, "w", encoding="utf-8", newline="\n") as fh:
            fh.write('#!/bin/sh\nexec "%s" "$@"\n' % py)
        os.chmod(shim, 0o755)
    for scenario in SCENARIOS:
        out = os.path.join(repo, "target", "p624_" + scenario)
        stubpy = os.path.join(out, "stub.py").replace("\\", "/")
        for name in ("sefer", "sefer_rmmin1", "sefer_hpbmin1", "mimalloc"):
            exe = os.path.join(out, "bin", name)
            with open(exe, "w", encoding="utf-8", newline="\n") as fh:
                fh.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (py, stubpy))
            os.chmod(exe, 0o755)
    return bin_


def _msys(path):
    path = os.path.abspath(path).replace("\\", "/")
    if len(path) > 2 and path[1] == ":":
        return "/" + path[0].lower() + path[2:]
    return path


def _bash():
    cand = os.environ.get("P624_EMUL_BASH")
    cands = [cand] if cand else []
    for sub in (r"Git\usr\bin\bash.exe", r"Git\bin\bash.exe"):
        cands.append(os.path.join(os.environ.get("ProgramFiles", ""), sub))
    cands.append("bash")
    for c in cands:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return shutil.which(c) or c
    raise AssertionError("no bash found for the emulator")


def run_step(step, repo, bin_, home, out, scenario):
    block = step_block(YML, step)
    script = os.path.join(repo, "emul_%s.sh" % re.sub(r"\W+", "_", step)[:40])
    with open(script, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(
            'set -euo pipefail\nexport PATH="%s:$PATH"\nexport HOME="%s"\ncd "%s"\n'
            'export OUT="%s"\nexport SCENARIO="%s"\nexport REPS="80"\n'
            'export DISPATCH_SEED="1000"\nexport REPEAT_INDEX="1"\n%s\n'
            % (
                _msys(bin_), _msys(home), repo.replace("\\", "/"),
                _msys(out), scenario, "\n".join(block),
            )
        )
    return subprocess.run(
        [_bash(), os.path.abspath(script)], capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=3600,
    )


def emul():
    static_checks()
    root = tempfile.mkdtemp(prefix="p624_emul_")
    try:
        repo = write_sandbox(root)
        bin_ = write_shims(root, repo)
        home = os.path.join(root, "home")
        os.makedirs(home)
        for scenario in SCENARIOS:
            out = os.path.join(repo, "target", "p624_" + scenario)
            for step in (
                STEP_ROTATE, STEP_COLLECT, STEP_VALIDATE, STEP_IDENTITY, STEP_REDUCE,
            ):
                p = run_step(step, repo, bin_, home, out, scenario)
                assert p.returncode == 0, (
                    "step failed: %s scenario=%s rc=%d\n%s\n%s"
                    % (step, scenario, p.returncode, p.stdout[-1500:], p.stderr[-4000:])
                )
            rows = [
                json.loads(line)
                for line in open(os.path.join(out, "raw.jsonl"), encoding="utf-8")
            ]
            assert len(rows) == REPS * len(ARMS), (scenario, len(rows))
            order = open(os.path.join(out, "order.txt"), encoding="utf-8").read().splitlines()
            assert len(order) == REPS * len(ARMS), (scenario, len(order))
            for idx, line in enumerate(order):
                rep = idx // len(ARMS) + 1
                pos = idx % len(ARMS) + 1
                fields = line.split("\t")
                assert fields[0] == "timing" and fields[1] == str(rep) and fields[2] == str(pos), line
                want = core.order_for(rep)[pos - 1]
                assert fields[3] == want, (line, want)
            reducer = open(os.path.join(out, "reducer.txt"), encoding="utf-8").read()
            assert "P624 job summary" in reducer and "Fault/CPU tables" in reducer, reducer[:500]
            assert "CPU class (O5r, normalized): `%s`" % CLASS_9V74 in reducer, reducer[:500]
            validation = open(
                os.path.join(out, "p624_validation.txt"), encoding="utf-8"
            ).read()
            assert "p624 validation ok:" in validation and CLASS_9V74 in validation, validation[:500]
            print("PASS %s: %d launches -> collect -> validate -> identity -> reduce rc=0"
                  % (scenario, REPS * len(ARMS)))

        warm_out = os.path.join(repo, "target", "p624_" + SCENARIOS[0])
        repeat_out = os.path.join(repo, "target", "p624_" + SCENARIOS[1])
        both = subprocess.run(
            [sys.executable, "-B", "-I", "-X", "utf8",
             os.path.join(repo, "docs", "perf", "p624", "p624_slot_tools.py"),
             "reduce", "--both", os.path.join(warm_out, "raw.jsonl"),
             os.path.join(repeat_out, "raw.jsonl"), str(REPS)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=repo, timeout=600,
        )
        assert both.returncode == 0, both.stdout[-1500:] + both.stderr[-2000:]
        assert "OUTCOME: INSUFFICIENT DATA" in both.stdout, both.stdout[-1500:]
        for token in ("OUTCOME: X", "OUTCOME: Y", "OUTCOME: Z'", "OUTCOME: D"):
            assert token not in both.stdout, token
        print("PASS combined reduce --both: OUTCOME: INSUFFICIENT DATA (no class letter)")

        scenario = SCENARIOS[0]
        out = warm_out

        def negative(mutate, why):
            mutate(out)
            p = run_step(STEP_COLLECT, repo, bin_, home, out, scenario)
            assert p.returncode != 0, why + ": collect accepted bad input"
            print("PASS negative (%s): collect failed closed" % why)

        def bad_preamble(out_dir):
            path = os.path.join(out_dir, "timing_%s_sefer_rep1.stdout" % scenario)
            text = open(path, encoding="utf-8").read()
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("RESULT broken\n" + text)

        negative(bad_preamble, "malformed RESULT preamble")
        p = run_step(STEP_ROTATE, repo, bin_, home, out, scenario)
        assert p.returncode == 0, p.stderr[-2000:]

        def two_json(out_dir):
            path = os.path.join(out_dir, "timing_%s_mi_rep1.stdout" % scenario)
            with open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write('{"second": true}\n')

        negative(two_json, "two JSON lines")
        p = run_step(STEP_ROTATE, repo, bin_, home, out, scenario)
        assert p.returncode == 0, p.stderr[-2000:]

        def corrupt_block(out_dir):
            path = os.path.join(out_dir, "order.txt")
            lines = open(path, encoding="utf-8").read().splitlines()
            lines[5] = "timing\t1\t7\tmi"
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(line + "\n" for line in lines))

        negative(corrupt_block, "corrupted order.txt block journal")
        p = run_step(STEP_ROTATE, repo, bin_, home, out, scenario)
        assert p.returncode == 0, p.stderr[-2000:]

        def blank_class(out_dir):
            with open(os.path.join(out_dir, "machine.txt"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(fixtures.machine_text(scenario, None))

        negative(blank_class, "undefined O5r machine class")
        print("P624 collection emulator OK")
        return 0
    finally:
        if os.environ.get("P624_EMUL_KEEP") != "1":
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(emul())
