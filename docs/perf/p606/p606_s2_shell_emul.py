#!/usr/bin/env python3
"""P606 slot-2 shell-block emulator: run the REAL `run:` blocks of
p606_slot2.yml against a synthetic, cargo-free STUB judge.

Modeled on docs/perf/p604/p604_shell_emul.py (FROZEN; not imported): the
actual `run: |` shell blocks are EXTRACTED from docs/perf/p606/p606_slot2.yml
by parsing the yaml text (never retyped) and executed under a real bash
interpreter. Everything runs in a sandbox directory OUTSIDE the repo (system
temp); nothing is ever written under docs/perf/p606/results_s2/.

The judge is a STUB: a python helper behind a `vj-diag` bash shim that emits
a judge record of the CORRECT FIXTURE SHAPE — the record from the slot-2
fixtures (docs/perf/p606/fixtures_s2/, loaded via p606_s2_tools.load_fixtures
/ FIXTURE_FILES so the stub and the digest share ONE source of truth) for the
requested (arm, rep), with arm/seed substituted from the actual invocation
and the label checked against `p606s2_<arm>_rep<k>`. Fixture-only metadata
keys are stripped and the record carries a "fixture, not data" provenance
banner in the fixtures file itself. The stub respects the slot's invocation
contract
  env -u WJ_SPLIT -u WJ_PROF G1_TAIL_DIAG=1 WJ_P601_LABEL=p606s2_<arm>_rep<k> \
      "$OUT/vj-diag" large_dense <arm> <seed> 1
and writes its banner line plus ONE JSON record on stdout (no side files).

CARGO IS NEVER RUN: the real "Diag build" block is executed, but with a
stubbed `cargo` shim that fabricates the binary path — the emulator never
builds or runs any project binary; "$OUT/vj-diag" is the fake judge, so the
launches block exercises the REAL shell logic (commands.txt lines, per-run
.stdout/.stderr/.status capture, the cyclic-rotation journal emission)
without any Rust toolchain. The emulator asserts the step's literal command
line carries the exact feature set `production internals bench-internals
alloc-decommit large-dense-levers` and target-dir isolation
(CARGO_TARGET_DIR under $RUNNER_TEMP).

The Digest step runs the REAL docs/perf/p606/p606_s2_digest.py
(python3 with fallback to python) exactly as the yml does:
  python3 -B -I -X utf8 docs/perf/p606/p606_s2_digest.py --collect "$OUT"
and it must exit 0 on the emulated OUT dir (fail-closed contract).

Full-run mode (default, no arguments) verifies: exactly 20 launches; the
journal order matches p606_mech_rules.journal_order() AND the yml-emitted
diag_order.txt; every run has G1_TAIL_DIAG=1 and label p606s2_<arm>_rep<k>;
per-run diag_large_dense_<arm>_rep<k>.{stdout,stderr,status} exist; the REAL
Digest step (unconditional, runs under set -eu even if a launch rc != 0)
writes $OUT/digest.txt; upload-artifact carries exactly `if: always()` and
captures the OUT dir including host_thp.txt; no timing claims appear in any
run block. Negatives (each must FAIL the emulation, exit nonzero): a
substituted/tampered journal (diag_order.txt swapped); 19 runs instead of 20
(the stub drops one launch AND a removed stdout variant); a tampered record
that makes the real digest fail; a conditioned Digest step; an unconditional
upload-artifact; a timing claim injected into a run block.

Usage:
  python -B -I -X utf8 docs/perf/p606/p606_s2_shell_emul.py
Optional env: P606S2_EMUL_KEEP=1 keeps the sandbox (default: removed).
"""
from __future__ import annotations
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SLOT = os.path.join(HERE, "p606_slot2.yml")
BASE_SEED = 1000  # fixture seeds are 1000+rep; yml takes BASE_SEED as input
STEPS = ("Source identity and host", "Diag build", "Diag launches", "Digest")
FEATURES_WANT = "production internals bench-internals alloc-decommit large-dense-levers"
TARGET_DIR_ECHO = "CARGO_TARGET_DIR=$RUNNER_TEMP/p606s2-target-diag"
TIMING_RE = re.compile(
    r"\b(time|timing|timed|benchmark|benchmarked|benchmarking|wall[- ]clock|"
    r"hyperfine|perf\s+stat|duration[s]?\b)", re.IGNORECASE)
