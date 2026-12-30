#!/usr/bin/env python3
"""T725 README table: the raw samples must be what their file names say.

Run: python -B tests/t725_table_contract.py
"""
import contextlib
import gzip
import hashlib
import importlib.util
import io
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('t725_table', ROOT / 'scripts' / 't725_table.py')
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
FILES = ['manifest.json', 'csv', 'p1.jsonl.gz', 'p2.jsonl.gz', 'p3.jsonl.gz']


class RawSamples(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.data = pathlib.Path(self.dir.name)
        for f in T.DATA.glob('linux-1-*'):
            shutil.copy(f, self.data / f.name)
        patch = mock.patch.object(T, 'DATA', self.data)
        patch.start()
        self.addCleanup(self.dir.cleanup)
        self.addCleanup(patch.stop)

    def test_the_readme_table_matches_the_raw_data(self):
        with mock.patch.object(T, 'DATA', ROOT / 'docs' / 'perf' / 't725'), \
                mock.patch.object(sys, 'argv', ['t725_table.py', '--check']), \
                contextlib.redirect_stdout(io.StringIO()):
            T.main()

    def test_two_complete_sets_with_swapped_names_are_refused(self):
        T.load('linux-1-steady')
        for ext in FILES:
            a, b = (self.data / f'linux-1-{r}.{ext}' for r in ('steady', 'fresh'))
            tmp = self.data / 'swap'
            a.rename(tmp)
            b.rename(a)
            tmp.rename(b)
        with self.assertRaisesRegex(AssertionError, 'regime'):
            T.load('linux-1-steady')

    def rewrite(self, name, change):
        """Change the samples of the first process and make the hash of the manifest fit again."""
        gz = self.data / f'{name}.p1.jsonl.gz'
        samples = [json.loads(line) for line in gzip.decompress((ROOT / 'docs/perf/t725' / gz.name).read_bytes()).decode().splitlines()]
        change(samples)
        raw = '\n'.join(map(json.dumps, samples)).encode()
        gz.write_bytes(gzip.compress(raw, 1))
        man = self.data / f'{name}.manifest.json'
        m = json.loads(man.read_text('utf-8'))
        m['raw_sha256'][0] = hashlib.sha256(raw).hexdigest()
        man.write_text(json.dumps(m), 'utf-8')

    def test_a_round_counted_twice_is_refused(self):
        def change(samples):
            # Six rounds later the order of the arms is the same, so only the round itself is wrong.
            self.assertEqual(samples[-1]['round'], T.ROUNDS - 1)
            samples[-1]['round'] -= 6
        self.rewrite('linux-1-steady', change)
        with self.assertRaisesRegex(AssertionError, 'rounds'):
            T.load('linux-1-steady')

    def test_samples_that_say_something_else_are_refused(self):
        """None of these changes a time, so the table and every CSV stay the same."""
        def written(s):
            return s['group'] == 'churn_write'
        cases = [
            ('fresh', written, {'regime': 'steady', 'pairs': 2048}, 'sample regime'),
            ('fresh', written, {'pairs': 2048}, 'pairs'),
            ('fresh', lambda s: s['group'] == 'direct', {'regime': 'fresh:16'}, 'sample regime'),
            ('steady', written, {'pairs': 16384}, 'pairs'),
            ('steady', written, {'calls': 3}, 'calls'),
            ('steady', lambda s: s['order'] == 0, {'order': 1}, 'order'),
            ('steady', written, {'note': ''}, 'fields'),
            ('steady', written, {'size': 32}, 'fields'),
        ]
        for regime, which, fields, reason in cases:
            with self.subTest(regime=regime, fields=fields):
                self.rewrite(f'linux-1-{regime}', lambda samples: next(filter(which, samples)).update(fields))
                with self.assertRaisesRegex(AssertionError, reason):
                    T.load(f'linux-1-{regime}')

    def test_a_missing_cell_is_refused(self):
        def change(samples):
            samples[:] = [s for s in samples if (s['group'], s['size'], s['arm']) != ('churn', 64, 'system')]
        self.rewrite('linux-1-steady', change)
        with self.assertRaisesRegex(AssertionError, 'cells'):
            T.load('linux-1-steady')

    def test_an_impossible_time_is_refused(self):
        self.rewrite('linux-1-steady', lambda samples: samples[0].update(ns_per_pair=0))
        with self.assertRaisesRegex(AssertionError, 'time'):
            T.load('linux-1-steady')

    def test_the_csv_of_a_host_lists_every_cell_once(self):
        path = self.data / 'linux-1-steady.csv'
        head, *rows = path.read_text('utf-8').splitlines()
        for lines in ([], rows[:-1], rows + rows[:1], rows[:-1] + rows[:1]):
            path.write_text('\n'.join([head, *lines]) + '\n', 'utf-8')
            with self.assertRaisesRegex(AssertionError, 'csv rows'):
                T.load('linux-1-steady')

    def test_an_unknown_system_is_refused(self):
        man = self.data / 'linux-1-steady.manifest.json'
        m = json.loads(man.read_text('utf-8'))
        m['os'] = 'Darwin 24'
        man.write_text(json.dumps(m), 'utf-8')
        with self.assertRaisesRegex(AssertionError, 'system'):
            T.load('linux-1-steady')


if __name__ == '__main__':
    unittest.main()
