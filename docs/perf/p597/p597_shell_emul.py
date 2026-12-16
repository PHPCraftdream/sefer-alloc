#!/usr/bin/env python3
"""Offline shell emulation for the P597 slots (Task #478).

Extracts every actual `run: |` block from both p597 slot YAMLs, executes them
with bash against fake cargo/rustc/git/valgrind (writing real callgrind-format
.out files) and a fake judge that generates records from the ACTUAL argv/env of
each invocation, then
strictly validates journals, ABBA order/cardinality (exactly seven rounds),
checksum equality, oracle keys/FD activation, Callgrind symbols, and both
digest reducers. No real binary, cargo, build, test, bench, run, or doc is
ever executed. Negative controls prove every listed failure mode is caught.

usage: p597_shell_emul.py <repo_root> <scratch_dir> <bash>
"""
import contextlib
import io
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
# Curated profile inventory mirrors p597_slot_tools.py PROFILE_ROWS: exact full
# demangled names verified against real raw profiles (docs/perf/j7/raw). The
# fake profiles emit ONLY these names; the logical source labels flush_run /
# carve_block_with_refill and alloc_small / pop_free are deliberately NOT
# emitted (matching the real profiles, where no fn=/cfn= carries them), so they
# become "absent from profile" rows in the helper output. For the sefer-fd (FD-B)
# arm the fake profile additionally matches the REAL FD-B raw profile shape
# (.rush/p625data/cg-grow64-sefer-fd-s0.125-cacheno.out): ONLY run_alloc /
# run_free / a_alloc / a_dealloc plus AllocCore::alloc_small_via_discovery, and
# NO magazine anchors — FD-B has no magazine, so the three magazine labels are
# expected-absent rows in the helper output, not failures.
HC = "<sefer_alloc::registry::heap_core::core::HeapCore>::"
AC = "<sefer_alloc::alloc_core::alloc_core::alloc_core_impl::AllocCore>::"
SEFER_SYMS = (  # (label, exact emitted symbol); label None-symbol rows absent
    ("run_alloc", "<g1_wild_judge::Run>::alloc"),
    ("run_free", "<g1_wild_judge::Run>::free"),
    ("a_alloc", "g1_wild_judge::a_alloc"),
    ("a_dealloc", "g1_wild_judge::a_dealloc"),
    ("flush_class_internal", AC + "flush_class_internal"),
    ("try_carve_batch", AC + "try_carve_batch"),
    ("refill_magazine_miss", HC + "refill_magazine_miss"))
SEFER_ABSENT = ("flush_run", "carve_block_with_refill", "alloc_small", "pop_free")
MI_SYMS = (("run_alloc", "<g1_wild_judge::Run>::alloc"),
           ("run_free", "<g1_wild_judge::Run>::free"),
           ("a_alloc", "g1_wild_judge::a_alloc"),
           ("a_dealloc", "g1_wild_judge::a_dealloc"),
           ("mi_free", "mi_free"),
           ("mi_malloc_aligned", "mi_malloc_aligned"))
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
    identity = "fd-a" if LABEL.endswith("xa") else "fd-b"
    r["p597_activation_oracle"] = {{"cfg_active": True, "compiled_marker": True, "oracle_pass": True,
        "arm_identity": identity, "scenario": scenario, "own_small_frees": 100, "fd_frees": 99,
        "own_small_free_share": 0.99, "registry_magazine_pushes": 0,
        "fd_links": 20, "fd_pending_hits": 2, "fd_scalar_allocs": 3,
        "directory_sets": 1, "directory_clears": 1,
        "slow_find_segment_calls": 11,
        "magazine_cursor_events": 9 if identity == "fd-a" else 0,
        "oracle_contract": identity + ": p597-emul FULLY SYNTHETIC contract text (fake tools only)"}}
    # REAL diagnostic output shape (bench-internals): N synthetic
    # 'RESULT ident=value' lines, then the JSON record as the last line. Only
    # oracle invocations print this; timed invocations keep printing pure JSON.
    # The values are plausible and internally consistent but nothing parses
    # them; the JSON record is identical to the pre-fix emul.
    for _ident, _val in (("run_seg_reserved_delta", 257), ("run_seg_released_delta", 223),
            ("sefer_large_cache_used_delta", 0), ("p381_large_cache_hits_delta", 0),
            ("small_payload_decommit_wrapper_attempts_delta", 0), ("thp_advised_bytes_delta", 0),
            ("elapsed_ns", 1004110863), ("pool_req", 1024), ("pool_res", 0),
            ("p222_reuse_delta", 0), ("p222_pool_req", 4), ("p222_pool_res", 4),
            ("p222_adaptive_ceiling_req", 32), ("p222_adaptive_ceiling_resolved", 32),
            ("p222_pool_after_partial_shrink", 0), ("p222_post_shrink_rss_kib", 0),
            ("seg_reserved", 257), ("seg_released", 223),
            ("p222_seg_reserved_delta", 257), ("p222_seg_released_delta", 223),
            ("faults", 318), ("user_ms", 1004), ("kernel_ms", 21)):
        print("RESULT %s=%d" % (_ident, _val))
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
# then writes a REAL callgrind-format out file (Ir-only for cache=no; the
# realistic multi-event cache-sim header for --cache-sim=yes, Ir values
# unchanged, summary equal to the sum of self costs, fn=/cfn= blocks with
# calls= lines) carrying per-symbol self/inclusive Ir for the curated
# inventory only. Fully synthetic figures.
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
HC = "<sefer_alloc::registry::heap_core::core::HeapCore>::"
AC = "<sefer_alloc::alloc_core::alloc_core::alloc_core_impl::AllocCore>::"
if label == "mi":
    syms = (("<g1_wild_judge::Run>::alloc", 800000),
            ("<g1_wild_judge::Run>::free", 700000),
            ("g1_wild_judge::a_alloc", 600000),
            ("g1_wild_judge::a_dealloc", 500000),
            ("mi_free", 400000),
            ("mi_malloc_aligned", 300000))
