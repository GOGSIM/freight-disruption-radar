# Week 16 — DB freeze и демонстрация, участник №1

## Зафиксированная область

Ревизия Alembic: `202611160001`. Каталог Week 15 содержит 29 relations и 14 functions
в схемах `meta`, `core`, `analytics`, `ml`. Новых миграций и индексов в Week 16 нет.
`database/audits/week-16/freeze.json` фиксирует SHA-256 десяти миграций, каталога
`database/docs/week-15-schema.json` и четырёх демонстрационных SQL-запросов.
Чтение и запись выполняются явно в UTF-8; перед хешированием CRLF нормализуется в LF.
Это позволяет проверить тот же checkout на Windows без `PYTHONUTF8=1`.

Проверка выявляет добавленные, удалённые и изменённые миграции. В режиме подключения
к БД она дополнительно сравнивает установленный каталог с зафиксированным:
колонки, ограничения, индексы, триггеры, views и определения функций.
Транзакция `REPEATABLE READ, READ ONLY` не изменяет данные.
Схема `app`, роли, ACL, инфраструктура, конфигурация API/ML и маршрутизатор не входят
в этот DB freeze. Итоговый release tag и общая приёмка остаются отдельной задачей.

При необходимом изменении схемы сначала согласовать изменение, добавить новую
миграцию, прогнать чистую установку и восстановление Week 14, обновить каталог
и manifest в одном PR. Нельзя просто пересчитать хеши ради зелёной проверки.

## Финальные SQL/PostGIS запросы

Файлы находятся в `database/queries/week16/` и запускаются проверяющим скриптом
с параметрами psycopg:

- `context.sql`: однозначный dev-mini run, версия маршрутов и выпуск грузов за 2026 год.
- `affected.sql`: реальный вызов `analytics.affected_roads` с параметрами выбранного run;
  сверка ID и геометрии каждого ребра с сохранённым слоем API.
- `exposure.sql`: вызов `analytics.freight_exposure`; сверка всех товарных строк
  с API и независимого общего тоннажа исходных потоков.
- `eu-freight.sql`: выпуск Eurostat, привязанный API к проверенному manifest;
  31 000 т agriculture + 13 000 т food = 44 000 т. Денежная стоимость остаётся NULL.

Слои EU сверяются с SQL по геометриям и количествам: две границы NL/DE и три
центроида GDACS. Центроид события не является контуром затопления; тоннаж
не является оценкой ущерба. Dev-mini помечен как synthetic, ML-риск EU недоступен.

Это проверка корректности демонстрации, а не измерение производительности.
Ускорение из синтетического прямого WHERE Week 13 не переносится на
`affected_roads`; reference index не добавляется в production schema.

## Воспроизведение

Проверка файлов без PostgreSQL:

```sh
python -m scripts.verify_week16_db --files-only
python -m pytest etl/tests/test_week16_freeze.py etl/tests/test_week15_docs_encoding.py -q
```

Проверка живой схемы требует `DATABASE_URL` и psycopg:

```sh
python -m scripts.verify_week16_db --output /tmp/week16-freeze.json
```

Для полного прогона нужен отдельный, не изменяемый параллельно demo project.
Запустить существующую репетицию Week 15 дважды: первая загрузка и повторная
загрузка с теми же идентификаторами. Для приватного release asset требуется
`GITHUB_TOKEN` с правом Contents read либо локальный проверенный ZIP через `--archive`.

```sh
python -m scripts.bootstrap_demo
python -m scripts.bootstrap_demo --skip-build
docker compose -p freight-w15-demo exec -T api python -m scripts.verify_week16_db --api-url http://localhost:8000 --output /tmp/week16-db.json
docker compose -p freight-w15-demo cp api:/tmp/week16-db.json data/processed/week16-db.json
npm install --prefix /tmp/week16-browser playwright@1.56.1
/tmp/week16-browser/node_modules/.bin/playwright install chromium
W16_PLAYWRIGHT_MODULE=/tmp/week16-browser/node_modules/playwright/index.mjs node scripts/week16_browser.mjs data/processed/week16-db.json
```

`--api-url` требует живую БД; `--files-only` с ним запрещён. Проверка SQL/API
рассчитана на закреплённую демонстрацию, а не произвольную пользовательскую БД.
API читает в отдельных транзакциях, поэтому во время сверки загрузки данных
и редактирование сценариев должны быть остановлены.

Браузер открывает настоящие MVP/EU страницы без подмены запросов, выбирает
контекст SQL-проверки и сверяет отображаемые показатели. Размеры: 320, 768, 1280 px.
Проверяются готовность WebGL-карты, synthetic-подпись, NULL, отсутствие JS-ошибок.
Сохраняются шесть PNG и JSON. Это не ручная проверка screen reader и не гарантия
совместимости со всеми GPU/браузерами. Для других портов используются
`W16_API_URL` и `W16_FRONTEND_URL`.

## CI и артефакты

Локально 21 ноября 2026 проверены PostgreSQL 18/PostGIS 3.6 в отдельном Docker
project и обе страницы в Chromium: 150 000 т / 150 000 т exposed / 6 рёбер для
dev-mini; 44 000 т / 2 границы / 3 события для EU. Тринадцать целевых Python-тестов
прошли. JSON-результат сохранён в `database/audits/week-16/local-verification.json`.
Повторная загрузка прошла с неизменными идентификаторами выпусков. Первая локальная
попытка bootstrap попала в окончание инициализации PostgreSQL и получила
connection refused; после завершения инициализации запуск прошёл. Поэтому
локальный результат не заявляется как успешный clean-start с первой попытки.

`week15-participant1-db-docs` проверяет freeze после чистых миграций, а также
Windows checkout и регрессию cp1251. `week15-demo` сохраняет прежний двойной
bootstrap, затем запускает SQL/API и Chromium. Артефакт
`week16-participant1-demo` содержит `week16-db.json` и `week16-browser/`.
Отчёт содержит хеш freeze, ревизию, проверенный контекст и числа; stdout не
содержит строку подключения или токен. Статус `database_checked: false`
означает только проверку файлов и не подтверждает работу БД.

Перед передачей на итоговую приёмку требуется зелёный CI конкретной версии PR.
Backup/restore проверяется существующими отдельными gates Week 14, которые
не заменяются этой сверкой каталога.
