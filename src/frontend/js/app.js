// GitOps Dashboard: browser logic.
//
// Every few seconds the page asks the backend what is running and shows:
//   * the message, colour and version (the values you change in Git),
//   * every pod that answered recently, so a rolling update is visible,
//   * a log of changes noticed while this tab was open.
//
// Text from the server is only ever written with textContent, never innerHTML.
//
// Tip: open the page with ?poll=1 to poll every second (allowed range 0.25 to 30).

const params = new URLSearchParams(window.location.search);
const requested = parseFloat(params.get("poll"));
const POLL_SECONDS = Math.min(Math.max(requested, 0.25), 30) || 3;

const POLL_MS = POLL_SECONDS * 1000;
const SILENT_AFTER_MS = POLL_MS * 4;  // no answer for this long: the pod is marked silent
const FORGET_AFTER_MS = POLL_MS * 15; // no answer for this long: the pod leaves the list
const REQUEST_TIMEOUT_MS = 4000;
const SAMPLES_PER_POLL = 5;           // parallel requests; each new connection can reach a different pod
const WARMUP_CYCLES = 2;              // the first polls only discover pods; they log nothing
const MAX_EVENTS = 40;
const THEMES = ["indigo", "emerald", "amber", "rose", "slate"];

const FALLBACK_CONFIG = {
  environment: "Environment unknown",
  banner_message: "The app did not send a message.",
  theme: "slate",
  revision: "none",
};

const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const byId = (id) => document.getElementById(id);

const dom = {
  banner: byId("banner"),
  version: byId("hero-version"),
  versionNote: byId("version-note"),
  envChip: byId("env-chip"),
  statusDot: byId("status-dot"),
  statusText: byId("status-text"),
  podList: byId("pod-list"),
  podCount: byId("pod-count"),
  podEmpty: byId("pod-empty"),
  eventList: byId("event-list"),
  eventEmpty: byId("event-empty"),
  relVersion: byId("rel-version"),
  relCommit: byId("rel-commit"),
  relBuilt: byId("rel-built"),
  relNamespace: byId("rel-namespace"),
  relPython: byId("rel-python"),
  liveness: byId("liveness"),
  livenessNote: byId("liveness-note"),
  readiness: byId("readiness"),
  readinessNote: byId("readiness-note"),
};

const state = {
  pods: new Map(),      // pod name -> what we know about that pod
  config: null,         // the ConfigMap values shown in the banner right now
  release: null,        // { pod, mixed }: the newest version running, and whether versions are mixed
  settledVersion: null, // the version every pod agreed on last time
  shownVersion: null,
  connection: "connecting",
  cycles: 0,
  events: [],
  polling: false,
  timer: null,
};

// ---- Small helpers ------------------------------------------------------------------

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// "gitops-dashboard-7d9c5f6b8-x2k4q" -> "7d9c5f6b8-x2k4q"
function shortName(podName) {
  const parts = podName.split("-");
  return parts.length > 3 ? parts.slice(-2).join("-") : podName;
}

function truncate(text, limit) {
  return text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
}

function duration(ms) {
  const seconds = Math.max(0, Math.round(ms / 1000));
  return seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

function compareVersions(a, b) {
  const left = String(a).split(/[.-]/).map((part) => parseInt(part, 10) || 0);
  const right = String(b).split(/[.-]/).map((part) => parseInt(part, 10) || 0);
  for (let i = 0; i < Math.max(left.length, right.length); i += 1) {
    const diff = (left[i] || 0) - (right[i] || 0);
    if (diff !== 0) return diff;
  }
  return 0;
}

// A short, one-time movement that says "this just changed". Skipped for people who ask for less motion.
function announce(node) {
  if (reduceMotion.matches || !node.animate) return;
  node.animate(
    [
      { opacity: 0.15, transform: "translateY(0.25em)" },
      { opacity: 1, transform: "none" },
    ],
    { duration: 650, easing: "ease-out" },
  );
}

async function getJson(url) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const response = await fetch(url, { cache: "no-store", signal: controller.signal });
    let body = null;
    try {
      body = await response.json();
    } catch {
      // The answer was not JSON. That is fine: the status code still tells the story.
    }
    return { ok: response.ok, status: response.status, body };
  } finally {
    clearTimeout(timer);
  }
}

// ---- Change log ---------------------------------------------------------------------

function addEvent(kind, message) {
  state.events.unshift({ kind, message, at: new Date() });
  state.events.length = Math.min(state.events.length, MAX_EVENTS);
  renderEvents();
}

function renderEvents() {
  const items = state.events.map((event) => {
    const item = el("li", "event");
    item.dataset.kind = event.kind;
    const time = el("time", "", event.at.toLocaleTimeString([], { hour12: false }));
    time.dateTime = event.at.toISOString();
    item.append(time, el("p", "", event.message));
    return item;
  });
  dom.eventList.replaceChildren(...items);
  dom.eventEmpty.hidden = items.length > 0;
}

// ---- Connection state ---------------------------------------------------------------

