#!/usr/bin/env python3
"""P624 results package manifest v2 (task #547): deterministic tar.gz archives,
oversize excerpts, in-archive members.sha256 and manifest.sha256.json.

Design: docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2, sections 5/6/7). Stdlib only; never executes a binary; build
writes only under --out-dir; --selftest uses temp dirs only. Run with
`python -B -I -X utf8 docs/perf/p624/p624_pack_results.py ...`.

IMPORTED (frozen, never copied): docs/perf/digest_hygiene.py
(tar_bytes_deterministic, gzip_bytes_deterministic, sha256_bytes) and
docs/perf/p624/p624_slot_core.py (parse_machine_class - exact O5r rule -
parse_machine_fields, SCENARIO_W/R, P609_WARM_CLASS).

tasks-json (build --tasks-json FILE): {"tasks": [{"task_id": unique
[A-Za-z0-9._-]+, "dir": relative dir under --art-root, "run_label": unique per
job, same charset, "run_id": positive int, "run_attempt": optional positive int
(default 1), "job": "warm"|"repeat" (warm->SCENARIO_W, repeat->SCENARIO_R),
optional "scenario" (must match), optional "artifact_name" (default artifact dir
basename), optional "reproduction_command" (exact string)}]}. Unknown keys,
duplicates (task_id, (run_label, job), (run_id, job) regardless of run_attempt/
label), missing/escaping dirs fail closed. Tasks are sorted chronologically by
(run_id, run_attempt, job rank warm=0 repeat=1, task_id) - numeric run_id and
run_attempt, not strings - and that order is used for manifest tasks and
archive construction.

Archive p624-<run_label>-<job>.tar.gz: sorted repo-relative paths under the
task dir; top-level bin/ excluded entirely as prebuilt binaries (per task
bin_dir_excluded); PAX tar via digest_hygiene.tar_bytes_deterministic (uid/gid
0, uname/gname "", mtime 0, mode 0644) + gzip mtime 0/filename ""; identical
members -> byte-identical archive and manifest. Every archive also contains the
generated metadata member members.sha256: LF, no CR, one line per DATA member
(all included task files except members.sha256), sorted ascending by name:
`<64hex lowercase sha256>  <relpath>\\n` (two spaces). It never lists itself.
Per-file uncompressed policy for DATA members: < 200 KiB tier 1
"verbatim_in_deterministic_tar_gz"; 200 KiB..2 MiB inclusive tier 2
"gzip_in_deterministic_tar_gz"; > 2 MiB excluded and recorded in
oversize_excluded {archive, member, bytes, sha256, tier:"excluded_over_2MiB",
reason, reproduction_command, excerpt_file, excerpt_bytes, excerpt_sha256,
excerpt_limit_bytes, persistent_medium_note}, first 200 KiB written
binary-safe to <out-dir>/oversize/<archive-stem>/<safe-name>.excerpt.txt
(member name percent-encoded). reproduction_command = task value verbatim
when supplied, else `gh run download <run_id> --name <artifact_name>`. P613/
P617/P619 archives are NOT redone.

machine.txt must exist at task top level, be <= 2 MiB and parse via
core.parse_machine_class, else SystemExit fail-closed
"VOID: machine.txt missing or CPU class undefined/unparsed". host.txt must
exist, be non-empty, <= 2 MiB and differ from HOST_MARKER; the real host is
never written to the manifest (HOST_MARKER + host_member_sha256 only). All
tasks' machine.txt git HEAD must agree -> manifest carrier_commit.

Manifest keys (schema "p624-results-manifest.v2"; NO top-level members map):
source_commit, source_tree, carrier_commit, carrier_tree, carrier_branch,
carrier_archive_tag, runner, host_mask, tasks (chronological; task_id,
run_label, run_id, run_attempt, job, scenario, archive, artifact_dir basename,
artifact_name, reproduction_command, bin_dir_excluded, class_key, class_scope,
cpu_model (raw cpu_model: else cpu:), cpu (raw cpu: if present), cpu_vcpus,
cpu_flags, cpu_microcode, kernel, thp_enabled, thp_defrag, numa, runner_image,
dispatch_seed, repeat, features, rustc, git_head, cargo_lock_sha256, memtotal,
host, host_member_sha256), archives[<file>.tar.gz] per-archive summary only:
file (equal to key), task_id, run_label, run_id, run_attempt, job, scenario,
artifact_dir, artifact_name, class_key, class_scope, bytes, sha256,
members_file ("members.sha256"), members_sha256, member_count (all archive
members including members.sha256), data_member_count (data members excluding
members.sha256), uncompressed_bytes (sum of data members only),
max_member_uncompressed_bytes and max_member (over all archive members
including members.sha256), tier1_members, tier2_members, tier1_bytes,
tier2_bytes (data members only), raw_jsonl_lines, order_lines,
timing_member_count, timing_member_bytes, oversize_excluded_count,
oversize_excluded_bytes; oversize_excluded, storage_policy,
artifacts_retention_warning, pack_rules, note. class_scope:
"EPYC 9V74 (D(ii) active)" or "other (D(ii) descriptive-only)". All paths
relative/basenames; no CR; sorted compact one-line JSON + trailing newline.
Manifest size bound (build and verify): check_manifest_size(text,
dispatch_count) fails closed if bytes >= MANIFEST_DISPATCH_LIMIT * unique
run_id count (strict < 200 KiB per dispatch) or bytes >= MAX_UNCOMPRESSED
(2 MiB total).

Reusable functions: build_package(art_root, tasks_json, out_dir, source_commit,
source_tree, carrier_tree, archive_tag, carrier_branch="p624-slot",
runner="ubuntu-latest") -> manifest dict; verify_package(results_dir) ->
manifest dict (full --check, SystemExit on mismatch);
extract_task_archives(results_dir, tmpdir) -> {task_id: extract_dir};
load_package(results_dir, tmpdir) -> {manifest, tasks (+extract_dir), task_dirs,
archives, oversize_excluded}; archive_gz_bytes(member_items),
classify_size(n), storage_for_tier(tier), excerpt_name(member_rel),
excerpt_rel(stem, member), check_manifest_size(text, dispatch_count),
load_tasks(tasks_json, art_root).
"""
import importlib.util
import json
import os
import pathlib
import re
import sys
import tarfile

HERE = pathlib.Path(__file__).resolve().parent


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


