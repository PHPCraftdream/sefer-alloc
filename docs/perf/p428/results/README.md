# p428 raw-artifact intake (task #431 chunk 1)

This directory is a **verbatim raw-artifact archive** of slot run **49182093981**
(growmix + grow64 scenario jobs), packaged per the P427 intake policy
(`docs/perf/p427/results/README.md`) for the later digest/report phase. Nothing
here is a numeric source beyond the embedded original bytes. All reduction of
this data is **offline**, performed by the committed reducer on these committed
raw artifacts; no CI-side reduction output is used or packaged.

## Run history

| Run | Outcome | Notes |
|---|---|---|
| 49180968703 | failed (Callgrind) | `apt-get` had no `sudo` on the hosted runner, so the Callgrind step failed and the artifact-upload step never ran (it had no `if: always()`); **no data was produced**. Fixed by PR 527, merge commit `c26920992`: the install step uses `sudo`, the upload step gained `if: always()`, and the matrix got `fail-fast: false`. |
| 49182093981 | all steps ran; Reduce rc2 | All measurement steps completed and all artifacts were produced. The Reduce step failed (`rc2`) because the then-current reducer applied the 100 us (100,000 ns) split-sum tolerance (reducer constant `SPLIT_TOL_NS=100_000`) to Callgrind timing records, which do not satisfy it. This is a tolerance-policy failure, **not** a data failure. P528 merge `1259c9665` corrected the reducer to apply a relative 1%-of-window tolerance to Callgrind records only, and the fix was recorded **before** any offline reduction. |

Reduction status: every number derived from this archive comes from the
corrected, committed reducer applied offline to the committed raw data below.
Slot run 49182093981's own Reduce step failed on the tolerance rule, not on
the data; the archived raw records are complete and were never reduced in CI.

## Provenance

- Run: 49182093981; slot commit
  `11afda263e62fec423c321baa439502cd996988d`; base `main`
  `c2692099235a472a11ca536d1a1c9426fffb1230`.
- Environment: hosted GitHub runner, `ubuntu-latest`. The per-scenario
  `machine.txt` proves only a Linux `x86_64` Azure-kernel string and 4
  logical cores per job; CPU vendor/model is not recorded. One host per
  scenario job; the two scenario jobs are **not pooled**. The identical
  host-name string in the two `machine.txt` files proves neither shared use
  nor distinct hosts.
- CPU details per scenario are exactly what each scenario's `machine.txt`
  contains — nothing more was recorded — and that file is archived verbatim
  below. The runner host identifier is **not** reproduced anywhere in this
  README, and no machine-local path is reproduced in any newly authored file
  here.

## Storage layout

Per scenario (`growmix/`, `grow64/`):

- **Verbatim small evidence** (exact original bytes, original basenames):
  4 `judge_*.json`, 4 `callgrind_*.out`, 2 `smoke_*.json`
  (`smoke_f0_mi.json`, `smoke_f0_sefer_off.json`), `machine.txt`,
  `bin.sha256`, and the five order files `f0_win_order.txt`,
  `f1_win_order.txt`, `clean_order.txt`, `callgrind_order.txt`,
  `diag_order.txt` — 17 files per scenario.
- **gzip JSONL packages**, one JSON object per line:
  `{"source": <original basename>, "sha256": <hex of original bytes>, "content_b64": <base64 of original bytes>}`
  - `<scenario>_rec_win.jsonl.gz` — **160** `rec_win_*.json` entries
    (8 arms x 20 reps: f0/f1 x mi / sefer_off / sefer_off_control / sefer_on)
  - `<scenario>_rec_clean.jsonl.gz` — **40** `rec_clean_*.json`
    (mi + sefer x 20 reps)
- `manifest.sha256` — compact text, one line per incorporated original:
  `<sha256>  <byte size>  <source>` (plus `  (packaged in <pack>)` for pack
  contents), with a `#`-comment header carrying run / slot_commit /
  base_main. There is no JSON manifest; per-file `.sha256` sidecars were not
  created because the manifest carries the SHA-256 and byte size of every
  original, **including the byte size and hash of the two pack containers
  themselves**.
- **Executable binaries are NOT archived.** `bin.sha256` is retained verbatim
  (exactly two lines, clean and diag, 64-hex SHA-256 of the
  `g1_wild_judge` binaries; the two hashes within a job are distinct). The
  binaries are reproducible from the slot commit recorded in
  `manifest.sha256`.

