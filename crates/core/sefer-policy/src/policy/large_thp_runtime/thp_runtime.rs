//! `ThpRuntime` — namespace over the process-wide large-THP statics: the
//! publication cell and the always-compiled conflict counter.

use crate::policy::large_thp::large_thp_request_group::LargeThpRequestGroup;
use crate::policy::large_thp::{LargeThpGradient, LargeThpShare};
use crate::policy::large_thp_observation::large_thp_control_selector::LargeThpControlSelector;
use crate::policy::large_thp_runtime::large_thp_cadence::LargeThpCadence;
use crate::policy::large_thp_runtime::runtime_policy::ThpPolicyRuntime;
use crate::policy::large_thp_runtime::thp_budget_ledger::ThpBudgetLedger;
use crate::policy::large_thp_runtime::thp_cadence_cell::ThpCadenceCell;
use crate::policy::large_thp_runtime::thp_learning_cell::ThpLearningCell;
use crate::policy::large_thp_runtime::thp_tuple_cell::{ThpTupleCell, UNSET};
use crate::policy::large_thp_runtime::ReservationOrigin;
use crate::policy::large_thp_runtime::ThpTuple;
use core::sync::atomic::{AtomicU64, AtomicU8, Ordering};

const CONTROL_GROUP_COUNT: usize = 6;
const CONTROL_SEED: u64 = 0x4a13_b7d2_96c5_e80f;

// Direct initializers (not `new()`): statics need a const value and the
// modelable atomic alias has no const constructor.
static TUPLE: ThpTupleCell = ThpTupleCell {
    state: AtomicU8::new(UNSET),
    w: [const { AtomicU64::new(0) }; 6],
};

static LEDGER: ThpBudgetLedger = ThpBudgetLedger {
    used: AtomicU64::new(0),
};

// Per-request-size-group state; each snapshot/update covers both components.
static LEARNERS: [ThpLearningCell; CONTROL_GROUP_COUNT] = [const {
    ThpLearningCell {
        state: AtomicU64::new(ThpLearningCell::INITIAL),
    }
}; CONTROL_GROUP_COUNT];
// Per-group adaptive control cadence: a saturating agreement run whose level
// thins the candidate selector. Never an estimator input or admission gate.
static CADENCE: [ThpCadenceCell; CONTROL_GROUP_COUNT] = [const {
    ThpCadenceCell {
        state: AtomicU64::new(ThpCadenceCell::INITIAL),
    }
}; CONTROL_GROUP_COUNT];
// Independent wrapping diagnostics, never estimator inputs or admission gates.
static LEARNING_APPLIED: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
static LEARNING_DROPPED: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];

/// Ordinal for process-wide deterministic control selection.
static CONTROL_ORDINAL: AtomicU64 = AtomicU64::new(0);

// Diagnostic counters only: fetch_add wraps modulo 2^64 and never gates
// allocator behavior. Group order follows LargeThpRequestGroup's declaration.
static CONTROL_SELECTIONS: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
static CONTROL_PREMISE_FAILURES: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
static CONTROL_VALID_OBSERVATIONS: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
static CONTROL_INVALIDATED_OBSERVATIONS: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
static CONTROL_INVALIDATED_REALLOC: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
static CONTROL_OBSERVATION_ERRORS: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
static CONTROL_RESIDENT_PAGES: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
static CONTROL_SAMPLED_PAGES: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];

/// Bench-internals diagnostic ticket log: records the `(ordinal, decision)`
/// pair actually consumed by each `next_control` call so tests can observe
/// real tickets instead of inferring them from counter deltas. Bounded and
/// fail-closed: entries at or past the cap are dropped, but the snapshot's
/// raw cursor still counts them, and a top-truncated ticket is stored as
/// the explicit invalid marker 0, so unsupported capture is
/// machine-detectable and rejected by the diagnostic hook instead of
/// masquerading as usable evidence. Diagnostic only — it never gates
/// allocator behavior, publishes nothing, and allocates nothing.
#[cfg(feature = "bench-internals")]
const TICKET_LOG_CAP: usize = 128;
#[cfg(feature = "bench-internals")]
static CONTROL_TICKET_CURSOR: AtomicU64 = AtomicU64::new(0);
#[cfg(feature = "bench-internals")]
static CONTROL_TICKET_LOG: [AtomicU64; TICKET_LOG_CAP] =
    [const { AtomicU64::new(0) }; TICKET_LOG_CAP];

