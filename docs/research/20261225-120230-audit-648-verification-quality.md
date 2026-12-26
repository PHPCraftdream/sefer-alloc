# Качество проверок sefer-alloc: что может сломаться при зелёном CI (задача #648)

Задача: **#648**. Код: рабочая копия `worktrees/ir256`, коммит `b7e51c142` (на 206 коммитов новее снимка `8e7f297ab`, по которому делались прежние аудиты). Только чтение: сборки, тесты, miri, loom и kani не запускались. Пути даны от корня репозитория.

## Key points

1. **Почти все находки прежних аудитов по этой теме закрыты.** Появились тест возврата памяти при отказе ОС, прогон всего набора в release для `production-fast`, строки `production-fast` под ThreadSanitizer, на Windows, на настоящем ARM и на musl, скрипт «у каждого теста есть строка CI», ветки отказа регионов. Подробный список ниже.
2. **Главная новая дыра: планировщик CI не запускает Windows, macOS и ARM для кода, который ведёт себя по-разному на разных системах, но не содержит условия по системе в тексте (N1).** Пример: в складе магазинов можно зафиксировать не ту область памяти, и на Linux все проверки останутся зелёными. На Windows это падение.
3. **Поставляемая раскладка сегмента вне Linux почти не исполняется (N2).** На Windows в release идут три теста первого выделения, на macOS, ARM и musl ни одного. На Linux весь набор в release идёт только для `production-fast`, а для основного набора `production` это четыре многопоточных теста и один тест раскладки.
4. **Сочетания `production-fast` с `hardened` и с `numa-aware` не исполняет ни одна строка (N4).** Тесты новых механизмов в этих сборках вырезаны условием компиляции, поэтому, например, включение регионов под `hardened` никто не заметит.
5. **Модели loom на настоящем исходнике собираются с набором фич, который не совпадает с поставляемым (N5).** Часть кода под `alloc-decommit` и под `class-run-records` в модель не попадает.
6. **Ночной полный прогон остаётся красным:** 8 из 11 последних завершённых плановых прогонов упали. В прогоне от 24 декабря упала задача `evidence-registry`, две задачи macOS отменены. Это уже известно, но не исправлено, и именно на ночной прогон отложены тяжёлые группы после вливания.

Оценка важности: H — может пройти порча памяти или падение; M — может пройти ошибка в отдельной ветке или сборке; L — слабый или пустой тест.

## Details

### Сводка новых находок

| № | Важность | Суть | Что останется зелёным |
|---|---|---|---|
| N1 | H | планировщик не выбирает группу `os` для файлов без условия по системе в тексте и для условий по архитектуре | фиксация не той области склада; ошибка в ассемблере для ARM |
| N2 | M | поставляемая раскладка вне Linux x86-64 почти не исполняется | ошибка, зависящая сразу от раскладки и от системы |
| N3 | M–L | правка теста или скрипта проверки не запускает задачу, которая их исполняет | ослабленный тест ThreadSanitizer или Windows; ослабленный сканер |
| N4 | M–L | `production-fast` + `hardened` и `production-fast` + `numa-aware` без строк | регионы включены под `hardened` |
| N5 | M–L | модели loom собраны не с поставляемым набором фич | ошибка в ветке повторного использования Large или в записях серий при чужом освобождении |
| N6 | L–M | тесты сложности помечены `#[ignore]`, проверка производительности только вручную | квадратичное освобождение |
| N7 | L | тихие пропуски в четырёх тестах | поломка третьей попытки полосы освобождения; null вместо блока |
| N8 | L | на настоящем ARM нет тестов записей серий, регионов и бюджета удержания | ошибка порядка операций, видимая только на слабой модели памяти |

### N1. Планировщик не запускает другие системы для кода, зависящего от системы (H)

