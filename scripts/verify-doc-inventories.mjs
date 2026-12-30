// Cargo-free checks for text inventories that are also useful on docs-only CI.
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const defaultRoot = resolve(fileURLToPath(new URL('..', import.meta.url)));
const rootPath = (root, ...parts) => join(root, ...parts);
const read = (root, ...parts) => readFileSync(rootPath(root, ...parts), 'utf8');
const isFile = path => statSync(path).isFile();

function entries(root, rel) {
  return readdirSync(rootPath(root, rel), { withFileTypes: true });
}

function countRootRs(root, rel) {
  const dir = rootPath(root, rel);
  return readdirSync(dir).filter(name => name.endsWith('.rs') && isFile(join(dir, name))).length;
}

function markdownSection(text, heading) {
  const start = text.indexOf(heading);
  assert.notEqual(start, -1, `markdown heading: ${heading}`);
  const body = text.slice(start);
  const end = body.indexOf('\n## ');
  return end === -1 ? body : body.slice(0, end);
}

function inventoryFiles(dir, out = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) inventoryFiles(path, out);
    else if (entry.isFile()) out.push(path);
  }
  return out;
}

function flattenWhitespace(text) {
  return text.split(/[\t\n\v\f\r ]+/).filter(Boolean).join(' ');
}

function parseProductionFeatureList(cargo) {
  const line = cargo.split(/\r?\n/).find(item => item.trimStart().startsWith('production = ['));
  assert.ok(line, 'Cargo.toml must define `production = ["...", ...]`');
  const start = line.indexOf('[') + 1;
  const end = line.lastIndexOf(']');
  return line.slice(start, end).split(',').map(part => part.trim().replace(/^"|"$/g, '')).filter(Boolean);
}

function exactProductionBundle(rest, canonical) {
  if (!rest.startsWith(canonical)) return false;
  const tail = rest.slice(canonical.length);
  return !(/[A-Za-z0-9_\-/]/.test(tail[0] ?? '') || tail.trimStart().startsWith('+'));
}

/** Pin the root-only tests/*.rs count in docs/ARCHITECTURE.md. */
export function architectureTestFileCountMatchesReality(root = defaultRoot) {
  const count = countRootRs(root, 'tests');
  assert.ok(count > 0, 'no test files found');
  const text = read(root, 'docs', 'ARCHITECTURE.md');
  const needle = `(${count} files`;
  assert.ok(text.includes(needle), `docs/ARCHITECTURE.md test-file count is stale: there are ${count} root \`tests/*.rs\` files (not recursive helpers), but the doc does not contain the token \`${needle}\`. Update the \`tests/*.rs (<N> files)\` line to ${count}.`);
}

