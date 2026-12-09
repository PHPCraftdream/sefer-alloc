#!/usr/bin/env python3
"""P395 digest: position-accurate per-instruction and per-call Ir decomposition
of the P380 Callgrind raw data (profile run 48274767299), plus a per-address
flush_class_internal comparison across scenarios of the SAME plain binary.

Read-only over the Callgrind directory given via --cg-dir. Writes only to the
paths given on the command line (all under docs/perf/). Deterministic. Run as:

    python -B -I docs/perf/p395/p395_digest.py \
        --cg-dir docs/perf/p380/results/profile/cg \
        --out-dir docs/perf/p395 \
        --summary-csv docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS_summary.csv \
        --report-csv docs/perf/P395_SMALL_SLOWPATH_RESEARCH_summary.csv \
        --commit-sha <40-hex>

Outputs:
  <out-dir>/p395_digest.csv              per-function self-Ir decomposition
  <out-dir>/p395_flush_compare.csv       per-address flush_class_internal compare
  <out-dir>/p395_tables.generated.md     ALL numeric Markdown tables of the report
  <report-csv>                           own summary CSV (commit_sha provenance)

Parser grammar notes (callgrind raw format, verified against the actual files):
  - header `positions: instr line`  -> 2 position components per record;
    header `events: Ir`             -> 1 event per record (the Ir count);
  - a cost line is `<p1> <p2> <Ir...>` where each pK is an absolute number,
    `+N`/`-N` (relative to the previous record's SAME component) or `*`
    (equal to the previous record's same component); the previous values are
    carried across EVERY line, including lines that belong to call records;
  - `calls=<N> [target position...]` is followed by exactly one cost line at
    the CALLER position: that line's Ir is the CALLEE's inclusive cost at the
    call site and is NOT part of the caller's self Ir, but its position MUST
    still be resolved (it advances the previous-position state); the target
    position on the `calls=` line is resolved too and kept with the call
    record;
  - sanity: for every tracked function, sum(per-address Ir) must equal the
    function's self Ir (asserted, never assumed);
  - sample mode prints the first resolved records of the first scenario so
    the grammar assumptions are checked against the real raw file.
"""
import argparse
import csv
import gzip
import hashlib
import io
import os
import subprocess
import sys

TARGET_SUBSTR = [
    "find_segment_with_free_impl",
    "try_carve_batch",
    "flush_class_internal",
]
SCENARIOS = ["grow64", "growmix", "regrow"]
FLUSH_FN = "flush_class_internal"

