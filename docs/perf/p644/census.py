#!/usr/bin/env python3
"""P644 S0: census of one hosted runner. Usage: census.py <out.json>"""
import ctypes
import json
import os
import platform
import subprocess
import sys


def run(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=60)
        return r.stdout.strip()
    except OSError as e:
        return f"unavailable: {e}"


def windows_facts():
    import winreg

    facts = {}
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
        facts["cpu_model"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
        for name in ("ProductName", "CurrentBuildNumber", "UBR", "DisplayVersion"):
            try:
                facts[name] = winreg.QueryValueEx(k, name)[0]
            except OSError:
                facts[name] = None

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                    *[(n, ctypes.c_uint64) for n in
                      ("total_phys", "avail_phys", "total_page", "avail_page",
                       "total_virtual", "avail_virtual", "avail_extended")]]

    m = MemoryStatus()
    m.length = ctypes.sizeof(m)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        facts["total_phys_bytes"] = m.total_phys
        facts["avail_phys_bytes"] = m.avail_phys
    large = ctypes.windll.kernel32.GetLargePageMinimum
    large.restype = ctypes.c_size_t
    facts["large_page_minimum"] = large()
    facts["is_admin"] = bool(ctypes.windll.shell32.IsUserAnAdmin())
    facts["privileges"] = run(["whoami", "/priv"])
    return facts


def main():
    facts = {
        "os": platform.platform(),
        "machine": platform.machine(),
        "logical_processors": os.cpu_count(),
        "image_os": os.environ.get("ImageOS"),
        "image_version": os.environ.get("ImageVersion"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "commit": os.environ.get("GITHUB_SHA"),
        "rustc": run(["rustc", "-Vv"]),
    }
    if os.name == "nt":
        facts.update(windows_facts())
    else:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            facts["cpu_model"] = next((l.split(":", 1)[1].strip() for l in f
                                       if l.startswith("model name")), None)
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(facts, f, indent=1)
    print(json.dumps(facts, indent=1))


if __name__ == "__main__":
    main()