**Доказано файлами.**
- `scripts/ci-plan.mjs:66-81`: группа `os` (Windows, macOS, настоящий ARM, musl, qemu, MSRV) включается для файла продукта, только если внутри `cfg(...)` есть слова `windows`, `unix` или `target_os`. Условия `target_arch`, `target_pointer_width`, `target_env`, `target_vendor`, `target_family` не учитываются.
- `scripts/ci-plan.mjs:210-215`: при вливании в `main` группы `seam` и `os` выключены всегда, остаётся ночной прогон.
- `crates/core/sefer-registry/src/registry/heap_core/state/depot_overflow.rs:405-432`: `ensure_committed` фиксирует страницы склада вызовом `commit_depot_overflow(self.base, off + have, off + end)` (строка 427). Слов `windows`, `unix`, `target_os` в файле нет.
- `crates/platform/aligned-vmem/src/os/unix.rs:550-557`: на Unix фиксация ничего не делает и всегда успешна, а ленивая резервация там обычная (`:563-569`). `crates/platform/sefer-platform/src/os.rs:939-953`: вызываемая функция границы не проверяет.
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/prefetch_for_write.rs:16-36`: сырой ассемблер отдельно для x86-64 и для aarch64, под miri и kani оба вырезаны. Условие только по архитектуре.
- Простой поиск дал 33 файла в `crates/core`, которые вызывают резервирование, фиксацию или возврат памяти и не содержат слов системы. Среди них `payload_decommit.rs`, `release_large_mapping.rs`, `alloc_core_small_pool/decommit.rs`, `small_sidecar.rs`, `region_retention.rs`.
- Повтор правил планировщика на последних 40 вливаниях (`node scripts/ci-plan.mjs --replay 40`, скрипт без cargo): из 17 вливаний с группой `seam` три прошли бы без `os` (#695, #676 «fast-levers», #660).

**Мутации, которые останутся зелёными.**
- `depot_overflow.rs:427`: заменить `off + have, off + end` на `have, end`. Учёт в `committed[c]` не меняется, на Linux, под miri и в kani ничего не видно. На Windows запись в незафиксированную страницу для любого класса, кроме первого.
- `prefetch_for_write.rs:30`: заменить `prfm pstl1keep, [{p}]` на `ldr x9, [{p}]`. На x86 эта ветка не компилируется.

**Попытка опровергнуть.** Тест отказов `tests/g1_k7_depot_overflow_faults.rs` считает отказы фиксации, а не адреса, поэтому сдвиг области не видит. Доказательство kani `ring_slots_stay_inside_their_class_region` (`crates/core/sefer-registry/src/proofs/depot_overflow_proofs.rs:94-124`) проверяет границы области класса, но не зафиксированную часть. Сначала я взял мутацию «на одну запись меньше» и отбросил её: её, скорее всего, поймает тот же тест отказов на Linux. Тесты на Windows эту ошибку поймают (`.github/actions/ci-test-windows/action.yml:13`, `:43-45`), но только в ночном прогоне.

**Вывод, не факт.** Падение именно на Windows следует из чтения кода, не из запуска.

**Наименьшая проверка.**
- В `hasOsCondition` добавить `target_arch`, `target_pointer_width`, `target_env`, `target_vendor`, `target_family` и признак «файл вызывает `sefer_platform::os::`, `vmem::` или `aligned_vmem::`». Около 5 строк и случаи в самопроверке.
- Режим для тестов на Linux, в котором ленивая резервация недоступна до фиксации (`mprotect`), по образцу уже существующих `--cfg aligned_vmem_mock` и `aligned_vmem_page_size_override`. Тогда существующие тесты склада и ленивой фиксации ловят весь класс на каждом PR. Цена: секунды в существующих строках.

Прежняя находка «код для Windows не запускает Windows-тесты» этим изменением (`hasOsCondition`) закрыта для файлов с явным условием; N1 — её остаток.

### N2. Поставляемая раскладка вне Linux x86-64 почти не исполняется (M)

**Доказано файлами.**
- `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:107-116`: компактная раскладка действует только без `debug_assertions`, `misuse-checks`, `hardened`, miri и kani. Она входит в `production` (`Cargo.toml:544`).
- Linux: весь набор в release идёт одной строкой, для `production-fast` (`scripts/check-matrix-optin.mjs:317-323`). Для `production` в release идут четыре теста (`.github/actions/ci-test-xthread/action.yml:55-70`) и `p504_compact_prefix_on` с добавленной фичей. Строки `:77-92` с `misuse-checks` компактную раскладку выключают.
- Windows: `--release` стоит только у трёх тестов `b4_30` (`.github/actions/ci-test-windows/action.yml:121-129`).
- macOS, настоящий ARM, musl, qemu: ни одной строки с `--release` или `--profile`.
- В коде 42 ветки вида `not(all(small-lane-batch, not(hardened)))`, то есть код только для `production`.

**Что может пройти.** Ошибка, которая зависит одновременно от раскладки и от системы. Пример класса: граница зафиксированной части сегмента считается от начала данных (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs:294-295`, `:527`), а начало данных в release на 256 KiB раньше. На Linux фиксация ничего не делает, на Windows в debug раскладка старая.

