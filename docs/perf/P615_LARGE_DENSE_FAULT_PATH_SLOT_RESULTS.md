# P615 — large_dense fault-path slot results (Handles A and B on the u256k base): measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used

Task #527 (parent #525 / card 162, task #363; design `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md`, PR 624; slot package `docs/perf/p615/`, PR 625). Measurement-only report for the preregistered P615 fault-path slot: three CI runs of ONE slot definition, each four jobs (one scenario per job: `large_dense` primary plus `large`/`wild`/`phase` guards), one host per job, hosts and runs NEVER pooled or averaged. **Runtime code, defaults, thresholds and shipped behavior are unchanged; no outcome authorizes or recommends a default change** — `perf(runtime)` was not used. No allocator code was executed locally; the slot judge binaries are NOT committed (their sha256 travels in each job's `vj-*.sha256` sidecars and in the manifest) and were never run from the archives. The frozen `docs/perf/p615/p615_slot_tools.py`, `p615_slot.yml`, `p615_slot_shell_emul.py` and fixtures, and `docs/perf/p607/**`, `p610/**`, `p614/**`, were not touched.

Every table and every number below is reproduced verbatim from the fail-closed digest `docs/perf/p615/p615_results_digest.py` (default mode, `python -B -I -X utf8`), which reads ONLY the committed archives `docs/perf/p615/results/p615-<run>-<scenario>.tar.gz` (verified against `manifest.json`: archive bytes + sha256, exact member list, per-member bytes + sha256, `source_identity`, binary sha256 sidecars, CR-free text), IMPORTS the frozen `p615_slot_tools.py` (which imports the frozen P607/P610/P601 machinery and the frozen P606/P607 rule functions by import — one implementation, no copied formulas), and — before any number is printed — requires each job's archived `reducer.txt` to be reproduced BYTE FOR BYTE by the same frozen reducer on the archived members and reconciled line by line against independently recomputed frozen values. No table is hand-written. Companion CSV: `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS_summary.csv` (written by the same digest run). Archive layout and reproduction commands: `docs/perf/p615/results/README.md`.

## Scope

One preregistered slot definition (`docs/perf/p615/p615_slot.yml`, docs-tree only, manual dispatch; one job per scenario): primary `large_dense` plus guards `large`, `wild`, `phase`; arms in frozen order `sefer`, `sefer_control` (control anchor), `p606_u256k` (in-slot comparison base), `p615_a` (u256k + `prefault_fresh_large(true)`, Handle A / CAND-1), `p615_b` (u256k + `prefer_used_large_prefix(true)`, Handle B / CAND-2), `p615_ab` (both handles), `mi` (direct mimalloc); n=20 paired clean reps plus n=15 diagnostic repeats per (run, job); ABBA order; paired 95% t intervals on same-repetition log ratios (frozen P601 machinery). The slot was dispatched three times with the SAME slot definition (run 1 primary; runs 2–3 are the two SS8(a) repeats launched after the wild control anchor failed in run 1; see Procedure below). Each job ran on its own host; hosts and runs are never pooled.

## Allocator layer under test

Direct `GlobalAlloc` calls on static `SeferAlloc` instances at the G1 judge layer (`examples/g1_wild_judge`; the P615 arm statics built via `SeferAlloc::with_dense_config`, `examples/g1_wild_judge/p615_stack.rs`) — **NOT** the installed `#[global_allocator]` chain; `mi` is direct mimalloc. Every verdict prices this layer only; behavior of a real application installing these configs as its own `#[global_allocator]` is NOT measured and NOT claimed (design §0/§6).

## Identity

<!-- GENERATED:P615-RES:identity BEGIN -->
- Data source: archived slot archives in docs/perf/p615/results (sha256 verified against manifest.json)
- Slot p615: THREE CI runs of ONE slot definition (slot commit 1ba413c020305abe36ba3b650fc3b1b3cb766fd8; runner ubuntu-latest; workflow_dispatch; workflow input seed = 0 (base), per-repeat record seed = base + rep (1..20 clean / 1..15 diag), scale 1; never pooled, never averaged)
- run1: run id 50601403744; carrier p739-p615-slot-run1-20261220; archive tag archive/p739-p615-slot-run1-20261220; role primary (first preregistered dispatch)
- run2: run id 50602271899; carrier p740-p615-slot-run2-20261220; archive tag archive/p740-p615-slot-run2-20261220; role repeat 1 of 2 (SS8(a); re-dispatched because the run1 wild control anchor left [0.98, 1.02])
- run3: run id 50602935947; carrier p741-p615-slot-run3-20261220; archive tag archive/p741-p615-slot-run3-20261220; role repeat 2 of 2 (SS8(a); re-dispatched because the run1 wild control anchor left [0.98, 1.02])
- TWO trees, named separately: source commit 81db2474713a918d70efd89d6b4d359a3c1feb1f (origin/main, PR #625 merge) with ITS tree ac3e85695597af74aa5da8c7c1a394a35ae76e19; slot commit 1ba413c020305abe36ba3b650fc3b1b3cb766fd8 with ITS tree 6a7cc3f23f2d46fe2b54fc077d5b90b0f01b320f; carrier differs from the source ONLY in .github/workflows/g1-leafpool-paired.yml (read-only `git diff --stat`: 1 file changed); the trees are DISTINCT
- Arms (design SS2, frozen order): sefer, sefer_control, p606_u256k, p615_a, p615_b, p615_ab, mi
- clean n=20, diag n=15 per (run, job); paired 95% t intervals on same-repetition log ratios (frozen P601 machinery); diagnostic wall time NEVER used
- cargo_lock_sha256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4; each job's archived source_identity.txt matches the slot commit, the slot tree and this Cargo.lock sha256 (verified fail-closed)
- run1 large_dense (job p615-slot-large_dense): archive p615-run1-large_dense.tar.gz 96282 bytes, sha256 da5181b15d4cac94e9e47171933f8efcae6fce98adc5f8a79fb5fe3f15335855, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=INTEL(R) XEON(R) PLATINUM 8573C; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: INTEL(R) XEON(R) PLATINUM 8573C; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean fde61f08bb39b4363de6385accf493303068ee038cf2826618b67ea5f50cf493, diag 5bba20c2dfde6b7a08bbd9aef589d5e29f292ed063476199c1e33107eb925eb9
- run1 large (job p615-slot-large): archive p615-run1-large.tar.gz 93054 bytes, sha256 c22c28e23ed609eee16e33f073f9d74b586e5a886c12d70623142f96e7f00918, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=INTEL(R) XEON(R) PLATINUM 8573C; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: INTEL(R) XEON(R) PLATINUM 8573C; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean 8e9df0acf6346cbf72ecace6cf8a109fa04afaa408e2dfd539c126286086d3b0, diag 26b0f867701105c9f132f13771030e67753ca336e011f85a6bded7ec23adbac9
- run1 wild (job p615-slot-wild): archive p615-run1-wild.tar.gz 87878 bytes, sha256 c80feb1bd4a6a6e007ef5e110b7b68e980f1632a657f170b7f16def1e7921f03, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=INTEL(R) XEON(R) PLATINUM 8573C; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: INTEL(R) XEON(R) PLATINUM 8573C; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean cfa41e3bf880b62f31424043ad1d7bed5152e1236027f4be8184c6653330616a, diag f054bd4420f82f4b2601881d5d87c64a6a4963fb2ac8f16154496051a0af25f3
- run1 phase (job p615-slot-phase): archive p615-run1-phase.tar.gz 88346 bytes, sha256 02b4f50fa1e63defb131b1db25814a2636f41e665bf14b9ba6b1af0c0fa9878b, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=AMD EPYC 9V74 80-Core Processor; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: AMD EPYC 9V74 80-Core Processor; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean 0ece9df3957ca87c8f337f08b02e341387e86b35d10c70e91dd8cb7eb4981f36, diag 817af18e097fa9f22837952d51913f96b2a04fc0beb84dc6c16267efa47a13b2
- run2 large_dense (job p615-slot-large_dense): archive p615-run2-large_dense.tar.gz 96085 bytes, sha256 87022eef6de1190b2a1bf44c87934466d0f0c8ea2c6d68136f8189799846adfb, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=INTEL(R) XEON(R) PLATINUM 8573C; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: INTEL(R) XEON(R) PLATINUM 8573C; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean eb6b867c16da9d2153820cf5939a2bebb0a7213a283914966c107d8f359ad4f9, diag 14f5059a44b95197a007c9da7131140b8271f39d8e747c73a0c10c214d24dfc1
- run2 large (job p615-slot-large): archive p615-run2-large.tar.gz 92718 bytes, sha256 577a7b9b4a8cade5d163d42207805f18f405fe99799416dfb1a7aa40f18b139e, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=Intel(R) Xeon(R) 6973P-C; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: Intel(R) Xeon(R) 6973P-C; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean 2bba9aabcf99e0393f77794403b71a86a9a27cca3e989740e888bbb0e0b8a304, diag 652a9b9748b08a7cd82dab76d595abf14577582b00be83755d520cfbe128febf
- run2 wild (job p615-slot-wild): archive p615-run2-wild.tar.gz 87946 bytes, sha256 0349ba282387af7fdee83b69f6f89231a88182264950d190afee6fc410178983, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=AMD EPYC 7763 64-Core Processor; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: AMD EPYC 7763 64-Core Processor; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean e54dead4db8a7d0089dac65e80d4f4d175bffb5781654086fd8a623244d81ae6, diag 4b5b72bc7d8d1fed6abb1323e201bc0ea5d150ee05a56a3eda986c67fb2011ce
- run2 phase (job p615-slot-phase): archive p615-run2-phase.tar.gz 88996 bytes, sha256 1aebd6b27f63987658fd67b9341c3a3447a25dcfd77eaa3ed783b57096544033, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=AMD EPYC 9V74 80-Core Processor; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: AMD EPYC 9V74 80-Core Processor; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean 79fb43a83a12c360c1ce3a5fdc333bb2922a51d0288d453a27f2025ba834caef, diag 652a9b9748b08a7cd82dab76d595abf14577582b00be83755d520cfbe128febf
- run3 large_dense (job p615-slot-large_dense): archive p615-run3-large_dense.tar.gz 96468 bytes, sha256 e832b9a8b35026501981c343ac8894f2a12da1bd977fdcd4f0a0223f5e56ea89, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=INTEL(R) XEON(R) PLATINUM 8573C; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: INTEL(R) XEON(R) PLATINUM 8573C; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean 73270b5c99f64a867849d0e7c67ab8f41fedef815eece8e25292552db2c924ca, diag b290d5d3aa922c7d094e3af596fb1c37f181a9ec1be20e69d4125695e9b03704
- run3 large (job p615-slot-large): archive p615-run3-large.tar.gz 93197 bytes, sha256 9c57fce4e0b8bcd62f5613eee214c1f564226bf17af0a896896df2b5ae38acc8, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=runnervmee2he; cpu=Intel(R) Xeon(R) 6973P-C; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: Intel(R) Xeon(R) 6973P-C; host_kernel: Linux 7.0.0-1024-azure; thp: always [madvise] never; binaries sha256: clean 7fac60edaba3fa9e66cedef844d9f5bafb3d9dbc1abc45336af24db5436fcae8, diag 62861c9b028ef02f4d0e9a329c10dc6f32940a3b62b3f07ff6d779cac952f896
- run3 wild (job p615-slot-wild): archive p615-run3-wild.tar.gz 87730 bytes, sha256 03fb0b596015294ee5b003517c2f9be6b403e24d3954bf5d5e3a98a56e65f237, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=ip-10-0-139-254; cpu=Intel(R) Xeon(R) 6975P-C; kernel=Linux 7.0.0-1021-aws; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: Intel(R) Xeon(R) 6975P-C; host_kernel: Linux 7.0.0-1021-aws; thp: always [madvise] never; binaries sha256: clean ed6dd8e8aef05c8f3bc97d19d0a010937f861cf4925db9aa1e6e875fb3d154a9, diag 6ed4c46ca984a355384d949b4a1e4a71c7d403b2adeea48c2e3bef11ac16629a
- run3 phase (job p615-slot-phase): archive p615-run3-phase.tar.gz 88492 bytes, sha256 1f4c7cc2d3485cef882904c6d4bb85eab27a2b51b46eaddd5c218820b6c8f7b4, 750 members (under the 2 MiB tier bound; per-run files committed verbatim; binaries NOT committed); host: host=ip-10-0-128-243; cpu=Intel(R) Xeon(R) 6975P-C; kernel=Linux 7.0.0-1021-aws; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); host_cpu: Intel(R) Xeon(R) 6975P-C; host_kernel: Linux 7.0.0-1021-aws; thp: always [madvise] never; binaries sha256: clean ae04474a814907448a7a1052c120db8a3bfab1bfd8eff70c8d8dc98d7e4f1711, diag aca7e91b20e2af8e532206fe8c997183458fa4e0eb680e10a70a7ec11f853013
<!-- GENERATED:P615-RES:identity END -->

