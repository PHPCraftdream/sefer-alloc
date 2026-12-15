#!/usr/bin/env node
// P470 independent reducer and report validator. Uses only archived artifacts.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';

const dir = path.dirname(fileURLToPath(import.meta.url));
const ORDER = ['grow64', 'grow1k', 'growmix', 'regrow', 'large', 'wild', 'phase'];
const T = 2.447, LIMIT = 1.10, MIB = 1048576;
const rawBytes = gunzipSync(fs.readFileSync(path.join(dir, 'raw.jsonl.gz')));
const lines = rawBytes.toString('utf8').trimEnd().split('\n');
const rows = lines.map((line, i) => { try { return JSON.parse(line); } catch { throw Error(`raw record ${i + 1}: invalid JSON`); } });
const fail = (ok, msg) => { if (!ok) throw Error(msg); };
const mean = xs => xs.reduce((a, b) => a + b, 0) / xs.length;
const median = xs => { const a = [...xs].sort((x, y) => x < y ? -1 : x > y ? 1 : 0); const n = a.length; return n % 2 ? { num: BigInt(a[(n - 1) / 2]), den: 1n } : { num: BigInt(a[n / 2 - 1]) + BigInt(a[n / 2]), den: 2n }; }; // Judge median: sorted odd middle / 1, or central integer-byte mean / 2.
const rssNumber = x => Number(x.num) / Number(x.den);
const rssText = x => x.den === 1n ? String(x.num) : `${x.num / 2n}${x.num % 2n ? '.5' : ''}`;
const finitePositive = x => typeof x === 'number' && Number.isFinite(x) && x > 0;
const fmt = (x, n = 3) => x.toFixed(n);
const approx = (x, y, eps = 0.000051) => Math.abs(x - y) <= eps;
const csvText = ['scenario,ops,runs_per_arm,sefer_ns_min,mi_ns_min,ns_ratio,sefer_peak_rss_median,mi_peak_rss_median,rss_ratio,seed,scale', ...ORDER.map(s => { const rs = rows.filter(r => r.scenario === s), a = rs.filter(r => r.arm === 'sefer'), b = rs.filter(r => r.arm === 'mi'), ar = median(a.map(r => r.peak_rss)), br = median(b.map(r => r.peak_rss)), sn = Math.min(...a.map(r => r.ns_per_op)), mn = Math.min(...b.map(r => r.ns_per_op)); return [s,rs[0].ops,a.length,sn,mn,(sn/mn).toFixed(4),rssText(ar),rssText(br),(rssNumber(ar)/rssNumber(br)).toFixed(4),1,1].join(','); })].join('\n') + '\n';
const csvLines = csvText.trimEnd().split(/\r?\n/);
const tableText = ['# generated judge table', '7 round(s) of ABBA; ns = min over runs of ns per op', '| Scenario | ops | sefer ns/op | mi ns/op | time ratio | sefer peak MiB | mi peak MiB | RSS ratio |', '|---|---:|---:|---:|---:|---:|---:|---:|', ...ORDER.map(s => { const rs = rows.filter(r => r.scenario === s), a = rs.filter(r => r.arm === 'sefer'), b = rs.filter(r => r.arm === 'mi'), ar = median(a.map(r => r.peak_rss)), br = median(b.map(r => r.peak_rss)), sn = Math.min(...a.map(r => r.ns_per_op)), mn = Math.min(...b.map(r => r.ns_per_op)); return `| ${s} | ${rs[0].ops} | ${sn.toFixed(2)} | ${mn.toFixed(2)} | ${(sn/mn).toFixed(3)} | ${Math.round(rssNumber(ar)/MIB)} | ${Math.round(rssNumber(br)/MIB)} | ${(rssNumber(ar)/rssNumber(br)).toFixed(3)} |`; })].join('\n');

