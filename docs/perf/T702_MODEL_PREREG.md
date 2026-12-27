# T702 — preregistered decision rule

Before running the model: compare production (16 active, K = [8,8,8,8,8,8,7]) with 32 active and K = [7,7,7,7,7,7,6] for classes 0–6 (16–144 B). Both transfer 16. On candidate overflow park the older half and keep the newer half.

For each scenario sum counts over those seven classes and seeds 1, 3, 5, 7, 9, 11, 13, 15. Proceed only if **both wild and phase independently** have candidate parks plus reloads at most 75% of the current sum and candidate segment refill calls no greater than current. No per-seed gate. Report grow64, grow1k, growmix and regrow as diagnostic guards, not decision gates. Count the extra 16 block references moved to keep the newer half on each candidate split.
