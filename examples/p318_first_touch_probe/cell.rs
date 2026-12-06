//! `Cell` definitions for the p318 first-touch probe (FILE-PER-EXPORT:
//! this file exposes ONLY the `Cell` public type and its associated
//! page-count constants; `Mapped` lives in `mapped.rs`).
//!
//! - `small143`      — 143 × 4096 B pages, `MADV_NOHUGEPAGE`, cold touch in timer.
//! - `huge1`         — 2 MiB-aligned inner region (from a 2 MiB + 2 MiB
//!   mapping), `MADV_HUGEPAGE`, exactly ONE volatile write in timer.
//! - `resident143`   — control for `small143`: same mapping + advice,
//!   PRE-TOUCHED before the timer.
//! - `resident_huge1`— control for `huge1`: same mapping + advice, all
//!   512 pages PRE-TOUCHED before the timer.

use super::ffi::{MADV_HUGEPAGE, MADV_NOHUGEPAGE};

/// 143 pages of 4 KiB for the small cells.
pub const SMALL_PAGES: usize = 143;
/// Standard page size.
pub const PAGE: usize = 4096;
/// Huge-page size (x86_64 / common THP size).
pub const HUGE: usize = 2 * 1024 * 1024;
/// Pages in one huge cell region (`HUGE / PAGE`).
pub const HUGE_PAGES: usize = HUGE / PAGE;

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Cell {
    Small143,
    Huge1,
    Resident143,
    ResidentHuge1,
}

impl Cell {
    pub fn parse(arg: &str) -> Option<Cell> {
        match arg {
            "small143" => Some(Cell::Small143),
            "huge1" => Some(Cell::Huge1),
            "resident143" => Some(Cell::Resident143),
            "resident_huge1" => Some(Cell::ResidentHuge1),
            _ => None,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Cell::Small143 => "small143",
            Cell::Huge1 => "huge1",
            Cell::Resident143 => "resident143",
            Cell::ResidentHuge1 => "resident_huge1",
        }
    }

    /// Page-count field: 143 for the small cells, 512 (one 2 MiB region)
    /// for the huge cells. NOTE: `huge1` performs only ONE of these 512
    /// possible first touches — see `Cell::touches`.
    pub fn pages(self) -> usize {
        match self {
            Cell::Small143 | Cell::Resident143 => SMALL_PAGES,
            Cell::Huge1 | Cell::ResidentHuge1 => HUGE_PAGES,
        }
    }

    /// Volatile writes performed INSIDE the timer: 143 (one per 4 KiB
    /// page) for the small cells, exactly 1 (one fixed offset) for `huge1`
    /// and `resident_huge1` (the huge backing was obtained by the
    /// pre-timer pretouch / activation oracle, so the timer measures a
    /// single already-backed write).
    pub fn touches(self) -> usize {
        match self {
            Cell::Small143 | Cell::Resident143 => SMALL_PAGES,
            Cell::Huge1 | Cell::ResidentHuge1 => 1,
        }
    }

    pub fn advice(self) -> i32 {
        match self {
            Cell::Small143 | Cell::Resident143 => MADV_NOHUGEPAGE,
            Cell::Huge1 | Cell::ResidentHuge1 => MADV_HUGEPAGE,
        }
    }

    pub fn is_control(self) -> bool {
        matches!(self, Cell::Resident143 | Cell::ResidentHuge1)
    }

    pub fn is_huge(self) -> bool {
        matches!(self, Cell::Huge1 | Cell::ResidentHuge1)
    }
}
