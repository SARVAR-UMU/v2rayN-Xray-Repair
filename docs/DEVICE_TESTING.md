# Manual device validation / Проверка на реальных устройствах

**Status: not yet performed on physical devices.** CI is not evidence that a
particular real desktop displays notifications or tray icons.

**Статус: на физических устройствах пока не проверено.** Успех CI не доказывает
работу значков и уведомлений на конкретном рабочем столе.

Use a review artifact from the exact version under test. Verify its
`SHA256SUMS.txt`. Do not bypass Gatekeeper or change VPN or desktop security
settings. Never send account information, profile data or raw VPN logs.

Используйте тестовый артефакт нужной версии и проверьте `SHA256SUMS.txt`.
Не отключайте Gatekeeper и не меняйте настройки VPN или защиты рабочего стола.
Не присылайте данные аккаунтов, профили и необработанные журналы VPN.

## Linux Wayland/X11

| Environment / Окружение | Status / Статус |
|---|---|
| KDE Plasma Wayland, real device / реальный ПК | Pending / ожидается |
| GNOME Wayland with existing compatible tray host / с существующей совместимой панелью | Pending / ожидается |
| GNOME Wayland without compatible tray host / без совместимой панели | Pending / ожидается |
| X11 desktop, real device / реальный ПК | Pending / ожидается |

1. Log into the intended graphical session and check its actual type:

   ```sh
   printf '%s\n' "$XDG_SESSION_TYPE"
   printf '%s\n' "$XDG_CURRENT_DESKTOP"
   ```

2. Launch the entire native bundle or installed DEB. A Wayland session may use
   XWayland for Tk; check that the GUI starts.
3. If an existing StatusNotifierItem panel is present, click **Hide to tray**,
   then the tray icon. The main window must return. If no compatible panel
   exists, hiding to tray must be unavailable. Do not install an extension
   just for this test.
4. Click **Test notification**. The app must ask the *existing local* notification
   service to show a synthetic alert; no network check occurs. Check whether
   the OS visibly displays it, taking Focus/Do Not Disturb into account.
   Try both languages. Toggle Notifications off again if you do not want
   monitoring alerts. Window and tray must remain usable when the notification
   service is unavailable.
5. Exit normally and verify the app/tray disappear. Record any crash or
   inaccessible window. Do not crash or remove other desktop services just
   for a test.
6. For packaged diagnostics with no external requests:

   ```sh
   xray-diagnostics --smoke-test
   xray-diagnostics-cli --demo --json
   xray-diagnostics --tray-test
   xray-diagnostics --notification-test
   ```

   Use the equivalent executable from TAR.GZ/AppImage. The notification test
   intentionally requests one local synthetic notification; the tray test
   creates a temporary app tray item.

В реальном Wayland-сеансе запустите программу, проверьте трей при наличии
совместимой панели и при её отсутствии (кнопка сворачивания недоступна), затем
нажмите «Тест уведомления». Это не выполняет сетевые проверки. Проверьте русский
и английский языки, возврат окна и обычное закрытие. Отметьте, виден ли баннер,
не включая расширения и не меняя настройки защиты.

## macOS (Intel and Apple Silicon)

| Environment | Status |
|---|---|
| Intel macOS real device | Pending |
| Apple Silicon macOS real device | Pending |
| Developer ID-signed, notarized package with Gatekeeper enabled | Pending |

1. Prefer the actual notarized DMG candidate when available. Mount it, copy the
   app to Applications and keep the CLI directory intact. If macOS blocks an
   unsigned review build, stop; do not bypass the security warning.
2. Launch the app normally. Check the menu-bar icon: Open and Quit. Test the
   GUI language switch and synthetic check separately.
3. Enable **Notifications**, or click **Test notification** to explicitly request
   OS permission. Verify the prompt appears only on user action. Try allowing and
   denying on separate test accounts/devices if available. Verify the visual
   local test notification if authorized and the app remains usable if denied.
4. No public network requests are needed: the CLI can run `--demo --json`.
5. Do not start automatic monitoring or autostart as part of this test unless
   you explicitly wish to test those settings.

На настоящем Mac проверьте DMG нужной архитектуры, обычный запуск после
копирования в Applications, значок в строке меню, интерфейс на двух языках,
запрос разрешения уведомлений только по нажатию пользователя, корректную реакцию
при разрешении и отказе. Если система блокирует неподписанную сборку — остановитесь.

## Report template / Шаблон отчёта

Only provide the following aggregate results; omit usernames, hostnames,
connection addresses, serial numbers, device IDs and account credentials.

- Version / Версия:
- OS and architecture / ОС и архитектура:
- Desktop / Окружение (Linux):
- Session type / Тип сеанса:
- GUI / Интерфейс: pass / fail
- Tray / Трей: pass / fail / unavailable
- Test notification visible / Тестовый баннер: yes / no / permission denied
- Normal exit / Закрытие: pass / fail
- Signed/notarized candidate (macOS): yes / no / unknown
- Short sanitized note / Краткое замечание:
