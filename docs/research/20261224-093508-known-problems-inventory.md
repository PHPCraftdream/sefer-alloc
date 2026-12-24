# Инвентарь уже известных проблем sefer-alloc (задача #606, коммит 8e7f297ab)

Задача #606. Прочитана замороженная копия, коммит `8e7f297ab`. Это список того, что проект уже знает о себе; код на новые дефекты не проверялся.

## Key points

1. Известных проблем много, но почти все записаны как остатки, пробелы проверки или неизмеренные идеи. Единственный принятый владельцем дефект модели памяти - C164 (`Box` под Miri SB/TB).
2. Сильнее всего повторные находки вероятны по карточкам C164, C166, C246, C247, C191, C152, C185, C228, C234, C140, C17, C193 и по лимитам README (4095 живых Large, округление Large до 4 MiB, 4096 куч).
3. Около 20 карточек расходятся с текущим деревом (раздел «Устаревшие карточки»). Находка, совпавшая с ними, может быть уже исправлена.
4. `docs/correctness-open-items/ACTIVE.md` не содержит ни одной карточки; активные perf-карточки: P146 и P174 (и P114, помеченная `[A]` в статусе).
5. Темы, по которым не записано вообще ничего, отсутствуют, но в темах 9, 11, 13 и 15 записей мало (раздел «Слабо покрытые темы»).

## Details

### Как читать

- `C<N>` - `docs/CORRECTNESS_OPEN_ITEMS.md` item N; тело карточки в `docs/correctness-open-items/`. `P<N>` - `docs/perf/OPEN_ITEMS.md` item N. Номера C и P независимы: C146 и P146 - разные карточки. Префикс P в именах отчётов (`P668_RESULTS.md`) - номер отчёта, не карточки.
- «README HL» - README.md, раздел «Honest limitations».
- Состояние дано словами карточки (`OPEN`, `PARTIAL` и т. п.) с коротким пояснением. «устар.» - см. раздел об устаревших карточках.
- Место указано так, как в карточке. У старых карточек пути вида `src/alloc_core/...` и `src/registry/...` с тех пор переехали в `crates/core/...`.
- Карточка, относящаяся к нескольким темам, описана один раз, в остальных темах стоит ссылка.

### 1. Безопасность памяти и UB

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C164 | Связь free-list пишется в тело освобождённого блока, пока жив кадр, освободивший by-value `Box`; Miri SB/TB сообщает UB. Крашей и miscompilation не известно | `OPEN — ACCEPTED KNOWN DEFECT (решение владельца)`; ждёт решения Rust о protector, нативного воспроизведения или нового решения владельца. То же в README:50 | `crates/core/sefer-segment/src/support/node.rs`, `Node::write_next` |
| C246 | Устаревший или двойной free после повторной выдачи блока освобождает блок текущего владельца (Small и Large) | `OPEN — tracked residual`; ждёт решения владельца | `free/dealloc_own_base.rs` |
| C23 | `InitStateGuard` при unwind не отличает «до записи» от «после записи» `HeapCore` | `OPEN, residual — not a proven bug, no currently-reachable trigger` | fallback-куча, `INIT_STATE` |
| C229 | FFI-тип `RtlDllShutdownInProgress` объявлен и вызван по-разному | `OPEN — tracked`; устар. | `crates/platform/sefer-platform/src/process_exit.rs` |
| C6 | Пример `r29_3_decomposition_gate` падал с `STATUS_ACCESS_VIOLATION` нативно на Windows | строки Status нет | `examples/r29_3_decomposition_gate.rs` |
| C227 | Список границы soundness в `src/lib.rs` неполон (`dealloc_routing`, `reclaim_sidecar_record`) | `PARTIAL — R6-T37 landed; the membrane-list gap remains` | `src/lib.rs` |
| C5, C7, C8, C9 | Диагностические `dbg_*`-хуки, трогающие метаданные | исторические записи (так их называет шапка файла); внутри отметки `[FIXED ...]` | `crates/core/sefer-alloc-core/.../decomp_hooks.rs` |

### 2. Гонки и порядок атомиков

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C186 | Захват route pin под shard-lock против unlink и последнего освобождения не смоделирован | `OPEN — confirmed static model gap ... not a demonstrated race` | `loom_r11_small_sidecar` |
| C160 | `EpochRegion::remote_free_pending` - Relaxed-подсказка; доказательства соответствия модели коду нет | `OPEN` | `crates/containers/sefer-concurrent/src/epoch/epoch_region.rs` |
| C263 | Во время `PUBLISHING` THP-настройки другой поток видит умолчания, проигравший считает лишний конфликт | `OPEN, declared limitation, conservative direction` | `crates/core/sefer-policy/src/policy/large_thp_runtime/thp_tuple_cell.rs` |
| C226 | Feature `internals` меняет синхронизацию того пути, который затем тестируется | `PARTIAL` | `maintenance_service.rs`, `fallback.rs` |
| C194 | Нет подтверждения weak memory на реальном ARM | `OPEN — unverified platform coverage hypothesis`; также README HL «ARM weak-memory is partial coverage» | CI aarch64 / macOS |
| C248 | Чужой free блока, лежащего в магазине владельца | `OPEN, residual — not a proven bug` | reclaim, магазин |
| P62 | Порядок link-cell в `tagged-index-stack`: замер Acquire/Release | `OPEN — measurement-only` | `crates/primitives/tagged-index-stack` |

