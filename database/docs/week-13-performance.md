# week-13 — производительность БД, участник №1

## Область проверки

Benchmark использует PostgreSQL/PostGIS и схему из Alembic, а не устаревшие reference DDL. `CREATE TEMP TABLE ... LIKE ... INCLUDING ALL` копирует типы, CHECK, PK, UNIQUE и индексы действующих таблиц. Внешние ключи и триггеры не копируются: это измерение чтения, не ETL и не проверка ссылочной целостности. Все временные объекты и индекс откатываются, исходные таблицы не меняются.

Данные синтетические: 100 000 направленных рёбер в пяти версиях графа и 100 000 грузопотоков в десяти релизах. Геометрия — регулярная сетка в Европе. Это не измерение полного EU-графа или SLA API. SQL из `queries.json` измеряет пространственную часть affected-roads для одной геометрии, пересечение и ядро freight aggregation; накладные расходы PL/pgSQL, joins справочников и сериализация HTTP в цифры не входят.

## Воспроизведение

В отдельной локальной PostgreSQL/PostGIS БД применить `alembic upgrade head`. Задать `DATABASE_URL` для этой БД и выполнить из корня репозитория:

```sh
python scripts/benchmark_week13_db.py --output database/benchmarks/week-13/results.json --repeats 20
```

Скрипт сохраняет версию сервера, PostGIS, Alembic revision, полные `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`, median/P95, время построения и размер индекса. Перед серией выполняются запрос и прогревочный EXPLAIN; измеряются 20 запусков с тёплым кешем. P95 — nearest rank. Сначала baseline, затем candidate; холодный кеш и случайное чередование не измеряются. Сравнение SHA-256 упорядоченных полных результатов обязательно; несовпадение завершает benchmark ошибкой. Скорость не является нестабильным порогом CI.

## Проверка индексов

| Запрос / таблица | Существующая опора | Решение |
| --- | --- | --- |
| `ST_Intersects(geom, ...)` | GiST по geometry | Сохранить; geography-индекс его не заменяет |
| `ST_DWithin(geom::geography, ..., metres)` | geometry GiST не соответствует выражению | Измерить GiST `(geom::geography)`; SQL-кандидат в `database/benchmarks/week-13/candidate.sql` |
| Выбор графа | UNIQUE с префиксом `(network_release_id, graph_version, ...)` | Не дублировать индексом на тот же префикс |
| Freight release + period | `(source_release_id, period_start, period_end)` | Сохранить; не добавлять широкий covering index без нагрузки, подтверждающей выигрыш |
| OD assignment | Индексы версии графа, назначения и edge lookup | Сохранить; FK/UNIQUE не удалять ради benchmark |
| ML explanation | PK `(batch_fingerprint, edge_id, rank)` | Соответствует выбору факторов одного prediction; отдельный индекс на те же поля избыточен |

Кандидат — reference SQL для review участником №3, не самостоятельная production-миграция. После review добавить Alembic revision от актуального head; на большой рабочей таблице рассмотреть `CREATE INDEX CONCURRENTLY` в autocommit-блоке. Не запускать candidate поверх миграции. Проверить `indisvalid`, дисковый запас и стоимость загрузки; после ошибки concurrent build проверить/удалить только незавершённый кандидат перед повтором. Откат — удаление только нового индекса, без изменения данных и существующего geometry GiST.

## Обновление materialized view

`analytics.mv_edge_freight_load` сохраняет отдельные network release, graph version, assignment version, freight release, период и commodity. DISTINCT `(assignment_id, edge_id)` не позволяет повторному прохождению ребра удваивать груз. Эти правила и уникальный индекс `uq_edge_freight_load` менять нельзя.

Стратегия: один refresh после успешного завершения batch импорта freight/OD assignments, после COMMIT источников. Не refresh на каждый запрос пользователя и не на каждую вставленную строку. Для уже заполненного view применять `REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.mv_edge_freight_load`; первоначальное заполнение непопулированного view — обычным REFRESH. Перед concurrent refresh проверять `ispopulated` и действующий непарциальный unique index по обычным столбцам.

