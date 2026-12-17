# P604: Dense `large_dense` THP-остаток — по-VMA диагностика (вариант B, task #489, design only)

## 1. Scope

Design document only. Никакого измерения, никакого CI-слота, никаких правок кода/`Cargo.toml`/`.github/**`/дефолтов в этой задаче. Единственные артефакты P604 — этот документ, одна строка Update в карточке 162 `docs/perf/OPEN_ITEMS.md` и строка `[docs]` в `CHANGELOG.md`. Предложенная диагностика (§5) НЕ реализована; реализация и слот — отдельная будущая пре-регистрируемая задача. Каждое число/код-утверждение несёт источник (`path:line`).

## 2. Allocator layer under test

Судья вызывает `SeferAlloc` напрямую: `Arm::Sefer => SEFER.alloc(l)` (`examples/g1_wild_judge/dispatch.rs:75`), `SEFER.dealloc` (`:219`), `SEFER.realloc` (`:363`); `mi` — прямой binding `static MI: mimalloc::MiMalloc` (`examples/g1_wild_judge/enabled.rs:197`). `#[global_allocator]` не участвует (P404:18 «There is **no `#[global_allocator]`** involvement»). Все выводы P604 относятся только к direct-call пути судьи.

## 3. Prior art (сокращённо)

- P603 Variant A (`docs/perf/P603_DENSE_THP_BACKING_RESULTS.md`): row e TRIGGERED — top-бин `ge_16mib` несёт лишь 44.0/48.7/48.8/48.0% non-THP Rss четырёх thp-армов (P603 results:263); a1 NOT SUPPORTED 0/4 (P603 results:264); non-THP Rss thp-армов 561260/591976/577056/601156 KiB против `sefer` 760384 KiB, `mi` 316 KiB (P603 results:28). НЕ установил: `THPeligible`, выравнивание, per-VMA записи (P603 results:38); хост AMD EPYC 7763, `enabled=madvise`, `defrag=madvise` (P603 results:15,87).
- P303 (`docs/perf/P303_LARGE_NOHUGEPAGE_FINAL_PATCH.md`): ядро делит/сливает VMA по границам advice-геометрии — «16 fresh 4 MiB Large blocks … on the base binary they sit in one merged VMA» (P303:12, оракул-строка P303:124). Под `madvise` пин нейтрален кроме `large` 1.018 [1.004; 1.033] (P303:11); «PR 394 is merged» (P303:15).
- P404: per-VMA пересечение hg/nh из агрегатов невосстановимо (P404:38); P602: остаток dense-gap — класс kernel/page-fault, «the lever choice stays UNKNOWN» (P602:33); P415: `large` thp2 RSS +153.0 MiB VIOLATION (P415:35).

## 4. Question и разбиение остатка

Question: что физически занимает остаток non-THP Rss (≈ 561–601 тыс. KiB, P603 results:28) на thp-армах `large_dense` при `madvise`/`madvise`?

Кросс-таблица §5 разбивает non-THP Rss (Σ(Rss−AnonHugePages)) арма на ТРИ исчерпывающих класса — каждая VMA попадает ровно в один класс, доли в сумме дают 1:

| Класс | Приблизительное отождествление | Содержание |
|---|---|---|
| `nh` | P_nh | VMA с флагом `nh` — остаточный `MADV_NOHUGEPAGE`-пин; двойно-флажная hg+nh VMA попадает сюда (приоритет `nh` фиксирован заранее), число двойно-флажных публикуется скаляром |
| `hg` | P_hg ≈ H9 | advised-VMA, THP внутри НЕ материализовался (fault-time неудача); подкласс `hg` с `THPeligible=0` ≈ H11, описательно |
| `none` | P_none ≈ H8 ∪ H10 | пробел покрытия advice: суффиксы advised-спанов (H8) и без-флаговые Large < `min_bytes` (H10). H8 и H10 на этом разрешении НЕ различаются — сказано прямо; их разделение — отдельный будущий шаг (список примеров K §5, размер none-VMA относительно набора {2, 4} MiB суффиксов §4.1, будущий слот с телеметрией advice) |

