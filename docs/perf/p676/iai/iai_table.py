"""Ir tables of docs/perf/IAI_BASELINE.md from four perf-gate job logs (task #623).

usage: python -B -I iai_table.py <base-lto.log.gz> <base-nolto.log.gz> <head-lto.log.gz> <head-nolto.log.gz> <out.csv>
Writes every bench of both profiles to the CSV and prints the Markdown rows of KEY.
"""
import csv, gzip, re, sys

KEY = """small_churn_16b churn_256b dealloc_free_only_16b dealloc_own_thread_body_only_16b
cold_alloc_free_256x16b cold_alloc_only_256x16b recycle_alloc_free_256x16b recycle_alloc_free_256x64b
multiseg_cold_256k growth16_n large_alloc_free_cycle mimalloc_small_churn_16b
mimalloc_cold_alloc_free_256x16b mimalloc_recycle_alloc_free_256x16b""".split()


def read(path):
    out, name = {}, None
    for line in gzip.open(path, 'rt', encoding='utf-8'):
        m = re.match(r'\s*perf_gate_iai::perf_gate::(\w+)', line)
        if m:
            name = m[1]
        m = re.match(r'\s*Instructions:\s+(\d+)\|', line)
        if m and name:
            assert name not in out, name
            out[name], name = int(m[1]), None
    assert len(out) > 90, (path, len(out))
    return out


def main():
    logs = [read(p) for p in sys.argv[1:5]]
    with open(sys.argv[5], 'w', newline='\n', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['profile', 'bench', 'base_ir', 'head_ir', 'delta', 'percent_of_base'])
        for profile, base, head in (('LTO', *logs[0::2]), ('no-LTO', *logs[1::2])):
            assert base.keys() == head.keys(), base.keys() ^ head.keys()
            for b in base:
                d = head[b] - base[b]
                w.writerow([profile, b, base[b], head[b], d, f'{100 * d / base[b]:.2f}'])
            for b in KEY:
                d = head[b] - base[b]
                print(f'| {profile} | {b} | {base[b]:,} | {head[b]:,} | {d:+,} | {100 * d / base[b]:.2f}% |')
            up = sum(head[b] > base[b] for b in base)
            down = sum(head[b] < base[b] for b in base)
            print(f'{profile}: {len(base)} benches, {down} lower, {up} higher, {len(base) - up - down} equal')


main()