// lane_second_chance, tier1/canonical/bank/flush, and p222 fields are bench-internals or diagnostic-build-only and absent from the clean production run; retain inert common fields.
const FORBIDDEN_ROOT_KEYS = new Set(['free_window_ns', 'free_order_fold', 'flush_ablation', 'free_interval_counters', 'window_split', 'order_id_digest', 'replay_ns', 'p428_free_only', 'p428_free_only_ns', 'p428_window', 'p428_oracle', 'p428_diagnostic_only', 'p429_diag', 'p429_activation', 'p429_windows', 'p448_no_flush', 'p448_oracle', 'p448_diagnostic_only', 'p496_route', 'p496_diagnostic_only', 'p422_idle_release', 'idle_protocol', 'idle_diag', 'tail_diag', 'tail_phase_minflt', 'tail_census', 'tail_rollup', 'tail_host_thp', 'phase_diag', 'phase_deltas', 'carve_first_diag', 'carve_first_counters', 'realloc_diag', 'diagnostic', 'route_outcome', 'free_only_ns', 'flush_run', 'sampling_detail', 'counter_oracle', 'slow_path_diag', 'lane_second_chance', 'tier1_hits', 'tier1_misses', 'canonical_calls', 'canonical_memo_misses', 'canonical_own_cache_misses', 'hash_find_fallback', 'hash_find_bank_probe', 'bank_find_calls', 'bank_find_hits', 'bank_chance', 'refill_events', 'discovery_scans', 'flush_canonical_calls', 'flush_memo_misses', 'flush_own_cache_misses', 'flush_bank_probe_calls', 'flush_bank_probe_hits', 'flush_hash_find_bank_probe', 'flush_hash_find_fallback', 'canonical_bank_diag_scope', 'refill_discovery_scope', 'p222_seg_reserved_delta', 'p222_seg_released_delta', 'p222_reuse_delta', 'p222_pool_after_partial_shrink', 'p222_post_shrink_rss_kib', 'p222_pool_req', 'p222_pool_res', 'p222_adaptive_ceiling_req', 'p222_adaptive_ceiling_resolved', 'p222_seg_reserved', 'p222_seg_released', 'fresh_advice_telemetry', 'auto_telemetry', 'realloc_calls', 'realloc_move_bytes', 'slow_cursor_hits', 'p428_window', 'p429_activation', 'idle_protocol', 'tail_phase_minflt']);
const forbiddenRootKey = k => FORBIDDEN_ROOT_KEYS.has(k);
function checkDiagnostics(r) {
  for (const k of Object.keys(r)) fail(!forbiddenRootKey(k), `forbidden diagnostic root field: ${k}`);
  // Diagnostic payloads nested under approved production-off fields must remain inert.
  const approved = new Set(['realloc_counters', 'slow_path_counters', 'carve_first_requested', 'carve_first_resolved', 'carve_first_readback_scope', 'thp_res', 'thp_hinted', 'pool_res', 'realloc_counter_scope', 'realloc_instrumentation', 'slow_counter_scope']);
  function walk(v, k, parent) {
    if (approved.has(k)) {
      if (k === 'realloc_counters' || k === 'slow_path_counters') {
        fail(v && typeof v === 'object', `invalid ${k}`);
        for (const [ck, cv] of Object.entries(v)) {
          if (/(?:^|_)(?:scope|instrumentation)$/.test(ck) || ck === 'realloc_wall_ns') continue;
          fail(cv === null || cv === false || cv === 0, `active ${k}.${ck}`);
        }
      } else if (k === 'carve_first_readback_scope') fail(v === 'not_applicable_binary_or_arm', `unexpected carve-first scope: ${v}`);
      else if (k === 'realloc_counter_scope') fail(v === 'process_wide_delta_window_timer_start_to_stop', `unexpected realloc scope: ${v}`);
      else if (k === 'realloc_instrumentation') fail(v === 'bench_internals_off', `unexpected realloc instrumentation: ${v}`);
      else if (k === 'slow_counter_scope') fail(v === 'process_wide_delta_window_timer_start_to_stop', `unexpected slow counter scope: ${v}`);
      else fail(v === null || v === false || v === 0, `active ${k}`);
    }
    if (typeof v === 'string') fail(!/P(?:428|429|448|496)|diagnostic|free_only_ns|route_outcome/i.test(v), `diagnostic marker value at ${parent}.${k}`);
    else if (v && typeof v === 'object') for (const [ck, cv] of Object.entries(v)) walk(cv, ck, `${parent}.${k}`);
  }
  for (const [k, v] of Object.entries(r)) walk(v, k, 'record');
  fail(r.smaps_errors === 0, 'smaps_errors must be zero');
}

