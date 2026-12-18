import { useState } from "react";

// Parse only an explicit paste. Inert template nodes never enter the live DOM.
function parseResults(clipboard) {
  const markup = clipboard.getData("text/html");
  if (markup.length > 3000000) throw Error("Copy a smaller selection.");
  const results = new Map();
  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();
  const add = (raw, title, text) => {
    try {
      let u = new URL(raw, "https://duckduckgo.com/");
      if (u.hostname.endsWith("duckduckgo.com") && u.searchParams.has("uddg"))
        u = new URL(u.searchParams.get("uddg"));
      if (
        !["http:", "https:"].includes(u.protocol) ||
        u.username ||
        u.password ||
        /(^|\.)(duckduckgo\.com|search\.brave\.com)$/.test(u.hostname) ||
        u.href.length > 2000
      )
        return;
      const body = clean(text);
      if (body.length >= 12 && !results.has(u.href))
        results.set(u.href, {
          href: u.href,
          title: clean(title).slice(0, 100) || u.hostname,
          body: body.slice(0, 350),
        });
    } catch {}
  };
  if (markup) {
    const t = document.createElement("template");
    t.innerHTML = markup;
    for (const link of t.content.querySelectorAll("a[href]")) {
      const row = link.closest('article,[data-type="web"],.result,.snippet,tr');
      const title = link.textContent;
      let snippet = row?.querySelector(
        '[data-result="snippet"],[data-testid="result-snippet"],.snippet-description,.result__snippet,.content',
      )?.textContent;
      if (!snippet && row?.tagName === "TR")
        snippet =
          row.nextElementSibling?.querySelector(".result-snippet")?.textContent;
      if (!snippet) {
        let node = link.parentElement;
        while (node && node.textContent.length < title.length + 20)
          node = node.parentElement;
        if (node && node.querySelectorAll("a[href]").length <= 3)
          snippet = node.textContent.replace(title, "");
      }
      if (snippet) add(link.getAttribute("href"), title, snippet);
    }
  }
  if (!results.size) {
    for (const line of clipboard.getData("text/plain").split(/\r?\n/)) {
      const hit = line.trim().match(/^(https?:\/\/\S+)\s+(.+)$/);
      if (hit) add(hit[1], "", hit[2]);
    }
  }
  return Array.from(results.values()).slice(0, 4);
}
export default function ResultImport({ rows, setRows }) {
  const [error, setError] = useState("");
  return (
    <details className="import" open={rows.length > 0 || undefined}>
      <summary>
        {rows.length
          ? rows.length + " pasted sources · review before sending"
          : "Paste browser results"}
      </summary>
      {rows.length ? (
        <>
          <p>
            These excerpts replace live search for this turn. Links are saved
            with the reply.
          </p>
          {rows.map((r) => (
            <div key={r.href}>
              <button
                type="button"
                onClick={() => setRows(rows.filter((x) => x.href !== r.href))}
              >
                Remove
              </button>
              <b>{r.title}</b>
              <p>{r.href}</p>
              <p>{r.body}</p>
            </div>
          ))}
        </>
      ) : (
        <>
          <p>
            Copy titles, links and snippets in the search tab. Or paste one URL
            followed by a short excerpt per line.
          </p>
          <input
            readOnly
            aria-label="Paste results"
            placeholder="Paste here with Ctrl + V"
            onPaste={(e) => {
              e.preventDefault();
              try {
                let items = parseResults(e.clipboardData);
                setError(
                  items.length
                    ? ""
                    : "No links with snippets found. Paste a URL and excerpt together.",
                );
                setRows(items);
              } catch (err) {
                setError(err.message);
              }
            }}
          />
          {error && <p role="alert">{error}</p>}
        </>
      )}
    </details>
  );
}
