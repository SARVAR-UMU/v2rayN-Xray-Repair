# v0.7.0-alpha.4 — Native notifications and distribution preparation / Уведомления и подготовка распространения

Experimental review only; not a stable release.

- Opt-in local native notifications for Linux and macOS, with a synthetic UI test independent of the tray. Connection problem/restored messages contain fixed text, not raw diagnostic details. Linux uses existing local freedesktop D-Bus without activation; macOS UserNotifications asks permission only on explicit enable/test.
- CI tests the Linux adapter against a private D-Bus fixture and probes the bundled macOS framework without prompting. Actual notification banners and real-device Wayland are still pending.
- Optional local Developer ID signing path and explicit DMG notarization helper with Keychain profile, acceptance/ticket checks and final SHA-256. No certificate, actual notarization or official release was used.
- Manual device validation checklist for Linux Wayland/X11 and macOS Intel/Apple Silicon.

Экспериментальная версия для проверки, не официальный релиз.

- Добровольные нативные уведомления Linux/macOS, независимые от трея; отдельный тест без сетевых запросов, сообщения о сбое/восстановлении без диагностических данных.
- Linux проверяется на приватной D-Bus с тестовой службой; macOS — проверка наличия API в сборке без запросов разрешения. Реальные баннеры и рабочий стол Wayland ещё не проверены.
- Подготовлены локальная подпись Developer ID и отдельная явная отправка DMG на нотарификацию через профиль Keychain, проверки приёмки, билета и SHA-256. Действительная подпись, нотарификация и официальный релиз не выполнялись.
- Добавлен чек-лист проверки на реальных Linux и macOS.

# v0.7.0-alpha.3 — Linux StatusNotifierItem / Трей Linux Wayland/X11

Experimental review only; not a stable release.

- Optional KDE-compatible StatusNotifierItem tray over an existing local D-Bus session, usable with compatible Wayland and X11 panels, with XEmbed fallback on X11. Click-to-restore, localized tooltip, no desktop configuration or service activation.
- No active host: the tray is unavailable and the window remains accessible. Host/watcher loss or parent EOF terminates the helper; the parent restores the window on unexpected helper exit.
- Unit tests and isolated D-Bus integration fixture test registration, activation, localization, and loss of host/watcher; CI checks the source and packaged Linux GUI. Real Wayland desktops still require validation; Tk may require XWayland.
- POSIX native notifications, distribution signing/notarization and real-device validation remain pending.

Экспериментальная версия для проверки, не официальный релиз.

- Трей StatusNotifierItem через существующую локальную D-Bus для совместимых панелей Wayland/X11, запасной вариант XEmbed в X11. Щелчок возвращает окно; подсказка локализована. Настройки рабочего стола и службы не изменяются.
- Если панели нет, трей недоступен. При потере панели/менеджера либо завершении родителя вспомогательный процесс завершается; главное окно возвращается при неожиданной потере трея.
- Модульные тесты и изолированный тест D-Bus; CI проверяет исходники и нативную сборку Linux. Проверка реальных окружений Wayland ещё нужна, Tk может требовать XWayland.
- Нативные уведомления POSIX, подпись, нотариальное заверение и тесты на компьютерах пользователей ещё не выполнены.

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
