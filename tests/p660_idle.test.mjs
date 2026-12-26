// P660 idle-retention paired gate mathematics — tests for
// scripts/p660_idle.mjs (docs/perf/P660_IDLE_RETENTION.md, "Candidate and
// preregistration", lines 32-38).
// Run: node --test tests/p660_idle.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { evaluate } from '../scripts/p660_idle.mjs';

const MIB = 1024 * 1024;
const HOSTS = { linux: ['lin-a', 'lin-b', 'lin-c'], windows: ['win-a', 'win-b', 'win-c'] };
const WORKERS = [1, 4, 16];
const REPEATS = 10;

// Deterministic synthetic fixture. Per-host offsets keep medians stable
// across repeats; the per-repeat jitter is odd-count symmetric so medians
// are exact. Values are NOT measurements.
function fixture({ base = 0, wakeRatioBounded = 0.9, rssCut = 600 * MIB, noActivation = false } = {}) {
  const pairs = [];
  for (const [os, hosts] of Object.entries(HOSTS)) {
    hosts.forEach((host, hi) => {
      for (const w of WORKERS) {
        for (let r = 0; r < REPEATS; r++) {
          const j = 1 + ((r % 3) - 1) * 0.01; // 0.99, 1.00, 1.01 — median 1.00
          const none = { rss5: 2_000_000_000 + base + hi * 10_000_000, wake_ns: 1000 * j, round_ns: 5000 * j, activated: 0 };
          pairs.push({
            os, host, workers: w, repeat: r,
            none,
            full: {
              rss5: none.rss5 - rssCut,
              wake_ns: 1010 * j, // ratio 1.01 <= 1.05
              round_ns: 5040 * j, // ratio 1.008 <= 1.05
              activated: noActivation ? 0 : w,
            },
            bounded: {
              rss5: none.rss5 - rssCut,
              wake_ns: 1010 * j * wakeRatioBounded,
              round_ns: 5040 * j,
              activated: noActivation ? 0 : w,
            },
          });
        }
      }
    });
  }
  return pairs;
}

test('complete grid: GO with full trim priority', () => {
  const res = evaluate(fixture());
  assert.equal(res.verdict, 'GO');
  assert.equal(res.candidate, 'full');
  assert.equal(res.activation, 'ok');
  // 2 OS x 3 hosts x 3 worker counts = 18 cells
  assert.equal(res.cells.length, 18);
});

test('cells carry the paired medians and pass flags', () => {
  const res = evaluate(fixture());
  const c = res.cells.find((c) => c.linux16);
  assert.ok(c);
  assert.ok(Math.abs(c.wake_full_vs_none - 1.01) < 1e-9);
  assert.ok(Math.abs(c.round_full_vs_none - 1.008) < 1e-9);
  assert.ok(Math.abs(c.wake_bounded_vs_full - 0.9) < 1e-9);
  assert.equal(c.rss_reduction_full, 600 * MIB);
  assert.equal(c.ratios_ok_full, true);
  assert.equal(c.rss_ok_full, true);
  assert.equal(c.gate_full, true);
  assert.equal(c.repeats, REPEATS);
});

test('RSS criterion: reduction below 512 MiB on Linux 16-worker hosts => DEFER', () => {
  const res = evaluate(fixture({ rssCut: 400 * MIB }));
  assert.equal(res.verdict, 'DEFER');
  assert.equal(res.candidate, null);
  const lin16 = res.cells.filter((c) => c.linux16);
  assert.ok(lin16.length === 3);
  assert.ok(lin16.every((c) => !c.rss_ok_full && !c.rss_ok_bounded));
  // The non-16-worker cells still pass their own criteria — the failure is
  // exactly the RSS axis on Linux 16-worker hosts.
  assert.ok(res.cells.filter((c) => !c.linux16).every((c) => c.rss_ok_full));
});

test('wake ratio above 1.05 in any cell => DEFER', () => {
  const pairs = fixture();
  // Break ONE cell's wake ratio in BOTH arms: full loses priority, and the
  // bounded fallback must also fail its own gate for an honest DEFER.
  for (const p of pairs) {
    if (p.os === 'windows' && p.host === 'win-b' && p.workers === 4) {
      p.full.wake_ns *= 1.2;
      p.bounded.wake_ns *= 1.2;
    }
  }
  const res = evaluate(pairs);
  assert.equal(res.verdict, 'DEFER');
  const broken = res.cells.find((c) => c.os === 'windows' && c.host === 'win-b' && c.workers === 4);
  assert.equal(broken.ratios_ok_full, false);
  assert.equal(broken.ratios_ok_bounded, false);
  assert.equal(broken.gate_full, false);
  assert.equal(broken.gate_bounded, false);
});

