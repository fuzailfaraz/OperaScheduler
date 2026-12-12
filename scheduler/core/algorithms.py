import copy
from collections import deque


def _merge_ticks(tick_log):
    """Merge consecutive same-pid ticks into (pid, start, end) blocks."""
    if not tick_log:
        return []
    merged = []
    cur_pid, cur_start = tick_log[0]
    for i in range(1, len(tick_log)):
        pid, t = tick_log[i]
        if pid != cur_pid:
            merged.append((cur_pid, cur_start, t))
            cur_pid, cur_start = pid, t
    # close last block
    merged.append((cur_pid, cur_start, tick_log[-1][1] + 1))
    return merged


def fcfs(processes):
    """First Come First Served — non-preemptive."""
    procs = sorted(copy.deepcopy(processes), key=lambda p: (p.arrival, p.pid))
    timeline = []
    clock = 0
    for p in procs:
        if clock < p.arrival:
            timeline.append(("IDLE", clock, p.arrival))
            clock = p.arrival
        timeline.append((p.pid, clock, clock + p.burst))
        clock += p.burst
    return timeline


def sjf(processes):
    """Shortest Job First — non-preemptive."""
    procs = copy.deepcopy(processes)
    remaining = list(procs)
    timeline = []
    clock = 0
    done = []

    while remaining:
        available = [p for p in remaining if p.arrival <= clock]
        if not available:
            # Jump to next arrival
            next_arr = min(p.arrival for p in remaining)
            timeline.append(("IDLE", clock, next_arr))
            clock = next_arr
            available = [p for p in remaining if p.arrival <= clock]

        # Tie-break: (burst, arrival, pid)
        chosen = min(available, key=lambda p: (p.burst, p.arrival, p.pid))
        remaining.remove(chosen)
        if clock < chosen.arrival:
            timeline.append(("IDLE", clock, chosen.arrival))
            clock = chosen.arrival
        timeline.append((chosen.pid, clock, clock + chosen.burst))
        clock += chosen.burst

    return timeline


def srtf(processes):
    """Shortest Remaining Time First — preemptive, tick-by-tick."""
    procs = copy.deepcopy(processes)
    remaining = {p.pid: p for p in procs}
    all_procs = list(procs)
    max_time = sum(p.burst for p in all_procs) + max(p.arrival for p in all_procs) + 1

    tick_log = []  # list of (pid, tick_start)
    clock = 0

    while any(p.remaining > 0 for p in remaining.values()):
        available = [p for p in remaining.values() if p.arrival <= clock and p.remaining > 0]
        if not available:
            clock += 1
            tick_log.append(("IDLE", clock - 1))
            continue
        # Tie-break: (remaining, arrival, pid)
        chosen = min(available, key=lambda p: (p.remaining, p.arrival, p.pid))
        tick_log.append((chosen.pid, clock))
        chosen.remaining -= 1
        clock += 1

    return _merge_ticks(tick_log)


def priority_np(processes, lower_is_higher=True):
    """Priority scheduling — non-preemptive."""
    procs = copy.deepcopy(processes)
    remaining = list(procs)
    timeline = []
    clock = 0

    while remaining:
        available = [p for p in remaining if p.arrival <= clock]
        if not available:
            next_arr = min(p.arrival for p in remaining)
            timeline.append(("IDLE", clock, next_arr))
            clock = next_arr
            available = [p for p in remaining if p.arrival <= clock]

        # Tie-break: (priority_key, arrival, pid)
        if lower_is_higher:
            chosen = min(available, key=lambda p: (p.priority, p.arrival, p.pid))
        else:
            chosen = min(available, key=lambda p: (-p.priority, p.arrival, p.pid))

        remaining.remove(chosen)
        if clock < chosen.arrival:
            timeline.append(("IDLE", clock, chosen.arrival))
            clock = chosen.arrival
        timeline.append((chosen.pid, clock, clock + chosen.burst))
        clock += chosen.burst

    return timeline


def priority_p(processes, lower_is_higher=True):
    """Priority scheduling — preemptive, tick-by-tick."""
    procs = copy.deepcopy(processes)
    remaining = {p.pid: p for p in procs}

    tick_log = []
    clock = 0

    while any(p.remaining > 0 for p in remaining.values()):
        available = [p for p in remaining.values() if p.arrival <= clock and p.remaining > 0]
        if not available:
            tick_log.append(("IDLE", clock))
            clock += 1
            continue

        if lower_is_higher:
            chosen = min(available, key=lambda p: (p.priority, p.arrival, p.pid))
        else:
            chosen = min(available, key=lambda p: (-p.priority, p.arrival, p.pid))

        tick_log.append((chosen.pid, clock))
        chosen.remaining -= 1
        clock += 1

    return _merge_ticks(tick_log)


def round_robin(processes, quantum=2):
    """Round Robin — FIFO queue, new arrivals enter before preempted process."""
    procs = copy.deepcopy(processes)
    # Sort by arrival for initial ordering; tie-break by pid
    sorted_procs = sorted(procs, key=lambda p: (p.arrival, p.pid))
    remaining = {p.pid: p for p in sorted_procs}

    timeline = []
    clock = 0
    queue = deque()
    not_arrived = list(sorted_procs)
    enqueued = set()

    # Enqueue processes that arrive at time 0
    for p in list(not_arrived):
        if p.arrival <= clock:
            queue.append(p)
            enqueued.add(p.pid)
            not_arrived.remove(p)

    while queue or not_arrived:
        if not queue:
            # CPU is idle — jump to next arrival
            next_arr = not_arrived[0].arrival
            timeline.append(("IDLE", clock, next_arr))
            clock = next_arr
            # Enqueue all that have now arrived
            for p in list(not_arrived):
                if p.arrival <= clock and p.pid not in enqueued:
                    queue.append(p)
                    enqueued.add(p.pid)
                    not_arrived.remove(p)

        proc = queue.popleft()
        slice_len = min(quantum, proc.remaining)
        start = clock
        end = clock + slice_len
        timeline.append((proc.pid, start, end))
        proc.remaining -= slice_len
        clock = end

        # Enqueue newly arrived processes BEFORE re-adding preempted proc
        for p in list(not_arrived):
            if p.arrival <= clock and p.pid not in enqueued:
                queue.append(p)
                enqueued.add(p.pid)
                not_arrived.remove(p)

        # Re-add preempted process if still has remaining work
        if proc.remaining > 0:
            queue.append(proc)

    return timeline
