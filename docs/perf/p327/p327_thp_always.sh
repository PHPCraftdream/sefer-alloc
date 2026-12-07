#!/usr/bin/env bash
# The counters of p327_sets.sh with THP "always" in WSL2 (owner-approved; the original mode is restored at the end).
# usage: p327_thp_always.sh   (run from Windows git bash with MSYS_NO_PATHCONV=1, or adapt `wsl -d <distro>` to your shell)
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd)
THP=/sys/kernel/mm/transparent_hugepage
ORIG=$(sed -E 's/.*\[(.*)\].*/\1/' $THP/enabled)
echo always | sudo tee $THP/enabled > /dev/null
bash "$H/p327_perf.sh" thpA1 "cpu-cycles:u,instructions:u,branch-misses:u,cache-misses:u" 5
bash "$H/p327_perf.sh" thpA2 "mem_load_retired.l1_miss:u,mem_load_retired.l2_miss:u,mem_load_retired.l3_miss:u,dtlb_load_misses.walk_completed:u" 5
bash "$H/p327_perf.sh" thpA3 "dtlb_load_misses.stlb_hit:u,dtlb_load_misses.walk_active:u,cycle_activity.stalls_mem_any:u,cycle_activity.stalls_l1d_miss:u" 5
bash "$H/p327_smaps_thp.sh"
echo "$ORIG" | sudo tee $THP/enabled > /dev/null