### 3. Взаимоблокировки, зависания, реентрантность

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C185 | Выход процесса на Windows: замок убитого потока не освобождается | `PARTIAL — hang reproduced ... and bounded by a loader-shutdown detector ...; documented residuals remain open`; остатки также в README «Process exit on Windows» | `process_exit.rs`, `tests/con01_exit_stranded_lock.rs` |
| C196 | Первый доступ к OS-keyed TLS может войти в установленный аллокатор | `OPEN — unverified platform hypothesis` | TLS-путь |
| C294 | `OnceLock<Instant>` на пути аллокатора; на не-futex Unix (macOS) ожидающий может аллоцировать | `OPEN — read from source, NOT verified by execution` | `alloc_core_small_pool_impl.rs`, `small_pool_clock_nanos` |
| C221 | Разрешение `RtlDllShutdownInProgress` внутри ожидания замка; abort из `HeapLease::drop` при panic | `PARTIAL — ... hypotheses are documented, not proven` | |
| C228 | `start_maintenance()` необратим, его может включить любая зависимость; при невозможности запуска - abort | `PARTIAL`; ждёт решения владельца об opt-out. README HL | maintenance service |
| C230 | Спины без FIFO-справедливости | `PARTIAL — R6-T26 TTAS/backoff landed`; нет замера под конкуренцией | shard-lock, fallback-lock |
| C191 | Поиск в заполненной хеш-таблице не ограничен (если инвариант уже нарушен) | см. тему 8 | `hash.rs` |

### 4. Жизненный цикл потоков и куч, fork

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C152 | Нет `pthread_atfork`: в потомке многопоточного `fork()` возможны зависание и потеря памяти | `OPEN — the contract is documented, the handling is not implemented`; README «Fork safety» | `src/global/sefer_alloc/core.rs` |
| C203 | Может ли `thread::scope` вернуться до TLS-деструкторов | `OPEN — hypothesis about std, not about this crate; not executed` | `crates/containers/sefer-concurrent/src/pinning.rs` |
| C295 | Флейк `thread_exit_releases_cached_pins_and_balances` | `OPEN — mechanism NOT proven` | `tests/b4_r1_pin_cache.rs` |
| C262 | Повторно взятая или fallback-куча с другой THP-настройкой молча её игнорирует | `OPEN, declared limitation` | `claim.rs` |
| README HL | Более 4096 живых куч: общий fallback под спинлоком | заявленное ограничение | `MAX_HEAPS` |
| README HL | Нельзя выгружать код аллокатора и делать fork при работающем worker | заявленное ограничение | |

### 5. Отказы ОС и нехватка памяти

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C48 | macOS: `decommit()` не гарантирует возврат памяти и нули после `recommit` | `OPEN — mitigated ...` | `crates/platform/aligned-vmem` |
| C92 | `DecommitOutcome::Refused`: покрытие тестами | `OPEN — and WIDENED by task #1210: the gap is now TOTAL`; при этом карточка называет восстановительный тест через fault injection | `aligned-vmem` |
| C266 | Отказ регистрации при reuse из Large-кэша нельзя внедрить в тест | `OPEN, declared test gap` | `alloc_core_large.rs` |
| C146 | Тест best-fit иногда не получает ~316 MiB от ОС | строки Status нет; ждёт следующего падения | `tests/large_cache_extended_mixed_size_best_fit_fifo.rs` |
| P52 | Вторая huge-попытка после отказа первой | `NULL — deliberately NOT changed` | `aligned-vmem/src/os/unix.rs` |
| P47, P49 | Заведомо неудачный `VirtualAlloc(MEM_LARGE_PAGES)` | `deferred` | `aligned-vmem/src/os/windows.rs` |
| README HL | Больше 4095 живых Large: `alloc` возвращает null, потребитель обычно завершается через `handle_alloc_error` | заявленное ограничение | `segment_table/mod.rs` |

