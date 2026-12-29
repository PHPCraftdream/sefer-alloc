#!/usr/bin/env python3
"""P668 memory rule: every job's own peaks are judged, not the last job's.

Run: python -B tests/p668_goal_contract.py
"""
import importlib.util
import pathlib
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    'p668_goal', ROOT / 'docs' / 'perf' / 'p668' / 'p668_goal.py')
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

MIB = 1024 * 1024


def job(head, mi):
    return {'direct': {'s': {'median': {'peak_rss': {
        'head': head * MIB, 'mi': mi * MIB}}}}}


class PeaksOfEveryJob(unittest.TestCase):
    # Only the first job is above both thresholds; the last one passes.
    JOBS = [job(400, 100), job(105, 100), job(101, 100)]

    def test_each_job_keeps_its_own_pair(self):
        self.assertEqual(G.peaks_of(self.JOBS, 's'),
                         [(400 * MIB, 100 * MIB), (105 * MIB, 100 * MIB),
                          (101 * MIB, 100 * MIB)])

    def test_order_does_not_change_the_set(self):
        self.assertEqual(sorted(G.peaks_of(self.JOBS, 's')),
                         sorted(G.peaks_of(self.JOBS[::-1], 's')))

    def test_one_breach_is_counted_once(self):
        breaches = [
            (h, m) for h, m in G.peaks_of(self.JOBS, 's')
            if h / m > G.PEAK_RATIO and h - m > G.PEAK_EXCESS]
        self.assertEqual(breaches, [(400 * MIB, 100 * MIB)])


class Check(unittest.TestCase):
    """`check()` itself on made-up jobs; only loading and pooling are replaced."""

    def verdict(self, peaks, upper=1.0):
        jobs = [dict(job(h, m), cls='cpu') for h, m in peaks]
        package = {'jobs': jobs, 'voids': [],
                   'spec': {'os': 'linux', 'scenarios': ['s']}}
        with mock.patch.object(G.R, 'load_package', lambda *_: package), \
                mock.patch.object(G.R, 'pooled',
                                  lambda _b, js, *_: ((1.0, 1.0, upper), len(js))):
            return [x for x in G.check('unused') if x.startswith(('Goal', '- '))]

    def test_a_breach_of_the_first_job_only_fails(self):
        self.assertEqual(self.verdict([(400, 100), (105, 100), (101, 100)]),
                         ['Goal: NOT MET', '- memory, s: 1 jobs in breach'])

    def test_one_threshold_alone_passes(self):
        # Ratio 1.5 but 50 MiB more; 100 MiB more but ratio 1.05.
        self.assertEqual(self.verdict([(150, 100), (2100, 2000), (100, 100)]),
                         ['Goal: MET'])

    def test_equality_passes(self):
        # Exactly 1.10 with 100 MiB more, and exactly 64 MiB more.
        self.assertEqual(self.verdict([(1100, 1000), (164, 100), (100, 100)]),
                         ['Goal: MET'])

    def test_the_time_bound_is_strict(self):
        peaks = [(100, 100)] * 3
        self.assertEqual(self.verdict(peaks, 1.10), ['Goal: MET'])
        self.assertEqual(self.verdict(peaks, 1.1001)[0], 'Goal: NOT MET')


if __name__ == '__main__':
    unittest.main()
