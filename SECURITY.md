# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| Latest `0.x` release (see [crates.io](https://crates.io/crates/sefer-alloc)) | Yes |
| Earlier releases | No |

Only the latest published `0.x` release on [crates.io](https://crates.io)
receives security patches. Users on older releases are encouraged to upgrade.


## What the allocator does not do

- **It does not erase memory.** A new block from `alloc` can hold what its last
  owner wrote, also another thread, and the first bytes of a reused small block
  hold allocator data with heap addresses (8 bytes; up to 36 with
  `small-lane-batch`). Safe Rust cannot read them; `unsafe` or FFI code that hands
  out an uninitialised buffer can leak them. Programs erase their own secrets.
  `alloc_zeroed` always returns zeroes. `CachedPayloadDecommit::Release` is a
  memory setting, not a way to erase data.
- **`production` does not check for misuse.** A double free, a foreign or an
  interior pointer is undefined behaviour, as the `GlobalAlloc` contract says.
  `misuse-checks` and `hardened` reject part of such calls. `small-lane-batch`
  accepts more damaged free-list links than `production` does.


## What `hardened` does and does not protect against

`hardened` detects part of the wrong calls made by the freeing thread and checks
free-list links. It is not a mitigation against an attacker who already has a
memory error in the program. Every row below needs the program to break the
memory rules first. From reading the code; "dropped" means the call does
nothing.

| Program error | `production` | with `misuse-checks` | `hardened` |
|---|---|---|---|
| Double free of a small block by its own thread, before the block is issued again | not detected; the block gets two owners | dropped and counted | dropped and counted |
| The same after the block was issued again | frees the new owner's block | same | same |
| Interior or misaligned pointer to a small block, own thread | can enter the magazine and be issued again | dropped and counted | dropped and counted |
| Layout of another size class, own thread | enters the other class's magazine | dropped and counted | dropped and counted |
| Another thread frees a 16-aligned interior address | the owner aborts the process later | dropped by the freeing thread and counted | dropped by the freeing thread and counted |
| Pointer that is not from this allocator | dropped and counted in `foreign_or_unroutable_frees` | same | same |
| Write after free into a free-list link | abort only if the link leaves the carved part of the segment or is not 16-aligned | same | abort unless the target is a free block of the same class |
| Write after free into a block held in a magazine; read after free | not detected | not detected | not detected |
| Overflow into a neighbouring live block | not detected | not detected | not detected |
| Damaged free-list head in a segment header | not checked | not checked | abort |
| Bump cursor of a segment damaged to below its metadata | not checked | not checked | abort |
| Damaged header of a Large block (other than its state word) | abort on free if the reservation, its length, the usable span or the payload offset no longer fit the block | same | same, and the layout is compared on free |
| Interior pointer to a Large block, own thread | frees the whole block | dropped and counted | dropped and counted |

The `production` column also covers `production-fast`, with one difference: its
grouped free-list links (`small-lane-batch`) accept a link damaged by adding 1
to 7. Dropped calls of the own thread do not stop the program and print nothing;
`AllocStats::rejected_frees` counts them. No build has encoded free-list pointers, random
placement, quarantine, erase on free, canaries or guard pages.

### Comparison with other hardened allocators

As described in each project's own documentation on 2026-12-25.

| Protection | sefer-alloc `hardened` | mimalloc secure | snmalloc (checks) | hardened_malloc |
|---|---|---|---|---|
| Guard pages around metadata | no | yes | not compared | metadata fully separate |
| Guard zones around blocks | no | at the end of a 64 KiB page with `MI_SECURE_FULL`; sampled with `MI_GUARDED` | no | random size, for large blocks |
| Free-list pointer encoding | no | per-page keys | XOR key forward, signed backward edge | no free lists inside blocks |
| Random placement | no | yes | yes | random slot |
| Quarantine | no | no | no | queue and random swap |
| Erase on free and write-after-free check | no | no | no | yes |
| Canaries | no | no | no | yes |
| Double free | dropped and counted | detected and ignored | noticed when the block is issued again | every invalid free is detected |

Sources:
[mimalloc, Secure Mode](https://github.com/microsoft/mimalloc/blob/master/readme.md),
[hardened_malloc, Security properties](https://github.com/GrapheneOS/hardened_malloc/blob/main/README.md),
[snmalloc security](https://github.com/microsoft/snmalloc/blob/main/docs/security/README.md) and
[free-list protection](https://github.com/microsoft/snmalloc/blob/main/docs/security/FreelistProtection.md).


## Reporting a vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Public disclosure before a fix is available gives potential attackers advance
notice and puts users at risk.

Use the private
[Security Advisory](../../security/advisories/new) form on this repository
(GitHub → Security tab → "Report a vulnerability"). This channel is
confidential; only the maintainers and invited collaborators can see the report.

Include in the report:

- A concise description of the vulnerability.
- The `sefer-alloc` version(s) affected.
- Minimal reproduction steps or proof-of-concept code.
- The `rustc` / OS / target triple of the environment where you reproduced it.
- Whether the bug is triggered by the default feature set or requires a
  non-default feature (e.g. `experimental`, `alloc-core`, `alloc-global`,
  `production`) — see `[features]` in `Cargo.toml` for the current feature
  list.
- (If known) which invariant from [`docs/INVARIANTS.md`](docs/INVARIANTS.md)
  is violated.


## Response timeline

| Milestone | Target |
|---|---|
| Initial acknowledgement | within 72 hours |
| Triage and severity assessment | within 1 week |
| Coordinated patch + advisory | within 90 days (critical: sooner) |

We follow a coordinated disclosure model. If you have a hard deadline (e.g.,
conference deadline, vendor disclosure policy), please mention it in your
report and we will do our best to accommodate.


## Scope

### In scope

The following are considered security vulnerabilities in this project:

- **Memory safety** — use-after-free, out-of-bounds reads/writes, uninitialized
  reads, dangling references, pointer provenance violations.
- **Use-after-free via stale handles** — a `Handle` that should return `None`
  after the backing slot is freed instead returns a reference to freed or
  reused memory.
- **Data races** — unsound concurrent access in `SyncRegion`,
  `LockFreeRegion`, or the epoch reclamation path that results in undefined
  behaviour (not merely a logic error).
- **`unsafe` contract violations** — a caller that upholds all documented
  preconditions for a `safe` or `unsafe` public API still experiences UB.
- **Soundness holes in safe abstractions** — triggering UB through safe Rust
  code alone (no `unsafe` blocks in the calling code).
- **Panics or unwinding out of any `GlobalAlloc` method** — unwinding across
  a `GlobalAlloc` boundary is undefined behaviour per the `std` documentation,
  and is in scope if reachable.

### Out of scope

The following are **not** considered security vulnerabilities:

- Denial-of-service via excess allocation requests — by design, callers control
  memory consumption and the allocator does not impose quotas.
- Panics reachable through documented panic conditions (e.g., capacity overflow
  with `expect`) — except unwinding out of any `GlobalAlloc` method, which is
  undefined behaviour per the `std` documentation and is in scope if
  reachable.
- Contract violations of `unsafe` APIs — a double free or a wrong `Layout`
  passed to `GlobalAlloc`/`AllocCore` (both `unsafe`) is a caller-contract
  violation, not a vulnerability, unless the observable behaviour is worse
  than documented (the code explicitly does not guarantee detection of
  duplicate own-thread frees — see
  `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs`).

- Performance degradation without a safety impact.
- Findings that require arbitrary code execution on the host already (e.g.,
  exploiting a separate vulnerability) to trigger.
- Reports about crates in `[dev-dependencies]` that are not reachable from
  library code.

Feature status: the `internals` and `bench-internals` features are
test/diagnostic surfaces and are outside the security scope, except where a
hole is reachable from safe code without those features. The `experimental`
and `batch-api` features are prototype features:
soundness issues in them are accepted as reports at reduced severity, and no
security guarantees are made for them.

Related supply-chain note: Cargo features are additive and unified across
the dependency graph, so any dependency can enable `virgin-zero-skip`, `hardened`, or `bench-internals` and silently change the
global allocator's behavior for the whole binary (skipped
zero fills, new abort paths, extra measurement hooks). Verify the feature
set that actually ships (`cargo tree -e features -i sefer-alloc`) before
relying on allocator-level guarantees; the README's Security section
("Additive features can change the global allocator") lists what each of
these features changes.

## Hall of fame

Researchers who responsibly disclose valid vulnerabilities will be credited here
(with permission).

| Researcher | Issue | Version fixed |
|---|---|---|
| (TBD) | — | — |