### 6. Арифметика и границы

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C297 | Нет неограниченного доказательства арифметики (кандидат Anneal) | `OPEN, watch only. Owner decision 2026-12-09` | план `docs/plans/2026-12-09-anneal-formal-verification-plan.md` |
| C265 | Нет Kani-доказательства `ThpAdvice::extent` | `PARTIAL` | `sefer-policy` |
| C73, C285 | Сканер подстановки compile-time `PAGE` вместо реального размера страницы имеет слепые зоны; C285: проверено ноль production-аргументов | `OPEN (tracked residue, deliberate)`; `OPEN — reproducible coverage gap` | `scripts/verify-vmem-page-constant-call-sites.mjs` |
| C74 | Поведение при странице больше 4 KiB проверено симуляцией | `OPEN (tracked residue, NARROWED)` | |
| C159 | Пустой список ядер даёт runner с нулём рабочих | `OPEN — unconfirmed`; проверки на пустоту в коде по-прежнему нет | `crates/containers/sefer-concurrent/src/pinning.rs:122-140` |
| P94 | Не проверено по asm, был ли bounds check на слотах магазина | `OPEN — code change landed with R6-T13, asm not checked` | `alloc/hot.rs` |

### 7. Контракт GlobalAlloc

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C166 | Чужой free внутреннего указателя: по исходному тексту - abort владельца | `OPEN — известный остаток hardening-класса`; устар. в части механизма | `sidecar_bitmap.rs` |
| README HL | Чужой free, чей offset совпал с началом живого блока, принимается | заявленное ограничение | |
| README HL | Free с неверным классом при случайной делимости ловит только `hardened` (~33 Ir/free) | заявленное ограничение, решение владельца | |
| C231 | Документация не говорит об отложенном abort в чужом потоке-владельце | `PARTIAL` | README |
| C193 | Нет случайного дифференциального теста поставляемых `HeapCore`/`SeferAlloc` до merge | `OPEN — confirmed static coverage gap` | |
| P83 | Уменьшающий `realloc` Large всегда переносит блок | `NO-GO under the pre-registered gate`; оставлен для пересмотра | Large `realloc` |

### 8. Устойчивость к порче и двойному free

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C247 | После нижнего порога проверок `next` остались: нет safe-linking XOR; проверка по карте классов только на free своим потоком | `OPEN, residual — the R6-T06 minimum landed` | `Node::continuation_offset_or_fatal` |
| C201 | `production` не проверяет `next` | `OPEN — deliberately not executed`; устар. | free-list |
| C191 | В release не сдерживается порча холодных метаданных: free-stack, пул, хеш | `OPEN — confirmed static release-containment gap` | `segment_table_impl.rs`, `hash.rs`, `alloc_core_small_pool_impl.rs` |
| C202 | Старые места abort без диагностической строки | `OPEN — deferred` | `sefer-platform/src/fatal.rs` |
| C246, C166, C164 | двойной free, внутренний указатель, protector | см. темы 1 и 7 | |
| P21, P45, P121 | Удешевление оракулов двойного free и проверок flush | `honest reject`, `honest reject`, `NO-GO by the pre-registration` | магазин, flush |

### 9. Данные, оставшиеся в переиспользованных блоках

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C48 | macOS: старые байты видны после `decommit` и `recommit` | `OPEN — mitigated ...` | `aligned-vmem` |
| P25 | `virgin-zero-skip`: обнуление опирается на virgin-бит | `REOPENED`; opt-in, ждёт согласия владельца на изменение состава | README «Additive features» |
| P96 | `alloc_zeroed` маленьких блоков вызывает memset переменной длины | `OPEN — tracked` (задача R6-T39) | `Node::zero` |

Карточки об остаточных данных прошлого владельца как угрозе раскрытия нет.

### 10. Исчерпание ресурсов

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| README HL, P4 | 4095 одновременно живых Large; расширяемая таблица | README: ограничение; P4: `design-only, deferred` | `MAX_SEGMENTS` |
| README HL, P28 | Large округляется до 4 MiB (260 KiB занимает 4 MiB); `exact-span-large` не продвинут | ограничение; `CONDITIONAL-GO, not promoted` | `platform/os.rs` |
| README HL | Без `alloc-decommit` пустые сегменты не переиспользуются | заявленное ограничение | |
| README | Large-кэш до 256 MiB на кучу; бюджет по умолчанию без общего потолка на размер span | заявлено; см. P27 | `LargeCacheConfig` |
| P48, P53 | 64-bit Unix резервирует `size + align` адресов | `design-only, deferred`; `OPEN as a recorded trade-off` | `aligned-vmem/src/os/unix.rs` |
| C155 | `numa-shim`: первый `current_node()` переполняет стек 64 KiB без оптимизации | `OPEN — documented-but-wrong residual` | `numa-shim`, `topology()` |
| P108, C253 | Большой кадр стека первой аллокации и пробелы его проверки | `OPEN [L]`; `OPEN` | `tests/b4_30_first_alloc_min_stack.rs` |

### 11. Цепочка поставок и безопасность CI