/// Parallel level log, written at the ticket log's slot: the candidate's
/// cadence level, or [`NO_LEVEL`] for a non-candidate. Same bounds and
/// quiescence rules as the ticket log; diagnostic only.
#[cfg(feature = "bench-internals")]
static CONTROL_LEVEL_LOG: [AtomicU64; TICKET_LOG_CAP] =
    [const { AtomicU64::new(0) }; TICKET_LOG_CAP];
#[cfg(feature = "bench-internals")]
const NO_LEVEL: u64 = 0xFF;

/// Bench-internals cadence diagnostics: independent wrapping counters, never
/// gating allocator behavior. Per-group fields feed `cadence_telemetry`; the
/// flat `[group * CADENCE_LEVELS + level]` arrays feed `cadence_level_counters`.
#[cfg(feature = "bench-internals")]
const CADENCE_LEVELS: usize = LargeThpCadence::LEVEL_MAX as usize + 1;
#[cfg(feature = "bench-internals")]
static CADENCE_ELIGIBLE: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
#[cfg(feature = "bench-internals")]
static CADENCE_AGREED: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
#[cfg(feature = "bench-internals")]
static CADENCE_RESETS: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
#[cfg(feature = "bench-internals")]
static CADENCE_AGREE_DROPPED: [AtomicU64; CONTROL_GROUP_COUNT] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT];
#[cfg(feature = "bench-internals")]
static CADENCE_CANDIDATES_BY_LEVEL: [AtomicU64; CONTROL_GROUP_COUNT * CADENCE_LEVELS] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT * CADENCE_LEVELS];
#[cfg(feature = "bench-internals")]
static CADENCE_SELECTIONS_BY_LEVEL: [AtomicU64; CONTROL_GROUP_COUNT * CADENCE_LEVELS] =
    [const { AtomicU64::new(0) }; CONTROL_GROUP_COUNT * CADENCE_LEVELS];

/// Budget bytes charged to the ledger over the process lifetime.
static THP_CHARGED_TOTAL: AtomicU64 = AtomicU64::new(0);

/// Budget bytes given back to the ledger over the process lifetime.
static THP_RETURNED_TOTAL: AtomicU64 = AtomicU64::new(0);

/// Bytes the kernel accepted advice for, in every mode.
static THP_ADVISED_BYTES_TOTAL: AtomicU64 = AtomicU64::new(0);

/// Positive fresh-advice SYSCALL ATTEMPTS per origin: index 0 =
/// [`ReservationOrigin::Alloc`], 1 = [`ReservationOrigin::ReallocMove`].
/// Independent wrapping diagnostics; never gates allocator behavior.
#[cfg_attr(not(feature = "bench-internals"), allow(dead_code))]
static FRESH_ADVICE_ATTEMPTS: [AtomicU64; 2] = [const { AtomicU64::new(0) }; 2];

/// Bytes SUBMITTED to the positive fresh-advice syscall per origin (same
/// indices). "Submitted" is the exact byte length REQUESTED from the kernel
/// — the `given` argument passed to the advice call — counted at attempt
/// time BEFORE the outcome is known; accepted bytes are accounted
/// separately by `note_advised`. Never gates allocator behavior.
#[cfg_attr(not(feature = "bench-internals"), allow(dead_code))]
static FRESH_ADVICE_SUBMITTED_BYTES: [AtomicU64; 2] = [const { AtomicU64::new(0) }; 2];

/// Publications that found a different tuple already published (or one still
/// being published) during first-config heap materialisation. Backs
/// `AllocStats::thp_tuple_conflicts` and `AllocCore::dbg_thp_tuple_conflicts`;
/// identical re-publications and runtime setter publications do not count
/// here. Separate from `config_conflicts_total()`, which counts per-heap
/// re-claim/fallback large-cache/pool policy mismatches only.
static THP_TUPLE_CONFLICTS: AtomicU64 = AtomicU64::new(0);

/// Control observations whose saved policy version no longer matches the
/// current runtime-policy version (task #343 Stage B): a stale version
/// observation is declined and increments this diagnostic. The learner and
/// budget ledger are not reset. Independent wrapping diagnostic, never gating allocator
/// behavior.
static STALE_POLICY_OBSERVATIONS: AtomicU64 = AtomicU64::new(0);

/// Process-wide large-THP tuple state; first publication wins.
pub struct ThpRuntime;

