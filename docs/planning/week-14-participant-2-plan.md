# W14 — участник №2: routing regression и проверка после restore

Дата: 15 ноября 2026. Статус: подробный план, реализация W14 не начата.
Задача: [#54](https://github.com/GOGSIM/freight-disruption-radar/issues/54).
Ветка плана: `konash/plan-week-14-participant-2`, от main
`d276df77c1f638abe5f037147aeff129ff257872`.
Будущая ветка реализации: `konash/week-14-participant-2-routing-regression`,
создаётся от повторно обновлённого main, отдельно от W12/W13 и ветки плана.

## 1. Матрица методички и критерии приёмки

Основание — README, Week 14: Regression, reproducibility, restore, раздел №2.
Ориентир участника №2 — 12 часов; ожидание данных и совместного restore отдельно.

| Требование | Действия №2 | Проверяемое доказательство |
|---|---|---|
| Full Catch2 suite | Инвентаризировать все зарегистрированные тесты; свежая сборка с BUILD_TESTING=ON; полный CTest без фильтра | Список discovery, ненулевое число тестов, все обязательные случаи найдены и выполнены; exit code 0 |
| One-way/unreachable/blocked/scenario | Закрыть пробелы в направленности, достижимости, overlays и изоляции | Native fixtures с независимым ожидаемым optimum; API/native consumer tests; отрицательные случаи |
| A*=Dijkstra invariant | Дифференциальная проверка одинаковой задачи поиска и независимый oracle на малых графах | Совпадают статусы и optimum; каждый directed path и его метрики проверены отдельно |
| Routing UI tests | Загрузка, ошибки, пустые/нулевые маршруты, сценарии, diagnostics, race/reset и межмодульные ответы | Полный Node suite + build/typecheck/lint; изменённые реальные flows проверены в браузере при реализации |
| Общий DoD: regression green, clean restore proven | Выполнить routing checks до/после restore, подготовленного №1/№3 | Одинаковая идентичность графа и ожидаемые маршруты; сохранённый результат читается без reinference; совместный протокол restore |

Не закрывать общий DoD только зелёным Catch2 или `compose restart`: restore
проверяется в действительно пустом окружении из согласованной резервной копии.

## 2. Границы и зависимости

- №2 владеет C++ routing, native boundary и routing/scenario UI regression.
- №1 владеет DB/FK/CHECK/duplicate/invalid-geometry тестами и дизайном БД;
  №3 — общими ETL/API/ML pytest, ML reproducibility, migrations и восстановлением
  пустого окружения. Backup/restore исполняется №1/№3, №2 проверяет его routing результат.
- Не добавлять scheduler, индексы, partitioning, новый ML trainer, REST endpoint,
  новую архитектуру графа или competing Risk Factors UI в задаче W14.
- Production bug исправляется только вместе с воспроизводящей регрессией,
  минимальным изменением и повторной проверкой frozen contracts.
- После feature freeze W14 должна укрепить существующее поведение.

### Зафиксированная текущая база

| Ветка/PR | Проверенный head | Значение для W14 |
|---|---|---|
| main | `d276df77c1f638abe5f037147aeff129ff257872` | Включает W12 №1/№3; наша paired diagnostics ещё отдельно |
| Наша W12 #47 | `82366f91b81dc7c0833c4dc3d8c98fbdffc843df` | Diagnostics, directed shapes, baseline при unreachable, server default lambda |
| Наша W13 #49 | `7428719f80596555ac8d9291b3df1cead3dc1eab` | Benchmark/build metadata, неизменённый search kernel |
| W13 №3 #52 | `67b89bf5d612647eed0da23b578c97405476daf7` | Batch inference, feature SQL и profiling; влияет на routing consumer |
| W13 №1 #53 | `8e6233ab39ebc080150b4b1c064a1da40d9f7400` | Временный DB benchmark/reference candidate; production schema не меняет |

На 15 ноября парные merge-tree для наших веток с main/остальными открытыми PR
и последовательное общее дерево чистые. Проверенное дерево:
`3f9e156ace35cb26e21c46abffbc22987637cce5`.
Совместно выполнено: 367 Python/native tests passed, 91 skipped, 44 subtests;
frontend после сборки — 148 passed. Native C++/CMake/bindings совпадают с уже
проверенной общей W12+W13 Release-сборкой. Это исходные доказательства аудита,
а не утверждение, что будущая W14 уже выполнена.

Наш исправленный #47 прошёл [exact-head CI, 8/8 jobs](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/43700565255).
Результаты peer-аудита: [#52, два замечания к profiling](https://github.com/GOGSIM/freight-disruption-radar/pull/52#pullrequestreview-5910132774),
[#53, scoped approval benchmark/reference SQL](https://github.com/GOGSIM/freight-disruption-radar/pull/53#pullrequestreview-5910133058).

### Открытые условия

1. Перед реализацией повторно проверить статус #47/#49. Предпочтительно принять
   их до создания W14 code branch; если ещё открыты — тестировать временный stack,
   не включать их коммиты в W14 и не заявлять тестирование отсутствующих функций.
2. #52 требует исправления конфликтующих условий Houston batch profiler и
   подвижного SQL baseline. Реальный PostgreSQL equivalence/EXPLAIN gate остаётся
   отдельным; passing mocks и synthetic timing не закрывают его.
3. Настоящие Houston export/held-out features и matching trusted artifact пока
   не доступны. Наш paired endpoint ограничивает ML dev-mini и сообщает
   incomplete/unavailable. Real Houston explanation → routing checkpoint не
   заменяется synthetic fixture и не объявляется завершённым в W14 отчёте.
4. Согласовать с №1/№3 backup identity, состав файлов/artifacts, checksum,
   способ restore и контрольные OD до прогона. Результаты без этих данных
   помечаются как ещё не выполненный общий gate.

## 3. Этап A — повторная разведка и инвентаризация (1,5 ч)

1. Проверить рабочее дерево; сохранить пользовательские изменения и worktrees.
   Получить main и heads только текущих открытых PR. Не fetch/prune/delete
   закрытые или удалённые ветки, не force-push чужие ветки, не merge main.
2. Снова прочитать README/CONTRIBUTING и актуальные AGENTS.md, если появятся.
   Обновить таблицу SHA и построчно сверить разделы W12 freeze и W14 №2/DoD.
3. Снять список существующих Catch2/CTest cases и frontend/API regressions.
   Для каждого пункта матрицы отметить existing coverage, gap или shared gate.
4. Реиспользовать действующие `astar_test.cpp`, `target_set_test.cpp`,
   `scenario_test.cpp`, `scenario_overlay_test.cpp`, `stability_test.cpp`,
   `source_agnostic_test.cpp`; не создавать копии уже достаточных тестов.
5. Записать Python/Node/CMake/compiler/Catch2/native build configuration.
   Устранить missing dependencies до оценки failures; skips не считать pass.

Результат: inventory и список только необходимых новых регрессий.

## 4. Этап B — native oracle и направленные сценарии (3 ч)

Предполагаемые изменения — существующие C++ test files. Если нужен отдельный
набор, добавить `cpp-router/tests/week14_regression_test.cpp` и включить его в
единственный `freight_router_tests` target, сохранив все прежние sources.

### Набор задач

| Случай | Ожидаемый результат |
|---|---|
| Только ребро A→B | A→B ok; B→A unreachable; не появляется неявное обратное ребро |
| Изолированный известный узел | unreachable, пустые edges/nodes и отсутствующие метрики; отличается от invalid endpoint |
| Неизвестный source/target, пустой или смешанный target set | Действующий invalid status; валидация выполняется и для same-node запроса |
| Source входит в target set | Native zero path: source node, no edges, distance/risk 0; REST geometry null |
| Blocked directed edge | Обход с известным optimum либо unreachable; обратный EdgeId блокируется независимо |
| Block + manual override одного ребра | Block выигрывает; ребро отсутствует в результате |
| Model + manual zero + inherit | Явный 0 сохраняется; inherit возвращает model/base; baseline не меняется |
| Две параллельные scenario requests и повтор baseline | Нет утечки blocks/overrides/model risk между запросами или изменения immutable graph |
| Signed int64 IDs | 0, -1, MIN/MAX валидны при наличии в графе; overflow/noncanonical отклоняются на соответствующей границе |
| Target-set/turn states | Neutral origin и все arrival states; cheapest reachable target, без обхода turn restrictions |

### Правила инварианта

- Для Dijkstra и A* задать один directed graph, source, target set, RiskField и
  ScenarioOverlay. В обоих случаях objective — physical distance с теми же blocks.
- Сравнивать status и distance optimum с документированным abs/relative допуском.
  Начальная политика — abs=1e-6 м, rel=1e-9 для distance/objective; native risk
  сравнивать с учётом float32 inputs (abs=1e-7), REST risk — округления до 6 знаков.
  При равных путях edge lists и risk metrics двух алгоритмов могут отличаться:
  проверять корректность каждого пути и его метрик, а не требовать одинаковый tie.
- Проверять directed continuity, известность EdgeId, отсутствие blocked edges,
  достижение допустимого target, сумму distances и weighted/max risk по выбранным рёбрам.
- Не вводить глобальный invariant `expanded_A* <= expanded_Dijkstra` или временной
  порог: это не обязательное свойство каждого графа и tie order.
- Сохранить проверки scaled Haversine для искусственно коротких distances;
  включить географические, coincident/missing-coordinate и разреженные графы.
  Не заменять действующий допустимый heuristic contract случайными предположениями.
- На малых графах добавить независимый Floyd–Warshall либо полный перебор простых
  путей как oracle. Не вызывать production Dijkstra внутри «независимого» oracle.
  Для generated cases — фиксированный seed, ограниченный размер, positive finite
  distances в ограниченном диапазоне, seed/case в failure output. Для одинаковых
  графов на Windows/Linux использовать выходы mt19937 и явно заданное integer
  mapping; не полагаться на одинаковое поведение std::uniform_*_distribution
  в разных standard libraries. Специальные numeric fixtures задавать явно.
- Для risk-aware objective отдельно проверить независимый optimum
  `sum(distance * (1 + lambda * effective_risk))`, приоритет blocked/manual/model/base
  и lambda=0. В коде нет отдельного risk-aware A*: не изобретать его для W14 и не
  сравнивать physical optimum Dijkstra с risk-aware objective как одну задачу.
- Nonfinite/negative risk/lambda, distance<=0 и overflow проверять как invalid
  input или действующий overflow contract; не использовать их в valid generated graphs.

## 5. Этап C — Python/native consumer contract (1 ч)

Использовать существующие native E2E и W12 suites после доступности #47.
Возможный новый файл — `backend/tests/test_week14_routing_contract.py`, только
для routing consumer boundary; общий backend/ML audit остаётся у №3.

Проверить scalar/target-set pybind IDs без потери precision, zero/unreachable
ответы, свежую native module identity, endpoint versions, ordered geometry и
rounding risk. Сохранить регрессии GOGSIM:

1. Первый/средний stored segment в обратном порядке, file и PostGIS reader;
   full route и segments направлены согласованно, входной snapshot не изменён.
2. HTTP 200 + scenario unreachable сохраняет независимые baseline diagnostics,
   scenario trace/geometry пусты, saved result ID не потерян.
3. Пропущенный risk_lambda нормализуется в 2 при risk_context; explicit 0 остаётся
   нулём; null/bool/string и верхнеуровневый lambda не становятся допустимыми.
4. Unknown/duplicate model EdgeId, graph/model/batch mismatch отклоняются до
   native search; EU ML guard не отключается ради прохождения теста.
5. Persisted result читается без нового вызова predict/explain. Отдельно сохранять
   доказательство из настоящего DB/native E2E, не выдавать storage double за restore.

## 6. Этап D — routing UI regression (2 ч)

Рабочие места: `frontend/tests/route-planner.test.mjs`, `eu-routing.test.mjs`,
`scenario-workspace.test.mjs`, `scenario-workspace-page.test.mjs` и, после #47,
`risk-segments.test.mjs`. Отдельный week14 test file нужен только при независимом gap.

- Load/pending → success; 404 unreachable, 409 context mismatch, 422 bad request,
  503 unavailable, network error и malformed payload. Ошибка не оставляет старую
  scenario geometry/метрики и не выдаёт baseline за рассчитанный сценарий.
- Zero route показывает корректное состояние с geometry=null; не рисует
  выдуманную точку/две наложенные линии и не подставляет forward fixture в reverse.
- Base-only shortest и unavailable safest различимы. Default lambda и explicit
  zero проходят одинаковые правила на request/echo/context границах.
- Edit, reset, model/graph/data-pack change, поздний async response и dispose:
  старый response не восстанавливает устаревшие roads, selection, trace или result ID.
- Scenario unreachable сохраняет selectable baseline segments/context и очищает
  только scenario route. Проверить selection table↔map и keyboard focus для тех
  flows, которые реально изменены; не ограничиваться тестом строки HTML.
- Directed IDs остаются строками signed int64. Same edges разных occurrences
  различаются по ordinal; блокировка направления не касается противоположного EdgeId.
- В integration fixture использовать фактический versioned API payload.
  Не адаптировать тестовую JSON форму к UI так, чтобы скрыть контрактный конфликт.
- Model explanation показывает данные того же batch/edge/graph/model. Пока
  runtime integration не согласована, выводить unavailable, не synthetic SHAP
  как объяснение настоящего расчёта. SHAP и manual override имеют разные источники.
- Выполнить production build до зависящих от dist проверок, typecheck/lint и
  полный test suite. При UI изменениях — браузерный smoke с настоящим API/native;
  сетевые/storage doubles допустимы в unit tests и явно отмечаются в отчёте.

## 7. Этап E — routing приёмка clean restore с №1/№3 (2 ч)

1. Получить backup checksum/ID, migration revision, source/network/graph/model/
   feature versions, manifest и список согласованных контрольных OD.
2. До restore сохранить результаты уникально оптимальных fixtures: directed
   EdgeIds, status, distance/risk с допуском, scenario/result ID, batch identity.
   Не сохранять секреты, connection strings и большие raw artifacts в Git.
3. №1/№3 поднимают отдельное пустое окружение и выполняют restore. №2 не очищает
   пользовательские volumes/БД; имя изолированного проекта и пустота target
   подтверждаются до любой очистки. Existing-volume restart не считается restore.
4. Собрать fresh native из нужной версии, не использовать PYD/SO из старого build.
   Загрузить тот же snapshot и проверить release/graph identity и доступность endpoints.
5. Повторить known forward, one-way reverse, zero, unreachable, block/detour,
   independent baseline и saved scenario reload через API/native и routing UI.
6. Прочитать сохранённый result с тем же batch/graph/model без нового inference;
   геометрия и segment order согласованы. Сравнивать результаты с пунктом 2.
7. Удалить/подменить только контрольную identity в disposable fixture и убедиться,
   что version mismatch даёт явную ошибку; не допускается тихий fallback на другой graph.
8. Записать команды, версии, backup hash, результаты before/after, actual executed
   tests и ссылку на evidence №1/№3. Если окружение/данные недоступны, оставить
   общий gate открытым с причиной и владельцем, продолжить независимые №2 tests.

## 8. Этап F — исполнение, CI и повторный аудит (2,5 ч)

### Preflight

Python проекта 3.11–3.13, Node 24, CMake, pybind11/NumPy, C++20 compiler и build tool.
Проверить наличие uv или выбранного venv: команда не должна продолжаться после
`uv not found`. Для MSVC нужен Developer PowerShell/Build Tools; не выбирать NMake,
если nmake/compiler отсутствуют. Использовать зависимости и lock/config проекта,
а не личные абсолютные пути или глобально найденный старый native module.

### Обязательная последовательность

```text
cmake -S cpp-router -B build/week14 -DBUILD_TESTING=ON -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build/week14 --config Release --parallel
ctest --test-dir build/week14 -C Release --show-only=json-v1
ctest --test-dir build/week14 -C Release --output-on-failure
python -m pytest backend/tests/test_native_routing_e2e.py backend/tests/test_week9_router_boundary.py backend/tests/test_week10_eu_routing.py -q
```

При configure передать `Python3_EXECUTABLE` из выбранного venv и `pybind11_DIR`
из `python -m pybind11 --cmakedir`; при необходимости выбрать доступный generator.
В PYTHONPATH добавить фактическую папку новой module (для multi-config обычно
build/week14/Release) и root проекта. Сначала явно проверить module.__file__ и
обязательные capabilities, затем запускать native suites. После #47 добавить
её diagnostics suites, после #49 — benchmark methodology smoke; общий pytest
и DB/ML tests согласовать с №3 и запускать в окружении со всеми нужными deps.

```text
cd frontend
npm ci
npm run build
npm run typecheck
npm run lint
npm test
```

Каждая команда проверяет exit code; Bash `set -euo pipefail`, PowerShell —
явный `$LASTEXITCODE` для native commands. Ошибка останавливает зависимые шаги.
Не выдавать пустой discovery, disabled BUILD_TESTING, filtered CTest или
pytest.importorskip native за full suite. Новые ошибки исправлять точечно,
после успешных проверок не повторять всё без новых изменений/неопределённости.

### Сохранение GitHub gates

- Сохранить все восемь текущих jobs и прежние required stages.
- Native regression включить в существующий C++ target; consumer tests — в
  cpp-pybind со свежей обязательной module. При необходимости добавлять steps,
  не отключать старые проверки ради green status.
- Restore evidence проверять в согласованном DB/Compose job №1/№3 или отдельном
  заранее согласованном gate; новый scripted restart не называть restore.
- Не вводить machine-dependent latency/RSS thresholds из W13. Full EU large data
  не скачивать скрыто в unit CI; использовать existing pinned pack/materialization
  и явно разделить быстрые fixtures и полноразмерную acceptance проверку.
- На точном финальном head дождаться полного CI, разобрать failure по логам,
  затем повторить актуальность main/open PR heads и конфликтные suites при изменениях.

## 9. Протокол предотвращения конфликтов

1. До изменений и перед push получить inventory открытых PR и их точные SHA.
2. Проверить merge-tree W14↔main, W14↔каждый current PR и общее последовательное
   объединение с настоящими parents. Парной чистоты недостаточно для общего stack.
3. Временное дерево собрать/протестировать отдельно. Не переносить peer commits
   в W14 ради подтверждения совместимости. Не merge/rebase чужие branches и не
   трогать закрытые remote refs. Main не изменять.
4. Общие CMake test lists, workflow, frontend build и OpenAPI проверять смыслово:
   после объединения все прежние tests/jobs/paths остаются. Новый tests-only PR
   не должен менять production API и model contracts.
5. При изменении peer head сравнить delta, затем повторить merge-tree и affected
   tests; при изменении kernel — полный native/oracle suite и значимые W13 controls.
6. Findings подтверждать воспроизведением, привязывать к текущему diff line и SHA.
   Не дублировать уже оставленные и не требовать правок на основании закрытого head.

## 10. Артефакты и handoff следующему исполнителю

Ожидаемые результаты реализации:

- Таблица coverage requirement→case→file→command→expected result.
- Минимальные native/frontend/routing-consumer regressions и только необходимые
  production fixes с воспроизводящими тестами; CMake/workflow — при необходимости.
- `docs/planning/week-14-participant-2-report.md`: environment, exact main/head/peer
  SHA, discovery/CTest count, actual pass/skip counts, CI URL, oracle seed/cases,
  границы synthetic/real и отдельный restore protocol/evidence.
- Отдельный W14 code PR с конкретным поведением и проверками. Не закрывать #54
  или общий W14 DoD только фактом подготовки этого документа.

Исполнитель начинает с этапа A и обновляет эту базу, затем идёт B→C→D→E→F.
Независимые проверки можно выполнять, пока №1/№3 готовят restore; отсутствие
внешнего ресурса не отменяет доступную работу и не считается пройденной приёмкой.

## 11. Финальная самопроверка плана

- Все четыре пункта W14 №2 имеют конкретные файлы, сценарии и доказательство.
- Общий green regression + clean restore DoD вынесен в отдельный обязательный gate.
- Сохранены границы №1/№2/№3 и W12 freeze; W15 документация/новые features не добавлены.
- Учтены направленность, target sets, ties, независимый oracle, explicit zero,
  default lambda, unreachable baseline, signed IDs и stale UI responses.
- Не заявлены risk-aware A*, глобальный expanded-node speedup или real Houston
  acceptance, которых текущая реализация/данные не доказывают.
- Требуются exact-head CI, свежая native module и повторная проверка текущих PR.
- Изменения этой ветки — только документ плана; реализация W14 ожидает задания.
