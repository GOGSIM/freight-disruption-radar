# Contributing

Главные правила проекта находятся в `README.md`. Короткая версия:

1. Никто не работает напрямую в `main`.
2. Каждая существенная задача имеет GitHub Issue.
3. Ветка создаётся от свежего `main`: `feat/...`, `fix/...`, `docs/...`, `perf/...`.
4. Commits используют Conventional Commits.
5. Merge только через Pull Request и review.
6. Основная merge strategy — Squash merge.
7. Нельзя коммитить `.env`, secrets, raw datasets, model artifacts, build output.
8. Если меняется межмодульный контракт — сначала обновляется contract/OpenAPI/fixture, затем реализация.
9. Изменения DB schema: design owner №1, Alembic mechanics №3, review обязателен обоими.
10. Изменения shared frontend foundation требуют review №1 и №2.
