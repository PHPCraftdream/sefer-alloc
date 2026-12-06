#!/usr/bin/env node
// P308 non-G1 standing reducer. Cargo-free: reads only the two raw artifact
// archives (raw JSONL + machine identity text produced by
// .github/workflows/g1-leafpool-paired.yml) and derives CSV + Markdown tables.
// Validates full cell/repetition arm coverage, ABBA/BAAB labels and positions,
// nonzero wait4 metadata, binary SHA256 identity against the identity files,
// and checksum/operation consistency where the judge exposes it. Statistics:
// paired per-rep log ratios, geometric mean, 95% two-sided Student-t interval
// (n=9, df=8). --check byte-compares generated files; --selftest runs a
// synthetic fixture with negative controls. Never invokes cargo/git.
// usage:
//   node scripts/p308_nong1_report.mjs --job-a <dir> --job-b <dir> --csv <out.csv> --md <out.md>
//   node scripts/p308_nong1_report.mjs --job-a <dir> --job-b <dir> --check <dir>
//   node scripts/p308_nong1_report.mjs --selftest
import assert from 'node:assert/strict';
import fs from 'node:fs';
import zlib from 'node:zlib';
import os from 'node:os';
import path from 'node:path';
import url from 'node:url';
import { spawnSync } from 'node:child_process';

const REPS = 9;
const T95_DF8 = 2.306;
const RP2_SHAPES = [[4, 64], [16, 64], [64, 64], [16, 1024]];
const RP2_SEQ = { ABBA: ['clean', 'mi', 'mi', 'clean'], BAAB: ['mi', 'clean', 'clean', 'mi'] };
const REALLOC_CELLS = 12; // 4 geometric patterns + oscillation + neighbour pressure, each × copied/untouched

const MT_SEQ = { ABBA: ['sefer', 'mimalloc', 'mimalloc', 'sefer'], BAAB: ['mimalloc', 'sefer', 'sefer', 'mimalloc'] };
const REALLOC_SEQ = { ABBA: ['sefer', 'mimalloc', 'mimalloc', 'sefer'], BAAB: ['mimalloc', 'sefer', 'sefer', 'mimalloc'] };
// Exact expected (pattern,payload) shape of run_all in
// examples/r34_23_realloc_direct_gate.rs: four geometric names × copied and
// untouched, shrink_grow_osc × copied and untouched, neighbour_pressure ×
// copied and untouched (names read from the Pattern constants and the two
// run_cell call sites).
const REALLOC_EXPECTED_CELLS = ['geometric_x2_4mib/copied', 'geometric_x2_4mib/untouched',
  'geometric_x2_1mib/copied', 'geometric_x2_1mib/untouched',
  'geometric_x1p5_1mib/copied', 'geometric_x1p5_1mib/untouched',
  'geometric_x1p25_1mib/copied', 'geometric_x1p25_1mib/untouched',
  'shrink_grow_osc/copied', 'shrink_grow_osc/untouched',
  'neighbour_pressure/copied', 'neighbour_pressure/untouched'];
const MT_CELLS = ['larson_T1', 'larson_T4', 'mstress_T1', 'mstress_T4'];

const BTP_GROUPS = ['direct', 'churn', 'churn_write'];

const BTP_SIZES = [16, 64, 256, 1024];

const BTP_ARMS = ['sefer', 'mimalloc', 'system'];
const BTP_PERMS = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
// Fixed bench_table_paired launch shape (`b425`-style: the workflow launches
// `bench-table-paired 50 2 steady`): 50 rounds, 2 calls/sample, steady regime,
// OPS=1024 → 2048 pairs per sample, exactly 9 unique reps 1..9.
const BTP_ROUNDS = 50;
const BTP_CALLS = 2;
const BTP_PAIRS = 2048;

const CANON_DEC = /^(0|[1-9][0-9]*)$/;

const argv = process.argv.slice(2);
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
  // Kernel read-back looks like `always [madvise] never`; the ACTIVE mode is
  // the bracketed one. Accept either the raw kernel string or a bare mode
  // (synthetic fixtures); the active mode must be madvise.
  const active = /\[([a-z]+)\]/.exec(id.thp);
  const mode = active ? active[1] : id.thp.trim();
  assert.equal(mode, 'madvise', `${file}: THP active mode must be madvise, got ${id.thp}`);
  id.thp = 'madvise';
  assert(id.shas.size > 0, `${file}: no sha256 lines`);
  return id;
}

function checkCommon(rec, where, id) {
  assert.equal(rec.exit, 0, `${where}: nonzero child exit`);
  const ru = rec.rusage;
  assert(Number.isFinite(ru.utime_s) && ru.utime_s >= 0, `${where}: wait4 utime`);
  assert(Number.isFinite(ru.stime_s) && ru.stime_s >= 0, `${where}: wait4 stime`);
  assert(ru.utime_s + ru.stime_s > 0, `${where}: zero wait4 CPU`);
  assert(Number.isFinite(ru.maxrss_kb) && ru.maxrss_kb > 0, `${where}: zero wait4 RSS`);
  assert.equal(rec.bin_sha256, id.shas.get(rec.bin), `${where}: binary sha not in identity for ${rec.bin}`);
}

