//! CLI and library contract tests on temporary foreign projects, using the
//! documented default catalog/fixture paths where applicable.

use ghost_lint::{check_fixtures, check_tree, Catalog, CatalogSettings};
use std::fs;
use std::path::PathBuf;
use std::process::{Command, Output};
use std::sync::atomic::{AtomicUsize, Ordering};

static NEXT_PROJECT: AtomicUsize = AtomicUsize::new(0);

const RULES: &str = r#"{
  "settings": {
    "fixtures_path": "tests/ghost_lint_fixtures",
    "ghost_macros": ["ghost_assert"],
    "ghost_cfg": "ghost"
  },
  "rules": [
    {"id":"r1","kind":"R1","file":"$SRC","fn":"Work::r1","site":{"name":"load","receiver":"^cell$"},"orderings":["Acquire"],"count":1},
    {"id":"r2","kind":"R2","file":"$SRC","fn":"Work::r2","sites":[{"name":"load","receiver":"^cell$","orderings":["Acquire"]}]},
    {"id":"r3","kind":"R3","file":"$SRC","fn":"Work::r3","before":{"name":"begin"},"after":{"name":"finish"}},
    {"id":"r4","kind":"R4","file":"$SRC","fn":"Work::r4","action":{"name":"commit"},"guard":"^ready$"},
    {"id":"r5","kind":"R5","files":["$SRC"],"target":{"name":"publish"},"allowed":["Good::run"]},
    {"id":"r6","kind":"R6","file":"$SRC","fn":"Work::r6","ghost":"r6"},
    {"id":"r7","kind":"R7","a":{"file":"$SRC","fn":"Left::run"},"b":{"file":"$SRC","fn":"Right::run"},"allowed":[]},
    {"id":"r8","kind":"R8","model":"$SRC","binds":[{"rule":"r1"}]},
    {"id":"r9","kind":"R9","files":["$SRC"]},
    {"id":"r10","kind":"R10","file":"$SRC","decl":{"owner":"Thing","field":"value"},"ty":"^Cell<u8>$"}
  ]
}"#;

struct Fixture {
    id: &'static str,
    ok: &'static str,
    mutant: &'static str,
}

const FIXTURES: [Fixture; 10] = [
    Fixture {
        id: "r1",
        ok: "struct Work; impl Work { fn r1(cell: Cell) { cell.load(Ordering::Acquire); } }",
        mutant: "// expect: ordering [\"Relaxed\"], rule requires [\"Acquire\"]\nstruct Work; impl Work { fn r1(cell: Cell) { cell.load(Ordering::Relaxed); } }",
    },
    Fixture {
        id: "r2",
        ok: "struct Work; impl Work { fn r2(cell: Cell) { cell.load(Ordering::Acquire); } }",
        mutant: "struct Work; impl Work { fn r2(cell: Cell) { cell.load(Ordering::Acquire); cell.store(Ordering::Relaxed); } }",
    },
    Fixture {
        id: "r3",
        ok: "struct Work; impl Work { fn r3() { begin(); finish(); } }",
        mutant: "struct Work; impl Work { fn r3() { finish(); begin(); } }",
    },
    Fixture {
        id: "r4",
        ok: "struct Work; impl Work { fn r4(ready: bool, cell: Cell) { if ready { cell.commit(); } } }",
        mutant: "struct Work; impl Work { fn r4(_ready: bool, cell: Cell) { cell.commit(); } }",
    },
    Fixture {
        id: "r5",
        ok: "impl Good { fn run(cell: Cell) { cell.publish(); } }",
        mutant: "impl Bad { fn run(cell: Cell) { cell.publish(); } }",
    },
    Fixture {
        id: "r6",
        ok: "struct Work; impl Work { fn r6() { ghost_assert!(\"r6\", true, \"present\"); } }",
        mutant: "struct Work; impl Work { fn r6() {} }",
    },
    Fixture {
        id: "r7",
        ok: "impl Left { fn run(cell: Cell) { cell.load(Ordering::Acquire); } } impl Right { fn run(cell: Cell) { cell.load(Ordering::Acquire); } }",
        mutant: "impl Left { fn run(cell: Cell) { cell.load(Ordering::Acquire); } } impl Right { fn run(cell: Cell) { cell.load(Ordering::Relaxed); } }",
    },
    Fixture {
        id: "r8",
        ok: "// ghost-bind: r1\nfn model(cell: Cell) { cell.load(Ordering::Acquire); }",
        mutant: "// ghost-bind: r1\nfn model(cell: Cell) { cell.load(Ordering::Relaxed); }",
    },
    Fixture {
        id: "r9",
        ok: "struct Ordinary { value: usize }",
        mutant: "struct Ordinary { ghost_value: usize }",
    },
    Fixture {
        id: "r10",
        ok: "use std::cell::Cell; struct Thing { value: Cell<u8> }",
        mutant: "struct Thing { value: u8 }",
    },
];

