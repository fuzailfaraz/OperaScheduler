import csv
import logging
import os
import shlex
import subprocess
import sys
import threading
import time
from collections import deque

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    logging.warning("psutil not available. Live mode will not work.")


class LiveEngine:
    """Real-clock scheduling engine for Live mode using OS process suspend/resume."""

    def __init__(
        self,
        algorithm="FCFS",
        quantum=2,
        lower_is_higher=True,
        on_update_callback=None,
        tick_length_ms=100,
    ):
        self.algorithm = algorithm
        self.quantum = max(1, int(quantum))
        self.lower_is_higher = lower_is_higher
        self.on_update_callback = on_update_callback
        self.tick_length_ms = max(20, int(tick_length_ms))

        self.jobs = []
        self.timeline = []
        self._running = False
        self._paused = False
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread = None

        self._start_time = None
        self._last_tick_time = None
        self._current_job = None
        self._rr_queue = deque()
        self._seq_counter = 0
        self._last_error = None

    # ------------------------------------------------------------------ lifecycle
    def start(self):
        with self._lock:
            if self._running:
                return
            now = time.monotonic()
            if self._start_time is None:
                self._start_time = now
            self._last_tick_time = now
            self._running = True
            self._paused = False
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._scheduler_loop, daemon=True)
            self._thread.start()
        logging.info("LiveEngine started (%s)", self.algorithm)

    def pause(self):
        with self._lock:
            self._paused = True
            if self._current_job is not None:
                self._suspend_job(self._current_job)
        logging.info("LiveEngine paused")

    def resume(self):
        with self._lock:
            if not self._running:
                return
            self._paused = False
            self._last_tick_time = time.monotonic()
            if self._current_job is not None:
                self._resume_job(self._current_job)
        logging.info("LiveEngine resumed")

    def stop(self):
        with self._lock:
            self._running = False
            self._paused = False
            self._stop_event.set()
            jobs_to_kill = [j for j in self.jobs if j.get("state") != "FINISHED"]
            self._current_job = None
            self._rr_queue.clear()

        for job in jobs_to_kill:
            self._terminate_job(job)

        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
        self._notify()
        logging.info("LiveEngine stopped")

    # ------------------------------------------------------------------ job management
    def add_job(self, name, command_or_worker, est_burst, priority, is_worker=False):
        # Support "__worker__:N" convention from LivePanel as well as is_worker=True
        worker_dur = None
        if isinstance(command_or_worker, str) and command_or_worker.startswith("__worker__:"):
            is_worker = True
            try:
                worker_dur = float(command_or_worker.split(":", 1)[1])
            except ValueError:
                worker_dur = float(est_burst)
        elif is_worker:
            worker_dur = float(est_burst)

        if is_worker:
            dur = max(0.1, float(worker_dur))
            code = (
                f"import time; end = time.monotonic() + {dur};\n"
                f"while time.monotonic() < end: pass"
            )
            cmd_args = [sys.executable, "-c", code]
            cmd_display = f"worker({dur}s)"
        else:
            cmd_str = str(command_or_worker).strip()
            try:
                cmd_args = shlex.split(cmd_str, posix=(os.name != "nt"))
            except ValueError as e:
                self._emit_error(f"Invalid command syntax for '{name}': {e}")
                return False
            if not cmd_args:
                self._emit_error(f"Empty command for '{name}'.")
                return False
            cmd_display = cmd_args[0]

        try:
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            proc = subprocess.Popen(
                cmd_args,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
            )
        except FileNotFoundError:
            msg = f"Couldn't find '{cmd_display}'. Check the spelling or use a Worker task."
            logging.warning(msg)
            self._emit_error(msg)
            return False
        except Exception as e:
            msg = f"Failed to start '{name}': {e}"
            logging.warning(msg)
            self._emit_error(msg)
            return False

        ps_proc = None
        if PSUTIL_AVAILABLE:
            try:
                ps_proc = psutil.Process(proc.pid)
                ps_proc.suspend()
            except Exception:
                pass

        with self._lock:
            now = time.monotonic()
            if self._start_time is None:
                self._start_time = now
            arrival = max(0.0, now - self._start_time)
            self._seq_counter += 1
            job = {
                "name": name,
                "command": command_or_worker,
                "est_burst": float(est_burst),
                "remaining_est": float(est_burst),
                "priority": int(priority),
                "arrival": arrival,
                "measured_burst": 0.0,
                "proc": proc,
                "ps_proc": ps_proc,
                "state": "READY",
                "quantum_used": 0.0,
                "seq": self._seq_counter,
            }
            self.jobs.append(job)
            self._rr_queue.append(job)

        logging.info("LiveEngine: added job %s (pid=%s)", name, proc.pid)
        self._notify()
        return True

    def get_timeline(self):
        with self._lock:
            return list(self.timeline)

    def export_session(self, filepath: str) -> None:
        """Write recorded jobs (PID, Arrival, Burst, Priority) to CSV for Simulate mode."""
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with self._lock:
            rows = [
                {
                    "PID": j["name"],
                    "Arrival": max(0, int(round(j["arrival"]))),
                    "Burst": max(1, int(round(j["measured_burst"]))),
                    "Priority": int(j["priority"]),
                }
                for j in self.jobs
            ]
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["PID", "Arrival", "Burst", "Priority"])
            writer.writeheader()
            writer.writerows(rows)

    # ------------------------------------------------------------------ scheduler loop
    def _scheduler_loop(self):
        tick_sec = self.tick_length_ms / 1000.0
        while not self._stop_event.is_set():
            time.sleep(tick_sec)
            if self._stop_event.is_set():
                break

            job_to_terminate = None
            job_to_suspend = None
            job_to_resume = None

            with self._lock:
                if not self._running or self._paused:
                    self._last_tick_time = time.monotonic()
                    continue

                now = time.monotonic()
                dt = max(0.0, now - (self._last_tick_time or now))
                self._last_tick_time = now
                elapsed = max(0.0, now - (self._start_time or now))

                # 1. Account for dt on currently running job & check completion
                if self._current_job is not None:
                    cur = self._current_job
                    cur["measured_burst"] += dt
                    cur["remaining_est"] = max(0.0, cur["remaining_est"] - dt)
                    cur["quantum_used"] += dt
                    self._append_timeline(cur["name"], max(0.0, elapsed - dt), elapsed)

                    # Finished when burst has elapsed or process exited
                    if cur["remaining_est"] <= 0.05 or (cur.get("proc") and cur["proc"].poll() is not None):
                        cur["state"] = "FINISHED"
                        job_to_terminate = cur
                        self._current_job = None

                # 2. Select next job according to algorithm
                next_job = self._pick_next_job()

                # 3. Context switch if needed
                if next_job is not self._current_job:
                    if self._current_job is not None and self._current_job["state"] == "RUNNING":
                        job_to_suspend = self._current_job
                        self._current_job["state"] = "READY"
                        if self.algorithm == "Round Robin" and self._current_job not in self._rr_queue:
                            self._rr_queue.append(self._current_job)

                    self._current_job = next_job
                    if next_job is not None:
                        next_job["state"] = "RUNNING"
                        next_job["quantum_used"] = 0.0
                        job_to_resume = next_job

            # Perform process control OUTSIDE the lock to avoid blocking other threads
            if job_to_terminate is not None:
                self._terminate_job(job_to_terminate)
            if job_to_suspend is not None:
                self._suspend_job(job_to_suspend)
            if job_to_resume is not None:
                self._resume_job(job_to_resume)

            self._notify()

    def _pick_next_job(self):
        ready = [j for j in self.jobs if j["state"] == "READY"]
        cur = self._current_job
        algo = self.algorithm

        if algo in ("FCFS", "SJF", "Priority (NP)"):
            if cur is not None and cur["state"] == "RUNNING":
                return cur
            if not ready:
                return None
            if algo == "FCFS":
                return min(ready, key=lambda j: (j["arrival"], j["seq"]))
            if algo == "SJF":
                return min(ready, key=lambda j: (j["est_burst"], j["arrival"], j["seq"]))
            return min(ready, key=self._prio_key)

        if algo in ("SRTF", "Priority (P)"):
            candidates = list(ready)
            if cur is not None and cur["state"] == "RUNNING":
                candidates.append(cur)
            if not candidates:
                return None
            if algo == "SRTF":
                return min(candidates, key=lambda j: (j["remaining_est"], j["arrival"], j["seq"]))
            return min(candidates, key=self._prio_key)

        if algo == "Round Robin":
            if cur is not None and cur["state"] == "RUNNING":
                if cur["quantum_used"] < self.quantum:
                    return cur
                # Quantum expired: if others waiting, preempt; else keep running with reset quantum
                if any(j["state"] == "READY" for j in self._rr_queue):
                    pass
                else:
                    cur["quantum_used"] = 0.0
                    return cur

            while self._rr_queue:
                cand = self._rr_queue.popleft()
                if cand["state"] == "READY":
                    return cand
            return None

        # Fallback to FCFS
        if cur is not None and cur["state"] == "RUNNING":
            return cur
        return min(ready, key=lambda j: (j["arrival"], j["seq"])) if ready else None

    def _prio_key(self, job):
        p = job["priority"] if self.lower_is_higher else -job["priority"]
        return (p, job["arrival"], job["seq"])

    def _append_timeline(self, pid: str, start: float, end: float):
        start_r = round(start, 2)
        end_r = round(end, 2)
        if end_r <= start_r:
            return
        if self.timeline and self.timeline[-1][0] == pid:
            prev_pid, prev_start, _ = self.timeline[-1]
            self.timeline[-1] = (prev_pid, prev_start, end_r)
        else:
            self.timeline.append((pid, start_r, end_r))

    # ------------------------------------------------------------------ process helpers
    @staticmethod
    def _suspend_job(job):
        ps_proc = job.get("ps_proc")
        if ps_proc is not None:
            try:
                ps_proc.suspend()
            except Exception:
                pass

    @staticmethod
    def _resume_job(job):
        ps_proc = job.get("ps_proc")
        if ps_proc is not None:
            try:
                ps_proc.resume()
            except Exception:
                pass

    @staticmethod
    def _terminate_job(job):
        ps_proc = job.get("ps_proc")
        if ps_proc is not None:
            try:
                # Must resume on Windows before kill works on suspended process
                ps_proc.resume()
            except Exception:
                pass
            try:
                for child in ps_proc.children(recursive=True):
                    try:
                        child.kill()
                    except Exception:
                        pass
                ps_proc.kill()
            except Exception:
                pass
        proc = job.get("proc")
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        if job.get("state") != "FINISHED":
            job["state"] = "FINISHED"

    # ------------------------------------------------------------------ callbacks
    def _emit_error(self, message: str):
        with self._lock:
            self._last_error = message
        self._notify()

    def _notify(self):
        if self.on_update_callback is None:
            return
        with self._lock:
            now = time.monotonic()
            elapsed = max(0.0, now - self._start_time) if self._start_time else 0.0
            running_name = self._current_job["name"] if self._current_job else "None"
            state_dict = {
                "ready_queue": [j["name"] for j in self.jobs if j["state"] == "READY"],
                "running": running_name,
                "running_job": running_name,
                "elapsed": round(elapsed, 2),
                "timeline": list(self.timeline),
                "error": self._last_error,
            }
            self._last_error = None
        try:
            self.on_update_callback(state_dict)
        except Exception as e:
            logging.debug("on_update_callback error: %s", e)
