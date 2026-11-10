# Неделя 12: ML + Scenario routing — план участника №2

Статус: план, не реализация. Дата: 9 ноября 2026.
Обязательное дополнение: [общий план и проверки](weeks-11-12-participant-2-plan.md)
и [принятая реализация W11](week-11-participant-2-plan.md).
Будущая ветка: `konash/week-12-participant-2-ml-scenario-routing`.

## Цель и входные условия

Завершить три пункта №2: ML edge risk fully wired into router, risk segment
diagnostics, scenario+ML combined route. Общий checkpoint:
hazard→prediction→explanation→edge weights→safe route→block another edge→new route.
Финальная модель/calibration/SHAP/registry — поставка №3; Risk Factors UI — №1.

Перед веткой получить свежий main и проверить, что W11 №2, scenario API №3 и
их контракт действительно приняты. Ветку создать от этого main. Не копировать
W11 и не делать stacked PR. До готовности final ML/explanation contracts
проверять независимые native/tests можно только после W11; scientific/final
acceptance оставить открытым. Synthetic fixture допустима для CI с явной маркировкой.

## W12.1. Зафиксировать ML и diagnostics boundary

1. Сопоставить реальные schemas/service №3 с RiskPredictionBatch и risk-overlay-v1.
   Уже существующий W7 pipeline не переписывать: определить недостающие metadata,
   context validation, final model integration и per-segment observability.
2. С №3 согласовать immutable prediction identity: pack, network release,
   graph_version, hazard/impact calculation, feature schema/cutoff, model registry
   entry/run/version и calibration, prediction batch ID/time. Поля транспортного
   envelope — по принятому API, без самостоятельного расширения frozen response.
   Если ID выводится из fingerprint, алгоритм и канонизация версионируются.
3. Model selection/promotion разрешаются сервером, не клиентским путём к файлу.
   Requested model и фактическая версия должны совпадать. Feature/graph/impact
   несовместимость, stale scenario, unknown/duplicate predictions — error;
   unavailable artifact/service — явная недоступность, не fixture fallback.
4. Роутер получает конечные calibrated probabilities [0,1] из того же batch,
   которому принадлежит explanation. Calibration применяет №3 один раз;
   C++ не калибрует повторно и не обучает модель. Threshold предназначен для
   согласованного отображения/классификации, не автоматической блокировки рёбер.
5. Partial batch разрешён прежним risk contract: отсутствующее ребро наследует
   base_risk, а не ML=0. Готовый empty batch отличать от pending/failed/unknown
   calculation. В диагностике coverage/source видимы; нельзя называть fallback
   подтверждённой ML оценкой или превращать отсутствие расчёта в «риска нет».
6. С №1/№3 определить additive diagnostics API/schema. Предложение: отдельный
   versioned response с calculation/route identity и ordered segments; не менять
   старый RouteComparisonResponse без новой согласованной версии/contracts/tests.
   Владельцем endpoint/OpenAPI остаётся №3, native payload и consumer — №2.

Не планировать новые ML features, scientific EU validity или собственный registry.
EU с неподтверждённой моделью остаётся shortest + blocked scenario согласно
нынешнему #41. Manual risk для EU не включать без отдельного принятого capability
contract; manual override не считается EU ML inference.
Общий ML checkpoint выполняется на наборе с валидным model/feature context.
Synthetic dev-mini E2E не является научной оценкой final real-data модели.

## W12.2. Один согласованный ML + scenario расчёт

Файлы №2: ScenarioOverlay/RiskField и routing.hpp/dijkstra.cpp при реальной
необходимости; additive pybind adapter; backend routing boundary/test adapter
совместно с №3. Не трогать обучение/SQL registry за коллег.

Порядок одного calculation:

1. Зафиксировать snapshot и endpoints: neutral coordinate origin, полный
   target-state set. Прочитать принятую immutable scenario revision.
2. Получить один принятый prediction batch; проверить весь context и все IDs.
   Не запускать разные model predictions для baseline/shortest/safest/scenario.
3. Составить request-local effective risk: scenario override, иначе prediction,
   иначе base_risk; отдельно blocked set. Сохранить provenance каждого источника.
   Не менять prediction object и не сохранять scenario overrides в model cache.
4. Baseline считается с этим batch без scenario, scenario — с тем же batch и
   overlay. В обоих случаях shortest оптимизирует физическую distance, safest —
   distance*(1+lambda*effective_risk). Сценарные blocked исключены из обоих.
