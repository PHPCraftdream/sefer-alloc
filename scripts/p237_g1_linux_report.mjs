// Task #237: derives the Linux G1 judge picture and the page-fault / CPU attribution tables from committed raw data.
// Never launches a benchmark.
// Usage: node scripts/p237_g1_linux_report.mjs            (regenerate the CSVs and the report's generated blocks)
//        node scripts/p237_g1_linux_report.mjs --check    (fail if committed outputs differ from regeneration)
//        node scripts/p237_g1_linux_report.mjs --reduce <artifact-dir> <machine-judge.txt> <machine-profile.txt>
//            (maintainer step: reduce the downloaded g1-fault-profile artifact into the committed JSON)
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const JUDGE_RAW = 'P237_g1_judge_linux_46350527911_raw.jsonl.gz';
const REDUCED = 'P237_g1_fault_profile_46355520419_reduced.json';
const REPORT = 'P237_G1_LINUX_ATTRIBUTION.md';
const CSV_JUDGE = 'P237_G1_LINUX_ATTRIBUTION_summary.csv';
const CSV_FAULTS = 'P237_G1_LINUX_FAULT_ATTRIBUTION_summary.csv';
const SCEN = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase'];
const JUDGE_SCEN = [...SCEN.slice(0, 4), 'large', ...SCEN.slice(4)];
const GROWTH = ['grow64', 'grow1k', 'growmix', 'regrow'];
const ARMS = ['sefer', 'mi'];
const assert = (ok, message) => { if (!ok) throw new Error(`p237_g1_linux_report: ${message}`); };
const fmt = (n, d = 0) => n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const median = (xs) => { const s = [...xs].sort((a, b) => a - b); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const pct = (num, den) => `${(100 * num / den).toFixed(1)}% (${fmt(num)} of ${fmt(den)})`;

// ---------------------------------------------------------------- maintainer step: reduce the artifact
const sha = (buf) => createHash('sha256').update(buf).digest('hex');
const vmstat = (path) => Object.fromEntries(readFileSync(path, 'utf8').split('\n').map((l) => l.trim().split(/\s+/)).filter((f) => f.length === 2).map(([k, v]) => [k, Number(v)]));

function faultSamples(path) {
  const out = [];
  let cur = null;
  for (const line of gunzipSync(readFileSync(path)).toString('utf8').split('\n')) {
    if (line === '') { if (cur) out.push(cur); cur = null; } else if (line.startsWith('\t')) {
      const t = line.trim(); const sp = t.indexOf(' ');
      cur?.chain.push({ ip: t.slice(0, sp), sym: t.slice(sp + 1) });
    } else { const f = line.trim().split(/\s+/); cur = { addr: BigInt(`0x${f[1]}`), chain: [] }; }
  }
  if (cur) out.push(cur);
  return out;
}
function classify(s) {
  const first = s.chain[0]; const names = s.chain.map((c) => c.sym); const fs = first?.sym ?? '';
  if (first?.ip.startsWith('ffff')) return 'kernel';
  if (names.some((n) => /ClassLeaves.*promote|next_leaf_slot/.test(n))) return 'sidecar';
  if (/Run>::alloc|^write<u8>/.test(fs)) return 'user_write';
  if (/^write<\*mut u8>|^write<\(\*mut u8, usize\)>|^push/.test(fs)) return 'harness_vec';
  if (names.some((n) => /a_realloc|realloc/.test(n))) return 'realloc';
  if (names.some((n) => /^_?mi_/.test(n))) return 'mimalloc';
  if (names.some((n) => /sefer_|AllocCore|HeapCore/.test(n))) return 'sefer_other';
  return 'other';
}
function faultsOf(path) {
  const samples = faultSamples(path); const classes = {}; const regions = new Map();
  for (const s of samples) {
    const k = classify(s); classes[k] = (classes[k] ?? 0) + 1;
    if (k === 'user_write') { const r = (s.addr / (2n ** 21n)).toString(); regions.set(r, (regions.get(r) ?? 0) + 1); }
  }
  const counts = [...regions.values()];
  return {
    samples: samples.length,
    classes: Object.fromEntries(Object.entries(classes).sort()),
    user_write_regions: {
      total: counts.length, one_fault: counts.filter((c) => c === 1).length,
      many_faults: counts.filter((c) => c > 1).length, faults_in_many: counts.filter((c) => c > 1).reduce((a, b) => a + b, 0),
    },
  };
}
function straceCalls(path) {
  const calls = {};
  for (const l of readFileSync(path, 'utf8').split('\n')) {
    const f = l.trim().split(/\s+/);
    if (f.length >= 5 && /^[\d.]+$/.test(f[0]) && /^\d+$/.test(f[3])) calls[f[f.length - 1]] = Number(f[3]);
  }
  return calls;
}
function memoryCalls(path) {
  const keys = {};
  for (const l of readFileSync(path, 'utf8').split('\n')) {
    const m = /^\d+\s+(brk|mmap|munmap|madvise)\((.*?)\)\s+=/.exec(l);
    if (!m) continue;
    const a = m[2].split(', ');
    const key = m[1] === 'mmap' ? `mmap len=${a[1]} ${a[3]}` : m[1] === 'munmap' ? `munmap len=${a[1]}` : m[1] === 'madvise' ? `madvise len=${a[1]} ${a[2]}` : 'brk';
    keys[key] = (keys[key] ?? 0) + 1;
  }
  return Object.fromEntries(Object.entries(keys).filter(([, v]) => v >= 8).sort((x, y) => y[1] - x[1] || x[0].localeCompare(y[0])));
}
function cpuOf(base) {
  const text = readFileSync(`${base}.cpu.txt`, 'utf8');
  const eventNs = Number(/Event count \(approx\.\): (\d+)/.exec(text)[1]);
  const samples = Number(/\((\d+) samples\)/.exec(readFileSync(`${base}.cpu.err.txt`, 'utf8'))[1]);
  const top = text.split('\n').map((l) => /^\s+(\d+\.\d+)%\s+\[(.)\]\s+(.+?)\s*$/.exec(l)).filter(Boolean).slice(0, 10).map((m) => ({ pct: Number(m[1]), kind: m[2], sym: m[3] }));
  const dso = readFileSync(`${base}.cpu.dso.txt`, 'utf8').split('\n').map((l) => /^\s+(\d+\.\d+)%\s+(\S.*?)\s*$/.exec(l)).filter(Boolean).slice(0, 4).map((m) => ({ pct: Number(m[1]), name: m[2] }));
  return { samples, event_ns: eventNs, top, dso };
}
function reduce(dir, machineJudge, machineProfile) {
  const inputs = {};
  for (const f of readdirSync(dir).sort()) inputs[f] = sha(readFileSync(`${dir}/${f}`));
  const scenarios = {};
  for (const sc of SCEN) {
    scenarios[sc] = {};
    for (const arm of ARMS) {
      const base = `${dir}/${sc}-${arm}`;
      const b = vmstat(`${base}.vmstat.before.txt`); const a = vmstat(`${base}.vmstat.after.txt`);
      const d = (k) => (a[k] ?? 0) - (b[k] ?? 0);
      const stat = /(\d+)\s+page-faults/.exec(readFileSync(`${base}.perfstat.txt`, 'utf8'));
      const rec = {
        run: JSON.parse(readFileSync(`${base}.stdout.txt`, 'utf8')),
        perf_stat_faults: Number(stat[1]),
        perf_record_samples: Number(/\((\d+) samples\)/.exec(readFileSync(`${base}.perf.err.txt`, 'utf8'))[1]),
        vmstat_delta: Object.fromEntries(['pgfault', 'thp_fault_alloc', 'thp_fault_fallback', 'thp_split_pmd'].map((k) => [k, d(k)])),
        strace_calls: straceCalls(`${base}.strace.txt`),
        memory_calls: memoryCalls(`${base}.stack.txt`),
        faults: faultsOf(`${base}.faults.txt.gz`),
        cpu: cpuOf(base),
      };
      assert(rec.faults.samples === rec.perf_record_samples, `${sc} ${arm}: parsed ${rec.faults.samples} fault samples, perf recorded ${rec.perf_record_samples}`);
      scenarios[sc][arm] = rec;
    }
  }
  const clean = (p) => readFileSync(p, 'utf8').split('\n').filter((l) => l.trim() && !/CARGO_TERM_COLOR/.test(l));
  const out = { judge_run: 46350527911, judge_head: '093c922b7ca0af7852c77e6542e80e4f1b60e981', profile_run: 46355520419, profile_head: 'e7695b64a5f6aa5e2a6499a8cac35db5ae010301', machine_judge: clean(machineJudge), machine_profile: clean(machineProfile), input_sha256: inputs, scenarios };
  writeFileSync(new URL(REDUCED, perf), `${JSON.stringify(out, null, 1)}\n`);
  console.log(`[p237_g1_linux_report] wrote ${REDUCED} from ${Object.keys(inputs).length} artifact files`);
}

const ri = process.argv.indexOf('--reduce');
if (ri > 0) { reduce(process.argv[ri + 1], process.argv[ri + 2], process.argv[ri + 3]); process.exit(0); }

// ---------------------------------------------------------------- derive the report from the committed data
const rows = gunzipSync(readFileSync(new URL(JUDGE_RAW, perf))).toString('utf8').split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l));
assert(rows.length === 196, `expected 196 judge rows, got ${rows.length}`);
const R = JSON.parse(readFileSync(new URL(REDUCED, perf), 'utf8'));
const by = (sc, arm) => rows.filter((r) => r.scenario === sc && r.arm === arm);
const J = {};
for (const sc of JUDGE_SCEN) {
  J[sc] = {};
  for (const arm of ARMS) {
    const g = by(sc, arm);
    assert(g.length === 14, `${sc} ${arm}: expected 14 runs, got ${g.length}`);
    assert(g.every((r) => r.seed === 1 && r.scale === 1 && r.ops === g[0].ops && r.checksum === g[0].checksum), `${sc} ${arm}: workload identity differs between runs`);
    J[sc][arm] = {
      ops: g[0].ops, ns: median(g.map((r) => r.ns_per_op)), user: median(g.map((r) => r.user_ms)), kernel: median(g.map((r) => r.kernel_ms)),
      faults: median(g.map((r) => r.faults)), peak: median(g.map((r) => r.peak_rss)), huge: median(g.map((r) => r.anon_huge_peak)),
    };
  }
  assert(by(sc, 'sefer')[0].checksum === by(sc, 'mi')[0].checksum, `${sc}: arms disagree on the workload checksum`);
}
const quantized = rows.every((r) => r.user_ms % 10 === 0 && r.kernel_ms % 10 === 0);
assert(quantized, 'user_ms / kernel_ms are expected to be multiples of 10');
const MiB = 1048576;
const gap = (sc) => {
  const s = J[sc].sefer; const m = J[sc].mi;
  const total = (s.ns - m.ns) * s.ops / 1e6;
  return { total, user: s.user - m.user, kernel: s.kernel - m.kernel, faults: s.faults - m.faults, ratio: s.ns / m.ns, rss: s.peak / m.peak };
};

