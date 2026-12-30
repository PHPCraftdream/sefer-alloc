import assert from 'node:assert/strict';
import { cpSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import {
  architectureTestFileCountMatchesReality,
  bundleTableMatchesCargoToml,
  crateReadmeFeatureListsMatchCargoToml,
  docBuilderMethodsExist,
  everyFeatureIsDocumentedForUsers,
  everySettingIsDocumentedForUsers,
  libRsUnsafeInventoryHeaderMatchesReadme,
  productionFeatureBundleDocSitesMatchCargoToml,
  readmeUnsafeInventoryMatchesReality,
  rustdocRepoPathsExist,
  verificationInventoryMatchesDocs,
} from '../scripts/verify-doc-inventories.mjs';

const repo = path => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');

test('facade and core require explicit unsafe operations; platform denies unsafe code', () => {
  const core = ['alloc-api', 'alloc-core', 'policy', 'registry', 'segment'];
  for (const path of ['src/lib.rs', ...core.map(name => `crates/core/sefer-${name}/src/lib.rs`)]) {
    assert.match(repo(path), /^#!\[deny\(unsafe_op_in_unsafe_fn\)\]/m, path);
  }
  assert.match(repo('crates/platform/sefer-platform/src/lib.rs'), /^#!\[deny\(unsafe_code\)\]/m);
});

test('unsafe inventory links trusted Node callers; module docs cover payload operations', () => {
  const inventory = repo('README.md').split(/^### Where `unsafe` lives.*$/m)[1]?.split(/^#{1,3} /m)[0];
  assert.match(inventory, /\bNode\b/);
  for (const [file, calls] of [
    ['small/alloc_core_small_aux/free_group.rs', ['read_u32_unaligned', 'write_u32_unaligned']],
    ['platform/numa.rs', ['offset']],
  ]) {
    const path = `crates/core/sefer-alloc-core/src/alloc_core/${file}`;
    assert.ok(inventory.includes(`](${path})`), path);
    const code = repo(path).replace(/\/\/.*$/gm, '');
    for (const call of calls) assert.ok(code.includes(`Node::${call}(`), `${file}: ${call}`);
  }
  const header = repo('crates/core/sefer-segment/src/support/node.rs').split(/^(?!\/\/!)/m)[0];
  assert.match(header, /Node::zero\b/);
  assert.match(header, /Node::copy_nonoverlapping\b/);
});

test('HeapLease documents production visibility and ownership after swapping cores', () => {
  const claim = repo('crates/core/sefer-registry/src/registry/heap_registry/claim.rs');
  const docsBefore = item => {
    assert.ok(claim.includes(item), item);
    return claim.split(item)[0].trimEnd().split('\n\n').at(-1)
      .split('\n').filter(line => line.trimStart().startsWith('///')).join('\n');
  };
  const lease = docsBefore('pub struct HeapLease');
  for (const term of ['registry', 'fallback', 'alloc-global', 'doc(hidden)']) assert.ok(lease.includes(term), term);
  const docs = docsBefore('pub fn core(');
  assert.match(docs, /internals/);
  assert.match(docs, /swap/i);
  const swap = docs.slice(docs.search(/swap/i));
  for (const topic of [/slot/i, /fallback/i, /maintenance/i, /route.owner/i, /NUMA/, /&mut Depot/, /region/i, /grant|budget/i]) {
    assert.match(swap, topic);
  }
});

test('hook guidance avoids approximate counts and changelog records #676', () => {
  assert.doesNotMatch(repo('CLAUDE.md'), /~\d[\d,]*\s+(?:hooks|other entries)\b/i);
  assert.match(repo('CHANGELOG.md'), /#676\b/);
});

function fixture(run) {
  const root = mkdtempSync(join(tmpdir(), 'verify-doc-inventories-'));
  const put = (path, text) => {
    const file = join(root, path);
    mkdirSync(join(file, '..'), { recursive: true });
    writeFileSync(file, text);
  };
  try {
    run({ root, put });
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

test('architecture_test_file_count_matches_reality passes and rejects stale count', () => {
  fixture(({ root, put }) => {
    put('tests/one.rs', '');
    put('tests/two.rs', '');
    put('tests/nested/ignored.rs', '');
    put('docs/ARCHITECTURE.md', '`tests/*.rs` (2 files)');
    assert.doesNotThrow(() => architectureTestFileCountMatchesReality(root));
    put('docs/ARCHITECTURE.md', '`tests/*.rs` (3 files)');
    assert.throws(() => architectureTestFileCountMatchesReality(root), /test-file count is stale/);
  });
});

test('verification_inventory_matches_docs passes and rejects a mutated inventory token', () => {
  fixture(({ root, put }) => {
    put('tests/check.rs', '');
    put('tests/loom_local.rs', '');
    put('examples/example.rs', '');
    put('benches/bench.rs', '');
    const memberA = 'crates/primitives/once-ptr-cell/tests/loom_once_ptr_cell.rs';
    const memberB = 'crates/primitives/tagged-index-stack/tests/loom_aba.rs';
    const readmeSection = [
      '## Verification evidence',
      '**2 integration test files** **1 example binaries** **1 benches** **1 root Loom models**',
      '`tests/*.rs` (2 files) `examples/*.rs` (1 files) `benches/*.rs` (1 files)',
      'tests/loom_local.rs', memberA, memberB, 'narrow_domain_unchecked_storage',
      '## Other section',
    ].join('\n');
    const architectureSection = [
      '## 8. Verification stack', 'tests/loom_local.rs', memberA, memberB,
      'narrow_domain_unchecked_storage', '## Other section',
    ].join('\n');
    put('README.md', readmeSection);
    put('docs/ARCHITECTURE.md', architectureSection);
    assert.doesNotThrow(() => verificationInventoryMatchesDocs(root));
    put('README.md', readmeSection.replace('**2 integration test files**', '**3 integration test files**'));
    assert.throws(() => verificationInventoryMatchesDocs(root), /README verification inventory is missing canonical token/);
  });
});

test('readme_unsafe_inventory_matches_reality checks exact paths and per-file counts', () => {
  fixture(({ root, put }) => {
    put('src/lib.rs', '#![deny(unsafe_code)]\n');
    put('src/seam.rs', '  #![allow(unsafe_code)]\n// #[allow(unsafe_code)]\n');
    put('crates/member/site.rs.tmpl', '#[allow(unsafe_code)]\n');
    const readme = [
      '### Where `unsafe` lives (the complete list)',
      '#### Tier 1 — module-level seams',
      '| File | Sites | Audit notes |',
      '|---|---:|---|',
      '| [`src/seam.rs`](src/seam.rs) | 1 | — |',
      '#### Tier 2 — item-scoped allows',
      '| File | Sites | Audit notes |',
      '|---|---:|---|',
      '| [`crates/member/site.rs.tmpl`](crates/member/site.rs.tmpl) | 1 | — |',
    ].join('\n');
    put('README.md', readme);
    assert.doesNotThrow(() => readmeUnsafeInventoryMatchesReality(root));
    put('README.md', readme.replaceAll('crates/member/site.rs.tmpl', 'src/stale.rs'));
    assert.throws(() => readmeUnsafeInventoryMatchesReality(root), /tier 2 paths or per-file counts drifted/);
    put('README.md', readme.replaceAll('src/seam.rs', 'src/stale.rs'));
    assert.throws(() => readmeUnsafeInventoryMatchesReality(root), /tier 1 paths or per-file counts drifted/);
    put('README.md', readme.replace('| 1 | — |', '| 2 | — |'));
    assert.throws(() => readmeUnsafeInventoryMatchesReality(root), /tier 1 paths or per-file counts drifted/);
  });
});

test('module seams require a local crate deny, unlike whole-crate seams', () => {
  fixture(({ root, put }) => {
    const crate = 'crates/platform/member';
    const seam = `${crate}/src/nested/lib.rs`;
    const allow = '#![allow(unsafe_code)]\n';
    put('src/lib.rs', '#![deny(unsafe_code)]\n');
    put('crates/platform/whole/src/lib.rs', allow);
    put(seam, allow);
    put('README.md', [
      '### Where `unsafe` lives (the complete list)',
      '#### Tier 1 — module-level seams',
      '| File | Sites |', '|---|---:|',
      ...[seam, 'crates/platform/whole/src/lib.rs'].map(path => `| [\`${path}\`](${path}) | 1 |`),
      '#### Tier 2 — item-scoped allows',
      '| File | Sites |', '|---|---:|',
    ].join('\n'));
    const whole = new Set(['crates/platform/whole/src/lib.rs']);
    const check = () => readmeUnsafeInventoryMatchesReality(root, whole);
    put(`${crate}/src/lib.rs`, '#![deny(unsafe_code)]\n');
    assert.doesNotThrow(check);
    assert.throws(() => readmeUnsafeInventoryMatchesReality(root, new Set()), /not an approved whole-crate seam/);
    put(`${crate}/src/lib.rs`, 'mod a {\n    #![deny(unsafe_code)]\n}\n');
    assert.throws(check, /module allow requires/);
    put(`${crate}/src/lib.rs`, '// #![deny(unsafe_code)]\n');
    put(`${crate}/Cargo.toml`, '[lints.rust]\n# unsafe_code = "deny"\n[lints.clippy]\nunsafe_code = "deny"');
    assert.throws(check, /member\/src\/nested\/lib.rs: module allow requires/);
    put(`${crate}/Cargo.toml`, '[lints.rust]\r\nunsafe_code = "deny" # required');
    assert.doesNotThrow(check);
    put(`${crate}/src/lib.rs`, allow);
    assert.throws(check, /not an approved whole-crate seam/);
  });
});

test('lib_rs_unsafe_inventory_header_matches_readme passes and rejects stale pointer or wrong grep', () => {
  fixture(({ root, put }) => {
    const readme = ['## Intro', '### Where `unsafe` lives (the complete list)', 'body', '## Other'].join('\n');
    const lib = [
      '// ── Unsafe inventory — see README.md, not here ─────────────',
      '//',
      '// The complete list of `unsafe` seams lives in README.md § "Where `unsafe`',
      '// lives (the complete list)" (anchor `#where-unsafe-lives-the-complete-list`).',
      '//',
      '//   grep -rnE \'^\\s*#!?\\[allow\\(unsafe_code\\)\\]\' src/ crates/',
      '//',
      '// ── next section ────────────────────────────────────────────',
      '// later mention: grep -rnE \'^\\s*#!?\\[allow\\(unsafe_code\\)\\]\' src/ crates/',
    ].join('\n');
    const grep = "grep -rnE '^\\s*#!?\\[allow\\(unsafe_code\\)\\]' src/ crates/";
    put('README.md', readme);
    put('src/lib.rs', lib);
    assert.doesNotThrow(() => libRsUnsafeInventoryHeaderMatchesReadme(root));
    put('README.md', readme.replace('(the complete list)', '(renamed)'));
    assert.throws(() => libRsUnsafeInventoryHeaderMatchesReadme(root), /authoritative unsafe-inventory heading line/);
    put('README.md', readme);
    put('src/lib.rs', lib.replace('lives (the complete list)', 'lives (the full list)'));
    assert.throws(() => libRsUnsafeInventoryHeaderMatchesReadme(root), /exactly once \(found 0\) — the README section was renamed/);
    put('src/lib.rs', lib.replace(' (anchor `#where-unsafe-lives-the-complete-list`)', ''));
    assert.throws(() => libRsUnsafeInventoryHeaderMatchesReadme(root), /exactly once \(found 0\)/);
    put('src/lib.rs', lib.replace('src/ crates/', 'src/'));
    assert.throws(() => libRsUnsafeInventoryHeaderMatchesReadme(root), /canonical anchored seam grep as a full trimmed line exactly once \(found 0\)/);
    put('src/lib.rs', lib.replace("grep -rnE '^", "grep -rnE '"));
    assert.throws(() => libRsUnsafeInventoryHeaderMatchesReadme(root), /canonical anchored seam grep as a full trimmed line exactly once \(found 0\)/);
    put('src/lib.rs', lib.replace(grep, ''));
    assert.throws(() => libRsUnsafeInventoryHeaderMatchesReadme(root), /canonical anchored seam grep as a full trimmed line exactly once \(found 0\)/);
    put('src/lib.rs', lib.replace('// ── next section', `//   ${grep}\n//\n// ── next section`));
    assert.throws(() => libRsUnsafeInventoryHeaderMatchesReadme(root), /canonical anchored seam grep as a full trimmed line exactly once \(found 2\)/);
  });
});

test('production_feature_bundle_doc_sites_match_cargo_toml passes and rejects an extra feature', () => {
  fixture(({ root, put }) => {
    put('Cargo.toml', 'production = ["alpha", "beta", "gamma", "delta"]\n');
    const canonical = 'alpha + beta + gamma + delta';
    const sites = ['src/lib.rs', 'src/global/sefer_alloc/core.rs', 'README.md', 'docs/INTEGRATION.md'];
    for (const site of sites) put(site, `The production bundle is ${canonical}.`);
    assert.doesNotThrow(() => productionFeatureBundleDocSitesMatchCargoToml(root));
    put('README.md', `The production bundle is ${canonical} + surprise.`);
    assert.throws(() => productionFeatureBundleDocSitesMatchCargoToml(root), /stale `production` bundle/);
  });
});

test('doc_builder_methods_exist rejects a method no source defines', () => {
  fixture(({ root, put }) => {
    put('src/lib.rs', 'pub fn budget_bytes() {}');
    put('crates/member/README.md', '`.unwrap()`');
    put('docs/INTEGRATION.md', '');
    put('docs/CONFIGURATION.md', '');
    put('README.md', '`.budget_bytes(n)`');
    assert.doesNotThrow(() => docBuilderMethodsExist(root));
    put('README.md', '`.decommit_cached_payload(bool)`');
    assert.throws(() => docBuilderMethodsExist(root), /README\.md: \.decommit_cached_payload\(\)/);
    put('README.md', '');
    put('docs/CONFIGURATION.md', '`.decommit_cached_payload(bool)`');
    assert.throws(() => docBuilderMethodsExist(root), /docs\/CONFIGURATION\.md: \.decommit_cached_payload\(\)/);
  });
});

test('rustdoc_repo_paths_exist rejects a doc comment naming a missing file', () => {
  fixture(({ root, put }) => {
    put('src/there.rs', '');
    put('src/lib.rs', '/// See `src/there.rs`.\n// plain comment: `src/gone.rs`\n');
    assert.doesNotThrow(() => rustdocRepoPathsExist(root));
    put('src/lib.rs', '//! See `src/gone.rs`.\n');
    assert.throws(() => rustdocRepoPathsExist(root), /src\/lib\.rs: src\/gone\.rs/);
  });
});

test('crate_readme_feature_lists_match_cargo_toml rejects a missing feature', () => {
  fixture(({ root, put }) => {
    const manifest = '[package]\n[features]\ndefault = []\nalpha = []\nbeta-two = []\n[dependencies]\n';
    put('crates/platform/sefer-platform/Cargo.toml', manifest);
    put('crates/core/sefer-policy/Cargo.toml', manifest);
    const platform = '## Features\n```text\nalpha     empty\nbeta-two  empty\n```\n';
    put('crates/platform/sefer-platform/README.md', platform);
    put('crates/core/sefer-policy/README.md', '## Feature mesh\ndefault-off): `alpha`, `beta-two`. Some\n');
    assert.doesNotThrow(() => crateReadmeFeatureListsMatchCargoToml(root));
    put('crates/platform/sefer-platform/README.md', platform.replace('beta-two  empty\n', ''));
    assert.throws(() => crateReadmeFeatureListsMatchCargoToml(root), /sefer-platform\/README\.md feature list differs/);
  });
});

const configuration = 'docs/CONFIGURATION.md';
const mutate = (text, from, to) => {
  assert.ok(text.includes(from), `mutation target is missing: ${from}`);
  return text.replaceAll(from, to);
};

test('every_feature_is_documented_for_users rejects a feature missing from either document', () => {
  fixture(({ root, put }) => {
    const docs = [configuration, 'README.md', 'Cargo.toml'];
    docs.forEach(path => put(path, repo(path)));
    assert.doesNotThrow(() => everyFeatureIsDocumentedForUsers(root));
    put('Cargo.toml', mutate(repo('Cargo.toml'), '\n[features]\n', '\n[features]\nbrand-new = []\n'));
    assert.throws(() => everyFeatureIsDocumentedForUsers(root), error =>
      /CONFIGURATION\.md: no entry for the feature brand-new/.test(error.message)
      && /Features matrix: brand-new is not named/.test(error.message));
  });
});

test('every_setting_is_documented_for_users rejects a setting the reference never names', () => {
  fixture(({ root, put }) => {
    const policy = 'crates/core/sefer-policy/src';
    cpSync(new URL(`../${policy}`, import.meta.url), join(root, policy), { recursive: true });
    put(configuration, repo(configuration));
    assert.doesNotThrow(() => everySettingIsDocumentedForUsers(root));
    put(configuration, mutate(repo(configuration), 'low_memory', 'removed'));
    assert.throws(() => everySettingIsDocumentedForUsers(root), /does not mention: low_memory/);
  });
});

test('bundle_table_matches_cargo_toml rejects a bundle that changed without the table', () => {
  fixture(({ root, put }) => {
    put(configuration, repo(configuration));
    put('Cargo.toml', repo('Cargo.toml'));
    assert.doesNotThrow(() => bundleTableMatchesCargoToml(root));
    put('Cargo.toml', mutate(repo('Cargo.toml'), '\nproduction = [', '\nproduction = ["hardened", '));
    assert.throws(() => bundleTableMatchesCargoToml(root), /section 3 differs from Cargo\.toml/);
    for (const [from, to, message] of [
      ['production-max = ["production-fast", ', 'production-max = [', /section 3 differs/],
      ['production-fast = ["production", ', 'production-fast = [', /section 3 differs/],
      ['large-cache-adaptive = ["large-cache-extended", ', 'large-cache-adaptive = [', /section 3 differs/],
      ['\ndefault = ["std"]', '\ndefault = []', /default contains only std/],
    ]) {
      put('Cargo.toml', mutate(repo('Cargo.toml'), from, to));
      assert.throws(() => bundleTableMatchesCargoToml(root), message, from);
    }
    put('Cargo.toml', repo('Cargo.toml'));
    put(configuration, mutate(repo(configuration), '"small-pool-adaptive",\n', '\n'));
    assert.throws(() => bundleTableMatchesCargoToml(root), /written-out list of production/);
  });
});