Refresh worker должен удерживать session advisory lock на отдельном соединении: второй worker пропускает запуск и повторяет его позднее. Во время refresh читатели продолжают видеть предыдущий полный снимок. После успеха фиксировать watermark **выбранного до refresh** завершённого batch, время завершения и длительность; изменения, поступившие позже, требуют следующего запуска. При ошибке не продвигать watermark и не выдавать данные за свежие; повторять с backoff и показывать возраст последнего успешного снимка. Для запроса, требующего новой версии assignment, ждать соответствующего watermark либо сообщать, что данные ещё не готовы. Текущая версия не добавляет scheduler или ложный статус свежести в API.

Concurrent refresh пересчитывает весь запрос, а не инкрементальную дельту. Для крупных загрузок измерять отдельно время refresh, WAL, временное место и задержку ingest. Эти метрики этим read benchmark не покрываются.

## Partitioning

Не вводится: нет измерения production объёма/retention, подтверждающего пользу. Разбиение затронет PK/FK, уникальность ID и multi-release запросы. Текущий эксперимент проверяет локальный индекс без такого изменения контрактов. Следующий повод для отдельного эксперимента — подтверждённые проблемы retention или сканирования больших исторических релизов.

## Измерения 13 ноября 2026

PostgreSQL 18.6 / PostGIS 3.6.4, Alembic `202611100001`. Docker image linux/amd64 на Apple Silicon (эмуляция); абсолютное время нельзя переносить на production. Полные планы и все 20 повторов: `database/benchmarks/week-13/results.json`.

| Запрос | Строк результата | Median до, мс | После, мс | P95 до, мс | После, мс |
| --- | ---: | ---: | ---: | ---: | ---: |
| distance_selective | 1 | 605.739 | 0.627 | 645.304 | 1.057 |
| distance_broad | 20000 | 1212.385 | 1218.518 | 1319.242 | 1538.164 |
| intersects | 105 | 9.897 | 8.628 | 12.050 | 8.950 |
| freight_summary | 14 | 53.551 | 51.848 | 58.953 | 55.639 |

Индекс: 9,830,400 байт; построение 8778.5 мс. Для всех четырёх запросов совпали SHA-256 полных отсортированных результатов. Узкий поиск использует `ix_road_edges_geography`. Широкий поиск возвращает 20 000 рёбер: median почти не меняется, P95 вырос; улучшение относится только к селективному spatial lookup. Небольшие различия контрольных запросов не приписываем новому индексу.

Итог №1: воспроизводимый before/after и SQL-кандидат готовы. Production adoption требует review №3, Alembic-миграции и повторного измерения на реальном распределении геометрии; в этой работе production schema не изменена.

## Проверка замечания: полный statement affected_roads

Замер `distance_selective` выше относится к прямому spatial WHERE. Он **не подтверждает ускорение `analytics.affected_roads`**: установленная функция использует `CASE p_method` внутри `EXISTS`. Индекс остаётся экспериментальным reference candidate; перенос результата 605,739 → 0,627 мс на функцию недопустим.

Дополнительный benchmark `scripts/benchmark_week13_affected_roads.py` извлекает полный `RETURN QUERY` через `pg_get_functiondef` установленной функции. В измеряемом SQL заменяются только имена двух таблиц на temporary clones и пять именованных аргументов на параметры PREPARE. Сохраняются correlated MIN(ST_Distance), EXISTS, CASE, фильтры hazard/network/graph и ORDER BY. Определение функции, SHA-256 и обе версии statement включены в raw report. Миграция функции сверена с актуальной main: различий нет.

```sh
python scripts/benchmark_week13_affected_roads.py --output database/benchmarks/week-13/affected-roads-results.json.gz --repeats 20
```

