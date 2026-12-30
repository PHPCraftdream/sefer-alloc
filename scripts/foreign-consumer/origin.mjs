// Where a Cargo.lock takes our crates from. A crate replaced by its local archive has no `source`.

/**
 * @param lock      text of Cargo.lock
 * @param ours      names of all our publishable crates
 * @param expected  names that must be in the lock
 * @param released  names that must come from crates.io; every other crate of ours must not
 */
export function originProblems(lock, ours, expected, released = []) {
  const source = new Map();
  const out = [];
  for (const part of lock.replaceAll('\r\n', '\n').split('[[package]]\n').slice(1)) {
    const name = /^name = "([^"]+)"$/m.exec(part)[1];
    if (!ours.includes(name)) continue;
    if (source.has(name)) out.push(`${name}: two versions`);
    source.set(name, /^source = "([^"]+)"$/m.exec(part)?.[1]);
  }
  for (const name of expected) if (!source.has(name)) out.push(`${name}: not used`);
  for (const [name, from] of source) {
    if (released.includes(name) && !from?.startsWith('registry+')) out.push(`${name}: not from crates.io`);
    if (!released.includes(name) && from) out.push(`${name}: not from its archive but from ${from}`);
  }
  return out;
}
