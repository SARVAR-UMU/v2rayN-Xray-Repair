"""User-interface localization. Report field names remain stable."""
LANGUAGES = {"ru": "Русский", "en": "English"}
EN = {
    "Уведомления": "Notifications",
    "Тест уведомления": "Test notification",
    "Проверка уведомлений…": "Checking notifications…",
    "Запрос принят системой уведомлений.": "Request accepted by the notification service.",
    "Уведомления недоступны или не разрешены системой.": "Notifications unavailable or not permitted by the system.",
    "Дождись завершения предыдущего уведомления.": "Wait for the previous notification request.",

    "Автозапуск при входе": "Autostart on sign-in",
    "Мониторинг при входе": "Monitor on sign-in",
    "Открывать эту программу при следующем входе? Сетевые проверки при запуске выполняются только при включённом мониторинге при входе.": "Open this application on the next sign-in? Network checks run only if monitoring on sign-in is enabled.",
    "HTTPS использует настройки системы. История хранится локально.": "HTTPS uses system settings. History stays local.",
    "HTTPS использует настройки системы. История хранится локально. Кнопка «В системный трей» скрывает окно; выход — через меню значка.": "HTTPS uses system settings. History stays local. The tray button hides the window; exit via the tray icon menu.",
    "HTTPS • успешные запросы": "HTTPS • successful requests",
    "Автозапуск": "Autostart",
    "Автозапуск Windows": "Windows autostart",
    "Автозапуск включён.": "Autostart enabled.",
    "Автозапуск выключен.": "Autostart disabled.",
    "Анализ журнала": "Analyze log",
    "В системный трей": "Hide to tray",
    "Время ответа": "Response time",
    "Все HTTPS-проверки успешны.": "All HTTPS checks succeeded.",
    "Все файлы": "All files",
    "Выбери журнал Xray": "Select an Xray log",
    "Выбери новый доступный файл. Существующие файлы не перезаписываются.": "Choose a new accessible file. Existing files are not overwritten.",
    "Готово к проверке": "Ready to check",
    "Диагностика подключения без изменения настроек VPN": "Connection diagnostics without changing VPN settings",
    "Есть неуспешные запросы. Проверь результаты; настройки не изменены.": "Some requests failed. Review results; settings are unchanged.",
    "Журнал": "Log",
    "Запуск": "Startup",
    "Запущен": "Running",
    "Интервал, с": "Interval, s",
    "История времени ответа · последние 60 проверок": "Response time history · last 60 checks",
    "История появится после проверки": "History will appear after a check",
    "Локальный анализ": "Local analysis",
    "Мониторинг при входе в Windows": "Monitor on Windows sign-in",
    "Мониторинг: старт": "Monitoring: start",
    "Мониторинг: стоп": "Monitoring: stop",
    "Настроен": "Configured",
    "Не найден": "Not found",
    "Не определено": "Unknown",
    "Не прослушивается": "Not listening",
    "Не удалось выполнить проверку. Настройки не изменены.": "Check failed. Settings are unchanged.",
    "Не удалось изменить запись текущего пользователя.": "Could not change the current-user entry.",
    "Не удалось подтвердить автозапуск.": "Could not confirm autostart.",
    "Не удалось получить блокировку единственного экземпляра.": "Could not acquire the single-instance lock.",
    "Не удалось сохранить локальную историю или настройки.": "Could not save local history or preferences.",
    "Нет": "No",
    "Нет данных": "No data",
    "Отчёт сохранён локально. Перед отправкой проверь его.": "Report saved locally. Review it before sharing.",
    "Ошибка": "Error",
    "Подключения и локальное состояние": "Connections and local status",
    "Проблема соединения": "Connection problem",
    "Проверить сейчас": "Check now",
    "Проверка": "Check",
    "Проверка выполняется...": "Checking...",
    "Проверка ещё не проводилась": "No checks yet",
    "Проверка завершена. Отчёт не отправлялся.": "Check complete. No report was sent.",
    "Программа уже запущена.": "The application is already running.",
    "Прослушивается": "Listening",
    "Процессы VPN": "VPN processes",
    "Результат": "Result",
    "Системный прокси": "System proxy",
    "Системный трей недоступен.": "System tray unavailable.",
    "Соединение восстановлено": "Connection restored",
    "Сохранение": "Save",
    "Сохранить отчёт": "Save report",
    "Среднее время ответа": "Average response time",
    "Старая версия уже в автозагрузке. Отключи автозапуск в старой версии, затем включи здесь.": "An older version is already in autostart. Disable autostart in that version, then enable it here.",
    "Открыть": "Open",
    "Старт / стоп мониторинга": "Start / stop monitoring",
    "Выход": "Exit",
    "Язык": "Language",
    "Открывать эту программу при входе в Windows? Сетевые проверки при запуске выполняются только при включённом мониторинге при входе.": "Open this application on Windows sign-in? Network checks run only if monitoring on sign-in is enabled.",
    "Успешно {ok} из {total} HTTPS-проверок.": "Succeeded: {ok} of {total} HTTPS checks.",
    "HTTPS: {count} запросов": "HTTPS: {count} requests",
    "{value} мс": "{value} ms",
    "Проверок: {count}": "Checks: {count}"
}
METRICS = {
    "HTTP_STATUS": ["HTTP: неожиданный статус", "HTTP: unexpected status"],
    "resolved": [
        "Разрешено",
        "Resolved"
    ],
    "lines": [
        "Строки журнала",
        "Log lines"
    ],
    "accepted": [
        "Принятые запросы",
        "Accepted requests"
    ],
    "observatory_timeout": [
        "Observatory: тайм-аут",
        "Observatory: timeout"
    ],
    "observatory_eof": [
        "Observatory: EOF",
        "Observatory: EOF"
    ],
    "observatory_other": [
        "Observatory: другие ошибки",
        "Observatory: other errors"
    ],
    "socks_timeout": [
        "SOCKS: тайм-аут",
        "SOCKS: timeout"
    ],
    "socks_eof": [
        "SOCKS: EOF",
        "SOCKS: EOF"
    ],
    "socks_other": [
        "SOCKS: другие ошибки",
        "SOCKS: other errors"
    ],
    "other_timeout": [
        "Прочие тайм-ауты",
        "Other timeouts"
    ],
    "other_eof": [
        "Прочие EOF",
        "Other EOF"
    ],
    "other_error": [
        "Прочие ошибки",
        "Other errors"
    ],
    "unclassified": [
        "Не классифицировано",
        "Unclassified"
    ],
    "checks": [
        "Проверки задержки",
        "Latency checks"
    ],
    "successful": [
        "Успешные",
        "Successful"
    ],
    "failed": [
        "Неуспешные",
        "Failed"
    ],
    "success_percent": [
        "Успешность, %",
        "Success, %"
    ],
    "longest_failure_streak": [
        "Макс. серия сбоев",
        "Longest failure streak"
    ],
    "min_ms": [
        "Минимум, мс",
        "Minimum, ms"
    ],
    "max_ms": [
        "Максимум, мс",
        "Maximum, ms"
    ],
    "mean_ms": [
        "Среднее, мс",
        "Mean, ms"
    ],
    "median_ms": [
        "Медиана, мс",
        "Median, ms"
    ],
    "p95_ms": [
        "95-й процентиль, мс",
        "95th percentile, ms"
    ],
    "TIMEOUT": [
        "Тайм-аут",
        "Timeout"
    ],
    "DNS_ERROR": [
        "Ошибка DNS",
        "DNS error"
    ],
    "TLS_CERTIFICATE": [
        "Ошибка сертификата TLS",
        "TLS certificate error"
    ],
    "TLS_EOF": [
        "TLS: EOF",
        "TLS: EOF"
    ],
    "TLS_ERROR": [
        "Ошибка TLS",
        "TLS error"
    ],
    "CONNECTION_REFUSED": [
        "Соединение отклонено",
        "Connection refused"
    ],
    "CONNECTION_RESET": [
        "Соединение сброшено",
        "Connection reset"
    ],
    "EOF": [
        "Неожиданный EOF",
        "Unexpected EOF"
    ],
    "NETWORK_UNREACHABLE": [
        "Сеть недоступна",
        "Network unreachable"
    ],
    "PROXY_AUTH_REQUIRED": [
        "Требуется авторизация прокси",
        "Proxy authentication required"
    ],
    "PROXY_TUNNEL_FAILED": [
        "Ошибка туннеля прокси",
        "Proxy tunnel failed"
    ],
    "NETWORK_ERROR": [
        "Сетевая ошибка",
        "Network error"
    ],
    "UNCLASSIFIED_ERROR": [
        "Неизвестная ошибка",
        "Unclassified error"
    ]
}

def normalize(language):
    return language if isinstance(language, str) and language in LANGUAGES else "ru"

def tr(language, key, **values):
    return (EN.get(key, key) if normalize(language) == "en" else key).format(**values)

def translate_status(old_language, new_language, text):
    key = next((key for key, value in EN.items() if value == text), text) if old_language == "en" else text
    return tr(new_language, key)

def metric(language, key):
    labels = METRICS.get(key)
    return labels[normalize(language) == "en"] if labels else key
