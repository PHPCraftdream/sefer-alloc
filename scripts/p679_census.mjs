// scripts/p679_census.mjs — task #679 Linux VMA map-count census reconciler.
//
// Checked derivation of docs/perf/P679_LINUX_VMA_MAPCOUNT_PREREGISTERED.md
// ("Preregistered Linux census"): reads ROOT/POP-N-REP trees (POP = small |
// large1 | large16, N = 16 | 64 | 256, rep = 1..5), each holding
// baseline.maps, baseline.smaps, live.maps, live.smaps and record.tsv, and
// derives per-repetition net VMA counts:
//
//   T = union of raw target intervals (all reservations regardless of advice outcome; targets must
//       be pairwise disjoint and fresh — no baseline row may intersect them)
//   net = (# live rows intersecting T, each row once)
//       - (# distinct baseline rows fully absorbed into those rows)
//
// Fail closed: every repetition whose evidence is incomplete (status != ok,
// empty expected metadata values, non-ordinary route, overlapping or non-fresh
// targets, coverage gaps, absorption not fully attributable to counted rows,
// baseline rows not surviving in full outside T with matching permissions and
// backing, maps/smaps mismatch, or advice/flag mismatch) is reported invalid
// with its reason; nothing is silently dropped and no smaller N is
// substituted. Outcome contracts: a refused advice syscall keeps the requested
// advice range on record and does NOT disqualify the validly reserved target;
// a skipped advice outcome records kind "none" with 0 0 advice addresses and
// likewise keeps the reservation. Population verdict: "consistent" only if all five repetitions are valid at
// every N and the per-target MEDIAN is in [1.8, 2.2]; "divergent" if all
// valid but the median is outside the band; "incomplete" otherwise. No
// measured ceiling is inferred and no policy change is approved.
//
// CLI: node scripts/p679_census.mjs ROOT  ->  ROOT/summary.csv, ROOT/report.md
// Missing repetitions are incomplete evidence, not CLI errors. A missing
// ROOT exits 1; bad arguments exit 2.
//
// Node >= 20, ESM, zero dependencies. No cargo, no network.

import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

export const POPS = ['small', 'large1', 'large16'];
export const NS = [16, 64, 256];
export const REPS = [1, 2, 3, 4, 5];
export const BAND = [1.8, 2.2];
/** Required nonblank metadata for every successful repetition. */
export const EXPECTED_META_KEYS = [
  'revision', 'kernel', 'page_size', 'thp', 'advice_threshold', 'advice_budget', 'small_after_segments',
  'max_map_count', 'overcommit', 'commit_headroom', 'rlimit_as',
];

// ---------------------------------------------------------------- intervals

export function parseDecimal(s) {
  if (typeof s !== 'string' || !/^(0|[1-9][0-9]*)$/.test(s)) return null;
  return Number(s);
}

/** Merge a list of [start, end) half-open intervals into a sorted disjoint union. */
export function unionIntervals(list) {
  const sorted = list
    .filter(([a, b]) => Number.isFinite(a) && Number.isFinite(b) && a < b)
    .sort((x, y) => x[0] - y[0]);
  const out = [];
  for (const [a, b] of sorted) {
    const last = out[out.length - 1];
    if (last && a <= last[1]) last[1] = Math.max(last[1], b);
    else out.push([a, b]);
  }
  return out;
}

/** Intersect one interval with a sorted disjoint union: sub-intervals within it. */
export function intersectUnion([a, b], u) {
  const out = [];
  for (const [s, e] of u) {
    const lo = Math.max(a, s);
    const hi = Math.min(b, e);
    if (lo < hi) out.push([lo, hi]);
  }
  return out;
}

/** `iv` minus the sorted disjoint union `u`, as sub-intervals. */
export function subtractUnion([a, b], u) {
  let cur = a;
  const out = [];
  for (const [s, e] of u) {
    if (e <= cur) continue;
    if (s >= b) break;
    if (s > cur) out.push([cur, Math.min(s, b)]);
    cur = Math.max(cur, e);
    if (cur >= b) break;
  }
  if (cur < b) out.push([cur, b]);
  return out;
}

/** Is `iv` fully covered by the sorted disjoint union `u`? */
export function coveredBy([a, b], u) {
  return subtractUnion([a, b], u).length === 0;
}

// ------------------------------------------------------------------ parsing

