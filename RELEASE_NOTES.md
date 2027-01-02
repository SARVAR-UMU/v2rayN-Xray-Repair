# v0.7.0-alpha.2 — Installer and tray review / Установщики и трей

Experimental review only; not a stable release.

- Native Linux x64 DEB and AppImage review packaging, macOS Intel and ARM64 DMG, with package smoke tests and SHA-256 checksums.
- Optional X11 tray with click-to-restore; native macOS status item with Open, Monitor and Quit. Missing or lost tray never hides the main window. Native Wayland and POSIX notifications are not implemented.
- AppImage autostart uses the original file, not its temporary mount. macOS autostart requires a permanent app location.
- All native review builds still require real-device validation, license audit and distribution signing/notarization before publication.

Экспериментальная версия для проверки, не официальный релиз.

- Пакеты DEB и AppImage для Linux x64, DMG для macOS Intel и ARM64, проверка запуска и контрольные суммы SHA-256.
- Трей X11 (щелчок — открыть окно), значок в строке меню macOS (открыть, мониторинг, выход). При недоступности трея окно остаётся доступным. Нативный Wayland и уведомления POSIX пока не реализованы.
- Автозагрузка AppImage использует исходный файл; для macOS требуется постоянное размещение приложения.
- До официального выпуска необходимы проверка на устройствах пользователей, аудит сторонних лицензий и подпись/нотариальное заверение.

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