elif label == "sefer-fd":
    # REAL FD-B raw profile shape (.rush/p625data/cg-grow64-sefer-fd-s0.125-
    # cacheno.out, verified): ONLY the four judge/dispatch symbols (enabled::run
    # / enabled::dispatch spellings) plus AllocCore::alloc_small_via_discovery;
    # FD-B has NO magazine, so the three magazine anchors (flush_class_internal,
    # try_carve_batch, refill_magazine_miss) and pop_free are genuinely absent.
    syms = (("<g1_wild_judge::enabled::run::Run>::alloc", 800000),
            ("<g1_wild_judge::enabled::run::Run>::free", 700000),
            ("g1_wild_judge::enabled::dispatch::a_alloc", 600000),
            ("g1_wild_judge::enabled::dispatch::a_dealloc", 500000),
            ("<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::alloc_small_via_discovery", 450000))
else:
    syms = (("<g1_wild_judge::Run>::alloc", 800000),
            ("<g1_wild_judge::Run>::free", 700000),
            ("g1_wild_judge::a_alloc", 600000),
            ("g1_wild_judge::a_dealloc", 500000),
            (AC + "flush_class_internal", 400000),
            (AC + "try_carve_batch", 300000),
            (HC + "refill_magazine_miss", 200000))
# Fully synthetic-only names (real profiles emit no such fn=/cfn=); present here
# ONLY for the base sefer arm so the emulated positive control can prove an
# emitted curated-absent label is recorded exact, and that they are NOT real
# P609 symbol evidence. The sefer-fd profile stays exactly at the real FD-B
# name set above (alloc_small there matches alloc_small_via_discovery).
extra = () if label != "sefer" else (("p597-emul-synthetic-only::alloc_small", 90000),
                                     ("p597-emul-synthetic-only::pop_free", 80000))
bonus = 50000 if cache == "yes" else 0
mul = 2 if float(scale) > 0.5 else 1
# --cache-sim=yes passes emit the realistic multi-event cache-sim header with
# one cost column per event (Ir first); the Ir values are IDENTICAL to the
# cache=no generator (same arithmetic, bonus included) so the curated Ir
# record is unaffected. Extras are small plausible synthetic figures only.
EV = "Ir Dr Dw I1mr D1mr D1mw ILmr DLmr DLmw"
if cache != "yes":
    cols = lambda v, i: "%d" % v
