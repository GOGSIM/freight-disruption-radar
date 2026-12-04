# Freight Disruption Radar

Мониторинг грузопотоков, дорожной сети и природных угроз с картой, аналитикой и маршрутизацией через C++20. **Все 16 недель проекта завершены.** Доступны демонстрационный `dev-mini`, реальный OSM-граф Хьюстона, европейский дорожный коридор, Scenario Simulator и объяснения ML-риска для `dev-mini`.

**Запуск одной командой:** `docker compose up -d --build` → [открыть приложение](http://localhost:8080/).

**W17, backend Д2:** добавлены search/resolve/capabilities. Photon выключен по умолчанию. Координатные запросы, включая старые формы, требуют явной `ROUTING_ENDPOINT_POLICIES_JSON`; без неё API возвращает `endpoint_policy_unavailable`. Утверждённых порогов по умолчанию нет, ID-only маршруты доступны. Настройка, тестовый synthetic пример и открытые условия приёмки — в [руководстве API](docs/api/geocoding.md).

**W17, proxy Д3 — integration candidate:** Compose/frontend image используют `/api/v1` на frontend origin; `/health/live` и `/health/ready` также проходят через nginx. Frontend может стартовать до API: его static healthcheck не означает готовность backend. Общий normalizer используется сборкой и API consumers, включая Scenario Workspace; relative base, trailing slash и explicit HTTP(S) dev override поддерживаются. Пустой/неверный base отклоняется без cloud fallback. Shared frontend changes требуют review №1/№2; совместная приёмка команды остаётся отдельным условием. Для отдельной разработки допустим `VITE_API_URL=http://localhost:8000/api/v1`.

`Python >=3.11,<3.14` · `C++20` · `FastAPI` · `PostgreSQL/PostGIS` · `MapLibre GL` · `Node.js 24`

## Быстрый запуск

### 1. Поднимите проект

Нужен **Docker с Compose v2** (например, запущенный Docker Desktop). Из корня клона репозитория выполните:

```powershell
docker compose up -d --build
```

Compose сам поднимет PostGIS, применит миграции, загрузит демонстрационный `dev-mini`, подготовит EU road graph и запустит API и frontend. Python, Node.js и C++ на хосте для этого варианта не нужны. Первая сборка требует интернета для загрузки образов и зависимостей.

### 2. Откройте приложение

После готовности контейнеров откройте **[http://localhost:8080/](http://localhost:8080/)** — карта, грузы, природные угрозы и сравнение кратчайшего и безопасного маршрутов на синтетическом `dev-mini`.

| Адрес | Что открывается |
|---|---|
| [Главная](http://localhost:8080/) | MVP на `dev-mini` |
| [Scenario Simulator](http://localhost:8080/scenario-workspace.html) | блокировка рёбер, сохранение сценария и сравнение с baseline |
| [Карта Хьюстона](http://localhost:8080/data-packs.html?pack=osm-houston-downtown) | реальный OSM-граф центра города |
| [EU-карта](http://localhost:8080/map.html?data_pack=eu-nl-de-be-2024) | дорожный коридор и кратчайший маршрут |
| [Swagger UI](http://localhost:8000/docs) | интерактивная документация API |
| [Readiness через frontend](http://localhost:8080/health/ready) | готовность API и БД; static frontend health проверяется отдельно |

### 3. Проверьте запуск

```powershell
docker compose ps
Invoke-RestMethod http://localhost:8080/health/ready
```

Ожидается `ok: true` в ответе readiness. Одноразовый контейнер `bootstrap` после успешной загрузки завершится с кодом `0` — это нормально.
Readiness проверяет обязательные зависимости API; доступность EU analytics, Photon и функций каждого набора проверяется отдельно через capabilities. HTTP 200 от static frontend не означает готовность этих функций.

Остановка с сохранением данных:

```powershell
docker compose down
```

### Полная демонстрация с EU-аналитикой

Для загрузки закреплённых GISCO/Eurostat/GDACS и автоматической проверки `dev-mini` и EU дополнительно нужны **Python 3.11–3.13 и `uv`**. Запускайте этот вариант вместо обычного Compose выше: скрипт использует отдельный проект `freight-w15-demo`, но те же порты. Если обычный Compose уже запущен, сначала остановите его через `docker compose down`.

```powershell
uv run --frozen python -m scripts.bootstrap_demo
```

Скрипт получает архив источников, проверяет SHA-256, собирает Compose, импортирует EU-аналитику и выполняет контрольные запросы. Отчёт: `data/processed/w15-rehearsal.json`, успешный результат — `status: ok`. После запуска доступна [EU-аналитика](http://localhost:8080/international.html).

Для закрытого release asset при первой загрузке нужен `GITHUB_TOKEN` с правом чтения. Если архив уже получен отдельно:

```powershell
uv run --frozen python -m scripts.bootstrap_demo --archive C:/path/to/w15-eu-sources.zip
```

Повторная проверка без пересборки и остановка полной демонстрации:

```powershell
uv run --frozen python -m scripts.bootstrap_demo --skip-build
docker compose -p freight-w15-demo down
```

При обычном `docker compose up` реальные GISCO, Eurostat и GDACS не импортируются: EU road route работает, а для EU-аналитики нужен полный bootstrap. Данные и отчёты скрипта сохраняются в игнорируемых Git каталогах. Подробнее: [источники и ETL](docs/etl/demo-sources.md), [OpenAPI](docs/api/openapi.md), [model card](docs/ml/model-card-dev-mini.md).

### Если запуск не удался

- Проверьте, что Docker запущен: `docker info` и `docker compose version`.
- Если заняты порты `5432`, `8000` или `8080`, задайте свободные `POSTGRES_PORT`, `API_PORT`, `FRONTEND_PORT` в `.env` или окружении и повторите запуск. Открывайте приложение на выбранном `FRONTEND_PORT`.
- Для диагностики обычного Compose: `docker compose logs --tail=100 bootstrap api frontend`; для полного bootstrap добавьте `-p freight-w15-demo` после `compose`.
- После изменения кода пересоберите образы и обновите страницу через `Ctrl+F5`.

## Содержание

- [Быстрый запуск](#быстрый-запуск)
- [Состояние проекта: 16 из 16 недель](#состояние-проекта)
- [Сценарии W11](#сценарии-w11)
- [Европейские данные W10](#европейские-данные-w10)
- [Локальная разработка](#локальная-разработка)
- [Архитектура и API](#архитектура-и-api)
- [Наборы данных и ETL](#наборы-данных-и-etl)
- [Frontend](#frontend)
- [Проверки](#проверки)
- [Структура репозитория](#структура-репозитория)
- [Конфигурация](#конфигурация)
- [Границы текущей версии](#границы-текущей-версии)
- [Разработка и ревью](#разработка-и-ревью)
- [Итоги 16 недель и исторический план](#итоги-16-недель-и-исторический-план)

## Состояние проекта

**Все 16 недель проекта завершены.** Реализованы US synthetic MVP, source-neutral ETL, EU OSM routing POC, EU аналитика, Scenario Simulator и ML-aware маршрутизация. У наборов данных разные уровни готовности:

| Область | Реализовано |
|---|---|
| База | Alembic/PostGIS, версионированные источники, дорожные графы, грузы, события, impacts и OD assignments; W11 добавляет неизменяемые scenarios, edge overrides и сохранённые results. Compose выполняет миграции и повторяемый bootstrap `dev-mini`. |
| ETL | FAF, road graph, NOAA/FEMA/GDACS; W9 Eurostat provider; W10 закреплённые реальные Eurostat и GDACS с проверкой provenance и загрузкой в PostgreSQL. GISCO loader регистрирует настоящие границы NL/DE. |
| Routing | Общий нативный Dijkstra/A*, pybind11, shortest и risk-aware пути для поддерживаемого US `dev-mini`; для EU опубликован статический направленный OSM-граф. W11 добавляет изолированный overlay блокировок и риска без изменения базового графа. |
| API | FastAPI `/api/v1`, OpenAPI `1.0.0`, readiness, единый формат ошибок, грузовая и hazard-аналитика, exposure, route comparison, EU read-only snapshot и Scenario API с сохранением результатов. |
| Интерфейс | Статическая сборка ES modules: MVP, карты, data packs, freight/exposure/impacts, EU-страница и локальный Scenario Simulator с baseline и сценарным маршрутом. |
| ML | Для `dev-mini` — доверенный synthetic artifact, DB-backed edge features, реестр моделей, калиброванные вероятности и объяснения факторов риска. Отдельный реальный Houston artifact пока не принят. Для EU API явно отклоняет risk inference: совместимого pre-event датасета и проверенной модели нет. |

**W10 завершена как proof of concept**, а не как готовая система оценки риска европейских перевозок. Подробности реализации: [EU API и карта](docs/planning/week-10-delivery.md), [ETL и источники](docs/planning/week-10-participant3.md), [маршрутизатор](docs/planning/week-10-participant-2.md), [совместимость ML](docs/ml/week-10-eu-compatibility.md).

**Код W11 принят в `main`** через PR #40, #41 и #43. Сценарии доступны для трёх готовых графов в локальном Compose; проверенный risk override доступен только для `dev-mini`. Подробности: [контракт API](contracts/scenario-v1.md), [часть №1](docs/planning/week-11-delivery.md), [часть №2](docs/planning/week-11-participant-2-report.md), [часть №3](docs/planning/week-11-participant3-handoff.md).

**W12–W14 завершены в `main`.** W12 добавила реестр и объяснения модели, W13 — измерения и оптимизацию, W14 — регрессионные проверки и репетицию восстановления. Подробнее: [W12 ML](docs/planning/week-12-participant3-implementation.md), [W13 performance](docs/planning/week-13-participant3-report.md), [W14 БД и карта](database/docs/week-14-regression-restore.md). Проверка качества модели на реальных исторических данных Хьюстона и решение о production-индексах остаются отдельными задачами.

**W15–W16 завершены:** подготовлены документация и запуск из чистого клона, зафиксированы БД, маршрутизатор и Backend/ML, выполнены демонстрационные прогоны и проверки восстановления. Материалы: [W15 БД и документация](database/docs/week-15-database.md), [W16 DB freeze](database/docs/week-16-freeze.md), [router freeze](docs/routing/router-freeze.md), [Backend/ML freeze](docs/release/backend-freeze.md), [отчёт W16](docs/planning/week-16-participant3-report.md).

Завершение учебного плана не означает публикацию релиза: по текущему [релизному отчёту](docs/planning/week-16-participant3-report.md) тег и prerelease ещё не опубликованы, GitHub Actions отключены. Условия публикации перечислены в [release checklist](docs/release/week16-checklist.md).

## Сценарии W11

Откройте <http://localhost:8080/scenario-workspace.html>. Выберите набор и начальную/конечную точки, загрузите baseline, отметьте направленное ребро на карте или укажите его ID, задайте блокировку и нажмите **Save copy and calculate**. Интерфейс сохраняет неизменяемый сценарий, показывает новый маршрут рядом с baseline и ID результата. Опубликованный сценарий можно открыть по UUID; изменение создаёт новый сценарий. `scenarios.html` сохраняет черновик и preview overlay, а `scenario-simulator.html` дополнительно поддерживает выбор пересекающихся рёбер полигоном.

Эквивалентный API пример для `dev-mini`:

```powershell
$api = "http://localhost:8000/api/v1"
$selected = Invoke-RestMethod -Method Post -Uri "$api/scenarios/resolve-edges" -ContentType "application/json" -Body (@{
  data_pack = "dev-mini"; graph_version = "dev-mini-v1"; edge_ids = @("101")
} | ConvertTo-Json)
$scenario = Invoke-RestMethod -Method Post -Uri "$api/scenarios" -ContentType "application/json" -Body (@{
  name = "Закрыто ребро 101"; data_pack = $selected.data_pack
  graph_version = $selected.graph_version; network_release_id = $selected.network_release_id
  overrides = @(@{ edge_id = "101"; blocked = $true })
} | ConvertTo-Json -Depth 5)
$routeRequest = @{ data_pack = "dev-mini"; origin_node_id = "1"; destination_node_id = "6" }
$baseline = Invoke-RestMethod -Method Post -Uri "$api/routes/compare" -ContentType "application/json" -Body ($routeRequest | ConvertTo-Json)
$routeRequest.scenario_id = $scenario.id
$run = Invoke-WebRequest -Method Post -Uri "$api/routes/compare" -ContentType "application/json" -Body ($routeRequest | ConvertTo-Json)
$resultId = $run.Headers["X-Scenario-Result-ID"]
$savedResult = Invoke-RestMethod "$api/scenarios/$($scenario.id)/results/$resultId"
$baseline.shortest.edge_ids
($run.Content | ConvertFrom-Json).shortest.edge_ids
$savedResult.status
```

`POST /api/v1/routes/compare` без `scenario_id` сохраняет поведение W10. Сценарный запуск создаёт новый результат и возвращает его ID в `X-Scenario-Result-ID`. Блокировка работает на `dev-mini`, Houston и EU; если путь уничтожен, API возвращает `404` и сохраняет `unreachable`. Manual risk override (`0…1`) требует проверенный `risk_context` и поддерживается только для `dev-mini`; EU ML и safest по-прежнему недоступны. ID EU ребра обозначает конкретный направленный router transition, а не закрытие всего физического участка дороги.

Запись сценариев по умолчанию выключена в приложении. Только локальный Compose явно задаёт `APP_ENV=development` и `SCENARIO_WRITE_ENABLED=1`, ограничивает browser Origins и публикует API/frontend на `127.0.0.1`. Публичное развёртывание не включает запись без авторизации. Сценарии и результаты требуют мигрированной PostGIS; `/docs`, [Scenario API contract](contracts/scenario-v1.md) и [OpenAPI](contracts/openapi-v1.json) описывают полный ввод и ответы.

## Европейские данные W10

Набор `eu-nl-de-be-2024` разделяет четыре выпуска: дорожный OSM-граф, GISCO границы, Eurostat грузопотоки и GDACS события имеют собственный provenance. W15 bootstrap загружает три реальных источника автоматически после проверки архива. Ниже сохранены команды для ручной проверки ETL из корня репозитория в PowerShell с установленными Python-зависимостями:

```powershell
uv sync --all-extras
$databaseUrl = uv run python -c "from backend.app.settings import configured_database_url; print(configured_database_url())"
uv run python -m scripts.fetch_week10_sources all
```

`fetch_week10_sources` сохраняет Eurostat и GDACS в игнорируемом `data/raw/week-10-eu/` и сверяет SHA-256 и размер с manifest. Если upstream изменился, нужен сохранённый исходный файл либо новый проверенный release. Границы GISCO загрузите отдельно; их URL и контрольная сумма закреплены в `contracts/data-packs/eu-nl-de-be-2024/boundaries.json`:

```powershell
New-Item -ItemType Directory -Force data/raw/week-10-eu | Out-Null
Invoke-WebRequest -Uri "https://gisco-services.ec.europa.eu/distribution/v2/countries/geojson/CNTR_RG_20M_2024_4326.geojson" -OutFile data/raw/week-10-eu/countries-2024.geojson
```

Затем загрузите границы и подготовьте freight release:

```powershell
uv run python -m scripts.load_eu_boundaries --input data/raw/week-10-eu/countries-2024.geojson --database-url $databaseUrl
uv run python -m etl.cli ingest eurostat --manifest data/packs/eu-nl-de-be-2024/manifest.yaml --input data/raw/week-10-eu/eurostat-road-go-cta-gtt-2024-gt01-gt04.json --database-url $databaseUrl --prepare-only
```

Первая команда печатает `zone_release_id`. Сохраните выведенное число в `$zoneReleaseId` и выполните:

```powershell
$zoneReleaseId = 123  # замените на выведенный zone_release_id
uv run python -m etl.cli ingest eurostat --manifest data/packs/eu-nl-de-be-2024/manifest.yaml --input data/raw/week-10-eu/eurostat-road-go-cta-gtt-2024-gt01-gt04.json --database-url $databaseUrl --zone-release-id $zoneReleaseId
uv run python -m etl.cli ingest gdacs-geojson --manifest data/packs/eu-nl-de-be-2024/gdacs-manifest.yaml --input data/raw/week-10-eu/gdacs-floods-2024-jul09-jul24.json --database-url $databaseUrl
```

Если исходные данные или release не совпадают, загрузка завершается ошибкой; `GET /api/v1/international` не подменяет результат демонстрационными числами. Закреплённый срез Eurostat: `2024`, `c_load=NL`, `c_unload=DE`, `geo=BE`, `tra_type=TOTAL`, `GT01/GT04`, `THS_T`. Он содержит **44 000 тонн перевозок бельгийских операторов**, а не весь поток NL→DE. Источник не содержит денежной оценки, поэтому `monetary_value` остаётся `null`. Три выбранных события GDACS отображаются центроидами, а не контурами затопления. Годовой тоннаж нельзя трактовать как потери от события или pre-event ML-признак.

Полный EU граф уже включён в репозиторий как нормализованный архив и собирается Compose офлайн. Для отдельного локального API:

```powershell
uv run python -m scripts.materialize_eu_graph --output data/processed/eu-routing-v2
$env:ROUTING_EU_GRAPH_MANIFEST = "$(Get-Location)/data/processed/eu-routing-v2/manifest.yaml"
$env:ROUTING_GEOMETRY_SOURCE = "auto"
uv run uvicorn backend.app.main:app --port 8000
```

Подробности графа, ограничений движения и воспроизведения — в [документации release](data/packs/eu-nl-de-be-2024/routing/README.md); [performance smoke](docs/benchmarks/week-10-eu-router.md) измерен на полном коридоре. Без `ROUTING_EU_GRAPH_MANIFEST` отдельный API не регистрирует EU граф; Compose задаёт его автоматически.

## Локальная разработка

| Инструмент | Версия |
|---|---|
| Python | `>=3.11,<3.14` |
| uv | актуальная стабильная |
| Node.js | `>=24,<25` |
| CMake | `>=3.25` |
| Компилятор C++ | C++20: MSVC, Clang или GCC |
| Docker | Compose v2 для PostGIS и полной сборки |

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Remove-Item Env:DATABASE_URL, Env:ALEMBIC_DATABASE_URL -ErrorAction SilentlyContinue
uv sync --all-extras
docker compose up -d db
uv run alembic upgrade head
uv run python -m etl.cli doctor
```

Если локальный `5432` занят, задайте `POSTGRES_PORT` в `.env` и тот же порт в `DATABASE_URL`. Переменные окружения текущего PowerShell перекрывают `.env`. Для загрузки Houston snapshot в PostGIS:

```powershell
$databaseUrl = uv run python -c "from backend.app.settings import configured_database_url; print(configured_database_url())"
uv run python -m etl.cli ingest road-graph --manifest data/sample/osm-houston-downtown/manifest.yaml --database-url $databaseUrl
```

Сборка C++ и pybind11 в Windows PowerShell:

```powershell
$pybind11Dir = uv run python -m pybind11 --cmakedir
cmake -S cpp-router -B build/cpp-router -Dpybind11_DIR="$pybind11Dir" -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON
cmake --build build/cpp-router --config Release --parallel
$env:PYTHONPATH = "$(Resolve-Path build/cpp-router/Release);$env:PYTHONPATH"
uv run uvicorn backend.app.main:app --reload --port 8000
```

На macOS/Linux путь CMake для pybind11 можно получить той же командой `uv run python -m pybind11 --cmakedir`; в `PYTHONPATH` укажите `build/cpp-router`. Для frontend:

```powershell
Set-Location frontend
npm ci
$env:VITE_API_URL = "http://localhost:8000/api/v1"
$env:VITE_MAP_MODE = "api"
npm run build
Set-Location ..
uv run python scripts/serve_frontend.py
```

Локальная статическая сборка открывается на <http://localhost:5173/>. `npm run dev` сейчас placeholder. Локальный сервер проекта корректно отдаёт `.mjs` как JavaScript-модуль.

## Архитектура и API

W16 участника №2: [router freeze](docs/routing/router-freeze.md),
[финальный benchmark](docs/benchmarks/week-16-router.md) и
[протокол shortest/safest/scenario](docs/routing/release-rehearsal.md).
Статус интеграций и две проверки — в [отчёте](docs/planning/week-16-participant-2-report.md).

PostgreSQL/PostGIS хранит загруженные версии источников и неизменяемые сценарии, Python валидирует данные и обслуживает API, C++ выполняет поиск по направленному графу. EU граф компилирует статические ограничения поворотов в состояния, сохраняя один общий нативный движок. Сценарный запрос передаёт нативному движку собственный overlay; общие adjacency и результаты других запросов не меняются. Python не рассчитывает альтернативный кратчайший путь. ETL и обучение модели не выполняются в web request.

```mermaid
flowchart LR
  S["FAF · Eurostat · OSM · GISCO · NOAA/FEMA/GDACS"] --> E["ETL + проверенные manifests"]
  E --> DB[(PostgreSQL/PostGIS)]
  P["Версионированные graph snapshots"] --> API["FastAPI /api/v1"]
  DB --> API
  API --> PY[pybind11]
  PY --> CPP["C++ Dijkstra / A*"]
  CPP --> API
  API --> UI["MVP · карты · аналитика · EU · сценарии"]
```

Геометрии API используют WGS84 (`EPSG:4326`); ID рёбер передаются строками для точности `bigint` в JavaScript. Схема БД меняется через Alembic; `database/ddl` — справочный слой. Контракты графа описаны в `contracts/graph-snapshot-v0.md` и `contracts/graph-loader-v0.md`.

Документация маршрутизатора W15: [архитектура C++](docs/routing/cpp-architecture.md),
[Dijkstra/A*/risk-aware](docs/routing/algorithms.md), [benchmark и raw samples](docs/benchmarks/week-15-router.md),
[Scenario UX и репетиция](docs/routing/scenario-rehearsal.md). Сборка native-модуля:
[cpp-router](cpp-router/README.md). Статус приёмки и открытые командные условия:
[отчёт №2](docs/planning/week-15-participant-2-report.md).

| Метод | Путь | Назначение |
|---|---|---|
| `GET` | `/health/live`, `/health/ready` | состояние процесса и готовность БД/API |
| `GET` | `/api/v1/db/status`, `/api/v1/data-packs`, `/api/v1/regions` | диагностика и каталог |
| `GET` | `/api/v1/freight/summary`, `/api/v1/hazards`, `/api/v1/hazards/{id}` | грузы и события |
| `GET` | `/api/v1/hazards/{id}/exposure`, `/api/v1/exposure/options`, `/api/v1/exposure`, `/api/v1/impacts` | воздействия и подверженность |
| `GET` | `/api/v1/roads?data_pack=...` | геометрия дорожного графа |
| `POST` | `/api/v1/routes/compare` | кратчайший маршрут и, где поддерживается, сравнение с риском |
| `POST` | `/api/v1/scenarios/resolve-edges`, `/api/v1/scenarios` | выбор ID рёбер по клику/полигону и сохранение сценария |
| `GET` | `/api/v1/scenarios/{id}`, `/api/v1/scenarios/{id}/results/{result_id}` | чтение неизменяемого сценария и результата запуска |
| `GET` | `/api/v1/risk/prediction`; `POST` `/api/v1/risk/predict` | risk API; EU inference возвращает `503` |
| `GET` | `/api/v1/international`, `/api/v1/mvp` | согласованные снимки EU и MVP |
| `GET/PUT` | `/api/v1/demo-state` | demo state; запись требует `DATABASE_URL` и `X-Admin-Token` |

Маршрут принимает ID узла или WGS84-координату для каждой стороны:

```json
{
  "data_pack": "dev-mini",
  "origin": {"lat": 29.7501, "lon": -95.3745},
  "destination_node_id": "6"
}
```

Нельзя одновременно передать ID и координату одной стороны. Для EU `risk_context` отклоняется явно; обычный shortest route и блокировка directed edge доступны. Полные схемы и ответы — в `/docs` и OpenAPI snapshot.

## Наборы данных и ETL

| Набор | Содержание | Статус |
|---|---|---|
| `dev-mini` | синтетические грузы, угрозы и небольшой граф | воспроизводимый MVP и тестовый ML/risk-aware маршрут |
| `osm-houston-downtown` | реальная OSM-топология центра Хьюстона | routing E2E, отдельно от synthetic аналитики |
| `eu-nl-de-be-2024` | закреплённый OSM major-road коридор, Eurostat/GDACS/GISCO releases | EU shortest готов в Compose; EU аналитика после импорта; EU ML недоступен |
| `eurostat-cross-trade-v0` | учебный JSON-stat fixture | проверка provider, без графа |

CLI: `uv run python -m etl.cli ...`. Примеры:

```powershell
uv run python -m etl.cli validate-manifest data/sample/dev-mini/manifest.yaml
uv run python -m etl.cli ingest faf --manifest data/sample/dev-mini/manifest.yaml --summary-json data/processed/freight-summary.json --eda-json data/processed/faf-eda.json
uv run python -m etl.cli ingest hazards --manifest data/sample/dev-mini/manifest.yaml --hazards-json data/processed/hazards.json
uv run python -m etl.cli ingest road-graph --manifest data/sample/osm-houston-downtown/manifest.yaml --snapshot-json data/processed/osm-houston-snapshot.json
uv run python -m etl.cli ingest eurostat --manifest data/sample/eurostat-cross-trade-v0/manifest.yaml --input data/sample/eurostat-cross-trade-v0/observations.json --report-json data/processed/eurostat-report.json
```

Manifests фиксируют версию, источник, пространственный и временной охват и контрольные суммы. Реальный Eurostat ETL использует закреплённый локальный JSON-stat, не меняющийся сетевой ответ во время ingest. Raw inputs и processed exports не коммитятся. Дорожные данные © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL](https://opendatacommons.org/licenses/odbl/).

## Frontend

Frontend — тестируемые ES modules и статическая Node-сборка, без React/Vite dev server. Страницы: `index.html` (MVP), `data-packs.html`, `map.html`, `international.html`, `analytics.html`, `exposure.html`, `impacts.html`, `scenarios.html`, `scenario-workspace.html`, `scenario-simulator.html`. `scenario-workspace.html` — основной W11 интерфейс с baseline, сохранением и повторным открытием сценария; `scenarios.html` остаётся черновиком и preview. Карты используют MapLibre на локальном фоне без внешних географических тайлов. `dev-mini` показывает учебную схему; EU экран после импорта показывает настоящие полигоны NL/DE. Слои и показатели очищаются при ошибке или смене среза, чтобы не оставлять старые данные на экране.

## Проверки

```powershell
uv run pytest -q
cmake --build build/cpp-router --config Release --parallel
ctest --test-dir build/cpp-router -C Release --output-on-failure
Set-Location frontend
npm run typecheck
npm test
npm run build
Set-Location ..
```

DB integration tests требуют PostGIS и применённых миграций. GitHub Actions отдельно проверяет Python/ETL/ML, C++/pybind11, frontend, OpenAPI, миграции, DB bootstrap и Compose. W11 тесты проверяют дубли, версии графа, сохранённые результаты, блокировки, недостижимость и изоляцию параллельных запросов; команды и оговорки приведены в [отчёте №2](docs/planning/week-11-participant-2-report.md) и [handoff №3](docs/planning/week-11-participant3-handoff.md). W14 добавляет регрессии фактической схемы Alembic и состояний карты; репетиция восстановления описана в [отчёте W14](database/docs/week-14-regression-restore.md). EU контрольные маршруты и методика performance smoke описаны в `docs/benchmarks/week-10-eu-router.md`; время из локального benchmark не является SLA.

## Структура репозитория

```text
backend/       FastAPI, API contracts, DB repositories, routing adapter
cpp-router/    C++20 граф, поиск путей и pybind11
etl/           manifests, providers, CLI, DB sinks
ml/            features, training, inference, synthetic artifact
frontend/      страницы, MapLibre, сборка и Node tests
migrations/    исполняемая история схемы Alembic
database/      DDL reference, SQL, документация домена
contracts/     примеры, OpenAPI и границы модулей
data/sample/   dev-mini, Houston и маленькие тестовые fixtures
data/packs/    закреплённые реальные EU manifests и дорожный release
docs/          ADR, планы, benchmark и ML audit
scripts/       bootstrap, источники, проверки и утилиты
```

## Конфигурация

Создайте `.env` из `.env.example`; секреты и локальные файлы не коммитятся. Compose задаёт собственные `DATABASE_URL`, `RISK_FEATURE_SOURCE=postgres`, `ROUTING_GEOMETRY_SOURCE=file` и путь к материализованному EU manifest.

| Переменная | Назначение |
|---|---|
| `POSTGRES_PORT`, `API_PORT`, `FRONTEND_PORT` | локальные host-порты Compose: 5432, 8000 и 8080 |
| `DATABASE_URL`, `ALEMBIC_DATABASE_URL` | подключение API/ETL и миграций к PostGIS |
| `APP_ENV`, `SCENARIO_WRITE_ENABLED`, `SCENARIO_ALLOWED_ORIGINS` | локальный режим записи сценариев; в Compose `development`, `1` и локальный frontend Origin |
| `ADMIN_TOKEN` | запись `PUT /api/v1/demo-state` |
| `ROUTING_GEOMETRY_SOURCE` | `auto`, `file` или `postgis`; `auto` следует manifest набора |
| `ROUTING_EU_GRAPH_MANIFEST` | путь к материализованному EU дорожному графу для отдельного API |
| `RISK_FEATURE_SOURCE`, `RISK_ARTIFACT_DIR`, `RISK_MODEL_VERSION` | источник признаков и доверенный model artifact |
| `VITE_API_URL`, `VITE_MAP_MODE`, `VITE_ROUTE_RISK_LAMBDA` | API и настройки статической сборки |

Остальные примеры переменных и значения для локальной среды — в `.env.example`. Compose и самостоятельная сборка задают `/api/v1` по умолчанию; host `API_PORT` не входит в browser URL. Явный `VITE_API_URL` в окружении или личном `.env` сохраняется как dev override. Для отдельного static server без proxy задайте абсолютный HTTP(S) URL с `/api/v1`; неверные настройки завершают сборку ошибкой. Наличие `DATABASE_URL` само по себе не переводит файловый дорожный graph на PostGIS.

### Изолированная проверка W17 origin

Нужны Git objects [PR #69](https://github.com/GOGSIM/freight-disruption-radar/pull/69), Python 3.11 с frozen extras и запущенный Docker. Из отдельного checkout без личного `.env`:

```powershell
git fetch origin refs/pull/69/head
uv sync --frozen --all-extras
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase unit
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase config
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase wire
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase native
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase degraded
```

Verifier использует отдельный `fdr-w17-p3-d3` project, loopback ports `18083/18003/15433`, собственные image tags и `--env-file .env.example`. Порты/project можно задать CLI options. Чужой project/volume не переиспользуется. Policy `w17-p1-test-bbox-v1` загружается из закреплённого SHA №1 только в тестовый API; defaults остаются `[]`. Это подтверждённое №3 изолированное испытание, не production activation или согласование №2.

Если прежний тестовый stack ещё работает, для новой версии выберите свободный suffix и порты, например `--project fdr-w17-p3-d3-d4 --frontend-port 18084 --api-port 18004 --postgres-port 15434`, и передавайте их всем phases. Для отдельного wire project используйте другие порты. Ownership label разрешает работу только с нашим project, но не доказывает совпадение его image с текущим commit: сначала выполните `config`, затем `native`. Не выдавайте старый контейнер за новую сборку и не удаляйте прежний volume.

Phases имеют отдельные результаты: `wire` — nginx с fixture upstream/MockTransport; `native` — HTTP через frontend с настоящими C++/PostGIS; `live` — отдельный ручной opt-in Photon с явным выбором candidates. `config` проверяет Node 24, все generated configs, relative/absolute/trailing-slash bases, invalid config и Scenario consumer. Fixture success, skipped и timeout не считаются live evidence. `--phase stop` останавливает только эти тестовые проекты, сохраняя volumes.

Для адресной матрицы v2 используйте `--phase houston`: это HTTP/C++ replay записанных candidates Д4 без публичного поиска. Четыре положительных примера включают YMCA → Co-Cathedral; прежний YMCA → Smith Tunnel Entrance сохранён отдельно как отрицательная регрессия (resolve 200, route 404 в обе стороны). Для свежей проверки только новой пары: `--phase live --live-case hou-ymca-cathedral` с теми же project/ports/full `--p1-ref`, что у `config`. Два поиска, явный выбор, максимум 10 минут, остановка при provider error; Photon затем выключается. Подробности и границы evidence — в [address smoke matrix v2](docs/api/geocoding.md#address-smoke-matrix-v2). Исторический failed gate Д4 не переписан; review №1/№2 этим не подтверждается.

Для ручного интерактивного запуска используйте отдельную фазу `interactive`. Она оставляет сайт работающим с явно выбранным provider mode; в отличие от ограниченного `live`, успешный запуск не выключает Photon автоматически. Без `--geocoding-provider` выбран `off`: Demo catalog доступен, поиск реальных адресов выключен. Для Houston/EU нужен явный `photon`; настроенный provider до первого реального запроса остаётся `unknown / provider_not_probed`, это не подтверждение доступности публичного сервиса.

```powershell
$interactive = @('--project', 'fdr-w17-p3-d3-interactive',
  '--frontend-port', '18095', '--api-port', '18015', '--postgres-port', '15445',
  '--p1-ref', '0eec2ef7af3ee6c25af63f333780a86fc8c0d65f')
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase config @interactive
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase interactive --geocoding-provider photon @interactive
# Открыть http://127.0.0.1:18095/; отдельно проверить capabilities/search через этот origin.
# Выключить реальные поиски, сохранив сайт:
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase interactive --geocoding-provider off @interactive
# Остановить только этот тестовый project, сохранив volume:
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase stop @interactive
```

При необходимости предварительно получите Git objects указанного head #69. Выбирайте свободные ports/project; параметры передаются всем фазам. Запуск печатает origin, provider mode, фактические geocoding capabilities и shutdown arguments, проверяет graph/release/test-policy identity, но не выполняет публичный поиск. Ошибка запуска с выбранным Photon возвращает provider в off. Production defaults и личный `.env` не изменяются. Сохраняются timeout 5 с, ограничение 1 запрос/с и отсутствие автоматических retries; адрес и candidate выбираются явно. `--geocoding-provider` допустим только для `interactive`, чтобы не менять cleanup ограниченного `live`.

Фаза использует уже собранные images: сначала `config` на нужном checkout. Наш backend PR сам по себе не содержит новый shell #71; для UI-проверки запускайте `config` и `interactive` из проверенной совместной сборки. Не подменяйте её ранее собранным frontend image.

Короткая проверка capabilities не подтверждает конкретный аналитический snapshot. EU `analytics=unknown / eu_releases_not_verified` может сосуществовать с успешным `/api/v1/international`: UI должен отдельно показывать результат загрузки выбранной выборки. `geocoder_not_configured` означает выключенный поиск, `eu_ml_not_validated` — отсутствие принятой EU ML-модели, не сломанную shortest-маршрутизацию. [Точные правила статусов и привязки](docs/api/geocoding.md#capabilities-and-errors).

`native` также проверяет отказ координат с доверенным demo ML context без новых scenario/result/prediction записей, реальные DB constraints и MVP regression, затем installed DB catalog через read-only W16 checker. `degraded` отдельно читает ранее сохранённые success/unreachable results при отсутствии модели/native: содержимое и publication counts должны сохраниться. При недоступной БД или выключенном Scenario API ожидается 503. Проверки с перезапуском API выполняйте последовательно, без параллельных browser writes; штатный API восстанавливается в `finally`.

Demo — только 6 учебных узлов/12 направленных рёбер поверх географической подложки. Snap измеряет расстояние до допустимого endpoint, не до любой улицы OSM или точки нарисованного отрезка. Точки `29.769131994115043,-95.38543786668535` и `29.755447257775813,-95.36125785612407` находятся внутри bbox, но дальше допустимых узлов на 533.67/617.76 м при тестовом лимите 500 м: правильный результат — HTTP422 с исходными coordinates, nearest endpoint и расстоянием в resolution. `native` проверяет обе стороны через resolve, baseline/scenario compare и diagnostics без публикаций. Порог не увеличивается ради pass. Для валидного учебного примера выберите terminal A → terminal B из Demo catalog (`29.75,-95.4 →29.75,-95.34`).

W14/MVP SQL fixtures выполняются в отдельной `w17_origin_constraints` database внутри нашего PostGIS project после тех же миграций. Её ownership проверяется по database comment; существующая чужая БД с таким именем отклоняется. Это отделяет fixture-generated IDs от закреплённых IDs bootstrapped приложения, не пересчитывает sequences и не меняет production loader. В основной БД остаются настоящие API/native/scenario/ML проверки и live catalog check. Проверка fixtures не является проверкой повторного bootstrap или restore: это отдельные условия финальной репетиции.

Повторное использование существующего `dev-mini-freight` source при bootstrap не расходует новый identity: сначала обновляется существующая metadata row, а INSERT остаётся для первого создания. Это предотвращает столкновение повторных seed-вызовов с закреплёнными source IDs графа, не сбрасывает sequences и не перенумеровывает сохранённые данные. Адресная DB regression проверяет два повторных seed-вызова и неизменность source identity/sequence; полный clean/repeat/restore rehearsal остаётся отдельной проверкой.

Ссылка legacy Scenario Workspace хранит scenario/request и при reload выполняет новый расчёт. Исторический `GET /api/v1/scenarios/{id}/results/{result_id}` читает конкретный сохранённый result без inference/native/write. Это разные операции; успешная legacy-проверка не подтверждает приёмку нового общего shell. Для нового shell сохраняется требование W17 не публиковать result незаметно при восстановлении URL.

Исторический verifier №1 выполняется на точных canonical blobs в temporary directory. Source drift Д2 и CRLF показываются отдельно; исходные hashes/measurements не переписываются. Nginx access log содержит path/status/request ID без query; request-scoped raw error log выключен. Backend 4xx/5xx проходят без изменения, собственные ошибки gateway имеют JSON 502/504 с `details.source=gateway`.

### Чистый запуск, повтор и восстановление W17

Проверяйте точный опубликованный commit в новом checkout без личного `.env`, старых
venv/node_modules/build/model artifacts. Сначала проверьте `docker compose ls`,
containers/volumes и свободные loopback ports. Для нового испытания нужны новые project
и volumes; существующие пользовательские стеки не останавливайте и не удаляйте.
Обычный Compose проверяет synthetic MVP и routing; полный EU import выполняется отдельно.

В отдельном процессе очистите унаследованные DATABASE/ALEMBIC/POSTGRES/PG/RISK/MODEL/
ROUTING/SCENARIO/GEOCODING/VITE/COMPOSE settings. Для полного bootstrap явно задайте
тестовую policy: его EU smoke отправляет coordinates, а production default `[]`
намеренно возвращает `endpoint_policy_unavailable`. Например, после получения Git
objects PR #69:

```powershell
Get-ChildItem Env: | Where-Object {
  $_.Name -match '^(DATABASE_|ALEMBIC_|POSTGRES_|PG|RISK_|MODEL_|ROUTING_|SCENARIO_|GEOCODING_|VITE_|COMPOSE_)' -or
  $_.Name -in @('APP_ENV','PYTHONPATH','API_PORT','FRONTEND_PORT','API_ORIGIN','FRONTEND_ORIGIN','PYTEST_ADDOPTS','PYTEST_PLUGINS')
} | ForEach-Object { Remove-Item -LiteralPath "Env:$($_.Name)" }
$env:UV_PROJECT_ENVIRONMENT = Join-Path (Get-Location) '.venv'
$env:API_PORT = '18008'       # сначала проверьте доступность всех трёх портов
$env:FRONTEND_PORT = '18088'
$env:POSTGRES_PORT = '15438'
$env:GEOCODING_PROVIDER = 'off'
$env:VITE_API_URL = '/api/v1'
$taskPolicyRef = '6a4e75169a161bcc5d7b4640cc79d166bb85efac'
$env:ROUTING_ENDPOINT_POLICIES_JSON = (git show "${taskPolicyRef}:docs/planning/week-17-participant-1-part1/endpoint-policies.test.json") -join "`n"
$taskProject = 'freight-w17-acceptance' # новый project, без прежних containers/volumes
New-Item -ItemType Directory -Force build | Out-Null
$taskOverride = @{
  services = @{
    api = @{ image = "$taskProject-api"; labels = @{ 'io.freight-radar.w17-origin' = '1' } }
    bootstrap = @{ image = "$taskProject-api"; labels = @{ 'io.freight-radar.w17-origin' = '1' } }
    frontend = @{ image = "$taskProject-frontend"; labels = @{ 'io.freight-radar.w17-origin' = '1' } }
    db = @{ labels = @{ 'io.freight-radar.w17-origin' = '1' } }
  }
  volumes = @{ postgres_data = @{ labels = @{ 'io.freight-radar.w17-origin' = '1' } } }
}
$taskOverride | ConvertTo-Json -Depth 8 | Set-Content -Encoding utf8 build/w17-compose.json
$env:COMPOSE_FILE = @('compose.yml', 'build/w17-compose.json') -join [IO.Path]::PathSeparator
uv sync --frozen --all-extras
uv run --frozen --no-sync python -m scripts.bootstrap_demo --project $taskProject --archive C:/path/to/w15-eu-sources.zip --report data/processed/w17-first.json
uv run --frozen --no-sync python -m scripts.bootstrap_demo --project $taskProject --archive C:/path/to/w15-eu-sources.zip --skip-build --report data/processed/w17-repeat.json
```

Замените путь архива на проверенную локальную копию. Size/SHA-256 и каждый member
проверяются по manifests; свежие upstream ответы не заменяют закреплённые bytes.
Policy `w17-p1-test-bbox-v1` остаётся изолированной тестовой настройкой, а не production
активацией или подтверждением №2. Первый прогон собирает candidate; `--skip-build`
используется только для повтора. Ignored override задаёт отдельные image tags и ownership
labels для services/volume. Один project name не изолирует общий image tag. Окружение
этого отдельного процесса и override нужно сохранить для следующих Compose команд.

Запишите source SHA, tools, image IDs, фактические container dependency versions,
native/model hashes, readiness через frontend origin и OpenAPI контейнера. Сравните
исходники image с checkout. Docker pip requirements используют диапазоны, а не uv.lock;
контейнер нельзя называть frozen host environment. Package/base-image caches указываются
отдельно. Перезапустите API/frontend, прочитайте прежние success/unreachable result UUID
и сравните payload/identity и publication counts. Повторный импорт может создавать
новые тестовые scenarios, но должен сохранять source/graph releases и исходные строки.

Native/DB группы с полным EU графом выполняйте последовательно с импортом/restore.
Для освобождения памяти временно останавливайте api/frontend только своих новых
rehearsal projects, сохраняя DB и volumes. Не увеличивайте timeout ради pass и не
останавливайте пользовательские стеки.

DB checkpoint имеет два разных режима: прежний SQL fixture и read-only application.
В собственном процессе с `WEEK14_DISPOSABLE_DB=1` и явным `WEEK14_DATABASE_URL`:

```text
python -m scripts.verify_week14_routing capture /tmp/routing.json
python -m scripts.week14_db_checkpoint capture --profile application --checkpoint data/processed/w17-application-checkpoint.json
```

Routing capture запускается в API container с его model/native environment и создаёт
настоящие HTTP/native результаты. Перед окончательным DB capture остановите все записи;
checkpoint должен включать эти результаты. Routing verifier использует localhost:8000;
для gateway-проверки Python wrapper может установить его модульную `API='http://frontend'`.
Затем создайте `pg_dump -Fc -f ...` внутри DB container, перенесите dump через `docker cp`
и запишите SHA-256. Создайте отдельную пустую target DB через template0 и выполните
`pg_restore --exit-on-error --no-owner --no-privileges`. До сравнения не запускайте на
target migrations/bootstrap/seed. Переключив URL на target, выполните application
checkpoint `verify`, live `scripts.verify_week16_db`, затем поднимите API из тех же
image IDs без bootstrap и выполните routing `verify` и исторические GET.

Профиль application запрещает seed и требует непустые scenario/result/prediction данные.
Он сравнивает rows/materialized views/sequences/definitions в meta/core/analytics/ml
и Alembic revision; W16 дополнительно проверяет установленный catalog. App schema,
owners/ACL/server roles/configuration не входят в эту сверку. Native/model находятся
в image, а не в DB dump. SQL fixtures проходят свой отдельный source/target протокол;
их result не является HTTP/native evidence. DB regression tests запускаются **после**
snapshot equality и в fixture DB. Второй человек и совместная UI/map приёмка остаются
отдельными gates; собственный повтор не считается независимым запуском.

## Границы текущей версии

- EU граф — статический major-road motorcar POC. Он не проверяет все ограничения грузовиков по массе, высоте, товару или времени; контрольный путь Rotterdam–Ruhr–Frankfurt не доказывает фактический маршрут конкретного груза.
- Country-level Eurostat OD cells не дают привязки 44 000 тонн к дорожным рёбрам. EU connector/OD assignment и расчёт воздействия на дороги не заявлены как готовые.
- GDACS search geometry — центроид события, не footprint наводнения. Пересечение с дорогами и EU impact не вычисляются автоматически.
- Существующая US synthetic ML-модель не валидирована для EU. `risk_context` и `/risk/predict` для EU недоступны; годовые данные 2024 года не являются доказуемо известными до события июля 2024 года.
- Ручной Compose обеспечивает synthetic MVP и EU road route; W15 bootstrap дополнительно загружает закреплённые реальные EU источники. Первый запуск требует доступного release asset или локальной копии архива.
- Сценарии доступны для локального demo без пользователей и авторизации; публичная запись выключена. Страница `scenarios.html` — черновик/preview, рабочий W11 маршрутный интерфейс — `scenario-workspace.html`.
- Сценарная блокировка EU действует на точный направленный router transition. Выбор одного перехода не моделирует физическое закрытие всей дороги; manual risk и EU ML недоступны.
- React/Vite shell остаётся возможным следующим этапом. W12 workflow для реального Houston требует внешнего проверенного набора и artifact. W14 включает репетицию восстановления в изолированной среде; восстановление production-инфраструктуры этим не подтверждается.

## Разработка и ревью

| Участник | Основная зона | Reviewer для межмодульных изменений |
|---|---|---|
| №1 — Database & Data Visualization | PostGIS, миграции, SQL, карта и аналитика | №3 для БД; №2 для frontend |
| №2 — C++ Routing & Frontend | граф, Dijkstra/A*, pybind11, routing UI | №3 для C++; №1 для frontend |
| №3 — Python Backend & ML | FastAPI, ETL, ML и Python↔C++ | №1 для DB/ETL, №2 для routing boundary |

Работа идёт через отдельные ветки и PR в `main`, с минимум одним approval другого участника, зелёным CI и закрытыми замечаниями. Основной способ merge — squash. Схема меняется новой Alembic migration; коммиты следуют Conventional Commits. Детали: [CONTRIBUTING.md](CONTRIBUTING.md). Все 16 недель выполнены. Понедельные задания ниже сохранены как **исторический план**; возможности и ограничения текущей реализации описаны выше. Фактический статус публикации релиза ведётся в [отчёте W16](docs/planning/week-16-participant3-report.md).

---

## Итоги 16 недель и исторический план

**Статус: 16 из 16 недель завершены.** Ниже сохранены исходные задания и критерии готовности. Формулировки заданий отражают план работ на соответствующую неделю.



### Week 0 — Repository Bootstrap (до учебного Week 1)

**Ориентир:** 2–4 часа на участника + один совместный созвон.

#### №1

- Утвердить DB naming conventions и ownership paths.
- Создать/проверить `database/`, `docs/er/` placeholders.
- Согласовать `dev-mini` domain fixture поля.
- Проверить `.gitattributes/.editorconfig` на Windows/macOS compatibility.
- Создать первый DB Issue и branch name.

#### №2

- Проверить C++20 compiler/CMake на своей машине.
- Утвердить C++ public types и `EdgeId` invariant.
- Создать CMake/Catch2 skeleton без бизнес-алгоритмов.
- Согласовать `GraphSnapshot` batch contract с №3.
- Создать первый Router Issue и branch name.

#### №3

- Создать `uv` workspace / `pyproject.toml` bootstrap.
- Настроить scikit-build-core/pybind11 skeleton contract.
- Поднять минимальный PostGIS в `compose.yml`.
- Создать FastAPI package skeleton без domain logic.
- Создать `contracts/examples/**` bootstrap payloads.
- Создать первый Python Issue и branch name.

#### Общий DoD

```text
clean clone works on Windows and macOS
all three can push feature branches
PostGIS starts
uv sync succeeds
CMake configure/build succeeds
npm ci/build succeeds
CI bootstrap green
```


### Сводка

| Week | Checkpoint | Статус |
|---:|---|---|
| **0** | repository bootstrap gate | Выполнено |
| 1 | contracts + skeletons | Выполнено |
| 2 | reproducible environment | Выполнено |
| 3 | real FAF data | Выполнено |
| 4 | first real OSM end-to-end route | Выполнено |
| 5 | hazards | Выполнено |
| 6 | spatial impact + ML baseline + A* | Выполнено |
| 7 | freight exposure + risk-aware route | Выполнено |
| 8 | **MVP freeze** | Выполнено |
| 9 | source-agnostic architecture | Выполнено |
| 10 | **International POC** | Выполнено |
| 11 | Scenario Simulator | Выполнено |
| 12 | **Final ML + SHAP + routing integration** | Выполнено |
| 13 | performance | Выполнено |
| 14 | regression/reproducibility | Выполнено |
| 15 | clean-clone rehearsal/documentation | Выполнено |
| 16 | **v1.0 / defense** | Выполнено |

---

<details>
<summary><strong>Week 1 — Contracts, domain model, skeletons</strong></summary>

**Ориентир:** №1 8ч / №2 8ч / №3 9ч.

### №1

- Финализировать domain entities и ER v0.
- Зафиксировать `meta/core/analytics/ml` boundaries.
- Определить поля, FK и data-quality rules для source/release/country/region/commodity.
- Создать `docs/er/er-v0.*`.
- Создать wireframe Map/Analytics.
- Создать Issue на критический route-assignment gap FAF→OSM.

**Files:** `database/`, `docs/er/`, `frontend/src/features/map/`, `frontend/src/features/analytics/`.

### №2

- Создать `cpp-router/` skeleton.
- C++20 + CMake.
- Реализовать `Node`, `Edge`, `Graph`.
- Dijkstra на toy graph A-B-C.
- Создать Catch2 smoke test.
- Сделать wireframe Route Planner.

### №3

- Создать Python workspace (`pyproject.toml`, `uv.lock`).
- FastAPI skeleton.
- `GET /health/live`.
- Provider base interfaces.
- Формализовать `high_impact_proxy` ML target.
- Создать source manifest v0.
- Создать initial OpenAPI/Pydantic mocks для frontend.

### DoD / Friday demo

```text
README + ADR skeleton
ER v0
FastAPI health
C++ toy route test green
frontend skeleton opens
contracts written before implementation
```

</details>

<details>
<summary><strong>Week 2 — Database foundation, Compose, C++ project</strong></summary>

**Ориентир:** 10ч / 10ч / 10ч.

### №1

- SQL design schemas `meta/core/analytics/ml`.
- DDL: `data_sources`, `dataset_releases`, `countries`, `regions`, `commodities`, `transport_modes`.
- Constraints и naming convention.
- Подготовить review checklist migrations.

### №2

- CMake project production structure.
- Catch2 integration.
- Adjacency-list graph.
- Tests: connected/disconnected/source=target.
- Реализованный Graph loader contract и link/runtime test для №3.

### №3

- `compose.yml` + PostGIS.
- `.env.example` + Pydantic settings.
- SQLAlchemy foundation.
- Alembic setup.
- Обернуть SQL design №1 в migrations.
- `/health/ready` проверяет DB.
- CI skeleton: Python/C++/frontend.

### DoD

```text
docker compose up db
alembic upgrade head
C++ ctest green
health ready sees DB
CI runs all three tech stacks
```

</details>

<details>
<summary><strong>Week 3 — Real FAF freight data</strong></summary>

**Ориентир:** 10ч / 10ч / 12ч.

### №1

- Design `freight_zones`, `freight_flows`, `commodity_mappings`.
- Index strategy.
- Первые freight aggregation queries.
- Frontend app layout + filters.
- Review нормализации единиц измерения.

### №2

- Зафиксировать route data contract.
- Определить требования zone→road connector.
- Подготовить public `RouteResult` contract.
- React Route Planner shell с mock response.

### №3

- FAF provider: extract/validate/normalize/load.
- Provenance + ingestion run.
- Idempotency test.
- Real-data EDA.
- Реализовать `/api/v1/freight/summary`.
- Опубликовать mock JSON по реальному API schema.

### DoD

```text
real FAF rows in DB
repeat ETL does not duplicate uncontrolled rows
frontend shows real freight summary
all three can continue independently
```

</details>

<details>
<summary><strong>Week 4 — OSM road graph + first vertical slice</strong></summary>

**Ориентир:** 12ч / 13ч / 12ч.

### №1

- Design `road_nodes`, `road_edges`, `zone_connectors`.
- GiST geometry index.
- B-tree from/to indexes.
- Geometry validity checks.
- Map road layer + route line layer.

### №2

- Dijkstra на **реальном** road graph.
- One-way handling.
- Unreachable handling.
- Route edge sequence + distance metrics.
- Route UI отображает real geometry.

### №3

- OSM provider/preprocessing.
- Import regional graph.
- pybind11 binding v0.
- FastAPI routing adapter.
- `POST /api/v1/routes/compare`, пока shortest only.
- Координата→nearest road node resolution.

### Critical DoD

```text
browser
→ FastAPI
→ pybind11
→ C++ Dijkstra
→ real OSM graph
→ route geometry
→ MapLibre
```

Toy graph больше не считается checkpoint.

</details>

<details>
<summary><strong>Week 5 — Hazards</strong></summary>

Локальная часть №1: [checklist и результаты проверки](docs/planning/week-5-checklist.md),
[DB design](database/docs/week-5-hazards.md), [карта и API-интеграция](docs/planning/week-5-hazards-map.md).
Статус командного DoD указан отдельно в checklist.

**Ориентир:** 10ч / 11ч / 11ч.

### №1

- `hazard_types`, `hazard_events`, `hazard_geometries`.
- `geometry_method` + confidence/provenance.
- GiST.
- HazardLayer + event detail card.

### №2

- Добавить risk field abstraction в routing.
- Route metrics contract.
- Route Comparison UI с mock safe route.

### №3

- NOAA ingestion.
- FEMA ingestion.
- GDACS adapter skeleton.
- `/api/v1/hazards` bbox/time/type.
- Нормализация hazard taxonomy/date/geometry.

### DoD

```text
map shows freight + roads + hazards
hazard details show source/method/confidence
```

</details>

<details>
<summary><strong>Week 6 — Spatial impacts + A* + ML baseline</strong></summary>

**Ориентир:** 12ч / 13ч / 13ч.

### №1

- `analytics.hazard_road_impacts`.
- `ST_Intersects`, `ST_DWithin` queries.
- Affected edge SQL.
- Analytics panel: number/length affected roads.

### №2

- Реализовать A*.
- Haversine/straight-line heuristic.
- Correctness: A* и Dijkstra дают одинаковый optimum.
- Benchmark harness.

### №3

- Historical feature dataset v0.
- Leakage audit v0.
- Logistic Regression baseline.
- Temporal split draft.
- `POST /api/v1/risk/predict` v0.

### DoD

```text
hazard linked to real edges
A* tests green
ML returns first real prediction
```

</details>

<details>
<summary><strong>Week 7 — OD route assignment + exposure + risk-aware routing</strong></summary>

**Ориентир:** 12ч / 13ч / 13ч.

### №1

- `od_route_assignments`, `od_route_edges`.
- Exposure SQL chain Hazard→Edge→OD Route→Freight→Commodity.
- `mv_edge_freight_load`.
- Commodity/exposure charts.

### №2

- Реализовать `distance * (1 + lambda * risk)`.
- shortest vs safe.
- route comparison frontend.
- Tests `risk_lambda_zero`, `high_risk_edge_avoided`.

### №3

- Feature pipeline v1.
- Random Forest + XGBoost experiments.
- Model comparison.
- Inference service v1.
- Преобразование model risk → edge risk overlay для router.

### DoD

```text
real ML risk changes C++ route
UI shows shortest and safe
hazard exposure shows freight/commodity impact
```

</details>

<details>
<summary><strong>Week 8 — MVP freeze</strong></summary>

Часть участника №1: [реализация, проверки и запуск](docs/planning/week-8-delivery.md).

**Ориентир:** 14ч / 14ч / 14ч.

### №1

- DB integrity audit.
- Missing FK/CHECK/indexes.
- All MVP map layers.
- Final MVP analytics screen.
- Убрать hardcoded values.

### №2

- Stabilize Router API.
- Invalid/unreachable behavior.
- Performance sanity.
- Scenario UI skeleton, без обязательной полной логики.

### №3

- End-to-end orchestration DB→ML→C++.
- Integration tests.
- Error handling.
- OpenAPI contract freeze v1.
- Docker clean-start test.

### MVP DoD

```text
docker compose up --build
→ map
→ freight
→ hazard
→ risk
→ shortest route
→ safe route
```

**После Week 8 запрещено ломать MVP ради красивого refactor без отдельного ADR/Issue.**

</details>

<details>
<summary><strong>Week 9 — Source-agnostic core</strong></summary>

**Ориентир:** 9ч / 9ч / 10ч.

### №1

- Проверить отсутствие US-specific schema assumptions.
- Region coding schemes.
- Nullable monetary value.
- Commodity mapping architecture.
- Data Pack selector UI.

### №2

- Удалить US-specific assumptions из C++.
- Router принимает arbitrary graph/data pack.
- Graph version metadata.

### №3

- `FreightProvider` abstraction.
- Refactor FAF provider через общий interface.
- Eurostat provider v0.
- `GET /api/v1/data-packs`.
- Reproducible dataset metadata.

### DoD

Core не знает FAF-specific column names.

</details>

<details>
<summary><strong>Week 10 — International POC</strong></summary>

**Ориентир:** 11ч / 12ч / 12ч.

### №1

- Eurostat→core mapping review.
- EU map layers/charts.
- Проверить корректный `NULL monetary_value`.

### №2

- EU OSM graph.
- Rotterdam/Ruhr/Frankfurt route correctness.
- Performance smoke.

### №3

- Eurostat ETL.
- NST→canonical commodity mapping.
- GDACS international ingest.
- ML feature compatibility check; не притворяться, что US model валиден для EU.

### Checkpoint

```text
same frontend
same API
same C++ router
same core schema
new provider/data pack
```

</details>

<details>
<summary><strong>Week 11 — Scenario Simulator</strong></summary>

**Ориентир:** 12ч / 13ч / 12ч.

### №1

- `scenarios`, `scenario_edge_overrides`, `scenario_results` design.
- Scenario overlay map.

### №2

- Immutable base graph.
- Request-specific `ScenarioOverlay`.
- blocked edge.
- risk override.
- Full Scenario Simulator UI.
- Scenario isolation test.

### №3

- Scenario API.
- Geometry/selection → edge IDs.
- Validation/persistence.
- Route orchestration under scenario.

### DoD

User blocks edge → new route; other requests unaffected.

</details>

<details>
<summary><strong>Week 12 — Model registry + XGBoost + SHAP + final integration</strong></summary>

**Ориентир:** 12ч / 13ч / 13ч.

### №1

- `ml.models`, `ml.model_runs`, `ml.risk_predictions`, `ml.prediction_explanations` review/design.
- Risk Factors UI.

### №2

- ML edge risk fully wired into router.
- Risk segment diagnostics.
- Scenario + ML combined route.

### №3

- Final XGBoost candidate.
- Calibration.
- Threshold selection.
- SHAP top features.
- Model registry metadata.
- Explanation API.

### Checkpoint

```text
hazard
→ prediction
→ explanation
→ edge weights
→ safe route
→ user blocks another edge
→ new route
```

### Feature freeze

После Week 12 новые крупные features только если все Must-have green.

</details>

<details>
<summary><strong>Week 13 — Performance</strong></summary>

**Ориентир:** 11ч / 13ч / 12ч.

### №1

- `EXPLAIN ANALYZE` critical queries.
- GiST/composite index review.
- Materialized view refresh strategy.
- Partitioning experiment только если полезен.
- Before/after numbers.

### №2

- Dijkstra vs A* benchmark.
- Median/P95.
- Expanded nodes.
- Memory.
- Optimize adjacency representation if required.

### №3

- API/ETL profiling.
- Batch inference.
- Feature-query optimization.
- ML error analysis.
- Threshold tuning.

### DoD

У каждого участника есть измеримый before/after metric.

</details>

<details>
<summary><strong>Week 14 — Regression, reproducibility, restore</strong></summary>

**Ориентир:** 12ч / 12ч / 12ч.

**Статус: выполнено.** Регрессии базы, интерфейса, маршрутизатора и Python-компонентов, воспроизводимость ML и репетиция восстановления завершены. [Отчёт по БД и карте](database/docs/week-14-regression-restore.md).

### №1

- DB tests.
- Invalid geometry.
- FK/CHECK.
- Duplicate rules.
- Map loading/error/empty tests.
- Backup/restore rehearsal с №3.

### №2

- Full Catch2 suite.
- One-way/unreachable/blocked/scenario cases.
- A*=Dijkstra invariant.
- Routing UI tests.

### №3

- pytest ETL/API/ML.
- ML reproducibility.
- External source failure tests.
- Migration clean-db test.
- Restore empty environment.

### DoD

Regression suite green, clean restore proven.

</details>

<details>
<summary><strong>Week 15 — Documentation, clean clone, rehearsal</strong></summary>

**Статус: выполнено.**

**Ориентир:** 10ч / 10ч / 11ч.

### №1

- Final ER.
- Data dictionary.
- SQL appendix.
- DB performance appendix.
- UI polish.

### №2

- C++ architecture docs.
- Algorithm explanation.
- Benchmark tables.
- Scenario UX polish.

### №3

- OpenAPI docs.
- Model card.
- ETL docs.
- `scripts/bootstrap_demo.py`.
- Demo dataset/snapshot.
- Clean clone rehearsal.

### DoD

Новая машина/чистая папка поднимает проект по README без личных «магических» шагов.

</details>

<details>
<summary><strong>Week 16 — Freeze, release, defense</strong></summary>

**Статус: выполнено.**

[DB freeze, финальные SQL/PostGIS запросы и проверка demo map analytics — участник №1](database/docs/week-16-freeze.md).

**Ориентир:** 8ч / 8ч / 8ч.

### №1

- DB freeze.
- Final SQL/PostGIS demo queries.
- Проверка demo map analytics.

### №2

- Router freeze.
- Final benchmark.
- Shortest/safe/scenario demonstration.

### №3

- Backend/ML freeze.
- Smoke test.
- Release tag.
- Docker startup from clean state.

### Final DoD

```text
v1.0.0-rc1 / v1.0.0
clean Docker startup
green CI
demo snapshot
backup
full rehearsal
```

</details>

---

<a id="checkpoints"></a>


### week-14 — DB regression и restore, участник №1

[Проверки БД, карты, исправление триггера и репетиция восстановления](database/docs/week-14-regression-restore.md).
### week-13 — DB performance, участник №1

[Замеры, проверка индексов и refresh strategy](database/docs/week-13-performance.md). Воспроизводимый PostGIS benchmark: `scripts/benchmark_week13_db.py`; SQL-кандидат и полные EXPLAIN ANALYZE — `database/benchmarks/week-13/`.

Проверка фактического `RETURN QUERY` функции `analytics.affected_roads`, включая `CASE`/`EXISTS`, несколько геометрий и custom/generic plans: `scripts/benchmark_week13_affected_roads.py`. Результаты и ограничения — в том же отчёте week-13.

