# Week 11 — участник №1

Выполнена часть №1 из README: design трёх таблиц и Scenario overlay map.

## Материалы

- `database/ddl/008_scenarios.sql`: reference DDL scenarios, overrides, results.
- `database/docs/week-11-scenarios.md`: ключи, индексы, NULL, транзакции,
  ограничения дизайна и требования к интеграции.
- `contracts/scenario-overlay-v1.md`: предлагаемый контракт наложения.
- `frontend/src/features/scenarios/scenario-overlay.js`: независимый компонент
  валидации и карты; подключён к scenarios.html и production build.

## Показ

После обычной сборки frontend открыть `scenarios.html` через HTTP-сервер.
В разделе Scenario overlay map выбрать directed edge, включить Block,
нажать Apply to preview: ребро красное пунктирное. Снять Block и задать
risk 0: ребро янтарное. Пустой risk наследует baseline; Clear overlay
удаляет все изменения. Обратное направление выбирается отдельно.
Граф синтетический dev-mini, не EU и не загруженный из API baseline.

## Проверки

103 frontend tests passed после интеграции main (8315cb2), включая immutable input, независимые overlays,
unknown/duplicate IDs, graph mismatch, invalid risk, explicit zero,
действия Apply/Clear и ошибку загрузки. Production build прошёл.
Node запускался через runtime приложения: npm отсутствует в PATH shell.
Визуальная проверка браузером и PostgreSQL-проверки DDL не выполнялись.

## Передача команде

№3: review design, Alembic, immutable publication, проверка владельца,
транзакционное сохранение, selection→IDs, Scenario API и orchestration.
№2: request-local overlay в router, blocked/risk semantics, расчёт и
полный simulator UI с результатами; совместный isolation test.
Общий DoD «блокировка → новый маршрут, другие запросы не затронуты» пока
не закрыт: эта поставка закрывает только назначенную часть №1.
