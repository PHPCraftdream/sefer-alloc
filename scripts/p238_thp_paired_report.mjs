// Task #238: derives the huge-page-threshold (TH-1) paired-rotation result on a hosted Linux runner from the committed raw
// data of the g1-thp-paired workflow. Never launches a benchmark.
// Usage: node scripts/p238_thp_paired_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p238_thp_paired_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const RUN = '46359562818';
const RAW = `P238_g1_thp_paired_${RUN}_raw.jsonl.gz`;
const EVID = `P238_g1_thp_paired_${RUN}_evidence.jsonl.gz`;
const MACHINE = `P238_g1_thp_paired_${RUN}_machine.txt`;
const BINS = `P238_g1_thp_paired_${RUN}_bin.sha256`;
const REPORT = 'P238_G1_THP_THRESHOLD_LINUX.md';
const CSV = 'P238_G1_THP_THRESHOLD_LINUX_summary.csv';
const SC = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase'];
const GROWTH = SC.slice(0, 4);
const LABELS = ['t1', 't4', 't16', 'ctl', 'mi'];
const REPS = 9;
const assert = (ok, message) => { if (!ok) throw new Error(`p238_thp_paired_report: ${message}`); };
const fmt = (n, d = 0) => n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const median = (xs) => { const s = [...xs].sort((a, b) => a - b); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const MiB = 1048576;
// Pure helper validating the thp_req/thp_res/thp_req_applies field shape per arm/record.
// New producer rows carry thp_req_applies: pool threshold arms true with a numeric
// request (and a null response where no bench-internals readback exists; a numeric
// response must equal the request), non-pool arms false with both fields null.
// Legacy rows lack the flag: applicability is never inferred from its absence — only
// the pre-existing numeric/request-label/equality gates are enforced there.
const checkThp = (scope, id, { applies, req, res, expectReq = null, evidence = false }) => {
  const at = (m) => `p238_thp_paired_report: ${scope} ${id}: ${m}`;
  if (applies !== undefined) {
    if (typeof applies !== 'boolean') throw new Error(at(`thp_req_applies must be a strict boolean when present, got ${String(applies)}`));
    if (applies === false) {
      if (!(req === null && res === null)) throw new Error(at('thp_req_applies false requires thp_req and thp_res both null'));
      // a t1/t4/... threshold row must not pass as valid with a null request:
      // no-numa threshold lack cannot be reported as a requested sweep
      if (expectReq !== null) throw new Error(at(`thp_req_applies false cannot satisfy the requested threshold ${expectReq} (expected numeric thp_req)`));
    }
    if (applies === true) {
      if (!Number.isInteger(req) || req < 0) throw new Error(at(`thp_req_applies true requires a nonnegative integer thp_req, got ${String(req)}`));
      if (expectReq !== null && req !== expectReq) throw new Error(at(`thp_req ${req} differs from the expected threshold ${expectReq}`));
      if (res === null) { if (evidence) throw new Error(at('threshold evidence requires a numeric thp_res; a missing readback is not accepted here')); }
      else {
        if (!Number.isInteger(res) || res < 0) throw new Error(at(`thp_res must be null or a nonnegative integer, got ${String(res)}`));
        if (res !== req) throw new Error(at(`thp_res ${res} differs from thp_req ${req}`));
      }
      return;
    }
  }
  // legacy row (flag absent): no applicability inference, existing gates only
  if (evidence) {
    if (!(Number.isInteger(req) && req >= 0)) throw new Error(at(`threshold evidence requires a nonnegative integer thp_req, got ${String(req)}`));
    if (!(Number.isInteger(res) && res >= 0)) throw new Error(at(`threshold evidence requires a nonnegative integer thp_res, got ${String(res)}`));
    if (req !== res) throw new Error(at(`thp_res ${res} differs from thp_req ${req}`));
  } else {
    if (req !== null && req !== undefined && !(Number.isInteger(req) && req >= 0)) throw new Error(at(`thp_req must be a nonnegative integer when present, got ${String(req)}`));
    if (expectReq !== null && !(Number.isInteger(req) && req === expectReq)) throw new Error(at(`thp_req ${String(req)} differs from the expected threshold ${expectReq}`));
    if (res !== null && res !== undefined) {
      if (!Number.isInteger(res) || res < 0) throw new Error(at(`thp_res must be null or a nonnegative integer, got ${String(res)}`));
      // archived legacy timing rows may carry thp_req = label with a placeholder
      // thp_res = 0 (no readback); equality is not asserted for these rows.
    }
  }
};
const jsonl = (text) => text.split('\n').filter((l) => l.startsWith('{')).map((l) => JSON.parse(l));
const gz = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');

const raw = jsonl(gz(RAW));
const ev = jsonl(gz(EVID));
assert(raw.length === SC.length * LABELS.length * REPS, `expected ${SC.length * LABELS.length * REPS} rotation rows, got ${raw.length}`);
assert(ev.length === SC.length * 3, `expected ${SC.length * 3} evidence rows, got ${ev.length}`);
const cell = (sc, l) => raw.filter((r) => r.scenario === sc && r.label === l);
for (const sc of SC) {
  const ck = cell(sc, 'mi')[0].checksum;
  for (const l of LABELS) {
    const c = cell(sc, l);
    assert(c.length === REPS && new Set(c.map((r) => r.rep)).size === REPS, `${sc} ${l}: expected ${REPS} distinct repetitions`);
    assert(c.every((r) => r.checksum === ck && r.seed === 1 && r.scale === 1 && r.ops === c[0].ops), `${sc} ${l}: workload identity differs`);
    assert(l === 'mi' ? c.every((r) => r.arm === 'mi') : l === 'ctl' ? c.every((r) => r.arm === 'sefer') : c.every((r) => r.arm === 'sefer_pool'), `${sc} ${l}: arm does not follow the label`);
    for (const r of c) checkThp(sc, `${l} rep ${r.rep}`, { applies: r.thp_req_applies, req: r.thp_req, res: r.thp_res, expectReq: l.startsWith('t') && l !== 'mi' && /^t\d+$/.test(l) ? Number(l.slice(1)) : null });
  }
}
const quant = raw.every((r) => r.user_ms % 10 === 0 && r.kernel_ms % 10 === 0);
assert(quant, 'user_ms and kernel_ms are expected to be multiples of 10');

// per cell statistics
const S = {};
for (const sc of SC) {
  S[sc] = {};
  const base = cell(sc, 't16');
  const mi = median(cell(sc, 'mi').map((r) => r.ns_per_op));
  for (const l of LABELS) {
    const c = cell(sc, l);
    const ratios = c.map((r) => r.ns_per_op / base.find((b) => b.rep === r.rep).ns_per_op);
    S[sc][l] = {
      ns: median(c.map((r) => r.ns_per_op)), ratio: median(ratios), rmin: Math.min(...ratios), rmax: Math.max(...ratios), faster: ratios.filter((x) => x < 1).length,
      vsMi: median(c.map((r) => r.ns_per_op)) / mi, user: median(c.map((r) => r.user_ms)), kernel: median(c.map((r) => r.kernel_ms)),
      faults: median(c.map((r) => r.faults)), peak: median(c.map((r) => r.peak_rss)), huge: median(c.map((r) => r.anon_huge_peak)),
    };
  }
}

// mechanism evidence (R30-8): the counters build resolved the threshold and hinted the segments the policy says
const E = {};
for (const e of ev) {
  checkThp(e.scenario, `${e.label} evidence`, { applies: e.thp_req_applies, req: e.thp_req, res: e.thp_res, expectReq: /^t\d+$/.test(e.label) ? Number(e.label.slice(1)) : null, evidence: true });
  assert(e.config_conflicts === 0, `${e.scenario} ${e.label}: config conflict`);
  assert(e.thp_res === Number(e.label.slice(1)) && e.thp_req === e.thp_res, `${e.scenario} ${e.label}: resolved threshold differs from the request`);
  (E[e.scenario] ??= {})[e.label] = e;
}
for (const sc of SC) {
  const small = E[sc].t1.thp_hinted;
  assert(E[sc].t4.thp_hinted === small - 3 && E[sc].t16.thp_hinted === small - 15, `${sc}: hinted counts do not follow the threshold (small segments ${small})`);
}

const timeTable = [
  '| scenario | arm | median ns/op | ratio to `t16` of the same repetition (median; min to max) | faster than `t16` in | ns/op over mimalloc | user ms | kernel ms | faults | peak RSS MiB | huge-page-backed MiB at peak |', '|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|',
  ...SC.flatMap((sc) => LABELS.map((l) => { const x = S[sc][l]; return `| ${sc} | ${l} | ${fmt(x.ns, 2)} | ${x.ratio.toFixed(3)} (${x.rmin.toFixed(2)} to ${x.rmax.toFixed(2)}) | ${x.faster} of ${REPS} | ${x.vsMi.toFixed(3)} | ${fmt(x.user)} | ${fmt(x.kernel)} | ${fmt(x.faults)} | ${fmt(x.peak / MiB)} | ${fmt(x.huge / MiB)} |`; })),
].join('\n');
const dRss = (sc, l) => S[sc][l].peak - S[sc].t16.peak;
const costTable = [
  '| scenario | `t4` peak RSS minus `t16` (MiB; % of `t16`) | `t1` peak RSS minus `t16` (MiB; % of `t16`) | `t16` peak RSS over mimalloc | `t4` peak RSS over mimalloc | `t4` faults minus `t16` | `t1` faults minus `t16` |', '|---|---|---|---:|---:|---:|---:|',
  ...SC.map((sc) => { const p = (l) => `${fmt(dRss(sc, l) / MiB, 1)}; ${(100 * dRss(sc, l) / S[sc].t16.peak).toFixed(1)}% (${fmt(dRss(sc, l) / MiB, 1)} of ${fmt(S[sc].t16.peak / MiB, 1)})`; return `| ${sc} | ${p('t4')} | ${p('t1')} | ${(S[sc].t16.peak / S[sc].mi.peak).toFixed(2)} | ${(S[sc].t4.peak / S[sc].mi.peak).toFixed(2)} | ${fmt(S[sc].t4.faults - S[sc].t16.faults)} | ${fmt(S[sc].t1.faults - S[sc].t16.faults)} |`; }),
].join('\n');
const evTable = [
  '| scenario | arm | threshold requested / resolved | small segments hinted | segments reserved (all kinds) | tier-1 hits (memo and `own_cache`; includes the second chance) | of which lane second chance | tier-1 misses (fall to the hash table) |', '|---|---|---:|---:|---:|---:|---:|---:|',
  ...SC.flatMap((sc) => ['t1', 't4', 't16'].map((l) => { const e = E[sc][l]; return `| ${sc} | ${l} | ${e.thp_req} / ${e.thp_res} | ${fmt(e.thp_hinted)} | ${fmt(e.seg_reserved)} | ${fmt(e.tier1_hits)} | ${fmt(e.lane_second_chance)} | ${fmt(e.tier1_misses)} |`; })),
].join('\n');
const share = (sc) => { const e = E[sc].t16; return `${(100 * e.tier1_misses / (e.tier1_hits + e.tier1_misses)).toFixed(1)}% (${fmt(e.tier1_misses)} of ${fmt(e.tier1_hits + e.tier1_misses)})`; };
const tierTable = [
  '| scenario (`t16` counters build) | share of tier-1 lookups that miss (numerator: misses; denominator: hits plus misses) |', '|---|---|',
  ...SC.map((sc) => `| ${sc} | ${share(sc)} |`),
].join('\n');

// claims the prose relies on
assert(GROWTH.every((sc) => S[sc].t4.ratio < 1 && S[sc].t1.ratio < 1 && S[sc].t4.rmax < 1.01 && S[sc].t1.rmax < 1.01), 'a growth scenario no longer shows a lower time for t4 and t1');
assert(GROWTH.every((sc) => Math.abs(S[sc].ctl.ratio - 1) < 0.01), 'the control arm moved more than 1% from t16 in a growth scenario');
assert(GROWTH.every((sc) => Math.abs(dRss(sc, 't1')) <= 0.01 * S[sc].t16.peak && Math.abs(dRss(sc, 't4')) <= 0.01 * S[sc].t16.peak), 'growth-scenario peak RSS moved by more than 1% with the threshold');
assert(['wild', 'phase'].every((sc) => dRss(sc, 't4') > 0 && dRss(sc, 't1') >= dRss(sc, 't4')), 'RSS cost ordering of the thresholds in wild and phase changed');
assert(['wild', 'phase'].every((sc) => S[sc].t4.peak < S[sc].mi.peak), 'sefer t4 peak RSS is expected to stay below mimalloc in wild and phase');
assert(GROWTH.every((sc) => S[sc].t4.faults < S[sc].t16.faults && S[sc].t1.faults <= S[sc].t4.faults), 'fault ordering of the thresholds changed');
const missShare = (sc) => E[sc].t16.tier1_misses / (E[sc].t16.tier1_hits + E[sc].t16.tier1_misses);
assert(missShare('wild') > 0.4 && missShare('wild') < 0.55 && missShare('growmix') > 0.9 && missShare('phase') < 0.02 && missShare('grow64') < 0.001 && missShare('grow1k') < 0.01 && missShare('regrow') < 0.01, 'tier-1 miss shares of the scenarios changed; update the report text');

const minFaster = Math.min(...GROWTH.map((sc) => Math.min(S[sc].t4.faster, S[sc].t1.faster)));
const t4g = GROWTH.map((sc) => `${sc} ${S[sc].t4.ratio.toFixed(3)}`).join(', ');
const t1g = GROWTH.map((sc) => `${sc} ${S[sc].t1.ratio.toFixed(3)}`).join(', ');
const headline = [
  `1. Run \`${RUN}\` on \`main\` at \`07ab417a\`, ${REPS} repetitions, 5 arms in a rotated order per scenario and repetition, one process per run. Time ratio to the default threshold (\`t16\`) of the same repetition, median over repetitions: \`t4\` ${t4g}; \`t1\` ${t1g}. The control arm (same configuration as \`t16\`) is within 1% in every growth scenario.`,
  `2. In every growth scenario \`t4\` and \`t1\` are faster than \`t16\` in ${minFaster === REPS ? `all ${REPS} repetitions` : `${minFaster} to ${REPS} of ${REPS} repetitions`}; page faults fall from ${GROWTH.map((sc) => fmt(S[sc].t16.faults)).join(', ')} (\`t16\`) to ${GROWTH.map((sc) => fmt(S[sc].t4.faults)).join(', ')} (\`t4\`) and ${GROWTH.map((sc) => fmt(S[sc].t1.faults)).join(', ')} (\`t1\`) (order ${GROWTH.join(', ')}).`,
  `3. Peak RSS of the growth scenarios moves by less than 1% with the threshold (asserted). In \`wild\` and \`phase\` the cost is ${['t4', 't1'].map((l) => `\`${l}\` ${['wild', 'phase'].map((sc) => `${sc} +${fmt(dRss(sc, l) / MiB, 1)} MiB (${(100 * dRss(sc, l) / S[sc].t16.peak).toFixed(1)}% of \`t16\`)`).join(', ')}`).join('; ')}; \`t4\` stays below mimalloc's peak RSS in both.`,
  `4. Time over mimalloc (ratio of medians, \`t16\` / \`t4\` / \`t1\`): ${SC.map((sc) => `${sc} ${S[sc].t16.vsMi.toFixed(2)} / ${S[sc].t4.vsMi.toFixed(2)} / ${S[sc].t1.vsMi.toFixed(2)}`).join('; ')}. No threshold closes the gap in any scenario.`,
  `5. Mechanism: the resolved threshold equals the request in all 18 counters runs, no config conflict, and the hinted-segment counts follow the policy exactly (\`t4\` hints 3 fewer small segments than \`t1\`, \`t16\` hints 15 fewer; asserted in every scenario).`,
  `6. Tier-1 (memo and \`own_cache\`) lookup misses, which fall to the hash table: wild ${share('wild')}, growmix ${share('growmix')} (see the counters table).`,
].join('\n');