`THPeligible` — операциональное допущение: поле читается из smaps как есть; `unknown` если строка в блоке VMA отсутствует. Никаких выводов из семантики поля ядром не делается (man/kernel doc не в репозитории). TH11 (THPeligible=0) — ОПИСАТЕЛЬНОЕ наблюдение, БЕЗ порога.

### 4.1 Формула суффикса (все величины — из кода, не из данных)

При дефолтном `ThpExtent::PayloadPrefix` (`advise_fresh_large.rs:230`) и неограниченном бюджете:
- `needed = payload_end = hdr_aligned + size` — аргумент вызова `advise_fresh_large(&segment, size, usable, hdr_aligned + size, …)` (`alloc_core_large.rs:721-722`);
- `usable = ceil(needed / SEGMENT) · SEGMENT`, SEGMENT = 4 MiB (`alloc_core_large.rs:299-308`, `os.rs:80`);
- `hdr_aligned = align_up(size_of::<SegmentHeader>(), page)` = 4 KiB при `align ≤ page` (`alloc_core_large.rs:91-103`; заголовок ≤ PAGE — `layout_asserts.rs:79`);
- `given = floor(min(payload_end, usable_span) / 2 MiB) · 2 MiB` (`advise_fresh_large.rs:230-233`; флор к грануле — `thp_advice.rs:23,45`);
- суффикс = `usable − given`. Для `share`: `Always => LargeThpShare::ONE` (`thp_advice.rs:65`).

Отсюда суффикс принимает значения ТОЛЬКО {0, 2, 4} MiB: `usable` и `given` кратны 2 MiB, `given ≥ usable − 4 MiB` (флор), и суффикс = 0 только при `size ≡ −4 KiB (mod 4 MiB)` (тогда `needed` кратен 4 MiB и `given = usable`).

| Запрос size (align ≤ page) | needed | usable | given | суффикс | Источник формулы |
|---|---|---|---|---|---|
| 16 MiB | 16 MiB + 4 KiB | 20 MiB | 16 MiB | **4 MiB** | `alloc_core_large.rs:299-308,721-722`; `advise_fresh_large.rs:230-233`; `thp_advice.rs:45` |
| 5 MiB | 5 MiB + 4 KiB | 8 MiB | 4 MiB | **4 MiB** | те же |
| 2 MiB + 512 KiB | 2 MiB + 516 KiB | 4 MiB | 2 MiB | **2 MiB** | те же |

Preconditions формулы: все четыре thp-арма — `Always`, min 2 MiB, `PayloadPrefix`, budget 0 (`thp.rs:196-198,306,558-566,594-601`); в сборке слота нет `exact-span-large`/`large-reserved-capacity` (`p603_slot.yml:98,100`; `production` — `Cargo.toml:561`); ветка `usable` — под `#[cfg(not(feature = "exact-span-large"))]` (`alloc_core_large.rs:298-308`); `given = want` отклоняется только при ненулевом бюджете (`advise_fresh_large.rs:237-247`); `needed` задаётся на `alloc_core_large.rs:277` и передаётся в `:721-728`.

Следствия: (M1) суффиксные VMA имеют размер 2 или 4 MiB → лежат ТОЛЬКО в D1-бинах `2_4mib` / `4_8mib`; (M2) на thp-армах P603 весь non-THP Rss этих двух бинов ≤ ≈15.3% суммарного non-THP Rss — дословные напечатанные доли: «85844/561260 = 15.29%» (P603 results:110, `4_8mib`), «72736/591976 = 12.29%» (P603 results:120), «78848/577056 = 13.66%» (P603 results:130), «81956/601156 = 13.63%» (P603 results:140; `2_4mib`-доли 0.00–0.05% там же). Поэтому порог «суффикс-класс ≥ 0.30 non-THP Rss» недостижим на данных P603 (unreachable on P603 data) — он ограничен напечатанными там долями бинов (bounded by the bin shares printed there) — и мог бы сработать только через слияние VMA ядром: смежные Large-спаны сливаются в один VMA (P303:12, P303:124; P603 results:31,35 — `4_8mib` 236 → ~80 маппингов), и тогда none-память соседнего спана попадает в суффикс-клетку. Бит prev-hg не входит в ключ кросс-таблицы; он остаётся описательным полем в списке примеров K.

