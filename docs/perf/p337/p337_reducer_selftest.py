"""P337 reducer selftest: synthetic 32400-record fixture builder + negative
controls. Split out of p337_reducer.py (project <=1000-line rule) and loaded
by it via importlib from the reducer's directory, so `python3 -I
p337_reducer.py --selftest` works (-I never adds the script dir to
sys.path). Cargo-free, stdlib-only. Reducer symbols (constants, parse/
build/check pipeline) are INJECTED into this module's globals by the loader
right after exec_module and BEFORE selftest() runs; nothing here touches
them at module level."""
import gzip
import json
import os
import tempfile


def _thp_obj(arm):
    min_b = DEFAULT_MIN_BYTES if arm == "sefer" else CONFIGURED_MIN_BYTES
    extent = {"sefer-usable-prefix": "UsablePrefix",
              "sefer-alloc-only": "UsablePrefix"}.get(arm, "PayloadPrefix")
    origins = {"sefer-usable-prefix": "Both",
               "sefer-realloc-move": "ReallocMoveOnly",
               "sefer-alloc-only": "AllocOnly"}.get(arm, "Both")
    grad = _gradient_debug(CAUTIOUS_FIELDS)
    t = lambda: {"mode": "Always", "min_bytes": min_b, "budget_bytes": 0,
                 "gradient": grad, "extent": extent, "origins": origins}
    return {"requested": t(), "resolved": t(), "process": t(),
            "config_conflicts_delta": 0, "tuple_conflicts_delta": 0,
            "advised_bytes_delta": 32768, "charged_bytes_delta": 0}


def _telemetry(arm, cell):
    """Fixture telemetry matching the EXPECTED_ATTEMPTS oracle exactly:
    z1m-fresh UsablePrefix alloc 4 MiB per attempt (positive count is
    cache-dependent; the fixture picks 5), z1m-warm alloc zero, COLD and
    WARM x2 UsablePrefix/Both realloc_move exactly ONE attempt with 8 MiB
    each, x2 ReallocMoveOnly/PayloadPrefix exactly once with 4 MiB (cold
    and warm), AllocOnly no realloc_move, default sefer all zero
    everywhere."""
    if arm == "mi":
        return None
    alloc_att = 0
    if arm in ("sefer-alloc-only", "sefer-usable-prefix"):
        if cell == "z1m-fresh":
            alloc_att = 5  # dynamic positive; bytes exact 4 MiB per attempt
    rm_att, rm_bytes = 0, None
    if cell in X2_CELLS:
        if arm == "sefer-usable-prefix":
            # Synthetic positive: exactly 1 attempt / 8 MiB on cold AND warm.
            rm_att, rm_bytes = 1, RM_X2_USABLE_BYTES
        elif arm == "sefer-realloc-move":
            rm_att, rm_bytes = 1, RM_X2_PAYLOAD_BYTES
    def _rm_total(att, pb):
        return sum(pb) if isinstance(pb, tuple) else att * pb
    return {"alloc": {"attempts": alloc_att,
                      "submitted_bytes": alloc_att * ALLOC_USABLE_ATTEMPT_BYTES},
            "realloc_move": {"attempts": rm_att,
                             "submitted_bytes": _rm_total(rm_att, rm_bytes) if rm_att else 0}}