No `tar.gz` is used anywhere. Every original file incorporated — verbatim copy
or inside a compressed container — has its **uncompressed** SHA-256 and byte
size recorded in `manifest.sha256`. Total incorporated originals: 217 per
scenario (17 verbatim + 160 win + 40 clean); 20 stored files per scenario
(17 verbatim + 2 packs + manifest).

## Verification performed at intake

Before being written here, the packaging was validated by an independent
read-back pass that:

- re-verified every `manifest.sha256` line's SHA-256 **and byte size** against
  the actual data: verbatim files on disk, each pack entry decoded from
  `content_b64`, and the pack containers themselves;
- confirmed exact pack entry counts (160 win / 40 clean per scenario) and gzip
  stream validity;
- confirmed each record's `sha256` matches the base64-decoded content and the
  manifest line for that source;
- failed closed on any unexpected source file (the full 434-file source
  listing matched the expected pattern inventory exactly, with no extras and
  no missing files).

All checks passed; no discrepancy was found.

## Privacy caveat

- `machine.txt` (both jobs) contains a CI runner host identifier. Exact copy
  retained verbatim; the string is not reproduced in this README, and no
  same-host or distinct-host claim is made from it.
- `callgrind_*.out` embed generic absolute CI build paths under the hosted
  runner's home directory (`/home/runner/...`). **This is the noted exception
  allowed for original raw files containing paths**: these strings are inside
  original artifacts and are preserved byte-exact as required; they are not
  reproduced in this README. No user names or machine paths were added to any
  newly authored file here.
- `bin.sha256` records repo-relative target paths only (`target-clean/...`,
  `target-diag/...`); no host-specific paths.

## File inventory (stored containers/copies)

SHA-256 of every file stored under `docs/perf/p428/results/`. The full
per-original inventory (original bytes) lives in each scenario's
`manifest.sha256`.

### growmix/

```
9fdef9bebff613ce7f390bdea11a8770b67da8fe0256de56b5243e913d704a1f  bin.sha256  (219 bytes)
edc37847594ab6fe35106b069fd51cc8612f38c58d541982a839ae2ecd2d7c77  callgrind_growmix_sefer_off_rep1.out  (10630 bytes)
bf9fd81413ffd12ebf1e2567f0d4507f5e2774bc13fbe7a4bcf7c395287928c7  callgrind_growmix_sefer_off_rep2.out  (10630 bytes)
bd7412f5cb4aba9aea3f47eaf27d0afac624072449e48674aa98f022f4638c0b  callgrind_growmix_sefer_on_rep1.out  (10420 bytes)
3a17e813fafdf66efe79b352180a3992d8175f7da65182a276d5a61f9e74e35a  callgrind_growmix_sefer_on_rep2.out  (10420 bytes)
49017e11c43984a8559095eaaace9e2b64a8d1aa8a9d51fa589d09500b6646bd  callgrind_order.txt  (42 bytes)
208d0f7b0aae81f85bc56acbdc32af303ac1f5ed4955f433f296ca95e927faad  clean_order.txt  (231 bytes)
19e8867448c81331818c404b6273a5567ebd7af92868d9cdb13df22f5d3b178f  diag_order.txt  (61 bytes)
028df2724f640f17b1ead590ba8dd0ad33ce9097ec65142dde6a695d3a67ef24  f0_win_order.txt  (1091 bytes)
f3c46ba29d8e995d69ffd47cdc0576ebe0ed3e60913ac8f3cdea2046c304a778  f1_win_order.txt  (1091 bytes)
d0312e964c14a02b2c624f4c886b8f2a273668b073336d9108dccec446787691  growmix_rec_clean.jsonl.gz  (7075 bytes)
f2c2e24ebef275c45138b6bbf72a1926234ea60eb7db86437d393a4b09f0e7d0  growmix_rec_win.jsonl.gz  (128865 bytes)
0b2e1deeda1c8b609f1934c909d674e461e320f0a2adf56ae9cc20db80ac6117  judge_growmix_sefer_off_rep1.json  (6486 bytes)
38bac09d7d20ad653e16e6441b7e8880425a84958347697d435e89fa49737155  judge_growmix_sefer_off_rep2.json  (6486 bytes)
a2c8f47f014922159ee481b803058eba7690f2ebe4d349217e3b0c0c7179ec35  judge_growmix_sefer_on_rep1.json  (6422 bytes)
9291f886029e2f7d0108dbb70255e223ab5ad4140ee38feb1b4c3bdbb3435b68  judge_growmix_sefer_on_rep2.json  (6423 bytes)
3b58dbc5ecd1ec44f78ba59dec7aa199d6b7153d29421cbf00b9f60e83c65e19  machine.txt  (108 bytes)
470493339826edaafeeda42637f12aa0b72b79b378bbbc47d5408529180a744f  manifest.sha256  (31359 bytes)
335e86599b7903e040c020f7f16bc4492a9b6e8a517d901418defb3f482e4264  smoke_f0_mi.json  (5159 bytes)
5e69c2c28c5f8464e0b4ecd7244a0c935d1a8411093ae4b73c140c5135a68667  smoke_f0_sefer_off.json  (6589 bytes)
```