else:
    def cols(v, i):
        # Real --cache-sim=yes profiles (run 49925549959,
        # .rush/p628data/cg-wild-sefer-s0.125-cacheyes.out) omit TRAILING zero
        # cache columns; the pre-fix strict parser rejected exactly such lines
        # with "cost line column count does not match events". DLmr/DLmw are
        # forced to 0 for every symbol and trailing " 0" tokens are
        # right-trimmed, so cost lines carry fewer than 9 value columns. Ir
        # stays first with identical arithmetic; the summary: line below stays
        # FULL width via cols_sum.
        parts = ["%d" % v, "%d" % ((97 * i) % 1000 + 1), "%d" % ((89 * i) % 900 + 1), "%d" % ((83 * i) % 500 + 1), "%d" % ((79 * i) % 700 + 1), "%d" % ((73 * i) % 600 + 1), "%d" % ((67 * i) % 300 + 1), "0", "0"]
        while parts and parts[-1] == "0":
            parts.pop()
        return " ".join(parts)
cols_sum = (lambda v, i: "%d" % v) if cache != "yes" else (lambda v, i: cols(v, i) + " 0 0")
lines = ["# callgrind format", "# p597-emul FULLY SYNTHETIC profile (not real P609 evidence)",
         "positions: line", "events: " + ("Ir" if cache != "yes" else EV)]
total = 0
for i, (fn, self_ir) in enumerate(syms + extra):
    s = (self_ir + 7919 * i) * mul + bonus
    total += s
    lines.append("fn=" + fn)
    lines.append("0 " + cols(s, i + 1))
lines.append("fn=g1_wild_judge::main")
main_self = 100 * mul + bonus
total += main_self
lines.append("0 " + cols(main_self, 0))
for j, (fn, _self) in enumerate(syms):
    lines.append("cfn=" + fn)
    lines.append("calls=3 0")
    lines.append("0 " + cols(1, j + 1))
lines.append("summary: " + cols_sum(total, 0))
with open(out, "w", encoding="utf-8", newline="\\n") as f:
    f.write("\\n".join(lines) + "\\n")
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
# All paths handed to the emulated bash/WSL/python toolchain must be spelled in
# the bash-resolvable form (to_posix), never raw Windows drive paths.
TOOLSPOSIX = TOOLS.replace(chr(92), "/")
def fwd(p):  # Windows-interpreter spelling for file arguments
    return p.replace(chr(92), "/")
def oracle_neg(desc, override, arm="x"):
    o = {"cfg_active": True, "compiled_marker": True, "oracle_pass": True, "arm_identity": "fd-b",
         "scenario": "grow64", "own_small_frees": 100, "fd_frees": 99, "own_small_free_share": 0.99,
         "registry_magazine_pushes": 0, "fd_links": 20, "fd_pending_hits": 2, "fd_scalar_allocs": 3,
         "directory_sets": 1, "directory_clears": 1, "slow_find_segment_calls": 11,
         "magazine_cursor_events": 0,
         "oracle_contract": "fd-b: p597-emul FULLY SYNTHETIC contract text (fake tools only)"}
    o.update(override)
    raw = {"checksum": 1, "ns_per_op": 1.0, "peak_rss": 1.0, "p597_activation_oracle": o}
    rawp = os.path.join(negdir, desc.replace(" ", "-") + ".json")
    with open(rawp, "w", encoding="utf-8") as f:
        f.write(json.dumps(raw, separators=(",", ":")) + "\n")
    r = subprocess.run([bash, "-c", 'export PATH="' + to_posix(bin_dir) + ':$PATH"; ' + f'"python" -B -I "{TOOLSPOSIX}" oracle --raw "{fwd(rawp)}" --scenario grow64 --arm {arm}'], cwd=scratch, env=base_env, text=True, capture_output=True)
    if r.returncode == 0:
        raise AssertionError("oracle helper accepted invalid activation: " + desc)
    case(desc)

oracle_neg("FD activation below .99 rejected by oracle helper", {"fd_frees": 98})
oracle_neg("nonzero registry magazine pushes rejected by oracle helper", {"registry_magazine_pushes": 1})
oracle_neg("oracle cfg_active marker absent rejected by oracle helper", {"cfg_active": False})

# FD-A (`--arm xa`, cfg(p597_fd_mag)) negatives: same fail-closed contract as
# examples/g1_wild_judge/p597_diag.rs finish() under #[cfg(p597_fd_mag)]
# (p597_diag.rs:81-88 dies on magazine_cursor_events == 0). The emul's fake
# oracle JSON builder sets magazine_cursor_events = 9 only for identity fd-a
# (p597_shell_emul.py ~163/531 in the pre-edit numbering); both controls keep
# every other FD-A gate passing and break exactly one.
FD_A = {"arm_identity": "fd-a", "oracle_contract": "fd-a: p597-emul FULLY SYNTHETIC contract text (fake tools only)"}
# FD-A oracle requires magazine_cursor_events > 0 (slot helper gates at
# p597_slot_tools.py:184-185); zero magazine store/cursor events must fail.
oracle_neg("FD-A with zero magazine_cursor_events rejected by oracle helper",
           dict(FD_A, magazine_cursor_events=0), arm="xa")