| Номер | Суть | Состояние | Место |
|---|---|---|---|
| C140 | Actions и установщики в основном не закреплены по SHA | `OPEN — deferred, no fix scheduled`; подтверждено: теги `@v5`, `@stable`, `@nightly`, `@v2` | `.github/` |
| C287 | Ключ кэша лицензий не учитывает тело composite action | `OPEN — source-confirmed cache invalidation gap` | `scripts/license-check-fingerprint.mjs` |
| C85 | Dev-зависимость `captrack` 0.1.1 ради одного теста | `OPEN — ... per explicit user decision` | `sefer-region` |
| C234 | Любая зависимость может включить feature, меняющий аллокатор | `OPEN — tracked`; частично устар. | `Cargo.toml`, README |
| C55 | Бенчмарк упакованного `sefer-region` может писать вне своего каталога | строки Status нет; ждёт API в `bench-scale-tool` | `benches/region_bench.rs` |

### 12. Горячие пути

| Номер | Суть | Состояние |
|---|---|---|
| P146 | Windows: `wild` отстаёт от mimalloc (1.0941; EPYC 7763 - 1.1285) | `OPEN — the Windows speed gap is active work by owner decision`; ждёт решения: исключение или новый рычаг |
| P174 | `large_dense` с `dense-large-huge`: время 1.17, пик 1.12 | `OPEN ... Parity with mimalloc is not reached`; устар. |
| README HL | Однопоточный путь мелких блоков в 1.2-2 раза медленнее mimalloc | заявленное ограничение; спорно, см. устаревшие |
| P114, P151, P55 | Разбор отставания пачек; 16/64 Б из-за меток живости; профилирование | `OPEN [A] — attribution direction fixed`; `closed as a structural residual unless the owner accepts a safety trade`; `OPEN / DEFERRED — owner explicitly parked this` |
| P169, P170, P171, P172, P173 | Части `production-fast` вне `production` | `OPEN — ... not in production` |
| P67, P88, P94, P96, P64 | Неизмеренные идеи и правки: `inline(always)`, OPT-01...13, bounds check, memset, `FREE_PARK_CAP` | `OPEN` |
| C264 | Влияние роста `SegmentHeader` до 144 байт на Ir | `OPEN — UNKNOWN until CI iai output exists` |
| P16-P24, P44, P119, P122, P123, P126, P128, P133, P134, P139-P144, P9, P113 | Уже измеренные и отвергнутые идеи: bloom, clz-класс, подсказки поиска сегмента, `FLUSH_N`, карта сегментов, класс из state byte, inline-цепочки склада и др. | `honest reject`, `NO-GO`, `rejected` или `NULL`; не предлагать заново без нового триггера карточки. P113: вопрос K=4 владельцу открыт |

### 13. Многопоточная нагрузка

| Номер | Суть | Состояние |
|---|---|---|
| P147 | Вторая фаза владельца после волны чужих free: 1.9-3.9 от mimalloc в исходном замере | `open`; Windows и RSS не измерялись |
| P148 | Route pin cache: хвост при 64 сегментах | `shipped as perf(runtime); хвост m = 64 открыт` |
| P70 | Конкуренция за терминальный sidecar и его память | `OPEN — ... unmeasured` |
| P97 | Проход worker каждые 10 ms может инвалидировать линию `HeapCore` | `PARTIAL — the TTAS half landed; false-sharing axis not measured` |
| P66, C230 | Порог спинов fallback; справедливость | `OPEN — low priority`; `PARTIAL` |
| P73 | Копии при записи в регионах, `len` в `ShardedRegion` | `OPEN — hypotheses only` |
| P2 | Пакетный отложенный reclaim | `design-only, deferred` |
| P34 | Общий бенчмарк на 64+ живых сегмента не моделирует фрагментацию | `[L] low-priority` |

### 14. Использование памяти

| Номер | Суть | Состояние |
|---|---|---|
| P27 | Large-кэш удерживает до 256 MiB на кучу | `retention cost CONFIRMED`; умолчание не менялось |
| P28, P29, P30, P26 | `exact-span-large`, `large-reserved-capacity`, `large-cache-extended`, `small-segment-lazy-commit` | `CONDITIONAL-GO, not promoted` (P26: `deliberately NOT promoted`) |
| P64, P68, P69, P100, P71 | Правки RSS выпущены, эффект не измерен | `OPEN` |
| P65 | Новая резервация 4 MiB при пустом сегменте в пуле | `OPEN — ... design question survives` |
| P78(b) | Sidecar 288 KiB на Small-маршрут | `OPEN — hypotheses only` |
| P38 | Частичный `trim_current_thread()` | `not started` |
| P3, P5, P6, P131 | Слой page-run, выравнивание классов, MediumExtent, sidecar с одной картой | `NO-GO now`; `design-only, CONDITIONAL GO`; `design-only`; `DEFERRED` |
| P174 | Пик `large_dense` 1.12 от mimalloc | устар. |
| README | `windows-64k-pages`, `peak-retention` (общий бюджет 768 MiB), huge-page режимы повышают RSS | заявленная цена opt-in |

