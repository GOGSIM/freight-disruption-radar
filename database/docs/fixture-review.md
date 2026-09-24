# Проверка совместимости с dev-mini

Основание: локальная копия bootstrap в freight-radar-team, 2026-09-24.
Файлы fixtures не изменялись. Результаты ниже — анализ контрактов, не запуск БД.

| Поле / пример | Модель W1 | Действие до ingest |
|---|---|---|
| manifest url=null, sha256=null | synthetic допускает NULL provenance | №3 задаёт provenance_kind и synthetic_key; фиктивные значения не нужны |
| manifest без retrieved_at/file_size/schema_version | retrieved_at/file_size nullable для synthetic; schema_version обязательна | Явная константа dev-mini-loader-v1 у adapter; не подставлять фиктивное время/размер |
| zones: zone-west/zone-east | Внутренние bigint IDs | Сохранять исходные коды и строить явный lookup |
| hazards: haz-1 | Внутренний bigint ID | Исходный ID отдельно; API ID не обязательно равен DB ID |
| FOOD / CHEM | lower-case code пока предложение | Согласовать mapping/API codes; не менять текущие JSON без №3 |
| weight_tons / total_tonnage | Канонические метрические тонны | Подтвердить единицу; FAF/поставщик не задаёт core единицы автоматически |
| value_usd | monetary_value + currency + price_basis | USD известна, база цен требует фиксации |
| flows без периода | period_start/end обязательны | Задать синтетический период явно; не угадывать по дате hazard |
| distance_m | length_m | Явное переименование в loader |
| fixture_risk | Отдельный test risk overlay | Не сохранять как ML prediction или hazard severity |
| expected route [101,103,105] | ordered EdgeId route | Сумма lengths 3000; alternate [107,109,111] = 3600 |
| exposure = 90000 / 140000000 | Обе категории одной O-D | Согласовать фильтр либо исправить пример на 150000 / 240000000 |

## Матрица будущих проверок

| Сценарий | Ожидаемый результат | Где проверять |
|---|---|---|
| Геометрия пустая/невалидная/SRID не 4326 | Отклонение или явный quarantine | ETL + DB geometry constraints |
| Узел ребра из другого снимка | Ошибка составного FK | DB |
| Нет подходящего node у зоны | unresolved + reason | Connector ETL |
| Ошибочный порядок рёбер | Не сохранять ok assignment | Loader / integration |
| Два commodities одной O-D | Один маршрут, два flow contributions | Integration |
| Несколько intersecting geometries одного hazard | Уникальные impacted edge IDs | SQL integration |
| Несколько affected edges одного flow | Одна contribution flow | SQL exposure |
| Неизвестная стоимость | NULL, не 0 | DB/API/UI |
| Смешанные валюты/базы цен | Раздельные суммы либо явная конвертация | API analytics |

Ни один сценарий не помечен как выполненный DB-тест: исполняемой схемы здесь нет.


Исправление P2 по provenance включено в модель и ER. Существующий manifest не
требует изменения ради seed; external provenance остаётся обязательным.
transport_modes включён в начальный scope, seed dev-mini явно выбирает road.
