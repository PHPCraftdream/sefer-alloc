#!/usr/bin/env python3
"""P624 results packer CLI (task #547): thin build/check/selftest front end.

Design: docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2, sections 5/6/7). Manifest schema "p624-results-manifest.v2"; see
docs/perf/p624/p624_pack_manifest.py for the format, build/verify/extract API
and docs/perf/p624/p624_pack_selftest.py for --selftest. Standard library
only; never executes a binary. Run with
`python -B -I -X utf8 docs/perf/p624/p624_pack_results.py ...`.

Re-exports every public name of p624_pack_manifest (HOST_MARKER,
MAX_UNCOMPRESSED, EXCERPT_LIMIT, TIER2_FLOOR, MANIFEST_DISPATCH_LIMIT,
MANIFEST_NAME, MANIFEST_SCHEMA, MEMBERS_FILE, build_package, verify_package,
extract_task_archives, load_package, classify_size, storage_for_tier,
archive_gz_bytes, load_tasks, check_manifest_size, ...) so existing call
sites (p624_results_digest.py, p624_coverage_plan.py, selftests) work with no
API break.

CLI: build --art-root DIR --tasks-json FILE --source-commit SHA --source-tree
SHA --carrier-tree SHA --archive-tag TAG [--carrier-branch p624-slot]
[--runner ubuntu-latest] [--out-dir docs/perf/p624/results]; --check --results
DIR; --selftest.
"""
import argparse
import importlib.util
import pathlib
import sys
import types

HERE = pathlib.Path(__file__).resolve().parent


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


MANIFEST = _load_module("p624_pack_manifest", HERE / "p624_pack_manifest.py")
for _name in dir(MANIFEST):
    _value = getattr(MANIFEST, _name)
    if not _name.startswith("_") and not isinstance(_value, types.ModuleType):
        globals()[_name] = _value
_must = MANIFEST._must

_SELFTEST_MOD = None


def _selftest_module():
    global _SELFTEST_MOD
    if _SELFTEST_MOD is None:
        _SELFTEST_MOD = _load_module("p624_pack_selftest", HERE / "p624_pack_selftest.py")
    return _SELFTEST_MOD


def cmd_selftest():
    return _selftest_module().cmd_selftest(cli_main=main)


def main(argv=None):
    ap = argparse.ArgumentParser(description="P624 results packer: task dirs -> deterministic tar.gz archives + oversize excerpts + manifest")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--results", help="results dir for --check")
    ap.add_argument("--art-root", help="dir containing task dirs")
    ap.add_argument("--tasks-json", help="tasks-json metadata file")
    ap.add_argument("--source-commit")
    ap.add_argument("--source-tree")
    ap.add_argument("--carrier-tree")
    ap.add_argument("--archive-tag")
    ap.add_argument("--carrier-branch", default="p624-slot")
    ap.add_argument("--runner", default="ubuntu-latest")
    ap.add_argument("--out-dir", default="docs/perf/p624/results")
    args = ap.parse_args(argv)
    if args.selftest:
        return cmd_selftest()
    if args.check:
        _must(args.results, "--check requires --results DIR")
        man = verify_package(args.results)
        data_members = sum(a["data_member_count"] for a in man["archives"].values())
        print("p624_pack_results --check: PASS (%d tasks, %d archives, %d data members, %d archive members incl. members.sha256, "
              "%d oversize excluded; carrier_commit=%s)"
              % (len(man["tasks"]), len(man["archives"]), data_members,
                 sum(a["member_count"] for a in man["archives"].values()), len(man["oversize_excluded"]), man["carrier_commit"]))
        return 0
    required = (("art_root", "--art-root"), ("tasks_json", "--tasks-json"), ("source_commit", "--source-commit"),
                ("source_tree", "--source-tree"), ("carrier_tree", "--carrier-tree"), ("archive_tag", "--archive-tag"))
    missing = [flag for attr, flag in required if getattr(args, attr) is None]
    _must(not missing, "build requires %s" % ", ".join(missing))
    man = build_package(art_root=args.art_root, tasks_json=args.tasks_json, out_dir=args.out_dir,
                        source_commit=args.source_commit, source_tree=args.source_tree, carrier_tree=args.carrier_tree,
                        archive_tag=args.archive_tag, carrier_branch=args.carrier_branch, runner=args.runner)
    data_members = sum(a["data_member_count"] for a in man["archives"].values())
    print("p624_pack_results build: wrote %d archives (%d data members, %d archive members incl. members.sha256), "
          "%d oversize excerpts, %s under %s (carrier_commit=%s)"
          % (len(man["archives"]), data_members, sum(a["member_count"] for a in man["archives"].values()),
             len(man["oversize_excluded"]), MANIFEST_NAME, args.out_dir, man["carrier_commit"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
