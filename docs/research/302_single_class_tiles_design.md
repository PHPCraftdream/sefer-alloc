# #302 — size-segregated tiles для Small: дизайн class-on-tile

**Статус: DESIGN ONLY.** Source-based дизайн и арифметическая модель; не реализация и не эксперимент. Продуктовый код не менялся. Cargo, бенчмарки, Miri, Loom и Kani здесь не запускались. Метки: **SOURCE** — факт дерева; **MEASURED** — существующий результат; **MODEL** — расчёт; **HYPOTHESIS** — требует CI.

## 0. Вердикт

Рекомендация — ограниченный correctness-first CI-пилот, не GO на внедрение и не обещание выигрыша. 64 KiB классовые tiles потенциально уменьшают class-code metadata, но требуют нового маршрута выдачи Small по классам, раздельных segment cursors/pools и sidecar mode. В release StateByte updates и validation reads уже cfg-элиминированы на вызывающих путях; удаление его layout не означает устранения 262 KiB записываемого hot state и не объясняет P292 RSS. Сначала оставить StateByte/layout прежними и проверить 64 KiB issue/encoded в изолированном режиме; сжатая owner state map — отдельный gate.

## 1. Текущая раскладка и пути

### 1.1 Геометрия, class-code, header и offsets

| Факт | Код и следствие |
|---|---|
| Small segment / granules | **SOURCE:** 4 MiB segment, `MIN_BLOCK=16 B`, `SEGMENT/MIN_BLOCK=262,144` granules; leaf=256 granules/4 KiB; 1024 leaves; current class-map tile=1 KiB/64 granules. `crates/core/sefer-segment/src/support/size_classes.rs:84`; `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:27-41`; `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs:21-26`; `crates/core/sefer-segment/src/segment/segment_table/impl_group/table_constants.rs:119` |
| Class-code width | **SOURCE:** `class+1` занимает 6 бит; const assertion `SMALL_CLASS_COUNT<=63`. Таблица содержит 49 default / 55 medium / 58 medium-wide классов (feature-dependent); code — индекс, не byte-size. `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:21-23,62-64`; `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:42-53`; `crates/core/sefer-segment/src/support/size_classes.rs:111-165,237-238` |
| StateByte | **SOURCE:** byte/granule; `FOOTPRINT=SEGMENT/MIN_BLOCK=262,144 B` = **6.25%** от 4 MiB. Кодировка `(class+1)|(state<<6)`, LIVE=0, MAG=1, FREE=2. Код содержит allocator И1–И5; отдельно от Region/Handle namespace I1–I7. `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:15-56,76-91` |
| Release/debug split | **SOURCE:** `write`, `write_granule`, `set_state` имеют memory body только под `misuse-checks`/`debug_assertions`, иначе no-op. StateByte validation reads также cfg-gated на call sites (методы read сами не no-op). Значит footprint не равен release per-block accesses и не равен measured RSS. `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:137-159,180-203,225-234`; пример cfg-gated callsite: `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs:144-164` |
| `<1 KiB` class codes | **SOURCE:** `AtomicU8` на гранулу start; interior/virgin=0. Полный leaf payload=1024×256=**262,144 logical B**; leaf zero-init при promotion. Sidecar backing отдельно от segment. `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:1-5,27-35,194-200,394-424,607-628` |
| Tile records `>=1 KiB` | **SOURCE:** 4096 `AtomicU16` по 1 KiB = **8192 B/segment**. `(local_granule<<6)|(class+1)`; Acquire reader exact-local match, иначе leaf fallback. Start не обязан быть tile base: sizes не обязательно powers of two. `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:36-53,151-167,607-628`; `docs/perf/P259_CLASS_TILE_RECORDS.md:37-54` |
| Header | **SOURCE:** repr(C), segment base. Hot fields: bump +0x00, owner_state +0x08, magic +0x10, live_count +0x14, decommitted +0x18, kind +0x1c. `live_count` — plain owner-only u32; foreign producer не читает header. `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_impl.rs:248-275,276-337` |
| Reserved offsets | **SOURCE:** `page_map_off=align_up(sizeof(header),PAGE)`; BinTable starts `bin_table_off=page_map_off+PageMap::FOOTPRINT`; `state_byte_off=bin_table_off+2*BinTable::FOOTPRINT`, align-8; `small_meta_end` page-rounded после StateByte. PageMap footprint=PAGES_PER_SEGMENT; BinTable=`SMALL_CLASS_COUNT*4`. Формула резервирует два BinTable footprints; `SegmentMeta::bin_table()` views first offset — не выводить отсюда две действующие freelist tables. Pins: header<=PAGE, page_map_off==PAGE, terminal words до page-map, small_meta_end()+PAGE<=SEGMENT. `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:14-40,66-72`; `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/descriptors.rs:154-173,347-373`; `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/layout_asserts.rs:20-21,54-60,74-79` |
| Retained reset | **SOURCE:** `Node::zero` может реально обнулить used StateByte range `[payload_start/16,old_bump/16)` даже когда ordinary release writes — no-op; reset затем проходит route class sidecar. `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs:225-281,283-308` |

