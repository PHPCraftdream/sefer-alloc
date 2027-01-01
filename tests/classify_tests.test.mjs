// Test suite for scripts/classify-tests.mjs + scripts/classify-tests/{toml,
// discover,features,pins,groups,report}.mjs.
//
// Strategy: ground truth by construction. Most tests build synthetic trees in
// mkdtempSync(tmpdir)/classify-tests-* dirs (removed in after/finally) and
// assert against the modules' own documented outputs. The final block is a
// CLI smoke test against THIS repo via spawnSync — those assertions are
// DATA-PINNED: they pin today's measured values; if tests/ changes, the
// numbers legitimately change. Internal-consistency assertions (coverage,
// CSV row count) hold regardless.
//
// Node >= 24, ESM, zero npm dependencies. No cargo, no network, no writes
// outside os.tmpdir().

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync, existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

import { parseToml, packageValue } from '../scripts/classify-tests/toml.mjs';
import { discoverTargets, explicitTestTargets } from '../scripts/classify-tests/discover.mjs';
import {
  classifySource, cfgFacts, deriveFirstConfigWinMarkers, fileLevelInnerAttrs,
  FIRST_CONFIG_WIN_CANDIDATES, listSrcRustFiles, markerRegex,
  rawMatchZone, stripComments, stripCommentsKeepStrings,
} from '../scripts/classify-tests/features.mjs';
import {
  collectPinSurfaces, scanAllPins, scanJ13HashPins, scanPins, scanPublishedCounts,
} from '../scripts/classify-tests/pins.mjs';
import {
  assertGroupInvariants, buildGroups, groupKey, intersections, mergeability,
  pilotCandidate, relaxationLadder, themePrefix,
} from '../scripts/classify-tests/groups.mjs';
import { PLAN_HYPOTHESES, renderReport, renderSummary } from '../scripts/classify-tests/report.mjs';
import {
  createInventoryTrees, generateTree, runClassifier, mergeInputs, mergeFile,
  REPORT_PATH, CSV_PATH, csvValue,
} from './classify_report_fixture.mjs';

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');

const HEX64 = 'a'.repeat(64);

test('Windows lazy-commit regressions pin literal commands and grep logs', () => {
  const action = readFileSync(join(repoRoot, '.github/actions/ci-test-windows/action.yml'), 'utf8');
  const baseFeatures = 'production internals lazy-commit-fault-injection';
  for (const [target, count, log] of [['lazy_commit_b2_grow', 7, 'b2-grow'], ['lazy_commit_b3_recycle', 5, 'b3-recycle'], ['lazy_commit_b4_matrix', 21, 'b4-matrix'], ['lazy_commit_frontier', 5, 'frontier']]) {
    const features = target === 'lazy_commit_b4_matrix'
      ? 'production internals bench-internals lazy-commit-fault-injection'
      : baseFeatures;
    const path = `$RUNNER_TEMP/lazy-commit-${log}-windows.log`;
    const command = `cargo test --locked --release --features "${features}" --test ${target} -- --test-threads=1 2>&1 | tee "${path}"`;
    assert(action.includes(`${command} || failed=1`));
    assert(action.includes(`grep -F "result: ok. ${count} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;" "${path}" || failed=1`));
  }
  assert(action.includes('exit $failed'));
  const featureInvocations = action.split('\n').filter((line) => line.includes('cargo test --locked --release --features') && line.includes('lazy-commit-fault-injection'));
  assert.deepEqual(featureInvocations.filter((line) => line.includes('bench-internals')).map((line) => line.match(/--test (\S+)/)?.[1]), ['lazy_commit_b4_matrix']);
  assert(action.includes('cargo test --locked --features "production misuse-checks medium-classes internals bench-internals" --test oxx_r2_02_realloc_lazy_commit_frontier 2>&1 | tee "$RUNNER_TEMP/win-oxx-r2-02-frontier.log"'));
  assert(action.includes('grep -F "test realloc_with_bogus_layout_past_lazy_commit_frontier_rejected_not_crashed ... ok" "$RUNNER_TEMP/win-oxx-r2-02-frontier.log"'));
  assert(action.includes('grep -F "result: ok. 1 passed; 0 failed; 1 ignored;" "$RUNNER_TEMP/win-oxx-r2-02-frontier.log"'));
});
/** Create a fresh temp workspace dir with optional relative-path files. */
function makeTree(files = {}) {
  const dir = mkdtempSync(join(tmpdir(), 'classify-tests-'));
  for (const [rel, content] of Object.entries(files)) {
    const abs = join(dir, rel);
    mkdirSync(dirname(abs), { recursive: true });
    writeFileSync(abs, content);
  }
  return dir;
}

/** Minimal synthetic manifest doc for discoverTargets. */
function manifestOf(tomlText) {
  return parseToml(tomlText || '[package]\nname = "synth"\n');
}

// ---------------------------------------------------------------- 1. toml.mjs

test('parseToml: plain tables, booleans, quoted keys', () => {
  const doc = parseToml([
    '[package]',
    'name = "x"',
    'autotests = true',
    '',
    "[target.'cfg(loom)'.dev-dependencies]",
    'loom = "0.3"',
  ].join('\n'));
  const pkg = doc.sections.find((s) => s.kind === 'table' && s.path[0] === 'package');
  assert.equal(pkg.values.autotests, true);
  assert.equal(pkg.values.name, 'x');
  const tgt = doc.sections.find((s) => s.path.join('.') === 'target.cfg(loom).dev-dependencies');
  assert.equal(tgt.values.loom, '0.3');
});

test('parseToml: [[test]] array tables accumulate', () => {
  const doc = parseToml([
    '[[test]]',
    'name = "a"',
    'harness = false',
    '[[test]]',
    'name = "b"',
    'test = false',
  ].join('\n'));
  const tests = doc.sections.filter((s) => s.kind === 'array' && s.path[0] === 'test');
  assert.equal(tests.length, 2);
  assert.deepEqual(tests.map((t) => t.values.name), ['a', 'b']);
  assert.equal(tests[0].values.harness, false);
});

test('parseToml: multi-line arrays and comments', () => {
  const doc = parseToml([
    '# full-line comment',
    '[package]',
    'autotests = true # trailing comment',
    'features = [',
    '  "alloc-core", # inside array',
    '  "std",',
    ']',
  ].join('\n'));
  const pkg = doc.sections.find((s) => s.path[0] === 'package');
  assert.equal(pkg.values.autotests, true);
  assert.deepEqual(pkg.values.features, ['alloc-core', 'std']);
});

test('parseToml: throws on unbalanced input', () => {
  assert.throws(() => parseToml('[package\nname = "x"'), /unparsable/);
  assert.throws(() => parseToml('key = [1, 2'), /unbalanced|unparsable/);
  assert.throws(() => parseToml('garbage line without equals'), /unparsable/);
});

test("packageValue reads [package] autotests (present and absent)", () => {
  const present = parseToml('[package]\nautotests = false\n');
  assert.equal(packageValue(present, 'autotests', true), false);
  const absent = parseToml('[package]\nname = "x"\n');
  assert.equal(packageValue(absent, 'autotests', true), true);
  assert.equal(packageValue(absent, 'autotests', false), false);
});

// ------------------------------------------------------------ 2. discover.mjs

