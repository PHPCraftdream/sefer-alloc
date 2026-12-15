#!/usr/bin/env python3
"""Cargo-free emulation of the P429 slot's shell steps with a FAKE judge.

Adapted from the P427 shell emulation (.rush/stdin/p2391-p427-shell-emul.py
in the j13b-budget-20261106 worktree; nothing is written under .rush here).

Extracts the `run: |` block of each named step from docs/perf/p429/p429_slot.yml
and runs it under bash with OUT/SCENARIO pointing at a scratch directory holding
fake vj-clean / vj-diag executables. ALL records, activation objects, and
windows here are SYNTHETIC fixtures built to the judge contract emitted by
examples/g1_wild_judge/p429_diag.rs - they are NOT measurement results.
The emulation still exercises only the shell steps with fake judges: it
NEVER runs an allocator binary or a slot dispatch.

The fake judge prints realistic `RESULT ...` lines BEFORE its one JSON
line. The diag fixtures carry the coordinated p429_activation /
p429_windows objects (synthetic), so the emul exercises the VALID path:
activation accepted, windows validated, `usable_for_decision: true`, and
preregistered verdicts COMPUTED from the synthetic clean series.

Slot-text assertions (no binary): BOTH series loops clear WJ_SPLIT and
WJ_PROF at each judge invocation (`env -u WJ_SPLIT -u WJ_PROF
WJ_P429_LABEL=...`; the fake judge fails closed if either leaks through),
artifact name is scenario-parameterised and expands to DISTINCT names,
output directory is scenario-parameterised and expands to DISTINCT paths,
and the fixtures emit the coordinated independent p381 delta counter with
shape-valid values (integer for sefer arms, null for mi/sys). The emulator
requires the exact coordinated contract and fails if the reducer does not
know that field. Negative examples below assert the PRECISE fail-closed
reasons.

usage: p429_shell_emul.py <repo_root> <scratch_dir> <bash>
"""
from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys

repo, scratch, bash = sys.argv[1:4]
repo = os.path.abspath(repo)
scratch = os.path.abspath(scratch)
os.makedirs(scratch, exist_ok=True)
slot = os.path.join(repo, "docs", "perf", "p429", "p429_slot.yml")
lines = open(slot, encoding="utf-8").read().split("\n")

STEPS = [
    "Emit rotation journals (rep + full order, validated by reducer)",
    "Label env guard (absent != present-empty)",
    "Clean series (20 rotated reps of 6 labels)",
    "Diagnostic series (5 rotated repeats of the 6 labels)",
    "Collect (strict loader, inject rep/slot_arm)",
    "Activation precheck (p429_activation/p429_windows, fail closed)",
    "Reduce (strict loader, preregistered criteria)",
]
SCENARIOS = ("large_dense", "large")
LABELS = ("sefer", "sefer_off_control", "sefer_prefault",
          "sefer_prefer_prefix", "mi", "sys")
BASE_ARM = {"sefer": "sefer", "sefer_off_control": "sefer",
            "sefer_prefault": "sefer_prefault",
            "sefer_prefer_prefix": "sefer_prefer_prefix",
            "mi": "mi", "sys": "sys"}
EXPECTED_REQUEST = {"sefer": (False, False),
                    "sefer_off_control": (False, False),
                    "sefer_prefault": (True, False),
                    "sefer_prefer_prefix": (False, True)}

# Import the tools up front: the fixtures below are written to disk BEFORE
# the slot steps run, and the exact coordinated reducer contract is checked
# now.
HERE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE_DIR), "p426"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE_DIR), "p427"))
sys.path.insert(0, HERE_DIR)
from p426_slot_tools import Fail  # noqa: E402  (shared strict loader)
import p429_slot_tools as t  # noqa: E402

# Coordinated activation counter (reducer/schema owned by the OTHER task):
# integer for the sefer arms, JSON null for mi/sys. These fixtures ALWAYS
# emit it with shape-valid values, and the emulator FAILS if this checkout's
# reducer contract does not know the field (no compatibility rewriting).
NEW_KEY = "independent_p381_large_cache_hits_delta"
if NEW_KEY not in t.ACT_ROOT_KEYS:
    sys.exit(f"FAIL reducer contract does not know {NEW_KEY}: "
             "exact coordinated contract required")


