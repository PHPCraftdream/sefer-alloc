//! PURE P604/D1 smaps machinery for the tail diagnostic (moved verbatim
//! from `tail_diag.rs`, round 2): the pure D1 census parser, the P604
//! Variant-B fold (cross-table cells, top-K examples, VMA order check),
//! and the pure `cells_match_bins` oracle. NO I/O, NO module state, NO
//! `cfg` gate — every item here is a pure function of its input text.
//!
//! Units: bin edges are bytes (2/4/8/16 MiB); `rss_kib`/`anon_huge_kib`
//! are KiB as printed by the kernel; K-list `start`/`size` are BYTES
//! (VMA header) and the `*_mod_2mib` values are those bytes mod 2 MiB.
//!
//! THPeligible parsing (kernel 6.8 may print out-of-range values, e.g.
//! `THPeligible: 9`): an unparseable token or a value outside {0,1}
//! classifies the VMA as eligibility state 2 ("unknown") — NEVER an
//! error, so a strange `THPeligible` value cannot fail the run.
//!
//! Off Linux this module compiles unchanged (it is pure and ungated);
//! the Linux readers and the JSON emission live in `tail_diag.rs`.
#![allow(dead_code, unused_variables)]

/// Bin labels of the D1 census, ascending by VMA size (bytes edges:
/// 2/4/8/16 MiB).
pub(super) const BIN_LABELS: [&str; 5] = ["lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib"];
const BIN_EDGES: [u64; 5] = [0, 2 << 20, 4 << 20, 8 << 20, 16 << 20];
pub(super) const TWO_MIB: u64 = 2 << 20; // K-list start/size are BYTES; mods = % 2 MiB

/// P604 Variant-B classes (§4; BOTH flags ⇒ `nh`) and THPeligible states.
pub(super) const CLASS_LABELS: [&str; 3] = ["none", "hg", "nh"]; // class index = none/hg/nh
pub(super) const ELIG_LABELS: [&str; 3] = ["0", "1", "unknown"];
/// K examples of VMAs with the largest non-THP Rss (design §5.2).
const K_EXAMPLES: usize = 8;
pub(super) const CELL_CLASSES: usize = 3;
pub(super) const CELL_ELIGS: usize = 3;
const CELLS: usize = 5 * CELL_CLASSES * CELL_ELIGS;
/// One cell = `[mappings, rss_kib, anon_huge_kib, hg_anon_huge_zero]`.
type CellSums = [u64; 4];

pub(super) fn cell(d: &VmaDetail, b: usize, cl: usize, el: usize) -> &CellSums {
    &d.cells[(b * CELL_CLASSES + cl) * CELL_ELIGS + el]
}

/// K example VMA (§5.2): (start_B, size_B, class, elig, rss_kib, ah_kib,
/// prev_hg) — start/size BYTES, rss/ah KiB (D1 units, design §5.2).
pub(super) struct VmaExample(
    pub(super) u64,
    pub(super) u64,
    pub(super) usize,
    pub(super) usize,
    pub(super) u64,
    pub(super) u64,
    pub(super) bool,
);

/// P604 Variant-B detail accumulated alongside the D1 bins (§5).
pub(super) struct VmaDetail {
    cells: [CellSums; CELLS],
    /// VMAs carrying BOTH `hg` and `nh` (scalar; classified `nh`).
    pub(super) double_flag_vmas: u64,
    pub(super) examples: Vec<VmaExample>,
}

/// Oracle (§7.1): per-bin cell sums (mappings, Rss, AnonHugePages) must
/// equal the D1 bin totals; a parser bug shows as `false` in the JSON.
pub(super) fn cells_match_bins(c: &Census) -> bool {
    (0..BIN_LABELS.len()).all(|b| {
        let bin = &c.bins[b];
        let (m, r, a) = (0..CELL_CLASSES)
            .flat_map(|cl| (0..CELL_ELIGS).map(move |el| cell(&c.detail, b, cl, el)))
            .fold((0u64, 0u64, 0u64), |(m, r, a), c| {
                (m + c[0], r + c[1], a + c[2])
            });
        (m, r, a) == (bin.mappings, bin.rss_kib, bin.anon_huge_kib)
    })
}

