/**
 * Application state: chat sessions, preferences, backend status. Sessions persist in localStorage so history
 * survives reloads and session switches. Components subscribe to narrow events instead of re-rendering everything:
 *   "sessions"  the list changed (created / deleted / renamed / new message)
 *   "active"    the active session changed
 *   "message"   one message changed ({sessionId, id})
 *   "prefs"     preferences changed
 *   "api"       backend status or architecture list changed
 */
import { CONFIG } from "../config.js";
import { uid } from "../lib/format.js";

// Name under which the chats are saved in the browser.
const LS_KEY = "rag-ui.v1";

// All the data of the app: the chats, the settings and the backend status.
const state = {
  sessions: [],
  activeId: null,
  prefs: { apiBase: CONFIG.API_BASE, mock: false, lastArchs: [CONFIG.DEFAULT_ARCH], lastCompare: false },
  archs: [],
  apiStatus: "checking", // checking | online | offline | demo
  questions: [],
};

const listeners = new Map();
// Lets a part of the page ask to be told when something changes.
export function on(type, fn) {
  if (!listeners.has(type)) listeners.set(type, new Set());
  listeners.get(type).add(fn);
  return () => listeners.get(type).delete(fn);
}
// Tells everyone who is listening that something changed.
function emit(type, payload) { (listeners.get(type) || []).forEach((fn) => fn(payload)); }

let saveTimer = null;
// Saves chats to the browser storage. It waits a little so it does not save on every small change.
function save() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    try {
      const sessions = state.sessions.map((s) => ({
        ...s,
        messages: s.messages.map(({ reveal, ...m }) => m),
      }));
      localStorage.setItem(LS_KEY, JSON.stringify({ sessions, activeId: state.activeId, prefs: state.prefs }));
    } catch { /* storage full or blocked: the UI still works for this page load */ }
  }, 350);
}

// Loads the saved chats when the page opens.
// The address can set ?api= for the backend and ?mock=1 for demo mode.
export function load() {
  try {
    const raw = JSON.parse(localStorage.getItem(LS_KEY) || "null");
    if (raw) {
      state.sessions = (raw.sessions || []).map((s) => ({
        ...s,
        messages: (s.messages || []).map((m) =>
          m.status === "pending" || m.status === "streaming"
            ? { ...m, status: "error", error: "This request was interrupted by a page reload." }
            : m
        ),
      }));
      state.activeId = raw.activeId;
      state.prefs = { ...state.prefs, ...(raw.prefs || {}) };
    }
  } catch { /* corrupt storage: start fresh */ }
  const q = new URLSearchParams(location.search);
  if (q.has("mock")) state.prefs.mock = q.get("mock") !== "0";
  if (q.has("api")) state.prefs.apiBase = q.get("api");
}

export const get = () => state;
export const getSession = (id = state.activeId) => state.sessions.find((s) => s.id === id) || null;
export const getMessage = (sid, mid) => getSession(sid)?.messages.find((m) => m.id === mid) || null;

// Starts a new chat. It begins with one model, because compare mode costs more.
export function createSession() {
  const s = {
    id: uid(), title: "New chat", createdAt: Date.now(), updatedAt: Date.now(),
    // new chats start with ONE model: comparing multiplies LLM calls (and cost), so it is always opted into per chat
    archs: [state.prefs.lastArchs[0] || CONFIG.DEFAULT_ARCH], compare: false, messages: [],
  };
  state.sessions.unshift(s);
  state.activeId = s.id;
  emit("sessions"); emit("active", s.id); save();
  return s;
}

// Opens a chat with the chosen model. An empty chat is reused.
/** Open a chat whose model is `arch`: reuses the active chat if it is still empty, otherwise starts a new one. */
export function startChatWith(arch) {
  setPrefs({ lastArchs: [arch], lastCompare: false });
  const s = getSession();
  if (s && !s.messages.length) setSelection(s.id, [arch], false);
  else createSession();
}

export function setActive(id) {
  if (!getSession(id) || state.activeId === id) return;
  state.activeId = id;
  emit("active", id); save();
}

// Deletes one chat.
export function deleteSession(id) {
  const idx = state.sessions.findIndex((s) => s.id === id);
  if (idx < 0) return;
  state.sessions.splice(idx, 1);
  if (state.activeId === id) state.activeId = state.sessions[0]?.id ?? null;
  emit("sessions"); emit("active", state.activeId); save();
}

export function clearAll() {
  state.sessions = []; state.activeId = null;
  emit("sessions"); emit("active", null); save();
}

export function renameSession(id, title) {
  const s = getSession(id);
  if (!s) return;
  s.title = title; emit("sessions"); save();
}

// Saves which models are picked and whether compare mode is on.
export function setSelection(id, archs, compare) {
  const s = getSession(id);
  if (!s) return;
  s.archs = archs; s.compare = compare;
  state.prefs.lastArchs = archs; state.prefs.lastCompare = compare;
  emit("sessions"); emit("prefs"); save();
}

// Adds a message to a chat. The first question becomes the chat title.
export function addMessage(sid, msg) {
  const s = getSession(sid);
  if (!s) return;
  s.messages.push(msg); s.updatedAt = Date.now();
  if (s.title === "New chat" && msg.role === "user") s.title = msg.content.length > 46 ? msg.content.slice(0, 45) + "…" : msg.content;
  emit("sessions"); emit("message", { sessionId: sid, id: msg.id, added: true }); save();
}

// Changes part of a message, for example its status or its answer.
export function patchMessage(sid, mid, patch) {
  const m = getMessage(sid, mid);
  if (!m) return;
  Object.assign(m, patch);
  emit("message", { sessionId: sid, id: mid }); save();
}

export function removeMessagesFrom(sid, mid) {
  const s = getSession(sid);
  if (!s) return;
  const idx = s.messages.findIndex((m) => m.id === mid);
  if (idx >= 0) s.messages.splice(idx);
  emit("sessions"); emit("active", sid); save();
}

export function setPrefs(patch) { Object.assign(state.prefs, patch); emit("prefs"); save(); }
export function setApi(patch) { Object.assign(state, patch); emit("api"); }
