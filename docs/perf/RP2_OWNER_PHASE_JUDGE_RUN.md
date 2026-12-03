# RP2 owner-phase paired judge — CI run note (measurement recipe only)

Exact parent-CI recipe for a measurement branch. The first runs from this recipe, with their numbers and reading, are in `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`; this note is the recipe only. NO driver script: the bash loop below IS the orchestration command, pasted verbatim into the workflow slot described below. Only shipped script: reducer `scripts/rp2_owner_phase_report.mjs` (covered by `tests/rp2_owner_phase_report.test.mjs`, reducer only). Carrier: **replace the contents of the existing `.github/workflows/g1-leafpool-paired.yml` slot on the measurement branch only** — keep that filename and its `workflow_dispatch` trigger, put this recipe's steps (Linux machine-record + build + rotated paired loop + raw-artifact upload) in place of the leafpool steps, and dispatch the workflow using that measurement branch's ref; **do not merge those workflow contents** — the file name already exists on `main` (that is why the dispatch API can find it); only the RP2 replacement contents live on the measurement branch and never reach `main`. The rotated paired-subprocess loop fits this slot better than `g1-wild-judge.yml` (one process per cell/arm/rep, artifacts kept).

Build: `examples/rp2_owner_phase_judge.rs` ships in THREE configurations, each built into its own SEPARATE `CARGO_TARGET_DIR` (replace the leafpool build step; mimalloc is a dev-dependency, no extra feature): **clean** — `--features production`, NO cfg, the no-counter timing arm (wall-clock only, no oracle/counter fields); **oracle** — `--features production,internals,bench-internals` plus `RUSTFLAGS='--cfg r19_sidecar_summary_oracle'`, the same sefer allocator with the sidecar-summary oracle fields that PROVE the owner phase actually activated; **mimalloc** — `--features production` plus `RUSTFLAGS='--cfg rp2_mimalloc'`, the reference arm:

```bash
mkdir -p target/rp2/bin
CARGO_TARGET_DIR=target/rp2-clean \
  cargo build --release --example rp2_owner_phase_judge --features production
cp target/rp2-clean/release/examples/rp2_owner_phase_judge target/rp2/bin/rp2-clean
CARGO_TARGET_DIR=target/rp2-sefer RUSTFLAGS='--cfg r19_sidecar_summary_oracle' \
  cargo build --release --example rp2_owner_phase_judge --features production,internals,bench-internals
cp target/rp2-sefer/release/examples/rp2_owner_phase_judge target/rp2/bin/rp2-sefer
CARGO_TARGET_DIR=target/rp2-mi RUSTFLAGS='--cfg rp2_mimalloc' \
  cargo build --release --example rp2_owner_phase_judge --features production
cp target/rp2-mi/release/examples/rp2_owner_phase_judge target/rp2/bin/rp2-mi
sha256sum target/rp2/bin/* | tee target/rp2/bin.sha256
```

Cells/pairing/rotation: per MODE archive, 4 launch cells (shapes) × 3 arms (clean / oracle / mimalloc) × 9 paired reps = **108 processes**; BOTH modes run → 4 shapes × 3 arms × 2 modes × 9 reps = **216 processes** total (4 × 3 × 9 = 108 bare minimum per archive; 9 reps → G1-style df 8 t-CI). **The timing mode is part of the cell identity: each record's `cell_id` is literally `<mode>_S<s>_B<bs>` (e.g. `total_S4_B64` / `tail_S4_B64`), and `MODE=total` and `MODE=tail` produce two DISTINCT archives (separate raw JSONL files, separate reducer output dirs) — never one mixed file; the reducer rejects mixed-mode input and validates the mode-prefixed cell identity exactly.** Cells EXACTLY match the reducer's shape contract (S is NEVER a thread count). Launch order ROTATED per (cell, rep) across the THREE arms; ONE unique seed per rep shared by all arms (the reducer asserts seed/checksum pairing per (cell, rep)). `set -euo pipefail` hard-fails on: nonzero binary exit (judge fails to stderr, exit 2), any output other than EXACTLY ONE valid JSON object (`wrap` rejects broken JSON and 0/2+ lines), or record count ≠ launch count.