## 5. Instrumentation (предлагаемая минимальная правка судьи; НЕ реализована)

Ровно один файл: `examples/g1_wild_judge/tail_diag.rs` (864 строки, лимит 1000). `enabled.rs` — ровно 1000 строк — не меняется.

1. Ключ кросс-таблицы = D1-бин (5, `BIN_LABELS` `tail_diag.rs:143-144`) × класс флагов {hg, nh, none} (3; при одновременных hg+nh приоритет `nh` — правило фиксировано заранее, число двойно-флажных VMA — отдельный скаляр за реп) × THPeligible {0, 1, unknown} (3) = до 45 клеток. Значения клетки: число VMA, Σ Rss (KiB), Σ AnonHugePages (KiB); для класса `hg` дополнительно по-клеточный счётчик hg-VMA с `AnonHugePages == 0` (нужен для строки d P603 §9). Эмиссия РАЗРЕЖЕННАЯ — только непустые клетки. Оценка размера записи из формата: ≤ 45 клеток × ~120 B + скаляры ≈ < 6 KB, плюс список K — суммарно < 10 KB на реп (одна оценка, константная, без роста по числу VMA).
2. K = 8…16 примеров VMA с наибольшим non-THP Rss: start, size, `start % 2 MiB`, `size % 2 MiB`, класс, THPeligible, Rss, AH и описательный бит «непосредственный предшественник по адресу — hg» (не входит в ключ).
3. Правки: (a) в существующем `parse_smaps` fold (`tail_diag.rs:286-377`) парсить `THPeligible:` рядом с `Rss:`/`AnonHugePages:` (`:345-353`); (b) start/end уже доступны из `parse_vma_header` (`:227-266`); (c) аккумулятор клетки рядом с `Acc` (`:292`) и `Census` (`:192-196`); (d) эмиссия в `finish_json` рядом с `census_json` (`:792-815`); (e) НОВАЯ fail-closed проверка монотонности: smaps-порядок VMA — свойство ядра, текущий `tail_diag.rs` её НЕ проверяет (в `parse_smaps` нет сравнения с предыдущим заголовком) — реализация обязана проверять `start >= prev_end`, иначе реп INVALID.

Бюджет строк правки (выведен из текущего кода: fold `parse_smaps` `:286-377` ≈ 92 строки, эмиссия `finish_json` `:722-864`, блок `census_json` `:792-815`; selftest-модуля в файле сейчас НЕТ): fold ≈ 40 (THPeligible-строка, класс, клетка, проверка порядка), эмиссия ≈ 30, selftest ≈ 45, суммарно ≈ 115 ≤ 136 запаса (864 → ≤ 1000). Превышение = red flag реализации, не повод поднимать лимит. Старые потребители (D1-бины, `Bin` `:152-158`, JSON-ключи, гейт `enabled` `:451-453`, `host_thp_now` `:530-553`, `rss_gap_pct` `:821-830`) сохраняются дословно; дайджесты p404/p603 читают уже закоммиченные архивы (`--check` byte-compare) и не затрагиваются.

## 6. Слот