struct Project(PathBuf);

impl Project {
    fn new() -> Self {
        let serial = NEXT_PROJECT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "ghost-lint-foreign-project-{}-{serial}",
            std::process::id()
        ));
        if path.exists() {
            fs::remove_dir_all(&path).expect("remove stale miniature project");
        }
        fs::create_dir_all(&path).expect("create miniature project");
        Self(path)
    }

    fn write(&self, rel: &str, text: &str) {
        let path = self.0.join(rel);
        fs::create_dir_all(path.parent().expect("file parent"))
            .expect("create miniature project directory");
        fs::write(path, text).expect("write miniature project file");
    }

    fn run(&self, args: &[&str]) -> Output {
        Command::new(env!("CARGO_BIN_EXE_ghost-lint"))
            .arg(args[0])
            .arg("--root")
            .arg(&self.0)
            .args(&args[1..])
            .output()
            .expect("run ghost-lint CLI")
    }
}

impl Drop for Project {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn default_catalog_path() -> &'static str {
    "ghost-rules.json"
}

fn default_fixtures_path() -> &'static str {
    "tests/ghost_lint_fixtures"
}

fn base_project() -> Project {
    let project = Project::new();
    project.write(default_catalog_path(), RULES);
    project
}

fn fixture_rule(id: &str) -> String {
    format!("{{\"catalog\":\"{id}\"}}")
}

fn selftest_project() -> Project {
    let project = base_project();
    for fixture in FIXTURES {
        let dir = format!("{}/{}", default_fixtures_path(), fixture.id);
        project.write(&format!("{dir}/rule.json"), &fixture_rule(fixture.id));
        project.write(&format!("{dir}/ok.rs"), fixture.ok);
        project.write(&format!("{dir}/mutant_rejected.rs"), fixture.mutant);
    }
    project
}

fn status_code(output: &Output) -> i32 {
    output.status.code().expect("CLI exits normally")
}

fn stdout(output: &Output) -> String {
    String::from_utf8_lossy(&output.stdout).into_owned()
}

fn stderr(output: &Output) -> String {
    String::from_utf8_lossy(&output.stderr).into_owned()
}

fn write_catalog(project: &Project, catalog: &str) {
    project.write(default_catalog_path(), catalog);
}

fn passing_source(fn_name: &str, ordering: &str) -> String {
    format!(
        "struct Cell; impl Cell {{ fn load(&self, _: Ordering) {{}} }} struct Work; impl Work {{ fn {fn_name}(cell: Cell) {{ cell.load(Ordering::{ordering}); }} }}"
    )
}

fn check_catalog() -> &'static str {
    r#"{"rules":[{"id":"cli/order","kind":"R1","file":"src/lib.rs","fn":"Work::check","site":{"name":"load","receiver":"^cell$"},"orderings":["Acquire"],"count":1}]}"#
}

#[test]
fn default_paths_selftest_covers_and_rejects_all_r1_through_r10_rules() {
    let project = selftest_project();
    let result = project.run(&["selftest"]);

    assert_eq!(
        status_code(&result),
        0,
        "{}{}",
        stdout(&result),
        stderr(&result)
    );
    assert!(
        stdout(&result).contains("10 case(s), 10 mutant(s), 0 failure(s)"),
        "unexpected selftest summary: {}",
        stdout(&result)
    );
}