function checkPairing(recs, arms, where, rp2Seq = null) {
  for (const [, pair] of recs) {
    const rep = pair[0].rep;
    const order = rep % 2 ? 'AB' : 'BA';
    const seq = rp2Seq ? (order === 'AB' ? rp2Seq.ABBA : rp2Seq.BAAB)
      : (order === 'AB' ? arms : [...arms].reverse());
    assert.equal(pair.length, seq.length, `${where}: rep ${rep} arm count`);
    pair.forEach((r, pos) => {
      assert.equal(r.arm, seq[pos], `${where}: rep ${rep} pos ${pos} arm ${r.arm} != ${seq[pos]}`);
      assert.equal(r.pos, pos, `${where}: rep ${rep} pos field`);
      assert.equal(r.order, rp2Seq ? (order === 'AB' ? 'ABBA' : 'BAAB') : order, `${where}: rep ${rep} order label`);
    });
  }
}

function byPair(recs, keyFn) {
  const m = new Map();
  for (const r of recs) {
    const k = `${keyFn(r)}#${r.rep}`;
    if (!m.has(k)) m.set(k, []);
    m.get(k).push(r);
  }
  return m;
}

function expectRepKeys(pairs, cells, where) {
  const want = new Set(cells.flatMap((c) => [1, 2, 3, 4, 5, 6, 7, 8, 9].map((r) => `${c}#${r}`)));
  const got = new Set(pairs.keys());
  for (const k of want) assert(got.has(k), `${where}: missing pair ${k}`);
  for (const k of got) assert(want.has(k), `${where}: unexpected pair ${k} (out-of-range rep?)`);
  assert.equal(got.size, want.size, `${where}: pair key count ${got.size} != ${want.size}`);
}

function pairedStats(logs) {
  assert.equal(logs.length, REPS, `paired reps: ${logs.length}`);
  assert(logs.every((l) => Number.isFinite(l)), `non-finite paired log ratio: ${logs.filter((l) => !Number.isFinite(l))}`);
  const m = logs.reduce((x, y) => x + y, 0) / REPS;
  const sd = Math.sqrt(logs.reduce((u, v) => u + (v - m) ** 2, 0) / (REPS - 1));
  const half = (T95_DF8 * sd) / Math.sqrt(REPS);
  return { gm: Math.exp(m), lo: Math.exp(m - half), hi: Math.exp(m + half) };
}

const f3 = (x) => x.toFixed(3);

// ── RP2 ──────────────────────────────────────────────────────────────────────
const RP2_INNER_ARM = { clean: 'sefer', mi: 'mimalloc', oracle: 'sefer_oracle' };
// Sefer-only fields that must be JSON null on the clean sefer and mimalloc
// arms (conventions of examples/rp2_owner_phase_judge.rs and
// scripts/rp2_owner_phase_report.mjs).
const RP2_SEFER_ONLY = ['foreign_publish_ok_delta', 'foreign_or_unroutable_frees',
  'sidecar_reclaim_delta'];

const med = (xs) => { const s = [...xs].sort((a, b) => a - b); return s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2; };