HYGIENE = _load_module("p624_pack_hygiene", HERE.parent / "digest_hygiene.py")
CORE = _load_module("p624_pack_core", HERE / "p624_slot_core.py")
sha256_bytes = HYGIENE.sha256_bytes
MAX_UNCOMPRESSED = 2 * 1024 * 1024
TIER2_FLOOR = 200 * 1024
EXCERPT_LIMIT = 200 * 1024
MANIFEST_DISPATCH_LIMIT = 200 * 1024
HOST_MARKER = "[masked runner hostname -- see host.txt inside the archive]"
MANIFEST_NAME = "manifest.sha256.json"
MANIFEST_SCHEMA = "p624-results-manifest.v2"
MEMBERS_FILE = "members.sha256"
STORAGE_TIER1 = "verbatim_in_deterministic_tar_gz"
STORAGE_TIER2 = "gzip_in_deterministic_tar_gz"
CLASS_SCOPE_9V74 = "EPYC 9V74 (D(ii) active)"
CLASS_SCOPE_OTHER = "other (D(ii) descriptive-only)"
JOBS = ("warm", "repeat")
JOB_RANK = {"warm": 0, "repeat": 1}
JOB_SCENARIO = {"warm": CORE.SCENARIO_W, "repeat": CORE.SCENARIO_R}
BIN_NOTE = "top-level bin/ directory excluded entirely as prebuilt binaries; sha256 digests are recorded in the bin.sha256 member"
PERSISTENT_MEDIUM_NOTE = ("GitHub Actions artifacts live <= 90 days and are not a persistent medium; store the full > 2 MiB file on a "
                          "persistent medium and keep it referenced by sha256 (CLAUDE.md artifact storage policy; P624 design section 6).")
RETENTION_WARNING = ("GitHub Actions artifacts live <= 90 days and are NOT the only copy: they are ephemeral CI storage. Files > 2 MiB stay "
                     "out of the archive; their full content must be stored on a persistent medium, referenced by sha256; the committed "
                     "archives, excerpts and manifest are the durable record.")
MANIFEST_NOTE = ("schema v2: per-archive summaries only (no top-level member map); each archive embeds members.sha256 (data member sha256 "
                 "lines, sorted, LF); tasks are chronological (run_id, run_attempt, warm=0 repeat=1, task_id); manifest size < 200 KiB "
                 "per dispatch and < 2 MiB total; all paths relative/basenames; no CR; generated by docs/perf/p624/p624_pack_results.py; "
                 "verify with --check before use.")
STORAGE_POLICY = {
    "basis": "per-file uncompressed byte size (CLAUDE.md Artifact storage policy; P624 design section 6)",
    "tier1": {"rule": "uncompressed bytes < %d (200 KiB)" % TIER2_FLOOR, "storage": STORAGE_TIER1,
              "where": "verbatim inside the deterministic tar.gz"},
    "tier2": {"rule": "uncompressed bytes %d..%d inclusive (200 KiB..2 MiB)" % (TIER2_FLOOR, MAX_UNCOMPRESSED),
              "storage": STORAGE_TIER2, "where": "gzip-compressed by the deterministic outer tar.gz"},
    "excluded_over_2MiB": {
        "rule": "uncompressed bytes > %d (2 MiB): file stays OUT of the archive" % MAX_UNCOMPRESSED,
        "storage": "excluded; sha256, bytes, reproduction_command and excerpt <= %d bytes committed; full log on a persistent medium" % EXCERPT_LIMIT,
        "excerpt_limit_bytes": EXCERPT_LIMIT},
    "members_sha256_metadata": {
        "file": MEMBERS_FILE,
        "rule": "generated in-archive metadata member (not a task data file): '<64hex lowercase sha256>  <relpath>\\n' per data member, "
                "sorted, LF, never lists itself; generated size < %d bytes (200 KiB)" % TIER2_FLOOR,
        "counting": "included in member_count and max_member* computation; excluded from data tier counts/bytes and uncompressed_bytes"},
    "not_retroactive": "P613/P617/P619 merged archives are NOT redone under this policy (non-retroactive)",
    "machine_txt": "machine.txt is a normal per-file member of every task archive and must exist with a parseable CPU class",
}
PACK_RULES = {
    "members": "all regular data files under each task dir as repo-relative paths with '/' separators, sorted; top-level bin/ excluded entirely (bin.sha256 stays a data member); generated members.sha256 metadata member added",
    "members_sha256": "members.sha256 is generated inside every archive: LF lines '<64hex lowercase sha256>  <relpath>' for every data member (all included files except members.sha256), sorted ascending, no duplicates, never lists itself",
    "deterministic": "PAX tar over sorted member names via docs/perf/digest_hygiene.tar_bytes_deterministic: uid/gid 0, uname/gname empty, mtime 0, mode 0644; gzip mtime 0, empty filename; identical members -> byte-identical .tar.gz and manifest",
    "chronology": "tasks-json run_attempt optional positive int default 1; duplicate (run_id, job) fails closed regardless of run_attempt/label; tasks sorted by (run_id, run_attempt, job warm=0 repeat=1, task_id) numerically; --check rejects any other order",
    "manifest_size": "manifest bytes must be strictly < %d bytes per unique run_id dispatch and < %d bytes total (checked in build and --check)" % (MANIFEST_DISPATCH_LIMIT, MAX_UNCOMPRESSED),
    "bin_dir_excluded": BIN_NOTE,
    "host_mask": HOST_MARKER,
    "host_txt": "host.txt must exist, be non-empty and differ from HOST_MARKER; the real runner hostname is never written to the manifest",
    "machine_txt": "machine.txt must exist (<= 2 MiB) and its CPU class must parse via p624_slot_core.parse_machine_class; else the packer fails closed with VOID wording",
    "carrier_commit": "manifest carrier_commit is the common machine.txt git HEAD across all tasks; mixed git HEAD fails closed",
    "tier_rule": "per-file uncompressed data member size: < 200 KiB tier 1; 200 KiB..2 MiB inclusive tier 2; > 2 MiB excluded with sha256/bytes/command/excerpt <= 200 KiB",
    "reproduction_command": "task reproduction_command verbatim when supplied, else gh run download <run_id> --name <artifact_name>",
    "oversize_member": "oversize_excluded[].member is the path relative to the task dir; excluded from the archive and from members.sha256",
}
MANIFEST_KEYS = frozenset((
    "schema", "source_commit", "source_tree", "carrier_commit", "carrier_tree", "carrier_branch",
    "carrier_archive_tag", "runner", "host_mask", "tasks", "archives", "oversize_excluded",
    "storage_policy", "artifacts_retention_warning", "pack_rules", "note"))
TASK_KEYS = frozenset((
    "task_id", "run_label", "run_id", "run_attempt", "job", "scenario", "archive", "artifact_dir", "artifact_name",
    "reproduction_command", "bin_dir_excluded", "class_key", "class_scope", "cpu_model", "cpu", "cpu_vcpus",
    "cpu_flags", "cpu_microcode", "kernel", "thp_enabled", "thp_defrag", "numa", "runner_image", "dispatch_seed",
    "repeat", "features", "rustc", "git_head", "cargo_lock_sha256", "memtotal", "host", "host_member_sha256"))
ARCHIVE_KEYS = frozenset((
    "file", "task_id", "run_label", "run_id", "run_attempt", "job", "scenario", "artifact_dir", "artifact_name",
    "class_key", "class_scope", "bytes", "sha256", "members_file", "members_sha256", "member_count",
    "data_member_count", "uncompressed_bytes", "max_member_uncompressed_bytes", "max_member", "raw_jsonl_lines",
    "order_lines", "timing_member_count", "timing_member_bytes", "tier1_members", "tier2_members",
    "tier1_bytes", "tier2_bytes", "oversize_excluded_count", "oversize_excluded_bytes"))
OVERSIZE_KEYS = frozenset((
    "archive", "member", "bytes", "sha256", "tier", "reason", "reproduction_command", "excerpt_file", "excerpt_bytes",
    "excerpt_sha256", "excerpt_limit_bytes", "persistent_medium_note"))
