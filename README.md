# Freight Disruption Radar

> Международная web-платформа для анализа грузопотоков, природных/инфраструктурных нарушений, оценки риска и построения обычных и risk-aware маршрутов.
>
> **Формат проекта:** приватный GitHub monorepo, команда из 3 человек, 16 учебных недель, обязательные PostgreSQL/PostGIS + Python + C++ + ML + web UI.

---

## Статус документа

Этот README — **главный operating manual проекта**. Он должен отвечать на четыре вопроса без дополнительных сообщений в чате:

1. **Что мы строим и почему архитектура устроена именно так?**
2. **Как поднять проект на Windows и macOS?**
3. **Как каждый участник должен работать с Git, ветками, PR, тестами и кодом?**
4. **Что конкретно каждый из трёх участников делает на каждой из 16 недель?**
5. **Что должно быть готово ДО Week 1, чтобы все трое могли начать параллельно и не блокировать друг друга?**

Если README расходится с устной договорённостью — сначала создайте Issue/ADR и исправьте README, а уже затем меняйте архитектуру.

> [!IMPORTANT]
> GitHub owner: `GOGSIM`. Участник №1: `@depressedk1dd17`; участник №2: `@Konsave1`; участник №3: `@GOGSIM`.
>
> **Версия этого operating manual: v2.0.** В неё добавлен обязательный Week 0 / Bootstrap Gate, точные межмодульные контракты и правила, необходимые для одновременного старта всех трёх участников.

---

<a id="navigation"></a>
## Навигация

