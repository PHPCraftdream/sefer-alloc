//! Fixed scalar event encoding; syntax/geometry checks do not authenticate events.
#![forbid(unsafe_code)]

/// Inert diagnostic event. No integer is converted to a pointer or dereferenced.
/// Modes are Off=0, Always=1, Auto=2; groups use requested-byte MiB boundaries.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct AdviceEvent {
    words: [u64; 7],
}

impl AdviceEvent {
    /// Version 2 added the release cause and the usable size to RELEASED events.
    pub const ENCODING_VERSION: u32 = 2;
    pub const FRESH: u8 = 1;
    pub const ACCEPTED: u8 = 2;
    pub const RELEASED: u8 = 3;
    pub const UNKNOWN_ADVICE: u8 = 4;
    pub const TAG: usize = 0;
    pub const RESERVATION: usize = 1;
    pub const RESERVATION_LEN: usize = 2;
    pub const USABLE: usize = 3;
    pub const USABLE_LEN: usize = 4;
    pub const REQUESTED: usize = 5;
    /// Fresh: configured minimum; accepted/unknown: actual/attempted advice bytes.
    pub const VALUE: usize = 6;
    const THRESHOLD_ELIGIBLE: u64 = 1 << 8;
    const CONFIRMED: u64 = 1 << 9;
    const RELEASE_MARKED: u64 = 1 << 10;
    const LARGE_RELEASE: u64 = 1 << 11;
    /// P422/task #391: RELEASED events carry a three-bit owner release-cause
    /// tag in bits 12–14 of `words[0]`. `0` = unspecified (every legacy
    /// release encodes identically to the version-1 shape). The tag is a
    /// separate quantity from `RESERVATION_LEN` (`words[2]`, the captured
    /// mapping length): the length stays the authoritative geometry word and
    /// the cause never aliases it. `words[4]` (previously always `0` on
    /// RELEASED events; `words[3]` is the release-begin marker slot) carries
    /// the releasing owner's reported usable size,
    /// `0` = unreported — again kept DISTINCT from the mapping length.
    /// Only the opaque caller-supplied cause tags `0..=4` are valid on the
    /// wire; reserved tags `5..=7` are rejected by the constructors and the
    /// decoder alike.
    pub const RELEASE_CAUSE_SHIFT: u32 = 12;
    const RELEASE_CAUSE_MASK: u64 = 0x7;
    /// Private OS protocol bound: the three-bit wire range accepts the opaque
    /// caller-supplied tags `0..=4`; `0` = unspecified. Anything above this
    /// bound is reserved on the wire and rejected/ignored exactly like any
    /// other reserved tag.
    pub(crate) const MAX_RELEASE_CAUSE: u8 = 4;
    /// RELEASED events store the owner-reported usable size in the (formerly
    /// always-zero) `words[4]` slot. (`words[3]` is already the release-begin
    /// marker slot — `RELEASE_BEGIN == USABLE == 3` — so it cannot host the
    /// usable size; index 4 is unused/zero on every RELEASED event.) Kept
    /// DISTINCT from `words[RESERVATION_LEN]`, the captured mapping length.
    pub const RELEASE_USABLE: usize = 4;
    pub const RELEASE_BEGIN: usize = 3;

    fn group_of(requested: u64) -> u64 {
        match requested / (1024 * 1024) {
            0 => 0,
            1..=7 => 1,
            8..=31 => 2,
            32..=127 => 3,
            128..=511 => 4,
            _ => 5,
        }
    }