test('discover: depth-1 tests/<dir>/main.rs is a target; deeper main.rs is not', () => {
  const files = [
    'tests/mydir/main.rs',
    'tests/compile_fail/case1/src/main.rs',
    'tests/compile_fail/case1/src/lib.rs',
  ];
  const { targets, nonTargets } = discoverTargets(files, manifestOf());
  const names = targets.map((t) => t.name);
  assert.deepEqual(names, ['mydir']);
  assert.equal(targets[0].path, 'tests/mydir/main.rs');
  assert.equal(targets[0].declared_explicit, false);
  const kinds = Object.fromEntries(nonTargets.map((n) => [n.path, n.kind]));
  assert.equal(kinds['tests/compile_fail'], 'directory-fixture');
  assert.equal(kinds['tests/compile_fail/case1'], 'directory-fixture');
  assert.equal(kinds['tests/compile_fail/case1/src/main.rs'], 'support-module');
  assert.equal(kinds['tests/compile_fail/case1/src/lib.rs'], 'support-module');
});

test('discover: flat tests/*.rs auto-discovery and explicit path claim (no dup)', () => {
  const files = ['tests/flat_a.rs', 'tests/flat_b.rs', 'tests/implied.rs'];
  const { targets, explicitCount } = discoverTargets(files, manifestOf(
    '[[test]]\nname = "flat_a"\npath = "tests/flat_a.rs"\n\n[[test]]\nname = "implied"\n'));
  assert.equal(explicitCount, 2);
  assert.deepEqual(targets.map((t) => t.name).sort(), ['flat_a', 'flat_b', 'implied']);
  const fa = targets.find((t) => t.name === 'flat_a');
  assert.equal(fa.declared_explicit, true);
  const fb = targets.find((t) => t.name === 'flat_b');
  assert.equal(fb.declared_explicit, false);
  const implied = targets.find((t) => t.name === 'implied');
  assert.equal(implied.path, 'tests/implied.rs');
  // every file exactly once
  const paths = targets.map((t) => t.path);
  assert.deepEqual(paths, files, 'every file appears exactly once');
});

test('discover: duplicate target name throws', () => {
  const files = ['tests/dup/main.rs', 'tests/dup.rs'];
  assert.throws(() => discoverTargets(files, manifestOf('[[test]]\nname = "dup"\n')),
    /duplicate target name/);
});

test('discover: autotests=false keeps only explicit targets, reclassifies files', () => {
  const { targets, nonTargets } = discoverTargets(['tests/only.rs', 'tests/auto.rs'],
    manifestOf('[package]\nautotests = false\n\n[[test]]\nname = "only"\n'));
  assert.deepEqual(targets.map((t) => t.name), ['only']);
  const auto = nonTargets.find((n) => n.path === 'tests/auto.rs');
  assert.ok(auto, 'auto-discovered file reclassified as non-target');
});

test('discover: test=false / harness=false / required-features flow into fields', () => {
  const toml = [
    '[package]',
    'name = "synth"',
    '',
    '[[test]]',
    'name = "a"',
    'test = false',
    'harness = false',
    'required-features = ["alloc-core", "std"]',
  ].join('\n');
  const [t] = explicitTestTargets(manifestOf(toml));
  assert.equal(t.test_enabled, false);
  assert.equal(t.harness, false);
  assert.deepEqual(t.required_features, ['alloc-core', 'std']);
  // defaults when keys absent
  const [d] = explicitTestTargets(manifestOf('[[test]]\nname = "b"\n'));
  assert.equal(d.test_enabled, true);
  assert.equal(d.harness, true);
  assert.deepEqual(d.required_features, []);
});

test('discover: non-target kinds and exact single coverage of every file', () => {
  const files = [
    'tests/real.rs', 'tests/sub/main.rs', 'tests/run.mjs', 'tests/reg.proptest-regressions',
    'tests/data.txt', 'tests/empty_dir/.keep', 'tests/fixtures/helper.rs',
  ];
  const { targets, nonTargets } = discoverTargets(files, manifestOf());
  const kindOf = {};
  for (const n of nonTargets) kindOf[n.path] = n.kind;
  assert.equal(kindOf['tests/fixtures'], 'directory-fixture');
  assert.equal(kindOf['tests/fixtures/helper.rs'], 'support-module',
    '.rs inside a non-target subdir is a support-module');
  assert.equal(kindOf['tests/run.mjs'], 'mjs-script');
  assert.equal(kindOf['tests/reg.proptest-regressions'], 'proptest-regressions');
  assert.equal(kindOf['tests/data.txt'], 'other-file');
  assert.equal(kindOf['tests/empty_dir'], 'directory-fixture');
  // sub/main.rs at depth 1 IS a target named sub
  assert.ok(targets.some((t) => t.name === 'sub' && t.path === 'tests/sub/main.rs'));
  const paths = [...targets, ...nonTargets].map((entry) => entry.path);
  assert.equal(new Set(paths).size, paths.length, 'no double-count');
  const listed = [...targets.map((t) => t.path),
    ...nonTargets.filter((n) => n.kind !== 'directory-fixture').map((n) => n.path)];
  assert.deepEqual(listed.sort(), [...files].sort(), 'every file appears exactly once');
});


// ----------------------------------------------------------- 3. features.mjs

test('stripComments (zone b) removes comments AND string contents', () => {
  const src = [
    '// line comment with loom::model mention',
    '/* block comment #[global_allocator] */',
    '//! doc comment mention of with_config',
    'let s = "string with #[global_allocator] inside";',
    'let c = \'x\';',
    'fn main() {}',
  ].join('\n');
  const b = stripComments(src);
  assert.ok(!/global_allocator|loom|with_config|string with/.test(b),
    'zone b erases comments and string contents');
  assert.ok(/fn main/.test(b));
  const a = stripCommentsKeepStrings(src);
  assert.ok(!/doc comment mention/.test(a), 'doc/line comments still stripped in zone a');
  assert.ok(/string with #\[global_allocator\] inside/.test(a),
    'zone a preserves string literal contents');
});

test('zone a keeps feature names in inner cfg attrs; doc-comment markers never fire', () => {
  const src = [
    '//! mentions #[global_allocator] in a doc comment only',
    '#![cfg(feature = "alloc-core")]',
    'fn main() {}',
  ].join('\n');
  const stripped = stripCommentsKeepStrings(src);
  assert.ok(stripped.includes('"alloc-core"'), 'cfg feature name survives zone a');
  const facts = classifySource(src, []);
  assert.equal(facts.global_allocator, false,
    'doc-comment mention of #[global_allocator] must not fire');
  assert.deepEqual(facts.cfg_features, ['alloc-core']);
});

test('fileLevelInnerAttrs: only pre-item #![cfg(/#![cfg_attr( are file-level', () => {
  const multi = [
    '#![cfg(',
    '    feature = "alloc-core",',
    '    not(feature = "std")',
    ')]',
    'use std::vec::Vec;',
    '#![cfg(feature = "late")]', // after an item: ignored
  ].join('\n');
  const attrs = fileLevelInnerAttrs(stripCommentsKeepStrings(multi));
  assert.equal(attrs.length, 1);
  assert.equal(attrs[0].kind, 'cfg');
  assert.ok(attrs[0].body.includes('alloc-core'));
  assert.ok(!attrs[0].body.includes('late'));

  const itemLevel = ['use std::vec::Vec;', '#[cfg(miri)]', 'fn f() {}'].join('\n');
  const facts = classifySource(itemLevel, []);
  assert.equal(facts.file_level_cfg, null);
  assert.equal(facts.miri_only, false,
    'miri in an item-level #[cfg(miri)] is not file-level');

  const cfgAttr = ['#![cfg_attr(miri, feature = "miri-core")]', 'fn main() {}'].join('\n');
  const f2 = classifySource(cfgAttr, []);
  assert.ok(f2.file_level_cfg_attr.includes('miri'));
  assert.equal(f2.miri_only, true,
    'miri inside #![cfg_attr(miri, ...)] IS in the file-level attr text');
  assert.ok(!fileLevelInnerAttrs(stripCommentsKeepStrings(
    '#[cfg(miri)]\nfn f() {}')).some((a) => a.kind === 'cfg_attr'),
  'item-level #[cfg] is not a file-level attr');
});