# FD-A also requires the direct free path to carry >=99% of own_small_frees
# (p597_slot_tools.py:173); direct_frees == 0 (share consistently 0.0, so the
# consistency check at :172 passes) must fail cleanly on the share gate only.
oracle_neg("FD-A with zero direct-path frees (share 0.0) rejected by oracle helper",
           dict(FD_A, fd_frees=0, own_small_free_share=0.0), arm="xa")

# 8b. Reader counterfactual controls on the REAL checked-in diagnostic fixture
# (docs/perf/p597/p597_oracle_fixture.json, verbatim copy of the captured
# .rush/p624data/oracle-sample.json; the emul copies docs/perf/p597 into the
# scratch tree). The OLD strict single-record reader must REJECT it (proving
# the pre-fix CI failure on real bench-internals output) and the NEW oracle
# reader must ACCEPT and validate it.
sys.path.insert(0, os.path.join(repo, "docs", "perf", "p597"))
import p597_slot_tools as slot_tools  # noqa: E402
FIXTURE = os.path.join(scratch, "docs", "perf", "p597", "p597_oracle_fixture.json")
err = io.StringIO()
try:
    with contextlib.redirect_stderr(err):
        slot_tools.read_single_record(FIXTURE)
except SystemExit:
    assert "expected exactly one JSON record" in err.getvalue(), err.getvalue()
else:
    raise AssertionError("old strict single-record reader accepted the real diagnostic fixture")
rec = slot_tools.read_diagnostic_record(FIXTURE)
o = slot_tools.validate_oracle(rec["p597_activation_oracle"], "x", "grow64",
                               lambda m: (_ for _ in ()).throw(digest.Invalid(m)))
assert rec["checksum"] == 2147483648 and o["oracle_pass"] is True
case("real diagnostic fixture: old strict reader rejects it (pre-fix CI failure), new oracle reader validates it (arm x, grow64, checksum 2147483648)")

raw_ok = os.path.join(cg_out, "raw-grow64-sefer-s0.125-cacheno.json")

# 9. NEGATIVE: a raw Callgrind .out whose summary disagrees with its self costs
# must make the helper fail loudly (P590 reference semantics: totals invalid).
def synth_raw_out(path, syms, calls=True, summary_delta=0, header=True):
    lines = []
    if header:
        lines += ["# callgrind format", "# p597-emul FULLY SYNTHETIC profile (not real P609 evidence)",
                  "positions: line", "events: Ir"]
    total = 0
    for i, (fn, self_ir) in enumerate(syms):
        s = self_ir + 7919 * i
        total += s
        lines += ["fn=" + fn, "0 %d" % s]
    if calls:
        lines += ["fn=g1_wild_judge::main", "0 100"]
        total += 100
        for fn, _s in syms:
            lines += ["cfn=" + fn, "calls=2 0", "0 1"]
    lines.append("summary: %d" % (total + summary_delta))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return total

prof = os.path.join(negdir, "cg-badsummary.out")
synth_raw_out(prof, [(fn, 100000) for _l, fn in SEFER_SYMS], summary_delta=7)
r = subprocess.run([bash, "-c", 'export PATH="' + to_posix(bin_dir) + ':$PATH"; "python" -B -I "' + TOOLSPOSIX + '" callgrind --arm sefer --scenario grow64 --scale 0.125 --cache no --profile "' + fwd(prof) + '" --raw "' + fwd(raw_ok) + '"'], cwd=scratch, env=base_env, text=True, capture_output=True)
if r.returncode == 0:
    raise AssertionError("callgrind helper accepted a raw profile whose self costs contradict the summary")
assert "self costs do not add up" in r.stderr, r.stderr[-1500:]
case("raw .out with invalid summary/totals causes loud helper failure")

