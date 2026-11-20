# DB performance appendix — Week 15

Это сводка сохранённых измерений, а не новый production benchmark.
[Полный W13 отчёт](week-13-performance.md) содержит методику и таблицы.

| Проверка | Evidence | Допустимый вывод |
|---|---|---|
| Прямой spatial WHERE, 100 000 synthetic roads, 20 повторов | [results.json](../benchmarks/week-13/results.json) | Selective distance median 605.739 → 0.627 мс, P95 645.304 → 1.057 мс; candidate geography GiST применён. Только этот запрос. |
| Broad distance на том же fixture | тот же JSON | Median 1212.385 → 1218.518 мс; универсального ускорения нет. |
| Полный RETURN QUERY установленной affected_roads, 10 000 synthetic roads | [affected-roads-results.json.gz](../benchmarks/week-13/affected-roads-results.json.gz) | 12 before/after кейсов, 480 raw plans; candidate не использован ни в одном из 240 after-планов. Ускорение рабочей функции не подтверждено. |
| Целостность результатов | SHA-256 и row counts в обоих reports | Before/after равны в пределах этих fixtures; это не доказательство на всех production данных. |

Полный statement сохраняет CASE внутри EXISTS, correlated MIN distance, несколько
hazard geometries, фильтры release/graph и ORDER BY. auto, force_custom_plan и
force_generic_plan выполняются повторно в одной сессии после прогрева. PREPARE
не эквивалентен измерению PL/pgSQL cache и проверок аргументов. Геометрии/число рёбер
в двух benchmarks различаются; абсолютные времена между ними не сравниваются.
Среда — PostgreSQL 18/PostGIS 3.6, Linux amd64 под эмуляцией Apple Silicon;
fixed before-then-after порядок не исключает влияние кэшей/нагрузки.

## Воспроизведение

На выделенной мигрированной PostGIS с установленными Python-зависимостями и
DATABASE_URL, из корня репозитория:

```sh
uv run python scripts/benchmark_week13_db.py --repeats 20 --output /tmp/week15-direct.json
uv run python scripts/benchmark_week13_affected_roads.py --repeats 20 --output /tmp/week15-statement.json.gz
```

Скрипты создают temporary clones и откатывают изменения; reference candidate не
устанавливается в production. Второй скрипт сохраняет определение установленной
функции и его hash. Исходные W13 evidence не перезаписывайте новым результатом.
Статистики: median и P95 nearest rank (`ceil(0.95*n)`); row count/hash необходимо
проверить до обсуждения производительности.

## Условия дальнейшего внедрения

Нужны фактический вызов affected_roads или полный внутренний statement с теми же
параметрами/формой предиката, повторные вызовы в одной сессии, несколько hazard
geometries, raw plans и равенство результатов. Если внешний EXPLAIN скрывает
PL/pgSQL statement, в disposable DB можно использовать auto_explain с
log_nested_statements/analyze/buffers. Отдельно проверить поведение custom/generic
plans на реальном распределении данных. Только после этого — review №3 и новая
Alembic migration. W15 новых индексов, partitioning и scheduler не вводит.

Для mv_edge_freight_load первый refresh обычный; CONCURRENTLY допустим после
первого заполнения и при подходящем UNIQUE index без WHERE/expressions. Одновременные
refresh workers требуют session advisory lock. Watermark продвигается после успеха
для выбранного до refresh batch; при ошибке сохраняется предыдущий snapshot.
Это проект условий эксплуатации, не реализованный scheduler. Его latency/WAL/IO
и полный API/ML restore не измерялись этим SQL benchmark.