test('classifySource: global_allocator real vs comment-only vs string-only', () => {
  const real = classifySource('#[global_allocator]\nstatic A: X = X;\n', []);
  assert.equal(real.global_allocator, true);
  const commented = classifySource('// #[global_allocator] in a comment\nfn main() {}\n', []);
  assert.equal(commented.global_allocator, false);
  const strOnly = classifySource('const S: &str = "#[global_allocator]";\nfn main() {}\n', []);
  assert.equal(strOnly.global_allocator, false);
});

test('classifySource: first_config_wins marker matching with word boundaries', () => {
  const markers = [{ marker: 'with_config' }, { marker: 'without_config' }];
  const hit = classifySource('let x = with_config(a, b);\n', markers);
  assert.deepEqual(hit.first_config_wins, ['with_config']);
  const neg = classifySource('let x = without_config(a);\n', markers);
  assert.deepEqual(neg.first_config_wins, ['without_config'],
    "'without_config' must not match marker 'with_config'");
  const commented = classifySource('// with_config in comment\n', markers);
  assert.deepEqual(commented.first_config_wins, []);
});

test('classifySource: process_spawn signals', () => {
  const yes = [
    'use std::process::Command;',
    'fn main() { let c = Command::new("x"); }',
  ].join('\n');
  assert.equal(classifySource(yes, []).process_spawn, true);
  const importBraces = [
    'use std::process::{Command, Output};',
    'fn main() { Command::new("x"); }',
  ].join('\n');
  assert.equal(classifySource(importBraces, []).process_spawn, true,
    'braced import + bare Command::new counts');
  assert.equal(classifySource('let e = std::env::current_exe()?;', []).process_spawn, true);
  assert.equal(classifySource('let k = CARGO_BIN_EXE_tool;', []).process_spawn, true,
    'unquoted CARGO_BIN_EXE_ token fires; inside string literals the token is ' +
    'erased by zone b (documented module behavior)');
  assert.equal(classifySource('thread::spawn(|| {});', []).process_spawn, false,
    'thread::spawn is NOT process spawn');
  assert.equal(classifySource('tokio::spawn(f());', []).process_spawn, false,
    'tokio::spawn is NOT process spawn');
});

test('classifySource: abort / should_panic / catch_unwind / main_fn / line count', () => {
  assert.equal(classifySource('std::process::abort();', []).abort_marker, true);
  assert.equal(classifySource('libc::abort();', []).abort_marker, true);
  assert.equal(classifySource('panic!("x");', []).abort_marker, false);
  assert.equal(classifySource('#[should_panic]\n#[test]\nfn t() {}', []).should_panic, true);
  assert.equal(classifySource('std::panic::catch_unwind(f);', []).catch_unwind, true);
  assert.equal(classifySource('fn main() {}', []).main_fn, true);
  assert.equal(classifySource('fn not_main() {}', []).main_fn, false);
  const lines = classifySource('a\nb\nc', []).lines;
  assert.equal(lines, 3);
});

test('classifySource: loom/miri/kani gating (file-level cfg vs usage vs prose)', () => {
  const cfgLoom = classifySource('#![cfg(loom)]\nfn main() {}', []);
  assert.equal(cfgLoom.loom_only, true);
  const usageLoom = classifySource('loom::model(f);', []);
  assert.equal(usageLoom.loom_only, true);
  const proseLoom = classifySource('// the loom model here\nfn main() {}', []);
  assert.equal(proseLoom.loom_only, false, 'bare loom word in a comment is not loom_only');
  const miri = classifySource('#![cfg_attr(miri, doctest)]\nfn main() {}', []);
  assert.equal(miri.miri_only, true);
  const miriCode = classifySource('fn f() { /* miri */ }', []);
  assert.equal(miriCode.miri_only, false);
  const kani = classifySource('#![cfg(kani)]\nfn main() {}', []);
  assert.equal(kani.kani_gated, true);
});

test('classifySource: cfgFacts extracts features and known cfg keys', () => {
  const { features, keys } = cfgFacts(['feature = "alloc-core", miri, target_os = "windows"']);
  assert.deepEqual(features, ['alloc-core']);
  assert.ok(keys.includes('miri'));
  assert.ok(keys.includes('target_os'));
});

test('deriveFirstConfigWinMarkers keeps only candidates present in src-like input', () => {
  const fixture = { 'src/a.rs': 'pub fn with_config() {}\n' };
  const srcDir = makeTree(fixture);
  const files = listSrcRustFiles(Object.keys(fixture), 'src');
  assert.deepEqual(files, ['src/a.rs']);
  const markers = deriveFirstConfigWinMarkers(srcDir, ['with_config', 'config_conflicts'], files, []);
  assert.deepEqual(markers, [{ marker: 'with_config', src_hit: { file: 'src/a.rs', line: 1 } }]);
  // markerRegex escapes and word-bounds
  assert.ok(markerRegex('with_config').test('x.with_config(y)'));
  assert.ok(!markerRegex('with_config').test('x.without_config(y)'));
  rmSync(srcDir, { recursive: true, force: true });
  void FIRST_CONFIG_WIN_CANDIDATES; // exported list exists; exercised via repo smoke test
});

test('rawMatchZone: classifies first-match zone as code/comment/string-literal', () => {
  assert.equal(rawMatchZone('let x = loom::model();', /\bloom\b/), 'code');
  assert.equal(rawMatchZone('// loom here\nfn f() {}', /\bloom\b/), 'comment');
  assert.equal(rawMatchZone('let s = "loom";', /\bloom\b/), 'string-literal');
  assert.equal(rawMatchZone('fn f() {}', /\bloom\b/), null);
});

// --------------------------------------------------------------- 4. pins.mjs

test('scanPins: word-boundary counting and kinds', () => {
  const surfaces = [
    { file: '.github/workflows/ci.yml', kind: 'ci_workflow', text: 'run --test alpha --test alpha-x' },
    { file: '.github/actions/a/action.yml', kind: 'ci_action', text: 'runs beta twice beta' },
    { file: 'scripts/x.mjs', kind: 'script', text: 'spawn("alpha")' },
    { file: 'docs/guide.md', kind: 'doc', text: 'see beta in docs' },
    { file: 'docs/verification/rules.json', kind: 'doc_json', text: 'gamma is covered' },
  ];
  const per = scanPins(surfaces, ['alpha', 'beta', 'gamma']);
  assert.equal(per.get('alpha').count, 3,
    'alpha + alpha-x both hit in ci.yml (hyphen is a word boundary) + script');
  assert.equal(per.get('alpha').hits[0].kind, 'ci_workflow');
  assert.equal(per.get('beta').count, 3);
  assert.equal(per.get('beta').hits.map((h) => h.kind).sort().join(','),
    'ci_action,doc');
  assert.equal(per.get('gamma').hits[0].kind, 'doc_json');
  assert.ok(!per.has('alph'), 'word boundary: alph must not hit alpha');
  assert.equal(scanPins(surfaces, ['alph']).size, 0);
});

