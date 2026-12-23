# NEXUS AI

**A local-first AI workspace for coding and conversation** · [v0.6.0](CHANGELOG.md) · [Builds and Windows downloads](https://github.com/AmritRaj29/Nexus-AI/actions/workflows/checks.yml)

NEXUS runs a chat interface on your computer. Choose an installed Ollama model, ask a coding question, copy a highlighted snippet, and reopen the conversation later. The default setup uses Qwen 2.5 3B and needs no paid API key.

![NEXUS workspace showing chat, model selection and the plugin sidebar](docs/workspace.png)

## User database · v0.6.0

Open **User database → Add user** to manage profiles by name, unique normalized email and active/suspended status. Search by exact email, filter by status and browse in batches of 30 using indexed cursors. Edit checks the revision to prevent overwriting newer changes. Delete permanently removes a directory row. Status is a directory label only. This local operator tool has no public registration, password storage, login enforcement or tenant isolation. Keep it on loopback. Use synthetic data for demos.

- **SQLite** starts automatically in nexus.db. Exit NEXUS before backing up this file.
- **PostgreSQL 16** is optional. On Windows start Docker Desktop in Linux container mode, stop NEXUS, run SETUP-DATABASE.cmd, confirm and restart START-NEXUS.cmd. Check for PostgreSQL above the counters. Setup creates a local Docker container named nexus-directory, port 55432 on loopback and volume nexus-people. Keep Docker running. The local setup uses a database admin credential for development. Back up the volume separately. Keep backend/.env private.
- **Separate stores**. Switch before entering profiles. Changing engines does not copy data. Chats and saved projects always remain in SQLite. To go back, remove only the NEXUS_DATABASE_URL line in backend/.env and restart. A configured unavailable database reports an error. No automatic fallback.
- For an existing PostgreSQL instance, install backend/requirements-postgres.txt in the backend virtual environment and set NEXUS_DATABASE_URL in backend/.env to the connection URI for a dedicated database with table creation privileges. Use a dedicated restricted account. Never commit credentials.

[Scale test](backend/scale_check.py) runs against a disposable PostgreSQL service on GitHub Actions. It inserts 2,000,000 synthetic profiles, verifies totals, lookup, filtered pagination, duplicate rejection, updates, revision conflicts and deletion. The worker test exercises in-process API calls. These tests do not establish capacity for concurrent signed-in users. Public deployment needs authentication, permissions, operational backups, privacy controls and realistic load testing.

## Full-stack apps

Open **Full-stack apps** and edit the example plan offline, or describe an app and choose **Generate plan**. Try “Plan a library tracker with books, readers and loans.” The selected model receives the brief. Remote usage may cost credits. Check the JSON, then choose **Build full-stack app**. The generator uses a shared CRUD implementation with up to eight named views and text, numeric or date fields.

Edit the source, **Check files**, then **Save project** or **Save a copy** before leaving. Checks cover the plan, Python syntax, required markup references and unchanged schema. They do not execute your edits. **Export app ZIP** includes the frontend, localhost Python server, schema and launcher. Extract into a fresh directory, review the code, then run START.cmd or python server.py with Python 3.12. Each export stores its own data.db locally. Do not change page or field order over an existing database. Exported apps are small single-operator tools, separate from the PostgreSQL directory.

## Interactive websites · v0.5.2

Review prioritizes controls that are on screen and unobstructed, skips closed drawers and selected tabs, and reports which control changed at each width. With **Auto-fix issues once** enabled, imports and local rechecks can correct low contrast against solid backgrounds. NEXUS keeps the correction only after a second browser review shows fewer issues and no loss in successful viewport checks. Your original ZIP remains unchanged. Download a new ZIP to keep the fixes. For unresolved issues, **Repair with model** sends the draft and diagnostics to your selected model. A remote provider may charge for this request.

For Windows review failures, run SETUP-REVIEW.cmd to install the matching Playwright Chromium headless shell. In Build website, choose **Open website ZIP** to check a trusted export locally or **Recheck locally** to retry the current draft. Both run generated JavaScript in an isolated frame without sending the site to a model.

Open **Coding Agent → Build website**. Try “Design an interactive Java practice dashboard in ink and amber. Let me filter questions by topic, reveal hints and track solved questions in memory. Include keyboard focus and smooth motion.”

The selected model writes index.html, style.css and app.js from the brief. No preset page layout is supplied. The agent links the files, checks markup and reviews the result in an offline browser worker. It takes screenshots at 360, 768 and 1366 pixels, checks overflow, heading visibility, some contrast and anchor problems, captures JavaScript errors and tries up to six reachable controls per viewport until it sees a state change. These checks cannot certify every interaction or design choice.

- **Auto-fix issues once** sends diagnostics and the draft back to the same model for up to one correction. The better-scoring draft stays available. With a cloud model this can use a second billable request. Closing the dialog may leave a request in progress.
- **Review** displays the actual screenshots. **Code** shows the three sources. **Live → Run preview** runs generated JavaScript in a sandboxed frame. Choose Mobile, Tablet or Desktop to constrain its width. Stop the preview to reset it.
- **Revise website** updates the draft. **Swap versions** switches between the latest pair. **Add to project** creates a new numbered folder without replacing other files. Save to persist it. Drafts expire when leaving Coding Agent.
- **Download ZIP** exports just this site. Inspect the source before opening index.html. Exported code runs outside the preview sandbox. Avoid sensitive data and untrusted prompts. Generated sites are client-side projects with no backend, package installation or deployment. Browser review requires Edge or Chrome.

[Live interactive generation check](https://github.com/AmritRaj29/Nexus-AI/actions/workflows/interactive.yml)

## Static websites

Open **Coding Agent → Static builder**. Describe the audience, purpose, tone, sections and any facts you want included. For example, try “Build a midnight-blue practice site for Java beginners with a learning path and a short FAQ.” Choose **Generate website**, then ask for a specific change with **Revise design**. Compare the previous version, download the HTML or add it as a new file and save the project. Draft history lasts only in the current session.

The selected model plans the copy, hierarchy, type, colors, artwork and section layouts. A responsive renderer assembles a standalone static page from those choices. It escapes generated text and keeps scripts out. Check the copy before publishing. Forms, payments and server logic need separate implementation.

When a supported browser is available, NEXUS inspects the layout at 360, 685 and 1366 pixels, retries with tighter spacing if needed and reports remaining issues. Links work in the exported page. See [live Qwen checks](https://github.com/AmritRaj29/Nexus-AI/actions/workflows/sites.yml).

## Optional Gemini and video

1. Run START-NEXUS.cmd once to install dependencies. Run SETUP-GEMINI.cmd and paste your own [Google AI Studio key](https://aistudio.google.com/apikey) into the hidden local prompt. Restart NEXUS. The key is stored in plaintext in backend/.env. Keep it private. Enter REMOVE in the setup tool to disconnect and restart.
2. Choose a Google model in **Model hub** to use Gemini for chat, suggested edits and websites. Google receives your request and relevant context, which can include conversation history, memory, document excerpts, code and prior designs. Model access and [charges](https://ai.google.dev/gemini-api/docs/pricing) depend on your account. An invalid site plan may trigger one more model call. Image analysis still uses local Ollama.
3. **Video studio** uses Gemini Omni Flash independently of the chat model. It requires paid API access. Choose portrait or landscape, set 3–15 seconds and confirm each paid request. Download the MP4 before refreshing. Closing the tab does not guarantee cancellation. If a request fails, check usage before retrying. NEXUS never automatically retries a video.

Google integration tests use simulated responses. The local website workflow runs against Ollama. No shared key or model weights are bundled.

## Coding Agent · v0.4

![Coding Agent editor with the Orbit starter project and live HTML preview](docs/coding-agent.png)

Open **Coding Agent** to try the included Orbit project. Select **style.css**, ask for a blue gradient, then choose **Suggest edit**. Review the diff and apply or discard the proposal. Undo is available immediately after applying. Select **test.js** and click **Run JS** to run the included checks.

Choose **Portfolio** to open a standalone example in portfolio.html. Existing files are preserved. Use **Expand** for desktop and mobile previews, including proposed edits. Only linked local CSS and inline styles are rendered. Links, scripts and external resources stay disabled in preview. Open the exported HTML in your browser to use its navigation.

- **Project files** · Save one workspace in local SQLite. A version check prevents a stale tab from overwriting a newer save. Use ZIP to export the working copy before replacing files. Maximum 32 text files, 50,000 characters per file and 200,000 total.
- **AI edits** · The active file (up to 7,000 characters) and instruction go to the selected provider. Remote providers may bill requests. Check proposed code before running it. Model output never writes to disk or executes automatically.
- **Preview and tests** · A restricted static preview renders basic HTML with project stylesheets. Run JS executes the active synchronous JavaScript file in a temporary browser worker with network access restricted and a three-second time limit. Use trusted code only. No DOM, packages, shell or server-side execution.
- **GitHub** · Import a public UTF-8 file using its GitHub blob URL. Use simple branch names and paths without spaces. The browser fetches the file from raw.githubusercontent.com. The app has no repository write access.

[Live Qwen edit check](https://github.com/AmritRaj29/Nexus-AI/actions/workflows/studio.yml) · [Coding Agent implementation](backend/app/studio.py)

## Chat and research

| Task | How it works |
| --- | --- |
| Chat and code | See replies as they stream. Stop a generation to return to your draft. Choose Coding for review and test suggestions. |
| Manage conversations | Search titles or messages, rename chats, or delete a chat with confirmation. |
| Personalize answers | Save explicit preferences under Memory. Clear the field and save to remove them. Agents are reusable instructions. They cannot run commands. |
| Ask about a file | Attach one file up to 5 MB. The first 5,000 extracted characters are used for this turn only. Reattach for follow-up questions. |
| Research a question | Enable Web for one turn. Up to 400 characters of the current question may go to DuckDuckGo, Brave, Wikipedia or Google News. News requests try headlines first. Up to four result snippets are sent to the model with source links appended to the reply. Check the original pages. |
| Interpret an image | Attach an image. NEXUS checks the selected model, then Gemma 3 4B, then other installed local vision models. If none is available, select **Install vision** and confirm the one-time download. The text model stays selected for subsequent turns. |

Text extraction covers selectable PDF text (first 30 pages), DOCX, XLSX (first five sheets, 200 rows and 30 columns per sheet), UTF-8 text, CSV and code. No OCR or full-document indexing. Only open trusted files. Images support PNG, JPEG and WebP up to 16 megapixels. Live search can time out or return no results. In that case the draft stays available.

## Upgrade from 0.2.x or 0.3.x on Windows

Stop the running app with Ctrl+C. Extract the complete Windows build into the folder containing the existing START-NEXUS.cmd, replacing matching app files. Run that launcher with internet available for dependencies. An upgrade from 0.2.x makes a plaintext backup beside the database (normally nexus.db.before-0.3). Keep it private. The launcher reuses the installed default model.

## Direct search checks

Enable **Web** and pick **DuckDuckGo** or **Brave** to restrict the request to one provider. Auto keeps the cross-provider fallback. With no key, sending a question opens a temporary browser on the computer running NEXUS. Complete any verification within 90 seconds. Keep the query unchanged. The window closes after NEXUS reads the result snippets. Close the window to cancel. The separate browser link is for manual copy and paste. HTTP 429 stops the request. Neither route guarantees access.

- **DuckDuckGo** uses the main search page for explicit browser searches and Lite for background Auto searches. **DDG Instant Answer** is a separate topic-summary option. A summary never qualifies as full search.
- **Brave** uses a fresh Edge or Chrome context on Windows (Chrome on Linux or macOS) unless configured with an API. The app does not use your browser profile. Public providers can refuse automated requests. HTTP 202 or 429 may prevent retrieval.
- **Optional API mode for both** · Run START-NEXUS.cmd once to install dependencies. Run SETUP-SEARCH.cmd and paste your own [SerpApi key](https://serpapi.com/manage-api-key) at the hidden prompt. The script offers to test both engines. Restart NEXUS. The key is stored in plaintext in backend/.env as NEXUS_SERPAPI_KEY. Run setup again and enter REMOVE to disable it. A separate BRAVE_API_KEY takes precedence for Brave. API queries, including automatic fallback, can use credits. Only enable this if you want your web queries sent to those services. Keep your .env private.
- **Verify on your network** · Run CHECK-SEARCH.cmd. A pass requires two distinct links with titles, excerpts and a relevant result. A successful API response in a unit test is not evidence of live service availability.
- **Manual import** · Choose an engine, type a question and click the browser link. Copy titles, links and snippets into Paste browser results. Review the excerpts before sending. If the browser omits rich text, use one URL and an excerpt of at least 12 characters per line. Imported content replaces live search for that turn. It goes to the configured model and links appear in saved replies.

## Verify the integrations

- In **Model hub**, look for **Vision ready**. Otherwise use **Install vision** for [Gemma 3 4B](https://ollama.com/library/gemma3:4b) (about 3.4 GB). The installer targets only local Ollama. Keep the window open and allow time for the model to load. Try asking what color a solid red image is. Then try a screenshot and verify any extracted numbers yourself.
- Turn on **Web** and ask for "India news". Open a source to verify publication dates and details. Google News returns headlines, not full articles. If no provider answers, NEXUS restores your draft. Web switches off after a successful turn.
- [Live integration checks](https://github.com/AmritRaj29/Nexus-AI/actions/workflows/integration.yml) test search retrieval and actual Ollama image inference on a synthetic image. [News checks](https://github.com/AmritRaj29/Nexus-AI/actions/workflows/news.yml) test real RSS and citation formatting with a fixed model reply. These workflows use no personal chats or images.

## Engineering highlights

- **Model integration** — A common Python interface connects FastAPI to Ollama or an optional OpenAI-compatible endpoint. The React client discovers installed local models through the backend.
- **Reliable chat history** — SQLite stores each question and answer in one transaction after a successful response. A failed request leaves the draft available for retry.
- **Developer experience** — Markdown answers support syntax highlighting and one-click code copying. A Windows launcher sets up the Python environment and serves the built frontend and API on one loopback port.
- **Extensible tools** — A manifest and registry define each trusted plugin. The calculator walks a restricted Python syntax tree to evaluate arithmetic.

## Request flow

```mermaid
flowchart TD
  A[React chat] --> B[FastAPI]
  B -->|Optional query| I[Web and news search]
  B --> C{Configured provider}
  C --> D[Local Ollama]
  C --> E[Optional remote API]
  B -->|Save successful turn| F[(SQLite)]
  B -->|Manual tool request| G[Plugin registry]
  G --> H[Calculator]
```

[Provider adapters](backend/app/providers) · [Chat routes](backend/app/main.py) · [Storage](backend/app/database.py) · [Answer renderer](frontend/src/Answer.jsx) · [Tests](backend/tests/test_api.py)

## Run locally

**Windows** · From a source checkout, install Node.js 22 and run the following in the repository root using Command Prompt. The Windows artifact from a successful Actions run includes the built frontend, so you can skip the first line with that download.

```bat
cd frontend && npm ci && npm run build && cd ..
START-NEXUS.cmd
```

The launcher uses WinGet for missing Python 3.12 and Ollama installations. Review the installation prompts. The initial model download is approximately 1.9 GB. Keep the terminal open and use the local URL it prints. Press Ctrl+C to stop the app.

**macOS or Linux** · Start Ollama, then run these commands with Python 3.12 and Node.js 22 installed.

```sh
ollama pull qwen2.5:3b
(cd frontend && npm ci && npm run build)
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Try asking for a Java function that finds the second distinct maximum in an array. Refresh and reopen the saved chat. Test the calculator with `12 * (8 + 4)` to get `144`.

## Tests and configuration

From the backend directory with dependencies installed, run `python -m unittest discover -s tests -v`. Tests use a temporary database and mock responses. GitHub Actions runs the API tests and builds the React client on pushes and pull requests.

Local defaults work without a configuration file. For a remote provider, copy [the example](backend/.env.example) to `backend/.env`, set `AI_PROVIDER=openai`, and configure the model, key and base URL. Remote mode sends conversation context to that provider and may incur costs.

## Scope and privacy

NEXUS integrates pretrained models. The project covers application engineering, model serving integration, persistence and tooling. Model weights are downloaded separately. Chat history is stored in plain text in `nexus.db`. This is a single-user app with no login. Keep it on localhost and register only trusted plugin code.

Saved preferences and agent prompts are plain text too. When a remote provider is configured it receives preferences, selected agent instructions, context and document excerpts. File bytes are processed in memory. Filenames and any text quoted by the model can appear in saved history. Deleting chats does not erase prior backups.

[Release notes](CHANGELOG.md) · [Streaming API](backend/app/workspace.py) · [Workspace tests](backend/tests/test_workspace.py)
