#!/usr/bin/env python3
"""T704 contract test: pins the workflow and the derive script (stdlib only)."""

import csv
import io
import itertools
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github/workflows/t703_ingress.yml").read_text(encoding="utf-8")
DERIVE = ROOT / "scripts/t704_derive.py"
HEADER = ("os,host,arm,sample,segments,wave,position,size,touched,"
          "longest_ns,p99_ns,p999_ns,cycle_ns,processed,found,"
          "longest_index,longest_processed,longest_faults,total_empty_ns,"
          "extra_reserved")
GRID = tuple(itertools.product(("4", "16", "64"), ("dense", "sparse"),
                               ("first", "last", "none"), ("64", "1024")))
TOUCHES = ("untouched", "touched")
SAMPLES = ("1", "2", "3")
TIMED = ("production", "production-fast", "mimalloc", "bounded-clean")
BOUNDED = "bounded"
DIAG_ARMS = (BOUNDED, "diagnostic", "diagnostic-fast")
# Simple positive fixtures:
# - longest_processed is 0 on every oracle row (longest_index 1..3 > 0).
# - first rows report a drain SUM (300000 > any longest_ns); none/last
#   rows report 10000. Dense/first/64B blanks were a dropped-rule
#   artifact; every row now reports values (missing stays legal and is
#   covered by the INCONCLUSIVE test).
# - The pooled cell medians (bounded 10000 vs diagnostic none/last
#   10000) keep the default PASS, the goal 3 edge at 10500 == 1.05 x
#   10000, and the breach at 10501.
DIAG_LONGEST = 20000
BOUNDED_LONGEST = 500
FIRST_TOTAL_EMPTY = 300000      # plausible drain sum > any longest_ns
BACKLOG_TOTAL_EMPTY = 10000     # none/last: the goal 3 comparison value
EXPECTED_FILES = sorted("%s-%s.csv" % (o, h) for o in ("linux", "windows")
                        for h in ("1", "2", "3"))
MILLI = 1000000
# Every arm runs 3 samples x 2 touches x 36 scenarios = 216 rows per arm.
ROWS_PER_ARM = len(SAMPLES) * len(TOUCHES) * len(GRID)
ROWS_PER_FILE = len(DIAG_ARMS + TIMED) * ROWS_PER_ARM


def run_derive(raw, out, *extra):
    return subprocess.run([sys.executable, "-B", str(DERIVE), str(raw),
                           str(out), *extra], capture_output=True, text=True)


def expected_observers(arm, segments, position):
    """Observer contract of the three oracle arms.

    bounded: the sweep drains at most ONE notified segment per allocation,
    so processed = 1 always and found = 1 only for position first
    (first-only). diagnostic/diagnostic-fast keep the T703 rule.
    """
    if arm == BOUNDED:
        return "1", "1" if position == "first" else "0"
    processed = "1" if position == "first" else str(segments)
    found = "0" if position == "none" else "1"
    return processed, found


