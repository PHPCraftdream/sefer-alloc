// Per-run paired analysis across bank runs (253E scratch). cargo-free Node.
//
// Usage:
//   node pair_runs_253E.mjs                       # the six documented default artifacts below
//   node pair_runs_253E.mjs <raw.jsonl> [more…]   # any list of paired-rotation raw.jsonl files
//   node pair_runs_253E.mjs --report-summary     # compact: one ratio-interval line per
//                                                # artifact × scenario (all fields + Σs),
//                                                # p367 gaps and the macro — file args may
//                                                # follow the flag
//
// Convention: raw.jsonl paths are relative to docs/research (this directory); each
// artifact directory also carries base-tree.txt and bin.sha256.
//
// All ratios are WITHIN-REPETITION paired ratios: for every rep r of a scenario we pair
// rows with the same (artifact, scenario, rep) and compute num/den from the two rows,
// never a ratio of across-rep means. A scenario with no rows yields zero complete
// pairs and aborts with the offending artifact/scenario (requirePairs), never a skip. Reported per ratio: the geometric mean (GM) of the
// per-rep ratios, a 95% t interval over the 12 log-ratios (t_{0.975,11} = 2.2010), and
// the exact summed numerator/denominator (sum of the numerator-arm values over the sum
// of the denominator-arm values) shown inline as Σnum/Σden.
import fs from 'fs';

const DEFAULT_FILES = [
  '_artifacts/p367/raw.jsonl',                        // == committed P257 paired run 46625181939
  '_artifacts/g1-bank-46623409736/raw.jsonl',
  '_artifacts/g1-bank-46619508718/raw.jsonl',
  '_artifacts/g1-bank-46618359250/raw.jsonl',         // p355 (previously omitted rotation)
  '_artifacts/g1-bank-46612794317/raw.jsonl',
  '_artifacts/p308/raw.jsonl',                        // == g1-sidecar-paired-46573987184
];
const SUMMARY = process.argv.includes('--report-summary');
const argFiles = process.argv.slice(2).filter(a => a !== '--report-summary');
const files = argFiles.length ? argFiles : DEFAULT_FILES;

const rows = files.flatMap((f, fi) =>
  fs.readFileSync(f, 'utf8').trim().split('\n').map((l, li) => {
    const r = JSON.parse(l); r._f = fi; r._l = li; return r;
  }));

const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
const sd = a => { const m = mean(a); return Math.sqrt(a.reduce((x, y) => x + (y - m) ** 2, 0) / (a.length - 1)); }; // sample sd (df = n-1), matches P257 interval convention
const T11 = 2.2010; // two-sided 95%, df = 11
function gmCI(logs) {
  const ml = mean(logs), sl = sd(logs);
  const gm = Math.exp(ml), lo = Math.exp(ml - T11 * sl / Math.sqrt(logs.length)),
    hi = Math.exp(ml + T11 * sl / Math.sqrt(logs.length));
  return { gm, lo, hi, n: logs.length, sdLog: sl };
}
// pick row for (file, scenario, rep, label, arm) — labels: sefer arms carry
// label head/ctl/base; the mi arm carries label 'mi'.
const key = r => `${r._f}|${r.scenario}|${r.rep}|${r.label}|${r.arm}`;
const byKey = new Map();
for (const r of rows) {
  const k = key(r);
  if (byKey.has(k)) throw new Error(`duplicate row key ${k} (line ${r._l + 1}) — refusing to pair ambiguous data`);
  byKey.set(k, r);
}
const EXPECTED_PAIRS = 12; // every artifact/scenario declares exactly 12 reps
function requirePairs(n, fi, s, tag) {
  if (n !== EXPECTED_PAIRS)
    throw new Error(`artifact ${files[fi]} scenario ${s} pair set ${tag}: found ${n} complete pairs, expected ${EXPECTED_PAIRS} — refusing to apply df=11 (t=2.2010) to incomplete data`);
}

const nameOf = f => f.split('/')[1].replace(/^g1-/, '').replace('/raw.jsonl', '');
const reps = [...new Set(rows.map(r => r.rep))].sort((a, b) => a - b);

// paired ratio series for a scenario in one file: pairs rep-wise (numArm row, denArm row)
function pairSeries(fi, s, numSpec, denSpec, field) {
  const out = [], numSum = { v: 0 }, denSum = { v: 0 };
  for (const rep of reps) {
    const a = byKey.get(`${fi}|${s}|${rep}|${numSpec.label}|${numSpec.arm}`);
    const b = byKey.get(`${fi}|${s}|${rep}|${denSpec.label}|${denSpec.arm}`);
    if (!a || !b) continue;
    out.push(a[field] / b[field]);
    numSum.v += a[field]; denSum.v += b[field];
  }
  requirePairs(out.length, fi, s, `${numSpec.label}/${denSpec.label} ${field}`);
  return { ratios: out, num: numSum.v, den: denSum.v };
}
function pairDiff(fi, s, numSpec, denSpec, field) {
  const out = [], ns = [], ds = [];
  for (const rep of reps) {
    const a = byKey.get(`${fi}|${s}|${rep}|${numSpec.label}|${numSpec.arm}`);
    const b = byKey.get(`${fi}|${s}|${rep}|${denSpec.label}|${denSpec.arm}`);
    if (!a || !b) continue;
    out.push(a[field] - b[field]); ns.push(a[field]); ds.push(b[field]);
  }
  requirePairs(out.length, fi, s, `${numSpec.label}-${denSpec.label} ${field} diff`);
  return { diffs: out, num: mean(ns), den: mean(ds) };
}
const HEAD = { arm: 'sefer', label: 'head' }, BASE = { arm: 'sefer', label: 'base' },
  CTL = { arm: 'sefer', label: 'ctl' }, MI = { arm: 'mi', label: 'mi' };

