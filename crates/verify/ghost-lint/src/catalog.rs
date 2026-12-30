//! Catalog loading and strict validation for ghost-lint.

use serde_json::Value;
use std::collections::BTreeSet;
use std::path::{Component, Path};

/// Fields every rule kind accepts; the checker reads only `id` and `kind`.
const COMMON_FIELDS: [&str; 8] = [
    "id", "kind", "protocol", "reason", "terms", "tests", "fixtures", "mutants",
];

/// Generic checker settings, overridable by a catalog.
#[derive(Clone, Debug)]
#[non_exhaustive]
pub struct CatalogSettings {
    /// Macro names whose arguments are ghost-only code.
    pub ghost_macros: Vec<String>,
    /// Regex identifying cfg contexts that enable ghost code.
    pub ghost_cfg: String,
    /// Repository-relative Rust-source roots to walk.
    pub source_dirs: Vec<String>,
    /// Repository-relative default fixture directory.
    pub fixtures_path: String,
}

impl Default for CatalogSettings {
    fn default() -> Self {
        Self {
            ghost_macros: Vec::new(),
            ghost_cfg: "ghost".into(),
            source_dirs: vec!["src".into(), "tests".into()],
            fixtures_path: "tests/fixtures".into(),
        }
    }
}

/// A validated catalog and its effective settings.
#[derive(Clone, Debug)]
pub struct Catalog {
    pub(crate) rules: Vec<Value>,
    settings: CatalogSettings,
}

impl Catalog {
    /// Reads and validates a JSON catalog.
    pub fn load(path: impl AsRef<Path>) -> Result<Self, String> {
        let path = path.as_ref();
        let text = std::fs::read_to_string(path).map_err(|e| format!("{}: {e}", path.display()))?;
        Self::from_json(&text).map_err(|e| format!("{}: {e}", path.display()))
    }

    /// Parses and validates a catalog using generic defaults.
    pub fn from_json(text: &str) -> Result<Self, String> {
        Self::from_json_with_defaults(text, CatalogSettings::default())
    }

    /// Parses a catalog, using caller settings for omitted catalog settings.
    pub fn from_json_with_defaults(text: &str, defaults: CatalogSettings) -> Result<Self, String> {
        let value: Value = serde_json::from_str(text).map_err(|e| e.to_string())?;
        let object = value.as_object().ok_or("catalog must be an object")?;
        fields(
            object.keys().map(String::as_str),
            &[
                "doc",
                "protocols",
                "rules",
                "scopes",
                "settings",
                "test_fn",
                "test_fn_doc",
                "test_fn_scope",
                "version",
            ],
            "catalog",
        )?;
        let settings = parse_settings(value.get("settings"), defaults)?;
        validate_settings(&settings)?;
        let rules = value
            .get("rules")
            .and_then(Value::as_array)
            .ok_or("catalog rules must be an array")?
            .clone();
        Self::new(rules, settings)
    }

    fn new(rules: Vec<Value>, settings: CatalogSettings) -> Result<Self, String> {
        validate_settings(&settings)?;
        if rules.is_empty() {
            return Err("catalog has no rules".into());
        }
        let mut ids = BTreeSet::new();
        for rule in &rules {
            validate_rule(rule)?;
            let id = required_string(rule, "id", "?")?;
            if !ids.insert(id.to_string()) {
                return Err(format!("duplicate rule id {id}"));
            }
        }
        Ok(Self { rules, settings })
    }

    /// Number of rules in this catalog.
    pub fn rule_count(&self) -> usize {
        self.rules.len()
    }
    pub(crate) fn rules(&self) -> &[Value] {
        &self.rules
    }
    /// Effective source-walking and fixture settings.
    pub fn settings(&self) -> &CatalogSettings {
        &self.settings
    }
}

fn fields<'a>(
    actual: impl Iterator<Item = &'a str>,
    allowed: &[&str],
    where_: &str,
) -> Result<(), String> {
    for key in actual {
        if !allowed.contains(&key) {
            return Err(format!("{where_}: unknown field {key}"));
        }
    }
    Ok(())
}

fn relative(key: &str, path: &str) -> Result<(), String> {
    let path = Path::new(path);
    if path.as_os_str().is_empty()
        || path.is_absolute()
        || path
            .components()
            .any(|c| matches!(c, Component::ParentDir | Component::Prefix(_)))
    {
        return Err(format!("settings.{key} must be a repository-relative path"));
    }
    Ok(())
}

