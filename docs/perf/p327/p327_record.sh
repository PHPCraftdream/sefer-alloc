#!/usr/bin/env bash
# Where do the page walks and the memory stalls happen? perf record (user mode) per function, sefer and mi.
set -uo pipefail
PERF=/usr/lib/linux-tools/6.8.0-149-generic/perf
B=$HOME/p327-target/release/examples/g1_wild_judge
OUT=${P327_OUT:-$PWD/p327-out}   # where the raw data goes
mkdir -p "$OUT"
for sc in growmix grow64 wild; do
  for arm in sefer mi; do
    for ev in dtlb_load_misses.walk_active cycle_activity.stalls_mem_any; do
      f=$HOME/p327-$sc-$arm-$ev.data
      "$PERF" record -q -e "$ev:u" -c 200000 -o "$f" -- "$B" "$sc" "$arm" 1 1 > /dev/null 2> "$OUT/rec-$sc-$arm-$ev.err"
      "$PERF" report -i "$f" --stdio --no-children --sort symbol 2>/dev/null | grep -v '^#' | grep -v '^$' | head -14 > "$OUT/rep-$sc-$arm-$ev.txt"
    done
  done
done
ls "$OUT" | grep -c '^rep-'
