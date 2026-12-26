// P660 idle workflow syntax gate — every `run:` key in
// .github/workflows/p660_idle.yml is piped through `bash -n` (stdin, no
// execution) so no shell block can silently skip syntax checking. Coverage
// is fail-closed: ALL `run:` keys are matched regardless of value style, and
// any unsupported (non block-scalar) style is an error, not a skip. CRLF
// line endings are normalized. Also asserts the prereg residency contract
// (docs/perf/P660_IDLE_RETENTION.md line 34: page-level attribution
// deferred, no residency classification collected) and the negative control
// mutates the workflow's actual OSREL line, not a synthetic snippet.
// Run: node --test tests/p660_workflow.test.mjs   (needs Git Bash on PATH)
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';

const WORKFLOW = '.github/workflows/p660_idle.yml';
const raw = readFileSync(new URL(`../${WORKFLOW}`, import.meta.url), 'utf8');
const source = raw.replaceAll('\r\n', '\n'); // CRLF-tolerant

// Match EVERY `run:` key at any indent, any value style. Fail closed:
// block scalars (`|`, `>-`, etc.) are extracted and checked; any other
// style (inline script, quoted scalar) is unsupported and throws.
function runBlocks(text) {
  const lines = text.split('\n');
  const blocks = [];
  for (let i = 0; i < lines.length; i++) {
    const m = lines[i].match(/^(\s*)(?:-\s+)?run:(.*)$/);
    if (!m) continue;
    const indent = lines[i].indexOf('run:');
    const style = m[2].trim();
    if (!/^([|>][-+0-9]*)(?:\s+#.*)?$/.test(style)) {
      throw new Error(`${WORKFLOW}:${i + 1}: unsupported run value style ${JSON.stringify(style)} — add block-scalar support or fix the workflow`);
    }
    const body = [];
    let j = i + 1;
    for (; j < lines.length; j++) {
      const line = lines[j];
      if (line.trim() === '') { body.push(''); continue; }
      const lead = line.match(/^ */)[0].length;
      if (lead <= indent) break;
      body.push(line.slice(indent + 2)); // strip the block-scalar indent
    }
    while (body.length && body.at(-1) === '') body.pop();
    blocks.push({ line: i + 1, style, script: body.join('\n') });
  }
  return blocks;
}

function bashSyntaxOk(script) {
  const r = spawnSync('bash', ['-n'], { input: script, encoding: 'utf8' });
  assert.ok(!r.error, `bash -n failed to spawn: ${r.error}`);
  return r.status === 0 ? null : r.stderr;
}

test('bash is available on PATH', () => {
  const r = spawnSync('bash', ['--version'], { encoding: 'utf8' });
  assert.equal(r.status, 0, 'Git Bash required for `bash -n` syntax checks');
});

test('coverage: every run key extracted and syntax-checked, fail closed', () => {
  const all = runBlocks(source);
  // Literal-key recount against a second independent regex, so neither the
  // extractor nor the count itself can silently drop a run key.
  const keys = [...source.matchAll(/^ *[- ]? ?run:/gm)].length;
  assert.equal(all.length, keys, 'extractor lost a `run:` key');
  assert.equal(all.length, 4, `${WORKFLOW}: expected exactly 4 run blocks`);
  for (const b of all) {
    assert.ok(b.script.trim().length > 0, `run block at ${WORKFLOW}:${b.line} is empty`);
    const err = bashSyntaxOk(b.script);
    assert.equal(err, null, `bash -n rejected run block at ${WORKFLOW}:${b.line}:\n${err}`);
  }
  // Fail closed: a non-block-scalar run key must make the test throw.
  assert.throws(() => runBlocks('steps:\n  - run: echo hi\n'), /unsupported run value style/);
});

test('triggers: push p660-* branches and workflow_dispatch', () => {
  assert.match(source, /^on:\n(?:  .*\n)*  workflow_dispatch:\n/m);
  assert.match(source, /^on:\n(?:  .*\n)*  push:\n    branches: \['p660-\*'\]\n/m);
});

test('negative control: dropping `; fi` from the actual OSREL line is rejected', () => {
  const collect = runBlocks(source).find((b) => b.script.includes('OSREL='));
  assert.ok(collect, 'actual OSREL line must exist in a run block');
  const osrelLine = collect.script.split('\n').find((l) => l.includes('OSREL='));
  assert.match(osrelLine, /; fi \)/, 'workflow OSREL line must currently end its if with `; fi`');
  const mutated = collect.script.replace(/; fi \)/, ' )');
  assert.notEqual(mutated, collect.script, 'mutation must change the script');
  assert.doesNotMatch(mutated.split('\n').find((l) => l.includes('OSREL=')), /; fi/, 'mutation must have removed `; fi` from the OSREL line');
  const err = bashSyntaxOk(mutated);
  assert.ok(err !== null, 'negative control must FAIL: OSREL line without `; fi` is a syntax error');
});

test('residency absence contract: no page attribution / residency collection', () => {
  // Prereg (P660_IDLE_RETENTION.md): decisions rest on RSS + wall clock;
  // page-level attribution deferred, no residency classification collected,
  // residency never inferred from capacity. The workflow must not collect
  // it and no residency/page-attribution output may be committed.
  const modes = new Set();
  for (const b of runBlocks(source)) {
    assert.doesNotMatch(b.script, /residen|attribut/i, `run block at ${WORKFLOW}:${b.line} mentions residency/attribution`);
    for (const m of b.script.matchAll(/--mode (\S+)/g)) modes.add(m[1]);
  }
  assert.ok([...modes].every((mo) => ['timed', 'diagnostic'].includes(mo)), 'only prereg modes timed/diagnostic may be collected');
  // Old residency/page-attribution files must not exist in docs/perf and
  // must not be git-tracked.
  const stale = readdirSync(new URL('../docs/perf', import.meta.url), { withFileTypes: true })
    .map((e) => e.name).filter((n) => /p660.*(residen|page|attribut)/i.test(n));
  assert.deepEqual(stale, [], 'residency/page-attribution files must not exist in docs/perf');
  const tracked = spawnSync('git', ['ls-files', 'docs/perf'], { encoding: 'utf8' });
  assert.equal(tracked.status, 0, 'read-only git ls-files must succeed');
  const staleTracked = tracked.stdout.split('\n').filter((p) => p && /p660.*(residen|page|attribut)/i.test(p));
  assert.deepEqual(staleTracked, [], 'residency/page-attribution files must not be git-tracked');
  assert.ok(!existsSync(new URL('../docs/perf/_raw_p660_idle.log', import.meta.url)) ||
    !tracked.stdout.split('\n').includes('docs/perf/_raw_p660_idle.log'), 'scratch raw log must not become a committed residency artifact');
});
