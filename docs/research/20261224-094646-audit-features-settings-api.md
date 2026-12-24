# Аудит sefer-alloc, задача #602: Cargo features (19), настройки (20), публичный API и semver (21)

Задача: **#602**. Темы: 19 (Cargo features), 20 (настройки и значения по умолчанию), 21 (публичный API и semver).
Код: коммит `8e7f297ab`, только чтение. Ничего не собиралось и не запускалось: все выводы сделаны по коду, по манифестам, по истории git и по публичному индексу crates.io (запрос 2026-12-24).

## Key points

1. **Опубликовать 0.3.0 из этого дерева нельзя.** На crates.io уже лежит `aligned-vmem 0.2.0` без функций и фич, которые нужны `sefer-alloc`. В дереве у него та же версия `0.2.0`, но другой код. Кроме того, в `release.yml` нет пяти нужных крейтов.
2. **Внутренние крейты подключены как `"0.1"`, хотя у части из них обещаний совместимости нет.** Любой их патч 0.1.1 может сломать уже выпущенный `sefer-alloc 0.3.0`. После публикации это не исправить, нужен точный пин `=`.
3. **`LargeCacheConfig` и `SmallSegmentPoolConfig` случайно получили публичные поля** при выносе в `sefer-policy`. В выпущенной 0.2.1 поля были закрыты. Сейчас последний дешёвый момент поставить `#[non_exhaustive]`.
4. **В `production` ручки `pool_segments` / `pool_byte_cap` не делают ничего, кроме значения 0.** Рецепт из README «для низкой задержки» и `SmallPoolPolicy::Throughput` там пустые.
5. **В `production-fast` вызов `with_profile(Profile::new(), Keep)` молча выключает `peak-retention` и `large-region`.** Документация обещает, что он не отличается от `SeferAlloc::new(Keep)`.
6. **Совет для контейнеров опасен:** README велит ставить `budget_bytes` равным лимиту контейнера, а это лимит на один поток, не на процесс.

Остатков `deep-magazine` в коде, манифестах и CI нет. Пробросы всех фич между крейтами сходятся.

### Что ломает совместимость и должно войти до выпуска 0.3.0

| Находка | Что сделать до 0.3.0 | Ломающее? |
|---|---|---|
| 21-1 | поднять версию `aligned-vmem` и требование к ней (решение владельца) | нет, но без этого выпуск невозможен |
| 21-2 | точный пин внутренних крейтов | нет, но после публикации уже не исправить |
| 21-3 | `#[non_exhaustive]` на типах настроек | да |
| 21-4 | убрать внутренние методы `AllocCore` из обычной сборки | да |
| 21-5 | имена, лишние экспорты, второй способ задать `decommit_cached_payload` | да |
| 19-1 | не прятать API при включении другой фичи | добавление API не ломает, но `non_exhaustive` на enum ошибки ломает |
| 19-2 | удалить или переименовать отвергнутые фичи | да |
| 19-3 | убрать чужую фичу из `aligned-vmem` до его публикации | да, если сделать после |
| 20-1 | решить судьбу двух пар ручек пула | да, если удалять |

---

## Details

Уверенность: «высокая» означает, что цепочка прочитана в коде целиком. Для каждой находки сначала искалось опровержение, результат указан.

### Тема 21. Публичный API и semver

#### 21-1. Высокая. Выпуск 0.3.0 упирается в уже опубликованный `aligned-vmem 0.2.0`

