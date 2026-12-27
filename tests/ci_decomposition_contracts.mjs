// Cargo-free selection/license counterfactuals for the actual extraction boundary.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { effectiveWorkflow } from '../scripts/ci/effective-workflow.mjs';
import { classifyPath, parseJobs } from '../scripts/ci-plan.mjs';
import { problems } from '../scripts/license-check-workspaces.mjs';
import { PER_PR_ROWS, cargoArgv } from '../scripts/check-matrix.mjs';

const root = resolve(fileURLToPath(new URL('..', import.meta.url)));
const expanded = effectiveWorkflow(root);
const jobs = parseJobs(expanded.text);
for (const [file, owners] of expanded.dependencies) {
  const expected = new Set(jobs.filter(job => owners.has(job.id))
    .map(job => ['weekly', 'dispatch'].includes(job.group) ? 'fast' : job.group));
  assert.deepEqual(classifyPath(file), expected, `${file}: select all owning job groups`);
}
assert.deepEqual(classifyPath('.github/actions/ci-unknown/action.yml'), new Set(['fast']));
assert.deepEqual(classifyPath('.github/actions/ci-globalalloc-model-miri/action.yml'), new Set(['crate_globalalloc_model']),
  'deleting an action to restore its job inline must still select that job');
const sha = 'a'.repeat(40);
const workflow = `permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@${sha}
      - uses: ./.github/actions/ci-fixture
`;
const action = `name: fixture
description: fixture
runs:
  using: composite
  steps:
    - uses: owner/nested@${sha}
`;
const files = {
  '.github/workflows/ci.yml': workflow,
  '.github/actions/ci-fixture/action.yml': action,
  '.github/actions/ci-unused/action.yml': action.replace('owner/nested', 'evil/unreachable'),
};
const deny = '[licenses]\nallow = ["MIT"]\n';
const actions = { 'actions/checkout': 'MIT', 'owner/nested': 'MIT' };
assert.deepEqual(problems({ files, deny, actions }), [], 'reachable nested third-party action licensed; unused file ignored');
assert(problems({ files, deny, actions: { 'actions/checkout': 'MIT' } })
  .some(error => error.includes('action not in ACTIONS: owner/nested')));
assert(problems({ files, deny, actions: { ...actions, 'owner/nested': 'GPL-3.0' } })
  .some(error => error.includes('license not allowed')));
assert.throws(() => problems({ files: { ...files, '.github/actions/ci-fixture/action.yml': undefined }, deny, actions }));
const detached = { ...files, '.github/workflows/ci.yml': workflow.replace('      - uses: ./.github/actions/ci-fixture\n', '') };
assert(problems({ files: detached, deny, actions }).some(error => error.includes('stale ACTIONS entry')));
// The actual licenses extraction preserves its inline commands and internal step scope.
{
  const source = '.github/workflows/ci.yml';
  const call = '      - uses: ./.github/actions/ci-licenses\n';
  const action = expanded.sources.get('.github/actions/ci-licenses/action.yml');
  assert.ok(action, 'licenses action must be reachable');
  const body = action.split('\n').slice(5).join('\n')
    .replace(/      # ci-default-shell: preserve original implicit runner shell\n      shell: bash -e \{0\}\n/g, '')
    .split('\n').map(line => line ? `  ${line}` : '').join('\n');
  const workflow = expanded.sources.get(source);
  assert.equal(workflow.split(call).length, 2);
  const inline = workflow.replace(call, body);
  const before = effectiveWorkflow(root, { read: file => file === source ? inline : expanded.sources.get(file) });
  const licenses = text => text.slice(text.indexOf('\n  licenses:\n'), text.indexOf('\n  feature-powerset:\n')).trim();
  const canonical = text => text.split('\n').filter(line => line.trim() && !line.trimStart().startsWith('#')).join('\n');
  assert.equal(canonical(licenses(expanded.text)), canonical(licenses(before.text)));
  for (const mutation of [
    text => text.replace('actions/cache/save@caa296126883cff596d87d8935842f9db880ef25', 'actions/cache/save@v3'),
    text => text.replace("if: steps.seen.outputs.cache-hit != 'true'", "if: false"),
    text => text.replace('cargo deny --manifest-path', 'cargo check --manifest-path'),
  ]) {
    const changed = effectiveWorkflow(root, { read: file => file === '.github/actions/ci-licenses/action.yml' ? mutation(action) : expanded.sources.get(file) });
    assert.notEqual(canonical(licenses(changed.text)), canonical(licenses(before.text)), 'version, condition and command mutations must break equivalence');
  }
}
{
  const rows = PER_PR_ROWS.filter(r => r.kind === 'test').map(r => cargoArgv(r));
  const expected = [
    ['production-fast virgin-zero-skip internals bench-internals', 'tcache_heads'],
    ['production-fast hardened internals bench-internals', 'large_region_disabled'],
    ['production-fast numa-aware internals bench-internals', 'large_region_disabled'],
  ];
  for (const [features, target] of expected) {
    assert(
      rows.some(args => args[args.indexOf('--features') + 1] === features &&
        args.some((a, i) => a === '--test' && args[i + 1] === target)),
      features);
  }
  assert(
    rows.some(args => args.join(' ') === 'test --features production internals bench-internals --profile bench-user'),
    'full production release suite');
}
if (process.platform === 'linux') await import('./ci_ubuntu_apt_sources.mjs');
else console.log('[ci-ubuntu-apt-sources] skipped: Ubuntu shell fixture requires Linux CI');
console.log(`[ci-decomposition-contracts] ${expanded.dependencies.size} action routes plus license extraction/reachability/missing/unknown/forbidden/detached counterfactuals passed`);
