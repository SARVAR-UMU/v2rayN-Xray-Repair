# v0.7.0-alpha.1 — Cross-platform development / Кроссплатформенная разработка

**Experimental source and review builds only; this is not a stable release.**

- Shared diagnostic core and platform-specific inspection for Windows, Linux and macOS.
- POSIX shell launchers (Bash/Dash/sh), local preferences and single-instance lock.
- Explicit, app-only user autostart; separate opt-in monitoring at graphical sign-in.
- Windows tray/notifications preserved; native Linux/macOS tray is not yet implemented.
- Native review build workflow; tests and packaging must complete on each target before release.

**Экспериментальная версия, не стабильный релиз.**

- Единое ядро, отдельные модули Windows, Linux и macOS.
- Запуск из Bash/Dash/sh, локальные настройки, защита от повторного запуска.
- Добровольная автозагрузка только нашего приложения; отдельное согласие на мониторинг при входе.
- Трей и нативные уведомления сохранены для Windows, пока не реализованы на Linux/macOS.
- Сборки для проверки; до релиза необходимо успешно пройти тестирование на каждой целевой ОС.

# v0.6.1 — Bilingual interface / Двуязычный интерфейс

## English
- Instant switching between Russian and English, with local preference persistence.
- Localized controls, status, tray menu, notifications and diagnostic results.
- Language changes retain the displayed report and history without repeating network checks.
- No changes to VPN settings or existing autostart.

## Русский
- Переключение между русским и английским без перезапуска; выбор сохраняется локально.
- Перевод элементов интерфейса, статусов, меню трея, уведомлений и результатов диагностики.
- Переключение сохраняет результаты и историю, не повторяя сетевые проверки.
- Настройки VPN и существующий автозапуск не изменяются.

The command-line interface and JSON schema remain in English. / CLI и схема JSON остаются на английском.