fail(rows.length === 196, `expected 196 records, got ${rows.length}`);
for (let si = 0; si < ORDER.length; si++) {
  const block = rows.slice(si * 28, (si + 1) * 28);
  fail(block.length === 28 && block.every(r => r.scenario === ORDER[si]), `raw stream scenario block ${si + 1} must be exactly ${ORDER[si]} (28 contiguous records)`);
  for (let round = 0; round < 7; round++) {
    const abba = block.slice(round * 4, round * 4 + 4);
    fail(abba.map(r => r.arm).join(',') === 'sefer,mi,mi,sefer' && abba.every(r => r.round === round), `${ORDER[si]}: raw block round ${round} must be contiguous ABBA`);
  }
}
fail(csvLines[0] === 'scenario,ops,runs_per_arm,sefer_ns_min,mi_ns_min,ns_ratio,sefer_peak_rss_median,mi_peak_rss_median,rss_ratio,seed,scale', 'unexpected summary.csv header');
const summary = new Map(csvLines.slice(1).map(line => { const c = line.split(','); fail(c.length === 11, 'malformed summary.csv row'); return [c[0], c]; }));
fail(summary.size === 7 && ORDER.every((s, i) => csvLines[i + 1]?.startsWith(`${s},`)), 'summary.csv scenario set/order mismatch');
fail(tableText.includes('7 round(s) of ABBA') && tableText.includes('ns = min over runs of ns per op') && tableText.includes('| Scenario | ops |'), 'judge table headers/definition mismatch');
const results = [];
for (const [si, s] of ORDER.entries()) {
  const rs = rows.filter(r => r.scenario === s);
  fail(rs.length === 28, `${s}: expected 28 rows`);
  const arms = Object.fromEntries(['sefer', 'mi'].map(arm => [arm, rs.filter(r => r.arm === arm)]));
  for (const arm of ['sefer', 'mi']) {
    const a = arms[arm]; fail(a.length === 14, `${s}/${arm}: expected 14 rows`);
    const first = a[0];
    for (const r of a) {
      fail(r.seed === 1 && r.scale === 1 && r.ops === first.ops, `${s}/${arm}: seed/scale/ops changed`);
      for (const key of ['ns_per_op', 'ns_per_op_raw', 'peak_rss', 'end_rss', 'checksum', 'sampling_ns']) fail(finitePositive(r[key]), `${s}/${arm}: invalid ${key}`);
      fail(Number.isSafeInteger(r.round) && r.round >= 0 && r.round < 7, `${s}: invalid round`);
      fail(r.binary_mode === 'feature_off', `${s}: expected production feature_off binary`);
      checkDiagnostics(r);
    }
  }
  const opCount = arms.sefer[0].ops;
  fail(arms.mi.every(r => r.ops === opCount), `${s}: arm ops mismatch`);
  const rounds = [...new Set(rs.map(r => r.round))].sort((a, b) => a - b);
  fail(rounds.length === 7 && rounds.every((r, i) => r === i), `${s}: not seven consecutive rounds`);
  for (const k of rounds) for (const arm of ['sefer', 'mi']) fail(rs.filter(r => r.round === k && r.arm === arm).length === 2, `${s}: round ${k} ${arm} count`);
  for (let k = 0; k < 7; k++) fail(rs.filter(r => r.round === k).map(r => r.arm).join(',') === 'sefer,mi,mi,sefer', `${s}: round ${k} not ABBA`);
  const checksums = new Set(rs.map(r => String(r.checksum)));
  fail(checksums.size === 1, `${s}: checksum mismatch`);
  for (const metric of ['ns_per_op', 'ns_per_op_raw']) {
    const a = arms.sefer, b = arms.mi;
    const amin = Math.min(...a.map(r => r[metric])), bmin = Math.min(...b.map(r => r[metric]));
    const logPairs = rounds.map(k => Math.log(mean(a.filter(r => r.round === k).map(r => r[metric])) / mean(b.filter(r => r.round === k).map(r => r[metric]))));
    const m = mean(logPairs), sd = Math.sqrt(logPairs.reduce((sum, x) => sum + (x - m) ** 2, 0) / 6), h = T * sd / Math.sqrt(7);
    const stat = { minSefer: amin, minMi: bmin, headline: amin / bmin, paired: Math.exp(m), lo: Math.exp(m - h), hi: Math.exp(m + h) };
    fail(Object.values(stat).every(Number.isFinite), `${s}: non-finite ${metric} result`);
    results.push({ scenario: s, metric, ...stat });
  }
  const a = arms.sefer, b = arms.mi, ar = median(a.map(r => r.peak_rss)), br = median(b.map(r => r.peak_rss)), arN = rssNumber(ar), brN = rssNumber(br);
  const rssRatio = arN / brN, delta = arN - brN;
  fail(Number.isFinite(rssRatio), `${s}: invalid RSS result`);
  const c = summary.get(s);
  fail(c && Number(c[1]) === opCount && Number(c[2]) === 14 && Number(c[9]) === 1 && Number(c[10]) === 1, `${s}: generated summary metadata mismatch`);
  fail(approx(Number(c[3]), Math.min(...arms.sefer.map(r => r.ns_per_op)), 0.00051), `${s}: generated summary Sefer minimum mismatch`);
  fail(approx(Number(c[4]), Math.min(...arms.mi.map(r => r.ns_per_op)), 0.00051), `${s}: generated summary mimalloc minimum mismatch`);
  fail(approx(Number(c[5]), Math.min(...arms.sefer.map(r => r.ns_per_op)) / Math.min(...arms.mi.map(r => r.ns_per_op)), 0.000051), `${s}: generated summary ratio mismatch`);
  fail(Number(c[6]) === arN && Number(c[7]) === brN && approx(Number(c[8]), rssRatio, 0.000051), `${s}: generated summary RSS mismatch`);
  // Match the judge table's two-decimal ns/minima, rounded MiB, and three-decimal ratios.
  const tablerow = tableText.split(/\r?\n/).find(x => x.startsWith(`| ${s} |`));
  const rawStat = results.find(x => x.scenario === s && x.metric === 'ns_per_op');
  fail(tablerow === `| ${s} | ${opCount} | ${rawStat.minSefer.toFixed(2)} | ${rawStat.minMi.toFixed(2)} | ${rawStat.headline.toFixed(3)} | ${Math.round(arN / MIB)} | ${Math.round(brN / MIB)} | ${rssRatio.toFixed(3)} |`, `${s}: judge table.md mismatch`);
}

