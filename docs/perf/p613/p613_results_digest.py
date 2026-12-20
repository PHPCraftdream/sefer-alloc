#!/usr/bin/env python3
"""P613 peak-RSS retention-share results digest (task #524, parent #502): packages the P613
boundary-arm slot run (design docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md SS1-SS3).
The FROZEN slot tooling p613_slot_tools.py (load_identity/load_records/reduce_run/render/
outcome/substantial/worse_than/memory) is IMPORTED by path -- never copied or reimplemented.
Stdlib only, no cargo/no network/no binary execution; run with `python -B -I -X utf8`.
Modes: default = verify the committed archive against results/manifest.sha256.json, extract
into a TEMP dir, run the FROZEN validate/reduce, require the slot render to match the
archived p613_reduced_summary.txt BYTE FOR BYTE, print the GENERATED blocks and write the
summary CSV; --check = verify manifest+archive end-to-end and byte-match of every GENERATED
block in docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS.md and the summary CSV (nothing
written); --pack SRC = deterministic tar.gz from the unpacked CI artifact (judge binary +
*.stderr excluded); --selftest = synthetic controls through the SAME analyze pipeline,
writing ONLY inside a temp dir. Fail-closed: any mismatch aborts nonzero."""
import csv, gzip, hashlib, importlib.util, io, json, pathlib, re, sys, tarfile, tempfile
from fractions import Fraction
HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
ARCHIVE_NAME = "p613-50606584080.tar.gz"
ARCHIVE = RESULTS / ARCHIVE_NAME
MANIFEST = RESULTS / "manifest.sha256.json"
REPORT = HERE.parent / "P613_PEAK_RSS_RETENTION_SHARE_RESULTS.md"
SUMMARY_CSV = HERE.parent / "P613_PEAK_RSS_RETENTION_SHARE_RESULTS_summary.csv"
RUN_ID = "50606584080"
SLOT_COMMIT = "46bf5714478b482d789610900b757efeed6f0ece"
SLOT_TREE = "244552f87f8e1c2058215f7f7e205afb127fe044"
SOURCE_COMMIT = "7bd3b47dff1a06f9b4527255e6d5c4a386818f50"  # origin/main, PR #627 merge
SOURCE_TREE = "8fd6fcf0fe6e89a9735b57f5603b583e0735eac4"
CARRIER = "p743-p613-slot-run1-20261220"
ARCHIVE_TAG = "archive/p743-p613-slot-run1-20261220"
RUNNER = "ubuntu-latest"
EXCLUDE_SUFFIX = ".stderr"
N_RECORDS = 2016     # 6 scenarios x 7 rounds x 2 comps x 6 arm blocks x 4 records
N_BOUNDARY = 504     # 3 boundary arms x 6 x 7 x 2 x 2
N_ANCHORS = 336      # 2 anchor arms x 6 x 7 x 2 x 2
N_SEFER_FAMILY = 1008
MIB = 1024 * 1024
BLOCK_TAG = "P613"
READ_TOL_PCT = 0.05
CARGO_LOCK_EXPECTED = "d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4"
BINARY_SHA_EXPECTED = "6f469368aab4cbad0bf5e0a53c71a1094ab427d5867b52543f13b2d3c30e4b52"
REQUIRED_MEMBERS = ("journal.jsonl", "order.txt", "features.txt", "cargo-production-line.txt",
                    "commit.txt", "tree.txt", "cargo-lock.sha256", "p613_reduced_summary.txt",
                    "passport.txt", "binary.sha256", "host.txt", "kernel.txt", "lscpu.txt",
                    "rustc.txt", "cargo.txt", "thp.txt", "libc.txt", "mimalloc-version.txt")
class Fail(Exception):
    pass
def fail(msg):
    raise Fail(msg)
