# W17: разрешение конфликта расширенного freeze scope

Дата: 03.12.2026, Europe/Moscow. Участник №2.
Проверенный объединённый source: `7bdc9446cf002cc8e6f7f795f3244cf7038f1b98`.
Следующий documentation commit не меняет scoped source.
Основание — [замечание №3](https://github.com/GOGSIM/freight-disruption-radar/pull/71#issuecomment-7388181575),
роль №2 и правила совместной интеграции [плана W17](week-17-unified-product-plan.md).

## Разрешение конфликта

Актуальные refs: main `63d666eea08aade32011625c3a0af88de64f2a2e`,
#68 `d8d49b3fd5187be28162fc6de8519353dfb1725a`,
#69 `891f771c6e230de87cc617710a44a17f6260705b`,
прежний опубликованный #71 `67a9e4e3c224a717969ad4d52a6ac6bb986fa4bf`.

В #68 `.dockerignore` добавлен в оба executable scopes. Он меняет Docker build
context даже при неизменных байтах Dockerfile/исходников; новые четыре регрессии
проверяют dirty и committed изменения для обоих компонентов.

Merge #68 подтвердил ровно один конфликт: `docs/routing/router-freeze-w17.json`.
Выбран новый **цельный** manifest #68; merge `2bccb53` сохраняет авторские коммиты.
Затем включён #69 merge-коммитом `7bdc944`: слой перекрытия виден над совпадающими
маршрутами. Без актуального #69 два map/test файла не соответствовали бы joint.

Оба актуальных inventory JSON побайтово совпадают с #68. В каждом по три новых
полных records; выбраны `joint`: router **598 файлов**, backend **435 файлов**.
Прежние дополнительные `p2-review-20261202` / `p2-draft-retry-20261202` относятся
к старому scope и остались историческими в Git. Они не перенесены в новые JSON.
Новый capture и смешивание допустимых per-file hashes не потребовались.

Наши unified runtime и draft/history/roads tests побайтово совпадают с прежним
#71. Сохранены все исправления ввода/истории/повторной загрузки/черновика; чужие
изменения не переписывались. Main и ветки участников не менялись.

## Проверки

- Обе точные команды активных CI steps прошли на объединённом source:

  ```text
  python -m scripts.verify_w17_freeze --component router --check docs/routing/router-freeze-w17.json
  python -m scripts.verify_w17_freeze --component backend --check docs/release/backend-freeze-w17.json
  ```

- Оба `--require-integrated` ожидаемо отклоняют pending=3. Правило принятия
  зависимостей не отключено; выбор joint не является разрешением release.
- Node 24.22.3: **316 relative +316 absolute frontend tests**, 0 failed/skipped.
  Абсолютный API URL с завершающим слешем; lint/typecheck/build прошли.
- Frozen host Python: **59 passed, 1 skipped**, 1 warning, 83,53 с.
  W17 freeze/.dockerignore, исторические router/backend freeze guards,
  W16 rehearsal compatibility и OpenAPI. Единственный skip требует native.
- Независимое ревью карты не нашло P1/P2: изменён порядок closures, сохранены
  road parts, ready всех частей, visibility, style retry, markers и lifecycle.
- Независимая сверка inventories проверила fingerprints, SHA-256 и размеры
  **577 уникальных Git blobs**. Все actual scoped entries этого checkout точно
  совпадают с joint; дополнительных P1/P2 в изменении scope не найдено.
- Четыре исторических W16 JSON/checker blobs идентичны main. Сами `.dockerignore`,
  Dockerfiles, native/backend/ML runtime, данные, migrations и locks не менялись.

Инвентарь указывает source #68 `d39ca78`, source #69 `891f771`, source #71
`67a9e4e` и joint source `55716c8`, предшествующий inventory commit.
Integration source objects `1258c937` и `55716c82` отсутствуют в локальной Git object
database: их whole-tree provenance не объявляется независимо подтверждённым.
Вместо этого проверена непосредственно полная scoped projection фактического
объединения. Whole-tree SHA текущего checkout не подменяется записанным SHA.

Участник №2 подтверждает состав router/UI scope и совпадение текущих источников
с новым joint в проверенной области. Это не новый семантический аудит каждого
из 598 файлов и не общее одобрение всей W17.

## Границы подтверждения

Docker daemon на этой машине выключен. Новый native/PostGIS/browser прогон,
Docker build, fresh Photon и dump/restore в этом исправлении не выполнялись.
Результаты прежних source и прогоны №3 остаются отдельным evidence.
Машинные логи — ignored `build/week17/review-dec03/`.

Финальные merge-tree проверки повторяются перед push против main/#68/#69.
База PR — `codex/week17-participant3`, Ready сохранён; нового PR нет.
A27, независимое реревью и итоговый командный sign-off остаются открытыми.
Remote Actions оцениваются отдельно; отсутствие runs/statuses не означает green.
