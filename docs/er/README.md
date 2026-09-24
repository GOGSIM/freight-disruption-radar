# ER v0 — начальные справочники

Статус: Draft для review участника №3 (@GOGSIM).

[Исходник Mermaid](er-v0.mmd) отражает пять таблиц из
[модели данных](../../database/docs/domain-model.md).
Это первый фрагмент модели, а не завершённая ER всей платформы.

В именах на диаграмме `meta_` означает схему `meta`, `core_` — схему `core`.
Например, `meta_data_sources` — это `meta.data_sources`.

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

Открой er-v0.mmd в редакторе с поддержкой Mermaid. Для просмотра в Markdown
скопируй его содержимое в блок с языком `mermaid`. Исходник диаграммы не является SQL
и не создаёт таблицы в PostgreSQL.
