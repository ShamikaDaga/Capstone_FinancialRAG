# India Financial RAG: web UI

A dependency-free front end (plain HTML, CSS and ES modules, no build step) for the existing FastAPI backend.
It adds a landing page and a chat interface. **Nothing in `backend/` was changed.**

## Run it

```bash
# 1. backend (unchanged): http://127.0.0.1:8000
python backend/run_server.py

# 2. web UI: http://127.0.0.1:5173
python webui/serve.py
```

Open <http://127.0.0.1:5173>. On Windows you can instead double-click `webui/start.bat`, which starts the server and opens the
browser. Do **not** open `index.html` directly from the folder: the UI must be served over http (ES modules do not load from
`file://`, which gives a blank page). `serve.py` is a plain static server that sends `no-store` headers so edits show on a normal reload.

No backend yet? Open `http://127.0.0.1:5173/?mock=1` (or switch on **Demo mode** in the sidebar's settings). Demo
answers are placeholders, are labelled as such, and cost nothing.

## Where to put the API endpoint URLs

Edit **`js/config.js`**: it is the only file you need.

| Setting | Meaning |
| --- | --- |
| `API_BASE` | Base URL including the `/api` prefix, default `http://127.0.0.1:8000/api` |
| `ENDPOINTS.architectures` | `GET /architectures` → `{ architectures: [...] }` |
| `ENDPOINTS.query` | `POST /query` with `{ query, architectures: [...] }` → `{ <arch>: { answer, citations, trace, latency_s, total_tokens } }` |
| `ENDPOINTS.questions` | `GET /questions`, used for the suggestion cards on the empty chat |
| `STREAM_ENDPOINT` | `null` by default. See "Streaming" below |

The base URL can also be changed without editing code: **Settings (gear icon) → API base URL**, or `?api=http://host:8000/api`.

The prompt that asked for this UI mentioned `/chat`, `/retrieve` and `/switch-rag-model`. The backend has no such routes.
"Switching RAG model" is done by sending a different `architectures` list to `POST /query`, so that is what the UI does.
All HTTP calls are in `js/api/ragApi.js`; change that one file if the contract changes.

## Things worth knowing

- **Cost.** Every question makes real LLM calls. The UI always sends an explicit `architectures` list (the backend runs *all
  18* pipelines if the field is omitted). New chats start with one model, and compare mode is capped at 4 models
  (`MAX_COMPARE`) with a visible "N× the LLM calls" notice.
- **Streaming.** The backend returns the full answer in one response, so the UI reveals it progressively on the client
  (about 2 s at most). *Stop* aborts the request while pending, or shows the full answer at once while it is being revealed.
  If you add a streaming route, set `STREAM_ENDPOINT` and return newline-delimited JSON
  (`{"type":"delta","arch","text"}` … `{"type":"result","arch","data":{...}}`). That path is written to this contract
  but has not been run against a real server.
- **Refusals.** Answers that start with "Insufficient documentation" (the backend's abstention sentence) are shown muted with
  a one-line explanation, not as an error.
- **GraphRAG †** indexes only a subset of the corpus. It is marked † in the picker and is not comparable to full-corpus systems.
- **History** is stored in the browser's `localStorage` (per browser, not on the server). Each chat remembers its own model
  selection. Requests keep running if you switch chats.

## Layout

```
webui/
  index.html            shell, fonts, stylesheets
  serve.py              static dev server (no-store)
  css/                  tokens.css (colours, type) · base.css · home.css · chat.css
  js/
    config.js           API URLs, model catalogue (labels, descriptions, groups)
    main.js             hash router: #/ home, #/chat[/<id>]
    api/                ragApi.js (all HTTP) · mockApi.js (demo mode)
    state/              store.js (sessions, prefs, events) · chatController.js (send / stop / retry / reveal)
    lib/                dom.js · markdown.js (safe renderer, citation chips) · format.js
    components/         Sidebar · ModelSelector · ChatHistory · MessageBubble · InputBox
                        EmptyStateGraphic · DotSphere (the circular dot graphic) · SettingsModal
    pages/              HomePage · ChatPage
```

## Design notes

- Palette and type follow the reference boards: deep navy with an electric-blue horizon glow, translucent glass pills with a
  white status dot, thin guide lines with glowing nodes, a light grotesque (Inter Tight) with an italic serif accent
  (Instrument Serif). Tokens are in `css/tokens.css`.
- **DotSphere** is a canvas particle globe (Fibonacci lattice, depth-based size and opacity, brighter poles, pointer parallax).
  It is the empty-chat centrepiece, the assistant avatar, and the processing indicator (faster spin and a ripple while
  "Thinking"). It pauses when off-screen or in a hidden tab and draws a still frame under `prefers-reduced-motion`.
- The landing-page cube is 27 CSS-3D cubes that spread apart as you scroll (`--p` is set from the scroll position).
- Fonts load from Google Fonts; offline it falls back to system fonts.
