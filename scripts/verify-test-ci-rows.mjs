#!/usr/bin/env node
// Every root `#[test]` must be compiled and run by at least one CI command:
// a cfg that no row satisfies leaves the test green forever. Static, no cargo.
//
// usage: node scripts/verify-test-ci-rows.mjs [--self-test | --explain <target>]
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { effectiveWorkflow } from './ci/effective-workflow.mjs';
import { cargoArgv, shardableRows } from './check-matrix.mjs';
import { parseToml } from './classify-tests/toml.mjs';
import { extractInventory, stripLiterals } from './test-inventory.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');

// Tests that no CI row runs, each with its reason. `target` or `target::test`.
const EXCEPTIONS = new Map([
  ['free_route_bank_first', 'the feature is a closed experiment; both go together (task #616)'],
  ['huge_page_policy_runtime::runtime_policy_advises_fresh_large_on_android', 'no Android runner'],
  ['r6_sidecar_bitmap::tests::r18_candidate_skips_empty_exchange_and_drains_exact_record', 'needs the measuring cfg of scripts/r18-perf-gates.mjs'],
  ['r8_global_box_provenance::installed_box_drop_retires_before_terminal_producer_resumes', 'the harness-free miri_global_box_acceptance runs the same body'],
  ['r19_prf01_sidecar_oracle', 'needs the measuring cfg of scripts/r19_prf01_sidecar_summary_run.mjs'],
]);

// ---------------------------------------------------------------- cfg

/** `all(a, not(b), k="v")` -> predicate over `env`. */
export function evalCfg(text, env) {
  let i = 0;
  const ws = () => { while (/\s/.test(text[i] ?? '')) i++; };
  function list() {
    const out = [];
    i++;
    for (;;) {
      ws();
      if (text[i] === ')') { i++; return out; }
      out.push(expr());
      ws();
      if (text[i] === ',') i++;
    }
  }
  function expr() {
    ws();
    const id = /^[A-Za-z_]\w*/.exec(text.slice(i))?.[0];
    if (!id) throw Error(`cfg syntax at ${i}: ${text}`);
    i += id.length;
    ws();
    if (text[i] === '(') {
      const args = list();
      if (id === 'all') return args.every(Boolean);
      if (id === 'any') return args.some(Boolean);
      if (id === 'not') return !args[0];
      throw Error(`unknown cfg operator ${id}`);
    }
    if (text[i] === '=') {
      i++; ws();
      const value = /^"([^"]*)"/.exec(text.slice(i));
      if (!value) throw Error(`cfg value at ${i}: ${text}`);
      i += value[0].length;
      return id === 'feature' ? env.features.has(value[1]) : Boolean(env.keys.has(`${id}=${value[1]}`));
    }
    if (id === 'true' || id === 'false') return id === 'true';
    return env.keys.has(id);
  }
  const result = expr();
  ws();
  if (i !== text.length) throw Error(`trailing cfg text: ${text.slice(i)}`);
  return result;
}

/** One normalized attribute (`cfg(...)` or `cfg_attr(pred,...)`): does it keep the test? */
export function attrKeeps(attr, env) {
  if (attr.startsWith('cfg(')) return evalCfg(attr.slice(4, -1).replace(/,$/, ''), env);
  const body = attr.slice('cfg_attr('.length, -1);
  let depth = 0, cut = -1;
  for (let k = 0; k < body.length && cut < 0; k++) {
    if (body[k] === '(') depth++;
    else if (body[k] === ')') depth--;
    else if (body[k] === ',' && depth === 0) cut = k;
  }
  const rest = body.slice(cut + 1);
  if (/^ignore\b/.test(rest)) return !evalCfg(body.slice(0, cut), env);
  if (rest.startsWith('cfg(')) return !evalCfg(body.slice(0, cut), env) || attrKeeps(rest.replace(/,$/, ''), env);
  return true;
}

function osKeys(os, arch = 'x86_64') {
  const family = os === 'windows' ? 'windows' : 'unix';
  return [
    family, `target_family=${family}`, `target_os=${os}`, `target_arch=${arch}`,
    `target_pointer_width=${arch === 'i686' ? '32' : '64'}`, 'target_endian=little',
    `target_env=${os === 'windows' ? 'msvc' : os === 'linux' ? 'gnu' : ''}`,
    'panic=unwind', 'test', 'target_thread_local',
    ...['8', '16', '32', '64', 'ptr'].map((w) => `target_has_atomic=${w}`),
  ];
}

