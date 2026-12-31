#!/usr/bin/env python3
"""P693 probe contract tests, round 2 (stdlib only, no cargo/valgrind/strace).

Pins docs/perf/p669_churn/p693_probe.py (#693 round 2) by patching the
runner's `run` seam (OS-neutral):
- CLI `--sefer <bin> --diag-sefer <bin> --mi <bin> --out <dir>`
  (matches the p693-probe workflow step verbatim);
- callgrind ONLY for the clean arms sefer and mi (argv `p693 0`; expected
  one stdout header `p693,production,0,1,1024,0` for sefer and the existing
  `p693,mi,0,1,1024,0` for mi); a SEPARATE native strace run (argv
  `p693 0 native`) for sefer, mi AND diag-sefer (header
  `p693,diag-production,0,1,1024,1` — diag-production claims 1);
- annotation fixture is an INDEPENDENT multi-row callgrind_annotate
  --inclusive=yes artifact shaped like docs/perf/j1ch/cg_incl.x1664.txt
  (PROGRAM TOTALS first, padded percent columns, `[<binary>]` suffixes,
  descending Ir); one phase function appears on SEVERAL rows from
  different sources and the runner must aggregate them with `+=` —
  the CSV value is a source-attribution SUM, not a disjoint partition;
- native stdout: header + `faults,<phase>,<minor>,<major>` rows
  (vec,alloc,free,drop in order; repeated rows aggregated with `+=`) and,
  only for diag-sefer, one final `paths,<primordial_blocks>,
  <primordial_bank_hits>,<refills>,<large_keep_passes>,
  <large_slot_inspections>` row, all values
  reported including zeros; raw stdout preserved to native/stdout.raw;
  dedicated native/faults.csv (+ native/paths.csv for diag);
- structural validation only: malformed fault/path rows and the
  0 <= bank <= primordial <= 1024 bound are enforced; legitimate values
  are never rejected against a hypothesis;
- negatives: wrong header, missing/duplicated/out-of-order faults rows,
  negative values, paths on a clean arm, missing paths on diag,
  bank > primordial, primordial > 1024, no strace side effects, and
  NO fake success when the runner script file is absent;
- the OLD round-1 parser (per-function overwrite, `dict[name] = value`)
  is reproduced by an in-memory mutation of the runner source and shown
  to FAIL the multi-row fixture (no repo file is altered);
- wiring (already in place, asserted unchanged): the dispatch-gated
  p693-probe workflow job invokes the runner exactly once with the
  pinned round-2 CLI and docs-consistency runs THIS file exactly once
  via `python -B`.

Run: python -B tests/p693_probe_contract.py
"""

import pathlib
import contextlib
import csv
import io
import os
import re
import shutil
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER = os.path.join(ROOT, "docs", "perf", "p669_churn", "p693_probe.py")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "p669_churn.yml")
ACTION = os.path.join(ROOT, ".github", "actions", "ci-docs-consistency",
                      "action.yml")

HEADERS = {"sefer": "p693,production,0,1,1024,0\n",
           "mi": "p693,mi,0,1,1024,0\n",
           "diag-sefer": "p693,diag-production,0,1,1024,1\n"}
PHASES = ("p693_worker_vec", "p693_take_block",
          "p693_give_block", "p693_drop_vec")
FAULT_PHASES = ("vec", "alloc", "free", "drop")
PATH_FIELDS = ("primordial_blocks", "primordial_bank_hits",
               "refills", "large_keep_passes",
               "large_slot_inspections")