function reduceRp2(recs, id) {
  assert.equal(recs.length, RP2_SHAPES.length * REPS * 5, `rp2 record count ${recs.length}`);
  const seen = new Set();
  const armSha = new Map();
  const oracle = new Map();
  for (const r of recs) {
    const where = `rp2 ${r.cell} rep ${r.rep} ${r.arm}`;
    assert(RP2_SHAPES.some(([s, b]) => r.cell === `total_S${s}_B${b}`), `${where}: cell identity`);
    assert([1, 2, 3, 4, 5, 6, 7, 8, 9].includes(r.rep), `${where}: rep`);
    checkCommon(r, where, id);
    const prev = armSha.get(r.arm);
    if (prev) assert.equal(prev, r.bin_sha256, `rp2: ${r.arm} binary sha varies`);
    armSha.set(r.arm, r.bin_sha256);
    for (const f of ['seed', 'input_checksum', 'output_checksum'])
      assert(typeof r.data[f] === 'string' && CANON_DEC.test(r.data[f]), `${where}: ${f} not canonical decimal string`);
    // P276/RP2 reducer convention (scripts/rp2_owner_phase_report.mjs:211): a
    // record's input and output checksums are EQUAL for the identical
    // deterministic workload.
    assert.equal(r.data.input_checksum, r.data.output_checksum, `${where}: input/output checksum mismatch`);
    // Wrapper label vs the binary's own compile-time arm echo.
    assert.equal(r.data.arm, RP2_INNER_ARM[r.arm], `${where}: inner arm ${r.data.arm} != wrapper ${r.arm}`);
    assert.equal(r.data.mode, 'total', `${where}: mode echo must be total`);
    // Build-cfg echo must agree with the arm (conventions of
    // scripts/rp2_owner_phase_report.mjs).
    assert.equal((r.data.arm === 'mimalloc'), r.data.rp2_mimalloc_cfg === true,
      `${where}: rp2_mimalloc_cfg ${r.data.rp2_mimalloc_cfg} contradicts arm ${r.data.arm}`);
    assert.equal(r.data.sefer_stats_present, r.arm === 'oracle', `${where}: sefer_stats_present`);
    if (r.arm === 'oracle') {
      assert.equal(r.order, 'oracle', `${where}: oracle order`);
      assert.equal(r.pos, 4, `${where}: oracle pos`);
      // Activation evidence (only the oracle arm carries observers): the
      // sidecar reclaim oracle must be present with a POSITIVE delta — a
      // null or zero means the activation oracle never fired.
      assert.equal(r.data.sidecar_oracle_present, true, `${where}: sidecar_oracle_present must be true on the oracle arm`);
      assert(Number.isSafeInteger(r.data.sidecar_reclaim_delta) && r.data.sidecar_reclaim_delta > 0,
        `${where}: oracle activation failed — sidecar_reclaim_delta ${r.data.sidecar_reclaim_delta} must be a positive integer`);
      // Contract of scripts/rp2_owner_phase_report.mjs:233-238: the
      // publication oracle must be a positive integer AND cover >= 95% of
      // the workload's blocks.
      assert(Number.isSafeInteger(r.data.blocks_total) && r.data.blocks_total > 0,
        `${where}: blocks_total ${r.data.blocks_total} must be a positive integer`);
      assert(Number.isSafeInteger(r.data.foreign_publish_ok_delta) && r.data.foreign_publish_ok_delta > 0,
        `${where}: foreign_publish_ok_delta ${r.data.foreign_publish_ok_delta} must be a positive integer`);
      assert(r.data.foreign_publish_ok_delta * 100 >= r.data.blocks_total * 95,
        `${where}: activation failure — foreign_publish_ok_delta ${r.data.foreign_publish_ok_delta}` +
        ` < 95% of blocks_total ${r.data.blocks_total}`);
      const k = `${r.cell}#${r.rep}`;
      assert(!oracle.has(k), `${where}: duplicate oracle`);
      oracle.set(k, r);
    } else {
      // clean sefer / mimalloc arms have NO observers: every Sefer-only
      // field must be JSON null (reject any filled value, including zero).
      for (const f of RP2_SEFER_ONLY)
        assert(r.data[f] === null, `${where}: Sefer-only field ${f} must be null on arm ${r.arm}`);
      assert.equal(r.data.sidecar_oracle_present, false, `${where}: sidecar_oracle_present must be false off the oracle arm`);
      const k = `${r.cell}/${r.arm}/${r.rep}/${r.pos}`;
      assert(!seen.has(k), `${where}: duplicate paired record`);
      seen.add(k);
    }
  }
  const pairs = byPair(recs.filter((r) => r.arm !== 'oracle'), (r) => r.cell);
  checkPairing(pairs, null, 'rp2', RP2_SEQ);
  for (const [k, pair] of pairs) {
    const [cell, rep] = k.split('#');
    const o = oracle.get(`${cell}#${rep}`);
    assert(o, `rp2 ${cell} rep ${rep}: missing oracle launch`);
    // Oracle launch shares the rep's seed and input checksum (u64 identity):
    // ALL FOUR paired-arm seeds must be one identical value first.
    const seedSet = new Set(pair.map((r) => r.data.seed));
    assert.equal(seedSet.size, 1, `rp2 ${cell} rep ${rep}: seed differs across arms`);
    assert.equal(o.data.seed, [...seedSet][0], `rp2 ${cell} rep ${rep}: oracle seed differs from the pair`);
    const iSum = new Set(pair.map((r) => r.data.input_checksum));
    assert.equal(iSum.size, 1, `rp2 ${cell} rep ${rep}: input checksum differs across arms`);
    assert.equal(o.data.input_checksum, [...iSum][0], `rp2 ${cell} rep ${rep}: oracle input checksum differs`);
    // Sefer arms (clean + oracle) must agree on the output checksum: the two
    // clean launches agree with each other, and the oracle launch must equal
    // the clean Sefer output checksum for the same cell/rep.
    const clean = pair.filter((r) => r.arm === 'clean');
    const oSum = new Set(clean.map((r) => r.data.output_checksum));
    assert.equal(oSum.size, 1, `rp2 ${cell} rep ${rep}: output checksum differs (clean duplicates)`);
    assert.equal(o.data.output_checksum, clean[0].data.output_checksum,
      `rp2 ${cell} rep ${rep}: oracle output_checksum != clean Sefer output_checksum`);
  }
  const rows = [];
  for (const [s, b] of RP2_SHAPES) {
    const cell = `total_S${s}_B${b}`;
    const logs = [];
    for (let rep = 1; rep <= REPS; rep++) {
      const pair = pairs.get(`${cell}#${rep}`);
      const mean = (arm) => pair.filter((r) => r.arm === arm).reduce((u, r) => {
        const ns = r.data.owner_phase_total_ns;
        assert(Number.isFinite(ns) && ns > 0, `rp2 ${cell} rep ${rep} ${r.arm}: owner_phase_total_ns ${ns}`);
        return u + ns;
      }, 0) / 2;
      logs.push(Math.log(mean('clean') / mean('mi')));
    }
    const cellRecs = [...pairs.entries()].filter(([k]) => k.startsWith(`${cell}#`)).flatMap(([, p]) => p);
    const cleanRss = med(cellRecs.filter((r) => r.arm === 'clean').map((r) => r.rusage.maxrss_kb));
    const miRss = med(cellRecs.filter((r) => r.arm === 'mi').map((r) => r.rusage.maxrss_kb));
    assert(Number.isFinite(cleanRss) && cleanRss > 0 && Number.isFinite(miRss) && miRss > 0, `${cell}: rss medians`);
    rows.push({ cell, ...pairedStats(logs), rssA: cleanRss, rssB: miRss });
  }
  return { rows, armSha };
}

