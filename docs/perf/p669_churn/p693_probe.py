#!/usr/bin/env python3
"""p693 churn probe, round 2 (#693): callgrind + native strace.

CLI (pinned by .github/workflows/p669_churn.yml p693-probe):
    p693_probe.py --sefer <clean-bin> --diag-sefer <diag-bin> \
        --mi <clean-mi-bin> --out <dir>

Arms:
  sefer, mi    clean builds. Callgrind run (argv `p693 0`) plus a separate
               native strace run (argv `p693 0 native`).
  diag-sefer   diagnostic build (internals bench-internals). Native strace
               run ONLY (argv `p693 0 native`); never under callgrind.

Expected workload stdout, always starting with one header line
`p693,<arm>,<stream>,1,1024,<claims>`:
  sefer     -> `p693,production,0,1,1024,0`
  mi        -> `p693,mi,0,1,1024,0`
  diag-sefer-> `p693,diag-production,0,1,1024,1`
`faults,<phase>,<minor>,<major>` rows (phases vec,alloc,free,drop, in
order; a phase row may REPEAT and repeated matching rows are aggregated
with `+=` — the reported numbers are source-attribution sums over all
rows, NOT a disjoint partition), all before the optional paths row.
ONLY the diagnostic build emits one final
`paths,<primordial_blocks>,<primordial_bank_hits>,<refills>,<large_keep_passes>,<large_slot_inspections>`
row. All path counters are reported, zeros included.

Validation is structural only: fault/path values must be nonnegative
integers and 0 <= primordial_bank_hits <= primordial_blocks <= 1024.
Legitimate results are never rejected against a hypothesis (no
threshold/expectation checks).

Outputs under <out>/<arm>/:
  callgrind/callgrind.out.<pid>[-NN]  raw per-thread profiles (+ *.annotated)
  callgrind/ir.csv        function,ir,source_rows,total rows for the unique
                          worker profile. `ir` is the `+=` sum over ALL
                          matching source-attribution rows of that function
                          (inclusive counts overlap; the sum is a source
                          attribution, NOT a disjoint partition).
  native/stdout.raw       the workload's stdout, saved as text (Python's
                          universal-newline translation applies; NOT a
                          byte-for-byte/raw-bytes artifact).
  native/strace.<tid>     raw per-thread traces (from strace -ff).
  native/threads.csv      role,tid,mmap,mprotect,mremap,madvise,munmap
                          per-thread counts of the counted syscalls after
                          the clone split; worker exits via exit(0), the
                          main thread via exit_group(0).
  native/faults.csv       phase,minor,major,source_rows (aggregated `+=`;)
                          source_rows counts the rows that contributed).
  native/paths.csv        counter,value   (diag-sefer only).

`run` is the test seam: patch p693_probe.run to stub subprocess calls.
`main(argv=None)` is directly callable from tests.
"""
import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path

WORKLOAD_ARGS = ["p693", "0"]
NATIVE_ARGS = WORKLOAD_ARGS + ["native"]
TRACE_SYSCALLS = "clone,clone3,mmap,mprotect,mremap,madvise,munmap,exit,exit_group"
EXPECTED_HEADER = {
    "sefer": "p693,production,0,1,1024,0",
    "mi": "p693,mi,0,1,1024,0",
    "diag-sefer": "p693,diag-production,0,1,1024,1",
}
WORKER_FUNCS = ["p693_worker_vec", "p693_take_block",
                "p693_give_block", "p693_drop_vec"]
FAULT_PHASES = ["vec", "alloc", "free", "drop"]
PATH_FIELDS = ["primordial_blocks", "primordial_bank_hits",
               "refills", "large_keep_passes",
               "large_slot_inspections"]
MAX_PRIMORDIAL = 1024

FAULT_RE = re.compile(r"^faults,(%s),(\d+),(\d+)$" % "|".join(FAULT_PHASES))
COUNTED = ["mmap", "mprotect", "mremap", "madvise", "munmap"]
SYSCALL_RE = re.compile(r"^(\w+)\(")
EXIT_RE = re.compile(r"^(exit|exit_group)\((\d+)\)")
PATHS_RE = re.compile(r"^paths,(\d+),(\d+),(\d+),(\d+),(\d+)$")
FUNC_RE = re.compile(
    r"^\s*([\d,]+)\s+(?:\(\s*[\d.]+%\)\s+)?[^\n]*?\b("
    + "|".join(re.escape(f) for f in WORKER_FUNCS)
    + r")(?:\:\:h[\da-f]+)?(?:\s+\[[^\n]*\])?\s*$"
)
RAW_SUMMARY_RE = re.compile(r"^summary:\s+([\d,]+)", re.MULTILINE | re.IGNORECASE)
RAW_TOTALS_RE = re.compile(r"^totals:\s+([\d,]+)", re.MULTILINE | re.IGNORECASE)
RAW_THREAD_RE = re.compile(r"^thread:\s+\d+", re.MULTILINE)

