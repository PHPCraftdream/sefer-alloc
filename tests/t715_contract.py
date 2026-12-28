"""T715 end-to-end raw contract and gate rejection cases."""

import subprocess
import sys
import tempfile
import unittest
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DERIVE = ROOT / "scripts" / "t715_derive.py"
HEADER = ("os,host,arm,sample,order,segments,regime,touch,calls,longest_ns,longest_index,total_ns,"
          "published,processed,slices,first_sweep,exhaustion,extra_reserved,copy_segments,copy_records,"
          "copy_max_ns,ordinary_max_ns,nonsweep_max_ns,copy_calls,longest_kind,build")
FIELDS = HEADER.split(",")
ARMS = ("production", "bounded-clean", "control-a", "control-b", "bounded", "diagnostic")


def fixture():
    files = {f"{os_name}-{host}.csv": [HEADER]
             for os_name, host in product(("linux", "windows"), (1, 2, 3))}
    for sample in range(1, 7):
        for order, arm in enumerate(ARMS[sample - 1:] + ARMS[:sample - 1], 1):
            for segments, regime, touch in product((4, 16, 64), ("single", "copy"), ("touched", "untouched")):
                calls, longest, total = 40960, 100_000, 2_000_000
                if arm.startswith("control-"):
                    total = 4_000_000
                values = dict.fromkeys(FIELDS, "")
                values.update(os="", host="", arm=arm, sample=sample, order=order,
                              segments=segments, regime=regime, touch=touch, calls=calls,
                              longest_ns=longest, longest_index=sample - 1, total_ns=total,
                              build="bounded-clean" if arm in ("bounded-clean", "control-a", "control-b") else arm)
                if arm == "production":
                    values["build"] = "production-fast"
                published = segments * 260_000
                values["published"] = published
                if arm in ("bounded", "diagnostic"):
                    bounded = arm == "bounded"
                    copy = regime == "copy"
                    first = 13
                    slices = segments * (8 if bounded else 1)
                    values.update(processed=published, slices=slices, first_sweep=first,
                                  exhaustion=first + 64 * (slices - 1) if bounded else first,
                                  extra_reserved=2, longest_index=first,
                                  longest_kind="copy" if copy else "ordinary",
                                  copy_segments=segments if copy else 0,
                                  copy_records=published + 8 * segments if copy else 0,
                                  copy_max_ns=longest if copy else 0,
                                  ordinary_max_ns=(70_000 if bounded else 0) if copy else longest,
                                  nonsweep_max_ns=1000, copy_calls=(segments if bounded else 1) if copy else 0)
                for name in files:
                    os_name, host = name[:-4].split("-")
                    values["os"], values["host"] = os_name, host
                    files[name].append(",".join(str(values[field]) for field in FIELDS))
    return files


