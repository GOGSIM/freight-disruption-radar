# Проверка W2 с участником №3

За основу принят revision 202609250001 из main 2978f17. SQL reference следует ему.

- [x] Reference SQL получен из upgrade offline с текущей naming convention.
- [x] Сохранены BIGSERIAL, meta/core, seed road и имена существующих ограничений.
- [x] Тесты приведены к текущему UNIQUE и CHECK, добавлены инструкции запуска.
- [ ] Запустить reference runner в отдельной пустой PostgreSQL 18 БД.
- [ ] На другой одноразовой БД выполнить alembic upgrade head и migrated runner.
- [ ] Downgrade последней миграции, повторный upgrade и повторные тесты.
- [ ] Сверить metadata с revision: ondelete=RESTRICT отсутствует в metadata.
- [ ] Согласовать защиту external от дублей: nullable synthetic_key в UNIQUE её не даёт.
- [ ] Согласовать продвижение sequence после seed transport_modes(id=1).
- [ ] Проверить seed dev-mini и повторную загрузку на реальном adapter.
- [ ] Проверить /health/ready и DB CI; приложить команды и результаты к PR.

Не менять уже применённый revision ради исправлений: согласованные исправления
реализуются участником №3 новым revision и обновлением metadata. analytics/ml,
усиленные проверки whitespace и partial indexes остаются предложениями следующих изменений.
