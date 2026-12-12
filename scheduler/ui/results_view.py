"""
ResultsView — displays per-process metrics and summary averages.
"""
import tkinter as tk
from tkinter import ttk, filedialog
import csv


class ResultsView(ttk.Frame):
    COLUMNS = ("pid", "ct", "tat", "wt", "rt")
    COL_HEADERS = {"pid": "PID", "ct": "CT", "tat": "TAT", "wt": "WT", "rt": "RT"}
    COL_WIDTHS = {"pid": 70, "ct": 70, "tat": 70, "wt": 70, "rt": 70}

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._current_metrics = None
        self._build()

    # ------------------------------------------------------------------ build
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.rowconfigure(1, weight=0)
        self.rowconfigure(2, weight=0)

        # --- Treeview ---
        tree_frame = ttk.Frame(self)
        tree_frame.grid(row=0, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tree_frame, columns=self.COLUMNS, show="headings", selectmode="browse", height=6
        )
        for col in self.COLUMNS:
            self.tree.heading(col, text=self.COL_HEADERS[col])
            self.tree.column(col, width=self.COL_WIDTHS[col], anchor="center", stretch=True)

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        # --- Averages bar ---
        avg_frame = ttk.Frame(self, relief="groove", padding=(6, 4))
        avg_frame.grid(row=1, column=0, sticky="ew", padx=4, pady=(2, 2))

        self._lbl_avg_tat = ttk.Label(avg_frame, text="Avg TAT: --")
        self._lbl_avg_wt  = ttk.Label(avg_frame, text="Avg WT: --")
        self._lbl_avg_rt  = ttk.Label(avg_frame, text="Avg RT: --")
        self._lbl_cpu     = ttk.Label(avg_frame, text="CPU Util: --")

        for i, lbl in enumerate([self._lbl_avg_tat, self._lbl_avg_wt,
                                   self._lbl_avg_rt, self._lbl_cpu]):
            lbl.grid(row=0, column=i*2, padx=(0, 4))
            if i < 3:
                ttk.Separator(avg_frame, orient="vertical").grid(
                    row=0, column=i*2+1, sticky="ns", padx=4)

        # --- Export button ---
        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=2, column=0, sticky="e", padx=4, pady=(0, 4))
        ttk.Button(btn_frame, text="📥 Export CSV", command=self._on_export).pack(side="right")

    # ---------------------------------------------------------------- public
    def show_results(self, metrics: dict):
        """Populate table from metrics dict."""
        self._current_metrics = metrics
        self.clear()

        for row in metrics.get("per_process", []):
            self.tree.insert("", "end", values=(
                row.get("pid", ""),
                row.get("ct", ""),
                row.get("tat", ""),
                row.get("wt", ""),
                row.get("rt", ""),
            ))

        avg_tat = metrics.get("avg_tat", 0)
        avg_wt  = metrics.get("avg_wt", 0)
        avg_rt  = metrics.get("avg_rt", 0)
        cpu     = metrics.get("cpu_utilization", 0)

        self._lbl_avg_tat.config(text=f"Avg TAT: {avg_tat:.2f}")
        self._lbl_avg_wt.config(text=f"Avg WT: {avg_wt:.2f}")
        self._lbl_avg_rt.config(text=f"Avg RT: {avg_rt:.2f}")
        self._lbl_cpu.config(text=f"CPU Util: {cpu:.1f}%")

    def highlight_row(self, pid: str):
        """Select and scroll to the row for the given PID."""
        for iid in self.tree.get_children():
            vals = self.tree.item(iid, "values")
            if vals[0] == pid:
                self.tree.selection_set(iid)
                self.tree.see(iid)
                return

    def clear(self):
        """Empty the table and reset averages."""
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self._lbl_avg_tat.config(text="Avg TAT: --")
        self._lbl_avg_wt.config(text="Avg WT: --")
        self._lbl_avg_rt.config(text="Avg RT: --")
        self._lbl_cpu.config(text="CPU Util: --")
        self._current_metrics = None

    # ---------------------------------------------------------------- internal
    def _on_export(self):
        if not self._current_metrics:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Export Results"
        )
        if not path:
            return
        rows = self._current_metrics.get("per_process", [])
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["pid", "ct", "tat", "wt", "rt"])
            writer.writeheader()
            writer.writerows(rows)
