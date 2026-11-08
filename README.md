# Freight Disruption Radar

> Система мониторинга сбоев грузовых перевозок: объединяет грузопотоки, дорожный граф и природные угрозы, показывает их на карте и строит маршруты через нативный C++-движок.

`Week 8 synthetic MVP + Week 7 exposure integrated` · `Python 3.11+` · `C++20` · `FastAPI` · `PostgreSQL + PostGIS` · `MapLibre GL`

---

## Содержание

- [Текущее состояние](#текущее-состояние)
- [Что умеет проект](#что-умеет-проект)
- [Быстрый запуск](#быстрый-запуск)
- [Полное локальное окружение](#полное-локальное-окружение)
- [Локальный API с Supabase](#локальный-api-с-supabase)
- [Архитектура](#архитектура)
- [API](#api)
- [ETL и наборы данных](#etl-и-наборы-данных)
- [Frontend](#frontend)
- [Тестирование](#тестирование)
- [Структура репозитория](#структура-репозитория)
- [Конфигурация](#конфигурация)
- [Команда и зоны ответственности](#команда-и-зоны-ответственности)
- [Pull Request и обязательное ревью](#pull-request-и-обязательное-ревью)
- [Ограничения текущей версии](#ограничения-текущей-версии)
- [Полный план на 16 недель](#28-полный-план-на-16-недель)

## Текущее состояние

Проект доведён до воспроизводимого synthetic `dev-mini` MVP Week 8 с интегрированной
Week 7 freight exposure: чистый Compose-старт поднимает PostGIS, повторяемый bootstrap,
API с DB-backed inference, нативный routing и статический frontend. Публичный контракт
зафиксирован как OpenAPI `1.0.0`.

| Область | Реализовано сейчас |
|---|---|
| Database | Alembic до `202610220001`: PostGIS road/hazard/impact, OD assignments, immutable graph snapshots и edge-level freight view; новой Week 8 схемы нет |
| ETL | Provider pipeline для FAF, road graph и NOAA/FEMA/GDACS; bootstrap повторно использует идентичный `dev-mini` graph, загружает synthetic freight/OD routes и обновляет impacts |
| Routing | Native `shortest_path_with_risk` и `risk_aware_path`; shortest/safest сравнение получает модельный overlay через pybind11 |
| Backend | FastAPI/OpenAPI `1.0.0`, единый error envelope и request ID, readiness, exposure API и DB-backed edge-level risk features для `dev-mini` |
| Frontend | Dashboard, freight exposure и объединённая MapLibre-карта доступны из статического Compose-сервиса после API healthcheck |
| Data | Детерминированный `dev-mini` остаётся Week 8 acceptance pack; реальный OSM snapshot центра Хьюстона сохранён отдельно |
| ML | Trusted synthetic artifact собирается в API image; PostGIS impact + versioned edge freight features проходят inference и передаются в нативный safest route |

> Важно: это воспроизводимый synthetic MVP. Acceptance на реальных NOAA/FEMA/GDACS + FAF
> данных и общий real-data DoD проекта пока не заявлены.

## Что умеет проект

- валидировать и нормализовать грузопотоки FAF;
- сводить события NOAA, FEMA и GDACS к единому hazard-контракту;
- загружать версионированный дорожный snapshot в PostGIS;
- строить кратчайший путь по синтетическому или реальному OSM-графу;
- принимать точки как ID узлов или WGS84-координаты;
- собирать геометрию маршрута из файлов snapshot либо из PostGIS;
- отдавать fixture-данные без БД и автоматически использовать PostgreSQL, когда он настроен;
- строить и проверять historical ML features, сравнивать три модели и обслуживать доверенный artifact;
- отображать freight metrics, угрозы, дороги и маршрут в браузере.

## Быстрый запуск

Самый короткий путь к работающему API с нативным маршрутизатором — Docker. База данных для этого сценария не нужна: read endpoints используют контрактные fixtures, а дорожный граф загружается из `data/sample`.

```powershell
docker build -f Dockerfile.api -t freight-radar-api .
docker run --rm -p 8000:8000 -e ROUTING_GEOMETRY_SOURCE=file freight-radar-api
```

После старта:

- Swagger UI: <http://localhost:8000/docs>
- liveness: <http://localhost:8000/health/live>
- список наборов данных: <http://localhost:8000/api/v1/data-packs>
- дороги Хьюстона: <http://localhost:8000/api/v1/roads?data_pack=osm-houston-downtown>

Пример реального OSM-маршрута:

```powershell
$body = @{
  data_pack = "osm-houston-downtown"
  origin_node_id = "8719227769"
  destination_node_id = "10038109778"
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/routes/compare" -ContentType "application/json" -Body $body
```

Актуальные ID контрольного маршрута всегда находятся в `data/sample/osm-houston-downtown/expected-route.json`.

В Docker-only режиме `/health/ready` закономерно отвечает `503`: readiness проверяет настроенную и мигрированную PostgreSQL/PostGIS, а не только процесс API.

## Полное локальное окружение

### Требования

| Инструмент | Версия |
|---|---:|
| Python | `>=3.11,<3.14` |
| uv | актуальная стабильная |
| Node.js | `>=24,<25` |
| CMake | `>=3.25` |
| C++ compiler | C++20: MSVC, Clang или GCC |
| Docker | Compose v2 |

### 1. Python и PostGIS

```powershell
Copy-Item .env.example .env
$env:DATABASE_URL = "postgresql+psycopg://freight:change_me@localhost:5432/freight"
uv sync --all-extras
docker compose up -d db
uv run alembic upgrade head
```

Проверить состояние:

```powershell
docker compose ps
uv run python scripts/verify_environment.py
uv run python -m etl.cli doctor
```

### 2. Загрузить OSM snapshot в PostGIS

```powershell
uv run python -m etl.cli ingest road-graph --manifest data/sample/osm-houston-downtown/manifest.yaml --database-url $env:DATABASE_URL
```

Команда идемпотентно заменяет выбранную версию snapshot в `core.road_nodes` и `core.road_edges`.

### 3. Собрать C++ и pybind11

Windows PowerShell:

```powershell
$pybind11Dir = uv run python -m pybind11 --cmakedir
cmake -S cpp-router -B build/cpp-router -Dpybind11_DIR="$pybind11Dir" -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON
cmake --build build/cpp-router --config Release --parallel
$env:PYTHONPATH = "$(Resolve-Path build/cpp-router/Release);$env:PYTHONPATH"
```

macOS/Linux:

```bash
cmake -S cpp-router -B build/cpp-router \
  -Dpybind11_DIR="$(uv run python -m pybind11 --cmakedir)" \
  -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON
cmake --build build/cpp-router --parallel
export PYTHONPATH="$PWD/build/cpp-router:$PYTHONPATH"
```

### 4. Запустить API

```powershell
uv run uvicorn backend.app.main:app --reload --port 8000
```

Если `DATABASE_URL` доступен, API читает поддерживаемые сущности из PostgreSQL. При отсутствии БД read endpoints используют `contracts/examples`; ошибки подключения логируются, после чего применяется тот же fallback.

### 5. Собрать и открыть frontend

```powershell
Set-Location frontend
npm ci
$env:VITE_API_URL = "http://localhost:8000/api/v1"
$env:VITE_MAP_MODE = "api"
npm run build
Set-Location ..
uv run python -m http.server 5173 --directory frontend/dist
```

Открыть <http://localhost:5173>. Доступны:

- `/index.html` — dashboard;
- `/analytics.html` — freight analytics;
- `/map.html` — дорожный граф и маршрут.

## Локальный API с Supabase

Порядок ниже рассчитан на **Windows PowerShell** и запуск из корня репозитория
`C:\Users\names\Downloads\SIOMA\Projects\freight-disruption-radar`. Нужны запущенный
Docker Desktop, Node.js 24 и Python. Схема работы: браузер на порту `8768` → FastAPI
в Docker на порту `8000` → PostgreSQL в Supabase. Yandex Cloud для этого не нужен.

### 1. Подготовить подключение к Supabase (один раз)

Проект Supabase должен быть активен. Если он приостановлен, возобновите его в панели
Supabase. Возьмите там **PostgreSQL connection URI** существующей базы; при отсутствии
прямого IPv6-подключения используйте URI session pooler. База должна уже содержать
нужные схему и данные. Пароль со спецсимволами в URI нужно кодировать как часть URL.

```powershell
if (!(Test-Path .env.supabase)) { Copy-Item .env.supabase.example .env.supabase }
notepad .env.supabase
```

В `.env.supabase` замените пример значения `SUPABASE_DATABASE_URL` настоящим URI.
Не вставляйте пароль в README, команды терминала или Git: файл исключён из Git.
Существующий `.env` относится к локальной БД Compose и для этого режима не нужен.

### 2. Запустить backend (первое окно PowerShell)

```powershell
docker compose --env-file .env.supabase -f compose.supabase.yml up -d --build
docker compose --env-file .env.supabase -f compose.supabase.yml ps
Invoke-RestMethod 'http://localhost:8000/api/v1/db/status'
Invoke-RestMethod 'http://localhost:8000/health/ready'
```

У `db/status` должны быть `configured: true`, `ok: true` и число `data_pack_count`.
`health/ready` должен вернуть успешный ответ: он проверяет версию миграции, PostGIS
и необходимые таблицы. API документация доступна по
<http://localhost:8000/docs>. Этот Compose-файл запускает только API: он не запускает
локальную БД, bootstrap, миграции и загрузку данных в Supabase.

### 3. Собрать и открыть frontend (второе окно PowerShell)

```powershell
Set-Location 'C:\Users\names\Downloads\SIOMA\Projects\freight-disruption-radar'
Set-Location frontend
npm ci
$env:VITE_API_URL = 'http://localhost:8000/api/v1'
$env:VITE_MAP_MODE = 'api'
npm run build
Set-Location ..
python -m http.server 8768 --directory frontend/dist
```

Не закрывайте это окно, пока пользуетесь приложением. Откройте в браузере
**<http://localhost:8768/>** — это главная страница с картой и аналитикой. Адрес API
записывается при `npm run build`; после изменения `VITE_API_URL` пересоберите frontend.
Для локальной сборки адрес `localhost:8000` уже задан по умолчанию, команда выше
фиксирует его явно. Для облачной сборки можно задать другой `VITE_API_URL`.

### Что посмотреть в приложении

| Страница | Что делает |
|---|---|
| [Главная — MVP](http://localhost:8768/) | Выберите расчёт события, выпуск и период грузов, версию OD-маршрутов и нажмите **«Показать»**. Появятся общий и затронутый тоннаж, покрытие грузопотоков маршрутами, диаграмма и слои карты. Галочки переключают дороги, грузовые зоны, грузопоток, геометрию события и затронутые дороги. Если для выбранных данных доступен ML-контекст, выберите направление, измените вес риска `λ` и нажмите **«Сравнить»** для кратчайшего и учитывающего риск маршрутов. |
| [Расчёты событий](http://localhost:8768/impacts.html) | Список сохранённых расчётов воздействия событий на дороги; **«Обновить»** перечитывает данные API. |
| [Воздействие на грузы](http://localhost:8768/exposure.html) | Выберите расчёт события, период и версию маршрутов, затем **«Показать воздействие»** для грузовой экспозиции по категориям. |
| [Отдельная карта](http://localhost:8768/map.html) | Дороги, события, грузовые зоны и маршруты; можно включать слои, выбирать событие и приближать карту к данным. По умолчанию маршрут и граф здесь используют учебный `dev-mini`. |
| [Freight Analytics](http://localhost:8768/analytics.html) | Учебный preview `dev-mini`: фильтры по товару, отправлению и назначению, суммарный тоннаж, стоимость и число записей. |
| [Черновик сценария](http://localhost:8768/scenarios.html) | Изменение названия и веса риска черновика в памяти браузера; сценарий не запускает новый расчёт маршрута. |

На главной странице пустые списки означают, что в БД ещё нет подходящих сохранённых
расчётов, грузопотоков или OD-маршрутов. Они сами по себе не означают отсутствие
воздействия события. Данные `dev-mini` и preview-страницы являются учебными.

### Если страница не загружается

```powershell
Invoke-RestMethod 'http://localhost:8000/api/v1/impacts?limit=200'
Invoke-RestMethod 'http://localhost:8000/api/v1/exposure/options'
docker compose --env-file .env.supabase -f compose.supabase.yml logs api --tail 80
```

Если `db/status` показывает `configured: false`, проверьте URI в `.env.supabase` и
пересоздайте контейнер командой из шага 2. Если `configured: true`, но `ok: false`,
проверьте состояние Supabase, адрес, TLS и наличие таблиц через `health/ready` и логи.
Ошибка `503` у `impacts` или `exposure/options` означает, что API не смог прочитать
нужные данные из БД. Если frontend запрашивает Yandex Cloud, пересоберите его командой
из шага 3 и обновите страницу. Для остановки frontend нажмите `Ctrl+C` во втором окне;
API останавливается командой
`docker compose --env-file .env.supabase -f compose.supabase.yml down`.

Не запускайте `bootstrap`, `alembic upgrade` или seed-скрипты против удалённой базы
без отдельного решения об изменении её схемы и данных.

## Архитектура

Проект организован как modular monolith. PostgreSQL/PostGIS остаётся источником истины для загруженных данных, Python отвечает за orchestration и контракты, а C++ — только за граф и алгоритмы маршрутизации.

```mermaid
flowchart LR
    S["FAF · OSM · NOAA · FEMA · GDACS"] --> E["ETL providers"]
    M["manifest.yaml + provenance"] --> E
    E --> DB[("PostgreSQL + PostGIS")]
    F["Versioned fixtures"] --> API["FastAPI /api/v1"]
    DB --> API
    API --> B["pybind11 boundary"]
    B --> C["C++20 graph + Dijkstra"]
    C --> API
    API --> UI["Dashboard · Analytics · MapLibre"]
```

Ключевые правила:

- Python не дублирует алгоритм кратчайшего пути;
- C++ не знает о HTTP, GeoJSON и PostgreSQL;
- graph snapshot передаётся через типизированные batch-массивы;
- ID рёбер в JSON сериализуются строками, чтобы не терять `bigint` в JavaScript;
- все геометрии API используют WGS84, `EPSG:4326`;
- исполняемый source of truth схемы — Alembic, а `database/ddl` служит review/reference-слоем;
- ETL и обучение моделей не выполняются внутри web request.

Подробные границы snapshot описаны в `contracts/graph-snapshot-v0.md` и `contracts/graph-loader-v0.md`.

## API

Базовый prefix: `/api/v1`.

| Метод | Endpoint | Назначение |
|---|---|---|
| `GET` | `/health/live` | процесс API жив |
| `GET` | `/health/ready` | БД доступна, миграция и foundation-таблицы актуальны |
| `GET` | `/api/v1/db/status` | диагностический статус подключения |
| `GET` | `/api/v1/data-packs` | доступные data packs |
| `GET` | `/api/v1/regions` | регионы |
| `GET` | `/api/v1/freight/summary` | агрегаты грузопотоков |
| `GET` | `/api/v1/hazards` | угрозы с bbox/type/time-фильтрами |
| `GET` | `/api/v1/hazards/{hazard_id}` | карточка угрозы |
| `GET` | `/api/v1/hazards/{hazard_id}/exposure` | затронутые рёбра и freight exposure |
| `GET` | `/api/v1/roads?data_pack=...` | дорожный граф как GeoJSON FeatureCollection |
| `POST` | `/api/v1/routes/compare` | shortest route и optional risk overlay context |
| `GET` | `/api/v1/risk/prediction` | текущий контракт risk prediction |
| `POST` | `/api/v1/risk/predict` | batch edge-risk inference из server-side features |
| `GET/PUT` | `/api/v1/demo-state` | чтение/административная замена demo state |

`PUT /demo-state` доступен только при настроенных `DATABASE_URL` и `ADMIN_TOKEN`; токен передаётся в `X-Admin-Token`.

### Route request

Можно указать либо ID, либо координату для каждой стороны маршрута:

```json
{
  "data_pack": "dev-mini",
  "origin": {"lat": 29.7501, "lon": -95.3745},
  "destination_node_id": "6"
}
```

Обе формы одновременно для одной стороны запрещены. Контракт также проверяет диапазоны WGS84 и signed 64-bit для ID.

## ETL и наборы данных

CLI запускается как `uv run python -m etl.cli ...`.

```powershell
# Проверка manifest
uv run python -m etl.cli validate-manifest data/sample/dev-mini/manifest.yaml

# FAF + summary/EDA
uv run python -m etl.cli ingest faf --manifest data/sample/dev-mini/manifest.yaml --summary-json data/processed/freight-summary.json --eda-json data/processed/faf-eda.json

# Унификация NOAA/FEMA/GDACS
uv run python -m etl.cli ingest hazards --manifest data/sample/dev-mini/manifest.yaml --hazards-json data/processed/hazards.json

# GraphSnapshot JSON без загрузки в БД
uv run python -m etl.cli ingest road-graph --manifest data/sample/osm-houston-downtown/manifest.yaml --snapshot-json data/processed/osm-houston-snapshot.json
```

### Data packs

Week 9 adds a source-neutral freight provider boundary. The `road_go_cta_gtt`
Eurostat adapter reads a **pinned local** JSON-stat 2.0 file; it does not fetch
the changing upstream dataset during a run. The committed
`eurostat-cross-trade-v0` input is a hand-authored teaching fixture, and its
catalog entry is `planned` with no graph. It accepts detailed `GT01`–`GT20`
commodity codes and rejects a selection combining `TOTAL` transport with
`OWN`/`HIRE` components. To check the adapter and write a
reproducibility report:

```powershell
uv run python -m etl.cli ingest eurostat --manifest data/sample/eurostat-cross-trade-v0/manifest.yaml --input data/sample/eurostat-cross-trade-v0/observations.json --state-path data/processed/eurostat-state.json --report-json data/processed/eurostat-report.json
```

The report records exact input SHA-256/size, selected dimensions, upstream
reference, extraction time when known, accepted/rejected observations and
normalization units. FAF keeps its existing CLI and staging JSON format; use
`--report-json` to export the same provenance report. Eurostat cross-trade is
only one transport category. Week 10 owns real EU ingestion, commodity mapping,
graph integration and model compatibility checks. See
`docs/planning/week-9-participant3.md` and
`docs/adr/0001-week9-freight-provider.md`.

Participant №3's pinned real Eurostat/GDACS Week 10 sources, ETL commands,
DB prerequisites and ML compatibility audit are documented in
`docs/planning/week-10-participant3.md` and
`docs/ml/week-10-eu-compatibility.md`. The EU pack remains planned until a
reviewed graph, zone mappings and team integration exist.

| Набор | Тип | Для чего |
|---|---|---|
| `dev-mini` | synthetic | быстрые детерминированные тесты; не использовать для научных выводов |
| `osm-houston-downtown` | real snapshot | реальная топология дорог центра Хьюстона и E2E routing |
| `eurostat-cross-trade-v0` | synthetic JSON-stat structure fixture | проверка Eurostat adapter; не маршрутизируется |

Каждый набор содержит `manifest.yaml` с версией, spatial/temporal scope, источником и provenance. Большие raw/processed-артефакты не коммитятся.

OSM snapshot основан на данных © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) и распространяется на условиях [ODbL](https://opendatacommons.org/licenses/odbl/).

## Frontend

Frontend сейчас представляет собой тестируемые ES modules и статическую сборку, а не полноценный React/Vite application shell.

- Dashboard получает summary, hazards, risk и route comparison из API.
- Analytics фильтрует synthetic freight preview по commodity и OD-паре.
- MapLibre-карта поддерживает API и fixture preview, включает/выключает слои, проверяет `graph_version` и очищает устаревшие async-ответы.
- Basemap намеренно не обязателен: дороги и маршрут видны на локальном фоне без tile provider.

`npm run dev` пока является placeholder. Для локального просмотра используйте `npm run build` и любой статический HTTP server, как показано выше.

## Тестирование

Основные проверки перед PR:

```powershell
uv run pytest -q

cmake --build build/cpp-router --config Release --parallel
ctest --test-dir build/cpp-router -C Release --output-on-failure

Set-Location frontend
npm run typecheck
npm test
npm run build
```

DB integration tests требуют запущенного PostGIS и применённых миграций:

```powershell
docker compose up -d db
uv run alembic upgrade head
uv run pytest backend/tests/test_db_foundation.py backend/tests/test_db_roads.py -q
```

GitHub Actions отдельно проверяет repository sanity, Python, C++, pybind E2E, Docker API, frontend и миграции с PostGIS.

## Структура репозитория

```text
backend/          FastAPI, Pydantic contracts, DB repository, routing adapter
cpp-router/       C++20 graph, Dijkstra, GraphLoader, pybind11 bindings
etl/              manifests and FAF / hazards / road graph providers
ml/               historical features, training/comparison, trusted artifacts and inference
frontend/         dashboard, analytics, MapLibre map, Node tests and build script
migrations/       executable Alembic schema history
database/         reference DDL, SQL queries, assertions and domain docs
contracts/        JSON examples and Python↔C++ boundary documentation
data/sample/      versioned dev-mini and Houston OSM fixtures
docs/             ADR, ER, planning, ML notes and wireframes
scripts/          environment, smoke and fixture utilities
```

## Конфигурация

Создайте локальный `.env` из `.env.example`. Файл `.env` не коммитится.

| Переменная | Назначение | Значение по умолчанию |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy/PostgreSQL connection URL | local `freight` DB |
| `DATABASE_SSLMODE` | режим TLS для PostgreSQL | `prefer` |
| `ADMIN_TOKEN` | защита `PUT /demo-state` | не задан |
| `VITE_API_URL` | API prefix во frontend build | `http://localhost:8000/api/v1` |
| `VITE_API_MODE` | legacy bootstrap-флаг; текущая сборка его не читает | `mock` |
| `VITE_MAP_MODE` | `api` или `preview` | `api` |
| `VITE_MAP_STYLE_URL` | зарезервирован для basemap; сейчас используется локальный фон | пусто |
| `DEFAULT_DATA_PACK` | зарезервирован; текущий registry задаётся в коде | `osm-houston-downtown` |
| `ROUTING_GEOMETRY_SOURCE` | `auto`, `file` или `postgis` | `auto` |
| `MODEL_ROOT` | корень локальных доверенных model artifacts | `ml/artifacts` |
| `RISK_MODEL_VERSION` | точная версия загружаемой модели | не задана |
| `RISK_FEATURES_PATH` | нормализованный JSON feature export для inference | не задан |
| `CONNECTOR_MAX_DISTANCE_M` | планируемый лимит zone connector | `25000` |
| `LOG_LEVEL` | зарезервированный уровень логирования | `INFO` |

Для локальной сборки frontend использует `http://localhost:8000/api/v1`; заданный в окружении `VITE_API_URL` переопределяет его.

## Команда и зоны ответственности

| Участник | Основная зона |
|---|---|
| №1 — Database & Data Visualization Engineer | PostgreSQL/PostGIS, schema/migrations review, SQL analytics, map/analytics UI |
| №2 — C++ Routing & Frontend Engineer | graph structures, Dijkstra/A*, pybind11 boundary, routing/scenario UI |
| №3 — Python Backend & ML Engineer | FastAPI, ETL providers, ML pipeline, интеграция Python↔C++ |

Изменения межмодульных контрактов согласуются владельцами обеих сторон. Подробный неизменённый понедельный план каждого участника сохранён ниже.

## Pull Request и обязательное ревью

Ревью проверяет не только качество кода, но и границы между модулями. PR должен смотреть участник, который будет использовать изменённый контракт в своей части системы.

| Изменяемая область | Автор | Обязательный reviewer | Что проверяется |
|---|---:|---:|---|
| Database, PostgreSQL, PostGIS, SQL | №1 | **№3** | Совместимость с Python/FastAPI/ETL, миграции, названия и типы полей, constraints и потребности API |
| C++ routing, Dijkstra, A*, graph logic | №2 | **№3** | Публичный C++ contract, типы, ошибки, формат входа/выхода и совместимость с pybind11 |
| Python, FastAPI, ETL, ML | №3 | **№1 или №2** | Для DB/ETL предпочтителен №1; для routing/pybind11 — №2; чистый API/ML может смотреть любой из них |
| Frontend №1: map, freight, hazards, analytics | №1 | **№2** | Общий frontend, shared-компоненты, routing UI и API types |
| Frontend №2: routing, Scenario Simulator, route comparison | №2 | **№1** | Совместимость с картой, слоями, общими компонентами и визуальным стилем |

Краткая матрица:

```text
№1 DB       → review №3
№2 C++      → review №3
№3 Python   → review №1 или №2

№1 Frontend → review №2
№2 Frontend → review №1
```

Если PR затрагивает несколько границ, автор запрашивает ревью у всех соответствующих владельцев. Минимум одного approval достаточно только тогда, когда reviewer действительно покрывает все изменённые контракты.

### Общие merge-gates

1. Рабочие изменения нельзя пушить напрямую в `main`.
2. Каждая задача выполняется в отдельной ветке: `feat/*`, `fix/*`, `refactor/*` или `docs/*`.
3. После завершения работы создаётся Pull Request в `main`.
4. Для merge нужен минимум **один approval от другого участника** согласно матрице выше.
5. Автор PR не может approve собственный PR.
6. Все комментарии reviewer должны быть исправлены либо обсуждены и закрыты.
7. При красном CI merge запрещён.
8. Основной способ merge — **Squash merge**.
9. После merge feature-ветка удаляется.

Главная цель — не формальное одобрение, а проверка каждой межмодульной границы тем участником, который будет использовать её дальше.

## Ограничения текущей версии

- C++/pybind risk-aware методы ещё не находятся в `main`; risk-context явно возвращает `503`;
- hazard exposure endpoint пока опирается на fixtures или заранее загруженный demo state;
- DB feature adapter, model registry, calibration и SHAP остаются будущей работой;
- committed ML dataset является synthetic test fixture, а не real-data experiment;
- freight analytics использует synthetic preview, а не полноценную production-витрину;
- frontend build генерируется Node-скриптом; dev server и React/Vite foundation ещё не добавлены;
- `compose.yml` поднимает только PostgreSQL/PostGIS, API собирается отдельно через `Dockerfile.api`;
- readiness требует БД на migration head и не предназначен для DB-free fixture режима.

## Правила разработки

- для служебных изменений также допустимы ветки `chore/*`;
- commits — Conventional Commits;
- schema меняется через новую Alembic migration;
- секреты, `.env`, raw data, model artifacts и build outputs не коммитятся;
- перед PR выполняются релевантные Python, C++, frontend и DB checks.

См. также `CONTRIBUTING.md`, `docs/bootstrap-checklist.md` и `docs/adr/TEMPLATE.md`.

---

## 28. Полный план на 16 недель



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

| Week | Checkpoint |
|---:|---|
| **0** | repository bootstrap gate |
| 1 | contracts + skeletons |
| 2 | reproducible environment |
| 3 | real FAF data |
| 4 | first real OSM end-to-end route |
| 5 | hazards |
| 6 | spatial impact + ML baseline + A* |
| 7 | freight exposure + risk-aware route |
| 8 | **MVP freeze** |
| 9 | source-agnostic architecture |
| 10 | **International POC** |
| 11 | Scenario Simulator |
| 12 | **Final ML + SHAP + routing integration** |
| 13 | performance |
| 14 | regression/reproducibility |
| 15 | clean-clone rehearsal/documentation |
| 16 | **v1.0 / defense** |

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