- **Где:** `crates/platform/aligned-vmem/Cargo.toml` (версия `0.2.0`), `Cargo.toml:1134` (требование `"0.2"`), `.github/workflows/release.yml:80-117`.
- **Что не так:** `aligned-vmem 0.2.0` опубликован 2026-08-23. В нём нет `advise_huge_pages`, `try_release`, `try_advise_huge_pages_range`, `resident_pages`, `mostly_resident`, `thp_madvise_mode`, `try_reserve_aligned_prefer_64k_pages`. Нет и фич `windows-64k-pages` и `large-cache-idle-release`. Проверено по тегу `aligned-vmem-v0.2.0` и по индексу crates.io. `sefer-platform` вызывает `advise_huge_pages` (`crates/platform/sefer-platform/src/os.rs:597`), то есть это касается и обычной `production`.
- **Второе:** в `release.yml` нет ни тега, ни пункта меню для `sefer-policy`, `sefer-alloc-core`, `sefer-registry`, `sefer-ghost`, `sefer-concurrent`. Без них `sefer-alloc` не опубликовать: `sefer-ghost` обязательная зависимость, остальные нужны фичам.
- **Пример:** `cargo publish -p sefer-alloc` не найдёт в реестре фичу `aligned-vmem/windows-64k-pages`.
- **Попытка опровергнуть:** `cargo publish` упадёт громко, сломанный пакет наружу не уйдёт. Поэтому это блокер, а не скрытая порча.
- **Уверенность:** высокая.
- **Известно ли:** карточка 24 в `docs/correctness-open-items/TRACKED_publish_readiness.md` описывает похожий пробел `release.yml` за август, для других крейтов. Про текущую версию `aligned-vmem` записи не нашёл.
- **Исправление:** по решению владельца поднять `aligned-vmem` до 0.2.1 и требование до `"0.2.1"` во всех манифестах. Одного `"0.2"` мало: чужой `Cargo.lock` может держать 0.2.0. Добавить пять крейтов в `release.yml`. Заодно устарел комментарий в `.github/actions/ci-aligned-vmem-gates/action.yml:272`: там сказано, что на crates.io лежит 0.1.0.

#### 21-2. Высокая. Внутренние крейты без обещаний совместимости подключены нестрогим требованием

- **Где:** `Cargo.toml:127, 1115, 1126-1129, 1164`; такие же строки в `crates/core/sefer-registry/Cargo.toml:92-97`, `crates/core/sefer-alloc-core/Cargo.toml:117-121`, `crates/core/sefer-segment/Cargo.toml:61-65`.
- **Что не так:** `"0.1"` означает «любая 0.1.x». При этом `crates/platform/sefer-platform/README.md:12-14` прямо говорит, что совместимость не обещана, а решение G0 (`docs/plans/2026-11-15-workspace-restructure-plan.md:189`) повторяет это для крейтов P1.
- **Пример:** выпущен `sefer-alloc 0.3.0`. Через месяц в `sefer-registry 0.1.1` меняется подпись скрытого метода. У пользователя `cargo update` берёт 0.1.1, и его сборка `sefer-alloc 0.3.0` перестаёт компилироваться. Хуже, если подпись та же, а смысл изменился: это код с `unsafe`.
- **Попытка опровергнуть:** можно обещать, что 0.1.x всегда совместима. Но через границу этих крейтов проходят десятки `#[doc(hidden)] pub` методов, и такое обещание противоречит их же README.
- **Уверенность:** высокая. **Известно ли:** не нашёл.
- **Исправление:** `version = "=0.1.0"` для `sefer-policy`, `sefer-segment`, `sefer-alloc-core`, `sefer-registry`, `sefer-platform`, `sefer-ghost`, `sefer-concurrent`, во всех манифестах, и выпускать их вместе. Добавить в README `sefer-alloc-core`, `sefer-registry`, `sefer-segment` ту же оговорку, что у `sefer-platform`: сейчас там написано только «independently publishable».

#### 21-3. Средняя, но срочная. Типы настроек нельзя расширять без поломки, а их поля стали публичными случайно

- **Где:** `crates/core/sefer-policy/src/large_cache_config.rs:269-415`, `crates/core/sefer-policy/src/small_segment_pool_config.rs:124-160`.
- **Что не так, три вещи:**
  1. Нет `#[non_exhaustive]`, все поля `pub`. Каждая новая ручка формально ломает пользователей.
  2. Часть полей появляется только вместе с фичей: `large_region` (`:410`), `windows_64k_pages_after_segments` (`:414`), `adaptive_pool_segments` и `adaptive_pool_byte_cap` (`:152, :159`). Фичи в Cargo складываются по всему графу, поэтому чужая зависимость может сломать ваш код.
  3. Комментарий `:249-268` говорит, что закрыть поля было бы «strictly larger break». Для выпущенных версий это неверно: в 0.2.1 поля были `pub(crate)`. Они были `pub(crate)` и перед коммитом `b43f25eab` (вынос в `sefer-policy`, 2026-11-15) и открылись в нём.
- **Пример:**
  ```rust
  // мой крейт включает только alloc-global + alloc-decommit
  let p = SmallSegmentPoolConfig { pool_segments: Some(8), pool_byte_cap: Some(32 << 20) };
  ```
  Стоит другой зависимости включить `production`, и здесь ошибка: не хватает двух полей.