BIN_KEYS = frozenset(("present", "files", "file_count", "total_bytes", "note"))
_COMPONENT_RE = re.compile(r"[A-Za-z0-9._-]+\Z")
_EXCERPT_KEEP = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
_HEX64_RE = re.compile(r"[0-9a-f]{64}\Z")
_MEMBERS_LINE_RE = re.compile(r"([0-9a-f]{64})  (.+)\Z")
_TASKJSON_KEYS = {"task_id", "dir", "run_label", "run_id", "run_attempt", "job", "scenario", "artifact_name", "reproduction_command"}


def fail(msg):
    raise SystemExit("p624_pack_results: FAIL: %s" % msg)


def _voider(detail):
    raise SystemExit("p624_pack_results: FAIL: VOID: machine.txt missing or CPU class undefined/unparsed: %s" % detail)


def _must(cond, msg):
    if not cond:
        fail(msg)


def _safe_component(value, what):
    _must(isinstance(value, str) and value not in (".", "..") and _COMPONENT_RE.match(value) is not None,
          "%s must be a safe path component ([A-Za-z0-9._-]+), got %r" % (what, value))
    return value


def _safe_rel_path(rel, what):
    _must(isinstance(rel, str) and rel and rel not in (".", ".."), "%s is not a non-empty relative path: %r" % (what, rel))
    _must(not rel.startswith("/") and "\\" not in rel and ":" not in rel, "%s is not a safe relative path: %r" % (what, rel))
    _must(all(p not in ("", ".", "..") for p in rel.split("/")), "%s has an unsafe path component: %r" % (what, rel))
    return rel


def _positive_int(value, what):
    _must(not isinstance(value, bool) and isinstance(value, int) and value > 0,
          "%s must be a positive integer, got %r" % (what, value))
    return value


def classify_size(n):
    """Per-file uncompressed size class: 1, 2 or None (excluded > 2 MiB)."""
    if n > MAX_UNCOMPRESSED:
        return None
    return 2 if n >= TIER2_FLOOR else 1


def storage_for_tier(tier):
    return STORAGE_TIER2 if tier == 2 else STORAGE_TIER1


def excerpt_name(member_rel):
    name = "".join(chr(b) if chr(b) in _EXCERPT_KEEP else "%%%02X" % b for b in member_rel.encode("utf-8"))
    if len(name) > 150:
        name = name[:100] + "-" + sha256_bytes(member_rel.encode("utf-8"))[:24]
    return name + ".excerpt.txt"


def excerpt_rel(archive_stem, member_rel):
    return "oversize/%s/%s" % (archive_stem, excerpt_name(member_rel))


def archive_gz_bytes(member_items):
    """Deterministic tar.gz over already-selected (name, bytes) members."""
    return HYGIENE.gzip_bytes_deterministic(HYGIENE.tar_bytes_deterministic(sorted(member_items)))


def _line_counts(am):
    raw_lines = 0
    if "raw.jsonl" in am:
        raw_lines = sum(1 for line in am["raw.jsonl"].decode("utf-8", "replace").splitlines() if line.strip())
    order_lines = len(am["order.txt"].decode("utf-8", "replace").splitlines()) if "order.txt" in am else 0
    timing = [b for rel, b in am.items() if rel.rsplit("/", 1)[-1].startswith("timing_")]
    return raw_lines, order_lines, len(timing), sum(len(b) for b in timing)


def _task_sort_key(task):
    return (task["run_id"], task["run_attempt"], JOB_RANK[task["job"]], task["task_id"])


def _max_member(member_map):
    best_name, best_size = None, -1
    for rel in sorted(member_map):
        size = len(member_map[rel])
        if size > best_size:
            best_name, best_size = rel, size
    _must(best_name is not None, "cannot compute max member of an empty archive")
    return best_size, best_name


def build_members_sha(data_members):
    lines = ["%s  %s\n" % (sha256_bytes(blob), rel) for rel, blob in sorted(data_members)]
    data = "".join(lines).encode("utf-8")
    _must(b"\r" not in data, "generated members.sha256 contains a CR byte")
    _must(len(data) < TIER2_FLOOR, "generated members.sha256 is %d bytes (>= %d tier-1 metadata limit)" % (len(data), TIER2_FLOOR))
    return data


def check_manifest_size(manifest_text, dispatch_count):
    """Fail closed unless manifest bytes < 200 KiB * dispatches and < 2 MiB total."""
    _must(not isinstance(dispatch_count, bool) and isinstance(dispatch_count, int) and dispatch_count >= 1,
          "manifest size check requires dispatch_count >= 1, got %r" % (dispatch_count,))
    if isinstance(manifest_text, str):
        data = manifest_text.encode("utf-8")
    elif isinstance(manifest_text, (bytes, bytearray)):
        data = bytes(manifest_text)
    else:
        fail("manifest size check requires text or bytes")
    size = len(data)
    per_dispatch = MANIFEST_DISPATCH_LIMIT * dispatch_count
    _must(size < per_dispatch, "manifest size %d bytes >= %d bytes (%d per dispatch * %d dispatch(es))"
          % (size, per_dispatch, MANIFEST_DISPATCH_LIMIT, dispatch_count))
    _must(size < MAX_UNCOMPRESSED, "manifest size %d bytes >= %d bytes (MAX_UNCOMPRESSED 2 MiB total)" % (size, MAX_UNCOMPRESSED))
    return size