impl ThpRuntime {
    /// Publish `t`; returns `true` when the process tuple equals `t`
    /// afterwards, otherwise counts one conflict and returns `false`.
    pub fn publish(t: &ThpTuple) -> bool {
        let same = TUPLE.publish(t);
        if !same {
            THP_TUPLE_CONFLICTS.fetch_add(1, Ordering::Relaxed);
        }
        same
    }

    /// The tuple in force: the published one, else [`ThpTuple::DEFAULT`].
    pub fn current() -> ThpTuple {
        TUPLE.read()
    }

    /// Select a deterministic process-wide control for this request size.
    /// Exactly one relaxed ordinal increment occurs per call; wrapping is
    /// defined by the atomic counter and the selector's total `u64` domain.
    /// The fixed selector yields one candidate per aligned cohort of eight;
    /// the group's cadence level thins candidates to the single live cohort
    /// of each `2^level` super-cohort. The level is read only for candidates.
    #[allow(dead_code)]
    pub fn next_control(request_size: usize) -> (bool, u64) {
        let ordinal = CONTROL_ORDINAL.fetch_add(1, Ordering::Relaxed);
        let candidate = LargeThpControlSelector::decision_at(CONTROL_SEED, ordinal);
        let mut selected = false;
        #[cfg(feature = "bench-internals")]
        let mut level_word = NO_LEVEL;
        if candidate {
            let group = group_index(request_size);
            let level = CADENCE[group].level();
            selected = LargeThpCadence::live(CONTROL_SEED, ordinal, level);
            if selected {
                note_group_counter(&CONTROL_SELECTIONS, group, 1);
            }
            #[cfg(feature = "bench-internals")]
            {
                level_word = u64::from(level);
                note_level_counter(&CADENCE_CANDIDATES_BY_LEVEL, group, level);
                if selected {
                    note_level_counter(&CADENCE_SELECTIONS_BY_LEVEL, group, level);
                }
            }
        }
        #[cfg(feature = "bench-internals")]
        {
            note_group_counter(&CADENCE_ELIGIBLE, group_index(request_size), 1);
            record_control_ticket(ordinal, selected, level_word);
        }
        (selected, ordinal)
    }

    /// Record that an observation's preconditions were not met.
    #[allow(dead_code)]
    pub fn note_premise_failure(request_size: usize) {
        note_group_counter(&CONTROL_PREMISE_FAILURES, group_index(request_size), 1);
    }

    /// Record a valid observation using the first-config gradient. This
    /// three-argument API is retained for Stage-A callers; Stage-B consumers
    /// with a token must use `note_valid_observation_with_gradient`.
    #[allow(dead_code)]
    pub fn note_valid_observation(request_size: usize, resident_pages: u64, sampled_pages: u64) {
        let gradient = Self::current().gradient;
        Self::note_valid_observation_with_gradient(
            request_size,
            resident_pages,
            sampled_pages,
            &gradient,
        );
    }

    /// Record a valid observation and its resident/sample page totals,
    /// training with exactly `gradient` resolved for the observation's policy
    /// version. Runtime-token consumers must pass the coherent policy's
    /// gradient, never the first-config gradient after publication.
    #[allow(dead_code)]
    pub fn note_valid_observation_with_gradient(
        request_size: usize,
        resident_pages: u64,
        sampled_pages: u64,
        gradient: &LargeThpGradient,
    ) {
        let Some(observation) = ThpLearningCell::observation(resident_pages, sampled_pages) else {
            Self::note_observation_error(request_size);
            return;
        };
        let group = group_index(request_size);
        note_group_counter(&CONTROL_VALID_OBSERVATIONS, group, 1);
        note_group_counter(&CONTROL_RESIDENT_PAGES, group, resident_pages);
        note_group_counter(&CONTROL_SAMPLED_PAGES, group, sampled_pages);
        let prior = LEARNERS[group].try_observe_with_prior(gradient, observation);
        match prior {
            Some(prior) => {
                note_group_counter(&LEARNING_APPLIED, group, 1);
                if LargeThpCadence::agrees(prior, observation) {
                    let kept = CADENCE[group].note_agree();
                    #[cfg(feature = "bench-internals")]
                    note_group_counter(
                        if kept {
                            &CADENCE_AGREED
                        } else {
                            &CADENCE_AGREE_DROPPED
                        },
                        group,
                        1,
                    );
                    #[cfg(not(feature = "bench-internals"))]
                    let _ = kept;
                } else {
                    CADENCE[group].note_disagree();
                    #[cfg(feature = "bench-internals")]
                    note_group_counter(&CADENCE_RESETS, group, 1);
                }
            }
            None => note_group_counter(&LEARNING_DROPPED, group, 1),
        }
    }