const machine = ['```text', ...readFileSync(new URL(MACHINE, perf), 'utf8').split('\n').filter((l) => l.trim()), '```'].join('\n');
const bins = ['```text', ...readFileSync(new URL(BINS, perf), 'utf8').split('\n').filter((l) => l.trim()), '```'].join('\n');
const csv = ['scenario,arm,runs,ns_per_op_median,ratio_to_t16_median,ratio_min,ratio_max,faster_than_t16_reps,ns_over_mi,user_ms_median,kernel_ms_median,faults_median,peak_rss_bytes_median,anon_huge_peak_bytes_median',
  ...SC.flatMap((sc) => LABELS.map((l) => { const x = S[sc][l]; return [sc, l, REPS, x.ns, x.ratio.toFixed(4), x.rmin.toFixed(4), x.rmax.toFixed(4), x.faster, x.vsMi.toFixed(4), x.user, x.kernel, x.faults, x.peak, x.huge].join(','); }))].join('\n') + '\n';

const reportPath = new URL(REPORT, perf);
const block = (name, body) => `<!-- GENERATED:${name} -->\n${body}\n<!-- /GENERATED:${name} -->`;
const inject = (text, name, body) => {
  const re = new RegExp(`<!-- GENERATED:${name} -->[\\s\\S]*?<!-- /GENERATED:${name} -->`);
  assert(re.test(text), `report lacks the ${name} block markers`);
  return text.replace(re, () => block(name, body));
};
let want = readFileSync(reportPath, 'utf8');
for (const [name, body] of Object.entries({ headline, time: timeTable, cost: costTable, evidence: evTable, tier1: tierTable, machine, bins })) want = inject(want, name, body);
if (process.argv.includes('--check')) {
  assert(readFileSync(reportPath, 'utf8') === want, 'report generated blocks are stale; run without --check');
  assert(readFileSync(new URL(CSV, perf), 'utf8') === csv, 'summary CSV is stale; run without --check');
  console.log('[p238_thp_paired_report] --check OK');
} else {
  writeFileSync(reportPath, want); writeFileSync(new URL(CSV, perf), csv);
  console.log(`[p238_thp_paired_report] wrote report blocks and CSV; t4 ratios ${GROWTH.map((sc) => S[sc].t4.ratio.toFixed(3)).join(' ')}`);
}
