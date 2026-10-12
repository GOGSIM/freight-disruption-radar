# Неделя 3: грузовые зоны и потоки

Статус: reference SQL для review участником №3. Применение к рабочей БД —
только через Alembic после согласования. Текущий demo API читает app.freight_summary;
он ещё не использует новые core-таблицы.

## Зерно данных и повторная загрузка

- Зона: (source_release_id, source_record_id), MultiPolygon EPSG:4326.
  Полигон адаптер приводит к MultiPolygon; невалидную геометрию отправляет в quarantine.
- Mapping: (source_release_id, coding_scheme, source_code) → одна commodity.
  Коды храним строками, сохраняем ведущие нули. Неизвестный код не превращаем в other.
- Поток: (source_release_id, source_record_id). Стабильный ключ ETL включает все
  исходные измерения, в том числе trade type и сценарий прогноза, если они есть.
  Повторная загрузка сравнивает поля; несовпадение — conflict, не слепой UPDATE.
  Два исходных потока с одинаковыми O-D/commodity не обязательно дубли.
- O-D внутри одной зоны разрешён. Релиз зон может отличаться от релиза потоков:
  совместимую пару фиксирует manifest, loader проверяет обе ссылки до загрузки.
- Период [period_start, period_end). Запрос выбирает точный период и релиз,
  не складывает разные версии и не выдаёт весь год за груз за выбранный день.

## Единицы: проверка перед импортом

По [BTS FAF5](https://www.bts.gov/faf/faf5), исходный объём дан в тысячах tons,
стоимость — в миллионах постоянных долларов 2017 года. Для конкретного файла
сохраняем его release и описание единиц; не переносим соглашение автоматически на FAF6.
Если metadata определяет tons как US short tons, перевод в метрические тонны:
`raw_thousand_short_tons × 1000 × 0.90718474`. Если определение tons отсутствует,
импорт блокируем до уточнения; множитель 1000 сам по себе не нормализует единицу.
Для такого FAF5 value: `raw_million_usd × 1000000`, `currency_code=USD`,
`price_basis=constant-2017`. Расчёт через Decimal, округление только для отображения.
NULL стоимости сохраняем как неизвестное, 0 означает известный нулевой объём/стоимость.
NaN, Infinity, отрицательные числа и неполные сведения о стоимости отклоняются.

## Запросы и индексы

`database/queries/freight_summary.sql`: точный релиз/период, фильтры commodity,
mode, origin, destination. Стоимость группируется по валюте и базе цен. Пустой
набор возвращает 0 строк; API формирует empty state, не fake summary.

| Индекс | Зачем |
|---|---|
| UNIQUE release/record у зон и потоков | Повторная загрузка, выбор релиза, FK release |
| UNIQUE release/scheme/code у mappings | Lookup исходной категории |
| GiST zones.geom | Отбор зон на карте и будущие spatial joins |
| flows origin/destination; destination | O-D фильтры и проверка зависимостей зон |
| flows commodity; mode; mappings commodity | Фильтры и FK lookup |
| flows release/period | Сводка конкретного среза |

Это исходная стратегия. EXPLAIN ANALYZE и сравнение индексов делаем после реального
FAF ingest. Партиционирование и materialized views пока не добавляем.

## Frontend и передача №3

`frontend/dist/analytics.html` — отдельный экран, доступный из главной страницы.
Он использует версионируемые строки `contracts/examples/freight-flows-preview.json`,
основанные на dev-mini CSV: pack, commodity, origin, destination filters и состояния
loading/error/empty. Это локальный mock-контракт для UI, не новый REST endpoint.
Период и база цен dev-mini неизвестны: в UI это указано, год не придуман.
Существующий freight-summary.json содержит только top commodities: фильтровать
весь грузопоток по нему некорректно, поэтому используются полные строки fixture.

Перед подключением real API №3 согласует фильтры и response в Pydantic/OpenAPI,
привязку pack → точный release/period, единицы и обработку неизвестной стоимости.
Нужны Alembic revision, реальный FAF ingest, idempotency test и API integration.
До этого командный W3 DoD не закрыт.

## Как проверить

В отдельной пустой БД PostgreSQL 18 с установленным PostGIS:

```sh
psql "$TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/tests/reference_freight.sql
```

Runner создаёт extension/schema в транзакции, выполняет W2/W3 assertions и откатывает
изменения. Не использовать shared demo. Для БД после согласованной миграции:
`database/tests/migrated_freight.sql`. Имена constraints должны совпасть с reference.

Frontend (Node из .node-version):

```sh
cd frontend
npm test
npm run typecheck
npm run build
python3 -m http.server 8763 --bind 127.0.0.1 --directory dist
```

Открыть http://127.0.0.1:8763/analytics.html.