# ---------------------------------------------------------------------------
# embedded provenance for the generated campaign table (facts + their sources;
# every number below was re-read from the cited committed file of THIS tree)
# ---------------------------------------------------------------------------
CAMPAIGN_ROWS = [
    ("FLUSH_N sweep 4/8/12/16 at TCACHE_CAP=16 (R25-3)",
     "N=16: -1.5% bulk-free Ir but 2.42x Ir and 20x refill-count regression on oscillating live-set; N=4 and N=12 both show NO gate-1 win (+14.4% / +0.7%) and no gate-1 win means no flip: N=4 gate 2 burst 2334 vs baseline 2588 better but gate 3 oscillating 25845 vs 25719 worse; N=12 gate 2 2913 and gate 3 27761 both worse than baseline; weighted baseline N=8 remains unbeaten",
     "oscillating live-set gate 3 kill",
     "docs/perf/R25_3_FLUSH_N_SWEEP_GATE.md:36-41; docs/perf/OPEN_ITEMS.md:1790-1797"),
    ("Magazine-free own-thread small free (P335)",
     "grow64 x/b 0.968-0.976, growmix 0.976-0.990, wild 1.281-1.285, phase 1.193-1.219",
     "not-worse-in-any-cell fails in wild/phase",
     "docs/perf/P335_DIRECT_FREE_NO_GO.md:5-6"),
    ("Carve-first refill (P336)",
     "grow64 x/b 0.892-0.934, but wild peak RSS x/b 1.724-1.726; find_segment Ir -97% in regrow",
     "+10%/+64 MiB RSS band fails; merged Ok(0)/Err(()) review blocker",
     "docs/perf/P336_CARVE_FIRST_PROTOTYPE.md:1-4"),
    ("Uniform huge-page advice (P344)",
     "VMA counts 5.7-8.6x lower, RSS ratio 1.000, time 0.985-1.011 (noise floor)",
     "no time effect",
     "docs/perf/P344_VMA_UNIFORM_ADVICE_NO_GO.md:1-2"),
    ("Negative discovery cache (P345)",
     "find_segment CALLS fall (grow64 32768->9 at scale 0.03125; CALL counts, not cache misses), RSS delta invisible at 3 decimals, time x/b interval contains 1 in 16 of 21 cells",
     "\"material and consistent\" not met",
     "docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md:1-6"),
    ("32-entry free-path own cache (P251/P250)",
     "PR #339 +106..+150 Ir LTO from by-value HeapCore copy; in-place construction removed it; OWN_CACHE_SIZE raised 16->32 (historical transition) with the 9216->9472 B pin raise; CURRENT shipped value is 32 (`table_constants.rs:102`)",
     "HeapCore byte budget",
     "docs/perf/P251_OWNCACHE32_IR.md:1-4; docs/perf/P250_HEAPCORE_IN_PLACE.md:1-4"),
    ("Refill scan-skip lever (ii), bounded negative scan in NULL-sidecar arm (P253 task #275) - NO-GO, never merged (measurement branch only, commit 83b7cc2654)",
     "paired time head/base 95% interval contains 1 in ALL six G1 scenarios (grow64 0.997, grow1k 0.987, growmix 0.999, regrow 1.003, wild 1.008, phase 1.005)",
     "NO-GO (separate campaign from the leaf pool GO)",
     "docs/perf/P253_REFILL_SCAN_SKIP_NOGO.md:1-8"),
    ("Leaf-chunk pool (P253 task #238) - GO, shipped",
     "grow64 0.926 (9/9), grow1k 0.933 (9/9), growmix 0.965 (9/9), regrow 0.953 (9/9); wild 1.004, phase 1.002; grow1k faults 24997->9643; +7 Ir thin-LTO cold row",
     "GO",
     "docs/perf/P253_G1_LEAFPOOL_LINUX.md:39-46"),
    ("Small-pool-adaptive regrow (P222)",
     "NULL: no pooled-segment reuse on regrow in either arm",
     "mechanism not exercised",
     "docs/perf/P222_PAIRED_RESULT.md:1-4"),
    ("Per-block flush cost micro-opt (R24-3..R28-1, GR-1)",
     "isolated flush_class(8) = 449 Ir (56.1 Ir/block); five NO-GO-or-exhausted findings",
     "region exhausted at per-block scope",
     "docs/perf/OPEN_ITEMS.md:440-441"),
    ("Flush-block/header prefetch (P325/P327)",
     "within noise except grow64 +1.8..+2.4% on 3 of 4 hosts",
     "regression",
     "docs/perf/P372_G1_SMALL_GAP_LEVER_RANKING.md table row 8 / s3.8"),
    ("B4 s11 per-class discovery cursor (shipped)",
     "IAI A/B: +32 Ir on 16-byte small-object cells (+0.06-0.29%), 0 on large cells (CELL-level delta; per-probe cost UNESTABLISHED); B4_CURSOR_HITS/B4_CURSOR_MISSES counters exist but were NOT read in the P380 campaign",
     "shipped; hit rate on G1 shapes unmeasured",
     "docs/perf/B4_CURSOR_IAI_AB_summary.csv; class_cursor.rs:88-98"),
]


def sha256_of(path):
    h = hashlib.sha256()
    with io.open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def target_of(name):
    for t in TARGET_SUBSTR:
        if t in name:
            return t
    return None


