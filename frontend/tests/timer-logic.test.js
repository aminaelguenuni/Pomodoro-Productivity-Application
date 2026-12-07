// Unit tests for the Pomodoro timer rules (BRS section 3).
// Run from the project root with: node --test frontend/tests/
const { test } = require("node:test");
const assert = require("node:assert/strict");
const T = require("../js/timer-logic.js");

// Run a full countdown for the current mode
function finishCurrentMode(state) {
  return T.tick(state, state.remaining);
}

test("BRS 3.2: default durations are 25, 5 and 15 minutes", () => {
  const state = T.createState();
  assert.equal(state.mode, "focus");
  assert.equal(state.remaining, 25 * 60);
  assert.equal(T.DEFAULT_DURATIONS.short, 5 * 60);
  assert.equal(T.DEFAULT_DURATIONS.long, 15 * 60);
});

test("BRS 3.1: Start, Pause and Resume control the countdown", () => {
  let state = T.start(T.createState());
  assert.equal(state.running, true);

  state = T.tick(state, 10);
  assert.equal(state.remaining, 25 * 60 - 10);

  state = T.pause(state);
  assert.equal(state.running, false);
  assert.equal(T.tick(state, 10).remaining, state.remaining, "paused timer must not count down");

  state = T.start(state); // Resume
  assert.equal(state.running, true);
  assert.equal(T.tick(state, 5).remaining, state.remaining - 5);
});

test("BRS 3.3: every fourth completed focus session gives a long break, the others a short break", () => {
  let state = T.createState();
  const modesAfterFocus = [];
  for (let i = 0; i < 4; i += 1) {
    state = finishCurrentMode(T.start(state)); // finish focus
    modesAfterFocus.push(state.mode);
    state = finishCurrentMode(T.start(state)); // finish the break
  }
  assert.deepEqual(modesAfterFocus, ["short", "short", "short", "long"]);
  assert.equal(state.focusCompleted, 4);
});

test("BRS 3.4: when a countdown reaches 00:00 the next mode is set, but waits for Start", () => {
  const state = finishCurrentMode(T.start(T.createState()));
  assert.equal(state.mode, "short");
  assert.equal(state.remaining, 5 * 60);
  assert.equal(state.running, false, "team decision: next mode does not start on its own");
});

test("BRS 3.6: stopping or resetting a session does not count it as completed", () => {
  let state = T.start(T.createState());
  state = T.tick(state, 60);
  state = T.stop(state);
  assert.equal(state.focusCompleted, 0);
  assert.equal(state.remaining, 25 * 60, "Stop returns the current mode to its full length");

  state = T.start(state);
  state = T.tick(state, 60);
  state = T.reset(state);
  assert.equal(state.focusCompleted, 0);
  assert.equal(state.mode, "focus");
  assert.equal(state.remaining, 25 * 60);
});

test("BRS 3.5: time is shown as MM:SS and the mode label is correct", () => {
  assert.equal(T.formatTime(25 * 60), "25:00");
  assert.equal(T.formatTime(61), "01:01");
  assert.equal(T.formatTime(0), "00:00");
  assert.equal(T.formatTime(-5), "00:00", "never show negative time");
  assert.equal(T.modeLabel("focus"), "Focus");
  assert.equal(T.modeLabel("short"), "Short break");
  assert.equal(T.modeLabel("long"), "Long break");
});

test("tick never goes below zero and does nothing while paused", () => {
  const paused = T.createState();
  assert.equal(T.tick(paused, 999).remaining, 25 * 60);

  const running = T.start(T.createState());
  const finished = T.tick(running, 99999);
  assert.equal(finished.mode, "short", "overshoot still moves to the next mode");
  assert.equal(finished.remaining, 5 * 60);
});