sys.path[:0] = [HERE]
import p606_s2_tools as tools        # noqa: E402  FIXTURE_FILES/load_fixtures/label_for
import p606_mech_rules as rules      # noqa: E402  journal_order() single source of truth

lines = open(SLOT, encoding="utf-8").read().splitlines()


# ---------------------------------------------------------------------------
# Yml static analysis
# ---------------------------------------------------------------------------
def check_features(yml_lines):
    """Cross-check the REAL yml build feature string against the exact
    required feature set and the p606_s2_tools FEATURES constant (drift must
    fail closed)."""
    feats = None
    for ln in yml_lines:
        if "cargo build --release --example g1_wild_judge --features" in ln:
            a = ln.index('"')
            b = ln.index('"', a + 1)
            feats = ln[a + 1:b]
            break
    assert feats is not None, "yml: no cargo build --features line found"
    assert feats == FEATURES_WANT, (
        f"yml build feature string drifted: {feats!r} != {FEATURES_WANT!r}")
    yml_set = set(feats.split())
    tools_set = set(tools.FEATURES.split())
    assert yml_set == tools_set, (
        "slot yml build features drift vs p606_s2_tools FEATURES constant: "
        f"yml={sorted(yml_set)} tools={sorted(tools_set)}")
    print(f"PASS feature cross-check: yml build features {sorted(yml_set)} == "
          f"required set == p606_s2_tools FEATURES")


def check_target_isolation(yml_lines):
    """The build must isolate its target dir under $RUNNER_TEMP (never the
    repo tree) — asserted on the literal yml build block."""
    bld = block("Diag build")
    assert TARGET_DIR_ECHO in bld, \
        "Diag build block lost the CARGO_TARGET_DIR bookkeeping line"
    assert 'export CARGO_TARGET_DIR="$RUNNER_TEMP/p606s2-target-diag"' in bld, \
        "Diag build block does not export the isolated CARGO_TARGET_DIR"
    assert RUNNER_TEMP_MARK  # (documentational; env contract set below)
    print("PASS target-dir isolation: CARGO_TARGET_DIR exported under "
          "$RUNNER_TEMP/p606s2-target-diag and bookkept into commands.txt")


RUNNER_TEMP_MARK = True


def check_step_conditions(yml_lines):
    """Parse every top-level step of the real yml and its step-level `if:`
    key: the Digest step must have NO if (unconditional Digest contract —
    it must run under set -eu even when a launch rc != 0, and must never be
    gated on the presence of any results/ archive), the upload-artifact step
    must have exactly `if: always()`, and no other step may carry any if.
    Raises ValueError on violation."""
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
    names = [n for n, _ in steps]
    assert "Digest" in names, "yml: Digest step missing"
    assert any(n.startswith("actions/upload-artifact") for n in names), \
        "yml: upload-artifact step missing"
    # The Digest run block must reference the digest script by --collect and
    # must NOT gate itself on any artifact/results presence.
    dig = block("Digest")
    assert "--collect" in dig and "p606_s2_digest.py" in dig, \
        "Digest block lost the real --collect invocation of p606_s2_digest.py"
    assert not re.search(r"\bif\s+\[.*results", dig), \
        "Digest block gates on the presence of a results archive"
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


def check_artifact(yml_lines):
    """upload-artifact must capture the slot-2 OUT dir (so host_thp.txt and
    all raw run files ship) under the p606s2-large_dense name."""
    i = next(i for i, l in enumerate(yml_lines)
             if l.strip().startswith("- uses: actions/upload-artifact"))
    tail = "\n".join(yml_lines[i:i + 8])
    assert "name: p606s2-large_dense" in tail, "artifact name drifted from p606s2-large_dense"
    assert "p606s2_out_large_dense" in tail, "artifact path does not capture the OUT dir"
    print("PASS artifact: actions/upload-artifact captures the OUT dir "
          "(including host_thp.txt) as p606s2-large_dense")