    /// Current share for one request group, from a coherent estimator pair.
    /// The caller supplies the same resolved gradient as its advice tuple.
    pub fn learned_share(request_size: usize, gradient: &LargeThpGradient) -> LargeThpShare {
        LEARNERS[group_index(request_size)]
            .snapshot()
            .bounded_share(gradient)
    }

    /// Per-group e/m/share from one coherent estimator pair, followed by independent
    /// applied/dropped diagnostic loads. The whole array is not a snapshot;
    /// closure checks require quiescence after joining workers. Share uses
    /// `ThpPolicyRuntime::snapshot().policy().gradient_value()`: the effective
    /// config tuple's gradient at version 0, otherwise the runtime tuple's
    /// gradient. This public diagnostic may retry a policy snapshot and is
    /// outside the allocator path.
    #[cfg(feature = "bench-internals")]
    pub fn learning_telemetry() -> [[u64; 5]; CONTROL_GROUP_COUNT] {
        let gradient = ThpPolicyRuntime::snapshot().policy().gradient_value();
        let mut result = [[0; 5]; CONTROL_GROUP_COUNT];
        for group in 0..CONTROL_GROUP_COUNT {
            let estimator = LEARNERS[group].snapshot();
            result[group] = [
                u64::from(estimator.e_raw()),
                u64::from(estimator.m_raw()),
                u64::from(estimator.bounded_share(&gradient).raw()),
                LEARNING_APPLIED[group].load(Ordering::Relaxed),
                LEARNING_DROPPED[group].load(Ordering::Relaxed),
            ];
        }
        result
    }

    /// Record an observation invalidated after its preconditions were met and
    /// then consumed by a remote reclaim (the REMOTE-RECLAIM consumption).
    #[allow(dead_code)]
    pub fn note_invalidated_observation(request_size: usize) {
        note_group_counter(
            &CONTROL_INVALIDATED_OBSERVATIONS,
            group_index(request_size),
            1,
        );
    }

    /// Record that a reallocation consumed an invalidated observation.
    ///
    /// Token-derived attribution is separate from requested-byte
    /// classification: `1..=6` maps directly to the invalidated-realloc
    /// group at `token - 1`; `9..=14` maps a premise-failed control consumed
    /// by a realloc before any free to the premise-failures group at
    /// `token - 9`, accounted as a premise failure exactly once. An unknown
    /// token carries no trustworthy group and fails closed: the anomaly is
    /// attributed via [`Self::note_observation_error`] to the recorded
    /// request size of the reallocated mapping, never to a token-derived
    /// group and never out of bounds.
    #[allow(dead_code)]
    pub fn note_realloc_invalidated_by_token(token: u64, request_size: usize) {
        // Task #343 Stage B: the token carries the policy version of the
        // reservation that produced it in the high bits. Decode the legacy
        // token; decline the whole attribution when the observation's saved
        // policy version no longer matches the current one. A mismatching
        // version declines attribution and training, increments the stale
        // diagnostic, and does not retrain or reset the learner or budget
        // ledger.
        let (version, token) = ThpPolicyRuntime::decode_observation_token(token);
        if !ThpPolicyRuntime::observation_is_current(version) {
            Self::note_stale_policy_observation();
            return;
        }
        if (1..=6).contains(&token) {
            // The token encodes group + 1 (success) or group + 9 (failed premise);
            // subtracting the offset yields the original group index directly.
            note_group_counter(&CONTROL_INVALIDATED_REALLOC, (token - 1) as usize, 1);
        } else if (9..=14).contains(&token) {
            note_group_counter(&CONTROL_PREMISE_FAILURES, (token - 9) as usize, 1);
        } else {
            Self::note_observation_error(request_size);
        }
    }

