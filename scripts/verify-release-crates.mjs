// Every publishable crate can be released: it is in both lists of release.yml
// (tags and the manual choice) and has a CHANGELOG, and each workspace crate it
// depends on is publishable and named with a version. Every toolchain that
// release.yml installs is new enough for the crate. The upload uses trusted
// publishing and no stored token. No cargo call.
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { REPO_ROOT } from './lib.mjs';

const read = (p) => readFileSync(join(REPO_ROOT, p), 'utf8').replaceAll('\r\n', '\n');

export function parseManifest(text) {
  const head = /\[package\]\n([\s\S]*?)(?=\n\[|$)/.exec(text)[1];
  const deps = [];
  let table = '';
  for (const line of text.split('\n')) {
    const t = /^\[([^\]]+)\]/.exec(line);
    if (t) table = t[1];
    const d = /^([\w-]+)\s*=\s*\{(.*)/.exec(line);
    if (d && /(^|\.)dependencies$/.test(table) && table !== 'workspace.dependencies' && /\bpath\s*=/.test(d[2]))
      deps.push({ name: d[1], versioned: /\bversion\s*=/.test(d[2]) });
  }
  return {
    name: /^name\s*=\s*"([^"]+)"/m.exec(head)[1],
    rust: /^rust-version\s*=\s*"([^"]+)"/m.exec(head)?.[1],
    publish: !/^publish\s*=\s*(false|\[\s*\])/m.test(head),
    deps,
  };
}

const older = (a, b) => {
  const [x, y] = [a, b].map((v) => v.split('.').map(Number));
  for (let i = 0; i < 3; i++) if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) < (y[i] ?? 0);
  return false;
};

export function problems(crates, release) {
  const tags = new Set([...release.matchAll(/^\s*- '([\w-]+)-v\*'$/gm)].map((m) => m[1]));
  const choice = /options:\n((?:\s*- [\w-]+\n)+)/.exec(release)?.[1] ?? '';
  const options = new Set([...choice.matchAll(/- ([\w-]+)/g)].map((m) => m[1]));
  const published = new Set(crates.filter((c) => c.publish).map((c) => c.name));
  const out = [];
  const installs = [...release.matchAll(/uses: dtolnay\/rust-toolchain@.*\n((?: {8,}.*\n)*)/g)].map((m) => /^\s*toolchain:\s*(\d+\.\d+(?:\.\d+)?)\s*$/m.exec(m[1])?.[1]);
  if (!installs.length || installs.includes(undefined)) out.push('release.yml: a toolchain is not pinned to a version');
  for (const c of crates.filter((x) => x.publish)) {
    if (!tags.has(c.name)) out.push(`${c.name}: no tag pattern in release.yml`);
    if (!options.has(c.name)) out.push(`${c.name}: not in the manual choice of release.yml`);
    if (!c.rust) out.push(`${c.name}: no rust-version`);
    else for (const t of new Set(installs)) if (t && older(t, c.rust)) out.push(`${c.name}: needs Rust ${c.rust}, release.yml installs ${t}`);
    if (!c.changelog) out.push(`${c.name}: no CHANGELOG.md`);
    for (const d of c.deps) {
      if (!published.has(d.name)) out.push(`${c.name}: depends on unpublishable ${d.name}`);
      if (!d.versioned) out.push(`${c.name}: path dependency ${d.name} without a version`);
    }
  }
  for (const n of new Set([...tags, ...options])) if (!published.has(n)) out.push(`release.yml names unknown crate ${n}`);
  return out;
}

