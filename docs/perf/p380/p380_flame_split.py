#!/usr/bin/env python3
"""P502/P380 large_dense flame-graph split (task #442; measurement only).

Reads ONLY the two committed gzip flame-graph SVGs

    docs/perf/p380/results/profile/flamegraph/large_dense-sefer.svg.gz
    docs/perf/p380/results/profile/flamegraph/large_dense-mi.svg.gz

and classifies every frame's self samples exactly once.  The inferno SVG is
flat: each frame is a `<g><title>...</title><rect .../></g>` element, hierarchy
is encoded by the rect `y` level and the `fg:x` / `fg:w` sample interval, and
a frame's SELF count is its width minus the widths of its immediate children.

Taxonomy (mutually exclusive, exhaustive):
  1. page_fault_any_exc - any ancestry frame name contains `exc_page_fault`.
                        This is deliberately a BROAD page-fault group: the
                        exception entry covers read faults (e.g. do_read_fault),
                        write faults, instruction faults, and other classes,
                        and the SVG carries no fault-type annotation.  The
                        group makes no write-fault claim and is not "user page
                        faults" exclusively.  Kernel zeroing frames under this
                        branch are reported as a NON-ADDITIVE annotation whose
                        values are SELF SUMS over zeroing frames; they are not
                        a separate top-level group and not a subtree total.
  2. memory_syscall   - no `exc_page_fault` frame; any ancestry
                        function/syscall name is mmap/mmap64/munmap/madvise/
                        mremap/brk/sbrk.
  3. other_user       - no page-fault frame, no memory syscall, not
                        unresolved, no kernel-boundary frame; split explicitly
                        into sefer / mimalloc / g1_wild_judge /
                        other_user_runtime.
  4. other_kernel     - no page-fault frame, no memory syscall, not
                        unresolved; the ancestry contains a kernel/user
                        boundary symbol (entry_SYSCALL_64_after_hwframe,
                        do_syscall_64, x64_sys_call, __x64_sys_*,
                        __ia32_sys_*, __do_sys_*, asm_exc_*, asm_sysvec_*).
  5. unresolved       - no page-fault frame, no memory syscall; the leaf name
                        is blank (an empty title name), `[unknown]`, `???`,
                        `<unknown>`, `unknown`, or `0x...`.  Named symbols are
                        never put here.

Because the SVGs carry no `[k]` markers, kernel membership outside the
page-fault and memory-syscall branches is recognized conservatively from those
boundary symbols; frames without them are counted as user.  Zeroing prefixes
are `kernel_init_pages`, `clear_page`, and `clear_huge_page`.

Fail-closed invariants: title samples == `fg:w`; title percent agrees with
`fg:w / root width`; frames at each level are disjoint and ordered; every
non-root frame has one containing parent; `sum(frame-self) == root width`;
the root total and P380 T4 broad page-fault and zeroing-self-sum counts match;
every frame is assigned exactly one group and one other_user subtotal; zeroing
outside the broad page-fault group is empty.

Modes:
  (default)              regenerate the byte-exact block in
                         docs/perf/P502_P380_LARGE_DENSE_FLAME_SPLIT.md and
                         write ..._summary.csv
  --check-report PATH    mandatory non-empty PATH; byte-compare the block, no
                         writes.  A missing value or an empty string is an
                         error before any input is loaded or any file written;
                         it never falls through to default generation.
  --print                print the generated block only, no writes
  --selftest             synthetic parser/group/zeroing/sum/splice/CLI tests

Report checking is binary: the report is opened with mode `rb`, BEGIN/END
markers and the generated block are compared byte for byte, and CRLF line
endings are rejected (never normalized).

Run as `python -B -I docs/perf/p380/p380_flame_split.py` (no `__pycache__`).
gzip payloads are decompressed only inside a system temporary directory and
removed.  No output contains a machine-local path.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import gzip
import hashlib
import html
import io
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PERF))

INPUT_DIR_REL = "docs/perf/p380/results/profile/flamegraph"
REPORT_REL = "docs/perf/P502_P380_LARGE_DENSE_FLAME_SPLIT.md"
CSV_REL = "docs/perf/P502_P380_LARGE_DENSE_FLAME_SPLIT_summary.csv"
GENERATOR_REL = "docs/perf/p380/p380_flame_split.py"
REPORT_PATH = os.path.join(REPO, REPORT_REL)
CSV_PATH = os.path.join(REPO, CSV_REL)
CHECK_CMD = f"python -B -I {GENERATOR_REL} --check-report {REPORT_REL}"

BEGIN_MARK = ("<!-- BEGIN GENERATED P502 P380 LARGE DENSE FLAME SPLIT "
              "(docs/perf/p380/p380_flame_split.py; do not edit) -->")
END_MARK = "<!-- END GENERATED P502 P380 LARGE DENSE FLAME SPLIT -->"

# Generator constants copied from P380's provenance section.  They are not
# derived from the SVG inputs and are not measurement results; they live in
# the generated block so the prose outside it carries no numeric run id.
PROVENANCE_PINS = (
    ("P380 source branch", "main"),
    ("P380 source commit", "d2ee8f7eede006decb593877cf8b70db65aacf37"),
    ("P380 profile run id", "48274767299"),
    ("P380 sampled-slot HEAD", "ded2b684635221d6dfbf36ddce12c8a6501329ec"),
    ("P380 sampled machine", "one AMD EPYC 9V74"),
)

# P380 T4 cross-check figures are unchanged.  Key names state that the
# page-fault value is the BROAD `exc_page_fault` membership count, not a
# write-fault count, and that the zeroing figure is a self-sum over frames.
ARMS = (
    {"arm": "sefer", "file": "large_dense-sefer.svg.gz",
     "total": 2294, "page_fault_any_exc": 1266, "zeroing_self_sum": 450},
    {"arm": "mi", "file": "large_dense-mi.svg.gz",
     "total": 693, "page_fault_any_exc": 289, "zeroing_self_sum": 270},
)

PAGE_FAULT_MARKER = "exc_page_fault"
PAGE_FAULT_SCOPE = "any_stack_with_exc_page_fault_broad_not_write_specific"
ZEROING_PREFIXES = ("kernel_init_pages", "clear_page", "clear_huge_page")

GROUPS = (
    "page_fault_any_exc",
    "memory_syscall",
    "other_user",
    "other_kernel",
    "unresolved",
)
USER_SUBTOTALS = ("sefer", "mimalloc", "g1_wild_judge", "other_user_runtime")

KERNEL_BOUNDARIES = (
    "entry_SYSCALL_64", "do_syscall_64", "x64_sys_call",
    "__x64_sys_", "__ia32_sys_", "__do_sys_",
    "asm_exc_", "asm_sysvec_",
)
MEM_SYSCALL_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"(?:__x64_sys_|__ia32_sys_|__do_sys_|sys_|do_|__GI___|__vm_|__)?"
    r"(?:mmap(?:64)?|munmap|madvise|mremap|brk|sbrk)"
    r"(?:_|[^A-Za-z0-9_]|$)")
SEFER_RE = re.compile(r"sefer|alloccore|alloc_core|heapcore|heap_core|dealloc_fast")
MI_RE = re.compile(r"(?<![a-z0-9])(?:_?mi_|mimalloc)")

FRAME_RE = re.compile(r"<g><title>(.*?)</title><rect ([^>]*)/>", re.S)
ATTR_RE = re.compile(r'([A-Za-z:_-]+)="([^"]*)"')
TITLE_RE = re.compile(
    r"^(.*) \(([0-9][0-9,]*) samples, ([0-9]+(?:\.[0-9]+)?)%\)$", re.S)

CSV_FIELDS = [
    "arm", "total_samples", "group", "subgroup", "frame",
    "self_samples", "width_samples", "share_numerator", "share_denominator",
    "page_fault_any_exc_path", "page_fault_semantics",
    "memory_syscall_path", "zeroing_self_in_page_fault_any_exc",
]


class Fail(Exception):
    pass


def require(cond, msg):
    if not cond:
        raise Fail(msg)


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def write_bytes_if_changed(path, data):
    if os.path.isfile(path) and read_bytes(path) == data:
        return False
    with open(path, "wb") as fh:
        fh.write(data)
    return True


def write_if_changed(path, text):
    return write_bytes_if_changed(path, text.encode("utf-8"))


def base_name(name):
    return name.split("+", 1)[0]


def is_zeroing(name):
    return base_name(name).startswith(ZEROING_PREFIXES)


def is_unresolved(name):
    n = name.strip()
    if n == "" or n in ("[unknown]", "???", "<unknown>", "unknown"):
        return True
    return re.fullmatch(r"0x[0-9a-fA-F]+", n) is not None


def parse_title(title):
    m = TITLE_RE.match(title)
    require(m is not None, f"unparsable frame title: {title[:120]!r}")
    name, samples, pct = m.group(1), m.group(2), m.group(3)
    # A blank title name is a genuine unresolved symbol, not a parse error:
    # it is allowed through and `is_unresolved` classifies it as unresolved.
    return html.unescape(name), int(samples.replace(",", "")), float(pct)


def check_partition(frames, total):
    for f in frames:
        require(f["self"] >= 0,
                f"frame {f['name']!r} self count is negative ({f['self']})")
    self_sum = sum(f["self"] for f in frames)
    require(self_sum == total,
            f"sum(frame-self) {self_sum} != total {total}")


def parse_svg(text):
    require("<svg " in text and "</svg>" in text, "not an SVG document")
    frames = []
    for m in FRAME_RE.finditer(text):
        title, attr_text = m.group(1), m.group(2)
        attrs = dict(ATTR_RE.findall(attr_text))
        for key in ("fg:x", "fg:w", "y"):
            require(key in attrs, f"frame rect missing {key}: {attr_text[:120]!r}")
        name, samples, pct = parse_title(title)
        x, w, y = int(attrs["fg:x"]), int(attrs["fg:w"]), int(attrs["y"])
        require(w > 0, f"frame {name!r} has non-positive width {w}")
        require(samples == w,
                f"frame {name!r}: title samples {samples} != fg:w {w}")
        frames.append({"name": name, "x": x, "w": w, "y": y,
                       "title_samples": samples, "title_pct": pct, "self": w})
    require(frames, "SVG contains no flame-graph frames")

    total = max(f["x"] + f["w"] for f in frames)
    for f in frames:
        require(f["x"] >= 0 and f["x"] + f["w"] <= total,
                f"frame {f['name']!r} lies outside [0,{total}]")
        expected_pct = 100.0 * f["w"] / total
        require(abs(f["title_pct"] - expected_pct) <= 0.0051,
                f"frame {f['name']!r}: title percent {f['title_pct']} "
                f"disagrees with {f['w']}/{total} = {expected_pct:.4f}")

    levels = sorted({f["y"] for f in frames}, reverse=True)
    by_level = {y: sorted((f for f in frames if f["y"] == y),
                          key=lambda f: (f["x"], f["w"]))
                for y in levels}
    for y, row in by_level.items():
        for left, right in zip(row, row[1:]):
            require(left["x"] + left["w"] <= right["x"],
                    f"overlapping frames at y={y}: "
                    f"{left['name']!r} and {right['name']!r}")

    parents = {}
    previous = []
    for y in levels:
        row = by_level[y]
        j = 0
        for f in row:
            while j < len(previous) and \
                    previous[j]["x"] + previous[j]["w"] <= f["x"]:
                j += 1
            parent = None
            if j < len(previous):
                cand = previous[j]
                if cand["x"] <= f["x"] and \
                        f["x"] + f["w"] <= cand["x"] + cand["w"]:
                    parent = cand
            parents[id(f)] = parent
        previous = row

    roots = [f for f in frames if parents[id(f)] is None]
    require(len(roots) == 1, f"expected exactly one root frame, got {len(roots)}")
    root = roots[0]
    require(root["x"] == 0 and root["w"] == total,
            f"root frame does not cover [0,{total}]")
    for f in frames:
        parent = parents[id(f)]
        if parent is not None:
            require(parent["y"] > f["y"], "parent level is not above child")
            parent["self"] -= f["w"]
    check_partition(frames, total)
    return frames, parents, total


def ancestry(f, parents):
    out = []
    while f is not None:
        out.append(f)
        f = parents[id(f)]
    return out


def user_subtotal(names):
    low = [base_name(n).lower() for n in names]
    if any(SEFER_RE.search(n) for n in low):
        return "sefer"
    if any(MI_RE.search(n) for n in low):
        return "mimalloc"
    if any("g1_wild_judge" in n for n in low):
        return "g1_wild_judge"
    return "other_user_runtime"


def classify(frames, parents):
    counts = {g: {"samples": 0, "frames": 0} for g in GROUPS}
    subtotals = {s: 0 for s in USER_SUBTOTALS}
    for f in frames:
        names = [p["name"] for p in ancestry(f, parents)]
        text = ";".join(names)
        page_fault_any_exc = PAGE_FAULT_MARKER in text
        memory_syscall = any(MEM_SYSCALL_RE.search(n) for n in names)
        kernel_boundary = any(
            any(b in n for b in KERNEL_BOUNDARIES) for n in names)
        if page_fault_any_exc:
            group = "page_fault_any_exc"
        elif memory_syscall:
            group = "memory_syscall"
        elif is_unresolved(f["name"]):
            group = "unresolved"
        elif kernel_boundary:
            group = "other_kernel"
        else:
            group = "other_user"
        subgroup = user_subtotal(names) if group == "other_user" else ""
        f["group"] = group
        f["subgroup"] = subgroup
        f["page_fault_any_exc_path"] = page_fault_any_exc
        f["memory_syscall_path"] = memory_syscall
        f["zeroing_self_in_page_fault_any_exc"] = (
            page_fault_any_exc and is_zeroing(f["name"]))
        counts[group]["samples"] += f["self"]
        counts[group]["frames"] += 1
        if subgroup:
            subtotals[subgroup] += f["self"]
    return counts, subtotals


def load_arm(spec):
    src = os.path.join(REPO, INPUT_DIR_REL, spec["file"])
    rel = f"{INPUT_DIR_REL}/{spec['file']}"
    require(os.path.isfile(src), f"missing committed input {rel}")
    gz = read_bytes(src)
    require(gz[:2] == b"\x1f\x8b", f"{spec['file']} is not gzip")
    with tempfile.TemporaryDirectory(prefix="p502_flame_split_") as tmp:
        dst = os.path.join(tmp, spec["file"][:-3])
        with open(dst, "wb") as fh:
            fh.write(gzip.decompress(gz))
        raw = read_bytes(dst)
    require(raw.startswith(b"<?xml"), f"{spec['file']}: payload is not XML")
    text = raw.decode("utf-8", errors="strict")
    frames, parents, total = parse_svg(text)
    require(total == spec["total"],
            f"{spec['arm']}: root total {total} != P380 T4 total "
            f"{spec['total']}")
    counts, subtotals = classify(frames, parents)
    require(sum(c["samples"] for c in counts.values()) == total,
            f"{spec['arm']}: group sum != total")
    require(sum(subtotals.values()) == counts["other_user"]["samples"],
            f"{spec['arm']}: user subtotals != other_user group")
    page_fault_any_exc = counts["page_fault_any_exc"]["samples"]
    zeroing_self_sum = sum(f["self"] for f in frames if is_zeroing(f["name"]))
    zeroing_in_page_fault = sum(
        f["self"] for f in frames
        if f["zeroing_self_in_page_fault_any_exc"])
    require(page_fault_any_exc == spec["page_fault_any_exc"],
            f"{spec['arm']}: broad page-fault samples {page_fault_any_exc} "
            f"!= P380 T4 broad value {spec['page_fault_any_exc']}")
    require(zeroing_self_sum == spec["zeroing_self_sum"],
            f"{spec['arm']}: zeroing self-sum {zeroing_self_sum} != P380 T4 "
            f"value {spec['zeroing_self_sum']}")
    require(zeroing_in_page_fault == zeroing_self_sum,
            f"{spec['arm']}: zeroing self-sum inside page_fault_any_exc "
            f"{zeroing_in_page_fault} != total zeroing self-sum "
            f"{zeroing_self_sum}; zeroing outside the broad page-fault group")
    read_fault_frames = [
        f for f in frames if base_name(f["name"]).startswith("do_read_fault")]
    return {
        "spec": spec,
        "frames": frames,
        "parents": parents,
        "counts": counts,
        "subtotals": subtotals,
        "total": total,
        "page_fault_any_exc": page_fault_any_exc,
        "zeroing_self_sum": zeroing_self_sum,
        "zeroing_in_page_fault": zeroing_in_page_fault,
        "read_fault": {
            "frames": len(read_fault_frames),
            "width_sum": sum(f["w"] for f in read_fault_frames),
            "self_sum": sum(f["self"] for f in read_fault_frames),
            "inside_frames": sum(
                1 for f in read_fault_frames
                if f["group"] == "page_fault_any_exc"),
            "inside_width_sum": sum(
                f["w"] for f in read_fault_frames
                if f["group"] == "page_fault_any_exc"),
            "inside_self_sum": sum(
                f["self"] for f in read_fault_frames
                if f["group"] == "page_fault_any_exc"),
        },
        "gzip_bytes": len(gz),
        "gzip_sha256": sha256_hex(gz),
        "raw_bytes": len(raw),
        "raw_sha256": sha256_hex(raw),
        "levels": len({f["y"] for f in frames}),
    }


def render_block(arms):
    lines = [BEGIN_MARK, "",
             "# P502/P380 large_dense flame split (GENERATED - task #442)", "",
             f"Generator: `{GENERATOR_REL}` (stdlib only, `python -B -I`).",
             f"Verify byte-exactness with: `{CHECK_CMD}`.", "",
             "Provenance: the only inputs are the committed gzip SVGs under "
             f"`{INPUT_DIR_REL}/`; gzip payloads were decompressed only in a "
             "system temporary directory and removed.  All measured numbers "
             "below are sample counts from those files; the provenance-pin "
             "table is constants copied from P380 and is not derived from the "
             "SVGs.  Shares are exact `numerator/denominator`; no bare "
             "percentage is emitted.  No absolute machine path appears in "
             "this block.", "",
             "## Provenance pins", "",
             "These constants are copied from P380's provenance section; they "
             "are not derived from the SVG inputs and are not measurement "
             "results.", "",
             "| pin | value |",
             "|---|---|"]
    for key, value in PROVENANCE_PINS:
        lines.append(f"| {key} | `{value}` |")
    lines += ["", "## Inputs", "",
              "| arm | input | gzip bytes | gzip sha256 | raw SVG bytes | "
              "raw sha256 | frames | y levels | total samples | sum frame-self |",
              "|---|---|---:|---|---:|---:|---:|---:|---:|---:|"]
    for a in arms:
        lines.append(
            f"| {a['spec']['arm']} | `{a['spec']['file']}` | "
            f"{a['gzip_bytes']} | `{a['gzip_sha256']}` | {a['raw_bytes']} | "
            f"`{a['raw_sha256']}` | {len(a['frames'])} | {a['levels']} | "
            f"{a['total']} | {sum(f['self'] for f in a['frames'])} |")
    lines += ["", "## Membership rule", "",
              "| group | membership rule |",
              "|---|---|",
              "| `page_fault_any_exc` | any ancestry frame name contains "
              "`exc_page_fault`; a BROAD page-fault group covering read, "
              "write, instruction, and other fault classes, with no "
              "write-fault inference |",
              "| `memory_syscall` | no `exc_page_fault` frame; any ancestry "
              "function/syscall name is mmap/mmap64/munmap/madvise/mremap/"
              "brk/sbrk |",
              "| `other_user` | no page-fault frame, no memory syscall, not "
              "unresolved, and no kernel-boundary frame in the ancestry |",
              "| `other_kernel` | no page-fault frame, no memory syscall, not "
              "unresolved; ancestry contains entry_SYSCALL_64_after_hwframe, "
              "do_syscall_64, x64_sys_call, __x64_sys_*, __ia32_sys_*, "
              "__do_sys_*, asm_exc_*, or asm_sysvec_* |",
              "| `unresolved` | no page-fault frame, no memory syscall; leaf "
              "name is blank (an empty title name), `[unknown]`, `???`, "
              "`<unknown>`, `unknown`, or `0x...` |", "",
              "## Exhaustive, disjoint groups", "",
              "| arm | group | self samples | share | frames in group |",
              "|---|---|---:|---|---:|"]
    for a in arms:
        for g in GROUPS:
            c = a["counts"][g]
            lines.append(
                f"| {a['spec']['arm']} | `{g}` | {c['samples']} | "
                f"{c['samples']}/{a['total']} | {c['frames']} |")
        lines.append(
            f"| {a['spec']['arm']} | **total** | {a['total']} | "
            f"{a['total']}/{a['total']} | {len(a['frames'])} |")
    lines += ["", "## `other_user` subtotals", "",
              "| arm | subtotal | self samples | share |",
              "|---|---|---:|---|"]
    for a in arms:
        for s in USER_SUBTOTALS:
            lines.append(
                f"| {a['spec']['arm']} | `{s}` | {a['subtotals'][s]} | "
                f"{a['subtotals'][s]}/{a['total']} |")
        lines.append(
            f"| {a['spec']['arm']} | **other_user total** | "
            f"{a['counts']['other_user']['samples']} | "
            f"{a['counts']['other_user']['samples']}/{a['total']} |")
    lines += ["", "## Zeroing self-sum annotation (non-additive)", "",
              "The values below are self-sums over zeroing frames: each value "
              "sums the `self` samples of frames whose base name starts with "
              "`kernel_init_pages`, `clear_page`, or `clear_huge_page`.  They "
              "are already part of `page_fault_any_exc`; they are non-additive "
              "annotations, are not subtree totals, and must not be added to "
              "any group total.", "",
              "| arm | annotation | self samples | share | relation |",
              "|---|---|---:|---|---|"]
    for a in arms:
        lines.append(
            f"| {a['spec']['arm']} | zeroing self-sum inside "
            f"`page_fault_any_exc` | {a['zeroing_in_page_fault']} | "
            f"{a['zeroing_in_page_fault']}/{a['total']} | "
            "subset of `page_fault_any_exc`, not added |")
        lines.append(
            f"| {a['spec']['arm']} | zeroing self-sum outside "
            f"`page_fault_any_exc` | 0 | 0/{a['total']} | checked empty |")
    lines += ["", "### Zeroing frame self-sum detail", "",
              "| arm | zeroing frame | self samples | share | inside "
              "`page_fault_any_exc` |",
              "|---|---|---:|---|---|"]
    for a in arms:
        agg = {}
        for f in a["frames"]:
            if is_zeroing(f["name"]) and f["self"] > 0:
                agg[f["name"]] = agg.get(f["name"], 0) + f["self"]
        for name, n in sorted(agg.items(), key=lambda kv: (-kv[1], kv[0])):
            lines.append(
                f"| {a['spec']['arm']} | `{name}` | {n} | {n}/{a['total']} | "
                "yes |")
        if not agg:
            lines.append(f"| {a['spec']['arm']} | (none) | 0 | 0/{a['total']} | n/a |")
    lines += ["", "## Broad page-fault scope evidence", "",
              "`do_read_fault` is a read-fault path.  These rows show that it "
              "is present in this data and that the frame is inside the broad "
              "`page_fault_any_exc` group, so the group is not a write-fault "
              "subset.", "",
              "| arm | frame prefix | frames | width samples | self-sum | "
              "frames inside `page_fault_any_exc` | inside width samples | "
              "inside self-sum |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
    for a in arms:
        rf = a["read_fault"]
        lines.append(
            f"| {a['spec']['arm']} | `do_read_fault` | {rf['frames']} | "
            f"{rf['width_sum']} | {rf['self_sum']} | {rf['inside_frames']} | "
            f"{rf['inside_width_sum']} | {rf['inside_self_sum']} |")
    lines += ["", "## P380 T4 cross-check", "",
              "| arm | metric | measured | P380 T4 expected | match |",
              "|---|---|---:|---:|---|"]
    for a in arms:
        for key, measured, expected in (
                ("total samples", a["total"], a["spec"]["total"]),
                ("page-fault (`exc_page_fault`, broad) samples",
                 a["page_fault_any_exc"], a["spec"]["page_fault_any_exc"]),
                ("zeroing-frame self-sum samples", a["zeroing_self_sum"],
                 a["spec"]["zeroing_self_sum"]),
                ("group sum", sum(c["samples"] for c in a["counts"].values()),
                 a["spec"]["total"])):
            lines.append(
                f"| {a['spec']['arm']} | {key} | {measured} | {expected} | "
                f"{'yes' if measured == expected else 'NO'} |")
    lines += ["", "## Explicit remaining frames", "",
              "`other_user_runtime` and `unresolved` frames are listed so no "
              "resolved symbol is treated as unresolved and no named runtime "
              "symbol disappears into a residual bucket.  An empty backtick "
              "pair denotes a genuinely empty title name.", "",
              "| arm | bucket | frame | self samples | share |",
              "|---|---|---|---:|---|"]
    for a in arms:
        for f in a["frames"]:
            if f["self"] and f["subgroup"] == "other_user_runtime":
                lines.append(
                    f"| {a['spec']['arm']} | `other_user_runtime` | "
                    f"`{f['name']}` | {f['self']} | {f['self']}/{a['total']} |")
        for f in a["frames"]:
            if f["self"] and f["group"] == "unresolved":
                lines.append(
                    f"| {a['spec']['arm']} | `unresolved` | `{f['name']}` | "
                    f"{f['self']} | {f['self']}/{a['total']} |")
    lines += ["", END_MARK, ""]
    return "\n".join(lines)


def csv_rows(arms):
    rows = []
    order = {g: i for i, g in enumerate(GROUPS)}
    for a in arms:
        frame_rows = []
        for f in a["frames"]:
            frame_rows.append({
                "arm": a["spec"]["arm"],
                "total_samples": a["total"],
                "group": f["group"],
                "subgroup": f["subgroup"],
                "frame": f["name"],
                "self_samples": f["self"],
                "width_samples": f["w"],
                "share_numerator": f["self"],
                "share_denominator": a["total"],
                "page_fault_any_exc_path": (
                    "1" if f["page_fault_any_exc_path"] else "0"),
                "page_fault_semantics": (
                    PAGE_FAULT_SCOPE if f["page_fault_any_exc_path"] else ""),
                "memory_syscall_path": (
                    "1" if f["memory_syscall_path"] else "0"),
                "zeroing_self_in_page_fault_any_exc": (
                    "1" if f["zeroing_self_in_page_fault_any_exc"] else "0"),
            })
        frame_rows.sort(key=lambda r: (order[r["group"]],
                                       -r["self_samples"], r["frame"]))
        rows.extend(frame_rows)
    return rows


def assert_no_machine_paths(text, where):
    bad = [t for t in ("D:/", "D:\\", "C:/", "C:\\", "/home/", "/Users/",
                       "/mnt/", os.sep + "dev" + os.sep + "rust")
           if t in text]
    require(not bad, f"{where} contains a machine-path-looking token: {bad}")


def splice_block(report_path, block, check_only):
    require(os.path.isfile(report_path),
            f"{report_path}: report file missing")
    data = read_bytes(report_path)
    require(b"\r\n" not in data,
            f"{report_path}: CRLF line endings are not accepted; the report "
            "and its generated block must use LF")
    begin = BEGIN_MARK.encode("utf-8")
    end = END_MARK.encode("utf-8")
    block_bytes = block.rstrip("\n").encode("utf-8")
    require(block_bytes.endswith(end),
            "generated block does not end with the END marker")
    require(data.count(begin) == 1,
            f"{report_path}: expected exactly one BEGIN marker")
    require(data.count(end) == 1,
            f"{report_path}: expected exactly one END marker")
    i = data.find(begin)
    j = data.find(end, i) + len(end)
    require(j > i, "END marker precedes BEGIN marker")
    current = data[i:j]
    if check_only:
        require(current == block_bytes,
                f"{report_path}: generated block differs from committed block")
        print(f"OK: {report_path} generated block is byte-identical")
        return
    new_data = data[:i] + block_bytes + data[j:]
    if new_data != data:
        write_bytes_if_changed(report_path, new_data)


def write_csv(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    text = buf.getvalue()
    assert_no_machine_paths(text, CSV_REL)
    write_if_changed(CSV_PATH, text)


def synthetic_fixture():
    frames = (
        ("all", 0, 20, 100),
        ("exc_page_fault+0x1", 0, 5, 84),
        ("kernel_init_pages+0x3a", 0, 2, 68),
        ("handle_mm_fault+0x1", 2, 3, 68),
        ("__x64_sys_mmap+0x1", 5, 4, 84),
        ("free_unref_folios+0x1", 5, 4, 68),
        ("g1_wild_judge::run_main+0x1", 9, 4, 84),
        ("AllocCore::alloc+0x1", 9, 2, 68),
        ("mi_free+0x1", 11, 1, 68),
        ("_start+0x1", 13, 2, 84),
        ("", 13, 1, 68),
        ("do_lookup_x+0x1", 14, 1, 68),
        ("do_syscall_64+0x1", 15, 3, 84),
        ("[unknown]", 18, 2, 84),
    )
    parts = ['<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg">']
    for name, x, w, y in frames:
        parts.append(
            f'<g><title>{html.escape(name)} ({w} samples, '
            f'{100.0 * w / 20:.2f}%)</title><rect x="0%" y="{y}" '
            f'width="0%" height="15" fill="rgb(1,2,3)" fg:x="{x}" '
            f'fg:w="{w}"/></g>')
    parts.append("</svg>")
    return "".join(parts)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--check-report", metavar="PATH", default=None)
    ap.add_argument("--print", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    return ap, ap.parse_args(argv)


def select_mode(args):
    # None (flag absent) is the only thing that selects default generation.
    # An empty string is an explicit but invalid PATH and must fail before
    # any input is loaded or any file is written.
    if args.selftest:
        return "selftest", None
    if args.check_report is not None:
        require(args.check_report.strip() != "",
                "--check-report requires a non-empty PATH; an empty string "
                "is an error and never falls back to default generation")
        return "check", args.check_report
    if args.print:
        return "print", None
    return "default", None


def _legacy_select_mode(args):
    """Counterfactual model of the pre-fix truthiness-based mode selection."""
    if args.selftest:
        return "selftest"
    if args.check_report:
        return "check"
    if args.print:
        return "print"
    return "default"


def _legacy_check_report_text(path, block):
    """Counterfactual model of the pre-fix text-mode block comparison."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    i = text.index(BEGIN_MARK)
    j = text.index(END_MARK) + len(END_MARK)
    return text[i:j] == block.rstrip("\n")