def block(prefix):
    for i, l in enumerate(lines):
        if l.strip().startswith("- name: " + prefix):
            j = i + 1
            while lines[j].strip() != "run: |":
                j += 1
            ind = len(lines[j + 1]) - len(lines[j + 1].lstrip())
            body = []
            k = j + 1
            while k < len(lines) and (not lines[k].strip()
                                      or len(lines[k])
                                      - len(lines[k].lstrip()) >= ind):
                body.append(lines[k][ind:] if lines[k].strip() else "")
                k += 1
            return "\n".join(body)
    sys.exit("step not found: " + prefix)


# --- SYNTHETIC fixtures (judge contract shape; values NOT from the judge) ---

CLEAN_FACTOR = {"sefer": 1.0, "sefer_off_control": 1.0,
                "sefer_prefault": 0.90, "sefer_prefer_prefix": 0.92,
                "mi": 1.0, "sys": 1.0}


def canned_clean(scenario, label):
    """SYNTHETIC clean record (real P410 root-key shape; fake values)."""
    rep = 1
    return json.dumps({
        "scenario": scenario, "arm": BASE_ARM[label], "seed": 100 + rep,
        "scale": 1, "ops": 1000,
        "ns_per_op": 1000.0 * CLEAN_FACTOR[label] * (1 + 0.001 * rep),
        "peak_rss": 200000000 + rep, "end_rss": 190000000,
        "checksum": f"ck{rep:02d}", "user_ms": 1, "kernel_ms": 1,
        "faults": 10,
    }, separators=(",", ":"))


def canned_diag(scenario, label):
    """SYNTHETIC diag record with the judge's p429 contract objects.

    The judge emits this contract (examples/g1_wild_judge/p429_diag.rs);
    here the prefault/prefix counters and windows are invented values so
    the emulator exercises the VALID path without any allocator binary.
    seed/scale/ops/checksum are canned rep-1 values and are IDENTICAL for
    every label and for both series (clean and diag), so the reducer's
    per-rep workload-identity comparisons hold; the fake does NOT echo the
    requested BASE_SEED + rep (no slot contract requires it).
    """
    rep = 1
    if label in ("mi", "sys"):
        act = {"applicable": False, "requested": None, "publication": None,
               "resolved": None, "config_conflicts_delta": None,
               "counters": None, "supported_kernel": None,
               NEW_KEY: None}
    else:
        pf, px = EXPECTED_REQUEST[label]
        req = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px}
        counters = {"prefault_eligible_calls": 0,
                    "prefault_kernel_accepted": 0,
                    "prefault_refusals": 0,
                    "prefix_hits": 0, "prefix_deviations": 0}
        if pf:
            counters["prefault_eligible_calls"] = 7
            counters["prefault_kernel_accepted"] = 7
        if px:
            counters["prefix_hits"] = 50 if scenario == "large_dense" else 3
            counters["prefix_deviations"] = (
                5 if scenario == "large_dense" else 0)
        act = {"applicable": True, "requested": dict(req),
               "publication": dict(req), "resolved": dict(req),
               "config_conflicts_delta": 0, "counters": counters,
               # prefix ON: fixture ties the independent p381 counter to
               # counters.prefix_hits; non-prefix arms use a plain count.
               NEW_KEY: (counters["prefix_hits"] if px else 11),
               "supported_kernel": True}
    write = ({"ns": 200, "count": 5, "bytes": 5}
             if scenario == "large_dense"
             else {"ns": 0, "count": 0, "bytes": 0})
    # touch_pages stores ONE byte per touched page, so count == bytes (the
    # judge dies if they differ); alloc/free bytes are the SUMMED REQUESTED
    # payload sizes and are equal because every allocation is freed.
    rec = {"scenario": scenario, "arm": BASE_ARM[label], "seed": 100 + rep,
           "scale": 1, "ops": 1000, "ns_per_op": 1000.0 + rep,
           "peak_rss": 200000000 + rep, "checksum": f"ck{rep:02d}",
           "p429_activation": act,
           "p429_windows": {"alloc": {"ns": 1000, "count": 10,
                                      "bytes": 4096},
                            "write": write,
                            "free": {"ns": 300, "count": 10,
                                     "bytes": 4096}}}
    return json.dumps(rec, separators=(",", ":"))