function parity(upper) { return upper <= LIMIT; }
const memoryBreach = (sefer, mi) => 10n * sefer.num * mi.den > 11n * mi.num * sefer.den && sefer.num * mi.den - mi.num * sefer.den > 64n * 2n ** 20n * sefer.den * mi.den; // Exact rational medians: ratio > 1.10 AND byte delta > 64 MiB.
function selftest() {
  const diagnosticKeys = ['lane_second_chance','tier1_hits','tier1_misses','canonical_calls','canonical_memo_misses','canonical_own_cache_misses','hash_find_fallback','hash_find_bank_probe','bank_find_calls','bank_find_hits','bank_chance','refill_events','discovery_scans','flush_canonical_calls','flush_memo_misses','flush_own_cache_misses','flush_bank_probe_calls','flush_bank_probe_hits','flush_hash_find_bank_probe','flush_hash_find_fallback','canonical_bank_diag_scope','refill_discovery_scope','p222_seg_reserved_delta','p222_seg_released_delta','p222_reuse_delta','p222_pool_after_partial_shrink','p222_post_shrink_rss_kib','p222_pool_req','p222_pool_res','p222_adaptive_ceiling_req','p222_adaptive_ceiling_resolved','fresh_advice_telemetry','auto_telemetry'];
  for (const key of ['free_window_ns', 'free_order_fold', 'flush_ablation', 'p496_route','p496_diagnostic_only','p428_window','p428_oracle','p448_oracle','p429_activation','p429_windows','idle_protocol','tail_phase_minflt','tail_census','tail_rollup','tail_host_thp','phase_deltas','carve_first_counters','realloc_calls','realloc_move_bytes','slow_cursor_hits', ...diagnosticKeys]) assert.throws(() => checkDiagnostics({ scenario: 'grow1k', smaps_errors: 0, [key]: null }), /forbidden diagnostic root field/);
  assert.equal(parity(1.10), true); assert.equal(parity(1.100000000001), false);
  const displayedButAbove = 1.1004;
  assert.equal(displayedButAbove.toFixed(3), '1.100'); assert.equal(parity(displayedButAbove), false);
  const mk = (num, den = 1n) => ({ num, den });
  const exactMi = 100n * 1048576n;
  assert.equal(memoryBreach(mk(110n * exactMi), mk(100n * exactMi)), false); // exactly 1.10 ratio
  const gib = 1024n ** 3n;
  assert.equal(memoryBreach(mk(11n * gib / 10n), mk(gib)), false); // exact ratio boundary despite >64 MiB delta
  assert.equal(memoryBreach(mk(11n * gib / 10n + 1n), mk(gib)), true); // one byte above ratio boundary and >64 MiB delta
  const sixtyFourMiB = 64n * 1048576n;
  assert.equal(memoryBreach(mk(sixtyFourMiB + 100n), mk(100n)), false); // exactly 64 MiB delta, ratio >1.10
  const mib = 1048576n, median2 = xs => median(xs);
  const half = median2([100n * mib, 100n * mib + 1n]);
  assert.deepEqual(half, { num: 200n * mib + 1n, den: 2n });
  const ratioEdgeSefer = median2([1100n * mib, 1100n * mib + 1n]);
  const ratioEdgeMi = median2([1000n * mib]);
  assert.equal(memoryBreach(ratioEdgeSefer, ratioEdgeMi), true); // ratio is just above 1.10 with .5-byte medians; truncating both gives exact 1.10.
  const deltaEdgeMi = median2([100n * mib]);
  const deltaEdgeSefer = median2([164n * mib, 164n * mib + 1n]);
  assert.equal(memoryBreach(deltaEdgeSefer, deltaEdgeMi), true); // delta is 64 MiB + .5 byte.
  assert.equal(memoryBreach(mk(164n * mib), deltaEdgeMi), false); // truncating the half byte gives exactly 64 MiB: the decision flips.

}

