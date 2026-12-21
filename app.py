"""Локальное desktop-приложение для запуска анализа остановок УЭЦН."""
from __future__ import annotations

import queue
import threading
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

from config import BASE_DIR, MANUFACTURER, PLOTS_DIR
from main import process_well


def discover_wells() -> list[str]:
    """Возвращает номера скважин, для которых есть локальные файлы телеметрии."""
    root = Path(BASE_DIR) / MANUFACTURER
    if not root.is_dir():
        return []
    wells = []
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        has_data = any(folder.rglob("*.parquet")) or any(folder.rglob("*.csv"))
        if has_data:
            wells.append(folder.name)
    return sorted(wells, key=lambda value: (not value.isdigit(), int(value) if value.isdigit() else value))


class StopDetectionApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Обнаружение остановок УЭЦН")
        self.root.geometry("620x430")
        self.root.minsize(560, 390)
        self.events: queue.Queue = queue.Queue()
        self.last_plot: Path | None = None

        outer = ttk.Frame(root, padding=22)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Обнаружение остановок УЭЦН", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text="Выберите скважину. Приложение найдёт её папку, обработает локальные данные и построит графики.",
            wraplength=560,
        ).pack(anchor="w", pady=(8, 18))

        ttk.Label(outer, text="Номер скважины").pack(anchor="w")
        row = ttk.Frame(outer)
        row.pack(fill="x", pady=(5, 14))

        self.wells = discover_wells()
        self.well_var = tk.StringVar(value=self.wells[0] if self.wells else "")
        self.combo = ttk.Combobox(row, textvariable=self.well_var, values=self.wells, state="readonly", width=24)
        self.combo.pack(side="left", fill="x", expand=True)

        self.refresh_button = ttk.Button(row, text="Обновить список", command=self.refresh_wells)
        self.refresh_button.pack(side="left", padx=(8, 0))

        self.run_button = ttk.Button(outer, text="Запустить анализ", command=self.start_analysis)
        self.run_button.pack(fill="x", ipady=5)

        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(14, 8))

        self.status_var = tk.StringVar(value=self.initial_status())
        ttk.Label(outer, textvariable=self.status_var, wraplength=560).pack(anchor="w")

        self.summary = tk.Text(outer, height=7, wrap="word", state="disabled")
        self.summary.pack(fill="both", expand=True, pady=(12, 8))

        self.open_button = ttk.Button(outer, text="Открыть последний график", command=self.open_last_plot, state="disabled")
        self.open_button.pack(fill="x")

        self.root.after(200, self.poll_events)

    def initial_status(self) -> str:
        if self.wells:
            return f"Найдено папок со скважинами: {len(self.wells)}. Данные остаются на этом компьютере."
        return f"Папки со скважинами не найдены. Проверьте каталог: {Path(BASE_DIR) / MANUFACTURER}"

    def refresh_wells(self):
        self.wells = discover_wells()
        self.combo["values"] = self.wells
        self.well_var.set(self.wells[0] if self.wells else "")
        self.status_var.set(self.initial_status())

    def write_summary(self, text: str):
        self.summary.configure(state="normal")
        self.summary.delete("1.0", "end")
        self.summary.insert("end", text)
        self.summary.configure(state="disabled")

    def start_analysis(self):
        well_id = self.well_var.get().strip()
        if not well_id:
            messagebox.showwarning("Нет скважины", "Сначала выберите номер скважины.")
            return

        telemetry_dir = Path(BASE_DIR) / MANUFACTURER / well_id
        if not telemetry_dir.is_dir():
            messagebox.showerror("Папка не найдена", f"Не найдена папка:\n{telemetry_dir}")
            return

        self.run_button.configure(state="disabled")
        self.refresh_button.configure(state="disabled")
        self.progress.start(12)
        self.status_var.set(f"Обрабатывается скважина {well_id}. Это может занять некоторое время.")
        self.write_summary("Идёт загрузка и анализ данных. Не закрывайте приложение до завершения.")

        worker = threading.Thread(target=self.run_worker, args=(well_id,), daemon=True)
        worker.start()

    def run_worker(self, well_id: str):
        try:
            result = process_well(well_id)
            self.events.put(("done", result))
        except Exception as error:
            self.events.put(("error", str(error)))

    def poll_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                self.progress.stop()
                self.run_button.configure(state="normal")
                self.refresh_button.configure(state="normal")

                if kind == "error":
                    self.status_var.set("Обработка завершилась с ошибкой.")
                    self.write_summary(payload)
                    messagebox.showerror("Ошибка обработки", payload)
                    continue

                result = payload
                well_id = result.get("well_id", "?")
                plot_path = Path(PLOTS_DIR) / f"{well_id}_signals.html"
                self.last_plot = plot_path if plot_path.is_file() else None

                lines = [
                    f"Скважина: {well_id}",
                    f"Статус: {result.get('status')}",
                    f"Строк телеметрии: {result.get('telemetry_rows', 0):,}",
                    f"Точек временной шкалы: {result.get('timeline_rows', 0):,}",
                    f"Обнаружено событий: {result.get('stop_events', 0)}",
                    f"Строк результата сопоставления: {result.get('match_rows', 0)}",
                ]
                if result.get("error"):
                    lines.append(f"Ошибка: {result['error']}")
                self.write_summary("\n".join(lines))

                if result.get("status") == "success":
                    self.status_var.set("Обработка завершена.")
                    if self.last_plot:
                        self.open_button.configure(state="normal")
                        webbrowser.open(self.last_plot.resolve().as_uri())
                    else:
                        self.status_var.set("Обработка завершена, но график не был создан.")
                else:
                    self.status_var.set(f"Обработка завершилась со статусом: {result.get('status')}")
        except queue.Empty:
            pass
        self.root.after(200, self.poll_events)

    def open_last_plot(self):
        if self.last_plot and self.last_plot.is_file():
            webbrowser.open(self.last_plot.resolve().as_uri())
        else:
            messagebox.showwarning("График не найден", "Сначала выполните анализ скважины.")


def main():
    root = tk.Tk()
    StopDetectionApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
