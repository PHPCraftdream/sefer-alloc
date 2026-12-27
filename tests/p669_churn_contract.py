#!/usr/bin/env python3
"""P669 churn pipeline contract tests (Python stdlib only, no cargo).

Covers the contract of the p669 churn measurement pipeline without
building or running any Rust code:
- the workflow schedule (.github/workflows/p669_churn.yml): the
  aggregate job checks out the repo, runs THESE contract tests as a
  separate step, and only then runs derive.py (twice, second time with
  --check);
- the example shape (examples/p669_churn.rs): CLI `p669_churn <cell>
  <stream>`, headerless CSV output columns, cell geometries
  (short 1024, churn 16x4x1024 = 65536, control/pending 16384),
  direct #[global_allocator] use, pending remote-free BEFORE the loop
  and control free AFTER it;
- prereg thresholds via the source contract: docs/perf/
  P669_CHURN_PREREG.md must agree with docs/perf/p669_churn/derive.py
  (1.10 follow-up ratio, short/churn diag claims == joined workers,
  keeps >= 2 / keeps == 0, 16384/1024/65536 block counts, hashes
  within OS only, common run SHA and run id, --check comparing saved
  CSV and Markdown);
- CI wiring: the always-on docs-consistency action runs THIS file via
  `python -B`, and the diagnostic arms build WITHOUT alloc-stats;
- the example's 32-block remote Large batch geometry;
- the actual derive.py CLI against synthetic temporary 6-host logs
  (Linux-1..3, Windows-1..3): the valid case passes, duplicate rows
  are rejected, an inactive oracle is rejected, and tampered saved
  outputs are rejected by --check.

Run: python tests/p669_churn_contract.py
"""

import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DERIVE = os.path.join(ROOT, "docs", "perf", "p669_churn", "derive.py")
PREREG = os.path.join(ROOT, "docs", "perf", "P669_CHURN_PREREG.md")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "p669_churn.yml")
ACTION = os.path.join(ROOT, ".github", "actions", "ci-docs-consistency",
                      "action.yml")
EXAMPLE = os.path.join(ROOT, "examples", "p669_churn.rs")

SPEC = importlib.util.spec_from_file_location("p669_derive", DERIVE)
derive = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(derive)

TIMED_ARMS = ("production", "production-fast", "mi")
DIAG_ARMS = ("diag-production", "diag-production-fast")
CELLS = ("short", "churn", "control", "pending")
STREAMS = (0, 1, 2)
HOSTS = ["%s-%d" % (s, n) for s in ("Linux", "Windows") for n in (1, 2, 3)]
RUN_SHA = "a" * 64
RUN_ID = "p669-run-42"

COUNTERS = {  # rep-0 diag claims/keeps per cell (task #674 round 3)
    "short": (1, 0),            # claims must EXACTLY equal joined workers (1)
    "churn": (64, 0),           # claims must EXACTLY equal joined workers (64)
    "pending": (5, 3),          # claims recorded, NOT judged; keeps >= 2
    "control": (9, 0),          # claims recorded, NOT judged; keeps == 0
}


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def block_count(cell, workers):
    return {"short": 1024, "churn": 65536, "control": 16384,
            "pending": 16384}[cell]


