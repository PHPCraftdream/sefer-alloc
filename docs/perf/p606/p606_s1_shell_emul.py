#!/usr/bin/env python3
"""Run the P606 slot-1 workflow shell blocks against a synthetic,
cargo-free fake judge — modeled on p601_shell_emul.py / p604_shell_emul.py.

The actual `run: |` shell blocks are EXTRACTED from
docs/perf/p606/p606_slot1.yml and executed under a real bash interpreter.
The fake `vj-clean` / `vj-diag` executables are bash shims that receive the
workflow's actual arguments and environment and call a Python helper that
imports `p606_s1_tools.synthetic_record` (single schema source; the patched
P601 machinery), emits valid JSON on stdout, and appends every actual
invocation to invocations.log. No allocator binary, no cargo, no .github
changes.

Verified per scenario: run order AND count from the journals (invocations
log == journal order, seed = BASE_SEED+rep, scale=1, arm mapping
sefer_control->sefer), clean=20x8 / diag=5x8 collected rows, profiler env
stripped (WJ_SPLIT/WJ_PROF), build feature sets (checked in the yml text:
clean WITHOUT bench-internals/alloc-decommit, diag WITH both, separate
CARGO_TARGET_DIRs), the Digest step UNCONDITIONAL (no `if:` guard) and
upload-artifact `if: always()`.

Negative counterexample: the REAL extracted Clean launches block with the
scale argument mutated 1 -> 2 must be rejected by the REAL Normalize
collect step on the nonzero status.
"""
from __future__ import annotations
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PERF))
sys.path[:0] = [os.path.join(PERF, "p426"), os.path.join(PERF, "p427"),
                os.path.join(PERF, "p600"), os.path.join(PERF, "p601"), HERE]
import p606_s1_tools as tools  # noqa: E402
import p606_digest_rules as rules  # noqa: E402

slot = os.path.join(HERE, "p606_slot1.yml")
lines = open(slot, encoding="utf-8").read().splitlines()
BASE_SEED = 700
STEPS = ("Source identity and host", "Emit ABBA journals",
         "Clean launches", "Diag launches", "Normalize collect",
         "Reducer selftest", "Reduce clean-only timing", "Collect manifest",
         "Digest collect (fail-closed)")
# The two cargo BUILD steps are NOT executed (no cargo anywhere); their
# feature sets and separate CARGO_TARGET_DIRs are verified textually in
# check_yml_conditions, exactly as P601's emulator skips them.


def block(name):
    """Extract the `run: |` body of a named step from the real slot yaml."""
    for i, line in enumerate(lines):
        if line.strip().startswith("- name: " + name):
            j = i + 1
            while lines[j].strip() != "run: |":
                j += 1
            indent = len(lines[j + 1]) - len(lines[j + 1].lstrip())
            body = []
            k = j + 1
            while k < len(lines) and (not lines[k].strip()
                                      or len(lines[k]) - len(lines[k].lstrip()) >= indent):
                body.append(lines[k][indent:] if lines[k].strip() else "")
                k += 1
            return "\n".join(body)
    raise AssertionError("missing workflow step: " + name)


def step_names():
    out = []
    for s in STEPS:
        out.append(s[1] if isinstance(s, tuple) else s)
    return out


# --- yml text-level conditions ---------------------------------------------
def check_yml_conditions():
    text = "\n".join(lines)
    assert "--features \"production internals large-dense-levers\"" in text, \
        "clean build feature set missing"
    assert '--features "production internals bench-internals alloc-decommit large-dense-levers"' in text, \
        "diag build feature set missing"
    assert "p606-s1-target-clean" in text and "p606-s1-target-diag" in text, \
        "separate clean/diag CARGO_TARGET_DIRs missing"
    # Digest step is unconditional: the line before "- name: Digest collect" is
    # not an `if:` (contrast upload-artifact, which MUST carry if: always()).
    for i, line in enumerate(lines):
        if line.strip().startswith("- name: Digest collect"):
            assert "if:" not in lines[i - 1], "digest step must be unconditional"
    assert "if: always()" in text, "upload-artifact if: always() missing"
    assert "github.workspace" in text and "retention-days" in text, "upload-artifact block"
    assert ",".join(rules.ARMS) in text, "preregistered arm list missing from yml"
    print("yml conditions: build feature sets exact (clean without "
          "bench-internals/alloc-decommit, diag with both), separate "
          "CARGO_TARGET_DIRs, Digest step unconditional, upload-artifact "
          "if: always(), preregistered arm list present")