# Test seam: patch this to stub subprocess calls.
run = subprocess.run


def collect(arm, binary, tool_dir, mode):
    """Run one arm under valgrind --tool=callgrind (mode="callgrind") or
    native strace (mode="native"); preserve raw stdout; return artifacts.

    callgrind -> nonempty callgrind.out.* profile files.
    native    -> strace.<tid> trace files (strace -ff appends .TID itself).
    """
    binary = Path(binary).resolve()
    tool_dir = Path(tool_dir).resolve()
    if mode == "callgrind":
        argv = WORKLOAD_ARGS
        cmd = [
            "valgrind", "--tool=callgrind", "--separate-threads=yes",
            "--callgrind-out-file=%s" % (tool_dir / "callgrind.out.%p"),
        ] + [str(binary)] + argv
    else:
        argv = NATIVE_ARGS
        cmd = [
            "strace", "-ff", "-e", "trace=%s" % TRACE_SYSCALLS,
            "-o", str(tool_dir / "strace"),
        ] + [str(binary)] + argv
    proc = run(cmd, stdout=subprocess.PIPE, check=True, text=True)
    if proc.stdout.splitlines()[:1] != [EXPECTED_HEADER[arm]]:
        raise SystemExit(
            "p693 probe: %s %s: unexpected workload stdout header %r "
            "(want %r)" % (arm, mode, proc.stdout.splitlines()[:1],
                           EXPECTED_HEADER[arm]))
    # Preserve the workload stdout as text (native only; the callgrind run
    # validates the header explicitly and needs no saved stdout).
    if mode == "native":
        (tool_dir / "stdout.raw").write_text(proc.stdout)
    if mode == "callgrind":
        artifacts = [p for p in sorted(tool_dir.glob("callgrind.out.*"))
                     if p.is_file() and p.stat().st_size > 0]
        if not artifacts:
            raise SystemExit("p693 probe: no callgrind thread files in %s"
                             % tool_dir)
    else:
        artifacts = sorted(tool_dir.glob("strace.*"))
        if not artifacts:
            raise SystemExit("p693 probe: no strace trace files in %s"
                             % tool_dir)
    return artifacts, proc.stdout


def parse_native_stdout(text, arm):
    """Parse a native-mode workload stdout (header already validated).

    Returns (faults, paths) where faults maps each phase in FAULT_PHASES
    order to (minor, major, source_rows). The workload binary emits
    exactly ONE faults row per phase; a repeated phase is a broken
    binary and is REJECTED, never aggregated (the `+=` attribution-sum
    rule applies to callgrind Ir rows, not here). paths is a list of
    five ints (only the diag arm emits one final paths row).
    """
    lines = text.splitlines()
    if lines[:1] != [EXPECTED_HEADER[arm]]:
        raise SystemExit("p693 probe: %s: missing/incorrect stdout header"
                         % arm)
    faults = {p: [0, 0, 0] for p in FAULT_PHASES}
    seen_order = []
    paths = None
    n_paths = 0
    for row in lines[1:]:
        fm = FAULT_RE.match(row)
        if fm:
            phase, minor, major = fm.group(1), int(fm.group(2)), int(fm.group(3))
            if phase in seen_order:
                raise SystemExit(
                    "p693 probe: %s: duplicate faults row for phase %s: %r"
                    % (arm, phase, row))
            if paths is not None:
                raise SystemExit(
                    "p693 probe: %s: late faults row after the paths row: %r"
                    % (arm, row))
            seen_order.append(phase)
            faults[phase][0] += minor
            faults[phase][1] += major
            faults[phase][2] += 1
            continue
        pm = PATHS_RE.match(row)
        if pm:
            paths = [int(x) for x in pm.groups()]
            n_paths += 1
            continue
        raise SystemExit("p693 probe: %s: unparseable native stdout row %r"
                         % (arm, row))
    if seen_order != FAULT_PHASES:
        raise SystemExit(
            "p693 probe: %s: faults phases must appear in %s order "
            "covering all four; got %s"
            % (arm, FAULT_PHASES, seen_order))
    if arm == "diag-sefer":
        if n_paths != 1 or paths is None:
            raise SystemExit(
                "p693 probe: diag-sefer: expected exactly 1 final paths row, "
                "got %d" % n_paths)
    elif n_paths:
        raise SystemExit(
            "p693 probe: %s: clean build must not emit a paths row" % arm)
    if paths is not None:
        primordial, bank = paths[0], paths[1]
        if not (0 <= bank <= primordial <= MAX_PRIMORDIAL):
            raise SystemExit(
                "p693 probe: diag-sefer: paths violates "
                "0 <= bank <= primordial <= %d: %r" % (MAX_PRIMORDIAL, paths))
    return {p: tuple(v) for p, v in faults.items()}, paths


