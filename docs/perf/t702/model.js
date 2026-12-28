#!/usr/bin/env node
'use strict';
/*
 * Task #702 — standalone decision model (no dependencies, Node >= 14, ESM).
 * Preregistration: docs/perf/T702_MODEL_PREREG.md.
 *
 * Faithfully replays the g1_wild_judge seeded operation streams through:
 *   - CURRENT  : magazine depth 16, floor K = [8,8,8,8,8,8,7] (classes 0..6)
 *   - CANDIDATE: magazine depth 32, floor K = [7,7,7,7,7,7,6] (classes 0..6)
 *
 * Judge parameters (examples/g1_wild_judge/enabled.rs):
 *   - scale: `a.get(4).map_or(1.0, ...)` — default 1.0 (enabled.rs:261);
 *     the model runs every scenario at scale 1.0.
 *   - seed:  `let r = scenarios::Rng(seed | 1);` (enabled.rs:295); the
 *     preregistered seeds 1,3,5,7,9,11,13,15 are odd, so seed|1 == seed.
 *
 * Production paths modeled (crates/core/sefer-registry/src/registry/heap_core/):
 *   free:  dealloc_own_thread_with_base -> push while count < FREE_PARK_CAP
 *          (== full_depth, pinned by the depot_bytes const-assert's sibling);
 *          at full depth -> free_magazine_park: floor `depot_park`, then the
 *          overflow steady lane `park_simple`, then the generic
 *          `park_overflow` (budget/ring-cap refusal => latch + starve);
 *          free_magazine_full fallback: half-flush the OLDEST half to the
 *          substrate, then magazine_compact_push copies the NEWER half down
 *          (`remaining = depth - flush_n` reference copies — reported
 *          separately from the successful-park keep_newest copies).
 *   alloc: magazine pop; on a miss refill_magazine_slow -> depot_reload_tick
 *          (floor newest, then overflow newest reload_overflow), else a
 *          segment refill `refill_class_bump` of `refill_want` blocks.
 *          ASSUMPTION (documented): under the candidate the segment refill
 *          want stays capped at XFER_CAP = 16
 *          (refill_want = min(FREE_PARK_CAP, XFER_CAP), tcache.rs:174), so a
 *          candidate reload/refill fills 16 blocks, not 32.
 *   overflow decay: depot_tick / depot_decay (epochs EPOCH_MIN = 256,
 *          DECAY_WORK = 4, end_epoch low-water debt), shared 1 MiB budget
 *          (DEFAULT_DEPOT_BUDGET_BYTES), per-class ring caps
 *          cap_for(budget, c), starvation latch + reopen. end_epoch ORs
 *          `parked_in_epoch` with the floor-parked marks exactly as
 *          depot_overflow.rs:668-685 (`parked = self.parked_in_epoch |
 *          floor_parked`), so overflow parks count as epoch activity.
 *
 * Reporting: ALL 18 depot classes (16 B .. 1024 B) get CSV rows — including
 * grow1k's class 1024 B — but the POOLED row sums only the preregistered
 * first seven classes (16..144 B).
 *
 * Usage:  node model.js [--check]
 *   default: run the full matrix and write summary.csv next to this file.
 *   --check: regenerate the CSV in memory and compare with the existing file
 *            WITHOUT writing; exit 1 on mismatch, 0 on match.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const __dirname = path.dirname(fileURLToPath(import.meta.url));

/* ------------------------------------------------------------------ *
 * Size-class scheme (crates/primitives/size-classes + sefer-segment
 * support/size_classes.rs): MIN_BLOCK=16, growth (5,4), GEO_COUNT=40,
 * EXTRAS = [256,512,1024,2048,4096,6144,8192,12288,16384].
 * ------------------------------------------------------------------ */
function buildTable() {
  const t = [16];
  let prev = 16;
  for (let i = 1; i < 40; i++) {
    let v = Math.ceil((prev * 5) / 4);
    v = Math.ceil(v / 16) * 16;
    if (v <= prev) v = prev + 16;
    t.push(v);
    prev = v;
  }
  for (const e of [256, 512, 1024, 2048, 4096, 6144, 8192, 12288, 16384]) t.push(e);
  t.sort((a, b) => a - b);
  return t;
}
const TABLE = buildTable();
const S2C_MAX = TABLE[TABLE.length - 1];
function classFor(size) {
  if (size > S2C_MAX) return -1; // dedicated-segment large/huge path
  for (let c = 0; c < TABLE.length; c++) if (TABLE[c] >= size) return c;
  return -1;
}

