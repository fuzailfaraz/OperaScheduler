import csv
import os
from pathlib import Path


def validate_process_row(row: dict) -> tuple:
    """
    Validate a single process row dict with keys: pid, arrival, burst, priority.
    Returns (True, "") or (False, "user-friendly error message").
    """
    pid = str(row.get("pid", "")).strip()
    if not pid:
        return False, "PID cannot be empty."

    try:
        arrival = int(row.get("arrival", -1))
        if arrival < 0:
            return False, f"Arrival for {pid} must be >= 0 (got {row.get('arrival')})."
    except (ValueError, TypeError):
        return False, f"Arrival for {pid} must be a whole number."

    try:
        burst = int(row.get("burst", 0))
        if burst <= 0:
            return False, f"Burst must be at least 1. Fix {pid} to continue."
    except (ValueError, TypeError):
        return False, f"Burst for {pid} must be a whole number greater than 0."

    try:
        int(row.get("priority", ""))
    except (ValueError, TypeError):
        return False, f"Priority for {pid} must be a whole number."

    return True, ""


def load_csv(filepath: str) -> tuple:
    """
    Load processes from a CSV file.
    Returns (valid_rows: list[dict], errors: list[str]).
    Invalid rows are skipped but reported.
    """
    valid_rows = []
    errors = []

    try:
        with open(filepath, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            # Normalize headers to lowercase
            if reader.fieldnames is None:
                return [], ["CSV file appears to be empty."]

            normalized_fields = {h.strip().lower(): h for h in reader.fieldnames}
            required = {"pid", "arrival", "burst", "priority"}
            missing = required - set(normalized_fields.keys())
            if missing:
                return [], [f"CSV is missing required columns: {', '.join(missing)}. "
                            f"Expected: PID, Arrival, Burst, Priority."]

            for i, row in enumerate(reader, start=2):  # row 1 is header
                # Normalize keys
                norm_row = {k.strip().lower(): v.strip() if v else v
                            for k, v in row.items()}
                process_dict = {
                    "pid": norm_row.get("pid", ""),
                    "arrival": norm_row.get("arrival", ""),
                    "burst": norm_row.get("burst", ""),
                    "priority": norm_row.get("priority", ""),
                }
                # Check for missing burst specifically (common error)
                if not process_dict["burst"]:
                    errors.append(f"Row {i} is missing a burst time. Skipped.")
                    continue
                if not process_dict["arrival"] and process_dict["arrival"] != "0":
                    errors.append(f"Row {i} is missing an arrival time. Skipped.")
                    continue

                valid, err_msg = validate_process_row(process_dict)
                if valid:
                    valid_rows.append({
                        "pid": process_dict["pid"],
                        "arrival": int(process_dict["arrival"]),
                        "burst": int(process_dict["burst"]),
                        "priority": int(process_dict["priority"]),
                    })
                else:
                    errors.append(f"Row {i}: {err_msg} Skipped.")

    except FileNotFoundError:
        return [], [f"File not found: {filepath}"]
    except Exception as e:
        return [], [f"Could not read CSV: {e}"]

    return valid_rows, errors


def save_csv(processes: list, filepath: str) -> None:
    """Save a list of process dicts to CSV."""
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["PID", "Arrival", "Burst", "Priority"])
        writer.writeheader()
        for p in processes:
            writer.writerow({
                "PID": p.get("pid", p.get("PID", "")),
                "Arrival": p.get("arrival", p.get("Arrival", 0)),
                "Burst": p.get("burst", p.get("Burst", 1)),
                "Priority": p.get("priority", p.get("Priority", 1)),
            })


def validate_all(processes: list) -> list:
    """Check all processes for duplicate PIDs and other cross-row issues."""
    errors = []
    pids = [p.get("pid", p.get("PID", "")) for p in processes]
    seen = set()
    for pid in pids:
        if pid in seen:
            errors.append(f"P{pid} is used twice. Rename one." if not pid.startswith("P")
                          else f"{pid} is used twice. Rename one.")
        seen.add(pid)
    return errors