StateByte/page-map/bin table — внутри segment; ClassLeaves/SmallSidecar — отдельный route-sidecar backing. Backing может быть OS-zeroed Vmem, System fallback, Miri explicit-zero или Linux slab: first-touch/residency зависят от пути. `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:35-72`; `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs:28-43`; `crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs:1-40,51-70`; `crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs:137-150`.

### 1.2 Alloc/free отдельно для 64 B и 1 KiB

«Cache line» — приблизительная logical line metadata, к которой обращается путь, **не** аппаратный miss. Линия может оставаться resident; Callgrind simulation — не PMU. `docs/perf/P292_G1_DECOMPOSITION.md:11-12,22-28,38-41`.

| Path | 64 B class | 1 KiB class |
|---|---|---|
| Alloc magazine hit | **SOURCE:** tcache pop. StateByte transition/read только debug/misuse; release `set_state` no-op. Tcache lines; leaf не нужен, magazine class-indexed. `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:35-53,131-140` | То же; current U16 tile record не обязателен для magazine pop. |
| Alloc miss/refill, BinTable hit | Owner читает class BinTable head и pops intrusive links; refill блоки помещает в magazine (MAG), один возвращает LIVE. `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:509-629`; `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:74-112` | То же, class известен. |
| Fresh bump/refill | `try_carve_batch` prepares leaf groups and writes AtomicU8 class starts; StateByte write is a release no-op; bump/live_count updated in batches. `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:831-904,917-996` | Для block size >=1 KiB route выбирает tile mode по byte-size, bypasses leaf promotion, пишет U16 record per start; start не обязан совпасть с tile base. `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:49-53,301-331,531-577,579-605` |
| Own free, magazine | Own free does not read or update a ClassLeaves record. Release StateByte accesses are cfg-off; debug/misuse checks are cfg-only. Memo-hit lane reads header kind + tcache; full-mag flush adds block link + BinTable. `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:28-99`; `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:554-599` | То же; free знает class из layout, U16 tile record не нужен. |
| Own direct substrate/bin free | Alignment/owner guards; StateByte exact compare только debug/misuse; пишет intrusive next + BinTable head; release StateByte write no-op. `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs:42-50,123-180` | То же. |
| Foreign publish | Producer маскирует address к segment key, pin-ит route; header/payload не читает. Release exact `encoded` guard cfg-off; debug/misuse `encoded` всегда Acquire-load-ит один U16 tile record, в том числе для 64 B, затем при no exact match читаются leaf pointer slot и (если pointer non-null) AtomicU8 code; pending word `fetch_or(SeqCst)` — publication point. `crates/core/sefer-registry/src/registry/heap_core_xthread/routing.rs:32-76,84-138`; `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs:101-136` | То же; debug/misuse encoded сначала U16 record + local index, возможен leaf fallback. В release validation read отсутствует. |
| Owner drain/reclaim | `BitmapCut::pop` obtains class through encoded(offset/16): always Acquire-loads one U16 record; for 64 B, on exact mismatch it then reads leaf-pointer table slot and, if non-null, AtomicU8 class-code slot. Owner reclaim updates BinTable/live_count; StateByte checks cfg-only. `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs:367-399,420-469`; `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_reclaim.rs:47-125`; `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:607-628` | Acquire U16 record + exact-local; leaf fallback если record не names offset; далее те же owner updates. |

### 1.3 Измерения и причинность

