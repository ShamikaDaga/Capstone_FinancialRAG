/**
 * MessageBubble: one message. Users get a glass pill. Assistant messages move through
 * pending (sphere loader + elapsed time) -> streaming (text reveal) -> done, or error / stopped with a retry.
 * With several architectures selected the answer shows one tab per architecture.
 */
import { h, icon, toast } from "../lib/dom.js";
import { archInfo } from "../config.js";
import { renderMarkdown, shortName } from "../lib/markdown.js";
import { fmtSeconds, fmtTokens, isRefusal } from "../lib/format.js";
import { DotSphere } from "./DotSphere.js";

// Copies the text to the clipboard.
async function copyText(text, okMsg) {
  try { await navigator.clipboard.writeText(text); toast(okMsg); }
  catch { toast("Copy is not available in this browser.", "error"); }
}

// One message on the screen. For an answer it shows a loader, then the text,
// the sources and the time and token numbers. In compare mode there is a tab for each system.
export function MessageBubble(initial, ctx) {
  if (initial.role === "user") {
    const el = h("div", { class: "msg user" }, h("div", { class: "bubble" }, initial.content));
    return { el, update() {}, destroy() {} };
  }

  let msg = initial;
  let shellKey = "";
  let active = null;
  let timer = 0;
  let dom = {};

  const avatarHost = h("div", { class: "avatar" });
  const sphere = new DotSphere(avatarHost, { points: 260, radius: 0.46, dotScale: 1.5, interactive: false, mode: "thinking" });
  const body = h("div", { class: "msg-body" });
  const el = h("div", { class: "msg assistant" }, avatarHost, body);

  const readyArchs = () => (msg.archs || []).filter((a) => msg.results?.[a]);
  const cur = () => msg.results?.[active];

  function buildShell() {
    clearInterval(timer);
    body.replaceChildren();
    dom = {};
    sphere.setMode(msg.status === "pending" || msg.status === "streaming" ? "thinking" : "idle");

    if (msg.status === "pending") {
      dom.elapsed = h("span", { class: "elapsed" });
      body.append(
        h("div", { class: "thinking" }, h("span", { class: "think-label" }, "Thinking"), dom.elapsed),
        h("div", { class: "chips" }, (msg.archs || []).map((a) => h("span", { class: "chip" }, archInfo(a).label))),
        h("div", { class: "skeleton" }, h("i"), h("i"), h("i"))
      );
      const tick = () => { dom.elapsed.textContent = `${((Date.now() - (msg.startedAt || Date.now())) / 1000).toFixed(1)} s`; };
      tick(); timer = setInterval(tick, 200);
      return;
    }

    if (msg.status === "error" || msg.status === "stopped") {
      const stopped = msg.status === "stopped";
      body.append(h("div", { class: "notice " + (stopped ? "neutral" : "error") },
        icon(stopped ? "stop" : "alert", 18),
        h("div", { class: "notice-text" },
          h("b", null, stopped ? "Stopped" : "That didn’t work"),
          h("span", null, stopped ? "You stopped this answer before it finished." : msg.error || "Something went wrong."))),
        h("div", { class: "actions" }, actionBtn("retry", "Try again", () => ctx.onRetry(msg.id))));
      return;
    }

    // streaming / done
    const archs = readyArchs();
    if (!archs.includes(active)) active = archs[0];
    if (archs.length > 1) {
      dom.tabs = h("div", { class: "tabs", role: "tablist" }, archs.map((a) =>
        h("button", { class: "tab", role: "tab", type: "button", dataset: { arch: a }, onClick: () => { active = a; paintTabs(); paintAnswer(); paintDetails(); } },
          archInfo(a).label)));
      body.append(dom.tabs);
    }
    dom.answer = h("div", { class: "answer" });
    dom.note = h("div", { class: "answer-note" });
    dom.meta = h("div", { class: "meta" });
    dom.sources = h("div", { class: "sources" });
    dom.trace = h("details", { class: "trace" }, h("summary", null, "Retrieval trace"), h("pre"));
    dom.actions = h("div", { class: "actions" },
      actionBtn("copy", "Copy", () => cur() && copyText(cur().answer || "", "Answer copied")),
      actionBtn("retry", "Regenerate", () => ctx.onRetry(msg.id)));
    body.append(dom.answer, dom.note, dom.meta, dom.sources, dom.trace, dom.actions);
    dom.answer.addEventListener("click", (e) => {
      const chip = e.target.closest(".cite");
      if (chip) { copyText(chip.dataset.src, `Source path copied: ${shortName(chip.dataset.src, 40)}`); }
    });
    paintTabs(); paintDetails();
    dom.actions.classList.toggle("hidden", msg.status === "streaming");
  }

  function actionBtn(ic, text, onClick) {
    return h("button", { class: "act", type: "button", onClick }, icon(ic, 15), h("span", null, text));
  }

  function paintTabs() {
    dom.tabs?.querySelectorAll(".tab").forEach((t) => {
      const on = t.dataset.arch === active;
      t.classList.toggle("on", on); t.setAttribute("aria-selected", String(on));
    });
  }

  function paintAnswer() {
    const r = cur();
    if (!r || !dom.answer) return;
    let text = r.answer || "";
    const streaming = msg.status === "streaming";
    if (streaming && msg.reveal != null) text = text.slice(0, msg.reveal);
    dom.answer.innerHTML = renderMarkdown(text);
    dom.answer.classList.toggle("caret", streaming);
    dom.answer.classList.toggle("refusal", !streaming && isRefusal(r.answer));
  }

  function paintDetails() {
    const r = cur();
    if (!r || !dom.meta) return;
    const done = msg.status === "done";
    dom.note.textContent = done && isRefusal(r.answer)
      ? "No passage in the indexed documents answered this question, so the model declined instead of guessing."
      : "";
    dom.meta.replaceChildren(
      h("span", { class: "meta-i" }, icon("clock", 14), fmtSeconds(r.latency_s)),
      h("span", { class: "meta-i" }, icon("layers", 14), fmtTokens(r.total_tokens)),
      h("span", { class: "meta-i" }, icon("code", 14), archInfo(active).label));
    dom.sources.replaceChildren();
    const cites = r.citations || [];
    if (cites.length) {
      dom.sources.append(h("span", { class: "sources-label" }, `Sources · ${cites.length}`),
        ...cites.map((c) => h("button", { class: "src", type: "button", title: c + " — click to copy path", onClick: () => copyText(c, "Source path copied") },
          icon("file", 14), h("span", null, shortName(c, 34)))));
    }
    const hasTrace = r.trace && Object.keys(r.trace).length;
    dom.trace.classList.toggle("hidden", !hasTrace);
    if (hasTrace) {
      let json = JSON.stringify(r.trace, null, 2);
      if (json.length > 6000) json = json.slice(0, 6000) + "\n… (truncated)";
      dom.trace.querySelector("pre").textContent = json;
    }
  }

  function update(next) {
    msg = next;
    const key = [msg.status, (msg.archs || []).join(","), readyArchs().join(",")].join("|");
    const wasStreaming = shellKey.startsWith("streaming");
    if (key !== shellKey) {
      shellKey = key;
      buildShell();
    } else if (msg.status === "done" && wasStreaming) {
      dom.actions?.classList.remove("hidden");
    }
    if (msg.status === "streaming" || msg.status === "done") paintAnswer();
  }

  update(initial);
  return { el, update, destroy() { clearInterval(timer); sphere.destroy(); } };
}
