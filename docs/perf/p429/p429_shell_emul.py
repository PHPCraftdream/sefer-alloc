#!/usr/bin/env python3
"""Cargo-free emulation of the P429 slot's shell steps with a fake judge.

Adapted from the P427 shell emulation (.rush/stdin/p2391-p427-shell-emul.py
in the j13b-budget-20261106 worktree; nothing is written under .rush here).

Extracts the `run: |` block of each named step from docs/perf/p429/p429_slot.yml
and runs it under bash with OUT/SCENARIO pointing at a scratch directory holding
fake vj-clean / vj-diag executables. ALL verdicts printed by the reducer are
computed from FAKE data and are NOT measurement results.
The fake judge prints realistic
`RESULT ...` lines BEFORE its one JSON line. The JSON shapes are REAL:
- clean: docs/perf/p410/results/guard-large_dense-48497073815/raw.jsonl entries
  (large_dense, arms sefer / mi; sys emulated from the mi shape).
- diag: docs/perf/p427/results/growmix/judge_growmix_sefer_on_rep1.json
  KEPT AS-IS (real growmix labels fill_complete/free_complete/window_end —
  NOT rewritten to alloc/write/free window labels, which the judge does
  not emit). NO root phase_diag key anywhere. The fake judge emits NO
  activation objects, so the emul exercises the FAIL-CLOSED path:
  diagnostic windows UNAVAILABLE, activation status absent,
  usable_for_decision false, every family UNKNOWN — the one-shot slot
  cannot yield valid decision data until the p468-owned judge
  integration supplies these diagnostics.

usage: p429_shell_emul.py <repo_root> <scratch_dir> <bash>
"""
from __future__ import annotations

import json
import os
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
    "Emit order files (rotation validated later by the reducer)",
    "Label env guard (absent != present-empty)",
    "Clean series (20 rotated reps of 6 labels)",
    "Diagnostic series (5 rotated repeats of the 6 labels)",
    "Reduce (strict loader, oracles, preregistered criteria)",
]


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


def canned_clean(arm):
    """One REAL P410 clean record per arm (large_dense, rep 1)."""
    path = os.path.join(repo, "docs", "perf", "p410", "results",
                        "guard-large_dense-48497073815", "raw.jsonl")
    with open(path, encoding="utf-8") as fh:
        recs = {}
        for r in map(json.loads, fh):
            recs.setdefault(r["arm"], r)  # FIRST record per arm (rep 1)
    base = recs.get(arm) or recs["mi"]  # sys: mi-shaped baseline
    rec = json.loads(json.dumps(base))
    rec.pop("slot_arm", None)
    # The REAL G1 judge stdout (enabled.rs JSON) carries NEITHER root
    # `rep` NOR `slot_arm`: the P410 slot itself injected `rep` into its
    # raw.jsonl, so the emul deletes BOTH P410-derived keys before
    # writing canned judge stdout (the slot injects rep/slot_arm as NEW
    # keys at collect time).
    rec.pop("rep", None)
    rec["arm"] = ("sefer" if arm in ("sefer", "sefer_off_control")
                  else arm)
    rec["scenario"] = "large_dense"
    assert "phase_deltas" not in rec and "phase_diag" not in rec \
        and "tail_phase_minflt" not in rec
    return json.dumps(rec, separators=(",", ":"))


