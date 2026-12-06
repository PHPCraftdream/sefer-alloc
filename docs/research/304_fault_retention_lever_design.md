# 304 — дизайн-отчёт: рычаг удержания fault/pages на холодных пустых малых сегментах (fault-retention lever)

Статус: **design, measurement-only**. Документ не меняет код, фичи и дефолты. Все ссылки — на файлы и строки
текущего worktree (ветка задачи #304), все числа — только из открытых локальных отчётов/кода. Оценки —
только о направлениях эффектов, не о величинах; неопределённость оговорена явно в каждом разделе.

---

## 1. Факты P288 / P290 / P292

### 1.1 P288 — стоячее сравнение с mimalloc (`docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md`)

- Медианные peak RSS отношения Sefer / mimalloc (та же таблица, строки 51–57):
  `grow64` 1.122, `grow1k` 1.074, `growmix` 1.123, `regrow` 1.123 (рост: RSS Sefer **выше**),
  `large` 0.430, `wild` 0.283, `phase` 0.574 (в `wild`/`phase`/`large` RSS Sefer **ниже**).
- Времена (paired, 7 раундов ABBA, 95% интервалы, строки 51–57): `grow1k` 1.060, `phase` 1.091,
  `grow64` 1.247, `growmix` 1.252, `regrow` 1.268, `wild` 1.275, `large` 0.699.
- Абсолютные медианы RSS, MiB (строки 51–57): `wild` Sefer 119 против mimalloc 421; `phase` 314 против 547.
- Сам отчёт прямо фиксирует: размер разрывов измерен, **причина не установлена** (строки 18–32,
  особенно пункт 5 — отсылка к P292 как к первому разложению на `16887217`+).

### 1.2 P292 — разложение шести G1-разрывов (`docs/perf/P292_G1_DECOMPOSITION.md`)

- Процесс CPU ratio Sefer / mimalloc, scale 1, 15 ABBA-повторов (таблица, строки 79–85):
  `grow64` 1.192, `grow1k` 1.030 (интервал содержит 1), `growmix` 1.311, `regrow` 1.265,
  `wild` 1.270, `phase` 1.130, `large` 0.679.
- **Minor faults ratio** (та же таблица, колонка 6, строки 79–85): `wild` **12.403**, `phase` **8.809**,
  `large` 5.650, `growmix` 1.504, `regrow` 1.393, `grow1k` 1.625, `grow64` 1.091.
  Это **не** «отношения медиан по 15 запускам»: per P292 §1, строки 51–54, на каждую из 15 парных
  реплик берётся отношение **средних двух запусков** каждой руки (ABBA/BAAB), затем — геометрическое
  среднее paired ratios с 95% t-интервалом по логам (14 d.f.). Официальная таблица (строки 77–85) —
  авторитетный источник; сырые per-arm медианы ниже — вспомогательные, не замена ratio-статистике.
- Peak RSS ratio (строки 83–85): `wild` 0.283, `phase` 0.574 — согласуется с P288.

**Сырые per-arm медианы на scale 1** (вычислены из `docs/perf/p292/native.jsonl.gz`, n=30 процессных
записей на arm на сценарий; это **per-arm сырые медианы, не P292 paired ratios** и без атрибуции
P292-отчёта):
| сценарий | rusage.minflt Sefer / mi | rusage.utime_s Sefer / mi | rusage.stime_s Sefer / mi | rusage.maxrss_kib Sefer / mi | anon_huge_peak MiB Sefer / mi |
|---|---|---|---|---|---|
| phase | 7026 / 797 | 0.356403 / 0.325764 | 0.038565 / 0.026015 | 321358 / 559842 | 296 / 542 |
| wild | 9078 / 732 | 0.097156 / 0.073912 | 0.025833 / 0.020975 | 121946 / 430824 | 88 / 416 |
| grow1k | 4393.5 / 2703.5 | 0.022022 / 0.026065 | 0.062391 / 0.055248 | 1146072 / 1066876 | 1104 / 1030 |
| regrow | 8564 / 6150 | 0.107804 / 0.083679 | 0.045473 / 0.038045 | 676686 / 602786 | 636 / 570 |
| large | 4404 / 779 | 0.002013 / 0.004023 | 0.041645 / 0.059878 | 540446 / 1257548 | 510 / 1224 |

Эти медианы minflt — **агрегатные per-arm числа, а не отношения**; официальная ratio-таблица P292
(строки 77–85) остаётся авторитетом для сравнения рук.
- `AnonHugePages` на пике 416 MiB (mimalloc) против 88 MiB (Sefer) в `wild` (§0 п.5, строки 36–37):
  у Sefer в `wild` гигантских страниц мало — RSS мал, а fault-поток относительно велик.
- **Неизвестная причинность, явно:** §0 п.3, строка 28 — «Whether these misses carry the time gap is
  **not established** here: no hardware counter exists on the runner»; §3, строки 320–327 — никаких
  каузальных утверждений о simulated misses, одном runner CPU и одном THP-режиме. Сырой P292
  **не может атрибутировать** источник fault'ов: измерение — процессное `wait4`-чтение
  (`minflt` ребёнка), без разбиения по источнику (§1 п.1, строки 51–54).
- Дополнительно: в `wild`/`phase` инструкции НЕ объясняют разрыв (Ir ratio 1.076 / 0.995 против
  CPU 1.270 / 1.130, строки 18–21), т.е. кандидаты — время-на-инструкцию (misses/TLB), но это не доказано.

### 1.3 P290 — Large no-THP lever (`docs/perf/P290_LARGE_NOHUGEPAGE_LEVER.md`)

- При THP `always` явный no-THP advice на свежей Large-резервации ниже порога advice снижает время
  до 0.599 (`wild`) / 0.777 (`phase`) / 0.643 (`large`) от базового build (§0 п.1, строки 9–11),
  peak RSS 1126→123 MiB (`wild`), 1016→316 (`phase`), 1261→732 (`large`) (таблица, строки 59–61).
- При `madvise` lever ничего не меняет (§0 п.3, строки 14–15) — то есть регрессия живёт именно в
  взаимодействии «sparse Large mapping × THP always».
- Вывод для #304: THP-режимrunner'а — мощная скрытая переменная для fault/RSS-метрик; THP-варианты
  измеряются только отдельным экспериментом (см. §5.4).

### 1.4 Явные границы того, что известно

- **Не измерена source-specific доля fault'ов самих P292-разрывов** (small pool decommit? THP split?
  стек сегментов?) — в P288/P290/P292 нет разбиения `minflt` по механизму. Единственный локальный
  source-specific профиль — P256 (sidecar slab, `growmix`, другой workload/версия): он атрибутирует
  ~3 100 из ~15 900 fault'ов приватным sidecar'ам (P256_SIDECAR_SLAB.md:11–24) — это **не** атрибуция
  P292 `phase`/`wild`/`regrow`.
