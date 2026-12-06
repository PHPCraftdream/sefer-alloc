#!/usr/bin/env python3
"""P318 reducer selftest: synthetic fixtures + focused negative controls
(imported lazily by p318_reducer.py --selftest; never run on real data).

The positive fixture uses the real full THP raw format `always [madvise]
never`; negative THP controls cover bare `always`, bare `never`, missing
brackets and an unallowed token (via the ONE shared rule in thp_mode.py),
plus probe-raw != machine-raw and the non-madvise hypothesis gate.
"""
import gzip
import json
import os
import tempfile

import p318_reducer  # noqa: F401  (loaded so thp_mode path setup matches)
from p318_reducer import (build_csv, build_report, check, gm_ci, rotated,
                          CELL_PAGES, CELL_TOUCHES, CONTROLS,
                          HUGE_OBTAINED_KB, REPS, X125_CELLS, X125_COLD,
                          X125_WARM)
import thp_mode


# ── synthetic fixture + negative controls ────────────────────────────────────
def _mk_p318(sha, cell, rep, pos, order, huge_delta=HUGE_OBTAINED_KB,
             hno=False, ns=None, minflt=None, raw="always [madvise] never",
             tok="madvise"):
    control = cell in CONTROLS
    pages = CELL_PAGES[cell]
    if ns is None:
        base = {"small143": 700.0, "huge1": 12.0, "resident143": 90.0,
                "resident_huge1": 5.0}[cell]
        ns = base + rep * 0.01
    if minflt is None:
        minflt = {"small143": 143, "huge1": 1, "resident143": 0,
                  "resident_huge1": 0}[cell]
    data = {
        "cell": cell, "pages": pages, "touches": CELL_TOUCHES[cell],
        "ns_per_cycle": ns,
        "ns_total": ns * pages,
        "minflt_delta": minflt, "majflt_delta": 0,
        "rss_kb_before": 1200, "rss_kb_after": 1200 + pages * 4,
        "anon_huge_pages_kb_before": 0,
        # TIMED delta: +2048 only for huge1 (huge page obtained IN the timed
        # region); resident_huge1 was pre-touched, its timed delta is 0.
        "anon_huge_pages_kb_after": (huge_delta if cell == "huge1" else 0),
        "anon_huge_pages_kb_delta": (huge_delta if cell == "huge1" else 0),
        "huge_activation_kb_delta": (huge_delta if cell in ("huge1", "resident_huge1") else 0),
        "thp_mode_raw": raw, "thp_mode": tok, "pretouched": control,
        "huge_not_obtained": (cell not in ("huge1", "resident_huge1")) or hno,
    }
    return {
        "family": "p318", "cell": cell, "rep": rep, "pos": pos,
        "order": ",".join(order), "bin": "p318_first_touch_probe",
        "bin_sha256": sha, "argv": ["p318_first_touch_probe", cell],
        "exit": 0,
        "rusage": {"utime_s": 0.001, "stime_s": 0.001, "minflt": 60,
                   "maxrss_kb": 4096},
        "stdout": json.dumps(data), "data": data,
    }


def synth_p318(sha, huge_delta=HUGE_OBTAINED_KB, hno=False):
    out = []
    for rep in range(1, REPS + 1):
        order = rotated(rep)
        for pos, cell in enumerate(order):
            out.append(_mk_p318(sha, cell, rep, pos, order,
                                huge_delta=huge_delta, hno=hno))
    return out


def synth_p313(sha):
    out = []
    for cell in X125_CELLS:
        for rep in range(1, REPS + 1):
            # exactly ONE launch per arm per rep (the filtered p318-slot
            # schedule): arms alternate order by rep parity, pos 0..1.
            ordered = ("sefer", "mi") if rep % 2 else ("mi", "sefer")
            for pos, arm in enumerate(ordered):
                nspo = (10.0 if arm == "sefer" else 8.0) + rep * 0.01
                data = {"arm": arm, "workload": "p313_fault_probe",
                        "cell": cell, "ops": 32, "ns_per_op": nspo,
                        "checksum": f"chk-{cell}",
                        "phases": {}, "sefer_stats": None,
                        "realloc": {}, "thp_config": None}
                out.append({
                    "family": "p313", "arm": arm, "rep": rep, "pos": pos,
                    "order": ",".join(ordered), "cell": cell,
                    "bin": "p313_fault_probe", "bin_sha256": sha,
                    "argv": ["p313_fault_probe", arm, cell], "exit": 0,
                    "rusage": {"utime_s": 0.01, "stime_s": 0.005,
                               "minflt": 40, "maxrss_kb": 2048},
                    "stdout": json.dumps(data), "data": data,
                })
    return out


