#![cfg(feature = "carve-first")]

//! S0 (P621) source-scan test: the S0 classifier surface must exist ONLY
//! under `feature = "carve-first"` — no new symbol may appear on an
//! unguarded source line of the hot-path files, and the non-carve-first
//! call shapes must remain present verbatim (the pre-S0 signatures).
//!
//! Mechanism: read the source files relative to `CARGO_MANIFEST_DIR` (no
//! build, no run of allocator code) and enforce two invariants:
//!
//! 1. Every non-comment line mentioning an S0 classifier symbol (`saw_reuse`,
//!    `cond_pred::`, `dbg_carve_cond_`, `carve_cond_clear_heap`) must be
//!    guarded by a positive `carve-first` `#[cfg(...)]` attribute in one of
//!    three ways: (a) the marker line itself, or one of the two lines
//!    directly above it, is a `carve-first` `#[cfg(...)]` line (the S0
//!    cfg-pair convention: statement/expression-level gate, same shape as
//!    the pre-existing `tag`/`carve_first_selected` pairs); (b) the marker
//!    sits inside a brace-delimited item/block whose own attribute block —
//!    the contiguous `#[...]` attributes (single-line or multi-line tracked
//!    by delimiter balance) immediately above the declaration header —
//!    contains a `carve-first` `#[cfg(...)]` (e.g. a cfg-gated helper `fn`
//!    or `impl`), and every enclosing brace is checked innermost outwards;
//!    (c) the marker sits inside an inline block
//!    `#[cfg(... carve-first ...)] { ... }` or
//!    `#[cfg(... carve-first ...)] if ... { ... }`: the enclosing `{` is
//!    found by brace balance, its construct header is recovered the same
//!    way, and the attribute block directly above that header (or the header
//!    line itself) is checked. Negated gates
//!    (`not(feature = "carve-first")`) are NOT accepted as guards. A
//!    parameter-level `#[cfg(...)]` inside a fn signature is not an item
//!    attribute and does not guard the fn body.
//! 2. The feature-off call shapes exist: `refill_magazine_slow_ordinary(c)`
//!    and `refill_magazine_slots(c, want)` (two-arg forms, i.e. WITHOUT the
//!    classifier out-param) appear in `hot.rs` / `batch.rs` — proof the
//!    cfg-pair discipline kept the default build's call sites intact.
//!
//! The scan is still source-based and deliberately conservative: comments
//! and string/char literals are stripped only for delimiter/brace balance;
//! a real cfg-state machine would duplicate the compiler. The acceptance
//! rules above are exact for the repo's S0 shapes (adjacent cfg pair, gated
//! fn/impl attribute blocks, inline cfg block/if) and reject a marker placed
//! in an ungated function body, so an edit that breaks the convention is red
//! here even though it might still compile.

use std::path::Path;

fn read(rel: &str) -> String {
    let manifest = env!("CARGO_MANIFEST_DIR");
    let p = Path::new(manifest).join(rel);
    std::fs::read_to_string(&p).unwrap_or_else(|e| panic!("cannot read {}: {e}", p.display()))
}

const MARKERS: [&str; 4] = [
    "saw_reuse",
    "cond_pred::",
    "dbg_carve_cond_",
    "carve_cond_clear_heap",
];

/// Strip line comments and string/char literal bodies for brace/delimiter
/// counting only.
fn strip_code(line: &str) -> String {
    let cs: Vec<char> = line.chars().collect();
    let mut out = String::with_capacity(line.len());
    let mut i = 0;
    while i < cs.len() {
        let c = cs[i];
        if c == '/' && i + 1 < cs.len() && cs[i + 1] == '/' {
            break;
        }
        if c == '"' {
            i += 1;
            while i < cs.len() {
                if cs[i] == '\\' {
                    i += 2;
                } else if cs[i] == '"' {
                    i += 1;
                    break;
                } else {
                    i += 1;
                }
            }
            continue;
        }
        if c == '\'' {
            if i + 2 < cs.len() && cs[i + 2] == '\'' {
                i += 3;
                continue;
            }
            if i + 3 < cs.len() && cs[i + 1] == '\\' && cs[i + 3] == '\'' {
                i += 4;
                continue;
            }
        }
        out.push(c);
        i += 1;
    }
    out
}

fn is_comment_or_blank(line: &str) -> bool {
    let t = line.trim();
    t.is_empty() || t.starts_with("//")
}

/// Positive `carve-first` cfg attribute text (rejects `not(feature =
/// "carve-first")`).
fn is_cfg_carve_first_text(text: &str) -> bool {
    let compact: String = text.chars().filter(|c| !c.is_whitespace()).collect();
    compact.contains("#[cfg(")
        && compact.contains("feature=\"carve-first\"")
        && !compact.contains("not(feature=\"carve-first\")")
}

fn line_is_cfg_carve_first(line: &str) -> bool {
    let t = line.trim_start();
    t.starts_with("#[cfg(") && is_cfg_carve_first_text(t)
}

fn delims_balanced(lines: &[&str], start: usize, end: usize) -> bool {
    let mut depth: i32 = 0;
    for line in &lines[start..end] {
        for ch in strip_code(line).chars() {
            match ch {
                '(' | '[' | '{' => depth += 1,
                ')' | ']' | '}' => {
                    depth -= 1;
                    if depth < 0 {
                        return false;
                    }
                }
                _ => {}
            }
        }
    }
    depth == 0
}