- [0. До Week 1: Bootstrap Gate](#week-0)
- [1. Коротко о проекте](#project-overview)
- [2. Главные архитектурные решения](#architecture-decisions)
- [3. Архитектура системы](#architecture)
- [4. Технологический стек](#tech-stack)
- [5. Распределение ролей](#team)
- [6. Структура monorepo](#monorepo)
- [7. Source of Truth и поток данных](#source-of-truth)
- [8. Быстрый старт](#quick-start)
- [9. Настройка macOS](#macos-setup)
- [10. Настройка Windows](#windows-setup)
- [11. Docker-first запуск](#docker-run)
- [12. Ручной запуск сервисов](#manual-run)
- [13. Git workflow](#git-workflow)
- [14. Ветки, commits, Issues и PR](#git-rules)
- [15. CODEOWNERS и review](#codeowners)
- [16. Конфигурация и secrets](#configuration)
- [17. Данные и data packs](#data)
- [18. База данных и миграции](#database)
- [19. ETL](#etl)
- [20. C++ Routing Engine](#cpp-router)
- [21. Python Backend / FastAPI](#backend)
- [22. Machine Learning](#ml)
- [23. Frontend](#frontend)
- [24. API contracts](#api)
- [25. Тестирование](#testing)
- [26. CI/CD](#cicd)
- [27. Недельный ритм команды](#weekly-rhythm)
- [28. Полный план на 16 недель](#semester-plan)
- [29. Контрольные точки](#checkpoints)
- [30. Definition of Done](#definition-of-done)
- [31. Performance](#performance)
- [32. Backup / Restore](#backup)
- [33. Release process](#release)
- [34. Что сознательно НЕ делаем](#non-goals)
- [35. Troubleshooting](#troubleshooting)
- [36. Сценарий финальной защиты](#defense)
- [37. ADR — архитектурные решения](#adr)
- [38. Полезные ссылки](#links)

---


---

<a id="week-0"></a>
## 0. До Week 1 — Bootstrap Gate

Этот раздел выполняется **до начала семестрового Week 1**. Его цель — сделать так, чтобы три участника могли открыть один и тот же `main`, создать независимые feature-ветки и начать работу без ожидания чужого модуля.

### 0.1. Когда команде разрешено начинать Week 1

Week 1 начинается только после того, как все пункты ниже отмечены как выполненные:

```text
[x] Private GitHub repository создан
[x] Все 3 участника имеют доступ
[x] `GOGSIM`, `@depressedk1dd17`, `@Konsave1`, `@GOGSIM` заменены в README/CODEOWNERS
[x] default branch = main
[x] squash merge включён
[x] delete head branches after merge включён
[x] PR review policy согласована
[x] root repository skeleton merged в main
[x] .gitignore существует
[x] .gitattributes существует
[x] .editorconfig существует
[x] .python-version существует
[x] .node-version существует
[x] .env.example существует
[x] compose.yml существует хотя бы с PostGIS
[x] Python workspace устанавливается через uv
[x] C++ skeleton конфигурируется CMake
[x] frontend устанавливается через npm ci
[x] contracts/examples содержат bootstrap fixtures
[x] data/sample/dev-mini существует
[x] CI bootstrap workflow запускается
[x] Windows participant выполнил clean clone verification
[x] macOS participant выполнил clean clone verification
```

Если хотя бы один обязательный пункт красный, команда не начинает строить production-функции: сначала исправляется bootstrap.

### 0.2. Единственный правильный порядок первых PR

Не создавайте три конкурирующих `package.json`, `pyproject.toml`, `compose.yml` или структуры директорий параллельно.

```text
PR #1 — chore(repo): bootstrap monorepo
          ↓
        main
          ↓
  все трое git pull
          ↓
┌─────────┼─────────┐
│         │         │
▼         ▼         ▼
№1        №2        №3
DB/UI     C++/UI    Python/API/ML
```

**Bootstrap PR** не реализует предметную бизнес-логику. Он создаёт только общую площадку разработки.

Минимальный состав PR #1:

```text
.github/
backend/
etl/
ml/
cpp-router/
database/
frontend/
contracts/
data/
docs/
scripts/

.gitignore
.gitattributes
.editorconfig
.python-version
.node-version
.env.example
compose.yml
README.md
CONTRIBUTING.md
```

### 0.3. Что каждый делает сразу после bootstrap merge

#### №1 — первая ветка

```bash
git switch main
git pull --ff-only origin main
git switch -c feat/db-domain-model
```

Issue:

```text
[DB] Define core domain model and ER v0
```

Результат:

```text
docs/er/er-v0.*
database/docs/domain-model.md
initial SQL design notes
frontend Map/Analytics shell using mocks
```

#### №2 — первая ветка

```bash
git switch main
git pull --ff-only origin main
git switch -c feat/router-graph-core
```

Issue:

```text
[ROUTER] Implement graph core and toy Dijkstra
```

Результат:

```text
Node / Edge / Graph
CMake build
Catch2 smoke tests
toy Dijkstra
Route Planner UI shell using mocks
```

#### №3 — первая ветка

```bash
git switch main
git pull --ff-only origin main
git switch -c feat/python-platform-bootstrap
```

Issue:

```text
[PYTHON] Bootstrap FastAPI, provider interfaces and API contracts
```

Результат:

```text
uv workspace
FastAPI app
GET /health/live
Pydantic settings
provider base interfaces
bootstrap OpenAPI models
mock examples consumed by frontend
```

### 0.4. Канонические toolchain-файлы

Версии должны задаваться не только текстом README:

```text
.python-version     → Python 3.11.x
.node-version       → 24
CMakePresets.json   → optional but recommended from Week 2
uv.lock             → Python exact resolution
package-lock.json   → frontend exact resolution
```

Пример `.python-version`:

```text
Python 3.11.x
```

Пример `.node-version`:

```text
24
```

### 0.5. `.gitattributes` обязателен для Windows + macOS

Глобальные Git settings не должны быть единственным источником политики line endings.

Рекомендуемый файл:

```gitattributes
* text=auto

*.py      text eol=lf
*.cpp     text eol=lf
*.hpp     text eol=lf
*.h       text eol=lf
*.cmake   text eol=lf
CMakeLists.txt text eol=lf
*.yml     text eol=lf
*.yaml    text eol=lf
*.json    text eol=lf
*.ts      text eol=lf
*.tsx     text eol=lf
*.md      text eol=lf
*.sh      text eol=lf
*.ps1     text eol=crlf

*.png     binary
*.jpg     binary
*.jpeg    binary
*.pbf     binary
*.parquet binary
```

### 0.6. `.editorconfig` обязателен

```editorconfig
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true
indent_style = space
indent_size = 4

[*.{ts,tsx,json,yml,yaml}]
indent_size = 2

[*.md]
trim_trailing_whitespace = false
```

### 0.7. Bootstrap fixture `dev-mini`

Все три участника должны иметь **маленький полностью локальный data pack**, который не зависит от FAF, OSM, NOAA, FEMA или интернета.

Структура:

```text
data/sample/dev-mini/
├── manifest.yaml
├── road_nodes.csv
├── road_edges.csv
├── freight_zones.geojson
├── freight_flows.csv
├── hazards.geojson
└── expected-routes.json
```

Минимум:

```text
6–12 road nodes
8–20 directed road edges
2 freight zones
2–4 freight flows
1 hazard polygon
1 edge пересекает hazard
1 shortest route
1 alternative safe route
```

Fixture нужен для:

```text
№1 → SQL/PostGIS/UI без реального ETL
№2 → C++ graph/routing без PostgreSQL
№3 → API/ETL/ML smoke без внешних API
CI → deterministic integration smoke
```

### 0.8. Контракты раньше реализации

До того как два модуля начинают интегрироваться, контракт должен лежать в Git.

Bootstrap layout:

```text
contracts/
├── README.md
└── examples/
    ├── data-packs.json
    ├── regions.json
    ├── freight-summary.json
    ├── hazards.json
    ├── hazard-detail.json
    ├── hazard-exposure.json
    ├── route-comparison.json
    ├── risk-prediction.json
    └── api-error.json
```

После появления FastAPI source of truth API-контракта становится:

```text
Pydantic models
      ↓
FastAPI OpenAPI
      ↓
frontend generated types
```

`contracts/examples/**` остаются versioned example fixtures и должны валидироваться против актуального OpenAPI в CI.

### 0.9. Минимальные GitHub repository settings

Для приватного monorepo:

```text
Repository visibility: Private
Default branch: main
Merge strategy: Squash merge
Automatically delete head branches: ON
Direct push to main: forbidden by team rule/ruleset
PR approvals: at least 1
Unresolved conversations before merge: required
Required CI checks: enable as jobs appear
Force push main: forbidden
Delete main: forbidden
```

Если текущий GitHub plan не позволяет технически применить часть ruleset к private repository, правило всё равно обязательно как командная политика и проверяется review.

### 0.10. First-day synchronization test

Каждый участник на своей машине выполняет:

```text
clone
→ copy .env.example
→ install/sync own toolchain
→ run repository sanity checks
→ create personal test branch
→ commit one harmless documentation change
→ push branch
→ open draft PR
→ close PR without merge
```

После этого подтверждено, что SSH/access/branches/PR workflow работают у всех троих.

### 0.11. Bootstrap Gate — Definition of Done

Команда готова к разработке только если одновременно верно:

```text
Windows clean clone works
macOS clean clone works
PostGIS container starts
Python environment resolves
CMake configure/build works
frontend npm ci works
bootstrap CI is green
dev-mini fixture is present
contracts examples are present
all owners know their first Issue and branch
```

---

<a id="project-overview"></a>
## 1. Коротко о проекте

**Freight Disruption Radar** показывает, как чрезвычайные события и нарушения инфраструктуры могут влиять на автомобильные грузопотоки.

Пользователь должен иметь возможность:

- выбрать data pack / регион;
- увидеть freight flows, дороги, коридоры и hazards на карте;
- открыть конкретное событие и увидеть затронутые road edges;
- увидеть exposed tonnage / value / commodities;
- построить кратчайший маршрут;
- получить risk score;
- построить более безопасный альтернативный маршрут;
- сравнить shortest vs safest;
- заблокировать дорогу/область в Scenario Simulator;
- получить пересчитанный маршрут;
- увидеть ML explanation для risk prediction;
- переключиться с US data pack на EU proof-of-concept без смены frontend/backend архитектуры.

### Главный MVP-сценарий к концу Week 8

```text
Open browser
    ↓
Choose US Gulf
    ↓
See freight layer
    ↓
See hazard
    ↓
Select origin/destination
    ↓
C++ shortest route
    ↓
ML risk prediction
    ↓
Risk overlay
    ↓
C++ safe route
    ↓
React/MapLibre comparison
```

### Финальный сценарий к Week 16

```text
FAF / Eurostat
      +
NOAA / FEMA / GDACS
      +
OSM
      │
      ▼
Python ETL — участник №3
      │
      ▼
PostgreSQL + PostGIS — участник №1
      │
      ├──────────────► ML Risk — участник №3
      │                         │
      │                         ▼
      └──────────────► C++ Router — участник №2
                                │
                                ▼
                        FastAPI — №3
                                │
                                ▼
                     React + MapLibre
                    №1 analytics / №2 routing
```

---

<a id="architecture-decisions"></a>
## 2. Главные архитектурные решения

### 2.1. Используем modular monolith

**Выбор:** один Python/FastAPI backend, одна PostgreSQL/PostGIS database, отдельный C++ routing module через `pybind11`, отдельные batch-команды ETL/ML, один React SPA.

**Не используем в MVP:** микросервисы, Kafka, Kubernetes, service mesh, отдельный ML-serving service.

Причина: для команды из 3 человек и одного семестра главный риск — не масштабирование на миллионы пользователей, а интеграция БД, spatial data, C++, ML и UI в реально работающий продукт.

### 2.2. PostgreSQL — единственный Source of Truth

```text
PostgreSQL/PostGIS
├── normalized data
├── road network
├── freight flows
├── hazards
├── scenario state
├── ML metadata/predictions
└── provenance
```

C++ graph, materialized views, model artifacts и frontend state — **derived representations**.

### 2.3. C++ подключается через pybind11

```text
FastAPI/Python
     │
     │ in-process
     ▼
pybind11
     │
     ▼
C++20 Routing Core
```

Не создаём отдельный HTTP/gRPC router service в первом семестре.

### 2.4. ETL и ML training не выполняются внутри web request

ETL и training запускаются отдельными CLI/one-off jobs:

```bash
uv run python -m etl.cli ...
uv run python -m ml.training.train ...
```

или через Docker:

```bash
docker compose run --rm api uv run python -m etl.cli ...
```

### 2.5. Международность достигается через Provider abstraction

```text
FreightProvider
├── FAFProvider
└── EurostatProvider

HazardProvider
├── NOAAProvider
├── FEMAProvider
└── GDACSProvider

RoadProvider
└── OSMProvider
```

Core model не должен знать названия исходных колонок FAF/Eurostat.

### 2.6. Важное уточнение двух архитектурных черновиков

В раннем исследовании предлагались PostgreSQL schemas `raw/core/analytics/ml/app`, а в последующем execution plan — `meta/core/analytics/ml`.

**Для этого README фиксируем итоговый вариант:**

```text
meta       provenance, data sources, dataset releases, ingestion runs
core       нормализованные domain entities
analytics  route assignments, exposure, scenarios, materialized analytics
ml         model registry, runs, predictions, explanations
```

Большие raw-файлы **не храним в PostgreSQL**. Они лежат локально в `data/raw/` (gitignored) или, как stretch goal, в object storage.

Также раннее исследование допускало Python 3.14, а более поздний execution plan сознательно выбрал **Python 3.11.x** ради совместимости geospatial/ML/native-extension стека. В README используем Python 3.11.x как baseline.



### 2.7. Исполняемый Source of Truth DB schema — Alembic migrations

В проекте есть `database/ddl/`, SQLAlchemy metadata и `migrations/`, поэтому правило фиксируется жёстко:

```text
DB design ownership        → №1
Executable schema history  → Alembic migrations
Migration mechanics        → №3
Migration review           → №1
```

`database/ddl/` хранит design/reference SQL, views/functions/examples и performance SQL, но **не является параллельной исполняемой историей схемы**.

Недопустимо состояние:

```text
DDL says A
Alembic says B
SQLAlchemy says C
```

После merge именно `alembic upgrade head` определяет фактическую структуру новой БД.

### 2.8. Metric geospatial calculations — не в градусах

Canonical storage остаётся `geometry(..., 4326)`, но distance/length в метрах нельзя вычислять так, будто degree = meter.

Правило MVP:

```text
storage/intersections → geometry EPSG:4326
meter distances       → geography cast or explicitly chosen projected CRS
persisted road length → length_m
```

Пример:

```sql
ST_DWithin(
    edge.geom::geography,
    hazard.geom::geography,
    5000
)
```

Здесь `5000` — метры.

### 2.9. Все timestamps — UTC

Правило:

```text
PostgreSQL       TIMESTAMPTZ
API              ISO-8601 with timezone, normally Z/UTC
Python internal  timezone-aware datetime
ML snapshots     UTC cutoff timestamps
Frontend         converts to local timezone only for display
```

Запрещены naive datetime в domain/integration boundary.

### 2.10. C++ не знает HTTP, GeoJSON и PostgreSQL

Граница ответственности:

```text
PostgreSQL geometry/data
        ↓
Python graph loader / repositories
        ↓
compact batch contract
        ↓
C++ Graph + Router
        ↓
edge IDs + route metrics
        ↓
Python assembles domain/API response
        ↓
GeoJSON
```

C++ не сериализует REST response и не выполняет SQL.

### 2.11. Edge risk — отдельный контракт между ML и Router

Router получает только нормализованное число:

```text
edge_risk ∈ [0, 1]
```

Для MVP, если на edge действует несколько активных risk predictions:

```text
edge_risk = max(active_prediction.probability)
```

Это сознательно простой, консервативный и объяснимый агрегатор. Более сложная агрегация требует отдельного ADR.

Scenario semantics:

```text
blocked edge          → edge исключён из поиска
scenario risk override→ заменяет computed risk для request
no override           → используется computed edge risk
```

### 2.12. Route geometry собирает Python, не C++

C++ возвращает ordered `edge_ids`.

Python получает geometry из `core.road_edges` **с сохранением порядка** и собирает API `LineString`.

Внутри C++ и Python идентификаторы остаются `int64`/`BIGINT`, а REST API
сериализует `edge_ids` как canonical decimal strings. Это сохраняет полный
диапазон `int64` в JavaScript без потери точности.

Conceptual SQL pattern:

```sql
SELECT e.id, e.geom, x.ord
FROM unnest(:edge_ids) WITH ORDINALITY AS x(edge_id, ord)
JOIN core.road_edges e ON e.id = x.edge_id
ORDER BY x.ord;
```

### 2.13. Frontend foundation единый для двух разработчиков

Чтобы №1 и №2 не создали две конкурирующие frontend-архитектуры, фиксируем:

```text
routing/pages     → React Router
server state      → TanStack Query
HTTP              → native fetch wrapper
API typing        → OpenAPI-generated TypeScript types
mocking           → MSW + versioned fixtures
map               → MapLibre GL JS
charts            → Recharts
unit/component    → Vitest + React Testing Library
```

Новый frontend framework/library такого же класса добавляется только после общего review.


---

<a id="architecture"></a>
## 3. Архитектура системы

```mermaid
flowchart TB
    UI[React + TypeScript + MapLibre]
    API[FastAPI modular monolith]
    DB[(PostgreSQL + PostGIS)]
    CPP[C++20 Routing Core\nDijkstra / A* / Risk-aware]
    ML[ML Inference\nscikit-learn / XGBoost / SHAP]
    ETL[Python ETL Jobs]
    TRAIN[Python ML Training Jobs]
    SRC[FAF / OSM / NOAA / FEMA / GDACS / Eurostat]
    ART[(Local/Object Storage\nraw data / models / graph snapshots)]

    UI -->|REST JSON / GeoJSON| API
    API --> DB
    API --> ML
    API -->|pybind11| CPP
    SRC --> ETL
    ETL --> DB
    ETL --> ART
    DB --> TRAIN
    TRAIN --> ART
    TRAIN --> DB
    ART --> ML
```

### Backend modules

```text
backend/app/
├── api/
│   └── v1/
├── core/
├── db/
├── schemas/
├── repositories/
├── services/
│   ├── freight/
│   ├── hazards/
│   ├── routing/
│   ├── risk/
│   └── scenarios/
├── integrations/
│   └── router/
├── ml/
└── main.py
```

### Основная dependency direction

```text
API layer
   ↓
Services / domain orchestration
   ↓
Repositories / ML / Routing adapter
   ↓
PostgreSQL / model artifact / C++ router
```

Не допускается:

```text
frontend → database
C++ → FastAPI
SQL → React
ML training → HTTP request lifecycle
```

---

<a id="tech-stack"></a>
## 4. Технологический стек

> Patch-версии фиксируются lock-файлами. README задаёт baseline, а не заменяет `uv.lock`, `package-lock.json` и CMake dependency pinning.

| Область | Baseline |
|---|---|
| Database | PostgreSQL 18.x |
| Spatial DB | PostGIS 3.6.x |
| Python | Python 3.11.x |
| Python package manager | `uv` |
| Backend | FastAPI 0.140.x |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.0.x |
| Migrations | Alembic 1.20.x |
| C++ | C++20 |
| Build | CMake 3.25+ |
| Python ↔ C++ | pybind11 3.x + scikit-build-core |
| C++ tests | Catch2 3.x |
| Frontend | React 19.x |
| Language | TypeScript |
| Build frontend | Vite 8.x |
| Frontend routing | React Router |
| Frontend server state | TanStack Query |
| Frontend mocks | MSW |
| Frontend charts | Recharts |
| Frontend tests | Vitest + React Testing Library |
| OpenAPI → TS | openapi-typescript |
| Node | Node.js 24 LTS |
| Map | MapLibre GL JS 6.x |
| ML baseline | scikit-learn 1.9.x |
| ML final candidate | XGBoost 3.4.x |
| Explainability | SHAP 0.52.x |
| Python tests | pytest |
| Lint | Ruff |
| Containers | Docker + Docker Compose |
| CI/CD | GitHub Actions |

---

<a id="team"></a>
## 5. Распределение ролей

### Участник №1 — Database & Data Visualization Engineer

**Основная ответственность:**

- PostgreSQL/PostGIS architecture;
- ER model;
- SQL DDL design;
- constraints, PK/FK, indexes;
- spatial queries (`ST_Intersects`, `ST_DWithin`, etc.);
- freight exposure analytics;
- materialized views;
- `EXPLAIN ANALYZE` и DB performance;
- map/freight/hazard/analytics frontend.

**Frontend ownership:**

```text
frontend/src/features/map/
frontend/src/features/freight/
frontend/src/features/hazards/
frontend/src/features/analytics/
```

### Участник №2 — C++ Routing & Frontend Engineer

**Основная ответственность:**

- C++20 routing engine;
- graph representation;
- Dijkstra;
- A*;
- risk-aware cost;
- immutable scenario overlays;
- graph benchmarks;
- routing/scenario frontend.

**Ownership:**

```text
cpp-router/
frontend/src/features/routing/
frontend/src/features/scenarios/
```

### Участник №3 — Python Backend & ML Engineer

**Весь Python в проекте принадлежит участнику №3.**

Ответственность:

- Python workspace;
- FastAPI;
- SQLAlchemy;
- Alembic Python mechanics;
- ETL;
- provider adapters;
- OSM preprocessing;
- pybind11 integration;
- ML feature engineering;
- training/evaluation/inference;
- SHAP;
- model versioning;
- API integration.

**Ownership:**

```text
backend/
etl/
ml/
migrations/        # mechanics; SQL design обязательно review №1
```

### Нельзя «перекладывать» зоны

- №1 не пишет Python migration code вместо №3.
- №3 не проектирует DB schema единолично — schema design принадлежит №1.
- №2 не реализует routing на Python.
- №3 не забирает frontend у №1/№2.
- №1/№2 не создают Python ETL «для удобства».

---

<a id="monorepo"></a>
## 6. Структура monorepo

```text
freight-disruption-radar/
│
├── .github/
│   ├── workflows/
│   │   ├── ci.yml
│   │   └── docker.yml
│   ├── ISSUE_TEMPLATE/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── CODEOWNERS
│
├── backend/                         # №3
│   ├── app/
│   │   ├── api/v1/
│   │   ├── core/
│   │   ├── db/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── integrations/router/
│   │   ├── ml/
│   │   └── main.py
│   └── tests/
│
├── etl/                             # №3
│   ├── providers/
│   │   ├── base.py
│   │   ├── faf.py
│   │   ├── noaa.py
│   │   ├── fema.py
│   │   ├── gdacs.py
│   │   ├── osm.py
│   │   └── eurostat.py
│   ├── transforms/
│   ├── validators/
│   ├── tests/
│   └── cli.py
│
├── ml/                              # №3
│   ├── configs/
│   ├── features/
│   ├── training/
│   ├── evaluation/
│   ├── inference/
│   ├── artifacts/                   # gitignored
│   └── tests/
│
├── cpp-router/                      # №2
│   ├── CMakeLists.txt
│   ├── include/freight_router/
│   │   ├── graph.hpp
│   │   ├── router.hpp
│   │   ├── scenario.hpp
│   │   └── types.hpp
│   ├── src/
│   │   ├── graph.cpp
│   │   ├── dijkstra.cpp
│   │   ├── astar.cpp
│   │   └── router.cpp
│   ├── bindings/
│   │   └── pybind_module.cpp
│   ├── tests/
│   └── benchmarks/
│
├── database/                        # №1
│   ├── ddl/
│   ├── queries/
│   │   ├── exposure/
│   │   ├── corridors/
│   │   └── performance/
│   ├── views/
│   ├── seeds/
│   ├── docs/
│   └── README.md
│
├── migrations/                      # №3 mechanics + №1 design review
│   ├── versions/
│   └── env.py
│
├── frontend/                        # №1 + №2
│   ├── src/
│   │   ├── app/
│   │   ├── api/
│   │   ├── shared/
│   │   ├── features/
│   │   │   ├── map/                 # №1
│   │   │   ├── freight/             # №1
│   │   │   ├── hazards/             # №1
│   │   │   ├── analytics/           # №1
│   │   │   ├── routing/             # №2
│   │   │   └── scenarios/           # №2
│   │   └── pages/
│   ├── tests/
│   ├── package.json
│   └── vite.config.ts
│
├── contracts/                       # shared API examples/contracts
│   ├── README.md
│   └── examples/
│       ├── data-packs.json
│       ├── freight-summary.json
│       ├── hazards.json
│       ├── route-comparison.json
│       ├── risk-prediction.json
│       └── api-error.json
│
├── data/
│   ├── README.md
│   ├── manifests/
│   ├── sample/
│   ├── raw/                         # gitignored
│   └── processed/                   # gitignored
│
├── docs/
│   ├── architecture/
│   ├── adr/
│   ├── er/
│   ├── api/
│   ├── ml/
│   ├── benchmarks/
│   └── defense/
│
├── scripts/
│   ├── bootstrap_demo.py
│   ├── smoke_test.py
│   └── verify_environment.py
│
├── build/                            # gitignored
├── backups/                          # gitignored
├── compose.yml
├── .gitattributes
├── .editorconfig
├── .python-version
├── .node-version
├── Dockerfile.api
├── Dockerfile.frontend
├── pyproject.toml
├── uv.lock
├── alembic.ini
├── .env.example
├── .gitignore
├── CONTRIBUTING.md
└── README.md
```

---

<a id="source-of-truth"></a>
## 7. Source of Truth и поток данных

### Единственный источник истины

**PostgreSQL/PostGIS.**

C++ graph:

```text
core.road_nodes + core.road_edges
             ↓
        graph loader
             ↓
     immutable graph in RAM
```

ML:

```text
DB feature snapshot
      ↓
training
      ↓
model artifact + metadata
      ↓
inference
      ↓
ml.risk_predictions
```

### Критически важный момент: FAF не привязан к OSM edge напрямую

Нельзя делать логически неверный JOIN:

```text
FAF flow → OSM edge
```

FAF — это O-D freight data. Поэтому нужен preprocessing:

```text
FAF origin zone
    ↓
zone connector
    ↓
C++ route assignment
    ↓
ordered road edge sequence
    ↓
destination connector
```

Для этого обязательны:

```text
core.zone_connectors
analytics.od_route_assignments
analytics.od_route_edges
```

Маршрут строится один раз на **unique O-D**, а не отдельно на каждый commodity flow.

---

<a id="quick-start"></a>
## 8. Быстрый старт

### Канонический путь — Docker-first

После того как репозиторий склонирован:

#### macOS / Linux

```bash
cp .env.example .env
docker compose up -d --build
```

#### Windows PowerShell

```powershell
Copy-Item .env.example .env
docker compose up -d --build
```

Миграции:

```bash
docker compose exec api uv run alembic upgrade head
```

Проверка API:

```bash
curl http://localhost:8000/health/ready
```

Frontend:

```text
http://localhost:8080
```

OpenAPI:

```text
http://localhost:8000/docs
```

### Health endpoints

В исходных архитектурных черновиках использовались и `/health`, и `/health/live|ready`.

В проекте **стандартизируем**:

```text
GET /health/live   — процесс жив
GET /health/ready  — DB/router/model готовы
```

Опционально можно сохранить `/api/v1/health` как convenience endpoint, но CI и deployment должны использовать `live/ready`.

---

<a id="macos-setup"></a>
## 9. Настройка macOS

### 9.1. Обязательные инструменты

Установите Xcode Command Line Tools:

```bash
xcode-select --install
```

Если Homebrew ещё нет — установите его с официального сайта Homebrew.

Далее:

```bash
brew update
brew install git
brew install python@3.11
brew install cmake
brew install ninja
brew install node@24
brew install --cask docker
```

Если `node@24` не доступен в вашей версии Homebrew, используйте `nvm`/`fnm` и установите Node 24 LTS.

Проверка:

```bash
git --version
python3.11 --version
cmake --version
node --version
npm --version
docker --version
docker compose version
```

### 9.2. Установка uv

```bash
python3.11.7 -m pip install --user uv
```

Проверка:

```bash
uv --version
```

### 9.3. SSH для GitHub

```bash
ssh-keygen -t ed25519 -C "YOUR_GITHUB_EMAIL"
cat ~/.ssh/id_ed25519.pub
```

Добавьте публичный ключ в GitHub:

```text
GitHub → Settings → SSH and GPG keys → New SSH key
```

Проверка:

```bash
ssh -T git@github.com
```

### 9.4. Clone

```bash
git clone git@github.com:GOGSIM/freight-disruption-radar.git
cd freight-disruption-radar
cp .env.example .env
```

---

<a id="windows-setup"></a>
## 10. Настройка Windows

Рекомендуемая shell: **PowerShell 7**.

### 10.1. Установка базовых инструментов через winget

```powershell
winget install --id Git.Git -e
winget install --id Docker.DockerDesktop -e
winget install --id Python.Python.3.11.7 -e
winget install --id Kitware.CMake -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id Microsoft.VisualStudio.2022.BuildTools -e
```

В Visual Studio Build Tools обязательно установить workload:

```text
Desktop development with C++
```

Нужны компоненты:

- MSVC compiler;
- Windows SDK;
- CMake tools (желательно, но standalone CMake уже установлен).

Перезагрузите терминал.

Проверка:

```powershell
git --version
py -3.11 --version
cmake --version
node --version
npm --version
docker --version
docker compose version
```

> [!NOTE]
> Node.js должен быть 24 LTS. Если `OpenJS.NodeJS.LTS` в момент установки выдаёт другую major-версию, используйте Node version manager и зафиксируйте Node 24.

### 10.2. Установка uv

```powershell
py -3.11 -m pip install uv
uv --version
```

### 10.3. SSH для GitHub

```powershell
ssh-keygen -t ed25519 -C "YOUR_GITHUB_EMAIL"
Get-Content $HOME\.ssh\id_ed25519.pub
```

Добавьте публичный ключ в GitHub:

```text
GitHub → Settings → SSH and GPG keys → New SSH key
```

Проверка:

```powershell
ssh -T git@github.com
```

### 10.4. Clone

```powershell
git clone git@github.com:GOGSIM/freight-disruption-radar.git
Set-Location freight-disruption-radar
Copy-Item .env.example .env
```

### 10.5. Рекомендуемый Git config для Windows

```powershell
git config --global init.defaultBranch main
# line endings are controlled primarily by repository .gitattributes
```

---

<a id="docker-run"></a>
## 11. Docker-first запуск

Docker является **каноническим reproducible environment**.

### PostgreSQL 18 + PostGIS volume convention

Для baseline `postgis/postgis:18-3.6` volume монтируется в:

```text
/var/lib/postgresql
```

а не в старый путь `/var/lib/postgresql/data`. `compose.yml` должен использовать именно новый путь для PostgreSQL 18+.

### Поднять всё

```bash
docker compose up -d --build
```

### Посмотреть статус

```bash
docker compose ps
```

### Логи всех сервисов

```bash
docker compose logs -f
```

### Логи API

```bash
docker compose logs -f api
```

### Остановить

```bash
docker compose down
```

### Остановить и удалить локальный DB volume

> [!CAUTION]
> Эта команда уничтожает локальную dev-базу.

```bash
docker compose down -v
```

### Rebuild одного сервиса

```bash
docker compose build api
docker compose up -d api
```

### Выполнить миграции

```bash
docker compose exec api uv run alembic upgrade head
```

### ETL как one-off job

```bash
docker compose run --rm api \
  uv run python -m etl.cli ingest faf \
  --manifest data/manifests/us-gulf.yaml
```

### ML training как one-off job

```bash
docker compose run --rm api \
  uv run python -m ml.training.train \
  --config ml/configs/xgb.yaml
```

---

<a id="manual-run"></a>
## 12. Ручной запуск сервисов

Используется разработчиками для быстрого dev loop. Для финальной проверки всегда дополнительно тестируем Docker path.

### 12.1. PostgreSQL/PostGIS

```bash
docker compose up -d db
```

### 12.2. Python dependencies

```bash
uv sync --locked
```

### 12.3. Migrations

```bash
uv run alembic upgrade head
```

### 12.4. Backend

```bash
uv run uvicorn backend.app.main:app \
  --reload \
  --host 0.0.0.0 \
  --port 8000
```

PowerShell equivalent:

```powershell
uv run uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

### 12.5. C++ build — macOS/Linux

```bash
cmake -S cpp-router -B build/cpp-router \
  -DCMAKE_BUILD_TYPE=Debug
cmake --build build/cpp-router --parallel
ctest --test-dir build/cpp-router --output-on-failure
```

### 12.6. C++ build — Windows PowerShell

Запускать из Developer PowerShell for VS или после установки Build Tools:

```powershell
cmake -S cpp-router -B build/cpp-router
cmake --build build/cpp-router --config Debug --parallel
ctest --test-dir build/cpp-router -C Debug --output-on-failure
```

### 12.7. Frontend

```bash
cd frontend
npm ci
npm run dev
```

PowerShell:

```powershell
Set-Location frontend
npm ci
npm run dev
```

---

<a id="git-workflow"></a>
## 13. Git workflow

### Главное правило

> **Никто не работает напрямую в `main`.**

```text
Issue
  ↓
short-lived branch
  ↓
commits
  ↓
push
  ↓
Pull Request
  ↓
review + green CI
  ↓
squash merge
  ↓
main
```

### Начать новую задачу

```bash
git switch main
git pull --ff-only origin main
git switch -c feat/db-road-network
```

### Во время работы

```bash
git status
git add <specific-files>
git commit -m "feat(db): add road network schema"
git push -u origin feat/db-road-network
```

### Перед PR

Рекомендуется:

```bash
git fetch origin
git rebase origin/main
```

Если ветку используют несколько человек — не переписывайте её историю, вместо rebase используйте:

```bash
git merge origin/main
```

После rebase собственной ветки:

```bash
git push --force-with-lease
```

> [!CAUTION]
> `--force` запрещён. `--force-with-lease` допустим только в своей feature-ветке после rebase. В `main` force push запрещён всегда.

### После merge

```bash
git switch main
git pull --ff-only origin main
git branch -d feat/db-road-network
git fetch --prune
```

---

<a id="git-rules"></a>
## 14. Ветки, commits, Issues и PR

### 14.1. Названия веток

```text
feat/<area>-<short-description>
fix/<area>-<short-description>
refactor/<area>-<short-description>
test/<area>-<short-description>
docs/<short-description>
perf/<area>-<short-description>
chore/<short-description>
```

Примеры:

```text
feat/db-freight-schema
feat/db-postgis-road-network
feat/router-dijkstra
feat/router-astar
feat/router-risk-overlay
feat/api-route-compare
feat/etl-faf-provider
feat/ml-logreg-baseline
feat/ui-hazard-layer
feat/ui-route-comparison
fix/router-unreachable-node
perf/db-exposure-query
```

Запрещено:

```text
semen
ivan
my-branch
new
work
final-final
```

### 14.2. Conventional Commits

Формат:

```text
type(scope): short description
```

Разрешённые types:

```text
feat
fix
refactor
test
docs
perf
chore
build
ci
```

Рекомендуемые scopes:

```text
db
router
api
etl
ml
ui
infra
docs
```

Примеры:

```text
feat(db): add freight flow tables
feat(router): implement A* search
feat(api): add route comparison endpoint
feat(ml): add logistic regression baseline
fix(etl): reject negative freight weight
perf(db): add GiST index for hazard geometry
test(router): cover blocked-edge rerouting
docs(architecture): add route assignment ADR
```

### 14.3. Issues

Каждая существенная задача должна иметь Issue.

Рекомендуемый title:

```text
[DB] Add freight flow schema
[ROUTER] Implement Dijkstra
[PYTHON] Add FastAPI routing adapter
[ML] Build baseline feature dataset
[UI] Add hazard layer
```

Labels:

```text
area:db
area:router
area:python
area:ml
area:frontend
area:infra

type:feature
type:bug
type:test
type:docs

priority:P0
priority:P1
priority:P2

status:blocked
status:needs-review
```

Milestones:

```text
W01 Bootstrap
W04 Vertical Slice
W08 MVP
W10 International POC
W12 Integrated Risk + Scenario
W16 v1.0
```

### 14.4. Pull Request

PR должен содержать:

```markdown
## Что сделано

## Почему

## Как проверить

## Скриншоты / benchmark / EXPLAIN ANALYZE

## Риски / ограничения

## Связанный Issue
Closes #...
```

PR merge запрещён, если:

- CI красный;
- нет review;
- есть unresolved comments;
- есть случайно добавленный secret;
- есть большие dataset/model files;
- task не удовлетворяет Definition of Done.

### 14.5. Merge strategy

Основная стратегия:

```text
Squash merge
```

`main` должен иметь чистую историю feature-level commits.



### 14.6. Repository settings — обязательная конфигурация

```text
Visibility: Private
Default branch: main
Allow squash merging: ON
Allow merge commits: OFF preferred
Allow rebase merge: optional/off preferred for team simplicity
Automatically delete head branches: ON
```

Для `main` по возможности включить ruleset/branch protection:

```text
Require pull request
Require 1 approval
Require conversation resolution
Require status checks
Block force pushes
Block deletion
```

Если техническая защита недоступна по тарифу, прямой push в `main` всё равно считается нарушением процесса.

### 14.7. Один Issue → одна короткоживущая branch

Не создавать долгоживущие персональные ветки. Ветка должна отвечать одной проверяемой задаче.

Ориентир размера PR:

```text
обычно < 400 meaningful changed lines
1 contract / 1 feature slice / 1 fix
```

Если PR нельзя адекватно review за 20–30 минут, его нужно попытаться разделить.


---

<a id="codeowners"></a>
## 15. CODEOWNERS и review

Пример `.github/CODEOWNERS`:

```text
/database/                              @depressedk1dd17
/frontend/src/features/map/             @depressedk1dd17
/frontend/src/features/freight/         @depressedk1dd17
/frontend/src/features/hazards/         @depressedk1dd17
/frontend/src/features/analytics/       @depressedk1dd17

/cpp-router/                            @Konsave1
/frontend/src/features/routing/         @Konsave1
/frontend/src/features/scenarios/       @Konsave1

/backend/                               @GOGSIM
/etl/                                   @GOGSIM
/ml/                                    @GOGSIM
/migrations/                            @GOGSIM @depressedk1dd17

/.github/                               @depressedk1dd17 @Konsave1 @GOGSIM
/infra/                                 @depressedk1dd17 @Konsave1 @GOGSIM
/compose.yml                            @depressedk1dd17 @Konsave1 @GOGSIM
```

Review matrix:

| Изменение | Primary owner | Минимальный reviewer |
|---|---|---|
| DB schema / SQL | №1 | №3 |
| Alembic migration | №3 | №1 |
| C++ routing | №2 | №3 |
| Map/analytics UI | №1 | №2 |
| Routing/scenario UI | №2 | №1 |
| Backend/API | №3 | №1 или №2 |
| ETL | №3 | №1 |
| ML | №3 | №1 |
| CI/infra | совместно | второй участник |

Правила review:

1. Нельзя пушить рабочие изменения напрямую в `main`.
2. Любая задача делается в отдельной ветке: `feat/...`, `fix/...`, `refactor/...`, `docs/...`.
3. После завершения создаётся Pull Request в `main`.
4. Для merge нужен минимум **1 approval от другого участника**.
5. Автор PR сам себе approval не ставит.
6. Все комментарии reviewer должны быть либо исправлены, либо обсуждены и закрыты.
7. Если CI красный — merge запрещён.
8. Основной способ merge — **Squash merge**.
9. После merge feature-ветка удаляется.

Предметные правила reviewer:

- **DB / PostgreSQL / PostGIS / SQL — участник №1.** PR обязательно смотрит **участник №3**, потому что №3 использует схему БД из Python/FastAPI/ETL. Проверяется совместимость схемы с backend, миграции, названия полей, типы данных, constraints и API-потребности.
- **C++ routing / Dijkstra / A* / graph logic — участник №2.** PR обязательно смотрит **участник №3**, потому что №3 отвечает за интеграцию C++ через pybind11 в Python backend. Проверяется публичный C++ contract, типы, обработка ошибок, формат входа/выхода и совместимость с Python binding.
- **Python / FastAPI / ETL / ML — участник №3.** PR смотрит **участник №1 или №2** в зависимости от затронутой части. Если PR связан с БД/ETL — предпочтителен review №1. Если PR связан с routing/pybind11 — предпочтителен review №2. Если это чистый API/ML — подходит любой из №1/№2.
- **Frontend №1 — карта / freight / hazards / analytics.** PR смотрит **участник №2**. Проверяется, что изменения не ломают общий frontend, shared-компоненты, routing UI и API types.
- **Frontend №2 — routing / scenario simulator / route comparison.** PR смотрит **участник №1**. Проверяется совместимость с картой, слоями, общими компонентами и визуальным стилем.

Короткая схема:

```text
№1 DB        → review №3
№2 C++       → review №3
№3 Python    → review №1 или №2
№1 Frontend  → review №2
№2 Frontend  → review №1
```

Главная цель — не формальное review, а проверка каждой границы между модулями тем участником, который реально будет использовать этот модуль дальше.

---

<a id="configuration"></a>
## 16. Конфигурация и secrets

### `.env` никогда не коммитится

В Git хранится только `.env.example`.

Пример:

```dotenv
APP_ENV=development

POSTGRES_DB=freight
POSTGRES_USER=freight
POSTGRES_PASSWORD=change_me
DATABASE_URL=postgresql+psycopg://freight:change_me@db:5432/freight

VITE_API_URL=http://localhost:8000/api/v1

DATA_ROOT=/app/data
MODEL_ROOT=/app/ml/artifacts
DEFAULT_DATA_PACK=us-gulf
```

Запрещено коммитить:

- `.env`;
- API tokens;
- DB passwords;
- SSH private keys;
- cloud credentials;
- `.pem`, `.key`;
- secrets в `compose.yml`.



### Дополнительные обязательные development settings

```dotenv
# Frontend data source
VITE_API_MODE=mock
VITE_API_URL=http://localhost:8000/api/v1

# Basemap is configurable; application must still render overlays with fallback style
VITE_MAP_STYLE_URL=

# Geospatial/bootstrap
DEFAULT_DATA_PACK=dev-mini
CONNECTOR_MAX_DISTANCE_M=25000

# Logging
LOG_LEVEL=INFO
```

`VITE_API_MODE`:

```text
mock → MSW/fixtures, backend не обязателен
real → FastAPI
```

Map provider/style не должен быть захардкожен в React components. Attribution выбранного basemap обязателен.


### GitHub Actions

CI secrets добавляются через GitHub repository settings.

### DB users — финальная цель

Не запускать production/staging backend под PostgreSQL superuser.

Целевые роли:

```text
migration_admin
etl_writer
app_readwrite
analytics_read
```

---

<a id="data"></a>
## 17. Данные и data packs

### Источники

| Source | Роль |
|---|---|
| BTS FAF6 | основной US freight O-D dataset |
| OSM / Geofabrik | road network |
| NOAA Storm Events | US historical hazards |
| FEMA OpenFEMA | disaster/severity proxy |
| GDACS | global/current hazard layer |
| Eurostat road_go | EU freight proof-of-concept |
| UN Comtrade | stretch enrichment, не road assignment truth |



### Data Pack 0 — `dev-mini` (обязательный bootstrap fixture)

`dev-mini` — синтетический маленький pack, который хранится в Git и работает без сети.

```text
data/sample/dev-mini/
├── manifest.yaml
├── road_nodes.csv
├── road_edges.csv
├── freight_zones.geojson
├── freight_flows.csv
├── hazards.geojson
└── expected-routes.json
```

Он не используется для научных выводов. Его единственная задача — deterministic development/testing.

### Manifest обязателен до ingest

Нельзя просто положить CSV/PBF в `data/raw` и начать импорт.

Manifest должен минимум фиксировать:

```yaml
name: us-gulf
version: 1
sources:
  - id: faf
    upstream_version: FAF6.0
    url: "..."
    sha256: "..."
    retrieved_at: "...Z"
spatial_scope: "..."
temporal_scope: "..."
```

URL/checksum заполняются фактическим provider run; README не дублирует меняющиеся upstream filenames.


### Data Pack A — Must-have

```text
US Gulf
├── Texas
├── Louisiana
├── Mississippi
└── Alabama
```

Опционально Florida.

Данные:

```text
FAF6 truck flows
OSM road graph
NOAA events
FEMA declarations
GDACS optional/current
```

### Data Pack B — International POC

```text
Rotterdam
    ↓
Netherlands
    ↓
Ruhr / Germany
    ↓
Frankfurt
```

Данные:

```text
Eurostat
OSM
GDACS
```

### Большие файлы

Не коммитить:

```text
data/raw/**
data/processed/**
*.osm.pbf
large *.csv
large *.parquet
ml/artifacts/**
*.pkl
*.joblib
```

В Git должны быть:

```text
data/manifests/**
data/sample/**
data/README.md
```

### Data manifest

Пример:

```yaml
name: us-gulf
sources:
  faf:
    version: FAF6.0
  osm:
    snapshot: "2026-09"
  noaa:
    years: [2010, 2025]
```

### Provenance обязателен

Каждый dataset release должен хранить минимум:

```text
source
upstream_version
retrieved_at
source_url
sha256
file_size
spatial_scope
temporal_scope
schema_version
```

---

<a id="database"></a>
## 18. База данных и миграции

### Executable schema source of truth

**Alembic migrations — единственная исполняемая история schema.** `database/ddl/` — design/reference SQL; SQLAlchemy metadata не должна расходиться с migration state.

### Schemas

```text
meta
core
analytics
ml
```

### Ключевые таблицы

#### `meta`

```text
meta.data_sources
meta.dataset_releases
meta.ingestion_runs
```

#### `core`

```text
core.countries
core.regions
core.freight_zones
core.commodities
core.commodity_mappings
core.transport_modes
core.freight_flows
core.road_nodes
core.road_edges
core.zone_connectors
core.corridors
core.corridor_edges
core.hazard_types
core.hazard_events
core.hazard_geometries
core.disaster_declarations
```

#### `analytics`

```text
analytics.od_route_assignments
analytics.od_route_edges
analytics.hazard_road_impacts
analytics.scenarios
analytics.scenario_edge_overrides
analytics.scenario_results
```

#### `ml`

```text
ml.models
ml.model_runs
ml.risk_predictions
ml.prediction_explanations
```

### Spatial conventions

Canonical storage:

```text
EPSG:4326
```

Для дорог заранее хранить:

```text
length_m
```

Основные spatial indexes:

```sql
CREATE INDEX ix_road_edges_geom
ON core.road_edges
USING GIST (geom);

CREATE INDEX ix_hazard_geometries_geom
ON core.hazard_geometries
USING GIST (geom);
```

### Spatial operations

```text
ST_Intersects
ST_DWithin
ST_Contains
ST_IsValid
```



### Metric distance convention

Хранение geometry:

```text
SRID 4326
```

Но meter calculations выполняются через `geography` или явно документированный projected CRS.

```sql
-- правильно для метров
ST_Distance(a.geom::geography, b.geom::geography)
```

`length_m` дорожного edge вычисляется при ingest и хранится как число в метрах, чтобы C++ не занимался GIS-проекциями.

### Time convention

Все domain timestamps:

```text
TIMESTAMPTZ + UTC
```

Колонки `created_at`, `retrieved_at`, `start_at`, `end_at`, `predicted_at` не должны быть timezone-naive.

### Zone connector MVP algorithm

Нормативные требования, version identity, unresolved statuses и ownership
зафиксированы в `contracts/zone-connector-v0.md`.

FAF/Eurostat zone не соединяется с OSM по `JOIN`.

MVP algorithm:

```text
zone polygon
    ↓
ST_PointOnSurface(zone.geom)
    ↓
nearest eligible road node
    ↓
distance <= CONNECTOR_MAX_DISTANCE_M ?
    ├── yes → create connector
    └── no  → unresolved connector + data-quality flag
```

Eligible road classes должны быть перечислены в config/data-pack manifest. Connector хранит:

```text
zone_id
road_node_id
method
connector_distance_m
source_release_id
validated
```

Manual override разрешён только как явная запись с `method='manual'`, а не скрытый hardcode.


### Materialized views — после Week 7

```text
analytics.mv_edge_freight_load
analytics.mv_region_freight_summary
analytics.mv_corridor_exposure
analytics.mv_hazard_summary
```

Не создаём materialized view «на всякий случай»: сначала измеряем запрос.

### Partitioning

Не использовать partitioning просто для демонстрации.

Кандидаты только после измерений:

```text
core.hazard_events RANGE(start_at)
ml.risk_predictions RANGE(predicted_at)
```

### Миграции

№1 определяет SQL design. №3 реализует Python/Alembic mechanics.

Создать migration:

```bash
uv run alembic revision -m "add road network"
```

Применить:

```bash
uv run alembic upgrade head
```

Текущая revision:

```bash
uv run alembic current
```

История:

```bash
uv run alembic history
```

Migration PR должен проходить:

```text
empty DB
  ↓
alembic upgrade head
  ↓
DB tests
  ↓
alembic downgrade -1
  ↓
alembic upgrade head
```

---

<a id="etl"></a>
## 19. ETL

Весь ETL — Python, owner №3.

### Provider interface

Каждый provider проходит pipeline:

```text
extract
  ↓
validate
  ↓
normalize
  ↓
load
  ↓
record provenance
```

### CLI convention

FAF:

```bash
uv run python -m etl.cli ingest faf \
  --manifest data/manifests/us-gulf.yaml
```

OSM:

```bash
uv run python -m etl.cli ingest osm \
  --manifest data/manifests/us-gulf.yaml
```

NOAA:

```bash
uv run python -m etl.cli ingest noaa \
  --from-year 2010 \
  --to-year 2025
```

FEMA:

```bash
uv run python -m etl.cli ingest fema
```

Route assignments:

```bash
uv run python -m etl.cli build-route-assignments \
  --data-pack us-gulf
```

Hazard impacts:

```bash
uv run python -m etl.cli compute-hazard-impacts \
  --data-pack us-gulf
```

### ETL Definition of Done

ETL task не Done, пока нет:

```text
extract
validation
normalization
load
provenance
idempotency/repeatability
tests
error reporting
```

Повторный запуск не должен бесконтрольно дублировать строки.

---

<a id="cpp-router"></a>
## 20. C++ Routing Engine

Owner: **№2**.

### Обязательные алгоритмы

```text
Dijkstra
A*
Risk-aware routing
Scenario rerouting
```



### Canonical Python ↔ C++ build system

Native extension собирается через:

```text
uv workspace
   ↓
cpp-router/pyproject.toml
   ↓
scikit-build-core
   ↓
CMake
   ↓
pybind11
   ↓
freight_router extension
```

Запрещено вручную копировать `.pyd/.so` в случайные директории как основной workflow.

Canonical verification:

```bash
uv sync --locked
uv run python -c "import freight_router; print(freight_router.__doc__)"
```

Windows использует ту же Python-команду после установки MSVC Build Tools.

### GraphLoader / GraphSnapshot contract

Python загружает road network один раз batch-операцией. C++ не выполняет SQL.

Чтобы не создавать миллионы Python `dict`, boundary принимает типизированные массивы/буферы:

```text
node_ids       int64[N]
node_lat       float64[N]
node_lon       float64[N]

edge_ids       int64[M]
edge_from      int64[M]
edge_to        int64[M]
edge_distance  float64[M]
edge_base_risk float32[M]
```

Road graph хранится как **directed graph**. One-way semantics кодируются наличием/отсутствием направленного edge, а не логикой внутри Dijkstra.

Metadata:

```text
data_pack_id
graph_version
network_release_id
node_count
edge_count
```

Критическое invariant:

```text
core.road_edges.id == C++ EdgeId
```

Иначе scenario/risk overlays становятся недетерминированными.

Public graph-loader API used by pybind11:

```cpp
Graph build_graph(const GraphSnapshot& snapshot);
```

`build_graph` validates the complete snapshot and returns an owning adjacency-list
`Graph`. Routing remains a separate operation: the binding calls
`dijkstra_shortest_path(graph, source, target)` after the graph has been built.
There is no second `build_router` API.

### Route geometry ownership

C++ возвращает ordered `edge_ids`. Python:

```text
edge_ids
→ order-preserving DB geometry fetch
→ merge/serialize LineString
→ REST GeoJSON
```

В REST response каждый `edge_id` сериализуется как decimal string; JSON number
для int64 ID не используется из-за ограничения `Number.MAX_SAFE_INTEGER` в
JavaScript.

C++ не зависит от GeoJSON.

### ML risk overlay contract

Python передаёт C++ компактный request-level overlay:

```text
EdgeId → float risk [0,1]
```

Если одновременно существует несколько активных predictions для edge, MVP агрегатор:

```text
max(probability)
```

Никакая ML metadata не нужна внутри C++.


### Base graph immutable

Нельзя в HTTP request делать:

```cpp
graph.disable_edge(edge_id);
```

Иначе изменение одного пользователя повлияет на других.

Используется request-specific overlay:

```cpp
struct ScenarioOverlay {
    std::unordered_set<EdgeId> blocked_edges;
    std::unordered_map<EdgeId, float> risk_overrides;
};
```

### Cost function

Не складываем метры и probability напрямую.

Используем:

```text
edge_cost = distance_m * (1 + risk_lambda * clamp(risk, 0, 1))
```

При:

```text
risk_lambda = 0
```

получаем обычный shortest path.

### Публичный C++ contract

Нормативный shortest-only v0 contract находится в
`contracts/route-result-v0.md`. Week 3 API:

```cpp
enum class RouteStatus {
    ok,
    invalid_source,
    invalid_target,
    unreachable,
};

struct RouteResult {
    RouteStatus status;
    std::vector<NodeId> nodes;
    std::vector<EdgeId> edges;
    std::optional<double> distance_m;

    bool found() const noexcept;
};

RouteResult dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target
);
```

Risk-aware metrics, `Strategy` и `ScenarioOverlay` добавляются следующей
версией контракта на соответствующих неделях; значения v0 не меняют смысл.

Week 5–6 extension зафиксирован в `contracts/route-result-v1.md`: активный
`RiskField`, distance-weighted/max risk metrics, `expanded_nodes` и публичный
`astar_shortest_path`. A* использует admissible scaled Haversine heuristic и
обязан возвращать тот же оптимум по distance, что и Dijkstra.

### pybind11

Python не вызывает C++ для каждого edge.

Правильно:

```text
Python passes route request / risk overlay
              ↓
C++ runs full algorithm
              ↓
Python receives compact result
```

### Graph loading

Не читать edge из PostgreSQL внутри каждого Dijkstra/A* шага.

```text
application startup
      ↓
load graph snapshot / DB graph
      ↓
construct adjacency representation
      ↓
keep router in memory
```

### Обязательные tests

```text
shortest_path_simple
source_equals_target
disconnected_graph
one_way_edge
astar_matches_dijkstra
blocked_edge_reroutes
all_paths_blocked
risk_lambda_zero
high_risk_edge_avoided
scenario_isolation
invalid_node
```

---

<a id="backend"></a>
## 21. Python Backend / FastAPI

Owner: **№3**.

### API prefix

```text
/api/v1
```

### Backend не содержит SQL «где попало»

```text
api endpoint
    ↓
service
    ↓
repository / integration adapter
```

### Router startup

```text
FastAPI startup
   ↓
load active graph(s)
   ↓
construct C++ Router
   ↓
store in app state / router registry
```

Для двух packs:

```text
router_registry["us-gulf"]
router_registry["eu-rhine"]
```



### Standard API error envelope

Все контролируемые ошибки имеют один shape:

```json
{
  "error": {
    "code": "ROUTE_NOT_FOUND",
    "message": "No route exists for the selected nodes.",
    "details": {},
    "request_id": "..."
  }
}
```

`code` — стабильный machine-readable identifier. Frontend не должен парсить human message.

Минимальные codes:

```text
VALIDATION_ERROR
DATA_PACK_NOT_FOUND
ENTITY_NOT_FOUND
ROUTE_NOT_FOUND
SCENARIO_INVALID
ROUTER_NOT_READY
MODEL_NOT_READY
DEPENDENCY_NOT_READY
INTERNAL_ERROR
```

### Request ID и logging

Каждый HTTP request получает `request_id`. Логи должны содержать минимум:

```text
timestamp UTC
level
request_id
method
path
status
latency_ms
```

Не логировать secrets и полные огромные GeoJSON payloads.


### Error handling

Нужно различать:

```text
400 invalid input
404 entity/data pack not found
409 invalid scenario state
422 validation error
503 dependency not ready
500 unexpected server error
```

Не возвращать сырые Python traceback пользователю.

---

<a id="ml"></a>
## 22. Machine Learning

Owner: **№3**.

### Корректная постановка задачи

Мы **не утверждаем**, что предсказываем фактическую задержку конкретного грузовика.

Target называется:

```text
high_impact_proxy
```

или аналогично явно proxy-based.

### Unit of observation

```text
hazard_event × impacted region/road segment
```



### Target definition freeze — не позже конца Week 3

До начала Week 6 в `docs/ml/target-definition.md` должны быть явно записаны:

```text
unit_of_observation
positive_label_rule
negative_label_rule
observation_time
feature_cutoff_time
excluded_leakage_fields
known_biases
```

Если target построен на FEMA declaration / damage threshold, эти же post-event величины не могут одновременно использоваться как predictive features.

### ML → edge risk materialization

Router не вызывает sklearn/XGBoost во время каждого Dijkstra step.

Правильная цепочка:

```text
feature materialization
→ model inference
→ probability [0,1]
→ ml.risk_predictions
→ Python aggregates active predictions by edge
→ compact EdgeId→risk overlay
→ one C++ route call
```

Для MVP multiple predictions на одном edge агрегируются через `max(probability)`.

Prediction обязательно содержит:

```text
edge_id or resolvable impacted entity
model_version
feature_snapshot/version
predicted_at
valid_from/valid_to or explicit scenario time
probability
```


### Feature groups

Hazard:

```text
hazard_type
severity_normalized
duration_hours
geometry_area_km2
overlap_length_m
month
season
```

Network:

```text
highway_class
edge_length_m
bridge
tunnel
network_degree
alternative_route_count
corridor_membership
```

Freight:

```text
annual_tonnage_on_edge
annual_value_on_edge
commodity_diversity
top_commodity_share
flow_count
```

Historical:

```text
event_count_region_365d
event_count_region_5y
historic_same_hazard_count
```

### Модели

```text
Dummy baseline
    ↓
Logistic Regression
    ↓
Random Forest
    ↓
XGBoost
```

### Split

Не делать случайный row-level split для событий.

Использовать temporal/group-aware split:

```text
older events → train
newer events → validation
latest complete events → test
```

### Leakage

Если label построен из FEMA/damage threshold, нельзя передавать ту же величину в features.

### Метрики

Главные:

```text
PR-AUC
Precision
Recall
F1
ROC-AUC
Brier score
Calibration
```

Threshold выбирается по validation, не автоматически `0.5`.

### SHAP

SHAP объясняет:

> почему **модель** дала prediction,

а не доказывает причинность реального события.

### Reproducibility

Для каждого model run сохранять:

```text
model_version
git_commit_sha
dataset_release_ids
feature_schema_version
training_config_hash
random_seed
lockfile hash
metrics
artifact path/hash
started_at
finished_at
```

### Команды

```bash
uv run python -m ml.training.build_dataset \
  --config ml/configs/us-gulf.yaml

uv run python -m ml.training.train \
  --config ml/configs/xgb.yaml

uv run python -m ml.evaluation.evaluate \
  --model latest

uv run python -m ml.evaluation.explain \
  --model latest
```

---

<a id="frontend"></a>
## 23. Frontend

### Stack

```text
React
TypeScript
Vite
MapLibre GL JS
```



### Shared frontend foundation — фиксируем до первой feature

Оба frontend-разработчика используют один foundation:

```text
React Router             pages/navigation
TanStack Query           server state/loading/cache
native fetch wrapper     HTTP
openapi-typescript       generated API types
MSW                      mock mode
MapLibre GL JS           map
Recharts                 analytics charts
Vitest + RTL             tests
```

Не добавлять Redux/Zustand/Axios/другую chart/map library только потому, что она привычнее. Добавление — через Issue + review.

### API client ownership

Shared code:

```text
frontend/src/api/
├── client.ts
├── generated/           # generated, do not hand-edit
├── mocks/
└── handlers.ts
```

Изменения shared API foundation требуют review №1 и №2.

### Mock/real switch

```dotenv
VITE_API_MODE=mock
```

Modes:

```text
mock → MSW serves contracts/examples fixtures
real → requests go to VITE_API_URL
```

UI model не меняется при переключении.

### Type generation

После изменения OpenAPI:

```bash
cd frontend
npm run api:types
npm run typecheck
```

Generated files не редактируются вручную.

### Basemap strategy

Basemap/style задаётся конфигурацией:

```text
VITE_MAP_STYLE_URL
```

Требования:

```text
provider attribution visible
no provider-specific code in feature components
fallback neutral/blank style if provider unavailable
freight/hazard/route overlays still render without external basemap
```

Финальная защита не должна падать только потому, что внешний tile provider недоступен.


### Ownership

№1:

```text
Map
Freight layers
Hazard layers
Analytics panels
Commodity charts
Data pack selector
```

№2:

```text
Route planner
Shortest/Safe comparison
Scenario simulator
Road selection
Route metrics
```

### Frontend никогда не обращается к DB напрямую

```text
React
  ↓
FastAPI
  ↓
DB / ML / C++
```

### Работа до готовности backend

Frontend использует versioned fixture/mock JSON:

```text
frontend/src/api/mocks/
├── hazards.json
├── freight-summary.json
├── route-comparison.json
└── risk-prediction.json
```

Когда endpoint готов — mock переключается на real API без изменения UI data model.

### Карта

MVP:

```text
bbox-limited GeoJSON
simplified geometries
aggregated freight/corridor layers
```

Запрещено отправлять браузеру весь OSM road graph одним GeoJSON.

Vector tiles/MVT — только если Week 10+ profiling докажет необходимость.

### Каждый screen обязан иметь

```text
loading state
error state
empty state
success state
```

Никаких hardcoded demo numbers после Week 8.

---

<a id="api"></a>
## 24. API contracts



### API Source of Truth

После Week 1 контракт определяется так:

```text
Pydantic request/response models
        ↓
FastAPI-generated OpenAPI
        ↓
openapi-typescript
        ↓
frontend generated types
```

Запрещено поддерживать вручную независимые TypeScript interface и Pydantic model с одинаковым смыслом.

`contracts/examples/**` — примеры payload, а не второй schema source of truth.

### Bootstrap example: API error

```json
{
  "error": {
    "code": "ROUTE_NOT_FOUND",
    "message": "No route exists for the selected origin and destination.",
    "details": {
      "data_pack": "dev-mini"
    },
    "request_id": "bootstrap-example"
  }
}
```

### Bootstrap example: risk prediction

```json
{
  "entity_type": "road_edge",
  "entity_id": 42,
  "probability": 0.81,
  "model_version": "baseline-v1",
  "predicted_at": "2026-09-15T15:00:00Z",
  "top_factors": [
    {"feature": "hazard_severity", "contribution": 0.19},
    {"feature": "annual_tonnage_on_edge", "contribution": 0.11}
  ]
}
```

### Bootstrap example: route comparison

```json
{
  "shortest": {
    "edge_ids": ["10", "11", "12"],
    "distance_m": 12000,
    "weighted_risk": 0.72,
    "max_edge_risk": 0.81,
    "geometry": {"type": "LineString", "coordinates": []}
  },
  "safest": {
    "edge_ids": ["10", "20", "21", "12"],
    "distance_m": 14800,
    "weighted_risk": 0.24,
    "max_edge_risk": 0.31,
    "geometry": {"type": "LineString", "coordinates": []}
  },
  "graph_version": "dev-mini-v1",
  "risk_version": "baseline-v1"
}
```


### Core endpoints

| Method | Endpoint | Назначение |
|---|---|---|
| GET | `/health/live` | process health |
| GET | `/health/ready` | readiness |
| GET | `/api/v1/data-packs` | packs |
| GET | `/api/v1/regions` | regions |
| GET | `/api/v1/commodities` | commodity dictionary |
| GET | `/api/v1/freight/flows` | map/filtered flows |
| GET | `/api/v1/freight/summary` | aggregated analytics |
| GET | `/api/v1/hazards` | bbox/time/type filter |
| GET | `/api/v1/hazards/{id}` | hazard details |
| GET | `/api/v1/hazards/{id}/exposure` | exposed freight |
| GET | `/api/v1/corridors` | corridor layer |
| GET | `/api/v1/corridors/{id}` | corridor analytics |
| GET | `/api/v1/risk/corridors/{id}` | latest risk |
| POST | `/api/v1/risk/predict` | inference |
| POST | `/api/v1/routes/compare` | shortest + safe |
| POST | `/api/v1/scenarios` | create scenario |
| GET | `/api/v1/scenarios/{id}` | scenario state |
| POST | `/api/v1/scenarios/{id}/route` | route under scenario |
| DELETE | `/api/v1/scenarios/{id}` | delete scenario |

### Route request

```json
{
  "data_pack": "us-gulf",
  "origin": {"lat": 29.7604, "lon": -95.3698},
  "destination": {"lat": 29.9511, "lon": -90.0715},
  "risk_lambda": 2.0,
  "scenario_id": null
}
```

### Route response — conceptual

```json
{
  "shortest": {
    "distance_m": 0,
    "weighted_risk": 0,
    "max_edge_risk": 0,
    "geometry": {
      "type": "LineString",
      "coordinates": []
    }
  },
  "safest": {
    "distance_m": 0,
    "weighted_risk": 0,
    "max_edge_risk": 0,
    "geometry": {
      "type": "LineString",
      "coordinates": []
    }
  },
  "graph_version": "..."
}
```

### Risk prediction

Frontend не отправляет сырой vector features.

Пользователь отправляет domain references:

```json
{
  "corridor_id": 318,
  "hazard_event_id": 123456,
  "prediction_time": "2026-09-15T15:00:00Z"
}
```

Backend сам materializes features.

### Contract-first правило

При изменении API:

1. обновить Pydantic model / OpenAPI;
2. обновить mock fixture;
3. обновить frontend types;
4. обновить tests;
5. только потом merge.

---

<a id="testing"></a>
## 25. Тестирование



### Bootstrap sanity checks — с Week 0

До появления реальных feature tests CI должен проверять хотя бы:

```text
README/repository files exist
Python dependencies resolve
CMake configures and one smoke test passes
frontend npm ci + typecheck/build passes
PostGIS starts
contracts/examples are valid JSON
no tracked .env / private key / oversized raw dataset
```

### Contract tests

С Week 2 fixtures должны валидироваться против FastAPI/OpenAPI contract.

Цель:

```text
backend changed response
        ↓
fixture mismatch / generated frontend type mismatch
        ↓
CI fails before merge
```


### Testing pyramid

```text
many unit tests
      ↓
fewer integration tests
      ↓
small number E2E smoke tests
```

### Python

```bash
uv run pytest backend/tests etl/tests ml/tests
```

Coverage:

```bash
uv run pytest --cov=backend --cov=etl --cov=ml
```

Lint:

```bash
uv run ruff check backend etl ml
uv run ruff format --check backend etl ml
```

### C++

```bash
cmake -S cpp-router -B build/cpp-router
cmake --build build/cpp-router --parallel
ctest --test-dir build/cpp-router --output-on-failure
```

### Frontend

```bash
cd frontend
npm run lint
npm run typecheck
npm test -- --run
npm run build
```

### DB tests

Обязательно проверять:

```text
FK integrity
CHECK constraints
duplicates
NULL rules
ST_IsValid
spatial intersection fixtures
route assignment integrity
materialized view refresh
empty-DB migration
```

### Integration test к Week 8

Минимальный smoke:

```text
PostGIS ready
  ↓
migrations applied
  ↓
sample data loaded
  ↓
FastAPI starts
  ↓
C++ router callable
  ↓
route endpoint works
  ↓
ML inference returns [0,1]
```

---

<a id="cicd"></a>
## 26. CI/CD

PR pipeline:

Week 0 минимально запускает `repository-sanity`, `python-bootstrap`, `cpp-bootstrap`, `frontend-bootstrap`, `db-bootstrap`. По мере появления модулей jobs усиливаются, а не заменяются ручной проверкой.


```text
repository sanity
├── secret/file-size checks
├── Python lint/tests
├── C++ build/tests
├── frontend lint/typecheck/tests/build
├── PostGIS migrations/tests
├── ML feature/training smoke
└── integration smoke (mandatory from Week 8)
```

### Merge gates

После Week 8 PR нельзя merge, если любой required CI job красный.

### Suggested GitHub Actions jobs

```text
python-lint
python-tests
cpp-build-test
frontend
db-migrations
integration
docker-build
benchmark         # informational
```

### Main

```text
green CI
   ↓
Docker image build
   ↓
optional private GHCR
   ↓
staging/demo deploy
```

---

<a id="weekly-rhythm"></a>
## 27. Недельный ритм команды

### Понедельник

30–45 минут всей командой:

1. открыть milestone текущей недели;
2. проверить прошлый checkpoint;
3. создать/актуализировать Issues;
4. зафиксировать API/DB/C++ contracts;
5. каждому создать свои feature branches;
6. определить Friday demo.

### Вторник–среда

Основная разработка.

К середине недели обязательно:

- хотя бы один маленький PR от каждого участника;
- mocks/stubs опубликованы;
- критические blockers вынесены в Issue;
- никто не ждёт «когда другой закончит весь модуль».

### Четверг

Integration day:

- подтянуть `main`;
- пройти contracts;
- проверить совместную сборку;
- исправить interface mismatches;
- не начинать большие новые функции.

### Пятница

1. green CI;
2. integration checkpoint;
3. demo 5–15 минут;
4. записать результат/benchmark/screenshots;
5. merge завершённых PR;
6. создать carry-over issues только если task действительно не завершён.

---

<a id="semester-plan"></a>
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
## 29. Контрольные точки

### Week 4

```text
FAF
 ↓
PostgreSQL/PostGIS

OSM
 ↓
road graph
 ↓
C++ Dijkstra
 ↓
FastAPI
 ↓
React Map
```

### Week 8 — MVP

```text
US Gulf
freight
hazards
ML risk
shortest route
safe route
```

### Week 10 — International

```text
Eurostat
OSM Europe
GDACS
same core/API/UI/router
```

### Week 12 — Product integration

```text
ML + SHAP + C++ + Scenario Simulator
```

### Week 16

```text
reproducible release + defense
```

---

<a id="definition-of-done"></a>
## 30. Definition of Done



### До начала любой feature — Bootstrap DoD

```text
branch created from fresh main
Issue exists
contract/fixture exists if another module consumes the work
local relevant tests green
no direct main work
```


### Для №1 — DB task

Task не Done, пока:

```text
schema/SQL design exists
migration exists
constraints exist
real data tested
index decision explained
query is actually consumed by API
DB test exists
```

### Для №1 — frontend

```text
no hardcoded analytics
loading state
empty state
error state
real API or versioned contract mock
```

### Для №2 — routing

```text
implementation
unit tests
unreachable/invalid handling
Python-callable public API
benchmark where relevant
```

### Для №2 — frontend

Route UI считается Done только если результат в интеграционной ветке приходит:

```text
C++ → pybind11 → FastAPI → React
```

а не из локального hardcoded mock.

### Для №3 — ETL

```text
extract
validate
normalize
load
provenance
repeatability
error handling
tests
```

### Для №3 — ML

```text
dataset/version known
baseline exists
final candidate exists
metrics exist
leakage audit done
artifact saved
metadata saved
inference works
```

### Для №3 — API

```text
Pydantic validation
error handling
OpenAPI contract
tests
no DB internals leaked to frontend
```

### Общий DoD

```text
PR reviewed
CI green
README/docs updated if workflow changed
no secret/data artifact accidentally committed
Friday demo path not broken
```

---

<a id="performance"></a>
## 31. Performance

### №1

Сравнить:

```text
hazard → affected roads → freight exposure
```

До/после:

```text
GiST
indexes
materialized view
query rewrite
```

Фиксировать `EXPLAIN ANALYZE`.

### №2

Фиксировать:

```text
graph nodes
graph edges
Dijkstra median/P95
A* median/P95
expanded nodes
memory
```

### №3

Фиксировать:

```text
ETL rows/sec
ML batch rows/sec
API median/P95 local latency
feature generation time
```

Не ставим искусственный performance SLA без измерений.

---

<a id="backup"></a>
## 32. Backup / Restore

### Создать backup внутри DB container

```bash
mkdir -p backups
docker compose exec db \
  pg_dump -U freight -d freight -Fc \
  -f /tmp/freight.dump

docker compose cp db:/tmp/freight.dump ./backups/freight.dump
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force backups | Out-Null
docker compose exec db pg_dump -U freight -d freight -Fc -f /tmp/freight.dump
docker compose cp db:/tmp/freight.dump ./backups/freight.dump
```

### Restore rehearsal

Проводится на Week 14 минимум один раз в чистую database.

Общий принцип:

```text
backup exists
   ↓
empty database
   ↓
restore
   ↓
health ready
   ↓
integration smoke
```

Backup, который никто не пробовал восстановить, не считается проверенным backup.

---

<a id="release"></a>
## 33. Release process

Рекомендуемые tags:

```text
v0.4.0   Week 4 vertical slice
v0.8.0   Week 8 MVP
v0.10.0  Week 10 international POC
v0.12.0  Week 12 feature freeze
v1.0.0-rc1 Week 16 rehearsal
v1.0.0   final defense release
```

Перед release:

```bash
git switch main
git pull --ff-only origin main
```

Checklist:

- CI green;
- clean Docker build;
- migrations from empty DB;
- demo bootstrap;
- route smoke;
- model loaded;
- no live third-party API dependency for defense;
- backup exists;
- README verified.

Создание tag выполняется только после командного согласования.

---

<a id="non-goals"></a>
## 34. Что сознательно НЕ делаем

До стабильного MVP и без отдельного ADR не добавляем:

```text
microservices
Kubernetes
Kafka
RabbitMQ
Celery
Redis
GraphQL
Neo4j
service mesh
PostgreSQL replication
real-time GPS truck tracking
GNN
Transformer
LSTM
full planet OSM
full global freight assignment
```

### Stretch goals после стабильного Must-have

```text
object storage
Prometheus metrics
OpenTelemetry
MLflow
Redis cache
vector tile server
PgBouncer
gRPC router
Kubernetes manifests
UN Comtrade enrichment
```

---

<a id="troubleshooting"></a>
## 35. Troubleshooting



### `uv sync` succeeds but `import freight_router` fails

Проверить:

```text
cpp-router/pyproject.toml uses scikit-build-core
pybind11 is build dependency
CMake target/module name matches freight_router
MSVC/Xcode compiler is available
Python version is exactly the workspace version
```

После изменения native build config выполнить clean reinstall согласно project package configuration; не копировать `.pyd/.so` вручную как постоянное решение.

### Frontend unexpectedly calls real backend

Проверить:

```text
VITE_API_MODE=mock
MSW worker initialized in development
contracts/examples files available
browser console has no MSW initialization error
```


### Docker daemon not running

Проверка:

```bash
docker info
```

Если ошибка — запустите Docker Desktop.

### Port 5432 already in use

macOS:

```bash
lsof -i :5432
```

Windows:

```powershell
Get-NetTCPConnection -LocalPort 5432 -ErrorAction SilentlyContinue
```

Либо остановите локальный PostgreSQL, либо измените host port в dev compose override.

### Port 8000/8080 already in use

Аналогично проверить процесс и освободить порт.

### `freight_router` cannot be imported

Проверить:

```text
C++ build completed
pybind11 installed in same Python environment
compiled module is on Python path/package
Python version matches build
```

Пересобрать:

```bash
rm -rf build/cpp-router
cmake -S cpp-router -B build/cpp-router
cmake --build build/cpp-router --parallel
```

Windows:

```powershell
Remove-Item -Recurse -Force build\cpp-router -ErrorAction SilentlyContinue
cmake -S cpp-router -B build/cpp-router
cmake --build build/cpp-router --config Debug --parallel
```

### Alembic DB is out of date

```bash
uv run alembic current
uv run alembic heads
uv run alembic upgrade head
```

### После изменения schema всё сломалось локально

Если данные не нужны:

```bash
docker compose down -v
docker compose up -d db
uv run alembic upgrade head
```

### Blank MapLibre map

Проверить:

```text
VITE_API_URL
browser console
network requests
MapLibre CSS loaded
API CORS
GeoJSON geometry validity
```

### External API unavailable

Defense/demo **не должен зависеть от live API**.

Использовать зафиксированный snapshot в локальном demo bootstrap.

### Windows line-ending problems

```text
Line endings are controlled by repository .gitattributes.
```

Не форматировать весь репозиторий одной случайной заменой CRLF/LF и не переопределять project policy глобальным Git config без причины.

### Merge conflict

1. Не паниковать и не делать новый branch из конфликтующего branch.
2. Обновить `main`.
3. Rebase/merge только свою ветку.
4. Разрешить конфликт вручную.
5. Запустить tests.
6. Проверить `git diff` до commit.

---

<a id="defense"></a>
## 36. Сценарий финальной защиты

### Перед защитой

```bash
git checkout v1.0.0-rc1
docker compose up -d --build
```

Проверить:

```bash
curl http://localhost:8000/health/ready
```

### Демонстрация №1 — Database / PostGIS / Analytics

1. Открыть US Gulf.
2. Включить freight layer.
3. Включить hazard layer.
4. Выбрать hazard.
5. Показать affected roads.
6. Показать exposed tonnage/value/commodities.
7. Показать короткий `EXPLAIN ANALYZE` before/after.

Тезис:

> БД — не пассивное хранилище: spatial relations и exposure analytics реально выполняются PostgreSQL/PostGIS.

### Демонстрация №2 — C++ Routing

1. Houston → New Orleans.
2. Shortest route.
3. Safe route.
4. Показать distance↑ / risk↓.
5. Объяснить cost function.
6. Scenario Simulator: block road.
7. C++ rebuilds route.
8. Dijkstra vs A* benchmark.

Тезис:

> C++ является самостоятельным вычислительным ядром, а не формальной вставкой языка.

### Демонстрация №3 — Python / ETL / ML

1. Показать dataset provenance.
2. Показать risk prediction.
3. SHAP top features.
4. Показать model metrics.
5. Показать, что prediction превращается в edge risk и реально меняет C++ route.

Тезис:

> ML не живёт отдельно в Notebook — он встроен в продуктовый pipeline.

### Общий финал

Переключиться:

```text
US Gulf → Europe
```

Построить Rotterdam → Frankfurt.

Показать:

```text
same frontend
same REST API
same PostgreSQL core
same C++ router
new provider/data pack
```

---

<a id="adr"></a>
## 37. ADR — архитектурные решения

Каждое крупное изменение архитектуры фиксируется в `docs/adr/`.

Рекомендуемые ADR:

```text
0001-modular-monolith.md
0002-postgresql-source-of-truth.md
0003-pybind11-over-router-microservice.md
0004-meta-core-analytics-ml-schema-boundaries.md
0005-provider-abstraction.md
0006-od-route-assignment.md
0007-risk-aware-cost-function.md
0008-immutable-scenario-overlay.md
0009-geojson-first-vector-tiles-later.md
0010-ml-high-impact-proxy.md
0011-no-redis-celery-in-mvp.md
0012-demo-snapshot-no-live-api-dependency.md
0013-alembic-executable-schema-source-of-truth.md
0014-cpp-python-build-with-scikit-build-core.md
0015-graph-snapshot-contract.md
0016-route-geometry-owned-by-python.md
0017-edge-risk-aggregation-contract.md
0018-utc-time-convention.md
0019-zone-connector-mvp-algorithm.md
0020-openapi-generated-frontend-types.md
```

ADR template:

```markdown
# ADR-XXXX: Title

## Status
Accepted / Proposed / Superseded

## Context

## Decision

## Alternatives considered

## Consequences

## Date
```

---

<a id="links"></a>
## 38. Полезные ссылки

### Данные

- BTS Freight Analysis Framework: https://www.bts.gov/faf
- FHWA FAF: https://ops.fhwa.dot.gov/freight/freight_analysis/faf/
- NOAA Storm Events: https://www.ncei.noaa.gov/stormevents/
- FEMA OpenFEMA: https://www.fema.gov/openfema-data-page/disaster-declarations-summaries-v2
- GDACS: https://www.gdacs.org/
- OpenStreetMap: https://www.openstreetmap.org/
- Geofabrik extracts: https://download.geofabrik.de/
- Eurostat: https://ec.europa.eu/eurostat/

### Основной stack

- PostgreSQL: https://www.postgresql.org/
- PostGIS: https://postgis.net/
- FastAPI: https://fastapi.tiangolo.com/
- SQLAlchemy: https://www.sqlalchemy.org/
- Alembic: https://alembic.sqlalchemy.org/
- pybind11: https://pybind11.readthedocs.io/
- React: https://react.dev/
- MapLibre GL JS: https://maplibre.org/maplibre-gl-js/docs/
- scikit-learn: https://scikit-learn.org/
- XGBoost: https://xgboost.readthedocs.io/
- SHAP: https://shap.readthedocs.io/
- Docker Compose: https://docs.docker.com/compose/

---

## Последнее правило

Проект считается успешным не тогда, когда три человека сделали три независимых учебных работы:

```text
№1 — база
№2 — C++ программа
№3 — ML notebook
```

а только когда работает одна цепочка:

```text
real data
  ↓
ETL
  ↓
PostgreSQL/PostGIS
  ↓
spatial exposure + ML risk
  ↓
C++ routing
  ↓
FastAPI
  ↓
React/MapLibre
  ↓
user-visible result
```

**Каждая неделя должна приближать именно эту общую цепочку к рабочему состоянию.**
