#!/usr/bin/env node
// Task #303 reducer (cargo-free Node, measurement branch only, never merged).
//
// Paired result of the Large no-THP lever (#303): lever (input ref `lever_ref`,
// production G1 judge) against base (input ref `base_ref`, default origin/main)
// and mimalloc (the `mi` arm of the base binary), per THP mode (always/madvise),
// scenario (all 7) and scale (1 with exactly 9 repetitions, 0.25 when the
// runtime budget allowed it; the t critical table below only implements
// n = 9/5, so anything other than 9 repetitions at scale 1 is rejected).
//
// Statistics per (mode, scenario, scale): per repetition the ratio of the
// metric of two arms, geometric mean over the repetitions with a 95% t interval
// on the logs (8 degrees of freedom at n = 9). Paired lever/base AND mi/base
// intervals are produced for the judge's ns per op (time), wait4 total CPU,
// wait4 peak RSS and wait4 minor faults, plus lever/base-only intervals for
// wait4 user and kernel CPU. NOTE: peak RSS has no P290 confidence interval —
// the P290 comparison uses per-arm medians against hardcoded tolerance factors
// (code constants `RSS_ABS_TOL` / `RSS_RATIO_TOL` below), not an interval.
//
// Integrity per (mode, scenario, scale, rep): exactly one record per arm, each
// record's nested rec.scenario/rec.scale must equal the outer cell key (a
// uniform mislabel across all three arms would otherwise produce statistics
// for the wrong workload), and equal scenario/scale/seed/ops/checksum across
// lever/base/mi. Incomplete data
// (a missing repetition, a failed THP mode) is reported UNMEASURED with the
// reason and excluded from every statistic; it is never silently counted.
// Corrupt data (duplicate records, checksum/seed/ops mismatch across arms)
// likewise marks the cell UNMEASURED with the exact defect — and the selftest
// carries negative controls proving each is caught.
//
// The activation oracle (`oracle` scenario: 16 fresh 4 MiB Large blocks below
// the advice minimum) is cross-checked against the dedicated snapshot
// `smaps_<mode>_oracle_<label>.txt` written with G1_SMAPS_OUT at oracle rep 1:
// every `# ORACLE_PTR` pointer in the snapshot header is mapped to its
// CONTAINING VMA (header range + VmFlags + AnonHugePages) and the per-pointer
// mapping counts, distinct-VMA census (nh/hg) and AnonHugePages total must
// equal the judge's ORACLE JSON line, or the run fails. Timed scenario runs
// carry no G1_SMAPS_OUT snapshot and need none.
//
// Merge criteria are generated mechanically (constant `P290` below, from
// docs/perf/P290_LARGE_NOHUGEPAGE_LEVER.md: prototype paired 5-rep t intervals):
// under always, wild/phase/large must be no worse than the P290 prototype within
// intervals — the new paired interval's upper bound must be at or below the
// prototype interval's upper bound (peak RSS additionally at or below 1.25x the
// prototype lever value and the lever/base ratio at or below 1.5x the prototype
// ratio); under always grow64/growmix and under madvise every scenario needs a
// time interval containing 1; and the activation oracle under always must show
// nh on lever's fresh below-minimum Large mappings and no nh on base's.
//
// usage: node p303_report.mjs [--data DIR] [--csv OUT.csv] [--report OUT.md]
//                             [--check REPORT.md]
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const MODES = ['always', 'madvise'];
const SCEN = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase', 'large'];
const LABELS = ['lever', 'base', 'mi'];
// P290 prototype (docs/perf/P290_LARGE_NOHUGEPAGE_LEVER.md): paired 5-rep t
// interval of the time ratio lever/base (central gm, lower, upper bound), plus
// lever and base peak RSS in MiB and the lever/base RSS ratio. RSS has NO P290
// confidence interval; the tolerance factors below are code constants.
const P290 = {
  wild: { gm: 0.599, gm_lo: 0.570, gm_hi: 0.630, rss_lever: 123, rss_base: 1126, rss_ratio: 0.11 },
  phase: { gm: 0.777, gm_lo: 0.774, gm_hi: 0.780, rss_lever: 316, rss_base: 1016, rss_ratio: 0.31 },
  large: { gm: 0.643, gm_lo: 0.638, gm_hi: 0.647, rss_lever: 732, rss_base: 1261, rss_ratio: 0.58 },
};
const RSS_ABS_TOL = 1.25, RSS_RATIO_TOL = 1.5;
const REPS = 9; // fixed; T95 only implements n = 9 and n = 5
const MiB = 1048576;

