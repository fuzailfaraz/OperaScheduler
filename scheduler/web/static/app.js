/**
 * CPU Scheduling Simulator — Academic Lab Frontend & Real-Time Live Watcher
 */
document.addEventListener("DOMContentLoaded", () => {
  console.log("[Scheduler] DOM loaded, initializing CPU Scheduler UI...");
  // --- Simulate State ---
  let processes = [
    { pid: "P1", arrival: 0, burst: 5, priority: 2 },
    { pid: "P2", arrival: 1, burst: 3, priority: 1 },
    { pid: "P3", arrival: 2, burst: 1, priority: 3 },
  ];

  let currentAlgorithm = "FCFS";
  let currentQuantum = 2;
  let lowerIsHigher = true;

  let currentTimeline = [];
  let currentMetrics = null;
  let currentTick = 0;
  let maxTick = 0;
  let playInterval = null;

  // --- Live Mode State ---
  let isLiveMode = false;
  let livePollTimer = null;
  let liveIsRunning = false;
  let liveIsPaused = false;

  // High-contrast academic color palette
  const PID_COLORS = [
    "#2563eb", // Blue
    "#059669", // Emerald
    "#7c3aed", // Violet
    "#d97706", // Amber
    "#dc2626", // Crimson
    "#0891b2", // Cyan
    "#4f46e5", // Indigo
    "#be123c", // Rose
    "#0f766e", // Teal
  ];

  const pidColorMap = {};
  function getColorForPid(pid) {
    if (pid === "IDLE") return "#cbd5e1";
    if (!pidColorMap[pid]) {
      const idx = Object.keys(pidColorMap).length % PID_COLORS.length;
      pidColorMap[pid] = PID_COLORS[idx];
    }
    return pidColorMap[pid];
  }

  // --- DOM Elements: Navigation & Views ---
  const modeSimulateBtn = document.getElementById("modeSimulateBtn");
  const modeLiveBtn = document.getElementById("modeLiveBtn");
  const simulateGrid = document.getElementById("simulateGrid");
  const liveGrid = document.getElementById("liveGrid");

  // Simulate Mode Elements
  const tableBody = document.getElementById("processTableBody");
  const btnAddRow = document.getElementById("btnAddRow");
  const btnClearRows = document.getElementById("btnClearRows");
  const btnTryExample = document.getElementById("btnTryExample");
  const sampleSelect = document.getElementById("sampleSelect");
  const csvFileInput = document.getElementById("csvFileInput");
  const btnExportCSV = document.getElementById("btnExportCSV");

  const algoRadios = document.querySelectorAll('input[name="algoRadio"]');
  const algoOptions = document.querySelectorAll(".algo-option");
  const quantumContainer = document.getElementById("quantumContainer");
  const quantumInput = document.getElementById("quantumInput");
  const btnDecQuantum = document.getElementById("btnDecQuantum");
  const btnIncQuantum = document.getElementById("btnIncQuantum");
  const priorityConvention = document.getElementById("priorityConvention");

  const btnRun = document.getElementById("btnRun");
  const btnCompareAll = document.getElementById("btnCompareAll");

  const resultsAlgoTag = document.getElementById("resultsAlgoTag");
  const ganttContainer = document.getElementById("ganttContainer");
  const stepTickLabel = document.getElementById("stepTickLabel");
  const btnStepPrev = document.getElementById("btnStepPrev");
  const btnStepNext = document.getElementById("btnStepNext");
  const btnStepPlay = document.getElementById("btnStepPlay");
  const btnExportGantt = document.getElementById("btnExportGantt");

  const metricAvgWT = document.getElementById("metricAvgWT");
  const metricAvgTAT = document.getElementById("metricAvgTAT");
  const metricAvgRT = document.getElementById("metricAvgRT");
  const metricCPUUtil = document.getElementById("metricCPUUtil");
  const metricCtxSwitches = document.getElementById("metricCtxSwitches");
  const insightBanner = document.getElementById("insightBanner");
  const insightText = document.getElementById("insightText");
  const metricsTableBody = document.getElementById("metricsTableBody");

  // Live Mode Elements
  const liveDot = document.getElementById("liveDot");
  const liveStatusText = document.getElementById("liveStatusText");
  const liveClockDisplay = document.getElementById("liveClockDisplay");
  const liveAlgoSelect = document.getElementById("liveAlgoSelect");
  const btnStartLive = document.getElementById("btnStartLive");
  const btnPauseLive = document.getElementById("btnPauseLive");
  const btnStopLive = document.getElementById("btnStopLive");
  const btnExportToSim = document.getElementById("btnExportToSim");

  const watchDirDisplay = document.getElementById("watchDirDisplay");
  const btnTrigOpen = document.getElementById("btnTrigOpen");
  const btnTrigMove = document.getElementById("btnTrigMove");
  const btnTrigCreate = document.getElementById("btnTrigCreate");
  const btnTrigOS = document.getElementById("btnTrigOS");

  const liveJobName = document.getElementById("liveJobName");
  const liveJobBurst = document.getElementById("liveJobBurst");
  const liveJobPrio = document.getElementById("liveJobPrio");
  const btnAddLiveJob = document.getElementById("btnAddLiveJob");

  const liveEventFeed = document.getElementById("liveEventFeed");
  const liveRunningBadge = document.getElementById("liveRunningBadge");
  const liveRunningName = document.getElementById("liveRunningName");
  const liveCpuProgressBar = document.getElementById("liveCpuProgressBar");
  const liveCpuBurstText = document.getElementById("liveCpuBurstText");
  const liveQueueCount = document.getElementById("liveQueueCount");
  const liveReadyQueueList = document.getElementById("liveReadyQueueList");
  const liveCompletedList = document.getElementById("liveCompletedList");
  const liveGanttContainer = document.getElementById("liveGanttContainer");

  const liveMetricActiveCount = document.getElementById("liveMetricActiveCount");
  const liveMetricCompletedCount = document.getElementById("liveMetricCompletedCount");
  const liveMetricSwitches = document.getElementById("liveMetricSwitches");

  // Modals & Tooltips
  const alertBanner = document.getElementById("alertBanner");
  const alertMessage = document.getElementById("alertMessage");
  const btnCloseAlert = document.getElementById("btnCloseAlert");

  const compareModal = document.getElementById("compareModal");
  const btnCloseModal = document.getElementById("btnCloseModal");
  const compareTableBody = document.getElementById("compareTableBody");
  const barChartContainer = document.getElementById("barChartContainer");
  const compareInsight = document.getElementById("compareInsight");

  const helpModal = document.getElementById("helpModal");
  const btnHelp = document.getElementById("btnHelp");
  const btnCloseHelpModal = document.getElementById("btnCloseHelpModal");
  const tooltip = document.getElementById("floatingTooltip");

  // --- Alert System ---
  function showAlert(msg) {
    alertMessage.textContent = msg;
    alertBanner.classList.remove("hidden");
  }

  function hideAlert() {
    alertBanner.classList.add("hidden");
  }

  btnCloseAlert.addEventListener("click", hideAlert);

  // =========================================================================
  // Mode Switcher
  // =========================================================================
  modeSimulateBtn.addEventListener("click", () => {
    isLiveMode = false;
    modeSimulateBtn.classList.add("active");
    modeLiveBtn.classList.remove("active");
    simulateGrid.classList.remove("hidden");
    liveGrid.classList.add("hidden");
    stopLivePolling();
  });

  modeLiveBtn.addEventListener("click", () => {
    isLiveMode = true;
    modeLiveBtn.classList.add("active");
    modeSimulateBtn.classList.remove("active");
    simulateGrid.classList.add("hidden");
    liveGrid.classList.remove("hidden");
    startLivePolling();
  });

  // =========================================================================
  // SIMULATE MODE LOGIC
  // =========================================================================
  function renderProcessTable() {
    tableBody.innerHTML = "";
    processes.forEach((p, idx) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><input type="text" class="cell-pid" value="${p.pid}" data-idx="${idx}" data-field="pid" aria-label="PID"></td>
        <td><input type="number" class="cell-num" value="${p.arrival}" min="0" data-idx="${idx}" data-field="arrival" aria-label="Arrival"></td>
        <td><input type="number" class="cell-num" value="${p.burst}" min="1" data-idx="${idx}" data-field="burst" aria-label="Burst"></td>
        <td><input type="number" class="cell-num" value="${p.priority}" data-idx="${idx}" data-field="priority" aria-label="Priority"></td>
        <td><button class="btn-del-row" data-idx="${idx}" title="Delete row" aria-label="Delete row">&times;</button></td>
      `;
      tableBody.appendChild(tr);
    });
  }

  function getProcessesFromTable() {
    const rows = tableBody.querySelectorAll("tr");
    const procs = [];
    rows.forEach((row, i) => {
      const pidInput = row.querySelector('[data-field="pid"]');
      const arrInput = row.querySelector('[data-field="arrival"]');
      const burstInput = row.querySelector('[data-field="burst"]');
      const prioInput = row.querySelector('[data-field="priority"]');

      if (!pidInput) return;

      const pid = pidInput.value.trim();
      const arrival = parseInt(arrInput.value, 10);
      const burst = parseInt(burstInput.value, 10);
      const priority = parseInt(prioInput.value, 10);

      procs.push({
        pid: pid || `P${i + 1}`,
        arrival: isNaN(arrival) ? 0 : arrival,
        burst: isNaN(burst) ? 1 : burst,
        priority: isNaN(priority) ? 1 : priority,
      });
    });
    return procs;
  }

  tableBody.addEventListener("input", (e) => {
    const target = e.target;
    const idx = parseInt(target.getAttribute("data-idx"), 10);
    const field = target.getAttribute("data-field");
    if (!isNaN(idx) && field && processes[idx]) {
      if (field === "pid") processes[idx].pid = target.value;
      else processes[idx][field] = parseInt(target.value, 10) || 0;
    }
  });

  tableBody.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const target = e.target;
      const idx = parseInt(target.getAttribute("data-idx"), 10);
      if (idx === processes.length - 1 && target.getAttribute("data-field") === "priority") {
        e.preventDefault();
        addNewProcessRow();
      }
    }
  });

  tableBody.addEventListener("click", (e) => {
    if (e.target.classList.contains("btn-del-row")) {
      const idx = parseInt(e.target.getAttribute("data-idx"), 10);
      processes.splice(idx, 1);
      if (processes.length === 0) {
        processes.push({ pid: "P1", arrival: 0, burst: 1, priority: 1 });
      }
      renderProcessTable();
    }
  });

  function addNewProcessRow() {
    processes = getProcessesFromTable();
    const nextPid = `P${processes.length + 1}`;
    processes.push({ pid: nextPid, arrival: 0, burst: 4, priority: 1 });
    renderProcessTable();
    setTimeout(() => {
      const inputs = tableBody.querySelectorAll('[data-field="burst"]');
      if (inputs.length) inputs[inputs.length - 1].focus();
    }, 40);
  }

  btnAddRow.addEventListener("click", addNewProcessRow);

  btnClearRows.addEventListener("click", () => {
    processes = [{ pid: "P1", arrival: 0, burst: 1, priority: 1 }];
    renderProcessTable();
  });

  btnTryExample.addEventListener("click", () => {
    loadSample("basic.csv");
  });

  sampleSelect.addEventListener("change", (e) => {
    if (e.target.value) {
      loadSample(e.target.value);
      e.target.value = "";
    }
  });

  async function loadSample(filename) {
    try {
      const res = await fetch(`/api/sample?name=${encodeURIComponent(filename)}`);
      const data = await res.json();
      if (data.rows && data.rows.length) {
        processes = data.rows;
        renderProcessTable();
        hideAlert();
        runSimulation();
      }
    } catch (err) {
      showAlert(`Could not load sample: ${err.message}`);
    }
  }

  csvFileInput.addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (event) => {
      try {
        const text = event.target.result;
        const lines = text.trim().split(/\r?\n/);
        if (lines.length < 2) throw new Error("CSV file must contain a header and at least one row");
        const headers = lines[0].toLowerCase().split(",").map((h) => h.trim());
        const pidIdx = headers.indexOf("pid");
        const arrIdx = headers.indexOf("arrival");
        const burstIdx = headers.indexOf("burst");
        const prioIdx = headers.indexOf("priority");

        if (arrIdx === -1 || burstIdx === -1) {
          throw new Error("Missing required columns: Arrival, Burst");
        }

        const loaded = [];
        for (let i = 1; i < lines.length; i++) {
          const parts = lines[i].split(",").map((s) => s.trim());
          if (parts.length < 2 || !parts.some((p) => p)) continue;
          loaded.push({
            pid: pidIdx !== -1 && parts[pidIdx] ? parts[pidIdx] : `P${i}`,
            arrival: parseInt(parts[arrIdx], 10) || 0,
            burst: parseInt(parts[burstIdx], 10) || 1,
            priority: prioIdx !== -1 ? parseInt(parts[prioIdx], 10) || 1 : 1,
          });
        }
        if (loaded.length === 0) throw new Error("No valid process rows found in CSV");
        processes = loaded;
        renderProcessTable();
        hideAlert();
        runSimulation();
      } catch (err) {
        showAlert(`Error reading CSV: ${err.message}`);
      }
    };
    reader.readAsText(file);
    e.target.value = "";
  });

  btnExportCSV.addEventListener("click", () => {
    const procs = getProcessesFromTable();
    let csv = "PID,Arrival,Burst,Priority\n";
    procs.forEach((p) => {
      csv += `${p.pid},${p.arrival},${p.burst},${p.priority}\n`;
    });
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "cpu_processes.csv";
    a.click();
    URL.revokeObjectURL(url);
  });

  // Algorithm Selection
  function updateAlgoCardSelection() {
    algoOptions.forEach((opt) => {
      const val = opt.getAttribute("data-algo");
      if (val === currentAlgorithm) {
        opt.classList.add("selected");
        opt.querySelector("input").checked = true;
      } else {
        opt.classList.remove("selected");
      }
    });

    if (currentAlgorithm === "Round Robin") {
      quantumContainer.classList.remove("hidden");
    } else {
      quantumContainer.classList.add("hidden");
    }
  }

  algoRadios.forEach((radio) => {
    radio.addEventListener("change", (e) => {
      currentAlgorithm = e.target.value;
      updateAlgoCardSelection();
      if (currentMetrics) runSimulation();
    });
  });

  quantumInput.addEventListener("change", () => {
    let q = parseInt(quantumInput.value, 10);
    if (isNaN(q) || q < 1) q = 1;
    currentQuantum = q;
    quantumInput.value = q;
    if (currentMetrics && currentAlgorithm === "Round Robin") runSimulation();
  });

  btnDecQuantum.addEventListener("click", () => {
    if (currentQuantum > 1) {
      currentQuantum--;
      quantumInput.value = currentQuantum;
      if (currentMetrics && currentAlgorithm === "Round Robin") runSimulation();
    }
  });

  btnIncQuantum.addEventListener("click", () => {
    currentQuantum++;
    quantumInput.value = currentQuantum;
    if (currentMetrics && currentAlgorithm === "Round Robin") runSimulation();
  });

  priorityConvention.addEventListener("change", (e) => {
    lowerIsHigher = e.target.value === "lower_is_higher";
    if (currentMetrics && (currentAlgorithm.includes("Priority") || currentAlgorithm === "SRTF")) {
      runSimulation();
    }
  });

  btnRun.addEventListener("click", () => {
    runSimulation();
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && (e.key === "Enter" || e.key === "r")) {
      e.preventDefault();
      runSimulation();
    }
  });

  async function runSimulation() {
    processes = getProcessesFromTable();
    hideAlert();

    const payload = {
      processes: processes,
      algorithm: currentAlgorithm,
      quantum: currentQuantum,
      lower_is_higher: lowerIsHigher,
    };

    try {
      const res = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        const errMsg = data.errors ? data.errors.join("; ") : data.error || "Simulation run failed";
        showAlert(errMsg);
        return;
      }

      currentTimeline = data.timeline;
      currentMetrics = data.metrics;
      maxTick = currentTimeline.length ? currentTimeline[currentTimeline.length - 1][2] : 0;
      currentTick = maxTick;

      resultsAlgoTag.textContent = data.algorithm;
      renderGanttChart(currentTimeline);
      updateStepperDisplay();
      renderMetrics(data.metrics);
      renderInsight();
    } catch (err) {
      showAlert(`Server error: ${err.message}`);
    }
  }

  // Gantt Chart SVG Renderer
  function renderGanttChart(timeline, activeTick = null, targetContainer = ganttContainer) {
    if (!timeline || timeline.length === 0) {
      targetContainer.innerHTML = '<div class="placeholder-text">Timeline is empty</div>';
      return;
    }

    const totalTime = timeline[timeline.length - 1][2];
    const chartHeight = 56;
    const barHeight = 34;
    const barY = 5;

    const paddingLeft = 20;
    const paddingRight = 32;

    const widthPerUnit = Math.max(34, Math.min(75, 700 / (totalTime || 1)));
    const totalWidth = Math.max(560, totalTime * widthPerUnit + paddingLeft + paddingRight);

    let svg = `<svg class="gantt-svg" width="${totalWidth}" height="${chartHeight + 26}" viewBox="0 0 ${totalWidth} ${chartHeight + 26}">`;

    const axisY = barY + barHeight;
    svg += `<line x1="${paddingLeft}" y1="${axisY}" x2="${totalWidth - paddingRight + 4}" y2="${axisY}" stroke="#94a3b8" stroke-width="1.5" />`;

    const renderedTicks = new Set();

    timeline.forEach(([pid, start, end], idx) => {
      const x = paddingLeft + start * widthPerUnit;
      const w = Math.max(4, (end - start) * widthPerUnit);
      const color = getColorForPid(pid);
      const isIdle = pid === "IDLE";

      const duration = (end - start);
      const durStr = Number.isInteger(duration) ? `${duration}` : duration.toFixed(1);

      svg += `
        <g class="gantt-block ${isIdle ? "idle" : ""}" data-pid="${pid}" data-start="${start}" data-end="${end}">
          <rect x="${x}" y="${barY}" width="${w}" height="${barHeight}" rx="3" ry="3"
                fill="${color}" stroke="${isIdle ? "#64748b" : "none"}" stroke-width="${isIdle ? 1 : 0}" />
          <text x="${x + w / 2}" y="${barY + barHeight / 2}">${pid}${!isIdle && w > 40 ? ` (${durStr})` : ""}</text>
        </g>
      `;

      const startLabel = Number.isInteger(start) ? `${start}` : Number(start).toFixed(1);
      const endLabel = Number.isInteger(end) ? `${end}` : Number(end).toFixed(1);

      if (!renderedTicks.has(start)) {
        renderedTicks.add(start);
        svg += `
          <g class="time-tick">
            <line x1="${x}" y1="${axisY}" x2="${x}" y2="${axisY + 4}" />
            <text x="${x}" y="${axisY + 14}">${startLabel}</text>
          </g>
        `;
      }

      if (idx === timeline.length - 1 && !renderedTicks.has(end)) {
        renderedTicks.add(end);
        const endX = paddingLeft + end * widthPerUnit;
        svg += `
          <g class="time-tick">
            <line x1="${endX}" y1="${axisY}" x2="${endX}" y2="${axisY + 4}" />
            <text x="${endX}" y="${axisY + 14}">${endLabel}</text>
          </g>
        `;
      }
    });

    if (activeTick !== null && activeTick !== undefined) {
      const markerX = paddingLeft + activeTick * widthPerUnit;
      svg += `<line class="step-marker-line" x1="${markerX}" y1="2" x2="${markerX}" y2="${axisY + 16}" />`;
    }

    svg += "</svg>";
    targetContainer.innerHTML = svg;

    const blockElements = targetContainer.querySelectorAll(".gantt-block");
    blockElements.forEach((el) => {
      el.addEventListener("mouseenter", (e) => {
        const pid = el.getAttribute("data-pid");
        const start = el.getAttribute("data-start");
        const end = el.getAttribute("data-end");
        const duration = (parseFloat(end) - parseFloat(start)).toFixed(1);
        tooltip.innerHTML = `<strong>${pid}</strong><br>Start: ${start} | End: ${end}<br>Duration: ${duration}s`;
        tooltip.classList.remove("hidden");
      });

      el.addEventListener("mousemove", (e) => {
        tooltip.style.left = `${e.clientX + 12}px`;
        tooltip.style.top = `${e.clientY + 12}px`;
      });

      el.addEventListener("mouseleave", () => {
        tooltip.classList.add("hidden");
      });

      el.addEventListener("click", () => {
        const pid = el.getAttribute("data-pid");
        highlightMetricsRow(pid);
      });
    });
  }

  function highlightMetricsRow(pid) {
    const rows = metricsTableBody.querySelectorAll("tr");
    rows.forEach((row) => {
      const firstCell = row.querySelector("td");
      if (firstCell && firstCell.textContent.trim() === pid) {
        row.classList.add("highlighted");
        row.scrollIntoView({ behavior: "smooth", block: "nearest" });
      } else {
        row.classList.remove("highlighted");
      }
    });
  }

  // Stepper Controls
  function updateStepperDisplay() {
    stepTickLabel.textContent = `Tick: ${currentTick} / ${maxTick}`;
  }

  btnStepPrev.addEventListener("click", () => {
    if (currentTick > 0) {
      currentTick--;
      updateStepperDisplay();
      renderGanttChart(currentTimeline, currentTick);
    }
  });

  btnStepNext.addEventListener("click", () => {
    if (currentTick < maxTick) {
      currentTick++;
      updateStepperDisplay();
      renderGanttChart(currentTimeline, currentTick);
    }
  });

  function triggerAutoPlay() {
    if (currentTick >= maxTick) currentTick = 0;
    playInterval = setInterval(() => {
      if (currentTick < maxTick) {
        currentTick++;
        updateStepperDisplay();
        renderGanttChart(currentTimeline, currentTick);
      } else {
        clearInterval(playInterval);
        playInterval = null;
        btnStepPlay.textContent = "Play";
      }
    }, 450);
  }

  btnStepPlay.addEventListener("click", () => {
    if (playInterval) {
      clearInterval(playInterval);
      playInterval = null;
      btnStepPlay.textContent = "Play";
    } else {
      btnStepPlay.textContent = "Pause";
      triggerAutoPlay();
    }
  });

  btnExportGantt.addEventListener("click", () => {
    const svgEl = ganttContainer.querySelector("svg");
    if (!svgEl) return;
    const svgData = new XMLSerializer().serializeToString(svgEl);
    const blob = new Blob([svgData], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `gantt_${currentAlgorithm.replace(/\s+/g, "_")}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  });

  function renderMetrics(metrics) {
    metricAvgWT.textContent = metrics.avg_wt.toFixed(2);
    metricAvgTAT.textContent = metrics.avg_tat.toFixed(2);
    metricAvgRT.textContent = metrics.avg_rt.toFixed(2);
    metricCPUUtil.textContent = `${metrics.cpu_utilization.toFixed(1)}%`;
    metricCtxSwitches.textContent = metrics.context_switches;

    metricsTableBody.innerHTML = "";
    const procMap = {};
    processes.forEach((p) => (procMap[p.pid] = p));

    metrics.per_process.forEach((item) => {
      const orig = procMap[item.pid] || { arrival: "-", burst: "-", priority: "-" };
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><strong>${item.pid}</strong></td>
        <td>${orig.arrival}</td>
        <td>${orig.burst}</td>
        <td>${orig.priority}</td>
        <td>${item.completion}</td>
        <td>${item.turnaround}</td>
        <td>${item.waiting}</td>
        <td>${item.response}</td>
      `;
      metricsTableBody.appendChild(tr);
    });
  }

  function renderInsight() {
    if (!currentMetrics) return;
    let summaryText = "";
    if (currentAlgorithm === "SRTF") {
      summaryText = `Schedule Summary: SRTF completed ${currentMetrics.per_process.length} processes with average waiting time of ${currentMetrics.avg_wt.toFixed(2)} and ${currentMetrics.context_switches} context switches.`;
    } else if (currentAlgorithm === "FCFS") {
      summaryText = `Schedule Summary: FCFS executed all processes in arrival order. Average waiting time is ${currentMetrics.avg_wt.toFixed(2)}.`;
    } else if (currentAlgorithm === "Round Robin") {
      summaryText = `Schedule Summary: Round Robin executed with time quantum = ${currentQuantum}, resulting in ${currentMetrics.context_switches} context switches and ${currentMetrics.cpu_utilization.toFixed(1)}% CPU utilization.`;
    } else {
      summaryText = `Schedule Summary: ${currentAlgorithm} completed with CPU utilization of ${currentMetrics.cpu_utilization.toFixed(1)}% and average turnaround of ${currentMetrics.avg_tat.toFixed(2)}.`;
    }
    insightText.textContent = summaryText;
    insightBanner.classList.remove("hidden");
  }

  // =========================================================================
  // LIVE MODE SCHEDULING & FILE WATCHER LOGIC
  // =========================================================================
  function startLivePolling() {
    if (livePollTimer) clearInterval(livePollTimer);
    livePollTimer = setInterval(pollLiveState, 350);
    pollLiveState();
  }

  function stopLivePolling() {
    if (livePollTimer) {
      clearInterval(livePollTimer);
      livePollTimer = null;
    }
  }

  async function pollLiveState() {
    if (!isLiveMode) return;
    try {
      const res = await fetch("/api/live/state");
      const state = await res.json();
      updateLiveUI(state);
    } catch (e) {
      // Server may be starting/stopping
    }
  }

  function updateLiveUI(state) {
    liveIsRunning = state.running;
    liveIsPaused = state.paused;

    // Status indicator
    if (state.running && !state.paused) {
      liveDot.className = "live-indicator-dot active";
      liveStatusText.textContent = "RUNNING";
      btnStartLive.disabled = true;
      btnPauseLive.disabled = false;
      btnPauseLive.textContent = "Pause";
      btnStopLive.disabled = false;
    } else if (state.running && state.paused) {
      liveDot.className = "live-indicator-dot paused";
      liveStatusText.textContent = "PAUSED";
      btnStartLive.disabled = true;
      btnPauseLive.disabled = false;
      btnPauseLive.textContent = "Resume";
      btnStopLive.disabled = false;
    } else {
      liveDot.className = "live-indicator-dot";
      liveStatusText.textContent = "STOPPED";
      btnStartLive.disabled = false;
      btnPauseLive.disabled = true;
      btnPauseLive.textContent = "Pause";
      btnStopLive.disabled = true;
    }

    // Clock
    const elapsedSec = (state.elapsed || 0).toFixed(1);
    const mins = Math.floor(elapsedSec / 60).toString().padStart(2, "0");
    const secs = (elapsedSec % 60).toFixed(1).padStart(4, "0");
    liveClockDisplay.textContent = `Clock: ${mins}:${secs}s`;

    // Watch dir
    if (state.watch_dir) {
      watchDirDisplay.textContent = state.watch_dir;
    }

    // Running CPU Job
    if (state.current_job) {
      liveRunningBadge.textContent = "RUNNING";
      liveRunningBadge.className = "cpu-running-badge";
      liveRunningName.textContent = state.current_job;

      const details = state.current_job_details;
      if (details) {
        const est = details.est_burst || 1.0;
        const measured = details.measured_burst || 0.0;
        const pct = Math.min(100, Math.round((measured / est) * 100));
        liveCpuProgressBar.style.width = `${pct}%`;
        liveCpuBurstText.textContent = `Allocated: ${measured}s / Estimated: ${est}s`;
      } else {
        liveCpuProgressBar.style.width = `50%`;
        liveCpuBurstText.textContent = `Active on CPU`;
      }
    } else {
      liveRunningBadge.textContent = "CPU IDLE";
      liveRunningBadge.className = "cpu-running-badge idle";
      liveRunningName.textContent = "None (CPU Idle Gap)";
      liveCpuProgressBar.style.width = `0%`;
      liveCpuBurstText.textContent = `Ready queue is waiting for jobs`;
    }

    // Ready Queue
    const queue = state.ready_queue || [];
    liveQueueCount.textContent = queue.length;
    if (queue.length === 0) {
      liveReadyQueueList.innerHTML = '<div class="queue-empty">Ready queue is empty</div>';
    } else {
      liveReadyQueueList.innerHTML = "";
      queue.forEach((q) => {
        const div = document.createElement("div");
        div.className = "queue-item";
        div.innerHTML = `
          <span>${q.name}</span>
          <span style="font-size: 10px; color: #475569;">Burst: ${q.burst}s | Prio: ${q.priority}</span>
        `;
        liveReadyQueueList.appendChild(div);
      });
    }

    // Completed List
    const completed = state.completed_jobs || [];
    if (completed.length === 0) {
      liveCompletedList.innerHTML = '<div class="completed-empty">No tasks finished yet</div>';
    } else {
      liveCompletedList.innerHTML = "";
      completed.slice(-8).reverse().forEach((c) => {
        const div = document.createElement("div");
        div.className = "queue-item";
        div.style.borderColor = "#bbf7d0";
        div.innerHTML = `
          <span>${c.name}</span>
          <span style="font-size: 10px; color: #166534;">Measured: ${c.burst}s</span>
        `;
        liveCompletedList.appendChild(div);
      });
    }

    // Event Feed
    const events = state.events || [];
    if (events.length === 0) {
      liveEventFeed.innerHTML = '<div class="feed-empty">Waiting for file activity or OS processes...</div>';
    } else {
      liveEventFeed.innerHTML = "";
      events.slice(-15).reverse().forEach((evt) => {
        const div = document.createElement("div");
        div.className = "feed-item";

        let typeClass = "open";
        if (evt.type.includes("MOVE")) typeClass = "move";
        else if (evt.type.includes("CREATE")) typeClass = "create";
        else if (evt.type.includes("OS")) typeClass = "os";

        div.innerHTML = `
          <span class="feed-time">${evt.time}</span>
          <span class="feed-type-tag ${typeClass}">${evt.type.replace("FILE_", "")}</span>
          <span class="feed-details" title="${evt.details}">${evt.details} → <strong>${evt.job_name}</strong></span>
        `;
        liveEventFeed.appendChild(div);
      });
    }

    // Live Gantt Chart
    const rawTimeline = state.timeline || [];
    if (rawTimeline.length > 0) {
      // --- Live Gantt windowing & normalization ---
      // Take last 25 timeline segments so the chart stays readable regardless of elapsed time
      const windowedEntries = rawTimeline.slice(-25);

      // Fill idle gaps between segments so the chart is continuous
      const filledTimeline = [];
      for (let i = 0; i < windowedEntries.length; i++) {
        if (i > 0) {
          const prevEnd = filledTimeline[filledTimeline.length - 1][2];
          const curStart = windowedEntries[i][1];
          if (curStart - prevEnd > 0.05) {
            filledTimeline.push(["IDLE", prevEnd, curStart]);
          }
        }
        filledTimeline.push([...windowedEntries[i]]);
      }

      // Also append an IDLE tail if currently idle and there's a gap to now
      if (!state.current_job && filledTimeline.length > 0) {
        const lastEnd = filledTimeline[filledTimeline.length - 1][2];
        const nowElapsed = parseFloat(state.elapsed || 0);
        if (nowElapsed - lastEnd > 0.5) {
          filledTimeline.push(["IDLE", lastEnd, Math.min(nowElapsed, lastEnd + 10)]);
        }
      }

      // Normalize all timestamps so the chart starts at 0
      const timeOffset = filledTimeline[0][1];
      const normalizedTimeline = filledTimeline.map(([pid, s, e]) => [pid, Math.max(0, s - timeOffset), Math.max(0, e - timeOffset)]);

      renderGanttChart(normalizedTimeline, null, liveGanttContainer);

      // Auto-scroll to show the most recent (rightmost) activity
      setTimeout(() => { liveGanttContainer.scrollLeft = liveGanttContainer.scrollWidth; }, 20);
    } else if (state.running) {
      liveGanttContainer.innerHTML = '<div class="placeholder-text">Listening for processes... CPU is currently IDLE</div>';
    } else {
      liveGanttContainer.innerHTML = '<div class="placeholder-text">Start Live Scheduler to begin real-time timeline recording</div>';
    }

    // Live Metrics
    liveMetricActiveCount.textContent = (state.current_job ? 1 : 0) + queue.length;
    liveMetricCompletedCount.textContent = completed.length;
    let switches = 0;
    for (let i = 1; i < rawTimeline.length; i++) {
      if (rawTimeline[i][0] !== "IDLE" && rawTimeline[i][0] !== rawTimeline[i - 1][0]) {
        switches++;
      }
    }
    liveMetricSwitches.textContent = switches;
  }

  // Live Control Buttons
  btnStartLive.addEventListener("click", async () => {
    console.log("[Scheduler] Start Live Scheduler button clicked");
    isLiveMode = true;
    try {
      const algo = liveAlgoSelect.value;
      const res = await fetch("/api/live/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ algorithm: algo, quantum: 2, lower_is_higher: true }),
      });
      const data = await res.json();
      console.log("[Scheduler] /api/live/start result:", data);
      if (data.success) {
        liveDot.className = "live-indicator-dot active";
        liveStatusText.textContent = "RUNNING";
        btnStartLive.disabled = true;
        btnPauseLive.disabled = false;
        btnStopLive.disabled = false;
        startLivePolling();
      } else {
        showAlert(data.error || "Could not start live engine");
      }
    } catch (e) {
      console.error("[Scheduler] Start error:", e);
      showAlert(`Could not start Live Mode: ${e.message}`);
    }
  });

  btnPauseLive.addEventListener("click", async () => {
    const endpoint = liveIsPaused ? "/api/live/resume" : "/api/live/pause";
    try {
      await fetch(endpoint, { method: "POST" });
      pollLiveState();
    } catch (e) {}
  });

  btnStopLive.addEventListener("click", async () => {
    try {
      await fetch("/api/live/stop", { method: "POST" });
      pollLiveState();
    } catch (e) {}
  });

  liveAlgoSelect.addEventListener("change", async () => {
    if (liveIsRunning) {
      await fetch("/api/live/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ algorithm: liveAlgoSelect.value, quantum: 2, lower_is_higher: true }),
      });
      pollLiveState();
    }
  });

  // Interactive Live Triggers
  btnTrigOpen.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/live/trigger", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "open", filename: "sample_doc.txt" }),
      });
      const d = await res.json();
      console.log("[Scheduler] Trigger open:", d);
      pollLiveState();
    } catch (e) {
      showAlert(`Trigger failed: ${e.message}`);
    }
  });

  btnTrigMove.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/live/trigger", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "move", filename: "archive_data.csv" }),
      });
      const d = await res.json();
      console.log("[Scheduler] Trigger move:", d);
      pollLiveState();
    } catch (e) {
      showAlert(`Trigger failed: ${e.message}`);
    }
  });

  btnTrigCreate.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/live/trigger", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "create" }),
      });
      const d = await res.json();
      console.log("[Scheduler] Trigger create:", d);
      pollLiveState();
    } catch (e) {
      showAlert(`Trigger failed: ${e.message}`);
    }
  });

  btnTrigOS.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/live/trigger", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "os", filename: "calc" }),
      });
      const d = await res.json();
      console.log("[Scheduler] Trigger OS:", d);
      pollLiveState();
    } catch (e) {
      showAlert(`Trigger failed: ${e.message}`);
    }
  });

  btnAddLiveJob.addEventListener("click", async () => {
    const name = liveJobName.value.trim() || "Task_1";
    const burst = parseFloat(liveJobBurst.value) || 3.0;
    const prio = parseInt(liveJobPrio.value, 10) || 1;
    try {
      const res = await fetch("/api/live/add_job", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, burst, priority: prio }),
      });
      const d = await res.json();
      console.log("[Scheduler] Add job:", d);
      liveJobName.value = `Task_${Math.floor(Math.random() * 900 + 100)}`;
      pollLiveState();
    } catch (e) {
      showAlert(`Add job failed: ${e.message}`);
    }
  });

  // Export Live Session directly to Simulate Mode
  btnExportToSim.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/live/export_to_simulate", { method: "POST" });
      const data = await res.json();
      if (!data.success || !data.processes || data.processes.length === 0) {
        showAlert(data.error || "No processes recorded in live session to load.");
        return;
      }

      // Populate Simulate Mode table
      processes = data.processes;
      renderProcessTable();

      // Switch to Simulate Mode
      modeSimulateBtn.click();
      runSimulation();
    } catch (e) {
      showAlert(`Could not load live workload: ${e.message}`);
    }
  });

  // =========================================================================
  // Compare All Modal
  // =========================================================================
  btnCompareAll.addEventListener("click", async () => {
    processes = getProcessesFromTable();
    hideAlert();

    const payload = {
      processes: processes,
      quantum: currentQuantum,
      lower_is_higher: lowerIsHigher,
    };

    try {
      const res = await fetch("/api/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        showAlert(data.error || "Comparison evaluation failed");
        return;
      }

      renderCompareModal(data.summary, data.details);
      compareModal.classList.remove("hidden");
    } catch (err) {
      showAlert(`Server error: ${err.message}`);
    }
  });

  function renderCompareModal(summary, details) {
    const minWT = Math.min(...summary.map((s) => s.avg_wt));
    const minTAT = Math.min(...summary.map((s) => s.avg_tat));
    const minRT = Math.min(...summary.map((s) => s.avg_rt));
    const maxUtil = Math.max(...summary.map((s) => s.cpu_utilization));
    const minCtx = Math.min(...summary.map((s) => s.context_switches));

    compareTableBody.innerHTML = "";
    summary.forEach((row) => {
      const isBestWT = Math.abs(row.avg_wt - minWT) < 0.001;
      const isBestTAT = Math.abs(row.avg_tat - minTAT) < 0.001;
      const isBestRT = Math.abs(row.avg_rt - minRT) < 0.001;
      const isBestUtil = Math.abs(row.cpu_utilization - maxUtil) < 0.001;
      const isBestCtx = row.context_switches === minCtx;

      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><strong>${row.algorithm}</strong></td>
        <td><span class="${isBestWT ? "best-tag" : ""}">${row.avg_wt.toFixed(2)}</span></td>
        <td><span class="${isBestTAT ? "best-tag" : ""}">${row.avg_tat.toFixed(2)}</span></td>
        <td><span class="${isBestRT ? "best-tag" : ""}">${row.avg_rt.toFixed(2)}</span></td>
        <td><span class="${isBestUtil ? "best-tag" : ""}">${row.cpu_utilization.toFixed(1)}%</span></td>
        <td><span class="${isBestCtx ? "best-tag" : ""}">${row.context_switches}</span></td>
        <td><button class="btn btn-sm btn-outline btn-inspect" data-algo="${row.algorithm}">Inspect</button></td>
      `;
      compareTableBody.appendChild(tr);
    });

    const bestAlgo = summary.find((s) => Math.abs(s.avg_wt - minWT) < 0.001);
    compareInsight.textContent = `Evaluation: ${bestAlgo.algorithm} produced the minimum average waiting time (${bestAlgo.avg_wt.toFixed(2)}) for this process set.`;

    renderBarChart(summary, minWT);

    compareTableBody.querySelectorAll(".btn-inspect").forEach((btn) => {
      btn.addEventListener("click", () => {
        const algo = btn.getAttribute("data-algo");
        currentAlgorithm = algo;
        updateAlgoCardSelection();
        compareModal.classList.add("hidden");
        runSimulation();
      });
    });
  }

  function renderBarChart(summary, minWT) {
    const maxVal = Math.max(...summary.map((s) => s.avg_wt), 1);
    barChartContainer.innerHTML = "";

    summary.forEach((item) => {
      const isBest = Math.abs(item.avg_wt - minWT) < 0.001;
      const pctHeight = Math.max(10, Math.round((item.avg_wt / maxVal) * 85));

      const col = document.createElement("div");
      col.className = "bar-col";
      col.innerHTML = `
        <div class="bar-fill ${isBest ? "highlight" : ""}" style="height: ${pctHeight}%;">
          <div class="bar-val">${item.avg_wt.toFixed(2)}</div>
        </div>
        <div class="bar-name">${item.algorithm}</div>
      `;
      barChartContainer.appendChild(col);
    });
  }

  btnCloseModal.addEventListener("click", () => compareModal.classList.add("hidden"));
  compareModal.querySelector(".modal-overlay").addEventListener("click", () => compareModal.classList.add("hidden"));

  // Help Modal
  btnHelp.addEventListener("click", () => helpModal.classList.remove("hidden"));
  btnCloseHelpModal.addEventListener("click", () => helpModal.classList.add("hidden"));
  helpModal.querySelector(".modal-overlay").addEventListener("click", () => helpModal.classList.add("hidden"));

  // Initialize
  renderProcessTable();
  updateAlgoCardSelection();
  runSimulation();
});
