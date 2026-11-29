#!/usr/bin/env node
// Real, isolated mutation evidence for the three source-only Rust integration tests.
// Initially compiles each harness once; recompiles per mutation when include_str! or helper-source changes require it.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const cases = [
  ['no_stale_doc_references', 'root_rustdoc_ci_covers_all_and_docs_rs_features_with_strict_warnings', '.github/workflows/ci.yml', 'RUSTDOCFLAGS="-D warnings" cargo doc --locked --no-deps -p sefer-alloc --all-features', 'cargo doc --locked --no-deps -p sefer-alloc --all-features'],
  ['no_stale_doc_references', 'cargo_toml_comment_source_paths_exist', 'Cargo.toml', 'src/global/sefer_alloc/core.rs', 'src/missing.rs'],
  ['no_stale_doc_references', 'no_crate_heap_module_path', 'src/alloc_core/mod.rs', 'root conduit: re-exports only', 'crate::heap::Heap'],
  ['no_stale_doc_references', 'no_removed_heap_type_doc_mentions', 'src/alloc_core/mod.rs', 'root conduit: re-exports only', '`Heap`'],
  ['no_stale_doc_references', 'no_stale_abandon_adopt_substrate_references', 'src/alloc_core/mod.rs', 'root conduit: re-exports only', 'try_adopt'],
  ['no_stale_doc_references', 'cargo_toml_alloc_global_panic_contract_is_accurate', 'Cargo.toml', 'slot_or_none', 'slot_lookup'],
  ['no_stale_doc_references', 'allocator_64bit_gate_docs_match_live_metadata_bounds', 'README.md', 'size_of::<SegmentHeader>() <= PAGE', 'size_of::<SegmentHeader>() == PAGE'],
  ['no_stale_doc_references', 'production_bundle_guard_rejects_non_manifest_suffix', 'tests/no_stale_doc_references.rs', "&& !tail.trim_start().starts_with('+')", "|| tail.trim_start().starts_with('+')"],
  ['no_stale_doc_references', 'perclass_doc_offsets_match_const_asserts', 'crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs', 'virgin_mask` (when present) at offset 4', 'virgin_mask` (when present) at offset 3'],
  ['no_stale_doc_references', 'honest_reject_sections_are_indexed', 'docs/perf/IAI_BASELINE.md', '## X4 honest-rejects', '## ZZZ_COUNTERFACTUAL_MISSING_INDEX honest-rejects'],
  ['no_stale_doc_references', 'every_undecided_feature_has_exactly_one_owner_with_a_next_trigger', 'docs/FEATURE_PROMOTION_STATUS.md', 'OPEN_ITEMS.md` item 28', 'OPEN_ITEMS.md` item 99999'],
  ['no_stale_doc_references', 'correctness_index_recently_resolved_pointers_carry_verdicts', 'docs/correctness-open-items/RESOLVED.md', 'Root rustdoc broken links', 'INVALID rustdoc broken links'],
  ['no_stale_doc_references', 'correctness_item_87_sentinel_counts_agree', 'docs/correctness-open-items/TRACKED_ci_gate_coverage.md', 'the guard itself reports **', 'the guard itself reports **999'],
  ['no_stale_doc_references', 'correctness_item_59a_hugetlb_real_sentinel_count_agrees', '.github/workflows/ci.yml', 'grep -F "test ci_hugetlb_real_pool_oracle_refuses_ordinary_page_fallback ... ok"', 'grep -F "changed ci_hugetlb_real_pool_oracle_refuses_ordinary_page_fallback ... ok"'],
  ['no_stale_doc_references', 'decommit_calls_doc_distinguishes_logical_entries_from_syscalls', 'src/global/alloc_stats.rs', 'Number of logical entries into the small-segment decommit helper', 'Number of OS invocations since process start'],
  ['no_stale_doc_references', 'epoch_hand_doc_matches_conditional_confinement_and_bounded_impls', 'crates/containers/sefer-concurrent/src/epoch/hand.rs', 'AtomicSlot<T>` is `Send`/`Sync` only where `T: Send + Sync`', '`AtomicSlot<T>` is `Send`/`Sync` only where `T: Sync`'],
  ['no_stale_doc_references', 'remote_evict_doc_names_the_blocking_bookkeeping', 'crates/containers/sefer-concurrent/src/epoch/epoch_region.rs', 'brief blocking section on the REMOTE thread', 'brief nonblocking section on the OWNER thread'],
  ['no_stale_doc_references', 'lock_free_generation_max_doc_matches_the_final_reuse_policy', 'crates/containers/sefer-concurrent/src/lock_free/lock_free_region.rs', 'exactly ONE live handle at generation `u32::MAX`', 'one live handle below MAX'],
  ['no_stale_doc_references', 'crate_root_stats_blurb_matches_method_level_contract', 'src/lib.rs', 'O(minted-slot-count) walk', 'handful of relaxed loads'],
  ['no_stale_doc_references', 'large_cache_config_doc_matches_budget_and_headroom_behavior', 'crates/core/sefer-policy/src/large_cache_config.rs', 'RESOLVED meaning is feature-dependent', 'default already is unbounded'],
  ['no_stale_doc_references', 'no_owned_sidecar_references_anywhere', 'src/alloc_core/mod.rs', '//! one-export-per-file rule).', '//! one-export-per-file rule). OwnedSidecar'],
  ['no_stale_doc_references', 'oxx_r2_07_alloc_core_is_not_send_in_doc', 'crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mod.rs', 'deliberately NEITHER `Send` NOR `Sync`', 'deliberately `Send` NOR `Sync`'],
  ['no_stale_doc_references', 'oxx_r2_07_large_cache_extended_thread_boundary_claim_is_accurate', 'crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_extended.rs', 'ordered hand-off between those owners', 'owners do not hand off'],
  ['no_stale_doc_references', 'oxx_r2_07_forbid_unsafe_code_claims_are_accurate', 'crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_impl.rs', 'this module carries no `#![allow(unsafe_code)]` of its own', 'stale this module is `#![forbid(unsafe_code)]`'],
  ['no_stale_doc_references', 'oxx_r2_07_alloc_core_mod_seam_inventory_is_accurate', 'crates/core/sefer-alloc-core/src/alloc_core/mod.rs', 'grep -rnE', 'grep inventory removed'],
  ['no_stale_doc_references', 'oxx_r2_07_realloc_unsafe_fn_claims_are_accurate', 'crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs', 'pub unsafe fn realloc(', 'pub fn realloc('],
  ['no_stale_doc_references', 'r9_current_stats_and_unsafe_inventory_docs_use_live_routes', 'crates/core/sefer-alloc-core/src/alloc_core/mod.rs', 'registry\'s pinned `segment_route` sidecars', 'missing route inventory'],
  ['r1_03_pool_docs_contract', 'readme_states_pool_is_free_list_reserve_not_carve_reserve', 'README.md', 'same-class free-list reserve, not a carve reserve', 'carve reserve only'],
  ['r1_03_pool_docs_contract', 'pool_config_doc_states_pool_is_free_list_reserve_not_carve_reserve', 'crates/core/sefer-policy/src/small_segment_pool_config.rs', 'same-class free-list reserve, not a carve reserve.', 'carve reserve.'],
  ['r1_03_pool_docs_contract', 'stale_carve_reuse_promise_is_gone', 'README.md', '# sefer-alloc', '# sefer-alloc\npops a pooled\none with no OS syscall, no metadata re-init, and no page fault'],
  ['unsafe_allow_placement', 'no_mod_rs_carries_module_level_allow', 'src/alloc_core/mod.rs', 'pub use sefer_alloc_core::alloc_core::large_cache_config;', 'pub use sefer_alloc_core::alloc_core::large_cache_config;\n#![allow(unsafe_code)]'],
  ['unsafe_allow_placement', 'every_file_with_unsafe_carries_its_own_allow', 'src/alloc_core/mod.rs', 'pub use sefer_alloc_core::alloc_core::large_cache_mode;', 'pub use sefer_alloc_core::alloc_core::large_cache_mode;\nunsafe { /* fixture mutation */ }'],
];