const argv = process.argv.slice(2);
const opt = (k, d) => (argv.includes(k) ? argv[argv.indexOf(k) + 1] : d);
const data = opt('--data', HERE);
const read = (f) => fs.readFileSync(join(data, f));
const readTxt = (f) =>
  f.endsWith('.gz') ? gunzipSync(read(f)).toString() : read(f).toString('utf8');
const exists = (f) => fs.existsSync(join(data, f));

// --- inputs -----------------------------------------------------------------
const RAW = exists('raw.jsonl.gz') ? 'raw.jsonl.gz' : 'raw.jsonl';
assert(exists(RAW), 'raw.jsonl(.gz) missing');
assert(exists('identity.json'), 'identity.json missing');
const identity = JSON.parse(readTxt('identity.json'));
for (const k of ['lever_ref', 'base_ref']) assert(typeof identity[k] === 'string' && identity[k], `identity.${k}`);
for (const b of ['lever', 'base']) {
  for (const k of ['commit', 'tree', 'sha256']) {
    assert(typeof identity[b]?.[k] === 'string' && identity[b][k].length >= 40, `identity.${b}.${k}`);
  }
  assert(/^[0-9a-f]{64}$/.test(identity[b]?.tree_sha256 ?? ''), `identity.${b}.tree_sha256`);
}
assert(typeof identity.overlay?.sha256 === 'string', 'identity.overlay.sha256');
const manifest = exists('manifest.json') ? JSON.parse(readTxt('manifest.json')) : {};
if (manifest.reps) assert.equal(Number(manifest.reps['1']), REPS, `manifest reps at scale 1 must be ${REPS}`);
const thp = exists('thp.json')
  ? JSON.parse(readTxt('thp.json'))
  : Object.fromEntries(MODES.map((m) => [m, { requested: true, ok: true }]));
const rows = readTxt(RAW).split('\n').filter(Boolean).map((l) => {
  try { return JSON.parse(l); } catch { throw new Error(`corrupt raw.jsonl row (not JSON): ${l.slice(0, 80)}`); }
});
for (const r of rows) {
  assert(LABELS.includes(r.label) && MODES.includes(r.mode) && (SCEN.includes(r.scenario) || r.scenario === 'oracle'), `bad row label/mode/scenario: ${r.label} ${r.mode} ${r.scenario}`);
  assert(r.rec.arm === (r.label === 'mi' ? 'mi' : 'sefer'), `${r.label}: arm must be ${r.label === 'mi' ? 'mi' : 'sefer'}`);
  assert(r.rec.wait4?.exit === 0, `${r.label} ${r.mode} ${r.scenario}: judge exited nonzero`);
}

// exactly one record per (mode, scenario, scale, label, rep) or null; NEVER
// throws on duplicates — the integrity check below turns them into UNMEASURED.
const find = (mode, sc, scale, label, rep) =>
  rows.filter((r) => r.mode === mode && r.scenario === sc && r.scale === scale && r.label === label && r.rep === rep && r.measured !== false);

// --- per-cell integrity: incomplete OR corrupt data is UNMEASURED, not thrown -
// THP switch status is checked per exact (mode, scale) first: a failed scale
// keeps its readback evidence in thp.json while earlier successful scales of the
// same mode stay measured.
const thpReason = (mode, scale) => {
  const t = thp[mode];
  if (!t) return `THP ${mode} status missing from thp.json`;
  if (t.scales) {
    const s = t.scales[String(scale)];
    if (!s) return `THP ${mode} scale ${scale} status missing from thp.json`;
    if (!s.ok) return `THP ${mode} scale ${scale} switch failed (readback: ${s.readback ?? 'in thp.json'})`;
    return null;
  }
  if (!t.ok) return `THP ${mode} switch failed (readback in thp.json)`;
  return null;
};
const cellReason = (mode, sc, scale) => {
  const tr = thpReason(mode, scale);
  if (tr) return tr;
  for (let rep = 1; rep <= REPS; rep++) {
    for (const label of LABELS) {
      const rs = find(mode, sc, scale, label, rep);
      if (rs.length === 0) return `missing ${label} rep ${rep}`;
      if (rs.length > 1) return `duplicate ${label} rep ${rep} (${rs.length} records)`;
    }
    const three = LABELS.map((l) => find(mode, sc, scale, l, rep)[0]);
    for (const r of three) {
      if (r.rec.scenario !== sc) return `nested scenario mismatch at rep ${rep}: rec.scenario ${JSON.stringify(r.rec.scenario)} != cell scenario ${JSON.stringify(sc)} (${r.label})`;
      if (r.rec.scale !== scale) return `nested scale mismatch at rep ${rep}: rec.scale ${JSON.stringify(r.rec.scale)} != cell scale ${JSON.stringify(scale)} (${r.label})`;
    }
    for (const f of ['scenario', 'scale', 'seed', 'ops', 'checksum']) {
      const v = three.map((r) => r.rec[f]);
      if (v.some((x) => x !== v[0])) {
        return `${f} mismatch at rep ${rep} across lever/base/mi: ${v.map((x) => JSON.stringify(x)).join(' / ')}`;
      }
    }
  }
  return null;
};