# Multi-row fixture: p693_take_block is split across two source rows
# (hot.rs + refill_impl.rs, cf. the real per-source rows in
# docs/perf/j1ch/cg_incl.x1664.txt). The true value is the += SUM.
IR_ROWS = {
    "p693_worker_vec": [(400000, "<tree>/examples/p669_churn.rs:"
                         "p693_worker_vec")],
    "p693_take_block": [(300000, "<tree>/src/alloc_core/small/alloc.rs:"
                         "p693_take_block"),
                        (70000, "<tree>/src/alloc_core/small/aux/refill.rs:"
                         "p693_take_block")],
    "p693_give_block": [(200000, "<tree>/src/registry/heap_core/free.rs:"
                         "p693_give_block")],
    "p693_drop_vec": [(100000, "<tree>/examples/p669_churn.rs:"
                       "p693_drop_vec")],
}
IR_SUM = {f: sum(v for v, _src in IR_ROWS[f]) for f in PHASES}
TOTAL = 1234567
CSV_HEADER = "role,tid,mmap,mprotect,mremap,madvise,munmap"

FAULT_ROWS = {"sefer": [("vec", 10, 1), ("alloc", 12, 2),
                        ("free", 3, 0), ("drop", 1, 0)],
              "mi": [("vec", 8, 2), ("alloc", 4, 1), ("free", 2, 0),
                     ("drop", 1, 0)],
              "diag-sefer": [("vec", 6, 0), ("alloc", 3, 0), ("free", 1, 0),
                             ("drop", 0, 0)]}
FAULT_SUM = {}
for _arm, _rows in FAULT_ROWS.items():
    agg = {}
    for phase, minor, major in _rows:
        m0, M0, _ = agg.get(phase, (0, 0, 0))
        agg[phase] = (m0 + minor, M0 + major, agg.get(phase, (0, 0, 0))[2] + 1)
    FAULT_SUM[_arm] = agg
PATHS_OK = [1024, 5, 3, 0, 2]


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def load_runner(source=None):
    """Load the runner from its file, or from an in-memory mutated
    source string (path preserved so tracebacks and regexes stay sane).
    No repo file is ever altered."""
    text = read(RUNNER) if source is None else source
    mod = types.ModuleType("p693_probe_under_test")
    mod.__file__ = RUNNER
    exec(compile(text, RUNNER, "exec"), mod.__dict__)
    return mod


def annotate_text():
    """Independent multi-row fixture in the REAL artifact shape of
    docs/perf/j1ch/cg_incl.x1664.txt: `PROGRAM TOTALS` line first, one
    padded `Ir (pct)` column, `file:function [binary]` rows sorted
    descending, binary suffixes in brackets. p693_take_block appears on
    two rows from different source files (the aggregation case)."""
    rows = []
    for phase in PHASES:
        for ir, src in IR_ROWS[phase]:
            rows.append((ir, src))
    rows.sort(key=lambda t: -t[0])
    total_line = ("%d (100.0%%)  PROGRAM TOTALS"
                  % TOTAL).rjust(len("%d" % TOTAL) + 22)
    out = [total_line]
    for ir, src in rows:
        pct = 100.0 * ir / TOTAL
        out.append("%9d (%5.2f%%)  %s [<tree>/release/examples/p669_churn]"
                   % (ir, pct, src))
    return "\n".join(out) + "\n"


def native_stdout(arm, faults=None, paths="ok"):
    """Build a native-mode workload stdout: header + faults rows
    (+ repeated alloc rows) and, for diag-sefer, a final paths row.
    paths: "ok" -> PATHS_OK; "zeros" -> all zeros (must be reported,
    never rejected); None -> omit the row; otherwise a raw line."""
    faults = FAULT_ROWS[arm] if faults is None else faults
    lines = [HEADERS[arm].strip()]
    lines += ["faults,%s,%d,%d" % r for r in faults]
    if arm == "diag-sefer" and paths is not None:
        if paths == "ok":
            lines.append("paths,%d,%d,%d,%d,%d" % tuple(PATHS_OK))
        elif paths == "zeros":
            lines.append("paths,0,0,0,0,0")
        else:
            lines.append(paths)
    return "\n".join(lines) + "\n"


