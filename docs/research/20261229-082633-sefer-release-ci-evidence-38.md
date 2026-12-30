# #38. sefer-alloc: доказательства CI перед релизом на 0f327542d

## 1. Ключевые выводы

1.1. Единственная рассмотренная ревизия — `0f327542dc0560a0af6493e9c030c82568aea627` (далее S). **Готовность к публикации не подтверждена:** Git показывает требования, но не результаты Actions. Это не заключение о падении CI.

1.2. **P0:** для настоящей публикации нужен один успешный непропущенный комплект обязательных заданий `ci.yml` на S, событие `push`, `schedule` либо `workflow_dispatch`. Зелёный PR, обычный сокращённый push, зелёная упаковка или набор успешных заданий из разных запусков не заменяют его. Тег `sefer-alloc-v*` запускает Release, не основной CI.

1.3. **P0 для заявлений о production-max:** проверить фактические строки Linux и Windows. Они используют дополнительные features. Не приписывать этому профилю отдельную проверку чистой потребительской конфигурации или всей комбинации под Miri/Loom/Kani/TSan. Это граница доказательства, не гипотеза о дефекте.

1.4. Основной CI требует Miri для `globalalloc-model` даже при выпуске корневого пакета. Успех отдельного workflow модели требуется автоматически только при публикации самой модели.

## 2. Детали — факты в S

### 2.1. Когда что запускается

| Событие | Покрытие | Значение для выпуска |
|---|---|---|
| PR в `main` | План по изменениям: постоянные проверки, затем по необходимости `fast`, `seam`, `os`, группы пакетов. Документация может оставить только постоянные проверки. | Даже полный PR не входит в разрешённые события Release. |
| Push в `main` | В обычном плане после выбора по изменениям сбрасываются `seam` и `os`, но не выбранные группы пакетов. Поэтому даже отдельный Miri пакета не означает запуск всех Miri. | Не является полным свидетельством при пропуске обязательных заданий. |
| Полный план | Отдельная строка `CI: full` в сообщении любого коммита диапазона, ручной запуск CI, расписание (ежедневно 03:00 UTC, понедельник 06:00 UTC); предусмотрен полный резервный план при недоступной базе. | Смотрят на событие, S, результат запуска и задания, а не только на маркер. |
| Тег `sefer-alloc-v*` или ручной Release | Отдельный `release.yml`. Реальная публикация сверяется с уже имеющимся CI. Ручной dry-run не эквивалентен выпуску. | Получить доказательства до тега: ожидания завершения CI внутри guard нет. |

Источники: `.github/workflows/ci.yml:1-15,102-138,401-434,509-549,557-738`; `scripts/ci-plan.mjs:94-100,205-217,250-264,472-495,681-695`; `.github/workflows/release.yml:88-109,368-435`; `scripts/release-ci-guard.mjs:94-95,154-168,171-181`.

2.1.1. Полный обязательный набор не равен всем возможным заданиям. `weekly`, `dispatch`, `docs_mutations` допускают отсутствие или пропуск; красный итог запуска недопустим. Реальный Linux NUMA, fuzz-target/run и feature-powerset привязаны к понедельнику или ручному запуску; сборка fuzz входит в `fast`; отдельный замер weak-memory — только dispatch. Метамутации документации зависят от события/путей. См. `scripts/ci-plan.mjs:52-54,252-255`, `scripts/release-ci-guard.mjs:10-14,84-92`, `.github/workflows/ci.yml:108-111,785-791,826-855,884-887`.