- **Попытка опровергнуть:** для `LargeCacheConfig` с двумя десятками полей полный литерал маловероятен. Для `SmallSegmentPoolConfig` из двух полей он вполне естественен.
- **Уверенность:** высокая. **Известно ли:** факт «обычная публичная структура» записан в `docs/perf/P395_SMALL_SLOWPATH_RESEARCH.md` §6, но с выводом «закрывать нельзя». То, что в выпуске поля были закрыты, там не учтено.
- **Исправление (ломающее, до 0.3.0):** `#[non_exhaustive]` на `LargeCacheConfig`, `SmallSegmentPoolConfig`, `SeferConfig`, `SeferDenseConfig`, `ThpTuple`. То же для перечислений `LargeThpMode`, `ThpExtent`, `ThpOrigins`, `HugePagePolicyError`, `CachedPayloadDecommit`. Все поля уже задаются через builder. Поля и методы `large_region` и `windows_64k_pages_after_segments` сделать безусловными и бездействующими без фичи, как уже сделан `peak_retention_bytes` (`:406`).

#### 21-4. Средняя. В обычной `production` доступны около 30 внутренних методов `AllocCore`

- **Где:** `src/lib.rs:395` (`AllocCore` в корне крейта). Примеры методов в `crates/core/sefer-alloc-core/src/alloc_core/`:
  - `large/alloc_core_large_cache_eviction.rs:164` `evict_all`;
  - `alloc_core/mem/mem_impl.rs:58` `canonical_block_of`;
  - `small/alloc_core_small_magazine.rs:143, 189, 445, 576`;
  - `alloc_core/sidecar_drain.rs:406, 503, 571, 617, 694`;
  - `alloc_core/lifecycle_parts/lifecycle.rs:192, 249, 371`.
- **Что не так:** при выносе ядра в отдельный крейт (шаг P2.2) методы пришлось сделать `pub`. Их пометили `#[doc(hidden)]`, но не спрятали за `internals`. Описание `internals` в `Cargo.toml:657-659` обещает, что пользователь `production` получает только «intended stable surface», и само же говорит, что `doc(hidden)` границей API не является.
- **Пример:** с `features = ["production"]` компилируется
  ```rust
  let mut c = sefer_alloc::AllocCore::new(CachedPayloadDecommit::Keep).unwrap();
  c.evict_all();
  ```
- **Попытка опровергнуть:** я искал среди этих методов безопасные функции, через которые можно получить неопределённое поведение. Не нашёл: опасные объявлены `unsafe fn`, а `canonical_block_of` проверяет границы. Это вопрос совместимости, а не безопасности памяти.
- **Уверенность:** высокая. **Известно ли:** проверка `scripts/verify-internals-negative-boundary.mjs` смотрит только на `dbg_*`. Общая заметка про лишний `pub` есть в карточке 238, но не про этот случай.
- **Исправление (ломающее):** не отдавать `AllocCore` из корня без `internals` либо отдавать тонкую обёртку с пятью методами: `new`, `new_with_config`, `alloc` / `alloc_zeroed`, `dealloc`, `realloc`. Второй вариант дороже, но сохраняет тип, который был публичным в 0.2.1.

#### 21-5. Низкая, но дорогая после выпуска. Имена и лишние экспорты

- **`SeferConfig`** (`src/global/sefer_alloc/sefer_config.rs:47-55`): самое общее имя занято обёрткой отвергнутого прототипа `carve-first`. Настоящий общий тип называется `LargeCacheConfig`, хотя хранит также пул, депо, кэш маршрутов и huge pages. Предложение: назвать общий тип `SeferConfig`, а старое имя оставить псевдонимом.
- **`SeferConfig` и `SeferDenseConfig` нельзя совместить:** при обеих фичах `with_sefer_config` ставит dense-ручки в `false`, а `with_dense_config` ставит `carve_first` в `false` (`core.rs:500-520`, `sefer_config.rs:271-282`).
- **Три приставки для одного понятия:** `LargeThpMode`, `ThpExtent`, `HugePagePolicy`, `.huge_page_mode`.
- **Типы в корне, которые обычному пользователю некуда применить:** `LargeThpEstimator`, `LargeThpShare`, `LargeThpRequestGroup` (`src/lib.rs:399-401`). `LargeRegionStats` (`:397`) возвращает только метод за `internals` + `bench-internals`.
- **Обратный случай:** публичный метод `resolved_thp_tuple()` возвращает `ThpTuple`, которого в корне нет, поэтому назвать этот тип нельзя.
- **Два способа задать одно и то же:** `LargeCacheConfig::new(CachedPayloadDecommit)` и `.decommit_cached_payload(bool)` (`large_cache_config/decommit.rs:15`). Можно написать `new(Keep).decommit_cached_payload(true)`. Второй метод стоит убрать.
- **`resolved_*`** методы `LargeCacheConfig` тоже были `pub(crate)` до того же коммита. Из них `resolved_budget_bytes()` в `production` отвечает неверно, см. 20-4.
- **Уверенность:** высокая. **Известно ли:** часть про `&self` у одних методов и его отсутствие у других уже есть в карточке 235 (R6-T49), здесь не повторяю.