# Inclusive-cost lines in the raw .out selftest: p597_slot_tools.parse_callgrind
# DOES consume inclusive Ir — it accumulates call_ir[fn] from each cost line
# following `calls=` under cfn= (p597_slot_tools.py:260-269, esp. :267), and
# profile_rows reports inclusive_ir = self_ir + call_ir and calls per symbol
# (:352-356). This slot therefore genuinely uses inclusive Ir, and the emulated
# .out generator already exercises it: for every curated symbol it emits a
# cfn= + calls= + cost block (p597_shell_emul.py:324-327), and case 11 asserts
# inclusive_ir > 0 and calls > 0 on the parsed MI record (:606). The `[binary]`
# suffix is a callgrind_annotate-row construct only (annotate_rows strips it,
# p597_slot_tools.py:209-229; covered by slot_tools.selftest A1 against the real
# ir.grow64.mi.txt): raw Callgrind .out fn=/cfn= lines never carry it, so it
# deliberately does NOT appear in this emulated .out selftest.

# 10. NEGATIVE: a raw profile missing one MANDATORY anchor function (the
# compiler-emitted AllocCore::try_carve_batch) must fail loudly naming the label
# and the exact requested symbol; never zero, never a proxy.
prof = os.path.join(negdir, "cg-missing-anchor.out")
missing_sym = AC + "try_carve_batch"
synth_raw_out(prof, [(fn, 100000) for _l, fn in SEFER_SYMS if fn != missing_sym])
r = subprocess.run([bash, "-c", 'export PATH="' + to_posix(bin_dir) + ':$PATH"; "python" -B -I "' + TOOLSPOSIX + '" callgrind --arm sefer --scenario grow64 --scale 0.125 --cache no --profile "' + fwd(prof) + '" --raw "' + fwd(raw_ok) + '"'], cwd=scratch, env=base_env, text=True, capture_output=True)
if r.returncode == 0:
    raise AssertionError("callgrind helper accepted a profile with a missing mandatory anchor")
assert "mandatory profile anchors absent" in r.stderr and "try_carve_batch" in r.stderr, r.stderr[-2000:]
case("raw .out missing mandatory anchor (emitted AllocCore::try_carve_batch) rejected by callgrind helper with exact label/symbol")

# 11. POSITIVE synthetic MI sample: the fake mi raw profile parses into a strict
# record with the curated MI rows and consistent Ir/op arithmetic. The workflow
# gzips each .out right after the helper call, so decompress the stored .out.gz
# into the negative dir first (helper input stays a RAW .out, never gzip).
import gzip  # noqa: E402
prof_mi = os.path.join(negdir, "cg-grow64-mi-s0.125-cacheno.out")
with gzip.open(os.path.join(cg_out, "cg-grow64-mi-s0.125-cacheno.out.gz"), "rb") as src, open(prof_mi, "wb") as dst:
    shutil.copyfileobj(src, dst)
raw_mi = os.path.join(cg_out, "raw-grow64-mi-s0.125-cacheno.json")
r = subprocess.run([bash, "-c", 'export PATH="' + to_posix(bin_dir) + ':$PATH"; "python" -B -I "' + TOOLSPOSIX + '" callgrind --arm mi --scenario grow64 --scale 0.125 --cache no --profile "' + fwd(prof_mi) + '" --raw "' + fwd(raw_mi) + '"'], cwd=scratch, env=base_env, text=True, capture_output=True)
assert r.returncode == 0, (r.returncode, r.stderr[-1500:])
mi_rec = json.loads(r.stdout)
mi_labels = [row["label"] for row in mi_rec["rows"]]
assert mi_labels == ["run_alloc", "run_free", "a_alloc", "a_dealloc", "mi_free", "mi_malloc_aligned"], mi_labels
assert all(row["presence"] == "exact" and row["inclusive_ir"] > 0 and row["calls"] > 0 for row in mi_rec["rows"])
assert abs(mi_rec["ir_per_op"] - mi_rec["total_ir"] / mi_rec["ops"]) < 1e-9
case("synthetic MI sample: raw .out parses into curated rows (run/a_alloc/a_dealloc/mi_free/mi_malloc_aligned) with exact Ir and Ir/op")

