#!/usr/bin/env python3
"""P319 slot driver — paired launch schedule for the primordial-hint lever.

Drives four measurement families against THREE arms:
  base  — Sefer built from the untouched tree (no LEVER319 line)
  lever — Sefer built with `docs/perf/p319/lever_g.patch` applied
  mi    — mimalloc, always launched from the BASE binary (g1/p313: runtime
          arm token; empty: dedicated `--mi-empty-bin` twin)

Families (raw JSONL, one record per launch, file order == launch order):
  g1     — `g1_wild_judge <scenario> <sefer|mi> <seed> <scale>`; scenarios
           wild, phase, grow64, growmix, large. ns_per_op, peak_rss,
           anon_huge_peak/anon_huge_end and checksum come from the judge.
  p313   — `p313_fault_probe <sefer|mi> <cell>`; ONE probe binary handles both
           runtime arms. Cells (source: examples/p313_fault_probe.rs manifest):
           z1m-warm, z1m-fresh, realloc-x1p25-1mib-copied(-warm),
           realloc-x2-4mib-copied(-warm).
  config — g1 config probe: ONE `g1_wild_judge grow1k sefer_pool 1 1` launch
           per Sefer tree state (base, lever) with a judge binary built with
           `production,internals,bench-internals,alloc-decommit` so that
           `thp_req` (compile constant WJ_THP, default 1) and `thp_res`
           (`AllocCore::dbg_huge_page_after_segments()`; the config path that
           PUBLISHES the process-wide threshold only exists under
           `alloc-decommit`, lifecycle_parts/lifecycle.rs `new_with_config_and_owner`)
           are ACTUAL counters, not literal zeros; with the new producer the
           `sefer`/`mi` arms print `thp_req=null, thp_res=null,
           thp_req_applies=false`, not literal zeros and not config
           evidence. Only the `sefer_pool` config arm applies the THP
           request: it prints `thp_req_applies=true` with numeric
           `thp_req`/`thp_res` — the config evidence.
  empty  — `p319_first_alloc` (runner-side example, p319_first_alloc.rs.txt):
           one small allocation then exit, 50 launches per arm via an
           INDEPENDENT ordinal schedule (not the 9-rep paired grid): 50
           process launches per arm, balanced by cycling the 6 arm
           permutations (8 full cycles = 48 triples, plus 2 remainder triples
           using permutation indices 0 and 3 — each arm lands in two DISTINCT
           positions across the extras, so per-arm position counts over all
           50 triples are exactly 16/17/17; no arm-position pair repeats
           within the extras). ru_maxrss and child wall time come from
           os.wait4.

ENFORCEMENT (hard errors, not advisory):
  - `--bin-manifest <file>` (sha256sum format) is REQUIRED: every binary's
    actual sha256 is computed before use and must match the manifest; every
    raw record carries `bin` (argv[0] basename, os.path.basename(cmd[0]))
    and `bin_sha256`.
  - every comparison uses ONLY the dedicated comparison binaries (nine in a
    full run: judge base/lever, probe base/lever, empty base/lever, the
    empty mi twin, config base/lever); the g1/p313 `mi` arm is the BASE
    comparison binary with the runtime arm token `mi`, never a separate
    build; the config binaries are never used as timing data.
  - the child's stdout schema is validated against the SOURCE shape (shared
    `p319_records.validate_stdout`) before any record is written: g1, p313
    and empty stdout must be EXACTLY ONE nonempty JSON line with the
    source-accurate fields; the config judge's additional RESULT diagnostic
    lines are preserved verbatim in the record but its single JSON line is
    parsed specifically and thp_req/thp_res are taken from it.
  - within each performance (family, cell, seed, rep, permutation) triple the
    child-reported `checksum` must be present and IDENTICAL across the three
    arms — a mismatch aborts the run with a diagnostic.
  - the performance schedule must be COMPLETE: every (cell, seed) × rep ×
    exactly the 6 permutations × 3 arms; a duplicate arm slot is an error.
  - the empty schedule must be COMPLETE: exactly `--empty-launches` (default
    50) launches per arm, each with its observable ordinal/perm position.
  - all `--*-bin` paths must be ABSOLUTE (they are passed to posix_spawn
    verbatim as argv[0]).

usage:
  p319_slot_driver.py --out raw.jsonl --bin-manifest bin.sha256 \
      --judge-bin B --judge-lever-bin B --probe-bin B --probe-lever-bin B \
      --empty-bin B --empty-lever-bin B --mi-empty-bin B \
      --config-bin B --config-lever-bin B \
      [--reps 9] [--empty-launches 50] [--seeds 1] [--scale 1]
"""
import argparse
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p319_records import (ARMS, PERMUTATIONS,
                          assert_record_contract, build_record, dumps,
                          empty_perm_schedule, load_manifest, sha256_file,
                          validate_stdout, validate_thp_evidence)

