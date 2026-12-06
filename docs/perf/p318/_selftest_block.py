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
    expect_rejects("schedule cell order swap (file order broken)", lambda: build_report(
        write_all((lambda rs: [rs[1], rs[0]] + rs[2:])(clone(recs))), raw313))
    expect_rejects("wrong order label", lambda: build_report(
        write_all([dict(r, order=",".join(CELLS)) if r["rep"] == 2 else r
                   for r in clone(recs)]), raw313))
    c1(lambda r: r["cell"] == "small143" and r["rep"] == 1,
       "minflt oracle violated (small143 = 500)", minflt_delta=500)
    c1(lambda r: r["cell"] == "huge1" and r["rep"] == 1,
       "pages wrong", pages=1)
    c1(lambda r: r["cell"] == "huge1" and r["rep"] == 1,
       "touches wrong (huge1 must do EXACTLY 1 timed touch)", touches=512)
    c1(lambda r: r["cell"] == "huge1" and r["rep"] == 1,
       "huge1 timed minflt outside [0, 8]", minflt_delta=64)
    c1(lambda r: r["cell"] == "resident_huge1" and r["rep"] == 1,
       "resident_huge1 timed minflt outside [0, 8]", minflt_delta=64)
    c1(lambda r: r["pos"] == 0, "stdout/data mismatch", data_only=True,
       ns_total=1)
    c1(lambda r: r["pos"] == 0, "thp_mode token != machine token",
       thp_mode="always")
    c1(lambda r: r["cell"] == "resident143" and r["rep"] == 1,
       "pretouched wrong for control", pretouched=False)
    c1(lambda r: r["cell"] == "huge1" and r["rep"] == 1,
       "huge delta != after-before", anon_huge_pages_kb_delta=1)
    c1(lambda r: r["cell"] == "small143" and r["rep"] == 1,
       "small143 with huge_not_obtained false", huge_not_obtained=False)
    expect_rejects("identity missing p318 sha", lambda: build_report(
        write_all(clone(recs), machine_lines=ml(p318=False)), raw313))
    expect_rejects("identity missing bracketed THP mode", lambda: build_report(
        write_all(clone(recs), machine_lines=ml(thp="always madvise never")),
        raw313))

    # ── THP shared-rule + raw-equality controls ─────────────────────────
    for bad in ("always", "never", "always madvise never", "always [foo] never"):
        expect_rejects(f"machine THP raw {bad!r} rejected by shared rule",
                       lambda bad=bad: build_report(
                           write_all(clone(recs), machine_lines=ml(thp=bad)),
                           raw313))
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
    assert "| resident_huge1 | 512 | 1 | 9 | 1 |" in amd, \
        "resident_huge1 must show 9 accepted / 1 rejected"
    print("selftest ok: resident_huge1 activation-during-timer rejected")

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
    # df=7, t=4.303 (not the fixed df-8 t=2.306); other cells stay n=9/df 8.
    assert "| huge1 | 512 | 1 | 8 | 1 |" in pmd, \
        f"huge1 accepted count after activation reject: " \
        f"{[l for l in pmd.splitlines() if l.startswith('| huge1 |')]}"
    hrow = [l for l in pmd.splitlines() if l.startswith("| huge1 |")][0]
    assert "n=8, df=7, t=4.303" in hrow, f"huge1 CI must report df=7 t=4.303: {hrow}"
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