### 15. Хвосты задержек

| Номер | Суть | Состояние |
|---|---|---|
| P147 | Самый длинный вызов владельца 11-58 раз длиннее mimalloc (исходный замер) | `open` |
| P78(a) | Одно посещение maintenance может сделать много возвратов ОС | `OPEN — hypotheses only`; SLA нет |
| P42 | Шаг проверки часов 64: пиковая пауза decay не ограничена при редких событиях | `partially resolved`; пик зависит от шага |
| P71 | p99 `dealloc_batch` | `OPEN — low priority` |
| README | Decay идёт только по событиям владельца; молчащий поток держит кэш | заявлено; `docs/reviews/2026-12-13-external-review-triage.md` строка 5: `not confirmed` как дефект |

### 16. Достоверность измерений

| Номер | Суть | Состояние |
|---|---|---|
| P31, P33, P36 | Ошибки отчётов раундов 30-32 | `filed, not fixed`; устар.: внутри карточек отметки исправления |
| P37, P40, P41, P43 | Незакоммиченные логи; имя CSV без `_GATE`; SHA родителя вместо своего; пробел политики файлов | `resolved (exempted)`; `[A] active — trivially fixable`; `[L]`; частный случай `CLOSED` |
| P74 | Плечо `sefer` собирается с `alloc-global`, а не `production` | `OPEN — measurement-hygiene gap`; в скрипте так и сейчас |
| P89 | `mimalloc_bootstrap_proxy` недетерминирован по Ir | `OPEN — observed once` |
| P115 | Единица повтора - процесс, а не итерация | `DONE (measurement)` |
| P169-P171 | Части `production-fast` мерены только вместе | `OPEN` |
| README HL | NUMA-ускорение не мерено на железе; цена maintenance worker не измерена | заявленное ограничение |
| `docs/reviews/2026-12-19-runtime-since-1212.md` | Числа из сообщений коммитов обзором не проверялись | `Left unverified` |

### 17. Качество решений

| Номер | Суть | Состояние |
|---|---|---|
| C166, C246 | Осознанный выбор «дёшево» вместо полной защиты | см. темы 7 и 8 |
| P54 | `aligned-vmem`: кортежи без имён, монолитный `lib.rs` | `OPEN, deferred by decision`; ожидание MAJOR |
| P35 | У `batch-api` нет потребителя | `RECONFIRMED` |
| C240 | Длинные функции с плотной сеткой cfg, дублирование | `PARTIAL`; R6-T19 не начат |
| Triage 2026-12-13, строка 8 | Слияние двух cfg-копий flush, задача #429 | `follow-up`, после P428 |

### 18. Границы крейтов и слоёв

| Номер | Суть | Состояние |
|---|---|---|
| C300 | Код в `mod.rs`: 4 файла из 53 | `OPEN — inventory complete; no automatic check exists` |
| C238 | Несколько типов в файле, лишний `pub`, `#[path]` | `OPEN — tracked`; частично устар. (R6-T41 «ЧАСТИЧНО» в `docs/agent_reviews_round6/R6_T41_T45_U26_REPORT.md`) |
| План `docs/plans/2026-11-15-workspace-restructure-plan.md` | Разделение на крейты; `segment` + `route` считаются одним слоем | исторический STOP заменён решением владельца |

### 19. Сочетания features

| Номер | Суть | Состояние |
|---|---|---|
| C161 | Предупреждения в сочетаниях без строки `-D warnings` | `OPEN — cosmetic`; отчёт R6-U26 говорит о добавленной строке clippy |
| C95, C195 | Негативные проверки features и powerset без подтверждённого планового прогона | `PARTIAL / OPEN`; `OPEN` |
| C197 | `hardened` + `batch-api` не выполняется под Miri | `OPEN — confirmed static feature-coverage gap` |
| C204 | Тест promoted Large free не собирается ни одной строкой CI | `PARTIAL — ... the gate gap remains`; имени теста в `scripts/` и `.github/` нет |
| C158 | `numa-aware`: старые биты каталога остаются в unknown bucket | `OPEN — directory accuracy/perf residual, not memory corruption` |
| C245 | Предикат cfg скопирован вручную 18 раз | `OPEN — tracked`; устар. |
| C88 | `aligned-vmem/huge-pages` не собирается на MSRV | `OPEN`; устар. |

### 20. Настройки и умолчания