5. Native RouteResult содержит физическую distance, прежние metrics/status.
   Lambda=0 равен shortest на том же overlay, включая tie policy. Возвращение
   «safest» не обещает минимальный max/weighted risk: оптимизируется именно cost.
6. Из этого же effective context сформировать diagnostics и связать объяснение.
   Между result и diagnostics не перечитывать активную модель/сценарий: при их
   смене создать новый calculation, старый остаётся воспроизводимым.

Детерминированность: фиксированное содержимое graph/model batch/overrides даёт
одинаковый результат. Никаких request-specific полей в cached Graph и глобального
«текущего scenario». Empty scenario равен обычному ML запросу. Пустой partial
model overlay не отключает block/manual override. После error/cancel другой
запрос не наследует state. Настоящая concurrency проверяется, не имитируется
двумя последовательными calls под удерживаемым GIL.

## W12.3. Native risk segment diagnostics

Цель — объяснить конкретный рассчитанный маршрут, не показать отдельный
несогласованный список предсказаний. Предложить №3 contract и fixtures прежде кода.

- Ordered segments соответствуют `edge_ids` выбранного native result, включая
  повторения, если контракт пути их допускает. ID остаются signed-int64 strings
  в REST и strings/BigInt на frontend. Не сортировать route по числовому edge ID.
- На сегмент: distance_m, base risk, nullable model probability, nullable scenario
  override, effective risk, source (`scenario`/`model`/`base`), принадлежность
  варианту, геометрия/ссылка на неё и provenance общего calculation.
- Objective contribution, если показывается, вычисляется native по тому же
  правилу поиска. JS/Python не реализуют второй cost engine. Новый native
  diagnostics method/trace additive; старый dict RouteResult не ломать.
- Сумма physical lengths согласуется с route distance; weighted/max metrics
  воспроизводятся из effective risks с принятой numeric precision/rounding.
  Проверить float32 narrowing и epsilon, без неявного clamp invalid input.
- Blocked edges не появляются в выбранном path. В rejected/changed edge panel
  их можно показать отдельно, но не как traversed segments.
- Геометрия получена из того же snapshot/file/PostGIS в порядке и направлении
  route, без line между несвязанными точками. Same-node result: ноль segments,
  geometry=null, нулевые metrics. Unreachable/unavailable: нет выдуманной trace.
- Для EU history states сохраняется связь transition→physical directed segment;
  не склеивать reverse и разные направления из-за одинаковой геометрии.
  Рисковые metadata должны соответствовать тому же mapping, что block в W11.
- Diagnostics response связан с variant + endpoints + graph/model/impact/scenario
  revision и calculation ID/fingerprint. Поздний ответ другого расчёта отвергается.
  Политика pagination/ограничения размера согласуется с №3: не отправлять весь
  EU graph ради сегментов одного пути и не обрезать diagnostics без явного статуса.

Итоговый payload/endpoint становится принятым только после совместного review.
Отсутствие новой версии у №3 не компенсировать добавлением полей в frozen v1.

## W12.4. Frontend routing diagnostics и связь с Risk Factors

Изменения: небольшой модуль `routing/risk-segments.js` и tests; route comparison,
Scenario Simulator, production build/config и shared map adapter по необходимости.
Risk Factors экран №1 остаётся единственным владельцем отображения SHAP.

1. Показать model/batch/scenario/context того результата, который сейчас на карте.
   Источники risk различимы; fallback/нет prediction/недоступная модель подписаны.
2. Таблица или панель выбранного route segment: distance, effective risk, base/ML/
   scenario values и источник. Выбор строки подсвечивает правильный directed edge,
   выбор ребра выбирает строку. Reverse/overlapping state geometry различать IDs.
3. Дать переход к Risk Factors/Explanation API №1/№3 с теми же edge/context IDs.
   Не пересчитывать SHAP в браузере и не выдавать модельное объяснение за объяснение
   пользовательского override. При manual override явно показать, почему active
   risk отличается от model risk; SHAP относится к модели, не к блокировке.
4. Сохранить сценарный поток: выбрать ещё одно ребро, blocked→новый расчёт,
   показать новый route/diagnostics и сопоставимый baseline того же ML batch.
5. Любое изменение hazard/model/scenario/pack/endpoints инвалидирует старые
   diagnostics и выбранную строку; AbortController+generation/context checks.
   Response другой версии не накладывается на текущие roads/results.
