/**
 * Runs a question end to end: optimistic user message, pending assistant message, request (abortable),
 * progressive reveal of the answer, and error / stop handling. Per-session, so switching chats mid-request is safe.
 */
import * as store from "./store.js";
import { ragApi, canStream, ApiError } from "../api/ragApi.js";
import { uid } from "../lib/format.js";

// Keeps track of the questions that are running now, one for each chat.
const running = new Map(); // sessionId -> { abort, raf, messageId, finish }

export const isBusy = (sid) => running.has(sid);

// Sends a question. It adds the user message and an empty answer message, then runs it.
export async function send(sid, text) {
  const session = store.getSession(sid);
  const query = text.trim();
  if (!session || !query || isBusy(sid)) return;
  const archs = [...session.archs];

  store.addMessage(sid, { id: uid(), role: "user", content: query, ts: Date.now() });
  const reply = { id: uid(), role: "assistant", query, archs, status: "pending", results: {}, ts: Date.now(), startedAt: Date.now() };
  store.addMessage(sid, reply);
  await run(sid, reply.id, query, archs);
}

// Runs the same question again after an error or a stop.
/** Re-run the question behind an assistant message (after an error, a stop, or to regenerate). */
export async function retry(sid, assistantId) {
  const session = store.getSession(sid);
  const msg = store.getMessage(sid, assistantId);
  if (!session || !msg || isBusy(sid)) return;
  const archs = msg.archs?.length ? msg.archs : session.archs;
  store.patchMessage(sid, assistantId, { status: "pending", error: null, results: {}, startedAt: Date.now(), reveal: undefined });
  await run(sid, assistantId, msg.query, archs);
}

// Stops a running question.
export function stop(sid) {
  const job = running.get(sid);
  if (!job) return;
  if (job.finish) job.finish(); // answer is already arriving: show it in full instead of discarding it
  else job.abort.abort();
}

// Does the real work. Calls the backend, shows the answer, and handles errors and stop.
async function run(sid, mid, query, archs) {
  const abort = new AbortController();
  const job = { abort, raf: 0, finish: null };
  running.set(sid, job);
  store.setApi({}); // let the sidebar / input refresh their busy state
  try {
    let results;
    if (canStream()) {
      const partial = {};
      results = await ragApi.queryStream({
        query, architectures: archs, signal: abort.signal,
        onDelta: (arch, text) => {
          partial[arch] = { ...(partial[arch] || { citations: [], trace: {} }), answer: (partial[arch]?.answer || "") + text };
          store.patchMessage(sid, mid, { status: "streaming", results: { ...partial } });
        },
      });
      store.patchMessage(sid, mid, { status: "done", results });
    } else {
      results = await ragApi.query({ query, architectures: archs, signal: abort.signal });
      await reveal(sid, mid, results, job);
    }
    if (store.get().apiStatus !== "demo") store.setApi({ apiStatus: "online" });
  } catch (err) {
    if (err.name === "AbortError") {
      store.patchMessage(sid, mid, { status: "stopped" });
    } else {
      if (err instanceof ApiError && err.network) store.setApi({ apiStatus: "offline" });
      store.patchMessage(sid, mid, { status: "error", error: err.message || "Something went wrong." });
    }
  } finally {
    cancelAnimationFrame(job.raf);
    running.delete(sid);
    store.setApi({});
  }
}

// The backend sends the whole answer at once, so we type it out slowly to look like streaming.
/** The backend returns the full answer in one go, so type it out for a streaming feel (≈2 s at most). */
function reveal(sid, mid, results, job) {
  return new Promise((resolve) => {
    const longest = Math.max(1, ...Object.values(results).map((r) => (r.answer || "").length));
    const cps = Math.max(140, longest / 2.2);
    const t0 = performance.now();
    const done = () => {
      cancelAnimationFrame(job.raf);
      job.finish = null;
      store.patchMessage(sid, mid, { status: "done", results, reveal: undefined });
      resolve();
    };
    job.finish = done;
    store.patchMessage(sid, mid, { status: "streaming", results, reveal: 0 });
    const tick = (now) => {
      const n = Math.floor(((now - t0) / 1000) * cps);
      if (n >= longest) return done();
      store.patchMessage(sid, mid, { reveal: n });
      job.raf = requestAnimationFrame(tick);
    };
    job.raf = requestAnimationFrame(tick);
  });
}

// Checks if the backend is running and loads the list of systems and the questions.
/** Probe the backend once and (re)load the architecture list and suggestion prompts. */
export async function connect() {
  const { prefs } = store.get();
  store.setApi({ apiStatus: "checking" });
  try {
    const archs = await ragApi.listArchitectures();
    store.setApi({ archs, apiStatus: prefs.mock ? "demo" : "online" });
    ragApi.listQuestions().then((q) => store.setApi({ questions: Array.isArray(q) ? q : [] })).catch(() => {});
    return true;
  } catch (err) {
    store.setApi({ archs: [], apiStatus: "offline" });
    return err;
  }
}
