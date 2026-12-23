# Changelog

## 0.6.0
- Manage profiles locally using SQLite or pooled PostgreSQL with revision checks, indexed filtering and cursor pagination.
- Add a disposable PostgreSQL test with two million synthetic profiles and concurrent API lookups.
- Plan and export multi-view CRUD applications with a standalone Python server and SQLite database. Save multiple drafts, edit source files and check them before export.

## 0.5.2
- Test reachable controls before off-screen elements and report exactly which control responded at each viewport.
- Recheck delayed state changes. Repair low contrast on ZIP imports locally and verify results before applying.
- Offer model-assisted repair for remaining issues and preserve the current draft on regressions.

## 0.5.1
- Review existing website ZIPs locally without a model call. Retry with another browser after a crash.
- Separate unavailable reviews from completed button checks. Add a Windows Chromium setup script.

## 0.5.0
- Generate HTML, CSS and JavaScript directly from a brief with optional model-guided repair.
- Review browser screenshots, layout issues, runtime errors and basic interaction checks.
- Try a sandboxed live preview, revise and compare drafts, add files or export a standalone ZIP.
- Preserve the previous component-based generator under Static builder.

## 0.4.3
- Fetch the Google model catalog when a key is configured. A listing does not verify account quota.
- Use generateContent for Helium and supported Flash models. Preserve conversation roles.
- Show separate key, request, permission, quota and model errors without exposing Google response bodies.

## 0.4.2
- Generate and revise responsive standalone websites from natural language in Coding Agent.
- Inspect layouts across three viewport sizes and compare drafts before saving.
- Add optional Google Gemini chat, code edits and web design alongside local Ollama models.
- Add paid text-to-video generation with per-request confirmation and MP4 download.

## 0.4.1
- Resolve only linked project CSS in static previews. Keep unrelated starter styles out of standalone pages.
- Review proposed HTML or CSS in a larger desktop or mobile preview before applying changes.
- Add a separate portfolio starter and guard against incomplete HTML documents.

## 0.4.0
- Add Coding Agent with a multi-file editor, single-file AI suggestions, review, discard and undo.
- Save a revision-checked project to SQLite and export it as a ZIP.
- Preview static HTML and CSS, run individual JavaScript checks on demand and import public GitHub files.
- Add isolated API tests and a live Ollama edit workflow.

## 0.3.7
- Open a temporary search window for explicit keyless DuckDuckGo and Brave searches. Import titles, links and excerpts when available.
- Allow manual verification, reject changed queries and stop on HTTP 429. Auto stays in the background.
- Exercise the window path in direct diagnostics. Offer API setup and a two-engine check in one session.

## 0.3.6
- Distinguish DuckDuckGo verification pages from other HTTP 202 responses. Report local versus provider rate limits.
- Preserve screenshot detail and ask the vision model to distinguish checked items, app versions and vision labels.
- Explain optional search setup when a direct provider check fails.

## 0.3.5
- Show per-layer byte progress and time since the last change during vision downloads.
- Stop stalled streams after three minutes without progress and offer a manual retry.

## 0.3.4
- Load model choices independently of workspace settings and vision checks.
- Bound Ollama inspection time, provide retry controls and preserve the selected model on refresh.

## 0.3.3
- Separate DuckDuckGo full results from Instant Answers and strengthen live diagnostics.
- Add isolated browser retrieval for Brave and optional SerpApi configuration for both engines.
- Support reviewed pasted results with explicit attribution when public requests fail.

## 0.3.2
- Add provider selection, direct browser links and independent Windows diagnostics.
- Support DuckDuckGo Instant Answers and HTML result parsing.
- Add an optional server-side Brave API key, public results parsing and a rate-limit cooldown.

## 0.3.1
- Fall back across search providers and include named source links.
- Add an optional Gemma 3 4B installer with progress, cancellation and local capability checks.
- Route image attachments to an installed vision model without changing the selected text model.
- Add live search, news citation and vision integration checks.

## 0.3.0
- Stream Ollama and OpenAI-compatible replies with cancellation.
- Add memory, custom prompt profiles, history search, rename and delete.
- Support bounded document excerpts, local vision models and opt-in web snippets.
- Back up existing SQLite history before the first upgrade.

## 0.2.2
- Render Markdown and highlighted code with clipboard support.
- Improve response-language instructions and chat scrolling.
- Add a workspace favicon.

## 0.2.1
- Automate Windows setup and serve the UI and API together.
- Save completed turns atomically and preserve drafts on failure.

## 0.2.0
- Discover local Ollama models and persist conversations in SQLite.

## 0.1.0
- Introduce React chat, FastAPI provider adapters and a calculator plugin.