### Тема 19. Cargo features

#### 19-1. Средняя. Включение одной фичи убирает публичный API другой

- **Где и что пропадает:**
  - `numa-aware` убирает `HugePagePolicy`, `HugePagePolicyError`, `HugePagePolicySnapshot` (`src/lib.rs:406-408`) и методы `set_huge_page_policy`, `huge_page_policy` (`src/global/sefer_alloc/core.rs:577-642`);
  - `large-cache-adaptive` (входит в `production`) и `numa-aware` убирают `release_after_idle()` (`large_cache_config.rs:634-642`) и вариант `LargeCacheMode::IdleRelease` (`large_cache_mode.rs`, конец файла).
- **Пример:** библиотека A включает `alloc-global, alloc-decommit, large-cache-idle-release` и вызывает `.release_after_idle()`. Приложение включает `production`. Библиотека A перестаёт компилироваться, хотя её никто не менял.
- **Попытка опровергнуть:** исключение описано в README и в `Cargo.toml` как намеренное. Но описано поведение, а не то, что чужая зависимость ломает сборку. Cargo требует, чтобы фичи только добавляли.
- **Уверенность:** высокая. **Известно ли:** исключение известно, последствие для графа зависимостей не нашёл.
- **Исправление:** API оставлять всегда. Под `numa-aware` метод возвращает `Err(Unsupported)`; для этого `HugePagePolicyError` сначала нужен `#[non_exhaustive]`. Режим `IdleRelease` под адаптивным кэшем принимать, но разрешать в `Lazy` и сообщать об этом при чтении настроек.

#### 19-2. Средняя. Выпуск заморозит фичи, которые проект сам отверг

Всего ключей 48. Удалить фичу после выпуска значит сломать совместимость.

| Фича | Вердикт самого проекта |
|---|---|
| `free-route-bank-first` | NO-GO (`docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS.md:74`); не действует вместе с `free-lane-own-bank` |
| `carve-first` | «NO-GO as a knob or a default» (`docs/perf/P336_CARVE_FIRST_PROTOTYPE.md:9`) |
| `large-dense-levers` | ручки «closed as non-levers» (rustdoc `large_dense.rs`, P615) |
| `medium-classes-wide`, `virgin-zero-skip` | NO-GO для `production` (`docs/FEATURE_PROMOTION_STATUS.md`) |
| `exact-object-proto` | прототип: все запросы до 16 B уходят в системный аллокатор (`src/global/exact_object/narrow.rs:27-34`) |
| `numa-aware-mock`, `lazy-commit-fault-injection`, `page-map-diag` | только для тестов |
| `alloc-lazy-commit` | псевдоним двух других |

- **Уверенность:** высокая в фактах, решение за владельцем. **Известно ли:** правило 3 о `dbg`-хуках в `CLAUDE.md` требует пересматривать хук вместе с NO-GO; для самих фич такого пересмотра не нашёл.
- **Исправление (ломающее):** отвергнутые удалить вместе с кодом и строками матрицы CI. Те, что нужны для опытов, переименовать в `unstable-*` или перевести на `--cfg`, как уже сделано с mock-бэкендами.

#### 19-3. Низкая, но до публикации `aligned-vmem`. В общем крейте торчит чужая фича

