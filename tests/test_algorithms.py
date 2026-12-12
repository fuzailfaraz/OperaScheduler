import copy
from pathlib import Path
import pytest

from scheduler.core.process import Process, ProcessState
from scheduler.core.algorithms import (
    fcfs,
    sjf,
    srtf,
    priority_np,
    priority_p,
    round_robin,
)
from scheduler.core.sim_engine import run_simulation, run_all_algorithms
from scheduler.io.loader import load_csv


SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


def _basic_processes():
    return [
        Process(pid="P1", arrival=0, burst=5, priority=2),
        Process(pid="P2", arrival=1, burst=3, priority=1),
        Process(pid="P3", arrival=2, burst=1, priority=3),
    ]


class TestBasicMix:
    def test_fcfs(self):
        res = run_simulation(_basic_processes(), "FCFS")
        assert res["timeline"] == [("P1", 0, 5), ("P2", 5, 8), ("P3", 8, 9)]
        assert res["metrics"]["avg_wt"] == pytest.approx(3.3333, abs=0.01)
        assert res["metrics"]["cpu_utilization"] == 100.0
        assert res["metrics"]["context_switches"] == 2

    def test_sjf(self):
        res = run_simulation(_basic_processes(), "SJF")
        assert res["timeline"] == [("P1", 0, 5), ("P3", 5, 6), ("P2", 6, 9)]
        assert res["metrics"]["avg_wt"] == pytest.approx(2.6667, abs=0.01)

    def test_srtf(self):
        res = run_simulation(_basic_processes(), "SRTF")
        assert res["timeline"] == [
            ("P1", 0, 1),
            ("P2", 1, 2),
            ("P3", 2, 3),
            ("P2", 3, 5),
            ("P1", 5, 9),
        ]
        assert res["metrics"]["avg_wt"] == pytest.approx(1.6667, abs=0.01)
        assert res["metrics"]["context_switches"] == 4

    def test_priority_np_lower_is_higher_true(self):
        res = run_simulation(_basic_processes(), "Priority (NP)", lower_is_higher=True)
        assert res["timeline"] == [("P1", 0, 5), ("P2", 5, 8), ("P3", 8, 9)]
        assert res["metrics"]["avg_wt"] == pytest.approx(3.3333, abs=0.01)

    def test_priority_np_lower_is_higher_false(self):
        res = run_simulation(_basic_processes(), "Priority (NP)", lower_is_higher=False)
        assert res["timeline"] == [("P1", 0, 5), ("P3", 5, 6), ("P2", 6, 9)]
        assert res["metrics"]["avg_wt"] == pytest.approx(2.6667, abs=0.01)

    def test_priority_p_lower_is_higher_true(self):
        res = run_simulation(_basic_processes(), "Priority (P)", lower_is_higher=True)
        assert res["timeline"] == [
            ("P1", 0, 1),
            ("P2", 1, 4),
            ("P1", 4, 8),
            ("P3", 8, 9),
        ]
        assert res["metrics"]["avg_wt"] == pytest.approx(3.0, abs=0.01)

    def test_priority_p_lower_is_higher_false(self):
        res = run_simulation(_basic_processes(), "Priority (P)", lower_is_higher=False)
        assert res["timeline"] == [
            ("P1", 0, 2),
            ("P3", 2, 3),
            ("P1", 3, 6),
            ("P2", 6, 9),
        ]
        assert res["metrics"]["avg_wt"] == pytest.approx(2.0, abs=0.01)

    def test_round_robin_quantum_2(self):
        res = run_simulation(_basic_processes(), "Round Robin", quantum=2)
        assert res["timeline"] == [
            ("P1", 0, 2),
            ("P2", 2, 4),
            ("P3", 4, 5),
            ("P1", 5, 7),
            ("P2", 7, 8),
            ("P1", 8, 9),
        ]
        assert res["metrics"]["avg_wt"] == pytest.approx(3.3333, abs=0.01)

    def test_round_robin_quantum_4(self):
        res = run_simulation(_basic_processes(), "Round Robin", quantum=4)
        assert res["timeline"] == [
            ("P1", 0, 4),
            ("P2", 4, 7),
            ("P3", 7, 8),
            ("P1", 8, 9),
        ]
        assert res["metrics"]["avg_wt"] == pytest.approx(4.0, abs=0.01)

    def test_round_robin_quantum_gt_max_burst_behaves_like_fcfs(self):
        rr_res = run_simulation(_basic_processes(), "Round Robin", quantum=10)
        fcfs_res = run_simulation(_basic_processes(), "FCFS")
        assert rr_res["timeline"] == fcfs_res["timeline"]
        assert rr_res["metrics"]["avg_wt"] == fcfs_res["metrics"]["avg_wt"]
        assert rr_res["metrics"]["avg_tat"] == fcfs_res["metrics"]["avg_tat"]


class TestIdleGap:
    @pytest.mark.parametrize(
        "algo",
        ["FCFS", "SJF", "SRTF", "Priority (NP)", "Priority (P)", "Round Robin"],
    )
    def test_idle_gap_from_sample(self, algo):
        rows, errors = load_csv(str(SAMPLES_DIR / "idle_gap.csv"))
        assert errors == []
        procs = [Process(**r) for r in rows]
        res = run_simulation(procs, algo, quantum=2)
        assert res["timeline"][0] == ("IDLE", 0, 3)
        assert res["metrics"]["cpu_utilization"] < 100.0

    def test_mid_execution_idle_gap(self):
        procs = [
            Process(pid="P1", arrival=0, burst=2, priority=1),
            Process(pid="P2", arrival=5, burst=3, priority=1),
        ]
        for algo in ["FCFS", "SJF", "SRTF", "Priority (NP)", "Priority (P)", "Round Robin"]:
            res = run_simulation(procs, algo, quantum=2)
            assert ("IDLE", 2, 5) in res["timeline"]
            # Busy = 5, total = 8 -> 62.5%
            assert res["metrics"]["cpu_utilization"] == pytest.approx(62.5, abs=0.01)


