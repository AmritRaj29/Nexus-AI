import { useState, useEffect, useRef } from "react";
import { request } from "./api";
import "./tools.css";
const path = "/api/directory";
const empty = { name: "", email: "", status: "active" };
export default function Directory() {
  const [page, setPage] = useState({ items: [] }),
    [person, set] = useState(null),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [filter, select] = useState({ email: "", status: "all" }),
    [counts, count] = useState({}),
    [history, trail] = useState([]);
  const seq = useRef(0);
  async function load(stack = [], criteria = filter) {
    const id = ++seq.current;
    wait(true);
    fail("");
    try {
      const data = await request(
        path +
          "/search?" +
          new URLSearchParams({
            status: criteria.status || "all",
            ...(stack.length ? { before: stack.at(-1) } : {}),
          }),
        {
          method: "POST",
          body: JSON.stringify({ email: criteria.email || "" }),
        },
      );
      if (id !== seq.current) return;
      setPage(data);
      trail(stack);
      if (!stack.length) {
        const stats = await request(path + "/counts");
        if (id === seq.current) count(stats);
      }
    } catch (e) {
      if (id === seq.current) fail(e.message);
    } finally {
      if (id === seq.current) wait(false);
    }
  }
  useEffect(() => {
    load();
  }, []);
  async function save(method) {
    if (
      method === "DELETE" &&
      !confirm("Permanently delete " + person.email + "?")
    )
      return;
    wait(true);
    fail("");
    try {
      await request(
        path +
          (person.id ? "/" + person.id + "?revision=" + person.revision : ""),
        {
          method,
          body: method === "DELETE" ? undefined : JSON.stringify(person),
        },
      );
      set(null);
      select({ email: "", status: "all" });
      await load([], {});
    } catch (e) {
      fail(e.message);
      wait(false);
    }
  }
  return (
    <div className="nx">
      <div className="nxbar">
        <span>{page.engine || "Connecting…"} · Local operator</span>
        <button
          className="accent"
          disabled={busy || !!person}
          onClick={() => set(empty)}
        >
          + Add user
        </button>
      </div>
      <div className="nxstats">
        {["Total", "Active", "Suspended"].map((s, i) => (
          <div key={s}>
            {s}
            <b>
              {[
                (counts.active || 0) + (counts.suspended || 0),
                counts.active || 0,
                counts.suspended || 0,
              ][i].toLocaleString()}
            </b>
          </div>
        ))}
      </div>
      <p>
        Directory profiles only. Status is a record label. Chats and credentials
        stay separate.
      </p>
      {error && <div role="alert">{error}</div>}
      {person ? (
        <form
          className="nxbox"
          onSubmit={(e) => {
            e.preventDefault();
            save(person.id ? "PUT" : "POST");
          }}
        >
          <strong>{person.id ? "Edit user #" + person.id : "New user"}</strong>
          <label>
            Full name
            <input
              autoFocus
              required
              maxLength={120}
              value={person.name}
              onChange={(e) => set({ ...person, name: e.target.value })}
            />
          </label>
          <label>
            Email
            <input
              required
              type="email"
              maxLength={254}
              value={person.email}
              onChange={(e) => set({ ...person, email: e.target.value })}
            />
          </label>
          <label>
            Status
            <select
              value={person.status}
              onChange={(e) => set({ ...person, status: e.target.value })}
            >
              <option>active</option>
              <option>suspended</option>
            </select>
          </label>
          <div className="nxbar">
            <button disabled={busy} className="accent">
              Save user
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                set(null);
                load();
              }}
            >
              Cancel
            </button>
            {person.id && (
              <button
                disabled={busy}
                type="button"
                className="danger"
                onClick={() => save("DELETE")}
              >
                Delete user
              </button>
            )}
          </div>
        </form>
      ) : (
        <>
          <form
            className="nxbar"
            onSubmit={(e) => {
              e.preventDefault();
              load();
            }}
          >
            <input
              aria-label="Exact email"
              placeholder="Search by exact email"
              value={filter.email}
              onChange={(e) => select({ ...filter, email: e.target.value })}
            />
            <select
              aria-label="Filter status"
              value={filter.status}
              onChange={(e) => select({ ...filter, status: e.target.value })}
            >
              <option value="all">Any status</option>
              <option>active</option>
              <option>suspended</option>
            </select>
            <button disabled={busy}>Search</button>
          </form>
          {page.items.map((row) => (
            <div key={row.id} className="nxbar nxrow">
              <div>
                <strong>{row.name}</strong>
                <small>{row.email}</small>
              </div>
              <span className={row.status}>{row.status}</span>
              <button onClick={() => set(row)}>Edit</button>
            </div>
          ))}
          {busy
            ? "Loading…"
            : !page.items.length &&
              !error && <div className="nxbox">No matching users</div>}
          <div className="nxbar">
            <button
              disabled={!history.length || busy}
              onClick={() => load(history.slice(0, -1))}
            >
              Previous
            </button>
            Page {history.length + 1}
            <button
              disabled={!page.more || busy}
              onClick={() => load([...history, page.items.at(-1).id])}
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}
