import { useEffect, useState } from "react";
import { API, request } from "./api";
const path = "/api/apps";
const initial = JSON.stringify(
  {
    title: "Study desk",
    description: "Plan projects and track deadlines",
    accent: "#adccff",
    pages: [
      {
        name: "Projects",
        fields: [
          { name: "Title", type: "text" },
          { name: "Progress", type: "number" },
        ],
      },
      {
        name: "Deadlines",
        fields: [
          { name: "Task", type: "text" },
          { name: "Due", type: "date" },
        ],
      },
    ],
  },
  null,
  2,
);
const post = (url, obj) =>
  request(path + url, { method: "POST", body: JSON.stringify(obj) });
export default function Apps({ model }) {
  const [brief, write] = useState(""),
    [plan, change] = useState(initial),
    [draft, set] = useState(null),
    [file, open] = useState("index.html"),
    [projects, list] = useState([]),
    [busy, wait] = useState(false),
    [message, report] = useState(""),
    [error, fail] = useState(""),
    [dirty, mark] = useState(false);
  async function run(action) {
    wait(true);
    fail("");
    report("");
    try {
      await action();
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  async function refresh() {
    list(await request(path));
  }
  useEffect(() => {
    run(refresh);
  }, []);
  function replace(next) {
    set(next);
    open("index.html");
    mark(false);
    change(next?.files["plan.json"] || initial);
  }
  async function save(copy) {
    const result = await post("", copy ? { ...draft, id: null } : draft);
    set(result);
    mark(false);
    report("Saved revision " + result.revision);
    await refresh();
  }
  async function download() {
    const response = await fetch(API + path + "/zip", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(draft),
    });
    if (!response.ok) throw Error((await response.json()).detail);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await response.blob());
    a.download = "nexus-app.zip";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    report(
      "Extract to a new folder, review the code and run START.cmd with Python 3.12.",
    );
  }
  function discard() {
    return !dirty || confirm("Discard unsaved work?");
  }
  return (
    <div className="nx">
      <div className="nxbar">
        <select
          aria-label="Open project"
          disabled={busy}
          value={draft?.id || ""}
          onChange={(e) => {
            const id = e.target.value;
            if (discard())
              run(async () =>
                replace(id ? await request(path + "/" + id) : null),
              );
          }}
        >
          <option value="">Open saved project</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              #{p.id} · {p.title} · r{p.revision}
            </option>
          ))}
        </select>
        <button
          disabled={busy}
          onClick={() => {
            if (discard()) {
              replace(null);
              report("");
              fail("");
              write("");
            }
          }}
        >
          New app
        </button>
      </div>
      {!draft ? (
        <>
          <div className="nxbox">
            <strong>Plan a record management app</strong>
            <textarea
              disabled={busy}
              aria-label="App brief"
              rows="3"
              placeholder="A library with books, borrowers and due dates…"
              value={brief}
              onChange={(e) => write(e.target.value)}
            />
            <p>
              Planning sends your brief to {model || "the selected model"}.
              Remote calls may cost credits. Or edit the plan below offline.
            </p>
            <button
              disabled={busy || !model || brief.trim().length < 3}
              onClick={() =>
                run(async () => {
                  change(
                    JSON.stringify(
                      await post("/plan", { model, brief }),
                      null,
                      2,
                    ),
                  );
                  mark(true);
                })
              }
            >
              Generate plan
            </button>
          </div>
          <label>
            Editable plan · text, number or date
            <textarea
              disabled={busy}
              className="source"
              rows={12}
              value={plan}
              onChange={(e) => {
                change(e.target.value);
                mark(true);
              }}
            />
          </label>
          <button
            className="accent"
            disabled={busy}
            onClick={() =>
              run(async () => {
                replace(await post("/build", JSON.parse(plan)));
                mark(true);
              })
            }
          >
            Build full-stack app
          </button>
        </>
      ) : (
        <>
          <div className="nxbar">
            {Object.keys(draft.files).map((name) => (
              <button
                className={file === name ? "accent" : ""}
                key={name}
                onClick={() => open(name)}
              >
                {name}
              </button>
            ))}
          </div>
          <textarea
            disabled={busy}
            spellCheck={false}
            aria-label="App source"
            className="source"
            rows="18"
            readOnly={file === "schema.sql"}
            value={draft.files[file]}
            onChange={(e) => {
              set({
                ...draft,
                files: { ...draft.files, [file]: e.target.value },
              });
              mark(true);
              report("");
            }}
          />
          <div className="nxbar">
            <button
              disabled={busy}
              onClick={() =>
                run(async () => report((await post("/check", draft)).message))
              }
            >
              Check files
            </button>
            <button disabled={busy} onClick={() => run(() => save(false))}>
              Save project
            </button>
            {draft.id && (
              <button disabled={busy} onClick={() => run(() => save(true))}>
                Save a copy
              </button>
            )}
            <button
              className="accent"
              disabled={busy}
              onClick={() => run(download)}
            >
              Export app ZIP
            </button>
          </div>
          <p>
            {dirty ? "Unsaved changes · " : ""}Python 3.12 · SQLite ·
            Single-user localhost. Save before leaving this page.
          </p>
        </>
      )}
      {error && <div role="alert">{error}</div>}
      <div role="status">{busy ? "Working…" : message}</div>
    </div>
  );
}