Three CI runs of ONE slot commit (slot commit `1ba413c020305abe36ba3b650fc3b1b3cb766fd8`, its tree `6a7cc3f23f2d46fe2b54fc077d5b90b0f01b320f`) on three carriers (`p739-p615-slot-run1-20261220`, `p740-p615-slot-run2-20261220`, `p741-p615-slot-run3-20261220`, each tagged `archive/<carrier>`); the source is origin/main `81db2474713a918d70efd89d6b4d359a3c1feb1f` (PR #625 merge, tree `ac3e85695597af74aa5da8c7c1a394a35ae76e19`). The carrier differs from the source ONLY in `.github/workflows/g1-leafpool-paired.yml` (read-only `git diff --stat`: 1 file changed); the two trees are DISTINCT and recorded as distinct. Each job's archived `source_identity.txt` matches the slot commit, the slot tree and the Cargo.lock sha256 (verified fail-closed by the digest). Hosts per (run, job) are in the GENERATED block above; `large_dense` ran on the same CPU class in all three runs, while `large`, `wild` and `phase` changed host class between runs — **no cross-run or cross-host pooling exists anywhere in this report**. The archived records carry per-repeat `seed` = repeat index (rep 1 carries seed 1, consistent with the declared base seed 0 and `BASE_SEED + rep`) and `scale` 1.

## Procedure SS8(a)

What was run and why: run 1 is the first, preregistered dispatch (run id `50601403744`, carrier `p739-p615-slot-run1-20261220`). Its data put the `sefer_control` anchor outside [0.98, 1.02] on `wild`; design §3 / P607 §8(a) prescribes up to two re-dispatches of the SAME slot definition before any verdict is written, then UNKNOWN with the memory rule deciding. Runs 2 and 3 are those two repeats (run ids `50602271899`, `50602935947`; carriers/tags `p740-…`, `p741-…`). No slot parameter, arm list, threshold or Cargo surface changed; all three runs carry the same slot commit, tree and arm list.

Adopted reading of the scenario verdict (R-A — the design's per-job control gate):
- each job's control anchor (`sefer_control`/`sefer` CI in [0.98, 1.02]) is read from its own artifact; the primary dispatch is run 1;
- for `large_dense`, `large` and `phase` the run-1 control PASSed, so the scenario verdict is the run-1 verdict; runs 2–3 are reported descriptively and are never pooled or used to replace the primary; a repeat whose own control failed states its own time verdicts as UNKNOWN (run 3 `large`, run 2 `phase`);
- for `wild` the run-1 control failed and the control still fails in both allowed repeats, so per SS8(a) the time verdict is UNKNOWN and the memory rule decides.

Alternative reading listed (R-B — stricter; NOT adopted): treat the three same-definition dispatches as one repeat campaign, so a control failure in ANY dispatch downgrades that scenario's time verdict to UNKNOWN (it would add run 3 `large` and run 2 `phase`). Under R-B no outcome letter and no memory verdict changes: `large_dense` (control PASS in all three runs) keeps C and letter D; `wild` stays UNKNOWN with the memory rule deciding; on `large` and `phase` only the time labels change to UNKNOWN while every memory status is unchanged (`p615_a`/`p615_ab` breach vs `mi` on `large`, `p615_b` no breach; all three breach on `phase`). R-A is adopted because design §3 gates the time claim on the control anchor of the job that carries the claim (per-job `sefer_control`), and run 1 is the preregistered primary dispatch.

## Preregistered criteria vs outcome

The criteria were frozen BEFORE any data (design §3; constants live in the frozen `p615_slot_tools.py`): substantial on `large_dense` iff the paired 95% interval UPPER of arm/`p606_u256k` <= 0.90, OR the memory reverse rule (median peak-RSS ratio <= 0.90 AND median delta <= −32 MiB); point estimate <= 0.90 with upper > 0.90 is "indicative, below the preregistered bar" (no flag ordered, reported as-is); parity with `mi` (upper <= 1.10) is a SEPARATE reported column; guards: guard time-ratio upper > 1.10 vs `p606_u256k` or a guard memory breach vs `mi` (ratio > 1.10 AND delta > 64 MiB, the frozen dual rule) -> "under a flag"; fault counters are MECHANISM evidence, never time evidence; outcome letters A/B/C/D; control anchor in [0.98, 1.02] with the P607 §8(a) re-dispatch procedure.

<!-- GENERATED:P615-RES:oracles BEGIN -->
### Oracles per (run, job) (GENERATED; control anchor, R26-4 config readback, R30-8 activation counters; diagnostic records never timing evidence)

- run1 large_dense (job p615-slot-large_dense; host_cpu INTEL(R) XEON(R) PLATINUM 8573C): control anchor (sefer_control/sefer) CI=[0.994909,1.009983] in [0.98, 1.02]: PASS; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a GATE PASS 15/15 (prefault_attempts>0); p615_b GATE PASS 15/15 (prefix_cache_hits>0); p615_ab GATE PASS 15/15 (prefault_attempts>0, prefix_cache_hits>0)
- run1 large (job p615-slot-large; host_cpu INTEL(R) XEON(R) PLATINUM 8573C): control anchor (sefer_control/sefer) CI=[0.984457,1.005741] in [0.98, 1.02]: PASS; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)
- run1 wild (job p615-slot-wild; host_cpu INTEL(R) XEON(R) PLATINUM 8573C): control anchor (sefer_control/sefer) CI=[0.974700,1.012154] in [0.98, 1.02]: timing UNKNOWN; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)
- run1 phase (job p615-slot-phase; host_cpu AMD EPYC 9V74 80-Core Processor): control anchor (sefer_control/sefer) CI=[0.993507,1.007744] in [0.98, 1.02]: PASS; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)
- run2 large_dense (job p615-slot-large_dense; host_cpu INTEL(R) XEON(R) PLATINUM 8573C): control anchor (sefer_control/sefer) CI=[0.998377,1.002284] in [0.98, 1.02]: PASS; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a GATE PASS 15/15 (prefault_attempts>0); p615_b GATE PASS 15/15 (prefix_cache_hits>0); p615_ab GATE PASS 15/15 (prefault_attempts>0, prefix_cache_hits>0)
- run2 large (job p615-slot-large; host_cpu Intel(R) Xeon(R) 6973P-C): control anchor (sefer_control/sefer) CI=[0.991376,1.005858] in [0.98, 1.02]: PASS; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)
- run2 wild (job p615-slot-wild; host_cpu AMD EPYC 7763 64-Core Processor): control anchor (sefer_control/sefer) CI=[0.936058,1.029279] in [0.98, 1.02]: timing UNKNOWN; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)
- run2 phase (job p615-slot-phase; host_cpu AMD EPYC 9V74 80-Core Processor): control anchor (sefer_control/sefer) CI=[0.987061,1.041105] in [0.98, 1.02]: timing UNKNOWN; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)
- run3 large_dense (job p615-slot-large_dense; host_cpu INTEL(R) XEON(R) PLATINUM 8573C): control anchor (sefer_control/sefer) CI=[0.987633,1.003173] in [0.98, 1.02]: PASS; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a GATE PASS 15/15 (prefault_attempts>0); p615_b GATE PASS 15/15 (prefix_cache_hits>0); p615_ab GATE PASS 15/15 (prefault_attempts>0, prefix_cache_hits>0)
- run3 large (job p615-slot-large; host_cpu Intel(R) Xeon(R) 6973P-C): control anchor (sefer_control/sefer) CI=[0.978279,0.999181] in [0.98, 1.02]: timing UNKNOWN; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)
- run3 wild (job p615-slot-wild; host_cpu Intel(R) Xeon(R) 6975P-C): control anchor (sefer_control/sefer) CI=[0.975428,1.014540] in [0.98, 1.02]: timing UNKNOWN; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)
- run3 phase (job p615-slot-phase; host_cpu Intel(R) Xeon(R) 6975P-C): control anchor (sefer_control/sefer) CI=[0.995767,1.015553] in [0.98, 1.02]: PASS; R26-4 p615_stack requested==publication==resolved==arm pair with config_conflicts_delta==0 in 105/105 p615-arm records (numerator = complete oracle records, denominator = all clean+diag records of p615_a/p615_b/p615_ab); R30-8: p615_a recorded, not gated (guard); p615_b recorded, not gated (guard); p615_ab recorded, not gated (guard)

| run | scenario | arm | n | prefault_attempts | prefault_activations | prefault_refusals | prefix_cache_hits | prefix_tie_deviations | R30-8 gate |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| run1 | large_dense | p615_a | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 0 [0..0] | 0 [0..0] | GATE PASS 15/15 (prefault_attempts>0) |
| run1 | large_dense | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | GATE PASS 15/15 (prefix_cache_hits>0) |
| run1 | large_dense | p615_ab | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | GATE PASS 15/15 (prefault_attempts>0, prefix_cache_hits>0) |
| run1 | large | p615_a | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run1 | large | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | recorded, not gated (guard) |
| run1 | large | p615_ab | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | recorded, not gated (guard) |
| run1 | wild | p615_a | 15 | 283 [278..321] | 283 [278..321] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run1 | wild | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 4775 [4608..4826] | 4275 [4088..4678] | recorded, not gated (guard) |
| run1 | wild | p615_ab | 15 | 283 [278..321] | 283 [278..321] | 0 [0..0] | 4775 [4608..4826] | 4275 [4088..4678] | recorded, not gated (guard) |
| run1 | phase | p615_a | 15 | 685 [666..730] | 685 [666..730] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run1 | phase | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 1883 [1850..2001] | 814 [786..880] | recorded, not gated (guard) |
| run1 | phase | p615_ab | 15 | 685 [666..730] | 685 [666..730] | 0 [0..0] | 1883 [1850..2001] | 814 [786..880] | recorded, not gated (guard) |
| run2 | large_dense | p615_a | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 0 [0..0] | 0 [0..0] | GATE PASS 15/15 (prefault_attempts>0) |
| run2 | large_dense | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | GATE PASS 15/15 (prefix_cache_hits>0) |
| run2 | large_dense | p615_ab | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | GATE PASS 15/15 (prefault_attempts>0, prefix_cache_hits>0) |
| run2 | large | p615_a | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run2 | large | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | recorded, not gated (guard) |
| run2 | large | p615_ab | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | recorded, not gated (guard) |
| run2 | wild | p615_a | 15 | 283 [278..321] | 283 [278..321] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run2 | wild | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 4775 [4608..4826] | 4275 [4088..4678] | recorded, not gated (guard) |
| run2 | wild | p615_ab | 15 | 283 [278..321] | 283 [278..321] | 0 [0..0] | 4775 [4608..4826] | 4275 [4088..4678] | recorded, not gated (guard) |
| run2 | phase | p615_a | 15 | 685 [666..730] | 685 [666..730] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run2 | phase | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 1883 [1850..2001] | 814 [786..880] | recorded, not gated (guard) |
| run2 | phase | p615_ab | 15 | 685 [666..730] | 685 [666..730] | 0 [0..0] | 1883 [1850..2001] | 814 [786..880] | recorded, not gated (guard) |
| run3 | large_dense | p615_a | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 0 [0..0] | 0 [0..0] | GATE PASS 15/15 (prefault_attempts>0) |
| run3 | large_dense | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | GATE PASS 15/15 (prefix_cache_hits>0) |
| run3 | large_dense | p615_ab | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | GATE PASS 15/15 (prefault_attempts>0, prefix_cache_hits>0) |
| run3 | large | p615_a | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run3 | large | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | recorded, not gated (guard) |
| run3 | large | p615_ab | 15 | 219 [166..228] | 219 [166..228] | 0 [0..0] | 3838 [3800..3852] | 2689 [2451..2877] | recorded, not gated (guard) |
| run3 | wild | p615_a | 15 | 283 [278..321] | 283 [278..321] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run3 | wild | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 4775 [4608..4826] | 4275 [4088..4678] | recorded, not gated (guard) |
| run3 | wild | p615_ab | 15 | 283 [278..321] | 283 [278..321] | 0 [0..0] | 4775 [4608..4826] | 4275 [4088..4678] | recorded, not gated (guard) |
| run3 | phase | p615_a | 15 | 685 [666..730] | 685 [666..730] | 0 [0..0] | 0 [0..0] | 0 [0..0] | recorded, not gated (guard) |
| run3 | phase | p615_b | 15 | 0 [0..0] | 0 [0..0] | 0 [0..0] | 1883 [1850..2001] | 814 [786..880] | recorded, not gated (guard) |
| run3 | phase | p615_ab | 15 | 685 [666..730] | 685 [666..730] | 0 [0..0] | 1883 [1850..2001] | 814 [786..880] | recorded, not gated (guard) |

