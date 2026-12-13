# P427 flush-ablation results (task #410b) — measurement-only: no runtime code and no default changed

This report narrates the P427 diagnostic-window flush ablation (growmix and
grow64). It is **measurement-only**: no runtime code and no default changed.
All numeric results live exclusively in the verbatim generated block below and
in the companion summary CSV at `docs/perf/P427_FLUSH_ABLATION_RESULTS_summary.csv`;
nothing here restates or recomputes them. The canonical
wording of the preregistered decision rule is the exact generated rule phrase
inside that block.

**Allocator layer under test:** the judge makes direct `SeferAlloc` calls through
the existing G1 judge call paths. This report therefore does **not** establish
the behavior of an application using `SeferAlloc` as its `#[global_allocator]`.

## Validity limitation (found after the run)

**The diagnostic arms were measured under asymmetric free-path diagnostics,
and the preregistered verdicts are therefore NOT confirmed as robust.** The
ablation entrypoint `flush_ablate_begin`
(`examples/g1_wild_judge/slow_path_diag.rs:532`) returns early for
`Arm::Mi | Arm::Sys` (`examples/g1_wild_judge/slow_path_diag.rs:534-536`)
*before* `FREE_ORDER_ACTIVE=true`, but sets `FREE_ORDER_ACTIVE=true` for the
sefer arms (`examples/g1_wild_judge/slow_path_diag.rs:541`) whether ablation
is OFF or ON. Every free in the marker body calls
`flush_diag_record_free_size` (`examples/g1_wild_judge/scenarios.rs:128` and
`examples/g1_wild_judge/scenarios.rs:263`). For sefer (OFF and ON alike)
each such call computes an FNV-1a step over the 8 little-endian size bytes —
8 dependent multiply steps (`examples/g1_wild_judge/slow_path_diag.rs:600-608`)
— and increments a TLS counter
(`examples/g1_wild_judge/slow_path_diag.rs:608`); for mi the function only
reads the flag and returns
(`examples/g1_wild_judge/slow_path_diag.rs:597-599`). This cost is
**unmeasured**; it is included in the sefer OFF/ON `free_window_ns` and
absent from mi. Consequently ON/mi and OFF/mi **overstate sefer window time
by an unknown amount**. The reducer-printed preregistered verdicts for the
MEASURED data (growmix INSUFFICIENT, grow64 UNKNOWN) are preserved verbatim
above, but they were obtained under these asymmetric diagnostics and the
verdict is **not confirmed as robust**; these data alone cannot decide that
flush removal is not a parity lever.

Scope of the asymmetry:

- **ON/OFF and OFF_control/OFF** are both sefer arms with matching
diagnostics, so the asymmetry does not affect those comparisons semantically.
However the ON/OFF geomean of about 0.89 (growmix) includes the common
checksum overhead in both numerator and denominator. Reasoned hypothesis
only, **not a measurement**: without that shared overhead the clean window
flush share would be no smaller, because shared overhead dilutes the
fraction. The overhead itself is **not quantified** by these data.
- **Clean full-scenario sefer/mi** series runs on the clean build with no
such diagnostic and is unaffected.
- **Callgrind OFF/ON** are both sefer and symmetrically affected. P427 has
no mi Callgrind arm, so no Callgrind sefer/mi comparison exists here.

The only quantitative statement allowed here is an explicitly unmeasured
hypothesis: the 8 dependent multiply steps per free may represent a
dependency chain on the order of tens of cycles and could be notable in the
grow64 window (about 5.8 ns/free for mi in P427). This has **not** been
measured.

<!-- BEGIN GENERATED P427 RESULTS (docs/perf/p427/p427_results_digest.py, verbatim) -->

# P427 flush-ablation results digest (GENERATED — task #410b)

Generator: `docs/perf/p427/p427_results_digest.py` (stdlib only, `python -B -I`). Verify byte-exactness with: `python -B -I docs/perf/p427/p427_results_digest.py --check-report docs/perf/P427_FLUSH_ABLATION_RESULTS.md`.