| Номер | Суть | Состояние |
|---|---|---|
| P27 | Умолчание 256 MiB на кучу | измерено, не менялось |
| C262, C263, C272 | Конфликты THP-настроек и ограниченный режим Auto | `OPEN, declared limitation` |
| C235 | Конфликты конфигурации сообщаются двумя API | `OPEN — tracked` (R6-T49) |
| C228 | Включение worker любой зависимостью | `PARTIAL` |
| P25, P26, P28-P30 | Нерешённые продвижения features | см. выше |
| План 2026-12-06, раздел 6 | Порог huge-page 8 MiB, совет для первого сегмента, цена памяти | `Owner decisions that are pending` на дату плана |

`docs/FEATURE_PROMOTION_STATUS.md`: `free-lane-own-bank`, `small-lane-batch`, `peak-retention` - `NEVER-DECIDED`; `windows-large-spans` и `large-region` - `owner exception`; `medium-classes-wide` - `NO-GO`.

### 21. Публичный API и semver

| Номер | Суть | Состояние |
|---|---|---|
| C235, C236 | Форма API конфликтов; `missing_docs` | `OPEN — tracked`; C236 частично устар. |
| C199 | Геометрия `SegmentLayout` зависит от features, документация молчит | `OPEN — source/docs-confirmed documentation gap` |
| C29 | `deny(missing_docs)` в публикуемых крейтах | `OPEN — low severity, pre-publish-decision item` |
| C234 | Аддитивные features | см. тему 11 |
| P54 | Изменения `aligned-vmem` только в MAJOR | `OPEN, deferred by decision` |

### 22. Запахи кода

| Номер | Суть | Состояние |
|---|---|---|
| C239 | Файлы у предела 1000 строк; плотность комментариев 57 % | `OPEN — tracked`. Сейчас: `segment_table_impl.rs` 999, `dealloc_own_base.rs` 997, `alloc_core_small_impl.rs` 984 |
| C240, C244, C245 | Длинные функции; магические числа и `STATE_*`; лестницы cfg | `PARTIAL`; `OPEN`; `OPEN` |
| Обзор 2026-12-19, F-1 | Те же файлы у предела | `P3 / OBSERVED` |

### 23. Мёртвый код

| Номер | Суть | Состояние |
|---|---|---|
| C241 | Общий `allow(dead_code)` на модули | `OPEN — tracked`; устар. |
| C242 | Мёртвое зеркало стека в `loom_shim` | `OPEN — tracked`; устар. |
| C167 | Loom-модели `tagged-index-stack` без production-потребителя | `PARTIAL / OPEN` |
| Triage 2026-12-13, строка 8 | Скопления неиспользуемых диагностик больше нет | `confirmed, with a split` |

### 24. Комментарии и документация

| Номер | Суть | Состояние |
|---|---|---|
| C154 | История задач в комментариях `src/` | `OPEN — broad task-history prose debt remains deferred` |
| C243 | Устаревшие комментарии, ~135 ссылок на несуществующие файлы | `PARTIAL`; полный пересчёт не подтверждён |
| C227, C231, C199 | см. темы 1, 7, 21 | |
| C10, C20, C21, C67, C89, C237 | Мелкие записи о CHANGELOG, сообщениях коммитов, нумерации | `OPEN` или без строки Status; C67 и C237 - записи без исправления |

### 25. Тесты

| Номер | Суть | Состояние |
|---|---|---|
| C146, C147, C295 | Редкие флейки | см. выше; C147: `OPEN — one CI observation`, `tests/class_aware_dirty_routing.rs` |
| C13 | Устаревшие бинарники при общем `CARGO_TARGET_DIR` | `OPEN, moved from [A] to [T]` |
| C70 | То же между worktree | `MITIGATED — not fully closed` |
| C153 | Локальный `rustc`/`link.exe` убивает посторонний `taskkill` | `OPEN — the cause is outside this repository` |
| C192 | Proptest хеша использует не production-вставку | `OPEN — confirmed static oracle mismatch` |
| C193, C266, C267, C25, C50 | Недостающие тесты: дифференциальный, reuse Large, reclaim THP, compile-fail, `page_size()` | `OPEN`; у C25 строки Status нет |
| C277 | `classify-tests` не видит глобальное состояние | `OPEN — needed before P0.3/P0.4`; пилот закрыт NO-GO |
| Обзор 2026-12-19, F-2 | Два теста `free_route_bank_first` могут молча пропускаться | `P3 / OBSERVED` |

### 26. Формальные и модельные проверки