def load_tasks(tasks_json, art_root):
    """Load/validate tasks-json, reject duplicate (run_id, job), return tasks in
    chronological order (run_id, run_attempt, job warm=0 repeat=1, task_id)."""
    path = pathlib.Path(tasks_json)
    _must(path.is_file(), "tasks-json not found: %s" % path)
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        fail("tasks-json is not valid UTF-8 JSON: %s" % exc)
    _must(isinstance(obj, dict) and set(obj.keys()) == {"tasks"}, "tasks-json must be an object with exactly the key 'tasks'")
    raw_tasks = obj["tasks"]
    _must(isinstance(raw_tasks, list) and raw_tasks, "tasks-json 'tasks' must be a non-empty list")
    root = pathlib.Path(art_root)
    _must(root.is_dir(), "art-root is not a directory: %s" % root)
    tasks, seen_ids, seen_labels, seen_run_jobs = [], set(), set(), set()
    for idx, raw in enumerate(raw_tasks):
        _must(isinstance(raw, dict), "tasks-json tasks[%d] is not an object" % idx)
        extra = sorted(set(raw.keys()) - _TASKJSON_KEYS)
        _must(not extra, "tasks-json tasks[%d] has unknown keys %s" % (idx, extra))
        for key in ("task_id", "dir", "run_label", "run_id", "job"):
            _must(key in raw, "tasks-json tasks[%d] is missing required key %r" % (idx, key))
        task_id = _safe_component(raw["task_id"], "tasks-json tasks[%d].task_id" % idx)
        _must(task_id not in seen_ids, "duplicate task_id %r" % task_id)
        seen_ids.add(task_id)
        run_label = _safe_component(raw["run_label"], "tasks-json tasks[%d].run_label" % idx)
        job = raw["job"]
        _must(job in JOBS, "tasks-json tasks[%d].job invalid: %r" % (idx, job))
        _must((run_label, job) not in seen_labels, "duplicate (run_label, job) = (%r, %r)" % (run_label, job))
        seen_labels.add((run_label, job))
        run_id = _positive_int(raw["run_id"], "tasks-json tasks[%d].run_id" % idx)
        run_attempt = _positive_int(raw.get("run_attempt", 1), "tasks-json tasks[%d].run_attempt" % idx)
        _must((run_id, job) not in seen_run_jobs,
              "duplicate (run_id, job) = (%r, %r) in tasks-json (regardless of run_attempt/label)" % (run_id, job))
        seen_run_jobs.add((run_id, job))
        expected_scenario = JOB_SCENARIO[job]
        scenario = raw.get("scenario")
        _must(scenario is None or scenario == expected_scenario,
              "tasks-json tasks[%d].scenario %r != %r for job %r" % (idx, scenario, expected_scenario, job))
        rel_dir = _safe_rel_path(raw["dir"], "tasks-json tasks[%d].dir" % idx)
        task_dir = root / rel_dir
        _must(not task_dir.is_symlink() and task_dir.is_dir(),
              "tasks-json tasks[%d].dir not a directory under art-root: %s" % (idx, rel_dir))
        artifact_dir = task_dir.name
        artifact_name = raw.get("artifact_name")
        if artifact_name is None:
            artifact_name = artifact_dir
        artifact_name = _safe_component(artifact_name, "tasks-json tasks[%d].artifact_name" % idx)
        repro = raw.get("reproduction_command")
        if repro is None:
            repro = "gh run download %d --name %s" % (run_id, artifact_name)
        _must(isinstance(repro, str) and repro.strip() and "\n" not in repro and "\r" not in repro,
              "tasks-json tasks[%d].reproduction_command must be a non-empty single-line string" % idx)
        tasks.append({"task_id": task_id, "dir": rel_dir, "task_dir": task_dir, "run_label": run_label,
                      "run_id": run_id, "run_attempt": run_attempt, "job": job, "scenario": expected_scenario,
                      "artifact_dir": artifact_dir, "artifact_name": artifact_name, "reproduction_command": repro})
    tasks.sort(key=_task_sort_key)
    return tasks


def _list_bin_dir(task_dir, bin_path):
    files, total = [], 0
    for root, dirs, names in os.walk(bin_path, followlinks=False):
        dirs.sort()
        for name in sorted(names):
            full = pathlib.Path(root) / name
            files.append(full.relative_to(task_dir).as_posix())
            try:
                if full.is_file() and not full.is_symlink():
                    total += full.stat().st_size
            except OSError:
                pass
    files.sort()
    return {"present": True, "files": files, "file_count": len(files), "total_bytes": total, "note": BIN_NOTE}


def walk_task_dir(task_dir):
    """Sorted (relpath, bytes) walk; excludes top-level bin/; fails on
    non-regular entries (symlinks etc.) elsewhere; ignores empty dirs."""
    task_dir = pathlib.Path(task_dir)
    bin_excluded = {"present": False, "files": [], "file_count": 0, "total_bytes": 0, "note": BIN_NOTE}
    files = []

    def visit(directory, prefix, top):
        nonlocal bin_excluded
        try:
            entries = sorted(directory.iterdir(), key=lambda p: p.name)
        except OSError as exc:
            fail("cannot list task dir %s: %s" % (prefix or ".", exc))
        for entry in entries:
            rel = prefix + entry.name
            if top and entry.name == "bin" and not entry.is_symlink() and entry.is_dir():
                bin_excluded = _list_bin_dir(task_dir, entry)
                continue
            _must(not entry.is_symlink(), "unexpected non-regular entry (symlink) in task dir: %s" % rel)
            if entry.is_dir():
                visit(entry, rel + "/", False)
                continue
            _must(entry.is_file(), "unexpected non-regular entry in task dir: %s" % rel)
            try:
                files.append((rel, entry.read_bytes()))
            except OSError as exc:
                fail("cannot read task member %s: %s" % (rel, exc))

    visit(task_dir, "", True)
    files.sort(key=lambda item: item[0])
    return bin_excluded, files


def _parse_machine(machine_bytes, task_id):
    if len(machine_bytes) > MAX_UNCOMPRESSED:
        _voider("task %s machine.txt is %d bytes > %d" % (task_id, len(machine_bytes), MAX_UNCOMPRESSED))
    try:
        text = machine_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        _voider("task %s machine.txt is not UTF-8 (%s)" % (task_id, exc))
    try:
        return text, CORE.parse_machine_class(text)
    except Exception as exc:  # noqa: BLE001
        _voider("task %s: %s" % (task_id, exc))


def _oversize_entry(task, archive_name, stem, rel, blob):
    excerpt = blob[:EXCERPT_LIMIT]
    return excerpt, {
        "archive": archive_name, "member": rel, "bytes": len(blob), "sha256": sha256_bytes(blob),
        "tier": "excluded_over_2MiB",
        "reason": ("uncompressed size %d bytes exceeds MAX_UNCOMPRESSED=%d bytes (2 MiB); excluded from the archive per the "
                   "per-file uncompressed artifact storage policy (CLAUDE.md; P624 design section 6)" % (len(blob), MAX_UNCOMPRESSED)),
        "reproduction_command": task["reproduction_command"], "excerpt_file": excerpt_rel(stem, rel),
        "excerpt_bytes": len(excerpt), "excerpt_sha256": sha256_bytes(excerpt),
        "excerpt_limit_bytes": EXCERPT_LIMIT, "persistent_medium_note": PERSISTENT_MEDIUM_NOTE}


