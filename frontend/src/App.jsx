import Apps from "./Apps";
import { Layers } from "lucide-react";
import Directory from "./Directory";
import { Database } from "lucide-react";
import Video from "./Video";
import Studio from "./Studio";
import ResultImport from "./ResultImport";
import Answer from "./Answer";
import { useEffect, useState, useRef } from "react";
import {
  Film,
  ArrowUp,
  Brain,
  Calculator,
  Code2,
  Command,
  FileText,
  Globe2,
  Menu,
  MessageSquare,
  Paperclip,
  Plus,
  Search,
  Settings2,
  Sparkles,
  Square,
  Workflow,
  X,
  Zap,
  Pencil,
  Trash2,
  RefreshCw,
  Check,
} from "lucide-react";
import {
  request,
  getHealth,
  getModels,
  getConversation,
  getPlugins,
  runPlugin,
  togglePlugin,
  stream,
  installVision,
} from "./api";
const modes = {
  chat: "AI Chat",
  studio: "Coding Agent",
  apps: "Full-stack apps",
  directory: "User database",
  video: "Video studio",
  agents: "Agents",
  memory: "Memory",
  models: "Model hub",
  plugins: "Plugins",
  calculator: "Calculator",
};
const nav = {
  chat: MessageSquare,
  studio: Code2,
  apps: Layers,
  directory: Database,
  video: Film,
  agents: Workflow,
  memory: Brain,
  models: Settings2,
  plugins: Zap,
  calculator: Calculator,
};
const starters = [
  [
    Code2,
    "Code review",
    "Check logic and edge cases",
    "Review this code and suggest tests:\n",
  ],
  [
    FileText,
    "Read a file",
    "Summarize a document",
    "Summarize the attached file in five points.",
  ],
  [Globe2, "Search the web", "Find sources for a question", ""],
  [Brain, "Personalize", "Set preferences for future chats", ""],
];
const mutate = (path, method, body) =>
  request(path, { method, body: JSON.stringify(body) });
