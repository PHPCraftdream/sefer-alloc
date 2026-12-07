#!/usr/bin/env bash
PERF=/usr/lib/linux-tools/6.8.0-149-generic/perf
B=$HOME/p327-target/release/examples/g1_wild_judge
for ev in \
  "mem_load_retired.l1_miss:u" "mem_load_retired.l2_miss:u" "mem_load_retired.l3_miss:u" "mem_load_retired.l1_hit:u" \
  "dtlb_load_misses.walk_completed:u" "dtlb_load_misses.stlb_hit:u" "dtlb_load_misses.walk_active:u" \
  "cycle_activity.stalls_mem_any:u" "cycle_activity.stalls_l1d_miss:u" "cycle_activity.stalls_l2_miss:u" "cycle_activity.stalls_l3_miss:u" \
  "cpu/event=0x08,umask=0x0e/u" "cpu/event=0xd1,umask=0x08/u" "cpu/event=0xd1,umask=0x20/u" "cpu/event=0xa3,umask=0x14,cmask=0x14/u" \
  "topdown-retiring:u" "slots:u" "br_misp_retired.all_branches:u" "l2_rqsts.miss:u" "l1d_pend_miss.pending:u"; do
  r=$("$PERF" stat -x, -e "$ev" -- "$B" phase sefer 1 0.05 2>&1 >/dev/null | grep -v '^#' | head -2 | tr '\n' ' ')
  echo "$ev => $r"
done
