# P624 slot package — synthetic fixture report (NOT measured data)

**SYNTHETIC FIXTURE — NOT DATA.** This results directory is a deterministic synthetic fixture package generated to exercise the P624 slot digest and coverage planner. It is NEVER measured data and must never be cited as measurement evidence.

This report is an instance of the P624 results digest output. Provenance constants recorded here for the hand-written check: source commit dddddddddddddddddddddddddddddddddddddddd, carrier commit 0000000000000000000000000000000000000000 (synthetic zeros in every machine.txt git HEAD); runner ubuntu-latest; archive tag archive/p624-fixture-synthetic. Frozen design constants: n_min = 3 valid tasks per class; coverage cap M = 60 dispatches; Job R window R = 1024 chains; control anchor window [0.98, 1.02]; P609 archived reference points 0.5121 (sefer_hpbmin1/sefer), 1.4602 (sefer_hpbmin1/mi), 2.8516 (sefer/mi), which are a same-class reference only for D(ii) in class AMD EPYC 9V74 80-Core Processor and descriptive-only elsewhere; record schema p617-global-allocator-record v2; NO default change is made or implied. Classes are stratified and never pooled.

## Identity

<!-- GENERATED:P624:identity BEGIN -->
### P624 package identity (GENERATED; all numbers below are computed from the archived raw records only)

- manifest schema: p624-results-manifest.v2 (per-archive summaries only; no top-level per-member map)
- source_commit: dddddddddddddddddddddddddddddddddddddddd; source_tree: eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee; carrier_commit: 0000000000000000000000000000000000000000; carrier_tree: ffffffffffffffffffffffffffffffffffffffff; carrier_archive_tag: archive/p624-fixture-synthetic; carrier_branch: p624-fixture-synthetic; runner: ubuntu-latest
- package counts: tasks=14, archives=14, data members=70, archive members=84 (incl. 14 generated members.sha256), class rows=6, oversize_excluded=0
- manifest size bound: manifest bytes must be strictly < 204800 bytes (200 KiB) per unique run_id dispatch and < 2097152 bytes (2 MiB) total; checked in build and --check
- chronology: manifest tasks and archives are ordered by (run_id, run_attempt, job warm=0 repeat=1, task_id) numerically; duplicate (run_id, job) fails closed; any other manifest task order fails --check
- in-archive members.sha256: one generated metadata member per archive (14 total, each < 204800 bytes) listing every data member sha256; included in member_count and max_member* but excluded from data tier counts/bytes and uncompressed_bytes
- archive member totals: data_member_count=70, member_count=84 (incl. members.sha256), uncompressed_bytes(data)=13394195; largest member: raw.jsonl (955938 bytes) in p624-fx1-repeat.tar.gz
- storage policy (manifest storage_policy + packer): per-file uncompressed size; tier 1 < 204800 bytes (200 KiB) verbatim in deterministic tar.gz; tier 2 204800..2097152 bytes (200 KiB..2 MiB) gzip-compressed in deterministic tar.gz; a file > 2097152 bytes (2 MiB) stays OUT of the archive and its sha256, byte size, reproduction command and excerpt <= 204800 bytes (200 KiB) are committed with a persistent-medium note
- storage totals: tier1_members=56 tier1_bytes=138775 tier2_members=14 tier2_bytes=13255420 (data members only; members.sha256 metadata excluded from tier counts/bytes)
- retention: GitHub Actions artifacts live <= 90 days and are not a persistent medium; full > 2 MiB logs must be stored on a persistent medium and referenced by sha256; the committed archives, excerpts and manifest are the durable record
- non-retroactive: merged P613/P617/P619 archives are NOT redone under this policy
- host masking: manifest host fields use the mask '[masked runner hostname -- see host.txt inside the archive]'; the real host string stays only inside each archive host.txt member (never printed here)
- SYNTHETIC FIXTURE WARNING: this results package is a synthetic fixture, NOT measured data; never cite these numbers as measurements
- all numbers below are computed from the archived raw records only
<!-- GENERATED:P624:identity END -->

## Tasks

<!-- GENERATED:P624:tasks BEGIN -->
### P624 tasks (GENERATED; chronological manifest order (run_id, run_attempt, job warm=0 repeat=1, task_id); side W = job warm, R = job repeat; primary = first valid task of its class on its side; repeats never replace the primary)

