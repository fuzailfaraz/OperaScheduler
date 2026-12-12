import json
import os

DEFAULT_SETTINGS = {
    "last_algorithm": "FCFS",
    "quantum": 2,
    "lower_is_higher": True,
    "tick_length_ms": 100,
    "theme": "light",
    "window_width": 1200,
    "window_height": 700,
}


def load_settings(path="config.json") -> dict:
    """Load settings from JSON file, falling back to defaults for missing keys."""
    settings = dict(DEFAULT_SETTINGS)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            settings.update(loaded)
        except (json.JSONDecodeError, IOError):
            pass  # Use defaults silently
    return settings


def save_settings(settings: dict, path="config.json") -> None:
    """Save settings dict to JSON file."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    except IOError as e:
        print(f"Warning: Could not save settings: {e}")
