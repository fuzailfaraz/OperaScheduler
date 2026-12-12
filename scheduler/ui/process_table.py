"""
ProcessTable — editable ttk.Treeview for process data entry.
Columns: PID, Arrival, Burst, Priority
"""
import tkinter as tk
from tkinter import ttk


class ProcessTable(ttk.Frame):
    COLUMNS = ("pid", "arrival", "burst", "priority")
    COL_HEADERS = {"pid": "PID", "arrival": "Arrival", "burst": "Burst", "priority": "Priority"}
    COL_WIDTHS = {"pid": 70, "arrival": 70, "burst": 70, "priority": 70}

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._next_pid_num = 1
        self._undo_stack = []          # list of (index, row_dict)
        self._entry_widget = None      # inline editor widget
        self._entry_col = None
        self._entry_item = None
        self._error_rows = {}          # iid -> error message
        self._build()

    # ------------------------------------------------------------------ build
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            self, columns=self.COLUMNS, show="headings", selectmode="browse"
        )
        for col in self.COLUMNS:
            self.tree.heading(col, text=self.COL_HEADERS[col])
            self.tree.column(col, width=self.COL_WIDTHS[col], anchor="center", stretch=True)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        # Tags
        self.tree.tag_configure("error", foreground="red")
        self.tree.tag_configure("selected_row", background="#cce5ff")

        # Bindings
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<F2>", self._on_f2)
        self.tree.bind("<Delete>", lambda e: self.delete_selected())
        self.tree.bind("<Control-z>", lambda e: self.undo_last_delete())
        self.tree.bind("<Control-Z>", lambda e: self.undo_last_delete())

    # ---------------------------------------------------------------- public API
    def add_row(self):
        """Add a new empty row with auto PID."""
        pid = f"P{self._next_pid_num}"
        self._next_pid_num += 1
        iid = self.tree.insert("", "end", values=(pid, 0, 1, 1))
        self.tree.selection_set(iid)
        self.tree.see(iid)
        return iid

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        idx = self.tree.index(iid)
        row = dict(zip(self.COLUMNS, self.tree.item(iid, "values")))
        self._undo_stack.append((idx, row, iid))
        self.tree.delete(iid)
        self._error_rows.pop(iid, None)

    def duplicate_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        pid = f"P{self._next_pid_num}"
        self._next_pid_num += 1
        new_vals = (pid,) + tuple(vals[1:])
        iid = self.tree.insert("", "end", values=new_vals)
        self.tree.selection_set(iid)
        self.tree.see(iid)

    def get_processes(self):
        """Return list of dicts: pid, arrival, burst, priority."""
        result = []
        for iid in self.tree.get_children():
            vals = self.tree.item(iid, "values")
            result.append(dict(zip(self.COLUMNS, vals)))
        return result

    def set_processes(self, rows):
        """Populate the table from a list of dicts."""
        self.clear()
        for row in rows:
            vals = (
                row.get("pid", f"P{self._next_pid_num}"),
                row.get("arrival", 0),
                row.get("burst", 1),
                row.get("priority", 1),
            )
            self.tree.insert("", "end", values=vals)
        # Update next_pid_num
        self._recalc_next_pid()

    def highlight_row(self, pid):
        """Select and scroll to the row with the given PID."""
        for iid in self.tree.get_children():
            vals = self.tree.item(iid, "values")
            if vals[0] == pid:
                self.tree.selection_set(iid)
                self.tree.see(iid)
                return

    def clear(self):
        """Remove all rows."""
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self._error_rows.clear()
        self._next_pid_num = 1

    def undo_last_delete(self):
        """Restore last deleted row."""
        if not self._undo_stack:
            return
        idx, row, _old_iid = self._undo_stack.pop()
        vals = tuple(row[c] for c in self.COLUMNS)
        children = self.tree.get_children()
        # Insert at the original index if possible
        if idx <= len(children):
            iid = self.tree.insert("", idx, values=vals)
        else:
            iid = self.tree.insert("", "end", values=vals)
        self.tree.selection_set(iid)
        self.tree.see(iid)
        self._recalc_next_pid()

    # ---------------------------------------------------------------- internal
    def _recalc_next_pid(self):
        nums = []
        for iid in self.tree.get_children():
            pid = self.tree.item(iid, "values")[0]
            if isinstance(pid, str) and pid.startswith("P"):
                try:
                    nums.append(int(pid[1:]))
                except ValueError:
                    pass
        self._next_pid_num = (max(nums) + 1) if nums else 1

    def _col_index(self, col_id):
        return self.COLUMNS.index(col_id)

    def _get_col_at_x(self, x):
        """Return column id at the given canvas x coord."""
        col = self.tree.identify_column(x)
        if not col:
            return None
        col_num = int(col.lstrip("#")) - 1
        if 0 <= col_num < len(self.COLUMNS):
            return self.COLUMNS[col_num]
        return None

    def _on_double_click(self, event):
        region = self.tree.identify("region", event.x, event.y)
        if region != "cell":
            return
        iid = self.tree.identify_row(event.y)
        col = self._get_col_at_x(event.x)
        if iid and col:
            self._start_edit(iid, col)

    def _on_f2(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        # Edit first column by default
        self._start_edit(iid, self.COLUMNS[0])

    def _start_edit(self, iid, col):
        """Place a temporary Entry widget over the cell for inline editing."""
        self._cancel_edit()

        col_num = self.COLUMNS.index(col)
        x, y, w, h = self.tree.bbox(iid, column=f"#{col_num+1}")
        if not x:
            return

        current_val = self.tree.item(iid, "values")[col_num]

        entry = ttk.Entry(self.tree)
        entry.place(x=x, y=y, width=w, height=h)
        entry.insert(0, str(current_val))
        entry.select_range(0, "end")
        entry.focus_set()

        self._entry_widget = entry
        self._entry_col = col
        self._entry_item = iid

        entry.bind("<Return>", lambda e: self._commit_edit(iid, col, entry))
        entry.bind("<Escape>", lambda e: self._cancel_edit())
        entry.bind("<Tab>", lambda e: self._tab_to_next(iid, col, entry))
        entry.bind("<FocusOut>", lambda e: self._commit_edit(iid, col, entry))

    def _commit_edit(self, iid, col, entry):
        if self._entry_widget is None:
            return
        val = entry.get()
        self._cancel_edit(destroy=True)
        col_num = self.COLUMNS.index(col)
        vals = list(self.tree.item(iid, "values"))
        vals[col_num] = val
        self.tree.item(iid, values=tuple(vals))
        self._validate_row(iid)
        self._recalc_next_pid()

    def _cancel_edit(self, destroy=False):
        if self._entry_widget:
            if destroy:
                self._entry_widget.destroy()
            else:
                self._entry_widget.place_forget()
                self._entry_widget.destroy()
            self._entry_widget = None
            self._entry_col = None
            self._entry_item = None

    def _tab_to_next(self, iid, col, entry):
        self._commit_edit(iid, col, entry)
        col_num = self.COLUMNS.index(col)
        next_col_num = col_num + 1
        if next_col_num < len(self.COLUMNS):
            self._start_edit(iid, self.COLUMNS[next_col_num])
        else:
            # Move to next row or add row
            children = self.tree.get_children()
            idx = list(children).index(iid)
            if idx + 1 < len(children):
                self._start_edit(children[idx + 1], self.COLUMNS[0])
            else:
                new_iid = self.add_row()
                self._start_edit(new_iid, self.COLUMNS[0])
        return "break"

    def _validate_row(self, iid):
        """Validate row values; mark error tag if invalid."""
        vals = self.tree.item(iid, "values")
        errors = []
        # PID must be non-empty string
        if not str(vals[0]).strip():
            errors.append("PID cannot be empty")
        # arrival, burst, priority must be non-negative integers
        for i, name in enumerate(["arrival", "burst", "priority"], start=1):
            try:
                v = int(vals[i])
                if name == "burst" and v <= 0:
                    errors.append(f"{name} must be > 0")
                elif v < 0:
                    errors.append(f"{name} must be >= 0")
            except (ValueError, TypeError):
                errors.append(f"{name} must be integer")

        if errors:
            self._error_rows[iid] = "; ".join(errors)
            self.tree.item(iid, tags=("error",))
        else:
            self._error_rows.pop(iid, None)
            self.tree.item(iid, tags=())