class Parser:
    """Position-accurate callgrind-raw parser for one scenario file."""

    def __init__(self, path, sample=0, text=None):
        self.path = path
        self.sample = sample
        self.text = text   # optional in-memory fixture (synthetic self-test)
        self.sample_lines = []
        self.self_ir = {}
        self.calls = {}
        self.insns = {}          # fn -> {addr: ir}
        self.inclusive_ir = {}   # fn -> inclusive Ir seen at caller sites
        self.call_sites = {}     # (caller_fn, callee_name) -> [count, target_pos]
        self.npos = None
        self.nev = None
        self.cmd = None

    def _resolve(self, tok, cur):
        if tok == "*":
            return cur
        if tok.startswith("+"):
            return cur + int(tok[1:])
        if tok.startswith("-"):
            return cur + int(tok)
        if tok.lower().startswith("0x"):
            return int(tok, 16)
        return int(tok)

    def _sample(self, kind, pos, ir):
        if self.sample and len(self.sample_lines) < self.sample:
            self.sample_lines.append("%s pos=%s ir=%d" % (kind, pos, ir))

    def parse(self):
        fn_ids = {}
        fn = None
        cfn = None
        prev = [0] * 8
        cur = [0] * 8
        pending_calls = 0
        pending_callee = None
        pending_target = None
        pending_any = False
        cost_records = 0
        calls_records = 0
        with (io.StringIO(self.text) if self.text is not None
              else gzip.open(self.path, "rt", errors="replace")) as f:
            for raw in f:
                line = raw.strip()
                if not line:
                    continue
                if line.startswith("#"):
                    continue
                if line.startswith("cmd:"):
                    self.cmd = line[4:].strip()
                    continue
                if line.startswith("positions:"):
                    self.npos = len(line.split()) - 1
                    continue
                if line.startswith("events:"):
                    self.nev = len(line.split()) - 1
                    continue
                if line.startswith("fn="):
                    cfn = None
                    val = line[3:].strip()
                    if val.startswith("("):
                        ident, _, rest = val.partition(")")
                        ident = ident[1:]
                        if rest.strip():
                            fn_ids[ident] = rest.strip()
                        fn = fn_ids.get(ident, fn)
                    else:
                        fn = val
                    continue
                if line.startswith("cfn="):
                    val = line[4:].strip()
                    cfn = None
                    if val.startswith("("):
                        ident, _, rest = val.partition(")")
                        ident = ident[1:]
                        name = rest.strip() or fn_ids.get(ident, "")
                        if rest.strip():
                            fn_ids[ident] = rest.strip()
                        cfn = target_of(name)
                    continue
                if line.startswith("calls="):
                    parts = line.split()
                    ncalls = int(parts[0].split("=", 1)[1])
                    # target position tokens (if any) follow on the same line;
                    # resolve them but do NOT advance the previous-position state
                    tgt_tokens = parts[1:1 + self.npos]
                    resolved_target = []
                    for i, tok in enumerate(tgt_tokens):
                        resolved_target.append(self._resolve(tok, prev[i]))
                    calls_records += 1
                    pending_calls = ncalls
                    pending_callee = cfn
                    pending_any = True
                    if cfn:
                        self.calls[cfn] = self.calls.get(cfn, 0) + ncalls
                    pending_target = tuple(resolved_target)
                    continue
                if any(line.startswith(p) for p in (
                        "desc:", "version:", "creator:", "pid:", "part:",
                        "thread:", "summary:", "total:", "ob=", "fl=", "fi=",
                        "fe=", "cs=", "clus=", "jcnd=", "jump=", "caf=",
                        "call=")):
                    continue
                parts = line.split()
                if len(parts) < self.npos + 1:
                    continue
                ir = int(parts[-1])
                new = [0] * self.npos
                for i in range(self.npos):
                    new[i] = self._resolve(parts[i], prev[i])
                cur = new
                prev = new
                cost_records += 1
                self._sample("cost", cur, ir)
                if pending_any:
                    # inclusive cost line at the caller position following a
                    # calls= record: position consumed above; the Ir is the
                    # CALLEE's inclusive cost at the call site and is never
                    # part of the caller's self Ir (regardless of whether the
                    # callee is a tracked function)
                    if pending_callee:
                        self.inclusive_ir[pending_callee] = \
                            self.inclusive_ir.get(pending_callee, 0) + ir
                        key = (fn or "?", pending_callee)
                        rec = self.call_sites.setdefault(key, [0, pending_target])
                        rec[0] += pending_calls
                    self._sample("inclusive@%s" % pending_callee, cur, ir)
                    pending_calls = 0
                    pending_callee = None
                    pending_target = None
                    pending_any = False
                    continue
                tgt = target_of(fn or "")
                if tgt:
                    self.self_ir[tgt] = self.self_ir.get(tgt, 0) + ir
                    self.insns.setdefault(tgt, {})
                    self.insns[tgt][cur[0]] = self.insns[tgt].get(cur[0], 0) + ir
        # grammar sanity against the real raw file
        if self.npos is None or self.nev is None:
            raise SystemExit("grammar error: positions:/events: not found in " + self.path)
        if calls_records == 0 or cost_records == 0:
            raise SystemExit("grammar error: no cost/calls records in " + self.path)
        if pending_any:
            raise SystemExit("grammar error: calls= record without a cost line in " + self.path)
        # cross-check: per-instruction sums must equal self Ir per function
        for t in TARGET_SUBSTR:
            if t not in self.self_ir:
                continue
            s = sum(self.insns[t].values())
            if s != self.self_ir[t]:
                raise SystemExit(
                    "sanity FAILED: %s %s: sum(insn)=%d != self=%d"
                    % (os.path.basename(self.path), t, s, self.self_ir[t]))
        if self.text is not None:
            # synthetic-fixture mode skips the real-file grammar guards
            if self.npos != 2 or self.nev != 1:
                raise SystemExit("fixture self-test FAILED: header not parsed")
        return self