/** The publish job asks crates.io for a short-lived token inside the protected environment; no stored secret is read. */
export function authProblems(release) {
  const text = release.replace(/^\s*#.*$/gm, '');
  const start = /^  publish:\n/m.exec(text)?.index ?? text.length;
  const job = /^  publish:\n(?:(?: {4,}.*)?\n)*/.exec(text.slice(start))?.[0] ?? '';
  const out = [];
  if (/\$\{\{[^}]*\bsecrets\b/.test(text)) out.push('release.yml reads a stored secret');
  if (/permissions:\s*write-all/.test(text)) out.push('release.yml: write-all');
  if (!/^    environment: crates-io$/m.test(job)) out.push('publish job: no environment crates-io');
  if (!/^    needs: verify$/m.test(job)) out.push('publish job: does not need verify');
  if (!/^    if: \$\{\{ needs\.verify\.outputs\.dry_run != 'true' \}\}$/m.test(job)) out.push('publish job: another condition');
  if (!/^      id-token: write$/m.test(job)) out.push('publish job: no id-token: write');
  if (/id-token:/.test(text.replace(job, ''))) out.push('release.yml: id-token outside the publish job');
  const id = /^      - uses: rust-lang\/crates-io-auth-action@[0-9a-f]{40}\b.*\n        id: (\w+)$/m.exec(job)?.[1];
  if (!id || !job.includes(`CARGO_REGISTRY_TOKEN: \${{ steps.${id}.outputs.token }}`)) out.push('publish job: the token does not come from crates-io-auth-action');
  return out;
}

function selftestAuth() {
  const good = `jobs:
  verify:
    runs-on: x
  publish:
    needs: verify
    if: \${{ needs.verify.outputs.dry_run != 'true' }}
    environment: crates-io
    permissions:
      id-token: write

    steps:
      - uses: rust-lang/crates-io-auth-action@${'a'.repeat(40)} # v1
        id: auth
      - run: cargo publish
        env:
          CARGO_REGISTRY_TOKEN: \${{ steps.auth.outputs.token }}
`;
  const cases = [
    [good, 0],
    [good.replace('steps.auth.outputs.token', 'secrets.CARGO_REGISTRY_TOKEN'), 2],
    [good.replace("steps.auth.outputs.token", "secrets['CARGO_REGISTRY_TOKEN']"), 2],
    [good.replace('    environment: crates-io\n', ''), 1],
    [good.replace('      id-token: write\n', ''), 1],
    [good.replace('    runs-on: x\n', '    permissions:\n      id-token: write\n'), 1],
    [good.replace('a'.repeat(40), 'v1'), 1],
    [good.replace('runs-on: x', 'runs-on: x # ${{ toJSON(secrets) }}'), 1],
    [good.replace('    runs-on: x\n', '    permissions: write-all\n'), 1],
    [good.replace('    needs: verify\n', ''), 1],
    [good.replace("needs.verify.outputs.dry_run != 'true'", 'always()'), 1],
    [good.replace('    environment', '    # secrets.OLD\n    environment'), 0],
  ];
  for (const [i, [text, n]] of cases.entries()) {
    const got = authProblems(text);
    if (got.length !== n) throw new Error(`auth self-test ${i}: ${got.length} problems, expected ${n}: ${got}`);
  }
}

function selftest() {
  const install = (v) => `      - uses: dtolnay/rust-toolchain@0 # master\n        with:\n          toolchain: ${v}\n`;
  const lists = "      - 'a-v*'\n      - 'b-v*'\n        options:\n          - a\n          - b\n";
  const yml = lists + install('1.100.0') + install('1.100.0');
  const c = (name, o = {}) => ({ name, publish: true, changelog: true, rust: '1.88', deps: [], ...o });
  const cases = [
    [[c('a'), c('b')], 0],
    [[c('a'), c('b'), c('c')], 2],
    [[c('a', { changelog: false }), c('b')], 1],
    [[c('a', { deps: [{ name: 'b', versioned: false }] }), c('b')], 1],
    [[c('a', { deps: [{ name: 'x', versioned: true }] }), c('b'), c('x', { publish: false })], 1],
    [[c('a')], 1],
    [[c('a', { rust: '1.100' }), c('b')], 0],
    [[c('a', { rust: '1.100.1' }), c('b')], 1],
    [[c('a', { rust: '1.101' }), c('b')], 1],
    [[c('a', { rust: undefined }), c('b')], 1],
    // Only one of the two jobs is old; a version is not a decimal number.
    [[c('a', { rust: '1.100' }), c('b')], 1, lists + install('1.100.0') + install('1.97.0')],
    [[c('a'), c('b')], 1, lists + install('1.100.0') + install('stable')],
    [[c('a'), c('b')], 1, lists],
  ];
  for (const [i, [crates, n, text = yml]] of cases.entries()) {
    const got = problems(crates, text);
    if (got.length !== n) throw new Error(`self-test ${i}: ${got.length} problems, expected ${n}: ${got}`);
  }
}

selftest();
selftestAuth();
const manifests = ['Cargo.toml'];
for (const theme of readdirSync(join(REPO_ROOT, 'crates')))
  for (const crate of readdirSync(join(REPO_ROOT, 'crates', theme)))
    if (existsSync(join(REPO_ROOT, 'crates', theme, crate, 'Cargo.toml'))) manifests.push(`crates/${theme}/${crate}/Cargo.toml`);
const crates = manifests.map((m) => ({
  ...parseManifest(read(m)),
  changelog: existsSync(join(REPO_ROOT, m.replace('Cargo.toml', 'CHANGELOG.md'))),
}));
const release = read('.github/workflows/release.yml');
const found = [...problems(crates, release), ...authProblems(release)];
if (found.length) {
  console.error(`[verify-release-crates] FAIL\n${found.map((x) => `  - ${x}`).join('\n')}`);
  process.exit(1);
}
console.log(`[verify-release-crates] OK: ${crates.filter((c) => c.publish).length} publishable crates`);