def load_slot_tools():
    path = HERE / "p613_slot_tools.py"
    spec = importlib.util.spec_from_file_location("p613_slot_tools", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("p613_slot_tools", mod)
    spec.loader.exec_module(mod)
    return mod
SLOT = load_slot_tools()  # frozen tool import: under `python -I` the script dir is NOT on sys.path
SCENARIOS = SLOT.SCENARIOS
COMPS = SLOT.COMPS
BOUNDARY_ARMS = SLOT.BOUNDARY_ARMS
ANCHOR_ARMS = SLOT.ANCHOR_ARMS
TABLE_ARMS = BOUNDARY_ARMS + ANCHOR_ARMS          # 5 arms in the mechanism table
CONTROL = [s for s in SCENARIOS if s not in SLOT.BREACHING_SCENARIOS][0]
AXIS_PAIRS = (("sefer_cache_off", "sefer_lean_large"), ("sefer_pool_off", "sefer_lean_pool"))
LIVE_END_TOUCH = ("large", "wild", "phase")
# design SS1.1 derived live-set bounds per scenario (lo, hi, kind); kind:
# "interval" lo <= live < hi, "exact" live == hi, "upper" live <= hi.
LIVE_BOUNDS = {"growmix": (1 << 30, (1 << 30) + 4096, "interval"),
               "regrow": (512 << 20, (512 << 20) + 4096, "interval"),
               "grow1k": (1 << 30, 1 << 30, "exact"),
               "large": (1 << 30, (1 << 30) + (32 << 20), "interval"),
               "wild": (None, (256 << 20) + (4 << 20) + 800000, "upper"),
               "phase": (None, (256 << 20) + (1 << 20) + 800000, "upper")}
_LIVE_TIGHT = ("LOWER bound on live-at-peak (sampled max of Run.live at existing sampler boundaries, design ""SS2.3); SS1.1 requested-live bound TIGHT (small blocks share pages; peak minus live is a "
               "conservative LOWER bound of allocator-held + overhead)")
_LIVE_SPARSE = ("sampled max of Run.live = LOWER bound on live-at-peak (SS2.3); END-TOUCH (SS1.1): RSS-visible ""live far below requested live, so floor-live and sys-live are NOT a structural residual")
LIVE_READING = {s: (_LIVE_SPARSE if s in LIVE_END_TOUCH else _LIVE_TIGHT) for s in SCENARIOS}
def dumps(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()
def gzip_bytes_deterministic(data):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(data)
    return buf.getvalue()
def tar_bytes_deterministic(member_data):
    """member_data: list of (name, bytes), already sorted; uid/gid 0, mtime 0."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for name, data in member_data:
            info = tarfile.TarInfo(name=name)
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()
def frac_median(vals):
    """Exact rational median (Fraction) of integers; any population size."""
    s = sorted(Fraction(v) for v in vals)
    n = len(s)
    if n == 0: fail("median of an empty population")
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
def arm_block_median(rows, s, arm, comp, comparator=False):
    """14 arm records of comparator `comp`'s blocks; for the comparator side the frozen tool
    pairs the comp records of the ARM's own block (`_blk`)."""
    if comparator:
        vals = [r["peak_rss"] for r in rows if r["scenario"] == s and r["arm"] == comp and r["_blk"] == arm]
    else:
        vals = [r["peak_rss"] for r in rows if r["scenario"] == s and r["arm"] == arm and r["block"] == comp]
    if len(vals) != 14: fail("block cardinality %s/%s/%s: %d != 14" % (s, arm, comp, len(vals)))
    return frac_median(vals)
def _cp_ok(r):
    c = r["compact_prefix"]
    return (c["payload_start_bytes"] == SLOT.PAYLOAD_START_COMPACT and c["effective_compact"] is True
            and c["expected_payload_start_bytes"] == SLOT.PAYLOAD_START_COMPACT)
def _b264_ok(r):
    p, arm = r.get("p613_stack"), r["arm"]
    if not (isinstance(p, dict) and p.get("arm") == arm and p.get("config_conflicts_delta") == 0
            and isinstance(p.get("requested"), dict)):
        return False
    rc, rp = p.get("resolved_cache"), p.get("resolved_pool")
    if arm in ("sefer_pool_off", "sefer_floor"):
        return isinstance(rc, dict) and isinstance(rp, dict) and rp.get("pool_cap_segments") == 0 \
            and rp.get("adaptive_pool_ceiling_segments") == 0
    return isinstance(rc, dict) and rp is None
def _a264_ok(r):
    p = r.get("p610_stack")
    return (isinstance(p, dict) and p.get("arm") == r["arm"] and p.get("config_conflicts_delta") == 0
            and isinstance(p.get("requested"), dict) and isinstance(p.get("resolved"), dict))
def analyze_dir(d):
    """Run the FROZEN validate/reduce on one run directory, byte-check the slot render against
    the archived p613_reduced_summary.txt, and derive all GENERATED numbers with
    header-arithmetic asserts. Fail-closed."""
    d = pathlib.Path(d)
    ident = SLOT.load_identity(d)
    if ident["commit"] != SLOT_COMMIT: fail("commit.txt %s != the frozen slot commit %s" % (ident["commit"], SLOT_COMMIT))
    if ident["tree"] != SLOT_TREE: fail("tree.txt %s != the frozen slot tree %s" % (ident["tree"], SLOT_TREE))
    journal = SLOT._read_text(d, "journal.jsonl").splitlines()
    order = SLOT._read_text(d, "order.txt").splitlines()
    rows = SLOT.load_records(journal, order)
    results = SLOT.reduce_run(rows)
    rendered = SLOT.render(ident, results)
    archived_summary = (d / "p613_reduced_summary.txt").read_bytes().decode("utf-8")
    if rendered != archived_summary:
        fail("slot render does not match the archived p613_reduced_summary.txt byte for byte (slot on the ""runner vs this recomputation)")
    # ---- dual-rule cells re-derived from the raw rows ----
    cells = {}
    for s in SCENARIOS:
        for arm in SLOT.SCENARIO_ARMS:
            for comp in COMPS:
                m, t = results[s][arm][comp]["rss"], results[s][arm][comp]["time"]
                a = arm_block_median(rows, s, arm, comp)
                b = arm_block_median(rows, s, arm, comp, comparator=True)
                if abs(float(m["a"]) - float(a)) > 1e-9 or abs(float(m["b"]) - float(b)) > 1e-9: fail("median disagreement %s/%s/%s" % (s, arm, comp))
                ratio = float(a) / float(b)
                if abs(m["ratio"] - ratio) > 1e-9: fail("ratio arithmetic %s/%s/%s" % (s, arm, comp))
                delta = (float(a) - float(b)) / MIB
                if abs(m["delta_bytes"] / MIB - delta) > 1e-6: fail("delta arithmetic %s/%s/%s" % (s, arm, comp))
                if (ratio > SLOT.RATIO_MAX) != (m["ratio"] > SLOT.RATIO_MAX) or \
                        (delta > SLOT.DELTA_MAX / MIB) != (m["delta_bytes"] > SLOT.DELTA_MAX):
                    fail("dual-rule flags %s/%s/%s" % (s, arm, comp))
                a_rss = [r["peak_rss"] for r in rows if r["scenario"] == s and r["arm"] == arm and r["block"] == comp]
                b_rss = [r["peak_rss"] for r in rows if r["scenario"] == s and r["arm"] == comp and r["_blk"] == arm]
                verdict = "BREACH" if SLOT.memory(a_rss, b_rss)["breach"] else "no breach"
                if verdict != ("BREACH" if m["breach"] else "no breach"): fail("memory verdict disagreement %s/%s/%s" % (s, arm, comp))
                if not (t["ci_low"] <= t["gm"] <= t["ci_high"]): fail("time interval ordering %s/%s/%s" % (s, arm, comp))
                cells[(s, arm, comp)] = {"a": float(a), "b": float(b), "ratio": ratio, "delta_mib": delta,
                                         "verdict": verdict, "gm": t["gm"], "ci_low": t["ci_low"],
                                         "ci_high": t["ci_high"]}
    # ---- vs_sefer substantiality re-derived (frozen SS3 rule) ----
    vs = {}
    for s in SCENARIOS:
        for arm in SLOT.SCENARIO_ARMS:
            comp_ok = True
            for comp in COMPS:
                arm_rss = [r["peak_rss"] for r in rows if r["scenario"] == s and r["arm"] == arm and r["block"] == comp]
                sef_rss = [r["peak_rss"] for r in rows if r["scenario"] == s and r["arm"] == "sefer" and r["block"] == comp]
                q = SLOT.substantial(arm_rss, sef_rss)
                f = results[s][arm]["vs_sefer"][comp]
                if q["substantial"] != f["substantial"] or abs(q["ratio"] - f["ratio"]) > 1e-9 \
                        or abs(q["delta_bytes"] - f["delta_bytes"]) > 1e-9:
                    fail("vs_sefer disagreement %s/%s/%s" % (s, arm, comp))
                comp_ok = comp_ok and q["substantial"]
                vs[(s, arm, comp)] = q
            if comp_ok != results[s][arm]["vs_sefer"]["substantial"]: fail("vs_sefer overall disagreement %s/%s" % (s, arm))
    # ---- outcome (frozen tool) + independent D-form reconstruction ----
    letter, sub_scen, d_hits = SLOT.outcome(results)
    form_a, form_b = [], []
    for arm, anchor in AXIS_PAIRS:
        anchor_sub = [x for x in SLOT.BREACHING_SCENARIOS if results[x][anchor]["vs_sefer"]["substantial"]]
        if any(x not in anchor_sub for x in sub_scen[arm]):
            form_a.append("%s substantial in %s but %s is not" % (arm, ", ".join(sub_scen[arm]), anchor))
    form_b_evaluated = 0
    for s in SLOT.BREACHING_SCENARIOS:
        for axis in ("sefer_cache_off", "sefer_pool_off"):
            form_b_evaluated += 1
            if SLOT.worse_than(results[s]["_rss"]["sefer_floor"], results[s]["_rss"][axis]):
                form_b.append("D form (b): %s: floor median above %s (outside the 0.05%% noise band)" % (s, axis))
    if form_a + form_b != d_hits: fail("D-form reconstruction %r != frozen d_hits %r" % (form_a + form_b, d_hits))
    h3 = [arm for arm in BOUNDARY_ARMS if results[CONTROL][arm]["vs_sefer"]["substantial"]]
    # ---- oracle counts from the records themselves ----
    sefer_family = [r for r in rows if r["arm"] in SLOT.SEFER_FAMILY]
    b_rows = [r for r in rows if r["arm"] in BOUNDARY_ARMS]
    a_rows = [r for r in rows if r["arm"] in ANCHOR_ARMS]
    o = {"compact": (sum(1 for r in sefer_family if _cp_ok(r)), len(sefer_family)),
         "b264": (sum(1 for r in b_rows if _b264_ok(r)), len(b_rows)),
         "a264": (sum(1 for r in a_rows if _a264_ok(r)), len(a_rows)),
         "inv_cache": (sum(1 for r in b_rows if r["arm"] in ("sefer_cache_off", "sefer_floor")
                           and r["p613_stack"]["resolved_cache"]["saved_budget_bytes"] == 0
                           and r["p613_stack"]["resolved_cache"]["cached_used_bytes"] == 0
                           and r["p613_stack"]["p381_large_cache_hits_delta"] == 0), 336),
         "inv_pool": (sum(1 for r in b_rows if r["arm"] in ("sefer_pool_off", "sefer_floor")
                          and r["p613_stack"]["resolved_pool"]["pool_cap_segments"] == 0
                          and r["p613_stack"]["resolved_pool"]["adaptive_pool_ceiling_segments"] == 0
                          and r["p613_stack"]["small_pool_reuses_delta"] == 0), 336),
         "bind": (sum(1 for r in b_rows if r["arm"] == "sefer_pool_off"
                      and isinstance(r["p613_stack"].get("resolved_cache"), dict)
                      and r["p613_stack"]["resolved_cache"]["saved_budget_bytes"] == SLOT.DEFAULT_HEADROOM_BYTES),
                  sum(1 for r in b_rows if r["arm"] == "sefer_pool_off")),
         "live": (sum(1 for r in b_rows if type(r["p613_stack"].get("live_bytes")) is int
                      and r["p613_stack"]["live_bytes"] > 0), len(b_rows))}
    for key, want in (("compact", N_SEFER_FAMILY), ("b264", N_BOUNDARY), ("a264", N_ANCHORS),
                      ("inv_cache", 336), ("inv_pool", 336), ("bind", 168), ("live", N_BOUNDARY)):
        if o[key] != (want, want): fail("oracle count %s: %r != (%d, %d)" % (key, o[key], want, want))
    live_by_scenario = {}
    for s in SCENARIOS:
        vals = {r["p613_stack"]["live_bytes"] for r in b_rows if r["scenario"] == s}
        if len(vals) != 1: fail("live_bytes not identical across the three boundary arms in %s" % s)
        live_by_scenario[s] = next(iter(vals))
    grid_keys = {(r["scenario"], r["round"], r["block"], r["position"], r["_blk"]) for r in rows}
    if len(rows) != N_RECORDS or len(grid_keys) != N_RECORDS: fail("grid cardinality: %d records / %d unique keys != %d" % (len(rows), len(grid_keys), N_RECORDS))
    smaps_ok = sum(1 for r in rows if r["smaps_errors"] == 0)
    if smaps_ok != N_RECORDS: fail("smaps_errors nonzero somewhere: %d/%d" % (smaps_ok, N_RECORDS))
    checksum_lines = []
    for s in SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s]
        if len(sr) != 336 or len({r["checksum"] for r in sr}) != 1: fail("checksum not invariant across arms within scenario %s" % s)
        checksum_lines.append("%s 336/336 records share one checksum across arms" % s)
    # ---- passport / host sidecars ----
    passport = {}
    for line in SLOT._read_text(d, "passport.txt").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            passport[k] = v
    if passport.get("tree_clean") != "true" or passport.get("seed") != "1" or passport.get("scale") != "1": fail("passport.txt tree_clean/seed/scale mismatch: %r" % (passport,))
    cpu = ""
    for line in SLOT._read_text(d, "lscpu.txt").splitlines():
        if line.startswith("Model name:"):
            cpu = line.split(":", 1)[1].strip()
    if not cpu: fail("lscpu.txt has no `Model name:` line")
    thp = SLOT._read_text(d, "thp.txt").strip()
    if len(thp.split()) < 2 or thp.split()[1] != "[madvise]": fail("thp.txt active mode is not madvise: %r" % thp)
    mima = SLOT._read_text(d, "mimalloc-version.txt").strip()
    if mima != 'version = "0.1.52"': fail("unexpected mimalloc version: %r" % mima)
    binary_fields = SLOT._read_text(d, "binary.sha256").split()
    if len(binary_fields) != 2 or binary_fields[1].rsplit("/", 1)[-1] != "g1_wild_judge": fail("binary.sha256 is not `sha256sum <...>/g1_wild_judge` output")
    if binary_fields[0] != BINARY_SHA_EXPECTED: fail("binary sha256 %s != the frozen run identity %s" % (binary_fields[0], BINARY_SHA_EXPECTED))
    if ident["cargo_lock_sha256"] != CARGO_LOCK_EXPECTED: fail("cargo-lock sha256 %s != the frozen run identity %s" % (ident["cargo_lock_sha256"], CARGO_LOCK_EXPECTED))
    host = {"host": SLOT._read_text(d, "host.txt").strip(), "kernel": SLOT._read_text(d, "kernel.txt").strip(),
            "cpu": cpu, "thp": thp + " (active: madvise)", "libc": SLOT._read_text(d, "libc.txt").strip(),
            "rustc": SLOT._read_text(d, "rustc.txt").splitlines()[0].strip(),
            "cargo": SLOT._read_text(d, "cargo.txt").strip(), "mimalloc": mima,
            "cargo_lock_sha256": ident["cargo_lock_sha256"], "binary_sha256": binary_fields[0]}
    # ---- decomposition (design SS1-SS2.3), all-record medians per scenario ----
    decomp = {}
    for s in SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s]
        sef = [r["peak_rss"] for r in sr if r["arm"] == "sefer"]
        flo = [r["peak_rss"] for r in sr if r["arm"] == "sefer_floor"]
        sysr = [r["peak_rss"] for r in sr if r["arm"] == "sys"]
        mi = [r["peak_rss"] for r in sr if r["arm"] == "mi"]
        if (len(sef), len(flo), len(sysr), len(mi)) != (28, 28, 84, 84): fail("decomposition cardinality %s: %d/%d/%d/%d != 28/28/84/84" % (s, len(sef), len(flo), len(sysr), len(mi)))
        sef_med, flo_med, sys_med, mi_med = frac_median(sef), frac_median(flo), frac_median(sysr), frac_median(mi)
        live, retained, gap = Fraction(live_by_scenario[s]), sef_med - flo_med, sef_med - sys_med
        decomp[s] = {"n": {"sefer": len(sef), "floor": len(flo), "sys": len(sysr), "mi": len(mi)},
                     "sefer": sef_med, "floor": flo_med, "sys": sys_med, "mi": mi_med, "live": live,
                     "retained": retained, "structural": flo_med - live, "sys_overhead": sys_med - live,
                     "gap": gap, "closure": (retained / gap) if gap != 0 else None,
                     "share": (Fraction(100) * retained / sef_med) if sef_med != 0 else None}
    live_status = {}
    for s in SCENARIOS:
        lo, hi, kind = LIVE_BOUNDS[s]
        live = live_by_scenario[s]
        if kind == "exact":
            status = ("exactly the SS1.1 derived live bound (%d B)" % hi) if live == hi \
                else ("EXCEEDS/undershoots the SS1.1 exact bound: %d B" % live)
        elif kind == "interval":
            status = ("within the SS1.1 derived interval [%d, %d) B" % (lo, hi)) if lo <= live < hi \
                else ("OUTSIDE the SS1.1 derived interval [%d, %d) B: measured %d B" % (lo, hi, live))
        else:
            status = ("within the SS1.1 derived upper bound %d B" % hi) if live <= hi \
                else ("EXCEEDS the SS1.1 derived upper bound %d B: measured %d B" % (hi, live))
        live_status[s] = status
    # ---- mechanisms: resolved configs + activation counters ----
    arm_cfg = {}
    for arm in BOUNDARY_ARMS:
        ars = [r for r in rows if r["arm"] == arm]
        if len(ars) != 168: fail("boundary arm cardinality %s: %d != 168" % (arm, len(ars)))
        reqs = {dumps(r["p613_stack"]["requested"]) for r in ars}
        rc_no_cu = {dumps({k: v for k, v in r["p613_stack"]["resolved_cache"].items() if k != "cached_used_bytes"}) for r in ars}
        rps = {dumps(r["p613_stack"]["resolved_pool"]) for r in ars}
        if len(reqs) != 1 or len(rc_no_cu) != 1 or len(rps) != 1: fail("p613 config not constant across the 168 %s records" % arm)
        arm_cfg[arm] = {"requested": json.loads(next(iter(reqs))),
                        "resolved_cache_no_cached_used": json.loads(next(iter(rc_no_cu))),
                        "resolved_pool": json.loads(next(iter(rps)))}
    for arm in ANCHOR_ARMS:
        ars = [r for r in rows if r["arm"] == arm]
        if len(ars) != 168: fail("anchor arm cardinality %s: %d != 168" % (arm, len(ars)))
        reqs = {dumps(r["p610_stack"]["requested"]) for r in ars}
        ress = {dumps(r["p610_stack"]["resolved"]) for r in ars}
        if len(reqs) != 1 or len(ress) != 1: fail("p610 config not constant across the 168 %s records" % arm)
        arm_cfg[arm] = {"requested": json.loads(next(iter(reqs))), "resolved": json.loads(next(iter(ress)))}
    mech = {}
    for s in SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s]
        sef = [r for r in sr if r["arm"] == "sefer"]
        if len(sef) != 28: fail("sefer cardinality %s: %d != 28" % (s, len(sef)))
        sef_m = {"n": 28, "seg_reserved": frac_median([r["seg_reserved"] for r in sef]),
                 "seg_released": frac_median([r["seg_released"] for r in sef]),
                 "p381_hits": frac_median([r["p381_large_cache_hits_delta"] for r in sef]),
                 "cached_used": frac_median([r["large_cache_config"]["cached_used_bytes"] for r in sef
                                             if isinstance(r.get("large_cache_config"), dict)]),
                 "ceiling": sorted({r["p222_adaptive_ceiling_resolved"] for r in sef}),
                 "headroom": sorted({r["large_cache_config"]["resolved_headroom_bytes"] for r in sef
                                     if isinstance(r.get("large_cache_config"), dict)})}
        for arm in BOUNDARY_ARMS:
            ar = [r for r in sr if r["arm"] == arm]
            if len(ar) != 28: fail("boundary cardinality %s/%s: %d != 28" % (s, arm, len(ar)))
            ps = [r["p613_stack"] for r in ar]
            cus = [p["resolved_cache"]["cached_used_bytes"] for p in ps
                   if isinstance(p.get("resolved_cache"), dict) and "cached_used_bytes" in p["resolved_cache"]]
            mech[(s, arm)] = {"n": 28, "conflicts0": sum(1 for p in ps if p["config_conflicts_delta"] == 0),
                              "seg_reserved": frac_median([p["seg_reserved_delta"] for p in ps]),
                              "seg_released": frac_median([p["seg_released_delta"] for p in ps]),
                              "p381_hits": frac_median([p["p381_large_cache_hits_delta"] for p in ps]),
                              "pool_reuses": frac_median([p["small_pool_reuses_delta"] for p in ps]),
                              "cached_used": (frac_median(cus) if cus else None), "live": live_by_scenario[s]}
        for arm in ANCHOR_ARMS:
            ar = [r for r in sr if r["arm"] == arm]
            if len(ar) != 28: fail("anchor cardinality %s/%s: %d != 28" % (s, arm, len(ar)))
            ps = [r["p610_stack"] for r in ar]
            mech[(s, arm)] = {"n": 28, "conflicts0": sum(1 for p in ps if p["config_conflicts_delta"] == 0),
                              "seg_reserved": frac_median([p["seg_reserved_delta"] for p in ps]),
                              "seg_released": frac_median([p["seg_released_delta"] for p in ps]),
                              "p381_hits": frac_median([p["p381_large_cache_hits_delta"] for p in ps]),
                              "pool_reuses": frac_median([p["small_pool_reuses_delta"] for p in ps]),
                              "cached_used": None, "live": None}
        mech[(s, "sefer")] = sef_m
    ceilings = {tuple(mech[(s, "sefer")]["ceiling"]) for s in SCENARIOS}
    headrooms = {tuple(mech[(s, "sefer")]["headroom"]) for s in SCENARIOS}
    if len(ceilings) != 1 or len(headrooms) != 1: fail("sefer resolved adaptive ceiling / large-cache headroom not constant across scenarios")
    return {"dir": d, "ident": ident, "rows": rows, "results": results, "cells": cells, "vs": vs,
            "outcome": {"letter": letter, "sub_scen": sub_scen, "d_hits": d_hits, "form_a": form_a,
                        "form_b": form_b, "form_b_evaluated": form_b_evaluated, "h3": h3},
            "oracle": {"features": ident["features"], "cargo_production_line": ident["cargo_production_line"],
                "compact": "%d/%d sefer-family records with payload start %d B (numerator = records carrying ""payload_start_bytes == %d AND effective_compact == true AND expected_payload_start_bytes "
                           "== %d, denominator = all %d sefer-family records of arms sefer/sefer_lean_pool/"
                           "sefer_lean_large/sefer_cache_off/sefer_pool_off/sefer_floor)"
                           % (o["compact"] + (SLOT.PAYLOAD_START_COMPACT,) * 3 + (N_SEFER_FAMILY,)),
                "b264": "%d/%d boundary records carry p613_stack with requested/resolved and config_conflicts_delta "
                        "== 0 (R26-4; numerator = boundary records with the oracle object complete and conflicts ""zero, denominator = all %d boundary records)" % (o["b264"] + (N_BOUNDARY,)),
                "a264": "%d/%d anchor records carry p610_stack with requested/resolved and config_conflicts_delta "
                        "== 0 (R26-4; numerator = anchor records with the oracle object complete and conflicts ""zero, denominator = all %d anchor records)" % (o["a264"] + (N_ANCHORS,)),
                "inv_cache": "%d/%d cache-arm boundary records (sefer_cache_off/sefer_floor) show the INVERTED "
                             "R30-8 reduced-retention behavior: resolved saved_budget_bytes == 0, resolved "
                             "cached_used_bytes == 0 and p381_large_cache_hits_delta == 0 (denominator = all 336 ""cache-arm boundary records)" % o["inv_cache"],
                "inv_pool": "%d/%d pool-arm boundary records (sefer_pool_off/sefer_floor) show the INVERTED R30-8 "
                            "reduced-retention behavior: resolved pool cap == 0, resolved adaptive ceiling == 0 "
                            "and small_pool_reuses_delta == 0 (denominator = all 336 pool-arm boundary records)"
                            % o["inv_pool"],
                "bind": "%d/%d sefer_pool_off records carry resolved_cache with saved_budget_bytes == %d (the ""positive bind evidence: the SAME-heap cache readback exists only if the workload bound "
                        "an owned Sefer heap; denominator = all 168 sefer_pool_off records)"
                        % (o["bind"] + (SLOT.DEFAULT_HEADROOM_BYTES,)),
                "live": "%d/%d boundary records publish live_bytes > 0 (numerator = records with a positive ""integer live_bytes, denominator = all %d boundary records; identical across the three "
                        "boundary arms within each scenario)" % (o["live"] + (N_BOUNDARY,)),
                "tree_clean": passport.get("tree_clean"),
                "passport": "tree_clean=%s, seed=%s, scale=%s" % (passport.get("tree_clean"), passport.get("seed"), passport.get("scale")),
                "grid": "%d = %d scenarios x %d rounds x 2 comparators x 6 arm blocks x 4 records" % (len(rows), len(SCENARIOS), 7),
                "unique_grid": "%d unique (scenario, round, block, position, block-arm) keys in %d records" % (len(grid_keys), len(rows)),
                "smaps_errors": "%d/%d records with smaps_errors == 0" % (smaps_ok, len(rows)),
                "checksum": "; ".join(checksum_lines)},
            "oracle_counts": dict(o), "host": host, "decomp": decomp,
            "live_by_scenario": live_by_scenario, "live_status": live_status, "arm_cfg": arm_cfg, "mech": mech,
            "sefer_ceiling": mech[(SCENARIOS[0], "sefer")]["ceiling"],
            "sefer_headroom": mech[(SCENARIOS[0], "sefer")]["headroom"]}
