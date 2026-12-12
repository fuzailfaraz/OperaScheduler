"""
Text-based CLI for the CPU Scheduling Simulator.
Usage:
    python -m scheduler.cli samples/basic.csv --algo SRTF
    python -m scheduler.cli samples/basic.csv --all --quantum 2
"""
import argparse
import sys

from scheduler.core.process import Process
from scheduler.core.sim_engine import ALGORITHM_MAP, run_all_algorithms, run_simulation
from scheduler.io.loader import load_csv, validate_all

_ALIASES = {
    "fcfs": "FCFS",
    "sjf": "SJF",
    "srtf": "SRTF",
    "priority (np)": "Priority (NP)",
    "priority_np": "Priority (NP)",
    "pnp": "Priority (NP)",
    "priority (p)": "Priority (P)",
    "priority_p": "Priority (P)",
    "pp": "Priority (P)",
    "round robin": "Round Robin",
    "round_robin": "Round Robin",
    "rr": "Round Robin",
}


def _resolve_algo(name: str) -> str:
    if name in ALGORITHM_MAP:
        return name
    key = name.strip().lower()
    if key in _ALIASES:
        return _ALIASES[key]
    raise ValueError(
        f"Unknown algorithm '{name}'. Available: {', '.join(ALGORITHM_MAP.keys())}"
    )


def _print_gantt(timeline):
    if not timeline:
        print("Gantt Chart: (empty)")
        return
    blocks = []
    times = [str(timeline[0][1])]
    for pid, start, end in timeline:
        label = f" {pid} "
        width = max(len(label), (end - start) * 2)
        blocks.append(label.center(width))
        times.append(str(end).rjust(width))

    bar = "|" + "|".join(blocks) + "|"
    print("Gantt Chart:")
    print("  " + "-" * len(bar))
    print("  " + bar)
    print("  " + "-" * len(bar))
    time_line = times[0]
    for idx, t in enumerate(times[1:]):
        time_line += " " + t
    print("  " + time_line)


def _print_result(algo_name: str, result: dict):
    print(f"\n=== {algo_name} ===")
    if "error" in result:
        print(f"Error: {result['error']}")
        return

    _print_gantt(result["timeline"])

    metrics = result["metrics"]
    per_proc = metrics.get("per_process", [])
    print("\nPer-Process Metrics:")
    print(f"  {'PID':<8} {'CT':>6} {'TAT':>6} {'WT':>6} {'RT':>6}")
    print("  " + "-" * 34)
    for row in per_proc:
        print(
            f"  {row['pid']:<8} {row['completion']:>6} "
            f"{row['turnaround']:>6} {row['waiting']:>6} {row['response']:>6}"
        )

    print("\nAverages & Summary:")
    print(
        f"  Avg TAT: {metrics['avg_tat']:.4f} | "
        f"Avg WT: {metrics['avg_wt']:.4f} | "
        f"Avg RT: {metrics['avg_rt']:.4f}"
    )
    print(
        f"  CPU Utilization: {metrics['cpu_utilization']:.2f}% | "
        f"Context Switches: {metrics['context_switches']}"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m scheduler.cli",
        description="CPU Scheduling Simulator CLI",
    )
    parser.add_argument("csv_file", help="Path to CSV file (PID, Arrival, Burst, Priority)")
    parser.add_argument(
        "--algo",
        default="FCFS",
        help="Algorithm to run (FCFS, SJF, SRTF, 'Priority (NP)', 'Priority (P)', 'Round Robin')",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all 6 scheduling algorithms and compare",
    )
    parser.add_argument(
        "--quantum",
        type=int,
        default=2,
        help="Time quantum for Round Robin (default: 2)",
    )
    parser.add_argument(
        "--higher-is-higher",
        action="store_true",
        help="Treat larger priority numbers as higher priority (default: lower is higher)",
    )

    args = parser.parse_args(argv)
    rows, errors = load_csv(args.csv_file)
    for err in errors:
        print(f"Warning: {err}", file=sys.stderr)

    if not rows:
        print("Error: No valid processes loaded.", file=sys.stderr)
        return 1

    cross_errors = validate_all(rows)
    if cross_errors:
        for err in cross_errors:
            print(f"Error: {err}", file=sys.stderr)
        return 1

    processes = [
        Process(r["pid"], r["arrival"], r["burst"], r["priority"])
        for r in rows
    ]
    lower_is_higher = not args.higher_is_higher

    if args.all:
        results = run_all_algorithms(
            processes, quantum=args.quantum, lower_is_higher=lower_is_higher
        )
        for algo_name, res in results.items():
            _print_result(algo_name, res)
    else:
        try:
            algo = _resolve_algo(args.algo)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        res = run_simulation(
            processes, algo, quantum=args.quantum, lower_is_higher=lower_is_higher
        )
        _print_result(algo, res)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
