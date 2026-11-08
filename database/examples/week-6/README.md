# Учебные SQL шестой недели

Перенесены из корня без изменения бизнес-логики. Эти скрипты предназначены
только для старой локальной учебной БД `freight_w6`, не для Alembic/MVP БД.
Они содержат записи/DDL; не запускать на общей БД.

Из корня репозитория, используя собственный DSN учебной БД:

```sh
psql "$LEARNING_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/examples/week-6/w6_learning_demo.sql
psql "$LEARNING_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/examples/week-6/w6_save_impacts.sql
```

`w6_install_calculation.sql` подключает reference query через `\ir` относительно
своего нового расположения; текущая директория запуска на этот путь не влияет.
`w6_save_both_methods.sql` — отдельный учебный upgrade для двух методов.
Порядок применения к уже существующей учебной БД зависит от её состояния;
это не поддерживаемый bootstrap проекта.

Локальные незакоммиченные `show_queries.sql`, `database/ddl/show_queries.sql`
и `database/ddl/tester` не переносились и в поставку W9 не включены.