def make_helper(scratch, env_key):
    helper = os.path.join(scratch, "fake_judge.py")
    code = (
        'import json,os,sys\n'
        f'sys.path[:0]=[os.path.join(os.environ["{env_key}"],"docs/perf/p426"),\n'
        ' os.path.join(os.environ["P606_REPO"],"docs/perf/p427"),\n'
        ' os.path.join(os.environ["P606_REPO"],"docs/perf/p600"),\n'
        ' os.path.join(os.environ["P606_REPO"],"docs/perf/p601"),\n'
        ' os.path.join(os.environ["P606_REPO"],"docs/perf/p606")]\n'
        'import p606_s1_tools as t\n'
        'mode,scenario,arm,seed,scale=sys.argv[1:6]\n'
        'label=os.environ.get("WJ_P606_LABEL")\n'
        'if mode not in {"clean","diag"}: raise SystemExit("invalid mode: "+mode)\n'
        'if not label: raise SystemExit("label missing")\n'
        'if label not in t.ARMS: raise SystemExit("unknown label: "+label)\n'
        'if scenario not in t.SCENARIOS: raise SystemExit("invalid scenario: "+scenario)\n'
        'if os.environ.get("WJ_SPLIT") is not None or os.environ.get("WJ_PROF") is not None: raise SystemExit("profiler env leaked")\n'
        'exp="sefer" if label=="sefer_control" else label\n'
        'if arm!=exp: raise SystemExit(f"arm mismatch: {arm} != {exp} for {label}")\n'
        'if scale!="1": print(f"scale must be 1, got {scale}", file=sys.stderr); raise SystemExit(2)\n'
        'if os.environ.get("BASE_SEED") is None: raise SystemExit("BASE_SEED missing")\n'
        'with open(os.path.join(os.environ["OUT"],"invocations.log"),"a",encoding="utf-8") as f:\n'
        '    f.write(f"vj-{mode} {scenario} {label} {arm} {seed} {scale}\\n")\n'
        'print("RESULT fake_judge=true")\n'
        'print(json.dumps(t.synthetic_record(scenario,label,int(seed),mode=="diag"),separators=(",",":")))\n'
    )
    open(helper, "w", encoding="utf-8", newline="\n").write(code)
    return helper


def prepare(scratch, bash, helper):
    for name, content in (("vj-clean", "clean"), ("vj-diag", "diag")):
        path = os.path.join(scratch, name)
        open(path, "w", encoding="utf-8", newline="\n").write(
            f'#!/usr/bin/env bash\nexec python3 "{helper.replace(chr(92), "/")}" {content} "$@"\n')
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    open(os.path.join(scratch, "git"), "w", encoding="utf-8", newline="\n").write(
        '#!/usr/bin/env bash\ncase "$*" in "rev-parse HEAD") echo synthetic-commit ;; '
        '"rev-parse HEAD^{tree}") echo synthetic-tree ;; *Cargo.lock*) '
        'echo "0000000000000000000000000000000000000000000000000000000000000000  Cargo.lock" ;; '
        '*) echo "unexpected fake git args: $*" >&2; exit 2 ;; esac\n')
    for name, content in (("rustc", "echo rustc synthetic-version"),
                          ("cargo", "echo cargo synthetic-version")):
        open(os.path.join(scratch, name), "w", encoding="utf-8", newline="\n").write(
            '#!/usr/bin/env bash\n' + content + '\n')
    real = sys.executable.replace("\\", "/")
    open(os.path.join(scratch, "python3"), "w", encoding="utf-8", newline="\n").write(
        f'#!/usr/bin/env bash\nexec "{real}" "$@"\n')
    # exec bits via os.chmod only (a subprocess-launched msys bash fails to
    # resolve C:/-style paths that an interactive msys bash accepts).
    for name in ("git", "rustc", "cargo", "python3", "vj-clean", "vj-diag"):
        os.chmod(os.path.join(scratch, name),
                 os.stat(os.path.join(scratch, name)).st_mode | stat.S_IEXEC)