/* ------------------------------------------------------------------ *
 * Constants (tcache.rs / depot.rs / depot_overflow.rs / depot_paths.rs)
 * ------------------------------------------------------------------ */
const XFER_CAP = 16;               // both variants transfer 16 (prereg)
const REFILL_BYTE_BUDGET = 64 * 1024;
const DEPOT_CLASSES = 18;          // table entries <= 1024 (asserted below)
const DEPOT_K_MAX = 8;
const EPOCH_MIN = 256;
const DECAY_WORK = 4;
const INGRESS_PERIOD = 128 / XFER_CAP; // 8
const DEFAULT_DEPOT_BUDGET = 1024 * 1024;
const GIB = 1073741824;
const WILD_CAP = 256 * 1048576;
const SLOTS = 50000;

const SMALL8 = [8, 8, 8, 8, 8, 8, 7, 1]; // depot.rs `small`
function floorK(variant, c) {
  if (c >= DEPOT_CLASSES) return 0;
  if (variant === 'current') return c < 8 ? SMALL8[c] : 2;
  if (c < 6) return 7;      // candidate: classes 0..6 become [7,...,7,6]
  if (c === 6) return 6;
  return c < 8 ? SMALL8[c] : 2; // classes 7..17 unchanged
}
function depthFor(variant, c) {
  return c <= 6 && variant === 'candidate' ? 32 : 16;
}

/* Static invariants mirroring the crate's compile-time asserts. */
function staticChecks(variant) {
  const errs = [];
  const prefix = [16, 32, 48, 64, 80, 112, 144, 192];
  prefix.forEach((s, i) => { if (TABLE[i] !== s) errs.push(`TABLE[${i}] != ${s}`); });
  if (TABLE[DEPOT_CLASSES - 1] !== 1024) errs.push('TABLE[DEPOT_CLASSES-1] != 1024');
  let floorBytes = 0;
  for (let c = 0; c < DEPOT_CLASSES; c++) floorBytes += TABLE[c] * XFER_CAP * floorK(variant, c);
  if (variant === 'current' && floorBytes !== 241408) errs.push(`depot floor bytes ${floorBytes} != 241408`);
  if (variant === 'candidate') {
    let d = 0;
    for (let c = 0; c < DEPOT_CLASSES; c++) d += TABLE[c] * XFER_CAP * floorK('candidate', c);
    d = 241408 - d;
    const want = XFER_CAP * (16 + 32 + 48 + 64 + 80 + 112 + 144);
    if (d !== want) errs.push(`candidate floor delta ${d} != ${want}`);
  }
  for (let c = 0; c < DEPOT_CLASSES; c++) {
    const bs = TABLE[c];
    const depth = depthFor(variant, c);
    const park = Math.max(1, Math.min(Math.floor(REFILL_BYTE_BUDGET / bs), depth));
    if (park !== depth) errs.push(`FREE_PARK_CAP[c=${c}] ${park} != full_depth ${depth}`);
    // documented assumption: candidate segment refill want stays 16
    if (Math.min(park, XFER_CAP) !== 16) errs.push(`refill_want[c=${c}] != 16`);
    if (floorK(variant, c) > DEPOT_K_MAX) errs.push(`K[c=${c}] > DEPOT_K_MAX`);
  }
  return errs;
}

/* ------------------------------------------------------------------ *
 * Judge RNG — scenarios.rs `Rng(seed | 1)`: xorshift64, then
 * multiply by 0x2545F4914F6CDD1D (mod 2^64).
 * ------------------------------------------------------------------ */
