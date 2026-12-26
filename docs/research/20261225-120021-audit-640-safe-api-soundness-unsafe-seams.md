# Аудит sefer-alloc: может ли безопасный код вызвать UB через публичный API и оправданы ли unsafe-швы (задача #640)

Задача: #640. Код: рабочая копия `worktrees/ir256`, коммит `b7e51c142`, дерево чистое. Только чтение: ничего не собиралось и не запускалось (ни cargo, ни Miri, ни loom, ни Kani). Запускался один скрипт без cargo: `node scripts/verify-dbg-hook-safety.mjs`. Все пути даны от корня репозитория.

## Key points

1. Пути к порче памяти из полностью безопасного кода через корневой крейт `sefer-alloc` я не нашёл. Проверено в трёх режимах: без `internals`, с `internals`, с `bench-internals`. Уровней critical и high нет.
2. Одна находка уровня medium относится к крейту-стенду `malloc-bench-rs`, а не к аллокатору: безопасные функции `run` / `sweep` / `run_report` освобождают блок через другой экземпляр аллокатора. Она уже была найдена в июле (`docs/UB_MEMORY_AUDIT.md`, F5), исправление отложили «до публикации», в индексах открытых пунктов её нет, код не изменился.
3. Три находки уровня low, новые:
   - в крейте `sefer-platform` нет запрета `unsafe_code` на уровне крейта, поэтому обещание «`unsafe` вне шва — ошибка компиляции» там не выполняется;
   - в корневом и core-крейтах не включён `unsafe_op_in_unsafe_fn`, то есть внутри `unsafe fn` компилятор не требует блока `unsafe {}` и комментария `SAFETY`;
   - реальная граница доверия шире описи `unsafe`: сырую память читают и пишут через «безопасные» функции `Node` в 30 файлах (237 вызовов), два файла из них в описи README отсутствуют.