export default function App() {
  const [page, setPage] = useState("chat"),
    [mobile, setMobile] = useState(false),
    [error, setError] = useState("");
  const [threads, setThreads] = useState([]),
    [query, setQuery] = useState(""),
    [cid, setCid] = useState(null),
    [messages, setMessages] = useState([]);
  const [model, setModel] = useState(""),
    [models, setModels] = useState([]),
    [provider, setProvider] = useState(""),
    [plugins, setPlugins] = useState([]);
  const [memory, setMemory] = useState(""),
    [agents, setAgents] = useState([]),
    [agent, setAgent] = useState("general"),
    [saved, setSaved] = useState(false);
  const [input, setInput] = useState(""),
    [web, setWeb] = useState(false),
    [engine, setEngine] = useState("auto"),
    [pasted, setPasted] = useState([]),
    [file, setFile] = useState(null),
    [busy, setBusy] = useState(false),
    [status, setStatus] = useState("");
  const [expr, setExpr] = useState("12 * (8 + 4)"),
    [result, setResult] = useState("");
  const upload = useRef(),
    abort = useRef(),
    box = useRef(),
    scroll = useRef(),
    follow = useRef(true);
  const [revision, refresh] = useState(0);
  function guard(fn) {
    return async (e) => {
      setError("");
      try {
        await fn(e);
      } catch (err) {
        setError(err.message);
      }
    };
  }
  const [vision, setVision] = useState(undefined);
  const [progress, setProgress] = useState("");
  const [checking, setChecking] = useState(false);
  const pull = useRef(null);
  const isImage = /\.(png|jpe?g|webp)$/i.test(file?.name || "");
  const [modelError, setModelError] = useState("");
  const [visionError, setVisionError] = useState("");
  const [retry, recheck] = useState(0);
  const [loadingModels, setLoadingModels] = useState(true);
  const generation = useRef(0);
  const google = model.startsWith("Google · ");
  const effective = google ? "Google" : provider;
  function pick(id) {
    if (
      id.startsWith("Google · ") &&
      id !== model &&
      !confirm(
        "Use Google for chat, coding and website generation? Prompts, conversation context, memory and relevant file contents may be sent to Google. API charges may apply.",
      )
    )
      return false;
    setModel(id);
    return true;
  }
  const needVision = (isImage || page === "models") && effective === "ollama";
  useEffect(() => {
    if (!needVision || !model || pull.current) {
      setChecking(false);
      return;
    }
    setVisionError("");
    setVision(undefined);
    let live = true;
    setChecking(true);
    request("/api/vision?model=" + encodeURIComponent(model), {
      signal: AbortSignal.timeout(15000),
    })
      .then((r) => {
        if (live) setVision(r.model);
      })
      .catch((e) => {
        if (live) {
          setVisionError(
            e.name === "TimeoutError" ? "Vision check timed out." : e.message,
          );
          setVision(undefined);
        }
      })
      .finally(() => {
        if (live) setChecking(false);
      });
    return () => {
      live = false;
    };
  }, [model, needVision, models, retry]);
  const [idle, setIdle] = useState(0);
  const [downloadError, setDownloadError] = useState("");
  async function download() {
    if (
      pull.current ||
      !confirm(
        "Download Gemma 3 4B with Ollama? About 3.4 GB. Keep NEXUS open.",
      )
    )
      return;
    pull.current = new AbortController();
    setProgress("Starting download…");
    setDownloadError("");
    setIdle(0);
    let last = Date.now(),
      stage = "",
      stalled = false;
    const bytes = new Map();
    const timer = setInterval(() => {
      const seconds = Math.floor((Date.now() - last) / 1000);
      setIdle(seconds);
      if (seconds >= 180) {
        stalled = true;
        pull.current?.abort();
        clearInterval(timer);
      }
    }, 1000);
    setError("");
    try {
      const result = await installVision(pull.current.signal, (e) => {
        const key = e.digest || e.status;
        const changed = e.total
          ? e.completed > (bytes.get(key) ?? -1)
          : stage !== e.status;
        if (changed) {
          if (e.total) bytes.set(key, e.completed);
          last = Date.now();
          setIdle(0);
          setProgress(
            e.total
              ? "Gemma 3 · current layer · " +
                  (e.completed / 1e6).toFixed(2) +
                  " / " +
                  (e.total / 1e6).toFixed(2) +
                  " MB (" +
                  Math.floor((100 * e.completed) / e.total) +
                  "%)"
              : e.status,
          );
        }
        stage = e.status;
      });
      clearInterval(timer);
      setVision(result.installed);
      const m = await getModels();
      setModels(m.models);
      setModel((current) => current || result.installed);
    } catch (e) {
      setDownloadError(
        stalled
          ? "No progress for 3 minutes. Check your internet and retry."
          : pull.current.signal.aborted
            ? "Download stopped. Retry when ready."
            : e.message,
      );
    } finally {
      clearInterval(timer);
      pull.current = null;
      setProgress("");
    }
  }
  const visionControls = (
    <div className="vision-control">
      {progress ? (
        <>
          <span>
            {progress}
            <br />
            Last change {idle}s ago
            {idle >= 30 &&
              " · Waiting for Ollama. Check your internet connection."}
          </span>
          <button type="button" onClick={() => pull.current?.abort()}>
            Cancel
          </button>
        </>
      ) : checking ? (
        "Checking installed models…"
      ) : visionError ? (
        <>
          <span role="alert">{visionError}</span>
          <button type="button" onClick={() => recheck((n) => n + 1)}>
            Retry vision check
          </button>
        </>
      ) : vision ? (
        <span>Vision ready · {vision}</span>
      ) : (
        <>
          {downloadError && <span role="alert">{downloadError}</span>}
          <span>Gemma 3 4B · ~3.4 GB</span>
          <button type="button" onClick={download}>
            {downloadError ? "Retry download" : "Install vision"}
          </button>
        </>
      )}
    </div>
  );
  const blocked =
    isImage && (effective !== "ollama" || !vision || checking || !!progress);
  const [routes, setRoutes] = useState({});
  async function discover() {
    const id = ++generation.current;
    setModelError("");
    setLoadingModels(true);
    getHealth()
      .then((h) => {
        if (id === generation.current) setRoutes(h);
      })
      .catch(() => {
        if (id === generation.current) setRoutes({});
      });
    try {
      const m = await getModels();
      if (id !== generation.current) return;
      setProvider(m.provider.toLowerCase());
      setModelError(m.google_notice || "");
      setModels(m.models);
      setModel(
        (current) =>
          m.models.find((x) => x.id === current)?.id ||
          m.models.find(
            (x) => x.id === m.default && !x.id.startsWith("Google · "),
          )?.id ||
          m.models.find((x) => !x.id.startsWith("Google · "))?.id ||
          "",
      );
      if (!m.models.length && !m.google_notice)
        setModelError("No models found. Run ollama list, then refresh models.");
    } catch (e) {
      if (id === generation.current)
        setModelError(
          e.name === "TimeoutError"
            ? "Model list timed out. Check Ollama and refresh models."
            : e.message,
        );
    } finally {
      if (id === generation.current) setLoadingModels(false);
    }
  }
  useEffect(() => {
    discover();
    guard(async () => {
      const prefs = await request("/api/workspace");
      setMemory(prefs.memory);
      setAgents(prefs.agents);
      setPlugins((await getPlugins()).plugins);
    })();
  }, []);
  useEffect(() => {
    let live = true;
    const timer = setTimeout(
      () =>
        request("/api/history?q=" + encodeURIComponent(query))
          .then((x) => {
            if (live) setThreads(x);
          })
          .catch(() => setError("History unavailable")),
      150,
    );
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [query, revision]);
  useEffect(() => {
    if (scroll.current && follow.current)
      scroll.current.scrollTop = scroll.current.scrollHeight;
  }, [messages, page, status]);
  function show(p) {
    if (busy) return;
    setMobile(false);
    setPage(p);
    setError("");
    setSaved(false);
  }
  function reset(id = null, items = []) {
    if (busy) return;
    show("chat");
    setInput("");
    setWeb(false);
    setPasted([]);
    setFile(null);
    setCid(id);
    setMessages(items);
    follow.current = true;
  }
  function attach(f) {
    if (!f) return;
    if (f.size > 5242880 || !f.size) {
      setError("Choose a nonempty file up to 5 MB.");
      return;
    }
    setError("");
    setFile(f);
  }
  const browserSearch =
    web &&
    !pasted.length &&
    !routes.search_proxy &&
    (engine === "duckduckgo" || (engine === "brave" && !routes.brave_direct));
  async function send() {
    const question = input.trim();
    if (!question || busy || !model || blocked) return;
    const previous = messages,
      next = [...previous, { role: "user", content: question }];
    setBusy(true);
    setError("");
    setStatus("Connecting…");
    setMessages(next);
    setInput("");
    follow.current = true;
    const ctl = new AbortController();
    abort.current = ctl;
    try {
      const encoded = file
        ? await new Promise((ok, no) => {
            const reader = new FileReader();
            reader.onerror = () => no(Error("Cannot open file"));
            reader.onload = () => ok(reader.result.split(",")[1]);
            reader.readAsDataURL(file);
          })
        : "";
      let answer = "";
      const done = await stream(
        {
          question,
          model,
          cid,
          agent,
          web,
          engine,
          visible_search: browserSearch,
          pasted: web ? pasted : [],
          name: file?.name || "",
          file: encoded,
        },
        ctl.signal,
        (event) => {
          if (event.status) setStatus(event.status);
          if (event.delta) {
            answer += event.delta;
            setStatus("");
            setMessages([...next, { role: "assistant", content: answer }]);
          }
        },
      );
      setCid(done.cid);
      setMessages([
        ...previous,
        { role: "user", content: done.question },
        { role: "assistant", content: answer },
      ]);
      setFile(null);
      setWeb(false);
      setPasted([]);
      setQuery("");
      refresh((x) => x + 1);
    } catch (e) {
      setMessages(previous);
      setInput(question);
      setError(ctl.signal.aborted ? "Stopped. Draft restored." : e.message);
    } finally {
      setBusy(false);
      setStatus("");
    }
  }
  return (
    <div className="app-shell">
      {mobile && (
        <button
          className="mobile-scrim"
          onClick={() => setMobile(false)}
          aria-label="Dismiss"
        />
      )}
      <aside className={"sidebar " + (mobile ? "sidebar-open" : "")}>
        <div className="brand">
          <div className="brand-mark">
            <Command />
          </div>
          <div>
            <b>NEXUS</b>
            <span>LOCAL WORKSPACE</span>
          </div>
          <button
            className="icon-btn mobile-close"
            onClick={() => setMobile(false)}
          >
            <X />
          </button>
        </div>
        <button disabled={busy} className="new-chat" onClick={() => reset()}>
          <Plus size={18} /> New conversation
        </button>
        <div className="nav-label">WORKSPACE</div>
        {Object.entries(modes).map(([key, name]) => {
          const Icon = nav[key];
          return (
            <button
              key={key}
              disabled={busy}
              className={"nav-item " + (page === key ? "active" : "")}
              onClick={() => show(key)}
            >
              <Icon size={17} />
              {name}
            </button>
          );
        })}
        <div className="nav-label">CHAT HISTORY</div>
        <label className="find">
          <Search size={15} />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search chats"
          />
        </label>
        <div className="history-list">
          {threads.map((t) => (
            <div className="thread" key={t.id}>
              <button
                disabled={busy}
                className={"history-item " + (cid === t.id ? "selected" : "")}
                onClick={guard(async () =>
                  reset(t.id, (await getConversation(t.id)).messages),
                )}
              >
                <span>{t.title}</span>
              </button>
              <button
                title="Rename chat"
                disabled={busy}
                onClick={guard(async () => {
                  const text = prompt("Rename chat", t.title)?.trim();
                  if (text) {
                    await mutate("/api/conversations/" + t.id, "PATCH", {
                      text,
                    });
                    refresh((x) => x + 1);
                  }
                })}
              >
                <Pencil size={13} />
              </button>
              <button
                title="Delete chat"
                disabled={busy}
                onClick={guard(async () => {
                  if (confirm("Delete this conversation permanently?")) {
                    await mutate("/api/conversations/" + t.id, "DELETE");
                    if (cid === t.id) reset();
                    refresh((x) => x + 1);
                  }
                })}
              >
                <Trash2 size={13} />
              </button>
            </div>
          ))}
          {!threads.length && (
            <small>
              {query ? "No matching chats" : "Your chats will appear here."}
            </small>
          )}
        </div>
        <div className="sidebar-bottom">
          <div className="profile">
            <div className="avatar">N</div>
            <div>
              <b>NEXUS AI · 0.6.0</b>
              <small>
                {effective === "ollama" ? "Ollama" : effective} · SQLite history
              </small>
            </div>
          </div>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <div className="top-left">
            <button
              className="icon-btn mobile-menu"
              onClick={() => setMobile(true)}
            >
              <Menu size={20} />
            </button>
            <span className="crumb">Workspace /</span>
            <b>{modes[page]}</b>
          </div>
          <button className="provider-pill" onClick={() => show("models")}>
            <i className={"dot " + (model ? "online" : "")} />
            {model || "Choose model"}
          </button>
        </header>
        {error && (
          <div className="notice" role="alert">
            {error}
            <button onClick={() => setError("")}>
              <X size={16} />
            </button>
          </div>
        )}
        <Video
          active={page === "video"}
          configured={routes.gemini_configured}
        />
        <Studio model={model} provider={effective} active={page === "studio"} />
        {page === "chat" ? (
          <section
            className={"chat-area " + (!messages.length ? "welcome" : "")}
          >
            <div
              ref={scroll}
              className="scroll"
              onScroll={(e) => {
                const el = e.currentTarget;
                follow.current =
                  el.scrollHeight - el.scrollTop - el.clientHeight < 80;
              }}
            >
              {!messages.length ? (
                <div className="welcome-content">
                  <div className="orb-wrap">
                    <div className="orb">
                      <Sparkles size={32} />
                    </div>
                    <div className="orb-ring ring-one" />
                    <div className="orb-ring ring-two" />
                  </div>
                  <h1>
                    What can we <em>create</em> together?
                  </h1>
                  <p className="welcome-sub">
                    Start with a question, a document or a few lines of code.
                  </p>
                  <div className="prompt-grid">
                    {starters.map(([Icon, title, desc, prefill], i) => (
                      <button
                        className="prompt-card"
                        key={title}
                        onClick={() => {
                          if (i === 3) return show("memory");
                          setInput(prefill);
                          setWeb(i === 2);
                          setPasted([]);
                          setAgent(i === 0 ? "code" : "general");
                          if (i === 1) upload.current.click();
                          box.current.focus();
                        }}
                      >
                        <Icon size={19} />
                        <b>{title}</b>
                        <span>{desc}</span>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="conversation">
                  {messages.map((m, i) => (
                    <div key={i} className={"message " + m.role}>
                      <div className="message-avatar">
                        {m.role === "user" ? "Y" : <Command size={15} />}
                      </div>
                      <div className="message-body">
                        <b>{m.role === "user" ? "You" : "NEXUS"}</b>
                        {m.role === "user" ||
                        (busy && i === messages.length - 1) ? (
                          <p>{m.content}</p>
                        ) : (
                          <Answer text={m.content} />
                        )}
                      </div>
                    </div>
                  ))}
                  {status && <div className="typing">{status}</div>}
                </div>
              )}
            </div>
            <div className="composer-wrap">
              <form
                className="composer"
                onSubmit={(e) => {
                  e.preventDefault();
                  send();
                }}
              >
                {file && (
                  <button
                    type="button"
                    className="chip"
                    disabled={busy}
                    onClick={() => setFile(null)}
                  >
                    {file.name} <X size={15} />
                  </button>
                )}
                {isImage &&
                  !busy &&
                  (effective === "ollama" ? (
                    visionControls
                  ) : (
                    <small>Switch to local Ollama to analyze images.</small>
                  ))}
                {web && (
                  <div className="web-choice">
                    <select
                      aria-label="Search provider"
                      value={engine}
                      onChange={(e) => {
                        setEngine(e.target.value);
                        setPasted([]);
                      }}
                      disabled={busy}
                    >
                      <option value="auto">Auto</option>
                      <option value="duckduckgo">DuckDuckGo</option>
                      <option value="instant">DDG Instant Answer</option>
                      <option value="brave">Brave</option>
                      <option value="wikipedia">Wikipedia</option>
                      <option value="google news">Google News</option>
                    </select>
                    <small>
                      {pasted.length
                        ? "Using only pasted sources."
                        : engine === "auto"
                          ? "Up to 400 characters may go to DuckDuckGo, Brave, Wikipedia or Google News."
                          : "Selected provider only · up to 400 characters."}
                      {browserSearch &&
                        " Opens a temporary browser window. Complete verification if asked. Results return automatically."}
                      {!pasted.length &&
                        routes.search_proxy &&
                        (engine === "auto" ||
                          engine === "duckduckgo" ||
                          (engine === "brave" && !routes.brave_direct)) &&
                        " SerpApi enabled · may use credits."}
                    </small>
                  </div>
                )}
                {web &&
                  (engine === "duckduckgo" || engine === "brave") &&
                  input.trim() &&
                  !busy && (
                    <small>
                      <a
                        className="open-search"
                        rel="noopener noreferrer"
                        target="_blank"
                        href={
                          (engine === "brave"
                            ? "https://search.brave.com/search?q="
                            : "https://duckduckgo.com/?q=") +
                          encodeURIComponent(input.trim().slice(0, 400))
                        }
                      >
                        Open {engine === "brave" ? "Brave" : "DuckDuckGo"} in
                        browser ↗
                      </a>{" "}
                      · Copy results to import below.
                    </small>
                  )}
                {web &&
                  (engine === "brave" || engine === "duckduckgo") &&
                  !busy && (
                    <ResultImport
                      rows={pasted}
                      setRows={(x) => {
                        setError("");
                        setPasted(x);
                      }}
                    />
                  )}
                <textarea
                  ref={box}
                  disabled={busy}
                  rows={2}
                  maxLength={8000}
                  placeholder="Message NEXUS…"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (
                      e.key === "Enter" &&
                      !e.shiftKey &&
                      !e.nativeEvent.isComposing
                    ) {
                      e.preventDefault();
                      send();
                    }
                  }}
                />
                <input
                  type="file"
                  ref={upload}
                  hidden
                  onChange={(e) => {
                    attach(e.target.files[0]);
                    e.target.value = "";
                  }}
                />
                <div className="composer-bottom">
                  <div className="composer-tools">
                    <button
                      type="button"
                      title="Attach file"
                      disabled={busy}
                      onClick={() => upload.current.click()}
                    >
                      <Paperclip size={17} />
                    </button>
                    <button
                      type="button"
                      className={web ? "chip on" : "chip"}
                      aria-pressed={web}
                      disabled={busy}
                      onClick={() => {
                        setWeb(!web);
                        setPasted([]);
                      }}
                    >
                      <Globe2 size={15} />
                      Web
                    </button>
                    <select
                      aria-label="Agent"
                      disabled={busy}
                      value={agent}
                      onChange={(e) => setAgent(e.target.value)}
                    >
                      <option value="general">General</option>
                      <option value="code">Coding</option>
                      {agents.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.name}
                        </option>
                      ))}
                    </select>
                    <select
                      aria-label="Choose model"
                      disabled={busy}
                      value={model}
                      onChange={(e) => pick(e.target.value)}
                    >
                      {!model && <option value="">Choose model</option>}
                      {models.map((m) => (
                        <option key={m.id}>{m.id}</option>
                      ))}
                    </select>
                  </div>
                  {busy ? (
                    <button
                      className="send-btn"
                      type="button"
                      title="Stop"
                      onClick={(e) => {
                        e.preventDefault();
                        abort.current.abort();
                      }}
                    >
                      <Square size={14} />
                    </button>
                  ) : (
                    <button
                      className="send-btn"
                      disabled={!input.trim() || !model || blocked}
                      title="Send"
                    >
                      <ArrowUp size={19} />
                    </button>
                  )}
                </div>
              </form>
              <div className="composer-hint">
                {effective !== "ollama"
                  ? "Remote mode sends prompts, memory and document excerpts to the provider."
                  : file
                    ? "One turn only · first 5,000 text characters or one vision image"
                    : "PDF, DOCX, XLSX, text, code or image · 5 MB maximum"}
              </div>
            </div>
          </section>
        ) : page === "studio" || page === "video" ? null : (
          <section className="panel-page">
            <div className="page-heading">
              <div className="eyebrow">NEXUS WORKSPACE</div>
              <h1>{modes[page]}</h1>
            </div>
            {page === "apps" && <Apps model={model} />}
            {page === "directory" && <Directory />}
            {page === "agents" && (
              <>
                <p>
                  Choose a prompt profile in chat. Agents can guide replies and
                  review code. They do not run commands.
                </p>
                <form
                  className="tool-card"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const form = e.target;
                    guard(async () => {
                      const data = await mutate(
                        "/api/agents",
                        "POST",
                        Object.fromEntries(new FormData(form)),
                      );
                      setAgents(data.agents);
                      setAgent(String(data.agents.at(-1).id));
                      form.reset();
                    })();
                  }}
                >
                  <input
                    name="name"
                    placeholder="Agent name"
                    required
                    maxLength={36}
                  />
                  <textarea
                    name="text"
                    placeholder="Instructions for this agent"
                    required
                    maxLength={800}
                  />
                  <button className="primary-btn">Create agent</button>
                </form>
                {agents.map((a) => (
                  <div className="plugin-card" key={a.id}>
                    <button
                      onClick={() => {
                        setAgent(String(a.id));
                        show("chat");
                      }}
                    >
                      {a.name} · Use in chat
                    </button>
                    <button
                      title="Delete agent"
                      onClick={guard(async () => {
                        if (confirm("Delete this agent?")) {
                          setAgents(
                            (await mutate("/api/agents/" + a.id, "DELETE"))
                              .agents,
                          );
                          if (agent === String(a.id)) setAgent("general");
                        }
                      })}
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                ))}
              </>
            )}
            {page === "memory" && (
              <div className="tool-card">
                <p>
                  Saved preferences apply to every chat, including remote
                  providers. Leave blank and save to clear. Avoid passwords and
                  sensitive details.
                </p>
                <textarea
                  rows={5}
                  maxLength={800}
                  placeholder="Explain Java in Hinglish with short examples."
                  value={memory}
                  onChange={(e) => {
                    setMemory(e.target.value);
                    setSaved(false);
                  }}
                />
                <button
                  className="primary-btn"
                  onClick={guard(async () => {
                    setMemory(
                      (await mutate("/api/memory", "PUT", { text: memory }))
                        .memory,
                    );
                    setSaved(true);
                  })}
                >
                  {saved ? "Saved" : "Save memory"}
                </button>
              </div>
            )}
            {page === "models" && (
              <div className="tool-card">
                {provider && <p>Provider · {effective}</p>}
                <p>
                  {routes.gemini_configured
                    ? "Google key saved. Refresh models to check Google’s catalog. Listing does not guarantee free quota. Check your plan before use."
                    : "Optional cloud models · Run SETUP-GEMINI.cmd and restart to add Google Gemini. Google may charge for requests."}
                </p>
                {loadingModels && <p role="status">Loading models…</p>}
                {modelError && <p role="alert">{modelError}</p>}
                {models.map((m) => (
                  <button
                    key={m.id}
                    className="chip"
                    onClick={() => {
                      if (pick(m.id)) show("chat");
                    }}
                  >
                    {m.id} {model === m.id && <Check size={16} />}
                  </button>
                ))}
                <button
                  className="primary-btn"
                  disabled={loadingModels || !!progress}
                  onClick={guard(discover)}
                >
                  <RefreshCw size={14} /> Refresh models
                </button>
                {provider === "ollama" && !google && (
                  <>
                    <p>
                      Optional downloads in PowerShell. Refresh models after
                      installing. For coding on a larger model
                    </p>
                    <code>ollama pull qwen2.5-coder:7b</code>
                    <p>
                      Images automatically use an installed local vision model.
                      Your text model stays selected.
                    </p>
                    {model && !google && visionControls}
                  </>
                )}
              </div>
            )}
            {page === "plugins" &&
              plugins.map((p) => (
                <div className="plugin-card" key={p.id}>
                  <div className="plugin-info">
                    <b>{p.name}</b>
                    <span>{p.description}</span>
                  </div>
                  <button
                    aria-label={"Toggle " + p.name}
                    className={"toggle " + (p.enabled ? "enabled" : "")}
                    onClick={guard(async () => {
                      const res = await togglePlugin(p.id, !p.enabled);
                      setPlugins(
                        plugins.map((x) => (x.id === p.id ? res.plugin : x)),
                      );
                    })}
                  >
                    <i />
                  </button>
                </div>
              ))}
            {page === "calculator" && (
              <form
                className="tool-card"
                onSubmit={(e) => {
                  e.preventDefault();
                  setResult("");
                  guard(async () =>
                    setResult(
                      String(
                        (await runPlugin("calculator", { expression: expr }))
                          .result.result,
                      ),
                    ),
                  )();
                }}
              >
                <label>Expression</label>
                <input value={expr} onChange={(e) => setExpr(e.target.value)} />
                <button className="primary-btn">Calculate</button>
                <strong>{result}</strong>
              </form>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