const judgeTable = [
  '| scenario | sefer / mimalloc time (ratio of medians) | sefer ns/op | mi ns/op | sefer / mi peak RSS | sefer faults | mi faults |', '|---|---:|---:|---:|---:|---:|---:|',
  ...JUDGE_SCEN.map((sc) => { const g = gap(sc); const s = J[sc].sefer; const m = J[sc].mi; return `| ${sc} | ${g.ratio.toFixed(3)} | ${fmt(s.ns, 2)} | ${fmt(m.ns, 2)} | ${g.rss.toFixed(2)} | ${fmt(s.faults)} | ${fmt(m.faults)} |`; }),
].join('\n');
const gapTable = [
  '| scenario | time gap, sefer minus mi (ms) | user gap (ms) | kernel gap (ms) | extra faults | kernel ms per 1000 extra faults |', '|---|---:|---:|---:|---:|---:|',
  ...JUDGE_SCEN.map((sc) => { const g = gap(sc); return `| ${sc} | ${fmt(g.total, 1)} | ${fmt(g.user)} | ${fmt(g.kernel)} | ${fmt(g.faults)} | ${g.faults > 0 && g.kernel > 0 ? ((1000 * g.kernel) / g.faults).toFixed(2) : 'n/a'} |`; }),
].join('\n');