// ── MT ───────────────────────────────────────────────────────────────────────
function reduceMt(recs, id) {
  assert.equal(recs.length, MT_CELLS.length * REPS * 4, `mt record count ${recs.length}`);
  for (const r of recs) {
    assert(MT_CELLS.includes(r.cell), `mt: unexpected cell ${r.cell}`);
    checkCommon(r, `mt ${r.cell} rep ${r.rep} ${r.arm}`, id);
    assert(Number.isFinite(r.ops_per_sec) && r.ops_per_sec > 0, `mt: ops_per_sec`);
  }
  const pairs = byPair(recs, (r) => r.cell);
  checkPairing(pairs, null, 'mt', MT_SEQ);
  expectRepKeys(pairs, MT_CELLS, 'mt');
  const rows = [];
  for (const cell of MT_CELLS) {
    const logs = [];
    for (let rep = 1; rep <= REPS; rep++) {
      const pair = pairs.get(`${cell}#${rep}`);
      const rate = (arm) => pair.filter((r) => r.arm === arm).reduce((u, r) => u + r.ops_per_sec, 0) / 2;
      logs.push(Math.log(rate('mimalloc') / rate('sefer')));
    }
    const cellRecs = [...pairs.entries()].filter(([k]) => k.startsWith(`${cell}#`)).flatMap(([, p]) => p);
    const rssA = med(cellRecs.filter((r) => r.arm === 'sefer').map((r) => r.rusage.maxrss_kb));
    const rssB = med(cellRecs.filter((r) => r.arm === 'mimalloc').map((r) => r.rusage.maxrss_kb));
    assert(rssA > 0 && rssB > 0, `mt ${cell}: rss medians`);
    rows.push({ cell, ...pairedStats(logs), rssA, rssB });
  }
  return { rows };
}

// ── realloc ──────────────────────────────────────────────────────────────────
function reduceRealloc(recs, id) {
  assert.equal(recs.length, REPS * 4, `realloc record count ${recs.length}`);
  const key = (s) => `${s[0]}/${s[1]}`;
  const EXPECTED_CELLS = new Set(REALLOC_EXPECTED_CELLS);
  for (const r of recs) {
    checkCommon(r, `realloc rep ${r.rep} ${r.arm}`, id);
    assert.equal(r.samples.length, REALLOC_CELLS, `realloc rep ${r.rep} ${r.arm}: cell count`);
    for (const s of r.samples) {
      assert(EXPECTED_CELLS.has(key(s)), `realloc rep ${r.rep} ${r.arm}: unexpected cell ${key(s)}`);
      assert(Number.isFinite(s[3]) && s[3] > 0, `realloc rep ${r.rep} ${r.arm}: ns`);
    }
  }
  const pairs = byPair(recs, () => 'realloc');
  checkPairing(pairs, null, 'realloc', REALLOC_SEQ);
  expectRepKeys(pairs, ['realloc'], 'realloc');
  const cells = new Map();
  for (const [, pair] of pairs) {
    const a = pair.filter((r) => r.arm === 'sefer'), b = pair.filter((r) => r.arm === 'mimalloc');
    assert.equal(a.length, 2, `realloc rep ${pair[0].rep}: two sefer launches`);
    assert.equal(b.length, 2, `realloc rep ${pair[0].rep}: two mimalloc launches`);
    const expectedSorted = JSON.stringify([...EXPECTED_CELLS].sort());
    for (const r of pair) {
      assert.equal(new Set(r.samples.map(key)).size, REALLOC_CELLS, `realloc rep ${r.rep} ${r.arm}: duplicate cells`);
      assert.equal(JSON.stringify([...new Set(r.samples.map(key))].sort()), expectedSorted,
        `realloc rep ${r.rep} ${r.arm}: cell set != expected example shape`);
      for (let i = 0; i < REALLOC_CELLS; i++)
        assert.equal(key(r.samples[i]), key(pair[0].samples[i]), `realloc rep ${r.rep} ${r.arm}: cell order differs`);
    }
  }
  const repsOf = (arm) => [...pairs.values()].map((pair) => pair.filter((r) => r.arm === arm));
  const meanNs = (recs, i) => recs.reduce((u, r) => u + r.samples[i][3], 0) / 2;
  const pair0 = [...pairs.values()][0];
  for (let i = 0; i < REALLOC_CELLS; i++) {
    const name = key(pair0[0].samples[i]);
    const logs = [];
    for (const pair of pairs.values()) {
      const a = pair.filter((r) => r.arm === 'sefer'), b = pair.filter((r) => r.arm === 'mimalloc');
      logs.push(Math.log(meanNs(a, i) / meanNs(b, i)));
    }
    cells.set(name, logs);
  }
  const rows = [...cells.entries()].map(([cell, logs]) => ({ cell, ...pairedStats(logs) }));
  assert.equal(rows.length, REALLOC_CELLS, 'realloc: cell coverage');
  const rssA = med(repsOf('sefer').flat().map((r) => r.rusage.maxrss_kb));
  const rssB = med(repsOf('mimalloc').flat().map((r) => r.rusage.maxrss_kb));
  assert(rssA > 0 && rssB > 0, 'realloc: rss medians');
  for (const r of rows) { r.rssA = rssA; r.rssB = rssB; }
  return { rows };
}

