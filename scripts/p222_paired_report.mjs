// Task #222/#236: derives the paired G1 `regrow` OFF/ON result tables from the committed raw per-launch report
// (the gzip of the runner's JSON, uploaded by the p222-g1-paired workflow). Never launches a benchmark.
// Usage: node scripts/p222_paired_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p222_paired_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const RAW = 'P222_paired_46335026804_report.json.gz';
const assert = (ok, message) => { if (!ok) throw new Error(`p222_paired_report: ${message}`); };
const fmt = (n, d = 0) => n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;
const T_CRIT_DF19 = 2.093; // two-sided 95% Student t, 19 degrees of freedom

const report = JSON.parse(gunzipSync(readFileSync(new URL(RAW, perf))).toString('utf8'));
assert(report.pairs_per_comparison === 20 && report.platform === 'linux' && report.git_dirty === false, 'unexpected run identity');
const cmp = report.comparisons[0];
assert(cmp.arm_a === 'off' && cmp.arm_b === 'on', 'arm order');
const rows = cmp.raw_process_launches;
assert(rows.length === 80, `expected 80 launches, got ${rows.length}`);
const arm = (name) => rows.filter((r) => r.arm === name);
const off = arm('off'); const on = arm('on');
assert(off.length === 40 && on.length === 40, 'launch count per arm');
for (const r of rows) {
  assert(JSON.stringify(r.launch.args) === JSON.stringify(['regrow', 'sefer', '1', '0.5']), 'workload identity differs between launches');
  assert(r.p222_adaptive_ceiling_req === (r.arm === 'on' ? 32 : 0), `${r.arm}: ceiling request must follow the arm`);
  assert(r.p222_adaptive_ceiling_resolved === (r.arm === 'on' ? 32 : 4), `${r.arm}: resolved ceiling must follow the arm`);
}

// ---- per-field means over all launches of each arm ----
const FIELDS = [
  ['elapsed_ns', 'elapsed (ms)', 1e6, 2],
  ['kernel_ms', 'kernel time (ms, 10 ms granularity)', 1, 2],
  ['user_ms', 'user time (ms, 10 ms granularity)', 1, 2],
  ['faults', 'page faults', 1, 1],
  ['seg_reserved', 'segments reserved', 1, 1],
  ['seg_released', 'segments released', 1, 1],
  ['p222_reuse_delta', 'pooled-segment reuse events', 1, 1],
  ['p222_pool_after_partial_shrink', 'pooled segments after the partial shrink', 1, 1],
  ['p222_post_shrink_rss_kib', 'RSS after the partial shrink (KiB)', 1, 1],
];
const csv = ['field,off_mean,on_mean,delta_on_minus_off,delta_pct_denominator_off_mean,off_min,off_max,on_min,on_max'];
const table = ['| quantity (mean over 40 launches per arm) | OFF | ON | ON minus OFF | % of OFF |', '|---|---:|---:|---:|---:|'];
const stat = {};
for (const [key, label, div, dec] of FIELDS) {
  const a = off.map((r) => r[key]); const b = on.map((r) => r[key]);
  const ma = mean(a); const mb = mean(b);
  stat[key] = { ma, mb };
  const pct = ma === 0 ? 'n/a' : `${(100 * (mb - ma) / ma).toFixed(2)}%`;
  csv.push(`${key},${ma / div},${mb / div},${(mb - ma) / div},${pct},${Math.min(...a) / div},${Math.max(...a) / div},${Math.min(...b) / div},${Math.max(...b) / div}`);
  table.push(`| ${label} | ${fmt(ma / div, dec)} | ${fmt(mb / div, dec)} | ${fmt((mb - ma) / div, dec)} | ${pct} |`);
}

// ---- paired block statistics, recomputed from the raw samples and checked against the runner's own ----
const A = cmp.samples_a_ns; const B = cmp.samples_b_ns;
assert(A.length === 20 && B.length === 20, 'block samples');
const d = A.map((x, i) => x - B[i]); const md = mean(d);
const sd = Math.sqrt(d.reduce((s, x) => s + (x - md) ** 2, 0) / (d.length - 1));
const t = md / (sd / Math.sqrt(d.length));
const rt = cmp.paired_t_test;
assert(Math.abs(rt.t - t) < 1e-9 && Math.abs(rt.mean - md) < 1e-6, 'recomputed paired t differs from the runner');
const onFaster = d.filter((x) => x > 0).length; const offFaster = d.filter((x) => x < 0).length;
assert(cmp.sign_test.bFaster === onFaster && cmp.sign_test.aFaster === offFaster, 'sign counts differ from the runner');
const blockOff = mean(A); const blockOn = mean(B);