/** Pin root test/example/bench and Loom inventories in README and ARCHITECTURE. */
export function verificationInventoryMatchesDocs(root = defaultRoot) {
  const testsCount = countRootRs(root, 'tests');
  const examplesCount = countRootRs(root, 'examples');
  const benchesCount = countRootRs(root, 'benches');
  const rootLoom = entries(root, 'tests')
    .filter(entry => entry.isFile() && entry.name.endsWith('.rs') && entry.name.startsWith('loom_'))
    .map(entry => entry.name).sort();
  const readme = read(root, 'README.md');
  const architecture = read(root, 'docs', 'ARCHITECTURE.md');
  const readmeVerification = markdownSection(readme, '## Verification evidence');
  const architectureVerification = markdownSection(architecture, '## 8. Verification stack');

  for (const token of [
    `**${testsCount} integration test files**`,
    `**${examplesCount} example binaries**`,
    `**${benchesCount} benches**`,
    `**${rootLoom.length} root Loom models**`,
    `\`tests/*.rs\` (${testsCount} files)`,
    `\`examples/*.rs\` (${examplesCount} files)`,
    `\`benches/*.rs\` (${benchesCount} files)`,
  ]) {
    assert.ok(readmeVerification.includes(token), `README verification inventory is missing canonical token \`${token}\``);
  }
  for (const file of rootLoom) {
    const path = `tests/${file}`;
    assert.ok(readmeVerification.includes(path), `README Loom inventory is missing \`${path}\``);
    assert.ok(architectureVerification.includes(path), `ARCHITECTURE Loom inventory is missing \`${path}\``);
  }
  for (const suite of [
    'crates/primitives/once-ptr-cell/tests/loom_once_ptr_cell.rs',
    'crates/primitives/tagged-index-stack/tests/loom_aba.rs',
  ]) {
    assert.ok(readmeVerification.includes(suite), `README Loom inventory is missing member suite \`${suite}\``);
    assert.ok(architectureVerification.includes(suite), `ARCHITECTURE Loom inventory is missing member suite \`${suite}\``);
  }
  for (const text of [readmeVerification, architectureVerification]) {
    assert.ok(text.includes('narrow_domain_unchecked_storage'), 'verification docs must name the tagged-index-stack narrow-domain Miri target');
  }

  const containsStaleCount = (haystack, stale) => {
    let from = 0;
    while (true) {
      const index = haystack.indexOf(stale, from);
      if (index === -1) return false;
      if (!/[0-9]/.test(haystack[index - 1] ?? '')) return true;
      from = index + 1;
    }
  };
  for (const stale of ['111 integration test files', '5 example binaries', '9 benches', '11 loom models']) {
    assert.ok(!containsStaleCount(readmeVerification, stale), `README verification evidence retains stale inventory claim \`${stale}\``);
  }
}

