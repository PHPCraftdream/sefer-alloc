// #254 (task 254/258 follow-up): inline code-generation audit, final phase.
// Derives every generated block of docs/research/254_inline_codegen_audit.md from raw gzip data
// only (docs/research/_artifacts/p258/). The cited-symbol excerpt is packaged with P258; the full dump is excluded by the R34-24 >2 MiB ceiling. This script sits beside the
// report in docs/research/; the raw source data was copied from the supplied
// p375/p348 artifacts. No prior P254 leafpool artifact is changed. Never launches a benchmark or
// binary; cargo-free; verification is CI-only.
// Usage (from repo root):
//   node docs/research/p258_inline_audit_report.mjs [--check] [--objdump <path>]
//   --objdump accepts a full, uncompressed text objdump path. Its SHA-256 must match
//   the P258 manifest before any report or CSV output is written.
//   In excerpt-only mode, six full-dump-dependent blocks are NOT regenerated: --check
//   verifies those exact bodies against the provenance-documented expected-body snapshot,
//   and regenerates/checks all other blocks and the summary CSV. With --objdump, every
//   block is regenerated and checked. The full dump is never written by this script.
//   node docs/research/p258_inline_audit_report.mjs --self-test-markers
//      (cargo-free fixture self-test: builds a fixture GENERATED marker pair and asserts the
//       validator REJECTS an empty block body and ACCEPTS a non-empty one; reads/writes no files)
// Raw data (gzip only, except the optional external --objdump argument):
//   P258_cg_{scenario}_{sefer|mi}.out.gz   callgrind --dump-instr=yes output (events: Ir); scenario in
//                                          {grow64, grow1k, growmix, regrow, phase, wild} (p375 audit, g1 binary)
//   P258_ops_{scenario}_{sefer|mi}.json.gz harness run metadata JSON line (`ops` = Ir denominator,
//                                          `ns_per_op` = Callgrind-run stdout timing; not native wall time)
//   P258_g1_objdump.gz (not packaged) / P258_g1_objdump_excerpt.txt
//                                          full uncompressed text dump may be supplied using --objdump <path>;
//                                          its SHA-256 is required. The excerpt retains complete
//                                          selected symbols and all cited instructions, not the full dump.
//   P258_gate_{lto|nolto}_{base|head}_{bench}.out.gz
//          iai-callgrind perf-gate profiles, 33 benches x base/head x lto/nolto (p348/cg evidence,
//          families: small_churn_16b; cold_alloc_free_*; dealloc_own_thread_body_only_16b;
//          dealloc_contains_base_probe_only_16b; dealloc_free_only_16b_n*; aligned_churn_*; realloc_*;
//          large_cache_*). First summary event = Ir; cost lines carry no executable disassembly join.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import { execFileSync } from 'node:child_process';

const assert = (ok, message) => { if (!ok) throw new Error(`p258_inline_audit_report: ${message}`); };
const EXPECTED_OBJDUMP_SHA256 = 'ae921a1a3affd3f74499c4ba44923aa593806ce34b7f440933f66eac4a8052a';
const EXPECTED_EXCERPT_SHA256 = 'ee311062954c694073428c4a5992402f6781fc724a93823e92e221f23ede4f34';
const args = process.argv.slice(2);
let objdumpPath = null;
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--objdump') {
    assert(i + 1 < args.length && !args[i + 1].startsWith('--'), '--objdump requires a path');
    assert(objdumpPath === null, '--objdump may be supplied only once');
    objdumpPath = args[++i];
  } else if (!['--check', '--self-test-markers'].includes(args[i])) {
    throw new Error(`p258_inline_audit_report: unknown option ${args[i]}`);
  }
}
const CHECK = args.includes('--check');
if (args.includes('--self-test-markers')) { selfTestMarkers(); process.exit(0); }
const perf = new URL('./_artifacts/p258/', import.meta.url);
const REPORT = new URL('./254_inline_codegen_audit.md', import.meta.url);
const SUMMARY = new URL('./_artifacts/p258/P258_INLINE_AUDIT_summary.csv', import.meta.url);
const OMITTED_BLOCKS = ['identity', 'scenario', 'edge-rank', 'wild-edges', 'candidates', 'cand-detail'];
const OMITTED_SNAPSHOT = new URL('./_artifacts/p258/P258_omitted_blocks_snapshot.json', import.meta.url);
const SUMMARY_METRICS = [
  'largest_g1_removable_edge_bound', 'largest_g1_removable_edge_bound_per_op',
  'candidate8_growmix_flush_baseline', 'candidate8_growmix_flush_acceptance_threshold',
  'largest_observed_gate_delta', 'largest_observed_gate_delta_percent',
  'wild_full_fast_to_park_calls', 'wild_park_to_full_calls', 'wild_full_to_flush_calls',
];
let FULL_DUMP = false;
// Every report citation that resolves to a real instruction in the pinned g1 objdump.
// Keep this set explicit: in excerpt-only mode it lets --check reject a clipped or stale
// excerpt without pretending that the excerpt is a complete disassembly.
const CITED_INSTRUCTION_ADDRS = [
  0x452ba, 0x454ca, 0x466b3, 0x4690e, 0x46bca, 0x46dfc, 0x4ab1b, 0x4b437, 0x4be14,
  0x4beab, 0x4c0cc, 0x4c1ba, 0x4c2a4, 0x4c2ab, 0x4c2af, 0x4c2b3, 0x4c2b9, 0x4c2bd, 0x4c2c4,
  0x4c2ca, 0x4c2cd, 0x4c2d3, 0x4c2da, 0x4c2e0, 0x4c2e7, 0x4c2ea, 0x4c2ed, 0x4c2f2, 0x4c2f9,
  0x4c2fd, 0x4c2ff, 0x4c303, 0x4c30a, 0x4c30e, 0x4c311, 0x4c314, 0x4c318, 0x4c31c, 0x4c325,
  0x4c32c, 0x4c330, 0x4c332, 0x4c336, 0x4c33c, 0x4c33f, 0x4c341, 0x4c346, 0x4c349, 0x4c34b,
  0x4c382, 0x5507a, 0x5d14d, 0x62856, 0x62859, 0x62861, 0x62869, 0x62871, 0x62876,
  0x6287b, 0x62880, 0x62885, 0x67454, 0x67b58, 0x68c82, 0x68caf, 0x68fbe, 0x68ffc, 0x6c770,
  0x6c7a0, 0xb05a0, 0xb05a4, 0xb05ab, 0xb05ae, 0xb05b1, 0xb05b5,
  0xb05b9, 0xb05bc, 0xb05c0, 0xb05c5, 0xb05c9, 0xb05cc, 0xb05ce, 0xb05d1, 0xb05da, 0xb05dc,
  0xb05e0, 0xb05e3, 0xb05e8, 0xb05ec, 0xb05ee,
];
assert(new Set(CITED_INSTRUCTION_ADDRS).size === CITED_INSTRUCTION_ADDRS.length,
  'duplicate cited instruction address');
const ARMS = ['sefer', 'mi'];
const TOP = 8;
// 33 requested gate benches; families asserted below (counts derived from the artifact file set).
const GATE = [
  'small_churn_16b',
  'cold_alloc_free_256x16b', 'cold_alloc_free_256x16b_2n', 'cold_alloc_free_256x16b_4n', 'cold_alloc_free_256x64b',
  'dealloc_own_thread_body_only_16b', 'dealloc_contains_base_probe_only_16b',
  'dealloc_free_only_16b_n1', 'dealloc_free_only_16b_n8', 'dealloc_free_only_16b_n9',
  'dealloc_free_only_16b_n16', 'dealloc_free_only_16b_n17', 'dealloc_free_only_16b_n32',
  'aligned_churn_640b_a128',
  'realloc_grow', 'realloc_large_equal_8mib', 'realloc_large_equal_8mib_prefix',
  'realloc_large_grow_6_to_8mib', 'realloc_large_grow_6_to_8mib_prefix',
  'realloc_large_shrink_8_to_3mib', 'realloc_large_shrink_8_to_3mib_prefix',
  'realloc_large_shrink_8_to_4p5mib', 'realloc_large_shrink_8_to_4p5mib_prefix',
  'realloc_large_shrink_8_to_6mib', 'realloc_large_shrink_8_to_6mib_prefix',
  'large_cache_eviction_hit_only_41x4mib', 'large_cache_eviction_prefill_only_41x4mib',
  'large_cache_free_slot_search_cycle_only', 'large_cache_free_slot_search_prefill_only',
  'large_cache_hit_only_4mib', 'large_cache_payload_hit_only_4mib',
  'large_cache_payload_prefill_only_4mib', 'large_cache_prefill_only_4mib',
];
const FAMILIES = [
  ['small_churn_16b (exact)', ['small_churn_16b']],
  ['cold_alloc_free_* (all)', GATE.filter((b) => b.startsWith('cold_alloc_free_'))],
  ['dealloc_own_thread_body_only_16b (exact)', ['dealloc_own_thread_body_only_16b']],
  ['dealloc_contains_base_probe_only_16b (exact)', ['dealloc_contains_base_probe_only_16b']],
  ['dealloc_free_only_16b_n* (all)', GATE.filter((b) => /^dealloc_free_only_16b_n\d+$/.test(b))],
  ['aligned_churn_* (all)', GATE.filter((b) => b.startsWith('aligned_churn_'))],
  ['realloc_* (all)', GATE.filter((b) => b.startsWith('realloc_'))],
  ['large_cache_* (all)', GATE.filter((b) => b.startsWith('large_cache_'))],
];
assert(GATE.length === 33, `GATE list has ${GATE.length} benches, expected 33`);
assert(new Set(GATE).size === GATE.length, 'duplicate bench in GATE list');
for (const [name, list] of FAMILIES) assert(list.length > 0, `family ${name} is empty`);
const FAM_COUNTS = FAMILIES.map(([n, l]) => `${n}=${l.length}`).join(', ');

// Functions the candidate analysis needs, matched by unique suffix in profiles and disassembly.
const FOCUS = [
  'dealloc_fast::lane_second_chance',
  'dealloc_fast::lane_bank_chance',
  'HeapCore>::free_magazine_full_fast',
  'HeapCore>::free_magazine_park',
  'HeapCore>::free_magazine_full',
  'AllocCore>::flush_class_internal',
  'AllocCore>::try_carve_batch',
  'ClassLeaves>::promote',
  'find_segment_with_free_impl',
  'try_drain_freelist_batch',
];
// Source attribution is asserted against repository files.
const SRC = {
  [FOCUS[0]]: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs', l: 117, t: 'fn lane_second_chance' },
  [FOCUS[1]]: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs', l: 135, t: 'fn lane_bank_chance' },
  [FOCUS[2]]: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs', l: 700, t: 'fn free_magazine_full_fast' },
  [FOCUS[3]]: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs', l: 630, t: 'fn free_magazine_park' },
  [FOCUS[4]]: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs', l: 709, t: 'fn free_magazine_full' },
  [FOCUS[5]]: { f: 'crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs', l: 654, t: 'fn flush_class_internal' },
  [FOCUS[6]]: { f: 'crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs', l: 833, t: 'fn try_carve_batch' },
  [FOCUS[7]]: { f: 'crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs', l: 226, t: 'fn promote' },
  [FOCUS[8]]: { f: 'crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs', l: 224, t: 'fn find_segment_with_free_impl' },
  [FOCUS[9]]: { f: 'crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs', l: 509, t: 'fn try_drain_freelist_batch' },
  LANE_PS: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs', l: 16, t: 'static LANE_PS' },
  LANE_PS_USE: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs', l: 54, t: 'LANE_PS[kind]' },
  FREE_PARK_CAP_USE: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs', l: 90, t: 'FREE_PARK_CAP[c]' },
  FREE_PARK_CAP: { f: 'crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs', l: 185, t: 'pub(crate) const FREE_PARK_CAP' },
  // PR361-merged bank path (source-level; asserted line-by-line at generation time)
  BANK_CALL_SITE: { f: 'crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs', l: 124, t: 'return lane_bank_chance(ptr, layout, heap);' },
  TIER1_BANK: { f: 'crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs', l: 134, t: 'pub fn tier1_bank_probe_arm' },
  BANK_PROBE: { f: 'crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs', l: 59, t: 'pub fn bank_probe_arm' },
  BANK_FIND: { f: 'crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs', l: 87, t: 'pub(super) fn bank_find' },
  // candidate 8: recycled_bases zero-init inside flush_class_internal
  RECYCLED_BASES: { f: 'crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs', l: 693, t: 'let mut recycled_bases: [*mut u8; RECYCLED_CAP] = [core::ptr::null_mut(); RECYCLED_CAP];' },
};
// The cited lines are lines of the audited tree (main b69145f4), so they are read from that commit, not from the working tree, which moves.
const ANCHOR_COMMIT = 'b69145f4e827cc03102051054b0a5971e918b2f9';
const anchorSource = (file) => {
  try {
    return execFileSync('git', ['show', `${ANCHOR_COMMIT}:${file}`], {
      encoding: 'utf8', maxBuffer: 1 << 26, stdio: ['ignore', 'pipe', 'ignore'], cwd: new URL('../../', import.meta.url),
    });
  } catch {
    return assert(false, `anchor commit ${ANCHOR_COMMIT} is not available for ${file} (shallow clone?): fetch the full history`);
  }
};
const srcOf = (suffix) => {
  const s = SRC[suffix];
  assert(s, `no source location registered for ${suffix}`);
  const lines = anchorSource(s.f).split('\n');
  const line = lines[s.l - 1] ?? '';
  assert(line.includes(s.t), `${s.f}:${s.l} does not contain "${s.t}" (found: ${line.trim().slice(0, 80)})`);
  return `${s.f.split('/').pop()}:${s.l}`;
};

const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const fmt = (n) => n.toLocaleString('en-US');
const f2 = (x) => x.toFixed(2);
const pct = (n, d, unit = 'Ir') => { assert(d !== 0, 'zero denominator for pct'); return `${(100 * n / d).toFixed(3)}% (${fmt(n)}/${fmt(d)} ${unit})`; };
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const spct = (n, d, unit = 'Ir') => `${signed(n)} (${pct(n, d, unit)})`;

// Load and normalize the report early: the excerpt-only address inventory below reads mdNow.
const crlf = (t) => t.replaceAll('\r\n', '\n');
assert(existsSync(REPORT), 'docs/research/254_inline_codegen_audit.md is missing');
const mdNow = crlf(readFileSync(REPORT, 'utf8'));

// ---- measured binary identity and disassembly source ----
const packagedObjdump = new URL('P258_g1_objdump.gz', perf);
let OBJ_TEXT;
const hasPackagedObjdump = existsSync(packagedObjdump);
assert(objdumpPath !== null || !hasPackagedObjdump,
  'A packaged P258_g1_objdump.gz is not allowed by the >2 MiB storage policy; supply a verified --objdump path instead.');