const U64 = 0xFFFFFFFFFFFFFFFFn;
class Rng {
  constructor(seed) { this.s = BigInt(seed | 1); }
  next() {
    let x = this.s;
    x ^= x >> 12n;
    x ^= (x << 25n) & U64;
    x ^= x >> 27n;
    this.s = x;
    return (x * 0x2545F4914F6CDD1Dn) & U64;
  }
  below(n) { return Number(((this.next() >> 32n) * BigInt(n)) >> 32n); }
  logSize(lo, hi) {
    const a = Math.log(lo), b = Math.log(hi);
    const u = Number(this.next() >> 11n) / 9007199254740992; // 2^53
    let v = Math.trunc(Math.exp(a + (b - a) * u));
    if (v < lo) v = lo;
    if (v > hi) v = hi;
    return v;
  }
}

/* ------------------------------------------------------------------ *
 * Heap model — one judge process = one owner thread = one heap slot.
 * ------------------------------------------------------------------ */
class Heap {
  constructor(variant, budget) {
    this.variant = variant;
    this.budget = budget;
    this.count = new Array(DEPOT_CLASSES).fill(0);
    this.slots = [];
    this.floor = new Array(DEPOT_CLASSES).fill(0);
    this.limit = new Array(DEPOT_CLASSES).fill(0);
    this.ovfHint = new Array(DEPOT_CLASSES).fill(0);
    this.markFloor = new Array(DEPOT_CLASSES).fill(0);
    this.markTick = new Array(DEPOT_CLASSES).fill(0);
    this.ringLen = new Array(DEPOT_CLASSES).fill(0);
    this.cap = new Array(DEPOT_CLASSES).fill(0);
    this.low = new Array(DEPOT_CLASSES).fill(0);
    this.debt = new Array(DEPOT_CLASSES).fill(0);
    this.recBytes = new Array(DEPOT_CLASSES).fill(0);
    // per-class metrics
    this.parks = new Array(DEPOT_CLASSES).fill(0);          // successful floor+overflow parks (records)
    this.reloads = new Array(DEPOT_CLASSES).fill(0);        // floor+overflow reloads (records)
    this.segRefills = new Array(DEPOT_CLASSES).fill(0);     // segment refill calls
    this.parkKeepCopies = new Array(DEPOT_CLASSES).fill(0); // keep_newest refs per successful park
    this.fallbackFlushes = new Array(DEPOT_CLASSES).fill(0);// free_magazine_full half-flushes
    this.fallbackCopies = new Array(DEPOT_CLASSES).fill(0); // magazine_compact_push newer-half refs
    this.decayRecords = new Array(DEPOT_CLASSES).fill(0);   // pop_oldest decay records
    // shared overflow control
    this.bytes = 0;
    this.events = 0;
    this.epochLen = EPOCH_MIN;
    this.debtMask = 0;
    this.starved = 0;
    this.parkedInEpoch = 0;
    this.armed = 0;
    this.reloadsSinceIngress = 0;
    for (let c = 0; c < DEPOT_CLASSES; c++) {
      this.recBytes[c] = TABLE[c] * XFER_CAP;
      this.cap[c] = Math.floor(this.budget / this.recBytes[c]);
      this.limit[c] = floorK(variant, c) + this.cap[c]; // bind_depot: open_limit
      this.slots[c] = [];
    }
    this.errs = [];
  }

  depth(c) { return depthFor(this.variant, c); }

  alloc(c) {
    if (this.count[c] > 0) { this.count[c]--; return; }
    if (this.floor[c] > 0) { // floor reload (depot_reload_tick's floor arm)
      this.floor[c]--; this.reloads[c]++;
      this.count[c] = XFER_CAP; this.count[c]--; return;
    }
    if (this.ovfHint[c]) {
      const n = this.ringLen[c];
      if (n > 0) { // reload_overflow (+ tick)
        this.ringLen[c] = n - 1;
        this.bytes -= this.recBytes[c];
        if (this.low[c] > n - 1) this.low[c] = n - 1;
        this.setDebt(c, Math.min(this.debt[c], n - 1));
        this.ovfHint[c] = n - 1 > 0 ? 1 : 0;
        this.reloads[c]++;
        this.reloadsSinceIngress++;
        if (this.reloadsSinceIngress >= INGRESS_PERIOD) this.reloadsSinceIngress = 0;
        this.reopenStarved();
        this.count[c] = XFER_CAP; this.count[c]--;
        this.depotTick();
        return;
      }
      this.ovfHint[c] = 0; // ring empty: hint re-synced, fall to refill
    }
    if (this.markTick[c]) { // depot_may_tick / depot_segment_tick
      if (this.bytes === 0) { this.armed &= ~(1 << c); this.markTick[c] = 0; }
      else this.depotTick();
    }
    this.segRefills[c]++;
    this.count[c] = Math.min(XFER_CAP, this.depth(c)); // refill_want, then one pop
    this.count[c]--;
  }

