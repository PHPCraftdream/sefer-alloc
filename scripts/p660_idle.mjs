// P660 idle-retention paired gate mathematics — pure Node, cargo-free
// (docs/perf/P660_IDLE_RETENTION.md "Candidate and preregistration", lines
// 32-38).
//   * Linux 16-worker median paired five-second RSS reduction >= 512 MiB on
//     each Linux 16-worker host;
//   * median paired wake and whole-round candidate/base ratios <= 1.05 in
//     every cell;
//   * cold-cost priority: full trim wins when it passes the gates; bounded
//     only when it shows median paired bounded/full wake < 1 on each Linux
//     16-worker host AND passes the gates;
//   * an incomplete trim (activated !== workers) in ANY sample, or a Linux
//     16-worker candidate cell that never activated, is INCONCLUSIVE with a
//     null candidate — not a numeric failure.
// RSS-only record contract (Round 3 amendment): no diagnostic mode, no
// residency schema — every record is a timed measurement with RSS, timing
// and counter fields only.
// Tests: node --test tests/p660_idle.test.mjs (always-on CI).

export const OSES = ['linux', 'windows'];
export const WORKERS = [1, 4, 16];
export const REPEATS = 10;
export const ARMS = ['none', 'full', 'bounded'];
export const WAKE_RATIO_MAX = 1.05;
export const RSS_REDUCTION_MIN_BYTES = 512 * 1024 * 1024;
// The bounded trim budget is 64 MiB per worker; a bounded arm reporting
// more released bytes than 64 MiB x workers cannot be a bounded-trim
// measurement — reject it as mislabelled rather than judging it. This caps
// the RELEASED bytes the record reports (sum of `releases`), NOT the process
// RSS difference: RSS may validly fall by more than the cap (the OS can
// return unrelated memory), so it is never used for this check.
export const BOUNDED_RELEASE_MAX_BYTES_PER_WORKER = 64 * 1024 * 1024;