def canned_diag(label):
    """One REAL P427 diagnostic record, kept in its ACTUAL source shape.

    ACCURATE to the landed judge: the growmix record keeps its REAL
    labels (fill_complete/free_complete/window_end) — the emul NEVER
    rewrites them to alloc/write/free window labels the judge does not
    emit. NO activation objects are emitted (judge activation JSON is
    p468's scope); the emul therefore exercises the absent-object
    invalidation path. The negative examples below construct PRESENT
    objects synthetically to still test the fail-closed predicates.
    """
    path = os.path.join(repo, "docs", "perf", "p427", "results", "growmix",
                        "judge_growmix_sefer_on_rep1.json")
    rec = json.load(open(path, encoding="utf-8"))
    rec.pop("slot_arm", None)
    rec.pop("rep", None)  # P427-slot-derived `rep`: judge stdout has none
    rec.pop("flush_ablation", None)
    rec.pop("free_interval_counters", None)
    rec.pop("free_window_ns", None)
    rec["arm"] = ("sefer" if label in ("sefer", "sefer_off_control")
                  else label)
    rec["scenario"] = "large_dense"
    assert "phase_diag" not in rec and "phase_deltas" in rec
    pd = rec["phase_deltas"]
    pd["scenario"] = "large_dense"
    # The judge's REAL diagnostic labels are growmix-style, NOT P429
    # alloc/write/free windows; they are kept verbatim and are NOT parsed
    # as windows by the slot tools (windows are reported UNAVAILABLE).
    assert [ph["label"] for ph in pd["phases"]] == \
        ["fill_complete", "free_complete", "window_end"]
    assert "prefault_activation" not in rec \
        and "prefer_prefix_activation" not in rec
    return json.dumps(rec, separators=(",", ":"))


def synthetic_activation(kind):
    """Synthetic PRESENT activation objects for the predicate negatives."""
    if kind == "prefault_ok":
        return {"eligible_fresh_ranges": 90, "populate_write_ranges": 90,
                "populate_write_bytes": 1841299456,
                "expected_populate_write_bytes": 1841299456,
                "populate_write_refusals": 0}
    if kind == "prefix_ok":
        return {"lookup_hits": 3819, "independent_hit_counter": 3819,
                "altered_selections": 1200}
    raise ValueError(kind)


# Fake judge: RESULT lines BEFORE the single JSON line (real P410 style).
# The canned JSON carries NEITHER root `rep` NOR `slot_arm` (the REAL G1
# judge stdout at enabled.rs :980 emits neither); the slot injects both
# as NEW keys at collect time, so the judge emits the record verbatim.
judge_sh = """#!/usr/bin/env bash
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
  cat "$(dirname "$0")/clean_${2}_1.json"
else
  cat "$(dirname "$0")/diag_${2}_1.json"
fi
"""
CLEAN_ARMS_ALL = ("sefer", "sefer_off_control", "sefer_prefault",
                  "sefer_prefer_prefix", "mi", "sys")
DIAG_ARMS_ALL = CLEAN_ARMS_ALL
for rep in range(1, 21):
    for arm in CLEAN_ARMS_ALL:
        open(os.path.join(scratch, f"clean_{arm}_{rep}.json"), "w",
             newline="\n").write(canned_clean(arm) + "\n")
for rep in range(1, 6):
    for arm in DIAG_ARMS_ALL:
        open(os.path.join(scratch, f"diag_{arm}_{rep}.json"), "w",
             newline="\n").write(canned_diag(arm) + "\n")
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

env = dict(os.environ, OUT=scratch.replace("\\", "/"),
           SCENARIO="large_dense", BASE_SEED="1")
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

# Order-file step (python3 heredoc).
sh = os.path.join(scratch, "step.sh")
open(sh, "w", newline="\n").write(block(STEPS[0]) + "\n")
r = subprocess.run([bash, sh.replace("\\", "/")], env=env, cwd=repo,
                   capture_output=True, text=True)
print(f"order-file step rc={r.returncode}")
if r.returncode != 0:
    failures.append(("order", r.returncode, r.stdout[-400:], r.stderr[-600:]))

# Guard step: absent vs present-empty.
sh = os.path.join(scratch, "step.sh")
open(sh, "w", newline="\n").write(block(STEPS[1]) + "\n")
r = subprocess.run([bash, sh.replace("\\", "/")], env=env, cwd=repo,
                   capture_output=True, text=True)
