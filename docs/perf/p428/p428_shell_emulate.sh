#!/usr/bin/env bash
# P428 symmetric-window slot — CARGO-FREE SHELL EMULATOR (task #413).
#
# ADAPTED shell-emulator pattern: it EXTRACTS THE ACTUAL STEP BLOCKS BY STEP
# NAME from docs/perf/p428/p428_slot.yml and runs them under bash with FAKE
# executables — vj-diag / vj-clean placed at the slot's own binary paths
# (target-{diag,clean}/release/examples/g1_wild_judge — g1_wild_judge is a
# Cargo EXAMPLE) and a fake `valgrind`; `python3` is re-pointed at the host
# python via a plain-token substitution in the extracted scripts (no PATH
# shim games, no sed on JSON content). Each fake judge prints ONE REAL-SHAPE
# record per invocation, transformed from the external READ-ONLY real judge
# records
#   docs/perf/p426/results/growmix/judge_growmix_sefer_rep1.json
#   docs/perf/p426/results/growmix/judge_growmix_mi_rep1.json
# (task #408 run 49034564215; never modified; transform via python strict
# JSON only — NO sed, NO jq, no backslash traps). The slot's own injection
# wrapper (inside the extracted step blocks) then adds `slot_arm`/`rep`.
#
# Emulated slot steps, in order, each reported and fail-fast:
#   smoke -> F0 window series (true rotation) -> F1 window series (true
#   rotation) -> clean series -> Callgrind OFF/ON (fake valgrind)
# after which the REAL reducer (docs/perf/p428/p428_slot_tools.py) runs
# `reduce` over the emulated tree, a NEGATIVE smoke (tampered buffer_bytes)
# must FAIL closed with the SPECIFIC buffer_bytes cause, and the reducer
# `selftest` runs via python.
#
# BUILD-COMMAND CONTRACT (A1/A5): the emulator ADVERSARIALLY INHERITS
# WJ_PHASE_DIAG=1 into its own environment for the whole run, asserts the
# EXACT build command text in the slot yml (`env -u WJ_PHASE_DIAG
# CARGO_TARGET_DIR=target-clean cargo build ...` / `env WJ_PHASE_DIAG=1
# CARGO_TARGET_DIR=target-diag cargo build ...`), and executes a NO-CARGO env
# SIMULATION of both commands with a fake `cargo` that verifies the env it
# ACTUALLY receives (clean: WJ_PHASE_DIAG absent; diag: exactly "1"). A
# negative control runs the clean-target command text WITHOUT the `env -u`
# prefix and must FAIL, proving the prefix is load-bearing. NOTHING here
# invokes cargo itself.
#
# CLEAN FAKE CONTRACT: the clean fake judge's stdout is ONLY the raw JSON
# object (no RESULT lines), it does NOT validate WJ_FLUSH_ABLATE /
# WJ_FREE_ORDER_FOLD (the clean production binary never reads them), and it
# tolerates active/invalid values; it must also carry NO diagnostic fields.
# Separate diag-fake negative/positive checks prove the DIAG fake still
# validates those envs fail-closed and prints the 23 RESULT lines.
#
# EXIT STATUS (A5): the emulator's rc is the ACTUAL rc of THIS run (fail-fast
# everywhere; the summary echoes it). A previously supplied external
# `new_growmix.rc = exit=3` predates this emulator/repo state and is NOT
# reproduced or explained here: no persistent full log exists for it, no
# cause is claimed without evidence, and every rc reported below comes
# solely from these reruns.
#
# ALTERNATE SLOT PATH (old-slot testing): pass the slot yml as the SECOND
# argument (or set P428_SLOT_YML) — the ORIGINAL pre-fix slot copy can then
# be emulated WITHOUT touching any repo file; it must FAIL against this
# emulator's realistic fake judge (23 RESULT lines + fail-closed empty
# envs).
#
# NOTHING here invokes cargo, a built binary, or a real judge/valgrind.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PERF="$(cd "$HERE/.." && pwd)"
REPO="$(cd "$PERF/../.." && pwd)"
SCENARIO="${1:-growmix}"
# ADVERSARIAL INHERITANCE: force the diag gate ON for the WHOLE emulator run
# (steps and checks). The clean build command in the yml must remove it via
# `env -u`; the clean FAKE judge must tolerate it and any active/invalid
# WJ_FLUSH_ABLATE / WJ_FREE_ORDER_FOLD (the clean binary never reads them).
export WJ_PHASE_DIAG=1
# ALTERNATE SLOT PATH: $2 or P428_SLOT_YML overrides the slot yml (used to
# emulate the PRESERVED ORIGINAL pre-fix slot copy without repo edits).
YML="${2:-${P428_SLOT_YML:-$HERE/p428_slot.yml}}"
SLOT_TOOLS="$HERE/p428_slot_tools.py"
BASE_SEFER="$PERF/p426/results/growmix/judge_growmix_sefer_rep1.json"
BASE_MI="$PERF/p426/results/growmix/judge_growmix_mi_rep1.json"
WORK="${TEMP:-/tmp}/p428-emulate-$$"
STEP() { echo "== [emulated slot step] $1 =="; }
die() { echo "EMULATOR FAIL: $*" >&2; exit 3; }
PYEXE="$(command -v python)"
[ -n "$PYEXE" ] || die "python not found"