def build_package(art_root, tasks_json, out_dir, source_commit, source_tree,
                  carrier_tree, archive_tag, carrier_branch="p624-slot", runner="ubuntu-latest"):
    """Pack task dirs into deterministic archives + excerpts + manifest under out_dir; returns manifest."""
    for name, value in (("source_commit", source_commit), ("source_tree", source_tree), ("carrier_tree", carrier_tree),
                        ("archive_tag", archive_tag), ("carrier_branch", carrier_branch), ("runner", runner)):
        _must(isinstance(value, str) and value.strip() and "\n" not in value and "\r" not in value,
              "%s must be a non-empty single-line string" % name)
    tasks = load_tasks(tasks_json, art_root)
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest_tasks, archives, oversize_excluded = [], {}, []
    archive_files, excerpt_files, heads, real_hosts = {}, {}, set(), set()
    for task in tasks:
        task_id, run_label, job = task["task_id"], task["run_label"], task["job"]
        archive_name = "p624-%s-%s.tar.gz" % (run_label, job)
        stem = archive_name[:-7]
        bin_excluded, file_list = walk_task_dir(task["task_dir"])
        file_map = dict(file_list)
        _must(MEMBERS_FILE not in file_map, "task %s has a reserved top-level member %s" % (task_id, MEMBERS_FILE))
        _must("machine.txt" in file_map,
              "VOID: machine.txt missing or CPU class undefined/unparsed: task %s has no machine.txt" % task_id)
        machine_text, class_key = _parse_machine(file_map["machine.txt"], task_id)
        host_bytes = file_map.get("host.txt")
        _must(host_bytes is not None, "task %s has no host.txt" % task_id)
        _must(len(host_bytes) <= MAX_UNCOMPRESSED, "task %s host.txt exceeds 2 MiB" % task_id)
        try:
            host_text = host_bytes.decode("utf-8").strip()
        except UnicodeDecodeError as exc:
            fail("task %s host.txt is not UTF-8: %s" % (task_id, exc))
        _must(host_text and host_text != HOST_MARKER, "task %s host.txt is empty or equals the masking marker" % task_id)
        real_hosts.add(host_text)
        if "=" in host_text:
            token = host_text.split("=", 1)[1].strip()
            if token:
                real_hosts.add(token)
        fields = CORE.parse_machine_fields(machine_text)
        git_head = (fields.get("git HEAD") or "").strip()
        _must(git_head, "task %s machine.txt missing non-empty git HEAD" % task_id)
        heads.add(git_head)
        lock_line = (fields.get("Cargo.lock SHA-256") or "").strip()
        cargo_lock_sha = lock_line.split()[0] if lock_line else ""
        _must(cargo_lock_sha, "task %s machine.txt missing Cargo.lock SHA-256" % task_id)
        cpu_raw = fields.get("cpu")
        cpu_model_raw = fields.get("cpu_model")
        if cpu_model_raw is None:
            cpu_model_raw = cpu_raw
        class_scope = CLASS_SCOPE_9V74 if class_key == CORE.P609_WARM_CLASS else CLASS_SCOPE_OTHER
        manifest_tasks.append({
            "task_id": task_id, "run_label": run_label, "run_id": task["run_id"], "run_attempt": task["run_attempt"],
            "job": job, "scenario": task["scenario"], "archive": archive_name, "artifact_dir": task["artifact_dir"],
            "artifact_name": task["artifact_name"], "reproduction_command": task["reproduction_command"],
            "bin_dir_excluded": bin_excluded, "class_key": class_key, "class_scope": class_scope,
            "cpu_model": cpu_model_raw, "cpu": cpu_raw, "cpu_vcpus": fields.get("cpu_vcpus"),
            "cpu_flags": fields.get("cpu_flags"), "cpu_microcode": fields.get("cpu_microcode"),
            "kernel": fields.get("kernel"), "thp_enabled": fields.get("THP enabled"),
            "thp_defrag": fields.get("THP defrag"), "numa": fields.get("NUMA"), "runner_image": fields.get("runner_image"),
            "dispatch_seed": fields.get("dispatch_seed"), "repeat": fields.get("repeat"),
            "features": fields.get("features"), "rustc": fields.get("rustc"), "git_head": git_head,
            "cargo_lock_sha256": cargo_lock_sha, "memtotal": fields.get("MemTotal"), "host": HOST_MARKER,
            "host_member_sha256": sha256_bytes(host_bytes)})
        included, local_oversize = [], []
        for rel, blob in file_list:
            tier = classify_size(len(blob))
            if tier is None:
                excerpt, entry = _oversize_entry(task, archive_name, stem, rel, blob)
                _must(entry["excerpt_file"] not in excerpt_files, "excerpt file name collision for %s" % entry["excerpt_file"])
                excerpt_files[entry["excerpt_file"]] = excerpt
                oversize_excluded.append(entry)
                local_oversize.append(entry)
                continue
            included.append((rel, blob, tier, storage_for_tier(tier)))
        included.sort(key=lambda item: item[0])
        data_items = [(rel, blob) for rel, blob, _t, _s in included]
        data_map = dict(data_items)
        members_blob = build_members_sha(data_items)
        archive_members = data_items + [(MEMBERS_FILE, members_blob)]
        gz = archive_gz_bytes(archive_members)
        archive_files[archive_name] = gz
        raw_lines, order_lines, timing_count, timing_bytes = _line_counts(data_map)
        tier1 = [x for x in included if x[2] == 1]
        tier2 = [x for x in included if x[2] == 2]
        max_size, max_name = _max_member(dict(archive_members))
        archives[archive_name] = {
            "file": archive_name, "task_id": task_id, "run_label": run_label, "run_id": task["run_id"],
            "run_attempt": task["run_attempt"], "job": job, "scenario": task["scenario"],
            "artifact_dir": task["artifact_dir"], "artifact_name": task["artifact_name"],
            "class_key": class_key, "class_scope": class_scope, "bytes": len(gz), "sha256": sha256_bytes(gz),
            "members_file": MEMBERS_FILE, "members_sha256": sha256_bytes(members_blob),
            "member_count": len(archive_members), "data_member_count": len(data_items),
            "uncompressed_bytes": sum(len(b) for _r, b in data_items),
            "max_member_uncompressed_bytes": max_size, "max_member": max_name,
            "raw_jsonl_lines": raw_lines, "order_lines": order_lines, "timing_member_count": timing_count,
            "timing_member_bytes": timing_bytes, "tier1_members": len(tier1), "tier2_members": len(tier2),
            "tier1_bytes": sum(len(x[1]) for x in tier1), "tier2_bytes": sum(len(x[1]) for x in tier2),
            "oversize_excluded_count": len(local_oversize),
            "oversize_excluded_bytes": sum(e["bytes"] for e in local_oversize)}
    _must(len(heads) == 1, "machine.txt git HEAD is not one commit across all tasks: %s" % sorted(heads))
    man = {"schema": MANIFEST_SCHEMA, "source_commit": source_commit, "source_tree": source_tree,
           "carrier_commit": next(iter(heads)), "carrier_tree": carrier_tree, "carrier_branch": carrier_branch,
           "carrier_archive_tag": archive_tag, "runner": runner, "host_mask": HOST_MARKER, "tasks": manifest_tasks,
           "archives": archives, "oversize_excluded": oversize_excluded,
           "storage_policy": STORAGE_POLICY, "artifacts_retention_warning": RETENTION_WARNING,
           "pack_rules": PACK_RULES, "note": MANIFEST_NOTE}
    manifest_text = json.dumps(man, separators=(",", ":"), sort_keys=True) + "\n"
    _must("\r" not in manifest_text, "generated manifest contains CR bytes")
    check_manifest_size(manifest_text, len({t["run_id"] for t in manifest_tasks}))
    for host_value in sorted(real_hosts):
        _must(not host_value or host_value not in manifest_text, "VOID: real runner hostname from host.txt leaked into manifest")
    for name, gz in sorted(archive_files.items()):
        (out / name).write_bytes(gz)
    for rel, blob in sorted(excerpt_files.items()):
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)
    (out / MANIFEST_NAME).write_bytes(manifest_text.encode("utf-8"))
    return man