test('round ratio above 1.05 in any cell => DEFER', () => {
  const pairs = fixture();
  for (const p of pairs) {
    if (p.os === 'linux' && p.workers === 16 && p.host === 'lin-a') {
      p.full.round_ns *= 1.5;
      p.bounded.round_ns *= 1.5;
    }
  }
  assert.equal(evaluate(pairs).verdict, 'DEFER');
});

test('bounded preferred only when it shows lower cold cost AND passes gates', () => {
  // Full arm pushed over the wake-ratio ceiling, bounded within it with
  // lower cold cost: GO with candidate 'bounded'.
  const pairs = fixture({ wakeRatioBounded: 0.9 });
  for (const p of pairs) p.full.wake_ns *= 1.2; // ratio 1.212 > 1.05
  const res = evaluate(pairs);
  assert.equal(res.verdict, 'GO');
  assert.equal(res.candidate, 'bounded');
});

test('bounded without lower cold cost does not win even when only FULL fails the RSS gate', () => {
  // Full fails the RSS gate (below 512 MiB); bounded passes its own RSS gate
  // but shows NO cold cost (tie, ratio 1.0 on Linux 16-worker hosts):
  // DEFER with a null candidate — the cold-cost priority is required for
  // bounded even when it is the only numerically-passing arm.
  const pairs = fixture({ wakeRatioBounded: 1.0 });
  for (const p of pairs) {
    if (p.os === 'linux' && p.workers === 16) {
      p.full.rss5 = p.none.rss5 - 400 * MIB;
      p.bounded.rss5 = p.none.rss5 - 600 * MIB;
    }
  }
  const res = evaluate(pairs);
  assert.equal(res.verdict, 'DEFER');
  assert.equal(res.candidate, null);
  const lin16 = res.cells.filter((c) => c.linux16);
  assert.ok(lin16.every((c) => !c.rss_ok_full && c.rss_ok_bounded));
  assert.ok(lin16.every((c) => !c.gate_full && c.gate_bounded));
});

test('any incomplete trimmed worker in ANY sample => INCONCLUSIVE, candidate null', () => {
  const pairs = fixture();
  // One single sample with a partially-trimmed worker count poisons the gate.
  pairs.find((p) => p.os === 'linux' && p.workers === 16).bounded.activated = 15;
  const res = evaluate(pairs);
  assert.equal(res.verdict, 'INCONCLUSIVE');
  assert.equal(res.candidate, null);
  assert.equal(res.activation, 'inconclusive');
  // Cells still report per-cell activation so the incomplete cell is visible.
  const bad = res.cells.find((c) => c.os === 'linux' && c.workers === 16);
  assert.equal(bad.activation_ok_bounded, false);
  // Fully-activated cells stay clean.
  assert.ok(res.cells.filter((c) => c !== bad).every((c) => c.activation_ok_full && c.activation_ok_bounded));
});

test('missing activation is INCONCLUSIVE, not DEFER or GO', () => {
  const res = evaluate(fixture({ noActivation: true }));
  assert.equal(res.verdict, 'INCONCLUSIVE');
  assert.equal(res.activation, 'inconclusive');
  const lin16 = res.cells.filter((c) => c.linux16);
  assert.ok(lin16.every((c) => !c.activation_ok_full && !c.activation_ok_bounded));
});

test('activation inconclusive overrides even when the numeric gates pass', () => {
  const res = evaluate(fixture({ noActivation: true }));
  assert.equal(res.verdict, 'INCONCLUSIVE');
  assert.equal(res.candidate, null);
  assert.equal(res.activation, 'inconclusive');
});

test('incomplete grid rejected: missing repeat', () => {
  const pairs = fixture();
  const bad = pairs.filter((p) => !(p.os === 'linux' && p.host === 'lin-a' && p.workers === 16 && p.repeat === 3));
  assert.throws(() => evaluate(bad), /missing repeat 3/);
});

test('incomplete grid rejected: missing host (2 hosts on windows)', () => {
  const pairs = fixture().filter((p) => p.host !== 'win-c');
  assert.throws(() => evaluate(pairs), /expected 3 hosts, got 2/);
});

test('the none arm must never trim', () => {
  const pairs = fixture();
  pairs[0].none.activated = 1;
  assert.throws(() => evaluate(pairs), /none arm must never trim/);
});

test('zero metrics rejected', () => {
  for (const path of [['none', 'rss5'], ['full', 'wake_ns'], ['bounded', 'round_ns']]) {
    const pairs = fixture();
    pairs[0][path[0]][path[1]] = 0;
    assert.throws(() => evaluate(pairs), /zero metric rejected/, path.join('.'));
  }
});

test("'|' in host rejected", () => {
  const pairs = fixture();
  pairs[0].host = 'lin|a';
  assert.throws(() => evaluate(pairs), /must not contain/);
});

test('duplicate sample rejected', () => {
  const pairs = fixture();
  pairs.push({ ...pairs[0] });
  assert.throws(() => evaluate(pairs), /duplicate cell sample/);
});