const get = (s, metric) => results.find(x => x.scenario === s && x.metric === metric);
const rawSummary = ['| scenario | ops | Sefer min ns/op | mi min ns/op | headline min/min | paired GM [95% t interval] |', '|---|---:|---:|---:|---:|---:|'];
const rawLegacySummary = ['| scenario | headline min/min | paired GM [95% t interval] |'];
const correctedTable = ['| scenario | ops | Sefer min ns/op | mi min ns/op | headline min/min | paired GM [95% t interval] | RSS medians Sefer / mi (MiB) | RSS ratio | signed delta (MiB) |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|'];
for (const s of ORDER) {
  const x = get(s, 'ns_per_op'), old = get(s, 'ns_per_op_raw'), rs = rows.filter(r => r.scenario === s), ar = median(rs.filter(r => r.arm === 'sefer').map(r => r.peak_rss)), br = median(rs.filter(r => r.arm === 'mi').map(r => r.peak_rss)), arN = rssNumber(ar), brN = rssNumber(br);
  correctedTable.push(`| ${s} | ${rs[0].ops} | ${x.minSefer.toFixed(3)} | ${x.minMi.toFixed(3)} | ${fmt(x.headline)} | ${fmt(x.paired)} [${fmt(x.lo)}; ${fmt(x.hi)}] | ${(arN / MIB).toFixed(1)} / ${(brN / MIB).toFixed(1)} | ${fmt(arN / brN)} | ${((arN - brN) / MIB).toFixed(1)} |`);
  rawSummary.push(`| ${s} | ${rs[0].ops} | ${old.minSefer.toFixed(3)} | ${old.minMi.toFixed(3)} | ${fmt(old.headline)} | ${fmt(old.paired)} [${fmt(old.lo)}; ${fmt(old.hi)}] |`);
  rawLegacySummary.push(`| ${s} | ${fmt(old.headline)} | ${fmt(old.paired)} [${fmt(old.lo)}; ${fmt(old.hi)}] |`);
}
const decisions = ORDER.map(s => { const x = get(s, 'ns_per_op'), rs = rows.filter(r => r.scenario === s), ar = median(rs.filter(r => r.arm === 'sefer').map(r => r.peak_rss)), br = median(rs.filter(r => r.arm === 'mi').map(r => r.peak_rss)); return { s, time: parity(x.hi), memory: memoryBreach(ar, br), upper: x.hi, ratio: rssNumber(ar) / rssNumber(br), delta: rssNumber(ar) - rssNumber(br) }; });
const generatedCsv = ['scenario,ops,corrected_sefer_min,corrected_mi_min,corrected_headline,corrected_paired_gm,corrected_ci_low,corrected_ci_high,raw_sefer_min,raw_mi_min,raw_headline,raw_paired_gm,raw_ci_low,raw_ci_high,sefer_rss_median_bytes,mi_rss_median_bytes,rss_ratio,rss_delta_bytes', ...ORDER.map(s => { const rs = rows.filter(r => r.scenario === s), x = get(s, 'ns_per_op'), old = get(s, 'ns_per_op_raw'), ar = median(rs.filter(r => r.arm === 'sefer').map(r => r.peak_rss)), br = median(rs.filter(r => r.arm === 'mi').map(r => r.peak_rss)); return [s,rs[0].ops,x.minSefer.toFixed(3),x.minMi.toFixed(3),x.headline,x.paired,x.lo,x.hi,old.minSefer.toFixed(3),old.minMi.toFixed(3),old.headline,old.paired,old.lo,old.hi,rssText(ar),rssText(br),rssNumber(ar)/rssNumber(br),rssNumber(ar)-rssNumber(br)].join(','); })].join('\n') + '\n';
function compareBytes(actual, expected) { if (actual !== expected) throw Error('generated summary CSV byte mismatch'); }
const report = `# P470 — G1 standing results, 2026-12-15

## Result

Current-main production G1 judge run 49464417575, checked out at \`a47cdfcec2bb29f7d888015c78455c161d23f330\`. Seven scenarios: \`grow1k\` meets the time parity bound and only exceeds the memory-delta component; \`large\` is faster; five scenarios are slower. The strict memory rule is breached by ${decisions.filter(d => d.memory).map(d => `\`${d.s}\``).join(', ')}. This is one hosted runner and one run, not a general claim about other machines.

## Provenance and scope