| Номер | Суть | Состояние |
|---|---|---|
| C17 | Unsafe-швы без Miri/loom/Kani | `PARTIALLY RESOLVED — 2 seams remain genuinely uncovered (accepted risk)`; частично устар. |
| C256 | Loom-модели не привязаны механически к коду | `OPEN — plan accepted`; остаток P20 |
| C186, C160, C167, C265, C197, C222 | Пробелы моделей и Miri | см. выше; C222: `PARTIAL`, нет подтверждённого прогона |
| C171 | Miri отвергает `crossbeam-epoch 0.9.20` | `OPEN — observed interpreter failure` |
| C84 | Два текстовых сторожа `aligned-vmem` выключены под Miri | `OPEN as an accepted, recorded coverage reduction` |
| C190 | Опись Miri расходится с CI | `OPEN, narrowed` |
| C271, C288, C286 | Нужны новые подтверждения на текущем исходнике; shim Loom-модели | `OPEN` |
| C289 | Потеря runner в `kani proofs` | `OPEN — cause not established` |

### 27. CI и скрипты

| Номер | Суть | Состояние |
|---|---|---|
| C290 | Проверка `dbg`-хуков слишком мягкая | `OPEN — checker-wide laxness remains unresolved` |
| C82, C87 | Три скрипта вне gate; границы `verify-ci-sentinels` | `OPEN on a THREE-script residue`; `OPEN as a durable record of scope` |
| C189 | Свежесть доказательств | `PARTIAL` |
| C200 | Красный плановый прогон не был замечен; suppression LeakSanitizer | `PARTIAL`; ждёт решения владельца о правиле |
| C253, C72, C76 | Нет части строк: стек на Windows, release `aligned-vmem`, page-safety тест | `OPEN`; `PARTIALLY CLOSED`; `OPEN` |
| C282, C283, P156 | Критический путь CI и шарды Miri | `OPEN` |
| C276 | Зависание `test-inventory.mjs --ref` на Windows | `OPEN — hang NOT reproduced here` |
| P50 | Падение корневого теста скрывает проверки `aligned-vmem` | `OPEN` |

### 28. Переносимость и готовность к выпуску

| Номер | Суть | Состояние |
|---|---|---|
| C43, C60 | BSD, Android, tvOS, watchOS не исполнялись | `PARTIALLY OPEN`; `OPEN — not urgent` |
| C58, C198 | 32-bit не исполняется; диагностика цели без 64-bit атомиков не проверяется | `OPEN` |
| C59b | Успешный путь `MEM_LARGE_PAGES` на Windows не исполняется | `OPEN` |
| C44, C47 | `numa-shim`: нет проверки реального `mbind` | `OPEN`; устар. |
| C26 | macOS + Miri для `numa-shim` | `OPEN — pending empirical confirmation`; job есть, прогон не смотрел |
| C194, C196, C294, C48 | ARM, TLS, macOS | см. выше |
| C24, C28, C90-C113, C141, C142, C144 | Публикационные аудиты | в основном `OPEN` у завершённой кампании; устар. |
| P57-P61 | Идеи скорости `aligned-vmem`, `numa-shim`, `tagged-index-stack` | `OPEN`, в основном не измерены |

### Устаревшие карточки

Проверено чтением и поиском по дереву, без сборок.

