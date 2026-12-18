/** ChatPage: sidebar + top bar (model selector) + stage (empty state or history) + composer. */
import { h, icon } from "../lib/dom.js";
import { CONFIG, archInfo } from "../config.js";
import * as store from "../state/store.js";
import * as chat from "../state/chatController.js";
import { Sidebar } from "../components/Sidebar.js";
import { ModelSelector } from "../components/ModelSelector.js";
import { ChatHistory } from "../components/ChatHistory.js";
import { InputBox } from "../components/InputBox.js";
import { EmptyStateGraphic } from "../components/EmptyStateGraphic.js";
import { openSettings } from "../components/SettingsModal.js";

// The chat screen. It joins the sidebar, the model selector, the messages and the input box.
export function ChatPage({ sessionId }) {
  if (sessionId && store.getSession(sessionId)) store.setActive(sessionId);
  else if (sessionId) history.replaceState(null, "", "#/chat");

  let stage = null;       // { mode: "empty" | "history", destroy }
  const stageHost = h("div", { class: "stage" });

  const selection = () => store.getSession() || { archs: [store.get().prefs.lastArchs[0] || CONFIG.DEFAULT_ARCH], compare: false };

  // When the model or compare is changed, the choice is saved in the chat.
  // If there is no chat yet, one is created first.
  const selector = ModelSelector({
    getSession: selection,
    onChange: (archs, compare) => {
      // no session yet: create one now, otherwise the choice (compare on/off, picked models) has nowhere to live
      const s = store.getSession() || store.createSession();
      if (location.hash !== "#/chat/" + s.id) history.replaceState(null, "", "#/chat/" + s.id);
      store.setSelection(s.id, archs, compare);
      selector.refresh(); paintNotice();
    },
  });

  const input = InputBox({
    onSend: (text) => doSend(text),
    onStop: () => { const s = store.getSession(); if (s) chat.stop(s.id); },
  });

  const sidebar = Sidebar({
    onNew: () => {
      const s = store.getSession();
      if (!s || s.messages.length) store.createSession();
      closeMenu(); input.focus();
    },
    onSelect: (id) => { store.setActive(id); closeMenu(); },
    onOpenSettings: openSettings,
    onClose: () => closeMenu(),
  });

  const scrim = h("div", { class: "scrim", onClick: () => closeMenu() });
  const el = h("div", { class: "chat-shell" },
    sidebar.el, scrim,
    h("main", { class: "chat-main" },
      h("header", { class: "topbar" },
        h("button", { class: "icon-btn menu-btn", type: "button", "aria-label": "Open menu", onClick: () => el.classList.add("sb-open") }, icon("menu")),
        selector.el,
        h("span", { class: "grow" }),
        h("a", { class: "pill", href: "#/" }, icon("home", 16), h("span", { class: "hide-sm" }, "Home"))),
      stageHost,
      h("div", { class: "composer" }, input.el)));

  const closeMenu = () => el.classList.remove("sb-open");

  // Sends the typed question. If no chat is open, a new one is made.
  async function doSend(text) {
    let s = store.getSession();
    if (!s) s = store.createSession();
    if (location.hash !== "#/chat/" + s.id) history.replaceState(null, "", "#/chat/" + s.id);
    chat.send(s.id, text);
  }

  // Shows either the empty screen with suggestions or the list of messages.
  function paintStage() {
    const s = store.getSession();
    const mode = s && s.messages.length ? "history" : "empty";
    // the suggestion cards depend on /questions, which arrives after first paint: include its size in the key
    const key = mode + ":" + (s?.id || "") + ":" + (mode === "empty" ? store.get().questions.length : "");
    if (stage && stage.key === key) return;
    stage?.destroy();
    stageHost.replaceChildren();
    if (mode === "history") {
      const hist = ChatHistory({ sessionId: s.id, onRetry: (mid) => chat.retry(s.id, mid) });
      stageHost.append(hist.el);
      stage = { key, destroy: hist.destroy };
    } else {
      const empty = EmptyStateGraphic({ questions: store.get().questions, onPick: (t) => doSend(t) });
      stageHost.append(empty.el);
      stage = { key, destroy: empty.destroy };
    }
    if (s) history.replaceState(null, "", "#/chat/" + s.id);
  }

  // Changes the send button to Stop while a question is running.
  function paintBusy() {
    const s = store.getSession();
    input.setBusy(!!s && chat.isBusy(s.id));
  }

  // Shows a small note under the input, for example that comparing runs the LLM calls many times.
  function paintNotice() {
    const { prefs, apiStatus } = store.get();
    const sel = selection();
    const parts = [];
    if (apiStatus === "demo") parts.push("Demo mode: answers are placeholders.");
    if (sel.compare && sel.archs.length > 1) parts.push(`Comparing ${sel.archs.length} models runs ${sel.archs.length}× the LLM calls.`);
    else parts.push(`${archInfo(sel.archs[0]).label} answers from the indexed filings only.`);
    input.setNotice(parts.join(" "));
  }

  // These watch for changes so the screen updates by itself.
  const offs = [
    store.on("active", () => { paintStage(); paintBusy(); selector.refresh(); paintNotice(); }),
    store.on("sessions", () => { paintStage(); selector.refresh(); }),
    store.on("api", () => { paintStage(); paintBusy(); paintNotice(); }),
    store.on("prefs", paintNotice),
  ];
  // the first message turns an empty session into a conversation
  offs.push(store.on("message", ({ added }) => { if (added) paintStage(); }));

  paintStage(); paintBusy(); paintNotice();
  setTimeout(() => input.focus(), 50);

  return {
    el,
    destroy() { offs.forEach((f) => f()); stage?.destroy(); sidebar.destroy(); selector.close(); },
  };
}
