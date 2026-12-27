#!/usr/bin/env python3
"""P668 memory rule: every job's own peaks are judged, not the last job's.

Run: python -B tests/p668_goal_contract.py
"""
import importlib.util
import pathlib
import unittest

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


class CheckUsesThem(unittest.TestCase):
    def test_check_reads_peaks_through_peaks_of(self):
        text = (ROOT / 'docs' / 'perf' / 'p668' / 'p668_goal.py').read_text(
            encoding='utf-8')
        body = text.split('def check(', 1)[1].split('def table(', 1)[0]
        self.assertIn('peaks = peaks_of(jobs, s)', body)
        self.assertEqual(body.count("'peak_rss'"), 0)


if __name__ == '__main__':
    unittest.main()