def selftest():
    # gm_ci unit checks: dynamic df/t, graceful n=1 / n=0.
    import math as _m
    thp_mode.selftest()
    assert gm_ci([_m.log(2.0), _m.log(4.0)])[3:] == (2, 1, 12.706)
    g1 = gm_ci([_m.log(3.0)])
    assert abs(g1[0] - 3.0) < 1e-12 and g1[1] is None and g1[3:] == (1, None, None)
    assert gm_ci([]) is None
    assert gm_ci([0.0] * 9)[3:] == (9, 8, 2.306)
    print("selftest ok: gm_ci df/t follows actual paired count (n=1 graceful)")
    print("selftest ok: thp_mode shared rule (positive `always [madvise] never`; "
          "negative always/never/missing-brackets)")

    sha318, sha313 = "a" * 64, "b" * 64
    tmp = tempfile.mkdtemp(prefix="p318-selftest-")
    raw318 = os.path.join(tmp, "p318_raw.jsonl")
    raw313 = os.path.join(tmp, "p313_raw.jsonl")
    report = os.path.join(tmp, "report.md")
    sumcsv = os.path.join(tmp, "summary.csv")

    def write_all(p318_recs, sha=sha318, machine_lines=None, gz=False):
        if machine_lines is None:
            machine_lines = [
                f"git HEAD: {'h' * 40}", "rustc: rustc 1.0 (nightly)",
                "cpu: AMD Ryzen 9 7950X (32 logical cores)", "os: Linux 6.5",
                "THP enabled: always [madvise] never", "THP defrag: defer+madvise",
                f"p313 binary sha256: {sha313}", f"p318 binary sha256: {sha}", ""]
        with open(os.path.join(tmp, "machine.txt"), "w", encoding="utf8") as f:
            f.write("\n".join(machine_lines))
        path = raw318 + (".gz" if gz else "")
        payload = ("\n".join(json.dumps(r) for r in p318_recs) + "\n").encode()
        opener = gzip.open if gz else open
        with opener(path, "wb") as f:
            f.write(payload)
        return path

    if not os.path.exists(raw313):
        with open(raw313, "wb") as f:
            f.write(("\n".join(json.dumps(r) for r in synth_p313(sha313)) + "\n").encode())

    def expect_rejects(name, fn):
        try:
            fn()
        except AssertionError as e:
            print(f"selftest ok: {name} rejected ({str(e)[:80]})")
            return
        raise SystemExit(f"selftest: negative control {name} was NOT rejected")

    # ── positive fixture ────────────────────────────────────────────────
    recs = synth_p318(sha318)
    assert len(recs) == 36, "fixture record count"
    path = write_all(recs)
    md = build_report(path, raw313)
    body = build_csv(path, raw313)
    def wfile(fp, text):
        with open(fp, "w", encoding="utf8", newline="") as f:
            f.write(text)
    assert "hypothesis 1 confirmed on this host" in md, "AMD positive decision"
    assert "Warm-gap corroboration" in md, "warm corroboration section"
    wfile(report, md); wfile(sumcsv, body)
    assert check(path, raw313, report, sumcsv), "--check positive failed"
    print("selftest ok: positive fixture (36 + 36 records) reduces + --check passes")

    # gzip round-trip produces the identical report
    assert build_report(write_all(recs, gz=True), raw313) == md, "gz vs raw report"
    print("selftest ok: gzip + raw round-trip identical")

    # ── --check detects corruption (both report and CSV) ────────────────
    wfile(report, md.replace("36 records", "35 records", 1))
    assert not check(path, raw313, report), "--check did not detect report corruption"
    bad_csv = body.replace("AMD Ryzen", "Intel Xeon") if "AMD Ryzen" in body \
        else body.replace("\n", "\n\n", 1)
    wfile(report, md); wfile(sumcsv, bad_csv)
    assert not check(path, raw313, report, sumcsv), "--check did not detect CSV corruption"
    wfile(report, md); wfile(sumcsv, body)
    assert check(path, raw313, report, sumcsv), "--check restored positive failed"
    print("selftest ok: --check detects corrupted report and CSV")

    # ── negative controls ───────────────────────────────────────────────
    def clone(rs):
        return json.loads(json.dumps(rs))

    def mod(rs, pred, data_only=False, **over):
        out = clone(rs)
        for r in out:
            if pred(r):
                d = dict(r["data"], **over)
                if data_only:
                    r["data"] = d          # stdout left stale on purpose
                else:
                    r.update(data=d, stdout=json.dumps(d))
        return out

    def ml(cpu="AMD Ryzen 9 (32 logical cores)", thp="always [madvise] never",
           p318=True):
        ls = [f"git HEAD: {'h' * 40}", "rustc: rustc 1.0", f"cpu: {cpu}",
              "os: Linux", f"THP enabled: {thp}",
              f"p313 binary sha256: {sha313}"]
        if p318:
            ls.append(f"p318 binary sha256: {sha318}")
        ls.append("")
        return ls

    def c1(pred, name, data_only=False, **over):
        expect_rejects(name, lambda: build_report(
            write_all(mod(clone(recs), pred, data_only=data_only, **over)),
            raw313))

    expect_rejects("record count 35", lambda: build_report(
        write_all(clone(recs)[:-1]), raw313))
    expect_rejects("wrong sha", lambda: build_report(
        write_all([dict(recs[0], bin_sha256="c" * 64)] + clone(recs)[1:]), raw313))
    is_h1 = lambda r: r["cell"] == "huge1" and r["rep"] == 1
    for pred, name, kw in (
        (lambda r: r["cell"] == "small143" and r["rep"] == 1,
         "minflt oracle violated (small143 = 500)", {"minflt_delta": 500}),
        (is_h1, "touches wrong (huge1 must do EXACTLY 1 timed touch)",
         {"touches": 512, "pages": 1}),
        (lambda r: r["pos"] == 0, "stdout/data mismatch",
         {"ns_total": 1, "__data_only__": True}),
        (lambda r: r["pos"] == 0, "thp_mode token != machine token",
         {"thp_mode": "always"}),
        (lambda r: r["cell"] == "resident143" and r["rep"] == 1,
         "pretouched wrong for control", {"pretouched": False}),
        (is_h1, "huge delta != after-before",
         {"anon_huge_pages_kb_delta": 1}),
        (lambda r: r["cell"] == "small143" and r["rep"] == 1,
         "small143 with huge_not_obtained false", {"huge_not_obtained": False}),
    ):
        over = {k: v for k, v in kw.items() if k != "__data_only__"}
        c1(pred, name, data_only="__data_only__" in kw, **over)
    expect_rejects("identity missing p318 sha", lambda: build_report(
        write_all(clone(recs), machine_lines=ml(p318=False)), raw313))
    expect_rejects("identity missing bracketed THP mode", lambda: build_report(
        write_all(clone(recs), machine_lines=ml(thp="always madvise never")),
        raw313))

    # ── THP shared-rule + raw-equality controls ─────────────────────────
    for bad in ("always", "never", "always madvise never", "always [foo] never"):
        expect_rejects(f"machine THP raw {bad!r} rejected by shared rule",
                       lambda bad=bad: build_report(
                           write_all(clone(recs), machine_lines=ml(thp=bad)), raw313))
    c1(lambda r: True, "probe thp_mode_raw != machine raw line",
       thp_mode_raw="always [always] never", thp_mode="always")
    # non-madvise active token (equal raws both sides, token `always`): the
    # report BUILDS but the hypothesis is NOT evaluated (madvise required).
    nmmd = build_report(write_all(mod(clone(recs), lambda r: True,
                                      thp_mode_raw="always [always] never",
                                      thp_mode="always"),
                                  machine_lines=ml(thp="always [always] never")),
                        raw313)
    assert "NOT evaluated" in nmmd and "requires madvise" in nmmd, \
        "non-madvise token must block the hypothesis decision"
    assert "hypothesis 1 confirmed" not in nmmd \
        and "hypothesis 1 rejected on this host" not in nmmd, \
        "non-madvise must not yield a confirm/reject decision"
    print("selftest ok: THP raw equality + shared token + madvise gate")

    # ── resident_huge1 activation observed ONLY during the timer ────────
    amd = build_report(write_all(mod(clone(recs),
                 lambda r: r["cell"] == "resident_huge1" and r["rep"] == 1,
                 anon_huge_pages_kb_delta=2048, anon_huge_pages_kb_after=2048)),
                 raw313)
    assert "activation observed ONLY during the timer" in amd, \
        "resident_huge1 timed activation must be a counted reject"
    assert "| resident_huge1 | 512 | 1 | 8 | 1 |" in amd, \
        "resident_huge1 must show 8 accepted / 1 rejected"
    print("selftest ok: resident_huge1 activation-during-timer rejected")
    # ── huge-cell timed minflt oracle [0, 8]: counted rejects ───────────
    # validate_p318 must apply MINFLT_BOUNDS to BOTH huge cells as a
    # separately counted rejection (never an assert, never into stats).
    for cell in ("huge1", "resident_huge1"):
        mmd = build_report(write_all(mod(clone(recs),
                     lambda r, c=cell: r["cell"] == c and r["rep"] == 1,
                     minflt_delta=64)), raw313)
        assert f"timed minflt 64 outside [0, 8] for {cell}" in mmd, \
            f"{cell} minflt oracle violation must be a counted reject"
        assert f"| {cell} | 512 | 1 | 8 | 1 |" in mmd, \
            f"{cell} must show 8 accepted / 1 rejected after minflt reject: " \
            f"{[l for l in mmd.splitlines() if l.startswith(f'| {cell} |')]}"
    print("selftest ok: huge1/resident_huge1 timed minflt outside [0, 8] "
          "counted and excluded")
    # ── timer-quantization warning (no exact-resolution claim) ─────────
    # Intel rule cells (huge1/resident_huge1) timed at/below 2 ns: the report
    # must warn, label LOWER BOUNDS, and make NO threshold assertion.
    rs = mod(clone(recs), lambda r: r["cell"] in ("huge1", "resident_huge1"),
             ns_per_cycle=0.001, ns_total=0.5)
    lqmd = build_report(write_all(rs, machine_lines=ml(
        cpu="Intel Xeon (16 logical cores)")), raw313)
    assert ("ns_total <= 2 ns (at or below two 1-ns clock quanta; host "
            "resolution not measured)") in lqmd, \
        "low-quantum warning line must be emitted verbatim"
    assert "LOWER BOUND" in lqmd and "NO threshold assertion" in lqmd, \
        "low-quantum must label lower bound and no threshold assertion"
    assert "hypothesis 1 confirmed" not in lqmd, \
        "low-quantum must not confirm the hypothesis"
    assert "resolution is unqueried" in lqmd and "clock_getres" in lqmd, \
        "the report must state the resolution is not measured"
    print("selftest ok: timer-quantization warning (lower bound, no threshold "
          "assertion, resolution not claimed)")

    # ── rejected-huge accounting (counted, excluded, decision wording) ──
    rpath = write_all(synth_p318(sha318, huge_delta=0, hno=True))
    rmd = build_report(rpath, raw313)
    assert "hypothesis 1 rejected on this host" in rmd, "missing-comparator wording"
    assert "missing comparator" in rmd and "huge_not_obtained" in rmd, \
        "rejected-huge accounting"
    assert "27" in rmd or "rejected" in rmd, "reject counts present"
    # activation mismatch: flag false but the ACTIVATION delta wrong -> counted
    # reject; and huge1 with correct activation but zero TIMED delta -> reject
    pmd = build_report(write_all(mod(clone(recs),
                 lambda r: r["cell"] == "huge1" and r["rep"] == 1,
                 huge_activation_kb_delta=4096)), raw313)
    assert "activation delta 4096 != 2048 KiB" in pmd, "activation mismatch reason"
    # partial activation: huge1 paired count drops to 8 -> CI must use
    # df=7, t=2.365 (not the fixed df-8 t=2.306); other cells stay n=9/df 8.
    assert "| huge1 | 512 | 1 | 8 | 1 |" in pmd, \
        f"huge1 accepted count after activation reject: " \
        f"{[l for l in pmd.splitlines() if l.startswith('| huge1 |')]}"
    hrow = [l for l in pmd.splitlines() if l.startswith("| huge1 |")][0]
    assert "n=8, df=7, t=2.365" in hrow, f"huge1 CI must report df=7 t=2.365: {hrow}"
    assert "df=8, t=2.306" in pmd, "full-n cells must still report df 8 t 2.306"
    assert "(df 8, t=2.306)" not in pmd and "fixed" not in pmd, "no fixed-df wording"
    tmd = build_report(write_all(mod(clone(recs),
                 lambda r: r["cell"] == "huge1" and r["rep"] == 1,
                 anon_huge_pages_kb_delta=0, anon_huge_pages_kb_after=0)), raw313)
    assert "timed anon_huge_pages_kb_delta" in tmd and "0 != 2048" not in tmd, \
        "huge1 zero timed delta must be a counted reject"
    # resident_huge1 with activation +2048 but TIMED delta 0 (the expected
    # pre-pretouched-control shape) must be fully ACCEPTED, never rejected.
    cmd = build_report(write_all(mod(clone(recs),
                 lambda r: r["cell"] == "resident_huge1",
                 anon_huge_pages_kb_before=0, anon_huge_pages_kb_after=0,
                 anon_huge_pages_kb_delta=0)), raw313)
    assert "resident_huge1: huge_not_obtained" not in cmd, "sanity"
    assert "| resident_huge1 | 512 | 1 | 9 | 0 |" in cmd, \
        f"resident_huge1 zero-timed-delta control must be 9/0 accepted: " \
        f"{[l for l in cmd.splitlines() if 'resident_huge1 |' in l]}"
    # restore the clean positive fixture on disk and confirm determinism
    path = write_all(recs)
    assert build_report(path, raw313) == md, "clean fixture still reduces identically"
    print("selftest ok: rejected-huge samples counted separately, decision wording exact")

    # ── p313 negative controls ──────────────────────────────────────────
    base313 = synth_p313(sha313)

    def p13v(rs):
        with open(raw313, "wb") as f:
            f.write(("\n".join(json.dumps(r) for r in rs) + "\n").encode())
        return lambda: build_report(path, raw313)

    def p13mod(pred, name, remove=(), **over):
        """Negative p313 control: touch matching rows — field overrides via
        `over` (stdout kept in sync), key removals via `remove` (schema
        break, stdout synced), or a stale data-vs-stdout mismatch when
        neither is given."""
        out = clone(base313)
        for r in out:
            if not pred(r):
                continue
            if remove:
                d = {k: v for k, v in r["data"].items() if k not in remove}
                r.update(data=d, stdout=json.dumps(d))
            elif over:
                d = dict(r["data"], **over)
                r.update(data=d, stdout=json.dumps(d))
            else:
                d = dict(r["data"])
                d["ns_per_op"] = d["ns_per_op"] + 1
                r["data"] = d   # data no longer matches stdout
        expect_rejects(name, p13v(out))

    expect_rejects("p313 foreign binary sha", p13v(
        [dict(r, bin_sha256="d" * 64) if r["arm"] == "sefer" and r["rep"] == 1 else r
         for r in clone(base313)]))
    expect_rejects("p313 missing sefer rep", p13v(
        [r for r in clone(base313)
         if not (r["arm"] == "sefer" and r["cell"] == X125_COLD and r["rep"] == 9)]))
    p13mod(lambda r: r["arm"] == "mi" and r["rep"] == 1
           and r["cell"] == X125_WARM, "p313 zero ns_per_op", ns_per_op=0)
    p13mod(lambda r: r["rep"] == 2, "p313 missing ns_per_op",
           remove=("ns_per_op",))
    p13mod(lambda r: r["rep"] == 5, "p313 missing top-level thp_config",
           remove=("thp_config",))
    p13mod(lambda r: r["arm"] == "sefer" and r["cell"] == X125_COLD
           and r["rep"] == 1, "p313 stdout/data mismatch")
    # restore the good p313 fixture for the final assertions
    with open(raw313, "wb") as f:
        f.write(("\n".join(json.dumps(r) for r in base313) + "\n").encode())
    assert build_report(path, raw313) == md, "p313 fixture restore identical"
    print("selftest ok: p313 pairing controls (sha, rep coverage, ns_per_op schema)")
    print("p318 selftest: all controls passed")


run = selftest
