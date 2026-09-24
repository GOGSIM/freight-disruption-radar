# ER v0 — начальные справочники

Статус: Draft для review участника №3 (@GOGSIM).

[Исходник Mermaid](er-v0.mmd) отражает пять таблиц из
[модели данных](../../database/docs/domain-model.md).
Это первый фрагмент модели, а не завершённая ER всей платформы.

В именах на диаграмме `meta_` означает схему `meta`, `core_` — схему `core`.
Например, `meta_data_sources` — это `meta.data_sources`.

## Диаграмма

```mermaid
erDiagram
    meta_data_sources ||--o{ meta_dataset_releases : has
    core_countries ||--o{ core_regions : contains

    meta_data_sources {
        bigint id PK
        text code UK
        text name
        text description "nullable"
        timestamptz created_at
    }
    meta_dataset_releases {
        bigint id PK
        bigint source_id FK "composite unique part 1"
        text upstream_version "composite unique part 2"
        timestamptz retrieved_at
        text source_url
        text sha256 "composite unique part 3"
        bigint file_size
        text spatial_scope
        text temporal_scope
        text schema_version
    }
    core_countries {
        bigint id PK
        text code UK
        text name
    }
    core_regions {
        bigint id PK
        bigint country_id FK "composite unique part 1"
        text coding_scheme "composite unique part 2"
        text code "composite unique part 3"
        text name
    }
    core_commodities {
        bigint id PK
        text code UK
        text name
        text description "nullable"
    }
```

## Как читать

- PK — первичный ключ; FK — внешний ключ; UK — уникальное поле.
- `||--o{` — у родительской записи от нуля до многих дочерних;
  у каждой дочерней ровно один родитель.
- Все поля обязательны, кроме description в sources и commodities.
- Комментарии composite unique обозначают части одного составного ключа,
  а не уникальность каждого поля по отдельности.

## Связи и ограничения

| Родитель | Дочерняя таблица | FK | Кардинальность |
|---|---|---|---|
| meta.data_sources | meta.dataset_releases | source_id → id | 1:N |
| core.countries | core.regions | country_id → id | 1:N |

Предлагаемые составные UNIQUE:

- dataset_releases: (source_id, upstream_version, sha256).
- regions: (country_id, coding_scheme, code).

Первый ключ зависит от согласования гранулярности релиза. CHECK, правила удаления
и остальные вопросы описаны в domain-model.md; ER их не заменяет.

У commodities сейчас нет связей с остальными четырьмя таблицами.
Связи с freight_flows и commodity_mappings появятся при следующем расширении.

## Просмотр

На GitHub открой этот README в ветке с изменениями: блок Mermaid выше отображается
как схема таблиц и связей. Устанавливать программу для открытия .mmd не требуется.

При изменении er-v0.mmd обновляй также блок Mermaid в этом README, чтобы они
совпадали. Исходник диаграммы не является SQL и не создаёт таблицы в PostgreSQL.