```bash
set -euo pipefail
# stdin: one raw judge record; argv: rep launch_order cell_id.
# Validates the record is exactly one JSON object, injects the driver wrapper
# fields, prints one compact JSON line. Any problem exits nonzero, which
# aborts the whole step (set -e + pipefail).
wrap() {
  node -e '
    const [rep, order, cell] = process.argv.slice(1);
    let d = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (c) => { d += c; });
    process.stdin.on("end", () => {
      const lines = d.split("\n").filter((l) => l.trim().length > 0);
      if (lines.length !== 1) {
        console.error(`rp2 runner: expected exactly one JSON record, got ${lines.length}`);
        process.exit(3);
      }
      let r;
      try { r = JSON.parse(lines[0]); } catch (e) {
        console.error(`rp2 runner: invalid JSON: ${e.message}`);
        process.exit(3);
      }
      // u64 identity: seed/checksums are quoted decimal strings because JS
      // Number rounds integers above 2^53. Assert the string type and pass
      // the values through UNCHANGED while adding wrapper fields.
      for (const f of ["seed", "input_checksum", "output_checksum"]) {
        if (typeof r[f] !== "string") {
          console.error(`rp2 runner: ${f} must be a decimal string (u64 identity), got ${typeof r[f]}`);
          process.exit(3);
        }
      }
      r.rep = Number(rep); r.launch_order = Number(order); r.cell_id = cell;
      process.stdout.write(JSON.stringify(r) + "\n");
    });
  ' "$1" "$2" "$3"
}

shapes=("4 64" "16 64" "64 64" "16 1024")
# Timing mode argv[4]: `total` (headline; ONE Instant pair around the owner
# loop; owner_phase_max_ns / owner_phase_p99_ns are JSON null) or `tail`
# (per-call timers; owner_phase_total_ns is the SUM of per-call ns and
# INCLUDES tens of ns/call of timer overhead). ONE mode per archive.
run_mode() {
  local mode=$1 out=$2 order=0 rep seed s bs cell rec got arms rot bin
  : > "$out"; local B=target/rp2/bin
  for rep in 1 2 3 4 5 6 7 8 9; do
    seed=$(( 0x5EED0000 + rep ))   # unique per rep, paired across arms
    for si in 0 1 2 3; do
      read -r s bs <<< "${shapes[$si]}"; cell="${mode}_S${s}_B${bs}"   # cell identity includes the timing mode
      local rot=$(( (rep + si) % 3 ))
      case "$rot" in
        0) arms=(clean oracle mimalloc) ;;
        1) arms=(oracle mimalloc clean) ;;
        2) arms=(mimalloc clean oracle) ;;
      esac
      for arm in "${arms[@]}"; do
        case "$arm" in clean) bin=$B/rp2-clean ;; oracle) bin=$B/rp2-sefer ;; mimalloc) bin=$B/rp2-mi ;; esac
        rec=$("$bin" "$s" "$bs" "$seed" "$mode")
        printf '%s' "$rec" | wrap "$rep" "$order" "$cell" >> "$out"
        order=$((order + 1))
      done
    done
    echo "rep $rep done ($mode): $order launches, seed $seed"
  done
  got=$(grep -c . "$out")
  echo "rp2 stats: mode=$mode launches=$order records=$got seeds=9 cells=4 shapes arms=3 reps=9"
  test "$got" -eq "$order"
}

# Two SEPARATE archives — distinct raw paths, 108 launches each (216 total).
run_mode total target/rp2/raw-total.jsonl
run_mode tail  target/rp2/raw-tail.jsonl
```

