# W17 Д1: конфигурация и пакет передачи

**Статус: подготовлено, не отправлено, согласование ожидается.** Действующие handlers,
OpenAPI и proxy в Д1 не изменены. [Индекс контрактов](README.md).

## Что уже можно использовать

- Именованные JSON в [examples](examples/) для capabilities, search и resolve.
- Координаты API `{lat,lon}`, GeoJSON `[lon,lat]`. Node/edge/network IDs нового
  draft — строки. Candidate ID — opaque ID геокодера, не ID узла маршрутизатора.
- `ready` в capabilities означает только shortest routing; ML/analytics/scenarios
  имеют независимые состояния. Fixtures не подтверждают состояние live среды.
- Кандидат выбирается явно. Изменение текста/территории снимает выбор и прошлый
  resolve; swap требует нового направленного расчёта.
- EU: один neutral origin, весь destination arrival-state set, включая neutral
  state. В текущий routes/compare передаются исходные coordinates; не брать первый
  `node_ids` как единственную destination.
- Search не гарантирует snap/связность. Успешный resolve не является маршрутом.
  Сервер повторно проверяет endpoints для обычного и сценарного расчёта на Д2/Д3.

## Серверный интерфейс основы

Асинхронный `GeocodingProvider.search(query, language, limit, bbox)` возвращает
immutable Candidate DTO либо typed failure. `GeocodingService.search(context,
query, language='en', limit=5)` принимает **доверенный** `GeocodingContext` из
registry/coverage policy. На Д2 controller обязан отклонить unknown pack до
построения context; клиент не задаёт bbox/provider URL/версию покрытия произвольно.

DTO не зарегистрированы в FastAPI. `dataclasses.asdict(result)` даёт draft shape.
`PhotonProvider` создаётся явно с settings, передаётся service и принадлежит ему.
Импорт/create_app не создают provider и не обращаются к сети. Service используется
в одном event loop и одном worker; на shutdown вызывается `await service.aclose()`.
Подключение service к lifespan/handlers и mapping typed failures — работа Д2.

| Настройка | Default | Реализованная проверка |
|---|---|---|
| `GEOCODING_PROVIDER` | `off` | `off` либо `photon`; dev-mini всегда local catalog |
| `GEOCODING_PROVIDER_URL` | `https://photon.komoot.io` | Только origin HTTPS либо loopback HTTP; без credentials/path/query/fragment |
| `GEOCODING_TIMEOUT_SECONDS` | `5` | Конечное число >0 и ≤10; общий deadline, connect ≤1 s |
| `GEOCODING_CACHE_TTL_SECONDS` | `300` | Целое 1…3600; empty TTL = min(30, positive TTL) |
| `GEOCODING_CACHE_MAX_ENTRIES` | `256` | Целое 1…10000; bounded LRU и bounded in-flight keys |
| `GEOCODING_RATE_LIMIT_RPS` | `1` | Конечное положительное число; burst=1, нет ожидания в очереди |
| `GEOCODING_USER_AGENT` | `FreightDisruptionRadar/0.0.0` | Непустая ASCII строка ≤200 без управляющих символов |

`geocoding_settings()` использует process env > dotenv > default. Явный mapping,
например `geocoding_settings({})`, полностью обходит process env и dotenv для tests.
В `.env.example` эти настройки следует внести при wiring на Д2; личный `.env`
не изменяется. Photon URL не попадает в frontend config.

Cache in-memory: provider/config identity + pack/graph/coverage identity + NFKC,
trim/collapsed query + language + limit. Только successful/empty результаты;
429/timeout/bad response/5xx не кэшируются. Общая задача single-flight переживает
отмену одного caller и ограничена общим deadline. Новый лимит/coverage требует
нового context version либо нового экземпляра service. Конфигурация неизменна
на протяжении lifecycle service.

Typed failures: `GeocodingRateLimited` (`source`, integer `retry_after_seconds`),
`GeocodingTimeout`, `GeocodingUnavailable`, `GeocodingBadResponse`,
`GeocodingNotConfigured`. На Д2 mapping: 429 + Retry-After для limiter/provider;
503 для остальных unavailable; valid empty — 200. Query validation — 422 до
upstream. В текущем error handler новый 429 ещё не зарегистрирован: это отдельная
часть Д2 и OpenAPI review.

Body ≤256 KiB, ≤50 raw features, выдача service ≤5; redirects/retries выключены.
Сжатые ответы отклоняются, запрос отправляется с `Accept-Encoding: identity`.
Retry-After seconds/date ограничен 1…60 s, invalid/missing — 2 s. Own limiter и
provider cooldown общие для keys; hits cache не тратят quota. Адреса не пишутся
адаптером в logs; INFO request URL logging httpx2 редактируется только для
сконфигурированного Photon endpoint, без query. Access logging будущего search
handler/прокси также требует исключения query на Д2/Д3.

