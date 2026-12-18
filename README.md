# NEXUS AI

**A local-first AI workspace for coding and conversation** · [v0.2.2](CHANGELOG.md) · [Builds and Windows downloads](https://github.com/AmritRaj29/Nexus-AI/actions/workflows/checks.yml)

NEXUS runs a chat interface on your computer. Choose an installed Ollama model, ask a coding question, copy a highlighted snippet, and reopen the conversation later. The default setup uses Qwen 2.5 3B and needs no paid API key.

![NEXUS workspace showing chat, model selection and the plugin sidebar](docs/workspace.png)

## Engineering highlights

- **Model integration** — A common Python interface connects FastAPI to Ollama or an optional OpenAI-compatible endpoint. The React client discovers installed local models through the backend.
- **Reliable chat history** — SQLite stores each question and answer in one transaction after a successful response. A failed request leaves the draft available for retry.
- **Developer experience** — Markdown answers support syntax highlighting and one-click code copying. A Windows launcher sets up the Python environment and serves the built frontend and API on one loopback port.
- **Extensible tools** — A manifest and registry define each trusted plugin. The calculator walks a restricted Python syntax tree to evaluate arithmetic.

## Request flow

```mermaid
flowchart TD
  A[React chat] --> B[FastAPI]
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

**Next milestones** · Streaming replies, chat search and document ingestion. Research and agent screens are placeholders. See the [changelog](CHANGELOG.md).
