#!/usr/bin/env node
// P311 zeroed/aligned paired reducer. Cargo-free, dependency-free: reads only
// the raw JSONL (from .github/p311/p311_driver.py via posix_spawn/wait4) and
// the machine identity text of .github/workflows/g1-leafpool-paired.yml
// (measurement branch). Never invokes cargo/git, never touches git state.
//
// Validates: full grid (14 cells x 9 reps x 4 launches = 504 records), rep
// parity rotation (odd sefer,mi,mi,sefer / even mi,sefer,sefer,mi) with
// order+pos fields, exit=0, nonzero wait4 rusage (CPU + RSS), binary SHA256
// against the identity file AND one single runtime binary hash shared by both
// arms (this slot is one binary with a runtime arm argument — differing arm
// hashes are never claimable), exactly 2 launches per arm in every pair,
// judge stdout JSON schema/echo (arm/cell/mode/size/align), identical
// ops/allocs/frees/checksum across the four launches of a pair, metadata
// consistency, no zero/non-finite ns_per_op.
//
// Statistics: per cell/mode, per-rep paired log ratios of arm means
// (sefer/mi), geometric mean, 95% two-sided Student-t interval (n=9, df=8,
// t=2.306). Output: Markdown + CSV tables of the 14 cells with per-arm
// ns/op.
// usage:
//   node scripts/p311_zeroed_aligned_report.mjs --dir <dir> [--md out.md --csv out.csv]
//   node scripts/p311_zeroed_aligned_report.mjs --dir <dir> --check <dir>
//   node scripts/p311_zeroed_aligned_report.mjs --selftest
import assert from 'node:assert/strict';
import fs from 'node:fs';
import zlib from 'node:zlib';
import os from 'node:os';
import path from 'node:path';
import url from 'node:url';
import { spawnSync } from 'node:child_process';

const REPS = 9;
const T95_DF8 = 2.306;
// (cell, size, align, zeroed) — mirrors CELLS of examples/p311_zeroed_aligned_judge.rs.
const CELLS = [
  ['z16', 16, 1, true],
  ['z256', 256, 1, true],
  ['z4096', 4096, 1, true],
  ['z1048576', 1048576, 1, true],
  ['a64x64', 64, 64, false],
  ['a4096x64', 4096, 64, false],
  ['a4096x4096', 4096, 4096, false],
];
const MODES = ['warm', 'fresh'];
const SEQ = { ABBA: ['sefer', 'mi', 'mi', 'sefer'], BAAB: ['mi', 'sefer', 'sefer', 'mi'] };
// Expected op counts of the judge per cell (OPS in
// examples/p311_zeroed_aligned_judge.rs): every launch of a cell must
// execute exactly this many alloc/free pairs.
const CELL_OPS = {
  z16: 655360,
  z256: 655360,
  a64x64: 655360,
  z4096: 163840,
  a4096x64: 163840,
  a4096x4096: 163840,
  z1048576: 5120,
};
// checksum is a 64-bit hash reported as a CANONICAL DECIMAL STRING (a JSON
// number above 2**53 loses precision in JS).
const CHECKSUM_RE = /^(?:0|[1-9][0-9]*)$/;
const JUDGE_FIELDS = new Set(['arm', 'workload', 'cell', 'size', 'align', 'mode',
  'ns_per_op', 'ops', 'allocs', 'frees', 'checksum']);
const COMBOS = CELLS.flatMap(([c]) => MODES.map((m) => [c, m])); // 14

const argv = process.argv.slice(2);
let selftestDir = null;
const arg = (name) => { const at = argv.indexOf(name); return at < 0 ? null : argv[at + 1]; };

function parseJsonl(file) {
  const text = fs.existsSync(file) ? fs.readFileSync(file, 'utf8') : zlib.gunzipSync(fs.readFileSync(`${file}.gz`)).toString('utf8');
  return text.split(/\r?\n/).filter(Boolean).map((l, i) => {
    try { return JSON.parse(l); } catch (e) { throw new Error(`${file}:${i + 1}: ${e.message}`); }
  });
}