- **MEASURED, P292** (hosted AMD EPYC 9V45, THP madvise): Sefer/mimalloc process CPU ratios grow64 1.192, growmix 1.311, regrow 1.265, wild 1.270, phase 1.130, grow1k 1.030 (интервал grow1k включает 1), large 0.679; peak RSS ratios **grow64=1.122, grow1k=1.074, growmix=1.123, regrow=1.123, wild=0.283, phase=0.574, large=0.430**. User/kernel ratios: grow64 1.227/1.142, grow1k 0.841/1.116, growmix 1.348/1.254, regrow 1.298/1.198, wild 1.301/1.161, phase 1.101/1.497, large 0.488/0.688. `docs/perf/P292_G1_DECOMPOSITION.md:11-21,33-37,77-85`.
- **MEASURED, P292:** allocator-code simulated LL misses выше mimalloc в нескольких workloads, но связь misses с временем не установлена, hardware counter отсутствовал. `docs/perf/P292_G1_DECOMPOSITION.md:22-28,38-41`.
- **MEASURED, P259, другое дерево/CPU:** 1 KiB records убрали leaf promotions для >=1 KiB; measured gains/costs относятся к тому дизайну, не предсказывают 64 KiB tiles/AMD P292. `docs/perf/P259_CLASS_TILE_RECORDS.md:10-24,86-127,129-148,259-268`.
- **MEASURED negative, P221:** coloring probe NULL по real-host time (`docs/perf/P221_SEGMENT_META_COLOR_NULL.md:6-17`); P292 также не устанавливает перенос simulated misses в wall time (`docs/perf/P292_G1_DECOMPOSITION.md:38-41`).
 Исторический B4 StateByte report (другое дерево/эксперимент) прошёл Ir gates, но RSS gate был **NO-GO**: +12.5% против порога +5%; это не результат P292 и не доказательство текущей причины RSS. `docs/perf/B4_STATE_BYTE.md:27-42,54-82`.
- **Не установлено:** StateByte’s 6.25% layout share вызвал P292 RSS ratios. Release state accesses cfg-elided; P292 process-level RSS не отделяет reserved footprint, first-touch, sidecar backing, reset zeroing и OS page rounding. Арифметика не доказывает причинность.

## 2. Tiles Small с разделением по классам

### 2.1 Геометрия и маршрутизация классов

**Обязательно разделить режимы сегментов.** Не смешивать legacy bump и class-on-tile allocations в одном segment: starts/maps могут пересечься, а zero record не отличит unassigned legacy region от virgin Tile64 tile. Предлагается immutable route/sidecar mode `Legacy`/`Tile64`, установленный до route publication. Tile64 Small segments обслуживают eligible B<64 KiB через per-class tile queues; zero record возвращает 0 без legacy leaf fallback. B>=64 KiB, unsupported alignment, Primordial и Large остаются на legacy paths/segments. Нужны segregated segment pools/cursors и tile queues — существенная цена.

**МОДЕЛЬ геометрии:** 64 address tiles × 64 KiB=4 MiB; `tile_index=offset>>16`, `local=offset&0xffff`. Metadata занимает ранние offsets: 64 record slots, но <64 полностью usable payload tiles. Base mask `crates/platform/sefer-platform/src/os.rs:151-153`; shift 22 `crates/core/sefer-segment/src/segment/segment_table/impl_group/table_constants.rs:119`. Текущий ordinary Small `small_meta_end` около 270 KiB (layout-dependent); не считать все tiles payload. `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:35-72`; `docs/perf/B4_STATE_BYTE.md:86-95`.

Назначить каждой tile один class и выдавать монотонные пакеты stride B; freelist reuse сохраняет tile/class. Для tile t определить `tile_base=t*65536`, `tile_end=tile_base+65536`, `tile_start=max(tile_base,payload_start)` (Small: `payload_start=small_meta_end`; для другого kind — его metadata/payload lower bound), `first=align_up(tile_start,B)`, `local_first=first-tile_base`. Геометрические обязательные проверки: `tile_base<=first`, `first+B<=tile_end`, `tile_end<=SEGMENT`; каждый slot `first+k*B` должен целиком оставаться в этой tile. Эта lower-bound поправка критична: исходное `align_up(t*65536,B)` может поместить первый старт tile 4 в metadata, если `small_meta_end` заходит в неё. Это P0 geometry gate, не предполагать его пройденным. Page/decommit frontier constraints — отдельные проверки, не следуют из этих tile bounds. B=1200 не обязан начинаться у tile base. `align_up` произвольного divisor: `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/descriptors.rs:13-21`; geometric sizes не обязаны быть powers-of-two: `docs/research/256_class_code_layout_design.md:168-189`; layout boundary: `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:35-72`.