if (objdumpPath !== null) {
  const raw = readFileSync(objdumpPath);
  const got = createHash('sha256').update(raw).digest('hex');
  assert(got === EXPECTED_OBJDUMP_SHA256,
    `--objdump SHA-256 ${got} does not match manifest ${EXPECTED_OBJDUMP_SHA256}`);
  OBJ_TEXT = raw.toString('utf8');
  FULL_DUMP = true;
} else {
  // The excerpt supports cited windows only; never treat it as a complete dump.
  const excerptBytes = readFileSync(new URL('P258_g1_objdump_excerpt.txt', perf));
  const excerptSha = createHash('sha256').update(excerptBytes).digest('hex');
  assert(excerptSha === EXPECTED_EXCERPT_SHA256,
    `packaged excerpt SHA-256 ${excerptSha} does not match manifest ${EXPECTED_EXCERPT_SHA256}`);
  const excerpt = excerptBytes.toString('utf8');
  assert(excerpt.includes('4c2a4:') && excerpt.includes('b05a0:'),
    'packaged excerpt is missing one or more cited whole-symbol windows');
  // Keep only known non-instruction/displacement numbers out of the cited-address set.
  // The report has many hex literals in prose that are numeric data rather than addresses.
  const reportCitationCandidates = [...mdNow.matchAll(/\b0x([0-9a-f]{1,16})\b/gi)]
    .map((m) => parseInt(m[1], 16));
  assert(CITED_INSTRUCTION_ADDRS.every((address) => reportCitationCandidates.includes(address)),
    'the explicit instruction address inventory contains an address not cited in the report');
  const nonAddressHexValues = new Set([
    0x0, 0x1, 0x2, 0x3, 0x4, 0x7, 0x8, 0xf, 0x10, 0x18, 0x1c, 0x1d, 0x30, 0x40,
    0x4e, 0x50, 0x60, 0x70, 0x80, 0x90, 0xa0, 0xce, 0xdc, 0xea, 0xf8, 0x230, 0x238,
    0x2f2, 0x3f2c0, 0x363e4, 0x3a2ef, 0x421f, 0x4e, 0x5e8, 0x630, 0x650, 0x660,
    0x678, 0x938, 0x1fff, 0x254255, 0x4, 0x53916, 0x70578, 0x705d7, 0x7081e,
    0xffffffffffc00000, 0x10000000000000000,
  ]);
  const normalizedCandidates = new Set(reportCitationCandidates.filter((address) => !nonAddressHexValues.has(address)));
  const expectedSet = [...normalizedCandidates].sort((a, b) => a - b);
  assert(expectedSet.length === CITED_INSTRUCTION_ADDRS.length &&
    expectedSet.every((address, index) => address === CITED_INSTRUCTION_ADDRS[index]),
    'explicit excerpt address inventory is incomplete or has unexpected entries');
  for (const address of CITED_INSTRUCTION_ADDRS) {
    const hex = address.toString(16);
    assert(new RegExp(`^\\s+${hex}:\\t`, 'm').test(excerpt),
      `packaged excerpt is missing cited instruction 0x${hex}`);
  }
  const truncationCount = [...excerpt.matchAll(/^# TRUNCATED/gm)].length;
  assert(truncationCount >= 3 && excerpt.includes('objdump -d target/g1-audit/g1'),
    'packaged excerpt is missing explicit truncation markers or its reproduction command');
  const parsedAddresses = new Set([...excerpt.matchAll(/^\s+([0-9a-f]+):\t/gm)].map((m) => parseInt(m[1], 16)));
  for (const address of CITED_INSTRUCTION_ADDRS) assert(parsedAddresses.has(address),
    `packaged excerpt is missing cited instruction 0x${address.toString(16)}`);
  for (const name of OMITTED_BLOCKS) console.error(`${name} NOT-REGENERATED-WITHOUT-THE-FULL-DUMP`);
  OBJ_TEXT = excerpt;
  console.error('Excerpt-only path: full dump-dependent blocks will be checked against P258_omitted_blocks_snapshot.json; derivable blocks are regenerated from the excerpt and packaged raw files.');
}
const SHA = read('P258_g1_sha256.txt.gz').trim().split(/\s+/)[0];
assert(/^[0-9a-f]{64}$/.test(SHA), 'g1.sha256 does not carry a sha256');

// ---- disassembly of the g1 binary: address -> { fn, text } ----
const OBJ_LINES = OBJ_TEXT.split(/\r?\n/);
const asm = new Map();
const fnStat = new Map();
{
  let cur = null;
  for (const l of OBJ_LINES) {
    const h = /^([0-9a-f]+) <(.*)>:$/.exec(l);
    if (h) { cur = h[2]; if (!fnStat.has(cur)) fnStat.set(cur, { ins: 0, insNoPad: 0, call: 0, ret: 0, frame: 0, jmp: 0, got: 0, rodataTab: 0, lines: 0 }); continue; }
    const m = /^\s+([0-9a-f]+):\t(.*)$/.exec(l);
    if (m && cur) {
      const s = fnStat.get(cur); const t = m[2].trim(); s.lines++; s.ins++;
      if (/^int3/.test(t)) continue;
      s.insNoPad++;
      const isFrame = (/^(push|pop)\s/.test(t) || /^(sub|add)\s+\$0x[0-9a-f]+,%rsp$/.test(t));
      if (isFrame) s.frame++;
      if (/^call/.test(t)) s.call++;
      if (/^ret/.test(t)) s.ret++;
      if (/^jmp/.test(t)) s.jmp++;
      if (/\*\s*0x[0-9a-f]+\(%rip\)/.test(t) && /<(_DYNAMIC|.*got)/.test(t)) s.got++;
      if (/<anon\.[0-9a-f]+.*llvm/.test(t) && /^(lea|movzbl|cmp)/.test(t)) s.rodataTab++;
      asm.set(parseInt(m[1], 16), { fn: cur, text: t });
    }
  }
}
assert(FULL_DUMP ? asm.size > 10000 : asm.size >= CITED_INSTRUCTION_ADDRS.length,
  `objdump parse yielded only ${asm.size} instructions${FULL_DUMP ? '' : ' from cited excerpt'}`);
if (!FULL_DUMP) {
  for (const address of CITED_INSTRUCTION_ADDRS) {
    assert(asm.has(address), `excerpt-only parse is missing cited instruction 0x${address.toString(16)}`);
  }
}
// Edge classification at the call site: the callgrind edge key carries the position address of the
// `calls=` record, which is the call-site instruction address in the objdump dump. `call*` edges pay
// 1 call + 1 ret; `jmp` (tail) and conditional `j*` branch edges into a callee pay only the branch
// (no ret). Anything else does not resolve and is excluded from ranking.
const kindOf = (site) => {
  const i = asm.get(site);
  if (!i) return { kind: 'unknown', text: null };
  if (/^call/.test(i.text)) return { kind: 'call', text: i.text };
  if (/^jmp/.test(i.text)) return { kind: 'jmp', text: i.text };
  if (/^j/.test(i.text)) return { kind: 'jcc', text: i.text };
  return { kind: 'unknown', text: i.text };
};
const BOUND_TEXT = { call: '1 call + 1 ret', jmp: '1 jmp', jcc: '1 jcc' };
const perCallBound = (kind, framePerCall) => { const b = BOUND_TEXT[kind]; assert(b, `no bound for kind ${kind}`); return (kind === 'call' ? 2 : 1) + framePerCall; };
const statOf = (suffix) => {
  const ks = [...fnStat.keys()].filter((k) => k.endsWith(suffix));
  assert(ks.length === 1, `${suffix}: matches ${ks.length} disassembly symbols`);
  return { name: ks[0], ...fnStat.get(ks[0]) };
};

// ---- callgrind parsers ----
function parseCgAddr(text) {
  const names = new Map();
  const nm = (s) => {
    const m = /^\((\d+)\)(?:\s+(.*))?$/.exec(s.trim());
    if (!m) return s.trim();
    if (m[2]) names.set(m[1], m[2]);
    return names.get(m[1]) ?? `#${m[1]}`;
  };
  const cost = new Map(); const edges = new Map();
  let fn = null; let callee = null; let pending = null; let prev = 0; let sum = 0; let costLines = 0;
  const pos = (tok) => { if (tok === '*') return prev; if (tok.startsWith('0x')) return (prev = parseInt(tok, 16)); if (tok.startsWith('+')) return (prev += Number(tok.slice(1))); if (tok.startsWith('-')) return (prev -= Number(tok.slice(1))); return (prev = Number(tok)); };
  for (const raw of text.split('\n')) {
    if (raw.startsWith('summary:')) { sum = Number(raw.split(/\s+/)[1]); continue; }
    if (raw.startsWith('fn=')) { fn = nm(raw.slice(3)); continue; }
    if (raw.startsWith('cfn=')) { callee = nm(raw.slice(4)); continue; }
    if (raw.startsWith('calls=')) { pending = Number(raw.slice(6).split(' ')[0]); continue; }
    if (!/^(0x[0-9a-f]+|[+\-]\d+|\*)\s/.test(raw)) continue;
    const t = raw.split(/\s+/);
    const a = pos(t[0]);
    const c = Number(t[2]);
    assert(Number.isFinite(c), `non-numeric Ir on: ${raw.slice(0, 60)}`);
    costLines++;
    if (pending !== null) { const k = `${fn}\t${a}\t${callee}`; edges.set(k, (edges.get(k) ?? 0) + pending); pending = null; continue; }
    if (!fn) continue;
    if (!cost.has(fn)) cost.set(fn, new Map());
    const m = cost.get(fn); m.set(a, (m.get(a) ?? 0) + c);
  }
  return { cost, edges, summary: sum, costLines };
}
function parseCgFn(text) {
  const excl = new Map(); const callsTo = new Map();
  let fn = null; let callee = null; let calls = 0; let afterCalls = false; let ev = null;
  let summaryTotal = null; let selfSum = 0; let costLines = 0;
  const isNum = (t) => /^[+\-]?\d+$/.test(t) || t === '*' || /^0x[0-9a-f]+$/i.test(t);
  for (const raw of text.split(/\r?\n/)) {
    if (raw.startsWith('events:')) { ev = raw.slice(7).trim().split(/\s+/).length; continue; }
    if (raw.startsWith('summary:')) { summaryTotal = Number(raw.split(/\s+/)[1]); continue; }
    if (raw.startsWith('fn=')) { fn = raw.slice(3).trim(); continue; }
    if (raw.startsWith('cfn=')) { callee = raw.slice(4).trim(); continue; }
    if (raw.startsWith('calls=')) { calls = Number(raw.slice(6).split(' ')[0]); afterCalls = true; continue; }
    const t = raw.trim().split(/\s+/);
    if (t.length < 2 || !isNum(t[0]) || !isNum(t[1])) continue;
    const ir = Number(t[1]);
    assert(Number.isFinite(ir), `non-numeric Ir on: ${raw.slice(0, 60)}`);
    costLines++;
    if (afterCalls) { afterCalls = false; callsTo.set(callee, (callsTo.get(callee) ?? 0) + calls); continue; }
    if (!fn) continue;
    excl.set(fn, (excl.get(fn) ?? 0) + ir); selfSum += ir;
  }
  assert(ev === 9, `gate profile declares ${ev} events, expected 9`);
  assert(costLines > 0, 'gate profile has zero cost lines');
  assert(summaryTotal !== null && selfSum === summaryTotal, `summed fn Ir ${selfSum} != summary ${summaryTotal}`);
  return { excl, callsTo, total: summaryTotal, costLines };
}
const matchSuffix = (map, suffix) => {
  const ks = [...map.keys()].filter((k) => k.endsWith(suffix));
  assert(ks.length <= 1, `${suffix}: matches ${ks.length} functions in a profile`);
  return ks.length ? [ks[0], map.get(ks[0])] : [null, null];
};

// ---- harness classification ----
const isHarness = (fn) => /^g1_wild_judge|^<g1_wild_judge/.test(fn);
const isRuntime = (fn) => /^(mi_|_mi_|dl_|_dl_|__libc|__cxa|_setjmp|__floattidf|__tls_|__rtld_|init_tls|handle_preload|strcmp|access|exit|exp@@|malloc$|calloc$)/.test(fn)
  || /^(std::|core::|alloc::|<std::|<core::|<alloc::|proc_memstat|gimli|<gimli|addr2line|object::|<object|rustc_demangle|panic_unwind|__rust|_Unwind)/.test(fn);

// ---- parse the six g1 scenarios, both arms ----
const SCS = ['grow64', 'grow1k', 'growmix', 'regrow', 'phase', 'wild'];
const runs = {};
for (const sc of SCS) for (const arm of ARMS) {
  const g = parseCgAddr(read(`P258_cg_${sc}_${arm}.out.gz`));
  const metaLine = read(`P258_ops_${sc}_${arm}.json.gz`).trim().split('\n').pop();
  const meta = JSON.parse(metaLine);
  assert(meta.scenario === sc, `${sc}/${arm}: ops metadata carries scenario ${meta.scenario}`);
  assert(meta.arm === arm, `${sc}/${arm}: ops metadata carries arm ${meta.arm}`);
  assert(Number.isFinite(meta.ops) && meta.ops > 0, `${sc}/${arm}: ops denominator invalid`);
  assert(Number.isFinite(meta.ns_per_op) && meta.ns_per_op > 0, `${sc}/${arm}: ns_per_op invalid`);
  assert(g.costLines > 0, `${sc}/${arm}: profile has zero cost lines`);
  const fnIr = new Map(); let costSum = 0;
  for (const [fn, m] of g.cost) { let s = 0; for (const v of m.values()) s += v; costSum += s; fnIr.set(fn, s); }
  assert(costSum === g.summary, `${sc}/${arm}: summed costs ${costSum} != callgrind summary ${g.summary}`);
  const b = { harness: 0, residual: 0, runtime: 0 };
  for (const [fn, s] of fnIr) {
    if (isHarness(fn)) b.harness += s;
    else if (isRuntime(fn)) b.runtime += s;
    else b.residual += s;
  }
  assert(b.harness + b.residual + b.runtime === g.summary, `${sc}/${arm}: accounting buckets do not sum to the total`);
  const callsIn = new Map();
  for (const [k, n] of g.edges) { const callee = k.split('\t')[2]; callsIn.set(callee, (callsIn.get(callee) ?? 0) + n); }
  runs[`${sc}/${arm}`] = { g, meta, fnIr, bucket: b, callsIn, totalIr: g.summary, ops: meta.ops, irPerOp: g.summary / meta.ops, nsPerOp: meta.ns_per_op };
}
for (const sc of SCS) assert(runs[`${sc}/sefer`].ops === runs[`${sc}/mi`].ops, `${sc}: sefer/mi ops denominators differ`);

// Ir/call is emitted ONLY when the callee has recorded dynamic calls at scenario scale; a function with
// effectively no dynamic calls (calls/op rounds to 0.00) gets `n/a` — never a large-denominator artifact.
const irCallCell = (ir, calls, ops) => {
  if (!calls || calls / ops < 0.005) return 'n/a';
  const v = ir / calls;
  assert(Number.isFinite(v) && v >= 1, `implausible Ir/call ${v}`);
  return f2(v);
};

const HARNESS_INVARIANT = ['<g1_wild_judge::enabled::Run>::alloc', '<g1_wild_judge::enabled::Run>::free',
  'g1_wild_judge::enabled::burst', 'g1_wild_judge::enabled::free_all', 'g1_wild_judge::enabled::wild_size'];
const HARNESS_DISPATCH = ['g1_wild_judge::enabled::a_alloc', 'g1_wild_judge::enabled::a_dealloc',
  'g1_wild_judge::main', 'g1_wild_judge::enabled::a_realloc', 'g1_wild_judge::enabled::anon_huge_bytes'];
const harnessFn = new Map();
for (const fn of [...HARNESS_INVARIANT, ...HARNESS_DISPATCH]) {
  const e = { sefer: 0, mi: 0 };
  for (const sc of SCS) for (const arm of ARMS) e[arm] += runs[`${sc}/${arm}`].fnIr.get(fn) ?? 0;
  assert(e.sefer > 0 && e.mi > 0, `harness function ${fn} absent from both arms`);
  harnessFn.set(fn, e);
}
for (const fn of HARNESS_INVARIANT) assert(harnessFn.get(fn).sefer === harnessFn.get(fn).mi, `${fn}: arm-invariant harness Ir differs between arms`);

const shortFn = (k) => k
  .replace(/^<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::/, 'AllocCore::')
  .replace(/^<sefer_registry::registry::heap_core::core::HeapCore>::/, 'HeapCore::')
  .replace(/^sefer_registry::registry::heap_core::free::dealloc_fast::/, 'dealloc_fast::')
  .replace(/^<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::/, 'ClassLeaves::')
  .replace(/^<(?:\w+::)*(\w+)>::/, '$1::')
  .replace(/^(?:\w+::)+(\w+)$/, '$1');
// source attribution of a top row: unique full symbol in the supplied cited-symbol disassembly excerpt + asserted file:line
const attrib = (r, fn) => {
  const ks = [...fnStat.keys()].filter((k) => k === fn);
  if (ks.length === 1) {
    for (const suf of Object.keys(SRC)) { if (fn.endsWith(suf) && suf.length > 3) return `${suf.split('/').pop()} @ ${srcOf(suf)}`; }
    return 'disassembly symbol (source file not pinned)';
  }
  return 'not in g1 disassembly (source attribution from profile name only)';
};

// ---- block: six-scenario top allocator-function table (sefer arm vs mimalloc gap) ----
const scenarioBlock = SCS.map((sc) => {
  const r = runs[`${sc}/sefer`]; const m = runs[`${sc}/mi`];
  const allocFns = [...r.fnIr.entries()].filter(([fn]) => !isHarness(fn) && !isRuntime(fn))
    .sort((a, b) => b[1] - a[1]).slice(0, TOP);
  const gap = r.bucket.residual; const gapMi = m.bucket.residual;
  const rows = allocFns.map(([fn, ir]) => {
    const calls = r.callsIn.get(fn) ?? 0;
    let frame = 0;
    for (const [a, c] of r.g.cost.get(fn)) { const i = asm.get(a); if (i && (/^(push|pop)\s/.test(i.text) || /^(sub|add)\s+\$0x[0-9a-f]+,%rsp$/.test(i.text))) frame += c; }
    return `| ${sc} | \`${shortFn(fn)}\` (${attrib(r, fn)}) | ${f2(ir / r.ops)} | ${f2(calls / r.ops)} | ${irCallCell(ir, calls, r.ops)} | ${f2(frame / r.ops)} | ${pct(ir, r.totalIr)} |`;
  });
  return `### ${sc} (sefer arm; ops denominator ${fmt(r.ops)}, total Ir ${fmt(r.totalIr)}, harness ${fmt(r.bucket.harness)}, non-harness non-runtime symbol-name residual ${fmt(gap)} = ${pct(gap, r.totalIr)}, runtime ${fmt(r.bucket.runtime)})\n`
    + `mimalloc arm same-scenario residual: ${fmt(gapMi)} = ${pct(gapMi, m.totalIr)}; total Ir/op comparison (DIRECT, both arms, whole-process Ir/op per arm): sefer ${f2(r.irPerOp)} vs mi ${f2(m.irPerOp)} (sefer/mi = ${f2(r.irPerOp / m.irPerOp)}x total Ir/op; Callgrind-run stdout ns_per_op ${f2(r.nsPerOp)} vs ${f2(m.nsPerOp)} = ${f2(r.nsPerOp / m.nsPerOp)}x, instrumented-run timing, explicitly NOT wall-time and not evidence about native time).\n\n`
    + '| scenario | function (exclusive Ir; buckets never overlap; source) | Ir/op | calls/op | Ir/call | frame Ir/op | share of total |\n'
    + '|---|---|---:|---:|---:|---:|---|\n' + rows.join('\n');
}).join('\n\n');

// ---- block: call-edge ranking (sefer arm). Work-in-function and removable call-edge Ir are separate views. ----
const edgeRankBlock = SCS.map((sc) => {
  const r = runs[`${sc}/sefer`];
  const work = [...r.fnIr.entries()].filter(([fn]) => !isHarness(fn) && !isRuntime(fn))
    .sort((a, b) => b[1] - a[1]).slice(0, TOP)
    .map(([fn, ir]) => `| ${sc} | \`${shortFn(fn)}\` | ${fmt(ir)} | ${pct(ir, r.totalIr)} | ${f2(ir / r.ops)} |`);
  const cand = [];
  let unresolved = 0;
  for (const [k, n] of r.g.edges) {
    const [caller, site, callee] = k.split('\t').map((x, i) => (i === 1 ? Number(x) : x));
    if (isRuntime(caller) || isRuntime(callee)) continue;
    const calleeIr = r.fnIr.get(callee) ?? 0;
    const calleeCalls = r.callsIn.get(callee) ?? 0;
    if (!calleeCalls || calleeCalls / r.ops < 0.005) continue;
    const { kind, text } = kindOf(site);
    if (kind === 'unknown') { unresolved++; continue; }
    let frame = 0;
    for (const [a, c] of r.g.cost.get(callee) ?? []) { const i = asm.get(a); if (i && (/^(push|pop)\s/.test(i.text) || /^(sub|add)\s+\$0x[0-9a-f]+,%rsp$/.test(i.text))) frame += c; }
    const perCall = perCallBound(kind, frame / calleeCalls);
    cand.push({ caller: shortFn(caller), callee: shortFn(callee), site, kind, text, calls: n, perCall, saved: n * perCall });
  }
  cand.sort((a, b) => b.saved - a.saved);
  const edges = cand.slice(0, 6).map((c) => `| ${sc} | \`${c.caller}\` -> \`${c.callee}\` | \`0x${c.site.toString(16)}\` | ${c.kind} | \`${c.text}\` | ${fmt(c.calls)} | ${f2(c.perCall)} | ${fmt(c.saved)} | ${pct(c.saved, r.totalIr)} | ${f2(c.saved / r.ops)} |`);
  return `### ${sc}\n\nWork-in-function (exclusive Ir; never merged with the edge view):\n\n| scenario | function | exclIr | share of total | Ir/op |\n|---|---|---:|---|---:|\n${work.join('\n')}`
    + `\n\nCall edges (separate view; WHOLE-CALL-EDGE inlining ESTIMATE, not the wrapper-merge figure: removable Ir = calls x (bound + callee frameIr/callee calls); bound = 1 call + 1 ret for true calls, 1 jmp/jcc for unconditional/conditional tail branches; the branch+frame total is a CONDITIONAL UPPER BOUND that holds only if inlining removes the callee frame — the compiler may preserve the frame, so it is an ESTIMATE, never a measured or guaranteed saving; e.g. the full_fast -> park jmp edge shows ~11 Ir/dyncall here = 1 jmp + park frame, which is the estimate for inlining the WHOLE call edge and is NOT the wrapper-merge saving — the wrapper merge removes only the exact 1 jmp/call, see candidates/cand-detail; site address + mnemonic from the g1 objdump make the classification auditable; ${unresolved} edge(s) with unresolvable site opcodes excluded):\n\n`
    + '| scenario | call edge | site | kind | instruction | calls | removable Ir/dynamic call (whole-edge ESTIMATE) | removable Ir total | share of total | removable Ir/op |\n'
    + '|---|---|---|---|---|---:|---:|---:|---|---:|\n' + edges.join('\n');
}).join('\n\n');

// ---- perf-gate profiles ----
const GATE_ROWS = ['lto', 'nolto'];
const gate = {};
for (const row of GATE_ROWS) for (const side of ['base', 'head']) {
  for (const bench of GATE) {
    const p = parseCgFn(read(`P258_gate_${row}_${side}_${bench}.out.gz`));
    assert(p.total > 0, `gate ${row}/${side}/${bench}: zero total Ir`);
    gate[`${row}/${side}/${bench}`] = p;
  }
}
assert(Object.keys(gate).length === 132, `parsed ${Object.keys(gate).length} gate profiles, expected 132`);
const gateBlock = GATE_ROWS.map((row) => (row === 'lto' ? 'thin-LTO row' : 'no-LTO row') + `\n\n`
  + `| bench | base Ir | head Ir | delta | lane_second_chance base Ir / calls | lane_bank_chance base Ir / calls | free_magazine_park base Ir / calls | flush_class_internal base Ir / calls | try_carve_batch base Ir / calls | find_segment_with_free_impl base Ir / calls | promote base Ir / calls |\n`
  + `|---|---:|---:|---|---|---|---|---|---|---|---|\n`
  + GATE.map((bench) => {
    const b = gate[`${row}/base/${bench}`]; const h = gate[`${row}/head/${bench}`];
    const cell = (suffix) => {
      const [k, ir] = matchSuffix(b.excl, suffix);
      return k ? `${fmt(ir)} / ${fmt(b.callsTo.get(k) ?? 0)}` : 'absent';
    };
    return `| ${bench} | ${fmt(b.total)} | ${fmt(h.total)} | ${spct(h.total - b.total, b.total)} | ${cell(FOCUS[0])} | ${cell(FOCUS[1])} | ${cell(FOCUS[3])} | ${cell(FOCUS[5])} | ${cell(FOCUS[6])} | ${cell(FOCUS[8])} | ${cell(FOCUS[7])} |`;
  }).join('\n')).join('\n\n');

// Bench Ir/op denominators derived from benches/perf_gate_iai.rs (read-only source inspection,
// asserted constants where the bench body states them). `n` = numeric workload-iteration denominator
// (null = true per-op denominator unavailable, so the modelled saved Ir stays per-bench profile Ir,
// never Ir/op). `unit` names the normalization explicitly (`per loop iteration/pair` etc., never a
// magic "operation"). Where the whole profile body includes setup/bootstrap/prefix, the unit says so:
// the normalized estimate then still contains setup Ir and is NOT setup-free.
const OPS_DEN = {
  small_churn_16b: { text: '64 alloc+free pairs (CHURN_OPS = 64)', n: 64, unit: 'per loop iteration = per alloc+free pair (CHURN_OPS = 64, asserted in benches/perf_gate_iai.rs)' },
  cold_alloc_free_256x16b: { text: '256 alloc+free pairs (COLD_BATCH = 256)', n: 256, unit: 'per alloc+free pair (COLD_BATCH = 256)' },
  cold_alloc_free_256x16b_2n: { text: '512 alloc+free pairs (COLD_BATCH_2N = 512)', n: 512, unit: 'per alloc+free pair (COLD_BATCH_2N = 512)' },
  cold_alloc_free_256x16b_4n: { text: '1024 alloc+free pairs (COLD_BATCH_4N = 1024)', n: 1024, unit: 'per alloc+free pair (COLD_BATCH_4N = 1024)' },
  cold_alloc_free_256x64b: { text: '256 alloc+free pairs (COLD_BATCH = 256)', n: 256, unit: 'per alloc+free pair (COLD_BATCH = 256)' },
  dealloc_own_thread_body_only_16b: { text: '64 frees (CHURN_OPS = 64) after a shared alloc-64 prefix', n: 64, unit: 'per free (whole-profile Ir INCLUDES the shared alloc-64 prefix setup — estimate is not setup-free)' },
  dealloc_contains_base_probe_only_16b: { text: '64 probe iterations (CHURN_OPS = 64)', n: 64, unit: 'per probe iteration (CHURN_OPS = 64)' },
  'dealloc_free_only_16b_n1': { text: '1 free (whole-profile Ir includes the shared alloc-64 prefix)', n: 1, unit: 'per free (whole-profile Ir INCLUDES the shared alloc-64 prefix setup)' },
  'dealloc_free_only_16b_n8': { text: '8 frees (whole-profile Ir includes the shared alloc-64 prefix)', n: 8, unit: 'per free (whole-profile Ir INCLUDES the shared alloc-64 prefix setup)' },
  'dealloc_free_only_16b_n9': { text: '9 frees (whole-profile Ir includes the shared alloc-64 prefix)', n: 9, unit: 'per free (whole-profile Ir INCLUDES the shared alloc-64 prefix setup)' },
  'dealloc_free_only_16b_n16': { text: '16 frees (whole-profile Ir includes the shared alloc-64 prefix)', n: 16, unit: 'per free (whole-profile Ir INCLUDES the shared alloc-64 prefix setup)' },
  'dealloc_free_only_16b_n17': { text: '17 frees, 1 overflow (whole-profile Ir includes the shared alloc-64 prefix)', n: 17, unit: 'per free (whole-profile Ir INCLUDES the shared alloc-64 prefix setup)' },
  'dealloc_free_only_16b_n32': { text: '32 frees, 2 overflows (whole-profile Ir includes the shared alloc-64 prefix)', n: 32, unit: 'per free (whole-profile Ir INCLUDES the shared alloc-64 prefix setup)' },
  aligned_churn_640b_a128: { text: '64 alloc+free pairs (CHURN_OPS = 64)', n: 64, unit: 'per loop iteration = per alloc+free pair (CHURN_OPS = 64)' },
  realloc_grow: { text: '16 realloc steps (doublings = 16)', n: 16, unit: 'per realloc step (whole-profile Ir INCLUDES bootstrap — estimate is not setup-free)' },
  realloc_large_equal_8mib: { text: '1 realloc (single-op bench)', n: 1, unit: 'per realloc (whole-profile Ir INCLUDES bootstrap — normalization is NOT setup-free)' },
  realloc_large_equal_8mib_prefix: { text: 'prefix/common-mode profile, workload iterations not separable', n: null, unit: 'unavailable (prefix bench: no separable workload denominator)' },
  realloc_large_grow_6_to_8mib: { text: '1 realloc (single-op bench)', n: 1, unit: 'per realloc (whole-profile Ir INCLUDES bootstrap — normalization is NOT setup-free)' },
  realloc_large_grow_6_to_8mib_prefix: { text: 'prefix/common-mode profile, workload iterations not separable', n: null, unit: 'unavailable (prefix bench: no separable workload denominator)' },
  realloc_large_shrink_8_to_3mib: { text: '1 realloc (single-op bench)', n: 1, unit: 'per realloc (whole-profile Ir INCLUDES bootstrap — normalization is NOT setup-free)' },
  realloc_large_shrink_8_to_3mib_prefix: { text: 'prefix/common-mode profile, workload iterations not separable', n: null, unit: 'unavailable (prefix bench: no separable workload denominator)' },
  realloc_large_shrink_8_to_4p5mib: { text: '1 realloc (single-op bench)', n: 1, unit: 'per realloc (whole-profile Ir INCLUDES bootstrap — normalization is NOT setup-free)' },
  realloc_large_shrink_8_to_4p5mib_prefix: { text: 'prefix/common-mode profile, workload iterations not separable', n: null, unit: 'unavailable (prefix bench: no separable workload denominator)' },
  realloc_large_shrink_8_to_6mib: { text: '1 realloc (single-op bench)', n: 1, unit: 'per realloc (whole-profile Ir INCLUDES bootstrap — normalization is NOT setup-free)' },
  realloc_large_shrink_8_to_6mib_prefix: { text: 'prefix/common-mode profile, workload iterations not separable', n: null, unit: 'unavailable (prefix bench: no separable workload denominator)' },
  large_cache_eviction_hit_only_41x4mib: { text: 'large-cache pattern, exact iteration count unknown', n: null, unit: 'unavailable (large-cache pattern with unknown exact cycles)' },
  large_cache_eviction_prefill_only_41x4mib: { text: 'large-cache pattern, exact iteration count unknown', n: null, unit: 'unavailable (large-cache pattern with unknown exact cycles)' },
  large_cache_free_slot_search_cycle_only: { text: '8 admission cycles (FREE_SLOT_SEARCH_CYCLES = 8)', n: 8, unit: 'per admission cycle (FREE_SLOT_SEARCH_CYCLES = 8)' },
  large_cache_free_slot_search_prefill_only: { text: 'prefill/common-mode profile, workload iterations not separable', n: null, unit: 'unavailable (prefill bench: no separable workload denominator)' },
  large_cache_hit_only_4mib: { text: '9 allocs (8 prefill cycles + 1 terminal hit; LARGE_HIT_CYCLES = 8)', n: 9, unit: 'per alloc of the 9-alloc body (LARGE_HIT_CYCLES = 8 + 1 hit)' },
  large_cache_payload_hit_only_4mib: { text: 'large-cache payload pattern, exact iteration count unknown', n: null, unit: 'unavailable (large-cache pattern with unknown exact cycles)' },
  large_cache_payload_prefill_only_4mib: { text: 'prefill/common-mode profile, workload iterations not separable', n: null, unit: 'unavailable (prefill bench: no separable workload denominator)' },
  large_cache_prefill_only_4mib: { text: '8 alloc+free cycles (LARGE_HIT_CYCLES = 8)', n: 8, unit: 'per alloc+free cycle (LARGE_HIT_CYCLES = 8)' },
};
assert(Object.keys(OPS_DEN).length === GATE.length, 'OPS_DEN must cover exactly the 33 gate benches');
for (const b of GATE) assert(b in OPS_DEN, `OPS_DEN missing ${b}`);

// ---- candidate arithmetic ----
const edgeIr = (callerSuf, calleeSuf, sc = 'grow64', expectKind = null) => {
  const r = runs[`${sc}/sefer`];
  const found = [];
  for (const [k, n] of r.g.edges) { const [caller, site, callee] = k.split('\t').map((x, i) => (i === 1 ? Number(x) : x)); if (caller.endsWith(callerSuf) && callee.endsWith(calleeSuf)) found.push([caller, site, callee, n]); }
  assert(found.length === 1, `${callerSuf} -> ${calleeSuf} in ${sc}: ${found.length} edges`);
  const [, site, callee, calls] = found[0];
  const { kind, text } = kindOf(site);
  assert(kind !== 'unknown', `${callerSuf} -> ${calleeSuf} in ${sc}: site 0x${site.toString(16)} does not resolve in the g1 objdump (opcode: ${text})`);
  if (expectKind) assert(kind === expectKind, `${callerSuf} -> ${calleeSuf} in ${sc}: expected edge kind ${expectKind}, classified ${kind} (\`${text}\` at 0x${site.toString(16)})`);
  const calleeCalls = r.callsIn.get(callee) ?? 0;
  let frame = 0;
  for (const [a, c] of r.g.cost.get(callee) ?? []) { const i = asm.get(a); if (i && (/^(push|pop)\s/.test(i.text) || /^(sub|add)\s+\$0x[0-9a-f]+,%rsp$/.test(i.text))) frame += c; }
  const perCall = perCallBound(kind, calleeCalls ? frame / calleeCalls : 0);
  return { caller: shortFn(found[0][0]), callee: shortFn(callee), site, kind, text, calls, calleeIr: r.fnIr.get(callee) ?? 0, calleeCalls, framePerCall: calleeCalls ? frame / calleeCalls : 0, frame, perCall, saved: calls * perCall };
};
// Multi-site edge variant: some caller->callee pairs emit several callgrind edge records (distinct
// call sites). Returns the summed numerator with every constituent site + calls asserted.
const edgeIrSum = (callerSuf, calleeSuf, sc) => {
  const r = runs[`${sc}/sefer`];
  const found = [];
  for (const [k, n] of r.g.edges) { const [caller, site, callee] = k.split('\t').map((x, i) => (i === 1 ? Number(x) : x)); if (caller.endsWith(callerSuf) && callee.endsWith(calleeSuf)) found.push([caller, site, callee, n]); }
  assert(found.length >= 1, `${callerSuf} -> ${calleeSuf} in ${sc}: no edge record`);
  const calleeCalls = r.callsIn.get(found[0][2]) ?? 0;
  let frame = 0;
  for (const [a, c] of r.g.cost.get(found[0][2]) ?? []) { const i = asm.get(a); if (i && (/^(push|pop)\s/.test(i.text) || /^(sub|add)\s+\$0x[0-9a-f]+,%rsp$/.test(i.text))) frame += c; }
  const total = found.reduce((a, f) => a + f[3], 0);
  const sites = found.map((f) => `0x${f[1].toString(16)} (${fmt(f[3])} calls)`).join(' + ');
  return { caller: shortFn(found[0][0]), callee: shortFn(found[0][2]), sites, calls: total, framePerCall: calleeCalls ? frame / calleeCalls : 0, parts: found.length };
};
const c1g64 = edgeIr(FOCUS[0].split('::').pop(), FOCUS[1].split('::').pop(), 'grow64', 'jcc');
const c2 = edgeIr('free_magazine_full_fast', 'free_magazine_park', 'grow64', 'jmp');
const c3 = edgeIr('free_magazine_park', 'free_magazine_full', 'grow64', 'jmp');
const c4 = edgeIr('try_carve_batch', 'promote');
const c5 = edgeIr('free_magazine_full', 'flush_class_internal', 'grow64', 'call');
assert(c5.calls === 260078, `grow64 full->flush calls ${c5.calls}, expected 260078 (edge numerator only)`);
const c5BoundTotal = c5.calls * c5.perCall; // 260,078 x 16 Ir/call upper bound = 4,161,248 Ir
assert(c5BoundTotal === 4161248, `grow64 flush edge bound ${c5BoundTotal}, expected 4161248`);
assert(Math.round(c5BoundTotal / runs['grow64/sefer'].ops * 100) === 99, 'grow64 flush edge bound ~0.99 Ir/op');
// E1 arithmetic identities, explicitly edge denominator/numerator vs whole-function entries:
assert(c5.framePerCall === 14, `grow64 flush frame Ir/call ${c5.framePerCall}, expected exactly 14`);
assert(c5.calls * 14 === 3641092, `edge frame term ${c5.calls} x 14 must be 3,641,092`);
assert(c5.calleeCalls === 261111, `grow64 flush whole-function calls ${c5.calleeCalls}, expected 261,111 (all entries, not the edge numerator)`);
assert(c5.calleeCalls * 14 === 3655554, `all-entries frame term 261,111 x 14 must be 3,655,554`);
assert(c5.frame === 3655554, `grow64 flush frame Ir total ${c5.frame}, expected 3,655,554 (ALL entries)`);
const r64 = runs['grow64/sefer']; const rmix = runs['growmix/sefer'];
const gTot = r64.totalIr; const gOps = r64.ops;
// Wild exact per-edge numerators (each edge's own calls; never blended into one total):
const wildFFP = edgeIr('free_magazine_full_fast', 'free_magazine_park', 'wild', 'jmp');
const wildPF = edgeIr('free_magazine_park', 'free_magazine_full', 'wild', 'jmp');
const wildFFlush = edgeIrSum('free_magazine_full', FOCUS[5], 'wild'); // two call sites (501 + 4)
assert(wildFFP.calls === 21915, `wild full_fast->park calls ${wildFFP.calls}, expected 21915`);
assert(wildPF.calls === 611, `wild park->full calls ${wildPF.calls}, expected 611`);
assert(wildFFlush.calls === 505, `wild full->flush calls ${wildFFlush.calls}, expected 505 (sum of ${wildFFlush.parts} sites)`);
// Wild gate arm (mimalloc arm is the machine reference; edges below are the sefer arm only).

// Wrapper-merge exact per-scenario Ir (= calls; 1 jmp removed per call, frame NOT claimed):
const wildWrapperMergeIr = wildFFP.calls; // exact: 21,915 Ir

// Whole-call-edge vs wrapper-merge model split (candidate 5): the edge table's removable
// Ir/dyncall for full_fast->park is the whole-call-edge inlining ESTIMATE 1 jmp + park frame
// (~11 Ir/call); the wrapper-merge candidate claims only the exact 1 jmp/call. These are
// different models and must never be conflated.
assert(Math.round(wildFFP.perCall) === 11 || wildFFP.perCall > 1, 'wild full_fast->park edge bound must exceed the 1-jmp wrapper-merge bound');

// Wild full->flush edge-specific bound: its OWN numerator (505 calls), not other edges or the
// total frame count. Upper bound = calls x (1 call + 1 ret + flush frameIr/flush calls).
const wildFlushCalls = runs['wild/sefer'].callsIn.get(FOCUS[5]) ?? 0;
const wildFlushEdgeBound = wildFFlush.calls * (2 + wildFFlush.framePerCall);

// ---- owner-supplied cross-checks: observed where derivable from P258 raws, claimed otherwise ----
const focusIn = (r, suffix) => {
  const ks = [...r.fnIr.keys()].filter((k) => k.endsWith(suffix));
  assert(ks.length <= 1, `${suffix}: ${ks.length} matches in scenario profile`);
  if (!ks.length) return null;
  const fn = ks[0]; const ir = r.fnIr.get(fn); const calls = r.callsIn.get(fn) ?? 0;
  return { fn, ir, calls, irPerOp: ir / r.ops, irPerCall: calls / r.ops >= 0.005 ? ir / calls : null, callsPerOp: calls / r.ops };
};
const fs64 = focusIn(r64, FOCUS[8]);
const flMix = focusIn(rmix, FOCUS[5]);
const lane2 = statOf(FOCUS[0]); const laneBank = statOf(FOCUS[1]); const miFree = statOf('mi_free');
const ffs = statOf(FOCUS[2]); const park = statOf(FOCUS[3]); const full = statOf(FOCUS[4]);
const flush = statOf(FOCUS[5]); const carve = statOf(FOCUS[6]); const promo = statOf(FOCUS[7]);
// E6: lane_bank_chance 50.50 Ir/call is the WHOLE-FUNCTION EXCLUSIVE average (not a bank_find hit):
const bankMixIr = rmix.fnIr.get(laneBank.name);
const bankMixCalls = rmix.callsIn.get(laneBank.name) ?? 0;
assert(bankMixCalls === 219655, `growmix lane_bank_chance calls ${bankMixCalls}, expected 219,655 (whole-function incoming calls)`);
assert(bankMixIr === 11093573, `growmix lane_bank_chance exclusive Ir ${bankMixIr}, expected 11,093,573`);
assert(Math.round(bankMixIr / bankMixCalls * 100) === 5050, `growmix lane_bank_chance Ir/call ${f2(bankMixIr / bankMixCalls)}, expected 50.50`);
// per-scenario lane_bank_chance whole-function calls + Ir (E8 candidate 4 denominators):
const bankSc = {};
for (const sc of SCS) { const r = runs[`${sc}/sefer`]; const ir = r.fnIr.get(laneBank.name); const calls = r.callsIn.get(laneBank.name) ?? 0; bankSc[sc] = { ir, calls, perCall: calls ? ir / calls : null }; }

// ---- cand-detail exact bounds: G1 edge formula = edge instruction(s) + callee frame Ir/call ----
// Aggregate over all six sefer scenarios (exact integers): frame Ir counted from the same objdump join
// the edge-rank block uses, calls from the recorded callgrind edges.
const isFrameIns = (t) => /^(push|pop)\s/.test(t) || /^(sub|add)\s+\$0x[0-9a-f]+,%rsp$/.test(t);
const g1Frame = (suffix) => {
  let frame = 0; let calls = 0; let seen = 0;
  for (const sc of SCS) {
    const r = runs[`${sc}/sefer`];
    const ks = [...r.fnIr.keys()].filter((k) => k.endsWith(suffix));
    assert(ks.length <= 1, `${suffix}: ${ks.length} matches in ${sc}`);
    if (!ks.length) continue;
    seen++;
    calls += r.callsIn.get(ks[0]) ?? 0;
    for (const [a, c] of r.g.cost.get(ks[0])) { const i = asm.get(a); if (i && isFrameIns(i.text)) frame += c; }
  }
  assert(seen > 0 && calls > 0, `${suffix}: no g1 scenario carries dynamic calls for the frame bound`);
  return { frame, calls, perCall: frame / calls };
};
const frameFind = g1Frame(FOCUS[8]);
const framePromo = g1Frame(FOCUS[7]);
const frameBank = g1Frame(FOCUS[1]);
const frameFull = g1Frame(FOCUS[4]);
const frameFlush = g1Frame(FOCUS[5]);
// Per-scenario flush dynamic calls (candidate 8 arithmetic).
const flushCallsSc = {};
for (const sc of SCS) { const f = focusIn(runs[`${sc}/sefer`], FOCUS[5]); flushCallsSc[sc] = f ? f.calls : 0; }
assert(flushCallsSc['growmix'] > 0, 'growmix flush calls must be observed for the candidate-8 CI criterion');
const growmixFlushSaved = flushCallsSc['growmix'] * 9; // gross zero-init bound, exact
// E5: the nine recycled_bases zero-init instructions, identified by disassembly address + mnemonic
// in the P258 g1 objdump (sibling 253D block 0x62856..0x62885 inclusive — verified here before printing).
const ZERO_INIT_ADDRS = [0x62856, 0x62859, 0x62861, 0x62869, 0x62871, 0x62876, 0x6287b, 0x62880, 0x62885];
const zeroInitRows = ZERO_INIT_ADDRS.map((a, i) => {
  const t = asm.get(a);
  assert(t, `0x${a.toString(16)} missing from the g1 objdump (recycled_bases zero-init)`);
  assert(t.fn.includes('flush_class_internal'), `0x${a.toString(16)} is in ${t.fn}, expected inside flush_class_internal`);
  const want = i === 0 ? 'xorps' : 'movaps';
  assert(t.text.startsWith(want), `0x${a.toString(16)}: expected ${want}, found \`${t.text}\``);
  return `0x${a.toString(16)} \`${t.text}\``;
}).join(', ');
assert(ZERO_INIT_ADDRS[0] === 0x62856 && ZERO_INIT_ADDRS[8] === 0x62885, 'zero-init block must be 0x62856 through 0x62885 inclusive');
const P253D_DEFS = 'one outer flush iteration ~= 30 Ir = 9 run-setup + 9 accepted-count/set_head + 9 live-counter/eligibility + 3 outer backedge (9+9+9+3, sibling 253D explicit definition)';
// ---- E7/E8 per-scenario inline denominators for every ranked candidate row ----
const opsOf = (sc) => runs[`${sc}/sefer`].ops;
const fnNameSc = (suffix) => {
  const ks = [...runs['grow64/sefer'].fnIr.keys()].filter((k) => k.endsWith(suffix));
  assert(ks.length === 1, `${suffix}: ${ks.length} fn-name matches`);
  return ks[0];
};
const callsSc = (suffix) => {
  const n = fnNameSc(suffix);
  return Object.fromEntries(SCS.map((sc) => [sc, runs[`${sc}/sefer`].callsIn.get(n) ?? 0]));
};
const edgeSumSc = (callerSuf, calleeSuf) => SCS.map((sc) => {
  const r = runs[`${sc}/sefer`];
  const found = [...r.g.edges].filter(([k]) => { const [caller, site, callee] = k.split('\t'); return caller.endsWith(callerSuf) && callee.endsWith(calleeSuf); });
  const calls = found.reduce((a, [, v]) => a + v, 0);
  const sites = found.map(([k, v]) => `0x${Number(k.split('\t')[1]).toString(16)} (${fmt(v)})`).join(' + ');
  return { sc, calls, nSites: found.length, sites };
});
assert(frameFlush.perCall === 14, `flush frame Ir/call ${frameFlush.perCall}, expected exactly 14 (E7 candidate-7 edge frame term)`);
// E7: accepted lane hit counts per scenario = per-address Ir at the accept-tail ret (0x4c34b) of the
// inlined a_dealloc lane window; SAME-PATH derivation (straight-line accept tail executes once per
// accepted call). The wild value is the observed 121,055 plateau — asserted.
const acceptedLane = {};
for (const sc of SCS) {
  const r = runs[`${sc}/sefer`];
  const m = r.g.cost.get(fnNameSc('g1_wild_judge::enabled::a_dealloc'));
  const tail = m.get(0x4c34b) ?? 0;
  assert(tail > 0, `${sc}: accept-tail 0x4c34b has zero Ir`);
  acceptedLane[sc] = tail;
}
assert(acceptedLane['wild'] === 121055, `wild accepted lane hits ${acceptedLane['wild']}, expected 121,055 (observed path-Ir plateau)`);
// per-scenario denominator strings (each: numerator calls x per-event Ir / ops = Ir/op, or explicit state)
const perScen = (items) => items.join('; ');
const c1Sc = perScen(SCS.map((sc) => { const c = callsSc(FOCUS[8])[sc]; return c ? `${sc} ${fmt(c)} caller-edge calls x 2 Ir (1 call + 1 ret) / ${fmt(opsOf(sc))} ops = ${fmt(c * 2)} Ir = ${f2(c * 2 / opsOf(sc))} Ir/op (ESTIMATE, boundary-only lower bound)` : `${sc} not exercised: 0 calls`; }));
const promoEdges = edgeSumSc(FOCUS[6], FOCUS[7]);
const c2Sc = perScen(promoEdges.map((e) => e.calls ? `${e.sc} ${e.nSites} promote edge site(s) [${e.sites}] summing ${fmt(e.calls)} calls x (2 + ${f2(framePromo.perCall)} frame Ir/call) = ${fmt(Math.round(e.calls * (2 + framePromo.perCall)))} Ir / ${fmt(opsOf(e.sc))} ops = ${f2(e.calls * (2 + framePromo.perCall) / opsOf(e.sc))} Ir/op (ESTIMATE)` : `${e.sc} not exercised: 0 promote edge calls`));
const c3Sc = perScen(SCS.map((sc) => `${sc} accepted lane hits ${fmt(acceptedLane[sc])} x 4 table-access Ir = ${fmt(acceptedLane[sc] * 4)} Ir / ${fmt(opsOf(sc))} ops = ${f2(acceptedLane[sc] * 4 / opsOf(sc))} Ir/op (ESTIMATE; hits from the SAME-PATH accept-tail per-address count at 0x4c34b, wild = 121,055 observed plateau)`));
const c4Sc = perScen(SCS.map((sc) => { const b = bankSc[sc]; return b.calls ? `${sc} lane_bank_chance whole-fn ${fmt(b.calls)} calls x 1 tail-jmp Ir (estimate) / ${fmt(opsOf(sc))} ops = ${fmt(b.calls)} Ir = ${f2(b.calls / opsOf(sc))} Ir/op (denominator: ${fmt(b.ir)} Ir / ${fmt(b.calls)} calls = ${f2(b.perCall)} Ir/call whole-function exclusive, NOT bank_find)` : `${sc} not exercised: 0 calls`; }));
const ffpSc = edgeSumSc('free_magazine_full_fast', 'free_magazine_park');
const c5Sc = perScen(ffpSc.map((e) => e.calls ? `${sc0(e.sc)} ${fmt(e.calls)} true calls x 1 jmp = ${fmt(e.calls)} Ir exact / ${fmt(opsOf(e.sc))} ops = ${f2(e.calls / opsOf(e.sc))} Ir/op` : `${e.sc} not exercised: 0 calls`));
function sc0(s) { return s; }
const pfSc = edgeSumSc('free_magazine_park', 'free_magazine_full');
const c6Sc = perScen(pfSc.map((e) => e.calls ? `${e.sc} ${fmt(e.calls)} tail-branch calls x (1 jmp + ${f2(frameFull.perCall)} frame, CONDITIONAL upper bound) = ${fmt(Math.round(e.calls * (1 + frameFull.perCall)))} Ir / ${fmt(opsOf(e.sc))} ops = ${f2(e.calls * (1 + frameFull.perCall) / opsOf(e.sc))} Ir/op (ESTIMATE)` : `${e.sc} not exercised: 0 calls`));
const ffSc = edgeSumSc('free_magazine_full', FOCUS[5]);
const c7Sc = perScen(ffSc.map((e) => e.calls ? `${e.sc} ${e.nSites} real call edge site(s) [${e.sites}] summing ${fmt(e.calls)} calls x (2 + 14 edge frame Ir/call) = ${fmt(e.calls * 16)} Ir / ${fmt(opsOf(e.sc))} ops = ${f2(e.calls * 16 / opsOf(e.sc))} Ir/op (ESTIMATE)` : `${e.sc} not exercised: 0 calls`));
const c8Sc = perScen(SCS.map((sc) => `${sc} ${fmt(flushCallsSc[sc])} flush calls x 9 init Ir = ${fmt(flushCallsSc[sc] * 9)} Ir gross / ${fmt(opsOf(sc))} ops = ${f2(flushCallsSc[sc] * 9 / opsOf(sc))} Ir/op (GROSS bound)`));
// Candidate 4/8 gate-side provenance: the supplied gate profiles are P258 copies of p348/cg runs that predate the
// PR361 merge, so the bank function must be ABSENT from all 132 — asserted, never assumed.
let bankGateProfiles = 0; let flushGateProfiles = 0;
for (const p of Object.values(gate)) {
  if ([...p.excl.keys()].some((k) => k.includes('lane_bank_chance'))) bankGateProfiles++;
  if ([...p.excl.keys()].some((k) => k.includes('flush_class_internal'))) flushGateProfiles++;
}
assert(bankGateProfiles === 0, `lane_bank_chance found in ${bankGateProfiles} gate profiles; the supplied gate evidence (P258 copies of the p348 artifacts) predates PR361 and must not contain the bank`);
assert(flushGateProfiles === 0, `flush_class_internal found in ${flushGateProfiles} gate profiles; candidate 8 has no gate-side presence`);

const verifyBlock = [
  '| owner-supplied figure | status | observed value in P258 raws |',
  '|---|---|---|',
  `| grow64 \`find_segment_with_free_impl\` 656 Ir/call, 20.5 Ir/op | observed (matches) | ${f2(fs64.irPerCall)} Ir/call, ${f2(fs64.irPerOp)} Ir/op, ${fmt(fs64.calls)} dynamic calls (${f2(fs64.callsPerOp)} calls/op) |`,
  `| grow64 \`find_segment_with_free_impl\` 14.55 loops/call | sibling-observed (p257 #257 listings, cited with specific scope; derivable there, not re-measured here) | per the supplied sibling #257 listings \`out384/audit-grow64.txt\` line 35 and \`out384/audit-grow1k.txt\` line 185 (same p375 audit inputs): per-address execution count at 0x5d14d / 131,072 grow64 calls = ${'14.549'} iterations/call (numerator = per-address execution count at 0x5d14d in the sibling listing; denominator = 131,072 grow64 calls); per-address execution count at 0x5d14d / 8,192 grow1k calls = ${'14.548'} iterations/call (denominator = 8,192 grow1k calls). The listing files are NOT present in this worktree, so the values are cited, NOT re-measured here — they are derivable from the sibling listings and the prior sibling report supports them; it is NOT claimed that they are impossible to derive. Callgrind Ir profiles carry no loop iterations, so no P258 artifact carries segment-iteration data and none is claimed from P258 |`,
  `| wild exact per-edge numerators (full_fast->park 21,915; park->full 611; full->flush 505) | observed (asserted) | full_fast -> park: ${fmt(wildFFP.calls)} calls, wrapper-merge exact saving = ${fmt(wildWrapperMergeIr)} Ir (1 jmp/call; edge-bound ESTIMATE ${f2(wildFFP.perCall)} Ir/dyncall incl. park frame is a separate model); park -> full: ${fmt(wildPF.calls)} calls, edge bound ${f2(wildPF.perCall)} Ir/dyncall = ${fmt(wildPF.saved)} Ir; full -> flush: ${fmt(wildFFlush.calls)} calls at ${wildFFlush.parts} sites (${wildFFlush.sites}), edge-specific bound 505 x (2 + ${f2(wildFFlush.framePerCall)}) = ${fmt(wildFlushEdgeBound)} Ir — each edge uses its OWN numerator, never a blended total |`,
  `| growmix \`flush_class_internal\` 47.9 Ir/op | observed (matches) | ${f2(flMix.irPerOp)} Ir/op, ${fmt(flMix.ir)} exclusive Ir, ${fmt(flMix.calls)} calls, ${f2(flMix.irPerCall)} Ir/call |`,
  `| growmix \`flush_class_internal\` 12.7 Ir/op lookup, 29 Ir/outer iteration (p253C/p253D) | sibling-inferred (cited not recomputed) | p253C derives ${f2(12.69)} Ir/op lookup (INFERRED, from instruction regions) within flush's ${f2(47.94)} Ir/op (OBSERVED here); p253D defines one outer grouping at ≈30 Ir with the explicit definition ${P253D_DEFS}, and a 9-instruction recycled_bases zero-init per call (explicit sibling partition, INFERRED — candidate 8); the nine zero-init instructions are verified against the P258 g1 objdump: ${zeroInitRows} (sibling-defined attribution, objdump-verified); fn-level exclusive Ir cannot decompose the internal lookup loop and p253C/p253D sibling data is not supplied under docs/research/_artifacts/p258/P258_* |`,
  `| candidate 8 deterministic CI criterion: growmix flush exclusive cost drops by exactly 9 Ir/call | computable once the patch lands (OBSERVED baseline here) | requested deterministic ACCEPTANCE THRESHOLD, NOT a verified delta (counterfactual codegen not measured): growmix flush_class_internal baseline ${f2(flMix.irPerCall)} Ir/call over ${fmt(flMix.calls)} calls (OBSERVED); threshold value: ${f2(flMix.irPerCall - 9)} Ir/call (exact -9); gross run-level move ${fmt(flMix.calls * 9)} Ir = ${pct(flMix.calls * 9, rmix.totalIr)} of the growmix run; no supplied gate profile (P258 copies of the p348 artifacts, packaged under docs/research/_artifacts/p258/) contains flush_class_internal (asserted), so the gate-side check is per-focus-flush-calls = 0 observed |`,
  `| lane accept path (31 claimed) vs mimalloc \`mi_free\` (21 claimed) whole-symbol counts | superseded by same-path comparison (see the lane-path block) | whole-symbol counts are NOT like-for-like: the derived same-path arithmetic is Sefer accepted lane hit 37 static / 37 executed per call (window 0x4c2a4-0x4c34b incl. terminal \`ret\`, inlined in \`a_dealloc\`) vs \`mi_free\` local free-queue hit 21 static / 21 executed per call (window 0xb05a0-0xb05ee, head of the 66-insn symbol); per accepted hit the difference is +16 instructions (+76.190% (16/21 instrs)) — the reviewer's "36 executed" corresponds to excluding the terminal \`ret\`; the "31" claim is not reproduced by the exact objdump |`,
  `| \`LANE_PS\` is read through the GOT as a table | partially observed | no \`LANE_PS\`/\`FREE_PARK_CAP\` named symbols in the disassembly: the byte tables were constant-folded into anonymous rodata (\`lea ...(%rip) # <anon...llvm...>\` + \`movzbl\`), observed ${lane2.rodataTab} such references in \`lane_second_chance\`; the rip-indirect loads/jumps do go through data slots (\`mov 0x...(%rip) # ... <_DYNAMIC+...>\`, ${lane2.got} GOT-indirect \`jmp\`/\`call\` in \`lane_second_chance\`) |`,
].join('\n');


// Exact base->head gate deltas: computed per bench/row; NO universal maximum is implied. The largest
// observed move and the concrete thin-LTO aligned_churn_640b_a128 artifact deltas are emitted below.
const gateMoves = [];
for (const row of GATE_ROWS) for (const bench of GATE) {
  const b = gate[`${row}/base/${bench}`]; const h = gate[`${row}/head/${bench}`];
  gateMoves.push({ row, bench, base: b.total, head: h.total, delta: h.total - b.total });
}
assert(gateMoves.length === 66, 'gateMoves must cover 66 pairs (33 benches x 2 rows)');
const maxMove = gateMoves.reduce((a, m) => (m.delta / m.base > a.delta / a.base ? m : a));
const churnLto = gateMoves.find((m) => m.row === 'lto' && m.bench === 'aligned_churn_640b_a128');
assert(churnLto.base === 11977 && churnLto.head === 12403 && churnLto.delta === 426, `aligned_churn_640b_a128 lto delta ${churnLto.delta}, expected +426 (base ${churnLto.base}, head ${churnLto.head})`);
assert(churnLto.delta / churnLto.base > 0.0355 && churnLto.delta / churnLto.base < 0.0356, 'aligned churn lto delta must be 3.557%');
assert(maxMove.row === 'lto' && maxMove.bench === 'aligned_churn_640b_a128', 'largest observed gate move must be aligned_churn_640b_a128 lto');

// Wrapper-merge conservative arithmetic (candidate 5): merging the wrapper into the callee removes
// exactly the wrapper's tail branch — 1 jmp per dynamic call. The callee (park) frame is unchanged
// by the merge (same callee body executes), so the frame component is NOT claimed. Generic inlining
// of the wrapper into its CALLER would additionally expose the park frame to the caller's allocator,
// but the emitted caller code is compiler-unknown, so that further saving stays unquantified.
const c2ExactJmp = c2.calls;
const fullFastEdges = SCS.map((sc) => edgeIr('free_magazine_full_fast', 'free_magazine_park', sc, 'jmp'));
for (const e of fullFastEdges) assert(e.kind === 'jmp', 'full_fast -> park edge must be a jmp in every scenario');

// grow64 flush edge (candidate 7): uses ONLY the full -> flush edge numerator (260,078 calls).

// ---- GENERATED:cand-detail: per-candidate per-gate-bench attribution ----
// Bound model (consistent with the edge-rank block): call-kind edges pay 1 call + 1 ret + the callee
// aggregate g1 frame Ir/call (exact fraction over all six sefer scenarios); jmp/jcc edges pay 1 branch
// + frame only as a CONDITIONAL UPPER BOUND if inlining removes the callee frame (compiler may
// preserve it — never a guaranteed saving). Deliberate exceptions: candidate 5 is the wrapper-merge EXACT 1 jmp/call (frame NOT
// claimed — different model); candidate 8's bound is the gross 9 zero-init insns/call (sibling
// 253D/P385; frame/reservation NOT claimed); candidate 4 has no gate-side bank function at all (the
// supplied raw gate profiles (P258 copies) predate PR361; lane_second_chance base/head Ir/calls are the only observed
// proxy and the effect is an ESTIMATE that can be 0 or negative).
const CAND_DETAIL = [
  { id: 1, fn: FOCUS[8], base: 2, kind: 'call', frame: frameFind, label: 'find_segment_with_free_impl (scan/relevant loop body, not sibling design A)' },
  { id: 2, fn: FOCUS[7], base: 2, kind: 'call', frame: framePromo, label: 'try_carve_batch -> promote (promote already #[cold] #[inline(never)] at leaf_classes.rs:222-226; no duplicate recommendation)' },
  { id: 3, fn: FOCUS[0], special: 'laneTable', base: 4, kind: 'jcc', frame: null, label: 'lane accept path table-access instructions (LANE_PS 0x4c2f2 mov + 0x4c2f9 cmp; FREE_PARK_CAP 0x4c325 lea + 0x4c32c cmp; 4 table-access instructions max removal per accepted free, NO branch/frame included)' },
  { id: 4, fn: FOCUS[0], special: 'bank', base: 1, kind: 'jmp', frame: null, label: 'hash.rs bank_find / lane_bank_chance post-PR361 (dealloc_fast.rs:124/:135, mem_impl.rs:134, hash.rs:59/:87 — bank path MERGED; the supplied gate profiles predate the merge, so the bank itself is asserted absent from all 132 and lane_second_chance base/head Ir/calls is the only observed proxy)' },
  { id: 5, fn: FOCUS[3], base: 1, kind: 'jmp', frame: null, label: 'free_magazine_full_fast -> free_magazine_park wrapper merge (conservative: exact 1 jmp per call only; callee frame NOT claimed)' },
  { id: 6, fn: FOCUS[3], base: 1, kind: 'jmp', frame: frameFull, label: 'free_magazine_park -> free_magazine_full tail jmp (park calls used as the gate-side proxy; the callee free_magazine_full has no gate cell)' },
  { id: 7, fn: FOCUS[5], base: 2, kind: 'call', frame: frameFlush, label: 'free_magazine_full -> flush_class_internal (real call)' },
  { id: 8, fn: FOCUS[5], base: 9, kind: 'zero9', frame: null, label: 'recycled_bases zero-init removal inside flush_class_internal (alloc_core_small_magazine.rs:692-724; GROSS 9 init insns/call only, sibling 253D/P385 — saved frame/reservation NOT claimed)' },
];
const boundCell = (c) => c.frame
  ? `${f2(c.base + c.frame.perCall)} = ${c.base} (${BOUND_TEXT[c.kind]}) + ${fmt(c.frame.frame)}/${fmt(c.frame.calls)} g1-template frame Ir/calls (g1 scenario model — the aggregate frame is from the six g1 scenarios, NOT established for the gate binary; no gate disassembly exists)`
  : (c.kind === 'zero9' ? `${c.base} (9 zero-init insns/call, gross only — sibling 253D/P385; frame/reservation NOT claimed)` : `${c.base} (${BOUND_TEXT[c.kind]}${c.id === 5 ? '; wrapper-merge exact, frame NOT claimed' : ''})`);
const savedOf = (c, calls) => c.frame ? calls * c.base + Math.round(calls * c.frame.frame / c.frame.calls) : calls * c.base;
// Benchmark normalization cells (C correction): explicit numerator/denominator per perf-gate bench.
// Modelled saved Ir/op = estimated saved profile Ir / derived workload iterations (assuming the same
// number of modelled dynamic transfers per iteration — an ESTIMATE; raw profile Ir includes setup
// where the unit says so). No denominator is invented where none exists.
const denCells = (bench, saved) => {
  const d = OPS_DEN[bench];
  if (!d || d.n == null) return { den: 'unavailable', perOp: 'unavailable (no separable workload denominator — per-bench profile Ir only, never Ir/op)' };
  return { den: `${fmt(d.n)} workload iterations (${d.unit})`, perOp: `${fmt(saved)} Ir / ${fmt(d.n)} iterations = ${f2(saved / d.n)} Ir per iteration (ESTIMATE)` };
};
const candDetailLines = [];
for (const c of CAND_DETAIL) {
  if (c.special === 'laneTable') {
    for (const row of GATE_ROWS) {
      for (const bench of GATE) {
        const b = gate[`${row}/base/${bench}`]; const h = gate[`${row}/head/${bench}`];
        const [k, ir] = matchSuffix(b.excl, FOCUS[0]);
        if (!k) continue;
        const calls = b.callsTo.get(k) ?? 0;
        const { den } = denCells(bench, 0);
        candDetailLines.push(`| 3 | ${c.label} | ${bench} | ${row} | ${fmt(ir)} / ${fmt(calls)} (lane_second_chance gate dynamics = memo-miss/branch population, NOT accepted memo-hit count) | ${spct(h.total - b.total, b.total)} | 4 Ir per accepted lane hit (4 table-access instructions max removal; branch into lane_bank_chance and frame NOT included in this candidate) | unavailable — accepted lane hit count is NOT derivable from gate profiles (function-level costs only; no per-address data); the observed lane_second_chance gate Ir/calls must NOT be proxied as accepted hits | ${den} | unavailable |`);
      }
    }
    continue;
  }
  if (c.special === 'bank') {
    for (const row of GATE_ROWS) {
      for (const bench of GATE) {
        const b = gate[`${row}/base/${bench}`]; const h = gate[`${row}/head/${bench}`];
        const [kb, irb] = matchSuffix(b.excl, FOCUS[0]);
        const [kh, irh] = matchSuffix(h.excl, FOCUS[0]);
        if (!kb && !kh) continue;
        const callsB = kb ? (b.callsTo.get(kb) ?? 0) : 0;
        const callsH = kh ? (h.callsTo.get(kh) ?? 0) : 0;
        const saved = Math.max(callsB, callsH) * c.base;
        const { den, perOp } = denCells(bench, saved);
        candDetailLines.push(`| ${c.id} | ${c.label} | ${bench} | ${row} | base ${kb ? `${fmt(irb)} / ${fmt(callsB)}` : 'absent'} · head ${kh ? `${fmt(irh)} / ${fmt(callsH)}` : 'absent'} (lane_second_chance proxy, base and head shown separately; lane_bank_chance itself is absent from every supplied gate profile (P258 copies of the p348 artifacts, packaged under docs/research/_artifacts/p258/) — asserted) | ${spct(h.total - b.total, b.total)} | ${c.base} (call in the MERGED source; merged gate codegen unobserved) | <=${fmt(saved)} Ir/profile ESTIMATE, potential 0 or negative (bank probe ADDS work on the miss path; null/miss potential 0 or negative) | ${den} | ${perOp} |`);
      }
    }
    continue;
  }
  let emitted = 0;
  for (const row of GATE_ROWS) {
    for (const bench of GATE) {
      const b = gate[`${row}/base/${bench}`]; const h = gate[`${row}/head/${bench}`];
      const [k, ir] = matchSuffix(b.excl, c.fn);
      const calls = k ? (b.callsTo.get(k) ?? 0) : 0;
      if (!k) continue;
      assert(calls >= 0, 'negative calls');
      const saved = savedOf(c, calls);
      const { den, perOp } = denCells(bench, saved);
      candDetailLines.push(`| ${c.id} | ${c.label} | ${bench} | ${row} | ${fmt(ir)} / ${fmt(calls)} | ${spct(h.total - b.total, b.total)} | ${boundCell(c)} | ${fmt(saved)} (numerator, whole-profile total — NOT per-op) | ${den} | ${perOp} |`);
      emitted++;
    }
  }
  if (emitted === 0) candDetailLines.push(`| ${c.id} | ${c.label} | (all 33 benches) | lto + nolto | function absent from every gate profile (asserted in the script) | n/a | ${boundCell(c)} | gate-based savings UNAVAILABLE — no standalone symbol/profile attribution (absence of a standalone symbol is not zero: the code may already be inlined); no per-edge disassembly exists; per-scenario g1 estimates below | unavailable | unavailable |`);
}
assert(candDetailLines.length >= CAND_DETAIL.length, 'cand-detail must produce at least one output line per candidate');
const perScenC8 = SCS.map((sc) => `${sc} ${fmt(flushCallsSc[sc])} flush calls x 9 = ${fmt(flushCallsSc[sc] * 9)} Ir gross (${f2(flushCallsSc[sc] * 9 / runs[`${sc}/sefer`].ops)} Ir/op)`).join('; ');
const candDetailBlock = 'Per-candidate per-gate-bench attribution over all 33 requested benches x both rows. "focus base Ir / calls" is the candidate focus function\'s exclusive Ir and recorded dynamic calls in the base profile (OBSERVED). Bound model, consistent with the edge-rank formula and exact arithmetic over the g1 scenario data: a true call edge pays 1 call + 1 ret + the callee aggregate frame Ir/call (printed as an exact fraction frameIr/calls summed over all six sefer scenarios); a jmp/jcc edge pays 1 branch + frame only as a CONDITIONAL UPPER BOUND that holds only if inlining removes the callee frame; the actual compiler may preserve the frame, so it is an ESTIMATE, never a measured or guaranteed saving (no gate disassembly exists). Candidate 5 keeps its DIFFERENT wrapper-merge model: the exact 1 jmp/call, frame NOT claimed (the ~11 Ir/dyncall whole-call-edge estimate in the edge-rank block is not used here). Candidate 8\'s bound is the GROSS 9 zero-init insns/call from sibling 253D/P385 (INFERRED partition, not recomputed from P258 Ir); the saved frame/reservation is NOT claimed, and flush_class_internal is asserted absent from every supplied gate profile (P258 copies of the p348 artifacts, packaged under docs/research/_artifacts/p258/), so candidate 8\'s gate rows come from the explicit absence line plus the per-scenario arithmetic below. Candidate 4\'s bank function is asserted absent from all 132 supplied gate profiles (P258 copies of the p348 artifacts, packaged under docs/research/_artifacts/p258/) (they predate the PR361 merge), so its rows are derived from the lane_second_chance base AND head Ir/calls proxy with an explicit gate output model (profile-attribution only, no gate disassembly) and an ESTIMATE that is potential 0 or negative. Candidate-detail savings are MODEL UPPER BOUNDS based on the function-call proxy (per-bench focus function Ir/calls), NOT evidence of an actual call edge, callee frame, or any specific emitted instruction at a gate edge site: no gate disassembly exists, so an absent gate function means UNAVAILABLE evidence (savings unavailable), never 0 observed savings. Rows without a true per-op denominator are labelled per-bench profile Ir — never Ir/op.\n\nBENCHMARK NORMALIZATION (C correction): the last two columns are computed per perf-gate bench from read-only inspection of `benches/perf_gate_iai.rs`. Numerator = the modelled saved Ir of the row (a whole-profile total, printed as-is). Denominator = a derived workload-iteration count (e.g. small churn = 64 alloc+free pairs, cold = 256/512/1024 pairs, free_N = n frees, aligned churn = 64 pairs, realloc_grow = 16 realloc steps, free-slot-search = 8 cycles, large-cache hit = 9 allocs, prefill = 8 cycles; single-op realloc benches = 1). Modelled saved Ir/op = estimated saved profile Ir / derived workload iterations, assuming the same number of modelled dynamic transfers per iteration — an ESTIMATE; where the whole profile body includes setup/bootstrap/prefix (labelled in the denominator column) the normalized value still contains setup Ir and is NOT setup-free. Where no separable denominator exists (prefix benches and large-cache patterns with unknown exact cycles) the cells print `unavailable`. These normalized estimates are attribution arithmetic ONLY: they do NOT claim that the observed base->head gate delta equals the candidate effect — the gate delta is a whole-body artifact move and the candidate effect on it is unknown.\n\n'
  + '| cand | candidate | bench | row | focus base Ir / calls | base->head delta | bound Ir/call | modelled saved Ir <= (numerator, whole profile — NOT per-op) | benchmark normalization denominator (derived from benches/perf_gate_iai.rs) | modelled saved Ir/op (ESTIMATE, numerator/denominator printed) |\n'
  + '|---|---|---|---|---|---|---:|---:|---|---|\n' + candDetailLines.join('\n')
  + '\n\nPer-scenario arithmetic bounds from observed g1 edge/profile data (exact):\n\n'
  + `- Candidate 8 (recycled_bases zero-init, gross 9 Ir/call): ${perScenC8}. Requested deterministic ACCEPTANCE THRESHOLD (not a verified delta; counterfactual codegen unmeasured): the growmix Callgrind flush_class_internal exclusive cost must drop by exactly 9 Ir/call (currently ${f2(flMix.irPerCall)} Ir/call over ${fmt(flMix.calls)} calls = ${fmt(flMix.calls * 9)} Ir gross = ${pct(flMix.calls * 9, rmix.totalIr)} of the growmix run); no supplied gate profile (P258 copies of the p348 artifacts, packaged under docs/research/_artifacts/p258/) contains flush_class_internal (asserted), so there is no gate bench bound beyond the per-focus-flush-calls zero observed there.\n`
  + `- Candidate 4 (bank path, PR361 merged SOURCE describes the lane_bank_chance edge as a tail call — NO call+ret charged; merged opcode NOT in package): pre-merge P258 observable opcode = jne into lane_bank_chance, grow64 ${fmt(c1g64.calls)} calls => ~${fmt(c1g64.calls)} Ir (1 tail-jump estimate); per-scenario lane_bank_chance whole-fn (explicit denominators): ${c4Sc}; gate-side bound per bench = lane_second_chance calls (cand-detail candidate 4 rows above), all model/estimate with no gate disassembly.`;

const candidateBlock = [
  '| rank | candidate (source file:line) | choice | exact instruction arithmetic (g1 disassembly, observed) | bounded estimate (scenario / gate bench, saved Ir) | risk | deterministic test / gate check | expected CI Callgrind move |',
  '|---|---|---|---|---|---|---|---|',
  `| 1 | scan/relevant loop of \`find_segment_with_free_impl\` (find_segment/scan.rs:${SRC[FOCUS[8]].l}; sibling design A excluded — this row is the outlined-body question only) | no inline change supported: keep outlined; cold-split the batch-exhaustion tail only after gate attribution exists | body ${statOf(FOCUS[8]).ins} insns (${statOf(FOCUS[8]).insNoPad} non-pad), frame ${statOf(FOCUS[8]).frame}, call ${statOf(FOCUS[8]).call}, ret ${statOf(FOCUS[8]).ret}; grow64 ${f2(fs64.irPerCall)} Ir/call, ${f2(fs64.irPerOp)} Ir/op at ${f2(fs64.callsPerOp)} calls/op (OBSERVED); ${f2(14.549)} iterations/call grow64 and ${f2(14.548)} grow1k: per the supplied sibling #257 listings \`out384/audit-grow64.txt\` line 35 and \`out384/audit-grow1k.txt\` line 185, per-address execution count at 0x5d14d / 131,072 grow64 calls = 14.549 and / 8,192 grow1k calls = 14.548 (cited, not re-measured here; listings not present in this worktree — derivable there, not impossible; P258 Ir profiles carry no loop iterations and no segment-iteration data is claimed from P258) | inlining whole body: the call+ret-only component = 2 Ir x ${fmt(fs64.calls)} calls = ${fmt(2 * fs64.calls)} Ir (${pct(2 * fs64.calls, gTot)}) = ${f2(2 * fs64.calls / gOps)} Ir/op — a LOWER BOUND to the removable boundary cost only, excluding the compiler-dependent callee frame; body/frame costs remain unknown, so the TOTAL saving is UNKNOWN (bounded by profile evidence, NOT an upper bound; ESTIMATE); per-gate-row focus Ir/calls + modelled bounds in the cand-detail block (candidate 1; e.g. realloc_grow lto base ${fmt(gate['lto/base/realloc_grow'].total)} Ir, ${fmt((() => { const [k] = matchSuffix(gate['lto/base/realloc_grow'].excl, FOCUS[8]); return k ? gate['lto/base/realloc_grow'].callsTo.get(k) : 0; })())} calls, OBSERVED); not recommended; per-scenario inline denominators (all six, ESTIMATE): ${c1Sc}; gate-row focus Ir/calls in cand-detail | medium (nonleaf frame + register pressure: ${statOf(FOCUS[8]).frame} frame ops; spill risk in carve loop) | PASS/FAIL (deterministic): carve_batch_only_16b + realloc_large_* gate rows must not regress beyond the largest observed artifact delta (aligned_churn_640b_a128 lto +3.557%, OBSERVED reference — not a candidate threshold); if the outline changes, grow64 find_segment_with_free_impl exclusive Ir/call must not exceed the 656.30 baseline (OBSERVED); where the counterfactual is unmeasured this is a REQUESTED CI THRESHOLD, not observed; existing carve tests | none proposed; largest observed head-vs-base move across all 132 gate profiles (66 base/head pairs): ${maxMove.bench} ${maxMove.row} ${signed(maxMove.delta)} = ${pct(maxMove.delta, maxMove.base)} — NO universal <=X% maximum is implied; per-bench deltas are base-vs-head artifact moves, not candidate regressions |`,
  `| 2 | \`try_carve_batch\` -> \`promote\` boundary (alloc_core_small_impl.rs:${SRC[FOCUS[6]].l} / leaf_classes.rs:${SRC[FOCUS[7]].l}) | keep the existing outline — NO new attribute change (promote is already \`#[cold] #[inline(never)]\` per current source at leaf_classes.rs:${SRC[FOCUS[7]].l - 4}-${SRC[FOCUS[7]].l}; no cold split, no duplicate attribute, no attribute edit recommended) | promote ${promo.ins} insns (${promo.insNoPad} non-pad) would bloat the ${carve.ins}-insn carve loop; grow64 ${fmt(c4.calls)} dynamic calls, callee ${f2(c4.calleeIr / c4.calleeCalls)} Ir/call; inline removable bound = calls x (${BOUND_TEXT[c4.kind]} + callee frameIr/calls, \`${c4.text}\` @ 0x${c4.site.toString(16)}) = ${f2(c4.perCall)} Ir/dyncall = ${fmt(c4.saved)} Ir = ${pct(c4.saved, gTot)} (${f2(c4.saved / gOps)} Ir/op) | requested-family noise reference: small_churn_16b nolto base ${fmt(gate['nolto/base/small_churn_16b'].total)} Ir, head ${fmt(gate['nolto/head/small_churn_16b'].total)} Ir (${spct(gate['nolto/head/small_churn_16b'].total - gate['nolto/base/small_churn_16b'].total, gate['nolto/base/small_churn_16b'].total)}); bound at most ${f2(c4.perCall)} Ir per promote call (${BOUND_TEXT[c4.kind]} + frame); per-scenario inline denominators (all six, ESTIMATE): ${c2Sc} | medium (promote touches sidecar leaf classes; register pressure in carve loop) | PASS/FAIL (deterministic): small_churn_16b, realloc_large_*, large_cache_* gate rows must not regress beyond their own OBSERVED base->head artifact deltas (recorded in the gate block); grow64 promote callee Ir/call must stay at 60.33 (OBSERVED baseline) if unchanged; REQUESTED CI THRESHOLD where counterfactual unmeasured; existing carve tests | at most -2 Ir per promote call; likely below gate noise (model/estimate: no gate disassembly exists, exact emitted code unknown) |`,
  `| 3 | lane accept path \`lane_second_chance\`/\`lane_bank_chance\` table vs constant (dealloc_fast.rs:${SRC[FOCUS[0]].l}/${SRC[FOCUS[1]].l}; LANE_PS dealloc_fast.rs:${SRC.LANE_PS.l}; FREE_PARK_CAP tcache.rs:${SRC.FREE_PARK_CAP.l}) | keep outlined (PR361, merged); replace the two rip-relative anonymous-rodata byte-table reads with immediate constants only if the class byte fits codegen immediates | observed: \`lane_second_chance\` ${lane2.ins} insns (${lane2.insNoPad} non-pad), ${lane2.rodataTab} anonymous-rodata table references, ${lane2.got} GOT-indirect tail \`jmp\`; \`lane_bank_chance\` ${laneBank.ins} insns, ${laneBank.rodataTab} table refs, ${laneBank.got} GOT jumps + 1 GOT call; grow64 edge ${fmt(c1g64.calls)} calls, removable ${f2(c1g64.perCall)} Ir/dyncall = ${fmt(c1g64.saved)} Ir (${pct(c1g64.saved, gTot)}); classification: \`${c1g64.text}\` @ 0x${c1g64.site.toString(16)} -> conditional branch into \`${c1g64.callee}\`, bound ${BOUND_TEXT[c1g64.kind]} + frame (no ret) | ESTIMATE prices ONLY the four table-access instructions (max removal = 4 Ir per accepted free): LANE_PS pair = load op (mov rip-rel dynamic-slot, \`0x705d7(%rip)\` form, objdump-verified) @ 0x4c2f2 + indexed compare (\`cmp (%r10,%r9,8),%r8\`) @ 0x4c2f9, FREE_PARK_CAP pair = LEA (anon-rodata rip-rel) @ 0x4c325 + indexed cmp (\`cmp (%rdx,%r9,1),%dil\`) @ 0x4c32c (2 table-specific instructions each, same hit path per operation, P258 disassembly) — the branch into lane_bank_chance and any frame are NOT included in this table-load candidate; numerator = lane accepted hit count per scenario x 4: ${c3Sc}; gate-row lane_second_chance dynamics (e.g. small_churn 59/2) are memo-miss/branch population, NOT accepted memo-hit counts — gate-side accepted hit count UNKNOWN/unavailable (not proxied) | low-medium (constant folding already merged the tables; forcing immediates can grow code size/icache) | PASS/FAIL (deterministic): (a) instruction-trace/assembly assertion — on the accepted-hit path each of the 4 table-access instructions (0x4c2f2 mov, 0x4c2f9 cmp, 0x4c325 lea, 0x4c32c cmp) must be ABSENT (folded to immediates) in the post-change objdump; (b) per-address Callgrind assertion — Ir at 0x4c2f2/0x4c2f9/0x4c325/0x4c32c must drop to 0 on accepted-hit executions (wild baseline 127,202 each, OBSERVED); (c) no protocol divergence — accepted lane hit count at accept-tail 0x4c34b must remain 121,055 in wild (OBSERVED baseline; REQUESTED CI THRESHOLD); cost model bound = 4 instructions/hit; plus wild2_lane_second_chance.rs and small_churn_16b + dealloc_free_only_16b_n* gate rows | 0 to -4 Ir per accepted lane free (model/estimate; PR361 merged codegen not re-disassembled) |`,
  `| 4 | own-cache / hash.rs bank_find + lane_bank_chance after PR361 (bank path MERGED: PR 361 merge commit bf205beb..., 2026-12-01; sources asserted in this checkout: dealloc_fast.rs:${SRC.BANK_CALL_SITE.l} call site / ${SRC[FOCUS[1]].l} fn, mem_impl.rs:${SRC.TIER1_BANK.l} tier1_bank_probe_arm, hash.rs:${SRC.BANK_PROBE.l} bank_probe_arm / ${SRC.BANK_FIND.l} bank_find, own-bank hit fills own_cache) | keep \`lane_bank_chance\` outlined; re-disassemble a PR361-merged binary before any bank-path inline decision | the supplied gate head profiles (P258 copies of the p348 artifacts, packaged under docs/research/_artifacts/p258/) PREDATE the merge: lane_bank_chance is asserted absent from all 132 gate profiles, so the head-side derivation uses the lane_second_chance base/head Ir/calls proxy (cand-detail candidate 4 rows show base and head separately); pre-merge g1 codegen shares the bank fast path (\`lane_second_chance\` tail-\`jmp\`es into the middle of \`lane_bank_chance\`, sha ${SHA.slice(0, 12)}...); bank_find read invariant (hash.rs:84-95): slots store \`(!key, root)\` over zeroed memory, so an unfilled slot matches no key — correctness invariant of the probe; also carries growmix profile Ir/call ${f2(runs['growmix/sefer'].fnIr.get(laneBank.name) / (runs['growmix/sefer'].callsIn.get(laneBank.name) ?? 1))} = 11,093,573 / 219,655 = 50.50 Ir/call, the lane_bank_chance WHOLE-FUNCTION EXCLUSIVE average (OBSERVED, pre-merge g1 binary — merged codegen NOT observed, stays model/estimate; NOT a bank_find hit Ir/call); inlining would duplicate ${laneBank.insNoPad} insns into a hot path | no saving available from this shape; ESTIMATE only: the PR361 MERGED SOURCE describes the lane_bank_chance edge as a TAIL CALL, so NO call+ret is charged — the merged binary opcode is NOT in this package (lane_bank_chance asserted absent from all 132 gate profiles), so the estimate is ONE tail-jump instruction per entry, plus any frame ONLY conditionally (frame claimed only if inlining removes it); the PRE-MERGE P258 OBSERVABLE opcode is the conditional branch \`${c1g64.text}\` @ 0x${c1g64.site.toString(16)} into lane_bank_chance (jne, no call) — do not conflate the pre-merge observable opcode with the PR361 merged-source tail-call description; potential 0 or NEGATIVE (the bank probe adds work on the miss path); only the ${laneBank.got + 1} GOT-indirect exits could become direct if targets stay intra-crate (1-2 Ir each, miss path only); per-scenario lane_bank_chance WHOLE-FUNCTION calls and Ir/call (explicit denominators): ${SCS.map((sc) => `${sc} ${fmt(bankSc[sc].calls)} calls x ~1 Ir = ${fmt(bankSc[sc].calls)} Ir (whole-fn ${bankSc[sc].calls ? f2(bankSc[sc].perCall) : 'n/a'} Ir/call = ${fmt(bankSc[sc].ir)}/${fmt(bankSc[sc].calls)})`).join('; ')} | medium (GOT exits are cross-crate by construction; removing them changes linkage; merged codegen unobserved) | deterministic PASS/FAIL test/CI check: (i) lane tests + wild scenario must pass with no protocol divergence; (ii) post-merge objdump assertion that the dealloc_fast.rs:${SRC.BANK_CALL_SITE.l} site emits the PR361-described tail transfer into lane_bank_chance (tail call in the MERGED SOURCE; opcode must be verified post-merge — call+ret NOT charged); (iii) gate rows small_churn_16b + dealloc_free_only_16b_n* must stay within the cand-detail candidate-4 per-bench bound (lane_second_chance calls x 1 tail-jmp Ir, ESTIMATE) | none proposed (keep outlined) |`,

  `| 5 | \`free_magazine_full_fast\` -> \`free_magazine_park\` wrapper merge (dealloc_own_base.rs:${SRC[FOCUS[2]].l}) | wrapper merge (inline the ${ffs.insNoPad}-insn wrapper into the park entry) | wrapper ${ffs.ins} insns (frame ${ffs.frame}, call ${ffs.call}, ret ${ffs.ret}); grow64 ${fmt(c2.calls)} dynamic calls; CONSERVATIVE exact eliminated instruction count for the wrapper merge = 1 jmp per call (\`${c2.text}\` @ 0x${c2.site.toString(16)}, no ret) = ${fmt(c2ExactJmp)} Ir = ${pct(c2ExactJmp, gTot)} (${f2(c2ExactJmp / gOps)} Ir/op) — the park callee frame (${f2(c2.framePerCall)} Ir/call) is UNCHANGED by the merge (same callee body executes) and is NOT claimed; separately, generic inlining of the wrapper into its CALLER would additionally expose the park frame to the caller, but the emitted caller code is compiler-unknown, so that further saving is unquantified; per-scenario edges (OBSERVED): ${SCS.map((sc, i) => `${sc} ${fmt(fullFastEdges[i].calls)} calls -> ${fmt(fullFastEdges[i].calls)} Ir exact`).join(', ')}; park body ${park.ins} insns executes either way; per-scenario inline denominators: ${c5Sc} | grow64 ${fmt(c2ExactJmp)} Ir exact (plus unquantified caller-side exposure); phase-scenario edge ${fmt(fullFastEdges[SCS.indexOf('phase')].calls)} calls -> ${fmt(fullFastEdges[SCS.indexOf('phase')].calls)} Ir exact | low (wrapper holds no locals beyond tail arguments) | PASS/FAIL (deterministic): tcache/park tests must pass; on every gate bench with park calls > 0 (cand-detail candidate 5 rows) the park-entry cost must drop by exactly 1 Ir/call (1 jmp, wrapper-merge exact; OBSERVED baseline = calls recorded there); benches with 0 park calls must be unchanged; dealloc_flush_all_tcache_16b + dealloc_own_thread_body_only_16b gate rows | -1 Ir per park entry on benches that park (wrapper-merge exact; model/estimate for the caller-side component) |`,
  `| 6 | \`free_magazine_park\` -> \`free_magazine_full\` boundary (dealloc_own_base.rs:${SRC[FOCUS[3]].l}/${SRC[FOCUS[4]].l}) | keep boundary (full is the shared slow body) | grow64 ${fmt(c3.calls)} calls, callee ${f2(c3.calleeIr / c3.calleeCalls)} Ir/call; removable tail branch only ${fmt(c3.saved)} Ir (${pct(c3.saved, gTot)}; \`${c3.text}\` @ 0x${c3.site.toString(16)}: unconditional tail jmp into \`${c3.callee}\`, conditional upper bound ${BOUND_TEXT[c3.kind]} + frame (frame claimed ONLY if inlining removes the callee frame — the compiler may preserve it; NOT a guaranteed saving), no ret); full body ${full.ins} insns would duplicate into its callers | grow64 ${f2(c3.saved / gOps)} Ir/op upper bound; per-scenario inline denominators: ${c6Sc}; NOT recommended | medium (body duplication) | PASS/FAIL (deterministic): tcache tests must pass; no change proposed (NOT recommended) — if ever applied, the grow64 park->full tail-branch edge (260,113 calls, 13.00 Ir/dyncall conditional upper bound = 3,381,469 Ir, 0.81 Ir/op, OBSERVED-model baseline) must decrease by at most that bound; REQUESTED CI THRESHOLD, not observed | n/a (no change) |`,
  `| 7 | cold wrapper chain \`free_magazine_full\` -> \`flush_class_internal\` (dealloc_own_base.rs / alloc_core_small_magazine.rs:${SRC[FOCUS[5]].l}) | none: measured, inlining unsupported | flush ${flush.ins} insns at grow64 ${f2(c5.calleeIr / c5.calleeCalls)} Ir/call; grow64 ${fmt(c5.calls)} calls, removable bound ${fmt(c5.saved)} Ir (${pct(c5.saved, gTot)}; \`${c5.text}\` @ 0x${c5.site.toString(16)}: true call, bound = 1 call + 1 ret + ${f2(c5.framePerCall)} frame Ir/call; EDGE frame term = ${fmt(c5.calls)} edge calls x 14 = ${fmt(c5.calls * 14)} Ir; ALL-entries frame term = ${fmt(c5.calleeCalls)} flush entries x 14 = ${fmt(c5.calleeCalls * 14)} Ir (this 3,655,554 figure covers ALL flush entries, NOT the edge, and is not the candidate-7 numerator); edge Ir/op bound = 4,161,248 / 4,194,304 = ${f2(c5BoundTotal / gOps)} Ir/op); growmix flush ${f2(flMix.irPerOp)} Ir/op observed (owner 47.9 matches); per-scenario inline denominators: ${c7Sc} | grow64 ${f2(c5.saved / gOps)} Ir/op sibling decomposition (INFERRED there: 12.69 Ir/op lookup derived from instruction regions within flush's 47.94 Ir/op; one outer grouping ≈30 Ir, explicit partition, p253D; recycled_bases carries a 9-instruction zero-init per call per sibling 253D) is cited as sibling outcome and its lookup changes are NOT re-proposed here | high (flush is the protocol-heavy slow path) | PASS/FAIL (deterministic): flush_class gate rows must not regress; grow64 full->flush edge calls must remain 260,078 with edge bound 4,161,248 Ir (0.99 Ir/op, OBSERVED baseline) if the outline is unchanged; any change must not grow the edge bound; REQUESTED CI THRESHOLD where counterfactual unmeasured | none |`,
  `| 8 | \`recycled_bases\` zero-init removal inside \`flush_class_internal\` (alloc_core_small_magazine.rs:692-724; sibling P385/253D) | replace \`let mut recycled_bases: [*mut u8; RECYCLED_CAP] = [core::ptr::null_mut(); RECYCLED_CAP]\` (RECYCLED_CAP = 16) with a \`MaybeUninit\` array written before read | source invariant / memory-safety proof: the array is write-before-read on a prefix — slot i is written before \`recycled_n\` can exceed i (only \`recycled_bases[recycled_n] = candidate; recycled_n += 1\` at :723-724 writes), and the only read \`recycled_bases[..recycled_n].contains(&candidate)\` at :717 reads exactly the written prefix, so every read byte is initialized; the zero values themselves are never semantically read (they are overwritten before any read) — this is the unsafe-initialization proof a \`MaybeUninit\` version must carry (plus a Miri/test proof that \`recycled_n <= RECYCLED_CAP\` always holds, which the existing \`recycled_now && recycled_n < RECYCLED_CAP\` guard gives) | GROSS bound = 9 init instructions per flush_class_internal call, with the sibling 253D explicit definition: ${P253D_DEFS} (sibling-defined attribution, INFERRED there — not recomputed from P258 fn-level Ir); the nine zero-init instructions are identified in the P258 g1 objdump (block 0x62856 through 0x62885 inclusive, verified before printing): ${zeroInitRows}; per-scenario (OBSERVED flush calls): ${SCS.map((sc) => `${sc} ${fmt(flushCallsSc[sc])} calls x 9 = ${fmt(flushCallsSc[sc] * 9)} Ir gross`).join(', ')}; growmix ${fmt(growmixFlushSaved)} Ir gross = ${pct(growmixFlushSaved, rmix.totalIr)} = ${f2(growmixFlushSaved / rmix.ops)} Ir/op; the saved frame/reservation is NOT claimed and the effect is a GROSS zero-init estimate only (potential 0 if codegen already folds the memset); per-scenario inline denominators: ${c8Sc} | medium (unsafe initialization proof required: write-before-read prefix invariant above; any future read beyond \`..recycled_n\` breaks it) | flush/park tests plus a test asserting \`recycled_n <= RECYCLED_CAP\` and no read of an unwritten slot (Miri); deterministic CI criterion (REQUESTED ACCEPTANCE THRESHOLD, not a verified delta — the counterfactual codegen has not been measured): growmix Callgrind flush_class_internal exclusive cost drops by EXACTLY 9 Ir/call (currently ${f2(flMix.irPerCall)} Ir/call over ${fmt(flMix.calls)} calls); gate bench bound per focus flush calls: flush_class_internal is asserted ABSENT from all 132 supplied gate profiles (P258 copies of the p348 artifacts, packaged under docs/research/_artifacts/p258/), so the gate bound is 0 observed and the criterion lives on growmix. This is the ONE safe recommendation of this audit, PROTOTYPE DESIGN ONLY: it risks the memory-safety invariants documented in this row and NO local test is permitted here — verification is CI-only, namely the growmix Callgrind flush_class_internal exclusive cost must drop by EXACTLY 9 Ir/call if codegen confirms | -9 Ir per flush_class_internal call on flush-heavy scenarios (growmix; REQUESTED deterministic acceptance threshold, not a verified delta; gross estimate, model/estimate — no gate disassembly exists) |`,
  `| 9 | gate-only families (realloc_*, large_cache_*, aligned_churn_*, cold_alloc_free_*, dealloc_free_only_16b_n*, dealloc_own_thread_body_only_16b, dealloc_contains_base_probe_only_16b) | record deltas only; no per-call codegen recommendation possible | no gate-binary disassembly exists in the artifacts; every per-call estimate below is model/estimate with no evidence of the exact emitted code | see the gate block: base/head deltas are observed totals; no universal percentage maximum exists — the largest observed move is ${maxMove.bench} ${maxMove.row}: base ${fmt(maxMove.base)} Ir, head ${fmt(maxMove.head)} Ir, delta ${signed(maxMove.delta)} = ${pct(maxMove.delta, maxMove.base)} — exact table-computed metric (${fmt(maxMove.delta)}/${fmt(maxMove.base)} Ir); e.g. thin-LTO aligned_churn_640b_a128 base ${fmt(churnLto.base)}, head ${fmt(churnLto.head)}, delta ${signed(churnLto.delta)} = ${pct(churnLto.delta, churnLto.base)}. These are base-vs-head artifact deltas, NOT candidate regressions, and bound nothing | n/a | the 33 gate rows as recorded in the artifacts | none beyond the recorded deltas |`,
  `| 10 | harness edges \`main\`/\`burst\` -> \`alloc\`/\`free\`, dispatch wrappers | excluded: harness-owned ABI boundaries, listed once in the harness block | see edge-rank block; not allocator work | n/a | n/a | n/a | none |`,
].join('\n');

// ---- phase caveat: Ir/op equal/near-equal but wall time diverges ----
const wall = SCS.map((sc) => {
  const s = runs[`${sc}/sefer`]; const m = runs[`${sc}/mi`];
  return `| ${sc} | ${f2(s.irPerOp)} vs ${f2(m.irPerOp)} (${f2(s.irPerOp / m.irPerOp)}x) | ${f2(s.nsPerOp)} vs ${f2(m.nsPerOp)} (${f2(s.nsPerOp / m.nsPerOp)}x Callgrind-run stdout ns_per_op — NOT native wall-time) |`;
});
// Cited (not re-measured here): the P257 paired rotation wall-time report (independent sibling
// worktree report docs/perf/P257_OWN_SEGMENT_BANK.md, different binary and experiment) records for the
// phase scenario base/mi = 1.166 (95% CI 1.151-1.182) and head/mi = 1.193 (95% CI 1.145-1.244):
const P257_PHASE_BASE_MI = '1.166 (95% CI 1.151-1.182)';
const P257_PHASE_HEAD_MI = '1.193 (95% CI 1.145-1.244)';
assert(parseFloat(P257_PHASE_BASE_MI) > 1 && parseFloat(P257_PHASE_HEAD_MI) > 1, 'P257 cited phase ratios must be > 1 (both slower than mi)');
const phaseBlock = [
  'Per-scenario observed pairs (sefer vs mimalloc arm, from P258_cg_*/P258_ops_*). IMPORTANT: the ns/op column is the `ns_per_op` stdout timing of the CALLGRIND RUN (instrumented-run timing), NOT a native wall-time measurement:',
  '',
  '| scenario | Ir/op | Callgrind-run stdout ns_per_op (not wall-time) |',
  '|---|---|---|',
  ...wall,
  '',
  `Phase direction, stated exactly: in the Callgrind run the sefer arm shows 464.17 vs 596.25 ns/op = 0.78x (sefer/ns_per_op = 0.78 of mi, i.e. FASTER in the Callgrind-run stdout timing) — this is NOT wall-time evidence. The independent P257 paired rotation wall-time result (cited, not re-measured here; different binary and different experiment, docs/perf/P257_OWN_SEGMENT_BANK.md (tracked in main)) reports phase base/mi = ${P257_PHASE_BASE_MI} and head/mi = ${P257_PHASE_HEAD_MI}, i.e. BOTH base and head SLOWER than mi in paired wall time. That paired wall-time result is not reproduced by the Callgrind-run stdout timing above and must not be read as confirming it.`,
  '',
  'Interpretation: Callgrind Ir/op is equal or near-equal in scenarios where the Callgrind-run ns_per_op ratio still diverges (the often-quoted approximate 1.142x paired wall-time figure is a SUPPLIED SIBLING FINDING with provenance report 253E: it is the mean of five OTHER rotations in that report, NOT the phase rotation and NOT a P257 result; the 253E report is packaged at docs/research/253E_phase_wild_time_gap.md and cited locally, not recomputed here). P257 itself is NOT the source of 1.14x: the P257 paired report reports phase base/mi = ' + P257_PHASE_BASE_MI + ' and head/mi = ' + P257_PHASE_HEAD_MI + '. The instrumented Callgrind phase run 464.17 vs 596.25 ns/op = 0.78x is instrumented-run stdout timing, NOT native wall time.); the observed per-scenario Callgrind-run ns_per_op ratios above are computed directly from the recorded ops metadata of THIS experiment). Instruction-count data alone cannot explain such a gap: branch mispredictions, cache/TLB misses, page faults and frequency effects are invisible to the Ir event, and the ns_per_op of an instrumented run is not a wall-time result. P258 input package under docs/research/_artifacts/p258/ is local, not sibling. It lacks cycle/hardware-counter data. Suggested additional CI measurement (not run here): objdump of the gate/g1 binaries plus address-level Callgrind with `--dump-instr` and cycle/branch events, paired with wall-time and hardware-counter (cycles, instructions, branch-misses, cache-misses) sampling on the same binary; the cycle-event and counter data are currently unavailable and are cited as such.',
].join('\n');

// ---- limitations ----
const limitationsBlock = [
  '- Edge removable-Ir bounds are ESTIMATES: a `call` edge is charged 1 call + 1 ret, a `jmp`/conditional-branch edge 1 branch only (no ret), plus the callee dynamic frame Ir (push/pop/rsp Ir / total incoming calls, from the same scenario profile). The jmp/jcc bound assumes the branch is a true tail transfer into the callee (no separate return executed); site classification uses the supplied g1 objdump (full objdump not packaged; see docs/research/README.md manifest) of the same sha256-pinned binary and unresolvable sites are excluded from ranking.',
  '- Gate profiles (p348/cg) expose function-level costs only; no disassembly of the gate binaries exists in the artifacts, and thin-LTO inlines across source functions. Every per-callee inlining estimate tied to a gate bench is model/estimate; there is no evidence of the exact emitted gate code.',
  '- Harness costs are measured per arm; the arm-invariant subset matches bit-exactly (asserted), the dispatch wrappers differ by design. The bucket formerly labelled "allocator gap" is the NON-HARNESS, NON-RUNTIME SYMBOL-NAME RESIDUAL: it is NOT allocator-only. Its classification is a heuristic on symbol names in the same profile — the whole `g1_wild_judge::*` harness (which contains inlined allocator instructions, e.g. the lane hit block inside `a_dealloc`) is excluded, while `mi_*` symbols are placed in the runtime bucket even though mimalloc is the reference allocator. The residual therefore must not be read as a Sefer-vs-mimalloc allocator-only gap; the DIRECT total Ir/op comparison (both arms, whole run) is the honest cross-arm number. Buckets are exclusive and sum to the total (asserted per profile).',
  '- PR 361 is MERGED (merge commit bf205beb..., 2026-12-01T12:15Z per this session\'s gh pr view); the worktree HEAD bb4b2849 is pre-merge, so the supplied g1 binary does not contain the merged codegen. Lane-path "observed" disassembly figures describe the pre-merge binary; merged-codegen effects are model/estimate only.',
  '- g1 scenario Callgrind runs are single-repetition; the ns/op values are the Callgrind-run stdout `ns_per_op` timing from the same single runs (not native wall-time) and carry no repetition error bars.',
  '- P258 artifact status: raw files are packaged under `docs/research/_artifacts/p258/` except the full `P258_g1_objdump.gz` (omitted per the R34-24 >2 MiB rule; the manifest and excerpt are in `docs/research/README.md`); this script and report are in `docs/research/`. The raw source data was copied from the supplied p375/p348 artifacts. No prior P254 leafpool artifact was changed.',
  '- The excerpt carries the complete `flush_class_internal`, `lane_second_chance`, and `mi_free` symbol bodies needed for whole-symbol instruction statistics, plus all 90 report-cited instruction addresses including 0x68c82, 0x68caf, and 0x68fbe; clipped context and omitted bodies have explicit `TRUNCATED` markers and the full reproduction command.',
  '- The exact-content snapshot is an expected-body snapshot of the six non-recomputable full-dump blocks, not a computed result from the excerpt. Excerpt-only `--check` regenerates all other report blocks and the summary CSV, then checks the exact snapshot bodies; a SHA-256-matching `--objdump` enables full regeneration/checking.',
  '- The wall-vs-Ir divergence is unexplained by instruction data; the phase block records the required additional measurements. The P257 paired rotation wall-time result for phase (base/mi = ' + P257_PHASE_BASE_MI + ', head/mi = ' + P257_PHASE_HEAD_MI + ', cited) is a different binary/experiment and is not reproduced by the Callgrind-run ns_per_op. The often-quoted approximate 1.142x figure is a SUPPLIED SIBLING FINDING from report 253E (mean of five OTHER rotations there, not the phase rotation, not recomputed — report 253E is packaged locally at docs/research/253E_phase_wild_time_gap.md and is cited from that local report, not recomputed here) and is NOT from P257; the instrumented Callgrind phase run 464.17 vs 596.25 = 0.78x is NOT native wall time.',
  '- Owner figures cross-checked against siblings: p257 scan-design 14.549 (grow64) / 14.548 (grow1k) iterations/call is derivable from the sibling #257 listings (out384/audit-grow64.txt line 35 and audit-grow1k.txt line 185: per-address execution count at 0x5d14d / 131,072 grow64 calls = 14.549; / 8,192 grow1k calls = 14.548) and is cited, NOT re-measured here (listings not present in this worktree); it is NOT claimed impossible to derive; p253C 12.69 Ir/op lookup is INFERRED within flush\'s observed 47.94 Ir/op; p253D ≈30 Ir/outer grouping and the 9-instruction recycled_bases zero-init are explicit-partition sibling outcomes (INFERRED/cited, not recomputed from P258 fn-level Ir). Figures with no recorded source remain labelled claimed/hypothesis (mimalloc whole-symbol mi_free vs lane accept instruction counts are superseded by the lane-path block), never presented as observed.',
  '- Candidate 4/8 gate provenance: the supplied perf-gate profiles are packaged P258 copies of p348/cg runs that predate the PR361 merge, so lane_bank_chance (candidate 4) and flush_class_internal (candidate 8) are ASSERTED absent from all 132 profiles; candidate 4 is derived from the lane_second_chance base/head proxy and candidate 8 from per-scenario g1 flush calls, both explicitly labelled model/estimate, never observed gate codegen.',
  '- Limitations of this audit (per-candidate denominators, E7/E8): candidate 3 gate-side accepted lane hit counts are NOT derivable from the supplied gate profiles (function-level costs only, no per-address data) and are marked unavailable in every cand-detail candidate-3 row; the observed lane_second_chance gate Ir/calls are memo-miss/branch population and are NOT proxied as accepted hits. Candidates 1, 2, 5, 6, 7 carry per-scenario caller-edge/branch call counts from the six g1 profiles (all six exercised; no zero-call scenario), candidates 4 and 8 carry per-scenario whole-function flush/bank calls; candidate 2 multi-site promote edges are summed per site per scenario. Where a counterfactual codegen was not measured, thresholds are REQUESTED CI THRESHOLDS, not observed deltas.',
].join('\n');

// ---- GENERATED:wild-edges: wild scenario exact per-edge numerators, one row per edge ----
const wildEdgesBlock = [
  'Wild scenario (sefer arm) exact per-edge numerators, asserted individually (each edge uses its OWN `calls * (bound + frame)` estimate; never a blended numerator). Wrapper-merge model vs whole-call-edge model are shown side by side for the full_fast -> park edge; the wrapper merge claims ONLY the exact 1 jmp/call:',
  '',
  "| wild edge | kind | recorded calls (each edge's own numerator) | whole-call-edge bound Ir/dyncall (ESTIMATE, incl. callee frame) | whole-call-edge bound Ir total | wrapper-merge exact saving (1 jmp/call, frame NOT claimed) |",
  '|---|---|---:|---:|---:|---:|',
  `| \`free_magazine_full_fast\` -> \`free_magazine_park\` | jmp | ${fmt(wildFFP.calls)} | ${f2(wildFFP.perCall)} | ${fmt(wildFFP.saved)} | ${fmt(wildWrapperMergeIr)} Ir exact (= calls; 11-call-edge figure is the separate whole-edge ESTIMATE, not claimed) |`,
  `| \`free_magazine_park\` -> \`free_magazine_full\` | jmp | ${fmt(wildPF.calls)} | ${f2(wildPF.perCall)} | ${fmt(wildPF.saved)} | n/a (no wrapper-merge candidate for this edge) |`,
  `| \`free_magazine_full\` -> \`${shortFn(FOCUS[5])}\` | call | ${fmt(wildFFlush.calls)} (two sites: ${wildFFlush.sites}) | ${f2(2 + wildFFlush.framePerCall)} | ${fmt(wildFlushEdgeBound)} | n/a (real call; upper bound INCLUDES the callee frame and is not a guarantee the compiler removes it) |`,
  '',
  `Wrapper-merge total for the full_fast -> park edge in wild: ${fmt(wildWrapperMergeIr)} Ir exact = ${pct(wildWrapperMergeIr, runs['wild/sefer'].totalIr)} = ${f2(wildWrapperMergeIr / runs['wild/sefer'].ops)} Ir/op. The 11 = jump + callee frame bound is an ESTIMATE for the whole-call-edge inlining model only.`,
].join('\n');

// ---- GENERATED:lane-path: instruction-by-instruction same-path comparison (wild scenario) ----
// Sefer lane fast hit is INLINED in <g1_wild_judge::enabled::a_dealloc> at 0x4c2a4..0x4c34b;
// mimalloc's corresponding local free-queue hit is the head of mi_free at 0xb05a0..0xb05ee.
// This is a same-branch-path comparison, NOT a whole-symbol comparison (mi_free is 66 static
// instructions incl. padding; the standalone lane_second_chance body at 0x6c770 with its 62/53
// counts and its fallback/cold branches is deliberately NOT used here).
const SEFER_WIN = { lo: 0x4c2a4, hi: 0x4c34b };
const MI_WIN = { lo: 0xb05a0, hi: 0xb05ee };
const ADDRS = [...asm.keys()].sort((a, b) => a - b);
const addrIdx = new Map(ADDRS.map((a, i) => [a, i]));
const pathRows = (win, arm, fnSuffix) => {
  const r = runs[`wild/${arm}`];
  const start = asm.get(win.lo);
  assert(start, `0x${win.lo.toString(16)} not in disassembly`);
  assert(start.fn.endsWith(fnSuffix), `0x${win.lo.toString(16)} is in ${start.fn}, expected suffix ${fnSuffix}`);
  const cost = [...r.g.cost.entries()].find(([k]) => k.endsWith(fnSuffix));
  assert(cost, `no callgrind fn cost for ${fnSuffix} in wild/${arm}`);
  const rows = [];
  for (let i = addrIdx.get(win.lo); i <= addrIdx.get(win.hi); i++) {
    const a = ADDRS[i];
    const info = asm.get(a);
    assert(info && info.fn === start.fn, `address 0x${a.toString(16)} leaves ${start.fn} inside the window`);
    const ir = cost[1].get(a) ?? 0;
    assert(ir > 0, `0x${a.toString(16)} has zero dynamic Ir in wild/${arm} — window not fully executed`);
    const size = (i + 1 < ADDRS.length ? ADDRS[i + 1] : a + 1) - a;
    rows.push({ a, size, text: info.text, ir });
  }
  assert(rows.length === [...new Set(rows.map((x) => x.a))].length, 'duplicate addresses in window');
  return rows;
};
const seferPath = pathRows(SEFER_WIN, 'sefer', 'g1_wild_judge::enabled::a_dealloc');
const miPath = pathRows(MI_WIN, 'mi', 'mi_free');
// Static counts (exact objdump windows, terminal instruction included).
assert(seferPath.length === 37, `sefer lane window has ${seferPath.length} static instructions, expected 37`);
assert(miPath.length === 21, `mi_free local-hit window has ${miPath.length} static instructions, expected 21`);
// Dynamic hit counts derived from per-instruction Ir plateaus (each instruction = 1 Ir per execution).
const seferHit = seferPath[seferPath.length - 1].ir; // accepted straight-line tail executes once per accepted call
// Ir tiers: population plateaus (entry-level callers > memo hits > cap-pass > accepted tail).
const tiers = [...new Set(seferPath.map((x) => x.ir))].sort((a, b) => b - a);
assert(tiers.length === 4, `sefer window has ${tiers.length} Ir tiers, expected 4 (entry, memo-hit, cap-pass, accepted tail)`);
assert(seferPath[29].a === 0x4c332 && seferPath[32].ir === seferHit, 'accept-tail Ir plateau mismatch');
assert(seferPath.slice(29).every((x) => x.ir === seferHit), 'accept-tail rows are not all at the accepted-call tier');
assert(tiers[0] === 349672 && tiers[1] === 349294 && tiers[2] === 127202 && tiers[3] === 121055, `unexpected sefer Ir tiers ${tiers.join(',')}`);
const miHit = miPath[miPath.length - 1].ir; // mi_free ret executes once per returned free
const miTiers = [...new Set(miPath.map((x) => x.ir))].sort((a, b) => b - a);
assert(miPath.slice(15, 20).every((x) => x.ir === 349416) && miHit === 349335, 'mi free-list push rows are not at a single plateau');
assert(miTiers[0] === 349699 && miTiers[1] === 349698 && miTiers[2] === 349416 && miTiers[3] === 349335, `unexpected mi_free Ir tiers ${miTiers.join(',')}`);
// Branch-taken counts = Ir drop between the branch and the next instruction on the linear path.
const branchTaken = (rows, site) => {
  const i = rows.findIndex((x) => x.a === site);
  assert(i >= 0 && i + 1 < rows.length, `branch 0x${site.toString(16)} not inside the linear window`);
  return rows[i].ir - rows[i + 1].ir;
};
const seferBranches = [
  { site: 0x4c2b3, name: 'jb 4c36c (FIRST jb of the lane path: TLS heap pointer vs sentinel threshold — cmp $0x2 then jb, real p.addr() > 1 => Own; src/global/tls_heap.rs:378-393; NOT a class check)' },
  { site: 0x4c2c4, name: 'jae 4c35e (off >= granule bound -> lane_miss)' },
  { site: 0x4c2da, name: 'jne 4c37a (memo root mismatch -> lane_second_chance)' },
  { site: 0x4c2fd, name: 'jb 4c35e (off < LANE_PS[kind] -> lane_miss)' },
  { site: 0x4c330, name: 'jae 4c388 (cnt >= FREE_PARK_CAP -> free_magazine_full_fast)' },
];
const miBranches = [
  { site: 0xb05cc, name: 'je b05ee (page-map entry null)' },
  { site: 0xb05da, name: 'jne b0600 (page->heap != thread-local)' },
  { site: 0xb05ec, name: 'je b05f0 (queue count hit 0 -> retire path)' },
];
const takenOf = (rows, list) => list.map((b) => ({ ...b, taken: branchTaken(rows, b.site) }));
const seferTaken = takenOf(seferPath, seferBranches);
const miTaken = takenOf(miPath, miBranches);
// Cross-checks against independently recorded callgrind call edges (sefer arm).
const edgeCallsTo = (calleeSuf, sc = 'wild') => {
  const r = runs[`${sc}/sefer`];
  let n = 0;
  for (const [k, c] of r.g.edges) if (k.split('\t')[2].endsWith(calleeSuf)) n += c;
  return n;
};
assert(edgeCallsTo('dealloc_fast::lane_second_chance') === seferTaken[2].taken, `lane_second_chance divergence ${edgeCallsTo('dealloc_fast::lane_second_chance')} != memo-jne taken ${seferTaken[2].taken}`);
assert(edgeCallsTo('dealloc_fast::lane_miss') === seferTaken[1].taken, `lane_miss calls != jae taken`);
// LANE_PS vs FREE_PARK_CAP instruction identification (asserted against the exact opcodes).
const findAsm = (rows, a, expect) => { const r = rows.find((x) => x.a === a); assert(r && r.text.startsWith(expect), `0x${a.toString(16)}: expected "${expect}...", found "${r ? r.text : '?'}"`); return r; };
const kindByte = findAsm(seferPath, 0x4c2ed, 'movzbl'); // LANE_PS kind-byte feed (NOT a table access itself)
const lpLoad = findAsm(seferPath, 0x4c2f2, 'mov');    // LANE_PS table address: GOT-style dynamic-slot pointer LOAD
const lpCmp = findAsm(seferPath, 0x4c2f9, 'cmp');     // LANE_PS bound: indexed x8 qword compare
const lpBr = findAsm(seferPath, 0x4c2fd, 'jb');       // LANE_PS branch
const stateLea = findAsm(seferPath, 0x4c303, 'lea');  // state/class transform LEA (WHITESPACE_MAP-adjacent; NOT the FREE_PARK_CAP access)
const stateLd = findAsm(seferPath, 0x4c30a, 'movzbl'); // state/class transform byte load (NOT the FREE_PARK_CAP access)
const classCnt = findAsm(seferPath, 0x4c31c, 'movzbl'); // per-class count load (NOT the FREE_PARK_CAP access)
const capLea = findAsm(seferPath, 0x4c325, 'lea');    // FREE_PARK_CAP anonymous-rodata base: PC-relative LEA
const capCmp = findAsm(seferPath, 0x4c32c, 'cmp');    // FREE_PARK_CAP indexed byte-memory compare
const capBr = findAsm(seferPath, 0x4c330, 'jae');     // FREE_PARK_CAP branch
const capBrRow = seferTaken.find((b) => b.site === 0x4c330);
assert(capBrRow && capBrRow.taken === 6147, `FREE_PARK_CAP branch 0x4c330 taken ${capBrRow ? capBrRow.taken : '?'}, expected 6,147 in wild`);
assert(seferTaken.find((b) => b.site === 0x4c2fd).taken === 0, 'LANE_PS branch 0x4c2fd must be not-taken on every accepted hit');
// Window hygiene: no int3 padding and no other symbol inside either asserted window.
assert(seferPath.every((x) => !/^int3/.test(x.text)) && miPath.every((x) => !/^int3/.test(x.text)), 'int3 padding inside a path window');
assert(/0x705d7\(%rip\)/.test(lpLoad.text) && /<.*_DYNAMIC/.test(lpLoad.text), `LANE_PS base load is not a rip-relative dynamic-slot load: ${lpLoad.text}`);
assert(/\(%r10,%r9,8\)/.test(lpCmp.text), `LANE_PS compare is not base-indexed x8: ${lpCmp.text}`);
assert(/^jb/.test(lpBr.text), `LANE_PS branch expected at 0x4c2fd: ${lpBr.text}`);
assert(/-0x363e4\(%rip\)/.test(capLea.text) && /WHITESPACE_MAP/.test(capLea.text) && !/_DYNAMIC/.test(capLea.text), `FREE_PARK_CAP base is not the anonymous-rodata PC-relative LEA at 0x4c325: ${capLea.text}`);
assert(/\(%rdx,%r9,1\),%dil/.test(capCmp.text), `FREE_PARK_CAP compare is not the indexed byte compare at 0x4c32c: ${capCmp.text}`);
assert(/^jae/.test(capBr.text), `FREE_PARK_CAP branch expected at 0x4c330: ${capBr.text}`);
assert(/WHITESPACE_MAP/.test(stateLea.text) && /-0x3a2ef\(%rip\)/.test(stateLea.text), `0x4c303 must be the state/class transform LEA: ${stateLea.text}`);
assert(/\(%rdi,%rdx,1\),%edx/.test(stateLd.text), `0x4c30a must be the state/class transform byte load: ${stateLd.text}`);
assert(/0x5e8\(%rcx,%r8,1\)/.test(classCnt.text), `0x4c31c must be the per-class count load: ${classCnt.text}`);
const laneSrcPsUse = srcOf('LANE_PS_USE');
const laneSrcCapUse = srcOf('FREE_PARK_CAP_USE');
const pathLine = (label, rows, hits, popNote) => `${label}: ${rows.length} static instructions in [0x${rows[0].a.toString(16)}, 0x${rows[rows.length - 1].a.toString(16)}] (terminal instruction included), straight-line accepted/return path executes all ${rows.length} of them once per hit call => ${rows.length} Ir per hit call (conditional branches execute even when not taken; the not-taken transfers cost 0). Denominator = one hit call, i.e. one execution of this selected path; the two arms' hit counts below are DISTINCT aggregate populations (different arm, different event sets) and must NOT be equated or summed. ${fmt(hits)} ${popNote}.`;
const lanePathBlock = [
  'Instruction-by-instruction SAME-PATH comparison (wild scenario, sefer arm vs mimalloc arm). Path identity (explicit static control-flow path; per-call conditions inferred from Ir plateaus and callgrind call records, not independently observed per call): pointer is a valid local own-segment pointer, class small, owner memo root matches, offset at or above the LANE_PS bound (the source rejects off < LANE_PS[kind]), FREE-state tag expected to pass, magazine below FREE_PARK_CAP; on the mimalloc side the page map resolves a local page, page->heap equals the thread, and the local free-list queue is non-empty and non-retiring.',
  '',
  pathLine('Sefer lane fast hit (inlined in `g1_wild_judge::enabled::a_dealloc`)', seferPath, seferHit, 'accepted lane hit events in the wild sefer arm (sefer arm population)'),
  '',
  '| # | address | size | instruction | dynamic Ir (wild) | role on the accepted path |',
  '|---|---|---:|---|---:|---|',
  ...seferPath.map((x, i) => `| ${i + 1} | \`0x${x.a.toString(16)}\` | ${x.size} | \`${x.text}\` | ${fmt(x.ir)} | ${i >= 29 ? 'accept tail (free-list push, executes once per accepted call)' : ''} |`),
  '',
  `Branch transfers on the Sefer window and how often each was TAKEN in wild (derived as the Ir drop to the next linear instruction; cross-asserted against the callgrind call edges): ${seferTaken.map((b) => '0x' + b.site.toString(16) + ' `' + b.name + '` taken ' + fmt(b.taken)).join('; ')}. Not-taken on every accepted hit: all five.`,
  '',
  pathLine('mimalloc `mi_free` local free-queue hit (head of the symbol)', miPath, miHit, 'local-hit return events in the wild mimalloc arm (mi arm population — a different aggregate population from the sefer arm)'),
  '',
  '| # | address | size | instruction | dynamic Ir (wild) | role on the hit path |',
  '|---|---|---:|---|---:|---|',
  ...miPath.map((x, i) => `| ${i + 1} | \`0x${x.a.toString(16)}\` | ${x.size} | \`${x.text}\` | ${fmt(x.ir)} | ${i >= 15 ? 'local free-list push (executes once per returned hit call)' : ''} |`),
  '',
  `Branch transfers on the mi_free window and how often each was TAKEN in wild: ${miTaken.map((b) => '0x' + b.site.toString(16) + ' `' + b.name + '` taken ' + fmt(b.taken)).join('; ')}. On the overwhelmingly common hit all three are not-taken.`,
  '',
  `Same-path arithmetic (STATIC CONTROL-FLOW PATH counts confirmed by exact disassembly windows and per-instruction Callgrind costs over aggregate profiles — NOT a single traced call): Sefer accepted lane hit = ${seferPath.length} static / ${seferPath.length} executed instructions per hit call; mimalloc local hit = ${miPath.length} static / ${miPath.length} executed per hit call; difference ${signed(seferPath.length - miPath.length)} instructions per free on this path (${pct(seferPath.length - miPath.length, miPath.length, 'instrs')}). The 37-vs-21 figures are counts for the LISTED WINDOWS / STATIC CONTROL-FLOW PATHS ONLY — they are NOT complete instruction attribution of either allocator, of lane_second_chance/lane_bank_chance as symbols, or of mi_free as a symbol. Only instructions per path are compared — never per-event totals across the two distinct populations (${fmt(seferHit)} sefer accepted hits vs ${fmt(miHit)} mi local-hit returns). This is a like-for-like LOCAL free/hit path comparison by shape only: the two paths do NOT carry equivalent correctness guarantees (different allocators, different invariants), and the per-call path conditions listed above are assumptions qualified in the interpretation limits. NOT like-for-like whole symbols: \`mi_free\` whole-symbol is ${miFree.ins} static instructions (${miFree.insNoPad} non-pad) and the standalone \`lane_second_chance\` body at 0x6c770 (${lane2.ins}/${lane2.insNoPad}) contains fallback/jump/cold branches that are NOT part of this hit path.`,
  '',
  `LANE_PS vs FREE_PARK_CAP, per instruction (source ${laneSrcPsUse} and ${laneSrcCapUse}, lines asserted at generation time). Source semantics (dealloc_fast.rs:46-56, asserted): the accepted offset must satisfy off >= LANE_PS[kind] — the source REJECTS off < LANE_PS[kind] (lane_miss), so the 0x4c2fd jb not-taken case IS the accepted case. The first jb of the lane path (0x4c2b3) is the TLS heap pointer vs sentinel threshold (src/global/tls_heap.rs:378-393), not a class check. LANE_PS = kind feed + pointer load + indexed compare + branch = 4 instructions per accepted path execution, of which 2 are table-specific (pointer load + indexed compare): \`${kindByte.text}\` (kind byte, 0x4c2ed), \`${lpLoad.text}\` (GOT-style dynamic-slot pointer load, 0x4c2f2), \`${lpCmp.text}\` (indexed x8 qword compare, 0x4c2f9), \`${lpBr.text}\` (branch, 0x4c2fd, not taken on every accepted hit). FREE_PARK_CAP = 3 cap-related instructions per accepted path execution, of which two are table access and branch: \`${capLea.text}\` (anonymous-rodata PC-relative LEA, 0x4c325), \`${capCmp.text}\` (indexed byte-memory compare, 0x4c32c), \`${capBr.text}\` (cap branch, 0x4c330, taken ${fmt(capBrRow.taken)} times in wild). Explicitly NOT the FREE_PARK_CAP access: \`${stateLea.text}\` (0x4c303) and \`${stateLd.text}\` (0x4c30a) are other state/class transform loads, and \`${classCnt.text}\` (0x4c31c) is the per-class count load — none of these touch the cap byte, and a 6-instruction cap claim is wrong. Indirection shape: the LANE_PS array is addressed via a dynamic (GOT-style) slot load + indexed qword compare; FREE_PARK_CAP is an anonymous-rodata PC-relative LEA + indexed cmpb with NO GOT.`,
  '',
  'Interpretation limits: this is an EXPLICIT CONTROL-FLOW PATH, not a separately proven one-run trace — per-instruction Callgrind evidence exists (per-address Ir in the wild profiles), but the path selector (which conditions hold on a given call) is proven only in aggregate, from Ir plateaus and the asserted callgrind call records. Evidence comes from the P258 raw gzip and the packaged cited-symbol excerpt (both from the same sha256-pinned binary) only; no binary was run for this report.',
].join('\n');

const BLOCKS = {
  identity: `g1 binary sha256: \`${SHA}\`; objdump instructions joined: ${fmt(asm.size)}; objdump lines parsed: ${fmt(OBJ_LINES.length)}; scenarios: ${SCS.join(', ')}; gate profiles: ${GATE.length} benches x {base,head} x {lto,nolto} = 132 (iai-callgrind, Ir = first summary event, 9 events per profile asserted, per-profile cost sum == summary asserted); families: ${FAM_COUNTS}.`,
  scenario: scenarioBlock,
  harness: (() => {
    const rows = [...harnessFn].map(([fn, e]) => `| \`${shortFn(fn)}\` | ${fmt(e.sefer)} | ${fmt(e.mi)} | ${e.sefer === e.mi ? 'identical' : spct(e.mi - e.sefer, e.sefer)} |`);
    const inv = [...HARNESS_INVARIANT].reduce((a, f) => a + harnessFn.get(f).sefer, 0);
    const disp = (arm) => [...HARNESS_DISPATCH].reduce((a, f) => a + harnessFn.get(f)[arm], 0);
    return 'Every `g1_wild_judge::*` harness function, listed once, summed over all six scenarios (exclusive Ir). These are excluded from the non-harness non-runtime symbol-name residual; the arm-invariant subset is asserted bit-identical between arms.\n\n'
      + '| harness function | sefer arm Ir | mimalloc arm Ir | arm delta |\n|---|---:|---:|---|\n' + rows.join('\n')
      + `\n\nArm-invariant subset total: ${fmt(inv)} Ir. Dispatch wrappers (excluded per arm): sefer ${fmt(disp('sefer'))} Ir, mi ${fmt(disp('mi'))} Ir (${pct(disp('mi') - disp('sefer'), disp('sefer'))}) — the mimalloc arm dispatches into mimalloc, so these wrappers carry arm-specific exclusive Ir by design.`;
  })(),
  gate: gateBlock,
  'edge-rank': edgeRankBlock,
  'wild-edges': wildEdgesBlock,
  'lane-path': lanePathBlock,
  candidates: candidateBlock,
  'cand-detail': candDetailBlock,
  verify: verifyBlock,
  phase: phaseBlock,
  limitations: limitationsBlock,
};
validateMarkers(mdNow);
// ---- hard marker-pair validation over the report as stored in this worktree ----
// Every GENERATED open marker has exactly one close; no unknown/unregistered names; pairs are matched
// and correctly ordered; content after the opening newline before the close is non-empty. --check also
// fails on any pair missing, empty, duplicated, malformed, or stale.
function validateMarkers(md, requireAllBlocks = true, registeredNames = Object.keys(BLOCKS)) {
  const names = new Set(registeredNames);
  const opens = [...md.matchAll(/<!-- GENERATED:([a-z0-9-]+) -->/g)];
  const closes = [...md.matchAll(/<!-- \/GENERATED:([a-z0-9-]+) -->/g)];
  const seq = [...md.matchAll(/<!-- \/?GENERATED:([a-z0-9-]+) -->/g)].map((m) => ({ name: m[1], close: m[0].startsWith('<!-- /') }));
  assert(seq.length % 2 === 0, `odd number (${seq.length}) of GENERATED markers`);
  for (let i = 0; i < seq.length; i += 2) {
    const o = seq[i]; const c = seq[i + 1];
    assert(!o.close, `close marker before its open for GENERATED:${o.name}`);
    assert(c.close, `open GENERATED:${o.name} is not followed by a close marker`);
    assert(o.name === c.name, `marker pair mismatch: open GENERATED:${o.name} closed by GENERATED:${c.name}`);
    assert(names.has(o.name), `unknown/unregistered GENERATED block "${o.name}" (registered: ${[...names].join(', ')})`);
  }
  const seen = new Map();
  for (const m of opens) seen.set(m[1], (seen.get(m[1]) ?? 0) + 1);
  for (const [n, k] of seen) assert(k === 1, `GENERATED:${n} appears ${k} times, expected exactly 1`);
  if (requireAllBlocks) for (const n of names) assert(seen.get(n) === 1, `report is missing the GENERATED:${n} markers`);
  assert(opens.length === closes.length, 'GENERATED marker open/close counts differ');
  for (let i = 0; i < opens.length; i++) {
    // body = content after the opening marker's newline, up to the close marker; must be non-empty
    const body = md.slice(opens[i].index + opens[i][0].length + 1, closes[i].index);
    assert(body.trim().length > 0, `GENERATED:${opens[i][1]} block body is empty`);
  }
}
function render(md, blocks = BLOCKS) {
  for (const [name, body] of Object.entries(blocks)) {
    // assert the generated SOURCE block body BEFORE render appends any newline to it
    assert(body != null && body.trim().length > 0, `GENERATED:${name} block body is empty`);
    const re = new RegExp(`(<!-- GENERATED:${name} -->\\n)[\\s\\S]*?(<!-- /GENERATED:${name} -->)`);
    assert(re.test(md), `report is missing the GENERATED:${name} markers`);
    md = md.replace(re, (_, a, c) => `${a}${body}\n${c}`);
  }
  return md;
}
function selfTestMarkers() {
  const fixture = (body) => `<!-- GENERATED:identity -->\n${body}\n<!-- /GENERATED:identity -->`;
  let emptyThrew = null;
  try { validateMarkers(fixture(''), false, ['identity']); emptyThrew = false; } catch { emptyThrew = true; }
  assert(emptyThrew === true, 'self-test: validator ACCEPTED an empty generated block body (must reject)');
  validateMarkers(fixture('non-empty fixture body'), false, ['identity']);
  // Same fixture through render(): the registered blank body must be rejected BEFORE render
  // appends the newline; the non-empty body must render through unchanged.
  let renderBlankThrew = null;
  try { render(fixture('old'), { identity: '' }); renderBlankThrew = false; } catch { renderBlankThrew = true; }
  assert(renderBlankThrew === true, 'self-test: render ACCEPTED a registered blank block body (must reject before appending the newline)');
  const rendered = render(fixture('old'), { identity: 'non-empty fixture body' });
  assert(rendered === fixture('non-empty fixture body'), 'self-test: render mangled a non-empty fixture body');
  console.log('p258_inline_audit_report: --self-test-markers ok (empty body rejected by validator and by render before newline append, non-empty body accepted)');
}
const expectedFullBlocks = () => {
  if (!existsSync(OMITTED_SNAPSHOT)) return null;
  const snapshot = JSON.parse(readFileSync(OMITTED_SNAPSHOT, 'utf8'));
  assert(snapshot.objdump_sha256 === EXPECTED_OBJDUMP_SHA256, 'omitted-block snapshot objdump digest mismatch');
  assert(snapshot.blocks && typeof snapshot.blocks === 'object', 'omitted-block snapshot is missing blocks');
  for (const name of OMITTED_BLOCKS) assert(typeof snapshot.blocks[name] === 'string' && snapshot.blocks[name].trim(),
    `omitted-block snapshot is missing ${name}`);
  assert(Object.keys(snapshot.blocks).length === OMITTED_BLOCKS.length,
    'omitted-block snapshot has unexpected block names');
  return snapshot.blocks;
};
const blocksToRender = FULL_DUMP ? BLOCKS : Object.fromEntries(
  Object.entries(BLOCKS).filter(([name]) => !OMITTED_BLOCKS.includes(name)));
const mdNew = render(mdNow, blocksToRender);
for (const m of mdNew.matchAll(/<!-- GENERATED:([a-z0-9-]+) -->\n([\s\S]*?)<!-- \/GENERATED:\1 -->/g)) {
  assert(m[2].length > 0, `GENERATED:${m[1]} block content is empty`);
}
if (!FULL_DUMP) {
  const expected = expectedFullBlocks();
  assert(expected, 'Cannot validate omitted full-dump blocks without the committed snapshot.');
  for (const name of OMITTED_BLOCKS) {
    const re = new RegExp(`<!-- GENERATED:${name} -->\\n([\\s\\S]*?)<!-- /GENERATED:${name} -->`);
    const match = re.exec(mdNow);
    assert(match && match[1].replace(/\n$/, '') === expected[name],
      `GENERATED:${name} does not exactly match the committed omitted-block snapshot`);
  }
}
const csvCell = (value) => {
  const s = String(value ?? 'unknown');
  return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
};
const csv = (rows) => rows.map((row) => row.map(csvCell).join(',')).join('\n') + '\n';
const summaryRows = [[
  'record_type', 'evidence_id', 'scenario', 'arm', 'profile', 'bench', 'commit_sha',
  'active_features', 'cpu_os', 'binary_sha256', 'sample_count', 'ops', 'total_ir',
  'callgrind_stdout_ns_per_op', 'base_ir', 'head_ir', 'delta_ir',
  'metric_name', 'metric_value', 'metric_unit', 'metric_status', 'metric_basis',
]];
for (const sc of SCS) for (const arm of ARMS) {
  const r = runs[`${sc}/${arm}`];
  summaryRows.push(['g1_callgrind', 'P258', sc, arm, 'scenario', '', 'unknown', 'unknown', 'unknown', SHA,
    '1', r.ops, r.totalIr, r.nsPerOp, '', '', '', '', '', '', '', '']);
}
for (const row of GATE_ROWS) for (const bench of GATE) {
  const b = gate[`${row}/base/${bench}`].total; const h = gate[`${row}/head/${bench}`].total;
  summaryRows.push(['perf_gate_callgrind', 'P258', '', '', row, bench, 'unknown', 'unknown', 'unknown',
    'unknown', '1 per base/head profile', '', '', '', b, h, h - b, '', '', '', '', '']);
}
const reportMetric = (name, value, unit, status, basis, fields = {}) => summaryRows.push([
  'derived_report_metric', 'P258', fields.scenario ?? '', fields.arm ?? '', fields.profile ?? '',
  fields.bench ?? '', 'unknown', 'unknown', 'unknown', fields.binarySha ?? 'unknown',
  fields.sampleCount ?? '1', fields.ops ?? '', fields.totalIr ?? '', '', fields.baseIr ?? '',
  fields.headIr ?? '', fields.deltaIr ?? '', name, value, unit, status, basis,
]);
reportMetric('largest_g1_removable_edge_bound', c5BoundTotal, 'Ir', 'model_upper_bound',
  'candidate 7: grow64 free_magazine_full -> flush_class_internal; true call edge plus g1-template frame estimate',
  { scenario: 'grow64', arm: 'sefer', profile: 'g1', bench: 'candidate7_full_to_flush', ops: gOps, totalIr: c5BoundTotal });
reportMetric('largest_g1_removable_edge_bound_per_op', c5BoundTotal / gOps, 'Ir/op', 'model_upper_bound',
  'same candidate 7 numerator divided by observed grow64 ops; report rounds this to 0.99 Ir/op',
  { scenario: 'grow64', arm: 'sefer', profile: 'g1', bench: 'candidate7_full_to_flush', ops: gOps, totalIr: c5BoundTotal });
reportMetric('candidate8_growmix_flush_baseline', flMix.irPerCall, 'Ir/call', 'observed_baseline',
  'growmix flush_class_internal exclusive Ir divided by recorded dynamic calls',
  { scenario: 'growmix', arm: 'sefer', profile: 'g1', bench: 'candidate8_recycled_bases' });
reportMetric('candidate8_growmix_flush_acceptance_threshold', flMix.irPerCall - 9, 'Ir/call', 'requested_threshold_not_measured',
  'observed baseline minus exactly 9 gross zero-init Ir/call; counterfactual codegen not measured',
  { scenario: 'growmix', arm: 'sefer', profile: 'g1', bench: 'candidate8_recycled_bases' });
reportMetric('largest_observed_gate_delta', maxMove.delta, 'Ir', 'observed_base_head_delta',
  `${maxMove.bench} ${maxMove.row}: base ${maxMove.base} Ir, head ${maxMove.head} Ir`,
  { profile: maxMove.row, bench: maxMove.bench, baseIr: maxMove.base, headIr: maxMove.head, deltaIr: maxMove.delta, binarySha: 'unknown' });
reportMetric('largest_observed_gate_delta_percent', 100 * maxMove.delta / maxMove.base, '%', 'observed_base_head_delta',
  `same measured aggregate base/head profiles; not attributable to a candidate`,
  { profile: maxMove.row, bench: maxMove.bench, baseIr: maxMove.base, headIr: maxMove.head, deltaIr: maxMove.delta, binarySha: 'unknown' });
reportMetric('wild_full_fast_to_park_calls', wildFFP.calls, 'calls', 'observed_edge_numerator',
  'wild sefer arm; exact callgrind edge count; wrapper-merge exact saving equals this count in Ir',
  { scenario: 'wild', arm: 'sefer', profile: 'g1_callgrind', bench: 'free_magazine_full_fast_to_park' });
reportMetric('wild_park_to_full_calls', wildPF.calls, 'calls', 'observed_edge_numerator',
  'wild sefer arm; exact callgrind edge count',
  { scenario: 'wild', arm: 'sefer', profile: 'g1_callgrind', bench: 'free_magazine_park_to_full' });
reportMetric('wild_full_to_flush_calls', wildFFlush.calls, 'calls', 'observed_edge_numerator',
  `wild sefer arm; exact sum across sites ${wildFFlush.sites}`,
  { scenario: 'wild', arm: 'sefer', profile: 'g1_callgrind', bench: 'free_magazine_full_to_flush' });
assert(summaryRows.slice(1).every((r) => r.length === summaryRows[0].length), 'summary CSV base rows have inconsistent field counts');
assert(summaryRows.slice(1).filter((r) => r[0] === 'derived_report_metric').length === SUMMARY_METRICS.length,
  'summary CSV derived metric count differs from SUMMARY_METRICS');
assert(summaryRows.slice(1).filter((r) => r[0] === 'derived_report_metric').map((r) => r[17]).join('|') === SUMMARY_METRICS.join('|'),
  'summary CSV derived report metrics are missing, duplicated, or reordered');
const summaryCsv = csv(summaryRows);
assert(Buffer.byteLength(summaryCsv, 'utf8') < 200 * 1024, 'summary CSV exceeds 200 KiB');

const summaryNow = existsSync(SUMMARY) ? crlf(readFileSync(SUMMARY, 'utf8')) : null;
if (CHECK) {
  assert(mdNow === mdNew, '254_inline_codegen_audit.md generated blocks are stale; run the script without --check');
  assert(summaryNow === summaryCsv, 'P258_INLINE_AUDIT_summary.csv is stale or missing; run the script without --check');
  console.log('p258_inline_audit_report: report and summary CSV ok');
} else {
  writeFileSync(REPORT, mdNew);
  writeFileSync(SUMMARY, summaryCsv);
  console.log('p258_inline_audit_report: wrote generated report blocks and P258_INLINE_AUDIT_summary.csv');
}