// --- statistics -------------------------------------------------------------
const T95 = { 8: 2.306, 4: 2.776 };
function paired(mode, sc, scale, num, den, metric) {
  const logs = [];
  for (let rep = 1; rep <= REPS; rep++) {
    const a = find(mode, sc, scale, num, rep)[0], b = find(mode, sc, scale, den, rep)[0];
    const v = metric(a.rec) / metric(b.rec);
    // a zero or undefined metric of one child (CPU ticks of 10 ms, zero faults) leaves the ratio undefined: n/a, never a fabricated number
    if (!(v > 0) || !Number.isFinite(v)) return { gm: NaN, lo: NaN, hi: NaN, n: 0, undefinedAt: `rep ${rep}` };
    logs.push(Math.log(v));
  }
  const n = logs.length;
  const mean = logs.reduce((x, y) => x + y, 0) / n;
  const sd = Math.sqrt(logs.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1));
  const t95 = T95[n - 1] ?? 2.0;
  const half = (t95 * sd) / Math.sqrt(n);
  return { gm: Math.exp(mean), lo: Math.exp(mean - half), hi: Math.exp(mean + half), n };
}
const med = (a) => {
  const s = [...a].sort((x, y) => x - y);
  const n = s.length;
  return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
};
const cpu = (rec) => rec.wait4.user_ms + rec.wait4.kernel_ms;
const f3 = (x) => x.toFixed(3);
const interval = (p) => (Number.isFinite(p.gm) ? `${f3(p.gm)} [${f3(p.lo)}; ${f3(p.hi)}]` : 'n/a (a child metric is zero)');
const medOf = (mode, sc, scale, label, f) =>
  med(Array.from({ length: REPS }, (_, i) => f(find(mode, sc, scale, label, i + 1)[0].rec)));

