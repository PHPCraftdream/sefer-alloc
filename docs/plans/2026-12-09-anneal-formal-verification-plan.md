# Anneal (google/anneal) — formal verification adoption plan

Status: **WATCH ONLY** (owner decision 2026-12-09). No pilot, no Anneal code, no CI job and no dependency is added
until a tagged Anneal release meets the Tier A criteria in §4. Until then the only action is the round-start check in §5.

Evidence class of every statement about Anneal below: **read from the project page on 2026-12-09, not run by us.**
Re-read the page at each check (§5); do not treat this section as current after that.

## 1. What Anneal is (as read on 2026-12-09)

- A formal verification tool for Rust: the developer supplies a Rust program and formal specifications; the specifications and
  proofs are stated in Lean 4, and Lean's small kernel checks the proofs. The tool emits a report of what is proved, which
  assumptions were taken and what stayed unchecked. Commands shown: `cargo anneal verify`, `cargo anneal skill`.
- **Maturity:** self-described alpha ("not yet a trustworthy oracle for program correctness"); no GitHub Release on the page
  (tags exist); no crates.io release mentioned; no pinned Rust or default Lean version stated on the page.
- **Default profile v1 is a "pointer-free scalar profile".** Slices, arrays and raw pointers exist only in the experimental
  profile v2, which does not model pointer aliasing and whose semantics are "not yet universally bridged" to the reference model.
- **Outside the verified boundary:** FFI and inline asm ("unchecked and must be axiomatized"). Atomics and concurrency are not
  mentioned on the page.
- **Specifications** live out-of-line in Lean modules; "first-class inline Rust specification syntax is roadmap work".
- **Platform:** Lean elaboration is sandboxed on Linux only.
- **Licence:** BSD-2-Clause, Apache-2.0 or MIT at the user's option (compatible with this repository).
- Documents to read first at a check: `docs/alpha.md` (supported and refused constructs, install, CLI),
  `docs/how-anneal-earns-trust.md`, `THREAT_MODEL.md`, `docs/extensibility-quickstart.md`.

## 2. What this repository already has

Anneal would add to, not replace, the existing layers: Kani harnesses (`grep -rl 'kani::proof' src crates`), Miri, loom,
the ghost checks and per-site lint (`docs/GHOST_CHECKS_PLAN.md`), `crates/verify/globalalloc-model`, and the evidence registry
(`docs/evidence/`). The seams that hold `unsafe` are listed by the self-verifying command in `CLAUDE.md`
(`grep -rnE '^\s*#!?\[allow\(unsafe_code\)\]' src/ crates/`); the count is deliberately not typed here.

## 3. Fit by area

| Area | Property to prove | Fits profile v1 | Today's coverage | Plan |
|---|---|---|---|---|
| `crates/primitives/size-classes` | size to class and class to size: monotone, class size not below the request, round trip, no overflow | yes (scalar arithmetic) | tests (`tests/size_classes_lookup.rs`), proptest | first pilot target |
| Alignment and round-up arithmetic (segment and page rounding, checked adds) | result aligned, not below input, overflow returns the refusal | yes | tests, Kani in places | pilot candidate |
| THP observation token encode/decode, `LargeThpRequestGroup::of_bytes` | decode(encode(x)) == x; version bits never alias the group; group index in range | yes if the token functions stay scalar | loom/Kani partial (see the verification-coverage card) | pilot candidate |
| Segment base from pointer (bitmask arithmetic) | scalar part only: mask result aligned and not above the input address | scalar part only | Kani `node` proofs | scalar part after the pilot |
| `tagged-index-stack`, `once-ptr-cell`, `sefer-concurrent` | atomics and pointer protocols | **no** (atomics, pointers) | loom, Kani, Miri | stay with the current layers |
| `aligned-vmem`, `numa-shim`, `proc-*` | `mmap`/`madvise`/OS calls | **no** (FFI) | mocks, Miri job, fault injection | stay with the current layers |
| `sefer-segment`, `sefer-registry`, `sefer-alloc-core` pointer code | provenance, ownership, lifetimes | **no** until profile v2 is bridged and covers atomics | Miri, loom, ghost, Kani | revisit at Tier B |

Anneal does not replace Miri, loom, the ghost layer or Kani for pointer and atomic code in any tier planned here.

## 4. Release gate: when a release is "worth adopting"

A commit on `main` is not a release. Adoption starts only on a **tagged release** (GitHub Release or tag with release notes,
or a published `cargo-anneal` crate), re-read against these criteria at each check (§5).

**Tier A (start the arithmetic pilot, §6):**
1. A tagged release exists and the self-description is no longer "alpha", or the trust statement is explicitly narrowed to
   a stated guarantee we can cite.
