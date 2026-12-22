#!/usr/bin/env python3
"""P626 slot collection emulator (cargo-free; modelled on P624 #550, #547).

Runs the REAL `run: |` shell blocks of `.github/workflows/p626_slot.yml`
(extracted from the yml text, never retyped) under a real bash in a temp
sandbox OUTSIDE the repo, against a synthetic, cargo-free STUB judge
(`g1_wild_judge <scenario> <arm> <seed> <scale>`), proving the manual-only
workflow works end to end and fails closed:

  O5r first step -> $RUNNER_TEMP (before the modelled actions/checkout@v4
  clean, which deletes untracked workspace files), source identity, exact
  build line `cargo build --release --example g1_wild_judge --features
  production`, smoke of all three arms, the full serial collection
  (7 scenarios x 12 rounds x 6 mirrored ABBA launches = 504 records), collect,
  validate, identity, reduce and the drop-binary step. $OUT/order.txt is
  compared BYTE FOR BYTE against p626_slot_tools.order_lines(), which proves
  that the workflow's shell order formula equals order_for_round for all 12
  rounds; validate/reduce/identity are exercised through the real
  p626_slot_tools.py CLI, never reimplemented here.

Fail-closed negatives (each in a FRESH temp sandbox):
  (a) no CPU model available -> the O5r step exits non-zero with `O5r VOID`;
  (b) a stub launch emitting TWO JSON lines -> Normalize collect fails;
  (c) a stub launch exiting non-zero (rc recorded in .status by the loop,
      exactly as the workflow records it) -> Normalize collect fails;
  (d) a stub record with compact_prefix.payload_start_bytes = 270336 ->
      Validate records fails with the payload-start oracle message;
  (e) a stub record with a wrong checksum -> Validate records fails closed.
  (b)-(e) are implemented ONLY by mutating the staged STUB (env var read by
  the stub): the mutated stub launch produces the bad artifact inside the
  fresh sandbox, then the REAL workflow step (Normalize collect / Validate
  records) is run against it and must fail.

Counterfactual (run when not skipped): with the O5r snapshot written under
$OUT instead of $RUNNER_TEMP (temp copy of the yml, READ-ONLY original), the
modelled checkout clean wipes the snapshot and the Source identity step fails.

The sandbox mirrors GitHub Actions: workspace = <root>/repo
(GITHUB_WORKSPACE), RUNNER_TEMP = <root>/runner_temp outside the workspace,
OUT = $GITHUB_WORKSPACE/p626_out, and a `shims` dir prepended to PATH with
cargo-free stand-ins (cargo/rustc/lscpu/hostname/getconf/nproc/uname/git plus
/proc/cpuinfo and /sys/kernel/mm/transparent_hugepage/* reads). `python3`
resolves to the real interpreter launching the emulator; the stub judge is
staged under the sandbox (never in the repo) and executed via shebang.
Steps run under GitHub's default Linux shell `bash -e {0}`: the preamble is
ONLY `set -e`; each block keeps its own `set -euo pipefail`. A model
self-check proves `set -e` alone swallows `false | true` while pipefail
fails it. No git write command is ever run (git is shimmed); no cargo, no
network, no repo writes at runtime.

Usage:  python -B -I -X utf8 docs/perf/p626/p626_slot_shell_emul.py
        (no args; prints a final `P626 slot shell emul OK` line and exits 0,
        or prints the reason to stderr and exits 1).
Optional env: P626_EMUL_KEEP=1 keeps the sandbox; P626_EMUL_BASH overrides
bash; P626_EMUL_YML selects another yml file READ-ONLY (counterfactuals).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
YML = os.environ.get("P626_EMUL_YML") or os.path.join(
    REPO, ".github", "workflows", "p626_slot.yml"
)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import p626_slot_tools as tools  # noqa: E402  (read-only import of the real tools)

CLASS_KEY = "AMD EPYC 9V74 80-Core Processor"
STEP_O5R = ("Record machine class (O5r; first step, before checkout/build; "
            "fail-closed only if class undefined)")
STEP_SOURCE = ("Source identity and O5r class (fail-closed only on "
               "undefined/unparsed class)")
STEP_BUILD = "Build production binary (exact build line)"
STEP_SMOKE = "Smoke every arm (one fresh process each, strict JSON, fail closed)"
STEP_COLL = ("Serial collection (7 scenarios x 12 rounds x 6 mirrored ABBA "
             "launches; one fresh process per launch; seed 1 scale 1)")
STEP_NORM = "Normalize collect"
STEP_VALID = "Validate records (oracles O1-O5r, fail closed)"
STEP_IDENT = "Identity oracle"
STEP_RED = "Reduce (per-scenario time interval, anchor gate, memory dual rule)"
STEP_DROP = "Drop the built binary before upload (hash stays in binary.sha256)"
MAIN_STEPS = (STEP_O5R, STEP_SOURCE, STEP_BUILD, STEP_SMOKE, STEP_COLL,
              STEP_NORM, STEP_VALID, STEP_IDENT, STEP_RED, STEP_DROP)
ARMS = ("sefer", "sefer_control", "mi")
FIRST_LAUNCH = ("grow64", 1, 1, "sefer")   # record 1: the negative-test record

CARGO_TOML = """\
[package]
name = "sefer-alloc"
version = "0.3.0"
edition = "2021"