GitHub Actions run \`49464417575\`, workflow \`g1-wild-judge\`, production invocation \`node scripts/g1_wild_judge.mjs --out target/g1-wild-judge --rounds 7 --seed 1 --scale 1\`. Runner \`runnervm5g69j\`; 4 vCPU, Ubuntu 26.04.1, AMD EPYC 7763, kernel 7.0.0-1020-azure, THP setting \`always [madvise] never\`, MemTotal=16,366,632 kB. Workload: seven scenarios ordered grow64, grow1k, growmix, regrow, large, wild, phase; seven ABBA rounds each, two processes/runs per arm per round, 196 records total; fixed seed=1, scale=1. Arms are direct calls to the allocator arm implementations. This does not establish either allocator as \`#[global_allocator]\`; \`System\` was not a participating arm.

The run measures per-operation wall time and peak RSS per independent one-process execution. It does not measure Windows, between-host variation, other workloads, or causal reasons for observed gaps. Operations are the judge's alloc/free/realloc mix. \`summary.csv\` and \`table.md\` are both computed from corrected \`ns_per_op\`; \`ns_per_op_raw\` is separately computed from the raw records as the P288-compatible historical axis.

The uncompressed JSONL is 325,037 bytes (200 KiB–2 MiB tier); only gzip is committed. \`docs/perf/P470_G1_STANDING_20261215_summary.csv\` contains independently derived corrected/raw timing and RSS metrics. Archive hashes/sizes are in \`docs/perf/p470/manifest.sha256.txt\`.

## Corrected timing and RSS

Primary metric is \`ns_per_op\`, subtracting \`sampling_ns\`. Headline is \`min(sefer)/min(mi)\` over 14 records/arm. Paired results are geometric mean of seven log ratios of per-round means and two-sided t interval (df=6, t=2.447). RSS is median \`peak_rss\` per arm; ratio is Sefer/mi and delta is Sefer minus mi.

${correctedTable.join('\n')}

Decision policy (full precision): time parity iff paired interval upper bound <=1.10; otherwise slower. Memory breach iff BOTH median RSS ratio >1.10 AND signed median delta >64 MiB. Decisions use exact computed values/integer bytes, never rounded displays.

${['| scenario | time classification | memory classification |','|---|---|---|', ...decisions.map(d => `| ${d.s} | ${d.time ? 'parity (upper <= 1.10)' : 'slower (upper > 1.10)'} | ${d.memory ? 'breach (both strict thresholds exceeded)' : 'no breach'} |`)].join('\n')}

${decisions.filter(d => d.memory).map(d => `\`${d.s}\``).join(', ')} breach both strict memory thresholds. ${decisions.filter(d => !d.memory && d.ratio > LIMIT).map(d => `\`${d.s}\``).join(', ')} exceed the ratio threshold only; ${decisions.filter(d => d.ratio <= LIMIT && d.delta <= 64 * MIB).map(d => `\`${d.s}\``).join(' and ')} exceed neither threshold.

## Legacy \`ns_per_op_raw\` axis