// ── bench_table_paired (same-process; whole-process wait4 only) ─────────────
function reduceBtp(recs, id) {
  assert.equal(recs.length, REPS, `btp process count ${recs.length}`);
  for (const r of recs) {
    checkCommon(r, `btp rep ${r.rep}`, id);
    assert.equal(r.arm, 'mixed', 'btp: in-process arm label');
  }
  // Fixed launch shape: exactly 9 unique reps 1..9, no duplicate rep labels.
  const reps = recs.map((r) => r.rep);
  assert.deepEqual([...new Set(reps)].sort((a, b) => a - b), [1, 2, 3, 4, 5, 6, 7, 8, 9],
    `btp: reps must be exactly 1..9, got ${reps.join(',')}`);
  const n = BTP_ROUNDS;
  const mins = new Map();
  for (const r of recs) {
    const seen = new Set();
    for (const x of r.rows) {
      assert(Object.keys(x).join() === 'round,group,size,arm,order,calls,regime,pairs,ns_per_pair', 'btp: keys');
      assert(BTP_GROUPS.includes(x.group) && BTP_SIZES.includes(x.size) && BTP_ARMS.includes(x.arm), 'btp: unknown cell');
      assert(Number.isInteger(x.round) && x.round >= 0 && x.round < n, 'btp: round');
      assert(Number.isFinite(x.ns_per_pair) && x.ns_per_pair > 0, 'btp: ns_per_pair');
      assert.equal(x.calls, BTP_CALLS, `btp: calls ${x.calls} != ${BTP_CALLS}`);
      assert.equal(x.pairs, BTP_PAIRS, `btp: pairs ${x.pairs} != ${BTP_PAIRS}`);
      assert.equal(x.regime, x.group === 'direct' ? 'direct' : 'steady', `btp: regime ${x.regime} for ${x.group}`);
      const cell = BTP_GROUPS.indexOf(x.group) * BTP_SIZES.length + BTP_SIZES.indexOf(x.size);
      assert.equal(x.order, BTP_PERMS[(x.round + cell) % 6].indexOf(BTP_ARMS.indexOf(x.arm)), 'btp: permutation position');
      const k = `${x.round}/${x.group}/${x.size}/${x.arm}`;
      assert(!seen.has(k), `btp rep ${r.rep}: duplicate ${k}`);
      seen.add(k);
      const mk = `${x.group}/${x.size}/${x.arm}`;
      if (!mins.has(mk)) mins.set(mk, []);
      mins.get(mk)[r.rep - 1] = Math.min(mins.get(mk)[r.rep - 1] ?? Infinity, x.ns_per_pair);
    }
    assert.equal(seen.size, n * BTP_GROUPS.length * BTP_SIZES.length * BTP_ARMS.length, `btp rep ${r.rep}: grid coverage`);
  }
  const rss = recs.map((r) => r.rusage.maxrss_kb);
  const rows = [];
  for (const g of BTP_GROUPS) {
    for (const size of BTP_SIZES) {
      const logs = [];
      for (let rep = 0; rep < REPS; rep++) {
        const s = mins.get(`${g}/${size}/sefer`)[rep], m = mins.get(`${g}/${size}/mimalloc`)[rep];
        logs.push(Math.log(s / m));
      }
      rows.push({ cell: `${g}/${size}B`, ...pairedStats(logs), wholeProcRssMedianKb: [...rss].sort((a, b) => a - b)[(REPS - 1) / 2] });
    }
  }
  return { rows, note: 'whole-process aggregate RSS only; no per-arm RSS is claimable for this family' };
}

// ── Report assembly ──────────────────────────────────────────────────────────
function buildReport(jobA, jobB) {
  assert.equal(jobA.id.head, jobB.id.head, 'HEAD differs between the two jobs');
  assert.equal(jobA.id.thp, 'madvise', 'job A THP must be madvise');
  assert.equal(jobB.id.thp, 'madvise', 'job B THP must be madvise');
  const rp2 = reduceRp2(jobA.records, jobA.id);
  const mt = reduceMt(jobB.records.filter((r) => r.family === 'mt'), jobB.id);
  const realloc = reduceRealloc(jobB.records.filter((r) => r.family === 'realloc'), jobB.id);
  const btp = reduceBtp(jobB.records.filter((r) => r.family === 'btp'), jobB.id);
  const line = (md) => md;
  const csv = ['family,cell,ratio_gm,ratio_lo,ratio_hi,rss_sefer_median_kb,rss_mi_median_kb,rss_ratio,whole_process_rss_median_kb,reps'];
  const md = [
    '# P308 non-G1 standing slot — paired ratios (Sefer / mimalloc)', '',
    'Derived only from the raw JSONL + machine identity files of workflow',
    '`.github/workflows/g1-leafpool-paired.yml` (both jobs, same HEAD). Time ratio > 1 means Sefer slower.',
    `HEAD \`${jobA.id.head}\`, rustc \`${jobA.id.rustc}\` / \`${jobB.id.rustc}\`,`,
    `CPU A: ${jobA.id.cpu}; CPU B: ${jobB.id.cpu}; OS A: ${jobA.id.os}; OS B: ${jobB.id.os}; THP madvise (both, recorded).`,
    `${REPS} repetitions, paired per-rep log ratios, geometric mean with 95% two-sided t interval (df 8).`, '',
  ];
  const addFamily = (name, fam, note) => {
    md.push(line(`## ${name}`), '');
    if (note) md.push(note, '');
    md.push('| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |', '|---|---:|---:|---:|');
    for (const r of fam.rows) {
      const rssRatio = r.rssA !== undefined ? r.rssA / r.rssB : undefined;
      md.push(`| ${r.cell} | ${f3(r.gm)} [${f3(r.lo)}; ${f3(r.hi)}] | ${r.rssA !== undefined ? `${r.rssA} / ${r.rssB}` : `${r.wholeProcRssMedianKb} (aggregate process; NO per-arm RSS)`} | ${rssRatio !== undefined ? f3(rssRatio) : 'n/a (in-process arms)'}`);
      csv.push([name, r.cell, r.gm, r.lo, r.hi, r.rssA ?? '', r.rssB ?? '', rssRatio ?? '', r.wholeProcRssMedianKb ?? '', REPS].join(','));
    }
    md.push('');
  };
  addFamily('rp2 total mode (clean production vs mimalloc; oracle launch per rep not timed; metric owner_phase_total_ns)', rp2);
  addFamily('mt probe (larson/mstress, T=1/4; ABBA/BAAB quadruple per (cell, rep), ratio of paired arm means; time ratio = mean mi rate / mean sefer rate)', mt);
  addFamily('realloc direct gate (production alloc-stats internals, --samples 1; ABBA/BAAB quadruple per rep, all 12 cells per process; ratio of paired arm means)', realloc);
  addFamily('bench_table_paired (production; all three arms in one process, 6 permutations in-process; 9 processes)', btp, btp.note);
  return { md: md.join('\n') + '\n', csv: csv.join('\n') + '\n' };
}

