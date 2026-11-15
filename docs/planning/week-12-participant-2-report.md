# Неделя 12 — участник №2: реализация и приёмка

9 ноября 2026. Issue [#46](https://github.com/GOGSIM/freight-disruption-radar/issues/46).
Ветка `konash/week-12-participant-2-ml-scenario-routing`, от принятого main
`6ba3a66068750d7e263b76e663b311d41e380cdf` с W11 №1/№2/№3.
Реализована инженерная часть №2; новый additive contract передаётся на review
№3 (native/API) и №1 (shared UI). Общий final-model/SHAP checkpoint остаётся
зависимостью участников, как зафиксировано в плане.

## Соответствие README Week 12 №2

| Требование | Реализация | Доказательство |
|---|---|---|
| ML edge risk fully wired into router | Реальный trusted service → captured batch → отдельный native RiskField; одна модель на четыре variants | Real API/native tests; call-count=1; real PostgreSQL/features/artifact E2E включён в Compose CI |
| Risk segment diagnostics | Native ordered trace из того же path/context, model/manual/base/effective/source, physical distance, native objective, directed geometry | Числовой oracle, signed-int64/zero/partial/invalid tests; Node валидирует context/order/geometry/агрегаты; map↔table |
| Scenario + ML combined route | Manual > model > base, block выше risk; baseline без scenario; четыре searches на одном захваченном batch | Override 0/1, lambda=0, unreachable, сохранение результата/чтение без inference, concurrent graph isolation |

Новый `POST /api/v1/routes/compare-diagnostics` — минимальный consumer/orchestration
стык для нашего UI. Request shape прежний, но новый DTO строго отклоняет bool/string
lambda. Старый `/routes/compare`, response shapes и native методы сохранены.
При проверке OpenAPI все прежние paths/schemas равны версиям из main;
изменения additive. Новый контракт: `contracts/route-risk-diagnostics-v1.md`.

## Данные одного расчёта

Сервер копирует результат одного inference, проверяет исходный список IDs до dict,
затем передаёт model и manual arrays отдельно. Native владеет inputs до GIL release.
Baseline не получает сценарных blocks/manual. Trace строится без второго поиска
и без перечитывания модели. Поиск и trace используют общий edge-cost helper,
старый устойчивый weighted-risk kernel сохранён.

Calculation UUID и versioned SHA-256 batch fingerprint связывают всю пару.
Fingerprint содержит доступные metadata и упорядоченные probabilities, включая
prediction time; он не выдаётся за отсутствующую feature/registry identity.
Scenario pair сохраняется целиком в существующий scenario_results JSON.
Чтение прежнего GET result не запускает inference. SQL schema/migrations не менялись.

Source release, feature calculation, registry/calibration metadata пока неизвестны
и возвращаются null; lineage явно incomplete. Explanation capability unavailable.
Публичная запись по-прежнему закрыта существующим local-development gate.
EU ML/manual risk и ML DB-dashboard не включались.

## Проверки на feature-ветке

- Чистая Release сборка W12 и CTest: **59/59 passed**.
- Полный Python/native suite: **318 passed, 95 skipped, 44 subtests**.
- Frontend Node suite: **137 passed**, production build, typecheck/lint прошли.
- Ruff для изменённых Python, OpenAPI frozen-compatibility и diff checks прошли.
- CI сохраняет восемь jobs; новый native suite запускается явно в cpp-pybind,
  наличие нового method обязательно. Новые persisted tests запускаются в Compose
  после чистого старта и после повторного bootstrap/API restart.

Использовался свежий `build/w12-release/freight_router_py`, не W11 binary.
Локальная Windows сборка: GCC/Ninja, Python 3.12; runtime DLL рядом с module,
strip отключён только в локальном cache из-за кириллического пути. В Git нет
этих binary/cache settings. Docker/PostgreSQL локально недоступны, три W12
persisted tests здесь skipped. Их фактический CI результат/точный head/run URL
фиксируются в PR description после push; skips не названы passes.

Browser QA production UI: manual risk 1 для 103 меняет safest 3000→3600 м;
block 107 возвращает scenario на оставшийся путь; block обоих выходов даёт
unreachable с независимым baseline и пустой trace. Проверены reset, URL reload,
row selection/keyboard и подсветка сегмента. QA использовала настоящий API/C++
с явно synthetic model/storage doubles; это не persisted/scientific acceptance.
Временный QA server остановлен. Screenshot: локальный `build/week12-ui-qa.png`.
Найденная в browser QA гонка isStyleLoaded/setData исправлена и покрыта bootstrap
регрессией с асинхронной загрузкой MapLibre sources.

## Main и текущие PR

Проверены #44 `5d4854c21588bedf313d76d735b00c3176cb0241` (README) и
#45 `8b4bfae2ab471ec2c012d4258ed24292a323653f` (EU overview).
Парные merge-tree с нашей веткой/main и совокупный временный merge чистые.
В combined tree `76acf69ce3213517ac6cfb02db234596c33b7482` production
backend/C++/ML/workflow идентичны нашей проверенной реализации; чужие API/ML
изменения отсутствуют. Чужие commits не включались в нашу ветку.

Combined fresh frontend run: **137 passed / 1 failed** из-за #45: его новый
EU test читает dist до сборки. Воспроизведено отдельно на чистом head #45,
замечание опубликовано inline на frontend/tests/eu-map.test.mjs:6.
После явного prebuild combined frontend: **138/138 passed** и build прошёл.
Это подтверждает runtime совместимость, но не закрывает clean-test дефект #45.
Наша main-only ветка от этой зависимости свободна; порядок CI ради неё не менялся.

## Открытый командный checkpoint

№3 ещё должен предоставить принятые final XGBoost candidate, calibration,
registry metadata и Explanation API; №1 — Risk Factors integration. Наш код
принимает trusted probabilities, но не создаёт эти работы за коллег и не выдаёт
W7 synthetic artifact за final W12 модель. Новый cross-module contract требует
joint review; PR до него draft. Полный hazard→prediction→explanation→weights→
safe route→block→new route закрывается после этих зависимостей и совместной
приёмки. Scope №2 и недостающие командные зависимости перечислены отдельно.
Merge в main этим агентом не выполнялся.
## Исправления по ревью GOGSIM — 10 ноября 2026

- Геометрии сегментов и полного маршрута используют общий построитель,
  ориентирующий каждое ребро по from/to узлам. Направление первой геометрии
  также проверяется; сохранённые file/PostGIS coordinates не изменяются.
  Четыре регрессионных API/native случая разворачивают первый/средний stored
  segment для обоих источников и сравнивают диагностику с прежним REST route.
- Успешный HTTP 200 с недостижимым сценарием сохраняет проверенный envelope,
  baseline segments и result ID. Очищается scenario comparison; reset по-прежнему
  сбрасывает диагностику. Добавлен frontend regression test.
- Полный Python/native suite: 322 passed, 95 skipped, 44 subtests; frontend:
  138 passed, production build passed. Целевые W12/W9/W10 API/native: 54 passed;
  Ruff пройден. Native C++ и frozen response schemas не изменены.
- Для текущей совместимости проверяются main `0f1102f`, наша W13 №49 и
  открытые №50 (ML/Explanation) / №51 (Risk Factors); замечания к peer-контрактам
  публикуются отдельно от исправления нашей ветки. Итоговые SHA, результаты
  интеграции и exact-head CI фиксируются в PR.

## Повторное ревью — 15 ноября 2026

Исправлено замечание GOGSIM о пропущенном risk_lambda: обе проверки identity
и context используют серверный default 2 при наличии risk_context; без него
lambda остаётся 0. Явный 0 сохранён, null не принимается за пропущенное поле.
Регрессии охватывают нормализованный сервером запрос, load/apply workspace и
отклонение null в echoed request. Полный frontend suite — 141 passed, build
пройден. Native/search/REST schemas не изменены. Актуальные main и открытые
PR №49/52/53 проверяются отдельно; итоговая совместимость и CI записываются в PR.