function parseIdentity(file) {
  const id = { shas: new Map() };
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    if (!line.trim()) continue;
    const eq = line.match(/^([a-z_]+)=(.*)$/);
    if (eq) { id[eq[1]] = eq[2]; continue; }
    const sh = line.match(/^([0-9a-f]{64})\s+\S*?([A-Za-z0-9_.-]+)$/);
    if (sh) id.shas.set(sh[2], sh[1]);
  }
  for (const k of ['head', 'rustc', 'cpu', 'os', 'thp']) assert(id[k], `${path.basename(file)}: missing ${k}`);
  const active = /\[([a-z]+)\]/.exec(id.thp);
  const mode = active ? active[1] : id.thp.trim();
  assert.equal(mode, 'madvise', `${file}: THP active mode must be madvise, got ${id.thp}`);
  id.thp = 'madvise';
  assert.equal(id.shas.size, 1, `${file}: exactly ONE binary hash expected, got ${id.shas.size}`);
  return id;
}

function reduce(recs, id) {
  const singleSha = [...id.shas.values()][0];
  const seen = new Set();
  const byPair = new Map(); // `${cell}/${mode}#${rep}` -> 4 records
  for (const r of recs) {
    const where = `p311 ${r.cell}/${r.mode} rep ${r.rep} pos ${r.pos} ${r.arm}`;
    // exit / wait4 rusage must be present and nonzero (real CPU + RSS).
    assert.equal(r.exit, 0, `${where}: nonzero child exit`);
    const ru = r.rusage;
    assert(Number.isFinite(ru.utime_s) && ru.utime_s >= 0, `${where}: wait4 utime`);
    assert(Number.isFinite(ru.stime_s) && ru.stime_s >= 0, `${where}: wait4 stime`);
    assert(ru.utime_s + ru.stime_s > 0, `${where}: zero wait4 CPU`);
    assert(Number.isFinite(ru.maxrss_kb) && ru.maxrss_kb > 0, `${where}: zero wait4 RSS`);
    // ONE runtime binary: every record carries the identity hash; a second
    // distinct hash anywhere is a hard error (no differing arm hashes claimable).
    assert.equal(r.bin_sha256, singleSha, `${where}: binary sha != single identity binary hash`);
    // Metadata consistency: cell/arm/mode match the judge echo and the grid.
    const cellDef = CELLS.find(([c]) => c === r.cell);
    assert(cellDef, `${where}: unknown cell ${r.cell}`);
    assert(MODES.includes(r.mode), `${where}: unknown mode ${r.mode}`);
    assert(r.family === 'p311', `${where}: family`);
    assert([1, 2, 3, 4, 5, 6, 7, 8, 9].includes(r.rep), `${where}: rep`);
    // stdout must be exactly one non-empty JSON line whose parsed object is
    // byte-for-equal to the nested `data` the driver claims to have parsed.
    const lines = String(r.stdout ?? '').split('\n').filter((l) => l.trim() !== '');
    assert.equal(lines.length, 1, `${where}: stdout must have exactly one non-empty line, got ${lines.length}`);
    let parsed;
    try { parsed = JSON.parse(lines[0]); } catch (e) {
      assert.fail(`${where}: stdout line is not valid JSON: ${e.message}`);
    }
    assert.deepEqual(parsed, r.data, `${where}: parsed stdout != nested data`);
    const d = r.data;
    assert(d && typeof d === 'object', `${where}: no parsed judge data`);
    assert.deepEqual(new Set(Object.keys(d)), JUDGE_FIELDS, `${where}: judge JSON schema`);
    assert.equal(d.workload, 'p311_zeroed_aligned', `${where}: workload echo`);
    assert.equal(d.arm, r.arm, `${where}: arm echo`);
    assert.equal(d.cell, r.cell, `${where}: cell echo`);
    assert.equal(d.mode, r.mode, `${where}: mode echo`);
    assert.equal(d.size, cellDef[1], `${where}: size echo`);
    assert.equal(d.align, cellDef[2], `${where}: align echo`);
    assert.equal(d.ops, d.allocs, `${where}: ops != allocs`);
    assert.equal(d.ops, d.frees, `${where}: ops != frees`);
    assert.equal(d.ops, CELL_OPS[r.cell],
      `${where}: cell ${r.cell} ops ${d.ops} != expected ${CELL_OPS[r.cell]}`);
    assert(typeof d.checksum === 'string' && CHECKSUM_RE.test(d.checksum),
      `${where}: checksum must be a canonical decimal string, got ${JSON.stringify(d.checksum)}`);
    assert(Number.isFinite(d.ns_per_op) && d.ns_per_op > 0,
      `${where}: ns_per_op must be finite and positive, got ${d.ns_per_op}`);
    const k = `${r.cell}/${r.mode}/${r.rep}/${r.arm}/${r.pos}`;
    assert(!seen.has(k), `${where}: duplicate launch`);
    seen.add(k);
    const pk = `${r.cell}/${r.mode}#${r.rep}`;
    if (!byPair.has(pk)) byPair.set(pk, []);
    byPair.get(pk).push(r);
  }
  // Full grid: exactly 14 x 9 pairs, 4 launches each, 2 per arm.
  const want = new Set(COMBOS.flatMap(([c, m]) => [...Array(REPS)].map((_, i) => `${c}/${m}#${i + 1}`)));
  assert.equal(byPair.size, want.size, `pair count ${byPair.size} != ${want.size}`);
  for (const pk of want) assert(byPair.has(pk), `missing pair ${pk}`);
  for (const [pk, pair] of byPair) {
    const [cellMode, repStr] = pk.split('#');
    const rep = Number(repStr);
    const order = rep % 2 ? 'ABBA' : 'BAAB';
    const seq = SEQ[order];
    assert.equal(pair.length, 4, `${pk}: ${pair.length} launches, want 4`);
    pair.forEach((r, pos) => {
      assert.equal(r.arm, seq[pos], `${pk}: pos ${pos} arm ${r.arm} != ${seq[pos]}`);
      assert.equal(r.pos, pos, `${pk}: pos field`);
      assert.equal(r.order, order, `${pk}: order label`);
      assert.equal(r.rep, rep, `${pk}: rep field`);
    });
    assert.equal(pair.filter((r) => r.arm === 'sefer').length, 2, `${pk}: sefer launches != 2`);
    assert.equal(pair.filter((r) => r.arm === 'mi').length, 2, `${pk}: mi launches != 2`);
    // Identical ops/allocs/frees/checksum across ALL FOUR launches: the
    // workload is deterministic and both allocators must observe identical
    // bytes (checksum folds actual read-back values).
    for (const f of ['ops', 'allocs', 'frees', 'checksum']) {
      const vals = new Set(pair.map((r) => r.data[f]));
      assert.equal(vals.size, 1, `${pk}: ${f} differs across launches: ${[...vals].join(',')}`);
    }
  }
  // Per-cell/mode stats from per-rep paired arm means.
  const rows = [];
  for (const [cell, mode] of COMBOS) {
    const logs = [];
    let sumA = 0, sumB = 0;
    for (let rep = 1; rep <= REPS; rep++) {
      const pair = byPair.get(`${cell}/${mode}#${rep}`);
      const mean = (arm) => pair.filter((r) => r.arm === arm)
        .reduce((u, r) => u + r.data.ns_per_op, 0) / 2;
      const a = mean('sefer'), b = mean('mi');
      assert(Number.isFinite(a) && a > 0 && Number.isFinite(b) && b > 0, `${cell}/${mode}: arm means`);
      sumA += a; sumB += b;
      logs.push(Math.log(a / b));
    }
    assert.equal(logs.length, REPS, `${cell}/${mode}: paired reps`);
    const m = logs.reduce((x, y) => x + y, 0) / REPS;
    const sd = Math.sqrt(logs.reduce((u, v) => u + (v - m) ** 2, 0) / (REPS - 1));
    const half = (T95_DF8 * sd) / Math.sqrt(REPS);
    const rss = (arm) => {
      const xs = [...byPair.values()].filter((p) => p[0].cell === cell && p[0].mode === mode)
        .flat().filter((r) => r.arm === arm).map((r) => r.rusage.maxrss_kb).sort((x, y) => x - y);
      assert.equal(xs.length, REPS * 2, `${cell}/${mode}: ${arm} rss sample count`);
      const med = (xs[REPS - 1] + xs[REPS]) / 2;
      assert(Number.isFinite(med) && med > 0, `${cell}/${mode}: ${arm} rss median`);
      return med;
    };
    const med = (xs) => { const t = [...xs].sort((x, y) => x - y); return (t[REPS - 1] + t[REPS]) / 2; };
    const ru = (arm) => {
      const rs = [...byPair.values()].filter((p) => p[0].cell === cell && p[0].mode === mode)
        .flat().filter((r) => r.arm === arm);
      assert.equal(rs.length, REPS * 2, `${cell}/${mode}: ${arm} launches`);
      return { u: med(rs.map((r) => r.rusage.utime_s)), s: med(rs.map((r) => r.rusage.stime_s)), f: med(rs.map((r) => r.rusage.minflt)) };
    };
    rows.push({
      cell: `${cell}/${mode}`,
      nsA: sumA / REPS, nsB: sumB / REPS,
      gm: Math.exp(m), lo: Math.exp(m - half), hi: Math.exp(m + half),
      rssA: rss('sefer'), rssB: rss('mi'),
      ruA: ru('sefer'), ruB: ru('mi'),
    });
  }
  assert.equal(rows.length, 14, 'row count');
  return { rows };
}

