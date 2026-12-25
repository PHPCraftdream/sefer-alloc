# P685 — the full price of the array of top blocks: a gain on Linux too, 1 % on growth

**Both conditions of the registered recommendation hold** (`P685_HEADS_PRICE_PREREG.md`, tasks #590,
#634), so the change is proposed to the owner as an exception for `production-fast`. P683 failed
one bound of its rule (`grow64` on Windows 1.0115 against 1.010), and this series does not undo
that. Numbers, commits and machines: `P685_LINUX_DIGEST.md`, `P685_WINDOWS_DIGEST.md`
(generated); raw records: `p685/`; code: tag `measured/p682-m`.

`production-fast` on both sides, 10 machines per system and series, time pooled over all:

| scenario | Linux head/base | Linux head/mimalloc | Windows head/base | Windows head/mimalloc |
|---|---|---|---|---|
| `wild` | **0.9652 [0.9473; 0.9833]** | 0.9779 [0.9085; 1.0525] | 0.9833 [0.9680; 0.9988] (P683) | 1.0493 [1.0456; 1.0531] |
| `phase` | **0.9580 [0.9413; 0.9750]** | 1.0023 [0.9809; 1.0242] | 0.9783 [0.9602; 0.9967] (P683) | 0.9691 [0.9649; 0.9733] |
| `grow64` | 1.0131 [1.0076; 1.0186] | 0.9842 [0.9575; 1.0117] | 1.0115 [1.0044; 1.0188] (P683) | 0.8198 [0.8076; 0.8322] |
| `grow1k` | 1.0087 [1.0029; 1.0145] | 0.8836 [0.8651; 0.9024] | 1.0076 [0.9925; 1.0231] | 0.5565 [0.5171; 0.5990] |
| `growmix` | 0.9939 [0.9897; 0.9981] | 0.9581 [0.9433; 0.9730] | 1.0071 [1.0007; 1.0135] | 0.5170 [0.5057; 0.5285] |
| `regrow` | 0.9958 [0.9907; 1.0009] | 0.8569 [0.8463; 0.8676] | 1.0077 [1.0009; 1.0145] | 0.5538 [0.5468; 0.5608] |
| `large` | 1.0000 [0.9982; 1.0017] | 0.6049 [0.5642; 0.6486] | 1.0026 [0.9968; 1.0084] | 0.8470 [0.8247; 0.8700] |

- **Condition 1**, no pooled point above 1.020: the largest is 1.0131.
- **Condition 2**, no cell leaves 1.10 of mimalloc on a processor with at least three machines:
  none does. Two cells on the EPYC 7763 under Linux enter it: `wild` from 1.1031 [1.0902; 1.1162]
  to 1.0351 [1.0099; 1.0609], `phase` from 1.1071 [1.0906; 1.1239] to 1.0374 [1.0242; 1.0508].
- The gain is not only the EPYC 7763's: on Linux the EPYC 9V74 has `wild` 0.9674 [0.9516; 0.9835]
  and `phase` 0.9562 [0.9396; 0.9731] on 5 machines.
- Peak memory is the same in every scenario.
- After the runs `kind` in both `prereg.json` files was changed from `opt-in` to `runtime`,
  because the tool refuses `opt-in` without a target. It selects the tool's own verdict line only,
  which this series does not use.
- Not measured: `production`, which has the same magazine and would get the change too; several
  threads.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`; one thread.
