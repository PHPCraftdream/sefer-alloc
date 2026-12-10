#!/usr/bin/env python3
"""P405 embedded validator/reducer extraction and replay (in-scope helper).

This helper makes the results report's §6 "embedded validator/reducer"
verification concrete and reproducible. It:

  1. Extracts the PYVAL and PYRED heredoc bodies byte-exactly from
     ``docs/perf/p405/p405_slot.yml`` (text between the ``<<'PYVAL'`` /
     ``<<'PYRED'`` lines and their closing ``PYVAL`` / ``PYRED`` markers,
     dedented by the YAML block's common leading indentation, verified
     line-identical), and reports each body's byte length and SHA-256.
  2. For each scenario, decompresses the committed ``raw.jsonl.gz`` into a
     fresh OS-temporary directory (no repository writes), writes the
     extracted scripts there, and runs each UNCHANGED with ``python -B -I``
     exactly as the slot would:
       ``python -B -I p405_pyval.py raw.jsonl <scenario>``
       ``python -B -I p405_pyred.py raw.jsonl p405_summary.md <scenario>``
     (cwd is the temp directory, so the printed commands carry no
     machine-local paths).
  3. Prints the exact command, the exit code and the full actual output of
     every run.

Optional ``--compare-source SOURCE_ROOT`` performs an additional read-only
byte comparison against a user-supplied external source tree of the same
run's artifacts (folders ``p405-slot-<scenario>-<run>`` each holding
``raw.jsonl.gz``, ``smoke.jsonl``, ``machine.txt``, ``bin.sha256``): the
comparison is FAIL-CLOSED — every required artifact must exist in the source
folder and be byte-identical (compressed and, for ``raw.jsonl.gz``,
unpackaged) to the committed evidence, otherwise the run exits nonzero with
an explicit mismatch list. ``status.txt`` is intentionally empty in the
source and deliberately NOT copied into the evidence tree: the helper only
validates that the source ``status.txt`` exists and has zero bytes and
reports it as expected-empty/not-copied (it is never compared against an
absent committed file and that is not a mismatch). No source paths are
printed — only folder/scenario and file names.

Python 3 stdlib only; run ``python -B -I``.
"""

import argparse
import gzip
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

SCENARIOS = ["realloc_x2_cold", "realloc_x2_warm", "realloc_x1p25"]
RUN_ID = "48442638932"