Fixture содержит 10 000 рёбер в пяти графах; hazard 1 имеет одну точку, hazard 2 — три перекрывающихся полигона. Проверяются радиусы 100 и 100 000 м и метод intersects. Это отдельный набор данных; его абсолютные времена нельзя сравнивать с прежним набором из 100 000 рёбер.

Каждая комбинация проходит семь прогревочных выполнений и 20 EXPLAIN ANALYZE в одной сессии. Режим `auto` дополнен `force_custom_plan` и `force_generic_plan`, чтобы не делать вывод по одному первому custom plan. Для каждого режима сохраняются счётчики prepared generic/custom plans, все raw plans с BUFFERS, median/P95, число строк и SHA-256 результата. Между кейсами одного режима подготовленный statement сохраняется, между фазами и режимами создаётся заново. Сравниваются результаты всех режимов до/после с baseline auto; пустой результат и повторяющиеся edge ID считаются ошибкой.

Измеряется полный внутренний statement, допустимый в замечании как альтернатива вызову функции. Это не внешний Function Scan: планы его внутренних узлов видны напрямую. PREPARE моделирует custom/generic parameter planning, но не измеряет собственный кеш PL/pgSQL и проверки аргументов функции; использование production-функции на реальных данных остаётся отдельной проверкой. Таблицы клонируются с индексами и CHECK, без FK/триггеров; изменения откатываются. Production-функция и миграции не меняются.

### Результат проверки полного statement — 16 ноября 2026

| Режим | Кейс | Строк | Median до → после, мс | P95 до → после, мс |
| --- | --- | ---: | ---: | ---: |
| auto | single_selective | 1 | 66.527 → 67.218 | 73.869 → 71.498 |
| auto | multiple_selective | 4 | 1130.074 → 1017.016 | 1973.756 → 1064.652 |
| auto | multiple_broad | 2000 | 1310.073 → 1304.202 | 2156.768 → 1321.017 |
| auto | multiple_intersects | 4 | 20.431 → 19.142 | 33.870 → 19.338 |
| force_custom_plan | single_selective | 1 | 65.844 → 65.745 | 68.697 → 66.687 |
| force_custom_plan | multiple_selective | 4 | 1015.378 → 1008.234 | 1106.959 → 1037.367 |
| force_custom_plan | multiple_broad | 2000 | 1304.657 → 1295.182 | 1368.432 → 1306.219 |
| force_custom_plan | multiple_intersects | 4 | 20.335 → 19.158 | 21.437 → 19.521 |
| force_generic_plan | single_selective | 1 | 144.361 → 127.942 | 169.093 → 136.981 |
| force_generic_plan | multiple_selective | 4 | 1134.076 → 1056.861 | 1733.299 → 1068.823 |
| force_generic_plan | multiple_broad | 2000 | 1377.341 → 1354.793 | 1787.246 → 1464.688 |
| force_generic_plan | multiple_intersects | 4 | 83.249 → 82.380 | 100.821 → 84.140 |

Во всех 240 after-планах кандидат `ix_road_edges_geography` **не использовался**. Двенадцать before/after сравнений (480 измеренных планов) сохранили число строк и SHA-256; результаты также совпали между auto/custom/generic. Несколько перекрывающихся геометрий не дублируют рёбра. Небольшие изменения времени не считаем эффектом неиспользуемого индекса: порядок фаз фиксирован, среда Docker linux/amd64 эмулируется на Apple Silicon.

**Вывод:** добавление только geography GiST не подтвердило ускорение текущего полного statement `affected_roads` на этом fixture. Не рекомендуем внедрять индекс в рабочий путь на основании прежних 605,739 → 0,627 мс. Для следующего эксперимента нужна отдельная проверка переписывания spatial predicate с сохранением семантики, несколькими геометриями и всеми режимами planning. Production-функция в этой правке не переписывается.

Raw evidence: `database/benchmarks/week-13/affected-roads-results.json.gz` (gzip JSON, все планы без сокращений, исходное определение функции и SHA-256). Воспроизведение и распаковка:

```sh
python -m gzip -d database/benchmarks/week-13/affected-roads-results.json.gz
```