// --- per-cell table data ----------------------------------------------------
// Scale list is derived from the manifest and the OBSERVED rows, never from the
// rows alone: scale 1 is ALWAYS included (so a run in which every THP mode
// switch failed still reports every scale-1 cell, explicitly UNMEASURED, and
// the mandatory criteria can be generated instead of crashing on an empty cell
// list), and scale 0.25 is included only when the manifest says the quarter
// pass actually ran (or quarter-scale rows were observed). A manifest-only skip
// (`scale_025_run: false`) is reported in the generated markdown with the
// recorded skip reason; skipped quarter cells are never reported as measured.
const quarterRan = manifest.scale_025_run !== false;
const scales = [...new Set([1, ...(quarterRan ? [0.25] : []), ...rows.map((r) => r.scale)])].sort((a, b) => b - a);
const cells = [];
for (const mode of MODES) {
  for (const scale of scales) {
    for (const sc of SCEN) {
      const reason = cellReason(mode, sc, scale);
      const M = (num, den, f) => (reason ? null : paired(mode, sc, scale, num, den, f));
      cells.push({
        mode, sc, scale, reason,
        lb: M('lever', 'base', (r) => r.ns_per_op),
        mb: M('mi', 'base', (r) => r.ns_per_op),
        cpuL: M('lever', 'base', cpu), cpuM: M('mi', 'base', cpu),
        rssL: M('lever', 'base', (r) => r.wait4.peak_rss), rssM: M('mi', 'base', (r) => r.wait4.peak_rss),
        faultL: M('lever', 'base', (r) => r.wait4.minflt), faultM: M('mi', 'base', (r) => r.wait4.minflt),
        userL: M('lever', 'base', (r) => r.wait4.user_ms),
        kernelL: M('lever', 'base', (r) => r.wait4.kernel_ms),
        rss: reason ? null : Object.fromEntries(LABELS.map((l) => [l, medOf(mode, sc, scale, l, (r) => r.peak_rss)])),
      });
    }
  }
}
// --- activation oracle and the dedicated oracle smaps snapshots -------------
function parseOracleSnapshot(txt) {
  const ptrs = [];
  const vmas = [];
  let cur = null;
  for (const l of txt.split('\n')) {
    const p = /^# ORACLE_PTR (0x[0-9a-f]+)$/.exec(l.trim());
    if (p) {
      ptrs.push(Number.parseInt(p[1], 16));
      continue;
    }
    const h = /^([0-9a-f]+)-([0-9a-f]+) /.exec(l);
    if (h) {
      cur = { start: Number.parseInt(h[1], 16), end: Number.parseInt(h[2], 16), nh: false, hg: false, anonHugeBytes: 0 };
      vmas.push(cur);
      continue;
    }
    const m = /^AnonHugePages:\s+(\d+) kB/.exec(l);
    if (m && cur) cur.anonHugeBytes = Number(m[1]) * 1024;
    if (l.startsWith('VmFlags:') && cur) {
      cur.nh = /\bnh\b/.test(l);
      cur.hg = /\bhg\b/.test(l);
    }
  }
  // exact per-pointer mapping: one entry per pointer, its containing VMA
  const map = ptrs.map((p) => vmas.find((v) => v.start <= p && p < v.end) ?? null);
  const distinct = [...new Set(map.filter(Boolean))];
  return {
    ptrs,
    map,
    mapped: map.filter(Boolean).length,
    distinct,
    nh: distinct.filter((v) => v.nh).length,
    hg: distinct.filter((v) => v.hg).length,
    anonHugeBytes: distinct.reduce((a, v) => a + v.anonHugeBytes, 0),
  };
}
const snapshotFile = (f) =>
  exists(`${f}.txt.gz`) ? `${f}.txt.gz` : exists(`${f}.gz`) ? `${f}.gz` : exists(`${f}.txt`) ? `${f}.txt` : null;
const oracleRows = [];
let oracleVerdict = 'UNMEASURED (no oracle records)';
const oracleRecs = rows.filter((r) => r.rec.oracle);
for (const mode of MODES) {
  if (thpReason(mode, 1)) continue;
  for (const label of ['lever', 'base']) {
    // exactly the record matching the dedicated snapshot: oracle rep 1 at
    // scale 1. No fallback to a quarter-scale or other-rep oracle record —
    // without the matching rep-1 scale-1 record the pair is unmeasured.
    const rec = oracleRecs.find((r) => r.mode === mode && r.label === label && r.rep === 1 && r.scale === 1);
    const file = snapshotFile(`smaps_${mode}_oracle_${label}`);
    let snap = null, cross = 'no dedicated oracle snapshot (smaps_<mode>_oracle_<label>.txt)';
    if (rec && file) {
      snap = parseOracleSnapshot(readTxt(file));
      const o = rec.rec.oracle;
      assert.equal(snap.ptrs.length, o.pointers, `oracle smaps ${mode} ${label}: pointer count ${snap.ptrs.length} vs record ${o.pointers}`);
      assert.equal(snap.mapped, o.mapped, `oracle smaps ${mode} ${label}: mapped pointers ${snap.mapped} vs record ${o.mapped}`);
      assert.equal(snap.distinct.length, o.vmas, `oracle smaps ${mode} ${label}: distinct VMAs ${snap.distinct.length} vs record ${o.vmas}`);
      assert.equal(snap.nh, o.nh, `oracle smaps ${mode} ${label}: nh ${snap.nh} vs record ${o.nh}`);
      assert.equal(snap.hg, o.hg, `oracle smaps ${mode} ${label}: hg ${snap.hg} vs record ${o.hg}`);
      assert.equal(snap.anonHugeBytes, o.anon_huge_kib * 1024, `oracle smaps ${mode} ${label}: AnonHugePages ${snap.anonHugeBytes} vs record ${o.anon_huge_kib} KiB`);
      cross = `${snap.ptrs.length}/${snap.mapped} pointers mapped, ${snap.distinct.length} distinct VMAs, nh ${snap.nh}, hg ${snap.hg}, AnonHugePages ${(snap.anonHugeBytes / 1024).toFixed(0)} KiB`;
    } else if (!rec) {
      cross = 'no rep-1 scale-1 oracle record (snapshot pairing requires exactly that record)';
    }
    oracleRows.push({ mode, label, oracle: rec?.rec.oracle ?? null, snapshot: snap, cross });
  }
}
const alwaysOracleLever = oracleRows.find((r) => r.mode === 'always' && r.label === 'lever');
const alwaysOracleBase = oracleRows.find((r) => r.mode === 'always' && r.label === 'base');
// merge confirmation requires BOTH: the rep-1 scale-1 always lever/base
// records AND the dedicated pointer-exact snapshots, successfully
// cross-checked. Record fields alone (nh/hg from ORACLE JSON) are not
// sufficient — a missing smaps snapshot keeps the verdict UNMEASURED.
oracleVerdict =
  !alwaysOracleLever?.oracle || !alwaysOracleBase?.oracle || !alwaysOracleLever.snapshot || !alwaysOracleBase.snapshot
    ? 'UNMEASURED (always oracle requires rep-1 scale-1 records and dedicated smaps snapshots, cross-checked)'
    : alwaysOracleLever.oracle.nh >= 1 && alwaysOracleLever.oracle.hg === 0 && alwaysOracleBase.oracle.nh === 0
      ? 'confirmed'
      : 'unconfirmed';