const MAPS_RE = /^([0-9a-f]+)-([0-9a-f]+)\s+(\S{4})\s+(\S+)\s+(\S+)\s+(\S+)\s*(.*)$/;

export function parseMapsLine(line) {
  const m = MAPS_RE.exec(line);
  if (!m) return null;
  const start = parseInt(m[1], 16);
  const end = parseInt(m[2], 16);
  if (!(start < end)) return null;
  return {
    start, end,
    perms: m[3], offset: m[4], dev: m[5], inode: m[6], path: m[7].trim(),
  };
}

export function parseMaps(text, label) {
  const rows = [];
  for (const [i, line] of text.split(/\r?\n/).entries()) {
    if (line.trim() === '') continue;
    const row = parseMapsLine(line);
    if (!row) throw new Error(`${label}: unparseable maps line ${i + 1}`);
    rows.push(row);
  }
  return rows;
}

const backing = (r) => `${r.perms}|${r.dev}|${r.inode}|${r.path}`;

/** smaps: block headers look like maps rows; harvest each block's VmFlags. */
export function parseSmapsFlags(text, label) {
  const flags = [];
  let cur = null;
  for (const line of text.split(/\r?\n/)) {
    const head = MAPS_RE.exec(line);
    if (head) {
      const start = parseInt(head[1], 16);
      const end = parseInt(head[2], 16);
      if (!(start < end)) throw new Error(`${label}: bad smaps block header`);
      cur = { start, end, flags: new Set() };
      flags.push(cur);
      continue;
    }
    const vf = /^VmFlags:\s+(.*)$/.exec(line);
    if (vf && cur) for (const f of vf[1].split(/\s+/)) if (f) cur.flags.add(f);
  }
  return flags;
}

/**
 * record.tsv: `key TAB value...` lines. Target rows carry 9 value fields:
 * raw_start raw_end usable_start usable_end ordinary hg|nh|none
 * advice_start advice_end accepted|refused|skipped. Sidecar rows carry
 * start end. Decimal addresses.
 */
export function parseRecord(text, label) {
  const meta = new Map();
  const targets = [];
  const sidecars = [];
  for (const [i, line] of text.split(/\r?\n/).entries()) {
    if (line.trim() === '') continue;
    const f = line.split('\t');
    if (f.length < 2) throw new Error(`${label}: record line ${i + 1} is not key TAB value`);
    const key = f[0];
    if (key === 'target') {
      if (f.length !== 10) throw new Error(`${label}: record target line ${i + 1} needs 9 value fields`);
      const [rs, re, us, ue, ordinary, kind, as, ae, outcome] = f.slice(1);
      const num = (v, what) => {
        const n = parseDecimal(v);
        if (n === null) throw new Error(`${label}: target line ${i + 1} field ${what} is not a decimal address`);
        return n;
      };
      targets.push({
        line: i + 1,
        rawStart: num(rs, 'raw_start'), rawEnd: num(re, 'raw_end'),
        usableStart: num(us, 'usable_start'), usableEnd: num(ue, 'usable_end'),
        ordinary, kind,
        adviceStart: num(as, 'advice_start'), adviceEnd: num(ae, 'advice_end'),
        outcome,
      });
    } else if (key === 'sidecar') {
      if (f.length !== 3) throw new Error(`${label}: record sidecar line ${i + 1} needs 2 value fields`);
      const num = (v, what) => {
        const n = parseDecimal(v);
        if (n === null) throw new Error(`${label}: sidecar line ${i + 1} field ${what} is not a decimal address`);
        return n;
      };
      sidecars.push({ line: i + 1, start: num(f[1], 'start'), end: num(f[2], 'end') });
    } else {
      if (f.length !== 2) throw new Error(`${label}: record line ${i + 1} (${key}) must be single-value`);
      meta.set(key, f[1]);
    }
  }
  return { meta, targets, sidecars };
}

// ------------------------------------------------------------- per-rep math

const isZeroInterval = (a, b) => a === 0 && b === 0;