# 12. Curated-absent labels and synthetic-only emission: in every sefer record
# of the emulated run the logical source labels flush_run /
# carve_block_with_refill and (matching the fake profile) alloc_small /
# pop_free-free profiles produce "absent from profile" rows with NULL costs and
# a reason; the sefer fake profile DOES emit synthetic-only alloc_small/pop_free
# names, so those appear as exact rows in the run records — proving the dynamic
# absent/exact handling without any real-P609 fabrication.
sefer_recs = [json.loads(x) for x in open(os.path.join(cg_out, "callgrind.jsonl"), encoding="utf-8") if '"sefer"' in x or '"sefer-fd"' in x]
sefer_recs = [x for x in sefer_recs if x["arm"] in ("sefer", "sefer-fd")]
assert sefer_recs
by_label = {row["label"]: row for row in sefer_recs[0]["rows"]}
for lab in ("flush_run", "carve_block_with_refill"):
    row = by_label[lab]
    assert row["presence"] == "absent from profile" and row["symbol"] is None \
        and row["self_ir"] is None and row["inclusive_ir"] is None and row["calls"] is None and row["reason"], row
for lab in ("alloc_small", "pop_free"):
    row = by_label[lab]
    assert row["presence"] == "exact" and row["symbol"].startswith("p597-emul-synthetic-only::"), row
case("curated inventory: flush_run/carve_block_with_refill are absent-from-profile rows with nulls+reason; synthetic-only alloc_small/pop_free emissions are recorded exact (no real-P609 fabrication)")

# 12a. sefer-fd (FD-B) inventory: the fake FD profile matches the REAL
# cg-grow64-sefer-fd-s0.125-cacheno.out name set, so the three magazine anchors
# MUST come out as "absent from profile" rows with the dedicated FD-B
# no-magazine reason (absence is not a failure for this arm), pop_free keeps
# its shared absent reason, and alloc_small is recorded exact against the real
# AllocCore::alloc_small_via_discovery emission.
fd_recs = [x for x in sefer_recs if x["arm"] == "sefer-fd"]
assert fd_recs
fd_by_label = {row["label"]: row for row in fd_recs[0]["rows"]}
for lab in ("flush_class_internal", "try_carve_batch", "refill_magazine_miss"):
    row = fd_by_label[lab]
    assert row["presence"] == "absent from profile" and "magazine" in row["reason"] \
        and row["symbol"] is None and row["self_ir"] is None and row["inclusive_ir"] is None \
        and row["calls"] is None, row
row = fd_by_label["alloc_small"]
assert row["presence"] == "exact" and row["symbol"].endswith("alloc_small_via_discovery"), row
row = fd_by_label["pop_free"]
assert row["presence"] == "absent from profile" and row["reason"], row
case("sefer-fd inventory: FD-B magazine anchors absent-from-profile with the no-magazine reason; alloc_small recorded exact as alloc_small_via_discovery")

# 12a-bis. Real cache-sim omitted-trailing-zero columns: the pre-fix strict
# parser rejected real --cache-sim=yes profiles (run 49925549959,
# .rush/p628data/cg-wild-sefer-s0.125-cacheyes.out) with "cost line column
# count does not match events: 0 9 3 2 1 3 0 1". The fixture (verbatim head of
# the real profile) is copied into the scratch docs tree by the emul, so
# counterfactually parse it here; then a CLI negative with an extra-column cost
# line (strictness retained) and a CLI positive on the emulated REAL-SHAPE
# cache-sim profile (generator now emits the omitted-trailing-zero shape).
sys.path.insert(0, os.path.join(repo, "docs", "perf", "p597"))
import p597_slot_tools as slot_tools  # noqa: E402
FIXTURE_CS = os.path.join(scratch, "docs", "perf", "p597", "p597_cachesim_fixture.out")
cs_summary, cs_self, cs_call, cs_calls = slot_tools.parse_callgrind(
    open(FIXTURE_CS, encoding="utf-8", errors="replace").read(), check_summary=False)
# The head fragment's body is a strict subset of the real run's whole-run
# costs (the full file's body/totals is 35158588), so it can never equal the
# whole-run summary 35158590.
assert cs_summary == 35158590 and 0 < sum(cs_self.values()) < cs_summary, (cs_summary, sum(cs_self.values()))
assert any(l[:1].isdigit() and 1 < len(l.split()) < 10
           for l in open(FIXTURE_CS, encoding="utf-8", errors="replace")), \
    "fixture lacks the pre-fix short cost-line shape"
case("real cache-sim fragment: omitted trailing zero columns parse (pre-fix: cost line column count does not match events)")

negprof = os.path.join(negdir, "cg-extracol.out")
with open(negprof, "w", encoding="utf-8", newline="\n") as f:
    f.write("# callgrind format\nevents: Ir Dr Dw I1mr D1mr D1mw ILmr DLmr DLmw\n"
            "summary: 1 1 1 1 1 1 1 1 1\nfn=f\n0 1 1 1 1 1 1 1 1 1 1\n")