Waste от начального выравнивания + хвоста <2B/tile; при B около 64 KiB может быть существенным, некоторые tiles не вместят блок. Классы >=64 KiB, Large, over-aligned paths и realloc class changes вне пилота. Tile, пересекающий metadata boundary, может содержать Tile64 payload только начиная с рассчитанного `first>=small_meta_end`; байты до этого lower bound никогда не являются slots. Primordial остаётся на legacy path. Realloc class change использует allocate-copy-free/move, не reinterpret slot: `crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs:139-240`; `crates/core/sefer-segment/src/support/size_classes.rs:111-159`; `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:1-35`.

### 2.2 Запись класса и exact `encoded(g)`

64 sidecar AtomicU32 records, по одной/address tile. Bits 0..5: `class+1`; bits 6..18: `high_water` 0..4096; остальные зарезервированы. Assigned tile при high-water=0 содержит ненулевой class; ноль означает virgin/unassigned в Tile64 mode. High-water — монотонный issued prefix, не live count/occupancy.

`encoded(g)` с pinned route sidecar:
1. Mask address до segment base; вычислить offset, tile index, local.
2. Immutable route mode выбирает decoder: Legacy — ClassLeaves; Tile64 — Acquire load U32. Zero в Tile64 возвращает 0, без leaf fallback.
3. Декодировать class/B; вычислить first aligned start. Проверить `local>=first`, `(local-first)%B==0`, `(local-first)/B < high_water`. Вернуть class+1 только exact previously-issued block start; interior/padding/virgin/beyond-prefix=0.
4. Не читать header/bump/PageMap/payload; не разыменовывать producer pointer.

Для non-power-of-two `% B` возможен integer div/rem или reciprocal multiply/shift. Таблица содержит divisibility reciprocals: `crates/core/sefer-segment/src/support/size_classes.rs:212-235`; helper/codegen cost нужно измерить.

**Publication order:** установить route mode до producer-visible route publication; preflight tile/state/capacity до bump mutation; инициализировать slot state до Release high-water prefix. Producer Acquire-loads record, затем existing pending `fetch_or(SeqCst)` under RoutePin. Дырок нет. Reassign/reset ждёт pending/cut/reclaim и route-pin/scan quiescence. Не допустить, чтобы zero record разрешил ClassLeaves fallback вернуть stale class: очистить legacy leaves до Release-clear новой записи либо отключить fallback в Tile64 mode. P7: `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs:81-129`; reset order precedent: `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:169-239`.

Mode immutable до route teardown, читается через pinned sidecar, не из header. Проверить `small-sidecar/uses-class-leaves`: `docs/verification/ghost-rules.json:4926-4953`.

### 2.3 Owner map и lifecycle

Owner-only 2-bit/slot map: `00=virgin`, `01=LIVE`, `10=MAG`, `11=FREE`; class в tile record. Размер/tile=`ceil(2*floor(65536/B)/8)`. Переходы: carve -> LIVE/MAG; free -> MAG/FREE; magazine issue -> LIVE; bin pop/reclaim -> LIVE/FREE; reset -> virgin. Foreign publisher карту не меняет; published block остаётся owner-LIVE до drain.

**Модель descriptor, не ABI:** 8 B на каждую из 64 address tiles: `state_offset:u32`, `free_next:u8` (tile index/sentinel), `live_slots:u16`, `flags:u8`; class/high-water в AtomicU32. Owner map/descriptors/records — одно preallocated, zeroed route-sidecar backing; без System allocation per alloc, payload/header access и OOM после bump. Layout требует pins. При сохранённом StateByte карта в пилоте — optional oracle, performance gain не заявляется.

| Lifecycle | Требование и источник |
|---|---|
| Pool retain | Сохранить bump/bin lists; не reassign tile при admission. `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs:58-121,336-343,873-881` |
| Reclaim/drain | Class через `encoded`; обновить BinTable/live count; сохранить tile class пока старые slots релевантны. `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_reclaim.rs:47-125`; `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs:367-399` |
| Retained decommit | Clear state/tile metadata с ordering, не оставлять stale class после bump rewind. `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs:149-308`; `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:169-239` |
| Pins/drop/release | Sidecar backing release только после route pin/cut lifecycle. `crates/core/sefer-registry/src/registry/heap_core_xthread/routing.rs:84-138`; `crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs:18-40` |