Counter cells are median [min..max] over the 15 diagnostic repeats of the arm (exact P481 deltas); gate applies in large_dense only, guard scenarios record the counters without gating them.
<!-- GENERATED:P615-RES:oracles END -->

<!-- GENERATED:P615-RES:time BEGIN -->
### Paired time ratios (GENERATED; arm/p606_u256k and arm/mi: geomean ratio, two-sided 95% t interval on same-repetition log ratios, n=20, df=19; SS3 rules: substantial upper <= 0.90 vs p606_u256k on large_dense, guard upper <= 1.10 vs p606_u256k, parity upper <= 1.10 vs mi is a separate column)

| run | scenario | arm | median ns | ratio vs p606_u256k | 95%% CI vs p606_u256k | verdict vs p606_u256k | ratio vs mi | 95%% CI vs mi | parity upper <= 1.10 vs mi |
|---|---|---|---:|---:|---|---|---:|---|---|
| run1 | large_dense | sefer | 64296.560 | 1.541544 | [1.522949,1.560367] | context | 1.678308 | [1.652180,1.704850] | NO |
| run1 | large_dense | sefer_control | 64356.504 | 1.545271 | [1.527016,1.563745] | context | 1.682366 | [1.655669,1.709493] | NO |
| run1 | large_dense | p606_u256k | 41136.789 | 1.000000 | [1.000000,1.000000] | base | 1.088719 | [1.075490,1.102110] | NO |
| run1 | large_dense | p615_a | 40868.928 | 1.009905 | [0.993826,1.026243] | NO | 1.099502 | [1.078303,1.121119] | NO |
| run1 | large_dense | p615_b | 40928.902 | 0.996930 | [0.991867,1.002019] | NO | 1.085376 | [1.073692,1.097188] | PASS |
| run1 | large_dense | p615_ab | 40961.283 | 0.998819 | [0.993538,1.004127] | NO | 1.087433 | [1.075701,1.099292] | PASS |
| run1 | large_dense | mi | 38098.900 | 0.918511 | [0.907350,0.929809] | context | 1.000000 | [1.000000,1.000000] | PASS |
| run1 | large | sefer | 7163.136 | 0.496795 | [0.480412,0.513736] | context | 0.494686 | [0.469784,0.520907] | PASS |
| run1 | large | sefer_control | 7199.186 | 0.494332 | [0.478029,0.511190] | context | 0.492233 | [0.467878,0.517856] | PASS |
| run1 | large | p606_u256k | 14026.191 | 1.000000 | [1.000000,1.000000] | base | 0.995754 | [0.962895,1.029734] | PASS |
| run1 | large | p615_a | 22623.399 | 1.598721 | [1.572387,1.625496] | under a flag (guard time price) | 1.591933 | [1.546336,1.638875] | NO |
| run1 | large | p615_b | 14255.894 | 1.009970 | [1.006317,1.013635] | within guard | 1.005681 | [0.972657,1.039827] | PASS |
| run1 | large | p615_ab | 22738.170 | 1.611771 | [1.575699,1.648669] | under a flag (guard time price) | 1.604928 | [1.571098,1.639486] | NO |
| run1 | large | mi | 14052.561 | 1.004264 | [0.971124,1.038535] | context | 1.000000 | [1.000000,1.000000] | PASS |
| run1 | wild | sefer | 19.276 | 0.612377 | [0.603099,0.621797] | context | 1.032961 | [1.020075,1.046011] | UNKNOWN |
| run1 | wild | sefer_control | 18.974 | 0.608244 | [0.594924,0.621861] | context | 1.025990 | [1.002967,1.049541] | UNKNOWN |
| run1 | wild | p606_u256k | 31.376 | 1.000000 | [1.000000,1.000000] | base | 1.686807 | [1.650701,1.723703] | UNKNOWN |
| run1 | wild | p615_a | 31.445 | 1.002824 | [0.995475,1.010227] | UNKNOWN | 1.691571 | [1.654384,1.729593] | UNKNOWN |
| run1 | wild | p615_b | 31.594 | 1.014157 | [0.996573,1.032051] | UNKNOWN | 1.710687 | [1.667650,1.754834] | UNKNOWN |
| run1 | wild | p615_ab | 31.697 | 1.008055 | [0.997127,1.019103] | UNKNOWN | 1.700395 | [1.667442,1.734000] | UNKNOWN |
| run1 | wild | mi | 18.505 | 0.592836 | [0.580146,0.605803] | context | 1.000000 | [1.000000,1.000000] | UNKNOWN |
| run1 | phase | sefer | 15.065 | 0.907035 | [0.896535,0.917659] | context | 1.108290 | [1.092705,1.124098] | NO |
| run1 | phase | sefer_control | 15.077 | 0.907579 | [0.897953,0.917309] | context | 1.108955 | [1.092975,1.125169] | NO |
| run1 | phase | p606_u256k | 16.544 | 1.000000 | [1.000000,1.000000] | base | 1.221882 | [1.204228,1.239795] | NO |
| run1 | phase | p615_a | 16.705 | 1.008455 | [0.991562,1.025636] | within guard | 1.232213 | [1.211244,1.253545] | NO |
| run1 | phase | p615_b | 16.630 | 1.000900 | [0.991326,1.010566] | within guard | 1.222981 | [1.207347,1.238818] | NO |
| run1 | phase | p615_ab | 16.652 | 1.004348 | [0.994654,1.014137] | within guard | 1.227195 | [1.210496,1.244125] | NO |
| run1 | phase | mi | 13.508 | 0.818409 | [0.806585,0.830407] | context | 1.000000 | [1.000000,1.000000] | PASS |
| run2 | large_dense | sefer | 66700.413 | 1.547283 | [1.533432,1.561259] | context | 1.681574 | [1.653743,1.709874] | NO |
| run2 | large_dense | sefer_control | 66790.927 | 1.547791 | [1.535334,1.560348] | context | 1.682126 | [1.655572,1.709106] | NO |
| run2 | large_dense | p606_u256k | 42406.175 | 1.000000 | [1.000000,1.000000] | base | 1.086792 | [1.073444,1.100306] | NO |
| run2 | large_dense | p615_a | 42391.593 | 0.999063 | [0.993254,1.004905] | NO | 1.085773 | [1.073597,1.098087] | PASS |
| run2 | large_dense | p615_b | 41814.471 | 0.996157 | [0.987566,1.004822] | NO | 1.082615 | [1.070878,1.094480] | PASS |
| run2 | large_dense | p615_ab | 41855.082 | 0.995424 | [0.988178,1.002724] | NO | 1.081819 | [1.069343,1.094441] | PASS |
| run2 | large_dense | mi | 39241.779 | 0.920139 | [0.908838,0.931581] | context | 1.000000 | [1.000000,1.000000] | PASS |
| run2 | large | sefer | 7581.793 | 0.493148 | [0.478334,0.508422] | context | 0.510143 | [0.490930,0.530107] | PASS |
| run2 | large | sefer_control | 7567.630 | 0.492453 | [0.478464,0.506852] | context | 0.509424 | [0.490608,0.528961] | PASS |
| run2 | large | p606_u256k | 14803.913 | 1.000000 | [1.000000,1.000000] | base | 1.034461 | [1.013304,1.056059] | PASS |
| run2 | large | p615_a | 24001.187 | 1.595916 | [1.566208,1.626188] | under a flag (guard time price) | 1.650912 | [1.627484,1.674678] | NO |
| run2 | large | p615_b | 14891.361 | 1.003097 | [0.997174,1.009055] | within guard | 1.037664 | [1.018984,1.056687] | PASS |
| run2 | large | p615_ab | 23830.710 | 1.595929 | [1.565699,1.626742] | under a flag (guard time price) | 1.650926 | [1.627874,1.674304] | NO |
| run2 | large | mi | 14669.460 | 0.966687 | [0.946917,0.986870] | context | 1.000000 | [1.000000,1.000000] | PASS |
| run2 | wild | sefer | 23.449 | 0.807745 | [0.766619,0.851078] | context | 1.221418 | [1.163406,1.282322] | UNKNOWN |
| run2 | wild | sefer_control | 23.377 | 0.792852 | [0.777468,0.808541] | context | 1.198898 | [1.173290,1.225064] | UNKNOWN |
| run2 | wild | p606_u256k | 29.342 | 1.000000 | [1.000000,1.000000] | base | 1.512132 | [1.480843,1.544083] | UNKNOWN |
| run2 | wild | p615_a | 29.145 | 0.988231 | [0.958037,1.019376] | UNKNOWN | 1.494336 | [1.454735,1.535015] | UNKNOWN |
| run2 | wild | p615_b | 28.961 | 0.979223 | [0.960426,0.998388] | UNKNOWN | 1.480715 | [1.455968,1.505883] | UNKNOWN |
| run2 | wild | p615_ab | 29.049 | 0.981577 | [0.960727,1.002880] | UNKNOWN | 1.484275 | [1.462336,1.506543] | UNKNOWN |
| run2 | wild | mi | 19.445 | 0.661318 | [0.647634,0.675291] | context | 1.000000 | [1.000000,1.000000] | UNKNOWN |
| run2 | phase | sefer | 15.235 | 0.911374 | [0.901769,0.921080] | context | 1.097884 | [1.049169,1.148860] | UNKNOWN |
| run2 | phase | sefer_control | 15.242 | 0.923880 | [0.903171,0.945064] | context | 1.112950 | [1.056267,1.172674] | UNKNOWN |
| run2 | phase | p606_u256k | 16.736 | 1.000000 | [1.000000,1.000000] | base | 1.204647 | [1.149063,1.262920] | UNKNOWN |
| run2 | phase | p615_a | 16.694 | 0.998455 | [0.989642,1.007346] | UNKNOWN | 1.202786 | [1.148172,1.259997] | UNKNOWN |
| run2 | phase | p615_b | 16.983 | 1.009039 | [1.000105,1.018053] | UNKNOWN | 1.215536 | [1.160543,1.273135] | UNKNOWN |
| run2 | phase | p615_ab | 16.755 | 1.004599 | [0.996791,1.012468] | UNKNOWN | 1.210187 | [1.153789,1.269343] | UNKNOWN |
| run2 | phase | mi | 13.672 | 0.830119 | [0.791816,0.870274] | context | 1.000000 | [1.000000,1.000000] | UNKNOWN |
| run3 | large_dense | sefer | 66324.179 | 1.545907 | [1.524484,1.567631] | context | 1.682888 | [1.653665,1.712628] | NO |
| run3 | large_dense | sefer_control | 66225.183 | 1.538753 | [1.518926,1.558840] | context | 1.675101 | [1.647599,1.703061] | NO |
| run3 | large_dense | p606_u256k | 41968.892 | 1.000000 | [1.000000,1.000000] | base | 1.088609 | [1.075435,1.101944] | NO |
| run3 | large_dense | p615_a | 41993.124 | 0.996692 | [0.993118,1.000279] | NO | 1.085008 | [1.072929,1.097222] | PASS |
| run3 | large_dense | p615_b | 41890.045 | 1.002622 | [0.994830,1.010476] | NO | 1.091463 | [1.077457,1.105652] | NO |
| run3 | large_dense | p615_ab | 41844.830 | 0.997241 | [0.993889,1.000604] | NO | 1.085606 | [1.072893,1.098469] | PASS |
| run3 | large_dense | mi | 39204.001 | 0.918604 | [0.907487,0.929856] | context | 1.000000 | [1.000000,1.000000] | PASS |
| run3 | large | sefer | 8058.872 | 0.497681 | [0.483384,0.512400] | context | 0.515955 | [0.497389,0.535214] | UNKNOWN |
| run3 | large | sefer_control | 8048.249 | 0.492044 | [0.475227,0.509456] | context | 0.510112 | [0.489058,0.532071] | UNKNOWN |
| run3 | large | p606_u256k | 16065.674 | 1.000000 | [1.000000,1.000000] | base | 1.036719 | [1.010252,1.063880] | UNKNOWN |
| run3 | large | p615_a | 25405.478 | 1.597476 | [1.567438,1.628090] | UNKNOWN | 1.656134 | [1.613617,1.699772] | UNKNOWN |
| run3 | large | p615_b | 15906.691 | 0.997212 | [0.982157,1.012499] | UNKNOWN | 1.033829 | [1.008762,1.059519] | UNKNOWN |
| run3 | large | p615_ab | 24770.391 | 1.595951 | [1.541583,1.652236] | UNKNOWN | 1.654553 | [1.600970,1.709930] | UNKNOWN |
| run3 | large | mi | 14958.702 | 0.964581 | [0.939956,0.989852] | context | 1.000000 | [1.000000,1.000000] | UNKNOWN |
| run3 | wild | sefer | 16.146 | 0.581416 | [0.570058,0.593000] | context | 1.043132 | [1.022423,1.064261] | UNKNOWN |
| run3 | wild | sefer_control | 16.090 | 0.578388 | [0.569268,0.587654] | context | 1.037699 | [1.023827,1.051760] | UNKNOWN |
| run3 | wild | p606_u256k | 27.828 | 1.000000 | [1.000000,1.000000] | base | 1.794124 | [1.769699,1.818886] | UNKNOWN |
| run3 | wild | p615_a | 27.700 | 1.000265 | [0.992888,1.007696] | UNKNOWN | 1.794599 | [1.770561,1.818963] | UNKNOWN |
| run3 | wild | p615_b | 27.766 | 0.997612 | [0.990793,1.004479] | UNKNOWN | 1.789840 | [1.769056,1.810868] | UNKNOWN |
| run3 | wild | p615_ab | 27.936 | 1.002690 | [0.993997,1.011458] | UNKNOWN | 1.798949 | [1.773880,1.824374] | UNKNOWN |
| run3 | wild | mi | 15.541 | 0.557375 | [0.549787,0.565068] | context | 1.000000 | [1.000000,1.000000] | UNKNOWN |
| run3 | phase | sefer | 12.425 | 0.748448 | [0.743883,0.753041] | context | 1.035098 | [1.027531,1.042720] | PASS |
| run3 | phase | sefer_control | 12.400 | 0.752648 | [0.743729,0.761674] | context | 1.040906 | [1.027764,1.054216] | PASS |
| run3 | phase | p606_u256k | 16.612 | 1.000000 | [1.000000,1.000000] | base | 1.382992 | [1.374120,1.391922] | NO |
| run3 | phase | p615_a | 16.580 | 0.998148 | [0.993779,1.002537] | within guard | 1.380431 | [1.374504,1.386384] | NO |
| run3 | phase | p615_b | 16.603 | 1.000118 | [0.995020,1.005242] | within guard | 1.383156 | [1.376269,1.390077] | NO |
| run3 | phase | p615_ab | 16.630 | 1.001443 | [0.996457,1.006454] | within guard | 1.384988 | [1.377521,1.392496] | NO |
| run3 | phase | mi | 12.014 | 0.723070 | [0.718431,0.727739] | context | 1.000000 | [1.000000,1.000000] | PASS |
<!-- GENERATED:P615-RES:time END -->