- **Сырой P292 не может атрибутировать**: `wait4` даёт только суммарный `minflt` процесса
  (P292 §1 п.1, строки 52–54; `docs/perf/p292/measurement_branch.patch:29` — «print one JSON line with
  the judge record and the child's exact resource usage»).
- Каузальность «misses/faults → время» не установлена (P292 §0 п.6, строки 38–41).

---

## 2. Инвентарь источников fault / decommit / recommit по фазам

Все ссылки относительные; пути без префикса — от корня репозитория.

### 2.1 Small: empty-eligibility → pool/release

- Точка решения: `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs:204`
  `release_or_pool_empty_segment`. Если пул включён и не полон — `pool_push_front`, сегмент остаётся
  «fully committed … with free lists intact» (строки 236–243 и 254–261; R8-10/#223: admission **никогда**
  не декоммитит; прежний B3 decommit-on-admission был «50–75× regression»).
  Если пул выключен/полон — release-ветка: сброс directory-бита (274–281),
  `release_empty_segment_now` (286), инвалидация class cursor (287–293), `table.recycle` (297).
- **Точность условия:** пул — синхронный бюджет «never holds MORE than `pool_cap` at any instant»
  (строки 181–185); `pool_cap = min(pool_segments, pool_byte_cap / SEGMENT)` —
  `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs:98` и `:254–256`.
- Дефолт **baseline**-пула: `SmallSegmentPoolConfig::DEFAULT` = pool **включён**, 4 сегмента / 16 MiB —
  `crates/core/sefer-policy/src/large_cache_config.rs:208–215`,
  `crates/core/sefer-policy/src/small_segment_pool_config.rs:69` («| `pool_segments` | `4` | retain at most 4 empty small segments |»).
  **Однако** это baseline, а не актуальный жёсткий production-потолок: при фиче `small-pool-adaptive`
  (включена в `production`) unset-адаптивные поля резолвятся в потолок **64 сегмента / 256 MiB**
  (`DEFAULT_ADAPTIVE_POOL_SEGMENTS` / `DEFAULT_ADAPTIVE_POOL_BYTE_CAP`,
  small_segment_pool_config.rs:179–207; обзор — small_segment_pool_config.rs:64–89).
  В пуле страницы **уже committed** (retain): decommit/recommit не происходит — см. §2.3.
- Counters: `DECOMMIT_CALLS` (обе ветки decommit-хелпера —
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs:159–162`);
  экспонируется как `AllocStats::decommit_calls`, **доступный в production** через
  `SeferAlloc::stats()` при `alloc-decommit` (`src/global/sefer_alloc/diag.rs:287–310`; описание
  семантики — `src/global/alloc_stats.rs:71–85`). `DBG_SMALL_POOL_REUSES` —
  `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/counters.rs:147`; аггрегатный
  `segments_released_total` — всегда live, без фиче-гейта (`src/global/alloc_stats.rs:115–124`).
- **Точность гейтов счётчиков (исправлено):** неверно говорить, что все счётчики этой фазы
  release-gated. `decommit_calls` читается production-вызовом `stats()` (при `alloc-decommit` —
  diag.rs:287–310); `internals` нужен только для test-алиасов `dbg_*` над crate-only
  аккумуляторами (`.../alloc_core/alloc_core/alloc_core_core_diag/totals.rs:38–67` —
  production-аксессоры, `:70+` — internals-алиасы). `DBG_SMALL_POOL_REUSES` — gated
  `internals + bench-internals + alloc-decommit` (counters.rs:142–148); инкрементится на
  **успешном pooled unlink/reuse** (`unpool_if_present`,
  alloc_core_small_pool_impl.rs:510–533), т.е. покрывает успешные изъятия из пула при reuse,
  а **не все** pool-пути (push-front при deposit не считается). `segments_released_total` —
  всегда.
- **Limitations:** `decommit_calls` — **логический вход в decommit-хелпер**, включает
  release-follows-ветку без payload-syscall'а — **верхняя граница** реальных decommit-syscall, не
  равенство (`src/global/alloc_stats.rs:71–85`: «This is NOT an OS decommit-syscall count»;
  release-ветка не делает payload-decommit, но всё равно инкрементит).
  `small_payload_decommit_count` — только retain-path wrapper под `bench-internals`; в production
  false-callers. `DBG_SMALL_POOL_REUSES` недоступен без `internals + bench-internals`, т.е. в
  дефолтной production-сборке reuse-оракул не виден. Отдельного счётчика «fault'ов от повторного
  касания pooled-страниц» не существует.

### 2.2 Small: reuse из пула и adaptive decay

- Reuse: pooled-сегмент возвращается через free-list путь `find_segment_with_free`
  (alloc_core_small_pool_impl.rs:238–242) — страницы уже committed, **fault'ов на первый write быть
  не должно** для охваченных страниц; при lazy-commit — «as committed as it was the instant it emptied» (238–240).
  Это **гипотеза направления, не детерминизм**: `committed` ≠ гарантированно resident — ядро может
  reclaim'нуть страницу; pooled-reuse исключает allocator-issued decommit/release, но счётчик
  минорных fault'ов может тем не менее меняться.
- Adaptive: цель пула сэмплируется по живому Small working set только на empty-edge
  (`.../alloc_core_small_pool/adaptive.rs:9–35`), потолок — `adaptive_pool_ceiling`
  (дефолт 64: small_segment_pool_config.rs:179–207, `DEFAULT_ADAPTIVE_POOL_SEGMENTS`); idle-decay по компактному
  монотонному таймеру `last_pool_decay_tick` (adaptive.rs:80–83), сброс после decay — adaptive.rs:38–40.
- Counters: `dbg_adaptive_pool_ceiling` / `dbg_adaptive_pool_target` (adaptive.rs:48–60) —
  только `internals + bench-internals + small-pool-adaptive`.
- **Limitations:** адптивный target растёт монотонно до ceiling по сэмплу live-сегментов; он не
  отличает «пул реально переиспользуется» от «пул просто держит страницы». Никакого счётчика
  refault/soft-fault по pooled-страницам нет.

### 2.3 Small: decommit-retain (test-only) против release-followed reset

- `decommit_empty_segment_for_release` — `decommit.rs:140–142`: вызывает
  `decommit_empty_segment_impl(meta, base, /*release_follows=*/true, None)`.
  При `release_follows == true` тело **только** сбрасывает bump и ставит флаг `set_decommitted(true)`
  и возвращается — **никакого payload `MADV_DONTNEED`/`decommit_pages`** (decommit.rs:164–169);
  вся резервация уходит ОС в `table.recycle` (alloc_core_small_pool_impl.rs:286–298; тест-описание:
  `tests/decommit_miri_cycle.rs:12–13`).
- Ветвь `release_follows == false` (настоящий payload-decommit с retain) — **zero production callers**:
  `decommit.rs:42–45` («this leg has ZERO production callers today»), `decommit.rs:144–146`
  («The retain-reset branch is exercised by the explicit decommit-retain test hook, not production pool admission»).
  Единственный вход — test-hook `dbg_force_decommit_retain_for` (decommit.rs:113–131, gated
  `internals + alloc-decommit + bench-internals`).
- Итого: **в текущем production пул уже является retain-механизмом** — pooled-сегменты удерживают
  committed страницы (alloc_core_small_pool_impl.rs:189–199: «Pooled segments remain registered with
  their existing committed pages and free lists intact»), а «release» не декоммитит payload, а
  целиком снимает маппинг в `table.recycle`. Ошибка гипотезы «пул декоммитит и рекоммитит»
  документирована: `crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs:507`.
- Counters: `SMALL_PAYLOAD_DECOMMITS` — только ветвь retain-decommit и только под `bench-internals`
  (decommit.rs:209–210, 221–222; counters.rs:152–154: «release-followed metadata resets do not increment it»).

### 2.4 Sidecar: slab-пул и приватные Vmem-маппинги (НЕ управляются `huge_page_after_segments`)

- Порог slab-пула — **независимая константа** `SLAB_FROM_SIDECAR = 4`
  (`crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs:76–86`):
  документация константы явно говорит «NOT the default of `LargeCacheConfig::huge_page_after_segments`
  … the slab stays at 4 by its own policy; `huge_page_after_segments(0)` does not disable the slab».
  Условие в `take_slab_span` (тот же файл, строки 221–228) — `vm_backed_live >= SLAB_FROM_SIDECAR`,
  т.е. счётчик живых VM-backed sidecar'ов (`VMEM_BACKED_SIDECARS_LIVE`), а не THP-порег Large.
- Возврат slab-span'а (`give_slab_span`, small_sidecar_backing.rs:307–335) вызывает
  `aligned_vmem::try_decommit` / `MADV_DONTNEED` (нулевая следующая касание → потенциальный re-fault)
  и линкует span в free-list; приватный Vmem-backing вообще **unmap'ится** при drop —
  `crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs:317–355`
  (`release_taken_backing`: `Vmem` → drop `Reservation` = munmap; `Slab` → `give_slab_span`).
- **Slab-возврат sidecar-спана НЕ проходит через small-segment lifecycle-пул** — пул пустых Small
  сегментов отдельный и sidecar-span возвратом не занимается; sidecar-backing освобождается
  независимо (см. выше).
- Связь с пулом сегментов — косвенная: `drain_sidecar_ingress`
  (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs:503–562`) может опустошить
  владеющий Small сегмент, и тогда `finish_small_drain` (sidecar_drain.rs:270–292, точка решения
  строки 283–289) вызывает `release_or_pool_empty_segment` — сегмент уходит в пул/release. То же для
  bounded-шага (sidecar_drain.rs:406–490).
- P256-свидетельство (другой workload/версия, **не** атрибуция P292 `phase`/`wild`/`regrow`):
  `docs/perf/P256_SIDECAR_SLAB.md:11–24` относит ~3 100 из ~15 900 fault'ов `growmix` к приватным
  sidecar-маппингам и описывает slab-политику; таблица fault/time — §5, строки 170–208.
- Sidecar slab-спаны живут **process-lifetime**: возврат slab-span'а — явный `MADV_DONTNEED`
  (нулевая следующая касание → потенциальный re-fault) плюс линковка в free-list (§ выше);
  новый span из free-list получает потенциальные first-touch fault'ы. Приватные Vmem-спаны при
  drop **unmap'ятся** целиком.
- Counters/limitations: специнструментации slab-level fault'ов нет; THP-заряд slab'а виден только
  агрегатно через `AnonHugePages` (`/proc/self/smaps_rollup`, `examples/g1_wild_judge/enabled.rs:415–426`).
  Test/internals-аксессоры — `internals`-гейт, **не** G1-JSON:
  `SmallSidecar::sidecar_backing_counts_for_test()` (четвёрка: VMEM regs/releases, HEAP regs/releases),
  `slab_backed_sidecars_for_test()`, `slab_release_counts_for_test()` ((OS-advised releases, memset
  fallbacks)), `live_vmem_backed_sidecars_for_test()` (живой VM-счётчик, который читает slab-порог) —
  `crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs:512–561`.

### 2.5 Large: cache retained committed, eviction/release

- Large-кэш по умолчанию `Lazy` (`crates/core/sefer-policy/src/large_cache_config.rs:205–206`).
  **Условие кэширования (deposit)** — на free Large-span'а, у которого `large_align < os::SEGMENT`
  (mem_impl.rs:554) и чей размер проходит feasibility-чек против `budget_bytes`
  (`large_cache_deposit_budget_infeasible`, mem_impl.rs:555): ищется свободный слот и проверяется
  бюджет `used + usable_size <= budget`; при переполнении бюджета или отсутствии слота — FIFO-evict
  старейшего и retry (mem_impl.rs:507–578). Если слот найден, span депозится **committed** —
  «We keep the pages COMMITTED in the cache (no decommit on deposit)» (mem_impl.rs:584–595):
  decommit/recommit на deposit сознательно не делается (trade RSS за latency).
  Если admission отклонён (budget-отказ или slot-давление при пустом кэше) — span освобождается
  ОС целиком прямо здесь, «the OS reservation is released EAGERLY, right here» (mem_impl.rs:460–479).
- **Условие cache-hit (reuse):** следующий `alloc_large` совместимого размера берёт span из кэша
  «without an OS round-trip» — без новой OS-резервации и без recommit (страницы остались committed;
  mem_impl.rs:460–463).
- **Eviction — whole-span, с `release_large_mapping`:** budget-отказ, slot-давление и due-time
  decay evict'ят span **целиком**: FIFO-evict до нужного объёма либо пустого кэша, каждый evict
  снимает OS-резервацию через `release_large_mapping` (`.../alloc_core/large/alloc_core_large_cache_eviction.rs:37–107`).
- **Anti-thrashing decay — точный механизм:** `headroom_bytes` (дефолт 256 MiB,
  large_cache_config.rs:189–191, 363–380) — **decay-цель, не жёсткий потолок**: «a decay FLOOR,
  not an admission ceiling … A burst can leave far more … resident per heap indefinitely»
  (`crates/core/sefer-policy/src/policy/large_cache_policy.rs:15–23`). Тик `maybe_decay_large_cache`
  (`.../large/alloc_core_large_cache.rs:621–762`) оценивается **только внутри операций**
  (alloc/dealloc Large): fast-exit при `used <= headroom` (651–660), stride-throttle чтения часов
  (662–690), priming первого вызова (696–714), bounded catch-up до 8 шагов на один отсчёт (719–748).
  **Actual call sites** (не «event-driven» как само-декларация): `alloc_large` —
  `.../large/alloc_core_large.rs:254–260`; dealloc-путь Large — alloc_core_large.rs:893–897 (и
  free-ветка mem_impl.rs:476: `maybe_decay_large_cache()` + `maybe_decay_small_pool()` на той же
  холодной каденции). `decay_interval_ms` (дефолт 1000, large_cache_config.rs:382–411) —
  elapsed-период подсчёта due-шагов, «not a minimum spacing»; `decay_rate_percent` — доля избытка
  на шаг (large_cache_config.rs:413–428).
- Пулы/бюджеты: `budget_bytes: None` = unbounded для base-кэша; для `large-cache-extended`
  конечный дефолт 1×256 MiB **per-heap** (large_cache_config.rs:78–98, 148–149; семантика сеттеров —
  large_cache_config.rs:328–361); процесс-глобального бюджета нет — явное «Rejected: process-global
  budget», large_cache_config.rs:117–130.
- Counters: `large_cache_hits` в `AllocStats` — инкремент gated **`alloc-stats` (default OFF, не
  входит в `production`)**, поле доступно при `alloc-decommit`; без `alloc-stats` читает 0 даже при
  реальных hit'ах (`src/global/alloc_stats.rs:56–69`); агрегат — `segments_released_total`
  (always live, `src/global/alloc_stats.rs:115–124`), `LARGE_REMOTE_RETIREMENTS`
  (counters.rs:129), `large_xthread_reclaimed` (`src/global/alloc_stats.rs:87–92`, always live);
  used/budget видны через dbg-API под internals (large_cache_config.rs:748–758 — resolved readback).
- **Limitations:** `large_cache_hits` читает 0 без `alloc-stats` — доля Large-переиспользования в
  дефолтной production-сборке не видна. **Счётчиков eviction/refault/fault-per-cache-цикла не
  существует** — ни отдельного eviction-счётчика, ни fault-счётчика на refault закэшированного span'а.

### 2.6 THP advice: small и Large

- Small: `huge_page_after_segments` — процесс-широкий порог (по счёту small-сегментов), с которого
  новая small-резервация получает THP-hint; дефолт 1 (large_cache_config.rs:227–232,
  `DEFAULT_HUGE_PAGE_AFTER_SEGMENTS = 1`: large_cache_config.rs:251–255; `0` = never hint).
  Гейт — `reserve.rs`: `THP_AFTER` — process-wide `AtomicU64`, **first-config-wins**
  (compare_exchange от UNSET; резерв.rs:41–57); чтение — `huge_page_after()` (reserve.rs:62–67);
  сам гейт: `SMALL_SEGMENTS_RESERVED.fetch_add(1) + 1 >= after && after != 0` →
  `segment.advise_huge_pages()` (reserve.rs:288–304) — примарный маппинг не считается ordinary-резервацией.
- Small-счётчики: `THP_HINTED_SMALL_SEGMENTS` — **счётчик попыток advice, не kernel-acceptance
  или residency** (комментарий reserve.rs:295–296; инкремент только под `bench-internals`,
  reserve.rs:302–303); `SMALL_SEGMENTS_RESERVED` — счётчик ordinary small-резерваций
  (reserve.rs:28); debug-чтение — `AllocCore::dbg_huge_page_after_segments`
  (totals.rs:115, internals).
- Large: advice — **только свежая Large-резервация**, «once per fresh reservation, never for a
  cache hit or an in-place growth» (`.../alloc_core/alloc_core/mem/advise_fresh_large.rs:12–13`);
  точка вызова — `advise_fresh_large(&segment, …)` сразу после резервации до `forget(segment)`
  (`.../large/alloc_core_large.rs:726–732`). Участвуют только `huge_page_mode` и
  `huge_page_block_min_bytes`; `huge_page_budget_bytes` — строгий ledger-бюджет: charge
  резервируется до advice, при неудаче — give-back (advise_fresh_large.rs:24–30, 101–132);
  `huge_page_gradient` — gradient-политика выбора (large_cache_config.rs:234–248). Under
  `bench-internals` — `AdviceCapture` записывает advice-события (fresh/accepted/unknown,
  advise_fresh_large.rs:66, 114, 138; release-scope — `release_large_mapping.rs:15`).
- Runtime-наблюдения Large-THP: `ThpRuntime` — observations/ledger (note_charged/returned/advised,
  premise-failure, valid-observation сэмплы; advise_fresh_large.rs, observe_large_control.rs,
  release_large_mapping.rs:22–23); internals-чтение — dbg-аксессоры totals.rs:128–390
  (`ThpRuntime::current/conflicts/…ledger().used()/charged_total/…`). **Счётчика «fault'ов,
  порождённых THP-сплитом», не существует и не предлагается.**
- **Направление, не величина:** большие THP-пороги / запрет hint уменьшают резервно-huge память
  (меньше `AnonHugePages`, ниже RSS/сплит-fault'ы от split huge page), но увеличивают поток 4 KiB
  first-write fault'ов на растущей куче — это ровно ось, которую измерял `g1-thp-paired`
  (workflow, §5.4 ниже: «does hinting huge pages earlier … remove the 4 KiB first-write faults … and
  what does it cost in memory?», `.github/workflows/g1-thp-paired.yml:3–5`).

### 2.7 Trim / maintenance cold paths

- **`HeapCore::trim_cold_retention` явно дренит пул** (`crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs:77–92`):
  flush tcache, затем — `drain_small_pool()` (release **каждого** pooled-сегмента в ОС),
  `release_empty_current_small_for_trim()`, `evict_all()` (release всего Large-кэша; сам
  `evict_all` — alloc_core_large_cache_eviction.rs:89–107); при `alloc-segment-directory` —
  `release_directory_for_cold_trim`. Вызывается из `trim_for_recycle` (ownership.rs:28–35,
  thread-exit) и из `background_maintenance_step` (ownership.rs:40–44); **fallback-шаг не вызывает
  его** (`background_fallback_step`, ownership.rs:46–55, только ingress; решение об idle-trim — за
  `global::maintenance_service`).
- **Таймеров нет**: trim — чисто event-driven; полностью quiescent thread (никто не вызывает
  `background_maintenance_step`/`trim_for_recycle`) не просыпается никогда. По агрегатам trim
  поднимает release-статистику (`segments_released_total` — always live) и `LARGE_REMOTE_RETIREMENTS`,
  но per-event fault-счётчика у trim нет.
- Итог: trim — противоположность retention: он снимает и pooled-, и cached-страницы; idle-политика
  fallback-heap'а не гарантирует trim без вызывающей стороны.
- Комментарий `reserve.rs:98` («…instead of leaving it a permanent orphan outside `pool_segments`
  and unreachable by trim» —
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs:98`) — про
  финализацию осиротевшего курсора; **не** доказательство, что trim исключает pooled-записи:
  текущий `trim_cold_retention` их именно дренит.
- Trim releases cached Large span детерминированно: `tests/r17_8_deterministic_trim_releases_cached_large_span.rs`,
  `tests/r19_large_cache_decay_trim.rs`; API/стоимость — `examples/r31_10_trim_cost_gate.rs`,
  `examples/r31_10_trim_rss_gate.rs`, `tests/r31_10_trim_current_thread_api.rs`.
- Малопул: idle-decay пула — `tests/r6_t31_small_pool_idle_decay.rs` (холодный путь по таймеру, §2.2).
- **Limitations:** trim/decay — холодные пути; их поведение под retention-изменением надо
  ре-проверять, но гарантии «idle → resource trimmed» для Large уже покрыты тестами r17_8/r19;
  для пула — только r6_t31.

### 2.8 Depot (magazine overflow), если релевантно

- Depot-overflow — per-heap байтовый бюджет припаркованных блоков над фиксированным полом;
  `depot_budget_bytes`, дефолт 1 MiB, `Some(0)` отключает
  (large_cache_config.rs:217–220, 268–276). Он удерживает **блоки**, не сегменты: на RSS/fault-ось
  влияет косвенно (меньше пустых сегментов → меньше пула). Тесты: `tests/g1_k7_depot_overflow*.rs`,
  `tests/heap_core_depot.rs`, `tests/loom_depot_recycle_handoff.rs`.

### 2.9 Сводное ограничение инвентаря

- Ни один существующий счётчик не измеряет **долю fault'ов по источнику**: P292 — процессный `minflt`;
  `decommit_calls` — логический вход в хелпер (верхняя граница syscall'ов); `SMALL_PAYLOAD_DECOMMITS` —
  не инкрементится на release-ветке; Large-кэш-хиты — gated `alloc-stats`. Source-specific fault-
  счётчиков нет, но **source-specific измерение было** — P256 sidecar-профиль
  (`docs/perf/P256_SIDECAR_SLAB.md:11–24, 170–208`: ~3 100 из ~15 900 `growmix`-fault'ов — приватные
  sidecars; другой workload/версия). Поэтому сырой P292 (`wild` 12.4× / `phase` 8.8×)
  не позволяет сказать, сколько из этих fault'ов дают THP-сплиты, сколько — повторное касание
  released-затем-перерезервированных страниц, и сколько — что-то ещё.

---

## 3. Конфигурационные ручки: направление RSS/fault-компромисса

### 3.1 Ручки, влияющие на **резерв/THP** (а не на refault)

| Ручка | Дефолт | RSS-ось | Fault-ось | Ссылка |
|---|---|---|---|---|
| `huge_page_after_segments` | 1 | выше порог → ниже `AnonHugePages`/RSS | выше порог → больше 4 KiB first-write fault'ов | large_cache_config.rs:227–232, 251–255; действует **только на обычные small-резервации**; sidecar-slab — независимая политика (§2.4) |
| `huge_page_mode` (Large) | Always (Linux) | off → ниже RSS при sparse | off → больше минорных fault'ов | large_cache_config.rs:234–236; P290:9–15 |
| `huge_page_block_min_bytes` | 8 MiB | ниже → больше huge-память | ниже → меньше fault'ов на Large | large_cache_config.rs:238–240 |
| `huge_page_budget_bytes` | unlimited | ограничение advised-байт | — | large_cache_config.rs:242–244 |
| `route_pin_cache_slots` | 32 (4..64) | мета, независима от `budget_bytes` | — | large_cache_config.rs:222–225, 260–266 |

Эти ручки **не** управляют re-fault на переиспользовании: THP-advice ставится на свежей резервации
(для Large — только свежая Large-резервация, P290-путь; кэш-reuse/refault не получает advice).

### 3.2 Ручки, влияющие на **retain ↔ release** (candidate refault-ось)

- `pool_segments` (baseline-дефолт 4) / `pool_byte_cap` (baseline-дефолт 16 MiB; effective cap =
  `min(сегменты, байты/SEGMENT)`, silent-clamp: small_segment_pool_config.rs:44–53, 69, 141, 237–238;
  profile-слой:
  `crates/core/sefer-policy/src/policy/profile.rs:14–15, 138–141, 211, 255`).
  **Не текущий жёсткий production-потолок**: при `small-pool-adaptive` (включена в `production`)
  адаптивный потолок резолвится в **64 / 256 MiB** (small_segment_pool_config.rs:64–89, 179–207);
  baseline 4/16 — лишь floor-значение и cap неадаптивных сборок.
  Направление (гипотеза): cap **выше** → больше пустых малых сегментов остаются committed → меньше
  fault'ов на повторном росте (`pool_reuse`), **выше** нижняя граница RSS (до +cap×4 MiB per heap;
  сноп-граница:
  lifecycle.rs:98, 256). Cap 0 — пул отключён (и адаптив форсится в 0), каждый пустой сегмент уходит ОС
  (`pool_segments(0)` = disable: large_cache_config.rs:491; small_segment_pool_config.rs:81, 80–89).
  Страницы pooled-сегментов уже committed — retain не декоммитит/рекоммитит (§2.3); эффект только
  через исключение release/re-reserve-циклов.
- Adaptive-поля: `adaptive_pool_segments` / `adaptive_pool_byte_cap` — **отдельный потолок**,
  не связанный baseline'ом: «`pool_segments` / `pool_byte_cap` does **NOT** bound the adaptive
  retention; you must also set `adaptive_pool_segments` and/or …» (small_segment_pool_config.rs:73–87,
  203, 277–286, 327–338). В `production` адаптив включён по умолчанию (P288, строка 5: «the adaptive
  small pool in `production` (PR 380)»); потолок-дефолт 64 сегмента / 256 MiB
  (small_segment_pool_config.rs:179–207).
- `budget_bytes` / `headroom_bytes` / `decay_interval_ms` / `decay_rate_percent` (Large):
  бюджет выше/headroom выше → больше committed-span retention, меньше Large-переalloc fault'ов,
  выше RSS; decay-интервал/доля — скорость дренажа избытка; headroom — decay-цель, не жёсткий
  потолок (§2.5, large_cache_policy.rs:15–23); тик оценивается только внутри Large-операций
  (large_cache_config.rs:48–56, 180–206, 363–428; alloc_core_large_cache.rs:621–762).
- `depot_budget_bytes` (дефолт 1 MiB/heap, 0 = off): выше → больше припаркованных блоков,
  меньше повторных резерваций малых классов (large_cache_config.rs:217–220, 268–276).
- `huge_page_after_segments` НЕ задаёт THP-порог sidecar slab'а: slab-пул — независимая константа
  `SLAB_FROM_SIDECAR = 4` (small_sidecar_backing.rs:76–86, 221–228; §2.4). Единственная ручка,
  пересекающая reserve-THP-ось sidecar'ов — сам slab-пул, и он не конфигурируется.

### 3.3 Различение «reserve/THP» против «refault»

- Резерв-ось (сколько памяти держится зарезервированной/committed/huge): pool caps, budgets, THP-ручки.
- Refault-ось (сколько минорных fault'ов порождает цикл release→re-reserve→touch): определяется тем,
  попадает ли пустой сегмент в пул (§2.1) и переиспользуется ли он (§2.2); THP-сплит — отдельный
  источник (§2.6); sidecar slab MADV_DONTNEED/munmap-циклы — ещё один (§2.4). **Важно:** повышение
  `pool_segments` влияет на refault только если пул реально
  производит reuse — «no pool retention → no activation» обосновано в §5.5. Все направления —
  гипотезы: committed ≠ resident (ядро может reclaim), поэтому даже retain-механика не даёт
  детерминированного счёта fault'ов.

---

## 4. Интерфейс g1_wild_judge и CI-путь

- Дефолтный workflow `g1-wild-judge.yml` — **manual only, без входных конфигов**:
  `.github/workflows/g1-wild-judge.yml:10–11` (`workflow_dispatch` без `inputs`), шаг — просто
  `node scripts/g1_wild_judge.mjs --out … --rounds 7 --seed 1 --scale 1` (строка 32).
- Runner-дефолт — **auto cargo build** примера: `scripts/g1_wild_judge.mjs:29–31`
  (`execFileSync('cargo', ['build','--release','-q','--example','g1_wild_judge','--features','production'])`),
  с возможностью подать **один** готовый бинарь через `--bin PATH` (mjs:27–28, 33).
- **Драйвер в дефолте гоняет только руки `sefer`/`mi`** на одном бинаре (mjs: «for arm of
  ['sefer','mi','mi','sefer']»): ротация нескольких бинарь+рук (например `sefer`/`sefer_pool`/`mi`
  по разным `WJ_POOL`-сборкам) — требует небольшой ручной правки workflow/драйвера;
  `WJ_POOL` применяется только к arm'у `sefer_pool` (enabled.rs:30–44).
  Существующий CI `g1-thp-paired` — **bespoke** workflow, не generic-механизм. Нельзя утверждать,
  что stock-workflow может выполнить все армы. Для counter-арм нужен **отдельный build** с
  `--features production internals bench-internals`; plain `production`-build дефолтного workflow
  не экспонирует все debug-счётчики. Сырой P292 снимал фолты внешним `wait4`-раннером, не из
  judge-JSON.
- Конфиг-ручки примера — **compile-time env**, не runtime: `WJ_POOL` (pool-арм, дефолт 1024 = WG-M0
  ceiling, byte cap `n × 4 MiB`) и `WJ_THP` (порог, дефолт 1; 0 = never) —
  `examples/g1_wild_judge/enabled.rs:30–44`; обе читаются `option_env!` на этапе сборки.
  Non-adaptive-арм: без фичи `small-pool-adaptive` — `SeferAlloc::new()` (enabled.rs:28–29);
  adaptive-путь примера использует **только фиксированные значения** env'а
  (`pool_segments(4).pool_byte_cap(4<<22).adaptive_pool_segments(32).adaptive_pool_byte_cap(32<<22)`,
  enabled.rs:21–25) — runtime-оверрайда адаптива через env нет.
- Fault-измерения: P292 снимал `user/kernel CPU, minor and major faults, peak RSS` через **`wait4`**
  внешним раннером (P292 §1 п.1: строки 51–54; measurement-branch патч:
  `docs/perf/p292/measurement_branch.patch:29` — «the child's exact resource usage»).
  Сам пример пишет в JSON `/proc/self/stat` (минорные фолты = поле 10/minflt, utime/stime) —
  `examples/g1_wild_judge/enabled.rs:428–430, 480–498` (возврат `f.get(7)` = minflt) и
  `AnonHugePages` из `/proc/self/smaps_rollup` (enabled.rs:415–426). То есть минорные фолты уже
  есть в judge-JSON, но накопительно по процессу, без внешнего `wait4`-снапшота.
- **Минимальный тест требует небольшой ручной подстройки workflow/драйвера, НЕ изменения продукта:**
  `g1-thp-paired.yml` — bespoke-шаблон, который строит N бинарей примера с разными compile-time env
  и гоняет paired-ротацию рук с evidence-проходом (`.github/workflows/g1-thp-paired.yml:34–75`);
  для #304 — новый manual-workflow по этому
  шаблону (arms = разные `WJ_POOL`/`WJ_THP`-сборки + `ctl`/`mi`), плюс, при желании, `wait4`-обёртка
  как в measurement-ветке P292 (она не слита: `docs/perf/p292/measurement_branch.patch:4` —
  «never merged»). Stock `g1-wild-judge.yml` это сам не сделает.

---

## 5. Политическая концепция и план измерения

### 5.1 Концепция

Держать **холодные пустые малые сегменты** тёплыми (committed) ограниченно и не декоммитить,
вместо немедленного release, с:
- **возрастным/временным decay по FIFO** — текущий механизм пула уже push-front/pool-список с
  LIFO-вставкой тёплого хвоста (alloc_core_small_pool_impl.rs:224–226) и idle-decay по таймеру
  (adaptive.rs:73–83; тест r6_t31); новое — только расширение существующего порядка, не новый протокол;
- **retain-счётчик адаптивно только после пула, который реально производит reuse**: повышать потолок
  сверх baseline лишь при наблюдаемом `pool_reuse_delta > 0` (иначе retention бесполезен — §5.5);
- **не поднимать потолки выше измеряемого**: baseline 4/16 MiB
  (small_segment_pool_config.rs:69), но актуальный production-потолок при `small-pool-adaptive` —
  адаптивный 64/256 MiB (small_segment_pool_config.rs:179–207); значения выше —
  только как измерительные армы, не как новый дефолт;
- **гарантия простоя/ресурсов**: idle-time decay (r6_t31) + `max retention` ceiling; учтить, что
  `trim_cold_retention` **дренит** пул и Large-кэш (ownership.rs:77–92), вызывается из
  background_maintenance_step (ownership.rs:40–44), но не из fallback-шага (ownership.rs:46–55) —
  конфликт retention↔trim решать на уровне политики вызовов; Large decay/trim остаются как есть
  (r17_8, r19_large_cache_decay_trim);
- **различение процесс-широкого и heap-локального**: `huge_page_after_segments` — process-wide счётчик
  обычных small-резерваций (large_cache_config.rs:227–228); sidecar slab — независимая политика
  `SLAB_FROM_SIDECAR = 4` (§2.4); pool/budget/depot — **per-heap**; процесс-глобального
  бюджета нет и не предлагается (large_cache_config.rs:117–130); multiheap-бюджет = сумма per-heap,
  что для N хипов умножает retention — учитывать в армах.

### 5.2 Zero-risk конфиг A/B сначала

Первый шаг — **только через уже существующий configured judge-арм** (`--bin`-сборки с разными
`WJ_POOL`/`WJ_THP`), т.е. A/B по §4 без единой строки продукта. Калибровка армов:
- arm с `WJ_POOL=4` идентичен текущему дефолт-базлайну, **если** adaptive-конфигурация бинаря не
  отличается; сравнение 4 vs 0 — это pool disable/enable;
- 32 (или выше) — имеет смысл только если adaptive-путь специально сконфигурирован
  и activation-оракул (`pool_reuse_delta > 0`) реально срабатывает; иначе арм тождествен дефолту.
Базовый дефолт (пул baseline 4 + THP 1) против zero pool (`WJ_POOL=0`). Инструментирование счётчиков
и CI-ячейки — второй шаг;
изменение продукта — только после обоих.

### 5.3 Тесты/инварианты (именованы точно)

- Пул: `tests/small_segment_pool.rs`, `tests/small_pool_adaptive.rs`,
  `tests/r6_t31_small_pool_idle_decay.rs`, `tests/p282_adaptive_pool_config_and_reuse.rs`,
  `tests/pool_cap_read_back.rs`, `tests/small_pool_fixed_pool_off.rs`, `tests/r1_03_pool_docs_contract.rs`.
- Decay Large: `tests/large_cache_decay.rs`, `tests/large_cache_budget.rs`,
  `tests/large_cache_config_knobs.rs`, `tests/large_cache.rs`, `tests/large_cache_mode.rs`,
  `tests/r19_large_cache_decay_debt.rs`, `tests/r19_large_cache_decay_trim.rs`.
- Route lifecycle/decommit: `tests/r6_route_lifecycle_basic.rs`, `tests/r6_route_lifecycle_decommit.rs`,
  `tests/lazy_commit_b3_recycle.rs`, `tests/lazy_commit_b4_matrix.rs`,
  `tests/decommit_miri_cycle.rs`, `tests/segment_state_reconciliation_oracle.rs`
  (`release_follows == false` retain-leg покрытие: строки 17, 198).
- Trim/sidecar-drain lifecycle: `tests/r17_8_deterministic_trim_releases_cached_large_span.rs`,
  `tests/r11_ph4c_ingress_consume_exactly_once_oracle.rs`, `tests/large_cache_decay.rs` (см. выше).
- Counters и lifecycle/ghost-владение: `tests/ghost_lint_fixtures/p10_release_after_empty/ok.rs`
  (пул-vs-release ветка), `tests/regression_r4_3_config_conflict.rs` (`config_conflicts`),
  `tests/regression_r2_08_globalalloc_no_unwind.rs`.
- Depot: `tests/g1_k7_depot_overflow*.rs` (7 файлов), `tests/heap_core_depot.rs`,
  `tests/loom_depot_recycle_handoff.rs`.
- Все имена выше проверены наличием в репозитории.
- **Не утверждать эффект, который не проверен**: ни один из этих тестов не измеряет fault'ы;
  они фиксируют механику retain/release/decay, а не RSS/время.

### 5.4 Ячейки CI-измерения

- Фазы: `phase`, `wild`, `grow1k`, `regrow` (где P292 показывает аномалии: `phase` 8.8× faults,
  `wild` 12.4× faults и heap-size-зависимость, `grow1k` 1.625× faults при RSS 1.074 — P292:80–84, 89–94);
  + **large-only control** (`large` 5.65× faults, RSS 0.430 — P292:85) как контроль.
- Армы: default config (baseline pool 4/16 + adaptive 64/256 при `small-pool-adaptive`); zero pool
  (`pool_segments 0` — также форсит adaptive-потолок в 0, small_segment_pool_config.rs:80–89).
  Arm `WJ_POOL=4` — идентичен дефолт-базлайну, если adaptive-конфигурация бинаря не отличается:
  4 vs 0 — это pool disable/enable; 32/adaptive-32 — **только** если adaptive-путь специально
  сконфигурирован и activation-оракул (`pool_reuse_delta > 0`) срабатывает; иначе арм тождествен
  дефолту. «Retained pool (4)» как отдельный арм смысла не имеет — это уже дефолт.
- THP-варианты (`WJ_THP` 0/1/…) — **только отдельным сайд-экспериментом** (шаблон g1-thp-paired),
  не смешивать с pool-осью: они меняют reserve-ось и замусоривают refault-ось.
- Порядок: ABBA (как P288 §1: строка 37 — «7 rounds of ABBA per scenario»; P292 §1: строка 51 —
  «order ABBA or BAAB»).
- Оракулы: одинаковые checksum и ops во всех армах; `config readback` (resolved-значения через
  `dbg_pool_cap`/`dbg_resolved_huge_page_after_segments` — registry/heap_core/diag/queries.rs:541–575,
  large_cache_config.rs:748–758); `config_conflicts == 0` (тест-прецедент: regression_r4_3_config_conflict.rs:83);
  `pool_reuse_delta > 0` для activation-арма (`DBG_SMALL_POOL_REUSES`); delta `segments_released_total`
  (src/global/alloc_stats.rs:115–124) как seg-release oracle; минорные фолты — `wait4` minflt (P292-паттерн:
  сырой P292 снимал их внешним wait4-раннером, не из judge-JSON)
  и/или judge-JSON `/proc/self/stat` (enabled.rs:492–496).
  **Note:** counter-оракулы требуют отдельный build с
  `--features production internals bench-internals`; дефолтный plain `production` build
  (workflow g1-wild-judge.yml) не экспонирует все debug-счётчики.

### 5.5 Почему «no pool retention → no activation»

Если `pool_segments == 0` (или адаптивный ceiling 0), `release_or_pool_empty_segment` всегда идёт в
release-ветку (alloc_core_small_pool_impl.rs:235, 270: «Pool disabled or full: release immediately») —
никакой reuse из пула не происходит, `DBG_SMALL_POOL_REUSES` не растёт, и любой механизм
«повышенного удержания» не имеет точки входа: activation-критерий `pool_reuse_delta > 0` не
выполним. Поэтому zero-pool-арм — не просто «control», а проверка, что измеренный сигнал вообще
проходит через пул-механизм.

### 5.6 Оценки: только направления

- Повышение effective pool cap / adaptive target: **гипотеза направления** — меньше release→re-reserve
  fault'ов
  на повторном росте, выше floor RSS (≤ +cap×4 MiB/heap). Не детерминизм: pooled-страницы committed,
  но ядро может reclaim — счётчик fault'ов может меняться даже без allocator-decommit (§2.2). Величина
  не оценивается: локальные данные о доле fault'ов, приходящейся на release-цикл малых сегментов,
  отсутствуют (§2.9; P256-профиль — другой workload/механизм).
- THP-порог выше: направление — ниже huge-RSS, выше first-write fault-поток (g1-thp-paired.yml:3–5);
  касается только обычных small-резерваций (sidecar slab — отдельная политика, §2.4), а Large-THP
  advice — только свежей Large-резервации (P290), не кэш-reuse/refault.
- Неопределённость: влияние на `phase`/`wild` может быть nil, если их fault-аномалия живёт в THP
  (ср. P290: RSS-эффект THP всегда-режима в тех же ячейках был кратным, строки 59–61), — это
  необходимо выяснить измерением до любого продукт-изменения.

---

## 6. GO/NO-GO и приоритет

- **Вердикт: GO для измерительной фазы (config A/B + counters + CI), NO-GO для любого продукт-изменения сейчас.**
- Приоритетное следующее действие: **собрать manual-workflow по шаблону `g1-thp-paired.yml` (и слегка
  доработать драйвер для ротации нескольких бинарь+рук)**
  (build-arms через `WJ_POOL`, `--bin`/собранные бинари, paired ABBA, оракулы §5.4) на ячейках
  phase/wild/grow1k/regrow + large control, arms = default / zero pool / higher-ceiling pool
  (только с активационным оракулом) —
  и только после его результата решать, нужен ли вообще инструментальный PR.

### Запрошенное сравнение B/C/D/E

- Армы/опции **«B/C/D/E» не определены ни в одном локальном документе или коде**; порядка для них
  придумывать нельзя. Проверено по `docs/` (grep «lever B» даёт единственное совпадение:
  `docs/perf/P256_SIDECAR_SLAB.md:1` — «task #252, lever B»).
- **P256 «lever B» относится к отдельной задаче #252 (sidecar slab pool)** и не может быть
  использован для упорядочивания #304 — другая фаза, другой механизм, другая метрика
  (instruction counts, page faults slab'а: P256_SIDECAR_SLAB.md:1).

### Коммит-сообщение (предложение, коммит НЕ создаётся)

```
docs: add #304 fault-retention lever design report (measurement-only)
```

### Чеки

Не запускались: задача — design-only, никаких cargo/test/scripts; CI-зависимые проверки (fmt/clippy/
no_stale_doc_references и пр.) относятся к родительской задаче и сознательно не выполнялись.

---

## 7. Ключевые источники (сводка)

- `docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md` (строки 9–17, 49–57, 18–32)
- `docs/perf/P292_G1_DECOMPOSITION.md` (строки 14–41, 51–68, 77–95, 320–336)
- `docs/perf/P290_LARGE_NOHUGEPAGE_LEVER.md` (строки 9–23, 31–36, 44–68)
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs` (181–300, 452–460)
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs` (20–50, 113–146, 149–230)
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/adaptive.rs` (9–83)
- `crates/core/sefer-policy/src/small_segment_pool_config.rs` (44–90, 134–242, 277–338)
- `crates/core/sefer-policy/src/large_cache_config.rs` (48–150, 179–258, 260–276)
- `crates/core/sefer-policy/src/policy/profile.rs` (14–15, 138–141, 211, 255)
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs` (460–479, 507–595)
- `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache.rs` (621–762)
- `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs` (37–107)
- `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs` (254–260, 726–732, 893–897)
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs` (1–45, 66, 101–138)
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/release_large_mapping.rs` (15–23)
- `crates/core/sefer-policy/src/policy/large_cache_policy.rs` (15–23)
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs` (28–67, 288–304)
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs` (88–98, 219–259)
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs` (98)
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/counters.rs` (129–154)
- `crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs` (76–86, 221–228, 307–335)
- `crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs` (317–355, 512–561)
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs` (270–292, 503–562)
- `src/global/alloc_stats.rs` (46–124)
- `src/global/sefer_alloc/diag.rs` (287–315)
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/totals.rs` (38–67, 98–115, 128–390)
- `examples/g1_wild_judge/enabled.rs` (21–55, 415–503)
- `scripts/g1_wild_judge.mjs` (27–33)
- `.github/workflows/g1-wild-judge.yml` (10–32), `.github/workflows/g1-thp-paired.yml` (1–85)
- `docs/perf/p292/native.jsonl.gz` (raw scale-1 per-arm записи; per-arm медианы §1.2)
- `docs/perf/p292/measurement_branch.patch` (4, 29)
- `docs/perf/P256_SIDECAR_SLAB.md` (1, 11–24, 170–208)
- `crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs` (28–55, 77–92)