def validate_invocations(out, scenario):
    for series, reps in (("clean", 20), ("diag", 5)):
        lines_j = open(os.path.join(out, f"{series}_order.txt"), encoding="utf-8").read().splitlines()
        journal = []
        for rep, line in enumerate(lines_j, 1):
            fields = line.split()
            assert fields[0] == str(rep), (scenario, series, rep, fields)
            journal.extend(fields[1:])
        inv = [x.split() for x in open(os.path.join(out, "invocations.log"), encoding="utf-8")
               if x.startswith("vj-" + series)]
        assert len(inv) == reps * 8, (scenario, series, len(inv))
        assert [x[2] for x in inv] == journal, (scenario, series, "actual invocation order")
        idx = 0
        for rep, line in enumerate(lines_j, 1):
            for lab in line.split()[1:]:
                x = inv[idx]; idx += 1
                assert x[1] == scenario, (scenario, series, x)
                assert x[3] == ("sefer" if lab == "sefer_control" else lab), (scenario, series, lab, x)
                assert x[4] == str(BASE_SEED + rep), (scenario, series, rep, x)
                assert x[5] == "1", (scenario, series, x)
        rows = tools.load_jsonl(os.path.join(out, f"{series}.jsonl"))
        assert len(rows) == reps * 8, (scenario, series, len(rows))
        for row in rows:
            assert row["host"] == open(os.path.join(out, "host.txt"),
                                       encoding="utf-8").read().strip(), (scenario, series)
            assert row["rep"] >= 1 and row["slot_arm"] in tools.ARMS
            assert row["seed"] == BASE_SEED + row["rep"], (scenario, series, row["rep"])


def pick_bash():
    """Find an msys/mingw bash (NOT the WSL bash that System32 puts first on
    PATH on Windows): a candidate must report MINGW*/MSYS* from uname -s."""
    cands = [os.environ.get("P606_BASH")]
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),):
        cands += [os.path.join(base, "Git", "bin", "bash.exe"),
                  os.path.join(base, "Git", "usr", "bin", "bash.exe")]
    cands.append(shutil.which("bash"))
    for cand in cands:
        if not cand or not os.path.isfile(cand):
            continue
        r = subprocess.run([cand, "-c", "uname -s"], capture_output=True, text=True)
        if r.returncode == 0 and ("MSYS" in r.stdout or "MINGW" in r.stdout):
            return cand
    raise SystemExit("no msys/mingw bash found; set P606_BASH")