Wrapper fields `rep`, `launch_order`, `cell_id` are REQUIRED by the reducer; **`mode` (the judge's own argv[4] echo) is part of the record/cell identity — the reducer requires `cell_id` to be EXACTLY `<mode>_S<s>_B<bs>` (`total_S4_B64` / `tail_S4_B64`) — and must match the archive's declared mode.** Binaries emit `arm`, `mode` (argv[4] echo: `total` = headline timing, ONE `Instant` pair around the owner loop, `owner_phase_max_ns`/`owner_phase_p99_ns` JSON null; `tail` = per-call timers, `owner_phase_total_ns` is the SUM of per-call ns and INCLUDES tens of ns per call of timer overhead), `seed`, `S`, `block_size`, timings, checksums, parent `b4_u31_*` stats (owner-phase-end snapshot) and oracle fields (oracle arm only — the clean and mimalloc arms emit the same Sefer-only counter/oracle keys as JSON null (keys present, observations unavailable)) plus `minflt_fill` / `minflt_wave` / `minflt_owner` (minor page faults per phase from Linux `getrusage(RUSAGE_SELF)`, reported by EVERY arm so first-touch faults in the fill and re-faults of released segments in the owner phase can be compared across allocators; JSON null off Linux, where only wall-clock time exists); `seed`, `input_checksum`, `output_checksum` are QUOTED decimal JSON strings — JS `Number` rounds integers above 2^53, so exact u64 identity is preserved only as strings; the `wrap` step asserts `typeof r.seed === "string"`, `typeof r.input_checksum === "string"`, and `typeof r.output_checksum === "string"` and keeps them unchanged while adding the wrapper fields / `JSON.stringify` (parsing them as numeric values is NOT preserved — they are never Number-converted anywhere). The reducer validates these as canonical decimal strings (`^(0|[1-9][0-9]*)$`) and compares them exactly as strings within records and across paired arms. The reducer re-validates every record, that `full_cycle_ns` covers the WHOLE cycle (fill + wave + owner re-allocation — distinct from the RP-2 report's section-A "owner phase only" metric), and cross-arm seed + input-checksum equality per pair. Windows gives wall-clock time only (this is a Linux CI recipe).

No-CI Callgrind: reasoned NO-GO for the existing judge — per-shape deterministic Ir is NOT feasible: repo Ir numbers go through iai-callgrind on small fixed deterministic kernels, while the judge times with `std::time::Instant`, runs up to ~3.7M blocks, sorts percentile arrays, and snapshots counters with no cfg/instrumentation hook; under callgrind the timing machinery, sort, and harness bookkeeping enter Ir, and `--toggle-collect` cannot help. Open extension: a compile-time-gated fixed-small-N repeat kernel (new cfg/example, one deterministic phase per process, no `Instant`, no sort) could give feasible per-shape Ir. Until then wall-clock only; NO callgrind numbers are claimable for it.

Reduce + upload (mirrors the leafpool upload; keep `actions/upload-artifact@v6`). The reducer runs SEPARATELY on each mode archive with the matching expected mode (`--mode total|tail`), into DISTINCT output dirs — headline paired-ratio tables (clean sefer over mimalloc, on `owner_phase_total_ns`, `wave_ns` and `full_cycle_ns`) come only from the total archive (`--mode total`); the tail archive produces arm upper medians (total/mean/max/p99) with NO paired ratio; per-call tail metrics include tens of ns/call of timer overhead by construction:

```bash
node scripts/rp2_owner_phase_report.mjs --input target/rp2/raw-total.jsonl --out target/rp2/report-total --mode total
node scripts/rp2_owner_phase_report.mjs --input target/rp2/raw-tail.jsonl  --out target/rp2/report-tail  --mode tail
```

```yaml
- name: Upload the raw evidence
  uses: actions/upload-artifact@v6
  with:
    name: rp2-owner-phase-paired-raw
    path: |
      target/rp2/raw-total.jsonl
      target/rp2/raw-tail.jsonl
      target/rp2/report-total/
      target/rp2/report-tail/
      target/rp2/bin.sha256
    if-no-files-found: error
```

Numbers and verdicts live in the reports built from this recipe's output (first: `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`), never in this note.

Observer limit: the judge's shipped observers expose only the aggregate `b4_u31_*` counters — an EXACT per-segment disposition (pooled / released / kept) and a discovery hit/miss split are UNAVAILABLE with the current observers and remain OPEN/UNMEASURED for this protocol; any such numbers can only come from separately instrumented scratch probes, never from this recipe's output.
