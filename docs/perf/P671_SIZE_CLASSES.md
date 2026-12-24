# P671 — size classes 96, 128, 1280, 1536 and 3072: not adopted

**Verdict: NO-GO by the registered rule** (`P671_SIZE_CLASSES_PREREG.md`, task #624): on Linux
the point of `grow64` is above 1.015. Numbers, commits and machines: `P671_LINUX_DIGEST.md` and
`P671_WINDOWS_DIGEST.md` (generated); raw records: `p671/`; the measured code is tag
`measured/p671`.

`production-fast` with the five classes against `production-fast` without them, time pooled
over 4 machines per system, 12 link orders each:

| scenario | Linux | Windows |
|---|---|---|
| `grow64` | **1.0166 [1.0007; 1.0328]** | 1.0064 [0.9889; 1.0243] |
| `regrow` | 1.0084 [1.0009; 1.0161] | 1.0059 [0.9939; 1.0182] |
| `large` | 1.0037 [0.9976; 1.0098] | 1.0069 [0.9975; 1.0163] |
| `phase` | 1.0036 [1.0000; 1.0073] | 0.9993 [0.9966; 1.0020] |
| `wild` | 1.0006 [0.9936; 1.0077] | 1.0043 [0.9959; 1.0128] |
| `growmix` | 1.0010 [0.9910; 1.0111] | 1.0020 [0.9969; 1.0072] |
| `grow1k` | 1.0010 [0.9967; 1.0054] | 0.9950 [0.9768; 1.0136] |

- Peak memory of the judge falls a little: `growmix` 1203.2 to 1189.2 MiB on Linux and 1194.0
  to 1180.5 on Windows, `regrow` 609.3 to 603.3 and 605.7 to 599.0; the others are level.
- What the classes would have given to other programs (not measured, from the class table): a
  128-byte request takes a block of 144 bytes, with alignment 128 one of 256; 96 bytes take 112;
  1536 bytes with alignment 128 take 2048. These losses stay.
- `grow64` allocates one size that the new classes do not touch, so the cause is not the block
  size. The larger class tables and per-heap state are the suspects; not examined.
- The first dispatches (runs 51595531466 and 51595538863) were cancelled before a job measured
  anything, to free the machines for CI; they hold no data.
- Reopen on: a program where 96, 128 or 1536-byte objects dominate the memory, measured with a
  subset of the classes.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`; one thread.
