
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
  let focusSessionId = null;
  let pendingSessions = [];
  let submittingSessions = false;

  // ---------- saving ----------
  function save() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        state,
        savedAt: Date.now(),
        userId,
        selectedTaskId,
        focusSessionId
      }));
    } catch (_) {
      showMessage("Your timer could not be saved in this browser.");
    }
  }

  function loadSaved() {
    try {
      const saved = JSON.parse(
        localStorage.getItem(STORAGE_KEY) || "null"
      );

      if (!saved || saved.userId !== userId || !saved.state) return;

      state = saved.state;
      selectedTaskId = saved.selectedTaskId || null;
      focusSessionId = saved.focusSessionId || null;

      if (
        state.mode === "focus" &&
        !focusSessionId &&
        (state.running || state.remaining < state.durations.focus)
      ) {
        focusSessionId = crypto.randomUUID();
      }

      if (state.running) {
        const before = state.mode;
        const beforeCount = state.focusCompleted;

        const elapsed = Math.max(
          0,
          Math.floor((Date.now() - saved.savedAt) / 1000)
        );

        state = TimerLogic.tick(state, elapsed);

        if (state.focusCompleted > beforeCount) {
          recordFocusSession(focusSessionId);
          focusSessionId = null;
        }

        save();

        if (state.mode !== before) {
          announceNextMode(before);
        }
      }
    } catch (_) {
      state = TimerLogic.createState();
      focusSessionId = null;
    }
  }

  function clearSaved() {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch (_) {}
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

  // ---------- focus session database ----------
  function savePendingSessions() {
    try {
      localStorage.setItem(
        "focusflow.pendingSessions." + userId,
        JSON.stringify(pendingSessions)
      );
    } catch (_) {
      console.error("Unable to save pending sessions locally.");
    }
  }

  function recordFocusSession(sessionId) {
    if (!sessionId) return;

    if (!pendingSessions.includes(sessionId)) {
      pendingSessions.push(sessionId);
    }

    savePendingSessions();
    retryPendingSessions();
  }

  async function retryPendingSessions() {
    if (submittingSessions) return;

    submittingSessions = true;

    try {
      while (pendingSessions.length > 0) {
        const sessionId = pendingSessions[0];

        await api("/focus-sessions", "POST", {
          session_id: sessionId
        });

        pendingSessions = pendingSessions.filter(
          id => id !== sessionId
        );

        savePendingSessions();
      }
    } catch (error) {
      console.error("Unable to save focus session:", error);
    } finally {
      submittingSessions = false;
    }
  }

  // ---------- notifications ----------
  function enableNotificationAudio() {
    if (typeof prepareNotificationAudio === "function") {
      prepareNotificationAudio().catch(error => {
        console.error("Unable to prepare notification audio:", error);
      });
    }
  }

  function notify(eventType) {
    if (typeof sendNotification === "function") {
      sendNotification(eventType).catch(error => {
        console.error("Unable to send notification:", error);
      });
    }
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

    if (state.focusCompleted > beforeCount) {
      recordFocusSession(focusSessionId);
      focusSessionId = null;
    }

    save();

    if (state.focusCompleted !== beforeCount || state.mode !== before) {
      announceNextMode(before);
    }

    render();
  }

  function announceNextMode(finishedMode) {
    const ended = TimerLogic.modeLabel(finishedMode);
    const next = TimerLogic.modeLabel(state.mode);

    showMessage(
      `${ended} ended. Next: ${next}. Press Start to begin.`,
      true
    );

    if (finishedMode === "focus") {
      notify("focus_end");
    } else {
      notify("break_end");
    }
  }

  // ---------- controls ----------
  function act(change) {
    state = change(state);

    if (state.running) {
      startTicking();
    } else {
      stopTicking();
    }

    showMessage("");
    save();
    render();
  }

  els.start.addEventListener("click", () => {
    enableNotificationAudio();

    const startingBreak =
      state.mode === "short" || state.mode === "long";

    if (state.mode === "focus") {
      focusSessionId = crypto.randomUUID();
    }

    act(TimerLogic.start);

    if (startingBreak) {
      notify("break_start");
    }

    retryPendingSessions();
  });

  els.resume.addEventListener("click", () => {
    enableNotificationAudio();
    act(TimerLogic.start);
    retryPendingSessions();
  });

  els.pause.addEventListener("click", () => {
    act(TimerLogic.pause);
  });

  els.stop.addEventListener("click", () => {
    focusSessionId = null;
    act(TimerLogic.stop);
  });

  els.reset.addEventListener("click", () => {
    focusSessionId = null;
    act(TimerLogic.reset);
  });

  // ---------- tasks ----------
  async function loadTasks() {
    els.retryTasks.hidden = true;

    try {
      const data = await api("/tasks?sort=due_date");

      const open = (data.tasks || []).filter(
        task => !task.completed
      );

      els.taskSelect.innerHTML = "";

      const none = new Option("No task", "");
      els.taskSelect.append(none);

      open.forEach(task => {
        els.taskSelect.append(
          new Option(task.title, String(task.id))
        );
      });

      if (
        selectedTaskId &&
        open.some(task => String(task.id) === String(selectedTaskId))
      ) {
        els.taskSelect.value = String(selectedTaskId);
      } else {
        selectedTaskId = null;
      }

      renderTaskName(
        open.find(
          task => String(task.id) === els.taskSelect.value
        )?.title
      );

    } catch (err) {
      showMessage(err.message || "Could not load your tasks.");
      els.retryTasks.hidden = false;
    }
  }

  els.taskSelect.addEventListener("change", () => {
    selectedTaskId = els.taskSelect.value || null;

    renderTaskName(
      selectedTaskId
        ? els.taskSelect.options[els.taskSelect.selectedIndex].text
        : null
    );

    save();
  });

  els.retryTasks.addEventListener("click", loadTasks);

  // ---------- logout ----------
  els.logout.addEventListener("click", async (e) => {
    e.preventDefault();
    stopTicking();
    clearSaved();

    try {
      await api("/logout", "POST");
    } catch (_) {}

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

    try {
      const savedPending = JSON.parse(
        localStorage.getItem(
          "focusflow.pendingSessions." + userId
        ) || "[]"
      );

      pendingSessions = Array.isArray(savedPending)
        ? savedPending.filter(id => typeof id === "string")
        : [];
    } catch (_) {
      pendingSessions = [];
    }

    loadSaved();
    render();

    if (state.running) startTicking();

    retryPendingSessions();
    await loadTasks();
  }

  window.addEventListener("online", () => {
    if (userId !== null) {
      retryPendingSessions();
    }
  });

  init();
})();