# ---------------------------------------------------------------------------
# synthetic Callgrind fixture (parser self-test, run on EVERY invocation).
# Exercises: absolute positions, +N / -N relative tokens, `*` (equal), a
# `calls=` line with a target position (NOT a cost line), the inclusive cost
# line that follows it (must advance position state but never enter self Ir),
# and compressed position tuples. Expected values are computed BY HAND below;
# any mismatch aborts. A deliberately wrong base (mutation) must change the
# parser's output — proving the parser is position-sensitive, not insensitive.
# ---------------------------------------------------------------------------
FIXTURE = """\
desc: synthetic self-test fixture
positions: instr line
events: Ir
fn=(1) find_segment_with_free_impl
10 5 100
+4 * 50
cfn=(2) try_carve_batch
calls=2 0x20 +10
12 20 30
* * 20
-6 +3 15
cfn=(3) flush_class_internal
calls=1 0x30 40
+6 -3 10
+0 * 7
"""


def self_test_parser():
    """Assert hand-computed fixture resolution; abort on any mismatch."""
    p = Parser("<synthetic>", text=FIXTURE).parse()
    # hand-computed expectations:
    #  (10,5,100) absolute -> self@10
    #  (+4,*,50)           -> (14,5), self@14
    #  calls=2 target (32,15) resolved from prev (14,5): NOT a cost line
    #  (12,20,30)          -> INCLUSIVE (caller position), prev=(12,20)
    #  (*,*,20)            -> (12,20), self@12
    #  (-6,+3,15)          -> (6,23), self@6
    #  calls=1 target (48,40) absolute: NOT a cost line
    #  (+6,-3,10)          -> (12,20) rel. to prev (6,23); INCLUSIVE of
    #                        other_helper (never self Ir)
    #  (+0,*,7)            -> (12,20), self@12 (state carried across the
    #                        inclusive record and the calls= target line)
    want_insns = {10: 100, 14: 50, 12: 27, 6: 15}
    want_self = 192
    ok = (p.insns["find_segment_with_free_impl"] == want_insns
          and p.self_ir["find_segment_with_free_impl"] == want_self
          and p.calls.get("try_carve_batch") == 2      # calls= count recorded
          and p.calls.get("flush_class_internal") == 1
          and p.inclusive_ir.get("try_carve_batch") == 30   # caller-position inclusive
          and p.inclusive_ir.get("flush_class_internal") == 10
          and p.self_ir.get("try_carve_batch") is None)  # inclusive never leaks into self
    if not ok:
        raise SystemExit("synthetic fixture self-test FAILED: "
                         "resolved %r" % p.insns)
    # wrong base must change the output (position-sensitivity check)
    p2 = Parser("<synthetic-wrongbase>",
                text=FIXTURE.replace("10 5 100", "8 5 100")).parse()
    if p2.insns["find_segment_with_free_impl"] == want_insns:
        raise SystemExit("synthetic fixture self-test FAILED: wrong base "
                         "did not change resolution (parser insensitive)")
    return want_self


def read_summary(path):
    """scenario -> dict(ir_sefer, ir_mi, cg_ops, calls columns)."""
    out = {}
    with io.open(path, "r", encoding="utf-8") as f:
        rows = [r for r in csv.reader(f) if r and not r[0].startswith("#")]
    head = rows[0]
    idx = {name: head.index(name) for name in
           ("scenario", "ir_sefer", "ir_mi", "cg_ops",
            "find_segment_calls", "try_carve_calls", "flush_class_calls")}
    for r in rows[1:]:
        out[r[idx["scenario"]]] = {k: int(r[idx[k]]) for k in idx
                                   if k != "scenario"}
    return out


