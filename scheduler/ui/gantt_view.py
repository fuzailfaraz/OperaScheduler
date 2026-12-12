"""
GanttView — matplotlib-based Gantt chart widget embedded in Tkinter.
"""
import tkinter as tk
from tkinter import ttk

try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    import matplotlib.patches as mpatches
    MPL_AVAILABLE = True
except ImportError:
    MPL_AVAILABLE = False

# Fixed color palette (cycling)
_PALETTE = [
    "#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f",
    "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac",
]

IDLE_COLOR = "#dddddd"


class GanttView(ttk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._pid_colors = {}
        self._color_cycle = list(_PALETTE)
        self._color_index = 0
        self._timeline = []
        self._step_tick = None
        self._tooltip_ann = None
        self.on_block_click = None   # callable(pid) set by parent

        if MPL_AVAILABLE:
            self._build_canvas()
        else:
            lbl = ttk.Label(self, text="matplotlib not installed — Gantt unavailable")
            lbl.pack(expand=True)

    # ------------------------------------------------------------------ build
    def _build_canvas(self):
        self.fig, self.ax = plt.subplots(figsize=(8, 2.2))
        self.fig.patch.set_facecolor("#f5f5f5")
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("motion_notify_event", self._on_hover)
        self.canvas.mpl_connect("button_press_event", self._on_click)
        self._show_placeholder()

    # ---------------------------------------------------------------- public
    def render(self, timeline, processes=None, step_tick=None):
        """
        Draw the Gantt chart.
        timeline: list of (pid, start, end) tuples
        """
        if not MPL_AVAILABLE:
            return
        self._timeline = timeline
        self._step_tick = step_tick
        self.ax.clear()

        if not timeline:
            self._show_placeholder()
            return

        # Map pid → color
        for pid, _, _ in timeline:
            if pid != "IDLE" and pid not in self._pid_colors:
                self._pid_colors[pid] = _PALETTE[self._color_index % len(_PALETTE)]
                self._color_index += 1

        bar_height = 0.5
        y_center = 0.5

        # Store blocks for click detection: list of (pid, start, end, rect)
        self._blocks = []

        for pid, start, end in timeline:
            color = IDLE_COLOR if pid == "IDLE" else self._pid_colors.get(pid, "#888888")
            rects = self.ax.broken_barh([(start, end - start)], (y_center - bar_height / 2, bar_height),
                                        facecolors=color, edgecolors="#555555", linewidth=0.5)
            # Label
            mid = (start + end) / 2
            label = "IDLE" if pid == "IDLE" else pid
            self.ax.text(mid, y_center, label, ha="center", va="center",
                         fontsize=8, fontweight="bold",
                         color="#888888" if pid == "IDLE" else "white")
            self._blocks.append((pid, start, end))

        # Axes styling
        all_start = min(s for _, s, _ in timeline)
        all_end = max(e for _, _, e in timeline)
        self.ax.set_xlim(all_start, all_end)
        self.ax.set_ylim(0, 1)
        self.ax.set_yticks([0.5])
        self.ax.set_yticklabels(["CPU"])
        self.ax.set_xlabel("Time", fontsize=9)
        self.ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        self.ax.tick_params(axis="x", labelsize=8)
        self.ax.set_facecolor("#fafafa")
        self.fig.tight_layout(pad=0.5)

        # Step tick vertical line
        if step_tick is not None:
            self.ax.axvline(x=step_tick, color="red", linestyle="--", linewidth=1.5, alpha=0.8)

        self.canvas.draw()

    def clear(self):
        """Show placeholder text."""
        if not MPL_AVAILABLE:
            return
        self._timeline = []
        self._step_tick = None
        self._pid_colors.clear()
        self._color_index = 0
        self._show_placeholder()

    def step_to(self, tick):
        """Re-render with vertical line at tick."""
        if self._timeline:
            self.render(self._timeline, step_tick=tick)

    def export_image(self, filepath: str):
        """Save the current Gantt chart figure as an image (e.g., PNG)."""
        if not MPL_AVAILABLE:
            return
        self.fig.savefig(filepath, dpi=150, bbox_inches="tight")

    # ---------------------------------------------------------------- internal
    def _show_placeholder(self):
        self.ax.clear()
        self.ax.text(0.5, 0.5, "Run the scheduler to see the Gantt chart",
                     ha="center", va="center", transform=self.ax.transAxes,
                     fontsize=10, color="#aaaaaa", style="italic")
        self.ax.set_axis_off()
        self.fig.tight_layout(pad=0.5)
        self.canvas.draw()

    def _on_hover(self, event):
        if not MPL_AVAILABLE or not hasattr(self, "_blocks"):
            return
        if event.inaxes != self.ax:
            return
        x = event.xdata
        if x is None:
            return
        for pid, start, end in self._blocks:
            if start <= x <= end:
                tip = f"{pid}  |  {start} → {end}"
                # Update or create annotation
                if self._tooltip_ann:
                    self._tooltip_ann.set_text(tip)
                    self._tooltip_ann.set_position((x, 0.85))
                    self._tooltip_ann.set_visible(True)
                else:
                    self._tooltip_ann = self.ax.annotate(
                        tip, xy=(x, 0.85), xycoords=("data", "axes fraction"),
                        fontsize=8, color="black",
                        bbox=dict(boxstyle="round,pad=0.3", fc="lightyellow", ec="gray", lw=0.8),
                    )
                self.canvas.draw_idle()
                return
        # Hide tooltip if not over any block
        if self._tooltip_ann:
            self._tooltip_ann.set_visible(False)
            self.canvas.draw_idle()

    def _on_click(self, event):
        if not MPL_AVAILABLE or not hasattr(self, "_blocks"):
            return
        if event.inaxes != self.ax or event.xdata is None:
            return
        x = event.xdata
        for pid, start, end in self._blocks:
            if start <= x <= end and pid != "IDLE":
                if callable(self.on_block_click):
                    self.on_block_click(pid)
                return


# Need to import ticker after matplotlib
try:
    import matplotlib.ticker
except ImportError:
    pass