for f in "$YML" "$SLOT_TOOLS" "$BASE_SEFER" "$BASE_MI" \
         "$PERF/p426/p426_slot_tools.py" "$PERF/p426/p426_callgrind.py" \
         "$PERF/p427/p427_slot_tools.py"; do
  [ -r "$f" ] || die "missing read-only input: $f"
done
mkdir -p "$WORK/target-diag/release/examples" "$WORK/target-clean/release/examples" \
         "$WORK/bin"
trap 'rm -rf "$WORK"' EXIT
export P428_BASE_SEFER="$BASE_SEFER" P428_BASE_MI="$BASE_MI" P428_SCENARIO="$SCENARIO"
export P428_PY="$PYEXE" P428_VALGRIND="$WORK/bin/valgrind"

# ---- fake vj-diag / vj-clean judges (one real-shape record per call) ------
cat > "$WORK/bin/fake_judge" <<'FJ'
#!/bin/sh
# fake g1_wild_judge: <scenario> <arm> <seed> <scale>; envs WJ_FLUSH_ABLATE /
# WJ_FREE_ORDER_FOLD honored exactly like the real judge: SET-BUT-EMPTY and
# any value other than 0/1 FAIL CLOSED before any output; UNSET is allowed
# (ablate unset => OFF control route; fold unset => default ON). Prints 23
# realistic `RESULT ...` progress lines, then EXACTLY ONE JSON object line
# (the slot wrapper captures raw stdout and requires exactly one ^{ line).
# Prints ONE real-shape record derived from the read-only p426 results
# fixture; root arm = BASE arm (slot_arm/rep are injected by the slot
# wrapper, not by the judge).
set -eu
scenario="$1"; arm="$2"; seed="$3"; scale="$4"
if [ -z "${P428_FAKE_CLEAN:-}" ]; then
  # DIAG binary: the WJ envs are validated fail-closed, exactly like the real
  # diag judge: SET-BUT-EMPTY and any value other than 0/1 FAIL CLOSED
  # before any output; UNSET is allowed (ablate unset => OFF control route;
  # fold unset => default ON). The CLEAN path below NEVER reads them.
  if [ "${WJ_FLUSH_ABLATE+set}" = set ]; then
    case "$WJ_FLUSH_ABLATE" in
      0|1) ;;
      *) echo "fake judge: WJ_FLUSH_ABLATE invalid (empty or other) — fail closed" >&2; exit 2;;
    esac
  fi
  if [ "${WJ_FREE_ORDER_FOLD+set}" = set ]; then
    case "$WJ_FREE_ORDER_FOLD" in
      0|1) ;;
      *) echo "fake judge: WJ_FREE_ORDER_FOLD invalid (empty or other) — fail closed" >&2; exit 2;;
    esac
  fi
