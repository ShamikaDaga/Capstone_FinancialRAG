/**
 * EmptyStateGraphic: the centrepiece shown before a conversation starts: the dot sphere inside a ring with
 * thin guide lines, a headline, and suggestion cards.
 */
import { h, icon } from "../lib/dom.js";
import { DotSphere } from "./DotSphere.js";
import { FALLBACK_SUGGESTIONS } from "../config.js";

// Picks a few gold questions to show as suggestions.
function pickSuggestions(questions) {
  const fromGold = (questions || [])
    .filter((q) => q && q.answerable !== false && !q.is_adversarial && typeof (q.question || q.query) === "string")
    .map((q) => (q.question || q.query).trim())
    .filter((t) => t.length > 20 && t.length < 130);
  if (fromGold.length < 4) return FALLBACK_SUGGESTIONS;
  const picks = [];
  const step = Math.floor(fromGold.length / 4);
  for (let i = 0; i < 4; i++) picks.push(fromGold[i * step]);
  return picks;
}

// What shows before the first question: the ball, a heading and the suggestion cards.
/** @returns {{el: HTMLElement, destroy: () => void}} */
export function EmptyStateGraphic({ questions, onPick }) {
  const sphereHost = h("div", { class: "es-sphere" });
  const el = h(
    "section", { class: "empty-state" },
    h("div", { class: "es-stage" },
      h("span", { class: "es-line es-line-h" }), h("span", { class: "es-line es-line-v" }),
      h("span", { class: "es-node es-node-a" }), h("span", { class: "es-node es-node-b" }),
      h("div", { class: "es-ring" }), h("div", { class: "es-ring es-ring-2" }),
      h("div", { class: "es-glow" }),
      sphereHost
    ),
    h("h1", { class: "es-title" }, "Ask the ", h("span", { class: "serif" }, "filings")),
    h("p", { class: "es-sub" }, "Questions about Indian annual reports, BRSR disclosures and regulator reports, answered with the source of every claim."),
    h("div", { class: "es-suggest" },
      pickSuggestions(questions).map((text) =>
        h("button", { class: "suggest", type: "button", title: text, onClick: () => onPick(text) },
          h("span", { class: "suggest-text" }, text),
          h("span", { class: "suggest-go" }, icon("arrow", 16)))
      )
    )
  );
  const sphere = new DotSphere(sphereHost, { points: 3600, radius: 0.44, dotScale: 1.1 });
  return { el, destroy: () => sphere.destroy() };
}
