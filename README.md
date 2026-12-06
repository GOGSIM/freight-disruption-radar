# Freight Disruption Radar

Карта грузопотоков, дорожных угроз и направленных маршрутов. Приложение сравнивает кратчайший маршрут с маршрутом с учётом риска, позволяет перекрывать рёбра, сохранять сценарии и просматривать аналитику источников.

Единый интерфейс: **Маршрут · Сценарии · Аналитика**, три территории: **Демо · Хьюстон · Европа**. Backend — FastAPI, маршрутизатор — C++20/pybind11, данные — PostgreSQL/PostGIS, карта — MapLibre GL, frontend — ES modules.

## Быстрый запуск

Нужен запущенный **Docker с Compose** (`docker compose`, поддержка `--wait` и `--wait-timeout`). В Docker Desktop выберите Linux containers. Python, uv, Node.js, CMake и компилятор на компьютере для этого запуска не нужны.

Из корня клона выполните **одну команду**:

| Система | Полный запуск |
|---|---|
| Windows / PowerShell | `.\radar.cmd` |
| Linux / macOS | `sh ./radar.sh` |

Launcher собирает образы, ждёт PostGIS, выполняет миграции и повторяемый bootstrap, запускает API/frontend, получает и проверяет закреплённые EU-источники, импортирует аналитику и проверяет приложение через nginx. Только после успешных проверок печатает **Ready** и фактический адрес сайта, по умолчанию **[http://localhost:8080/](http://localhost:8080/)**.

Первая сборка требует интернета для образов и зависимостей. Это может занять несколько минут; повторный запуск использует Docker cache, существующую БД и проверенные исходные данные.

### Доступ к EU-источникам

Полный запуск получает `w15-eu-sources.zip` из закреплённого GitHub release. Для закрытого репозитория при первой загрузке нужен `GITHUB_TOKEN` с правом **Contents: read**. Например, в PowerShell это две команды:

```powershell
$env:GITHUB_TOKEN = Read-Host 'GitHub token'
.\radar.cmd
```

В Linux/macOS экспортируйте `GITHUB_TOKEN` перед `sh ./radar.sh`. Токен передаётся только одноразовому загрузчику источников; API и frontend его не получают. После получения источники кешируются в Docker volumes, поэтому повторная загрузка не требует токена. Не сохраняйте токен в Git.

Альтернатива без GitHub-токена: положите готовый архив **`w15-eu-sources.zip`** в **`data/processed/quickstart/`** и выполните обычный запуск. Архив и каждый его файл проверяются по закреплённым size/SHA-256; произвольный или изменённый ZIP не принимается. Идентичность архива — в [manifest](contracts/data-packs/eu-nl-de-be-2024/demo-archive.json).

### Запуск без закрытого архива

```powershell
.\radar.cmd basic
```

Или `sh ./radar.sh basic`. Работают Демо, синтетический ML, сценарии и дорожные графы Houston/EU. Этот режим не импортирует EU-аналитику; при её отсутствии интерфейс честно показывает недоступность. Для полного импорта затем запустите обычный launcher с архивом или доступом к release.

Если полный импорт завершился ошибкой, launcher возвращает ненулевой код и **не объявляет полный запуск успешным**. Уже запущенные сервисы и БД сохраняются: исправьте доступ/архив и повторите ту же команду.

### Ежедневные команды

| Действие | Windows | Linux/macOS |
|---|---|---|
| Полный запуск / повторный запуск | `.\radar.cmd` | `sh ./radar.sh` |
| Базовый запуск | `.\radar.cmd basic` | `sh ./radar.sh basic` |
| Проверить frontend, API, БД и native маршрут | `.\radar.cmd check` | `sh ./radar.sh check` |
| Дополнительно проверить полный EU import | `.\radar.cmd check-full` | `sh ./radar.sh check-full` |
| Контейнеры и их состояния | `.\radar.cmd status` | `sh ./radar.sh status` |
| Последние логи | `.\radar.cmd logs` | `sh ./radar.sh logs` |
| Остановить с сохранением данных | `.\radar.cmd stop` | `sh ./radar.sh stop` |

Все команды работают с одним Compose project **`freight-radar`**. `stop` сохраняет БД и кеш EU-источников. Launcher не удаляет volumes. Для отдельных стендов задайте `FDR_PROJECT` в окружении; последующие команды выполняйте с тем же значением.

Существующий `docker compose up -d --build` остаётся доступен как низкоуровневый базовый запуск. Он использует другой project: не запускайте два проекта на одних host-портах. Для нового быстрого запуска используйте launcher последовательно.

## Что показать в приложении

1. **Демо → Маршрут → «Заполнить проверенный учебный пример A → Б» → «Построить маршрут».** При стандартной policy используются ID `1 → 6`: кратчайший путь **3 км**, с учебным ML-риском — **3,6 км**.
2. **Сценарии:** добавьте перекрытие направленного ребра `101`, сохраните и рассчитайте. Сравните исходный и изменённый маршрут; откройте ссылку на сохранённый результат. Правки создают новую копию сценария.
3. **Аналитика → Демо:** выберите согласованный снимок БД и нажмите «Показать снимок». Проверьте таблицу, источники и **150 000 т**.
4. **Аналитика → Европа** после полного запуска: **44 000 т**, фильтр Food — **13 000 т**, GISCO-границы и три GDACS-события. Стоимость неизвестна, EU ML недоступен.
5. **Хьюстон:** закреплённая дорожная сеть центра города. Демо-аналитика и синтетическая модель в реальный Houston не подставляются.

Неизменяемый сохранённый результат читается без нового расчёта. Swap требует нового расчёта; недостижимый путь показывается явно. Рисование полигона имеет отдельные «Замкнуть» и «Отмена», включая мобильную раскладку.

## Наборы данных и ограничения

| Территория | Дороги / сценарии | Аналитика и ML |
|---|---|---|
| `dev-mini` | 6 узлов, 12 направленных рёбер; учебные перекрытия и risk override | Синтетические грузы, события и ML; демонстрация, не реальные оценки риска |
| `osm-houston-downtown` | Закреплённый OSM downtown extract | Реальные freight/hazard analytics и отдельная ML-модель для этого графа не приняты |
| `eu-nl-de-be-2024` | Major-road corridor NL–DE: 162 787 направленных переходов; shortest routing | После импорта — Eurostat/GISCO/GDACS; стоимость `NULL`, EU ML не принят |

EU-грузы — перевозки **бельгийских операторов NL → DE**, а не весь поток между странами. GDACS показан центроидами, не контурами затопления. ID европейского ребра обозначает направленный router transition; его блокировка не равна закрытию всей физической дороги.

**Адресный поиск и координаты включаются отдельно.** По умолчанию `GEOCODING_PROVIDER=off` и `ROUTING_ENDPOINT_POLICIES_JSON=[]`: маршруты по ID доступны, Photon и координатный snap не активируются launcher автоматически. Отсутствие test policy не обходится fallback-привязкой. Чтобы подключить их осознанно в изолированной среде, используйте [руководство geocoding/capabilities/resolve](docs/api/geocoding.md).

Исходная координата проверяется по включительному bbox **до** проверки snap distance. Привязанный узел и маршрут могут выходить за bbox; граф по bbox не обрезается. Автомобильные въезды, ограничения HGV и время поездки не подтверждены.

Карта использует внешние OSM-тайлы: им нужен интернет. Отказ подложки не заменяет данные маршрута. Первое открытие большого EU-графа зависит от WebGL/GPU; измерения и оставшиеся аппаратные ограничения приведены в [W17 review](docs/review/w17-participant-2-2026-12-05.md).

## Настройки и диагностика

Для стандартного запуска `.env` создавать не нужно. Если нужны другие настройки, скопируйте `.env.example` в `.env` и измените только необходимые значения. Переменные окружения перекрывают `.env`.

| Настройка | По умолчанию / назначение |
|---|---|
| `FRONTEND_PORT` | `8080`, адрес сайта; launcher печатает фактический опубликованный порт |
| `API_PORT` | `8000`, прямой API и Swagger: `http://localhost:8000/docs` |
| `POSTGRES_PORT` | `5432`, host-доступ к PostGIS |
| `FDR_PROJECT` | `freight-radar`; задаётся в окружении, не в `.env` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | локальная БД Compose; используйте совместимые с существующим volume значения |
| `GITHUB_TOKEN` | только получение закрытого EU release; можно заменить локальным архивом |
| `VITE_API_URL` | Для отдельной разработки / базового Compose. Quickstart всегда использует `/api/v1` через свой nginx, независимо от старого значения в `.env` |
| `GEOCODING_PROVIDER`, `ROUTING_ENDPOINT_POLICIES_JSON` | opt-in search/snap; по умолчанию выключены |

API, frontend и PostGIS публикуются на loopback `127.0.0.1`. Compose явно включает development-запись сценариев; публичное развёртывание требует отдельной конфигурации и авторизации. `ADMIN_TOKEN` относится к административному `PUT /api/v1/demo-state`, обычный launcher им не пользуется.

При ошибке:

- **Docker не запущен:** включите Docker Desktop / Docker daemon и повторите команду. Launcher проверяет это до запуска контейнеров.
- **Порт занят:** остановите свой старый стенд либо задайте свободные три host-порта в `.env`. Launcher не останавливает чужие проекты.
- **EU asset недоступен / checksum отличается:** проверьте доступ и закреплённый архив. Нельзя исправлять checksum под произвольные новые источники.
- **Frontend открылся, но API не готов:** выполните `radar.cmd check` и `radar.cmd logs` (или соответствующие `radar.sh`). Статическая страница сама по себе не считается готовым приложением.
- **После обновления кода:** повторите обычный запуск — он пересобирает образы с использованием cache; затем обновите страницу.

## Архитектура и API

```mermaid
flowchart LR
  UI[Единый frontend / MapLibre] --> N[nginx /api/v1]
  N --> API[FastAPI]
  API --> DB[(PostgreSQL / PostGIS)]
  API --> ML[ML dev-mini]
  API --> CPP[C++20 / pybind11]
  ETL[Проверенные manifests / ETL] --> DB
```

Readiness через frontend: `/health/ready`; liveness: `/health/live`. `/api/v1/data-packs/{id}/capabilities` показывает доступность отдельных функций. EU analytics, geocoder и ML имеют собственные guards; HTTP200 от `/` не означает, что все они подключены.

Основные API: `/data-packs`, `/roads`, `/routes/compare`, `/routes/compare-diagnostics`, `/scenarios`, `/scenarios/resolve-edges`, `/mvp`, `/international`, `/risk/predict`, `/geocoding/search`, `/route-endpoints/resolve` под `/api/v1`. Точные DTO, статусы и headers — в [OpenAPI](contracts/openapi-v1.json), [API guide](docs/api/openapi.md) и [Scenario contract](contracts/scenario-v1.md). Интерактивные `/docs` доступны на прямом API-порту.

## Разработка и тесты

Для разработки вне контейнеров: Python **3.11–3.13**, uv, Node.js **24**; для native-модуля — CMake и C++20 toolchain. Полный Docker-запуск выше их на хосте не требует.

```powershell
uv sync --frozen --all-extras
uv run --frozen python -m pytest -q
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
```

Python-only прогон может пропускать native/DB-тесты. Для них нужны собранный pybind11-модуль и отдельная disposable мигрированная PostGIS, а не рабочая БД с пользовательскими сценариями. Команды native-сборки — в [cpp-router](cpp-router/README.md), миграции/restore — в [DB guide](database/docs/week-14-regression-restore.md).

GitHub Actions проверяет Python/ETL/ML, C++/pybind11, frontend, OpenAPI, Windows encoding, миграции, чистый и повторный Compose, браузерные сценарии, analytics и восстановление. Локальные freeze gate:

```powershell
python -m scripts.verify_w17_freeze --component backend --check docs/release/backend-freeze-w17.json --require-integrated
python -m scripts.verify_w17_freeze --component router --check docs/routing/router-freeze-w17.json --require-integrated
```

Исторические W16 inventories не переписываются; W17 фиксирует целый проверенный source candidate. Integrity gate не подменяет научную/production-приёмку данных и моделей.

## Документация и структура

| Каталог / документ | Содержание |
|---|---|
| [backend](backend), [contracts](contracts/README.md) | FastAPI, ошибки, DTO, OpenAPI, межмодульные контракты |
| [cpp-router](cpp-router/README.md) | Граф, Dijkstra/A*, overlays и native boundary |
| [etl](etl), [EU sources](docs/etl/demo-sources.md) | Providers, manifests, provenance, проверенные inputs |
| [ml](ml), [model card](docs/ml/model-card-dev-mini.md) | Признаки, обучение, реестр, ограничения synthetic ML |
| [frontend](frontend) | Единый shell, формы, сценарии, shared map и analytics |
| [database](database), [migrations](migrations) | SQL/PostGIS, схема, Alembic и restore |
| [data/sample](data/sample), [data/packs](data/packs) | Учебные fixtures и закреплённые manifests/road releases |
| [scripts](scripts) | Container bootstrap, quickstart checks, ETL и аудиты |
| [W17 integration review](docs/review/pr73-final-participant-3-2026-12-05/review.json) | Независимые проверки и точные source SHA |
| [A27](docs/review/pr73-final-participant-3-2026-12-05/a27/acceptance.json) | Сверка трёх макетов, desktop/tablet/mobile и снимки |
| [Planning](docs/planning) | История этапов, handoffs и решения участников |

Raw datasets, скачанные ZIP, model binaries, dumps и build output не коммитятся. Docker volumes хранят локальную БД и source cache отдельно от Git. Дороги © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL; GISCO © EuroGeographics — см. manifests и лицензии источников.

Правила вклада — [CONTRIBUTING.md](CONTRIBUTING.md): отдельная ветка от актуального main, Conventional Commits, PR, минимум один approval другого участника, зелёный CI и закрытые замечания. Общие контракты меняются вместе с OpenAPI/fixtures; schema — новой Alembic migration. Shared frontend требует review №1/№2, DB design — №1, mechanics — №3.

| Участник | Основная область | Межмодульное review |
|---|---|---|
| №1 | PostGIS, данные, SQL, карта и аналитика | №3 для БД, №2 для frontend |
| №2 | C++ routing, pybind11, routing UI | №3 для native boundary, №1 для frontend |
| №3 | FastAPI, ETL, ML | №1 для DB/ETL, №2 для routing |

W17 исправления и A27 объединены в [MR #73](https://github.com/GOGSIM/freight-disruption-radar/pull/73); текущий статус запусков проверяйте в [GitHub Actions](https://github.com/GOGSIM/freight-disruption-radar/actions). Готовность демонстрации не означает публикацию production-релиза.