fi
ablate="${WJ_FLUSH_ABLATE-}"; fold="${WJ_FREE_ORDER_FOLD-}"
# 23 stdout progress lines, EXACT key names and order matching real samples
# (DIAG builds only; the CLEAN production build prints NO RESULT lines — its
# stdout is ONLY the raw JSON object):
if [ -z "${P428_FAKE_CLEAN:-}" ]; then
for _kv in \
  "run_seg_reserved_delta=40960" \
  "run_seg_released_delta=38912" \
  "sefer_large_cache_used_delta=1048576" \
  "p381_large_cache_hits_delta=912" \
  "small_payload_decommit_wrapper_attempts_delta=347" \
  "thp_advised_bytes_delta=25165824" \
  "elapsed_ns=1845000000" \
  "pool_req=1024" \
  "pool_res=1018" \
  "p222_reuse_delta=431" \
  "p222_pool_req=1024" \
  "p222_pool_res=1019" \
  "p222_adaptive_ceiling_req=64" \
  "p222_adaptive_ceiling_resolved=64" \
  "p222_pool_after_partial_shrink=977" \
  "p222_post_shrink_rss_kib=51200" \
  "seg_reserved=40960" \
  "seg_released=38912" \
  "p222_seg_reserved_delta=20480" \
  "p222_seg_released_delta=20480" \
  "user_ms=1120" \
  "kernel_ms=240" \
  "faults=8192"; do
  echo "RESULT ${_kv}"
done
fi
exec "${P428_PY:?}" -B - "$scenario" "$arm" "$seed" "$scale" "$ablate" "$fold" <<'PYEOF'
import json, os, sys
scenario, arm, seed, scale, ablate, fold = sys.argv[1:7]
res = os.path.join(os.environ["P428_BASE_DIR"], "p426", "results", scenario)
def nodup(pairs):
    d = {}
    for k, v in pairs:
        if k in d: raise SystemExit(f"duplicate JSON key: {k}")
        d[k] = v
    return d
base = os.path.join(res, "judge_%s_%s_rep1.json" % (scenario, "mi" if arm == "mi" else "sefer"))
with open(base, encoding="utf-8") as fh:
    rec = json.load(fh, object_pairs_hook=nodup)
# a RAW judge emits neither injection key (the slot injects them downstream);
# the read-only p426 fixture carries baked-in copies — drop them.
for _k in ("slot_arm", "rep"):
    rec.pop(_k, None)
rec.update({"scenario": scenario, "arm": arm, "seed": int(seed),
            "scale": float(scale), "checksum": int(seed) * 7 + 1})
ops = rec["ops"]
mode = "on" if (arm == "sefer" and ablate == "1") else "off"
free_ops = ops // 2
fpmode = "on" if fold in ("", "1") else "off"   # absent fold DEFAULTS ON
rec["free_order_fold"] = {"mode": fpmode,
                          "free_op_count": free_ops if fpmode == "on" else None,
                          "free_order_fingerprint":
                          "0x0011223344556677" if fpmode == "on" else None}
rec["free_window_ns"] = 12000 if mode == "on" else 10000
# window_split / replay_ns / order_id_digest (bench-internals diagnostics;
# folded out of the clean surface below). full_window_ns EXACTLY equals
# free_window_ns; the parts sum to it exactly; free_only is a constant 88%
# share so ratios track the full window; shuffle_ns is an integer for
# growmix and null EXACTLY for grow64; replay_ns only for the armed sefer_on
# label (replay happens after the timer, outside the decision); the digest
# is a deterministic 0x + 16 lowercase-hex stand-in (same seed => same
# digest across labels AND series; the reducer does format + same-seed
# equality checks only).
sample_ns = rec["free_window_ns"] * 8 // 100
shuffle_ns = None if scenario == "grow64" else rec["free_window_ns"] * 4 // 100
free_only_ns = rec["free_window_ns"] - sample_ns - (0 if shuffle_ns is None else shuffle_ns)
rec["window_split"] = {"shuffle_ns": shuffle_ns, "sample_ns": sample_ns,
                       "free_only_ns": free_only_ns,
                       "full_window_ns": rec["free_window_ns"]}
