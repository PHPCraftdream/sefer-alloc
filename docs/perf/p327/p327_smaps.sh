#!/usr/bin/env bash
B=$HOME/p327-target/release/examples/g1_wild_judge
OUT=${P327_OUT:-$PWD/p327-out}   # where the raw data goes
for arm in sefer mi; do
  G1_SMAPS_SNAPSHOT=1 G1_SMAPS_OUT=$OUT/smaps-growmix-$arm.json "$B" growmix $arm 1 1 > /dev/null 2>&1
done
ls -la $OUT/smaps-growmix-*.json