test('scanPublishedCounts: doc-only count patterns', () => {
  const surfaces = [
    { file: 'README.md', kind: 'doc', text: '562 integration test files exist\nand 12 of 34 tests pass\n(99 files) total' },
    { file: 'scripts/j13x.mjs', kind: 'script', text: '562 integration test files' },
  ];
  const counts = scanPublishedCounts(surfaces);
  assert.equal(counts.length, 3, 'one record per matching README line; one per line');
  assert.ok(counts.every((c) => c.file === 'README.md'), 'scripts are not doc surfaces');
  const nums = counts.flatMap((c) => c.numbers);
  assert.ok(nums.includes(562) && nums.includes(12) && nums.includes(34) && nums.includes(99));
});

const HEX_B = 'b'.repeat(64);

test('scanJ13HashPins: table shape pins, const binding resolves, prose does not', () => {
  const direct = {
    file: 'scripts/j13a_pins.mjs', kind: 'script',
    text: `import { createHash } from 'node:crypto';\nconst h = createHash('sha256');\nconst T = {\n  'src/a.rs': '${HEX_B}',\n  "tests/x.rs": "${HEX64}",\n};\n// prose: we also hash tests/prose.rs later\n`,
  };
  const r1 = scanJ13HashPins([direct]);
  assert.deepEqual(r1.j13Scripts, ['scripts/j13a_pins.mjs']);
  assert.deepEqual(r1.j13HashPins, ['scripts/j13a_pins.mjs'], 'createHash detected');
  const paths = r1.hashPinnedFiles.map((e) => e.path).sort();
  assert.deepEqual(paths, ['src/a.rs', 'tests/x.rs']);
  assert.equal(r1.hashPinnedFiles.find((e) => e.path === 'tests/x.rs').hex, HEX64);
  assert.ok(!r1.hashPinnedFiles.some((e) => e.path.includes('prose')),
    'a 64-hex string NOT adjacent to a path / prose path mention does not pin');
  assert.equal(r1.testsFilesHashPinned.length, 1);
  assert.equal(r1.srcOrOtherFilesHashPinned.length, 1);

  const bound = {
    file: 'scripts/j13b_bound.mjs', kind: 'script',
    text: `const h = createHash('sha256');\nconst FRESH = 'tests/fresh.rs';\nconst T = { [FRESH]: '${HEX_B}' };\n`,
  };
  const r2 = scanJ13HashPins([bound]);
  assert.deepEqual(r2.hashPinnedFiles.map((e) => e.path), ['tests/fresh.rs'],
    'const NAME=path binding resolves in [NAME]: hex entries');

  const noHash = {
    file: 'scripts/j13c_nohash.mjs', kind: 'script',
    text: `const T = { 'src/a.rs': '${HEX_B}' }; // no hashing helper used here\n`,
  };
  const r3 = scanJ13HashPins([noHash]);
  assert.deepEqual(r3.j13HashPins, [], 'no hashing marker -> not a hash-pin script');
  assert.equal(r3.hashPinnedFiles.length, 0);

  const nonJ13 = {
    file: 'scripts/other.mjs', kind: 'script',
    text: `createHash('sha256'); const T = { 'src/a.rs': '${HEX_B}' };`,
  };
  assert.equal(scanJ13HashPins([nonJ13]).j13Scripts.length, 0,
    'non-j13 script names are ignored');

  const hashingScriptProse = {
    file: 'scripts/j13d_prose.mjs', kind: 'script',
    text: `createHash('sha256');\n// GO/NO-GO: verify tests/mentioned.rs matches first\n`,
  };
  const r4 = scanJ13HashPins([hashingScriptProse]);
  assert.equal(r4.hashPinnedFiles.length, 0,
    'prose mention of a tests/ path in a hashing script does NOT pin');
});

test('collectPinSurfaces: kinds and sorted surface inventory on a synthetic tree', () => {
  const fixture = {
    '.github/workflows/ci.yml': 'on: push\n',
    '.github/actions/prep/action.yml': 'name: prep\n',
    'scripts/tool.mjs': 'export {};\n',
    'README.md': 'readme\n',
    'docs/sub/g.md': 'doc\n',
    'docs/verification/rules.json': '{}\n',
    'docs/perf/raw.log': 'noise\n',
  };
  const dir = makeTree(fixture);
  const surfaces = collectPinSurfaces(dir, Object.keys(fixture));
  const kinds = surfaces.map((s) => s.kind);
  assert.ok(kinds.includes('ci_workflow') && kinds.includes('ci_action'));
  assert.ok(kinds.includes('script') && kinds.includes('doc') && kinds.includes('doc_json'));
  const files = surfaces.map((s) => s.file);
  const cmp = (a, b) => a.localeCompare(b);
  assert.deepEqual(files.map((f) => `${f}`), [...files].sort(cmp), 'surfaces sorted by file');
  assert.equal(surfaces.find((s) => s.file === 'README.md').kind, 'doc');
  assert.ok(!surfaces.some((s) => s.file.endsWith('.log')), 'non-md/json noise skipped');
  rmSync(dir, { recursive: true, force: true });
});

// -------------------------------------------------------------- 5. groups.mjs

const cleanFacts = () => ({
  file_level_cfg: null, file_level_cfg_attr: null, cfg_features: [], cfg_keys: [],
  global_allocator: false, first_config_wins: [], process_spawn: false,
  abort_marker: false, should_panic: false, catch_unwind: false,
  loom_only: false, loom_mentions: false, miri_only: false, kani_gated: false,
  main_fn: false, lines: 1,
});
const cleanTarget = (name, over = {}) => ({
  name, path: `tests/${name}.rs`, declared_explicit: false,
  harness: true, test_enabled: true, required_features: [], ...over,
});

test('themePrefix extraction', () => {
  assert.equal(themePrefix('regression_r4_3_x'), 'regression');
  assert.equal(themePrefix('b4_r1_pin_cache'), 'b4');
  assert.equal(themePrefix('alloc_core_batch'), 'alloc');
  assert.equal(themePrefix('plainname'), 'plainname');
});

test('mergeability: each blocker individually flips a synthetic target unmergeable', () => {
  const base = { target: cleanTarget('t'), facts: cleanFacts(), externalPins: { count: 0, hits: [] } };
  assert.deepEqual(mergeability(base.target, base.facts, base.externalPins),
    { mergeable: true, reasons: [] });

  const cases = [
    ['global_allocator', { ...base, facts: { ...cleanFacts(), global_allocator: true } }, 'global_allocator'],
    ['first_config_wins', { ...base, facts: { ...cleanFacts(), first_config_wins: ['with_config'] } }, 'first_config_wins:with_config'],
    ['process_spawn', { ...base, facts: { ...cleanFacts(), process_spawn: true } }, 'process_spawn'],
    ['abort', { ...base, facts: { ...cleanFacts(), abort_marker: true } }, 'abort'],
    ['loom_only', { ...base, facts: { ...cleanFacts(), loom_only: true } }, 'loom_only'],
    ['miri_only', { ...base, facts: { ...cleanFacts(), miri_only: true } }, 'miri_only'],
    ['kani_gated', { ...base, facts: { ...cleanFacts(), kani_gated: true } }, 'kani_gated'],
    ['harness_false', { ...base, target: cleanTarget('t', { harness: false }) }, 'harness_false'],
    ['test_disabled', { ...base, target: cleanTarget('t', { test_enabled: false }) }, 'test_disabled'],
    ['required_features', { ...base, target: cleanTarget('t', { required_features: ['std'] }) }, 'required_features:std'],
    ['file_cfg', { ...base, facts: { ...cleanFacts(), file_level_cfg: 'loom' } }, 'file_cfg'],
    ['externally_pinned', { ...base, externalPins: { count: 1, hits: [{ kind: 'ci_workflow', file: 'wf.yml', count: 1 }] } }, 'externally_pinned:ci_workflow@wf.yml'],
  ];
  for (const [label, row, slug] of cases) {
    const m = mergeability(row.target, row.facts, row.externalPins);
    assert.equal(m.mergeable, false, `${label} must block`);
    assert.ok(m.reasons.includes(slug), `${label}: expected slug ${slug} in ${m.reasons}`);
  }
  // informational flags never block
  const info = mergeability(cleanTarget('t'),
    { ...cleanFacts(), should_panic: true, catch_unwind: true, main_fn: true },
    { count: 0, hits: [] });
  assert.equal(info.mergeable, true);
});

