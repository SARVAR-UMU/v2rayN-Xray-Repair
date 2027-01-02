"""Native macOS menu bar status item in the separate tray helper process."""


def run(pipe, language, emit):
    # Optional on source installations; bundled review builds include PyObjC.
    import AppKit as A
    import Foundation as F

    labels = {
        "ru": ("Открыть", "Начать / остановить мониторинг", "Выйти"),
        "en": ("Open", "Start / stop monitoring", "Quit"),
    }
    app = A.NSApplication.sharedApplication()
    app.setActivationPolicy_(A.NSApplicationActivationPolicyAccessory)
    bar = A.NSStatusBar.systemStatusBar()
    status = bar.statusItemWithLength_(A.NSVariableStatusItemLength)
    if status is None or status.button() is None:
        return 2
    status.button().setTitle_("XR")
    status.button().setToolTip_("Xray Connection Diagnostics")
    menu = A.NSMenu.alloc().init()

    class Actions(F.NSObject):
        def show_(self, _sender):
            emit("SHOW")

        def toggle_(self, _sender):
            emit("TOGGLE")

        def quit_(self, _sender):
            emit("EXIT")

        def tick_(self, timer):
            try:
                lang = pipe.poll()
                if pipe.closed:
                    timer.invalidate()
                    bar.removeStatusItem_(status)
                    app.terminate_(None)
                elif lang:
                    for item, title in zip(items, labels[lang]):
                        item.setTitle_(title)
            except Exception:
                timer.invalidate()
                app.terminate_(None)

    target = Actions.alloc().init()
    items = []
    for title, selector in zip(labels[language], ("show:", "toggle:", "quit:")):
        item = A.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, selector, "")
        item.setTarget_(target)
        menu.addItem_(item)
        items.append(item)
    status.setMenu_(menu)
    timer = F.NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(0.1, target, "tick:", None, True)
    emit("READY")
    try:
        app.run()
    finally:
        timer.invalidate()
        bar.removeStatusItem_(status)
    return 0
