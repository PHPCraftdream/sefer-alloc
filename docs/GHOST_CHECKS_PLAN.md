# План: призрачные проверки, смысловые линтеры под каждое место, линтер сообщений коммитов

Статус: **план принят** (2026-10-27), G0, G1 и G2 выполнены (инвентарь, каталог, линтер, трейлеры, нулевая цена, пилот P5), дальше G3. Пункт в индексе
корректности — `docs/CORRECTNESS_OPEN_ITEMS.md` item 256.

## 0. Зачем

Протоколы между потоками в sefer проверяются loom-моделями. Сегодня
бо́льшая часть этих моделей — **теневые**: тест заново пишет протокол на
`loom::sync::atomic` и в комментарии обещает «production orderings are
mirrored exactly». Механически теневую модель с прод-кодом не связывает
ничего: если в `src/` ослабить `Release` до `Relaxed`, теневая модель
останется зелёной, потому что проверяет копию.

Это не гипотеза. В реестре доказательств `docs/evidence/registry.csv` две
строки уже фиксируют такой провал:

- **R4b-13 INCONCLUSIVE** — мутант L1 (`Release → Relaxed` в Drop-CAS
  `HeapLease`) **не пойман** моделью `tests/loom_r11_ph4b_publish_recycle_drain.rs`;
- **R4b-14 INCONCLUSIVE** — мутант L2 (ослабленный `Acquire` claim-CAS)
  **не пойман** той же моделью.

Часть мест закрыта текстовыми «пинами» исходника — тест через
`include_str!` ищет строку в `src/` (`tests/r11_ph4a_drop_ordering_pinned.rs`,
`r11_ph4b_teardown_ordering_pinned.rs`, `r11_ph4b_local_no_drop_pinned.rs`,
`r11_ph5b_c5_sidecar_ordering_pinned.rs`). Они ловят только ту форму
кода, которую ждут: переименование, перенос в helper или второй вызов
проходят мимо.

Цель плана: у каждого протокола три независимых слоя.

1. **Призрачные проверки (ghost).** Реальный прод-код исполняется под
   loom/miri/kani, а в нём стоят проверки, которые компилируются только в
   проверочных сборках (`cfg(any(loom, miri, kani, sefer_ghost))`) и
   исчезают из прод-сборки целиком. Они превращают нарушение протокола в
   падение там, где модель-чекер перебирает чередования.
2. **Смысловой линтер под каждое место.** Для каждого места, которое
   держит инвариант, своё правило, закрепляющее именно этот инвариант:
   ordering конкретной операции, порядок операций, проверку перед
   действием, единственный путь вызова, наличие ghost-проверки. Линтер
   защищает то, что ghost-проверки не видят: прод-сборку без них.
3. **Линтер сообщений коммитов.** Коммит, задевший код под правилом, обязан
   нести в сообщении обоснование по каждому затронутому правилу: что
   изменилось, почему инвариант держится, каким loom-тестом и
   мутант-фикстурой это закрыто.

Каждое правило и каждая ghost-проверка доказывают, что не пусты:
мутант-фикстура обязана сделать красным **и** линтер, **и** loom (или
miri/kani). Если краснеет только один из двух, правило или модель не
совпадают со смыслом — это дефект плана, а не допуск.

## 1. Границы

Не цели:

- поведение прод-кода не меняется; прод-сборка обязана остаться
  машинно-идентичной (§6);
- существующие проверки не ослабляются и не удаляются: `hardened`,
  `debug_assert!`, `fatal`, текстовые пины, теневые модели остаются, пока
  новый слой не покроет их **строго шире** — с теми же мутантами, которые
  краснеют в новом слое;
- новые атомики и новый `unsafe` в прод-коде не появляются; призрачный код
  без `unsafe`.

## 2. Инвентарь (по состоянию `29b82b7d`)

22 loom-теста в `tests/`, 2 — в крейтах (`crates/once-ptr-cell/tests/loom_once_ptr_cell.rs`,
`crates/tagged-index-stack/tests/loom_aba.rs`), 15 строк реестра со
`scope = shadow-model`, 4 текстовых пина, места `cfg(loom)` в `src/` и
крейтах. Классы:

- **A — уже на реальном исходнике** (`#[path]`-включение прод-файлов,
  атомики берутся из `super`): ghost-проверки и правила добавляются поверх.
- **S — теневая модель**: перевод на реальный исходник, если реальный код
  можно собрать под loom; иначе модель остаётся, но правило R8 (§4)
  привязывает её константы к прод-коду.
- **T — `cfg(loom)`-двойник в прод-коде**: код, который существует только
  под loom (именно случай из соседней репы) — правило R7 держит двойников
  эквивалентными.

