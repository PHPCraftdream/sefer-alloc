#!/usr/bin/env python3
"""P624 results packer selftest (task #547): deterministic manifest v2,
members.sha256, oversize excerpts, chronology and manifest size bound.

P617 read-only fixture archive is packed into temp dirs only; temp dirs are
deleted on exit. Run with
`python -B -I -X utf8 docs/perf/p624/p624_pack_results.py --selftest`.
"""
import contextlib
import importlib.util
import io
import json
import pathlib
import shutil
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


MAN = _load_module("p624_pack_manifest", HERE / "p624_pack_manifest.py")
sha256_bytes = MAN.sha256_bytes
P617_FIXTURE_ARCHIVE = HERE.parent / "p617" / "results" / "p617-run2-warm.tar.gz"
SELFTEST_MEMBERS = ("raw.jsonl", "machine.txt", "host.txt", "bin.sha256", "order.txt")
SELFTEST_P617_CLASS = "AMD EPYC 7763 64-Core Processor"
SELFTEST_RUN_ID = 50691168885
SELFTEST_TASKS = [{"task_id": "run2-warm", "dir": "p617-run2-warm", "run_label": "run2",
                   "run_id": SELFTEST_RUN_ID, "job": "warm"}]
VOID_NEEDLE = "VOID: machine.txt missing or CPU class undefined/unparsed"
_CLI_MAIN = None


def _cli_main():
    global _CLI_MAIN
    if _CLI_MAIN is None:
        mod = _load_module("p624_pack_results_cli", HERE / "p624_pack_results.py")
        _CLI_MAIN = mod.main
    return _CLI_MAIN


def _copy_fixture_members(dest, source_archive):
    if not source_archive.is_file():
        MAN.fail("--selftest: read-only P617 fixture archive not found: %s" % source_archive)
    dest.mkdir(parents=True, exist_ok=True)
    found = {}
    try:
        with tarfile.open(source_archive, mode="r:gz") as tf:
            by_name = {m.name: m for m in tf.getmembers()}
            for name in SELFTEST_MEMBERS:
                info = by_name.get(name)
                if info is None or not info.isfile():
                    MAN.fail("--selftest: P617 fixture archive lacks member %s" % name)
                found[name] = tf.extractfile(info).read()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        MAN.fail("--selftest: cannot read P617 fixture archive: %s" % exc)
    for name, blob in found.items():
        (dest / name).write_bytes(blob)
    return found


