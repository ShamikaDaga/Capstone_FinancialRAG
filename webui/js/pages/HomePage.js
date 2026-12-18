/**
 * HomePage: landing page in the reference style: centred nav, serif-italic accent headline, a glass cube that
 * breaks apart as you scroll, three glass feature cards, then architectures / how it works / numbers.
 */
import { h, icon } from "../lib/dom.js";
import { ARCH_CATALOG, CONFIG } from "../config.js";
import * as store from "../state/store.js";

// Builds the 3D cube on the home page.
function buildCube() {
  const cubies = [];
  for (let x = -1; x <= 1; x++) for (let y = -1; y <= 1; y++) for (let z = -1; z <= 1; z++) {
    const tone = ["w", "b", "d"][(((x + 1) * 3 + (y + 1) + (z + 1) * 2) % 3 + 3) % 3];
    cubies.push(h("div", { class: "cubie t-" + tone, style: { "--x": x, "--y": y, "--z": z } },
      ["fr", "bk", "rt", "lf", "tp", "bt"].map((f) => h("i", { class: "f " + f }))));
  }
  return h("div", { class: "cube-stage", "aria-hidden": "true" },
    h("div", { class: "cube-glow" }),
    h("div", { class: "cube-tilt" }, h("div", { class: "cube" }, cubies)));
}

const goto = (id) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

