/**
 * The only module that talks to the backend. Swap or extend it without touching any component.
 * Endpoints and base URL come from config.js / Settings. In demo mode every call is answered by mockApi.js.
 */
import { CONFIG } from "../config.js";
import * as store from "../state/store.js";
import * as mock from "./mockApi.js";

// Our own error type. It remembers if the problem was the network or the server.
export class ApiError extends Error {
  constructor(message, { status = 0, network = false } = {}) {
    super(message);
    this.status = status;
    this.network = network;
  }
}

const base = () => store.get().prefs.apiBase.replace(/\/+$/, "");
const isMock = () => store.get().prefs.mock;

// Sends a request to the backend and returns the JSON. It gives a clear error
// if the backend is not running.
async function http(path, { method = "GET", body, signal } = {}) {
  let res;
  try {
    res = await fetch(base() + path, {
      method, signal,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch (err) {
    if (err.name === "AbortError") throw err;
    throw new ApiError(`Cannot reach the backend at ${base()}. Is the FastAPI server running?`, { network: true });
  }
  if (!res.ok) {
    let detail = "";
    try { const j = await res.json(); detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j); } catch { /* not JSON */ }
    throw new ApiError(detail || `The backend answered ${res.status} ${res.statusText}.`, { status: res.status });
  }
  return res.json();
}

// The three things the UI asks the backend: list of systems, list of questions
// and run a question.
export const ragApi = {
  // Gets the names of the available systems.
  /** -> string[] of pipeline names */
  async listArchitectures(signal) {
    if (isMock()) return mock.listArchitectures();
    const data = await http(CONFIG.ENDPOINTS.architectures, { signal });
    return data.architectures || [];
  },

  // Gets the gold questions, which are used as suggestions on the empty chat.
  /** -> array of gold questions (only used to suggest prompts) */
  async listQuestions(signal) {
    if (isMock()) return [];
    return http(CONFIG.ENDPOINTS.questions, { signal });
  },

  // Sends the question to the backend with the chosen architectures.
  // We always send the list, because without it the backend would run all 18 and cost money.
  /**
   * Run one question through the selected architectures.
   * ALWAYS pass an explicit list: the backend runs every pipeline (and spends API credit) when it is omitted.
   * -> { [arch]: { answer, citations[], trace{}, latency_s, total_tokens } }
   */
  async query({ query, architectures, signal }) {
    if (!architectures?.length) throw new ApiError("Pick at least one RAG model first.");
    if (isMock()) return mock.query({ query, architectures, signal });
    return http(CONFIG.ENDPOINTS.query, { method: "POST", body: { query, architectures }, signal });
  },

  // Streaming version. It is not used now because the backend sends the whole answer at once.
  /**
   * Optional streaming variant, used only when CONFIG.STREAM_ENDPOINT is set (see the contract in config.js).
   * Calls onDelta(arch, text) for partial text and resolves with the same shape as query().
   */
  async queryStream({ query, architectures, signal, onDelta }) {
    let res;
    try {
      res = await fetch(base() + CONFIG.STREAM_ENDPOINT, {
        method: "POST", signal, headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, architectures }),
      });
    } catch (err) {
      if (err.name === "AbortError") throw err;
      throw new ApiError(`Cannot reach the backend at ${base()}.`, { network: true });
    }
    if (!res.ok || !res.body) throw new ApiError(`The streaming route answered ${res.status}.`, { status: res.status });
    const results = {};
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    const handle = (line) => {
      if (!line.trim()) return;
      const evt = JSON.parse(line);
      if (evt.type === "delta") onDelta?.(evt.arch, evt.text);
      else if (evt.type === "result") results[evt.arch] = evt.data;
    };
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const lines = buf.split("\n");
      buf = lines.pop();
      lines.forEach(handle);
    }
    handle(buf);
    return results;
  },
};

export const canStream = () => !!CONFIG.STREAM_ENDPOINT && !isMock();
