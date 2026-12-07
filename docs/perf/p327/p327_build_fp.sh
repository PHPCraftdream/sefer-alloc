#!/usr/bin/env bash
source "$HOME/.cargo/env" 2>/dev/null
cd "${P327_TREE:?path of the measured tree}" || exit 1
RUSTFLAGS='-C force-frame-pointers=yes' CARGO_PROFILE_RELEASE_DEBUG=line-tables-only CARGO_PROFILE_RELEASE_STRIP=none \
  nice -n 10 cargo build --release -j 4 --example g1_wild_judge --features production --target-dir "$HOME/p327-fp-target" 2>&1 | tail -3
which addr2line
sha256sum "$HOME/p327-fp-target/release/examples/g1_wild_judge"