// --- merge criteria ---------------------------------------------------------
const criteria = [];
const crit = (id, text, status, detail) => criteria.push({ id, text, status, detail });
for (const sc of ['wild', 'phase', 'large']) {
  const c = cells.find((x) => x.mode === 'always' && x.sc === sc && x.scale === 1);
  if (c.reason) {
    crit(`always-${sc}-time`, `always ${sc}: time interval hi <= P290 prototype hi (prototype ${P290[sc].gm} [${P290[sc].gm_lo}; ${P290[sc].gm_hi}])`, 'UNMEASURED', c.reason);
    crit(`always-${sc}-rss`, `always ${sc}: peak RSS no worse than P290 (lever <= ${P290[sc].rss_lever} MiB, ratio <= ${P290[sc].rss_ratio}; no P290 CI, fixed code-constant tolerances ${RSS_ABS_TOL}x / ${RSS_RATIO_TOL}x)`, 'UNMEASURED', c.reason);
    continue;
  }
  crit(`always-${sc}-time`, `always ${sc}: time interval hi <= P290 prototype hi (prototype ${P290[sc].gm} [${P290[sc].gm_lo}; ${P290[sc].gm_hi}])`,
    c.lb.hi <= P290[sc].gm_hi ? 'PASS' : 'FAIL',
    `gm ${f3(c.lb.gm)} [${f3(c.lb.lo)}; ${f3(c.lb.hi)}] vs prototype hi ${P290[sc].gm_hi}`);
  const lm = c.rss.lever / MiB, ratio = c.rss.lever / c.rss.base;
  crit(`always-${sc}-rss`, `always ${sc}: peak RSS no worse than P290 (lever <= ${P290[sc].rss_lever} MiB, ratio <= ${P290[sc].rss_ratio}; no P290 CI, fixed code-constant tolerances ${RSS_ABS_TOL}x / ${RSS_RATIO_TOL}x)`,
    lm <= P290[sc].rss_lever * RSS_ABS_TOL && ratio <= P290[sc].rss_ratio * RSS_RATIO_TOL ? 'PASS' : 'FAIL',
    `lever ${lm.toFixed(0)} MiB, base ${(c.rss.base / MiB).toFixed(0)} MiB, ratio ${f2ratio(ratio)} (medians; RSS has no P290 confidence interval)`);
}
function f2ratio(x) { return x.toFixed(2); }
for (const sc of ['grow64', 'growmix']) {
  const c = cells.find((x) => x.mode === 'always' && x.sc === sc && x.scale === 1);
  if (c.reason) crit(`always-${sc}-flat`, `always ${sc}: time interval contains 1`, 'UNMEASURED', c.reason);
  else crit(`always-${sc}-flat`, `always ${sc}: time interval contains 1`, c.lb.lo <= 1 && c.lb.hi >= 1 ? 'PASS' : 'FAIL', interval(c.lb));
}
for (const sc of SCEN) {
  const c = cells.find((x) => x.mode === 'madvise' && x.sc === sc && x.scale === 1);
  if (c.reason) crit(`madvise-${sc}`, `madvise ${sc}: time interval contains 1`, 'UNMEASURED', c.reason);
  else crit(`madvise-${sc}`, `madvise ${sc}: time interval contains 1`, c.lb.lo <= 1 && c.lb.hi >= 1 ? 'PASS' : 'FAIL', interval(c.lb));
}
crit('oracle-always', 'activation oracle under always: lever nh >= 1, lever hg = 0, base nh = 0 (pointer-exact smaps cross-check)',
  oracleVerdict === 'confirmed' ? 'PASS' : oracleVerdict.startsWith('UNMEASURED') ? 'UNMEASURED' : 'FAIL',
  `lever ${alwaysOracleLever?.cross ?? 'no record'}; base ${alwaysOracleBase?.cross ?? 'no record'}`);

