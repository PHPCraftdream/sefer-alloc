#!/usr/bin/env python3
"""Run P601 workflow shell blocks against a synthetic, cargo-free fake judge.

Follows docs/perf/p600/p600_shell_emul.py: the actual `run: |` shell blocks are
EXTRACTED from docs/perf/p601/p601_slot.yml and executed under a real bash
interpreter (explicit path argument, as the P600 emulator requires). The
fake `vj-clean` / `vj-diag` executables are bash shims that receive the
workflow's actual arguments and environment and call a Python helper that
imports `p601_slot_tools.synthetic_record` (single schema source), emits valid
JSON on stdout, and appends every actual invocation to invocations.log.

No allocator binary, no cargo, no .github changes. A negative counterexample
runs the REAL extracted Clean launches block with its scale argument mutated
from 1 to 2 (against an isolated temp output, plus the real Diag launches and
host-identity steps so both series exist), then runs the REAL extracted
"Normalize collect" step and requires THAT step (not the launches, which the
workflow loop swallows) to fail by rejecting the nonzero launch status.
"""
from __future__ import annotations
import json, os, shutil, stat, subprocess, sys

repo, scratch, bash = map(os.path.abspath, sys.argv[1:4])
slot = os.path.join(repo, "docs/perf/p601/p601_slot.yml")
lines = open(slot, encoding="utf-8").read().splitlines()
BASE_SEED = 700
STEPS = ("Source identity and host", "Emit ABBA journals", "Clean launches",
         "Diag launches", "Normalize collect", "Reducer selftest",
         "Reduce clean-only timing")
os.makedirs(scratch, exist_ok=True)
sys.path[:0] = [os.path.join(repo, "docs/perf/p601")]
import p601_slot_tools as tools  # noqa: E402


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
            while k < len(lines) and (not lines[k].strip() or len(lines[k]) - len(lines[k].lstrip()) >= indent):
                body.append(lines[k][indent:] if lines[k].strip() else "")
                k += 1
            return "\n".join(body)
    raise AssertionError("missing workflow step: " + name)


# Python helper is the fake judge. It derives output from the actual call's
# args/env, validates the launch contract, and appends the real invocation.
helper = os.path.join(scratch, "fake_judge.py")
helper_code = (
    'import json,os,sys\n'
    'sys.path[:0]=[os.path.join(os.environ["P601_REPO"],"docs/perf/p601")]\n'
    'import p601_slot_tools as t\n'
    'mode,scenario,arm,seed,scale=sys.argv[1:6]\n'
    'label=os.environ.get("WJ_P601_LABEL")\n'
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
    '# Fixture mode: emit the REAL run-49908764115 rep-1 record verbatim-parsed.\n'
    'if os.environ.get("P601_FIXTURE") is not None:\n'
    '    import p601_fixture as fx\n'
    '    recs=fx.real_fixture_records()\n'
    '    rec=dict(recs[mode][label])\n'
    '    for k in ("rep","slot_arm","host"): rec.pop(k)\n'
    '    if os.environ.get("P601_FIXTURE_FIXED")=="1" and label in fx.RECONSTRUCTED_THP_ARMS:\n'
    '        rec["thp_config"]=fx.reconstructed_thp_config(mode,recs[mode][label])\n'
    '    print("RESULT fixture_judge=true")\n'
    '    print(json.dumps(rec,separators=(",",":")))\n'
    '    raise SystemExit(0)\n'
    '# Record emitted by the fake judge from the single shared fixture model.\n'
    'print("RESULT fake_judge=true")\n'
    'print(json.dumps(t.synthetic_record(scenario,label,int(seed),mode=="diag"),separators=(",",":")))\n'
)
open(helper, "w", encoding="utf-8", newline="\n").write(helper_code)

# Direct executable shims delegate on argv, passing the actual invocation args.
for name, mode in (("vj-clean", "clean"), ("vj-diag", "diag")):
    path = os.path.join(scratch, name)
    open(path, "w", encoding="utf-8", newline="\n").write(
        f'#!/usr/bin/env bash\nexec python3 "{helper.replace(chr(92), "/")}" {mode} "$@"\n')
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
# Fake git/rustc/cargo expose synthetic identity without touching the real ones.
gitshim = os.path.join(scratch, "git")
open(gitshim, "w", encoding="utf-8", newline="\n").write(
    '#!/usr/bin/env bash\ncase "$*" in "rev-parse HEAD") echo synthetic-commit ;; '
    '"rev-parse HEAD^{tree}") echo synthetic-tree ;; *Cargo.lock*) '
    'echo "0000000000000000000000000000000000000000000000000000000000000000  Cargo.lock" ;; '
    '*) echo "unexpected fake git args: $*" >&2; exit 2 ;; esac\n')