  setDebt(c, d) {
    this.debt[c] = d;
    if (d === 0) this.debtMask &= ~(1 << c);
    else this.debtMask |= 1 << c;
  }

  reopenStarved() {
    if (this.starved === 0) return;
    let ready = 0;
    for (let c = 0; c < DEPOT_CLASSES; c++) {
      if (!(this.starved & (1 << c))) continue;
      if (this.bytes + this.recBytes[c] <= this.budget && this.ringLen[c] < this.cap[c]) ready |= 1 << c;
    }
    this.starved &= ~ready;
    for (let c = 0; c < DEPOT_CLASSES; c++) {
      if (ready & (1 << c)) this.limit[c] = floorK(this.variant, c) + this.cap[c];
    }
  }

  depotTick() {
    if (this.bytes === 0) return;
    this.events++;
    if (this.events >= this.epochLen || this.debtMask !== 0) this.depotDecay();
  }

  depotDecay() {
    if (this.events >= Math.max(this.epochLen, EPOCH_MIN)) {
      // end_epoch (depot_overflow.rs:668): parked = parked_in_epoch | floor marks
      let floorParked = 0;
      for (let c = 0; c < DEPOT_CLASSES; c++) {
        if (this.markFloor[c]) floorParked |= 1 << c;
        this.markFloor[c] = 0;
      }
      const parked = this.parkedInEpoch | floorParked;
      let total = 0;
      for (let c = 0; c < DEPOT_CLASSES; c++) {
        const d = (parked & (1 << c)) === 0
          ? Math.min(Math.ceil(this.low[c] / 2), this.ringLen[c])
          : 0;
        this.setDebt(c, d);
        this.low[c] = this.ringLen[c];
        total += this.ringLen[c];
      }
      this.parkedInEpoch = 0;
      this.events = 0;
      this.epochLen = Math.max(2 * total, EPOCH_MIN);
    }
    let work = 0;
    while (work < DECAY_WORK && this.debtMask !== 0) {
      const c = ctz32(this.debtMask);
      // pop_oldest: the record leaves to the substrate (NOT a reload)
      this.ringLen[c]--;
      this.bytes -= this.recBytes[c];
      if (this.low[c] > this.ringLen[c]) this.low[c] = this.ringLen[c];
      this.setDebt(c, this.debt[c] - 1);
      this.decayRecords[c]++;
      work++;
    }
    this.reopenStarved();
  }

