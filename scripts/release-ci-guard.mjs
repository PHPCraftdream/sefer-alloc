#!/usr/bin/env node
// Fail a release unless the exact full-CI job set has succeeded on its SHA.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { appendFileSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import { OPTIONAL_GROUPS, parseJobs, plan } from './ci-plan.mjs';

// Exact GitHub Actions display names for all CI jobs outside ci-plan.mjs OPTIONAL_GROUPS.
// This is intentionally exhaustive: a diff-selected run cannot authorize a release.
// Optional groups (weekly-only, dispatch-only, the docs meta-mutation suite) are
// excluded, per docs/CI_TIERS.md; a failed optional job still fails the run conclusion.
export const REQUIRED_CI_JOBS = Object.freeze([
  'plan (which job groups this change needs)',
  'select tests (diff + test-impact map)',
  'docs consistency (always)',
  'ghost-guard (semantic lint + ghost self-test)',
  'ghost-zero-cost (.text diff + Ir vs base)',
  'rustfmt',
  'sefer-policy package gates',
  'sefer-segment package gates',
  'sefer-alloc-core package gates',
  'sefer-alloc-api package gates',
  'sefer-registry package gates',
  'sefer-region package gates',
  'sefer-concurrent-gates',
  'sefer-platform package gates',
  'aligned-vmem package gates',
  'aligned-vmem (real hugetlb pool, Linux)',
  'aligned-vmem under miri (interpreter, not just --cfg miri check)',
  'once-ptr-cell package gates',
  'size-classes package gates',
  'tagged-index-stack package gates',
  'ghost-lint package gates',
  'sefer-ghost package gates',
  'once-ptr-cell under miri (interpreter, strict-provenance included)',
  'globalalloc-model under miri (interpreter, strict-provenance included)',
  'proc-memstat gates (ubuntu-latest)',
  'proc-memstat gates (windows-latest)',
  'proc-memstat gates (macos-latest)',
  'proc-probe gates',
  'clippy',
  'evidence-registry',
  'check-matrix (shard 1/3)',
  'check-matrix (shard 2/3)',
  'check-matrix (shard 3/3)',
  'commit-prefix-lint (R30-12 taxonomy, PR range + pushed range)',
  'test (ghost build)',
  'test (core tiers)',
  'test (xthread progression)',
  'test (hardened tier)',
  'test (gated bodies + all-features)',
  'test (feature isolation)',
  'global allocator regressions (G1/G3)',
  'test windows (production)',
  'test macos (production)',
  'test (x86_64 musl)',
  'test (aarch64 native)',
  'test workspace members',
  'MSRV 1.93 (cargo check + test --no-run)',
  'MSRV 1.93 runtime (global_alloc_installed + global_alloc_mt, windows)',
  'no_std core build',
  'miri (sefer-alloc-api isolated ZST)',
  'miri (core, pin cache)',
  'miri (core, rest)',
  'miri (core, pin cache TreeBorrows)',
  'miri (alloc-core)',
  'miri (fastbin, magazine oracles)',
  'miri (fastbin, integrity nl7)',
  'miri (fastbin, integrity rest)',
  'miri-plain (heavy regressions)',
  'miri-plain (rest)',
  'kani proofs',
  'loom (alloc-global)',
  'loom (alloc-core alloc-xthread)',
  'loom (experimental)',
  'loom (misc)',
  'thread-sanitizer',
  'address-sanitizer (alloc-core)',
  'test (aarch64-unknown-linux-gnu (experimental))',
  'test (aarch64-unknown-linux-gnu (cross-thread))',
  'test (aarch64-unknown-linux-gnu (cross-thread-decommit))',
  'test (aarch64-unknown-linux-gnu (production))',
  'numa-shim mock dispatch tests',
  'numa-shim real Windows kernel (correctness, not perf)',
  'numa-shim real macOS kernel (unsupported-platform contract)',
  'numa-shim macOS under miri (mod platform cfg regression guard)',
  'fuzz targets build (nightly)',
  'rustdoc',
  'cargo-deny advisories',
  'license compatibility (only when dependencies changed)',
]);

