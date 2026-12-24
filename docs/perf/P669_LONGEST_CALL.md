# P669 — the longest single call, before and after the work limits (task #611)

**Verdict: GO, shipped.** On every machine the median longest call of either Sefer build
is at most 1.2 ms now. Before, one call took up to 47 ms (`production`, `large`, Linux) or
33 ms (`remote-64`, Windows); mimalloc's longest is 3–6 ms on Linux and 40–71 ms on Windows
in `large`, and 0.4 ms at most in `remote-64`, where Sefer stays behind it. The sum of all
timed calls did not grow beyond the difference between machines.

Entry point: the program's `#[global_allocator]` (`SeferAlloc`, `MiMalloc`), as users
install it. The changes are in the owner's allocation path, which this layer calls.

| Scenario | What is timed |
|---|---|
| `large` | 6 rounds of 128 blocks of 6 MiB, all freed, a pause of 9 s, then 2,000 pairs of `alloc` and `dealloc`, each call alone |
| `pool` | the same with 400 MiB of 1 KiB blocks, then 10 rounds of 20,000 blocks |
| `remote-S` | other threads free every block of `S` segments (64 B blocks), then the owner allocates as many; each allocation alone (`rp2_owner_phase_judge`, tail mode) |

Three states of the source: `before` (`d45b5a5ef`), one miss stops at the first segment
with a useful block (`20f75fb78`), and a decay that releases at most about 16 MiB per call,
also when the density gate opens or closes the shared regions (`eb0c358e2`). The commits in
the raw files are these plus the workflow file of the run.
Each state ran on six GitHub-hosted machines, three with Linux and three with Windows,
three repeats per machine. The states ran on different machines, so compare a state with
the `mimalloc` rows of the same column, not one column with another to a few percent.

## Longest call, ms

The range of the machines' medians of three repeats.

### Linux

<!-- linux-longest -->
| scenario | arm | before | one useful segment per miss | and decay in slices |
|---|---|--:|--:|--:|
| large | production | 40.45–47.22 | 21.01–47.62 | 0.74–1.20 |
| large | production-fast | 3.12–3.89 | 2.81–4.94 | 0.81–1.14 |
| large | mimalloc | 3.88–5.86 | 2.62–4.60 | 3.27–3.79 |
| pool | production | 0.12–0.18 | 0.10–0.13 | 0.12–0.40 |
| pool | production-fast | 1.09–1.37 | 1.18–1.33 | 0.31–0.58 |
| pool | mimalloc | 2.00–2.42 | 1.45–3.06 | 1.75–2.41 |
| remote-4 | production | 0.42–0.87 | 0.24–0.56 | 0.14–0.55 |
| remote-4 | production-fast | 0.75–1.15 | 0.33–0.58 | 0.19–0.55 |
| remote-4 | mimalloc | 0.02–0.02 | 0.02–0.02 | 0.02–0.04 |
| remote-16 | production | 1.99–3.45 | 0.23–0.53 | 0.14–0.58 |
| remote-16 | production-fast | 2.89–4.81 | 0.33–0.57 | 0.21–0.59 |
| remote-16 | mimalloc | 0.09–0.12 | 0.11–0.21 | 0.08–0.26 |
| remote-64 | production | 8.10–14.27 | 0.26–0.60 | 0.17–0.60 |
| remote-64 | production-fast | 11.29–18.43 | 0.34–0.65 | 0.23–1.18 |
| remote-64 | mimalloc | 0.10–0.15 | 0.12–0.27 | 0.09–0.44 |
<!-- /linux-longest -->

### Windows

<!-- windows-longest -->
| scenario | arm | before | one useful segment per miss | and decay in slices |
|---|---|--:|--:|--:|
| large | production | 15.01–18.59 | 17.27–24.48 | 0.47–0.56 |
| large | production-fast | 12.53–17.42 | 15.25–21.70 | 0.80–0.88 |
| large | mimalloc | 41.91–50.19 | 40.09–70.51 | 40.36–40.89 |
| pool | production | 0.27–0.37 | 0.31–0.42 | 0.31–0.32 |
| pool | production-fast | 3.62–4.75 | 3.97–5.69 | 0.71–0.75 |
| pool | mimalloc | 22.28–25.97 | 21.38–37.55 | 21.37–21.86 |
| remote-4 | production | 0.48–2.02 | 0.17–0.60 | 0.18–0.25 |
| remote-4 | production-fast | 0.70–2.27 | 0.32–0.66 | 0.31–0.39 |
| remote-4 | mimalloc | 0.02–0.04 | 0.02–0.04 | 0.02–0.15 |
| remote-16 | production | 2.07–8.10 | 0.19–0.65 | 0.20–0.29 |
| remote-16 | production-fast | 2.84–9.15 | 0.36–0.66 | 0.39–0.43 |
| remote-16 | mimalloc | 0.04–0.05 | 0.04–0.10 | 0.04–0.07 |
| remote-64 | production | 8.40–32.55 | 0.21–0.69 | 0.30–0.46 |
| remote-64 | production-fast | 11.21–32.78 | 0.35–0.74 | 0.36–0.51 |
| remote-64 | mimalloc | 0.05–0.08 | 0.05–0.09 | 0.05–0.14 |
<!-- /windows-longest -->

## All timed calls together, ms

### Linux