**Честно:** одну строку-мутацию, про которую я уверен, что её не ловит точный оракул на Linux, я для N2 не подобрал. Это факт покрытия и класс ошибки, а не найденный дефект.

**Смягчение.** Замеры скорости на Windows (ручные workflow серии P6xx) гоняют release-сборку. Это не проверка при вливании.

**Наименьшая проверка.** Один шаг `--release` с `production internals bench-internals` на Windows и на macOS для 8–10 файлов: `global_alloc`, `global_alloc_mt`, `heap_core_depot`, `g1_k7_depot_overflow`, тесты пула и возврата памяти, `nl7_safe_large_realloc_integrity`. Оценка 3–5 минут на задачу, в основном сборка. На Linux — строка «весь набор, `production`, release», около 4–5 минут.

### N3. Правка теста или скрипта проверки не запускает то, что их исполняет (M–L)

**Доказано файлами.**
- `scripts/ci-plan.mjs:125-131`: правка `tests/*.rs` включает `seam`, только если имя содержит `loom`, `miri`, `kani` или встречается в `scripts/loom.mjs`, `scripts/miri-matrix.mjs`, `scripts/miri.mjs`. Группа `os` включается по словам `windows`, `macos`, `numa`, `platform`, `_os_` в имени.
- Из 18 тестов, которые исполняет ThreadSanitizer или AddressSanitizer (`.github/actions/ci-tsan/action.yml`, `ci-asan/action.yml`), в этих списках нет 13: `race_repro`, `race_norecycle`, `global_alloc_mt`, `tls_heap_teardown_ordering_stress`, `regression_realloc_xthread_stamp`, `stress_concurrent_boundaries`, `large_region_threads`, `class_run_records_real`, `r8_autonomous_maintenance`, `r9_bounded_background_maintenance`, `r3_1_fallback_remote_free`, `r11_ph5c_registry_saturation_fallback`, `asan_alloc_core`.
- Из примерно 50 тестов, названных в шагах Windows и macOS, группу `os` по имени включают 10. Не включают, например, `con01_exit_stranded_lock`, `oxx_r2_02_realloc_lazy_commit_frontier`, `tcache_heads`, `g1_k7_depot_overflow*`.
- `scripts/ci-plan.mjs:137-142`: скрипт вне двух коротких списков относится к группе `always`. Но `verify-dbg-hook-safety.mjs`, `verify-test-ci-rows.mjs`, `verify-gate-report.mjs`, `verify-vmem-page-constant-call-sites.mjs`, `vmem-doc-drift-guard.mjs` и ещё несколько вызываются только из задачи `check-matrix` (группа `fast`). `ghost_zero_cost.mjs` — только из `ghost-zero-cost` (тоже `fast`).
- `Cross.toml` попадает в «неизвестный путь» и включает только `fast` (`:147`), хотя его читают задачи `multi-arch` и `test-musl` из группы `os`.

**Мутации.** Это мутации проверок, не продукта: убрать утверждение в `tests/race_repro.rs`; добавить исключение в таблицу `scripts/verify-dbg-hook-safety.mjs`. PR с одной такой правкой изменённую проверку не исполнит.

