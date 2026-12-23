#!/usr/bin/env python3
"""P645 runner (task #590): one fresh process per launch, counters read from
its handle after exit, plus the job identity files. Used through p645_tools.py.
"""
import ctypes
import json
import os
import pathlib
import subprocess
import sys

KEEP_ENV = ('SYSTEMROOT', 'SYSTEMDRIVE', 'PATH', 'TEMP', 'TMP')


class MemoryCounters(ctypes.Structure):
    _fields_ = [('cb', ctypes.c_uint32), ('faults', ctypes.c_uint32)] + [
        (n, ctypes.c_size_t) for n in (
            'peak_ws', 'ws', 'peak_paged', 'paged', 'peak_nonpaged',
            'nonpaged', 'pagefile', 'peak_pagefile')]


def counters(handle):
    """Counters of an exited process (Windows keeps them while a handle is
    open): user/kernel 100 ns, cycles, peak working set, peak commit."""
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    h = wintypes.HANDLE(int(handle))
    times = [wintypes.FILETIME() for _ in range(4)]
    cycles = ctypes.c_uint64()
    mem = MemoryCounters()
    mem.cb = ctypes.sizeof(mem)
    k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.c_void_p] * 4
    k.QueryProcessCycleTime.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                          wintypes.DWORD]
    if not (k.GetProcessTimes(h, *[ctypes.byref(t) for t in times])
            and k.QueryProcessCycleTime(h, ctypes.byref(cycles))
            and k.K32GetProcessMemoryInfo(h, ctypes.byref(mem), mem.cb)):
        raise OSError(ctypes.get_last_error(), 'process counters')

    def ticks(t):
        return (t.dwHighDateTime << 32) | t.dwLowDateTime

    return {'user_100ns': ticks(times[3]), 'kernel_100ns': ticks(times[2]),
            'cycles': cycles.value, 'peak_ws': mem.peak_ws,
            'peak_commit': mem.peak_pagefile}


def launch(command):
    """(exit status, stdout bytes, stderr bytes, counters)."""
    env = {k: v for k, v in os.environ.items() if k.upper() in KEEP_ENV}
    p = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = p.communicate()
    return p.returncode, out, err, counters(p._handle)


def run(P, bin_dir, out):
    """The whole grid; stops at the first failed launch. Every binary is first
    started once, untimed."""
    bin_dir, out = pathlib.Path(bin_dir), pathlib.Path(out)
    for build in P.BUILDS:
        for rd in range(1, P.ROUNDS + 1):
            exe = str(bin_dir / ('%s%d.exe' % (build, rd)))
            status, _o, err, _c = launch([exe, 'wild', 'sefer_default', '1', '0.001'])
            if status:
                raise P.Invalid('warm-up %s%d exit %d: %s'
                                % (build, rd, status, err[-2000:]))
    (out / 'order.txt').write_text('\n'.join(P.T.order_lines()) + '\n',
                                   encoding='utf-8', newline='\n')
    with open(out / 'launches.jsonl', 'w', encoding='utf-8', newline='\n') as f:
        for scenario, rd, pos, arm in P.T.expected_grid():
            label = P.binary_label(arm, rd)
            status, stdout, err, c = launch(
                [str(bin_dir / (label + '.exe')), scenario, P.JUDGE_ARM[arm], '1', '1'])
            if status:
                raise P.Invalid('%s r%d p%d %s exit %d: %s' % (
                    scenario, rd, pos, arm, status, err[-2000:]))
            f.write(json.dumps(dict(
                c, scenario=scenario, round=rd, position=pos, arm=arm,
                binary=label, stdout=stdout.decode('utf-8'))) + '\n')
        print('p645 run ok')


def _git(*args):
    return subprocess.run(('git',) + args, capture_output=True, text=True,
                          check=True).stdout


def identity(out):
    """The identity files of P638, written from a clean checkout."""
    import hashlib
    if _git('status', '--porcelain'):
        raise SystemExit('dirty checkout')
    if any(k.upper().startswith(('WJ_', 'G1_')) for k in os.environ):
        raise SystemExit('forbidden judge environment variable')
    out = pathlib.Path(out)
    cargo = pathlib.Path('Cargo.toml').read_text(encoding='utf-8').splitlines()
    fast = [l for l in cargo if l.startswith(
        ('production-fast = ', 'small-lane-batch = ', 'peak-retention = '))]
    production = next(l for l in cargo if l.startswith('production = '))
    lock = hashlib.sha256(pathlib.Path('Cargo.lock').read_bytes()).hexdigest()
    rustc = subprocess.run(['rustc', '-Vv'], capture_output=True, text=True,
                           check=True).stdout
    for name, text in (
            ('commit.txt', _git('rev-parse', 'HEAD')),
            ('tree.txt', _git('rev-parse', 'HEAD^{tree}')),
            ('cargo-lock.sha256', lock + '  Cargo.lock\n'),
            ('features.txt', 'production\n'),
            ('features_b.txt', 'production-fast\n'),
            ('cargo-fast-lines.txt', '\n'.join(fast) + '\n'),
            ('cargo-production-line.txt', production + '\n'),
            ('rustc.txt', rustc)):
        (out / name).write_text(text, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    sys.exit('use p645_tools.py')