    /// Account one remote-reclaim observation token (Stage B decode
    /// included): the owner has already consumed and cleared a stale token;
    /// its mismatched policy version declines training and increments the
    /// stale diagnostic. Neither the learner nor budget ledger is reset;
    /// otherwise the legacy token keeps pre-Stage-B invalidation accounting.
    pub fn note_remote_reclaim_token(token: u64, request_size: usize) {
        let (version, token) = ThpPolicyRuntime::decode_observation_token(token);
        if !ThpPolicyRuntime::observation_is_current(version) {
            Self::note_stale_policy_observation();
            return;
        }
        if (1..=6).contains(&token) {
            Self::note_invalidated_observation(request_size);
        } else if (9..=14).contains(&token) {
            Self::note_premise_failure(request_size);
        } else {
            Self::note_observation_error(request_size);
        }
    }

    /// Record a control observation declined because its saved policy
    /// version differs from the current runtime-policy version (task #343
    /// Stage B training rule). Diagnostic only.
    #[allow(dead_code)]
    pub fn note_stale_policy_observation() {
        STALE_POLICY_OBSERVATIONS.fetch_add(1, Ordering::Relaxed);
    }

    /// Diagnostic counter of stale-policy observations (one Relaxed
    /// load). This diagnostic never gates allocator behavior.
    #[allow(dead_code)]
    pub fn stale_policy_observations() -> u64 {
        STALE_POLICY_OBSERVATIONS.load(Ordering::Relaxed)
    }

    /// Record an observation error.
    #[allow(dead_code)]
    pub fn note_observation_error(request_size: usize) {
        note_group_counter(&CONTROL_OBSERVATION_ERRORS, group_index(request_size), 1);
    }

    /// Per-group diagnostics in `[group][field]` order: selections, premise
    /// failures, valid observations, invalidated remote-reclaim, invalidated
    /// realloc, errors, resident pages, sampled pages.
    #[cfg(feature = "bench-internals")]
    const CONTROL_TELEMETRY_FIELD_COUNT: usize = 8;

    /// Per-group diagnostics in the field order above.
    #[cfg(feature = "bench-internals")]
    pub fn control_telemetry() -> [[u64; Self::CONTROL_TELEMETRY_FIELD_COUNT]; CONTROL_GROUP_COUNT]
    {
        let mut result = [[0; Self::CONTROL_TELEMETRY_FIELD_COUNT]; CONTROL_GROUP_COUNT];
        for group in 0..CONTROL_GROUP_COUNT {
            result[group] = [
                CONTROL_SELECTIONS[group].load(Ordering::Relaxed),
                CONTROL_PREMISE_FAILURES[group].load(Ordering::Relaxed),
                CONTROL_VALID_OBSERVATIONS[group].load(Ordering::Relaxed),
                CONTROL_INVALIDATED_OBSERVATIONS[group].load(Ordering::Relaxed),
                CONTROL_INVALIDATED_REALLOC[group].load(Ordering::Relaxed),
                CONTROL_OBSERVATION_ERRORS[group].load(Ordering::Relaxed),
                CONTROL_RESIDENT_PAGES[group].load(Ordering::Relaxed),
                CONTROL_SAMPLED_PAGES[group].load(Ordering::Relaxed),
            ];
        }
        result
    }

    /// Bench-internals diagnostic probe: the current process-global control
    /// ordinal (one Relaxed load, no mutation). Boundary/totality check
    /// only: ticket uniqueness and per-cohort placement are established
    /// from the ticket log's actual `(ordinal, decision)` records, never
    /// from the difference of two probe reads.
    #[cfg(feature = "bench-internals")]
    pub fn control_ordinal_probe() -> u64 {
        CONTROL_ORDINAL.load(Ordering::Relaxed)
    }

    /// Pure diagnostic passthrough: the runtime selector's decision for a raw
    /// ordinal. No atomics, no state; lets tests census the per-cohort
    /// decisions of an observed ordinal window.
    #[cfg(feature = "bench-internals")]
    pub fn control_decision_for_ordinal(ordinal: u64) -> bool {
        LargeThpControlSelector::decision_at(CONTROL_SEED, ordinal)
    }

    /// Reset the bench-internals diagnostic ticket-log cursor (one Relaxed
    /// store, NOT synchronized with in-flight writers): call it only while
    /// no control decisions are in flight, e.g. before the scenario's
    /// threads spawn. Entries are not cleared; the new cursor simply
    /// orphans the older records below it.
    #[cfg(feature = "bench-internals")]
    pub fn ticket_log_reset() {
        CONTROL_TICKET_CURSOR.store(0, Ordering::Relaxed);
    }

