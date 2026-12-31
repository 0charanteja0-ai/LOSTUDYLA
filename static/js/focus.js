// FocusFlow timer. The remaining time is derived from an end timestamp, so it
// stays accurate in background tabs and survives refreshes.
(function () {
  "use strict";
  const app = document.getElementById("focus-app");
  if (!app) return;
  const $ = id => document.getElementById(id);
  const card = app.querySelector(".timer-card");
  const KEY = "lostudyla-timer-" + app.dataset.user;
  const LIMITS = { focus: 180, short: 60, long: 90 };
  const NAMES = { focus: "Focus session", short: "Short break", long: "Long break" };
  const form = $("durations");
  let audio = null, saving = false, ticker = 0;

  const state = {
    mode: "focus", durations: { focus: 25, short: 5, long: 15 },
    endsAt: null, left: null, total: null, subject: "", sound: true,
    rounds: 0, unsaved: []
  };
  try { Object.assign(state, JSON.parse(localStorage.getItem(KEY) || "{}")); } catch (e) {}

  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {} };
  const full = () => state.total || state.durations[state.mode] * 60;
  const remaining = () => {
    if (state.endsAt) return Math.max(0, Math.ceil((state.endsAt - Date.now()) / 1000));
    return state.left === null ? full() : state.left;
  };
  const say = (text, error) => {
    $("status").textContent = text;
    $("status").classList.toggle("error", Boolean(error));
  };

  function render() {
    const left = remaining(), running = Boolean(state.endsAt);
    const clock = String(Math.floor(left / 60)).padStart(2, "0") + ":" + String(left % 60).padStart(2, "0");
    $("clock").textContent = clock;
    $("dial-progress").style.strokeDashoffset = String(100 - (left / full()) * 100);
    $("mode-label").textContent = NAMES[state.mode];
    $("hint").textContent = running ? "Press Space to pause" : state.left !== null ? "Paused" : "Press Start or Space";
    $("toggle-label").textContent = running ? "Pause"
      : state.left !== null ? "Resume" : state.mode === "focus" ? "Start focus" : "Start break";
    card.classList.toggle("running", running);
    card.dataset.mode = state.mode;
    app.querySelectorAll("[data-set-mode]").forEach(b =>
      b.setAttribute("aria-pressed", String(b.dataset.setMode === state.mode)));
    app.querySelectorAll("[data-minutes]").forEach(el => el.textContent = state.durations[el.dataset.minutes]);
    $("retry").hidden = state.unsaved.length === 0;
    document.title = running ? clock + " · " + NAMES[state.mode] : "FocusFlow timer | LOSTUDYLA";
  }

  function chime() {
    if (!state.sound) return;
    try {
      audio = audio || new AudioContext();
      [523, 659, 784].forEach((note, i) => {
        const osc = audio.createOscillator(), gain = audio.createGain(), at = audio.currentTime + i * 0.18;
        osc.frequency.value = note;
        gain.gain.setValueAtTime(0.18, at);
        gain.gain.exponentialRampToValueAtTime(0.001, at + 0.5);
        osc.connect(gain).connect(audio.destination);
        osc.start(at); osc.stop(at + 0.5);
      });
    } catch (e) {}
  }

  function updateStats(stats) {
    $("today-count").textContent = stats.today_count;
    $("today-minutes").textContent = stats.today_minutes;
    $("total-count").textContent = stats.total_count;
    $("total-minutes").textContent = stats.total_minutes;
    const percent = Math.min(100, Math.round(stats.today_minutes / Number($("goal-ring").dataset.goal) * 100));
    $("goal-ring").style.setProperty("--p", percent);
    $("goal-percent").textContent = percent + "%";
  }

  // Finished sessions stay queued until the server confirms them. Each has a
  // token, so sending one twice still records it once.
  async function flush() {
    if (saving || !state.unsaved.length) return;
    saving = true;
    try {
      while (state.unsaved.length) {
        const entry = state.unsaved[0];
        const response = await fetch(app.dataset.save, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": app.dataset.csrf },
          body: JSON.stringify(entry)
        });
        const result = await response.json().catch(() => ({}));
        if (!response.ok || !result.success) throw new Error(result.message || "The server did not respond.");
        state.unsaved.shift();
        persist();
        updateStats(result.stats);
        say("Session saved. Nice work.");
      }
    } catch (error) {
      say("Not saved yet: " + error.message, true);
    } finally {
      saving = false;
      render();
    }
  }

  function setMode(mode) {
    state.mode = mode; state.endsAt = null; state.left = null; state.total = null;
    persist(); render();
  }

  function complete() {
    const finished = state.mode, minutes = Math.round(full() / 60), endedAt = state.endsAt;
    if (finished === "focus") {
      state.rounds += 1;
      state.unsaved.push({
        duration_minutes: minutes, subject: state.subject,
        // same countdown, same token: two open tabs still record it once
        client_token: "t" + endedAt
      });
    }
    setMode(finished === "focus" ? (state.rounds % 4 === 0 ? "long" : "short") : "focus");
    say(finished === "focus" ? "Focus session complete. Saving…" : "Break over. Ready for the next round?");
    chime();
    flush();
  }

  function sync() {
    // Another tab may have already completed this countdown.
    if (state.endsAt && remaining() === 0) complete(); else render();
  }

  function start() {
    state.total = full();
    state.endsAt = Date.now() + remaining() * 1000;
    state.left = null;
    if (state.sound && !audio) { try { audio = new AudioContext(); } catch (e) {} }
    say("");
    persist(); render();
  }
  function pause() {
    const left = remaining();
    state.endsAt = null; state.left = left;
    persist(); render();
  }
  const toggle = () => state.endsAt ? pause() : start();

  $("toggle").addEventListener("click", toggle);
  $("reset").addEventListener("click", () => { setMode(state.mode); say("Timer reset."); });
  $("skip").addEventListener("click", () => { setMode(state.mode === "focus" ? "short" : "focus"); say("Skipped. Nothing was recorded."); });
  $("retry").addEventListener("click", flush);
  app.querySelectorAll("[data-set-mode]").forEach(b => b.addEventListener("click", () => { setMode(b.dataset.setMode); say(""); }));

  form.addEventListener("submit", event => {
    event.preventDefault();
    const next = {};
    for (const name of Object.keys(LIMITS)) {
      const value = Number(form.elements[name].value);
      if (!Number.isInteger(value) || value < 1 || value > LIMITS[name]) {
        say("Use whole minutes: focus 1 to 180, short 1 to 60, long 1 to 90.", true);
        return;
      }
      next[name] = value;
    }
    state.durations = next;
    setMode(state.mode);
    say("Durations saved.");
  });

  $("subject").value = state.subject;
  $("subject").addEventListener("input", event => { state.subject = event.target.value.slice(0, 100); persist(); });
  Object.keys(LIMITS).forEach(name => form.elements[name].value = state.durations[name]);

  function labelSound() {
    $("sound").setAttribute("aria-pressed", String(state.sound));
    $("sound").querySelector("span").textContent = state.sound ? "Sound on" : "Sound off";
  }
  $("sound").addEventListener("click", () => { state.sound = !state.sound; persist(); labelSound(); });
  $("fullscreen").addEventListener("click", () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else card.requestFullscreen().catch(() => say("Full screen is not available here.", true));
  });

  document.addEventListener("keydown", event => {
    if (event.target.closest("input, textarea, select, button, a, summary, dialog") ||
        event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.code === "Space") { event.preventDefault(); toggle(); }
    if (event.key.toLowerCase() === "r") setMode(state.mode);
  });
  window.addEventListener("storage", event => {
    if (event.key === KEY && event.newValue) { Object.assign(state, JSON.parse(event.newValue)); render(); }
  });
  window.addEventListener("online", flush);
  document.addEventListener("visibilitychange", sync);

  labelSound();
  sync();
  flush();
  ticker = window.setInterval(sync, 250);
})();