  /* free side: dealloc_own_thread_with_base -> push / park / half-flush */
  free(c) {
    const depth = this.depth(c);
    const cnt = this.count[c];
    if (cnt < depth) { // push (FREE_PARK_CAP == full_depth, asserted)
      this.slots[c][cnt] = 0;
      this.count[c] = cnt + 1;
      return;
    }
    const K = floorK(this.variant, c);
    const keep = depth - XFER_CAP; // kept_after_park: 0 (current) / 16 (candidate)
    if (this.floor[c] < this.limit[c]) { // depot_may_park
      if (this.floor[c] < K) { // floor park (depot.depot_park)
        this.floor[c]++;
        this.parks[c]++;
        this.markFloor[c] = 1;
        this.parkKeepCopies[c] += keep;
        this.slots[c][keep] = 0;
        this.count[c] = keep + 1;
        this.checkInv(c);
        return;
      }
      // overflow park: steady lane park_simple, else generic park_overflow
      const n = this.ringLen[c];
      const mb = this.recBytes[c];
      const steadyOk = n > 0 && n + 1 < this.cap[c] && this.bytes + mb <= this.budget
        && this.debtMask === 0 && this.events + 1 < this.epochLen;
      let ok = steadyOk;
      if (!ok) { // generic park: budget / ring-cap checks (reservation assumed ok)
        ok = this.bytes + mb <= this.budget && n < this.cap[c];
      }
      if (ok) {
        this.bytes += mb;
        this.ringLen[c] = n + 1;
        this.parkedInEpoch |= 1 << c;
        this.parks[c]++;
        this.ovfHint[c] = 1;
        if (steadyOk) this.events++; // park_simple folds the tick's event
        else {
          if (n + 1 >= this.cap[c]) { this.limit[c] = this.floor[c]; this.starved |= 1 << c; }
          if (n === 0) { // arm every depot class's segment-refill tick
            for (let k = 0; k < DEPOT_CLASSES; k++) this.markTick[k] = 1;
            this.armed = (1 << DEPOT_CLASSES) - 1;
          }
          this.depotTick();
        }
        this.parkKeepCopies[c] += keep;
        this.slots[c][keep] = 0;
        this.count[c] = keep + 1;
        this.checkInv(c);
        return;
      }
      // refusal: latch + starve, fall through to free_magazine_full
      this.limit[c] = this.floor[c];
      this.starved |= 1 << c;
    }
    // free_magazine_full fallback: half-flush the OLDEST half (flush_n) to
    // the substrate, then magazine_compact_push copies the NEWER half down
    // (`remaining = depth - flush_n` reference copies) and pushes.
    const flushed = depth >> 1;
    const remaining = depth - flushed;
    this.fallbackFlushes[c]++;
    this.fallbackCopies[c] += remaining;
    const s = this.slots[c];
    for (let i = 0; i < remaining; i++) s[i] = s[i + flushed];
    s[remaining] = 0;
    this.count[c] = remaining + 1;
    this.checkInv(c);
  }

  checkInv(c) {
    if (this.count[c] > this.depth(c)) this.errs.push(`count>depth c=${c}`);
    if (this.floor[c] > floorK(this.variant, c)) this.errs.push(`floor>K c=${c}`);
    if (this.ringLen[c] > this.cap[c]) this.errs.push(`ring>cap c=${c}`);
    if (this.bytes < 0) this.errs.push('negative overflow bytes');
  }

  bytesConsistent() {
    let sum = 0;
    for (let c = 0; c < DEPOT_CLASSES; c++) sum += this.ringLen[c] * this.recBytes[c];
    return sum === this.bytes;
  }

  /* End-of-run conservation per class (teardown: live == 0):
   * (1) supplied - fallbackFlushed - decayBlocks == count + 16*(floor+ring)
   *     supplied = 16 * segRefills (external inflow; reloads are internal).
   * (2) parks - reloads - decayRecords == floor + ring   (records).
   * Both identities hold because flushed/decayed blocks are never
   * re-supplied by the model's segment refills. */
  conservationChecks() {
    for (let c = 0; c < DEPOT_CLASSES; c++) {
      const supplied = XFER_CAP * this.segRefills[c];
      const flushed = (this.depth(c) >> 1) * this.fallbackFlushes[c]
        + XFER_CAP * this.decayRecords[c];
      const resident = this.count[c] + XFER_CAP * (this.floor[c] + this.ringLen[c]);
      if (supplied - flushed !== resident) {
        this.errs.push(`conservation blocks c=${c}: ${supplied}-${flushed} != ${resident}`);
      }
      if (this.parks[c] - this.reloads[c] - this.decayRecords[c] !== this.floor[c] + this.ringLen[c]) {
        this.errs.push(`conservation records c=${c}: ${this.parks[c]}-${this.reloads[c]}-${this.decayRecords[c]} != ${this.floor[c]}+${this.ringLen[c]}`);
      }
    }
  }
}

function ctz32(x) {
  let n = 0;
  while ((x & 1) === 0) { x >>>= 1; n++; }
  return n;
}

/* ------------------------------------------------------------------ *
 * Judge workload replay (examples/g1_wild_judge, scale = 1.0)
 * ------------------------------------------------------------------ */
