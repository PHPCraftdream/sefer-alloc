#!/usr/bin/env python3
# P404 (task #363): synthetic parse-check for the D1 smaps census semantics.
#
# This script is an INDEPENDENT PYTHON MIRROR of the pure Rust parser
# `parse_smaps(text: &str) -> Result<Census, String>` in
# `examples/g1_wild_judge/tail_diag.rs`. It is NOT a Rust test: it contains
# no Rust, builds nothing, and runs nothing from the judge. Its only purpose
# is to pin the parser algorithm with hand-specified synthetic `/proc/self/
# smaps` fragments and HAND-CALCULATED expected counts, asserted here.
#
# Algorithm mirrored (step by step; keep in sync with `parse_smaps`):
#   1. Split the input into lines.
#   2. A VMA HEADER line is detected WITHOUT splitting on the pathname's
#      internal spaces: `split(None, 5)` (Rust: `splitn(6, whitespace)`) —
#      fields are range / perms / offset / dev / inode / rest-of-line. A
#      NO-PATHNAME header yields exactly FIVE parts in BOTH languages
#      (neither splitn nor split(maxsplit) emits a trailing empty part), so
#      the pathname defaults to absent — exactly the anonymous case asserted
#      by `case_anonymous_plain`. The rest is the pathname EXACTLY as
#      printed (boundary left-trimmed only; the kernel does not quote it, so
#      e.g. `[anon:name with space]` keeps its space).
#      Header plausibility: perms is 4 chars, offset parses as hex, inode
#      parses as decimal, dev contains ':' and the range is two hex numbers
#      joined by '-'.
#   3. Classification by PREFIX only:
#        - pathname absent                 -> anonymous
#        - pathname starts `[anon:`        -> anonymous
#        - pathname starts `[anon_shmem:`  -> anonymous
#        - any other pathname starting '[' -> named_special
#          (covers [heap], [stack], [vdso], [vvar], [vsyscall], [stack:...])
#        - anything else                   -> file_backed
#   4. Anonymous VMAs are binned by VMA size (end - start):
#      <2 MiB, 2-4 MiB, 4-8 MiB, 8-16 MiB, >=16 MiB. Per bin: mapping count,
#      summed Rss, summed AnonHugePages, counts of VmFlags hg / nh.
#   5. Excluded categories (named_special, file_backed) count mappings and
#      summed Rss only.
#   6. Fail-closed: an anonymous VMA block missing Rss, AnonHugePages or
#      VmFlags is an error; an excluded block missing Rss is an error.
#   7. rss_gap_pct = abs(sum(all census rss_kib) - rollup_rss) * 100 /
#      rollup_rss; if rollup_rss == 0 it is 0.0 when the census sum is also
#      0, else 100.0. rss_gap_over_5pct = rss_gap_pct > 5.
# Run only as:  python -B -I docs/perf/p404/p404_smaps_parse_check.py
# (-B: no .pyc cache written; -I: isolated mode.)

BINS = ["lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib"]
EDGES = [0, 2 << 20, 4 << 20, 8 << 20, 16 << 20]


def is_anon_pathname(pathname):
    # Step 3: prefix-only classification of the anonymous category.
    if pathname is None:
        return True
    return pathname.startswith("[anon:") or pathname.startswith("[anon_shmem:")


def parse_vma_header(line):
    # Step 2: first five fields whitespace-tokenized, ENTIRE remainder after
    # the inode preserved as the pathname (left-boundary-trimmed only).
    parts = line.split(None, 5)  # maxsplit=5 keeps the remainder verbatim
    if len(parts) < 5:
        return None
    rng, perms, offset, dev, inode = parts[0], parts[1], parts[2], parts[3], parts[4]
    rest = parts[5] if len(parts) == 6 else ""
    if len(perms) != 4 or ":" not in dev:
        return None
    try:
        int(offset, 16)
        int(inode)
        s, e = rng.split("-")
        s, e = int(s, 16), int(e, 16)
    except ValueError:
        return None
    pathname = rest.lstrip()  # boundary trim only
    return (s, e, pathname if pathname else None)


def size_bin(size):
    # Step 4: descending edge scan; last matching bin wins.
    b = 4
    for i in range(4, -1, -1):
        if size >= EDGES[i]:
            b = i
            break
    return b


