// scripts/foreign-consumer.mjs must notice when a foreign project did not use our archives.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { originProblems } from '../scripts/foreign-consumer/origin.mjs';

const CRATES_IO = 'registry+https://github.com/rust-lang/crates.io-index';
const entry = (name, source) => `[[package]]\nname = "${name}"\nversion = "0.1.0"\n${source ? `source = "${source}"\nchecksum = "0"\n` : ''}dependencies = [\n "libc",\n]\n\n`;
const lock = (...entries) => `version = 4\n\n${entries.join('')}`;
const OURS = ['api', 'core', 'shim'];
const EXPECTED = ['api', 'core'];
const good = [entry('api'), entry('core'), entry('libc', CRATES_IO)];

test('archives only: accepted, with either line ending', () => {
  assert.deepEqual(originProblems(lock(...good), OURS, EXPECTED), []);
  assert.deepEqual(originProblems(lock(...good).replaceAll('\n', '\r\n'), OURS, EXPECTED), []);
});

test('one of our crates from the registry is refused, an expected one or not', () => {
  assert.deepEqual(originProblems(lock(entry('api'), entry('core', CRATES_IO)), OURS, EXPECTED), [`core: not from its archive but from ${CRATES_IO}`]);
  assert.equal(originProblems(lock(...good, entry('shim', CRATES_IO)), OURS, EXPECTED).length, 1);
});

test('an expected crate that is not in the lock is refused', () => {
  assert.deepEqual(originProblems(lock(entry('api')), OURS, EXPECTED), ['core: not used']);
});

test('a second version of our crate is refused', () => {
  assert.ok(originProblems(lock(...good, entry('core')), OURS, EXPECTED).includes('core: two versions'));
});

test('a released crate must come from crates.io', () => {
  assert.deepEqual(originProblems(lock(...good, entry('shim', CRATES_IO)), OURS, EXPECTED, ['shim']), []);
  assert.deepEqual(originProblems(lock(...good, entry('shim')), OURS, EXPECTED, ['shim']), ['shim: not from crates.io']);
});