def all_step_names(yml_lines):
    return [l.strip()[len("- name: "):] for l in yml_lines
            if l.startswith("      - name: ")]


def check_no_timing(yml_lines):
    """Diag-only slot: NO timing claim of any kind may appear in any run
    block (no `time`, benchmark wording, durations)."""
    bad = []
    for name in all_step_names(yml_lines):
        body = block(name, yml_lines)
        m = TIMING_RE.search(body)
        if m:
            bad.append((name, m.group(0)))
    assert not bad, f"timing/benchmark wording found in run blocks: {bad}"
    print("PASS no-timing: no time/benchmark/duration wording in any run "
          "block (diag-only slot, no timing claim)")


# ---------------------------------------------------------------------------
# Run-block extraction (the REAL shell text, parsed from the yml)
# ---------------------------------------------------------------------------
def block(name, yml_lines=None):
    """Extract the `run: |` body of a named step from the real slot yaml."""
    src = lines if yml_lines is None else yml_lines
    for i, line in enumerate(src):
        if line.strip().startswith("- name: " + name):
            j = i + 1
            while src[j].strip() != "run: |":
                j += 1
            indent = len(src[j + 1]) - len(src[j + 1].lstrip())
            body = []
            k = j + 1
            while k < len(src) and (not src[k].strip()
                                    or len(src[k]) - len(src[k].lstrip()) >= indent):
                body.append(src[k][indent:] if src[k].strip() else "")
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
    scratch = tempfile.mkdtemp(prefix="p606s2-shell-emul-")
    keep = os.environ.get("P606S2_EMUL_KEEP") == "1"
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


# Stub judge: emits the fixture record of the EXACT fixtures_s2 shape for the
# requested (arm, rep); fixture-only metadata is stripped (the real collect
# rejects injected keys), arm/seed are substituted from the invocation, and
# the label must match p606s2_<arm>_rep<k>. Fixture content: "fixture, not
# data" / "synthetic control, not data" (banners live in the fixtures file).
STUB_JUDGE = r'''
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
if label != "p606s2_" + arm + "_rep" + str(rep):
    raise SystemExit("stub judge: label mismatch: " + str(label))
if os.environ.get("P606S2_FAIL_LABEL") == label:
    sys.stderr.write("stub judge: dropped launch (negative scenario)\n")
    raise SystemExit(9)
variant_of = {"sefer_stack_b": "sefer_stack_b", "mi": "mi",
              "p606_u256k": "p606_u256k_pass",
              "p606_p256k": "p606_p256k_in_band"}
want_variant = variant_of[arm]
fxdir = os.environ["P606S2_FIXTURES_DIR"]
idx = json.load(open(os.path.join(fxdir, "fixtures_index.json"), encoding="utf-8"))
rec = None
for fname, variant in sorted(idx["files"].items()):
    if variant != want_variant:
        continue
    for ln in open(os.path.join(fxdir, fname), encoding="utf-8"):
        ln = ln.strip()
        if not ln:
            continue
        r = json.loads(ln)
        if (r["arm"], r["rep"]) == (arm, rep):
            rec = r
            break
if rec is None:
    raise SystemExit("stub judge: no fixture record for " + arm + " rep " + str(rep))
# Fixture-only metadata keys must never reach the raw stdout (the real
# collect rejects injected keys: rep/slot_arm/label/host).
strip = set(idx["fixture_only_keys"]) | {"fixture_file", "label", "rep",
                                         "slot_arm", "host"}
out = {k: v for k, v in rec.items() if k not in strip}
out["arm"] = arm
out["seed"] = int(seed)
banner = rec.get("fixture_banner", "fixture, not data")
print("RESULT stub_judge=true fixture_record=" + arm + "_rep" + str(rep)
      + " banner=" + banner.replace(" ", "_"))
print(json.dumps(out, separators=(",", ":")))
'''


def make_fakes(scratch, shims):
    """Stub executables copied into a shim dir prepended to PATH so the
    launches and the build hit only the fakes."""
    helper = os.path.join(scratch, "stub_judge.py")
    with open(helper, "w", encoding="utf-8", newline="\n") as f:
        f.write(STUB_JUDGE)
    real_py = sys.executable.replace("\\", "/")
    write_sh(os.path.join(shims, "vj-diag"),
             f'#!/usr/bin/env bash\nexec "{real_py}" "{helper.replace(chr(92), "/")}" "$@"\n')
    write_sh(os.path.join(shims, "cargo"),
             '#!/usr/bin/env bash\n'
             'case "$1 $2" in "--version"*) echo cargo stub-version ;; esac\n'
             '[ "$1" = "build" ] || { echo "stub cargo: unexpected args: $*" >&2; exit 2; }\n'
             'mkdir -p "$CARGO_TARGET_DIR/release/examples"\n'
             'cp "$P606S2_FAKE_VJ_SRC" "$CARGO_TARGET_DIR/release/examples/g1_wild_judge"\n'
             'echo "stub cargo build: skipped; fabricated g1_wild_judge = fake vj-diag"\n')
    write_sh(os.path.join(shims, "git"),
             '#!/usr/bin/env bash\ncase "$*" in "rev-parse HEAD") echo synthetic-commit ;; '
             '"rev-parse HEAD^{tree}") echo synthetic-tree ;; *) echo "unexpected fake git args: $*" >&2; exit 2 ;; esac\n')
    write_sh(os.path.join(shims, "rustc"), '#!/usr/bin/env bash\necho rustc stub-version\n')
    # /proc/cpuinfo does not exist off-Linux: the grep shim fabricates the
    # model-name line only for that path; everything else goes to real grep.
    write_sh(os.path.join(shims, "grep"),
             '#!/usr/bin/env bash\n'
             'if [ "$1" = "-m1" ] && [ "$2" = "-E" ] && case "$4" in *cpuinfo) true;; *) false;; esac; then\n'
             '  echo "model name : stub-cpu-model (hermetic emulation)"\n'
             '  exit 0\n'
             'fi\n'
             'exec /usr/bin/grep "$@"\n')
    write_sh(os.path.join(shims, "python3"), f'#!/usr/bin/env bash\nexec "{real_py}" "$@"\n')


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


def pipeline_env(out, scratch, extra=None):
    env = dict(os.environ,
               OUT=out.replace("\\", "/"),
               BASE_SEED=str(BASE_SEED),
               SCENARIO="large_dense",
               RUNNER_TEMP=scratch.replace("\\", "/"),
               P606S2_FIXTURES_DIR=os.path.join(HERE, "fixtures_s2").replace("\\", "/"),
               P606S2_FAKE_VJ_SRC=os.path.join(scratch, "shims", "vj-diag").replace("\\", "/"),
               WJ_SPLIT="1", WJ_PROF="1")  # present on purpose: env -u must strip them
    env["PATH"] = os.path.join(scratch, "shims").replace("\\", "/") + ":" + env.get("PATH", "")
    if extra:
        env.update({k: v for k, v in extra.items()})
    return env


def run_pipeline(out, scratch, bash, expect_digest_ok=True, extra=None):
    """Run the REAL yml step blocks in order; Digest must succeed iff
    expect_digest_ok."""
    env = pipeline_env(out, scratch, extra)
    for name in STEPS:
        r = run_step(name, env, scratch, bash)
        digest_step = (name == "Digest")
        if digest_step and not expect_digest_ok:
            return env, r
        if r.returncode != 0:
            print(f"FAIL: step {name!r} exited {r.returncode}\n"
                  f"stdout: {r.stdout[-800:]}\nstderr: {r.stderr[-1200:]}")
            raise SystemExit(1)
        print(f"large_dense: {name}: rc=0")
    return env, None


def emulate(scratch, bash):
    shims = os.path.join(scratch, "shims")
    os.makedirs(shims, exist_ok=True)
    make_fakes(scratch, shims)
    out = os.path.join(scratch, "p606s2_out_large_dense")
    os.makedirs(out, exist_ok=True)
    env, _ = run_pipeline(out, scratch, bash)
    verify(out, env, scratch, bash)