fn parse_settings(
    value: Option<&Value>,
    defaults: CatalogSettings,
) -> Result<CatalogSettings, String> {
    let Some(value) = value else {
        return Ok(defaults);
    };
    let object = value.as_object().ok_or("settings must be an object")?;
    fields(
        object.keys().map(String::as_str),
        &["fixtures_path", "ghost_cfg", "ghost_macros", "source_dirs"],
        "settings",
    )?;
    let string = |key: &str, default: &str| -> Result<String, String> {
        match value.get(key) {
            None => Ok(default.into()),
            Some(v) => v
                .as_str()
                .filter(|s| !s.is_empty())
                .map(String::from)
                .ok_or_else(|| format!("settings.{key} must be a non-empty string")),
        }
    };
    let strings = |key: &str, default: &[String]| -> Result<Vec<String>, String> {
        let Some(v) = value.get(key) else {
            return Ok(default.to_vec());
        };
        let array = v
            .as_array()
            .ok_or_else(|| format!("settings.{key} must be an array"))?;
        let mut result = Vec::with_capacity(array.len());
        for item in array {
            result.push(
                item.as_str()
                    .filter(|s| !s.is_empty())
                    .map(String::from)
                    .ok_or_else(|| format!("settings.{key} entries must be non-empty strings"))?,
            );
        }
        if result.is_empty() && key != "ghost_macros" {
            return Err(format!("settings.{key} must not be empty"));
        }
        Ok(result)
    };
    Ok(CatalogSettings {
        ghost_macros: strings("ghost_macros", &defaults.ghost_macros)?,
        ghost_cfg: string("ghost_cfg", &defaults.ghost_cfg)?,
        source_dirs: strings("source_dirs", &defaults.source_dirs)?,
        fixtures_path: string("fixtures_path", &defaults.fixtures_path)?,
    })
}

fn validate_settings(settings: &CatalogSettings) -> Result<(), String> {
    if settings.source_dirs.is_empty() || settings.source_dirs.iter().any(String::is_empty) {
        return Err("settings.source_dirs must contain non-empty paths".into());
    }
    for dir in &settings.source_dirs {
        relative("source_dirs", dir)?;
    }
    relative("fixtures_path", &settings.fixtures_path)?;
    regex::Regex::new(&settings.ghost_cfg).map_err(|e| format!("settings.ghost_cfg: {e}"))?;
    Ok(())
}

pub(crate) fn validate_rule(value: &Value) -> Result<(), String> {
    let object = value.as_object().ok_or("catalog rule must be an object")?;
    let id = value.get("id").and_then(Value::as_str).unwrap_or("?");
    let kind = value
        .get("kind")
        .and_then(Value::as_str)
        .ok_or_else(|| format!("rule {id} has no kind"))?;
    let own: &[&str] = match kind {
        "R1" => &["count", "file", "fn", "orderings", "site"],
        "R2" => &["file", "fn", "sites"],
        "R3" => &["after", "before", "file", "fn", "nested_before"],
        "R4" => &["action", "file", "fn", "guard", "guard_return"],
        "R5" => &["allowed", "exclude", "file", "files", "forbid", "target"],
        "R6" => &["count", "file", "fn", "ghost"],
        "R7" => &["a", "allowed", "b"],
        "R8" => &["binds", "file", "model"],
        "R9" => &["exclude", "files", "ghost_cfg", "write_methods"],
        "R10" => &["decl", "file", "init", "not_ty", "ty"],
        other => return Err(format!("rule {id}: unknown rule kind {other}")),
    };
    let allowed: Vec<&str> = COMMON_FIELDS.iter().chain(own).copied().collect();
    fields(
        object.keys().map(String::as_str),
        &allowed,
        &format!("rule {id}"),
    )?;
    required_string(value, "id", "?")?;
    for key in [
        "file",
        "fn",
        "model",
        "ghost",
        "guard",
        "guard_return",
        "ty",
        "not_ty",
        "init",
        "write_methods",
        "ghost_cfg",
    ] {
        string_field(value, key, id)?;
    }
    for key in [
        "guard",
        "guard_return",
        "ty",
        "not_ty",
        "init",
        "write_methods",
        "ghost_cfg",
    ] {
        validate_regex(value.get(key), &format!("rule {id}.{key}"))?;
    }
    match kind {
        "R1" => {
            required_string(value, "file", id)?;
            required_string(value, "fn", id)?;
            pattern(required(value, "site", id)?, &format!("rule {id}.site"))?;
            string_array(
                Some(required(value, "orderings", id)?),
                &format!("rule {id}.orderings"),
            )?;
            validate_count(value, id)?;
        }
        "R2" => {
            required_string(value, "file", id)?;
            required_string(value, "fn", id)?;
            pattern_array(value.get("sites"), &format!("rule {id}.sites"))?;
        }
        "R3" => {
            required_string(value, "file", id)?;
            required_string(value, "fn", id)?;
            pattern(required(value, "before", id)?, &format!("rule {id}.before"))?;
            pattern(required(value, "after", id)?, &format!("rule {id}.after"))?;
            if value.get("nested_before").is_some() && value["nested_before"].as_bool().is_none() {
                return Err(format!("rule {id}.nested_before must be a boolean"));
            }
        }
        "R4" => {
            required_string(value, "file", id)?;
            required_string(value, "fn", id)?;
            pattern(required(value, "action", id)?, &format!("rule {id}.action"))?;
            if value.get("guard").is_none() && value.get("guard_return").is_none() {
                return Err(format!("rule {id} needs guard or guard_return"));
            }
        }
        "R5" => {
            pattern(required(value, "target", id)?, &format!("rule {id}.target"))?;
            validate_scope(value, id)?;
            string_array(value.get("allowed"), &format!("rule {id}.allowed"))?;
            if value.get("forbid").is_some() && value["forbid"].as_bool().is_none() {
                return Err(format!("rule {id}.forbid must be a boolean"));
            }
        }
        "R6" => {
            required_string(value, "file", id)?;
            required_string(value, "fn", id)?;
            required_string(value, "ghost", id)?;
            validate_count(value, id)?;
        }
        "R7" => {
            let a = required(value, "a", id)?;
            let b = required(value, "b", id)?;
            place(a, &format!("rule {id}.a"))?;
            place(b, &format!("rule {id}.b"))?;
            required_string(a, "file", id)?;
            required_string(a, "fn", id)?;
            required_string(b, "file", id)?;
            required_string(b, "fn", id)?;
            validate_r7_allowed(value.get("allowed"), id)?;
        }
        "R8" => {
            required_string(value, "model", id)?;
            validate_binds(value.get("binds"), id)?;
        }
        "R9" => validate_scope(value, id)?,
        "R10" => {
            required_string(value, "file", id)?;
            validate_decl(value.get("decl"), id)?;
        }
        _ => {}
    }
    Ok(())
}