function makeOps(variant) {
  const h = new Heap(variant, DEFAULT_DEPOT_BUDGET);
  let live = 0;
  let handle = 0;
  const A = (size) => {
    const c = classFor(size);
    live += size;
    if (c < 0 || c >= DEPOT_CLASSES) return handle++; // large / non-modeled
    h.alloc(c);
    return handle++;
  };
  const F = (size) => {
    const c = classFor(size);
    live -= size;
    if (c < 0 || c >= DEPOT_CLASSES) return;
    h.free(c);
  };

  function wildSize(r, phased, phase) {
    if (phased) { // phase_size: phase % 3
      const p3 = phase % 3;
      return p3 === 0 ? r.logSize(8, 64) : p3 === 1 ? r.logSize(1024, 16384) : r.logSize(65536, 1048576);
    }
    const b = r.below(100); // wild_size heavy tail
    return b <= 69 ? r.logSize(8, 256)
      : b <= 89 ? r.logSize(256, 32768)
      : b <= 98 ? r.logSize(32768, 1048576)
      : r.logSize(1048576, 4194304);
  }

  function wild(r, phased) { // scenarios.rs::wild
    const vb = new Array(SLOTS).fill(-1);
    const vs = new Array(SLOTS).fill(0);
    const ops = 1000000;
    for (let i = 0; i < ops; i++) {
      const phase = Math.floor(i / 100000);
      const k = r.below(SLOTS);
      const op = live > WILD_CAP ? 70 : r.below(100);
      if (op <= 44) { // replace
        if (vb[k] >= 0) F(vs[k]);
        const s = wildSize(r, phased, phase);
        vb[k] = A(s); vs[k] = s;
      } else if (op <= 64) { // alloc-if-null
        if (vb[k] < 0) {
          const s = wildSize(r, phased, phase);
          vb[k] = A(s); vs[k] = s;
        }
      } else if (op <= 84) { // free
        if (vb[k] >= 0) { F(vs[k]); vb[k] = -1; vs[k] = 0; }
      } else if (op <= 94) { // realloc (modeled free+alloc; see doc notes)
        if (vb[k] >= 0) {
          const s = wildSize(r, phased, phase);
          F(vs[k]);
          vb[k] = A(s); vs[k] = s;
        }
      } else { // burst: 1..1000 blocks 8..128 B, alloc then LIFO free
        const n = 1 + r.below(1000);
        const bs = new Array(n), bh = new Array(n);
        for (let j = 0; j < n; j++) { bs[j] = r.logSize(8, 128); bh[j] = A(bs[j]); }
        for (let j = n - 1; j >= 0; j--) F(bs[j]);
      }
    }
    for (let k = 0; k < SLOTS; k++) if (vb[k] >= 0) F(vs[k]); // free_all
  }

  function growFixed(size) { // scenarios.rs::grow_fixed
    const n = Math.floor(GIB / size);
    for (let i = 0; i < n; i++) A(size);
    for (let i = 0; i < n; i++) F(size);
  }

  function growMix(r, target, v) { // scenarios.rs::grow_mix
    while (live < target) {
      const s = r.logSize(16, 4096);
      v.push([A(s), s]);
    }
  }

  function freePairs(v) { for (const p of v) F(p[1]); } // free_all, list order

  function growmix(r) { // p428_targeted::growmix_marker, off-gate branch
    const v = [];
    growMix(r, GIB, v);
    for (let i = v.length - 1; i > 0; i--) { // scenarios.rs::shuffle
      const j = r.below(i + 1);
      const t = v[i]; v[i] = v[j]; v[j] = t;
    }
    freePairs(v);
  }

  function regrow(r) { // scenarios.rs::regrow arm in dispatch.rs/workloads
    const half = GIB / 2;
    const v = [];
    growMix(r, half, v);
    const keep = [];
    for (let i = 0; i < v.length; i++) {
      if (i % 2 === 1) F(v[i][1]); else keep.push(v[i]);
    }
    growMix(r, half, keep);
    freePairs(keep);
  }

  return { h, wild, growFixed, growmix, regrow };
}

function runScenario(variant, name, seed) {
  const o = makeOps(variant);
  const r = new Rng(seed); // Rng(seed | 1); preregistered seeds are odd
  if (name === 'wild') o.wild(r, false);
  else if (name === 'phase') o.wild(r, true);
  else if (name === 'grow64') o.growFixed(64);
  else if (name === 'grow1k') o.growFixed(1024);
  else if (name === 'growmix') o.growmix(r);
  else if (name === 'regrow') o.regrow(r);
  else throw new Error('unknown scenario ' + name);
  if (!o.h.bytesConsistent()) o.h.errs.push('overflow bytes inconsistent');
  o.h.conservationChecks();
  return o.h;
}