function build(dir = selftestDir) {
  const id = parseIdentity(path.join(dir, 'machine.txt'));
  const { rows } = reduce(parseJsonl(path.join(dir, 'raw.jsonl')), id);
  const f3 = (x) => x.toFixed(3);
  const f1 = (x) => x.toFixed(1);
  const csv = ['cell,ns_per_op_sefer,ns_per_op_mi,ratio_gm_sefer_per_mi,ratio_lo,ratio_hi,rss_sefer_median_kb,rss_mi_median_kb,utime_s_sefer,utime_s_mi,stime_s_sefer,stime_s_mi,minflt_sefer,minflt_mi,reps'];
  const md = [
    '# P311 zeroed/aligned judge — paired ratios (Sefer / mi)', '',
    'Derived only from the raw JSONL + machine identity of workflow',
    '`.github/workflows/g1-leafpool-paired.yml` (measurement slot). One release',
    '`--features production` binary; both arms are runtime arguments of the SAME',
    'binary (single sha256 — no differing arm binary hashes). Ratio > 1 means',
    'Sefer slower (ns/op per alloc/free pair).',
    `HEAD \`${id.head}\`, rustc \`${id.rustc}\`, CPU: ${id.cpu}, OS: ${id.os}, THP madvise (recorded).`,
    `${REPS} repetitions, 4 launches per (cell, rep): odd reps sefer,mi,mi,sefer;`,
    'even reps mi,sefer,sefer,mi. Paired per-rep log ratios of arm means;',
    'geometric mean with 95% two-sided Student-t interval (df 8, t=2.306).',
    'Peak RSS is the wait4 ru_maxrss of the child; it includes the resident set of the launching driver as a floor shared by both arms, so compare the arms within a row only.', '',
    '| cell | ns/op Sefer | ns/op mi | ratio Sefer/mi gm [95% CI] | peak RSS median Sefer/mi (KiB) |',
    '|---|---:|---:|---:|---:|',
  ];
  for (const r of rows) {
    md.push(`| ${r.cell} | ${f3(r.nsA)} | ${f3(r.nsB)} | ${f3(r.gm)} [${f3(r.lo)}; ${f3(r.hi)}] | ${Math.round(r.rssA)} / ${Math.round(r.rssB)} |`);
    csv.push([r.cell, r.nsA.toFixed(6), r.nsB.toFixed(6), r.gm.toFixed(6), r.lo.toFixed(6),
      r.hi.toFixed(6), r.rssA.toFixed(1), r.rssB.toFixed(1),
      r.ruA.u.toFixed(4), r.ruB.u.toFixed(4), r.ruA.s.toFixed(4), r.ruB.s.toFixed(4), r.ruA.f, r.ruB.f, REPS].join(','));
  }
  md.push('', 'Per-launch wait4 medians over the 18 launches of a cell (9 repetitions x 2 launches per arm); minor faults and CPU of the whole child process, including the validation pass and the setup outside the timed region.', '',
    '| cell | user CPU s Sefer / mi | system CPU s Sefer / mi | minor faults Sefer / mi |', '|---|---:|---:|---:|');
  for (const r of rows) {
    md.push(`| ${r.cell} | ${r.ruA.u.toFixed(4)} / ${r.ruB.u.toFixed(4)} | ${r.ruA.s.toFixed(4)} / ${r.ruB.s.toFixed(4)} | ${r.ruA.f} / ${r.ruB.f} |`);
  }
  return { md: md.join('\n') + '\n', csv: csv.join('\n') + '\n' };
}