// --- markdown ---------------------------------------------------------------
const md = [];
md.push(`# P303 lever paired rotation: identity and verdict`);
md.push('');
md.push(`- lever_ref \`${identity.lever_ref}\`: commit \`${identity.lever.commit}\`, tree \`${identity.lever.tree}\`, tree archive sha256 \`${identity.lever.tree_sha256}\`, binary sha256 \`${identity.lever.sha256}\``);
md.push(`- base_ref \`${identity.base_ref}\`: commit \`${identity.base.commit}\`, tree \`${identity.base.tree}\`, tree archive sha256 \`${identity.base.tree_sha256}\`, binary sha256 \`${identity.base.sha256}\``);
if (identity.toolchain) md.push(`- toolchain: \`${identity.toolchain.split('\n')[0]}\``);
md.push(`- harness overlay sha256 \`${identity.overlay.sha256}\` (diff sha256 \`${identity.overlay.diff_sha256 ?? 'n/a'}\`; no product file is edited by the overlay; no-THP call sites in advise_fresh_large.rs, lever tree: ${identity.overlay.lever_ineligible_calls_after ?? 'n/a'}, base: ${identity.overlay.base_ineligible_calls_after ?? 'n/a'}, LEVER303 markers in lever tree: ${identity.overlay.lever_marker_count_after ?? 'n/a'})`);
md.push(`- activation oracle (always): **${oracleVerdict}**`);
if (manifest.scale_025_run === false) {
  md.push(`- scale 0.25 pass: not run — ${manifest.scale_025_skip_reason ?? 'skipped (manifest-only flag scale_025_run=false, no reason recorded)'}`);
}
const unmeasured = cells.filter((c) => c.reason);
const nFail = criteria.filter((c) => c.status === 'FAIL').length;
const nCritUnmeasured = criteria.filter((c) => c.status === 'UNMEASURED').length;
// "met" requires every merge criterion PASS (no UNMEASURED criterion, in
// particular no missing/corrupt scenario data), no unmeasured cell anywhere and
// a confirmed activation oracle — a missing oracle snapshot is not a pass.
const met = nFail === 0 && nCritUnmeasured === 0 && unmeasured.length === 0 && oracleVerdict === 'confirmed';
md.push(`- merge criteria: ${met ? '**met**' : `**not established** (${criteria.filter((c) => c.status === 'PASS').length} pass, ${nFail} fail, ${nCritUnmeasured} unmeasured; ${unmeasured.length} unmeasured cells)`}`);
md.push('');
md.push('| THP | scenario | scale | time lever/base [95%] | time mi/base | CPU lever/base | CPU mi/base | minor faults lever/base | minor faults mi/base | status |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---|');
for (const c of cells) {
  md.push(c.reason
    ? `| ${c.mode} | ${c.sc} | ${c.scale} | UNMEASURED | UNMEASURED | UNMEASURED | UNMEASURED | UNMEASURED | UNMEASURED | ${c.reason} |`
    : `| ${c.mode} | ${c.sc} | ${c.scale} | ${interval(c.lb)} | ${interval(c.mb)} | ${interval(c.cpuL)} | ${interval(c.cpuM)} | ${interval(c.faultL)} | ${interval(c.faultM)} | measured (n=${c.lb.n}) |`);
}
md.push('');
md.push('| THP | scenario | scale | peak RSS lever MiB | peak RSS base MiB | peak RSS mi MiB | RSS lever/base | RSS mi/base [95%] | RSS lever/base [95%] |', '|---|---|---:|---:|---:|---:|---:|---:|---:|');
for (const c of cells) {
  md.push(c.reason
    ? `| ${c.mode} | ${c.sc} | ${c.scale} | UNMEASURED | UNMEASURED | UNMEASURED | UNMEASURED | UNMEASURED | UNMEASURED |`
    : `| ${c.mode} | ${c.sc} | ${c.scale} | ${(c.rss.lever / MiB).toFixed(0)} | ${(c.rss.base / MiB).toFixed(0)} | ${(c.rss.mi / MiB).toFixed(0)} | ${f2ratio(c.rss.lever / c.rss.base)} | ${interval(c.rssM)} | ${interval(c.rssL)} |`);
}
md.push('');
md.push('| mode | arm | pointers | mapped | distinct VMAs | nh | hg | AnonHugePages KiB | oracle verdict | snapshot cross-check |', '|---|---|---:|---:|---:|---:|---:|---:|---|---|');
for (const r of oracleRows) {
  md.push(`| ${r.mode} | ${r.label} | ${r.oracle?.pointers ?? '-'} | ${r.oracle?.mapped ?? '-'} | ${r.oracle?.vmas ?? '-'} | ${r.oracle?.nh ?? '-'} | ${r.oracle?.hg ?? '-'} | ${r.oracle ? (r.oracle.anon_huge_kib).toFixed(0) : '-'} | ${r.mode === 'always' ? oracleVerdict : '-'} | ${r.cross} |`);
}
md.push('');
md.push('| criterion | status | detail |', '|---|---|---|');
for (const c of criteria) md.push(`| ${c.text} | ${c.status} | ${c.detail} |`);
md.push('');