class FakeRun:
    """Replaces the runner's `run` seam; records every argv."""

    def __init__(self, out_dir, good=True, header=None, faults=None,
                 paths="ok", phases=None, annotate_rows=None, strace=True):
        self.calls, self.out_dir = [], out_dir
        self.good, self.header = good, header
        self.faults, self.paths = faults, paths
        self.phases, self.strace = phases, strace
        self.annotate_rows = annotate_rows

    def _arg(self, cmd, flag):
        for i, a in enumerate(cmd):
            if a == flag and i + 1 < len(cmd):
                return cmd[i + 1]
            if a.startswith(flag + "="):
                return a[len(flag) + 1:]
        raise AssertionError("fixture: flag %s missing in %r" % (flag, cmd))

    def __call__(self, cmd, check=True, **_kw):
        self.calls.append(list(cmd))
        exe = os.path.basename(cmd[0])
        if "callgrind_annotate" in exe:
            target = cmd[-1]
            text = (annotate_text() if "-01" not in os.path.basename(target)
                    else "      0 ( 0.00%)  PROGRAM TOTALS\n")
            return types.SimpleNamespace(returncode=0, stderr="", stdout=text)
        arm = None
        for a in cmd:
            base = os.path.basename(str(a))
            if base in ("sefer", "mi", "diag-sefer"):
                arm = base
                break
        if arm is None:
            raise AssertionError("fixture: no known binary in %r" % (cmd,))
        if "valgrind" in exe:
            d = os.path.dirname(self._arg(cmd, "--callgrind-out-file"))
            with open(os.path.join(d, "callgrind.out.9001"), "w") as fh:
                fh.write("thread: 1\nsummary: {:,d}\n".format(TOTAL))
            with open(os.path.join(d, "callgrind.out.9001-01"), "w") as fh:
                fh.write("thread: 2\nsummary: {:,d}\n".format(TOTAL))
            header = self.header.get(arm, HEADERS[arm]) \
                if self.header else HEADERS[arm]
            return types.SimpleNamespace(returncode=0, stderr="", stdout=header)
        if "strace" in exe:
            if self.strace:
                prefix = cmd[cmd.index("-o") + 1]
                with open("%s.1001" % prefix, "w") as fh:
                    fh.write("exit_group(0) = ?\n")
                with open("%s.1002" % prefix, "w") as fh:
                    fh.write("exit(0) = ?\n")
            return types.SimpleNamespace(
                returncode=0, stderr="",
                stdout=native_stdout(arm, self.faults, self.paths)
                if self.good else native_stdout(arm).replace(
                    "faults,alloc", "faults,ALLOCF", 1))
        raise AssertionError("fixture: unexpected program: " + repr(cmd))


def run_main(fake, argv, source=None):
    mod = load_runner(source)
    mod.run = fake
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            mod.main(argv=argv)
    except BaseException as exc:
        return exc, out.getvalue()
    return None, out.getvalue()


def make_argv(tmp):
    bindir = os.path.join(tmp, "bin")
    os.makedirs(bindir, exist_ok=True)
    for name in ("sefer", "mi", "diag-sefer"):
        with open(os.path.join(bindir, name), "w") as fh:
            fh.write("stub\n")
    return ["--sefer", os.path.join(bindir, "sefer"),
            "--diag-sefer", os.path.join(bindir, "diag-sefer"),
            "--mi", os.path.join(bindir, "mi"),
            "--out", os.path.join(tmp, "p693-out")]


