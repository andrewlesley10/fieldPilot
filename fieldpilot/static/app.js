"use strict";
const $ = (s) => document.querySelector(s);
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const time = (iso, long = false) =>
  new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Colombo",
    hour: "2-digit",
    minute: "2-digit",
    ...(long ? { day: "numeric", month: "short" } : {}),
  }).format(new Date(iso));
const labels = {
  AWAITING_APPROVAL: "In review",
  NEEDS_INFO: "Needs info",
  ESCALATED: "Escalated",
  WRITTEN_BACK: "Written back",
  REJECTED: "Rejected",
};
let list = [],
  selected = "",
  filter = "All",
  mode = "",
  tab = "Plan",
  preview = null,
  busy = false,
  editing = false,
  view = "desk",
  timer;
const badge = (p) =>
  `<span class="badge p${Number(p) || 0}">P${Number(p) || "?"}</span>`;
const label = (s) => labels[s] || s.toLowerCase().replaceAll("_", " ");
function notify(message) {
  clearTimeout(timer);
  $("#status").textContent = message;
  timer = setTimeout(() => ($("#status").textContent = ""), 6000);
}
async function api(path, data) {
  const r = await fetch(
    "/api/" + path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-FieldPilot": "review",
          },
          body: JSON.stringify(data),
        },
  );
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw new Error(
      typeof err.detail === "string"
        ? err.detail
        : "Check the submitted values and try again.",
    );
  }
  return r.json();
}
function row() {
  return list.find((r) => r.id === selected);
}
function queue() {
  const filters = ["All", "In review", "Exceptions", "Closed"];
  $("#filters").innerHTML = filters
    .map(
      (f) =>
        `<button class="${f === filter ? "on" : ""}" data-filter="${f}">${f}</button>`,
    )
    .join("");
  const needle = $("#search").value.toLowerCase();
  const rows = list.filter((r) => {
    const t = r.data.ticket;
    const group = ["ESCALATED", "NEEDS_INFO"].includes(r.state)
      ? "Exceptions"
      : ["WRITTEN_BACK", "REJECTED"].includes(r.state)
        ? "Closed"
        : "In review";
    return (
      (group === filter || filter === "All") &&
      [t.title, t.description, t.number, t.customer]
        .join(" ")
        .toLowerCase()
        .includes(needle)
    );
  });
  $("#queue").innerHTML =
    rows
      .map((r) => {
        const d = r.data,
          t = d.ticket;
        return `<button class="item ${r.id === selected ? "selected" : ""}" data-row="${r.id}"><div class="line">${badge(d.plan?.priority || d.triage?.priority)}<code>${esc(t.number)}</code><small>${time(t.created)}</small></div><b>${esc(t.title)}</b><div class="line"><span class="dot ${r.state}"></span>${esc(label(r.state))}<small>${esc(t.customer)}</small></div></button>`;
      })
      .join("") || "<p>No matching incidents</p>";
}
function source(s) {
  const ref = esc(s.ref);
  const safe = /^\/(manuals\/G\w+\.pdf#page=\d+|api\/orders\/WO-\d+)$/.test(
    s.url,
  );
  return `<li>${esc(s.text)}<small>${safe ? `<a href="http://127.0.0.1:8741${esc(s.url)}" target="_blank" rel="noreferrer">${ref} ↗</a>` : ref}</small></li>`;
}
function dispatch(d, plan) {
  const opts = d.dispatch.candidates;
  return `<section><div class="line"><h2>Technician shortlist</h2><small>Arrive by ${time(d.dispatch.due, true)}</small></div>
 <div class="candidates">${opts
   .map(
     (c, i) =>
       `<div class="tech ${c.id === plan.technician ? "chosen" : ""}"><div class="line"><span class="avatar">${esc(c.name.slice(0, 1))}</span><b>${esc(c.name)}</b><strong>${c.score.toFixed(1)}</strong></div><p>${time(c.id === plan.technician ? plan.slot : c.start, true)} · ${c.travel} min travel</p><small>${c.risk ? "Tight arrival window" : i === 0 ? "Recommended" : "Alternative " + i}</small><details><summary>Score details</summary>${Object.entries(
         c.factors,
       )
         .map(
           ([k, v]) => `<div class="line">${esc(k)}<strong>${v}</strong></div>`,
         )
         .join("")}</details></div>`,
   )
   .join("")}</div></section>`;
}
function edit(d) {
  return `<section><h2>Revise work order</h2><form id="edits"><div class="pair"><label>Technician<select name="technician">${d.dispatch.candidates.map((c) => `<option value="${esc(c.id)}">${esc(c.name)} · ${time(c.start, true)}</option>`).join("")}</select></label><label>Priority<select name="priority">${Array.from({ length: d.triage.priority }, (_, i) => `<option value="${i + 1}" ${i + 1 === d.triage.priority ? "selected" : ""}>P${i + 1}</option>`).join("")}</select></label></div><label>Optional start time in Colombo<input type="datetime-local" name="slot"></label><label>Dispatcher note<textarea name="instruction" maxlength="300"></textarea></label><div class="actions"><button type="button" data-act="reset">Cancel</button><button class="primary">Preview changes</button></div></form></section>`;
}
function render() {
  const r = row(),
    out = $("#detail");
  if (!r) {
    out.innerHTML =
      "<h2>Waiting for incidents</h2><p>New reports will appear here automatically.</p>";
    return;
  }
  const d = r.data,
    t = d.ticket,
    a = d.triage,
    diag = d.diagnosis,
    plan = preview?.plan || d.plan;
  const pending = r.state === "AWAITING_APPROVAL";
  const tags = [
    ...(a?.flags || []),
    ...(diag?.confidence < 0.7 ? ["Low confidence • verify diagnosis"] : []),
    ...(d.dispatch?.candidates[0]?.risk ? ["SLA risk"] : []),
  ];
  out.innerHTML = `<div class="line meta"><code>${esc(t.number)}</code> / ${esc(t.customer)} / ${time(t.created, true)} <small>${esc(label(r.state))}</small></div>
 <h1>${esc(t.title)}</h1>
 <div class="tabs">${["Plan", "Work order", "Timeline"].map((s) => `<button data-tab="${s}" class="${tab === s ? "on" : ""}">${s}</button>`).join("")}</div>
 ${tags.map((s) => `<p class="alert">${esc(s)}</p>`).join("")}
 ${d.order ? `<div class="success">Work order ${esc(d.order)} saved · ${mode === "demo" ? "Local demo" : "ServiceNow"}</div>` : ""}
 ${d.error ? `<p class="alert">${esc(d.error)}</p>` : ""}
 ${a?.question ? `<section><h2>Draft clarification</h2>${esc(a.question)}</section>` : ""}
 <div id="content"></div>
 ${pending && !editing && tab !== "Timeline" ? `<footer><div><b>${esc(plan.name)} · ${time(plan.slot, true)}</b><small>${preview ? "Revised plan" : "Plan"} ${esc((preview?.hash || d.hash).slice(0, 10))} · ${plan.minutes} min</small></div><div class="actions"><button data-act="reject" class="reject">Reject</button><button data-act="${preview ? "reset" : "edit"}">${preview ? "Discard edits" : "Edit"}</button><button class="primary" data-act="approve">Approve${preview ? " edits" : ""} ✓</button></div></footer>` : ""}`;
  const body = $("#content");
  if (tab === "Timeline") {
    timeline(r.id).catch((e) => notify(e.message));
    return;
  }
  if (editing) {
    body.innerHTML = edit(d);
    return;
  }
  if (tab === "Work order") {
    body.innerHTML = plan
      ? `<section><h2>${esc(plan.summary)}</h2><pre>${esc(plan.note)}</pre></section><section><h2>Customer update · draft only</h2>${esc(plan.customer_message)}</section>`
      : "<p>No work order prepared.</p>";
    return;
  }
  body.innerHTML = `<section><div class="line"><h2>Customer report</h2>${badge(plan?.priority || a?.priority)}</div><p class="report">${esc(t.description)}</p>
 ${a ? `<div class="facts"><div><small>Asset</small><b>${esc(a.asset?.id || "Unconfirmed")}</b> ${esc(a.asset?.model)}</div><div><small>Fault</small>${esc(a.category)} ${esc(a.code)}</div><div><small>Priority rule · ${a.impact} × ${a.urgency}</small>${esc(a.reason)}</div></div>` : ""}</section>
 ${
   diag
     ? `<section class="safety"><h2>Safety notes</h2><ul>${diag.warnings.map(source).join("")}</ul></section>
 <section><div class="line"><h2>Likely causes</h2><small>${Math.round(diag.confidence * 100)}% confidence</small></div><ol>${diag.causes.map(source).join("")}</ol><div class="pair"><div><small>Required skills</small>${esc(diag.skills.join(", "))}</div><div><small>Possible parts</small>${esc(diag.parts.join(", ") || "Unconfirmed")}</div></div></section>`
     : ""
 }
 ${plan ? dispatch(d, plan) : ""}
 ${pending ? `<button data-act="refresh">Replan from current incident</button>` : ""}`;
}
async function timeline(id) {
  const r = await api("runs/" + id);
  if (tab !== "Timeline" || selected !== id) return;
  $("#content").innerHTML = r.trace
    .map(
      (e) =>
        `<section><small>${time(e.at, true)} · ${esc(e.kind)}</small><b>${esc(e.data.state || e.data.agent || e.data.decision || e.data.table)}</b> ${esc(e.data.reason)}<details><summary>Details</summary><pre>${esc(JSON.stringify(e.data, null, 2))}</pre></details></section>`,
    )
    .join("");
}
async function load() {
  const data = await api("runs");
  list = data.rows;
  mode = data.mode;
  $("#identity").textContent =
    (data.mode === "demo" ? "Demo · " : "ServiceNow · ") +
    data.evidence +
    " / " +
    data.user;
  $("#new").hidden = mode !== "demo";
  if (!row())
    selected =
      list.find((r) => r.state === "AWAITING_APPROVAL")?.id ||
      list[0]?.id ||
      "";
  queue();
  render();
}
async function action(fn) {
  if (busy) return;
  busy = true;
  try {
    await fn();
  } catch (e) {
    notify(e.message);
  } finally {
    busy = false;
  }
}
function reset() {
  editing = false;
  preview = null;
  tab = "Plan";
}
document.addEventListener("click", (e) =>
  action(async () => {
    const b = e.target.closest("button");
    if (!b) return;
    const { row: id, filter: f, tab: t, act } = b.dataset;
    if (id) {
      selected = id;
      reset();
      queue();
      render();
      $("#detail").scrollTop = 0;
      return;
    }
    if (f) {
      filter = f;
      queue();
      return;
    }
    if (t) {
      tab = t;
      editing = false;
      render();
      return;
    }
    if (b.id === "new") $("#modal").showModal();
    if (b.id === "cancel") $("#modal").close();
    if (b.id === "ops") {
      view = "ops";
      await operations();
      return;
    }
    if (b.id === "desk") {
      view = "desk";
      $("main").classList.remove("wide");
      $("#desk").className = "active";
      $("#ops").className = "";
      await load();
      return;
    }
    if (!act) return;
    if (act === "edit") {
      editing = true;
      render();
      return;
    }
    if (act === "reset") {
      reset();
      render();
      return;
    }
    const r = row();
    if (act === "refresh") await api("runs/" + r.id + "/refresh", {});
    else {
      const reason =
        act === "reject"
          ? prompt("Reason for rejection (duplicate, scope, evidence or other)")
          : "";
      if (act === "reject" && !reason?.trim()) return;
      if (act === "approve" && tab !== "Work order") {
        tab = "Work order";
        render();
        notify("Review the complete order, then confirm approval.");
        return;
      }
      await api("runs/" + r.id + "/decision", {
        decision: act,
        hash: act === "approve" && preview ? preview.hash : r.data.hash,
        edits: preview?.plan.edits || {},
        reason,
      });
    }
    reset();
    await load();
  }),
);
document.addEventListener("submit", (e) => {
  e.preventDefault();
  action(async () => {
    const data = Object.fromEntries(new FormData(e.target));
    if (e.target.id === "edits") {
      data.slot = data.slot ? data.slot + ":00+05:30" : null;
      data.priority = Number(data.priority);
      preview = await api("runs/" + selected + "/preview", data);
      editing = false;
      tab = "Work order";
      render();
    } else {
      const r = await api("demo", data);
      selected = r.id;
      filter = "All";
      $("#modal").close();
      e.target.reset();
      reset();
      await load();
    }
  });
});
$("#search").oninput = queue;
async function operations() {
  $("main").classList.add("wide");
  $("#desk").className = "";
  $("#ops").className = "active";
  const m = await api("operations");
  const pct = (n) => (n == null ? "—" : Math.round(n * 100) + "%");
  const entries = (data, unit = "") =>
    Object.entries(data)
      .map(
        ([k, v]) =>
          `<div class="line">${esc(label(k))}<strong>${esc(v)} ${unit}</strong></div>`,
      )
      .join("") || "No records";
  $("#detail").innerHTML = `<h1>Operations</h1>
  <section><h2>${m.runs} incidents</h2><div class="facts"><div><small>Approval rate</small>${pct(m.approval_rate)}</div><div><small>Edit rate</small>${pct(m.edit_rate)}</div><div><small>Escalation rate</small>${pct(m.escalation_rate)}</div></div></section>
  <section><h2>Attention</h2>Polling failures · ${m.poll_failures} &nbsp; Write failures · ${m.failures}
  ${m.alerts.map((a) => `<p class="alert">${esc(a.reason)} ${esc(list.find((r) => r.id === a.run)?.data.ticket.number)}</p>`).join("")}</section>
  <section class="pair"><div><h2>Current state</h2>${entries(m.states)}</div><div><h2>Mean time before leaving state</h2>${entries(m.seconds, "s")}</div></section>
  <section><h2>Agent activity</h2>${Object.entries(m.agents)
    .map(
      ([k, v]) =>
        `<div class="line">${esc(k)} · ${v.count} calls<strong>${v.ms} ms mean · ${v.tokens} tokens</strong></div>`,
    )
    .join("")}</section>
  <section><h2>Rejection reasons</h2>${entries(m.rejections)}</section>`;
}
action(load);
setInterval(() => {
  if (
    !editing &&
    !preview &&
    view === "desk" &&
    tab === "Plan" &&
    !$("#modal").open
  )
    action(async () => {
      const previous = JSON.stringify(list);
      const data = await api("runs");
      if (previous !== JSON.stringify(data.rows)) await load();
    });
}, 4000);