<!-- GENERATED:P615-RES:memory BEGIN -->
### Clean median peak RSS and the SS3 memory rules (GENERATED; bytes exact, MiB display only; medians over the 20 clean reps; dual rule vs mi: BREACH iff ratio > 1.10 AND delta > 64 MiB; memory reverse rule vs p606_u256k for the three treatment arms: WIN iff ratio <= 0.90 AND delta <= -32 MiB)

| run | scenario | arm | median bytes | ratio vs mi | delta vs mi (bytes) | delta vs mi (MiB) | dual breach vs mi | reverse ratio vs p606_u256k | reverse delta vs p606_u256k (bytes) | reverse rule vs p606_u256k |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| run1 | large_dense | sefer | 2055933952 | 1.055105 | 107374592 | 102.400391 | False | n/a | n/a | n/a |
| run1 | large_dense | sefer_control | 2055911424 | 1.055093 | 107352064 | 102.378906 | False | n/a | n/a | n/a |
| run1 | large_dense | p606_u256k | 2175213568 | 1.116319 | 226654208 | 216.154297 | True | n/a | n/a | n/a |
| run1 | large_dense | p615_a | 2175229952 | 1.116327 | 226670592 | 216.169922 | True | 1.000008 | 16384 | NO |
| run1 | large_dense | p615_b | 2168344576 | 1.112794 | 219785216 | 209.603516 | True | 0.996842 | -6868992 | NO |
| run1 | large_dense | p615_ab | 2168305664 | 1.112774 | 219746304 | 209.566406 | True | 0.996824 | -6907904 | NO |
| run1 | large_dense | mi | 1948559360 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run1 | large | sefer | 547133440 | 0.408509 | -792207360 | -755.507812 | False | n/a | n/a | n/a |
| run1 | large | sefer_control | 547203072 | 0.408561 | -792137728 | -755.441406 | False | n/a | n/a | n/a |
| run1 | large | p606_u256k | 1359771648 | 1.015254 | 20430848 | 19.484375 | False | n/a | n/a | n/a |
| run1 | large | p615_a | 2171543552 | 1.621352 | 832202752 | 793.650391 | True | 1.596991 | 811771904 | NO |
| run1 | large | p615_b | 1367095296 | 1.020723 | 27754496 | 26.468750 | False | 1.005386 | 7323648 | NO |
| run1 | large | p615_ab | 2164230144 | 1.615892 | 824889344 | 786.675781 | True | 1.591613 | 804458496 | NO |
| run1 | large | mi | 1339340800 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run1 | wild | sefer | 119255040 | 0.268342 | -325158912 | -310.095703 | False | n/a | n/a | n/a |
| run1 | wild | sefer_control | 119306240 | 0.268457 | -325107712 | -310.046875 | False | n/a | n/a | n/a |
| run1 | wild | p606_u256k | 1165146112 | 2.621759 | 720732160 | 687.343750 | True | n/a | n/a | n/a |
| run1 | wild | p615_a | 1166268416 | 2.624284 | 721854464 | 688.414062 | True | 1.000963 | 1122304 | NO |
| run1 | wild | p615_b | 1169686528 | 2.631975 | 725272576 | 691.673828 | True | 1.003897 | 4540416 | NO |
| run1 | wild | p615_ab | 1171318784 | 2.635648 | 726904832 | 693.230469 | True | 1.005298 | 6172672 | NO |
| run1 | wild | mi | 444413952 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run1 | phase | sefer | 310636544 | 0.541804 | -262701056 | -250.531250 | False | n/a | n/a | n/a |
| run1 | phase | sefer_control | 310632448 | 0.541797 | -262705152 | -250.535156 | False | n/a | n/a | n/a |
| run1 | phase | p606_u256k | 1041414144 | 1.816407 | 468076544 | 446.392578 | True | n/a | n/a | n/a |
| run1 | phase | p615_a | 1042116608 | 1.817632 | 468779008 | 447.062500 | True | 1.000675 | 702464 | NO |
| run1 | phase | p615_b | 1041231872 | 1.816089 | 467894272 | 446.218750 | True | 0.999825 | -182272 | NO |
| run1 | phase | p615_ab | 1041688576 | 1.816885 | 468350976 | 446.654297 | True | 1.000264 | 274432 | NO |
| run1 | phase | mi | 573337600 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run2 | large_dense | sefer | 2055823360 | 1.055057 | 107280384 | 102.310547 | False | n/a | n/a | n/a |
| run2 | large_dense | sefer_control | 2055870464 | 1.055081 | 107327488 | 102.355469 | False | n/a | n/a | n/a |
| run2 | large_dense | p606_u256k | 2175211520 | 1.116327 | 226668544 | 216.167969 | True | n/a | n/a | n/a |
| run2 | large_dense | p615_a | 2175215616 | 1.116329 | 226672640 | 216.171875 | True | 1.000002 | 4096 | NO |
| run2 | large_dense | p615_b | 2168330240 | 1.112796 | 219787264 | 209.605469 | True | 0.996837 | -6881280 | NO |
| run2 | large_dense | p615_ab | 2168279040 | 1.112769 | 219736064 | 209.556641 | True | 0.996813 | -6932480 | NO |
| run2 | large_dense | mi | 1948542976 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run2 | large | sefer | 547192832 | 0.408553 | -792152064 | -755.455078 | False | n/a | n/a | n/a |
| run2 | large | sefer_control | 547198976 | 0.408557 | -792145920 | -755.449219 | False | n/a | n/a | n/a |
| run2 | large | p606_u256k | 1359808512 | 1.015279 | 20463616 | 19.515625 | False | n/a | n/a | n/a |
| run2 | large | p615_a | 2171592704 | 1.621384 | 832247808 | 793.693359 | True | 1.596984 | 811784192 | NO |
| run2 | large | p615_b | 1367152640 | 1.020762 | 27807744 | 26.519531 | False | 1.005401 | 7344128 | NO |
| run2 | large | p615_ab | 2164193280 | 1.615860 | 824848384 | 786.636719 | True | 1.591543 | 804384768 | NO |
| run2 | large | mi | 1339344896 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run2 | wild | sefer | 119252992 | 0.268330 | -325173248 | -310.109375 | False | n/a | n/a | n/a |
| run2 | wild | sefer_control | 119318528 | 0.268478 | -325107712 | -310.046875 | False | n/a | n/a | n/a |
| run2 | wild | p606_u256k | 1165187072 | 2.621778 | 720760832 | 687.371094 | True | n/a | n/a | n/a |
| run2 | wild | p615_a | 1166397440 | 2.624502 | 721971200 | 688.525391 | True | 1.001039 | 1210368 | NO |
| run2 | wild | p615_b | 1169719296 | 2.631976 | 725293056 | 691.693359 | True | 1.003890 | 4532224 | NO |
| run2 | wild | p615_ab | 1171361792 | 2.635672 | 726935552 | 693.259766 | True | 1.005299 | 6174720 | NO |
| run2 | wild | mi | 444426240 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run2 | phase | sefer | 310609920 | 0.541736 | -262750208 | -250.578125 | False | n/a | n/a | n/a |
| run2 | phase | sefer_control | 310673408 | 0.541847 | -262686720 | -250.517578 | False | n/a | n/a | n/a |
| run2 | phase | p606_u256k | 1041504256 | 1.816492 | 468144128 | 446.457031 | True | n/a | n/a | n/a |
| run2 | phase | p615_a | 1042079744 | 1.817496 | 468719616 | 447.005859 | True | 1.000553 | 575488 | NO |
| run2 | phase | p615_b | 1041313792 | 1.816160 | 467953664 | 446.275391 | True | 0.999817 | -190464 | NO |
| run2 | phase | p615_ab | 1041696768 | 1.816828 | 468336640 | 446.640625 | True | 1.000185 | 192512 | NO |
| run2 | phase | mi | 573360128 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run3 | large_dense | sefer | 2055852032 | 1.055061 | 107290624 | 102.320312 | False | n/a | n/a | n/a |
| run3 | large_dense | sefer_control | 2055856128 | 1.055064 | 107294720 | 102.324219 | False | n/a | n/a | n/a |
| run3 | large_dense | p606_u256k | 2175266816 | 1.116345 | 226705408 | 216.203125 | True | n/a | n/a | n/a |
| run3 | large_dense | p615_a | 2175221760 | 1.116322 | 226660352 | 216.160156 | True | 0.999979 | -45056 | NO |
| run3 | large_dense | p615_b | 2168313856 | 1.112777 | 219752448 | 209.572266 | True | 0.996804 | -6952960 | NO |
| run3 | large_dense | p615_ab | 2168279040 | 1.112759 | 219717632 | 209.539062 | True | 0.996788 | -6987776 | NO |
| run3 | large_dense | mi | 1948561408 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run3 | large | sefer | 547172352 | 0.408545 | -792145920 | -755.449219 | False | n/a | n/a | n/a |
| run3 | large | sefer_control | 547190784 | 0.408559 | -792127488 | -755.431641 | False | n/a | n/a | n/a |
| run3 | large | p606_u256k | 1359775744 | 1.015275 | 20457472 | 19.509766 | False | n/a | n/a | n/a |
| run3 | large | p615_a | 2171545600 | 1.621381 | 832227328 | 793.673828 | True | 1.596988 | 811769856 | NO |
| run3 | large | p615_b | 1367144448 | 1.020776 | 27826176 | 26.537109 | False | 1.005419 | 7368704 | NO |
| run3 | large | p615_ab | 2164228096 | 1.615918 | 824909824 | 786.695312 | True | 1.591607 | 804452352 | NO |
| run3 | large | mi | 1339318272 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run3 | wild | sefer | 119468032 | 0.268758 | -325050368 | -309.992188 | False | n/a | n/a | n/a |
| run3 | wild | sefer_control | 119425024 | 0.268662 | -325093376 | -310.033203 | False | n/a | n/a | n/a |
| run3 | wild | p606_u256k | 1165322240 | 2.621539 | 720803840 | 687.412109 | True | n/a | n/a | n/a |
| run3 | wild | p615_a | 1166573568 | 2.624354 | 722055168 | 688.605469 | True | 1.001074 | 1251328 | NO |
| run3 | wild | p615_b | 1169840128 | 2.631702 | 725321728 | 691.720703 | True | 1.003877 | 4517888 | NO |
| run3 | wild | p615_ab | 1171537920 | 2.635522 | 727019520 | 693.339844 | True | 1.005334 | 6215680 | NO |
| run3 | wild | mi | 444518400 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
| run3 | phase | sefer | 310835200 | 0.542106 | -262549504 | -250.386719 | False | n/a | n/a | n/a |
| run3 | phase | sefer_control | 310808576 | 0.542059 | -262576128 | -250.412109 | False | n/a | n/a | n/a |
| run3 | phase | p606_u256k | 1041647616 | 1.816664 | 468262912 | 446.570312 | True | n/a | n/a | n/a |
| run3 | phase | p615_a | 1042188288 | 1.817607 | 468803584 | 447.085938 | True | 1.000519 | 540672 | NO |
| run3 | phase | p615_b | 1041498112 | 1.816404 | 468113408 | 446.427734 | True | 0.999856 | -149504 | NO |
| run3 | phase | p615_ab | 1041864704 | 1.817043 | 468480000 | 446.777344 | True | 1.000208 | 217088 | NO |
| run3 | phase | mi | 573384704 | 1.000000 | 0 | 0.000000 | False | n/a | n/a | n/a |
<!-- GENERATED:P615-RES:memory END -->