rec["replay_ns"] = 777 if mode == "on" else None
rec["order_id_digest"] = "0x%016x" % ((int(seed) * 2654435761 + 0x9e3779b9) % (1 << 64))
bb = (free_ops + 1024) * 16 if mode == "on" else None
if mode == "on":
    rec["peak_rss"] = rec["peak_rss"] + bb   # corrected ON == OFF exactly
if arm == "sefer":
    calls, blocks = 3, 6
    rec["flush_ablation"] = {
        "env_decision": 1 if mode == "on" else 0, "ablate_mode": mode,
        "window_armed": mode == "on",
        "diverted_calls": calls if mode == "on" else 0,
        "diverted_blocks": blocks if mode == "on" else 0,
        "real_flush_calls": 0 if mode == "on" else calls,
        "real_flush_blocks": 0 if mode == "on" else blocks,
        "flush_calls_by_class": [2, calls - 2],
        "flush_blocks_by_class": [4, blocks - 4],
        "flush_event_fingerprint": "0x0102030405060708", "flush_events": 2,
        "replayed": blocks if mode == "on" else 0, "overflow": 0,
        "replay_failed": 0, "buffer_bytes": bb,
        "counter_scope": "per_marker_window"}
    if mode == "on":  # judge fail-closes a nonzero within-window canonical delta
        rec["free_interval_counters"]["flush_lookup"] = {
            k: 0 for k in rec["free_interval_counters"]["flush_lookup"]}
else:
    rec["flush_ablation"] = None
if os.environ.get("P428_FAKE_CLEAN"):
    # clean production build: the entire diagnostic surface folds out
    for k in ("phase_deltas", "free_interval_counters", "free_window_ns",
              "window_split", "replay_ns", "order_id_digest",
              "flush_ablation", "free_order_fold"):
        rec.pop(k, None)
sys.stdout.write(json.dumps(rec))
PYEOF
FJ
chmod +x "$WORK/bin/fake_judge"
cp "$WORK/bin/fake_judge" "$WORK/target-diag/release/examples/g1_wild_judge"
# vj-clean: same fake judge under a CLEAN-build flag — a clean binary emits
# NO diagnostic surface (no phase_deltas, no free_interval_counters, no
# free_window_ns/flush_ablation/free_order_fold).
cat > "$WORK/target-clean/release/examples/g1_wild_judge" <<'FW'
#!/bin/sh
P428_FAKE_CLEAN=1 exec "${P428_FAKE_JUDGE:?}" "$@"
FW
chmod +x "$WORK/target-clean/release/examples/g1_wild_judge"
export P428_BASE_DIR="$PERF"
export P428_FAKE_JUDGE="$WORK/bin/fake_judge"

# ---- BUILD-COMMAND CONTRACT: assert exact yml text + no-cargo env sim -----
STEP "build command contract (exact yml command text; no-cargo env simulation)"
CLEAN_CMD='env -u WJ_PHASE_DIAG CARGO_TARGET_DIR=target-clean cargo build --release --features production,internals --example g1_wild_judge'
DIAG_CMD='env WJ_PHASE_DIAG=1 CARGO_TARGET_DIR=target-diag cargo build --release --features production,internals,bench-internals,alloc-decommit --example g1_wild_judge'
grep -Fq "run: $CLEAN_CMD" "$YML" || die "yml clean build command text mismatch (want exactly: $CLEAN_CMD)"
grep -Fq "run: $DIAG_CMD" "$YML" || die "yml diag build command text mismatch (want exactly: $DIAG_CMD)"
if grep -A4 "name: Build clean binary" "$YML" | grep -q "^[[:space:]]*WJ_PHASE_DIAG:"; then
  die "clean build step must not set WJ_PHASE_DIAG in a step env block"
