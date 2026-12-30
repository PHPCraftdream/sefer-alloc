//! ghost-lint CLI, kept as a thin wrapper over the public library API.
//!
//! ```text
//! ghost-lint check    [--root DIR] [--catalog FILE]
//! ghost-lint selftest [--root DIR] [--catalog FILE] [--fixtures DIR]
//! ghost-lint spans    [--root DIR] [--catalog FILE] --file REL [--stdin]
//! ```

#![forbid(unsafe_code)]

use ghost_lint::{check_fixtures, check_tree, spans, Catalog};
use std::io::Read;
use std::path::PathBuf;
use std::process::ExitCode;

const DEFAULT_CATALOG: &str = "ghost-rules.json";

const USAGE: &str = "\
ghost-lint check    [--root DIR] [--catalog FILE]
ghost-lint selftest [--root DIR] [--catalog FILE] [--fixtures DIR]
ghost-lint spans    [--root DIR] [--catalog FILE] --file REL [--stdin]

--root defaults to the current directory, --catalog to ghost-rules.json in it.
Exit code: 0 all rules hold, 1 violations or failed fixtures, 2 bad arguments or catalog.";

fn arg(args: &[String], name: &str) -> Option<String> {
    args.iter()
        .position(|a| a == name)
        .and_then(|i| args.get(i + 1))
        .cloned()
}

/// Rejects options the command does not have, so a typo cannot pass silently.
fn check_options(cmd: &str, options: &[String]) -> Result<(), String> {
    let own: &[&str] = match cmd {
        "check" => &[],
        "selftest" => &["--fixtures"],
        "spans" => &["--file", "--stdin"],
        other => {
            return Err(format!(
                "unknown command {other:?} (check | selftest | spans)"
            ))
        }
    };
    let mut rest = options.iter();
    while let Some(option) = rest.next() {
        let name = option.as_str();
        if !["--root", "--catalog"].contains(&name) && !own.contains(&name) {
            return Err(format!("{cmd}: unknown option {name}"));
        }
        if name != "--stdin" && rest.next().is_none() {
            return Err(format!("{cmd}: {name} needs a value"));
        }
    }
    Ok(())
}

fn real_main() -> Result<bool, String> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "--help" || a == "-h") {
        println!("{USAGE}");
        return Ok(true);
    }
    let cmd = args.first().cloned().unwrap_or_default();
    check_options(&cmd, args.get(1..).unwrap_or_default())?;
    let root = PathBuf::from(arg(&args, "--root").unwrap_or_else(|| ".".into()));
    let catalog_path = root.join(arg(&args, "--catalog").unwrap_or_else(|| DEFAULT_CATALOG.into()));
    let catalog = Catalog::load(&catalog_path)?;
    match cmd.as_str() {
        "check" => {
            let violations = check_tree(&root, &catalog)?;
            for v in &violations {
                println!("{}:{}: [{}] {}", v.file, v.line, v.rule, v.message);
            }
            println!(
                "[ghost-lint] check: {} rule(s), {} violation(s)",
                catalog.rule_count(),
                violations.len()
            );
            Ok(violations.is_empty())
        }
        "selftest" => {
            let fixtures = root.join(
                arg(&args, "--fixtures")
                    .unwrap_or_else(|| catalog.settings().fixtures_path.clone()),
            );
            let outcome = check_fixtures(&fixtures, &catalog)?;
            for failure in &outcome.failures {
                println!("FAIL {failure}");
            }
            println!(
                "[ghost-lint] selftest: {} case(s), {} mutant(s), {} failure(s)",
                outcome.cases,
                outcome.mutants,
                outcome.failures.len()
            );
            Ok(outcome.failures.is_empty() && outcome.cases > 0)
        }
        "spans" => {
            let file = arg(&args, "--file").ok_or("spans needs --file")?;
            let contents = if args.iter().any(|a| a == "--stdin") {
                let mut text = String::new();
                std::io::stdin()
                    .read_to_string(&mut text)
                    .map_err(|e| e.to_string())?;
                Some(text)
            } else {
                None
            };
            for (id, first, last) in spans(&root, &catalog, &file, contents) {
                println!("{id} {first} {last}");
            }
            Ok(true)
        }
        _ => unreachable!("check_options accepts only the commands above"),
    }
}

fn main() -> ExitCode {
    match real_main() {
        Ok(true) => ExitCode::SUCCESS,
        Ok(false) => ExitCode::FAILURE,
        Err(e) => {
            eprintln!("[ghost-lint] error: {e}");
            ExitCode::from(2)
        }
    }
}
