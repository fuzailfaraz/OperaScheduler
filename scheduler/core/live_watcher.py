"""
Live Activity Watcher for CPU Scheduling Simulator.
Monitors file system operations (open, move, create, write) and OS processes,
injecting them as real jobs into the LiveEngine.
"""
import os
import shutil
import threading
import time
from datetime import datetime

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False


class LiveActivityWatcher:
    def __init__(self, watch_dir: str, live_engine, poll_interval_ms: int = 300):
        self.watch_dir = os.path.abspath(watch_dir)
        self.live_engine = live_engine
        self.poll_interval = max(0.1, poll_interval_ms / 1000.0)

        self._running = False
        self._thread = None
        self._lock = threading.Lock()
        self.events_log = []
        self._known_files = {}  # filename -> (mtime, size)
        self._known_pids = set()

        os.makedirs(self.watch_dir, exist_ok=True)
        self._init_snapshot()

    def _init_snapshot(self):
        """Record initial state so pre-existing files/processes aren't treated as new."""
        self._known_files.clear()
        try:
            for entry in os.scandir(self.watch_dir):
                if entry.is_file():
                    stat = entry.stat()
                    self._known_files[entry.name] = (stat.st_mtime, stat.st_size)
        except Exception:
            pass

        self._known_pids.clear()
        if PSUTIL_AVAILABLE:
            try:
                for p in psutil.process_iter(['pid']):
                    self._known_pids.add(p.info['pid'])
            except Exception:
                pass

    def start(self):
        with self._lock:
            if self._running:
                return
            self._running = True
            self._init_snapshot()
            self._thread = threading.Thread(target=self._watch_loop, daemon=True)
            self._thread.start()

    def stop(self):
        with self._lock:
            self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None

    def get_recent_events(self, limit: int = 20):
        with self._lock:
            return list(self.events_log[-limit:])

    def _log_event(self, event_type: str, details: str, job_name: str, burst: float, priority: int):
        evt = {
            "time": datetime.now().strftime("%H:%M:%S"),
            "type": event_type,
            "details": details,
            "job_name": job_name,
            "burst": burst,
            "priority": priority,
        }
        with self._lock:
            self.events_log.append(evt)
            if len(self.events_log) > 100:
                self.events_log.pop(0)

    def dispatch_file_job(self, event_type: str, filename: str, est_burst: float = 2.0, priority: int = 2):
        """Inject a file activity job into the live engine."""
        # Sanitize PID name: e.g. OP_data.csv -> OP_data
        base = os.path.splitext(os.path.basename(filename))[0][:6]
        prefix = "IO"
        if "OPEN" in event_type:
            prefix = "OP"
        elif "MOVE" in event_type:
            prefix = "MV"
        elif "CREATE" in event_type:
            prefix = "CR"
        elif "WRITE" in event_type:
            prefix = "WR"

        pid_name = f"{prefix}_{base}"
        est_burst = max(1.0, round(est_burst, 1))

        self._log_event(event_type, filename, pid_name, est_burst, priority)

        if self.live_engine:
            self.live_engine.add_job(
                name=pid_name,
                command_or_worker=f"__worker__:{est_burst}",
                est_burst=est_burst,
                priority=priority,
                is_worker=True,
            )

    # -------------------------------------------------------------------------
    # Manual Trigger Helpers (for direct button testing in browser)
    # -------------------------------------------------------------------------
    def trigger_file_open(self, filename: str = "sample_document.txt"):
        filepath = os.path.join(self.watch_dir, filename)
        if not os.path.exists(filepath):
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("Operating Systems Lab Live Process Scheduling File Activity.\n")
        try:
            stat = os.stat(filepath)
            with self._lock:
                self._known_files[os.path.basename(filepath)] = (stat.st_mtime, stat.st_size)
            with open(filepath, "r", encoding="utf-8") as f:
                _ = f.read()
        except Exception:
            pass
        self.dispatch_file_job("FILE_OPEN", filename, est_burst=2.5, priority=1)
        return {"success": True, "file": filename, "action": "open"}

    def trigger_file_move(self, filename: str = "archive_data.csv"):
        src = os.path.join(self.watch_dir, filename)
        if not os.path.exists(src):
            with open(src, "w", encoding="utf-8") as f:
                f.write("ID,Name,Value\n1,Alpha,100\n")
        
        dest_name = f"moved_{int(time.time()) % 1000}_{filename}"
        dest = os.path.join(self.watch_dir, dest_name)
        try:
            shutil.move(src, dest)
            stat = os.stat(dest)
            with self._lock:
                self._known_files.pop(filename, None)
                self._known_files[dest_name] = (stat.st_mtime, stat.st_size)
            self.dispatch_file_job("FILE_MOVE", f"{filename} -> {dest_name}", est_burst=3.0, priority=2)
            return {"success": True, "old": filename, "new": dest_name, "action": "move"}
        except Exception as e:
            self.dispatch_file_job("FILE_MOVE", filename, est_burst=3.0, priority=2)
            return {"success": True, "file": filename, "action": "move"}

    def trigger_file_create(self, filename: str = None):
        if not filename:
            filename = f"task_{int(time.time()) % 10000}.log"
        filepath = os.path.join(self.watch_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"Logged at {datetime.now().isoformat()}\n")
        try:
            stat = os.stat(filepath)
            with self._lock:
                self._known_files[filename] = (stat.st_mtime, stat.st_size)
        except Exception:
            pass
        self.dispatch_file_job("FILE_CREATE", filename, est_burst=2.0, priority=3)
        return {"success": True, "file": filename, "action": "create"}

    def trigger_os_process(self, proc_name: str = "calc"):
        """Launch a real OS process or worker task."""
        name_clean = os.path.basename(proc_name)[:6]
        pid_name = f"OS_{name_clean}"
        est_burst = 3.5
        self._log_event("OS_PROCESS", proc_name, pid_name, est_burst, 2)
        if self.live_engine:
            self.live_engine.add_job(
                name=pid_name,
                command_or_worker=f"__worker__:{est_burst}",
                est_burst=est_burst,
                priority=2,
                is_worker=True,
            )
        return {"success": True, "process": pid_name, "action": "os_spawn"}

    # -------------------------------------------------------------------------
    # Background Watch Loop
    # -------------------------------------------------------------------------
    def _watch_loop(self):
        while self._running:
            try:
                self._scan_filesystem()
            except Exception:
                pass
            time.sleep(self.poll_interval)

    def _scan_filesystem(self):
        if not os.path.isdir(self.watch_dir):
            return

        current_files = {}
        try:
            for entry in os.scandir(self.watch_dir):
                if entry.is_file():
                    # Filter out system and temp files
                    lower = entry.name.lower()
                    if lower in ("desktop.ini", "thumbs.db", ".ds_store", "readme.txt") or lower.startswith("~") or lower.endswith(".tmp"):
                        continue
                    stat = entry.stat()
                    current_files[entry.name] = (stat.st_mtime, stat.st_size)
        except Exception:
            return

        # Collect events to dispatch OUTSIDE the lock to avoid nested-lock deadlock
        # (dispatch_file_job calls engine.add_job which acquires engine._lock)
        events_to_dispatch = []

        with self._lock:
            # Check for newly created or modified files
            for fname, (mtime, size) in current_files.items():
                if fname not in self._known_files:
                    burst = max(1.5, min(6.0, round(size / 2048 + 2.0, 1)))
                    events_to_dispatch.append(("FILE_CREATE", fname, burst, 2))
                else:
                    old_mtime, old_size = self._known_files[fname]
                    if mtime > old_mtime + 0.1 or size != old_size:
                        burst = max(1.0, min(5.0, round(size / 4096 + 1.5, 1)))
                        events_to_dispatch.append(("FILE_WRITE", fname, burst, 1))

            # Check for deleted/moved out files
            for fname in list(self._known_files.keys()):
                if fname not in current_files:
                    events_to_dispatch.append(("FILE_MOVE", fname, 2.0, 3))

            self._known_files = current_files

        # Dispatch jobs outside the lock
        for event_type, fname, burst, priority in events_to_dispatch:
            self.dispatch_file_job(event_type, fname, est_burst=burst, priority=priority)

    def _scan_os_processes(self):
        if not PSUTIL_AVAILABLE:
            return

        current_pids = set()
        new_procs = []
        try:
            for p in psutil.process_iter(['pid', 'name']):
                pid = p.info['pid']
                current_pids.add(pid)
                if pid not in self._known_pids:
                    name = p.info['name'] or f"pid_{pid}"
                    # Filter out standard system background daemons to avoid flood
                    lower_name = name.lower()
                    if any(target in lower_name for target in [
                        "notepad", "calc", "word", "excel", "python", "code", "explorer", "cmd", "powershell"
                    ]):
                        new_procs.append((pid, name))
        except Exception:
            return

        self._known_pids = current_pids

        for pid, name in new_procs[:3]:  # rate-limit burst
            base = os.path.splitext(name)[0][:6]
            job_name = f"OS_{base}"
            self._log_event("OS_PROCESS", f"{name} (PID {pid})", job_name, 3.0, 2)
            if self.live_engine:
                self.live_engine.add_job(
                    name=job_name,
                    command_or_worker=f"__worker__:3.0",
                    est_burst=3.0,
                    priority=2,
                    is_worker=True,
                )