# Fake judge: RESULT lines BEFORE the single JSON line (real P410 style).
# The canned JSON carries NEITHER root `rep` NOR `slot_arm` (the REAL G1
# judge stdout at enabled.rs :980 emits neither); the slot injects both
# as NEW keys at collect time. $1 = scenario, $2 = base arm.
judge_sh = """#!/usr/bin/env bash
# Mirrors the Rust judge's fail-closed gate: WJ_SPLIT / WJ_PROF must be
# ABSENT from the judge environment (the slot clears both at each
# invocation with `env -u WJ_SPLIT -u WJ_PROF WJ_P429_LABEL=...`).
if [ -n "${WJ_SPLIT+x}" ] || [ -n "${WJ_PROF+x}" ]; then
  echo "judge reject: WJ_SPLIT/WJ_PROF set in the judge environment" >&2
  exit 2
fi
kind="$(basename "$0" | sed 's/^vj-//')"
echo "RESULT run_seg_reserved_delta=0"
echo "RESULT run_seg_released_delta=0"
echo "RESULT sefer_large_cache_used_delta=null"
echo "RESULT p381_large_cache_hits_delta=0"
echo "RESULT small_payload_decommit_wrapper_attempts_delta=0"
echo "RESULT thp_advised_bytes_delta=0"
echo "RESULT elapsed_ns=191828549"
echo "RESULT pool_req=1024"
echo "RESULT pool_res=0"
echo "RESULT p222_reuse_delta=0"
echo "RESULT p222_pool_req=4"
echo "RESULT p222_pool_res=0"
echo "RESULT p222_adaptive_ceiling_req=32"
echo "RESULT p222_adaptive_ceiling_resolved=0"
echo "RESULT p222_pool_after_partial_shrink=0"
echo "RESULT p222_post_shrink_rss_kib=0"
echo "RESULT seg_reserved=0"
echo "RESULT seg_released=0"
echo "RESULT p222_seg_reserved_delta=0"
echo "RESULT p222_seg_released_delta=0"
echo "RESULT user_ms=130"
echo "RESULT kernel_ms=60"
echo "RESULT faults=6949"
if [ "$kind" = clean ]; then
  cat "$(dirname "$0")/clean_${1}_${2}_1.json"
else
  cat "$(dirname "$0")/diag_${1}_${2}_1.json"
fi
"""
for scenario in SCENARIOS:
    for label in LABELS:
        open(os.path.join(scratch, f"clean_{scenario}_{label}_1.json"),
             "w", newline="\n").write(canned_clean(scenario, label) + "\n")
        open(os.path.join(scratch, f"diag_{scenario}_{label}_1.json"),
             "w", newline="\n").write(canned_diag(scenario, label) + "\n")
p = os.path.join(scratch, "vj-clean")
open(p, "w", newline="\n").write(judge_sh)
p2 = os.path.join(scratch, "vj-diag")
open(p2, "w", newline="\n").write(judge_sh)
for q in (p, p2):
    os.chmod(q, os.stat(q).st_mode | stat.S_IEXEC)

# python3 shim so the slot's python3 heredoc runs under the host python.
real_py = sys.executable.replace("\\", "/")
open(os.path.join(scratch, "python3"), "w", newline="\n").write(
    f'#!/usr/bin/env bash\nexec "{real_py}" "$@"\n')
os.chmod(os.path.join(scratch, "python3"),
         os.stat(os.path.join(scratch, "python3")).st_mode | stat.S_IEXEC)

env = dict(os.environ, OUT=scratch.replace("\\", "/"), BASE_SEED="1",
           # Present in the PARENT environment on purpose: the series steps
           # must clear both at the invocation site, so the fake judge's
           # fail-closed gate above is exercised for real.
           WJ_SPLIT="1", WJ_PROF="1")
# Windows-style PATH (semicolon-joined) is intentional: MSYS bash converts
# it on startup; a colon-joined POSIX PATH would break `bash` resolution.
env["PATH"] = scratch.replace("\\", "/") + ";" + env.get("PATH", "")
failures = []

