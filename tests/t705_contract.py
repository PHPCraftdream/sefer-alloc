"""End-to-end T705 raw contract."""

import subprocess
import sys
import tempfile
import unittest
from itertools import product
from pathlib import Path

DERIVE = Path(__file__).resolve().parents[1] / "scripts" / "t705_derive.py"
HEADER = (
    "os,host,arm,sample,order,segments,wave,position,size,touched,calls,"
    "longest_ns,longest_index,total_ns,processed,exhaustion,extra_reserved,build"
)
FIELDS = HEADER.split(",")
ARMS = ("production", "bounded-clean", "control-a", "control-b", "bounded", "diagnostic")
PAIRS = tuple(product((1, 2, 3), range(1, 7), ("dense", "sparse"), ("touched", "untouched")))
FIRST = "os=linux size=16 position=first"
LAST = "os=windows size=1024 position=none"


def fixture():
    files = {f"{os_name}-{host}.csv": [HEADER]
             for os_name, host in product(("linux", "windows"), (1, 2, 3))}
    index = {}
    workloads = tuple(product((4, 16, 64), ("dense", "sparse"), ("first", "last", "none"),
                              (16, 64, 1024), ("touched", "untouched")))
    for offset in range(6):
        sample = offset + 1
        for order, arm in enumerate(ARMS[offset:] + ARMS[:offset], 1):
            build = "bounded-clean" if arm.startswith("control-") else arm
            for seg, wave, pos, size, touch in workloads:
                calls = 4096
                if (wave, pos) == ("dense", "first"):
                    calls = {16: 266240, 64: 69632, 1024: 8192}[size]
                longest = 100_000
                if arm == "production" and seg == 64:
                    longest = 600_000
                total = 4_000_000 if arm.startswith("control-") else 2_000_000
                observers = ("", "", "")
                if arm == "bounded":
                    observers = (seg, calls if pos == "first" else seg, 2)
                if arm == "diagnostic":
                    observers = (seg, calls if pos == "first" else 1, 2)
                row = (arm, sample, order, seg, wave, pos, size, touch, calls, longest,
                       calls - 1 if sample == 6 else 0, total, *observers, build)
                index[arm, sample, seg, wave, pos, size, touch] = len(index) + 1
                suffix = ",".join(map(str, row))
                for name, lines in files.items():
                    lines.append(name[:-4].replace("-", ",") + "," + suffix)
    return files, index


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, cls.index = fixture()

    def setUp(self):
        self.reset_rows()

    def reset_rows(self):
        self.files = {name: lines.copy() for name, lines in self.base.items()}

    def change(self, arm, updates, host=1, sample=1, wave="dense", touch="touched",
               seg=4, os_name="linux", pos="first", size=16):
        lines = self.files[f"{os_name}-{host}.csv"]
        index = self.index[arm, sample, seg, wave, pos, size, touch]
        row = lines[index].split(",")
        for field, value in updates.items():
            row[FIELDS.index(field)] = str(value)
        lines[index] = ",".join(row)

    def derive(self, expected, rejection=None, *options):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            for name, lines in self.files.items():
                (raw / name).write_bytes(("\n".join(lines) + "\n").encode())
            result = subprocess.run([sys.executable, "-I", str(DERIVE), str(raw), *options],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(set(self.files), {path.name for path in raw.iterdir()})
            for name, lines in self.files.items():
                self.assertEqual((raw / name).read_bytes(), ("\n".join(lines) + "\n").encode())
        self.reset_rows()
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 1 if rejection else 0, result.stdout[:250])
        output = result.stdout.splitlines()
        self.assertTrue(output)
        self.assertEqual(output[-1], expected, result.stdout[:250])
        if rejection:
            self.assertIn(rejection, output[0])
            self.assertTrue(output[0].startswith("Rejected:"))
            return
        self.assertIn("max(A64*B4,B64*A4)/min(A64*B4,B64*A4)", result.stdout)
        groups = {}
        for line in output[:-1]:
            if line.startswith("os="):
                self.assertNotIn(line, groups)
                groups[line] = {}
                group = groups[line]
            elif " n=" in line or " inputs " in line:
                label, details = line.split(" ", 1)
                if details.startswith("inputs "):
                    label += "_inputs"
                self.assertNotIn(label, group)
                group[label] = details
        self.assertEqual(len(groups), 18)
        return groups

    def reject(self, reason):
        self.derive("UNDECIDED", reason)

    def test_complete_grid_and_coverage(self):
        self.assertEqual(len(self.files), 6)
        for lines in self.files.values():
            self.assertEqual(len(lines) - 1, 3888)
            lines[1:] = reversed(lines[1:])
        groups = self.derive("GO")
        for os_name, size, pos in product(("linux", "windows"), (16, 64, 1024),
                                          ("first", "last", "none")):
            group = groups[f"os={os_name} size={size} position={pos}"]
            self.assertEqual(group["absolute"], "n=36 max_cell_median_ns=100000 limit=1000000 PASS")
            self.assertEqual(group["reservation"], "n=216 max_delta=0 limit=1 PASS")
            for prefix in ("", "control_"):
                self.assertEqual(group[prefix + "growth"], "n=72 median=1 limit=3/2 PASS")
                self.assertEqual(group[prefix + "total"], "n=216 median=1 limit=21/20 PASS")
                side = 100_000**2 if prefix else 100_000
                self.assertEqual(group[prefix + "growth_inputs"].split()[1:],
                                 [f"{side}/{side}"] * 72)
                value = "4000000" if prefix else "2000000"
                self.assertEqual(group[prefix + "total_inputs"].split()[1:],
                                 [f"{value}/{value}"] * 216)

    def test_first16_single_call_boundary(self):
        # One cell, six samples: the median of the six is judged.
        for slow, longest, expected, value in (
            (6, 1_000_000, "GO", "1000000"),
            (6, 1_000_001, "FAIL", "1000001"),
            (4, 1_000_001, "FAIL", "1000001"),
            (3, 1_900_000, "GO", "1000000"),
            (3, 1_900_002, "FAIL", "1000001"),
            (1, 50_000_000, "GO", "100000"),
        ):
            with self.subTest(slow=slow, longest=longest):
                for sample in range(1, slow + 1):
                    self.change("bounded-clean", {"longest_ns": longest, "total_ns": 100_000_000},
                                host=3, sample=sample, touch="untouched", seg=16, os_name="windows")
                    self.change("production", {"total_ns": 100_000_000}, host=3, sample=sample,
                                touch="untouched", seg=16, os_name="windows")
                group = self.derive(expected)["os=windows size=16 position=first"]
                status = "PASS" if expected == "GO" else "FAIL"
                self.assertEqual(group["absolute"],
                                 f"n=36 max_cell_median_ns={value} limit=1000000 {status}")

    def test_first16_reservation_boundary(self):
        for extra, expected in ((3, "GO"), (4, "FAIL")):
            with self.subTest(extra=extra):
                self.change("bounded", {"extra_reserved": extra}, seg=64)
                self.change("diagnostic", {"extra_reserved": 9}, seg=64, touch="untouched")
                group = self.derive(expected)[FIRST]
                self.assertIn(f"max_delta={extra - 2} ", group["reservation"])

    def test_shared_scaling_fails_only_candidate_growth(self):
        for pair in PAIRS:
            for arm in ("bounded-clean", "control-a", "control-b"):
                self.change(arm, {"longest_ns": 200_000}, *pair, seg=64)
        groups = self.derive("FAIL")
        self.assert_only_failure(groups, "growth")
        self.assertEqual(groups[FIRST]["growth"], "n=72 median=2 limit=3/2 FAIL")
        self.assertEqual(groups[FIRST]["control_growth"], "n=72 median=1 limit=3/2 PASS")

    def test_control_noise_alone(self):
        for pair in PAIRS:
            self.change("control-a", {"longest_ns": 180_000}, *pair, seg=4)
            self.change("control-a", {"longest_ns": 200_000}, *pair, seg=64)
            self.change("control-b", {"longest_ns": 110_000}, *pair, seg=4)
            self.change("control-b", {"longest_ns": 99_000}, *pair, seg=64)
        groups = self.derive("GO")
        self.assert_only_failure(groups, None)
        self.assertEqual(groups[FIRST]["control_growth"], "n=72 median=100/81 limit=3/2 PASS")
        self.assertEqual(groups[FIRST]["control_growth_inputs"].split()[1:],
                         ["22000000000/17820000000"] * 72)

    def test_discordant_controls(self):
        for direction in ("control-a", "control-b", "mixed"):
            with self.subTest(direction=direction):
                for i, pair in enumerate(PAIRS):
                    arm = ("control-a", "control-b")[i % 2] if direction == "mixed" else direction
                    self.change(arm, {"longest_ns": 200_000}, *pair, seg=64)
                groups = self.derive("UNDECIDED")
                self.assert_only_failure(groups, "control_growth")
                self.assertEqual(groups[FIRST]["control_growth"], "n=72 median=2 limit=3/2 FAIL")

    def growth(self, control, over):
        arm = "control-a" if control else "bounded-clean"
        for pair in PAIRS:
            # Ranks 36/37 straddle 3/2; the ratio of medians fails.
            low = pair[-1] == "touched"
            self.change(arm, {"longest_ns": 100_000 if low else 200_000}, *pair, seg=4)
            self.change(arm, {"longest_ns": 140_000 if low else 320_000 + over}, *pair, seg=64)

    def test_first16_growth_boundaries(self):
        for control, over in product((False, True), (0, 1)):
            with self.subTest(control=control, over=over):
                self.growth(control, over)
                expected = ("UNDECIDED" if control else "FAIL") if over else "GO"
                groups = self.derive(expected)
                label = "control_growth" if control else "growth"
                value = "600001/400000" if over else "3/2"
                status = "FAIL" if over else "PASS"
                self.assertEqual(groups[FIRST][label], f"n=72 median={value} limit=3/2 {status}")
                self.assertEqual(groups[LAST][label], "n=72 median=1 limit=3/2 PASS")
                self.assert_only_failure(groups, label if over else None)

    def total(self, control, over):
        num, den = ("control-a", "control-b") if control else ("bounded-clean", "production")
        for pair, seg in product(PAIRS, (4, 16, 64)):
            low = seg == 4 or (seg == 16 and pair[2] == "dense")
            # The excess is smaller than floating-point resolution.
            base = 100_000_000 + over if low else 100_000_000
            elapsed = base - 1 if low else 110_000_001
            self.change(den, {"total_ns": base}, *pair, seg=seg)
            self.change(num, {"total_ns": elapsed}, *pair, seg=seg)

    def test_first16_total_boundaries(self):
        for control, over in product((False, True), (0, 1)):
            with self.subTest(control=control, over=over):
                self.total(control, over)
                expected = ("UNDECIDED" if control else "FAIL") if over else "GO"
                groups = self.derive(expected)
                label = "control_total" if control else "total"
                value = "21000000210000001/20000000200000000" if over else "21/20"
                status = "FAIL" if over else "PASS"
                self.assertEqual(groups[FIRST][label], f"n=216 median={value} limit=21/20 {status}")
                self.assertEqual(groups[LAST][label], "n=216 median=1 limit=21/20 PASS")
                self.assert_only_failure(groups, label if over else None)

    def assert_only_failure(self, groups, label):
        failures = [(key, gate) for key, group in groups.items()
                    for gate, result in group.items() if result.endswith(" FAIL")]
        self.assertEqual(failures, [(FIRST, label)] if label else [])

    def test_isolated_ratio_outliers_and_scope(self):
        self.change("bounded-clean", {"longest_ns": 990_000, "total_ns": 100_000_000}, seg=64)
        for arm in ("control-a", "control-b", "production", "bounded", "diagnostic"):
            self.change(arm, {"longest_ns": 1_500_000, "total_ns": 200_000_000}, seg=64, sample=2)
        self.change("control-a", {"total_ns": 100_000_000}, seg=16)
        group = self.derive("GO")[FIRST]
        for gate in ("growth", "total", "control_growth", "control_total"):
            self.assertIn("median=1 ", group[gate])
        self.assertIn("990000/100000", group["growth_inputs"])
        self.assertIn("100000000/2000000", group["total_inputs"])
        self.assertIn("150000000000/150000000000", group["control_growth_inputs"])
        self.assertIn("100000000/4000000", group["control_total_inputs"])

    def test_pairing_not_file_order(self):
        for i, pair in enumerate(PAIRS):
            for seg in (4, 16, 64):
                base = 2_000_000 + 100 * i + seg
                for arm in ("production", "bounded-clean", "control-a", "control-b"):
                    self.change(arm, {"total_ns": base, "longest_ns": 100_000 + i}, *pair, seg=seg)
                for arm in ("bounded", "diagnostic"):
                    self.change(arm, {"extra_reserved": (3 * i + seg) % 17}, *pair, seg=seg)
        for lines in self.files.values():
            lines[1:] = lines[2::2] + lines[1::2]
        group = self.derive("GO")[FIRST]
        for gate in ("growth", "total", "control_growth", "control_total"):
            for ratio in group[gate + "_inputs"].split()[1:]:
                a, b = ratio.split("/")
                self.assertEqual(a, b)
        self.assertIn("max_delta=0 ", group["reservation"])

    def test_each_control_overrides_fail(self):
        for mutate, gate in ((self.growth, "control_growth"), (self.total, "control_total")):
            with self.subTest(gate=gate):
                mutate(control=True, over=1)
                self.change("bounded", {"extra_reserved": 4}, os_name="windows", pos="none", size=1024)
                groups = self.derive("UNDECIDED")
                self.assertTrue(groups[LAST]["reservation"].endswith(" FAIL"))
                self.assertTrue(groups[FIRST][gate].endswith(" FAIL"))

    def test_incomplete_or_invalid_overrides_fail(self):
        for arm in ("bounded", "diagnostic"):
            with self.subTest(arm=arm):
                self.change("bounded", {"extra_reserved": 4})
                self.change(arm, {"exhaustion": "", "processed": 63}, os_name="windows",
                            host=3, sample=6, seg=64, touch="untouched")
                self.reject("incomplete drain")
        self.change("bounded", {"extra_reserved": 4})
        self.files["windows-3.csv"].pop()
        self.reject("expected 3888 rows, got 3887")

    def test_measurement_failed_rejects_complete_grid(self):
        self.derive("UNDECIDED", "measurement failed", "--measurement-failed")

    def test_timing_bounds(self):
        for wave, calls in (("dense", 266_240), ("sparse", 4096)):
            with self.subTest(wave=wave):
                self.change("production", {"total_ns": 99_999}, wave=wave)
                self.reject("longest_ns <= total_ns <= calls * longest_ns")
                self.change("bounded", {"total_ns": calls * 100_000 + 1}, wave=wave)
                self.reject("longest_ns <= total_ns <= calls * longest_ns")
                self.change("production", {"total_ns": 100_000}, wave=wave)
                self.change("bounded", {"total_ns": calls * 100_000}, wave=wave)
                self.derive("GO")

    def test_raw_file_set(self):
        del self.files["windows-3.csv"]
        self.reject("missing windows-3.csv")
        self.files["linux-4.csv"] = self.files["linux-1.csv"]
        self.reject("unexpected raw file")

    def test_bad_csv_and_grid(self):
        row = self.base["linux-1.csv"][1]
        for index, line, reason in (
            (0, HEADER + ",faults", "header mismatch"),
            (0, HEADER.rsplit(",", 1)[0], "header mismatch"),
            (0, HEADER.replace("size,touched", "touched,size"), "header mismatch"),
            (1, row + ",", "field count"),
            (1, row.rsplit(",", 1)[0], "field count"),
            (1, "", "field count"),
            (1, '"broken"x,' + row, "linux-1.csv:2"),
            (2, row, "duplicate row"),
        ):
            with self.subTest(line=line):
                self.files["linux-1.csv"][index] = line
                self.reject(reason)
        self.files["linux-1.csv"].append(row)
        self.reject("duplicate row")
        self.change("bounded-clean", {"touched": "untouched"})
        self.reject("duplicate row")

    def test_bad_identity_schedule_and_numbers(self):
        for field, bad, reason in (
            ("os", "windows", "host mismatch"), ("host", 2, "host mismatch"),
            ("arm", "other", "rotation"), ("sample", 0, "sample"), ("sample", 7, "sample"),
            ("order", 0, "order"), ("order", 7, "order"), ("order", 2, "rotation"),
            ("segments", 8, "grid"), ("size", 32, "grid"), ("wave", "none", "grid"),
            ("position", "other", "grid"), ("touched", "yes", "grid"), ("touched", "", "grid"),
            ("calls", 4096, "266240 calls"), ("longest_index", 266240, "longest_index"),
            ("longest_index", -1, "longest_index"), ("longest_ns", 0, "longest_ns"),
            ("total_ns", 0, "total_ns"), ("total_ns", "", "total_ns"), ("size", "016", "size"),
            ("longest_ns", "1_000", "longest_ns"), ("total_ns", " 7", "total_ns"),
            ("total_ns", "7.0", "total_ns"), ("total_ns", "+1", "total_ns"),
            ("total_ns", "\u0661", "total_ns"), ("total_ns", 2**128, "total_ns"),
        ):
            with self.subTest(field=field, bad=bad):
                self.change("production", {field: bad})
                self.reject(reason)
        self.change("production", {"order": 1}, sample=6)
        self.reject("rotation")
        for wave, pos in (("dense", "last"), ("sparse", "first")):
            self.change("bounded", {"calls": 266240}, wave=wave, pos=pos)
            self.reject("4096 calls")

    def test_build_identity(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                wrong = "bounded-clean" if arm == "production" else "production"
                self.change(arm, {"build": wrong})
                self.reject("wrong build")

    def test_clean_observers(self):
        for arm, field in product(ARMS[:4], ("processed", "exhaustion", "extra_reserved")):
            with self.subTest(arm=arm, field=field):
                self.change(arm, {field: "0"})
                self.reject("observer fields must be blank")

    def test_oracle_consistency(self):
        for arm, (field, value, reason) in product(("bounded", "diagnostic"), (
            ("processed", "", "processed"), ("processed", 3, "incomplete drain"),
            ("processed", 5, "exceeds backlog"), ("exhaustion", "", "incomplete drain"),
            ("exhaustion", 0, "exhaustion"), ("exhaustion", 266241, "exhaustion"),
            ("extra_reserved", "", "extra_reserved"), ("extra_reserved", -1, "extra_reserved"),
        )):
            with self.subTest(arm=arm, field=field, value=value):
                self.change(arm, {field: value})
                self.reject(reason)
        self.change("bounded", {"exhaustion": 63}, seg=64)
        self.reject("one segment per call")
        for pos in ("first", "last", "none"):
            self.change("diagnostic", {"exhaustion": 1 if pos == "first" else 2}, pos=pos)
            self.reject("first-call sweep")


if __name__ == "__main__":
    unittest.main()