r = subprocess.run([bash, "-c", 'export PATH="' + to_posix(bin_dir) + ':$PATH"; "python" -B -I "' + TOOLSPOSIX + '" callgrind --arm sefer --scenario grow64 --scale 0.125 --cache no --profile "' + fwd(negprof) + '" --raw "' + fwd(raw_ok) + '"'], cwd=scratch, env=base_env, text=True, capture_output=True)
if r.returncode == 0:
    raise AssertionError("callgrind helper accepted a cost line with more columns than declared events")
assert "cost line column count does not match events" in r.stderr, r.stderr[-1500:]
case("cost line with MORE columns than declared events rejected by helper CLI (strictness retained)")

prof_wild = os.path.join(negdir, "cg-wild-sefer-s0.125-cacheyes.out")
with gzip.open(os.path.join(cg_out, "cg-wild-sefer-s0.125-cacheyes.out.gz"), "rb") as src, open(prof_wild, "wb") as dst:
    shutil.copyfileobj(src, dst)
raw_wild = os.path.join(cg_out, "raw-wild-sefer-s0.125-cacheyes.json")
r = subprocess.run([bash, "-c", 'export PATH="' + to_posix(bin_dir) + ':$PATH"; "python" -B -I "' + TOOLSPOSIX + '" callgrind --arm sefer --scenario wild --scale 0.125 --cache yes --profile "' + fwd(prof_wild) + '" --raw "' + fwd(raw_wild) + '"'], cwd=scratch, env=base_env, text=True, capture_output=True)
assert r.returncode == 0, (r.returncode, r.stderr[-1500:])
wild_rec = json.loads(r.stdout)
assert wild_rec["total_ir"] > 0 and abs(wild_rec["ir_per_op"] - wild_rec["total_ir"] / wild_rec["ops"]) < 1e-9
case("emulated cache-sim profile with the real omitted-trailing-zero shape parses end-to-end via the helper CLI (arm sefer, wild, 0.125, cache yes)")

# 12b. REAL ARCHIVED PROFILE cross-check (read-only, unit level): parse the real
# raw Callgrind profile archived from P590 (p590-49584144241.tar.gz, member
# cg-grow64-sefer.out) with the same parse_callgrind the helper uses. Only the
# real name set / summary consistency are checked here; no Ir figure is
# fabricated into any emulated record. Evidence: the real profile emits
# flush_class_internal / try_carve_batch / refill_magazine_miss and does NOT
# contain alloc_small / pop_free / flush_run / carve_block_with_refill.
sys.path.insert(0, os.path.join(repo, "docs", "perf", "p597"))
import tarfile
import p597_slot_tools as slot_tools
P609_TAR = os.path.join(repo, "docs", "perf", "p590_callgrind", "results", "p590-49584144241.tar.gz")
with tarfile.open(P609_TAR, "r:gz") as tf:
    real_raw = tf.extractfile("cg-grow64-sefer.out").read().decode("utf-8", "replace")
summary, self_ir, call_ir, calls_in = slot_tools.parse_callgrind(real_raw)
assert summary > 0 and sum(self_ir.values()) == summary
real_names = set(self_ir) | set(call_ir)
for present in ("flush_class_internal", "try_carve_batch", "refill_magazine_miss", "a_alloc", "a_dealloc"):
    assert any(present in n for n in real_names), present
for absent in ("alloc_small", "pop_free", "flush_run", "carve_block_with_refill"):
    assert not any(absent in n for n in real_names), absent
case("real archived P590 raw profile: parse_callgrind validates it; anchors present, alloc_small/pop_free/flush_run/carve_block_with_refill genuinely absent from the real name set")

# 13. wrong checksum across the Callgrind arm group.
bad_cg = [dict(x) for x in cg_rows]; bad_cg[1]["checksum"] = 999999
badcgf = os.path.join(negdir, "bad-cg.jsonl")
open(badcgf, "w", encoding="utf-8").write("\n".join(json.dumps(x, separators=(",", ":")) for x in bad_cg) + "\n")
expect_invalid("wrong Callgrind arm-group checksum rejected by reducer", lambda: digest.reduce_call(load_jsonl(badcgf), prov))

# 14. malformed/reordered workflow step sequence must be rejected: the YAML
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