test('groupKey: uniform required-features + uniform cfg discriminate feature-only diffs', () => {
  const mk = (name, feats, cfg) => ({
    target: cleanTarget(name, { required_features: feats }),
    facts: { ...cleanFacts(), file_level_cfg: cfg },
  });
  const a1 = mk('alpha_one', ['std'], null);
  const a2 = mk('alpha_two', ['std'], null);
  assert.equal(groupKey(a1.target, a1.facts), groupKey(a2.target, a2.facts),
    'same theme + same features + no cfg share a key');
  const b1 = mk('alpha_one', ['alloc-core'], null);
  assert.notEqual(groupKey(a1.target, a1.facts), groupKey(b1.target, b1.facts),
    'differing feature names produce a different key');
  const c1 = mk('alpha_one', ['std'], 'loom');
  assert.notEqual(groupKey(a1.target, a1.facts), groupKey(c1.target, c1.facts),
    'differing file-level cfg produces a different key');
});

test('groups: saved_links = members - 1 and invariants hold', () => {
  const rows = ['g1_a', 'g1_b', 'g1_c', 'g2_a'].map((n) => ({
    target: cleanTarget(n), facts: cleanFacts(),
  }));
  const groups = buildGroups(rows);
  assert.equal(groups.size, 2);
  assert.equal(groups.get('g1|-|-').savedLinks, 2);
  assert.equal(groups.get('g2|-|-').savedLinks, 0);
  const names = rows.map((r) => r.target.name).sort((a, b) => a.localeCompare(b));
  assert.equal(assertGroupInvariants(names, groups), true);
});

test('relaxationLadder: monotone fileCount, one pilotEligible rung, tie-break pilot', () => {
  const pinned = { count: 1, hits: [{ kind: 'doc', file: 'README.md', count: 1 }] };
  const rows = [
    { target: cleanTarget('x_a'), facts: cleanFacts(), externalPins: { count: 0, hits: [] } },
    { target: cleanTarget('x_b'), facts: cleanFacts(), externalPins: { count: 0, hits: [] } },
    { target: cleanTarget('x_c', { required_features: ['std'] }), facts: cleanFacts(),
      externalPins: { count: 0, hits: [] } },
    { target: cleanTarget('x_d'), facts: { ...cleanFacts(), file_level_cfg: 'loom' },
      externalPins: { count: 0, hits: [] } },
    { target: cleanTarget('x_e'), facts: cleanFacts(), externalPins: pinned },
  ];
  const ladder = relaxationLadder(rows);
  assert.deepEqual(ladder.map((r) => r.rung),
    ['strict', 'compat', 'looser-features', 'looser-cfg', 'allow-pinned']);
  const counts = ladder.map((r) => r.fileCount);
  for (let i = 1; i < counts.length; i++) {
    assert.ok(counts[i] >= counts[i - 1], `fileCount monotone at ${ladder[i].rung}`);
  }
  assert.equal(counts[0], 2, 'strict pool excludes features/cfg/pinned');
  assert.equal(counts[1], 4, 'compat admits uniform-key feature/cfg members (x_c, x_d)');
  assert.equal(counts[2], 4, 'looser-features same pool (features already keyed)');
  assert.equal(counts[3], 4, 'looser-cfg admits the cfg file into a theme-level key');
  assert.equal(counts[4], 5, 'allow-pinned adds the pinned file');
  assert.deepEqual(ladder.filter((r) => r.pilotEligible).map((r) => r.rung), ['compat'],
    'exactly one pilotEligible rung');
  const ap = ladder.find((r) => r.rung === 'allow-pinned');
  assert.equal(ap.pilotEligible, false);
  assert.match(ap.eligibilityReason, /NOT pilot-eligible/);
});

test('pilotCandidate: max saved_links, tie broken lexicographically', () => {
  const groups = new Map([
    ['b|k', { key: 'b|k', members: ['b1', 'b2'], savedLinks: 1 }],
    ['a|k', { key: 'a|k', members: ['a1', 'a2'], savedLinks: 1 }],
    ['c|k', { key: 'c|k', members: ['c1'], savedLinks: 0 }],
  ]);
  assert.equal(pilotCandidate(groups).key, 'a|k');
  groups.get('c|k').savedLinks = 5;
  assert.equal(pilotCandidate(groups).key, 'c|k');
});

test('intersections: sizes <= min(|A|,|B|), zero-count sets safe', () => {
  const rows = [
    { name: 'a', flags: { ga: true, sp: false, fw: ['m1'] } },
    { name: 'b', flags: { ga: true, sp: true, fw: [] } },
  ];
  const flags = ['ga', 'sp', 'fw'];
  const { sets, matrix } = intersections(rows, flags);
  assert.equal(sets.ga, 2);
  assert.equal(sets.sp, 1);
  assert.equal(sets.fw, 1);
  for (const a of flags) for (const b of flags) {
    assert.ok(matrix[a][b] <= Math.min(sets[a], sets[b]));
  }
  const empty = intersections([{ name: 'z', flags: { ga: false } }], ['ga']);
  assert.equal(empty.sets.ga, 0);
  assert.equal(empty.matrix.ga.ga, 0);
});

// ------------------------------------------------- 6. report renderer (pure)

function reportFixture({ manyMembers = false, emptySet = false } = {}) {
  const members = manyMembers
    ? ['m1', 'm2', 'm3', 'm4', 'm5', 'm6', 'm7', 'm8', 'm9', 'm10']
    : ['m1', 'm2'];
  const flags = ['ga', 'sp'];
  const sets = { ga: emptySet ? 0 : 1, sp: 1 };
  return {
    identity: { trackedInputsClean: true },
    counts: { targets: 2, externally_pinned: 0, nonTargets: 0, topLevelNonTargets: 0,
      topLevelEntries: 2, groupCount: 1, totalSavedLinks: 1, mergeable: 2 },
    markerList: [{ marker: 'with_config', src_hit: 'src/a.rs:1', provenance: 'derived' }],
    pins: {
      surfaceFiles: [{ file: 'README.md', kind: 'doc' }],
      publishedCounts: [],
      j13HashPins: [],
      testsFilesHashPinned: [],
      srcOrOtherFilesHashPinned: [],
    },
    hypothesesRows: PLAN_HYPOTHESES.map((h) => ({ metric: h.metric, naive: 0, measured: 0 })),
    intersectionFlags: flags,
    intersections: {
      sets,
      matrix: { ga: { ga: sets.ga, sp: emptySet ? 0 : 1 }, sp: { ga: emptySet ? 0 : 1, sp: 1 } },
    },
    nonTargets: [],
    groups: [{ key: 'x|-|-', members, savedLinks: members.length - 1 }],
    pilot: { key: 'x|-|-', members, savedLinks: members.length - 1 },
    relaxation: [{
      rung: 'compat', description: 'd', pilotEligible: true, eligibilityReason: 'ok',
      fileCount: 2, groupCount: 1, savedLinks: 1,
      pilot: { key: 'x|-|-', members, savedLinks: members.length - 1 },
    }],
    reconciliation: [{
      flag: 'global_allocator', naivePattern: 'p', naive: 0, measured: 0,
      baselineOnly: { count: 0, files: [] }, measuredOnly: { count: 0, files: [] },
    }],
  };
}