| # | Протокол | Прод-код | Проверка сейчас | Класс | Реестр |
|---|---|---|---|---|---|
| P1 | `HeapLease`: FREE→LIVE claim, LIVE→FREE Release-drop | `src/registry/heap_registry/claim.rs` | `loom_r11_ph4a_heap_lease.rs`, пин `r11_ph4a_drop_ordering_pinned.rs` | S | R4a-05…09, R4c-09 |
| P2 | `MaintenanceLease` | `src/registry/heap_registry/claim.rs` | `loom_r8_maintenance_lease.rs` | S | R4c-19 |
| P3 | publish ‖ recycle ‖ drain (TORN, trim, drop, claimant drain) | `claim.rs`, `src/registry/heap_core/state/ownership.rs` (`trim_for_recycle`), `heap_core_xthread/sidecar_drain.rs` | `loom_r11_ph4b_publish_recycle_drain.rs`, пины `r11_ph4b_*_pinned.rs` | S | R4b-03, **R4b-13/14 INCONCLUSIVE**, R4b-15 |
| P4 | реестр: claim/selector, free-set, spill, saturation | `claim.rs`, `src/registry/bootstrap/{free_slot_hint,saturation,registry}.rs` | `loom_r11_registry_claim.rs`, `loom_r6_selector_model.rs`, `loom_r19_registry_free_set.rs`, `loom_r20_heap_reuse_spill.rs`, `loom_registry_free_slots.rs` (реальный `tagged_index_stack`) | S | R4c-02 |
| P5 | pin маршрута: lookup ‖ unlink ‖ last-pin release | `src/registry/segment_route/directory.rs` (`EntryHandle`), `pin.rs` | `loom_route_pin_unlink.rs` | S | — (correctness item 186) |
| P6 | кэш pin маршрута, быстрый путь | `src/registry/heap_core_xthread/route_pin_cache.rs` | `loom_b4_r1_pin_cache.rs` | A | — |
| P7 | sidecar bitmap: publish / guarded cut / scan | `crates/core/sefer-segment/src/segment/remote_bitmap/*` | `loom_sidecar_bitmap_actual.rs`, `loom_b4_scan_skip_empty_publish.rs` (A); `loom_sidecar_bitmap.rs` (S); пин `r11_ph5b_c5_sidecar_ordering_pinned.rs` | A+S | R0-21 |
| P8 | small sidecar: публикация указателя листа, время жизни pin | `src/registry/segment_route/small_sidecar.rs`, `leaf_classes.rs` | `loom_r11_small_sidecar.rs` | S | R0-22 |
| P9 | terminal Large: phase word | `src/registry/segment_route/pin.rs` (`publish_large`) и состояние Large-резервации | `loom_terminal_large.rs` | S | R0-21 |
| P10 | terminal owner drain: кредиты владельца ‖ cut | `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs` | `loom_terminal_owner_drain.rs` | S | R0-21, R5b-10 |
| P11 | членство в active-kind индексе ‖ terminal publication | таблица сегментов (уточнить в G0) | `loom_active_kind_index.rs` | S | — |
| P12 | склад (depot) через recycle слота | `src/registry/heap_core/state/depot.rs`, `ownership.rs` | `loom_depot_recycle_handoff.rs`; kani `depot_proofs` | S | — |
| P13 | очередь с pending-флагом («false full») | уточнить в G0 | `loom_r11_epoch_false_full.rs` | S | — |
| P14 | epoch-уровень: публикация generation/value | `src/concurrent/epoch/` | `loom_epoch.rs` (loom и crossbeam-epoch несовместимы) | S, навсегда | — |
| P15 | sharded-уровень: generation-CAS eviction | `src/concurrent/sharded/` | `loom_sharded.rs` (то же) | S, навсегда | — |
| P16 | summary-hint C‴ | **не отгружен** (`docs/perf/OPEN_ITEMS.md` item 82, NO-GO) | `loom_sidecar_summary.rs` | — | — |
| P17 | bootstrap: const-стенд `OncePtrCell` под loom | `src/registry/bootstrap/{loom_shim,registry,ensure}.rs` | ничего не сравнивает стенд с настоящим `once_ptr_cell` | T | — |
| P18 | `cfg(loom)`-двойники в крейтах | `crates/once-ptr-cell/src/imp.rs`, `crates/tagged-index-stack/src/imp.rs`, `crates/aligned-vmem/src/mock.rs`, `leaf_classes.rs` (инициализация листа), `route_pin_cache.rs` (`loom::thread_local!`) | собственные loom-тесты крейтов; эквивалентность двойников не проверяется | T | — |
| P19 | fallback-куча: однократная инициализация и замок | `src/global/fallback.rs` | только интеграционные тесты (`r6_*`, `con01_*`) | — | — |
| P20 | служба обслуживания: старт и состояние воркера | `src/global/maintenance_service.rs` | только интеграционные тесты (`r6_t35_*`, `r8_autonomous_maintenance`) | — | — |
| P21 | (удалён вместе с `exact-object-proto`, task #636) exact-object: замок шарда и `live_hint` | — | нет | — | — |
| P22 | `ShardLock` каталога маршрутов | `src/registry/segment_route/shard_lock.rs` | `loom_route_pin_unlink.rs` (как `loom::sync::Mutex`) | S | — |

P19–P22 найдены в G0 сканером всех мест с ordering. Актуальный инвентарь (классы мест, решения, инварианты) — генерируемый `docs/verification/GHOST_INVENTORY.md` (`node scripts/ghost_inventory.mjs --check --report docs/verification/GHOST_INVENTORY.md`); таблица выше — исходная версия плана с этим дополнением.

Счёт: класс A (реальный исходник) — 3 теста, они покрывают P6 и часть P7; класс S — 14 протоколов (у P7 теневая модель есть наряду с реальными); класс T — 2 группы (P17, P18).
P16 моделирует отвергнутый протокол; его судьбу решает владелец (§10).

## 3. Призрачные проверки

### 3.1 Механизм

- Модуль `src/ghost/` (новый, без `unsafe`; седьмая запись корня `src/` при лимите 7) и `cfg` `sefer_ghost`,
  объявленный в `[lints.rust] unexpected_cfgs`. Проверочный режим:
  `cfg(any(loom, miri, kani, sefer_ghost))`; дальше — «ghost-сборка».
- Макросы:
  - `ghost_assert!(<rule-id>, cond, "...")` — проверка в точке;
  - `ghost_event!(<rule-id>, ...)` — событие в призрачный журнал для
    постусловий уровня протокола (например, «каждое опубликованное
    смещение поглощено ровно один раз»), которые проверяет харнесс в
    конце итерации модели.
  В прод-сборке оба раскрываются в пустоту: аргументы не вычисляются.
- **Призрачное состояние живёт вне прод-структур** — в боковых таблицах
  `ghost::Shadow`, ключ — адрес (например, «сколько pin держит этот
  `Entry`», «какой поток владеет арендой слота»). Поля в прод-структурах
  запрещены: `HeapCore` упирается в пин `size_of <= 9216`,
  `SegmentHeader` — 144 байта; под ghost-сборкой раскладка обязана
  совпадать с прод-сборкой.
- **Призрачный код не добавляет синхронизации.** Боковые таблицы — на
  `std::sync` (не loom), поэтому loom не видит в них рёбер
  happens-before и не может «спрятать» гонку за призрачным мьютексом.
  Призрачный код только читает прод-состояние; запись в прод-данные из
  ghost-макроса запрещена (правило R9).
- Под kani `ghost_assert!` становится `kani::assert!`, то есть
  обязательством доказательства; боковые таблицы под kani не используются —
  только проверки над локальными значениями гарнесса. Под miri — обычный
  `assert!` на реальном исполнении.

### 3.2 Реальный исходник под loom

Шаблон уже есть: `loom_sidecar_bitmap_actual.rs`, `loom_b4_r1_pin_cache.rs`,
`loom_b4_scan_skip_empty_publish.rs` включают прод-файлы через `#[path]`,
прод-файл берёт атомики из `super`, корень теста подставляет атомики loom.
Перевод теневой модели (класс S) — по этому шаблону. Где нужна уменьшенная
геометрия (меньше слов, слотов), её задаёт `cfg(loom)`-константа — это
сам по себе двойник, поэтому он попадает под правило R7.

Где реальный код под loom не собирается (например, `HeapRegistry` целиком
из-за статической инициализации), теневая модель остаётся, но правило R8
связывает её с прод-кодом: каждая её константа ordering и каждый
шаг протокола помечены `// ghost-bind: <rule-id>`, и линтер сверяет их с
прод-местом.

### 3.3 Что именно проверять (по протоколам — заполняется в G0)

Примеры, каким должен быть уровень смысла:

- P5: публикация идёт только при удерживаемом pin; sidecar освобождается
  только на последней ссылке; `lookup` после `remove` не выдаёт pin.
- P1/P3: метаданные аренды мутирует один поток; LIVE→FREE видна
  следующему claimant только после всех записей владельца; проигравший
  CAS не делает drain и drop.
- P12: склад слота пуст в момент LIVE→FREE; к складу обращается только
  текущий владелец аренды.
- P7/P10: каждое опубликованное смещение поглощено ровно один раз;
  кредиты меняет только владелец.

## 4. Смысловой линтер

### 4.1 Инструмент

`crates/verify/ghost-lint` — инструмент в workspace (с 2026-12-30 публикуется
отдельным крейтом, в пакет `sefer-alloc` не входит). Разбор — `syn` с `full` и
`visit`; `syn 2.0.118`
и `proc-macro2 1.0.106` уже есть в `Cargo.lock` транзитивно, новых версий
не будет, но это новая **прямая** зависимость — нужно согласие владельца
(§10). Запасной вариант без зависимости — расширить стиль
`scripts/verify-*.mjs`; он слабее (текст, не AST) и годится только если
владелец откажет.

Каталог правил — `docs/verification/ghost-rules.json`: на каждое правило
id, протокол, файл, путь функции, вид правила (§4.2), параметры, термины
инварианта (§5.2), связанные ghost-точки, loom/miri/kani-тесты,
мутант-фикстуры, строки реестра доказательств.

Режимы:

- `ghost-lint check` — все правила по дереву, красный при нарушении;
- `ghost-lint selftest` — каждая фикстура: «ok» проходит, каждый мутант
  отвергнут **ровно** ожидаемым правилом;
- `ghost-lint spans --file <path>` — диапазоны строк защищённых мест (для
  линтера коммитов, §5); содержимое файла можно подать со stdin, чтобы
  считать диапазоны на любом коммите без checkout.

По умолчанию инструмент ищет `ghost-rules.json` в корне проекта. В этом
репозитории каталог лежит в другом месте, поэтому каждой команде нужен
`--catalog docs/verification/ghost-rules.json`. Чтобы проверить новым
инструментом дерево до 2026-12-30, перенесите в его каталог раздел `settings`
из нынешнего: раньше эти значения были записаны в самом инструменте.

### 4.2 Виды правил

| Вид | Что закрепляет | Пример |
|---|---|---|
| R1 ordering | ordering конкретной атомарной операции (success и failure у CAS) в конкретной функции | `Drop for HeapLease`: LIVE→FREE CAS — `Release`, failure-ordering — как в таблице |
| R2 inventory | множество атомарных операций функции равно таблице; новая операция — красный | новый `fetch_or` в `publish_small_borrowed` без обновления каталога |
| R3 sequence | A раньше B на каждом пути (A в доминирующей позиции: раньше в том же блоке или в объемлющем) | `trim_for_recycle`: drain склада раньше Release LIVE→FREE |
| R4 guard | действие только внутри ветки, условие которой совпадает с шаблоном | освобождение sidecar только под `fetch_sub(..) == 1` |
| R5 sole path | функция или запись поля встречается только в перечисленных функциях | публикация удалённого free — только через `RoutePin::publish_*`; поля склада — только в функциях владельца аренды |
| R6 ghost coverage | у каждого правила с `ghost: true` есть `ghost_assert!`/`ghost_event!` с этим id в названной функции | убрали ghost-проверку при рефакторинге — красный |
| R7 twin | `cfg(loom)`- и `cfg(not(loom))`-двойники одного элемента дают одинаковую нормализованную последовательность атомарных операций и ordering; разрешённые отличия — только из явного списка с причиной | `loom_shim::OncePtrCell` против `once_ptr_cell::OncePtrCell`; двойники в `tagged-index-stack` |
| R8 model bind | константы и шаги теневой модели с пометкой `ghost-bind` равны прод-значениям правил R1/R3 | `DROP_ORDERING` в `loom_r11_ph4a_heap_lease.rs` равен ordering в `claim.rs` |
| R9 hygiene | ghost-элементы только под ghost-`cfg`; нет ghost-полей в структурах с пином раскладки; аргументы ghost-макросов не пишут в прод-данные | ghost-поле в `HeapCore` — красный |
| R10 declaration | тип поля или `static` (в том числе внутри `thread_local!`) и его инициализатор совпадают с шаблоном | `LOCAL` — `Cell<*mut HeapCore>` с `const`-инициализацией без `Drop` (решение «LOCAL без Drop»); `LeaseReleaseGuard.lease` — `Cell<Option<HeapLease>>` |

Ограничение `syn`: типов нет, поэтому правила привязаны к путям функций,
именам полей-получателей и шаблонам выражений. Неоднозначность (два
метода с одним именем) — ошибка каталога, а не молчаливое совпадение.

### 4.3 Доказательство, что правило не пусто

- `tests/ghost_lint_fixtures/<rule-id>/`: `ok.rs` и `mutant_*.rs` —
  минимальные выдержки реального кода; `selftest` требует, чтобы каждый
  мутант был отвергнут своим правилом.
- Двойное подтверждение на реальном коде: `scripts/ghost_mutants.mjs`
  применяет патчи-мутанты к копии `src/` и требует красного **и** у
  `ghost-lint check`, **и** у связанного loom/miri/kani-теста. Это дорого
  (loom), поэтому идёт по расписанию (nightly) и при изменении правила.
- Текстовые пины удаляются только после того, как их же мутанты
  краснеют в новом правиле; это фиксируется в коммите удаления.

## 5. Линтер сообщений коммитов

### 5.1 Что требуется

`scripts/verify-invariant-trailers.mjs` (по образцу
`scripts/verify-commit-prefixes.mjs`) проходит по коммитам PR
(`base..head`, merge-коммиты пропускаются). Для каждого коммита:

1. По `git diff -U0 <c>^ <c>` и `ghost-lint spans` на дереве этого коммита
   определяет затронутые правила: изменённые строки пересекают диапазон
   защищённого места, либо изменён сам каталог правил, либо фикстура.
2. Требует трейлер на **каждое** затронутое правило:

```text
Invariant-Check: route-pin/last-ref-free
  Change: fetch_sub перенесён в EntryHandle::release
  Why: освобождение sidecar по-прежнему только в ветке fetch_sub(1, AcqRel) == 1,
    ordering AcqRel не менялся, других путей освобождения нет (R5)
  Covered-by: tests/loom_route_pin_unlink.rs, ghost:route-pin/last-ref-free,
    fixture:tests/ghost_lint_fixtures/route-pin/last-ref-free/mutant_free_before_check.rs
```

Трейлер пишет модель (агент), которая меняла код. Это её рассуждение о
том, почему инвариант держится, и оно же — точка проверки для ревью.

### 5.2 Проверки трейлера (максимально близко к смыслу)

- перечислены все затронутые правила; лишние — предупреждение;
- `Why` не пустой, не короче порога (120 символов) и не копия другого
  трейлера;
- `Why` называет **термины инварианта** из каталога (у правила
  `route-pin/last-ref-free` — например «последн* ссылк*», «fetch_sub»,
  «AcqRel»): шаблонная фраза без них не проходит;
- всё из `Covered-by` существует в дереве этого коммита (тест, ghost-id в
  коде, фикстура);
- если изменились параметры правила (ordering, порядок, guard) — в том же
  коммите изменены каталог правил и связанная модель или харнесс, а не
  только сообщение;
- сам линтер закрыт мутантами: коммит без трейлера, трейлер с чужим id,
  ссылка на несуществующий тест, `Why` без терминов — обязаны дать
  красный.

Ограничение: скрипт проверяет, что обоснование есть, привязано к
правильному правилу, говорит в терминах инварианта и ссылается на
реальные доказательства. Истинность рассуждения подтверждают loom/miri/kani
и мутанты, на которые трейлер обязан сослаться; CI в том же PR запускает
именно эти тесты (§7).

## 6. Нулевая цена в прод-сборке — измеримо

На каждом PR, добавляющем ghost-код:

- нормализованная дизассемблировка `.text` прод-бинаря
  (`--features production`, release, те же `RUSTFLAGS`) до и после
  совпадает (адреса и смещения вырезаны);
- `npm run iai`: Δ Ir = 0 на всём наборе;
- пины раскладки (`HeapCore <= 9216`, `SegmentHeader == 144` и др.)
  компилируются и в прод-, и в ghost-сборке без изменений.

Нарушение любого пункта — PR не сливается.

Фазы роста, churn и Large вынесены в неинлайнимые функции с аргументами через `black_box`, чтобы снизить шум от распределения регистров в кадре `main`.
См. [отчёт о стабилизации пробы](perf/GHOST_ZERO_COST_PROBE_STABILITY_20261121.md); политика и допуски гейта не меняются.

База гейта на PR — первый родитель merge-ref (`resolveBase` в
`scripts/ghost_diff.mjs`): `pull_request.base.sha` не обновляется, когда
базовая ветка уходит вперёд, поэтому он должен лишь достигать этого родителя;
любой другой checkout — красный. Область гейта (`ghost-zero-cost`,
`scripts/ghost_diff.mjs`): исключение fail-closed. Доказательство
пропускается, только если в собственных коммитах
PR (без merge, до `pull_request.head.sha`) одновременно: есть объявление
изменения рантайма префиксом R30-12 (`perf(runtime)`, `perf(opt-in)`,
`fix(perf)`); у каждого коммита conventional-префикс и ни один не помечен
scope `verification` / `ghost*` / `loom` / `miri` / `kani`; не изменены
`Cargo.toml`, `Cargo.lock`, `build.rs`, `.cargo/`, `rust-toolchain*` и файлы
`src/ghost/`; ни одна изменённая строка в `src/` и `crates/` не содержит
`ghost`, `shadow`, `sefer_ghost`, `loom`, `miri`, `kani` (без учёта регистра).
Любое сомнение — доказательство обязательно; ghost- и verification-изменения
разводятся с изменениями рантайма по разным PR. Это исключение политики, а не
доказательство отсутствия ghost-кода: оно опирается на линтер префиксов и на
то, что ghost-макросы вне `cfg(any(loom, miri, kani, sefer_ghost))` пусты.

Этот исторический exact/runtime skip остаётся только для диапазонов, полностью
удовлетворяющих перечисленным условиям; он не является общим пропуском гейта
и не применяется к диапазонам извлечения (§6, Extraction ranges), где измерение
обязательно.

### 2026-11-09 two-phase candidate (historical; superseded below)

Correctness item 260's previously recorded alternative to separate PRs is now
implemented as a candidate, pending exact-source CI acceptance. The existing
whole-range `zeroCostSkip` predicate remains unchanged. When it rejects a mixed
range, the runner may derive the newest proper prefix on the head's first-parent
history whose complete `base..R` inputs pass that same predicate. It must then
build and compare production for **all of `R..head`**, using the same head probe,
feature set, flags, complete normalized function comparison and exact zero Ir
criterion. No eligible prefix means the original full-range proof is retained.
Dirty trees cannot select a prefix; the head cannot exempt its own suffix.

The report records the effective original PR base, derived prefix identity,
policy reason/subjects/paths, checkout/head identities and actual measured proof
endpoints. This is a historical candidate, not the active extraction policy:
its zero-Ir / exact-text requirements and its prohibition on numeric tolerance
are retained here as historical context only. The current, narrowly bounded
extraction policy is below; it never skips the measurement gate. Separate PRs
remain the fallback when a valid extraction range cannot be established.

<a id="extraction-ranges"></a>
### Extraction ranges

Extraction is a narrow, mandatory-measurement exception to ordinary production
identity—not a skip. The range must be clean, and the actual Cargo build graph
for the extracted `sefer-<crate>` must change between the measured base and
head; a manifest edit or trailer alone is insufficient. The gate mechanically
requires a newly-added workspace member and/or a new root path dependency on a
workspace member, plus a detected rename/move from `src/**` into `crates/**`.
Changed production build-input Rust code is also checked for forbidden ghost
code: comments and doc comments (`//`, `///`, `//!`, including their tails on
code lines) are prose, not code; renamed files contribute only their
rename-aware edit hunks, not the whole moved file; and the checked tokens are
the production ghost-code forms — the `ghost_assert!` / `ghost_event!`
macros, `cfg(sefer_ghost)`, `cfg(any(loom, miri, kani, sefer_ghost))`, and
any changed path under `src/ghost/` or `crates/primitives/sefer-ghost/src/`.
A ghost token in a changed code line still keeps the full exact proof
required. The extraction must be identified by either a leading commit subject
of the form `build(workspace): extract ...` or a standalone commit trailer
`Extraction: sefer-<crate>`. The range and its evidence are checked as part of
the gate; no commit, prefix, or suffix may opt out of the proof.

Ordinary ranges retain the exact normalized `.text` identity and exact Ir
requirements above. For a qualifying extraction range only, normalized `.text`
may drift. The same production probe/harness, feature set, flags, and toolchain
must be measured on both base and head. Both Ir measurements must be present,
finite, and greater than zero; otherwise the gate is red. Require
`abs((Ir_head - Ir_base) / Ir_base) <= 0.001` (0.1%), so both improvements and
regressions are bounded. This predecided bound is relocation tolerance, not a
zero-cost proof, a performance GO, or a guarantee about the global allocator.
The owner-provided historical context (−2231 Ir against a base of approximately
10.2 million Ir) is not a measurement from this task and does not set or tune
the threshold.

The production ghost-runtime check is judged on new tokens in the head production
binary that are absent from the base. Matching base/head tokens and base-only
tokens remain diagnostic; JSON `tokens` remains the head list, `tokens_base`
records the base list, and `tokens_new` is the verdict input. The matcher and
inputs are unchanged: `productionGhostTokens` still scans `objdump -t -C` output
plus the raw binary as Latin-1. Missing or failed measurements, nonfinite,
zero or absent Ir, or any new head-only production ghost symbol or string in the
head make the gate red. Changes to `rust-toolchain*`, any `build.rs`, or `.cargo/`
remain forbidden; this exception does not relax those path restrictions.
Counterfactual policy coverage is mandatory in
`tests/ghost_extraction_policy.test.mjs` (extraction and layer restructuring),
and the runner self-test must cover the same acceptance and rejection
boundaries. The gate remains mandatory in
Linux CI for every PR; neither this extraction allowance nor the historical
exact/runtime skip can disable it.

<a id="layer-restructuring"></a>
### Intra-crate layer restructuring

This is a separate mandatory-measurement mode, never a skip. It is considered
only for a clean base..head range carrying exactly one standalone
`Restructuring: layers` trailer; a subject prefix alone is not authorization.
The same range must modify `docs/layering_baseline.csv`, and valid base/head
CSV baselines must show that both A1 metrics (back-edge rows and summed
references) do not increase and at least one strictly decreases. Rows must be
unique back-edges with positive safe-integer counts; a header-only zero-edge
baseline is valid. Evidence comes from `git show <base/head>:docs/layering_baseline.csv`,
not declared numbers in the commit message. At least one actual Git R record
with positive similarity is required: distinct `src/**/*.rs` source/destination,
source absent at head and destination present; copies do not qualify. Changed
Rust files are checked with the extraction ghost-code guard: renamed files
contribute only their rename-aware edit hunks, while every other changed
`src/**/*.rs` file is judged on its full changed lines; non-renamed production
changes alongside the renames are expected and allowed (they are exactly what
the bounded-Ir tolerance covers). Changed `src/ghost/` paths or changed ghost
code keep exact proof. Cargo manifests/lockfiles, build scripts, `.cargo/`,
and toolchain changes are forbidden; no build-graph change is accepted. Only
conflicting declaration trailers reject the mode, and they are recognized
only as case-sensitive, content-bearing, column-0 trailer lines: an
`Extraction: …` trailer, or a `Restructuring:` trailer that is not exactly
`Restructuring: layers`. Wrapped prose that merely begins a line with the
word `extraction:` does not affect admission; ordinary body prose and
trailer-shaped lines do not affect admission. Any declaration that fails these
conditions suppresses the runtime skip and prefix policies and stays exact.

For an admitted range, the production probe remains mandatory at the same
base/head endpoints, with the same harness, features, flags, and toolchain.
Normalized `.text` may drift; both Ir counts must be positive safe integers and
`abs((Ir_head - Ir_base) / Ir_base) <= 0.001` in either direction. The
base-excluded `tokens_new` production ghost check remains red on any new token.
This bound is relocation tolerance, not a zero-cost proof, performance GO, or
a claim that a real production probe passed. Counterfactuals and injected
read-only runner-evidence wiring are covered in
`tests/ghost_layer_restructuring_policy_fixtures.mjs` (executed by
`tests/ghost_extraction_policy.test.mjs`) and the runner self-test.
The ghost-zero-cost gate remains mandatory; neither this mode nor extraction
can disable it.

## 7. CI

- Новая задача `ghost-guard` в постоянном ярусе (дешёвая): `ghost-lint
  check`, `ghost-lint selftest`, `verify-invariant-trailers.mjs` по
  диапазону PR.
- Затронутые правила выбирают свои loom/miri/kani-цели из каталога, и CI
  запускает их в этом PR, даже если `scripts/ci-plan.mjs` по путям их бы
  не выбрал.
- Ночной прогон: `scripts/ghost_mutants.mjs` (двойное подтверждение).
- `scripts/verify-loom-target-wiring.mjs` и `verify-miri-target-wiring.mjs`
  расширяются: каждая ghost-цель привязана к задаче CI.

## 8. Фазы

Каждая фаза — отдельный PR; фаза закрыта, когда выполнены её критерии и CI
зелёный на итоговом коммите.

| Фаза | Содержание | Критерий выхода |
|---|---|---|
| G0 | Инвентарь до уровня инвариантов: для каждого P1–P18 — инварианты словами, прод-места (файл, функция), класс, можно ли собрать реальный код под loom; уточнить P11 и P13; каталог `ghost-rules.json` со всеми правилами (без кода линтера) | у каждого протокола ≥ 1 инвариант с прод-местом; у каждой теневой модели решение «перевод» или «остаётся + R8» с причиной |
| G1 | `src/ghost/`, `crates/ghost-lint` (R1–R9, `check`/`selftest`/`spans`), фикстуры, `verify-invariant-trailers.mjs`, проверка нулевой цены, задача CI, правило в `CLAUDE.md` (агенты и промпты подагентов пишут трейлеры) | `selftest` зелёный, все мутанты-фикстуры отвергнуты; нулевая цена подтверждена на неизменном дереве; линтер трейлеров краснеет на своих мутантах |
| G2 | Пилот P5 (pin маршрута, `docs/CORRECTNESS_OPEN_ITEMS.md` item 186): реальный `directory.rs` под loom, ghost-проверки, правила R1/R4/R5/R6 | мутанты `Relaxed` в `refs` и «free до проверки счётчика» краснеют и в линтере, и в loom; Δ Ir = 0; строка реестра обновлена |
| G3 | P1 + P3 (аренда кучи, publish ‖ recycle ‖ drain) | **R4b-13 и R4b-14 переходят из INCONCLUSIVE в PASS**: мутанты L1/L2 пойманы линтером (R1) и ghost-проверкой или R8-моделью; текстовые пины `r11_ph4a/ph4b_*` перекрыты и сняты по §4.3 |
| G4 | P12 (склад), P2 (maintenance lease) | мутанты «drain после Release» и «Relaxed drop» краснеют в обоих слоях |
| G5 | P4 (реестр: claim, selector, free-set, spill, saturation; 5 моделей) | у каждой модели решение из G0 выполнено; ordering каждого CAS закреплён R1 и привязан R8 |
| G6 | P6–P11 (кэш pin, sidecar bitmap, small sidecar, terminal Large, owner drain, active-kind); P19–P21 (fallback, служба обслуживания, exact-shard) — новые модели на реальном коде | у протоколов класса A — ghost-проверки и правила; теневые P8–P11 переведены или привязаны R8; пин `r11_ph5b_c5` перекрыт |
| G7 | P17, P18 (двойники `cfg(loom)` в bootstrap и крейтах) | R7 сравнивает каждую пару двойников; разрешённые отличия перечислены с причиной; мутант «Relaxed только в loom-двойнике» краснеет |
| G8 | P14, P15 (epoch, sharded — loom и crossbeam несовместимы) | модели остаются, все их ordering и шаги привязаны R8; мутант в прод-коде краснеет в линтере |

## 9. Метрики

Ведутся в карточке item 256 после каждой фазы:

- протоколов всего / на реальном исходнике с ghost-проверками / теневых с
  привязкой R8 / теневых без привязки (цель — 0);
- правил в каталоге / правил с фикстурами / мутантов на реальном коде,
  пойманных обоими слоями;
- строк реестра INCONCLUSIVE из-за непойманного мутанта (сейчас 2:
  R4b-13, R4b-14; цель — 0);
- текстовых пинов (сейчас 4; цель — 0, каждый снят по §4.3);
- нулевая цена: Δ Ir и дифф `.text` на каждом ghost-PR (цель — 0 и пусто).

## 10. Решения владельца

1. Прямая dev-зависимость `syn` (2.0.118, уже в `Cargo.lock`) для
   `crates/ghost-lint` — да / нет (тогда слабый вариант на `verify-*.mjs`).
2. `tests/loom_sidecar_summary.rs` моделирует отвергнутый протокол C‴
   (`docs/perf/OPEN_ITEMS.md` item 82): оставить как архивную модель или удалить вместе с
   описанием.
3. Порог длины `Why` и список терминов на правило — утверждение на G1.

Принято 2026-10-27 (владелец: «реализуй план»; каждый этап принимается
только с явными замерами):

1. `syn` — да, основной вариант §4.1; версия из `Cargo.lock`, без подъёма.
2. `tests/loom_sidecar_summary.rs` остаётся архивной моделью (ничего не
   удаляется); в каталог правил не входит.
3. Порог `Why` — 120 символов; термины — в каталоге на G0, утверждение
   на G1 по результатам мутантов линтера трейлеров.

Принято 2026-10-27 (вопрос владельца: можно ли ускорить прод, отключив
проверки, покрытые тестами): «если мы безопасно не можем отключать какие-то
проверки, то не будем этого делать». Граница §1 остаётся: защиты от ввода
извне (двойной free, чужой указатель, ответы ОС) в проде. Внутренние
перепроверки убираются только с ghost-проверкой, мутантами в двух слоях и
выигрышем по судье времени. Первая попытка — GR-1 (перепроверки flush из
магазина): −9 % Ir, но медленнее на bulk, NO-GO
(`docs/perf/GR1_MAG_FLUSH_GATE.md`, `docs/perf/OPEN_ITEMS.md` item 121).

## 11. Риски

- Взрыв состояний loom на реальном коде: уменьшенная геометрия через
  `cfg(loom)`-константы (уже работает в `loom_sidecar_bitmap_actual.rs`) и
  `LOOM_MAX_PREEMPTIONS`; двойники геометрии под R7.
- Ложные срабатывания линтера при рефакторинге — намеренно: рефакторинг
  защищённого места требует обновить каталог и написать трейлер.
- Ghost-код, который маскирует гонку синхронизацией, — закрыт §3.1
  (боковые таблицы на `std::sync`, вне модели loom) и правилом R9.
- Стоимость CI: линтер дешёвый; двойное подтверждение мутантами — только
  ночью и при изменении правила.
