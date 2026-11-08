# План недель 9–10 — участник №2, C++ Routing & Frontend

Дата повторной проверки: **8 ноября 2026 года**. Статус: **план, реализация не начата**.
План составлен по текущему README, контрактам, исходникам и актуальным PR.
Отдельной методички PDF/DOCX в отслеживаемых файлах репозитория не найдено;
источником требований служит раздел 28 README. Будущие результаты тестов ниже —
критерии приёмки, а не утверждение об уже выполненной реализации.

## 1. Требования и границы ответственности

Первичные требования: [Week 9 в README](https://github.com/GOGSIM/freight-disruption-radar/blob/df209e0a48267ebe85d7281b5e7f93f2b3650914/README.md#L849-L879)
и [Week 10 в README](https://github.com/GOGSIM/freight-disruption-radar/blob/df209e0a48267ebe85d7281b5e7f93f2b3650914/README.md#L882-L915).

| Требование №2 | Запланированная работа | Доказательство завершения |
|---|---|---|
| W9: удалить US-specific assumptions из C++ | Аудит алгоритмов, географии, единиц, ID и загрузчика; изменения только там, где выявлена зависимость | Один набор алгоритмов успешно работает с независимыми графами разных регионов; US fixtures продолжают проходить |
| W9: arbitrary graph/data pack | Произвольная валидная identity графа через существующий GraphSnapshot/pybind; минимальные исправления регистрации и REST-адаптера | Новый тестовый pack проходит загрузку → native search → REST без добавления его имени в алгоритмы |
| W9: graph version metadata | Сохранение принадлежащей графу identity, проверка согласованности registry/snapshot/native/response | Тесты владения метаданными, разных версий, несовпадений и изоляции графов |
| W10: EU OSM graph | Воспроизводимый реальный дорожный snapshot NL–DE с полным коридором до Frankfurt | Provenance, checksum, стабильные ID, валидный directed graph, повторяемая сборка |
| W10: Rotterdam/Ruhr/Frankfurt correctness | Проверка отдельных плеч и маршрута через Ruhr на том же графе | Рёбра, направление, длина, геометрия и достижимость проверены независимо от картинки |
| W10: performance smoke | Измерения загрузки и Dijkstra/A* на EU-графе; небольшой детерминированный CI smoke | Отчёт с размером графа, окружением, median/p95, expanded nodes и проверкой корректности |

Общий W9 DoD: routing core не знает FAF-specific названий столбцов.
Общий W10 checkpoint: прежние frontend, API, C++ router и core schema,
новый provider/data pack. Новый параллельный EU-router или отдельный API маршрутизации не нужен.
Сохраняется запрет README ломать MVP после Week 8 ради рефакторинга.

Задачи №1 — schema/coding schemes, NULL monetary value, commodity mapping review,
Data Pack selector, EU слои и charts. Задачи №3 — FreightProvider, Eurostat/GDACS ETL,
ML compatibility и API orchestration. Их реализацию не дублировать.
Scenario Simulator, новые модели ML и performance-оптимизации недели 13 сюда не включать.
Минимальные изменения Python/frontend допустимы только для нашей сквозной routing-интеграции.

## 2. Зафиксированное состояние main и PR

Выполнены fetch, чтение статусов всех PR, представленных в remote refs,
чтение diff затрагиваемых модулей, review threads и последних workflow runs.

| Ветка / PR | Проверенный head | Состояние |
|---|---|---|
| `main` | `df209e0a48267ebe85d7281b5e7f93f2b3650914` | Наша W8 (#25) и W9 участника №3 (#27) уже слиты |
| [#28, №1 W9](https://github.com/GOGSIM/freight-disruption-radar/pull/28) | `2433d8eb8c3eb1d7bf54d7ed6618dfab8818ffa4` | Open, selector/schema checks |
| [#30, №3 W10](https://github.com/GOGSIM/freight-disruption-radar/pull/30) | `3b31b8ae2bc6f2bdb2fbf533c61777497c924234` | Draft, реальные источники, DB sinks, EU risk guard |
| [#31, №1 W10](https://github.com/GOGSIM/freight-disruption-radar/pull/31) | `42d1951c9efe3fa228ef4758f451dc29fabe2dcd` | Open, EU map/API; содержит head #28 в истории |

`git merge-tree --write-tree` выполнен для main с каждым из трёх PR и для каждой
пары PR: **текстовых конфликтов нет**. #28 — предок #31, поэтому их изменения
не нужно накладывать дважды. Результат merge-tree #30 + #31 содержит актуальный
main и #28: дерево `d5e9cb85e3a105682597360d596573aeb4168d9d`.
Это проверка слияния содержимого, не функциональная приёмка объединённой системы.

Последние CI на проверенных heads завершились успешно:
[PR #28](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/41891274674),
[PR #30](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/41847977225),
[PR #31](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/42006272547).
Совместный набор тестов временного объединения в рамках планирования не запускался.

Незакрытые review threads нужно учитывать независимо от зелёного CI:

- #28: замечание о расхождении каталога и router registry. В текущем main уже есть
  manifest-backed каталог; проверить актуальную DB-конфигурацию регрессией,
  а не автоматически считать старый комментарий новым дефектом или закрывать его.
- #30: замечания о сравнении Decimal/float для дробного тоннажа и округлении
  GDACS-геометрии при повторном импорте. Это входные риски командной интеграции;
  не объявлять идемпотентность EU загрузки доказанной до исправления/проверки.
- #31: inline review threads на момент проверки отсутствуют; это не approval.

## 3. Найденные ограничения, которые определяют план

1. C++ `graph.cpp`, `graph_loader.cpp`, Dijkstra/A* используют глобальные WGS84
   координаты и метры; явных FAF-колонок или ограничений на США в production core
   при просмотре не найдено. US-названия в fixtures сами по себе не дефект.
2. `GraphSnapshot` принимает `data_pack_id`, `graph_version`, `network_release_id`,
   но `build_graph` возвращает Graph без этих полей, а `RouterGraph` их не хранит.
   Сейчас REST возвращает версию из Python snapshot, не из native graph.
3. `backend/app/routing.py` выбирает `RISK_VERSIONS[request.data_pack]` из закрытого
   списка. Новый корректно загруженный pack может пройти native search и упасть
   при сборке ответа. #30 добавляет EU имя, но не решает общий arbitrary-pack случай.
4. `RouterRegistry.from_data_packs` использует `data_packs or DATA_PACKS`:
   явно пустая конфигурация незаметно включает default US/demo packs.
   Не проверяется равенство ключа registry и `snapshot.data_pack_id`.
5. `etl/data_packs.py` содержит конфигурационный список manifest путей — сам по
   себе он допустим. Но `READY_NAMES[pack_id]` ограничивает новые записи, а
   статус ready должен проверять согласованность реального snapshot, не только имя.
6. `frontend/scripts/build.mjs` валидирует любой route request через
   `validateRiskRouteRequest`, требующий risk_context. Это мешает EU shortest-only
   запросу, поскольку #30 намеренно запрещает EU ML inference.
7. `scripts/build_osm_sample.py` — специализированный Houston fixture generator:
   фиксированные bbox/имена/version, максимум 350 узлов, risk proxy по road class,
   ID по арифметике way/segment. Его нельзя просто запустить для межгородского EU POC.
8. В #30 и #31 одинаковый freight manifest лежит в двух каталогах (`data/packs`
   и `contracts/data-packs`). OSM identity должна быть отдельной от provenance
   Eurostat/GDACС/GISCO; существующие checksums freight менять нельзя.
9. Deployment пока не переносит предложенные EU пути автоматически:
   `Dockerfile.api` копирует `data/sample`, frontend image — только dev-mini.
   Регистрация graph с отсутствующими файлами может сломать app startup;
   это отдельный критерий доставки W10, а не выполненная возможность.
10. `RouterRegistry` поддерживает отсутствие binding и lazy construction.
    Metadata checks W9 должны сохранять этот режим; map overlays и page lifecycle
    W10 нужно проверять отдельно от успешного REST route response.

## 4. Ветки и порядок выполнения

Для реализации предусмотрены **ровно две feature-ветки и два отдельных PR**:

| Неделя | Ветка | Основа | Что в неё входит |
|---|---|---|---|
| 9 | `konash/week-9-participant-2-source-agnostic-router` | свежий main с W8 | Native metadata, generic registry/boundary, W9 tests/docs |
| 10 | `konash/week-10-participant-2-eu-routing` | свежий main после merge W9 | EU OSM, correctness, minimal routing UI integration, performance |

Текущая `konash/plan-weeks-9-10-participant-2` — только локальное хранилище
плановых документов, не третья реализация и не общий PR двух недель.
Сейчас feature-ветки не созданы, код не изменён. Не создавать W10 заранее от
устаревшего main или от W9; не выполнять две недели одновременно в общем checkout.

1. Перед стартом повторить fetch, проверить чистоту рабочего дерева, актуальные
   README/контракты и новые review comments. Зафиксировать SHA в журнале проверки.
2. Создать задачу W9 и ветку **`konash/week-9-participant-2-source-agnostic-router`**
   от свежего `origin/main`. Issue/PR создавать при переходе к реализации.
3. Выполнить W9; отдельный PR, соответствие каждому пункту ТЗ, зелёный CI и review.
4. После слияния W9 создать от нового main ветку
   **`konash/week-10-participant-2-eu-routing`**. Не повторять коммиты W9 после squash.
5. W10 — отдельный Issue/PR. Если чужие зависимости ещё не приняты, использовать
   временное интеграционное дерево/worktree для проверок; не включать чужие PR
   целиком в нашу ветку и не выдавать такой результат за main-only acceptance.
6. Не пушить в main, не применять force push к чужим веткам, не выполнять merge
   в main без отдельной команды пользователя. Префикс `konash/` сохраняет его пожелание.

## 5. Исполнительное задание недели 9

Полная последовательность реализации и инструкция для отдельного агента вынесены
в [week-9-participant-2-handoff.md](week-9-participant-2-handoff.md).
В этом общем файле остаются исходные требования, проверенное состояние PR,
общая матрица CI и перечень прежних регрессий.

## 6. Исполнительное задание недели 10

Полная последовательность реализации и инструкция для отдельного агента вынесены
в [week-10-participant-2-handoff.md](week-10-participant-2-handoff.md).
Задание зависит от принятой W9 и выполняется в собственной feature-ветке от нового main.

## 7. Как проверять конфликты при реализации

| Область | Пересечение | Правило интеграции |
|---|---|---|
| `backend/app/routing.py` | #30 добавляет EU risk guard/version | Обобщить identity без удаления guard; EU shortest 200, явный EU risk 503 |
| `etl/data_packs.py` | #30 добавляет EU planned pack | Один pack ID, отдельный routing manifest; ready только после проверки графа |
| `frontend/scripts/build.mjs`, route-build tests | #28/#31 добавляют selector/EU assets | Сохранить все страницы и пути импорта, не добавлять конкурирующие EOF блоки |
| route/map UI | #28 selector, #31 international page | Переиспользовать существующий UI, очищать stale US state, согласовать переходы |
| manifests EU | #30 `data/packs`, #31 `contracts/data-packs` | Сверить freight copies; не менять pinned source identity при добавлении OSM |
| `.github/workflows/bootstrap-ci.yml` | Все три PR добавляют DB checks | Сохранить чужие шаги/зависимости; новые checks добавить в подходящий job |
| OpenAPI/DB | #31 additive endpoint, #30 DB sinks | Сохранить новый endpoint и frozen прежние shapes; schema не менять для routing POC |
| Docker images / graph artifacts | #30 manifests находятся вне текущего COPY data/sample | Проверить наличие нужных файлов, optional EU startup, неизменный default MVP; не включать большие raw в image |

При каждом обновлении main или чужого head:

1. Сохранить SHA main/нашей ветки/всех открытых релевантных PR.
2. Проверить main↔наша ветка, наша↔каждый PR и совокупность зависимостей
   через `git merge-tree --write-tree`.
3. Для совокупности создавать временные integration commits с правильными
   родителями/worktree. Не считать чистое парное слияние доказательством всей комбинации.
4. Разрешать конфликты построчно, сохраняя чужой функционал; не применять
   массовые `ours/theirs` и не переносить чужие review fixes в наш scope незаметно.
5. На чистом объединённом дереве выполнить native/Python/frontend/OpenAPI,
   затем DB/Compose, включая тесты самих PR. Результаты записать с SHA.
6. Перед финальным push/review повторить fetch. После squash зависимости
   создать/обновить ветку от фактически принятого main и повторить проверки.

## 8. Проверки против GitHub Actions

Текущий workflow: `.github/workflows/bootstrap-ci.yml`, восемь jobs.
Зелёный результат чужого PR не гарантирует зелёный результат нашего кода.
Проверки исполнять раздельно для W9 и W10: разные build directories, точный SHA
и собственный итоговый run. В командах ниже явно выбрать номер недели;
не переиспользовать binary другой недели или другой конфигурации.
Список jobs и dependency commands перечитать перед каждой неделей: он может измениться.

| Job | Что обязательно сохранить и проверить |
|---|---|
| `repository-sanity` | Required files, UTF-8 JSON, отсутствие secrets/raw/build artifacts; новые samples добавить к валидации явно |
| `python-bootstrap` | Python 3.11, compileall, environment/smoke, полный pytest, существующие ML CLI |
| `cpp-bootstrap` | Чистая CMake configure/build, все CTest, включая текущие benchmark gates; этот job по умолчанию также собирает pybind |
| `cpp-pybind` | BUILD_TESTING=OFF build, import check, REST→native E2E; новые W9/W10 интеграционные тесты должны реально вызываться здесь |
| `docker-api-native` | API image build, существующий настоящий Houston route; в W10 добавить EU offline fixture smoke без внешней загрузки и проверить доставку manifest/sample |
| `frontend-bootstrap` | Node 24, npm ci, typecheck, npm test -- --run, build; новые модули входят в syntax checks |
| `db-bootstrap` | PostGIS readiness, Alembic до вызовов PostGIS-функций, seed/ETL, все прежние upgrade/downgrade и новые versioned graph tests |
| `week8-compose` | Чистый synthetic MVP и повторный bootstrap на том же volume; EU не ломает default dev-mini, risk и frontend |

### Локальные команды перед PR

Из корня репозитория, с установленными C++20/CMake, uv/Python и Node 24:

```powershell
$ErrorActionPreference = 'Stop'
# Для W10 заменить 9 на 10; команды выполняются из корня checkout.
$planWeek = 9
if ($planWeek -notin @(9, 10)) { throw 'Expected week 9 or 10' }
$checkBuild = "build/week$planWeek-check"
function Invoke-PlanCheck {
  param([scriptblock]$Command)
  & $Command
  if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $Command" }
}

Invoke-PlanCheck { uv sync --all-extras }
Invoke-PlanCheck { uv run python -m compileall backend etl ml scripts }
Invoke-PlanCheck { uv run python scripts/verify_environment.py }
Invoke-PlanCheck { uv run python scripts/smoke_test.py }

$pybindDir = Invoke-PlanCheck { uv run python -m pybind11 --cmakedir }
$pythonExe = Invoke-PlanCheck { uv run python -c "import sys; print(sys.executable)" }
Invoke-PlanCheck { cmake -S cpp-router -B $checkBuild -DCMAKE_BUILD_TYPE=Release `
  -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON `
  "-DPython3_EXECUTABLE=$pythonExe" "-Dpybind11_DIR=$pybindDir" }
Invoke-PlanCheck { cmake --build $checkBuild --config Release --parallel 2 }
Invoke-PlanCheck { ctest --test-dir $checkBuild -C Release --output-on-failure --no-tests=error }

# Для multi-config генератора модуль лежит в Release, для Ninja — в корне build.
$nativeDir = if (Test-Path "$checkBuild/Release") {
  (Resolve-Path "$checkBuild/Release").Path
} else { (Resolve-Path $checkBuild).Path }
$env:PYTHONPATH = "$nativeDir;$(Get-Location)"
Invoke-PlanCheck { uv run python cpp-router/tests/pybind_import_check.py }
Invoke-PlanCheck { uv run python -m pytest -q }

Push-Location frontend
try {
  Invoke-PlanCheck { npm ci }
  Invoke-PlanCheck { npm run typecheck }
  Invoke-PlanCheck { npm test -- --run }
  $env:VITE_API_URL = 'http://127.0.0.1:8000/api/v1'
  Invoke-PlanCheck { npm run build }
} finally { Pop-Location }

Invoke-PlanCheck { git diff --check }
```

Каждую команду выполнять с проверкой exit code; не продолжать цепочку после
падения. Windows Python/module/compiler должны совпадать по ABI. Для MinGW
подключить его runtime DLL directory; Release benchmark запускать независимо
от возможной отдельной Debug-сборки pybind. Не копировать абсолютные пути
разработчика в CI. Для Linux воспроизвести команды текущего workflow буквально.
Команды запускать в отдельной shell с известными env/config; не наследовать
пользовательский production DATABASE_URL или старый VITE_MAP_ROUTE_REQUEST.
Записать путь импортированного `freight_router_py.__file__` и убедиться, что он
находится в `$nativeDir`; одной успешной сборки недостаточно при stale module в PATH.
Для W10 повторить production build с EU shortest-only config и обычным dev-mini
config. PowerShell-блок — проверяемый шаблон локального запуска, не свидетельство
того, что toolchain/зависимости установлены или тесты уже прошли.

Для DB/Compose использовать отдельный disposable проект/БД, не пользовательский volume.
Прогнать `docker compose ... up --build -d`, `scripts/verify_compose_mvp.py`,
`test_week8_db_native_e2e.py`, повторный bootstrap/restart; новые DB integration
тесты запускаются с реально настроенным DATABASE_URL. Точные команды и project
name брать из текущего job. Очистка volumes допустима только для этого test project.

### Защита от ложного зелёного CI

- CTest должен обнаруживать новые cases; не ограничиваться сборкой бинарника.
- Native E2E и EU sample checks не должны silently skip в job, который обязан
  иметь pybind/sample. Локальные skips из-за отсутствия DB/ML записывать отдельно.
- Unit/CI тесты не скачивают изменяемые ответы Eurostat/GDACS/Overpass.
  Full-source retrieval — отдельный шаг с pinned checksums и явной ошибкой.
- JSON читать/писать как UTF-8; избежать cp1251, различий регистра путей,
  CRLF-sensitive сравнений и ожиданий Windows DLL на Ubuntu.
- Тесты production build не запускают несколько записывающих процессов
  одновременно в один `frontend/dist`: использовать существующий последовательный
  packaging test либо отдельные временные output directories.
- Не обновлять frozen OpenAPI/expected routes механически ради прохождения:
  сначала выяснить, что изменилось и допустимо ли это контрактом.
- Не скрывать failures через continue-on-error, отключение job или ослабление assert.
- После push проверить все jobs **актуального head/PR merge candidate**, не старый
  зелёный run. Cancelled, pending и skipped обязательного шага не считать success.
- На failure читать failing step/log, воспроизводить причину, исправлять и
  перепроверять. Rerun оправдан для подтверждённого временного сбоя среды,
  а не вместо исправления. До успешного финального run работа не готова к merge.

## 9. Критерии готовности и порядок сдачи

**W9 готова**, когда каждый из трёх пунктов №2 подтверждён кодом и тестом:
arbitrary packs проходят весь routing path, identity сохраняется и проверяется,
source-specific ограничения не проникают в core, существующий MVP не регрессирует.

**W10 готова по части №2**, когда есть воспроизводимый реальный EU graph,
проверенные Rotterdam/Ruhr/Frankfurt paths, работающие existing API/UI,
performance report и все CI checks. ML unavailable явно сохранён.
Командный DoD отдельно требует совместной проверки принятых ETL/границ/UI;
нерешённые чужие review comments и отсутствие full-source artifact не замалчиваются.

Для каждой недели подготовить:

- соответствие «пункт методички → файлы → тест → фактический результат»;
- отдельный небольшой diff без реализации задач остальных участников;
- актуальные SHA main/PR и отчёт о text/semantic compatibility;
- фактические команды и результаты, включая skips и ограничения среды;
- review №3 для native/Python boundary и №1 для frontend; DB boundary — оба владельца;
- отдельный PR, все обязательные CI jobs успешны, замечания исправлены или
  согласованно закрыты. Самостоятельно approve/merge не выполнять.

Ориентир методички: **W9 — 9 часов, W10 — 12 часов** для №2. Рабочее распределение:
W9 audit/contract 2ч, metadata/registry 3ч, regression 2ч, integration/report 2ч;
W10 source/identity 2ч, graph build 3ч, route correctness 2ч, API/UI handoff 2ч,
performance 1ч, integrated checks/report 2ч. Загрузка больших источников, очередь
CI, review и исправление входных дефектов могут потребовать дополнительного времени;
оценка не заменяет выполнение критериев приёмки.

## 10. Прежние замечания: конкретные примеры для повторной проверки

Эта матрица дополняет ТЗ и предотвращает возвращение уже обсуждавшихся дефектов.
Проверены существующие исходники/тестовые файлы и структура workflow; **новые
запуски тестов при редактировании планов не выполнялись**. Столбец «проверка»
задаёт требования будущему исполнителю, а не подтверждает прошедший test run.
Сначала использовать существующие cases; не добавлять копии тестов ради количества.

| ID | Пример и ожидаемый результат | Точки проверки / область применения |
|---|---|---|
| R01 | Чистая PostGIS БД: расширение установлено до `postgis_full_version()`; readiness проверен, SQL errors не игнорируются | workflow `db-bootstrap`, Alembic и clean Compose; обе недели |
| R02 | Четыре jobs отменены через 15 минут: cancelled не равняется passed и не доказывает ошибку assert | Проверить conclusion/steps/logs финального head; не увеличивать timeout без причины; обе недели |
| R03 | Выбор NOAA/GDACS/FEMA должен отдавать detail выбранного ID; mismatch отклоняется | `frontend/tests/hazard-map.test.mjs`, `dashboard-hazards.test.mjs`; при multi-event preview нужны details всех доступных событий. В текущем map preview отдельный single-event fixture: один detail там сам по себе не дефект |
| R04 | Hazard `end_at < start_at`, долгота 181, NaN/Inf, незамкнутый polygon отклоняются до записи | `etl/tests/test_hazard_provider.py`, `backend/tests/test_hazards.py`; W9 сохранить, W10 проверить при интеграции sources |
| R05 | `end_at:null` остаётся открытым интервалом: start до time_from не исключает активный hazard; `time_from > time_to` даёт 422 в API | `backend/app/hazards.py`, `backend/tests/test_hazards.py`, API tests; lower-level ValueError не подменяет HTTP-проверку |
| R06 | EdgeId `"-1"`, `"0"`, `"-9223372036854775808"`, `"9223372036854775807"` сохраняются без округления; выход за диапазон/неканоническая запись отклоняются | native/pybind, backend schema, `road-map.test.mjs`, `route-planner.test.mjs`; обе недели, сквозной EU response |
| R07 | weighted=0.123457, max=0.1234567 допустимы с согласованным округлением/допуском; существенное превышение отклоняется | `test_routing_adapter.py`, `route-planner.test.mjs`; не ослаблять сравнение произвольным большим epsilon |
| R08 | Same-node: distance=0, edges=[], weighted=max=0, geometry=null одновременно; distance=0 с edges/geometry или пустые edges с ненулевым risk недопустимы. При distance>0 нужны edges и geometry | `RouteVariant`, `test_week8_router_boundary.py`, `test_routing_adapter.py`, `route-planner.test.mjs`; renderer выдаёт пустой SVG path, не точку из двух одинаковых координат |
| R09 | Изменение connector policy не перезаписывает прежнее назначение без сохраняемой version identity | В текущем `database/ddl/003_roads.sql` и migrations нет `policy_version`; unique только zone/network/graph. Для persisted EU connectors это открытая зависимость №1/№3, не уже выполненная гарантия |
| R10 | `risk_lambda` расположен внутри `risk_context`; valid risk context реально включает risk-aware path. EU shortest-only request разрешён без context, но не запускает US model | `route-planner.test.mjs`, build config, backend native E2E и #30 guard tests. General validator optional-context; strict risk validator сохраняет требования |
| R11 | Повторные Back/Forward не уничтожают reusable controller; final pagehide abort/dispose, pending response не оживляет закрытую страницу | `frontend/tests/scenarios.test.mjs` сохраняется; в W10 проверить также реальный entrypoint `map-page.js`, где сейчас есть `once:true` cleanup |
| R12 | При конфликте в README/build/workflow сохранить Week 7 link один раз, поздний risk-predict/risk-overlay контент и страницы/тесты коллег | Построчный combined diff + build; отсутствие conflict markers не доказывает, что функционал сохранён |
| R13 | Повторный ingest тоннажа 31000.1 и GDACS точки [5.404612345678,51.419112345678] не падает из-за Decimal/float и GeoJSON rounding | Текущие review threads #30: перепроверить после изменения head, исполнить DB integration на combined tree; не исправлять чужой ETL скрыто в routing PR |
| R14 | UTF-8 Cyrillic JSON читается одинаково на Windows/Linux; parallel packaging tests не пишут одновременно в один dist; native tests используют свежий module | `backend/tests/test_mvp.py`, frontend packaging, CMake/pybind jobs; не регенерировать frozen schema ради encoding mismatch |

Разделить выводы в delivery report:
- **confirmed in current source** — проверено чтением, с path и актуальной строкой;
- **passed on SHA** — реально выполнена команда, приложен результат;
- **not run / blocked** — указаны отсутствующая среда/входные данные/чужая зависимость;
- **not applicable** — обосновано отсутствием затрагиваемого поведения, не используется
  для исключения общей обязательной CI job.

Если старый пример уже исправлен, сохранить regression case. Если дефект остался
в исходном main и не относится к изменяемому коду, зафиксировать baseline defect,
не объявлять его своей регрессией и не расширять scope молча. Зависимый acceptance
gate всё равно остаётся незакрытым до фактического решения.

## 11. Повторная проверка пакета передачи

8 ноября 2026 повторены fetch, PR metadata, heads, CI runs и шесть пар merge-tree
(main с каждым из #28/#30/#31 и пары между ними). SHA и результаты из раздела 2
не изменились: текстовых конфликтов нет, текущие три runs success. Это не проверка
ещё не существующего кода W9/W10 и не обещание отсутствия будущих CI failures.

По сравнению с первой редакцией устранены неоднозначности:
- Для исполнения два отдельных handoff-файла, две feature-ветки и два PR;
  общий файл хранит единую CI/regression matrix, а не дублирует шаги недель.
- W9 не требует принятия W10: EU guards чужого PR проверяются на combined tree,
  frontend shortest-only адаптация отнесена только к W10.
- W10 стартует после фактического merge W9, с учётом squash; stacked branch исключена.
- Отсутствие policy_version закреплено как открытый gate persisted connectors.
- Конкретные примеры старого review имеют ожидаемый результат и точки проверки.
- Каждый агент получает входные условия, scope файлов, порядок коммитов,
  acceptance matrix и шаблон передачи. Реализация и публикация этим редактированием не начаты.

## 12. Итоговая сверка с методичкой: шесть обязательных пунктов

Повторный аудит 8 ноября 2026 года. Таблица подтверждает **покрытие требований
планом**, а не завершённость реализации или наличие approval. В репозитории
источник методического задания — README; отдельный внешний текст не предоставлен.

| Дословный пункт №2 | Исполнительное задание | Проверяемый итог |
|---|---|---|
| W9: «Удалить US-specific assumptions из C++.» | W9.1, W9.4 | Аудит production core и тесты других регионов/единиц/ID; отсутствие ненужного refactor |
| W9: «Router принимает arbitrary graph/data pack.» | W9.3, W9.4, W9-B | Новый валидный pack в registry → catalog → roads → native route → REST; eager/lazy paths; нет whitelist в алгоритмах |
| W9: «Graph version metadata.» | W9.2, W9-C | Owned immutable metadata view; snapshot/native/response согласованы, чужая память не удерживается |
| W10: «EU OSM graph.» | W10.1–W10.4, W10-A/D2 | Реальная topology, provenance, повторяемая сборка и фактическая доставка graph в выбранный runtime |
| W10: «Rotterdam/Ruhr/Frankfurt route correctness.» | W10.5, W10-B | Плечи Rotterdam–Ruhr и Ruhr–Frankfurt; независимая проверка рёбер/длины/направления/геометрии, включая запреты на контрольных путях |
| W10: «Performance smoke.» | W10.7, W10-E | Release измерения полного коридора с окружением и проверкой ответа; отдельный быстрый CI smoke |

Общие условия проверены отдельно:

- **W9 DoD:** отсутствие FAF-specific column names в routing core. Изменение
  FreightProvider/Eurostat abstraction не назначается участнику №2.
- **W10 checkpoint:** используются существующие frontend/API/router/core schema.
  Additive endpoint коллеги #31 сохраняется; наш routing не создаёт новый REST API.
- **MVP freeze:** default dev-mini/Houston и clean Compose остаются работоспособными;
  обязательные EU данные не навязываются default deployment.
- **Границы ownership:** selector/EU charts/ETL/ML/DB schema остаются у №1/№3;
  в наших ветках только необходимая routing-интеграция с тестом её необходимости.
- **Git:** две отдельные feature-ветки/PR, W10 после принятой W9, никакого прямого
  push/merge в main. Проверки конфликтов повторяются для фактического финального diff.
- **Review и CI:** нужные владельцы границ проверяют PR; восемь текущих jobs и все
  добавленные обязательные checks должны пройти на конечном SHA.

Решения исполнителя, которые **не являются дополнительными пунктами методички**:
точные имена новых test files, Graph metadata accessors, название fallback risk
version, выбор Duisburg как Ruhr endpoint, способ получения OSM, расположение
manifest и внутреннее разбиение коммитов. Они могут быть уточнены по действующему
контракту и источникам; изменение записывается с причиной и сохраняет критерии выше.
Полный HGV/turn-restriction routing engine, одновременный multi-version registry,
переписывание cache и Scenario Simulator не добавляются к W9/W10 автоматически.

Дополнительно исправлены пробелы предыдущей редакции:

1. Native metadata проверяются и при lazy load, сохраняя startup без pybind.
2. EU graph paths должны реально существовать в Docker/mounted runtime;
   отсутствие optional graph не ломает default MVP, а повреждённый включённый
   graph не заменяется молча sample/US данными.
3. CI sample и полный corridor имеют разные graph/release identity.
4. EU routing view не отображает unscoped US overlays; проверяется production
   config и browser lifecycle, а не только HTTP-ответ.
5. Source label соответствует реальному OSM поставщику, не зашитому Overpass.
6. Локальный PowerShell-шаблон прекращает выполнение при ненулевом exit code,
   CTest без обнаруженных тестов считается ошибкой; использованный native module
   должен происходить из выбранной сборки.

Открытые внешние зависимости остаются явными: persisted connector policy_version,
финальные DB review fixes #30, доступность закреплённых real-source bytes и
совместная EU интеграция. Ни одна из них не считается закрытой самим этим планом.
