// Integration tests for the Pomodoro timer (BRS section 3 with saved state).
// The page stores the timer as JSON in localStorage and restores it on the next visit.
// These tests simulate that save and restore without a browser.
// Run from the project root with: node --test frontend/tests/timer-integration.test.js
const { test } = require("node:test");
const assert = require("node:assert/strict");
const T = require("../js/timer-logic.js");

// Simulates closing the page: the state is saved as text, like localStorage does
function saveSession(state, savedAt) {
  return JSON.stringify({ state, savedAt });
}

// Simulates opening the page again: load the saved text and count the time that passed
function loadSession(text, nowMs) {
  const saved = JSON.parse(text);
  const elapsed = Math.floor((nowMs - saved.savedAt) / 1000);
  return saved.state.running ? T.tick(saved.state, elapsed) : saved.state;
}

test("INT-1 (BRS 3.1, 3.5): a running focus session keeps its time after the page is closed and reopened", () => {
  const start = 1_000_000;
  let state = T.start(T.createState());
  state = T.tick(state, 60); // one minute into the focus session

  const saved = saveSession(state, start);
  const reopened = loadSession(saved, start + 120_000); // page reopened two minutes later

  assert.equal(reopened.mode, "focus");
  assert.equal(reopened.remaining, 25 * 60 - 60 - 120, "time spent while the page was closed is counted");
  assert.equal(T.formatTime(reopened.remaining), "22:00");
  assert.equal(reopened.running, true);
});

test("INT-2 (BRS 3.3, 3.6): completed focus sessions and the next break survive a reload", () => {
  let state = T.createState();
  // Finish the first three focus sessions and their short breaks
  for (let i = 0; i < 3; i += 1) {
    state = T.tick(T.start(state), state.remaining); // focus done
    state = T.tick(T.start(state), state.remaining); // short break done
  }
  // Fourth focus session is running, then the page is reloaded
  state = T.start(state);
  const saved = saveSession(state, 0);
  const reopened = loadSession(saved, 0);
  assert.equal(reopened.focusCompleted, 3, "the count of finished focus sessions is kept");

  // Finishing the fourth focus session must give a long break after reloading
  const finished = T.tick(reopened, reopened.remaining);
  assert.equal(finished.focusCompleted, 4);
  assert.equal(finished.mode, "long");
  assert.equal(finished.remaining, 15 * 60);
});
