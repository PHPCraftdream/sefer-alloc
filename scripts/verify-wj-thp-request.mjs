// Task #395: cargo-free static verifier for the g1_wild_judge THP-request
// producer (examples/g1_wild_judge/thp_request.rs). It checks the SOURCE CODE
// (no cargo, no binaries) for:
//   1. the SeferPool-only selection point of `thp_req_applies`,
//   2. the explicit numa-aware exclusion (true only without `numa-aware`),
//   3. the three JSON forms (applied-with-readback / applied-without-readback /
//      not-applied) with the right null/numeric shapes,
//   4. the appended applies marker being WITHIN the THP fragment (same
//      format! string as thp_req/thp_res), not a separate tail fragment.
// Fail-closed: every mandatory snippet must be found exactly where expected;
// a missing snippet is a hard failure (exit 1).
import { readFileSync } from 'node:fs';

const src = new URL('../examples/g1_wild_judge/thp_request.rs', import.meta.url);
const text = readFileSync(src, 'utf8');
const fail = (m) => { console.error(`verify-wj-thp-request: FAIL: ${m}`); process.exit(1); };
const must = (snip, what) => { if (!text.includes(snip)) fail(`mandatory snippet missing (${what}): ${JSON.stringify(snip)}`); };

// 1. SeferPool-only selection
must('matches!(arm, super::Arm::SeferPool)', 'SeferPool selection point');
// 2. numa-aware exclusion at the same selection point
must('!cfg!(feature = "numa-aware")', 'numa-aware exclusion');
const sel = text.match(/let applies = matches!\(arm, super::Arm::SeferPool\)[^;]*;/);
if (!sel) fail('applicability selection statement not found');
if (!/\s*&&\s*!cfg!\(feature = "numa-aware"\)/.test(sel[0])) fail('numa-aware exclusion is not part of the applies selection');

// 3. the three JSON forms, each with its marker inside the same format string
const formats = [...text.matchAll(/format!\(\s*"((?:[^"\\]|\\.)*)"/g)].map((m) => m[1].replace(/\\"/g, '"'));
if (formats.length < 3) fail(`expected 3 JSON format! arms, found ${formats.length}`);
const appliedReadback = formats.find((f) => f.includes('"thp_req_applies":true') && f.includes('"thp_res":{v}'));
const appliedNoReadback = formats.find((f) => f.includes('"thp_req_applies":true') && f.includes('"thp_res":null'));
const notApplied = formats.find((f) => f.includes('"thp_req_applies":false') && f.includes('"thp_req":null') && f.includes('"thp_res":null'));
if (!appliedReadback) fail('applied-with-readback form (numeric thp_res + applies:true) missing');
if (!appliedNoReadback) fail('applied-without-readback form (null thp_res + numeric thp_req + applies:true) missing');
if (!notApplied) fail('not-applied form (applies:false with both fields null) missing');
if (!appliedReadback.includes('"thp_req":{thp_req}')) fail('applied-with-readback form lacks a numeric thp_req');
if (!appliedNoReadback.includes('"thp_req":{thp_req}')) fail('applied-without-readback form lacks a numeric thp_req');

// 4. the applies marker is appended within the THP fragment: in every form the
// marker key must appear AFTER thp_req/thp_res inside the SAME format string
for (const [name, f] of [['applied-with-readback', appliedReadback], ['applied-without-readback', appliedNoReadback], ['not-applied', notApplied]]) {
  const markerAt = f.indexOf('"thp_req_applies"');
  const reqAt = f.indexOf('"thp_req"');
  const resAt = f.indexOf('"thp_res"');
  if (markerAt < 0 || reqAt < 0 || resAt < 0 || !(markerAt > reqAt && markerAt > resAt)) {
    fail(`${name}: thp_req_applies marker is not appended after thp_req/thp_res within the THP fragment`);
  }
}
// and it is NOT a separate tail append outside the THP format strings
const markerCount = [...text.matchAll(/\\"thp_req_applies\\"/g)].length;
if (markerCount !== 3) fail(`expected exactly 3 in-fragment thp_req_applies markers, found ${markerCount}`);

// the bench-internals-only readback gate keeps the numa-aware exclusion
must('#[cfg(all(feature = "bench-internals", not(feature = "numa-aware")))]', 'readback cfg gate');
const fallback = text.match(/#\[cfg\(not\(all\(feature = "bench-internals", not\(feature = "numa-aware"\)\)\)\)\]/);
if (!fallback) fail('no-readback fallback cfg gate missing');

// 5. the value path: the requested threshold of the record is the SAME build-time
// `WJ_THP` constant the arm configuration uses (examples/g1_wild_judge/enabled.rs),
// handed to the serializer exactly once, not a literal.
const enabled = readFileSync(new URL('../examples/g1_wild_judge/enabled.rs', import.meta.url), 'utf8');
const need = (snip, what) => { if (!enabled.includes(snip)) fail(`enabled.rs: mandatory snippet missing (${what}): ${JSON.stringify(snip)}`); };
need('option_env!("WJ_THP")', 'THP_N is read from the build-time WJ_THP');
need('.huge_page_after_segments(THP_N)', 'the arm configuration uses THP_N');
const calls = [...enabled.matchAll(/thp_request_json\(([^)]*)\)/g)].map((m) => m[1].replace(/\s+/g, ' ').trim());
if (calls.length !== 1) fail(`expected exactly one thp_request_json call in enabled.rs, found ${calls.length}`);
if (!/^os, arm, pool_req, pool_res, THP_N$/.test(calls[0])) fail(`thp_request_json is not fed the build-time THP_N: ${calls[0]}`);

console.log('[verify-wj-thp-request] OK: SeferPool-only + numa-aware exclusion, three JSON forms, applies marker within the THP group, fail-closed on missing source snippets.');