`live_count==0` не доказывает отсутствие counted RoutePins/owner scan borrows (`docs/research/256_class_code_layout_design.md:297-318`). Retained reset очищает promoted leaves до 4096 U16 records; R3 `class-leaves/reset-leaf-before-tile-clear`: `docs/verification/ghost-rules.json:4708-4738`. Новый record безопасно clear в 0 только после legacy fallback clear или в Tile64 mode без fallback.

### 2.4 Приближённая cache-line model (не misses/Ir)

| Path | Current 64 B | Current 1 KiB | Proposed Tile64 |
|---|---|---|---|
| Alloc magazine hit, release | tcache slot/count; StateByte 0 per block; no class sidecar | То же; U16 record не требуется | tcache; возможно owner state-map line |
| Alloc refill/bump | Release issue: one logical AtomicU8 byte per start; see group arithmetic below. | Release issue: one logical AtomicU16 record (2 B) per start; see group arithmetic below. | packed map lines over prefix; record line per batch high-water/class update; descriptor/cursor/header |
| Own free, magazine | Release: no ClassLeaves record read/update and no StateByte access; header kind + tcache. Debug/misuse StateByte validation is cfg-only; full-mag flush adds block-link/BinTable. | То же; own free не требует U16 record. | header/tcache; map line при 2-bit transition |
| Foreign publish, release | Release: route + pending AtomicU64, no encoded guard. Debug/misuse: `encoded` does one U16 Acquire load, then on 64 B exact mismatch reads the leaf-pointer slot and, if non-null, AtomicU8 code. | Same: debug/misuse always reads U16 Acquire; exact hit avoids leaf fallback. | route + U32 Acquire + pending word under RoutePin |
| Owner drain/reclaim | All builds: one U16 record read (one logical record-line access, 2 B) per `encoded`, for every class; on 64 B exact mismatch, additionally reads the leaf-pointer table slot and, only if the pointer is non-null, the AtomicU8 class-code line. StateByte checks cfg-only. | All builds: one U16 Acquire record load; exact-local hit avoids leaf fallback, otherwise fallback; StateByte checks cfg-only. | pending + U32 record + owner-map/BinTable/link; exact-start arithmetic |

**Source-derived Alloc issue arithmetic (64 B logical class-code lines):** 64 adjacent `AtomicU8` records, one byte for each granule-indexed start, occupy one 64 B line. For an actual 64 B allocation class, starts are four granules apart, so 16 neighboring block starts fall in one line and 64 such block starts span four lines. For >=1 KiB, the `AtomicU16` table has one record per 1 KiB tile: 32 neighboring starts × 2 B = 64 B, one line. This is group/amortized footprint arithmetic, not hardware misses and not a required cold line on each operation; alignment, path, and residency matter.

**Release/debug split:** release own-free StateByte reads/writes are cfg-off; own-free does not read or update a `ClassLeaves` record. Foreign publish's exact encoded guard is cfg-off in release, but owner drain/reclaim calls encoded and its U16 Acquire load occurs in any build. For encoded/drain, there is one U16 record load for every class; the 64 B fallback additionally loads the `mixed[leaf]` pointer-table slot and, only if non-null, the AtomicU8 class-code slot. A line grouping above is not a per-op miss count. Retained `Node::zero` may separately touch the used StateByte range. `state_byte.rs:137-159,180-203,225-234`; `decommit.rs:262-281`; `leaf_classes.rs:607-628`; `sidecar_drain.rs:367-399,420-469`.

Full-array logical lines/64 B: `<1KiB` leaves=4096; `>=1KiB` U16=128. Proposed fully touched record arrays=4 lines, 8 B descriptors=8; owner map=256 lines при B=64, 64 при B=256, 16 при B=1024. Fully touched 4 KiB leaf has four lines; sequential issue может затронуть все. Это logical line model, не access/fill/miss/Ir count; cache reuse и false sharing неизвестны. Release StateByte accesses отсутствуют; debug/misuse затрагивает state lines; retained `Node::zero` — отдельный write. P292 Callgrind simulation, не hardware counter: `docs/perf/P292_G1_DECOMPOSITION.md:11-12,22-28,38-41`.

## 3. Footprint model — только расчёт

### 3.1 Таблица

Segment=4,194,304 B; StateByte layout=262,144 B. Current class sidecar assumes homogeneous full segment: `<1KiB` leaves=262,144 B; `>=1KiB` records=8192 B. Proposal: 64 tiles, 4 B AtomicU32/tile=256 B; descriptor model 8 B×64=512 B; owner map/tile=`ceil(2*floor(65536/B)/8)`. Сравнение current sidecar+StateByte с proposed map+descriptor+record гипотетически убирает StateByte; это не measured removable/resident count.

