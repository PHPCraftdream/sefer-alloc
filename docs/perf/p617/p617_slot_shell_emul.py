#!/usr/bin/env python3
"""P617 slot collection emulator (the P610/P615 pattern; task #539).

Runs the REAL `run: |` shell blocks of `p617_slot.yml` (extracted from the
yml text, never retyped) under a real bash against a synthetic, cargo-free
STUB judge, covering both jobs/scenarios (`realloc_x2_warm` and
`realloc_x2_warm_repeat`): 80 reps x 5 arms = 400 raw files/order lines per
scenario, the RESULT-preamble raw-file contract (p610.parse_raw: zero or more
`RESULT key=value` lines + EXACTLY ONE final JSON record), block-local
positions 1..5, the order.txt block journal, identity by basename, the
shell-quoted reduce of each scenario, and a combined `reduce --both` run.
Fail-closed negatives: a malformed RESULT preamble line, a second JSON line,
and a corrupted order.txt block journal. Everything runs in a sandbox
directory OUTSIDE the repo (system temp); no cargo, no network, no repo
writes.

Usage:  python -B -I -X utf8 docs/perf/p617/p617_slot_shell_emul.py
        (or via `p617_slot_tools.py --emul`). Optional env P617_EMUL_KEEP=1
        keeps the sandbox.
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
YML = os.path.join(HERE, "p617_slot.yml")
TOOLS = os.path.join(HERE, "p617_slot_tools.py")
sys.path.insert(0, HERE)
import p617_slot_tools as tools  # noqa: E402

SCENARIOS = tools.TIMING_SCENARIOS
ARMS = tools.ARMS
REPS = tools.REPS
MODULE_DIRS = ("p454", "p608", "p609", "p610", "p617")
MODULE_FILES = {
    "p454": ("p454_slot_tools.py",),
    "p608": ("p608_slot_tools.py",),
    "p609": ("p609_slot_tools.py",),
    "p610": ("p610_slot_tools.py",),
    "p617": ("p617_slot_tools.py", "p617_slot.yml"),
}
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
    build = "\n".join(step_block(YML, "Build the four process-isolated arm binaries once"))
    for name in (
        "p617_global_allocator_sefer",
        "p617_global_allocator_sefer_rmmin1",
        "p617_global_allocator_sefer_hpbmin1",
        "p617_global_allocator_sefer_b4m",
        "p617_global_allocator_sefer_rmmin1_b4m",
        "p617_global_allocator_sefer_hpbmin1_b4m",
        "p617_global_allocator_mimalloc",
        "production internals bench-internals",
        "CARGO_TARGET_DIR",
    ):
        assert name in build, "build block missing " + name
    smoke = "\n".join(step_block(YML, "Smoke every arm (strict JSON, fail closed; one process per launch)"))
    assert 'schema == "p617-global-allocator-record"' in smoke
    assert 'schema_version == 2' in smoke
    launch = "\n".join(step_block(
        YML, "Paired rotation (80 reps x 5 arms; one fresh process per launch; seed == rep * 7 + 3)"
    ))
    assert "rep * 7 + 3" in launch
    assert "(rep + si + k) % 5" in launch
    assert "pos=$((k + 1))" in launch
    assert "printf 'timing\\t%s\\t%s\\t%s\\n'" in launch
    assert "timing_${SCENARIO}_${label}_rep${rep}" in launch
    assert ".status" in launch
    collect = "\n".join(step_block(YML, "Normalize collect"))
    assert 'p617_slot_tools.py collect "$SCENARIO" "$OUT"' in collect
    ident = "\n".join(step_block(YML, "Identity oracle (post-dispatch VOID check, basename)"))
    assert 'p617_slot_tools.py identity "$OUT" "$SCENARIO"' in ident
    reduce_block = "\n".join(step_block(YML, "Reduce (ratios, fault/CPU, oracles, control anchor, split S)"))
    assert 'p617_slot_tools.py reduce "$OUT/raw.jsonl" "$SCENARIO" timing "$REPS"' in reduce_block
    assert "WJ_" not in "\n".join(step_block(YML, "Paired rotation (80 reps x 5 arms; one fresh process per launch; seed == rep * 7 + 3)"))
    assert not re.search(r"^export (WJ_|G1_)", launch, re.M)
    print("PASS yml static checks: build 7 binaries, raw contract, block-local positions 1..5, order.txt, collect/reduce/identity")


def write_sandbox(root):
    repo = os.path.join(root, "repo")
    for d in MODULE_DIRS:
        os.makedirs(os.path.join(repo, "docs", "perf", d))
        for name in MODULE_FILES[d]:
            shutil.copyfile(os.path.join(REPO, "docs", "perf", d, name),
                            os.path.join(repo, "docs", "perf", d, name))
    for scenario in SCENARIOS:
        out = os.path.join(repo, "target", "p617_" + scenario)
        os.makedirs(os.path.join(out, "bin"))
        with open(os.path.join(out, "stub.py"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(STUB)
        records = tools._synthetic_series(scenario, REPS, pid_base=30000 if scenario == SCENARIOS[1] else 10000)
        table = {}
        for rec in records:
            table[f"{rec['seed']}|{rec['arm']}"] = rec
        with open(os.path.join(out, f"stub_{scenario}.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(table, fh, separators=(",", ":"), sort_keys=True)
        with open(os.path.join(out, "host.txt"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(f"emul-host-{scenario}\n")
        with open(os.path.join(out, "machine.txt"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(
                f"scenario: {scenario}\n"
                "features: production internals bench-internals\n"
                "git HEAD: " + "0" * 40 + "\n"
                "dispatch_seed: 1000\n"
                "Cargo.lock SHA-256: " + "0" * 64 + "  Cargo.lock\n"
                "THP enabled: always [madvise] never\n"
                "THP defrag: always defer defer+madvise [madvise] never\n"
            )
        with open(os.path.join(out, "bin.sha256"), "w", encoding="utf-8", newline="\n") as fh:
            for i, name in enumerate(("sefer", "sefer_rmmin1", "sefer_hpbmin1", "mimalloc")):
                fh.write(f"{str(i + 1) * 64}  target/p617_{scenario}/bin/{name}\n")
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
        out = os.path.join(repo, "target", "p617_" + scenario)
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
    cand = os.environ.get("P617_EMUL_BASH")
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
            'export OUT="%s"\nexport SCENARIO="%s"\nexport REPS="80"\nexport DISPATCH_SEED="1000"\n%s\n'
            % (_msys(bin_), _msys(home), repo.replace("\\", "/"),
               _msys(out), scenario, "\n".join(block))
        )
    p = subprocess.run([_bash(), os.path.abspath(script)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=3600)
    return p


def emul():
    static_checks()
    root = tempfile.mkdtemp(prefix="p617_emul_")
    try:
        repo = write_sandbox(root)
        bin_ = write_shims(root, repo)
        home = os.path.join(root, "home")
        os.makedirs(home)
        for scenario in SCENARIOS:
            out = os.path.join(repo, "target", "p617_" + scenario)
            for step in (
                "Paired rotation (80 reps x 5 arms; one fresh process per launch; seed == rep * 7 + 3)",
                "Normalize collect",
                "Validate records (v2 schema, O1-O4 oracles, fail closed)",
                "Identity oracle (post-dispatch VOID check, basename)",
                "Reduce (ratios, fault/CPU, oracles, control anchor, split S)",
            ):
                p = run_step(step, repo, bin_, home, out, scenario)
                assert p.returncode == 0, (
                    "step failed: %s scenario=%s rc=%d\n%s\n%s"
                    % (step, scenario, p.returncode, p.stdout[-1500:], p.stderr[-4000:])
                )
            rows = [json.loads(line) for line in open(os.path.join(out, "raw.jsonl"), encoding="utf-8")]
            assert len(rows) == REPS * len(ARMS), (scenario, len(rows))
            order = open(os.path.join(out, "order.txt"), encoding="utf-8").read().splitlines()
            assert len(order) == REPS * len(ARMS), (scenario, len(order))
            for idx, line in enumerate(order):
                rep = idx // len(ARMS) + 1
                pos = idx % len(ARMS) + 1
                fields = line.split("\t")
                assert fields[0] == "timing" and fields[1] == str(rep) and fields[2] == str(pos), line
                want = tools.order_for(scenario, rep)[pos - 1]
                assert fields[3] == want, (line, want)
            reducer = open(os.path.join(out, "reducer.txt"), encoding="utf-8").read()
            assert "P617 job summary" in reducer and "Fault/CPU tables" in reducer, reducer[:500]
            print("PASS %s: %d launches -> collect -> validate -> identity -> reduce rc=0" %
                  (scenario, REPS * len(ARMS)))

        warm_out = os.path.join(repo, "target", "p617_" + SCENARIOS[0])
        repeat_out = os.path.join(repo, "target", "p617_" + SCENARIOS[1])
        both = subprocess.run(
            [sys.executable, "-B", "-I",
             os.path.join(repo, "docs", "perf", "p617", "p617_slot_tools.py"),
             "reduce", "--both", os.path.join(warm_out, "raw.jsonl"),
             os.path.join(repeat_out, "raw.jsonl"), str(REPS)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=repo, timeout=600,
        )
        assert both.returncode == 0, both.stdout[-1500:] + both.stderr[-2000:]
        assert "OUTCOME: X" in both.stdout, both.stdout[-1500:]
        print("PASS combined reduce --both: OUTCOME: X")

        scenario = SCENARIOS[0]
        out = warm_out
        def negative(mutate, why):
            mutate(out)
            p = run_step("Normalize collect", repo, bin_, home, out, scenario)
            assert p.returncode != 0, why + ": collect accepted bad input"
            print("PASS negative (%s): collect failed closed" % why)

        def bad_preamble(out_dir):
            path = os.path.join(out_dir, "timing_%s_sefer_rep1.stdout" % scenario)
            with open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write("result broken=1\n")
        negative(bad_preamble, "malformed RESULT preamble line")

        run_step(
            "Paired rotation (80 reps x 5 arms; one fresh process per launch; seed == rep * 7 + 3)",
            repo, bin_, home, out, scenario,
        )
        def two_json(out_dir):
            path = os.path.join(out_dir, "timing_%s_mi_rep1.stdout" % scenario)
            with open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write('{"second": true}\n')
        negative(two_json, "two JSON lines")

        run_step(
            "Paired rotation (80 reps x 5 arms; one fresh process per launch; seed == rep * 7 + 3)",
            repo, bin_, home, out, scenario,
        )
        def corrupt_block(out_dir):
            path = os.path.join(out_dir, "order.txt")
            lines = open(path, encoding="utf-8").read().splitlines()
            lines[5] = "timing\t1\t7\tmi"
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(line + "\n" for line in lines))
        negative(corrupt_block, "corrupted order.txt block journal")
        print("P617 collection emulator OK")
        return 0
    finally:
        if os.environ.get("P617_EMUL_KEEP") != "1":
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(emul())