// fault attribution on the growth scenarios (profile run)
const F = {};
for (const sc of SCEN) {
  F[sc] = {};
  for (const arm of ARMS) {
    const r = R.scenarios[sc][arm]; const c = r.faults.classes;
    assert(Math.abs(r.perf_stat_faults - r.run.faults) <= Math.max(0.06 * r.run.faults, 60), `${sc} ${arm}: perf stat and the judge's own fault count differ by more than 6% and 60 faults`);
    assert(r.vmstat_delta.thp_fault_fallback === 0, `${sc} ${arm}: THP fallbacks are expected to be 0; update the report text`);
    F[sc][arm] = { total: r.perf_stat_faults, sidecar: c.sidecar ?? 0, userWrite: c.user_write ?? 0, unhinted: r.faults.user_write_regions.faults_in_many, thp: r.vmstat_delta.thp_fault_alloc, rec: r };
  }
}
const faultRows = GROWTH.map((sc) => {
  const s = F[sc].sefer; const m = F[sc].mi; const extra = s.total - m.total; const explained = s.sidecar + s.unhinted;
  assert(m.sidecar === 0 && m.unhinted === 0, `${sc}: mimalloc is expected to have neither sidecar nor 4 KiB user-write faults`);
  assert(explained >= 0.9 * extra && explained <= 1.05 * extra, `${sc}: sidecar plus unhinted faults (${explained}) explain ${(100 * explained / extra).toFixed(1)}% of the ${extra} extra faults`);
  return { sc, s, m, extra, explained };
});
const faultTable = [
  '| scenario | sefer faults | mi faults | extra faults (sefer minus mi) | in the sidecar leaf allocation | at 4 KiB in regions never hinted | sidecar + unhinted as a share of extra | huge-page faults sefer / mi |', '|---|---:|---:|---:|---:|---:|---|---:|',
  ...faultRows.map((x) => `| ${x.sc} | ${fmt(x.s.total)} | ${fmt(x.m.total)} | ${fmt(x.extra)} | ${fmt(x.s.sidecar)} | ${fmt(x.s.unhinted)} | ${pct(x.explained, x.extra)} | ${x.s.thp} / ${x.m.thp} |`),
].join('\n');
const classTable = [
  '| scenario, arm | fault samples | sidecar chain | first write to a block | harness vector | realloc copy | allocator other | kernel | other |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|',
  ...SCEN.flatMap((sc) => ARMS.map((arm) => { const c = F[sc][arm].rec.faults.classes; const o = (k) => fmt(c[k] ?? 0); const alloc = (c.sefer_other ?? 0) + (c.mimalloc ?? 0); return `| ${sc}, ${arm} | ${fmt(F[sc][arm].rec.faults.samples)} | ${o('sidecar')} | ${o('user_write')} | ${o('harness_vec')} | ${o('realloc')} | ${fmt(alloc)} | ${o('kernel')} | ${o('other')} |`; })),
].join('\n');
const regionTable = [
  '| scenario, arm | 2 MiB regions with a first-write fault | regions with exactly 1 fault (huge-page fault) | regions with more than 1 (4 KiB faults) | faults in those regions |', '|---|---:|---:|---:|---:|',
  ...SCEN.flatMap((sc) => ARMS.map((arm) => { const g = F[sc][arm].rec.faults.user_write_regions; return `| ${sc}, ${arm} | ${fmt(g.total)} | ${fmt(g.one_fault)} | ${fmt(g.many_faults)} | ${fmt(g.faults_in_many)} |`; })),
].join('\n');

