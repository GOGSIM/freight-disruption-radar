// User-facing text stays separate from diagnostic codes and identities.
const reasons = {
  native_unavailable: "Нативный маршрутизатор недоступен.", graph_not_loaded: "Дорожный граф не загружен.",
  snapshot_mismatch: "Версии дорожных данных не совпадают.", database_unavailable: "База данных недоступна.",
  geometry_not_verified: "Геометрия ещё не проверена. Можно явно запустить расчёт.",
  analytics_context_not_verified: "Аналитический снимок ещё не проверен.", eu_releases_not_verified: "Выпуски европейских данных ещё не проверены.",
  eu_ml_not_validated: "Модель риска для Европы не подтверждена.", eu_ml_unsupported: "Модель риска для Европы не поддерживается.",
  houston_model_not_approved: "Модель риска для Хьюстона не принята.", model_unavailable: "Модель риска недоступна.",
  risk_context_required: "Нужен отдельный проверенный контекст риска.", origin_not_allowed: "Запросы сценариев запрещены для этого адреса приложения.",
  scenario_disabled: "Сценарии выключены в этом окружении.", scenario_read_unavailable: "Чтение сценариев недоступно.",
  write_not_verified: "Сохранение ещё не проверено; результат подтвердится при явном запросе.", scenario_native_unavailable: "Расчёт сценариев нативным маршрутизатором недоступен.",
  geocoder_configuration_invalid: "Настройки поиска адресов некорректны.", geocoder_not_configured: "Поиск адресов не настроен. Используйте координаты.",
  geocoder_unavailable: "Поиск адресов временно недоступен.", geocoder_timeout: "Поиск адресов не ответил вовремя.",
  geocoder_bad_response: "Сервис поиска адресов вернул некорректный ответ.", geocoder_not_observed: "Сервис поиска адресов ещё не проверен.",
  provider_not_observed: "Сервис поиска адресов ещё не проверен.", not_observed: "Функция ещё не проверена.",
  rate_limited: "Слишком много запросов. Повторите позже.", endpoint_policy_unavailable: "Привязка координат не настроена.",
  provider_rate_limited: "Сервис адресов временно ограничил запросы.", local_rate_limited: "Поиск временно ограничен из-за частых запросов.",
  outside_coverage: "Точка находится вне границы выбранной территории.", snap_distance_exceeded: "Точка слишком далеко от доступных узлов сети.",
  no_path: "Направленный путь между выбранными узлами не найден.", unreachable: "Направленный путь между выбранными узлами не найден.",
  no_route: "Направленный путь между выбранными узлами не найден.",
};
const errors = {
  "Unknown or duplicate directed edge ID.": "Укажите существующий направленный переход. Повторять ID нельзя.",
  "Risk must be finite in [0,1] or inherit; blocked must be boolean.": "Введите риск от 0 до 1 либо оставьте поле пустым, чтобы наследовать значение.",
  "Use an explicit risk value or inherit.": "Введите риск от 0 до 1 либо оставьте поле пустым, чтобы наследовать значение.",
  "At most 500 overrides are allowed.": "Допускается не более 500 изменений. Уменьшите область.",
  "Selection exceeds 500 edges": "Выбрано более 500 переходов; уменьшите область.",
  "Selection has no road edges": "В выбранной области нет переходов дорожной сети. Выберите другую область.",
  "Enter a name of 1–80 characters.": "Введите название от 1 до 80 символов.",
  "Add an override first; reset restores baseline without saving an empty scenario.": "Сначала добавьте изменение. Кнопка сброса возвращает исходный маршрут без сохранения пустого сценария.",
  "Load a valid baseline first.": "Сначала постройте доступный исходный маршрут.",
  "Baseline route is unreachable.": "Исходный маршрут недоступен для выбранных точек.",
  "Manual risk requires dev-mini with a verified risk_context; other packs support blocks only.": "Ручной риск доступен только в Демо с проверенным контекстом риска. На других территориях доступны перекрытия.",
  "Load dev-mini with its verified risk context before opening this manual-risk scenario.": "Откройте Демо с проверенным контекстом риска для этого сценария с ручным риском.",
  "Model/risk version changed; reload baseline before comparing.": "Версия модели или риска изменилась. Перестройте исходный маршрут перед сравнением.",
  "Scenario snapshot does not match loaded roads.": "Сценарий относится к другой версии дорожной сети. Повторно загрузите территорию.",
  "Selection snapshot/IDs changed.": "Версия сети или выбранные переходы изменились. Повторите выбор.",
  "Diagnostic calculation identity changed; reload the graph.": "Идентичность расчёта изменилась. Повторно загрузите территорию.",
  "Scenario selection identity changed; reload the graph.": "Версия выбранной сети изменилась. Повторно загрузите территорию.",
  "Route contains an edge outside the loaded snapshot.": "Маршрут содержит переход из другой версии сети.",
  "Scenario result contains a blocked edge.": "Ответ сценария содержит перекрытый переход и отклонён.",
  "Saved scenario overrides differ from the requested draft.": "Сохранённые изменения отличаются от отправленного черновика.",
  "Invalid scenario UUID.": "Введите корректный ID сценария.", "Invalid saved scenario UUID in URL.": "В ссылке указан некорректный ID сценария.",
  "Invalid scenario result identity.": "Получен некорректный ID результата сценария.", "Enter a scenario UUID.": "Введите корректный ID сценария.",
  "Scenario ID changed.": "ID сценария изменился. Откройте его заново.", "Scenario workspace is closed.": "Сценарий уже закрыт. Повторно загрузите территорию.",
  "Failed to fetch": "Не удалось связаться с сервером. Проверьте подключение и повторите запрос.",
  "Load failed": "Не удалось загрузить данные. Проверьте подключение и повторите запрос.",
};
export function userMessage(value, fallback = "Запрос не выполнен. Повторите попытку; подробности доступны в диагностике.") {
  const reason = typeof value === "object" && (value?.details?.reason_code ?? value?.code);
  if (reasons[reason]) return reasons[reason];
  const message = typeof value === "string" ? value : value?.message;
  if (!message) return fallback;
  if (errors[message] || reasons[message]) return errors[message] ?? reasons[message];
  // Keep already localized validation messages, but replace internal field names.
  if (/[А-Яа-яЁё]/.test(message)) return message.replace(/origin/g, "A").replace(/destination/g, "Б").replace(/signed int64/g, "целого 64-битного").replace(/baseline/g, "исходный маршрут").replace(/snapshot/g, "снимок данных").replace(/Policy/g, "Правило");
  const http = message.match(/(?:HTTP|status)[ :]*(\d{3})/i);
  return http ? `Запрос не выполнен (HTTP ${http[1]}). Проверьте сервер и повторите попытку.` : fallback;
}
export function searchErrorMessage(error) {
  const message = userMessage(error);
  const delay = typeof error?.retryAfter === "string" && /^\d+$/.test(error.retryAfter) ? Number(error.retryAfter) : null;
  return Number.isSafeInteger(delay) && delay > 0 ? `${message} Повторите через ${delay} с.` : message;
}
export function capabilityMessage(capability) {
  if (!capability) return "Не проверено";
  const state = {ready:"Готово", unknown:"Ещё не проверено", unavailable:"Сейчас недоступно", unsupported:"Не поддерживается"}[capability.state] ?? "Не проверено";
  const details = (capability.reasons ?? []).map(r => reasons[r.code] ?? userMessage(r.message, "Подробная причина доступна в диагностике.")).join(" ");
  return details ? `${state}. ${details}` : state;
}
export function compatibleAnalyticsLayers(state) {
  if (state.view !== "analytics" || state.analytics.status !== "ready") return null;
  if (state.analytics.identity?.pack && state.analytics.identity.pack !== state.pack) return null;
  const data = state.analytics.data, context = data?.context;
  // Fixture/EU reference layers carry their own release identity. DB layers must
  // match both the graph and network release of the current routing territory.
  if (context && (context.graph_version !== state.capabilities?.graph?.graph_version
    || String(context.network_release_id) !== String(state.capabilities?.graph?.network_release_id))) return null;
  return data?.layers ?? null;
}
