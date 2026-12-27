#!/usr/bin/env python3
"""P693B contract tests (Python stdlib only, no cargo).

Pins the #693B timed primordial-THP series end to end without building
or running any Rust code:
- the workflow (.github/workflows/p669_churn.yml): the p693b dispatch
  input gates ONLY the three new jobs; the original default and p693
  paths keep their exact gating; the run job spawns ONE FRESH PROCESS
  per sample, rotates the three arms per repetition, validates the
  echoed arm label AND the mech readback line per sample (BAD
  SAMPLE/BAD MECH), records thp_enabled + per-arm sha256 per host, and
  the aggregate job checks out, runs THESE tests, then derive.py twice
  (second time --check);
- the example (examples/p669_churn.rs + examples/p669_churn/p693b.rs):
  the p693b mode exists, is Linux-only, runs the IDENTICAL short-cell
  workload through the shared p693_* phase wrappers with no per-arm
  branching, reports the full field set (wall_ns, thread_ns, four
  per-phase minor-fault fields, rss_end_kib, rss_peak_kib), fails the
  sample on any readback contradiction (Sefer: published flag must
  equal the compiled cfg; mi: mi_version > 0), and the three
  #[global_allocator] statics stay mutually exclusive with exactly one
  .primordial_huge_page(true);
- the readback API (crates/core/.../bootstrap.rs + src/global/
  sefer_alloc/core.rs): a plain atomic-load reader of the published
  flag (no unsafe, no raw-pointer metadata access), production-visible;
- the checked script (docs/perf/p693b/derive.py): end-to-end on
  synthetic 3-host logs - valid case, --check, tampered saved outputs,
  mech/arm mismatch, incomplete or duplicated data, identity drift,
  and the printed-arithmetic self-assertion (a mutated build_csv is
  rejected by verify());
- prereg agreement (docs/perf/P693B_PREREG.md): mech strings, 1.10,
  4096 KiB, 9 repeats, 3 hosts, rotation, fresh process, verdict
  classes - written before any run;
- CI wiring: the always-on docs-consistency action runs THIS file via
  `python -B`.

Run: python -B tests/p693b_contract.py
"""

import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DERIVE = os.path.join(ROOT, "docs", "perf", "p693b", "derive.py")
PREREG = os.path.join(ROOT, "docs", "perf", "P693B_PREREG.md")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "p669_churn.yml")
ACTION = os.path.join(ROOT, ".github", "actions", "ci-docs-consistency",
                      "action.yml")
EXAMPLE = os.path.join(ROOT, "examples", "p669_churn.rs")
P693B = os.path.join(ROOT, "examples", "p669_churn", "p693b.rs")
BOOTSTRAP = os.path.join(ROOT, "crates", "core", "sefer-alloc-core", "src",
                         "alloc_core", "alloc_core", "lifecycle_parts",
                         "bootstrap.rs")
CORE = os.path.join(ROOT, "src", "global", "sefer_alloc", "core.rs")
CARGO = os.path.join(ROOT, "Cargo.toml")

SPEC = importlib.util.spec_from_file_location("p693b_derive", DERIVE)
derive = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(derive)

ARMS = ("production", "production-thp", "mi")
HOSTS = ["Linux-%d" % n for n in (1, 2, 3)]
REPS = tuple(range(1, 10))
RUN_SHA = "b" * 64
RUN_ID = "p693b-run-7"
THP_MODE = "always madvise [never]"
MECH = {
    "production": "mech,production,sefer,primordial_thp=off",
    "production-thp": "mech,production-thp,sefer,primordial_thp=on",
    "mi": "mech,mi,mimalloc,mi_version=297",
}
# median wall per arm in the synthetic dataset (rep r adds +r, so the
# 5th of 9 sorted values is base+5)
WALL = {"production": 2000, "production-thp": 1000, "mi": 1000}


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def job_body(text, job):
    m = re.search(r"^  %s:\n((?:    .*\n|\n)+)" % re.escape(job), text, re.M)
    assert m is not None, "workflow job %s missing" % job
    return m.group(1)