function median(xs) {
  if (xs.length === 0) throw new Error('median of empty array');
  const s = [...xs].sort((a, b) => a - b);
  const mid = s.length >> 1;
  return s.length % 2 === 1 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

function validateSample(p, i) {
  const at = `pairs[${i}]`;
  for (const key of ['os', 'host', 'workers', 'repeat']) {
    if (!(key in p)) throw new Error(`${at}: missing ${key}`);
  }
  if (!OSES.includes(p.os)) throw new Error(`${at}: os must be one of ${OSES}, got ${JSON.stringify(p.os)}`);
  if (typeof p.host !== 'string' || p.host.length === 0) throw new Error(`${at}: host must be a nonempty string`);
  if (p.host.includes('|')) throw new Error(`${at}: host must not contain '|'`);
  if (!Number.isInteger(p.workers) || !WORKERS.includes(p.workers)) {
    throw new Error(`${at}: workers must be one of ${WORKERS}, got ${p.workers}`);
  }
  if (!Number.isInteger(p.repeat) || p.repeat < 0 || p.repeat >= REPEATS) {
    throw new Error(`${at}: repeat must be an integer in [0, ${REPEATS}), got ${p.repeat}`);
  }
  for (const arm of ARMS) {
    if (!(arm in p)) throw new Error(`${at}: missing arm ${arm}`);
    const a = p[arm];
    if (a === null || typeof a !== 'object') throw new Error(`${at}.${arm}: must be an object`);
    for (const f of ['rss5', 'wake_ns', 'round_ns', 'activated']) {
      if (!(f in a)) throw new Error(`${at}.${arm}: missing ${f}`);
      if (!Number.isFinite(a[f])) throw new Error(`${at}.${arm}.${f}: must be a finite number, got ${a[f]}`);
    }
    for (const f of ['rss5', 'wake_ns', 'round_ns']) {
      if (a[f] === 0) throw new Error(`${at}.${arm}.${f}: zero metric rejected`);
      if (a[f] < 0) throw new Error(`${at}.${arm}: negative measurement`);
    }
    if (!Number.isInteger(a.activated) || a.activated < 0 || a.activated > p.workers) {
      throw new Error(`${at}.${arm}.activated: must be an integer in [0, workers=${p.workers}], got ${a.activated}`);
    }
    if (arm === 'none' && a.activated !== 0) {
      throw new Error(`${at}.none.activated: the none arm must never trim, got ${a.activated}`);
    }
  }
}

function buildGrid(pairs) {
  const cells = new Map();
  for (let i = 0; i < pairs.length; i++) {
    const p = pairs[i];
    validateSample(p, i);
    const key = `${p.os}|${p.host}|${p.workers}`;
    if (!cells.has(key)) cells.set(key, new Map());
    const cell = cells.get(key);
    if (cell.has(p.repeat)) throw new Error(`duplicate cell sample: ${key} repeat ${p.repeat}`);
    cell.set(p.repeat, p);
  }
  for (const os of OSES) {
    const perW = new Map();
    for (const key of cells.keys()) {
      const [cOs, host, cW] = key.split('|');
      if (cOs !== os) continue;
      if (!perW.has(cW)) perW.set(cW, new Set());
      perW.get(cW).add(host);
    }
    const wSets = [...perW.keys()];
    if (wSets.length !== WORKERS.length) {
      throw new Error(`${os}: expected host sets for ${WORKERS.length} worker counts, got ${wSets.length}`);
    }
    const hosts = perW.get(String(WORKERS[0]));
    if (hosts.size !== 3) throw new Error(`${os}: expected 3 hosts, got ${hosts.size}`);
    // The SAME three hosts must appear at every worker count: a swap of one
    // host at one count changes the paired machine between cells.
    for (const [w, set] of perW) {
      for (const h of set) {
        if (!hosts.has(h)) throw new Error(`${os} @ ${w} workers: host ${h} is not among the same three hosts ${[...hosts].sort().join(', ')} used at the other worker counts`);
      }
      if (set.size !== 3) throw new Error(`${os} @ ${w} workers: expected 3 hosts, got ${set.size}`);
    }
    for (const host of hosts) {
      for (const w of WORKERS) {
        const c = cells.get(`${os}|${host}|${w}`);
        for (let r = 0; r < REPEATS; r++) {
          if (!c.has(r)) throw new Error(`incomplete cell ${os}/${host}/${w}w: missing repeat ${r}`);
        }
      }
    }
  }
  return cells;
}

export function evaluate(pairs) {
  if (!Array.isArray(pairs) || pairs.length === 0) throw new Error('pairs must be a nonempty array');
  const grid = buildGrid(pairs);
  const cells = [];
  const fullPassesAll = { gates: true };
  const boundedPassesAll = { gates: true };
  let activationIncomplete = false;

  for (const [key, cell] of grid) {
    const [os, host, wStr] = key.split('|');
    const workers = Number(wStr);
    const linux16 = os === 'linux' && workers === 16;
    const reps = [...cell.values()].sort((a, b) => a.repeat - b.repeat);

    const ratio = (cand, base, f) => reps.map((p) => p[cand][f] / p[base][f]);
    const rssReduction = (cand) => reps.map((p) => p.none.rss5 - p[cand].rss5);

    const wakeFull = median(ratio('full', 'none', 'wake_ns'));
    const roundFull = median(ratio('full', 'none', 'round_ns'));
    const wakeBounded = median(ratio('bounded', 'none', 'wake_ns'));
    const roundBounded = median(ratio('bounded', 'none', 'round_ns'));
    const wakeBoundedVsFull = median(ratio('bounded', 'full', 'wake_ns'));
    const rssRedFull = median(rssReduction('full'));
    const rssRedBounded = median(rssReduction('bounded'));

    const ratiosOkFull = wakeFull <= WAKE_RATIO_MAX && roundFull <= WAKE_RATIO_MAX;
    const ratiosOkBounded = wakeBounded <= WAKE_RATIO_MAX && roundBounded <= WAKE_RATIO_MAX;
    const rssOkFull = !linux16 || rssRedFull >= RSS_REDUCTION_MIN_BYTES;
    const rssOkBounded = !linux16 || rssRedBounded >= RSS_REDUCTION_MIN_BYTES;

    const activationOkFull = reps.every((p) => p.full.activated === workers);
    const activationOkBounded = reps.every((p) => p.bounded.activated === workers);
    if (!activationOkFull || !activationOkBounded) activationIncomplete = true;

    const fullGate = activationOkFull && ratiosOkFull && rssOkFull;
    const boundedGate = activationOkBounded && ratiosOkBounded && rssOkBounded;
    if (!fullGate) fullPassesAll.gates = false;
    if (!boundedGate) boundedPassesAll.gates = false;

    cells.push({
      os, host, workers, linux16,
      wake_full_vs_none: wakeFull,
      round_full_vs_none: roundFull,
      wake_bounded_vs_none: wakeBounded,
      round_bounded_vs_none: roundBounded,
      wake_bounded_vs_full: wakeBoundedVsFull,
      rss_reduction_full: rssRedFull,
      rss_reduction_bounded: rssRedBounded,
      ratios_ok_full: ratiosOkFull,
      ratios_ok_bounded: ratiosOkBounded,
      rss_ok_full: rssOkFull,
      rss_ok_bounded: rssOkBounded,
      activation_ok_full: activationOkFull,
      activation_ok_bounded: activationOkBounded,
      gate_full: fullGate,
      gate_bounded: boundedGate,
      repeats: reps.length,
    });
  }

  cells.sort((a, b) => a.os.localeCompare(b.os) || a.host.localeCompare(b.host) || a.workers - b.workers);

  const coldCost = cells.filter((c) => c.linux16).every((c) => c.wake_bounded_vs_full < 1);
  const candidate = fullPassesAll.gates
    ? { arm: 'full', gates: true }
    : boundedPassesAll.gates && coldCost
      ? { arm: 'bounded', gates: true }
      : { arm: null, gates: false };

  const verdict = activationIncomplete ? 'INCONCLUSIVE' : candidate.gates ? 'GO' : 'DEFER';
  return {
    verdict,
    candidate: activationIncomplete ? null : candidate.arm,
    activation: activationIncomplete ? 'inconclusive' : 'ok',
    cells,
  };
}

export default evaluate;

// ============================================================================
// Raw-record summary CLI (same script). Raw record format: one JSON object
// per line, prefixed `P660 <armtag> ` (p675 convention). The object carries
// the full sample plus its pinned metadata:
//   profile       'production-fast' | 'production' | 'mimalloc'
//   workers       1 | 4 | 16
//   arm           'none' | 'full' | 'bounded'
//   os, host, cpu, sha   metadata pinned before collection (nonempty strings)
//   conflict_delta  requested-vs-resolved mismatch count; must be 0
//   requested     {profile, workers, arm} as requested (no mode: there is
//                 exactly one, timed, mode)
//   features, rustflags  resolved build configuration
//   activated     worker count that actually trimmed (0..=workers; none: 0)
//   rss           [before, after, after_5s] bytes, 3 entries
//   trim_ns, wake_ns, round_ns   finite nonnegative numbers
//   heartbeats    integer >= workers (each worker beats at least once)
//   releases, grants_before, grants_after    [large, region, pool], 3 entries
//                 (releases and grants are BYTES; grants_before/after are
//                 byte snapshots)
//   paths         [decay hits, refills, full-release bytes] during heartbeat
// Strict validation rejects everything else. The judge CLI prints ONE JSON
// object (elementwise medians across the matching repeats) to stdout.
// ============================================================================
import { readFileSync as fsRead, writeFileSync as fsWrite, existsSync as fsExists } from 'node:fs';

export const PROFILES = ['production-fast', 'production', 'mimalloc'];
const PROFILE_FEATURES = {
  'production-fast': ['production-fast', 'internals', 'bench-internals'],
  production: ['production', 'internals', 'bench-internals'],
  mimalloc: ['production', 'internals', 'bench-internals'],
};
const MIMALLOC_RUSTFLAGS = '--cfg rp2_mimalloc';
// Canonical record key order enforced by `collect` (the raw log is a
// line-oriented protocol, so the order is part of the schema).
export const RECORD_KEYS = ['profile', 'workers', 'arm', 'os', 'host', 'cpu', 'sha',
  'release', 'repeat', 'requested', 'features', 'rustflags', 'conflict_delta', 'activated',
  'rss', 'trim_ns', 'wake_ns', 'round_ns', 'heartbeats', 'releases', 'grants_before',
  'grants_after', 'paths'];
// The full interop collection schedule: per (os, host, workers), ten
// rotations (arm order rotated by rep % 3 in the workflow) of FIVE timed
// records — production-fast x {none, full, bounded} plus the production and
// mimalloc controls (none only, untrimmed).
export const SCHEDULE = (() => {
  const items = [];
  for (const w of WORKERS) {
    for (let rep = 0; rep < REPEATS; rep++) {
      for (const arm of ['none', 'full', 'bounded']) items.push({ profile: 'production-fast', arm, workers: w, repeat: rep });
      items.push({ profile: 'production', arm: 'none', workers: w, repeat: rep });
      items.push({ profile: 'mimalloc', arm: 'none', workers: w, repeat: rep });
    }
  }
  return items;
})();

function isNonemptyString(v) {
  return typeof v === 'string' && v.length > 0;
}

function numArray(v, n, at) {
  if (!Array.isArray(v) || v.length !== n) throw new Error(`${at}: must be an array of ${n} entries`);
  for (let i = 0; i < n; i++) {
    if (!Number.isFinite(v[i]) || v[i] < 0) throw new Error(`${at}[${i}]: must be a finite nonnegative number`);
  }
}

export function validateRecord(r, at) {
  for (const key of ['profile', 'workers', 'arm', 'os', 'host', 'cpu', 'sha', 'release', 'conflict_delta', 'activated', 'rss', 'trim_ns', 'wake_ns', 'round_ns', 'heartbeats', 'releases', 'grants_before', 'grants_after', 'paths', 'requested', 'features', 'rustflags']) {
    if (!(key in r)) throw new Error(`${at}: missing ${key}`);
  }
  for (const key of ['profile', 'os', 'host', 'cpu', 'sha', 'release']) {
    if (!isNonemptyString(r[key])) throw new Error(`${at}.${key}: must be a nonempty string`);
  }
  // Pinned metadata must be real pins, not the example's placeholders: the
  // workflow attaches cpu/os/sha/release/host from its own context.
  if (/^unknown/i.test(r.cpu) || /^unknown/i.test(r.sha) || /^unknown/i.test(r.host)) {
    throw new Error(`${at}: metadata cpu/sha/host must be pinned, not a placeholder`);
  }
  if (!Number.isInteger(r.repeat) || r.repeat < 0 || r.repeat >= REPEATS) {
    throw new Error(`${at}.repeat: must be an integer in [0, ${REPEATS}), got ${r.repeat}`);
  }
  if (!PROFILES.includes(r.profile)) throw new Error(`${at}.profile: must be one of ${PROFILES}, got ${JSON.stringify(r.profile)}`);
  if (!OSES.includes(r.os)) throw new Error(`${at}.os: must be one of ${OSES}, got ${JSON.stringify(r.os)}`);
  if (r.host.includes('|')) throw new Error(`${at}.host: must not contain '|'`);
  if (!Number.isInteger(r.workers) || !WORKERS.includes(r.workers)) {
    throw new Error(`${at}.workers: must be one of ${WORKERS}, got ${r.workers}`);
  }
  if (!ARMS.includes(r.arm)) throw new Error(`${at}.arm: must be one of ${ARMS}, got ${JSON.stringify(r.arm)}`);
  // The mimalloc control has no trim API and no Sefer diagnostic hooks; the
  // production control has no trim arm either. Both run the none arm only.
  if (r.profile === 'mimalloc' && r.arm !== 'none') throw new Error(`${at}: the mimalloc control runs the none arm only`);
  if (r.profile === 'production' && r.arm !== 'none') throw new Error(`${at}: the production control runs the none arm only`);
  for (const key of ['trim_ns', 'wake_ns', 'round_ns']) {
    if (!Number.isFinite(r[key]) || r[key] < 0) throw new Error(`${at}.${key}: must be a finite nonnegative number`);
  }
  if (!Number.isInteger(r.heartbeats) || r.heartbeats < r.workers) {
    throw new Error(`${at}.heartbeats: must be an integer >= workers (${r.workers}; every worker beats at least once), got ${r.heartbeats}`);
  }
  numArray(r.rss, 3, `${at}.rss`);
  for (const key of ['releases', 'grants_before', 'grants_after', 'paths']) numArray(r[key], 3, `${at}.${key}`);
  if (r.arm === 'none') {
    if (r.activated !== 0) throw new Error(`${at}.activated: the none arm must never trim, got ${r.activated}`);
    if (r.trim_ns !== 0) throw new Error(`${at}.trim_ns: the none arm never trims, must be 0`);
    if (r.releases.some((x) => x !== 0)) {
      throw new Error(`${at}.releases: the none arm must never release, got ${JSON.stringify(r.releases)}`);
    }
  } else {
    if (!Number.isInteger(r.activated) || r.activated < 0 || r.activated > r.workers) {
      throw new Error(`${at}.activated: must be an integer in [0, workers=${r.workers}], got ${r.activated}`);
    }
  }
  // The judge counts a worker as activated only when it released something.
  if (r.arm !== 'none' && (r.activated === 0) !== r.releases.every((x) => x === 0)) {
    throw new Error(`${at}.activated: ${r.activated} contradicts releases ${JSON.stringify(r.releases)}`);
  }
  // Bounded trim releases at most its per-worker budget: a larger reported
  // released-bytes total is a mislabelled record, not a result. The process
  // RSS difference is NOT capped — RSS can validly fall by more than the
  // budget (unrelated OS reclamation), so only the reported release bytes
  // are checked here.
  if (r.arm === 'bounded') {
    const released = r.releases.reduce((a, b) => a + b, 0);
    const cap = BOUNDED_RELEASE_MAX_BYTES_PER_WORKER * r.workers;
    if (released > cap) {
      throw new Error(`${at}: bounded arm reported ${released} released bytes, above the ${cap} byte budget (64 MiB x ${r.workers} workers)`);
    }
  }
  // Requested and resolved settings must agree, conflict delta zero.
  if (r.conflict_delta !== 0) throw new Error(`${at}.conflict_delta: must be 0, got ${r.conflict_delta}`);
  if (typeof r.requested !== 'object' || r.requested === null) throw new Error(`${at}.requested: must be an object`);
  // Retired fields: a stale judge must not pass for the current one.
  if ('mode' in r.requested || 'resident' in r) throw new Error(`${at}: retired field (mode or resident) from a stale judge`);
  for (const key of ['profile', 'workers', 'arm']) {
    if (r.requested[key] !== r[key]) throw new Error(`${at}.requested.${key}: must agree with the resolved setting, ${JSON.stringify(r.requested[key])} vs ${JSON.stringify(r[key])}`);
  }
  // Feature set per profile; mimalloc additionally carries the cfg RUSTFLAGS.
  const feats = Array.isArray(r.features) ? [...r.features].sort().join(',') : String(r.features);
  const want = [...PROFILE_FEATURES[r.profile]].sort().join(',');
  if (feats !== want) throw new Error(`${at}.features: ${r.profile} requires exactly ${want}, got ${feats}`);
  const flags = typeof r.rustflags === 'string' ? r.rustflags : '';
  if (r.profile === 'mimalloc') {
    if (!flags.includes(MIMALLOC_RUSTFLAGS)) throw new Error(`${at}.rustflags: mimalloc requires ${MIMALLOC_RUSTFLAGS}, got ${JSON.stringify(flags)}`);
  } else if (flags.includes(MIMALLOC_RUSTFLAGS)) {
    throw new Error(`${at}.rustflags: ${r.profile} must not set ${MIMALLOC_RUSTFLAGS}`);
  }
}

function medianElementwise(arrays) {
  const n = arrays[0].length;
  const out = [];
  for (let i = 0; i < n; i++) out.push(median(arrays.map((a) => a[i])));
  return out;
}

function summarizeRecords(records) {
  const metaKeys = ['os', 'host', 'cpu', 'sha', 'profile', 'workers', 'arm', 'features', 'rustflags'];
  for (const r of records) {
    for (const k of metaKeys) {
      if (JSON.stringify(r[k]) !== JSON.stringify(records[0][k])) {
        throw new Error(`records disagree on metadata ${k}: ${JSON.stringify(records[0][k])} vs ${JSON.stringify(r[k])}`);
      }
    }
  }
  if (new Set(records.map((r) => r.repeat)).size !== records.length) {
    throw new Error('duplicate repeat among matching records');
  }
  const med = (f) => median(records.map((r) => r[f]));
  return {
    profile: records[0].profile,
    workers: records[0].workers,
    arm: records[0].arm,
    conflict_delta: Math.max(...records.map((r) => r.conflict_delta)),
    activated: Math.min(...records.map((r) => r.activated)),
    rss: medianElementwise(records.map((r) => r.rss)),
    trim_ns: med('trim_ns'),
    wake_ns: med('wake_ns'),
    round_ns: med('round_ns'),
    heartbeats: med('heartbeats'),
    releases: medianElementwise(records.map((r) => r.releases)),
    grants_before: medianElementwise(records.map((r) => r.grants_before)),
    grants_after: medianElementwise(records.map((r) => r.grants_after)),
    paths: medianElementwise(records.map((r) => r.paths)),
    metadata: {
      os: records[0].os,
      host: records[0].host,
      cpu: records[0].cpu,
      sha: records[0].sha,
      features: records[0].features,
      rustflags: records[0].rustflags,
      repeats: records.length,
    },
  };
}

export function parseRawRecords(text) {
  const records = [];
  for (const [i, line] of text.split('\n').entries()) {
    if (line.trim() === '') continue;
    const m = /^P660 (\S+) (\{.*\})$/.exec(line);
    if (!m) throw new Error(`raw line ${i + 1}: expected "P660 <armtag> {json}"`);
    let r;
    try {
      r = JSON.parse(m[2]);
    } catch (e) {
      throw new Error(`raw line ${i + 1}: invalid JSON: ${e.message}`);
    }
    // GitHub's RUNNER_OS is "Linux"/"Windows"; records normalize to the
    // lowercase os axis used by the gate grid.
    if (typeof r.os === 'string') r.os = r.os.toLowerCase();
    validateRecord(r, `raw line ${i + 1}`);
    records.push(r);
  }
  return records;
}

export function summarize(rawText, profile, workers, arm) {
  const records = parseRawRecords(rawText).filter((r) =>
    r.profile === profile && r.workers === workers && r.arm === arm);
  if (records.length === 0) throw new Error(`no raw records for ${profile} ${workers} ${arm}`);
  return summarizeRecords(records);
}

// ============================================================================
// Collection: spawn the judge example with EXACTLY its three positional args
// (profile workers arm), throw on a failed child, attach the pinned
// metadata (os, host, cpu, sha, release, repeat) in the same script, order
// the record keys canonically and append one raw line. The output log is
// append-only: an existing line with the same schedule identity is never
// overwritten.
// ============================================================================
import { spawnSync } from 'node:child_process';
import { openSync, writeSync, closeSync, statSync } from 'node:fs';

export function collectLine(childJson, meta, at) {
  const r = { ...childJson };
  for (const k of ['os', 'host', 'cpu', 'sha', 'release', 'repeat']) r[k] = meta[k];
  validateRecord(r, at);
  // The child ran with three args only; its `requested` block must match the
  // collection identity, otherwise the wrapper and the judge disagree.
  for (const key of ['profile', 'workers', 'arm']) {
    if (r.requested[key] !== meta[key]) throw new Error(`${at}.requested.${key}: judge disagrees with the collection identity`);
  }
  const ordered = {};
  for (const k of RECORD_KEYS) ordered[k] = r[k];
  return `P660 ${r.profile} ${JSON.stringify(ordered)}`;
}

export function collect(meta) {
  const at = `collect ${meta.profile} ${meta.workers} ${meta.arm} repeat ${meta.repeat}`;
  for (const key of ['bin', 'profile', 'workers', 'arm', 'repeat', 'os', 'host', 'cpu', 'sha', 'release', 'out']) {
    if (meta[key] === undefined || meta[key] === null || meta[key] === '') throw new Error(`${at}: missing --${key}`);
  }
  if (!PROFILES.includes(meta.profile)) throw new Error(`${at}: profile must be one of ${PROFILES}`);
  if (!WORKERS.includes(meta.workers)) throw new Error(`${at}: workers must be one of ${WORKERS}`);
  if (!ARMS.includes(meta.arm)) throw new Error(`${at}: arm must be one of ${ARMS}`);
  if (meta.mode !== undefined) throw new Error(`${at}: mode is no longer part of the collection contract (RSS-only timed records)`);
  if (!OSES.includes(String(meta.os).toLowerCase())) throw new Error(`${at}: os must be one of ${OSES}`);
  if (/^unknown/i.test(meta.cpu)) throw new Error(`${at}: cpu must be pinned, got ${JSON.stringify(meta.cpu)}`);
  // Append-only: refuse to write a record that is already in the log.
  let prior = '';
  try {
    prior = fsRead(meta.out, 'utf8');
  } catch { /* first write */ }
  const ident = `P660 ${meta.profile} `;
  for (const line of prior.split('\n')) {
    if (!line.startsWith(ident)) continue;
    let r;
    try {
      r = JSON.parse(line.slice(ident.length));
    } catch { continue; }
    if (r.workers === meta.workers && r.arm === meta.arm && r.repeat === meta.repeat && r.host === meta.host) {
      throw new Error(`${at}: record already collected; refusing to overwrite ${meta.out}`);
    }
  }
  // The judge is invoked with EXACTLY its three positional arguments; all
  // metadata is attached here, in the same script.
  const args3 = [String(meta.profile), String(meta.workers), String(meta.arm)];
  const isJs = /\.(mjs|cjs|js)$/.test(meta.bin);
  const child = isJs
    ? spawnSync(process.execPath, [meta.bin, ...args3], { encoding: 'utf8', windowsHide: true })
    : spawnSync(meta.bin, args3, { encoding: 'utf8', windowsHide: true });
  if (child.error) throw new Error(`${at}: failed to spawn judge: ${child.error.message}`);
  if (child.status !== 0) {
    throw new Error(`${at}: judge exited with ${child.status}: ${(child.stderr || '').trim().slice(0, 400)}`);
  }
  const out = (child.stdout || '').trim();
  if (!out.startsWith('{')) throw new Error(`${at}: judge printed no JSON object: ${out.slice(0, 120)}`);
  let childJson;
  try {
    childJson = JSON.parse(out);
  } catch (e) {
    throw new Error(`${at}: judge JSON invalid: ${e.message}`);
  }
  const line = collectLine(childJson, { ...meta, os: String(meta.os).toLowerCase() }, at);
  const fd = openSync(meta.out, 'a');
  try {
    writeSync(fd, line + '\n');
  } finally {
    closeSync(fd);
  }
  return line;
}

// ============================================================================
// Report schema: strict schedule completeness (all FIVE series x REPEATS
// per host/workers/repeat), no duplicates, no profile mixing (trim arms are
// production-fast only; controls are none-only), ONE sha across the WHOLE
// log, and pinned cpu/os-release metadata per host.
// ============================================================================
function recordIdentity(r) {
  return [r.profile, r.os, r.host, r.workers, r.arm, r.repeat].join('|');
}

export function verifySchedule(records) {
  const seen = new Map();
  for (const r of records) {
    const id = recordIdentity(r);
    if (seen.has(id)) throw new Error(`duplicate record: ${id}`);
    seen.set(id, r);
  }
  // No mixing: the paired arms are production-fast only; the controls
  // contribute the none arm (already enforced per record).
  for (const r of records) {
    if (r.arm !== 'none' && r.profile !== 'production-fast') {
      throw new Error(`profile mixing: paired arm ${r.arm} must be production-fast, got ${r.profile}`);
    }
  }
  // ONE sha across the WHOLE log: every host collected against the same
  // pinned commit, so a mid-run drift poisons the entire report.
  const globalSha = new Set(records.map((r) => r.sha));
  if (globalSha.size !== 1) {
    throw new Error(`sha pinning: the whole log must carry exactly one sha, got ${globalSha.size} distinct values`);
  }
  // Pinned cpu/release: exactly one distinct value per (os, host) — a drift
  // mid-host means the log mixes collection contexts.
  const pinByHost = new Map();
  for (const r of records) {
    const k = `${r.os}|${r.host}`;
    if (!pinByHost.has(k)) pinByHost.set(k, { cpu: new Set(), release: new Set() });
    const pins = pinByHost.get(k);
    pins.cpu.add(r.cpu);
    pins.release.add(r.release);
  }
  for (const [k, pins] of pinByHost) {
    if (pins.cpu.size !== 1) throw new Error(`cpu pinning: host ${k} reports ${pins.cpu.size} distinct cpu labels`);
    if (pins.release.size !== 1) throw new Error(`os-release pinning: host ${k} reports ${pins.release.size} distinct release values`);
  }
  // Completeness: every collected (os, host, workers) must carry the whole
  // SCHEDULE (all five series x REPEATS rotations).
  const cells = new Set(records.map((r) => `${r.os}|${r.host}|${r.workers}`));
  for (const cell of cells) {
    const [os, host, wStr] = cell.split('|');
    const workers = Number(wStr);
    for (const item of SCHEDULE) {
      for (let rep = 0; rep < REPEATS; rep++) {
        const id = [item.profile, os, host, workers, item.arm, rep].join('|');
        if (!seen.has(id)) throw new Error(`incomplete schedule: missing ${id}`);
      }
    }
  }
  return seen;
}

// ============================================================================
// CSV and tables derived from the same raw records ("derive CSV and tables
// with one checked script"): the raw per-record table (count/byte column
// labels: releases and grants are bytes; paths-decay-hits/refills are
// counts; the full-release path entry is bytes) PLUS derived summary
// sections — gate medians per cell and the verdict/candidate/activation.
// ============================================================================
function buildCsv(records, res) {
  const head = ['os', 'host', 'cpu', 'sha', 'profile', 'workers', 'arm', 'repeat',
    'activated', 'rss_before_bytes', 'rss_after_bytes', 'rss_after_5s_bytes', 'trim_ns',
    'wake_ns', 'round_ns', 'heartbeats', 'conflict_delta',
    'releases_large_bytes', 'releases_region_bytes', 'releases_pool_bytes',
    'grants_before_large_bytes', 'grants_before_region_bytes', 'grants_before_pool_bytes',
    'grants_after_large_bytes', 'grants_after_region_bytes', 'grants_after_pool_bytes',
    'paths_decay_hits_count', 'paths_refills_count', 'paths_full_release_bytes'].join(',');
  const rows = records.map((r) => [
    r.os, r.host, r.cpu, r.sha, r.profile, r.workers, r.arm, r.repeat,
    r.activated, ...r.rss, r.trim_ns, r.wake_ns, r.round_ns, r.heartbeats, r.conflict_delta,
    ...r.releases, ...r.grants_before, ...r.grants_after, ...r.paths,
  ].join(','));
  const out = [head, ...rows, ''];
  out.push('gate,os,host,workers,wake_full_vs_none,round_full_vs_none,wake_bounded_vs_none,round_bounded_vs_none,wake_bounded_vs_full,rss_reduction_full_bytes,rss_reduction_bounded_bytes,gate_full,gate_bounded');
  for (const c of res.cells) {
    out.push(['gate', c.os, c.host, c.workers, c.wake_full_vs_none, c.round_full_vs_none,
      c.wake_bounded_vs_none, c.round_bounded_vs_none, c.wake_bounded_vs_full,
      c.rss_reduction_full, c.rss_reduction_bounded, c.gate_full, c.gate_bounded].join(','));
  }
  out.push(`verdict,${res.verdict}`);
  out.push(`candidate,${res.candidate ?? 'null'}`);
  out.push(`activation,${res.activation}`);
  out.push('pilot,non-promotable');
  out.push('');
  return out.join('\n') + '\n';
}

function buildTables(pairs) {
  const res = evaluate(pairs);
  const lines = [
    '# P660 idle-retention PILOT gate tables (generated by scripts/p660_idle.mjs; do not edit)',
    '',
    '> PILOT: every numeric result below is a conservative pilot measurement',
    '> and is NON-PROMOTABLE — it cannot gate a production-default change.',
    '',
    '| os | host | workers | wake full/none | round full/none | wake bounded/none | round bounded/none | bounded/full wake | RSS red. full MiB | RSS red. bounded MiB | gate full | gate bounded |',
    '|---|---|--:|--:|--:|--:|--:|--:|--:|--:|:--:|:--:|',
  ];
  for (const c of res.cells) {
    lines.push(`| ${c.os} | ${c.host} | ${c.workers} | ${c.wake_full_vs_none.toFixed(4)} | ${c.round_full_vs_none.toFixed(4)} | ${c.wake_bounded_vs_none.toFixed(4)} | ${c.round_bounded_vs_none.toFixed(4)} | ${c.wake_bounded_vs_full.toFixed(4)} | ${(c.rss_reduction_full / (1024 * 1024)).toFixed(1)} | ${(c.rss_reduction_bounded / (1024 * 1024)).toFixed(1)} | ${c.gate_full ? 'pass' : 'FAIL'} | ${c.gate_bounded ? 'pass' : 'FAIL'} |`);
  }
  lines.push('', `verdict: ${res.verdict} (PILOT — non-promotable)`, `candidate: ${res.candidate ?? 'null'}`, `activation: ${res.activation}`, '');
  return lines.join('\n');
}

export function report(rawText) {
  const records = parseRawRecords(rawText);
  // Strict schedule: complete (all five series per host/workers/repeat), no
  // duplicates, no profile mixing, one sha across the whole log, no
  // cpu/release drift.
  verifySchedule(records);
  // The gate grid is built from the production-fast triplets ONLY: the
  // controls' none records must never overwrite the production-fast none
  // pair of the same (os, host, workers, repeat).
  const timed = records.filter((r) => r.profile === 'production-fast');
  const pairs = [];
  const by = new Map();
  for (const r of timed) {
    const key = `${r.os}|${r.host}|${r.workers}|${r.repeat}`;
    let p = by.get(key);
    if (p === undefined) {
      p = { os: r.os, host: r.host, workers: r.workers, repeat: r.repeat };
      by.set(key, p);
    } else if (r.arm in p) {
      // Same (os, host, workers, repeat, arm) twice: append-only log violated.
      throw new Error(`duplicate timed triplet: ${key} arm ${r.arm}; refusing to overwrite`);
    }
    p[r.arm] = { rss5: r.rss[2], wake_ns: r.wake_ns, round_ns: r.round_ns, activated: r.activated };
  }
  for (const p of by.values()) pairs.push(p);
  // evaluate stays pure gate mathematics; the PILOT (non-promotable)
  // labelling lives entirely in the report layer.
  const res = evaluate(pairs);
  return { csv: buildCsv(records, res), tables: buildTables(pairs), verdict: res.verdict, pilot: true };
}

// ============================================================================
// CLI entry: node scripts/p660_idle.mjs [<profile> <workers> <arm>]
//   [--raw FILE] [--csv FILE] [--tables FILE] [--check]
// Judge form prints exactly one JSON object to stdout. Raw records come from
// --raw FILE, docs/perf/_raw_p660_idle.log, or stdin. --check compares the
// generated CSV/tables files against freshly derived content.
// ============================================================================
export function main(argv) {
  let rawFile = null;
  let csvFile = null;
  let tablesFile = null;
  let check = false;
  const positional = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--raw') rawFile = argv[++i];
    else if (a === '--csv') csvFile = argv[++i];
    else if (a === '--tables') tablesFile = argv[++i];
    else if (a === '--check') check = true;
    else positional.push(a);
  }
  let rawText;
  if (rawFile !== null) rawText = fsRead(rawFile, 'utf8');
  else if (positional.length === 3 && fsExists('docs/perf/_raw_p660_idle.log')) {
    rawText = fsRead('docs/perf/_raw_p660_idle.log', 'utf8');
  } else rawText = fsRead(0, 'utf8');

  if (positional.length === 3) {
    const [profile, workersRaw, arm] = positional;
    // Worker count is trimmed: surrounding whitespace and leading zeros are
    // stripped, so "016" and " 16 " both judge as 16.
    const workers = Number(String(workersRaw).trim());
    if (!WORKERS.includes(workers)) {
      console.error(`workers must be one of ${WORKERS}, got ${JSON.stringify(workersRaw)}`);
      return 2;
    }
    if (!PROFILES.includes(profile) || !ARMS.includes(arm)) {
      console.error(`judge must be profile workers arm with profile in ${PROFILES}, arm in ${ARMS}`);
      return 2;
    }
    try {
      process.stdout.write(JSON.stringify(summarize(rawText, profile, workers, arm)) + '\n');
    } catch (e) {
      console.error(e.message);
      return 1;
    }
    return 0;
  }
  if (positional.length === 0) {
    const { csv, tables } = report(rawText);
    if (check) {
      if (csvFile !== null && fsRead(csvFile, 'utf8') !== csv) {
        console.error(`p660: ${csvFile} is stale`);
        return 1;
      }
      if (tablesFile !== null && fsRead(tablesFile, 'utf8') !== tables) {
        console.error(`p660: ${tablesFile} is stale`);
        return 1;
      }
      console.log('p660: up to date');
      return 0;
    }
    if (csvFile !== null) fsWrite(csvFile, csv);
    if (tablesFile !== null) fsWrite(tablesFile, tables);
    if (csvFile === null && tablesFile === null) process.stdout.write(csv + tables);
    return 0;
  }
  console.error('usage: node scripts/p660_idle.mjs [<profile> <workers> <arm>] [--raw FILE] [--csv FILE] [--tables FILE] [--check]');
  return 2;
}

if (process.argv[1] && process.argv[1].replace(/\\/g, '/').endsWith('p660_idle.mjs')) {
  process.exitCode = main(process.argv.slice(2));
}
