# W17: черновик при неуспешном возврате в территорию

Дата: 04.12.2026, Europe/Moscow. Участник №2.
Runtime: `01caec4b758f6f77f0dd07328881eadcf60bf576`.
Основание — [P2 GOGSIM к PR71](https://github.com/GOGSIM/freight-disruption-radar/pull/71#discussion_r4796048782)
(review6184181249), роль №2 и A14/A25 [плана](week-17-unified-product-plan.md).
Последующий commit документации/inventory не меняет runtime.

## Причина и исправление

После capabilities503 живой черновик сохранялся при уходе из Demo. Но возврат
в Demo при продолжающемся отказе оставлял пустое состояние загрузки. Следующий
reload записывал его поверх сохранённых name/overrides/A/Б. Предыдущее
[исправление повторного reload](week-17-draft-retry-2026-12-02.md) этого перехода
между территориями не покрывало.

Controller теперь хранит ожидающее восстановление отдельно от пустого состояния.
Все четыре места сохранения черновика используют один guard. Повторный отказ
не потребляет восстановление; свежие capabilities и дороги должны подтвердить
прежнюю pack/graph/network identity. Исходный URL target и защита от устаревших
ответов сохраняются. Новая identity не получает старые overrides.

Настоящий ввод, явная очистка или reset отменяют ожидающее восстановление;
выбранный пользователем request/saved-контекст имеет приоритет над кешем.
Закрытие поиска, смена вкладки и ошибки preflight не считаются новым вводом.
Нажатие «Построить» до готовности дорог не уничтожает черновик. Late response
не может восстановить старый ввод поверх правок пользователя. Восстанавливаются
только небольшие поля; расчёт и публикация по-прежнему требуют явной кнопки.

Изменены только `frontend/src/app/unified/controller.js` и
`frontend/tests/unified.test.mjs`. Форматы API, исходные координаты после resolve,
строковые signed-int64 IDs, identity headers, EU arrival states и существующий
native Scenario core сохранены. Backend/C++/DDL/ML/workflow/locks не менялись.

## Проверки

- До исправления два теста точного сценария ревью падали на исходном runtime.
- Добавлены16 regressions: capabilities/roads503, повторные отказы, возврат через
  pack/history, name/A/Б/lambda/pinned context/closure101/manual0, явный расчёт,
  приоритет URL/saved-сценария, reset/clear, поздний ответ с новым вводом,
  закрытие поиска и preflight до готовности дорог.
- **126 targeted tests**, затем **332 relative +332 absolute frontend tests**,
  0 failed/skipped. Node24.22.3. Абсолютный API URL проверен с завершающим слешем;
  lint/typecheck/check-unified/build прошли. Итоговый dist собран с `/api/v1`.
- Браузер: настоящий Demo baseline →closure101 →имя →capabilities503 →новое имя
  →Houston →Demo при503 →восстановление API →reload. Вернулись новое имя,
  closure101 и исходные A/Б. Число POST осталось2; только явное «Построить»
  увеличило его до4. Показаны исходные3/3,6км и один canvas; console error/warn пусты.
- Браузерный QA wrapper явно подменял только Demo capabilities на503. Остальные
  HTTP/native/PostGIS запросы выполнялись в существующем изолированном тестовом
  стеке. Это не отказ настоящей БД и не проверка публичного Photon. Новая сборка
  Docker image, обучение и dump/restore не выполнялись; прежние прогоны
  backend/native не выдаются за свежие результаты этого source.

Машинные логи, browser evidence и QA wrapper находятся только в ignored
`build/week17/review-dec04/` и dist. В Git они не включены.

## Integrity и совместимость

В текущий расширенный router scope добавлен **цельный** candidate
`p2-pending-recovery-20261204` из committed runtime выше:598 файлов. От текущего
`joint` отличаются только два указанных frontend файла. Три исходных expanded-scope
records сохранены1:1, `.dockerignore` остаётся в scope. Старые records с прежним
scope не возвращены. Backend inventory не менялся и выбирает `joint` из435 файлов.
Исторические W16 JSON/checkers не изменены относительно main.

Обе штатные W17 CLI integrity-команды проходят. `--require-integrated` для обеих
ожидаемо отклоняет три pending PR; списки не очищались для получения зелёного gate.
Это проверка состава и байтов кандидата, а не разрешение merge/release.

Проверены main `63d666eea08aade32011625c3a0af88de64f2a2e`,
#68 `d8d49b3fd5187be28162fc6de8519353dfb1725a` и
#69 `891f771c6e230de87cc617710a44a17f6260705b`.
Оба dependency head уже входят в нашу историю. Трёхсторонняя проверка не выявила
текстовых конфликтов. Работа остаётся в нашей ветке; main и чужие ветки не менялись.
Независимое ревью итогового runtime не нашло дополнительных P1/P2 в исправлении.

База PR71 `codex/week17-participant3` и статус Ready сохраняются. Новое реревью
GOGSIM, A27 и итоговый командный sign-off остаются открытыми. Отсутствие remote
Actions runs не означает успешный CI; его состояние проверяется после публикации.