function manifestDeniesUnsafe(text) {
  let rustLints = false;
  for (const raw of text.split('\n')) {
    const line = raw.split('#', 1)[0].trim();
    if (line.startsWith('[')) rustLints = line === '[lints.rust]';
    if (rustLints && /^unsafe_code\s*=\s*(["'])deny\1$/.test(line)) return true;
  }
  return false;
}

// Crates whose root lifts `unsafe_code` on purpose; any other crate-wide allow is an error.
const WHOLE_CRATE_SEAMS = new Set([
  'crates/bench/malloc-bench-rs/src/lib.rs',
  'crates/platform/aligned-vmem/src/lib.rs',
  'crates/platform/numa-shim/src/lib.rs',
  'crates/platform/proc-memstat/src/lib.rs',
  'crates/primitives/once-ptr-cell/src/lib.rs',
  'crates/verify/globalalloc-model/src/lib.rs',
]);

function checkModuleSeams(root, modules, wholeCrateSeams) {
  const checked = new Set();
  for (const path of modules.keys()) {
    const match = /^((?:crates\/.+?\/)?)src\/(.+\.rs)$/.exec(path);
    if (!match) continue;
    // A whole-crate seam exempts only the crate root itself, never its children.
    if (match[2] === 'lib.rs') {
      assert.ok(wholeCrateSeams.has(path), `${path}: crate-wide allow is not an approved whole-crate seam`);
      continue;
    }
    const crate = match[1];
    if (checked.has(crate)) continue;
    checked.add(crate);
    const lib = `${crate}src/lib.rs`;
    const manifest = `${crate}Cargo.toml`;
    // Column 0 only: an indented inner attribute belongs to an inline module.
    const denied = /^#!\[deny\(unsafe_code\)\]/m.test(read(root, lib)) ||
      (existsSync(rootPath(root, manifest)) && manifestDeniesUnsafe(read(root, manifest)));
    assert.ok(denied && !modules.has(lib),
      `${path}: module allow requires #![deny(unsafe_code)] in ${lib} or unsafe_code = "deny" in ${manifest} [lints.rust], without a crate-wide allow`);
  }
}

/** Compare README's file-by-file allow inventory to the canonical scan. */
export function readmeUnsafeInventoryMatchesReality(root = defaultRoot, wholeCrateSeams = WHOLE_CRATE_SEAMS) {
  const files = [...inventoryFiles(rootPath(root, 'src')), ...inventoryFiles(rootPath(root, 'crates'))];
  assert.ok(files.length > 0, 'no source files found under src/ or crates/');
  const tiers = [new Map(), new Map()];
  for (const file of files) {
    const path = relative(root, file).replaceAll(/\\/g, "/");
    for (const line of readFileSync(file, 'utf8').split('\n')) {
      const match = /^\s*#(!?)\[allow\(unsafe_code\)\]/.exec(line);
      if (!match) continue;
      const tier = tiers[match[1] ? 0 : 1];
      tier.set(path, (tier.get(path) ?? 0) + 1);
    }
  }
  checkModuleSeams(root, tiers[0], wholeCrateSeams);
  const inventory = read(root, 'README.md').replaceAll('\r\n', '\n').split('### Where `unsafe` lives (the complete list)')[1]?.split(/\n#{1,3} /)[0];
  assert.ok(inventory, 'README unsafe inventory section missing');
  const tables = [...inventory.matchAll(/^#### Tier ([12]) — [^\n]*\n+((?:\|[^\n]*(?:\n|$))+)/gm)];
  assert.deepEqual(tables.map(match => match[1]), ['1', '2'], 'README unsafe inventory tier tables missing, reordered, or duplicated');
  for (const [i, [, , table]] of tables.entries()) {
    const documented = new Map();
    for (const line of table.trimEnd().split('\n').slice(2)) {
      const match = /^\| \[`([^`]+)`\]\(([^)]+)\) \| (\d+) \|/.exec(line);
      assert.ok(match && match[1] === match[2], `README tier ${i + 1}: invalid path row: ${line}`);
      assert.ok(!documented.has(match[1]), `README tier ${i + 1}: duplicate path: ${match[1]}`);
      documented.set(match[1], Number(match[3]));
    }
    assert.deepEqual(documented, tiers[i], `README tier ${i + 1} paths or per-file counts drifted`);
  }
}

const unsafeInventoryHeading = 'Where `unsafe` lives (the complete list)';
const unsafeInventoryAnchor = '#where-unsafe-lives-the-complete-list';
const unsafeInventoryPointer = `README.md § "${unsafeInventoryHeading}" (anchor \`${unsafeInventoryAnchor}\`)`;
const canonicalSeamGrep = "grep -rnE '^\\s*#!?\\[allow\\(unsafe_code\\)\\]' src/ crates/";

/** Pin lib.rs's `// ── Unsafe inventory` comment section to README's authoritative section and the canonical grep. */
export function libRsUnsafeInventoryHeaderMatchesReadme(root = defaultRoot) {
  const headingLine = `### ${unsafeInventoryHeading}`;
  assert.ok(read(root, 'README.md').split(/\r?\n/).includes(headingLine),
    `README.md is missing the authoritative unsafe-inventory heading line \`${headingLine}\``);
  const lines = read(root, 'src', 'lib.rs').replaceAll('\r\n', '\n').split('\n');
  const start = lines.findIndex(line => line.startsWith('// ── Unsafe inventory'));
  assert.ok(start !== -1, 'src/lib.rs is missing the `// ── Unsafe inventory` section banner');
  const section = [];
  for (const line of lines.slice(start + 1)) {
    const trimmed = line.trimStart();
    if (!trimmed.startsWith('//') || trimmed.startsWith('// ──')) break;
    section.push(trimmed.replace(/^\/\/ ?/, ''));
  }
  const pointerHits = flattenWhitespace(section.join('\n')).split(unsafeInventoryPointer).length - 1;
  assert.ok(pointerHits === 1,
    `src/lib.rs's Unsafe inventory section must reference \`${unsafeInventoryPointer}\` exactly once (found ${pointerHits}) — the README section was renamed or the pointer drifted`);
  const grepHits = section.filter(line => line.trim() === canonicalSeamGrep).length;
  assert.ok(grepHits === 1,
    `src/lib.rs's Unsafe inventory section must carry the canonical anchored seam grep as a full trimmed line exactly once (found ${grepHits}), pointing at src/ crates/ with the comment-proof anchor: \`${canonicalSeamGrep}\``);
}

/** Pin every prose spelling of the production Cargo feature bundle. */
export function productionFeatureBundleDocSitesMatchCargoToml(root = defaultRoot) {
  const features = parseProductionFeatureList(read(root, 'Cargo.toml'));
  assert.ok(features.length >= 2, `parsed an implausibly small \`production\` feature list: ${JSON.stringify(features)}`);
  const canonical = features.join(' + ');
  const anchor = features.length >= 4 ? features.slice(0, 4).join(' + ') : canonical;
  const sites = ['src/lib.rs', 'src/global/sefer_alloc/core.rs', 'README.md', 'docs/INTEGRATION.md'];
  const offenders = [];
  for (const rel of sites) {
    const text = readFileSync(rootPath(root, rel), 'utf8');
    const flat = flattenWhitespace(text);
    let from = 0;
    let canonicalHits = 0;
    while (true) {
      const relOff = flat.slice(from).indexOf(anchor);
      if (relOff === -1) break;
      const pos = from + relOff;
      if (exactProductionBundle(flat.slice(pos), canonical)) canonicalHits += 1;
      else offenders.push(`${rel}: stale \`production\` bundle (expected exactly ${features.length} features) near: \`${flat.slice(pos, Math.min(pos + 80, flat.length))}\``);
      from = pos + anchor.length;
    }
    if (canonicalHits === 0) offenders.push(`${rel}: the canonical \`production\` bundle \`${canonical}\` does not appear at all — the doc site may have dropped the prose expansion entirely`);
  }
  assert.ok(offenders.length === 0, `the \`production\` feature bundle in Cargo.toml is \`${canonical}\` (${features.length} features), but these doc sites that spell the bundle out in prose do not match (stale, extra, or missing). Cargo.toml's \`production = [...]\` is the single source of truth — update every prose site to the full list:\n${offenders.join('\n')}`);
}

// Methods of std types that README files name; not ours to check.
const stdMethods = new Set(['addr', 'ok', 'is_some', 'is_none', 'unwrap']);

/** A builder call written as `.name(` in README or INTEGRATION must be a fn in the sources. */
export function docBuilderMethodsExist(root = defaultRoot) {
  const sources = [...inventoryFiles(rootPath(root, 'src')), ...inventoryFiles(rootPath(root, 'crates'))];
  const functions = new Set(sources.filter(file => file.endsWith('.rs'))
    .flatMap(file => [...readFileSync(file, 'utf8').matchAll(/\bfn\s+(\w+)/g)].map(match => match[1])));
  const docs = ['README.md', 'docs/INTEGRATION.md', 'docs/CONFIGURATION.md', ...sources
    .filter(file => file.endsWith('README.md')).map(file => relative(root, file).replaceAll('\\', '/'))];
  const missing = docs.flatMap(doc => [...read(root, doc).matchAll(/`\.([a-z_0-9]+)\(/g)]
    .filter(match => !functions.has(match[1]) && !stdMethods.has(match[1]))
    .map(match => `${doc}: .${match[1]}()`));
  assert.ok(missing.length === 0, `docs name methods that no source file defines:\n${missing.join('\n')}`);
}

/** A repository path in backticks in the doc comments of src/ must exist. */
export function rustdocRepoPathsExist(root = defaultRoot) {
  const missing = [];
  for (const file of inventoryFiles(rootPath(root, 'src')).filter(name => name.endsWith('.rs'))) {
    for (const line of readFileSync(file, 'utf8').split('\n')) {
      if (!/^\s*\/\/[/!]/.test(line)) continue;
      for (const [, path] of line.matchAll(/`((?:src|crates|tests|scripts)\/[\w\-./]+\.(?:rs|mjs))/g)) {
        if (!existsSync(rootPath(root, path))) missing.push(`${relative(root, file).replaceAll('\\', '/')}: ${path}`);
      }
    }
  }
  assert.ok(missing.length === 0, `doc comments name files that do not exist:\n${missing.join('\n')}`);
}

function cargoFeatures(cargo) {
  const table = cargo.replaceAll('\r\n', '\n').split('\n[features]\n')[1].split(/\n\[/)[0];
  return [...table.matchAll(/^([\w-]+)\s*=/gm)].map(match => match[1]).filter(name => name !== 'default').sort();
}

/** The feature lists in two crate READMEs must equal the crates' `[features]`. */
export function crateReadmeFeatureListsMatchCargoToml(root = defaultRoot) {
  const lists = {
    'crates/platform/sefer-platform': text => [...text.split('## Features')[1].split('```text')[1].split('```')[0]
      .matchAll(/^([\w-]+)\s/gm)].map(match => match[1]),
    'crates/core/sefer-policy': text => [...text.split('## Feature mesh')[1].split('Some')[0]
      .split('default-off')[1].matchAll(/`([\w-]+)`/g)].map(match => match[1]),
  };
  for (const [crate, documented] of Object.entries(lists)) {
    assert.deepEqual(documented(read(root, crate, 'README.md')).sort(), cargoFeatures(read(root, crate, 'Cargo.toml')),
      `${crate}/README.md feature list differs from its Cargo.toml`);
  }
}

const configurationDoc = 'docs/CONFIGURATION.md';

/** Every root Cargo feature needs an entry in the user reference and a row in the README. */
export function everyFeatureIsDocumentedForUsers(root = defaultRoot) {
  const doc = read(root, configurationDoc).replaceAll('\r\n', '\n');
  const matrix = markdownSection(read(root, 'README.md').replaceAll('\r\n', '\n'), '## Features matrix');
  const entries = new Set([...doc.matchAll(/^#{3,4} (.*)$/gm)].flatMap(line => [...line[1].matchAll(/`([\w-]+)`/g)])
    .concat([...doc.matchAll(/^\| `([\w-]+)` \|/gm)]).map(match => match[1]));
  const missing = [...cargoFeatures(read(root, 'Cargo.toml')), 'default'].flatMap(name => [
    ...(entries.has(name) ? [] : [`${configurationDoc}: no entry for the feature ${name}`]),
    ...(matrix.includes(`\`${name}\``) ? [] : [`README.md Features matrix: ${name} is not named`]),
  ]);
  assert.ok(missing.length === 0, missing.join('\n'));
}

/** Every public setting of the configuration types needs a mention in the user reference. */
export function everySettingIsDocumentedForUsers(root = defaultRoot) {
  const doc = read(root, configurationDoc);
  const policy = rootPath(root, 'crates', 'core', 'sefer-policy', 'src');
  const files = inventoryFiles(policy).filter(file => file.endsWith('.rs')
    && /large_cache_config|small_segment_pool_config/.test(file.replaceAll('\\', '/')));
  const setters = new Set(files.flatMap(file => [...readFileSync(file, 'utf8')
    .matchAll(/pub const fn (\w+)\(mut self/g)].map(match => match[1])));
  const presets = readFileSync(join(policy, 'large_cache_config.rs'), 'utf8')
    + readFileSync(join(policy, 'large_cache_config', 'large_dense.rs'), 'utf8');
  for (const [, name] of presets.matchAll(/pub const fn (\w+)\(choice: CachedPayloadDecommit\) -> Self/g)) {
    if (name !== 'new') setters.add(name);
  }
  assert.ok(setters.size > 25, `found only ${setters.size} settings; the source scan is broken`);
  const missing = [...setters].filter(name => !new RegExp(`\\b${name}\\b`).test(doc));
  assert.ok(missing.length === 0, `${configurationDoc} does not mention: ${missing.join(', ')}`);
}

/** Every root feature with the root features it turns on, directly or not. */
function featureClosures(cargo) {
  const direct = new Map([...cargo.split('\n[features]\n')[1].split(/\n\[/)[0].matchAll(/^([\w-]+)\s*=\s*\[([^\]]*)\]/gm)]
    .map(([, name, list]) => [name, [...list.matchAll(/"([\w-]+)"/g)].map(match => match[1])]));
  const closure = (name, out = new Set()) => {
    for (const next of direct.get(name) ?? []) if (!out.has(next)) closure(next, out.add(next));
    return out;
  };
  return { direct, closure };
}

/** The bundle table, the list for leaving a feature out and `default` must follow the real links of Cargo.toml. */
export function bundleTableMatchesCargoToml(root = defaultRoot) {
  const { direct, closure } = featureClosures(read(root, 'Cargo.toml').replaceAll('\r\n', '\n'));
  const bundles = ['production', 'production-fast', 'production-max'];
  const reached = bundles.map(bundle => closure(bundle));
  const section = markdownSection(read(root, configurationDoc).replaceAll('\r\n', '\n'), '## 3. The three bundles');
  const seen = new Map();
  for (const line of section.split('\n### ')[0].split('\n').filter(row => row.startsWith('| `'))) {
    const cells = line.split('|').map(cell => cell.trim());
    for (const [, name] of cells[1].matchAll(/`([\w-]+)`/g)) seen.set(name, cells.slice(2, 5).join(' '));
  }
  const base = ['std', 'alloc-core']; // named below the table, not in it
  const expected = new Map([...new Set(reached.flatMap(set => [...set]))]
    .filter(name => !bundles.includes(name) && !base.includes(name))
    .map(name => [name, reached.map(set => (set.has(name) ? 'yes' : 'no')).join(' ')]));
  assert.deepEqual([...seen].sort(), [...expected].sort(), `${configurationDoc} section 3 differs from Cargo.toml`);
  const listed = [...section.split('features = [\n')[1].split(']')[0].matchAll(/"([\w-]+)"/g)].map(match => match[1]);
  assert.deepEqual(listed.sort(), [...direct.get('production')].sort(), `${configurationDoc}: the written-out list of production`);
  const implied = [...reached[0]].filter(name => !listed.includes(name)).sort();
  const named = /These names turn on ([^.]*) by themselves/.exec(section)?.[1] ?? '';
  assert.deepEqual([...named.matchAll(/`([\w-]+)`/g)].map(match => match[1]).sort(), implied,
    `${configurationDoc}: features that the list of production turns on`);
  assert.deepEqual(direct.get('default'), ['std'], `${configurationDoc} says that default contains only std`);
}

const checks = [
  ['every_feature_is_documented_for_users', everyFeatureIsDocumentedForUsers],
  ['every_setting_is_documented_for_users', everySettingIsDocumentedForUsers],
  ['bundle_table_matches_cargo_toml', bundleTableMatchesCargoToml],
  ['doc_builder_methods_exist', docBuilderMethodsExist],
  ['rustdoc_repo_paths_exist', rustdocRepoPathsExist],
  ['crate_readme_feature_lists_match_cargo_toml', crateReadmeFeatureListsMatchCargoToml],
  ['architecture_test_file_count_matches_reality', architectureTestFileCountMatchesReality],
  ['verification_inventory_matches_docs', verificationInventoryMatchesDocs],
  ['readme_unsafe_inventory_matches_reality', readmeUnsafeInventoryMatchesReality],
  ['lib_rs_unsafe_inventory_header_matches_readme', libRsUnsafeInventoryHeaderMatchesReadme],
  ['production_feature_bundle_doc_sites_match_cargo_toml', productionFeatureBundleDocSitesMatchCargoToml],
];

export function main() {
  let failed = false;
  for (const [name, check] of checks) {
    try {
      check();
      console.log(`[verify-doc-inventories] ${name}: OK`);
    } catch (error) {
      failed = true;
      console.error(`[verify-doc-inventories] ${name}: ${error.message}`);
    }
  }
  if (failed) process.exitCode = 1;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