class Contract(unittest.TestCase):
    def setUp(self):
        self.files = fixture()

    def row(self, arm, seg=4, regime="copy", sample=1, host=1, os_name="linux", touch="touched"):
        lines = self.files[f"{os_name}-{host}.csv"]
        for index, line in enumerate(lines[1:], 1):
            values = line.split(",")
            if values[2] == arm and int(values[3]) == sample and int(values[5]) == seg and values[6:8] == [regime, touch]:
                return lines, index, values
        raise AssertionError("fixture row missing")

    def change(self, arm, updates, **coords):
        lines, index, values = self.row(arm, **coords)
        for field, value in updates.items():
            values[FIELDS.index(field)] = str(value)
        lines[index] = ",".join(values)

    def derive(self, expected, rejected=None, *options):
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            root = Path(temp)
            for name, lines in self.files.items():
                (root / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
            result = subprocess.run([sys.executable, "-I", str(DERIVE), str(root), *options],
                                    text=True, capture_output=True, check=False)
        self.setUp()
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 1 if rejected else 0, result.stdout[:500])
        self.assertEqual(result.stdout.splitlines()[-1], expected)
        if rejected:
            self.assertTrue(result.stdout.startswith("Rejected:"))
            self.assertIn(rejected, result.stdout)
        return result.stdout

    def reject(self, reason):
        self.derive("UNDECIDED", reason)

    def test_workflow_contract(self):
        workflow = (ROOT / ".github/workflows/t715_ingress.yml").read_text(encoding="utf-8")
        run_job = workflow.split("\n  run:\n", 1)[1].split("\n  aggregate:", 1)[0]
        # Match job indentation, not the download or measurement step timeout.
        timeouts = [int(line.split(":", 1)[1]) for line in run_job.splitlines()
                    if line.startswith("    timeout-minutes:")]
        self.assertEqual(len(timeouts), 1)
        self.assertLess(timeouts[0], 60)
        self.assertIn(f"echo '{HEADER}' > \"$OUT\"", workflow)
        self.assertIn("for touch in touched untouched; do", workflow)
        self.assertIn('"$exe" "$seg" "$regime" "$touch"', workflow)
        self.assertIn('"$seg,$regime,$touch,"*)', workflow)
        for stage, source in (("build", "needs.build.result"), ("run", "needs.run.result"),
                              ("download", "steps.raw_download.outcome")):
            status = stage.upper() + "_STATUS"
            self.assertIn(status + ": ${{ " + source + " }}", workflow)
            self.assertIn(f'{stage}=${status}', workflow)
        self.assertIn("--measurement-failed", workflow)
        self.assertIn("tee -a results/verdict.txt", workflow)

    def test_full_grid_and_strata(self):
        groups = self.derive("GO")
        for os_name, regime, touch in product(("linux", "windows"), ("single", "copy"), ("touched", "untouched")):
            self.assertEqual(groups.count(f"os={os_name} regime={regime} touch={touch}"), 1)
        self.assertEqual(groups.count("reservation n=54"), 8)
        for name, lines in self.files.items():
            self.assertEqual(len(lines) - 1, 432, name)

    def test_header_count_order_build_missing_and_mislabeled(self):
        self.change("production", {"calls": 40959})
        self.reject("expected 40960 calls")
        self.change("production", {"order": 2})
        self.reject("invalid arm rotation")
        self.change("bounded-clean", {"build": "bounded"})
        self.reject("wrong build for bounded-clean")
        self.files["linux-1.csv"].pop()
        self.reject("expected 432 rows")

    def test_oracles_and_pairing(self):
        for regime in ("single", "copy"):
            for arm in ARMS:
                with self.subTest(regime=regime, arm=arm):
                    self.change(arm, {"published": ""}, regime=regime)
                    self.reject("invalid integer for published")
                    updates = {"published": 1040001}
                    if arm in ("bounded", "diagnostic"):
                        updates["processed"] = 1040001
                        if regime == "copy":
                            updates["copy_records"] = 1040001
                    self.change(arm, updates, regime=regime)
                    self.reject("published count mismatch")
            for arm, field, value, reason in (
                ("production", "published", 959999, "out-of-range published"),
                ("control-b", "processed", 0, "must be blank"),
                ("bounded-clean", "copy_calls", 0, "must be blank"),
                ("bounded", "processed", 1, "reclaimed-record"),
                ("bounded", "slices", 3, "out-of-range slices"),
                ("bounded", "exhaustion", 6, "precedes final slice"),
                ("bounded", "exhaustion", 40960, "out-of-range exhaustion"),
                ("diagnostic", "exhaustion", 1, "unbounded drain"),
                ("diagnostic", "slices", 5, "out-of-range slices"),
                ("diagnostic", "extra_reserved", "", "invalid integer"),
                ("bounded", "longest_ns", 100001, "classified maximum"),
                ("diagnostic", "nonsweep_max_ns", 100001, "classified maximum"),
                ("bounded", "copy_calls", 1, "copy_calls mismatch"),
                ("diagnostic", "copy_calls", 4, "copy_calls mismatch"),
                ("bounded", "copy_segments", 5, "copy_segments mismatch"),
                ("diagnostic", "copy_records", 959999, "copy_records mismatch"),
                ("bounded", "copy_max_ns", "", "invalid integer"),
            ):
                with self.subTest(regime=regime, arm=arm, field=field, value=value):
                    self.change(arm, {field: value}, regime=regime)
                    self.reject(reason)
        self.change("bounded", {"copy_max_ns": 1}, regime="single")
        self.reject("copy_max_ns inconsistent")
        self.change("production", {"build": "production"})
        self.reject("wrong build")

    def test_attribution(self):
        self.change("bounded", {"ordinary_max_ns": 100000, "copy_records": 1040001})
        text = self.derive("GO")
        self.assertIn("peak=copy+ordinary longest_kind=copy longest_index=13", text)
        self.assertIn("ordinary_max_ns=0 nonsweep_max_ns=1000 peak=copy", text)
        self.assertEqual(text.count(" peak="), 864)

    def test_touch_and_physical_limits(self):
        for field, value, reason in (("touch", "", "outside grid"), ("touch", "cold", "outside grid"),
                                     ("touch", "untouched", "duplicate row"),
                                     ("published", 4 * (262144 - 8) + 1, "out-of-range published")):
            self.change("production", {field: value})
            self.reject(reason)
        for field in FIELDS[FIELDS.index("processed"):-1]:
            self.change("control-a", {field: 0}, touch="untouched")
            self.reject("must be blank")
        for field, value in (("slices", 31), ("slices", 33), ("first_sweep", 40960),
                             ("copy_records", 4 * 262144 + 1)):
            self.change("bounded", {field: value})
            self.reject("out-of-range " + field)
        self.change("bounded", {"exhaustion": 43})
        self.reject("precedes final slice")
        self.change("diagnostic", {"first_sweep": ""})
        self.reject("invalid integer for first_sweep")
        self.change("bounded", {"extra_reserved": 4}, touch="untouched", os_name="windows")
        self.assertIn("os=windows regime=copy touch=untouched\nreservation n=54 max_delta=2", self.derive("FAIL"))

    def test_original_bounded_slice_regression(self):
        self.change("bounded", {"slices": 8}, seg=4, regime="copy")
        self.reject("out-of-range slices")

    def test_original_unbounded_copy_index_regression(self):
        self.change("diagnostic", {"first_sweep": 0, "exhaustion": 0, "longest_index": 1,
                                   "longest_kind": "copy", "copy_max_ns": 100000,
                                   "ordinary_max_ns": 0, "nonsweep_max_ns": 1000},
                    seg=4, regime="copy")
        self.reject("longest_index outside sweep window")

    def test_impossible_peaks(self):
        for arm, updates, reason in (
            ("diagnostic", {"ordinary_max_ns": 1}, "ordinary_max_ns inconsistent"),
            ("bounded", {"ordinary_max_ns": 0}, "ordinary_max_ns inconsistent"),
            ("bounded", {"copy_max_ns": 0}, "copy_max_ns inconsistent"),
            ("bounded", {"nonsweep_max_ns": 0}, "nonsweep_max_ns inconsistent"),
            ("bounded", {"longest_kind": ""}, "longest_kind"),
            ("bounded", {"longest_kind": "ordinary"}, "longest_kind"),
            ("bounded", {"longest_index": 1997}, "endpoint"),
            ("bounded", {"longest_index": 12}, "outside sweep"),
            ("bounded", {"longest_index": 1998}, "outside sweep"),
            ("bounded", {"ordinary_max_ns": 100000, "longest_kind": "ordinary"}, "endpoint"),
            ("diagnostic", {"longest_index": 0}, "outside sweep"),
            ("diagnostic", {"longest_index": 14}, "outside sweep"),
            ("diagnostic", {"longest_index": 14, "nonsweep_max_ns": 100000}, "outside sweep"),
            ("bounded", {"total_ns": 100000}, "class maxima"),
        ):
            with self.subTest(arm=arm, updates=updates):
                self.change(arm, updates)
                self.reject(reason)
        for regime in ("single", "copy"):
            self.change("diagnostic", {"longest_index": 14}, regime=regime)
            self.reject("outside sweep")
            self.change("diagnostic", {"first_sweep": 40959, "exhaustion": 40959,
                                       "longest_index": 40959, "nonsweep_max_ns": 100000}, regime=regime)
            self.reject("first tied maximum")

    def test_first_winner_and_gaps(self):
        tied = dict(nonsweep_max_ns=100000, longest_kind="nonsweep")
        for regime in ("single", "copy"):
            self.change("diagnostic", dict(tied, longest_index=12), regime=regime)
            self.derive("GO")
            self.change("diagnostic", dict(tied, longest_index=14), regime=regime)
            self.reject("first tied maximum")
        self.change("diagnostic", {"nonsweep_max_ns": 100000})
        self.derive("GO")
        self.change("diagnostic", {"first_sweep": 0, "exhaustion": 0, "longest_index": 0})
        self.derive("GO")
        self.change("bounded", dict(tied, longest_index=14))
        self.derive("GO")
        for index in (13, 1997):
            self.change("bounded", dict(tied, longest_index=index))
            self.reject("endpoint")
        self.change("bounded", dict(tied, longest_index=14, ordinary_max_ns=100000))
        self.derive("GO")
        self.change("bounded", dict(tied, exhaustion=44, longest_index=14))
        self.reject("impossible for class counts")
        self.change("bounded", dict(tied, longest_index=1996))
        self.reject("first tied maximum")
        self.change("bounded", dict(tied, longest_index=1998, copy_max_ns=90000))
        self.derive("GO")
        self.change("bounded", dict(ordinary_max_ns=100000, longest_kind="ordinary", longest_index=1997))
        self.reject("first tied maximum")
        self.change("bounded", dict(ordinary_max_ns=100000, longest_kind="ordinary", longest_index=77))
        self.derive("GO")

    def test_reservation_and_control_growth(self):
        for regime in ("single", "copy"):
            self.change("bounded", {"extra_reserved": 3}, regime=regime)
            self.assertIn("reservation n=54 max_delta=1 limit=1 PASS", self.derive("GO"))
            self.change("bounded", {"extra_reserved": 4}, regime=regime)
            self.assertIn("reservation n=54 max_delta=2 limit=1 FAIL", self.derive("FAIL"))
        for host, sample in product((1, 2, 3), range(1, 7)):
            self.change("control-b", {"longest_ns": 200000}, host=host, sample=sample, seg=64)
        self.assertIn("control_growth n=18 median=2 limit=3/2 FAIL", self.derive("UNDECIDED"))

    def test_each_gate_failure(self):
        self.change("bounded-clean", {"longest_ns": 1_000_001}, sample=1, seg=4)
        self.assertIn("absolute n=", self.derive("GO"))
        self.setUp()
        for sample in range(1, 7):
            self.change("bounded-clean", {"longest_ns": 1_000_001}, sample=sample, seg=4)
        self.assertIn("absolute n=9 max_cell_median_ns=1000001 limit=1000000 FAIL", self.derive("FAIL"))
        self.setUp()
        for host, sample in product((1, 2, 3), range(1, 7)):
            self.change("bounded-clean", {"longest_ns": 200_000}, host=host, sample=sample, seg=64)
        self.assertIn("growth n=18 median=2", self.derive("FAIL"))
        self.setUp()
        for host, sample, seg, regime in product((1, 2, 3), range(1, 7), (4, 16, 64), ("single", "copy")):
            self.change("bounded-clean", {"total_ns": 3_000_000}, host=host, sample=sample,
                        seg=seg, regime=regime)
        self.assertIn("total n=54 median=3/2", self.derive("FAIL"))
        for host, sample, seg, regime in product((1, 2, 3), range(1, 7), (4, 16, 64), ("single", "copy")):
            self.change("control-a", {"total_ns": 10_000_000}, host=host, sample=sample,
                        seg=seg, regime=regime)
        self.assertIn("control_total n=54 median=5/2 limit=21/20 FAIL", self.derive("UNDECIDED"))

    def test_measurement_failure_and_cli(self):
        self.derive("UNDECIDED", "measurement failed", "--measurement-failed")


if __name__ == "__main__":
    unittest.main()