Копия `docs/perf/p603/p603_slot.yml` в `docs/perf/p604/` (docs-tree only, manual-only, тот же контракт digest `--collect`). Армы: ВСЕ те же 6 (`sefer`, четыре thp-арма, `mi`) × n = 5 диагностических reps = 30 runs, цена 1 джоб. Остаток воспроизведён на каждом из четырёх thp-армов (P603 results:263), поэтому сокращение лишило бы intra-run компараторов; `sefer` — внутрислотный компаратор, `mi` — near-fully-huge контроль (non-THP 316 KiB, P603 results:28). Режим хоста — D6 in-record (`host_thp_now`, `tail_diag.rs:530-553`) плюс belt-and-braces cat, как в слоте P603 (`p603_slot.yml:79-84`). НИКАКОГО времени: no `ns_per_op`, no cross-host ratio (P603 results:67).

## 7. Executable oracle (fail-closed)

1. Самосогласование: Σ по 45 клеткам (число VMA, Rss, AnonHugePages) = Σ по 5 D1-бинам (при фиксированном правиле приоритета `nh` разбиение определено); иначе реп INVALID.
2. `rss_gap_pct` ≤ 5% в каждом репе (медианы P603 results:76-81; верх min–max `sefer` 0.009 — это rep2 и rep3, P603 results:76, не медиана).
3. D6: `enabled`/`defrag` non-null в каждом диагностическом record.
4. Восходящий порядок адресов VMA проверяется fail-closed (`start >= prev_end`, иначе INVALID) в fold (§5.3(e)); текущий код не проверяет.
5. Скаляр двойно-флажных VMA публикуется в каждом репе.
6. No timing oracle (§6).

## 8. Pre-registered decision table (ДО данных; одно правило, не новые числа)

Порог — правило БОЛЬШИНСТВА, зафиксированное заранее по образцу P603 (`A1_MIN_ARMS = 2`, `p603_digest_rules.py:41`; ≥-семантика доли — `A1_DOMINANT_SHARE = 0.50`, `p603_digest_rules.py:40-42`): класс SUPPORTED на арме, если его доля non-THP Rss арма (KiB/KiB, медиана по 5 репам) ≥ 0.5; исход требует ≥ 2 из 4 thp-армов. Разбиение исчерпывающее (доли в сумме 1), поэтому аргмакс трёх классов всегда ≥ 1/3 — в отличие от 5 бинов P603 — там зарегистрированный порог 0.50 (`p603_digest_rules.py:40`), а отвергнутый до данных 0.20 был математически мёртв (argmax 5 неотрицательных бинов всегда ≥ 1/5, `p603_digest_rules.py:27-30`); 0.5 строго выше дирихле-пола 1/3, т.е. не тривиально истинно, и достижим всякий раз, когда какой-то класс реально несёт большинство (утверждений о данных здесь нет). При нулевой базе арма (Σ(Rss−AH) = 0) арм не поддерживает ни один исход — правила P603 возвращают отсутствие доминантного бина с причиной «zero non-THP Rss» (`p603_digest_rules.py:66-67`).

| Исход | Условие | Следующий шаг |
|---|---|---|
| `none`-доминантный (P_none) | none ≥ 0.5 на ≥ 2 из 4 thp-армов | кандидат-рычаг «покрыть advice-ом no-flag extents»; оценка цены по P316/P415 (P415:35 — `large` RSS-цена `sefer_thp2` +153.0 MiB VIOLATION) и правилу памяти карточки 162; разделение H8/H10 — отдельный будущий шаг (K-список, размер none-VMA против набора {2, 4} MiB суффиксов §4.1, слот с телеметрией advice) |
| `hg`-доминантный (P_hg) | hg ≥ 0.5 на ≥ 2 из 4 | host/defrag/khugepaged-шаг; повторить слот при THP `always` (строка a2 P603 design §9); THPeligible=0-доля печатается описательно |
| `nh`-доминантный (P_nh) | nh ≥ 0.5 на ≥ 2 из 4 | шаг по остаточному пину (аудит источников пина) |
| Ничья/диффузный | ни один класс не ≥ 0.5 на ≥ 2 армах | атрибуция UNDECIDABLE на этом разрешении; читать per-arm топ-класс и K-список описательно; порог НЕ понижается post-hoc |