| task_id | run_label | run_id | run_attempt | job | side | class_key | status | reason | records | role | class_scope |
|---|---|---:|---:|---|---|---|---|---|---:|---|---|
| fx1-warm | fx1 | 910001 | 1 | warm | W | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | primary | EPYC 9V74 (D(ii) active) |
| fx1-repeat | fx1 | 910001 | 1 | repeat | R | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | primary | EPYC 9V74 (D(ii) active) |
| fx2-warm | fx2 | 910002 | 1 | warm | W | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | repeat | EPYC 9V74 (D(ii) active) |
| fx2-repeat | fx2 | 910002 | 1 | repeat | R | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | repeat | EPYC 9V74 (D(ii) active) |
| fx3-warm | fx3 | 910003 | 1 | warm | W | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| fx3-repeat | fx3 | 910003 | 1 | repeat | R | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| fx4-warm | fx4 | 910004 | 1 | warm | W | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| fx4-repeat | fx4 | 910004 | 1 | repeat | R | Intel(R) Xeon(R) 6973P-C | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| fx5-warm | fx5 | 910005 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| fx5-repeat | fx5 | 910005 | 1 | repeat | R | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| fx6-warm | fx6 | 910006 | 1 | warm | W | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| fx6-repeat | fx6 | 910006 | 1 | repeat | R | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| fx7-warm | fx7 | 910007 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VOID | rep=1 arm=sefer_rmmin1: O2 activation oracle failed for sefer_rmmin1 on realloc_x2_warm: expected 1 fresh-advice attempts, got 0 | 0 | VOID | other (D(ii) descriptive-only) |
| fx7-repeat | fx7 | 910007 | 1 | repeat | R | Intel(R) Xeon(R) 6973P-C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
<!-- GENERATED:P624:tasks END -->

## Classes

<!-- GENERATED:P624:classes BEGIN -->
### P624 per-class letters (GENERATED; n_min=3 valid tasks per class; target classes in frozen order then other observed classes sorted; classes are never pooled)

| class | target | seen | valid | void | W valid | R valid | status/letter | detail |
|---|---|---:|---:|---:|---:|---:|---|---|
| INTEL(R) XEON(R) PLATINUM 8573C | yes | 3 | 3 | 0 | 2 | 1 | letter=Y | class INTEL(R) XEON(R) PLATINUM 8573C: N_C=3 valid tasks (W=2, R=1); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=HIGH |
| AMD EPYC 7763 64-Core Processor | yes | 4 | 3 | 1 | 1 | 2 | letter=X | class AMD EPYC 7763 64-Core Processor: N_C=3 valid tasks (W=1, R=2); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=LOW |
| AMD EPYC 9V74 80-Core Processor | yes | 4 | 4 | 0 | 2 | 2 | letter=X | class AMD EPYC 9V74 80-Core Processor: N_C=4 valid tasks (W=2, R=2); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=LOW |
| Intel(R) Xeon(R) 6973P-C | yes | 2 | 2 | 0 | 0 | 2 | insufficient data | class Intel(R) Xeon(R) 6973P-C: 2 valid task(s) < n_min=3; no valid Job W task (seen=2, valid=2, W=0, R=2) |
| Intel(R) Xeon(R) 6975P-C | yes | 0 | 0 | 0 | 0 | 0 | not observed | class not observed |
| AMD EPYC 9V45 96-Core Processor | yes | 1 | 1 | 0 | 1 | 0 | insufficient data | class AMD EPYC 9V45 96-Core Processor: 1 valid task(s) < n_min=3; no valid Job R task (seen=1, valid=1, W=1, R=0) |

- outcome priority within each class: VOID > D > Z' > X/Y/Z'; D is evaluated first and suppresses X/Y/Z'
- classes are never pooled or mixed; divergent letters across classes are the result 'depends on class'
<!-- GENERATED:P624:classes END -->

## Oracles

<!-- GENERATED:P624:oracles BEGIN -->
### P624 oracle facts recomputed from raw records (GENERATED; per task in chronological manifest order; reducer.txt is not trusted)

