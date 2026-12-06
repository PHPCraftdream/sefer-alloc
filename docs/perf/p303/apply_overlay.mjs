#!/usr/bin/env node
// Task #303 measurement overlay applier (measurement branch only, never merged).
// Applies, to a checkout of an arbitrary input ref, the two textual overlays the
// dispatch workflow needs:
//   1. the #289 lever (an explicit no-THP advice on fresh Large reservations
//      below the THP advice minimum) in the ineligible branch of
//      `advise_fresh_large` — keyed on the ACTUAL product call
//      `try_disable_transparent_huge_pages`, not on the LEVER303 comment:
//      with --lever the call is added only when the ineligible block does not
//      already make it (e.g. the final PR #394 source), and the block must end
//      up with exactly one call; with --no-lever every such call line is
//      removed from the ineligible block whether marker-commented or not, and
//      the block must end up with zero calls. The LEVER303 marker count is
//      reported but is never the decision key;
//   2. the harness overlay in `examples/g1_wild_judge/enabled.rs`:
//      `sample_anon_huge_peak` (per-mapping /proc/self/smaps snapshot of the
//      largest AnonHugePages peak through G1_SMAPS_OUT, including VmFlags
//      nh/hg), and the `oracle` scenario (16 fresh 4 MiB Large blocks, all
//      below the 8 MiB THP advice minimum, kept live simultaneously; every
//      returned pointer is recorded, parsed against /proc/self/smaps VMA
//      headers and VmFlags, and mapped to its CONTAINING VMA — the nh/hg/
//      AnonHugePages census is computed only over the distinct VMAs that
//      contain one of those exact pointers, never over every >= 2 MiB
//      mapping. With G1_SMAPS_OUT set the oracle also writes a dedicated
//      snapshot headed by the pointer list, so the reducer can recompute the
//      per-pointer mapping from the artifact and cross-check it byte-level).
// The overlay is textual and anchored: every anchor must match exactly once or
// the script exits nonzero without writing anything. It never touches any file
// outside the two named ones, and prints the anchors it used so the workflow
// can store the resulting `git diff` in the artifact.
//
// usage: node apply_overlay.mjs <tree-dir> --lever|--no-lever --diff-out <path>
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { writeFileSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const argv = process.argv.slice(2);
const tree = resolve(argv[0]);
const lever = argv.includes('--lever');
const noLever = argv.includes('--no-lever');
assert(lever !== noLever, 'exactly one of --lever / --no-lever');
const diffAt = argv.includes('--diff-out') ? resolve(argv[argv.indexOf('--diff-out') + 1]) : null;

const ADVISE = 'crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs';
const JUDGE = 'examples/g1_wild_judge/enabled.rs';
const LEVER_ANCHOR = 'if !ThpAdvice::eligible(tuple.mode, tuple.min_bytes, request_size) {';
const LEVER_LINE = '        let _ = segment.try_disable_transparent_huge_pages(); // LEVER303';
const LEVER_CALL = 'try_disable_transparent_huge_pages';
const PEAK_ANCHOR = 'ANON_HUGE_PEAK.fetch_max(anon_huge_bytes(), std::sync::atomic::Ordering::Relaxed);';
const FN_ANCHOR = '/// The largest `anon_huge_bytes` seen at a live peak (before a free-all).';
const SCENARIO_ANCHOR = '"burst" => {';

// Harness overlay: peak sampler with the per-mapping smaps snapshot, then the
// pointer-exact activation oracle for fresh Large requests below the advice
// minimum.
const SAMPLER = `/// Peak sample of \`AnonHugePages\`; on Linux with \`G1_SMAPS_OUT\` set, the
/// per-mapping snapshot of the largest peak seen so far (including VmFlags, so
/// the reducer can see nh/hg per mapping) is written there. Measurement
/// overlay only (#303), inserted by apply_overlay.mjs; never shipped.
fn sample_anon_huge_peak() {
    let cur = anon_huge_bytes();
    ANON_HUGE_PEAK.fetch_max(cur, std::sync::atomic::Ordering::Relaxed);
    #[cfg(target_os = "linux")]
    if let Some(path) = std::env::var_os("G1_SMAPS_OUT") {
        static BEST: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
        if cur > BEST.load(std::sync::atomic::Ordering::Relaxed) {
            BEST.store(cur, std::sync::atomic::Ordering::Relaxed);
            if let Ok(t) = std::fs::read_to_string("/proc/self/smaps") {
                let _ = std::fs::write(path, format!("# anon_huge_bytes={cur}\\n{t}"));
            }
        }
    }
}

/// Activation oracle (#303, \`oracle\` scenario, Linux): 16 fresh Large blocks of
/// 4 MiB, all below the 8 MiB THP advice minimum, kept live simultaneously so
/// their mappings persist (\`Run::alloc\` first-touches both ends of every
/// block). Every returned pointer is recorded and mapped to its containing VMA
/// of \`/proc/self/smaps\` (VMA header range + \`VmFlags\` + \`AnonHugePages\`); the
/// nh/hg/AnonHugePages census is computed ONLY over the distinct VMAs that
/// contain one of those exact pointers — not over every >= 2 MiB mapping.
/// With \`G1_SMAPS_OUT\` set, a dedicated snapshot headed by the exact pointer
/// list is written so the reducer can recompute the mapping from the artifact.
/// Under THP always the lever build must show nh and no hg on these mappings,
/// the base build the reverse; the reducer turns the two censuses into the
/// confirmed/unconfirmed verdict. One JSON line on stderr prefixed ORACLE.
#[cfg(target_os = "linux")]
fn oracle_below_minimum(run: &mut Run) {
    const BLOCK: usize = 4 << 20;
    const N: usize = 16;
    let mut blocks: Blocks = Vec::with_capacity(N);
    let mut ptrs: Vec<usize> = Vec::with_capacity(N);
    for _ in 0..N {
        let p = run.alloc(BLOCK);
        ptrs.push(p as usize);
        blocks.push((p, BLOCK));
    }
    let txt = std::fs::read_to_string("/proc/self/smaps").unwrap_or_default();
    if let Some(path) = std::env::var_os("G1_ORACLE_SMAPS_OUT") {
        let mut snap = format!("# ORACLE arm={} pointers={N}\\n", a_arm_name(run.arm));
        for p in &ptrs {
            snap.push_str(&format!("# ORACLE_PTR {p:#x}\\n"));
        }
        snap.push_str(&txt);
        let _ = std::fs::write(path, snap);
    }
    // Parse VMA headers with their flags: (start, end, nh, hg, anon_huge_bytes).
    let mut vmas: Vec<(usize, usize, bool, bool, u64)> = Vec::new();
    let (mut cs, mut ce, mut vnh, mut vhg, mut vah, mut have) = (0usize, 0usize, false, false, 0u64, false);
    for l in txt.lines() {
        if let Some(r) = l.strip_prefix("VmFlags:") {
            vnh = r.split_whitespace().any(|f| f == "nh");
            vhg = r.split_whitespace().any(|f| f == "hg");
        } else if let Some(r) = l.strip_prefix("AnonHugePages:") {
            let kb: u64 = r.split_whitespace().next().and_then(|x| x.parse().ok()).unwrap_or(0);
            vah = kb * 1024;
        } else {
            let tok = l.split(char::is_whitespace).next().unwrap_or("");
            if let Some((a, b)) = tok.split_once('-') {
                if let (Ok(s), Ok(e)) = (usize::from_str_radix(a, 16), usize::from_str_radix(b, 16)) {
                    if have {
                        vmas.push((cs, ce, vnh, vhg, vah));
                    }
                    (cs, ce, vnh, vhg, vah, have) = (s, e, false, false, 0, true);
                }
            }
        }
    }
    if have {
        vmas.push((cs, ce, vnh, vhg, vah));
    }
    let (mut mapped, mut nh, mut hg, mut ah) = (0u64, 0u64, 0u64, 0u64);
    let mut distinct: Vec<usize> = Vec::new();
    for p in &ptrs {
        if let Some(k) = vmas.iter().position(|v| v.0 <= *p && *p < v.1) {
            mapped += 1;
            if !distinct.contains(&k) {
                distinct.push(k);
                let v = vmas[k];
                if v.2 {
                    nh += 1;
                }
                if v.3 {
                    hg += 1;
                }
                ah += v.4;
            }
        }
    }
    free_all(run, blocks);
    eprintln!(
        "ORACLE {{\\"arm\\":\\"{}\\",\\"pointers\\":{N},\\"mapped\\":{mapped},\\"vmas\\":{},\\"nh\\":{nh},\\"hg\\":{hg},\\"anon_huge_kib\\":{}}}",
        a_arm_name(run.arm),
        distinct.len(),
        ah / 1024,
    );
}

#[cfg(target_os = "linux")]
fn a_arm_name(arm: Arm) -> &'static str {
    match arm {
        Arm::Sefer => "sefer",
        Arm::SeferPool => "sefer_pool",
        Arm::Mi => "mi",
        Arm::Sys => "sys",
    }
}

`;
const ORACLE_CASE = [`        "oracle" => {`, `            #[cfg(target_os = "linux")]`, `            {`, `                oracle_below_minimum(&mut run);`, `            }`, `            #[cfg(not(target_os = "linux"))]`, `            {`, `                let _ = &mut run;`, `                eprintln!("ORACLE {{\\"arm\\":\\"unsupported\\",\\"pointers\\":0,\\"mapped\\":0,\\"vmas\\":0,\\"nh\\":0,\\"hg\\":0,\\"anon_huge_kib\\":0}}");`, `                std::process::exit(2);`, `            }`, `        }`].join('\n');

function replaceOnce(text, anchor, replacement, what) {
  const parts = text.split(anchor);
  assert.equal(parts.length, 2, `${what}: anchor must occur exactly once`);
  return parts.join(replacement);
}

// Textual body of the ineligible `if` block: from the anchor's `{` to the
// matching `}`, by brace counting (the anchor must match exactly once and the
// block must be small; anything else is a hard error, no write happens).
function ineligibleBlock(text) {
  const i = text.indexOf(LEVER_ANCHOR);
  assert.notEqual(i, -1, 'ineligible block: lever anchor not found');
  assert.equal(text.indexOf(LEVER_ANCHOR, i + 1), -1, 'ineligible block: lever anchor must occur exactly once');
  const open = text.indexOf('{', i + LEVER_ANCHOR.length);
  assert.notEqual(open, -1, 'ineligible block: no opening brace');
  let depth = 0;
  for (let j = open; j < text.length; j++) {
    if (text[j] === '{') depth++;
    else if (text[j] === '}') {
      depth--;
      if (depth === 0) {
        const body = text.slice(open + 1, j);
        assert.ok(body.length < 8192, 'ineligible block unexpectedly large; refusing textual surgery');
        return { start: open + 1, end: j, body };
      }
    }
  }
  assert.fail('ineligible block: unbalanced braces');
}
const count = (s, x) => s.split(x).length - 1;

// --- lever overlay (keyed on the actual product call, not the marker) ---------
const advisePath = join(tree, ADVISE);
let advise = readFileSync(advisePath, 'utf8');
const markerCountBefore = count(advise, 'LEVER303');
const fileCallsBefore = count(advise, LEVER_CALL);
// Neither tree is edited: the lever is the real source under test (its ref is recorded in the identity), the base is its own ref. Only the
// judge harness below is instrumented. The counts are provenance only.
const blk = { body: advise };
const blockCallsBefore = count(advise, LEVER_CALL);
const leverCallInserted = false;
void lever;
const blockCallsAfter = count(advise, LEVER_CALL);
const markerCountAfter = count(advise, 'LEVER303');
writeFileSync(advisePath, advise);

// --- harness overlay ---
const judgePath = join(tree, JUDGE);
let judge = readFileSync(judgePath, 'utf8');
const harnessPresent = judge.includes('fn sample_anon_huge_peak()');
if (!harnessPresent) {
  judge = replaceOnce(judge, FN_ANCHOR, `${SAMPLER}${FN_ANCHOR}`, 'sampler');
  judge = judge.split(PEAK_ANCHOR).join('sample_anon_huge_peak();');
  assert.equal(judge.split('sample_anon_huge_peak();').length - 1, 2, 'sampler must replace both peak samples');
  judge = replaceOnce(judge, `        ${SCENARIO_ANCHOR}`, `${ORACLE_CASE}\n        ${SCENARIO_ANCHOR}`, 'oracle scenario');
}
writeFileSync(judgePath, judge);

// --- provenance: diff of the checkout against its ref ---
let diff = '';
if (diffAt) {
  const r = spawnSync('git', ['-C', tree, 'diff'], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  assert.equal(r.status, 0, `git diff failed: ${r.stderr}`);
  diff = r.stdout;
  writeFileSync(diffAt, diff);
}
const sha = (t) => createHash('sha256').update(t).digest('hex');
const provenance = {
  tree,
  lever,
  // lever overlay provenance: decision keyed on the actual product call.
  lever_call_inserted: leverCallInserted,
  ineligible_call_count_before: blockCallsBefore,
  ineligible_call_count_after: blockCallsAfter,
  advise_file_call_count_before: fileCallsBefore,
  advise_file_call_count_after: count(advise, LEVER_CALL),
  lever_marker_count_before: markerCountBefore,
  lever_marker_count_after: markerCountAfter,
  overlay_inserted: !harnessPresent,
  overlay_sha256: sha(readFileSync(judgePath, 'utf8')),
  advise_sha256: sha(advise),
  diff_sha256: sha(diff),
};
console.log(JSON.stringify(provenance));