def write_logs(tmp):
    """Synthetic valid 6-host dataset: exactly Linux-1..3, Windows-1..3."""
    logdir = os.path.join(tmp, "logs")
    os.makedirs(logdir)
    for host in HOSTS:
        system = host.rsplit("-", 1)[0]
        metas = {"sha": RUN_SHA, "run": RUN_ID, "attempt": "1",
                 "cpu": "Synthetic CPU %s" % system}
        for arm in TIMED_ARMS + DIAG_ARMS:
            metas[arm] = sha(system + arm)  # identical WITHIN each OS
        with open(os.path.join(logdir, host + ".meta"), "w",
                  encoding="utf-8") as fh:
            for k, v in metas.items():
                fh.write("%s=%s\n" % (k, v))
        lines = []
        for arm in DIAG_ARMS:  # rep 0: untimed, counters live here
            for cell in CELLS:
                for stream in STREAMS:
                    p, k = COUNTERS[cell]
                    workers = 64 if cell == "churn" else 1
                    lines.append("0,%s,%s,%d,%d,%d,0,0,%d,%d"
                                 % (arm, cell, stream, workers,
                                    block_count(cell, workers), p, k))
        for rep in range(1, 10):  # reps 1..9: timed, clean counters
            for arm in TIMED_ARMS:
                for cell in CELLS:
                    workers = 64 if cell == "churn" else 1
                    blocks = block_count(cell, workers)
                    for stream in STREAMS:
                        lines.append("%d,%s,%s,%d,%d,%d,%d,%d,0,0"
                                     % (rep, arm, cell, stream, workers,
                                        blocks, 1000 + rep * 7 + stream,
                                        500 + rep * 3 + stream))
        with open(os.path.join(logdir, host + ".csv"), "w",
                  encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    return logdir


def run_derive(logdir, csv_path, md_path, extra=()):
    return subprocess.run(
        [sys.executable, DERIVE, "--logs", logdir, "--csv", csv_path,
         "--md", md_path] + list(extra),
        capture_output=True, text=True)


class TestWorkflowSchedule(unittest.TestCase):
    """The aggregate job: checkout -> contract tests -> derive -> --check."""

    def setUp(self):
        self.text = read(WORKFLOW)

    def aggregate_body(self):
        m = re.search(r"^  aggregate:\n((?:    .*\n|$\n?)+)", self.text,
                      re.M)
        self.assertIsNotNone(m, "aggregate job missing")
        return m.group(1)

    def test_aggregate_needs_run(self):
        self.assertRegex(self.aggregate_body(), r"needs:\s*run")

    def test_order_checkout_tests_derive(self):
        body = self.aggregate_body()
        checkout = body.find("actions/checkout")
        tests = body.find("p669_churn_contract.py")
        derive_step = body.find("derive.py")
        for pos, what in ((checkout, "checkout"), (tests, "contract tests"),
                          (derive_step, "derive.py")):
            self.assertGreater(pos, -1, "%s step missing" % what)
        self.assertLess(checkout, tests, "tests must run after checkout")
        self.assertLess(tests, derive_step, "derive must run after tests")

    def test_tests_run_as_separate_named_step(self):
        body = self.aggregate_body()
        m = re.search(r"- name: .*\n\s*run: .*p669_churn_contract\.py",
                      body)
        self.assertIsNotNone(m, "contract tests must be a named step "
                                "invoking tests/p669_churn_contract.py")

    def test_derive_and_check_invocations(self):
        body = self.aggregate_body()
        self.assertRegex(body, r"derive\.py --logs logs --csv summary\.csv"
                               r" --md digest\.md\s*\n")
        self.assertRegex(body, r"derive\.py --logs logs --csv summary\.csv"
                               r" --md digest\.md --check")

    def test_outputs_uploaded(self):
        body = self.aggregate_body()
        self.assertIn("p669-summary", body)
        self.assertIn("summary.csv", body)
        self.assertIn("digest.md", body)

    def test_dispatch_only_trigger(self):
        self.assertRegex(self.text, r"(?m)^on:\r?\n  workflow_dispatch:\r?\n")
        self.assertIsNone(re.search(r"^\s+(push|pull_request|schedule):",
                                    self.text, re.M),
                          "workflow must be dispatch-only")

    def test_both_os_matrices(self):
        self.assertGreaterEqual(self.text.count("ubuntu-latest"), 2,
                                "build and run jobs both need Linux")
        self.assertGreaterEqual(self.text.count("windows-latest"), 2,
                                "build and run jobs both need Windows")
        self.assertIn("os: [ubuntu-latest, windows-latest]", self.text)

    def test_arm_matrix_in_run_job(self):
        # rep 0 diagnostics: diag arms only, all four cells, streams 0..2
        self.assertIn("for arm in diag-production diag-production-fast",
                      self.text)
        # timed reps 1..9: the three timed arms rotate by rep+host
        self.assertIn("TIMED_ARMS=(production production-fast mi)",
                      self.text)
        self.assertIn("TIMED_ARMS[((rep + HOST + i) % 3)]", self.text)
        # diag binaries built with the internals features, WITHOUT
        # alloc-stats (diagnostic builds must not carry alloc-stats)
        self.assertIn('build diag-production "production internals '
                      'bench-internals"', self.text)
        self.assertIn('build diag-production-fast "production-fast '
                      'internals bench-internals"', self.text)
        self.assertNotIn('alloc-stats', self.text)

    def test_always_on_ci_wiring(self):
        # the always-on docs-consistency CI action runs THIS contract
        # file as a python step, near the other test steps
        action = read(ACTION)
        self.assertIn("python -B tests/p669_churn_contract.py", action)
        node_tests = action.find("node --test")
        py_tests = action.find("python -B tests/p669_churn_contract.py")
        self.assertGreater(node_tests, -1)
        self.assertGreater(py_tests, node_tests,
                           "python contract step must sit near the node "
                           "test steps in the docs-consistency action")
        step = re.search(
            r"- run: python -B tests/p669_churn_contract\.py\n"
            r"\s+shell: bash\n", action)
        self.assertIsNotNone(step,
                             "python contract step must set shell: bash")

    def test_sample_validates_diag_claims(self):
        # task #674 round 3: sample() validates short/churn diagnostic
        # claims against the joined worker count (1/64) via a bash CSV
        # field read BEFORE appending the row
        self.assertIn("claims_f=$(printf '%s' \"$line\" | cut -d, -f8)",
                      self.text)
        self.assertIn("BAD CLAIMS", self.text)
        self.assertIn("want=64", self.text)


class TestExampleShape(unittest.TestCase):
    """examples/p669_churn.rs: CLI, output columns, cell geometry."""

    def setUp(self):
        self.text = read(EXAMPLE)

    def test_cli_cell_stream(self):
        self.assertRegex(self.text, r"p669_churn <cell> <stream>")

    def test_output_columns(self):
        self.assertIn("arm,cell,stream,workers,blocks,wall_ns,work_ns,"
                      "claims,keeps", self.text)
        self.assertNotIn("primordial,keeps", self.text)

    def test_global_allocator_direct(self):
        # Three allocator declarations, never more than one in one build:
        # SeferAlloc (default), the #693B primordial-THP measurement arm
        # (pinned in detail by tests/p693b_contract.py), and mimalloc.
        self.assertEqual(self.text.count("#[cfg_attr(not(p664_measurement), global_allocator)]"), 3)
        # the default Sefer static must exclude BOTH other arms' cfgs
        self.assertTrue(re.search(
            r"#\[cfg\(not\(any\(\s*rp2_mimalloc,\s*"
            r"p693b_primordial_thp,\s*"
            r'all\(p664_measurement, feature = "production"\)\s*\)\)\)',
            self.text), "the default static gate must exclude "
            "rp2_mimalloc and p693b_primordial_thp")
        self.assertIn("#[cfg(rp2_mimalloc)]", self.text)
        self.assertIn("GLOBAL.alloc(layout(size))", self.text)

    def test_cell_geometries(self):
        self.assertIn("const LIVE_SHORT: usize = 1024;", self.text)
        self.assertIn("const LIVE_OWNER: usize = 16384;", self.text)
        self.assertIn("const CHURN_WORKERS: usize = 4;", self.text)
        self.assertIn("const WAVES_CHURN: usize = 16;", self.text)

    def test_pending_frees_before_loop_control_after(self):
        pending = self.text.find('if cell == "pending" {')
        control = self.text.find('if cell == "control" {')
        loop = self.text.find("for i in 0..count")
        self.assertGreater(loop, -1, "small alloc/free loop missing")
        self.assertGreater(pending, -1)
        self.assertGreater(control, -1)
        self.assertLess(pending, loop,
                        "pending remote-free must precede the loop")
        self.assertGreater(control, loop,
                           "control remote-free must follow the loop")

    def test_large_count_geometry(self):
        # the remote Large batch is 32 simultaneous 5 MiB blocks via
        # LARGE_COUNT; the free join runs twice (pending before, control
        # after)
        self.assertIn('from_fn::<_, LARGE_COUNT, _>', self.text)
        self.assertEqual(self.text.count('large.into_iter().for_each(give)'),
                         2)

    def test_example_registered_in_cargo(self):
        cargo = read(os.path.join(ROOT, "Cargo.toml"))
        self.assertIn('name = "p669_churn"', cargo,
                      "p669_churn must be a registered [[example]] target")

    def test_large_count_const(self):
        self.assertIn("const LARGE_COUNT: usize = 32;", self.text)

    def test_counter_apis_used(self):
        # task #674 round 3: claims come from BOTH existing registry
        # counter APIs, and the bound-owner ingress/keep pass counter.
        # Inspect the executable source only: strip `//!` inner docs.
        code = "\n".join(ln for ln in self.text.splitlines()
                         if not ln.lstrip().startswith("//!"))
        self.assertIn("HeapRegistry::dbg_registry_claim_sources", code)
        self.assertIn("HeapRegistry::dbg_registry_free_set_claims", code)
        self.assertIn("dbg_current_ingress_keep_passes", code)
        # successful worker increment AFTER the join
        join = code.find("h.join()")
        increment = code.find("workers += 1")
        self.assertGreater(join, -1, "worker join missing")
        self.assertGreater(increment, join,
                           "workers must be incremented after the join")
        # claims delta subtraction around the waves
        self.assertIn("claim_counter() - claims_before", code)
        # the claims == workers assertion must be DIAG-ONLY and scoped to
        # short/churn: match the exact guard and its body (clean builds
        # report claims 0 and never assert)
        self.assertRegex(
            code,
            r'if arm\(\)\.starts_with\("diag-"\) && '
            r'matches!\(cell\.as_str\(\), "short" \| "churn"\) '
            r'\{[^{}]*assert_eq!\(claims, workers')

    def test_no_primordial_slow_counter(self):
        """Task #674 round 3 cleanup: the obsolete primordial slow-path
        counter identifiers must be fully retired."""
        impl = read(os.path.join(
            ROOT, "crates", "core", "sefer-alloc-core", "src",
            "alloc_core", "alloc_core", "alloc_core_impl.rs"))
        self.assertNotIn("diag_primordial_slow_free", impl,
                         "obsolete diag_primordial_slow_free identifier "
                         "must be absent from alloc_core_impl.rs")
        own_base = read(os.path.join(
            ROOT, "crates", "core", "sefer-registry", "src", "registry",
            "heap_core", "free", "dealloc_own_base.rs"))
        self.assertNotIn("note_primordial_slow_free", own_base,
                         "obsolete note_primordial_slow_free identifier "
                         "must be absent from dealloc_own_base.rs")
        diag = read(os.path.join(
            ROOT, "src", "global", "sefer_alloc", "current_heap_diag.rs"))
        self.assertNotIn("dbg_current_slow_path_counters", diag,
                         "old dbg_current_slow_path_counters API must be "
                         "absent from current_heap_diag.rs")
        old_test = read(os.path.join(
            ROOT, "tests", "slow_path_diag_counters.rs"))
        self.assertNotIn("primordial_local_slow_free_bumps_the_counter",
                         old_test,
                         "old test name must be absent from "
                         "slow_path_diag_counters.rs")
        self.assertNotIn("dbg_current_slow_path_counters", old_test,
                         "old counter API / test name must be absent from "
                         "slow_path_diag_counters.rs")


class TestPreregSourceContract(unittest.TestCase):
    """Prereg text must agree with derive.py's enforced contract."""

    def setUp(self):
        self.prereg = read(PREREG)
        self.src = read(DERIVE)

    def test_followup_ratio(self):
        self.assertEqual(derive.FOLLOWUP_RATIO, 1.10)
        self.assertIn("1.10", self.prereg)

    def test_block_counts(self):
        self.assertIn("16384", self.prereg)     # control/pending
        self.assertIn("65536", self.prereg)     # churn
        self.assertIn("1024", self.prereg)      # short
        self.assertIn("16384", self.src)
        self.assertIn("rec[\"workers\"] * 1024", self.src)
        # churn: 64 workers x 1024 = 65536

    def test_worker_counts(self):
        self.assertIn("64", self.prereg)  # churn: 16 waves x 4 workers

    def test_activation_oracles(self):
        # short/churn diag: claims must EXACTLY equal the joined worker
        # count (1/64) — no percentage threshold anymore
        self.assertIn('rec["claims"] != rec["workers"]', self.src)
        self.assertNotIn("0.95", self.src)
        # timed (clean) rows: claims and keeps both 0
        self.assertIn('rec["claims"] != 0 or rec["keeps"] != 0', self.src)
        # pending/control oracles unchanged; their claims are recorded,
        # never judged (no claims threshold on those cells)
        self.assertIn("keeps >= 2", self.prereg)
        self.assertIn("keeps == 0", self.prereg)

    def test_column_renamed_to_claims(self):
        self.assertIn("claims", derive.COLS)
        self.assertNotIn("primordial", derive.COLS)
        self.assertNotIn("primordial", self.src)

    def test_bank_lane_cited_as_not_a_defect(self):
        self.assertIn("primordial_free_takes_the_bank_lane", self.prereg)
        self.assertIsNotNone(
            re.search(r"not a defect", self.prereg, re.I),
            "prereg must state the bank-lane behavior is not a defect")

    def test_followup_on_all_three_hosts_of_os(self):
        # derive.py flags only when the per-host flag holds on all 3
        # hosts of the OS (all() over the OS's host list).
        self.assertIn("all(per_host[h][7]", self.src)
        self.assertIn("all 3 hosts", self.prereg)

    def test_hash_scope_within_os_only(self):
        self.assertIn("WITHIN each OS only", self.src)
        self.assertIn("WITHIN each OS", self.prereg)
        self.assertNotIn("byte-identical binaries across all 6 hosts",
                         self.prereg)

    def test_common_sha_and_run_id_all_hosts(self):
        self.assertIn("same run SHA", self.prereg)
        self.assertIn("run id", self.prereg)
        # run id common to all hosts appears in the synthetic dataset
        self.assertIn("run", derive.META_KEYS)

    def test_diag_rows_untimed_zero(self):
        self.assertIn('rec["wall_ns"] != 0', self.src)
        self.assertIn("wall_ns=0, work_ns=0", self.prereg)
    def test_check_compares_saved_csv_and_md(self):
        self.assertIn('args.csv, csv_text, "csv"', self.src)
        self.assertIn('args.md, md_text, "md"', self.src)
        self.assertIn("saved CSV and Markdown", self.prereg)
        self.assertNotIn("derives twice", self.prereg)

    def test_keeps_and_geometry_wording_normalized(self):
        # wording checks on WHITESPACE-NORMALIZED text so line wrapping
        # cannot hide a phrase
        flat = " ".join(self.prereg.split())
        self.assertIn("distinct ordinary", flat)
        self.assertIn("never slots", flat)
        self.assertIn("32 simultaneous", flat)


class TestDeriveCli(unittest.TestCase):
    """derive.py end-to-end on synthetic temporary 6-host logs."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="p669_contract_")
        self.logdir = write_logs(self.tmp)
        self.csv = os.path.join(self.tmp, "summary.csv")
        self.md = os.path.join(self.tmp, "digest.md")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_valid_case(self):
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue(os.path.isfile(self.csv))
        self.assertTrue(os.path.isfile(self.md))
        text = read(self.csv)
        lines = text.strip().split("\n")
        self.assertEqual(lines[0], "system,host,cpu,axis,cell,arm,stream,"
                                   "ratio,followup")
        self.assertIn("pending/control", text)
        self.assertNotIn(",yes", text)  # ratios of 1.0: no follow-up
        digest = read(self.md)
        self.assertIn("NO FOLLOW-UP", digest)
        self.assertIn(RUN_SHA, digest)
        # generated labels: the counter table surfaces the RECORDED
        # pending/control claims values (5/3 and 9/0) — judged nowhere
        self.assertIn("| 5 | 3 |", digest)
        self.assertIn("| 9 | 0 |", digest)
        self.assertNotIn("primordial", digest)  # column renamed to claims
        # keeps wording survives line wrapping (whitespace-normalized)
        flat_digest = " ".join(digest.split())
        self.assertIn("distinct ordinary", flat_digest)
        self.assertIn("never slots", flat_digest)
        # --check against the freshly written saved outputs passes
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("check OK", res.stdout)

    def test_duplicate_row_rejected(self):
        host_csv = os.path.join(self.logdir, "Linux-1.csv")
        lines = read(host_csv).strip().split("\n")
        lines.append(lines[0])  # duplicate rep-0 diag row (same key+rep)
        with open(host_csv, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("REJECTED", res.stderr)

    def test_duplicate_meta_key_rejected(self):
        meta = os.path.join(self.logdir, "Windows-2.meta")
        with open(meta, "a", encoding="utf-8") as fh:
            fh.write("cpu=again\n")
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("REJECTED", res.stderr)

    def _set_run_id(self, host, run_id):
        meta = os.path.join(self.logdir, host + ".meta")
        lines = read(meta).strip().split("\n")
        out = [ln if not ln.startswith("run=") else "run=" + run_id
               for ln in lines]
        with open(meta, "w", encoding="utf-8") as fh:
            fh.write("\n".join(out) + "\n")

    def test_mixed_run_id_rejected(self):
        self._set_run_id("Windows-3", RUN_ID.replace("42", "43"))
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("run id", res.stderr)

    def test_empty_run_id_rejected(self):
        self._set_run_id("Linux-2", "")
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("run id", res.stderr)

    def test_followup_flags_linux_only(self):
        """Doubling production's short-cell wall_ns on ALL Linux hosts
        (only) must flag 'wall short/production' for Linux and nothing
        else; Windows stays NO FOLLOW-UP."""
        for host in [h for h in HOSTS if h.startswith("Linux-")]:
            path = os.path.join(self.logdir, host + ".csv")
            lines = read(path).strip().split("\n")
            out = []
            for ln in lines:
                f = ln.split(",")
                if f[0] != "0" and f[1] == "production" and f[2] == "short":
                    f[6] = str(int(f[6]) * 2)
                    ln = ",".join(f)
                out.append(ln)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(out) + "\n")
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 0, res.stderr)
        rows = [ln for ln in read(self.csv).strip().split("\n")[1:]
                if ln.endswith(",yes")]
        self.assertEqual(len(rows), 9, "exactly 3 Linux hosts x 3 streams")
        for ln in rows:
            f = ln.split(",")
            self.assertEqual(f[0], "Linux")
            self.assertEqual((f[3], f[4], f[5]), ("wall", "short",
                                                  "production"))
        digest = read(self.md)
        self.assertIn("MERITS FOLLOW-UP: wall short/production", digest)
        # the Windows verdict section stays clean
        sections = digest.split("## Windows", 1)[1].split("## Linux-", 1)
        self.assertNotIn("MERITS FOLLOW-UP", sections[0])

    def test_inactive_oracle_pending(self):
        self._mutate_diag("pending", (0, 1))  # keeps 1 < 2
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("inactive", res.stderr)

    def test_short_diag_claims_zero_rejected(self):
        self._mutate_diag("short", (0, 0))  # 0 claims vs expected 1
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("REJECTED", res.stderr)

    def test_churn_diag_claims_63_rejected(self):
        self._mutate_diag("churn", (63, 0))  # 63 claims vs expected 64
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("REJECTED", res.stderr)

    def test_churn_diag_claims_overcount_rejected(self):
        self._mutate_diag("churn", (65, 0))  # claims above joined workers
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("REJECTED", res.stderr)

    def test_pending_control_claims_recorded_not_judged(self):
        # arbitrary recorded claims values on pending/control are
        # accepted (only keeps is judged there)
        self._mutate_diag("pending", (12345, 3))
        self._mutate_diag("control", (6789, 0))
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_control_diag_keeps_rejected(self):
        self._mutate_diag("control", (0, 2))  # control keeps must be 0
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("REJECTED", res.stderr)

    def _mutate_diag(self, cell, new_counters):
        """Set the (claims, keeps) of one diag cell on every host."""
        for host in HOSTS:
            path = os.path.join(self.logdir, host + ".csv")
            lines = read(path).strip().split("\n")
            out = []
            for ln in lines:
                f = ln.split(",")
                if f[0] == "0" and f[2] == cell:
                    f[8], f[9] = str(new_counters[0]), str(new_counters[1])
                    ln = ",".join(f)
                out.append(ln)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(out) + "\n")

    def test_check_rejects_tampered_csv(self):
        self._prime_saved_outputs()
        with open(self.csv, "a", encoding="utf-8") as fh:
            fh.write("Linux,Linux-1,cpu,wall,short,production,0,1.000000,"
                     "no\n")
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 2)
        self.assertIn("csv", res.stderr)

    def test_check_rejects_tampered_md(self):
        self._prime_saved_outputs()
        text = read(self.md).replace("NO FOLLOW-UP", "TAMPERED", 1)
        with open(self.md, "w", encoding="utf-8") as fh:
            fh.write(text)
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 2)
        self.assertIn("md", res.stderr)

    def test_check_rejects_missing_saved_output(self):
        self._prime_saved_outputs()
        os.remove(self.md)
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 2)
        self.assertIn("missing", res.stderr)

    def test_check_writes_nothing(self):
        self._prime_saved_outputs()
        before_csv, before_md = read(self.csv), read(self.md)
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 0)
        self.assertEqual(read(self.csv), before_csv)
        self.assertEqual(read(self.md), before_md)

    def _prime_saved_outputs(self):
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
