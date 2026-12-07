#!/usr/bin/env bash
# Local counters (WSL2): perf stat per judge process, sefer against mi, alternating, scale 1, seed 1.
# usage: p327_perf.sh <set-name> <events> [reps]
set -uo pipefail
NAME=$1; EV=$2; REPS=${3:-5}
PERF=/usr/lib/linux-tools/6.8.0-149-generic/perf
B=$HOME/p327-target/release/examples/g1_wild_judge
OUT=${P327_OUT:-$PWD/p327-out}   # where the raw data goes
mkdir -p "$OUT"
: > "$OUT/perf-$NAME.csv"
for rep in $(seq 1 "$REPS"); do
  for sc in grow64 growmix regrow wild phase; do
    if [ $((rep % 2)) -eq 1 ]; then arms="sefer mi"; else arms="mi sefer"; fi
    for arm in $arms; do
      J=$("$PERF" stat -x, -e "$EV" -o "$OUT/tmp-stat.txt" -- "$B" "$sc" "$arm" 1 1)
      ops=$(echo "$J" | sed -E 's/.*"ops":([0-9]+).*/\1/')
      ns=$(echo "$J" | sed -E 's/.*"ns_per_op":([0-9.]+),.*/\1/')
      grep -v '^#' "$OUT/tmp-stat.txt" | awk -F, -v rep=$rep -v sc=$sc -v arm=$arm -v ops=$ops -v ns=$ns 'NF>=3 {print rep","sc","arm","ops","ns","$3","$1}' >> "$OUT/perf-$NAME.csv"
    done
  done
done
wc -l "$OUT/perf-$NAME.csv"
