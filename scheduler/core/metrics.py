def compute_metrics(processes, timeline):
    """
    processes: list of Process objects with completion_time and first_run_time set
    timeline: list of (pid, start, end) tuples
    """
    if not timeline:
        return {"per_process": [], "avg_tat": 0, "avg_wt": 0, "avg_rt": 0,
                "cpu_utilization": 0, "context_switches": 0}

    busy_time = sum(end - start for pid, start, end in timeline if pid != "IDLE")
    all_start = min(start for _, start, _ in timeline)
    all_end = max(end for _, _, end in timeline)
    total_time = all_end - all_start
    cpu_util = (busy_time / total_time * 100) if total_time > 0 else 0

    # Context switches: count pid changes in real blocks (excluding IDLE)
    real_blocks = [pid for pid, _, _ in timeline if pid != "IDLE"]
    ctx_switches = sum(1 for i in range(1, len(real_blocks)) if real_blocks[i] != real_blocks[i-1])

    per_process = []
    for p in processes:
        if p.completion_time > 0:
            tat = p.completion_time - p.arrival
            wt = tat - p.burst
            rt = (p.first_run_time - p.arrival) if p.first_run_time >= 0 else 0
            per_process.append({
                "pid": p.pid,
                "completion": p.completion_time,
                "turnaround": tat,
                "waiting": wt,
                "response": rt,
            })

    n = len(per_process)
    avg_tat = sum(r["turnaround"] for r in per_process) / n if n > 0 else 0
    avg_wt = sum(r["waiting"] for r in per_process) / n if n > 0 else 0
    avg_rt = sum(r["response"] for r in per_process) / n if n > 0 else 0

    return {
        "per_process": per_process,
        "avg_tat": round(avg_tat, 4),
        "avg_wt": round(avg_wt, 4),
        "avg_rt": round(avg_rt, 4),
        "cpu_utilization": round(cpu_util, 2),
        "context_switches": ctx_switches,
    }
