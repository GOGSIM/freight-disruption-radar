# Week 11 — участник №2: реализация и приёмка

Дата: 9 ноября 2026. Issue: [#42](https://github.com/GOGSIM/freight-disruption-radar/issues/42).
Ветка: `konash/week-11-participant-2-scenario-simulator`; актуальный main
`d8b8be8` включён обычным merge, включая принятые части №1 (#40) и №3 (#41).
Это отдельная W11 поставка. W12 код не добавлен: по принятому плану его ветка
создаётся от свежего main после принятия совместной W11, без stacked PR.

## Что реализовано по README №2

| Пункт Week 11 | Реализация и доказательство |
|---|---|
| Immutable base graph | Все searches получают const Graph; overlay не редактирует adjacency/риски/metadata. Сравнение baseline до/после, отдельные сценарии и настоящий std::async test |
| Request-specific ScenarioOverlay | Новый scenario_overlay.hpp/.cpp: owned risks/blocked set, привязка к graph instance, валидация до поиска, read-only методы |
| blocked edge | Общий kernel исключает directed edge; reverse независим; альтернативный путь и unreachable проверены |
| risk override | Manual override → model RiskField → base risk; explicit zero, empty inheritance, blocked+zero и metrics проверены |
| Full Scenario Simulator UI | scenario-workspace.html: baseline, directed edits, save/read/edit-copy/compute/reset, результат/UUID, nested risk_context, URL reload, errors, late-response cancellation и graph switch |
| Scenario isolation test | C++ parallel requests на одном const Graph и Python ThreadPool с released GIL, отдельные UI stores, baseline неизменен после исключений/сброса |

Прежние signatures/payload/GraphSnapshot arrays сохранены. Добавлены C++
scenario-aware overloads и `RouterGraph.scenario_overlay_path`. HTTP-facing
`scenario_path` — production alias того же native descriptor, назначаемый после
регистрации методов. Поэтому реальный API #41 использует проверку/копирование
аргументов и освобождение GIL нового handler без Python graph adapter.
`compare_shortest_route` явно отклоняет scenario_id без scenario orchestration,
чтобы не возвращать baseline под видом сценария.

## UI и честные ограничения

Production entrypoint: `/scenario-workspace.html`; ссылка есть в прежнем
`scenarios.html`. Draft/overlay preview №1 и diagnostic simulator №3 не
переписываются; общий backend и SQL принадлежат №3/№1. Пользовательский routing
workspace №2 использует прежние road/route validators и MapLibre assets.

Scenario API #41 вошёл в main и включён в нашу ветку. При недоступном API
создание сценария явно unavailable, без фиктивного результата.
Для manual risk нужен проверенный dev-mini risk_context; EU — shortest/block
only. Без ML risk metrics обозначены как base/fixture scores, не predictions.
Выбор ребра означает **точный directed router transition**, не физическое
перекрытие всего EU сегмента. Mapping physical segment→все turn transitions
остаётся командной integration capability №3; UI этого не обещает.
Снимок OSM, archive SHA, stable IDs и turn restrictions W10 не изменялись.

После редактирования опубликованный scenario не меняется: создаётся новая
копия. Непустой сохранённый draft можно открыть по UUID и пересчитать; reset
только снимает локальное применение. URL хранит UUID и валидированный baseline
request; reload открывает тот же scenario и создаёт новый calculation/result.
Смена pack/endpoints/risk context очищает старые результаты, selected edge и URL.

## Исправления после review GOGSIM

- Первый запуск без URL берёт checkbox ML из фактического `initial.risk_context`.
  Регрессия исполняет настоящий bootstrap страницы и controller: baseline POST
  сохраняет nested risk_context, ML-поля и manual-risk input доступны.
- Из consumer integration tests удалён GraphAdapter. Они создают настоящий
  `freight_router_py.RouterGraph` и вызывают API №3. Отдельный native test
  проверяет общий descriptor обоих имён и strict boolean аргумент `aware`.
- После принятия #41 импорт Scenario API в consumer test обязательный:
  отсутствие production-модуля больше не может скрываться за skip.

## Проверки перед push

На своей feature-ветке:

- CMake Release + CTest: **55/55 passed**, включая новую concurrency и pybind import.
- Полный `python -m pytest -q`: **281 passed, 92 skipped, 44 subtests**.
- Frontend `node --test tests/*.test.mjs`: **122 passed**, production build и
  syntax checks обоих новых ES modules прошли.
- Ruff для изменённых Python, workflow/Compose YAML parse и diff checks прошли.
- Все 8 jobs bootstrap-ci сохранены. Новый native suite явно включён в cpp-pybind,
  чтобы Python-only skip не скрывал отсутствие новой boundary.

Команды выполнялись на свежесобранном W11 native module, не на старом W10 .pyd.
Локальная Windows сборка использовала GCC/Ninja, установленный Catch2 и Python
3.12 headers; MinGW runtime DLL доставлены рядом с module, strip отключён только
в локальном CMake cache из-за кириллицы в пути. В Git эти бинарные файлы/настройки
не входят. GitHub Linux build использует обычную конфигурацию проекта.

## Main и PR других участников

На момент review открытым чужим PR был #41
`c4f6c37ea92d6bd0593b463046235351586f5922`. Оба опубликованных inline замечания
автор исправил; повторные воспроизведения и тесты подтвердили исправления.
После этого #41 принят в main; #40 уже был merged. Чужих открытых PR не осталось.

main: `d8b8be866b657e9dfd51456d86bfbfbef1ee76ce`.
Merge-tree нашей ветки с прежним main и #41 был чистым. Фактический merge нового
main с принятыми #40/#41 тоже прошёл **без content conflicts**. До принятия #41
совместимость проверялась во временном combined tree; чужая реализация не
копировалась в наш PR независимо от main. Общий kernel расположен так, что blocked из #41 и наш
ScenarioOverlay сочетаются. API-facing native имя направлено в общий новый handler.

Минимальная Compose-интеграция согласована с #41: local-only ports/Origins,
development scenario flags и configurable API/frontend ports; EU startup из
main сохранён. Не копировались API, миграция или чужой report. Номера образов
main не менялись. Закрытые/удалённые remote branches не затрагивались.

В runtime после включения нового main: **55/55 CTest**, **281 Python/native passed, 92 skipped,
44 subtests**, **122 frontend passed**, production build. Два consumer integration
tests вызывают настоящий API №3 и новый native handler на настоящем RouterGraph,
без переименовывающего graph adapter. Хранилище
в этих tests — явно тестовое in-memory double, модельные probabilities —
детерминированный test service. Это **не PostgreSQL/ML scientific acceptance**.

Ранее браузером проверена production сборка combined tree: block 101 меняет shortest
с 3000 на 3600 м, baseline остаётся 3000; manual risk 1 для 103 меняет safest
на обход; reset, reopen/reload и смена pack очищают/восстанавливают нужный context.
Все обращения UI→Scenario API→C++ настоящие; browser QA использовала тот же
disposable storage double. Временные серверы после проверки остановлены.

## Открытые gates и повторная сверка ТЗ

Все 6 пунктов №2 имеют реализацию и проверку поведения. Общий persisted DoD
«user blocks edge → new route; other requests unaffected» окончательно закрывается
после чистого совместного PostGIS/Compose прогона; #40/#41 уже приняты.
Reference SQL #40 и migration/API #41 ещё требуют совместного review №1/№3
(ID/owner/FK/action semantics). Наш PR не выдаёт эти работы за выполненные №2.

PR #43 открыт для review; зависимости перечислены выше. Docker/PostgreSQL в локальной
среде недоступны: skipped tests не названы passed, YAML parse не заменяет
`docker compose config`/image test. Exact-head GitHub CI проверяется после каждого
push; результат и ссылка фиксируются отдельно в описании PR. Предыдущий head
`1f71d79` прошёл все 8 jobs; этот результат не подменяет CI head после нового main.

W12 требует принятой W11, final model/registry/calibration/Explanation API №3
и Risk Factors integration №1. Их нет в этой поставке. Разрешение на реализацию
не является разрешением самостоятельно merge PR в main: merge не выполнялся.
