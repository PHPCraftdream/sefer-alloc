# p427 raw-artifact intake (task 410b chunk, second pass)

This directory is a **verbatim raw-artifact archive** of the successful p427 slot
run **49086600434** (growmix + grow64 scenario jobs), packaged for the later
digest/report phase. Nothing here is a numeric source beyond the embedded
original bytes; the digest script reads the per-file JSONL records and the
verbatim copies.

## Validity limitation (found after the run)

The diagnostic arms were measured under **asymmetric free-path diagnostics**:
`flush_ablate_begin` (`examples/g1_wild_judge/slow_path_diag.rs:532`) returns
before `FREE_ORDER_ACTIVE=true` for `Arm::Mi | Arm::Sys`
(`examples/g1_wild_judge/slow_path_diag.rs:534-536`) but sets it for sefer OFF
and ON (`examples/g1_wild_judge/slow_path_diag.rs:541`); every marker free
calls `flush_diag_record_free_size`
(`examples/g1_wild_judge/scenarios.rs:128`,
`examples/g1_wild_judge/scenarios.rs:263`), which for sefer computes an
FNV-1a digest over the size (8 dependent multiply steps,
`examples/g1_wild_judge/slow_path_diag.rs:600-608`) and increments a TLS
counter (`examples/g1_wild_judge/slow_path_diag.rs:608`), while mi only reads
the flag and returns (`examples/g1_wild_judge/slow_path_diag.rs:597-599`).
That cost is unmeasured (no quantitative estimate of the checksum cost exists
here) and is included in the sefer OFF/ON `free_window_ns`
but absent from mi, so ON/mi and OFF/mi overstate sefer window time by an
unknown amount. The reducer-printed preregistered verdicts for the measured
data (growmix INSUFFICIENT, grow64 UNKNOWN) stand for the measured data, but
they were measured under asymmetric diagnostics, the verdict is **not
confirmed as robust**, and these data cannot decide that flush removal is not
a parity lever. Callgrind OFF/ON is symmetric (both sefer); P427 has no mi
Callgrind arm. The clean sefer/mi series has no such diagnostic and is
unaffected.

Scope of the limitation: within the diagnostic arms, the ON/OFF and
OFF_control/OFF comparisons are both sefer with the same diagnostic applied,
so the asymmetric flag gating does not change them semantically; however, the
common FNV checksum overhead is present in both sides of those ratios, so any
inference that the clean-window flush share would be no smaller without that
shared overhead is unmeasured reasoning only, not a measurement. As an
allowed, unmeasured hypothesis only: the digest is about 8 dependent
multiplies (order tens of cycles, roughly ~5.8 ns/free of mi budget) and may
matter in grow64; this is conjecture, not data.

## Provenance

One host per job; the jobs are **not pooled**. The identical host-name string
in the two `machine.txt` files proves neither shared use nor distinct hosts;
whether the two jobs ran on the same physical host is not established by the
archived data, and the host string is not reproduced anywhere here.

| Run | Outcome | Branch | Slot commit | PR-514 head | Notes |
|---|---|---|---|---|---|
| 49083734699 | failed (smoke) | `p427-slot-20261213` | `f3b9e5b2c` | `c72fb2823` | smoke failed before any measurement: multiline `jq` programs with a backslash inside single quotes triggered `jq: INVALID_CHARACTER`; fixed by rewriting the `jq` filters without a backslash inside single quotes (`c3fc23dc0`) |
| 49085531211 | failed (smoke) | `p427-slot-b-20261213` | `e21fa67ea` | `c3fc23dc0` | smoke required root key `phase_diag` but the judge writes `phase_deltas`; fixed by correcting the expected root key (`e72f79005`) |
| 49086600434 | **success** (archived here) | `p427-slot-c-20261213` (one-shot) | `45437eb28ba98c43814e63bedd14bbbdeae88877` | `e72f79005f5f7f7ca8409bbee4e406082d6d00fd` | growmix and grow64 measured |

Per-job environment, taken from the archived `machine.txt` of each job
(identical in these fields):

- CPU: AMD EPYC 9V74 80-Core Processor, 4 logical cores
- rustc: 1.100.1 (20ddd0171 2026-11-25)
- Valgrind: 3.26.0
- THP: always / madvise / never; MemTotal 16366632 kB
- Cargo.lock SHA-256 recorded inside `machine.txt`

Gaps in recorded provenance: the archived `machine.txt` files do **not** record
an explicit OS name/version (only THP settings, MemTotal, and the runner host
identifier), so OS identity for this run is not provenance-verified here.

Post-run note: reducer-only correction `b6c9ab2ef` changed RSS byte/MiB scaling
only; it did not touch measured code. The CI-side `reduce.txt` present in the
job artifact directories has stale units from before that correction, is **not**
a numeric source, and is deliberately **not** packaged here. Neither the CI log of the Reduce step nor any local re-reduction output is
used anywhere in this chunk.

## Storage layout

Per scenario (`growmix/`, `grow64/`):

- **Verbatim small evidence** (exact original bytes):
  4 `judge_*.json`, `machine.txt`, `bin.sha256`, `win_order.txt`,
  `diag_order.txt`, 4 `callgrind_*.out`, 4 `smoke_diag_*.json`.
