#!/usr/bin/env python3
"""Offline shell emulation for the P597 slots (Task #478).

Extracts every actual `run: |` block from both p597 slot YAMLs, executes them
with bash against fake cargo/rustc/git/valgrind/callgrind_annotate and a fake
judge that generates records from the ACTUAL argv/env of each invocation, then
strictly validates journals, ABBA order/cardinality (exactly seven rounds),
checksum equality, oracle keys/FD activation, Callgrind symbols, and both
digest reducers. No real binary, cargo, build, test, bench, run, or doc is
ever executed. Negative controls prove every listed failure mode is caught.

usage: p597_shell_emul.py <repo_root> <scratch_dir> <bash>
"""
import json
import os
import stat
import subprocess
import sys

repo, scratch = map(os.path.abspath, sys.argv[1:3])
bash = sys.argv[3] if len(sys.argv) > 3 else "bash"

def _is_wsl():
    r = subprocess.run([bash, "-c", "uname -r"], text=True, capture_output=True)
    return "microsoft" in r.stdout.lower()

def to_posix(path):
    """Path spelling the target bash resolves: cygpath (msys/WSL) when available,
    else /mnt/x for WSL or the forward-slash drive path for msys (P600 ref)."""
    fwd = path.replace("\\", "/")
    try:
        c = subprocess.run([bash, "-c", 'cygpath -u "' + fwd + '" 2>/dev/null'], text=True, capture_output=True)
        if c.returncode == 0 and c.stdout.strip():
            return c.stdout.strip()
    except OSError:
        pass
    if len(fwd) > 2 and fwd[1] == ":" and _is_wsl():
        return "/mnt/" + fwd[0].lower() + fwd[2:]
    return fwd
TIME_YML = os.path.join(repo, "docs/perf/p597/p597_time_rss_slot.yml")
CG_YML = os.path.join(repo, "docs/perf/p597/p597_callgrind_slot.yml")
TIME_STEPS = ("Provenance", "Build each timed arm in its own target directory", "Timed ABBA samples", "Digest and assert")
CG_STEPS = ("Install and capture provenance", "Build isolated production binaries and separate diagnostic oracle", "Whole-run profiles, machine Ir records, and untimed oracle", "Strict digest")
SCEN7 = ("grow64", "grow1k", "growmix", "regrow", "large", "wild", "phase")
CG_SCEN = ("grow64", "growmix", "regrow", "wild", "phase", "large")
SEFER_SYMS = ("a_dealloc", "a_alloc", "flush_run", "alloc_small", "pop_free", "find_segment_with_free_impl", "carve_block_with_refill")
CASES = []

