/** SettingsModal: where the backend URL is entered at runtime, demo mode is toggled, and history is cleared. */
import { h } from "../lib/dom.js";
import { toast } from "../lib/dom.js";
import * as store from "../state/store.js";
import { connect } from "../state/chatController.js";
import { ragApi } from "../api/ragApi.js";

// The settings window. Here we set the backend address, turn on demo mode, or delete all chats.
export function openSettings() {
  const prefs = store.get().prefs;
  let mock = prefs.mock;

  const url = h("input", { class: "input", id: "s-url", type: "url", value: prefs.apiBase, spellcheck: "false", placeholder: "http://127.0.0.1:8000/api" });
  const result = h("p", { class: "test-result", role: "status" });
  const toggle = h("button", { class: "toggle", type: "button", role: "switch", "aria-checked": String(mock), "aria-label": "Demo mode",
    onClick: () => { mock = !mock; toggle.setAttribute("aria-checked", String(mock)); url.disabled = mock; } });
  url.disabled = mock;

  const close = () => { wrap.remove(); document.removeEventListener("keydown", onKey); };
  const onKey = (e) => { if (e.key === "Escape") close(); };

  async function test() {
    result.className = "test-result"; result.textContent = "Testing…";
    const before = { ...store.get().prefs };
    store.setPrefs({ apiBase: url.value.trim() || before.apiBase, mock });
    try {
      const archs = await ragApi.listArchitectures();
      result.className = "test-result ok";
      result.textContent = `Connected: ${archs.length} pipelines available.`;
    } catch (e) {
      result.className = "test-result bad"; result.textContent = e.message;
    } finally { store.setPrefs(before); }
  }

  async function save() {
    store.setPrefs({ apiBase: (url.value.trim() || prefs.apiBase).replace(/\/+$/, ""), mock });
    close();
    const ok = await connect();
    if (ok === true) toast(mock ? "Demo mode on: answers are placeholders." : "Connected to the backend.");
    else toast(ok.message || "Could not reach the backend.", "error", 5000);
  }

  const wrap = h("div", { class: "modal-wrap", onPointerdown: (e) => { if (e.target === wrap) close(); } },
    h("div", { class: "modal", role: "dialog", "aria-modal": "true", "aria-labelledby": "s-title" },
      h("h2", { id: "s-title" }, "Connection"),
      h("p", { class: "muted" }, "Point the interface at your FastAPI backend. Nothing here changes the backend itself."),
      h("div", { class: "field" }, h("label", { for: "s-url" }, "API base URL (including /api)"), url),
      h("div", { class: "switch" }, h("div", null, h("p", null, "Demo mode"), h("small", null, "Placeholder answers, no backend and no API cost.")), toggle),
      result,
      h("div", { class: "modal-actions" },
        h("button", { class: "pill", type: "button", onClick: () => {
          if (confirm("Delete every saved chat in this browser?")) { store.clearAll(); toast("History cleared."); }
        } }, "Clear history"),
        h("button", { class: "pill", type: "button", onClick: test }, "Test connection"),
        h("button", { class: "pill primary-fill", type: "button", onClick: save }, "Save"))));

  document.body.append(wrap);
  document.addEventListener("keydown", onKey);
  url.focus();
}
