#!/usr/bin/env node
// P284: time per instruction of the owner phase, from two different runs of the same cells and seeds:
// instruction counts (Callgrind summary.csv, rows `ir,<S>x<B>,<arm>,Ir`, per block) and native wall time (thp probe raw.jsonl, default-THP labels).
// Decomposition asserted: (time ratio) = (Ir ratio) x (ns-per-Ir ratio), all as ratios of medians, Sefer over mimalloc.
// Usage: node time_per_ir.mjs <callgrind summary.csv> <thp raw.jsonl> <out dir>
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';

const [csvFile, rawFile, out] = process.argv.slice(2);
assert(csvFile && rawFile && out, 'usage: time_per_ir.mjs <summary.csv> <raw.jsonl> <out dir>');
fs.mkdirSync(out, { recursive: true });
const ir = new Map();
for (const l of fs.readFileSync(csvFile, 'utf8').split('\n').slice(1)) {
  const c = l.split(',');
  if (c[0] === 'ir' && c[3] === 'Ir') ir.set(`${c[1]}|${c[2]}`, Number(c[4]));
}
const rows = fs.readFileSync(rawFile, 'utf8').split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l));
const med = (a) => { const s = [...a].sort((x, y) => x - y); return s[(s.length - 1) >> 1]; };
const cells = [['4x64', 4, 64], ['16x64', 16, 64], ['64x64', 64, 64], ['16x1024', 16, 1024]];
const md = ['## Time per instruction of the owner phase\n',
  'Ir per block: Callgrind run (`--toggle-collect` on the owner loop). Time: native run, labels `sefer` / `mi` (machine-default THP), upper-middle median of the repetitions. Same cells and seeds, different processes: the ratio below is a derived figure, not a counter reading.\n',
  '| cell | blocks | Sefer Ir | mimalloc Ir | Ir ratio | Sefer time (ms) | mimalloc time (ms) | time ratio | Sefer ns/Ir | mimalloc ns/Ir | ns/Ir ratio |',
  '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|'];
const csv = ['cell,sefer_ir,mi_ir,sefer_ns,mi_ns,sefer_ns_per_ir,mi_ns_per_ir,ir_ratio,time_ratio,ns_per_ir_ratio'];
for (const [c, S, B] of cells) {
  const pick = (label) => rows.filter((r) => r.label === label && r.rec.S === S && r.rec.block_size === B);
  const sr = pick('sefer'), mr = pick('mi');
  assert(sr.length > 0 && mr.length === sr.length, `${c}: reps`);
  const blocks = sr[0].rec.blocks_total;
  assert(sr.every((r) => r.rec.blocks_total === blocks) && mr.every((r) => r.rec.blocks_total === blocks));
  const sIr = ir.get(`${c}|clean`) * blocks, mIr = ir.get(`${c}|mi`) * blocks;
  const sNs = med(sr.map((r) => r.rec.owner_phase_total_ns)), mNs = med(mr.map((r) => r.rec.owner_phase_total_ns));
  const irRatio = sIr / mIr, tRatio = sNs / mNs, nsIr = [sNs / sIr, mNs / mIr];
  assert(Math.abs(tRatio - irRatio * (nsIr[0] / nsIr[1])) < 1e-9 * tRatio, 'decomposition identity');
  md.push(`| ${c} | ${blocks} | ${(sIr / 1e6).toFixed(1)} M | ${(mIr / 1e6).toFixed(1)} M | ${irRatio.toFixed(2)} | ${(sNs / 1e6).toFixed(2)} | ${(mNs / 1e6).toFixed(2)} | ${tRatio.toFixed(2)} | ${nsIr[0].toFixed(4)} | ${nsIr[1].toFixed(4)} | ${(nsIr[0] / nsIr[1]).toFixed(2)} |`);
  csv.push([c, sIr, mIr, sNs, mNs, nsIr[0], nsIr[1], irRatio, tRatio, nsIr[0] / nsIr[1]].join(','));
}
md.push('');
fs.writeFileSync(path.join(out, 'time_per_ir.md'), md.join('\n') + '\n');
fs.writeFileSync(path.join(out, 'time_per_ir.csv'), csv.join('\n') + '\n');
console.log(md.join('\n'));