2. A documented install of `cargo-anneal` on Linux with stated Rust and Lean versions that work with our toolchain policy
   (no `rust-toolchain.toml`; stable plus the MSRV job) or that can run as an isolated CI tool without changing either.
3. Profile v1 accepts the pilot's constructs (`const fn`, integer arithmetic, `checked_*`, simple enums) per `docs/alpha.md`.
4. The report format lists proved items, assumptions and unchecked items (needed for the repository's evidence rules).

**Tier B (extend to pointer code; separate decision):**
1. Profile v2 raw pointers and slices are bridged to the reference model and model aliasing, **and**
2. atomics and concurrency are supported or an accepted axiomatization pattern exists, **and**
3. either inline specification syntax exists or the proof-maintenance cost measured in the pilot is acceptable.

## 5. Round-start check procedure (cheap, once per round)

At the start of each round, next to the two open-items indexes (`CLAUDE.md`, "Round start"):

```text
gh release list -R google/anneal -L 5
gh api repos/google/anneal/tags --jq '.[0:5][].name'
```

Then re-read the Anneal alpha guide for changes to the supported constructs, compare with §4 and append one row to the check
log below: date, newest release or tag seen (or "none"), which Tier A/B criteria hold, action. If Tier A holds, open the pilot
as a normal task (§6); do not start it from inside the check. A failed or unreachable lookup is recorded as "unknown", not as
"no release".

### Check log

| Date | Newest release / tag seen | Tier A | Tier B | Action |
|---|---|---|---|---|
| 2026-12-09 | none on the project page (tags exist, none named); alpha | no (alpha; no release; toolchain pins not stated) | no (v2 pointers not bridged; atomics not mentioned) | watch only; plan and rule recorded |
| 2026-12-22 | `anneal-v0.2.0-alpha.19` (2026-12-16, pre-release; also `cargo-anneal` 0.2.0-alpha.19 on crates.io) | no (criterion 1: the project still calls itself alpha software; criteria 2 to 4 not examined further) | no (the README says raw-pointer aliasing is not yet universally bridged; the release notes add an atomics model and a `--concurrent` mode, not examined) | watch only; read from the release notes, README and `docs/alpha.md`, nothing run |
| 2026-12-27 | `anneal-v0.2.0-alpha.19` (2026-12-16, pre-release), unchanged since the 2026-12-22 check | no (still alpha) | no (not re-examined, same release) | watch only |
| 2026-12-28 | `anneal-v0.2.0-alpha.19` (2026-12-16, pre-release), unchanged; start of round 40 | no (still alpha) | no (not re-examined, same release) | watch only |
| 2026-12-30 | `anneal-v0.2.0-alpha.19` (2026-12-16, pre-release), unchanged; round 41 | no (still alpha) | no (not re-examined, same release) | watch only |
| 2026-12-31 | `anneal-v0.2.0-alpha.19` (2026-12-16, pre-release), unchanged; third release review | no (still alpha) | no (not re-examined, same release) | watch only |

## 6. Pilot design (applies only after Tier A)

- **Scope:** `crates/primitives/size-classes` first, then the alignment and token candidates of §3. No change to allocator
  code, no new dependency in any crate `Cargo.toml` (Anneal runs as an external tool).
- **Layout:** specifications and proofs outside `src/` (for example a root `verify/anneal/` folder), so the structure limits for
  source directories do not apply; any `.rs`, `.mjs` or `.sh` file there still obeys the 1000-line limit.
- **CI:** one Linux job, advisory (not a required check) for the first rounds; the report is uploaded as an artifact. Promote to
  required only after a round without tool-caused failures.
- **Properties for `size-classes`:** every class size is not below the request it serves; class index is monotone in size; the
  class-to-size and size-to-class functions round-trip on class boundaries; no arithmetic overflow for any `usize` input the
  public functions accept (or a documented refusal).
- **Acceptance:** the Anneal report lists the proved properties, every assumption and every unchecked item; the claim made
  in documents is exactly the proved property under the listed assumptions, never "the allocator is verified".
- **Evidence rules:** the run executes on GitHub CI, raw report plus a summary file are kept per the repository raw-log policy,
  and the toolchain and Anneal revisions are recorded (immutable source identity before the run).
- **Stop conditions:** the tool needs changes to allocator source to accept the code; proofs break on every tool update;
  the report cannot separate proved items from assumptions.

## 7. Risks and non-goals

- Alpha churn: proofs may break on tool updates; mitigated by pinning the revision and the advisory CI job.
- A proof is relative to its specification; a wrong specification proves the wrong thing. Specifications get the same review as
  code, and the report must state the assumptions.
- Linux-only sandbox: the job is Linux-only; developers on Windows read the CI report.
- Non-goals: replacing Kani, Miri, loom or the ghost layer; verifying the whole allocator; adding Anneal to the default
  `npm run check` path; any change to shipped behaviour.