fi
# fake cargo: validates ONLY the env it actually receives (no build, no cargo).
cat > "$WORK/bin/cargo" <<'FC'
#!/bin/sh
case "${CARGO_TARGET_DIR-}" in
  target-clean)
    [ "${WJ_PHASE_DIAG+set}" != set ] || { echo "fake cargo: WJ_PHASE_DIAG must be UNSET for the clean build, got '$WJ_PHASE_DIAG'" >&2; exit 9; } ;;
  target-diag)
    [ "${WJ_PHASE_DIAG-}" = "1" ] || { echo "fake cargo: WJ_PHASE_DIAG must be exactly 1 for the diag build, got '${WJ_PHASE_DIAG-}'" >&2; exit 9; } ;;
  *)
    echo "fake cargo: unexpected CARGO_TARGET_DIR '${CARGO_TARGET_DIR-}'" >&2; exit 9 ;;
esac
exit 0
FC
chmod +x "$WORK/bin/cargo"
# POSITIVE simulations with WJ_PHASE_DIAG=1 ADVERSARIALLY inherited (above):
# the clean command's own `env -u` must remove it before cargo sees the env.
( cd "$WORK" && PATH="$WORK/bin:$PATH" bash -c "$CLEAN_CMD" ) \
  || die "clean build env simulation failed (env -u did not remove inherited WJ_PHASE_DIAG=$WJ_PHASE_DIAG)"
( cd "$WORK" && PATH="$WORK/bin:$PATH" bash -c "$DIAG_CMD" ) \
  || die "diag build env simulation failed"
# NEGATIVE control: the clean-target command text WITHOUT the `env -u`
# prefix, under the inherited WJ_PHASE_DIAG=1, must FAIL (proves the prefix
# is load-bearing and the simulation really checks the env).
if ( cd "$WORK" && PATH="$WORK/bin:$PATH" bash -c "WJ_PHASE_DIAG=$WJ_PHASE_DIAG CARGO_TARGET_DIR=target-clean cargo build --release --features production,internals --example g1_wild_judge" ) 2>"$WORK/neg_build.err"; then
  die "build simulation without 'env -u' should have FAILED under inherited WJ_PHASE_DIAG"
fi
grep -q "must be UNSET for the clean build" "$WORK/neg_build.err" \
  || die "negative build simulation failed for the WRONG reason: $(head -1 "$WORK/neg_build.err")"
echo "   [ok] exact command text asserted; env simulations passed; negative (no env -u) failed closed"

# ---- CLEAN FAKE CONTRACT (standalone positive + negative examples) --------
STEP "clean fake contract (stdout ONLY raw JSON; tolerates active/invalid WJ envs; no diagnostics)"
CC_OUT="$(WJ_PHASE_DIAG=1 WJ_FLUSH_ABLATE= WJ_FREE_ORDER_FOLD=not-a-number \
  "$WORK/target-clean/release/examples/g1_wild_judge" "$SCENARIO" sefer 9999 1 \
  2>"$WORK/cc.err")" \
  || die "clean fake judge must SUCCEED with active/invalid WJ_FLUSH_ABLATE/WJ_FREE_ORDER_FOLD/WJ_PHASE_DIAG (it never reads them); stderr: $(head -1 "$WORK/cc.err")"
[ "$(printf '%s\n' "$CC_OUT" | grep -c '^RESULT ')" -eq 0 ] \
  || die "clean fake stdout must contain NO RESULT lines"
[ "$(printf '%s\n' "$CC_OUT" | grep -c '^{')" -eq 1 ] \
  || die "clean fake stdout must be EXACTLY one raw JSON object line"
printf '%s\n' "$CC_OUT" | "${P428_PY}" -B -c \
  "import json,sys; r=json.loads(sys.stdin.read()); ks=('free_window_ns','window_split','replay_ns','order_id_digest','flush_ablation','free_order_fold','phase_deltas','free_interval_counters'); missing=[k for k in ks if k in r]; assert not missing, missing" \
  || die "clean fake record carries diagnostic fields"
