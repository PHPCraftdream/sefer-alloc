"""P316 reducer selftest: synthetic 320-record fixture builder + negative
controls. Split out of p316_reducer.py (project <=1000-line rule) and loaded
by it via importlib from the reducer's directory, so `python3 -I
p316_reducer.py --selftest` works (-I never adds the script dir to
sys.path). Fixture data objects carry smaps_errors=0 everywhere; a
negative control sets smaps_errors=1 on a required snapshot cell.
Cargo-free, stdlib-only. Reducer symbols (constants, report and
pipeline functions) are INJECTED into this module's globals by the loader
right after exec_module and BEFORE selftest() runs; nothing here touches
them at import time."""
import copy
import gzip
import json
import os
import tempfile
from operator import setitem


class _Lcg:
    """Tiny deterministic LCG for fixture values (stdlib only)."""
    def __init__(self, seed=12345):
        self.s = seed & 0xFFFFFFFF
    def next(self):
        self.s = (1103515245 * self.s + 12345) & 0x7FFFFFFF
        return self.s

# Real-form sysfs readback lines: the ACTIVE token is the one in brackets.
FIXTURE_RAW = {"madvise": "always [madvise] never\n",
               "always": "madvise [always] never\n"}

def _fixture_machine(sha="ab" * 32):
    """machine.txt text exactly as the driver writes it: identity block +
    the madvise mode block (requested first) + the always mode block."""
    driver = _get_driver()
    lines = driver.machine_identity_lines("fixture-host", "fixture-commit", "fixture-rustc", "fixture-cpu", sha)
    for mode in MODES:
        lines += driver.machine_mode_lines(mode, FIXTURE_RAW[mode], mode, False)
    return "\n".join(lines) + "\n"

def _smaps_fixture(advised):
    """Rust-agent-schema snapshot for a required cell (rep 1 wild/phase)."""
    return {"version": 1, "anon_huge_pages_total_kib": advised >> 10,
            "rss_total_kib": 262144, "vma_count": 42,
            "top_vmas": [["7f0000000000-7f0001000000", 262144, 204800, advised >> 10],
                         ["7f0001000000-7f0001010000", 1024, 512, 0]]}

def build_fixture(sha="ab" * 32):
    """Build a fully valid 320-record fixture using ONLY the driver's
    documented build_record API (one call per record; ABSOLUTE argv[0] path;
    raw stdout = the exact JSON line the fixture binary would print, so
    build_record's own validation runs on every fixture record; first half
    madvise, second half always; slot_pos GLOBAL across both mode blocks —
    the driver's per-invocation local 4*g+pos is rebased via
    g = inv*GROUPS_PER_MODE + g_local). Activation-oracle cells (both THP
    arms on `large`, sefer_thp2 on `wild`) carry advised_bytes_delta > 0;
    smaps_snapshot present ONLY on required cells, absent elsewhere."""
    driver = _get_driver()
    if driver.WILLIAMS_SQUARE != WILLIAMS:
        raise SystemExit("driver Williams square must match the reducer's independent recompute")
    if driver.WILLIAMS_SQUARES[1] != WILLIAMS2:
        raise SystemExit("driver second (row-permuted) square must match the reducer's independent SEED=1 recompute")
    argv0 = os.path.abspath("g1_wild_judge" + (".exe" if os.name == "nt" else ""))
    rng, recs = _Lcg(), []
    for inv in range(len(MODES)):
        mode = MODES[inv]
        raw = FIXTURE_RAW[mode]
        for si, scenario in enumerate(SCENARIOS):
            for rep in range(1, REPS + 1):
                g_local = si * REPS + (rep - 1)
                g = inv * GROUPS_PER_MODE + g_local
                row = driver.williams_row(g_local)
                order = ",".join(ARMS[k] for k in row)
                checksum = 1000000 + g
                for pos, arm_idx in enumerate(row):
                    arm = ARMS[arm_idx]
                    nspo = 100.0 + (rng.next() % 2000) / 1000.0
                    advised, tc = 0, None
                    if arm in THP_ARM_MIN_BYTES:
                        advised = 1 << 20 if (scenario == "large"
                                              or (scenario == "wild" and arm == "sefer_thp2")) else 0
                        tup = {"mode": "Always", "min_bytes": THP_ARM_MIN_BYTES[arm],
                               "budget_bytes": 0, "gradient": "CAUTIOUS",
                               "extent": "PayloadPrefix", "origins": "Both"}
                        tc = {"requested": dict(tup), "resolved": dict(tup),
                              "process": dict(tup), "config_conflicts_delta": 0,
                              "tuple_conflicts_delta": 0,
                              "advised_bytes_delta": advised, "charged_bytes_delta": 0}
                    d = {"scenario": scenario, "arm": arm, "seed": SEED, "scale": SCALE,
                         "ops": 12345, "ns_per_op": nspo,
                         "peak_rss": 268435456 + (rng.next() % 4096), "end_rss": 4096,
                         "checksum": checksum, "pool_req": 1024, "pool_res": 0,
                         "thp_req": 1, "thp_res": 0, "thp_hinted": 0,
                         "anon_huge_peak": advised, "anon_huge_end": 0,
                         "user_ms": 700, "kernel_ms": 100, "faults": 50000,
                         "smaps_errors": 0}
                    if tc is not None:
                        d["thp_config"] = tc
                    smaps = (_smaps_fixture(advised) if (rep == SMAPS_REQUIRED_REP
                             and scenario in SMAPS_REQUIRED_SCENARIOS) else None)
                    rec = driver.build_record(
                        argv=[argv0, scenario, arm, str(SEED), str(SCALE)],
                        stdout=json.dumps(d) + "\n", requested_mode=mode,
                        actual_mode=mode, sysfs_raw=raw, scenario=scenario, rep=rep,
                        arm=arm, pos=pos, slot_pos=4 * g + pos, order=order,
                        bin_sha256=sha, exit_code=0,
                        rusage={"utime_s": 0.7, "stime_s": 0.1, "minflt": 50000,
                                "maxrss_kb": 262144},
                        smaps_snapshot=smaps)
                    # Post-launch readback fields the driver attaches after
                    # make_record (make_record/build_record don't set them):
                    # stable run — after read identical to the before read.
                    rec["sysfs_before_raw"] = raw
                    rec["sysfs_before_mode"] = mode
                    rec["sysfs_after_raw"] = raw
                    rec["sysfs_after_mode"] = mode
                    recs.append(rec)
    return recs, _fixture_machine(sha)