    /// Snapshot the bench-internals diagnostic ticket log: the raw packed
    /// entries (`ordinal << 2 | selected << 1 | valid`; 0 = explicit invalid
    /// marker for a top-truncated ticket) plus the RAW write cursor,
    /// deliberately uncapped — a cursor above the log length means records
    /// were dropped past the cap. The loads are unsynchronized Relaxed
    /// reads, so a coherent per-scenario window requires reset before the
    /// scenario's threads spawn and snapshot after they join. Reject
    /// unsupported capture with `ticket_log_capture_supported` (the
    /// diagnostic hook does) before treating the window as usable evidence.
    #[cfg(feature = "bench-internals")]
    pub fn ticket_log_snapshot() -> ([u64; TICKET_LOG_CAP], u64) {
        let mut entries = [0u64; TICKET_LOG_CAP];
        for (slot, entry) in CONTROL_TICKET_LOG.iter().zip(entries.iter_mut()) {
            *entry = slot.load(Ordering::Relaxed);
        }
        (entries, CONTROL_TICKET_CURSOR.load(Ordering::Relaxed))
    }

    /// Whether a snapshot is fully supported capture: the raw cursor is
    /// within the cap (no dropped records) and every consumed entry carries
    /// the valid bit (no top-truncated ticket). Unsupported capture is
    /// rejected at the diagnostic boundary instead of masquerading as
    /// complete usable evidence.
    #[cfg(feature = "bench-internals")]
    pub fn ticket_log_capture_supported(entries: &[u64; TICKET_LOG_CAP], cursor: u64) -> bool {
        if cursor > TICKET_LOG_CAP as u64 {
            return false;
        }
        entries[..cursor as usize]
            .iter()
            .all(|entry| entry & 1 == 1)
    }

    /// Pack one diagnostic ticket record exactly as `record_control_ticket`
    /// stores it: `ordinal << 2 | selected << 1 | valid` for ordinals below
    /// 2^62 (lossless, valid bit set); any other ordinal is the explicit
    /// invalid marker 0. Pure value function — the diagnostic hooks expose
    /// it so tests bind to the production packing instead of duplicating it.
    #[cfg(feature = "bench-internals")]
    pub fn ticket_log_pack(ordinal: u64, selected: bool) -> u64 {
        if ordinal < (1u64 << 62) {
            (ordinal << 2) | (u64::from(selected) << 1) | 1
        } else {
            0
        }
    }

    /// Snapshot the parallel level log: per ticket slot the candidate's
    /// cadence level, or `0xFF` for a non-candidate. Unsynchronized Relaxed
    /// loads; coherent only under the same quiescence rules as the ticket log.
    #[cfg(feature = "bench-internals")]
    pub fn level_log_snapshot() -> [u8; TICKET_LOG_CAP] {
        let mut levels = [0u8; TICKET_LOG_CAP];
        for (slot, level) in CONTROL_LEVEL_LOG.iter().zip(levels.iter_mut()) {
            *level = slot.load(Ordering::Relaxed) as u8;
        }
        levels
    }

    /// Per-group cadence diagnostics in `[group][field]` order: eligible
    /// requests, agreements applied, disagreement resets, dropped agreements,
    /// current agreement run. Independent loads; not a coherent snapshot.
    #[cfg(feature = "bench-internals")]
    pub fn cadence_telemetry() -> [[u64; 5]; CONTROL_GROUP_COUNT] {
        let mut result = [[0; 5]; CONTROL_GROUP_COUNT];
        for group in 0..CONTROL_GROUP_COUNT {
            result[group] = [
                CADENCE_ELIGIBLE[group].load(Ordering::Relaxed),
                CADENCE_AGREED[group].load(Ordering::Relaxed),
                CADENCE_RESETS[group].load(Ordering::Relaxed),
                CADENCE_AGREE_DROPPED[group].load(Ordering::Relaxed),
                u64::from(CADENCE[group].run()),
            ];
        }
        result
    }

    /// Candidates (`[0]`) and selected controls (`[1]`) per `[group][level]`.
    /// Independent loads; not a coherent snapshot.
    #[cfg(feature = "bench-internals")]
    pub fn cadence_level_counters() -> [[[u64; CADENCE_LEVELS]; CONTROL_GROUP_COUNT]; 2] {
        let mut result = [[[0; CADENCE_LEVELS]; CONTROL_GROUP_COUNT]; 2];
        for (index, (candidate, selection)) in CADENCE_CANDIDATES_BY_LEVEL
            .iter()
            .zip(CADENCE_SELECTIONS_BY_LEVEL.iter())
            .enumerate()
        {
            let (group, level) = (index / CADENCE_LEVELS, index % CADENCE_LEVELS);
            result[0][group][level] = candidate.load(Ordering::Relaxed);
            result[1][group][level] = selection.load(Ordering::Relaxed);
        }
        result
    }