test('validation rejects bad shapes', () => {
  assert.throws(() => evaluate([]), /nonempty array/);
  assert.throws(() => evaluate([{ ...fixture()[0], os: 'darwin' }]), /os must be one of/);
  assert.throws(() => evaluate([{ ...fixture()[0], workers: 8 }]), /workers must be one of/);
  assert.throws(() => evaluate([{ ...fixture()[0], repeat: 10 }]), /repeat must be an integer/);
  const noArm = fixture()[0];
  delete noArm.bounded;
  assert.throws(() => evaluate([noArm]), /missing arm bounded/);
  const badField = fixture();
  badField[0].full.rss5 = NaN;
  assert.throws(() => evaluate(badField), /finite number/);
  const badAct = fixture();
  badAct[0].full.activated = badAct[0].workers + 1;
  assert.throws(() => evaluate(badAct), /activated/);
  const neg = fixture();
  neg[0].none.wake_ns = -1;
  assert.throws(() => evaluate(neg), /negative measurement/);
});

// ============================================================================
// Host-set rule: the same three hosts across ALL worker counts per OS.
// ============================================================================
test('swapping one host at one worker count is rejected', () => {
  const pairs = fixture();
  for (const p of pairs) {
    if (p.os === 'linux' && p.workers === 16 && p.host === 'lin-c') p.host = 'lin-d'; // lin-c swapped out at 16 only
  }
  assert.throws(() => evaluate(pairs), /host lin-d is not among the same three hosts/);
});

test('host sets must stay identical at every worker count (4-worker swap)', () => {
  const pairs = fixture();
  for (const p of pairs) {
    if (p.os === 'windows' && p.workers === 4 && p.host === 'win-b') p.host = 'win-z';
  }
  assert.throws(() => evaluate(pairs), /same three hosts/);
});

test('a 4th host added at one worker count is rejected', () => {
  const pairs = fixture();
  for (const p of pairs) {
    if (p.os === 'linux' && p.workers === 1 && p.host === 'lin-a') p.host = 'lin-extra';
  }
  assert.throws(() => evaluate(pairs), /same three hosts/);
});

// ============================================================================
// Asymmetric tests: the verdict must come from PAIRED per-repeat ratios
// (median of candidate/base ratios), NOT from the ratio of medians. Each
// fixture makes the two statistics disagree in one direction.
// ============================================================================
test('paired ratio passes while ratio-of-medians would fail => GO', () => {
  const pairs = fixture();
  // Per-repeat ratios alternate 1.515 and 0.505: their median is 1.01
  // (<= 1.05), but the ratio of the medians is 1.25 (> 1.05). A
  // ratio-of-medians implementation would wrongly DEFER.
  for (const p of pairs) {
    const big = p.repeat % 2 === 0;
    const scale = big ? 3 : 1;
    for (const arm of ['none', 'full', 'bounded']) {
      p[arm].wake_ns *= scale;
      p[arm].round_ns *= scale;
    }
    p.full.wake_ns *= big ? 1.5 : 0.5;
    p.full.round_ns *= big ? 1.5 : 0.5;
    p.bounded.wake_ns *= big ? 1.5 : 0.5;
    p.bounded.round_ns *= big ? 1.5 : 0.5;
  }
  const res = evaluate(pairs);
  const c = res.cells[0];
  // median of the paired per-repeat ratios (1.515 and 0.505) = 1.01 <= 1.05
  assert.ok(Math.abs(c.wake_full_vs_none - 1.01) < 1e-9, `paired median ratio was ${c.wake_full_vs_none}`);
  assert.equal(res.verdict, 'GO');
  assert.equal(res.candidate, 'full');
});

test('paired ratio fails while ratio-of-medians would pass => DEFER', () => {
  const pairs = fixture();
  // Base alternates 100000 / 1000 per repeat; the candidate is a constant
  // 2100. Per-repeat paired ratios are 2.1 and 0.021 -> their median is
  // 1.0605 > 1.05 => DEFER. But the RATIO OF MEDIANS is 2100 / 50500 ~
  // 0.0416 <= 1.05 => a ratio-of-medians implementation would wrongly GO.
  for (const p of pairs) {
    const base = p.repeat % 2 === 0 ? 100000 : 1000;
    p.none.wake_ns = base;
    p.none.round_ns = base;
    p.full.wake_ns = 2100; p.full.round_ns = 2100;
    p.bounded.wake_ns = 2100; p.bounded.round_ns = 2100;
  }
  const res = evaluate(pairs);
  const c = res.cells[0];
  assert.ok(Math.abs(c.wake_full_vs_none - 1.0605) < 1e-9, `paired median ratio was ${c.wake_full_vs_none}`);
  assert.equal(res.verdict, 'DEFER');
});