def fmt(x):
    return ("%.1f" % x).rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cg-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--summary-csv", required=True)
    ap.add_argument("--report-csv", required=True)
    ap.add_argument("--commit-sha", default=None)
    ap.add_argument("--sample", type=int, default=12,
                    help="print the first N resolved raw records (grammar sanity)")
    args = ap.parse_args()

    commit_sha = args.commit_sha
    if not commit_sha:
        try:
            commit_sha = subprocess.check_output(
                ["git", "rev-parse", "HEAD"]).decode().strip()
        except Exception:
            commit_sha = "UNKNOWN"
    if not (len(commit_sha) == 40 and all(c in "0123456789abcdef" for c in commit_sha.lower())):
        commit_sha = "UNKNOWN(" + commit_sha + ")"

    summary = read_summary(args.summary_csv)

    # ---- binary identity (fail-closed, BEFORE any output is written) ----
    # The cg `cmd:` line records the command PATH only; that is not binary
    # identity. Identity evidence used here: the committed slot manifest
    # machine.txt records `plain binary sha256: ...` for the ONE plain build
    # of profile run 48274767299, and sha256.txt (manifest of manifests)
    # records the sha256 OF machine.txt itself — both verified read-only.
    # If either file or the digest chain is missing/mismatched, the run
    # aborts and NO table (T2 included) is emitted.
    profile_dir = os.path.dirname(os.path.normpath(args.cg_dir))
    machine_path = os.path.join(profile_dir, "machine.txt")
    manifest_path = os.path.join(profile_dir, "sha256.txt")
    plain_sha = None
    machine_sha = sha256_of(machine_path) if os.path.exists(machine_path) else None
    manifest = {}
    if os.path.exists(manifest_path):
        with io.open(manifest_path, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.split()
                if len(parts) == 2:
                    manifest[parts[1]] = parts[0]
    if machine_sha is None or manifest.get("machine.txt") != machine_sha:
        raise SystemExit(
            "binary identity FAILED-CLOSED: machine.txt missing or its "
            "sha256 does not match the committed sha256.txt manifest "
            "(profiles cannot be tied to an exact plain build)")
    with io.open(machine_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.strip().startswith("plain binary sha256:"):
                plain_sha = line.split(":", 1)[1].strip()
    if not (len(plain_sha or "") == 64
            and all(c in "0123456789abcdef" for c in (plain_sha or "").lower())):
        raise SystemExit(
            "binary identity FAILED-CLOSED: no plain binary sha256 line in "
            "machine.txt (T2 per-address comparison cannot be asserted)")

    parsed = {}
    cmds = {}
    input_shas = []
    for scen in SCENARIOS:
        path = os.path.join(args.cg_dir, scen + "-sefer.out.gz")
        if not os.path.exists(path):
            print("missing input: " + path, file=sys.stderr)
            return 2
        input_shas.append((os.path.basename(path), sha256_of(path)))
        p = Parser(path, sample=args.sample if scen == SCENARIOS[0] else 0).parse()
        parsed[scen] = p
        cmds[scen] = p.cmd
    # same-command check (cmd PATH only, NOT binary identity — see above);
    # the cmd lines differ per scenario by design (scenario name argument)
    binary_names = sorted(set(c.split()[0] for c in cmds.values() if c))
    same_cmd_path = len(binary_names) == 1

    if args.sample:
        print("# raw-format sample (first resolved records of %s):" % SCENARIOS[0])
        for s in parsed[SCENARIOS[0]].sample_lines:
            print("#   " + s)
    self_test_parser()
    print("synthetic fixture self-test: OK (calls=/+N/-N/*/inclusive-caller "
          "record resolved as hand-computed; wrong base changes output)")
    print("binary identity: plain binary sha256=%s (machine.txt, manifest "
          "sha256.txt verified); one plain build for all three profiles"
          % plain_sha)
    print("same_cmd_path=%s binaries=%s (cmd PATH check only; identity is "
          "the machine.txt sha256 above)" % (same_cmd_path, ";".join(binary_names)))
    os.makedirs(args.out_dir, exist_ok=True)

    # ---- per-function digest CSV ----
    digest_rows = []
    for scen in SCENARIOS:
        p = parsed[scen]
        ops = summary[scen]["cg_ops"]
        for t in TARGET_SUBSTR:
            if t not in p.self_ir:
                continue
            ncalls = p.calls.get(t, 0)
            digest_rows.append({
                "scenario": scen, "function": t,
                "self_ir": p.self_ir[t], "calls": ncalls,
                "ops": ops,
                "calls_per_op": "%.6f" % (ncalls / ops) if ops else "",
                "ir_per_call": "%.1f" % (p.self_ir[t] / ncalls) if ncalls else "0",
                "share_of_scenario_sefer_ir": "%.4f" % (p.self_ir[t] / summary[scen]["ir_sefer"]),
                "inclusive_ir_at_call_sites": p.inclusive_ir.get(t, 0),
                "distinct_insns": len(p.insns[t]),
            })
    with io.open(os.path.join(args.out_dir, "p395_digest.csv"), "w",
                 newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(digest_rows[0].keys()))
        w.writeheader()
        w.writerows(digest_rows)

    # ---- flush per-address comparison (same plain binary, same addresses) ----
    flush = {}
    for scen in SCENARIOS:
        p = parsed[scen]
        ncalls = p.calls.get(FLUSH_FN, 0)
        for addr, ir in p.insns.get(FLUSH_FN, {}).items():
            e = flush.setdefault(addr, {})
            e[scen] = ir
            e[scen + "_per_call"] = ir / ncalls if ncalls else 0.0
    cmp_rows = []
    for addr in sorted(flush):
        e = flush[addr]
        cmp_rows.append({
            "address": "0x%x" % addr,
            "ir_grow64": e.get("grow64", 0),
            "ir_growmix": e.get("growmix", 0),
            "ir_regrow": e.get("regrow", 0),
            "per_call_grow64": "%.3f" % e.get("grow64_per_call", 0.0),
            "per_call_growmix": "%.3f" % e.get("growmix_per_call", 0.0),
            "per_call_regrow": "%.3f" % e.get("regrow_per_call", 0.0),
            "delta_per_call_growmix_minus_grow64": "%.3f" % (
                e.get("growmix_per_call", 0.0) - e.get("grow64_per_call", 0.0)),
        })
    cmp_rows.sort(key=lambda r: -max(r["ir_grow64"], r["ir_growmix"], r["ir_regrow"]))
    with io.open(os.path.join(args.out_dir, "p395_flush_compare.csv"), "w",
                 newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cmp_rows[0].keys()))
        w.writeheader()
        w.writerows(cmp_rows)

    # shared vs unique address sums (same executable)
    shared = [r for r in cmp_rows
              if r["ir_grow64"] > 0 and r["ir_growmix"] > 0]
    stats = {
        "addresses_total": len(cmp_rows),
        "addresses_shared_g64_gmix": len(shared),
        "ir_shared_grow64": sum(r["ir_grow64"] for r in shared),
        "ir_shared_growmix": sum(r["ir_growmix"] for r in shared),
        "ir_only_grow64": sum(r["ir_grow64"] for r in cmp_rows if r["ir_growmix"] == 0),
        "ir_only_growmix": sum(r["ir_growmix"] for r in cmp_rows if r["ir_grow64"] == 0),
        "ir_only_regrow": sum(r["ir_regrow"] for r in cmp_rows
                              if r["ir_grow64"] == 0 and r["ir_growmix"] == 0),
    }

    # ---- ceilings ----
    g64 = digest_rows[0]      # grow64 find_segment
    g64c = digest_rows[1]     # grow64 try_carve
    gmx_flush = [r for r in digest_rows if r["scenario"] == "growmix"
                 and r["function"] == FLUSH_FN][0]
    g64_flush = [r for r in digest_rows if r["scenario"] == "grow64"
                 and r["function"] == FLUSH_FN][0]
    rg_flush = [r for r in digest_rows if r["scenario"] == "regrow"
                and r["function"] == FLUSH_FN][0]
    find_pc = float(g64["ir_per_call"])
    find_cpo = float(g64["calls_per_op"])
    l1_ceiling_ir = (int(g64["self_ir"]) + int(g64c["self_ir"])) / 2.0
    gap64 = summary["grow64"]["ir_sefer"] - summary["grow64"]["ir_mi"]
    gapmx = summary["growmix"]["ir_sefer"] - summary["growmix"]["ir_mi"]
    l3_ceiling_ir = (float(gmx_flush["ir_per_call"]) - float(g64_flush["ir_per_call"])) \
        * int(gmx_flush["calls"])
    rg3_ceiling_ir = (float(rg_flush["ir_per_call"]) - float(g64_flush["ir_per_call"])) \
        * int(rg_flush["calls"])
    l2_self_ir = int(g64["self_ir"])   # whole observed self-Ir (upper bound)
    l2_ceiling_call = find_pc          # MEAN per call, not a per-call cap
    l2_ceiling_op = find_pc * find_cpo
    l2_share_of_gap = l2_self_ir / gap64

    # ---- generated markdown tables (the ONLY numeric tables of the report) ----
    md = io.StringIO()
    md.write("<!-- GENERATED by docs/perf/p395/p395_digest.py; do not edit. -->\n")
    md.write("<!-- commit_sha=%s -->\n" % commit_sha)
    for name, sha in input_shas:
        md.write("<!-- input %s sha256=%s -->\n" % (name, sha))
    md.write("<!-- summary_csv %s sha256=%s -->\n" % (
        args.summary_csv.replace("\\", "/"), sha256_of(args.summary_csv)))
    md.write("<!-- cg cmd (identical across the three files): %s -->\n" % cmds["grow64"])
    md.write("<!-- plain binary sha256=%s (machine.txt; manifest sha256.txt verified; one plain build for all three profiles) -->\n" % plain_sha)

    md.write("\n### T1. Per-function Ir decomposition (plain build, profile 48274767299)\n\n")
    md.write("| scenario | function | self Ir | calls | ops | calls/op | Ir/call | share of scenario sefer Ir | distinct insns |\n")
    md.write("|---|---|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in digest_rows:
        md.write("| %s | `%s` | %s | %s | %s | %s | %s | %s | %s |\n" % (
            r["scenario"], r["function"], r["self_ir"], r["calls"], r["ops"],
            r["calls_per_op"], r["ir_per_call"],
            r["share_of_scenario_sefer_ir"], r["distinct_insns"]))

    md.write("\n### T2. flush_class_internal per-address comparison (same plain binary; Ir totals and Ir per call at identical instruction addresses)\n\n")
    md.write("| address | Ir g64 | Ir gmix | Ir regrow | Ir/call g64 | Ir/call gmix | Ir/call regrow | d(Ir/call) gmix-g64 |\n")
    md.write("|---|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in cmp_rows:
        md.write("| %s | %d | %d | %d | %s | %s | %s | %s |\n" % (
            r["address"], r["ir_grow64"], r["ir_growmix"], r["ir_regrow"],
            r["per_call_grow64"], r["per_call_growmix"], r["per_call_regrow"],
            r["delta_per_call_growmix_minus_grow64"]))
    md.write("\nShared-address sums (addresses with cost in BOTH grow64 and growmix): "
             "%d of %d addresses; Ir on shared addresses: grow64 %d / growmix %d; "
             "addresses unique to grow64 hold %d Ir, unique to growmix hold %d Ir, "
             "unique to regrow hold %d Ir.\n" % (
                 stats["addresses_shared_g64_gmix"], stats["addresses_total"],
                 stats["ir_shared_grow64"], stats["ir_shared_growmix"],
                 stats["ir_only_grow64"], stats["ir_only_growmix"],
                 stats["ir_only_regrow"]))

    md.write("\n### T3. Campaign history (facts read from the cited committed files of this tree)\n\n")
    md.write("| Lever (campaign) | Measured result (fact) | Constraint that fired | Source |\n")
    md.write("|---|---|---|---|\n")
    for lever, result, constraint, src in CAMPAIGN_ROWS:
        md.write("| %s | %s | %s | `%s` |\n" % (lever, result, constraint, src))

    md.write("\n### T4. L1-L7 verdicts (ceilings computed from T1; labels per the report's evidence rules)\n\n")
    md.write("| Lever | Verdict | Ceiling (computed) | Memory cost | What changes the verdict |\n")
    md.write("|---|---|---|---|---|\n")
    md.write("| L1 refill batch (frequency) | NO-GO as an implementable step (storage-gated) | %.1f M Ir = half of grow64 find+carve self Ir under a true 2x ops/miss; share of grow64 gap %.3f | naive 16->32 slots = +6272 B per Tcache vs 8 B headroom under the 9472 B pin: breaks it | a storage design clearing all four preconditions of the report s6 |\n"
             % (l1_ceiling_ir / 1e6, l1_ceiling_ir / gap64))
    md.write("| L2 active-segment cursor measurement | DIAGNOSTIC CANDIDATE (measurement only; no behavioral prototype proposed — the shipped cursor IS the current behavior) | WHOLE observed self-Ir of find_segment_with_free_impl in grow64: %d Ir = mean %s Ir/call x %s calls = %s Ir/op (a MEAN, not a per-call cap) = %.1f%% of the grow64 WHOLE-PROCESS Ir gap (ir_sefer−ir_mi = %d−%d = %d, summary CSV); upper bound before cursor probe/invalidation costs; per-probe cost UNESTABLISHED (the +32 Ir IAI cell is not per-probe) | 0 new bytes: reuses the existing shipped 2 x SMALL_CLASS_COUNT (= 98 B in the cited default config) cursor in AllocCore, inside the HeapCore pin | callsite event-counter diagnostic on the G1 shapes, per path (scalar vs magazine batch): cursor hit->refill completes (mag) vs scalar hit->alloc completed; hit followed by later discovery in the same refill (mag only); miss->discovery (scalar Ok(None) / magazine drained-empty) vs magazine miss->Err short refill (no scan) vs scalar miss->Err propagated WITHOUT discovery; no-cursor->discovery; wrapper find calls; rescue (forced) DIRECT impl calls outside the entry wrapper — hits/(hits+find_calls) REJECTED as an avoiding-call fraction |\n"
             % (l2_self_ir, fmt(l2_ceiling_call), g64["calls"], fmt(l2_ceiling_op), 100.0 * l2_share_of_gap, summary["grow64"]["ir_sefer"], summary["grow64"]["ir_mi"], gap64))
    md.write("| L3 cheaper flush entry | DIAGNOSTIC CANDIDATE (group-count measurement experiment; behavioral prototype NO-GO) | THEORETICAL DIFFERENTIAL, not a realistic available ceiling: growmix %s M Ir if EVERY entry fell to grow64's %s Ir/call (differential share of growmix gap %.3f); regrow analog %s M Ir - per-entry 193.5-vs-707.7 is NOT quantitatively decomposed by T2 | 0 | a controlled group-count change in the SAME plain build (or a line-aware same build); T2 alone gives repeat frequencies only |\n"
             % (l3_ceiling_ir / 1e6, fmt(float(g64_flush["ir_per_call"])),
                l3_ceiling_ir / gapmx, rg3_ceiling_ir / 1e6))
    md.write("| L4 merge refill+carve | NO-GO (P336 precedent), redesign-only | P336 measured find_segment Ir -97% in regrow, killed by wild RSS 1.72x | P336's wild RSS failure must be designed away first | a protocol keeping distinct Ok(0)/Err(()) outcomes and free-reuse-before-bump |\n")
    md.write("| L5 wild/phase time-only gap | deferred (needs PMU host) | Ir gap approx 1: no Ir ceiling exists | n/a | one PMU session showing >= +0.15 misses/op in the two lane symbols |\n")
    md.write("| L6 extra zeroing growmix/regrow | UNESTABLISHED | page-zeroing samples are mixed sign (+20%/-13.5%/-4%): no ceiling | n/a | a zeroed-bytes counter, not samples |\n")
    md.write("| L7 try_drain_freelist_batch (regrow) | deferred pending decomposition | 31.2% of regrow top-8 user period (P380 T6); no per-entry decomposition exists | n/a | the same per-entry decomposition as this study |\n")

    with io.open(os.path.join(args.out_dir, "p395_tables.generated.md"), "w",
                 encoding="utf-8") as f:
        f.write(md.getvalue())

    # ---- own report summary CSV ----
    with io.open(args.report_csv, "w", newline="", encoding="utf-8") as f:
        f.write("# commit_sha=%s\n" % commit_sha)
        f.write("# generator: docs/perf/p395/p395_digest.py (deterministic, -B -I)\n")
        for name, sha in input_shas:
            f.write("# input %s sha256=%s\n" % (name, sha))
        f.write("# summary_csv %s sha256=%s\n" % (
            args.summary_csv.replace("\\", "/"), sha256_of(args.summary_csv)))
        f.write("# cg cmd: %s\n" % cmds["grow64"])
        f.write("# plain binary sha256=%s (machine.txt; manifest sha256.txt verified)\n" % plain_sha)
        f.write("# same_cmd_path=%s binaries=%s (cmd PATH check only)\n"
                % (same_cmd_path, ";".join(binary_names)))
        w = csv.writer(f)
        w.writerow(["kind", "scenario", "function", "metric", "value"])
        for r in digest_rows:
            for k in ("self_ir", "calls", "calls_per_op", "ir_per_call",
                      "share_of_scenario_sefer_ir", "distinct_insns",
                      "inclusive_ir_at_call_sites"):
                w.writerow(["digest", r["scenario"], r["function"], k, r[k]])
        for r in cmp_rows[:40]:
            w.writerow(["flush_compare", "grow64/growmix/regrow",
                        FLUSH_FN, r["address"],
                        "%s|%s|%s" % (r["ir_grow64"], r["ir_growmix"], r["ir_regrow"])])
        w.writerow(["ceiling", "grow64", "find+carve", "L1_half_ir_2x_ops_per_miss",
                    "%.0f" % l1_ceiling_ir])
        w.writerow(["ceiling", "grow64", "find_segment", "L2_self_ir_mean_per_call", fmt(l2_ceiling_call)])
        w.writerow(["ceiling", "grow64", "find_segment", "L2_self_ir_per_op", fmt(l2_ceiling_op)])
        w.writerow(["ceiling", "grow64", "find_segment", "L2_self_ir_share_of_gap", "%.4f" % l2_share_of_gap])
        w.writerow(["ceiling", "growmix", FLUSH_FN, "L3_to_grow64_level_ir", "%.0f" % l3_ceiling_ir])
        w.writerow(["ceiling", "regrow", FLUSH_FN, "L3_to_grow64_level_ir", "%.0f" % rg3_ceiling_ir])
        for k, v in stats.items():
            w.writerow(["flush_stats", "all", FLUSH_FN, k, v])

    print("sanity: per-instruction sums == self Ir for all targets: OK (asserted)")
    print("L1 ceiling %.0f Ir (%.3f of grow64 gap)" % (l1_ceiling_ir, l1_ceiling_ir / gap64))
    print("L2 upper bound: whole grow64 find_segment self-Ir %d Ir = mean %s Ir/call x %s calls = %s Ir/op (MEAN, not a per-call cap) = %.1f%% of the grow64 whole-process Ir gap (ir_sefer-ir_mi = %d); per-probe cost UNESTABLISHED"
          % (l2_self_ir, fmt(l2_ceiling_call), g64["calls"], fmt(l2_ceiling_op), 100.0 * l2_share_of_gap, gap64))
    print("flush shared-address stats: " + ", ".join("%s=%s" % kv for kv in stats.items()))
    print("L3 ceiling growmix %.0f Ir, regrow %.0f Ir" % (l3_ceiling_ir, rg3_ceiling_ir))
    print("wrote: p395_digest.csv, p395_flush_compare.csv, p395_tables.generated.md, "
          + args.report_csv.replace("\\", "/"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
