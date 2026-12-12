"""
Standard library HTTP server for the CPU Scheduling Simulator Web UI.
Includes REST API for simulation, comparison, samples, and Live Mode system/file activity scheduling.
"""
import copy
import csv
import json
import mimetypes
import os
import sys
import time
import urllib.parse
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler, ThreadingHTTPServer

# Ensure project root is in sys.path
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from scheduler.core.process import Process
from scheduler.core.sim_engine import run_simulation, run_all_algorithms
from scheduler.core.live_engine import LiveEngine
from scheduler.core.live_watcher import LiveActivityWatcher
from scheduler.io.loader import load_csv, validate_process_row, validate_all
from scheduler.io.settings import load_settings, save_settings


STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
SAMPLES_DIR = os.path.join(_PROJECT_ROOT, "samples")
WATCH_DIR = os.path.join(_PROJECT_ROOT, "live_watch_folder")

# Global Live Mode singletons
LIVE_ENGINE = None
LIVE_WATCHER = None


def get_or_create_live_engine(algorithm="FCFS", quantum=2, lower_is_higher=True):
    global LIVE_ENGINE, LIVE_WATCHER
    if LIVE_ENGINE is None:
        LIVE_ENGINE = LiveEngine(
            algorithm=algorithm,
            quantum=quantum,
            lower_is_higher=lower_is_higher,
            tick_length_ms=100,
        )
        LIVE_WATCHER = LiveActivityWatcher(
            watch_dir=WATCH_DIR,
            live_engine=LIVE_ENGINE,
            poll_interval_ms=250,
        )
    else:
        LIVE_ENGINE.algorithm = algorithm
        LIVE_ENGINE.quantum = max(1, int(quantum))
        LIVE_ENGINE.lower_is_higher = lower_is_higher
    return LIVE_ENGINE, LIVE_WATCHER


class SchedulerWebHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Print incoming requests so user can see live activity
        if "/api/live/state" not in self.path:  # don't spam poll requests
            print(f"  [HTTP] {self.command} {self.path}")

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, message, status=400):
        self._send_json({"error": str(message)}, status=status)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/samples":
            files = []
            if os.path.isdir(SAMPLES_DIR):
                files = [f for f in os.listdir(SAMPLES_DIR) if f.endswith(".csv")]
            self._send_json({"samples": files})
            return

        if path == "/api/sample":
            query = urllib.parse.parse_qs(parsed.query)
            name = query.get("name", ["basic.csv"])[0]
            filename = os.path.basename(name)
            filepath = os.path.join(SAMPLES_DIR, filename)
            if not os.path.isfile(filepath):
                self._send_error_json("Sample file not found", status=404)
                return
            rows, errors = load_csv(filepath)
            self._send_json({"filename": filename, "rows": rows, "errors": errors})
            return

        if path == "/api/settings":
            settings = load_settings(os.path.join(_PROJECT_ROOT, "config.json"))
            self._send_json(settings)
            return

        # ---------------------------------------------------------------------
        # Live Mode State
        # ---------------------------------------------------------------------
        if path == "/api/live/state":
            try:
                engine = LIVE_ENGINE
                watcher = LIVE_WATCHER
                if engine is None:
                    self._send_json({
                        "running": False,
                        "paused": False,
                        "elapsed": 0.0,
                        "algorithm": "FCFS",
                        "current_job": None,
                        "ready_queue": [],
                        "completed_jobs": [],
                        "timeline": [],
                        "events": [],
                        "watch_dir": WATCH_DIR,
                    })
                    return

                # Use non-blocking lock acquisition with timeout to prevent deadlock
                acquired = engine._lock.acquire(timeout=0.15)
                if not acquired:
                    # Lock held by scheduler loop — return stale-but-safe snapshot
                    self._send_json({
                        "running": True,
                        "paused": False,
                        "elapsed": round(max(0.0, time.monotonic() - engine._start_time) if engine._start_time else 0.0, 1),
                        "algorithm": engine.algorithm,
                        "quantum": engine.quantum,
                        "current_job": engine._current_job["name"] if engine._current_job else None,
                        "ready_queue": [],
                        "completed_jobs": [],
                        "timeline": [],
                        "events": [],
                        "watch_dir": WATCH_DIR,
                    })
                    return

                try:
                    now = time.monotonic()
                    elapsed = max(0.0, now - engine._start_time) if engine._start_time else 0.0
                    running_job = engine._current_job["name"] if engine._current_job else None
                    running_details = None
                    if engine._current_job:
                        cj = engine._current_job
                        running_details = {
                            "name": cj["name"],
                            "measured_burst": round(cj["measured_burst"], 2),
                            "est_burst": round(cj["est_burst"], 2),
                            "remaining_est": round(cj["remaining_est"], 2),
                        }
                    ready_queue = [
                        {"name": j["name"], "burst": round(j["est_burst"], 1), "priority": j["priority"]}
                        for j in engine.jobs if j["state"] == "READY"
                    ]
                    completed_jobs = [
                        {
                            "name": j["name"],
                            "arrival": round(j["arrival"], 1),
                            "burst": round(j["measured_burst"], 1),
                            "priority": j["priority"],
                        }
                        for j in engine.jobs if j["state"] == "FINISHED"
                    ]
                    timeline = list(engine.timeline)
                    is_running = engine._running
                    is_paused = engine._paused
                    algo = engine.algorithm
                    q = engine.quantum
                finally:
                    engine._lock.release()

                events = watcher.get_recent_events(limit=25) if watcher else []

                self._send_json({
                    "running": is_running,
                    "paused": is_paused,
                    "elapsed": round(elapsed, 1),
                    "algorithm": algo,
                    "quantum": q,
                    "current_job": running_job,
                    "current_job_details": running_details,
                    "ready_queue": ready_queue,
                    "completed_jobs": completed_jobs,
                    "timeline": timeline,
                    "events": events,
                    "watch_dir": WATCH_DIR,
                })
            except Exception as e:
                self._send_json({
                    "running": False,
                    "paused": False,
                    "elapsed": 0.0,
                    "algorithm": "FCFS",
                    "current_job": None,
                    "ready_queue": [],
                    "completed_jobs": [],
                    "timeline": [],
                    "events": [],
                    "watch_dir": WATCH_DIR,
                    "error": str(e),
                })
            return

        # Static files
        if path == "/" or path == "":
            rel_path = "index.html"
        else:
            rel_path = path.lstrip("/")

        file_path = os.path.join(STATIC_DIR, rel_path)
        file_path = os.path.abspath(file_path)

        if not file_path.startswith(STATIC_DIR) or not os.path.isfile(file_path):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")
            return

        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = "application/octet-stream"

        try:
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(str(e).encode("utf-8"))

    def do_POST(self):
        global LIVE_ENGINE, LIVE_WATCHER  # declared here so all branches may assign
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"

        try:
            data = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except Exception:
            self._send_error_json("Malformed JSON body")
            return

        if path == "/api/simulate":
            try:
                proc_dicts = data.get("processes", [])
                algorithm = data.get("algorithm", "FCFS")
                quantum = int(data.get("quantum", 2))
                lower_is_higher = bool(data.get("lower_is_higher", True))

                if not proc_dicts:
                    self._send_error_json("No processes provided")
                    return

                errors = validate_all(proc_dicts)
                for p in proc_dicts:
                    ok, msg = validate_process_row(p)
                    if not ok:
                        errors.append(msg)
                if errors:
                    self._send_json({"success": False, "errors": errors}, status=400)
                    return

                procs = [
                    Process(
                        pid=str(p["pid"]).strip(),
                        arrival=int(p["arrival"]),
                        burst=int(p["burst"]),
                        priority=int(p["priority"]),
                    )
                    for p in proc_dicts
                ]

                sim_res = run_simulation(
                    processes=procs,
                    algorithm=algorithm,
                    quantum=quantum,
                    lower_is_higher=lower_is_higher,
                )

                self._send_json({
                    "success": True,
                    "algorithm": algorithm,
                    "timeline": sim_res["timeline"],
                    "metrics": sim_res["metrics"],
                })
            except Exception as e:
                self._send_error_json(str(e), status=500)
            return

        if path == "/api/compare":
            try:
                proc_dicts = data.get("processes", [])
                quantum = int(data.get("quantum", 2))
                lower_is_higher = bool(data.get("lower_is_higher", True))

                if not proc_dicts:
                    self._send_error_json("No processes provided")
                    return

                procs = [
                    Process(
                        pid=str(p["pid"]).strip(),
                        arrival=int(p["arrival"]),
                        burst=int(p["burst"]),
                        priority=int(p["priority"]),
                    )
                    for p in proc_dicts
                ]

                all_res = run_all_algorithms(
                    processes=procs,
                    quantum=quantum,
                    lower_is_higher=lower_is_higher,
                )

                summary = []
                details = {}
                for algo, res in all_res.items():
                    if "metrics" in res:
                        m = res["metrics"]
                        summary.append({
                            "algorithm": algo,
                            "avg_tat": m["avg_tat"],
                            "avg_wt": m["avg_wt"],
                            "avg_rt": m["avg_rt"],
                            "cpu_utilization": m["cpu_utilization"],
                            "context_switches": m["context_switches"],
                        })
                        details[algo] = {
                            "timeline": res["timeline"],
                            "metrics": m,
                        }
                    else:
                        details[algo] = {"error": res.get("error", "Failed")}

                self._send_json({
                    "success": True,
                    "summary": summary,
                    "details": details,
                })
            except Exception as e:
                self._send_error_json(str(e), status=500)
            return

        # ---------------------------------------------------------------------
        # Live Mode Endpoints
        # ---------------------------------------------------------------------
        if path == "/api/live/start":
            algorithm = data.get("algorithm", "FCFS")
            quantum = int(data.get("quantum", 2))
            lower_is_higher = bool(data.get("lower_is_higher", True))

            engine, watcher = get_or_create_live_engine(algorithm, quantum, lower_is_higher)
            engine.start()
            watcher.start()

            self._send_json({
                "success": True,
                "status": "running",
                "algorithm": engine.algorithm,
                "watch_dir": WATCH_DIR,
            })
            return

        if path == "/api/live/pause":
            if LIVE_ENGINE:
                LIVE_ENGINE.pause()
            self._send_json({"success": True, "status": "paused"})
            return

        if path == "/api/live/resume":
            if LIVE_ENGINE:
                LIVE_ENGINE.resume()
            self._send_json({"success": True, "status": "running"})
            return

        if path == "/api/live/stop":
            if LIVE_WATCHER:
                LIVE_WATCHER.stop()
            if LIVE_ENGINE:
                LIVE_ENGINE.stop()
            LIVE_ENGINE = None
            LIVE_WATCHER = None
            self._send_json({"success": True, "status": "stopped"})
            return

        if path == "/api/live/trigger":
            if not LIVE_WATCHER:
                get_or_create_live_engine()
                LIVE_ENGINE.start()
                LIVE_WATCHER.start()

            action = data.get("action", "open")
            filename = data.get("filename", "")

            if action == "open":
                res = LIVE_WATCHER.trigger_file_open(filename or "sample_doc.txt")
            elif action == "move":
                res = LIVE_WATCHER.trigger_file_move(filename or "data_record.csv")
            elif action == "create":
                res = LIVE_WATCHER.trigger_file_create(filename)
            elif action == "os":
                res = LIVE_WATCHER.trigger_os_process(filename or "calc")
            else:
                res = {"error": f"Unknown trigger action: {action}"}

            print(f"  [TRIGGER] action={action} -> {res}")
            self._send_json(res)
            return

        if path == "/api/live/add_job":
            if not LIVE_ENGINE:
                get_or_create_live_engine()
                LIVE_ENGINE.start()

            name = data.get("name", "Job1")
            burst = float(data.get("burst", 3.0))
            priority = int(data.get("priority", 2))

            LIVE_ENGINE.add_job(
                name=name,
                command_or_worker=f"__worker__:{burst}",
                est_burst=burst,
                priority=priority,
                is_worker=True,
            )
            print(f"  [ADD_JOB] name={name} burst={burst}s prio={priority}")
            self._send_json({"success": True, "name": name})
            return

        if path == "/api/live/export_to_simulate":
            if not LIVE_ENGINE or not LIVE_ENGINE.jobs:
                self._send_json({"success": False, "error": "No jobs recorded in live session"})
                return

            with LIVE_ENGINE._lock:
                sim_rows = [
                    {
                        "pid": j["name"],
                        "arrival": max(0, int(round(j["arrival"]))),
                        "burst": max(1, int(round(j["measured_burst"] or j["est_burst"]))),
                        "priority": int(j["priority"]),
                    }
                    for j in LIVE_ENGINE.jobs
                ]

            self._send_json({"success": True, "processes": sim_rows})
            return

        self._send_error_json("Endpoint not found", status=404)


def run_server(port=5000, open_browser=True):
    server_address = ("127.0.0.1", port)
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer(server_address, SchedulerWebHandler)
    httpd.daemon_threads = True
    url = f"http://127.0.0.1:{port}"
    from scheduler.core.live_engine import PSUTIL_AVAILABLE
    print(f"\n=======================================================")
    print(f" CPU Scheduling Simulator Web UI running at:")
    print(f"   --> {url}")
    print(f" Live Watch Folder: {WATCH_DIR}")
    print(f" PSUTIL Available: {PSUTIL_AVAILABLE}")
    print(f" Press Ctrl+C in terminal to stop the server.")
    print(f"=======================================================\n")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping web server...")
        try:
            if LIVE_WATCHER:
                LIVE_WATCHER.stop()
            if LIVE_ENGINE:
                LIVE_ENGINE.stop()
            httpd.server_close()
        except Exception:
            pass
        print("Server stopped cleanly.")
        os._exit(0)


if __name__ == "__main__":
    run_server()