# Python's os.chmod cannot set the exec bit for MSYS bash on Windows;
# chmod the shims from bash itself so PATH lookup / direct exec works.
subprocess.run([bash, "-c",
                f"chmod +x '{scratch.replace(chr(92), '/')}'/vj-clean "
                f"'{scratch.replace(chr(92), '/')}'/vj-diag "
                f"'{scratch.replace(chr(92), '/')}'/python3"],
               capture_output=True, text=True)


def run_step(name, envx):
    sh = os.path.join(scratch, "step.sh")
    open(sh, "w", newline="\n").write(block(name) + "\n")
    return subprocess.run([bash, sh.replace("\\", "/")], env=envx, cwd=repo,
                          capture_output=True, text=True)


# Order-journal step (python3 heredoc) - run once; content is per-rep
# complete invocation order, validated again by the reducer.
r = run_step(STEPS[0], env)
print(f"journal step rc={r.returncode}")
if r.returncode != 0:
    failures.append((STEPS[0], r.returncode, r.stdout[-400:],
                     r.stderr[-600:]))

# Guard step: absent vs present-empty.
r = run_step(STEPS[1], env)
print(f"guard step rc={r.returncode} (expect 0)")
if r.returncode != 0:
    failures.append((STEPS[1], r.returncode, r.stdout[-400:],
                     r.stderr[-600:]))

# env -u absent case must be DISTINCT (observable), not silently accepted.
probe = ("env -u WJ_P429_LABEL bash -c "
         "'[ -z \"${WJ_P429_LABEL+x}\" ]' && echo ABSENT")
r = subprocess.run([bash, "-c", probe], env=env, capture_output=True,
                   text=True)
print(f"env -u probe rc={r.returncode} out={r.stdout.strip()!r} "
      "(expect ABSENT)")

# present-empty must be REJECTED with the precise reason.
probe = ('WJ_P429_LABEL="" bash -c '
         '\'if [ -z "$WJ_P429_LABEL" ]; then echo "present-empty '
         'WJ_P429_LABEL is distinct from absent and is REJECTED" >&2; '
         'exit 9; fi\'')
r = subprocess.run([bash, "-c", probe], capture_output=True, text=True)
print(f"present-empty probe rc={r.returncode} "
      f"err={r.stderr.strip()!r} (expect 9 / REJECTED)")
if r.returncode != 9 or "REJECTED" not in r.stderr:
    failures.append(("present-empty", r.returncode, r.stdout, r.stderr))

# --- Slot-text contract assertions (static, no binary involved) ------------

CLEAR_PREFIX = 'env -u WJ_SPLIT -u WJ_PROF WJ_P429_LABEL="$lab"'


def series_invocations(name):
    """[(preceding line, invocation line)] for the judge calls in a step."""
    body = block(name).split("\n")
    found = []
    for i, line in enumerate(body):
        s = line.strip()
        if "$OUT/vj-clean" in s or "$OUT/vj-diag" in s:
            found.append(((body[i - 1].strip() if i else ""), s))
    return found


for name in (STEPS[2], STEPS[3]):
    inv = series_invocations(name)
    body = block(name)
    if not inv:
        failures.append((name, "no judge invocation", "", CLEAR_PREFIX))
        print(f"FAIL [{name}] no judge invocation found")
        continue
    bad = [prev for prev, _ in inv if prev != CLEAR_PREFIX + " \\"]
    label_lines = [l.strip() for l in body.split("\n")
                   if "WJ_P429_LABEL=" in l]
    if bad or len(label_lines) != len(inv) or not all(
            l == CLEAR_PREFIX + " \\" for l in label_lines):
        failures.append((name, "strict-mode not cleared", bad, CLEAR_PREFIX))
        print(f"FAIL [{name}] series invocation does not clear WJ_SPLIT/"
              f"WJ_PROF explicitly: {bad or label_lines}")
    else:
        print(f"OK   [{name}] every judge invocation site ({len(inv)}) "
              "clears WJ_SPLIT and WJ_PROF (env -u WJ_SPLIT -u WJ_PROF "
              "WJ_P429_LABEL=...)")

