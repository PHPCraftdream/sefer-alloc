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

    def test_a_round_counted_twice_is_refused(self):
        gz = self.data / 'linux-1-steady.p1.jsonl.gz'
        lines = gzip.decompress(gz.read_bytes()).decode().splitlines()
        first, last = json.loads(lines[0]), json.loads(lines[-1])
        self.assertNotEqual(first['round'], last['round'])
        last['round'] = first['round']
        lines[-1] = json.dumps(last)
        raw = ('\n'.join(lines) + '\n').encode()
        gz.write_bytes(gzip.compress(raw))
        man = self.data / 'linux-1-steady.manifest.json'
        m = json.loads(man.read_text('utf-8'))
        m['raw_sha256'][0] = hashlib.sha256(raw).hexdigest()
        man.write_text(json.dumps(m), 'utf-8')
        with self.assertRaisesRegex(AssertionError, 'rounds'):
            T.load('linux-1-steady')


if __name__ == '__main__':
    unittest.main()
