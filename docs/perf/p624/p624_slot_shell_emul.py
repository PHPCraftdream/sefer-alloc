#!/usr/bin/env python3
"""P624 slot collection emulator (task #550; adapted from #547, P617, P610/P615).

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

The sandbox mirrors GitHub Actions: workspace = <root>/repo (GITHUB_WORKSPACE),
RUNNER_TEMP = <root>/runner_temp OUTSIDE the workspace, OUT =
$GITHUB_WORKSPACE/p624_out_$SCENARIO. Between the O5r first step and the
second step the emulator models `actions/checkout@v4` default `clean: true`
(`git clean -ffdx`) by deleting every untracked file under the workspace, so
an O5r snapshot written under $OUT by the OLD workflow is wiped before the
class parse. Steps run under GitHub's default Linux shell `bash -e {0}`:
the emulator preamble is ONLY `set -e` (no -u, no pipefail); each block
keeps its own `set -euo pipefail` exactly as written. A model self-check
proves `set -e` alone swallows `false | true` while pipefail fails it.
After the workflow steps the emulator checks the RUNNER_TEMP O5r snapshot
exists, that $OUT/machine.txt is the copied snapshot with a parsed
`cpu_model:` class, that $OUT/p624_class.txt carries the class key, and that
no ANSI escapes leaked into machine.txt / libmimalloc-sys.txt (the fixed
workflow's `cargo tree ... --color never` is dynamically verified: the cargo
emul shim emits ANSI WITHOUT `--color never`).

Usage:  python -B -I -X utf8 docs/perf/p624/p624_slot_shell_emul.py
        (or via `p624_slot_tools.py --emul`). Optional env P624_EMUL_KEEP=1
        keeps the sandbox; P624_EMUL_BASH overrides bash; P624_EMUL_YML
        overrides the workflow yml READ-ONLY counterfactually, e.g.
        P624_EMUL_YML=old_slot.yml python -B -I -X utf8 \
          docs/perf/p624/p624_slot_shell_emul.py
        runs the emulator against that yml file (it is only ever read, never
        written; the old unfixed workflow must fail at the Normalize collect
        step because its O5r machine.txt under $OUT was git-clean'd away).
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
YML = os.environ.get("P624_EMUL_YML") or os.path.join(
    REPO, ".github", "workflows", "p624_slot.yml"
)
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
        "p624_order_audit.py", "p624_slot_contract.py", "p624_slot_core.py",
        "p624_slot_analysis.py", "p624_strata.py", "p624_slot_fixtures.py",
        "p624_slot_tools.py", "p624_slot_shell_emul.py",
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
key = f"{seed}|{arm}"
if key not in table:
    key = f"10|{arm}"
rec = dict(table[key])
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
                  "THP enabled", "THP defrag", "NUMA", "runner_image", "machine"):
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


def _rel(path, base):
    return os.path.relpath(path, base).replace("\\", "/")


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
    with open(os.path.join(repo, "Cargo.lock"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write('# synthetic Cargo.lock (emul)\npackage "sefer-alloc" 0.3.0\n')
    # Synthetic stub data lives OUTSIDE the workspace, like pre-staged
    # runner state that checkout clean would never touch.
    for scenario in SCENARIOS:
        stub_dir = os.path.join(root, "stubs", scenario)
        os.makedirs(stub_dir)
        with open(os.path.join(stub_dir, "stub.py"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(STUB)
        records = fixtures._synthetic_series(
            scenario, REPS, kt_fn=fixtures.kt_const(16),
            pid_base=30000 if scenario == SCENARIOS[1] else 10000,
        )
        table = {f"{rec['seed']}|{rec['arm']}": rec for rec in records}
        with open(os.path.join(stub_dir, f"stub_{scenario}.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(table, fh, separators=(",", ":"), sort_keys=True)
    # Tracked-set snapshot: the relative paths actions/checkout@v4 leaves in
    # the workspace; everything else is wiped by checkout_clean().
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
        put(name, 'exec "%s" "$@"' % py)
    jq = shutil.which("jq")
    if jq:
        put("jq", 'exec "%s" "$@"' % jq.replace("\\", "/"))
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
if [ "$cmd" = "tree" ]; then
  if [ "$color_never" = 1 ]; then
    printf 'libmimalloc-sys v0.1.49\n'
    printf '└── mimalloc v0.1.52\n'
    printf '[dev-dependencies]\n'
    printf '└── sefer-alloc v0.3.0 (emul)\n'
  else
    printf '\033[2m└──\033[0m mimalloc v0.1.52\n'
    printf '\033[96m[dev-dependencies]\033[39m\n'
    printf '\033[2m└──\033[0m sefer-alloc v0.3.0 (emul)\n'
  fi
  exit 0
fi
if [ "$cmd" = "build" ]; then
  : "${CARGO_TARGET_DIR:?cargo emul: CARGO_TARGET_DIR must be set}"
  : "${P624_EMUL_STUB:?cargo emul: P624_EMUL_STUB must be set}"
  if [ -z "$ex" ]; then
    echo "cargo emul: no --example in build args" >&2
    exit 2
  fi
  d="$CARGO_TARGET_DIR/release/examples"
  mkdir -p "$d"
  f="$d/$ex"
  {
    printf '#!/bin/sh\n'
    printf '# example: %s\n' "$ex"
    printf 'exec "%s" "$P624_EMUL_STUB" "$@"\n'
  } > "$f"
  chmod 755 "$f"
  exit 0
fi
echo "cargo emul: unsupported subcommand: $cmd" >&2
exit 2
'''.replace('exec "%s" "$P624_EMUL_STUB" "$@"\\n', 'exec "%s" "$P624_EMUL_STUB" "$@"\\n' % py))
    put("git", r'''
if [ "$1" = "rev-parse" ] && [ "$2" = "HEAD" ]; then
  echo "ab02f0775eaaeac2427d823765888126387636fe"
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
    put("uname", 'echo "Linux 6.8.0 synthetic x86_64 GNU/Linux"')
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
  *"/proc/meminfo"*)
    printf 'MemTotal:       16384000 kB\n'
    exit 0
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


def run_step(step, repo, bin_, home, out, scenario, runner_temp, script_dir, stub_py):
    """Model GitHub's default Linux shell `bash -e {0}`: the preamble is ONLY
    `set -e` (no -u, no pipefail); the run block itself sets -u / pipefail as
    written in the yml. The generated script lives OUTSIDE the workspace."""
    block = step_block(YML, step)
    script = os.path.join(script_dir, "emul_%s.sh" % re.sub(r"\W+", "_", step)[:40])
    with open(script, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(
            'set -e\n'
            'export PATH="%s:$PATH"\n'
            'export HOME="%s"\n'
            'export GITHUB_WORKSPACE="%s"\n'
            'export RUNNER_TEMP="%s"\n'
            'export P624_EMUL_STUB="%s"\n'
            'cd "%s"\n'
            'export OUT="%s"\n'
            'export SCENARIO="%s"\n'
            'export REPS="80"\n'
            'export DISPATCH_SEED="1000"\n'
            'export REPEAT_INDEX="1"\n%s\n'
            % (
                _msys(bin_), _msys(home), _msys(repo), _msys(runner_temp),
                _msys(stub_py), repo.replace("\\", "/"), _msys(out), scenario,
                "\n".join(block),
            )
        )
    return subprocess.run(
        [_bash(), os.path.abspath(script)], capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=3600,
    )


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
        "PASS bash model (`bash -e {0}`): set -e alone swallows `false | true` (rc=%d); "
        "with pipefail it fails (rc=%d)" % (rcs[0], rcs[1])
    )


def emul():
    static_checks()
    root = tempfile.mkdtemp(prefix="p624_emul_")
    try:
        repo, tracked = write_sandbox(root)
        bin_ = write_shims(root)
        home = os.path.join(root, "home")
        os.makedirs(home)
        runner_temp = os.path.join(root, "runner_temp")
        os.makedirs(runner_temp)
        script_dir = os.path.join(root, "scripts")
        os.makedirs(script_dir)
        bash_model_check(script_dir, bin_)

        def fail_assert(p, step, scenario):
            return (
                "step failed: %s scenario=%s rc=%d\n%s\n%s"
                % (step, scenario, p.returncode, p.stdout[-1500:], p.stderr[-4000:])
            )

        warm_out_repo = None
        warm_stash = None
        for scenario in SCENARIOS:
            out = os.path.join(repo, "p624_out_" + scenario)
            stub_py = os.path.join(root, "stubs", scenario, "stub.py")

            def run(step):
                return run_step(
                    step, repo, bin_, home, out, scenario, runner_temp, script_dir, stub_py
                )

            p = run(STEP_O5R)
            assert p.returncode == 0, fail_assert(p, STEP_O5R, scenario)
            removed = checkout_clean(repo, tracked)
            p = run(STEP_SOURCE)
            assert p.returncode == 0, fail_assert(p, STEP_SOURCE, scenario)
            for step in (
                STEP_BUILD, STEP_SMOKE, STEP_ROTATE, STEP_COLLECT,
                STEP_VALIDATE, STEP_IDENTITY, STEP_REDUCE,
            ):
                p = run(step)
                assert p.returncode == 0, fail_assert(p, step, scenario)
            snap = os.path.join(runner_temp, "p624_machine_%s.txt" % scenario)
            assert os.path.isfile(snap), "missing RUNNER_TEMP O5r snapshot: " + snap
            machine_b = open(os.path.join(out, "machine.txt"), "rb").read()
            assert b"cpu_model: " + CLASS_9V74.encode() in machine_b, machine_b[:400]
            assert CLASS_9V74.encode() in machine_b
            class_txt = open(os.path.join(out, "p624_class.txt"), encoding="utf-8").read()
            assert "p624 class:" in class_txt and CLASS_9V74 in class_txt, class_txt[:400]
            for name in ("libmimalloc-sys.txt", "machine.txt"):
                assert b"\x1b" not in open(os.path.join(out, name), "rb").read(), (
                    "ANSI escape leaked into %s (checkout --color never not honored)" % name
                )
            lib = open(os.path.join(out, "libmimalloc-sys.txt"), encoding="utf-8").read()
            assert "libmimalloc-sys v0.1.49" in lib, lib[:400]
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
            identity = open(os.path.join(out, "p624_identity.txt"), encoding="utf-8").read()
            assert "p624 identity ok:" in identity and CLASS_9V74 in identity, identity[:500]
            print("PASS %s: %d launches -> collect -> validate -> identity -> reduce rc=0"
                  % (scenario, REPS * len(ARMS)))
            if scenario == SCENARIOS[0]:
                warm_out_repo = out
                warm_stash = os.path.join(root, "stash_warm_out")
                shutil.copytree(out, warm_stash)

        # The second scenario's checkout clean wiped the first OUT dir; the
        # stashed warm OUT is restored so the combined reduce and the
        # negative tests run against repo/p624_out_<scenario> as in a real
        # single-job run.
        warm_out = warm_out_repo
        repeat_out = os.path.join(repo, "p624_out_" + SCENARIOS[1])
        if not os.path.isdir(warm_out):
            shutil.copytree(warm_stash, warm_out)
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
            p = run_step(
                STEP_COLLECT, repo, bin_, home, out, scenario, runner_temp,
                script_dir, os.path.join(root, "stubs", scenario, "stub.py"),
            )
            assert p.returncode != 0, why + ": collect accepted bad input"
            print("PASS negative (%s): collect failed closed" % why)

        def bad_preamble(out_dir):
            path = os.path.join(out_dir, "timing_%s_sefer_rep1.stdout" % scenario)
            text = open(path, encoding="utf-8").read()
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("RESULT broken\n" + text)

        negative(bad_preamble, "malformed RESULT preamble")
        p = run_step(
            STEP_ROTATE, repo, bin_, home, out, scenario, runner_temp,
            script_dir, os.path.join(root, "stubs", scenario, "stub.py"),
        )
        assert p.returncode == 0, p.stderr[-2000:]

        def two_json(out_dir):
            path = os.path.join(out_dir, "timing_%s_mi_rep1.stdout" % scenario)
            with open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write('{"second": true}\n')

        negative(two_json, "two JSON lines")
        p = run_step(
            STEP_ROTATE, repo, bin_, home, out, scenario, runner_temp,
            script_dir, os.path.join(root, "stubs", scenario, "stub.py"),
        )
        assert p.returncode == 0, p.stderr[-2000:]

        def corrupt_block(out_dir):
            path = os.path.join(out_dir, "order.txt")
            lines = open(path, encoding="utf-8").read().splitlines()
            lines[5] = "timing\t1\t7\tmi"
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(line + "\n" for line in lines))

        negative(corrupt_block, "corrupted order.txt block journal")
        p = run_step(
            STEP_ROTATE, repo, bin_, home, out, scenario, runner_temp,
            script_dir, os.path.join(root, "stubs", scenario, "stub.py"),
        )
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