2.1.2. **Закрытие спринта — другой критерий.** `scripts/verify-sprint-close.mjs:140-153` проверяет `CI: full` в самом закрывающем коммите и ищет успешный полный запуск. В сообщении S (`git show -s --format=%B 0f327542d`, merge PR #723) этой строки нет. Это не запрещает релиз после полного non-PR CI на S и не позволяет судить о сообщениях всего диапазона push.

### 2.2. Что требует Release

2.2.1. Для реального выпуска S должен быть `main` или его предком. Проверяются версия относительно тега при наличии тега и датированная запись CHANGELOG нужного пакета. Ручная публикация без тега не имеет версии тега для сравнения. `.github/workflows/release.yml:163-175,193-205,236-269,304-366`; `scripts/release-ci-guard.mjs:184-187`.

2.2.2. `.github/workflows/release.yml:409-444` запрашивает до 10 запусков `ci.yml` по `head_sha=S`, выбирает первый из ответа с совпадающим SHA и разрешённым событием, затем получает все страницы jobs именно этого run ID. Это не поиск любого исторически зелёного запуска. `scripts/release-ci-guard.mjs:14-92,154-168` требует `completed/success`, точный SHA и **ровно одно совпадение по полному имени с conclusion=success** для каждого обязательного задания. `skipped`, отсутствие, дубликат, отмена не подходят. Включены три шарда `check-matrix`, пакеты, ghost, Miri, Kani, четыре Loom, оба санитайзера, Windows/macOS, musl, ARM native и четыре cross-строки, MSRV, no_std, docs, deny, лицензии и другие строки списка. Это проверка заданий по именам, не подсчёт реально исполненных тестов внутри каждого шага.

2.2.3. После CI для `sefer-alloc`: тесты по умолчанию (`default = ["std"]`), `--lib --features production`, интеграционный набор `--features "production internals"`; затем проверка упаковки `cargo publish --dry-run`. `publish` зависит от `verify`, снова берёт `github.sha` и публикует с `--no-verify`. Ручной dry-run исключает основные guards и тестовый барьер, но сохраняет упаковку. `Cargo.toml:173`; `.github/workflows/release.yml:409,474,556-605,615-629`.

### 2.3. Модель и проверка самого аллокатора

2.3.1. `globalalloc-model.yml` — самостоятельный workflow: PR и push в `main` с фильтрами на каталог модели, её workflow, корневые Cargo.toml/Cargo.lock; тег `globalalloc-model-v*` и ручной запуск. Linux + Windows: без default features, отдельно `proptest`, `arbitrary`, все features; i686 Linux all-features, упаковка и внешний потребитель, MSRV 1.85 без default и со всеми features, docs.rs. См. `.github/workflows/globalalloc-model.yml:3-18,33-86,88-176,178-221`. Для публикации **модели** дополнительный guard берёт первый ответ по SHA, проверяет SHA, completed и success; отдельной сверки имён всех jobs и такого же фильтра событий, как у основного CI, здесь нет. Добавлен тест all-features модели. `.github/workflows/release.yml:455-485,501-544,568-574`.

2.3.2. В `ci.yml:327-345` задание `crate_globalalloc_model` отдельно запускает Miri модели с `--all-features`: обычный проход и strict-provenance, включая `miri_bounded`, `oracle_negative`, `system_arbitrary`, `system_proptest`, проверки конфигурации и счётчиков; `double_free_no_op` отдельно с `-Zmiri-ignore-leaks` в обоих режимах. Обязательность при выпуске: `scripts/release-ci-guard.mjs:37`. Это тест инструмента, не всего `SeferAlloc` под Miri. Применение модели к аллокатору видно отдельно: `Cargo.toml:1142` (`proptest`), `tests/alloc_core_differential.rs:21-31,227,256-280` (`alloc-core internals`), `tests/heap_differential.rs:20-25,76` (`alloc-core`).

### 2.4. Защитные проверки и границы

| Проверка | Что именно проверяет | Источник |
|---|---|---|
| Постоянные ghost | Инвентаризация ordering-сайтов, её мутанты, `ghost-lint check/selftest`, проверка `Invariant-Check` по диапазону, `ghost_infra` с `--cfg sefer_ghost`, `internals`. Мутации реального кода запускаются при `schedule` либо совпадении списка путей, не по одному факту `full`. | `.github/actions/ci-docs-consistency/action.yml:77-80`, `.github/actions/ci-ghost-guard/action.yml:13-54` |
| Ghost при `fast` | `test-ghost`: `--cfg sefer_ghost`, `production internals bench-internals batch-api`. `ghost-zero-cost`: сравнение `.text` и Callgrind Ir для release-пробы `production`, с учётом объявленных runtime-изменений. База PR / push-before, иначе `HEAD^`; проверить фактические концы сравнения и режим в JSON. | `.github/workflows/ci.yml:120-137,424-431`, `.github/actions/ci-test-ghost/action.yml:9-12`, `.github/actions/ci-ghost-zero-cost/action.yml:20-30`, `scripts/ghost_zero_cost.mjs:57,445,494` |
| Miri | `seam`: core pin cache/rest/Tree Borrows, alloc-core, fastbin magazine и integrity, plain heavy/rest. Пример: `r8_terminal_global` с `production internals bench-internals`, strict-provenance и повтор Tree Borrows. Отдельные группы пакетов для API ZST, aligned-vmem, once-ptr-cell, модели и NUMA macOS. | `.github/workflows/ci.yml:277-286,319-345,557-662,816-825`, `.github/actions/ci-miri-alloc-core/action.yml:24-59` |
| Loom | `seam`: четыре задания; тесты ABA и once-ptr-cell, `sefer-concurrent`, `alloc-core alloc-xthread tagged-index-stack/loom` с вариантами misuse-checks, large-region, alloc-decommit, small-lane-batch; дополнительно `alloc-global alloc-xthread internals tagged-index-stack/loom` и class-run-records. Проверяются заданные модели и сценарии. | `.github/workflows/ci.yml:674-713`, `.github/actions/ci-loom-alloc-global/action.yml:23-40`, `.github/actions/ci-loom-experimental/action.yml:18`, `.github/actions/ci-loom-xthread/action.yml:14-36`, `.github/actions/ci-loom-misc/action.yml:9,62-72,99-105` |
| Kani | `seam`: `sefer-concurrent`, `sefer-segment --all-features`, `sefer-registry` с `alloc-global,fastbin,alloc-decommit,internals,alloc-segment-directory,primordial-lazy-commit`; с `small-lane-batch` дополнительно только `resolved_budget_fits_the_park_limit` и `ring_slots_stay_inside_their_class_region`. Не доказательство всего аллокатора. | `.github/workflows/ci.yml:663-673`, `.github/actions/ci-kani/action.yml:44-72` |
| TSan / ASan | `seam`: TSan Linux x86_64, отдельные тесты `alloc-global alloc-xthread`, `production`, `production-fast` с `internals bench-internals`, включая `global_alloc_mt`, maintenance и fallback. ASan — отдельный alloc-core, `detect_leaks=0`. | `.github/workflows/ci.yml:714-735`, `.github/actions/ci-tsan/action.yml:21-27,72-103,116-141` |

### 2.5. Production-max

2.5.1. `Cargo.toml:574,585,587-593`: opt-in `production-max = production-fast + bounded-ingress-sweep + large-realloc-growth-room + aligned-medium-classes`; `production-fast` расширяет `production`, не наоборот.

2.5.2. Linux: `fast` запускает три шарда. `test-production-max` — полная строка типа `test`, `production-max internals bench-internals batch-api alloc-stats`, `SEFER_REQUIRE_THP_MADVISE=1`. Проследить от `.github/workflows/ci.yml:401-415` и `.github/actions/ci-check-matrix/action.yml:43` к `scripts/check-matrix.mjs:90-93,562,589-601`, `scripts/check-matrix-optin.mjs:31-32,249-255`.

2.5.3. Windows: `os`, тот же расширенный профиль, выборка `global_alloc`, `global_alloc_mt`, классы и очереди, large spans/pages, retention, `t704_bounded_ingress_sweep`, `t706_bounded_ingress_sweep_resume`, `aligned_medium_classes` и др. Это не полный набор Windows и не строка `--release` для max. `.github/workflows/ci.yml:509-516`, `.github/actions/ci-test-windows/action.yml:37,55-58`.

2.5.4. В рассмотренных строках нет явной отдельной проверки **только** `production-max` без дополнительных features, отдельной строки max в Release или специального запуска всей комбинации в ghost/Miri/Loom/Kani/TSan. Смежные профили и тесты отдельных механизмов не подтверждают тождественность этих конфигураций.

## 3. Не проверено

3.1. Только локальное чтение Git по S. Не проверялись фактическая принадлежность удалённому main, теги, настройки GitHub, значения переменных, run ID, conclusions, содержимое логов и артефактов, результаты публикации. Сборки и тесты не запускались. Пример зависимости от настроек: `.github/workflows/ci.yml:440-463` использует `TEST_SELECTION` для аргументов core-тестов. Нельзя утверждать, какие именно тесты исполнились, только по YAML.

3.2. Гипотезы о дефектах реализации не выдвигаются. Отсутствие отдельной строки для комбинации features не доказывает ни неисправность, ни отсутствие косвенного покрытия.

## 4. Следующие шаги — рекомендации, не выполненные действия

4.1. **P0 до тега:** получить на S полный non-PR CI, предпочтительно ручной на ссылке, разрешающейся ровно в S, либо ночной на S. Зафиксировать `head_sha`, событие, ID/URL и попытку, `completed/success`, весь список jobs с точными именами и результатами по `REQUIRED_CI_JOBS`. Сверить именно запуск, который выберет Release. Проверить принадлежность S истории main, версию, дату CHANGELOG и готовность зависимостей (`.github/workflows/release.yml:75-79`). Не менять S ради маркера: новый коммит потребует новых доказательств.

4.2. **P0 для подтверждения покрытия:** сохранить логи Linux `test-production-max` и Windows focused с реально выполненными тестами, model Miri обоих режимов, результаты Loom/Kani/TSan/Miri, отчёт zero-cost с базой и режимом, статус шага реальных ghost-мутантов. Для безусловного свидетельства именно о мутантах нужен запуск, где этот шаг реально прошёл, например расписание на S. Отдельно сверить `Release.verify` и SHA публикации. Если выпускается модель — приложить и её отдельный успешный run на S.

4.3. **P1:** для широких обещаний о `production-max` до их публикации получить отдельную проверку пользовательского набора без тестовых features и целевые инструментированные проверки применимых механизмов либо явно ограничить описание проверенными строками. Для корневого релиза отдельная матрица `globalalloc-model.yml` полезна как дополнительное доказательство, но не подменяет основного CI и не является его обязательным внешним условием.