for name, content in (("rustc", "echo rustc synthetic-version"),
                      ("cargo", "echo cargo synthetic-version")):
    path = os.path.join(scratch, name)
    open(path, "w", encoding="utf-8", newline="\n").write('#!/usr/bin/env bash\n' + content + '\n')
# python3 shim resolves to the real interpreter running this emulator.
real = sys.executable.replace("\\", "/")
pyshim = os.path.join(scratch, "python3")
open(pyshim, "w", encoding="utf-8", newline="\n").write(f'#!/usr/bin/env bash\nexec "{real}" "$@"\n')
for name in ("git", "rustc", "cargo", "python3", "vj-clean", "vj-diag"):
    subprocess.run([bash, "-c", f"chmod +x '{scratch.replace(chr(92), '/')}/{name}'"], check=True)

base = dict(os.environ, PATH=scratch.replace("\\", "/") + ":" + os.environ.get("PATH", ""),
            WJ_SPLIT="1", WJ_PROF="1", BASE_SEED=str(BASE_SEED),
            P601_REPO=repo.replace("\\", "/"))
FAKES = ("vj-clean", "vj-diag", "python3", "git", "rustc", "cargo")


def run(name, env, cwd=None):
    p = os.path.join(scratch, "workflow-step.sh")
    open(p, "w", encoding="utf-8", newline="\n").write(block(name) + "\n")
    return subprocess.run([bash, p.replace("\\", "/")], cwd=cwd or repo, env=env,
                          text=True, capture_output=True)


def run_script_text(text, env, cwd=None):
    p = os.path.join(scratch, "workflow-step.sh")
    open(p, "w", encoding="utf-8", newline="\n").write(text + "\n")
    return subprocess.run([bash, p.replace("\\", "/")], cwd=cwd or repo, env=env,
                          text=True, capture_output=True)


def validate_invocations(out, scenario):
    """Cross-check actual fake-judge invocations against the real journal."""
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
        # fields: mode scenario label arm seed scale
        assert [x[2] for x in inv] == journal, (scenario, series, "actual invocation order")
        for x in inv:
            assert x[5] == "1", (scenario, series, "scale must be 1", x)
        # exact seed and arm per rep from the journal
        idx = 0
        for rep, line in enumerate(lines_j, 1):
            for lab in line.split()[1:]:
                x = inv[idx]; idx += 1
                assert x[1] == scenario, (scenario, series, x)
                assert x[3] == ("sefer" if lab == "sefer_control" else lab), (scenario, series, lab, x)
                assert x[4] == str(BASE_SEED + rep), (scenario, series, rep, x)
        rows = tools.load_jsonl(os.path.join(out, f"{series}.jsonl"))
        assert len(rows) == reps * 8, (scenario, series, len(rows))
        std = [n for n in os.listdir(out) if n.startswith(f"{series}_") and n.endswith(".stdout")]
        st = [n for n in os.listdir(out) if n.startswith(f"{series}_") and n.endswith(".status")]
        se = [n for n in os.listdir(out) if n.startswith(f"{series}_") and n.endswith(".stderr")]
        assert len(std) == len(st) == len(se) == reps * 8, (scenario, series, len(std), len(st), len(se))
        for row in rows:
            assert row["host"] == open(os.path.join(out, "host.txt"), encoding="utf-8").read().strip(), (scenario, series)
            assert row["rep"] >= 1 and row["slot_arm"] in tools.ARMS
            assert row["arm"] == ("sefer" if row["slot_arm"] == "sefer_control" else row["slot_arm"]), (scenario, series, row["slot_arm"])
            assert row["seed"] == BASE_SEED + row["rep"], (scenario, series, row["rep"], row["seed"])