4. Находки прошлого аудита (#597): F1 исправлена, F3 исправлена, F2 не изменена — ограничение только записано в комментарии.
5. Опись README «Where unsafe lives» совпала с деревом полностью: 119 файлов, счётчики атрибутов совпадают. Сканер dbg-хуков проходит: 348 проверенных безопасных, 45 проверенных unsafe, 251 под `bench-internals`.

## Details

### Что считалось «публичным API»

- Корневой крейт без `internals`: `SeferAlloc`, обёртка `AllocCore` (`src/alloc_core/public_alloc_core.rs:14-76`), `Region`, `Handle`, `SyncRegion`, типы настроек. У `AllocCore` безопасны только `new`, `new_with_config`, `alloc`, `alloc_zeroed`; `dealloc` и `realloc` объявлены `unsafe` с контрактом.
- Корневой крейт с `internals`: открываются модули `alloc_core`, `global`, `registry` (`src/lib.rs:314-358`).
- Внутренние крейты `sefer-segment`, `sefer-alloc-core`, `sefer-registry`, `sefer-platform`: у них нет `publish = false`. Если корневой крейт публикуется, они тоже должны быть в реестре, и их `pub`-функции становятся доступны любому.

### N1 (medium для крейта-стенда, известна с июля, не исправлена и не учтена). `malloc-bench-rs`: безопасные функции с непроверяемым условием безопасности

**Где**
- `crates/bench/malloc-bench-rs/src/lib.rs:540` `run`, `:580` `run_with`, `:730` `sweep`, `:760` `sweep_with`.
- `crates/bench/malloc-bench-rs/src/report.rs:529` `run_report`, `:564` `run_report_with`, `:851` `run_report_late_handoff_probe`.
- Экземпляр аллокатора создаётся на каждый поток: `lib.rs:619`, `report.rs:659`; ещё один для финальной уборки: `lib.rs:697`, `report.rs:783`.
- Условие записано только словами: `lib.rs:489-503` («A MUST be a stateless facade over shared/global allocator state»).

**Что доказано кодом**: ограничения типа — только `A: GlobalAlloc + Send + 'static`. Блок, выделенный экземпляром одного потока, уходит по каналу и освобождается экземпляром другого потока.

**Последовательность, которая приводит к UB**
1. Взять любой корректный `GlobalAlloc`, у которого состояние своё у каждого экземпляра (например, арена на экземпляр).
2. Вызвать `run(Workload::Larson, &cfg_с_двумя_потоками, фабрика)`. В вызывающем коде нет ни одного `unsafe`.
3. При первой передаче блока между потоками получатель вызывает `dealloc` своего экземпляра для чужого блока. Это нарушение контракта `GlobalAlloc::dealloc`, то есть UB внутри стенда.

**Почему считаю незакрытой**: вердикт июльской проверки (`docs/reviews/2026-07-10-ub-memory-audit-verification.md:270`, `:295-298`) — «действий не требуется; если крейты будут публиковаться — рассмотреть переход на один общий экземпляр». README теперь показывает для `malloc-bench-rs` значок crates.io (`README.md:1083`). В `docs/CORRECTNESS_OPEN_ITEMS.md` и `docs/correctness-open-items/` карточки нет; в инвентаре #606 её тоже нет.

**Наименьшее исправление, на выбор**
1. Один общий экземпляр на все потоки: `Arc<A>` и требование `A: Sync`; фабрика вызывается один раз. Условие исчезает само.
2. Либо объявить эти функции `unsafe fn` с разделом `# Safety`.
3. Либо ввести `unsafe trait` — метку «все экземпляры ведут в одно общее состояние» — и требовать её.

### N2 (low, новая). В `sefer-platform` нет запрета `unsafe_code` на уровне крейта

**Где**
- `crates/platform/sefer-platform/src/lib.rs`: только объявления модулей, атрибута `deny`/`forbid` нет.
- `crates/platform/sefer-platform/Cargo.toml`, раздел `[lints.rust]`: только `unexpected_cfgs`.
- Для сравнения: `sefer-alloc-core/src/lib.rs:22-23`, `sefer-registry/Cargo.toml:80`, `sefer-segment/src/lib.rs` (`#![deny(unsafe_code)]`), `src/lib.rs` — запрет есть.

**Что из этого следует**
- Атрибуты `#![allow(unsafe_code)]` в `fatal.rs`, `os.rs`, `process_exit.rs` ничего не снимают: снимать нечего.
- Новый `unsafe` в `record_exit_lock_giveup.rs`, `exit_lock_giveups.rs` или `dbg_exit_lock_giveups.rs` соберётся молча. Команда описи из `CLAUDE.md` его не увидит, потому что ищет атрибут `allow`, а не слово `unsafe`.
- Утверждение `CLAUDE.md` («an `unsafe` token not covered by a tier-1 module or a tier-2 item-level allow is a hard compile error in every feature configuration») для этого крейта неверно.

**Сейчас нарушения нет**: слово `unsafe` встречается только в трёх перечисленных файлах (проверено поиском).

**Исправление**: одна строка `#![deny(unsafe_code)]` в `lib.rs` этого крейта. Дополнительно — проверка в `scripts/verify-doc-inventories.mjs`: у каждого крейта с файловыми `allow(unsafe_code)` есть запрет на уровне крейта.

### N3 (low, усиление). `unsafe_op_in_unsafe_fn` не включён в корневом и core-крейтах

- Редакция 2021 у всех крейтов; `#![deny(unsafe_op_in_unsafe_fn)]` стоит только в `crates/primitives/tagged-index-stack/src/lib.rs:314` и `crates/verify/globalalloc-model/src/lib.rs:194`.
- Следствие: внутри тела `unsafe fn` опасные операции не требуют блока `unsafe {}`, и правило «на каждом месте свой `// SAFETY:`» держится только на дисциплине.
- Тот же класс уже закрывали вручную для `aligned-vmem` (архивный пункт 49, `docs/correctness-open-items/ARCHIVE.md:1582`).
- Число мест, которые упадут при включении, я не считал. **Исправление**: включить lint по одному крейту, начиная с проверочной строки в CI.

### N4 (low, наблюдение об устройстве). Граница доверия шире описи `unsafe`

**а) «Безопасные» функции `Node` разыменовывают сырые указатели**
- `crates/core/sefer-segment/src/support/node.rs:65` и `crates/core/sefer-alloc-core/src/alloc_core/platform/node.rs:16`: `pub(crate) struct Node` с функциями без `unsafe` в сигнатуре (`read_u8` `:280`, `write_usize`, `read_struct<T>`, `zero` `:205`, `copy_nonoverlapping` `:219`, `offset`, `atomic_u32_at`). В тексте прямо сказано: «this fn is safe; the contract is the caller's invariant» (`node.rs:118-119`).
- Посчитано скриптом по `crates/core` и `src`: 237 вызовов в 30 файлах. Вызов не требует ни `unsafe`, ни атрибута `allow`.
- Два файла работают с сырой памятью через `Node`, но не имеют ни одного `allow(unsafe_code)` и потому не попадают в «полный список» README: `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/free_group.rs` (10 вызовов) и `crates/core/sefer-alloc-core/src/alloc_core/platform/numa.rs` (1).
- Шапка модуля (`node.rs:11-22`) устарела: там сказано, что модуль не читает и не пишет содержимое живых блоков, хотя `Node::zero` и `Node::copy_nonoverlapping` делают именно это для `alloc_zeroed` и `realloc`.
- Вывод: опись полна для слова `unsafe`, но не для мест работы с сырой памятью. Через внешнюю границу это не утекает: наружу выставлен `RootNode` с `pub unsafe fn` (`node.rs:611-800`).