/** Validate one target row's internal contract. Returns a reason string or null. */
export function validateTarget(t) {
  if (!['hg', 'nh', 'none'].includes(t.kind)) return `advice kind "${t.kind}" unknown`;
  if (!['accepted', 'refused', 'skipped'].includes(t.outcome)) return `outcome "${t.outcome}" unknown`;
  if (t.ordinary !== '1') return `route not ordinary ("${t.ordinary}")`;
  if (t.outcome === 'skipped') {
    // Skipped advice: the reservation itself is recorded with kind "none";
    // the advice addresses are zero.
    if (t.kind !== 'none') return 'skipped advice must record kind "none"';
    if (!isZeroInterval(t.adviceStart, t.adviceEnd)) return 'skipped advice must carry 0 0 advice addresses';
    if (isZeroInterval(t.rawStart, t.rawEnd)) return 'skipped target must carry its reservation addresses';
  }
  if (!(t.rawStart < t.rawEnd)) return 'raw interval empty or reversed';
  if (!(t.usableStart < t.usableEnd)) return 'usable interval empty or reversed';
  if (!(t.rawStart <= t.usableStart && t.usableEnd <= t.rawEnd)) return 'usable span escapes raw interval';
  if (t.outcome === 'skipped') return null;
  // accepted AND refused keep the requested advice range on record.
  if (t.kind === 'none') return `${t.outcome} advice requires hg or nh`;
  if (isZeroInterval(t.adviceStart, t.adviceEnd)) return 'advice interval must be present';
  if (!(t.adviceStart < t.adviceEnd)) return 'advice interval reversed';
  if (!(t.usableStart <= t.adviceStart && t.adviceEnd <= t.usableEnd)) return 'advice interval escapes usable span';
  return null;
}

/** smaps blocks must mirror the maps rows one-for-one, in order. */
function smapsMatches(rows, blocks, label) {
  if (blocks.length !== rows.length) return `${label}: ${blocks.length} smaps blocks vs ${rows.length} maps rows`;
  for (let i = 0; i < rows.length; i++) {
    if (blocks[i].start !== rows[i].start || blocks[i].end !== rows[i].end) {
      return `${label}: smaps block ${i + 1} interval does not match maps row`;
    }
  }
  return null;
}

/**
 * Analyze one POP-N-REP directory. Returns per-rep accounting; `valid` is
 * true only when every fail-closed check passed.
 */