def selftest():
    frames, parents, total = parse_svg(synthetic_fixture())
    require(total == 20, "synthetic total")
    counts, subtotals = classify(frames, parents)
    want = {"page_fault_any_exc": 5, "memory_syscall": 4, "other_user": 5,
            "other_kernel": 3, "unresolved": 3}
    got = {g: counts[g]["samples"] for g in GROUPS}
    require(got == want, f"synthetic groups {got} != {want}")
    want_sub = {"sefer": 2, "mimalloc": 1, "g1_wild_judge": 1,
                "other_user_runtime": 1}
    require(subtotals == want_sub,
            f"synthetic subtotals {subtotals} != {want_sub}")
    zeroing = sum(f["self"] for f in frames if f["zeroing_self_in_page_fault_any_exc"])
    require(zeroing == 2, f"synthetic zeroing self-sum {zeroing} != 2")
    print("OK: synthetic 5-group / subtotal / zeroing-self-sum selftest passed")

    blank = [f for f in frames if f["name"] == ""]
    require(len(blank) == 1 and blank[0]["group"] == "unresolved",
            "empty title name is not classified as unresolved")
    runtime = [f for f in frames if f["name"].startswith("do_lookup_x")]
    require(runtime and all(
        f["group"] == "other_user" and f["subgroup"] == "other_user_runtime"
        for f in runtime),
        "named runtime frame was mixed into unresolved")
    print("OK: blank-name unresolved / named-runtime separation selftest passed")

    broken = [dict(f) for f in frames]
    broken[0]["self"] += 1
    try:
        check_partition(broken, total)
    except Fail:
        print("OK: sum(frame-self) violation rejection selftest passed")
    else:
        raise Fail("sum(frame-self) violation was accepted")

    bad_overlap = synthetic_fixture().replace('fg:x="18" fg:w="2"',
                                              'fg:x="17" fg:w="2"')
    try:
        parse_svg(bad_overlap)
    except Fail:
        print("OK: overlapping-frame rejection selftest passed")
    else:
        raise Fail("overlapping synthetic frames were accepted")

    bad_count = synthetic_fixture().replace("[unknown] (2 samples",
                                            "[unknown] (1 samples")
    try:
        parse_svg(bad_count)
    except Fail:
        print("OK: title-samples / fg:w mismatch rejection selftest passed")
    else:
        raise Fail("title/fg:w mismatch was accepted")

    try:
        assert_no_machine_paths("prefix C:/machine/private suffix", "selftest")
    except Fail:
        print("OK: machine-path rejection selftest passed")
    else:
        raise Fail("machine-path token was accepted")

    block = BEGIN_MARK + "\n\nsynthetic block\n\n" + END_MARK + "\n"
    with tempfile.TemporaryDirectory(prefix="p502_flame_split_splice_") as tmp:
        path = os.path.join(tmp, "report.md")
        with open(path, "wb") as fh:
            fh.write(("before\n" + BEGIN_MARK + "\nOLD\n" + END_MARK +
                      "\nafter\n").encode("utf-8"))
        splice_block(path, block, check_only=False)
        first = read_bytes(path)
        splice_block(path, block, check_only=False)
        second = read_bytes(path)
        require(first == second, "second splice changed the report")
        require(b"\r\n" not in second, "splice emitted CRLF")
        print("OK: binary splice idempotence selftest passed")

        crlf_path = os.path.join(tmp, "report-crlf.md")
        crlf_text = ("before\n" + block.rstrip("\n") +
                     "\nafter\n").replace("\n", "\r\n")
        with open(crlf_path, "wb") as fh:
            fh.write(crlf_text.encode("utf-8"))
        require(_legacy_check_report_text(crlf_path, block) is True,
                "counterfactual failed: old text-mode comparison did not "
                "accept the CRLF report")
        try:
            splice_block(crlf_path, block, check_only=True)
        except Fail:
            print("OK: CRLF rejection selftest passed (old text-mode check "
                  "accepted it; new binary check rejects it)")
        else:
            raise Fail("CRLF report was accepted")

    _, empty_args = parse_args(["--check-report", ""])
    require(_legacy_select_mode(empty_args) == "default",
            "counterfactual failed: old empty PATH did not fall through to "
            "default generation")
    try:
        select_mode(empty_args)
    except Fail:
        print("OK: empty --check-report PATH rejection selftest passed "
              "(old truthiness test fell through to default generation)")
    else:
        raise Fail("empty --check-report PATH was accepted")

    try:
        with contextlib.redirect_stderr(io.StringIO()):
            parse_args(["--check-report"])
    except SystemExit:
        print("OK: --check-report without PATH rejection selftest passed")
    else:
        raise Fail("--check-report without PATH was accepted")