    /// Pin one group's cadence level for tests (`None` releases the pin).
    /// An out-of-range group is ignored. Call it while no control decisions
    /// are in flight.
    #[cfg(feature = "bench-internals")]
    pub fn cadence_pin(group: usize, level: Option<u32>) {
        if group < CONTROL_GROUP_COUNT {
            CADENCE[group].pin(level);
        }
    }

    /// Pure diagnostic passthrough of the oracle decision for a raw
    /// ordinal at a cadence level (a candidate that is also live).
    #[cfg(feature = "bench-internals")]
    pub fn control_select_for_ordinal(ordinal: u64, level: u32) -> bool {
        LargeThpCadence::select(CONTROL_SEED, ordinal, level)
    }

    // Callers: the AllocStats surface (alloc-global) and the bench-internals
    // dbg hook, both NUMA-out; the module itself only compiles under the
    // mechanism gate, so the attribute covers the remaining rows.
    #[cfg_attr(
        not(any(
            feature = "alloc-global",
            feature = "bench-internals",
            feature = "numa-aware"
        )),
        allow(dead_code)
    )]
    /// Conflicting first-config tuple publications so far (a differing tuple
    /// found already published, or one still being published, at heap
    /// materialisation). Backs `AllocStats::thp_tuple_conflicts` and
    /// `AllocCore::dbg_thp_tuple_conflicts()`; identical re-publications add
    /// none, and runtime setter publications are versioned updates, not
    /// counted here. Separate from `config_conflicts_total()`, which counts
    /// per-heap re-claim/fallback large-cache/pool policy mismatches only.
    pub fn conflicts() -> u64 {
        THP_TUPLE_CONFLICTS.load(Ordering::Relaxed)
    }

    /// The process-wide budget ledger.
    pub fn ledger() -> &'static ThpBudgetLedger {
        &LEDGER
    }

    /// Record `bytes` charged to the ledger.
    pub fn note_charged(bytes: usize) {
        THP_CHARGED_TOTAL.fetch_add(bytes as u64, Ordering::Relaxed);
    }

    /// Record `bytes` given back to the ledger.
    pub fn note_returned(bytes: usize) {
        THP_RETURNED_TOTAL.fetch_add(bytes as u64, Ordering::Relaxed);
    }

    /// Record `bytes` the kernel accepted advice for.
    pub fn note_advised(bytes: usize) {
        THP_ADVISED_BYTES_TOTAL.fetch_add(bytes as u64, Ordering::Relaxed);
    }

    fn origin_index(origin: ReservationOrigin) -> usize {
        match origin {
            ReservationOrigin::Alloc => 0,
            ReservationOrigin::ReallocMove => 1,
        }
    }

    /// Record one POSITIVE fresh-advice attempt by `origin`, together with
    /// the bytes submitted to that call: the exact byte length REQUESTED
    /// from the advice wrapper (the `given` length handed to it), counted at
    /// attempt time before the outcome is known. This counts wrapper calls
    /// and requested bytes, not necessarily kernel entries or bytes the
    /// kernel accepted: the wrapper validates its arguments (and a fault
    /// injector may fail it) before any syscall. Acceptance is accounted
    /// separately by [`note_advised`](Self::note_advised); budget reservation
    /// by the ledger. Origin-filtered mappings, cache hits and in-place
    /// growth never reach this site. Diagnostic only.
    pub fn note_fresh_advice_attempt(origin: ReservationOrigin, submitted_bytes: usize) {
        let index = Self::origin_index(origin);
        FRESH_ADVICE_ATTEMPTS[index].fetch_add(1, Ordering::Relaxed);
        FRESH_ADVICE_SUBMITTED_BYTES[index].fetch_add(submitted_bytes as u64, Ordering::Relaxed);
    }

    /// Bench-internals read-only diagnostic snapshot of the per-origin
    /// positive fresh-advice counters, `[origin][field]` order:
    /// `[..][0]` = advice-wrapper attempts, `[..][1]` = submitted bytes
    /// (bytes requested from the wrapper at attempt time, see
    /// [`note_fresh_advice_attempt`](Self::note_fresh_advice_attempt)).
    /// Index 0 = `Alloc`, 1 = `ReallocMove`. Relaxed loads; independent
    /// counters, not a coherent snapshot. Touches no metadata and no raw
    /// pointers.
    #[cfg(feature = "bench-internals")]
    pub fn dbg_fresh_advice_telemetry() -> [[u64; 2]; 2] {
        [
            [
                FRESH_ADVICE_ATTEMPTS[0].load(Ordering::Relaxed),
                FRESH_ADVICE_SUBMITTED_BYTES[0].load(Ordering::Relaxed),
            ],
            [
                FRESH_ADVICE_ATTEMPTS[1].load(Ordering::Relaxed),
                FRESH_ADVICE_SUBMITTED_BYTES[1].load(Ordering::Relaxed),
            ],
        ]
    }

    // Production readers are only the bench-internals dbg total hooks; the
    // write side is live under the mechanism gate.
    #[cfg_attr(not(feature = "bench-internals"), allow(dead_code))]
    /// Total bytes charged.
    pub fn charged_total() -> u64 {
        THP_CHARGED_TOTAL.load(Ordering::Relaxed)
    }

    #[cfg_attr(not(feature = "bench-internals"), allow(dead_code))]
    /// Total bytes returned.
    pub fn returned_total() -> u64 {
        THP_RETURNED_TOTAL.load(Ordering::Relaxed)
    }

    #[cfg_attr(not(feature = "bench-internals"), allow(dead_code))]
    /// Total bytes the kernel accepted advice for.
    pub fn advised_bytes_total() -> u64 {
        THP_ADVISED_BYTES_TOTAL.load(Ordering::Relaxed)
    }
}

