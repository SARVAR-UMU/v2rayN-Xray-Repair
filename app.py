"""Cross-platform desktop UI for read-only v2rayN/Xray connection diagnostics."""

import argparse
import json
import queue
import sys
import threading
from collections import deque
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import i18n
import diagnose
import stability
import startup
import state_store
import desktop_platform

BG = "#111827"
PANEL = "#1e293b"
TEXT = "#f1f5f9"
MUTED = "#94a3b8"
ACCENT = "#38bdf8"
GREEN = "#34d399"
AMBER = "#fbbf24"
FONT = "Segoe UI" if desktop_platform.WINDOWS else "TkDefaultFont"


class DiagnosticApp:
    def __init__(self, root, smoke=False, on_startup=False):
        self.root = root
        self.results = queue.Queue()
        self.tray_events = queue.Queue()
        self.tray = None
        self.notifier = None
        self.smoke = smoke
        self.last_health = None
        self.busy = False
        self.monitoring = False
        self.pending = None
        self.latest = None
        saved = state_store.clean({}) if smoke else state_store.load()
        self.language = saved['language']
        self.language_choice = tk.StringVar(value=i18n.LANGUAGES[self.language])
        self.history = deque(saved['history'], maxlen=state_store.MAX_HISTORY)
        self.root.title("Xray Connection Diagnostics")
        self.root.geometry("1020x690")
        self.root.minsize(900, 690)
        self.root.geometry("1020x790")
        try:
            self.root.iconbitmap(str(Path(__file__).with_name("XrayDiagnostics.ico")))
        except tk.TclError:
            pass
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.status = tk.StringVar(value=self.tr('Готово к проверке'))
        self.autostart = tk.BooleanVar(value=not smoke and startup.state() == "on")
        self.interval = tk.StringVar(value=str(saved["interval"]))
        self.monitor_on_login = tk.BooleanVar(value=saved["monitor_on_login"])
        self.notify_enabled = tk.BooleanVar(value=saved["posix_notifications"])
        self.success = tk.StringVar(value="—")
        self.latency = tk.StringVar(value="—")
        self.proxy = tk.StringVar(value="—")
        self.process = tk.StringVar(value="—")
        self.counts = tk.StringVar(value=self.tr('Проверка ещё не проводилась'))
        self.style()
        self.build()
        if not smoke:
            self.tray = desktop_platform.Tray(self.tray_events, Path(__file__).with_name("XrayDiagnostics.ico"))
            self.tray.language = self.language
            if not desktop_platform.WINDOWS:
                from posix_notifications import Notifier
                self.notifier = Notifier(self.tray_events, enabled=self.notify_enabled.get())
            if not self.tray.start() or not self.tray.available:
                self.tray_button.config(state="disabled")
        if not smoke:
            self.root.after(100, self.poll)
            if on_startup and self.monitor_on_login.get():
                self.root.after(1500, self.start_login_monitor)

    def tr(self, key, **values):
        return i18n.tr(self.language, key, **values)

    def change_language(self, _event=None):
        new = next((key for key, name in i18n.LANGUAGES.items()
                    if name == self.language_choice.get()), self.language)
        if new == self.language:
            return
        old_status = i18n.translate_status(self.language, new, self.status.get())
        self.language = new
        if self.tray:
            self.tray.language = new
        self.main.destroy()
        self.build()
        if self.latest is not None:
            self.display(self.latest, record=False)
        else:
            self.counts.set(self.tr("Проверка ещё не проводилась"))
        self.status.set(old_status)
        self.check_button.config(state="disabled" if self.busy else "normal")
        self.monitor_button.config(text=self.tr("Мониторинг: стоп" if self.monitoring else "Мониторинг: старт"))
        self.tray_button.config(state="normal" if self.tray and self.tray.available else "disabled")
        self.save_preferences()

    def style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TButton", font=(FONT, 10), padding=(12, 9),
                        background=PANEL, foreground=TEXT, borderwidth=0)
        style.map("TButton", background=[("active", "#334155")],
                  foreground=[("disabled", MUTED)])
        style.configure("Primary.TButton", background=ACCENT, foreground=BG)
        style.map("Primary.TButton", background=[("active", "#7dd3fc")])
        style.configure("TCheckbutton", background=BG, foreground=TEXT,
                        font=(FONT, 10))
        style.map("TCheckbutton", background=[("active", BG)])
        style.configure("TCombobox", fieldbackground=PANEL, foreground=TEXT,
                        background=PANEL, padding=4)
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=TEXT, rowheight=31, font=(FONT, 10))
        style.configure("Treeview.Heading", background="#334155", foreground=TEXT,
                        font=(FONT, 10, "bold"), padding=6)
        style.map("Treeview", background=[("selected", "#075985")])

    def label(self, parent, text=None, variable=None, color=TEXT, font=(FONT, 10), bg=BG):
        return tk.Label(parent, text=text, textvariable=variable, bg=bg, fg=color,
                        font=font, anchor="w", justify="left")

    def build(self):
        main = self.main = tk.Frame(self.root, bg=BG, padx=24, pady=20)
        main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=BG)
        header.pack(fill="x")
        self.label(header, "Xray Connection Diagnostics",
                   font=(FONT, 23, "bold")).pack(side="left")
        self.label(header, "v" + diagnose.VERSION, color=MUTED).pack(side="right")
        language_box = ttk.Combobox(header, textvariable=self.language_choice,
                                    values=tuple(i18n.LANGUAGES.values()), state="readonly", width=10)
        language_box.pack(side="right", padx=(8, 14))
        language_box.bind("<<ComboboxSelected>>", self.change_language)
        self.label(header, self.tr("Язык"), color=MUTED).pack(side="right")
        self.label(main, self.tr('Диагностика подключения без изменения настроек VPN'),
                   color=MUTED).pack(fill="x", pady=(1, 16))
        cards = tk.Frame(main, bg=BG)
        cards.pack(fill="x")
        for index, (title, var) in enumerate((
            (self.tr('HTTPS • успешные запросы'), self.success),
            (self.tr('Среднее время ответа'), self.latency),
            (self.tr('Системный прокси'), self.proxy),
            (self.tr('Процессы VPN'), self.process),
        )):
            cards.columnconfigure(index, weight=1, uniform="cards")
            card = tk.Frame(cards, bg=PANEL, padx=13, pady=12)
            card.grid(row=0, column=index, sticky="nsew", padx=(0, 7) if index < 3 else 0)
            self.label(card, title, color=MUTED, bg=PANEL).pack(fill="x")
            self.label(card, variable=var, font=(FONT, 19, "bold"),
                       color=TEXT, bg=PANEL).pack(fill="x", pady=(5, 0))

        controls = tk.Frame(main, bg=BG)
        controls.pack(fill="x", pady=15)
        self.check_button = ttk.Button(controls, text=self.tr('Проверить сейчас'),
                                       style="Primary.TButton", command=self.start_check)
        self.check_button.pack(side="left", padx=(0, 8))
        self.monitor_button = ttk.Button(controls, text=self.tr('Мониторинг: старт'),
                                         command=self.toggle_monitor)
        self.monitor_button.pack(side="left", padx=(0, 8))
        self.label(controls, self.tr('Интервал, с'), color=MUTED).pack(side="left", padx=(4, 5))
        interval_box = ttk.Combobox(controls, textvariable=self.interval, values=("30", "60", "120", "300"),
                                    state="readonly", width=5)
        interval_box.pack(side="left")
        interval_box.bind("<<ComboboxSelected>>", lambda _: self.save_preferences())
        ttk.Checkbutton(controls, text=self.tr('Автозапуск Windows') if desktop_platform.WINDOWS else self.tr('Автозапуск при входе'),
                        variable=self.autostart, command=self.change_startup).pack(side="right")

        settings = tk.Frame(main, bg=BG)
        settings.pack(fill="x", pady=(0, 9))
        ttk.Checkbutton(settings, text=self.tr('Мониторинг при входе в Windows') if desktop_platform.WINDOWS else self.tr('Мониторинг при входе'),
                        variable=self.monitor_on_login, command=self.save_preferences).pack(side="left")
        if not desktop_platform.WINDOWS:
            ttk.Checkbutton(settings, text=self.tr('Уведомления'), variable=self.notify_enabled,
                            command=self.change_notifications).pack(side="left", padx=(12, 4))
            ttk.Button(settings, text=self.tr('Тест уведомления'),
                       command=lambda: self.request_notification("test")).pack(side="left")
        self.tray_button = ttk.Button(settings, text=self.tr('В системный трей'), command=self.hide_to_tray)
        self.tray_button.pack(side="right")
        if not desktop_platform.WINDOWS:
            self.tray_button.config(state="disabled")

        chart_panel = tk.Frame(main, bg=PANEL, padx=14, pady=9)
        chart_panel.pack(fill="x", pady=(0, 12))
        self.label(chart_panel, self.tr('История времени ответа · последние 60 проверок'),
                   font=(FONT, 11, "bold"), bg=PANEL).pack(fill="x")
        self.chart = tk.Canvas(chart_panel, bg=PANEL, height=112, highlightthickness=0)
        self.chart.pack(fill="x", expand=True)
        self.chart.bind("<Configure>", lambda _: self.draw_chart())

        self.label(main, self.tr('Подключения и локальное состояние'),
                   font=(FONT, 13, "bold")).pack(fill="x", pady=(2, 6))
        table = tk.Frame(main, bg=BG)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("item", "state", "time"),
                                 show="headings", selectmode="browse", height=7)
        for key, title, width in (
            ("item", self.tr('Проверка'), 400), ("state", self.tr('Результат'), 230),
            ("time", self.tr('Время ответа'), 130),
        ):
            self.tree.heading(key, text=title, anchor="w")
            self.tree.column(key, width=width, minwidth=90, stretch=True)
        self.tree.tag_configure("ok", foreground=GREEN)
        self.tree.tag_configure("bad", foreground=AMBER)
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        bottom = tk.Frame(main, bg=BG)
        bottom.pack(fill="x", pady=(14, 0))
        ttk.Button(bottom, text=self.tr('Анализ журнала'), command=self.select_log).pack(side="left")
        ttk.Button(bottom, text=self.tr('Сохранить отчёт'), command=self.export).pack(side="left", padx=8)
        self.label(bottom, variable=self.counts, color=MUTED).pack(side="right")
        self.label(main, variable=self.status, color=ACCENT).pack(fill="x", pady=(11, 0))
        self.label(main, self.tr('HTTPS использует настройки системы. История хранится локально. Кнопка «В системный трей» скрывает окно; выход — через меню значка.') if desktop_platform.WINDOWS else self.tr('HTTPS использует настройки системы. История хранится локально.'),
                   color=MUTED).pack(fill="x", pady=(4, 0))

    def insert(self, item, state, elapsed="—", ok=None):
        tags = ("ok",) if ok is True else ("bad",) if ok is False else ()
        self.tree.insert("", "end", values=(item, state, elapsed), tags=tags)

    def display(self, report, record=True):
        self.latest = report
        self.tree.delete(*self.tree.get_children())
        proc = report.get("processes", {})
        self.process.set(f'{sum(v == "found" for v in proc.values())}/{len(proc)}'
                         if proc and "unknown" not in proc.values() else "—")
        self.proxy.set(self.tr('Настроен') if report.get("proxy_settings_present") is True
                       else self.tr('Нет') if report.get("proxy_settings_present") is False else "—")
        for name, state in proc.items():
            label = {"found": self.tr('Запущен'), "not found": self.tr('Не найден'),
                     "unknown": self.tr('Не определено')}.get(state, self.tr('Не определено'))
            self.insert(name, label, ok=state == "found" if state != "unknown" else None)
        for port, state in report.get("local_tcp_ports", {}).items():
            self.insert("TCP " + port, {"LISTENING": self.tr('Прослушивается'),
                        "not listening": self.tr('Не прослушивается'),
                        "unknown": self.tr('Не определено')}.get(state, self.tr('Не определено')),
                        ok=True if state == "LISTENING" else None)
        for host, state in report.get("dns", {}).items():
            self.insert("DNS " + host, i18n.metric(self.language, state), ok=state == "resolved")
        samples = []
        for group in report.get("https", []):
            for index, sample in enumerate(group["samples"], 1):
                samples.append(sample)
                code = f'HTTP {sample["status"]}' if sample["status"] is not None else self.tr('Ошибка')
                if sample["error"]:
                    code += " · " + i18n.metric(self.language, sample["error"])
                self.insert(group["endpoint"] + " · " + str(index), code,
                            self.tr("{value} мс", value=f'{sample["elapsed_ms"]:.0f}'), sample["error"] is None)
        ok = [s["elapsed_ms"] for s in samples if s["error"] is None]
        self.success.set(f"{len(ok)}/{len(samples)}" if samples else "—")
        self.latency.set(self.tr("{value} мс", value=f"{sum(ok) / len(ok):.0f}") if ok else "—")
        self.counts.set(self.tr("HTTPS: {count} запросов", count=len(samples)) if samples else self.tr('Локальный анализ'))
        event = report.get("stability")
        if event:
            for name, value in event["events"].items():
                self.insert(i18n.metric(self.language, name), str(value))
            for name, value in event["latency"].items():
                self.insert(i18n.metric(self.language, name), str(value) if value is not None else self.tr('Нет данных'))
        if samples and record:
            self.history.append({
                "successful": len(ok), "attempts": len(samples),
                "mean_ms": round(sum(ok) / len(ok), 1) if ok else None,
            })
            self.draw_chart()
            self.save_preferences()
            healthy = len(ok) == len(samples)
            if healthy != self.last_health:
                if desktop_platform.WINDOWS and self.tray:
                    if not healthy:
                        self.tray.notify(self.tr('Проблема соединения'),
                                         self.tr("Успешно {ok} из {total} HTTPS-проверок.", ok=len(ok), total=len(samples)), True)
                    elif self.last_health is False:
                        self.tray.notify(self.tr('Соединение восстановлено'), self.tr('Все HTTPS-проверки успешны.'))
                elif self.notifier and self.notify_enabled.get():
                    if not healthy:
                        self.notifier.request("problem", self.language)
                    elif self.last_health is False:
                        self.notifier.request("restored", self.language)
            self.last_health = healthy
        if samples and len(ok) != len(samples):
            self.status.set(self.tr('Есть неуспешные запросы. Проверь результаты; настройки не изменены.'))
        else:
            self.status.set(self.tr('Проверка завершена. Отчёт не отправлялся.'))

    def draw_chart(self):
        canvas = self.chart
        canvas.delete("all")
        width, height = max(canvas.winfo_width(), 240), max(canvas.winfo_height(), 100)
        if not self.history:
            canvas.create_text(width / 2, height / 2, text=self.tr('История появится после проверки'),
                               fill=MUTED, font=(FONT, 10))
            return
        values = [sample["mean_ms"] for sample in self.history if sample["mean_ms"] is not None]
        high = max(100.0, max(values, default=100.0) * 1.15)
        left, right, top, bottom = 65, width - 18, 12, height - 23
        for frac in (0, 0.5, 1):
            y = bottom - (bottom - top) * frac
            canvas.create_line(left, y, right, y, fill="#334155")
            canvas.create_text(left - 9, y, text=self.tr("{value} мс", value=f"{high * frac:.0f}"), fill=MUTED,
                               anchor="e", font=(FONT, 9))
        previous = None
        for index, sample in enumerate(self.history):
            x = left + (right - left) * index / max(1, len(self.history) - 1)
            mean = sample["mean_ms"]
            if mean is None:
                canvas.create_line(x - 4, bottom - 4, x + 4, bottom + 4, fill=AMBER, width=2)
                canvas.create_line(x - 4, bottom + 4, x + 4, bottom - 4, fill=AMBER, width=2)
                previous = None
                continue
            y = bottom - (bottom - top) * mean / high
            if previous:
                canvas.create_line(*previous, x, y, fill=ACCENT, width=2)
            color = GREEN if sample["successful"] == sample["attempts"] else AMBER
            canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=color, outline=color)
            previous = (x, y)
        canvas.create_text(left, height - 5, text=self.tr("Проверок: {count}", count=len(self.history)),
                           anchor="sw", fill=MUTED, font=(FONT, 9))

    def save_preferences(self):
        if self.smoke:
            return
        try:
            state_store.save({"interval": int(self.interval.get()),
                              "monitor_on_login": self.monitor_on_login.get(),
                              "posix_notifications": self.notify_enabled.get(),
                              "history": list(self.history), "language": self.language})
        except (OSError, ValueError):
            self.status.set(self.tr('Не удалось сохранить локальную историю или настройки.'))

    def request_notification(self, kind):
        if self.notifier and self.notifier.request(kind, self.language):
            self.status.set(self.tr('Проверка уведомлений…'))
        else:
            self.status.set(self.tr('Дождись завершения предыдущего уведомления.'))

    def change_notifications(self):
        if self.notifier:
            self.notifier.set_enabled(self.notify_enabled.get())
        self.save_preferences()
        # The checkbox is explicit consent to request alerts; never prompt on launch.
        if self.notify_enabled.get() and sys.platform == "darwin":
            self.request_notification("authorize")

    def start_login_monitor(self):
        if not self.monitoring and self.monitor_on_login.get():
            self.toggle_monitor()

    def hide_to_tray(self):
        if self.tray and self.tray.available:
            self.root.withdraw()
        else:
            self.status.set(self.tr('Системный трей недоступен.'))

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def poll_tray(self):
        while True:
            try:
                event, payload = self.tray_events.get_nowait()
            except queue.Empty:
                return True
            if event == "notification_result":
                _kind, accepted = payload
                self.status.set(self.tr('Запрос принят системой уведомлений.') if accepted else
                                self.tr('Уведомления недоступны или не разрешены системой.'))
            elif event == "tray_show":
                self.show_window()
            elif event == "tray_toggle":
                self.toggle_monitor()
            elif event == "tray_exit":
                self.close()
                return False
            elif event == "tray_available":
                self.tray_button.config(state="normal")
            elif event == "tray_unavailable":
                self.tray_button.config(state="disabled")
                if self.root.state() == "withdrawn":
                    self.show_window()
                self.status.set(self.tr('Системный трей недоступен.'))

    def task(self, action):
        if self.busy:
            return
        self.busy = True
        self.check_button.config(state="disabled")
        self.status.set(self.tr('Проверка выполняется...'))
        def worker():
            try:
                self.results.put(("report", action()))
            except Exception:
                # Exceptions may contain local paths or proxy addresses.
                self.results.put(("error", None))
        threading.Thread(target=worker, daemon=True).start()

    def start_check(self):
        if self.pending is not None:
            self.root.after_cancel(self.pending)
            self.pending = None
        self.task(lambda: diagnose.build_report(attempts=3))

    def poll(self):
        if not self.poll_tray():
            return
        try:
            kind, value = self.results.get_nowait()
        except queue.Empty:
            self.root.after(100, self.poll)
            return
        self.busy = False
        self.check_button.config(state="normal")
        if kind == "report":
            self.display(value)
        else:
            self.status.set(self.tr('Не удалось выполнить проверку. Настройки не изменены.'))
        if self.monitoring:
            self.pending = self.root.after(int(self.interval.get()) * 1000, self.start_check)
        self.root.after(100, self.poll)

    def toggle_monitor(self):
        self.monitoring = not self.monitoring
        self.monitor_button.config(text=self.tr('Мониторинг: стоп') if self.monitoring else self.tr('Мониторинг: старт'))
        if self.monitoring:
            if not self.busy:
                self.start_check()
        elif self.pending is not None:
            self.root.after_cancel(self.pending)
            self.pending = None

    def change_startup(self):
        enabled = self.autostart.get()
        if enabled and not messagebox.askyesno(
                self.tr('Автозапуск'), self.tr('Открывать эту программу при входе в Windows? Сетевые проверки при запуске выполняются только при включённом мониторинге при входе.') if desktop_platform.WINDOWS else self.tr('Открывать эту программу при следующем входе? Сетевые проверки при запуске выполняются только при включённом мониторинге при входе.')):
            self.autostart.set(False)
            return
        try:
            state = startup.set_enabled(enabled)
            self.autostart.set(state == "on")
            self.status.set(self.tr('Автозапуск включён.') if state == "on" else
                            self.tr('Автозапуск выключен.') if state == "off" else
                            self.tr('Не удалось подтвердить автозапуск.'))
        except OSError:
            state = startup.state()
            self.autostart.set(state == "on")
            if state == "conflict":
                messagebox.showwarning(self.tr('Автозапуск'), self.tr('Старая версия уже в автозагрузке. Отключи автозапуск в старой версии, затем включи здесь.'))
            else:
                messagebox.showwarning(self.tr('Автозапуск'), self.tr('Не удалось изменить запись текущего пользователя.'))

    def select_log(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(title=self.tr('Выбери журнал Xray'),
                                          filetypes=[(self.tr('Журнал'), "*.log *.txt"), (self.tr('Все файлы'), "*.*")])
        if path:
            self.task(lambda: {"version": diagnose.VERSION, "mode": "local log",
                               "stability": stability.analyze(stability.file_lines(path))})

    def export(self):
        if self.latest is None:
            return
        name = filedialog.asksaveasfilename(defaultextension=".json",
                                          filetypes=[("JSON", "*.json")])
        if not name:
            return
        try:
            with Path(name).open("x", encoding="utf-8") as file:
                json.dump({**self.latest, "history": list(self.history)}, file, indent=2)
            self.status.set(self.tr('Отчёт сохранён локально. Перед отправкой проверь его.'))
        except OSError:
            messagebox.showwarning(self.tr('Сохранение'), self.tr('Выбери новый доступный файл. Существующие файлы не перезаписываются.'))

    def close(self):
        self.monitoring = False
        if self.pending is not None:
            self.root.after_cancel(self.pending)
        if self.notifier:
            self.notifier.stop()
        if self.tray:
            self.tray.stop()
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--startup", action="store_true")
    mode.add_argument("--smoke-test", action="store_true")
    mode.add_argument("--tray-test", action="store_true")
    mode.add_argument("--notification-test", action="store_true", help="send a synthetic local notification (may request OS permission)")
    mode.add_argument("--notification-probe", action="store_true", help=argparse.SUPPRESS)
    mode.add_argument("--notification-helper", choices=("authorize", "test", "problem", "restored"), help=argparse.SUPPRESS)
    parser.add_argument("--notification-language", choices=("ru", "en"), default="ru", help=argparse.SUPPRESS)
    mode.add_argument("--tray-helper", choices=("ru", "en"), help=argparse.SUPPRESS)
    mode.add_argument("--enable-autostart", action="store_true")
    mode.add_argument("--disable-autostart", action="store_true")
    args = parser.parse_args()
    if not (desktop_platform.WINDOWS or desktop_platform.POSIX_DESKTOP):
        print("Unsupported operating system.")
        return 2
    if args.notification_test or args.notification_probe or args.notification_helper:
        if desktop_platform.WINDOWS:
            print("This test is for Linux/macOS notifications.")
            return 2
        import posix_notifications as pn
        success = (pn.probe() if args.notification_probe else
                   pn.run(args.notification_helper or "test", args.notification_language))
        print("Native notification:", "accepted / available" if success else "unavailable")
        return 0 if success else 2
    if args.tray_helper:
        if not desktop_platform.POSIX_DESKTOP:
            return 2
        from posix_tray import helper
        return helper(args.tray_helper)
    if args.enable_autostart or args.disable_autostart:
        try:
            result = startup.set_enabled(args.enable_autostart)
            print("Autostart:", result)
            return 0 if result == ("on" if args.enable_autostart else "off") else 2
        except OSError:
            print("Autostart unavailable; no VPN settings changed.")
            return 2
    if args.tray_test:
        tray = desktop_platform.Tray(queue.Queue(), Path(__file__).with_name("XrayDiagnostics.ico"))
        try:
            started = tray.start()
            available = started and (tray.available if desktop_platform.WINDOWS else tray.wait_ready())
            print("Native tray:", "OK" if available else "unavailable")
        finally:
            tray.stop()
        return 0 if available else 2
    if args.smoke_test:
        root = tk.Tk()
        root.withdraw()
        app = DiagnosticApp(root, smoke=True)
        report = diagnose.demo_report()
        report["stability"] = stability.analyze(stability.DEMO)
        app.display(report)
        root.update_idletasks()
        assert app.success.get() == "2/3"
        assert len(app.tree.get_children()) > 10
        assert len(app.history) == 1
        app.draw_chart()
        for language in ("en", "ru"):
            app.language_choice.set(i18n.LANGUAGES[language])
            app.change_language()
            root.update_idletasks()
            assert app.language == language
            assert app.tree.heading("item", "text") == app.tr("Проверка")
            assert app.success.get() == "2/3"
            assert len(app.history) == 1
        root.destroy()
        print("GUI smoke test: OK")
        return 0
    try:
        lock = desktop_platform.Instance()
    except OSError:
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning(i18n.tr(state_store.load()['language'], 'Запуск'), i18n.tr(state_store.load()['language'], 'Не удалось получить блокировку единственного экземпляра.'))
        root.destroy()
        return 2
    try:
        if not lock.acquired:
            if not desktop_platform.show_existing():
                root = tk.Tk()
                root.withdraw()
                messagebox.showinfo(i18n.tr(state_store.load()['language'], 'Запуск'), i18n.tr(state_store.load()['language'], 'Программа уже запущена.'))
                root.destroy()
            return 0
        root = tk.Tk()
        DiagnosticApp(root, on_startup=args.startup)
        root.mainloop()
        return 0
    finally:
        lock.close()


if __name__ == "__main__":
    raise SystemExit(main())