# ---------------------------------------------------------------------------
# Full-run verification
# ---------------------------------------------------------------------------
def verify(out, env, scratch, bash):
    journal = [(rep, arm) for (arm, rep) in rules.journal_order()]
    assert len(journal) == 20, f"frozen journal must have 20 launches, got {len(journal)}"

    order_text = open(os.path.join(out, "diag_order.txt"), encoding="utf-8").read()
    want_order = "".join(f"{rep} " + " ".join(a for a, rr in rules.journal_order()
                                              if rr == rep) + "\n"
                         for rep in range(1, 6))
    assert order_text == want_order, "yml-emitted diag_order.txt != p606_mech_rules.journal_order()"
    assert order_text == tools.diag_order_text(), \
        "yml-emitted diag_order.txt != p606_s2_tools.diag_order_text() (drift)"
    print("PASS journal: yml diag_order.txt == p606_mech_rules.journal_order() "
          "== p606_s2_tools.diag_order_text() (20 launches, cyclic rotation)")

    for rep, arm in journal:
        base = f"diag_large_dense_{arm}_rep{rep}"
        for ext in (".stdout", ".stderr", ".status"):
            p = os.path.join(out, base + ext)
            assert os.path.isfile(p), f"missing per-run artifact: {base}{ext}"
        assert open(os.path.join(out, base + ".status"), encoding="utf-8").read().strip() == "0", \
            f"nonzero status: {base}"
    n_stdout = len([n for n in os.listdir(out) if n.endswith(".stdout")])
    assert n_stdout == 20, f"expected exactly 20 .stdout files, got {n_stdout}"
    print("PASS launches: exactly 20 runs; every diag_large_dense_<arm>_rep<k>"
          ".{stdout,stderr,status} present with rc=0")

    cmds = open(os.path.join(out, "commands.txt"), encoding="utf-8").read().splitlines()
    assert cmds[0] == TARGET_DIR_ECHO, \
        f"commands.txt line 1 must bookkeep the isolated target dir, got {cmds[0]!r}"
    build_lines = [l for l in cmds if l.startswith("cargo build ")]
    assert len(build_lines) == 1, f"commands.txt: expected the real cargo build line, got {build_lines}"
    assert build_lines[0] == ('cargo build --release --example g1_wild_judge '
                              f'--features "{FEATURES_WANT}"'), \
        f"commands.txt build line wrong: {build_lines[0]}"
    launches = [l for l in cmds if l.startswith("env -u WJ_SPLIT -u WJ_PROF G1_TAIL_DIAG=1 ")]
    assert len(launches) == 20, f"commands.txt: expected 20 real launch lines, got {len(launches)}"
    for (rep, arm), got in zip(journal, launches):
        lab = tools.label_for(rep, arm)
        assert lab.startswith("p606s2_"), f"bad label prefix: {lab}"
        seed = BASE_SEED + rep
        want = (f'env -u WJ_SPLIT -u WJ_PROF G1_TAIL_DIAG=1 WJ_P601_LABEL="{lab}" '
                f'"{env["OUT"]}/vj-diag" "large_dense" "{arm}" "{seed}" 1 > '
                f'"{env["OUT"]}/diag_large_dense_{arm}_rep{rep}.stdout" 2> '
                f'"{env["OUT"]}/diag_large_dense_{arm}_rep{rep}.stderr"')
        assert got == want, f"commands.txt launch line mismatch at rep {rep} {arm}:\n got: {got}\nwant: {want}"
    assert all("G1_TAIL_DIAG=1" in l for l in launches), \
        "every launch line must carry G1_TAIL_DIAG=1"
    print("PASS commands.txt: isolated-target bookkeeping + exact build line "
          "(feature superset) + 20 launch lines, every one G1_TAIL_DIAG=1 with "
          "label p606s2_<arm>_rep<k> and seed BASE_SEED+rep")

    sha = open(os.path.join(out, "vj-diag.sha256"), encoding="utf-8").read().split()[0]
    assert sha == hashlib.sha256(open(os.path.join(out, "vj-diag"), "rb").read()).hexdigest(), \
        "vj-diag.sha256 mismatch for the stubbed binary"
    thp = os.path.join(out, "host_thp.txt")
    assert os.path.isfile(thp) and os.path.getsize(thp) > 0, \
        "host_thp.txt not captured by the Source identity and host step (D6)"
    print("PASS vj-diag.sha256 + host_thp.txt: bookkept and captured (D6)")

    rows = [json.loads(l) for l in open(os.path.join(out, "diag.jsonl"), encoding="utf-8") if l.strip()]
    assert len(rows) == 20, f"diag.jsonl rows: {len(rows)}"
    assert [(r["rep"], r["slot_arm"]) for r in rows] == journal, \
        "diag.jsonl order does not match p606_mech_rules.journal_order()"
    assert all(r["label"] == f"p606s2_{r['slot_arm']}_rep{r['rep']}" for r in rows), \
        "diag.jsonl labels are not p606s2_<arm>_rep<k>"
    manifest = json.load(open(os.path.join(out, "manifest.json"), encoding="utf-8"))
    assert manifest["slot"] == "p606s2" and manifest["series"] == "diag_only", manifest.get("slot")
    assert manifest["arms"] == list(rules.SLOT2_ARMS), "manifest arms not canonical order"
    assert manifest["diag_reps"] == 5 and len(manifest["records"]) == 20
    print("PASS collect: 20 records in frozen journal order, labels p606s2_*, "
          "manifest slot=p606s2 series=diag_only")

    dp = os.path.join(out, "digest.txt")
    assert os.path.isfile(dp), "digest step did not write $OUT/digest.txt"
    dtext = open(dp, encoding="utf-8").read()
    assert dtext.strip(), "$OUT/digest.txt is empty"
    assert "GENERATED:P606-S2" in dtext, "digest.txt missing GENERATED:P606-S2 marks"
    assert "fixture, not data" not in dtext and "synthetic control, not data" not in dtext, \
        "fixture banners leaked into the generated digest"
    print(f"digest.txt: present ({len(dtext.splitlines())} lines, GENERATED:P606-S2 marks found)")

    # Unconditionality of the Digest step, demonstrated behaviorally: a
    # launch rc != 0 (dropped launch) must STILL run the digest, which then
    # fails closed — i.e. the digest step executes under set -eu regardless.
    neg_drop = os.path.join(scratch, "neg_dropped_launch")
    os.makedirs(neg_drop, exist_ok=True)
    _, r = run_pipeline(neg_drop, scratch, bash, expect_digest_ok=False,
                        extra={"P606S2_FAIL_LABEL": tools.label_for(2, "mi")})
    assert r is not None and r.returncode != 0, \
        "dropped-launch run: the real digest did NOT fail closed (it accepted 19 good runs + 1 rc=9)"
    drop_log = open(os.path.join(neg_drop, "digest.txt"), encoding="utf-8").read()
    assert "nonzero return code 9" in drop_log, \
        f"digest failed for the wrong reason: {drop_log[-300:]}"
    print("PASS unconditional Digest under failure: with one dropped launch "
          "(rc=9) the Digest step STILL executed (unconditional) and the real "
          "digest failed closed on the nonzero rc")

    negatives(scratch, bash)

    check_features(lines)
    check_target_isolation(lines)
    check_artifact(lines)
    check_no_timing(lines)
    steps = check_step_conditions(lines)
    print(f"PASS step conditions: {len(steps)} steps parsed; Digest "
          "unconditional (no if, not gated on any results/ archive), "
          "upload-artifact if: always(), no other step conditional")

    step_condition_negatives()
    timing_negative()

    print("P606 slot-2 shell emulation: PASS (real extracted shell blocks "
          "under bash; stub vj-diag emits REAL-SHAPE fixtures_s2 records; "
          "cargo stubbed — no project binary built or run; 20 launches match "
          "p606_mech_rules.journal_order(); the REAL p606_s2_digest.py "
          "--collect passed and all negatives fail closed)")
    print(f"outputs were under (removed): {out}")


