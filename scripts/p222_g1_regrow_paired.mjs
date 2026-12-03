// Task #222 decision gate: actual G1 partial-shrink/regrow workload, paired A/B/B/A.
import { mkdirSync, writeFileSync, copyFileSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
const args = process.argv.slice(2);
const arg = (key, fallback) => { const i=args.indexOf(key); return i < 0 ? fallback : args[i+1]; };
const pairs = Number(arg('--pairs','20')), seed = Number(arg('--seed','1')), scale = Number(arg('--scale','0.5'));
if (!Number.isInteger(pairs) || pairs < 1 || !Number.isSafeInteger(seed) || !(scale > 0 && scale <= 2)) throw new Error('invalid pairs/seed/scale');
const root = process.cwd();
if (process.platform !== 'linux') throw new Error('Task #222 paired G1 judge requires Linux');
const run = (cmd, argv, options = {}) => { const r=spawnSync(cmd,argv,{cwd:root,stdio:'inherit',...options}); if(r.error || r.status!==0) throw new Error(`${cmd} failed: ${r.error?.message ?? r.status}`); };
const baseFeatures=['production','alloc-stats','internals','bench-internals'];
// Both arms share the SAME effective feature set: `production` already
// includes `small-pool-adaptive` (task #282), so adding it per-arm would be
// redundant. OFF/ON is a config distinction only (see below).
const effectiveFeatures=[...baseFeatures];
const dir=join(root,'target','p222-g1-paired'); mkdirSync(dir,{recursive:true});
const runsDir=join(dir,'runs'); mkdirSync(runsDir,{recursive:true});
const binaries={};
for (const adaptive of [false,true]) {
  const arm=adaptive?'on':'off';
  // `production` itself now includes `small-pool-adaptive`, so BOTH arms build
  // with the feature present; the OFF arm is selected at build time by the
  // example's `WJ_SMALL_POOL_ADAPTIVE_OFF=1` flag (adaptive ceilings pinned
  // to the same 4 / 16 MiB baseline, i.e. fixed retention, not zero).
  const buildEnv={...process.env};
  delete buildEnv.WJ_SMALL_POOL_ADAPTIVE;
  if(adaptive) delete buildEnv.WJ_SMALL_POOL_ADAPTIVE_OFF; else buildEnv.WJ_SMALL_POOL_ADAPTIVE_OFF='1';
  // Distinct per-arm CARGO_TARGET_DIR: the arms share identical Cargo features
  // and differ only by an env var, so a shared target dir would let the second
  // build reuse the first arm's fingerprint and ship the wrong constant.
  const armTargetDir=join(dir,`target-${arm}`); mkdirSync(armTargetDir,{recursive:true});
  buildEnv.CARGO_TARGET_DIR=armTargetDir;
  run('cargo',['build','--release','--example','g1_wild_judge','--features',effectiveFeatures.join(',')],{env:buildEnv});
  binaries[arm]=join(dir,`g1_wild_judge-${arm}`);
  copyFileSync(join(armTargetDir,'release/examples/g1_wild_judge'),binaries[arm]);
}
const identity=join(dir,'identity.json');
const config=join(dir,'config.json');
writeFileSync(identity,JSON.stringify({scenario:'regrow',arm:'sefer',seed,scale,features_note:{off:effectiveFeatures,on:effectiveFeatures,note:'both arms build with the identical effective feature set (production already includes small-pool-adaptive); OFF/ON differ only by the WJ_SMALL_POOL_ADAPTIVE_OFF config pin'}},null,2));
writeFileSync(config,JSON.stringify({metric:'elapsed_ns',result_format:'result',result_sanity:{key:'elapsed_ns',required:['p222_reuse_delta','p222_pool_req','p222_pool_res','p222_adaptive_ceiling_req','p222_adaptive_ceiling_resolved','p222_pool_after_partial_shrink','p222_post_shrink_rss_kib','seg_reserved','seg_released','p222_seg_reserved_delta','p222_seg_released_delta','user_ms','kernel_ms','faults'],minimums:{elapsed_ns:1,kernel_ms:1},equals:{p222_pool_req:4,p222_pool_res:4}},features_note:{off:effectiveFeatures,on:effectiveFeatures,note:'both arms: identical effective feature set; OFF/ON = config pin only'},arms:{off:{command:binaries.off,args:['regrow','sefer',String(seed),String(scale)]},on:{command:binaries.on,args:['regrow','sefer',String(seed),String(scale)]}}},null,2));
console.log(`measurement command: node scripts/p222_g1_regrow_paired.mjs --pairs ${pairs} --seed ${seed} --scale ${scale}`);
run(process.execPath,[join(root,'scripts/paired-ab-runner.mjs'),'--config',config,'--arms','off,on','--pairs',String(pairs)],{env:{...process.env,PAIRED_AB_OUT_DIR:runsDir}});
const reportPath=readdirSync(runsDir).filter((name)=>name.endsWith('.json')).map((name)=>join(runsDir,name)).sort().at(-1);
if(!reportPath) throw new Error('paired-ab-runner did not preserve a raw report');
const report=JSON.parse(readFileSync(reportPath,'utf8'));
const rows=report.comparisons?.[0]?.raw_process_launches;
if(!Array.isArray(rows) || rows.length!==pairs*4) throw new Error('paired report lacks every raw process launch');
const byBlock=new Map();
for(const row of rows){
  if(row.arm!=='off' && row.arm!=='on') throw new Error(`unexpected arm ${row.arm}`);
  const text=row.launch?.raw_stdout;
  if(typeof text!=='string') throw new Error(`missing raw stdout for ${row.arm} block ${row.block}`);
  const rawLines=text.split(/\r?\n/).filter((line)=>line.startsWith('RESULT '));
  const rawResult=Object.fromEntries(rawLines.map((line)=>{const m=/^RESULT ([a-z0-9_]+)=(\S+)$/.exec(line);if(!m)throw new Error(`malformed RESULT line: ${line}`);return [m[1],/^-?\d+$/.test(m[2])?Number(m[2]):m[2]];}));
  for(const key of ['p222_reuse_delta','p222_pool_req','p222_pool_res','p222_pool_after_partial_shrink','p222_post_shrink_rss_kib','seg_reserved','seg_released','p222_seg_reserved_delta','p222_seg_released_delta','user_ms','kernel_ms','faults']) if(!Number.isFinite(rawResult[key])) throw new Error(`${row.arm} block ${row.block}: missing/invalid RESULT ${key}`);
  if(row.arm==='on' && (!Number.isFinite(rawResult.p222_adaptive_ceiling_req) || !Number.isFinite(rawResult.p222_adaptive_ceiling_resolved))) throw new Error(`${row.arm} block ${row.block}: missing/invalid adaptive RESULT fields`);
  if(!(rawResult.elapsed_ns>0) || !(rawResult.kernel_ms>0)) throw new Error(`${row.arm} block ${row.block}: elapsed/kernel mean must be positive`);
  const jsonLine=text.split(/\r?\n/).find((line)=>line.startsWith('{"scenario":'));
  if(!jsonLine) throw new Error(`missing final G1 JSON for ${row.arm} block ${row.block}`);
  const data=JSON.parse(jsonLine);
  const expected={p222_pool_req:4,p222_pool_res:4,p222_adaptive_ceiling_req:row.arm==='on'?32:4,p222_adaptive_ceiling_resolved:row.arm==='on'?32:4};
  for(const [key,value] of Object.entries(expected)) if(data[key]!==value) throw new Error(`${row.arm} block ${row.block}: ${key}=${data[key]}, expected ${value}`);
  for(const key of ['p222_reuse_delta','p222_pool_req','p222_pool_res','p222_pool_after_partial_shrink','p222_post_shrink_rss_kib','seg_reserved','seg_released','p222_seg_reserved_delta','p222_seg_released_delta','user_ms','kernel_ms','faults']) if(!Number.isFinite(data[key])) throw new Error(`${row.arm} block ${row.block}: missing numeric ${key}`);
  if(row.arm==='on' && (!Number.isFinite(data.p222_adaptive_ceiling_req) || !Number.isFinite(data.p222_adaptive_ceiling_resolved))) throw new Error(`${row.arm} block ${row.block}: missing numeric adaptive fields`);
  if(!(data.p222_post_shrink_rss_kib>0) || data.seg_reserved<0 || data.seg_released<0 || data.user_ms<0 || !(data.kernel_ms>0) || data.faults<0) throw new Error(`${row.arm} block ${row.block}: invalid RSS/OS/CPU/fault/workload metrics`);
  for(const key of ['p222_reuse_delta','p222_pool_req','p222_pool_res','p222_pool_after_partial_shrink','p222_post_shrink_rss_kib','seg_reserved','seg_released','p222_seg_reserved_delta','p222_seg_released_delta','user_ms','kernel_ms','faults']) {
    if(!Number.isFinite(rawResult[key]) || !Number.isFinite(data[key]) || rawResult[key]!==data[key]) throw new Error(`${row.arm} block ${row.block}: raw RESULT ${key} does not match JSON read-back`);
  }
  if(row.arm==='on') for(const key of ['p222_adaptive_ceiling_req','p222_adaptive_ceiling_resolved']) if(rawResult[key]!==data[key]) throw new Error(`${row.arm} block ${row.block}: raw RESULT ${key} does not match JSON read-back`);
  if(data.scenario!=='regrow' || data.seed!==seed || data.scale!==scale || row.launch?.args?.join('|')!==`regrow|sefer|${seed}|${scale}`) throw new Error(`${row.arm} block ${row.block}: workload identity mismatch`);
  if(row.arm==='off' && data.p222_adaptive_ceiling_req!==4) throw new Error(`OFF block ${row.block}: adaptive ceiling not pinned to the 4/16 MiB baseline`);
  if(row.arm==='on' && data.p222_adaptive_ceiling_req!==32) throw new Error(`ON block ${row.block}: adaptive feature not activated`);
  if(row.arm==='on' && (!(data.p222_reuse_delta>0) || !(data.p222_pool_after_partial_shrink>4))) throw new Error(`ON block ${row.block}: retained pool/reuse requirement failed`);
  if(row.arm==='off' && (data.p222_pool_after_partial_shrink>4 || data.p222_adaptive_ceiling_req!==4 || data.p222_adaptive_ceiling_resolved!==4)) throw new Error(`OFF block ${row.block}: fixed/adaptive configuration readback failed`);
  const pair=byBlock.get(row.block)??{off:[],on:[]}; pair[row.arm].push(data); byBlock.set(row.block,pair);
}
const offKernel=[],onKernel=[];let launchCount=0;
for(const [block,pair] of byBlock){
  if(!pair.off.length||pair.off.length!==2||pair.on.length!==2) throw new Error(`block ${block} must have exactly two raw samples per arm`);
  for(let i=0;i<pair.off.length;i++){
    const off=pair.off[i],on=pair.on[i];
    for(const key of ['scenario','seed','scale','checksum']) if(off[key]!==on[key]) throw new Error(`block ${block} sample ${i}: OFF/ON ${key} differs (${off[key]} vs ${on[key]})`);
    if(!(on.p222_pool_after_partial_shrink>4)) throw new Error(`ON block ${block} sample ${i}: retained occupancy did not exceed baseline cap`);
    if(off.p222_pool_after_partial_shrink>4) throw new Error(`OFF block ${block} sample ${i}: occupancy exceeded baseline cap`);
    offKernel.push(off.kernel_ms);onKernel.push(on.kernel_ms);launchCount++;
  }
}
const mean=xs=>xs.reduce((a,b)=>a+b,0)/xs.length;
// Ratio of arithmetic means of kernel_ms over every raw process launch (not a paired-slot ratio).
if(!(mean(onKernel)>0) || !(mean(offKernel)>0)) throw new Error('kernel means must be positive');
console.log(JSON.stringify({paired_summary:{report:reportPath,blocks:byBlock.size,raw_launch_samples_per_arm:launchCount,kernel_ms_ratio_of_all_launch_means:mean(onKernel)/mean(offKernel),raw_report_preserved:true}}));
