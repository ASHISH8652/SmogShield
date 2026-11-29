(() => {
  const form = document.getElementById("form"), out = document.getElementById("plan"), btn = document.getElementById("go");
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; };
  const GROUPS = [["routines", "Daily routines"], ["indoor", "Indoor air"], ["alternatives", "Cleaner alternatives"]];

  function show(nodes) { out.replaceChildren(...nodes); out.focus(); }
  function render(d) {
    const g = el("div", "gauge"); g.style.borderLeftColor = d.air.colour;
    g.append(el("div", "num", String(d.air.aqi)), el("div", "lab", d.air.label + " air in " + d.air.place), el("p", "", d.plan.summary));
    const nodes = [g];
    for (const [key, title] of GROUPS) {
      const sec = el("section", "group"), ul = el("ul");
      sec.append(el("h2", "", title));
      for (const it of d.plan[key]) {
        const li = el("li"); li.append(el("h3", "", it.title), el("p", "", it.action), el("p", "why", "Why it matters: " + it.impact));
        ul.append(li);
      }
      sec.append(ul); nodes.push(sec);
    }
    show(nodes);
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const city = document.getElementById("city").value.trim();
    if (city.length < 2) { show([el("p", "error", "Enter your city to continue.")]); return; }
    btn.disabled = true; out.setAttribute("aria-busy", "true");
    out.replaceChildren(el("p", "empty", "Checking the air and building your plan..."));
    try {
      const res = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        city, commute: document.getElementById("commute").value, home: document.getElementById("home").value,
        language: document.getElementById("language").value, purifier: document.getElementById("purifier").checked,
        household: [...form.querySelectorAll("input[name=household]:checked")].map(i => i.value) }) });
      const data = await res.json();
      if (!res.ok) show([el("p", "error", data.error || "Something went wrong. Try again.")]); else render(data);
    } catch { show([el("p", "error", "Could not reach the server. Check your connection and try again.")]); }
    finally { btn.disabled = false; out.setAttribute("aria-busy", "false"); }
  });
})();
