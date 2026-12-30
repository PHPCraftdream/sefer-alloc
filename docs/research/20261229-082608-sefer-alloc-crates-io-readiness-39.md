# #39 — Публикация sefer-alloc глазами потребителя, 0f327542d

## Key points

1. **P0, факт: штатная публикация 0.3.0 из этой ревизии заблокирована проверкой CHANGELOG.** Та же проверка остановит выпуск четырёх внутренних зависимостей из этого дерева. Это вывод о workflow, не о наличии пакетов в реестре.
2. **P0, до подтверждения совместимости: локальный `aligned-vmem 0.2.0` содержит API из Unreleased, а зависимости допускают `0.2.0`.** Особенно важны `try_release` и feature `windows-64k-pages`. Проверить первый совместимый артефакт и нижние границы. Состояние crates.io неизвестно.
3. **P1: проверить именно внешний проект с `production`.** Текущий dry-run не запрашивает этот набор, а тесты `production` выполняются в workspace. Явного неверсированного пути в обычных зависимостях или явно отсутствующего исходника в упаковке не обнаружено.
4. **Отдельное решение о готовности:** README прямо не даёт release GO и описывает известную проблему P1-box. Успех упаковки не снимает эти ограничения.

## Details

### 1. Что точно остановит release.yml

1.1. `Cargo.toml:2–8`, `CHANGELOG.md:21`: версия `0.3.0`, заголовок `## [0.3.0] (unreleased)`. Для реального выпуска `.github/workflows/release.yml:304–325,340–364` требует ровно один заголовок с версией и отвергает `unreleased` без учёта регистра. Проверка пропускается при dry-run. Она не проверяет формат даты: просто заголовок с номером без даты сам по себе не блокер.

1.2. `crates/platform/sefer-platform/CHANGELOG.md:5` содержит только `## [Unreleased]` вместо секции `0.1.0`; `crates/core/sefer-segment/CHANGELOG.md:5`, `crates/core/sefer-alloc-core/CHANGELOG.md:5`, `crates/core/sefer-registry/CHANGELOG.md:5` помечают `0.1.0` как `unreleased`. Для выпуска этих пакетов через тот же workflow из данного дерева проверка также не пройдёт. Если нужный совместимый артефакт уже доступен, сам по себе локальный CHANGELOG зависимости не проверяется при выпуске корня.

1.3. `crates/core/sefer-alloc-api/CHANGELOG.md:5` тоже `unreleased`, но направление противоположно: `crates/core/sefer-alloc-api/Cargo.toml:3–5,27` требует `sefer-alloc 0.3`, `default-features = false`, `alloc-global`. Это отдельный адаптер Rust 1.100, не обязательное условие разрешения корня. README называет его ещё не опубликованным (`README.md:1044–1048,1088`), но `publish = false` у него нет, выпуск предусмотрен (`.github/workflows/release.yml:107,133`). Не путать с исключением из CI: `scripts/release-ci-guard.mjs:24,63` упоминает проверки адаптера.

### 2. Граф для crates.io

2.1. `Cargo.toml:100–106,117–121,1037–1105`: workspace с resolver 2. У корня нет `publish = false`. В обычных и целевых локальных зависимостях есть версия напрямую либо через `workspace = true` (`sefer-platform`). После удаления `path` важны номера и features реестра. Не путать возможность разрешить optional/целевое ребро при подготовке выпуска с тем, что оно компилируется у каждого потребителя. Безусловные локальные зависимости корня — `sefer-region 0.2` и `sefer-ghost =0.1.0`; `tagged-index-stack 0.1` — **обычная** зависимость под `cfg(loom)`, не dev. `sefer-concurrent`, `sefer-platform`, `sefer-policy`, `sefer-segment`, `sefer-alloc-core`, `sefer-registry` закреплены точно `=0.1.0`. Другой патч не удовлетворяет такому требованию.

2.2. Один допустимый порядок подготовки **нужных, ещё не доступных совместимых версий**, включая опциональные ветви:

1. `aligned-vmem`, `sefer-region`, `sefer-ghost`, `sefer-concurrent`, `size-classes`, `once-ptr-cell`, `tagged-index-stack` — без взаимных обязательных локальных рёбер.
2. `sefer-platform`, `sefer-policy`, `numa-shim` после `aligned-vmem` (`crates/platform/sefer-platform/Cargo.toml:51`, `crates/core/sefer-policy/Cargo.toml:61`, `crates/platform/numa-shim/Cargo.toml:63`).
3. `sefer-segment` после платформы, policy, ghost, size-classes и vmem (`crates/core/sefer-segment/Cargo.toml:63–67`).
4. `sefer-alloc-core` после segment, policy, platform и ветвей vmem/NUMA (`crates/core/sefer-alloc-core/Cargo.toml:103–107`).
5. `sefer-registry` после core, segment, platform, ghost, once-ptr-cell и vmem (`crates/core/sefer-registry/Cargo.toml:78–83`). `once-ptr-cell` здесь транзитивен, вопреки комментарию `.github/workflows/release.yml:45–52` о прямой зависимости корня.
6. `sefer-alloc`, затем отдельно при необходимости `sefer-alloc-api`. Выпуск по одному пакету, не автоматическая сортировка графа (`.github/workflows/release.yml:7–9,75–79,593–601,619–629`).

2.3. `Cargo.toml:1107,1134,1142,1149,1157`: `malloc-bench-rs`, `globalalloc-model`, `proc-memstat`, `proc-probe` — path-only dev-dependencies, не должны попасть в нормализованный манифест потребителя. Это не запрет их самостоятельной публикации; для `proc-probe` сначала нужен `proc-memstat` (`crates/platform/proc-probe/Cargo.toml:30`). Действительно локальны `crates/verify/ghost-lint/Cargo.toml:8` и тестовые fixtures, например `crates/primitives/tagged-index-stack/tests/compile_fail/array_index_stack_capacity_default/Cargo.toml:9–12`; последние исключены из упаковки родителя (`crates/primitives/tagged-index-stack/Cargo.toml:20–24`).

### 3. Риск расхождения версий и локального API

3.1. **Факты.** `crates/platform/aligned-vmem/Cargo.toml:3,61` — `0.2.0`, feature `windows-64k-pages`. В `crates/platform/aligned-vmem/CHANGELOG.md:7,24–35,94` новые операции перечислены выше отдельной секции `0.2.0`. `crates/platform/sefer-platform/src/os.rs:285,666,711` вызывает `try_reserve_aligned_prefer_64k_pages` и `try_release`; `crates/core/sefer-alloc-core/src/alloc_core/config/dense_large_gate.rs:159,216` использует `windows_64k_pages_available`. При этом требования `0.2` допускают `0.2.0` (`Cargo.toml:1075`, `crates/platform/sefer-platform/Cargo.toml:51`, `crates/core/sefer-alloc-core/Cargo.toml:103`). `Cargo.toml:34,371,585` включает Windows-feature в docs.rs и `production-fast`, но не в обычный `production` напрямую. Проброс: `crates/core/sefer-alloc-core/Cargo.toml:25`, `crates/platform/sefer-platform/Cargo.toml:33`.

3.2. **Условный вывод.** Если доступный потребителю `aligned-vmem` не предоставляет требуемую feature, возможен отказ разрешения версий; если отсутствуют используемые символы — ошибка компиляции соответствующего пути. Наличие более свежего совместимого патча не проверяет нижнюю границу при старом lockfile. Локальный CHANGELOG — сигнал для сверки, не доказательство состава конкретного `.crate`. Аналогично сверить все точные `=0.1.0`: если номер уже занят отличающимся артефактом, потребуется согласованное решение по версиям и всем входящим рёбрам, а не повторная загрузка того же номера.

### 4. Упаковка, MSRV и docs.rs

4.1. `Cargo.toml:9–27` ограничивает содержимое корня `src/**/*.rs`, README, CHANGELOG, SECURITY и двумя лицензиями. Эти файлы присутствуют в Git. Отдельные workspace crates не должны вкладываться в корневой архив. В `src/` корня не найдено `include!`/`include_str!`/`include_bytes!` с зависимостью от выброшенных файлов. У зависимостей важны не только `.rs`: `crates/containers/sefer-region/src/lib.rs:36` и `src/region.rs:173` этого пакета включают `invariants.md`; `crates/core/sefer-policy/src/large_cache_config.rs:376–379,550,614` включает Markdown из `large_cache_config/docs/`; `crates/platform/aligned-vmem/src/os/unix.rs:408` включает `release/legacy.rs`. Файлы есть в Git внутри соответствующих пакетов, корневой `include` на них не распространяется. Относительные ссылки README, например `README.md:1159,1192`, не заменяют содержимое репозитория в распакованном архиве; это не compile-time зависимости.