// ============================================================================
// Raw-record summary CLI (same script). RSS-only record contract: no mode,
// no resident field anywhere.
// ============================================================================
import { parseRawRecords, summarize, validateRecord, report, main, collectLine, BOUNDED_RELEASE_MAX_BYTES_PER_WORKER } from '../scripts/p660_idle.mjs';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const FEATS = {
  'production-fast': ['production-fast', 'internals', 'bench-internals'],
  production: ['production', 'internals', 'bench-internals'],
  mimalloc: ['production', 'internals', 'bench-internals'],
};

function record({ profile = 'production-fast', workers = 16, arm = 'full', repeat = 0,
  host = 'lin-a', os = 'linux', activated, trimNs = 500, rss, heartbeats, releases } = {}) {
  return {
    profile, workers, arm, os, host,
    cpu: 'AMD Ryzen 9 7950X', sha: 'deadbeef00000000', release: '6.8.0',
    conflict_delta: 0,
    requested: { profile, workers, arm },
    features: FEATS[profile], rustflags: profile === 'mimalloc' ? '--cfg rp2_mimalloc' : '',
    activated: arm === 'none' ? 0 : (activated ?? workers),
    rss: rss ?? [4_000_000_000, 4_000_000_000, 3_000_000_000],
    trim_ns: arm === 'none' ? 0 : trimNs,
    wake_ns: 1000, round_ns: 5000,
    heartbeats: heartbeats ?? Math.max(workers, 10),
    releases: releases ?? (arm === 'none' ? [0, 0, 0] : [1, 2, 3]),
    grants_before: [4, 5, 6], grants_after: [7, 8, 9],
    paths: [1, 2, 3],
    repeat,
  };
}

const line = (r) => `P660 ${r.profile} ${JSON.stringify(r)}`;

test('parseRawRecords + summarize: single JSON object with all required fields, no mode/resident', () => {
  const rs = [record(), record({ repeat: 1 }), record({ repeat: 2 })];
  const s = summarize(rs.map(line).join('\n'), 'production-fast', 16, 'full');
  assert.deepEqual(Object.keys(s),
    ['profile', 'workers', 'arm', 'conflict_delta', 'activated', 'rss', 'trim_ns', 'wake_ns',
     'round_ns', 'heartbeats', 'releases', 'grants_before', 'grants_after', 'paths', 'metadata']);
  assert.equal(s.profile, 'production-fast');
  assert.equal(s.workers, 16);
  assert.equal(s.arm, 'full');
  assert.equal('mode' in s, false);
  assert.equal('resident' in s, false);
  assert.equal(s.conflict_delta, 0);
  assert.equal(s.activated, 16);
  assert.equal(s.rss.length, 3);
  assert.equal(s.releases.length, 3);
  assert.equal(s.grants_before.length, 3);
  assert.equal(s.grants_after.length, 3);
  assert.equal(s.paths.length, 3);
  assert.equal(s.metadata.repeats, 3);
  assert.equal(s.metadata.sha, 'deadbeef00000000');
});

test('summarize takes elementwise medians across repeats', () => {
  const rs = [
    record({ repeat: 0, trimNs: 100 }),
    record({ repeat: 1, trimNs: 300 }),
    record({ repeat: 2, trimNs: 500 }),
  ];
  const s = summarize(rs.map(line).join('\n'), 'production-fast', 16, 'full');
  assert.equal(s.trim_ns, 300);
});

test('summarize: no matching records throws', () => {
  assert.throws(() => summarize(line(record()), 'production', 16, 'full'), /no raw records/);
});

