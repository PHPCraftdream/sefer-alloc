# ghost-lint

Checks Rust sources against rules **you** write about concurrent code:

- this `store` must stay `Release`;
- this call must come before that one;
- only this function may write that field.

The compiler accepts a `Release` weakened to `Relaxed`, and tests on x86 usually pass too.
`ghost-lint` fails the build when someone makes that edit, and names the rule that was broken.

It reads source text (parsed with [`syn`](https://crates.io/crates/syn)), so it needs no build of
your project and takes seconds. It is not a proof: it does not know whether your protocol is
right, only whether the code still does what the rule says. Use it next to loom, Miri or
ThreadSanitizer, not instead of them. See [What it does not do](#what-it-does-not-do).

- [Quick start](#quick-start)
- [Commands](#commands)
- [The catalog](#the-catalog)
- [Selecting an operation](#selecting-an-operation)
- [The ten kinds of rules](#the-ten-kinds-of-rules)
- [Fixtures: proof that a rule can fail](#fixtures-proof-that-a-rule-can-fail)
- [Checking macros](#checking-macros)
- [In CI](#in-ci)
- [As a library](#as-a-library)
- [What it does not do](#what-it-does-not-do)

## Quick start

```text
cargo install ghost-lint
```

Say `src/lib.rs` has a flag that one thread raises and another reads:

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Release);
    }
}
```

Put a file `ghost-rules.json` in the project root:

```json
{
  "rules": [
    {
      "id": "flag/raise",
      "kind": "R1",
      "file": "src/lib.rs",
      "fn": "Flag::raise",
      "site": { "name": "store", "receiver": "^self\\.ready$" },
      "orderings": ["Release"]
    }
  ]
}
```

Run `ghost-lint check`. It prints `0 violation(s)`. Change `Release` to `Relaxed` and run it again:

```text
src/lib.rs:3: [flag/raise] Flag::raise: self.ready.store ordering ["Relaxed"], rule requires ["Release"]
[ghost-lint] check: 1 rule(s), 1 violation(s)
```

If `Flag::raise` is renamed or removed, the rule fails too: a rule that finds nothing to check is
an error, not a pass.

## Commands

| Command | What it does |
|---|---|
| `ghost-lint check` | checks every rule against the sources |
| `ghost-lint selftest` | checks the rules themselves on [fixtures](#fixtures-proof-that-a-rule-can-fail) |
| `ghost-lint spans --file src/lib.rs` | prints the lines each rule protects in that file, as `rule-id first-line last-line`; for scripts that ask "did this change touch a protected place?" |

Options:

| Option | Commands | Default |
|---|---|---|
| `--root DIR` | all | the current directory |
| `--catalog FILE` | all | `ghost-rules.json`, relative to the root |
| `--fixtures DIR` | `selftest` | `fixtures_path` of the catalog, relative to the root |
| `--file PATH` | `spans` | required; relative to the root |
| `--stdin` | `spans` | reads the text of that file from standard input instead of the disk |

Exit codes: `0` everything holds, `1` a rule is broken or a fixture failed, `2` wrong arguments or
a wrong catalog.

## The catalog

One JSON object:

| Field | Meaning |
|---|---|
| `rules` | required, at least one rule |
| `settings` | optional, see below |
| `version`, `doc`, `protocols`, `scopes`, `test_fn`, `test_fn_doc`, `test_fn_scope` | optional, for your own notes and scripts; the checker does not read them |

`settings`:

| Setting | Default | Meaning |
|---|---|---|
| `source_dirs` | `["src", "tests"]` | directories to read `.rs` files from. A workspace usually needs `"crates"` here; `"src/"` and `"./src"` mean `"src"`, and `"."` is the whole project |
| `fixtures_path` | `"tests/fixtures"` | where `selftest` looks |
| `ghost_macros` | `[]` | names of your [checking macros](#checking-macros); R6 and part of R9 need them |
| `ghost_cfg` | `"ghost"` | regular expression for the `cfg` that turns checking code on; used by R9 |

Every rule has `id` (unique, any text; `area/what` reads well) and `kind` (`R1` to `R10`).
Every rule also accepts these fields, which the checker does not read: `reason`, `protocol`,
`terms`, `tests`, `fixtures`, `mutants`. Fill in `reason`: it tells the next person why the rule
exists.

Mistakes in the catalog are errors: an unknown field, an unknown kind, a value of the wrong type,
a bad regular expression, a repeated `id`, an empty list of rules.

**Names of functions.** `fn` is `Type::method` for methods and `name` for free functions. Modules
are not part of the name. If two functions in the file have the same name, the rule reports it
instead of guessing.

**Paths** are relative to the root. In `files` and `exclude`, `*` matches inside one directory and
`**` across directories.

## Selecting an operation

Fields such as `site`, `before`, `after`, `action`, `target` and the entries of `sites` select
operations inside a function. All the selectors you give must match:

| Selector | Matches |
|---|---|
| `name` | exact name of the method, function, macro or assigned field |
| `receiver` | regular expression on what stands before the dot, or on the path before a function name |
| `args` | regular expression on the arguments, joined with commas |
| `orderings` | exact list of orderings among the arguments |
| `kind` | `method`, `call`, `macro`, `assign` (`x.field = …`), `mut_borrow` (`&mut x.field`) or `return_if` (`if … { return }`) |
| `guard` | regular expression on the condition of some enclosing `if`, `while` or `match` arm |
| `unguarded` | `true`: no enclosing `if`, `while` or `match` at all |

**Spaces are removed** before regular expressions are applied: write `^self\\.ready$`, and `a<b`
for `a < b`. A regular expression matches anywhere in the text unless you add `^` and `$`.

## The ten kinds of rules

| Kind | In short |
|---|---|
| [R1](#r1-the-ordering-of-one-operation) | this operation has this ordering |
| [R2](#r2-the-full-list-of-atomic-operations) | the function has these atomic operations and no others |
| [R3](#r3-this-comes-before-that) | A comes before B |
| [R4](#r4-only-under-a-condition) | A happens only under this condition |
| [R5](#r5-only-these-functions-may-do-it) | only these functions do A |
| [R6](#r6-the-checking-macro-is-still-there) | the function has a checking macro with this id |
| [R7](#r7-two-functions-stay-the-same) | two functions have the same atomic operations |
| [R8](#r8-the-model-matches-the-code) | a loom model uses the ordering that the code uses |
| [R9](#r9-checking-code-changes-nothing) | checking code does not change the program |
| [R10](#r10-the-shape-of-a-declaration) | this field or static has this type |

In each section the first Rust example passes the rule and the second one is rejected.

### R1: the ordering of one operation

`file`, `fn`, `site` (one [selector](#selecting-an-operation)) and `orderings` are required.
`count` says how many operations `site` must find; the default is 1. Two orderings are listed for
operations such as `compare_exchange`: `["AcqRel", "Acquire"]`. An empty list means "no ordering
here", for a call that is not atomic itself.

```json
{
  "id": "flag/raise",
  "kind": "R1",
  "file": "src/lib.rs",
  "fn": "Flag::raise",
  "site": { "name": "store", "receiver": "^self\\.ready$" },
  "orderings": ["Release"]
}
```

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Release);
    }
}
```

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Relaxed);
    }
}
```

### R2: the full list of atomic operations

`file`, `fn` and `sites`, a list of selectors. Every operation with an ordering must match one
entry, and every entry must be used once. It catches an added operation, which R1 does not see.

```json
{
  "id": "flag/raise-inventory",
  "kind": "R2",
  "file": "src/lib.rs",
  "fn": "Flag::raise",
  "sites": [{ "name": "store", "receiver": "^self\\.ready$", "orderings": ["Release"] }]
}
```

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Release);
    }
}
```

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Release);
        self.count.fetch_add(1, Ordering::Relaxed);
    }
}
```

### R3: this comes before that

`file`, `fn`, `before` and `after`. Every `after` needs an earlier `before` in the same block or
in a block around it. A `before` inside an `if` does not count, because it may be skipped; set
`nested_before` to `true` to accept it.

```json
{
  "id": "queue/write-then-publish",
  "kind": "R3",
  "file": "src/lib.rs",
  "fn": "Queue::push",
  "before": { "name": "write_slot" },
  "after": { "name": "store", "receiver": "^self\\.tail$" }
}
```

```rust
impl Queue {
    fn push(&self, item: u64) {
        self.write_slot(item);
        self.tail.store(1, Ordering::Release);
    }
}
```

```rust
impl Queue {
    fn push(&self, item: u64) {
        self.tail.store(1, Ordering::Release);
        self.write_slot(item);
    }
}
```

### R4: only under a condition

`file`, `fn`, `action`, and at least one of:

- `guard`: the action stands inside an `if`, `while` or `match` whose condition matches. In an
  `else` branch the condition is recorded as `!(condition)`.
- `guard_return`: the action stands after `if condition { return … }` without `else`, in the same
  block or in a block around it, and that condition matches.

```json
{
  "id": "slot/free-last",
  "kind": "R4",
  "file": "src/lib.rs",
  "fn": "Slot::release",
  "action": { "name": "free" },
  "guard_return": "!=1$"
}
```

```rust
impl Slot {
    fn release(&self) {
        if self.refs.fetch_sub(1, Ordering::AcqRel) != 1 {
            return;
        }
        self.free();
    }
}
```

```rust
impl Slot {
    fn release(&self) {
        self.refs.fetch_sub(1, Ordering::AcqRel);
        self.free();
    }
}
```

### R5: only these functions may do it

`files` (path patterns) and `target` (a selector) are required. `allowed` lists the functions that
may do it, `exclude` lists path patterns to skip. If nobody does it, the rule fails, because it
probably looks for an old name; with `forbid` set to `true`, finding nothing is what you want.

```json
{
  "id": "flag/only-raise-stores",
  "kind": "R5",
  "files": ["src/**"],
  "target": { "name": "store", "receiver": "\\.ready$" },
  "allowed": ["Flag::raise"]
}
```

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Release);
    }
}
```

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Release);
    }
    fn reset(&self) {
        self.ready.store(false, Ordering::Release);
    }
}
```

### R6: the checking macro is still there

`file`, `fn` and `ghost`: the function calls one of your [checking macros](#checking-macros) with
this text as the first argument. With `count`, exactly that many times. Needs
`settings.ghost_macros`; the example assumes `["check_assert"]`.

```json
{
  "id": "slot/refs-checked",
  "kind": "R6",
  "file": "src/lib.rs",
  "fn": "Slot::acquire",
  "ghost": "slot/refs-positive"
}
```

```rust
impl Slot {
    fn acquire(&self) {
        let before = self.refs.fetch_add(1, Ordering::Relaxed);
        check_assert!("slot/refs-positive", before > 0);
    }
}
```

```rust
impl Slot {
    fn acquire(&self) {
        self.refs.fetch_add(1, Ordering::Relaxed);
    }
}
```

### R7: two functions stay the same

`a` and `b`, each with `file` and `fn`, and `cfg` (a regular expression) if the file has several
functions of that name under different `cfg`. The names and orderings of their atomic operations
must be the same, in the same order. `allowed` lists accepted differences by position, counted
from 0: `[{ "index": 1, "reason": "why" }]`.

```json
{
  "id": "flag/twins",
  "kind": "R7",
  "a": { "file": "src/lib.rs", "fn": "Flag::raise" },
  "b": { "file": "src/lib.rs", "fn": "PaddedFlag::raise" }
}
```

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Release);
    }
}
impl PaddedFlag {
    fn raise(&self) {
        self.inner.store(true, Ordering::Release);
    }
}
```

```rust
impl Flag {
    fn raise(&self) {
        self.ready.store(true, Ordering::Release);
    }
}
impl PaddedFlag {
    fn raise(&self) {
        self.inner.store(true, Ordering::Relaxed);
    }
}
```

### R8: the model matches the code

A hand-written loom model proves nothing about the code once their orderings differ. Put a comment
`// ghost-bind: <rule id>` in the model, on the line of the operation or up to three lines above
it. `model` is the file, `binds` lists the rules that must be bound there.

- Bound to an R1 rule: the operation has the orderings of that rule. A bind may carry its own
  `orderings` instead.
- Bound to an R3 rule: within six lines after the comment, the name in `before` is called earlier
  than the name in `after`.

```json
{
  "id": "flag/model",
  "kind": "R8",
  "model": "tests/model.rs",
  "binds": [{ "rule": "flag/raise" }]
}
```

The bound rule, from R1 above:

```json
{
  "id": "flag/raise",
  "kind": "R1",
  "file": "src/lib.rs",
  "fn": "Flag::raise",
  "site": { "name": "store", "receiver": "^self\\.ready$" },
  "orderings": ["Release"]
}
```

`tests/model.rs`:

```rust
fn model(ready: &AtomicBool) {
    // ghost-bind: flag/raise
    ready.store(true, Ordering::Release);
}
```

```rust
fn model(ready: &AtomicBool) {
    // ghost-bind: flag/raise
    ready.store(true, Ordering::Relaxed);
}
```

### R9: checking code changes nothing

`files`, and optionally `exclude`. Checking code disappears from release builds, so it must not
change the program. The rule rejects:

- an argument of a [checking macro](#checking-macros) that assigns a field, takes `&mut` of a
  field, or calls a writing method. `write_methods` replaces the built-in regular expression for
  their names (`store`, `swap`, `fetch_…`, `compare_exchange…`, `write…`, `set_…`, `push…`,
  `insert`, `remove`, `take`, `replace`, `clear`);
- a struct field whose name starts with `ghost`;
- a path `ghost::…` outside a checking macro in code without the `ghost_cfg` condition. A rule may
  carry its own `ghost_cfg`. Files with `/ghost/` in their path are not asked this.

The example assumes `ghost_macros` is `["check_assert"]`.

```json
{
  "id": "checks/harmless",
  "kind": "R9",
  "files": ["src/**"]
}
```

```rust
impl Counter {
    fn read(&self) {
        check_assert!("counter/low", self.count.load(Ordering::Relaxed) < 10);
    }
}
```

```rust
impl Counter {
    fn read(&self) {
        check_assert!("counter/low", self.count.fetch_add(1, Ordering::Relaxed) < 10);
    }
}
```

### R10: the shape of a declaration

`file` and `decl`, which names either

- a struct field: `{ "owner": "Flag", "field": "ready" }`, or
- a static: `{ "static": "NAME" }`, with optional `thread_local` (`true` or `false`) and `count`
  when `cfg` variants repeat the name.

Then regular expressions: `ty` must match the type, `not_ty` must not match it, `init` must match
the initial value (statics only).

```json
{
  "id": "flag/ready-is-atomic",
  "kind": "R10",
  "file": "src/lib.rs",
  "decl": { "owner": "Flag", "field": "ready" },
  "ty": "^AtomicBool$"
}
```

```rust
struct Flag {
    ready: AtomicBool,
}
```

```rust
struct Flag {
    ready: Cell<bool>,
}
```

## Fixtures: proof that a rule can fail

A rule with a wrong regular expression can pass on any code. A fixture shows that the rule accepts
good code and rejects bad code. One directory per case:

```text
tests/fixtures/
  flag-raise/
    rule.json
    ok.rs                 the rule must accept it
    mutant_relaxed.rs     the rule must reject it; at least one mutant_*.rs
```

`rule.json` takes a rule from the catalog and points it at the file under test, written `$SRC`:

```json
{ "catalog": "flag/raise", "file": "$SRC" }
```

- Other fields replace the fields of the catalog rule. A path always needs replacing: `file`,
  `files` as `["$SRC"]`, `model`, or whole `a` and `b` objects.
- Without `catalog`, the file is a complete rule of its own.
- `catalog_rules` adds rules that an R8 case binds to.
- A mutant may start with `// expect: some text`; then a message must contain that text.

`ghost-lint selftest` fails if a mutant is accepted, if `ok.rs` is rejected, or if a catalog rule
has no fixture.

## Checking macros

Some projects compile extra assertions only for loom, Miri or a special test build, for example
`check_assert!("slot/refs-positive", before > 0)`. This tool calls such macros "ghost" macros:
they are not there in a release build. List their names in `settings.ghost_macros`:

- R6 checks that they stay in place;
- R9 checks that they only read;
- all other rules ignore operations inside their arguments.

If you have no such macros, you do not need R6, R9 or this setting.

## In CI

```sh
cargo install ghost-lint --locked
ghost-lint check
ghost-lint selftest
```

## As a library

`Catalog::load` reads a catalog, `check_tree` checks a source tree, `check_fixtures` runs the
fixtures, `spans` lists protected lines. The program is a thin layer over these four.

```text
let catalog = ghost_lint::Catalog::load("ghost-rules.json")?;
for v in ghost_lint::check_tree(".", &catalog)? {
    println!("{}:{}: [{}] {}", v.file, v.line, v.rule, v.message);
}
```

## What it does not do

- It does not prove that the code is correct. It keeps the code equal to what you wrote down.
- It does not know types and does not follow calls. `self.ready` is text; an operation moved into
  a helper function is no longer found, and the rule fails until you update it.
- It does not expand macros. It looks inside macro arguments only when they are ordinary
  expressions separated by commas.
- "Before" and "under a condition" are judged by the position in the source and by nesting. A
  `goto`-like flow through `break`, `?` or early returns is not analysed.
- It checks only the places your rules name. New code without a rule is not checked; R2 and R5
  help to notice it.

## Origin

Made for [sefer-alloc](https://github.com/PHPCraftdream/sefer-alloc), a memory allocator, where a
catalog of several hundred rules runs in CI. That
[catalog](https://github.com/PHPCraftdream/sefer-alloc/blob/main/docs/verification/ghost-rules.json)
and its
[fixtures](https://github.com/PHPCraftdream/sefer-alloc/tree/main/tests/ghost_lint_fixtures) are
larger examples.

## License

MIT or Apache-2.0, at your option.
