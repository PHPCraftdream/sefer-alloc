#!/usr/bin/env python3
"""P622 slot shell emulator (task #555; carve-first D0 diagnostic slot).

Runs the REAL `run: |` shell blocks of `.github/workflows/p622_slot.yml`
(extracted verbatim from the yml text, never retyped) under a real bash
against a synthetic, cargo-free STUB judge, covering all six matrix
scenarios (grow64, growmix, regrow, grow1k, wild, phase): machine-class
snapshot BEFORE the modeled `actions/checkout@v4` clean (the P624 lesson:
`clean: true` deletes $OUT, so the snapshot must live in $RUNNER_TEMP),
identity/build/smoke, 5 feature-on repetitions x 3 arms in the fixed block
order, then 12 anchor passes alternating odd 1->2 / even 2->1 - 39 raw
launches, order lines and journal records per scenario (234 total). The
stub judge emits a RESULT-preamble raw file whose record passes `smoke`,
`absorb`, `validate` and the single-scenario `reduce` (all oracles,
fixture case `continue_yyy`, anchor ratio 1.0).

The sandbox mirrors GitHub Actions and lives OUTSIDE the repo (system
temp): workspace = <root>/repo (GITHUB_WORKSPACE), RUNNER_TEMP =
<root>/runner_temp OUTSIDE the workspace, OUT = $GITHUB_WORKSPACE/
p622_out_$SCENARIO. `checkout_clean()` models clean:true (git clean
-ffdx) by deleting every untracked file under the workspace between the
machine step and the source step; the emulator asserts the machine step
wrote NOTHING under the workspace. Steps run under GitHub's default Linux
shell `bash -e {0}`: the generated preamble is ONLY `set -e`; each block
keeps its own `set -euo pipefail` exactly as written; a model self-check
proves `set -e` alone swallows `false | true` while pipefail fails it.

Fail-closed negatives: two JSON lines in a raw file (absorb), a tampered
journal record (validate), a malformed RESULT preamble (absorb), a
machine.txt without cpu_model:/cpu: (machine), the `bash -e` pipefail
model, and a counterfactual yml (env P622_EMUL_YML, READ-ONLY) whose
machine snapshot is written under $OUT - it must die in the source step
after checkout clean.

Usage:  python -B -I -X utf8 docs/perf/p622/p622_slot_shell_emul.py
        (or via `p622_slot_tools.py --emul`). Optional env P622_EMUL_KEEP=1
        keeps the sandbox; P622_EMUL_BASH overrides bash; P622_EMUL_YML
        overrides the workflow yml READ-ONLY (counterfactual runs).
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
YML = os.environ.get("P622_EMUL_YML") or os.path.join(
    REPO, ".github", "workflows", "p622_slot.yml"
)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import p622_slot_tools as tools  # noqa: E402
import p622_slot_fixtures as fixtures  # noqa: E402

SCENARIOS = tools.SCENARIOS
FEATURE_ON_ARMS = tools.FEATURE_ON_ARMS
ANCHOR_ARMS = tools.ANCHOR_ARMS
N_FEATURE_ON_REPS = tools.N_FEATURE_ON_REPS
N_ANCHOR_REPS = tools.N_ANCHOR_REPS
RECORDS = tools.RECORDS_PER_SCENARIO
CLASS_9V74 = "AMD EPYC 9V74 80-Core Processor"
MODULE_FILES = {
    "p454": ("p454_slot_tools.py",),
    "p608": ("p608_slot_tools.py",),
    "p610": ("p610_slot_tools.py",),
    "p622": (
        "p622_slot_tools.py", "p622_ir_check.py", "p622_slot_fixtures.py",
        "p622_outcome_fold_check.py", "p622_slot_shell_emul.py",
    ),
}
HOT_REL = tools.HOT_REL
PRED_REL = tools.PREDICTOR_REL
STEP_MACHINE = ("Record machine class (first step, before checkout; "
                "fail-closed only if CPU model undefined)")
STEP_SOURCE = "Source identity and machine class (after checkout; fail-closed)"
STEP_BUILD = "Build the feature-on and feature-off judge binaries once"
STEP_SMOKE = ("Smoke every arm (strict raw contract, fail closed; "
              "one process per launch)")
STEP_FEATURE = ("Feature-on queue (5 repetitions x fixed block order "
                "sefer_carve0, sefer_carve1, sefer_carve_cond)")
STEP_ANCHOR = "Anchor queue (12 paired passes alternating sefer/sefer_control order)"
STEP_IR = ("Cold-refill Ir profiles (wild job only; Callgrind on the same "
           "host, diagnostic build)")
STEP_VALIDATE = ("Validate records (schema, package phases, R26-4, R30-8, "
                 "reproduction oracles, fail closed)")
STEP_REDUCE = ("Reduce (per-scenario diagnostics; combined verdict after "
               "all six jobs plus Ir file)")
STUB = r'''
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(
    os.path.join(here, "..", "repo", "docs", "perf", "p622")))
import p622_slot_fixtures as fx
scenario, arm = sys.argv[1], sys.argv[2]
seed, scale = int(sys.argv[3]), int(sys.argv[4])
assert scale == 1, "stub: scale must be 1"
cfg = fx.load_case_params("continue_yyy")
rec = fx.synthetic_record(scenario, arm, 1, "x", 1, cfg)
for k in ("queue", "rep", "position"):
    rec.pop(k, None)  # the real judge does not emit them; absorb attaches them
rec["seed"] = seed
rec["scale"] = 1
sys.stdout.write("RESULT seed=%d\nRESULT elapsed_ns=1\n" % seed)
sys.stdout.write(json.dumps(rec, separators=(",", ":"), allow_nan=False) + "\n")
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
    first_name = next(ln.strip() for ln in yml_text.splitlines()
                      if ln.strip().startswith("- name:"))
    assert first_name == "- name: " + STEP_MACHINE, \
        "first named step is not the machine-class step"
    machine = "\n".join(step_block(YML, STEP_MACHINE))
    for token in ("cpu_model", "cpu_vcpus", "cpu_flags", "cpu_microcode",
                  "kernel", "THP enabled", "THP defrag", "NUMA",
                  "runner_image", "p622_machine_"):
        assert token in machine, "machine block missing " + token
    for bad in ("$OUT", "GITHUB_WORKSPACE", "github.workspace"):
        assert bad not in machine, \
            "machine block must not reference %s (checkout clean would wipe it)" % bad
    source = "\n".join(step_block(YML, STEP_SOURCE))
    assert "p622_slot_tools.py machine" in source
    assert "production internals bench-internals carve-first alloc-decommit" in source
    assert "production internals bench-internals alloc-decommit" in source
    build = "\n".join(step_block(YML, STEP_BUILD))
    for name in ("WJ_PHASE_DIAG=1", "WJ_P622_D0_DIAG=1", "CARGO_TARGET_DIR", "g1_wild_judge",
                 "production internals bench-internals carve-first "
                 "alloc-decommit",
                 "production internals bench-internals alloc-decommit"):
        assert name in build, "build block missing " + name
    for name in FEATURE_ON_ARMS:
        assert name in yml_text, "yml missing feature-on arm " + name
    smoke = "\n".join(step_block(YML, STEP_SMOKE))
    for arm in ("sefer", "sefer_control") + FEATURE_ON_ARMS:
        assert arm in smoke, "smoke block missing arm " + arm
    assert "env -i" in smoke
    feature = "\n".join(step_block(YML, STEP_FEATURE))
    assert "p622_slot_tools.py absorb" in feature and "order.txt" in feature
    anchor = "\n".join(step_block(YML, STEP_ANCHOR))
    assert "-eq 39" in anchor, "anchor block missing the 39-line assertion"
    ir_block = "\n".join(step_block(YML, STEP_IR))
    for tok in ("set -euo pipefail", 'if [ "$SCENARIO" != "wild" ]',
                "valgrind --tool=callgrind", "--compress-pos=no",
                '--callgrind-out-file="$OUT/callgrind-${SCENARIO}-${arm}.out"',
                "ir-record-${arm}.json", "p622_ir_check.py check",
                "--carve0-callgrind", "--cond-callgrind",
                "--carve0-record", "--cond-record", "ir_check.json",
                "valgrind_version.txt", "$OUT/bin/g1_wild_judge_on",
                "env -i", "sudo apt-get install -y valgrind"):
        assert tok in ir_block, "Ir step block missing " + tok
    validate = "\n".join(step_block(YML, STEP_VALIDATE))
    assert 'validate --dir "$OUT" --scenario "$SCENARIO"' in validate
    reduce_block = "\n".join(step_block(YML, STEP_REDUCE))
    assert 'reduce --dir "$OUT" --scenario "$SCENARIO"' in reduce_block
    for bad in ("pull_request:", "push:", "schedule:"):
        for ln in yml_text.splitlines():
            if not ln.lstrip().startswith("#"):
                assert bad not in ln, "non-manual trigger %r present" % bad
    assert "workflow_dispatch:" in yml_text
    assert "cargo tree --color never" in yml_text
    blocks = re.findall(r"run: \|\n((?:[ \t]+.*\n)+)", yml_text)
    assert blocks, "no run: | blocks found"
    for block in blocks:
        assert "pipefail" in block, "run: | block without pipefail"
    m = re.search(r"retention-days:\s*(\d+)", yml_text)
    assert m and int(m.group(1)) <= 90, "retention-days must be <= 90"
    print("PASS yml static checks: machine step first and $OUT-free, "
          "identity/parse, feature-on/off diagnostic builds (WJ_PHASE_DIAG=1 "
          "WJ_P622_D0_DIAG=1), 5 arms, env -i launches, "
          "absorb/order/validate/reduce, 39-line assertion, cold-refill Ir "
          "Callgrind step (wild job only), manual-only "
          "trigger, pipefail in every run block, retention<=90")


def _rel(path, base):
    return os.path.relpath(path, base).replace("\\", "/")


def _copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)


def write_sandbox(root):
    repo = os.path.join(root, "repo")
    for d, names in MODULE_FILES.items():
        for name in names:
            _copy(os.path.join(REPO, "docs", "perf", d, name),
                  os.path.join(repo, "docs", "perf", d, name))
    shutil.copytree(
        os.path.join(HERE, "fixtures"),
        os.path.join(repo, "docs", "perf", "p622", "fixtures"),
    )
    for rel in (HOT_REL, PRED_REL):
        _copy(os.path.join(REPO, rel.replace("/", os.sep)),
              os.path.join(repo, rel.replace("/", os.sep)))
    wf_dir = os.path.join(repo, ".github", "workflows")
    os.makedirs(wf_dir)
    shutil.copyfile(YML, os.path.join(wf_dir, "p622_slot.yml"))
    with open(os.path.join(repo, "Cargo.toml"), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write(
            '# synthetic Cargo.toml (emul; not the real manifest)\n'
            '[package]\nname = "sefer-alloc"\nversion = "0.3.0"\n\n'
            '[features]\n'
            'production = ["alloc-global", "alloc-xthread", '
            '"alloc-decommit", "fastbin", "alloc-segment-directory", '
            '"primordial-lazy-commit", "large-cache-adaptive", '
            '"small-pool-adaptive", "compact-segment-prefix"]\n'
        )
    with open(os.path.join(repo, "Cargo.lock"), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write('# synthetic Cargo.lock (emul)\npackage "sefer-alloc" 0.3.0\n')
    stubs = os.path.join(root, "stubs")
    os.makedirs(stubs)
    with open(os.path.join(stubs, "stub.py"), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write(STUB)
    tracked = set()
    for dirpath, _dirnames, filenames in os.walk(repo):
        for name in filenames:
            tracked.add(_rel(os.path.join(dirpath, name), repo))
    return repo, tracked


def checkout_clean(repo, tracked):
    """Model actions/checkout@v4 clean:true (git clean -ffdx): delete every
    untracked file under the workspace and prune now-empty directories.
    Never touches anything outside the workspace (e.g. RUNNER_TEMP)."""
    removed = 0
    for dirpath, _dirnames, filenames in os.walk(repo, topdown=False):
        rel_dir = _rel(dirpath, repo)
        for name in filenames:
            rel = name if rel_dir == "." else rel_dir + "/" + name
            if rel not in tracked:
                os.remove(os.path.join(dirpath, name))
                removed += 1
        if rel_dir != ".":
            try:
                os.rmdir(dirpath)
            except OSError:
                pass
    return removed


def _shim_text(body):
    return "#!/bin/sh\n" + body.strip() + "\n"


def write_shims(root):
    py = sys.executable.replace("\\", "/")
    bin_ = os.path.join(root, "shims")
    os.makedirs(bin_)

    def put(name, body):
        path = os.path.join(bin_, name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(_shim_text(body))
        os.chmod(path, 0o755)

    for name in ("python3", "python"):
        # Windows Python translates \n to \r\n on a redirected stdout
        # (os.linesep); a Linux runner never does. The shim strips the CRs
        # so emulated files carry LF exactly as on CI, while pipefail keeps
        # the interpreter's exit status.
        put(name, 'set -o pipefail\nexec "%s" "$@" | tr -d \'\\r\'\nexit $?\n'
            % py)
    put("tr", 'if [ -x /usr/bin/tr ]; then exec /usr/bin/tr "$@"; fi\n'
        'exec /bin/tr "$@"\n')
    put("cargo", r'''
cmd=""
prev=""
color_never=0
ex=""
for a in "$@"; do
  case "$a" in
    -*) ;;
    *) if [ -z "$cmd" ]; then cmd="$a"; fi ;;
  esac
  if [ "$prev" = "--color" ] && [ "$a" = "never" ]; then color_never=1; fi
  if [ "$prev" = "--example" ]; then ex="$a"; fi
  prev="$a"
done
if [ "$cmd" = "-V" ] || [ "$cmd" = "--version" ]; then
  echo "cargo 1.100.0 (emul)"
  exit 0
fi
if [ "$cmd" = "tree" ]; then
  if [ "$color_never" = 1 ]; then
    printf 'sefer-alloc v0.3.0 (emul)\n'
    printf '\342\224\224\342\200\200\342\200\211sefer-alloc-core v0.3.0 (emul)\n'
  else
    printf '\033[2m\342\224\224\342\200\200\033[0m sefer-alloc v0.3.0 (emul)\n'
    printf '\033[96m[dev-dependencies]\033[39m\n'
    printf '\033[2m\342\224\224\342\200\200\033[0m sefer-alloc-core v0.3.0 (emul)\n'
  fi
  exit 0
fi
if [ "$cmd" = "build" ]; then
  : "${CARGO_TARGET_DIR:?cargo emul: CARGO_TARGET_DIR must be set}"
  : "${P622_EMUL_STUB:?cargo emul: P622_EMUL_STUB must be set}"
  : "${P622_EMUL_PY:?cargo emul: P622_EMUL_PY must be set}"
  if [ -z "$ex" ]; then
    echo "cargo emul: no --example in build args" >&2
    exit 2
  fi
  d="$CARGO_TARGET_DIR/release/examples"
  mkdir -p "$d"
  f="$d/$ex"
  {
    printf '#!/bin/sh\n'
    printf '# example: %s (absolute paths embedded at build time; the\n' "$ex"
    printf '# workflow launches via env -i, so no other env is relied on)\n'
    printf 'exec "%s" -B "%s" "$@"\n' "$P622_EMUL_PY" "$P622_EMUL_STUB"
  } > "$f"
  chmod 755 "$f"
  exit 0
fi
echo "cargo emul: unsupported subcommand: $cmd" >&2
exit 2
''')
    put("valgrind", r'''
if [ "$1" = "--version" ]; then
  echo "valgrind-3.22.0 (emul)"
  exit 0
fi
outfile=""
bin=""
target_args=""
seen_bin=0
for a in "$@"; do
  case "$a" in
    --callgrind-out-file=*) outfile="${a#--callgrind-out-file=}" ;;
    --*) ;;
    *)
      if [ "$seen_bin" = 0 ]; then
        bin="$a"
        seen_bin=1
      else
        if [ -z "$target_args" ]; then target_args="$a"; else target_args="$target_args $a"; fi
      fi
      ;;
  esac
done
: "${outfile:?valgrind emul: no --callgrind-out-file}"
set -- $target_args
scenario="$1"
arm="$2"
seed="$3"
scale="$4"
cond=0
if [ "$arm" = "sefer_carve_cond" ]; then cond=1; fi
{
  echo "version: 1"
  echo "creator: valgrind-3.22.0 (emul)"
  echo "pid: 1"
  echo "cmd: $bin $target_args"
  echo "positions: line"
  echo ""
  echo "events: Ir"
  echo ""
  echo "ob=(1) /emul/g1_wild_judge"
  echo "fl=(1) hot.rs"
  echo "fn=(1) sefer_registry::registry::heap_core::alloc::hot::refill_magazine_miss"
  echo "cfi=(2) carve_cond_predictor.rs"
  echo "cfn=(2) sefer_registry::registry::heap_core::alloc::carve_cond_predictor::cond_miss_begin"
  echo "calls=600 0"
  echo "0 12"
  echo "cfn=(3) sefer_registry::registry::heap_core::alloc::batch::finish_magazine_refill"
  echo "calls=600 0"
  echo "0 89988"
  if [ "$cond" = 1 ]; then
    echo "cfn=(4) sefer_registry::registry::heap_core::alloc::hot::refill_magazine_slow_conditional_observe"
    echo "calls=500 0"
    echo "0 2000"
  fi
  echo "0 10000"
  echo ""
  echo "fn=(2)"
  echo "0 12"
  echo ""
  echo "fn=(3)"
  echo "0 89988"
  if [ "$cond" = 1 ]; then
    echo ""
    echo "fn=(4)"
    echo "0 3000"
    echo ""
    echo "fn=(5) sefer_registry::registry::heap_core::alloc::carve_cond_predictor::note_would_verdict"
    echo "0 5000"
    echo ""
    echo "fn=(6) sefer_registry::registry::heap_core::alloc::carve_cond_predictor::observe_served_refill"
    echo "0 4000"
  fi
} > "$outfile"
exec "$bin" $target_args
''')
    put("git", r'''
if [ "$1" = "rev-parse" ] && [ "$2" = "HEAD" ]; then
  echo "ab02f0775eaaeac2427d823765888126387636fe"
  exit 0
fi
if [ "$1" = "rev-parse" ] && [ "$2" = "HEAD^{tree}" ]; then
  echo "cd11e8866fccbdd3728894866999237487746cd7"
  exit 0
fi
if [ "$1" = "status" ] && [ "$2" = "--short" ]; then
  exit 0
fi
exit 0
''')
    put("rustc", r'''
if [ "$1" = "--version" ]; then
  echo "rustc 1.100.1 (emul)"
fi
exit 0
''')
    put("lscpu", r'''
echo "Model name: AMD EPYC 9V74 80-Core Processor"
echo "NUMA node(s): 1"
echo "NUMA node0 CPU(s): 0-3"
''')
    put("nproc", 'echo "4"')
    put("uname", 'echo "Linux 6.8.0-emul synthetic x86_64 GNU/Linux"')
    put("hostname", 'echo "emul-host"')
    put("grep", r'''
pat=""
for a in "$@"; do
  case "$a" in
    -*) ;;
    *) if [ -z "$pat" ]; then pat="$a"; fi ;;
  esac
done
case "$*" in
  *"/proc/cpuinfo"*)
    case "$pat" in
      *"model name"*)
        printf 'model name\t: AMD EPYC 9V74 80-Core Processor\n'
        exit 0
        ;;
      "^flags"*|"flags"*)
        printf 'flags\t\t: fpu vme de pse synthetic\n'
        exit 0
        ;;
      "^microcode"*|"microcode"*)
        printf 'microcode\t: 0x1\n'
        exit 0
        ;;
    esac
    exit 1
    ;;
esac
if [ -x /usr/bin/grep ]; then
  exec /usr/bin/grep "$@"
fi
exec /bin/grep "$@"
''')
    put("cat", r'''
case "$*" in
  *"transparent_hugepage/enabled"*)
    printf 'always [madvise] never\n'
    exit 0
    ;;
  *"transparent_hugepage/defrag"*)
    printf 'always defer defer+madvise [madvise] never\n'
    exit 0
    ;;
esac
if [ -x /usr/bin/cat ]; then
  exec /usr/bin/cat "$@"
fi
exec /bin/cat "$@"
''')
    if not shutil.which("sha256sum"):
        put("sha256sum", r'''
for f in "$@"; do
  exec "%s" -B -c "import hashlib,sys;h=hashlib.sha256();h.update(open(sys.argv[1],'rb').read());print(h.hexdigest()+'  '+sys.argv[1])" "$f"
done
''' % py)
    return bin_


def _msys(path):
    path = os.path.abspath(path).replace("\\", "/")
    if len(path) > 2 and path[1] == ":":
        return "/" + path[0].lower() + path[2:]
    return path


def _bash():
    cand = os.environ.get("P622_EMUL_BASH")
    cands = [cand] if cand else []
    for sub in (r"Git\usr\bin\bash.exe", r"Git\bin\bash.exe"):
        cands.append(os.path.join(os.environ.get("ProgramFiles", ""), sub))
    cands.append("bash")
    for c in cands:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return shutil.which(c) or c
    raise AssertionError("no bash found for the emulator")


def run_body(body, repo, bin_, home, out, scenario, runner_temp, script_dir,
             stub_py, name):
    """Model GitHub's default Linux shell `bash -e {0}`: the preamble is
    ONLY `set -e` (no -u, no pipefail); the run block itself sets -u /
    pipefail as written in the yml. The script lives OUTSIDE the workspace."""
    script = os.path.join(script_dir, "emul_%s.sh" % re.sub(r"\W+", "_", name)[:48])
    with open(script, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(
            'set -e\n'
            'export PATH="%s:$PATH"\n'
            'export HOME="%s"\n'
            'export GITHUB_WORKSPACE="%s"\n'
            'export RUNNER_TEMP="%s"\n'
            'export P622_EMUL_STUB="%s"\n'
            'export P622_EMUL_PY="%s"\n'
            'cd "%s"\n'
            'export OUT="%s"\n'
            'export SCENARIO="%s"\n'
            'export SEED="1"\n%s\n'
            % (
                _msys(bin_), _msys(home), _msys(repo), _msys(runner_temp),
                _msys(stub_py), _msys(sys.executable),
                repo.replace("\\", "/"), _msys(out), scenario,
                "\n".join(body),
            )
        )
    return subprocess.run(
        [_bash(), os.path.abspath(script)], capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=3600,
    )


def run_step(step, repo, bin_, home, out, scenario, runner_temp, script_dir,
             stub_py):
    return run_body(step_block(YML, step), repo, bin_, home, out, scenario,
                    runner_temp, script_dir, stub_py, step)


def bash_model_check(script_dir, bin_):
    """Prove the `bash -e {0}` model: without pipefail a failed pipeline is
    swallowed; with pipefail the same pipeline fails."""
    cases = (
        ("no_pipefail", "false | true\n", 0),
        ("pipefail", "set -o pipefail\nfalse | true\n", 1),
    )
    rcs = []
    for name, body, _want in cases:
        script = os.path.join(script_dir, "model_%s.sh" % name)
        with open(script, "w", encoding="utf-8", newline="\n") as fh:
            fh.write('set -e\nexport PATH="%s:$PATH"\n%s' % (_msys(bin_), body))
        p = subprocess.run(
            [_bash(), os.path.abspath(script)], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60,
        )
        rcs.append(p.returncode)
    assert rcs[0] == 0, "bash model: `set -e` + `false | true` must exit 0 (got %d)" % rcs[0]
    assert rcs[1] != 0, "bash model: pipefail + `false | true` must exit non-zero"
    print(
        "PASS bash model (`bash -e {0}`): set -e alone swallows `false | true` "
        "(rc=%d); with pipefail it fails (rc=%d)" % (rcs[0], rcs[1])
    )


def repo_files(repo):
    out = set()
    for dirpath, _dirnames, filenames in os.walk(repo):
        for name in filenames:
            out.add(_rel(os.path.join(dirpath, name), repo))
    return out


def emul():
    global YML
    static_checks()
    root = tempfile.mkdtemp(prefix="p622_emul_")
    try:
        repo, tracked = write_sandbox(root)
        bin_ = write_shims(root)
        home = os.path.join(root, "home")
        os.makedirs(home)
        runner_temp = os.path.join(root, "runner_temp")
        os.makedirs(runner_temp)
        script_dir = os.path.join(root, "scripts")
        os.makedirs(script_dir)
        stub_py = os.path.join(root, "stubs", "stub.py")
        bash_model_check(script_dir, bin_)

        def fail_assert(p, step, scenario):
            return (
                "step failed: %s scenario=%s rc=%d\n%s\n%s"
                % (step, scenario, p.returncode, p.stdout[-1500:], p.stderr[-4000:])
            )

        for scenario in SCENARIOS:
            out = os.path.join(repo, "p622_out_" + scenario)

            def run(step):
                return run_step(
                    step, repo, bin_, home, out, scenario, runner_temp,
                    script_dir, stub_py
                )

            # Step 1 BEFORE the modeled checkout; it must write nothing
            # under the workspace.
            before = repo_files(repo)
            p = run(STEP_MACHINE)
            assert p.returncode == 0, fail_assert(p, STEP_MACHINE, scenario)
            after = repo_files(repo)
            assert before == after, \
                "machine step wrote under the workspace: %r" % (after ^ before)
            snap = os.path.join(runner_temp, "p622_machine_%s.txt" % scenario)
            assert os.path.isfile(snap), "missing RUNNER_TEMP snapshot: " + snap

            # Model actions/checkout@v4 clean:true.
            removed = checkout_clean(repo, tracked)

            for step in (STEP_SOURCE, STEP_BUILD, STEP_SMOKE, STEP_FEATURE,
                         STEP_ANCHOR, STEP_IR, STEP_VALIDATE, STEP_REDUCE):
                p = run(step)
                assert p.returncode == 0, fail_assert(p, step, scenario)

            assert os.path.isfile(snap), "RUNNER_TEMP snapshot vanished"
            machine_b = open(os.path.join(out, "machine.txt"), "rb").read()
            assert b"cpu_model: " + CLASS_9V74.encode() in machine_b, machine_b[:400]
            class_txt = open(os.path.join(out, "p622_class.txt"),
                             encoding="utf-8").read()
            assert "p622 class:" in class_txt and CLASS_9V74 in class_txt, \
                class_txt[:400]
            for name in ("cargo-tree.txt", "machine.txt"):
                assert b"\x1b" not in open(os.path.join(out, name), "rb").read(), (
                    "ANSI escape leaked into %s (--color never not honored)" % name
                )
            tree = open(os.path.join(out, "cargo-tree.txt"),
                        encoding="utf-8").read()
            assert "sefer-alloc v0.3.0 (emul)" in tree, tree[:400]
            want_order = [tools.order_line_text(t) for t in tools.order_lines()]
            order = open(os.path.join(out, "order.txt"),
                         encoding="utf-8").read().splitlines()
            assert order == want_order, \
                "order.txt != frozen grid (scenario %s, first diff at %d)" % (
                    scenario,
                    next(i for i, (a, b) in enumerate(zip(order, want_order))
                         if a != b))
            journal = open(os.path.join(out, "journal.jsonl"),
                           encoding="utf-8").read().splitlines()
            assert len(journal) == RECORDS, (scenario, len(journal))
            smoke = open(os.path.join(out, "smoke.jsonl"),
                         encoding="utf-8").read().splitlines()
            assert len(smoke) == 5, (scenario, len(smoke))
            for binname in ("g1_wild_judge_on", "g1_wild_judge_off"):
                assert os.path.isfile(os.path.join(out, "bin", binname)), binname
            validation = open(os.path.join(out, "p622_validation.txt"),
                              encoding="utf-8").read()
            assert "validate OK: %s: %d records" % (scenario, RECORDS) \
                in validation, validation[:500]
            reducer = open(os.path.join(out, "reducer.txt"),
                           encoding="utf-8").read()
            assert "validate OK" in reducer, reducer[:500]
            assert "source audit (repo): PASS" in reducer, reducer[:800]
            assert "machine class: %s" % CLASS_9V74 in reducer, reducer[:500]
            if scenario == "wild":
                # --- Ir step artifacts (still inside this scenario's OUT,
                # BEFORE the next scenario's checkout clean wipes it)
                for name in ("callgrind-wild-sefer_carve0.out",
                             "callgrind-wild-sefer_carve_cond.out",
                             "ir-record-sefer_carve0.json",
                             "ir-record-sefer_carve_cond.json",
                             "ir_check.json", "valgrind_version.txt"):
                    assert os.path.isfile(os.path.join(out, name)), \
                        "wild job missing " + name
                for name in ("ir-record-sefer_carve0.json",
                             "ir-record-sefer_carve_cond.json"):
                    rlines = open(os.path.join(out, name),
                                  encoding="utf-8").read().splitlines()
                    assert len(rlines) == 1 and rlines[0].startswith("{"), \
                        name + " must hold exactly one JSON line"
                ratio, ir_pass, ir_obj = tools.load_ir(
                    os.path.join(out, "ir_check.json"))
                assert ir_obj["scope"] == \
                    "inclusive_cold_refill_path_ir_per_eligible_miss", \
                    ir_obj.get("scope")
                assert ir_obj["cold_path_entry"] == "refill_magazine_miss", \
                    ir_obj.get("cold_path_entry")
                assert ir_pass and ir_obj["pass"] is True, ir_obj["pass"]
                assert float(ratio) == 1.02, float(ratio)
                assert ir_obj["predictor_self_ir_cond"] / \
                    max(ir_obj["predictor_self_ir_carve0"], 1) > 1.05, \
                    (ir_obj["predictor_self_ir_carve0"],
                     ir_obj["predictor_self_ir_cond"])
                # combined reduce with the produced ir_check.json
                tmp = tempfile.mkdtemp(prefix="p622_ir_combined_")
                try:
                    fixtures.build_case("continue_yyy", tmp)
                    shutil.copyfile(os.path.join(out, "ir_check.json"),
                                    os.path.join(tmp, "ir.json"))
                    res = tools.reduce_combined(tmp)
                    assert res["verdict"] == "CONTINUE", res["verdict"]
                    assert any("Ir ratio (cold refill path inclusive" in ln
                               for ln in res["lines"]), res["lines"][-12:]
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
                # negative (a): an Ir profile without the entry symbol must
                # fail closed in p622_ir_check.py
                cond_cg = open(os.path.join(
                    out, "callgrind-wild-sefer_carve_cond.out"),
                    encoding="utf-8").read()
                damaged = "\n".join(
                    ln for ln in cond_cg.splitlines()
                    if "refill_magazine_miss" not in ln) + "\n"
                with open(os.path.join(out, "neg-ir.out"), "w",
                          encoding="utf-8", newline="\n") as fh:
                    fh.write(damaged)
                body = (
                    'python3 -B -I -X utf8 docs/perf/p622/p622_ir_check.py check \\\n'
                    '  --carve0-callgrind "$OUT/callgrind-wild-sefer_carve0.out" \\\n'
                    '  --cond-callgrind "$OUT/neg-ir.out" \\\n'
                    '  --carve0-record "$OUT/ir-record-sefer_carve0.json" \\\n'
                    '  --cond-record "$OUT/ir-record-sefer_carve_cond.json" \\\n'
                    '  --out "$OUT/neg-ir_check.json" >/dev/null'
                )
                p = run_body([body], repo, bin_, home, out, scenario,
                             runner_temp, script_dir, stub_py, "neg_ir_entry")
                assert p.returncode != 0, \
                    "ir_check accepted a profile without refill_magazine_miss"
                os.remove(os.path.join(out, "neg-ir.out"))
                if os.path.exists(os.path.join(out, "neg-ir_check.json")):
                    os.remove(os.path.join(out, "neg-ir_check.json"))
                print("PASS negative (Ir profile without "
                      "refill_magazine_miss): p622_ir_check.py failed closed")
                # negative (b): old predictor-only scope must Void in load_ir
                bad_ir = os.path.join(out, "neg-ir-scope.json")
                obj = json.loads(open(os.path.join(out, "ir_check.json"),
                                      encoding="utf-8").read())
                obj["scope"] = "self_ir_of_carve_cond_predictor_cold_symbols"
                with open(bad_ir, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps(obj) + "\n")
                try:
                    tools.load_ir(bad_ir)
                    raise AssertionError("load_ir accepted the old "
                                         "predictor-only scope")
                except tools.Void:
                    pass
                os.remove(bad_ir)
                print("PASS negative (old predictor-only Ir scope): "
                      "load_ir failed closed")
                print("PASS wild Ir step: callgrind profiles + "
                      "ir_check.json (ratio 1.02 pass, predictor self Ir "
                      "descriptive >> 1.05, combined CONTINUE)")
            else:
                assert not os.path.exists(os.path.join(out, "ir_check.json")), \
                    "non-wild job must not produce ir_check.json"
                assert not [n for n in os.listdir(out)
                            if n.startswith("callgrind-")], \
                    "non-wild job must not produce callgrind profiles"
            print("PASS %s: 39 launches (5x3 feature-on + 12x2 anchor) -> "
                  "smoke/absorb/validate/reduce rc=0" % scenario)

        # ---------------------------------------------------- negatives
        # Each scenario's checkout clean wiped every earlier OUT dir; only
        # the LAST scenario's job dir still exists, so the negatives run
        # against it.
        scenario = SCENARIOS[-1]
        out = os.path.join(repo, "p622_out_" + scenario)

        def absorb_neg(mutate, why):
            raw = os.path.join(out, "raw-%s-anchor-rep1-pos1-sefer.json"
                               % scenario)
            tmp = os.path.join(out, "neg-raw.json")
            shutil.copyfile(raw, tmp)
            mutate(tmp)
            body = ('python3 -B -I -X utf8 docs/perf/p622/p622_slot_tools.py '
                    'absorb --raw "$OUT/neg-raw.json" --scenario "$SCENARIO" '
                    '--queue anchor --rep 1 --position 1 >/dev/null')
            p = run_body([body], repo, bin_, home, out, scenario, runner_temp,
                         script_dir, stub_py, "neg_" + why)
            assert p.returncode != 0, why + ": absorb accepted bad input"
            os.remove(tmp)
            print("PASS negative (%s): absorb failed closed" % why)

        def two_json(path):
            with open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write('{"second": true}\n')

        def bad_preamble(path):
            text = open(path, encoding="utf-8").read()
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("RESULT broken\n" + text)

        absorb_neg(two_json, "two JSON lines")
        absorb_neg(bad_preamble, "malformed RESULT preamble")

        def tamper_journal(out_dir):
            path = os.path.join(out_dir, "journal.jsonl")
            lines = open(path, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[0])
            rec["p622_d0"] = {"broken": True}
            lines[0] = json.dumps(rec, separators=(",", ":"))
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(ln + "\n" for ln in lines))

        tamper_journal(out)
        p = run_step(STEP_VALIDATE, repo, bin_, home, out, scenario,
                     runner_temp, script_dir, stub_py)
        assert p.returncode != 0, "validate accepted a tampered journal"
        print("PASS negative (tampered journal p622_d0): validate failed closed")

        def blank_class(out_dir):
            with open(os.path.join(out_dir, "machine.txt"), "w",
                      encoding="utf-8", newline="\n") as fh:
                fh.write("scenario: wild\nkernel: null\n")

        blank_class(out)
        body = ('python3 -B -I -X utf8 docs/perf/p622/p622_slot_tools.py '
                'machine "$OUT/machine.txt" >/dev/null')
        p = run_body([body], repo, bin_, home, out, scenario, runner_temp,
                     script_dir, stub_py, "neg_blank_class")
        assert p.returncode != 0, "machine accepted a class-less machine.txt"
        print("PASS negative (machine.txt without cpu_model:/cpu:): machine "
              "failed closed")

        # Counterfactual yml (READ-ONLY override): machine snapshot under
        # $OUT must be wiped by the modeled checkout clean and the source
        # step must die at the cp.
        cf_yml = os.path.join(root, "cf_p622_slot.yml")
        text = open(YML, encoding="utf-8").read()
        cf = text.replace(
            '} > "$RUNNER_TEMP/p622_machine_$SCENARIO.txt"',
            '} > "$OUT/p622_machine_$SCENARIO.txt"')
        assert cf != text, "counterfactual rewrite did not apply"
        # let the counterfactual first step create $OUT so IT succeeds and
        # only the modeled checkout clean kills the snapshot
        cf = cf.replace("          {\n",
                        '          mkdir -p "$OUT"\n          {\n', 1)
        with open(cf_yml, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(cf)
        saved_yml = YML
        YML = cf_yml
        try:
            root2 = tempfile.mkdtemp(prefix="p622_emul_cf_")
            try:
                repo2, tracked2 = write_sandbox(root2)
                bin2 = write_shims(root2)
                rt2 = os.path.join(root2, "runner_temp")
                os.makedirs(rt2)
                out2 = os.path.join(repo2, "p622_out_wild")
                p = run_step(STEP_MACHINE, repo2, bin2, os.path.join(root2, "home"),
                             out2, "wild", rt2, script_dir, stub_py)
                assert p.returncode == 0, p.stderr[-2000:]
                removed = checkout_clean(repo2, tracked2)
                assert removed > 0, "checkout clean removed nothing (cf sandbox)"
                assert not os.path.isfile(
                    os.path.join(out2, "p622_machine_wild.txt")), \
                    "counterfactual snapshot survived checkout clean"
                p = run_step(STEP_SOURCE, repo2, bin2,
                             os.path.join(root2, "home"), out2, "wild", rt2,
                             script_dir, stub_py)
                assert p.returncode != 0, \
                    "counterfactual yml: source step must fail after checkout clean"
                print("PASS counterfactual (P622_EMUL_YML shape): old-style "
                      "$OUT snapshot wiped by checkout clean -> source step "
                      "fails closed")
            finally:
                shutil.rmtree(root2, ignore_errors=True)
        finally:
            YML = saved_yml

        print("P622 slot shell emulator OK: %d scenarios x 39 records, "
              "static checks, bash model, 6 fail-closed negatives + "
              "counterfactual" % len(SCENARIOS))
        # truthy on success (p622_slot_tools.py --emul does
        # `return 1 if not mod.emul() else 0`); failures assert/raise.
        return True
    finally:
        if os.environ.get("P622_EMUL_KEEP") != "1":
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    try:
        ok = emul()
    except AssertionError as exc:
        print("FAIL: %s" % exc, file=sys.stderr)
        ok = False
    sys.exit(0 if ok else 1)
