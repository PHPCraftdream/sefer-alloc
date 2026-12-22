# P632 stage 2: builds and launches, sourced by the steps of
# .github/workflows/p632-slow-mode.yml. OUT and BIN may be preset.
OUT="${OUT:-$RUNNER_TEMP/out}"
BIN="${BIN:-$OUT/bin}" # P631 ran its binaries from this path: argv[0] is on the stack
TOOL="${TOOL:-python3 -B -I -X utf8 docs/perf/p632/p632_tools.py}"

build() { # name, features, link-order seeds...
  local name=$1 features=$2 seed target="$RUNNER_TEMP/t-$1"
  shift 2
  for seed in "$@"; do
    CARGO_TARGET_DIR="$target" cargo rustc --locked --release --example g1_wild_judge \
      --features "$features" -- -C link-arg=-Wl,--shuffle-sections='.text*'=$seed \
      > "$RUNNER_TEMP/build.log" 2>&1 || { tail -n 40 "$RUNNER_TEMP/build.log"; return 1; }
    cp "$target/release/examples/g1_wild_judge" "$BIN/$name-$seed"
  done
  local first="$BIN/$name-$1" count
  count="$(objdump -d --no-show-raw-insn "$first" | grep -c prefetchw || true)"
  echo "$name prefetchw=$count features=$features" | tee -a "$OUT/features.txt"
  echo "== $name" >> "$OUT/feature-tree.txt"
  cargo tree --locked --features "$features" -e normal --prefix none -f '{p} [{f}]' \
    | grep -E '^sefer-(alloc-core|registry) ' | sort -u >> "$OUT/feature-tree.txt"
  # where the writable sections and the allocator's statics sit inside a page
  echo "== $name" >> "$OUT/sections.txt"
  readelf -SW "$first" | grep -E ' \.(data|data\.rel\.ro|bss|tbss|tdata|got) ' >> "$OUT/sections.txt"
  nm -C "$first" | grep -E ' [bBdD] .*(sefer|SEFER)' >> "$OUT/sections.txt" || true
}

run() { # schedule file: part condition binary pad scale scenario rep
  local part cond bin pad scale scen rep line rc spaces
  while read -r part cond bin pad scale scen rep <&3; do
    rc=0
    case $cond in
      S | P) # P631's launch
        line=$(env -i PATH="$PATH" HOME="$HOME" "$BIN/$bin" "$scen" sefer 1 "$scale") || rc=$? ;;
      E | PE) # the environment block of stage 1
        line=$(env -i P632=1 P632_HEAP_PAD=00000 P632_PAD= "$BIN/$bin" "$scen" sefer 1 "$scale" 2> /dev/null) || rc=$? ;;
      L) # a python parent, P631's environment
        line=$($TOOL one p631 "$BIN/$bin" "$scen" "$scale") || rc=$? ;;
      ALL) # stage 1
        line=$($TOOL one probe "$BIN/$bin" "$scen" "$scale") || rc=$? ;;
      R) # no randomisation, the stack moved by 16 B per pad
        printf -v spaces '%*s' $((16 * pad)) ''
        line=$(env -i PATH="$PATH" HOME="$HOME" PAD="$spaces" setarch x86_64 -R "$BIN/$bin" "$scen" sefer 1 "$scale") || rc=$? ;;
      *)
        echo "unknown condition $cond" >&2
        return 1
        ;;
    esac
    case $line in '{'*) ;; *) line=null ;; esac
    printf '{"part":"%s","cond":"%s","bin":"%s","pad":%s,"scale":"%s","rep":%s,"rc":%s,"rec":%s}\n' \
      "$part" "$cond" "$bin" "$pad" "$scale" "$rep" "$rc" "$line" >> "$OUT/raw.jsonl"
  done 3< "$1"
}

part() { # schedule name: write its launch list, then run it
  $TOOL schedule "$1" --out "$OUT" > "$RUNNER_TEMP/$1.txt"
  run "$RUNNER_TEMP/$1.txt"
  echo "$1: $(wc -l < "$RUNNER_TEMP/$1.txt") launches"
}
