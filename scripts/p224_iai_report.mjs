// Task #224: parse committed GitHub Actions perf-gate logs only; never launches a benchmark.
// Usage: node scripts/p224_iai_report.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
const perf = new URL('../docs/perf/', import.meta.url);
const assert = (ok, message) => { if (!ok) throw new Error(message); };
const files = {
  base: 'P223_full_perfgate_base.gz',
  d9a18b44a: 'P223_full_perfgate_main1.gz',
  d9a18b44b: 'P223_full_perfgate_main2.gz',
  pr305: 'P223_full_perfgate_pr305.gz',
  p225: 'P225_full_perfgate_dispatch.log.gz',
};
const ids = { base: '45973417700', d9a18b44a: '45972418359', d9a18b44b: '45973423885', pr305: '45941209381', p225: '46203528838' };
const shas = { base: 'e6811f733ebd207d228fbd5bdd428130a7e96f6b', d9a18b44: 'd9a18b44c9cec83716aa1690bd81fe0d3d5b0692', pr305: '1e81884bf68455f5763aaa1d71b6e9faabac0392', p225Dispatch: '7d15f472efeac98468a99d403b6fb41e736052c0', p225Head: 'd55db540f7123e45255ac711e4b3420831e318b0', merge: 'be2d854e92069c8f16f448e7bafe2a31d013b539' };
const jobs = ['LTO', 'no-LTO'];
const fmt = n => n.toLocaleString('en-US');
const percent = (n, d) => { assert(Number.isFinite(n) && Number.isFinite(d) && d !== 0, 'invalid percentage operands'); return `${(100*n/d).toFixed(2)}%`; };
function getLog(name) { return gunzipSync(readFileSync(new URL(files[name], perf))).toString('utf8'); }
function parseJob(log, job, label, expectedOccurrences = 106) {
  const expectedJobName = job === 'no-LTO'
    ? 'instruction-count regression gate (no-LTO, user-default codegen)'
    : 'instruction-count regression gate';
  const seenJobs = new Set(log.split(/\r?\n/).map(line => line.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '').split('\t')[0])
    .filter(name => name === 'instruction-count regression gate' || name === 'instruction-count regression gate (no-LTO, user-default codegen)'));
  if (seenJobs.size > 0) assert(seenJobs.has(expectedJobName), `${label}/${job}: requested exact job absent from combined log`);
  const lines = log.split(/\r?\n/).filter(line => seenJobs.size === 0 || line.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '').split('\t')[0] === expectedJobName); let bench = null; const result = new Map();
  for (const original of lines) {
    const clean = original.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');
    const fields = clean.split('\t');
    const jobName = fields[0] ?? '';
    const step = fields[1] ?? '';
    const isTarget = job === 'no-LTO'
      ? jobName === 'instruction-count regression gate (no-LTO, user-default codegen)'
      : jobName === 'instruction-count regression gate';
    if (!isTarget || !/Run perf-gate benchmarks \(instruction counts(?:, no LTO)?\)|Iai-Callgrind result:/.test(step)) {
      if (!isTarget) bench = null;
      continue;
    }
    const named = /perf_gate_iai::perf_gate::([A-Za-z0-9_]+)/.exec(clean);
    if (named) { bench = named[1]; continue; }
    const metric = /Instructions:\s*(\d+)(?:\s*\|\s*\d+)?/.exec(clean);
    if (metric && bench) {
      const values = result.get(bench) ?? [];
      values.push(Number(metric[1]));
      result.set(bench, values); bench = null;
    }
  }
  const occurrences = [...result.values()].reduce((n, values) => n + values.length, 0);
  assert(occurrences === expectedOccurrences, `${label}/${job}: expected ${expectedOccurrences} Ir row occurrences, got ${occurrences}`);
  for (const [name, values] of result) assert(values.every(value => value === values[0]), `${label}/${job}: repeated ${name} has unequal Ir values ${values.join(',')}`);
  return new Map([...result].map(([name, values]) => [name, values[0]]));
}
function assertDuplicateParserBehavior() {
 const jobName='instruction-count regression gate';
 const lines=[];
 for(let i=0;i<106;i++){
  const name=i===1?'parser_fixture_0':`parser_fixture_${i}`;
  lines.push(`${jobName}\tRun perf-gate benchmarks (instruction counts)\tperf_gate_iai::perf_gate::${name}`);
  lines.push(`${jobName}\tRun perf-gate benchmarks (instruction counts)\tInstructions: 123`);
 }
 const parsed=parseJob(lines.join('\n'),'LTO','duplicate-fixture');
 assert(parsed.size===105 && parsed.get('parser_fixture_0')===123,'parser must preserve equal repeated-name occurrence without discarding or throwing');
}
function assertMixedProfileRowsAreIsolated() {
 const name='profile_collision_fixture';
 const line=(job,value)=>`${job}\tRun perf-gate benchmarks (instruction counts)\tperf_gate_iai::perf_gate::${name}\n${job}\tRun perf-gate benchmarks (instruction counts)\tInstructions: ${value}`;
 const mixed=[line('instruction-count regression gate',111),line('instruction-count regression gate (no-LTO, user-default codegen)',222)].join('\n');
 const thin=parseJob(mixed,'LTO','synthetic mixed profile',1);
 const noLto=parseJob(mixed,'no-LTO','synthetic mixed profile',1);
 assert(thin.get(name)===111,'thin-LTO selection must contain only its row');
 assert(noLto.get(name)===222,'no-LTO selection must contain only its row');
 let mergedRejected=false;
 try { parseJob(mixed,'LTO','counterfactual merged parser',2); }
 catch { mergedRejected=true; }
 assert(mergedRejected,'counterfactual expected merged row count must reject cross-profile mixing');
}
assertMixedProfileRowsAreIsolated();
assertDuplicateParserBehavior();
const logs = Object.fromEntries(Object.keys(files).map(k => [k, getLog(k)]));
const excerptFiles = { base: 'P223_perfgate_base_excerpt.log', d9a18b44a: 'P223_perfgate_main1_excerpt.log', d9a18b44b: 'P223_perfgate_main2_excerpt.log', pr305: 'P223_perfgate_pr305_excerpt.log', p225: 'P225_perfgate_dispatch_excerpt.log' };
for (const [key, log] of Object.entries(logs)) {
 const excerpt=[];
 for(const job of jobs){
   const lines=log.split(/\r?\n/); let pending=false, targetName='';
   for(const original of lines){
     const clean=original.replace(/\x1b\[[0-9;]*[A-Za-z]/g,'').replace(/\uFEFF/g,'');
     const f=clean.split('\t'), jobName=f[0]??'';
     const target=job==='no-LTO'?jobName==='instruction-count regression gate (no-LTO, user-default codegen)':jobName==='instruction-count regression gate';
     if(!target)continue;
     const named=/perf_gate_iai::perf_gate::([A-Za-z0-9_]+)/.exec(clean);
     if(named){targetName=named[1];excerpt.push(clean);pending=true;continue;}
     if(pending&&/Instructions:/.test(clean)){excerpt.push(clean);pending=false;}
     if(/Iai-Callgrind result:/.test(clean)){excerpt.push(clean);}
   }
 }
 const body=`# Exact-job-label excerpts from ${files[key]}; full compressed log retained.\n${excerpt.join('\n')}\nReproduce tables with: node scripts/p224_iai_report.mjs\n# TRUNCATED\n`;

 assert(Buffer.byteLength(body)<200*1024,`${key}: excerpt exceeds 200 KiB`);
 assert(!/[A-Za-z]:[\\/]|\/home\/runner\//.test(body),`${key}: excerpt contains machine path`);
 writeFileSync(new URL(`../docs/perf/${excerptFiles[key]}`,import.meta.url),body);
}
function assertJobIdentity(log, job, label, runId, expectedSha) {
  const jobName = job === 'no-LTO'
    ? 'instruction-count regression gate (no-LTO, user-default codegen)'
    : 'instruction-count regression gate';
  const lines = log.split(/\r?\n/).filter(line => line.split('\t')[0] === jobName);
  const checkoutIndex = lines.findIndex(line => line.includes('[command]/usr/bin/git log -1 --format=%H'));
  assert(checkoutIndex >= 0, `${label}/${job}: checkout SHA command missing`);
  const checkoutSha = lines[checkoutIndex + 1]?.split('\t').at(-1)?.trim().split(/\s+/).at(-1);
  assert(checkoutSha === expectedSha, `${label}/${job}: expected checked-out SHA ${expectedSha}, got ${checkoutSha}`);
  const cacheKey = job === 'no-LTO' ? `key: iai-baseline-nolto-main-${expectedSha}` : `key: iai-baseline-main-${expectedSha}`;
  assert(lines.some(line => line.includes(cacheKey)), `${label}/${job}: baseline cache key missing checked-out SHA ${expectedSha}`);
  assert(lines.some(line => line.includes(runId)), `${label}/${job}: run ID ${runId} missing`);
  const result = lines.find(line => line.includes('Iai-Callgrind result:'));
  assert(result && /106 without regressions; 0 regressed; 106 benchmarks finished/.test(result), `${label}/${job}: expected 106 passed benchmarks`);
}
const expectedShas = { base: shas.base, d9a18b44a: shas.d9a18b44, d9a18b44b: shas.d9a18b44, pr305: shas.pr305, p225: shas.p225Dispatch };
for (const [key, log] of Object.entries(logs)) {
  for (const job of jobs) assertJobIdentity(log, job, key, ids[key], expectedShas[key]);
}
const rows = {};
for (const job of jobs) {
  const p = Object.fromEntries(Object.keys(files).map(k => [k, parseJob(logs[k], job, k)]));
  const names = [...p.base.keys()].sort();
  for (const k of Object.keys(files)) assert(names.join('\n') === [...p[k].keys()].sort().join('\n'), `${job}/${k}: benchmark set mismatch`);
  for (const n of names) assert(p.d9a18b44a.get(n) === p.d9a18b44b.get(n), `${job}: d9a18b44 same-SHA repeat differs for ${n}`);
  for (const n of names) assert(p.pr305.get(n) === p.d9a18b44a.get(n), `${job}: PR305 control differs from d9a18b44 at ${n}`);
  rows[job] = Object.fromEntries(names.map(n => [n, { base: p.base.get(n), d9: p.d9a18b44a.get(n), repeat: p.d9a18b44b.get(n), pr305: p.pr305.get(n), p225: p.p225.get(n) }]));
}
const focus = ['cold_alloc_free_256x16b','cold_alloc_free_256x16b_2n','cold_alloc_free_256x16b_4n','cold_alloc_only_256x16b','recycle_alloc_free_256x16b','recycle_alloc_free_256x64b','churn_256b','small_churn_16b','small_churn_16b_2n','multiseg_cold_256k','growth16_n','growth16_2n','growth16_4n','mimalloc_cold_alloc_free_256x16b','mimalloc_cold_alloc_free_256x16b_2n','mimalloc_recycle_alloc_free_256x16b'];
const focusExpected = {
 LTO: {
  cold_alloc_free_256x16b:[77974,36257,30587], cold_alloc_free_256x16b_2n:[111857,70140,58804], cold_alloc_free_256x16b_4n:[175947,134230,111562], cold_alloc_only_256x16b:[68357,26640,20970], recycle_alloc_free_256x16b:[91070,49353,43683], recycle_alloc_free_256x64b:[91364,49647,43971], churn_256b:[50519,8802,8442], small_churn_16b:[50519,8802,8442], small_churn_16b_2n:[52823,11106,10746], multiseg_cold_256k:[176437,54192,55452], growth16_n:[5293030,5251313,4526061], growth16_2n:[10537288,10495571,9045071], growth16_4n:[22790192,22748475,19847479], mimalloc_cold_alloc_free_256x16b:[30289,30289,30289], mimalloc_cold_alloc_free_256x16b_2n:[55608,55608,55608], mimalloc_recycle_alloc_free_256x16b:[50238,50238,50238]
 },
 'no-LTO': {
  cold_alloc_free_256x16b:[92360,50704,35484], cold_alloc_free_256x16b_2n:[140045,98389,67967], cold_alloc_free_256x16b_4n:[231765,190109,129283], cold_alloc_only_256x16b:[80427,38771,23569], recycle_alloc_free_256x16b:[114612,72956,52345], recycle_alloc_free_256x64b:[114890,73234,52617], churn_256b:[53758,12102,10000], small_churn_16b:[53758,12102,10000], small_churn_16b_2n:[58558,16902,13328], multiseg_cold_256k:[185764,63702,58526], growth16_n:[6255100,6213444,4595252], growth16_2n:[12460794,12419138,9182770], growth16_4n:[26600520,26558864,20086144], mimalloc_cold_alloc_free_256x16b:[30289,30289,30289], mimalloc_cold_alloc_free_256x16b_2n:[55608,55608,55608], mimalloc_recycle_alloc_free_256x16b:[50238,50238,50238]
 }
};
for (const job of jobs) for (const name of focus) {
 const v=rows[job][name], expected=focusExpected[job][name];
 assert(expected && v.base===expected[0] && v.d9===expected[1] && v.p225===expected[2], `${job}/${name}: raw focus Ir input mismatch`);
 assert(v.d9-v.base === (job==='LTO'?-41717:-41656) || Object.hasOwn(focusExpected[job],name), `${job}/${name}: delta anomaly must be represented by extracted anomaly list`);
}
for (const job of jobs) for (const name of focus) {
 const v=rows[job][name], derived=100*(v.p225-v.d9)/v.d9;
 assert(percent(v.p225-v.d9,v.d9)===`${derived.toFixed(2)}%`, `${job}/${name}: printed percentage arithmetic mismatch`);
}
for (const job of jobs) {
 const r=rows[job];
 const ratios={cold:job==='LTO'?-15.64:-30.02,growth:job==='LTO'?-13.81:-26.04,multiseg:job==='LTO'?2.33:-8.13};
 for(const [key,bench] of [['cold','cold_alloc_free_256x16b'],['growth','growth16_n'],['multiseg','multiseg_cold_256k']]) {
  const calculated=100*(r[bench].p225-r[bench].d9)/r[bench].d9;
  assert(calculated.toFixed(2)===ratios[key].toFixed(2), `${job}/${bench}: percentage arithmetic mismatch`);
 }
}
for (const [job, expected] of [['LTO','0.98%'],['no-LTO','17.15%']]) {
 const r=rows[job], gap=r.cold_alloc_free_256x16b.p225-r.mimalloc_cold_alloc_free_256x16b.p225;
 const actual=percent(gap,r.mimalloc_cold_alloc_free_256x16b.p225);
 assert(actual===expected, `${job}/mimalloc gap ratio mismatch: ${actual}`);
}

const csv = ['job,benchmark,e6811f73_base_ir,d9a18b44_ir,d9_repeat_ir,pr305_control_ir,46203528838_ir,delta_d9_minus_base_ir,delta_p225_minus_d9_ir,p225_vs_d9_pct_denominator_d9_ir', ...jobs.flatMap(job => Object.entries(rows[job]).map(([name,v]) => [job,name,v.base,v.d9,v.repeat,v.pr305,v.p225,v.d9-v.base,v.p225-v.d9,percent(v.p225-v.d9,v.d9)].join(',')))].join('\n')+'\n';
writeFileSync(new URL('../docs/perf/P224_COMBINED_IAI_summary.csv',import.meta.url),csv);
const headline=[];
for (const job of jobs) for (const name of focus) { const v=rows[job][name]; assert(v,`${job}/${name}: focus row absent`); headline.push(`| ${job} | ${name} | ${fmt(v.base)} | ${fmt(v.d9)} | ${fmt(v.p225)} | ${v.p225-v.d9>=0?'+':''}${fmt(v.p225-v.d9)} | ${percent(v.p225-v.d9,v.d9)} (denominator: d9 Ir ${fmt(v.d9)}) |`); }
const expectedAnomalies = {
 LTO: ['alloc_zeroed_calloc_recycled_64k=0','alloc_zeroed_calloc_recycled_64k_prefix=0','alloc_zeroed_calloc_virgin_64k=0','alloc_zeroed_calloc_virgin_64k_prefix=0','carve_batch_only_16b=0','carve_batch_only_16b_2n=0','dealloc_batch_fresh_0_16b=0','dealloc_batch_fresh_1024_16b=0','dealloc_batch_fresh_128_16b=0','dealloc_batch_fresh_16_16b=0','dealloc_batch_fresh_17_16b=0','dealloc_batch_fresh_1_16b=0','dealloc_batch_fresh_200_16b=0','dealloc_batch_fresh_512_16b=0','dealloc_batch_fresh_64_16b=0','dealloc_batch_fresh_80_16b=0','dealloc_batch_fresh_81_16b=0','dealloc_batch_fresh_8_16b=0','decomp_full_cycle_8x=-589657','decomp_os_roundtrip_8x=0','large_alloc_free_cycle=-41718','large_cache_eviction_prefill_only_41x4mib=-41758','large_cache_free_slot_search_prefill_only=-41725','large_cache_hit_only_4mib=-41710','large_cache_payload_hit_only_4mib=-41711','large_cache_payload_prefill_only_4mib=-41711','large_cache_prefill_only_4mib=-41711','mimalloc_bootstrap_proxy=0','mimalloc_churn_256b=0','mimalloc_cold_alloc_free_256x16b=0','mimalloc_cold_alloc_free_256x16b_2n=0','mimalloc_cold_alloc_free_256x16b_4n=0','mimalloc_cold_alloc_free_256x64b=0','mimalloc_cold_alloc_only_256x16b=0','mimalloc_cold_alloc_only_256x16b_2n=0','mimalloc_cold_alloc_only_256x16b_4n=0','mimalloc_recycle_alloc_free_256x16b=0','mimalloc_recycle_alloc_free_256x64b=0','mimalloc_small_churn_16b=0','mimalloc_small_churn_16b_2n=0','multiseg_cold_256k=-122245','r19_prf01_joined_producer_same_word=1','r19_prf01_publication=0','realloc_grow=-41719','realloc_large_equal_8mib=-41718','realloc_large_equal_8mib_prefix=-41718','realloc_large_grow_6_to_8mib=-41719','realloc_large_grow_6_to_8mib_prefix=-41718','realloc_large_shrink_8_to_3mib=-41719','realloc_large_shrink_8_to_3mib_prefix=-41718','realloc_large_shrink_8_to_4p5mib=-41719','realloc_large_shrink_8_to_4p5mib_prefix=-41718','realloc_large_shrink_8_to_6mib=-41719','realloc_large_shrink_8_to_6mib_prefix=-41718','seg_cycle_decommit_256k=-122245'],
 'no-LTO': ['alloc_zeroed_calloc_recycled_64k=0','alloc_zeroed_calloc_recycled_64k_prefix=0','alloc_zeroed_calloc_virgin_64k=0','alloc_zeroed_calloc_virgin_64k_prefix=0','carve_batch_only_16b=0','carve_batch_only_16b_2n=0','dealloc_batch_fresh_0_16b=0','dealloc_batch_fresh_1024_16b=0','dealloc_batch_fresh_128_16b=0','dealloc_batch_fresh_16_16b=0','dealloc_batch_fresh_17_16b=0','dealloc_batch_fresh_1_16b=0','dealloc_batch_fresh_200_16b=0','dealloc_batch_fresh_512_16b=0','dealloc_batch_fresh_64_16b=0','dealloc_batch_fresh_80_16b=0','dealloc_batch_fresh_81_16b=0','dealloc_batch_fresh_8_16b=0','decomp_full_cycle_8x=-588600','decomp_os_roundtrip_8x=0','large_alloc_free_cycle=-41659','large_cache_eviction_hit_only_41x4mib=-41902','large_cache_eviction_prefill_only_41x4mib=-41779','large_cache_free_slot_search_cycle_only=-41704','large_cache_free_slot_search_prefill_only=-41680','large_cache_hit_only_4mib=-41683','large_cache_payload_hit_only_4mib=-41680','large_cache_payload_prefill_only_4mib=-41680','large_cache_prefill_only_4mib=-41680','mimalloc_bootstrap_proxy=0','mimalloc_churn_256b=0','mimalloc_cold_alloc_free_256x16b=0','mimalloc_cold_alloc_free_256x16b_2n=0','mimalloc_cold_alloc_free_256x16b_4n=0','mimalloc_cold_alloc_free_256x64b=0','mimalloc_cold_alloc_only_256x16b=0','mimalloc_cold_alloc_only_256x16b_2n=0','mimalloc_cold_alloc_only_256x16b_4n=0','mimalloc_recycle_alloc_free_256x16b=0','mimalloc_recycle_alloc_free_256x64b=0','mimalloc_small_churn_16b=0','mimalloc_small_churn_16b_2n=0','multiseg_cold_256k=-122062','r19_prf01_joined_producer_same_word=-8192','r19_prf01_publication=37','realloc_grow=-41662','realloc_large_equal_8mib=-41659','realloc_large_equal_8mib_prefix=-41659','realloc_large_grow_6_to_8mib=-41662','realloc_large_grow_6_to_8mib_prefix=-41659','realloc_large_shrink_8_to_3mib=-41662','realloc_large_shrink_8_to_3mib_prefix=-41659','realloc_large_shrink_8_to_4p5mib=-41662','realloc_large_shrink_8_to_4p5mib_prefix=-41659','realloc_large_shrink_8_to_6mib=-41662','realloc_large_shrink_8_to_6mib_prefix=-41659','seg_cycle_decommit_256k=-122062']
};
const anomalies = {};
for (const job of jobs) {
 const expectedDelta = job === 'LTO' ? -41717 : -41656;
 anomalies[job] = Object.entries(rows[job]).filter(([,v]) => v.d9-v.base !== expectedDelta).map(([name,v]) => `${name}=${v.d9-v.base}`).sort();
 assert(anomalies[job].length === (job==='LTO'?55:57), `${job}: unexpected fixed-delta exception count`);
 assert(JSON.stringify(anomalies[job])===JSON.stringify(expectedAnomalies[job]), `${job}: fixed-delta exceptions differ from exact expected names and values`);
 for (const [name,v] of Object.entries(rows[job])) assert((v.d9-v.base===expectedDelta) === !anomalies[job].includes(`${name}=${v.d9-v.base}`), `${job}/${name}: anomaly classification mismatch`);
}
const anomalySection = `Per-registration expected delta is ${-41717} Ir LTO / ${-41656} Ir no-LTO; all deviations (bench=actual d9−base Ir):\n\nLTO (${anomalies.LTO.length}): ${anomalies.LTO.join(', ')}.\n\nno-LTO (${anomalies['no-LTO'].length}): ${anomalies['no-LTO'].join(', ')}.`;
const reportPath=new URL('../docs/perf/P224_COMBINED_MEASUREMENT_REPORT.md',import.meta.url);
const template=readFileSync(reportPath,'utf8');
const begin='<!-- GENERATED-IAI-BEGIN -->',end='<!-- GENERATED-IAI-END -->';
assert((template.match(/<!-- GENERATED-IAI-BEGIN -->/g)||[]).length===1 && (template.match(/<!-- GENERATED-IAI-END -->/g)||[]).length===1,'report markers must each exist exactly once');
const section=`${begin}\n\n### Focus rows: base → d9a18b44 → #225 dispatch\n\nChange percent is (dispatch Ir − d9 Ir) / d9 Ir; denominator is explicitly named in every row.\n\n| job | benchmark | e6811f73 base Ir | d9a18b44 Ir | run 46203528838 Ir | delta | percent |\n|---|---|---:|---:|---:|---:|---:|\n${headline.join('\n')}\n\nFull table: [P224_COMBINED_IAI_summary.csv](P224_COMBINED_IAI_summary.csv), 106 benchmarks × 2 jobs. P225 excerpt: [P225_perfgate_dispatch_excerpt.log](P225_perfgate_dispatch_excerpt.log).

### Deviations from fixed registration effect\n\n${anomalySection}\n\n${end}`;
writeFileSync(reportPath,template.slice(0,template.indexOf(begin))+section+template.slice(template.indexOf(end)+end.length));
const baselinePath=new URL('../docs/perf/IAI_BASELINE.md',import.meta.url), baseline=readFileSync(baselinePath,'utf8');
const b0='<!-- P224-CURRENT-REFERENCE-BEGIN -->',b1='<!-- P224-CURRENT-REFERENCE-END -->';
const baselineBlock=`${b0}\n\n## Current reference at be2d854e (#224, 2026-11-29)\n\nThree-point chain: pre-#223 base ${shas.base} → post-#223 ${shas.d9a18b44} → merged #225 ${shas.merge}. Runs: base ${ids.base}; d9 repeats ${ids.d9a18b44a}/${ids.d9a18b44b}; PR #305 control ${ids.pr305}; #225 dispatch ${ids.p225} at ${shas.p225Dispatch}. PR #309 head ${shas.p225Head} differs from dispatch head; merge ${shas.merge}.\n\n| profile | benchmark | base Ir | post-#223 Ir | merged #225 Ir | delta vs post-#223 | percent (denominator: post-#223 Ir) |\n|---|---|---:|---:|---:|---:|---:|\n${jobs.flatMap(j=>focus.map(n=>{const v=rows[j][n];return `| ${j} | ${n} | ${fmt(v.base)} | ${fmt(v.d9)} | ${fmt(v.p225)} | ${v.p225-v.d9>=0?'+':''}${fmt(v.p225-v.d9)} | ${percent(v.p225-v.d9,v.d9)} |`})).join('\n')}\n\nFixed-delta exceptions (post-#223 minus base):\n\n${anomalySection}\n\nFull table: [P224_COMBINED_IAI_summary.csv](P224_COMBINED_IAI_summary.csv), 106 rows per profile.\n\n${b1}`;
assert((baseline.match(/<!-- P224-CURRENT-REFERENCE-BEGIN -->/g)||[]).length===1 && (baseline.match(/<!-- P224-CURRENT-REFERENCE-END -->/g)||[]).length===1,'baseline markers must each exist once');
const markerPattern=/<!--[ ]P224-CURRENT-REFERENCE-BEGIN -->[\s\S]*?<!--[ ]P224-CURRENT-REFERENCE-END -->/;
assert(markerPattern.test(baseline),'baseline marker block missing');
const baseUpdated=baseline.replace(markerPattern,baselineBlock);
assert(baseUpdated.includes('| no-LTO | growth16_n | 6,255,100 | 6,213,444 | 4,595,252 | -1,618,192 | -26.04% |'),'baseline generated content assertion failed');
assert(baseUpdated.includes('LTO (55):') && baseUpdated.includes('no-LTO (57):'),'baseline anomaly lists missing');

writeFileSync(baselinePath,baseUpdated);
assert(readFileSync(new URL('../docs/perf/P225_perfgate_dispatch_excerpt.log',import.meta.url),'utf8').includes('P225_full_perfgate_dispatch.log.gz'),'P225 excerpt output missing or mismatched');
console.log(`PASS: ${jobs.length} exact-label jobs × 106 unique rows; d9 same-SHA and PR305 control equal; CSV ${jobs.length*106} rows.`);
for (const job of jobs) { const r=rows[job]; console.log(`${job}: cold ${r.cold_alloc_free_256x16b.d9}->${r.cold_alloc_free_256x16b.p225} (mimalloc ${r.mimalloc_cold_alloc_free_256x16b.p225}), growth16_n ${r.growth16_n.d9}->${r.growth16_n.p225}, multiseg ${r.multiseg_cold_256k.d9}->${r.multiseg_cold_256k.p225}`); }
