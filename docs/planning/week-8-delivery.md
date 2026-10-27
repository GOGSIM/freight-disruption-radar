# W8: передача части участника №1

## Что изменилось

Главная страница теперь показывает итоговую аналитику из PostgreSQL. Выбор включает сохранённый расчёт события, точный выпуск/период грузов и версию OD-маршрутов. Сводка и категории не дублируют грузы по числу пересечённых рёбер. Покрытие маршрутами и происхождение данных видны отдельно.

Карта включает дороги, грузовые зоны, нагрузку, геометрию события, затронутые дороги, ML-риск, shortest/safest. Маршруты разрешены только для графа C++, совпадающего с выбранной БД по release/version, рёбрам, топологии, длинам и геометрии. Старые результаты очищаются при смене выбора. При ошибке ML основные данные остаются доступны.

Прежний демонстрационный обзор сохранён как `demo.html`; он не является главным экраном MVP. Новый экран не использует его endpoints с fixture fallback. Начальное состояние без выбранных данных показывает «—», ошибка не подменяется нулём. `analytics.html` остаётся старым явно помеченным preview; рабочая аналитика находится на `index.html`/`mvp.html`.

БД: новая миграция `202610230001`, после исправлений W7. Уникальность external учитывает checksum; разные файлы одной версии допустимы. Уникальность synthetic key, CHECK координат и пять индексов добавлены без переписывания старых миграций. Существующие плохие данные приводят к отказу upgrade, а не удалению. [Аудит](../../database/docs/week-8-integrity-audit.md).

## Проверки

- Frontend: 69 тестов и сборка.
- Общий Python-прогон: 98 passed, 63 skipped, 44 subtests; DB-тесты запускаются отдельно, некоторые ML-тесты требуют XGBoost.
- Финальный DB/native-прогон: 51 passed без пропусков, включая миграцию, audit, MVP, W6, W7 и C++ OD assignment.
- Дополнительно: W7 до upgrade — 34 passed; после upgrade — 19 passed; после downgrade/re-upgrade — 38 passed.
- Браузер: на синтетическом dev-mini 150 000 т, покрытие 100%; NOAA shortest 3 км, safe 3,6 км. Модель реально обучена на учебной истории. При смене события старые overlays очищаются. FEMA без готовых признаков даёт HTTP 503 для ML/маршрута, а грузы/диаграммы остаются доступны.

Объёмы в проверке прочитаны из CSV через БД, не вшиты в HTML. Период учебной загрузки задаётся отдельно, так как исходный dev-mini CSV не определяет его. Сумма per-edge нагрузки не является общей суммой грузов. Для рёбер без ML override маршрутизатор использует базовый риск; у dev-mini это учебные значения.

## Запуск на новой локальной БД

Установить зависимости проекта `backend`, `db`, `ml`, `test`, собрать C++ pybind и добавить каталог модуля в `PYTHONPATH`. Для frontend нужен Node 24 и `npm ci` в `frontend`.

Задать `DATABASE_URL` и `ALEMBIC_DATABASE_URL` для отдельной пустой PostGIS БД. Не применять команды seed к общей базе.

```bash
python -m alembic upgrade head
python -m scripts.seed_mvp_demo --period-start 2026-01-01 --period-end 2027-01-01
python -m ml.cli build-features --input data/sample/dev-mini/ml/historical-source-v1.jsonl --output /tmp/w8-features.jsonl
python -m ml.cli train --dataset /tmp/w8-features.jsonl --artifact-dir /tmp/w8-trained-model
```

В `metadata.json` полученной модели взять `model_version`, поместить каталог артефакта в `$MODEL_ROOT/$RISK_MODEL_VERSION`. Задать эти две переменные и `RISK_FEATURES_PATH` абсолютным путём к `data/sample/dev-mini/ml/risk-features-v1.json`. Это подготовленный учебный export признаков, а не заявка на production pipeline DB→ML.

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

В отдельном терминале:

```bash
VITE_API_URL=http://127.0.0.1:8000/api/v1 node frontend/scripts/build.mjs
python -m http.server 8080 --bind 127.0.0.1 --directory frontend/dist
```

Открыть `http://127.0.0.1:8080/`, выбрать расчёт NOAA, нажать «Показать», затем «Сравнить». Для реальных данных нужны соответствующие ingest/маршруты/model export команды команды; учебный seed ничего не подменяет автоматически.

## Границы передачи

Ветка передачи — `weak8`; PR и слияние в main остаются отдельными шагами. Реализация совместима с изменениями W7 участника №2 из main. Пользовательские незакоммиченные SQL исключены из поставки W8. Docker не установлен, поэтому clean-start контейнеров не проверен. Командные review, общий OpenAPI freeze, real-data acceptance и DB→ML orchestration №3 остаются отдельными gates.
