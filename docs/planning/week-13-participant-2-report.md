# W13 — участник №2: реализация и приёмка

10 ноября 2026. Задача [#48](https://github.com/GOGSIM/freight-disruption-radar/issues/48).
Ветка `konash/week-13-participant-2-routing-performance` создана от main `6ba3a66`.
[План и уточнения](week-13-participant-2-plan.md).

## Повторная сверка с методичкой

Проверен README Week 13 №2, строки 1030–1048. Ответственность №1 (DB profiling)
и №3 (API/ETL/ML profiling) в эту реализацию не перенесена.

| Требование | Что выполнено | Подтверждение |
|---|---|---|
| Dijkstra vs A* | Действующие native target-set методы на одном графе, отдельный последовательный процесс на алгоритм | [Driver](../../scripts/benchmark_router.py), оба порядка запуска полного EU |
| Median/P95 | 30 raw samples после 3 warmups на запрос, median и nearest-rank P95 | [Методика и числа](../benchmarks/week-13-router.md), unit tests |
| Expanded nodes | Реальный счётчик native RouteResult, повторяемость каждого алгоритма | Все шесть EU направлений; не выводится из длины маршрута |
| Memory | PeakWorkingSetSize Windows / нормализованный ru_maxrss Linux/macOS, отдельные фазы | Raw JSON и таблица process peak; не заявлена точная память adjacency |
| Optimize adjacency if required | После измерений bottleneck adjacency не установлен, представление сохранено | Процессный peak достигается при CSV/snapshot loading, search не увеличил high-water |
| Общий DoD: before/after | Before=Dijkstra, after=A* при тех же inputs/binary; timing, expanded, process-memory ratios | Измеримый выбор стратегии, а не обещание ускорения между ревизиями кода |

По обоим порядкам запуска A*/Dijkstra median ratio = **0.123–0.661**,
expanded ratio = **0.177–0.633**, при одинаковом физическом optimum.
Пики процесса около **790 MiB** практически одинаковы. Улучшение памяти не заявлено.
Эти результаты относятся к выбранным EU cases, не являются SLA или ML-бенчмарком.

## Воспроизводимость и корректность

- Полный pinned EU: 148 844 states / 162 787 transitions,
  `eu-osm-corridor-20261108-56f41ba47f7c-v2`; не sample25.
- Origin — neutral state, destination — весь набор arrival states из исходного
  control-routes. Проверяются directed chain, optimum, physical sum и native risks.
  Равные optimum разных алгоритмов не требуют одинаковых edge lists.
- Время охватывает pybind call/native search/result conversion. Parsing, IO,
  validation и чтение RSS выполняются вне timing interval.
- Фактический native path, configuration/NDEBUG/compiler и SHA binary/inputs/driver
  записаны в отчёт. Performance mode отклоняет неподтверждённую optimized build;
  CI использует явно обозначенный smoke без порогов latency/RSS.
- Полный EU и dev-mini измерены на чистом `232d0d3`. Изменение `67a6fc3` исправляет
  только optional Git provenance для извлечённого архива; native binary и путь
  измерения не менялись. Старые цифры не приписаны новой ревизии.
- Все samples и обе очередности сохранены в [results](../benchmarks/results/week13-eu-dijkstra-first.json).
  Индекс остальных raw файлов, ограничения и команды — в [benchmark report](../benchmarks/week-13-router.md).
  Raw graphs, DLL/PYD и build directories в Git не включены.

## Проверки

На коде `67a6fc3` (последующие изменения — документы и сохранённые измерения):

- Свежая Release pybind сборка: **55/55 CTest**. C++ core/headers/tests не изменены.
- Полный Python/native suite: **304 passed, 92 skipped, 44 subtests**.
  Пропуски относятся к зависимостям/DB; Docker/PostgreSQL локально недоступны.
- Frontend **122 passed**, production build выполнен; UI/source не менялись.
- Ruff check/format, diff-check пройдены. Все прежние восемь CI jobs сохранены;
  отдельный шаг cpp-pybind требует свежий native module и запускает W13 suite.
- Сохранённые JSON перепроверены: SHA driver совпадает с измеренной ревизией,
  Release/NDEBUG и binary/inputs двух workers совпадают, samples конечны,
  P95 пересчитан, per-algorithm route signatures совпадают между очередностями.

Команды (после настройки Python dependencies и native DLL search path своей OS):

```text
cmake --build build/w13-release --parallel
ctest --test-dir build/w13-release --output-on-failure
python -m pytest -q
python -m pytest backend/tests/test_week13_benchmark.py -q
cd frontend
node scripts/build.mjs
node --test tests/*.test.mjs
```

Для Python нужен PYTHONPATH с фактической папкой свежего native module и корнем
репозитория; frontend build/test выполняются из frontend, как в package.json.
Команды EU measurements приведены отдельно в benchmark report. Exact-head
GitHub CI и его run URL публикуются в PR после push, локальные skips не считаются pass.

## Совместимость и возможные правки W12

Проверены main `6ba3a66068750d7e263b76e663b311d41e380cdf` и все текущие открытые PR:
№44 `5d4854c21588bedf313d76d735b00c3176cb0241`,
№45 `8b4bfae2ab471ec2c012d4258ed24292a323653f`,
наша W12 №47 `38c66d9aaae7babe5f26910d46b485fd47c11e3a`.
Парные merge-tree и последовательное общее объединение не имеют content conflicts.

Временное общее дерево кода `f20b77ebb0c8c694712ff455acced15c8562573e` собрано с
единственным Release native module для W12/W13. Итог совместного suite записан
в PR: **341 passed, 95 skipped, 44 subtests**. Core/headers/CTest sources этого дерева в точности совпадают с W12,
где выполнены 59 CTest и exact-head CI 8/8; новый combined CTest прогон не заявляется.
Общий frontend после prebuild: **138/138**, production build выполнен.
Известный независимый дефект №45 (тест читает dist до сборки) уже передан автору;
prebuild compatibility не закрывает этот дефект чистого запуска peer PR.

W13 не содержит коммитов W12 или других участников. Изменение pybind только
добавляет metadata при инициализации module, не меняет methods/RouteResult,
алгоритмы, production default, REST, SQL или Scenario UI. Это измерение существующих
функций и соответствует ограничению W12 на новые крупные features.

Если head W12 изменится: повторить парное и общее merge-tree, общую native сборку
и affected suites; при изменении search kernel также повторить pinned EU замеры.
Не выполнять merge main самостоятельно. Final model/Explanation/joint review
W12 остаются отдельными командными зависимостями и не закрываются этими цифрами.