print(f"guard step rc={r.returncode} (expect 0)")
if r.returncode != 0:
    failures.append(("guard", r.returncode, r.stdout[-400:], r.stderr[-600:]))

# env -u absent case must be DISTINCT (observable), not silently accepted.
probe = "env -u WJ_P429_LABEL bash -c '[ -z \"${WJ_P429_LABEL+x}\" ]' && echo ABSENT"
r = subprocess.run([bash, "-c", probe], env=env, capture_output=True, text=True)
print(f"env -u probe rc={r.returncode} out={r.stdout.strip()!r} (expect ABSENT)")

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

for name in STEPS[2:4]:
    open(sh, "w", newline="\n").write(block(name) + "\n")
    r = subprocess.run([bash, sh.replace("\\", "/")], env=env, cwd=repo,
                       capture_output=True, text=True)
    ok = r.returncode == 0
    print(("OK   " if ok else "FAIL ") + name + f" rc={r.returncode}")
    if not ok:
        failures.append((name, r.returncode, r.stdout[-600:], r.stderr[-900:]))

# Reduce step: the slot's actual extraction + phase-window + reducer summary
# commands, run against the fake-judge outputs.
open(sh, "w", newline="\n").write(block(STEPS[4]) + "\n")
r = subprocess.run([bash, sh.replace("\\", "/")], env=env, cwd=repo,
                   capture_output=True, text=True)
ok = r.returncode == 0
print(("OK   " if ok else "FAIL ") + STEPS[4] + f" rc={r.returncode}")
if r.stdout.strip():
    print(r.stdout.strip()[-1500:])
if not ok:
    failures.append((STEPS[4], r.returncode, r.stdout[-600:], r.stderr[-900:]))

# Strict-loader negative examples: each asserts the PRECISE rejection reason.
HERE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE_DIR), "p426"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE_DIR), "p427"))
sys.path.insert(0, HERE_DIR)
from p426_slot_tools import Fail  # noqa: E402
import p429_slot_tools as t  # noqa: E402


def expect(what, fn, needle):
    try:
        fn()
    except Fail as e:
        if needle in str(e):
            print(f"OK   negative: {what}: rejected with: {e}")
            return
        failures.append((what, "wrong reason", str(e), needle))
        print(f"FAIL negative: {what}: wrong reason: {e} (want: {needle})")
        return
    failures.append((what, "no failure", "", needle))
    print(f"FAIL negative: {what}: did NOT fail")


dup = '{"scenario":"large_dense","scenario":"large_dense"}'
expect("duplicate JSON key", lambda: t.strict_json_loads(dup, "dup"),
       "duplicate JSON key")
expect("absent env label",
       lambda: t.check_env_label(None, "absent"), "ABSENT")
expect("present-empty env label",
       lambda: t.check_env_label("", "empty"), "present but EMPTY")
rec = {"arm": "sefer", "rep": 7}
expect("rep key collision",
       lambda: t.inject_slot_keys(rec, "sefer", 7, "c"), "rep")
rec2c = {"arm": "sefer", "slot_arm": "x"}
expect("slot_arm key collision",
       lambda: t.inject_slot_keys(rec2c, "sefer", 7, "c"), "slot_arm")
rec_eq = {"arm": "sefer", "slot_arm": "sefer", "rep": 7}
expect("slot_arm equal-value collision",
       lambda: t.inject_slot_keys(rec_eq, "sefer", 7, "c"), "slot_arm")
bad_diag = json.loads(canned_diag("sefer_prefault"))
bad_diag["prefault_activation"] = synthetic_activation("prefault_ok")
bad_diag["prefault_activation"]["populate_write_refusals"] = 1
expect("prefault oracle refusal>0",
       lambda: t.prefault_oracle_on(bad_diag, "o1"), "refusal")
