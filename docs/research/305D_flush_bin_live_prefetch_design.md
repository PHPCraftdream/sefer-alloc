# 305D — Flush bin/header live-prefetch и размещение метаданных (DESIGN-ONLY)

Статус: DESIGN ONLY. Никакого кода продукта, тестов, запусков программ или бенчей в рамках этой задачи не выполнялось и не предлагается. Документ — анализ источников с точными ссылками `file:line` и дизайн-оценка вариантов для задачи #305 (flush-путь small-классов).

Метод: все ссылки на код проверены по текущему worktree чтением файлов; все ссылки на измерения — по существующим отчётам (`docs/perf/*`, `docs/research/*`). Новые данные раннера (run 47583704405) получены от родителя как готовый отчёт; в этом worktree они НЕ воспроизводились — помечены как OBSERVED (отчёт) с этой оговоркой.

Разграничение доказательности:
- **OBSERVED** — наблюдено в исходнике этого worktree или напечатано в существующем отчёте.
- **OBSERVED (отчёт)** — число из отчёта родителя/другой кампании, здесь не воспроизведено.
- **INFERRED** — вывод из источников (деление, сопоставление).
- **ESTIMATE** — не подтверждённая измерением оценка.
- **UNKNOWN** — не установлено никаким источником.

Важно о деревьях измерений: P292, P253A/B/C/D/E, P279 — РАЗНЫЕ кампании на РАЗНЫХ (хотя и близких) деревьях кода. Их числа не склеиваются в один артефакт. P292 — Callgrind-декомпозиция G1 (обоснование таргета Ir/op); P253D — старый codegen-учёт flush-цикла по ассемблеру; P279 — ранняя карта cache-движения заголовка/бинов. Каждая цитируется со своим деревом.

---

## 1. Измеренная база

### 1.1 P292 (Callgrind, scale 1 growmix/grow64; дерево P292)