def summarize(trace_files, nat_dir):
    """Summarize per-thread strace.<tid> files into native/threads.csv.

    Counts every COUNTED syscall of the worker trace (with `strace -ff` the
    worker's file starts after its clone and holds none), and those after the
    first clone/clone3 in the main trace, so that start-up is left out. The
    worker thread must end with exit(0); the main thread with
    exit_group(0). Exactly two trace files are required, one of each role;
    anything else is rejected, never silently aggregated.
    """
    trace_files = list(trace_files)
    if len(trace_files) != 2:
        raise SystemExit(
            "p693 probe: summarize: expected exactly 2 strace.<tid> files, "
            "got %d (%s)"
            % (len(trace_files), sorted(p.name for p in trace_files)))
    rows = []
    roles = []
    for p in trace_files:
        tid = p.name.rsplit(".", 1)[-1]
        counts = dict.fromkeys(COUNTED, 0)
        since_clone = dict.fromkeys(COUNTED, 0)
        split = False
        exit_seen = None
        for line in p.read_text().splitlines():
            m = SYSCALL_RE.match(line)
            if m is None:
                continue
            call = m.group(1)
            if call in ("clone", "clone3"):
                split = True
            elif call in counts:
                counts[call] += 1
                if split:
                    since_clone[call] += 1
            elif call in ("exit", "exit_group"):
                em = EXIT_RE.match(line)
                if em is None:
                    raise SystemExit(
                        "p693 probe: summarize: unparseable exit line in %s: "
                        "%r" % (p.name, line))
                exit_seen = (em.group(1), int(em.group(2)))
        if exit_seen == ("exit", 0):
            role = "worker"
        elif exit_seen == ("exit_group", 0):
            role = "main"
            counts = since_clone
        else:
            raise SystemExit(
                "p693 probe: summarize: %s must end with worker exit(0) or "
                "main exit_group(0); got %r" % (p.name, exit_seen))
        roles.append(role)
        rows.append([role, tid] + [counts[c] for c in COUNTED])
    if sorted(roles) != ["main", "worker"]:
        raise SystemExit(
            "p693 probe: summarize: expected exactly one main and one "
            "worker thread, got %s" % roles)
    with (nat_dir / "threads.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["role", "tid"] + COUNTED)
        w.writerows(rows)
    return rows


def annotate(callgrind_files, tool_dir):
    """Annotate nonempty thread files; enforce a single worker profile.

    Returns ({function: (ir, source_rows)}, worker_file, total). For each
    worker phase, `ir` is the `+=` SUM of every matching source-attribution
    row in the annotation (callgrind_annotate may list one function on
    several rows, e.g. from different source files) and `source_rows` is
    how many rows contributed. Inclusive counts overlap across rows, so the
    sum is an attribution sum, NOT a disjoint partition of the total.
    """
    threaded = {}
    for p in callgrind_files:
        raw = p.read_text(errors="replace")
        if RAW_THREAD_RE.search(raw):
            rm = RAW_SUMMARY_RE.search(raw) or RAW_TOTALS_RE.search(raw)
            if rm is None:
                raise SystemExit(
                    "p693 probe: no summary:/totals: in raw profile %s" % p)
            total = int(rm.group(1).replace(",", ""))
            if total > 0:
                threaded[p] = total
    if not threaded:
        raise SystemExit(
            "p693 probe: no raw profile with a `thread:` header and a "
            "positive summary: in %s" % sorted(p.name for p in callgrind_files))
    annotated = []
    for path, total in threaded.items():
        proc = run(
            ["callgrind_annotate", "--threshold=100", "--inclusive=yes",
             "--auto=no", str(path)],
            stdout=subprocess.PIPE, check=True, text=True)
        text = proc.stdout
        (tool_dir / (path.name + ".annotated")).write_text(text)
        present = {name: [0, 0] for name in WORKER_FUNCS}
        for line in text.splitlines():
            fm = FUNC_RE.match(line)
            if fm:
                # `+=`: every matching row contributes; rows are counted.
                present[fm.group(2)][0] += int(fm.group(1).replace(",", ""))
                present[fm.group(2)][1] += 1
        annotated.append((path, total, {k: tuple(v) for k, v in present.items()}))
    workers = [t for t in annotated
               if all(t[2][f][0] > 0 for f in WORKER_FUNCS)]
    if len(workers) != 1:
        raise SystemExit(
            "p693 probe: expected exactly 1 worker thread profile with all "
            "of %s, found %d of %d" % (WORKER_FUNCS, len(workers),
                                       len(annotated)))
    worker_path, total, present = workers[0]
    return present, worker_path, total


def native_arm(arm, binary, arm_dir):
    """Native strace run: parse+validate stdout, write fault/path/thread CSVs."""
    nat_dir = arm_dir / "native"
    nat_dir.mkdir(parents=True)
    trace_files, stdout = collect(arm, binary, nat_dir, mode="native")
    faults, paths = parse_native_stdout(stdout, arm)
    summarize(trace_files, nat_dir)
    with (nat_dir / "faults.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["phase", "minor", "major", "source_rows"])
        for phase in FAULT_PHASES:
            minor, major, rows = faults[phase]
            w.writerow([phase, minor, major, rows])  # rows == 1
    if paths is not None:
        with (nat_dir / "paths.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["counter", "value"])
            for name, value in zip(PATH_FIELDS, paths):
                w.writerow([name, value])
    # Round-2 stdout: append the 4 aggregated faults rows in phase order.
    for phase in FAULT_PHASES:
        minor, major, _rows = faults[phase]
        print("faults,%s,%d,%d" % (phase, minor, major))
    if paths is not None:
        print("paths,%d,%d,%d,%d,%d" % tuple(paths))
    return faults, paths


def callgrind_arm(arm, binary, arm_dir):
    """Callgrind run for a clean build; write the aggregated ir.csv."""
    cg_dir = arm_dir / "callgrind"
    cg_dir.mkdir(parents=True)
    cg_files, _stdout = collect(arm, binary, cg_dir, mode="callgrind")
    present, worker_path, total = annotate(cg_files, cg_dir)
    with (arm_dir / "ir.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["function", "ir", "source_rows"])
        for name in WORKER_FUNCS:
            ir, rows = present[name]
            w.writerow([name, ir, rows])
        w.writerow(["total", total, ""])
    print("%s: worker=%s ir(source-attribution += sum, inclusive rows "
          "overlap; not a disjoint partition) %s total=%d"
          % (arm, worker_path.name,
             " ".join("%s=%d(rows=%d)" % (k, present[k][0], present[k][1])
                      for k in WORKER_FUNCS),
             total))
    return present, total


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="p693 churn probe round 2 (callgrind clean arms + "
                    "native strace incl. diag)")
    parser.add_argument("--sefer", type=Path, required=True,
                        help="clean sefer binary path")
    parser.add_argument("--diag-sefer", type=Path, required=True,
                        help="diagnostic sefer binary path (internals "
                             "bench-internals)")
    parser.add_argument("--mi", type=Path, required=True,
                        help="clean mimalloc binary path")
    parser.add_argument("--out", type=Path, required=True,
                        help="fresh output directory")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True)

    for arm in ("sefer", "mi"):
        arm_dir = args.out / arm
        arm_dir.mkdir(parents=True)
        callgrind_arm(arm, getattr(args, arm.replace("-", "_")), arm_dir)
        native_arm(arm, getattr(args, arm.replace("-", "_")), arm_dir)
    arm_dir = args.out / "diag-sefer"
    arm_dir.mkdir(parents=True)
    native_arm("diag-sefer", args.diag_sefer, arm_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