# Negative control: WITHOUT the clearing prefix the fake judge's fail-closed
# gate must reject the call (the assertion above is load-bearing, not
# cosmetic). The emulator env deliberately carries WJ_SPLIT/WJ_PROF.
probe = 'WJ_P429_LABEL=sefer "$OUT/vj-clean" large_dense sefer 101 1'
r = subprocess.run([bash, "-c", probe], env=env, capture_output=True,
                   text=True)
print(f"uncleared-env judge probe rc={r.returncode} "
      f"err={r.stderr.strip()!r} (expect 2 / reject)")
if r.returncode != 2 or "WJ_SPLIT/WJ_PROF" not in r.stderr:
    failures.append(("uncleared env", r.returncode, r.stdout, r.stderr))


def artifact_name_template():
    for i, line in enumerate(lines):
        if "actions/upload-artifact@" in line:
            for j in range(i + 1, len(lines)):
                s = lines[j].strip()
                if s.startswith("name:"):
                    return s.split(":", 1)[1].strip()
                if not s or s.startswith("- "):
                    break
    return None


tmpl = artifact_name_template()
slot_text = "\n".join(lines)
expanded = {} if tmpl is None else {
    sc: tmpl.replace("${{ matrix.scenario }}", sc) for sc in SCENARIOS}
out_template = next((l.split(":", 1)[1].strip()
                     for l in lines if re.match(r"^\s*OUT:", l)), None)
expanded_out = {} if out_template is None else {
    sc: out_template.replace("${{ matrix.scenario }}", sc)
    for sc in SCENARIOS}
matrix_line = next((l.strip() for l in lines
                    if re.match(r"^scenario:\s*\[", l.strip())), "")
problems = []
if tmpl is None:
    problems.append("no upload-artifact name")
elif "${{ matrix.scenario }}" not in tmpl:
    problems.append(f"artifact name {tmpl!r} is not scenario-parameterised")
elif len(set(expanded.values())) != len(SCENARIOS):
    problems.append(f"expanded names collide: {expanded}")
if out_template is None:
    problems.append("no OUT directory")
elif "${{ matrix.scenario }}" not in out_template:
    problems.append(f"OUT directory {out_template!r} is not scenario-parameterised")
elif len(set(expanded_out.values())) != len(SCENARIOS):
    problems.append(f"expanded OUT directories collide: {expanded_out}")
if "p429-out" in slot_text or "p429-out" in str(tmpl):
    problems.append("constant artifact name p429-out still present")
if set(SCENARIOS) != set(re.findall(r"[a-z_]+",
                                    matrix_line.split("[", 1)[-1])):
    problems.append(f"matrix scenarios {matrix_line!r} != {SCENARIOS}")
if problems:
    failures.append(("artifact name", problems, "", ""))
    print(f"FAIL artifact name: {problems}")
else:
    print(f"OK   artifact name {tmpl!r} -> " +
          ", ".join(f"{sc}={nm}" for sc, nm in expanded.items()) +
          " (distinct); OUT " +
          ", ".join(f"{sc}={path}" for sc, path in expanded_out.items()) +
          " (distinct)")

# Coordinated activation counter: the fixtures MUST emit shape-valid values
# (integer for the sefer arms, JSON null for mi/sys), with the prefix ON arm
# tying it to counters.prefix_hits.
for scenario in SCENARIOS:
    shape = []
    for label in LABELS:
        act = json.loads(canned_diag(scenario, label))["p429_activation"]
        val = act.get(NEW_KEY, "<absent>")
        if label in ("mi", "sys"):
            ok = val is None
        else:
            ok = isinstance(val, int) and not isinstance(val, bool) and val >= 0
            if label == "sefer_prefer_prefix":
                ok = (ok and val == act["counters"]["prefix_hits"]
                      and val > 0)
        if not ok:
            failures.append((scenario, label, val, "shape-valid " + NEW_KEY))
            print(f"FAIL [{scenario}] fixture {label}: {NEW_KEY}={val!r} "
                  "is not shape-valid")
        shape.append(ok)
    if all(shape):
        px = json.loads(
            canned_diag(scenario, "sefer_prefer_prefix"))["p429_activation"]
        print(f"OK   [{scenario}] fixtures emit {NEW_KEY}: sefer arms int, "
              f"prefix arm == prefix_hits ({px[NEW_KEY]}), mi/sys null")