**б) Безопасные `pub`-функции между крейтами вне поля зрения сканера**
- Сканер отбирает функции по имени: `^dbg_|_for_tests?$|inject` (`scripts/verify-dbg-hook-safety.mjs:206`).
- Безопасных `pub fn` с сырым указателем в параметрах — 70; из них 32 под шаблон не подпадают (две — `canonical_block_of` и `owned_block_of` — внесены в таблицу вручную). Примеры: `AllocCore::refill_class`, `refill_class_bump_internal` (без feature-гейта, `alloc_core_small_magazine.rs:141`), `canonical_root_for`, `HeapCore::alloc_batch`, методы `SegmentHashHarness`, `SegmentTable::arm_small_route`, `RoutePin::contains_payload`.
- Я прочитал все 32. Пути к UB не нашёл: адрес используется только как ключ, чтение идёт по корню из таблицы после проверки принадлежности, индексы проверяются.

**в) `sefer-registry` отдаёт `&mut HeapCore` безопасному коду**
- `crates/core/sefer-registry/src/lib.rs:23-28`: модули `fallback` и `registry` открыты при одном `alloc-global`, без `internals`.
- Безопасны: `fallback::with_heap` (`fallback.rs:416`), `try_with_heap` (`:509`), `HeapRegistry::claim_lease` (`claim.rs:205`), `HeapLease::core()` (`claim.rs:737`).
- Значит, безопасный код может сделать `core::mem::swap(a.core(), b.core())` для двух куч. Буква контракта `AllocCore::new_with_owner` («the core must be installed in that same slot», `lifecycle.rs:202-205`) при этом нарушается, а доказательство S1–S4 у `core()` (`claim.rs:716-736`) перестановку по значению не рассматривает.
- **Что я вывел чтением, но не доказал запуском**: вреда для памяти нет. Идентичность владельца живёт в таблице сегментов, а не в номере слота: очистка берёт ячейку входящих по `self.table.route_owner()` (`sidecar_drain.rs:586`) и обходит только свою таблицу; поле `HeapCore.id` читается одним аксессором (`core.rs:478`); путь для fallback-кучи (`heap_core_xthread/routing.rs:100`) при промахе уходит в обычную публикацию. Возможный итог — задержка возврата блоков, не порча.

### Проверено и отклонено

