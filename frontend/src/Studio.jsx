import Interactive from "./Interactive";
import Website from "./Website";
import portfolio from "./portfolio.html?raw";
import { useState, useEffect, useRef } from "react";
import {
  Download,
  Plus,
  Save,
  Play,
  FileCode2,
  Github,
  Trash2,
  Undo2,
  Sparkles,
} from "lucide-react";
import { API } from "./api";
import { runJS } from "./runner";
import "./studio.css";

const demo = {
  "index.html": `<!doctype html>
<html lang="en">
<head>
  <title>Orbit</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <main>
    <small>01 / NIGHT SKY</small>
    <h1>Orbit</h1>
    <p>Explore the sky after dark.</p>
  </main>
</body>
</html>`,
  "style.css": `body {
  margin: 0;
  min-height: 100vh;
  display: grid;
  place-items: center;
  color: #f7f4ff;
  font: 16px system-ui;
  background: radial-gradient(circle at 78% 20%, #7652bf, #241b48 52%, #100e23);
}
small { letter-spacing: 3px; }
h1 { font-size: 64px; margin: 8px 0; }
p { color: #e0d5fa; }`,
  "test.js": `function secondLargest(numbers) {
  const unique = [...new Set(numbers)];
  return unique.sort((a, b) => b - a)[1];
}

console.assert(secondLargest([3, 8, 8, 5]) === 5, "Duplicates");
console.assert(secondLargest([-4, -2]) === -4, "Negative values");
console.assert(secondLargest([1]) === undefined, "Single value");
console.log("3 checks passed");`,
};
async function call(path = "", body, method = "POST", signal) {
  const r = await fetch(API + "/api/studio" + path, {
    method: body ? method : "GET",
    signal,
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (r.ok) return path === "/export" ? r.blob() : r.json();
  const d = await r.json();
  throw Error(
    typeof d.detail === "string"
      ? d.detail
      : "Check file names and project size. Use up to 32 files, 50k characters per file and 200k total.",
  );
}
function preview(files, name) {
  const template = document.createElement("template");
  const entry = name.endsWith(".html") ? name : "index.html";
  template.innerHTML =
    files[entry] || "<p>Add index.html to preview your project.</p>";
  // Resolve linked CSS from project memory, in document order, without fetching URLs.
  const base = new URL(entry, "https://project.invalid/");
  for (const link of template.content.querySelectorAll(
    "link[rel~=stylesheet][href]",
  )) {
    const raw = link.getAttribute("href").trim();
    if (!raw || /^(?:[a-z]+:|\/\/)/i.test(raw)) continue;
    try {
      const url = new URL(raw, base);
      const path = decodeURIComponent(url.pathname.slice(1));
      if (
        url.origin !== base.origin ||
        !path.endsWith(".css") ||
        !Object.hasOwn(files, path)
      )
        continue;
      const style = document.createElement("style");
      style.textContent = files[path].replaceAll("<", "\\3c ");
      if (link.media) style.media = link.media;
      link.replaceWith(style);
    } catch {
      /* Ignore invalid references. */
    }
  }
  // Allow basic static markup only. Keep external resources and navigation out.
  for (const el of template.content.querySelectorAll("*")) {
    if (
      !/^(HTML|HEAD|BODY|TITLE|STYLE|DIV|SPAN|HEADER|FOOTER|MAIN|ARTICLE|ASIDE|SECTION|NAV|P|H[1-6]|B|STRONG|I|EM|SMALL|BUTTON|A|LABEL|INPUT|TEXTAREA|UL|OL|LI|TABLE|TR|TH|TD|THEAD|TBODY|BR|HR|PRE|CODE|BLOCKQUOTE|MARK|DETAILS|SUMMARY)$/.test(
        el.tagName,
      )
    ) {
      el.remove();
      continue;
    }
    for (const a of [...el.attributes])
      if (
        ![
          "class",
          "id",
          "style",
          "type",
          "placeholder",
          "value",
          "open",
          "media",
          "aria-hidden",
        ].includes(a.name)
      )
        el.removeAttribute(a.name);
  }
  return (
    '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><meta name="viewport" content="width=device-width, initial-scale=1">' +
    template.innerHTML
  );
}
function WidePreview({ files, name }) {
  const dialog = useRef(null);
  const [phone, setPhone] = useState(false);
  return (
    <>
      <button onClick={() => dialog.current.showModal()}>Expand</button>
      <dialog
        className="preview-dialog"
        aria-label="Expanded preview"
        ref={dialog}
      >
        <div className="st-row">
          <b>Static preview</b>
          <button aria-pressed={!phone} onClick={() => setPhone(false)}>
            Desktop
          </button>
          <button aria-pressed={phone} onClick={() => setPhone(true)}>
            Mobile
          </button>
          <button onClick={() => dialog.current.close()}>Close</button>
        </div>
        <iframe
          title="Expanded project preview"
          style={{ maxWidth: phone ? "390px" : "100%" }}
          sandbox=""
          srcDoc={preview(files, name)}
        />
      </dialog>
    </>
  );
}
export default function Studio({ active, model, provider }) {
  const [files, setFiles] = useState(null),
    [rev, setRev] = useState(0),
    [dirty, setDirty] = useState(false),
    [name, select] = useState(""),
    [task, promptTask] = useState(""),
    [patch, review] = useState(null),
    [error, warn] = useState(""),
    [busy, wait] = useState(""),
    [output, log] = useState(""),
    [undo, remember] = useState(null);
  const controller = useRef(null);
  useEffect(() => {
    if (!active || files) return;
    let mounted = true;
    call()
      .then((d) => {
        if (!mounted) return;
        const f = d.revision ? d.files : demo;
        setRev(d.revision);
        setFiles(f);
        select(Object.keys(f)[0]);
      })
      .catch((e) => warn(e.message));
    return () => {
      mounted = false;
    };
  }, [active]);
  useEffect(() => {
    if (!dirty) return;
    function leave(e) {
      e.preventDefault();
      e.returnValue = "";
    }
    window.addEventListener("beforeunload", leave);
    return () => window.removeEventListener("beforeunload", leave);
  }, [dirty]);
  if (!active) return null;
  if (!files)
    return <p className="panel-page">{error || "Opening project…"}</p>;
  const code = files[name],
    lock = !!busy || !!patch;
  function update(next, path = name) {
    setFiles(next);
    select(path);
    setDirty(true);
    warn("");
    log("");
  }
  async function job(label, fn) {
    wait(label);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn(e.name === "AbortError" ? "Cancelled." : e.message);
    } finally {
      wait("");
    }
  }
  function add(path, body = "") {
    if (!path) return;
    if (
      !/^[\w][\w.-]*(\/[\w][\w.-]*)*$/.test(path) ||
      path.length > 140 ||
      path
        .split("/")
        .some(
          (p) =>
            p.endsWith(".") ||
            /^(con|aux|prn|nul|com[1-9]|lpt[1-9])(\.|$)/i.test(p),
        ) ||
      Object.keys(files).some((k) => {
        let a = k.toLowerCase(),
          b = path.toLowerCase();
        return a === b || a.startsWith(b + "/") || b.startsWith(a + "/");
      }) ||
      Object.keys(files).length >= 32 ||
      body.length > 50000
    )
      throw Error(
        "Use a unique file path such as src/main.js. Limit 32 files and 50k characters per file.",
      );
    remember(null);
    update({ ...files, [path]: body }, path);
  }
  async function github() {
    const raw = prompt(
      "Public GitHub file URL · github.com/owner/repo/blob/main/file.js",
    );
    if (!raw) return;
    const m = raw
      .trim()
      .match(
        /^https:\/\/github\.com\/([\w.-]+\/[\w.-]+)\/blob\/([\w.-]+)\/([\w./-]+)$/,
      );
    if (
      !m ||
      m
        .slice(1)
        .join("/")
        .split("/")
        .some((s) => s === ".." || s === "." || !s)
    )
      throw Error(
        "Use a public GitHub file link with a simple branch name and path.",
      );
    const r = await fetch(
      "https://raw.githubusercontent.com/" + m.slice(1).join("/"),
      {
        credentials: "omit",
        redirect: "error",
        referrerPolicy: "no-referrer",
        signal: AbortSignal.timeout(15000),
      },
    );
    if (!r.ok || Number(r.headers.get("Content-Length")) > 200000)
      throw Error("Unable to read this file. Choose a small public text file.");
    const text = await r.text();
    if (/[\x00\ufffd]/.test(text)) throw Error("Choose UTF-8 text.");
    add(prompt("Save as", m[3]), text);
  }
  function propose() {
    controller.current = new AbortController();
    return job("Preparing edit", async () => {
      const r = await call(
        "/propose",
        { task, path: name, content: code, model },
        "POST",
        controller.current.signal,
      );
      review(r);
    });
  }
  return (
    <section className="studio">
      <div className="st-bar">
        <div>
          <div className="eyebrow">PROJECT WORKSPACE</div>
          <h1>Coding Agent</h1>
        </div>
        <div className="st-actions">
          <Interactive
            model={model}
            provider={provider}
            locked={lock}
            files={files}
            call={call}
            onAdd={(next, path) => {
              remember(null);
              update(next, path);
            }}
          />
          <Website
            model={model}
            provider={provider}
            locked={lock}
            files={files}
            onAdd={add}
            call={call}
            preview={preview}
          />
          <small>
            {dirty
              ? "Unsaved changes"
              : rev
                ? "Saved · v" + rev
                : "Starter project"}
          </small>
          <button
            disabled={lock}
            onClick={() =>
              job("Saving", async () => {
                const d = await call("", { revision: rev, files }, "PUT");
                setRev(d.revision);
                setDirty(false);
              })
            }
          >
            <Save />
            Save
          </button>
          <button
            disabled={!!busy}
            onClick={() =>
              job("Exporting", async () => {
                const blob = await call("/export", { revision: rev, files });
                const a = document.createElement("a");
                a.href = URL.createObjectURL(blob);
                a.download = "nexus-project.zip";
                a.click();
                setTimeout(() => URL.revokeObjectURL(a.href), 5000);
              })
            }
          >
            <Download />
            ZIP
          </button>
        </div>
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="st-grid">
        <div className="st-panel">
          <div className="st-row">
            <b>Files</b>
            <button
              disabled={lock}
              title="Open portfolio starter in its own file"
              onClick={() =>
                job("Opening portfolio", () => {
                  const existing = Object.keys(files).find(
                    (p) => p.toLowerCase() === "portfolio.html",
                  );
                  if (existing) {
                    select(existing);
                    remember(null);
                    log("");
                    return;
                  }
                  add("portfolio.html", portfolio);
                })
              }
            >
              Portfolio
            </button>
            <button disabled={lock} onClick={() => job("Importing", github)}>
              <Github />
              Import
            </button>
            <button
              disabled={lock}
              onClick={() =>
                job("Creating", () =>
                  add(prompt("File path, e.g. src/main.js")?.trim()),
                )
              }
            >
              <Plus />
              New
            </button>
          </div>
          <div className="st-files">
            {Object.keys(files).map((p) => (
              <button
                key={p}
                disabled={lock}
                aria-pressed={name === p}
                onClick={() => {
                  select(p);
                  log("");
                  warn("");
                  remember(null);
                }}
              >
                <FileCode2 />
                {p}
              </button>
            ))}
          </div>
          <textarea
            className="st-code"
            aria-label="Source code"
            maxLength={50000}
            spellCheck={false}
            value={code}
            readOnly={lock}
            onChange={(e) => {
              remember(null);
              update({ ...files, [name]: e.target.value });
            }}
          />
          <div className="st-row">
            <small>
              {code.split("\n").length} lines · {code.length} chars
            </small>
            {undo && (
              <button
                disabled={lock}
                onClick={() => {
                  update(undo);
                  remember(null);
                }}
              >
                <Undo2 />
                Undo
              </button>
            )}
            <button
              title="Delete file"
              disabled={lock || Object.keys(files).length === 1}
              onClick={() => {
                if (confirm("Delete " + name + "?")) {
                  const f = { ...files };
                  delete f[name];
                  remember(null);
                  update(f, Object.keys(f)[0]);
                }
              }}
            >
              <Trash2 />
            </button>
          </div>
        </div>
        <div className="st-panel">
          {patch ? (
            <>
              <div className="st-row">
                <b>Review changes</b>
                {/\.(html|css)$/.test(name) && (
                  <WidePreview
                    files={{ ...files, [name]: patch.content }}
                    name={name}
                  />
                )}
                <button onClick={() => review(null)}>Discard</button>
                <button
                  className="st-action"
                  onClick={() => {
                    remember(files);
                    update({ ...files, [name]: patch.content });
                    review(null);
                  }}
                >
                  Apply edit
                </button>
              </div>
              <pre className="st-diff">
                {patch.diff.split("\n").map((line, i) => (
                  <div
                    key={i}
                    style={{
                      color: line.startsWith("+")
                        ? "#7ee8b8"
                        : line.startsWith("-")
                          ? "#ff9d9d"
                          : "inherit",
                    }}
                  >
                    {line || " "}
                  </div>
                ))}
              </pre>
            </>
          ) : name.endsWith(".js") ? (
            <>
              <div className="st-row">
                <b>Console</b>
                <button
                  disabled={lock}
                  onClick={() =>
                    job("Running", async () => log(await runJS(code)))
                  }
                >
                  <Play />
                  Run JS
                </button>
              </div>
              <pre>
                {output ||
                  "Run this file in an isolated worker. Synchronous JavaScript only. No DOM or network. 3 second limit."}
              </pre>
            </>
          ) : (
            <>
              <div className="st-row">
                <b>Live preview</b>
                <small>HTML + CSS</small>
                <WidePreview files={files} name={name} />
              </div>
              <iframe
                title="Static project preview"
                sandbox=""
                srcDoc={preview(files, name)}
              />
            </>
          )}
        </div>
      </div>
      <div className="st-prompt">
        <div className="st-row">
          <b>Ask for an edit</b>
          <small>
            {model || "Choose a model"} ·{" "}
            {provider === "ollama" ? "Ollama" : "Remote API"}
          </small>
        </div>
        <textarea
          aria-label="Edit request"
          disabled={lock}
          maxLength={1200}
          value={task}
          onChange={(e) => promptTask(e.target.value)}
          placeholder="Describe a change or ask the agent to fix a bug…"
        />
        <div className="st-row">
          <small>
            {busy ||
              (code.length > 7000
                ? "AI edits support files up to 7,000 characters."
                : "Sends only the open file and your request to the selected model.")}
          </small>
          {busy === "Preparing edit" ? (
            <button onClick={() => controller.current.abort()}>Cancel</button>
          ) : (
            <button
              className="st-action"
              disabled={lock || !task.trim() || !model || code.length > 7000}
              onClick={propose}
            >
              <Sparkles />
              Suggest edit
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
