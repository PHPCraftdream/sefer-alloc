#!/usr/bin/env python3
"""Synthetic-data selftest of the P644 S0 scripts; starts no build or tool."""
import dump
import etw
import summary

OBJ = """
Disassembly of section .text:

0000000000000000 <g1_wild_judge::enabled::dispatch::a_alloc::h0123456789abcdef>:
       0: pushq\t%rsi
       1: movq\t%gs:88, %rax
       a: cmpq\t$0, 8(%rax)
       f: je\t0x40 <a_alloc+0x40>
      11: prefetchw\t(%rax)
      14: movq\t%rcx, 16(%rax)
      18: addl\t$1, (%rax)
      1b: jmp\t0x20 <a_alloc+0x20>
      1d: movaps\t%xmm6, 32(%rsp)
      20: popq\t%rsi
      21: retq

0000000000000021 <$LN3>:
      40: callq\t0x45 <a_alloc+0x45>
\t\t0000000000000041:  IMAGE_REL_AMD64_REL32\trefill
      45: jmp\t0x49 <other>
\t\t0000000000000046:  IMAGE_REL_AMD64_REL32\tother
"""


def test_dump():
    functions = dump.parse(OBJ)
    assert len(functions) == 1, functions
    symbol, body = functions[0]
    assert dump.base_name(symbol) == "a_alloc" and dump.wanted(symbol)
    assert dump.base_name("<sefer::HeapCore>::lane_miss") == "lane_miss"
    assert dump.base_name("void * __cdecl mi_malloc_aligned(unsigned __int64)") == "mi_malloc_aligned"
    assert not dump.wanted("sefer::refill_magazine_slow")
    assert body[-2][2] == "refill" and body[-1][2] == "other"
    path, end = dump.walk(body)
    c = dump.counts(path)
    assert end == "ret", end
    assert (c["pushes"], c["pops"], c["xmm_saves"], c["instructions"]) == (1, 1, 0, 10), c
    assert (c["conditional_branches"], c["jumps"], c["prefetchw"]) == (1, 1, 1), c
    assert (c["loads"], c["stores"]) == (3, 2), c
    assert dump.counts(body)["xmm_saves"] == 1
    assert dump.walk(body[-1:])[1] == "tail-jump"


def test_etw():
    line = ("     SampledProfile, 1234, g1_wild_judge.exe (77), 9, 0x00007ff600001000, 2, "
            "g1_wild_judge.exe!main, g1_wild_judge.exe!core::f<a::B, c::D>, 1, Unbatched")
    s = etw.parse_sample(line)
    assert s[2] == "g1_wild_judge.exe" and s[3] == "core::f<a::B, c::D>" and s[4] == 1, s
    kernel = line.replace("0x00007ff600001000", "0xfffff80000001000").replace(
        "g1_wild_judge.exe!core::f<a::B, c::D>", "ntoskrnl.exe!MiResolveDemandZeroFault")
    functions, _ = etw.reduce_dump([line, kernel, "SampledProfile, TimeStamp, x", "junk"])
    assert functions[("user", "g1_wild_judge.exe", "core::f<a::B, c::D>")] == 1
    assert functions[("kernel", "ntoskrnl.exe", "MiResolveDemandZeroFault")] == 1
    total, own = etw.events(
        ["BeginHeader", "Fake, a (5)", "EndHeader", "PageFault, 1, python.exe (5), 2",
         "PageFault, 1, other.exe (55), 2"], 5)
    assert total["PageFault"] == 2 and own["PageFault"] == 1 and "Fake" not in total


def test_summary():
    def sample(mode, faults, touch):
        return {"kind": "sample", "mode": mode, "size_bytes": summary.RULE_SIZE, "rep": 0,
                "alloc_ns": 1, "touch_ns": touch, "faults": faults, "release_ns": 1}
    plain = sample("plain", 1024, 1000)
    assert summary.h1([plain, sample("va2_64k", 64, 600)])[0] == "kept"
    assert summary.h1([plain, sample("va2_64k", 64, 800)])[0] == "dropped"
    assert summary.h1([plain, sample("va2_64k", 256, 100)])[0] == "dropped"
    refused = {"kind": "alloc_check", "mode": "va2_64k", "ok": False, "error": 1314}
    assert "1314" in summary.h1([refused])[1]
    assert summary.h1([])[0] == "no-data"

    def dumps(pushes, end="ret"):
        f = {"name": "p644_sefer_alloc", "path_end": end,
             "path": {"pushes": pushes, "xmm_saves": 0, "instructions": 9}}
        return {"windows-production": {"functions": [f]}}
    assert summary.h4(dumps(2))[0] == "kept"
    assert summary.h4(dumps(0))[0] == "dropped"
    assert summary.h4(dumps(0, "indirect-jump"))[0] == "no-data"
    assert summary.h4({})[0] == "no-data"


if __name__ == "__main__":
    test_dump()
    test_etw()
    test_summary()
    print("p644 selftest ok")
