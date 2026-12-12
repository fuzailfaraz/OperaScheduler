# OperaScheduler — CPU Scheduling Simulator

> **OS Lab PBL Project** · Visualize and compare six classic CPU scheduling algorithms in real time.

---

## 1. Project

**OperaScheduler** is an interactive CPU Scheduling Simulator built for the OS Lab Project-Based Learning (PBL) assignment. It lets you load a set of processes from a CSV file, choose a scheduling algorithm, and watch the Gantt chart animate tick-by-tick in Live Mode — or compute the full schedule instantly for analysis.

---

## 2. Install

**Prerequisites:** Python 3.10+

```bash
pip install -r requirements.txt
```

Then launch the simulator:

```bash
python scheduler/main.py
```

---

## 3. Run

### Quick Start

You can run OperaScheduler in three ways:

#### Option A: Modern Web UI (Runs in any browser, 0 extra dependencies)
```bash
python web_app.py
```
This starts the local web dashboard and opens it in your default browser at `http://127.0.0.1:5000`.

#### Option B: Desktop GUI (Tkinter + Matplotlib)
```bash
python main.py
```
*or* `python scheduler/main.py`

#### Option C: Text CLI
```bash
python -m scheduler.cli samples/basic.csv --algo SRTF
python -m scheduler.cli samples/basic.csv --all

### Live Mode

Toggle **Live Mode** in the toolbar to watch the CPU execute process-by-process with a configurable tick delay (`tick_length_ms` in `config.json`).

---

## 4. CSV Format

Processes are defined in a plain CSV file with **four required columns**:

| Column   | Type    | Description                        |
|----------|---------|------------------------------------|
| PID      | string  | Unique process identifier          |
| Arrival  | integer | Time the process enters the queue  |
| Burst    | integer | Total CPU time required (≥ 1)      |
| Priority | integer | Scheduling priority                |

**Example (`samples/basic.csv`):**

```csv
PID,Arrival,Burst,Priority
P1,0,5,2
P2,1,3,1
P3,2,1,3
```

> [!NOTE]
> Column names are case-insensitive. Extra whitespace is stripped automatically.

---

## 5. Priority Convention

The **lower_is_higher** toggle (in `config.json` or the Settings panel) controls how the Priority column is interpreted:

| Setting              | Meaning                                      |
|----------------------|----------------------------------------------|
| `lower_is_higher: true`  | Priority **1** is the highest (most urgent). This is the default and matches most textbook conventions. |
| `lower_is_higher: false` | Priority **1** is the lowest; a higher number means more urgent. |

Switch this in the Settings panel or by editing `config.json` before loading a file.

---

## 6. Algorithms

| # | Name | Type | Description |
|---|------|------|-------------|
| 1 | **FCFS** | Non-preemptive | First-Come, First-Served — processes run in arrival order. |
| 2 | **SJF** | Non-preemptive | Shortest Job First — ties broken by arrival time, then PID. |
| 3 | **SRTF** | Preemptive | Shortest Remaining Time First — preempts the running process if a shorter job arrives. |
| 4 | **Priority (NP)** | Non-preemptive | Highest priority process runs to completion; ties broken by arrival, then PID. |
| 5 | **Priority (P)** | Preemptive | Preempts if a higher-priority process arrives mid-burst. |
| 6 | **Round Robin** | Preemptive | Each process gets a time quantum; configure quantum in Settings or `config.json`. |

---

## 7. Keyboard Shortcuts

| Shortcut       | Action                                 |
|----------------|----------------------------------------|
| **Ctrl+R**     | Run simulation with current settings  |
| **Ctrl+Z**     | Undo last process table edit          |
| **Tab**        | Move to next cell in process table    |
| **Enter**      | Confirm cell edit / move to next row  |
| **Ctrl+O**     | Open CSV file                         |
| **Ctrl+S**     | Save current process table to CSV     |

---

## 8. Live Mode

Live Mode animates the schedule execution in real time. Each tick advances the Gantt chart by one time unit, with a delay controlled by `tick_length_ms` (default: 100 ms).

- **Start/Pause** with the Live Mode button in the toolbar.
- **Speed** can be adjusted via the slider or by editing `tick_length_ms` in `config.json`.
- Useful for classroom demonstrations and step-through debugging.

---

## 9. Architecture

```
OperaScheduler/
├── scheduler/
│   ├── __init__.py
│   ├── main.py                 # Entry point; launches the GUI
│   ├── core/
│   │   ├── __init__.py
│   │   ├── process.py          # Process dataclass & state enum
│   │   ├── algorithms.py       # FCFS, SJF, SRTF, Priority NP/P, RR
│   │   ├── metrics.py          # TAT, WT, RT, CPU utilization, context switches
│   │   ├── sim_engine.py       # Orchestrates one full simulation run
│   │   └── live_engine.py      # Tick-by-tick live simulation generator
│   └── io/
│       ├── __init__.py
│       ├── loader.py           # CSV load/save + row & cross-row validation
│       └── settings.py         # config.json load/save with defaults
├── samples/
│   ├── basic.csv               # Simple 3-process example
│   ├── idle_gap.csv            # Demonstrates CPU idle gaps
│   └── ties.csv                # Processes with equal priority/burst for tie-breaking
├── config.json                 # Persistent user settings
├── requirements.txt
└── README.md
```

> [!TIP]
> Run `pytest` from the project root to execute the test suite (once tests are added under a `tests/` directory).