| B | Current class sidecar (B) | StateByte (B) | Current total (B, %) | Proposed map (B) | Descriptor (B) | AtomicU32 (B) | Proposed total (B, %) | Delta B / pp |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 262,144 | 262,144 | 524,288 (12.5000%) | `ceil(2*1024/8)*64` = 16,384 | 512 | 256 | 17,152 (0.4089%) | -507,136 / -12.0911 |
| 256 | 262,144 | 262,144 | 524,288 (12.5000%) | `ceil(2*256/8)*64` = 4,096 | 512 | 256 | 4,864 (0.1160%) | -519,424 / -12.3840 |
| 1,024 | 8,192 | 262,144 | 270,336 (6.4453%) | `ceil(2*64/8)*64` = 1,024 | 512 | 256 | 1,792 (0.0427%) | -268,544 / -6.4026 |

**MODEL caveats:** homogeneous class per segment; descriptors include metadata-overlapping/unused tiles; actual payload tile count, mixed occupancy and tail waste differ. `ceil` per tile; descriptor illustrative. Для остальных B применять formula, не интерполировать.

**Footnote/caveat — scope of §3.1 comparison:** таблица сравнивает только class-code payload/record arrays (`<1KiB` AtomicU8 leaves / `>=1KiB` AtomicU16 records) + StateByte с proposed state map/descriptors/records. Она **не** учитывает общую фиксированную часть `ClassLeaves` (`mixed` pointers, `present`, `chunks`, `promoted`), pending bitmap, SmallSidecar и route control: это текущие/общие структуры либо они могут изменяться отдельно и не входят в этот class-code footprint расчёт. Sidecar class-code bytes в таблице — логический footprint leaf/record arrays, не полный объект `ClassLeaves` и не фактически resident bytes.

### 3.2 Logical bytes, reserved bytes, resident RSS

1. StateByte входит в fixed `Layout` и page-rounded `small_meta_end`; shrink меняет metadata boundary, payload capacity, decommit range и pins. Sidecar arrays external. `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:35-72`; `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/layout_asserts.rs:20-21,54-60,74-79`.
2. При hypothetical contiguous fully touched sidecar, page-round на 4 KiB: 20,480 B (B=64), 8,192 B (B=256), 4,096 B (B=1024). Full leaves могли бы touch 64 pages; current records — не более двух 4 KiB pages без co-location. Это page-round arithmetic, не RSS prediction.
3. Resident pages зависят от backing, OS first-touch, THP, slab sharing, sidecar init/reset. StateByte может не touch-иться в release; `Node::zero` может touch used range при retained reset. P292 RSS ratios 1.074–1.123 не доказывают StateByte causality: `docs/perf/P292_G1_DECOMPOSITION.md:33-37`.

## 4. Invariants, risks, ghost rules, tests

### 4.1 Namespaces / invariants

`docs/INVARIANTS.md` I1–I7 (8–52) — `sefer-region` Region/Handle semantics: resolution, generation/tombstone, accounting/drop, reuse/isolation; это не allocator tiles. StateByte code содержит allocator И1–И5: `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:34-56`. Raw allocator contracts are listed below by M1–M7.

| Invariant | Source |
|---|---|
| M1 validity/alignment | `docs/INVARIANTS.md:63-64` |
| M2 lifetime/exact-layout/free-once | `docs/INVARIANTS.md:65-89` |
| M3 no overlap | `docs/INVARIANTS.md:91` |
| M4 alignment/size fidelity | `docs/INVARIANTS.md:92-96` |
| M5 reentrancy | `docs/INVARIANTS.md:97-105` |
| M6 retention/release distinction | `docs/INVARIANTS.md:106-115` |
| M7 owner routing/exactly-once reclaim | `docs/INVARIANTS.md:116-123` |

Новые allocator-local labels:
- **I6-Tile:** один class на Tile64 tile; B-aligned starts, без cross-tile block; `encoded(g)` nonzero iff exact ранее выданный start ниже high-water; virgin/interior/padding/out-of-prefix=0; reuse того же class/slot без расширения high-water.
- **I7-Tile:** mode до route publication; state/slot до Release high-water; producer Acquire до pending publish under RoutePin. Reassign/reset ждёт pending/cut/reclaim, pins и owner scans; без stale fallback.