def emulate_scenario(scenario):
    out = os.path.join(scratch, "p601_out_" + scenario)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    for name in FAKES:
        dst = os.path.join(out, name)
        open(dst, "wb").write(open(os.path.join(scratch, name), "rb").read())
        os.chmod(dst, os.stat(dst).st_mode | stat.S_IEXEC)
    env = dict(base, OUT=out.replace("\\", "/"), SCENARIO=scenario)
    for name in STEPS:
        r = run(name, env)
        assert r.returncode == 0, (scenario, name, r.returncode, r.stdout[-500:], r.stderr[-1000:])
        print(f"{scenario}: {name}: rc=0")
    assert "slot_commit=synthetic-commit" in open(os.path.join(out, "source_identity.txt"), encoding="utf-8").read()
    validate_invocations(out, scenario)
    clean = tools.load_jsonl(os.path.join(out, "clean.jsonl"))
    diag = tools.load_jsonl(os.path.join(out, "diag.jsonl"))
    assert len(clean) == 160 and len(diag) == 40, (scenario, len(clean), len(diag))
    # Negative control: fake judge rejects inherited profiler flags absent env -u.
    probe = dict(env, WJ_P601_LABEL="sefer")
    p = subprocess.run([bash, "-c", f'"{out.replace(chr(92), "/")}/vj-clean" {scenario} sefer {BASE_SEED + 1} 1'],
                       env=probe, text=True, capture_output=True)
    assert p.returncode != 0 and "profiler env leaked" in p.stderr, (scenario, p.returncode, p.stderr)
    return len(clean), len(diag)


def negative_scale_case():
    """Execute the real Clean launches block with scale 1 -> 2, then the real
    "Normalize collect" step.

    The fake judge enforces scale==1, so every clean launch fails with a scale
    diagnostic in .stderr and a nonzero rc in .status (the workflow loop
    swallows the rc). The REAL "Normalize collect" step is then executed and
    must be the stage that rejects the run, failing specifically on the
    nonzero status — proving a YAML scale mutation is detected end to end."""
    nout = os.path.join(scratch, "p601_neg_scale")
    shutil.rmtree(nout, ignore_errors=True)
    os.makedirs(nout, exist_ok=True)
    for name in FAKES:
        dst = os.path.join(nout, name)
        open(dst, "wb").write(open(os.path.join(scratch, name), "rb").read())
        os.chmod(dst, os.stat(dst).st_mode | stat.S_IEXEC)
    env = dict(base, OUT=nout.replace("\\", "/"), SCENARIO="large_dense")
    # Real YAML steps so BOTH series (and host.txt) exist: collect must fail
    # on the clean rc=2 status, not on a missing-file mismatch.
    for name in ("Source identity and host", "Emit ABBA journals", "Diag launches"):
        r = run(name, env)
        assert r.returncode == 0, (name, r.returncode, r.stderr[-800:])
    text = block("Clean launches")
    needle = '"$seed" 1 >'
    assert needle in text, "launch line scale argument not found in extracted block"
    mutated = text.replace(needle, '"$seed" 2 >')
    assert mutated != text
    r = run_script_text(mutated, env)
    # The workflow loop records rc via `if ...; else rc=$?; fi`, so the step
    # itself returns 0; failure must show up in the .status/.stderr artifacts.
    statuses = [n for n in os.listdir(nout) if n.startswith("clean_") and n.endswith(".status")]
    assert len(statuses) == 160, (len(statuses),)
    nonzero = [n for n in statuses if open(os.path.join(nout, n), encoding="utf-8").read().strip() != "0"]
    assert nonzero, "scale mutation not detected: all launches returned rc=0"
    sample = nonzero[0].replace(".status", ".stderr")
    err = open(os.path.join(nout, sample), encoding="utf-8").read()
    assert "scale must be 1, got 2" in err, (sample, err)
    # The REAL "Normalize collect" step must reject the corrupted statuses.
    c = run("Normalize collect", env)
    assert c.returncode != 0, ("Normalize collect accepted scale=2 launches",
                               c.returncode, c.stdout[-500:], c.stderr[-800:])
    combined = c.stdout + c.stderr
    msg_lines = [l.strip() for l in combined.splitlines() if "nonzero return code 2" in l]
    assert msg_lines, ("collect failed without a nonzero-status message",
                       c.returncode, combined[-1500:])
    print(f"negative scale case: clean launches rc=0 (loop swallows), "
          f"{len(nonzero)}/160 launches failed; {sample}: {err.strip()}; "
          f"Normalize collect exit code={c.returncode}; collect message: {msg_lines[0]}")
    return len(nonzero)