def _write_tasks_json(path, tasks):
    path.write_bytes((json.dumps({"tasks": tasks}, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def _tree_bytes(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(pathlib.Path(root).rglob("*")) if p.is_file()}


def _selftest_build(art_root, tasks_json, out_dir):
    return MAN.build_package(art_root=art_root, tasks_json=tasks_json, out_dir=out_dir, source_commit="0" * 40,
                             source_tree="1" * 40, carrier_tree="2" * 40, archive_tag="archive/p624-selftest",
                             carrier_branch="p624-slot", runner="ubuntu-latest")


def _eq(got, want, label):
    MAN._must(got == want, "--selftest: %s: %r != %r" % (label, got, want))


def _expect_fail(fn, needle, label):
    try:
        fn()
    except SystemExit as exc:
        MAN._must(needle in str(exc), "--selftest: %s wrong failure message (expected %r): %s" % (label, needle, exc))
        return
    MAN.fail("--selftest: %s did not fail closed (expected %r)" % (label, needle))


def _check_cli_ok(results_dir, label, cli_main):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli_main(["--check", "--results", str(results_dir)])
    MAN._must(rc == 0 and "PASS" in buf.getvalue(), "--selftest: --check CLI failed for %s (rc=%r)" % (label, rc))


def _archive_map(archive_path):
    with tarfile.open(archive_path, mode="r:gz") as tf:
        names = tf.getnames()
        blobs = {m.name: tf.extractfile(m).read() for m in tf.getmembers()}
    return names, blobs


def _expected_members_sha(blobs):
    data = {rel: blob for rel, blob in blobs.items() if rel != MAN.MEMBERS_FILE}
    return ("".join("%s  %s\n" % (sha256_bytes(data[rel]), rel) for rel in sorted(data))).encode("utf-8")


def _members_sha_names(blob):
    text = blob.decode("utf-8")
    MAN._must(text.endswith("\n"), "--selftest: members.sha256 missing trailing LF")
    lines = text[:-1].split("\n")
    out = []
    for line in lines:
        parts = line.split("  ", 1)
        MAN._must(len(parts) == 2 and len(parts[0]) == 64, "--selftest: malformed members.sha256 line %r" % line)
        out.append(parts[1])
    return out


def _populate_synthetic_task(dest, fixture, repeat):
    dest.mkdir(parents=True, exist_ok=True)
    machine = fixture["machine.txt"]
    if repeat:
        machine = machine.replace(b"scenario: realloc_x2_warm", b"scenario: realloc_x2_warm_repeat", 1)
    for name, blob in (("machine.txt", machine), ("host.txt", fixture["host.txt"]),
                       ("bin.sha256", fixture["bin.sha256"]), ("order.txt", fixture["order.txt"]),
                       ("raw.jsonl", fixture["raw.jsonl"])):
        (dest / name).write_bytes(blob)
    for i in range(15):
        (dest / ("side_%02d.txt" % i)).write_bytes(("sidecar %02d\n" % i).encode("utf-8"))
    for i in range(1, 1201):
        (dest / ("timing_%04d.txt" % i)).write_bytes(b"timing\n")
    return 5 + 15 + 1200


def cmd_selftest(cli_main=None):
    cli_main = cli_main or _cli_main()
    with tempfile.TemporaryDirectory(prefix="p624_pack_selftest_") as tmp_s:
        tmp = pathlib.Path(tmp_s)
        art = tmp / "art"
        task_dir = art / "p617-run2-warm"
        fixture = _copy_fixture_members(task_dir, P617_FIXTURE_ARCHIVE)
        parsed_class = MAN.CORE.parse_machine_class(fixture["machine.txt"].decode("utf-8"))
        _eq(parsed_class, SELFTEST_P617_CLASS, "P617 machine.txt class")
        host_raw = fixture["host.txt"].decode("utf-8").strip()
        real_hosts = {host_raw}
        if "=" in host_raw:
            real_hosts.add(host_raw.split("=", 1)[1].strip())
        tasks_json = tmp / "tasks.json"
        _write_tasks_json(tasks_json, SELFTEST_TASKS)
        out1, out2 = tmp / "results1", tmp / "results2"
        man1 = _selftest_build(art, tasks_json, out1)
        _selftest_build(art, tasks_json, out2)
        _eq(_tree_bytes(out1), _tree_bytes(out2), "first pack determinism")
        _eq(man1["schema"], MAN.MANIFEST_SCHEMA, "manifest schema")
        MAN._must("members" not in man1, "--selftest: manifest must not carry a top-level members map")
        t0 = man1["tasks"][0]
        _eq((t0["host"], t0["class_key"], t0["class_scope"], t0["run_attempt"]),
            (MAN.HOST_MARKER, SELFTEST_P617_CLASS, MAN.CLASS_SCOPE_OTHER, 1), "manifest task fields")
        manifest_text = (out1 / MAN.MANIFEST_NAME).read_text(encoding="utf-8")
        MAN._must(MAN.HOST_MARKER in manifest_text, "--selftest: HOST_MARKER absent")
        for host_value in sorted(real_hosts):
            MAN._must(not host_value or host_value not in manifest_text, "--selftest: real hostname %r leaked into manifest" % host_value)
        _eq(MAN.verify_package(out1), man1, "verify_package manifest")
        _check_cli_ok(out1, "first pack", cli_main)
        arc1 = man1["archives"]["p624-run2-warm.tar.gz"]
        _eq((arc1["file"], arc1["members_file"], arc1["member_count"], arc1["data_member_count"]),
            ("p624-run2-warm.tar.gz", "members.sha256", 6, 5), "archive summary counts")
        _eq((arc1["tier1_members"], arc1["tier2_members"]), (4, 1), "archive tier counts")
        _eq(arc1["tier2_bytes"], len(fixture["raw.jsonl"]), "P617 raw.jsonl tier2 bytes")
        _eq(arc1["tier1_bytes"], sum(len(fixture[n]) for n in SELFTEST_MEMBERS if n != "raw.jsonl"), "tier1 bytes")
        _eq((arc1["max_member"], arc1["max_member_uncompressed_bytes"]), ("raw.jsonl", len(fixture["raw.jsonl"])), "max member")
        names1, blobs1 = _archive_map(out1 / "p624-run2-warm.tar.gz")
        _eq(sorted(names1), sorted(list(SELFTEST_MEMBERS) + [MAN.MEMBERS_FILE]), "archive member names")
        MAN._must(MAN.MEMBERS_FILE in blobs1, "--selftest: archive lacks members.sha256")
        _eq(arc1["members_sha256"], sha256_bytes(blobs1[MAN.MEMBERS_FILE]), "members_sha256")
        _eq(blobs1[MAN.MEMBERS_FILE], _expected_members_sha(blobs1), "members.sha256 exact bytes")
        _eq(_members_sha_names(blobs1[MAN.MEMBERS_FILE]), sorted(SELFTEST_MEMBERS), "members.sha256 names")
        big_size = MAN.MAX_UNCOMPRESSED + 12345
        big = (b"0123456789abcdef" * ((big_size // 16) + 1))[:big_size]
        (task_dir / "big.log").write_bytes(big)
        mid_size = 250 * 1024
        mid = (b"MID250KiB" * ((mid_size // 9) + 1))[:mid_size]
        (task_dir / "logs").mkdir(parents=True, exist_ok=True)
        (task_dir / "logs" / "mid.bin").write_bytes(mid)
        out3, out4 = tmp / "results3", tmp / "results4"
        man3 = _selftest_build(art, tasks_json, out3)
        _selftest_build(art, tasks_json, out4)
        _eq(_tree_bytes(out3), _tree_bytes(out4), "repack determinism")
        oversize = man3["oversize_excluded"]
        _eq(len(oversize), 1, "oversize entry count")
        entry = oversize[0]
        _eq((entry["archive"], entry["member"], entry["tier"]), ("p624-run2-warm.tar.gz", "big.log", "excluded_over_2MiB"),
            "oversize identity")
        _eq((entry["bytes"], entry["sha256"]), (big_size, sha256_bytes(big)), "oversize bytes/sha256")
        _eq(entry["reproduction_command"], "gh run download %d --name p617-run2-warm" % SELFTEST_RUN_ID,
            "oversize reproduction_command")
        _eq((entry["excerpt_limit_bytes"], entry["excerpt_bytes"]), (MAN.EXCERPT_LIMIT, MAN.EXCERPT_LIMIT),
            "oversize excerpt limits/bytes")
        MAN._must(entry["excerpt_file"].startswith("oversize/p624-run2-warm/"), "--selftest: excerpt_file path wrong: %r" % entry["excerpt_file"])
        epath = out3 / entry["excerpt_file"]
        MAN._must(epath.is_file(), "--selftest: excerpt file not written")
        ebytes = epath.read_bytes()
        _eq((len(ebytes), ebytes, entry["excerpt_sha256"]),
            (MAN.EXCERPT_LIMIT, big[:MAN.EXCERPT_LIMIT], sha256_bytes(big[:MAN.EXCERPT_LIMIT])), "excerpt content/sha")
        arc3 = man3["archives"]["p624-run2-warm.tar.gz"]
        _eq((arc3["member_count"], arc3["data_member_count"], arc3["tier1_members"], arc3["tier2_members"]),
            (7, 6, 4, 2), "repack archive summary counts")
        _eq(arc3["tier2_bytes"], len(fixture["raw.jsonl"]) + mid_size, "repack tier2 bytes")
        names3, blobs3 = _archive_map(out3 / "p624-run2-warm.tar.gz")
        MAN._must("big.log" not in names3 and "big.log" not in _members_sha_names(blobs3[MAN.MEMBERS_FILE]),
                  "--selftest: excluded big.log present in archive or members.sha256")
        MAN._must("logs/mid.bin" in names3 and "logs/mid.bin" in _members_sha_names(blobs3[MAN.MEMBERS_FILE]),
                  "--selftest: 250 KiB mid.bin missing from archive/members.sha256")
        _eq(blobs3[MAN.MEMBERS_FILE], _expected_members_sha(blobs3), "repack members.sha256 exact bytes")
        _eq(arc3["max_member_uncompressed_bytes"], max(len(b) for b in blobs3.values()), "repack max member bytes")
        _eq(MAN.verify_package(out3), man3, "verify_package after repack")
        _check_cli_ok(out3, "synthetic repack", cli_main)
        for tag, machine_override in (("neg1", None), ("neg2", b"scenario: realloc_x2_warm\ncpu_model: \n" b"cpu_vcpus: 4\n")):
            neg_art = tmp / (tag + "_art")
            neg_dir = neg_art / tag
            neg_dir.mkdir(parents=True)
            for name, blob in fixture.items():
                if name == "machine.txt":
                    if machine_override is not None:
                        (neg_dir / name).write_bytes(machine_override)
                else:
                    (neg_dir / name).write_bytes(blob)
            neg_tasks = tmp / (tag + "_tasks.json")
            _write_tasks_json(neg_tasks, [{"task_id": tag, "dir": tag, "run_label": tag, "run_id": 1, "job": "warm"}])
            _expect_fail(lambda a=neg_art, t=neg_tasks, o=tmp / (tag + "_out"): _selftest_build(a, t, o), VOID_NEEDLE, tag)

        def _corrupted_archive():
            bad = tmp / "bad_corrupt"
            shutil.copytree(out3, bad)
            ap = bad / "p624-run2-warm.tar.gz"
            data = bytearray(ap.read_bytes())
            data[len(data) // 2] ^= 0x40
            ap.write_bytes(bytes(data))
            MAN.verify_package(bad)

        _expect_fail(_corrupted_archive, "sha256", "corrupted archive byte")

        def _changed_manifest_sha():
            bad = tmp / "bad_manifest"
            shutil.copytree(out3, bad)
            mp = bad / MAN.MANIFEST_NAME
            obj = json.loads(mp.read_text(encoding="utf-8"))
            old = obj["archives"]["p624-run2-warm.tar.gz"]["sha256"]
            obj["archives"]["p624-run2-warm.tar.gz"]["sha256"] = ("0" if old[0] != "0" else "1") + old[1:]
            mp.write_bytes((json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8"))
            MAN.verify_package(bad)

        _expect_fail(_changed_manifest_sha, "sha256", "changed manifest sha")

        def _extra_members_map():
            bad = tmp / "bad_extra_members"
            shutil.copytree(out3, bad)
            mp = bad / MAN.MANIFEST_NAME
            obj = json.loads(mp.read_text(encoding="utf-8"))
            obj["members"] = {}
            mp.write_bytes((json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8"))
            MAN.verify_package(bad)

        _expect_fail(_extra_members_map, "key set mismatch", "extra top-level members map")

        chrono_art = tmp / "chrono_art"
        _copy_fixture_members(chrono_art / "chrono-a", P617_FIXTURE_ARCHIVE)
        _copy_fixture_members(chrono_art / "chrono-b", P617_FIXTURE_ARCHIVE)
        chrono_b = {"task_id": "chrono-b", "dir": "chrono-b", "run_label": "cb", "run_id": 10, "job": "warm"}
        chrono_a = {"task_id": "chrono-a", "dir": "chrono-a", "run_label": "ca", "run_id": 20, "job": "warm"}
        chrono_json = tmp / "chrono.json"
        shuffled_json = tmp / "shuffled.json"
        _write_tasks_json(chrono_json, [chrono_b, chrono_a])
        _write_tasks_json(shuffled_json, [chrono_a, chrono_b])
        out_c1, out_c2 = tmp / "chrono_out1", tmp / "chrono_out2"
        man_c1 = _selftest_build(chrono_art, chrono_json, out_c1)
        man_c2 = _selftest_build(chrono_art, shuffled_json, out_c2)
        _eq([t["task_id"] for t in man_c1["tasks"]], ["chrono-b", "chrono-a"], "chronological task order")
        _eq(man_c1["tasks"], man_c2["tasks"], "shuffled tasks-json manifest tasks")
        _eq(_tree_bytes(out_c1), _tree_bytes(out_c2), "shuffled tasks-json byte determinism")
        MAN._must(MAN.verify_package(out_c1) == man_c1, "--selftest: chronological pack verify failed")
        dup_json = tmp / "dup_run_job.json"
        dup_b = dict(chrono_b, task_id="chrono-b2", dir="chrono-b", run_label="cb2", run_attempt=2)
        _write_tasks_json(dup_json, [chrono_b, dup_b])
        _expect_fail(lambda: _selftest_build(chrono_art, dup_json, tmp / "dup_out"), "duplicate (run_id, job)",
                     "duplicate (run_id, job) tasks-json")

        def _swapped_tasks():
            bad = tmp / "bad_task_order"
            shutil.copytree(out_c1, bad)
            mp = bad / MAN.MANIFEST_NAME
            obj = json.loads(mp.read_text(encoding="utf-8"))
            obj["tasks"][0], obj["tasks"][1] = obj["tasks"][1], obj["tasks"][0]
            mp.write_bytes((json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8"))
            MAN.verify_package(bad)

        _expect_fail(_swapped_tasks, "chronological order", "swapped manifest tasks")

        syn_art = tmp / "syn_art"
        syn_warm_count = _populate_synthetic_task(syn_art / "syn-warm", fixture, repeat=False)
        syn_repeat_count = _populate_synthetic_task(syn_art / "syn-repeat", fixture, repeat=True)
        syn_tasks = [{"task_id": "syn-warm", "dir": "syn-warm", "run_label": "syn", "run_id": 424242, "job": "warm"},
                     {"task_id": "syn-repeat", "dir": "syn-repeat", "run_label": "syn", "run_id": 424242, "job": "repeat"}]
        syn_json = tmp / "syn_tasks.json"
        _write_tasks_json(syn_json, syn_tasks)
        out_syn = tmp / "syn_out"
        man_syn = _selftest_build(syn_art, syn_json, out_syn)
        syn_manifest_bytes = (out_syn / MAN.MANIFEST_NAME).stat().st_size
        _eq(syn_manifest_bytes, len((out_syn / MAN.MANIFEST_NAME).read_bytes()), "synthetic manifest size")
        for name, arc in man_syn["archives"].items():
            expected_data = syn_warm_count if name.endswith("-warm.tar.gz") else syn_repeat_count
            _eq((arc["data_member_count"], arc["member_count"]), (expected_data, expected_data + 1),
                "synthetic archive member counts " + name)
        MAN._must(syn_manifest_bytes < MAN.MANIFEST_DISPATCH_LIMIT,
                  "--selftest: synthetic manifest size %d >= %d" % (syn_manifest_bytes, MAN.MANIFEST_DISPATCH_LIMIT))
        size_rc = MAN.check_manifest_size((out_syn / MAN.MANIFEST_NAME).read_text(encoding="utf-8"), 1)
        _eq(size_rc, syn_manifest_bytes, "check_manifest_size return")
        _eq(MAN.verify_package(out_syn), man_syn, "verify synthetic 1-dispatch package")
        pct = 100.0 * syn_manifest_bytes / float(MAN.MANIFEST_DISPATCH_LIMIT)
        print("manifest size estimate: %d/%d bytes (%.2f%%; 1 dispatch, 2 tasks x ~1220 members)"
              % (syn_manifest_bytes, MAN.MANIFEST_DISPATCH_LIMIT, pct))
        _expect_fail(lambda: MAN.check_manifest_size(b"x" * (MAN.MANIFEST_DISPATCH_LIMIT + 1), 1),
                     "manifest size", "oversized synthetic manifest")
    print("p624_pack_results --selftest: PASS (P617 read-only fixture packed deterministically; manifest v2 per-archive summaries "
          "+ in-archive members.sha256 verified; host masked; class %r parsed via shared normalizer; >2MiB excluded with exact "
          "200 KiB excerpt/sha/command absent from archive/members.sha256; 250 KiB tier 2 included; task chronology sorted/verified, "
          "shuffle determinism, duplicate (run_id,job) and task-order tamper fail; manifest size bound 1-dispatch synthetic and "
          "oversized negative; --check passes; temp only)" % SELFTEST_P617_CLASS)
    return 0