// ---------------------------------------------------------- CI commands

/** `run:` blocks of the expanded workflow with their job, OS set and env text. */
export function runBlocks(text) {
  const blocks = [];
  const lines = text.split('\n');
  let job = '', jobStart = 0, os = [];
  let inJobs = false;
  for (let n = 0; n < lines.length; n++) {
    const line = lines[n];
    if (line === 'jobs:') { inJobs = true; continue; }
    const head = inJobs && /^  ([\w-]+):\s*$/.exec(line);
    if (head) { job = head[1]; jobStart = n; os = []; }
    const runsOn = /^    runs-on:\s*(.*)$/.exec(line);
    if (runsOn) {
      os = runsOn[1].includes('${{') ? ['linux', 'windows', 'macos']
        : runsOn[1].includes('windows') ? ['windows']
          : runsOn[1].includes('macos') ? ['macos'] : ['linux'];
    }
    const run = /^(\s*)(- )?run:\s*(.*)$/.exec(line);
    if (!run) continue;
    const indent = run[1].length + (run[2] ? 2 : 0);
    let body = run[3];
    if (/^[|>][+-]?\s*$/.test(body)) {
      const folded = body[0] === '>';
      const part = [];
      let k = n + 1;
      for (; k < lines.length && (lines[k].trim() === '' || lines[k].search(/\S/) > indent); k++) part.push(lines[k].trim());
      body = part.join(folded ? ' ' : '\n');
    }
    // The step's own lines (env may precede or follow `run`).
    let a = n, b = n + 1;
    while (a > jobStart && !/^\s*- /.test(lines[a])) a--;
    while (b < lines.length && !/^      - |^  [\w-]+:\s*$/.test(lines[b])) b++;
    let end = jobStart + 1;
    while (end < lines.length && !/^  [\w-]+:\s*$/.test(lines[end])) end++;
    blocks.push({ job, os, body, step: lines.slice(a, b).join('\n'), jobText: lines.slice(jobStart, end).join('\n') });
  }
  return blocks;
}