- **Где:** `crates/platform/aligned-vmem/Cargo.toml:171-182`, фича `large-cache-idle-release`.
- **Что не так:** `aligned-vmem` это крейт общего назначения про виртуальную память. Фича с именем политики чужого кэша меняет в нём только формат диагностических событий под `bench-internals`. План (`docs/plans/2026-11-15-workspace-restructure-plan.md:193-195`) говорит, что API этого крейта не должен обрастать внутренностями аллокатора. В опубликованной 0.2.0 её нет, значит ещё можно убрать бесплатно.
- **Исправление:** писать причину освобождения всегда под `bench-internals` и удалить фичу. **Уверенность:** высокая.

#### 19-4. Низкая. Список «фич, меняющих аллокатор» неполон, цена `numa-aware` не названа

- **Где:** `README.md:3270-3290`, `README.md:2104`, `docs/INTEGRATION.md:40`.
- **Что не так:** README перечисляет четыре фичи, которые меняют поведение глобального аллокатора: `exact-object-proto`, `virgin-zero-skip`, `hardened`, `bench-internals`. На деле так действуют и другие:
  - `peak-retention`: до 768 MiB сверх обычного на процесс;
  - `small-lane-batch`: +34 688 B на слот кучи;
  - `misuse-checks`: отключает компактный префикс, это 256 KiB на сегмент;
  - `large-region`, `dense-large-huge`, `windows-*`, `medium-classes`, `exact-span-large`, `numa-aware`.
- **Отдельно:** `INTEGRATION.md` советует `production` + `numa-aware` для многосокетных серверов. Рядом не сказано, что это выключает huge pages, которые на Linux включены по умолчанию.
- **Уверенность:** высокая. **Известно ли:** частично, карточка 234; там те же четыре фичи.
- **Исправление:** дополнить список и строку `numa-aware`. Не ломает.

#### 19-5. Низкая. `production-fast` не проверяется на MSRV и macOS

- **Где:** `.github/actions/ci-msrv/action.yml:7, 10`, `.github/actions/ci-msrv-runtime-windows/action.yml:7`, `.github/actions/ci-test-macos/action.yml:8`, `.github/actions/ci-test-windows/action.yml:59, 75`.
- **Что не так:**
  - на Rust 1.93 корневой крейт собирается с `--all-features` и с `production`. Но `--all-features` включает `hardened`, `numa-aware`, `exact-span-large`, а они вырезают почти весь код `production-fast`. Это написано в самой матрице: `scripts/check-matrix-optin.mjs:85, 119, 136, 178, 260, 273`. Значит, этот код на 1.93 не компилируется ни разу;
  - на macOS строки с `production-fast` нет;
  - на Windows он собирается только вместе с `internals bench-internals`, не так, как у пользователя. На Linux чистый `production-fast` видит только еженедельный `cargo hack`.
- **Уверенность:** высокая в отсутствии строк; доказательств, что сборка сломана, нет.
- **Исправление:** добавить `cargo +1.93 check --features production-fast` на Linux и Windows и такой же `check` на macOS.

#### 19-6. Низкая. `debug_assertions` проверяется в каждом крейте отдельно

- **Где:** `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:107-126, 201-228`; `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:394-421`.
- **Что не так:** байт состояния блока пишет `sefer-segment`, а сверяет `sefer-registry`, каждый по своему `cfg(debug_assertions)`. Cargo позволяет задать его для отдельного пакета.
- **Пример:**
  ```toml
  [profile.dev.package.sefer-segment]
  debug-assertions = false
  ```
  Тогда байт не пишется и читается как 0, а `sefer-registry` считает каждое освобождение ошибкой и молча его отбрасывает. Память течёт. Обратное сочетание безвредно.
- **Попытка опровергнуть:** нужна настройка профиля для внутреннего крейта, это редкость. Настройка для `"*"` или только для `sefer-alloc` к этому не ведёт.
- **Уверенность:** высокая по коду, не запускалось. **Известно ли:** не нашёл.
- **Исправление:** в `sefer-registry` и `sefer-alloc-core` поставить compile-time `assert!`, что их `cfg!(debug_assertions)` совпадает с константой из `sefer-segment`. Не ломает.

#### 19-7. Низкая. Устаревшие строки о фичах