const csv = ['mode,scenario,scale,time_lb_gm,time_lb_lo,time_lb_hi,time_mi_base_gm,time_mi_base_lo,time_mi_base_hi,cpu_lb_gm,cpu_mi_base_gm,rss_lb_gm,rss_lb_lo,rss_lb_hi,rss_mi_base_gm,rss_mi_base_lo,rss_mi_base_hi,fault_lb_gm,fault_mi_base_gm,user_lb_gm,kernel_lb_gm,rss_lever_bytes,rss_base_bytes,rss_mi_bytes,measured,reason'];
for (const c of cells) {
  csv.push(c.reason
    ? [c.mode, c.sc, c.scale, ...Array(21).fill(''), 'false', c.reason].join(',')
    : [c.mode, c.sc, c.scale, c.lb.gm, c.lb.lo, c.lb.hi, c.mb.gm, c.mb.lo, c.mb.hi, c.cpuL.gm, c.cpuM.gm, c.rssL.gm, c.rssL.lo, c.rssL.hi, c.rssM.gm, c.rssM.lo, c.rssM.hi, c.faultL.gm, c.faultM.gm, c.userL.gm, c.kernelL.gm, c.rss.lever, c.rss.base, c.rss.mi, 'true', ''].join(','));
}

// --- output -----------------------------------------------------------------
if (argv.includes('--csv')) fs.writeFileSync(opt('--csv', null), csv.join('\n') + '\n');
if (argv.includes('--report')) fs.writeFileSync(opt('--report', null), md.join('\n') + '\n');
if (argv.includes('--check')) {
  // the committed report is verified by ORDERED VERBATIM generated rows only
  const doc = fs.readFileSync(opt('--check', null), 'utf8').split('\n');
  let at = 0, n = 0;
  for (const r of md.filter((l) => l.startsWith('|'))) {
    const k = doc.indexOf(r, at);
    assert(k >= 0, `table row missing or out of order in the report: ${r.slice(0, 90)}`);
    at = k + 1;
    n++;
  }
  console.log(`ok: ${n} table rows found verbatim in the report`);
} else {
  console.log(md.join('\n'));
}
console.error(`[p303] ${rows.length} runs, ${cells.length - unmeasured.length}/${cells.length} cells measured, oracle ${oracleVerdict}, criteria ${criteria.filter((c) => c.status === 'PASS').length} pass / ${nFail} fail / ${criteria.filter((c) => c.status === 'UNMEASURED').length} unmeasured`);