def extract_heredoc(text, name):
    """Extract the heredoc body for marker ``name`` from the slot YAML text."""
    begin = "<<'" + name + "'"
    lines = text.splitlines()
    start = end = None
    indent = None
    for i, ln in enumerate(lines):
        if begin in ln:
            start = i + 1
            indent = ln[: len(ln) - len(ln.lstrip())]
            break
    if start is None:
        sys.exit(f"p405_embedded_validation: marker {begin!r} not found")
    for j in range(start, len(lines)):
        if lines[j].strip() == name:
            end = j
            break
    if end is None:
        sys.exit(f"p405_embedded_validation: closing marker {name!r} not found")
    body = []
    for ln in lines[start:end]:
        if ln.strip() and not ln.startswith(indent):
            sys.exit(f"p405_embedded_validation: line not matching block indent in {name}")
        body.append(ln[len(indent):] if ln.startswith(indent) else "")
    dedented = "\n".join(body)
    if dedented != dedented.replace("\t", "    "):
        sys.exit(f"p405_embedded_validation: tab found in {name} body")
    return dedented + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot-yaml", metavar="PATH",
                    default="docs/perf/p405/p405_slot.yml")
    ap.add_argument("--results-dir", metavar="PATH",
                    default="docs/perf/p405/results")
    ap.add_argument("--compare-source", metavar="SOURCE_ROOT", default=None)
    args = ap.parse_args()

    ytext = Path(args.slot_yaml).read_text(encoding="utf-8")
    pyval = extract_heredoc(ytext, "PYVAL")
    pyred = extract_heredoc(ytext, "PYRED")
    print(f"PYVAL extracted bytes={len(pyval.encode())} "
          f"sha256={hashlib.sha256(pyval.encode()).hexdigest()}")
    print(f"PYRED extracted bytes={len(pyred.encode())} "
          f"sha256={hashlib.sha256(pyred.encode()).hexdigest()}")

    res = Path(args.results_dir)
    with tempfile.TemporaryDirectory(prefix="p405-embed-check") as td:
        # Run with cwd = temp dir and bare file names: the printed commands
        # are exact and carry no machine-local paths.
        (Path(td) / "p405_pyval.py").write_text(pyval, encoding="utf-8",
                                                newline="\n")
        (Path(td) / "p405_pyred.py").write_text(pyred, encoding="utf-8",
                                                newline="\n")
        for sc in SCENARIOS:
            raw = gzip.decompress((res / sc / "raw.jsonl.gz").read_bytes())
            (Path(td) / "raw.jsonl").write_bytes(raw)
            for script, extra in (("p405_pyval.py", [sc]),
                                  ("p405_pyred.py", ["p405_summary.md", sc])):
                cmd = [sys.executable, "-B", "-I", script, "raw.jsonl"] + extra
                print("$ " + " ".join([Path(sys.executable).name, "-B", "-I",
                                       script, "raw.jsonl"] + extra)
                      + f"   # cwd = temporary directory, scenario {sc}")
                r = subprocess.run(cmd, cwd=td, capture_output=True,
                                   text=True)
                out = (r.stdout + r.stderr).strip()
                for ln in out.splitlines():
                    print(f"   {ln}")
                print(f"   exit={r.returncode}")
                if r.returncode != 0:
                    sys.exit(f"p405_embedded_validation: {script} {sc} "
                             f"failed with exit {r.returncode}")

    if args.compare_source:
        root = Path(args.compare_source)
        if not root.is_dir():
            sys.exit("p405_embedded_validation: --compare-source dir not found")
        bad = []
        for sc in SCENARIOS:
            folder = root / f"p405-slot-{sc}-{RUN_ID}"
            print(f"[source-compare] scenario {sc}")
            if not folder.is_dir():
                bad.append(f"{sc}: source folder missing")
                continue
            for fn in ("raw.jsonl.gz", "smoke.jsonl", "machine.txt",
                       "bin.sha256"):
                sf, cf = folder / fn, res / sc / fn
                if not sf.is_file():
                    bad.append(f"{sc}/{fn}: MISSING in source folder")
                    print(f"  {fn} MISSING in source folder")
                    continue
                if not cf.is_file():
                    bad.append(f"{sc}/{fn}: MISSING in committed evidence")
                    print(f"  {fn} MISSING in committed evidence")
                    continue
                sb, cb = sf.read_bytes(), cf.read_bytes()
                try:
                    if fn == "raw.jsonl.gz":
                        su, cu = gzip.decompress(sb), gzip.decompress(cb)
                        ok = sb == cb and su == cu
                        print(f"  {fn} compressed {len(sb)} vs {len(cb)} "
                              f"equal={sb == cb}; unpacked {len(su)} vs "
                              f"{len(cu)} equal={su == cu}; match={ok}")
                    else:
                        ok = sb == cb
                        print(f"  {fn} src={len(sb)} "
                              f"committed={len(cb)} equal={sb == cb}; "
                              f"match={ok}")
                except OSError as e:
                    ok = False
                    print(f"  {fn} decompression failed: {e}; match=False")
                if not ok:
                    bad.append(f"{sc}/{fn}: source and committed bytes differ")
            st = folder / "status.txt"
            if not st.is_file():
                bad.append(f"{sc}/status.txt: MISSING in source folder "
                           f"(expected present and 0 bytes)")
                print("  status.txt MISSING in source folder "
                      "(expected present and 0 bytes)")
            else:
                sz = st.stat().st_size
                print(f"  status.txt src exists, size={sz} bytes; "
                      f"expected-empty(0 bytes)={sz == 0}; committed: "
                      f"deliberately not copied (expected, not a mismatch)")
                if sz != 0:
                    bad.append(f"{sc}/status.txt: expected 0 bytes, "
                               f"got {sz}")
        if bad:
            sys.exit("p405_embedded_validation: SOURCE MISMATCH ("
                     + "; ".join(bad) + ")")
    print("p405_embedded_validation: OK")


if __name__ == "__main__":
    main()