- **gzip JSONL packages**, one JSON object per line:
  `{"source": <original basename>, "sha256": <hex of original bytes>, "content_b64": <base64 of original bytes>}`
  - `<scenario>_rec_win.jsonl.gz` — 80 `rec_win_*.json` (20 reps x 4 arms incl. control)
  - `<scenario>_rec_clean.jsonl.gz` — 40 `rec_clean_*.json`
  - `<scenario>_raw.jsonl.gz` — all `raw_*.txt` incl. `raw_smoke_*`
  - `<scenario>_valgrind.jsonl.gz` — 4 `valgrind_*.log`
- `manifest.sha256` — compact text, one line per incorporated original:
  `<sha256>  <byte size>  <source>` (plus `  (packaged in <pack>)` for pack
  contents), with a `#`-comment header carrying run / slot_commit /
  base_pr514_head. There is no JSON manifest; per-file `.sha256` sidecars were
  removed because the manifest carries the SHA-256 and byte size of every
  original.
- **Executable binaries are NOT archived.** `vj-clean.<scenario>.gz`,
  `vj-diag.<scenario>.gz` and all binary sidecars were removed in the second
  pass. Binary identity is carried ONLY by `bin.sha256` (exactly two lines,
  clean and diag, 64-hex SHA-256; the two hashes within a job are distinct).
  The binaries are reproducible from the slot commit recorded in
  `manifest.sha256`. Their clean and diag hashes **differ between the two
  jobs**; no cause for that difference is proven or claimed here.

No `tar.gz` is used anywhere. Every original file incorporated — verbatim copy
or inside a compressed container — has its **uncompressed** SHA-256 and byte
size recorded in `manifest.sha256`.

## Verification

The digest (`docs/perf/p427/p427_results_digest.py`) validates, before any
figure is produced: every `manifest.sha256` line's SHA-256 **and byte size**
against the actual data (stored verbatim files on disk, pack entries decoded
from the packs, and the pack containers themselves); exact pack entry sets and
counts (80 win / 40 clean / 130 raw / 4 valgrind per scenario); gzip stream
validity; exactly the two scenario directories; `diag_order.txt` /
`win_order.txt` rotation; and `bin.sha256` binary identity (exactly two lines,
two DISTINCT 64-hex hashes per job). The two scenario jobs are kept isolated:
no record mixes files across `growmix`/`grow64`.

## Privacy findings

- `machine.txt` (both jobs) contains a CI runner host identifier. Exact copy
  retained verbatim; the string is not reproduced in this README, and no
  same-host or distinct-host claim is made from it.
- `callgrind_*.out` embed generic absolute CI build paths under the runner
  account's home directory on the GitHub-hosted runner. These are inside
  original artifacts and are preserved byte-exact as required; the strings
  are not reproduced in this README. No user names or machine paths were
  added to any newly authored file.

## File inventory and hashes (stored containers/copies)

SHA-256 of every file stored under `docs/perf/p427/results/`. The full
per-original inventory (original bytes) lives in each scenario's
`manifest.sha256`.
### growmix/

```
778655f9fced6f4d94d8819fb339cdd01835554a4a98ca1233141012ac334226  bin.sha256  (199 bytes)
7ca1656203df40f193e82c72e4b316868ec25e7158442327b5e1913b04f354bb  callgrind_growmix_sefer_off_rep1.out  (10393 bytes)
86db353be551da0a5067b52f112b9fcd0cd213b7a51c887bc6de82810f0ad53c  callgrind_growmix_sefer_off_rep2.out  (10393 bytes)
40e0f4109c6a8142accafe4453429ee3502f281ead5f10999416a582b6e6b890  callgrind_growmix_sefer_on_rep1.out  (10183 bytes)
474690e4522a307ed2b36b68184fffaf6c206a052808d5037b5897d1f0581c09  callgrind_growmix_sefer_on_rep2.out  (10183 bytes)
8244882ec761eada47d1944346ebdb003ae3dcb0571a7ed5287a0589931bd238  diag_order.txt  (23 bytes)
2ae8ddbb016e2e766538abbd0ab197abfb76b847ed7bd447d57bb1d521589795  growmix_raw.jsonl.gz  (74877 bytes)
ae18b651e215ddb90622ed2cad01ae2606ff85c11203aa98ac18591e41bb2083  growmix_rec_clean.jsonl.gz  (7008 bytes)
66fb7c3fd51d947f29b823ef81916251ed86202970eeb1f7e6fbd5a0ff730834  growmix_rec_win.jsonl.gz  (55702 bytes)
386d478fa45da2ba1005d80fa22cd9726de6ae564aa132ccf7b68de1850ff763  growmix_valgrind.jsonl.gz  (898 bytes)
0b4e5bdf3aa079c7255e332afa9ec9f0e8ecd82f80b5cb595658543db9489b11  judge_growmix_sefer_off_rep1.json  (5759 bytes)
822100523c4b30c55669d518b5d624cb5bb14731d55fb9b5cde7e142571d560d  judge_growmix_sefer_off_rep2.json  (5760 bytes)
8444d3b6330f222ae96c4622671d29f378a4a03046f52e291a8cf15bd8a96630  judge_growmix_sefer_on_rep1.json  (5687 bytes)
71648b8a11b996ebc22b1ecd79913ca8fd2445daa4b5a6067285e3e78a476b98  judge_growmix_sefer_on_rep2.json  (5687 bytes)
bd149ca2d1eb318b3db65a8287695642f36bb05a7e5ce8a61c76a05af3434abc  machine.txt  (434 bytes)
49191ee5775c586be0e1f36f0a4368c75b3190f1dc33b1b437d3d9cb7b2e6d00  manifest.sha256  (38996 bytes)
f98a458b1b8359fb92522a21bfca783759a6f7a51dd92c64afc3bad638e12276  smoke_diag_mi.json  (4537 bytes)
fbf308531c958e1a57629e897b69a47d6a551275cf17dea5f397b343c4d80549  smoke_diag_sefer_off.json  (5841 bytes)
2625e2e084caaaa91bbf5503a904bc5594ec5e020407703e86016ce2eec9ccff  smoke_diag_sefer_off_control.json  (5852 bytes)
976be1bf4bf17393cf6b5b13e93f9d4864a12415086d7bac6b32a089dabd9792  smoke_diag_sefer_on.json  (5743 bytes)
aa55eee80f3a15db4601fff6cc122829c913e1f26f9c8a095a5673fa9b91d7dd  win_order.txt  (251 bytes)
```