/// If a complete `#[...]` attribute ends at line `end - 1` (possibly spanning
/// several lines; the start line itself begins with `#[`), return its first
/// line index.
fn attr_ending_at(lines: &[&str], end: usize) -> Option<usize> {
    if end == 0 {
        return None;
    }
    let last = strip_code(lines[end - 1]);
    if !last.trim_end().ends_with(']') {
        return None;
    }
    let mut s = end;
    while s > 0 {
        s -= 1;
        let code = strip_code(lines[s]);
        let t = code.trim();
        if t.starts_with("#[") && delims_balanced(lines, s, end) {
            return Some(s);
        }
        if t.ends_with(';') || t.ends_with('{') || t.ends_with('}') {
            return None;
        }
    }
    None
}

/// Contiguous attribute block immediately above `head_start` contains a
/// positive `carve-first` cfg.
fn has_cfg_attr_above(lines: &[&str], head_start: usize) -> bool {
    let mut j = head_start;
    loop {
        while j > 0 && is_comment_or_blank(lines[j - 1]) {
            j -= 1;
        }
        if j == 0 {
            return false;
        }
        match attr_ending_at(lines, j) {
            Some(s) => {
                let text = lines[s..j].join("\n");
                if is_cfg_carve_first_text(&text) {
                    return true;
                }
                j = s;
            }
            None => return false,
        }
    }
}

/// Recover the first line of the declaration/statement header that owns the
/// block opening at `brace_line` (multi-line fn signatures included; a
/// preceding attribute line is a boundary, not part of the header).
fn construct_head_start(lines: &[&str], brace_line: usize) -> usize {
    let mut head = brace_line;
    loop {
        if head == 0 {
            return 0;
        }
        if is_comment_or_blank(lines[head - 1]) {
            return head;
        }
        if attr_ending_at(lines, head).is_some() {
            return head;
        }
        let code = strip_code(lines[head - 1]);
        let t = code.trim();
        if t.ends_with(';') || t.ends_with('{') || t.ends_with('}') {
            return head;
        }
        head -= 1;
    }
}

/// Indices of all `{` lines still open at the start of `marker_line`.
fn enclosing_braces(lines: &[&str], marker_line: usize) -> Vec<usize> {
    let mut stack = Vec::new();
    for (li, line) in lines.iter().enumerate().take(marker_line) {
        for ch in strip_code(line).chars() {
            if ch == '{' {
                stack.push(li);
            } else if ch == '}' {
                stack.pop();
            }
        }
    }
    stack
}

fn marker_is_guarded(lines: &[&str], i: usize) -> bool {
    // (a) marker line itself or one/two lines directly above it is a
    // carve-first cfg line.
    if line_is_cfg_carve_first(lines[i])
        || (i > 0 && line_is_cfg_carve_first(lines[i - 1]))
        || (i > 1 && line_is_cfg_carve_first(lines[i - 2]))
    {
        return true;
    }
    // (b) + (c): check every enclosing brace's construct attributes, from
    // the innermost block outwards.
    let stack = enclosing_braces(lines, i);
    for &b in stack.iter().rev() {
        let head = construct_head_start(lines, b);
        if has_cfg_attr_above(lines, head) {
            return true;
        }
        if line_is_cfg_carve_first(lines[head]) {
            return true;
        }
    }
    false
}

#[test]
fn p621_carve_first_s0_symbols_are_cfg_gated_and_default_shapes_kept() {
    let files = [
        "crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/alloc_core_small_refill_impl.rs",
        "crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs",
        "crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs",
        "crates/core/sefer-registry/src/registry/heap_core/alloc/batch.rs",
        "crates/core/sefer-registry/src/registry/heap_registry/claim.rs",
        "src/global/sefer_alloc/diag.rs",
    ];

    let mut violations = Vec::new();
    for rel in files {
        let src = read(rel);
        let lines: Vec<&str> = src.lines().collect();
        for (i, line) in lines.iter().enumerate() {
            if !MARKERS.iter().any(|m| line.contains(m)) {
                continue;
            }
            // Allowed: comment mentions (module docs may describe the
            // classifier without compiling anything).
            if line.trim_start().starts_with("//") {
                continue;
            }
            if !marker_is_guarded(&lines, i) {
                violations.push(format!("{rel}:{} — `{}`", i + 1, line.trim()));
            }
        }
    }
    assert!(
        violations.is_empty(),
        "S0 symbols appear on unguarded lines (must be under a positive \
         carve-first cfg pair, a carve-first-gated item attribute block, or \
         an inline carve-first block/if):\n{}",
        violations.join("\n")
    );

    // The feature-off call shapes must still exist textually.
    let hot = read("crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs");
    assert!(
        hot.contains("refill_magazine_slow_ordinary(c)"),
        "hot.rs must keep the pre-S0 two-arg refill_magazine_slow_ordinary call \
         (feature-off arm)"
    );
    assert!(
        hot.contains("refill_magazine_slots(c, want)"),
        "hot.rs must keep the pre-S0 classifier-free refill_magazine_slots call \
         (feature-off arm)"
    );
    let batch = read("crates/core/sefer-registry/src/registry/heap_core/alloc/batch.rs");
    assert!(
        batch.contains("refill_magazine_slots(c, want)"),
        "batch.rs must keep the pre-S0 classifier-free refill_magazine_slots call \
         (feature-off arm)"
    );
}