# ---------------------------------------------------------------- extraction
def blocks(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    out = {}
    order = []
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("- name: "):
            name = s[len("- name: "):]
            j = i + 1
            while lines[j].strip() != "run: |":
                j += 1
            indent = len(lines[j + 1]) - len(lines[j + 1].lstrip())
            body = []
            k = j + 1
            while k < len(lines) and (not lines[k].strip() or len(lines[k]) - len(lines[k].lstrip()) >= indent):
                body.append(lines[k][indent:] if lines[k].strip() else "")
                k += 1
            out[name] = "\n".join(body)
            order.append(name)
    return out, order

TIME_BLOCKS, TIME_ORDER = blocks(TIME_YML)
CG_BLOCKS, CG_ORDER = blocks(CG_YML)

def check_order(order, expected, label):
    assert list(order) == list(expected), (
        label + " run-block sequence in YAML is " + repr(list(order))
        + ", expected exactly " + repr(list(expected)))

check_order(TIME_ORDER, TIME_STEPS, "time slot")
check_order(CG_ORDER, CG_STEPS, "callgrind slot")
for name in TIME_STEPS:
    assert name in TIME_BLOCKS, name
for name in CG_STEPS:
    assert name in CG_BLOCKS, name

# ---------------------------------------------------------------- scratch layout
if os.path.exists(scratch):
    import shutil  # noqa: E402
    shutil.rmtree(scratch)
os.makedirs(scratch, exist_ok=True)
bin_dir = os.path.join(scratch, "bin")
os.makedirs(bin_dir, exist_ok=True)
os.makedirs(os.path.join(scratch, "target"), exist_ok=True)
# Run blocks use repo-relative paths (docs/..., Cargo.lock, target/...); mirror them.
docs_copy = os.path.join(scratch, "docs")
import shutil  # noqa: E402
os.makedirs(os.path.dirname(docs_copy), exist_ok=True)
shutil.copytree(os.path.join(repo, "docs/perf/p597"), os.path.join(docs_copy, "perf", "p597"))
lock = os.path.join(repo, "Cargo.lock")
if os.path.exists(lock):
    shutil.copy(lock, os.path.join(scratch, "Cargo.lock"))

PYW = sys.executable.replace("\\", "/")   # windows-spelling path for argv to a windows interpreter
PYB = to_posix(sys.executable)            # bash-executable spelling of the same interpreter
S_WIN = scratch.replace("\\", "/")
S = to_posix(scratch)
JLOGW = S_WIN + "/judge_invocations.log"  # opened by the windows-interpreter fake judge
TOOLLOG = to_posix(os.path.join(scratch, "tool.log"))
GUARD = to_posix(os.path.join(scratch, "no-build"))

def write_script(name, body):
    path = os.path.join(bin_dir, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return path

# ---------------------------------------------------------------- fake tools
# Fake judge: derives every record from the ACTUAL argv (binary label, scenario,
# arm arg, seed, scale) of each invocation; enforces arm/binary mapping.
write_script("_p597_fake_judge.py", f'''import hashlib, json, sys
LABEL = sys.argv[1]
scenario, arm_arg, seed, scale = sys.argv[2:6]
with open({JLOGW!r}, "a", encoding="utf-8") as f:
    f.write(f"{{LABEL}} {{scenario}} {{arm_arg}} {{seed}} {{scale}}\\n")
want = "mi" if LABEL == "mi" or LABEL.endswith("-mi") else "sefer"
if arm_arg != want:
    sys.stderr.write(f"fake judge: arm arg {{arm_arg}} does not match binary {{LABEL}}\\n")
    raise SystemExit(3)
checksum = int(hashlib.sha256((scenario + "@" + scale).encode()).hexdigest()[:8], 16)
r = {{"scenario": scenario, "arm": want, "seed": int(seed), "scale": float(scale), "ops": 1000,
      "checksum": checksum, "ns_per_op": 100.0, "peak_rss": 1048576}}
if LABEL.startswith("oracle"):
    r["p597_activation_oracle"] = {{"fd_frees": 99, "own_small_frees": 100, "registry_magazine_pushes": 0,
        "fd_links": 20, "fd_pending_hits": 2, "fd_scalar_allocs": 3, "directory_sets": 1, "directory_clears": 1,
        "own_small_free_share": 0.995, "cfg_active": True, "compiled_marker": True}}
print(json.dumps(r, separators=(",", ":"), allow_nan=False))
''')

# Fake cargo: never builds; validates that --cfg is passed via RUSTFLAGS only,
# refuses cargo-level --cfg arguments, and refuses to run once the timed/profiling
# phase guard exists. It materializes the fake judge binary at the expected path.
write_script("cargo", f'''#!/usr/bin/env bash
set -euo pipefail
printf 'cargo %s\\n' "$*" >> "{TOOLLOG}"
for a in "$@"; do
  if [[ "$a" == "--cfg" ]]; then
    echo "p597-emul: cargo --cfg argument is forbidden; pass cfg through RUSTFLAGS" >&2
    exit 3
  fi
done
if [[ -e "{GUARD}" ]]; then
  echo "p597-emul: cargo build attempted after the timed/profiling phase started" >&2
  exit 4
fi
[[ "${{1:-}}" == "-V" || "${{1:-}}" == "--version" ]] && {{ echo "cargo 1.80.0 (p597-emul synthetic)"; exit 0; }}
[[ "${{1:-}}" == "build" ]] || {{ echo "p597-emul: only 'cargo build' is emulated" >&2; exit 5; }}
rf="${{RUSTFLAGS:-}}"
[[ "$rf" == *"--check-cfg=cfg(p597_fd)"* && "$rf" == *"--check-cfg=cfg(p597_fd_mag)"* ]] \\
  || {{ echo "p597-emul: RUSTFLAGS must carry both p597 check-cfg strings" >&2; exit 5; }}
have=none
[[ "$rf" == *"--cfg p597_fd_mag"* ]] && have=fd_mag
[[ "$have" == none && "$rf" == *"--cfg p597_fd"* ]] && have=fd
td=""; feats=""
prev=""
for a in "$@"; do
  case "$prev" in --target-dir) td="$a";; --features) feats="$a";; esac
  prev="$a"
done
case "${{td##*/}}" in
  p597-build-b|p597-build-b2|p597-build-mi|p597-cg-prod|p597-cg-mi) need=none; label=b;;
  p597-build-x|p597-cg-fd) need=fd;;
  p597-build-xa|p597-build-oracle-xa) need=fd_mag;;
  p597-build-oracle-x|p597-cg-oracle) need=fd;;
  *) echo "p597-emul: unexpected target dir: $td" >&2; exit 5;;
esac
case "${{td##*/}}" in
  p597-build-b) label=b;;
  p597-build-b2) label=b2;;
  p597-build-mi) label=mi;;
  p597-cg-mi) label=cg-mi;;
  p597-build-x) label=x;;
  p597-build-xa) label=xa;;
  p597-build-oracle-x) label=oracle-x;;
  p597-build-oracle-xa) label=oracle-xa;;
  p597-cg-prod) label=cg-sefer;;
  p597-cg-fd) label=cg-sefer-fd;;
  p597-cg-oracle) label=oracle-cg;;
esac
case "${{td##*/}}" in
  *oracle*) [[ "$feats" == "production internals bench-internals" ]] || {{ echo "p597-emul: oracle build needs diagnostics features" >&2; exit 5; }};;
  *) [[ "$feats" == "production" ]] || {{ echo "p597-emul: profiled build must be production-only" >&2; exit 5; }};;
esac
[[ "$need" == "$have" ]] || {{ echo "p597-emul: target dir $td needs cfg $need in RUSTFLAGS, got $have" >&2; exit 6; }}
mkdir -p "$td/release/examples"
cat > "$td/release/examples/g1_wild_judge" <<EMULEOF
#!/usr/bin/env bash
exec "{PYB}" "{S_WIN}/bin/_p597_fake_judge.py" "$label" "\\$@"
EMULEOF
chmod +x "$td/release/examples/g1_wild_judge"
''')

write_script("rustc", f'''#!/usr/bin/env bash
printf 'rustc %s\\n' "$*" >> "{TOOLLOG}"
echo "rustc 1.80.0 (p597-emul synthetic)"
''')
write_script("git", f'''#!/usr/bin/env bash
printf 'git %s\\n' "$*" >> "{TOOLLOG}"
if [[ "${{1:-}}" == "rev-parse" && "${{2:-}}" == "HEAD" && $# -eq 2 ]]; then echo synthetic-commit; exit 0; fi
if [[ "${{1:-}}" == "rev-parse" && "${{2:-}}" == "HEAD^{{tree}}" && $# -eq 2 ]]; then echo synthetic-tree; exit 0; fi
if [[ "${{1:-}}" == "status" ]]; then exit 0; fi
echo "unexpected fake git args: $*" >&2
exit 2
''')
write_script("hostname", f'#!/usr/bin/env bash\nprintf \'hostname %s\\n\' "$*" >> "{TOOLLOG}"\necho p597-emul-host\n')
write_script("uname", f'#!/usr/bin/env bash\nprintf \'uname %s\\n\' "$*" >> "{TOOLLOG}"\necho "Linux p597-emul 6.0 synthetic"\n')
write_script("sudo", f'#!/usr/bin/env bash\nprintf \'sudo %s\\n\' "$*" >> "{TOOLLOG}"\n')
write_script("apt-get", f'#!/usr/bin/env bash\nprintf \'apt-get %s\\n\' "$*" >> "{TOOLLOG}"\n')
write_script("python", f'#!/usr/bin/env bash\nexec "{PYB}" "$@"\n')
write_script("python3", f'#!/usr/bin/env bash\nexec "{PYB}" "$@"\n')

# Fake valgrind: executes the given binary (the fake judge) with its actual argv,
# then writes a pseudo callgrind out file carrying per-symbol Ir totals.
write_script("valgrind", f'''#!/usr/bin/env bash
set -euo pipefail
if [[ "${{1:-}}" == "--version" ]]; then echo "valgrind-3.22.0-p597-emul"; exit 0; fi
out=""; cache=no
while (($#)); do
  case "$1" in
    --tool=callgrind) ;;
    --callgrind-out-file=*) out="${{1#*=}}";;
    --cache-sim=yes) cache=yes;;
    --cache-sim=no) ;;
    -*) echo "unexpected valgrind flag: $1" >&2; exit 2;;
    *) break;;
  esac
  shift
done
[[ -n "$out" ]] || {{ echo "missing --callgrind-out-file" >&2; exit 2; }}
bin="$1"; shift
"$bin" "$@"
exec "{PYB}" "{S_WIN}/bin/_p597_fake_cgout.py" "$out" "$bin" "$cache" "$@"
''')
write_script("_p597_fake_cgout.py", '''import sys
out, bin_path, cache = sys.argv[1], sys.argv[2], sys.argv[3]
scenario, arm_arg, seed, scale = sys.argv[4:8]
base = bin_path.replace("\\\\", "/").rsplit("/", 1)[-1]
label = {"judge-sefer": "sefer", "judge-sefer-fd": "sefer-fd", "judge-mi": "mi"}[base]
symbols = ("mi_free", "mi_malloc_aligned") if label == "mi" else ("a_dealloc", "a_alloc", "flush_run", "alloc_small", "pop_free", "find_segment_with_free_impl", "carve_block_with_refill")
bonus = 500000 if cache == "yes" else 0
mul = 2 if float(scale) > 0.5 else 1
lines = ["# p597-emul pseudo callgrind profile", "arm=" + label, "scenario=" + scenario, "scale=" + scale, "cache=" + cache]
for i, sym in enumerate(symbols):
    lines.append(f"{sym} {(1000000 + 7919 * i) * mul + bonus}")
with open(out, "w", encoding="utf-8", newline="\\n") as f:
    f.write("\\n".join(lines) + "\\n")
''')

# Fake callgrind_annotate: converts the pseudo profile into annotate-shaped rows.
write_script("callgrind_annotate", f'''#!/usr/bin/env bash
set -euo pipefail
[[ "${{1:-}}" == "--inclusive=no" && "${{2:-}}" == "--threshold=0" && $# -eq 3 ]] \\
  || {{ echo "unexpected callgrind_annotate args: $*" >&2; exit 2; }}
exec "{PYB}" "{S_WIN}/bin/_p597_fake_annotate.py" "$3"
''')
write_script("_p597_fake_annotate.py", '''import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
if not text.startswith("# p597-emul pseudo callgrind profile"):
    sys.exit("not a p597-emul pseudo callgrind profile")
for line in text.splitlines():
    if line.startswith("#"):
        continue
    if "=" in line:
        print(line)
        continue
    sym, ir = line.split()
    print(f"  {int(ir):,d}  {sym}")
''')

# ---------------------------------------------------------------- environment
posix_path = subprocess.run([bash, "-c", 'printf %s "$PATH"'], text=True, capture_output=True).stdout.strip()
posix_scratch = subprocess.run([bash, "-c", f'cygpath -u "{scratch}" 2>/dev/null || printf %s "{scratch}"'], text=True, capture_output=True).stdout.strip()
posix_home = subprocess.run([bash, "-c", 'printf %s "${HOME:-/tmp}"'], text=True, capture_output=True).stdout.strip() or "/tmp"
base_env = {k: v for k, v in os.environ.items() if not k.startswith(("WJ_", "G1_"))}
base_env["PATH"] = to_posix(bin_dir) + ":" + posix_path
base_env["HOME"] = posix_home

def run_step(name, body, env):
    path = os.path.join(scratch, "workflow-step.sh")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(body + "\n")
    # Some bashes (WSL interop) rewrite a PATH handed in via env; export inside bash instead.
    cmd = 'export PATH="' + to_posix(bin_dir) + ':$PATH"\nexec bash "' + to_posix(path) + '"\n'
    return subprocess.run([bash, "-c", cmd], cwd=scratch, env=env, text=True, capture_output=True)

def must_step(env, group, name):
    r = run_step(name, group[name], env)
    assert r.returncode == 0, (name, r.returncode, r.stdout[-500:], r.stderr[-1500:])

def expect_fail(desc, fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001  (any failure proves the guard works)
        CASES.append(desc)
        print(f"case ok: {desc} [{type(e).__name__}]")
        return
    raise AssertionError("negative control did not fail: " + desc)

def case(desc):
    CASES.append(desc)
    print(f"case ok: {desc}")

# ---------------------------------------------------------------- digest import
sys.path.insert(0, os.path.join(repo, "docs", "perf", "p597"))
import p597_results_digest as digest  # noqa: E402

def load_jsonl(path):
    return [json.loads(x) for x in open(path, encoding="utf-8").read().splitlines()]

# ---------------------------------------------------------------- time slot
time_env = dict(base_env)
for name in TIME_STEPS:
    must_step(time_env, TIME_BLOCKS, name)
case("time slot: all four workflow run blocks executed with fake tools")

out = os.path.join(scratch, "target", "p597-time-rss")
prov = json.load(open(os.path.join(out, "provenance.json"), encoding="utf-8"))
assert prov == {"clean": True, "commit": "synthetic-commit", "tree": "synthetic-tree"}
case("time slot: provenance assembled by helper from fake git identity")

jlines = [x.split() for x in open(JLOGW, encoding="utf-8")]
expected = []
for s in SCEN7:
    for r in range(7):
        comps = ("x", "xa", "b2", "mi") if r % 2 == 0 else ("mi", "b2", "xa", "x")
        for c in comps:
            for arm in ("b", c, c, "b"):
                expected.append([arm, s, "mi" if arm == "mi" else "sefer", "1", "1"])
# The oracle runs form a separate untimed loop after all timed scenarios.
for s in SCEN7:
    for a in ("x", "xa"):
        expected.append([f"oracle-{a}", s, "sefer", "1", "1"])
assert len(jlines) == len(expected) == 784 + 14, len(jlines)
assert jlines == expected, "judge invocation sequence does not match the expected ABBA journal"
case("time slot: fake judge records generated per actual argv, exact 7x7x4x4 ABBA invocation order + 14 oracle runs")

seq = [x.split("\t") for x in open(os.path.join(out, "order.txt"), encoding="utf-8").read().splitlines()]
want_seq = []
for s in SCEN7:
    for r in range(7):
        comps = ("x", "xa", "b2", "mi") if r % 2 == 0 else ("mi", "b2", "xa", "x")
        for c in comps:
            for pos, arm in enumerate(("b", c, c, "b"), 1):
                want_seq.append([s, str(r), c, str(pos), arm])
assert seq == want_seq
case("time slot: order/sample journal matches expected exactly seven rounds with ABBA order and cardinality")

tool_lines = open(S_WIN + "/tool.log", encoding="utf-8").read().splitlines()
cargo_lines = [x for x in tool_lines if x.startswith("cargo build")]
assert len(cargo_lines) == 7, cargo_lines
assert all("p597-build-" in x or "p597-cg-" in x for x in cargo_lines)
case("time slot: fake tool log shows all seven builds happened only in the prebuild step")

rows = load_jsonl(os.path.join(out, "raw.jsonl"))
oracle = load_jsonl(os.path.join(out, "oracle.jsonl"))
assert len(rows) == 784 and len(oracle) == 14
digest.reduce_time(rows, oracle, prov)
digest.reduce_call  # referenced to fail loudly if module shape changes
case("time slot: strict digest reducer accepts genuine emulated records")

assert os.path.exists(os.path.join(out, "result.json"))
case("time slot: digest step wrote result.json inside emulation")

# ---------------------------------------------------------------- negative controls
def neg(fn, desc):
    expect_fail(desc, fn)

def run_fake_cargo(args, env=None):
    quoted = " ".join("'" + a.replace("'", "'\\''") + "'" for a in args)
    cmd = 'export PATH="' + to_posix(bin_dir) + ':$PATH"\nbash "' + to_posix(os.path.join(bin_dir, "cargo")) + '" ' + quoted
    r = subprocess.run([bash, "-c", cmd], cwd=scratch, env=env or base_env, text=True, capture_output=True)
    return r

# 1. cargo --cfg passed outside RUSTFLAGS must fail (guard not yet armed).
r = run_fake_cargo(["build", "--release", "--cfg", "p597_fd", "--target-dir", "target/p597-build-x", "--example", "g1_wild_judge", "--features", "production"])
assert r.returncode != 0 and "--cfg argument is forbidden" in r.stderr, (r.returncode, r.stderr)
case("cargo --cfg argument outside RUSTFLAGS rejected")

# ---------------------------------------------------------------- callgrind slot
must_step(base_env, CG_BLOCKS, CG_STEPS[0])
must_step(base_env, CG_BLOCKS, CG_STEPS[1])
# Create the no-build guard: any cargo after this point must fail (negative case 2 also proves it).
open(S_WIN + "/no-build", "w").close()
must_step(base_env, CG_BLOCKS, CG_STEPS[2])
must_step(base_env, CG_BLOCKS, CG_STEPS[3])
case("callgrind slot: all four workflow run blocks executed; profiling loop ran with zero builds (guard armed)")

cg_out = os.path.join(scratch, "target", "p597-callgrind")
cg_j = [x.split() for x in open(JLOGW, encoding="utf-8")][798:]
cg_expected = []
for s in CG_SCEN:
    scales = ("0.125", "1") if s in ("grow64", "growmix") else ("0.125",)
    for scale in scales:
        for cache in (("no", "yes") if s in ("wild", "phase") else ("no",)):
            for arm, arg in (("sefer", "sefer"), ("sefer-fd", "sefer"), ("mi", "mi")):
                cg_expected.append([f"cg-{arm}", s, arg, "1", scale])
    cg_expected.append(["oracle-cg", s, "sefer", "1", "0.125"])
assert cg_j == cg_expected, "callgrind judge invocation sequence mismatch"
case("callgrind slot: judge invocations match exact scenario/scale/cache-pass/arm matrix")

cg_rows = load_jsonl(os.path.join(cg_out, "callgrind.jsonl"))
digest.reduce_call(cg_rows, prov)
case("callgrind slot: digest reducer accepts profiles; checksum equality holds across arms for every scenario/scale/cache pass")

cg_order = [x.split("\t") for x in open(os.path.join(cg_out, "order.txt"), encoding="utf-8").read().splitlines()]
assert len(cg_order) == len(cg_rows)
for line in cg_order:
    assert len(line) == 5 and line[3] in ("sefer", "sefer-fd", "mi") and line[4] in ("sefer", "mi") and line[2] in ("no", "yes")
case("callgrind slot: order journal present with valid arm/cache columns")

assert os.path.exists(os.path.join(cg_out, "SHA256SUMS.txt"))
case("callgrind slot: SHA256SUMS manifest written")

# ---------------------------------------------------------------- negative controls
def neg(fn, desc):
    expect_fail(desc, fn)

# 2. any build after the timed/profiling phase started must fail (guard exists).
r = run_fake_cargo(["build", "--release", "--target-dir", "target/p597-build-b", "--example", "g1_wild_judge", "--features", "production"])
assert r.returncode != 0 and "after the timed/profiling phase" in r.stderr, (r.returncode, r.stderr)
case("cargo build after timed phase guard rejected")

def expect_invalid(desc, fn):
    try:
        fn()
    except digest.Invalid:
        case(desc)
        return
    raise AssertionError("digest accepted invalid input: " + desc)

negdir = os.path.join(scratch, "neg")
os.makedirs(negdir, exist_ok=True)

# 3. arm/sample order invalid.
bad = [dict(x) for x in rows]; bad[0]["block_position"] = 2
neg_rows = os.path.join(negdir, "bad-order.jsonl")
open(neg_rows, "w", encoding="utf-8").write("\n".join(json.dumps(x, separators=(",", ":")) for x in bad) + "\n")
expect_invalid("output arm/ABBA position invalid rejected by reducer", lambda: digest.reduce_time(load_jsonl(neg_rows), oracle, prov))

# 4. sample count invalid.
short_rows = os.path.join(negdir, "short.jsonl")
open(short_rows, "w", encoding="utf-8").write("\n".join(json.dumps(x, separators=(",", ":")) for x in rows[1:]) + "\n")
expect_invalid("sample count/cardinality invalid rejected by reducer", lambda: digest.reduce_time(load_jsonl(short_rows), oracle, prov))

# 5. checksum mismatch within timed arm group.
bad = [dict(x) for x in rows]; bad[5]["checksum"] = 6
badf = os.path.join(negdir, "bad-ck.jsonl")
open(badf, "w", encoding="utf-8").write("\n".join(json.dumps(x, separators=(",", ":")) for x in bad) + "\n")
expect_invalid("timed checksum mismatch rejected by reducer", lambda: digest.reduce_time(load_jsonl(badf), oracle, prov))

# 6. missing diagnostic oracle keys.
bad_oracle = [dict(x) for x in oracle]; bad_oracle[0] = {k: v for k, v in bad_oracle[0].items() if k != "fd_links"}
badof = os.path.join(negdir, "bad-oracle.jsonl")
open(badof, "w", encoding="utf-8").write("\n".join(json.dumps(x, separators=(",", ":")) for x in bad_oracle) + "\n")
expect_invalid("missing diagnostic oracle key rejected by reducer", lambda: digest.reduce_time(rows, load_jsonl(badof), prov))

# 7/8. FD activation below .99 and nonzero magazine pushes, via the oracle helper.
TOOLS = os.path.join(scratch, "docs", "perf", "p597", "p597_slot_tools.py")
def oracle_neg(desc, override):
    o = {"fd_frees": 99, "own_small_frees": 100, "registry_magazine_pushes": 0, "fd_links": 20,
         "fd_pending_hits": 2, "fd_scalar_allocs": 3, "directory_sets": 1, "directory_clears": 1,
         "own_small_free_share": 0.995, "cfg_active": True, "compiled_marker": True}
    o.update(override)
    raw = {"checksum": 1, "ns_per_op": 1.0, "peak_rss": 1.0, "p597_activation_oracle": o}
    rawp = os.path.join(negdir, desc.replace(" ", "-") + ".json")
    with open(rawp, "w", encoding="utf-8") as f:
        f.write(json.dumps(raw, separators=(",", ":")) + "\n")
    r = subprocess.run([bash, "-c", 'export PATH="' + to_posix(bin_dir) + ':$PATH"; ' + f'"python" -B -I "{TOOLS.replace(chr(92), '/')}" oracle --raw "{rawp.replace(chr(92), '/')}" --scenario grow64 --arm x'], cwd=scratch, env=base_env, text=True, capture_output=True)
    if r.returncode == 0:
        raise AssertionError("oracle helper accepted invalid activation: " + desc)
    case(desc)

oracle_neg("FD activation below .99 rejected by oracle helper", {"fd_frees": 98})
oracle_neg("nonzero registry magazine pushes rejected by oracle helper", {"registry_magazine_pushes": 1})
oracle_neg("oracle cfg_active marker absent rejected by oracle helper", {"cfg_active": False})

# 9. missing Callgrind symbol via the callgrind helper.
ann = os.path.join(cg_out, "annotate-grow64-sefer-s0.125-cacheno.txt")
lines = [x for x in open(ann, encoding="utf-8").read().splitlines() if "carve_block_with_refill" not in x]
ann_bad = os.path.join(negdir, "annotate-missing.txt")
open(ann_bad, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
raw_ok = os.path.join(cg_out, "raw-grow64-sefer-s0.125-cacheno.json")
r = subprocess.run([bash, "-c", 'export PATH="' + to_posix(bin_dir) + ':$PATH"; ' + f'"python" -B -I "{TOOLS.replace(chr(92), '/')}" callgrind --arm sefer --scenario grow64 --scale 0.125 --cache no --annotate "{ann_bad.replace(chr(92), '/')}" --raw "{raw_ok.replace(chr(92), '/')}"'], cwd=scratch, env=base_env, text=True, capture_output=True)
if r.returncode == 0:
    raise AssertionError("callgrind helper accepted a profile with missing symbols")
case("missing Callgrind symbols rejected by callgrind helper")

# 10. wrong checksum across the Callgrind arm group.
bad_cg = [dict(x) for x in cg_rows]; bad_cg[1]["checksum"] = 999999
badcgf = os.path.join(negdir, "bad-cg.jsonl")
open(badcgf, "w", encoding="utf-8").write("\n".join(json.dumps(x, separators=(",", ":")) for x in bad_cg) + "\n")
expect_invalid("wrong Callgrind arm-group checksum rejected by reducer", lambda: digest.reduce_call(load_jsonl(badcgf), prov))

# 11. malformed/reordered workflow step sequence must be rejected: the YAML
# order check (check_order) fails when the extracted block sequence is not
# exactly the expected workflow order.
for desc, mutated in (
    ("reordered time-slot step sequence rejected by order check",
     [TIME_STEPS[1], TIME_STEPS[0]] + list(TIME_STEPS[2:])),
    ("malformed/missing step sequence rejected by order check",
     [TIME_STEPS[0], TIME_STEPS[1], TIME_STEPS[2]]),
):
    try:
        check_order(mutated, TIME_STEPS, "negative control")
    except AssertionError:
        case(desc)
    else:
        raise AssertionError("order check accepted invalid sequence: " + desc)

print(f"P597 shell emulation: PASS; {len(CASES)} cases executed")