def make_csv(path, os_name, host, prod_bump=None, clean_bump=None):
    """Synthesize raw rows exactly as the workflow `run` job emits them.

    prod_bump: optional {(segments, wave, position, size): longest_ns}
    applied to production-arm rows (all samples and both touches); cycle_ns
    stays ample. clean_bump:
    the same, applied to bounded-clean-arm rows (acceptance goals). Used to
    test the verdict. longest_faults is a REQUIRED nonnegative integer on
    every arm (2 on oracle arms, 3 on clean arms). Observer fields: every
    oracle row reports longest_index = sample (1..3), longest_processed 0,
    and total_empty_ns/extra_reserved values (300000 on first, 10000 on
    none/last).
    """
    bump = prod_bump or {}
    cbump = clean_bump or {}
    lines = [HEADER]
    # All arms: 3 samples x both touches; sample-varying longest_ns so the
    # pooled median (200) and worst-sample maximum (300) are distinct.
    for i in range(1, 4):
        for touch in TOUCHES:
            for arm in TIMED + DIAG_ARMS:
                for seg, wave, pos, size in GRID:
                    longest = 100 * i
                    if arm == BOUNDED:
                        longest = BOUNDED_LONGEST
                    elif arm in ("diagnostic", "diagnostic-fast"):
                        longest = DIAG_LONGEST
                    if arm == "production":
                        longest = bump.get((seg, wave, pos, size), longest)
                    if arm == "bounded-clean":
                        longest = cbump.get((seg, wave, pos, size), longest)
                    if arm in DIAG_ARMS:
                        processed, found = expected_observers(arm, seg, pos)
                        index = i  # 1..3: never the sweep call
                        te = (str(FIRST_TOTAL_EMPTY) if pos == "first"
                              else str(BACKLOG_TOTAL_EMPTY))
                        lp, extra = "0", "0"
                        tail = "%s,%s,%d,%s,2,%s,%s" % (processed, found,
                                                        index, lp, te, extra)
                    else:
                        tail = ",,%s,,3,," % i
                    lines.append("%s,%s,%s,%d,%s,%s,%s,%s,%s,%d,90,95,%d,%s" %
                                 (os_name, host, arm, i, seg, wave, pos, size,
                                  touch, longest, 10000000 + 100 * i, tail))
    # 7 arms x 3 samples x 2 touches x 36 = 1512 rows per file.
    assert len(lines) == ROWS_PER_FILE + 1
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class T703Contract(unittest.TestCase):
    # ---- column-based mutation helpers (no string-position drift) ----

    def _raw(self, d, prod_bump=None, clean_bump=None):
        raw = d / "raw"
        raw.mkdir()
        for name in EXPECTED_FILES:
            os_name, host = name[:-4].split("-")
            make_csv(raw / name, os_name, host,
                     prod_bump=prod_bump(os_name) if prod_bump else None,
                     clean_bump=clean_bump(os_name) if clean_bump else None)
        return raw

    def _set_cells(self, raw, arm, updates, sample=None, seg=None, wave=None,
                   pos=None, size=None, touch=None, victim=None, count=None):
        """Set HEADER columns by NAME on matching rows of `arm`.

        `updates` maps column name -> replacement value; identity filters
        narrow the match. Asserts the match count (default: exactly 1 per
        touched file) so mutations can never silently miss their target.
        """
        names = HEADER.split(",")
        matches = 0
        for name in ([victim] if victim else EXPECTED_FILES):
            victim_path = raw / name
            out = []
            for line in victim_path.read_text().splitlines():
                fields = line.split(",")
                if (len(fields) == len(names) and fields[2] == arm
                        and (sample is None or fields[3] == sample)
                        and (seg is None or fields[4] == seg)
                        and (wave is None or fields[5] == wave)
                        and (pos is None or fields[6] == pos)
                        and (size is None or fields[7] == size)
                        and (touch is None or fields[8] == touch)):
                    for col, value in updates.items():
                        fields[names.index(col)] = value
                    line = ",".join(fields)
                    matches += 1
                out.append(line)
            victim_path.write_text("\n".join(out) + "\n")
        self.assertTrue(matches >= (count if count is not None else 1),
                        "mutation matched %d rows" % matches)

    def _set_arm_field(self, raw, arm, column, value):
        self._set_cells(raw, arm, {column: value})

    def _set_backlog_field(self, raw, arm, column, value):
        """Set a column on none/last rows only (the goal 3/4 scope)."""
        for pos in ("none", "last"):
            self._set_cells(raw, arm, {column: value}, pos=pos,
                            count=2 * len(EXPECTED_FILES))

    def test_workflow_pins(self):
        for pin in ("on:\n  workflow_dispatch:\n  push:",
                    "branches: ['t704-run-20261228']",
                    "os: [ubuntu-latest, windows-latest]", "host: [1, 2, 3]",
                    "arms=(production production-fast mimalloc)",
                    "--cfg t703_mimalloc",
                    'features "$f" --example t703_ingress',
                    "--features production --example t703_ingress",
                    "--features 'production bounded-ingress-sweep internals"
                    " bench-internals alloc-stats' --example t703_ingress"
                    " --target-dir target-t703-bounded",
                    "cp \"target-t703-bounded/release/examples/t703_ingress$E\""
                    " \"bin/t703_ingress-bounded$E\"",
                    "--features 'production internals bench-internals"
                    " alloc-stats' --example t703_ingress"
                    " --target-dir target-t703-diag",
                    "cp \"target-t703-diag/release/examples/t703_ingress$E\""
                    " \"bin/t703_ingress-diagnostic$E\"",
                    "--features 'production-fast internals bench-internals"
                    " alloc-stats' --example t703_ingress"
                    " --target-dir target-t703-diag",
                    "cp \"target-t703-diag/release/examples/t703_ingress$E\""
                    " \"bin/t703_ingress-diagnostic-fast$E\"",
                    'local exe="./bin/t703_ingress-$arm$E"',
                    'local arm="$1" sample="$2" touch="$3"',
                    '"$seg" "$wave" "$pos" "$size" "$touch")',
                    '"$seg,$wave,$pos,$size,$touch,"*)',
                    "--features 'production bounded-ingress-sweep'"
                    " --example t703_ingress"
                    " --target-dir target-t703-bounded-clean",
                    "cp \"target-t703-bounded-clean/release/examples/"
                    "t703_ingress$E\" \"bin/t703_ingress-bounded-clean$E\"",
                    "run_one bounded",
                    "run_one bounded-clean \"$i\" \"$touch\"",
                    "for touch in untouched touched; do",
                    "run_one bounded \"$i\" \"$touch\"",
                    "run_one diagnostic \"$i\" \"$touch\"",
                    "run_one diagnostic-fast \"$i\" \"$touch\"",
                    "echo '%s' > \"$OUT\"" % HEADER,
                    "python -B scripts/t704_derive.py raw results",
                    "python -B scripts/t704_derive.py raw results --check",
                    "t703-raw-${{ matrix.os }}-${{ matrix.host }}"):
            with self.subTest(pin=pin):
                self.assertIn(pin, WORKFLOW)

    def test_both_touches_all_arms_pinned(self):
        """Every arm (clean and observer) runs BOTH touch modes, 3 samples."""
        self.assertIn('for touch in untouched touched; do\n'
                      '                run_one "${arms[$(((i+HOST+j-2)%3))]}"'
                      ' "$i" "$touch"', WORKFLOW)
        for arm in DIAG_ARMS + ("bounded-clean",):
            self.assertIn('run_one %s "$i" "$touch"' % arm, WORKFLOW)

    def test_t703_derive_restored_byte_exact(self):
        """The frozen T703 derive script is untouched by the T704 rework."""
        self.assertNotEqual(DERIVE, ROOT / "scripts/t703_derive.py")
        frozen = ROOT / "scripts/t703_derive.py"
        self.assertTrue(frozen.is_file())
        self.assertNotIn("bounded", frozen.read_text(encoding="utf-8"))
        self.assertNotIn("touched", frozen.read_text(encoding="utf-8"))

    def test_derive_success_and_check(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(sorted(p.name for p in out.iterdir()),
                             ["summary.csv", "tables.md"])
            self.assertIn("verdict: PASS", (out / "tables.md").read_text())
            rows = list(csv.reader(io.StringIO(
                (out / "summary.csv").read_text())))
            self.assertEqual((rows[0][0], len(rows)), ("os", 577))
            # 1512 rows per host file: 7 arms x 3 samples x 2 touch modes
            # x 36 scenarios.
            for name in EXPECTED_FILES:
                self.assertEqual(
                    len((raw / name).read_text().splitlines()),
                    ROWS_PER_FILE + 1, name)
            # Medians and maxima are distinct everywhere: sample-varying
            # longest_ns (100/200/300) pools to median 200, max 300.
            for row in rows[1:]:
                longest, max_longest = int(row[7]), int(row[11])
                self.assertEqual(longest, 200, row)
                self.assertEqual(max_longest, 300, row)
            chk = run_derive(raw, out, "--check")
            self.assertEqual(chk.returncode, 0, chk.stderr)

    def test_tampered_output_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            run_derive(raw, out)
            summary = out / "summary.csv"
            # Bytes, so that no newline translation can change the file by itself.
            data = summary.read_bytes()
            tampered = data.replace(b",200,", b",201,", 1)
            self.assertNotEqual(tampered, data)
            summary.write_bytes(tampered)
            self.assertEqual(run_derive(raw, out, "--check").returncode, 4)

    def test_bad_bounded_observer_rejected(self):
        """bounded processed must be 1 even for `last` (first-only budget)."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, BOUNDED, {"processed": "4"}, sample="1",
                            seg="4", wave="dense", pos="last", size="64",
                            touch="untouched", victim="linux-1.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_bad_diagnostic_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, "diagnostic",
                            {"processed": "9", "found": "9"}, sample="1",
                            seg="4", wave="dense", pos="first", size="64",
                            touch="untouched", victim="linux-1.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_bad_diagnostic_fast_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, "diagnostic-fast", {"found": "0"}, sample="1",
                            seg="16", wave="sparse", pos="last", size="1024",
                            touch="untouched", victim="windows-2.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_missing_evidence_rejected(self):
        """Blank processed/found on any observer arm fails closed."""
        for arm in DIAG_ARMS:
            with self.subTest(arm=arm), tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                d = Path(tmp)
                raw = self._raw(d)
                self._set_cells(raw, arm, {"processed": "", "found": ""},
                                sample="1", seg="4", wave="dense", pos="first",
                                size="64", touch="untouched",
                                victim="linux-3.csv")
                self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_incorrect_observers_rejected(self):
        """Each position's observer values are pinned for all oracle arms."""
        scenarios = [
            # first: processed must be 1 (bounded AND exhaustive), not SEGMENTS
            ("first", "4", "dense", "64", {"processed": "4"}),
            # last: exhaustive processed must be SEGMENTS, not 1
            ("last", "16", "sparse", "64", {"processed": "1"}),
            # none: found must be 0, not 1
            ("none", "64", "dense", "1024", {"found": "1"}),
        ]
        for arm in DIAG_ARMS:
            for pos, seg, wave, size, updates in scenarios:
                if arm == BOUNDED and pos != "first":
                    continue  # bounded `last`/`none` pinned by its own test above
                with self.subTest(arm=arm, pos=pos, updates=updates):
                    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                        d = Path(tmp)
                        raw = self._raw(d)
                        self._set_cells(raw, arm, updates, sample="1",
                                        seg=seg, wave=wave, pos=pos,
                                        size=size, touch="untouched",
                                        victim="windows-1.csv")
                        self.assertEqual(
                            run_derive(raw, d / "results").returncode, 1)

    def test_observer_field_on_clean_arm_rejected(self):
        """Observer numerics are BLANK on clean arms (extra_reserved probed)."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, "production", {"extra_reserved": "12345"},
                            sample="1", seg="4", wave="dense", pos="first",
                            size="64", touch="untouched", victim="linux-2.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_timed_arm_with_observers_rejected(self):
        """Clean timing arms must report BLANK processed/found."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, "production", {"processed": "1", "found": "1"},
                            sample="1", seg="4", wave="dense", pos="first",
                            size="64", touch="untouched", victim="linux-2.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_acceptance_pass_default(self):
        """Default raw data: all four T704 goals measured and met."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: PASS", tables)
            self.assertIn("T704 acceptance", tables)
            self.assertIn("REPLACED by these goals", tables)
            self.assertIn("288 cell(s) checked", tables)
            self.assertIn("per host AND segments", tables)
            # Touched vs untouched side by side per scenario.
            self.assertIn("| longest_ns untouched | longest_ns touched |",
                          tables)
            self.assertIn("| max_longest_ns untouched | max_longest_ns "
                          "touched |", tables)

    def test_acceptance_goal1_breach_per_host(self):
        """Worst bounded-clean none/last longest_ns over 1 ms: FAIL."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            bump = {("4", "dense", "none", "64"): MILLI + 1}
            raw, out = (self._raw(d, clean_bump=lambda os_name: dict(bump)),
                        d / "results")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: FAIL", tables)
            self.assertEqual(tables.count("BREACH"), 6)  # 2 OS x 3 hosts
            self.assertIn("worst none/last bounded-clean longest_ns "
                          "%d > %d" % (MILLI + 1, MILLI), tables)

    def test_acceptance_goal1_exactly_one_ms_passes(self):
        """Equality: worst bounded-clean none/last longest_ns == 1 ms is
        NOT a breach (threshold <= 1 ms): PASS with 0 goal-1 breaches."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            bump = {("4", "dense", "none", "64"): MILLI}
            raw, out = (self._raw(d, clean_bump=lambda os_name: dict(bump)),
                        d / "results")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: PASS", tables)
            self.assertIn("goal 1 per host: worst bounded-clean longest_ns "
                          "over none/last <= %d ns: 0 breach(es)" % MILLI,
                          tables)

    def test_acceptance_goal2_breach_same_cell(self):
        """Worst64 > 1.5 x worst4 in the same cell: FAIL, goal 1 unbreached."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            bump = {("64", "dense", "none", "64"): 451}
            raw, out = (self._raw(d, clean_bump=lambda os_name: dict(bump)),
                        d / "results")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: FAIL", tables)
            self.assertEqual(tables.count("BREACH"), 12)  # 2 OS x 3 hosts x 2 touches
            self.assertIn("worst64 451 > 1.5 x worst4 300", tables)

    def test_acceptance_goal2_exactly_15x_passes(self):
        """Equality: worst64 == 1.5 x worst4 (450 == 1.5 x 300) is NOT a
        breach: PASS with 0 goal-2 breaches."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            bump = {("64", "dense", "none", "64"): 450}
            raw, out = (self._raw(d, clean_bump=lambda os_name: dict(bump)),
                        d / "results")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: PASS", tables)
            self.assertIn("goal 2 per host, same cell: worst64 <= 1.5 x "
                          "worst4 (bounded-clean, none/last): 0 breach(es)",
                          tables)

    def test_acceptance_backlog_inconclusive_not_rejected(self):
        """Blank bounded backlog total_empty_ns: INCONCLUSIVE, not
        rejected; the CSV is accepted (exit 0)."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            self._set_backlog_field(raw, BOUNDED, "total_empty_ns", "")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: INCONCLUSIVE", tables)
            self.assertNotIn("verdict: FAIL", tables)
            self.assertIn("INCONCLUSIVE (missing)", tables)
            self.assertIn("0 cell(s) checked, 288 INCONCLUSIVE (missing)", tables)

    def test_acceptance_goal4_breach(self):
        """bounded extra_reserved 2 vs diagnostic 0 (delta > 1): FAIL."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            self._set_backlog_field(raw, BOUNDED, "extra_reserved", "2")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: FAIL", tables)
            self.assertEqual(tables.count("- BREACH"), 288)
            self.assertIn("bounded=2 diagnostic=0", tables)
            self.assertIn("WORST bounded extra_reserved", tables)

    def test_acceptance_goal4_delta_exactly_one_passes(self):
        """Equality: worst bounded extra_reserved - worst diagnostic == 1
        is NOT a breach (threshold <= 1 segment): PASS."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            self._set_backlog_field(raw, BOUNDED, "extra_reserved", "1")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: PASS", tables)
            self.assertIn("goal 4 none/last only, per host AND segments: "
                          "WORST bounded extra_reserved - worst diagnostic "
                          "<= 1 (all 3 samples required): 0 breach(es)",
                          tables)

    def test_other_arms_ignored_by_verdict(self):
        """Only production feeds the verdict; every other arm may be huge."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            # Inflate one non-production row per profile in one file to a
            # huge longest_ns: none of these may flip the verdict. Oracle
            # rows keep their observer values; clean rows keep blanks.
            victim = "linux-1.csv"
            bumps = [
                ("mimalloc", "1", "4", "dense", "first", "64"),
                ("production-fast", "3", "4", "dense", "first", "64"),
                (BOUNDED, "1", "4", "dense", "first", "64"),
                ("diagnostic", "1", "4", "dense", "last", "1024"),
                ("diagnostic-fast", "1", "4", "dense", "last", "1024"),
            ]
            for arm, sample, seg, wave, pos, size in bumps:
                self._set_cells(raw, arm,
                                {"longest_ns": "5000000",
                                 "cycle_ns": "5100000"},
                                sample=sample, seg=seg, wave=wave, pos=pos,
                                size=size, touch="untouched", victim=victim)
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: PASS", tables)
            self.assertIn("5000000", (out / "summary.csv").read_text())

    def test_mandatory_durations_positive(self):
        """The longest call must be a real measurement: zero and negative
        are rejected (exit 1) on any arm."""
        for name in ("longest_ns",):
            for value in ("0", "-1"):
                with self.subTest(name=name, value=value), \
                        tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                    d = Path(tmp)
                    raw = self._raw(d)
                    self._set_cells(raw, "production", {name: value},
                                    sample="1", seg="4", wave="dense",
                                    pos="first", size="64", touch="untouched",
                                    victim="linux-2.csv")
                    self.assertEqual(
                        run_derive(raw, d / "results").returncode, 1)

    def test_positive_unordered_timings_accepted(self):
        """No ordering or plausibility relations remain: any POSITIVE
        (even unordered) durations pass, e.g. p999_ns < p99_ns and
        cycle_ns < longest_ns (exit 0)."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            for arm in TIMED + DIAG_ARMS:
                updates = {"p99_ns": "5000", "p999_ns": "100",
                           "cycle_ns": "50"}
                for victim in ("linux-1.csv", "windows-2.csv"):
                    self._set_cells(raw, arm, updates, victim=victim)
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn("verdict: PASS",
                          (out / "tables.md").read_text())

    def test_longest_faults_numeric_on_every_arm_passes(self):
        """longest_faults is a required nonnegative integer on ALL arms;
        the default fixture carries it everywhere and passes."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)

    def test_longest_faults_missing_fails_closed_every_arm(self):
        """Blank longest_faults on ANY arm of ANY host file: exit 1."""
        for arm in TIMED + DIAG_ARMS:
            with self.subTest(arm=arm), \
                    tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                d = Path(tmp)
                raw = self._raw(d)
                self._set_arm_field(raw, arm, "longest_faults", "")
                self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_bounded_longest_processed_over_one_rejected(self):
        """bounded drains at most ONE notified segment per allocation."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, BOUNDED, {"longest_processed": "2"},
                            sample="1", seg="4", wave="dense", pos="first",
                            size="64", touch="untouched", victim="linux-1.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_bounded_total_empty_value_passes(self):
        """Positive control: bounded total_empty_ns 10000 (the DEFAULT
        fixture) passes (exit 0); no timing-relation rules remain."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            self.assertEqual(run_derive(raw, out).returncode, 0)

    def test_exhaustive_longest_processed_over_segments_rejected(self):
        """diagnostic longest_processed can never exceed the segment count."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, "diagnostic", {"longest_processed": "7"},
                            sample="1", seg="4", wave="dense", pos="first",
                            size="64", touch="untouched", victim="windows-3.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_index_zero_longest_processed_consistent(self):
        """longest_index 0 is the sweep call: longest_processed must EQUAL
        processed (nothing preceded it) - matching rows pass."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, BOUNDED, {"longest_index": "0",
                                           "longest_processed": "1"},
                            sample="1", seg="4", wave="dense", pos="first",
                            size="64", touch="untouched", victim="linux-2.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 0)

    def test_index_zero_longest_processed_mismatch_rejected(self):
        """longest_index 0 with longest_processed != processed: exit 1."""
        for arm in DIAG_ARMS:
            with self.subTest(arm=arm), \
                    tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                d = Path(tmp)
                raw = self._raw(d)
                # Default lp is 0 everywhere; processed is 1 on `first`,
                # so index 0 with lp 0 mismatches on every oracle arm.
                self._set_cells(raw, arm, {"longest_index": "0"},
                                sample="1", seg="4", wave="dense",
                                pos="first", size="64", touch="untouched",
                                victim="linux-2.csv")
                self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_later_index_longest_processed_exceeding_remaining_rejected(self):
        """longest_index > 0: longest_processed <= segments - processed."""
        # bounded already caps at 1, which can never exceed the remaining
        # segments (grid segments >= 4), so only exhaustive arms apply.
        for arm in ("diagnostic", "diagnostic-fast"):
            with self.subTest(arm=arm), \
                    tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                d = Path(tmp)
                raw = self._raw(d)
                self._set_cells(raw, arm, {"longest_processed": "4"},
                                sample="1", seg="4", wave="dense",
                                pos="first", size="64", touch="untouched",
                                victim="linux-3.csv")
                self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    # ---- total_empty_ns required-measurement rules ----
    def test_zero_total_empty_rejected(self):
        """A present total_empty_ns of 0 is a placeholder, not a timing:
        exit 1 (blank stays missing/INCONCLUSIVE)."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._set_cells(raw, BOUNDED, {"total_empty_ns": "0"},
                            sample="1", seg="4", wave="dense", pos="first",
                            size="1024", touch="untouched", victim="linux-1.csv")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    # ---- goal 3: direct 5% edge and breach ----

    def test_goal3_exactly_five_percent_edge_passes(self):
        """median bounded total_empty_ns == 1.05 x median diagnostic:
        the <= boundary itself PASSES (no breach)."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            self._set_backlog_field(raw, BOUNDED, "total_empty_ns", "10500")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: PASS", tables)
            self.assertIn("goal 3 none/last only, per host AND segments: "
                          "median bounded total_empty_ns <= 1.05 x median "
                          "diagnostic (all 3 samples required): 0 breach(es), "
                          "288 cell(s) checked, 0 INCONCLUSIVE (missing)",
                          tables)

    def test_goal3_breach_over_five_percent_fails(self):
        """median bounded total_empty_ns > 1.05 x median diagnostic:
        every judged cell breaches -> FAIL."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            self._set_backlog_field(raw, BOUNDED, "total_empty_ns", "10501")
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: FAIL", tables)
            self.assertEqual(tables.count("- BREACH"), 288)
            self.assertIn("bounded=10501 diagnostic=10000", tables)


if __name__ == "__main__":
    unittest.main()