const g1k = F.grow1k.sefer.rec; const g1kMi = F.grow1k.mi.rec;
const call = (rec, k) => rec.strace_calls[k] ?? 0;
const memKey = (rec, k) => rec.memory_calls[k] ?? 0;
const syscallTable = [
  '| scenario, arm | mmap | munmap | brk | madvise |', '|---|---:|---:|---:|---:|',
  ...SCEN.flatMap((sc) => ARMS.map((arm) => { const r = F[sc][arm].rec; return `| ${sc}, ${arm} | ${fmt(call(r, 'mmap'))} | ${fmt(call(r, 'munmap'))} | ${fmt(call(r, 'brk'))} | ${fmt(call(r, 'madvise'))} |`; })),
].join('\n');
const hugeHinted = memKey(g1k, 'madvise len=4194304 MADV_HUGEPAGE');
const maps8 = memKey(g1k, 'mmap len=8388608 MAP_PRIVATE|MAP_ANONYMOUS');
assert(hugeHinted > 0 && maps8 > hugeHinted, 'grow1k sefer: expected 4 MiB huge-page hints on fewer segments than 8 MiB mappings');
const hintTable = [
  `| grow1k, sefer | count |`, '|---|---:|',
  `| mmap of 8 MiB (twice the 4 MiB segment size) | ${fmt(maps8)} |`,
  `| madvise(4 MiB, MADV_HUGEPAGE) | ${fmt(hugeHinted)} |`,
  `| 8 MiB mappings not followed by a huge-page hint | ${fmt(maps8 - hugeHinted)} |`,
  `| 2 MiB regions at 4 KiB in the first-write class | ${fmt(F.grow1k.sefer.rec.faults.user_write_regions.many_faults)} |`,
  `| brk calls (sefer / mi) | ${fmt(call(g1k, 'brk'))} / ${fmt(call(g1kMi, 'brk'))} |`,
].join('\n');
assert((maps8 - hugeHinted) * 2 === F.grow1k.sefer.rec.faults.user_write_regions.many_faults, 'unhinted segments times two regions must equal the 4 KiB regions');