    fn mapping(values: [usize; 6], kind: u8, mode: u8) -> Result<Self, &'static str> {
        let [reservation, reservation_len, usable, usable_len, requested, value] = values;
        let end = reservation
            .checked_add(reservation_len)
            .ok_or("event reservation overflow")?;
        let usable_end = usable
            .checked_add(usable_len)
            .ok_or("event usable span overflow")?;
        if reservation == 0
            || reservation_len == 0
            || usable_len == 0
            || requested == 0
            || usable < reservation
            || usable_end > end
            || requested > usable_len
            || mode > 2
        {
            return Err("invalid advice event geometry or mode");
        }
        if kind != Self::FRESH && (mode == 0 || value == 0 || value > usable_len) {
            return Err("invalid advised event extent or mode");
        }
        let mut words = [0; 7];
        for (destination, value) in words[1..].iter_mut().zip(values) {
            *destination = u64::try_from(value).map_err(|_| "event integer conversion overflow")?;
        }
        words[0] = u64::from(kind)
            | (Self::group_of(words[Self::REQUESTED]) << 3)
            | (u64::from(mode) << 6);
        // Threshold eligibility is separate from mode: Off never emits acceptance.
        if kind == Self::FRESH && requested >= value {
            words[0] |= Self::THRESHOLD_ELIGIBLE;
        }
        Ok(Self { words })
    }

    pub fn fresh(
        reservation: usize,
        reservation_len: usize,
        usable: usize,
        usable_len: usize,
        requested: usize,
        minimum: usize,
        mode: u8,
    ) -> Result<Self, &'static str> {
        Self::mapping(
            [
                reservation,
                reservation_len,
                usable,
                usable_len,
                requested,
                minimum,
            ],
            Self::FRESH,
            mode,
        )
    }

    pub fn accepted(
        reservation: usize,
        reservation_len: usize,
        usable: usize,
        usable_len: usize,
        requested: usize,
        advised: usize,
        mode: u8,
    ) -> Result<Self, &'static str> {
        Self::mapping(
            [
                reservation,
                reservation_len,
                usable,
                usable_len,
                requested,
                advised,
            ],
            Self::ACCEPTED,
            mode,
        )
    }

    pub fn unknown_advice(
        reservation: usize,
        reservation_len: usize,
        usable: usize,
        usable_len: usize,
        requested: usize,
        attempted: usize,
        mode: u8,
    ) -> Result<Self, &'static str> {
        Self::mapping(
            [
                reservation,
                reservation_len,
                usable,
                usable_len,
                requested,
                attempted,
            ],
            Self::UNKNOWN_ADVICE,
            mode,
        )
    }

    pub fn released(
        reservation: usize,
        reservation_len: usize,
        confirmed: bool,
    ) -> Result<Self, &'static str> {
        if reservation == 0
            || reservation_len == 0
            || reservation.checked_add(reservation_len).is_none()
        {
            return Err("invalid release event geometry");
        }
        Ok(Self {
            words: [
                u64::from(Self::RELEASED) | if confirmed { Self::CONFIRMED } else { 0 },
                u64::try_from(reservation).map_err(|_| "event address conversion overflow")?,
                u64::try_from(reservation_len).map_err(|_| "event length conversion overflow")?,
                0,
                0,
                0,
                0,
            ],
        })
    }

    /// Native release marker is sampled before the consuming VM attempt. It is
    /// an event-position hint, not a timestamp or permission to retry a release.
    /// Version-2 RELEASED event: additionally records the owner-supplied
    /// release-cause tag and the owner-reported `usable_size` (both distinct
    /// from `reservation_len`, which remains the captured mapping length).
    /// `usable_size == 0` / `cause == 0` reproduce the version-1 words
    /// exactly, so version-1 events remain valid, decodable encodings.
    /// Valid causes are `0..=4`; reserved tags `5..=7` are rejected.
    pub fn released_at_tagged(
        reservation: usize,
        reservation_len: usize,
        confirmed: bool,
        begin: u64,
        usable_size: usize,
        cause: u8,
    ) -> Result<Self, &'static str> {
        if begin > 65536 {
            return Err("release marker exceeds capture bound");
        }
        if cause > Self::MAX_RELEASE_CAUSE {
            return Err("reserved release cause tag");
        }
        let usable = u64::try_from(usable_size).map_err(|_| "event integer conversion overflow")?;
        let mut event = Self::released(reservation, reservation_len, confirmed)?;
        event.words[0] |= Self::RELEASE_MARKED | (u64::from(cause) << Self::RELEASE_CAUSE_SHIFT);
        event.words[Self::RELEASE_BEGIN] = begin;
        event.words[Self::RELEASE_USABLE] = usable;
        Ok(event)
    }

    /// The same with the unspecified cause (the version-1 words).
    pub fn released_at(
        reservation: usize,
        reservation_len: usize,
        confirmed: bool,
        begin: u64,
    ) -> Result<Self, &'static str> {
        Self::released_at_tagged(reservation, reservation_len, confirmed, begin, 0, 0)
    }

    pub fn large_released_at_tagged(
        reservation: usize,
        len: usize,
        confirmed: bool,
        begin: u64,
        usable_size: usize,
        cause: u8,
    ) -> Result<Self, &'static str> {
        let mut event =
            Self::released_at_tagged(reservation, len, confirmed, begin, usable_size, cause)?;
        event.words[0] |= Self::LARGE_RELEASE;
        Ok(event)
    }

    /// The same with the unspecified cause (the version-1 words).
    pub fn large_released_at(
        reservation: usize,
        len: usize,
        confirmed: bool,
        begin: u64,
    ) -> Result<Self, &'static str> {
        Self::large_released_at_tagged(reservation, len, confirmed, begin, 0, 0)
    }

    pub const fn large_release(self) -> bool {
        self.words[0] & Self::LARGE_RELEASE != 0
    }

    pub fn release_begin(self) -> Option<u64> {
        if self.kind() == Self::RELEASED && self.words[0] & Self::RELEASE_MARKED != 0 {
            Some(self.words[Self::RELEASE_BEGIN])
        } else {
            None
        }
    }

    /// Strict inverse of `words`: reserved bits, unused fields and false group or
    /// eligibility labels reject rather than normalizing a malformed event.
    pub fn from_words(words: [u64; 7]) -> Result<Self, &'static str> {
        let mut values = [0usize; 6];
        for (value, encoded) in values.iter_mut().zip(&words[1..]) {
            *value = usize::try_from(*encoded).map_err(|_| "event exceeds native integer width")?;
        }
        let kind = u8::try_from(words[0] & 7).map_err(|_| "invalid event kind")?;
        let mode = u8::try_from((words[0] >> 6) & 3).map_err(|_| "invalid event mode")?;
        let canonical = match kind {
            Self::FRESH | Self::ACCEPTED | Self::UNKNOWN_ADVICE => {
                Self::mapping(values, kind, mode)?
            }
            Self::RELEASED => {
                // Only the causes `0..=4` are valid — reserved tags `5..=7`
                // reject the event rather than normalize it.
                let (cause, usable) = {
                    let cause = u8::try_from(
                        (words[0] >> Self::RELEASE_CAUSE_SHIFT) & Self::RELEASE_CAUSE_MASK,
                    )
                    .map_err(|_| "invalid release cause tag")?;
                    if cause > Self::MAX_RELEASE_CAUSE {
                        return Err("reserved release cause tag");
                    }
                    let usable = usize::try_from(words[Self::RELEASE_USABLE])
                        .map_err(|_| "event exceeds native integer width")?;
                    (cause, usable)
                };
                if words[0] & Self::RELEASE_MARKED != 0 {
                    if words[0] & Self::LARGE_RELEASE != 0 {
                        {
                            Self::large_released_at_tagged(
                                values[0],
                                values[1],
                                words[0] & Self::CONFIRMED != 0,
                                words[Self::RELEASE_BEGIN],
                                usable,
                                cause,
                            )?
                        }
                    } else {
                        {
                            Self::released_at_tagged(
                                values[0],
                                values[1],
                                words[0] & Self::CONFIRMED != 0,
                                words[Self::RELEASE_BEGIN],
                                usable,
                                cause,
                            )?
                        }
                    }
                } else {
                    Self::released(values[0], values[1], words[0] & Self::CONFIRMED != 0)?
                }
            }
            _ => return Err("unknown advice event tag"),
        };
        if canonical.words != words {
            return Err("noncanonical advice event encoding");
        }
        Ok(canonical)
    }

    pub const fn words(self) -> [u64; 7] {
        self.words
    }
    pub fn kind(self) -> u8 {
        u8::try_from(self.words[0] & 7).expect("validated three-bit tag")
    }
    pub fn group(self) -> Option<usize> {
        if self.kind() == Self::RELEASED {
            None
        } else {
            Some(usize::try_from((self.words[0] >> 3) & 7).expect("validated three-bit group"))
        }
    }
    pub fn mode(self) -> Option<u8> {
        if self.kind() == Self::RELEASED {
            None
        } else {
            Some(u8::try_from((self.words[0] >> 6) & 3).expect("validated two-bit mode"))
        }
    }
    pub const fn threshold_eligible(self) -> bool {
        self.words[0] & Self::THRESHOLD_ELIGIBLE != 0
    }
    pub const fn confirmed_release(self) -> bool {
        self.words[0] & Self::CONFIRMED != 0
    }

    /// P422/task #391: the owner release-cause tag of a RELEASED event
    /// (`0` = unspecified). Diagnostic attribution only; never affects policy.
    pub const fn release_cause(self) -> u8 {
        ((self.words[0] >> Self::RELEASE_CAUSE_SHIFT) & Self::RELEASE_CAUSE_MASK) as u8
    }

    /// P422/task #391: the owner-reported physical `usable_size` of a
    /// RELEASED event (`0` = unreported). Kept DISTINCT from
    /// `words[RESERVATION_LEN]` (the captured mapping length) and from the
    /// cause tag; bookkeeping quantity, not proof of native release.
    pub const fn release_usable(self) -> u64 {
        self.words[Self::RELEASE_USABLE]
    }
}