def _read_archive_members(archive_path):
    out = {}
    try:
        with tarfile.open(archive_path, mode="r:gz") as tf:
            for info in tf.getmembers():
                _must(info.isfile(), "--check: archive %s has non-regular member %r" % (archive_path.name, info.name))
                rel = _safe_rel_path(info.name, "archive member of %s" % archive_path.name)
                _must(rel not in out, "--check: duplicate archive member %r in %s" % (rel, archive_path.name))
                handle = tf.extractfile(info)
                _must(handle is not None, "--check: cannot read member %r in %s" % (rel, archive_path.name))
                blob = handle.read()
                _must(len(blob) == info.size, "--check: member %r size mismatch in %s" % (rel, archive_path.name))
                _must(len(blob) <= MAX_UNCOMPRESSED, "--check: no member may exceed 2 MiB: %r in %s is %d bytes"
                      % (rel, archive_path.name, len(blob)))
                out[rel] = blob
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        fail("--check: cannot read archive %s: %s" % (archive_path.name, exc))
    return out


def _parse_members_sha(members_blob, archive_name, all_members):
    _must(b"\r" not in members_blob, "--check: %s members.sha256 contains CR bytes" % archive_name)
    try:
        text = members_blob.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail("--check: %s members.sha256 is not UTF-8: %s" % (archive_name, exc))
    _must(text.endswith("\n"), "--check: %s members.sha256 is missing its trailing LF" % archive_name)
    lines = text[:-1].split("\n")
    entries, names = [], []
    for line in lines:
        m = _MEMBERS_LINE_RE.match(line)
        _must(m is not None, "--check: %s members.sha256 malformed line %r" % (archive_name, line))
        digest, rel = m.group(1), m.group(2)
        _safe_rel_path(rel, "%s members.sha256 path" % archive_name)
        _must(rel != MEMBERS_FILE, "--check: %s members.sha256 lists itself" % archive_name)
        entries.append((rel, digest))
        names.append(rel)
    _must(names == sorted(names) and len(set(names)) == len(names),
          "--check: %s members.sha256 names are not strictly sorted with no duplicates" % archive_name)
    expected = set(all_members.keys()) - {MEMBERS_FILE}
    _must(set(names) == expected, "--check: %s members.sha256 name set mismatch: missing=%s extra=%s"
          % (archive_name, sorted(expected - set(names)), sorted(set(names) - expected)))
    for rel, digest in entries:
        _must(digest == sha256_bytes(all_members[rel]), "--check: %s members.sha256 sha256 mismatch for %s" % (archive_name, rel))
    return entries


def _check_bin_excluded(bin_excluded, task_id):
    _must(isinstance(bin_excluded, dict) and set(bin_excluded.keys()) == BIN_KEYS,
          "--check: task %s bin_dir_excluded key set mismatch" % task_id)
    _must(isinstance(bin_excluded["present"], bool), "--check: task %s bin_dir_excluded.present is not bool" % task_id)
    files = bin_excluded["files"]
    _must(isinstance(files, list), "--check: task %s bin_dir_excluded.files is not a list" % task_id)
    for rel in files:
        _safe_rel_path(rel, "task %s bin_dir_excluded.files" % task_id)
        _must(rel.startswith("bin/"), "--check: task %s bin_dir_excluded.files has non-bin entry %r" % (task_id, rel))
    _must(files == sorted(files), "--check: task %s bin_dir_excluded.files is not sorted" % task_id)
    _must(bin_excluded["file_count"] == len(files), "--check: task %s bin_dir_excluded.file_count mismatch" % task_id)
    total = bin_excluded["total_bytes"]
    _must(not isinstance(total, bool) and isinstance(total, int) and total >= 0,
          "--check: task %s bin_dir_excluded.total_bytes invalid" % task_id)
    _must(isinstance(bin_excluded["note"], str) and bin_excluded["note"],
          "--check: task %s bin_dir_excluded.note invalid" % task_id)


def _check_task(task, man, seen_ids, seen_labels, seen_run_jobs, task_by_archive):
    _must(isinstance(task, dict) and set(task.keys()) == TASK_KEYS,
          "--check: manifest task key set mismatch: %r" % (sorted(task.keys()) if isinstance(task, dict) else task))
    task_id = _safe_component(task["task_id"], "--check task_id")
    _must(task_id not in seen_ids, "--check: duplicate task_id %r" % task_id)
    seen_ids.add(task_id)
    run_label = _safe_component(task["run_label"], "--check run_label")
    job = task["job"]
    _must(job in JOBS, "--check: task %s job %r invalid" % (task_id, job))
    _must((run_label, job) not in seen_labels, "--check: duplicate (run_label, job) = (%r, %r)" % (run_label, job))
    seen_labels.add((run_label, job))
    run_id = _positive_int(task["run_id"], "--check task %s run_id" % task_id)
    _positive_int(task["run_attempt"], "--check task %s run_attempt" % task_id)
    _must((run_id, job) not in seen_run_jobs, "--check: duplicate (run_id, job) = (%r, %r)" % (run_id, job))
    seen_run_jobs.add((run_id, job))
    _must(task["scenario"] == JOB_SCENARIO[job], "--check: task %s scenario %r != %r" % (task_id, task["scenario"], JOB_SCENARIO[job]))
    archive_name = "p624-%s-%s.tar.gz" % (run_label, job)
    _must(task["archive"] == archive_name, "--check: task %s archive %r != %r" % (task_id, task["archive"], archive_name))
    _must(archive_name not in task_by_archive, "--check: duplicate archive name %r" % archive_name)
    task_by_archive[archive_name] = task
    for key in ("artifact_dir", "artifact_name"):
        _safe_component(task[key], "--check task %s %s" % (task_id, key))
    repro = task["reproduction_command"]
    _must(isinstance(repro, str) and repro.strip() and "\r" not in repro and "\n" not in repro,
          "--check: task %s reproduction_command invalid" % task_id)
    _check_bin_excluded(task["bin_dir_excluded"], task_id)
    _must(isinstance(task["class_key"], str) and task["class_key"].strip(), "--check: task %s class_key must be non-empty" % task_id)
    expected_scope = CLASS_SCOPE_9V74 if task["class_key"] == CORE.P609_WARM_CLASS else CLASS_SCOPE_OTHER
    _must(task["class_scope"] == expected_scope, "--check: task %s class_scope %r != %r" % (task_id, task["class_scope"], expected_scope))
    _must(task["host"] == HOST_MARKER, "--check: task %s host %r != HOST_MARKER" % (task_id, task["host"]))
    _must(isinstance(task["host_member_sha256"], str) and _HEX64_RE.match(task["host_member_sha256"]) is not None,
          "--check: task %s host_member_sha256 is not 64-hex" % task_id)
    _must(isinstance(task["git_head"], str) and task["git_head"].strip(), "--check: task %s git_head must be non-empty" % task_id)
    _must(task["git_head"] == man["carrier_commit"], "--check: task %s git_head %r != manifest carrier_commit %r"
          % (task_id, task["git_head"], man["carrier_commit"]))