# ---------------------------------------------------------------------------
# Negatives: each must FAIL (detected and reported, nonzero exit)
# ---------------------------------------------------------------------------
def negatives(scratch, bash):
    """Cheap negative checks: the REAL digest --collect must fail on a
    tampered journal, a 19-run count, and a tampered record. Each runs in a
    copied sandbox, then discarded."""
    src = os.path.join(scratch, "p606s2_out_large_dense")

    def run_digest_on(bad):
        env = pipeline_env(bad, scratch)
        r = run_script_text(block("Digest"), env, scratch, bash)
        # The yml Digest block redirects stdout+stderr into $OUT/digest.txt.
        log = open(os.path.join(bad, "digest.txt"), encoding="utf-8").read().strip().splitlines()
        return r, (log[-1] if log else "")

    # (1) substituted/tampered journal: diag_order.txt swapped at rep 1.
    bad = os.path.join(scratch, "neg_order")
    shutil.copytree(src, bad)
    with open(os.path.join(bad, "diag_order.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"1 {' '.join(reversed(rules.SLOT2_ARMS))}\n"
                + tools.diag_order_text().split("\n", 1)[1])
    r, tail = run_digest_on(bad)
    assert r.returncode != 0, "real digest accepted a substituted journal order"
    print(f"negative journal check: real digest rejected tampered diag_order.txt "
          f"(rc={r.returncode}): {tail}")

    # (2) 19 runs instead of 20: one stdout removed from the OUT copy.
    bad = os.path.join(scratch, "neg_count")
    shutil.copytree(src, bad)
    os.remove(os.path.join(bad, f"diag_large_dense_mi_rep1.stdout"))
    r, tail = run_digest_on(bad)
    assert r.returncode != 0, "real digest accepted a 19-run OUT dir"
    print(f"negative count check: real digest rejected 19-launch run "
          f"(rc={r.returncode}): {tail}")

    # (3) tampered record: flip bytes in one judge stdout -> digest fails.
    bad = os.path.join(scratch, "neg_record")
    shutil.copytree(src, bad)
    p = os.path.join(bad, f"diag_large_dense_mi_rep2.stdout")
    b = bytearray(open(p, "rb").read())
    b[len(b) // 2] ^= 0xFF
    open(p, "wb").write(bytes(b))
    r, tail = run_digest_on(bad)
    assert r.returncode != 0, "real digest accepted a tampered judge record"
    print(f"negative record check: real digest rejected tampered record bytes "
          f"(rc={r.returncode}): {tail}")


def step_condition_negatives():
    """Static negatives: a conditioned Digest step and an unconditional
    upload-artifact must both be rejected by the step-condition checker."""
    syn1 = lines + ["      - name: Digest", "        if: always()",
                    "        run: |"]
    try:
        check_step_conditions(syn1)
        raise AssertionError("synthetic Digest condition was accepted")
    except ValueError as e:
        assert "Digest step gained a condition" in str(e), f"wrong negative message: {e}"
        print(f"PASS negative step-condition check: Digest with if rejected: {e}")
    syn2 = [l for l in lines if not (l.startswith("        if:")
                                     and "always()" in l)]
    try:
        check_step_conditions(syn2)
        raise AssertionError("synthetic unconditional upload was accepted")
    except ValueError as e:
        assert "upload-artifact" in str(e), f"wrong negative message: {e}"
        print(f"PASS negative step-condition check: upload-artifact without "
              f"if: always() rejected: {e}")


def timing_negative():
    """Static negative: injecting timing wording into a run block must trip
    the no-timing checker."""
    syn = lines + ["      - name: Timing probe (synthetic negative)",
                   "        run: |",
                   "          time python3 x"]
    try:
        check_no_timing(syn)
        raise AssertionError("injected timing claim was accepted")
    except AssertionError as e:
        if "timing/benchmark wording" not in str(e):
            raise
        print(f"PASS negative no-timing check: injected 'time' rejected: {e}")


if __name__ == "__main__":
    raise SystemExit(main())