# negative example for contrast: the DIAG fake under the same active/invalid
# envs must FAIL closed (proving the validation lives only on the diag path).
if WJ_FLUSH_ABLATE= "$WORK/target-diag/release/examples/g1_wild_judge" "$SCENARIO" sefer 9999 1 >/dev/null 2>"$WORK/cc_diag.err"; then
  die "diag fake with empty WJ_FLUSH_ABLATE must fail closed"
fi
grep -q "WJ_FLUSH_ABLATE invalid" "$WORK/cc_diag.err" \
  || die "diag fake rejected for the wrong reason: $(head -1 "$WORK/cc_diag.err")"
echo "   [ok] clean fake: raw-JSON-only stdout, env-tolerant, zero diagnostic fields; diag fake still fail-closed"

# ---- fake valgrind: synthetic callgrind .out, then exec the judge ----------
cat > "$P428_VALGRIND" <<'FV'
#!/bin/sh
out=""; judge_args=""
while [ $# -gt 0 ]; do
  case "$1" in
    --callgrind-out-file=*) out="${1#*=}"; shift; continue;;
    --callgrind-out-file) out="$2"; shift 2; continue;;
    --*) shift; continue;;
  esac
  break
done
[ -n "$out" ] || { echo "fake valgrind: no --callgrind-out-file" >&2; exit 2; }
cat > "$out" <<CG
version: 1
creator: callgrind-3.22
pid: 428
cmd: fake
positions: line
events: Ir
ob= judge
fn= main
10 0
cfn= callgrind_free_${P428_SCENARIO}_interval
calls=1 100
100 1000000
fn= callgrind_free_${P428_SCENARIO}_interval
100 600000
cfn= flush_run
calls=1 200
200 400000
fn= flush_run
200 400000
summary: 1000000
totals: 1000000
CG
exec "$@"
FV
chmod +x "$P428_VALGRIND"