test('renderSummary: pure over data; hypotheses columns present', () => {
  const data = reportFixture();
  const out1 = renderSummary(data);
  const out2 = renderSummary(data);
  assert.equal(out1, out2, 'renderer is pure (same data -> same text)');
  for (const col of ['metric', 'plan (2026-11-15)', 'naive grep', 'measured', 'verdict']) {
    assert.ok(out1.includes(col), `hypotheses header column missing: ${col}`);
  }
  assert.ok(out1.includes('plan 2026-11-15'));
  assert.ok(out1.includes('confirmed') || out1.includes('corrected'));
});

test('renderSummary: empty-set intersections render without NaN/undefined/Infinity', () => {
  const out = renderSummary(reportFixture({ emptySet: true }));
  assert.ok(!/NaN|undefined|Infinity|\[object Object\]/.test(out));
});

test('renderSummary: long member lists truncate with "+N more"', () => {
  const many = renderSummary(reportFixture({ manyMembers: true }));
  assert.ok(many.includes('+2 more'), '10 members -> first 8 + "+2 more"');
  const few = renderSummary(reportFixture());
  assert.ok(!few.includes(' more,'), 'short member list not truncated');
});

// ------------------------------------- 7. repo CLI smoke (data-pinned values)

// NOTE: the numeric assertions below PIN TODAY'S MEASURED VALUES of this repo
// (2026-11-15). If tests/ or Cargo.toml changes, these numbers legitimately
// change and the test must be updated. The internal-consistency assertions
// (targets+nonTargets coverage, CSV row count = totalEntries+1) hold
// regardless. No cargo is invoked; the script itself never runs Rust.

function runCli(flag) {
  const r = spawnSync(process.execPath, ['scripts/classify-tests.mjs', flag],
    { cwd: repoRoot, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024,
      env: { ...process.env, CLASSIFY_TESTS_ALLOW_DIRTY: '1' } });
  return r;
}

test('CLI --json: counts match today\'s pinned values and structure holds', () => {
  const r = runCli('--json');
  assert.equal(r.status, 0, `exit 0 (stderr: ${r.stderr})`);
  const data = JSON.parse(r.stdout);
  const c = data.counts;
  // --- data-pinned (updated for the #388/#420 merge; parent classifier run
  // with CLASSIFY_TESTS_ALLOW_DIRTY=1 is ground truth) ---
  // Stage values at this merge: base 544 targets, carve branch 551, main
  // 546. Main's 546 = its prior 544 + the two new root test targets from PRs
  // 497/498; the seven carve-first test targets (p388_carve_first_flag + the
  // six p419_carve_* files) bring the merged total to 546 + 7 = 553.
  // Task #410 adds one root test target (tests/p461_flush_ablation.rs) = 554.
  // Card 302 (task #423 test work) adds one root test target
  // (tests/p302_positive_rescue_retry.rs) = 555; task #427 (P481) adds four
  // more (p481_dense_defaults_off, p481_prefault_fresh_large,
  // p481_prefer_used_large_prefix, p481_dense_config_first_wins) = 559.
  // T715 adds one Python contract inventory entry (non-target), not a Rust
  // integration target; examples/t715_ingress.rs adds no tests/ target.
  assert.equal(c.nonTargets, 1447); // +1: tests/support/commit_serial.rs
  assert.equal(c.topLevelNonTargets, 73);
  assert.equal(c.totalEntries, 2066);
  assert.equal(c.targets, 619); // +1: large_varying_sizes_bounded; +1: pthread_key_exhausted; +2: large_cache_live, numa_reservation_fallback; +2: second_static_of_a_bound_thread, region_creation_allocates; +1: t706_bounded_ingress_sweep_resume; +1: t704_bounded_ingress_sweep; +1: t701_large_realloc_growth_room; +1: aligned_medium_classes; +3: p693_primordial_huge_page_*; +1: t671_judge_contract; +1: t671b_judge_contract; +1: peak_retention; +1: small_lane_batch; +1: free_lane_own_bank; +6: p619_decommit_flag_* root test targets; +3: p504_compact_prefix_on/off and state_byte_heap_magazine_tail; +1: free_route_bank_first; +5: p590_class_div_block, p590_directory_class_summary, p590_refill_followup, p590_same_segment_half_flush, p591_flush_lookup_bank_first; +5: class-record, slow-path, limit and teardown targets of the second audit wave; +1: p664_slab_reserve_unlocked
  assert.equal(c.targetsTestFalse, 9);
  // declaredExplicit: main's 30 + the seven carve-first test targets + the
  // four P481 test targets, each declared with an explicit [[test]] section
  // = 41.
  assert.equal(c.declaredExplicit, 27); // +2: p504_compact_prefix_on/off ([[test]] sections); +1: t701_large_realloc_growth_room ([[test]] section)
  assert.equal(c.harnessFalse, 11);
  // file_level_cfg: main's 493 (its prior 491 + 2 from PRs 497/498) + the
  // seven carve-first test files, each with a pre-item #![cfg(...)
  // (p388_carve_first_flag.rs:1 and each p419_carve_*.rs) = 500.
  // Task #410: p461_flush_ablation.rs carries a pre-item #![cfg(...)] = 501.
  // Card 302 (task #423): p302_positive_rescue_retry.rs carries a pre-item
  // #![cfg(...)] = 502; task #427: each of the four P481 test files carries a
  // pre-item #![cfg(...)] = 506.
  assert.equal(c.file_level_cfg, 574); // +1: large_varying_sizes_bounded; +1: pthread_key_exhausted; +2: large_cache_live, numa_reservation_fallback; +1: second_static_of_a_bound_thread; -1: public_api_root_types gates its items; +1: t706_bounded_ingress_sweep_resume; +1: t704_bounded_ingress_sweep; +1: t701_large_realloc_growth_room; +1: aligned_medium_classes; +3: the p693 tests carry a file-level cfg; +1: peak_retention; +1: small_lane_batch; +1: free_lane_own_bank; +6: the six new p619_decommit_flag_* test files carry a file-level cfg; +3: the three new P504 test files carry a file-level cfg; +1: free_route_bank_first; +5: the five new P590/P591 test files carry a file-level cfg; +5: the second audit wave targets carry a file-level cfg; +1: p664_slab_reserve_unlocked
  assert.equal(c.global_allocator, 61); // +1: region_creation_allocates; slow_path_diag_counters no longer installs it
  // first_config_wins: main's 95 (its prior 93 + 4 from PRs 497/498); the
  // carve-first tests mention
  // `config_conflicts` only inside //! doc comments (stripped zone a) and use
  // `with_sefer_config`, which is not a marker candidate — no delta.
  assert.equal(c.first_config_wins, 119); // +3: second_static_of_a_bound_thread, peak_retention, public_api_root_types name a config; +1: the t706 release test uses an explicit pool config; +3: the p693 tests use explicit configs; +2: peak_retention and the explicit production config of the adaptive-cache tests; +4: the six new p619_decommit_flag_* test files (3 new_with_config + 1 config_conflicts_total); +4: second audit wave tests with explicit configs
  // process_spawn: main's 35 (its prior 34 + 1 from PRs 497/498) + the two
  // carve tests that re-exec the binary
  // via Command::new(current_exe()) (p419_carve_free_before_bump.rs,
  // p419_carve_outer_rescue_retry.rs) = 37; task #406 adds three more
  // re-exec wrappers for the process-wide commit-failure hook
  // (p419_carve_result_contract.rs, p419_carve_sidecar_prepare_retry.rs,
  // p419_carve_virgin_zeroed.rs) = 40; card 302 (task #423 test work) adds
  // one more re-exec wrapper (p302_positive_rescue_retry.rs) = 41.
  assert.equal(c.process_spawn, 37); // +1: small_lane_batch (corrupted-group child); +1: a re-exec child in the second audit wave
  // --- internal consistency (holds regardless of data changes) ---
  assert.equal(c.totalEntries, c.targets + c.nonTargets,
    'targets+nonTargets coverage invariant');
  assert.ok(Array.isArray(data.reconciliation) && data.reconciliation.length > 0);
  assert.ok(Array.isArray(data.relaxation) && data.relaxation.length === 5);
  assert.deepEqual(data.relaxation.filter((x) => x.pilotEligible).map((x) => x.rung),
    ['compat'], 'exactly one pilotEligible rung');
  assert.match(data.identity.headSha, /^[0-9a-f]{40}$/);
  assert.match(data.identity.treeSha, /^[0-9a-f]{40}$/);
  assert.match(data.identity.trackedInputsSha256, /^[0-9a-f]{64}$/);
  assert.equal(data.identity.trackedInputsClean, true);
});