class TestGoodRun(unittest.TestCase):
    def setUp(self):
        # "-01" also marks a second-thread profile: only file names may count.
        self.tmp = tempfile.mkdtemp(prefix="p693-contract-01-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.fake = FakeRun(self.tmp)
        self.raised, self.stdout = run_main(self.fake, make_argv(self.tmp))

    def calls_for(self, tool, arm):
        marker = str(os.path.join(self.tmp, "bin", arm))
        return [c for c in self.fake.calls
                if tool in os.path.basename(c[0])
                and any(str(a).replace("\\", "/").endswith(
                    "/bin/" + arm) for a in c)]

    def test_main_succeeds_with_exact_invocation_counts(self):
        self.assertIsNone(self.raised, repr(self.raised))
        # 2 valgrind (sefer, mi) + 3 strace (sefer, mi, diag-sefer)
        # + 4 callgrind_annotate (2 profiles per callgrind run).
        self.assertEqual(len(self.fake.calls), 9, self.fake.calls)
        for arm in ("sefer", "mi", "diag-sefer"):
            self.assertEqual(len(self.calls_for("strace", arm)), 1, arm)
        for arm in ("sefer", "mi"):
            self.assertEqual(len(self.calls_for("valgrind", arm)), 1, arm)
        self.assertEqual(self.calls_for("valgrind", "diag-sefer"), [],
                         "diag-sefer must never run under callgrind")
        ann = [c for c in self.fake.calls
               if "callgrind_annotate" in os.path.basename(c[0])]
        self.assertEqual(len(ann), 4, ann)

    def test_tool_argvs(self):
        for arm in ("sefer", "mi"):
            vg = self.calls_for("valgrind", arm)[0]
            self.assertIn("--tool=callgrind", vg)
            self.assertIn("--separate-threads=yes", vg)
            self.assertTrue(any(a.startswith("--callgrind-out-file=")
                                for a in vg))
            self.assertEqual(vg[-2:], ["p693", "0"], vg)
            self.assertNotIn("native", vg)
            st = self.calls_for("strace", arm)[0]
            self.assertEqual(cmd_native_tail(st), ["p693", "0", "native"])
            self.assertIn("-ff", st)
            self.assertIn("-o", st)
        st = self.calls_for("strace", "diag-sefer")[0]
        self.assertEqual(cmd_native_tail(st), ["p693", "0", "native"])
        for cmd in [c for c in self.fake.calls
                    if "callgrind_annotate" in os.path.basename(c[0])]:
            for flag in ("--threshold=100", "--inclusive=yes", "--auto=no"):
                self.assertIn(flag, cmd)

    def test_ir_csv_is_source_attribution_sum_not_disjoint(self):
        for arm in ("sefer", "mi"):
            path = os.path.join(self.tmp, "p693-out", arm, "ir.csv")
            with open(path, newline="", encoding="utf-8") as fh:
                rows = list(csv.reader(fh))
            self.assertEqual(rows[0], ["function", "ir", "source_rows"])
            body = {r[0]: (int(r[1]), int(r[2])) for r in rows[1:-1]}
            self.assertEqual(rows[-1][0], "total")
            for phase in PHASES:
                ir, nrows = body[phase]
                self.assertEqual(ir, IR_SUM[phase], (arm, phase))
                # p693_take_block is split across 2 fixture rows: the
                # reported value is the += SUM of both source rows
                # (attribution), NOT one disjoint row's value.
                self.assertEqual(nrows, len(IR_ROWS[phase]), (arm, phase))
            self.assertEqual(int(rows[-1][1]), TOTAL)

    def test_faults_csv_one_row_per_phase(self):
        # The workload binary emits exactly ONE faults row per phase; the
        # runner rejects duplicates (fault aggregation is the CALLGRIND
        # Ir contract, not the native contract), so source_rows is 1.
        for arm in ("sefer", "mi", "diag-sefer"):
            path = os.path.join(self.tmp, "p693-out", arm, "native",
                                "faults.csv")
            with open(path, newline="", encoding="utf-8") as fh:
                rows = list(csv.reader(fh))
            self.assertEqual(rows[0],
                             ["phase", "minor", "major", "source_rows"], arm)
            body = {r[0]: tuple(int(x) for x in r[1:]) for r in rows[1:]}
            self.assertEqual(list(body), list(FAULT_PHASES), arm)
            for phase in FAULT_PHASES:
                minor, major, src_rows = FAULT_SUM[arm][phase]
                self.assertEqual(body[phase], (minor, major, 1), (arm, phase))

    def test_paths_csv_diag_only_all_values_including_zeros(self):
        for arm in ("sefer", "mi"):
            self.assertFalse(os.path.exists(os.path.join(
                self.tmp, "p693-out", arm, "native", "paths.csv")),
                "clean arm must not produce paths.csv")
        path = os.path.join(self.tmp, "p693-out", "diag-sefer", "native",
                            "paths.csv")
        with open(path, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows, [["counter", "value"]]
                         + [[f, str(v)] for f, v
                            in zip(PATH_FIELDS, PATHS_OK)])

    def test_raw_stdout_preserved_verbatim(self):
        for arm in ("sefer", "mi", "diag-sefer"):
            raw = read(os.path.join(self.tmp, "p693-out", arm, "native",
                                    "stdout.raw"))
            self.assertEqual(raw, native_stdout(arm), arm)
            self.assertTrue(os.path.exists(os.path.join(
                self.tmp, "p693-out", arm, "native", "strace.1001")))
            self.assertTrue(os.path.exists(os.path.join(
                self.tmp, "p693-out", arm, "native", "strace.1002")))

    def test_probe_stdout_appends_four_faults_rows_in_order(self):
        # main() runs sefer, mi, diag-sefer in order; each native arm
        # appends its four faults rows in phase order; diag adds paths.
        rows = [ln for ln in self.stdout.splitlines()
                if ln.startswith("faults,")]
        self.assertEqual(len(rows), 3 * len(FAULT_PHASES))
        for i, arm in enumerate(("sefer", "mi", "diag-sefer")):
            chunk = rows[i * len(FAULT_PHASES):(i + 1) * len(FAULT_PHASES)]
            self.assertEqual([ln.split(",")[1] for ln in chunk],
                             list(FAULT_PHASES), arm)
            for ln in chunk:
                phase = ln.split(",")[1]
                self.assertEqual(
                    ln, "faults,%s,%d,%d" % (phase,
                                             *FAULT_SUM[arm][phase][:2]),
                    ln)
        diag = [ln for ln in self.stdout.splitlines()
                if ln.startswith("paths,")]
        self.assertEqual(diag, ["paths,%d,%d,%d,%d,%d" % tuple(PATHS_OK)])


def cmd_native_tail(cmd):
    idx = len(cmd) - cmd[::-1].index("native") - 1
    return cmd[idx - 2:idx + 1]


class TestAllZeroPathsAccepted(unittest.TestCase):
    """Legitimate results (e.g. all-zero path counters) are never
    rejected against a hypothesis."""

    def test_all_zero_paths_reported(self):
        tmp = tempfile.mkdtemp(prefix="p693-contract-")
        self.addCleanup(shutil.rmtree, tmp, True)
        fake = FakeRun(tmp, paths="zeros")
        raised, stdout = run_main(fake, make_argv(tmp))
        self.assertIsNone(raised, repr(raised))
        with open(os.path.join(tmp, "p693-out", "diag-sefer", "native",
                               "paths.csv")) as fh:
            rows = list(csv.reader(fh))
            self.assertEqual(rows[0], ["counter", "value"])
            self.assertEqual([(r[0], int(r[1])) for r in rows[1:]],
                             list(zip(PATH_FIELDS, (0, 0, 0, 0, 0))))
        self.assertIn("paths,0,0,0,0,0", stdout)


class TestNegativeFixtures(unittest.TestCase):
    def expect_failure(self, **kw):
        tmp = tempfile.mkdtemp(prefix="p693-contract-")
        self.addCleanup(shutil.rmtree, tmp, True)
        raised, _ = run_main(FakeRun(tempfile.gettempdir(), **kw),
                             make_argv(tmp))
        self.assertIsNotNone(raised, "malformed fixture accepted: %r" % kw)

    def test_wrong_stdout_header_rejected(self):
        self.expect_failure(header={"sefer": "p693,diag-production,0,1,1024,1\n"})

    def test_missing_fault_phase_rejected(self):
        faults = FAULT_ROWS["sefer"][:]
        self.expect_failure(faults=[r for r in faults if r[0] != "drop"])

    def test_duplicate_fault_row_rejected(self):
        # A repeated faults phase is a broken workload binary: rejected,
        # never aggregated (aggregation is the callgrind Ir contract).

        self.expect_failure(
            faults=FAULT_ROWS["diag-sefer"] + [("free", 1, 0)])

    def test_negative_fault_value_rejected(self):
        self.expect_failure(faults=FAULT_ROWS["sefer"][:1]
                            + [("alloc", -5, 0), ("free", 0, 0),
                               ("drop", 0, 0)])

    def test_paths_on_clean_arm_rejected(self):
        # Emulate a clean binary that (wrongly) emits a paths row by
        # pointing the diag-only parser at a clean arm: reuse the runner's
        # parse_native_stdout directly.
        mod = load_runner()
        text = native_stdout("sefer") + "paths,1,0,0,0,0\n"
        with self.assertRaises(SystemExit):
            mod.parse_native_stdout(text, "sefer")

    def test_missing_paths_on_diag_rejected(self):
        self.expect_failure(paths=None)

    def test_bank_exceeds_primordial_rejected(self):
        self.expect_failure(paths="paths,1024,1025,0,0,0")

    def test_primordial_over_1024_rejected(self):
        self.expect_failure(paths="paths,1025,0,0,0,0")

    def test_worker_syscalls_count_without_a_clone_line(self):
        mod = load_runner()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = pathlib.Path(tmp.name) / "traces"
        d.mkdir()
        (d / "strace.1001").write_text(
            "mmap(NULL) = 0\nclone3({}) = 1002\nmmap(NULL) = 0\n"
            "exit_group(0) = ?\n")
        (d / "strace.1002").write_text(
            "mmap(NULL) = 0\nmadvise(0) = 0\nexit(0) = ?\n")
        mod.summarize(sorted(d.iterdir()), d)
        rows = (d / "threads.csv").read_text().splitlines()
        by_role = {r.split(",")[0]: r.split(",")[2:] for r in rows[1:]}
        self.assertEqual(by_role["worker"], ["1", "0", "0", "1", "0"])
        self.assertEqual(by_role["main"], ["1", "0", "0", "0", "0"])

    def test_missing_strace_side_effects_rejected(self):
        self.expect_failure(strace=False)


class TestOldParserFailsMultiRowFixture(unittest.TestCase):
    """Demonstrate the OLD round-1 parser (last-row-wins per function)
    fails the multi-row fixture, via an in-memory mutation of the runner
    source — no repo file is altered, no temporary fixture file written."""

    OLD_SNIPPET = ("                present[fm.group(2)][0] += "
                   "int(fm.group(1).replace(\",\", \"\"))\n"
                   "                present[fm.group(2)][1] += 1\n")
    # The round-1 parser ASSIGNED the last matching row (no
    # accumulation): model that exactly, so the mutant reproduces the
    # old behavior instead of zeroing every phase.
    MUTANT_SNIPPET = ("                present[fm.group(2)][0] = "
                      "int(fm.group(1).replace(\",\", \"\"))\n"
                      "                present[fm.group(2)][1] = 1\n")

    def test_overwrite_parser_loses_the_sum(self):
        text = read(RUNNER)
        self.assertIn(self.OLD_SNIPPET, text)
        old_text = text.replace(self.OLD_SNIPPET, self.MUTANT_SNIPPET)
        tmp = tempfile.mkdtemp(prefix="p693-oldparser-")
        self.addCleanup(shutil.rmtree, tmp, True)
        prof = pathlib.Path(tmp, "callgrind.out.1")
        prof.write_text("thread: 1\nsummary: {:,d}\n".format(TOTAL))

        # Old parser: last matching row wins (overwrite, no accumulation).
        old = load_runner(old_text)
        old.run = FakeRun(tmp)
        present_old, _w, _t = old.annotate([prof], pathlib.Path(tmp))
        self.assertEqual(present_old["p693_take_block"][0], 70000,
                         "old last-row-wins parser drops the first row")
        self.assertNotEqual(present_old["p693_take_block"][0],
                            IR_SUM["p693_take_block"],
                            "old parser would mis-aggregate the fixture")

        # Real parser: += over all matching rows -> correct sum, 2 rows.
        new = load_runner()
        new.run = FakeRun(tmp)
        present_new, _w, _t = new.annotate([prof], pathlib.Path(tmp))
        self.assertEqual(present_new["p693_take_block"][0],
                         IR_SUM["p693_take_block"])
        self.assertEqual(present_new["p693_take_block"][1], 2)


class TestRunnerSource(unittest.TestCase):
    """Static pins the fixture fake cannot observe; includes the
    no-fake-success guarantee when the runner script file is absent."""

    def test_runner_file_must_exist(self):
        self.assertTrue(os.path.isfile(RUNNER),
                        "runner script absent: tests must not fake success")

    def test_exact_stdout_header_literals(self):
        text = read(RUNNER)
        for literal in ("p693,production,0,1,1024,0",
                        "p693,mi,0,1,1024,0",
                        "p693,diag-production,0,1,1024,1"):
            self.assertIn(literal, text)

    def test_native_argv_and_row_formats(self):
        text = read(RUNNER)
        self.assertIn('WORKLOAD_ARGS = ["p693", "0"]', text)
        self.assertIn('+ ["native"]', text)
        self.assertIn("faults,", text)
        self.assertIn("paths,", text)
        for field in PATH_FIELDS:
            self.assertIn(field, text)
        for phase in FAULT_PHASES:
            self.assertIn(phase, text)

    def test_no_wall_timings_and_no_hypothesis_thresholds(self):
        text = read(RUNNER)
        self.assertIsNone(re.search(r"perf_counter|monotonic|time\.time"
                                    r"|process_time", text),
                          "the probe skips wall timings entirely")
        self.assertIsNone(re.search(r">\s*\d{4,}|<\s*\d{4,}", text),
                          "no hardcoded expectation thresholds: "
                          "legitimate results are never rejected")

    def test_aggregation_is_sum_not_partition(self):
        text = read(RUNNER)
        self.assertIn("+=", text)
        self.assertIn("source_rows", text)


class TestCIWiring(unittest.TestCase):
    """Existing wiring, asserted once; do not alter."""

    def test_workflow_p693_probe_calls_runner_exactly_once_round2_cli(self):
        m = re.search(r"^  p693-probe:\n((?:    .*\n|\n)+)", read(WORKFLOW),
                      re.M)
        self.assertIsNotNone(m, "p693-probe job missing")
        body = m.group(1)
        self.assertIn("${{ inputs.p693 }}", body)
        self.assertEqual(len(re.findall(r"p693_probe\.py", body)), 1)
        self.assertIn("--sefer bin/sefer --diag-sefer bin/diag-sefer \\\n"
                      "            --mi bin/mi --out p693-out", body)
        self.assertIn("--cfg rp2_mimalloc", body)
        self.assertIn("ubuntu-latest", body)
        self.assertIn("valgrind", body)
        self.assertIn("strace", body)

    def test_docs_consistency_runs_this_contract_exactly_once(self):
        action = read(ACTION)
        hits = re.findall(r"python -B tests/p693_probe_contract\.py",
                          action)
        self.assertEqual(len(hits), 1, hits)
        self.assertRegex(action, r"- run: python -B tests/"
                         r"p693_probe_contract\.py\n\s+shell: bash\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