const FULL_CI_GUIDANCE = 'Obtain full CI on this exact SHA: add a `CI: full` trailer and push, wait for the nightly full run on main, or run `ci.yml` via workflow_dispatch at this SHA. A diff-selected run is not sufficient.';
const ALLOWED_CI_EVENTS = new Set(['push', 'schedule', 'workflow_dispatch']);

function matrixValues(block, key) {
  if (key === 'label') {
    return [...block.matchAll(/^\s+label:\s*(.+?)\s*$/gm)].map((match) => match[1].replace(/^['"]|['"]$/g, ''));
  }
  const match = new RegExp(`^\\s+${key}:\\s*\\[([^\\]]+)\\]`, 'm').exec(block);
  assert.ok(match, `CI job matrix is missing ${key}`);
  return match[1].split(',').map((value) => value.trim().replace(/^['"]|['"]$/g, ''));
}

/** Resolve exact display names and planner groups from checked-in CI job definitions. */
function ciJobEntries(workflowText) {
  const lines = workflowText.replace(/\r\n/g, '\n').split('\n');
  const jobsAt = lines.indexOf('jobs:');
  assert.ok(jobsAt >= 0, 'CI workflow has no jobs section');
  const starts = [];
  for (let i = jobsAt + 1; i < lines.length; i++) {
    const match = /^  ([\w-]+):\s*$/.exec(lines[i]);
    if (match) starts.push({ id: match[1], line: i });
  }
  assert.ok(starts.length > 0, 'CI workflow has no jobs');
  const groups = new Map(parseJobs(workflowText).map(({ id, group }) => [id, group]));
  const entries = [];
  for (let i = 0; i < starts.length; i++) {
    const { id, line } = starts[i];
    if (!groups.has(id)) continue;
    const block = lines.slice(line, starts[i + 1]?.line ?? lines.length).join('\n');
    const declared = /^    name:\s*(.*?)\s*$/m.exec(block)?.[1];
    const template = (declared ?? id).replace(/^['"]|['"]$/g, '');
    const expressions = [...template.matchAll(/\$\{\{\s*(matrix\.([\w-]+)|strategy\.job-total)\s*\}\}/g)];
    let expanded = [template];
    for (const expression of expressions) {
      const key = expression[2] ?? 'job-total';
      const values = expression[1] === 'strategy.job-total'
        ? [String(matrixValues(block, 'shard').length)]
        : matrixValues(block, key);
      expanded = expanded.flatMap((name) => values.map((value) => name.replace(expression[0], value)));
    }
    entries.push(...expanded.map((name) => ({ name, group: groups.get(id) })));
  }
  assert.equal(new Set(entries.map(({ name }) => name)).size, entries.length, 'CI workflow has duplicate display names');
  return entries.sort((a, b) => a.name.localeCompare(b.name));
}

export function ciJobNames(workflowText) {
  return ciJobEntries(workflowText)
    .filter(({ group }) => !OPTIONAL_GROUPS.has(group))
    .map(({ name }) => name)
    .sort();
}

function assertJobListMatchesWorkflow(workflowText) {
  const actual = ciJobNames(workflowText);
  assert.deepEqual([...REQUIRED_CI_JOBS].sort(), actual,
    'release guard job list differs from actual .github/workflows/ci.yml display names');
  return actual;
}

export function releaseCiProblems(run, jobs, expectedSha) {
  const problems = [];
  if (!ALLOWED_CI_EVENTS.has(run?.event)) problems.push(`CI run event is ${run?.event ?? '<missing>'}, not an authorized non-PR event (push, schedule, workflow_dispatch)`);
  if (run?.head_sha !== expectedSha) problems.push(`CI run SHA ${run?.head_sha ?? '<missing>'} does not match release SHA ${expectedSha}`);
  if (run?.status !== 'completed') problems.push(`CI run status is ${run?.status ?? '<missing>'}, not completed`);
  if (run?.conclusion !== 'success') problems.push(`CI run conclusion is ${run?.conclusion ?? '<missing>'}, not success`);
  if (!Array.isArray(jobs)) return [...problems, 'CI jobs payload is not an array'];
  for (const name of REQUIRED_CI_JOBS) {
    const matches = jobs.filter((job) => job?.name === name);
    if (matches.length === 0) problems.push(`required full-CI job missing for ${expectedSha}: ${name}`);
    else if (matches.length !== 1) problems.push(`required full-CI job is ambiguous (${matches.length} matches): ${name}`);
    else if (matches[0].conclusion !== 'success') problems.push(`required full-CI job ${name} concluded ${matches[0].conclusion ?? '<missing>'}, not success`);
  }
  if (problems.length) problems.push(FULL_CI_GUIDANCE);
  return problems;
}

const TAG = /^([a-z0-9]+(?:-[a-z0-9]+)*)-v\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?$/;

/** Crate and dry-run flag of a release run; the crate must be in release.yml's manual choice. */
export function releaseTarget({ event, ref, inputCrate, inputDryRun }, releaseYml) {
  const choice = /options:\n((?:\s*- [\w-]+\n)+)/.exec(releaseYml.replace(/\r\n/g, '\n'))?.[1] ?? '';
  const crates = [...choice.matchAll(/- ([\w-]+)/g)].map((m) => m[1]);
  const manual = event === 'workflow_dispatch';
  const name = manual ? inputCrate : TAG.exec(ref ?? '')?.[1];
  if (!name) throw new Error('release tag is not <crate>-v<major>.<minor>.<patch>[-<pre>]');
  if (!crates.includes(name)) throw new Error('release crate is not in the list of release.yml');
  return { name, dryRun: manual && String(inputDryRun) === 'true' };
}

/** True if `sha` is `main` or one of its ancestors. */
export function commitInMain(sha, main = 'origin/main', cwd = undefined) {
  if (!/^[0-9a-f]{40}$/.test(sha ?? '')) return false;
  return spawnSync('git', ['merge-base', '--is-ancestor', sha, main], { cwd }).status === 0;
}

function targetSelftest() {
  const yml = readFileSync(new URL('../.github/workflows/release.yml', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  const tag = (ref) => releaseTarget({ event: 'push', ref }, yml);
  assert.deepEqual(tag('sefer-alloc-v0.3.0'), { name: 'sefer-alloc', dryRun: false });
  assert.deepEqual(tag('numa-shim-v1.2.3-rc.1'), { name: 'numa-shim', dryRun: false });
  assert.throws(() => tag("sefer-alloc-v0.3.0';x"), /release tag/);
  assert.throws(() => tag('sefer-alloc-vnext'), /release tag/);
  assert.throws(() => tag('other-v1.0.0'), /not in the list/);
  assert.deepEqual(releaseTarget({ event: 'workflow_dispatch', inputCrate: 'sefer-region', inputDryRun: 'true' }, yml), { name: 'sefer-region', dryRun: true });
  assert.throws(() => releaseTarget({ event: 'workflow_dispatch', inputCrate: 'other' }, yml), /not in the list/);
  const git = (...args) => spawnSync('git', args, { encoding: 'utf8' }).stdout.trim();
  const head = git('rev-parse', 'HEAD');
  assert.equal(commitInMain(head, head), true);
  // A child is not an ancestor of its parent.
  assert.equal(commitInMain(head, `${head}~1`), false);
  assert.equal(commitInMain(git('rev-parse', 'HEAD~1'), head), true);
  // release.yml: no tag, input or step output is expanded inside a script, and both checks run.
  for (const block of yml.matchAll(/^( +)run: \|\n((?:\1 .*\n|\n)+)/gm)) {
    assert.doesNotMatch(block[2], /\$\{\{\s*(github\.ref|inputs\.|steps\.|needs\.)/, 'expression inside a release script');
  }
  assert.match(yml, /run: node scripts\/release-ci-guard\.mjs --target\n/);
  assert.match(yml, /node scripts\/release-ci-guard\.mjs --in-main "\$GITHUB_SHA"\n/);
}

function selftest() {
  targetSelftest();
  const ciWorkflowPath = resolve(dirname(fileURLToPath(import.meta.url)), '../.github/workflows/ci.yml');
  const ciWorkflow = readFileSync(ciWorkflowPath, 'utf8');
  const actualNames = assertJobListMatchesWorkflow(ciWorkflow);
  const sha = 'a'.repeat(40);
  const run = { event: 'push', head_sha: sha, status: 'completed', conclusion: 'success' };
  const jobs = actualNames.map((name) => ({ name, conclusion: 'success' }));
  assert.deepEqual(releaseCiProblems(run, jobs, sha), [], 'd) all-success push is accepted');

  const prProblems = releaseCiProblems({ ...run, event: 'pull_request' }, jobs, sha);
  assert.match(prProblems.join('\n'), /event is pull_request, not an authorized non-PR event/,
    'a) all-success pull_request must be rejected by the event diagnostic');
  assert.doesNotMatch(prProblems.join('\n'), /concluded skipped, not success/,
    'a) all-success pull_request must not report skipped jobs');
  assert.deepEqual(prProblems, [
    'CI run event is pull_request, not an authorized non-PR event (push, schedule, workflow_dispatch)',
    FULL_CI_GUIDANCE,
  ], 'a) all-success pull_request must have only the event diagnostic');

  const entries = ciJobEntries(ciWorkflow);
  const checkPlannerFixture = (label, files, expectSelected) => {
    const selected = plan({ files, event: 'push' });
    for (const group of expectSelected) assert.equal(selected[group], true, `${label} planner should select ${group}`);
    const plannerSelected = (group) => !OPTIONAL_GROUPS.has(group) && Boolean(selected[group]);
    const realisticJobs = entries.map(({ name, group }) => ({
      name,
      conclusion: plannerSelected(group) ? 'success' : 'skipped',
    }));
    const problems = releaseCiProblems({ ...run, event: 'push' }, realisticJobs, sha);
    assert.match(problems.join('\n'), /concluded skipped, not success/,
      `${label}: planner-derived push outcomes must be rejected for skipped jobs`);
    assert.doesNotMatch(problems.join('\n'), /CI run event is/,
      `${label}: authorized push must not report an event diagnostic`);
    assert.deepEqual(problems.filter((problem) => problem !== FULL_CI_GUIDANCE
      && !/required full-CI job .* concluded skipped, not success/.test(problem)), [],
    `${label}: skipped-job diagnostics must be the only rejection reason`);
  };
  checkPlannerFixture('b) docs-only push', ['docs/security-note.md'], ['always']);
  checkPlannerFixture('b) src-only push', ['src/alloc_core/mod.rs'], ['always', 'fast']);

  const optionalNames = entries.filter(({ group }) => OPTIONAL_GROUPS.has(group)).map(({ name }) => name);
  assert.ok(optionalNames.includes('docs consistency meta mutation suite'), 'meta-mutation job is optional');
  assert.deepEqual(releaseCiProblems(run, [...jobs, ...optionalNames.map((name) => ({ name, conclusion: 'skipped' }))], sha), [],
    'skipped optional jobs (weekly, dispatch, docs meta mutations) do not block a full push run');
  const skippedJobs = jobs.map((job) => job.name === 'test (gated bodies + all-features)' ? { ...job, conclusion: 'skipped' } : job);
  assert.match(releaseCiProblems(run, skippedJobs, sha).join('\n'), /test \(gated bodies \+ all-features\).*concluded skipped/);
  assert.match(releaseCiProblems(run, jobs.slice(1), sha).join('\n'), /required full-CI job missing/);
  assert.match(releaseCiProblems(run, jobs.map((job, i) => i === 0 ? { ...job, conclusion: 'failure' } : job), sha).join('\n'), /concluded failure/);
  assert.deepEqual(releaseCiProblems({ ...run, event: 'schedule' }, jobs, sha), []);
  assert.deepEqual(releaseCiProblems({ ...run, event: 'workflow_dispatch' }, jobs, sha), []);
  assert.match(releaseCiProblems({ ...run, event: 'pull_request_target' }, jobs, sha).join('\n'), /event is pull_request_target/);
  assert.match(releaseCiProblems({ ...run, head_sha: 'b'.repeat(40) }, jobs, sha).join('\n'), /does not match/);
  assert.match(releaseCiProblems({ ...run, status: 'in_progress' }, jobs, sha).join('\n'), /not completed/);
  assert.match(releaseCiProblems({ ...run, conclusion: 'cancelled' }, jobs, sha).join('\n'), /not success/);
  assert.match(releaseCiProblems(run, [...jobs, jobs[0]], sha).join('\n'), /ambiguous/);
  assert.match(releaseCiProblems(run, null, sha).join('\n'), /not an array/);
  console.log(`release-ci-guard selftest: a) all-success pull_request rejected by event only; b) planner-derived docs-only/src-only push rejected by skipped jobs only; c) src fixture uses tracked src/alloc_core/mod.rs; d) all-success push accepted; ${actualNames.length} exact names verified against ci.yml`);
}

function main(args) {
  const ciWorkflowPath = resolve(dirname(fileURLToPath(import.meta.url)), '../.github/workflows/ci.yml');
  const ciWorkflow = readFileSync(ciWorkflowPath, 'utf8');
  assertJobListMatchesWorkflow(ciWorkflow);
  if (args.length === 1 && args[0] === '--selftest') return selftest();
  if (args.length === 1 && args[0] === '--target') {
    const { EVENT_NAME: event, TAG_REF: ref, INPUT_CRATE: inputCrate, INPUT_DRY_RUN: inputDryRun } = process.env;
    const releaseYml = readFileSync(resolve(dirname(ciWorkflowPath), 'release.yml'), 'utf8');
    const { name, dryRun } = releaseTarget({ event, ref, inputCrate, inputDryRun }, releaseYml);
    appendFileSync(process.env.GITHUB_OUTPUT, `name=${name}\ndry_run=${dryRun}\n`);
    console.log(`Target crate: ${name}  (dry-run: ${dryRun})`);
    return;
  }
  if (args.length === 2 && args[0] === '--in-main') {
    if (!commitInMain(args[1])) {
      console.error('[release-ci-guard] the release commit is not in origin/main');
      process.exitCode = 1;
    }
    return;
  }
  assert.equal(args.length, 4, 'usage: node scripts/release-ci-guard.mjs --check <run.json> <jobs.json> <sha>');
  assert.equal(args[0], '--check', 'expected --check');
  const run = JSON.parse(readFileSync(args[1], 'utf8'));
  const jobs = JSON.parse(readFileSync(args[2], 'utf8'));
  const problems = releaseCiProblems(run, jobs, args[3]);
  if (problems.length) {
    for (const problem of problems) console.error(`[release-ci-guard] ${problem}`);
    process.exitCode = 1;
    return;
  }
  console.log(`[release-ci-guard] all ${REQUIRED_CI_JOBS.length} full-CI jobs succeeded on ${args[3]} (event=${run.event})`);
  for (const name of REQUIRED_CI_JOBS) console.log(`  success: ${name}`);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) main(process.argv.slice(2));