**Корневой крейт**
- *Новый слот в блоке потока Windows (`src/global/heap_slot.rs`) отдаёт устаревший указатель кучи.* Нет: слот заполняется только после привязки с охранником (`tls_heap.rs:646`) и обнуляется в единственной точке порчи `mark_local_torn` (`tls_heap.rs:255-258`); тестовые хуки восстанавливают оба места. Смещения `0x30`, `0x60`, `0x1480` — стандартные поля блока потока x64.
- *Выход на системный аллокатор при завершении процесса (`global_alloc.rs:20-30`, `:90-105`) ломает последующий `dealloc`.* Нет: чужой блок не находится ни в таблице, ни в каталоге маршрутов и молча теряется.
- *`SeferAlloc::stats()` читает чужую кучу без синхронизации.* Нет: читаются только атомарные счётчики слота (`heap_registry/counters.rs:270-281`).
- *Хуки `dbg_*` с адресом или индексом.* `dbg_p496_route_observe`, `dbg_class_cursor_slot_for_current_thread`, `class_at_global_address_for_test`, `leaf_prepared_for_test`, хуки заголовка в `header_diag.rs`: адрес служит ключом, индексы проверяются (`.get()`, `assert!`, маска).

**Арифметика и выравнивание Large**
- *Блок из кэша Large выдаётся с меньшим выравниванием, чем просили.* Нет: в кэш не попадают блоки с выравниванием от 4 МиБ (`dealloc_large.rs:101`), поиск в кэше только для меньших (`alloc_core_large.rs:369-371`), а все обычные резервации выровнены на 4 МиБ (`sefer-platform/src/os.rs:255-261`, `:285-286`, `:350-354`).
- *Переполнение при огромном `Layout` из безопасного `AllocCore::alloc`.* Нет: `checked_add` / `checked_mul` с возвратом null (`alloc_core_large.rs`, начало `alloc_large`).

**Внутренние крейты**
- `get_unchecked` в `registry/bootstrap/registry.rs:146`, `:160`, `:223`: индекс получен через `% CHUNK_SLOTS`, номер чанка проверяется.
- `ActiveKindIndex::set` / `clear` / `next` (`active_kind_index.rs:72-75`, `:107-110`): выход за границу завершает процесс, не пишет мимо.
- `SegmentTable::base_at` (`segment_table_impl.rs:980-986`): вне диапазона возвращает null.
- Неинициализированная память: `scan_directory.rs:236-253` читает только заполненный префикс; `init_in_place` расширения кэша зануляет `AdaptiveState`, где все поля — числа и `bool`.
- Приведений числа к указателю в рабочем коде нет (только в доказательствах Kani и два `transmute` адреса функции ОС).

**`unsafe impl Send/Sync`**
- `OncePtrCell<T>` без ограничений (`once-ptr-cell/src/imp.rs:121-123`): отдаёт только сырые указатели, как `AtomicPtr`.
- `AtomicSlot<T: Send + Sync>` (`epoch/hand.rs:565`, `:575`); у `EpochRegion` вставка и удаление требуют `T: Send + 'static`, чтение — `T: Sync` (`epoch_region.rs:266-267`, `:424-425`).
- `ShardLock<T: Send>` закрыт в модуле (`pub(super)`), `HeapSlot` — только `Sync`, `Reservation` — только `Send`.

**Отдельные крейты**
- `sefer-alloc-api` (новый, прошлым аудитом не читан): реализация `Allocator` корректна для нулевого размера, смены выравнивания, роста с занулением и отказа `realloc`.
- `aligned-vmem`: `try_advise_huge_pages_range` и `try_populate_write` проверяют диапазон и переполнение (`api/advise_huge_pages.rs:120-145`, `:234-250`); сборка `Reservation` из частей объявлена `unsafe`.
- `sefer-region`: `forbid(unsafe_code)`, обёртка над `slotmap`; переполнение поколения описано в документации как логическая, а не памятная проблема.
- `tagged-index-stack`: тестовые хуки головы стека закрыты cfg-флагами и в обычной сборке отсутствуют.