/// One D1 census bin.
pub(super) struct Bin {
    pub(super) mappings: u64,
    pub(super) rss_kib: u64,
    pub(super) anon_huge_kib: u64,
    pub(super) hg: u64,
    pub(super) nh: u64,
}

impl Bin {
    const fn new() -> Self {
        Self {
            mappings: 0,
            rss_kib: 0,
            anon_huge_kib: 0,
            hg: 0,
            nh: 0,
        }
    }
}

/// One EXCLUDED mapping category (named specials / file-backed): mapping
/// count and summed `Rss` only (fail-closed on a missing `Rss` line;
/// `AnonHugePages`/`VmFlags` are not required for these categories).
pub(super) struct Excluded {
    pub(super) mappings: u64,
    pub(super) rss_kib: u64,
}

impl Excluded {
    const fn new() -> Self {
        Self {
            mappings: 0,
            rss_kib: 0,
        }
    }
}

/// One D1 census snapshot: the anonymous-allocator bins plus the two
/// excluded categories, so the total census RSS is comparable with the D5
/// rollup RSS (`rss_gap_pct`).
pub(super) struct Census {
    pub(super) bins: [Bin; 5],
    pub(super) named_special: Excluded,
    pub(super) file_backed: Excluded,
    /// P604 Variant-B cross-table (additive; existing fields untouched).
    pub(super) detail: VmaDetail,
}

impl Census {
    pub(super) fn total_rss_kib(&self) -> u64 {
        self.bins.iter().map(|b| b.rss_kib).sum::<u64>()
            + self.named_special.rss_kib
            + self.file_backed.rss_kib
    }
}

/// Classification of a VMA header pathname (the ENTIRE remainder of the
/// header line after the inode field; the kernel does not quote it, so an
/// internal space is part of the name — classification is PREFIX-based
/// only). ANONYMOUS (`true`) when the pathname is absent, or starts exactly
/// `[anon:` or `[anon_shmem:` (this includes e.g. `[anon:name with space]`).
/// Any other bracketed name (`[heap]`, `[stack]`, `[vdso]`, `[vvar]`,
/// `[vsyscall]`, `[stack:...]` and unknown bracketed specials) is a named
/// special; every other pathname is file-backed.
fn is_anon_pathname(pathname: Option<&str>) -> bool {
    match pathname {
        None => true,
        Some(p) => p.starts_with("[anon:") || p.starts_with("[anon_shmem:"),
    }
}

/// Parse one smaps VMA header line WITHOUT splitting on the pathname's
/// internal spaces: the first five header fields (range/perms/offset/dev/
/// inode) are whitespace-separated, and the ENTIRE remainder after the inode
/// is the pathname (boundary-trimmed only). Returns `Some((start, end,
/// pathname))` when the line is a VMA header; `pathname` is `None` when the
/// remainder is empty.
fn parse_vma_header(line: &str) -> Option<(u64, u64, Option<&str>)> {
    // splitn(6) keeps the 6th part byte-exact (including internal spaces);
    // fewer than 6 parts means the line is a key-value line, not a header.
    let mut parts = line.splitn(6, char::is_whitespace);
    let range = parts.next()?;
    let perms = parts.next()?;
    let offset = parts.next()?;
    let dev = parts.next()?;
    let inode = parts.next()?;
    // CRITICAL: a no-pathname anonymous VMA header ends right after the
    // inode, so splitn(6) yields exactly FIVE parts (splitn never emits a
    // trailing empty part); default the pathname to "" in that case — the
    // empty string classifies as anonymous. For a header WITH a pathname,
    // the 6th part is the ENTIRE remainder, byte-exact (internal spaces
    // preserved); only leading separator whitespace is trimmed.
    let rest = parts.next().unwrap_or("");
    // Header plausibility: perms is the classic 4-char rwxp/s form, the
    // file offset is hex, the inode is decimal, and the range is two hex
    // numbers. Anything else is a key-value line.
    if perms.len() != 4 || u64::from_str_radix(offset, 16).is_err() || inode.parse::<u64>().is_err()
    {
        return None;
    }
    if !dev.contains(':') {
        return None;
    }
    let (s, e) = range.split_once('-')?;
    let s = u64::from_str_radix(s, 16).ok()?;
    let e = u64::from_str_radix(e, 16).ok()?;
    let pathname = rest.trim_start();
    Some((
        s,
        e,
        if pathname.is_empty() {
            None
        } else {
            Some(pathname)
        },
    ))
}

