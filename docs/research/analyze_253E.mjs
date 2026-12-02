// cargo-free Node analysis for 253E. Reads paired raw.jsonl artifacts and prints,
// per artifact and scenario, arm means over reps AND within-repetition PAIRED
// gaps/ratios. cargo-free; no build, no test, no binary runs.
//
// Usage:
//   node analyze_253E.mjs                      # the six documented default artifacts
//   node analyze_253E.mjs <raw.jsonl> [more…]  # explicit list (paths relative to CWD)
//   node analyze_253E.mjs --report-summary     # compact: one ratio-interval line per
//                                              # artifact × scenario (all fields + Σs)
//                                              # — file args may follow the flag
//
// Pairing key is (artifact, scenario, rep, label, arm): a pair is head×mi or head×base of
// the SAME artifact, SAME scenario, SAME rep — the sefer arms carry labels
// head/ctl/base, the mi arm carries label 'mi'. Rows with different labels or
// different files are NEVER paired; duplicate composite keys abort with the key.
// Ratios are computed per rep as numerator-row/denominator-row; every printed ratio
// carries its exact summed numerator/denominator Σnum/Σden inline.
import fs from 'fs';

const DEFAULT_FILES = [
  '_artifacts/p367/raw.jsonl',                    // primary; byte-identical to committed P257 paired run 46625181939
  '_artifacts/g1-bank-46623409736/raw.jsonl',
  '_artifacts/g1-bank-46619508718/raw.jsonl',
  '_artifacts/g1-bank-46618359250/raw.jsonl',     // p355 rotation (previously omitted)
  '_artifacts/g1-bank-46612794317/raw.jsonl',
  '_artifacts/p308/raw.jsonl',                    // == g1-sidecar-paired-46573987184
];
const SUMMARY = process.argv.includes('--report-summary');
const argFiles = process.argv.slice(2).filter(a => a !== '--report-summary');
const files = argFiles.length ? argFiles : DEFAULT_FILES;
const rows = files.flatMap((f, fi) =>
  fs.readFileSync(f, 'utf8').trim().split('\n').map((l, li) => { const r = JSON.parse(l); r._f = fi; r._l = li; return r; }));

// Duplicate rejection: composite key (artifact, scenario, rep, label, arm) must be unique.
const key = r => `${files[r._f]}|${r.scenario}|${r.rep}|${r.label}|${r.arm}`;
{
  const seen = new Map();
  for (const r of rows) {
    const k = key(r);
    if (seen.has(k))
      throw new Error(`duplicate row key ${k} (lines ${seen.get(k) + 1} and ${r._l + 1}) — refusing to analyze ambiguous data`);
    seen.set(k, r._l);
  }
}

const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
const sd = a => { const m = mean(a); return a.length > 1 ? Math.sqrt(a.reduce((x, y) => x + (y - m) ** 2, 0) / (a.length - 1)) : 0; };
const T11 = 2.2010; // two-sided 95% t, df = 11 (12 reps)
const EXPECTED_PAIRS = 12; // declared data: exactly 12 reps per artifact/scenario/arm-label
function requirePairs(n, fi, s, tag) {
  if (n !== EXPECTED_PAIRS)
    throw new Error(`artifact ${files[fi]} scenario ${s} pair ${tag}: found ${n} complete pairs, expected ${EXPECTED_PAIRS} — refusing to apply df=11 (t=2.2010) to incomplete data (compute t from the actual df instead)`);
}
function gmCI(perRepRatios) {
  const logs = perRepRatios.map(Math.log);
  const ml = mean(logs), sl = sd(logs), n = logs.length;
  return { gm: Math.exp(ml), lo: Math.exp(ml - T11 * sl / Math.sqrt(n)), hi: Math.exp(ml + T11 * sl / Math.sqrt(n)), n };
}

const scenarios = [...new Set(rows.map(r => r.scenario))];
const reps = [...new Set(rows.map(r => r.rep))].sort((a, b) => a - b);
console.log(`rows=${rows.length} scenarios=${scenarios.length} reps=${reps.length} files=${files.length}`);

const fields = ['faults', 'user_ms', 'kernel_ms', 'ns_per_op', 'peak_rss', 'end_rss', 'anon_huge_peak', 'anon_huge_end', 'thp_req', 'thp_res', 'thp_hinted', 'pool_req', 'pool_res', 'ops'];
const PAIRS = [
  ['head/mi', 'head', 'sefer', 'mi', 'mi'],
  ['head/base', 'head', 'sefer', 'base', 'sefer'],
  ['ctl/base', 'ctl', 'sefer', 'base', 'sefer'],
];

const EXPECTED_SCENARIOS = ['growmix', 'wild', 'regrow', 'grow1k', 'grow64', 'phase'];