/// Bump `counters[group]`. The helper takes a VALIDATED group index; byte-
/// size classification happens at the callers via [`group_index`]. Fail
/// closed: diagnostics never panic and never index out of bounds.
fn note_group_counter(counters: &[AtomicU64; CONTROL_GROUP_COUNT], group: usize, amount: u64) {
    debug_assert!(group < CONTROL_GROUP_COUNT);
    // Fail closed: diagnostics never panic and never index out of bounds.
    if group < CONTROL_GROUP_COUNT {
        counters[group].fetch_add(amount, Ordering::Relaxed);
    }
}

fn group_index(request_size: usize) -> usize {
    LargeThpRequestGroup::of_bytes(request_size as u64).index()
}

/// Bump the flat `[group * CADENCE_LEVELS + level]` diagnostic counter. Fail
/// closed: an out-of-range group or level is ignored, never indexed.
#[cfg(feature = "bench-internals")]
fn note_level_counter(
    counters: &[AtomicU64; CONTROL_GROUP_COUNT * CADENCE_LEVELS],
    group: usize,
    level: u32,
) {
    debug_assert!(group < CONTROL_GROUP_COUNT && (level as usize) < CADENCE_LEVELS);
    if group < CONTROL_GROUP_COUNT && (level as usize) < CADENCE_LEVELS {
        counters[group * CADENCE_LEVELS + level as usize].fetch_add(1, Ordering::Relaxed);
    }
}

/// Record one consumed control ticket into the bench-internals diagnostic
/// log. Exactly one Relaxed cursor fetch_add and, inside the cap, one Relaxed
/// ticket-slot store plus one Relaxed level-slot store per call; the stored
/// ticket is [`ThpRuntime::ticket_log_pack`] — the fail-closed packing whose
/// valid bit makes a top-truncated ticket machine-detectable and rejected by
/// the diagnostic hook instead of masquerading as usable evidence. The level
/// slot holds the candidate's cadence level or [`NO_LEVEL`]. Never gates
/// allocator behavior.
#[cfg(feature = "bench-internals")]
fn record_control_ticket(ordinal: u64, selected: bool, level: u64) {
    let slot = CONTROL_TICKET_CURSOR.fetch_add(1, Ordering::Relaxed);
    if slot < TICKET_LOG_CAP as u64 {
        CONTROL_TICKET_LOG[slot as usize].store(
            ThpRuntime::ticket_log_pack(ordinal, selected),
            Ordering::Relaxed,
        );
        CONTROL_LEVEL_LOG[slot as usize].store(level, Ordering::Relaxed);
    }
}