<!-- GENERATED:P615-RES:decision BEGIN -->
### Decisions (GENERATED; SS3 outcomes letter A/B/C/D for the three treatment arms on large_dense, guard flag status on large/wild/phase, and the scenario verdict under the adopted SS8(a) reading; the primary dispatch is run 1, runs 2-3 are descriptive repeats launched only because the run1 wild control anchor left [0.98, 1.02])

- run1 large_dense p615_a: decision C — no substantial effect by the SS3 time/memory rules
- run1 large_dense p615_b: decision C — no substantial effect by the SS3 time/memory rules
- run1 large_dense p615_ab: decision C — no substantial effect by the SS3 time/memory rules
- run1 large_dense letter D: FIRES (in-run p606_u256k/mi parity CI=[1.075490,1.102110] vs P607 upper 1.1209)
- run1 large_dense SCENARIO VERDICT (adopted rule): PRIMARY run 1 (decisive): control PASS; outcomes: p615_a C — no substantial effect by the SS3 time/memory rules; p615_b C — no substantial effect by the SS3 time/memory rules; p615_ab C — no substantial effect by the SS3 time/memory rules; letter D FIRES
- run1 large p615_a: time under a flag (guard time price) (upper CI=[1.572387,1.625496]); memory BREACH (ratio 1.621352, delta 832202752 bytes); combined: under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 large p615_b: time within guard (upper CI=[1.006317,1.013635]); memory no breach (ratio 1.020723, delta 27754496 bytes); combined: within guard
- run1 large p615_ab: time under a flag (guard time price) (upper CI=[1.575699,1.648669]); memory BREACH (ratio 1.615892, delta 824889344 bytes); combined: under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 large SCENARIO VERDICT (adopted rule): PRIMARY run 1 (decisive): control PASS; p615_a under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b within guard; p615_ab under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 wild p615_a: time UNKNOWN (upper CI=[0.995475,1.010227]); memory BREACH (ratio 2.624284, delta 721854464 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 wild p615_b: time UNKNOWN (upper CI=[0.996573,1.032051]); memory BREACH (ratio 2.631975, delta 725272576 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 wild p615_ab: time UNKNOWN (upper CI=[0.997127,1.019103]); memory BREACH (ratio 2.635648, delta 726904832 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 wild SCENARIO VERDICT (adopted rule): PRIMARY run 1: control UNKNOWN; repeat runs 2 and 3 control still UNKNOWN -> SS8(a) TIME UNKNOWN; the memory rule decides: p615_a guard memory breach vs mi; p615_b guard memory breach vs mi; p615_ab guard memory breach vs mi
- run1 phase p615_a: time within guard (upper CI=[0.991562,1.025636]); memory BREACH (ratio 1.817632, delta 468779008 bytes); combined: under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 phase p615_b: time within guard (upper CI=[0.991326,1.010566]); memory BREACH (ratio 1.816089, delta 467894272 bytes); combined: under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 phase p615_ab: time within guard (upper CI=[0.994654,1.014137]); memory BREACH (ratio 1.816885, delta 468350976 bytes); combined: under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run1 phase SCENARIO VERDICT (adopted rule): PRIMARY run 1 (decisive): control PASS; p615_a under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 large_dense p615_a: decision C — no substantial effect by the SS3 time/memory rules
- run2 large_dense p615_b: decision C — no substantial effect by the SS3 time/memory rules
- run2 large_dense p615_ab: decision C — no substantial effect by the SS3 time/memory rules
- run2 large_dense letter D: FIRES (in-run p606_u256k/mi parity CI=[1.073444,1.100306] vs P607 upper 1.1209)
- run2 large_dense SCENARIO VERDICT (adopted rule): REPEAT run2 (descriptive; not the primary dispatch): control PASS; outcomes: p615_a C — no substantial effect by the SS3 time/memory rules; p615_b C — no substantial effect by the SS3 time/memory rules; p615_ab C — no substantial effect by the SS3 time/memory rules; letter D FIRES
- run2 large p615_a: time under a flag (guard time price) (upper CI=[1.566208,1.626188]); memory BREACH (ratio 1.621384, delta 832247808 bytes); combined: under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 large p615_b: time within guard (upper CI=[0.997174,1.009055]); memory no breach (ratio 1.020762, delta 27807744 bytes); combined: within guard
- run2 large p615_ab: time under a flag (guard time price) (upper CI=[1.565699,1.626742]); memory BREACH (ratio 1.615860, delta 824848384 bytes); combined: under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 large SCENARIO VERDICT (adopted rule): REPEAT run2 (descriptive; not the primary dispatch): control PASS; p615_a under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b within guard; p615_ab under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 wild p615_a: time UNKNOWN (upper CI=[0.958037,1.019376]); memory BREACH (ratio 2.624502, delta 721971200 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 wild p615_b: time UNKNOWN (upper CI=[0.960426,0.998388]); memory BREACH (ratio 2.631976, delta 725293056 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 wild p615_ab: time UNKNOWN (upper CI=[0.960727,1.002880]); memory BREACH (ratio 2.635672, delta 726935552 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 wild SCENARIO VERDICT (adopted rule): REPEAT run2 (descriptive; not the primary dispatch): control UNKNOWN; p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 phase p615_a: time UNKNOWN (upper CI=[0.989642,1.007346]); memory BREACH (ratio 1.817496, delta 468719616 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 phase p615_b: time UNKNOWN (upper CI=[1.000105,1.018053]); memory BREACH (ratio 1.816160, delta 467953664 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 phase p615_ab: time UNKNOWN (upper CI=[0.996791,1.012468]); memory BREACH (ratio 1.816828, delta 468336640 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run2 phase SCENARIO VERDICT (adopted rule): REPEAT run2 (descriptive; not the primary dispatch): control UNKNOWN; p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 large_dense p615_a: decision C — no substantial effect by the SS3 time/memory rules
- run3 large_dense p615_b: decision C — no substantial effect by the SS3 time/memory rules
- run3 large_dense p615_ab: decision C — no substantial effect by the SS3 time/memory rules
- run3 large_dense letter D: FIRES (in-run p606_u256k/mi parity CI=[1.075435,1.101944] vs P607 upper 1.1209)
- run3 large_dense SCENARIO VERDICT (adopted rule): REPEAT run3 (descriptive; not the primary dispatch): control PASS; outcomes: p615_a C — no substantial effect by the SS3 time/memory rules; p615_b C — no substantial effect by the SS3 time/memory rules; p615_ab C — no substantial effect by the SS3 time/memory rules; letter D FIRES
- run3 large p615_a: time UNKNOWN (upper CI=[1.567438,1.628090]); memory BREACH (ratio 1.621381, delta 832227328 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 large p615_b: time UNKNOWN (upper CI=[0.982157,1.012499]); memory no breach (ratio 1.020776, delta 27826176 bytes); combined: time UNKNOWN; no memory breach
- run3 large p615_ab: time UNKNOWN (upper CI=[1.541583,1.652236]); memory BREACH (ratio 1.615918, delta 824909824 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 large SCENARIO VERDICT (adopted rule): REPEAT run3 (descriptive; not the primary dispatch): control UNKNOWN; p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b time UNKNOWN; no memory breach; p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 wild p615_a: time UNKNOWN (upper CI=[0.992888,1.007696]); memory BREACH (ratio 2.624354, delta 722055168 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 wild p615_b: time UNKNOWN (upper CI=[0.990793,1.004479]); memory BREACH (ratio 2.631702, delta 725321728 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 wild p615_ab: time UNKNOWN (upper CI=[0.993997,1.011458]); memory BREACH (ratio 2.635522, delta 727019520 bytes); combined: under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 wild SCENARIO VERDICT (adopted rule): REPEAT run3 (descriptive; not the primary dispatch): control UNKNOWN; p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 phase p615_a: time within guard (upper CI=[0.993779,1.002537]); memory BREACH (ratio 1.817607, delta 468803584 bytes); combined: under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 phase p615_b: time within guard (upper CI=[0.995020,1.005242]); memory BREACH (ratio 1.816404, delta 468113408 bytes); combined: under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 phase p615_ab: time within guard (upper CI=[0.996457,1.006454]); memory BREACH (ratio 1.817043, delta 468480000 bytes); combined: under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
- run3 phase SCENARIO VERDICT (adopted rule): REPEAT run3 (descriptive; not the primary dispatch): control PASS; p615_a under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB))
<!-- GENERATED:P615-RES:decision END -->

From the GENERATED `decision` block, quoted without extension: on `large_dense` all three treatment arms print the frozen outcome C in all three runs ("no substantial effect by the SS3 time/memory rules"), and letter D FIRES in all three runs (see Letter D). No arm is substantial by the upper-bound time rule, the memory reverse rule is NO for all three, and no arm printed the INDICATIVE note (the `read` block states the upper-bound and reverse-rule cells per arm). Parity vs `mi` is reported as its own column and is not the outcome rule here: per the GENERATED `decision` block, `p615_a` is NO in run 1 and PASS in runs 2–3, `p615_b` is PASS in runs 1–2 and NO in run 3, and `p615_ab` is PASS in all three runs; the outcome letter is C for every arm in every run regardless. All three treatment arms and the in-slot base `p606_u256k` breach the dual memory rule vs `mi` on `large_dense` in every run.

Guards (GENERATED `decision`/`time`/`memory` blocks): on `large` the primary run puts `p615_a` and `p615_ab` under a flag (guard time price and guard memory breach vs `mi`) and `p615_b` within guard (no guard time price, no memory breach); the passing repeat (run 2, different host class) repeats the same outcome, while run 3's own control is UNKNOWN. On `wild` the control anchor is outside the window in all three runs -> per SS8(a) the time verdict is UNKNOWN and the memory rule decides: all three arms are under a flag on guard memory breach vs `mi`. On `phase` the primary run puts all three arms within guard on time and under a flag on guard memory breach vs `mi`; the passing repeat (run 3, different host class) repeats the same outcome, while run 2's own control is UNKNOWN. No lever wins substantially on `large_dense`, so no guard price blocks any winning candidate; the guard prices are recorded per §3 and defaults never change.

<!-- GENERATED:P615-RES:reducer BEGIN -->
### Frozen-reducer reproduction and line-by-line reconciliation (GENERATED; the archived reducer.txt of each job vs a fresh run of the SAME frozen p615_slot_tools.reduce on the archived clean/diag/host members, and every reducer line vs independently recomputed frozen values)

- run1 large_dense: archived reducer.txt 5687 bytes / 35 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 35/35 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run1 large: archived reducer.txt 4565 bytes / 24 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 24/24 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run1 wild: archived reducer.txt 4750 bytes / 25 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 25/25 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run1 phase: archived reducer.txt 4523 bytes / 24 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 24/24 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run2 large_dense: archived reducer.txt 5688 bytes / 35 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 35/35 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run2 large: archived reducer.txt 4558 bytes / 24 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 24/24 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run2 wild: archived reducer.txt 4750 bytes / 25 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 25/25 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run2 phase: archived reducer.txt 4727 bytes / 25 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 25/25 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run3 large_dense: archived reducer.txt 5688 bytes / 35 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 35/35 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run3 large: archived reducer.txt 4724 bytes / 25 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 25/25 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run3 wild: archived reducer.txt 4743 bytes / 25 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 25/25 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
- run3 phase: archived reducer.txt 4516 bytes / 24 lines: fresh frozen reduce byte-match MATCH; line-by-line reconciliation 24/24 lines match recomputed frozen values; mechanism[arm] faults/P481 counters equal diag.jsonl records 7/7 arms; memory lines 7/7
<!-- GENERATED:P615-RES:reducer END -->

## Mechanism

<!-- GENERATED:P615-RES:mechanism BEGIN -->
### Mechanism table (GENERATED; exact diagnostics faults counter, medians [min..max] over the 15 diagnostic repeats; DESCRIPTIVE MECHANISM ONLY — never time evidence; delta = arm median minus reference median, ratio numerator = arm median faults, denominator = reference median faults)

| run | scenario | arm | n | faults median [min..max] | delta vs p606_u256k (median diff) | faults ratio arm/p606_u256k | delta vs mi (median diff) | faults ratio arm/mi |
|---|---|---|---:|---:|---:|---:|---:|---:|
| run1 | large_dense | sefer | 15 | 214464.0 [170394..238177] | +211833.0 | 81.514253 | +212824.0 | 130.770732 |
| run1 | large_dense | sefer_control | 15 | 214464.0 [170392..238174] | +211833.0 | 81.514253 | +212824.0 | 130.770732 |
| run1 | large_dense | p606_u256k | 15 | 2631.0 [2240..3333] | +0.0 | 1.000000 | +991.0 | 1.604268 |
| run1 | large_dense | p615_a | 15 | 2631.0 [2238..3331] | +0.0 | 1.000000 | +991.0 | 1.604268 |
| run1 | large_dense | p615_b | 15 | 2629.0 [2238..3435] | -2.0 | 0.999240 | +989.0 | 1.603049 |
| run1 | large_dense | p615_ab | 15 | 2627.0 [2238..3435] | -4.0 | 0.998480 | +987.0 | 1.601829 |
| run1 | large_dense | mi | 15 | 1640.0 [1421..1764] | -991.0 | 0.623337 | +0.0 | 1.000000 |
| run1 | large | sefer | 15 | 4908.0 [4719..4979] | +3353.0 | 3.156270 | +3556.0 | 3.630178 |
| run1 | large | sefer_control | 15 | 4908.0 [4718..4975] | +3353.0 | 3.156270 | +3556.0 | 3.630178 |
| run1 | large | p606_u256k | 15 | 1555.0 [1416..1574] | +0.0 | 1.000000 | +203.0 | 1.150148 |
| run1 | large | p615_a | 15 | 1995.0 [1744..2084] | +440.0 | 1.282958 | +643.0 | 1.475592 |
| run1 | large | p615_b | 15 | 1562.0 [1414..1586] | +7.0 | 1.004502 | +210.0 | 1.155325 |
| run1 | large | p615_ab | 15 | 1989.0 [1742..2084] | +434.0 | 1.279100 | +637.0 | 1.471154 |
| run1 | large | mi | 15 | 1352.0 [1224..1426] | -203.0 | 0.869453 | +0.0 | 1.000000 |
| run1 | wild | sefer | 15 | 7776.0 [7481..9416] | +5473.0 | 3.376465 | +6522.0 | 6.200957 |
| run1 | wild | sefer_control | 15 | 7773.0 [7482..9419] | +5470.0 | 3.375163 | +6519.0 | 6.198565 |
| run1 | wild | p606_u256k | 15 | 2303.0 [2245..2349] | +0.0 | 1.000000 | +1049.0 | 1.836523 |
| run1 | wild | p615_a | 15 | 2379.0 [2304..2565] | +76.0 | 1.033000 | +1125.0 | 1.897129 |
| run1 | wild | p615_b | 15 | 2312.0 [2224..2630] | +9.0 | 1.003908 | +1058.0 | 1.843700 |
| run1 | wild | p615_ab | 15 | 2411.0 [2289..2758] | +108.0 | 1.046895 | +1157.0 | 1.922648 |
| run1 | wild | mi | 15 | 1254.0 [1249..1267] | -1049.0 | 0.544507 | +0.0 | 1.000000 |
| run1 | phase | sefer | 15 | 7023.0 [6699..7173] | +3881.0 | 2.235201 | +5707.0 | 5.336626 |
| run1 | phase | sefer_control | 15 | 7020.0 [6695..7174] | +3878.0 | 2.234246 | +5704.0 | 5.334347 |
| run1 | phase | p606_u256k | 15 | 3142.0 [3110..3254] | +0.0 | 1.000000 | +1826.0 | 2.387538 |
| run1 | phase | p615_a | 15 | 3516.0 [3295..3746] | +374.0 | 1.119032 | +2200.0 | 2.671733 |
| run1 | phase | p615_b | 15 | 3146.0 [3105..3209] | +4.0 | 1.001273 | +1830.0 | 2.390578 |
| run1 | phase | p615_ab | 15 | 3516.0 [3294..3766] | +374.0 | 1.119032 | +2200.0 | 2.671733 |
| run1 | phase | mi | 15 | 1316.0 [1305..1328] | -1826.0 | 0.418842 | +0.0 | 1.000000 |
| run2 | large_dense | sefer | 15 | 214461.0 [170387..238171] | +211828.0 | 81.451196 | +212823.0 | 130.928571 |
| run2 | large_dense | sefer_control | 15 | 214462.0 [170388..238175] | +211829.0 | 81.451576 | +212824.0 | 130.929182 |
| run2 | large_dense | p606_u256k | 15 | 2633.0 [2236..3333] | +0.0 | 1.000000 | +995.0 | 1.607448 |
| run2 | large_dense | p615_a | 15 | 2628.0 [2234..3324] | -5.0 | 0.998101 | +990.0 | 1.604396 |
| run2 | large_dense | p615_b | 15 | 2624.0 [2232..3432] | -9.0 | 0.996582 | +986.0 | 1.601954 |
| run2 | large_dense | p615_ab | 15 | 2623.0 [2234..3432] | -10.0 | 0.996202 | +985.0 | 1.601343 |
| run2 | large_dense | mi | 15 | 1638.0 [1414..1761] | -995.0 | 0.622104 | +0.0 | 1.000000 |
| run2 | large | sefer | 15 | 4908.0 [4717..4976] | +3353.0 | 3.156270 | +3556.0 | 3.630178 |
| run2 | large | sefer_control | 15 | 4904.0 [4717..4980] | +3349.0 | 3.153698 | +3552.0 | 3.627219 |
| run2 | large | p606_u256k | 15 | 1555.0 [1416..1580] | +0.0 | 1.000000 | +203.0 | 1.150148 |
| run2 | large | p615_a | 15 | 1994.0 [1742..2082] | +439.0 | 1.282315 | +642.0 | 1.474852 |
| run2 | large | p615_b | 15 | 1562.0 [1412..1584] | +7.0 | 1.004502 | +210.0 | 1.155325 |
| run2 | large | p615_ab | 15 | 1991.0 [1738..2081] | +436.0 | 1.280386 | +639.0 | 1.472633 |
| run2 | large | mi | 15 | 1352.0 [1224..1428] | -203.0 | 0.869453 | +0.0 | 1.000000 |
| run2 | wild | sefer | 15 | 7777.0 [7483..9420] | +5473.0 | 3.375434 | +6525.0 | 6.211661 |
| run2 | wild | sefer_control | 15 | 7772.0 [7479..9418] | +5468.0 | 3.373264 | +6520.0 | 6.207668 |
| run2 | wild | p606_u256k | 15 | 2304.0 [2242..2347] | +0.0 | 1.000000 | +1052.0 | 1.840256 |
| run2 | wild | p615_a | 15 | 2388.0 [2304..2558] | +84.0 | 1.036458 | +1136.0 | 1.907348 |
| run2 | wild | p615_b | 15 | 2310.0 [2228..2636] | +6.0 | 1.002604 | +1058.0 | 1.845048 |
| run2 | wild | p615_ab | 15 | 2412.0 [2289..2757] | +108.0 | 1.046875 | +1160.0 | 1.926518 |
| run2 | wild | mi | 15 | 1252.0 [1248..1267] | -1052.0 | 0.543403 | +0.0 | 1.000000 |
| run2 | phase | sefer | 15 | 7021.0 [6695..7171] | +3881.0 | 2.235987 | +5703.0 | 5.327011 |
| run2 | phase | sefer_control | 15 | 7020.0 [6694..7177] | +3880.0 | 2.235669 | +5702.0 | 5.326252 |
| run2 | phase | p606_u256k | 15 | 3140.0 [3108..3252] | +0.0 | 1.000000 | +1822.0 | 2.382398 |
| run2 | phase | p615_a | 15 | 3515.0 [3295..3742] | +375.0 | 1.119427 | +2197.0 | 2.666920 |
| run2 | phase | p615_b | 15 | 3145.0 [3107..3209] | +5.0 | 1.001592 | +1827.0 | 2.386191 |
| run2 | phase | p615_ab | 15 | 3520.0 [3297..3763] | +380.0 | 1.121019 | +2202.0 | 2.670713 |
| run2 | phase | mi | 15 | 1318.0 [1305..1330] | -1822.0 | 0.419745 | +0.0 | 1.000000 |
| run3 | large_dense | sefer | 15 | 214457.0 [170391..238169] | +211828.0 | 81.573602 | +212821.0 | 131.086186 |
| run3 | large_dense | sefer_control | 15 | 214461.0 [170387..238169] | +211832.0 | 81.575124 | +212825.0 | 131.088631 |
| run3 | large_dense | p606_u256k | 15 | 2629.0 [2239..3328] | +0.0 | 1.000000 | +993.0 | 1.606968 |
| run3 | large_dense | p615_a | 15 | 2626.0 [2238..3334] | -3.0 | 0.998859 | +990.0 | 1.605134 |
| run3 | large_dense | p615_b | 15 | 2623.0 [2233..3429] | -6.0 | 0.997718 | +987.0 | 1.603301 |
| run3 | large_dense | p615_ab | 15 | 2628.0 [2235..3434] | -1.0 | 0.999620 | +992.0 | 1.606357 |
| run3 | large_dense | mi | 15 | 1636.0 [1413..1759] | -993.0 | 0.622290 | +0.0 | 1.000000 |
| run3 | large | sefer | 15 | 4903.0 [4708..4973] | +3353.0 | 3.163226 | +3561.0 | 3.653502 |
| run3 | large | sefer_control | 15 | 4897.0 [4709..4972] | +3347.0 | 3.159355 | +3555.0 | 3.649031 |
| run3 | large | p606_u256k | 15 | 1550.0 [1410..1573] | +0.0 | 1.000000 | +208.0 | 1.154993 |
| run3 | large | p615_a | 15 | 1980.0 [1737..2074] | +430.0 | 1.277419 | +638.0 | 1.475410 |
| run3 | large | p615_b | 15 | 1555.0 [1406..1577] | +5.0 | 1.003226 | +213.0 | 1.158718 |
| run3 | large | p615_ab | 15 | 1987.0 [1732..2068] | +437.0 | 1.281935 | +645.0 | 1.480626 |
| run3 | large | mi | 15 | 1342.0 [1215..1416] | -208.0 | 0.865806 | +0.0 | 1.000000 |
| run3 | wild | sefer | 15 | 7769.0 [7483..9417] | +5467.0 | 3.374891 | +6514.0 | 6.190438 |
| run3 | wild | sefer_control | 15 | 7775.0 [7480..9419] | +5473.0 | 3.377498 | +6520.0 | 6.195219 |
| run3 | wild | p606_u256k | 15 | 2302.0 [2243..2351] | +0.0 | 1.000000 | +1047.0 | 1.834263 |
| run3 | wild | p615_a | 15 | 2384.0 [2302..2563] | +82.0 | 1.035621 | +1129.0 | 1.899602 |
| run3 | wild | p615_b | 15 | 2307.0 [2224..2631] | +5.0 | 1.002172 | +1052.0 | 1.838247 |
| run3 | wild | p615_ab | 15 | 2410.0 [2282..2757] | +108.0 | 1.046916 | +1155.0 | 1.920319 |
| run3 | wild | mi | 15 | 1255.0 [1250..1267] | -1047.0 | 0.545178 | +0.0 | 1.000000 |
| run3 | phase | sefer | 15 | 7023.0 [6692..7170] | +3881.0 | 2.235201 | +5709.0 | 5.344749 |
| run3 | phase | sefer_control | 15 | 7018.0 [6694..7171] | +3876.0 | 2.233609 | +5704.0 | 5.340944 |
| run3 | phase | p606_u256k | 15 | 3142.0 [3110..3250] | +0.0 | 1.000000 | +1828.0 | 2.391172 |
| run3 | phase | p615_a | 15 | 3512.0 [3295..3741] | +370.0 | 1.117759 | +2198.0 | 2.672755 |
| run3 | phase | p615_b | 15 | 3142.0 [3107..3209] | +0.0 | 1.000000 | +1828.0 | 2.391172 |
| run3 | phase | p615_ab | 15 | 3514.0 [3294..3761] | +372.0 | 1.118396 | +2200.0 | 2.674277 |
| run3 | phase | mi | 15 | 1314.0 [1306..1329] | -1828.0 | 0.418205 | +0.0 | 1.000000 |
<!-- GENERATED:P615-RES:mechanism END -->

Observation separated from conclusion (all numbers are in the GENERATED `mechanism` and `oracles` blocks above; the clean paired series is the only time source):
- **Observation**: in `large_dense`, Handle A activated — on `p615_a` and `p615_ab` the `prefault_attempts` and `prefault_activations` medians are equal with `prefault_refusals` zero, and both the R26-4 readback (`requested == publication == resolved` with `config_conflicts_delta == 0`) and the R30-8 activation gate (`prefault_attempts > 0` on every diagnostic repeat) passed — yet the exact `faults` median for `p615_a` equals the `p606_u256k` median in run 1 (delta +0.0 in the `mechanism` table) and stays within a few faults of it in runs 2–3. So: Handle A activated, but the count of faults did not change. This is an OBSERVATION; the cause is not established here.
- **Observation**: Handle B activated — on `p615_b` and `p615_ab` `prefix_cache_hits` and `prefix_tie_deviations` are recorded non-zero on every diagnostic repeat (the R30-8 gate `prefix_cache_hits > 0` passed on every repeat in `large_dense`), with `config_conflicts_delta == 0` — while the exact faults median moves only slightly versus `p606_u256k`, and the clean timing series shows no substantial effect (outcome C). This is an OBSERVATION, not a cause.
- The `faults` counter and the P481 deltas are exact per diagnostic repeat; diagnostic records are never timing evidence and no verdict in this report rests on them.
- HYPOTHESIS (not measured, marked as such): `MADV_POPULATE_WRITE` may relocate the same page faults into the allocation call rather than remove them, and/or the remaining faults may come from paths the two handles do not touch; neither is tested by this slot.

## Letter D

From the GENERATED `decision` and `runs` blocks: letter D FIRES in all three `large_dense` jobs. In each run the in-slot `p606_u256k`/`mi` parity 95% interval sits entirely below the P607 published upper 1.1209 (the exact intervals are printed in the `read` and `decision` blocks; run 1 is the primary). Per design §3 outcome D, the P615 arm verdicts are still computed in-run (all comparisons are within-job), the contradiction is recorded, and the owner re-scopes before any flag decision. Host comparison, DESCRIPTIVE ONLY: the P607 `large_dense` job ran on an AMD EPYC class (P607 report), while all three P615 `large_dense` runs ran on the same Intel Xeon Platinum 8573C class (per `host.txt`, in the `identity` block); host-class change is the design's prime suspect, but this report does NOT establish the cause — only that the in-slot base parity differs from the P607 anchor beyond the in-run interval. No P607 number is pooled with any P615 number.

<!-- GENERATED:P615-RES:runs BEGIN -->
### Cross-run descriptive comparison (GENERATED; runs and hosts are NEVER pooled or averaged — one row per (run, job), descriptive only; hosts differ across runs for large/wild/phase and are recorded per job; large_dense ran on the same CPU class in all three runs)

| run | scenario | host_cpu | host_kernel | control CI | control | p606_u256k/mi parity CI | letter D | p615_a vs p606_u256k | p615_b | p615_ab | memory p615_a/b/ab ratio vs mi | scenario verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| run1 | large_dense | INTEL(R) XEON(R) PLATINUM 8573C | Linux 7.0.0-1024-azure | [0.994909,1.009983] | PASS | [1.075490,1.102110] | FIRES | 1.009905 [0.993826,1.026243] | 0.996930 [0.991867,1.002019] | 0.998819 [0.993538,1.004127] | 1.1163 / 1.1128 / 1.1128 | PRIMARY run 1 (decisive): control PASS; outcomes: p615_a C — no substantial effect by the SS3 time/memory rules; p615_b C — no substantial effect by the SS3 time/memory rules; p615_ab C — no substantial effect by the SS3 time/memory rules; letter D FIRES |
| run1 | large | INTEL(R) XEON(R) PLATINUM 8573C | Linux 7.0.0-1024-azure | [0.984457,1.005741] | PASS | [0.962895,1.029734] | n/a (large_dense only) | 1.598721 [1.572387,1.625496] | 1.009970 [1.006317,1.013635] | 1.611771 [1.575699,1.648669] | 1.6214 / 1.0207 / 1.6159 | PRIMARY run 1 (decisive): control PASS; p615_a under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b within guard; p615_ab under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) |
| run1 | wild | INTEL(R) XEON(R) PLATINUM 8573C | Linux 7.0.0-1024-azure | [0.974700,1.012154] | UNKNOWN | [1.650701,1.723703] | n/a (large_dense only) | 1.002824 [0.995475,1.010227] | 1.014157 [0.996573,1.032051] | 1.008055 [0.997127,1.019103] | 2.6243 / 2.6320 / 2.6356 | PRIMARY run 1: control UNKNOWN; repeat runs 2 and 3 control still UNKNOWN -> SS8(a) TIME UNKNOWN; the memory rule decides: p615_a guard memory breach vs mi; p615_b guard memory breach vs mi; p615_ab guard memory breach vs mi |
| run1 | phase | AMD EPYC 9V74 80-Core Processor | Linux 7.0.0-1024-azure | [0.993507,1.007744] | PASS | [1.204228,1.239795] | n/a (large_dense only) | 1.008455 [0.991562,1.025636] | 1.000900 [0.991326,1.010566] | 1.004348 [0.994654,1.014137] | 1.8176 / 1.8161 / 1.8169 | PRIMARY run 1 (decisive): control PASS; p615_a under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) |
| run2 | large_dense | INTEL(R) XEON(R) PLATINUM 8573C | Linux 7.0.0-1024-azure | [0.998377,1.002284] | PASS | [1.073444,1.100306] | FIRES | 0.999063 [0.993254,1.004905] | 0.996157 [0.987566,1.004822] | 0.995424 [0.988178,1.002724] | 1.1163 / 1.1128 / 1.1128 | REPEAT run2 (descriptive; not the primary dispatch): control PASS; outcomes: p615_a C — no substantial effect by the SS3 time/memory rules; p615_b C — no substantial effect by the SS3 time/memory rules; p615_ab C — no substantial effect by the SS3 time/memory rules; letter D FIRES |
| run2 | large | Intel(R) Xeon(R) 6973P-C | Linux 7.0.0-1024-azure | [0.991376,1.005858] | PASS | [1.013304,1.056059] | n/a (large_dense only) | 1.595916 [1.566208,1.626188] | 1.003097 [0.997174,1.009055] | 1.595929 [1.565699,1.626742] | 1.6214 / 1.0208 / 1.6159 | REPEAT run2 (descriptive; not the primary dispatch): control PASS; p615_a under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b within guard; p615_ab under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) |
| run2 | wild | AMD EPYC 7763 64-Core Processor | Linux 7.0.0-1024-azure | [0.936058,1.029279] | UNKNOWN | [1.480843,1.544083] | n/a (large_dense only) | 0.988231 [0.958037,1.019376] | 0.979223 [0.960426,0.998388] | 0.981577 [0.960727,1.002880] | 2.6245 / 2.6320 / 2.6357 | REPEAT run2 (descriptive; not the primary dispatch): control UNKNOWN; p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) |
| run2 | phase | AMD EPYC 9V74 80-Core Processor | Linux 7.0.0-1024-azure | [0.987061,1.041105] | UNKNOWN | [1.149063,1.262920] | n/a (large_dense only) | 0.998455 [0.989642,1.007346] | 1.009039 [1.000105,1.018053] | 1.004599 [0.996791,1.012468] | 1.8175 / 1.8162 / 1.8168 | REPEAT run2 (descriptive; not the primary dispatch): control UNKNOWN; p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) |
| run3 | large_dense | INTEL(R) XEON(R) PLATINUM 8573C | Linux 7.0.0-1024-azure | [0.987633,1.003173] | PASS | [1.075435,1.101944] | FIRES | 0.996692 [0.993118,1.000279] | 1.002622 [0.994830,1.010476] | 0.997241 [0.993889,1.000604] | 1.1163 / 1.1128 / 1.1128 | REPEAT run3 (descriptive; not the primary dispatch): control PASS; outcomes: p615_a C — no substantial effect by the SS3 time/memory rules; p615_b C — no substantial effect by the SS3 time/memory rules; p615_ab C — no substantial effect by the SS3 time/memory rules; letter D FIRES |
| run3 | large | Intel(R) Xeon(R) 6973P-C | Linux 7.0.0-1024-azure | [0.978279,0.999181] | UNKNOWN | [1.010252,1.063880] | n/a (large_dense only) | 1.597476 [1.567438,1.628090] | 0.997212 [0.982157,1.012499] | 1.595951 [1.541583,1.652236] | 1.6214 / 1.0208 / 1.6159 | REPEAT run3 (descriptive; not the primary dispatch): control UNKNOWN; p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b time UNKNOWN; no memory breach; p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) |
| run3 | wild | Intel(R) Xeon(R) 6975P-C | Linux 7.0.0-1021-aws | [0.975428,1.014540] | UNKNOWN | [1.769699,1.818886] | n/a (large_dense only) | 1.000265 [0.992888,1.007696] | 0.997612 [0.990793,1.004479] | 1.002690 [0.993997,1.011458] | 2.6244 / 2.6317 / 2.6355 | REPEAT run3 (descriptive; not the primary dispatch): control UNKNOWN; p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) |
| run3 | phase | Intel(R) Xeon(R) 6975P-C | Linux 7.0.0-1021-aws | [0.995767,1.015553] | PASS | [1.374120,1.391922] | n/a (large_dense only) | 0.998148 [0.993779,1.002537] | 1.000118 [0.995020,1.005242] | 1.001443 [0.996457,1.006454] | 1.8176 / 1.8164 / 1.8170 | REPEAT run3 (descriptive; not the primary dispatch): control PASS; p615_a under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_b under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)); p615_ab under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) |
<!-- GENERATED:P615-RES:runs END -->

## Read of the table

<!-- GENERATED:P615-RES:read BEGIN -->
### Read of the table (GENERATED; computed from the SAME verified analysis the other blocks print; the prose report, card 162 and the CHANGELOG entry may quote headline numbers ONLY from this block; runs and hosts are never pooled)

- large_dense: control anchor PASS in 3/3 runs (numerator = runs whose sefer_control/sefer CI sits inside [0.98, 1.02], denominator = all 3 runs); letter D FIRES in 3/3 runs — the in-run p606_u256k/mi parity CI is [1.075490,1.102110] (run1), [1.073444,1.100306] (run2), [1.075435,1.101944] (run3) against the P607 published upper 1.1209. Primary run 1 outcomes: p615_a C — no substantial effect by the SS3 time/memory rules; p615_b C — no substantial effect by the SS3 time/memory rules; p615_ab C — no substantial effect by the SS3 time/memory rules (runs 2 and 3 print the same C outcome for all three arms). Run 1 substantial upper<=0.90: p615_a NO CI=[0.993826,1.026243]; p615_b NO CI=[0.991867,1.002019]; p615_ab NO CI=[0.993538,1.004127]; memory reverse rule run 1: p615_a NO (ratio 1.000008); p615_b NO (ratio 0.996842); p615_ab NO (ratio 0.996824); parity vs mi upper<=1.10 run 1: p615_a NO CI=[1.078303,1.121119]; p615_b PASS CI=[1.073692,1.097188]; p615_ab PASS CI=[1.075701,1.099292]; memory dual rule vs mi run 1: p606_u256k BREACH (ratio 1.116319); p615_a BREACH (ratio 1.116327); p615_b BREACH (ratio 1.112794); p615_ab BREACH (ratio 1.112774) (breach in runs 2 and 3 as well). No cross-run pooling.
- large: primary run 1 (decisive dispatch; repeats 2-3 are descriptive and were dispatched only because the run1 wild control anchor failed). run1 control PASS CI=[0.984457,1.005741] [host_cpu INTEL(R) XEON(R) PLATINUM 8573C]: p615_a under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[1.572387,1.625496], memory ratio 1.621352 vs mi); p615_b within guard (time upper CI=[1.006317,1.013635], memory ratio 1.020723 vs mi); p615_ab under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[1.575699,1.648669], memory ratio 1.615892 vs mi); run2 control PASS CI=[0.991376,1.005858] [host_cpu Intel(R) Xeon(R) 6973P-C]: p615_a under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[1.566208,1.626188], memory ratio 1.621384 vs mi); p615_b within guard (time upper CI=[0.997174,1.009055], memory ratio 1.020762 vs mi); p615_ab under a flag (guard time price (upper > 1.10); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[1.565699,1.626742], memory ratio 1.615860 vs mi); run3 control UNKNOWN CI=[0.978279,0.999181] [host_cpu Intel(R) Xeon(R) 6973P-C]: p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 1.621381 vs mi); p615_b time UNKNOWN; no memory breach (memory ratio 1.020776 vs mi); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 1.615918 vs mi). Runs and hosts are never pooled.
- wild: per SS8(a), after two repeats the time verdict is UNKNOWN; the memory rule decides. run1 control UNKNOWN CI=[0.974700,1.012154] [host_cpu INTEL(R) XEON(R) PLATINUM 8573C]: p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.624284 vs mi); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.631975 vs mi); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.635648 vs mi); run2 control UNKNOWN CI=[0.936058,1.029279] [host_cpu AMD EPYC 7763 64-Core Processor]: p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.624502 vs mi); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.631976 vs mi); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.635672 vs mi); run3 control UNKNOWN CI=[0.975428,1.014540] [host_cpu Intel(R) Xeon(R) 6975P-C]: p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.624354 vs mi); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.631702 vs mi); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 2.635522 vs mi). Runs and hosts are never pooled.
- phase: primary run 1 (decisive dispatch; repeats 2-3 are descriptive and were dispatched only because the run1 wild control anchor failed). run1 control PASS CI=[0.993507,1.007744] [host_cpu AMD EPYC 9V74 80-Core Processor]: p615_a under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[0.991562,1.025636], memory ratio 1.817632 vs mi); p615_b under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[0.991326,1.010566], memory ratio 1.816089 vs mi); p615_ab under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[0.994654,1.014137], memory ratio 1.816885 vs mi); run2 control UNKNOWN CI=[0.987061,1.041105] [host_cpu AMD EPYC 9V74 80-Core Processor]: p615_a under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 1.817496 vs mi); p615_b under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 1.816160 vs mi); p615_ab under a flag (time UNKNOWN (control outside [0.98, 1.02]); guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (memory ratio 1.816828 vs mi); run3 control PASS CI=[0.995767,1.015553] [host_cpu Intel(R) Xeon(R) 6975P-C]: p615_a under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[0.993779,1.002537], memory ratio 1.817607 vs mi); p615_b under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[0.995020,1.005242], memory ratio 1.816404 vs mi); p615_ab under a flag (guard memory breach vs mi (ratio > 1.10 AND delta > 64 MiB)) (time upper CI=[0.996457,1.006454], memory ratio 1.817043 vs mi). Runs and hosts are never pooled.
- Mechanism (description, not a cause): see the `mechanism` block; the diagnostic faults and P481 counters are exact, recorded per diagnostic repeat, and are never time evidence.
<!-- GENERATED:P615-RES:read END -->