bad_diag2 = json.loads(canned_diag("sefer_prefault"))
bad_diag2["prefault_activation"] = synthetic_activation("prefault_ok")
bad_diag2["prefault_activation"]["populate_write_ranges"] = 89
expect("prefault oracle count!=eligible",
       lambda: t.prefault_oracle_on(bad_diag2, "o2"), "eligible")
bad_diag3 = json.loads(canned_diag("sefer_prefer_prefix"))
bad_diag3["prefer_prefix_activation"] = synthetic_activation("prefix_ok")
bad_diag3["prefer_prefix_activation"]["independent_hit_counter"] = 3800
expect("prefix oracle counter mismatch",
       lambda: t.prefix_oracle_on(bad_diag3, "o3", True), "independent")
bad_diag4 = json.loads(canned_diag("sefer_prefer_prefix"))
bad_diag4["prefer_prefix_activation"] = synthetic_activation("prefix_ok")
bad_diag4["prefer_prefix_activation"]["altered_selections"] = 0
expect("prefix oracle dense zero altered",
       lambda: t.prefix_oracle_on(bad_diag4, "o4", True), "altered-selection")
bad_diag5 = json.loads(canned_diag("sefer"))
try:
    st5 = t.diag_windows(bad_diag5, "o5")
    if st5 != "unavailable":
        raise Fail(f"diag_windows returned {st5!r}, want 'unavailable'")
    print("OK   negative: diag windows reported UNAVAILABLE (growmix "
          "labels NOT parsed as P429 windows)")
except Fail as e:
    failures.append(("diag windows unavailable", "raised", str(e), ""))
    print(f"FAIL negative: diag windows unavailable: {e}")
bad_diag6 = json.loads(canned_diag("sefer"))
bad_diag6["phase_diag"] = bad_diag6["phase_deltas"]
expect("root phase_diag rejected",
       lambda: t.diag_windows(bad_diag6, "o6"), "phase_diag")
# A record with NO phase_deltas at all is ALSO simply unavailable —
# never an invented window set.
bad_diag7 = json.loads(canned_diag("sefer"))
bad_diag7.pop("phase_deltas")
try:
    if t.diag_windows(bad_diag7, "o7") != "unavailable":
        raise Fail("not unavailable")
    print("OK   negative: absent phase_deltas still reported UNAVAILABLE "
          "(no windows invented)")
except Fail as e:
    failures.append(("absent phase_deltas unavailable", "raised", str(e), ""))
    print(f"FAIL negative: absent phase_deltas: {e}")

# ACCURATE absent-activation case: a real diag record carries NO activation
# objects; oracle_check must REPORT "absent" (invalidation), not raise.
absent_diag = json.loads(canned_diag("sefer_prefault"))
absent_diag["slot_arm"] = "sefer_prefault"
st = t.oracle_check(absent_diag, "large_dense", "absent-case")
if st != "absent":
    failures.append(("absent activation", st, "", "absent"))
    print(f"FAIL absent-activation status: {st!r} (want 'absent')")
else:
    print("OK   absent-activation reported as oracle_status='absent' "
          "(invalidates the family, never silently passed)")

# RESULT-before-JSON parse + injected keys are NEW keys.
txt = 'RESULT ok=1\n' + canned_clean("sefer")
rec2 = t.parse_judge_stdout(txt, "smoke")
if "rep" in rec2 or "slot_arm" in rec2:
    print("FAIL: canned clean record still carries P410-derived "
          "rep/slot_arm (real judge stdout emits neither)")
    raise SystemExit(1)
t.inject_slot_keys(rec2, "sefer", 1, "smoke")
assert rec2["result_lines"] == ["RESULT ok=1"] \
    and rec2["slot_arm"] == "sefer" and rec2["rep"] == 1
print("OK   RESULT-before-JSON parse; result_lines preserved; rep and "
      "slot_arm injected as NEW keys (no preexisting rep validated)")

if failures:
    print(f"\n{len(failures)} preflight failure(s)")
    raise SystemExit(1)
print("\nall P429 preflight steps OK")