// ---- activation oracle (R26-4 / R30-8: did the arm exercise its labelled mechanism?) ----
const reuseOn = on.filter((r) => r.p222_reuse_delta > 0).length;
const reuseOff = off.filter((r) => r.p222_reuse_delta > 0).length;
const poolOn = on.filter((r) => r.p222_pool_after_partial_shrink > 4).length;
const poolOff = off.filter((r) => r.p222_pool_after_partial_shrink > 4).length;
const kernelValues = [...new Set(rows.map((r) => r.kernel_ms))].sort((x, y) => x - y);
assert(kernelValues.every((v) => v % 10 === 0), 'kernel_ms is expected to be quantized to 10 ms');
assert(reuseOn === 0 && reuseOff === 0 && poolOn === 0 && poolOff === 0, 'the activation oracle result changed; update the report text');
assert(stat.seg_reserved.ma === stat.seg_reserved.mb, 'segments reserved differ between arms; update the report text');

const cpu = /model name\s*:\s*(.+)/.exec(report.cpu_info)?.[1] ?? 'unknown';
const summary = [
  `Run \`46335026804\` on \`main\` at \`${report.git_commit}\` (clean tree), ${cpu}, linux, protocol "${report.protocol}", 20 blocks, 80 launches. Workload: G1 \`regrow\`, seed 1, scale 0.5.`,
  '',
  ...table,
  '',
  `Paired block statistics on elapsed time (recomputed from the raw block means and equal to the runner's): OFF block mean ${fmt(blockOff / 1e6, 2)} ms, ON ${fmt(blockOn / 1e6, 2)} ms, OFF minus ON ${fmt(md / 1e6, 2)} ms (${(100 * md / blockOff).toFixed(2)}% of OFF), paired t = ${t.toFixed(2)} (df 19, two-sided 95% critical value ${T_CRIT_DF19}), ON faster in ${onFaster} of 20 blocks and OFF faster in ${offFaster}.`,
].join('\n');
const oracle = [
  '| activation check (per launch) | OFF | ON |',
  '|---|---:|---:|',
  `| pooled-segment reuse events greater than 0 | ${reuseOff} of 40 | ${reuseOn} of 40 |`,
  `| pooled segments after the partial shrink greater than the baseline cap of 4 | ${poolOff} of 40 | ${poolOn} of 40 |`,
  `| resolved adaptive ceiling matches the arm (0 requested / 4 resolved OFF, 32 / 32 ON) | 40 of 40 | 40 of 40 |`,
  '',
  `Distinct kernel_ms values over all launches: ${kernelValues.join(', ')}.`,
].join('\n');

const reportPath = new URL('P222_PAIRED_RESULT.md', perf);
const csvPath = new URL('P222_PAIRED_RESULT_summary.csv', perf);
const block = (name, body) => `<!-- GENERATED:${name} -->\n${body}\n<!-- /GENERATED:${name} -->`;
const inject = (text, name, body) => {
  const re = new RegExp(`<!-- GENERATED:${name} -->[\\s\\S]*?<!-- /GENERATED:${name} -->`);
  assert(re.test(text), `report lacks the ${name} block markers`);
  return text.replace(re, () => block(name, body));
};
const wantReport = inject(inject(readFileSync(reportPath, 'utf8'), 'summary', summary), 'oracle', oracle);
const wantCsv = `${csv.join('\n')}\n`;
if (process.argv.includes('--check')) {
  assert(readFileSync(reportPath, 'utf8') === wantReport, 'report generated blocks are stale; run without --check');
  assert(readFileSync(csvPath, 'utf8') === wantCsv, 'summary CSV is stale; run without --check');
  console.log('[p222_paired_report] --check OK');
} else {
  writeFileSync(reportPath, wantReport); writeFileSync(csvPath, wantCsv);
  console.log(`[p222_paired_report] wrote report blocks and CSV; reuse ON ${reuseOn}/40, reserved ${stat.seg_reserved.ma} vs ${stat.seg_reserved.mb}, elapsed OFF-ON ${(md / 1e6).toFixed(2)} ms`);
}
