"""
Main application window for CPU Scheduling Simulator.
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import sys

# Add project root to path
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from scheduler.core.sim_engine import run_simulation, run_all_algorithms
    from scheduler.core.process import Process
    from scheduler.core.live_engine import LiveEngine
    from scheduler.io.loader import load_csv, save_csv, validate_process_row, validate_all
    from scheduler.io.settings import load_settings, save_settings
    CORE_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Core not available: {e}")
    CORE_AVAILABLE = False

from scheduler.ui.process_table import ProcessTable
from scheduler.ui.gantt_view import GanttView
from scheduler.ui.results_view import ResultsView
from scheduler.ui.compare_view import CompareView
from scheduler.ui.live_panel import LivePanel

ALGORITHMS = [
    "FCFS",
    "SJF",
    "SRTF",
    "Priority (NP)",
    "Priority (P)",
    "Round Robin",
]


class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self._config_path = os.path.join(_PROJECT_ROOT, "config.json")
        if CORE_AVAILABLE:
            self._settings = load_settings(self._config_path)
        else:
            self._settings = {
                "last_algorithm": "FCFS",
                "quantum": 2,
                "lower_is_higher": True,
                "tick_length_ms": 100,
                "theme": "light",
                "window_width": 1200,
                "window_height": 700,
            }

        self.title("CPU Scheduler")
        self.minsize(900, 600)
        w = int(self._settings.get("window_width", 1200))
        h = int(self._settings.get("window_height", 700))
        self.geometry(f"{w}x{h}")

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        # State
        self._mode = "simulate"
        self._has_run = False
        self._last_timeline = []
        self._step_tick = 0
        self._max_tick = 0
        self._quantum_after_id = None
        self._live_engine = None
        self._hint_frame = None

        self._algo_var = tk.StringVar(value=self._settings.get("last_algorithm", "FCFS"))
        self._quantum_var = tk.StringVar(value=str(self._settings.get("quantum", 2)))

        self._build_ui()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # Apply initial algorithm visibility
        self._update_quantum_visibility()

        # Show first-launch hint if table is empty
        if not self.process_table.get_processes():
            self.show_hint()

    # ------------------------------------------------------------------ UI build
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # --- TOOLBAR ---
        toolbar = ttk.Frame(self, padding=(8, 6), relief="raised")
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(1, weight=1)

        ttk.Label(toolbar, text="CPU Scheduling Simulator", font=("Arial", 13, "bold")).grid(
            row=0, column=0, sticky="w"
        )

        mode_frame = ttk.Frame(toolbar)
        mode_frame.grid(row=0, column=1)
        self._btn_sim_mode = ttk.Button(
            mode_frame, text="Simulate", command=lambda: self._switch_mode("simulate")
        )
        self._btn_sim_mode.pack(side="left", padx=4)
        self._btn_live_mode = ttk.Button(
            mode_frame, text="Live", command=lambda: self._switch_mode("live")
        )
        self._btn_live_mode.pack(side="left", padx=4)

        right_tb = ttk.Frame(toolbar)
        right_tb.grid(row=0, column=2, sticky="e")
        ttk.Button(right_tb, text="⚙", width=3, command=self.on_settings_click).pack(
            side="left", padx=2
        )
        ttk.Button(right_tb, text="?", width=3, command=self.on_help_click).pack(
            side="left", padx=2
        )

        # --- MAIN CONTAINER ---
        self._main_container = ttk.Frame(self)
        self._main_container.grid(row=1, column=0, sticky="nsew")
        self._main_container.columnconfigure(0, weight=1)
        self._main_container.rowconfigure(0, weight=1)

        # Simulate PanedWindow (vertical split: top controls, bottom results)
        self._sim_pane = ttk.PanedWindow(self._main_container, orient="vertical")
        self._sim_pane.grid(row=0, column=0, sticky="nsew")

        # Top area: Processes + Algorithm
        top_pane = ttk.Frame(self._sim_pane, padding=6)
        top_pane.columnconfigure(0, weight=3)
        top_pane.columnconfigure(1, weight=2)
        top_pane.rowconfigure(0, weight=1)
        self._sim_pane.add(top_pane, weight=1)

        # PROCESSES panel
        proc_frame = ttk.LabelFrame(top_pane, text="Processes", padding=6)
        proc_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        proc_frame.columnconfigure(0, weight=1)
        proc_frame.rowconfigure(0, weight=1)

        self.process_table = ProcessTable(proc_frame)
        self.process_table.grid(row=0, column=0, sticky="nsew")

        proc_btns = ttk.Frame(proc_frame)
        proc_btns.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        ttk.Button(proc_btns, text="+ Add", command=self._on_add_row).pack(side="left", padx=2)
        ttk.Button(proc_btns, text="Del", command=self.process_table.delete_selected).pack(
            side="left", padx=2
        )
        ttk.Button(proc_btns, text="Dup", command=self.process_table.duplicate_selected).pack(
            side="left", padx=2
        )
        ttk.Button(proc_btns, text="Load CSV", command=self.on_load_csv).pack(
            side="left", padx=(10, 2)
        )
        ttk.Button(proc_btns, text="Save CSV", command=self.on_save_csv).pack(
            side="left", padx=2
        )

        # ALGORITHM panel
        algo_frame = ttk.LabelFrame(top_pane, text="Algorithm", padding=8)
        algo_frame.grid(row=0, column=1, sticky="nsew")
        algo_frame.columnconfigure(0, weight=1)

        for i, algo in enumerate(ALGORITHMS):
            rb = ttk.Radiobutton(
                algo_frame,
                text=algo,
                value=algo,
                variable=self._algo_var,
                command=self.on_algorithm_changed,
            )
            rb.grid(row=i, column=0, sticky="w", pady=2)

        # Quantum row (shown only for Round Robin)
        self._quantum_frame = ttk.Frame(algo_frame)
        self._quantum_frame.grid(row=len(ALGORITHMS), column=0, sticky="w", pady=(6, 4))
        ttk.Label(self._quantum_frame, text="Quantum:").pack(side="left", padx=(0, 6))
        self._ent_quantum = ttk.Entry(
            self._quantum_frame, textvariable=self._quantum_var, width=6
        )
        self._ent_quantum.pack(side="left")
        self._quantum_var.trace_add("write", lambda *_: self.on_quantum_changed())

        # Action buttons
        action_frame = ttk.Frame(algo_frame)
        action_frame.grid(row=len(ALGORITHMS) + 1, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(action_frame, text="▶ Run", command=self.on_run).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(action_frame, text="Compare All", command=self.on_compare_all).pack(
            side="left"
        )

        # Bottom area: RESULTS (Gantt + Stepper + ResultsView)
        res_frame = ttk.LabelFrame(self._sim_pane, text="Results", padding=6)
        res_frame.columnconfigure(0, weight=1)
        res_frame.rowconfigure(0, weight=1)
        res_frame.rowconfigure(2, weight=1)
        self._sim_pane.add(res_frame, weight=2)

        self.gantt_view = GanttView(res_frame)
        self.gantt_view.grid(row=0, column=0, sticky="nsew")
        self.gantt_view.on_block_click = self.on_gantt_block_click

        # Stepper + insight bar
        step_bar = ttk.Frame(res_frame, padding=(0, 4))
        step_bar.grid(row=1, column=0, sticky="ew")
        ttk.Button(step_bar, text="◀ Prev", command=self.on_step_prev).pack(side="left", padx=2)
        self._lbl_tick = ttk.Label(step_bar, text="Tick: 0/0", width=14, anchor="center")
        self._lbl_tick.pack(side="left", padx=4)
        ttk.Button(step_bar, text="▶ Next", command=self.on_step_next).pack(side="left", padx=2)
        self._lbl_insight = ttk.Label(
            step_bar, text="", foreground="#444444", font=("Arial", 9, "italic")
        )
        self._lbl_insight.pack(side="left", padx=(14, 0))
        ttk.Button(step_bar, text="Export PNG", command=self.on_export_gantt_png).pack(
            side="right", padx=2
        )

        self.results_view = ResultsView(res_frame)
        self.results_view.grid(row=2, column=0, sticky="nsew")

        # --- LIVE PANEL (hidden initially) ---
        self.live_panel = LivePanel(self._main_container)
        if CORE_AVAILABLE:
            self._live_engine = LiveEngine(
                algorithm=self._algo_var.get(),
                quantum=self._parse_quantum(default=2),
                lower_is_higher=bool(self._settings.get("lower_is_higher", True)),
                on_update_callback=self.live_panel.on_engine_update,
            )
            self.live_panel.set_engine(self._live_engine)

    def _bind_shortcuts(self):
        self.bind("<Control-r>", lambda e: self.on_run())
        self.bind("<Control-R>", lambda e: self.on_run())
        self.bind("<Control-z>", lambda e: self.process_table.undo_last_delete())
        self.bind("<Control-Z>", lambda e: self.process_table.undo_last_delete())

    # ------------------------------------------------------------------ mode
    def _switch_mode(self, mode):
        if mode == self._mode:
            return
        self._mode = mode
        if mode == "live":
            self._sim_pane.grid_remove()
            self.live_panel.grid(row=0, column=0, sticky="nsew")
            if self._live_engine is not None:
                self._live_engine.algorithm = self._algo_var.get()
                self._live_engine.quantum = self._parse_quantum(default=2)
                self._live_engine.start()
        else:
            self.live_panel.grid_remove()
            self._sim_pane.grid(row=0, column=0, sticky="nsew")

    # ------------------------------------------------------------------ helpers
    def _on_add_row(self):
        self._hide_hint()
        self.process_table.add_row()

    def _parse_quantum(self, default=2):
        try:
            q = int(self._quantum_var.get().strip())
            return q if q > 0 else default
        except ValueError:
            return default

    def _update_quantum_visibility(self):
        if self._algo_var.get() == "Round Robin":
            self._quantum_frame.grid()
        else:
            self._quantum_frame.grid_remove()

    def _collect_validated_processes(self):
        """Validate table rows and return list[Process] or None on error."""
        rows = self.process_table.get_processes()
        if not rows:
            messagebox.showwarning("No Processes", "Add at least one process first.", parent=self)
            return None

        if CORE_AVAILABLE:
            for idx, row in enumerate(rows):
                ok, msg = validate_process_row(row)
                if not ok:
                    children = self.process_table.tree.get_children()
                    if idx < len(children):
                        iid = children[idx]
                        self.process_table.tree.selection_set(iid)
                        self.process_table.tree.see(iid)
                    messagebox.showerror("Validation Error", msg, parent=self)
                    return None

            cross_errors = validate_all(rows)
            if cross_errors:
                messagebox.showerror("Validation Error", "\n".join(cross_errors), parent=self)
                return None

            processes = [
                Process(
                    pid=str(r["pid"]).strip(),
                    arrival=int(r["arrival"]),
                    burst=int(r["burst"]),
                    priority=int(r["priority"]),
                )
                for r in rows
            ]
            return processes
        return None

    # ------------------------------------------------------------------ actions
    def on_run(self):
        if not CORE_AVAILABLE:
            messagebox.showerror("Unavailable", "Core simulation engine is not loaded.", parent=self)
            return

        self._hide_hint()
        processes = self._collect_validated_processes()
        if not processes:
            return

        algo = self._algo_var.get()
        quantum = self._parse_quantum(default=2)
        if algo == "Round Robin":
            try:
                q_val = int(self._quantum_var.get().strip())
                if q_val <= 0:
                    raise ValueError
                quantum = q_val
            except ValueError:
                messagebox.showerror("Invalid Quantum", "Quantum must be a positive integer.", parent=self)
                self._ent_quantum.focus_set()
                return

        lower_is_higher = bool(self._settings.get("lower_is_higher", True))

        try:
            res = run_simulation(processes, algo, quantum=quantum, lower_is_higher=lower_is_higher)
        except Exception as e:
            messagebox.showerror("Simulation Error", str(e), parent=self)
            return

        self._has_run = True
        self._last_timeline = res.get("timeline", [])
        self._max_tick = max((end for _, _, end in self._last_timeline), default=0)
        self._step_tick = self._max_tick
        self._lbl_tick.config(text=f"Tick: {self._step_tick}/{self._max_tick}")

        self.gantt_view.render(self._last_timeline, res.get("processes"))
        metrics = res.get("metrics", {})
        self.results_view.show_results(metrics)

        self._lbl_insight.config(
            text=f"{algo} | Avg WT: {metrics.get('avg_wt', 0):.2f} | "
                 f"CPU Util: {metrics.get('cpu_utilization', 0):.1f}% | "
                 f"Ctx Switches: {metrics.get('context_switches', 0)}"
        )

    def on_load_csv(self):
        if not CORE_AVAILABLE:
            messagebox.showerror("Unavailable", "IO loader is not loaded.", parent=self)
            return
        path = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Load Processes CSV",
        )
        if not path:
            return
        rows, errors = load_csv(path)
        if rows:
            self._hide_hint()
            self.process_table.set_processes(rows)
        if errors:
            messagebox.showwarning("CSV Warnings", "\n".join(errors), parent=self)

    def on_save_csv(self):
        if not CORE_AVAILABLE:
            messagebox.showerror("Unavailable", "IO loader is not loaded.", parent=self)
            return
        rows = self.process_table.get_processes()
        if not rows:
            messagebox.showinfo("Empty Table", "Nothing to save.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Save Processes CSV",
        )
        if not path:
            return
        save_csv(rows, path)

    def on_compare_all(self):
        if not CORE_AVAILABLE:
            CompareView.show(self, [], 2, True)
            return
        processes = self._collect_validated_processes()
        if not processes:
            return
        quantum = self._parse_quantum(default=2)
        lower_is_higher = bool(self._settings.get("lower_is_higher", True))
        CompareView.show(self, processes, quantum, lower_is_higher)

    def on_step_prev(self):
        if not self._last_timeline:
            return
        self._step_tick = max(0, self._step_tick - 1)
        self._lbl_tick.config(text=f"Tick: {self._step_tick}/{self._max_tick}")
        self.gantt_view.step_to(self._step_tick)

    def on_step_next(self):
        if not self._last_timeline:
            return
        self._step_tick = min(self._max_tick, self._step_tick + 1)
        self._lbl_tick.config(text=f"Tick: {self._step_tick}/{self._max_tick}")
        self.gantt_view.step_to(self._step_tick)

    def on_algorithm_changed(self):
        self._update_quantum_visibility()
        if self._has_run:
            self.on_run()

    def on_quantum_changed(self):
        if self._quantum_after_id is not None:
            self.after_cancel(self._quantum_after_id)
            self._quantum_after_id = None
        if self._has_run and self._algo_var.get() == "Round Robin":
            self._quantum_after_id = self.after(500, self.on_run)

    def on_gantt_block_click(self, pid):
        self.results_view.highlight_row(pid)
        self.process_table.highlight_row(pid)

    def on_export_gantt_png(self):
        if not self._last_timeline:
            messagebox.showinfo("No Chart", "Run the scheduler first to export the Gantt chart.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG image", "*.png"), ("All files", "*.*")],
            title="Export Gantt Chart as PNG",
        )
        if not path:
            return
        self.gantt_view.export_image(path)

    def show_hint(self):
        if self._hint_frame is not None:
            return
        self._hint_frame = ttk.Frame(self, padding=6, relief="groove")
        self._hint_frame.place(relx=0.5, rely=0.12, anchor="n")
        ttk.Label(
            self._hint_frame,
            text="No processes yet. Add rows, load a CSV, or try a built-in example:",
        ).pack(side="left", padx=(4, 8))
        ttk.Button(
            self._hint_frame, text="Try an example", command=self.on_try_example
        ).pack(side="left", padx=2)
        ttk.Button(self._hint_frame, text="✕", width=2, command=self._hide_hint).pack(
            side="left", padx=(4, 0)
        )

    def _hide_hint(self):
        if self._hint_frame is not None:
            self._hint_frame.destroy()
            self._hint_frame = None

    def on_try_example(self):
        sample_path = os.path.join(_PROJECT_ROOT, "samples", "basic.csv")
        if not os.path.exists(sample_path):
            messagebox.showerror("Not Found", f"Sample not found: {sample_path}", parent=self)
            return
        if CORE_AVAILABLE:
            rows, errors = load_csv(sample_path)
            if rows:
                self._hide_hint()
                self.process_table.set_processes(rows)
            if errors:
                messagebox.showwarning("Sample Warnings", "\n".join(errors), parent=self)

    def on_settings_click(self):
        win = tk.Toplevel(self)
        win.title("Settings")
        win.geometry("320x200")
        win.grab_set()

        frm = ttk.Frame(win, padding=12)
        frm.pack(fill="both", expand=True)

        lih_var = tk.BooleanVar(value=bool(self._settings.get("lower_is_higher", True)))
        ttk.Checkbutton(
            frm,
            text="Lower priority number = higher priority",
            variable=lih_var,
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Label(frm, text="Tick length (ms):").grid(row=1, column=0, sticky="w", pady=4)
        tick_var = tk.StringVar(value=str(self._settings.get("tick_length_ms", 100)))
        ttk.Entry(frm, textvariable=tick_var, width=10).grid(row=1, column=1, sticky="w", pady=4)

        def save_and_close():
            self._settings["lower_is_higher"] = lih_var.get()
            try:
                self._settings["tick_length_ms"] = max(10, int(tick_var.get().strip()))
            except ValueError:
                pass
            if CORE_AVAILABLE:
                save_settings(self._settings, self._config_path)
            win.destroy()
            if self._has_run:
                self.on_run()

        btn_row = ttk.Frame(frm)
        btn_row.grid(row=2, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(btn_row, text="Save", command=save_and_close).pack(side="right", padx=4)
        ttk.Button(btn_row, text="Cancel", command=win.destroy).pack(side="right")

    def on_help_click(self):
        win = tk.Toplevel(self)
        win.title("Help & Shortcuts")
        win.geometry("380x260")
        win.grab_set()

        help_text = (
            "Keyboard Shortcuts:\n"
            "  • Ctrl+R : Run simulation\n"
            "  • Ctrl+Z : Undo last deleted process row\n"
            "  • Double-click / F2 : Edit table cell\n"
            "  • Tab : Move to next cell (Enter/Tab on last adds row)\n"
            "  • Del : Delete selected row\n\n"
            "Tips:\n"
            "  • Click a Gantt chart bar to highlight that PID.\n"
            "  • Use Prev / Next to step through execution ticks.\n"
            "  • Double-click a row in Compare All to view its Gantt."
        )
        ttk.Label(win, text=help_text, justify="left", padding=14).pack(
            fill="both", expand=True
        )
        ttk.Button(win, text="Close", command=win.destroy).pack(pady=(0, 10))

    def on_close(self):
        self._settings["last_algorithm"] = self._algo_var.get()
        self._settings["quantum"] = self._parse_quantum(default=2)
        self._settings["window_width"] = self.winfo_width()
        self._settings["window_height"] = self.winfo_height()
        if CORE_AVAILABLE:
            save_settings(self._settings, self._config_path)
        self.live_panel.stop_session()
        self.destroy()