4.2. MSRV корня 1.93 совпадает с `README.md:11` и `Cargo.toml:8`. Платформа, segment, core и registry тоже указывают 1.93 (строка 5 их `Cargo.toml`); `sefer-region`, `aligned-vmem`, policy и ghost — 1.88. Отдельный адаптер 1.100 не повышает MSRV потребителя корня. `.github/actions/ci-msrv/action.yml:6–43` содержит проверки 1.93 для all-features, `production-fast` и выделенных пакетов, не доказательство сборки опубликованного графа в новом проекте.

4.3. `Cargo.toml:33–34` — docs.rs с defaults и `production,large-region,windows-64k-pages`, не `--all-features` и не точный `production-fast`. `large-region` дополнительно активирует `dense-large-huge`, `peak-retention` (`Cargo.toml:604`). `.github/workflows/ci.yml:864–870` отдельно проверяет all-features и извлечённый из metadata набор docs.rs с `-D warnings`. Это корректное различение, но workspace-проверка не подтверждает docs.rs из архива. В `.github/workflows/release.yml:568–590,593–601,629` тесты `production`/`production internals` идут в workspace, `cargo publish --dry-run` без features проверяет по умолчанию не глобальный аллокатор, а фактическая загрузка — `--no-verify` после этого шага.

### 5. Инструкции и границы для потребителя

5.1. `README.md:25–44,66–88`: TOML `sefer-alloc = { version = "0.3", features = ["production"] }` согласован с манифестом. CLI `cargo add sefer-alloc --features production` не закрепляет линию 0.3; для равнозначности после подтверждения публикации указать `cargo add sefer-alloc@0.3 --features production`. До этого раздел Install не доказывает доступности 0.3. `SeferAlloc::new(CachedPayloadDecommit::Keep)` соответствует `src/global/sefer_alloc/core.rs:229`; выбор `Keep`/`Release` обязателен. Для автономного обслуживания требуется отдельно вызвать и обработать `SeferAlloc::start_maintenance()`.

5.2. `Cargo.toml:173–174,186,220,266,574`: default = `std` для хранилища, не глобальный аллокатор. `default-features = false` для `no_std + alloc` относится к Region, не к `production`, который транзитивно включает `std`. `alloc-global` подразумевает `alloc-xthread`, но сам не заменяет `production`: без `alloc-decommit` README предупреждает об исчерпании слотов (`README.md:44–50,822–829`). `src/lib.rs:267–268` запрещает `alloc-core` на не-64-битных платформах; `experimental` требует `std` и 64-битных атомиков. Границы поддержки ОС и ограниченное покрытие musl — `README.md:860–884`.

5.3. `README.md:19–21,38–39,52–58` прямо оставляет приёмку terminal-sidecar открытой и описывает P1-box как известный принятый дефект по моделям Miri, не как подтверждённый нативный сбой. Перед объявлением готовности нужен отдельный вердикт; не называть результат Miri-clean.

## Not verified

Только локальное чтение Git по `0f327542d`. Не проверены наличие, владельцы, доступность и содержимое версий crates.io, состояние docs.rs, CI, принадлежность SHA ветке main, реальные архивы и нормализованные манифесты, компиляция и выполнение примеров. Никаких запусков Cargo, скриптов, сетевых запросов или изменений проекта.

## Next steps

1. Сверить доступные артефакты и требуемые API/features, особенно `aligned-vmem`, затем точные pins. Согласовать номера до датирования CHANGELOG. Не считать README или badges доказательством публикации.
2. Для реально выпускаемых пакетов подготовить по одной актуальной датированной секции, закрыть решение по terminal-sidecar и явно сохранить ограничения P1-box. Проверить допуск SHA в main и CI (`.github/workflows/release.yml:199–205,397–423`).
3. В разрешённом релизном CI проверить списки файлов, нормализованные манифесты и внешний проект без workspace/path/patch с чистым и минимально совместимым разрешением зависимостей. Матрица: default, без defaults, `production` с примером README на 1.93, `production-fast`, точные docs.rs features; отдельно Windows для Windows-путей. Проверять по графу снизу вверх, перед следующим уровнем подтверждать доступность нужных версий. Адаптер — последним и только если входит в объём релиза.