### grow64/

```
14af50d71fb9500d72ce9631954c665e3220c86e49cf41b49da7e91c2f0fbe76  bin.sha256  (197 bytes)
5c65536ee11e60184131b264948c4e74ab52a2ca114093a91ed32fba596fdcdc  callgrind_grow64_sefer_off_rep1.out  (12487 bytes)
f770d4ee303cb6eaa090d1d9a6bfa8c08ddefb2bb71dd19a5c7577ef47108cb6  callgrind_grow64_sefer_off_rep2.out  (12487 bytes)
45b7fdcbe517acf5ae94db2dd053110cde7a1516b6bbad3952baab9f1b55b5a7  callgrind_grow64_sefer_on_rep1.out  (8748 bytes)
09d4a0e68d9518311f7db7d5f943e487fb3989e147bfa95627de971d68b81c75  callgrind_grow64_sefer_on_rep2.out  (8748 bytes)
8244882ec761eada47d1944346ebdb003ae3dcb0571a7ed5287a0589931bd238  diag_order.txt  (23 bytes)
24da143519a95d9d65db23f47ad94089fc2982bf5d66741fbe67a23cf0abdfd6  grow64_raw.jsonl.gz  (56812 bytes)
00a8e58f1a4742b0d7bbb3d697c8d4792dffc541b8ba728103ea875e0f893cfd  grow64_rec_clean.jsonl.gz  (7742 bytes)
1835306e9607dcbb083fd10e792f950dc9d7328064ab91b1ef3734bdeec625ea  grow64_rec_win.jsonl.gz  (40030 bytes)
d5ef426ed81b379ffe88eb5e0151050a03d67bf37ee906eaa40ed50576d3c7df  grow64_valgrind.jsonl.gz  (856 bytes)
4fc620ac1e3be5735e19e3a6def1a2e4f8694ae84774f6fb0a224baacc11ae5e  judge_grow64_sefer_off_rep1.json  (5593 bytes)
951a735b765cf49504346947d20eda380609d67cb67f7338a571aac00cd7ec22  judge_grow64_sefer_off_rep2.json  (5593 bytes)
a4688122dc3b2d0bd71226ad7de98e157c805cccc8aafdfb62cacae104e96633  judge_grow64_sefer_on_rep1.json  (5579 bytes)
4f0b7630d55bf83c98aed2c3eaaef4580f24deff79427c8469770b53821c6697  judge_grow64_sefer_on_rep2.json  (5579 bytes)
016531ab691c88fe0a093f18e0366732f6a53229f32e233e409d804d74ee4391  machine.txt  (432 bytes)
4c4245e3ecff5f36f3a66f6b83cfcf54e8b82e793b7e8610c5c5c14c5b2efc1e  manifest.sha256  (38479 bytes)
467f99e809820e14b36c3679e51e84618ab72f0b3f7feac69ece627887a7ff14  smoke_diag_mi.json  (4559 bytes)
fe6e3f82118c64231705993e98d241fb8c66c3a4abe7363510f04f184e655266  smoke_diag_sefer_off.json  (5606 bytes)
3ddee31c916dff0c4072d070f53b5850060cdfb7baae4cd5143b3c83ba8980de  smoke_diag_sefer_off_control.json  (5612 bytes)
5a72f04d426e5dd315e33ffb8d69087f39b13dddfe05d027d7692748fdb435a9  smoke_diag_sefer_on.json  (5589 bytes)
aa55eee80f3a15db4601fff6cc122829c913e1f26f9c8a095a5673fa9b91d7dd  win_order.txt  (251 bytes)
```