- `README.md:110`: `windows-large-64k-pages` «in no bundle»; `Cargo.toml:409`: `windows-large-spans` «In no bundle». Обе с сегодняшнего дня в `production-fast`.
- Число ключей: `README.md:2149-2150` говорит 47, `:2175` говорит 46, `:2178` говорит 48. Верно 48.
- «Восемь фич `production`»: `README.md:2153`, `Cargo.toml:540`, `docs/USER_FLAGS_AUDIT.md:140, 170, 178`. Верно девять.
- `README.md:715`: список фич «без адаптивного кэша» не содержит `compact-segment-prefix`.
- `docs/FEATURE_PROMOTION_STATUS.md:34-36`: состав `production` с удалённой `class-aware-dirty`. Нет строк для `carve-first`, `large-dense-levers`, `free-route-bank-first`, `exact-object-proto`, `large-cache-idle-release`, `misuse-checks`, `lazy-commit-fault-injection`.
- «64-slot magazine»: `scripts/check-matrix-optin.mjs:177, 187`, `docs/USER_FLAGS_AUDIT.md:112`. Теперь 128 для 16..144 B.
- `README.md:47-59`: абзац «Known defect» вклеен в середину предложения раздела Install, фраза разорвана.
- `docs/INTEGRATION.md:70`: «a code change, no recompile needed». Настройки задаются при компиляции. `:125-131`: «exactly one decay step» и «`Lazy` is currently the only variant» устарели.
- `Cargo.toml:39-40`: docs.rs строит только `production`, поэтому `LargeRegionConfig` и ручки Windows там не видны, хотя README их рекламирует.

### Тема 20. Настройки

#### 20-1. Средняя. В `production` ручки `pool_segments` и `pool_byte_cap` действуют только как «0 = выключить»

- **Где:** `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs:232-257`, `.../alloc_core/lifecycle_parts/lifecycle.rs:318-337`.
- **Что не так:** с фичей `small-pool-adaptive` решение «оставить пустой сегмент» сравнивает счётчик только с адаптивной целью. Базовый предел `pool_cap` читается лишь в сборке без этой фичи (`:238-239`). Цель стартует с 1, а не с 4 (`lifecycle.rs:336`). От базовых ручек остаётся проверка на ноль.
- **Примеры для `production`:**
  - `.pool_segments(8).pool_byte_cap(32 << 20)` ведёт себя так же, как настройки по умолчанию. Это рецепт README «для низкой задержки» (`README.md:2462-2478`) и правило большого пальца (`:2539-2542`);
  - `SmallPoolPolicy::Throughput` (`README.md:265`, обещано около 22 % времени) равен `Default`;
  - `.pool_segments(8).adaptive_pool_segments(0)` полностью выключает пул. Человек, скорее всего, хотел «8 без адаптации».
- **Почему тест не ловит:** `tests/small_segment_pool.rs:180` (`paired_knob_promotion_is_not_a_noop`) читает `dbg_pool_cap()`, то есть сохранённое число, а не действующий предел.
- **Попытка опровергнуть:** README предупреждает, что базовые ручки не ограничивают адаптивный потолок. Но он же говорит, что они задают «baseline retention». Все чтения `pool_cap` я просмотрел: такого базового удержания в коде нет.
- **Уверенность:** высокая. **Известно ли:** как «потолок не ограничивают» да (коммит `32b9386ef`, README); как «не делают ничего» не нашёл.
- **Исправление, на выбор владельца:** (а) одна пара ручек, которая и есть предел во всех сборках; вторую удалить (ломающее, рекомендую до 0.3.0); (б) сделать базовое значение нижней границей адаптивной цели (меняет поведение, нужен замер); (в) минимум: честно переписать README, rustdoc и `SmallPoolPolicy`.

#### 20-2. Средняя. `Profile` в `production-fast` молча выключает два ускорения

- **Где:** `crates/core/sefer-policy/src/policy/profile.rs:302-310`; `.../large_cache_config/knobs/peak_retention.rs:28-38`; `.../large_region/builder.rs:62-68`.
- **Механизм:** `Profile::to_config` всегда записывает `pool_segments(4)` и `pool_byte_cap(16 MiB)`, даже для `Default`. `peak-retention` считает любую явную ручку пула желанием пользователя и выключается. `large-region` в режиме `Auto` требует ненулевой `peak-retention` и выключается следом.
- **Пример:** `SeferAlloc::with_profile(Profile::new(), CachedPayloadDecommit::Keep)` с `production-fast`. README (`:241-244`) обещает «byte-identical» с `SeferAlloc::new(Keep)`, rustdoc (`src/global/sefer_alloc/core.rs:553-558`) обещает «the same effective settings».
- **Следствие:** `SmallPoolPolicy::Throughput`, предложенный как более быстрый, здесь уменьшает удержание памяти.
- **Попытка опровергнуть:** в `production` без `peak-retention` разницы нет. Тест `tests/profile.rs:36` сравнивает только пул и decay, поэтому не видит её.
- **Уверенность:** высокая. **Известно ли:** не нашёл.
- **Исправление:** для осей `Default` не писать поля. В тест добавить сравнение `resolved_peak_retention_bytes()` и `resolved_large_region()`. Не ломает.

