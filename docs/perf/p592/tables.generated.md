<!-- P592 CAND DIGEST TABLES:BEGIN (generated; do not edit by hand) -->

### Counterfactual codegen estimates from published P590 Callgrind counters
(scale 0.125, sefer arms; percentages use the P590 program-total Ir of the same
scenario/arm as denominator; per-free uses the same profile's `Run::free` calls)

| Scenario | `flush_class_internal` calls | C1 saved Ir | C1 Ir/free | C1 % of program total | `free_magazine_full_fast` calls | C2 saved Ir (max) | C2 Ir/free (max) | C2 % of program total (max) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| growmix | 22,504 | 202,536 | 1.1097 (202,536/182,510) | 0.2039% (202,536/99,308,328) | 22,478 | 22,478 | 0.1232 (22,478/182,510) | 0.0227% (22,478/99,308,328) |
| grow64 | 261,111 | 2,349,999 | 1.1206 (2,349,999/2,097,152) | 0.3549% (2,349,999/662,128,571) | 261,110 | 261,110 | 0.1246 (261,110/2,097,152) | 0.0395% (261,110/662,128,571) |

### Scale-1 context (P496 published free_count; C1 Ir spread over scale-1 frees)

(INVALID blend — scale-mismatched, context only. Every ratio below shows
its numerator and denominator explicitly.)

| Scenario | P496 scale-1 free_count | C1 saved Ir | C1 Ir/free over scale-1 frees (num/den) | share of ~6 Ir/free goal (num/den) |
|---|---:|---:|---:|---:|
| growmix | 1,459,665 | 202,536 | 0.1388 (202,536/1,459,665) | 0.0231 (0.1388/6) |
| grow64 | 16,777,216 | 2,349,999 | 0.1401 (2,349,999/16,777,216) | 0.0233 (0.1401/6) |

### Scale-1 verified figures, CORRECTED against the raw profiles archived in docs/perf/p592_callgrind/results/

(Provenance table — these corrected scale-1 figures are NOT used in
any estimate above; the published-only scale-0.125 dataset is the estimate
basis. Raw evidence: the committed archive
docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz
(raw cg-*.out members). Frees denominators are published
counters. C2 calls columns: the corrected total is the SUM of the
incoming edges in the RAW profile member p592-49662576270/
cg-growmix-1-sefer.out (growmix 575 + 143,367 + 18,241 = 162,183:
575 with raw enclosing frame a_dealloc (the uncommitted
annotation incl-growmix-1-sefer.txt lines 1677-1678 shows it inside
dealloc_fast; the annotation is NOT committed, so annotation-derived
statements are not derivable from committed data); 143,367
recorded by the raw profile under the fn=(1718) lane_bank_chance
outline copy at raw line 13086 (the raw profile shows the chain
a_dealloc -> lane_second_chance -> lane_bank_chance ->
free_magazine_full_fast; lane_second_accept appears only in the
uncommitted annotation lines 1788-1789, not derivable from committed
data); 18,241 from
lane_second_chance at raw lines 13174-13175, raw-only, absent from
the uncommitted annotation, omitted by callgrind_annotate's inclusion
threshold. The
partial column is the directly-accounted sum per the uncommitted
annotation (annotation NOT committed)
(growmix 575+143,367=143,942, a partial bound, NOT the total;
grow64 2,095,845+243=2,096,088, where both incoming edges are
recorded in the raw profile member p592-49662576270/cg-grow64-1-sefer.out
(a_dealloc raw lines 15285/15287-15288; lane_bank_chance raw lines
12845/12847-12848) and confirmed by the NOT-committed annotation
incl-grow64-1-sefer.txt lines 1874-1875 and 1985-1986, so the partial sum
equals the corrected total).

| Scenario | C1 calls | C1 saved Ir | C1 Ir/free (num/den) | C2 calls (sum of raw-profile edges) | C2 calls (annotation-derived partial; annotation NOT committed) | C2 saved Ir (max) | C2 Ir/free (max, ceiling, num/den) | frees (published) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| growmix | 181,872 | 1,636,848 | 1.120981 (1,636,848/1,460,193) | 162,183 | 143,942 | 162,183 | 0.111070 (162,183/1,460,193) | 1,460,193 |
| grow64 | 546 | 4,914 | 0.000293 (4,914/16,777,216) | 2,096,088 | 2,096,088 | 2,096,088 | 0.124937 (2,096,088/16,777,216) | 16,777,216 |

### Patch SHA-256

| Patch | SHA-256 |
|---|---|
| `docs/perf/p592/candidates/1-recycled-prefix.patch` | `ecf88298ab4a1de52854c48c729dcf21aeae22e36f2915c3addf38487adc1558` |
| `docs/perf/p592/candidates/2-fullfast-redundant-count.patch` | `eb3a605b587b63ecd57c4afb05928a52a214e8edf096ea8219bbd4901052bca5` |

<!-- P592 CAND DIGEST TABLES:END -->