test('CLI --csv: row count = targets+nonTargets+1, header has key columns', () => {
  const r = runCli('--csv');
  assert.equal(r.status, 0, `exit 0 (stderr: ${r.stderr})`);
  const lines = r.stdout.replace(/\r\n$/, '').split(/\r\n/);
  // --- internal consistency (holds regardless of data changes) ---
  const j = JSON.parse(runCli('--json').stdout);
  assert.equal(lines.length, j.counts.totalEntries + 1,
    'CSV rows = targets + nonTargets + header');
  const header = lines[0];
  for (const col of ['path', 'name', 'kind', 'harness_false', 'mergeable', 'group']) {
    assert.ok(header.includes(col), `CSV header missing column ${col}`);
  }
});

test('CLI --summary: legacy aggregate analysis and commit-independent identity remain', () => {
  const r = runCli('--summary');
  assert.equal(r.status, 0, `exit 0 (stderr: ${r.stderr})`);
  assert.match(r.stdout, /^Sources: tracked inputs clean\.$/m);
  assert.ok(!/\b[0-9a-f]{40}\b/i.test(r.stdout), 'report contains no commit/tree SHA');
  assert.ok(!/\b[0-9a-f]{64}\b/i.test(r.stdout), 'report contains no SHA-256 hash');
  assert.ok(r.stdout.includes('derived inventory, not a measurement report'));
  assert.ok(r.stdout.includes('commit-free identity line avoids conflicts'));
  assert.ok(r.stdout.includes('| metric |'), 'hypotheses table header present');
  assert.ok(r.stdout.includes('## Flag-set intersections'), 'aggregate intersections retained');
  assert.ok(r.stdout.includes('## Grep reconciliation'), 'aggregate reconciliation retained');
  assert.ok(r.stdout.includes('## Relaxation ladder'), 'aggregate ladder retained');
});

