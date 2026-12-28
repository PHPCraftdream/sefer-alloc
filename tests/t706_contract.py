"""End-to-end T706 raw contract (bounded ingress slices)."""

import subprocess
import sys
import tempfile
import unittest
from itertools import product
from pathlib import Path

DERIVE = Path(__file__).resolve().parents[1] / "scripts" / "t706_derive.py"
HEADER = (
    "os,host,arm,sample,order,segments,wave,position,size,touched,calls,"
    "longest_ns,longest_index,total_ns,published,processed,slices,exhaustion,"
    "extra_reserved,build"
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
                calls = 4096 + 128 * 64
                if wave == "dense" and pos in ("first", "last"):
                    calls += 4_194_304 // size
                longest = 100_000
                if arm == "production" and seg == 64:
                    longest = 600_000
                total = 4_000_000 if arm.startswith("control-") else 2_000_000
                observers = ("", "", "", "", "")
                if arm in ("bounded", "diagnostic"):
                    decoy_groups = seg if pos == "none" else seg - 1
                    sparse_per = (4096 + seg - 1) // seg
                    matching = 0 if pos == "none" else (4_194_304 // size if wave == "dense" else sparse_per)
                    decoys = decoy_groups * (4_194_304 // 256 if wave == "dense" else sparse_per)
                    published = matching + decoys
                    if arm == "bounded":
                        slices = 8 * seg
                        exhaustion = calls if pos == "first" else seg
                        observers = (published, published, slices, exhaustion, 2)
                    else:
                        observers = (published, published, "", calls if pos == "first" else 1, 2)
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
        self.assertIn("control_growth", result.stdout)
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

    def test_slice_oracles(self):
        self.change("bounded", {"processed": 999}, seg=4)
        self.reject("bounded reclaimed-record count mismatch")
        self.change("bounded", {"published": 0}, seg=4)
        self.reject("noncanonical or out-of-range published")
        self.change("diagnostic", {"processed": 999}, seg=4)
        self.reject("diagnostic reclaimed-record count mismatch")
        self.change("bounded", {"slices": 3}, seg=4)
        self.reject("noncanonical or out-of-range slices")
        self.change("bounded", {"exhaustion": 3, "slices": 32}, seg=4)
        self.reject("bounded exhaustion violates one segment per call")
        # Exhaustion is the call on which the backlog ended, not a count of
        # trailing empty slices; it may precede the final slice count.
        self.change("bounded", {"exhaustion": 4, "slices": 8}, seg=4)
        self.derive("GO")
        self.change("diagnostic", {"exhaustion": 1}, seg=4, pos="first")
        self.reject("diagnostic exhaustion contradicts first-call sweep")
        self.change("diagnostic", {"slices": 4}, seg=4)
        self.reject("diagnostic slices must be blank")
        self.change("diagnostic", {"processed": 4}, seg=4)
        self.reject("diagnostic reclaimed-record count mismatch")
        # Clean arms must leave every observer field blank.
        self.change("bounded-clean", {"slices": 8}, seg=4)
        self.reject("bounded-clean observer fields must be blank")

    def test_equal_call_formula_all_positions(self):
        for wave, pos, size, seg in product(("dense", "sparse"), ("first", "last", "none"),
                                             (16, 64, 1024), (4, 16, 64)):
            calls = 4096 + 128 * 64
            if wave == "dense" and pos in ("first", "last"):
                calls += 4_194_304 // size
            self.change("production", {"calls": calls - 1}, wave=wave, pos=pos, size=size, seg=seg)
            self.reject(f"expected {calls} calls")

    def test_paired_published_oracle(self):
        self.change("bounded", {"published": 17, "processed": 17}, seg=4)
        self.reject("bounded/diagnostic published count mismatch")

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
        self.assertEqual(groups[FIRST]["growth"], "n=72 median=2 limit=3/2 FAIL")
        self.assertEqual(groups[FIRST]["control_growth"], "n=72 median=1 limit=3/2 PASS")
        changed = {"os=linux size=16 position=first"}
        for line, gates in groups.items():
            for name, details in gates.items():
                if name.endswith("_inputs"):
                    continue
                failed = details.endswith(" FAIL")
                self.assertEqual(failed, name == "growth" and line in changed,
                                 (line, name, details))

    def test_control_noise_alone(self):
        for pair in PAIRS:
            self.change("control-a", {"longest_ns": 180_000}, *pair, seg=4)
            self.change("control-a", {"longest_ns": 200_000}, *pair, seg=64)
            self.change("control-b", {"longest_ns": 110_000}, *pair, seg=4)
            self.change("control-b", {"longest_ns": 99_000}, *pair, seg=64)
        groups = self.derive("GO")
        for line, gates in groups.items():
            for name, details in gates.items():
                if name.endswith("_inputs"):
                    continue
                self.assertFalse(details.endswith(" FAIL"), (line, name, details))

    def test_measurement_failed_flag(self):
        self.derive("UNDECIDED", "measurement failed", "--measurement-failed")

    def test_missing_row_rejected(self):
        lines = self.files["linux-1.csv"]
        del lines[5]
        self.reject("expected 3888 rows")


if __name__ == "__main__":
    unittest.main()
