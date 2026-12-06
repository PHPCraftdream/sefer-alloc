#!/usr/bin/env python3
"""Shared THP-mode parsing rule for P318 (driver + reducer, single source).

The probe and machine.txt both emit the RAW `/sys/kernel/mm/transparent_hugepage/enabled`
line, e.g. `always [madvise] never`. The ACTIVE mode is the bracketed token.
ONE parsing rule lives here; the driver and the reducer must import it and
MUST NOT duplicate a divergent parser.

Rule (strict):
  - the input is a non-empty string;
  - it contains EXACTLY ONE bracket group `[...]`;
  - the bracketed token is one of always | madvise | never;
  - returns that token; anything else raises ValueError.

`selftest()` covers the positive fixture `always [madvise] never` and the
negative controls: bare `always`, bare `never`, missing brackets
(`always madvise never`), unallowed token, two bracket groups, empty input.
"""
import re

ALLOWED_TOKENS = ("always", "madvise", "never")
_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")


def parse_thp_token(raw):
    """Extract the active THP mode token from a raw THP enabled line.

    Returns the token (one of ALLOWED_TOKENS); raises ValueError otherwise.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"THP raw line must be a non-empty string, got {raw!r}")
    groups = _BRACKET_RE.findall(raw)
    if not groups:
        raise ValueError(f"THP raw line has no bracketed active mode: {raw!r}")
    if len(groups) != 1:
        raise ValueError(f"THP raw line must have exactly one bracket group, "
                         f"got {groups!r} in {raw!r}")
    token = groups[0]
    if token not in ALLOWED_TOKENS:
        raise ValueError(f"THP active token {token!r} not in {ALLOWED_TOKENS}")
    return token


def selftest():
    # positive: real full raw format
    assert parse_thp_token("always [madvise] never") == "madvise"
    assert parse_thp_token("[always] madvise never") == "always"
    assert parse_thp_token("always madvise [never]") == "never"

    def neg(raw):
        try:
            parse_thp_token(raw)
        except ValueError:
            return
        raise SystemExit(f"thp_mode selftest: {raw!r} was NOT rejected")

    neg("always")                     # no brackets at all
    neg("never")                      # no brackets at all
    neg("always madvise never")       # missing brackets
    neg("always [weird] never")       # token not allowed
    neg("[madvise] [always]")         # two bracket groups
    neg("")
    neg(None)
    print("thp_mode selftest ok: positive `always [madvise] never`, negatives "
          "always/never/missing-brackets/unallowed/two-groups rejected")


if __name__ == "__main__":
    selftest()