const cpuTables = SCEN.map((sc) => {
  const lines = [`**${sc}**`, '', '| rank | sefer: self share, symbol | mi: self share, symbol |', '|---:|---|---|'];
  const s = F[sc].sefer.rec.cpu; const m = F[sc].mi.rec.cpu;
  for (let i = 0; i < 8; i += 1) {
    const cell = (x) => (x.top[i] ? `${x.top[i].pct.toFixed(2)}% [${x.top[i].kind}] \`${x.top[i].sym.replace(/\|/g, '\\|')}\`` : '');
    lines.push(`| ${i + 1} | ${cell(s)} | ${cell(m)} |`);
  }
  lines.push('', `CPU samples (sefer / mi): ${fmt(s.samples)} / ${fmt(m.samples)}; sampled CPU time ${fmt(s.event_ns / 1e6)} ms / ${fmt(m.event_ns / 1e6)} ms; kernel share ${(s.dso.find((d) => /kernel/.test(d.name))?.pct ?? 0).toFixed(1)}% / ${(m.dso.find((d) => /kernel/.test(d.name))?.pct ?? 0).toFixed(1)}%.`);
  return lines.join('\n');
}).join('\n\n');

const slower = JUDGE_SCEN.filter((sc) => gap(sc).total > 0);
assert(slower.length === 6 && !slower.includes('large'), 'the set of scenarios where sefer is slower changed; update the report text');
assert(SCEN.every((sc) => F[sc].sefer.rec.vmstat_delta.thp_split_pmd === 0), 'sefer huge-page splits are expected to be 0; update the report text');
// claims the prose relies on; a changed data set that breaks one must change the text
assert(GROWTH.every((sc) => gap(sc).rss > 1) && ['large', 'wild', 'phase'].every((sc) => gap(sc).rss < 1), 'RSS direction per scenario changed');
assert(GROWTH.every((sc) => { const x = (1000 * gap(sc).kernel) / gap(sc).faults; return x >= 1 && x <= 3; }), 'kernel ms per 1000 extra faults left [1, 3] in a growth scenario');
assert(GROWTH.every((sc) => { const c = F[sc].sefer.rec.faults.classes; return Object.entries(c).sort((a, b) => b[1] - a[1]).slice(0, 2).some(([k]) => k === 'sidecar'); }), 'the sidecar class is not among the two largest in a growth scenario');
assert(Math.abs(F.grow64.sefer.sidecar - F.grow1k.sefer.sidecar) <= 0.02 * F.grow1k.sefer.sidecar, 'sidecar faults differ between grow64 and grow1k by more than 2%');
const unh = GROWTH.map((sc) => F[sc].sefer.unhinted);
assert(Math.max(...unh) - Math.min(...unh) <= 0.01 * Math.max(...unh), '4 KiB first-write faults differ by more than 1% between growth scenarios');
assert(call(g1k, 'brk') >= 100 && call(g1kMi, 'brk') <= 10, 'brk counts of grow1k changed');
const kibPerBrk = (F.grow1k.sefer.sidecar * 4) / call(g1k, 'brk');
assert(kibPerBrk >= 100 && kibPerBrk <= 200, `sidecar KiB per brk call is ${kibPerBrk.toFixed(0)}, outside 100..200`);
for (const sc of ['wild', 'phase']) {
  const r = F[sc].sefer.rec; const c = r.faults.classes;
  assert(((c.user_write ?? 0) + (c.realloc ?? 0)) >= 0.7 * r.faults.samples, `${sc}: first-write plus realloc faults are under 70% of sefer's samples`);
  assert(r.faults.user_write_regions.many_faults >= 0.8 * r.faults.user_write_regions.total, `${sc}: fewer than 80% of first-write regions are at 4 KiB`);
}
for (const sc of GROWTH) {
  const s = F[sc].sefer.rec.cpu.top[0]; const m = F[sc].mi.rec.cpu.top[0];
  assert(s.sym === 'kernel_init_pages' && m.sym === 'kernel_init_pages' && m.pct >= s.pct, `${sc}: kernel_init_pages is expected to lead both profiles, larger for mimalloc`);
}
assert(F.grow64.sefer.rec.cpu.top.some((t) => /find_segment_with_free_impl/.test(t.sym)) && !F.grow64.mi.rec.cpu.top.some((t) => /find_segment/.test(t.sym)), 'grow64 find_segment_with_free_impl lead changed');
assert(F.growmix.sefer.rec.cpu.top.some((t) => /flush_class_internal/.test(t.sym)), 'growmix flush_class_internal lead changed');
assert(F.regrow.sefer.rec.cpu.top.some((t) => /try_drain_freelist_batch/.test(t.sym)), 'regrow try_drain_freelist_batch lead changed');
const wild = F.wild.sefer.rec.cpu;
const laneSamples = wild.top.filter((t) => /lane_miss|lane_second_chance/.test(t.sym));
assert(laneSamples.length === 2, 'wild sefer: lane_miss and lane_second_chance are expected in the top symbols; update the report text');
const lanePct = laneSamples.reduce((a, t) => a + t.pct, 0);
const miFree = F.wild.mi.rec.cpu.top.find((t) => /^mi_free$/.test(t.sym));
const headline = [
  `1. Judge run \`${R.judge_run}\` (\`main\` at \`${R.judge_head.slice(0, 8)}\`, 14 runs per arm and scenario, scale 1, seed 1): the sefer / mimalloc time ratio of medians is ${JUDGE_SCEN.map((sc) => `${sc} ${gap(sc).ratio.toFixed(3)}`).join(', ')}.`,
  `2. Of the scenarios where sefer is slower, the kernel part of the gap is larger than the user part in ${slower.filter((sc) => gap(sc).kernel > gap(sc).user).join(', ')} and the user part is larger in ${slower.filter((sc) => gap(sc).user > gap(sc).kernel).join(', ')} (medians; user and kernel time have 10 ms granularity; \`large\` is the one scenario where sefer is faster).`,
  `3. In the four growth scenarios two mechanisms account for ${faultRows.map((x) => `${(100 * x.explained / x.extra).toFixed(1)}%`).join(', ')} of sefer's extra page faults (order ${GROWTH.join(', ')}; numerator: sidecar-chain plus 4 KiB first-write faults, denominator: sefer minus mimalloc faults).`,
  `4. In the growth scenarios the two arms take huge-page faults in numbers that differ by at most ${Math.max(...GROWTH.map((sc) => Math.abs(F[sc].sefer.thp - F[sc].mi.thp)))} per scenario, and no run of either arm has a huge-page fallback or a split of sefer's memory; the extra faults are not the kernel failing to hand out huge pages.`,
  `5. In \`wild\`, \`dealloc_fast::lane_miss\` and \`lane_second_chance\` hold ${lanePct.toFixed(1)}% of sefer's CPU samples (numerator: their two self shares, denominator: all samples of the arm) against ${miFree ? miFree.pct.toFixed(1) : 'n/a'}% for mimalloc's \`mi_free\`.`,
].join('\n');