### 4.2 Exact existing ghost scopes

- P7 `P7/sidecar-bitmap`: `docs/verification/ghost-rules.json:1023-1031`; P8 `P8/leaf-classes`: `docs/verification/ghost-rules.json:1033-1041`.
- Tile rules: `P8/leaf-classes-issue-tile` (`docs/verification/ghost-rules.json:1044-1057`); `P8/leaf-classes-tile-record` (`docs/verification/ghost-rules.json:1060-1073`); `P8/leaf-classes-clear-tile` (`docs/verification/ghost-rules.json:1076-1091`); `P8/leaf-classes-reset-class-codes` (`docs/verification/ghost-rules.json:1094-1109`).
- `class-leaves/*` exact rules (all `docs/verification/ghost-rules.json`): `prepared-inventory` 4298-4322; `prepare-inventory` 4325-4342; `promote-inventory` 4345-4400; `issue-inventory` 4402-4432; `issue-local-release` 4435-4458; `issue-local-no-tile-clear` 4461-4489; `issue-clear-tile-call` 4492-4516; `issue-in-clear-tile-call` 4519-4543; `issue-tile-release` 4546-4571; `tile-record-inventory` 4574-4599; `clear-tile-inventory` 4602-4633; `reset-clear-ordered-ops` 4636-4679; `reset-owner-inventory` 4682-4705; `reset-leaf-before-tile-clear` 4708-4738; `encoded-inventory` 4741-4771; `init-before-publish` 4819-4843; `publish-before-presence` 4846-4870; `drop-walks-presence` 4873-4896.
- `small-sidecar/no-dense-in-prod` не общий запрет плотной production metadata: R5 target — call `from_initialized`; globs include `src/**`, sefer-alloc-core, sefer-registry, not sefer-segment (`docs/verification/ghost-rules.json:4899-4923`). `small-sidecar/uses-class-leaves` ограничивает `from_leaves` вызовом из `SmallSidecar::bitmap` (`:4926-4953`). Новому протоколу нужны scoped rules/fixtures для mode init, Release/Acquire, packed-map transitions, high-water, reset/reassign/no-fallback. Старые rules сохраняются, если legacy route остаётся.

### 4.3 Verification surfaces to extend (не запускались)

- `tests/class_code_tile_records.rs:1-20`: добавить B=1200, B=64/256/1024, padding, non-crossing, high-water=4096, mode split.
- `tests/loom_class_tile_issue_actual.rs:1-34`: расширить actual-geometry route/issue/cut/reset model; route-table preflight branches требуют integration tests.
- Miri: `tests/class_code_tile_map_publication_miri.rs:1-35`, `tests/class_leaves_publication_miri.rs:1-30`: provenance/pin/read/reset/reuse; native-slab limitation `docs/research/256_class_code_layout_design.md:15-20`.
- Existing reset/pin tests: `tests/state_byte_transitions.rs:1-30`, `tests/segment_state_reconciliation_oracle.rs:1-30`, `tests/route_pin_cache_slots.rs:1-35`.
- Kani: slot overflow/first+k*B/tile boundary/high-water/record decode/reference equivalence/reassign after quiescence. Candidate-specific harness не заявлен.
- Mutants: weaken Release/Acquire; publish before state; high-water hole; cross-tile block; stale fallback on reset; mode change under pin; reassign with pending record.

## 5. Pilot, gates, scope, sequence

### 5.1 Cheap pilot / CI phases

Предлагаемый самый дешёвый следующий pilot до P1 (не выполнен): добавить в существующую CI reference-model/property проверку, перебирающую фактические size classes в 16 B granules и проверяющую exact start/high-water, tile crossing, waste и metadata lower bound. Это проверит только арифметику, не RSS/Ir/performance. В рамках этой design-only задачи model code не создавался и расчёт не запускался.

`.github/workflows/g1-leafpool-paired.yml` — manual paired-rotation workflow для leaf-pool threshold, harness/template, не готовый 64 KiB tile knob. Measurement branch должен добавить proposal/base/control/mimalloc arms и сохранять identity, RSS/fault/user/kernel, Ir attribution. P292: AMD EPYC 9V45/madvise, `docs/perf/P292_G1_DECOMPOSITION.md:45-62`; workflow `.github/workflows/g1-leafpool-paired.yml:1-23,35-50`. Runner identity проверять до сравнения.