function loadJob(dir, files) {
  return { id: parseIdentity(path.join(dir, files.id)), records: parseJsonl(path.join(dir, files.raw)) };
}

function main() {
  if (argv.includes('--selftest')) return selftest();
  const dirA = arg('--job-a'), dirB = arg('--job-b');
  assert(dirA && dirB, 'usage: --job-a <dir> --job-b <dir> [--csv out.csv --md out.md | --check <dir>]');
  const jobA = loadJob(dirA, { id: 'machine-rp2.txt', raw: 'raw-rp2.jsonl' });
  const jobB = loadJob(dirB, { id: 'machine-nong1.txt', raw: 'raw-mt.jsonl' });
  jobB.records.push(...parseJsonl(path.join(dirB, 'raw-realloc.jsonl')));
  jobB.records.push(...parseJsonl(path.join(dirB, 'raw-btp.jsonl')));
  const { md, csv } = buildReport(jobA, jobB);
  if (argv.includes('--check')) {
    const dir = arg('--check');
    for (const [name, gen] of [['p308_report.md', md], ['p308_report.csv', csv]]) {
      const want = fs.readFileSync(path.join(dir, name));
      assert(Buffer.from(gen).equals(want), `--check: ${name} differs byte-for-byte`);
      console.log(`ok: ${name} byte-identical`);
    }
    return;
  }
  if (argv.includes('--csv')) fs.writeFileSync(arg('--csv'), csv);
  if (argv.includes('--md')) fs.writeFileSync(arg('--md'), md);
  console.log(md);
}

// ── Synthetic fixture + negative controls ────────────────────────────────────
function synthRecords(reps = REPS) {
  const sha = (c) => c.repeat(64);
  const mk = (over) => ({
    family: '', arm: '', rep: 1, pos: 0, order: '', bin: '', bin_sha256: '', argv: [], exit: 0,
    rusage: { utime_s: 0.1, stime_s: 0.05, minflt: 100, maxrss_kb: 1000 }, stdout: '', ...over,
  });
  const out = [];
  for (let rep = 1; rep <= reps; rep++) {
    const seed = String(0x5EED0000 + rep), ics = String(10 ** 15 + rep), ocs = ics;
    for (const [s, b] of RP2_SHAPES) {
      const cell = `total_S${s}_B${b}`;
      const seq = rep % 2 ? RP2_SEQ.ABBA : RP2_SEQ.BAAB;
      const inner = { clean: 'sefer', mi: 'mimalloc', oracle: 'sefer_oracle' };
      const rp2Data = (arm) => ({
        seed, input_checksum: ics, output_checksum: ics, arm: inner[arm],
        rp2_mimalloc_cfg: arm === 'mi', mode: 'total',
        owner_phase_total_ns: s * 1000 + (arm === 'mi' || arm === 'oracle' ? 0 : 200),
        sefer_stats_present: arm === 'oracle', sidecar_oracle_present: arm === 'oracle',
        sidecar_reclaim_delta: arm === 'oracle' ? 12345 : null,
        blocks_total: 1000,
        foreign_publish_ok_delta: arm === 'oracle' ? 999 : null,
        foreign_or_unroutable_frees: null,
      });
      seq.forEach((arm, pos) => out.push(mk({
        family: 'rp2', arm, rep, pos, order: rep % 2 ? 'ABBA' : 'BAAB', cell,
        bin: arm === 'mi' ? 'rp2-mi' : 'rp2-clean', bin_sha256: sha(arm === 'mi' ? 'b' : 'a'),
        data: rp2Data(arm),
      })));
      out.push(mk({
        family: 'rp2', arm: 'oracle', rep, pos: 4, order: 'oracle', cell,
        bin: 'rp2-sefer', bin_sha256: sha('c'),
        data: rp2Data('oracle'),
      }));
    }
    for (const cell of MT_CELLS) {
      const order = rep % 2 ? 'ABBA' : 'BAAB';
      const seq = order === 'ABBA' ? ['sefer', 'mimalloc', 'mimalloc', 'sefer'] : ['mimalloc', 'sefer', 'sefer', 'mimalloc'];
      seq.forEach((arm, pos) => out.push(mk({
        family: 'mt', arm, rep, pos, order, cell, bin: 'b425_mt_probe', bin_sha256: sha('d'),
        ops_per_sec: arm === 'mimalloc' ? 1.2e7 : 1.0e7,
      })));
    }
    {
      const order = rep % 2 ? 'ABBA' : 'BAAB';
      const seq = order === 'ABBA' ? ['sefer', 'mimalloc', 'mimalloc', 'sefer'] : ['mimalloc', 'sefer', 'sefer', 'mimalloc'];
      seq.forEach((arm, pos) => out.push(mk({
        family: 'realloc', arm, rep, pos, order, cell: 'realloc', bin: 'realloc-gate', bin_sha256: sha('e'),
        samples: REALLOC_EXPECTED_CELLS.map((c, i) => [...c.split('/'), 0, arm === 'sefer' ? 1000 + i : 900 + i, 1, 1]),
      })));
    }
    {
      const rows = [];
      for (let round = 0; round < BTP_ROUNDS; round++)
        for (const g of BTP_GROUPS) for (const size of BTP_SIZES)
          BTP_ARMS.forEach((arm, ai) => {
            const cell = BTP_GROUPS.indexOf(g) * BTP_SIZES.length + BTP_SIZES.indexOf(size);
            rows.push({ round, group: g, size, arm, order: BTP_PERMS[(round + cell) % 6].indexOf(ai), calls: BTP_CALLS, regime: g === 'direct' ? 'direct' : 'steady', pairs: BTP_PAIRS, ns_per_pair: arm === 'sefer' ? 120 : 100 });
          });
      out.push(mk({ family: 'btp', arm: 'mixed', rep, pos: rep - 1, order: 'in-process', cell: 'btp', bin: 'bench-table-paired', bin_sha256: sha('f'), rows }));
    }
  }
  return out;
}

