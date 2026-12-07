All figures are derived by `p323_summary.mjs` from the committed per-run `summary.csv` (reducer output); ratios are Sefer / mimalloc normalized time (xmalloc: ns per completed payload; cache cases: ns per written byte), 16 odd seeds, six paired repetitions per seed, seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1 (`candidate` = 16 seeds and not a loss).

Per host:

| host | run | cells | LOSS | point above 1.03 | point above 1 | lowest point | median point | highest point (cell) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| AMD EPYC 7763 64-Core Processor | run1 | 52 | 0 | 0 | 2 | 0.556 | 0.712 | 1.002 (xmalloc:queue:fixed64:1) |
| Intel(R) Xeon(R) 6975P-C | run2 | 52 | 0 | 0 | 2 | 0.327 | 0.625 | 1.001 (xmalloc:queue:mixed:2) |
| AMD EPYC 9V45 96-Core Processor | run3 | 52 | 0 | 0 | 3 | 0.466 | 0.832 | 1.008 (xmalloc:queue:mixed:4) |

Per case (point of the ensemble, lowest / median / highest over the cells of the case):

| case | cells | AMD EPYC 7763 64-Core Processor | Intel(R) Xeon(R) 6975P-C | AMD EPYC 9V45 96-Core Processor |
|---|---:|---|---|---|
| xmalloc | 16 | 0.575 / 0.862 / 1.002 | 0.327 / 0.772 / 1.001 | 0.556 / 0.855 / 1.008 |
| cache-scratch | 18 | 0.588 / 0.682 / 0.924 | 0.483 / 0.601 / 0.798 | 0.471 / 0.807 / 0.956 |
| cache-thrash | 18 | 0.556 / 0.705 / 0.955 | 0.526 / 0.639 / 0.748 | 0.466 / 0.816 / 0.965 |

Cells (point and bootstrap 95% interval of `sefer` / `mi`):