def render_block(name, text):
    return "<!-- GENERATED:%s:%s BEGIN -->\n%s\n<!-- GENERATED:%s:%s END -->" % (BLOCK_TAG, name, text, BLOCK_TAG, name)
def _fmt_closure(cl):
    if cl is None:
        return "n/a"
    return "%d/%d = %.4f%%" % (cl.numerator, cl.denominator, float(cl) * 100)
def generated_blocks(an):
    blocks = []
    oc = an["outcome"]
    letter, sub_scen, d_hits = oc["letter"], oc["sub_scen"], oc["d_hits"]
    form_a, form_b, h3 = oc["form_a"], oc["form_b"], oc["h3"]
    def add(name, text):
        blocks.append((name, text.rstrip("\n")))
    add("identity", "\n".join([
        "### P613 slot run identity (GENERATED; one CI job, one VM; never merged)", "",
        "- run id: %s (one job on %s; CI conclusion success; workflow_dispatch; one VM, one host)" % (RUN_ID, RUNNER),
        "- slot commit: %s; slot tree: %s (`git rev-parse %s^{tree}`)" % (SLOT_COMMIT, SLOT_TREE, SLOT_COMMIT),
        "- source commit (origin/main, PR #627 merge): %s; source tree: %s (`git rev-parse %s^{tree}`)" % (SOURCE_COMMIT, SOURCE_TREE, SOURCE_COMMIT),
        "- the TWO trees are DISTINCT and are recorded as distinct; the carrier differs from the source ONLY in "
        ".github/workflows/g1-leafpool-paired.yml (`git diff --stat %s %s`: 1 file changed) -- no source code or "
        "Cargo.toml change" % (SLOT_COMMIT, SOURCE_COMMIT),
        "- carrier: %s (one-shot branch, deleted after archiving); archive tag: %s" % (CARRIER, ARCHIVE_TAG),
        "- one VM, one host, one job; all figures are within-run only",
        "- cargo_lock_sha256: %s" % an["ident"]["cargo_lock_sha256"],
        "- features: `%s`; production line: %s" % (an["ident"]["features"], an["ident"]["cargo_production_line"])]))
    lines = ["### Oracle rows (GENERATED; design SS2.2-SS2.3)", ""]
    for key, label in (("features", "identity features"),
                       ("cargo_production_line", "Cargo.toml `production` bundle at the slot commit"),
                       ("compact", "compact-on payload start (pre-#566 default 270336 B; any non-8192 value voids the run)"),
                       ("b264", "boundary R26-4 config oracle"),
                       ("a264", "anchor R26-4 config oracle (p610_stack, checked by the frozen p610 checker)"),
                       ("inv_cache", "inverted R30-8, cache arms"), ("inv_pool", "inverted R30-8, pool arms"),
                       ("bind", "positive bind evidence, pool-only arm"),
                       ("live", "live_bytes publication (design SS2.3)"), ("passport", "passport.txt"),
                       ("grid", "record grid"), ("unique_grid", "unique grid keys"),
                       ("smaps_errors", "smaps_errors == 0"),
                       ("checksum", "checksum invariance (judge checksum includes the touch pattern and is ""identical across arms; verified against the records before printing)")):
        lines.append("- %s: %s" % (label, an["oracle"][key]))
    lines.append("- render-vs-archived: the slot render matched the archived p613_reduced_summary.txt byte for byte")
    add("oracles", "\n".join(lines))
    add("host", "\n".join(["### Host facts (GENERATED; one runner VM)", ""]
                          + ["- %s: %s" % (k, an["host"][k]) for k in
                             ("host", "kernel", "cpu", "thp", "libc", "rustc", "cargo", "mimalloc",
                              "cargo_lock_sha256", "binary_sha256")]))
    # ---- shared boundary/anchor table builder ----
    def pair_table(arms, heading):
        out = [heading, "",
               "| scenario | arm | substantial vs sefer (design SS3) | sefer med / arm med (mi blocks, bytes) | "
               "ratio (mi) | delta (mi, MiB) | delta (mi, %) | sefer med / arm med (sys blocks, bytes) | ratio (sys) "
               "| delta (sys, MiB) | delta (sys, %) | mem rule vs mi | mem rule vs sys | gap closure of sefer-sys "
               "(sys blocks) | time GM vs mi [95% CI] (info) | time GM vs sys [95% CI] (info) |",
               "|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---|---|---:|---|---|"]
        for s in SCENARIOS:
            for arm in arms:
                r = an["results"][s][arm]
                v_mi, v_sys = r["vs_sefer"]["mi"], r["vs_sefer"]["sys"]
                t_mi, t_sys = r["mi"]["time"], r["sys"]["time"]
                gc = r["gap_closure"]["sys"]
                out.append("| %s | %s | %s | %.0f / %.0f | %.4f | %+.1f | %+.2f%% | %.0f / %.0f | %.4f | %+.1f ""| %+.2f%% | %s | %s | %s | %.4f [%.4f, %.4f] | %.4f [%.4f, %.4f] |" % (
                               s, arm, "YES" if r["vs_sefer"]["substantial"] else "no",
                               v_mi["b"], v_mi["a"], v_mi["ratio"], v_mi["delta_bytes"] / MIB,
                               v_mi["delta_bytes"] / v_mi["b"] * 100.0,
                               v_sys["b"], v_sys["a"], v_sys["ratio"], v_sys["delta_bytes"] / MIB,
                               v_sys["delta_bytes"] / v_sys["b"] * 100.0,
                               "BREACH" if r["mi"]["rss"]["breach"] else "no breach",
                               "BREACH" if r["sys"]["rss"]["breach"] else "no breach",
                               "%.3f" % gc if gc is not None else "n/a",
                               t_mi["gm"], t_mi["ci_low"], t_mi["ci_high"],
                               t_sys["gm"], t_sys["ci_low"], t_sys["ci_high"]))
        return out
    add("boundary", "\n".join(pair_table(BOUNDARY_ARMS,
        "### Boundary arms vs `sefer` (GENERATED; design SS3: the boundary arms `sefer_cache_off`/`sefer_pool_off`"
        "/`sefer_floor` bound what retention flags SS3.7.1/SS3.7.2 could ever return; medians are the frozen tool's "
        "per-comparator-block pairing, 14 arm records vs 14 `sefer` records in that comparator's blocks; bytes "
        "exact, MiB display only; delta%% numerator = arm median minus sefer median, denominator = sefer median; "
        "substantial = design SS3 frozen rule: median peak lower by >= 10%% AND >= 16 MiB in BOTH comparator block "
        "pairs; the dual memory rule vs sys/mi (> %.2f AND > %d MiB) is shown INFORMATIVELY; time columns are "
        "INFORMATIONAL ONLY (slot estimator: GM of per-round block-mean ns_per_op log ratios, 95%% Student-t ""interval df = 6; NOT the owner's pairwise wording; `sefer_cache_off`'s time column is an UPPER bound of "
        "the SS3.7.1 flag cost because the arm also destroys slot reuse); gap closure = (sefer_med - arm_med)/"
        "(sefer_med - sys_med) on sys blocks (frozen tool))" % (SLOT.RATIO_MAX, SLOT.DELTA_MAX // MIB))))
    add("anchors", "\n".join(pair_table(ANCHOR_ARMS,
        "### Within-run anchors (GENERATED; P610 arms as within-run outcome-D anchors only -- NOT a re-sweep, "
        "no new conclusion about these arms)")))
    lines = ["### Outcome (GENERATED; design SS3, computed by the frozen p613_slot_tools.outcome from within-run ""data only)", "", "outcome (design SS3): %s" % letter]
    if not h3:
        lines.append("- H3 artifact guard: no boundary arm lowers the %s control (OK)" % CONTROL)
    else:
        for arm in h3:
            lines.append("- WARNING (H3 artifact guard): %s lowers the %s control peak — a structural artifact, ""not retention" % (arm, CONTROL))
    for arm in BOUNDARY_ARMS:
        lines.append("- %s substantial in: %s" % (arm, ", ".join(sub_scen[arm]) or "none"))
    for arm in ANCHOR_ARMS:
        lines.append("- anchor %s substantial in: %s (within-run reference only; no new conclusion about this arm)"
                     % (arm, ", ".join(s for s in SLOT.BREACHING_SCENARIOS
                                       if an["results"][s][arm]["vs_sefer"]["substantial"]) or "none"))
    lines.append("- D form (a) (boundary arm substantial somewhere its same-axis anchor is not): %s"
                 % (("fired: %s" % "; ".join(form_a)) if form_a else "not fired"))
    lines.append("- D form (b) (sefer_floor median higher than a single-axis boundary outside the 0.05%% noise ""band; evaluated over %d breaching scenarios x 2 axis boundary arms = %d comparisons): %s"
                 % (len(SLOT.BREACHING_SCENARIOS), oc["form_b_evaluated"],
                    ("fired: %s" % "; ".join(form_b)) if form_b
                    else "not fired (0/%d)" % oc["form_b_evaluated"]))
    lines.append("- D contradiction list (frozen tool): %s" % ("; ".join(d_hits) if d_hits else "none"))
    lines.append("- Design note: by design SS3, D means stop and reconcile before any flag work; this report ""records the letter as computed and does NOT override it; no outcome changes any default.")
    lines.append("- Note: sefer_floor is the combined ceiling of both axes and never counts as a second mechanism ""of its own; time columns are informational (estimator caveat in the boundary block).")
    lines.append("- The A/B/C branch is overridden by D when any D hit fires (frozen rule order).")
    add("outcome", "\n".join(lines))
    # ---- decomposition ----
    lines = ["### Retention share of the peak (GENERATED; design SS1-SS2.3, BY MEASURED DATA -- the P613 question)",
             "", "Medians over ALL records of the arm in the scenario (sefer 28, sefer_floor 28, sys 84, mi 84 ""records; a different partition of the same records than the per-comparator-block medians of the "
                 "boundary table). `live_bytes` is the single constant published on every P613 boundary record (84 "
                 "per scenario), asserted identical across the three boundary arms. Every DERIVED quantity is "
                 "marked DERIVED with its exact numerator and denominator; every percent names numerator and "
                 "denominator. `live_bytes` is a sampled maximum of Run.live at existing sampler boundaries, so "
                 "VmHWM (continuous) can exceed it -- it is a LOWER bound on live-at-peak, hence the derived "
                 "retention shares are UPPER bounds (design SS2.3). END-TOUCH caveat (SS1.1) applies to "
                 "large/wild/phase.", "",
             "| scenario | sefer median (B) | sefer_floor median (B) | live_bytes (B; sampled max of Run.live) | "
             "sys median (B) | mi median (B) | DERIVED retained = sefer - floor (B) | retained (MiB) | retained "
             "share of sefer peak (numerator = sefer - floor, denominator = sefer median) | DERIVED structural "
             "residual = floor - live (B) | structural residual (MiB) | DERIVED System overhead = sys - live (B) | "
             "System overhead (MiB) | DERIVED gap closure (sefer - floor)/(sefer - sys) (numerator / denominator) "
             "| gap closure (%) | live-set reading |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|"]
    for s in SCENARIOS:
        dc = an["decomp"][s]
        share = ("%.4f%%" % float(dc["share"])) if dc["share"] is not None else "n/a"
        lines.append("| %s | %.0f | %.0f | %.0f | %.0f | %.0f | %.0f | %.1f | %s | %.0f | %.1f | %.0f | %.1f ""| %s | %.4f%% | %s |" % (
                         s, float(dc["sefer"]), float(dc["floor"]), float(dc["live"]), float(dc["sys"]),
                         float(dc["mi"]), float(dc["retained"]), float(dc["retained"]) / MIB, share,
                         float(dc["structural"]), float(dc["structural"]) / MIB, float(dc["sys_overhead"]),
                         float(dc["sys_overhead"]) / MIB, _fmt_closure(dc["closure"]),
                         float(dc["closure"]) * 100 if dc["closure"] is not None else 0.0, LIVE_READING[s]))
    lines += ["", "Per-scenario measured live_bytes vs the design SS1.1 derived bounds:"]
    for s in SCENARIOS:
        lines.append("- %s: live_bytes %d B -- %s" % (s, an["live_by_scenario"][s], an["live_status"][s]))
    _hi = LIVE_BOUNDS["large"][1]
    _live = an["live_by_scenario"]["large"]
    if _live > _hi:
        lines.append("- large: live_bytes %d B exceeds the SS1.1 fill-interval upper end %d B by %d B (%.2f MiB); ""`live_bytes` is the max over ALL existing sampler boundaries, which for `large` include the "
                     "post-fill replacement loop's samples (`examples/g1_wild_judge/scenarios.rs`: 5,000 free+alloc ""replacements after fill; code reading, explanation INFERRED) -- observed, not a tool verdict."
                     % (_live, _hi, _live - _hi, (_live - _hi) / MIB))
    add("decomposition", "\n".join(lines))
    # ---- mechanisms ----
    lines = ["### Mechanism table (GENERATED; R26-4 / inverted R30-8 class: resolved configs + activation ""counters; medians over ALL 28 records of an arm in a scenario; boundary counters read from the "
             "judge's `p613_stack` oracle object, anchor counters from `p610_stack`, sefer counters from the "
             "judge's same-named top-level fields -- DIFFERENT judge fields, never pooled; DESCRIPTIVE -- no rule "
             "attaches)", "", "Resolved configs (constant across each arm's 168/168 records; for boundary arms "
             "`cached_used_bytes` is excluded from the constant set because it varies post-run):", ""]
    for arm in TABLE_ARMS:
        cfg = an["arm_cfg"][arm]
        if arm in BOUNDARY_ARMS:
            lines.append("- %s resolved config (constant across 168/168 records): requested %s ""resolved_cache(ex-cached_used) %s resolved_pool %s"
                         % (arm, dumps(cfg["requested"]), dumps(cfg["resolved_cache_no_cached_used"]),
                            dumps(cfg["resolved_pool"])))
        else:
            lines.append("- %s resolved config (constant across 168/168 records): requested %s resolved %s"
                         % (arm, dumps(cfg["requested"]), dumps(cfg["resolved"])))
    lines += ["", "| scenario | arm | resolved config (constant) | conflicts_delta == 0 | median ""seg_reserved_delta | median seg_released_delta | median p381 large-cache hits | median "
                  "small-pool reuses | median cached_used_bytes (post-run) | live_bytes | sefer median "
                  "seg_reserved | sefer median seg_released | sefer median p381 hits | sefer median "
                  "cached_used_bytes |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    def cfg_short(arm):
        c = an["arm_cfg"][arm]
        if arm in BOUNDARY_ARMS:
            return "req %s; res_cache(ex-cu) %s; res_pool %s" % (dumps(c["requested"]),
                                                                 dumps(c["resolved_cache_no_cached_used"]),
                                                                 dumps(c["resolved_pool"]))
        return "req %s; res %s" % (dumps(c["requested"]), dumps(c["resolved"]))
    for s in SCENARIOS:
        sf = an["mech"][(s, "sefer")]
        for arm in TABLE_ARMS:
            mk = an["mech"][(s, arm)]
            cu = ("%.0f" % float(mk["cached_used"])) if mk["cached_used"] is not None else "n/a"
            lines.append("| %s | %s | %s | %d/%d | %.0f | %.0f | %.0f | %.0f | %s | %s | %.0f | %.0f | %.0f ""| %.0f |" % (s, arm, cfg_short(arm), mk["conflicts0"], mk["n"],
                                       float(mk["seg_reserved"]), float(mk["seg_released"]),
                                       float(mk["p381_hits"]), float(mk["pool_reuses"]), cu,
                                       ("%.0f" % float(mk["live"])) if mk["live"] is not None else "n/a",
                                       float(sf["seg_reserved"]), float(sf["seg_released"]),
                                       float(sf["p381_hits"]), float(sf["cached_used"])))
    lines += ["", "sefer anchor (per scenario; sefer carries the production defaults):"]
    for s in SCENARIOS:
        sf = an["mech"][(s, "sefer")]
        lines.append("- %s: adaptive ceiling resolved %s segments; resolved large-cache headroom %s B; median ""seg_reserved %.0f, seg_released %.0f, p381 hits %.0f, cached_used_bytes %.0f over %d records"
                     % (s, sf["ceiling"], sf["headroom"], float(sf["seg_reserved"]), float(sf["seg_released"]),
                        float(sf["p381_hits"]), float(sf["cached_used"]), sf["n"]))
    add("mechanisms", "\n".join(lines))
    # ---- read block: deterministic prose derived from the SAME cells ----
    lines = ["### Read of the table (GENERATED; computed from the SAME cells/tables the boundary, anchors, ""outcome and decomposition blocks print; the prose, OPEN_ITEMS cards and CHANGELOG may quote ONLY "
             "from this block)", ""]
    def _pct(arm, s, c):
        v = an["results"][s][arm]["vs_sefer"][c]
        return v["delta_bytes"] / v["b"] * 100.0
    for arm in TABLE_ARMS:
        cells = [(s_, c_, _pct(arm, s_, c_)) for s_ in SCENARIOS for c_ in COMPS]
        substantial = [s_ for s_ in SLOT.BREACHING_SCENARIOS if an["results"][s_][arm]["vs_sefer"]["substantial"]]
        parts = []
        if substantial:
            bits = ["%s: vs mi %+.2f%% (%+.1f MiB), vs sys %+.2f%% (%+.1f MiB)"
                    % (s_, _pct(arm, s_, "mi"), an["results"][s_][arm]["vs_sefer"]["mi"]["delta_bytes"] / MIB,
                       _pct(arm, s_, "sys"), an["results"][s_][arm]["vs_sefer"]["sys"]["delta_bytes"] / MIB)
                    for s_ in substantial]
            parts.append("SUBSTANTIAL (design SS3) vs sefer in %s (%s)" % (", ".join(substantial), "; ".join(bits)))
        else:
            parts.append("not substantial in any breaching scenario")
        within = [s_ for s_ in SCENARIOS if all(abs(_pct(arm, s_, c_)) <= READ_TOL_PCT for c_ in COMPS)]
        parts.append("within +/-%.2f%% of sefer in %s" % (READ_TOL_PCT, ", ".join(within) or "no scenario"))
        outside = [s_ for s_ in SCENARIOS if s_ not in substantial and s_ not in within]
        if outside:
            parts.append("outside the band but NOT substantial: %s"
                         % "; ".join("%s: vs mi %+.2f%%, vs sys %+.2f%%" % (s_, _pct(arm, s_, "mi"),
                                                                            _pct(arm, s_, "sys"))
                                     for s_ in outside))
        parts.append("max |deviation| over the 12 scenario/comparator cells: %.2f%%"
                     % max(abs(p) for _, _, p in cells))
        lines.append("- %s %s: %s." % ("boundary arm" if arm in BOUNDARY_ARMS else "anchor arm",
                                       arm, "; ".join(parts)))
    grow = [s_ for s_ in ("growmix", "regrow", CONTROL) if s_ in SCENARIOS]
    gdev = max(abs(_pct(a_, s_, c_)) for s_ in grow for a_ in SLOT.SCENARIO_ARMS for c_ in COMPS)
    lines.append("- growmix/regrow/%s (the scenarios where the P610 lean arms stayed within the band): max ""|deviation| across all %d sefer-family arms and both comparators: %.2f%%; none is substantial "
                 "there." % (CONTROL, len(SLOT.SCENARIO_ARMS), gdev))
    if d_hits:
        lines.append("- outcome letter (design SS3): %s; D fired: %s." % (letter, "; ".join(d_hits)))
    else:
        lines.append("- outcome letter (design SS3): %s; no D form fired (form (b) evaluated over %d comparisons, ""0 hits)." % (letter, oc["form_b_evaluated"]))
    lines.append("- D = stop and reconcile before any flag work; not overridden.")
    if h3:
        lines.append("- H3 artifact guard: WARNING -- %s lower(s) the %s control peak (structural artifact, not ""retention)." % (", ".join(h3), CONTROL))
    else:
        lines.append("- H3 artifact guard: no boundary arm lowers the %s control (OK)." % CONTROL)
    for s in SCENARIOS:
        dc = an["decomp"][s]
        marker = " [END-TOUCH caveat SS1.1: live bound NOT tight]" if s in LIVE_END_TOUCH else ""
        lines.append("- %s: sefer median %.0f B, floor median %.0f B, live_bytes %d B, sys median %.0f B, mi ""median %.0f B; DERIVED retained = sefer - floor = %.0f B (%.1f MiB), share of sefer peak "
                     "(numerator = sefer - floor, denominator = sefer median) = %.4f%%; DERIVED gap closure "
                     "(sefer - floor)/(sefer - sys) = %s; DERIVED structural residual = floor - live = %.0f B "
                     "(%.1f MiB); DERIVED System overhead = sys - live = %.0f B (%.1f MiB).%s"
                     % (s, float(dc["sefer"]), float(dc["floor"]), int(dc["live"]), float(dc["sys"]),
                        float(dc["mi"]), float(dc["retained"]), float(dc["retained"]) / MIB,
                        float(dc["share"]) if dc["share"] is not None else 0.0, _fmt_closure(dc["closure"]),
                        float(dc["structural"]), float(dc["structural"]) / MIB, float(dc["sys_overhead"]),
                        float(dc["sys_overhead"]) / MIB, marker))
    add("read", "\n".join(lines))
    return blocks
def write_summary_csv(an):
    oc = an["outcome"]
    ids = [RUN_ID, SLOT_COMMIT, SLOT_TREE, SOURCE_COMMIT, SOURCE_TREE, an["ident"]["features"],
           an["host"]["cpu"], an["host"]["kernel"]]
    for v in (SLOT_COMMIT, SLOT_TREE, SOURCE_COMMIT, SOURCE_TREE):
        if len(v) != 40 or any(c not in "0123456789abcdef" for c in v): fail("CSV identity column is not 40-hex: %s" % v)
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["run_id", "slot_commit", "slot_tree", "source_commit", "source_tree", "features", "cpu",
                    "kernel", "records", "rounds", "scenario", "arm", "comparator",
                    "arm_median_peak_rss_bytes", "comp_median_peak_rss_bytes", "ratio", "delta_mib",
                    "delta_percent", "memory_verdict", "substantial_vs_sefer", "gap_closure_sys", "time_gm",
                    "time_ci_low", "time_ci_high", "decomp_sefer_median_bytes", "decomp_floor_median_bytes",
                    "decomp_live_bytes", "decomp_sys_median_bytes", "decomp_mi_median_bytes",
                    "decomp_retained_bytes", "decomp_retained_mib", "decomp_retained_pct_of_sefer",
                    "decomp_structural_residual_bytes", "decomp_structural_residual_mib",
                    "decomp_system_overhead_bytes", "decomp_system_overhead_mib", "decomp_gap_closure_pct",
                    "outcome_letter", "d_form_a_hits", "d_form_b_hits"])
        for s in SCENARIOS:
            dc = an["decomp"][s]
            shared = ["%.0f" % float(dc["sefer"]), "%.0f" % float(dc["floor"]), "%d" % int(dc["live"]),
                      "%.0f" % float(dc["sys"]), "%.0f" % float(dc["mi"]), "%.0f" % float(dc["retained"]),
                      "%.1f" % (float(dc["retained"]) / MIB),
                      "%.4f" % (float(dc["share"]) if dc["share"] is not None else 0.0),
                      "%.0f" % float(dc["structural"]), "%.1f" % (float(dc["structural"]) / MIB),
                      "%.0f" % float(dc["sys_overhead"]), "%.1f" % (float(dc["sys_overhead"]) / MIB),
                      "%.4f" % (float(dc["closure"]) * 100 if dc["closure"] is not None else 0.0),
                      oc["letter"], str(len(oc["form_a"])), str(len(oc["form_b"]))]
            for arm in SLOT.SCENARIO_ARMS:
                for comp in COMPS:
                    c = an["cells"][(s, arm, comp)]
                    v = an["results"][s][arm]["vs_sefer"][comp]
                    gc = an["results"][s][arm]["gap_closure"]["sys"]
                    w.writerow(ids + [str(len(an["rows"])), 7, s, arm, comp, "%.0f" % c["a"], "%.0f" % c["b"],
                                      "%.4f" % c["ratio"], "%+.1f" % c["delta_mib"],
                                      "%+.2f" % (v["delta_bytes"] / v["b"] * 100.0), c["verdict"],
                                      "yes" if v["substantial"] else "no",
                                      ("%.3f" % gc) if gc is not None else "",
                                      "%.4f" % c["gm"], "%.4f" % c["ci_low"], "%.4f" % c["ci_high"]] + shared)
    data = SUMMARY_CSV.read_bytes()
    if b"\r" in data: fail("CR byte in the written summary CSV")
    return data
def verify_manifest(manifest):
    if manifest.get("archive", {}).get("sha256") != sha256_file(ARCHIVE): fail("archive sha256 mismatch vs manifest.sha256.json")
    for key, want in (("run_id", RUN_ID), ("slot_commit", SLOT_COMMIT), ("slot_tree", SLOT_TREE),
                      ("source_commit", SOURCE_COMMIT), ("source_tree", SOURCE_TREE), ("carrier", CARRIER),
                      ("archive_tag", ARCHIVE_TAG), ("runner", RUNNER),
                      ("cargo_lock_sha256", CARGO_LOCK_EXPECTED)):
        if manifest.get(key) != want: fail("manifest %s mismatch: %r != %r" % (key, manifest.get(key), want))
    if SLOT_TREE == SOURCE_TREE: fail("slot tree and source tree must be recorded as DISTINCT")
    for key, want in (("journal_entries", N_RECORDS), ("raw_json_files", N_RECORDS),
                      ("stderr_files_skipped", N_RECORDS), ("stderr_total_bytes_skipped", 0)):
        if manifest.get(key) != want: fail("manifest %s mismatch: %r != %r" % (key, manifest.get(key), want))
    if manifest.get("binary_files_skipped") != ["g1_wild_judge"]: fail("manifest binary_files_skipped mismatch")
    if ARCHIVE.stat().st_size >= 2 * MIB: fail("archive exceeds the 2 MiB bound")
def extract_archive():
    if not ARCHIVE.is_file(): fail("no committed archive: %s" % ARCHIVE)
    if not MANIFEST.is_file(): fail("no archive manifest: %s" % MANIFEST)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    verify_manifest(manifest)
    members = manifest.get("members", {})
    tmp = tempfile.mkdtemp(prefix="p613_digest_extract_")
    with tarfile.open(ARCHIVE, "r:gz") as tf:
        infos = tf.getmembers()
        if sorted(i.name for i in infos) != sorted(members): fail("archive members do not match the manifest member set exactly")
        for info in infos:
            if info.issym() or info.islnk() or not info.isfile(): fail("non-regular archive member: %s" % info.name)
            base = info.name.rsplit("/", 1)[-1]
            if base.startswith("g1_wild_judge") or base.endswith(".stderr") or base == "__pycache__": fail("forbidden archive member: %s" % info.name)
            meta = members[info.name]
            data = tf.extractfile(info).read()
            if len(data) != meta.get("bytes") or sha256_bytes(data) != meta.get("sha256"): fail("member sha256/bytes mismatch vs manifest: %s" % info.name)
            (pathlib.Path(tmp) / info.name).write_bytes(data)
    return pathlib.Path(tmp), manifest
def cmd_default():
    d, _manifest = extract_archive()
    an = analyze_dir(d)
    for name, text in generated_blocks(an):
        print(render_block(name, text))
        print()
    csv_bytes = write_summary_csv(an)
    if b"\r" in csv_bytes: fail("CR byte in the written summary CSV")
    print("# summary CSV written: %s" % SUMMARY_CSV.name)
    print("# slot render matched the archived p613_reduced_summary.txt byte for byte")
    return 0
def extract_report_blocks():
    text = REPORT.read_text(encoding="utf-8")
    pattern = re.compile(r"<!-- GENERATED:%s:([a-z0-9_]+) BEGIN -->\n(.*?)\n<!-- GENERATED:%s:\1 END -->"
                         % (BLOCK_TAG, BLOCK_TAG), re.S)
    return {m.group(1): m.group(2) for m in pattern.finditer(text)}
def cmd_check():
    if not MANIFEST.is_file(): fail("no archive manifest: %s" % MANIFEST)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    verify_manifest(manifest)
    for p in sorted(RESULTS.iterdir()):
        if p.is_file() and not p.name.endswith(".tar.gz") and b"\r" in p.read_bytes(): fail("CR byte in results text file: %s" % p.name)
    d, _ = extract_archive()
    an = analyze_dir(d)
    blocks = dict(generated_blocks(an))
    report_blocks = extract_report_blocks()
    missing = sorted(set(blocks) - set(report_blocks))
    if missing: fail("report is missing GENERATED blocks: %s" % missing)
    for name, text in sorted(blocks.items()):
        if report_blocks[name] != text: fail("GENERATED block mismatch vs report: %s" % name)
    want_csv = write_summary_csv(an)
    if SUMMARY_CSV.read_bytes() != want_csv: fail("summary CSV on disk does not match regeneration")
    print("p613 digest --check: PASS (%d GENERATED blocks match report; archive %d bytes, %d members ""sha256-verified against manifest.sha256.json; summary CSV byte-matches; slot render matched the "
          "archived p613_reduced_summary.txt byte for byte)"
          % (len(blocks), ARCHIVE.stat().st_size, len(manifest.get("members", {}))))
    return 0
def cmd_pack(src_dir):
    src = pathlib.Path(src_dir)
    if not src.is_dir(): fail("--pack: source dir not found: %s" % src_dir)
    members, stderr_skipped, stderr_bytes_skipped, raw_json = [], 0, 0, 0
    for name in sorted(p.name for p in src.iterdir()):
        p = src / name
        if not p.is_file(): fail("--pack: unexpected non-file entry: %s" % name)
        if name.startswith("g1_wild_judge"):
            pass  # judge binary: never archived
        elif name.endswith(EXCLUDE_SUFFIX):
            stderr_skipped += 1
            stderr_bytes_skipped += p.stat().st_size
        else:
            if name.startswith("raw-") and name.endswith(".json"):
                raw_json += 1
            members.append((name, p.read_bytes()))
    member_names = [n for n, _ in members]
    for required in REQUIRED_MEMBERS:
        if required not in member_names: fail("--pack: artifact missing required file: %s" % required)
    for name, data in members:
        if b"\r" in data: fail("--pack: CR byte in artifact member %s" % name)
    if raw_json != N_RECORDS: fail("--pack: raw json count %d != %d" % (raw_json, N_RECORDS))
    journal_entries = sum(1 for line in dict(members)["journal.jsonl"].decode("utf-8").splitlines() if line.strip())
    if journal_entries != N_RECORDS: fail("--pack: journal entries %d != %d" % (journal_entries, N_RECORDS))
    if stderr_skipped != N_RECORDS: fail("--pack: stderr files %d != %d" % (stderr_skipped, N_RECORDS))
    if stderr_bytes_skipped != 0: fail("--pack: skipped stderr bytes %d != 0" % stderr_bytes_skipped)
    text = {name: data.decode("utf-8") for name, data in members}
    if text["commit.txt"].strip() != SLOT_COMMIT: fail("--pack: commit.txt mismatch")
    if text["tree.txt"].strip() != SLOT_TREE: fail("--pack: tree.txt mismatch")
    passport = dict(line.split("=", 1) for line in text["passport.txt"].splitlines() if "=" in line)
    if passport.get("tree_clean") != "true" or passport.get("seed") != "1" or passport.get("scale") != "1": fail("--pack: passport tree_clean/seed/scale mismatch")
    if text["features.txt"].strip() != SLOT.FEATURES: fail("--pack: features.txt mismatch")
    gz = gzip_bytes_deterministic(tar_bytes_deterministic(members))
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / ARCHIVE_NAME).write_bytes(gz)
    archive_sha = sha256_file(RESULTS / ARCHIVE_NAME)
    archive_bytes = (RESULTS / ARCHIVE_NAME).stat().st_size
    if archive_bytes >= 2 * MIB: fail("--pack: archive exceeds the 2 MiB bound (%d bytes); it must NOT be committed" % archive_bytes)
    cpu = ""
    for line in text["lscpu.txt"].splitlines():
        if line.startswith("Model name:"):
            cpu = line.split(":", 1)[1].strip()
    manifest = {"run_id": RUN_ID, "slot_commit": SLOT_COMMIT, "slot_tree": SLOT_TREE,
                "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE, "carrier": CARRIER,
                "archive_tag": ARCHIVE_TAG, "runner": RUNNER,
                "cargo_lock_sha256": text["cargo-lock.sha256"].split()[0],
                "host": text["host.txt"].strip(), "kernel": text["kernel.txt"].strip(), "cpu": cpu,
                "thp": text["thp.txt"].strip(), "libc": text["libc.txt"].strip(),
                "rustc": text["rustc.txt"].splitlines()[0].strip(), "cargo": text["cargo.txt"].strip(),
                "mimalloc": text["mimalloc-version.txt"].strip(),
                "binary_sha256": text["binary.sha256"].strip(),
                "archive": {"name": ARCHIVE_NAME, "sha256": archive_sha, "bytes": archive_bytes},
                "members": {name: {"sha256": sha256_bytes(data), "bytes": len(data)} for name, data in members},
                "journal_entries": journal_entries, "raw_json_files": raw_json,
                "stderr_files_skipped": stderr_skipped,
                "stderr_total_bytes_skipped": stderr_bytes_skipped,
                "binary_files_skipped": ["g1_wild_judge"],
                "note": ("the judge binary g1_wild_judge and the %d zero-byte *.stderr files are deliberately NOT ""archived (binary sha256 in binary.sha256; stderr count and total size recorded above); "
                         "the artifact holds only CI-runner paths /home/runner/... and the runner hostname -- "
                         "collected data, not build-machine paths; all text members are LF-only" % stderr_skipped)}
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print("p613 digest --pack: wrote %s (%d bytes, %d members) and %s (stderr skipped: %d files / %d bytes; ""raw json: %d)" % (ARCHIVE_NAME, archive_bytes, len(members), MANIFEST.name, stderr_skipped,
                             stderr_bytes_skipped, raw_json))
    return 0
def synthetic_run_dir(tmp_path):
    """A synthetic 2016-record P613 run dir for the selftest (temp only).
    Outcome A, no D hits: sefer_cache_off and sefer_floor substantial in large
    and wild with IDENTICAL medians (no D form (b)); sefer_lean_large also
    substantial there (no D form (a)); sefer_pool_off and sefer_lean_pool
    never substantial; grow1k equal across arms (H3 OK)."""
    sef_peak = {"growmix": 1300000000, "regrow": 650000000, "large": 900000000,
                "wild": 300000000, "phase": 400000000, "grow1k": 1100000000}
    low_peak = {"large": 400000000, "wild": 150000000}   # cache_off/floor/lean_large
    live = {"growmix": 1 << 30, "regrow": 512 << 20, "large": (1 << 30) + (1 << 20),
            "wild": (256 << 20) + (4 << 20) + 800000, "phase": (256 << 20) + (1 << 20) + 800000,
            "grow1k": 1 << 30}
    p613_req = {"sefer_cache_off": {"budget_bytes": 0, "headroom_bytes": SLOT.DEFAULT_HEADROOM_BYTES,
                                    "pool_segments": 4, "pool_byte_cap_bytes": 16777216},
                "sefer_pool_off": {"budget_bytes": SLOT.DEFAULT_HEADROOM_BYTES,
                                   "headroom_bytes": SLOT.DEFAULT_HEADROOM_BYTES,
                                   "pool_segments": 0, "pool_byte_cap_bytes": 0},
                "sefer_floor": {"budget_bytes": 0, "headroom_bytes": SLOT.DEFAULT_HEADROOM_BYTES,
                                "pool_segments": 0, "pool_byte_cap_bytes": 0}}
    lines = []
    order = [SLOT.order_line(i) for i in range(SLOT.N_RECORDS)]
    for i, oline in enumerate(order):
        comp, rd, pos, blk = oline.split("\t")
        scenario = SCENARIOS[i // SLOT.RECORDS_PER_SCENARIO]
        expected_arm = blk if pos in ("1", "4") else comp
        if expected_arm == "mi":
            peak = sef_peak[scenario] + 5000000
        elif expected_arm == "sys":
            peak = sef_peak[scenario] - 5000000
        elif expected_arm in ("sefer_cache_off", "sefer_floor", "sefer_lean_large") and scenario in low_peak:
            peak = low_peak[scenario]
        else:
            peak = sef_peak[scenario]
        rec = {"scenario": scenario, "arm": expected_arm, "round": int(rd), "block": comp,
               "position": int(pos), "seed": 1, "scale": 1, "ops": 2097152, "ns_per_op": 70.0 + i % 3,
               "peak_rss": peak, "end_rss": peak // 6, "checksum": 1073741824, "smaps_errors": 0,
               "sampling_ns": 425194, "ns_per_op_raw": 72.079, "binary_mode": "compact-on",
               "compact_prefix": {"binary_mode": "compact-on", "feature_enabled": True,
                                  "effective_compact": True,
                                  "payload_start_bytes": SLOT.PAYLOAD_START_COMPACT,
                                  "expected_payload_start_bytes": SLOT.PAYLOAD_START_COMPACT},
               "seg_reserved": 291, "seg_released": 0, "p381_large_cache_hits_delta": 0,
               "large_cache_config": {"cached_used_bytes": 4096 + (i % 5) * 512,
                                      "resolved_headroom_bytes": SLOT.DEFAULT_HEADROOM_BYTES},
               "p222_adaptive_ceiling_resolved": 32}
        if expected_arm in BOUNDARY_ARMS:
            cu = 0 if expected_arm in ("sefer_cache_off", "sefer_floor") else (i % 7) * 1024
            rec["p613_stack"] = {"arm": expected_arm, "requested": dict(p613_req[expected_arm]),
                                 "resolved_cache": {"saved_budget_bytes": 0
                                                    if expected_arm != "sefer_pool_off"
                                                    else SLOT.DEFAULT_HEADROOM_BYTES,
                                                    "cached_used_bytes": cu,
                                                    "headroom_bytes": SLOT.DEFAULT_HEADROOM_BYTES},
                                 "resolved_pool": None if expected_arm == "sefer_cache_off"
                                 else {"pool_cap_segments": 0, "adaptive_pool_ceiling_segments": 0},
                                 "config_conflicts_delta": 0, "seg_reserved_delta": 291,
                                 "seg_released_delta": 0, "p381_large_cache_hits_delta": 0,
                                 "small_pool_reuses_delta": 0, "live_bytes": live[scenario]}
        elif expected_arm == "sefer_lean_pool":
            rec["p610_stack"] = {"arm": expected_arm,
                                 "requested": {"pool_segments": 4, "pool_byte_cap_bytes": 16777216,
                                               "adaptive_pool_segments": 4,
                                               "adaptive_pool_byte_cap_bytes": 16777216},
                                 "resolved": {"pool_cap_segments": 4, "adaptive_pool_ceiling_segments": 4},
                                 "config_conflicts_delta": 0, "seg_reserved_delta": 291,
                                 "seg_released_delta": 0, "small_pool_reuses_delta": 0,
                                 "p381_large_cache_hits_delta": 0}
        elif expected_arm == "sefer_lean_large":
            rec["p610_stack"] = {"arm": expected_arm,
                                 "requested": {"budget_bytes": 67108864, "headroom_bytes": 67108864},
                                 "resolved": {"saved_budget_bytes": 67108864,
                                              "effective_budget_bytes": 67108864, "headroom_bytes": 67108864},
                                 "config_conflicts_delta": 0, "seg_reserved_delta": 291,
                                 "seg_released_delta": 0, "small_pool_reuses_delta": 0,
                                 "p381_large_cache_hits_delta": 3000 if scenario in ("large", "wild") else 0}
        lines.append(json.dumps(rec, sort_keys=True))
    d = tmp_path / "run"
    d.mkdir()
    for name, data in (("journal.jsonl", "\n".join(lines) + "\n"),
                       ("order.txt", "\n".join(order) + "\n"),
                       ("features.txt", SLOT.FEATURES + "\n"),
                       ("cargo-production-line.txt", 'production = ["alloc-global", "compact-segment-prefix"]\n'),
                       ("commit.txt", SLOT_COMMIT + "\n"), ("tree.txt", SLOT_TREE + "\n"),
                       ("cargo-lock.sha256", CARGO_LOCK_EXPECTED + "  Cargo.lock\n"),
                       ("passport.txt", "tree_clean=true\nseed=1\nscale=1\n"),
                       ("host.txt", "synthetic-host\n"), ("kernel.txt", "synthetic-kernel\n"),
                       ("lscpu.txt", "Model name: synthetic-cpu\n"), ("thp.txt", "always [madvise] never\n"),
                       ("libc.txt", "glibc synthetic\n"), ("rustc.txt", "rustc synthetic\n"),
                       ("cargo.txt", "cargo synthetic\n"),
                       ("mimalloc-version.txt", 'version = "0.1.52"\n'),
                       ("binary.sha256", BINARY_SHA_EXPECTED + "  target/p613/g1_wild_judge\n")):
        (d / name).write_text(data, encoding="utf-8", newline="\n")
    return d
def cmd_selftest():
    # 1. design-SS3 substantiality thresholds from both sides (frozen tool rules)
    assert SLOT.substantial([1800 * MIB] * 2, [2000 * MIB])["substantial"] is True
    assert SLOT.substantial([1800 * MIB + 1] * 2, [2000 * MIB])["substantial"] is False
    assert SLOT.substantial([90 * MIB] * 2, [100 * MIB])["substantial"] is False
    assert SLOT.substantial([84 * MIB] * 2, [100 * MIB])["substantial"] is True
    # 2. worse_than boundary (0.05% noise band)
    assert not SLOT.worse_than([100 * MIB] * 2, [100 * MIB]), "equal: not worse"
    assert not SLOT.worse_than([100 * MIB + 1000] * 2, [100 * MIB]), "inside the 0.05% band: not worse"
    assert SLOT.worse_than([101 * MIB] * 2, [100 * MIB]), "1% above: worse"
    with tempfile.TemporaryDirectory(prefix="p613_digest_selftest_") as tmp:
        tmp_path = pathlib.Path(tmp)
        # 3. synthetic run through the SAME analyze pipeline (temp only)
        d = synthetic_run_dir(tmp_path)
        ident = SLOT.load_identity(d)
        rendered = SLOT.render(ident, SLOT.reduce_run(SLOT.load_records(
            (d / "journal.jsonl").read_text(encoding="utf-8").splitlines(),
            (d / "order.txt").read_text(encoding="utf-8").splitlines())))
        (d / "p613_reduced_summary.txt").write_text(rendered, encoding="utf-8", newline="\n")
        an = analyze_dir(d)
        if an["outcome"]["letter"] != "A" or an["outcome"]["d_hits"]: fail("selftest: synthetic run is not a clean outcome A: %r" % (an["outcome"],))
        n_cells = len(SCENARIOS) * len(SLOT.SCENARIO_ARMS) * len(COMPS)
        if len(an["cells"]) != n_cells or n_cells != 72: fail("selftest: cell count %d != 72" % len(an["cells"]))
        for key, want in (("compact", N_SEFER_FAMILY), ("b264", N_BOUNDARY), ("a264", N_ANCHORS),
                          ("inv_cache", 336), ("inv_pool", 336), ("bind", 168), ("live", N_BOUNDARY)):
            if an["oracle_counts"][key] != (want, want): fail("selftest: oracle count %s = %r != (%d, %d)" % (key, an["oracle_counts"][key], want, want))
        # 4. a MUTATED rendered summary must be rejected byte-for-byte
        mutated = rendered.replace("no breach", "BREACH", 1)
        if mutated == rendered: fail("selftest: mutation did not change the rendered summary")
        (d / "p613_reduced_summary.txt").write_text(mutated, encoding="utf-8", newline="\n")
        try:
            analyze_dir(d)
        except Fail:
            pass
        else:
            fail("selftest: byte-check accepted a mutated rendered summary")
        (d / "p613_reduced_summary.txt").write_text(rendered, encoding="utf-8", newline="\n")
        # 5. MUTATED GENERATED blocks are distinguished by the report-block regex
        blocks = dict(generated_blocks(an))
        pattern = re.compile(r"<!-- GENERATED:%s:([a-z0-9_]+) BEGIN -->\n(.*?)\n<!-- GENERATED:%s:\1 END -->"
                             % (BLOCK_TAG, BLOCK_TAG), re.S)
        for mutated_name in ("outcome", "decomposition", "read"):
            text = blocks[mutated_name]
            bad = text.replace("(OK)", "(MUTATED)", 1)
            if bad == text:
                bad = text.replace("not substantial", "SUBSTANTIAL-MUTATED", 1)
            if bad == text:
                bad = text.replace(" | 0 |", " | 1 |", 1)
            if bad == text:
                bad = text + "\n- mutated line"
            fake_report = render_block(mutated_name, bad) + "\n" + "\n".join(
                render_block(n, t) for n, t in blocks.items() if n != mutated_name)
            found = {m.group(1): m.group(2) for m in pattern.finditer(fake_report)}
            if found[mutated_name] == blocks[mutated_name]: fail("selftest: mutated block not distinguished (%s)" % mutated_name)
            if found[mutated_name] != bad: fail("selftest: block extraction broken (%s)" % mutated_name)
        # 6. deterministic tar + gzip round-trip / determinism
        data = b'{"x":1}\n' * 100
        if gzip_bytes_deterministic(data) != gzip_bytes_deterministic(data): fail("selftest: gzip output not deterministic")
        gz = gzip_bytes_deterministic(tar_bytes_deterministic([("a.txt", b"hello\n")]))
        with tarfile.open(fileobj=io.BytesIO(gzip.decompress(gz)), mode="r") as tf:
            if tf.getnames() != ["a.txt"] or tf.extractfile("a.txt").read() != b"hello\n": fail("selftest: deterministic tar round-trip failed")
        if tar_bytes_deterministic([("a.txt", b"x\n"), ("b.txt", b"y\n")]) != \
                tar_bytes_deterministic([("a.txt", b"x\n"), ("b.txt", b"y\n")]):
            fail("selftest: tar assembly not deterministic")
        # 7. wrong commit.txt must be rejected by analyze_dir
        (d / "commit.txt").write_text("f" * 40 + "\n", encoding="utf-8", newline="\n")
        try:
            analyze_dir(d)
        except Fail:
            pass
        else:
            fail("selftest: wrong commit.txt accepted")
    print("p613 digest --selftest: PASS (all controls ran inside a temp dir; real results/, report and summary ""CSV untouched)")
    return 0
def main(argv):
    try:
        if not argv:
            return cmd_default()
        if argv[0] == "--check":
            return cmd_check()
        if argv[0] == "--pack":
            if len(argv) == 2:
                return cmd_pack(argv[1])
            if len(argv) == 3 and argv[1] == "--src":
                return cmd_pack(argv[2])
            fail("usage: --pack SRC_DIR (or --pack --src SRC_DIR)")
        if argv[0] == "--selftest":
            return cmd_selftest()
        fail("unknown mode %r" % argv[0])
    except (Fail, OSError, Exception) as exc:  # fail-closed incl. frozen Invalid/Void
        print("p613_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1
if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