function setConnection(next) {
  if (state.connection === next) return;
  const previous = state.connection;
  state.connection = next;
  dom.statusDot.dataset.state = next;
  dom.statusText.textContent = { live: "Live", offline: "Offline, retrying", connecting: "Connecting" }[next];
  if (state.cycles < WARMUP_CYCLES) return;
  if (next === "offline") addEvent("connection", "Lost the connection to the app. Retrying.");
  if (next === "live" && previous === "offline") addEvent("connection", "The connection to the app is back.");
}

// ---- Learning what is running -------------------------------------------------------

function ingest(info, now, quiet) {
  const name = info.pod.name;
  const config = info.config || FALLBACK_CONFIG;
  let pod = state.pods.get(name);

  if (!pod) {
    pod = { name, firstSeen: now, configChangedAt: now, revision: config.revision, silent: false, row: null };
    state.pods.set(name, pod);
    if (!quiet) addEvent("pod", `New pod ${shortName(name)} started on version ${info.version}.`);
  } else if (pod.silent) {
    pod.silent = false;
    if (!quiet) addEvent("pod", `Pod ${shortName(name)} is answering again.`);
  }

  if (pod.revision !== config.revision) {
    pod.revision = config.revision;
    pod.configChangedAt = now; // this pod just picked up a new ConfigMap
  }

  pod.lastSeen = now;
  pod.version = info.version;
  pod.node = info.pod.node;
  pod.namespace = info.pod.namespace;
  pod.build = info.build;
  pod.python = info.runtime.python;
  pod.config = config;
  pod.requests = Math.max(pod.requests || 0, info.requests_served);
}

// Mark pods that stopped answering, and forget pods that are gone.
function sweep(now, quiet) {
  for (const pod of [...state.pods.values()]) {
    const idle = now - pod.lastSeen;
    if (idle > FORGET_AFTER_MS) {
      if (!pod.silent && !quiet) addEvent("pod", `Pod ${shortName(pod.name)} is gone (it ran version ${pod.version}).`);
      if (pod.row) pod.row.root.remove();
      state.pods.delete(pod.name);
    } else if (idle > SILENT_AFTER_MS && !pod.silent) {
      pod.silent = true;
      if (!quiet) addEvent("pod", `Pod ${shortName(pod.name)} stopped answering (it ran version ${pod.version}).`);
    }
  }
}

function servingPods() {
  return [...state.pods.values()].filter((pod) => !pod.silent);
}

// Decide what the banner and release panel should show, based on the pods that answer.
function reconcile(quiet) {
  const serving = servingPods();
  if (serving.length === 0) return;

  // Banner: show what the pod with the most recent config change reports. During the
  // short time Kubernetes needs to update every pod, this stops the text from flickering.
  const newest = serving.reduce((a, b) => (b.configChangedAt > a.configChangedAt ? b : a));
  if (!state.config || state.config.revision !== newest.config.revision) {
    applyConfig(newest.config, quiet || state.config === null);
  }

  // Version: show the highest version running. If versions differ, a rollout is under way.
  const top = serving.reduce((a, b) => (compareVersions(b.version, a.version) > 0 ? b : a));
  const mixed = new Set(serving.map((pod) => pod.version)).size > 1;
  if (!mixed) {
    if (state.settledVersion && state.settledVersion !== top.version && !quiet) {
      addEvent("release", `Release complete: every pod now runs ${top.version} (was ${state.settledVersion}).`);
    }
    state.settledVersion = top.version;
  }
  state.release = { pod: top, mixed };
}

function applyConfig(config, quiet) {
  const previous = state.config;
  state.config = config;

  document.documentElement.dataset.theme = THEMES.includes(config.theme) ? config.theme : "slate";
  dom.envChip.textContent = config.environment;
  dom.banner.textContent = config.banner_message;
  const length = config.banner_message.length;
  dom.banner.dataset.size = length > 110 ? "long" : length > 60 ? "medium" : "short";

  if (!previous || quiet) return;
  if (previous.theme !== config.theme) addEvent("config", `Theme changed from ${previous.theme} to ${config.theme}.`);
  if (previous.banner_message !== config.banner_message) {
    addEvent("config", `Banner message changed to "${truncate(config.banner_message, 80)}"`);
  }
  if (previous.environment !== config.environment) {
    addEvent("config", `Environment label changed from ${previous.environment} to ${config.environment}.`);
  }
  announce(dom.banner);
}

// ---- Drawing ------------------------------------------------------------------------

function createRow(pod) {
  const root = el("li", state.cycles >= WARMUP_CYCLES ? "pod is-new" : "pod");
  const mark = el("span", "pod-mark");
  mark.setAttribute("aria-hidden", "true");

  const row = {
    root,
    name: el("span", "pod-name"),
    time: el("span", "pod-time"),
    tag: el("span", "tag"),
    node: el("span"),
    revision: el("code"),
    requests: el("span"),
  };
  const meta = el("div", "pod-meta");
  meta.append(row.tag, row.node, row.revision, row.requests);
  root.append(mark, row.name, row.time, meta);

  pod.row = row;
  setTimeout(() => root.classList.remove("is-new"), 3000);
}