<!-- linux-total -->
| scenario | arm | before | one useful segment per miss | and decay in slices |
|---|---|--:|--:|--:|
| large | production | 40.76–47.60 | 21.41–48.01 | 18.75–36.42 |
| large | production-fast | 4.73–5.99 | 4.47–7.10 | 4.95–6.03 |
| large | mimalloc | 4.62–6.80 | 3.52–5.56 | 4.14–4.50 |
| pool | production | 11.20–15.45 | 14.60–16.98 | 10.95–19.81 |
| pool | production-fast | 12.48–16.21 | 15.72–17.60 | 11.73–18.78 |
| pool | mimalloc | 14.50–20.18 | 16.60–20.48 | 14.81–16.27 |
| remote-4 | production | 6.22–8.19 | 8.12–8.33 | 5.93–8.24 |
| remote-4 | production-fast | 7.09–9.11 | 8.90–9.44 | 6.42–9.42 |
| remote-4 | mimalloc | 5.76–8.12 | 5.64–8.02 | 5.28–6.57 |
| remote-16 | production | 26.68–33.18 | 32.18–33.50 | 24.16–34.93 |
| remote-16 | production-fast | 27.62–36.57 | 35.42–37.87 | 25.65–39.33 |
| remote-16 | mimalloc | 22.85–32.26 | 22.73–32.29 | 21.72–26.02 |
| remote-64 | production | 99.53–131.21 | 128.80–142.68 | 96.61–135.57 |
| remote-64 | production-fast | 108.52–145.96 | 140.20–163.38 | 106.55–158.70 |
| remote-64 | mimalloc | 93.80–130.08 | 93.87–130.18 | 89.07–104.83 |
<!-- /linux-total -->

### Windows

<!-- windows-total -->
| scenario | arm | before | one useful segment per miss | and decay in slices |
|---|---|--:|--:|--:|
| large | production | 15.43–19.03 | 17.97–25.10 | 16.48–16.86 |
| large | production-fast | 12.95–17.93 | 15.84–22.35 | 15.46–15.95 |
| large | mimalloc | 42.87–50.98 | 41.05–71.62 | 41.34–41.73 |
| pool | production | 18.04–25.40 | 20.52–27.65 | 19.79–22.57 |
| pool | production-fast | 20.56–29.46 | 23.09–32.73 | 23.75–25.87 |
| pool | mimalloc | 38.16–42.16 | 41.13–58.89 | 40.85–41.86 |
| remote-4 | production | 7.88–11.40 | 10.89–12.76 | 10.56–11.08 |
| remote-4 | production-fast | 8.52–11.94 | 10.99–13.53 | 11.10–12.00 |
| remote-4 | mimalloc | 7.38–10.52 | 10.02–10.66 | 10.15–10.53 |
| remote-16 | production | 33.92–44.50 | 44.50–50.72 | 42.94–44.54 |
| remote-16 | production-fast | 33.24–47.88 | 45.08–54.23 | 44.45–48.32 |
| remote-16 | mimalloc | 29.94–42.76 | 41.02–43.89 | 41.45–43.45 |
| remote-64 | production | 126.54–178.65 | 171.35–203.41 | 173.29–180.26 |
| remote-64 | production-fast | 133.59–193.49 | 180.34–221.71 | 178.84–189.63 |
| remote-64 | mimalloc | 119.16–172.48 | 166.93–174.97 | 165.99–175.25 |
<!-- /windows-total -->

## Machines

<!-- hosts -->
- base: Windows, AMD EPYC 7763 64-Core Processor, job 159372139984
- base: Linux, AMD EPYC 7763 64-Core Processor, job 159372140371
- base: Linux, AMD EPYC 9V45 96-Core Processor, job 159372140385
- base: Windows, Intel(R) Xeon(R) 6973P-C, job 159372140431
- base: Windows, AMD EPYC 9V45 96-Core Processor, job 159372140466
- base: Linux, AMD EPYC 7763 64-Core Processor, job 159372140502
- ingress: Windows, INTEL(R) XEON(R) PLATINUM 8573C, job 159374377410
- ingress: Windows, AMD EPYC 7763 64-Core Processor, job 159374377799
- ingress: Linux, AMD EPYC 7763 64-Core Processor, job 159374377973
- ingress: Linux, INTEL(R) XEON(R) PLATINUM 8573C, job 159374378008
- ingress: Windows, AMD EPYC 9V74 80-Core Processor, job 159374378076
- ingress: Linux, AMD EPYC 7763 64-Core Processor, job 159374378127
- decay: Windows, AMD EPYC 9V74 80-Core Processor, job 159404919832
- decay: Windows, AMD EPYC 7763 64-Core Processor, job 159404920031
- decay: Linux, AMD EPYC 9V74 80-Core Processor, job 159404920226
- decay: Linux, Intel(R) Xeon(R) 6973P-C, job 159404920351
- decay: Linux, AMD EPYC 9V45 96-Core Processor, job 159404920391
- decay: Windows, AMD EPYC 7763 64-Core Processor, job 159404920456
<!-- /hosts -->

## Reproduce

`.github/workflows/p669_slot.yml` runs one state on six machines. Then
`node scripts/p669_report.mjs --extract <state> <run> <job logs>` writes the raw file and
`node scripts/p669_report.mjs` the tables and `P669_LONGEST_CALL_summary.csv`; `--check`
compares them. Raw: `_raw_p669_base.log`, `_raw_p669_ingress.log`, `_raw_p669_decay.log`.