**Попытка опровергнуть.** Правка продукта почти всегда включает `fast` и `seam`, поэтому дыра касается PR, где меняются только тесты или только скрипты. Такие вливания в истории есть (в повторе: #685 и #663 только `fast`).

**Наименьшая проверка.** Брать владельцев теста и скрипта из текста задач, как это уже сделано для путей `.github/actions/` и `scripts/ci/` (`scripts/ci-plan.mjs:99-108`). Около 15 строк и случаи в самопроверке.

### N4. `production-fast` вместе с `hardened` или `numa-aware` (M–L)

**Доказано файлами.**
- Строк с такими наборами нет ни в `scripts/check-matrix*.mjs`, ни в `.github/actions/`. Ближайшие: `production hardened internals` (`.github/actions/ci-test-hardened/action.yml:39`), `production hardened numa-aware ...` (`scripts/check-matrix.mjs:274`) и `--all-features`, где включены сразу `hardened`, `numa-aware` и `exact-span-large`.
- `crates/core/sefer-alloc-core/src/alloc_core/large/region/region_block.rs:45-58`: регионы выключаются условием `!cfg!(any(feature = "numa-aware", feature = "hardened"))` (строка 51).
- Все тесты регионов вырезаны при `hardened` и `numa-aware`: `tests/large_region_heap.rs:7-8`, `large_region_threads.rs:9-10`, `large_region_config.rs:181-182`, `large_region_gate.rs:82-83`. Так же вырезаны `small_lane_batch`, `deep_magazine`, `tcache_heads` (`:5-13`), `free_lane_own_bank`. Теста «под `hardened` регионы выключены» нет.

**Мутация.** В `region_block.rs:51` оставить `!cfg!(feature = "numa-aware")`. В `--all-features` регионы всё равно выключены через `numa-aware` (`:38-42`), в остальных строках нет либо `hardened`, либо `large-region`.

**Вывод, не факт.** Чем именно опасны регионы под `hardened`, я не разбирал; раз их выключили явно, проверки `hardened`, вероятно, на них не рассчитаны.

**Наименьшая проверка.** Тест без условия по `hardened`, который читает `dbg_large_region().in_force` и требует `OFF` при `hardened` или `numa-aware`; он начнёт работать уже в строке `--all-features`. Плюс строка `production-fast hardened internals bench-internals` на 5–8 файлов (около минуты) и такая же с `numa-aware`.

### N5. Модели loom собраны не с поставляемым набором фич (M–L)

**Доказано файлами.**
- `scripts/loom.mjs:64`: `loom_terminal_large` собирается с `alloc-core,alloc-xthread`. Сам тест пишет: «`alloc-decommit` is off in this row, so the reuse helpers ... are compiled out» (`tests/loom_terminal_large.rs:16-17`). Вырезаны `begin_large_reuse` и `finish_large_reuse` (`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/terminal_words.rs:176-198`). Сценария повторного использования из кэша в модели нет.
- `scripts/loom.mjs:76`: `loom_fallback_actual` включает `crates/core/sefer-registry/src/fallback.rs` без `alloc-decommit` и без `small-lane-batch`. В файле 13 условий по `alloc-decommit` и 4 по `small-lane-batch`; построение кучи на месте (`fallback.rs:291-308`) в модель не попадает.
- `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs` содержит 17 условий по `class-run-records`. С этой фичей его собирает только `loom_class_run_records` (`scripts/loom.mjs:63`, 171 строка). Модели чужого освобождения, выхода владельца и пропуска пустой публикации (`:77`, `:91-92`) идут без неё.

**Что закрывает частично.** Переходы состояния Large доказаны в kani последовательно (`large_state_proofs.rs`), порядок атомарных операций держат ghost-правила `large/begin-reuse-*` и `class-runs/*` в `docs/verification/ghost-rules.json`. Теневые модели привязаны к коду строками `ghost-bind`.

**Мутация.** Ошибка в логике, а не в порядке операций, внутри ветки `class-run-records` файла `sidecar_bitmap.rs`, которая проявляется только при одновременном освобождении чужим потоком и выходе владельца. Конкретную строку не подбирал.

**Известно ли.** Общая проблема — карточки 186 и 256. Расхождение набора фич у моделей на настоящем исходнике в них не записано.

**Наименьшая проверка.** Добавить `alloc-decommit` в строку `loom_terminal_large` и один сценарий «повторная выдача против опоздавшей публикации». Прогнать `loom_nl3_remote_reclaim` и `loom_nl3_owner_teardown` второй раз с `class-run-records`. Оценка: минуты.

### N6. Тесты сложности не запускаются, проверка производительности ручная (L–M)

**Доказано файлами.**
- `tests/dealloc_sublinear.rs:90-96`: `own_thread_free_is_subquadratic` помечен `#[ignore]`, в причине сказано, что детерминированной замены нет. `tests/regression_segment_table_tombstone_rebuild.rs:128-133`: тоже `#[ignore]`, но замена есть.
- Ни одна команда CI не передаёт `--ignored`.
- `scripts/verify-test-ci-rows.mjs:171,180`: скрипт разбирает `--ignored`, но поле нигде не читается; обычный `#[ignore]` он не рассматривает (`:80` обрабатывает только `cfg_attr(..., ignore)`). Такой тест считается покрытым.
- `.github/workflows/perf-gate.yml`: автоматические запуски выключены 2026-08-18, остался ручной.
- Так же не запускаются `tests/j13b_static_reference.rs:35` и `tests/r11_p4_1_route_lookup_ab.rs:22` (в `ci.yml`, actions и матрице их нет).

**Мутация.** Вернуть обход списка свободных блоков при каждом освобождении своим потоком. Все функциональные тесты зелёные, освобождение N блоков становится квадратичным.

**Наименьшая проверка.** В `verify-test-ci-rows.mjs` считать `#[ignore]` непокрытым, если нет строки с `--ignored` и тест не вызывается по имени из другого теста; оба теста внести в исключения с причиной. Для квадратичности — счётчик шагов под `bench-internals` или одна ячейка подсчёта инструкций с порогом.

### N7. Тихие пропуски (L)

- `tests/wild2_lane_second_chance.rs:314-318`: случай пропускается, если система не выдала пару сегментов с нужной разницей адресов. Проверки по имени или по сообщению в CI нет. Мутация: сломать поиск в банке после промаха памятки и кэша в полосе без `free-lane-own-bank`.
- `tests/regression_tcache_byte_budget.rs:199-202`, `tests/regression_r1_01_magazine_free_budget.rs:157-158`, `tests/r6_t32_directory_rebuild_after_trim.rs:60-62`: null от аллокатора означает «пропустить». Тот же класс, что прежняя L2; в `large_cache_decay.rs` он уже исправлен на `assert!`.
- Наименьшая проверка: переменная окружения, превращающая пропуск в ошибку, по образцу `SEFER_REQUIRE_THP_MADVISE`.

### N8. Настоящий ARM и macOS для новых механизмов (L)

- `.github/actions/ci-test-arm-native/action.yml:11,15`: для `production-fast` идут 13 файлов; нет `class_run_records_real`, `large_region_threads`, `large_region_foreign`, `peak_retention`.
- `.github/actions/ci-test-macos/action.yml:11`: для `production-fast` только `cargo check`.
- Наименьшая проверка: четыре имени в существующий шаг ARM, плюс тот же список на macOS. Минуты.

### Отбор тестов (`TEST_SELECTION=enforce`): вывод, не находка

`.github/workflows/ci.yml:440-456` сужает три строки задачи `test-core` по карте «тест — исполняемые файлы». Карта строится для строк `production internals` и `--all-features` (`scripts/select-tests.mjs:51-62`), а сужаются строки без фич, `experimental` и `alloc-core internals`. Привязка идёт по файлу (`:84-98`). Правка константы или типа в файле, чей исполняемый код задевают немногие тесты, выберет только их. Остальные задачи не сужаются, поэтому окно узкое. Карта свежая: успешные ночные прогоны 22, 23 и 24 декабря. Проверки возраста карты в скрипте нет.

### Ночной полный прогон

Из 11 последних завершённых плановых прогонов `ci.yml` 8 упали (15, 16, 18, 21 дважды, 22, 23, 24 декабря), 3 зелёные (17, 19, 20). В прогоне 51560060060 от 24 декабря упала `evidence-registry`, отменены `test macos (production)` и `numa-shim macOS under miri`; остальные задачи прошли или были пропущены. Причина известна и не исправлена. Пока общий цвет красный, новая ошибка в тяжёлой группе его не изменит.

### Состояние прежних находок

| Находка | Состояние по файлам |
|---|---|
| H1, возврат памяти при отказе ОС | закрыта: `tests/oom_gives_retained_memory_back.rs`, `tests/large_region_refusals.rs` |
| H2, поставляемая раскладка | частично: `test-production-fast-release`; остаток — N2 |
| H3, `production-fast` на Windows | закрыта для перечисленных файлов (`ci-test-windows/action.yml:43-52`), весь набор не идёт |
| M1, тесты без строки CI | закрыта: `scripts/verify-test-ci-rows.mjs` и четыре новые строки (`check-matrix-optin.mjs:378-402`); остаток — N6 |
| M2, регионы с потоками | закрыта: `large_region_threads`, шаг ThreadSanitizer с `production-fast` (`ci-tsan/action.yml:89-100`) |
| M3, ветки отказа регионов | закрыта: пять тестов в `large_region_refusals.rs` |
| M4, `batch-api` с `production-fast` | закрыта: строка `test-production-fast-batch-api` |
| M5, kani для 64 указателей | закрыта, как предлагалось: два доказательства арифметики (`ci-kani/action.yml`) |
| M6, поиск маршрута в loom | закрыта: `large-region` в строке `loom_b4_r1_pin_cache` |
| M7, фаззинг | закрыта: фича `fast` и цель `large_realloc_ops`; запуск раз в неделю |
| M8, настоящий ARM | закрыта: задача `test-arm-native`; остаток — N8 |
| L1, пропуск при другом режиме THP | закрыта: `SEFER_REQUIRE_THP_MADVISE` в строках |
| L2 | закрыта в `large_cache_decay.rs`; остаток — N7 |
| 19-5, MSRV и macOS для `production-fast` | закрыта: `ci-msrv/action.yml`, `ci-test-macos/action.yml:11` |
| ASan не падал на ошибке | закрыта: `halt_on_error=1` (`ci.yml:731`) |
| Вытеснение прогонов `main` | закрыта: группа по `run_id` (`ci.yml:13-15`) |
| Windows-код без Windows-тестов | закрыта для явных условий; остаток — N1 |
| Красный реестр доказательств | не закрыта, см. выше |

L3 (`tests/heap_core_tcache_m2.rs:238`) не перепроверял.

### Что проверено и опровергнуто

- Шаг Windows «free lane rejections»: показалось, что второй `grep` читает журнал, который никто не пишет. Это был обрезанный вывод моей команды; запись есть (`ci-test-windows/action.yml:26-29`).
- Массив верхних блоков магазинов: тест `tests/tcache_heads.rs` поведенческий, сверяет массив после каждой операции; в debug сверка стоит перед каждым добавлением, пополнением и сбросом. Под miri массив исполняется в строке `small_lane_batch` в двух моделях заимствования.
- Собственный банк освобождений: miri в двух моделях, плюс строки с `production`, где он теперь включён.
- Все шесть файлов с `#[kani::proof]` лежат в трёх крейтах, которые запускает задача `kani`.
- Построение кучи без записи пустых магазинов опирается на нулевые страницы; под miri этот путь исполняется.

### Нестабильные тесты

Время или `sleep` используют 23 файла из `tests/`. Почти везде это ожидание с пределом, а не сравнение длительностей. Прямое сравнение одно: `tests/r12_04_fallback_init_losers_yield.rs:48`. Новых явных источников нестабильности не нашёл. Известные карточки 146, 147, 295 не перепроверял.

## Not verified

- Ничего не запускалось. Все «останется зелёным» выведены чтением кода; мутанты не проверялись.
- Для N2 и N5 конкретная строка-мутация не подобрана; это факты покрытия.
- Падение на Windows в N1 и вред от регионов под `hardened` в N4 — выводы, не наблюдения.
- Повтор планировщика шёл без графа крейтов и по сегодняшним правилам; на момент вливаний правила могли быть другими.
- GitHub опрошен три раза: список плановых прогонов, задачи одного прогона, прогоны карты тестов. Между вторым и третьим запросом прошло 3 мин 41 с вместо положенных 300 с; это моя ошибка в учёте времени. Журналы задач не читал, поэтому не знаю, что упало в остальных красных ночных прогонах и в недельном прогоне 21 декабря (фаззинг, перебор фич, NUMA).
- Не проверял, вливаются ли PR с завершённым CI.
- Не читал подробно: тесты крейтов `sefer-concurrent`, `sefer-region`, `aligned-vmem`, `numa-shim`; задачи `*-gates`; теневые модели реестра (`loom_r19_*`, `loom_r20_*`, `loom_r6_selector_model`) на расхождение с кодом; соответствие каждого ghost-правила его мутанту.
- 32-битные цели: аллокатор их запрещает `compile_error!`, исполнение не проверял (карточки 58 и 198).

## Next steps

1. Планировщик: расширить признак «файл зависит от системы» (N1) и брать владельцев тестов и скриптов из текста задач (N3). Около 20 строк с самопроверкой.
2. Режим тестов на Linux, где незафиксированная память недоступна (N1). Он переносит целый класс ошибок Windows на каждый PR.
3. Шаги `--release` с `production` на Windows и macOS и строка всего набора в release для `production` на Linux (N2).
4. Тест «регионы выключены под `hardened` и `numa-aware`» и короткие строки `production-fast hardened`, `production-fast numa-aware` (N4).
5. Строки loom с поставляемыми фичами: `alloc-decommit` для `loom_terminal_large`, `class-run-records` для моделей чужого освобождения (N5).
6. `#[ignore]` в `verify-test-ci-rows.mjs` и замена теста квадратичности (N6); переменная «пропуск — это ошибка» (N7); четыре теста на ARM (N8).
7. Сделать ночной прогон зелёным (реестр доказательств), иначе пункты 1–3 остаются единственной защитой после вливания.
8. Завести карточки в `docs/CORRECTNESS_OPEN_ITEMS.md` для N1, N2, N4, N5 и дополнить карточки 186 и 256.