function normalizedWithOffsets(text) {
  let normalized = '';
  const starts = [], ends = [];
  let offset = 0;
  for (const line of text.split(/(?<=\n)/)) {
    const lineStart = offset;
    offset += line.length;
    const body = line.replace(/\r?\n$/, '');
    const leader = body.match(/^[ \t]*\/\/[!/]/);
    const contentStart = leader ? leader[0].length : 0;
    for (let i = contentStart; i < line.length; i++) {
      const char = line[i];
      if (/\s/.test(char)) {
        if (normalized.endsWith(' ')) ends[ends.length - 1] = lineStart + i + 1;
        else {
          normalized += ' ';
          starts.push(lineStart + i);
          ends.push(lineStart + i + 1);
        }
      } else {
        normalized += char;
        starts.push(lineStart + i);
        ends.push(lineStart + i + 1);
      }
    }
    // Removing a rustdoc leader must preserve the word boundary before its content.
    if (leader && normalized && !normalized.endsWith(' ')) {
      normalized += ' ';
      starts.push(lineStart + body.length);
      ends.push(offset);
    }
  }
  const trimStart = normalized.search(/\S|$/);
  const trimEnd = normalized.search(/\s*$/);
  return { normalized: normalized.slice(trimStart, trimEnd), starts: starts.slice(trimStart, trimEnd), ends: ends.slice(trimStart, trimEnd) };
}
function normalizedSpans(text, before, label, relative) {
  const source = normalizedWithOffsets(text);
  const needle = normalizedWithOffsets(before).normalized;
  if (!needle) throw new Error(`${label}: normalized mutation anchor is empty`);
  const spans = [];
  for (let at = source.normalized.indexOf(needle); at >= 0; at = source.normalized.indexOf(needle, at + needle.length)) {
    spans.push({ start: source.starts[at], end: source.ends[at + needle.length - 1] });
  }
  if (!spans.length) throw new Error(`${label}: mutation anchor absent in ${relative}; anchor=${JSON.stringify(before)}`);
  return spans;
}
function replaceAllAnchors(text, before, after, label, relative) {
  const spans = normalizedSpans(text, before, label, relative);
  let result = text;
  for (const { start, end } of spans.reverse()) result = result.slice(0, start) + after + result.slice(end);
  return result;
}
function runAnchorSelftest() {
  for (const [, anchorTest, anchorPath, anchorBefore, anchorAfter] of cases) {
    const source = fs.readFileSync(path.join(root, anchorPath), 'utf8');
    const mutated = replaceAllAnchors(source, anchorBefore, anchorAfter, anchorTest, anchorPath);
    if (mutated === source) throw new Error(`${anchorTest}: anchor check did not produce a mutation`);
  }
  const [, test, relative, before, after] = cases.find((item) => item[1] === 'oxx_r2_07_large_cache_extended_thread_boundary_claim_is_accurate');
  const original = fs.readFileSync(path.join(root, relative), 'utf8');
  const spans = normalizedSpans(original, before, test, relative);
  const span = spans[0];
  const rewrapped = original.slice(0, span.start) + 'ordered hand-off\n//! between those owners' + original.slice(span.end);
  const rewrappedSpan = normalizedSpans(rewrapped, before, test, relative)[0];
  if (rewrapped.slice(rewrappedSpan.start, rewrappedSpan.end).includes(before)) {
    throw new Error(`${test}: rewrap failed to break exact literal anchor`);
  }
  const mutated = replaceAllAnchors(rewrapped, before, after, test, relative);
  if (mutated === rewrapped || normalizedWithOffsets(mutated).normalized.includes(normalizedWithOffsets(before).normalized)
      || !normalizedWithOffsets(mutated).normalized.includes(normalizedWithOffsets(after).normalized)) {
    throw new Error(`${test}: normalized rewrapped anchor did not apply mutation`);
  }
  const [, reallocTest, reallocPath, reallocBefore, reallocAfter] = cases.find((item) => item[1] === 'oxx_r2_07_realloc_unsafe_fn_claims_are_accurate');
  const reallocSource = fs.readFileSync(path.join(root, reallocPath), 'utf8');
  const reallocSpan = normalizedSpans(reallocSource, reallocBefore, reallocTest, reallocPath)[0];
  const splitStart = reallocSource.slice(0, reallocSpan.start) + 'pub unsafe\nfn realloc(' + reallocSource.slice(reallocSpan.end);
  // A second valid documentation occurrence exercises presence semantics on
  // the same real realloc fixture; both copies must be mutated after splitting.
  const rewrappedRealloc = `${splitStart}\n// ${reallocBefore}`;
  const mutatedRealloc = replaceAllAnchors(rewrappedRealloc, reallocBefore, reallocAfter, reallocTest, reallocPath);
  const normalizedMutated = normalizedWithOffsets(mutatedRealloc).normalized;
  if (mutatedRealloc === rewrappedRealloc
      || normalizedMutated.includes(normalizedWithOffsets(reallocBefore).normalized)
      || normalizedMutated.split(normalizedWithOffsets(reallocAfter).normalized).length - 1 < 2) {
    throw new Error(`${reallocTest}: normalized split/duplicate realloc mutation did not change every occurrence`);
  }
  const duplicate = 'wanted phrase; wanted phrase';
  const duplicateMutated = replaceAllAnchors(duplicate, 'wanted phrase', 'removed phrase', 'duplicate-selftest', '<fixture>');
  if (duplicateMutated !== 'removed phrase; removed phrase') throw new Error('duplicate presence mutation did not remove every occurrence');
  try {
    normalizedSpans('nothing here', 'wanted phrase', 'zero-match-selftest', '<fixture>');
    throw new Error('zero-match guard did not fail');
  } catch (error) {
    if (!String(error.message).includes('mutation anchor absent')) throw error;
  }
  process.stdout.write('PASS: normalized mutation anchors survive //! rewrap, split unsafe fn, and duplicate presence cases (no Rust tools invoked)\n');
}