- fx1-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx1-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx2-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx2-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx3-warm (W, scenario realloc_x2_warm, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx3-repeat (R, scenario realloc_x2_warm_repeat, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx4-warm (W, scenario realloc_x2_warm, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx4-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6973P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx5-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx5-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx6-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx6-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- fx7-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor): VOID: rep=1 arm=sefer_rmmin1: O2 activation oracle failed for sefer_rmmin1 on realloc_x2_warm: expected 1 fresh-advice attempts, got 0
- fx7-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6973P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
<!-- GENERATED:P624:oracles END -->

## Outcomes

<!-- GENERATED:P624:outcomes BEGIN -->
### P624 outcomes per class (GENERATED; D triggers active/descriptive per class; D(ii) active only in class AMD EPYC 9V74 80-Core Processor; R prerequisites from the class primary Job R task)

- INTEL(R) XEON(R) PLATINUM 8573C: letter=Y; D triggers d_i=no d_ii=no d_iii=no d_iv=no; d_ii_scope=descriptive-only; d_ii_observed=no; R prerequisites anchor=yes wall=yes width=yes shape=yes residual=yes; s_state=HIGH; primary_w=fx3-warm; primary_r=fx3-repeat; seen=3 valid=3 void=0 W=2 R=1; detail: class INTEL(R) XEON(R) PLATINUM 8573C: N_C=3 valid tasks (W=2, R=1); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=HIGH
- AMD EPYC 7763 64-Core Processor: letter=X; D triggers d_i=no d_ii=no d_iii=no d_iv=no; d_ii_scope=descriptive-only; d_ii_observed=yes; R prerequisites anchor=yes wall=yes width=yes shape=yes residual=yes; s_state=LOW; primary_w=fx5-warm; primary_r=fx5-repeat; seen=4 valid=3 void=1 W=1 R=2; detail: class AMD EPYC 7763 64-Core Processor: N_C=3 valid tasks (W=1, R=2); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=LOW
- AMD EPYC 9V74 80-Core Processor: letter=X; D triggers d_i=no d_ii=no d_iii=no d_iv=no; d_ii_scope=active; d_ii_observed=no; R prerequisites anchor=yes wall=yes width=yes shape=yes residual=yes; s_state=LOW; primary_w=fx1-warm; primary_r=fx1-repeat; seen=4 valid=4 void=0 W=2 R=2; detail: class AMD EPYC 9V74 80-Core Processor: N_C=4 valid tasks (W=2, R=2); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=LOW
- Intel(R) Xeon(R) 6973P-C: status=insufficient data; letter=none; seen=2 valid=2 void=0 W=0 R=2; detail: class Intel(R) Xeon(R) 6973P-C: 2 valid task(s) < n_min=3; no valid Job W task (seen=2, valid=2, W=0, R=2)
- Intel(R) Xeon(R) 6975P-C: status=not observed; letter=none; seen=0 valid=0 void=0 W=0 R=0; detail: class not observed
- AMD EPYC 9V45 96-Core Processor: status=insufficient data; letter=none; seen=1 valid=1 void=0 W=1 R=0; detail: class AMD EPYC 9V45 96-Core Processor: 1 valid task(s) < n_min=3; no valid Job R task (seen=1, valid=1, W=1, R=0)

- classes are never pooled, mixed or averaged: every letter is computed only from valid tasks of its own class; repeat tasks never replace the primary task
- divergent letters across classes are the result 'depends on class', not a contradiction
- D(ii) is a trigger ONLY in class AMD EPYC 9V74 80-Core Processor; on every other class D(ii) is descriptive-only and never fires; D(i), D(iii), D(iv) are active in every class
- P609 archived reference (same-class reference for D(ii) only): sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]; sefer_hpbmin1/mi 1.4602 [1.4139; 1.5081]; sefer/mi 2.8516 [2.7625; 2.9435]
<!-- GENERATED:P624:outcomes END -->

## Summary CSV

<!-- GENERATED:P624:csv BEGIN -->
### P624 summary CSV contents (GENERATED; one row per class, targets in frozen TARGET_CLASSES order then other observed classes sorted; every cell computed from the archived raw records)

```
class,is_target,seen_tasks,valid_tasks,void_tasks,w_valid,r_valid,status,letter,d_ii_scope,d_ii_observed,d_i,d_ii,d_iii,d_iv,r_anchor,r_wall,r_width,r_shape,r_residual,s_state,primary_w_id,primary_r_id,detail
INTEL(R) XEON(R) PLATINUM 8573C,yes,3,3,0,2,1,letter,Y,descriptive-only,no,no,no,no,no,yes,yes,yes,yes,yes,HIGH,fx3-warm,fx3-repeat,"class INTEL(R) XEON(R) PLATINUM 8573C: N_C=3 valid tasks (W=2, R=1); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=HIGH"
AMD EPYC 7763 64-Core Processor,yes,4,3,1,1,2,letter,X,descriptive-only,yes,no,no,no,no,yes,yes,yes,yes,yes,LOW,fx5-warm,fx5-repeat,"class AMD EPYC 7763 64-Core Processor: N_C=3 valid tasks (W=1, R=2); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=LOW"
AMD EPYC 9V74 80-Core Processor,yes,4,4,0,2,2,letter,X,active,no,no,no,no,no,yes,yes,yes,yes,yes,LOW,fx1-warm,fx1-repeat,"class AMD EPYC 9V74 80-Core Processor: N_C=4 valid tasks (W=2, R=2); d_flags=(False, False, False, False); prereqs=(True, True, True, True, True); s_state=LOW"
Intel(R) Xeon(R) 6973P-C,yes,2,2,0,0,2,insufficient data,,descriptive-only,,,,,,,,,,,,,,"class Intel(R) Xeon(R) 6973P-C: 2 valid task(s) < n_min=3; no valid Job W task (seen=2, valid=2, W=0, R=2)"
Intel(R) Xeon(R) 6975P-C,yes,0,0,0,0,0,not observed,,descriptive-only,,,,,,,,,,,,,,class not observed
AMD EPYC 9V45 96-Core Processor,yes,1,1,0,1,0,insufficient data,,descriptive-only,,,,,,,,,,,,,,"class AMD EPYC 9V45 96-Core Processor: 1 valid task(s) < n_min=3; no valid Job R task (seen=1, valid=1, W=1, R=0)"
```
<!-- GENERATED:P624:csv END -->

---

All GENERATED figures are computed from the archived raw records only. This is a synthetic fixture package; do not cite it as measurement data.
