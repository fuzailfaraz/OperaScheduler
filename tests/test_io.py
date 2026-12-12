import json
from pathlib import Path
import pytest

from scheduler.io.loader import (
    load_csv,
    save_csv,
    validate_process_row,
    validate_all,
)
from scheduler.io.settings import (
    DEFAULT_SETTINGS,
    load_settings,
    save_settings,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLES_DIR = PROJECT_ROOT / "samples"


class TestSampleCSVs:
    def test_load_basic_csv(self):
        rows, errors = load_csv(str(SAMPLES_DIR / "basic.csv"))
        assert errors == []
        assert rows == [
            {"pid": "P1", "arrival": 0, "burst": 5, "priority": 2},
            {"pid": "P2", "arrival": 1, "burst": 3, "priority": 1},
            {"pid": "P3", "arrival": 2, "burst": 1, "priority": 3},
        ]

    def test_load_idle_gap_csv(self):
        rows, errors = load_csv(str(SAMPLES_DIR / "idle_gap.csv"))
        assert errors == []
        assert len(rows) == 3
        assert rows[0]["arrival"] == 3

    def test_load_ties_csv(self):
        rows, errors = load_csv(str(SAMPLES_DIR / "ties.csv"))
        assert errors == []
        assert len(rows) == 3
        assert all(r["arrival"] == 0 and r["burst"] == 3 for r in rows)


class TestValidationErrors:
    def test_negative_arrival(self):
        ok, msg = validate_process_row({"pid": "P1", "arrival": -1, "burst": 3, "priority": 1})
        assert not ok
        assert "Arrival" in msg

    def test_zero_and_negative_burst(self):
        ok0, msg0 = validate_process_row({"pid": "P1", "arrival": 0, "burst": 0, "priority": 1})
        assert not ok0
        assert "Burst" in msg0

        ok_neg, msg_neg = validate_process_row({"pid": "P1", "arrival": 0, "burst": -2, "priority": 1})
        assert not ok_neg
        assert "Burst" in msg_neg

    def test_non_integer_priority(self):
        ok, msg = validate_process_row({"pid": "P1", "arrival": 0, "burst": 3, "priority": "high"})
        assert not ok
        assert "Priority" in msg

    def test_duplicate_pids(self):
        procs = [
            {"pid": "P1", "arrival": 0, "burst": 2, "priority": 1},
            {"pid": "P2", "arrival": 1, "burst": 3, "priority": 2},
            {"pid": "P1", "arrival": 2, "burst": 1, "priority": 3},
        ]
        errors = validate_all(procs)
        assert len(errors) == 1
        assert "P1" in errors[0]

    def test_malformed_csv_missing_burst(self, tmp_path):
        csv_file = tmp_path / "missing_burst.csv"
        csv_file.write_text("PID,Arrival,Burst,Priority\nP1,0,,1\nP2,1,4,2\n", encoding="utf-8")
        rows, errors = load_csv(str(csv_file))
        assert len(rows) == 1
        assert rows[0]["pid"] == "P2"
        assert len(errors) == 1
        assert "burst" in errors[0].lower()

    def test_malformed_csv_missing_columns(self, tmp_path):
        csv_file = tmp_path / "missing_cols.csv"
        csv_file.write_text("PID,Arrival\nP1,0\n", encoding="utf-8")
        rows, errors = load_csv(str(csv_file))
        assert rows == []
        assert len(errors) == 1
        assert "missing required columns" in errors[0].lower()

    def test_load_csv_file_not_found(self, tmp_path):
        rows, errors = load_csv(str(tmp_path / "does_not_exist.csv"))
        assert rows == []
        assert len(errors) == 1
        assert "not found" in errors[0].lower()


class TestCSVRoundtrip:
    def test_save_and_load_roundtrip(self, tmp_path):
        original = [
            {"pid": "P1", "arrival": 0, "burst": 5, "priority": 2},
            {"pid": "P2", "arrival": 2, "burst": 4, "priority": 1},
        ]
        out_path = tmp_path / "nested" / "roundtrip.csv"
        save_csv(original, str(out_path))
        loaded, errors = load_csv(str(out_path))
        assert errors == []
        assert loaded == original


class TestSettings:
    def test_load_project_config_json(self):
        cfg_path = PROJECT_ROOT / "config.json"
        settings = load_settings(str(cfg_path))
        assert settings["last_algorithm"] == "FCFS"
        assert settings["quantum"] == 2
        assert settings["lower_is_higher"] is True

    def test_fallback_defaults_when_missing(self, tmp_path):
        settings = load_settings(str(tmp_path / "missing_config.json"))
        assert settings == DEFAULT_SETTINGS

    def test_fallback_defaults_when_corrupt_json(self, tmp_path):
        bad = tmp_path / "bad.json"
        bad.write_text("{not valid json", encoding="utf-8")
        settings = load_settings(str(bad))
        assert settings == DEFAULT_SETTINGS

    def test_save_and_load_settings_roundtrip_with_partial_override(self, tmp_path):
        cfg = tmp_path / "custom_config.json"
        save_settings({"quantum": 5, "theme": "dark"}, str(cfg))
        loaded = load_settings(str(cfg))
        assert loaded["quantum"] == 5
        assert loaded["theme"] == "dark"
        # Missing keys fall back to DEFAULT_SETTINGS
        assert loaded["last_algorithm"] == DEFAULT_SETTINGS["last_algorithm"]
        assert loaded["window_width"] == DEFAULT_SETTINGS["window_width"]