def _check_archive(archive_name, task, archives, results, real_hosts):
    task_id = task["task_id"]
    archive_path = results / archive_name
    _must(archive_path.is_file(), "--check: missing archive file %s" % archive_name)
    archive_bytes = archive_path.read_bytes()
    arc = archives[archive_name]
    _must(isinstance(arc, dict) and set(arc.keys()) == ARCHIVE_KEYS, "--check: archives[%s] key set mismatch" % archive_name)
    _must(arc["file"] == archive_name, "--check: archives[%s] file %r != %r" % (archive_name, arc["file"], archive_name))
    _must(arc["bytes"] == len(archive_bytes), "--check: archive %s bytes %r != %d" % (archive_name, arc["bytes"], len(archive_bytes)))
    _must(arc["sha256"] == sha256_bytes(archive_bytes), "--check: archive %s sha256 %r != %s"
          % (archive_name, arc["sha256"], sha256_bytes(archive_bytes)))
    am = _read_archive_members(archive_path)
    _must(MEMBERS_FILE in am, "--check: archive %s is missing the generated %s member" % (archive_name, MEMBERS_FILE))
    members_blob = am[MEMBERS_FILE]
    _must(len(members_blob) < TIER2_FLOOR, "--check: archive %s members.sha256 is %d bytes (>= %d tier-1 metadata limit)"
          % (archive_name, len(members_blob), TIER2_FLOOR))
    data_map = {rel: blob for rel, blob in am.items() if rel != MEMBERS_FILE}
    _parse_members_sha(members_blob, archive_name, am)
    for rel in sorted(data_map):
        _must(not rel.startswith("bin/"), "--check: top-level bin/ member present in archive %s: %s" % (archive_name, rel))
    tier_counts = {1: [], 2: []}
    for rel, blob in sorted(data_map.items()):
        tier = classify_size(len(blob))
        _must(tier is not None, "--check: no data member may exceed 2 MiB: %s in %s is %d bytes" % (rel, archive_name, len(blob)))
        tier_counts[tier].append(rel)
    _must("machine.txt" in data_map,
          "--check: VOID: machine.txt missing or CPU class undefined/unparsed: %s has no machine.txt member" % archive_name)
    try:
        machine_text = data_map["machine.txt"].decode("utf-8")
    except UnicodeDecodeError as exc:
        _voider("%s machine.txt is not UTF-8 (%s)" % (archive_name, exc))
    try:
        parsed_class = CORE.parse_machine_class(machine_text)
    except Exception as exc:  # noqa: BLE001
        _voider("%s machine.txt: %s" % (archive_name, exc))
    _must(parsed_class == task["class_key"],
          "VOID: machine.txt missing or CPU class undefined/unparsed: task %s archive class %r != manifest class %r"
          % (task_id, parsed_class, task["class_key"]))
    _must("host.txt" in data_map, "--check: archive %s has no host.txt member" % archive_name)
    host_bytes = data_map["host.txt"]
    _must(sha256_bytes(host_bytes) == task["host_member_sha256"], "--check: task %s host_member_sha256 mismatch" % task_id)
    try:
        host_text = host_bytes.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        fail("--check: task %s host.txt is not UTF-8: %s" % (task_id, exc))
    _must(host_text and host_text != HOST_MARKER, "--check: task %s host.txt empty or equals HOST_MARKER" % task_id)
    real_hosts.add(host_text)
    if "=" in host_text:
        token = host_text.split("=", 1)[1].strip()
        if token:
            real_hosts.add(token)
    raw_lines, order_lines, timing_count, timing_bytes = _line_counts(data_map)
    max_size, max_name = _max_member(am)
    expected = {
        "file": archive_name, "task_id": task_id, "run_label": task["run_label"], "run_id": task["run_id"],
        "run_attempt": task["run_attempt"], "job": task["job"], "scenario": task["scenario"],
        "artifact_dir": task["artifact_dir"], "artifact_name": task["artifact_name"],
        "class_key": task["class_key"], "class_scope": task["class_scope"], "bytes": len(archive_bytes),
        "sha256": sha256_bytes(archive_bytes), "members_file": MEMBERS_FILE,
        "members_sha256": sha256_bytes(members_blob), "member_count": len(am), "data_member_count": len(data_map),
        "uncompressed_bytes": sum(len(b) for b in data_map.values()),
        "max_member_uncompressed_bytes": max_size, "max_member": max_name,
        "raw_jsonl_lines": raw_lines, "order_lines": order_lines,
        "timing_member_count": timing_count, "timing_member_bytes": timing_bytes,
        "tier1_members": len(tier_counts[1]), "tier2_members": len(tier_counts[2]),
        "tier1_bytes": sum(len(data_map[r]) for r in tier_counts[1]),
        "tier2_bytes": sum(len(data_map[r]) for r in tier_counts[2])}
    return am, data_map, expected


def _check_oversize_entry(entry, task_archives, extracted, data_names, results):
    _must(isinstance(entry, dict) and set(entry.keys()) == OVERSIZE_KEYS, "--check: oversize_excluded entry key set mismatch")
    archive_name = entry["archive"]
    _must(archive_name in task_archives, "--check: oversize entry references unknown archive %r" % archive_name)
    member_rel = _safe_rel_path(entry["member"], "--check oversize member")
    stem = archive_name[:-7]
    _must(entry["tier"] == "excluded_over_2MiB", "--check: oversize %s tier %r invalid" % (member_rel, entry["tier"]))
    size = entry["bytes"]
    _must(not isinstance(size, bool) and isinstance(size, int) and size > MAX_UNCOMPRESSED,
          "--check: oversize %s bytes %r must exceed %d" % (member_rel, size, MAX_UNCOMPRESSED))
    _must(isinstance(entry["sha256"], str) and _HEX64_RE.match(entry["sha256"]) is not None,
          "--check: oversize %s sha256 is not 64-hex" % member_rel)
    for keyname in ("reason", "reproduction_command", "persistent_medium_note"):
        _must(isinstance(entry[keyname], str) and entry[keyname].strip(),
              "--check: oversize %s %s must be non-empty" % (member_rel, keyname))
    _must(entry["excerpt_limit_bytes"] == EXCERPT_LIMIT, "--check: oversize %s excerpt_limit_bytes %r != %d"
          % (member_rel, entry["excerpt_limit_bytes"], EXCERPT_LIMIT))
    excerpt_file = _safe_rel_path(entry["excerpt_file"], "--check oversize excerpt_file")
    _must(excerpt_file == excerpt_rel(stem, member_rel), "--check: oversize %s excerpt_file %r != %r"
          % (member_rel, excerpt_file, excerpt_rel(stem, member_rel)))
    epath = results / excerpt_file
    _must(epath.is_file(), "--check: missing oversize excerpt file %s" % excerpt_file)
    ebytes = epath.read_bytes()
    _must(len(ebytes) <= EXCERPT_LIMIT, "--check: oversize excerpt %s is %d bytes > %d" % (excerpt_file, len(ebytes), EXCERPT_LIMIT))
    _must(entry["excerpt_bytes"] == len(ebytes), "--check: oversize %s excerpt_bytes %r != %d"
          % (member_rel, entry["excerpt_bytes"], len(ebytes)))
    _must(len(ebytes) == min(size, EXCERPT_LIMIT), "--check: oversize %s excerpt length %d != %d"
          % (member_rel, len(ebytes), min(size, EXCERPT_LIMIT)))
    _must(isinstance(entry["excerpt_sha256"], str) and entry["excerpt_sha256"] == sha256_bytes(ebytes),
          "--check: oversize %s excerpt_sha256 mismatch" % member_rel)
    _must(member_rel not in data_names[archive_name],
          "--check: excluded oversize member %s is listed as an archive data member in %s" % (member_rel, archive_name))
    _must(member_rel not in extracted[archive_name],
          "--check: excluded oversize member %s still present in archive %s" % (member_rel, archive_name))
    return archive_name, member_rel