function updateRowTime(pod, now) {
  const idle = now - pod.lastSeen;
  pod.row.time.textContent = pod.silent
    ? `silent for ${duration(idle)}`
    : idle < 2000
      ? "answered just now"
      : `answered ${duration(idle)} ago`;
}

function updateRow(pod, now) {
  const row = pod.row;
  row.root.dataset.state = pod.silent ? "silent" : "serving";
  row.name.textContent = pod.name;
  row.tag.textContent = pod.version;
  row.node.textContent = `node ${pod.node}`;
  row.revision.textContent = `config ${pod.revision}`;
  row.requests.textContent = `${pod.requests} requests`;
  updateRowTime(pod, now);
}

function renderPods(now) {
  const pods = [...state.pods.values()].sort((a, b) => a.firstSeen - b.firstSeen || a.name.localeCompare(b.name));

  pods.forEach((pod, index) => {
    if (!pod.row) createRow(pod);
    updateRow(pod, now);
    // Only move a row when its position is wrong, so its "new pod" highlight is not restarted.
    if (dom.podList.children[index] !== pod.row.root) {
      dom.podList.insertBefore(pod.row.root, dom.podList.children[index] || null);
    }
  });

  const silent = pods.filter((pod) => pod.silent).length;
  const serving = pods.length - silent;
  dom.podCount.textContent =
    `${serving} ${serving === 1 ? "pod" : "pods"} answering` + (silent ? `, ${silent} silent` : "");
  dom.podEmpty.hidden = pods.length > 0;
}

function renderRelease() {
  if (!state.release) return;
  const { pod, mixed } = state.release;

  dom.version.textContent = pod.version;
  dom.version.dataset.size = pod.version.length > 8 ? "long" : "normal";
  dom.versionNote.textContent = mixed ? "Rolling update in progress" : "Running release";
  if (state.shownVersion && state.shownVersion !== pod.version) announce(dom.version);
  state.shownVersion = pod.version;

  dom.relVersion.textContent = pod.version;
  dom.relCommit.textContent = pod.build.commit;
  dom.relBuilt.textContent = pod.build.date;
  dom.relNamespace.textContent = pod.namespace;
  dom.relPython.textContent = pod.python;
  document.title = `GitOps Dashboard ${pod.version}`;
}

function showCheck(stateNode, noteNode, result, okText, failText) {
  if (result.status === "rejected") {
    stateNode.textContent = "No answer";
    stateNode.dataset.state = "bad";
    noteNode.textContent = "The app did not respond.";
    return;
  }
  const { ok, body } = result.value;
  stateNode.textContent = ok ? okText : failText;
  stateNode.dataset.state = ok ? "ok" : "bad";
  noteNode.textContent = body && body.pod ? `Answered by ${shortName(body.pod)}` : "";
}

async function checkHealth() {
  const [live, ready] = await Promise.allSettled([getJson("/healthz"), getJson("/readyz")]);
  showCheck(dom.liveness, dom.livenessNote, live, "Alive", "Not alive");
  showCheck(dom.readiness, dom.readinessNote, ready, "Ready", "Not ready");
}

// ---- Poll loop ----------------------------------------------------------------------

async function poll() {
  const samples = await Promise.allSettled(Array.from({ length: SAMPLES_PER_POLL }, () => getJson("/api/info")));
  const answers = samples
    .filter((sample) => sample.status === "fulfilled" && sample.value.ok && sample.value.body && sample.value.body.pod)
    .map((sample) => sample.value.body);
  const now = Date.now();

  if (answers.length === 0) {
    setConnection("offline"); // pods are not judged while we cannot reach any of them
    renderPods(now);
    return;
  }

  if (state.connection === "offline") {
    for (const pod of state.pods.values()) pod.lastSeen = now; // give every pod a fresh start
  }

  const quiet = state.cycles < WARMUP_CYCLES;
  setConnection("live");
  for (const info of answers) ingest(info, now, quiet);
  sweep(now, quiet);
  reconcile(quiet);
  state.cycles += 1;

  if (state.cycles === WARMUP_CYCLES && state.release) {
    const count = servingPods().length;
    addEvent("info", `Connected. ${count} ${count === 1 ? "pod is" : "pods are"} answering on version ${state.release.pod.version}.`);
  }

  renderRelease();
  renderPods(now);
  checkHealth();
}

async function loop() {
  clearTimeout(state.timer);
  if (!document.hidden && !state.polling) {
    state.polling = true;
    try {
      await poll();
    } catch (error) {
      console.error("Poll failed", error);
    } finally {
      state.polling = false;
    }
  }
  state.timer = setTimeout(loop, POLL_MS);
}

// Keep the "answered 3s ago" text moving between polls.
setInterval(() => {
  const now = Date.now();
  for (const pod of state.pods.values()) if (pod.row) updateRowTime(pod, now);
}, 1000);

// Polling pauses in a hidden tab. When the tab returns, give every pod a fresh start and poll at once.
document.addEventListener("visibilitychange", () => {
  if (document.hidden || state.polling) return;
  const now = Date.now();
  for (const pod of state.pods.values()) pod.lastSeen = now;
  loop();
});

renderEvents();
loop();