// ── Synthetic fixture + negative controls ────────────────────────────────────
function synthRecords(sha) {
  const mk = (over) => ({
    family: 'p311', arm: '', rep: 1, pos: 0, order: '', cell: '', mode: '',
    bin: 'p311_judge', bin_sha256: sha, argv: [], exit: 0,
    rusage: { utime_s: 0.01, stime_s: 0.005, minflt: 40, maxrss_kb: 2048 },
    stdout: '', data: null, ...over,
  });
  const out = [];
  for (let rep = 1; rep <= REPS; rep++) {
    for (const [cell, size, align] of CELLS) {
      for (const mode of MODES) {
        const seq = rep % 2 ? SEQ.ABBA : SEQ.BAAB;
        seq.forEach((arm, pos) => {
          const ops = CELL_OPS[cell];
          const data = { arm, workload: 'p311_zeroed_aligned', cell, size, align, mode,
            ns_per_op: arm === 'sefer' ? 10.0 + rep * 0.01 : 9.0 + rep * 0.01,
            ops, allocs: ops, frees: ops, checksum: String(12345 + size) };
          out.push(mk({
            arm, rep, pos, order: rep % 2 ? 'ABBA' : 'BAAB', cell, mode,
            data, stdout: JSON.stringify(data),
          }));
        });
      }
    }
  }
  return out;
}