function matrixValues(jobText, key) {
  const out = [];
  for (const m of jobText.matchAll(new RegExp(`^\\s*(?:- )?(?:\\{[^\\n]*\\b)?${key}:\\s*(.*)$`, 'gm'))) {
    const v = m[1].trim();
    if (v.startsWith('[')) out.push(...v.slice(1, v.lastIndexOf(']')).split(',').map((x) => x.trim().replace(/^['"]|['"]$/g, '')));
    else if (v && !v.includes('${{')) out.push(v.replace(/^(['"])(.*?)\1.*$/, '$2'));
  }
  const listed = new RegExp(`^(\\s*)${key}:\\s*\\n((?:\\1\\s+- .*\\n?)+)`, 'm').exec(jobText);
  if (listed) out.push(...[...listed[2].matchAll(/- (.*)/g)].map((m) => m[1].trim().replace(/^['"]|['"]$/g, '')));
  return [...new Set(out)];
}

/** Expands `${{ matrix.x }}` and `for x in ...; do` into concrete lines. */
function variants(command, block) {
  let out = [command];
  for (const [whole, key] of command.matchAll(/\$\{\{\s*matrix\.([\w-]+)\s*\}\}/g)) {
    const values = matrixValues(block.jobText, key);
    if (values.length) out = out.flatMap((c) => values.map((v) => c.replaceAll(whole, v)));
  }
  for (const [, name, list] of block.body.matchAll(/\bfor (\w+) in ([^;\n]+)(?:;|\n)\s*do\b/g)) {
    const values = [...list.matchAll(/"([^"]*)"|'([^']*)'|(\S+)/g)].map((m) => m[1] ?? m[2] ?? m[3]);
    const use = new RegExp(`\\$\\{?${name}\\b\\}?`, 'g');
    out = out.flatMap((c) => (c.search(use) >= 0 ? values.map((v) => c.replace(use, v)) : [c]));
  }
  return out;
}

/** Shell words; double and single quotes only. */
export function words(command) {
  return [...command.matchAll(/(?:"[^"]*"|'[^']*'|[^\s"'])+/g)].map((m) => m[0].replace(/"([^"]*)"|'([^']*)'/g, '$1$2'));
}

/** Parses the words after `test` into what the command selects. */
export function parseTestArgs(argv) {
  const row = { features: [], all: false, noDefault: false, release: false, pkg: [], workspace: false, tests: [], other: false, target: '', filters: [], skips: [], exact: false, ignored: false };
  let harness = false;
  const valued = new Set(['--target-dir', '--manifest-path', '-j', '--jobs', '--color', '--exclude', '--message-format', '--config', '--test-threads', '--partition', '-E']);
  for (let i = 0; i < argv.length; i++) {
    let [arg, inline] = argv[i].startsWith('--') && argv[i].includes('=') ? argv[i].split(/=(.*)/s) : [argv[i]];
    const value = () => inline ?? argv[++i] ?? '';
    if (arg === '--') harness = true;
    else if (harness && arg === '--exact') row.exact = true;
    else if (harness && arg === '--skip') row.skips.push(value());
    else if (harness && (arg === '--ignored' || arg === '--include-ignored')) row.ignored = true;
    else if (arg === '--features' || arg === '-F') row.features.push(...value().split(/[\s,]+/).filter(Boolean));
    else if (arg === '--all-features') row.all = true;
    else if (arg === '--no-default-features') row.noDefault = true;
    else if (arg === '--release' || arg === '-r') row.release = true;
    else if (arg === '--profile') row.release = !['dev', 'test'].includes(value()); // the others inherit `release`
    else if (arg === '-p' || arg === '--package') row.pkg.push(value());
    else if (arg === '--workspace' || arg === '--all') row.workspace = true;
    else if (arg === '--test') row.tests.push(value());
    else if (arg === '--tests' || arg === '--all-targets') row.allTests = true;
    else if (arg === '--target') row.target = value();
    else if (['--lib', '--doc', '--bins', '--examples', '--benches'].includes(arg)) row.other = true;
    else if (['--bin', '--example', '--bench'].includes(arg)) { value(); row.other = true; }
    else if (valued.has(arg)) value();
    else if (arg.startsWith('-') || /^\$/.test(arg) || arg === '') continue;
    else row.filters.push(arg);
  }
  return row;
}

export function ciRows(workflowText, matrixRows, extraJobs = []) {
  const rows = [];
  const add = (origin, os, miri, argv, rustflags) => rows.push({ origin, os, miri, rustflags, ...parseTestArgs(argv) });
  for (const block of [...runBlocks(workflowText), ...extraJobs]) {
    const body = block.body.replace(/\\\n\s*/g, ' ');
    const flags = [...`${block.jobText.split(/^    steps:/m)[0]}\n${block.step}\n${body}`.matchAll(/RUSTFLAGS[:=]\s*(?:"([^"]*)"|'([^']*)'|([^\n]*))/g)];
    for (const line of body.split('\n')) {
      if (/^\s*#/.test(line)) continue;
      for (const m of line.matchAll(/\b(?:cargo|cross)(?:\s+\+\S+)?\s+(miri\s+)?(?:test|nextest run)\b((?:"[^"]*"|'[^']*'|[^"'&|;])*)/g)) {
        const own = /RUSTFLAGS=(?:"([^"]*)"|'([^']*)'|(\S*))\s+[^;&|]*$/.exec(line.slice(0, m.index));
        const rustflags = own ? own[1] ?? own[2] ?? own[3] : flags.map((f) => f[1] ?? f[2] ?? f[3]).join(' ');
        for (const command of variants(m[2].replace(/\s\d?>\S*/g, ' ').replace(/\s\d$/, ''), block)) {
          for (const os of block.os) add(`${block.job}: ${command.trim()}`, os, Boolean(m[1]), words(command), rustflags);
        }
      }
    }
  }
  for (const row of matrixRows) {
    const argv = cargoArgv(row);
    if (argv[0] === 'test') add(`check-matrix ${row.id}`, 'linux', false, argv.slice(1), row.env?.RUSTFLAGS ?? '');
  }
  return rows;
}

// ------------------------------------------------------------- features

/** Feature closure of the root crate. */
export function closure(table, start) {
  const seen = new Set();
  const stack = [...start];
  while (stack.length) {
    const f = stack.pop().replace(/^sefer-alloc\//, '');
    if (f.includes('/') || f.startsWith('dep:') || seen.has(f)) continue;
    seen.add(f);
    stack.push(...(table[f] ?? []));
  }
  return seen;
}

function rowEnv(row, table) {
  const arch = row.target.startsWith('aarch64') ? 'aarch64' : row.target.startsWith('i686') ? 'i686' : row.target.split('-')[0] || 'x86_64';
  const os = row.target.includes('windows') ? 'windows' : row.target.includes('apple') ? 'macos'
    : row.target.includes('android') ? 'android' : row.target ? 'linux' : row.os;
  const keys = new Set(osKeys(os, arch));
  if (row.miri) keys.add('miri');
  if (!row.release && !/debug-assertions=(off|no|n|false)/.test(row.rustflags)) keys.add('debug_assertions');
  for (const [, name, value] of row.rustflags.matchAll(/--cfg[= ]\\?["']?([A-Za-z_]\w*)(?:=\\?"?([\w-]+))?/g)) keys.add(value ? `${name}=${value}` : name);
  const start = row.all ? Object.keys(table) : row.features;
  return { features: closure(table, row.noDefault ? start : [...start, 'default']), keys };
}

// ---------------------------------------------------------------- tests

/** Tests of one target: its file and the files of its `mod x;` items. */
export function targetTests(read, file, dir, prefix = [], outer = []) {
  const source = read(file);
  const found = extractInventory(source);
  const cfg = [...outer, ...found.fileCfgs];
  const out = found.tests.map((t) => ({ path: [...prefix, t.path].join('::'), cfg: [...cfg, ...t.cfg] }));
  const code = stripLiterals(source);
  for (const m of code.matchAll(/((?:#\[[^\n]*\]\s*)*)(?:pub(?:\([^)]*\))?\s+)?\bmod\s+(\w+)\s*;/g)) {
    const attrs = [...m[1].matchAll(/#\[(.*)\]/g)].map((a) => a[1].trim());
    const path = attrs.map((a) => /^path\s*=\s*"([^"]+)"/.exec(a)?.[1]).find(Boolean);
    const base = dirname(file);
    const child = path ? join(base, path)
      : [join(dir, `${m[2]}.rs`), join(dir, m[2], 'mod.rs')].find((p) => read(p, true) !== null);
    if (!child || read(child, true) === null) continue;
    const own = attrs.filter((a) => a.startsWith('cfg(')).map((a) => a.replace(/\s+/g, ''));
    out.push(...targetTests(read, child, path || child.endsWith('mod.rs') ? dirname(child) : join(dir, m[2]), [...prefix, m[2]], [...cfg, ...own]));
  }
  return out;
}

function selects(row, target, test) {
  if (row.pkg.length ? !row.pkg.includes('sefer-alloc') : false) return false;
  if (row.tests.length ? !row.tests.some((t) => t === target) : row.other && !row.allTests) return false;
  const hit = (f) => (row.exact ? test === f : test.includes(f));
  if (row.filters.length && !row.filters.some(hit)) return false;
  return !row.skips.some(hit);
}

/** Targets with their tests that no row runs. */
export function unreachable(targets, rows, table) {
  const envs = rows.map((row) => ({ row, env: rowEnv(row, table) }));
  const missing = [];
  for (const { name, tests, required } of targets) {
    const usable = envs.filter(({ env }) => (required ?? []).every((f) => env.features.has(f)));
    for (const test of tests) {
      const by = usable.find(({ row, env }) => selects(row, name, test.path) && test.cfg.every((a) => attrKeeps(a, env)));
      if (!by) missing.push({ target: name, test: test.path, cfg: test.cfg });
    }
  }
  return missing;
}

function load() {
  const manifest = parseToml(readFileSync(join(root, 'Cargo.toml'), 'utf8'));
  const table = manifest.sections.find((s) => s.path.join('.') === 'features').values;
  const read = (path, optional) => {
    if (!existsSync(path)) { if (optional) return null; throw Error(`missing ${path}`); }
    return readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
  };
  const declared = new Map(manifest.sections.filter((s) => s.kind === 'array' && s.path[0] === 'test').map((s) => [s.values.name, s.values]));
  const dir = join(root, 'tests');
  const targets = readdirSync(dir).filter((f) => f.endsWith('.rs')).map((f) => {
    const name = f.slice(0, -3);
    return { name, tests: targetTests(read, join(dir, f), dir), required: declared.get(name)?.['required-features'] };
  });
  const workflow = effectiveWorkflow(root).text;
  return { targets, rows: ciRows(workflow, shardableRows()), table };
}

function selfTest() {
  const table = { default: ['std'], std: [], a: ['b'], b: [], c: [] };
  const env = { features: closure(table, ['a']), keys: new Set(['windows', 'miri']) };
  assert.equal(evalCfg('all(feature="b",not(feature="c"),any(unix,windows))', env), true);
  assert.equal(attrKeeps('cfg_attr(miri,ignore)', env), false);
  assert.equal(attrKeeps('cfg_attr(miri,allow(dead_code))', env), true);
  assert.throws(() => evalCfg('all(feature="b"', env));
  const flow = [
    'jobs:', '  one:', '    runs-on: ubuntu-latest', '    env:', '      RUSTFLAGS: "--cfg loom"', '    steps:',
    '      - run: |', '          for f in "a" "c"; do', '            cargo test --locked --features "$f" --test t 2>&1 | tee x', '          done',
    '      - run: >-', '          cargo test --release', '          --features "a c"', '          --test u -- --exact only', '',
  ].join('\n');
  const rows = ciRows(flow, []);
  assert.deepEqual(rows.map((r) => [r.features.join(' '), r.tests.join(), r.release, r.filters.join()]), [['a', 't', false, ''], ['c', 't', false, ''], ['a c', 'u', true, 'only']]);
  assert.equal(rowEnv(rows[2], table).keys.has('loom'), true, 'job-level RUSTFLAGS');
  const T = (name, path, ...cfg) => ({ name, tests: [{ path, cfg }] });
  const miss = (...t) => unreachable(t, rows, table).map((m) => m.target + '::' + m.test);
  assert.deepEqual(miss(T('t', 'x', 'cfg(feature="b")')), []);
  assert.deepEqual(miss(T('t', 'x', 'cfg(all(feature="b",feature="c"))')), ['t::x'], 'no row combines them');
  assert.deepEqual(miss(T('t', 'x', 'cfg(windows)')), ['t::x'], 'wrong OS');
  assert.deepEqual(miss(T('t', 'x', 'cfg(not(debug_assertions))')), ['t::x'], 'debug only');
  assert.deepEqual(miss(T('u', 'only', 'cfg(not(debug_assertions))'), T('u', 'other')), ['u::other'], 'filtered out');
  assert.deepEqual(miss(T('v', 'x')), ['v::x'], 'no row names the target');
  console.log('[verify-test-ci-rows] self-test OK');
}

function main(argv) {
  if (argv[0] === '--self-test') return selfTest();
  const { targets, rows, table } = load();
  if (argv[0] === '--rows') { for (const r of rows) console.log(`${r.os}${r.miri ? ' miri' : ''} ${r.origin}`); return undefined; }
  const count = targets.reduce((n, t) => n + t.tests.length, 0);
  assert(targets.length > 500 && count > 1500 && rows.length > 200, `suspiciously small input: ${targets.length} targets, ${count} tests, ${rows.length} rows`);
  const used = new Set();
  const red = unreachable(targets, rows, table).filter(({ target, test }) => {
    const key = [target, `${target}::${test}`].find((k) => EXCEPTIONS.has(k));
    if (key) used.add(key);
    return !key;
  });
  for (const m of red) console.error(`NO CI ROW  ${m.target}::${m.test}  ${m.cfg.join(' ')}`);
  const stale = [...EXCEPTIONS.keys()].filter((k) => !used.has(k));
  for (const k of stale) console.error(`STALE EXCEPTION  ${k}: a CI row runs it now, or it is gone`);
  if (red.length || stale.length) {
    console.error(`[verify-test-ci-rows] ${red.length} test(s) that no CI row runs, ${stale.length} stale exception(s): add a row, or an exception with its reason`);
    process.exitCode = 1;
  } else console.log(`[verify-test-ci-rows] ${count} tests of ${targets.length} targets: each has a CI row (${rows.length} commands, ${EXCEPTIONS.size} exceptions)`);
  return undefined;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main(process.argv.slice(2));
