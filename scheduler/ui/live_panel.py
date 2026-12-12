"""
LivePanel — UI widget for Live real-clock scheduling mode.
"""
import csv
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from scheduler.ui.gantt_view import GanttView


class LivePanel(ttk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._engine = None
        self._paused = False
        self._running_name = "None"
        self._elapsed_sec = 0.0
        self._after_id = None
        self._timeline = []
        self._build()
        self._schedule_tick()

    # ------------------------------------------------------------------ build
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        # --- Banner ---
        banner = tk.Label(
            self,
            text="⚠ SJF/SRTF use your estimate; results show measured time.",
            bg="#fff3cd",
            fg="#856404",
            font=("Arial", 9, "bold"),
            anchor="w",
            padx=8,
            pady=4,
            relief="solid",
            bd=1,
        )
        banner.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 4))

        # --- Top bar: Add a job ---
        top_frame = ttk.LabelFrame(self, text="Add a job", padding=6)
        top_frame.grid(row=1, column=0, sticky="ew", padx=6, pady=4)

        ttk.Label(top_frame, text="Name:").grid(row=0, column=0, padx=(0, 4))
        self.ent_name = ttk.Entry(top_frame, width=12)
        self.ent_name.grid(row=0, column=1, padx=(0, 8))
        self.ent_name.insert(0, "Job1")

        # Command vs Worker task container
        self._cmd_container = ttk.Frame(top_frame)
        self._cmd_container.grid(row=0, column=2, padx=(0, 8))

        self._lbl_cmd = ttk.Label(self._cmd_container, text="Command:")
        self.ent_cmd = ttk.Entry(self._cmd_container, width=20)
        self.ent_cmd.insert(0, "echo hello")

        self._lbl_worker = ttk.Label(self._cmd_container, text="Built-in CPU task (N sec):")
        self._worker_sec_var = tk.IntVar(value=2)
        self._spin_worker = ttk.Spinbox(
            self._cmd_container, from_=1, to=60, textvariable=self._worker_sec_var, width=5
        )

        self._is_worker_var = tk.BooleanVar(value=False)
        self._chk_worker = ttk.Checkbutton(
            top_frame,
            text="Worker task",
            variable=self._is_worker_var,
            command=self._toggle_worker_mode,
        )
        self._chk_worker.grid(row=0, column=3, padx=(0, 8))
        self._toggle_worker_mode()

        ttk.Label(top_frame, text="Est. Burst:").grid(row=0, column=4, padx=(0, 4))
        self.ent_burst = ttk.Entry(top_frame, width=6)
        self.ent_burst.grid(row=0, column=5, padx=(0, 8))
        self.ent_burst.insert(0, "2")

        ttk.Label(top_frame, text="Priority:").grid(row=0, column=6, padx=(0, 4))
        self.ent_priority = ttk.Entry(top_frame, width=6)
        self.ent_priority.grid(row=0, column=7, padx=(0, 8))
        self.ent_priority.insert(0, "1")

        ttk.Button(top_frame, text="+ Add", command=self.on_add_job).grid(row=0, column=8)

        # --- Middle: Running Job + Ready Queue ---
        mid_frame = ttk.Frame(self)
        mid_frame.grid(row=2, column=0, sticky="ew", padx=6, pady=4)
        mid_frame.columnconfigure(1, weight=1)

        self.lbl_running = ttk.Label(
            mid_frame,
            text="Running: None | Elapsed: 0.0s",
            font=("Arial", 10, "bold"),
        )
        self.lbl_running.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))

        q_frame = ttk.LabelFrame(mid_frame, text="Ready Queue", padding=4)
        q_frame.grid(row=1, column=0, columnspan=2, sticky="ew")
        q_frame.columnconfigure(0, weight=1)

        self.queue_listbox = tk.Listbox(q_frame, height=4)
        self.queue_listbox.grid(row=0, column=0, sticky="ew")

        # --- Live Gantt ---
        gantt_frame = ttk.LabelFrame(self, text="Live Gantt", padding=4)
        gantt_frame.grid(row=3, column=0, sticky="nsew", padx=6, pady=4)
        gantt_frame.columnconfigure(0, weight=1)
        gantt_frame.rowconfigure(0, weight=1)

        self.gantt = GanttView(gantt_frame)
        self.gantt.grid(row=0, column=0, sticky="nsew")

        # --- Control buttons ---
        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=4, column=0, sticky="e", padx=6, pady=(2, 6))

        self.btn_pause = ttk.Button(btn_frame, text="⏸ Pause", command=self._on_pause)
        self.btn_pause.pack(side="left", padx=4)

        self.btn_stop = ttk.Button(btn_frame, text="⏹ Stop", command=self._on_stop)
        self.btn_stop.pack(side="left", padx=4)

        ttk.Button(btn_frame, text="📤 Export to CSV", command=self._on_export).pack(
            side="left", padx=4
        )

    def _toggle_worker_mode(self):
        for w in self._cmd_container.winfo_children():
            w.pack_forget()
        if self._is_worker_var.get():
            self._lbl_worker.pack(side="left", padx=(0, 4))
            self._spin_worker.pack(side="left")
        else:
            self._lbl_cmd.pack(side="left", padx=(0, 4))
            self.ent_cmd.pack(side="left")

    # ---------------------------------------------------------------- public
    def set_engine(self, engine):
        """Connect to a LiveEngine instance."""
        self._engine = engine
        self._paused = False
        self.btn_pause.config(text="⏸ Pause")

    def on_engine_update(self, state_dict: dict):
        """Thread-safe callback invoked by LiveEngine from its worker thread."""
        try:
            self.after(0, lambda s=state_dict: self.update_display(s))
        except tk.TclError:
            pass

    def stop_session(self):
        """Stop the live engine and clean up any running child processes."""
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        self._on_stop()

    def update_display(self, state_dict: dict):
        """Refresh queue, running job, and gantt from state dict."""
        if not state_dict:
            return
        err = state_dict.get("error")
        if err:
            messagebox.showerror("Live Mode Error", str(err), parent=self)

        running = state_dict.get("running_job")
        if running is None:
            running = state_dict.get("running")
        self._running_name = running or "None"
        self._elapsed_sec = float(state_dict.get("elapsed", 0.0))
        self.lbl_running.config(
            text=f"Running: {self._running_name} | Elapsed: {self._elapsed_sec:.1f}s"
        )

        self.queue_listbox.delete(0, "end")
        for job_name in state_dict.get("ready_queue", []):
            self.queue_listbox.insert("end", job_name)

        timeline = state_dict.get("timeline")
        if timeline is not None:
            self._timeline = timeline
            self.gantt.render(timeline)

    def on_add_job(self):
        """Read fields and call engine.add_job()."""
        name = self.ent_name.get().strip()
        if not name:
            messagebox.showwarning("Invalid Job", "Job name cannot be empty.", parent=self)
            return

        is_worker = self._is_worker_var.get()
        if is_worker:
            try:
                sec = int(self._worker_sec_var.get())
                if sec <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Invalid Duration", "Worker duration must be > 0.", parent=self)
                return
            cmd_or_worker = sec
        else:
            cmd_or_worker = self.ent_cmd.get().strip()
            if not cmd_or_worker:
                messagebox.showwarning("Invalid Command", "Command cannot be empty.", parent=self)
                return

        try:
            est_burst = int(self.ent_burst.get().strip())
            if est_burst <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Invalid Burst", "Est. Burst must be a positive integer.", parent=self)
            return

        try:
            priority = int(self.ent_priority.get().strip())
            if priority < 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Invalid Priority", "Priority must be a non-negative integer.", parent=self)
            return

        if self._engine is not None:
            try:
                self._engine.add_job(name, cmd_or_worker, est_burst, priority, is_worker=is_worker)
            except TypeError:
                self._engine.add_job(name, cmd_or_worker, est_burst, priority)
            self._timeline = self._engine.get_timeline()
            if self._timeline:
                self.gantt.render(self._timeline)
        else:
            self.queue_listbox.insert("end", name)

    # ---------------------------------------------------------------- internal
    def _schedule_tick(self):
        if self._engine is not None and getattr(self._engine, "_running", False) and not self._paused:
            self._elapsed_sec += 0.5
            self.lbl_running.config(
                text=f"Running: {self._running_name} | Elapsed: {self._elapsed_sec:.1f}s"
            )
            tl = self._engine.get_timeline()
            if tl != self._timeline:
                self._timeline = tl
                self.gantt.render(tl)
        self._after_id = self.after(500, self._schedule_tick)

    def _on_pause(self):
        if self._engine is None:
            return
        if self._paused:
            self._engine.resume()
            self._paused = False
            self.btn_pause.config(text="⏸ Pause")
        else:
            self._engine.pause()
            self._paused = True
            self.btn_pause.config(text="▶ Resume")

    def _on_stop(self):
        if self._engine is not None:
            self._engine.stop()
        self._paused = False
        self._running_name = "None"
        self._elapsed_sec = 0.0
        self.lbl_running.config(text="Running: None | Elapsed: 0.0s")
        self.btn_pause.config(text="⏸ Pause")

    def _on_export(self):
        if self._engine is not None and hasattr(self._engine, "export_session"):
            path = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                title="Export Live Session",
            )
            if not path:
                return
            self._engine.export_session(path)
            return

        if not self._timeline:
            messagebox.showinfo("No Data", "No live timeline data to export yet.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Export Live Timeline",
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["pid", "start", "end"])
            writer.writerows(self._timeline)