G1_SCENARIOS = ["wild", "phase", "grow64", "growmix", "large"]

P313_CELLS = [
    "z1m-warm",
    "z1m-fresh",
    "realloc-x1p25-1mib-copied",
    "realloc-x1p25-1mib-copied-warm",
    "realloc-x2-4mib-copied",
    "realloc-x2-4mib-copied-warm",
]

EMPTY_LAUNCHES_DEFAULT = 50


class DriverError(RuntimeError):
    pass


def child_checksum(family, stdout):
    """Return the workload checksum for a TIMING child. The stdout schema was
    ALREADY validated (via the shared p319_records.validate_stdout) inside
    spawn, BEFORE the record was written; this only extracts the checksum.
    g1 and p313 stdout are exactly ONE nonempty JSON line; empty also one
    line (no checksum); the config judge is handled in config_probe (it
    legitimately has extra RESULT diagnostic lines)."""
    j, _, _ = validate_stdout(family, stdout)
    if family in ("g1", "p313"):
        return j.get("checksum")
    return None  # empty: no workload checksum


def spawn(cmd, arm, family, cell, rep, perm, pos, bin_path, bin_sha, out):
    """Launch one child via posix_spawn (cmd[0] is the ABSOLUTE binary path),
    reap with wait4, append one record via the shared builder."""
    with tempfile.TemporaryFile("w+", encoding="utf-8") as cap:
        t0 = time.perf_counter_ns()
        pid = os.posix_spawn(
            cmd[0], [cmd[0]] + cmd[1:], os.environ,
            file_actions=[(os.POSIX_SPAWN_DUP2, cap.fileno(), 1)],
        )
        _, status, ru = os.wait4(pid, 0)
        wall_ns = time.perf_counter_ns() - t0
        cap.seek(0)
        child_stdout = cap.read().strip()
    rec = build_record(family, arm, cell, rep, perm, pos, bin_path, bin_sha,
                       wall_ns, status, ru=ru, child_stdout=child_stdout,
                       # New schema: g1/p313/empty consume NO THP evidence —
                       # applies false (wrapper records flagged false) with
                       # EXPLICIT outer thp_req/thp_res JSON null (null is
                       # only legal when the flag is false). validate_stdout
                       # below also rejects a PRESENT null stdout flag.
                       extra={"thp_req_applies": False,
                              "thp_req": None, "thp_res": None})
    if status != 0:
        raise DriverError(
            f"{family} {cell} rep{rep} perm{perm} {arm}: child exited with "
            f"wait4 status {status} (output rejected)")
    # Schema + record-contract validation happen BEFORE the record is
    # written: g1, p313 and empty stdout must be EXACTLY ONE nonempty JSON
    # line with the source-accurate fields (the config judge is validated in
    # config_probe the same way), and argv0/bin/bin_sha256 must satisfy the
    # record contract. Malformed evidence is never recorded.
    if family in ("g1", "p313", "empty"):
        validate_stdout(family, rec["child_stdout"])
        validate_thp_evidence(family, rec["thp_req_applies"], None, None)
    assert_record_contract(rec)
    out.write(dumps(rec) + "\n")
    out.flush()
    return rec