| Phase | Scope / GO gate | NO-GO |
|---|---|---|
| P0 | Owner review: class residues, mode split, metadata edges, encoded exactness, footprint math | False nonzero, overlap/cross-tile, overflow, ambiguous fallback |
| P1 | Correctness prototype, StateByte retained; feature/layout pins; integration, actual-geometry Loom, Miri, ghost fixtures | Invariant/reset/pin failure, post-bump OOM, config/layout failure |
| P2 | Existing no-LTO/thin-LTO perf-gate. No Ir regression on preregistered affected rows; unrelated rows within current limits. Ir attribution per path, no numeric source-derived forecast. `.github/workflows/perf-gate.yml:1-25` | Red affected row or constant unrelated regression |
| P3 | Paired G1-style branch base/head/control/mimalloc; AMD EPYC 9V45 + THP madvise only if verified; comparable P292 scales/repetitions if capacity permits. Collect RSS/faults/user/kernel/time/Callgrind/binary identity. Speed GO only if preregistered target interval <1 and controls do not regress beyond noise; RSS claim only with RSS evidence. | Correctness failure, target regression outside noise, memory/fault harm; NULL time is footprint-only, not speed GO |
| P4 | Separate StateByte layout-removal decision; update boundaries/reset Node::zero/bootstrap/pins/reset-route matrix; paired RSS/perf-gate again | Не совмещать layout removal с tile-class claim; keep StateByte if release checks require hot stores |

Estimate: 8–14 product files, 400–900 changed lines for mode/queue/sidecar/reclaim; tests/rules +300–700, high uncertainty, not implementation census. Candidate areas: sefer-segment class route/issue, sefer-alloc-core Small cursor/refill/free/reclaim/reset, sefer-registry segment routing/magazine/realloc.

### 5.2 Порядок относительно A/B/C/D

- **A — free without header read:** новый class lookup остаётся в sidecar `encoded`; foreign producer и сейчас не читает header/payload. Metadata compression не убирает несуществующее чтение. Correctness-first pilot после P292/P259.
- **B — refill without `linear_scan`:** P292 относит 7.20M из 7.30M grow64 simulated allocator LL reads к `find_segment_with_free_impl`. Tile64 queue может менять discovery, но это отдельный B lever/factor. `docs/perf/P292_G1_DECOMPOSITION.md:185-201`.
- **C — coloring:** P221 NULL по real-host time (`docs/perf/P221_SEGMENT_META_COLOR_NULL.md:6-17`); coloring вне дизайна.
- **D — move flush/live-count bookkeeping:** P292 называет `flush_class_internal` simulated-read site growmix. #279 предлагал staged dense hot-state table, но hot-row mirror не прошёл perf-gate (item 160); держать отдельно, Ir gate first. `docs/research/279_hot_segment_state_design.md:155-182`; `docs/perf/OPEN_ITEMS.md:145-176`.

**Вывод:** условный research candidate. Очередь: P0 geometry/mode review → P1 sidecar-only Tile64 prototype с StateByte → correctness/ghost/perf-gate → paired G1 pilot с RSS/time/faults → отдельное решение о 2-bit map/layout shrink. Меньше metadata не доказывает быстрее allocator или меньше P292 RSS.

## Repo-relative source index

- StateByte/layout: `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:15-56,62-91,137-159,180-203,225-234`; `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:14-72`; `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/descriptors.rs:154-173,347-373`.
- Tile records/publish: `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:27-53,151-167,169-239,241-255,301-331,531-628`; `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs:81-136`.
- Alloc/free/reclaim/decommit: `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:509-629,641-788,831-996`; `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs:42-180`; `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:762-912`; `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_reclaim.rs:47-125`; `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs:149-308`.
- Registry/realloc/route: `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:35-112,131-140`; `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:28-104`; `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:487-599`; `crates/core/sefer-registry/src/registry/heap_core_xthread/routing.rs:32-138`; `crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs:139-240`.
- Prior evidence/design: `docs/perf/P292_G1_DECOMPOSITION.md:11-41,45-62,77-105`; `docs/research/256_class_code_layout_design.md:160-259,268-355`; `docs/research/279_hot_segment_state_design.md:50-58,119-182`; `docs/perf/P259_CLASS_TILE_RECORDS.md:10-24,37-60,86-148,259-275`; `docs/perf/B4_STATE_BYTE.md:29-42,108-131`; `docs/INVARIANTS.md:8-129`; `docs/verification/ghost-rules.json:1023-1109,4298-4953`.