The GENERATED `read` block above is the ONLY source the card 162 Update line and the CHANGELOG entry quote for headline numbers; every number in it is computed from the same verified analysis the other blocks print.

## Confounds and limits

- ONE host per (run, job), one job per scenario; hosts are never pooled and no cross-host or cross-run average exists. Host class changes between runs on `large`, `wild` and `phase` (recorded per job in the `identity` block); `large_dense` recorded the same CPU class and the same runner hostname string in all three runs (the hostname string proves neither shared nor distinct physical machines; the CPU class per job is the recorded fact).
- `wild`: control anchor outside [0.98, 1.02] in all three runs -> time verdict UNKNOWN per SS8(a), the memory rule decides. Under the adopted reading (R-A), run 3 `large` and run 2 `phase` carry UNKNOWN time verdicts for their own jobs; under the alternative reading (R-B) described in Procedure, `large` and `phase` time verdicts would also be UNKNOWN — memory statuses and outcome letters are unchanged either way.
- Per-repeat workload identity: the archived records carry `seed` = repeat index (1..20 clean, 1..15 diag), consistent with the declared base seed 0 and the slot's `BASE_SEED + rep` rule, and `scale` 1; `ops`/`checksum` are verified equal across clean and diag for every repeat and arm by the frozen validator.
- n=20 clean pairs per arm (Student-t df=19) and n=15 diagnostic repeats; diagnostic records are never timing evidence; `kernel_ms` is 10 ms-quantized and was not used in any verdict; `faults` and P481 counters are exact.
- The judge binaries are not committed (sha256 in `vj-*.sha256` and the manifest); the archives carry only CI-runner paths (`/home/runner/...`) and host identities; no binary was ever executed from the archives.
- THP mode on every host is `madvise` (`thp.txt` in each archive); mimalloc internals are not observable in these records, the `mi` split is measured from outside the allocator.
- No defect was found in the frozen slot tools by this package's checks (`p615_slot_tools.py` untouched; its selftest passes); all twelve archived `reducer.txt` files reproduce byte-for-byte and reconcile line by line.

