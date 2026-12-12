import copy
from scheduler.core.algorithms import fcfs, sjf, srtf, priority_np, priority_p, round_robin
from scheduler.core.metrics import compute_metrics

ALGORITHM_MAP = {
    "FCFS": lambda procs, q, lih: fcfs(procs),
    "SJF": lambda procs, q, lih: sjf(procs),
    "SRTF": lambda procs, q, lih: srtf(procs),
    "Priority (NP)": lambda procs, q, lih: priority_np(procs, lih),
    "Priority (P)": lambda procs, q, lih: priority_p(procs, lih),
    "Round Robin": lambda procs, q, lih: round_robin(procs, q),
}


def run_simulation(processes, algorithm, quantum=2, lower_is_higher=True):
    if algorithm not in ALGORITHM_MAP:
        raise ValueError(f"Unknown algorithm: {algorithm}")

    # Deep copy so originals are unmodified
    procs_copy = copy.deepcopy(processes)

    # Run algorithm — returns timeline
    timeline = ALGORITHM_MAP[algorithm](procs_copy, quantum, lower_is_higher)

    # Reconstruct process completion times from timeline for metrics
    procs_for_metrics = copy.deepcopy(processes)
    for p in procs_for_metrics:
        for pid, start, end in timeline:
            if pid == p.pid:
                if p.first_run_time == -1:
                    p.first_run_time = start
                p.completion_time = end  # last block sets final completion time
        p.remaining = 0

    metrics = compute_metrics(procs_for_metrics, timeline)
    return {
        "timeline": timeline,
        "metrics": metrics,
        "processes": procs_for_metrics,
    }


def run_all_algorithms(processes, quantum=2, lower_is_higher=True):
    """Run all 6 algorithms and return dict of results for Compare All view."""
    results = {}
    for algo in ALGORITHM_MAP:
        try:
            results[algo] = run_simulation(copy.deepcopy(processes), algo, quantum, lower_is_higher)
        except Exception as e:
            results[algo] = {"error": str(e)}
    return results