test('strict validation: each invalid field is rejected', () => {
  // a valid mimalloc record passes
  validateRecord(record({ profile: 'mimalloc', arm: 'none' }));
  assert.throws(() => validateRecord({ ...record(), profile: 'mi' }), /profile: must be one of/);
  assert.throws(() => validateRecord({ ...record(), host: '' }), /host: must be a nonempty string/);
  assert.throws(() => validateRecord({ ...record(), sha: '' }), /sha: must be a nonempty string/);
  assert.throws(() => validateRecord({ ...record(), cpu: '' }), /cpu: must be a nonempty string/);
  assert.throws(() => validateRecord({ ...record(), conflict_delta: 1 }), /conflict_delta: must be 0/);
  assert.throws(() => validateRecord({ ...record(), requested: { ...record().requested, workers: 4 } }), /must agree with/);
  // retired fields mark a stale judge
  const modeRequested = record();
  modeRequested.requested = { ...modeRequested.requested, mode: 'timed' };
  assert.throws(() => validateRecord(modeRequested), /retired field/);
  assert.throws(() => validateRecord({ ...record(), resident: [0, 0, 0] }), /retired field/);
  assert.throws(() => validateRecord({ ...record({ arm: 'bounded', activated: 16 }), releases: [0, 0, 0] }), /contradicts releases/);
  assert.throws(() => validateRecord({ ...record({ arm: 'bounded', activated: 0 }), releases: [1, 0, 0] }), /contradicts releases/);
  assert.throws(() => validateRecord({ ...record(), features: ['production-fast'] }), /features: production-fast requires exactly/);
  assert.throws(() => validateRecord({ ...record(), rustflags: '--cfg rp2_mimalloc' }), /must not set/);
  assert.throws(() => validateRecord({ ...record({ profile: 'mimalloc', arm: 'none' }), rustflags: '' }), /mimalloc requires/);
  const noneTrim = record({ arm: 'none' });
  noneTrim.activated = 1;
  assert.throws(() => validateRecord(noneTrim), /none arm must never trim/);
  const noneTrimNs = record({ arm: 'none' });
  noneTrimNs.trim_ns = 5;
  assert.throws(() => validateRecord(noneTrimNs), /none arm never trims/);
  // the none arm must never release (any bucket nonzero)
  const noneReleases = record({ arm: 'none', releases: [1, 0, 0] });
  assert.throws(() => validateRecord(noneReleases), /none arm must never release/);
  assert.throws(() => validateRecord({ ...record({ activated: 17 }) }), /integer in \[0, workers=16\]/);
  assert.throws(() => validateRecord({ ...record(), rss: [1, 2] }), /rss: must be an array of 3 entries/);
  assert.throws(() => validateRecord({ ...record(), paths: [1, 2, -3] }), /paths\[2\]/);
  assert.throws(() => validateRecord({ ...record(), trim_ns: -1 }), /trim_ns: must be a finite nonnegative/);
  assert.throws(() => parseRawRecords('not a raw line\n'), /expected "P660/);
  assert.throws(() => parseRawRecords('P660 x {not json}\n'), /invalid JSON/);
});

test('zero and insufficient heartbeats rejected: integer >= workers (each worker beats)', () => {
  assert.throws(() => validateRecord({ ...record(), heartbeats: 0 }), /heartbeats: must be an integer >= workers \(16/);
  assert.throws(() => validateRecord({ ...record(), heartbeats: 1 }), /heartbeats: must be an integer >= workers \(16/);
  // below the worker count: some worker never beat
  assert.throws(() => validateRecord({ ...record({ workers: 4 }), heartbeats: 3 }), /integer >= workers \(4/);
  assert.throws(() => validateRecord({ ...record(), heartbeats: 16.5 }), /integer >= workers/);
  assert.throws(() => validateRecord({ ...record(), heartbeats: NaN }), /integer >= workers/);
  assert.doesNotThrow(() => validateRecord({ ...record({ workers: 4 }), heartbeats: 4 }));
  assert.doesNotThrow(() => validateRecord({ ...record(), heartbeats: 16 }));
});

test('bounded arm released bytes above 64 MiB per worker rejected; RSS change is NOT capped', () => {
  assert.equal(BOUNDED_RELEASE_MAX_BYTES_PER_WORKER, 64 * 1024 * 1024);
  // reported releases are bytes: 16 workers, releases sum 1025 MiB > 1024 MiB cap
  const tooBig = record({ arm: 'bounded', workers: 16, releases: [500 * 1024 * 1024, 525 * 1024 * 1024, 0] });
  assert.throws(() => validateRecord(tooBig), /reported .* released bytes, above the .* byte budget \(64 MiB x 16 workers\)/);
  // 4 workers cap at 256 MiB
  assert.doesNotThrow(() => validateRecord(record({ arm: 'bounded', workers: 4, releases: [128 * 1024 * 1024, 128 * 1024 * 1024, 0] })));
  assert.throws(() => validateRecord(record({ arm: 'bounded', workers: 4, releases: [128 * 1024 * 1024, 129 * 1024 * 1024, 0] })), /64 MiB x 4 workers/);
  // 1 worker cap at 64 MiB
  assert.doesNotThrow(() => validateRecord(record({ arm: 'bounded', workers: 1, releases: [64 * 1024 * 1024, 0, 0] })));
  assert.throws(() => validateRecord(record({ arm: 'bounded', workers: 1, releases: [64 * 1024 * 1024 + 1, 0, 0] })), /64 MiB x 1 workers/);
  // arbitrary RSS change is allowed on a bounded record: the RSS difference
  // is never capped (the OS may reclaim unrelated memory)
  assert.doesNotThrow(() => validateRecord(record({
    arm: 'bounded', workers: 1, releases: [1, 0, 0],
    rss: [4_000_000_000, 4_000_000_000, 4_000_000_000 - 1025 * 1024 * 1024],
  })));
  assert.doesNotThrow(() => validateRecord(record({
    arm: 'bounded', workers: 16, releases: [1, 0, 0],
    rss: [1_000_000, 1_000_000, 5_000_000_000], // RSS even RISING is fine
  })));
});

test('controls run the none arm only (profile mixing guard)', () => {
  assert.throws(() => validateRecord(record({ profile: 'production', arm: 'full' })), /production control runs the none arm only/);
  assert.doesNotThrow(() => validateRecord(record({ profile: 'production', arm: 'none' })));
  assert.throws(() => validateRecord(record({ profile: 'mimalloc', arm: 'full', activated: 16 })), /mimalloc control runs the none arm only/);
  assert.doesNotThrow(() => validateRecord(record({ profile: 'mimalloc', arm: 'none' })));
});

test('collectLine rejects a judge that still reports mode', () => {
  const child = record();
  const meta = { os: 'linux', host: 'lin-a', cpu: child.cpu, sha: child.sha, release: child.release, repeat: 0, profile: 'production-fast', workers: 16, arm: 'full' };
  assert.doesNotThrow(() => collectLine(child, meta, 't'));
  // a stale judge that carries mode in `requested` disagrees with the 3-arg contract
  const stale = { ...child, requested: { ...child.requested, mode: 'timed' } };
  assert.throws(() => collectLine(stale, meta, 't'), /retired field/);
  const staleArg = { ...child, requested: { ...child.requested, workers: 4 } };
  assert.throws(() => collectLine(staleArg, meta, 't'), /must agree with the collection identity|requested\.workers/);
});

test('collect rejects a mode flag (mode left the collection contract)', async () => {
  const { collect } = await import('../scripts/p660_idle.mjs');
  assert.throws(() => collect({
    bin: 'bin/p660_idle-production-fast', profile: 'production-fast', workers: 16, arm: 'full',
    mode: 'timed', repeat: 0, os: 'linux', host: 'h', cpu: 'c', sha: 's', release: 'r', out: 'o',
  }), /mode is no longer part of the collection contract/);
});

test('summarize rejects records disagreeing on metadata', () => {
  const rs = [record(), record({ repeat: 1, host: 'lin-b' })];
  assert.throws(() => summarize(rs.map(line).join('\n'), 'production-fast', 16, 'full'), /disagree on metadata host/);
});

test('CLI judge: positional profile workers arm (exactly three), trimmed worker count, stdout single JSON without mode', () => {
  const dir = mkdtempSync(join(tmpdir(), 'p660-'));
  const raw = join(dir, 'raw.log');
  const rs = [record(), record({ repeat: 1 }), record({ arm: 'none' })];
  writeFileSync(raw, rs.map(line).join('\n') + '\n');
  const withRaw = (args) => spawnSync(process.execPath, [join('scripts', 'p660_idle.mjs'), '--raw', raw, ...args], { encoding: 'utf8' });
  // judge form via stdin — EXACTLY three positional args
  const viaStdin = spawnSync(process.execPath, [join('scripts', 'p660_idle.mjs'), 'production-fast', '16', 'full'], { encoding: 'utf8', input: rs.map(line).join('\n') + '\n' });
  assert.equal(viaStdin.status, 0, viaStdin.stderr);
  const out = JSON.parse(viaStdin.stdout);
  assert.equal(Object.keys(out).length, 15); // 14 summary fields + metadata
  assert.equal('mode' in out, false);
  assert.equal('resident' in out, false);
  assert.equal(out.activated, 16);
  // leading zeros / whitespace in the worker count are trimmed
  const trimmed = spawnSync(process.execPath, [join('scripts', 'p660_idle.mjs'), 'production-fast', ' 016 ', 'full'], { encoding: 'utf8', input: rs.map(line).join('\n') + '\n' });
  assert.equal(trimmed.status, 0, trimmed.stderr);
  assert.equal(JSON.parse(trimmed.stdout).workers, 16);
  assert.equal(withRaw(['production-fast', '16', 'full']).status, 0);
  assert.equal(withRaw(['production-fast', '16', 'none']).status, 0);
  assert.equal(withRaw(['bogus', '16', 'full']).status, 2);
  assert.equal(withRaw(['production-fast', '8', 'full']).status, 2);
  // four positional args (the old mode-bearing form) is a usage error
  assert.equal(withRaw(['production-fast', '16', 'full', 'timed']).status, 2);
  rmSync(dir, { recursive: true, force: true });
});

// Full FIVE-series fixture: production-fast x {none, full, bounded} plus the
// production and mimalloc controls (none only, untrimmed). Controls
// deliberately carry a DIFFERENT none rss5 than production-fast: if the
// report still mixed profiles, the control's none would overwrite the
// production-fast none pair and the RSS gate (hence the GO verdict) would
// collapse.
function fullGridLines({ hosts = HOSTS } = {}) {
  const lines = [];
  for (const [os, hs] of Object.entries(hosts)) {
    for (const host of hs) {
      for (const w of WORKERS) {
        for (let r = 0; r < REPEATS; r++) {
          for (const arm of ['none', 'full', 'bounded']) {
            // full cuts 600 MiB (>= the 512 MiB criterion); bounded respects
            // its 64 MiB-per-worker release budget so the record validates.
            const rssCut = arm === 'none' ? 0
              : arm === 'full' ? 600 * MIB : 64 * MIB * w;
            const before = arm === 'bounded' ? 3_000_000_000 : 4_000_000_000;
            lines.push(line(record({ os, host, workers: w, repeat: r, arm, rss: [before, before, before - rssCut] })));
          }
          lines.push(line(record({ os, host, workers: w, repeat: r, profile: 'production', arm: 'none', rss: [4_000_000_000, 4_000_000_000, 2_900_000_000] })));
          lines.push(line(record({ os, host, workers: w, repeat: r, profile: 'mimalloc', arm: 'none', rss: [4_000_000_000, 4_000_000_000, 2_800_000_000] })));
        }
      }
    }
  }
  return lines;
}

test('report derives CSV and tables from the full FIVE-series schedule; --check detects staleness', () => {
  const dir = mkdtempSync(join(tmpdir(), 'p660-'));
  const raw = join(dir, 'raw.log');
  const csv = join(dir, 'summary.csv');
  const tables = join(dir, 'tables.md');
  const lines = fullGridLines();
  writeFileSync(raw, lines.join('\n') + '\n');
  const { csv: csvText, tables: tablesText, verdict, pilot } = report(readFileSync(raw, 'utf8'));
  assert.equal(verdict, 'GO');
  assert.equal(pilot, true);
  assert.match(csvText, /^os,host,cpu,sha,profile/);
  // 18 cells (2 OS x 3 hosts x 3 workers) x 10 repeats x 5 series = 900 raw rows
  const csvLines = csvText.split('\n');
  assert.equal(csvLines.filter((l) => /^linux|^windows/.test(l)).length, 900);
  // derived gate-median section: header + 18 cells
  assert.equal(csvLines.filter((l) => l.startsWith('gate,')).length, 19);
  assert.ok(csvLines.some((l) => l.startsWith('gate,linux,lin-a,16,')));
  // verdict/medians are in the CSV, not just the tables — and the pilot
  // non-promotable marker is present in BOTH
  assert.ok(csvLines.includes('verdict,GO'));
  assert.ok(csvLines.includes('candidate,full'));
  assert.ok(csvLines.includes('activation,ok'));
  assert.ok(csvLines.includes('pilot,non-promotable'));
  // no residency section survived the RSS-only contract
  assert.ok(!csvLines.some((l) => l.startsWith('resident,')));
  assert.ok(!csvText.includes('unmatched_residual_signed_bytes'));
  assert.match(tablesText, /\| os \| host \| workers \|/);
  assert.match(tablesText, /verdict: GO \(PILOT — non-promotable\)/);
  assert.match(tablesText, /candidate: full/);
  assert.match(tablesText, /PILOT/);
  assert.match(tablesText, /NON-PROMOTABLE/);
  writeFileSync(csv, csvText);
  writeFileSync(tables, tablesText);
  assert.equal(main(['--raw', raw, '--csv', csv, '--tables', tables, '--check']), 0);
  writeFileSync(csv, csvText.replace('3,', '9,'));
  assert.equal(main(['--raw', raw, '--csv', csv, '--check']), 1);
  rmSync(dir, { recursive: true, force: true });
});

test('correct count/byte column labels in the derived CSV', () => {
  const lines = fullGridLines();
  const { csv } = report(lines.join('\n'));
  const head = csv.split('\n')[0];
  for (const col of ['rss_before_bytes', 'rss_after_bytes', 'rss_after_5s_bytes',
    'releases_large_bytes', 'releases_region_bytes', 'releases_pool_bytes',
    'grants_before_large_bytes', 'grants_before_region_bytes', 'grants_before_pool_bytes',
    'grants_after_large_bytes', 'grants_after_region_bytes', 'grants_after_pool_bytes',
    'paths_decay_hits_count', 'paths_refills_count', 'paths_full_release_bytes']) {
    assert.ok(head.includes(col), `missing column label ${col}`);
  }
  // the old wrong labels are gone: the third paths entry is BYTES (full
  // release), not a refill count, and grants are bytes, not counts
  for (const bad of ['paths_decay,', 'paths_hits,', 'paths_refills,', 'grants_before_large,', 'grants_after_pool,']) {
    assert.ok(!head.includes(bad), `stale column label ${bad}`);
  }
});

test('report rejects duplicate records (append-only: no overwrite)', () => {
  const lines = fullGridLines();
  lines.push(line(record())); // exact duplicate of an existing identity
  assert.throws(() => report(lines.join('\n')), /duplicate record/);
});

test('report rejects sha drift ANYWHERE in the log (global, not per host)', () => {
  const lines = fullGridLines();
  // drift on a WINDOWS host must still reject the whole log
  const idx = lines.findIndex((l) => l.includes('"os":"windows"'));
  lines[idx] = lines[idx].replace('"sha":"deadbeef00000000"', '"sha":"cafebabe00000000"');
  assert.throws(() => report(lines.join('\n')), /sha pinning: the whole log must carry exactly one sha, got 2 distinct values/);
  // and the same-sha case passes
  assert.doesNotThrow(() => report(fullGridLines().join('\n')));
});

test('report rejects os-release drift within a host', () => {
  const lines = fullGridLines();
  lines[7] = lines[7].replace('"release":"6.8.0"', '"release":"6.9.0"');
  assert.throws(() => report(lines.join('\n')), /os-release pinning: host linux\|lin-a reports 2 distinct release values/);
});

test('report rejects an incomplete schedule (missing a control record)', () => {
  const lines = fullGridLines().filter((l) => !l.includes('"profile":"mimalloc"'));
  assert.throws(() => report(lines.join('\n')), /incomplete schedule: missing mimalloc/);
});

test("GitHub RUNNER_OS casing ('Linux'/'Windows') is normalized to the grid axis", () => {
  const r = record({ os: 'Windows', host: 'win-a' });
  const s = summarize([line(r)].join('\n'), 'production-fast', 16, 'full');
  assert.equal(s.metadata.os, 'windows');
});

// ============================================================================
// Schedule contract (five timed records per cell repeat).
// ============================================================================
import { SCHEDULE, verifySchedule } from '../scripts/p660_idle.mjs';

test('schedule: three production-fast arms + two untrimmed controls per (workers, repeat)', () => {
  const pf = SCHEDULE.filter((s) => s.profile === 'production-fast');
  assert.deepEqual([...new Set(pf.map((s) => s.arm))].sort(), ['bounded', 'full', 'none']);
  const controls = SCHEDULE.filter((s) => s.profile !== 'production-fast');
  assert.deepEqual([...new Set(controls.map((s) => s.profile))].sort(), ['mimalloc', 'production']);
  assert.ok(controls.every((s) => s.arm === 'none'));
  // FIVE records per (workers, repeat), no mode axis anywhere
  assert.equal(SCHEDULE.length, WORKERS.length * REPEATS * 5);
  assert.ok(SCHEDULE.every((s) => !('mode' in s)));
});

test('verifySchedule requires all five series per cell', () => {
  const cell = [];
  for (let r = 0; r < REPEATS; r++) {
    for (const item of SCHEDULE) {
      if (item.workers !== 16 || item.repeat !== r) continue;
      cell.push(line(record({
        profile: item.profile, workers: item.workers, arm: item.arm, repeat: r,
        trimNs: item.arm === 'none' ? 0 : 500,
        activated: item.arm === 'none' ? 0 : 16,
      })));
    }
  }
  assert.doesNotThrow(() => verifySchedule(parseRawRecords(cell.join('\n'))));
  const missing = parseRawRecords(cell.join('\n')).filter((r) =>
    !(r.profile === 'production' && r.repeat === 4));
  assert.throws(() => verifySchedule(missing), /incomplete schedule.*production\|linux\|lin-h\|16\|none\|4|incomplete schedule/);
});

// ============================================================================
// Cargo-free contract: the collect and aggregate steps of the P660 workflow
// measure and derive only; all building happens in the dedicated build step.
// ============================================================================
test('p660_idle.yml collect/aggregate steps are cargo-free', () => {
  const wf = readFileSync(join('.github', 'workflows', 'p660_idle.yml'), 'utf8');
  const grab = (namePrefix) => {
    const i = wf.indexOf(`- name: ${namePrefix}`);
    assert.ok(i >= 0, `step ${namePrefix} not found`);
    const next = wf.indexOf('      - ', i + 10);
    return wf.slice(i, next === -1 ? wf.length : next);
  };
  for (const name of ['collect (script collect CLI',
                      'merge six host logs and derive csv + tables (same script)',
                      'recheck derived outputs']) {
    const block = grab(name);
    assert.doesNotMatch(block, /\bcargo\b|\brustc\b/, `step "${name}" must not invoke cargo/rustc`);
    assert.match(block, /node /, `step "${name}" must drive the node script`);
  }
  // The workflow's collect step still carries the removed --mode flag or a
  // stale 4-args judge name: the RSS-only Round 3 contract removed the mode
  // axis from both the collect CLI and the judge's positional args.
  const collectBlock = grab('collect (script collect CLI');
  assert.doesNotMatch(collectBlock, /--mode /, 'collect must not pass --mode any more');
  assert.doesNotMatch(collectBlock, /4 args/, 'collect step name must not promise a 4-arg judge any more');
});