def _run_pipeline(recs, machine_text):
    """Validate a fixture through the same path as a real run (temp files)."""
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw.jsonl.gz")
        with gzip.open(raw, "wt", encoding="utf8") as f:
            for r in recs:
                f.write(json.dumps(r) + "\n")
        mp = os.path.join(td, "machine.txt")
        with open(mp, "w", encoding="utf8") as f:
            f.write(machine_text)
        results = reduce_records(parse_jsonl_gz(raw), parse_identity(mp))
    return results

def _expect_reject(fn, name, failures):
    try:
        fn()
    except (AssertionError, SystemExit) as e:
        print(f"  selftest: rejected {name}: {str(e)[:110]}")
        return
    failures.append(name)
    print(f"  selftest: FAIL — {name} was NOT rejected")

def _sync_stdout(records, only=None):
    """Re-sync `stdout` with `data` after a fixture mutation: deep-copied
    records keep their nested `data` live but `stdout` stays stale, so an
    unsynced control would be rejected by the generic "parsed stdout !=
    nested data" check instead of the oracle/schema it exercises. `only` is
    a sequence of indices (default: all records)."""
    for i in range(len(records)) if only is None else only:
        records[i]["stdout"] = json.dumps(records[i]["data"]) + "\n"

# `THP <key> <mode>:` line prefixes of one machine.txt mode block.
_BLOCK_KEYS = tuple(f"THP {k} {{}}:" for k in ("requested", "read", "actual", "mismatch"))

def _dup_machine_block(machine, mode):
    return "".join(l + "\n" for l in machine.splitlines() if l.startswith(tuple(k.format(mode) for k in _BLOCK_KEYS)))

def _drop_machine_block(machine, mode):
    return "\n".join(l for l in machine.splitlines() if not l.startswith( tuple(k.format(mode) for k in _BLOCK_KEYS))) + "\n"

def _patch_first(pred, mut):
    """Mutator applying `mut` to the FIRST record matching `pred`; returns
    its index for stdout re-sync."""
    def f(r):
        for j, x in enumerate(r):
            if pred(x):
                mut(x)
                return j
    return f

def _is_thp2(x):
    return x["arm"] == "sefer_thp2"

def _all_tuples(x, f):
    """Apply `f` to requested, resolved and process alike, so a mutation keeps the three tuples equal and
    only the extent/origins/key-set checks (not requested != resolved) can reject it."""
    for kk in ("requested", "resolved", "process"):
        f(x["data"]["thp_config"][kk])