/// Bin index of a VMA size (bytes edges: 2/4/8/16 MiB).
fn size_bin(size: u64) -> usize {
    let mut b = 4;
    for (i, edge) in BIN_EDGES.iter().enumerate().rev() {
        if size >= *edge {
            b = i;
            break;
        }
    }
    b
}

/// PURE D1 parser (no I/O, no cfg gate): parse the full text of
/// `/proc/self/smaps` into a [`Census`]. Anonymous-allocator VMAs are binned
/// by size; named specials and file-backed VMAs are counted in their
/// excluded categories. Fail-closed: an anonymous VMA block without ALL of
/// `Rss`/`AnonHugePages`/`VmFlags` is an error; an excluded block without
/// `Rss` is an error. No per-line heap allocation for the binning itself.
/// A `THPeligible:` value that is unparseable or outside {0,1} classifies
/// as state 2 ("unknown") and is NOT an error (see the module header).
pub(super) fn parse_smaps(text: &str) -> Result<Census, String> {
    let mut bins = [Bin::new(), Bin::new(), Bin::new(), Bin::new(), Bin::new()];
    let mut named_special = Excluded::new();
    let mut file_backed = Excluded::new();
    let mut cells = [[0u64; 4]; CELLS];
    let mut double_flag_vmas = 0u64;
    let mut examples: Vec<VmaExample> = Vec::new();
    let mut prev_end: Option<u64> = None; // fail-closed order check (P604 §5.3(e))
    let mut prev_class_hg = false;
    // excluded_category: 0 = named special, 1 = file-backed; thp_eligible:
    // 0/1 parsed, 2 = unknown (init 2 at the header so a MISSING
    // `THPeligible:` line emits "unknown", never 0).
    #[derive(Default)]
    struct Acc {
        anon: bool,
        ex: u8,
        bin: usize,
        start: u64,
        end: u64,
        rss: u64,
        ah: u64,
        /// Bit 1 Rss, 2 AnonHugePages, 4 VmFlags, 8 hg, 16 nh.
        has: u8,
        thp_eligible: usize,
    }
    let mut cur: Option<Acc> = None;
    macro_rules! finish_cur {
        () => {
            if let Some(a) = cur.take() {
                if a.anon {
                    if a.has & 7 != 7 {
                        return Err(
                            "smaps: anonymous VMA missing mandatory Rss/AnonHugePages/VmFlags"
                                .to_string(),
                        );
                    }
                    bins[a.bin].mappings += 1;
                    bins[a.bin].rss_kib += a.rss;
                    bins[a.bin].anon_huge_kib += a.ah;
                    // Flag class: nh outranks hg; index = none/hg/nh (§4).
                    let class = 2.min((a.has & 8 != 0) as usize + ((a.has & 16 != 0) as usize) * 2);
                    let ci = (a.bin * CELL_CLASSES + class) * CELL_ELIGS + a.thp_eligible;
                    cells[ci][0] += 1;
                    cells[ci][1] += a.rss;
                    cells[ci][2] += a.ah;
                    cells[ci][3] += u64::from(class == 1 && a.ah == 0);
                    double_flag_vmas += u64::from(a.has & 24 == 24);
                    // Known D3 `live_peak` perturbation (as in P404): this
                    // per-VMA Vec push and the final top-K sort run under
                    // the census timer; the cost is declared, not denied.
                    examples.push(VmaExample(
                        a.start,
                        a.end - a.start,
                        class,
                        a.thp_eligible,
                        a.rss,
                        a.ah,
                        prev_class_hg,
                    ));
                    // prev_is_hg = the IMMEDIATE address predecessor is a hg
                    // anonymous VMA; set here, RESET below for
                    // non-anonymous VMAs (every header restarts the state).
                    prev_class_hg = class == 1;
                } else {
                    if a.has & 1 == 0 {
                        return Err("smaps: excluded VMA missing mandatory Rss".to_string());
                    }
                    // Non-anonymous VMAs also reset the bit.
                    prev_class_hg = false;
                    let slot = if a.ex == 0 {
                        &mut named_special
                    } else {
                        &mut file_backed
                    };
                    slot.mappings += 1;
                    slot.rss_kib += a.rss;
                }
            }
        };
    }
    for line in text.lines() {
        if let Some((s, e, pathname)) = parse_vma_header(line) {
            if prev_end.is_some_and(|p| s < p) {
                return Err(format!("smaps: VMA order violated at start {s:#x}"));
            }
            prev_end = Some(e);
            finish_cur!();
            let anon = is_anon_pathname(pathname);
            // Excluded category of a non-anonymous VMA: any bracketed name
            // (named special) is 0; a plain path is file-backed (1).
            let ex = if anon || pathname.is_some_and(|p| p.starts_with('[')) {
                0
            } else {
                1
            };
            let b = size_bin(e.saturating_sub(s));
            cur = Some(Acc {
                anon,
                ex,
                bin: b,
                start: s,
                end: e,
                thp_eligible: 2,
                ..Acc::default()
            });
            continue;
        }
        let Some(v) = cur.as_mut() else { continue };
        let mut it = line.split_whitespace();
        let first = it.next().unwrap_or("");
        let mut val = || {
            it.next()
                .and_then(|t| t.parse::<u64>().ok())
                .ok_or_else(|| format!("smaps: bad {first} line"))
        };
        match first {
            "Rss:" => {
                v.rss = val()?;
                v.has |= 1;
            }
            "AnonHugePages:" => {
                v.ah = val()?;
                v.has |= 2;
            }
            // THPeligible is ADVISORY (never fail the run on it): an
            // unparseable token or a value outside {0,1} (kernel 6.8 has
            // printed e.g. `THPeligible: 9`) classifies as 2 = "unknown".
            "THPeligible:" => {
                v.thp_eligible = match it.next().and_then(|s| s.parse::<u64>().ok()) {
                    Some(0) => 0,
                    Some(1) => 1,
                    _ => 2,
                };
            }
            "VmFlags:" => {
                let (anon, bin) = (v.anon, v.bin);
                if anon {
                    for f in it {
                        if f == "hg" {
                            bins[bin].hg += 1;
                            v.has |= 8;
                        } else if f == "nh" {
                            bins[bin].nh += 1;
                            v.has |= 16;
                        }
                    }
                }
                v.has |= 4;
            }
            _ => {}
        }
    }
    finish_cur!();
    let _ = prev_class_hg; // reads the final write (unused_assignments)

    // Top-K by non-THP Rss DESCENDING; ties = asc smaps order.
    examples.sort_by(|x, y| {
        y.4.saturating_sub(y.5)
            .cmp(&x.4.saturating_sub(x.5))
            .then(x.0.cmp(&y.0))
    });
    examples.truncate(K_EXAMPLES);
    Ok(Census {
        bins,
        named_special,
        file_backed,
        detail: VmaDetail {
            cells,
            double_flag_vmas,
            examples,
        },
    })
}