#[test]
fn check_cli_uses_default_catalog_and_returns_success_or_violation_exit_code() {
    let project = base_project();
    write_catalog(&project, check_catalog());
    project.write("src/lib.rs", &passing_source("check", "Acquire"));

    let clean = project.run(&["check"]);
    assert_eq!(
        status_code(&clean),
        0,
        "{}{}",
        stdout(&clean),
        stderr(&clean)
    );
    assert!(
        stdout(&clean).contains("0 violation(s)"),
        "{}",
        stdout(&clean)
    );

    project.write("src/lib.rs", &passing_source("check", "Relaxed"));
    let mutant = project.run(&["check"]);
    assert_eq!(
        status_code(&mutant),
        1,
        "{}{}",
        stdout(&mutant),
        stderr(&mutant)
    );
    assert!(
        stdout(&mutant).lines().any(|line| line
            == "src/lib.rs:1: [cli/order] Work::check: cell.load ordering [\"Relaxed\"], rule requires [\"Acquire\"]"),
        "{}",
        stdout(&mutant)
    );
}

#[test]
fn cli_reports_specific_catalog_validation_reasons_with_valid_baseline_rules() {
    let project = base_project();
    let valid_rule = r#"{"id":"test/rule","kind":"R1","file":"src/lib.rs","fn":"Work::check","site":{"name":"load","receiver":"^cell$"},"orderings":["Acquire"],"count":1}"#;
    let invalid_catalogs = [
        (
            "unknown root field",
            format!(r#"{{"rules":[{valid_rule}],"unexpected":true}}"#),
            "catalog: unknown field unexpected",
        ),
        (
            "unknown rule field",
            format!(
                r#"{{"rules":[{}]}}"#,
                valid_rule.replace("\"count\":1", "\"count\":1,\"unexpected\":true")
            ),
            "rule test/rule: unknown field unexpected",
        ),
        (
            "unknown rule kind",
            format!(
                r#"{{"rules":[{}]}}"#,
                valid_rule.replace("\"kind\":\"R1\"", "\"kind\":\"R99\"")
            ),
            "rule test/rule: unknown rule kind R99",
        ),
        (
            "unknown event kind",
            format!(
                r#"{{"rules":[{}]}}"#,
                valid_rule.replace(
                    "\"name\":\"load\"",
                    "\"name\":\"load\",\"kind\":\"eventually\""
                )
            ),
            "rule test/rule.site: unknown event kind eventually",
        ),
        (
            "empty rules",
            r#"{"rules":[]}"#.to_string(),
            "catalog has no rules",
        ),
        (
            "empty fixture path",
            format!(r#"{{"settings":{{"fixtures_path":""}},"rules":[{valid_rule}]}}"#),
            "settings.fixtures_path must be a non-empty string",
        ),
    ];

    for (case, catalog, expected_reason) in invalid_catalogs {
        write_catalog(&project, &catalog);
        let result = project.run(&["check"]);
        assert_eq!(
            status_code(&result),
            2,
            "{case} should be a catalog error, got:\n{}{}",
            stdout(&result),
            stderr(&result)
        );
        assert!(
            stderr(&result).contains(expected_reason),
            "{case} should report {expected_reason:?}, got:\n{}{}",
            stdout(&result),
            stderr(&result)
        );
    }
}

#[test]
fn library_api_uses_custom_settings_for_source_walk_macros_cfg_and_fixtures() {
    let project = Project::new();
    let mut settings = CatalogSettings::default();
    settings.ghost_macros = vec!["shadow_assert".into()];
    settings.source_dirs = vec!["code".into()];
    settings.fixtures_path = "cases".into();
    let catalog = Catalog::from_json_with_defaults(
        r#"{"rules":[{"id":"custom/hygiene","kind":"R9","files":["code/**"]}]}"#,
        settings.clone(),
    )
    .expect("valid catalog with explicit defaults");

    assert_eq!(catalog.settings().fixtures_path, "cases");
    assert_eq!(catalog.settings().source_dirs, vec!["code".to_string()]);

    project.write(
        "code/subject.rs",
        "#[cfg(ghost)] fn guarded() { ghost::observe(); } fn healthy(cell: Cell) { shadow_assert!(true); let _ = cell; }",
    );
    project.write(
        "src/not_scanned.rs",
        "struct Ordinary { ghost_value: usize }",
    );
    let violations = check_tree(&project.0, &catalog).expect("check custom source tree");
    assert!(
        violations.is_empty(),
        "custom settings violations: {violations:?}"
    );

    let fixture_dir = "cases/custom_hygiene";
    project.write(
        &format!("{fixture_dir}/rule.json"),
        r#"{"catalog":"custom/hygiene","files":["$SRC"]}"#,
    );
    project.write(
        &format!("{fixture_dir}/ok.rs"),
        "#[cfg(ghost)] fn guarded() { ghost::observe(); } fn healthy() { shadow_assert!(true); }",
    );
    project.write(
        &format!("{fixture_dir}/mutant_macro_write.rs"),
        "fn bad(cell: Cell) { shadow_assert!(true, cell.store(1)); }",
    );
    let outcome = check_fixtures(project.0.join(&catalog.settings().fixtures_path), &catalog)
        .expect("run library fixtures with custom settings");
    assert_eq!(outcome.cases, 1);
    assert_eq!(outcome.mutants, 1);
    assert!(
        outcome.failures.is_empty(),
        "fixture failures: {:?}",
        outcome.failures
    );
}

#[test]
fn missing_default_catalog_returns_cli_error_exit_code_and_reason() {
    let project = Project::new();
    let result = project.run(&["check"]);

    assert_eq!(
        status_code(&result),
        2,
        "{}{}",
        stdout(&result),
        stderr(&result)
    );
    assert!(
        stderr(&result).contains("[ghost-lint] error:"),
        "{}",
        stderr(&result)
    );
    assert!(
        stderr(&result).contains(default_catalog_path()),
        "missing catalog path should be reported: {}",
        stderr(&result)
    );
}

#[test]
fn readme_catalog_holds_and_every_rule_kind_is_documented() {
    let readme = fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/README.md"))
        .expect("README")
        .replace("\r\n", "\n");
    for kind in 1..=10 {
        assert!(readme.contains(&format!("### R{kind}:")), "R{kind}");
    }
    let mut kinds = std::collections::BTreeSet::new();
    let mut snippets = 0;
    for block in readme.split("```json\n").skip(1) {
        let json = block.split("```").next().expect("closed block").trim();
        if json.contains("\"catalog\"") {
            continue; // a fixture's rule.json, not a catalog
        }
        let text = if json.contains("\"rules\"") {
            json.to_string()
        } else {
            format!("{{\"rules\":[{json}]}}")
        };
        let catalog = Catalog::from_json(&text).unwrap_or_else(|e| panic!("{e}\n{json}"));
        assert!(catalog.rule_count() > 0);
        snippets += 1;
        for kind in 1..=10 {
            if json.contains(&format!("\"kind\": \"R{kind}\"")) {
                kinds.insert(kind);
            }
        }
    }
    assert_eq!(
        kinds.len(),
        10,
        "every kind has a loadable example: {kinds:?}"
    );
    assert!(snippets >= 11, "{snippets}");
}

/// The first `rust` block after a kind's heading passes its rule, the second is rejected.
#[test]
fn readme_examples_pass_and_fail_as_described() {
    let readme = fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/README.md"))
        .expect("README")
        .replace("\r\n", "\n");
    for kind in 1..=10 {
        let section = readme
            .split(&format!("### R{kind}:"))
            .nth(1)
            .and_then(|rest| rest.split("\n### ").next())
            .expect("section");
        let block = |lang: &str, n: usize| {
            section
                .split(&format!("```{lang}\n"))
                .nth(n)
                .and_then(|b| b.split("```").next())
                .unwrap_or_else(|| panic!("R{kind}: no {lang} block {n}"))
                .to_string()
        };
        let mut rules = block("json", 1);
        if kind == 8 {
            // The bound R1 rule must exist and hold too.
            rules = format!("{},{rules}", block("json", 2));
        }
        let catalog = Catalog::from_json(&format!(
            "{{\"settings\":{{\"ghost_macros\":[\"check_assert\"]}},\"rules\":[{rules}]}}"
        ))
        .unwrap_or_else(|e| panic!("R{kind}: {e}"));
        for (n, holds) in [(1, true), (2, false)] {
            let project = Project::new();
            let source = block("rust", n);
            if kind == 8 {
                project.write("tests/model.rs", &source);
                project.write(
                    "src/lib.rs",
                    "impl Flag { fn raise(&self) { self.ready.store(true, Ordering::Release); } }",
                );
            } else {
                project.write("src/lib.rs", &source);
            }
            let found = check_tree(&project.0, &catalog).expect("check");
            assert_eq!(found.is_empty(), holds, "R{kind} example {n}: {found:?}");
        }
    }
}

#[test]
fn wrong_types_and_empty_lists_are_catalog_errors() {
    let r1 =
        r#"{"id":"x","kind":"R1","file":"a.rs","fn":"f","site":{"name":"load"},"orderings":[]"#;
    let r5 = r#"{"id":"x","kind":"R5","target":{"name":"f"}"#;
    let r10 = r#"{"id":"x","kind":"R10","file":"a.rs","decl":"#;
    let cases = [
        (
            format!(r#"{r1},"count":"1"}}"#),
            "count must be an unsigned integer",
        ),
        (
            format!(r#"{r5},"files":["src/**"],"exclude":"src/a.rs"}}"#),
            "exclude must be an array",
        ),
        (format!(r#"{r5},"files":[]}}"#), "files must not be empty"),
        (
            r#"{"id":"x","kind":"R9","files":["src/**"],"exclude":"src/a.rs"}"#.into(),
            "exclude must be an array",
        ),
        (
            r#"{"id":"x","kind":"R8","model":"m.rs","binds":[]}"#.into(),
            "non-empty array binds",
        ),
        (
            r#"{"id":"x","kind":"R3","file":"a.rs","fn":"f","before":{},"after":{"name":"g"}}"#
                .into(),
            "before must name at least one selector",
        ),
        (
            format!(r#"{r10}{{"static":"S","thread_local":"true"}}}}"#),
            "thread_local must be a boolean",
        ),
        (
            format!(r#"{r10}{{"static":"S","count":"2"}}}}"#),
            "decl.count must be an unsigned integer",
        ),
        (
            format!(r#"{r10}{{"owner":"T"}}}}"#),
            "decl needs either static",
        ),
        (
            format!(r#"{r10}{{"owner":"T","field":"f","thread_local":true}}}}"#),
            "decl needs either static",
        ),
    ];
    for (rule, reason) in cases {
        let error = Catalog::from_json(&format!(r#"{{"rules":[{rule}]}}"#))
            .err()
            .unwrap_or_else(|| panic!("accepted: {rule}"));
        assert!(error.contains(reason), "{rule}: {error}");
    }
}

#[test]
fn r5_and_r9_honour_exclude_and_r9_rejects_a_scope_without_files() {
    let project = Project::new();
    project.write("src/good.rs", "fn publish() {}");
    project.write(
        "src/bad.rs",
        "struct S { ghost_x: u8 } fn other() { publish(); }",
    );
    let found = |rule: &str| {
        let catalog = Catalog::from_json(&format!(r#"{{"rules":[{rule}]}}"#)).expect("catalog");
        check_tree(&project.0, &catalog).expect("check")
    };
    let r9 = r#"{"id":"x","kind":"R9","files":["src/**"]"#;
    assert_eq!(found(&format!("{r9}}}")).len(), 1);
    assert!(found(&format!(r#"{r9},"exclude":["src/bad.rs"]}}"#)).is_empty());
    let r5 =
        r#"{"id":"x","kind":"R5","files":["src/**"],"target":{"name":"publish"},"forbid":true"#;
    assert_eq!(found(&format!("{r5}}}")).len(), 1);
    assert!(found(&format!(r#"{r5},"exclude":["src/bad.rs"]}}"#)).is_empty());
    let empty = found(r#"{"id":"x","kind":"R9","files":["scr/**"]}"#);
    assert!(empty[0].message.contains("matches no file"), "{empty:?}");
}

#[test]
fn a_misspelt_field_in_a_fixture_rule_is_an_error() {
    let project = selftest_project();
    project.write(
        &format!("{}/r1/rule.json", default_fixtures_path()),
        r#"{"catalog":"r1","cuont":2}"#,
    );
    let result = project.run(&["selftest"]);
    assert_eq!(status_code(&result), 2, "{}", stdout(&result));
    assert!(
        stderr(&result).contains("unknown field cuont"),
        "{}",
        stderr(&result)
    );
}

#[test]
fn unknown_options_and_commands_are_errors_and_help_succeeds() {
    let project = base_project();
    write_catalog(&project, check_catalog());
    project.write("src/lib.rs", &passing_source("check", "Acquire"));
    for (args, reason) in [
        (
            &["check", "--catlog", "x.json"][..],
            "unknown option --catlog",
        ),
        (
            &["check", "--fixtures", "x"][..],
            "unknown option --fixtures",
        ),
        (&["check", "--catalog"][..], "--catalog needs a value"),
        (&["spans"][..], "spans needs --file"),
        (&["chek"][..], "unknown command"),
    ] {
        let result = project.run(args);
        assert_eq!(status_code(&result), 2, "{args:?}: {}", stdout(&result));
        assert!(
            stderr(&result).contains(reason),
            "{args:?}: {}",
            stderr(&result)
        );
    }
    let help = project.run(&["check", "--help"]);
    assert_eq!(status_code(&help), 0);
    assert!(stdout(&help).contains("ghost-lint selftest"));
}

#[test]
fn spans_prints_the_protected_function_lines() {
    let project = base_project();
    write_catalog(&project, check_catalog());
    project.write(
        "src/lib.rs",
        "struct Work;\nimpl Work {\n    fn check(cell: Cell) {\n        cell.load(Ordering::Acquire);\n    }\n}\n",
    );
    let result = project.run(&["spans", "--file", "src/lib.rs"]);
    assert_eq!(status_code(&result), 0, "{}", stderr(&result));
    assert_eq!(stdout(&result).trim(), "cli/order 3 5");
}

/// Rejects: a directory name used as a text prefix, so that `src/` or `./src`
/// gives `src//lib.rs` or `./src/lib.rs` and no rule finds its file.
#[test]
fn every_spelling_of_a_source_directory_gives_the_same_file_names() {
    for dirs in [
        r#"["src"]"#,
        r#"["src/"]"#,
        r#"["./src"]"#,
        r#"["."]"#,
        r#"["src", "./src/"]"#,
    ] {
        let project = Project::new();
        write_catalog(
            &project,
            &format!(
                r#"{{"settings":{{"source_dirs":{dirs}}},"rules":[
                {{"id":"by/file","kind":"R1","file":"src/lib.rs","fn":"Work::check","site":{{"name":"load","receiver":"^cell$"}},"orderings":["Acquire"],"count":1}},
                {{"id":"by/pattern","kind":"R5","files":["src/**"],"target":{{"name":"load"}},"allowed":["Work::other"]}}]}}"#
            ),
        );
        let source = "struct Work;\nimpl Work {\n    fn check(cell: Cell) {\n        cell.load(Ordering::Relaxed);\n    }\n}\n";
        project.write("src/lib.rs", source);
        let result = project.run(&["check"]);
        let text = stdout(&result);
        assert_eq!(status_code(&result), 1, "{dirs}: {text}{}", stderr(&result));
        assert!(text.contains("2 violation(s)"), "{dirs}: {text}");
        let r1 = text
            .lines()
            .find(|line| line.contains("[by/file]"))
            .unwrap_or_else(|| panic!("{dirs}: missing R1 violation in {text}"));
        assert_eq!(
            r1,
            "src/lib.rs:4: [by/file] Work::check: cell.load ordering [\"Relaxed\"], rule requires [\"Acquire\"]",
            "{dirs}: R1 must report the exact call line and ordering mismatch"
        );
        let r5 = text
            .lines()
            .find(|line| line.contains("[by/pattern]"))
            .unwrap_or_else(|| panic!("{dirs}: missing R5 violation in {text}"));
        assert!(
            r5.starts_with("src/lib.rs:4: [by/pattern]"),
            "{dirs}: R5 must report the call line, not a line-0 scope error: {r5}"
        );

        project.write("src/lib.rs", &source.replace("Relaxed", "Acquire"));
        let acquire = project.run(&["check"]);
        let text = stdout(&acquire);
        assert_eq!(
            status_code(&acquire),
            1,
            "{dirs}: {text}{}",
            stderr(&acquire)
        );
        assert!(text.contains("1 violation(s)"), "{dirs}: {text}");
        assert!(
            !text.contains("[by/file]"),
            "{dirs}: R1 should pass: {text}"
        );
        let r5 = text
            .lines()
            .find(|line| line.contains("[by/pattern]"))
            .unwrap_or_else(|| panic!("{dirs}: missing R5 violation in {text}"));
        assert!(
            r5.starts_with("src/lib.rs:4: [by/pattern]"),
            "{dirs}: only R5 should remain, on the call line: {r5}"
        );
    }
}

fn write_fixture(project: &Project, root: &str, fixture: &Fixture, mutant_file: &str) {
    let dir = format!("{root}/{}", fixture.id);
    project.write(&format!("{dir}/rule.json"), &fixture_rule(fixture.id));
    project.write(&format!("{dir}/ok.rs"), fixture.ok);
    project.write(&format!("{dir}/{mutant_file}"), fixture.mutant);
}

const ONE_RULE: &str = r#"{"rules":[{"id":"r1","kind":"R1","file":"$SRC","fn":"Work::r1","site":{"name":"load","receiver":"^cell$"},"orderings":["Acquire"],"count":1}]}"#;

/// Rejects: another default than the documented `tests/fixtures` of the
/// current directory, `settings.fixtures_path` being ignored, and a
/// `--fixtures` override that does not win over the catalog setting.
#[test]
fn selftest_without_options_reads_the_documented_directory() {
    let project = Project::new();
    write_catalog(&project, ONE_RULE);
    write_fixture(
        &project,
        "tests/fixtures",
        &FIXTURES[0],
        "mutant_default.rs",
    );
    write_fixture(
        &project,
        "settings/fixtures",
        &FIXTURES[0],
        "mutant_settings_a.rs",
    );
    project.write(
        "settings/fixtures/r1/mutant_settings_b.rs",
        FIXTURES[0].mutant,
    );
    write_fixture(&project, "other", &FIXTURES[0], "mutant_cli_a.rs");
    project.write("other/r1/mutant_cli_b.rs", FIXTURES[0].mutant);
    project.write("other/r1/mutant_cli_c.rs", FIXTURES[0].mutant);

    let selftest = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_ghost-lint"))
            .current_dir(&project.0)
            .arg("selftest")
            .args(args)
            .output()
            .expect("run ghost-lint CLI")
    };
    let default = selftest(&[]);
    assert_eq!(status_code(&default), 0, "{}", stderr(&default));
    assert!(stdout(&default).contains("1 case(s), 1 mutant(s), 0 failure(s)"));

    let settings_catalog = ONE_RULE.replacen(
        r#"{"rules":["#,
        r#"{"settings":{"fixtures_path":"settings/fixtures"},"rules":["#,
        1,
    );
    write_catalog(&project, &settings_catalog);
    let settings = selftest(&[]);
    assert_eq!(status_code(&settings), 0, "{}", stderr(&settings));
    assert!(stdout(&settings).contains("1 case(s), 2 mutant(s), 0 failure(s)"));

    let chosen = selftest(&["--fixtures", "other"]);
    assert_eq!(status_code(&chosen), 0, "{}", stderr(&chosen));
    assert!(stdout(&chosen).contains("1 case(s), 3 mutant(s), 0 failure(s)"));
}

/// Rejects: anything whose name only begins with `mutant_` taken for a mutant.
#[test]
fn only_rust_files_are_mutants() {
    let project = Project::new();
    write_catalog(&project, ONE_RULE);
    write_fixture(&project, "tests/fixtures", &FIXTURES[0], "mutant_a.rs.bak");
    project.write("tests/fixtures/r1/mutant_dir.rs/note.txt", "a directory");
    let none = project.run(&["selftest"]);
    assert_eq!(status_code(&none), 1, "{}{}", stdout(&none), stderr(&none));
    assert!(stdout(&none).contains("no mutant"), "{}", stdout(&none));

    project.write("tests/fixtures/r1/mutant_a.rs", FIXTURES[0].mutant);
    project.write("tests/fixtures/r1/mutant_a.rs.bak", FIXTURES[0].ok);
    let one = project.run(&["selftest"]);
    assert_eq!(status_code(&one), 0, "{}{}", stdout(&one), stderr(&one));
    assert!(stdout(&one).contains("1 case(s), 1 mutant(s), 0 failure(s)"));
}