/* ------------------------------------------------------------------ *
 * Matrix + CSV
 * ------------------------------------------------------------------ */
const SCENARIOS = ['wild', 'phase', 'grow64', 'grow1k', 'growmix', 'regrow'];
const SEEDS = [1, 3, 5, 7, 9, 11, 13, 15];
const VARIANTS = ['current', 'candidate'];
const POOLED_CLASSES = 7; // prereg: pool only classes 0..6 (16..144 B)

function runAll() {
  const errs = [];
  for (const v of VARIANTS) for (const e of staticChecks(v)) errs.push(`[${v}] ${e}`);
  const rows = [];
  const pooled = {}; // scenario -> variant -> [parks, reloads, seg, keepCopies, fbCopies, decay]
  for (const sc of SCENARIOS) {
    pooled[sc] = {};
    for (const v of VARIANTS) {
      const agg = [0, 0, 0, 0, 0, 0];
      const cls = [];
      for (let c = 0; c < DEPOT_CLASSES; c++) cls.push([0, 0, 0, 0, 0, 0]);
      for (const seed of SEEDS) {
        const h = runScenario(v, sc, seed);
        for (const e of h.errs) errs.push(`[${v}/${sc}/seed${seed}] ${e}`);
        for (let c = 0; c < DEPOT_CLASSES; c++) {
          const q = [h.parks[c], h.reloads[c], h.segRefills[c], h.parkKeepCopies[c],
            h.fallbackCopies[c], h.decayRecords[c]];
          for (let i = 0; i < 6; i++) {
            cls[c][i] += q[i];
            if (c < POOLED_CLASSES) agg[i] += q[i];
          }
        }
      }
      pooled[sc][v] = agg;
      for (let c = 0; c < DEPOT_CLASSES; c++) {
        rows.push([sc, v, TABLE[c] + 'B', SEEDS.length, ...cls[c]].join(','));
      }
      rows.push([sc, v, 'pooled', SEEDS.length, ...agg].join(','));
    }
  }
  const header = 'scenario,variant,class,seeds,parks,reloads,segment_refill_calls,'
    + 'park_keep_refs_copied,fallback_half_flush_refs_copied,decay_records';
  const csv = header + '\n' + rows.join('\n') + '\n';
  const gates = [];
  for (const sc of ['wild', 'phase']) {
    const cur = pooled[sc].current, cand = pooled[sc].candidate;
    const pr = cur[0] + cur[1], cpr = cand[0] + cand[1];
    const okPr = pr > 0 && cpr <= 0.75 * pr;
    const okRef = cand[2] <= cur[2];
    gates.push({ scenario: sc, curPr: pr, candPr: cpr, okPr, curRef: cur[2], candRef: cand[2], okRef, pass: okPr && okRef });
  }
  return { csv, gates, errs };
}

function main() {
  const check = process.argv.includes('--check');
  const outPath = path.join(__dirname, 'summary.csv');
  const { csv, gates, errs } = runAll();
  if (errs.length) {
    process.stderr.write('INVARIANT FAILURES:\n' + errs.slice(0, 50).join('\n') + '\n');
  } else {
    process.stderr.write('invariant checks: PASS (static config, per-op bounds, overflow bytes, '
      + 'end-of-run block & record conservation per class)\n');
  }
  for (const g of gates) {
    process.stderr.write(`gate ${g.scenario}: current parks+reloads=${g.curPr} candidate=${g.candPr}`
      + ` (<=75%: ${g.okPr}) | refills current=${g.curRef} candidate=${g.candRef} (<=: ${g.okRef})`
      + ` => ${g.pass ? 'PASS' : 'FAIL'}\n`);
  }
  if (check) {
    if (errs.length) return 2;
    const existing = fs.existsSync(outPath) ? fs.readFileSync(outPath, 'utf8') : null;
    if (existing === csv) { process.stderr.write('--check: summary.csv matches regenerated output\n'); return 0; }
    process.stderr.write('--check: MISMATCH; not writing\n');
    return 1;
  }
  fs.writeFileSync(outPath, csv);
  process.stderr.write('wrote ' + outPath + '\n');
  return errs.length ? 2 : 0;
}
process.exit(main());
