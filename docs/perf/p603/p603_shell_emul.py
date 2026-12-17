#!/usr/bin/env python3
"""P603 shell-block emulator: run the REAL `run:` blocks of p603_slot.yml
against a synthetic, cargo-free STUB judge (task #488, last piece).

Modeled on docs/perf/p601/p601_shell_emul.py: the actual `run: |` shell
blocks are EXTRACTED from docs/perf/p603/p603_slot.yml (same YAML parsing
approach, no external packages — the yml keeps p601's step shape for exactly
this reason) and executed under a real bash interpreter. Everything runs in
a sandbox directory OUTSIDE the repo (system temp); nothing is ever written
under docs/perf/p603/results/.

The judge is a STUB: a python helper behind a `vj-diag` bash shim that
emits a judge record of the CORRECT REAL SHAPE — the record from
docs/perf/p603/fixtures/p603_from_p404_large_dense.jsonl for the requested
(arm, rep), with arm/label/seed substituted from the actual invocation.
The stub respects the slot's invocation contract
  env -u WJ_SPLIT -u WJ_PROF G1_TAIL_DIAG=1 WJ_P601_LABEL=p603_<arm>_rep<k> \
      "$OUT/vj-diag" large_dense <arm> <seed> 1
and writes NOTHING except its single judge record on stdout (no side files).

CARGO IS NEVER RUN: the real "Diag build" block is executed, but with a
stubbed `cargo` shim that fabricates the binary path — the emulator never
builds or runs any project binary; "$OUT/vj-diag" is the fake judge, so the
launches block exercises the REAL shell logic (commands.txt lines, per-run
.stdout/.stderr/.status capture) without any Rust toolchain.

Full-run mode (default, no arguments) verifies: exactly 30 launches; the
launch order matches the `p603_slot_tools.py journal` output; per-run
diag_large_dense_<arm>_rep<k>.{stdout,stderr,status} exist; commands.txt
records the real command lines; `Normalize collect` produces diag.jsonl +
manifest.json; collect + selftest all verified; the REAL yml digest step block writes
$OUT/digest.txt (unconditional, fail-closed). Any mismatch exits nonzero
with a clear message. Cheap negative checks: a mutated journal order and a
missing stdout file must both make the REAL collect fail.

Usage:
  python -B -I -X utf8 docs/perf/p603/p603_shell_emul.py
Optional env: P603_EMUL_KEEP=1 keeps the sandbox (default: removed).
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
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SLOT = os.path.join(HERE, "p603_slot.yml")
BASE_SEED = 900
STEPS = ("Source identity and host", "Emit journal", "Diag build",
         "Diag launches", "Normalize collect", "Reducer selftest",
         "Digest")
sys.path[:0] = [HERE]
import p603_slot_tools as tools  # noqa: E402

lines = open(SLOT, encoding="utf-8").read().splitlines()
FAKE_VJ = os.path.join(HERE, "fixtures", "p603_from_p404_large_dense.jsonl")


def check_features(yml_lines):
    """Cross-check the REAL yml build feature string against the
    p603_slot_tools FEATURES constant (drift must fail closed)."""
    feats = None
    for ln in yml_lines:
        if "cargo build --release --example g1_wild_judge --features" in ln:
            a = ln.index('"')
            b = ln.index('"', a + 1)
            feats = ln[a + 1:b]
            break
    assert feats is not None, "yml: no cargo build --features line found"
    yml_set = set(feats.split())
    tools_set = set(tools.FEATURES.split())
    assert yml_set == tools_set, (
        "slot yml build features drift vs slot_tools FEATURES constant: "
        f"yml={sorted(yml_set)} tools={sorted(tools_set)}")
    print(f"PASS feature cross-check: yml build features "
          f"{sorted(yml_set)} == slot_tools FEATURES {sorted(tools_set)}")


def check_step_conditions(yml_lines):
    """Parse every top-level step of the real yml and its step-level `if:`
    key: the Digest step must have NO if (unconditional Digest contract),
    the upload-artifact step must have exactly `if: always()`, and no other
    step may carry any if. Raises ValueError on violation."""
    steps = []   # (identifier, if_value_or_None)
    cur = None
    for ln in yml_lines:
        s = ln.strip()
        if ln.startswith("      - name: "):
            cur = (s[len("- name: "):], None)
            steps.append(cur)
            continue
        if ln.startswith("      - uses: "):
            cur = (s[len("- uses: "):], None)
            steps.append(cur)
            continue
        if cur is not None and ln.startswith("        if:"):
            cur = (cur[0], s[len("if:"):].strip())
            steps[-1] = cur
    for name, cond in steps:
        if name == "Digest" and cond is not None:
            raise ValueError("Digest step gained a condition — the unconditional "
                             "Digest contract (yml header) is broken")
        if name.startswith("actions/upload-artifact"):
            if cond != "always()":
                raise ValueError("upload-artifact step must carry exactly "
                                 f"'if: always()', got: {cond!r}")
        elif cond is not None:
            raise ValueError(f"step {name!r} gained a condition: 'if: {cond}' — "
                             "only upload-artifact may be conditional")
    return steps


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


# ---------------------------------------------------------------------------
# Sandbox setup (system temp, outside the repo).
# ---------------------------------------------------------------------------
def main():
    bash = shutil.which("bash")
    if not bash:
        for cand in (r"C:\Program Files\Git\bin\bash.exe",
                     r"C:\Program Files\Git\usr\bin\bash.exe"):
            if os.path.isfile(cand):
                bash = cand
                break
    assert bash, "bash interpreter not found (required to run the real run: blocks)"
    scratch = tempfile.mkdtemp(prefix="p603-shell-emul-")
    keep = os.environ.get("P603_EMUL_KEEP") == "1"
    try:
        emulate(scratch, bash)
    finally:
        if keep:
            print(f"sandbox kept: {scratch}")
        else:
            shutil.rmtree(scratch, ignore_errors=True)
    return 0


def write_sh(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)


def make_fakes(scratch, out):
    """Stub executables copied into $OUT so the launches hit only the fakes."""
    # The STUB judge: python helper behind a vj-diag bash shim. The helper
    # emits the REAL-SHAPE fixture record for (arm, rep), substituting
    # arm/label/seed from the invocation, validates the full contract, and
    # writes nothing but its stdout record (no side files anywhere).
    helper = os.path.join(scratch, "stub_judge.py")
    helper_code = r'''
import json, os, sys
scenario, arm, seed, scale = sys.argv[1:5]
if len(sys.argv) != 5:
    raise SystemExit("stub judge: expected: vj-diag large_dense <arm> <seed> 1")
if os.environ.get("WJ_SPLIT") is not None or os.environ.get("WJ_PROF") is not None:
    raise SystemExit("stub judge: profiler env leaked (env -u missing)")
if os.environ.get("G1_TAIL_DIAG") != "1":
    raise SystemExit("stub judge: G1_TAIL_DIAG must be 1")
base = os.environ.get("BASE_SEED")
if base is None:
    raise SystemExit("stub judge: BASE_SEED missing")
label = os.environ.get("WJ_P601_LABEL")
rep = int(seed) - int(base)
if rep < 1 or rep > 5:
    raise SystemExit("stub judge: seed " + seed + " not in rep range 1..5")
if label != "p603_" + arm + "_rep" + str(rep):
    raise SystemExit("stub judge: label mismatch: " + str(label))
fx = os.environ["P603_FIXTURE"]
recs = {}
for ln in open(fx, encoding="utf-8"):
    ln = ln.strip()
    if ln:
        r = json.loads(ln)
        recs[(r["arm"], r["rep"])] = r
rec = recs.get((arm, rep))
if rec is None:
    raise SystemExit("stub judge: no fixture record for " + arm + " rep " + str(rep))
out = {k: v for k, v in rec.items() if k not in ("rep", "label", "slot_arm", "host")}
out["arm"] = arm
out["seed"] = int(seed)
print("RESULT stub_judge=true fixture_record=" + arm + "_rep" + str(rep))
print(json.dumps(out, separators=(",", ":")))
'''
    with open(helper, "w", encoding="utf-8", newline="\n") as f:
        f.write(helper_code)
    write_sh(os.path.join(scratch, "vj-diag"),
             f'#!/usr/bin/env bash\nexec python3 "{helper.replace(chr(92), "/")}" "$@"\n')
    # Stub cargo: NEVER builds. Fabricates the target binary path as a copy of
    # the fake judge so the real `cp` in the Diag build block succeeds.
    write_sh(os.path.join(scratch, "cargo"),
             '#!/usr/bin/env bash\n'
             'case "$1 $2" in "--version"*) echo cargo stub-version ;; esac\n'
             '[ "$1" = "build" ] || { echo "stub cargo: unexpected args: $*" >&2; exit 2; }\n'
             'mkdir -p "$CARGO_TARGET_DIR/release/examples"\n'
             'cp "$P603_FAKE_VJ_SRC" "$CARGO_TARGET_DIR/release/examples/g1_wild_judge"\n'
             'echo "stub cargo build: skipped; fabricated g1_wild_judge = fake vj-diag"\n')
    # Fake git/rustc/python3 for identity and in-slot python3 calls.
    write_sh(os.path.join(scratch, "git"),
             '#!/usr/bin/env bash\ncase "$*" in "rev-parse HEAD") echo synthetic-commit ;; '
             '"rev-parse HEAD^{tree}") echo synthetic-tree ;; *) echo "unexpected fake git args: $*" >&2; exit 2 ;; esac\n')
    write_sh(os.path.join(scratch, "rustc"), '#!/usr/bin/env bash\necho rustc stub-version\n')
    # Stub grep: MSYS /proc/cpuinfo has no "model name" line, so the REAL
    # host-identity pipeline (grep -m1 -E ... | sed) would yield an empty
    # cpu= token. The stub serves only that invocation (file = /proc/cpuinfo)
    # with a synthetic model name; everything else delegates to the real grep.
    write_sh(os.path.join(scratch, "grep"),
             '#!/usr/bin/env bash\n'
             'if [ "$1" = "-m1" ] && [ "$2" = "-E" ] && case "$4" in *cpuinfo) true;; *) false;; esac; then\n'
             '  echo "model name : stub-cpu-model (hermetic emulation)"\n'
             '  exit 0\n'
             'fi\n'
             'exec /usr/bin/grep "$@"\n')
    real = sys.executable.replace("\\", "/")
    write_sh(os.path.join(scratch, "python3"), f'#!/usr/bin/env bash\nexec "{real}" "$@"\n')
    for name in ("vj-diag", "cargo", "git", "rustc", "grep", "python3"):
        dst = os.path.join(out, name)
        write_sh(dst, open(os.path.join(scratch, name), encoding="utf-8").read())


def run_step(name, env, scratch, bash, cwd=None):
    p = os.path.join(scratch, "workflow-step.sh")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(block(name) + "\n")
    return subprocess.run([bash, p.replace("\\", "/")], cwd=cwd or REPO, env=env,
                          text=True, capture_output=True)


def run_script_text(text, env, scratch, bash, cwd=None):
    p = os.path.join(scratch, "workflow-step.sh")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    return subprocess.run([bash, p.replace("\\", "/")], cwd=cwd or REPO, env=env,
                          text=True, capture_output=True)


def emulate(scratch, bash):
    out = os.path.join(scratch, "p603_out_large_dense")
    os.makedirs(out, exist_ok=True)
    make_fakes(scratch, out)
    env = dict(os.environ,
               PATH=out.replace("\\", "/") + os.pathsep + os.environ.get("PATH", ""),
               OUT=out.replace("\\", "/"),
               BASE_SEED=str(BASE_SEED),
               SCENARIO="large_dense",
               RUNNER_TEMP=scratch.replace("\\", "/"),
               P603_FIXTURE=FAKE_VJ.replace("\\", "/"),
               P603_FAKE_VJ_SRC=os.path.join(scratch, "vj-diag").replace("\\", "/"),
               WJ_SPLIT="1", WJ_PROF="1")  # present on purpose: env -u must strip them
    env["PATH"] = out.replace("\\", "/") + ":" + env["PATH"]  # bash PATH separator
    for name in STEPS:
        r = run_step(name, env, scratch, bash)
        if r.returncode != 0:
            print(f"FAIL: step {name!r} exited {r.returncode}\n"
                  f"stdout: {r.stdout[-800:]}\nstderr: {r.stderr[-1200:]}")
            raise SystemExit(1)
        print(f"large_dense: {name}: rc=0")

    # --- verification -----------------------------------------------------
    verify(out, env, scratch, bash)


def verify(out, env, scratch, bash):
    order_lines = open(os.path.join(out, "diag_order.txt"), encoding="utf-8").read().splitlines()
    journal = []
    for rep, line in enumerate(order_lines, 1):
        fields = line.split()
        assert fields[0] == str(rep), f"journal line {rep}: bad rep field"
        journal.extend((rep, a) for a in fields[1:])
    assert len(journal) == 30, f"journal must have 30 launches, got {len(journal)}"

    # Exactly 30 launches; per-run artifacts exist; order matches the journal.
    for rep, arm in journal:
        base = f"diag_large_dense_{arm}_rep{rep}"
        for ext in (".stdout", ".stderr", ".status"):
            p = os.path.join(out, base + ext)
            assert os.path.isfile(p), f"missing per-run artifact: {base}{ext}"
        assert open(os.path.join(out, base + ".status"), encoding="utf-8").read().strip() == "0", \
            f"nonzero status: {base}"
    n_stdout = len([n for n in os.listdir(out) if n.endswith(".stdout")])
    assert n_stdout == 30, f"expected exactly 30 .stdout files, got {n_stdout}"

    # commands.txt records the real command lines (build + 30 launches).
    cmds = open(os.path.join(out, "commands.txt"), encoding="utf-8").read().splitlines()
    build_lines = [l for l in cmds if l.startswith("cargo build ")]
    assert len(build_lines) == 1, f"commands.txt: expected the real cargo build line, got {build_lines}"
    assert 'g1_wild_judge' in build_lines[0] and 'large-dense-levers' in build_lines[0], \
        f"commands.txt build line wrong: {build_lines[0]}"
    launches = [l for l in cmds if l.startswith("env -u WJ_SPLIT -u WJ_PROF G1_TAIL_DIAG=1 ")]
    assert len(launches) == 30, f"commands.txt: expected 30 real launch lines, got {len(launches)}"
    for (rep, arm), got in zip(journal, launches):
        lab = tools.label_for(rep, arm)
        seed = BASE_SEED + rep
        # The workflow echoes the EXPANDED command line ($OUT/$SCENARIO are
        # already substituted when written to commands.txt).
        want = (f'env -u WJ_SPLIT -u WJ_PROF G1_TAIL_DIAG=1 WJ_P601_LABEL="{lab}" '
                f'"{env["OUT"]}/vj-diag" "large_dense" "{arm}" "{seed}" 1 > '
                f'"{env["OUT"]}/diag_large_dense_{arm}_rep{rep}.stdout" 2> '
                f'"{env["OUT"]}/diag_large_dense_{arm}_rep{rep}.stderr"')
        assert got == want, f"commands.txt launch line mismatch at rep {rep} {arm}:\n got: {got}\nwant: {want}"

    # Build stubbed: commands.txt shows the real build; no cargo ran for real
    # (the fabricated binary IS the fake judge — vj-diag.sha256 exists and
    # byte-matches the stub judge shim).
    sha = open(os.path.join(out, "vj-diag.sha256"), encoding="utf-8").read().split()[0]
    import hashlib
    assert sha == hashlib.sha256(open(os.path.join(out, "vj-diag"), "rb").read()).hexdigest(), \
        "vj-diag.sha256 mismatch for the stubbed binary"

    # Collect produced diag.jsonl + manifest.json with the right contents.
    rows = [json.loads(l) for l in open(os.path.join(out, "diag.jsonl"), encoding="utf-8") if l.strip()]
    assert len(rows) == 30, f"diag.jsonl rows: {len(rows)}"
    assert [(r["rep"], r["slot_arm"]) for r in rows] == journal, \
        "diag.jsonl order does not match the journal order"
    manifest = json.load(open(os.path.join(out, "manifest.json"), encoding="utf-8"))
    assert manifest["slot"] == "p603" and manifest["series"] == "diag_only", manifest.get("slot")
    assert manifest["arms"] == list(tools.ARMS), "manifest arms not canonical order"
    assert manifest["diag_reps"] == 5 and len(manifest["records"]) == 30

    # Reducer selftest passed inside the workflow.
    st = open(os.path.join(out, "selftest.txt"), encoding="utf-8").read()
    assert "selftest: OK" in st, "Reducer selftest did not report OK"

    # The digest step (run by the STEPS loop above) must have produced
    # $OUT/digest.txt via the real yml block: present, non-empty, and with
    # the collect-mode header lines. NO direct digest subprocess here.
    dp = os.path.join(out, "digest.txt")
    assert os.path.isfile(dp), "digest step did not write $OUT/digest.txt"
    dtext = open(dp, encoding="utf-8").read()
    assert dtext.strip(), "$OUT/digest.txt is empty"
    assert "GENERATED:P603-DIGEST" in dtext, "digest.txt missing GENERATED:P603-DIGEST"
    assert "Data source: collected slot" in dtext, "digest.txt missing 'Data source: collected slot'"
    print(f"digest.txt: present ({len(dtext.splitlines())} lines, "
          f"GENERATED:P603-DIGEST + 'Data source: collected slot' found)")

    negatives(scratch, bash)

    check_features(lines)
    steps = check_step_conditions(lines)
    print(f"PASS step conditions: {len(steps)} steps parsed; Digest unconditional, "
          f"upload-artifact if: always(), no other step conditional")
    # Negative test 1: Digest step gains a condition -> must fail.
    syn1 = lines + ["      - name: Digest", "        if: always()",
                    "        run: |"]
    try:
        check_step_conditions(syn1)
        raise AssertionError("synthetic Digest condition was accepted")
    except ValueError as e:
        assert "Digest step gained a condition" in str(e), f"wrong negative message: {e}"
        print(f"PASS negative step-condition check: Digest with if rejected: {e}")
    # Negative test 2: upload-artifact lacks if: always() -> must fail.
    syn2 = [l for l in lines if not (l.startswith("        if:")
                                     and "always()" in l)]
    try:
        check_step_conditions(syn2)
        raise AssertionError("synthetic unconditional upload was accepted")
    except ValueError as e:
        assert "upload-artifact" in str(e), f"wrong negative message: {e}"
        print(f"PASS negative step-condition check: upload-artifact without "
              f"if: always() rejected: {e}")

    print(f"P603 shell emulation: PASS (real extracted shell blocks under bash; "
          f"stub vj-diag emits REAL-SHAPE fixture records; cargo stubbed — "
          f"no project binary built or run; 30 launches match journal order; "
          f"collect + selftest + digest all verified)")
    print(f"outputs were under (removed): {out}")


def negatives(scratch, bash):
    """Cheap negative checks: the REAL collect must fail on wrong order and
    wrong count. Run in copied sandboxes, then discarded."""
    env_extra = {"P603_FIXTURE": FAKE_VJ.replace("\\", "/"),
                 "BASE_SEED": str(BASE_SEED)}
    src = os.path.join(scratch, "p603_out_large_dense")

    # (a) wrong order: rotate the journal; collect must reject.
    bad = os.path.join(scratch, "neg_order")
    shutil.copytree(src, bad)
    with open(os.path.join(bad, "diag_order.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"1 {' '.join(reversed(tools.ARMS))}\n")
    env = dict(os.environ, OUT=bad.replace("\\", "/"), **env_extra)
    env["PATH"] = bad.replace("\\", "/") + ":" + env.get("PATH", "")
    r = run_script_text(block("Normalize collect"), env, scratch, bash)
    assert r.returncode != 0, "collect accepted a mutated journal order"
    print(f"negative order check: real collect rejected mutated journal "
          f"(rc={r.returncode}): {r.stderr.strip().splitlines()[-1]}")

    # (b) wrong count: remove one per-run stdout; collect must reject.
    bad = os.path.join(scratch, "neg_count")
    shutil.copytree(src, bad)
    os.remove(os.path.join(bad, "diag_large_dense_sefer_rep1.stdout"))
    env = dict(os.environ, OUT=bad.replace("\\", "/"), **env_extra)
    env["PATH"] = bad.replace("\\", "/") + ":" + env.get("PATH", "")
    r = run_script_text(block("Normalize collect"), env, scratch, bash)
    assert r.returncode != 0, "collect accepted a missing stdout (wrong count)"
    print(f"negative count check: real collect rejected 29-launch run "
          f"(rc={r.returncode}): {r.stderr.strip().splitlines()[-1]}")


if __name__ == "__main__":
    raise SystemExit(main())
