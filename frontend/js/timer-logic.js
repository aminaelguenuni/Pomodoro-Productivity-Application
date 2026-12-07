// Pomodoro timer rules (BRS section 3). Pure functions only: no DOM, no timers,
// so the rules can be unit-tested with Node. Every function returns a new state
// object and never mutates the one it receives.
const TimerLogic = (() => {
  const DEFAULT_DURATIONS = { focus: 25 * 60, short: 5 * 60, long: 15 * 60 }; // BRS 3.2 (seconds)
  const FOCUS_SESSIONS_PER_LONG_BREAK = 4; // BRS 3.3
  const LABELS = { focus: "Focus", short: "Short break", long: "Long break" };

  function createState(durations = DEFAULT_DURATIONS) {
    return {
      durations,
      mode: "focus",
      remaining: durations.focus,
      running: false,
      focusCompleted: 0, // only counts sessions that reached 00:00 (BRS 3.6)
    };
  }

  // Start and Resume share the same effect: begin counting down (BRS 3.1)
  function start(state) {
    return { ...state, running: true };
  }

  function pause(state) {
    return { ...state, running: false };
  }

  // Stop ends the current countdown without counting it and puts the mode back to
  // its full length. Team decision: Stop does not change the cycle count.
  function stop(state) {
    return { ...state, running: false, remaining: state.durations[state.mode] };
  }

  // Reset returns to a fresh Focus session and clears the cycle count.
  function reset(state) {
    return { ...state, mode: "focus", remaining: state.durations.focus, running: false, focusCompleted: 0 };
  }

  // Counts down; reaching 00:00 hands over to finishMode (BRS 3.4, 3.6).
  function tick(state, seconds = 1) {
    if (!state.running) return state;
    const remaining = Math.max(0, state.remaining - seconds);
    if (remaining > 0) return { ...state, remaining };
    return finishMode({ ...state, remaining: 0 });
  }

  // Called when a countdown reaches 00:00. Team decision: the next mode waits for Start.
  function finishMode(state) {
    if (state.mode === "focus") {
      const focusCompleted = state.focusCompleted + 1;
      const mode = focusCompleted % FOCUS_SESSIONS_PER_LONG_BREAK === 0 ? "long" : "short";
      return { ...state, focusCompleted, mode, remaining: state.durations[mode], running: false };
    }
    return { ...state, mode: "focus", remaining: state.durations.focus, running: false };
  }

  // "MM:SS" for the display (BRS 3.5)
  function formatTime(totalSeconds) {
    const safe = Math.max(0, Math.floor(totalSeconds));
    const minutes = String(Math.floor(safe / 60)).padStart(2, "0");
    const seconds = String(safe % 60).padStart(2, "0");
    return `${minutes}:${seconds}`;
  }

  function modeLabel(mode) {
    return LABELS[mode] || LABELS.focus;
  }

  return {
    DEFAULT_DURATIONS,
    FOCUS_SESSIONS_PER_LONG_BREAK,
    createState,
    start,
    pause,
    stop,
    reset,
    tick,
    formatTime,
    modeLabel,
  };
})();

if (typeof module !== "undefined") module.exports = TimerLogic;