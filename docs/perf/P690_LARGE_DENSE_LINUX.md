# P690: `large_dense` in four threads on Linux stands level with mimalloc

Measurement only (task #637, item 174). Rules: `P690_LARGE_DENSE_LINUX_PREREG.md`. Fork run
51756427730, 20 machines, upstream main `3050d0f8`, `production-fast` against mimalloc 3.3.2.

**Result by the registered rule: the Linux part of item 174 is closed.** Over five sets of random
streams `production-fast` takes 0.9968 [0.9920; 1.0017] of mimalloc's time; the highest upper bound
of a judged class is 1.0232 (EPYC 9V45). The bound was 1.10.

**Why the earlier series showed a loss:** they used one set of streams only, and it is our worst of
the five: 1.0516 [1.0410; 1.0623], the other four 0.977 to 0.988. P675, P678 and P680 gave
1.065 to 1.088 on it.

Not judged: the warm cell, four heaps after a long run, stands at 1.0382 [1.0340; 1.0424] with a
peak memory of 1.1115 of mimalloc's. One heap: 0.9767 (256 MiB) and 0.9513 (1 GiB), with 0.80 and
0.82 of the peak memory. Xeon 8573C had two machines and was not judged.

Tables: `P690_LARGE_DENSE_LINUX_DIGEST.md`; raw: `p690/cells/`.