// The home page: the heading, the cube, the feature cards, the list of architectures and the numbers.
export function HomePage() {
  const fillBar = h("span", { class: "rail-fill" });
  const pct = h("span", { class: "rail-pct" }, "0%");

  const arches = Object.entries(ARCH_CATALOG).filter(([, v]) => v.group === "arch");
  const nav = h("header", { class: "home-nav" },
    h("a", { class: "brand", href: "#/" }, h("span", { class: "brand-mark" }), h("span", null, CONFIG.BRAND.short)),
    h("nav", { class: "nav-links", "aria-label": "Sections" },
      h("button", { type: "button", onClick: () => goto("architectures") }, "Architectures"),
      h("button", { type: "button", onClick: () => goto("how") }, "How it works"),
      h("button", { type: "button", onClick: () => goto("numbers") }, "Benchmark")),
    h("a", { class: "pill pill-go", href: "#/chat" }, "Open chat", h("span", { class: "go" }, icon("arrow", 16))));

  const hero = h("section", { class: "hero", id: "top" },
    h("div", { class: "hero-copy" },
      h("span", { class: "pill badge" }, h("span", { class: "dot" }), "Retrieval-augmented answers for Indian finance"),
      h("h1", null, "Answers from India’s", h("br"), h("span", { class: "serif" }, "financial filings"))),
    buildCube(),
    h("div", { class: "hero-lower" },
      h("p", { class: "hero-sub" }, "Ask in plain English. Eleven retrieval architectures search annual reports, BRSR disclosures and regulator reports, and every answer arrives with its sources."),
      h("div", { class: "hero-cta" },
        h("a", { class: "pill pill-go primary", href: "#/chat" }, "Start chatting", h("span", { class: "go" }, icon("arrow", 16))),
        h("button", { class: "pill", type: "button", onClick: () => goto("architectures") }, "See the architectures"))),
    h("div", { class: "hero-cards" },
      card("layers", "Eleven architectures", "From BM25 to multi-agent debate. Switch with one click."),
      card("shield", "Cited answers", "Every claim points to the filing it came from."),
      card("compare", "Side-by-side", "Run one question through up to four models.")),
    h("div", { class: "scroll-hint" }, "Scroll", h("span", null)));

  const archSection = h("section", { class: "block", id: "architectures" },
    heading("Architectures", "One question, ", "eleven ways", "to retrieve"),
    h("div", { class: "arch-grid" }, arches.map(([k, v], i) =>
      h("a", {
        class: "arch-card", href: "#/chat", title: `Start a chat with ${v.label}`,
        onClick: (e) => { e.preventDefault(); store.startChatWith(k); location.hash = "#/chat"; },
      },
        h("span", { class: "arch-n" }, String(i + 1).padStart(2, "0")),
        h("b", null, v.label), h("p", null, v.blurb)))),
    h("p", { class: "fine" }, "† GraphRAG indexes only a subset of the corpus, so it is never ranked against full-corpus systems. Click a card to start a chat with that architecture. Controls and labelled variants are also available inside the chat."));

  const how = h("section", { class: "block", id: "how" },
    heading("How it works", "Three steps from ", "question", "to evidence"),
    h("ol", { class: "steps" },
      step("01", "Ask", "Type a question about a company, a sector or a regulator report."),
      step("02", "Retrieve", "The chosen architecture finds the passages most likely to hold the answer."),
      step("03", "Answer with sources", "The model answers from those passages only, cites each file, and declines when the evidence is missing.")));

  const numbers = h("section", { class: "block", id: "numbers" },
    heading("The benchmark", "Built on a ", "measured", "comparison"),
    h("div", { class: "stats" },
      stat("11", "architectures under study"),
      stat("18", "pipelines selectable in chat"),
      stat("12,317", "scored benchmark runs")));

  const cta = h("section", { class: "block cta-block" },
    h("h2", null, "Ready to ", h("span", { class: "serif" }, "ask?")),
    h("a", { class: "pill pill-go primary", href: "#/chat" }, "Start chatting", h("span", { class: "go" }, icon("arrow", 16))));

  const el = h("div", { class: "home" },
    nav,
    h("div", { class: "rail rail-left", "aria-hidden": "true" }, h("span", { class: "rail-track" }, fillBar), pct),
    h("div", { class: "rail rail-right", "aria-hidden": "true" }, ["top", "architectures", "how", "numbers"].map((id) =>
      h("button", { type: "button", class: "rail-dot", tabindex: "-1", dataset: { id }, onClick: () => goto(id) }))),
    hero, archSection, how, numbers, cta,
    h("footer", { class: "home-foot" }, h("span", null, CONFIG.BRAND.name), h("span", null, "Answers come only from the indexed filings.")));

  // scroll-driven cube break-up, progress rail and active section dot
  let ticking = false;
  const update = () => {
    ticking = false;
    const y = window.scrollY, vh = window.innerHeight;
    const p = Math.max(0, Math.min(1, y / (vh * 0.85)));
    el.style.setProperty("--p", p.toFixed(3));
    const total = Math.max(1, document.documentElement.scrollHeight - vh);
    const pr = Math.max(0, Math.min(1, y / total));
    fillBar.style.transform = `scaleY(${pr})`;
    pct.textContent = Math.round(pr * 100) + "%";
    let cur = "top";
    for (const id of ["top", "architectures", "how", "numbers"]) {
      const n = document.getElementById(id);
      if (n && n.getBoundingClientRect().top < vh * 0.4) cur = id;
    }
    el.querySelectorAll(".rail-dot").forEach((d) => d.classList.toggle("on", d.dataset.id === cur));
    nav.classList.toggle("scrolled", y > 24);
  };
  const onScroll = () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } };
  const onMove = (e) => {
    el.style.setProperty("--mx", ((e.clientX / window.innerWidth - 0.5) * 2).toFixed(3));
    el.style.setProperty("--my", ((e.clientY / window.innerHeight - 0.5) * 2).toFixed(3));
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  window.addEventListener("pointermove", onMove, { passive: true });
  setTimeout(update, 0);

  return {
    el,
    destroy() {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      window.removeEventListener("pointermove", onMove);
    },
  };
}

// One feature card.
function card(ic, title, text) {
  return h("div", { class: "glass-card" }, h("span", { class: "gc-icon" }, icon(ic, 22)), h("b", null, title), h("p", null, text));
}
// One step of the how it works section.
function step(n, title, text) { return h("li", { class: "step" }, h("span", { class: "step-n" }, n), h("b", null, title), h("p", null, text)); }
// One number with its label.
function stat(value, label) { return h("div", { class: "stat" }, h("b", null, value), h("span", null, label)); }
// Heading of a section.
function heading(kicker, a, em, b) {
  return h("div", { class: "block-head" },
    h("span", { class: "pill badge" }, h("span", { class: "dot" }), kicker),
    h("h2", null, a, h("span", { class: "serif" }, em), " ", b));
}
