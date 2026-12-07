#!/usr/bin/env bash
H=$(cd "$(dirname "$0")" && pwd)
bash $H/p327_perf.sh set2 "mem_load_retired.l1_miss:u,mem_load_retired.l2_miss:u,mem_load_retired.l3_miss:u,dtlb_load_misses.walk_completed:u" 5
bash $H/p327_perf.sh set3 "dtlb_load_misses.stlb_hit:u,dtlb_load_misses.walk_active:u,cycle_activity.stalls_mem_any:u,cycle_activity.stalls_l1d_miss:u" 5
bash $H/p327_perf.sh set4 "cycle_activity.stalls_l2_miss:u,cycle_activity.stalls_l3_miss:u,br_misp_retired.all_branches:u,l1d_pend_miss.pending:u" 5