| Где | Что записано | Что в дереве |
|---|---|---|
| `docs/CORRECTNESS_OPEN_ITEMS.md`, «Card census» | В `[A]` карточки 1, 2, 11, 13, 62, 162, 163 | В `ACTIVE.md` карточек нет; таблица того же файла ведёт их в другие файлы |
| C201 | `production` доверяет испорченному `next` | `continuation_offset_or_fatal` вызывается в `alloc_core_small_impl.rs:350,612` и `free_group.rs:138,148`; C247 говорит о нижнем пороге проверок без флага. Верен лишь остаток: полные проверки только в `hardened` |
| C229 | Типы FFI разные | `process_exit.rs` содержит один `transmute` к `fn() -> u8` |
| C241 | Общий `allow` в `src/lib.rs:457-493` | `src/lib.rs:319`: «no blanket `allow(dead_code, unused_imports)`»; остались точечные |
| C242 | Зеркало стека живо | В `loom_shim.rs` его нет; отчёт R6-U26: «зеркало удалено» |
| C245 | 18 ручных копий | Есть макрос `medium_promotion_reachable!`; остальные части карточки не проверял |
| C236 | `missing_docs` не включён | `src/lib.rs:185` содержит `#![warn(missing_docs)]`; `allow` на строках 317, 345, 358 |
| C234 | «no documented stance» | README, раздел «Additive features can change the global allocator». Технического запрета по-прежнему нет |
| C88 | Нет MSRV-строки | `.github/actions/ci-msrv/action.yml:59-81` проверяет `aligned-vmem --all-features` |
| C276 | Скрипта нет в дереве | `scripts/test-inventory.mjs` есть; зависание не проверял |
| C44, C47 | Реальный `mbind` не проверяется | `ci-numa-shim-mock/action.yml` описывает строку против реального Linux `mbind(2)`; есть `tests/policy_oracle_linux.rs` с `get_mempolicy` |
| C166 | Лист «uniform» публикует любую гранулу | README HL и C231 (R6-T28): класс только в стартовой грануле, внутренний указатель отбрасывается. Код producer не читал |
| C17 | Упоминает `class-aware-dirty` в `production` | В `production` этой feature нет (`Cargo.toml:598`) |
| C97-C106 и соседние | Выпуск 0.2.0 ещё впереди | Есть теги `aligned-vmem-v0.2.0` и `numa-shim-v0.2.0`; версии в `Cargo.toml` 0.2.0. crates.io не проверял |
| C28 | Имя `racy-ptr-cell` ждёт решения | C138: опубликован как `once-ptr-cell` 0.1.0; тег есть |
| C24 | README обещает публикацию всех 11 крейтов | README:1091 говорит о 20 участниках и называет неопубликованные |
| C5, C7, C8, C9, P31, P33, P36 | «не исправлено» в заголовке | Внутри отметки `[FIXED ...]` либо описание исправлений; часть подпунктов могла остаться |
| C8 | Ссылка на `tests/dbg_hook_safety_tripwire.rs` | Файла нет; работает `scripts/verify-dbg-hook-safety.mjs` |
| P174 | 1.17 и 1.12; ждёт решения по P162 | P162, P176 закрыты 2026-12-24; P668 даёт `large_dense` 1.0110 на Linux для `production-fast`. Для одной `dense-large-huge` новых чисел не искал |
| `docs/FEATURE_PROMOTION_STATUS.md` | `production` из 7 features с `class-aware-dirty` | `Cargo.toml:598`: 9 features, её нет, добавлены `large-cache-adaptive`, `small-pool-adaptive`, `compact-segment-prefix` |
| Там же | `virgin-zero-skip` - `DECIDED — NO-GO` | P25: `REOPENED`, замер шёл не на том слое |
| README «Memory policy» | `windows-large-64k-pages` «in no bundle» | Входит в `production-fast` (`Cargo.toml:609`), P178 закрыта |
| README HL | Мелкие блоки в 1.2-2 раза медленнее mimalloc | План 2026-12-06 приводит P308: быстрее в 11 из 12 ячеек; возможно, разные нагрузки |
| Triage 2026-12-13 | Отчёт P428 «pending» | `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md` существует |
| План 2026-12-06, раздел 2 | G1 на Linux проигрывает (1.13-1.31) | Более поздние P638 и P668 (для `production-fast`); P164 закрыта |
| C239, обзор 2026-12-19 F-1 | 997/984; 995/991/972 | Сейчас 999, 997, 984; `hot.rs` 833 |

Дополнительно: в README:44-57 абзац о P1-box вставлен в середину предложения о лимите `MAX_SEGMENTS`, текст разорван.

### Слабо покрытые темы

Пустых тем нет. Мало записей:
1. Тема 9: нет карточки об остаточных данных прошлого владельца в блоке, только обнуление и macOS.
2. Тема 11: нет записей о правах токенов workflow, секретах и защите ветки как открытых карточек; есть закрепление по SHA, кэш лицензий, `captrack`.
3. Тема 15: нет карточки с целевым p99/p999 для обычных `alloc`/`free`; есть отдельные неизмеренные вопросы.
4. Тема 13: нет карточки о масштабировании выше T=4 на поставляемой сборке; план 2026-12-06 упоминает расширение (#321).

## Not verified

1. Карточки читались по заголовку, статусу, текущему выводу и триггеру; длинные истории - выборочно. Подпункты C5, C8-C10, P31, P33, P36 по одному не сверялись.
2. Архив `docs/perf/OPEN_ITEMS_ARCHIVE.md` и `docs/correctness-open-items/ARCHIVE.md` не читались; `RESOLVED.md` не читался целиком.
3. Состояние прогонов GitHub Actions и публикаций на crates.io не проверялось.
4. Из `docs/plans/` прочитаны план 2026-12-06 почти целиком и планы 2026-11-15 и 2026-12-09 по заголовкам и отдельным строкам.
5. Вывод «устарело» сделан по тексту кода, без сборок и тестов.
6. Отсутствие карточки в «слабо покрытых темах» установлено по просмотренным заголовкам и статусам, не полнотекстовым поиском.

## Next steps

1. Сверять находки девяти аудитов сначала с таблицей своей темы, затем с «Устаревшими карточками»: совпадение с устаревшей карточкой требует проверки кода.
2. Отдельной документационной задачей закрыть или обновить перечисленные устаревшие карточки, начиная с C201 (противоречит C247) и C229.
3. Вопросы, ждущие владельца: P146 (`wild` на Windows), C246 (метка поколения), C228 (opt-out для worker), P113 (K=4), P25 (`virgin-zero-skip`), C200 (правило чтения плановых прогонов).