print(f"OK   reducer contract knows {NEW_KEY} (fixtures written as-is)")

# Series + collect + activation precheck + reduce, per scenario.
for scenario in SCENARIOS:
    envx = dict(env, SCENARIO=scenario)
    for name in STEPS[2:4] + STEPS[4:7]:
        r = run_step(name, envx)
        ok = r.returncode == 0
        print(("OK   " if ok else "FAIL ") + f"[{scenario}] " + name +
              f" rc={r.returncode}")
        if not ok:
            failures.append((scenario + ":" + name, r.returncode,
                             r.stdout[-700:], r.stderr[-900:]))

# Assert the VALID path actually computed verdicts (tools imported at the
# top of the file).


def expect(what, fn, needle):
    try:
        fn()
    except Fail as e:
        if needle in str(e):
            print(f"OK   negative: {what}: rejected with: {e}")
            return
        failures.append((what, "wrong reason", str(e), needle))
        print(f"FAIL negative: {what}: wrong reason: {e} "
              f"(want: {needle})")
        return
    failures.append((what, "no failure", "", needle))
    print(f"FAIL negative: {what}: did NOT fail")


for scenario in SCENARIOS:
    summary = t.reduce_clean(scratch, scenario)
    if summary.get("usable_for_decision") is not True:
        failures.append((scenario, "usable", summary.get("usable_for_decision")))
        print(f"FAIL [{scenario}] usable_for_decision is not True")
        continue
    for lab in ("sefer_prefault", "sefer_prefer_prefix"):
        v = summary["families"][lab]["verdict_5pct"]
        if v != "win_5pct":
            failures.append((scenario, lab, v))
            print(f"FAIL [{scenario}] {lab} verdict {v!r} != 'win_5pct' "
                  "(valid synthetic input must compute a verdict)")
        else:
            print(f"OK   [{scenario}] valid path: {lab} verdict computed "
                  f"({v}) from synthetic clean series")
    if summary["activation"]["sefer_prefault"]["prefault"] != "on_ok":
        failures.append((scenario, "activation", "not on_ok"))
        print(f"FAIL [{scenario}] prefault activation not on_ok")
    else:
        print(f"OK   [{scenario}] activation accepted (prefault on_ok, "
              "windows validated)")
    if scenario == "large":
        w = t.windows_check(
            t.load_diag_record(scratch, scenario, "sefer", 1), scenario,
            "emul-large")
        if w["write"] != {"ns": 0, "count": 0, "bytes": 0}:
            failures.append((scenario, "write", w["write"]))
            print(f"FAIL [{scenario}] write phase not exactly zero: "
                  f"{w['write']}")
        else:
            print("OK   [large] write phase exactly zero")
    else:
        # The emulator fixture must be ACCEPTED under the emitted schema:
        # touch_pages writes one byte per page, so write.count == write.bytes.
        w = t.windows_check(
            t.load_diag_record(scratch, scenario, "sefer", 1), scenario,
            "emul-dense")
        if (w["write"]["count"] != 5
                or w["write"]["bytes"] != w["write"]["count"]):
            failures.append((scenario, "write", w["write"]))
            print(f"FAIL [{scenario}] fixture write.count != write.bytes: "
                  f"{w['write']}")
        else:
            print(f"OK   [{scenario}] fixture accepted: write.count == "
                  f"write.bytes == {w['write']['count']}; alloc.bytes == "
                  f"free.bytes == {w['alloc']['bytes']}")

# Strict-loader / contract negative examples.
dup = '{"scenario":"large_dense","scenario":"large_dense"}'
expect("duplicate JSON key", lambda: t.strict_json_loads(dup, "dup"),
       "duplicate JSON key")
expect("absent env label", lambda: t.check_env_label(None, "absent"),
       "ABSENT")
expect("present-empty env label", lambda: t.check_env_label("", "empty"),
       "present but EMPTY")