[dependencies]
mimalloc = "0.1.52"

[features]
production = ["compact-segment-prefix"]
"""
CARGO_LOCK = """\
# This file is automatically @generated by the emul sandbox (synthetic).
version = 3

[[package]]
name = "mimalloc"
version = "0.1.52"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "0123456789abcdef0123456789abcdef01234567"
"""

# The stub judge: staged under the sandbox (NEVER in the repo); the cargo emul
# shim embeds it, with the state path, into the built judge executable so the
# workflow's `env -i` launches still find their launch counter.
STUB = r'''
import json, os, sys
OPS = {'grow64': 33554432, 'grow1k': 2097152, 'growmix': 2920386,
       'regrow': 2191530, 'large': 10374, 'wild': 8573461,
       'phase': 36626747}
CHECKSUMS = {'grow64': 2147483648, 'grow1k': 1073741824,
             'growmix': 1224398386, 'regrow': 919196782,
             'large': 27792794690, 'wild': 5661061260,
             'phase': 4190168626}
BASE_NS = {'grow64': 100.0, 'grow1k': 101.0, 'growmix': 102.0,
           'regrow': 103.0, 'large': 104.0, 'wild': 105.0, 'phase': 106.0}
MULT = {'sefer': 1.02, 'sefer_control': 1.02, 'mi': 1.0}
MIB = 1024 * 1024
COMPACT = {'binary_mode': 'compact-on', 'feature_enabled': True,
           'effective_compact': True, 'payload_start_bytes': 8192,
           'expected_payload_start_bytes': 8192}

def main():
    scenario, arm, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
    mutate = os.environ.get("P626_EMUL_MUTATE", "")
    if mutate == "exit_code":
        sys.stderr.write("stub judge: mutated nonzero exit\n")
        sys.exit(7)
    state = os.environ.get("P626_EMUL_STATE", "")
    count = 1
    if state and os.path.isfile(state):
        try:
            count = int(open(state, encoding="utf-8").read().strip() or "1") + 1
        except ValueError:
            count = 1
    if state:
        with open(state, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(str(count))
    jitter = 1.0 + 0.0003 * (((count - 1) % 6) - 2.5)
    cp = dict(COMPACT)
    checksum = CHECKSUMS[scenario]
    if mutate == "payload_start":
        cp["payload_start_bytes"] = 270336
    if mutate == "bad_checksum":
        checksum = checksum + 1
    peak = 105 * MIB if arm in ("sefer", "sefer_control") else 100 * MIB
    rec = {"scenario": scenario, "arm": arm, "seed": seed, "scale": 1,
           "ops": OPS[scenario],
           "ns_per_op": BASE_NS[scenario] * MULT[arm] * jitter,
           "peak_rss": peak, "end_rss": peak // 2,
           "checksum": checksum, "smaps_errors": 0, "compact_prefix": cp}
    line = json.dumps(rec, separators=(",", ":"), sort_keys=True) + "\n"
    sys.stdout.buffer.write(line.encode("utf-8"))  # bytes: LF only on Windows
    sys.stdout.buffer.flush()
    if mutate == "two_lines":
        sys.stdout.buffer.write(line.encode("utf-8"))
        sys.stdout.buffer.flush()

main()
'''

CARGO_SHIM = r'''
case "$1" in
  -V) echo "cargo 1.100.0 (p626 emul)"; exit 0 ;;
esac
if [ "$1" = "build" ]; then
  if [ "$#" -ne 6 ] || [ "$2" != "--release" ] || [ "$3" != "--example" ] || \
     [ "$4" != "g1_wild_judge" ] || [ "$5" != "--features" ] || \
     [ "$6" != "production" ]; then
    echo "cargo emul: build line mismatch: cargo build $*" >&2
    exit 2
  fi
  : "${CARGO_TARGET_DIR:?cargo emul: CARGO_TARGET_DIR must be set}"
  : "${P626_EMUL_STUB:?cargo emul: P626_EMUL_STUB must be set}"
  : "${P626_EMUL_PY:?cargo emul: P626_EMUL_PY must be set}"
  : "${P626_EMUL_STATE:?cargo emul: P626_EMUL_STATE must be set}"
  d="$CARGO_TARGET_DIR/release/examples"
  mkdir -p "$d"
  f="$d/g1_wild_judge"
  {
    printf '#!%s\n' "$P626_EMUL_PY"
    printf 'import os\n'
    printf 'os.environ.setdefault("P626_EMUL_STATE", "%s")\n' "$P626_EMUL_STATE"
    cat "$P626_EMUL_STUB"
  } > "$f"
  chmod 755 "$f"
  echo "Compiling sefer-alloc v0.3.0 (emul)"
  echo "Finished \`release\` [optimized] target(s) in 0.00s (emul)"
  exit 0
fi
if [ "$1" = "tree" ] && [ "$2" = "-i" ] && [ "$3" = "libmimalloc-sys" ]; then
  if [ "$4" = "--color" ] && [ "$5" = "never" ]; then
    printf 'libmimalloc-sys v0.1.52\n'
    printf -- '└── mimalloc v0.1.52\n'
  else
    printf '\033[2m└──\033[0m libmimalloc-sys v0.1.52\n'
    printf '\033[2m└──\033[0m mimalloc v0.1.52\n'
  fi
  exit 0
fi
echo "cargo emul: unsupported subcommand: $1" >&2
exit 2
'''

GIT_SHIM = r'''
if [ "$1" = "rev-parse" ] && [ "$2" = "HEAD" ] && [ "$#" -eq 2 ]; then
  echo "0123456789abcdef0123456789abcdef01234567"
  exit 0
fi
if [ "$1" = "rev-parse" ] && [ "$2" = "HEAD^{tree}" ]; then
  echo "fedcba9876543321fedcba9876543321fedcba98"
  exit 0
fi
if [ "$1" = "status" ]; then
  # real git reports the untracked in-workspace output directory
  if [ -e p626_out ]; then echo "?? p626_out/"; fi
  exit 0
fi
echo "git emul: unsupported: $1 $2" >&2
exit 2
'''

GREP_SHIM = r'''
no_cpu="${P626_EMUL_NO_CPU:-}"
for a in "$@"; do
  case "$a" in
    *"/proc/cpuinfo"*)
      if [ "$no_cpu" = "1" ]; then exit 1; fi
      for b in "$@"; do
        case "$b" in
          -*) ;;
          *"model name"*) printf 'model name\t: AMD EPYC 9V74 80-Core Processor\n'; exit 0 ;;
          *"^flags"*|*"flags"*) printf 'flags\t\t: fpu vme de pse synthetic\n'; exit 0 ;;
          *"^microcode"*|*"microcode"*) printf 'microcode\t: 0x1\n'; exit 0 ;;
        esac
      done
      exit 1
      ;;
    *"/proc/meminfo"*)
      printf 'MemTotal:       16384000 kB\n'
      exit 0
      ;;
  esac
done
if [ -x /usr/bin/grep ]; then exec /usr/bin/grep "$@"; fi
exec /bin/grep "$@"
'''

CAT_SHIM = r'''
case "$*" in
  *"transparent_hugepage/enabled"*) printf 'always [madvise] never\n'; exit 0 ;;
  *"transparent_hugepage/defrag"*) printf 'always defer defer+madvise [madvise] never\n'; exit 0 ;;
esac
if [ -x /usr/bin/cat ]; then exec /usr/bin/cat "$@"; fi
exec /bin/cat "$@"
'''


def step_block(yml_path, step_name):
    lines = open(yml_path, encoding="utf-8", newline="").read().splitlines()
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
    text = open(YML, encoding="utf-8", newline="").read()
    assert "\r" not in text, "yml contains CR bytes"
    assert "name: p626-g1-standing-cpu-class-slot-manual" in text
    assert "workflow_dispatch:" in text
    on_zone = text.split("\non:", 1)[1].split("\npermissions:", 1)[0]
    for bad in ("  push:", "  pull_request:", "  schedule:"):
        assert bad not in on_zone, "forbidden trigger in `on:`: " + bad
    assert "retention-days: 30" in text and "retention-days: 90" not in text
    assert "permissions:\n  contents: read" in text
    assert "timeout-minutes: 90" in text
    first_name = next(ln.strip() for ln in text.splitlines()
                      if ln.strip().startswith("- name:"))
    assert first_name == "- name: " + STEP_O5R, \
        "first named step is not the O5r recording step"
    o5r = "\n".join(step_block(YML, STEP_O5R))
    for token in ("cpu_model", "cpu_vcpus", "cpu_flags", "cpu_microcode",
                  "THP enabled", "THP defrag", "NUMA", "runner_image",
                  "run_id", "run_attempt", "dispatch_note",
                  "$RUNNER_TEMP/p626_machine.txt", "O5r VOID"):
        assert token in o5r, "O5r block missing " + token
    assert "$OUT" not in o5r, "O5r step must write nothing under $OUT"
    source = "\n".join(step_block(YML, STEP_SOURCE))
    for token in ("p626_slot_tools.py machine", "git status --porcelain",
                  "WJ_|G1_", "cargo-production-line.txt", "passport.txt",
                  "features.txt"):
        assert token in source, "source block missing " + token
    build = "\n".join(step_block(YML, STEP_BUILD))
    assert "cargo build --release --example g1_wild_judge --features production" in build
    assert "binary.sha256" in build and "compact-segment-prefix" in build
    coll = "\n".join(step_block(YML, STEP_COLL))
    for token in ("shift=$(( ((r - 1) / 2) % 3 ))",
                  "step=$(( k < 3 ? k : 5 - k ))",
                  "step=$(( k < 3 ? 2 - k : k - 3 ))",
                  "idx=$(( (shift + step) % 3 ))",
                  "seq 1 12", "-eq 504", "timing_${scenario}_r${r}_p${pos}_${arm}"):
        assert token in coll, "collection block missing " + token
    norm = "\n".join(step_block(YML, STEP_NORM))
    assert "collect --dir" in norm
    valid = "\n".join(step_block(YML, STEP_VALID))
    assert "validate --dir" in valid
    red = "\n".join(step_block(YML, STEP_RED))
    assert "reduce --dir" in red
    print("PASS yml static checks: manual-only trigger, retention 30, O5r in "
          "RUNNER_TEMP only, exact build line, mirrored ABBA order formula, "
          "504-record grid")


def _rel(path, base):
    return os.path.relpath(path, base).replace("\\", "/")


def _py():
    return sys.executable.replace("\\", "/")


def _msys(path):
    path = os.path.abspath(path).replace("\\", "/")
    if len(path) > 2 and path[1] == ":":
        return "/" + path[0].lower() + path[2:]
    return path


def _bash():
    cand = os.environ.get("P626_EMUL_BASH")
    cands = [cand] if cand else []
    for sub in (r"Git\usr\bin\bash.exe", r"Git\bin\bash.exe"):
        cands.append(os.path.join(os.environ.get("ProgramFiles", ""), sub))
    cands.append("bash")
    for c in cands:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return shutil.which(c) or c
    raise AssertionError("no bash found for the emulator")


def write_shims(root):
    bin_ = os.path.join(root, "shims")
    os.makedirs(bin_)
    py = _py()

    def put(name, body):
        path = os.path.join(bin_, name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("#!/bin/sh\n" + body.strip() + "\n")
        os.chmod(path, 0o755)

    for name in ("python3", "python"):
        put(name, 'exec "%s" "$@"' % py)
    put("cargo", CARGO_SHIM)
    put("git", GIT_SHIM)
    put("grep", GREP_SHIM)
    put("cat", CAT_SHIM)
    put("rustc", 'if [ "$1" = "--version" ]; then\n'
                 '  echo "rustc 1.100.1 (p626 emul)"\n'
                 '  exit 0\nfi\nexit 0')
    put("lscpu", r'''
if [ "${P626_EMUL_NO_CPU:-}" = "1" ]; then exit 0; fi
echo "Model name: AMD EPYC 9V74 80-Core Processor"
echo "CPU(s): 4"
echo "NUMA node(s): 1"
echo "NUMA node0 CPU(s): 0-3"
''')
    put("nproc", 'if [ "${P626_EMUL_NO_CPU:-}" = "1" ]; then echo "null"; else echo "4"; fi')
    put("uname", 'echo "Linux 6.8.0-p626-emul x86_64 GNU/Linux"')
    put("hostname", 'echo "p626-emul-host"')
    put("getconf", 'if [ "$1" = "GNU_LIBC_VERSION" ]; then echo "glibc 2.39 (p626 emul)"; exit 0; fi\nexit 1')
    return bin_


def write_sandbox(root, yml_text):
    repo = os.path.join(root, "repo")
    for sub in ("docs/perf/p608", "docs/perf/p624", "docs/perf/p626",
                ".github/workflows"):
        os.makedirs(os.path.join(repo, *sub.split("/")))
    for name in ("p608_slot_tools.py",):
        shutil.copyfile(os.path.join(REPO, "docs", "perf", "p608", name),
                        os.path.join(repo, "docs", "perf", "p608", name))
    for name in ("p624_order_audit.py",):
        shutil.copyfile(os.path.join(REPO, "docs", "perf", "p624", name),
                        os.path.join(repo, "docs", "perf", "p624", name))
    for name in ("p626_slot_tools.py",):
        shutil.copyfile(os.path.join(REPO, "docs", "perf", "p626", name),
                        os.path.join(repo, "docs", "perf", "p626", name))
    with open(os.path.join(repo, ".github", "workflows", "p626_slot.yml"),
              "w", encoding="utf-8", newline="\n") as fh:
        fh.write(yml_text)
    with open(os.path.join(repo, "Cargo.toml"), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write(CARGO_TOML)
    with open(os.path.join(repo, "Cargo.lock"), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write(CARGO_LOCK)
    stub_dir = os.path.join(root, "stubs")
    os.makedirs(stub_dir)
    with open(os.path.join(stub_dir, "g1_wild_judge.py"), "w",
              encoding="utf-8", newline="\n") as fh:
        fh.write(STUB)
    with open(os.path.join(root, "runner_temp", "keep"), "w") as fh:
        fh.write("x")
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


def run_step(step, repo, bin_, runner_temp, out, script_dir, no_cpu="0",
             yml_path=None):
    """Model GitHub's default Linux shell `bash -e {0}`: preamble ONLY
    `set -e`; the run block keeps its own `set -euo pipefail`. The generated
    script lives OUTSIDE the workspace."""
    block = step_block(yml_path or YML, step)
    script = os.path.join(script_dir, "emul_%s.sh" % re.sub(r"\W+", "_", step)[:40])
    with open(script, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(
            'set -e\n'
            'export PATH="%s:$PATH"\n'
            'export HOME="%s"\n'
            'export GITHUB_WORKSPACE="%s"\n'
            'export RUNNER_TEMP="%s"\n'
            'export OUT="%s"\n'
            'export RUN_ID="1234567890"\n'
            'export RUN_ATTEMPT="1"\n'
            'export DISPATCH_NOTE="emul dispatch note"\n'
            'export P626_EMUL_STUB="%s"\n'
            'export P626_EMUL_STATE="%s"\n'
            'export P626_EMUL_PY="%s"\n'
            'export P626_EMUL_NO_CPU="%s"\n'
            'cd "%s"\n%s\n'
            % (
                _msys(bin_), _msys(os.path.join(os.path.dirname(script_dir),
                                                "home")),
                _msys(repo), _msys(runner_temp), _msys(out),
                _msys(os.path.join(os.path.dirname(script_dir), "stubs",
                                   "g1_wild_judge.py")),
                os.path.join(os.path.dirname(script_dir), "state",
                             "launch_count").replace("\\", "/"),
                py := _py(), no_cpu, repo.replace("\\", "/"),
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
        p = subprocess.run([_bash(), os.path.abspath(script)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
        rcs.append(p.returncode)
    assert rcs[0] == 0, ("bash model: `set -e` + `false | true` must exit 0 "
                         "(got %d)" % rcs[0])
    assert rcs[1] != 0, "bash model: pipefail + `false | true` must fail"
    print("PASS bash model (`bash -e {0}`): set -e alone swallows `false | "
          "true` (rc=%d); with pipefail it fails (rc=%d)" % (rcs[0], rcs[1]))


def tools_cli(repo, out, *args):
    argv = [sys.executable, "-B", "-I", "-X", "utf8",
            os.path.join(repo, "docs", "perf", "p626", "p626_slot_tools.py")]
    argv.extend(args)
    if args and args[0] in ("collect", "validate", "reduce", "identity"):
        argv.extend(["--dir", out])
    return subprocess.run(
        argv, capture_output=True, text=True, encoding="utf-8",
        errors="replace", cwd=repo, timeout=600)


def stub_launch(root, out, mutate, scenario, rd, pos, arm):
    """Run the mutated STUB judge once (as `g1_wild_judge <scenario> <arm> 1 1`)
    inside a fresh sandbox and return (stdout_text, returncode). The returned
    bytes become the .stdout file, the rc becomes the .status file value —
    exactly what the real collection loop records."""
    env = dict(os.environ)
    env["P626_EMUL_MUTATE"] = mutate
    env["P626_EMUL_STATE"] = os.path.join(root, "state", "launch_count")
    p = subprocess.run([sys.executable, "-B", "-I",
                        os.path.join(root, "stubs", "g1_wild_judge.py"),
                        scenario, arm, "1", "1"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=60)
    # Raw record contract matches p626_slot_tools.py collect_dir: it reads
    # base + '.stdout' and base + '.status' (base carries no suffix).
    base = os.path.join(out, "timing_%s_r%d_p%d_%s" % (scenario, rd, pos, arm))
    with open(base + ".stdout", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(p.stdout)
    with open(base + ".status", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("%d\n" % p.returncode)
    return p.stdout, p.returncode


def fresh_sandbox(prefix, yml_text=None):
    root = tempfile.mkdtemp(prefix=prefix)
    os.makedirs(os.path.join(root, "runner_temp"))
    os.makedirs(os.path.join(root, "home"))
    os.makedirs(os.path.join(root, "scripts"))
    os.makedirs(os.path.join(root, "state"))
    repo, tracked = write_sandbox(root, yml_text if yml_text is not None
                                  else open(YML, encoding="utf-8",
                                            newline="").read())
    bin_ = write_shims(root)
    return root, repo, tracked, bin_


def emul():
    t0 = time.time()
    static_checks()
    root, repo, tracked, bin_ = fresh_sandbox("p626_emul_")
    try:
        script_dir = os.path.join(root, "scripts")
        bash_model_check(script_dir, bin_)
        out = os.path.join(repo, "p626_out")

        def run(step, no_cpu="0"):
            return run_step(step, repo, bin_,
                            os.path.join(root, "runner_temp"), out,
                            script_dir, no_cpu=no_cpu)

        for step in MAIN_STEPS:
            p = run(step)
            assert p.returncode == 0, (
                "step failed: %s rc=%d\n%s\n%s"
                % (step, p.returncode, p.stdout[-1500:], p.stderr[-4000:]))
            if step == STEP_O5R:
                # Model actions/checkout@v4 clean:true between the O5r first
                # step and the source identity step (deletes every untracked
                # workspace file; the O5r snapshot in RUNNER_TEMP survives).
                checkout_clean(repo, tracked)
        print("PASS workflow steps rc=0: O5r -> source -> build -> smoke -> "
              "collection -> collect -> validate -> identity -> reduce -> drop")

        # ---- artifact-level assertions
        snap = os.path.join(root, "runner_temp", "p626_machine.txt")
        assert os.path.isfile(snap), "missing RUNNER_TEMP O5r snapshot"
        machine = open(os.path.join(out, "machine.txt"), "rb").read()
        assert b"\r" not in machine
        assert b"cpu_model: " + CLASS_KEY.encode() in machine, machine[:400]
        mach = tools_cli(repo, out, "machine",
                         os.path.join(out, "machine.txt"))
        assert mach.returncode == 0 and mach.stdout.strip() == CLASS_KEY, \
            (mach.returncode, mach.stdout, mach.stderr)
        order = open(os.path.join(out, "order.txt"), "rb").read()
        want = ("\n".join(tools.order_lines()) + "\n").encode()
        assert order == want, "order.txt differs from order_lines() bytes"
        assert len(order.splitlines()) == 504
        n_out = len([f for f in os.listdir(out) if f.endswith(".stdout")
                     and f.startswith("timing_")])
        n_st = len([f for f in os.listdir(out) if f.endswith(".status")
                    and f.startswith("timing_")])
        assert n_out == 504 and n_st == 504, (n_out, n_st)
        raw_lines = open(os.path.join(out, "raw.jsonl"),
                         encoding="utf-8").read().splitlines()
        assert len(raw_lines) == 504, len(raw_lines)
        v = tools_cli(repo, out, "validate")
        assert v.returncode == 0, v.stderr[-2000:]
        assert "p626 validation ok: 504 records" in v.stdout, v.stdout[:400]
        red = open(os.path.join(out, "p626_reduced_summary.txt"),
                   encoding="utf-8").read()
        assert "job memory-valid: yes" in red, red[:400]
        assert "job time-valid scenarios: 7/7" in red, red[:400]
        ident = open(os.path.join(out, "p626_identity.txt"),
                     encoding="utf-8").read()
        assert "p626 identity ok:" in ident and CLASS_KEY in ident, ident[:400]
        assert not os.path.exists(os.path.join(out, "bin")), \
            "$OUT/bin still exists after the drop step"
        bsha = open(os.path.join(out, "binary.sha256"),
                    encoding="utf-8").read().strip()
        assert re.fullmatch(r"[0-9a-f]{64}  g1_wild_judge", bsha), bsha
        for name in ("machine.txt", "mimalloc-version.txt",
                     "p626_reduced_summary.txt"):
            assert b"\x1b" not in open(os.path.join(out, name), "rb").read(), \
                "ANSI escape leaked into " + name
        print("PASS artifacts: order.txt == order_lines() byte for byte, 504 "
              "stdout/status pairs, real validate/identity CLI green, reduce "
              "7/7 memory-valid, bin dropped, binary.sha256 intact, no ANSI")

        good_out_copy = os.path.join(root, "good_out")
        shutil.copytree(out, good_out_copy)

        # ---- counterfactual: O5r snapshot under $OUT is wiped by clean
        cf_text = open(YML, encoding="utf-8", newline="").read()
        cf_text = cf_text.replace('mkdir -p "$RUNNER_TEMP"',
                                  'mkdir -p "$RUNNER_TEMP"\n          mkdir -p "$OUT"')
        cf_text = cf_text.replace('} > "$RUNNER_TEMP/p626_machine.txt"',
                                  '} > "$OUT/p626_machine.txt"')
        assert cf_text != open(YML, encoding="utf-8", newline="").read()
        croot, crepo, ctracked, cbin = fresh_sandbox("p626_cf_", cf_text)
        cf_yml = os.path.join(croot, "cf_p626_slot.yml")
        with open(cf_yml, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(cf_text)
        try:
            cscript = os.path.join(croot, "scripts")
            p = run_step(STEP_O5R, crepo, cbin, os.path.join(croot, "runner_temp"),
                         os.path.join(crepo, "p626_out"), cscript,
                         yml_path=cf_yml)
            assert p.returncode == 0, p.stderr[-1500:]
            cf_snap = os.path.join(crepo, "p626_out", "p626_machine.txt")
            assert os.path.isfile(cf_snap)
            removed = checkout_clean(crepo, ctracked)
            assert not os.path.exists(cf_snap), \
                "counterfactual: clean did not wipe the $OUT snapshot"
            p = run_step(STEP_SOURCE, crepo, cbin,
                         os.path.join(croot, "runner_temp"),
                         os.path.join(crepo, "p626_out"), cscript,
                         yml_path=cf_yml)
            assert p.returncode != 0, \
                "counterfactual: source step accepted a wiped O5r snapshot"
            print("PASS counterfactual (O5r snapshot under $OUT): checkout "
                  "clean wiped %d file(s); source identity step failed closed"
                  % removed)
        finally:
            if os.environ.get("P626_EMUL_KEEP") != "1":
                shutil.rmtree(croot, ignore_errors=True)

        # ---- negatives (b)-(e): mutated STUB -> real step must fail
        def negative_sandbox(tag):
            nroot, nrepo, _ntracked, nbin = fresh_sandbox("p626_neg_%s_" % tag)
            nout = os.path.join(nrepo, "p626_out")
            shutil.copytree(good_out_copy, nout)
            return nroot, nrepo, nout, nbin

        def neg_collect(nroot, nrepo, nout, nbin, why, needle):
            p = run_step(STEP_NORM, nrepo, nbin, os.path.join(nroot, "runner_temp"),
                         nout, os.path.join(nroot, "scripts"))
            assert p.returncode != 0, why + ": Normalize collect accepted bad input"
            blob = p.stdout + p.stderr
            assert needle in blob, (why, needle, blob[-1200:])
            print("PASS negative (%s): Normalize collect failed closed" % why)

        # (a) O5r with no CPU model available
        aroot, arepo, _atracked, abin = fresh_sandbox("p626_neg_a_")
        try:
            p = run_step(STEP_O5R, arepo, abin,
                         os.path.join(aroot, "runner_temp"),
                         os.path.join(arepo, "p626_out"),
                         os.path.join(aroot, "scripts"), no_cpu="1")
            assert p.returncode != 0, "(a): O5r accepted a missing CPU model"
            assert "O5r VOID" in p.stderr, p.stderr[-1200:]
            print("PASS negative (a): O5r failed closed with O5r VOID "
                  "(no CPU model)")
        finally:
            if os.environ.get("P626_EMUL_KEEP") != "1":
                shutil.rmtree(aroot, ignore_errors=True)

        # (b) stub emits two JSON lines for record 1
        nroot, nrepo, nout, nbin = negative_sandbox("b")
        try:
            s, _rc = stub_launch(nroot, nout, "two_lines", *FIRST_LAUNCH)
            assert s.count("\n") == 2
            neg_collect(nroot, nrepo, nout, nbin, "two JSON lines", "one JSON line")
        finally:
            if os.environ.get("P626_EMUL_KEEP") != "1":
                shutil.rmtree(nroot, ignore_errors=True)

        # (c) stub exits non-zero for record 1; the rc is recorded in .status
        nroot, nrepo, nout, nbin = negative_sandbox("c")
        try:
            _s, rc = stub_launch(nroot, nout, "exit_code", *FIRST_LAUNCH)
            assert rc != 0
            neg_collect(nroot, nrepo, nout, nbin,
                        "non-zero judge exit (status %d)" % rc, "expected 0")
        finally:
            if os.environ.get("P626_EMUL_KEEP") != "1":
                shutil.rmtree(nroot, ignore_errors=True)

        # (d) stub record with payload_start_bytes = 270336 (pre-#566)
        nroot, nrepo, nout, nbin = negative_sandbox("d")
        try:
            stub_launch(nroot, nout, "payload_start", *FIRST_LAUNCH)
            p = run_step(STEP_NORM, nrepo, nbin,
                         os.path.join(nroot, "runner_temp"), nout,
                         os.path.join(nroot, "scripts"))
            assert p.returncode == 0, p.stderr[-1500:]
            p = run_step(STEP_VALID, nrepo, nbin,
                         os.path.join(nroot, "runner_temp"), nout,
                         os.path.join(nroot, "scripts"))
            assert p.returncode != 0, "(d): Validate records accepted 270336"
            blob = p.stdout + p.stderr
            assert "compact layout oracle failed" in blob and "270336" in blob, \
                blob[-1200:]
            print("PASS negative (d): Validate records failed closed with the "
                  "payload-start oracle message")
        finally:
            if os.environ.get("P626_EMUL_KEEP") != "1":
                shutil.rmtree(nroot, ignore_errors=True)

        # (e) stub record with a wrong checksum
        nroot, nrepo, nout, nbin = negative_sandbox("e")
        try:
            stub_launch(nroot, nout, "bad_checksum", *FIRST_LAUNCH)
            p = run_step(STEP_NORM, nrepo, nbin,
                         os.path.join(nroot, "runner_temp"), nout,
                         os.path.join(nroot, "scripts"))
            assert p.returncode == 0, p.stderr[-1500:]
            p = run_step(STEP_VALID, nrepo, nbin,
                         os.path.join(nroot, "runner_temp"), nout,
                         os.path.join(nroot, "scripts"))
            assert p.returncode != 0, "(e): Validate records accepted a bad checksum"
            blob = p.stdout + p.stderr
            assert "checksum oracle failed" in blob, blob[-1200:]
            print("PASS negative (e): Validate records failed closed (checksum)")
        finally:
            if os.environ.get("P626_EMUL_KEEP") != "1":
                shutil.rmtree(nroot, ignore_errors=True)

        print("P626 slot shell emul OK (%.1fs)" % (time.time() - t0))
        return 0
    finally:
        if os.environ.get("P626_EMUL_KEEP") != "1":
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(emul())