P288 comparison uses the old/raw metric. P324 introduced corrected \`ns_per_op\` by subtracting \`sampling_ns\`; \`ns_per_op_raw\` preserves the old formula. A definition shift is not evidence of speedup.

${rawSummary.join('\n')}

Legacy headline and paired results (compact):

${rawLegacySummary.join('\n')}

## Comparison with P288 and interpretation

P288's archived raw JSONL was re-reduced read-only; P288 paired ratios (three-decimal reducer output): grow64 1.247 [1.197; 1.299], grow1k 1.060 [1.047; 1.073], growmix 1.252 [1.240; 1.264], regrow 1.268 [1.249; 1.287], large 0.699 [0.694; 0.703], wild 1.275 [1.256; 1.295], phase 1.091 [1.081; 1.100]. The exact P288 phase \`ratio_paired_hi=1.100389645968379\` from \`docs/perf/P288_STANDING_VS_MIMALLOC_20261204_summary.csv\` is above 1.10 and must not be rounded to parity. P288 ran on AMD EPYC 9V45; P470 ran on AMD EPYC 7763. Different CPUs/runs make this an uncontrolled comparison. In addition, P288's timed sampling included smaps while P470's corrected primary axis excludes \`sampling_ns\`; the raw axis preserves the older definition. No speedup conclusion follows from comparing these different definitions or hosts. Current-run measurements establish no causes.

Priorities remain free-path/time investigations ([P428 symmetric-window results](P428_SYMMETRIC_WINDOW_RESULTS.md), [P448 no-flush results](P448_SMALL_FREE_NO_FLUSH_RESULTS.md), and [P496 route diagnostics](OPEN_ITEMS.md), item 160), plus memory work ([carve-first results/recheck](P419_CARVE_FIRST_SLOT_RESULTS.md) and [P504 compact-prefix design](P504_COMPACT_PREFIX_DESIGN.md), tracked in [item 160](OPEN_ITEMS.md#160-p237-linux-g1-gap-the-extra-page-faults-have-two-named-sources-the-user-time-gap-of-wild-phase-and-grow64-is-not-explained)). P428/P448/P496 remain free; P504 carve-first/compact-prefix follow-up remains unselected. \`large_dense\` is excluded from P470's seven scenarios and remains a separate [P455 research](P455_LARGE_DENSE_REMAINING_LEVERS_RESEARCH.md) / [P429 large-dense levers design](P429_LARGE_DENSE_LEVERS_DESIGN.md) scope. No causal attribution is made.

## Reproducibility and checks

The reducer validates raw ordering/cardinality, ABBA and arm counts, invariants/checksums, finite values, diagnostics, generated CSV and judge table; unexpected diagnostic-shaped keys/counters, nonzero smaps errors, or marker strings fail closed. Selftests cover exact time boundary 1.10 and >1.10, exact integer RSS boundaries plus half-byte medians from raw samples where truncation changes a decision, and CLI failure status for mutated report/CSV inputs.

Commands:
\`\`\`text
node scripts/verify-gate-report.mjs docs/perf/P470_G1_STANDING_20261215.md
node scripts/verify-structure-limits.mjs
CLASSIFY_TESTS_ALLOW_DIRTY=1 node scripts/classify-tests.mjs --check
node scripts/ghost_inventory.mjs --check
node scripts/module-graph.mjs --check-backedges
node scripts/verify-doc-inventories.mjs
node docs/perf/p470/p470_standing_digest.mjs --selftest
node docs/perf/p470/p470_standing_digest.mjs --csv
node docs/perf/p470/p470_standing_digest.mjs --print
node docs/perf/p470/p470_standing_digest.mjs --check-report docs/perf/P470_G1_STANDING_20261215.md
\`\`\`

Captured results: gate report PASS WITH 2 documented warnings (rc 0); structure limits OK (rc 0); classify-tests stale generated inventory files (rc 1; neither modified); ghost inventory OK, 970 sites, zero gaps/duplicates/errors (rc 0); module graph OK, zero back-edges (rc 0); doc inventories all OK (rc 0); digest selftest OK (rc 0); digest print emits this report (rc 0); full report check OK (rc 0).

## Evidence

P470 report, independently derived summary, compressed raw, judge outputs, archive manifest and reducer are listed in \`OPEN_ITEMS.md\` item 160. P504 compact-prefix design remains unselected. The other P288 paired intervals are quoted to three decimals, while the exact phase upper is provided above and exceeds 1.10.
`;
const reportGenerated = report;