for (let fi = 0; fi < files.length; fi++) {
  const fr = rows.filter(r => r._f === fi);
  const fname = files[fi].split('/')[1];
  if (!fr.length) throw new Error(`artifact ${files[fi]}: no rows parsed — refusing to continue`);
  const missing = EXPECTED_SCENARIOS.filter(s => !fr.some(r => r.scenario === s));
  if (missing.length)
    throw new Error(`artifact ${files[fi]}: missing scenario(s) ${missing.join(', ')} — all six expected scenarios must be present`);
  for (const s of EXPECTED_SCENARIOS) {
    const sr = fr.filter(r => r.scenario === s);
    if (SUMMARY) console.log(`\n== ${fname} ${s} ==`);
    // arm means (label-specific, never mixed)
    if (!SUMMARY) for (const [tag, label, arm] of [['sefer/head', 'head', 'sefer'], ['sefer/ctl', 'ctl', 'sefer'], ['sefer/base', 'base', 'sefer'], ['mi', 'mi', 'mi']]) {
      const rs = sr.filter(r => r.arm === arm && r.label === label);
      if (!rs.length)
        throw new Error(`artifact ${files[fi]} scenario ${s}: no rows for arm/label ${arm}/${label} — refusing to continue`);
      const line = fields.map(f => {
        const vals = rs.map(r => r[f]).filter(v => v !== undefined);
        return `${f}=${mean(vals).toFixed(1)}±${sd(vals).toFixed(1)}`;
      }).join(' ');
      console.log(`  ${tag}: n=${rs.length} ${line}`);
    }
    // within-rep paired stats (same file+scenario+rep; arms/labels fixed per pair)
    let headMiLine = null;
    for (const [tag, nl, na, dl, da] of PAIRS) {
      const per = { faults: [], user_ms: [], kernel_ms: [], ns_per_op: [] };
      const sums = { faults: [0, 0], user_ms: [0, 0], kernel_ms: [0, 0], ns_per_op: [0, 0] };
      let n = 0;
      for (const rep of reps) {
        const a = sr.find(r => r.rep === rep && r.arm === na && r.label === nl);
        const b = sr.find(r => r.rep === rep && r.arm === da && r.label === dl);
        if (!a || !b) continue;
        n++;
        for (const f of ['faults', 'user_ms', 'kernel_ms', 'ns_per_op']) {
          per[f].push(a[f] / b[f]);
          sums[f][0] += a[f]; sums[f][1] += b[f];
        }
      }
      if (n === 0)
        throw new Error(`artifact ${files[fi]} scenario ${s} pair ${tag}: 0 complete pairs (missing rep rows for ${nl}/${na} or ${dl}/${da}) — refusing to continue`);
      requirePairs(n, fi, s, tag);
      const fmt = arr => { const c = gmCI(arr); return `GM=${c.gm.toFixed(3)} (${c.lo.toFixed(3)}-${c.hi.toFixed(3)}) n=${c.n}`; };
      const sig = f => `[Σ${sums[f][0].toFixed(1)}/Σ${sums[f][1].toFixed(1)}]`;
      if (tag === 'head/mi')
        headMiLine = `  head/mi time ${fmt(per.ns_per_op)} ${sig('ns_per_op')} | user_ms ${fmt(per.user_ms)} ${sig('user_ms')} | kernel_ms ${fmt(per.kernel_ms)} ${sig('kernel_ms')} | faults ${fmt(per.faults)} ${sig('faults')}`;
      if (SUMMARY) continue;
      console.log(`  paired ${tag} (within-rep numerator/denominator): time(ns_per_op) ${fmt(per.ns_per_op)}${sig('ns_per_op')} | user_ms ${fmt(per.user_ms)}${sig('user_ms')} | kernel_ms ${fmt(per.kernel_ms)}${sig('kernel_ms')} | faults ${fmt(per.faults)}${sig('faults')}`);
      const dF = [], dU = [], dK = [];
      for (const rep of reps) {
        const a = sr.find(r => r.rep === rep && r.arm === na && r.label === nl);
        const b = sr.find(r => r.rep === rep && r.arm === da && r.label === dl);
        if (!a || !b) continue;
        dF.push(a.faults - b.faults); dU.push(a.user_ms - b.user_ms); dK.push(a.kernel_ms - b.kernel_ms);
      }
      console.log(`  paired ${tag} gaps: extraFaults=${mean(dF).toFixed(0)}±${sd(dF).toFixed(0)}; Δuser=${mean(dU).toFixed(1)}ms; Δkernel=${mean(dK).toFixed(1)}ms`);
      const ef = mean(dF), du = mean(dU) * 1000;
      console.log(`  fault-cost (${tag}): extraFaults(${ef.toFixed(0)})*0.5us=${(ef * 0.5).toFixed(0)}us *1.0us=${(ef * 1.0).toFixed(0)}us *2.5us=${(ef * 2.5).toFixed(0)}us vs Δuser=${du.toFixed(0)}us; implied=${(du / Math.max(1, ef)).toFixed(2)}us/fault`);
    }
    if (SUMMARY) {
      // head/base + ctl/base time ratio lines (summary mode needs these too)
      for (const [tag] of [['head/base'], ['ctl/base']]) {
        const [nl, na, dl, da] = PAIRS.find(p => p[0] === tag).slice(1);
        const per = { ns_per_op: [] }; const sums = { ns_per_op: [0, 0] };
        for (const rep of reps) {
          const a = sr.find(r => r.rep === rep && r.arm === na && r.label === nl);
          const b = sr.find(r => r.rep === rep && r.arm === da && r.label === dl);
          if (!a || !b) continue;
          per.ns_per_op.push(a.ns_per_op / b.ns_per_op); sums.ns_per_op[0] += a.ns_per_op; sums.ns_per_op[1] += b.ns_per_op;
        }
        requirePairs(per.ns_per_op.length, fi, s, tag);
        const c = gmCI(per.ns_per_op);
        headMiLine += ` | ${tag} time GM=${c.gm.toFixed(3)} (${c.lo.toFixed(3)}-${c.hi.toFixed(3)}) [Σ${sums.ns_per_op[0].toFixed(1)}/Σ${sums.ns_per_op[1].toFixed(1)}]`;
      }
      console.log(headMiLine);
    }
  }
}
