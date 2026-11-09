# W13 — участник №2: план и порядок исполнения

9 ноября 2026. Scope — README Week 13 №2, не profiling API/ETL/ML №3 и не DB №1.
Ветка `konash/week-13-participant-2-routing-performance` от main `6ba3a66`.
Открыты #44 `5d4854c`, #45 `8b4bfae`, наша W12 #47 `38c66d9`.
W12 draft: инженерный CI 8/8 green, final model/explanation и joint review открыты.

## Матрица ТЗ

| Требование | Реализация | Приёмка |
|---|---|---|
| Dijkstra vs A* | Отдельный benchmark driver поверх действующих native target-set methods | Одинаковые versioned graph/cases; независимые workers, статус и optimum совпадают |
| Median/P95 | Warmups, все raw samples, median и nearest-rank P95 | Детерминированные unit tests статистики; finite/nonnegative; validation вне таймера |
| Expanded nodes | Из реального RouteResult для каждого case | Repeatability; число не вычисляется из длины path; без обязательного ускорения |
| Memory | Peak RSS/working-set процесса на Linux/macOS/Windows | Изолированный worker на алгоритм; этапы imports/load/native/search; bytes, scope и ограничения |
| Optimize adjacency if required | Решение только после измерений и анализа существующей структуры | Без доказанного bottleneck representation не менять; решение и результаты записать |
| Общий before/after metric | Before=Dijkstra, after=A* на тех же queries и build | Отдельные timing/expanded/memory ratios, без обещания speedup и без подмены старого W10 baseline |

W13 измеряет уже существующие алгоритмы, не добавляет крупную feature после W12
freeze. Не переключать production default router, не переписывать adjacency ради
показателей. Если измерения докажут необходимость core optimization — отдельный
reviewable шаг с одинаковыми workloads before/after и regression suite.

## Этапы и проверки

1. Перечитать README/CONTRIBUTING/AGENTS, benchmark W7, W10 EU report/ verifier,
   graph loader и текущие PR. Сохранить пользовательские worktrees. Получить
   только main и открытые PR heads; не fetch/prune закрытые/удалённые ветки.
2. Зафиксировать этот план, затем повторно сверить все пять пунктов ТЗ и пересечения.
3. Additive build metadata в pybind: actual CMake configuration, compiler, NDEBUG.
   Сигнатуры и frozen payload не менять. Независимый участок module initialization
   должен объединяться с W12 methods/исправлениями; проверять это merge-tree.
4. Реализовать `scripts/benchmark_router.py`: parent запускает отдельный worker
   на Dijkstra/A*, последовательно, без параллельной конкуренции за CPU/RAM.
   Native directory задаётся явно, worker проверяет фактический путь импорта,
   binary SHA и build config. Performance report требует Release-подобную сборку;
   CI smoke разрешает unoptimized build с явной меткой, не performance acceptance.
5. Cases: signed-int64 source/target strings, graph identity; reachable, reverse,
   same-node и unreachable fixtures. Full EU берёт шесть control routes с neutral
   origin/all arrival states из опубликованного control-routes.json. Ошибки
   manifest/case identity/unknown nodes отклонять до измерений.
6. Timing включает pybind call + native search + result conversion, не parsing,
   validation, RSS reads или IO. Записывать raw samples. После каждого search
   проверять status/chain/physical distance/risks и repeatability. Между algorithms
   сравнивать optimum, а не требовать одинаковые edge_ids при равных путях.
7. Memory — process peak, не точные allocations core и не сумма sizeof(Graph).
   Указывать interpreter/NumPy/Python snapshot/validation index/native graph в scope.
   Delta между high-water marks не выдаётся за live query memory. Не сравнивать
   absolute RSS разных OS как эквивалентные measurements. Workers возвращают
   отдельные этапы и общий peak; память предыдущего алгоритма не загрязняет следующий.
8. Добавить tests: статистика, malformed/nonfinite/invalid cases, signed IDs,
   worker timeout/error, корректность native benchmark и repeatability. Новый
   suite явно включить в cpp-pybind job. В CI не вводить wall-time/RSS thresholds.
9. Выполнить локальный Release benchmark на dev-mini и полном pinned EU графе,
   не только на sample25. Файлы материализовать offline через существующий script,
   больших graph/raw артефактов в Git не добавлять. Зафиксировать environment,
   source hashes, build/code revision, timings, expanded и memory, границы выводов.
10. Проанализировать результаты, затем выбрать необходимость adjacency change.
    Проверить выводы против фактических чисел. Сохранить воспроизводимый JSON
    и короткий report с before/after. Не экстраполировать synthetic на EU или ML.
11. Full CTest + Python/native + frontend, lint/build и existing CI gates.
    Временное объединение main+W13+W12+все другие текущие PR: merge-tree и
    native W12 boundary/diagnostics tests; shared frontend/build tests тоже сохранить.
    Известный clean-test defect #45 учитывать отдельно от W13 compatibility.
12. После финальной проверки отдельный PR; exact-head CI должен быть green.
    W12 не переносить в историю W13. При новом W12 head повторить diff, merge-tree
    и затронутые suites. Merge в main самостоятельно не выполнять.

## Ограничения и критерии завершения

Нельзя закрыть final W12 ML/explanation gate результатами performance smoke.
W13 PR может быть подготовлен независимо, но интеграционный review/порядок merge
должен учитывать W12 и feature freeze. Ни новые модели, ни SQL indices, ни
конкурирующий frontend не входят в W13 №2.

Готовность №2: пять требований имеют код/измерения/обоснованное conditional
решение; existing API/algorithms/scenario behavior сохранены; all required CI
точного head green; текущее main/open PR сочетание проверено. Отчёт содержит
точные SHA, executed/skipped, commands и limitation memory/timing methodology.

## Уточнения после реализации и повторной сверки — 10 ноября

- Повторно прочитаны README строки 1030–1048: все пять требований и общий DoD
  сопоставлены с кодом/данными в [итоговом отчёте](week-13-participant-2-report.md).
- Для полного EU использован фактический формат `expected_distances_m`, а не
  предполагаемое поле routes. Отдельная проверка сохраняет все arrival states.
- Выполнены оба порядка запуска, 30 samples после 3 warmups. Optimum совпадает
  во всех шести направлениях; raw JSON сохранены в docs/benchmarks/results.
- Замеры относятся к чистому `232d0d3`. Последующее изменение только получения
  Git provenance исключает присвоение архиву SHA родительского репозитория;
  оно не меняет измерение native call, memory или native binary.
- Процессный peak достигается при загрузке; adjacency bottleneck не доказан.
  Представление оставлено прежним, вывод не выдаётся за native allocation profile.
- W12 не входит в историю ветки. Проверено временное общее дерево с №44/45/47,
  в том числе native W12 diagnostics и W13 benchmark с одной общей сборкой.
- При новых правках W12: получить только её текущий head, повторить merge-tree,
  сборку общего native module и затронутые suites. Для изменения routing kernel
  также повторить EU performance experiments; для UI/docs — их профильные checks.
- Exact-head CI публикуется в PR после push. До завершения CI отчёт не утверждает
  прохождение Docker/DB на локальном компьютере.