## What is NOT established

- WHY Handle A activation did not move the exact `faults` counter, and why Handle B activation did not move the clean timing series; the Mechanism section records the activation and the counter values only.
- CAUSALITY of any time or memory difference (paired comparison only); any behavior on another host class, under THP `always`, or under the installed `#[global_allocator]` chain.
- That the P607-vs-P615 `large_dense` base parity discrepancy is CAUSED by host class — it is the prime suspect (letter D), not an established cause.
- Whether another fault-path class (the kernel's own fault-handling cost, THP `always` on a different host class) closes the residual; not tested.
- Any default change: none is authorized or recommended by any outcome of this package.

## Next steps (hypotheses only — no default recommendation)

- Per design §3 outcome C (and letter D): both candidates (`fresh_large_prefault` = Handle A, `prefer_used_large_prefix` = Handle B) are closed as fault-path non-levers at this resolution; the residual is NOT in Handles A/B. By the preregistered criterion the flags `fresh_large_prefault` / `prefer_used_large_prefix` are NOT ordered: they stay opt-in bench features behind `large-dense-levers` with defaults unchanged, and the existing `p606_u256k` preset remains the best tested u256k variant. **No outcome of this package changes any default.**
- HYPOTHESIS (not measured): the next class is a separate owner question per design §3 outcome C — e.g. the kernel's own fault-handling cost or THP `always` on a different host class — and it is a NEW question for the owner, not a P615 rerun.
- HYPOTHESIS (not measured): a second-host replicate of `large_dense` before any statement stronger than "on the measured VM class".
- Owner decision (letter D): re-scope the candidate set before any further flag decision.

## Do not repeat / revisit trigger

- Do NOT re-run the P615 slot definition: it answers its preregistered question (Handles A/B are non-levers on `large_dense` at this resolution; guards keep their memory price; wild time is UNKNOWN). No arms may be added, no hosts pooled, no cross-run averages derived.
- Do NOT hand-derive tables from the raw archives: `python -B -I -X utf8 docs/perf/p615/p615_results_digest.py --check` is the reproduction path.
- Do NOT quote a repeat row as the primary verdict, and do NOT treat the three runs as pooled evidence.
- **Revisit trigger:** a host-class change, a changed diagnostic record form, or an owner decision to re-scope the candidate set re-opens interpretation, not the measurement (design §6).
