# План недель 11–12: участник №2

Актуализация W12 после принятия #43 (main `6ba3a66`, 9 ноября 2026):
исполнительным документом является [подробный план W12](week-12-participant-2-plan.md).
Он содержит новую матрицу требований, состояние PR, зависимости и CI gates.
Приведённый ниже исходный снимок main/W11 сохранён как история планирования;
его открытые #40/#41 и запрет старта до принятия W11 больше не описывают текущее состояние.

Исходный план; реализация W11 начата в отдельной ветке. Фактические результаты
и открытые gates: [отчёт W11](week-11-participant-2-report.md). W12 не начата.
Сверка: 9 ноября 2026 года. Репозиторий: GOGSIM/freight-disruption-radar.
Пакет передачи: этот файл, [неделя 11](week-11-participant-2-plan.md),
[неделя 12](week-12-participant-2-plan.md). Читать все три документа.

## 1. Источник требований и фактическая база

- Методическое задание: README, разделы Week 11/Week 12, именно колонка №2;
  общие DoD/checkpoint, архитектура, frozen contracts и правила review обязательны.
- CONTRIBUTING: contracts перед реализацией межмодульного изменения;
  DB design — №1, migrations/API/ML — №3; shared frontend требует №1 и №2.
- Проверенный `origin/main`: `c7666b53769e888ad75cf4761b7be36d5ac88129`.
  W9/W10 уже приняты через #33/#35; #30 также merged. Их старые heads не являются
  отдельными текущими интеграционными ветками.
- Локальная W10 до добавления этих документов: `a186d24`, clean, ahead 3 относительно её remote tracking ref.
  Это пользовательское состояние: не переносить эти коммиты в новую неделю,
  не reset/rebase/push старой ветки ради подготовки плана.
- В README остались устаревшие общие фразы об отсутствии native risk routing и
  DB features. Код и принятые contracts уже содержат их. Не реализовывать W7/W8
  повторно из-за этих фраз; недельные требования остаются источником scope.

В main уже есть `RiskField`, distance Dijkstra, A*, risk-aware C++ search,
scalar и target-set pybind methods, lazy `RouterRegistry`, ML→risk overlay,
signed int64 IDs и file/PostGIS geometry. Scenario UI пока хранит draft,
не вычисляет сценарий. `scenario_id` есть в request schema, но рабочий
scenario orchestration в main не реализован: наличие поля не доказывает capability.
Во время повторной сверки появился draft #41 с реализацией, которую нужно
review/интегрировать, а не повторять в своей ветке.
Полноценный model registry/SHAP final integration тоже не готов.

## 2. Две отдельные ветки и порядок

| Неделя | Ветка | База и условие старта |
|---|---|---|
| 11 | `konash/week-11-participant-2-scenario-simulator` | Свежий main; W10 уже merged. До shared integration проверить #40 и контракт №3 |
| 12 | `konash/week-12-participant-2-ml-scenario-routing` | Свежий main после принятия W11 №2 и совместимого scenario API №3 |

Один Issue и один самостоятельный PR на неделю; соответствующие названия:
`feat(router): implement Week 11 participant 2 Scenario Simulator` и
`feat(router): integrate Week 12 participant 2 ML and scenario routing`.
Issue/PR создавать при отдельной команде на реализацию, не сейчас.
W12 не ответвлять от feature/W11 и не собирать stacked PR. После squash проверять
merged PR и содержание main, а не требовать ancestry старого feature head.
До W11 merge разрешено уточнять W12 план/fixtures/contracts, но не реализовывать W12.

При старте: перечитать AGENTS/README/CONTRIBUTING, проверить clean state,
получить main и список только открытых PR. При пользовательских изменениях
использовать изолированный checkout, сохранив их. Не выполнять `reset --hard`,
`clean`, force push, удаление remote refs, автоматический stash чужих файлов.
Ветку создавать от проверенного `origin/main`, не от текущей старой W10.

## 3. Границы ответственности