### grow64/

```
864f1d46d878bcd2958cbc116faf5a63e384a73229eb3fcc8594fad1744eb901  bin.sha256  (219 bytes)
66a3188952dcd6c1e58d390e7c660298005d08d67bb4d81ce6065f1d82356310  callgrind_grow64_sefer_off_rep1.out  (13194 bytes)
59ecf7c95aad4b9b884478704351ebb60b89833e96eda36d32e36e7c55f45d28  callgrind_grow64_sefer_off_rep2.out  (13194 bytes)
c0b0638874af7d9559a484acc98d54ad78c8ee6962cd97f067efb1699cfce3b0  callgrind_grow64_sefer_on_rep1.out  (9963 bytes)
6b4a1ac036c8cc5bd61624bc117a303ac78375fef634170cb4283af3b973cdaf  callgrind_grow64_sefer_on_rep2.out  (9963 bytes)
49017e11c43984a8559095eaaace9e2b64a8d1aa8a9d51fa589d09500b6646bd  callgrind_order.txt  (42 bytes)
208d0f7b0aae81f85bc56acbdc32af303ac1f5ed4955f433f296ca95e927faad  clean_order.txt  (231 bytes)
19e8867448c81331818c404b6273a5567ebd7af92868d9cdb13df22f5d3b178f  diag_order.txt  (61 bytes)
028df2724f640f17b1ead590ba8dd0ad33ce9097ec65142dde6a695d3a67ef24  f0_win_order.txt  (1091 bytes)
f3c46ba29d8e995d69ffd47cdc0576ebe0ed3e60913ac8f3cdea2046c304a778  f1_win_order.txt  (1091 bytes)
70234a00be525cce53626f8631ef179cf352de18f0146d2e2aa375b5ee4e67fe  grow64_rec_clean.jsonl.gz  (7270 bytes)
ce86ac57f4cf3cfd10f464530f4d9069c184bcf710ee565ff23834adcbf48740  grow64_rec_win.jsonl.gz  (90631 bytes)
6a16081c5911eb28683ee2034640d7ca7c5ca00da111f7524b9434fc428b999b  judge_grow64_sefer_off_rep1.json  (6316 bytes)
e4852ce5f48ebe1f9c3e1cc732b3545f21429fbe8d3fc54b573592e69f131fc0  judge_grow64_sefer_off_rep2.json  (6316 bytes)
a1c121e17dfeff496ef42b810eee12aff3bae4eecc9d979e5d627df9d4e199f3  judge_grow64_sefer_on_rep1.json  (6307 bytes)
071b7b6101b056965348707eac843eaa22c40334ec13330aa44c6aa359a614bb  judge_grow64_sefer_on_rep2.json  (6309 bytes)
3b58dbc5ecd1ec44f78ba59dec7aa199d6b7153d29421cbf00b9f60e83c65e19  machine.txt  (108 bytes)
162f496bd4d9208c2f740cdfae0dc54047b6ada78382d3a3f697b5d5f136b28f  manifest.sha256  (30945 bytes)
263f715e7aee983d140d0b7e4345d8f7f4dc729a4fa6f166fd089bb3d41751a5  smoke_f0_mi.json  (5181 bytes)
8c8ef50f0cb3241063f9ceb29ddfc76c64c1d9c88258562ce9514b1ca57cf2d1  smoke_f0_sefer_off.json  (6338 bytes)
```