def resolve_bin(arm, base, lever, mi, manifest):
    """Pick the ABSOLUTE binary for an arm and enforce its manifest sha256."""
    if arm == "mi":
        if mi is None:
            raise DriverError("mi arm requires an explicit --mi-*-bin path")
        bin_ = mi
    else:
        bin_ = base if arm == "base" else lever
    if bin_ is None:
        raise DriverError(f"missing binary path for arm {arm}")
    bin_ = os.path.abspath(bin_)
    actual = sha256_file(bin_)
    key = os.path.basename(bin_)
    expected = manifest.get(key)
    if expected is None:
        raise DriverError(f"{bin_} not present in --bin-manifest")
    if actual != expected:
        raise DriverError(
            f"sha256 mismatch for {bin_}: manifest {expected} != actual {actual}")
    return bin_, actual


def performance(out, family, cells, launch_one, reps, manifest, paths):
    """9-rep paired grid: 6 permutations × 3 arms per (cell, seed, rep),
    checksum equality enforced across arms within every permutation triple."""
    seen = set()
    for rep in range(1, reps + 1):
        for cell, seeds in cells:
            for seed in seeds:
                for perm_idx, perm in enumerate(PERMUTATIONS):
                    key = (family, cell, seed, rep, perm_idx)
                    if key in seen:
                        raise DriverError(f"duplicate schedule slot {key}")
                    seen.add(key)
                    checksums = []
                    for pos, arm in enumerate(perm):
                        bin_, sha = resolve_bin(arm, *paths, manifest=manifest)
                        rec = spawn(launch_one(bin_, arm, cell, seed),
                                    arm, family, f"{cell}@{seed}" if family == "g1"
                                    else cell,
                                    rep, perm_idx, pos, bin_, sha, out)
                        cs = child_checksum(family, rec["child_stdout"])
                        if cs is None:
                            raise DriverError(
                                f"{family} {cell}@{seed} rep{rep} perm{perm_idx} "
                                f"{arm}: missing child checksum")
                        checksums.append(cs)
                    if len(set(checksums)) != 1:
                        raise DriverError(
                            f"checksum mismatch across arms for {key}: {checksums}")
        print(f"rep {rep} done: {family}", file=sys.stderr)