def _mk_data(arm, cell, rep):
    ops = CELL_OPS[cell]
    base = {"mi": 9.0, "sefer": 10.0, "sefer-usable-prefix": 11.0,
            "sefer-realloc-move": 12.0, "sefer-alloc-only": 13.0}[arm]
    return {
        "arm": arm, "workload": WORKLOAD, "cell": cell, "ops": ops,
        "ns_per_op": base + rep * 0.01,
        "checksum": f"chk-{cell}",
        "arm_catalog": list(ARMS),
        "phases": {
            "setup": {"minflt": 10, "majflt": 0, "utime_us": 1000 + rep,
                      "stime_us": 2000 + rep, "rss_kb_delta": 8 + rep,
                      "anon_huge_kb_delta": 16 * rep, "anon_huge_kb_end": 2048},
            "timed": {"minflt": 20, "majflt": 1, "utime_us": 4000 + rep,
                      "stime_us": 3000 + rep, "rss_kb_delta": 4096,
                      "anon_huge_kb_delta": 0, "anon_huge_kb_end": 4096},
            "teardown": {"minflt": 5, "majflt": 0, "utime_us": 500 + rep,
                         "stime_us": 500 + rep, "rss_kb_delta": None,
                         "anon_huge_kb_delta": None, "anon_huge_kb_end": None},
        },
        "sefer_stats": ({"allocs": ops, "frees": ops, "zeroed": ops,
                         "large_cache_misses": None} if arm != "mi" else None),
        "realloc": {"moved": ops, "total": ops,
                    "inplace_large": None if arm == "mi" else 1,
                    "inplace_small": None if arm == "mi" else 2,
                    "fastpath_decline": None if arm == "mi" else 0,
                    "copied_bytes": None},
        "thp_config": _thp_obj(arm) if arm != "mi" else None,
        "fresh_advice_telemetry": _telemetry(arm, cell),
    }


def synth_records(sha):
    out = []
    for rep in range(1, REPS + 1):
        for ci, (cell, _ops) in enumerate(CELLS):
            for pi, perm in enumerate(PERMS):
                for pos, arm in enumerate(perm):
                    data = _mk_data(arm, cell, rep)
                    out.append({
                        "family": FAMILY, "arm": arm, "rep": rep, "pos": pos,
                        "permutation": pi, "order": ",".join(perm),
                        "slot_pos": ci * 600 + pi * 5 + pos, "cell": cell,
                        "bin": "p337_fault_probe", "bin_sha256": sha,
                        "argv": ["p337_fault_probe", arm, cell], "exit": 0,
                        "rusage": {"utime_s": 0.01, "stime_s": 0.005,
                                   "minflt": 40, "maxrss_kb": 2048},
                        "stdout": json.dumps(data), "data": data,
                    })
    return out