def write_meta(logdir, host, overrides=None):
    fields = {
        "sha": RUN_SHA, "run": RUN_ID, "attempt": "1",
        "cpu": "Synthetic CPU Linux", "thp_enabled": THP_MODE,
    }
    for arm in ARMS:
        fields[arm] = sha(arm)
    if overrides:
        fields.update(overrides)
    with open(os.path.join(logdir, host + ".meta"), "w",
              encoding="utf-8") as fh:
        for k, v in fields.items():
            fh.write("%s=%s\n" % (k, v))


def write_logs(logdir, host_overrides=None, row_mutator=None,
               mech_mutator=None):
    os.makedirs(logdir, exist_ok=True)
    for host in HOSTS:
        write_meta(logdir, host,
                   (host_overrides or {}).get(host))
        lines = []
        mech = []
        for rep in REPS:
            for arm in ARMS:
                wall = WALL[arm] + rep
                thread = wall // 2
                alloc = {"production": 400, "production-thp": 2,
                         "mi": 1}[arm]
                rss_end = {"production": 2000, "production-thp": 2400,
                           "mi": 2000}[arm]
                rss_peak = rss_end + 500
                row = "%d,%s,0,1,1024,%d,%d,3,%d,1,0,%d,%d" % (
                    rep, arm, wall, thread, alloc, rss_end, rss_peak)
                if row_mutator:
                    row = row_mutator(rep, arm, row)
                lines.append(row)
                m = MECH[arm]
                if mech_mutator:
                    m = mech_mutator(rep, arm, m)
                mech.append("%d,%s" % (rep, m))
        with open(os.path.join(logdir, host + ".csv"), "w",
                  encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        with open(os.path.join(logdir, host + ".mech.csv"), "w",
                  encoding="utf-8") as fh:
            fh.write("\n".join(mech) + "\n")


def run_derive(logdir, csv_path, md_path, extra=()):
    return subprocess.run(
        [sys.executable, DERIVE, "--logs", logdir, "--csv", csv_path,
         "--md", md_path] + list(extra),
        capture_output=True, text=True)


def load_derive_source(source=None):
    text = read(DERIVE) if source is None else source
    mod = types.ModuleType("p693b_derive_under_test")
    mod.__file__ = DERIVE
    exec(compile(text, DERIVE, "exec"), mod.__dict__)
    return mod


class TestWorkflowP693b(unittest.TestCase):
    """The p693b input gates only the new jobs; samples are validated."""

    def setUp(self):
        self.text = read(WORKFLOW)

    def test_dispatch_only(self):
        self.assertRegex(self.text, r"(?m)^on:\r?\n  workflow_dispatch:\r?\n")
        self.assertIsNone(re.search(r"^\s+(push|pull_request|schedule):",
                                    self.text, re.M))

    def test_input_declared(self):
        self.assertIn("p693b:", self.text)
        m = re.search(r"      p693b:\n        description:.*\n"
                      r"        type: boolean\n        default: false\n",
                      self.text)
        self.assertIsNotNone(m, "p693b boolean input (default false) missing")

    def test_original_paths_keep_gating(self):
        for job in ("build", "p664-smoke"):
            body = job_body(self.text, job)
            self.assertIn("${{ !inputs.p693 && !inputs.p693b }}", body,
                          "%s must stay gated off when p693b runs" % job)
        self.assertIn("if: ${{ inputs.p693 }}",
                      job_body(self.text, "p693-probe"),
                      "the p693 probe path must be unchanged")
        for job in ("run", "aggregate", "p664-aggregate"):
            body = job_body(self.text, job)
            self.assertNotIn("inputs.p693b", body)

    def test_new_jobs_gated_and_linux_only(self):
        for job in ("p693b-build", "p693b-run", "p693b-aggregate"):
            body = job_body(self.text, job)
            self.assertIn("ubuntu-latest", body)
            self.assertNotIn("windows-latest", body,
                             "the p693b path is hosted Linux only")
        # build and aggregate carry the dispatch gate; run follows build
        # through needs.
        self.assertIn("${{ inputs.p693b }}", job_body(self.text,
                                                      "p693b-build"))
        self.assertRegex(job_body(self.text, "p693b-run"),
                         r"needs:\s*p693b-build")
        self.assertRegex(job_body(self.text, "p693b-aggregate"),
                         r"needs:\s*p693b-run")

    def test_three_arms_identical_builds(self):
        body = job_body(self.text, "p693b-build")
        self.assertIn('build production ""', body)
        self.assertIn('build production-thp "--cfg p693b_primordial_thp"',
                      body)
        self.assertIn('build mi "--cfg rp2_mimalloc"', body)
        self.assertIn("--features production --example p669_churn", body)
        self.assertIn("(cd bin && sha256sum *)", body)

    def test_fresh_process_per_sample_and_rotation(self):
        body = job_body(self.text, "p693b-run")
        self.assertIn('out=$(./bin/"$arm" p693b 0)', body)
        self.assertIn("ARMS=(production production-thp mi)", body)
        self.assertIn("${ARMS[((rep + HOST + i) % 3)]}", body)
        self.assertIn("for ((rep = 1; rep <= 9; rep++)); do", body)
        self.assertIn("matrix:\n        host: [1, 2, 3]", self.text)

    def test_sample_validates_echo_and_mech(self):
        body = job_body(self.text, "p693b-run")
        self.assertIn('"p693b,$arm,0,1,1024,"*', body)
        self.assertIn("BAD SAMPLE", body)
        self.assertIn("BAD MECH", body)
        for want in MECH.values():
            self.assertIn(want if not want.startswith("mech,mi,")
                          else want.rsplit("=", 1)[0] + "=", body)
        self.assertIn('[ "$v" -gt 0 ]', body,
                      "the mi mech must prove a positive mi_version")
        self.assertIn('echo "$rep,${data#p693b,}" >> "$CSV"', body)
        self.assertIn('echo "$rep,$mech" >> "$MECH"', body)

    def test_meta_records_identity_and_kernel_mode(self):
        body = job_body(self.text, "p693b-run")
        self.assertIn('echo "sha=$SHA"', body)
        self.assertIn('echo "run=$GITHUB_RUN_ID"', body)
        self.assertIn('echo "attempt=$GITHUB_RUN_ATTEMPT"', body)
        self.assertIn('echo "cpu=$CPU"', body)
        self.assertIn("transparent_hugepage/enabled", body)
        self.assertIn('echo "thp_enabled=$THP"', body)
        self.assertIn("for b in production production-thp mi; do", body)
        self.assertIn("sha256sum \"bin/$b\"", body)

    def test_aggregate_order_and_uploads(self):
        body = job_body(self.text, "p693b-aggregate")
        self.assertRegex(body, r"needs:\s*p693b-run")
        checkout = body.find("actions/checkout")
        tests = body.find("tests/p693b_contract.py")
        derive_step = body.find("docs/perf/p693b/derive.py")
        for pos, what in ((checkout, "checkout"), (tests, "contract tests"),
                          (derive_step, "derive.py")):
            self.assertGreater(pos, -1, "%s step missing" % what)
        self.assertLess(checkout, tests, "tests must run after checkout")
        self.assertLess(tests, derive_step, "derive must run after tests")
        self.assertIn("python docs/perf/p693b/derive.py --logs logs "
                      "--csv summary.csv --md digest.md", body)
        self.assertIn("python docs/perf/p693b/derive.py --logs logs "
                      "--csv summary.csv --md digest.md --check", body)
        self.assertIn("name: p693b-summary", body)
        self.assertIn("summary.csv", body)
        self.assertIn("digest.md", body)
        self.assertRegex(body,
                         r"pattern: 'p693b-h-\*'\n"
                         r"          merge-multiple: true")


class TestExampleP693b(unittest.TestCase):
    """examples/p669_churn.rs + p693b.rs: mode shape, identical work,
    report fields, activation check, exclusive allocator statics."""

    def setUp(self):
        self.text = read(EXAMPLE)
        self.mode = read(P693B)

    def test_mode_registered_and_linux_only(self):
        self.assertIn('#[cfg(target_os = "linux")]\n'
                      '#[path = "p669_churn/p693b.rs"]\nmod p693b;',
                      self.text)
        self.assertIn('if cell == "p693b"', self.text)
        self.assertIn('panic!("p693b is Linux-only")', self.text)
        self.assertIn("p693b::run(stream)", self.text)
        self.assertIn("cell: short|churn|control|pending|p664|p693|p693b",
                      self.text)
        self.assertIn('assert!(args.next().is_none(), '
                      '"unexpected argument")', self.text)

    def test_identical_work_through_shared_wrappers(self):
        # inspect the executable source only: strip inner and item docs
        code = [ln for ln in self.mode.splitlines()
                if not ln.lstrip().startswith("//!")
                and not ln.lstrip().startswith("///")]
        for fn in ("p693_worker_vec", "p693_alloc_all", "p693_free_all",
                   "p693_drop_vec"):
            hits = [ln for ln in code if fn in ln]
            self.assertEqual(len(hits), 1,
                             "the p693b worker must call %s exactly once"
                             % fn)
            self.assertNotIn("cfg!(", hits[0],
                             "the workload call must not be cfg-gated")
        self.assertNotIn("GLOBAL.alloc", self.mode)
        self.assertNotIn("GLOBAL.dealloc", self.mode)
        self.assertIn("super::LIVE_SHORT", self.mode)

    def test_report_fields(self):
        self.assertIn('"p693b,{},{stream},1,{},{},{},{},{},{},{},{},{}"',
                      self.mode)
        self.assertIn("rss_end_kib", self.mode)
        self.assertIn("rss_peak_kib", self.mode)
        self.assertIn("thread_ns", self.mode)
        self.assertIn("wall_ns", self.mode)
        self.assertIn("VmRSS:", self.mode)
        self.assertIn("VmHWM:", self.mode)
        for phase in ("minflt_vec", "minflt_alloc", "minflt_free",
                      "minflt_drop"):
            self.assertIn(phase, derive.COLS,
                          "%s must be a derived column" % phase)
        self.assertEqual(len(derive.COLS), 13)

    def test_activation_check_fails_the_sample(self):
        self.assertIn("SeferAlloc::primordial_thp_published()", self.mode)
        self.assertIn("cfg!(p693b_primordial_thp),", self.mode)
        self.assertIn('extern "C" {', self.mode)
        self.assertIn("fn mi_version() -> i32;", self.mode)
        self.assertIn('assert!(v > 0, "the mimalloc runtime must report '
                      'its version")', self.mode)
        self.assertIn('"mech,{},sefer,primordial_thp={}"', self.mode)
        self.assertIn('"mech,{},mimalloc,mi_version={}"', self.mode)
        self.assertIn('if published { "on" } else { "off" }', self.mode)

    def test_clean_arm_guards(self):
        self.assertIn('"p693b arms are built from plain production only"',
                      self.mode)
        self.assertIn('"p693b is a timed clean-arm mode: no internals '
                      'instrumentation"', self.mode)
        self.assertIn("fn arm_label()", self.mode)
        self.assertIn('"production-thp"', self.mode)

    def test_no_forbidden_raw_pointer_hook(self):
        # A safe pub hook that touches allocator metadata through a raw
        # pointer is forbidden: the whole mode carries exactly ONE unsafe
        # (the extern mi_version call) and never derefs allocator
        # metadata.
        self.assertEqual(self.mode.count("unsafe"), 1)
        self.assertIn("// SAFETY:", self.mode)
        for forbidden in ("current_for_trim", "as *mut", "dbg_kind_at_tag"):
            self.assertNotIn(forbidden, self.mode)

    def test_three_exclusive_allocator_statics(self):
        self.assertEqual(self.text.count(
            "#[cfg_attr(not(p664_measurement), global_allocator)]"), 3)
        self.assertIn("#[cfg(not(any(\n    rp2_mimalloc,\n"
                      "    p693b_primordial_thp,\n"
                      '    all(p664_measurement, feature = "production")\n'
                      ")))]", self.text)
        self.assertIn("#[cfg(all(\n    p693b_primordial_thp,\n"
                      '    feature = "alloc-decommit",\n'
                      "    not(rp2_mimalloc),\n"
                      "    not(p664_measurement)\n))]", self.text)
        self.assertEqual(self.text.count(".primordial_huge_page(true)"), 1)
        self.assertIn("SeferAlloc::new(sefer_alloc::"
                      "CachedPayloadDecommit::Keep)", self.text)
        self.assertIn("SeferAlloc::with_config(", self.text)
        self.assertIn("static GLOBAL: mimalloc::MiMalloc", self.text)

    def test_thp_cfg_registered(self):
        self.assertIn("'cfg(p693b_primordial_thp)'", read(CARGO))


class TestReadbackApi(unittest.TestCase):
    """The allocator readback: a plain atomic load, production-visible."""

    def setUp(self):
        self.bootstrap = read(BOOTSTRAP)
        self.core = read(CORE)

    def test_alloc_core_reader_reads_the_published_flag(self):
        m = re.search(
            r'impl super::AllocCore \{\n'
            r'    #\[must_use\]\n'
            r'    pub fn primordial_thp_published\(\) -> bool \{\n'
            r'        primordial_huge_page\(\)\n'
            r"    \}\n\}",
            self.bootstrap)
        self.assertIsNotNone(m, "AllocCore::primordial_thp_published must "
                                "read the published flag (the SAME static "
                                "the bootstrap advice reads)")

    def test_gates_match_the_flag(self):
        real = ("#[cfg(all(feature = \"alloc-decommit\", "
                'not(feature = "numa-aware")))]\nimpl super::AllocCore {')
        self.assertIn(real, self.bootstrap)
        self.assertIn('#[cfg(any(not(feature = "alloc-decommit"), '
                      'feature = "numa-aware"))]\nimpl super::AllocCore {',
                      self.bootstrap)

    def test_facade_delegates_and_is_production_visible(self):
        m = re.search(r"pub fn primordial_thp_published\(\) -> bool \{\n"
                      r"        sefer_alloc_core::alloc_core::AllocCore::"
                      r"primordial_thp_published\(\)\n    \}",
                      self.core)
        self.assertIsNotNone(m, "SeferAlloc::primordial_thp_published must "
                                "delegate to the AllocCore reader")
        block_marker = ("#[cfg(all(feature = \"alloc-global\", "
                        'feature = "alloc-decommit"))]\nimpl SeferAlloc {')
        block_at = self.core.find(block_marker)
        self.assertGreater(block_at, -1, "the production-visible impl block "
                                         "missing")
        block_end = self.core.find("\nimpl SeferAlloc {}", block_at)
        fn_at = self.core.find("pub fn primordial_thp_published", block_at)
        self.assertGreater(fn_at, -1)
        self.assertLess(fn_at, block_end,
                        "the readback must live in the alloc-global + "
                        "alloc-decommit block (no internals gating)")

    def test_no_unsafe_in_the_readback(self):
        for text in (self.bootstrap, self.core):
            for m in re.finditer(r"pub fn primordial_thp_published\(\)"
                                 r" -> bool \{(.*?)\n    \}", text, re.S):
                self.assertNotIn("unsafe", m.group(1))


class TestDeriveP693b(unittest.TestCase):
    """derive.py end-to-end on synthetic temporary 3-host logs."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="p693b_contract_")
        self.logdir = os.path.join(self.tmp, "logs")
        self.csv = os.path.join(self.tmp, "summary.csv")
        self.md = os.path.join(self.tmp, "digest.md")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _prime(self, **kw):
        write_logs(self.logdir, **kw)
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res

    def test_valid_case(self):
        self._prime()
        text = read(self.csv)
        lines = text.strip().split("\n")
        self.assertEqual(lines[0], "system,host,cpu,axis,numerator,"
                                   "denominator,value,flagged")
        self.assertEqual(len(lines), 1 + 3 * (3 * 2 + 2 * 2))
        self.assertIn("Linux,Linux-1,Synthetic CPU Linux,wall,"
                      "production-thp,mi,1.000000,no", text)
        # medians: production wall 2005, thp/mi wall 1005 -> 2005/1005
        self.assertIn("Linux,Linux-1,Synthetic CPU Linux,wall,production,"
                      "mi,1.995025,no", text)
        self.assertIn("Linux,Linux-1,Synthetic CPU Linux,rss_peak_kib,"
                      "production-thp,production,400,no", text)
        digest = read(self.md)
        self.assertIn("## Linux verdict: GAP CLOSED (wall axis)", digest)
        self.assertIn("Follow-up flags: none.", digest)
        self.assertIn("thp_enabled=%s" % THP_MODE, digest)
        self.assertIn("| 1 | production | sefer | primordial_thp=off |",
                      digest)
        self.assertIn(RUN_SHA, digest)

    def test_premise_not_reproduced(self):
        # production as fast as mi: the premise fails, the verdict must
        # say so and offer no gap-closing claim.
        def mutator(rep, arm, row):
            f = row.split(",")
            if arm == "production":
                f[5] = "1000"
                row = ",".join(f)
            return row
        self._prime(row_mutator=mutator)
        digest = read(self.md)
        self.assertIn("## Linux verdict: PREMISE NOT REPRODUCED", digest)
        self.assertNotIn("GAP CLOSED", digest)

    def test_followup_flags_fire(self):
        def mutator(rep, arm, row):
            f = row.split(",")
            if arm == "production-thp":
                f[5] = "4000"       # wall regression vs off (and mi)
                f[8] = "500"        # alloc faults NOT below production's
                f[11] = "7000"      # rss_end: +5000 KiB over production
                f[12] = "7100"      # rss_peak: +5100 KiB over production
                row = ",".join(f)
            return row
        self._prime(row_mutator=mutator)
        digest = read(self.md)
        self.assertIn("## Linux verdict: GAP NOT REDUCED", digest)
        self.assertIn("- wall regression vs off on all 3 hosts", digest)
        self.assertIn("- alloc fault signature absent on Linux-1", digest)
        self.assertIn("- RSS peak bound breached on Linux-1", digest)
        self.assertIn("- RSS end bound breached on Linux-1", digest)
        text = read(self.csv)
        # 4000/2005 and 7100 - 2500
        self.assertIn("wall,production-thp,production,1.995012,yes", text)
        self.assertIn("rss_peak_kib,production-thp,production,4600,yes",
                      text)

    def test_check_ok_and_writes_nothing(self):
        self._prime()
        before = (read(self.csv), read(self.md))
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("check OK", res.stdout)
        self.assertEqual((read(self.csv), read(self.md)), before)

    def test_check_rejects_tampered_csv(self):
        self._prime()
        with open(self.csv, "a", encoding="utf-8") as fh:
            fh.write("Linux,Linux-1,cpu,wall,production,mi,9.990000,no\n")
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 2)
        self.assertIn("csv", res.stderr)

    def test_check_rejects_tampered_md(self):
        self._prime()
        text = read(self.md).replace("GAP CLOSED", "TAMPERED", 1)
        with open(self.md, "w", encoding="utf-8") as fh:
            fh.write(text)
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 2)
        self.assertIn("md", res.stderr)

    def test_check_rejects_missing_saved_output(self):
        self._prime()
        os.remove(self.md)
        res = run_derive(self.logdir, self.csv, self.md, ["--check"])
        self.assertEqual(res.returncode, 2)
        self.assertIn("missing", res.stderr)

    def test_mech_mismatch_rejected(self):
        def mutate(rep, arm, m):
            if rep == 3 and arm == "production-thp":
                return m.replace("primordial_thp=on", "primordial_thp=off")
            return m
        write_logs(self.logdir, mech_mutator=mutate)
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("inactive mech", res.stderr)

    def test_missing_mech_row_rejected(self):
        write_logs(self.logdir)
        path = os.path.join(self.logdir, "Linux-2.mech.csv")
        lines = read(path).strip().split("\n")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines[:-1]) + "\n")
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("mech proof", res.stderr)

    def test_duplicate_sample_rejected(self):
        write_logs(self.logdir)
        path = os.path.join(self.logdir, "Linux-1.csv")
        lines = read(path).strip().split("\n")
        lines.append(lines[0])
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("duplicate", res.stderr)

    def test_incomplete_series_rejected(self):
        write_logs(self.logdir)
        # drop the last sample AND its mech row, so the completeness
        # check fires (not the mech/samples set equality)
        for name in ("Linux-3.csv", "Linux-3.mech.csv"):
            path = os.path.join(self.logdir, name)
            lines = read(path).strip().split("\n")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines[:-1]) + "\n")
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("incomplete", res.stderr)

    def test_geometry_and_rss_sanity_rejected(self):
        cases = [("workers", 3, "2"), ("blocks", 4, "2048"),
                 ("peak", 12, "1")]
        for what, idx, value in cases:
            write_logs(self.logdir)
            path = os.path.join(self.logdir, "Linux-1.csv")
            lines = read(path).strip().split("\n")
            out = []
            for ln in lines:
                if ln.startswith("1,production,"):
                    f = ln.split(",")
                    f[idx] = value
                    ln = ",".join(f)
                out.append(ln)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(out) + "\n")
            res = run_derive(self.logdir, self.csv, self.md)
            self.assertEqual(res.returncode, 2, what)

    def test_mi_version_zero_rejected(self):
        write_logs(self.logdir)
        path = os.path.join(self.logdir, "Linux-2.mech.csv")
        text = read(path).replace("mi_version=297", "mi_version=0")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("mi_version", res.stderr)

    def test_extra_file_rejected(self):
        write_logs(self.logdir)
        with open(os.path.join(self.logdir, "Linux-4.csv"), "w",
                  encoding="utf-8") as fh:
            fh.write("junk\n")
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("unexpected files", res.stderr)

    def test_identity_drift_rejected(self):
        write_logs(self.logdir, host_overrides={"Linux-2": {
            "sha": "a" * 64}})
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("run SHA", res.stderr)
        write_logs(self.logdir, host_overrides={"Linux-3": {
            "run": RUN_ID + "-x"}})
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("run id", res.stderr)
        write_logs(self.logdir, host_overrides={"Linux-3": {
            "attempt": "2"}})
        res = run_derive(self.logdir, self.csv, self.md)
        self.assertEqual(res.returncode, 2)
        self.assertIn("attempt", res.stderr)

    def test_printed_arithmetic_is_asserted(self):
        # Mutate build_csv to print doubled ratios: verify() must reject
        # the script's own output (the printed arithmetic is asserted).
        source = read(DERIVE)
        needle = '"%.6f" % v'
        self.assertIn(needle, source)
        mutated = source.replace(needle, '"%.6f" % (v * 2)', 1)
        mod = load_derive_source(mutated)
        write_logs(self.logdir)
        rep = mod.derive(self.logdir)
        csv_text = mod.build_csv(rep)
        md_text = mod.build_md(rep)
        with self.assertRaises(mod.Reject):
            mod.verify(rep, csv_text, md_text)
        # the unmutated script must verify the same dataset cleanly
        rep = derive.derive(self.logdir)
        derive.verify(rep, derive.build_csv(rep), derive.build_md(rep))


class TestPreregContract(unittest.TestCase):
    """P693B_PREREG.md must agree with derive.py and the workflow."""

    def setUp(self):
        self.prereg = read(PREREG)
        self.wf = read(WORKFLOW)
        self.flat = " ".join(self.prereg.split())
        self.derive_src = read(DERIVE)

    def test_mech_strings_agree(self):
        for want in MECH.values():
            token = want if not want.startswith("mech,mi,") else \
                want.rsplit("=", 1)[0] + "="
            self.assertIn(token, self.prereg)
            self.assertIn(token, self.wf)
        self.assertEqual(derive.MECH_FOR["production"],
                         ("sefer", "primordial_thp=off"))
        self.assertEqual(derive.MECH_FOR["production-thp"],
                         ("sefer", "primordial_thp=on"))

    def test_thresholds_and_bounds(self):
        self.assertEqual(derive.FOLLOWUP_RATIO, 1.10)
        self.assertEqual(derive.RSS_BOUND_KIB, 4096)
        self.assertIn("1.10", self.prereg)
        self.assertIn("4096", self.prereg)
        self.assertIn("attempt oracle", self.flat)

    def test_shape(self):
        self.assertEqual(derive.REPS, tuple(range(1, 10)))
        self.assertEqual(derive.HOSTS, HOSTS)
        self.assertEqual(derive.ARMS, ARMS)
        self.assertEqual(derive.BLOCKS, 1024)
        self.assertEqual(derive.WORKERS, 1)
        self.assertIn("9 timed repeats", self.flat)
        self.assertIn("3 fresh hosted-Linux", self.flat)
        self.assertIn("(rep + HOST + i) % 3", self.flat)
        self.assertIn("ONE FRESH PROCESS PER SAMPLE", self.flat)
        self.assertIn("committed BEFORE any run", self.flat)
        self.assertIn("`p693b 0`", self.prereg)
        self.assertIn("p693b_primordial_thp", self.prereg)
        for col in ("wall_ns", "thread_ns", "rss_end_kib", "rss_peak_kib"):
            self.assertIn(col, derive.COLS)
            self.assertIn(col, self.prereg)

    def test_verdict_classes_preregistered(self):
        for verdict in ("GAP CLOSED (wall axis)", "GAP REDUCED, NOT CLOSED",
                        "GAP NOT REDUCED", "PREMISE NOT REPRODUCED"):
            self.assertIn(verdict, self.prereg)
            self.assertIn(verdict, self.derive_src)
        for flag in ("wall regression vs off on all 3 hosts",
                     "alloc fault signature absent on",
                     "RSS peak bound breached on",
                     "RSS end bound breached on"):
            self.assertIn(flag, self.prereg)
            self.assertIn(flag, self.derive_src)

    def test_no_results_yet(self):
        # The prereg forbids running before it is committed; nothing in
        # the prereg may carry results for this series yet.
        self.assertIn("before any run", self.flat.lower())
        self.assertNotIn("MERITS", self.prereg)


class TestCiWiring(unittest.TestCase):
    """The always-on docs-consistency suite runs this contract file."""

    def test_docs_consistency_runs_this_contract_once(self):
        action = read(ACTION)
        hits = re.findall(r"python -B tests/p693b_contract\.py", action)
        self.assertEqual(len(hits), 1, hits)
        self.assertRegex(action,
                         r"- run: python -B tests/p693b_contract\.py\n"
                         r"\s+shell: bash\n")

    def test_workflow_runs_the_contract_before_derive(self):
        body = job_body(read(WORKFLOW), "p693b-aggregate")
        step = re.search(r"- name: p693b contract tests\n"
                         r"        run: python tests/p693b_contract\.py\n",
                         body)
        self.assertIsNotNone(step,
                             "p693b contract tests must be a named step")


class TestWorkflowRowsReachDerive(unittest.TestCase):
    """The workflow's own sample shell writes the rows derive.py reads."""

    def test_rows_written_by_the_workflow_are_accepted(self):
        bash = shutil.which("bash")
        if bash is None or "system32" in bash.lower():
            self.skipTest("needs a POSIX bash")
        yml = read(os.path.join(ROOT, ".github", "workflows",
                                "p669_churn.yml"))
        start = yml.index("      - name: run the p693b series")
        body = yml[yml.index("run: |\n", start) + len("run: |\n"):]
        script = []
        for line in body.split("\n"):
            if line.strip() and not line.startswith(" " * 10):
                break
            script.append(line[10:])
        source = read(os.path.join(ROOT, "examples", "p669_churn",
                                   "p693b.rs"))
        fmt = re.search(r'"(p693b,[^"]*)"', source).group(1)
        tmp = tempfile.mkdtemp(prefix="p693b_rows_")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        logs = os.path.join(tmp, "logs")
        os.makedirs(logs)
        os.makedirs(os.path.join(tmp, "bin"))
        os.makedirs(os.path.join(tmp, "fake"))

        def tool(path, lines):
            full = os.path.join(tmp, path)
            with open(full, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("#!/usr/bin/env bash\n" + "".join(
                    'echo "%s"\n' % one for one in lines))
            os.chmod(full, 0o755)

        mech = {"production": "sefer,primordial_thp=off",
                "production-thp": "sefer,primordial_thp=on",
                "mi": "mimalloc,mi_version=226"}
        for arm, detail in mech.items():
            values = iter([arm, "1024", "2000", "1000", "1", "2", "3",
                           "4", "100", "200"])
            row = re.sub(r"\{\}", lambda _: next(values),
                         fmt.replace("{stream}", "0"))
            tool("bin/" + arm, [row, "mech,%s,%s" % (arm, detail)])
        tool("fake/lscpu", ["Model name:   Synthetic CPU"])
        for host in (1, 2, 3):
            env = dict(os.environ, HOST=str(host), SHA="0" * 40,
                       GITHUB_RUN_ID="1", GITHUB_RUN_ATTEMPT="1")
            done = subprocess.run(
                [bash, "-c", 'PATH="$PWD/fake:$PATH"\n' + "\n".join(script)],
                cwd=tmp, env=env, capture_output=True, text=True,
                encoding="utf-8")
            self.assertEqual(done.returncode, 0, done.stderr)
            for end in (".csv", ".mech.csv", ".meta"):
                name = "Linux-%d%s" % (host, end)
                shutil.move(os.path.join(tmp, name),
                            os.path.join(logs, name))
        res = run_derive(logs, os.path.join(tmp, "summary.csv"),
                         os.path.join(tmp, "digest.md"))
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