# ---- extract a run block from the slot yml BY STEP NAME -------------------
# Emits, in order: the step's `env:` block converted to `export KEY="V"`
# lines (emulating the yml step env), then the `run:` body (10-space indent
# stripped). The smoke step has no env block; F0/F1 carry WJ_FREE_ORDER_FOLD.
extract_step() {  # $1 = exact step name; prints the run script to stdout
  awk -v name="$1" '
    $0 == "      - name: " name {grab=1; next}
    grab && (/^      - / || /^      #/) {exit}
    grab && /^        env:$/ {inenv=1; next}
    grab && inenv && /^          [A-Z_]+: / {
      line=$0; sub(/^          /, "", line)
      split(line, kv, /: /)
      gsub(/"/, "", kv[2])
      print "export " kv[1] "=\"" kv[2] "\""
      next
    }
    grab && inenv && !/^          / {inenv=0}
    grab && /^        run: \|$/ {inenv=0; inrun=1; next}
    grab && inrun {print substr($0, 11)}
  ' "$YML"
}

# Point python3 at the host python, the fake valgrind into the valgrind
# calls, and the reducer path at its absolute location — plain-token
# substitutions on the SHELL script only (never on any JSON content).
prep_step() {  # $1 = step name, $2 = output script path
  extract_step "$1" \
    | sed -e 's/\bpython3 /"${P428_PY}" /g' \
          -e 's/^\( *\)valgrind /\1"${P428_VALGRIND}" /g' \
          -e 's|docs/perf/p428/p428_slot_tools.py|'"$SLOT_TOOLS"'|g' \
          > "$2"
  [ -s "$2" ] || die "step block not found in yml: $1"
}

run_step() {  # $1 = step name; runs the extracted block under bash, cwd=WORK
  STEP "$1"
  prep_step "$1" "$WORK/step.sh"
  ( cd "$WORK" && SCENARIO="$SCENARIO" bash -euo pipefail "$WORK/step.sh" ) \
    || die "step failed: $1"
  echo "   [ok] $1"
}

echo "== [emulator] slot yml: $YML"
STEP "fake judge contract (23 RESULT lines, then exactly one ^{ JSON line; empty env fails closed)"
JJ_OUT="$(${P428_FAKE_JUDGE} "$SCENARIO" sefer 9999 1 2>/dev/null | head -30)" || die "fake judge smoke call failed"
[ "$(printf '%s\n' "$JJ_OUT" | grep -c '^RESULT ')" -eq 23 ] || die "fake judge must print exactly 23 RESULT lines"
# exact key names AND order (regression guard on the realistic shape):
FJ_KEYS_EXPECTED='run_seg_reserved_delta run_seg_released_delta sefer_large_cache_used_delta p381_large_cache_hits_delta small_payload_decommit_wrapper_attempts_delta thp_advised_bytes_delta elapsed_ns pool_req pool_res p222_reuse_delta p222_pool_req p222_pool_res p222_adaptive_ceiling_req p222_adaptive_ceiling_resolved p222_pool_after_partial_shrink p222_post_shrink_rss_kib seg_reserved seg_released p222_seg_reserved_delta p222_seg_released_delta user_ms kernel_ms faults'
FJ_KEYS_ACTUAL="$(printf '%s\n' "$JJ_OUT" | grep '^RESULT ' | sed 's/^RESULT \([^=]*\)=.*/\1/' | tr '\n' ' ' | sed 's/ $//')"
[ "$FJ_KEYS_ACTUAL" = "$FJ_KEYS_EXPECTED" ] \
  || die "fake judge RESULT keys/order mismatch: got [$FJ_KEYS_ACTUAL]"
printf '%s\n' "$JJ_OUT" | head -1 | grep -q '^RESULT run_seg_reserved_delta=' \
  || die "fake judge line 1 must start with RESULT run_seg_reserved_delta="
printf '%s\n' "$JJ_OUT" | sed -n 23p | grep -q '^RESULT faults=' \
  || die "fake judge line 23 must be RESULT faults=..."
[ "$(printf '%s\n' "$JJ_OUT" | grep -c '^{')" -eq 1 ] || die "fake judge must print exactly one ^{ JSON object line"
if WJ_FLUSH_ABLATE= "${P428_FAKE_JUDGE}" "$SCENARIO" sefer 9999 1 >/dev/null 2>"$WORK/neg_flush_ablate.err"; then
  die "empty WJ_FLUSH_ABLATE must fail closed"
fi
grep -q "WJ_FLUSH_ABLATE invalid" "$WORK/neg_flush_ablate.err" \
  || die "empty WJ_FLUSH_ABLATE rejected for the wrong reason: $(head -1 "$WORK/neg_flush_ablate.err")"
if WJ_FREE_ORDER_FOLD= "${P428_FAKE_JUDGE}" "$SCENARIO" sefer 9999 1 >/dev/null 2>"$WORK/neg_fold.err"; then
  die "empty WJ_FREE_ORDER_FOLD must fail closed"
fi
grep -q "WJ_FREE_ORDER_FOLD invalid" "$WORK/neg_fold.err" \
  || die "empty WJ_FREE_ORDER_FOLD rejected for the wrong reason: $(head -1 "$WORK/neg_fold.err")"
echo "   [ok] fake judge contract verified"
STEP "fixture sanity (read-only bases, fake judges in place)"
[ -x "$WORK/target-diag/release/examples/g1_wild_judge" ] || die "fake diag judge missing"
[ -x "$WORK/target-clean/release/examples/g1_wild_judge" ] || die "fake clean judge missing"
echo "   [ok] fake vj-diag/vj-clean at target-*/release/examples/g1_wild_judge"

# ---- the slot's own steps, executed exactly as written in the yml ---------
run_step "Smoke step (2 records, guarded against the real schema)"
run_step "Run F0 window series (fold OFF, PRIMARY)"
run_step "Run F1 window series (fold ON, equivalent-work cost family)"
run_step "Run clean full-scenario series (CLEAN binary, distinct injection)"
STEP "Callgrind OFF/ON (scale 0.125, fold OFF, 2 reps/label) [fake valgrind]"
extract_step "Callgrind OFF/ON (scale 0.125, fold OFF, 2 reps/label)" \
  | grep -v "command -v valgrind" | grep -v "apt-get" \
  | sed -e 's/\bpython3 /"${P428_PY}" /g' \
        -e 's/^\( *\)valgrind /\1"${P428_VALGRIND}" /g' \
        -e 's|docs/perf/p428/p428_slot_tools.py|'"$SLOT_TOOLS"'|g' \
  > "$WORK/step_cg.sh"
[ -s "$WORK/step_cg.sh" ] || die "callgrind block not found"
( cd "$WORK" && SCENARIO="$SCENARIO" bash -euo pipefail "$WORK/step_cg.sh" ) || die "callgrind step failed"
echo "   [ok] Callgrind OFF/ON (fake valgrind)"

# ---- provenance + REAL reducer over the emulated tree ---------------------
STEP "provenance"
( cd "$WORK" \
  && { uname -a; nproc 2>/dev/null || true; } > machine.txt \
  && printf '%064d clean\n%064d diag\n' 1 2 > bin.sha256 \
  && printf 'diag build: WJ_PHASE_DIAG=1 bench-internals; fold 0=F0, 1=F1\n' > diag_order.txt )
echo "   [ok] provenance"

STEP "REAL reducer reduce over the emulated tree"
python -B -I "$SLOT_TOOLS" reduce --scenario "$SCENARIO" --out-dir "$WORK" \
  | tee "$WORK/reduce_output.txt"
RC=${PIPESTATUS[0]}
echo "reduce exit code: $RC"
grep -m1 "verdict:" "$WORK/reduce_output.txt" || true

STEP "negative smoke (wrong buffer_bytes must fail closed)"
mkdir -p "$WORK/neg"
cp "$WORK"/*.json "$WORK"/*.out "$WORK"/*.txt "$WORK"/bin.sha256 "$WORK/neg/"
python -B - "$WORK/neg" "$SCENARIO" <<'PYEOF'
import json, sys, os
p = os.path.join(sys.argv[1], "rec_win_%s_f0_sefer_on_rep3.json" % sys.argv[2])
with open(p, encoding="utf-8") as fh: rec = json.load(fh)
rec["flush_ablation"]["buffer_bytes"] = 12345
with open(p, "w", encoding="utf-8") as fh: json.dump(rec, fh)
PYEOF
if python -B -I "$SLOT_TOOLS" reduce --scenario "$SCENARIO" --out-dir "$WORK/neg" \
     > "$WORK/neg_output.txt" 2>&1; then
  die "tampered tree reduced successfully — fail-closed broken"
fi
# the negative control must fail with the INTENDED cause (buffer_bytes
# consistency), not just any nonzero exit:
grep -q "buffer_bytes 12345 !=" "$WORK/neg_output.txt" \
  || die "negative smoke failed for the WRONG reason: $(head -1 "$WORK/neg_output.txt")"
echo "   [ok] negative smoke failed closed as required:"
head -1 "$WORK/neg_output.txt"

STEP "REAL reducer selftest (python -B -I)"
RC_SELF=0
python -B -I "$SLOT_TOOLS" selftest || RC_SELF=$?

echo "== emulator summary =="
echo "  scenario: $SCENARIO"
echo "  reduce exit: $RC; selftest exit: $RC_SELF"
echo "  emulated slot steps: smoke, F0 series, F1 series, clean series, Callgrind"
echo "  build command contract: exact yml text asserted + no-cargo env simulations (clean env -u / diag env WJ_PHASE_DIAG=1); clean fake stdout is raw JSON only"
echo "  rc note: every rc above is the ACTUAL status of THIS run (fail-fast); the previously supplied external 'new_growmix.rc = exit=3' predates this emulator/repo state, no persistent full log exists for it, and no cause is claimed here without evidence"
if [ "$RC" -eq 0 ] && [ "$RC_SELF" -eq 0 ]; then
  echo "  EMULATOR RESULT: PASS (rc 0)"
  exit 0
fi
echo "  EMULATOR RESULT: FAIL (rc 3)" >&2
exit 3