def parse_smaps(text):
    # Steps 1, 4-6.
    bins = [{k: 0 for k in ("mappings", "rss_kib", "anon_huge_kib", "hg", "nh")}
            for _ in range(5)]
    named_special = {"mappings": 0, "rss_kib": 0}
    file_backed = {"mappings": 0, "rss_kib": 0}
    cur = None  # [anon, excluded_idx, bin, rss, ah, has_rss, has_ah, has_vf]

    def finish():
        nonlocal cur
        if cur is None:
            return None
        anon, ex, b, rss, ah, hr, ha, hv = cur
        cur = None
        if anon:
            if not (hr and ha and hv):
                return "smaps: anonymous VMA missing mandatory Rss/AnonHugePages/VmFlags"
            bins[b]["mappings"] += 1
            bins[b]["rss_kib"] += rss
            bins[b]["anon_huge_kib"] += ah
        else:
            if not hr:
                return "smaps: excluded VMA missing mandatory Rss"
            slot = named_special if ex == 0 else file_backed
            slot["mappings"] += 1
            slot["rss_kib"] += rss
        return None

    for line in text.splitlines():
        hdr = parse_vma_header(line)
        if hdr is not None:
            err = finish()
            if err:
                return None, err
            s, e, pathname = hdr
            anon = is_anon_pathname(pathname)
            if anon:
                ex = 0
            elif pathname.startswith("["):
                ex = 0  # named special (bracketed, non-[anon:*])
            else:
                ex = 1  # file-backed
            cur = [anon, ex, size_bin(e - s), 0, 0, False, False, False]
            continue
        if cur is None:
            continue
        toks = line.split()
        if not toks:
            continue
        key, vals = toks[0], toks[1:]
        if key == "Rss:":
            try:
                cur[3] = int(vals[0])
            except (ValueError, IndexError):
                return None, "smaps: bad Rss line"
            cur[5] = True
        elif key == "AnonHugePages:":
            try:
                cur[4] = int(vals[0])
            except (ValueError, IndexError):
                return None, "smaps: bad AnonHugePages line"
            cur[6] = True
        elif key == "VmFlags:":
            if cur[0]:  # hg/nh counted for anonymous VMAs only
                for f in vals:
                    if f == "hg":
                        bins[cur[2]]["hg"] += 1
                    elif f == "nh":
                        bins[cur[2]]["nh"] += 1
            cur[7] = True
    err = finish()
    if err:
        return None, err
    return {"bins": bins, "named_special": named_special, "file_backed": file_backed}, None


def census_total_rss(c):
    return sum(b["rss_kib"] for b in c["bins"]) + c["named_special"]["rss_kib"] \
        + c["file_backed"]["rss_kib"]


def rss_gap_pct(total, rollup):
    # Step 7.
    if rollup == 0:
        return 0.0 if total == 0 else 100.0
    return abs(total - rollup) * 100.0 / rollup


def hdr(start, end, perms, pathname=None):
    dev = "00:0a 17"
    path = "" if pathname is None else " " + pathname
    return f"{start:x}-{end:x} {perms} {start:x} {dev}{path}\n"


def block(start, end, perms, pathname, rss, ah, flags=None):
    text = hdr(start, end, perms, pathname)
    text += f"Size: {(end - start) // 1024} kB\n"
    text += f"Rss: {rss} kB\n"
    text += f"Pss: {rss} kB\n"
    text += f"AnonHugePages: {ah} kB\n"
    if flags is not None:
        text += "VmFlags:" + "".join(f" {f}" for f in flags) + "\n"
    return text


MIB = 1024  # sizes below are in kB units of the smaps fields, but the BIN
# decision uses the ADDRESS RANGE size (end - start bytes), not any field.


def case_anonymous_plain():
    # Two anonymous VMAs with no pathname: 1 MiB (lt_2mib) and 8 MiB
    # (8_16mib, edge-inclusive). Hand calculation:
    #   0x...-0x... size 1 MiB  -> bin lt_2mib, rss 1024, ah 0, flags rd -> nh? none
    #   size 8 MiB              -> bin 8_16mib, rss 8192, ah 4096, hg
    text = block(0x1000000, 0x1100000, "rw-p", None, 1024, 0, ["rd", "wr", "mr", "mw"])
    text += block(0x2000000, 0x2800000, "rw-p", None, 8192, 4096, ["rd", "wr", "hg"])
    c, err = parse_smaps(text)
    assert err is None, err
    assert c["bins"][0] == {"mappings": 1, "rss_kib": 1024, "anon_huge_kib": 0,
                            "hg": 0, "nh": 0}, c["bins"][0]
    assert c["bins"][3] == {"mappings": 1, "rss_kib": 8192, "anon_huge_kib": 4096,
                            "hg": 1, "nh": 0}, c["bins"][3]
    assert c["named_special"] == {"mappings": 0, "rss_kib": 0}
    assert c["file_backed"] == {"mappings": 0, "rss_kib": 0}


