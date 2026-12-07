// Timer page: connects the rules in timer-logic.js to the screen.
// The timer state is kept in localStorage so it survives a page refresh (team choice).
(() => {
  const STORAGE_KEY = "focusflow.timer.v1";
  const $ = (id) => document.getElementById(id);

  const els = {
    display: $("time-display"),
    modeLabel: $("mode-label"),
    currentTask: $("current-task"),
    start: $("start-button"),
    pause: $("pause-button"),
    resume: $("resume-button"),
    stop: $("stop-button"),
    reset: $("reset-button"),
    taskSelect: $("task-select"),
    retryTasks: $("retry-tasks"),
    message: $("timer-message"),
    focusCount: $("focus-count"),
    logout: $("sidebar-logout"),
  };

  let state = TimerLogic.createState();
  let userId = null;
  let selectedTaskId = null;
  let tickHandle = null;

  // ---------- saving ----------
  function save() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ state, savedAt: Date.now(), userId, selectedTaskId }));
    } catch (_) {
      showMessage("Your timer could not be saved in this browser. It will still work until you refresh.");
    }
  }

  function loadSaved() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (!saved || saved.userId !== userId || !saved.state) return;
      state = saved.state;
      selectedTaskId = saved.selectedTaskId || null;
      if (state.running) {
        // Count the time that passed while the page was closed
        const elapsed = Math.floor((Date.now() - saved.savedAt) / 1000);
        state = TimerLogic.tick(state, elapsed);
      }
    } catch (_) {
      // Corrupt saved data: start fresh rather than crash
      state = TimerLogic.createState();
    }
  }

  function clearSaved() {
    try { localStorage.removeItem(STORAGE_KEY); } catch (_) {}
  }

  // ---------- display ----------
  function showMessage(text, ok = false) {
    els.message.textContent = text;
    els.message.classList.toggle("ok", ok);
  }

  function render() {
    const full = state.durations[state.mode];
    const fresh = !state.running && state.remaining === full;

    els.display.textContent = TimerLogic.formatTime(state.remaining);
    els.modeLabel.textContent = TimerLogic.modeLabel(state.mode);
    els.focusCount.textContent = String(state.focusCompleted);

    els.start.disabled = state.running || !fresh;
    els.pause.disabled = !state.running;
    els.resume.disabled = state.running || fresh;
    els.stop.disabled = !state.running && fresh;
  }

  function renderTaskName(name) {
    els.currentTask.textContent = name || "No task selected";
  }

  // ---------- timer loop ----------
  function startTicking() {
    stopTicking();
    tickHandle = setInterval(onTick, 1000);
  }

  function stopTicking() {
    if (tickHandle) clearInterval(tickHandle);
    tickHandle = null;
  }

  function onTick() {
    const before = state.mode;
    const beforeCount = state.focusCompleted;
    state = TimerLogic.tick(state, 1);
    if (!state.running) stopTicking();
    if (state.focusCompleted !== beforeCount || state.mode !== before) {
      announceNextMode(before);
    }
    save();
    render();
  }

  function announceNextMode(finishedMode) {
    const ended = TimerLogic.modeLabel(finishedMode);
    const next = TimerLogic.modeLabel(state.mode);
    showMessage(`${ended} ended. Next: ${next}. Press Start to begin.`, true);
  }

  // ---------- controls ----------
  function act(change) {
    state = change(state);
    if (state.running) startTicking(); else stopTicking();
    showMessage("");
    save();
    render();
  }

  els.start.addEventListener("click", () => act(TimerLogic.start));
  els.resume.addEventListener("click", () => act(TimerLogic.start));
  els.pause.addEventListener("click", () => act(TimerLogic.pause));
  els.stop.addEventListener("click", () => act(TimerLogic.stop));
  els.reset.addEventListener("click", () => act(TimerLogic.reset));

  // ---------- tasks ----------
  async function loadTasks() {
    els.retryTasks.hidden = true;
    try {
      const data = await api("/tasks?sort=due_date");
      const open = (data.tasks || []).filter((task) => !task.completed);
      els.taskSelect.innerHTML = "";
      const none = new Option("No task", "");
      els.taskSelect.append(none);
      open.forEach((task) => els.taskSelect.append(new Option(task.title, String(task.id))));
      if (selectedTaskId && open.some((task) => String(task.id) === String(selectedTaskId))) {
        els.taskSelect.value = String(selectedTaskId);
      } else {
        selectedTaskId = null;
      }
      renderTaskName(open.find((task) => String(task.id) === els.taskSelect.value)?.title);
    } catch (err) {
      showMessage(err.message || "Could not load your tasks.");
      els.retryTasks.hidden = false;
    }
  }

  els.taskSelect.addEventListener("change", () => {
    selectedTaskId = els.taskSelect.value || null;
    renderTaskName(els.taskSelect.options[els.taskSelect.selectedIndex].text);
    save();
  });

  els.retryTasks.addEventListener("click", loadTasks);

  // ---------- logout ----------
  els.logout.addEventListener("click", async (e) => {
    e.preventDefault();
    stopTicking();
    clearSaved(); // BRS 1.3: no user data stays visible after logout
    try { await api("/logout", "POST"); } catch (_) {}
    window.location.href = "login.html";
  });

  // ---------- start up ----------
  async function init() {
    try {
      const me = await api("/me");
      userId = me.user.id;
    } catch (_) {
      window.location.href = "login.html";
      return;
    }
    loadSaved();
    render();
    if (state.running) startTicking();
    await loadTasks();
  }

  init();
})();