Dev-mini: «Учебный терминал A» node `1`, «Учебный терминал Б» node `6`, coordinates
проверены по road_nodes.csv. Имена учебные и пока не приняты №1. Graph mismatch
отклоняется; неизвестное имя возвращает empty, без Photon fallback.

## Config/proxy интерфейс Д3

Browser base — `/api/v1` на frontend origin. Absolute HTTP(S) override остаётся
для отдельного dev API. Минимальный вариант — существующие generated JSON при
build; runtime-config endpoint не добавлять. №2 должен подтвердить это решение.

| Владелец | Будущее изменение | Проверка |
|---|---|---|
| №3 | nginx `/api/v1/` → API service без удаления prefix; отдельный `/health/ready` | Routing/scenario CRUD/saved read; старый health contract сохранён |
| №3 | Сохранить X-Request-ID, X-Scenario-Result-ID, Retry-After, HTTP status и JSON envelope | Success, 404 unreachable, 422/429/503 без подмены HTML shell |
| №3 | Dockerfile.frontend, Compose network service `api:8000`, env example | Смена frontend host port не требует JS API URL или изменения volumes |
| №2 | Общий `normalizeApiBase(value,pageOrigin)`; `/api/v1` либо explicit HTTP(S), trailing slash removal | Relative/absolute/trailing slash, invalid scheme, без duplicate prefix/cloud fallback |
| №2 | Все build configs и API consumers, включая absolute-only scenario workspace | CRUD/calculation/read saved result/errors/stale responses с relative base |
| №1 | Basemap/fallback/attribution config | Tiles остаются независимыми от API proxy |

Не менять permalink URL parsing при исправлении API base. Не считать одну сборку
доказательством работы scenario consumer с relative URL. Не менять личные DB,
host ports, volumes, исторический shared deployment.

## Зависимости и журнал решений

| Вопрос / данные | Владелец | Текущий статус / действие |
|---|---|---|
| Проверенные coverage + две адресные пары Houston и две EU с coordinates/source | №1 | Pending; нужны на начало Д2, реальные address fixtures не подменять control IDs |
| Snap thresholds и boundary/distant-inside-bbox cases | №1 + №3 | Pending; Houston 500 m и EU 1000 m лишь гипотезы; EU Duisburg control = 508.337 m |
| Учебные labels/aliases dev-mini | №1 | Pending; каталог годен для offline tests, не выдавать за реальные адреса |
| `ready` vs `routing_ready` и per-endpoint error 422 | №2 + №3 | Draft использует `ready` и 422 resolution envelope; live wiring ждёт решения |
| Новые string network IDs vs старый Scenario integer | №2 + №3 | Pending; старый API не менять в Д1, derived IDs никогда не приводить к Number |
| Expected graph identity на route/scenario boundary | №2 + №3 | Предложены optional If-Routing-* headers из resolve draft; до принятия не добавлять |
| Generated build config с base `/api/v1` | №2 + №3 | Предложенный минимум, proxy Д3 |
| W17 Issue | №3 / командный процесс | Отдельный Issue не найден; подготовленный текст ниже, самостоятельно не опубликован |

До ответа можно независимо тестировать provider, normalizer/cache/limiter и
frontend fixtures. Нельзя объявить thresholds принятыми, новый live address flow
проверенным или fixtures доказательством capabilities реальной среды.

## Готовые тексты передачи — не отправлены

**№1:** нужны подтверждённые границы, две адресные пары Houston и две EU,
coordinates, source attribution, boundary cases и snap distances для выбора
per-pack policy. EU контроль уже требует >500 m. Подтверди учебные labels/aliases
dev-mini. До ответа работаю на помеченных fixtures, thresholds остаются draft.

**№2:** в contracts/drafts доступны три спецификации и 19 именованных JSON.
Используй explicit candidate selection, coordinates `{lat,lon}` и строковые IDs.
EU resolve сохраняет весь target set; в текущий routes/compare отправляй исходные
coordinates. Нужны решения по ready naming, 422 resolution, network ID boundary,
expected identity и generated `/api/v1` config. Live endpoints Д2, proxy Д3;
согласование не отмечено состоявшимся.

**Draft W17 Issue:** «W17 №3: capabilities, Photon geocoding и same-origin startup».
Acceptance: три согласованных contracts; адрес → candidate → bounded resolve →
C++ route на проверенных Houston/EU данных; ordinary/scenario validation;
same-origin proxy; native/DB/clean startup checks; новые baseline inventories по
review. PR #68 один накопительный Draft; существующий #65 относится к W16.