rec = {"arm": "sefer", "rep": 7}
expect("rep key collision", lambda: t.inject_slot_keys(rec, "sefer", 7, "c"),
       "rep")
rec2c = {"arm": "sefer", "slot_arm": "x"}
expect("slot_arm key collision",
       lambda: t.inject_slot_keys(rec2c, "sefer", 7, "c"), "slot_arm")

diag = json.loads(canned_diag("large_dense", "sefer_prefault"))
diag["slot_arm"] = "sefer_prefault"
expect("missing activation",
       lambda: t.activation_check({k: v for k, v in diag.items()
                                   if k != "p429_activation"},
                                  "sefer_prefault", "large_dense", "n1"),
       "missing activation")
bad = json.loads(json.dumps(diag))
bad["p429_activation"]["counters"]["prefault_refusals"] = 1
expect("prefault refusals>0 supported",
       lambda: t.activation_check(bad, "sefer_prefault", "large_dense", "n2"),
       "refusal")
bad2 = json.loads(json.dumps(diag))
bad2["p429_activation"]["resolved"]["prefault_fresh_large"] = False
expect("requested/resolved mismatch",
       lambda: t.activation_check(bad2, "sefer_prefault", "large_dense", "n3"),
       "resolved")
bad3 = json.loads(json.dumps(diag))
bad3["p429_activation"]["config_conflicts_delta"] = 2
expect("config conflict delta>0",
       lambda: t.activation_check(bad3, "sefer_prefault", "large_dense", "n4"),
       "config_conflicts_delta")
bad4 = json.loads(json.dumps(diag))
bad4["p429_activation"]["supported_kernel"] = False
act = t.activation_check(bad4, "sefer_prefault", "large_dense", "n5")
if act["prefault"] != "unknown_unsupported_kernel":
    failures.append(("unsupported kernel", act["prefault"], "",
                     "unknown_unsupported_kernel"))
    print(f"FAIL unsupported kernel: {act['prefault']!r} "
          "(want 'unknown_unsupported_kernel')")
else:
    print("OK   unsupported kernel classified prefault family UNKNOWN "
          "(never a false win)")
bad5 = json.loads(json.dumps(diag))
bad5.pop("p429_windows")
expect("missing windows",
       lambda: t.windows_check(bad5, "large_dense", "n6"), "missing windows")
large = json.loads(canned_diag("large", "sefer"))
large["p429_windows"]["write"] = {"ns": 1, "count": 0, "bytes": 0}
expect("large write nonzero",
       lambda: t.windows_check(large, "large", "n7"), "write")
mi = json.loads(canned_diag("large_dense", "mi"))
mi["p429_activation"]["config_conflicts_delta"] = 0
expect("mi N/A zero",
       lambda: t.activation_check(mi, "mi", "large_dense", "n8"), "JSON null")
dense = json.loads(canned_diag("large_dense", "sefer"))
dense["p429_windows"]["write"] = {"ns": 200, "count": 5, "bytes": 2048}
expect("dense write.bytes != write.count",
       lambda: t.windows_check(dense, "large_dense", "n9"), "write.bytes")
ids = {"sefer": t.record_identity(
    json.loads(canned_clean("large_dense", "sefer")), "id-sefer")}
ids["mi"] = dict(ids["sefer"], seed=999)
expect("workload identity seed mismatch across labels",
       lambda: t.compare_identity(ids, "emul-identity"),
       "workload identity mismatch")
ids_ck = {"sefer": t.record_identity(
    json.loads(canned_diag("large_dense", "sefer")), "id-sefer")}
ids_ck["mi"] = dict(ids_ck["sefer"], checksum="ckZZ")
expect("workload identity checksum mismatch across labels",
       lambda: t.compare_identity(ids_ck, "emul-identity-ck"),
       "workload identity mismatch")

# Reducer selftest (synthetic contract fixtures) as a final integration gate.
rc = t.run_selftest(None)
if rc != 0:
    failures.append(("selftest", rc, "", ""))

if failures:
    print(f"\n{len(failures)} preflight failure(s)")
    raise SystemExit(1)
print("\nall P429 preflight steps OK (fake judge records are SYNTHETIC)")