const machine = [`Judge run \`${R.judge_run}\`:`, '', '```text', ...R.machine_judge, '```', '', `Profile run \`${R.profile_run}\` (workflow branch head \`${R.profile_head.slice(0, 8)}\`):`, '', '```text', ...R.machine_profile, '```'].join('\n');
assert(R.machine_judge.some((l) => /model name/.test(l)) && R.machine_profile.some((l) => /model name/.test(l)), 'machine records lack a CPU model');

const csvJudge = ['scenario,arm,runs,ns_per_op_median,user_ms_median,kernel_ms_median,faults_median,peak_rss_bytes_median,anon_huge_peak_bytes_median,ratio_sefer_over_mi_of_medians',
  ...JUDGE_SCEN.flatMap((sc) => ARMS.map((arm) => { const x = J[sc][arm]; return `${sc},${arm},14,${x.ns},${x.user},${x.kernel},${x.faults},${x.peak},${x.huge},${(J[sc].sefer.ns / J[sc].mi.ns).toFixed(4)}`; }))].join('\n') + '\n';
const csvFaults = ['scenario,arm,perf_stat_faults,fault_samples,sidecar,user_write,harness_vec,realloc,sefer_other,mimalloc,kernel,other,regions_first_write,regions_huge_fault,regions_4k,faults_in_4k_regions,thp_fault_alloc,thp_fault_fallback,mmap_calls,munmap_calls,brk_calls,madvise_calls',
  ...SCEN.flatMap((sc) => ARMS.map((arm) => { const r = F[sc][arm].rec; const c = r.faults.classes; const g = r.faults.user_write_regions; const o = (k) => c[k] ?? 0;
    return [sc, arm, r.perf_stat_faults, r.faults.samples, o('sidecar'), o('user_write'), o('harness_vec'), o('realloc'), o('sefer_other'), o('mimalloc'), o('kernel'), o('other'), g.total, g.one_fault, g.many_faults, g.faults_in_many, r.vmstat_delta.thp_fault_alloc, r.vmstat_delta.thp_fault_fallback, call(r, 'mmap'), call(r, 'munmap'), call(r, 'brk'), call(r, 'madvise')].join(','); }))].join('\n') + '\n';

