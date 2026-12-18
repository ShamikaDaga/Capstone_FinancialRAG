/**
 * ChatHistory: the scrolling message list for one session. Patches single bubbles in place while an answer streams
 * and keeps the view pinned to the bottom unless the reader has scrolled up.
 */
import { h, icon } from "../lib/dom.js";
import { MessageBubble } from "./MessageBubble.js";
import * as store from "../state/store.js";

// The list of messages. It updates one message at a time and keeps the view at
// the bottom unless the user scrolled up.
export function ChatHistory({ sessionId, onRetry }) {
  const inner = h("div", { class: "ch-inner" });
  const jump = h("button", { class: "pill jump hidden", type: "button", onClick: () => scrollToEnd(true) }, icon("chevron", 16), "Latest");
  const el = h("div", { class: "chat-history", role: "log", "aria-live": "polite" }, inner);
  const wrap = h("div", { class: "ch-wrap" }, el, jump);
  const bubbles = new Map();
  let stick = true;

  const nearEnd = () => el.scrollHeight - el.scrollTop - el.clientHeight < 140;
  function scrollToEnd(force) {
    if (force || stick) requestAnimationFrame(() => { el.scrollTop = el.scrollHeight; });
    if (force) { stick = true; jump.classList.add("hidden"); }
  }
  el.addEventListener("scroll", () => {
    stick = nearEnd();
    jump.classList.toggle("hidden", stick);
  }, { passive: true });

  function add(msg) {
    const b = MessageBubble(msg, { onRetry: (mid) => onRetry(mid) });
    bubbles.set(msg.id, b);
    inner.append(b.el);
  }

  const session = store.getSession(sessionId);
  session.messages.forEach(add);
  scrollToEnd(true);

  const off = store.on("message", ({ sessionId: sid, id }) => {
    if (sid !== sessionId) return;
    const msg = store.getMessage(sid, id);
    if (!msg) return;
    if (!bubbles.has(id)) { add(msg); scrollToEnd(msg.role === "user"); }
    else { bubbles.get(id).update(msg); scrollToEnd(false); }
  });

  return {
    el: wrap,
    destroy() { off(); bubbles.forEach((b) => b.destroy()); bubbles.clear(); },
  };
}