const synthIdA = { head: 'h'.repeat(40), rustc: 'rustc 1.0', cpu: 'cpu', os: 'os', thp: 'madvise', shas: new Map([['rp2-clean', 'a'.repeat(64)], ['rp2-mi', 'b'.repeat(64)], ['rp2-sefer', 'c'.repeat(64)]]) };
const synthIdB = { head: 'h'.repeat(40), rustc: 'rustc 1.0', cpu: 'cpu', os: 'os', thp: 'madvise', shas: new Map([['b425_mt_probe', 'd'.repeat(64)], ['realloc-gate', 'e'.repeat(64)], ['bench-table-paired', 'f'.repeat(64)]]) };

function expectThrows(name, fn) {
  try { fn(); } catch (e) { console.log(`selftest ok: ${name} rejected (${String(e.message).slice(0, 90)})`); return; }
  throw new Error(`selftest: negative control ${name} was NOT rejected`);
}

function selftest() {
  const recs = synthRecords();
  const base = () => buildReport({ id: synthIdA, records: recs.filter((r) => r.family === 'rp2') }, { id: synthIdB, records: recs.filter((r) => r.family !== 'rp2') });
  base();
  console.log(`selftest ok: positive fixture (${recs.length} records) reduces cleanly`);
  const clone = () => JSON.parse(JSON.stringify(recs));
  expectThrows('corrupted checksum', () => {
    const rs = clone();
    const rp2 = rs.filter((r) => r.family === 'rp2');
    rp2.find((r) => r.arm === 'clean').data.input_checksum = '999';
    buildReport({ id: synthIdA, records: rp2 }, { id: synthIdB, records: rs.filter((r) => r.family !== 'rp2') });
  });
  expectThrows('duplicate sample', () => {
    const rs = clone();
    rs.push(clone().find((r) => r.family === 'mt' && r.rep === 1));
    buildReport({ id: synthIdA, records: rs.filter((r) => r.family === 'rp2') }, { id: synthIdB, records: rs.filter((r) => r.family !== 'rp2') });
  });
  expectThrows('missing paired sample', () => {
    const rs = clone();
    const i = rs.findIndex((r) => r.family === 'btp' && r.rep === 3);
    rs.splice(i, 1);
    buildReport({ id: synthIdA, records: rs.filter((r) => r.family === 'rp2') }, { id: synthIdB, records: rs.filter((r) => r.family !== 'rp2') });
  });
  expectThrows('wrong arm order', () => {
    const rs = clone();
    const i = rs.findIndex((r) => r.family === 'mt' && r.rep === 1 && r.pos === 0);
    [rs[i].arm, rs[i + 1].arm] = [rs[i + 1].arm, rs[i].arm];
    buildReport({ id: synthIdA, records: rs.filter((r) => r.family === 'rp2') }, { id: synthIdB, records: rs.filter((r) => r.family !== 'rp2') });
  });
  expectThrows('failed oracle activation', () => {
    const rs = clone();
    const o = rs.find((r) => r.family === 'rp2' && r.arm === 'oracle');
    o.data.sidecar_reclaim_delta = 0;
    buildReport({ id: synthIdA, records: rs.filter((r) => r.family === 'rp2') }, { id: synthIdB, records: rs.filter((r) => r.family !== 'rp2') });
  });
  expectThrows('wrong inner arm', () => {
    const rs = clone();
    const r = rs.find((x) => x.family === 'rp2' && x.arm === 'clean');
    r.data.arm = 'sefer_oracle';
    buildReport({ id: synthIdA, records: rs.filter((x) => x.family === 'rp2') }, { id: synthIdB, records: rs.filter((x) => x.family !== 'rp2') });
  });
  expectThrows('publication oracle below 95% of blocks', () => {
    const rs = clone();
    const o = rs.find((r) => r.family === 'rp2' && r.arm === 'oracle');
    o.data.foreign_publish_ok_delta = 900; // 900 * 100 < 1000 * 95
    buildReport({ id: synthIdA, records: rs.filter((r) => r.family === 'rp2') }, { id: synthIdB, records: rs.filter((r) => r.family !== 'rp2') });
  });
  expectThrows('RP2 input/output checksum mismatch', () => {
    const rs = clone();
    const r = rs.find((x) => x.family === 'rp2' && x.arm === 'clean' && x.rep === 1);
    r.data.output_checksum = '1234567890123456';
    buildReport({ id: synthIdA, records: rs.filter((x) => x.family === 'rp2') }, { id: synthIdB, records: rs.filter((x) => x.family !== 'rp2') });
  });
  expectThrows('realloc unknown cell label', () => {
    const rs = clone();
    const r = rs.find((x) => x.family === 'realloc');
    r.samples[0][0] = 'geometric_x9_unknown';
    buildReport({ id: synthIdA, records: rs.filter((x) => x.family === 'rp2') }, { id: synthIdB, records: rs.filter((x) => x.family !== 'rp2') });
  });
  expectThrows('oracle output_checksum != clean', () => {
    const rs = clone();
    const o = rs.find((x) => x.family === 'rp2' && x.arm === 'oracle' && x.rep === 2);
    o.data.input_checksum = o.data.output_checksum = '1234567890123456'; // internally consistent, differs from the clean arm
    buildReport({ id: synthIdA, records: rs.filter((x) => x.family === 'rp2') }, { id: synthIdB, records: rs.filter((x) => x.family !== 'rp2') });
  });
  expectThrows('MT rep 9 relabelled to 11', () => {
    const rs = clone();
    for (const x of rs) if (x.family === 'mt' && x.cell === 'larson_T1' && x.rep === 9) x.rep = 11;
    buildReport({ id: synthIdA, records: rs.filter((x) => x.family === 'rp2') }, { id: synthIdB, records: rs.filter((x) => x.family !== 'rp2') });
  });
  expectThrows('btp wrong launch params', () => {
    const rs = clone();
    const r = rs.find((x) => x.family === 'btp');
    r.rows[0].calls = 3;
    buildReport({ id: synthIdA, records: rs.filter((x) => x.family === 'rp2') }, { id: synthIdB, records: rs.filter((x) => x.family !== 'rp2') });
  });
  expectThrows('bad THP mode', () => {
    buildReport({ id: { ...synthIdA, thp: 'always' }, records: recs.filter((r) => r.family === 'rp2') }, { id: synthIdB, records: recs.filter((r) => r.family !== 'rp2') });
  });
  // Round-trip: file-based inputs, generated outputs, then byte --check.
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'p308-selftest-'));
  try {
    const idText = (id, shas) => [`head=${id.head}`, `rustc=${id.rustc}`, `cpu=${id.cpu}`, `os=${id.os}`, `thp=always [madvise] never`,
      ...shas.map(([n, c]) => `${c.repeat(64)}  ${n}`)].join('\n') + '\n';
    fs.writeFileSync(path.join(tmp, 'machine-rp2.txt'), idText(synthIdA, [['rp2-clean', 'a'], ['rp2-mi', 'b'], ['rp2-sefer', 'c']]));
    fs.writeFileSync(path.join(tmp, 'machine-nong1.txt'), idText(synthIdB, [['b425_mt_probe', 'd'], ['realloc-gate', 'e'], ['bench-table-paired', 'f']]));
    const w = (n, fam) => fs.writeFileSync(path.join(tmp, n), recs.filter((r) => r.family === fam).map((r) => JSON.stringify(r)).join('\n') + '\n');
    w('raw-rp2.jsonl', 'rp2');
    w('raw-mt.jsonl', 'mt');
    w('raw-realloc.jsonl', 'realloc');
    w('raw-btp.jsonl', 'btp');
    const self = url.fileURLToPath(import.meta.url);
    const run = (args) => {
      const r = spawnSync(process.execPath, [self, '--job-a', tmp, '--job-b', tmp, ...args], { encoding: 'utf8' });
      assert.equal(r.status, 0, `selftest round-trip ${args.join(' ')} failed: ${r.stderr}`);
    };
    run(['--md', path.join(tmp, 'p308_report.md'), '--csv', path.join(tmp, 'p308_report.csv')]);
    assert(fs.readFileSync(path.join(tmp, 'p308_report.md'), 'utf8').length > 0, 'selftest: empty md');
    run(['--check', tmp]);
    fs.writeFileSync(path.join(tmp, 'p308_report.csv'), fs.readFileSync(path.join(tmp, 'p308_report.csv'), 'utf8').replace(/,\d/, ',9'));
    let threw = false;
    try { run(['--check', tmp]); } catch { threw = true; }
    assert(threw, 'selftest: --check did not reject a modified csv');
    console.log('selftest ok: file round-trip + byte --check (positive passes, modified csv rejected)');
    // THP negative: kernel format with active [always] must be rejected.
    const goodRp2 = fs.readFileSync(path.join(tmp, 'machine-rp2.txt'), 'utf8').replace('always [madvise] never', 'always [madvise] never');
    fs.writeFileSync(path.join(tmp, 'machine-rp2.txt'), goodRp2.replace('[madvise]', '[always]'));
    threw = false;
    try { run(['--check', tmp]); } catch { threw = true; }
    assert(threw, 'selftest: bracketed [always] THP was NOT rejected');
    console.log('selftest ok: kernel-format THP — bracketed madvise accepted, bracketed [always] rejected');
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  console.log(`selftest ok: node ${process.version}, ${os.platform()} (no cargo, no git, no network)`);
}

main();
