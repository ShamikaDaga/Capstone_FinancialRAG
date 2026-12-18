/** Entry point: tiny hash router (#/ = home, #/chat[/<id>] = chat) and backend connection on start. */
import * as store from "./state/store.js";
import { connect } from "./state/chatController.js";
import { toast } from "./lib/dom.js";
import { HomePage } from "./pages/HomePage.js";
import { ChatPage } from "./pages/ChatPage.js";

const app = document.getElementById("app");
let page = null;

// Simple router. If the address has #/chat we show the chat page, otherwise the home page.
function route() {
  const m = location.hash.match(/^#\/chat(?:\/([\w-]+))?/);
  page?.destroy();
  app.replaceChildren();
  document.body.classList.toggle("is-chat", !!m);
  page = m ? ChatPage({ sessionId: m[1] }) : HomePage();
  app.append(page.el);
  window.scrollTo(0, 0);
}

// Load the saved chats from the browser, then start the router.
store.load();
window.addEventListener("hashchange", route);
route();

// Check if the backend is running. If not, show an error message.
connect().then((res) => {
  if (res !== true) toast("Backend not reachable. Check Settings, or turn on demo mode.", "error", 6000);
});