### Статус находок прошлого аудита (#597)

| Находка | Статус | Где видно |
|---|---|---|
| F1: 16 КиБ на стеке при создании расширения кэша Large | исправлена, структура строится на месте | `large/large_cache_extended.rs:181-230` |
| F2: `prefetchw` без проверки процессора | не изменена; ограничение записано в комментарии | `small/alloc_core_small_aux/prefetch_for_write.rs:7-9`, `:15-25` |
| F3: неверный `# Safety` у `register_payload` | исправлена | `segment_table_impl.rs:372-375` |
| Сообщение про «16 bits» | исправлено | `alloc_core_small_magazine.rs:290` |

### Прочие проверки

- Раздел `# Safety` у `pub unsafe fn`: всего 217 таких функций; автоматическая проверка дала 27 подозрений, 12 публичных я открыл вручную — контракт есть у всех (ложные срабатывания из-за многострочных атрибутов). Остальные 15 — `pub(crate)` в `aligned-vmem`, не открывал.
- `CLAUDE.md` говорит о «~80» разрешённых хуках; сейчас в таблицах 348.

## Not verified

1. Ничего не собиралось и не исполнялось. Все выводы получены чтением.
2. Безвредность перестановки двух куч через `mem::swap` выведена по трём путям (очистка входящих, поле `id`, fallback-маршрут). Не прослежены: фоновое обслуживание, NUMA, бюджет склада в слоте, регион Large.
3. Опубликованы ли `malloc-bench-rs` и внутренние крейты на crates.io — не проверял (тега для `malloc-bench-rs` в репозитории нет, значок в README есть).
4. Из 348 разрешённых безопасных хуков открыто около 25; остальным доверял записи в `scripts/dbg-hook-reviewed-surface.mjs`.
5. Не читал: пути освобождения в `heap_core/free/`, переписанный `tcache.rs`, тело `leaf_slab.rs`, блоки каталога маршрутов, код региона Large, тела `numa-shim` и `proc-memstat`, контейнеры `lock_free` и `sharded`, `pinning.rs`.
6. Тройной тестовый хук `SegmentHashHarness::register_route_for_test` вносит в общий каталог маршрутов синтетические адреса (32–64 ГиБ). Совпадение с настоящим сегментом не разбирал; по чтению это потеря блока, не порча.
7. Покрывает ли clippy `missing_safety_doc` элементы с `#[doc(hidden)]` — не проверял.
8. Число мест, которые потребуют правки при включении `unsafe_op_in_unsafe_fn`, не считал.

## Next steps

1. `malloc-bench-rs`: перейти на один общий экземпляр аллокатора (`Arc<A>`, `A: Sync`) и завести карточку в `docs/CORRECTNESS_OPEN_ITEMS.md`. Нужно решение владельца: стенд публикуется или остаётся внутренним.
2. `sefer-platform`: добавить `#![deny(unsafe_code)]` и автоматическую проверку наличия запрета у каждого крейта с файловыми `allow`.
3. Решить статус внутренних крейтов. Если они публикуются — закрыть `fallback` и `registry` в `sefer-registry` отдельной feature либо записать, что гарантий для них нет. В доказательство у `HeapLease::core()` дописать случай перестановки по значению.
4. Обновить шапку `node.rs` и добавить в опись README файлы, работающие с сырой памятью через `Node` без атрибута (`free_group.rs`, `platform/numa.rs`), либо расширить команду описи на вызовы `Node::`.
5. Расширить сканер: любая безопасная `pub fn` с сырым указателем в core-крейтах должна быть в проверенной таблице независимо от имени (сейчас вне шаблона 32).
6. Включить `unsafe_op_in_unsafe_fn` в core-крейтах поэтапно.
7. F2 прошлого аудита: решение владельца — оставить требование к процессору в документации `production-fast` или перейти на `prefetcht0` без `prfchw`.