#### 20-3. Средняя. Совет для контейнеров ведёт к превышению лимита памяти

- **Где:** `README.md:735` («Set to your container's RSS limit»), `docs/INTEGRATION.md:98-101` и `:205-245`.
- **Что не так:** `budget_bytes` действует на одну кучу, то есть на один поток. В примере контейнер с лимитом 512 MiB, `budget_bytes(512 MiB)` и четыре рабочих потока tokio. Только большие блоки в кэше могут занять до 4 × 512 MiB, плюс главный поток.
- **Чего ещё нет в примере:** пул малых сегментов может вырасти до 256 MiB на кучу.
- **Попытка опровергнуть:** слова «per shard» в тексте есть, и `README.md:791-815` советует складывать худший случай по потокам. Но именно строка-рекомендация и рабочий пример говорят обратное, а копируют их.
- **Уверенность:** высокая. **Известно ли:** умножение на число потоков известно, ошибка примера нет.
- **Исправление:** «лимит контейнера / число потоков, минус запас». Дополнить пример `adaptive_pool_*`, `depot_budget_bytes` и вызовом `trim_current_thread()`. Не ломает.

**О значениях по умолчанию:**

- **Большой сервер:** разумны.
- **Малый контейнер:** нет. Бюджет кэша не ограничен, пол 256 MiB на поток, пул до 256 MiB на поток, лимит cgroup не учитывается. Профиль `LowHeadroom` опускает только пол. Предлагаю готовую настройку вроде `LargeCacheConfig::low_memory(choice)`. Добавление не ломающее.
- **Windows:** в `production` большой блок занимает не меньше 4 MiB подтверждённой памяти. Это честно описано, лечит `windows-large-spans` в `production-fast`.

#### 20-4. Низкая. Описание бюджета кэша расходится с кодом, `DiverseTurnover` ничего не меняет

- **Где:** `large_cache_config.rs:497-508` и `:186-201`; `crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_adaptive.rs:314-324`.
- **Что не так:** rustdoc говорит, что без явного значения бюджет равен 256 MiB и кэш «always budget-bounded». В `production` код возвращает «без лимита». README (`:2393`) описывает это верно. Публичный `resolved_budget_bytes()` тоже отвечает `Some(256 MiB)`.
- **`LargeCachePolicy::DiverseTurnover`:** даёт ту же настройку, что `Default` (`profile.rs`, `headroom_bytes`). При этом `README.md:285-330` обещает для него ограничение около 248 MiB на кучу. В `production` этого ограничения нет.
- **Уверенность:** высокая. **Исправление:** поправить rustdoc; вариант `DiverseTurnover` удалить до 0.3.0 (ломающее) или заставить ставить `budget_bytes`.

#### 20-5. Низкая. `LargeCacheConfig::large_dense` в `production-fast` выключает более новые механизмы

- **Где:** `large_cache_config/large_dense.rs`, последние 20 строк; `large_region/builder.rs:62-68`; `lifecycle.rs:283-287`.
- **Что не так:** набор задаёт бюджет, пул и huge pages явно. Любая из этих ручек выключает `peak-retention`, `large-region` в режиме `Auto` и ворота `dense-large-huge`. В `production-fast` настройка «для плотных больших блоков» отключает то, что сделано для них же.
- **Косвенные числа:** `production-fast` с `large-region` 1.0044 от времени mimalloc (P654), этот набор 1.0754..1.1021 (P615). Замеры на разных машинах, прямого сравнения нет.
- **Уверенность:** высокая в механизме, средняя в том, что итог медленнее. **Исправление:** предупреждение в rustdoc и README, сравнить обе настройки в одном задании.

#### 20-6. Низкая. Отброшенные общие на процесс настройки нигде не видны

- **Где:** `lifecycle.rs:265, 273`; `crates/core/sefer-registry/src/registry/heap_core/core.rs:451, 501`; `crates/core/sefer-segment/src/segment/segment_route/route_state/route_pin_cache.rs:212-219`.
- **Что не так:** `huge_page_after_segments`, `windows_64k_pages_after_segments` и `route_pin_cache_slots` принимает первый конфиг в процессе. Более поздний другой конфиг отбрасывается, результат публикации игнорируется (`let _ =`). Для пула и THP счётчики конфликтов есть, для этих трёх нет.
- **И ещё:** действующие значения можно прочитать только с `internals` + `bench-internals`. Обычная сборка не узнает, что `peak_retention_bytes(16 MiB)` округлилось до нуля.
- **Попытка опровергнуть:** при одном `static` конфликтов не бывает. Для `route_pin_cache_slots` README прямо говорит, что счёта нет.
- **Известно ли:** частично, карточка 235. **Исправление:** добавить поле в `AllocStats` (он уже `#[non_exhaustive]`) и публичный метод «действующие настройки». Не ломает.

### Что проверено и чисто

- **Пробросы фич.** Скриптом-моделью правил Cargo пройдены все 47 корневых фич (без `default`) и все 1081 пара. Во всех внутренних крейтах включается то же, что в корне. Исключение одно: чистый псевдоним `alloc-lazy-commit`.
- **Имена в `cfg`.** Все фичи в `cfg` корня и крейтов `crates/core` объявлены в их манифестах.
- **`deep-magazine`.** В коде, `Cargo.toml` и CI не осталось. Имя живёт в названиях двух тестов, в id строк матрицы и в истории.
- **Условия `cfg`** для девяти фич набора `production-fast` между крейтами согласованы.
- **Крайние значения.** Ноль, очень большие и противоречивые числа не приводят к панике. Просмотрены `decay_rate_percent`, `depot_budget_bytes`, `route_pin_cache_slots`, `huge_page_after_segments`, `windows_64k_pages_after_segments`, `peak_retention_bytes`, все поля `LargeRegionConfig`, оба предела пула. Округления описаны.
- **`SeferAlloc`** в сборке `production` не отдаёт `dbg_*`. `AllocStats` расширяем, набор полей не зависит от фич.
- **Безопасные функции с сырыми указателями**, доступные через корень без `internals`: таких, которым обязательно быть `unsafe`, не нашёл.

## Not verified

- Ничего не компилировалось. «Не компилируется» и «компилируется» в примерах выведены из текста кода.
- Тройки фич и все сочетания для Windows и macOS проверены только чтением нескольких мест. Не проверены, например, `medium-classes` + `small-lane-batch` + `class-run-records` и `production-fast` + `exact-span-large` на Windows.
- Полное сравнение API 0.2.1 и 0.3.0 не делалось, смотрел только настройки и корневые экспорты.
- API крейтов `sefer-region`, `sefer-concurrent`, `numa-shim`, `size-classes`, `tagged-index-stack` не разбирал. `sefer-alloc-api` прочитан, замечание одно: он назван unpublished, но `publish = false` в нём нет.
- Не проверял, как выглядит страница docs.rs.
- Результаты реальных прогонов CI, включая еженедельный `cargo hack`, не смотрел.
- «Известно ли» проверено поиском по индексам и обзорам, а не сплошным чтением всех файлов `docs/reviews/`.

## Next steps

1. **Решения владельца до 0.3.0:** версия `aligned-vmem` (21-1), точный пин (21-2), `#[non_exhaustive]` (21-3), судьба `AllocCore` (21-4), список удаляемых фич (19-2), одна или две пары ручек пула (20-1).
2. **Дешёвые правки без спора:** `Profile` (20-2), пример для контейнера (20-3), фича в `aligned-vmem` (19-3), строки CI для MSRV и macOS (19-5), устаревшие тексты (19-7).
3. **Проверить в CI:** тест на равенство `with_profile(Profile::new(), Keep)` и `new(Keep)` в `production-fast`; тест, что `pool_segments(8)` меняет реальное число удержанных сегментов в `production`; `cargo publish --dry-run` для всей цепочки крейтов.
4. **Завести карточки** в `docs/CORRECTNESS_OPEN_ITEMS.md` для 21-1, 21-2, 21-3, 21-4, 20-1, 20-2 и дополнить карточки 234 и 235.