if (process.argv.includes('--selftest')) {
  runAnchorSelftest();
  process.exit(0);
}

function copyTree(from, to) {
  fs.mkdirSync(to, { recursive: true });
  for (const entry of fs.readdirSync(from, { withFileTypes: true })) {
    if (['.git', 'target', 'node_modules'].includes(entry.name)) continue;
    const src = path.join(from, entry.name), dst = path.join(to, entry.name);
    if (entry.isDirectory()) copyTree(src, dst);
    else if (entry.isFile()) fs.copyFileSync(src, dst);
  }
}
function run(bin, args, env, cwd = root) {
  return spawnSync(bin, args, { encoding: 'utf8', env: { ...process.env, ...env }, cwd });
}
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'docs-negative-'));
try {
  const fixture = path.join(tmp, 'workspace');
  copyTree(root, fixture);
  const binaries = new Map();
  for (const name of ['no_stale_doc_references', 'r1_03_pool_docs_contract', 'unsafe_allow_placement']) {
    const out = path.join(tmp, name);
    const compile = run('rustc', ['--test', '--edition=2021', path.join(fixture, 'tests', `${name}.rs`), '-o', out], { CARGO_MANIFEST_DIR: fixture }, fixture);
    if (compile.status !== 0) throw new Error(`compile ${name} failed:\n${compile.stdout}\n${compile.stderr}`);
    binaries.set(name, out);
  }
  for (const [harness, test, relative, before, after] of cases) {
    const file = path.join(fixture, relative);
    const pristine = fs.readFileSync(file, 'utf8');
    if (harness === 'r1_03_pool_docs_contract'
        || (harness === 'no_stale_doc_references'
            && (test === 'r9_current_stats_and_unsafe_inventory_docs_use_live_routes'
                || test === 'production_bundle_guard_rejects_non_manifest_suffix'))) {
      const compile = run('rustc', ['--test', '--edition=2021', path.join(fixture, 'tests', `${harness}.rs`), '-o', binaries.get(harness)], { CARGO_MANIFEST_DIR: fixture }, fixture);
      if (compile.status !== 0) throw new Error(`compile pristine ${harness} failed:\n${compile.stdout}\n${compile.stderr}`);
    }
    const pristineResult = run(binaries.get(harness), ['--exact', test], { CARGO_MANIFEST_DIR: fixture }, fixture);
    const pristineOutput = `${pristineResult.stdout}\n${pristineResult.stderr}`;
    if (pristineResult.status !== 0 || !pristineOutput.includes(test) || !pristineOutput.includes('ok')) {
      throw new Error(`${test}: pristine fixture did not pass; status=${pristineResult.status}\n${pristineOutput}`);
    }
    const mutated = replaceAllAnchors(pristine, before, after, test, relative);
    if (mutated === pristine) throw new Error(`${test}: mutation did not change ${relative}`);
    fs.writeFileSync(file, mutated);
    try {
      // include_str! snapshots are compile-time inputs: rebuild only the
      // affected harness after the mutation, before running its named test.
      if (harness === 'r1_03_pool_docs_contract'
          || (harness === 'no_stale_doc_references'
              && (test === 'r9_current_stats_and_unsafe_inventory_docs_use_live_routes'
                  || test === 'production_bundle_guard_rejects_non_manifest_suffix'))) {
        const compile = run('rustc', ['--test', '--edition=2021', path.join(fixture, 'tests', `${harness}.rs`), '-o', binaries.get(harness)], { CARGO_MANIFEST_DIR: fixture }, fixture);
        if (compile.status !== 0) throw new Error(`compile mutated ${harness} failed:\n${compile.stdout}\n${compile.stderr}`);
      }
      const result = run(binaries.get(harness), ['--exact', test], { CARGO_MANIFEST_DIR: fixture }, fixture);
      const output = `${result.stdout}\n${result.stderr}`;
      if (result.status === 0 || !output.includes(test) || !output.includes('FAILED')) {
        throw new Error(`${test}: mutation was not rejected by named test; status=${result.status}\n${output}`);
      }
      process.stdout.write(`mutation rejected: ${test}\n`);
    } finally {
      fs.writeFileSync(file, pristine);
    }
  }
  process.stdout.write(`PASS: ${cases.length} real mutations across 32 named tests\n`);
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
