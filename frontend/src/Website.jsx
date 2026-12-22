import { useState, useRef } from "react";
import { Sparkles, Download, Monitor, Smartphone, X } from "lucide-react";

function saveHTML(html, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([html], { type: "text/html;charset=utf-8" }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
export default function Website({
  model,
  provider,
  locked,
  files,
  onAdd,
  call,
  preview,
}) {
  const panel = useRef(null),
    ctl = useRef(null);
  const [prompt, write] = useState(""),
    [draft, show] = useState(null),
    [prior, storePrior] = useState(null),
    [busy, setBusy] = useState(false),
    [error, warn] = useState(""),
    [phone, toggle] = useState(false);
  const base =
    draft?.design.brand
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "") || "project";
  let path = "site-" + base + ".html",
    n = 2;
  const names = new Set(Object.keys(files).map((p) => p.toLowerCase()));
  while (names.has(path)) path = "site-" + base + "-" + n++ + ".html";
  async function generate() {
    if (!model || busy || !prompt.trim()) return;
    setBusy(true);
    warn("");
    ctl.current = new AbortController();
    try {
      const next = await call(
        "/website",
        { task: prompt.trim(), model, previous: draft?.design || null },
        "POST",
        ctl.current.signal,
      );
      storePrior(draft);
      show(next);
      if (window.matchMedia("(max-width:780px)").matches)
        requestAnimationFrame(() => {
          if (panel.current?.open)
            panel.current.scrollTop = panel.current.scrollHeight;
        });
      write("");
    } catch (e) {
      warn(
        e.name === "AbortError"
          ? "Cancelled. Your files are unchanged."
          : e.message,
      );
    } finally {
      setBusy(false);
    }
  }
  function close() {
    if (busy) ctl.current.abort();
    panel.current.close();
  }
  return (
    <>
      <button
        className="st-action"
        disabled={locked}
        onClick={() => panel.current.showModal()}
      >
        <Sparkles />
        Static builder
      </button>
      <dialog
        ref={panel}
        className="site-dialog"
        aria-label="Website builder"
        onCancel={(e) => {
          e.preventDefault();
          close();
        }}
      >
        <div className="st-row">
          <b>Website builder</b>
          <small>{model || "Choose a model"}</small>
          <button aria-label="Close builder" onClick={close}>
            <X />
          </button>
        </div>
        <div className="site-body">
          <div className="site-controls">
            <div className="eyebrow">
              {draft ? "REFINE DESIGN" : "NEW WEBSITE"}
            </div>
            <h2>{draft ? draft.design.brand : "What are you building?"}</h2>
            <p>
              {draft
                ? "Describe the changes. The model receives the previous design with your instructions."
                : "Describe your audience, brand, sections and visual style. Include any exact text you want to keep."}
            </p>
            <textarea
              aria-label="Website brief"
              value={prompt}
              maxLength={1200}
              disabled={busy}
              placeholder={
                draft
                  ? "Make the design lighter and add a FAQ…"
                  : "Example: Design an editorial page for a pottery studio called Clay. Use earthy orange, a class schedule and a beginner FAQ."
              }
              onChange={(e) => write(e.target.value)}
            />
            <small>
              {provider === "ollama"
                ? "Ollama"
                : "Remote API · may use credits"}{" "}
              · Up to two model calls per request
            </small>
            {busy ? (
              <>
                <p role="status">
                  Designing sections and checking three screen sizes…
                </p>
                <button onClick={() => ctl.current.abort()}>Cancel</button>
              </>
            ) : (
              <button
                className="st-action"
                disabled={!model || !prompt.trim()}
                onClick={generate}
              >
                <Sparkles />
                {draft ? "Revise design" : "Generate website"}
              </button>
            )}
            {error && <p role="alert">{error}</p>}
            {draft && (
              <>
                <div className="st-actions">
                  {prior && (
                    <button
                      disabled={busy}
                      onClick={() => {
                        show(prior);
                        storePrior(draft);
                      }}
                    >
                      Compare version
                    </button>
                  )}
                  <button
                    disabled={busy}
                    onClick={() => {
                      if (
                        confirm(
                          "Clear this draft and start another site? Project files stay unchanged.",
                        )
                      ) {
                        show(null);
                        storePrior(null);
                        write("");
                        warn("");
                      }
                    }}
                  >
                    Start over
                  </button>
                </div>
                <div className="site-audit">
                  <b>
                    {draft.checked.length
                      ? draft.issues.length
                        ? "Review needed"
                        : "Layout checks passed"
                      : "Check manually"}
                  </b>
                  <small>
                    {draft.checked.map((w) => w + "px").join(" · ")}
                  </small>
                  {draft.adjusted && (
                    <small>
                      Adjusted headline and spacing, then rechecked.
                    </small>
                  )}
                  {draft.issues.map((v, i) => (
                    <small key={i}>{v}</small>
                  ))}
                </div>
                <button
                  disabled={busy}
                  onClick={() => {
                    try {
                      if (
                        Object.values(files).reduce((n, s) => n + s.length, 0) +
                          draft.content.length >
                        200000
                      )
                        throw Error("Project full. Download the HTML instead.");
                      onAdd(path, draft.content);
                      close();
                    } catch (e) {
                      warn(e.message);
                    }
                  }}
                >
                  Add to project
                </button>
                <button
                  disabled={busy}
                  onClick={() => saveHTML(draft.content, path)}
                >
                  <Download /> Download HTML
                </button>
                <small>
                  Creates {path}. Save your project to keep it. Drafts expire on
                  reload.
                </small>
              </>
            )}
          </div>
          <div className="site-view">
            <div className="st-row">
              <b>Static preview</b>
              <button aria-pressed={!phone} onClick={() => toggle(false)}>
                <Monitor />
                Desktop
              </button>
              <button aria-pressed={phone} onClick={() => toggle(true)}>
                <Smartphone />
                Mobile
              </button>
            </div>
            {draft ? (
              <iframe
                title="Generated website"
                sandbox=""
                style={{ maxWidth: phone ? "390px" : "100%" }}
                srcDoc={preview({ "index.html": draft.content }, "index.html")}
              />
            ) : (
              <div className="site-empty">
                <Sparkles />
                <h3>
                  {busy ? "Building your page…" : "Your page will appear here"}
                </h3>
                <p>
                  Review a responsive, standalone HTML page before adding it to
                  your project. Navigation works in the downloaded file.
                </p>
              </div>
            )}
          </div>
        </div>
      </dialog>
    </>
  );
}
