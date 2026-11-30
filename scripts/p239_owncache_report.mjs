// Task #229: derives the own_cache-size (free-path tier-1) paired-rotation result on a hosted Linux runner from the committed raw data
// of the g1-owncache-paired workflow. Never launches a benchmark.
// Usage: node scripts/p239_owncache_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p239_owncache_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const RUN = '46367808192';
const P = `P239_g1_owncache_paired_${RUN}`;
const RAW = `${P}_raw.jsonl.gz`;
const EVID = `${P}_evidence.jsonl.gz`;
const MACHINE = `${P}_machine.txt`;
const BINS = `${P}_bin.sha256`;
const SIZES = `${P}_sizes.txt`;
const REPORT = 'P239_G1_OWNCACHE_SIZE_LINUX.md';
const CSV = 'P239_G1_OWNCACHE_SIZE_LINUX_summary.csv';
const SC = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase'];
const LABELS = ['o16', 'o32', 'o64', 'ctl', 'mi'];
const REPS = 9;
const assert = (ok, message) => { if (!ok) throw new Error(`p239_owncache_report: ${message}`); };
const fmt = (n, d = 0) => n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const median = (xs) => { const s = [...xs].sort((a, b) => a - b); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const MiB = 1048576;
const jsonl = (text) => text.split('\n').filter((l) => l.startsWith('{')).map((l) => JSON.parse(l));
const gz = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');

const raw = jsonl(gz(RAW));
const ev = jsonl(gz(EVID));
assert(raw.length === SC.length * LABELS.length * REPS, `expected ${SC.length * LABELS.length * REPS} rotation rows, got ${raw.length}`);
assert(ev.length === SC.length * 3, `expected ${SC.length * 3} evidence rows, got ${ev.length}`);
const sizeLines = readFileSync(new URL(SIZES, perf), 'utf8').split('\n').filter((l) => l.trim());
assert(sizeLines.length === 3 && [16, 32, 64].every((n, i) => sizeLines[i].endsWith(`OWN_CACHE_SIZE: usize = ${n};`)), 'the rewritten constant lines do not show sizes 16, 32, 64');
const cell = (sc, l) => raw.filter((r) => r.scenario === sc && r.label === l);
for (const sc of SC) {
  const ck = cell(sc, 'mi')[0].checksum;
  for (const l of LABELS) {
    const c = cell(sc, l);
    assert(c.length === REPS && new Set(c.map((r) => r.rep)).size === REPS, `${sc} ${l}: expected ${REPS} distinct repetitions`);
    assert(c.every((r) => r.checksum === ck && r.seed === 1 && r.scale === 1 && r.ops === c[0].ops), `${sc} ${l}: workload identity differs`);
    assert(c.every((r) => r.arm === (l === 'mi' ? 'mi' : 'sefer')), `${sc} ${l}: arm does not follow the label`);
  }
}
assert(raw.every((r) => r.user_ms % 10 === 0 && r.kernel_ms % 10 === 0), 'user_ms and kernel_ms are expected to be multiples of 10');

const S = {};
for (const sc of SC) {
  S[sc] = {};
  const base = cell(sc, 'o16');
  const mi = median(cell(sc, 'mi').map((r) => r.ns_per_op));
  for (const l of LABELS) {
    const c = cell(sc, l);
    const ratios = c.map((r) => r.ns_per_op / base.find((b) => b.rep === r.rep).ns_per_op);
    S[sc][l] = {
      ns: median(c.map((r) => r.ns_per_op)), ratio: median(ratios), rmin: Math.min(...ratios), rmax: Math.max(...ratios), faster: ratios.filter((x) => x < 1).length,
      vsMi: median(c.map((r) => r.ns_per_op)) / mi, user: median(c.map((r) => r.user_ms)), kernel: median(c.map((r) => r.kernel_ms)), peak: median(c.map((r) => r.rss ?? r.peak_rss)),
    };
  }
}
const E = {};
for (const e of ev) { (E[e.scenario] ??= {})[e.label] = e; }
for (const sc of SC) assert(['o16', 'o32', 'o64'].every((l) => E[sc][l]), `${sc}: evidence row missing`);
const share = (sc, l) => E[sc][l].tier1_misses / (E[sc][l].tier1_hits + E[sc][l].tier1_misses);

const timeTable = [
  '| scenario | arm | median ns/op | ratio to `o16` of the same repetition (median; min to max) | faster than `o16` in | ns/op over mimalloc | user ms | kernel ms | peak RSS MiB |', '|---|---|---:|---|---:|---:|---:|---:|---:|',
  ...SC.flatMap((sc) => LABELS.map((l) => { const x = S[sc][l]; return `| ${sc} | ${l} | ${fmt(x.ns, 2)} | ${x.ratio.toFixed(3)} (${x.rmin.toFixed(2)} to ${x.rmax.toFixed(2)}) | ${x.faster} of ${REPS} | ${x.vsMi.toFixed(3)} | ${fmt(x.user)} | ${fmt(x.kernel)} | ${fmt(x.peak / MiB)} |`; })),
].join('\n');
const tierTable = [
  '| scenario | size | tier-1 hits (memo and `own_cache`; includes the second chance) | of which lane second chance | tier-1 misses (fall to the hash table) | miss share (numerator: misses; denominator: hits plus misses) |', '|---|---:|---:|---:|---:|---|',
  ...SC.flatMap((sc) => ['o16', 'o32', 'o64'].map((l) => { const e = E[sc][l]; return `| ${sc} | ${l.slice(1)} | ${fmt(e.tier1_hits)} | ${fmt(e.lane_second_chance)} | ${fmt(e.tier1_misses)} | ${(100 * share(sc, l)).toFixed(1)}% (${fmt(e.tier1_misses)} of ${fmt(e.tier1_hits + e.tier1_misses)}) |`; })),
].join('\n');

// claims the prose relies on
assert(SC.every((sc) => Math.abs(S[sc].ctl.ratio - 1) <= 0.03), 'the control arm moved more than 3% from o16');
assert(S.wild.o32.ratio < 0.95 && S.wild.o64.ratio < 0.93 && S.wild.o32.faster >= 8 && S.wild.o64.faster >= 8, 'wild: o32 and o64 are expected to be clearly faster than o16');
assert(share('wild', 'o16') > share('wild', 'o32') && share('wild', 'o32') > share('wild', 'o64') && share('wild', 'o64') < 0.1, 'wild: tier-1 miss share is expected to fall with the size');
assert(['growmix', 'wild'].every((sc) => share(sc, 'o16') > share(sc, 'o32') && share(sc, 'o32') > share(sc, 'o64')), 'tier-1 miss share is expected to fall with the size in growmix and wild');
assert(S.growmix.o32.ratio >= 1 && S.growmix.o64.ratio >= 1, 'growmix: no time gain is expected from a larger cache');
assert(['grow64', 'grow1k', 'regrow', 'phase'].every((sc) => ['o32', 'o64'].every((l) => Math.abs(S[sc][l].ratio - 1) <= 0.03)), 'a scenario other than wild and growmix moved by more than 3%');
assert(SC.every((sc) => ['o32', 'o64'].every((l) => Math.abs(S[sc][l].peak - S[sc].o16.peak) <= 0.01 * S[sc].o16.peak)), 'peak RSS moved by more than 1% with the cache size');
assert(['grow64', 'grow1k', 'regrow', 'phase'].every((sc) => share(sc, 'o16') < 0.01 + (sc === 'phase' ? 0.01 : 0)), 'tier-1 miss shares of the other scenarios changed');

const w = (l) => S.wild[l];
const headline = [
  `1. Run \`${RUN}\` on the branch of the workflow's own fix (\`b8bf3628\`; the workflow file already existed on \`main\`), ${REPS} repetitions, 5 arms in a rotated order per scenario and repetition, one process per run. Cache sizes 16 (current), 32 and 64 entries; the control arm is the \`o16\` binary again.`,
  `2. \`wild\`: time ratio to \`o16\` of the same repetition, median: \`o32\` ${w('o32').ratio.toFixed(3)} (faster in ${w('o32').faster} of ${REPS}), \`o64\` ${w('o64').ratio.toFixed(3)} (faster in ${w('o64').faster} of ${REPS}), control ${w('ctl').ratio.toFixed(3)}. Time over mimalloc: \`o16\` ${w('o16').vsMi.toFixed(3)}, \`o32\` ${w('o32').vsMi.toFixed(3)}, \`o64\` ${w('o64').vsMi.toFixed(3)}.`,
  `3. Tier-1 miss share in \`wild\` (counters build): ${['o16', 'o32', 'o64'].map((l) => `${l.slice(1)} entries ${(100 * share('wild', l)).toFixed(1)}%`).join(', ')}; in \`growmix\`: ${['o16', 'o32', 'o64'].map((l) => `${l.slice(1)} entries ${(100 * share('growmix', l)).toFixed(1)}%`).join(', ')}.`,
  `4. \`growmix\` does not get faster although its miss share falls (ratio to \`o16\`: \`o32\` ${S.growmix.o32.ratio.toFixed(3)}, \`o64\` ${S.growmix.o64.ratio.toFixed(3)}, control ${S.growmix.ctl.ratio.toFixed(3)}); \`grow64\`, \`grow1k\`, \`regrow\` and \`phase\` stay within 3% of \`o16\` (asserted); peak RSS moves by less than 1% in every scenario (asserted).`,
  `5. No size closes the gap to mimalloc in any scenario (time over mimalloc of \`o64\`: ${SC.map((sc) => `${sc} ${S[sc].o64.vsMi.toFixed(2)}`).join(', ')}).`,
].join('\n');

const machine = ['```text', ...readFileSync(new URL(MACHINE, perf), 'utf8').split('\n').filter((l) => l.trim()), '```'].join('\n');
const bins = ['```text', ...readFileSync(new URL(BINS, perf), 'utf8').split('\n').filter((l) => l.trim()), '```'].join('\n');
const sizes = ['```text', ...sizeLines, '```'].join('\n');
const csv = ['scenario,arm,runs,ns_per_op_median,ratio_to_o16_median,ratio_min,ratio_max,faster_than_o16_reps,ns_over_mi,user_ms_median,kernel_ms_median,peak_rss_bytes_median',
  ...SC.flatMap((sc) => LABELS.map((l) => { const x = S[sc][l]; return [sc, l, REPS, x.ns, x.ratio.toFixed(4), x.rmin.toFixed(4), x.rmax.toFixed(4), x.faster, x.vsMi.toFixed(4), x.user, x.kernel, x.peak].join(','); }))].join('\n') + '\n';

const reportPath = new URL(REPORT, perf);
const block = (name, body) => `<!-- GENERATED:${name} -->\n${body}\n<!-- /GENERATED:${name} -->`;
const inject = (text, name, body) => {
  const re = new RegExp(`<!-- GENERATED:${name} -->[\\s\\S]*?<!-- /GENERATED:${name} -->`);
  assert(re.test(text), `report lacks the ${name} block markers`);
  return text.replace(re, () => block(name, body));
};
let want = readFileSync(reportPath, 'utf8');
for (const [name, b] of Object.entries({ headline, time: timeTable, tier1: tierTable, machine, bins, sizes })) want = inject(want, name, b);
if (process.argv.includes('--check')) {
  assert(readFileSync(reportPath, 'utf8') === want, 'report generated blocks are stale; run without --check');
  assert(readFileSync(new URL(CSV, perf), 'utf8') === csv, 'summary CSV is stale; run without --check');
  console.log('[p239_owncache_report] --check OK');
} else {
  writeFileSync(reportPath, want); writeFileSync(new URL(CSV, perf), csv);
  console.log(`[p239_owncache_report] wrote report blocks and CSV; wild ratios ${w('o32').ratio.toFixed(3)} ${w('o64').ratio.toFixed(3)}`);
}