Контроли selftest (помечены «synthetic control, not data», никогда не входят в отчёты). Отрицательные на каждый исход: синтетический smaps из идеальных VMA с полным AH → все доли классов 0 для соответствующих числителей; none-доминантный — none-VMA без hg-предшественника; hg-доминантный — hg-VMA с AnonHugePages = 0 даёт ненулевой по-клеточный счётчик; положительный для TH11 — клетки с THPeligible=0 печатаются; unknown — VMA без `THPeligible`-строки; nh-приоритет — VMA с hg+nh → класс `nh` + ненулевой скаляр; порядок — убывающие адреса → INVALID.

### 8.1 Строки таблицы P603 §9, которые дизайн разрешает

- b («unadvised weight») и d («hg-VMA с AnonHugePages ≈ 0») — разрешаются НАПРЯМУЮ (по-клеточные суммы и hg-счётчик AH=0).
- c — НЕТ: small-сегменты advised by default и не отделимы этой таблицей.
- a1 — вывод P604 (P603 сам пишет, что Rss-weighted форма осталась UNDECIDABLE-under-Variant-A, P603 results:270): наблюдение «на thp-армах nh 0 (0–0) во всех бинах ≥ 2 MiB; в `lt_2mib` nh = 2 (2–2) с Rss-медианами 140/332/88/292 KiB» (P603 results:108, 118, 128, 138) делает Rss-взвешенную концентрацию беспредметной на этих данных.

## 9. Cost and risks

Один manual-only CI-слот (одна job, `large_dense`, один хост), 30 judge runs (§6), < 10 KB на реп (§5). Риски: (i) конфаунд слияния смежных VMA ядром (P303:12) — none-клетка может содержать не-суффиксную память; это осознанное ограничение разрешения, разделение H8/H10 вынесено в отдельный шаг; (ii) `AnonHugePages = 0` в hg-VMA может означать «ещё не фолтилась» — класс ранжирует, механизм не доказывает; (iii) D1/D5 читаются ОДИН раз на реп на `live_peak` — дополнительная стоимость только парсинг и арифметика в уже существующем проходе. Perturbation-оценка P404 не признана переносимой (P404:20,37).

## 10. What is NOT established

Причину остатка (row e, P603 results:47); что какой-либо класс истинно причинный (порог ранжирует носителей); поведение `#[global_allocator]`/`System` (§2); любой выигрыш/дефолт; причину внутри ядра при THPeligible=0; liveness-конфаунд whole-process цензуса (P603 results:36); разделение H8/H10 на этом разрешении.

## 11. Do not repeat / revisit trigger

Не повторять Variant A (P603 results:58). Настоящий документ — НЕ реализация и НЕ слот. Revisit: (a) реализация по §5–§8 отдельной пре-регистрируемой задачей; (b) хост с THP `always` — отдельный слот; (c) смена lever-конфигурации. До (a) карточка 162 OPEN.

## 12. Gates run for this document (cargo-free)

`node scripts/verify-structure-limits.mjs`; `node scripts/verify-doc-inventories.mjs`; `node scripts/verify-ci-decomposition.mjs`; `node scripts/ghost_inventory.mjs --check`; `node scripts/module-graph.mjs --check-backedges`; `CLASSIFY_TESTS_ALLOW_DIRTY=1 node scripts/classify-tests.mjs --check`; `node scripts/verify-gate-report.mjs docs/perf/P604_DENSE_THP_VMA_DETAIL_DESIGN.md`; `python -B -I -X utf8 docs/perf/p603/p603_results_digest.py --check` (+ p602/p601 `--check`, p601 `--run replicate --check`); README-скрипты; путь-скан; CR-байты. Результаты (дословно) — в session report.

## 13. Open choices (владельцу; документ не блокируется)

1. Набор армов: рекомендация — все 6 (обоснование §6); допустимо срезать, но intra-run компараторы обесцениваются.
2. Хост THP `always` — отдельный слот (§8, §11).
3. K: фиксированный 8–16 (рекомендация K=8), бюджет записи не растёт по числу VMA.
