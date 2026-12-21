#!/usr/bin/env python3
"""P624 slot workflow yml contract (task #550 chunk).

Static contract checks over `.github/workflows/p624_slot.yml`: required
tokens, P617 rotation exclusion, trigger allowlist, O5r machine-class
snapshot placement (RUNNER_TEMP, not workspace), identity sourcing order,
and a pipe/pipefail pairing rule for every `run: |` block. Standard
library only; no network, no subprocess. Run with
`python -B -I -X utf8`.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import p624_slot_core as core  # noqa: E402

fail = core.fail

SLOT_REQUIRED = [
    "on:", "workflow_dispatch:", "runner:", "seed:", "repeat:", "default: ubuntu-latest",
    "cpu_model", "cpu_vcpus", "cpu_flags", "cpu_microcode", "kernel", "THP enabled",
    "THP defrag", "NUMA", "runner_image", "p624_slot_tools.py machine",
    "p624_global_allocator_sefer", "p624_global_allocator_sefer_rmmin1",
    "p624_global_allocator_sefer_hpbmin1", "p624_global_allocator_sefer_b4m",
    "p624_global_allocator_sefer_rmmin1_b4m", "p624_global_allocator_sefer_hpbmin1_b4m",
    "p624_global_allocator_mimalloc", "production internals bench-internals",
    "REPS: 80", "rep * 7 + 3", "((rep - 1) / 2) % 5", "(shift + 4 - k) % 5",
    "pos=$((k + 1))", "timing\\t%s\\t%s\\t%s", "p624_slot_tools.py collect",
    "p624_slot_tools.py validate", "p624_slot_tools.py reduce",
    "p624_slot_tools.py identity", "--selftest", "p617-global-allocator-record",
]


def run_blocks(text):
    """Return [(step_name, body_text)] for every `run: |` block in the yml."""
    lines = text.splitlines()
    blocks = []
    name = None
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        if stripped.startswith("- name: "):
            name = stripped[len("- name: "):].strip()
        elif stripped == "run: |":
            indent = len(line) - len(line.lstrip())
            body_lines = []
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() == "" or (len(nxt) - len(nxt.lstrip())) > indent:
                    body_lines.append(nxt[indent + 2:] if nxt.strip() else "")
                    i += 1
                else:
                    break
            blocks.append((name if name is not None else "", "\n".join(body_lines)))
            continue
        i += 1
    return blocks


def _require_pipefail(step, body):
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if re.search(r"(?<!\|)\|(?!\|)", line):
            if not any(
                l.strip().startswith("set ") and "pipefail" in l
                for l in body.splitlines()
            ):
                fail(f"slot contract: step {step!r} uses a pipe without pipefail")
            return


def check_slot_yml_contract(slot_path=None):
    repo_root = _HERE.parents[2]
    path = Path(slot_path) if slot_path is not None else repo_root / ".github" / "workflows" / "p624_slot.yml"
    if not path.is_file():
        fail(f"slot contract: missing {path}")
    data = path.read_bytes()
    if b"\r" in data:
        fail(f"slot contract: CR bytes in {path.name}")
    text = data.decode("utf-8")
    for token in SLOT_REQUIRED:
        if token not in text:
            fail(f"slot contract: {path.name} is missing {token!r}")
    if "(rep + si + k) % 5" in text:
        fail("slot contract: P617 rotation formula present in P624 workflow")
    active = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    for forbidden in ("pull_request:", "push:", "schedule:"):
        if forbidden in active:
            fail(f"slot contract: forbidden trigger {forbidden!r} (workflow_dispatch only)")
    if ".github/" in active:
        fail("slot contract: non-comment .github/ path reference")
    blocks = run_blocks(text)
    if not blocks:
        fail("slot contract: no run: | blocks found")
    first = next(((n, b) for n, b in blocks if n.startswith("Record machine class")), None)
    if first is None:
        fail("slot contract: 'Record machine class' step not found as first O5r step")
    step, body = first
    for bad in ("$OUT", "GITHUB_WORKSPACE", "github.workspace"):
        if bad in body:
            fail(f"slot contract: {step!r} must not reference {bad}")
    for need in ("RUNNER_TEMP", "$SCENARIO"):
        if need not in body:
            fail(f"slot contract: {step!r} missing {need}")
    if not re.search(r'>\s*"\$RUNNER_TEMP/[^"\s]*\$SCENARIO', body):
        fail(f"slot contract: {step!r} does not write the snapshot under $RUNNER_TEMP/$SCENARIO")
    src = next(((n, b) for n, b in blocks if n.startswith("Source identity and O5r class")), None)
    if src is None:
        fail("slot contract: 'Source identity and O5r class' step not found")
    sstep, sbody = src
    cp = 'cp "$RUNNER_TEMP/p624_machine_$SCENARIO.txt" "$OUT/machine.txt"'
    if cp not in sbody:
        fail(f"slot contract: {sstep!r} missing machine snapshot copy")
    machine_idx = sbody.index("p624_slot_tools.py machine")
    if machine_idx < sbody.index(cp):
        fail(f"slot contract: {sstep!r} must parse machine.txt after copying it")
    if "p624_class.txt" not in sbody:
        fail(f"slot contract: {sstep!r} missing p624_class.txt tee")
    cargo_line = next((l for l in sbody.splitlines() if l.strip().startswith("cargo tree")), "")
    if "--color never" not in cargo_line:
        fail(f"slot contract: {sstep!r} cargo tree must use --color never")
    for step, body in blocks:
        _require_pipefail(step, body)
