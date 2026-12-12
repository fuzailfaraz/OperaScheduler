"""
Tests for the CPU Scheduling Simulator Web Server endpoints.
"""
import json
import pytest
from scheduler.web.server import SchedulerWebHandler


class DummyRFile:
    def __init__(self, data: bytes):
        self._data = data
        self._pos = 0

    def read(self, n: int = -1):
        if n == -1 or n >= len(self._data) - self._pos:
            res = self._data[self._pos:]
            self._pos = len(self._data)
            return res
        res = self._data[self._pos:self._pos + n]
        self._pos += n
        return res


class DummyWFile:
    def __init__(self):
        self.data = bytearray()

    def write(self, b: bytes):
        self.data.extend(b)


class DummyHandler(SchedulerWebHandler):
    """Subclass without socket init for pure logic testing."""
    def __init__(self, method: str, path: str, body: dict = None):
        self.command = method
        self.path = path
        self.headers = {}
        raw_body = json.dumps(body).encode("utf-8") if body else b""
        self.headers["Content-Length"] = str(len(raw_body))
        self.rfile = DummyRFile(raw_body)
        self.wfile = DummyWFile()
        self.response_status = None
        self.response_headers = {}

    def send_response(self, code, message=None):
        self.response_status = code

    def send_header(self, keyword, value):
        self.response_headers[keyword] = value

    def end_headers(self):
        pass


def test_web_static_index():
    handler = DummyHandler("GET", "/")
    handler.do_GET()
    assert handler.response_status == 200
    assert b"CPU Scheduling Simulator" in handler.wfile.data


def test_web_static_css():
    handler = DummyHandler("GET", "/style.css")
    handler.do_GET()
    assert handler.response_status == 200
    assert b"--primary" in handler.wfile.data


def test_web_api_sample():
    handler = DummyHandler("GET", "/api/sample?name=basic.csv")
    handler.do_GET()
    assert handler.response_status == 200
    res = json.loads(handler.wfile.data.decode("utf-8"))
    assert res["filename"] == "basic.csv"
    assert len(res["rows"]) == 3
    assert res["rows"][0]["pid"] == "P1"


def test_web_api_simulate():
    body = {
        "processes": [
            {"pid": "P1", "arrival": 0, "burst": 5, "priority": 2},
            {"pid": "P2", "arrival": 1, "burst": 3, "priority": 1},
            {"pid": "P3", "arrival": 2, "burst": 1, "priority": 3},
        ],
        "algorithm": "SRTF",
        "quantum": 2,
        "lower_is_higher": True,
    }
    handler = DummyHandler("POST", "/api/simulate", body)
    handler.do_POST()
    assert handler.response_status == 200
    res = json.loads(handler.wfile.data.decode("utf-8"))
    assert res["success"] is True
    assert res["metrics"]["avg_wt"] == pytest.approx(1.6667, abs=0.01)


def test_web_api_compare():
    body = {
        "processes": [
            {"pid": "P1", "arrival": 0, "burst": 5, "priority": 2},
            {"pid": "P2", "arrival": 1, "burst": 3, "priority": 1},
            {"pid": "P3", "arrival": 2, "burst": 1, "priority": 3},
        ],
        "quantum": 2,
        "lower_is_higher": True,
    }
    handler = DummyHandler("POST", "/api/compare", body)
    handler.do_POST()
    assert handler.response_status == 200
    res = json.loads(handler.wfile.data.decode("utf-8"))
    assert res["success"] is True
    assert len(res["summary"]) == 6


def test_web_api_live_state_and_trigger():
    handler = DummyHandler("GET", "/api/live/state")
    handler.do_GET()
    assert handler.response_status == 200
    res = json.loads(handler.wfile.data.decode("utf-8"))
    assert "running" in res
    assert "ready_queue" in res

    body = {"action": "move", "filename": "test_record.csv"}
    handler2 = DummyHandler("POST", "/api/live/trigger", body)
    handler2.do_POST()
    assert handler2.response_status == 200
    res2 = json.loads(handler2.wfile.data.decode("utf-8"))
    assert res2["action"] == "move"

