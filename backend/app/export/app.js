const $ = (s) => document.querySelector(s);
function node(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
async function api(url, method = "GET", data) {
  const r = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!r.ok) throw Error((await r.json()).error);
  return r.json();
}
async function start() {
  const plan = await api("/plan.json");
  document.title = $("strong").textContent = plan.title;
  $("#about").textContent = plan.description;
  document.documentElement.style.setProperty("--accent", plan.accent);
  plan.pages.forEach((p, i) => {
    const a = node("a", p.name);
    a.href = "#" + i;
    $("nav").append(a);
  });
  let epoch = 0;
  async function route() {
    const token = ++epoch;
    const i = Number(location.hash.slice(1)) || 0;
    if (!Number.isInteger(i) || !plan.pages[i]) {
      location.hash = "0";
      return;
    }
    document.querySelectorAll("nav a").forEach((a, j) => {
      a.removeAttribute("aria-current");
      if (j === i) a.setAttribute("aria-current", "page");
    });
    const { name, fields } = plan.pages[i],
      url = "/api/" + i;
    $("h1").textContent = name;
    const form = $("form"),
      rows = $("#rows"),
      query = $("[type=search]"),
      status = $("[role=status]");
    query.value = "";
    rows.replaceChildren();
    form.replaceChildren();
    status.textContent = "Loading…";
    let records = [],
      editing;
    const inputs = fields.map((f) => {
      const l = node("label", f.name),
        input = node("input", "");
      input.required = true;
      input.maxLength = 500;
      input.type = f.type;
      input.step = "any";
      l.append(input);
      form.append(l);
      return input;
    });
    const submit = node("button", "Add record"),
      cancel = node("button", "Cancel");
    submit.type = "submit";
    cancel.type = "button";
    cancel.hidden = true;
    form.append(submit, cancel);
    cancel.onclick = () => {
      editing = null;
      form.reset();
      submit.textContent = "Add record";
      cancel.hidden = true;
    };
    async function change(method, data) {
      try {
        await api(url, method, data);
        if (token === epoch) await route();
      } catch (e) {
        if (token === epoch) status.textContent = e.message;
      }
    }
    form.onsubmit = (e) => {
      e.preventDefault();
      change(editing ? "PUT" : "POST", {
        id: editing,
        values: inputs.map((input) => input.value.trim()),
      });
    };
    function render() {
      rows.replaceChildren();
      const matches = records.filter((r) =>
        r.values.join(" ").toLowerCase().includes(query.value.toLowerCase()),
      );
      status.textContent = matches.length + " records";
      for (const r of matches) {
        const card = node("article", ""),
          edit = node("button", "Edit"),
          del = node("button", "Delete");
        r.values.forEach((value, j) =>
          card.append(node(j ? "p" : "strong", fields[j].name + " · " + value)),
        );
        edit.onclick = () => {
          editing = r.id;
          inputs.forEach((el, j) => (el.value = r.values[j]));
          submit.textContent = "Save changes";
          cancel.hidden = false;
          inputs[0].focus();
        };
        del.onclick = () => {
          if (confirm("Delete this record?")) change("DELETE", { id: r.id });
        };
        card.append(edit, del);
        rows.append(card);
      }
    }
    query.oninput = render;
    try {
      records = await api(url);
      if (token === epoch) render();
    } catch (e) {
      if (token === epoch) status.textContent = e.message;
    }
  }
  window.onhashchange = route;
  await route();
}
start().catch((e) => ($("[role=status]").textContent = e.message));