class TestTieBreaking:
    def test_ties_sample_priority_and_pid(self):
        rows, errors = load_csv(str(SAMPLES_DIR / "ties.csv"))
        assert errors == []
        procs = [Process(**r) for r in rows]

        # P1(0,3,2), P2(0,3,2), P3(0,3,1)
        # Priority (NP) with lower_is_higher=True: P3 first (pri=1), then P1 before P2 (tie-break PID)
        res_prio = run_simulation(procs, "Priority (NP)", lower_is_higher=True)
        assert [b[0] for b in res_prio["timeline"]] == ["P3", "P1", "P2"]

        # FCFS / SJF: all equal arrival and burst -> P1, P2, P3 by PID
        res_sjf = run_simulation(procs, "SJF")
        assert [b[0] for b in res_sjf["timeline"]] == ["P1", "P2", "P3"]

    def test_tie_break_smaller_burst_then_earlier_arrival_then_pid(self):
        # At t=0: P0 runs 0..4. At t=4, P1(arr=1, burst=2), P2(arr=2, burst=2), P3(arr=1, burst=2) are all ready.
        # Same burst=2 -> earlier arrival (1 < 2) -> smaller PID (P1 < P3), then P2.
        procs = [
            Process(pid="P0", arrival=0, burst=4, priority=5),
            Process(pid="P3", arrival=1, burst=2, priority=2),
            Process(pid="P1", arrival=1, burst=2, priority=2),
            Process(pid="P2", arrival=2, burst=2, priority=1),
        ]
        res_sjf = run_simulation(procs, "SJF")
        assert [b[0] for b in res_sjf["timeline"]] == ["P0", "P1", "P3", "P2"]

        # Priority (NP) with same priority=2 for P1 and P3: P2 has priority=1 first, then P1, then P3
        res_prio = run_simulation(procs, "Priority (NP)", lower_is_higher=True)
        assert [b[0] for b in res_prio["timeline"]] == ["P0", "P2", "P1", "P3"]


class TestBoundaryAndEdgeCases:
    def test_arrival_exact_when_previous_finishes(self):
        procs = [
            Process(pid="P1", arrival=0, burst=3, priority=2),
            Process(pid="P2", arrival=3, burst=2, priority=1),
        ]
        for algo in ["FCFS", "SJF", "SRTF", "Priority (NP)", "Priority (P)", "Round Robin"]:
            res = run_simulation(procs, algo, quantum=2)
            assert all(pid != "IDLE" for pid, _, _ in res["timeline"])
            assert res["timeline"][0][0] == "P1"
            p2_blocks = [b for b in res["timeline"] if b[0] == "P2"]
            assert p2_blocks == [("P2", 3, 5)]

    @pytest.mark.parametrize(
        "algo",
        ["FCFS", "SJF", "SRTF", "Priority (NP)", "Priority (P)", "Round Robin"],
    )
    def test_single_process(self, algo):
        procs = [Process(pid="P1", arrival=0, burst=4, priority=1)]
        res = run_simulation(procs, algo, quantum=2)
        if algo == "Round Robin":
            assert res["timeline"] == [("P1", 0, 2), ("P1", 2, 4)]
        else:
            assert res["timeline"] == [("P1", 0, 4)]
        assert res["metrics"]["avg_wt"] == 0.0
        assert res["metrics"]["avg_tat"] == 4.0
        assert res["metrics"]["avg_rt"] == 0.0
        assert res["metrics"]["cpu_utilization"] == 100.0
        assert res["metrics"]["context_switches"] == 0

    def test_deep_copy_input_not_mutated(self):
        procs = _basic_processes()
        snapshot = copy.deepcopy(procs)

        for algo in ["FCFS", "SJF", "SRTF", "Priority (NP)", "Priority (P)", "Round Robin"]:
            run_simulation(procs, algo, quantum=2)

        for orig, snap in zip(procs, snapshot):
            assert orig.pid == snap.pid
            assert orig.arrival == snap.arrival
            assert orig.burst == snap.burst
            assert orig.priority == snap.priority
            assert orig.remaining == snap.remaining == orig.burst
            assert orig.state == ProcessState.WAITING
            assert orig.completion_time == 0
            assert orig.first_run_time == -1

    def test_unknown_algorithm_raises(self):
        with pytest.raises(ValueError, match="Unknown algorithm"):
            run_simulation(_basic_processes(), "INVALID_ALGO")

    def test_run_all_algorithms_returns_all_six(self):
        results = run_all_algorithms(_basic_processes(), quantum=2, lower_is_higher=True)
        expected_keys = {"FCFS", "SJF", "SRTF", "Priority (NP)", "Priority (P)", "Round Robin"}
        assert set(results.keys()) == expected_keys
        for algo, res in results.items():
            assert "error" not in res, f"{algo} failed: {res.get('error')}"
            assert "timeline" in res and "metrics" in res