const scenarios = [...new Set(rows.map(r => r.scenario))];
const summary = {}; // s -> per-non-p367-artifact values (with artifact index tags)
for (const s of scenarios) summary[s] = [];

for (let fi = 0; fi < files.length; fi++) {
  const isP367 = fi === 0 && files[fi] === DEFAULT_FILES[0];
  console.log(`\n######## artifact ${nameOf(files[fi])}${isP367 ? ' (primary; == P257 paired run 46625181939)' : ''} ########`);
  for (const s of scenarios) {
    const tHM = pairSeries(fi, s, HEAD, MI, 'ns_per_op');
    const tHB = pairSeries(fi, s, HEAD, BASE, 'ns_per_op');
    const tCB = pairSeries(fi, s, CTL, BASE, 'ns_per_op');
    const tBM = pairSeries(fi, s, BASE, MI, 'ns_per_op');
    const uHM = pairSeries(fi, s, HEAD, MI, 'user_ms');
    const ef = pairDiff(fi, s, HEAD, MI, 'faults');
    const du = pairDiff(fi, s, HEAD, MI, 'user_ms');
    const dk = pairDiff(fi, s, HEAD, MI, 'kernel_ms');
    const fHM = pairSeries(fi, s, HEAD, MI, 'faults');
    const rHM = pairSeries(fi, s, HEAD, MI, 'peak_rss');
    const fmt = p => { const c = gmCI(p.ratios.map(Math.log));
      return `${c.gm.toFixed(3)} (${c.lo.toFixed(3)}-${c.hi.toFixed(3)}) Σ${p.num.toFixed(1)}/Σ${p.den.toFixed(1)} n=${p.ratios.length}`; };
    if (SUMMARY) {
      console.log(`== ${nameOf(files[fi])} ${s} ==  time head/mi: GM=${fmt(tHM)} | head/base: GM=${fmt(tHB)} | ctl/base: GM=${fmt(tCB)} | base/mi: GM=${fmt(tBM)} | user_ms head/mi: GM=${fmt(uHM)} | kernel_ms head/mi: GM=${fmt(pairSeries(fi, s, HEAD, MI, 'kernel_ms'))} | faults head/mi: GM=${fmt(fHM)} | peak_rss head/mi: GM=${fmt(rHM)}`);
    } else {
    console.log(`== ${s} ==  (paired within-rep ratios; GM of per-rep num/den, 95% t interval, Σnum/Σden of raw values)`);
    console.log(`  time head/mi: GM=${fmt(tHM)}`);
    console.log(`  time head/base: GM=${fmt(tHB)}   time ctl/base (noise floor): GM=${fmt(tCB)}`);
    console.log(`  time base/mi: GM=${fmt(tBM)}`);
    console.log(`  user_ms head/mi: GM=${fmt(uHM)}`);
    console.log(`  faults head/mi: GM=${fmt(fHM)}   peak_rss head/mi: GM=${fmt(rHM)}`);
    console.log(`  paired gaps head-mi (mean over reps, num-mean/den-mean inline): extraFaults=${mean(ef.diffs).toFixed(0)}±${sd(ef.diffs).toFixed(0)} (head ${ef.num.toFixed(1)} - mi ${(ef.num - mean(ef.diffs)).toFixed(1)}); Δuser=${mean(du.diffs).toFixed(1)}ms (head ${du.num.toFixed(1)} - mi ${(du.num - mean(du.diffs)).toFixed(1)}); Δkernel=${mean(dk.diffs).toFixed(1)}ms (head ${dk.num.toFixed(1)} - mi ${(dk.num - mean(dk.diffs)).toFixed(1)})`);
    }
    if (!isP367) summary[s].push({ fi, ef: mean(ef.diffs), du: mean(du.diffs), dk: mean(dk.diffs), hm: gmCI(tHM.ratios.map(Math.log)).gm });
    if (isP367) {
      const pu = pairDiff(fi, s, HEAD, MI, 'user_ms');
      if (SUMMARY) console.log(`  p367 user gap (head mean − mi mean): ${pu.num.toFixed(1)} − ${(pu.num - mean(pu.diffs)).toFixed(1)} = ${mean(pu.diffs).toFixed(1)} ms`);
      else console.log(`  p367 user gap (head mean − mi mean): ${pu.num.toFixed(1)} − ${(pu.num - mean(pu.diffs)).toFixed(1)} = ${mean(pu.diffs).toFixed(1)} ms`);
    }
  }
}

for (const s of scenarios) {
  // Macro over the FIVE non-p367 rotations only. Six rotations exist in total including
  // the p367 primary, which is never folded into its own average; a macro over all six
  // would be 6 artifacts but would include p367.
  const a5 = summary[s];
  const agg = (arr, f, d) => `${mean(arr.map(f)).toFixed(d)}±${sd(arr.map(f)).toFixed(d)}`;
  if (a5.length && a5.length !== 5)
    throw new Error(`scenario ${s}: macro expects the 5 non-p367 rotations, got ${a5.length} — input list mismatch`);
  console.log(`== ${s} ==`);
  console.log(`  macro over the five other rotations (excl. p367 primary; n=${a5.length}): extraFaults=${agg(a5, v => v.ef, 0)}  Δuser=${agg(a5, v => v.du, 1)}ms  Δkernel=${agg(a5, v => v.dk, 1)}ms  head/mi time GM=${mean(a5.map(v => v.hm)).toFixed(3)} (mean of the five per-artifact GMs)`);
}
