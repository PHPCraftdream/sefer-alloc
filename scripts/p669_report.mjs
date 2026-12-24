// P669: the longest single call. Builds docs/perf/P669_LONGEST_CALL{.md,_summary.csv}
// from docs/perf/_raw_p669_<state>.log (`--extract <state> <run> <job-log>...` writes one).
import { readFileSync, writeFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';

const DIR = 'docs/perf';
const STATES = [
  ['base', 'before'],
  ['ingress', 'one useful segment per miss'],
  ['decay', 'and decay in slices'],
];
const raw = (state) => `${DIR}/_raw_p669_${state}.log`;

if (process.argv[2] === '--extract') {
  const [state, run, ...logs] = process.argv.slice(3);
  const out = [`# run ${run}, one block per job`];
  for (const log of logs) {
    out.push(`# job ${/(\d+)\.log$/.exec(log)[1]}`);
    for (const line of readFileSync(log, 'utf8').split(/\r?\n/)) {
      const text = line.replace(/^\S+Z /, '');
      if (/^(Model name:|\d+th Gen Intel|Intel|INTEL|AMD)/.test(text)) out.push(`# cpu ${text.replace(/^Model name:\s*/, '').trim()}`);
      if (/^(P669|RP2) (Linux|Windows) \d /.test(text)) out.push(text);
      if (/^[0-9a-f]{40}$/.test(text)) out.push(`# commit ${text}`);
    }
  }
  writeFileSync(raw(state), `${out.join('\n')}\n`);
  process.exit(0);
}

const median = (v) => [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)];
const rows = [];
const hosts = [];
for (const [state] of STATES) {
  let host;
  for (const line of readFileSync(raw(state), 'utf8').split('\n')) {
    if (line.startsWith('# job ')) { host = { state, job: line.slice(6) }; hosts.push(host); }
    if (line.startsWith('# cpu ')) host.cpu = line.slice(6);
    const m = /^(P669|RP2) (\w+) (\d) (\S+) (.*)$/.exec(line);
    if (!m) continue;
    const [, kind, os, rep, arm, body] = m;
    host.os = os;
    const num = (name) => Number(new RegExp(`"${name}":"?(\\d+)`).exec(body)?.[1]);
    const cell = kind === 'P669'
      ? { mode: /"mode":"(\w+)"/.exec(body)[1], longest: num('longest_ns'), total: num('total_ns') }
      : { mode: `remote-${num('S')}`, longest: num('owner_phase_max_ns'), total: num('owner_phase_total_ns') };
    assert(cell.longest > 0 && cell.total >= cell.longest, line.slice(0, 200));
    rows.push({ state, os, job: host.job, cpu: host.cpu, rep: Number(rep), arm: arm === 'mi' ? 'mimalloc' : arm, ...cell });
  }
}

const MODES = ['large', 'pool', 'remote-4', 'remote-16', 'remote-64'];
const ARMS = ['production', 'production-fast', 'mimalloc'];
const csv = ['state,os,job,cpu,arm,mode,reps,median_longest_ns,max_longest_ns,median_total_ns'];
const perHost = [];
for (const h of hosts) for (const mode of MODES) for (const arm of ARMS) {
  const cells = rows.filter((r) => r.state === h.state && r.job === h.job && r.mode === mode && r.arm === arm);
  assert.equal(cells.length, 3, `${h.state} ${h.job} ${mode} ${arm}`);
  const r = { ...h, arm, mode, longest: median(cells.map((c) => c.longest)), max: Math.max(...cells.map((c) => c.longest)), total: median(cells.map((c) => c.total)) };
  perHost.push(r);
  csv.push([h.state, h.os, h.job, `"${h.cpu}"`, arm, mode, 3, r.longest, r.max, r.total].join(','));
}
writeFileSync(`${DIR}/P669_LONGEST_CALL_summary.csv`, `${csv.join('\n')}\n`);

const ms = (ns) => (ns / 1e6).toFixed(2);
const table = (os, field) => {
  const out = [`| scenario | arm | ${STATES.map(([, t]) => t).join(' | ')} |`, `|---|---|${STATES.map(() => '--:|').join('')}`];
  for (const mode of MODES) for (const arm of ARMS) {
    const cells = STATES.map(([state]) => {
      const v = perHost.filter((r) => r.state === state && r.os === os && r.mode === mode && r.arm === arm).map((r) => r[field]);
      assert(v.length > 0);
      return `${ms(Math.min(...v))}–${ms(Math.max(...v))}`;
    });
    out.push(`| ${mode} | ${arm} | ${cells.join(' | ')} |`);
  }
  return out.join('\n');
};
const template = readFileSync(`${DIR}/P669_LONGEST_CALL.md`, 'utf8');
const parts = {
  'linux-longest': table('Linux', 'longest'), 'windows-longest': table('Windows', 'longest'),
  'linux-total': table('Linux', 'total'), 'windows-total': table('Windows', 'total'),
  hosts: hosts.map((h) => `- ${h.state}: ${h.os}, ${h.cpu}, job ${h.job}`).join('\n'),
};
let text = template;
for (const [name, body] of Object.entries(parts)) {
  const re = new RegExp(`(<!-- ${name} -->\\n)[\\s\\S]*?(<!-- /${name} -->)`);
  assert(re.test(text), name);
  text = text.replace(re, `$1${body}\n$2`);
}
if (process.argv[2] === '--check') { assert.equal(text, template, 'the report is stale'); console.log('p669: up to date'); }
else writeFileSync(`${DIR}/P669_LONGEST_CALL.md`, text);