fn required<'a>(value: &'a Value, key: &str, id: &str) -> Result<&'a Value, String> {
    value
        .get(key)
        .ok_or_else(|| format!("rule {id} needs {key}"))
}
fn required_string<'a>(value: &'a Value, key: &str, id: &str) -> Result<&'a str, String> {
    value
        .get(key)
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
        .ok_or_else(|| format!("rule {id} needs non-empty string {key}"))
}
fn string_field(value: &Value, key: &str, id: &str) -> Result<(), String> {
    if value.get(key).is_some() && value.get(key).and_then(Value::as_str).is_none() {
        return Err(format!("rule {id}.{key} must be a string"));
    }
    Ok(())
}
fn validate_regex(value: Option<&Value>, where_: &str) -> Result<(), String> {
    if let Some(pattern) = value.and_then(Value::as_str) {
        regex::Regex::new(pattern).map_err(|e| format!("{where_}: {e}"))?;
    }
    Ok(())
}
fn validate_scope(value: &Value, id: &str) -> Result<(), String> {
    let files = required(value, "files", id)?;
    string_array(Some(files), &format!("rule {id}.files"))?;
    if files.as_array().is_some_and(Vec::is_empty) {
        return Err(format!("rule {id}.files must not be empty"));
    }
    string_array(value.get("exclude"), &format!("rule {id}.exclude"))
}
fn validate_count(value: &Value, id: &str) -> Result<(), String> {
    if value.get("count").is_some() && value["count"].as_u64().is_none() {
        return Err(format!("rule {id}.count must be an unsigned integer"));
    }
    Ok(())
}
fn string_array(value: Option<&Value>, where_: &str) -> Result<(), String> {
    if let Some(value) = value {
        let items = value
            .as_array()
            .ok_or_else(|| format!("{where_} must be an array"))?;
        if items.iter().any(|item| item.as_str().is_none()) {
            return Err(format!("{where_} entries must be strings"));
        }
    }
    Ok(())
}
fn pattern_array(value: Option<&Value>, where_: &str) -> Result<(), String> {
    let items = value
        .and_then(Value::as_array)
        .ok_or_else(|| format!("{where_} must be an array"))?;
    for item in items {
        pattern(item, where_)?;
    }
    Ok(())
}
fn pattern(value: &Value, where_: &str) -> Result<(), String> {
    let object = value
        .as_object()
        .ok_or_else(|| format!("{where_} must be an object"))?;
    fields(
        object.keys().map(String::as_str),
        &[
            "args",
            "guard",
            "kind",
            "name",
            "orderings",
            "receiver",
            "unguarded",
        ],
        where_,
    )?;
    if object.is_empty() {
        return Err(format!("{where_} must name at least one selector"));
    }
    for key in ["args", "guard", "name", "receiver"] {
        if value.get(key).is_some() && value[key].as_str().is_none() {
            return Err(format!("{where_}.{key} must be a string"));
        }
    }
    for key in ["args", "guard", "receiver"] {
        validate_regex(value.get(key), &format!("{where_}.{key}"))?;
    }
    string_array(value.get("orderings"), &format!("{where_}.orderings"))?;
    if value.get("kind").is_some() {
        let kind = value["kind"]
            .as_str()
            .ok_or_else(|| format!("{where_}.kind must be a string"))?;
        if ![
            "call",
            "method",
            "macro",
            "assign",
            "mut_borrow",
            "return_if",
        ]
        .contains(&kind)
        {
            return Err(format!("{where_}: unknown event kind {kind}"));
        }
    }
    if value.get("unguarded").is_some() && value["unguarded"].as_bool().is_none() {
        return Err(format!("{where_}.unguarded must be a boolean"));
    }
    Ok(())
}
fn place(value: &Value, where_: &str) -> Result<(), String> {
    let object = value
        .as_object()
        .ok_or_else(|| format!("{where_} must be an object"))?;
    fields(
        object.keys().map(String::as_str),
        &["cfg", "file", "fn"],
        where_,
    )?;
    for key in ["cfg", "file", "fn"] {
        if value.get(key).is_some() && value[key].as_str().is_none() {
            return Err(format!("{where_}.{key} must be a string"));
        }
    }
    validate_regex(value.get("cfg"), &format!("{where_}.cfg"))?;
    Ok(())
}
fn validate_r7_allowed(value: Option<&Value>, id: &str) -> Result<(), String> {
    let Some(value) = value else { return Ok(()) };
    let entries = value
        .as_array()
        .ok_or_else(|| format!("rule {id}.allowed must be an array"))?;
    for entry in entries {
        let object = entry
            .as_object()
            .ok_or_else(|| format!("rule {id}.allowed entry must be an object"))?;
        fields(
            object.keys().map(String::as_str),
            &["index", "reason"],
            &format!("rule {id}.allowed entry"),
        )?;
        if entry.get("index").and_then(Value::as_u64).is_none()
            || entry.get("reason").and_then(Value::as_str).is_none()
        {
            return Err(format!("rule {id}.allowed entries need index and reason"));
        }
    }
    Ok(())
}
fn validate_binds(value: Option<&Value>, id: &str) -> Result<(), String> {
    let binds = value
        .and_then(Value::as_array)
        .filter(|binds| !binds.is_empty())
        .ok_or_else(|| format!("rule {id} needs a non-empty array binds"))?;
    for bind in binds {
        let object = bind
            .as_object()
            .ok_or_else(|| format!("rule {id} bind must be an object"))?;
        fields(
            object.keys().map(String::as_str),
            &["orderings", "rule"],
            &format!("rule {id}.bind"),
        )?;
        required_string(bind, "rule", id)?;
        string_array(bind.get("orderings"), &format!("rule {id}.bind.orderings"))?;
    }
    Ok(())
}
fn validate_decl(value: Option<&Value>, id: &str) -> Result<(), String> {
    let decl = value
        .and_then(Value::as_object)
        .ok_or_else(|| format!("rule {id} needs decl object"))?;
    fields(
        decl.keys().map(String::as_str),
        &["count", "field", "owner", "static", "thread_local"],
        &format!("rule {id}.decl"),
    )?;
    for key in ["field", "owner", "static"] {
        if decl.get(key).is_some_and(|v| !v.is_string()) {
            return Err(format!("rule {id}.decl.{key} must be a string"));
        }
    }
    if decl.get("count").is_some_and(|v| v.as_u64().is_none()) {
        return Err(format!("rule {id}.decl.count must be an unsigned integer"));
    }
    if decl.get("thread_local").is_some_and(|v| !v.is_boolean()) {
        return Err(format!("rule {id}.decl.thread_local must be a boolean"));
    }
    let has = |key: &str| decl.contains_key(key);
    let is_static = has("static") && !has("owner") && !has("field");
    let is_field =
        has("owner") && has("field") && !has("static") && !has("count") && !has("thread_local");
    if !is_static && !is_field {
        return Err(format!(
            "rule {id}.decl needs either static (with optional count, thread_local) or owner and field"
        ));
    }
    Ok(())
}
