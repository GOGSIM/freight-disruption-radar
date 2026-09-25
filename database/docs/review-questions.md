# Review начальной модели — участник №3

Автор: участник №1. Reviewer: @GOGSIM. Статус: Week 2 decisions accepted for the first Alembic migration.

Материалы: [модель](domain-model.md), [ER](../../docs/er/er-v0.mmd).

## Решения до реализации миграций

| Вопрос | Предложение №1 | Что нужно проверить №3 |
|---|---|---|
| Гранулярность релиза | External файл/архив; synthetic versioned pack | Совместимость с provider manifest и многофайловыми наборами |
| Повторный ingest | Два partial UNIQUE для external/synthetic | Повтор использует тот же release; попытки отдельно в ingestion_runs |
| Локальные источники | Synthetic допускает NULL provenance | synthetic_key, loader schema_version, отсутствие фиктивных значений |
| Время | timestamptz, timezone-aware UTC | retrieved_at — первое получение; последующие попытки отдельно |
| Идентификаторы | bigint, внутренние ID отдельно от source IDs | Способ генерации ID и воспроизводимость seed |
| Справочники | Канонические страны/товары, отдельные mappings | Источник, версия и неизвестные коды |
| Регионы | UNIQUE(country_id, coding_scheme, code) | Классификации, ведущие нули, обновления границ |
| Удаление | Запрет при существующих ссылках | Явные FK actions, отсутствие случайных каскадов |

## Проверки будущих миграций

- [x] Шесть стартовых таблиц (включая transport_modes), поля, nullability и FK совпадают с моделью.
- [x] Повторные коды и составные ключи отклоняются.
- [x] Несуществующие source_id / country_id отклоняются.
- [x] Пустые обязательные строки и отрицательный file_size отклоняются.
- [x] Неверный формат sha256 отклоняется.
- [x] Необязательное description принимает NULL.
- [x] Один код региона разрешён в разных coding_scheme.
- [x] Удаление используемого родителя не уничтожает дочерние данные.
- [ ] На отдельной тестовой БД проверены upgrade, downgrade и повторный upgrade.

Чекбоксы выше отражают правила, перенесённые в первую Alembic migration
`202609250001_week2_foundation.py`. Отдельный DB прогон остаётся обязательным
перед merge: `alembic upgrade head`, DB constraint tests, `alembic downgrade base`,
повторный `alembic upgrade head`.


## Дополнение W1: обязательные решения перед реализацией

- Проверить [расхождения fixtures](fixture-review.md), особенно exposure и provenance.
- Утвердить grain flows, период, метрические тонны, currency и price_basis.
- Утвердить snapshot identity (network_release_id, graph_version) и composite FK.
- Утвердить неизменяемость connectors после assignment и версию routing tie-break.
- Согласовать stable IDs API отдельно от DB IDs.
- Согласовать стратегию неизвестных mappings и invalid geometry quarantine.
- Review №2: направленность графа, int64 EdgeId, source=target/unreachable.
- Review №2 UI: [макет](../../docs/wireframes/map-analytics.md).


## Regression cases по замечаниям GOGSIM

- [x] Seed текущего dev-mini допускает NULL url/sha256 и отсутствующие retrieved_at/file_size.
- [x] Synthetic release обязательно имеет synthetic_key; повтор не создаёт дубликат.
- [x] External release без provenance отклоняется; synthetic exemption не включается по умолчанию.
- [x] Заполненный checksum/size проверяется и в synthetic-режиме.
- [x] transport_modes входит в первую миграцию; road seeded явно, дубликат отклоняется.
- [ ] freight_flows.transport_mode_id ссылается на существующий mode.
