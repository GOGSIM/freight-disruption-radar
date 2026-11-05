# Week 10 — участник №1

Ветка `weak10`, основа — `weak9` с интегрированным main. Задачи участника №1
из README: review Eurostat→core, EU layers/charts, nullable monetary value.

## Реализовано

- `international.html`: карта настоящих полигонов NL/DE, переключение слоёв,
  центроиды GDACS, диаграмма тоннажа, таблица событий, выпуски источников.
- `GET /api/v1/international`: согласованный read-only снимок PostgreSQL.
  Фильтры включают выпуск, год, road и проверенные GISCO-зоны. При неполном
  импорте или несовпадении provenance возвращается 409, без подмены US/demo.
- GISCO loader проверяет SHA-256 и размер исходного файла; повторная загрузка
  сохраняет идентичные зоны. Изменённая опубликованная зона отклоняется;
  весь импорт выполняется в одной транзакции. Сравнение геометрии через EWKB
  не теряет точность координат при повторном импорте.
- Отсутствующая денежная оценка остаётся `null` в API и «Нет данных (NULL)»
  в интерфейсе. USD, EUR и нулевое значение не подставляются.
- При reload/error старые показатели и слои очищаются; запоздалые ответы
  игнорируются. Существующие поля и пути API сохранены. Новый endpoint и
  модели добавлены в OpenAPI snapshot. Старый `/freight/summary` сохраняет
  свой контракт с числовой USD-оценкой и не используется для этого EU-среза.

## Проверенный mapping

| Поле источника | core / проверка |
|---|---|
| `c_load=NL`, `c_unload=DE` | `origin_zone_id`, `destination_zone_id` из одного GISCO release |
| `geo=BE`, `tra_type=TOTAL` | перевозки бельгийских операторов; не весь поток NL→DE |
| `time=2024` | `[2024-01-01, 2025-01-01)` |
| `unit=THS_T` | 31 и 13 тыс. т → 31 000 и 13 000 тонн |
| `GT01` | `agriculture`, release-scoped `NST2007` mapping |
| `GT04` | `food`, release-scoped `NST2007` mapping |
| денежная оценка отсутствует | `monetary_value`, `currency_code`, `price_basis` = NULL |

API проверяет оба canonical code, mapping, отсутствие денежной оценки и
происхождение зон. Это ровно два детальных товара выбранного выпуска,
не сумма TOTAL плюс детали. GDACS выводится как центроиды, не footprints.
Годовой тоннаж не называется потерями от конкретного события или pre-event
ML-признаком. US-модель для EU не запускается.

## Загрузка и зависимости

Manifests Eurostat/GDACS совпадают с PR #30 участника №3. DB sinks для этих
источников находятся в PR #30 и должны быть интегрированы после его review.
В `weak10` они не скопированы и не заменены другим ETL. Без соответствующего
импорта EU-страница показывает недоступность данных, а не демонстрационные числа.
Маршрутизация EU, дорожный граф и performance smoke принадлежат участнику №2.

После миграций и интеграции ETL из PR #30:

1. Сохранить оригинальные ответы URL из трёх manifests в `data/raw/week-10-eu/`:
   `countries-2024.geojson`, `eurostat.json`, `gdacs.json`. Raw не коммитить.
   Если upstream обновился, loader отклонит другие байты; нужен отдельно
   проверенный новый manifest/release, а не отключение проверки хеша.
2. Загрузить границы и записать напечатанный `zone_release_id`:

   ```sh
   python -m scripts.load_eu_boundaries \
     --input data/raw/week-10-eu/countries-2024.geojson \
     --database-url "$DATABASE_URL"
   ```

3. Передать этот ID вместо `ZONE_RELEASE_ID`:

   ```sh
   python -m etl.cli ingest eurostat \
     --manifest contracts/data-packs/eu-nl-de-be-2024/manifest.yaml \
     --input data/raw/week-10-eu/eurostat.json \
     --database-url "$DATABASE_URL" --zone-release-id ZONE_RELEASE_ID
   python -m etl.cli ingest gdacs-geojson \
     --manifest contracts/data-packs/eu-nl-de-be-2024/gdacs-manifest.yaml \
     --input data/raw/week-10-eu/gdacs.json --database-url "$DATABASE_URL"
   ```

4. Запустить существующий API, собрать frontend с его обычной API-конфигурацией
   и открыть ссылку «EU» на странице Data Packs (`international.html`).

Границы: [GISCO countries 2024](https://gisco-services.ec.europa.eu/distribution/v2/countries/),
© EuroGeographics, 1:20 млн, EPSG:4326. URL, timestamp, SHA-256 и размер
закреплены в `boundaries.json`; атрибуция сохранена на странице.

## Проверки

- Backend/ETL: 130 passed, 75 skipped без настроенной БД; 40 subtests passed.
- Адресные PostgreSQL/PostGIS + OpenAPI: 11 passed; rollback после частичного
  импорта, повторный импорт высокоточных координат, NULL, неверные zone/mapping/
  period и неполный freight срез.
- Frontend: 93 passed; production build проходит.
- Ruff новых Python-файлов проходит.
- На отдельной временной БД загружены настоящие GISCO, Eurostat и GDACS через
  DB sinks PR #30: два запуска, второй без дубликатов; 44 000 тонн, 3 события.
  В браузере проверена карта настоящих границ и центроидов.
- CI `db-bootstrap` запускает новые DB-тесты после миграций; они используют
  транзакционный откат и не скачивают внешние файлы.

Корневые README, Compose, Dockerfiles и настройки не изменены. Новых миграций
и SQL в корне нет. Пользовательские незакоммиченные SQL не включены в работу.
Результат закрывает часть №1; общий командный DoD W10 требует интеграции ETL
и EU router других участников.