def case_anon_named():
    # [anon:mimalloc] 3 MiB -> bin 2_4mib; [anon_shmem:seg] 20 MiB ->
    # ge_16mib; [anon:name with space] 512 KiB -> lt_2mib (pathname keeps
    # its internal space; classification is prefix-only).
    text = block(0x3000000, 0x3300000, "rw-s", "[anon:mimalloc]", 3072, 2048,
                 ["hg"])
    text += block(0x4000000, 0x5400000, "rw-s", "[anon_shmem:seg]", 20480,
                  20480, ["hg", "nh"])
    text += block(0x6000000, 0x6080000, "rw-p", "[anon:name with space]", 512,
                  0, ["nh"])
    c, err = parse_smaps(text)
    assert err is None, err
    assert c["bins"][1] == {"mappings": 1, "rss_kib": 3072, "anon_huge_kib": 2048,
                            "hg": 1, "nh": 0}, c["bins"][1]
    assert c["bins"][4] == {"mappings": 1, "rss_kib": 20480, "anon_huge_kib": 20480,
                            "hg": 1, "nh": 1}, c["bins"][4]
    assert c["bins"][0] == {"mappings": 1, "rss_kib": 512, "anon_huge_kib": 0,
                            "hg": 0, "nh": 1}, c["bins"][0]
    assert c["named_special"] == {"mappings": 0, "rss_kib": 0}
    assert c["file_backed"] == {"mappings": 0, "rss_kib": 0}


def case_excluded():
    # Named specials [heap] (rss 100), [stack] (rss 50), [vdso] (rss 8),
    # [stack:1234] thread stack (rss 40) -> named_special {4, 198}.
    # File-backed /usr/lib/x.so (rss 300) and a path WITH a space
    # /tmp/a b.so (rss 7) -> file_backed {2, 307}. The whole remainder after
    # the inode is the pathname, so the internal space stays in the name.
    text = block(0x7000000, 0x7100000, "rw-p", "[heap]", 100, 0)
    text += block(0x8000000, 0x8100000, "rw-p", "[stack]", 50, 0)
    text += block(0x9000000, 0x9002000, "r-xp", "[vdso]", 8, 0)
    text += block(0xa000000, 0xa004000, "rw-p", "[stack:1234]", 40, 0)
    text += block(0xb000000, 0xb010000, "r-xp", "/usr/lib/x.so", 300, 0)
    text += block(0xc000000, 0xc001000, "r--p", "/tmp/a b.so", 7, 0)
    c, err = parse_smaps(text)
    assert err is None, err
    assert all(b["mappings"] == 0 for b in c["bins"]), c["bins"]
    assert c["named_special"] == {"mappings": 4, "rss_kib": 198}, c["named_special"]
    assert c["file_backed"] == {"mappings": 2, "rss_kib": 307}, c["file_backed"]


def case_fail_closed():
    # Anonymous VMA without VmFlags -> error.
    text = block(0x1000000, 0x1100000, "rw-p", None, 1024, 0)
    c, err = parse_smaps(text)
    assert c is None and err is not None, (c, err)
    # Excluded (named special) without Rss -> error.
    text = hdr(0x7000000, 0x7100000, "rw-p", "[heap]") + "Size: 1024 kB\n"
    c, err = parse_smaps(text)
    assert c is None and err is not None, (c, err)


def case_gap():
    # Census total rss = 1024 + 8192 (case 1 repeats) = 9216 against a
    # rollup rss of 9600: gap = |9216 - 9600| * 100 / 9600 = 4.0% -> flag
    # False. With rollup 8800: gap = 41600/8800 = 4.7272...% -> False.
    # With rollup 8000: gap = 121600/8000 = 15.2% -> True.
    text = block(0x1000000, 0x1100000, "rw-p", None, 1024, 0, ["rd"])
    text += block(0x2000000, 0x2800000, "rw-p", None, 8192, 4096, ["hg"])
    c, _ = parse_smaps(text)
    total = census_total_rss(c)
    assert total == 9216, total
    assert abs(rss_gap_pct(total, 9600) - 4.0) < 1e-9
    assert rss_gap_pct(total, 9600) <= 5.0
    assert abs(rss_gap_pct(total, 8800) - 4.727272727272727) < 1e-9
    assert rss_gap_pct(total, 8000) > 5.0
    assert rss_gap_pct(0, 0) == 0.0 and rss_gap_pct(5, 0) == 100.0


def main():
    case_anonymous_plain()
    case_anon_named()
    case_excluded()
    case_fail_closed()
    case_gap()
    print("p404_smaps_parse_check: all synthetic parser-mirror cases PASS "
          "(Python mirror only; NOT a Rust test)")


if __name__ == "__main__":
    main()