export function analyzeRep(root, pop, n, rep) {
  const dir = join(root, `${pop}-${n}-${rep}`);
  const r = { pop, n, rep, dir: `${pop}-${n}-${rep}`, status: 'missing', valid: false,
    category: 'invalid', reason: '', targetsAccepted: 0, targetsRefused: 0, targetsSkipped: 0,
    countedRows: 0, absorbedBaseline: 0, net: null, perTarget: null, wholeDelta: null,
    sidecarRows: 0, otherRows: 0, flagFindings: [], meta: new Map() };
  const fail = (reason) => { r.reason = reason; return r; };

  // Read the run status FIRST: a stop or allocation failure is reported as
  // itself, never as a missing/corrupt snapshot — a stopped run legitimately
  // owes fewer or no snapshot files.
  if (!existsSync(join(dir, 'record.tsv'))) return fail('missing record.tsv');
  let record;
  try {
    record = parseRecord(readFileSync(join(dir, 'record.tsv'), 'utf8'), `${r.dir}/record.tsv`);
  } catch (e) {
    return fail(String(e.message ?? e));
  }
  r.meta = record.meta;
  r.status = record.meta.get('status') ?? '(missing)';
  if (r.status !== 'ok') return fail(`status is ${r.status}, not ok`);
  const gaps = EXPECTED_META_KEYS.filter((k) => !record.meta.get(k)?.trim());
  if (gaps.length) return fail(`missing or empty metadata: ${gaps.join(', ')}`);
  // A misfiled or copied sample must not count for this cell.
  for (const [key, want] of [['population', pop], ['n', String(n)], ['rep', String(rep)]]) {
    if (record.meta.get(key)?.trim() !== want) return fail(`record ${key} does not match directory ${r.dir}`);
  }

  for (const f of ['baseline.maps', 'baseline.smaps', 'live.maps', 'live.smaps']) {
    if (!existsSync(join(dir, f))) return fail(`missing ${f}`);
  }
  let baseline, live, bflags, lflags;
  try {
    baseline = parseMaps(readFileSync(join(dir, 'baseline.maps'), 'utf8'), `${r.dir}/baseline.maps`);
    live = parseMaps(readFileSync(join(dir, 'live.maps'), 'utf8'), `${r.dir}/live.maps`);
    bflags = parseSmapsFlags(readFileSync(join(dir, 'baseline.smaps'), 'utf8'), `${r.dir}/baseline.smaps`);
    lflags = parseSmapsFlags(readFileSync(join(dir, 'live.smaps'), 'utf8'), `${r.dir}/live.smaps`);
  } catch (e) {
    return fail(String(e.message ?? e));
  }

  const mismatch = smapsMatches(live, lflags, 'live') ?? smapsMatches(baseline, bflags, 'baseline');
  if (mismatch) return fail(`${mismatch} (maps and smaps must match)`);

  // Target contracts, then counts.
  for (const t of record.targets) {
    const bad = validateTarget(t);
    if (bad) return fail(`target line ${t.line}: ${bad}`);
    if (t.outcome === 'accepted') r.targetsAccepted += 1;
    else if (t.outcome === 'refused') r.targetsRefused += 1;
    else r.targetsSkipped += 1;
  }
  if (record.targets.length !== n) return fail(`record holds ${record.targets.length} targets, expected ${n}`);
  // Advice refusal or skipping on a validly reserved target is recorded, not
  // disqualifying: the reservation exists either way and the T math above
  // already counts its rows. Outcomes are reported separately, never used to
  // substitute a smaller N.

  // Targets must be pairwise disjoint and fresh (no baseline row may already
  // cover any part of a raw target interval).
  const byStart = [...record.targets].sort((a, b) => a.rawStart - b.rawStart);
  for (let i = 1; i < byStart.length; i++) {
    if (byStart[i].rawStart < byStart[i - 1].rawEnd) {
      return fail(`targets ${byStart[i - 1].line} and ${byStart[i].line} overlap (targets must be disjoint)`);
    }
  }
  for (const t of record.targets) {
    for (const b of baseline) {
      if (intersectUnion([t.rawStart, t.rawEnd], [[b.start, b.end]]).length) {
        return fail(`target line ${t.line} intersects pre-existing baseline row [${b.start}, ${b.end}) (targets must be fresh)`);
      }
    }
  }

  // T and coverage: every live row intersecting T is counted once.
  const T = unionIntervals(record.targets.map((t) => [t.rawStart, t.rawEnd]));
  const counted = live.filter((row) => intersectUnion([row.start, row.end], T).length > 0);
  r.countedRows = counted.length;
  const countedUnion = unionIntervals(counted.map((row) => [row.start, row.end]));
  for (const [a, b] of T) {
    if (!coveredBy([a, b], countedUnion)) {
      return fail(`target span [${a}, ${b}) not covered by any live row (incomplete coverage)`);
    }
  }

  // Absorption: distinct baseline rows absorbed into COUNTED rows only.
  // Every byte outside T in a counted row must come from an absorbed baseline
  // row, and every absorbed baseline row must survive in full outside T in
  // counted rows with matching permissions and backing (boundaries may move).
  const countedBackingRows = counted.map((row) => ({ iv: [row.start, row.end], b: backing(row) }));
  const absorbedIdx = new Set();
  for (const c of counted) {
    for (const oi of subtractUnion([c.start, c.end], T)) {
      const providers = baseline.filter(
        (b) => backing(b) === backing(c) && intersectUnion(oi, [[b.start, b.end]]).length > 0,
      );
      if (!coveredBy(oi, providers.map((p) => [p.start, p.end]))) {
        return fail(`counted row [${c.start}, ${c.end}) holds bytes outside T at [${oi[0]}, ${oi[1]}) not attributable to any absorbed baseline row (new non-target mapping sharing)`);
      }
      for (const p of providers) {
        if (!intersectUnion([p.start, p.end], countedUnion).length) continue; // unrelated baseline row
        absorbedIdx.add(baseline.indexOf(p));
        for (const si of subtractUnion([p.start, p.end], T)) {
          if (!coveredBy(si, countedBackingRows.filter((lr) => lr.b === backing(p)).map((lr) => lr.iv))) {
            return fail(`absorbed baseline row [${p.start}, ${p.end}) does not survive in full outside T at [${si[0]}, ${si[1]}) (partial absorption / churn)`);
          }
        }
      }
    }
  }
  r.absorbedBaseline = absorbedIdx.size;
  r.net = r.countedRows - r.absorbedBaseline;
  r.perTarget = r.net / n;

  // Advice/flag cross-check against live smaps VmFlags (fail closed): EVERY
  // smaps block covering an accepted advice range must carry the advised flag
  // and the blocks must cover the full requested range — a missing or partial
  // flag picture is rejected, not annotated.
  const flagsFor = (iv) => lflags.filter((f) => intersectUnion(iv, [[f.start, f.end]]).length > 0);
  for (const t of record.targets) {
    if (t.outcome !== 'accepted') continue;
    const blocks = flagsFor([t.adviceStart, t.adviceEnd]);
    if (!blocks.length) {
      return fail(`target line ${t.line}: accepted advice range has no smaps block`);
    }
    const want = t.kind;
    const blockUnion = unionIntervals(blocks.map((b) => [b.start, b.end]));
    if (!coveredBy([t.adviceStart, t.adviceEnd], blockUnion)) {
      return fail(`target line ${t.line}: smaps blocks only partially cover the accepted advice range`);
    }
    for (const b of blocks) {
      if (b.flags.has('hg') && b.flags.has('nh')) {
        return fail(`smaps block [${b.start}, ${b.end}) carries both hg and nh (ambiguous)`);
      }
      if (!b.flags.has(want)) {
        return fail(`target line ${t.line}: accepted ${want} advice but smaps block [${b.start}, ${b.end}) lacks the ${want} flag`);
      }
    }
  }

  // Diagnostics only.
  r.wholeDelta = live.length - baseline.length;
  const sidecarIv = unionIntervals(record.sidecars.map((s) => [s.start, s.end]));
  r.sidecarRows = live.filter((row) => intersectUnion([row.start, row.end], sidecarIv).length > 0).length;
  r.otherRows = live.length - r.countedRows;

  r.valid = true;
  r.category = 'valid';
  return r;
}

