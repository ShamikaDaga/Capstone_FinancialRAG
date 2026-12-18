/** InputBox: auto-growing glass composer. Enter sends, Shift+Enter adds a line, the button turns into Stop while busy. */
import { h, icon } from "../lib/dom.js";

// The box where the question is typed. Enter sends it and Shift+Enter makes a new line.
export function InputBox({ onSend, onStop }) {
  let busy = false;
  const ta = h("textarea", {
    rows: 1, placeholder: matchMedia("(max-width: 640px)").matches ? "Ask about a filing…" : "Ask about an annual report, a BRSR disclosure or a regulator report…", "aria-label": "Your question", maxlength: 4000,
    onInput: () => { grow(); sync(); },
    onKeydown: (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); submit(); }
    },
  });
  const btn = h("button", { class: "send", type: "button", onClick: () => (busy ? onStop() : submit()) });
  const notice = h("p", { class: "ib-notice" });
  const el = h("form", { class: "input-box", onSubmit: (e) => e.preventDefault() },
    h("div", { class: "ib-field" }, ta, btn), notice);

  function grow() { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight, 180) + "px"; }
  function sync() {
    btn.replaceChildren(icon(busy ? "stop" : "arrowUp", busy ? 16 : 18));
    btn.setAttribute("aria-label", busy ? "Stop generating" : "Send question");
    btn.classList.toggle("stop", busy);
    btn.disabled = !busy && !ta.value.trim();
  }
  function submit() {
    const text = ta.value.trim();
    if (!text || busy) return;
    ta.value = ""; grow(); sync();
    onSend(text);
  }

  sync();
  return {
    el,
    focus: () => ta.focus(),
    setBusy(b) { busy = b; sync(); },
    setNotice(text) { notice.textContent = text; },
    setValue(v) { ta.value = v; grow(); sync(); ta.focus(); },
  };
}