OBSERVED (`docs/perf/P292_G1_DECOMPOSITION.md`):
- `flush_class_internal` в growmix: **51.12 Ir/op**, **2 777 220** симулированных LL read misses (P292:185-211, таблица scale 1; и P292:271-274 — таблица по miss'ам: 0.951 per judge op).
- `dealloc_fast::lane_bank_chance`: **20.74 Ir/op**, **1 116 933** LL read misses (те же строки).
- `flush_class_internal` в grow64: **12.06 Ir/op** (P292:190), LL read misses 555.
- `find_segment_with_free_impl` grow64: 7 200 303 LL read misses (P292:22-28; 188-190; 262-263).
- P292 явно (P292:27): «Whether these misses carry the time gap is **not established** here: no hardware counter exists on the runner» — связь misses→время НЕ установлена. Симуляция: 32 MiB LL, 16-way, 64-byte lines (методология P292), PMU на раннере нет.

Следствие для #305: 51.12 Ir/op growmix — таргет-базлайн стоимости flush-пути; miss-числа — только симуляция, без доказанного времени.

### 1.2 P253D (codegen-учёт flush-цикла; отдельное дерево)

OBSERVED (`docs/research/253D_flush_run_bookkeeping.md`):
- growmix: 45 376 вызовов / 731 010 ops, 772.39 Ir/call = **47.944 Ir/op** (253D:35); 7.967 outers/call (253D:35,42); 8.058 blocks/call, 1.011 blocks/outer (253D:42-54).
- P253D установил группировку ≈30 Ir/outer: setup run 9 + head store/accepted 9 + live eligibility 9 + backedge 3 (INFERRED из codegen-разбора 253D, разделы группировки). Это НЕ избыточная работа, которую можно «с_batch'ить»: live_count уже вычитается один раз на run (`sub_live`, см. §2), per-block вычитания нет.
- Указатель-голова (pointer head) вариант смоделирован в 253D:382-402 как gross **≤2.97 Ir/op** growmix (ESTIMATE, codegen варианта не доказан), с удвоением таблицы 160→320 B/segment и необходимостью менять все пути; отвергнут как high-risk без рекомендации.

Соотнесение: P292 даёт 51.12 Ir/op (более новое дерево), P253D — 47.944 Ir/op (старое дерево, кодоген-учёт). Оба — OBSERVED в своих кампаниях; используются как ДВА отдельных числа, не как один. Таргет-базлайн — 51.12 (P292); P253D — только учёт структуры цикла.

### 1.3 Новый раннер-эксперимент (run 47583704405; OBSERVED (отчёт), здесь не воспроизведено)

Условия (отчёт родителя): AMD EPYC 9V74, THP always/madvise, 9 парных повторов, 7 сценариев, scale 1, вариант color/base против base.

OBSERVED (отчёт):
- Симулированные LL read misses убираются почти целиком:
  - grow64 `find_segment_with_free_impl` 7 200 298 → **71**;
  - growmix `flush_class_internal` 2 777 400 → **811**;
  - growmix `lane_bank_chance` 1 117 038 → **203**;
  - wild `lane_second` 279 794 → **195**;
  - phase flush 122 976 → **230**.
- CPU-времени это НЕ ускоряет. Отношения color/base (always): grow64 1.030 [1.021;1.039]; growmix 1.012 [0.998;1.025]; regrow 1.031; wild 0.996 [0.978;1.015]; phase 1.031 [1.021;1.042]; large 0.983 [0.974;0.993]. Контроль ctl/base содержит 1 в каждом интервале.
- Часть интервалов >1 (grow64, phase, regrow) — но каузальная претензия о регрессии без дополнительных измерений НЕ делается (интервальная честность; эффект мал).

INFERRED (сильный вывод этой кампании, граница аккуратно): **на данном раннере/методе гипотеза «конфликтные симулированные misses заголовка/бина несут разрыв времени» REFUTED**: удаление практически всех таких misses не даёт ускорения CPU. Это усиливает более раннюю оговорку P292 («not established») до отрицательного результата на этом раннере/ворклоаде. За пределами этого runner/workload вывод НЕ переносится; причинность за пределами измеренного не утверждается.

Следствия:
- Не рекомендовать A/B-размещение (coloring) ради cache misses.
- Остаточную D-ценность оценивать ТОЛЬКО как статические Ir / потенциальную latency-скрытность, с нулевым ожиданием времени до нового доказательства (новый раннер/PMU/другой workload).
- P279 ранее оценивал cache-движение (см. §2.4), явно оговаривая, что misses/время не доказаны; новый CI это подтверждает — на оценки P279 о времени полагаться нельзя.

### 1.4 Не использовать: task #376

OBSERVED (`docs/perf/R23_7_BATCH_API_CONSUMER_STATUS.md`): task #376 — постороннее решение о batch API потребителя. Это НЕ flush/free-механизм и не входит в дизайн #305 (явное исключение по брифу).

### 1.5 OPEN_ITEMS item 160 и P287

OBSERVED: `docs/perf/OPEN_ITEMS.md:145` — item 160: неразъяснённый user-time gap `wild`/`phase`/`grow64` на Linux G1 (P237); обновление #282 (P287-смежное) — промоция `small-pool-adaptive`, item остаётся OPEN в широком смысле. `docs/perf/P287_HOT_ROW_MIRROR_S1_IAI_NOGO.md:25`: размещение горячего per-segment state остаётся открытым рычагом item 160; IAI/NOGO P287 закрывает S1 hot-row-mirror как измерение, не как размещение. Контекст #305: это дизайн-исследование остаточного рычага, не переоткрытие P287.

---

## 2. Горячий путь flush (OBSERVED, этот worktree)

### 2.1 `flush_class_internal`

`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`:
- Сигнатура `pub unsafe fn flush_class_internal(&mut self, class_idx: usize, blocks: &[*mut u8])` — **:654**.
- Обход `blocks`, пропуск null — **:699-702** внутри цикла (`if ptr.is_null() { i += 1; continue; }`; doc-комментарий L-4 :655-692). Поправка: более ранняя редакция документа цитировала null-skip как :714-717 — ошибочно; фактически :717 — это `recycled_bases[..recycled_n].contains(&candidate)` (проверка recycled-base).
- L-4 важен против повторного касания pooled/unmapped сегментов: per-CALL запись баз, уже recycled более ранним run'ом этого вызова; doc :655-692; таблица `recycled_bases` фиксированной ёмкости `RECYCLED_CAP = 16` (:692-693); проверка `recycled_bases[..recycled_n].contains(&candidate)` — **:717**.
- Вычисление сегментной базы: `let candidate = os::segment_base_of_ptr(ptr);` (~:712), затем `self.table.canonical_base_of(candidate)` **раз на последовательный run** — **:719-726** (вызов + `flush_run` + запись recycled).
- Сегментная база — чистая маска адреса: `crates/platform/sefer-platform/src/os.rs:151-153` (`ptr.map_addr(|a| a & !(SEGMENT-1))`); `SEGMENT = 1 << 22` — `os.rs:80`.

### 2.2 `flush_run` (:762-925)

OBSERVED:
- `let meta = SegmentMeta::new(base)` + `let mut bt = meta.bin_table();` — **:771-772**.
- Чтение head ОДИН раз на run: `let old_head = bt.head(class_idx);` — **:805** (и materialизация `prev_ptr` :807-815).
- На каждый accepted block: интрузивная запись `next` в ТЕЛО блока — `Node::write_next(block_nn, prev_ptr);` — **:873** (unsafe; byte-идентично скалярному пути, 253D:403-405).
- Запись state byte компилируется в ничто в production: `state_byte.rs:141-160` — тело `write` под `#[cfg(any(feature = "misuse-checks", debug_assertions))]`, иначе `let _` (OBSERVED `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:141-160`; в 253D цитировалось как :151-162 по её дереву — SAME source, чуть иная нумерация).
- Запись новой head ОДИН раз: `bt.set_head(class_idx, last_off);` — **:894** (только если accepted ≠ 0).
- Один batch-вычет live: `SegmentMeta::new(base).sub_live(accepted_count)` — **:911-912**; eligibility/pool/release — **:913-924** (`dec_live_batch_and_maybe_decommit` → `release_or_pool_empty_segment`).

### 2.3 R1-01 и явная безопасность

OBSERVED:
- Никогда не линковать блок, чей dealloc-фрейм жив: R1-01 задокументирован в `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:740-757` (evicted-блок выбирается так, чтобы `flush_run` не писал `next` в тело блока с живым `Box::drop`/dealloc-фреймом); перекрёстно 253D:409-415 и `flush_run:873`.
- Запись в тело блока — unsafe-контракт, см. §2.2.

### 2.4 Предыдущие карты (scope)

- P279 (`docs/research/279_hot_segment_state_design.md:50-57` и §1): атрибутирует BinTable-строку и live-строки заголовка РАЗДЕЛЬНО; `SegmentHeader` — repr(C) на базе сегмента, hot set 0..41 (`bump` 0x00 :284, `owner_state` 0x08 :301, `magic` 0x10 :309, `live_count` 0x14 :328, `decommitted` 0x18 :334, `kind` 0x1c :337; OBSERVED `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_impl.rs:275,284,301,309,328,334,337`); BinTable-чтение компилируется как `mov 0x1400(%r12,...)`. P279 явно: оценка cache-движения, misses/время не доказаны.
- Фрейм-атрибуция Callgrind: `core::ptr::read` в профиле P292 НЕ раскрывает точный исходный доступ (P292:25-28) — source-маппинг не является доказательством, что конкретный miss P292 пришёл из одной конкретной загрузки (INFERRED; прямо оговорено источником).

---

## 3. Метаданные small-сегмента: layout (OBSERVED, этот worktree)

Все пути от базы сегмента; small-сегмент выровнен 4 MiB (`SEGMENT = 1 << 22`, `os.rs:74-80`). Cache line 64 B — параметр ИЗМЕРЕНИЯ (P292), не инвариант кода.

- `SegmentHeader` лежит на базе сегмента; `#[repr(C)]`, layout детерминирован (`segment_header_impl.rs:248-275`). Первые 64 B строки содержат весь hot set 0..41 (обсуждение repr(C)/padding :248-275; поля :284-337, см. §2.4).
- Layout-вычисления: `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs`:
  - `PAGE = 4096`; `page_map_off() = align_up(size_of::<SegmentHeader>(), PAGE)` = 4096 (:18-21);
  - page-map footprint = `SEGMENT/PAGE = 1024` B (PageMap::FOOTPRINT = PAGES_PER_SEGMENT×1, `descriptors.rs:59-63`; `segment_header_impl.rs:145-147`);
  - `bin_table_off() = page_map_off() + PageMap::FOOTPRINT = 0x1400` (:23-25);
  - `state_byte_off() = align8(bin_table_off() + 2*BinTable::FOOTPRINT)` (:35-37). Арифметика для 49 классов: 0x1400 + 2×196 = 0x1578, что уже кратно 8, поэтому `state_byte_off() = 0x1578` по константам этого worktree. Поправка: фигурировавшее ранее в обсуждении задачи значение 0x1588 ошибочно (не подтверждается формулой и константами; 0x1578 верно). Фактическое значение в конкретной сборке всегда читать из `Layout::state_byte_off()`; фиксируем формулу (`segment_header_layout.rs:35-37`), а не hex как неизменный.
- `SMALL_CLASS_COUNT = SIZE_CLASS_TABLE.len()` — `crates/core/sefer-segment/src/support/size_classes.rs:238`; 49 fine-классов в production (:21-35); medium-фичи поднимают счёт (55; :39). НЕ хардкодить 49 как «производство навсегда».
- `BinTable::FOOTPRINT = SMALL_CLASS_COUNT * 4` = 196 B при 49 — `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/descriptors.rs:173` (комментарий «40 × 4 B = 160 B» :158-160 устарел относительно числа классов; FOOTPRINT вычисляется). Head класса `c` по смещению `+4*c` (:237-240); `head` :214-223, `set_head` :228-236; sentinel `FREE_LIST_NULL = u32::MAX` (:168).
- Класс-head попадает в одну из четырёх 64 B-строк области `base+0x1400 .. +0x14C3` (0x1400 mod 64 = 0; INFERRED арифметика).
- State byte: один байт на грануль, footprint `SEGMENT/MIN_BLOCK` = 262 144 B на 4 MiB-сегмент (`state_byte.rs:85-92`). В production flush физического доступа к state-байтам НЕТ (write elided, §2.2); в misuse/debug — опциональное чтение/запись на accepted/rejected block.
- Доступоры метаданных: `SegmentMeta::bin_table()` — `descriptors.rs:351-354`; `head` — `descriptors.rs:214-223`; `live_count_of`/`add_live`/`sub_live` — `crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_meta_fields.rs:33,59,85`; state-byte write — `state_byte.rs:141-160`; canonical base lookup — `crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs:826-839` (`canonical_base_of`), inline own-cache/memo-память — `segment_table_impl.rs:47-86` (поля `own_cache` :71, one-entry memo :72-80) — эта память heap-side, НЕ сегментная.
- Medium-классы меняют счёт классов и все смещения (`bin_table_off` зависит от числа классов только через FOOTPRINT, но сама таблица растёт; state_byte_off сдвигается). Конкретный layout всегда читать из `Layout::*`, не предполагать продакшн-константы для всех feature-наборов.

---

## 4. Per-run vs per-block: модель строк метаданных

INFERRED (source/model, на данных P253D — ДРУГОЙ кампании; доступы строк ≠ LL misses):
- В текущем дизайне на run — две различные «metadata-строки»: выбранная строка BinTable (load head :805 + conditional store :894 — store делит строку с load) и строка `SegmentHeader` (load/store `live_count` через `sub_live` :911-912, делит строку с load). Итого ≤2 пары доступов metadata-строк на run (плюс root lookup и прочие строки таблиц — НЕ в этот счёт).
- Профиль growmix P253D: 7.967 outers/call, 8.058 blocks/call, 1.011 blocks/outer (253D:35,42-54) ⇒ ≈ **1.976 пары metadata-доступов на flushed block** (INFERRED: 2 × 7.967 / 8.058). Модельная величина; не переносится 1:1 на P292.
- State bytes в production flush — ноль физических доступов; `Node::write_next` (:873) пишет в payload освобождённого блока; для мелких блоков строка может быть разделена между блоками — НЕ утверждать «отдельная физическая строка на блок».

Вывод: источник потенциальной выгоды любой перестановки — единицы Ir/outer-группы (~30 Ir/outer, 253D) и, теоретически, latency-скрытность. После CI §1.3 временной компонент = 0 до новых доказательств.

---

## 5. Варианты дизайна (DESIGN-ONLY; все с нулевым ожиданием времени)

Общая рамка: после §1.3 любое изменение оцениваем только по (а) статическим Ir — против таргета 51.12 Ir/op growmix (P292-дерево) и (б) потенциальной latency-скрытности БЕЗ обещания времени. Варианты, чья единственная валюта — cache misses, не рекомендуются.

### 5.a Dense heap-side строки `{live_count, per-class heads}` — НЕ рекомендовано

Идея: вынести `{live_count, 49..55 head'ов}` из каждого сегмента в плотные heap-side строки, owner-only. Корректность/безопасность-контракты не меняются, но согласованно переключить ВСЕ readers/writers: alloc / pop / carve / dealloc / reclaim / pool / flush / discovery / directory / teardown (INFERRED из инвентаризации P279 §1 и текущих мест доступа §2-§3; это главный риск варианта).

Арифметика footprint (source-based, INFERRED):
- Одна 16-байтная строка на сегмент невозможна: 49 голов × 4 B + live_count 4 B = **200 B** на slot (55 для medium: 224 B).
- 4096 slots/heap ≈ **819 200 B** на heap, БЕЗ alignment/ключей/роста. ESTIMATE (только арифметика из констант §3).
- HeapCore: стек-пин 9472 B (all-features 9464 B, запас 8 B) — `crates/core/sefer-registry/src/registry/heap_core/core.rs:252-271` (`const _: () = assert!(size_of::<HeapCore>() <= 9472);`). Таблица 819 KB в HeapCore НЕ помещается и pin раздувать нельзя ⇒ только side-аллокация/primordial metadata, что даёт first-touch faults, RSS и lifecycle-стоимость (alloc/drop/abandon-согласованность) — ESTIMATE, источник: общая механика, в дереве не измерено.
- Ir-выгода: НЕ подтверждается источниками. Flush по-прежнему читает head (:805) и пишет его (:894) + читает/пишет live (:911-912) и делает всю семантику; объединение в одну cacheline не гарантировано при 200 B-строке и классовом индексе. INFERRED: source-supported Ir-сокращения нет.
- Pointer-head вариант уже смоделирован в 253D:382-402 — gross ≤2.97 Ir/op, больше байт, конверсия всех путей; high risk, не рекомендация.
- Оценки P279 о cache-движении не опираться: P279 сам оговаривает недоказанность времени; §1.3 закрывает и время.

Вердикт: не рекомендован. Память/риск/zero-Ir-benefit против нулевого временного ожидания.

Таблица 5.a:

| Ось | Оценка |
|---|---|
| Уникальные metadata-линии на блок/run | Структура линий на flush-run НЕ улучшена гарантированно: 200 B-строка на slot (49 классов; 224 B при 55) не даёт уверенности «одна валидная cache line» на head+live пару (INFERRED); линии ≠ misses |
| Кодовой Ir | НЕ подтверждается источниками: flush по-прежнему head read/set раз на run (:805/:894), live sub раз на run (:911-912), НЕ на блок; установленного Ir-сокращения нет; pointer-head потолок 253D:382-402 — gross ≤2.97 Ir/op, НЕ net; head-оффсеты сейчас uint32 |
| Безопасность/контракты | Owner-only доступ ко всем строкам; согласованное переключение всех readers/writers (alloc/pop/carve/dealloc/reclaim/pool/flush/discovery/directory/teardown); HeapCore-пин 9472 B (core.rs:252-271) не раздувать |
| Ghost rules | Затрагивает P10-семейство (§7: `owner-drain/credit-*`, `release-after-empty`, диапазоны json:5183-5358); `small-sidecar/no-dense-in-prod` (json:4899-4923) — точечный запрет `Dense::from_initialized`, НЕ blanket-запрет heap-строк; любой новый owner-only сайт — R5 rule + fixture |
| Perf-gate/бенчи | perf-gate Ir/op обязателен; first-touch page faults / RSS нового heap-side массива — новая cost-поверхность, бенч на faults обязателен при реализации |
| xthread-drain/reclaim/RSS/page faults | RSS: 4096 slots × ≥200 B ≈ **819 200 B/heap** до overhead; HeapCore all-features 9464 B из 9472 (8 B запаса, core.rs:252-271) — таблица не помещается ⇒ side-аллокация ⇒ first-touch faults + lifecycle-согласованность reclaim/abandon (ESTIMATE) |

### 5.b Segment coloring / сдвиг размещения — НЕ рекомендовано

- Эксперимент C (color/base) — новое, более сильное доказательство после P221 (OBSERVED (отчёт), §1.3): сдвигает размещение, Ir-экономии не видно; фактический miss-результат не даёт CPU-выигрыша, часть ratio >1 — каузальной претензии о регрессии без интервалов не делаем.
- Вынос заголовка из offset 0 структурно отвергнут: контракт `os::segment_base_of_ptr` (os.rs:151-153) + magic-at-base + layout-пины (`segment_header_impl/layout_asserts.rs` через P279 §0.5; P279:50-57) требуют header на базе.
- Раскраска только bin/state внутри метаданных потребовала бы: изменённый `Layout` (segment_header_layout.rs:18-42), per-slot color derivation, ёмкость сегментации, границы заголовков/terminal/page-map/state/decommit/payload; дополнительная арифметика — вероятная Ir-ЦЕНА (INFERRED), а кэш-цель закрыта §1.3.
- Чисто-layout вариант на HeapCore не влияет (heap-side), но меняет metadata payload/RSS/faults.

Вердикт: не рекомендован. Новой cache-работы не обосновано.

Таблица 5.b:

| Ось | Оценка |
|---|---|
| Уникальные metadata-линии на блок/run | Сдвиг размещения меняет АДРЕСА линий, не их число на run (head BinTable + live_count header; §4); эксперимент color/base уже снял практически все симулированные misses без CPU-эффекта (§1.3) |
| Кодовой Ir | Доп. арифметика color-derivation — вероятная Ir-ЦЕНА (INFERRED); установленного Ir-сокращения нет |
| Безопасность/контракты | header-at-base + magic + layout-пины (P279:50-57; `layout_asserts.rs`) — структурно обязательны; границы terminal/page-map/state/decommit/payload пересчитывать при любом изменённом `Layout` |
| Ghost rules | P9/segment-magic (json:1133-1142) не меняется, пока header остаётся; новых сайтов нет |
| Perf-gate/бенчи | Color/base run 47583704405 уже проведён (§1.3); дальнейших cache-color экспериментов не обосновано |
| xthread-drain/reclaim/RSS/page faults | Внутрисегментный сдвиг меняет metadata payload/RSS-карту и может менять fault-паттерн; не измерено (ESTIMATE) |

### 5.c Software prefetch — разделить header и bin; условно, не сейчас

Header prefetch:
- Header `kind` уже demand-читается в `dealloc_fast.rs:53` (`SegmentHeader::kind_byte_at(root)` в lane-accept) и при lane second accept `dealloc_fast.rs:164` (OBSERVED). Prefetch ТОЙ ЖЕ строки заголовка сразу после этого demand-read — бесполезен/Ir-отрицателен (строка уже в кэше, инструкция добавляется в hot path). INFERRED.

Bin prefetch:
- Точка вставки — MAG-push в tcache. Спекулятивно полезен ТОЛЬКО если тот же сегмент скоро уйдёт во flush. Но: каждый tcache хранит cross-segment указатели; средняя длина run ≈1 (INFERRED из 253D:35,42-54: 1.011 blocks/outer growmix; P253D); flush происходит позже, при half-flush 8 блоков (`FLUSH_N = TCACHE_CAP/2 = 8`, `crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs:153`; call-site flush `dealloc_own_base.rs:825-838` — half-flush + compact, OBSERVED). Совпадение «сегмент prefetch'а = сегмент будущего run'а» — low/UNKNOWN locality (tcache может держать много segment-корней), не измерено.
- Цена: per-free инструкция в hot path; HeapCore НЕ растёт (адрес — чистая функция `root + Layout::bin_table_off() + class*4` от уже известных величин), но вероятный итог — добавленные ops/energy/линии без измеренной выгоды. INFERRED/ESTIMATE.
- Инструмент (calibrated, НЕ демонстрировано локально): x86_64 `core::arch::x86_64::_mm_prefetch` — stable intrinsic (по source-API). Публичный AArch64 `core::arch::aarch64::_prefetch` по состоянию API — unstable/nightly; на stable Rust (проверено для 1.93 как состояние поверхности, не локальной сборкой) возможен wrapper через `core::arch::asm!("prfm ...")` — target-specific unsafe seam (CLAUDE.md:627-650, item-level + `// SAFETY`), иначе явный no-op; прочие архитектуры — no-op. Cross-target CI обязан подтвердить доступность на целевом toolchain до какой-либо реализации; здесь ничего не компилировалось.

Вердикт: не сейчас. Условие пересмотра: PMU/новый раннер показавший latency-составляющую flush-пути.

Таблица 5.c (сводка по требуемым осям):

| Ось | Оценка |
|---|---|
| Уникальные metadata-линии на блок/run | Prefetch линий НЕ меняет: те же head-линия BinTable + live_count-линия header на run; prefetch только добавляет спекулятивные касания (линии ≠ misses; §4) |
| Кодовой Ir | ДОБАВЛЯЕТ Ir/op на free (инструкция в hot path); величина не измерена (UNKNOWN); основание — source-API точек вставки |
| Безопасность/контракты | unsafe intrinsic/asm только item-level seam + `// SAFETY` (CLAUDE.md:627-650); семантика flush неизменна |
| Ghost rules | Новых atomic/order-сайтов нет — инвентарь не расширяется; asm-обёртка под R-tier seam-дисциплину |
| Perf-gate/бенчи | Только гипотетический `bench-internals` pilot (non-production gating; §8); perf-gate Ir/op не должен измениться semantically |
| xthread-drain/reclaim/RSS/page faults | Без изменений; prefetch не добавляет faults/RSS (те же строки) |

### 5.г (новый вариант) Пакетная обработка flush по сегментам — стабильная группировка сегментных баз в пределах одного blocks-среза

Идея: перед flush-циклом стабильно перегруппировать `blocks` по сегментным базам (equal keys сохраняют относительный порядок) внутри ОДНОГО среза, чтобы singleton-run'ы growmix слепились и outer-циклы исчезли.

Что теоретически может исчезнуть:
- Линии/run: при объединении N singleton-run'ов одного сегмента в один run — N−1 лишних пар «head load/store» и «live_count load/store» (по паре на eliminated outer); уникальные линии те же (§4), исчезают ПОВТОРНЫЕ касания, не сами линии.
- Ir/run (253D:343-365, цитата): «each ELIMINATED outer (merged into another run) removes its lookup (25.68) + run setup (9.0) + counters (18.0) + outer head share (≈ 11.0 non-reload head + 3.0 backedge) ≈ 66–73 Ir, but adds its block to the surviving run's walk (+7 body Ir)»; при этом «**no empirical eliminated-run count exists** (unquantifiable)». Payload walk остаётся всегда.
- Предгруппировка стоит сама (253C:199-209, цитата): reordering saves «only if duplicates exist, whose frequency is unknown (likely none)»; «NET lower bound is NEGATIVE (the pass costs 40–100 Ir/flush with no savings found)»; «grow64 is already a single segment run, so grouping there is likely pure overhead»; growmix run length 1/дубликаты likely none.

**NET savings НЕ утверждаются.** Вероятная чистая стоимость на growmix ОТРИЦАТЕЛЬНА (проход 40–100 Ir/flush против невыгоды singleton-слияния при run length 1.011) — INFERRED/ESTIMATE, не измерено.

Требования (все обязательны, если вариант когда-либо реализуется):
- **Стабильный порядок внутри сегмента**: magazine order — LIFO free-list semantics; нестабильная перестановка меняет результирующий free-list порядок и half-flush compaction порядок (253C:199-209 — прямо source-verified).
- **R1-01**: текущий деаллок-фрейм не линковать (253D:343-365 — push-time direct free невозможен, только staging; `dealloc_own_base.rs:750-757`). Группировка не должна создавать путь, пишущий `next` в тело блока с живым dealloc-фреймом (§2.3).
- **L-4 recycled base**: предгруппировка не должна обходить `recycled_bases`-skip (:717) — слитый run обязан проверять recycled-состояние так же, как последовательные run'ы сейчас.
- **M2/state-order**: state byte — production-write компилируется out (§2.2); grouping не должен вводить state-переходы вне установленного порядка (см. §7).
- **Compaction порядок**: стабильность сохраняет half-flush compaction семантику (tcache flush :218-229 feed). 
- **Границы среза**: группировка в рамках ОДНОГО blocks-среза НЕ объединяет parked-mag/depot flush — слияние паркованных журналов/depot затронуло бы teardown rule `depot/flush-reloads-parked` (§7) и запрещено этим дизайном.

Вердикт: DESIGN-вариант задокументирован по требованию полноты брифа; не рекомендован (вероятный отрицательный NET на growmix, не измерено; grow64 — чистый overhead).

Таблица 5.г:

| Ось | Оценка |
|---|---|
| Уникальные metadata-линии на блок/run | Линии НЕ меняются; уменьшаются ПОВТОРНЫЕ пары касаний head+live_count на eliminated outer (теоретически (N−1) пар на слитый сегмент; N не измерено — UNKNOWN); линии ≠ misses |
| Кодовой Ir | Формула 253D:343-365: ΔIr = (eliminated/call) × ~70 × 0.06207, минус проход предгруппировки 40–100 Ir/flush (253C:199-209); eliminated-run count НЕ измерен ⇒ net не вычислим; вероятный NET отрицательный на growmix (INFERRED/ESTIMATE) |
| Безопасность/контракты | Стабильный per-segment порядок (LIFO/compaction); R1-01 (dealloc-фрейм не линковать); L-4 recycled-base skip сохраняется; reorder-пасс сам по себе safe, но добавляет обработку буфера |
| Ghost rules | В рамках одного среза — инвентарь не меняется; cross-magazine слияние запрещено (иначе `depot/flush-reloads-parked` json:3194, `depot/owner-only-access` json:3241 + тесты); новые состояния не вводятся — M2/state-order сохранён |
| Perf-gate/бенчи | perf-gate Ir/op growmix (не должен вырасти), grow64 no-worse gate (253D:343-365 — там нечего мерджить); regression/batch-flush тесты (§8) |
| xthread-drain/reclaim/RSS/page faults | Без изменений при внутри-срезной группировке; reclaim/L-4 путь не упрощается — recycled-проверки остаются |

### 5.d Что НЕ переоптимизировать

- ≈30 Ir/outer-группы (run setup / head store / live eligibility / backedge) — устоявшаяся, не избыточная структура (253D); live_count уже батчится один раз на run (:911-912).
- Неприводимые проверки/записи списка (`write_next` :873, R1-01-безопасность §2.3) — инварианты, не мишени.

---

## 6. Сколько именно Ir можно снять по коду (сводная)

- **Базлайны (OBSERVED, разные деревья)**: P292 `flush_class_internal` — **51.12 Ir/op** growmix (таргет); P253D — **47.944 Ir/op** growmix + его inventory (45 376 вызовов, 772.39 Ir/call, 7.967 outers/call, 1.011 blocks/outer; 253D:35,42-54) — другое дерево, не склеивать с P292.
- **Структура доступа кода (OBSERVED, этот worktree)**: `flush_class_internal` вызывает `canonical_base_of` **раз на contiguous run**, затем `flush_run`; head читается/пишется **раз на run** (:805/:894); `sub_live` — **раз на run** (:911-912), не на блок. Значит per-block Ir-избыточности в этих трёх точках НЕТ; избыточность существует только между outer'ами (§5.г) и в setup-инициализации (ниже).
- **Измеренного per-function альтернативного Ir для A (dense) / B (color) / D (prefetch) НЕТ** (UNKNOWN в каждой кампании). P253C bank lookup — ОТДЕЛЬНЫЙ механизм, в варианты этого документа не включается.
- **Единственный точный codegen-кандидат** — P253D O1: `MaybeUninit`-префикс `recycled_bases` убирает 9 Ir/call нулевой инициализации = **≈0.559 Ir/op growmix** (арифметика P253D-дерева; 253D:171-204 и summary :421-457, где O1 — единственная рекомендованная design-опция). Это НЕ оптимизация miss'ов A/B/D и НЕ реализовано в этом worktree — фиксируется как существующий результат другой кампании.
- Итог: измеримого «сколько Ir снимает каждый вариант #305» не существует; любые новые числа требуют CI-кодоген/Callgrind-прогона (§8), не локальных запусков.

## 7. Ghost-каталог: эффекты вариантов (DESIGN-ONLY)

По `docs/verification/ghost-rules.json` (ID и диапазоны проверены чтением файла):

- **Dense live-rows (5.a) определённо взаимодействуют с P10-семейством**: `owner-drain/credit-plain`, `credit-store`, `credit-issue`, `credit-issue-one`, `credit-retire-batch`, `credit-retire`, `release-after-empty` — все семь ID в блоке правил вокруг **json:5183-5358** (OBSERVED чтением). Любое изменение дислокации/семантики live-состояния обязано пройти через эти правила + их fixtures.
- **Bin heads**: прямого atomic-ordering ghost-правила на bin-головы в каталоге НЕ найдено; state byte — plain owner-only. Любой НОВЫЙ сайт инварианта (например, если grouping/prefetch введёт новое место записи/чтения head/state) требует новой **R5 rule + fixture** (CLAUDE.md:1130-1150: «a new or changed atomic/ordering site needs a catalog scope; a site that carries a protocol needs a rule»).
- **`small-sidecar/no-dense-in-prod` (json:4899-4923)** — точечный запрет ТОЛЬКО вызова `Dense::from_initialized` в production (`target.kind: "call"`, `forbid: true`); это НЕ blanket-запрет heap-строк вообще. Dense-строки как таковые (5.a) этим правилом не запрещены — запрещён конкретный тест-конструктор.
- **P9/segment-magic (json:1133-1142)** — не меняется, пока header (и magic-at-base) остаются на базе сегмента: все варианты 5.a-5.г и prefetch header-at-base сохраняют.
- **Sidecar publish/ingress/route-pin и depot rules** — не меняются, если dense row читают/пишут ТОЛЬКО owners и batching остаётся в пределах одного среза. Если когда-либо батчить ЧЕРЕЗ depot/parked magazines — задействованы `depot/flush-reloads-parked` (**json:3194**) и `depot/owner-only-access` (**json:3241**) + их тесты; этот дизайн такое слияние запрещает (§5.г).
- **Prefetch** не добавляет atomic/order-сайтов — scope ghost-инвентаря не расширяется. Однако unsafe arch intrinsic/asm (5.c) обязан следовать seam-дисциплине **CLAUDE.md:627-650**: item-level `#[allow(unsafe_code)]` + `# Safety` doc + per-site `// SAFETY` комментарий.
- **Готовый шаблон Invariant-Check trailer** (для будущего product-edit, затрагивающего покрытое правило; сейчас — только текст, коммита нет):

```
Invariant-Check: <rule-id>, <rule-id>
Change: <что меняется в терминах инварианта правила: кто пишет/читает live_count/head/dense row и в каком порядке>
Why: <почему инвариант сохраняется: owner-only доступ, стабильный порядок, R1-01/L-4 сохранены>
Covered-by: <loom/miri/kani тест>, ghost <id>, fixture <tests/ghost_lint_fixtures/...>
```

Пример для гипотетического dense-варианта: `Invariant-Check: owner-drain/credit-retire, owner-drain/release-after-empty` + Change/Why в терминах P10 exactly-once ledger + `Covered-by: tests/loom_terminal_owner_drain.rs, ghost owner-drain/credit-retire, fixture p10_*`.

## 8. Тест-матрица возможной последующей реализации (CI-авторитет; локально НЕ запускалось)

Всё ниже — план для будущего product-CI; здесь ни один тест/команда не выполнялся и не цитируется как выполненный.

- Функциональные (существующие targets, имена проверены чтением `tests/`):
  - `tests/r6_t33_t05_own_free_kind_and_class.rs` — kind-corruption: чужой kind не даёт magazine entry (regression-щит для любого изменения flush-пути).
  - `tests/regression_batch_flush.rs`, `tests/b1_flush_run_accounting.rs` — batch-flush семантика и run-accounting (B1) — main-щит 5.г.
  - `tests/state_byte_heap_magazine.rs`, `tests/state_byte_transitions.rs` — state-byte переходы magazine-пути (M2/state-order при grouping).
  - Новые (будущие) тесты: L-4/repeated-base (recycled-base skip при перегруппировке) и стабильный group order (equal keys — прежний относительный порядок).
- xthread/reclaim: `tests/loom_terminal_owner_drain.rs`; существующие xthread/reclaim-модели и remote-churn — authority loom-CI; `tests/loom_sidecar_bitmap_actual.rs` — ТОЛЬКО если меняется protocol state (5.a); prefetch/grouping в рамках среза его не трогают.
- Ghost/инвентарь: `node scripts/ghost_inventory.mjs --check` и CI job `ghost-guard` (semantic lint + ghost self-test) — обязательны при любом затронутом правиле (§7).
- CI-авторитет (селекторы, `CLAUDE.md:1130-1150`; `.github/workflows/ci.yml`): `ghost-guard` (:213), `check-matrix` (:492), `test-core` (:523). Реализация flush-изменений обязана пройти test-core + check-matrix + ghost-guard; prefetch-asm — дополнительно cross-target проверки toolchain.
- **Prefetch-only `bench-internals` pilot**: если когда-либо — строго (i) точная неизменность семантики (flush-выход байт-идентичен), (ii) non-production gating (bench-internals feature gate; CLAUDE.md:627-650 benchmark-hook правило), (iii) НИКАКОГО feature-теста prefetch в production-тестах.
- **Docs-only vs runtime CI**: этот документ — docs-only задача; ни один CI-джоб её содержательно не валидирует. Runtime-CI (test-core/check-matrix/ghost-guard/loom) применим ТОЛЬКО при будущей product-реализации. Ни один `cargo`-прогон здесь не выполнялся и не приписывается.

## 9. Порядок относительно других рычагов (B/C/E/F)

- **B (refill без linear_scan)** — сначала/параллельно, ТОЛЬКО для Ir и только если подтвердится: меняет другие discovery-визиты; с placement (A/B) не стакать.
- **C (color)** — уже измерено (§1.3); новое C-измерение REFUTED cache/time-посылку, поэтому «cache-color-first» работа закрыта без нового доказательства.
- **E (same-class tiles)** — может изменить segment-locality и locality-предпосылки prefetch/grouping (5.c/5.г): **измерить E до выбора** flush-grouping/prefetch, иначе их locality-модель невалидна.
- **F (#304 retention/faults)** — higher-level retain/fault/CPU-budget рычаг, вероятно ПРЕДШЕСТВует чисто-cache дизайну и независим от free-list accounting. **Дизамбигуация #304 (обязательно)**: локальный task **#304 этого репо — R15 sidecar unsafe**, это НЕ тот же item; F ссылается на внешний/текущий task #304 (retention/faults). Точного design-файла внешнего #304 здесь нет — опираться на item **#160** (OPEN_ITEMS.md:145) / scope **253E**, файл не изобретать.

## 10. Итог и границы

1. Таргет-базлайн flush: **51.12 Ir/op** growmix (P292-дерево); P253D 47.944 Ir/op — старый учёт, отдельная кампания.
2. Симулированные LL read misses flush (2 777 220) и lane (1 116 933) — на этом раннере/методе НЕ несут времени: color/base убирает их почти целиком без ускорения (§1.3). Гипотеза о conflict-miss→time REFUTED локально; за пределами runner/workload не переносится.
3. Рекомендация: НЕ делать A/B placement ради misses; dense heap-side rows (5.a), coloring (5.b), prefetch (5.c), группировка flush по сегментам (5.г) — все не рекомендованы сейчас; остаточная ценность только статические Ir/potential latency с нулевым ожиданием времени. Единственный точный измеримый codegen-кандидат остаётся вне этого дерева: P253D O1 MaybeUninit, 9 Ir/call ≈ 0.559 Ir/op (§6).
4. Открытым остаётся только item 160 (P287:25, OPEN_ITEMS.md:145) — он про user-time gap, не про flush-Ir.
5. Все варианты при реализации (когда-либо) обязаны сохранить: header-at-base + magic + layout-пины, L-4 (:692-726), R1-01 (dealloc_own_base.rs:740-757), P10/ghost-дисциплину live_count (253D:403-408), StackCore/HeapCore-пин 9472 (core.rs:271); стабильный per-segment порядок и границы одного среза для 5.г; CI-селекторы test-core/check-matrix/ghost-guard (§8).

UNKNOWN: точный источник miss'ов `flush_class_internal` в P292 на уровне одной загрузки (атрибуция фреймов, P292:25-28); match-rate bin-prefetch «сегмент push → сегмент flush»; AArch64 `_prefetch` на stable для конкретного toolchain проекта (не демонстрировано локально; cross-target CI подтвердит); eliminated-run count для 5.г; per-function альтернативный Ir для A/B/D.

Поправки к предыдущей редакции этого документа: null-skip в §2.1 — :699-702 (не :714-717; :717 — recycled-base contains); `state_byte_off()` = 0x1578 для 49 классов (0x1588 было ошибкой, §3).