Provenance and limits: ALL figures below come from the committed archive `docs/perf/p427/results/` via the imported reducer `p427_slot_tools.run_reduce` (no analysis table exists); `reduce.txt` and every other derived output were NEVER read. Archive integrity (every `manifest.sha256` line's sha256 AND byte size vs the actual bytes — stored verbatim files, decoded pack entries and the pack containers themselves, exact entry counts 80 win / 40 clean / 130 raw / 4 valgrind per job, gzip validity, exactly the two scenario dirs, diag_order/win_order rotation, and `bin.sha256` binary identity: exactly two lines with two DISTINCT 64-hex hashes per job; the executable binaries are NOT archived) was validated by this digest before any figure was produced. Units: `free_window_ns` = marker-body nanoseconds; clean `ns_per_op` = nanoseconds per operation; Callgrind `Ir` = instruction count (NEVER time); `peak_rss` = BYTES, RSS deltas = MiB. The two jobs are reported independently and NEVER pooled or cross-compared. Percentages always state numerator and denominator. No absolute machine path appears in this block.

## Job growmix (ONE job, ONE host per job, ONE binary pair — jobs never pooled; the identical host-name string in the two machine.txt files proves neither shared use nor distinct hosts)

- archive run id: 49086600434; slot commit: 45437eb28ba98c43814e63bedd14bbbdeae88877; base PR-514 head: e72f79005f5f7f7ca8409bbee4e406082d6d00fd
- OS: Linux inferred from the p427 slot workflow (GitHub Actions ubuntu runner); exact distro/kernel not recorded; no host identity claim
- machine.txt: scenario: growmix
- machine.txt: toggle: *callgrind_free_growmix_interval*
- machine.txt: git HEAD: 45437eb28ba98c43814e63bedd14bbbdeae88877
- machine.txt: rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
- machine.txt: valgrind: valgrind-3.26.0
- machine.txt: cpu: AMD EPYC 9V74 80-Core Processor (4 logical cores)
- machine.txt: MemTotal: MemTotal:       16366632 kB
- machine.txt: THP enabled: always [madvise] never
- machine.txt: Cargo.lock SHA-256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4  Cargo.lock
- binary features (SLOT DEFINITIONS from docs/perf/p427/p427_slot.yml, not measured): clean build: features `production internals`, WJ_PHASE_DIAG unset at build time; diag build: features `production internals bench-internals alloc-decommit`, WJ_PHASE_DIAG=1 at build time
- binary sha256 (vj-clean): 61f698dd270101a7702862cd7ae96755843b0e780aeac01cae70fb68c1ec1fbc
- binary sha256 (vj-diag): 1ab05f4c71a80758e56bc473190efb4c00492b73c1431f2ce4e478c8c2c8bc0c
- repeats: 20 diagnostic window reps x 4 labels; 20 clean sefer/mi pairs; 2 Callgrind reps per label (scale 0.125)
- win_order.txt rotation leaders (expected LABELS[(r-1)%4] pattern, verified): {'1': 'sefer_off', '2': 'sefer_off_control', '3': 'sefer_on', '4': 'mi', '5': 'sefer_off', '6': 'sefer_off_control', '7': 'sefer_on', '8': 'mi', '9': 'sefer_off', '10': 'sefer_off_control', '11': 'sefer_on', '12': 'mi', '13': 'sefer_off', '14': 'sefer_off_control', '15': 'sefer_on', '16': 'mi', '17': 'sefer_off', '18': 'sefer_off_control', '19': 'sefer_on', '20': 'mi'}

### Digest status booleans

- window_oracle_ok: true (imported reducer re-validated every P426 window oracle per Callgrind cell FAIL-CLOSED inside run_reduce; this boolean is computed from the returned 2-cells-per-label cg structure, not asserted)
- route_ok: true (0/20 reps with OFF/ON route divergence)
- workload_equal_ok: true (checksum, seed and ops equal across the 4 labels of every rep; OFF/ON agree on free_op_count and free_order_fingerprint — FAIL-CLOSED inside run_reduce, so a returned record set proves it; the ops equality is recomputed here from the returned records as a cross-check, not asserted)
- clean_series_ok: true (20 clean sefer/mi pairs validated by the imported reducer)
- rss_rule_tripped: false (0/20 reps trip the direction-agnostic dual RSS rule)

### Preregistered decision (ON/mi window, emitted by the imported reducer _print_decision — verbatim, no new thresholds)

```
  preregistered rule vs parity reference 1.1:
  lower bound minus reference, relative to reference = 54.0432% (numerator 0.594475, denominator 1.1)
  upper bound minus reference, relative to reference = 55.9126% (numerator 0.615038, denominator 1.1)
  verdict: INSUFFICIENT: with valid oracles, whole flush removal does not reach window parity (lower 95% CI bound above 1.1)
```

Self-check: the verdict line above is byte-identical to the imported `p427_slot_tools._print_decision` output for THIS job's data (captured via contextlib.redirect_stdout); quotable rule reference 1.1 with df=19, tcrit(0.975,19)=2.093024.

**Caveat for the verdict above (see the report's 'Validity limitation'):** it was printed for data measured under ASYMMETRIC free-path diagnostics (the free-order digest runs on the sefer arms only), so it is NOT confirmed as robust and does not by itself decide whether flush removal is a parity lever.

### Diagnostic window families (marker-body ns; paired ratios UNITLESS; imported reducer statistics, verbatim printing)


family ON/mi (sefer_on / mi window ns (whole flush removal vs mi)):
  rep1: ratio = 1.659074 (numerator 1.29679e+08, denominator 7.81633e+07) UNITLESS
  rep2: ratio = 1.702229 (numerator 1.29129e+08, denominator 7.58585e+07) UNITLESS
  rep3: ratio = 1.656806 (numerator 1.28158e+08, denominator 7.73523e+07) UNITLESS
  rep4: ratio = 1.689807 (numerator 1.3115e+08, denominator 7.76123e+07) UNITLESS
  rep5: ratio = 1.706014 (numerator 1.30289e+08, denominator 7.63704e+07) UNITLESS
  rep6: ratio = 1.696584 (numerator 1.31751e+08, denominator 7.76568e+07) UNITLESS
  rep7: ratio = 1.695230 (numerator 1.30933e+08, denominator 7.72362e+07) UNITLESS
  rep8: ratio = 1.704778 (numerator 1.30365e+08, denominator 7.64704e+07) UNITLESS
  rep9: ratio = 1.714108 (numerator 1.36729e+08, denominator 7.97667e+07) UNITLESS
  rep10: ratio = 1.744809 (numerator 1.33832e+08, denominator 7.6703e+07) UNITLESS
  rep11: ratio = 1.721937 (numerator 1.3763e+08, denominator 7.99272e+07) UNITLESS
  rep12: ratio = 1.726653 (numerator 1.3323e+08, denominator 7.71611e+07) UNITLESS
  rep13: ratio = 1.694666 (numerator 1.29541e+08, denominator 7.64405e+07) UNITLESS
  rep14: ratio = 1.718366 (numerator 1.29493e+08, denominator 7.53583e+07) UNITLESS
  rep15: ratio = 1.708225 (numerator 1.2831e+08, denominator 7.51129e+07) UNITLESS
  rep16: ratio = 1.692835 (numerator 1.27234e+08, denominator 7.51604e+07) UNITLESS
  rep17: ratio = 1.697806 (numerator 1.28017e+08, denominator 7.54012e+07) UNITLESS
  rep18: ratio = 1.717585 (numerator 1.30774e+08, denominator 7.6138e+07) UNITLESS
  rep19: ratio = 1.739199 (numerator 1.31926e+08, denominator 7.58545e+07) UNITLESS
  rep20: ratio = 1.710481 (numerator 1.29789e+08, denominator 7.58789e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.704725
  median of the per-rep paired ratios = 1.705396
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.694475, 1.715038]
  reps outside median ±20% of family ON/mi (window [0.8 x 1.705396, 1.2 x 1.705396] = [1.364317, 2.046476]): none
  median (no reps excluded) = 1.705396

family OFF/mi (sefer_off / mi window ns (real route vs mi); REPORTED only — NO threshold, NO preregistered verdict):
  rep1: ratio = 1.901459 (numerator 1.48624e+08, denominator 7.81633e+07) UNITLESS
  rep2: ratio = 1.923538 (numerator 1.45917e+08, denominator 7.58585e+07) UNITLESS
  rep3: ratio = 1.902216 (numerator 1.47141e+08, denominator 7.73523e+07) UNITLESS
  rep4: ratio = 1.938291 (numerator 1.50435e+08, denominator 7.76123e+07) UNITLESS
  rep5: ratio = 1.899389 (numerator 1.45057e+08, denominator 7.63704e+07) UNITLESS
  rep6: ratio = 1.899248 (numerator 1.47489e+08, denominator 7.76568e+07) UNITLESS
  rep7: ratio = 1.887872 (numerator 1.45812e+08, denominator 7.72362e+07) UNITLESS
  rep8: ratio = 1.940948 (numerator 1.48425e+08, denominator 7.64704e+07) UNITLESS
  rep9: ratio = 1.904459 (numerator 1.51912e+08, denominator 7.97667e+07) UNITLESS
  rep10: ratio = 1.928153 (numerator 1.47895e+08, denominator 7.6703e+07) UNITLESS
  rep11: ratio = 1.877783 (numerator 1.50086e+08, denominator 7.99272e+07) UNITLESS
  rep12: ratio = 1.970013 (numerator 1.52008e+08, denominator 7.71611e+07) UNITLESS
  rep13: ratio = 1.922194 (numerator 1.46933e+08, denominator 7.64405e+07) UNITLESS
  rep14: ratio = 1.905103 (numerator 1.43565e+08, denominator 7.53583e+07) UNITLESS
  rep15: ratio = 1.910512 (numerator 1.43504e+08, denominator 7.51129e+07) UNITLESS
  rep16: ratio = 1.927402 (numerator 1.44864e+08, denominator 7.51604e+07) UNITLESS
  rep17: ratio = 1.906312 (numerator 1.43738e+08, denominator 7.54012e+07) UNITLESS
  rep18: ratio = 1.914430 (numerator 1.45761e+08, denominator 7.6138e+07) UNITLESS
  rep19: ratio = 1.911869 (numerator 1.45024e+08, denominator 7.58545e+07) UNITLESS
  rep20: ratio = 1.917747 (numerator 1.45516e+08, denominator 7.58789e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.914343
  median of the per-rep paired ratios = 1.911190
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.904821, 1.923913]
  reps outside median ±20% of family OFF/mi (window [0.8 x 1.911190, 1.2 x 1.911190] = [1.528952, 2.293428]): none
  median (no reps excluded) = 1.911190

family OFF_control/OFF (second OFF control / OFF — repeatability control; NO threshold):
  rep1: ratio = 0.998183 (numerator 1.48354e+08, denominator 1.48624e+08) UNITLESS
  rep2: ratio = 1.008604 (numerator 1.47172e+08, denominator 1.45917e+08) UNITLESS
  rep3: ratio = 1.007409 (numerator 1.48231e+08, denominator 1.47141e+08) UNITLESS
  rep4: ratio = 0.996812 (numerator 1.49956e+08, denominator 1.50435e+08) UNITLESS
  rep5: ratio = 1.017077 (numerator 1.47534e+08, denominator 1.45057e+08) UNITLESS
  rep6: ratio = 0.990190 (numerator 1.46043e+08, denominator 1.47489e+08) UNITLESS
  rep7: ratio = 1.005846 (numerator 1.46665e+08, denominator 1.45812e+08) UNITLESS
  rep8: ratio = 0.983212 (numerator 1.45933e+08, denominator 1.48425e+08) UNITLESS
  rep9: ratio = 1.014261 (numerator 1.54079e+08, denominator 1.51912e+08) UNITLESS
  rep10: ratio = 1.021155 (numerator 1.51024e+08, denominator 1.47895e+08) UNITLESS
  rep11: ratio = 0.990669 (numerator 1.48685e+08, denominator 1.50086e+08) UNITLESS
  rep12: ratio = 0.975943 (numerator 1.48351e+08, denominator 1.52008e+08) UNITLESS
  rep13: ratio = 1.007453 (numerator 1.48028e+08, denominator 1.46933e+08) UNITLESS
  rep14: ratio = 1.021570 (numerator 1.46662e+08, denominator 1.43565e+08) UNITLESS
  rep15: ratio = 0.999976 (numerator 1.43501e+08, denominator 1.43504e+08) UNITLESS
  rep16: ratio = 0.987770 (numerator 1.43093e+08, denominator 1.44864e+08) UNITLESS
  rep17: ratio = 0.991430 (numerator 1.42506e+08, denominator 1.43738e+08) UNITLESS
  rep18: ratio = 0.992634 (numerator 1.44687e+08, denominator 1.45761e+08) UNITLESS
  rep19: ratio = 0.986973 (numerator 1.43135e+08, denominator 1.45024e+08) UNITLESS
  rep20: ratio = 0.998341 (numerator 1.45275e+08, denominator 1.45516e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.999697
  median of the per-rep paired ratios = 0.998262
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.993711, 1.005719]
  reps outside median ±20% of family OFF_control/OFF (window [0.8 x 0.998262, 1.2 x 0.998262] = [0.798610, 1.197915]): none
  median (no reps excluded) = 0.998262

family ON/OFF (descriptive) — **not preregistered, descriptive, no threshold**; numerator = sefer_on window ns, denominator = sefer_off window ns:

family ON/OFF (descriptive) (sefer_on / sefer_off window ns (descriptive only)):
  rep1: ratio = 0.872527 (numerator 1.29679e+08, denominator 1.48624e+08) UNITLESS
  rep2: ratio = 0.884947 (numerator 1.29129e+08, denominator 1.45917e+08) UNITLESS
  rep3: ratio = 0.870987 (numerator 1.28158e+08, denominator 1.47141e+08) UNITLESS
  rep4: ratio = 0.871802 (numerator 1.3115e+08, denominator 1.50435e+08) UNITLESS
  rep5: ratio = 0.898191 (numerator 1.30289e+08, denominator 1.45057e+08) UNITLESS
  rep6: ratio = 0.893293 (numerator 1.31751e+08, denominator 1.47489e+08) UNITLESS
  rep7: ratio = 0.897958 (numerator 1.30933e+08, denominator 1.45812e+08) UNITLESS
  rep8: ratio = 0.878323 (numerator 1.30365e+08, denominator 1.48425e+08) UNITLESS
  rep9: ratio = 0.900050 (numerator 1.36729e+08, denominator 1.51912e+08) UNITLESS
  rep10: ratio = 0.904912 (numerator 1.33832e+08, denominator 1.47895e+08) UNITLESS
  rep11: ratio = 0.917005 (numerator 1.3763e+08, denominator 1.50086e+08) UNITLESS
  rep12: ratio = 0.876468 (numerator 1.3323e+08, denominator 1.52008e+08) UNITLESS
  rep13: ratio = 0.881631 (numerator 1.29541e+08, denominator 1.46933e+08) UNITLESS
  rep14: ratio = 0.901981 (numerator 1.29493e+08, denominator 1.43565e+08) UNITLESS
  rep15: ratio = 0.894119 (numerator 1.2831e+08, denominator 1.43504e+08) UNITLESS
  rep16: ratio = 0.878299 (numerator 1.27234e+08, denominator 1.44864e+08) UNITLESS
  rep17: ratio = 0.890623 (numerator 1.28017e+08, denominator 1.43738e+08) UNITLESS
  rep18: ratio = 0.897178 (numerator 1.30774e+08, denominator 1.45761e+08) UNITLESS
  rep19: ratio = 0.909685 (numerator 1.31926e+08, denominator 1.45024e+08) UNITLESS
  rep20: ratio = 0.891922 (numerator 1.29789e+08, denominator 1.45516e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.890501
  median of the per-rep paired ratios = 0.892607
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.884321, 0.896725]
  reps outside median ±20% of family ON/OFF (descriptive) (window [0.8 x 0.892607, 1.2 x 0.892607] = [0.714086, 1.071129]): none
  median (no reps excluded) = 0.892607
descriptive estimate of the in-window flush share (1 - ON/OFF geomean) = 10.9499% (numerator 0.109499, denominator 1)
  interpretation: this is a DESCRIPTIVE window-time estimate only. In ON, the replayed flush work is diverted outside the timed window, but the buffer writes themselves remain inside the timed window, so no total-work removal is measured and this is a window-time share, not an eliminated-work claim; no causal explanation is offered.

### Instructions-vs-time mismatch (descriptive; MEASURED values only; reason NOT ESTABLISHED by these data)

- window-Ir flush share (Ir = instruction count, NEVER time; mean of the 2 deterministic Callgrind reps):
  flush share of window Ir in growmix ((OFF Ir - ON Ir) / OFF Ir, mean over 2 reps) = 36.1082% (numerator 2.35347e+07, denominator 6.51784e+07)
  rep1 ((OFF Ir - ON Ir) / OFF Ir) = 36.0816% (numerator 2.3502e+07, denominator 6.51357e+07)
  rep2 ((OFF Ir - ON Ir) / OFF Ir) = 36.1348% (numerator 2.35675e+07, denominator 6.52211e+07)
- descriptive window-TIME share (marker-body nanoseconds, same job, same ON/OFF family as above):
  time share (1 - ON/OFF geomean) = 10.9499% (numerator 0.109499, denominator 1)
- these two measured shares disagree substantially; WHY they disagree is NOT ESTABLISHED by these data (Ir counts instructions, not time; no causal explanation is offered).

### Callgrind OFF/ON (diag build, scale 0.125; Ir = instruction count, NEVER time; INFORMATIONAL only)

- cg rep1: OFF 65135719 Ir / ON 41633736 Ir = 1.564494 (UNITLESS Ir/Ir, NOT time)
- cg rep2: OFF 65221114 Ir / ON 41653623 Ir = 1.565797 (UNITLESS Ir/Ir, NOT time)
- equal repeats / determinism: the two OFF/ON Ir ratios are NOT equal (the two reps differ); Callgrind reps are deterministic repeats, NOT independent sampling; median = 1.565145
rep-to-rep ratio difference, relative to the mean of the two ratios (abs(a-b) / mean(a,b)) = 0.0833% (numerator 0.00130317, denominator 1.56515)
- both cells' totals come from the same toggle-collect marker window (window oracle passed per cell), so the window-Ir share is well defined; per rep:
  rep1 flush Ir share ((OFF Ir - ON Ir) / OFF Ir) — an Ir share, NOT a time share = 36.0816% (numerator 2.3502e+07, denominator 6.51357e+07)
  rep2 flush Ir share ((OFF Ir - ON Ir) / OFF Ir) — an Ir share, NOT a time share = 36.1348% (numerator 2.35675e+07, denominator 6.52211e+07)

### RSS / faults (peak_rss in BYTES, deltas in MiB; imported reducer dual rule)

- rep1: direction ON>OFF (OFF 1368567808 bytes, ON 1391906816 bytes); max/min peak_rss ratio = 1.017054 (numerator 1391906816 bytes, denominator 1368567808 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.3 MiB (numerator 23339008 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep2: direction ON>OFF (OFF 1370517504 bytes, ON 1393971200 bytes); max/min peak_rss ratio = 1.017113 (numerator 1393971200 bytes, denominator 1370517504 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.4 MiB (numerator 23453696 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep3: direction ON>OFF (OFF 1370615808 bytes, ON 1393950720 bytes); max/min peak_rss ratio = 1.017025 (numerator 1393950720 bytes, denominator 1370615808 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.3 MiB (numerator 23334912 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep4: direction ON>OFF (OFF 1370501120 bytes, ON 1393987584 bytes); max/min peak_rss ratio = 1.017137 (numerator 1393987584 bytes, denominator 1370501120 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.4 MiB (numerator 23486464 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep5: direction ON>OFF (OFF 1370513408 bytes, ON 1393971200 bytes); max/min peak_rss ratio = 1.017116 (numerator 1393971200 bytes, denominator 1370513408 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.4 MiB (numerator 23457792 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep6: direction ON>OFF (OFF 1370521600 bytes, ON 1393987584 bytes); max/min peak_rss ratio = 1.017122 (numerator 1393987584 bytes, denominator 1370521600 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.4 MiB (numerator 23465984 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep7: direction ON>OFF (OFF 1370505216 bytes, ON 1394098176 bytes); max/min peak_rss ratio = 1.017215 (numerator 1394098176 bytes, denominator 1370505216 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.5 MiB (numerator 23592960 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep8: direction ON>OFF (OFF 1368461312 bytes, ON 1391919104 bytes); max/min peak_rss ratio = 1.017142 (numerator 1391919104 bytes, denominator 1368461312 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.4 MiB (numerator 23457792 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep9: direction ON>OFF (OFF 1368481792 bytes, ON 1391874048 bytes); max/min peak_rss ratio = 1.017094 (numerator 1391874048 bytes, denominator 1368481792 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.3 MiB (numerator 23392256 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep10: direction ON>OFF (OFF 1370611712 bytes, ON 1394036736 bytes); max/min peak_rss ratio = 1.017091 (numerator 1394036736 bytes, denominator 1370611712 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.3 MiB (numerator 23425024 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep11: direction ON>OFF (OFF 1370599424 bytes, ON 1394032640 bytes); max/min peak_rss ratio = 1.017097 (numerator 1394032640 bytes, denominator 1370599424 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.3 MiB (numerator 23433216 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep12: direction ON>OFF (OFF 1370558464 bytes, ON 1394040832 bytes); max/min peak_rss ratio = 1.017133 (numerator 1394040832 bytes, denominator 1370558464 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.4 MiB (numerator 23482368 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep13: direction ON>OFF (OFF 1370497024 bytes, ON 1393967104 bytes); max/min peak_rss ratio = 1.017125 (numerator 1393967104 bytes, denominator 1370497024 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.4 MiB (numerator 23470080 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep14: direction ON>OFF (OFF 1370591232 bytes, ON 1394020352 bytes); max/min peak_rss ratio = 1.017094 (numerator 1394020352 bytes, denominator 1370591232 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.3 MiB (numerator 23429120 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep15: direction ON>OFF (OFF 1370431488 bytes, ON 1393942528 bytes); max/min peak_rss ratio = 1.017156 (numerator 1393942528 bytes, denominator 1370431488 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.4 MiB (numerator 23511040 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep16: direction ON>OFF (OFF 1370464256 bytes, ON 1393762304 bytes); max/min peak_rss ratio = 1.017000 (numerator 1393762304 bytes, denominator 1370464256 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.2 MiB (numerator 23298048 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep17: direction ON>OFF (OFF 1370480640 bytes, ON 1393758208 bytes); max/min peak_rss ratio = 1.016985 (numerator 1393758208 bytes, denominator 1370480640 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.2 MiB (numerator 23277568 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep18: direction ON>OFF (OFF 1368625152 bytes, ON 1391828992 bytes); max/min peak_rss ratio = 1.016954 (numerator 1391828992 bytes, denominator 1368625152 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.1 MiB (numerator 23203840 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep19: direction ON>OFF (OFF 1368502272 bytes, ON 1391902720 bytes); max/min peak_rss ratio = 1.017099 (numerator 1391902720 bytes, denominator 1368502272 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.3 MiB (numerator 23400448 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- rep20: direction ON>OFF (OFF 1370533888 bytes, ON 1393909760 bytes); max/min peak_rss ratio = 1.017056 (numerator 1393909760 bytes, denominator 1370533888 bytes) — ratio>1.10 half: false; |OFF-ON| delta = 22.3 MiB (numerator 23375872 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: false -> ok
- risk count (both halves): 0/20

root `faults` totals by label (AGGREGATE process-wide minor+major page faults since process start; raw sums over all 20 reps):
- sefer_off: 192044 faults
- sefer_off_control: 192040 faults
- sefer_on: 306187 faults
- mi: 138979 faults
clean series root `faults` totals (clean sefer/mi):
- clean sefer: 191746 faults
- clean mi: 139104 faults
derived phase faults by label (scope: diagnostic build ONLY; sum of NON-NULL phase_deltas.phases[].deltas.minflt/majflt; NOT comparable to root `faults` — different windows):
- sefer_off: derived phase minflt = 179578, derived phase majflt = 0
- sefer_off_control: derived phase minflt = 179575, derived phase majflt = 0
- sefer_on: derived phase minflt = 293659, derived phase majflt = 0
- mi: derived phase minflt = 126667, derived phase majflt = 0

### Clean full-scenario comparator (ns_per_op = nanoseconds per operation; judged SEPARATELY by the owner; NO threshold here; never bridged to the window series or Ir)


family clean sefer/mi (full scenario) (clean sefer / mi full-scenario ns_per_op):
  rep1: ratio = 1.176785 (numerator 70.713, denominator 60.09) UNITLESS
  rep2: ratio = 1.171260 (numerator 71.571, denominator 61.106) UNITLESS
  rep3: ratio = 1.166344 (numerator 70.593, denominator 60.525) UNITLESS
  rep4: ratio = 1.186154 (numerator 71.856, denominator 60.579) UNITLESS
  rep5: ratio = 1.176110 (numerator 70.115, denominator 59.616) UNITLESS
  rep6: ratio = 1.186026 (numerator 71.209, denominator 60.04) UNITLESS
  rep7: ratio = 1.210486 (numerator 72.749, denominator 60.099) UNITLESS
  rep8: ratio = 1.161859 (numerator 70.124, denominator 60.355) UNITLESS
  rep9: ratio = 1.173121 (numerator 70.284, denominator 59.912) UNITLESS
  rep10: ratio = 1.159658 (numerator 70.702, denominator 60.968) UNITLESS
  rep11: ratio = 1.162266 (numerator 70.517, denominator 60.672) UNITLESS
  rep12: ratio = 1.042386 (numerator 70.63, denominator 67.758) UNITLESS
  rep13: ratio = 1.152859 (numerator 70.857, denominator 61.462) UNITLESS
  rep14: ratio = 1.177279 (numerator 70.758, denominator 60.103) UNITLESS
  rep15: ratio = 1.198781 (numerator 71.18, denominator 59.377) UNITLESS
  rep16: ratio = 1.156147 (numerator 70.688, denominator 61.141) UNITLESS
  rep17: ratio = 1.162911 (numerator 69.77, denominator 59.996) UNITLESS
  rep18: ratio = 1.172351 (numerator 70.701, denominator 60.307) UNITLESS
  rep19: ratio = 1.172119 (numerator 71.225, denominator 60.766) UNITLESS
  rep20: ratio = 1.164549 (numerator 70.22, denominator 60.298) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.166020
  median of the per-rep paired ratios = 1.171690
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.150320, 1.181935]
  reps outside median ±20% of family clean sefer/mi (full scenario) (window [0.8 x 1.171690, 1.2 x 1.171690] = [0.937352, 1.406027]): none
  median (no reps excluded) = 1.171690

### Route-change accounting (0/20 reps changed; reported, never rejected)

- rep1: route unchanged
- rep2: route unchanged
- rep3: route unchanged
- rep4: route unchanged
- rep5: route unchanged
- rep6: route unchanged
- rep7: route unchanged
- rep8: route unchanged
- rep9: route unchanged
- rep10: route unchanged
- rep11: route unchanged
- rep12: route unchanged
- rep13: route unchanged
- rep14: route unchanged
- rep15: route unchanged
- rep16: route unchanged
- rep17: route unchanged
- rep18: route unchanged
- rep19: route unchanged
- rep20: route unchanged

## Job grow64 (ONE job, ONE host per job, ONE binary pair — jobs never pooled; the identical host-name string in the two machine.txt files proves neither shared use nor distinct hosts)

- archive run id: 49086600434; slot commit: 45437eb28ba98c43814e63bedd14bbbdeae88877; base PR-514 head: e72f79005f5f7f7ca8409bbee4e406082d6d00fd
- OS: Linux inferred from the p427 slot workflow (GitHub Actions ubuntu runner); exact distro/kernel not recorded; no host identity claim
- machine.txt: scenario: grow64
- machine.txt: toggle: *callgrind_free_grow64_interval*
- machine.txt: git HEAD: 45437eb28ba98c43814e63bedd14bbbdeae88877
- machine.txt: rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
- machine.txt: valgrind: valgrind-3.26.0
- machine.txt: cpu: AMD EPYC 9V74 80-Core Processor (4 logical cores)
- machine.txt: MemTotal: MemTotal:       16366632 kB
- machine.txt: THP enabled: always [madvise] never
- machine.txt: Cargo.lock SHA-256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4  Cargo.lock
- binary features (SLOT DEFINITIONS from docs/perf/p427/p427_slot.yml, not measured): clean build: features `production internals`, WJ_PHASE_DIAG unset at build time; diag build: features `production internals bench-internals alloc-decommit`, WJ_PHASE_DIAG=1 at build time
- binary sha256 (vj-clean): 3a06ee93ec5fe1c8d1a74d3bc26329a8d6e29ab1ae2aeba5ee9c822b2eb37464
- binary sha256 (vj-diag): bbcb1758846abc1f768cc2178a8b0a9a03ee81447a2537cffa566c3e379ee329
- repeats: 20 diagnostic window reps x 4 labels; 20 clean sefer/mi pairs; 2 Callgrind reps per label (scale 0.125)
- win_order.txt rotation leaders (expected LABELS[(r-1)%4] pattern, verified): {'1': 'sefer_off', '2': 'sefer_off_control', '3': 'sefer_on', '4': 'mi', '5': 'sefer_off', '6': 'sefer_off_control', '7': 'sefer_on', '8': 'mi', '9': 'sefer_off', '10': 'sefer_off_control', '11': 'sefer_on', '12': 'mi', '13': 'sefer_off', '14': 'sefer_off_control', '15': 'sefer_on', '16': 'mi', '17': 'sefer_off', '18': 'sefer_off_control', '19': 'sefer_on', '20': 'mi'}

### Digest status booleans

- window_oracle_ok: true (imported reducer re-validated every P426 window oracle per Callgrind cell FAIL-CLOSED inside run_reduce; this boolean is computed from the returned 2-cells-per-label cg structure, not asserted)
- route_ok: true (0/20 reps with OFF/ON route divergence)
- workload_equal_ok: true (checksum, seed and ops equal across the 4 labels of every rep; OFF/ON agree on free_op_count and free_order_fingerprint — FAIL-CLOSED inside run_reduce, so a returned record set proves it; the ops equality is recomputed here from the returned records as a cross-check, not asserted)
- clean_series_ok: true (20 clean sefer/mi pairs validated by the imported reducer)
- rss_rule_tripped: true (20/20 reps trip the direction-agnostic dual RSS rule)

### Preregistered decision (ON/mi window, emitted by the imported reducer _print_decision — verbatim, no new thresholds)

```
  preregistered rule vs parity reference 1.1:
  lower bound minus reference, relative to reference = 98.9005% (numerator 1.08791, denominator 1.1)
  upper bound minus reference, relative to reference = 129.3110% (numerator 1.42242, denominator 1.1)
  verdict: UNKNOWN: routes/RSS materially changed (20/20 reps trip the dual RSS rule; 0/20 reps have OFF/ON route divergence (flush-event fingerprint/event count or class vectors)); the measurements are kept, not discarded
```

Self-check: the verdict line above is byte-identical to the imported `p427_slot_tools._print_decision` output for THIS job's data (captured via contextlib.redirect_stdout); quotable rule reference 1.1 with df=19, tcrit(0.975,19)=2.093024.

**Caveat for the verdict above (see the report's 'Validity limitation'):** it was printed for data measured under ASYMMETRIC free-path diagnostics (the free-order digest runs on the sefer arms only), so it is NOT confirmed as robust and does not by itself decide whether flush removal is a parity lever.

### Diagnostic window families (marker-body ns; paired ratios UNITLESS; imported reducer statistics, verbatim printing)


family ON/mi (sefer_on / mi window ns (whole flush removal vs mi)):
  rep1: ratio = 2.654777 (numerator 2.5339e+08, denominator 9.54469e+07) UNITLESS
  rep2: ratio = 3.913708 (numerator 3.75528e+08, denominator 9.59519e+07) UNITLESS
  rep3: ratio = 2.131100 (numerator 2.13605e+08, denominator 1.00232e+08) UNITLESS
  rep4: ratio = 2.209518 (numerator 2.12501e+08, denominator 9.61753e+07) UNITLESS
  rep5: ratio = 2.226491 (numerator 2.11898e+08, denominator 9.51713e+07) UNITLESS
  rep6: ratio = 2.202105 (numerator 2.12217e+08, denominator 9.63702e+07) UNITLESS
  rep7: ratio = 2.233468 (numerator 2.1232e+08, denominator 9.50627e+07) UNITLESS
  rep8: ratio = 2.147634 (numerator 2.12179e+08, denominator 9.87965e+07) UNITLESS
  rep9: ratio = 2.217644 (numerator 2.12838e+08, denominator 9.5975e+07) UNITLESS
  rep10: ratio = 2.232500 (numerator 2.13045e+08, denominator 9.5429e+07) UNITLESS
  rep11: ratio = 2.705636 (numerator 2.5842e+08, denominator 9.55117e+07) UNITLESS
  rep12: ratio = 2.222160 (numerator 2.12434e+08, denominator 9.55979e+07) UNITLESS
  rep13: ratio = 2.183123 (numerator 2.12579e+08, denominator 9.73739e+07) UNITLESS
  rep14: ratio = 2.213742 (numerator 2.14003e+08, denominator 9.66703e+07) UNITLESS
  rep15: ratio = 2.217141 (numerator 2.12284e+08, denominator 9.57468e+07) UNITLESS
  rep16: ratio = 2.211596 (numerator 2.12008e+08, denominator 9.58618e+07) UNITLESS
  rep17: ratio = 3.075348 (numerator 3.02381e+08, denominator 9.83243e+07) UNITLESS
  rep18: ratio = 2.156200 (numerator 2.1267e+08, denominator 9.86318e+07) UNITLESS
  rep19: ratio = 2.212261 (numerator 2.12406e+08, denominator 9.60131e+07) UNITLESS
  rep20: ratio = 2.201366 (numerator 2.12447e+08, denominator 9.6507e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 2.349217
  median of the per-rep paired ratios = 2.215441
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [2.187905, 2.522421]
  reps outside median ±20% of family ON/mi (window [0.8 x 2.215441, 1.2 x 2.215441] = [1.772353, 2.658530]): rep2 ratio 3.913708, rep11 ratio 2.705636, rep17 ratio 3.075348
  median with outliers (20 reps) = 2.215441; median without them (17 reps) = 2.212261 (descriptive sensitivity only, NO threshold)

family OFF/mi (sefer_off / mi window ns (real route vs mi); REPORTED only — NO threshold, NO preregistered verdict):
  rep1: ratio = 2.463504 (numerator 2.35134e+08, denominator 9.54469e+07) UNITLESS
  rep2: ratio = 2.337720 (numerator 2.24309e+08, denominator 9.59519e+07) UNITLESS
  rep3: ratio = 2.252945 (numerator 2.25818e+08, denominator 1.00232e+08) UNITLESS
  rep4: ratio = 2.372084 (numerator 2.28136e+08, denominator 9.61753e+07) UNITLESS
  rep5: ratio = 2.433555 (numerator 2.31605e+08, denominator 9.51713e+07) UNITLESS
  rep6: ratio = 2.336471 (numerator 2.25166e+08, denominator 9.63702e+07) UNITLESS
  rep7: ratio = 2.359666 (numerator 2.24316e+08, denominator 9.50627e+07) UNITLESS
  rep8: ratio = 2.683388 (numerator 2.65109e+08, denominator 9.87965e+07) UNITLESS
  rep9: ratio = 2.346676 (numerator 2.25222e+08, denominator 9.5975e+07) UNITLESS
  rep10: ratio = 2.352122 (numerator 2.24461e+08, denominator 9.5429e+07) UNITLESS
  rep11: ratio = 2.352919 (numerator 2.24731e+08, denominator 9.55117e+07) UNITLESS
  rep12: ratio = 2.373060 (numerator 2.26859e+08, denominator 9.55979e+07) UNITLESS
  rep13: ratio = 2.312667 (numerator 2.25193e+08, denominator 9.73739e+07) UNITLESS
  rep14: ratio = 2.348348 (numerator 2.27015e+08, denominator 9.66703e+07) UNITLESS
  rep15: ratio = 2.354095 (numerator 2.25397e+08, denominator 9.57468e+07) UNITLESS
  rep16: ratio = 2.355076 (numerator 2.25762e+08, denominator 9.58618e+07) UNITLESS
  rep17: ratio = 2.282392 (numerator 2.24415e+08, denominator 9.83243e+07) UNITLESS
  rep18: ratio = 2.276835 (numerator 2.24568e+08, denominator 9.86318e+07) UNITLESS
  rep19: ratio = 2.349037 (numerator 2.25538e+08, denominator 9.60131e+07) UNITLESS
  rep20: ratio = 2.346620 (numerator 2.26465e+08, denominator 9.6507e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 2.362966
  median of the per-rep paired ratios = 2.350580
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [2.323504, 2.403099]
  reps outside median ±20% of family OFF/mi (window [0.8 x 2.350580, 1.2 x 2.350580] = [1.880464, 2.820696]): none
  median (no reps excluded) = 2.350580

family OFF_control/OFF (second OFF control / OFF — repeatability control; NO threshold):
  rep1: ratio = 0.975575 (numerator 2.29391e+08, denominator 2.35134e+08) UNITLESS
  rep2: ratio = 1.013927 (numerator 2.27433e+08, denominator 2.24309e+08) UNITLESS
  rep3: ratio = 1.003357 (numerator 2.26576e+08, denominator 2.25818e+08) UNITLESS
  rep4: ratio = 0.994747 (numerator 2.26938e+08, denominator 2.28136e+08) UNITLESS
  rep5: ratio = 0.976932 (numerator 2.26262e+08, denominator 2.31605e+08) UNITLESS
  rep6: ratio = 0.997902 (numerator 2.24694e+08, denominator 2.25166e+08) UNITLESS
  rep7: ratio = 1.000620 (numerator 2.24455e+08, denominator 2.24316e+08) UNITLESS
  rep8: ratio = 0.856574 (numerator 2.27086e+08, denominator 2.65109e+08) UNITLESS
  rep9: ratio = 1.000474 (numerator 2.25329e+08, denominator 2.25222e+08) UNITLESS
  rep10: ratio = 1.167529 (numerator 2.62064e+08, denominator 2.24461e+08) UNITLESS
  rep11: ratio = 1.172299 (numerator 2.63452e+08, denominator 2.24731e+08) UNITLESS
  rep12: ratio = 0.991325 (numerator 2.24891e+08, denominator 2.26859e+08) UNITLESS
  rep13: ratio = 1.030954 (numerator 2.32164e+08, denominator 2.25193e+08) UNITLESS
  rep14: ratio = 0.990532 (numerator 2.24866e+08, denominator 2.27015e+08) UNITLESS
  rep15: ratio = 1.004489 (numerator 2.26409e+08, denominator 2.25397e+08) UNITLESS
  rep16: ratio = 1.000240 (numerator 2.25816e+08, denominator 2.25762e+08) UNITLESS
  rep17: ratio = 1.003033 (numerator 2.25095e+08, denominator 2.24415e+08) UNITLESS
  rep18: ratio = 1.007983 (numerator 2.26361e+08, denominator 2.24568e+08) UNITLESS
  rep19: ratio = 0.995961 (numerator 2.24628e+08, denominator 2.25538e+08) UNITLESS
  rep20: ratio = 0.998865 (numerator 2.26208e+08, denominator 2.26465e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.007259
  median of the per-rep paired ratios = 1.000357
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.978115, 1.037272]
  reps outside median ±20% of family OFF_control/OFF (window [0.8 x 1.000357, 1.2 x 1.000357] = [0.800285, 1.200428]): none
  median (no reps excluded) = 1.000357

family ON/OFF (descriptive) — **not preregistered, descriptive, no threshold**; numerator = sefer_on window ns, denominator = sefer_off window ns:

family ON/OFF (descriptive) (sefer_on / sefer_off window ns (descriptive only)):
  rep1: ratio = 1.077643 (numerator 2.5339e+08, denominator 2.35134e+08) UNITLESS
  rep2: ratio = 1.674156 (numerator 3.75528e+08, denominator 2.24309e+08) UNITLESS
  rep3: ratio = 0.945918 (numerator 2.13605e+08, denominator 2.25818e+08) UNITLESS
  rep4: ratio = 0.931467 (numerator 2.12501e+08, denominator 2.28136e+08) UNITLESS
  rep5: ratio = 0.914913 (numerator 2.11898e+08, denominator 2.31605e+08) UNITLESS
  rep6: ratio = 0.942492 (numerator 2.12217e+08, denominator 2.25166e+08) UNITLESS
  rep7: ratio = 0.946519 (numerator 2.1232e+08, denominator 2.24316e+08) UNITLESS
  rep8: ratio = 0.800344 (numerator 2.12179e+08, denominator 2.65109e+08) UNITLESS
  rep9: ratio = 0.945015 (numerator 2.12838e+08, denominator 2.25222e+08) UNITLESS
  rep10: ratio = 0.949143 (numerator 2.13045e+08, denominator 2.24461e+08) UNITLESS
  rep11: ratio = 1.149906 (numerator 2.5842e+08, denominator 2.24731e+08) UNITLESS
  rep12: ratio = 0.936411 (numerator 2.12434e+08, denominator 2.26859e+08) UNITLESS
  rep13: ratio = 0.943985 (numerator 2.12579e+08, denominator 2.25193e+08) UNITLESS
  rep14: ratio = 0.942680 (numerator 2.14003e+08, denominator 2.27015e+08) UNITLESS
  rep15: ratio = 0.941823 (numerator 2.12284e+08, denominator 2.25397e+08) UNITLESS
  rep16: ratio = 0.939077 (numerator 2.12008e+08, denominator 2.25762e+08) UNITLESS
  rep17: ratio = 1.347423 (numerator 3.02381e+08, denominator 2.24415e+08) UNITLESS
  rep18: ratio = 0.947016 (numerator 2.1267e+08, denominator 2.24568e+08) UNITLESS
  rep19: ratio = 0.941774 (numerator 2.12406e+08, denominator 2.25538e+08) UNITLESS
  rep20: ratio = 0.938101 (numerator 2.12447e+08, denominator 2.26465e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.994181
  median of the per-rep paired ratios = 0.943333
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.922462, 1.071477]
  reps outside median ±20% of family ON/OFF (descriptive) (window [0.8 x 0.943333, 1.2 x 0.943333] = [0.754666, 1.131999]): rep2 ratio 1.674156, rep11 ratio 1.149906, rep17 ratio 1.347423
  median with outliers (20 reps) = 0.943333; median without them (17 reps) = 0.942492 (descriptive sensitivity only, NO threshold)
descriptive estimate of the in-window flush share (1 - ON/OFF geomean) = 0.5819% (numerator 0.00581869, denominator 1)
  interpretation: this is a DESCRIPTIVE window-time estimate only. In ON, the replayed flush work is diverted outside the timed window, but the buffer writes themselves remain inside the timed window, so no total-work removal is measured and this is a window-time share, not an eliminated-work claim; no causal explanation is offered.

### Instructions-vs-time mismatch (descriptive; MEASURED values only; reason NOT ESTABLISHED by these data)

- window-Ir flush share (Ir = instruction count, NEVER time; mean of the 2 deterministic Callgrind reps):
  flush share of window Ir in grow64 ((OFF Ir - ON Ir) / OFF Ir, mean over 2 reps) = 8.5064% (numerator 3.22909e+07, denominator 3.79608e+08)
  rep1 ((OFF Ir - ON Ir) / OFF Ir) = 8.5064% (numerator 3.22909e+07, denominator 3.79608e+08)
  rep2 ((OFF Ir - ON Ir) / OFF Ir) = 8.5064% (numerator 3.22909e+07, denominator 3.79608e+08)
- descriptive window-TIME share (marker-body nanoseconds, same job, same ON/OFF family as above):
  time share (1 - ON/OFF geomean) = 0.5819% (numerator 0.00581869, denominator 1)
- these two measured shares disagree substantially; WHY they disagree is NOT ESTABLISHED by these data (Ir counts instructions, not time; no causal explanation is offered).

### Callgrind OFF/ON (diag build, scale 0.125; Ir = instruction count, NEVER time; INFORMATIONAL only)

- cg rep1: OFF 379608484 Ir / ON 347317603 Ir = 1.092972 (UNITLESS Ir/Ir, NOT time)
- cg rep2: OFF 379608484 Ir / ON 347317603 Ir = 1.092972 (UNITLESS Ir/Ir, NOT time)
- equal repeats / determinism: the two OFF/ON Ir ratios are equal (deterministic exact repeat); Callgrind reps are deterministic repeats, NOT independent sampling; median = 1.092972
- both cells' totals come from the same toggle-collect marker window (window oracle passed per cell), so the window-Ir share is well defined; per rep:
  rep1 flush Ir share ((OFF Ir - ON Ir) / OFF Ir) — an Ir share, NOT a time share = 8.5064% (numerator 3.22909e+07, denominator 3.79608e+08)
  rep2 flush Ir share ((OFF Ir - ON Ir) / OFF Ir) — an Ir share, NOT a time share = 8.5064% (numerator 3.22909e+07, denominator 3.79608e+08)

### RSS / faults (peak_rss in BYTES, deltas in MiB; imported reducer dual rule)

- rep1: direction ON>OFF (OFF 1367334912 bytes, ON 1635676160 bytes); max/min peak_rss ratio = 1.196251 (numerator 1635676160 bytes, denominator 1367334912 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268341248 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep2: direction ON>OFF (OFF 1367396352 bytes, ON 1635614720 bytes); max/min peak_rss ratio = 1.196153 (numerator 1635614720 bytes, denominator 1367396352 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.8 MiB (numerator 268218368 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep3: direction ON>OFF (OFF 1367363584 bytes, ON 1635602432 bytes); max/min peak_rss ratio = 1.196172 (numerator 1635602432 bytes, denominator 1367363584 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.8 MiB (numerator 268238848 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep4: direction ON>OFF (OFF 1367195648 bytes, ON 1635610624 bytes); max/min peak_rss ratio = 1.196325 (numerator 1635610624 bytes, denominator 1367195648 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 256.0 MiB (numerator 268414976 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep5: direction ON>OFF (OFF 1367363584 bytes, ON 1635672064 bytes); max/min peak_rss ratio = 1.196223 (numerator 1635672064 bytes, denominator 1367363584 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268308480 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep6: direction ON>OFF (OFF 1367257088 bytes, ON 1635622912 bytes); max/min peak_rss ratio = 1.196280 (numerator 1635622912 bytes, denominator 1367257088 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268365824 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep7: direction ON>OFF (OFF 1367265280 bytes, ON 1635708928 bytes); max/min peak_rss ratio = 1.196336 (numerator 1635708928 bytes, denominator 1367265280 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 256.0 MiB (numerator 268443648 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep8: direction ON>OFF (OFF 1367367680 bytes, ON 1635631104 bytes); max/min peak_rss ratio = 1.196190 (numerator 1635631104 bytes, denominator 1367367680 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.8 MiB (numerator 268263424 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep9: direction ON>OFF (OFF 1367339008 bytes, ON 1635622912 bytes); max/min peak_rss ratio = 1.196209 (numerator 1635622912 bytes, denominator 1367339008 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268283904 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep10: direction ON>OFF (OFF 1367343104 bytes, ON 1635667968 bytes); max/min peak_rss ratio = 1.196238 (numerator 1635667968 bytes, denominator 1367343104 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268324864 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep11: direction ON>OFF (OFF 1367302144 bytes, ON 1635659776 bytes); max/min peak_rss ratio = 1.196268 (numerator 1635659776 bytes, denominator 1367302144 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268357632 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep12: direction ON>OFF (OFF 1367359488 bytes, ON 1635745792 bytes); max/min peak_rss ratio = 1.196281 (numerator 1635745792 bytes, denominator 1367359488 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 256.0 MiB (numerator 268386304 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep13: direction ON>OFF (OFF 1367359488 bytes, ON 1635606528 bytes); max/min peak_rss ratio = 1.196179 (numerator 1635606528 bytes, denominator 1367359488 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.8 MiB (numerator 268247040 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep14: direction ON>OFF (OFF 1367367680 bytes, ON 1635602432 bytes); max/min peak_rss ratio = 1.196169 (numerator 1635602432 bytes, denominator 1367367680 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.8 MiB (numerator 268234752 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep15: direction ON>OFF (OFF 1367343104 bytes, ON 1635717120 bytes); max/min peak_rss ratio = 1.196274 (numerator 1635717120 bytes, denominator 1367343104 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268374016 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep16: direction ON>OFF (OFF 1367400448 bytes, ON 1635663872 bytes); max/min peak_rss ratio = 1.196185 (numerator 1635663872 bytes, denominator 1367400448 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.8 MiB (numerator 268263424 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep17: direction ON>OFF (OFF 1367330816 bytes, ON 1635622912 bytes); max/min peak_rss ratio = 1.196216 (numerator 1635622912 bytes, denominator 1367330816 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268292096 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep18: direction ON>OFF (OFF 1367310336 bytes, ON 1635631104 bytes); max/min peak_rss ratio = 1.196240 (numerator 1635631104 bytes, denominator 1367310336 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268320768 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep19: direction ON>OFF (OFF 1367318528 bytes, ON 1635627008 bytes); max/min peak_rss ratio = 1.196230 (numerator 1635627008 bytes, denominator 1367318528 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268308480 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- rep20: direction ON>OFF (OFF 1367306240 bytes, ON 1635663872 bytes); max/min peak_rss ratio = 1.196267 (numerator 1635663872 bytes, denominator 1367306240 bytes) — ratio>1.10 half: true; |OFF-ON| delta = 255.9 MiB (numerator 268357632 bytes, denominator 1048576 bytes per MiB) — delta>64 MiB half: true -> RISK (both halves)
- risk count (both halves): 20/20

root `faults` totals by label (AGGREGATE process-wide minor+major page faults since process start; raw sums over all 20 reps):
- sefer_off: 734141 faults
- sefer_off_control: 734129 faults
- sefer_on: 2045035 faults
- mi: 678956 faults
clean series root `faults` totals (clean sefer/mi):
- clean sefer: 733893 faults
- clean mi: 678643 faults
derived phase faults by label (scope: diagnostic build ONLY; sum of NON-NULL phase_deltas.phases[].deltas.minflt/majflt; NOT comparable to root `faults` — different windows):
- sefer_off: derived phase minflt = 721802, derived phase majflt = 0
- sefer_off_control: derived phase minflt = 721804, derived phase majflt = 0
- sefer_on: derived phase minflt = 2027652, derived phase majflt = 0
- mi: derived phase minflt = 666474, derived phase majflt = 0

### Clean full-scenario comparator (ns_per_op = nanoseconds per operation; judged SEPARATELY by the owner; NO threshold here; never bridged to the window series or Ir)


family clean sefer/mi (full scenario) (clean sefer / mi full-scenario ns_per_op):
  rep1: ratio = 0.884067 (numerator 11.591, denominator 13.111) UNITLESS
  rep2: ratio = 1.239922 (numerator 11.504, denominator 9.278) UNITLESS
  rep3: ratio = 1.275370 (numerator 11.625, denominator 9.115) UNITLESS
  rep4: ratio = 1.252890 (numerator 11.38, denominator 9.083) UNITLESS
  rep5: ratio = 1.116209 (numerator 11.555, denominator 10.352) UNITLESS
  rep6: ratio = 1.254297 (numerator 11.458, denominator 9.135) UNITLESS
  rep7: ratio = 1.253888 (numerator 11.448, denominator 9.13) UNITLESS
  rep8: ratio = 1.260007 (numerator 11.364, denominator 9.019) UNITLESS
  rep9: ratio = 1.243593 (numerator 11.354, denominator 9.13) UNITLESS
  rep10: ratio = 1.267969 (numerator 11.555, denominator 9.113) UNITLESS
  rep11: ratio = 1.134470 (numerator 11.516, denominator 10.151) UNITLESS
  rep12: ratio = 1.246135 (numerator 11.447, denominator 9.186) UNITLESS
  rep13: ratio = 1.235765 (numerator 11.72, denominator 9.484) UNITLESS
  rep14: ratio = 1.204466 (numerator 11.434, denominator 9.493) UNITLESS
  rep15: ratio = 1.236606 (numerator 11.425, denominator 9.239) UNITLESS
  rep16: ratio = 1.285856 (numerator 11.691, denominator 9.092) UNITLESS
  rep17: ratio = 1.264267 (numerator 11.764, denominator 9.305) UNITLESS
  rep18: ratio = 1.257556 (numerator 11.484, denominator 9.132) UNITLESS
  rep19: ratio = 1.234018 (numerator 11.833, denominator 9.589) UNITLESS
  rep20: ratio = 1.207258 (numerator 11.51, denominator 9.534) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.214087
  median of the per-rep paired ratios = 1.244864
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.167991, 1.262001]
  reps outside median ±20% of family clean sefer/mi (full scenario) (window [0.8 x 1.244864, 1.2 x 1.244864] = [0.995891, 1.493837]): rep1 ratio 0.884067
  median with outliers (20 reps) = 1.244864; median without them (19 reps) = 1.246135 (descriptive sensitivity only, NO threshold)

### Route-change accounting (0/20 reps changed; reported, never rejected)

- rep1: route unchanged
- rep2: route unchanged
- rep3: route unchanged
- rep4: route unchanged
- rep5: route unchanged
- rep6: route unchanged
- rep7: route unchanged
- rep8: route unchanged
- rep9: route unchanged
- rep10: route unchanged
- rep11: route unchanged
- rep12: route unchanged
- rep13: route unchanged
- rep14: route unchanged
- rep15: route unchanged
- rep16: route unchanged
- rep17: route unchanged
- rep18: route unchanged
- rep19: route unchanged
- rep20: route unchanged

<!-- END GENERATED P427 RESULTS -->












## 1. Source identity and provenance

The archived run is GitHub Actions run **49086600434** (growmix and grow64
scenario jobs), which succeeded and is packaged verbatim under
`docs/perf/p427/results/` (provenance and per-file SHA-256 inventory in its
README). Two earlier dispatches failed and are recorded for completeness (one host
per job; jobs are never pooled; the identical host-name string in the two
`machine.txt` files proves neither shared use nor distinct hosts):

- run **49083734699**, slot commit `f3b9e5b2c` (branch
  `p427-slot-20261213`, PR 514 head `c72fb2823`) — smoke failed before any
  measurement: multiline `jq` programs with a backslash inside single quotes
  triggered `jq: INVALID_CHARACTER`; fixed in PR commit `c3fc23dc0` by
  dropping the backslash on those lines;
- run **49085531211**, slot commit `e21fa67ea` (branch
  `p427-slot-b-20261213`, PR 514 head `c3fc23dc0`) — smoke required root key
  `phase_diag` but the judge writes the `phase_deltas` object; fixed in PR
  commit `e72f79005`;
- run **49086600434** (success), slot commit
  `45437eb28ba98c43814e63bedd14bbbdeae88877`, branch
  `p427-slot-c-20261213`, PR 514 head `e72f79005`.

The successful run measured the slot commit
`45437eb28ba98c43814e63bedd14bbbdeae88877`, carried on the head of PR 514 at
`e72f79005f5f7f7ca8409bbee4e406082d6d00fd`. The measured source is the slot
commit only. After the run, commit `b6c9ab2ef` applied a reducer-only unit
correction (RSS byte/MiB scaling); it touched no measured code. The CI log of
the Reduce step carries stale unit labels from before that correction; it is
not archived and not a numeric source. Each job ran as one CI job on one
host; the two scenario jobs were never pooled, and whether they ran on the
same or distinct physical hosts is NOT established by the archived data.

## 2. Build and environment identity (both jobs)

The archived `machine.txt` of each job records the same CPU model string and
the same toolchain versions: CPU AMD EPYC 9V74 (80-Core Processor), 4 logical
cores; rustc 1.100.1
(20ddd0171 2026-11-25); Valgrind 3.26.0; THP settings and MemTotal recorded;
exact distro/kernel are unknown — Linux is inferred from the workflow
environment, not provenance-verified. The judge calls the allocators directly
(`SeferAlloc` judge call paths), with **no `#[global_allocator]`**. Two
distinct binaries per scenario job, as the slot source specifies: the clean
timing build (`production internals`) and the diagnostic build
(`production internals bench-internals alloc-decommit` with `WJ_PHASE_DIAG=1`)
carrying the flush-ablation instrumentation.

## 3. What the judge and the ablation actually measure (inferential layer)

The judge makes direct `SeferAlloc` calls through the existing G1 judge call
paths — not application-level or global dispatch — so conclusions support
only the measured judge window on this host and these builds. The ablation
works as follows: in the **ON** arm the buffers' in-window flush calls are
diverted (buffer writes remain inside the timed window) and the diverted
blocks are replayed after the timer stops. Removing the in-window flush cost
is therefore an **upper bound on the gain** that flush removal could give;
the ON arm is **not** a product mode and **not** a zero-work flush — the work
still happens, just outside the window.

## 4. Preregistered decision rule (verbatim from design §6)

> ### Preregistered decision rule (diagnostic window ns, ON/mi ONLY)
>
> The rule applies to the **ON/mi** family only. **OFF/mi is reported as a
> geomean/CI ratio with NO threshold and NO preregistered verdict**
> (it is an observation, not a decision input).
>
> - **lower 95% CI bound > 1.10** (with valid oracles): whole flush removal is
>   **INSUFFICIENT for window parity**;
> - **CI crosses 1.10**, or **routes/RSS materially changed** (any rep
>   tripping the DIRECTION-AGNOSTIC dual RSS rule OFF vs ON
>   (max/min > 1.10 AND |delta| > 64 MiB), or any rep whose OFF/ON route
>   fields — `flush_event_fingerprint`, `flush_events` or a per-class
>   vector — diverge, per the §5.5 route-change accounting): **UNKNOWN**;
> - **upper 95% CI bound ≤ 1.10**: **headroom ONLY — NOT a product win**,
>   because the diverted blocks must be (and are) returned after the window.
>
> `OFF_control/OFF` is a repeatability control (its interval SHOULD cover 1.0;
> no threshold). The whole-scenario clean `sefer/mi` comparison is judged
> SEPARATELY by the owner. Every percentage printed by the tool carries its
> numerator and denominator.

The digest's generated rule phrase is canonical for this report.

## 5. Observations

All figures — the diagnostic-window ON/mi and OFF/mi ratios with their 95%
intervals, the `OFF_control/OFF` repeatability control, route-change and
RSS/fault risk flags, per-scenario verdicts, and the clean whole-scenario
series — are in the generated block above and in the summary CSV. No number
is restated here.

Reading the reducer verdicts: for growmix, removal of flush work from the
window did NOT reach the window-parity boundary of 1.10 under the measured
(asymmetric) diagnostics, and the verdict is not confirmed as robust (see
"Validity limitation" above). For grow64, the RSS rule makes the verdict
UNKNOWN. The preregistered verdict wording in the generated block remains
canonical for the measured data.

For cross-campaign context see `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md`:
its clean whole-scenario series and its one-window Callgrind ratios (those are
**instruction counts, Ir, not time**) come from another campaign, host and
build and are never pooled with the numbers above; no P426 figure is restated
here.

## 6. What is not established

- One window, one host per job, and only 4 logical CPU cores: no
  cross-host or multi-window generalization.
- The window series is a diagnostic build with `bench-internals`
  instrumentation — not production; absolute times include instrumentation
  and only paired ratios are used.
- Buffer writes remain inside the timed window; the ON arm still pays them.
- The outlier repetitions listed per family in the generated block (grow64
  ON/mi and OFF_control/OFF in particular) are unexplained: no cause,
  including host noise, is established by these data, and they are kept in
  every statistic (none was excluded from a verdict).
- `OFF_control/OFF` and the grow64 OFF arm show outliers; repeatability there
  is not established.
- No cause of the overall small-scenario G1 gap is established, and these
  data do not establish whether this ablation closes the small-scenario G1
  gap to mimalloc (#362) or not — the experiment cannot decide that question,
  given the validity limitation above.
- **No conclusion on the allocator default and no specific optimization is
  made or endorsed.**

### Validity limitation, restated for this section (asymmetric sefer vs mi digest cost is unmeasured and inside sefer OFF/ON windows only)

- The sefer-vs-mi digest cost asymmetry is **unmeasured** and sits **inside
  the sefer OFF/ON windows only**: for every marker-body free, sefer arms
  (OFF and ON alike) compute an FNV-1a step over the 8 little-endian size
  bytes — 8 dependent multiply steps
  (`examples/g1_wild_judge/slow_path_diag.rs:600-608`) — and a TLS counter
  increment (`examples/g1_wild_judge/slow_path_diag.rs:608`), reached because
  `flush_ablate_begin` sets `FREE_ORDER_ACTIVE=true` for the sefer arms
  (`examples/g1_wild_judge/slow_path_diag.rs:541`, early return for mi/sys at
  `examples/g1_wild_judge/slow_path_diag.rs:532` and
  `examples/g1_wild_judge/slow_path_diag.rs:534-536`), and every such free
  calls `flush_diag_record_free_size`
  (`examples/g1_wild_judge/scenarios.rs:128`,
  `examples/g1_wild_judge/scenarios.rs:263`); for mi the function only reads
  the flag and returns (`examples/g1_wild_judge/slow_path_diag.rs:597-599`).
- The reducer verdicts printed above **preserve the measured data**
  (growmix INSUFFICIENT, grow64 UNKNOWN) but are **NOT confirmed as robust**;
  these data cannot decide that flush removal is not a parity lever.
- **Clean series unaffected:** the clean full-scenario sefer/mi series runs
  on the clean build with no such diagnostic.
- **ON/OFF and OFF_control/OFF are sefer-sefer comparisons with the same
  diagnostic on both sides**, so the asymmetry does not affect them
  semantically.
- **Callgrind OFF/ON is symmetric sefer-only** (both arms sefer, same
  digest); P427 has no mi Callgrind arm, so no Callgrind sefer/mi comparison
  exists here.
- Only the following explicitly **unmeasured hypothesis** is permitted here:
  the 8 dependent multiplies per free form a dependency chain on the order
  of tens of cycles and could represent a noticeable share in the grow64
  window (about 5.8 ns per free for mi in P427). This has **not** been
  measured, and no numeric estimate of the checksum cost is offered.

## 7. Neutral options for the owner (no choice made here)

1. Repeat the measurement with symmetric diagnostics (same digest on all
   arms and a control without digest), so ON/mi and OFF/mi no longer
   overstate sefer window time.
2. Extend the ablation approach to non-flush free-path costs (other in-window
   components could be diverted the same way).
3. PMU cache/TLB simulation or hardware counters on a capable host for this
   window.
4. Accept this result and move to other scenarios or campaigns.

No option is selected; the default remains unchanged.