def main(argv=None):
    _, args = parse_args(argv)
    mode, path = select_mode(args)

    if mode == "selftest":
        selftest()
        return 0

    arms = [load_arm(spec) for spec in ARMS]
    block = render_block(arms)
    assert_no_machine_paths(block, "generated block")
    rows = csv_rows(arms)
    require(len(rows) == sum(len(a["frames"]) for a in arms),
            "CSV row count does not equal frame count")
    for a in arms:
        require(sum(r["self_samples"] for r in rows
                    if r["arm"] == a["spec"]["arm"]) == a["total"],
                f"{a['spec']['arm']}: CSV self samples do not sum to total")
        require(sum(r["self_samples"] for r in rows
                    if r["arm"] == a["spec"]["arm"]
                    and r["group"] == "other_user")
                == a["counts"]["other_user"]["samples"],
                f"{a['spec']['arm']}: CSV other_user rows do not sum")

    if mode == "print":
        sys.stdout.write(block)
        return 0
    if mode == "check":
        splice_block(path, block, check_only=True)
        return 0
    write_csv(rows)
    print(f"wrote {CSV_REL} ({len(rows)} data rows)")
    splice_block(REPORT_PATH, block, check_only=False)
    print(f"checked and spliced {REPORT_REL}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as exc:
        print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
        sys.exit(1)
