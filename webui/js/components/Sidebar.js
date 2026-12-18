/** Sidebar: brand, new chat, searchable history grouped by day, backend status and settings. */
import { h, icon } from "../lib/dom.js";
import { CONFIG } from "../config.js";
import { dayBucket } from "../lib/format.js";
import * as store from "../state/store.js";
import { isBusy } from "../state/chatController.js";

const STATUS = {
  checking: { cls: "warn pulse", text: "Connecting…" },
  online: { cls: "ok", text: "Backend connected" },
  offline: { cls: "bad", text: "Backend offline" },
  demo: { cls: "warn", text: "Demo mode" },
};

// The left bar with the new chat button, the search, the old chats grouped by day,
// the backend status and the settings.
export function Sidebar({ onNew, onSelect, onOpenSettings, onClose }) {
  let filter = "";
  let armedDelete = null;
  const list = h("nav", { class: "sb-list", "aria-label": "Chat history" });
  const statusDot = h("span", { class: "dot" });
  const statusText = h("span", null);
  const statusBtn = h("button", { class: "sb-status", type: "button", onClick: onOpenSettings, title: "Connection settings" }, statusDot, statusText);

  const search = h("label", { class: "sb-search" }, icon("search", 16),
    h("input", { type: "search", placeholder: "Search chats", "aria-label": "Search chats",
      onInput: (e) => { filter = e.target.value.trim().toLowerCase(); paintList(); } }));

  const el = h("aside", { class: "sidebar" },
    h("div", { class: "sb-top" },
      h("a", { class: "brand", href: "#/", title: "Back to home" }, h("span", { class: "brand-mark" }), h("span", null, CONFIG.BRAND.short)),
      h("button", { class: "icon-btn sb-close", type: "button", "aria-label": "Close menu", onClick: onClose }, icon("x"))),
    h("button", { class: "pill pill-go sb-new", type: "button", onClick: onNew }, "New chat", h("span", { class: "go" }, icon("plus", 16))),
    search, list,
    h("div", { class: "sb-foot" }, statusBtn,
      h("button", { class: "icon-btn", type: "button", "aria-label": "Settings", onClick: onOpenSettings }, icon("settings"))));

  function paintList() {
    const { sessions, activeId } = store.get();
    list.replaceChildren();
    const shown = sessions.filter((s) => !filter || s.title.toLowerCase().includes(filter));
    if (!shown.length) {
      list.append(h("p", { class: "sb-empty" }, sessions.length ? "No chats match your search." : "Your conversations will appear here."));
      return;
    }
    let bucket = null;
    for (const s of shown.sort((a, b) => b.updatedAt - a.updatedAt)) {
      const b = dayBucket(s.updatedAt);
      if (b !== bucket) { list.append(h("div", { class: "sb-group" }, b)); bucket = b; }
      const armed = armedDelete === s.id;
      list.append(h("div", { class: "sb-item" + (s.id === activeId ? " active" : "") },
        h("button", { class: "sb-item-main", type: "button", onClick: () => onSelect(s.id), title: s.title },
          isBusy(s.id) ? h("span", { class: "dot pulse sb-busy", title: "Answering…" }) : null,
          h("span", { class: "sb-item-title" }, s.title)),
        h("button", {
          class: "icon-btn sb-del" + (armed ? " armed" : ""), type: "button", "aria-label": armed ? "Confirm delete" : "Delete chat",
          title: armed ? "Click again to delete" : "Delete chat",
          onClick: (e) => {
            e.stopPropagation();
            if (armed) { armedDelete = null; store.deleteSession(s.id); }
            else { armedDelete = s.id; paintList(); setTimeout(() => { if (armedDelete === s.id) { armedDelete = null; paintList(); } }, 2500); }
          },
        }, icon(armed ? "check" : "trash", 15))));
    }
  }

  function paintStatus() {
    const st = STATUS[store.get().apiStatus] || STATUS.checking;
    statusDot.className = "dot " + st.cls;
    statusText.textContent = st.text;
  }

  const offs = [store.on("sessions", paintList), store.on("active", paintList), store.on("api", () => { paintStatus(); paintList(); })];
  paintList(); paintStatus();
  return { el, destroy: () => offs.forEach((f) => f()) };
}