def selftest():
    sha = "a" * 64
    print("selftest: building the synthetic 32400-record fixture...", flush=True)
    recs = synth_records(sha)
    assert len(recs) == TOTAL, "fixture record count"
    tmp = tempfile.mkdtemp(prefix="p337-selftest-")
    jsonl_path = os.path.join(tmp, "raw.jsonl")
    report_path = os.path.join(tmp, "report.md")

    def dir_of(rs, sh=sha, resync_stdout=True, gz=False, identity_lines=None):
        with open(os.path.join(tmp, "machine.txt"), "w", encoding="utf8") as f:
            f.write("\n".join(identity_lines if identity_lines is not None else [
                f"git HEAD: {'h' * 40}", "rustc: rustc 1.0", "cargo: cargo 1.0",
                "cpu: cpu (4 logical cores)", "os: os",
                "THP enabled: always [madvise] never",
                f"binary sha256: {sh}", "",
            ]))
        if resync_stdout:
            for r in rs:
                r["stdout"] = json.dumps(r["data"])
        path = jsonl_path + (".gz" if gz else "")
        payload = ("\n".join(json.dumps(r) for r in rs) + "\n").encode()
        if gz:
            with gzip.open(path, "wb") as f:
                f.write(payload)
        else:
            with open(path, "wb") as f:
                f.write(payload)
        return path

    def expect_rejects(name, fn):
        try:
            fn()
        except AssertionError as e:
            print(f"selftest ok: {name} rejected ({str(e)[:80]})")
            return
        raise SystemExit(f"selftest: negative control {name} was NOT rejected")

    path = dir_of(recs, sha, gz=True)
    md = build_report(parse_jsonl(path), parse_identity(os.path.join(tmp, "machine.txt")))
    with open(report_path, "w", encoding="utf8", newline="") as f:
        f.write(md)
    print(f"selftest ok: positive fixture ({len(recs)} records, gz) reduces cleanly")
    path = dir_of(recs, sha)
    assert build(path) == md, "raw path differs from gz path"
    print("selftest ok: raw + gz round-trip produce the identical report")

    def clone():
        return json.loads(json.dumps(recs))

    def first(pred):
        return next(r for r in recs if pred(r))

    def swap(target, **over):
        key = lambda r: (r["slot_pos"], r["rep"])
        tk = key(target)
        return [dict(r, **over) if key(r) == tk else r for r in clone()]

    def mutate(target, **data_over):
        return swap(target, data=dict(target["data"], **data_over))

    def mutate_thp(target, **thp_over):
        return mutate(target, thp_config=dict(target["data"]["thp_config"], **thp_over))

    def mutate_tuple(target, k, **t_over):
        tc = json.loads(json.dumps(target["data"]["thp_config"]))
        tc[k] = dict(tc[k], **t_over)
        return mutate(target, thp_config=tc)

    # ── schedule ─────────────────────────────────────────────────────────
    t0 = first(lambda r: r["slot_pos"] == 0)
    expect_rejects("wrong slot_pos", lambda: build(dir_of(swap(t0, slot_pos=7))))
    expect_rejects("swapped file order (two records)", lambda: build(dir_of(
        (lambda rs: [rs[1], rs[0]] + rs[2:])(clone()))))
    expect_rejects("missing record (32399)", lambda: build(dir_of(clone()[:-1])))
    expect_rejects("wrong permutation field", lambda: build(dir_of(
        swap(t0, permutation=(t0["permutation"] + 1) % 120))))
    expect_rejects("wrong order label", lambda: build(dir_of(
        swap(t0, order="sefer,mi,sefer-alloc-only,sefer-realloc-move,sefer-usable-prefix"))))
    expect_rejects("wrong arm for permutation position", lambda: build(dir_of(
        swap(t0, arm="sefer", data=dict(t0["data"], arm="sefer")))))
    expect_rejects("foreign binary sha", lambda: build(dir_of(swap(t0, bin_sha256="b" * 64))))
    expect_rejects("zero wait4 CPU", lambda: build(dir_of(
        swap(t0, rusage=dict(t0["rusage"], utime_s=0, stime_s=0)))))
    expect_rejects("nonzero child exit", lambda: build(dir_of(swap(t0, exit=2))))
    expect_rejects("wrong ops for cell", lambda: build(dir_of(
        mutate(t0, ops=CELL_OPS[t0["cell"]] + 1))))
    expect_rejects("checksum differs across the five-arm block", lambda: build(dir_of(
        mutate(t0, checksum="other"))))
    # ── schema ───────────────────────────────────────────────────────────
    expect_rejects("missing probe field", lambda: build(dir_of(
        swap(t0, data={k: v for k, v in t0["data"].items() if k != "realloc"}))))
    expect_rejects("extra probe field", lambda: build(dir_of(
        mutate(t0, junk=0))))
    expect_rejects("wrong arm_catalog", lambda: build(dir_of(
        mutate(t0, arm_catalog=["sefer", "mi"]))))
    expect_rejects("missing phase", lambda: build(dir_of(
        mutate(t0, phases={k: v for k, v in t0["data"]["phases"].items()
                           if k != "teardown"}))))
    expect_rejects("negative phase counter", lambda: build(dir_of(
        mutate(t0, phases=dict(t0["data"]["phases"],
               timed=dict(t0["data"]["phases"]["timed"], minflt=-1))))))
    expect_rejects("zero ns_per_op", lambda: build(dir_of(mutate(t0, ns_per_op=0))))
    expect_rejects("bool ns_per_op rejected", lambda: build(dir_of(mutate(t0, ns_per_op=True))))
    expect_rejects("null non-nullable phase counter rejected", lambda: build(dir_of(
        mutate(t0, phases=dict(t0["data"]["phases"],
               timed=dict(t0["data"]["phases"]["timed"], utime_us=None))))))
    expect_rejects("stdout/data mismatch", lambda: build(dir_of(
        [dict(r, stdout=json.dumps(dict(r["data"], ns_per_op=1.0)))
         if r["slot_pos"] == 0 else r for r in clone()], resync_stdout=False)))
    expect_rejects("extra stdout line", lambda: build(dir_of(
        [dict(r, stdout=r["stdout"] + "\nnoise") if r["slot_pos"] == 0 else r
         for r in clone()], resync_stdout=False)))
    expect_rejects("mi with sefer_stats", lambda: build(dir_of(
        mutate(first(lambda r: r["arm"] == "mi"), sefer_stats={"allocs": 1}))))
    expect_rejects("sefer-alloc-only with null sefer_stats", lambda: build(dir_of(
        mutate(first(lambda r: r["arm"] == "sefer-alloc-only"), sefer_stats=None))))
    expect_rejects("copied_bytes not null", lambda: build(dir_of(
        mutate(t0, realloc=dict(t0["data"]["realloc"], copied_bytes=0)))))
    expect_rejects("mi inplace_large not null", lambda: build(dir_of(
        mutate(first(lambda r: r["arm"] == "mi"),
               realloc=dict(first(lambda r: r["arm"] == "mi")["data"]["realloc"],
                           inplace_large=3)))))
    # ── thp_config oracle ────────────────────────────────────────────────
    s0 = first(lambda r: r["arm"] == "sefer")
    expect_rejects("sefer without thp_config", lambda: build(dir_of(mutate(s0, thp_config=None))))
    expect_rejects("mi with non-null thp_config", lambda: build(dir_of(
        mutate(first(lambda r: r["arm"] == "mi"), thp_config=_thp_obj("sefer")))))
    expect_rejects("thp tuple mode not Always", lambda: build(dir_of(
        mutate_tuple(s0, "process", mode="madvise"))))
    expect_rejects("configured arm wrong min_bytes", lambda: build(dir_of(
        mutate_tuple(first(lambda r: r["arm"] == "sefer-usable-prefix"),
                     "resolved", min_bytes=DEFAULT_MIN_BYTES))))
    expect_rejects("sefer wrong (configured) min_bytes", lambda: build(dir_of(
        mutate_tuple(s0, "requested", min_bytes=CONFIGURED_MIN_BYTES))))
    expect_rejects("nonzero budget_bytes", lambda: build(dir_of(
        mutate_tuple(s0, "resolved", budget_bytes=4096))))
    expect_rejects("gradient not CAUTIOUS", lambda: build(dir_of(
        mutate_tuple(s0, "requested", gradient="EAGER"))))
    expect_rejects("usable-prefix wrong extent", lambda: build(dir_of(
        mutate_tuple(first(lambda r: r["arm"] == "sefer-usable-prefix"),
                     "process", extent="PayloadPrefix"))))
    expect_rejects("realloc-move wrong origins", lambda: build(dir_of(
        mutate_tuple(first(lambda r: r["arm"] == "sefer-realloc-move"),
                     "resolved", origins="Both"))))
    expect_rejects("resolved tuple disagrees with requested", lambda: build(dir_of(
        mutate_tuple(s0, "resolved", extent="Other"))))
    expect_rejects("nonzero tuple_conflicts_delta", lambda: build(dir_of(
        mutate_thp(s0, tuple_conflicts_delta=1))))
    expect_rejects("nonzero config_conflicts_delta", lambda: build(dir_of(
        mutate_thp(s0, config_conflicts_delta=2))))
    expect_rejects("nonzero charged_bytes_delta under budget 0", lambda: build(dir_of(
        mutate_thp(s0, charged_bytes_delta=65536))))
    expect_rejects("negative advised_bytes_delta", lambda: build(dir_of(
        mutate_thp(s0, advised_bytes_delta=-1))))
    expect_rejects("missing thp_config key", lambda: build(dir_of(
        mutate(s0, thp_config={k: v for k, v in s0["data"]["thp_config"].items()
                               if k != "advised_bytes_delta"}))))
    expect_rejects("extra thp_config key", lambda: build(dir_of(
        mutate_thp(s0, junk=0))))
    # ── activation ───────────────────────────────────────────────────────
    def mut_tel(target, origin, **over):
        d = json.loads(json.dumps(target["data"]))
        d["fresh_advice_telemetry"][origin] = dict(d["fresh_advice_telemetry"][origin], **over)
        return swap(target, data=d)

    expect_rejects("mi with telemetry", lambda: build(dir_of(
        mutate(first(lambda r: r["arm"] == "mi"),
               fresh_advice_telemetry=_telemetry("sefer", "z1m-fresh")))))
    expect_rejects("sefer with null telemetry", lambda: build(dir_of(
        mutate(s0, fresh_advice_telemetry=None))))
    expect_rejects("telemetry extra origin key", lambda: build(dir_of(
        mutate(s0, fresh_advice_telemetry=dict(s0["data"]["fresh_advice_telemetry"],
                                               junk={"attempts": 0, "submitted_bytes": 0})))))
    expect_rejects("attempts without submitted bytes", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer-usable-prefix" and
                      r["cell"] == "z1m-fresh"),
                "alloc", submitted_bytes=0))))
    expect_rejects("submitted bytes without attempts", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer-usable-prefix" and
                      r["cell"] == "z1m-fresh"),
                "alloc", attempts=0))))
    expect_rejects("negative telemetry attempts", lambda: build(dir_of(
        mut_tel(s0, "realloc_move", attempts=-1))))
    expect_rejects("alloc-origin on realloc cell", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer" and
                      r["cell"] == "realloc-x2-4mib-copied"),
                "alloc", attempts=1, submitted_bytes=1024))))
    expect_rejects("realloc-move-origin on z1m cell", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer" and r["cell"] == "z1m-fresh"),
                "realloc_move", attempts=1, submitted_bytes=1024))))
    rm0 = first(lambda r: r["arm"] == "sefer-alloc-only" and r["cell"] == "z1m-fresh")
    expect_rejects("sefer-alloc-only with nonzero realloc_move", lambda: build(dir_of(
        mut_tel(rm0, "realloc_move", attempts=1, submitted_bytes=1024))))
    expect_rejects("sefer-alloc-only without alloc on z1m-fresh", lambda: build(dir_of(
        mut_tel(rm0, "alloc", attempts=0, submitted_bytes=0))))
    mvz = first(lambda r: r["arm"] == "sefer-realloc-move" and r["cell"] == "z1m-fresh")
    expect_rejects("sefer-realloc-move with nonzero alloc", lambda: build(dir_of(
        mut_tel(mvz, "alloc", attempts=1, submitted_bytes=1024))))
    mvx = first(lambda r: r["arm"] == "sefer-realloc-move" and
                r["cell"] == "realloc-x2-4mib-copied")
    expect_rejects("sefer-realloc-move zero realloc_move on x2", lambda: build(dir_of(
        mut_tel(mvx, "realloc_move", attempts=0, submitted_bytes=0))))
    mvx125 = first(lambda r: r["arm"] == "sefer-realloc-move" and
                   r["cell"] == "realloc-x1p25-1mib-copied")
    expect_rejects("sefer-realloc-move nonzero realloc_move on x1.25", lambda: build(dir_of(
        mut_tel(mvx125, "realloc_move", attempts=1, submitted_bytes=1024))))
    upz = first(lambda r: r["arm"] == "sefer-usable-prefix" and r["cell"] == "z1m-fresh")
    expect_rejects("usable-prefix without alloc on z1m-fresh", lambda: build(dir_of(
        mut_tel(upz, "alloc", attempts=0, submitted_bytes=0))))
    upx = first(lambda r: r["arm"] == "sefer-usable-prefix" and
                r["cell"] == "realloc-x2-4mib-copied-warm")
    expect_rejects("usable-prefix zero realloc_move on x2-warm", lambda: build(dir_of(
        mut_tel(upx, "realloc_move", attempts=0, submitted_bytes=0))))
    sfz = first(lambda r: r["arm"] == "sefer" and r["cell"] == "realloc-x2-4mib-copied")
    expect_rejects("default sefer nonzero realloc_move on x2", lambda: build(dir_of(
        mut_tel(sfz, "realloc_move", attempts=1, submitted_bytes=1024))))
    expect_rejects("default sefer nonzero alloc on z1m-fresh", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer" and r["cell"] == "z1m-fresh"),
                "alloc", attempts=1, submitted_bytes=1024))))
    # ── extra activation mutants (geometry, exactness, aliasing) ─────────
    # Wrong alias `CAUTIOUS` instead of the exact Debug literal.
    expect_rejects("gradient bare alias CAUTIOUS rejected", lambda: build(dir_of(
        mutate_tuple(s0, "requested", gradient="CAUTIOUS"))))
    # Wrong origin positive on a configured arm (alloc on an x2 cell).
    expect_rejects("usable-prefix wrong-origin alloc positive on x2", lambda: build(dir_of(
        mut_tel(upx, "alloc", attempts=1, submitted_bytes=ALLOC_USABLE_ATTEMPT_BYTES))))
    expect_rejects("realloc-move wrong-origin alloc positive on x2", lambda: build(dir_of(
        mut_tel(mvx, "alloc", attempts=1, submitted_bytes=ALLOC_USABLE_ATTEMPT_BYTES))))
    # Positive expected source switched to zero.
    expect_rejects("usable-prefix alloc switched to zero on z1m-fresh", lambda: build(dir_of(
        mut_tel(upz, "alloc", attempts=0, submitted_bytes=0))))
    expect_rejects("usable-prefix realloc_move switched to zero on x2 cold", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer-usable-prefix" and
                      r["cell"] == "realloc-x2-4mib-copied"),
                "realloc_move", attempts=0, submitted_bytes=0))))
    # z1m-warm must be exactly zero (replacements reuse the just-freed mapping).
    expect_rejects("usable-prefix alloc positive on z1m-warm", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer-usable-prefix" and
                      r["cell"] == "z1m-warm"),
                "alloc", attempts=2, submitted_bytes=2 * ALLOC_USABLE_ATTEMPT_BYTES))))
    expect_rejects("alloc-only alloc positive on z1m-warm", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer-alloc-only" and
                      r["cell"] == "z1m-warm"),
                "alloc", attempts=1, submitted_bytes=ALLOC_USABLE_ATTEMPT_BYTES))))
    # Extra submitted bytes: z1m-fresh alloc must be an exact 4 MiB multiple.
    expect_rejects("usable-prefix z1m-fresh extra submitted bytes", lambda: build(dir_of(
        mut_tel(upz, "alloc", attempts=5,
                submitted_bytes=5 * ALLOC_USABLE_ATTEMPT_BYTES + GRANULE_BYTES))))
    expect_rejects("usable-prefix z1m-fresh short submitted bytes", lambda: build(dir_of(
        mut_tel(upz, "alloc", attempts=3, submitted_bytes=2 * ALLOC_USABLE_ATTEMPT_BYTES))))
    # x2 cells: usable-prefix COLD and WARM each exactly ONE move with
    # 8 MiB (synthetic positive is 1/8 MiB); realloc-move exactly one
    # 4 MiB move.
    upx_cold = first(lambda r: r["arm"] == "sefer-usable-prefix" and
                     r["cell"] == X2_COLD_CELL)
    upx_warm = first(lambda r: r["arm"] == "sefer-usable-prefix" and
                     r["cell"] == "realloc-x2-4mib-copied-warm")
    # Fixture must encode the corrected cold geometry: synthetic positive
    # is exactly 1 attempt / 8 MiB on BOTH x2 cells.
    _cold_tel = upx_cold["data"]["fresh_advice_telemetry"]["realloc_move"]
    _warm_tel = upx_warm["data"]["fresh_advice_telemetry"]["realloc_move"]
    assert _cold_tel == _warm_tel == {"attempts": 1,
                                      "submitted_bytes": RM_X2_USABLE_BYTES}, \
        "fixture x2 usable-prefix positive must be exactly 1/8 MiB"
    expect_rejects("usable-prefix x2-cold two attempts with 12 MiB",
                   lambda: build(dir_of(
        mut_tel(upx_cold, "realloc_move", attempts=2,
                submitted_bytes=SEGMENT_BYTES + RM_X2_USABLE_BYTES))))
    expect_rejects("usable-prefix x2-cold two attempts with 16 MiB",
                   lambda: build(dir_of(
        mut_tel(upx_cold, "realloc_move", attempts=2,
                submitted_bytes=2 * RM_X2_USABLE_BYTES))))
    expect_rejects("usable-prefix x2-cold only one nonzero attempt with wrong size",
                   lambda: build(dir_of(
        mut_tel(upx_cold, "realloc_move", attempts=1,
                submitted_bytes=RM_X2_USABLE_BYTES + GRANULE_BYTES))))
    expect_rejects("usable-prefix x2-cold two uniform 8 MiB moves",
                   lambda: build(dir_of(
        mut_tel(upx_cold, "realloc_move", attempts=2,
                submitted_bytes=2 * RM_X2_USABLE_BYTES))))
    expect_rejects("usable-prefix x2 two moves with 16 MiB", lambda: build(dir_of(
        mut_tel(upx, "realloc_move", attempts=2, submitted_bytes=2 * RM_X2_USABLE_BYTES))))
    expect_rejects("usable-prefix x2 one move with extra bytes", lambda: build(dir_of(
        mut_tel(upx, "realloc_move", attempts=1,
                submitted_bytes=RM_X2_USABLE_BYTES + GRANULE_BYTES))))
    expect_rejects("usable-prefix x2-warm cold-geometry 12 MiB", lambda: build(dir_of(
        mut_tel(upx, "realloc_move", attempts=2,
                submitted_bytes=SEGMENT_BYTES + RM_X2_USABLE_BYTES))))
    expect_rejects("realloc-move x2 one move with 8 MiB (want 4 MiB)", lambda: build(dir_of(
        mut_tel(mvx, "realloc_move", attempts=1, submitted_bytes=RM_X2_USABLE_BYTES))))
    expect_rejects("realloc-move x2 two moves", lambda: build(dir_of(
        mut_tel(mvx, "realloc_move", attempts=2, submitted_bytes=2 * RM_X2_PAYLOAD_BYTES))))
    # AllocOnly must NEVER show a realloc_move origin.
    expect_rejects("alloc-only realloc_move positive on x2", lambda: build(dir_of(
        mut_tel(first(lambda r: r["arm"] == "sefer-alloc-only" and
                      r["cell"] == "realloc-x2-4mib-copied"),
                "realloc_move", attempts=1, submitted_bytes=RM_X2_PAYLOAD_BYTES))))
    # ── identity ─────────────────────────────────────────────────────────
    def bad_identity(lines):
        def run():
            dir_of(recs, sha)
            with open(os.path.join(tmp, "machine.txt"), "w", encoding="utf8") as f:
                f.write("\n".join(lines) + "\n")
            return build(jsonl_path)
        return run

    good = ["git HEAD: " + "h" * 40, "rustc: rustc 1.0", "cargo: cargo 1.0",
            "cpu: cpu (4 logical cores)", "os: os",
            "THP enabled: always [madvise] never", f"binary sha256: {sha}"]
    expect_rejects("THP active mode not madvise", bad_identity(
        good[:5] + ["THP enabled: madvise [always] never", good[-1]]))
    expect_rejects("no binary sha256", bad_identity(good[:-1]))
    expect_rejects("two binary sha256 lines", bad_identity(
        good + [f"binary sha256: {'d' * 64}"]))
    expect_rejects("missing cargo line", bad_identity(
        good[:2] + good[3:]))
    expect_rejects("missing git HEAD", bad_identity(good[1:]))
    # ── --check byte comparison ──────────────────────────────────────────
    dir_of(recs, sha)
    with open(report_path, "w", encoding="utf8", newline="") as f:
        f.write(md)
    assert check(jsonl_path, report_path), "--check positive failed"
    print("selftest ok: --check positive")
    with open(report_path, "r", encoding="utf8", newline="") as f:
        corrupt = f.read().replace("32400", "32399", 1)
    with open(report_path, "w", encoding="utf8", newline="") as f:
        f.write(corrupt)
    assert not check(jsonl_path, report_path), "--check did not detect corruption"
    print("selftest ok: --check detects a corrupted report")
    print("p337 selftest: all controls passed")
