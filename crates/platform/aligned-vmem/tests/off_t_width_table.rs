//! Pins the width of `mmap`'s offset type per target without a cross toolchain:
//! the two `cfg` predicates of `OffT` in `src/os/unix.rs` are read from the
//! source and evaluated against a table.

const SOURCE: &str = include_str!("../src/os/unix.rs");

struct Target {
    os: &'static str,
    env: &'static str,
    arch: &'static str,
    width: &'static str,
}

/// The `cfg` predicate (whitespace removed) right before `type OffT = {ty};`.
fn predicate(ty: &str) -> String {
    let marker = format!("type OffT = {ty};");
    let end = SOURCE.find(&marker).expect("OffT alias present");
    let start = SOURCE[..end].rfind("#[cfg(").expect("cfg on OffT");
    let attr: String = SOURCE[start..end]
        .chars()
        .filter(|c| !c.is_whitespace())
        .collect();
    attr.strip_prefix("#[cfg(")
        .and_then(|a| a.strip_suffix(")]"))
        .expect("one cfg attribute")
        .to_owned()
}

/// Evaluates one predicate at the start of `s`; returns the value and the rest.
fn eval<'a>(s: &'a str, t: &Target) -> (bool, &'a str) {
    let n = s
        .find(|c: char| !(c.is_ascii_alphanumeric() || c == '_'))
        .unwrap_or(s.len());
    let (name, rest) = s.split_at(n);
    if let Some(mut rest) = rest.strip_prefix('(') {
        let mut args = Vec::new();
        while !rest.starts_with(')') {
            let (v, r) = eval(rest, t);
            args.push(v);
            rest = r.strip_prefix(',').unwrap_or(r);
        }
        let v = match name {
            "all" => args.iter().all(|&a| a),
            "any" => args.iter().any(|&a| a),
            "not" => {
                assert_eq!(args.len(), 1);
                !args[0]
            }
            other => panic!("unknown operator {other}"),
        };
        (v, &rest[1..])
    } else if let Some(rest) = rest.strip_prefix("=\"") {
        let (value, rest) = rest.split_once('"').expect("closing quote");
        let actual = match name {
            "target_os" => t.os,
            "target_env" => t.env,
            "target_arch" => t.arch,
            "target_pointer_width" => t.width,
            other => panic!("unknown key {other}"),
        };
        (actual == value, rest)
    } else {
        let v = match name {
            "unix" => true,
            "miri" => false,
            other => panic!("unknown flag {other}"),
        };
        (v, rest)
    }
}

#[test]
fn off_t_width_per_target() {
    #[rustfmt::skip]
    let table: &[(&str, &str, &str, &str, u32)] = &[
        ("linux", "gnu", "x86", "32", 32),
        ("linux", "gnu", "arm", "32", 32),
        ("linux", "gnu", "powerpc", "32", 32),
        ("linux", "uclibc", "arm", "32", 32),
        ("android", "", "arm", "32", 32),
        ("android", "", "x86", "32", 32),
        ("linux", "musl", "x86", "32", 64),
        ("linux", "musl", "arm", "32", 64),
        ("linux", "musl", "riscv32", "32", 64),
        ("linux", "ohos", "arm", "32", 64),
        ("linux", "ohos", "aarch64", "64", 64),
        ("linux", "gnu", "riscv32", "32", 64),
        ("linux", "gnu", "x86_64", "32", 64),
        ("linux", "gnu", "aarch64", "32", 64),
        ("linux", "gnu", "x86_64", "64", 64),
        ("linux", "gnu", "aarch64", "64", 64),
        ("android", "", "aarch64", "64", 64),
        ("freebsd", "", "x86", "32", 64),
        ("macos", "", "aarch64", "64", 64),
    ];
    let narrow = predicate("i32");
    let wide = predicate("i64");
    for &(os, env, arch, width, bits) in table {
        let t = Target {
            os,
            env,
            arch,
            width,
        };
        let got = (eval(&narrow, &t).0, eval(&wide, &t).0);
        assert_eq!(got, (bits == 32, bits == 64), "{os} {env} {arch} {width}");
    }
}