test('CLI --report: deterministic inventory schema and committed artifact format', () => {
  const r = runCli('--report');
  assert.equal(r.status, 0, `exit 0 (stderr: ${r.stderr})`);
  assert.match(r.stdout, /^# Integration-test classification inventory/m);
  assert.ok(r.stdout.includes('| path | kind | name | test_enabled |'));
  assert.ok(r.stdout.includes('| external_pin_count | external_pin_surfaces | mergeable |'));
  assert.ok(r.stdout.includes('aggregate analysis is available with `--summary`'));
  assert.ok(!/\b[0-9a-f]{40}\b/i.test(r.stdout), 'inventory has no commit/tree SHA');
  assert.ok(!/\b[0-9a-f]{64}\b/i.test(r.stdout), 'inventory has no SHA-256 hash');
});

test('renderReport: per-entry inventory is sorted and includes per-target pin counts', () => {
  const rows = ['tests/z.rs', 'tests/a.rs'].map((path) => {
    const name = path.split('/').pop().slice(0, -3);
    return { target: cleanTarget(name, { path }), facts: cleanFacts(),
      externalPins: { count: name === 'a' ? 2 : 0, hits: [] }, mergeable: true, reasons: [] };
  });
  const out = renderReport({ rows, nonTargets: [{ path: 'tests/fixtures', kind: 'directory-fixture' }] });
  assert.match(out, /^# Integration-test classification inventory/m);
  assert.ok(out.indexOf('tests/a.rs') < out.indexOf('tests/fixtures') &&
    out.indexOf('tests/fixtures') < out.indexOf('tests/z.rs'), 'inventory paths sort globally');
  assert.match(out, /tests\/a\.rs \| target \| a \| yes \| no \| no \|[^\n]*\| 2 \|/);
  assert.ok(!out.includes('Plan hypotheses'), 'inventory is not aggregate summary text');
});

test('generated inventory merges cleanly for independent sorted additions; summary conflicts', () => {
  const fixture = createInventoryTrees(repoRoot);
  try {
    const generated = Object.fromEntries(Object.entries(fixture.trees).map(([name, tree]) =>
      [name, generateTree(tree)]));
    for (const artifact of ['report', 'csv']) {
      const versions = Object.fromEntries(['base', 'left', 'right'].map((name) =>
        [name, generated[name][artifact].stdout]));
      const paths = mergeInputs(fixture.scratch, `new-${artifact}`, versions);
      const merged = mergeFile(paths.left, paths.base, paths.right);
    assert.equal(merged.status, 0, `${artifact} should merge: ${merged.stdout}`);
      assert.equal(merged.stdout, generated.union[artifact].stdout,
        `${artifact} merge must byte-match fresh union generation`);
      process.stdout.write(`merge evidence ${artifact}: exit ${merged.status}; bytes ${Buffer.byteLength(merged.stdout)}; equals union\n`);
    }
    const summaryPaths = mergeInputs(fixture.scratch, 'old-summary-counterfactual',
      Object.fromEntries(['base', 'left', 'right'].map((name) =>
        [name, generated[name].summary.stdout])));
    const summaryMerge = mergeFile(summaryPaths.left, summaryPaths.base, summaryPaths.right);
    assert.notEqual(summaryMerge.status, 0, `aggregate summary must conflict: ${summaryMerge.stdout.slice(0, 400)}`);
    assert.ok(summaryMerge.status > 1, 'git merge-file reports multiple conflict hunks');
    assert.match(summaryMerge.stdout, /^(<<<<<<<|=======|>>>>>>>)/m,
      'old aggregate conflict must include merge markers');
    assert.ok(generated.union.summary.stdout.includes('Plan hypotheses'));
    process.stdout.write(`counterfactual summary: git merge-file exit ${summaryMerge.status}; conflict markers present\n`);

    assert.equal(csvValue(generated.base.csv.stdout, 'tests/alpha_middle.rs', 'external_pin_count'), '1');
    assert.equal(csvValue(generated.union.csv.stdout, 'tests/alpha_middle.rs', 'external_pin_count'), '1',
      'adding unrelated test targets must not change alpha_middle per-target pin count');
  } finally { fixture.cleanup(); }
});

test('CLI --check passes current baseline and rejects stale Markdown and CSV independently', () => {
  const fixture = createInventoryTrees(repoRoot);
  try {
    const tree = fixture.trees.base;
    const baseline = generateTree(tree);
    const check = () => runClassifier(tree, '--check');
    const clean = check();
    assert.equal(clean.status, 0, `baseline check: ${clean.stderr}`);
    assert.match(clean.stdout, /^--check ok: committed Markdown and CSV match fresh generation\n$/);

    writeFileSync(join(tree, 'tests', 'new_late.rs'), '#[test]\nfn added_test() {}\n');
    const bothStale = check();
    assert.equal(bothStale.status, 1, 'new test without regeneration must fail check');
    assert.match(bothStale.stderr, /stale: .*TEST_TARGET_CLASSIFICATION_20261115\.md/);
    assert.match(bothStale.stderr, /stale: .*test_target_classification_20261115\.csv/);

    const fresh = { report: runClassifier(tree, '--report').stdout, csv: runClassifier(tree, '--csv').stdout };
    writeFileSync(join(tree, REPORT_PATH), fresh.report);
    const staleCsvOnly = check();
    assert.equal(staleCsvOnly.status, 1);
    assert.doesNotMatch(staleCsvOnly.stderr, /TEST_TARGET_CLASSIFICATION_20261115\.md/);
    assert.match(staleCsvOnly.stderr, /stale: .*test_target_classification_20261115\.csv/);

    writeFileSync(join(tree, REPORT_PATH), baseline.report.stdout);
    writeFileSync(join(tree, CSV_PATH), fresh.csv);
    const staleMdOnly = check();
    assert.equal(staleMdOnly.status, 1);
    assert.match(staleMdOnly.stderr, /stale: .*TEST_TARGET_CLASSIFICATION_20261115\.md/);
    assert.doesNotMatch(staleMdOnly.stderr, /test_target_classification_20261115\.csv/);
  } finally { fixture.cleanup(); }
});

test('CLI --check accepts LF-normalized committed CSV but rejects a changed cell', () => {
  const fixture = createInventoryTrees(repoRoot);
  try {
    const tree = fixture.trees.base;
    const baseline = generateTree(tree);
    writeFileSync(join(tree, CSV_PATH), baseline.csv.stdout.replaceAll('\r\n', '\n'));
    writeFileSync(join(tree, REPORT_PATH), baseline.report.stdout);
    const lfOk = runClassifier(tree, '--check');
    assert.equal(lfOk.status, 0, `LF-normalized artifacts must pass check: ${lfOk.stderr}`);
    const corrupted = baseline.csv.stdout.replaceAll('\r\n', '\n')
      .replace('tests/alpha_middle.rs,alpha_middle,target,yes', 'tests/alpha_middle.rs,alpha_middle,target,no');
    assert.notEqual(corrupted, baseline.csv.stdout.replaceAll('\r\n', '\n'), 'sanity: corruption must change the csv');
    writeFileSync(join(tree, CSV_PATH), corrupted);
    const changed = runClassifier(tree, '--check');
    assert.equal(changed.status, 1, 'changed cell must fail check');
    assert.match(changed.stderr, /stale: .*test_target_classification_20261115\.csv/);
  } finally { fixture.cleanup(); }
});
test('CLI --identity: prints commit/tree provenance and input hash on separate lines', () => {
  const r = runCli('--identity');
  assert.equal(r.status, 0, `exit 0 (stderr: ${r.stderr})`);
  assert.match(r.stdout, /^commit [0-9a-f]{40}\ntree [0-9a-f]{40}\ntracked inputs sha256 [0-9a-f]{64}\ntracked inputs clean: yes\n$/);
});

test('CLI --check: committed Markdown and CSV exactly match fresh generation', () => {
  const r = runCli('--check');
  assert.equal(r.status, 0, `exit 0 (stderr: ${r.stderr})`);
  assert.match(r.stdout, /^--check ok: committed Markdown and CSV match fresh generation\n$/);
});

// --------------------------------------------------------------- 8. determinism

test('discovery+classification pipeline is deterministic on one synthetic tree', () => {
  const fixture = {
    'Cargo.toml': ['[package]', 'name = "synth"', '',
      '[[test]]', 'name = "gate"', 'required-features = ["alloc-core"]'].join('\n'),
    'tests/gate.rs': '#![cfg(feature = "alloc-core")]\nfn main() {}\n',
    'tests/plain.rs': 'fn main() {}\n',
    'tests/alloc_real.rs': '#[global_allocator]\nstatic A: A = A;\n',
    'tests/sub/main.rs': 'fn main() {}\n',
    'tests/util.mjs': 'export {};\n',
  };
  const dir = makeTree(fixture);
  const files = Object.keys(fixture).filter((path) => path.startsWith('tests/'));
  const run = () => {
    const { targets, nonTargets } = discoverTargets(files, manifestOf(fixture['Cargo.toml']));
    const rows = targets.map((t) => ({
      target: t,
      facts: classifySource(readFileSync(join(dir, t.path), 'utf8'), []),
      externalPins: { count: 0, hits: [] },
    }));
    const groups = buildGroups(rows.filter((r) =>
      mergeability(r.target, r.facts, r.externalPins).mergeable));
    const pins = scanAllPins([{ file: 'README.md', kind: 'doc', text: 'nothing here' }],
      targets.map((t) => t.name));
    return JSON.stringify({ targets, nonTargets, facts: rows.map((r) => r.facts), groups: [...groups], pins });
  };
  assert.equal(run(), run(), 'two pipeline runs over the same tree are deep-equal');
  rmSync(dir, { recursive: true, force: true });
});

test('groups and pins sort order is stable', () => {
  const rows = ['z_a', 'a_b', 'a_a', 'm_c'].map((n) => ({
    target: cleanTarget(n), facts: cleanFacts(),
  }));
  const g1 = [...buildGroups(rows)];
  const g2 = [...buildGroups(rows)];
  assert.deepEqual(g1, g2);
  const surfaces = [
    { file: 'b.md', kind: 'doc', text: 'z_a' },
    { file: 'a.yml', kind: 'ci_workflow', text: 'a_b a_a m_c' },
  ];
  const p1 = scanPins(surfaces, ['z_a', 'a_b', 'a_a', 'm_c']);
  const p2 = scanPins(surfaces, ['z_a', 'a_b', 'a_a', 'm_c']);
  assert.deepEqual(JSON.stringify([...p1]), JSON.stringify([...p2]));
  const fixture = { 'README.md': 'x' };
  const dir = makeTree(fixture);
  const files = Object.keys(fixture);
  const s1 = collectPinSurfaces(dir, files);
  const s2 = collectPinSurfaces(dir, files);
  assert.deepEqual(s1.map((x) => `${x.file}:${x.kind}`), s2.map((x) => `${x.file}:${x.kind}`));
  rmSync(dir, { recursive: true, force: true });
});