def verify_package(results_dir):
    """Full --check validation; returns the manifest dict or raises SystemExit on any mismatch."""
    results = pathlib.Path(results_dir)
    _must(results.is_dir(), "--check: results dir not found: %s" % results)
    manifest_path = results / MANIFEST_NAME
    _must(manifest_path.is_file(), "--check: missing %s" % MANIFEST_NAME)
    raw_manifest = manifest_path.read_bytes()
    _must(b"\r" not in raw_manifest, "--check: CR byte in %s" % MANIFEST_NAME)
    try:
        manifest_text = raw_manifest.decode("utf-8")
        man = json.loads(manifest_text)
    except Exception as exc:  # noqa: BLE001
        fail("--check: %s is not valid UTF-8 JSON: %s" % (MANIFEST_NAME, exc))
    _must(isinstance(man, dict), "--check: manifest is not a JSON object")
    _must(set(man.keys()) == MANIFEST_KEYS, "--check: manifest key set mismatch: missing=%s extra=%s"
          % (sorted(MANIFEST_KEYS - set(man.keys())), sorted(set(man.keys()) - MANIFEST_KEYS)))
    _must(man["schema"] == MANIFEST_SCHEMA, "--check: schema %r != %r" % (man["schema"], MANIFEST_SCHEMA))
    _must(man["host_mask"] == HOST_MARKER, "--check: host_mask %r != %r" % (man["host_mask"], HOST_MARKER))
    for key in ("source_commit", "source_tree", "carrier_commit", "carrier_tree", "carrier_branch",
                "carrier_archive_tag", "runner", "artifacts_retention_warning", "note"):
        _must(isinstance(man[key], str) and man[key].strip(), "--check: manifest %s must be a non-empty string" % key)
    for key in ("storage_policy", "pack_rules"):
        _must(isinstance(man[key], dict) and man[key], "--check: manifest %s must be a non-empty object" % key)
    tasks, archives, oversize = man["tasks"], man["archives"], man["oversize_excluded"]
    _must(isinstance(tasks, list) and tasks, "--check: manifest tasks must be a non-empty list")
    _must(isinstance(archives, dict) and archives, "--check: manifest archives must be an object")
    _must(isinstance(oversize, list), "--check: oversize_excluded must be a list")
    seen_ids, seen_labels, seen_run_jobs, task_by_archive, real_hosts = set(), set(), set(), {}, set()
    for task in tasks:
        _check_task(task, man, seen_ids, seen_labels, seen_run_jobs, task_by_archive)
    ordered_ids = [(t["run_id"], t["run_attempt"], JOB_RANK[t["job"]], t["task_id"]) for t in tasks]
    _must(ordered_ids == sorted(ordered_ids),
          "--check: manifest tasks are not in chronological order (run_id, run_attempt, job warm=0 repeat=1, task_id)")
    check_manifest_size(raw_manifest, len({t["run_id"] for t in tasks}))
    task_archives = set(task_by_archive.keys())
    _must(set(archives.keys()) == task_archives, "--check: archives key set mismatch: missing=%s extra=%s"
          % (sorted(task_archives - set(archives.keys())), sorted(set(archives.keys()) - task_archives)))
    actual_archives = sorted(p.name for p in results.iterdir() if p.is_file() and p.name.endswith(".tar.gz"))
    _must(set(actual_archives) == task_archives, "--check: archive file set mismatch: missing=%s extra=%s"
          % (sorted(task_archives - set(actual_archives)), sorted(set(actual_archives) - task_archives)))
    extracted, data_names, expected_by_archive = {}, {}, {}
    for archive_name in sorted(task_archives):
        am, data_map, expected = _check_archive(archive_name, task_by_archive[archive_name], archives, results, real_hosts)
        extracted[archive_name] = am
        data_names[archive_name] = data_map
        expected_by_archive[archive_name] = expected
    ov_by_archive, seen_oversize = {}, set()
    for entry in oversize:
        archive_name, member_rel = _check_oversize_entry(entry, task_archives, extracted, data_names, results)
        key = (archive_name, member_rel)
        _must(key not in seen_oversize, "--check: duplicate oversize entry %r" % (key,))
        seen_oversize.add(key)
        ov_by_archive.setdefault(archive_name, []).append(entry)
    for archive_name in sorted(task_archives):
        arc = archives[archive_name]
        expected = expected_by_archive[archive_name]
        ov = ov_by_archive.get(archive_name, [])
        expected["oversize_excluded_count"] = len(ov)
        expected["oversize_excluded_bytes"] = sum(e["bytes"] for e in ov)
        if arc != expected:
            diff = sorted(k for k in ARCHIVE_KEYS if arc.get(k) != expected.get(k))
            fail("--check: archives[%s] disagrees with recomputed values: %s" % (archive_name, diff))
    for host_value in sorted(real_hosts):
        _must(not host_value or host_value not in manifest_text, "--check: manifest leaks the real runner hostname from host.txt")
    return man


def _extract_all(man, results, tmpdir):
    root = pathlib.Path(tmpdir)
    root.mkdir(parents=True, exist_ok=True)
    out = {}
    for task in man["tasks"]:
        dest = root / task["task_id"]
        dest.mkdir(parents=True, exist_ok=True)
        try:
            with tarfile.open(results / task["archive"], mode="r:gz") as tf:
                for info in tf.getmembers():
                    _must(info.isfile(), "extract: non-regular member %r in %s" % (info.name, task["archive"]))
                    rel = _safe_rel_path(info.name, "extract member")
                    if rel == MEMBERS_FILE:
                        continue  # generated in-archive metadata, not a task data file
                    target = dest / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    handle = tf.extractfile(info)
                    _must(handle is not None, "extract: cannot read member %r" % rel)
                    target.write_bytes(handle.read())
        except SystemExit:
            raise
        except Exception as exc:  # noqa: BLE001
            fail("extract: cannot extract %s: %s" % (task["archive"], exc))
        out[task["task_id"]] = dest
    return out


def extract_task_archives(results_dir, tmpdir):
    """Verify the package and extract each task archive's data members into
    tmpdir/<task_id>/ (generated members.sha256 skipped); returns {task_id: path}."""
    return _extract_all(verify_package(results_dir), pathlib.Path(results_dir), tmpdir)


def load_package(results_dir, tmpdir):
    """Verify, then extract data members into tmpdir/<task_id>/; returns
    {manifest, tasks (records + extract_dir), task_dirs, archives, oversize_excluded}."""
    results = pathlib.Path(results_dir)
    man = verify_package(results)
    dirs = _extract_all(man, results, tmpdir)
    tasks = []
    for task in man["tasks"]:
        row = dict(task)
        row["extract_dir"] = str(dirs[task["task_id"]])
        tasks.append(row)
    return {"manifest": man, "tasks": tasks, "task_dirs": dirs, "archives": man["archives"],
            "oversize_excluded": man["oversize_excluded"]}