def main():
    bash = pick_bash()
    repo = REPO
    scratch = tempfile.mkdtemp(prefix="p606-s1-emul-")
    helper = make_helper(scratch, "P606_REPO")
    prepare(scratch, bash, helper)
    check_yml_conditions()
    base = dict(os.environ, PATH=scratch.replace("\\", "/") + ":/usr/bin:/bin",
                WJ_SPLIT="1", WJ_PROF="1", BASE_SEED=str(BASE_SEED),
                P606_REPO=repo.replace("\\", "/"), MSYSTEM="MINGW64",
                PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    results = []
    for scenario in tools.SCENARIOS:
        out = os.path.join(scratch, "p606_s1_out_" + scenario)
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(out, exist_ok=True)
        # The fake executables must live IN the OUT dir: the real launches
        # step invokes "$OUT/vj-clean" / "$OUT/vj-diag" (P601 emulator pattern).
        for name in ("vj-clean", "vj-diag", "python3", "git", "rustc", "cargo"):
            dst = os.path.join(out, name)
            open(dst, "wb").write(open(os.path.join(scratch, name), "rb").read())
            os.chmod(dst, os.stat(dst).st_mode | stat.S_IEXEC)
        env = dict(base, OUT=out.replace("\\", "/"), SCENARIO=scenario)
        for name in step_names():
            r = subprocess.run([bash, "-c", block(name)],
                               cwd=repo, env=env, text=True, capture_output=True)
            assert r.returncode == 0, (scenario, name, r.returncode,
                                       r.stdout[-500:], r.stderr[-1500:])
        # The workflow scripts run under python3 -I (isolated mode ignores
        # PYTHONUTF8), so redirected text may carry the ANSI codepage for
        # non-ASCII markers; read tolerantly, assert on ASCII substrings.
        digest = open(os.path.join(out, "digest.txt"), encoding="utf-8",
                      errors="replace").read()
        assert "GENERATED:P606-S1:identity BEGIN" in digest, scenario
        reducer = open(os.path.join(out, "reducer.txt"), encoding="utf-8").read()
        assert "RESULT UNDER FLAG" in reducer and "control CI=" in reducer, scenario
        validate_invocations(out, scenario)
        clean = tools.load_jsonl(os.path.join(out, "clean.jsonl"))
        diag = tools.load_jsonl(os.path.join(out, "diag.jsonl"))
        assert len(clean) == 160 and len(diag) == 40, (scenario, len(clean), len(diag))
        # Negative control: fake judge rejects inherited profiler flags.
        probe = dict(env, WJ_P606_LABEL="sefer")
        p = subprocess.run([bash, "-c",
                            f'"{out.replace(chr(92), "/")}/vj-clean" {scenario} sefer {BASE_SEED + 1} 1'],
                           env=probe, text=True, capture_output=True)
        assert p.returncode != 0 and "profiler env leaked" in p.stderr, (scenario, p.stderr)
        results.append((scenario, len(clean), len(diag)))
        print(f"{scenario}: all {len(step_names())} real shell blocks rc=0; digest + "
              "reducer transcripts verified; invocations match journal order; "
              "profiler env stripped")
    # Negative scale counterexample over the REAL extracted blocks.
    nout = os.path.join(scratch, "p606_s1_neg")
    os.makedirs(nout, exist_ok=True)
    for name in ("vj-clean", "vj-diag", "python3", "git", "rustc", "cargo"):
        dst = os.path.join(nout, name)
        open(dst, "wb").write(open(os.path.join(scratch, name), "rb").read())
        os.chmod(dst, os.stat(dst).st_mode | stat.S_IEXEC)
    env = dict(base, OUT=nout.replace("\\", "/"), SCENARIO="large_dense")
    for name in ("Source identity and host", "Emit ABBA journals", "Diag launches"):
        r = subprocess.run([bash, "-c", block(name)], cwd=repo, env=env,
                           text=True, capture_output=True)
        assert r.returncode == 0, (name, r.returncode, r.stderr[-800:])
    text = block("Clean launches")
    needle = '"$seed" 1 >'
    assert needle in text, "launch line scale argument not found"
    mutated = text.replace(needle, '"$seed" 2 >')
    subprocess.run([bash, "-c", mutated], cwd=repo, env=env, text=True, capture_output=True)
    statuses = [n for n in os.listdir(nout) if n.startswith("clean_") and n.endswith(".status")]
    assert len(statuses) == 160, (len(statuses),)
    nonzero = [n for n in statuses
               if open(os.path.join(nout, n), encoding="utf-8").read().strip() != "0"]
    assert nonzero, "scale mutation not detected"
    sample = open(os.path.join(nout, nonzero[0].replace(".status", ".stderr")),
                  encoding="utf-8").read()
    assert "scale must be 1, got 2" in sample, sample
    c = subprocess.run([bash, "-c", block("Normalize collect")], cwd=repo, env=env,
                       text=True, capture_output=True)
    assert c.returncode != 0, ("Normalize collect accepted scale=2 launches",
                               c.stdout[-500:], c.stderr[-800:])
    combined = c.stdout + c.stderr
    assert any("nonzero return code 2" in l for l in combined.splitlines()), combined[-1500:]
    print(f"negative scale case: {len(nonzero)}/160 launches failed with "
          f"'scale must be 1, got 2'; the real Normalize collect step rejected "
          f"the run on the nonzero status (exit code={c.returncode})")
    print(f"P606 slot-1 shell emulation: PASS (real extracted shell blocks under "
          f"bash; fake vj-clean/vj-diag shims via p606_s1_tools.synthetic_record; "
          f"outputs under: {scratch})")
    for scenario, c_, d_ in results:
        print(f"scenario={scenario}: clean=20x8=160 -> {c_} clean.jsonl rows; "
              f"diag=5x8=40 -> {d_} diag.jsonl rows")
    shutil.rmtree(scratch, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