def selftest():
    """Fixture + negative controls; every mutation must be rejected."""
    failures = []
    recs, machine = build_fixture()
    print("p316_reducer --selftest: validating the clean 320-record fixture…")
    results = _run_pipeline(recs, machine)
    id_ = {"host": "fixture-host", "commit": "fixture-commit", "compiler": "fixture-rustc",
           "cpu": "fixture-cpu", "sha256": "ab" * 32, "active_madvise": "madvise",
           "raw_madvise": FIXTURE_RAW["madvise"], "active_always": "always",
           "raw_always": FIXTURE_RAW["always"]}
    md, csv = report_md(results, id_), report_csv(results)
    if "sefer_thp2/sefer" not in md or "time_ratio" not in csv or "thp_bytes_median" not in csv:
        raise SystemExit("selftest: report/csv content missing")
    # Smaps report section must appear with exactly one row per
    # (mode, scenario, arm) of the required cells, and the CSV must carry
    # the smaps sum/count + top_vma rows.
    n_smaps_md = sum(1 for l in md.splitlines()
                     if l.startswith("| ") and "| wild |" in l
                     and l.count("|") == 9 and "Rss" in l)
    n_smaps_md += sum(1 for l in md.splitlines()
                      if l.startswith("| ") and "| phase |" in l
                      and l.count("|") == 9 and "Rss" in l)
    if n_smaps_md != len(MODES) * len(SMAPS_REQUIRED_SCENARIOS) * len(ARMS):
        raise SystemExit("selftest: smaps report table rows missing "
                         f"({n_smaps_md} rows)")
    if ("Smaps snapshots" not in md
            or "anon_huge_pages_total_kib" not in md
            or "7f0000000000-7f0001000000: Rss 204800, AnonHuge " not in md):
        raise SystemExit("selftest: smaps top_vmas rendering missing")
    if "smaps_snapshot" not in csv or "smaps_top_vma" not in csv:
        raise SystemExit("selftest: smaps csv rows missing")
    n_smaps_csv = sum(1 for l in csv.splitlines() if l.startswith("smaps_snapshot,"))
    if n_smaps_csv != len(MODES) * len(SMAPS_REQUIRED_SCENARIOS) * len(ARMS) * 4:
        raise SystemExit("selftest: smaps csv sum/count rows missing")
    # Positive oracle coverage: the fixture must satisfy the activation
    # oracle in every required (scenario, arm) cell and carry the deliberate
    # negative control (`wild` + `sefer_thp4` has NO guaranteed >= 4 MiB
    # block, so advised stays 0 there and the oracle must NOT reject).
    for rr in recs:
        if rr["arm"] in ACTIVATION_ARMS.get(rr["scenario"], ()) and rr["data"]["thp_config"]["advised_bytes_delta"] <= 0:
            raise SystemExit("selftest: activation cell not advised-positive")
    if not all(rr["data"]["thp_config"]["advised_bytes_delta"] == 0 for rr in recs if rr["scenario"] == "wild" and rr["arm"] == "sefer_thp4"):
        raise SystemExit("selftest: wild/sefer_thp4 negative control broken")
    # Positive smaps coverage: snapshots present exactly on the required
    # cells (absent on all non-target cells) with the Rust-agent schema.
    for rr in recs:
        required = rr["rep"] == SMAPS_REQUIRED_REP and rr["scenario"] in SMAPS_REQUIRED_SCENARIOS
        if required != ("smaps_snapshot" in rr):
            raise SystemExit("selftest: smaps_snapshot presence mismatch")
        snap = rr.get("smaps_snapshot")
        if snap is not None and (snap.get("version") != 1 or not snap.get("top_vmas")
                                 or any(e[2] <= 0 for e in snap["top_vmas"]) or len(snap["top_vmas"]) > SMAPS_TOP_VMAS_MAX):
            raise SystemExit("selftest: fixture smaps_snapshot malformed")
    print(f"  clean fixture ok: {len(results['ratios'])} ratio rows, " f"{len(results['medians'])} median rows, {len(results['rss_ratios'])} rss rows; " f"report {len(md)} B, csv {len(csv)} B")

    # Positive compatibility coverage: legacy four-key tuples, current
    # six-key tuples (the clean fixture), and optional policy_version.
    old_recs = copy.deepcopy(recs)
    for x in old_recs:
        tc = x["data"].get("thp_config")
        if tc is not None:
            for key in ("requested", "resolved", "process"):
                tc[key].pop("extent", None)
                tc[key].pop("origins", None)
    for x in old_recs:
        if "thp_config" in x["data"]:
            x["stdout"] = json.dumps(x["data"]) + "\n"
    _run_pipeline(old_recs, machine)
    versioned = copy.deepcopy(recs)
    for x in versioned:
        if "thp_config" in x["data"]:
            x["data"]["thp_config"]["policy_version"] = 1
            x["stdout"] = json.dumps(x["data"]) + "\n"
    _run_pipeline(versioned, machine)

    # Positive compatibility coverage (NEW schema): appended thp_req_applies
    # flag — every actual P316 timing arm (sefer/sefer_thp2/sefer_thp4/mi)
    # is NOT sefer_pool, so all rows carry applies=false with null req/res.
    # Legacy fixture (flag absent) above stays valid; applies=true is
    # IMPOSSIBLE for every P316 arm (no sefer_pool exists in the judge grid)
    # and must be REJECTED — covered by the driver-side negative controls
    # below and the pipeline control (`driver: applies=true rejected`).
    def _to_new_thp_fields(x):
        d = x["data"]
        d["thp_req"], d["thp_res"], d["thp_req_applies"] = None, None, False
    new_recs = copy.deepcopy(recs)
    for x in new_recs:
        _to_new_thp_fields(x)
        x["stdout"] = json.dumps(x["data"]) + "\n"
    _run_pipeline(new_recs, machine)
    # And an explicit PRESENT-null flag (thp_req_applies: null) must be
    # rejected too — distinct from the flag being absent (legacy schema).
    null_flag_recs = copy.deepcopy(recs)
    for x in null_flag_recs:
        x["data"]["thp_req"], x["data"]["thp_res"] = None, None
        x["data"]["thp_req_applies"] = None
        x["stdout"] = json.dumps(x["data"]) + "\n"

    def _null_flag_pipeline():
        _run_pipeline(null_flag_recs, machine)

    # Driver-side validator (`validate_child`) on the same formats: legacy four-key, six-key, six-key + policy_version
    # must pass; the all-tuples mutations below must be rejected by it as well.
    driver = _get_driver()
    base_child = next(x for x in recs if _is_thp2(x) and x["scenario"] == "large")

    def drv(mut):
        def run():
            x = copy.deepcopy(base_child)
            mut(x)
            x["stdout"] = json.dumps(x["data"]) + "\n"
            driver.validate_child(x, "selftest")
        return run

    def drv_legacy(x):
        _all_tuples(x, lambda t: (t.pop("extent"), t.pop("origins")))

    def drv_versioned(x):
        setitem(x["data"]["thp_config"], "policy_version", 7)

    for name, mut in (("six-key", lambda x: None), ("legacy four-key", drv_legacy), ("policy_version", drv_versioned)):
        drv(mut)()
        print(f"  driver validate_child accepts {name}")
    driver_controls = (
        ("driver: extent wrong", drv(lambda x: _all_tuples(x, lambda t: setitem(t, "extent", "WholeBlock")))),
        ("driver: origins wrong", drv(lambda x: _all_tuples(x, lambda t: setitem(t, "origins", "AllocOnly")))),
        ("driver: extent missing", drv(lambda x: _all_tuples(x, lambda t: t.pop("extent")))),
        ("driver: unknown tuple key", drv(lambda x: _all_tuples(x, lambda t: setitem(t, "unexpected", 1)))),
        ("driver: unknown thp_config key", drv(lambda x: setitem(x["data"]["thp_config"], "unexpected", 1))),
        ("driver: policy_version bool", drv(lambda x: setitem(x["data"]["thp_config"], "policy_version", True))),
        ("driver: policy_version negative", drv(lambda x: setitem(x["data"]["thp_config"], "policy_version", -1))),
        ("driver: policy_version fractional", drv(lambda x: setitem(x["data"]["thp_config"], "policy_version", 1.5))),
        # New-schema thp_req_applies controls (base_child is sefer_thp2,
        # legacy numeric req/res; the mutations must each fail closed).
        ("driver: thp_req_applies non-bool", drv(lambda x: setitem(x["data"], "thp_req_applies", 1))),
        ("driver: applies=false with numeric req/res", drv(lambda x: setitem(x["data"], "thp_req_applies", False))),
        ("driver: applies=false with thp_req key missing", drv(lambda x: (setitem(x["data"], "thp_req_applies", False), x["data"].pop("thp_req")))),
        ("driver: applies=false with thp_res key missing", drv(lambda x: (setitem(x["data"], "thp_req_applies", False), x["data"].pop("thp_res")))),
        # P316 arms are never sefer_pool: applies=true is IMPOSSIBLE and
        # must be rejected outright (with equal integer req/res or not).
        ("driver: applies=true rejected (equal ints)", drv(lambda x: (setitem(x["data"], "thp_req_applies", True), setitem(x["data"], "thp_req", 2097152), setitem(x["data"], "thp_res", 2097152)))),
        ("driver: applies=true rejected (null req)", drv(lambda x: (setitem(x["data"], "thp_req_applies", True), setitem(x["data"], "thp_req", None)))),
        ("driver: applies=true rejected (null res)", drv(lambda x: (setitem(x["data"], "thp_req_applies", True), setitem(x["data"], "thp_res", None)))),
        ("driver: explicit null flag rejected", drv(lambda x: (setitem(x["data"], "thp_req_applies", None), setitem(x["data"], "thp_req", None), setitem(x["data"], "thp_res", None)))),
        ("driver: legacy null thp_res", drv(lambda x: setitem(x["data"], "thp_res", None))),
    )

    # ── negative controls: every mutation below must be REJECTED ──
    def mut_records(f):
        """Deep-copy the fixture, apply f (which may return the index of the
        mutated record so its stdout can be re-synced with data), and run the
        pipeline — must raise."""
        def run():
            r = copy.deepcopy(recs)
            idx = f(r)
            if idx is not None:
                _sync_stdout(r, (idx,))
            _run_pipeline(r, machine)
        return run
    def mut_machine(f):
        def run():
            _run_pipeline(recs, f(machine))
        return run
    first = _patch_first
    def williams_imbalance(r):
        # Duplicate the rep-1 group of (madvise, wild) into the rep-2 slots
        # (relabeled rep 2, global slot_pos fixed): every record stays
        # individually consistent, but the (mode, scenario) cell now uses one
        # Williams row three times and another once — the aggregate balance
        # check must reject the imbalance.
        g1 = [j for j, x in enumerate(r) if x["mode"] == "madvise"
              and x["scenario"] == "wild" and x["rep"] == 1]
        g2 = [j for j, x in enumerate(r) if x["mode"] == "madvise"
              and x["scenario"] == "wild" and x["rep"] == 2]
        if len(g1) != 4 or len(g2) != 4:
            raise SystemExit("selftest: fixture group layout unexpected")
        for src, dst in zip(g1, g2):
            dup = copy.deepcopy(r[src])
            dup["rep"], dup["slot_pos"] = 2, r[dst]["slot_pos"]
            r[dst] = dup
    def drop_smaps(r):
        # Drop the snapshot from ONE required rep-1 wild cell.
        for x in r:
            if x["rep"] == SMAPS_REQUIRED_REP and x["scenario"] == "wild":
                del x["smaps_snapshot"]
                return
    def bad_smaps(r):
        # Present-but-invalid snapshot: SMAPS_TOP_VMAS_MAX + 1 top_vmas
        # entries with a zero rss_kib — bounded-schema violation.
        for x in r:
            if "smaps_snapshot" in x:
                x["smaps_snapshot"]["top_vmas"] = [
                    ["7f00-7f01", 1024, 0 if j == 0 else 512, 0]
                    for j in range(SMAPS_TOP_VMAS_MAX + 1)]
                return
    def smaps_peak_gap(r):
        # Inflated snapshot total on ONE required cell: +1024 KiB (1 MiB)
        # exceeds the 64 KiB snapshot-vs-anon_huge_peak tolerance. `data`
        # (and therefore stdout) is left untouched — the disagreement alone
        # must be rejected.
        for x in r:
            if "smaps_snapshot" in x:
                x["smaps_snapshot"]["anon_huge_pages_total_kib"] += 1024
                return
    def corrupted_report_check():
        """Exercise the REAL --check byte-compare path: corrupted report
        must fail with SystemExit."""
        with tempfile.TemporaryDirectory() as td:
            good = os.path.join(td, "report.md")
            bad = os.path.join(td, "bad.md")
            raw = os.path.join(td, "raw.jsonl.gz")
            with open(good, "w", encoding="utf8", newline="\n") as f:
                f.write(md)
            with open(bad, "w", encoding="utf8", newline="\n") as f:
                # Corrupt specifically the NEW smaps section so the control
                # proves --check catches tampering with the snapshot table.
                f.write(md.replace("anon_huge_pages_total_kib",
                                   "anon_huge_pages_total_KIB", 1))
            with gzip.open(raw, "wt", encoding="utf8") as f:
                for r in recs:
                    f.write(json.dumps(r) + "\n")
            with open(os.path.join(td, "machine.txt"), "w", encoding="utf8") as f:
                f.write(machine)
            # Byte-identical regeneration must PASS; the corrupted file must be rejected.
            main([raw, "--check", "--report", good])
            main([raw, "--check", "--report", bad])
    rr = mut_records
    def checksum_mismatch(r):
        # Mutate data AND re-sync stdout inline: must return None (not a
        # tuple) so mut_records does not feed the tuple to _sync_stdout
        # as an index sequence (TypeError: list indices must be integers).
        setitem(r[7]["data"], "checksum", r[7]["data"]["checksum"] + 1)
        setitem(r[7], "stdout", json.dumps(r[7]["data"]) + "\n")
    def _row_rotation_swap(r):
        # Swap the `order` field between a first-square rep (1) and a
        # second-square rep (5) of the same cell: the SEED=1 permutation
        # makes their row designs differ (WILLIAMS[0]=(0,3,1,2) vs
        # WILLIAMS2[0]=WILLIAMS[3]=(3,2,0,1)), so the order check must
        # reject the rotation mismatch.
        a = next(x for x in r if x["mode"] == "madvise"
                 and x["scenario"] == "wild" and x["rep"] == 1)
        b = next(x for x in r if x["mode"] == "madvise"
                 and x["scenario"] == "wild" and x["rep"] == 5)
        if a["order"] == b["order"]:
            raise SystemExit("selftest: rep1/rep5 row designs unexpectedly equal")
        a["order"], b["order"] = b["order"], a["order"]
    # ── readback-drift negative controls: the driver re-reads sysfs after
    # each launch; any before/after disagreement must be rejected ──
    def drift_after_mode(r):
        # (i) after mode flips to the OTHER active token while the raw line
        # (and therefore its parsed token) still says the fixture mode:
        # sysfs_after_mode != parsed token of sysfs_after_raw.
        setitem(r[20], "sysfs_after_mode", "always")
    def drift_before_mode(r):
        # before mode flips: sysfs_before_mode != the token parsed from
        # sysfs_before_raw/sysfs_raw and != the record's `mode`.
        setitem(r[20], "sysfs_before_mode", "always")
    def drift_after_raw(r):
        # after raw line flips its bracketed token: parse_active_mode now
        # yields `always` != the recorded sysfs_after_mode `madvise`, and
        # the raw line no longer matches the machine.txt raw line.
        setitem(r[21], "sysfs_after_raw", FIXTURE_RAW["always"])
    def drift_unflagged(r):
        # CONSISTENT post-launch drift (after raw+mode both = always, tokens
        # agree) but mode_mismatch left False: the flag must equal the
        # 3-way disagreement OR and any TRUE drift must reject the run.
        x = r[20]
        x["sysfs_after_raw"] = FIXTURE_RAW["always"]
        x["sysfs_after_mode"] = "always"
        x["mode_mismatch"] = False
    def coherent_always_on_madvise():
        # CONSISTENT full-pipeline negative control: BOTH sysfs pairs of one
        # madvise-requested record (before raw+mode and after raw+mode)
        # coherently report `always` — sysfs_raw, sysfs_before_raw and
        # sysfs_after_raw are ALL the always line, both modes are `always`,
        # and mode_mismatch is set True to match the truthful 3-way
        # disagreement — while requested_mode stays `madvise`. The matching
        # machine.txt madvise block is updated coherently too (raw line =
        # always line, actual = always, mismatch = true), so there is NO
        # raw-line inconsistency anywhere: parse_identity must reject
        # specifically because the requested `madvise` does not match the
        # coherent actual `always` (THP mismatch true), not because of a
        # record-vs-machine raw mismatch.
        r = copy.deepcopy(recs)
        x = next(y for y in r if y["requested_mode"] == "madvise")
        for k in ("sysfs_raw", "sysfs_before_raw", "sysfs_after_raw"):
            setitem(x, k, FIXTURE_RAW["always"])
        for k in ("sysfs_before_mode", "sysfs_after_mode"):
            setitem(x, k, "always")
        setitem(x, "mode_mismatch", True)
        _sync_stdout(r, (r.index(x),))
        m2 = machine
        blk = _dup_machine_block(m2, "madvise").splitlines()
        repl = _get_driver().machine_mode_lines(
            "madvise", FIXTURE_RAW["always"], "always", True)
        pairs = list(zip(blk, repl))
        for old, new in pairs:
            m2 = m2.replace(old + "\n", new + "\n", 1)
        _run_pipeline(r, m2)
    def missing_after_fields(r):
        # Record schema: sysfs_after_raw/sysfs_after_mode are REQUIRED.
        del r[20]["sysfs_after_raw"]
        del r[20]["sysfs_after_mode"]
    def smaps_errors_required_cell(r):
        # Rust-side smaps error counter > 0 on ONE REQUIRED snapshot cell
        # (rep 1 of wild): a snapshot collected with errors is not
        # trustworthy evidence and must reject the run (stdout re-synced so
        # the smaps_errors oracle, not stdout-vs-data, fires).
        return _patch_first(
            lambda x: x["rep"] == SMAPS_REQUIRED_REP
            and x["scenario"] in SMAPS_REQUIRED_SCENARIOS,
            lambda x: setitem(x["data"], "smaps_errors", 1))(r)
    controls = (
        ("raw total 160 (single invocation)", lambda: _run_pipeline(recs[:160], machine)),
        ("record count 319", lambda: _run_pipeline(recs[:-1], machine)),
        ("out-of-sequence slot_pos", rr(lambda r: setitem(r[10], "slot_pos", 999))),
        ("wrong record binary sha", rr(lambda r: setitem(r[5], "bin_sha256", "cd" * 32))),
        ("wrong machine binary sha", mut_machine(lambda m: m.replace("ab" * 32, "cd" * 32))),
        ("second machine binary sha", mut_machine(lambda m: m + f"binary sha256: {'ef' * 32}\n")),
        # argv[0] renamed to a DIFFERENT basename while `bin` and
        # `argv0_basename` stay unchanged — basename mismatch.
        ("argv0 basename mismatch", rr(lambda r: setitem( r[11]["argv"], 0, os.path.join(os.path.dirname(r[11]["argv"][0]), "other_judge" + (".exe" if os.name == "nt" else ""))))),
        ("readback drift: after mode differs", rr(drift_after_mode)),
        ("readback drift: before mode differs", rr(drift_before_mode)),
        ("readback drift: after raw token differs", rr(drift_after_raw)),
        ("readback drift: unflagged after-token drift", rr(drift_unflagged)),
        ("coherent always readback on madvise request", coherent_always_on_madvise),
        ("missing sysfs_after fields", rr(missing_after_fields)),
        ("mode_mismatch flag true", rr(lambda r: setitem(r[20], "mode_mismatch", True))),
        # Sysfs raw line WITHOUT active brackets: the driver's shared
        # parse_active_mode must reject it as malformed.
        ("malformed sysfs raw line", rr(lambda r: setitem(r[21], "sysfs_raw", "always madvise never"))),
        # SAME malformed one-bracket-free token line, but written into the
        # machine.txt `THP read always` raw line (record sysfs_raw left
        # intact): exercises the OTHER half of the honesty contract —
        # parse_identity itself calls driver.parse_active_mode on the
        # machine raw line and must reject it there (the record-vs-machine
        # equality check never fires because the record still matches).
        ("malformed sysfs raw in machine.txt", mut_machine(lambda m: m.replace(FIXTURE_RAW["always"].rstrip("\r\n"), "always madvise never"))),
        ("sysfs_raw inconsistent with machine", rr(lambda r: setitem(r[21], "sysfs_raw", "never [never] always"))),
        ("duplicate machine mode block", mut_machine(lambda m: m + _dup_machine_block(m, "madvise"))),
        ("missing machine always block", mut_machine(lambda m: _drop_machine_block(m, "always"))),
        ("machine mode blocks reordered", mut_machine(lambda m: "\n".join( (blk := _drop_machine_block(m, "always")).splitlines()[:5] + [l for l in m.splitlines() if l.startswith(tuple(k.format("always") for k in _BLOCK_KEYS))] + blk.splitlines()[5:]) + "\n")),
        ("missing smaps_snapshot on required cell", rr(drop_smaps)),
        ("invalid smaps_snapshot schema", rr(bad_smaps)),
        ("smaps_snapshot total vs anon_huge_peak gap", rr(smaps_peak_gap)),
        ("smaps_errors=1 on required snapshot cell", rr(smaps_errors_required_cell)),
        ("Williams row imbalance", rr(williams_imbalance)),
        ("second-square row-design order rotation", rr(_row_rotation_swap)),
        ("group checksum mismatch", rr(checksum_mismatch)),
        ("requested/resolved mismatch", rr(first(lambda x: x["arm"] == "sefer_thp2", lambda x: setitem(x["data"]["thp_config"]["resolved"], "min_bytes", 4 << 20)))),
        ("thp extent wrong (all tuples)", rr(first(_is_thp2, lambda x: _all_tuples(x, lambda t: setitem(t, "extent", "WholeBlock"))))),
        ("thp extent missing (all tuples)", rr(first(_is_thp2, lambda x: _all_tuples(x, lambda t: t.pop("extent"))))),
        ("thp origins wrong (all tuples)", rr(first(_is_thp2, lambda x: _all_tuples(x, lambda t: setitem(t, "origins", "AllocOnly"))))),
        ("thp origins missing (all tuples)", rr(first(_is_thp2, lambda x: _all_tuples(x, lambda t: t.pop("origins"))))),
        ("thp unknown tuple key (all tuples)", rr(first(_is_thp2, lambda x: _all_tuples(x, lambda t: setitem(t, "unexpected", 1))))),
        ("thp mixed old/new tuple formats", rr(first(_is_thp2, lambda x: x["data"]["thp_config"]["requested"].pop("extent")))),
        ("thp unknown thp_config key", rr(first(_is_thp2, lambda x: setitem(x["data"]["thp_config"], "unexpected", 1)))),
        ("thp policy_version bool", rr(first(_is_thp2, lambda x: setitem(x["data"]["thp_config"], "policy_version", True)))),
        ("thp policy_version negative integer", rr(first(_is_thp2, lambda x: setitem(x["data"]["thp_config"], "policy_version", -1)))),
        ("thp policy_version non-integer numeric", rr(first(_is_thp2, lambda x: setitem(x["data"]["thp_config"], "policy_version", 1.5)))),
        ("nonzero tuple conflict delta", rr(first(lambda x: x["arm"] == "sefer_thp4", lambda x: setitem(x["data"]["thp_config"], "tuple_conflicts_delta", 1)))),
        ("missing advised bytes on large", rr(first( lambda x: x["arm"] == "sefer_thp2" and x["scenario"] == "large", lambda x: (setitem(x["data"]["thp_config"], "advised_bytes_delta", 0), setitem(x["data"], "anon_huge_peak", 0))))),
        # Zero advised bytes on the REQUIRED wild sefer_thp2 cell.
        ("missing advised bytes on wild/sefer_thp2", rr(first( lambda x: x["arm"] == "sefer_thp2" and x["scenario"] == "wild", lambda x: setitem(x["data"]["thp_config"], "advised_bytes_delta", 0)))),
        ("thp_config on mi", rr(first( lambda x: x["arm"] == "mi", lambda x: x["data"].__setitem__( "thp_config", copy.deepcopy(next(y["data"]["thp_config"] for y in recs if y["arm"] == "sefer_thp2")))))),
        # New-schema thp_req_applies controls (sefer_thp2 fixture record is
        # legacy; each mutation must be rejected).
        ("thp_req_applies non-bool", rr(first(_is_thp2, lambda x: setitem(x["data"], "thp_req_applies", 1)))),
        ("applies=false with numeric req/res", rr(first(_is_thp2, lambda x: setitem(x["data"], "thp_req_applies", False)))),
        ("applies=false with thp_req key missing", rr(first(_is_thp2, lambda x: (setitem(x["data"], "thp_req_applies", False), x["data"].pop("thp_req"))))),
        ("applies=false with thp_res key missing", rr(first(_is_thp2, lambda x: (setitem(x["data"], "thp_req_applies", False), x["data"].pop("thp_res"))))),
        ("applies=true with null req", rr(first(_is_thp2, lambda x: (setitem(x["data"], "thp_req_applies", True), setitem(x["data"], "thp_req", None))))),
        ("applies=true with null res", rr(first(_is_thp2, lambda x: (setitem(x["data"], "thp_req_applies", True), setitem(x["data"], "thp_res", None))))),
        ("applies=true req/res mismatch", rr(first(_is_thp2, lambda x: (setitem(x["data"], "thp_req_applies", True), setitem(x["data"], "thp_res", x["data"]["thp_req"] + 1))))),
        ("legacy null thp_res", rr(first(_is_thp2, lambda x: setitem(x["data"], "thp_res", None)))),
        ("malformed stdout JSON", rr(lambda r: setitem(r[3], "stdout", "{not json}\n"))),
        ("corrupted report --check", corrupted_report_check),
        ("explicit present null thp_req_applies flag rejected (distinct from absent)",
         _null_flag_pipeline),
    )
    for name, fn in controls + driver_controls:
        _expect_reject(fn, name, failures)
    if failures:
        raise SystemExit(f"p316_reducer --selftest: {len(failures)} controls NOT rejected: {failures}")
    print("p316_reducer --selftest: all controls rejected — PASS")
    return 0
