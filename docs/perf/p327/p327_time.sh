#!/usr/bin/env bash
# Local reproduction of the G1 gap (WSL2): sefer against mi, alternating arms, scale 1, seed 1.
set -uo pipefail
B=$HOME/p327-target/release/examples/g1_wild_judge
OUT=${P327_OUT:-$PWD/p327-out}   # where the raw data goes
mkdir -p "$OUT"
: > "$OUT/time.jsonl"
reps=${1:-5}
for rep in $(seq 1 "$reps"); do
  for sc in grow64 growmix regrow wild phase; do
    if [ $((rep % 2)) -eq 1 ]; then arms="sefer mi"; else arms="mi sefer"; fi
    for arm in $arms; do
      "$B" "$sc" "$arm" 1 1 | sed "s/^{/{\"rep\":$rep,/" >> "$OUT/time.jsonl"
    done
  done
done
wc -l "$OUT/time.jsonl"
