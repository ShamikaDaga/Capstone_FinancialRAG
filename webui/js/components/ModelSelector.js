/**
 * ModelSelector: the "RAG model" pill and its popover. Switches the active chat between architectures,
 * or turns on compare mode to run one question through several of them side by side.
 */
import { h, icon, dismissOnOutside } from "../lib/dom.js";
import { ARCH_CATALOG, ARCH_GROUPS, CONFIG, archInfo } from "../config.js";
import * as store from "../state/store.js";

// The model button and its drop down list. Here the user chooses a system,
// or turns on Compare to run one question on up to 4 systems.
export function ModelSelector({ getSession, onChange }) {
  const label = h("span", { class: "ms-label" });
  const btn = h("button", { class: "pill ms-btn", type: "button", "aria-haspopup": "listbox", "aria-expanded": "false", onClick: () => (pop ? close() : open()) },
    h("span", { class: "dot" }), label, icon("chevron", 16));
  const el = h("div", { class: "ms" }, btn);
  let pop = null, offDismiss = null;

  // Uses the systems from the backend. If the backend is off, it uses our own list.
  const names = () => {
    const fromBackend = store.get().archs;
    return fromBackend.length ? fromBackend : Object.keys(ARCH_CATALOG);
  };

  // Updates the text on the button.
  function paintLabel() {
    const s = getSession();
    if (!s) { label.textContent = "Choose a model"; return; }
    label.textContent = s.compare && s.archs.length > 1
      ? `Compare · ${s.archs.length} models`
      : archInfo(s.archs[0]).label;
  }

  function open() {
    pop = build();
    el.append(pop);
    btn.setAttribute("aria-expanded", "true");
    offDismiss = dismissOnOutside(pop, close, [btn]);
  }
  function close() {
    pop?.remove(); pop = null;
    offDismiss?.(); offDismiss = null;
    btn.setAttribute("aria-expanded", "false");
  }

  // Builds the drop down list with the compare switch and all the systems.
  function build() {
    const s = getSession();
    const compare = !!s?.compare;
    const picked = new Set(s?.archs || []);

    const toggle = h("button", { class: "toggle", type: "button", role: "switch", "aria-checked": String(compare), "aria-label": "Compare models",
      onClick: () => {
        const nowCompare = !compare;
        const next = nowCompare ? [...picked] : [[...picked][0] || CONFIG.DEFAULT_ARCH];
        onChange(next, nowCompare && next.length > 0);
        refresh();
      } });

    const note = h("p", { class: "ms-note" },
      compare
        ? `Each selected model makes its own LLM calls (max ${CONFIG.MAX_COMPARE}).`
        : "One architecture answers each question.");

    const groups = ARCH_GROUPS.map((g) => {
      const items = names().filter((n) => archInfo(n).group === g.id);
      if (!items.length) return null;
      return h("div", { class: "ms-group" },
        h("div", { class: "ms-group-title" }, g.label),
        items.map((n) => {
          const info = archInfo(n);
          const on = picked.has(n);
          return h("button", {
            class: "ms-item" + (on ? " on" : ""), type: "button", role: "option", "aria-selected": String(on),
            onClick: () => choose(n),
          },
            h("span", { class: compare ? "check" : "radio" }, on ? icon("check", 13) : null),
            h("span", { class: "ms-item-text" }, h("b", null, info.label), h("small", null, info.blurb)));
        }));
    });

    return h("div", { class: "ms-pop", role: "listbox" },
      h("div", { class: "ms-head" },
        h("div", null, h("b", null, "RAG model"), h("small", null, "Switch knowledge pipeline")),
        h("label", { class: "ms-compare" }, h("span", null, "Compare"), toggle)),
      note,
      h("div", { class: "ms-list" }, groups));
  }

  // Handles a click on a system. In compare mode it adds or removes it, up to the limit.
  function choose(name) {
    const s = getSession();
    if (!s) return;
    if (!s.compare) { onChange([name], false); close(); return; }
    const set = new Set(s.archs);
    if (set.has(name)) { if (set.size > 1) set.delete(name); }
    else if (set.size < CONFIG.MAX_COMPARE) set.add(name);
    else { note().textContent = `You can compare up to ${CONFIG.MAX_COMPARE} models at once.`; return; }
    onChange([...set], true);
    refresh();
    function note() { return pop.querySelector(".ms-note"); }
  }

  // Redraws the list but keeps the scroll position.
  function refresh() {
    paintLabel();
    if (!pop) return;
    const scroll = pop.querySelector(".ms-list")?.scrollTop || 0;
    const fresh = build();
    pop.replaceWith(fresh);
    pop = fresh;
    pop.querySelector(".ms-list").scrollTop = scroll;
    offDismiss?.();
    offDismiss = dismissOnOutside(pop, close, [btn]);
  }

  paintLabel();
  return { el, refresh: paintLabel, close };
}
