#!/usr/bin/env python3
"""Calibration-only Linux stdlib control for syscall trace plumbing, not Sefer."""
import ctypes
import json
import mmap
import os
import sys

PAGE = mmap.PAGESIZE

def main():
    if not sys.platform.startswith("linux"):
        raise SystemExit("Linux required")
    libc = ctypes.CDLL(None, use_errno=True)
    if not hasattr(libc, "madvise"):
        raise SystemExit("libc madvise unavailable")
    region = mmap.mmap(-1, PAGE, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS,
                       prot=mmap.PROT_READ | mmap.PROT_WRITE)
    address = ctypes.addressof(ctypes.c_char.from_buffer(region))
    generation = 1
    events = [{"event": "mmap", "address": address, "length": PAGE,
               "generation": generation, "sequence": 0, "rc": 0}]
    def event(name, rc):
        events.append({"event": name, "address": address, "length": PAGE,
                       "generation": generation, "sequence": len(events), "rc": rc})
    region[0:1] = b"P"; event("write", 0)
    ctypes.set_errno(0)
    rc = libc.madvise(ctypes.c_void_p(address), ctypes.c_size_t(PAGE), ctypes.c_int(4)) # MADV_DONTNEED
    err = ctypes.get_errno()
    event("madvise_dontneed", int(rc))
    if rc != 0:
        raise OSError(err, os.strerror(err))
    region[0:1] = b"R"; event("rewrite", 0)
    # Independent negative range/control: write and retouch, no release operation.
    negative_generation = 1
    negative = mmap.mmap(-1, PAGE, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS,
                         prot=mmap.PROT_READ | mmap.PROT_WRITE)
    negative_address = ctypes.addressof(ctypes.c_char.from_buffer(negative))
    negative_events = [{"event": "mmap", "address": negative_address, "length": PAGE, "generation": negative_generation, "sequence": 0, "rc": 0}]
    for name in ("write", "rewrite"):
        negative[0:1] = b"N"
        negative_events.append({"event": name, "address": negative_address,
            "length": PAGE, "generation": negative_generation,
            "sequence": len(negative_events), "rc": 0})
    print(json.dumps({"calibration_only": True, "scope": "syscall tracing/control only; not Sefer allocation/cache/page-fault causality",
        "status": "passed", "positive": {"address": address, "length": PAGE, "generation": generation, "events": events},
        "negative": {"address": negative_address, "length": PAGE, "generation": negative_generation, "no_release": True, "events": negative_events}},
        sort_keys=True, allow_nan=False))
    region.close(); negative.close()

if __name__ == "__main__":
    main()