const reportPath = new URL(REPORT, perf);
const block = (name, body) => `<!-- GENERATED:${name} -->\n${body}\n<!-- /GENERATED:${name} -->`;
const inject = (text, name, body) => {
  const re = new RegExp(`<!-- GENERATED:${name} -->[\\s\\S]*?<!-- /GENERATED:${name} -->`);
  assert(re.test(text), `report lacks the ${name} block markers`);
  return text.replace(re, () => block(name, body));
};
const blocks = { headline, judge: judgeTable, gap: gapTable, faults: faultTable, classes: classTable, regions: regionTable, syscalls: syscallTable, hints: hintTable, cpu: cpuTables, machine };
let want = readFileSync(reportPath, 'utf8');
for (const [name, body] of Object.entries(blocks)) want = inject(want, name, body);
if (process.argv.includes('--check')) {
  assert(readFileSync(reportPath, 'utf8') === want, 'report generated blocks are stale; run without --check');
  assert(readFileSync(new URL(CSV_JUDGE, perf), 'utf8') === csvJudge, 'judge summary CSV is stale; run without --check');
  assert(readFileSync(new URL(CSV_FAULTS, perf), 'utf8') === csvFaults, 'fault summary CSV is stale; run without --check');
  console.log('[p237_g1_linux_report] --check OK');
} else {
  writeFileSync(reportPath, want); writeFileSync(new URL(CSV_JUDGE, perf), csvJudge); writeFileSync(new URL(CSV_FAULTS, perf), csvFaults);
  console.log(`[p237_g1_linux_report] wrote report blocks and 2 CSVs; explained shares ${faultRows.map((x) => (x.explained / x.extra).toFixed(3)).join(' ')}`);
}
