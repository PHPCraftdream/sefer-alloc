// Every publishable crate can be released: it is in both lists of release.yml
// (tags and the manual choice) and has a CHANGELOG, and each workspace crate it
// depends on is publishable and named with a version. No cargo call.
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
    publish: !/^publish\s*=\s*(false|\[\s*\])/m.test(head),
    deps,
  };
}

export function problems(crates, release) {
  const tags = new Set([...release.matchAll(/^\s*- '([\w-]+)-v\*'$/gm)].map((m) => m[1]));
  const choice = /options:\n((?:\s*- [\w-]+\n)+)/.exec(release)?.[1] ?? '';
  const options = new Set([...choice.matchAll(/- ([\w-]+)/g)].map((m) => m[1]));
  const published = new Set(crates.filter((c) => c.publish).map((c) => c.name));
  const out = [];
  for (const c of crates.filter((x) => x.publish)) {
    if (!tags.has(c.name)) out.push(`${c.name}: no tag pattern in release.yml`);
    if (!options.has(c.name)) out.push(`${c.name}: not in the manual choice of release.yml`);
    if (!c.changelog) out.push(`${c.name}: no CHANGELOG.md`);
    for (const d of c.deps) {
      if (!published.has(d.name)) out.push(`${c.name}: depends on unpublishable ${d.name}`);
      if (!d.versioned) out.push(`${c.name}: path dependency ${d.name} without a version`);
    }
  }
  for (const n of new Set([...tags, ...options])) if (!published.has(n)) out.push(`release.yml names unknown crate ${n}`);
  return out;
}

function selftest() {
  const yml = "      - 'a-v*'\n      - 'b-v*'\n        options:\n          - a\n          - b\n";
  const c = (name, o = {}) => ({ name, publish: true, changelog: true, deps: [], ...o });
  const cases = [
    [[c('a'), c('b')], 0],
    [[c('a'), c('b'), c('c')], 2],
    [[c('a', { changelog: false }), c('b')], 1],
    [[c('a', { deps: [{ name: 'b', versioned: false }] }), c('b')], 1],
    [[c('a', { deps: [{ name: 'x', versioned: true }] }), c('b'), c('x', { publish: false })], 1],
    [[c('a')], 1],
  ];
  for (const [i, [crates, n]] of cases.entries()) {
    const got = problems(crates, yml);
    if (got.length !== n) throw new Error(`self-test ${i}: ${got.length} problems, expected ${n}: ${got}`);
  }
}

selftest();
const manifests = ['Cargo.toml'];
for (const theme of readdirSync(join(REPO_ROOT, 'crates')))
  for (const crate of readdirSync(join(REPO_ROOT, 'crates', theme)))
    if (existsSync(join(REPO_ROOT, 'crates', theme, crate, 'Cargo.toml'))) manifests.push(`crates/${theme}/${crate}/Cargo.toml`);
const crates = manifests.map((m) => ({
  ...parseManifest(read(m)),
  changelog: existsSync(join(REPO_ROOT, m.replace('Cargo.toml', 'CHANGELOG.md'))),
}));
const found = problems(crates, read('.github/workflows/release.yml'));
if (found.length) {
  console.error(`[verify-release-crates] FAIL\n${found.map((x) => `  - ${x}`).join('\n')}`);
  process.exit(1);
}
console.log(`[verify-release-crates] OK: ${crates.filter((c) => c.publish).length} publishable crates`);