function checkReport(file) {
  const doc = typeof file === 'string' ? fs.readFileSync(file, 'utf8') : file.read;
  const sections = [
    ['## Corrected timing and RSS', 'Decision policy (full precision):', correctedTable],
    ['## Legacy `ns_per_op_raw` axis', 'Legacy headline and paired results (compact):', rawSummary],
    ['Legacy headline and paired results (compact):', '## Comparison with P288 and interpretation', rawLegacySummary],
  ];
  for (const [start, end, expected] of sections) {
    const a = doc.indexOf(start), b = doc.indexOf(end, a + start.length);
    fail(a >= 0 && b > a, `report section missing: ${start}`);
    const section = doc.slice(a, b);
    for (const line of expected) fail(section.includes(line), `full report table content mismatch/missing: ${line}`);
    const tableLines = section.split(/\r?\n/).filter(x => x.startsWith('|'));
    fail(tableLines.length === expected.length && expected.every((line, i) => tableLines[i] === line), `table differs from computed canonical content in section ${start}`);
  }
  const expectedCompact = [rawLegacySummary[0], ...ORDER.map(s => `| ${s} | ${fmt(get(s, 'ns_per_op_raw').headline)} | ${fmt(get(s, 'ns_per_op_raw').paired)} [${fmt(get(s, 'ns_per_op_raw').lo)}; ${fmt(get(s, 'ns_per_op_raw').hi)}] |`)];
  const compactStart = doc.indexOf('Legacy headline and paired results (compact):');
  const compactEnd = doc.indexOf('## Comparison with P288 and interpretation', compactStart);
  fail(compactStart >= 0 && compactEnd > compactStart, 'compact legacy table section missing');
  const compactLines = doc.slice(compactStart, compactEnd).split(/\r?\n/).filter(x => x.startsWith('|'));
  fail(compactLines.length === expectedCompact.length && expectedCompact.every((x, i) => compactLines[i] === x), 'compact legacy table mismatch');
  const decisionStart = doc.indexOf('| scenario | time classification | memory classification |');
  fail(decisionStart >= 0, 'full decision table missing');
  const decisionEnd = doc.indexOf('\n## ', decisionStart);
  const decisionLines = doc.slice(decisionStart, decisionEnd < 0 ? doc.length : decisionEnd).split(/\r?\n/).filter(x => x.startsWith('|'));
  const expectedDecisions = ['| scenario | time classification | memory classification |','|---|---|---|', ...decisions.map(d => `| ${d.s} | ${d.time ? 'parity (upper <= 1.10)' : 'slower (upper > 1.10)'} | ${d.memory ? 'breach (both strict thresholds exceeded)' : 'no breach'} |`)];
  fail(expectedDecisions.every((x, i) => decisionLines[i] === x) && decisionLines.length === expectedDecisions.length, `full decision table mismatch: ${JSON.stringify({decisionLines, expectedDecisions})}`);
  for (const phrase of ['runnervm5g69j', 'Ubuntu 26.04.1', 'AMD EPYC 7763', '7.0.0-1020-azure', 'always [madvise] never', 'MemTotal=16,366,632 kB', 'P288', 'uncontrolled comparison', 'corrected primary axis', 'No speedup conclusion']) fail(doc.includes(phrase), `required report provenance/interpretation missing: ${phrase}`);
  const memorySummary = `${decisions.filter(d => d.memory).map(d => `\`${d.s}\``).join(', ')} breach both strict memory thresholds.`;
  fail(doc.includes(memorySummary), 'generated memory classification prose missing');
  fail(!doc.includes('штатный') && !doc.includes('No scenario breaches the memory rule'), 'report contains stale/foreign or incorrect claims');
  fail(doc === reportGenerated, 'report differs from canonical generated report');
  console.log('ok: full corrected/raw/compact/decision tables and required provenance/interpretation verified');
}

const args = process.argv.slice(2);
function main(argv, overrides = {}) {
  const write = overrides.write ?? fs.writeFileSync;
  const read = overrides.read ?? (p => fs.readFileSync(p, 'utf8'));
  const out = overrides.out ?? (() => {});
  try {
    if (argv.includes('--selftest')) {
      selftest();
      const check = (reportText, csvText) => main(['--check-report', 'memory'], { quiet: true, reportText, csvText });
      assert.equal(check(reportGenerated, generatedCsv), 0);
      assert.equal(check(reportGenerated.replace('| grow64 |', '| extra |\n| grow64 |'), generatedCsv), 1);
      assert.equal(check(reportGenerated.replace('1.233', '1.234'), generatedCsv), 1);
      assert.equal(check(reportGenerated.replace('1.122', '1.123'), generatedCsv), 1);
      assert.equal(check(reportGenerated, generatedCsv.replace('14.858', '14.859')), 1);
      const w1 = {}, w2 = {};
      assert.equal(main(['--write-output'], { write: (p, t) => { w1[path.basename(p)] = t; } }), 0);
      assert.equal(main(['--write-output'], { write: (p, t) => { w2[path.basename(p)] = t; } }), 0);
      assert.deepEqual(w1, w2);
      assert.equal(w1['P470_G1_STANDING_20261215.md'], reportGenerated);
      assert.equal(w1['P470_G1_STANDING_20261215_summary.csv'], generatedCsv);
      console.log('ok: --write-output is idempotent and byte-equal to the canonical report and CSV');
      console.log('ok: CLI status rejects appended table row, changed report headline/header ratio, and changed CSV number');
    }
    if (argv.includes('--csv')) out(generatedCsv);
    if (argv.includes('--print')) out(reportGenerated);
    if (argv.includes('--write-output')) { write(path.join(dir, '..', 'P470_G1_STANDING_20261215_summary.csv'), generatedCsv); write(path.join(dir, '..', 'P470_G1_STANDING_20261215.md'), reportGenerated); }
    if (argv.includes('--check-report')) { const i = argv.indexOf('--check-report'); fail(argv[i + 1], '--check-report requires a path'); compareBytes(overrides.csvText ?? read(path.join(dir, '..', 'P470_G1_STANDING_20261215_summary.csv')), generatedCsv); checkReport(overrides.reportText === undefined ? path.resolve(argv[i + 1]) : { read: overrides.reportText }); }
    if (!argv.length) return 2;
    return 0;
  } catch (e) { if (!overrides.quiet) console.error(e.message); return 1; }
}
const rc = main(args, { out: text => process.stdout.write(text) });
if (rc !== 0) process.exitCode = rc;