function selftest() {
  const sha = 'a'.repeat(64);
  const recs = synthRecords(sha);
  assert.equal(recs.length, 504, 'fixture record count');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'p311-selftest-'));
  selftestDir = tmp;
  function dirOf(rs, sh, resyncStdout = true) {
    const idText = ['head=' + 'h'.repeat(40), 'rustc=rustc 1.0', 'cpu=cpu', 'os=os',
      'thp=always [madvise] never', `${sh}  p311_judge`].join('\n') + '\n';
    // Default: keep stdout in sync with (possibly mutated) data so negative
    // controls hit their intended assertion, not the stdout/data equality check.
    if (resyncStdout) for (const r of rs) r.stdout = JSON.stringify(r.data);
    fs.writeFileSync(path.join(tmp, 'machine.txt'), idText);
    fs.writeFileSync(path.join(tmp, 'raw.jsonl'), rs.map((r) => JSON.stringify(r)).join('\n') + '\n');
    return tmp;
  }
  const clone = () => JSON.parse(JSON.stringify(recs));
  const expectThrows = (name, fn) => {
    try { fn(); } catch (e) { console.log(`selftest ok: ${name} rejected (${String(e.message).slice(0, 80)})`); return; }
    throw new Error(`selftest: negative control ${name} was NOT rejected`);
  };
  dirOf(recs, sha);
  let { md, csv } = build();
  console.log(`selftest ok: positive fixture (504 records) reduces cleanly`);
  expectThrows('missing launch', () => { const rs = clone(); rs.splice(3, 1); dirOf(rs, sha); build(); });
  expectThrows('duplicate launch', () => { const rs = clone(); rs.push(clone()[7]); dirOf(rs, sha); build(); });
  expectThrows('rep relabelled out of range', () => {
    const rs = clone();
    for (const r of rs) if (r.cell === 'z16' && r.mode === 'warm' && r.rep === 9) r.rep = 11;
    dirOf(rs, sha); build();
  });
  expectThrows('wrong arm order (parity swap)', () => {
    const rs = clone();
    const i = rs.findIndex((r) => r.cell === 'z16' && r.mode === 'warm' && r.rep === 1);
    [rs[i].arm, rs[i + 1].arm] = [rs[i + 1].arm, rs[i].arm];
    dirOf(rs, sha); build();
  });
  expectThrows('wrong order label', () => { const rs = clone(); rs[0].order = 'BAAB'; dirOf(rs, sha); build(); });
  expectThrows('one launch per arm only (third removed)', () => {
    const rs = clone();
    const i = rs.findIndex((r) => r.cell === 'z16' && r.mode === 'warm' && r.rep === 1 && r.pos === 2);
    rs.splice(i, 1);
    dirOf(rs, sha); build();
  });
  expectThrows('checksum differs across arms', () => {
    const rs = clone();
    rs.find((r) => r.arm === 'sefer' && r.rep === 1 && r.cell === 'z16' && r.mode === 'warm').data.checksum = '999';
    dirOf(rs, sha); build();
  });
  expectThrows('ops != frees', () => { const rs = clone(); rs[0].data.frees = 20479; dirOf(rs, sha); build(); });
  expectThrows('ops wrong for cell (single launch)', () => {
    const rs = clone();
    const i = rs.findIndex((r) => r.cell === 'z16' && r.mode === 'warm' && r.rep === 1 && r.pos === 0);
    // Break all three counter checks together (ops/allocs/frees share one
    // wrong value) so ops==allocs/ops==frees pass and the failure lands on
    // the per-cell oracle `ops == CELL_OPS[cell]` itself; the default strict
    // dirOf then re-syncs stdout with data.
    rs[i].data.ops = CELL_OPS.z16 + 1;
    rs[i].data.allocs = CELL_OPS.z16 + 1;
    rs[i].data.frees = CELL_OPS.z16 + 1;
    dirOf(rs, sha); build();
  });
  expectThrows('zero ns_per_op', () => { const rs = clone(); rs[0].data.ns_per_op = 0; dirOf(rs, sha); build(); });
  expectThrows('non-finite ns_per_op', () => { const rs = clone(); rs[0].data.ns_per_op = Infinity; dirOf(rs, sha); build(); });
  expectThrows('nonzero child exit', () => { const rs = clone(); rs[0].exit = 2; dirOf(rs, sha); build(); });
  expectThrows('zero wait4 CPU', () => { const rs = clone(); rs[0].rusage.utime_s = 0; rs[0].rusage.stime_s = 0; dirOf(rs, sha); build(); });
  expectThrows('zero wait4 RSS', () => { const rs = clone(); rs[0].rusage.maxrss_kb = 0; dirOf(rs, sha); build(); });
  expectThrows('second binary hash (arms differ)', () => {
    const rs = clone();
    for (const r of rs) if (r.arm === 'mi') r.bin_sha256 = 'b'.repeat(64);
    dirOf(rs, sha); build();
  });
  expectThrows('bin sha not in identity', () => { const rs = clone(); rs[0].bin_sha256 = 'c'.repeat(64); dirOf(rs, sha); build(); });
  expectThrows('judge arm echo mismatch', () => { const rs = clone(); rs[0].data.arm = 'mi'; dirOf(rs, sha); build(); });
  expectThrows('judge mode echo mismatch', () => { const rs = clone(); rs[0].data.mode = 'fresh'; dirOf(rs, sha); build(); });
  expectThrows('judge size echo mismatch', () => { const rs = clone(); rs[0].data.size = 17; dirOf(rs, sha); build(); });
  expectThrows('missing judge field', () => { const rs = clone(); delete rs[0].data.checksum; dirOf(rs, sha); build(); });
  expectThrows('extra judge field', () => { const rs = clone(); rs[0].data.junk = 1; dirOf(rs, sha); build(); });
  expectThrows('non-integer checksum', () => { const rs = clone(); rs[0].data.checksum = '1.5'; dirOf(rs, sha); build(); });
  expectThrows('numeric checksum (precision hazard)', () => { const rs = clone(); rs[0].data.checksum = 18446744073709551615; dirOf(rs, sha); build(); });
  expectThrows('non-canonical checksum (leading zero)', () => { const rs = clone(); rs[0].data.checksum = '012345'; dirOf(rs, sha); build(); });
  expectThrows('extra non-empty stdout line', () => {
    const rs = clone(); rs[0].stdout += '\nnoise';
    dirOf(rs, sha, false); build();
  });
  expectThrows('stdout/data mismatch', () => {
    const rs = clone(); rs[0].data.checksum = '999';
    dirOf(rs, sha, false); build();
  });
  expectThrows('stdout not a JSON line', () => {
    const rs = clone(); rs[0].stdout = 'not json';
    dirOf(rs, sha, false); build();
  });
  expectThrows('bad THP mode', () => {
    fs.writeFileSync(path.join(tmp, 'machine.txt'),
      ['head=' + 'h'.repeat(40), 'rustc=rustc 1.0', 'cpu=cpu', 'os=os',
        'thp=madvise [always] never', `${sha}  p311_judge`].join('\n') + '\n');
    build();
  });
  expectThrows('no sha lines in identity', () => {
    fs.writeFileSync(path.join(tmp, 'machine.txt'),
      ['head=' + 'h'.repeat(40), 'rustc=rustc 1.0', 'cpu=cpu', 'os=os', 'thp=[madvise]'].join('\n') + '\n');
    build();
  });
  // Round-trip: rebuild clean fixture, write outputs, byte --check, then corrupt.
  dirOf(recs, sha);
  ({ md, csv } = build());
  fs.writeFileSync(path.join(tmp, 'p311_report.md'), md);
  fs.writeFileSync(path.join(tmp, 'p311_report.csv'), csv);
  const self = url.fileURLToPath(import.meta.url);
  const run = (args) => spawnSync(process.execPath, [self, '--dir', tmp, ...args], { encoding: 'utf8' });
  let r = run(['--check', tmp]);
  assert.equal(r.status, 0, `--check round-trip failed: ${r.stderr}`);
  console.log('selftest ok: file round-trip + byte --check (positive passes)');
  fs.writeFileSync(path.join(tmp, 'p311_report.csv'),
    fs.readFileSync(path.join(tmp, 'p311_report.csv'), 'utf8').replace(/,9\n/, ',8\n'));
  r = run(['--check', tmp]);
  assert.notEqual(r.status, 0, '--check did not reject a modified csv');
  console.log('selftest ok: modified csv rejected by --check');
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`selftest ok: node ${process.version}, ${os.platform()} (no cargo, no git, no network)`);
}

function main() {
  if (argv.includes('--selftest')) return selftest();
  const dir = arg('--dir');
  assert(dir, 'usage: --dir <dir> [--md out.md --csv out.csv | --check <dir>] | --selftest');
  const { md, csv } = build(dir);
  if (argv.includes('--check')) {
    const cd = arg('--check');
    for (const [name, gen] of [['p311_report.md', md], ['p311_report.csv', csv]]) {
      assert(Buffer.from(gen).equals(fs.readFileSync(path.join(cd, name))), `--check: ${name} differs byte-for-byte`);
      console.log(`ok: ${name} byte-identical`);
    }
    return;
  }
  if (argv.includes('--md')) fs.writeFileSync(arg('--md'), md);
  if (argv.includes('--csv')) fs.writeFileSync(arg('--csv'), csv);
  console.log(md);
}

main();