// -------------------------------------------------------------- aggregation

function median(xs) {
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

export function verdictForCell(reps) {
  const valid = reps.filter((r_) => r_.valid);
  if (valid.length !== REPS.length) return 'incomplete';
  const med = median(valid.map((r_) => r_.perTarget));
  return med >= BAND[0] && med <= BAND[1] ? 'consistent' : 'divergent';
}

export function collectPopulation(root) {
  const cells = [];
  const problems = [];
  for (const pop of POPS) {
    for (const n of NS) {
      const reps = REPS.map((rep) => {
        try {
          return analyzeRep(root, pop, n, rep);
        } catch (e) {
          return { pop, n, rep, dir: `${pop}-${n}-${rep}`, status: 'missing', valid: false,
            category: 'invalid', reason: String(e.message ?? e), targetsAccepted: 0,
            targetsRefused: 0, targetsSkipped: 0, countedRows: 0, absorbedBaseline: 0,
            net: null, perTarget: null, wholeDelta: null, sidecarRows: 0, otherRows: 0,
            flagFindings: [], meta: new Map() };
        }
      });
      cells.push({ pop, n, reps, verdict: verdictForCell(reps) });
    }
    const mine = cells.filter((c) => c.pop === pop);
    const allConsistent = mine.every((c) => c.verdict === 'consistent');
    const noneIncomplete = mine.every((c) => c.verdict !== 'incomplete');
    const popVerdict = allConsistent ? 'consistent' : (noneIncomplete ? 'divergent' : 'incomplete');
    mine.forEach((c) => { c.popVerdict = popVerdict; });
    for (const c of mine) {
      for (const rep of c.reps) if (!rep.valid) problems.push(`${rep.dir}: ${rep.category}${rep.reason ? ` (${rep.reason})` : ''}`);
    }
  }
  return { cells, problems };
}

// ------------------------------------------------------------------- output

export function renderCsv(cells) {
  const rows = [['pop', 'n', 'reps_total', 'reps_valid', 'verdict_cell', 'verdict_pop',
    'median_net_per_target', 'min_net_per_target', 'max_net_per_target',
    'median_net', 'min_net', 'max_net',
    'advice_accepted', 'refused', 'skipped']];
  for (const c of cells) {
    const valid = c.reps.filter((r_) => r_.valid);
    const pt = valid.map((r_) => r_.perTarget);
    const net = valid.map((r_) => r_.net);
    const cell = (xs, f = (v) => v) => (xs.length ? f(median(xs)) : '')
      + '|' + (xs.length ? f(Math.min(...xs)) : '')
      + '|' + (xs.length ? f(Math.max(...xs)) : '');
    const sum = (f) => c.reps.reduce((acc, r_) => acc + (r_[f] ?? 0), 0);
    rows.push([
      c.pop, c.n, c.reps.length, valid.length, c.verdict, c.popVerdict ?? '',
      ...cell(pt, (v) => v.toFixed(4)).split('|'),
      ...cell(net).split('|'),
      sum('targetsAccepted'), sum('targetsRefused'), sum('targetsSkipped'),
    ]);
  }
  return rows.map((r_) => r_.join(',')).join('\n') + '\n';
}

export function renderMd(cells, problems) {
  const L = [];
  L.push('# P679 Linux VMA map-count census');
  L.push('');
  L.push('Checked derivation per the preregistered plan. Net count per process:');
  L.push('live rows intersecting the raw target union (targets disjoint and');
  L.push('fresh), minus distinct baseline rows fully absorbed into those counted');
  L.push('rows; every absorbed baseline row must survive in full outside the');
  L.push('target union with matching permissions and backing. Two-VMA');
  L.push('consistency band: per-target MEDIAN in [1.8, 2.2] with all five');
  L.push('repetitions valid at every N. Nothing here infers a measured ceiling');
  L.push('or approves a policy change.');
  L.push('');
  L.push('## Per-population verdict');
  L.push('');
  L.push('| population | verdict |');
  L.push('|---|---|');
  const seen = new Set();
  for (const c of cells) {
    if (seen.has(c.pop)) continue;
    seen.add(c.pop);
    L.push(`| ${c.pop} | ${c.popVerdict ?? 'incomplete'} |`);
  }
  L.push('');
  L.push('## Cells (population x N)');
  L.push('');
  L.push('| population | N | valid reps | median net/target | range | verdict |');
  L.push('|---|---|---|---|---|---|');
  for (const c of cells) {
    const pt = c.reps.filter((r_) => r_.valid).map((r_) => r_.perTarget);
    const med = pt.length ? median(pt).toFixed(4) : '-';
    const rng = pt.length ? `${Math.min(...pt).toFixed(4)}..${Math.max(...pt).toFixed(4)}` : '-';
    L.push(`| ${c.pop} | ${c.n} | ${pt.length}/${REPS.length} | ${med} | ${rng} | ${c.verdict} |`);
  }
  L.push('');
  L.push('## Advice outcomes');
  L.push('');
  for (const c of cells) {
    const sum = (f) => c.reps.reduce((a, r_) => a + r_[f], 0);
    L.push(`- ${c.pop} N=${c.n}: accepted ${sum('targetsAccepted')}, refused ${sum('targetsRefused')}, skipped ${sum('targetsSkipped')}`);
  }
  L.push('');
  L.push('## Diagnostics');
  L.push('');
  for (const c of cells) {
    for (const r_ of c.reps) {
      if (!r_.valid) { L.push(`- ${r_.dir}: invalid (${r_.status}) — ${r_.reason}`); continue; }
      const notes = [];
      if (r_.flagFindings.length) notes.push(r_.flagFindings.join('; '));
      L.push(`- ${r_.dir}: counted ${r_.countedRows}, absorbed baseline ${r_.absorbedBaseline}, net ${r_.net}, per-target ${r_.perTarget.toFixed(4)}, whole-process delta ${r_.wholeDelta}, sidecar rows ${r_.sidecarRows}, other rows ${r_.otherRows}${notes.length ? `; ${notes.join('; ')}` : ''}`);
    }
  }
  L.push('');
  if (problems.length) {
    L.push('## Invalid repetitions (fail-closed)');
    L.push('');
    for (const p of problems) L.push(`- ${p}`);
    L.push('');
  }
  L.push('Whole-process deltas and sidecar/other row counts are diagnostic only.');
  L.push('Missing or invalid repetitions are incomplete evidence, never substituted.');
  return L.join('\n') + '\n';
}

// --------------------------------------------------------------------- main

function usage() {
  process.stderr.write('usage: node scripts/p679_census.mjs ROOT\n');
  process.exit(2);
}

export function main(argv) {
  if (argv.length !== 1) usage();
  const root = argv[0];
  if (!existsSync(root)) {
    process.stderr.write('p679_census: ROOT not found\n');
    process.exit(1);
  }
  const { cells, problems } = collectPopulation(root);
  writeFileSync(join(root, 'summary.csv'), renderCsv(cells));
  writeFileSync(join(root, 'report.md'), renderMd(cells, problems));
  process.stdout.write(`p679_census: wrote summary.csv and report.md under ROOT (${problems.length} invalid repetitions)\n`);
}

const invokedDirectly = process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href;
if (invokedDirectly) main(process.argv.slice(2));