def empty_cell(out, launches, manifest, paths):
    """Independent ordinal schedule: `launches` triples (each triple = all 3
    arms once), cycled over the 6 permutations (shared `empty_perm_schedule`);
    remainder triples use EMPTY_EXTRA_PERMS (0, 3, 4 — see p319_records) so
    no arm-position pair repeats within the extras. Every arm gets exactly
    `launches` process launches, and for the default 50 the per-arm position
    counts must be exactly {16, 17, 17}."""
    order = empty_perm_schedule(launches)
    counts = {a: 0 for a in ARMS}
    pos_counts = {a: {0: 0, 1: 0, 2: 0} for a in ARMS}
    extra = order[(launches // 6) * 6:]
    extra_pairs = [(arm, pos) for p in extra
                   for pos, arm in enumerate(PERMUTATIONS[p])]
    if len(set(extra_pairs)) != len(extra_pairs):
        raise DriverError(
            f"empty remainder schedule repeats an arm-position pair: "
            f"perms={extra}")
    for t, pidx in enumerate(order):
        perm = PERMUTATIONS[pidx]
        for pos, arm in enumerate(perm):
            bin_, sha = resolve_bin(arm, *paths, manifest=manifest)
            spawn([bin_], arm, "empty", "empty", t, pidx, pos, bin_, sha, out)
            counts[arm] += 1
            pos_counts[arm][pos] += 1
    for arm, n in counts.items():
        if n != launches:
            raise DriverError(f"empty arm {arm}: {n} launches != {launches}")
    if launches == EMPTY_LAUNCHES_DEFAULT:
        for arm, pc in pos_counts.items():
            if sorted(pc.values()) != [16, 17, 17]:
                raise DriverError(
                    f"empty arm {arm}: unbalanced position counts "
                    f"{dict(pc)} != {{16, 17, 17}} over {launches} triples")
    print(f"empty done: {counts}", file=sys.stderr)


def config_probe(out, manifest, base, lever):
    """One `g1_wild_judge grow1k sefer_pool 1 1` launch per Sefer tree state.
    thp_req (build-time WJ_THP constant) and thp_res (resolved, read back via
    dbg_huge_page_after_segments — only meaningful on the sefer_pool arm)
    are the requested/resolved config oracle evidence. mi has no Sefer
    counters and is excluded by design."""
    for arm, bin_ in (("base", base), ("lever", lever)):
        if bin_ is None:
            raise DriverError(f"config family needs the {arm} judge binary")
        bin_ = os.path.abspath(bin_)
        sha = sha256_file(bin_)
        expected = manifest.get(os.path.basename(bin_))
        if expected != sha:
            raise DriverError(f"config {arm} sha mismatch vs manifest")
        with tempfile.TemporaryFile("w+", encoding="utf-8") as cap:
            pid = os.posix_spawn(
                bin_, [bin_, "grow1k", "sefer_pool", "1", "1"], os.environ,
                file_actions=[(os.POSIX_SPAWN_DUP2, cap.fileno(), 1)])
            _, status, ru = os.wait4(pid, 0)
            cap.seek(0)
            stdout = cap.read().strip()
        if status != 0:
            raise DriverError(
                f"config {arm}: judge exited with wait4 status {status} "
                f"(output rejected)")
        # Schema validation: the config judge prints RESULT diagnostic lines
        # plus exactly one JSON line; ALL actual lines are preserved in the
        # record, but the JSON line is parsed specifically and thp_req/
        # thp_res come from IT (never from a regex over prose).
        j, req, res = validate_stdout("config", stdout)
        # Zero-trust, fail-closed: the CURRENT producer emits the new schema
        # only — the child stdout MUST carry thp_req_applies == True (the
        # only P319 path that actually runs sefer_pool). A legacy child
        # (flag ABSENT) would force the driver to write an outer
        # applies=true NEW-schema record over a LEGACY child (record/JSON
        # schema drift, and the req/res equality would only be checked via
        # the outer copy) — rejected here instead. validate_stdout already
        # enforces strict True and non-negative integer req/res on the raw
        # values before any int() conversion.
        if "thp_req_applies" not in j:
            raise DriverError(
                f"config {arm}: child stdout carries NO thp_req_applies "
                f"flag (legacy schema child) — the current config judge "
                f"must emit thp_req_applies=true; refusing to write an "
                f"outer applies=true record over a legacy child "
                f"(fail-closed schema-drift rejection)")
        validate_thp_evidence("config", True, req, res)
        req_i, res_i = int(req), int(res)
        # New-schema THP evidence: config is the ONLY P319 family that
        # actually runs sefer_pool and uses WJ_THP — applies true, equal
        # non-negative req/res (O2 oracle req=res=1 is unchanged). The
        # record/child-JSON agreement check for `thp_req_applies` is done
        # in the reducer's O2 (outer true must match the child stdout flag
        # true; outer legacy absence must match a legacy child — schema
        # drift is flagged, never accepted). The raw req/res were already
        # validated pre-conversion above; the int record fields repeat the
        # (now proven integral) evidence.
        validate_thp_evidence("config", True, req_i, res_i)
        rec = build_record(
            "config", arm, "config-probe", 1, 0, 0, bin_, sha, 0, status,
            ru=ru, child_stdout=stdout,
            extra={"thp_req_applies": True,
                   "thp_req": req_i, "thp_res": res_i})
        assert_record_contract(rec)
        out.write(dumps(rec) + "\n")
        out.flush()
    print("config probe done", file=sys.stderr)


def assert_nine_distinct(manifest, paths_by_name):
    """All NINE comparison binaries must be pairwise DISTINCT by actual
    sha256 (each is re-hashed here, not trusted from the manifest). This is
    also the driver-side guard that the config binaries — which share the
    same example source family — can never alias a timing binary: any hash
    collision aborts the run before the first launch."""
    seen = {}
    for name, path in paths_by_name.items():
        if path is None:
            raise DriverError(f"missing binary path for {name}")
        p = os.path.abspath(path)
        sha = sha256_file(p)
        expected = manifest.get(os.path.basename(p))
        if expected != sha:
            raise DriverError(
                f"{name}: sha256 mismatch vs --bin-manifest for {p} "
                f"(manifest {expected} != actual {sha})")
        if sha in seen:
            raise DriverError(
                f"binary hash collision: {name} ({p}) == {seen[sha]}")
        seen[sha] = f"{name} ({p})"
    if len(seen) != 9:
        raise DriverError(
            f"expected 9 distinct comparison binaries, got {len(seen)}")
    print("nine comparison binaries verified pairwise distinct",
          file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--bin-manifest", required=True,
                    help="sha256sum-format file for ALL binaries")
    ap.add_argument("--judge-bin", required=True)
    ap.add_argument("--judge-lever-bin", required=True)
    ap.add_argument("--probe-bin", required=True)
    ap.add_argument("--probe-lever-bin", required=True)
    ap.add_argument("--empty-bin", required=True)
    ap.add_argument("--empty-lever-bin", required=True)
    ap.add_argument("--mi-empty-bin", required=True)
    ap.add_argument("--config-bin", required=True)
    ap.add_argument("--config-lever-bin", required=True)
    ap.add_argument("--reps", type=int, default=9)
    ap.add_argument("--empty-launches", type=int, default=EMPTY_LAUNCHES_DEFAULT)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1])
    ap.add_argument("--scale", type=int, default=1)
    args = ap.parse_args()

    if args.reps < 9:
        print("p319_slot_driver: --reps below 9 weakens the paired design; "
              "refusing", file=sys.stderr)
        return 2
    manifest = load_manifest(args.bin_manifest)

    try:
        assert_nine_distinct(manifest, {
            "judge_base": args.judge_bin, "judge_lever": args.judge_lever_bin,
            "probe_base": args.probe_bin, "probe_lever": args.probe_lever_bin,
            "empty_base": args.empty_bin, "empty_lever": args.empty_lever_bin,
            "empty_mi": args.mi_empty_bin,
            "config_base": args.config_bin,
            "config_lever": args.config_lever_bin,
        })
        with open(args.out, "a", encoding="utf-8", buffering=1) as out:
            config_probe(out, manifest, args.config_bin, args.config_lever_bin)
            paths = (args.judge_bin, args.judge_lever_bin, args.judge_bin)
            performance(
                out, "g1",
                [(sc, [str(s) for s in args.seeds]) for sc in G1_SCENARIOS],
                lambda b, arm, cell, seed: [
                    b, cell,
                    {"base": "sefer", "lever": "sefer", "mi": "mi"}[arm],
                    seed, str(args.scale)],
                args.reps, manifest, paths)
            paths = (args.probe_bin, args.probe_lever_bin, args.probe_bin)
            performance(
                out, "p313", [(c, [""]) for c in P313_CELLS],
                lambda b, arm, cell, seed: [
                    b, {"base": "sefer", "lever": "sefer",
                        "mi": "mi"}[arm], cell],
                args.reps, manifest, paths)
            paths = (args.empty_bin, args.empty_lever_bin, args.mi_empty_bin)
            empty_cell(out, args.empty_launches, manifest, paths)
    except DriverError as e:
        print(f"p319_slot_driver: ENFORCEMENT FAILURE: {e}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
