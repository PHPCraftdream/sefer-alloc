#!/usr/bin/env bash
# Page walks (and walk cycles) per source line, fp build with line tables; growmix, sefer and mi; user mode.
set -uo pipefail
PERF=/usr/lib/linux-tools/6.8.0-149-generic/perf
B=$HOME/p327-fp-target/release/examples/g1_wild_judge
OUT=${P327_OUT:-$PWD/p327-out}
mkdir -p "$OUT"
for arm in sefer mi; do
  f=$HOME/p327-lines-$arm.data
  "$PERF" record -q -e dtlb_load_misses.walk_completed:u -c 2000 -o "$f" -- "$B" growmix "$arm" 1 1 > /dev/null 2> "$OUT/lines-$arm.err"
  "$PERF" report -i "$f" --stdio --no-children --sort srcline 2>/dev/null | grep -v '^#' | grep -v '^$' | head -30 > "$OUT/lines-$arm.txt"
  "$PERF" report -i "$f" --stdio --no-children --sort symbol 2>/dev/null | grep -v '^#' | grep -v '^$' | head -12 > "$OUT/lines-$arm-sym.txt"
done
wc -l "$OUT"/lines-*.txt
