# W17: сохранение черновика после неудачной перепроверки

Дата: 02.12.2026, Europe/Moscow. Участник №2.
Runtime: `28bb4510af20e00aee45fc19873b142a6ea4b791`.
Основание — P2 в [комментарии к PR 71](https://github.com/GOGSIM/freight-disruption-radar/pull/71#issuecomment-7342125610),
роль №2 и A14/A25 [плана](week-17-unified-product-plan.md).
Последующий inventory/docs commit не меняет runtime. Предыдущее
[ревью](week-17-review-2026-12-02.md) относится к своему исходному SHA.

## Причина и исправление

Первый reload сохранял правильный draft и очищал scenario. После roads503
capabilities уже возвращались; второй reload перезаписывал тот же draft
очищенными name/overrides. При capabilities503 identity вообще отсутствовала,
поэтому свежие правки могли не сохраниться при уходе с территории.

Теперь reload очищает дороги и результаты расчёта, но оставляет небольшой
editable draft: endpoints, name, overrides, lambda и pinned risk context.
Запись/чтение прежнего checkpoint не заменяет эти живые поля. Сохранённые
scenario/result IDs и geometry не удерживаются как актуальный результат.

Pending overrides привязаны к прежней pack/graph/network identity. Новые caps
с другой identity атомарно снимают их; свежие дороги валидируют сохранённые
overrides. Пересчёт и публикация по-прежнему требуют явного действия.

Для save во время отсутствия caps хранится не более трёх последних identity
строк. Этот fallback разрешён только сохранению: read требует реальную текущую
identity. Count/UTF-8 bounds черновиков сохранены, clear очищает оба хранилища.
Настоящее изменение endpoint/risk снимает старые overrides; изменение названия
сохраняет остальные поля. Временная недоступность ML маскирует исполнение, но
сохраняет пользовательский выбор риска для последующего восстановления.

## Проверки

- Исходная потеря воспроизведена regression tests до исправления.
- **110 targeted tests**; окончательно **316 relative +316 absolute frontend
  tests**, 0 failed/skipped. Node 24.22.3, lint/typecheck/build прошли.
- Несколько roads/capabilities503 →200 → explicit calculate сохраняют имя,
  directed closure101, manual risk0 и pinned model context; reload не делает POST.
- Rename после caps503, уход в EU и возврат в Demo сохраняют новое имя/closure.
  Изменение endpoint в таком же пути сохраняет новый ввод без старых overrides.
- Endpoint/risk edit во время deferred200 не затирается поздним восстановлением.
  Другая graph/network identity не получает старые правки. Unknown identity
  не разрешает read; ML unavailable→ready сохраняет выбор риска и manual0.
- Независимое ревью выявило два дополнительных варианта потери, оба исправлены
  и покрыты тестами; после финального diff новых P1/P2 не обнаружено.
- CUA: настоящий baseline Demo →closure101→название→reload503→переименование
  во время ошибки→reload200→explicit baseline. На экране остались новое имя,
  closure101, исходные варианты3/3,6км и один canvas. Console error/warn пусты.
  Явно отмеченный локальный wrapper подменял только второй roads response;
  остальные HTTP/native запросы настоящие. Это не live DB outage/Photon.

Python/C++/API/DDL/ML/workflow код в этом исправлении не менялся. Их предыдущие
прогоны не выдаются за новые. Старые W16 inventories/checkers не изменены.
В router bundle добавлен **цельный** `p2-draft-retry-20261202` из committed
source выше: 597 файлов; только четыре указанных frontend файла отличаются от
предыдущего record. Четыре прежних records сохранены 1:1, scopes не изменены.
Backend inventory не переписан и выбирает прежний `joint` из434 файлов.
Обе штатные CI integrity-команды проходят, `--require-integrated` сохраняет отказ
при pending=3. Это не общее разрешение merge/release и не green remote Actions.

Включённые dependency refs остаются из предыдущего отчёта. Финально проверены
main `63d666e`, #68 `3a96273` и обновившийся #69 `891f771`: текстовых конфликтов нет.
Новый delta #69 меняет порядок closure layers и его тест; прочитан, с этой
правкой хранения черновика не пересекается. Он не включён в измеренный source
этого отчёта; его тесты не выдаются за выполненные здесь. Исправление публикуется
только в нашей ветке.
Новая reviewer acceptance, A27 и итоговый командный sign-off остаются открытыми.
Машинные логи/QA wrapper остаются ignored в `build/week17/review-dec02/` и dist.