| Область | Владелец | Работа №2 |
|---|---|---|
| Immutable graph, ScenarioOverlay, native search, pybind | №2; review №3 | Реализация, contracts и native tests |
| Полный Scenario Simulator, routing diagnostics panel | №2; review №1 | Пользовательский поток, lifecycle и интеграция принятой overlay map |
| Scenario overlay map и её общая визуализация | №1, сейчас #40 | Совместить с simulator из #41; расширить адаптер/lifecycle, не писать третью карту |
| Scenario SQL design | №1 | Review потребностей routing; не копировать DDL в собственную миграцию |
| Scenario API, selection→IDs, persistence, access policy, orchestration | №3, draft #41 | Review существующих native/UI изменений #41, недостающий scope №2 и integration tests; не создавать параллельный backend |
| Registry/model runs/calibration/threshold/XGBoost/SHAP | №3, DB review №1 | Потреблять проверенные edge probabilities и provenance; не обучать финальную модель за №3 |
| Risk Factors UI | №1 | Ссылка/выбор ребра и совместимая диагностика; не делать второй SHAP экран |

Минимальная правка Python/shared build допустима только для подключения нашего
native/UI boundary и с тестом. Владение endpoint, schema и migration остаётся
у №3/№1. Отсутствующая зависимость не заменяется mock endpoint под production URL.

## 4. Состояние открытых PR и конфликтов

Снимок открытых PR на момент сверки:

| PR | Точный head | Пересечение и решение для плана |
|---|---|---|
| [#40](https://github.com/GOGSIM/freight-disruption-radar/pull/40) | `1c5e01de316ecdad81680e591118076fb0ea6c76` | Контракт `scenario-overlay-v1`, reference SQL, scenarios.html, overlay JS, build и tests. Прямое пересечение W11: взять принятую основу, сохранить карту/DDL/тесты, интегрировать один simulator controller |
| [#41](https://github.com/GOGSIM/freight-disruption-radar/pull/41) (draft) | `b294da136077e2318790acaca4c857330331a5e6` | Scenario API/schema/migration, `RouterGraph.scenario_path`, blocked в RiskField, отдельный simulator UI, CI/Compose. Прямое пересечение core и UI №2; сначала совместный contract/native review, затем дополнение, не новая параллельная реализация |

PR #39 во время сверки принят в main как `c7666b5`. Его EU materialization,
startup и healthcheck сохранить; закрытую ветку больше отдельно не проверять.
Повторный merge-tree: актуальный `main↔#40` — exit 0, `#40↔#41` — exit 0;
**`main↔#41` — exit 1, content conflict в `compose.yml`**. При интеграции №3
нужно сохранить и EU startup из main, и local-only scenario ports/flags из #41.
Это подтверждённый текущий конфликт, а не предположение о будущей ветке №2.
Собственных W11/W12 feature-веток пока нет. Final W12 ML/explanation PR пока нет.

Дополнительно у #40/#41 есть semantic пересечения без text conflict:

- #40: bigint scenario ID, owner и composite road FK в reference design;
  #41: UUID, local demo без accounts, runtime snapshot validation для file EU.
  Сверить обе схемы и access policy у №1/№3 до их joint acceptance. №2 не
  добавляет систему пользователей, не создаёт конкурирующую миграцию.
- #40 допускает blocked+nullable risk и no-op removal; #41 HTTP допускает
  ровно одно действие, 1–500 overrides, risk только dev-mini. Согласовать
  нормализацию/область поддержки. Empty draft/reset может обходиться без
  сохранения пустого scenario; не слать payload, который №3 отвергает.
- #40 scenarios.html preview и #41 scenario-simulator.html не связаны одним
  state/controller; совместить UI в рамках нашего full simulator scope.
- #41 уже вводит native блокировки через RiskField и scenario_path. Сначала
  audit/adopt этого кода, затем ScenarioOverlay abstraction/недостающие tests;
  не заменять публичный метод новым несовместимым набором имён.

На старте и перед каждым push/review снова получить open PR/head/base. Не
fetch старые/закрытые/удалённые ветки и не удалять remote branches. Для каждого
актуального head выполнить merge-tree с нашей реальной веткой. При пересечении
создать temporary integration tree/checkout и запустить затронутые тесты.
Если оба PR ещё открыты, проверить также общий результат main+#40+#41+наша
ветка, а не только попарный merge. Одного `mergeable: true` недостаточно.
В отчёт включить точные SHA, файл, смысл пересечения и результат проверки.
При новых heads вывод о совместимости считать устаревшим до повторной проверки.

Особые semantic gates: main уже включает EU в Compose по умолчанию, поэтому catalog
smoke должен учитывать реально загруженную конфигурацию; #40 использует preview
roads и graph_version, а runtime должен связать pack/network release/snapshot.
Не склеивать preview dev-mini overlay с EU дорогами или реальным scenario.

## 5. Общие контракты и неизменяемые правила

До реализации согласовать №1/№3: scenario resource, snapshot identity,
native methods, versioned route diagnostics и error semantics. Основа —
`route-result-v0/v1/v2`, `risk-overlay-v1`, graph-snapshot/loader-v0 и
предложенные #40 `scenario-overlay-v1` и #41 `scenario-v1`; они ещё не прошли
совместное принятие и различаются. API #41 уже содержит URL/schema, не заменять
их собственным проектом endpoint. Его claimed tests не считать нашими запусками.
Изменения additive, старые native/REST consumers и OpenAPI v1 работают дальше.
Не добавлять неизвестные поля в frozen route response и не ослаблять validators.

Общий snapshot identity: pack + network_release_id + graph_version. Сценарий
и результаты читаются как неизменяемая версия. Старый scenario не применяется
к новому graph. На frontend EdgeId/NodeId — канонические signed-int64 строки,
в pybind — точные integers, в C++ — int64. Ноль и отрицательные ID допустимы.
Не использовать JS Number для ID, bool→int, int overflow или float coercion.

Порядок активного риска: scenario risk override, если не null; иначе ML risk,
если в проверенном batch есть ребро; иначе base_risk выбранного snapshot.
Это proposal к совместному контракту; №1/№3 подтверждают до реализации.
`0` — явное значение; `null` — наследование; blocked всегда исключает ребро.
Формула прежняя: `distance * (1 + lambda * effective_risk)`, физическая
distance и length-weighted metrics не меняют смысл. ML threshold не превращает
ребро в blocked. Веса, probabilities, lambda и суммы должны оставаться конечными.
Risk lambda находится внутри risk_context, если context есть; transport
shortest-only scenario без ML согласуется отдельно, без выдуманного hazard.

Ни Python, ни JS не ищут путь. C++ не читает БД/HTTP/GeoJSON и не знает SQL IDs
сценариев. Старый GraphSnapshot не переписывается ради request overlay.
Один сравниваемый расчёт использует одинаковые model batch/context/lambda,
а baseline и scenario различаются только явным overlay.

## 6. Обязательные регрессии из предыдущих review

| Проверка | Что сохранить |
|---|---|
| PostGIS bootstrap | CREATE EXTENSION/миграции до вызова PostGIS функций; проверять чистую БД и повторный bootstrap |
| Hazard данные | null end — открытый интервал; инвертированные даты и invalid WGS84 отклоняются; list/detail IDs соответствуют |
| ID и metrics | Полный signed-int64; согласованное округление risk metrics и frontend tolerance |
| Zero route | Одновременно пустые edge_ids, distance/risk=0, geometry=null; UI не рисует точку/фиктивную линию |
| Invalid/unreachable | Прежние native statuses, server error envelope; не подменять failed/unavailable нулевым риском |
| Risk request | Вложенный risk_context; одинаковый batch для shortest/safest, неизвестные/дублированные рёбра отклоняются |
| EU correctness | Нейтральный координатный origin, все target states физического destination, turn restrictions, направленные сегменты |
| Via-way | Прежний отказ от нескольких junctions до публикации; независимый аудитор; опубликованный v2 archive неизменен |
| UI lifecycle | Late responses не восстанавливают старый route; pack/context switch очищает overlays; BFCache работает без once:true cleanup |
| Data truth | EU без валидной модели/impact — unavailable; US synthetic ML не выдаётся за EU, centroid не flood footprint |
| Packaging | Source files/config/module/assets попадают в build/images; без зависимости от локального build или raw/model artifacts |

## 7. Проверки и CI

Реализация недель должна пройти на чистом checkout, не на готовом `.pyd` из W10.
Перед запуском проверить Python/Node/compiler/CMake/pybind. Не предполагать,
что `uv`, `nmake` или Ninja есть в PATH. На Windows выбрать установленный
MSVC generator/Developer Shell либо явно GCC+Ninja; новый build-dir при смене
generator/Python ABI. Для API Python и собранный module должны иметь один ABI.
Node — объявленная проектом версия. Порт и DLL paths не зашивать в CI.

Порядок gates для каждой недели:

1. Contracts/examples/schema и согласование владельцев; diff/JSON/OpenAPI checks.
2. Полный CTest: C++ core + новые scenario/ML composition tests.
3. pybind import, новый boundary suite и real FastAPI→pybind→C++ tests. Явно
   включить новые test paths в cpp-pybind job: python job без native может их skip.
4. Python/API regression; новые integration cases, old EU/US boundary suites.
5. Frontend `npm ci`, `npm run typecheck`, `npm test`, `npm run build`;
   новый JS включить в lint/typecheck и проверить production asset imports.
6. PostgreSQL/PostGIS: миграции №3 на disposable DB, rollback, immutable scenario,
   atomic result и concurrent isolation; migration clean/downgrade/re-upgrade.
7. Docker API + clean Compose и повторный bootstrap/restart на том же volume;
   включение EU из #39 сохранить. Локально без Docker выполнить native/API/UI
   и при наличии native PostGIS DB; image/Compose gates подтвердить в GitHub.
8. Production browser: блокировка→объезд, риск→сравнение, reset, reload,
   error/empty/unreachable, быстрые изменения, Back/Forward, другой pack.
9. Актуальный main/open-PR integration tree и relevant runtime tests.
10. Все 8 нынешних jobs bootstrap-ci должны быть success на точном PR head;
    если pipeline расширят — все актуальные required checks. Cancelled/skipped
    job не green acceptance. Проверить и тестовый merge commit, не старый run.

В Bash использовать `set -euo pipefail`; в PowerShell проверять LASTEXITCODE
после каждой native команды и прекращать цепочку при ошибке. Не запускать build
после failed configure, не скрывать pytest status перенаправлением вывода.
Записывать команду, SHA, exit code, passed/failed/skipped и причину skips.
Локальный skip DB/native не выдавать за выполненный integration gate.
Новые tests должны доказывать поведение, а не повторять реализацию.
Не менять timeout/concurrency, не удалять tests/обязательные checks ради green.

## 8. Матрица полного соответствия методичке

| Требование README №2 | Работа / доказательство |
|---|---|
| W11 Immutable base graph | W11.2, до/после structure/metadata/base risks и shared-instance isolation |
| W11 Request-specific ScenarioOverlay | W11.1–3, owned immutable request data и native+pybind tests |
| W11 blocked edge | W11.2/5, исключение directed edge и отсутствие его в обоих вариантах |
| W11 risk override | W11.1/2, null vs zero, приоритет, метрики и detour tests |
| W11 Full Scenario Simulator UI | W11.4, API-backed create/load/edit-copy/apply/reset + результаты, не draft-only preview |
| W11 Scenario isolation test | W11.5, общий Graph с разными concurrent overlays и baseline до/после |
| W11 DoD | Browser/HTTP→native: блокировка меняет маршрут, параллельный обычный запрос не меняется |
| W12 ML edge risk fully wired | W12.1–3, согласованный final calibrated model batch до native objective |
| W12 Risk segment diagnostics | W12.3/4, каждый выбранный directed edge, source/effective risk/geometry/context |
| W12 Scenario + ML combined route | W12.2/5, один prediction batch, ML+override+blocked composition и isolation |
| W12 общий checkpoint | W12.5, hazard→prediction→explanation→weights→safe→block→reroute, реальные API/native/UI |
| W12 Feature freeze | W12.6, Must-have checklist, нет расширения в W13/W14 performance/новые продукты |

## 9. Повторная сверка и открытые зависимости

Повторно сопоставлены все 6 пунктов W11 и 3 пункта W12 №2, оба общих результата
и feature freeze. Непокрытых планом пунктов нет. Полная реализация/соответствие
исполнения пока не заявляются: это план, код не менялся и новые tests не запускались.

Перед полным acceptance нужны: согласованные/принятые #40/#41 или их преемники,
разрешённый конфликт #41 с main и совместный native/UI review; final model/provenance и
Explanation API от №3; Risk Factors UI/schema review от №1. Эти интерфейсы
ещё не все зафиксированы принятой реализацией. Это не мешает отдельным core tests,
но не позволяет объявить full simulator или общий W12 checkpoint готовыми.

После каждой новой зависимости/изменения main повторить scope/contract/merge
сверку, затем перепроверить эту матрицу на реально выполненном diff. До команды
на реализацию ограничиться этими документами; не публиковать review, PR или push.
