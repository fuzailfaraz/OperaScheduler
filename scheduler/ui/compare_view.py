"""
CompareView — Toplevel window comparing all 6 scheduling algorithms.
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import csv

try:
    from scheduler.core.sim_engine import run_simulation, run_all_algorithms
    from scheduler.io.loader import load_csv, save_csv, validate_process_row, validate_all
    from scheduler.io.settings import load_settings, save_settings
    CORE_AVAILABLE = True
except ImportError:
    CORE_AVAILABLE = False

try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    MPL_AVAILABLE = True
except ImportError:
    MPL_AVAILABLE = False

try:
    from scheduler.ui.gantt_view import GanttView
except ImportError:
    GanttView = None

_ALGO_NAMES = ["FCFS", "SJF", "SRTF", "Priority (NP)", "Priority (P)", "Round Robin"]
_GREEN = "#c6efce"
_RED   = "#ffc7ce"


class CompareView:
    """Open a comparison Toplevel. Call show() as a class method."""

    @classmethod
    def show(cls, parent, processes, quantum=2, lower_is_higher=True):
        win = cls(parent, processes, quantum, lower_is_higher)
        return win

    def __init__(self, parent, processes, quantum=2, lower_is_higher=True):
        self._results = {}
        self._processes = processes
        self._quantum = quantum
        self._lower_is_higher = lower_is_higher

        self.top = tk.Toplevel(parent)
        self.top.title("Algorithm Comparison")
        self.top.geometry("820x580")
        self.top.grab_set()

        if not CORE_AVAILABLE:
            ttk.Label(self.top, text="Core module not loaded yet.",
                      font=("Arial", 13)).pack(expand=True)
            return

        self._run_all()
        self._build()

    # ---------------------------------------------------------------- run
    def _run_all(self):
        try:
            self._results = run_all_algorithms(self._processes, self._quantum, self._lower_is_higher)
        except Exception as e:
            messagebox.showerror("Error", f"Could not run algorithms:\n{e}", parent=self.top)
            self._results = {}

    # ---------------------------------------------------------------- build
    def _build(self):
        self.top.columnconfigure(0, weight=1)
        self.top.rowconfigure(1, weight=1)

        # Title
        ttk.Label(self.top, text="Algorithm Comparison", font=("Arial", 13, "bold")).grid(
            row=0, column=0, pady=(10, 4))

        notebook = ttk.Notebook(self.top)
        notebook.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)

        # Tab 1: Summary table + bar chart
        tab_summary = ttk.Frame(notebook)
        notebook.add(tab_summary, text="Summary")
        self._build_summary_tab(tab_summary)

        # Buttons row
        btn_frame = ttk.Frame(self.top)
        btn_frame.grid(row=2, column=0, sticky="e", padx=10, pady=6)
        ttk.Button(btn_frame, text="📥 Export CSV", command=self._on_export).pack(side="right", padx=4)
        ttk.Button(btn_frame, text="Close", command=self.top.destroy).pack(side="right")

    def _build_summary_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=0)
        parent.rowconfigure(1, weight=1)
        parent.rowconfigure(2, weight=0)

        # --- Treeview ---
        cols = ("algorithm", "avg_wt", "avg_tat", "avg_rt", "cpu_util", "ctx_switches")
        hdrs = {"algorithm": "Algorithm", "avg_wt": "Avg WT", "avg_tat": "Avg TAT",
                "avg_rt": "Avg RT", "cpu_util": "CPU Util%", "ctx_switches": "Ctx Switches"}

        tree_frame = ttk.Frame(parent)
        tree_frame.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))

        self.summary_tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=7)
        for col in cols:
            self.summary_tree.heading(col, text=hdrs[col])
            self.summary_tree.column(col, width=110, anchor="center")

        self.summary_tree.pack(side="left", fill="both", expand=True)

        # Populate
        self._populate_summary()

        # Double-click to show Gantt for that algorithm
        self.summary_tree.bind("<Double-1>", self._on_summary_double_click)

        # --- Bar chart ---
        if MPL_AVAILABLE and self._results:
            chart_frame = ttk.Frame(parent)
            chart_frame.grid(row=1, column=0, sticky="nsew", padx=6)
            self._build_bar_chart(chart_frame)

        # --- Insight label ---
        insight = self._build_insight()
        ttk.Label(parent, text=insight, font=("Arial", 9, "italic"),
                  foreground="#444444", wraplength=760).grid(
            row=2, column=0, padx=10, pady=(2, 6), sticky="w")

    def _populate_summary(self):
        if not self._results:
            return

        # Gather metric lists for column-wise best detection
        col_values = {
            "avg_wt": [], "avg_tat": [], "avg_rt": [], "cpu_util": [], "ctx_switches": []
        }
        rows_data = []
        for name, res in self._results.items():
            m = res.get("metrics", {})
            row = {
                "algorithm": name,
                "avg_wt": round(m.get("avg_wt", 0), 2),
                "avg_tat": round(m.get("avg_tat", 0), 2),
                "avg_rt": round(m.get("avg_rt", 0), 2),
                "cpu_util": round(m.get("cpu_utilization", 0), 1),
                "ctx_switches": m.get("context_switches", 0),
            }
            rows_data.append(row)
            for k in col_values:
                col_values[k].append(row[k])

        # Best: lower for wt/tat/rt/ctx, higher for cpu_util
        bests = {}
        for k in ("avg_wt", "avg_tat", "avg_rt", "ctx_switches"):
            bests[k] = min(col_values[k])
        bests["cpu_util"] = max(col_values["cpu_util"])

        self._rows_data = rows_data
        self.summary_tree.tag_configure("best", background=_GREEN, foreground="#234d20")

        for row in rows_data:
            iid = self.summary_tree.insert("", "end", values=(
                row["algorithm"],
                f'{row["avg_wt"]:.2f}',
                f'{row["avg_tat"]:.2f}',
                f'{row["avg_rt"]:.2f}',
                f'{row["cpu_util"]:.1f}%',
                row["ctx_switches"],
            ))
            # Tag row if any metric is best (simple approach: check avg_wt)
            if row["avg_wt"] == bests["avg_wt"]:
                self.summary_tree.item(iid, tags=("best",))

    def _build_bar_chart(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        fig, ax = plt.subplots(figsize=(7, 2.5))
        fig.patch.set_facecolor("#f5f5f5")

        names = [r["algorithm"] for r in self._rows_data]
        wts   = [r["avg_wt"] for r in self._rows_data]
        tats  = [r["avg_tat"] for r in self._rows_data]

        x = range(len(names))
        width = 0.35
        ax.bar([i - width/2 for i in x], wts, width=width, label="Avg WT", color="#4e79a7")
        ax.bar([i + width/2 for i in x], tats, width=width, label="Avg TAT", color="#f28e2b")
        ax.set_xticks(list(x))
        ax.set_xticklabels(names, fontsize=8, rotation=15, ha="right")
        ax.set_ylabel("Time (ms)", fontsize=9)
        ax.legend(fontsize=8)
        ax.set_facecolor("#fafafa")
        fig.tight_layout(pad=0.5)

        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        canvas.draw()

    def _build_insight(self):
        if not self._rows_data:
            return "No data."
        best = min(self._rows_data, key=lambda r: r["avg_wt"])
        return (f"💡 {best['algorithm']} has the lowest average waiting time "
                f"({best['avg_wt']:.2f} ms) among all algorithms.")

    def _on_summary_double_click(self, event):
        sel = self.summary_tree.selection()
        if not sel:
            return
        vals = self.summary_tree.item(sel[0], "values")
        algo_name = vals[0]
        if not GanttView:
            messagebox.showinfo("No Gantt", "GanttView not available.")
            return
        res = self._results.get(algo_name)
        if not res:
            return
        timeline = res.get("timeline", [])
        sub = tk.Toplevel(self.top)
        sub.title(f"Gantt — {algo_name}")
        sub.geometry("700x180")
        gv = GanttView(sub)
        gv.pack(fill="both", expand=True)
        gv.render(timeline)

    def _on_export(self):
        if not self._rows_data:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Export Comparison"
        )
        if not path:
            return
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["algorithm", "avg_wt", "avg_tat",
                                                    "avg_rt", "cpu_util", "ctx_switches"])
            writer.writeheader()
            writer.writerows(self._rows_data)