def fixture_case(fixed):
    """Run the REAL extracted workflow blocks over the real run-49908764115
    large_dense rep-1 records (fixture mode). With P601_FIXTURE_FIXED=1 the
    reconstructed fixed-judge FORMAT passes the whole pipeline including the
    real reduce; with 0 the judge emits the records exactly as CI run
    49908764115 produced them (thp_config dropped from the two new THP arms):
    "Normalize collect" still passes (collect does not validate thp_config)
    and the real "Reduce clean-only timing" block must FAIL with
    `missing thp_config` — the exact CI symptom, as a counterexample."""
    tag = "fixed" if fixed else "counterexample"
    out = os.path.join(scratch, "p601_fixture_" + tag)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    for name in FAKES:
        dst = os.path.join(out, name)
        open(dst, "wb").write(open(os.path.join(scratch, name), "rb").read())
        os.chmod(dst, os.stat(dst).st_mode | stat.S_IEXEC)
    env = dict(base, OUT=out.replace("\\", "/"), SCENARIO="large_dense",
               P601_FIXTURE="1", P601_FIXTURE_FIXED="1" if fixed else "0")
    for name in STEPS[:5]:
        r = run(name, env)
        assert r.returncode == 0, (tag, name, r.returncode, r.stdout[-500:], r.stderr[-1000:])
        print(f"fixture {tag}: {name}: rc=0")
    r = run("Reduce clean-only timing", env)
    reducer = open(os.path.join(out, "reducer.txt"), encoding="utf-8").read()
    if fixed:
        assert r.returncode == 0, (tag, r.returncode, reducer[-1500:])
        assert "RESULT UNDER FLAG" in reducer and "control CI=" in reducer, tag
        print(f"fixture case A (post-fix): real reduce block rc=0; reducer transcript carries "
              f"RESULT UNDER FLAG and control CI (records: real run-49908764115 large_dense "
              f"rep-1, thp_config reconstructed for {', '.join(__import__('p601_fixture').RECONSTRUCTED_THP_ARMS)})")
    else:
        assert r.returncode != 0, (tag, "reduce accepted records without thp_config", reducer[-800:])
        assert "missing thp_config" in reducer, (tag, reducer[-800:])
        print(f"fixture case B (counterexample): Normalize collect rc=0 (collect does not "
              f"validate thp_config); real reduce block FAILED rc={r.returncode} with "
              f"'missing thp_config' — the exact CI run 49908764115 symptom")
    return r.returncode


def main():
    results = []
    for scenario in tools.SCENARIOS:
        results.append((scenario, *emulate_scenario(scenario)))
    neg = negative_scale_case()
    fixture_case(True)
    fixture_case(False)
    print(f"P601 shell emulation: PASS (real extracted shell blocks under bash={bash}; "
          f"fake vj-clean/vj-diag shims; records via p601_slot_tools.synthetic_record "
          f"and fixture mode via p601_fixture for run 49908764115)")
    for scenario, c, d in results:
        print(f"scenario={scenario}: clean=20x8=160 -> {c} clean.jsonl rows; "
              f"diag=5x8=40 -> {d} diag.jsonl rows; invocations match journal order, "
              f"arm mapping sefer_control->sefer, seed=BASE_SEED+rep, scale=1, "
              f"profiler env stripped")
    print(f"negative counterexample: mutated scale=2 launch block -> {neg}/160 nonzero "
          f"statuses with 'scale must be 1, got 2' diagnostic; the real Normalize collect "
          f"step then rejected the run on the nonzero status; YAML scale mutation detected")
    print("fixture case A (P601_FIXTURE_FIXED=1): real large_dense pipeline over the real "
          "run-49908764115 rep-1 records with reconstructed fixed-judge thp_config — "
          "every step rc=0 including the real reduce")
    print("fixture case B (P601_FIXTURE_FIXED=0): same records verbatim (thp_config missing "
          "on sefer_thp2_cache2g/sefer_thp2_cache2g_prefix) — Normalize collect passes, "
          "real reduce fails with 'missing thp_config' (CI 49908764115 counterexample)")
    print(f"outputs under: {scratch}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
