"""Windows desktop UI for read-only v2rayN/Xray connection diagnostics."""

import argparse
import json
import queue
import threading
from collections import deque
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import diagnose
import stability
import startup
import state_store
import windows_ui

BG = "#111827"
PANEL = "#1e293b"
TEXT = "#f1f5f9"
MUTED = "#94a3b8"
ACCENT = "#38bdf8"
GREEN = "#34d399"
AMBER = "#fbbf24"


class DiagnosticApp:
    def __init__(self, root, smoke=False, on_startup=False):
        self.root = root
        self.results = queue.Queue()
        self.tray_events = queue.Queue()
        self.tray = None
        self.smoke = smoke
        self.last_health = None
        self.busy = False
        self.monitoring = False
        self.pending = None
        self.latest = None
        saved = state_store.clean({}) if smoke else state_store.load()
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
        self.status = tk.StringVar(value="Готово к проверке")
        self.autostart = tk.BooleanVar(value=not smoke and startup.state() == "on")
        self.interval = tk.StringVar(value=str(saved["interval"]))
        self.monitor_on_login = tk.BooleanVar(value=saved["monitor_on_login"])
        self.success = tk.StringVar(value="—")
        self.latency = tk.StringVar(value="—")
        self.proxy = tk.StringVar(value="—")
        self.process = tk.StringVar(value="—")
        self.counts = tk.StringVar(value="Проверка ещё не проводилась")
        self.style()
        self.build()
        if not smoke:
            self.tray = windows_ui.Tray(self.tray_events, Path(__file__).with_name("XrayDiagnostics.ico"))
            if not self.tray.start():
                self.tray_button.config(state="disabled")
            self.root.after(100, self.poll)
            if on_startup and self.monitor_on_login.get():
                self.root.after(1500, self.start_login_monitor)

    def style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 9),
                        background=PANEL, foreground=TEXT, borderwidth=0)
        style.map("TButton", background=[("active", "#334155")],
                  foreground=[("disabled", MUTED)])
        style.configure("Primary.TButton", background=ACCENT, foreground=BG)
        style.map("Primary.TButton", background=[("active", "#7dd3fc")])
        style.configure("TCheckbutton", background=BG, foreground=TEXT,
                        font=("Segoe UI", 10))
        style.map("TCheckbutton", background=[("active", BG)])
        style.configure("TCombobox", fieldbackground=PANEL, foreground=TEXT,
                        background=PANEL, padding=4)
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=TEXT, rowheight=31, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#334155", foreground=TEXT,
                        font=("Segoe UI", 10, "bold"), padding=6)
        style.map("Treeview", background=[("selected", "#075985")])

    def label(self, parent, text=None, variable=None, color=TEXT, font=("Segoe UI", 10), bg=BG):
        return tk.Label(parent, text=text, textvariable=variable, bg=bg, fg=color,
                        font=font, anchor="w", justify="left")

    def build(self):
        main = tk.Frame(self.root, bg=BG, padx=24, pady=20)
        main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=BG)
        header.pack(fill="x")
        self.label(header, "Xray Connection Diagnostics",
                   font=("Segoe UI", 23, "bold")).pack(side="left")
        self.label(header, "v" + diagnose.VERSION, color=MUTED).pack(side="right")
        self.label(main, "Диагностика подключения без изменения настроек VPN",
                   color=MUTED).pack(fill="x", pady=(1, 16))
        cards = tk.Frame(main, bg=BG)
        cards.pack(fill="x")
        for index, (title, var) in enumerate((
            ("HTTPS • успешные запросы", self.success),
            ("Среднее время ответа", self.latency),
            ("Системный прокси", self.proxy),
            ("Процессы VPN", self.process),
        )):
            cards.columnconfigure(index, weight=1, uniform="cards")
            card = tk.Frame(cards, bg=PANEL, padx=13, pady=12)
            card.grid(row=0, column=index, sticky="nsew", padx=(0, 7) if index < 3 else 0)
            self.label(card, title, color=MUTED, bg=PANEL).pack(fill="x")
            self.label(card, variable=var, font=("Segoe UI", 19, "bold"),
                       color=TEXT, bg=PANEL).pack(fill="x", pady=(5, 0))

        controls = tk.Frame(main, bg=BG)
        controls.pack(fill="x", pady=15)
        self.check_button = ttk.Button(controls, text="Проверить сейчас",
                                       style="Primary.TButton", command=self.start_check)
        self.check_button.pack(side="left", padx=(0, 8))
        self.monitor_button = ttk.Button(controls, text="Мониторинг: старт",
                                         command=self.toggle_monitor)
        self.monitor_button.pack(side="left", padx=(0, 8))
        self.label(controls, "Интервал, с", color=MUTED).pack(side="left", padx=(4, 5))
        interval_box = ttk.Combobox(controls, textvariable=self.interval, values=("30", "60", "120", "300"),
                                    state="readonly", width=5)
        interval_box.pack(side="left")
        interval_box.bind("<<ComboboxSelected>>", lambda _: self.save_preferences())
        ttk.Checkbutton(controls, text="Автозапуск Windows", variable=self.autostart,
                        command=self.change_startup).pack(side="right")

        settings = tk.Frame(main, bg=BG)
        settings.pack(fill="x", pady=(0, 9))
        ttk.Checkbutton(settings, text="Мониторинг при входе в Windows",
                        variable=self.monitor_on_login, command=self.save_preferences).pack(side="left")
        self.tray_button = ttk.Button(settings, text="В системный трей", command=self.hide_to_tray)
        self.tray_button.pack(side="right")

        chart_panel = tk.Frame(main, bg=PANEL, padx=14, pady=9)
        chart_panel.pack(fill="x", pady=(0, 12))
        self.label(chart_panel, "История времени ответа · последние 60 проверок",
                   font=("Segoe UI", 11, "bold"), bg=PANEL).pack(fill="x")
        self.chart = tk.Canvas(chart_panel, bg=PANEL, height=112, highlightthickness=0)
        self.chart.pack(fill="x", expand=True)
        self.chart.bind("<Configure>", lambda _: self.draw_chart())

        self.label(main, "Подключения и локальное состояние",
                   font=("Segoe UI", 13, "bold")).pack(fill="x", pady=(2, 6))
        table = tk.Frame(main, bg=BG)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("item", "state", "time"),
                                 show="headings", selectmode="browse", height=7)
        for key, title, width in (
            ("item", "Проверка", 400), ("state", "Результат", 230),
            ("time", "Время ответа", 130),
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
        ttk.Button(bottom, text="Анализ журнала", command=self.select_log).pack(side="left")
        ttk.Button(bottom, text="Сохранить отчёт", command=self.export).pack(side="left", padx=8)
        self.label(bottom, variable=self.counts, color=MUTED).pack(side="right")
        self.label(main, variable=self.status, color=ACCENT).pack(fill="x", pady=(11, 0))
        self.label(main, "HTTPS использует настройки системы. История хранится локально. "
                   "Кнопка «В системный трей» скрывает окно; выход — через меню значка.",
                   color=MUTED).pack(fill="x", pady=(4, 0))

    def insert(self, item, state, elapsed="—", ok=None):
        tags = ("ok",) if ok is True else ("bad",) if ok is False else ()
        self.tree.insert("", "end", values=(item, state, elapsed), tags=tags)

    def display(self, report):
        self.latest = report
        self.tree.delete(*self.tree.get_children())
        proc = report.get("processes", {})
        self.process.set(f'{sum(v == "found" for v in proc.values())}/{len(proc)}'
                         if proc and "unknown" not in proc.values() else "—")
        self.proxy.set("Настроен" if report.get("proxy_settings_present") is True
                       else "Нет" if report.get("proxy_settings_present") is False else "—")
        for name, state in proc.items():
            label = {"found": "Запущен", "not found": "Не найден",
                     "unknown": "Не определено"}.get(state, "Не определено")
            self.insert(name, label, ok=state == "found" if state != "unknown" else None)
        for port, state in report.get("local_tcp_ports", {}).items():
            self.insert("TCP " + port, {"LISTENING": "Прослушивается",
                        "not listening": "Не прослушивается",
                        "unknown": "Не определено"}.get(state, "Не определено"),
                        ok=True if state == "LISTENING" else None)
        for host, state in report.get("dns", {}).items():
            self.insert("DNS " + host, state, ok=state == "resolved")
        samples = []
        for group in report.get("https", []):
            for index, sample in enumerate(group["samples"], 1):
                samples.append(sample)
                code = f'HTTP {sample["status"]}' if sample["status"] is not None else "Ошибка"
                if sample["error"]:
                    code += " · " + sample["error"]
                self.insert(group["endpoint"] + " · " + str(index), code,
                            f'{sample["elapsed_ms"]:.0f} мс', sample["error"] is None)
        ok = [s["elapsed_ms"] for s in samples if s["error"] is None]
        self.success.set(f"{len(ok)}/{len(samples)}" if samples else "—")
        self.latency.set(f"{sum(ok) / len(ok):.0f} мс" if ok else "—")
        self.counts.set(f"HTTPS: {len(samples)} запросов" if samples else "Локальный анализ")
        event = report.get("stability")
        if event:
            for name, value in event["events"].items():
                self.insert(name, str(value))
            for name, value in event["latency"].items():
                self.insert(name, str(value) if value is not None else "Нет данных")
        if samples:
            self.history.append({
                "successful": len(ok), "attempts": len(samples),
                "mean_ms": round(sum(ok) / len(ok), 1) if ok else None,
            })
            self.draw_chart()
            self.save_preferences()
            healthy = len(ok) == len(samples)
            if self.tray and healthy != self.last_health:
                if not healthy:
                    self.tray.notify("Проблема соединения",
                                     f"Успешно {len(ok)} из {len(samples)} HTTPS-проверок.", True)
                elif self.last_health is False:
                    self.tray.notify("Соединение восстановлено", "Все HTTPS-проверки успешны.")
            self.last_health = healthy
        if samples and len(ok) != len(samples):
            self.status.set("Есть неуспешные запросы. Проверь результаты; настройки не изменены.")
        else:
            self.status.set("Проверка завершена. Отчёт не отправлялся.")

    def draw_chart(self):
        canvas = self.chart
        canvas.delete("all")
        width, height = max(canvas.winfo_width(), 240), max(canvas.winfo_height(), 100)
        if not self.history:
            canvas.create_text(width / 2, height / 2, text="История появится после проверки",
                               fill=MUTED, font=("Segoe UI", 10))
            return
        values = [sample["mean_ms"] for sample in self.history if sample["mean_ms"] is not None]
        high = max(100.0, max(values, default=100.0) * 1.15)
        left, right, top, bottom = 65, width - 18, 12, height - 23
        for frac in (0, 0.5, 1):
            y = bottom - (bottom - top) * frac
            canvas.create_line(left, y, right, y, fill="#334155")
            canvas.create_text(left - 9, y, text=f"{high * frac:.0f} мс", fill=MUTED,
                               anchor="e", font=("Segoe UI", 9))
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
        canvas.create_text(left, height - 5, text=f"Проверок: {len(self.history)}",
                           anchor="sw", fill=MUTED, font=("Segoe UI", 9))

    def save_preferences(self):
        if self.smoke:
            return
        try:
            state_store.save({"interval": int(self.interval.get()),
                              "monitor_on_login": self.monitor_on_login.get(),
                              "history": list(self.history)})
        except (OSError, ValueError):
            self.status.set("Не удалось сохранить локальную историю или настройки.")

    def start_login_monitor(self):
        if not self.monitoring and self.monitor_on_login.get():
            self.toggle_monitor()

    def hide_to_tray(self):
        if self.tray and self.tray.available:
            self.root.withdraw()
        else:
            self.status.set("Системный трей недоступен.")

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def poll_tray(self):
        while True:
            try:
                event, _ = self.tray_events.get_nowait()
            except queue.Empty:
                return True
            if event == "tray_show":
                self.show_window()
            elif event == "tray_toggle":
                self.toggle_monitor()
            elif event == "tray_exit":
                self.close()
                return False
            elif event == "tray_unavailable":
                self.tray_button.config(state="disabled")
                self.show_window()
                self.status.set("Системный трей недоступен.")

    def task(self, action):
        if self.busy:
            return
        self.busy = True
        self.check_button.config(state="disabled")
        self.status.set("Проверка выполняется...")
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
            self.status.set("Не удалось выполнить проверку. Настройки не изменены.")
        if self.monitoring:
            self.pending = self.root.after(int(self.interval.get()) * 1000, self.start_check)
        self.root.after(100, self.poll)

    def toggle_monitor(self):
        self.monitoring = not self.monitoring
        self.monitor_button.config(text="Мониторинг: стоп" if self.monitoring else "Мониторинг: старт")
        if self.monitoring:
            if not self.busy:
                self.start_check()
        elif self.pending is not None:
            self.root.after_cancel(self.pending)
            self.pending = None

    def change_startup(self):
        enabled = self.autostart.get()
        if enabled and not messagebox.askyesno(
                "Автозапуск", "Открывать эту программу при входе в Windows? "
                "Сетевые проверки при запуске не выполняются."):
            self.autostart.set(False)
            return
        try:
            state = startup.set_enabled(enabled)
            self.autostart.set(state == "on")
            self.status.set("Автозапуск включён." if state == "on" else
                            "Автозапуск выключен." if state == "off" else
                            "Не удалось подтвердить автозапуск.")
        except OSError:
            state = startup.state()
            self.autostart.set(state == "on")
            if state == "conflict":
                messagebox.showwarning("Автозапуск", "Старая версия уже в автозагрузке. "
                                       "Отключи автозапуск в старой версии, затем включи здесь.")
            else:
                messagebox.showwarning("Автозапуск", "Не удалось изменить запись текущего пользователя.")

    def select_log(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(title="Выбери журнал Xray",
                                          filetypes=[("Журнал", "*.log *.txt"), ("Все файлы", "*.*")])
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
            self.status.set("Отчёт сохранён локально. Перед отправкой проверь его.")
        except OSError:
            messagebox.showwarning("Сохранение", "Выбери новый доступный файл. "
                                   "Существующие файлы не перезаписываются.")

    def close(self):
        self.monitoring = False
        if self.pending is not None:
            self.root.after_cancel(self.pending)
        if self.tray:
            self.tray.stop()
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--startup", action="store_true")
    mode.add_argument("--smoke-test", action="store_true")
    mode.add_argument("--tray-test", action="store_true")
    mode.add_argument("--enable-autostart", action="store_true")
    mode.add_argument("--disable-autostart", action="store_true")
    args = parser.parse_args()
    if args.enable_autostart or args.disable_autostart:
        try:
            result = startup.set_enabled(args.enable_autostart)
            print("Autostart:", result)
            return 0 if result == ("on" if args.enable_autostart else "off") else 2
        except OSError:
            print("Autostart unavailable; no VPN settings changed.")
            return 2
    if args.tray_test:
        tray = windows_ui.Tray(queue.Queue(), Path(__file__).with_name("XrayDiagnostics.ico"))
        try:
            print("Native notification icon:", "OK" if tray.start() else "unavailable")
        finally:
            tray.stop()
        return 0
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
        root.destroy()
        print("GUI smoke test: OK")
        return 0
    try:
        lock = windows_ui.Instance()
    except OSError:
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning("Запуск", "Не удалось получить блокировку единственного экземпляра.")
        root.destroy()
        return 2
    try:
        if not lock.acquired:
            if not windows_ui.show_existing():
                root = tk.Tk()
                root.withdraw()
                messagebox.showinfo("Запуск", "Программа уже запущена.")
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