6. Loading/retry/empty/no model/partial coverage/unreachable и explanations
   unavailable показываются отдельно. Недоступное explanation не делает native
   маршрут выдуманным, но полный W12 checkpoint ещё не закрыт.
7. Сохранить keyboard navigation, BFCache/dispose, production imports и масштаб
   длинного маршрута. Не менять остальные analytics/MVP страницы без причины.

## W12.5. Тесты и общий checkpoint

Новые tests назначать в CTest/native pybind E2E/Node tests, не только в Python
job, где native может отсутствовать. Полный CI набор — в общем документе.

| Уровень | Доказательство |
|---|---|
| C++ composition | Model high risk меняет safest; scenario override 0/1/null переопределяет/наследует; blocked нельзя обойти высоким/нулевым риском |
| Optimum/metrics | Lambda0, distance objective vs risk objective, A*/Dijkstra под блокировками, physical distance, per-segment aggregate metrics, finite overflow |
| Identity | Wrong pack/network/graph/model/impact/scenario; duplicate/unknown predictions; requested vs actual model; old/native methods compatibility |
| Isolation | Shared Graph + общий неизменяемый prediction batch + сценарии A/B + baseline; sequential и concurrent; после исключения; model input checksum unchanged |
| Partial/unavailable | Partial/empty-ready batch vs absent/pending/failed; base fallback виден; EU ML unavailable остаётся; no silent US model |
| Diagnostics | Path order/IDs/geometry, correct risk source и explicit0, route fingerprint, same-node/no segments, unreachable/no fake values, metrics rounding |
| API integration №3 | Один batch на сравнение, registry/cache не отравлен, immutable result и graph identity, real native call, versioned OpenAPI + examples |
| UI №1/№2 | Table↔map, correct explanation context, manual override label, late diagnostics discarded, model/pack switch, errors, browser lifecycle |

Полный демонстрационный сценарий:

1. Поднять чистый принятый backend/DB/model + текущий native/UI. Зафиксировать
   model/feature/graph/calibration identity; выбрать поддерживаемый hazard.
2. Получить реальный prediction batch и explanation через API №3, открыть
   объяснение в Risk Factors №1; убедиться в совпадении prediction/context.
3. Проверить передачу этих probabilities в C++ и отличие safest от shortest на
   тесте с известным рисковым обходом. Числа и objective не вычислять в JS.
4. Открыть per-segment diagnostics и проверить путь/geometry/aggregate metrics.
5. Заблокировать ещё одно использованное ребро: новый scenario route проходит
   допустимый detour, не содержит blocked IDs. Model batch не изменился.
6. Одновременно обычный route и второй scenario дают собственные результаты;
   baseline после сброса идентичен исходному, base graph checksum/metadata прежние.
7. Повторить после reload, с failure/retry и explicit zero override; errors
   не оставляют старый successful path как якобы актуальный.

Synthetic CI fixture делает тест детерминированным; отдельный acceptance с final
artifact №3 подтверждает scientific/model integration на его допустимом domain.
Не скачивать/обучать модель в HTTP request или frontend. Сборочные tests используют
минимальный воспроизводимый artifact, создаваемый по принятой процедуре №3;
бинарные model artifacts и raw datasets в Git не добавлять.

## W12.6. Выход, reviewers и feature freeze

Ориентир №2 — 13 часов: contract/model review 2, composition/boundary 3,
diagnostics/UI 4, integration/CI/report 4. Внешние зависимости учитывать отдельно.
Не сокращать correctness/CI ради оценки и не превращать W12 в W13 performance проект.

- Три пункта №2 выполнены и привязаны к evidence; W11 regressions сохранены.
- Общий checkpoint продемонстрирован через API/native/UI с принятой моделью
  и explanation. Mock explanation и старый W7 artifact сами по себе не acceptance.
- Все required GitHub checks на точном head успешны; main/open PR conflicts
  пересверены по реальным heads и совместному runtime, не по старым #40/#41 SHA.
- Native boundary review №3, shared diagnostics/UI review №1; scientific model
  metrics и SHAP implementation не объявляются результатом работы №2.
- До feature freeze: immutable graph, block/override/isolation, model provenance,
  correct route/diagnostics, error/zero/unreachable и clean-start green.
  Не вводить новые крупные features, пока есть незакрытый Must-have.
- Отчёт содержит exact SHA, команды, passed/skipped/limitations, ссылки на
  принятые контракты и владение зависимостями. Никаких результатов будущих tests
  или обещаний отсутствия конфликтов для ещё не написанного кода.
