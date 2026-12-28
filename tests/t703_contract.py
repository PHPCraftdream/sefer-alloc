#!/usr/bin/env python3
"""T703 contract test: pins the workflow and the derive script (stdlib only)."""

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
DERIVE = ROOT / "scripts/t703_derive.py"
HEADER = ("os,host,arm,sample,segments,wave,position,size,longest_ns,"
          "p99_ns,p999_ns,cycle_ns,processed,found")
GRID = tuple(itertools.product(("4", "16", "64"), ("dense", "sparse"),
                               ("first", "last", "none"), ("64", "1024")))
TIMED = ("production", "production-fast", "mimalloc")
DIAG_ARMS = ("diagnostic", "diagnostic-fast")
EXPECTED_FILES = sorted("%s-%s.csv" % (o, h) for o in ("linux", "windows")
                        for h in ("1", "2", "3"))
MILLI = 1000000


def run_derive(raw, out, *extra):
    return subprocess.run([sys.executable, "-B", str(DERIVE), str(raw),
                           str(out), *extra], capture_output=True, text=True)


def expected_observers(segments, position):
    """Observer contract shared by diagnostic and diagnostic-fast."""
    processed = "1" if position == "first" else str(segments)
    found = "0" if position == "none" else "1"
    return processed, found


def make_csv(path, os_name, host, prod_bump=None):
    """Synthesize raw rows exactly as the workflow `run` job emits them.

    prod_bump: optional {(segments, wave, position, size): longest_ns}
    applied to production-arm rows (all samples); cycle_ns follows so the
    metric ordering stays valid. Used to test the preregistered verdict.
    """
    bump = prod_bump or {}
    lines = [HEADER]
    # Timed arms: 3 samples each, sample-varying longest_ns so the pooled
    # median (200) and worst-sample maximum (300) are distinct.
    for i in range(1, 4):
        for j in range(3):
            arm = TIMED[(i + int(host) + j - 2) % 3]
            for seg, wave, pos, size in GRID:
                longest = 100 * i
                if arm == "production":
                    longest = bump.get((seg, wave, pos, size), longest)
                lines.append("%s,%s,%s,%d,%s,%s,%s,%s,%d,90,95,%d,," %
                             (os_name, host, arm, i, seg, wave, pos, size,
                              longest, max(100 * i, longest)))
    # Observer arms: diagnostic and diagnostic-fast, sample 1 only.
    for arm in DIAG_ARMS:
        for seg, wave, pos, size in GRID:
            processed, found = expected_observers(seg, pos)
            lines.append("%s,%s,%s,1,%s,%s,%s,%s,100,90,95,200,%s,%s" %
                         (os_name, host, arm, seg, wave, pos, size,
                          processed, found))
    # 9 timed arm-sample x 36 + 2 diagnostic arms x 36 = 396 rows per file.
    assert len(lines) == 397
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class T703Contract(unittest.TestCase):
    def test_workflow_pins(self):
        for pin in ("on:\n  workflow_dispatch:\n  push:",
                    "branches: ['t703-run-20261227']",
                    "os: [ubuntu-latest, windows-latest]", "host: [1, 2, 3]",
                    "arms=(production production-fast mimalloc)",
                    "--cfg t703_mimalloc",
                    'features "$f" --example t703_ingress',
                    "--features production --example t703_ingress",
                    "--features 'production internals bench-internals'"
                    " --example t703_ingress --target-dir target-t703-diag",
                    "cp \"target-t703-diag/release/examples/t703_ingress$E\""
                    " \"bin/t703_ingress-diagnostic$E\"",
                    "--features 'production-fast internals bench-internals'"
                    " --example t703_ingress --target-dir target-t703-diag",
                    "cp \"target-t703-diag/release/examples/t703_ingress$E\""
                    " \"bin/t703_ingress-diagnostic-fast$E\"",
                    'local exe="./bin/t703_ingress-$arm$E"',
                    "run_one diagnostic 1",
                    "run_one diagnostic-fast 1",
                    "echo '%s' > \"$OUT\"" % HEADER,
                    "python -B scripts/t703_derive.py raw results",
                    "python -B scripts/t703_derive.py raw results --check",
                    "t703-raw-${{ matrix.os }}-${{ matrix.host }}"):
            with self.subTest(pin=pin):
                self.assertIn(pin, WORKFLOW)

    def _raw(self, d, prod_bump=None):
        raw = d / "raw"
        raw.mkdir()
        for name in EXPECTED_FILES:
            os_name, host = name[:-4].split("-")
            make_csv(raw / name, os_name, host,
                     prod_bump=prod_bump(os_name) if prod_bump else None)
        return raw

    def _tamper(self, raw, victim_name, old, new):
        """Rewrite one raw file replacing a unique substring; fail loudly."""
        victim = raw / victim_name
        bad = victim.read_text().replace(old, new, 1)
        self.assertNotEqual(bad, victim.read_text(),
                            "tamper target not found in %s" % victim_name)
        victim.write_text(bad)

    def test_derive_success_and_check(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(sorted(p.name for p in out.iterdir()),
                             ["summary.csv", "tables.md"])
            self.assertIn("verdict: OK", (out / "tables.md").read_text())
            rows = list(csv.reader(io.StringIO(
                (out / "summary.csv").read_text())))
            self.assertEqual((rows[0][0], len(rows)), ("os", 217))
            # 396 rows per host file: 324 timed + 36 diagnostic
            # + 36 diagnostic-fast.
            for name in EXPECTED_FILES:
                self.assertEqual(
                    len((raw / name).read_text().splitlines()), 397, name)
            # Medians and maxima are distinct everywhere: sample-varying
            # longest_ns (100/200/300) pools to median 200, max 300.
            for row in rows[1:]:
                longest, max_longest = int(row[6]), int(row[10])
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

    def test_bad_diagnostic_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._tamper(raw, "linux-1.csv",
                         "diagnostic,1,4,dense,first,64,100,90,95,200,1,1",
                         "diagnostic,1,4,dense,first,64,100,90,95,200,9,9")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_bad_diagnostic_fast_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._tamper(raw, "windows-2.csv",
                         "diagnostic-fast,1,16,sparse,last,1024,100,90,95,200,16,1",
                         "diagnostic-fast,1,16,sparse,last,1024,100,90,95,200,16,0")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_missing_evidence_rejected(self):
        """Blank processed/found on either observer arm fails closed."""
        for arm in DIAG_ARMS:
            with self.subTest(arm=arm), tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                d = Path(tmp)
                raw = self._raw(d)
                self._tamper(raw, "linux-3.csv",
                             "%s,1,4,dense,first,64,100,90,95,200,1,1" % arm,
                             "%s,1,4,dense,first,64,100,90,95,200,," % arm)
                self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_incorrect_observers_rejected(self):
        """Each position's observer values are pinned for both diag arms."""
        cases = [
            # first: processed must be 1, not SEGMENTS
            ("4,dense,first,64,100,90,95,200,1,1",
             "4,dense,first,64,100,90,95,200,4,1"),
            # last: processed must be SEGMENTS, not 1
            ("16,sparse,last,64,100,90,95,200,16,1",
             "16,sparse,last,64,100,90,95,200,1,1"),
            # none: found must be 0, not 1
            ("64,dense,none,1024,100,90,95,200,64,0",
             "64,dense,none,1024,100,90,95,200,64,1"),
        ]
        for arm in DIAG_ARMS:
            for old_tail, new_tail in cases:
                with self.subTest(arm=arm, tail=old_tail):
                    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                        d = Path(tmp)
                        raw = self._raw(d)
                        self._tamper(raw, "windows-1.csv",
                                     "%s,1,%s" % (arm, old_tail),
                                     "%s,1,%s" % (arm, new_tail))
                        self.assertEqual(
                            run_derive(raw, d / "results").returncode, 1)

    def test_timed_arm_with_observers_rejected(self):
        """Clean timing arms must report BLANK processed/found."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw = self._raw(d)
            self._tamper(raw, "linux-2.csv",
                         "production,1,4,dense,first,64,100,90,95,100,",
                         "production,1,4,dense,first,64,100,90,95,100,1,1")
            self.assertEqual(run_derive(raw, d / "results").returncode, 1)

    def test_verdict_equal_threshold_is_ok(self):
        """Preregistered check is strictly > 1,000,000 ns: equal is OK."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            bump = {("4", "dense", "first", "64"): MILLI}
            raw, out = self._raw(d, prod_bump=lambda os_name: dict(bump)), d / "results"
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: OK", tables)
            self.assertNotIn("PROBLEM", tables.replace("verdict: PROBLEM", ""))

    def test_verdict_strictly_over_is_problem(self):
        """+1 ns over the threshold on one production cell per OS: PROBLEM."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            cells = {("4", "dense", "first", "64"): MILLI + 1}
            raw, out = self._raw(d, prod_bump=lambda os_name: dict(cells)), d / "results"
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: PROBLEM", tables)
            self.assertEqual(tables.count("- PROBLEM"), 2)
            self.assertIn("strictly > %d ns on either OS: 2 cell(s)" % MILLI,
                          tables)  # one per OS
            self.assertEqual(
                tables.count("max_longest_ns %d" % (MILLI + 1)), 2)

    def test_other_arms_ignored_by_verdict(self):
        """Only production feeds the verdict; every other arm may be huge."""
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            d = Path(tmp)
            raw, out = self._raw(d), d / "results"
            # Inflate one non-production row per profile in one file to a
            # huge longest_ns: none of these may flip the verdict.
            victim = raw / "linux-1.csv"
            text = victim.read_text().replace(
                "mimalloc,1,4,dense,first,64,100,90,95,100,",
                "mimalloc,1,4,dense,first,64,5000000,90,95,5000000,")
            text = text.replace(
                "production-fast,3,4,dense,first,64,300,90,95,300,",
                "production-fast,3,4,dense,first,64,5000000,90,95,5000000,")
            text = text.replace(
                "diagnostic,1,4,dense,first,64,100,90,95,200,1,1",
                "diagnostic,1,4,dense,first,64,5000000,90,95,5000000,1,1")
            text = text.replace(
                "diagnostic-fast,1,4,dense,first,64,100,90,95,200,1,1",
                "diagnostic-fast,1,4,dense,first,64,5000000,90,95,5000000,1,1")
            victim.write_text(text)
            ok = run_derive(raw, out)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            tables = (out / "tables.md").read_text()
            self.assertIn("verdict: OK", tables)
            self.assertNotIn("- PROBLEM", tables)
            self.assertIn("5000000", (out / "summary.csv").read_text())


if __name__ == "__main__":
    unittest.main()
