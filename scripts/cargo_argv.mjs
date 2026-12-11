// Structure-limit split (post-#420 cleanup): the cargo argv-building helpers
// moved verbatim out of `check-matrix.mjs`, which re-exports them so every
// existing import path (`check-all.mjs`, `run-check-matrix.mjs`) stays
// byte-identical. No behavior change.

/** Sentinel used in `features` to mean "--all-features" rather than a literal
 * feature-string value (there is no single feature named "__all__"). */
export const ALL_FEATURES_SENTINEL = '__all__';

/**
 * Resolve one row's cargo args for a given `kind`-appropriate subcommand.
 * Centralizes the "how do --features / --bench / target flags get built"
 * logic so `check-all.mjs` and `run-check-matrix.mjs` build byte-identical
 * argv from the same row.
 */
export function rowToCargoArgs(row) {
  const args = [];
  if (row.kind === 'clippy') {
    args.push('clippy');
    if (row.target) {
      args.push(row.target.flag, row.target.name);
    } else if (row.libOnly) {
      // R34-3 (task #522): `--lib` (not `--all-targets`) scopes this row to
      // the actual shipped-library semver surface — used for the plain
      // `production` (no `internals`) row, since `tests/`'s ~106 files that
      // reach `alloc_core`/`global`/`registry` directly cannot compile
      // without `internals` and `--all-targets` would therefore fail for a
      // reason unrelated to what this row exists to check (whether the
      // LIBRARY compiles clean under the actual shipping default).
      args.push('--lib');
    } else {
      args.push('--all-targets');
    }
  } else if (row.kind === 'check') {
    args.push('check');
    if (row.target) {
      args.push(row.target.flag, row.target.name);
    }
  } else if (row.kind === 'test') {
    args.push('test');
    if (row.target) {
      args.push(row.target.flag, row.target.name);
    }
  } else {
    throw new Error(`unknown check kind: ${row.kind}`);
  }

  if (row.features === ALL_FEATURES_SENTINEL) {
    args.push('--all-features');
  } else if (row.features) {
    args.push('--features', row.features);
  }

  // Validated extraArgs (e.g. `--tests` on the broad carve-first check row):
  // appended after the normal subcommand/target/features flags and BEFORE
  // any clippy `--` passthrough. Items must be nonempty strings and become
  // literal argv entries — no shell strings are built here.
  if (row.extraArgs !== undefined) {
    if (
      !Array.isArray(row.extraArgs) ||
      row.extraArgs.some((a) => typeof a !== 'string' || a === '')
    ) {
      throw new Error(
        `extraArgs must be an array of nonempty strings (row ${row.id ?? '?'})`,
      );
    }
    args.push(...row.extraArgs);
  }

  if (row.kind === 'clippy') {
    args.push('--', '-D', 'warnings');
  }

  return args;
}

/** Human-readable label for a row, used in log headers. */
export function rowLabel(row) {
  const feat =
    row.features === ALL_FEATURES_SENTINEL
      ? '--all-features'
      : row.features
        ? `--features "${row.features}"`
        : '(default features)';
  const target = row.target ? ` ${row.target.flag} ${row.target.name}` : '';
  const env = row.env
    ? ` [env: ${Object.entries(row.env)
        .map(([k, v]) => `${k}="${v}"`)
        .join(' ')}]`
    : '';
  return `${row.kind}${target} ${feat}${env}`;
}