| cell | AMD EPYC 7763 64-Core Processor (run1) | Intel(R) Xeon(R) 6975P-C (run2) | AMD EPYC 9V45 96-Core Processor (run3) |
|---|---|---|---|
| cache-scratch:line-isolated::1:1 | 0.623 [0.570; 0.678] | 0.684 [0.644; 0.724] | 0.639 [0.598; 0.682] |
| cache-scratch:line-isolated::1:16 | 0.759 [0.711; 0.809] | 0.798 [0.732; 0.865] | 0.874 [0.842; 0.906] |
| cache-scratch:line-isolated::1:8 | 0.695 [0.649; 0.742] | 0.673 [0.620; 0.731] | 0.833 [0.802; 0.864] |
| cache-scratch:line-isolated::2:1 | 0.863 [0.820; 0.908] | 0.508 [0.474; 0.548] | 0.804 [0.751; 0.858] |
| cache-scratch:line-isolated::2:16 | 0.922 [0.899; 0.942] | 0.527 [0.506; 0.549] | 0.952 [0.933; 0.968] |
| cache-scratch:line-isolated::2:8 | 0.877 [0.845; 0.908] | 0.483 [0.457; 0.513] | 0.934 [0.906; 0.958] |
| cache-scratch:line-isolated::4:1 | 0.598 [0.555; 0.651] | 0.534 [0.494; 0.583] | 0.471 [0.422; 0.531] |
| cache-scratch:line-isolated::4:16 | 0.669 [0.636; 0.706] | 0.596 [0.567; 0.632] | 0.668 [0.643; 0.694] |
| cache-scratch:line-isolated::4:8 | 0.622 [0.579; 0.671] | 0.636 [0.591; 0.683] | 0.577 [0.548; 0.607] |
| cache-scratch:native-layout::1:1 | 0.633 [0.600; 0.668] | 0.702 [0.655; 0.751] | 0.650 [0.606; 0.693] |
| cache-scratch:native-layout::1:16 | 0.744 [0.700; 0.790] | 0.676 [0.610; 0.749] | 0.870 [0.846; 0.894] |
| cache-scratch:native-layout::1:8 | 0.649 [0.602; 0.698] | 0.727 [0.675; 0.782] | 0.845 [0.812; 0.876] |
| cache-scratch:native-layout::2:1 | 0.855 [0.807; 0.904] | 0.545 [0.504; 0.592] | 0.809 [0.757; 0.860] |
| cache-scratch:native-layout::2:16 | 0.924 [0.898; 0.947] | 0.495 [0.475; 0.520] | 0.956 [0.933; 0.975] |
| cache-scratch:native-layout::2:8 | 0.877 [0.843; 0.909] | 0.497 [0.469; 0.528] | 0.930 [0.904; 0.954] |
| cache-scratch:native-layout::4:1 | 0.588 [0.545; 0.637] | 0.577 [0.537; 0.621] | 0.497 [0.450; 0.553] |
| cache-scratch:native-layout::4:16 | 0.649 [0.622; 0.680] | 0.607 [0.579; 0.638] | 0.670 [0.645; 0.694] |
| cache-scratch:native-layout::4:8 | 0.622 [0.576; 0.677] | 0.616 [0.573; 0.659] | 0.573 [0.539; 0.609] |
| cache-thrash:line-isolated::1:1 | 0.556 [0.522; 0.596] | 0.656 [0.631; 0.681] | 0.566 [0.533; 0.603] |
| cache-thrash:line-isolated::1:16 | 0.709 [0.667; 0.753] | 0.736 [0.685; 0.788] | 0.883 [0.864; 0.904] |
| cache-thrash:line-isolated::1:8 | 0.653 [0.619; 0.696] | 0.658 [0.622; 0.696] | 0.850 [0.837; 0.864] |
| cache-thrash:line-isolated::2:1 | 0.897 [0.863; 0.935] | 0.551 [0.519; 0.592] | 0.834 [0.774; 0.894] |
| cache-thrash:line-isolated::2:16 | 0.955 [0.939; 0.967] | 0.565 [0.540; 0.597] | 0.965 [0.955; 0.974] |
| cache-thrash:line-isolated::2:8 | 0.919 [0.899; 0.937] | 0.544 [0.515; 0.578] | 0.924 [0.897; 0.949] |
| cache-thrash:line-isolated::4:1 | 0.668 [0.613; 0.732] | 0.620 [0.557; 0.690] | 0.466 [0.412; 0.533] |
| cache-thrash:line-isolated::4:16 | 0.715 [0.679; 0.756] | 0.694 [0.656; 0.735] | 0.754 [0.710; 0.802] |
| cache-thrash:line-isolated::4:8 | 0.692 [0.653; 0.734] | 0.654 [0.606; 0.707] | 0.655 [0.610; 0.707] |
| cache-thrash:native-layout::1:1 | 0.602 [0.561; 0.646] | 0.652 [0.626; 0.680] | 0.573 [0.552; 0.599] |
| cache-thrash:native-layout::1:16 | 0.701 [0.666; 0.736] | 0.748 [0.716; 0.779] | 0.877 [0.853; 0.898] |
| cache-thrash:native-layout::1:8 | 0.656 [0.631; 0.680] | 0.664 [0.631; 0.698] | 0.840 [0.829; 0.850] |
| cache-thrash:native-layout::2:1 | 0.895 [0.866; 0.920] | 0.546 [0.516; 0.579] | 0.797 [0.748; 0.847] |
| cache-thrash:native-layout::2:16 | 0.955 [0.934; 0.971] | 0.577 [0.545; 0.616] | 0.957 [0.940; 0.971] |
| cache-thrash:native-layout::2:8 | 0.935 [0.912; 0.955] | 0.526 [0.498; 0.560] | 0.935 [0.917; 0.952] |
| cache-thrash:native-layout::4:1 | 0.688 [0.624; 0.763] | 0.623 [0.566; 0.688] | 0.475 [0.418; 0.544] |
| cache-thrash:native-layout::4:16 | 0.712 [0.681; 0.748] | 0.710 [0.670; 0.757] | 0.713 [0.675; 0.759] |
| cache-thrash:native-layout::4:8 | 0.676 [0.636; 0.723] | 0.627 [0.586; 0.671] | 0.608 [0.570; 0.653] |
| xmalloc:local:fixed64:1 | 0.711 [0.680; 0.742] | 0.850 [0.805; 0.896] | 0.866 [0.836; 0.897] |
| xmalloc:local:fixed64:2 | 0.871 [0.823; 0.913] | 0.810 [0.780; 0.840] | 0.844 [0.780; 0.905] |
| xmalloc:local:fixed64:4 | 0.595 [0.574; 0.615] | 0.327 [0.297; 0.362] | 0.649 [0.610; 0.688] |
| xmalloc:local:mixed:1 | 0.684 [0.655; 0.712] | 0.734 [0.698; 0.771] | 0.702 [0.677; 0.729] |
| xmalloc:local:mixed:2 | 0.766 [0.734; 0.795] | 0.608 [0.581; 0.636] | 0.735 [0.701; 0.767] |
| xmalloc:local:mixed:4 | 0.575 [0.553; 0.595] | 0.342 [0.325; 0.360] | 0.556 [0.540; 0.571] |
| xmalloc:queue:fixed64:1 | 1.002 [0.988; 1.027] | 1.000 [0.997; 1.003] | 0.995 [0.986; 1.000] |
| xmalloc:queue:fixed64:2 | 0.998 [0.992; 1.003] | 0.997 [0.990; 1.003] | 1.000 [0.995; 1.005] |
| xmalloc:queue:fixed64:4 | 0.999 [0.958; 1.038] | 0.989 [0.975; 1.001] | 1.006 [0.988; 1.033] |
| xmalloc:queue:mixed:1 | 0.994 [0.985; 1.002] | 0.998 [0.995; 1.001] | 0.997 [0.982; 1.007] |
| xmalloc:queue:mixed:2 | 1.001 [0.997; 1.005] | 1.001 [0.996; 1.007] | 0.999 [0.995; 1.004] |
| xmalloc:queue:mixed:4 | 0.986 [0.938; 1.016] | 1.001 [0.985; 1.022] | 1.008 [0.998; 1.031] |
| xmalloc:remote:fixed64:2 | 0.921 [0.845; 0.992] | 0.355 [0.343; 0.367] | 0.830 [0.756; 0.902] |
| xmalloc:remote:fixed64:4 | 0.602 [0.578; 0.627] | 0.495 [0.436; 0.564] | 0.596 [0.567; 0.625] |
| xmalloc:remote:mixed:2 | 0.853 [0.818; 0.885] | 0.518 [0.502; 0.534] | 0.898 [0.853; 0.939] |
| xmalloc:remote:mixed:4 | 0.615 [0.603; 0.627] | 0.385 [0.364; 0.409] | 0.577 [0.559; 0.595] |
