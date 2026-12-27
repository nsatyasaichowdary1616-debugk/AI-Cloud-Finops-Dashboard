"use strict";
const $ = (s) => document.querySelector(s),
  sum = (rows, k) => rows.reduce((n, r) => n + r[k], 0);
const usd = (n) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });
const num = (n) => n.toLocaleString("en-US"),
  pct = (n) => (100 * n).toFixed(2) + "%";
const date = (d, day = false) =>
  new Date(
    d.slice(0, 7) + (day ? d.slice(7) : "-01") + "T12:00:00",
  ).toLocaleDateString(
    "en-US",
    day ? { month: "short", day: "numeric" } : { month: "short" },
  );
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const colors = ["#315fea", "#13b7a4", "#9064e9", "#f7ac42", "#91b9ed"];
const icons = {
  overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  customers:
    "M15 21v-2a5 5 0 00-5-5H7a5 5 0 00-5 5v2 M8.5 3a4 4 0 100 8 4 4 0 100-8 M16 4a4 4 0 010 7 M18 15q4 1 4 6",
  alerts: "M2 12h5l3-9 4 18 3-9h5",
  savings: "M3 17l7-7 4 4 7-9 M14 5h7v7",
  quality: "M12 2l9 4v6q0 6-9 10-9-4-9-10V6z M8 12l3 3 5-6",
  calendar: "M3 5h18v16H3z M7 3v4m10-4v4M3 10h18",
  download: "M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5",
  money: "M12 2v20M17 6q-2-2-6-2c-7 0-7 8 0 8h2c7 0 7 8 0 8q-5 0-7-2",
  margin:
    "M4 20L20 4 M7 4a3 3 0 100 6 3 3 0 100-6 M17 14a3 3 0 100 6 3 3 0 100-6",
  shadow: "M12 3L2 21h20zM12 9v5m0 3v.2",
};
function icon(name) {
  return `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
}
const pages = {
  overview: "Overview",
  customers: "Customer margins",
  alerts: "Spend alerts",
  savings: "Savings lab",
  quality: "Data quality",
};
let page = "overview",
  mode = "Daily",
  dimension = "feature",
  hit = 50,
  route = 100,
  segment = "All",
  order = "Margin ↑",
  search = "",
  rows = [],
  ctx;
$("nav").innerHTML = Object.entries(pages)
  .map(([id, title]) => `<button data-go="${id}">${icon(id)}${title}</button>`)
  .join("");
$("#dates").insertAdjacentHTML("afterbegin", icon("calendar"));
$("#export").insertAdjacentHTML("afterbegin", icon("download"));
$("#period").innerHTML =
  '<option value="all">Jan – Jun 2025</option><option value="Q1">Q1 · Jan – Mar</option><option value="Q2">Q2 · Apr – Jun</option>' +
  DATA.months
    .map((m) => `<option value="${m.month}">${date(m.month)} 2025</option>`)
    .join("");
function group(data, key, fields) {
  return [...new Set(data.map((r) => r[key]))]
    .map((name) => {
      const items = data.filter((r) => r[key] === name);
      return {
        name,
        ...Object.fromEntries(fields.map((f) => [f, sum(items, f)])),
      };
    })
    .sort((a, b) => b.spend - a.spend);
}
function scope() {
  const v = $("#period").value;
  const months = DATA.months.filter(
    (m, i) =>
      v === "all" ||
      m.month === v ||
      (v === "Q1" && i < 3) ||
      (v === "Q2" && i >= 3),
  );
  const pick = (data) =>
    data.filter((x) =>
      months.some((m) => m.month === (x.month || x.usage_date.slice(0, 7))),
    );
  const totals = Object.fromEntries(
    Object.keys(months[0])
      .slice(1)
      .map((k) => [k, sum(months, k)]),
  );
  const accounts = DATA.customers
    .map((c) => {
      const details = pick(DATA.accounts).filter(
        (a) => a.id === c.principal_id,
      );
      const revenue = c.monthly_subscription_usd * months.length,
        spend = sum(details, "spend");
      return {
        id: c.principal_id,
        segment: c.segment,
        revenue,
        spend,
        profit: revenue - spend,
        margin: 1 - spend / revenue,
        details,
      };
    })
    .sort((a, b) => a.margin - b.margin);
  const revenue = sum(accounts, "revenue"),
    days = pick(DATA.daily);
  return {
    ...totals,
    months,
    accounts,
    revenue,
    margin: 1 - totals.spend / revenue,
    days,
    alerts: days.filter((d) => d.anomaly),
    loss: accounts.filter((a) => a.margin < 0),
    mix: pick(DATA.mix),
    aliases: group(pick(DATA.aliases), "id", ["spend", "lines"]),
  };
}
function scenario() {
  const c = ctx;
  const fraction = c.eligible
    ? Math.min(
        1,
        Math.max(0, ((hit / 100) * c.research - c.reads) / c.eligible),
      )
    : 0;
  const cache = c.pool * fraction,
    routing = (c.routing * route) / 100,
    gain = cache + routing;
  return {
    cache,
    routing,
    gain,
    projected: c.spend - gain,
    achieved: (c.reads + fraction * c.eligible) / c.research,
  };
}
function kpi(name, value, info, id, i) {
  return `<section class="kpi" style="--tone:${["#315fea", "#008974", "#b56800", "#7648db"][i]};--tint:${["#eaf0ff", "#def8f1", "#fff2da", "#f0eaff"][i]}"><div class="row">${name}<span class="icon">${icon(id)}</span></div><div class="value">${value}</div><small>${info}</small></section>`;
}
function cards(items) {
  return (
    '<div class="cards">' +
    items.map((a, i) => kpi(...a, i)).join("") +
    "</div>"
  );
}
const head = (label, more = "") =>
  `<div class="cardhead"><h2>${label}</h2>${more}</div>`;
const link = (target, label) =>
  `<button class="link" data-go="${target}">${label} →</button>`;
const toggle = (items, selected, key) =>
  `<div class="switch">${items.map((x) => `<button data-${key}="${x}" aria-pressed="${selected === x}" class="${selected === x ? "active" : ""}">${cap(x)}</button>`).join("")}</div>`;
function table(cols, body) {
  return `<div class="scroll"><table><thead><tr>${cols.map((x) => `<th>${x}</th>`).join("")}</tr></thead><tbody>${body || '<tr><td colspan="8">No matches in this period.</td></tr>'}</tbody></table></div>`;
}
const line = (cells, id = "") =>
  `<tr ${id ? 'data-id="' + id + '"' : ""}>${cells.map((x) => `<td>${x}</td>`).join("")}</tr>`;
const action = (id, text) =>
  `<button class="link" data-id="${id}">${text}</button>`;
const bar = (w, color = colors[0]) =>
  `<div class="track"><div style="width:${100 * w}%;background:${color}"></div></div>`;
function trend() {
  return `<section>${head("AI spend trend", toggle(["Daily", "Monthly"], mode, "mode"))}<div class="legend"><span class="key"><i class="line"></i>AI spend</span>${mode === "Daily" ? '<span class="key"><i class="line dash"></i>Prior 7-day avg</span>' : ""}<span class="key"><i class="dot" style="background:#ed7340"></i>${ctx.alerts.length} spikes</span></div><div class="plot"></div></section>`;
}
function draw() {
  const el = $(".plot");
  if (!el) return;
  const daily = mode === "Daily",
    list = daily ? ctx.days : ctx.months;
  const values = list.map((r) => (daily ? r.daily_usd : r.spend));
  const W = el.clientWidth,
    H = el.clientHeight,
    L = 42,
    R = W - 14,
    B = H - 25;
  const step =
    Math.ceil(
      Math.max(
        ...values,
        ...(daily ? list.map((d) => d.prior_7d_avg_usd) : []),
      ) /
        4 /
        (daily ? 5 : 50),
    ) * (daily ? 5 : 50);
  const x = (i) =>
      L + (R - L) * (daily ? i / (list.length - 1) : (i + 0.5) / list.length),
    y = (v) => B - ((B - 12) * v) / (4 * step);
  let svg =
    '<defs><linearGradient id="fill" x2="0" y2="1"><stop stop-color="#386dff" stop-opacity=".35"/><stop offset="1" stop-color="#386dff" stop-opacity=".025"/></linearGradient></defs>';
  for (let j = 0; j <= 4; j++) {
    const yy = y(j * step);
    svg += `<path d="M${L} ${yy}H${R}" stroke="#e4eaf3" stroke-dasharray="4 3"/><text x="${L - 8}" y="${yy + 4}" text-anchor="end">$${j * step}</text>`;
  }
  const count = Math.min(W < 440 ? 4 : 7, list.length);
  for (let j = 0; j < count; j++) {
    const i = Math.round((j * (list.length - 1)) / (count - 1 || 1));
    svg += `<text text-anchor="${i === list.length - 1 && daily ? "end" : "middle"}" x="${x(i)}" y="${H - 4}">${daily ? date(list[i].usage_date, true) : date(list[i].month)}</text>`;
  }
  if (daily) {
    const points = values.map((v, i) => x(i) + "," + y(v)).join(" ");
    const avg = list
      .map((v, i) =>
        v.prior_7d_avg_usd == null ? "" : x(i) + "," + y(v.prior_7d_avg_usd),
      )
      .join(" ");
    svg += `<polygon points="${L},${B} ${points} ${R},${B}" fill="url(#fill)"/><polyline points="${points}" stroke="#315fea" stroke-linejoin="round" stroke-width="2.1" fill="none"/><polyline points="${avg}" stroke="#049b85" stroke-width="2" stroke-dasharray="5 4" fill="none"/>`;
  } else
    values.forEach((v, i) => {
      const w = Math.min(76, ((R - L) / values.length) * 0.56);
      svg += `<rect x="${x(i) - w / 2}" y="${y(v)}" width="${w}" height="${B - y(v)}" fill="#315fea" rx="5"/>`;
    });
  list.forEach((d, i) => {
    if (
      daily
        ? d.anomaly
        : ctx.alerts.some((a) => a.usage_date.startsWith(d.month))
    )
      svg += `<circle cx="${x(i)}" cy="${y(values[i])}" r="5" fill="#ef7038" stroke="white" stroke-width="2"/>`;
  });
  el.innerHTML = `<svg role="img" aria-label="AI spend over time, ${ctx.alerts.length} daily anomalies">${svg}<path id="cursor" stroke="#8795b2" stroke-dasharray="4 3"/></svg>`;
  const index = (e) =>
    Math.max(
      0,
      Math.min(
        list.length - 1,
        Math.round(
          ((e.clientX - el.getBoundingClientRect().left - L) / (R - L)) *
            (daily ? list.length - 1 : list.length) -
            (daily ? 0 : 0.5),
        ),
      ),
    );
  el.onpointermove = (e) => {
    const i = index(e),
      r = list[i],
      tip = $("#tip");
    $("#cursor").setAttribute("d", `M${x(i)} 8V${B}`);
    tip.innerHTML = `<b>${date(daily ? r.usage_date : r.month, daily)} · ${usd(values[i])}</b><br>Retries &nbsp; ${usd(daily ? r.retry_usd : r.retry)}${daily ? "<br>7-day avg &nbsp; " + (r.prior_7d_avg_usd == null ? "—" : usd(r.prior_7d_avg_usd)) : ""}`;
    tip.style.left =
      Math.max(5, Math.min(innerWidth - 195, e.clientX + 12)) + "px";
    tip.style.top = Math.max(4, e.clientY - 113) + "px";
    tip.hidden = false;
  };
  el.onpointerleave = () => {
    $("#tip").hidden = true;
    $("#cursor").removeAttribute("d");
  };
  el.onclick = (e) => {
    const r = list[index(e)];
    if (daily) details("day:" + r.usage_date);
    else {
      $("#period").value = r.month;
      mode = "Daily";
      render();
    }
  };
  el.style.cursor = "pointer";
}
function mixCard() {
  const data = group(ctx.mix, dimension, ["spend"]);
  let at = 0;
  const stops = data
    .map((d, i) => {
      let start = at;
      at += (d.spend / ctx.spend) * 100;
      return colors[i] + " " + start + "% " + at + "%";
    })
    .join(",");
  return `<section>${head("Spend mix", toggle(["feature", "model"], dimension, "dim"))}<div class="ring" style="background:conic-gradient(${stops})"><div><small>Total spend</small><b>${usd(ctx.spend)}</b></div></div><div class="mix">${data.map((d, i) => `<button data-id="mix:${d.name}"><i class="dot" style="background:${colors[i]}"></i>${cap(d.name)}<b>${usd(d.spend)}</b><span>${((100 * d.spend) / ctx.spend).toFixed(1)}%</span></button>`).join("")}</div></section>`;
}
function accountsTable(a) {
  return table(
    ["Customer", "Plan", "Revenue", "AI cost", "Margin"],
    a
      .map((c) =>
        line(
          [
            action(c.id, c.id),
            c.segment,
            usd(c.revenue),
            usd(c.spend),
            `<b class="${c.margin < 0 ? "bad" : "good"}">${pct(c.margin)}</b>`,
          ],
          c.id,
        ),
      )
      .join(""),
  );
}
function savingsCard(full = false) {
  const s = scenario(),
    c = ctx;
  return `<section class="saving">${head("Modeled savings", '<span class="pill" style="background:#ddf5eb;color:#00755f">' + pct(s.gain / c.spend) + " lower</span>")}<div class="amount">${usd(s.gain)}</div><p>Potential reduction in AI spend</p>
 <div class="track">${[s.projected, s.cache, s.routing].map((v, i) => `<div style="width:${(100 * v) / c.spend}%;background:${colors[i]}"></div>`).join("")}</div>
 ${["Projected spend", "Research caching", "Model routing"].map((name, i) => `<div class="row"><span class="key"><i class="dot" style="background:${colors[i]}"></i>${name}</span><b>${usd([s.projected, s.cache, s.routing][i])}</b></div>`).join("")}
 ${full ? "" : '<button class="primary" data-go="savings">Adjust scenario →</button>'}</section>`;
}
function overview() {
  const c = ctx,
    s = scenario();
  rows = c.months.map((m) => ({
    month: m.month,
    ai_cost_usd: m.spend,
    tasks: m.tasks,
    retries_usd: m.retry,
    untagged_usd: m.shadow,
    cache_hit_pct: (100 * m.hits) / m.inputs,
  }));
  return (
    cards([
      [
        "Total AI spend",
        usd(c.spend),
        num(c.tasks) + " tasks · " + usd(c.spend / c.tasks) + " per task",
        "money",
      ],
      [
        "Gross margin",
        pct(c.margin),
        usd(c.revenue) + " subscription revenue",
        "margin",
      ],
      [
        "Untagged spend",
        usd(c.shadow),
        pct(c.shadow / c.spend) + " of AI costs",
        "shadow",
      ],
      [
        "Savings potential",
        usd(s.gain),
        pct(s.gain / c.spend) + " modeled reduction",
        "savings",
      ],
    ]) +
    `<div class="grid">${trend()}${mixCard()}</div><div class="grid"><section>${head("Lowest customer margins", link("customers", "All accounts"))}<p style="margin-bottom:14px">${c.loss.length} of ${c.accounts.length} accounts cost more to serve than they pay.</p>${accountsTable(c.accounts.slice(0, 5))}</section>${savingsCard()}</div>`
  );
}
function customers() {
  const c = ctx;
  return (
    cards([
      [
        "Subscription revenue",
        usd(c.revenue),
        c.accounts.length + " subscribed customers",
        "money",
      ],
      [
        "Attributed AI cost",
        usd(c.spend - c.shadow),
        "Excludes untagged spend",
        "customers",
      ],
      [
        "Loss-making accounts",
        c.loss.length,
        "Across selected period",
        "shadow",
      ],
      [
        "Combined loss",
        usd(-sum(c.loss, "profit") || 0),
        "Loss-making accounts only",
        "margin",
      ],
    ]) +
    `<section>${head("Customer profitability", '<div class="tools"><input type="search" id="search" aria-label="Search accounts" placeholder="Search org ID"><select aria-label="Plan" id="segment"><option>All</option>' + [...new Set(c.accounts.map((a) => a.segment))].map((x) => "<option>" + x + "</option>").join("") + '</select><select aria-label="Sort" id="order"><option>Margin ↑</option><option>Margin ↓</option><option>AI cost ↓</option></select></div>')}<div id="accounts"></div></section><p class="info">Select an account to inspect monthly economics. Customer margins exclude untagged charges. The overall margin includes every clean charge.</p>`
  );
}
function filterAccounts() {
  const list = ctx.accounts.filter(
    (a) =>
      (segment === "All" || a.segment === segment) &&
      a.id.includes(search.toLowerCase().trim()),
  );
  if (order === "Margin ↓") list.reverse();
  if (order === "AI cost ↓") list.sort((a, b) => b.spend - a.spend);
  $("#accounts").innerHTML = accountsTable(list);
  $("#export").disabled = !list.length;
  rows = list.map((a) => ({
    customer: a.id,
    plan: a.segment,
    revenue_usd: a.revenue,
    ai_cost_usd: a.spend,
    profit_usd: a.profit,
    margin_pct: a.margin * 100,
  }));
}
function alerts() {
  const c = ctx;
  rows = c.days;
  return `<div class="grid">${trend()}<section>${head("Retry spend")}<div class="amount" style="color:var(--ink)">${usd(c.retry)}</div><p>${pct(c.retry / c.spend)} of spend in this period</p><br>${group(
    c.mix,
    "feature",
    ["spend", "retry"],
  )
    .sort((a, b) => b.retry - a.retry)
    .map(
      (x) =>
        `<div class="row">${cap(x.name)}<b>${usd(x.retry)}</b></div>${bar(x.retry / (c.retry || 1), "#ef8a44")}`,
    )
    .join("")}</section></div>
 <section>${head("Daily anomalies", '<span class="pill">' + c.alerts.length + " flagged</span>")}${table(["Date", "Spend", "Prior 7-day avg", "Multiple", "Retries", "Retry share"], c.alerts.map((d) => line([action("day:" + d.usage_date, date(d.usage_date, true)), usd(d.daily_usd), usd(d.prior_7d_avg_usd), (d.daily_usd / d.prior_7d_avg_usd).toFixed(2) + "×", usd(d.retry_usd), pct(d.retry_usd / d.daily_usd)], "day:" + d.usage_date)).join(""))}</section>
 <p class="info">Flags require spend above twice the average of the previous seven complete days. The baseline includes history before the selected period. Select a day to see its cost breakdown.</p>`;
}
function savings() {
  return `<div class="grid equal"><section>${head("Scenario inputs", '<button id="reset">Reset defaults</button>')}
 <label class="row" for="hit">Research cache hit target<b id="hitValue"></b></label><input type="range" min="0" max="100" id="hit" value="${hit}">
 <label class="row" for="route">Simple tasks routed to small model<b id="routeValue"></b></label><input type="range" min="0" max="100" id="route" value="${route}">
 <p id="achieved"></p></section><div id="result" aria-live="polite"></div></div><section id="comparison"></section>
 <p class="info">Only uncached research inputs can become reads. Writes stay unchanged. Routing applies to simple tasks on frontier and mid models at the rates in effect on each billing date. Validate output quality and latency before rolling out either change.</p>`;
}
function simulate() {
  const c = ctx,
    s = scenario();
  $("#hitValue").textContent = hit + "%";
  $("#routeValue").textContent = route + "%";
  $("#achieved").textContent =
    "Research cache hits move from " +
    pct(c.reads / c.research) +
    " to " +
    pct(s.achieved) +
    ". Existing reads are retained. Cache writes cap the attainable hit rate at " +
    pct((c.reads + c.eligible) / c.research) +
    ".";
  $("#result").innerHTML = savingsCard(true);
  $("#comparison").innerHTML =
    head("Cost and margin impact") +
    [c.spend, c.spend - s.cache, s.projected]
      .map(
        (v, i) =>
          `<div class="row"><b>${["Current spend", "After caching", "After caching and routing"][i]}</b><span>${usd(v)} · ${pct(1 - v / c.revenue)} margin</span></div>${bar(v / c.spend, colors[i])}`,
      )
      .join("");
  rows = [
    {
      period: $("#period").selectedOptions[0].text,
      target_pct: hit,
      routing_pct: route,
      achieved_pct: s.achieved * 100,
      current_usd: c.spend,
      cache_savings_usd: s.cache,
      routing_savings_usd: s.routing,
      projected_usd: s.projected,
      projected_margin_pct: 100 * (1 - s.projected / c.revenue),
    },
  ];
}
function quality() {
  const a = DATA.audit,
    c = ctx;
  rows = c.aliases.map((r) => ({
    credential: r.name,
    untagged_lines: r.lines,
    untagged_usd: r.spend,
  }));
  return `<div class="grid equal"><section>${head("Unassigned costs")}<div class="value">${usd(c.shadow)}</div><p>${num(c.missing)} billing lines · ${pct(c.shadow / c.spend)} of spend</p>${bar(c.shadow / c.spend, "#eda642")}<p>Missing owners are valid charges. Trace each credential to a principal before attributing costs to a customer. Credential rotation can create multiple aliases for one principal.</p></section>
 <section>${head("Full import audit", '<span class="pill">Jan – Jun 2025</span>')}${table(["Stage", "Billing lines", "Spend"], ["raw", "clean", "quarantined"].map((k) => line([cap(k), num(a[k + "_rows"]), usd(a[k + "_usd"])])).join(""))}<p class="good">Reconciliation difference &nbsp; ${usd(a.difference_usd)}</p></section></div>
 <div class="grid"><section>${head("Untagged spend by credential")}${table(["Credential", "Lines", "Cost", "Share"], c.aliases.map((x) => line([x.name, num(x.lines), usd(x.spend), pct(x.spend / c.shadow)])).join(""))}</section><section style="align-self:start">${head("Quarantine reasons")}<p>Full import · excluded from all KPIs</p><br>${Object.entries(
   a.reasons,
 )
   .map(
     ([k, n]) =>
       `<div class="row">${cap(k.replaceAll("_", " "))}<b>${n}</b></div>${bar(n / a.quarantined_rows, "#ef8a44")}`,
   )
   .join("")}</section></div>`;
}
function details(id) {
  const c = ctx;
  let title, body;
  if (id.startsWith("day:")) {
    const d = c.days.find((x) => x.usage_date === id.slice(4));
    title = date(d.usage_date, true) + " · " + usd(d.daily_usd);
    body = `<p>${d.anomaly ? "Spike detected" : "Daily spend"} · ${d.prior_7d_avg_usd == null ? "Insufficient baseline history" : usd(d.prior_7d_avg_usd) + " prior seven-day average"}</p><br><div class="row">Retry spend<b>${usd(d.retry_usd)}</b></div>${bar(d.retry_usd / d.daily_usd, "#ef8a44")}<div class="row">Other spend<b>${usd(d.daily_usd - d.retry_usd)}</b></div>${bar(1 - d.retry_usd / d.daily_usd)}<p>${d.anomaly ? "Check retry limits, timeouts and backoff policies for this date." : "No spike flagged by the seven-day rule."}</p>`;
  } else if (id.startsWith("mix:")) {
    const name = id.slice(4),
      data = c.mix.filter((x) => x[dimension] === name),
      field = dimension === "model" ? "feature" : "model";
    title = cap(name) + " · " + usd(sum(data, "spend"));
    body =
      `<p>Retry spend ${usd(sum(data, "retry"))} · Input cache hit rate ${pct(sum(data, "hits") / sum(data, "inputs"))}</p>` +
      table(
        [cap(field), "Spend", "Share"],
        group(data, field, ["spend"])
          .map((x) =>
            line([
              cap(x.name),
              usd(x.spend),
              pct(x.spend / sum(data, "spend")),
            ]),
          )
          .join(""),
      );
  } else {
    const a = c.accounts.find((x) => x.id === id),
      fee = a.revenue / c.months.length;
    title = a.id + " · " + a.segment;
    body =
      `<p>${usd(a.profit)} gross profit · ${pct(a.margin)} margin</p>` +
      table(
        ["Month", "Revenue", "AI spend", "Margin"],
        c.months
          .map((m) => {
            const spend =
              a.details.find((x) => x.month === m.month)?.spend || 0;
            return line([
              date(m.month),
              usd(fee),
              usd(spend),
              '<b class="' +
                (fee < spend ? "bad" : "good") +
                '">' +
                pct(1 - spend / fee) +
                "</b>",
            ]);
          })
          .join(""),
      ) +
      `<p>${a.margin < 0 ? "Review included usage and overage pricing." : "Subscription revenue covers attributed AI spend."}</p>`;
  }
  $("#tip").hidden = true;
  $("#details").innerHTML = '<h2 id="title">' + title + "</h2>" + body;
  $("dialog").showModal();
}
function render() {
  $("#tip").hidden = true;
  ctx = scope();
  $("h1").textContent = page === "overview" ? "Cost overview" : pages[page];
  document.querySelectorAll("nav button").forEach((b) => {
    b.classList.toggle("active", b.dataset.go === page);
    b.setAttribute("aria-current", b.dataset.go === page ? "page" : "false");
  });
  $("#view").innerHTML = { overview, customers, alerts, savings, quality }[
    page
  ]();
  if (page === "customers") {
    $("#segment").value = segment;
    $("#order").value = order;
    $("#search").value = search;
    $("#segment").onchange = (e) => {
      segment = e.target.value;
      filterAccounts();
    };
    $("#order").onchange = (e) => {
      order = e.target.value;
      filterAccounts();
    };
    $("#search").oninput = (e) => {
      search = e.target.value;
      filterAccounts();
    };
    filterAccounts();
  }
  if (page === "savings") {
    $("#hit").oninput = (e) => {
      hit = +e.target.value;
      simulate();
    };
    $("#route").oninput = (e) => {
      route = +e.target.value;
      simulate();
    };
    $("#reset").onclick = () => {
      hit = 50;
      route = 100;
      render();
    };
    simulate();
  }
  $("#export").disabled = !rows.length;
  draw();
}
document.addEventListener("click", (e) => {
  const target = e.target.closest("[data-id],[data-go],[data-mode],[data-dim]");
  if (!target) return;
  const d = target.dataset;
  if (d.id) return details(d.id);
  if (d.go) {
    page = d.go;
    window.scrollTo(0, 0);
    if (page === "customers") {
      search = "";
      segment = "All";
      order = "Margin ↑";
    }
  }
  if (d.mode) mode = d.mode;
  if (d.dim) dimension = d.dim;
  render();
  if (d.mode || d.dim)
    $(
      d.mode ? '[data-mode="' + mode + '"]' : '[data-dim="' + dimension + '"]',
    ).focus({ preventScroll: true });
});
$("#period").onchange = render;
$("dialog").onclose = () => {
  $("#details").replaceChildren();
};
$("#close").onclick = () => $("dialog").close();
$("#export").onclick = () => {
  if (!rows.length) return;
  const fields = Object.keys(rows[0]);
  const csv = [
    fields.join(","),
    ...rows.map((row) =>
      fields
        .map((k) => {
          const x = row[k];
          return typeof x === "number" && !Number.isInteger(x)
            ? x.toFixed(2)
            : '"' + String(x ?? "").replaceAll('"', '""') + '"';
        })
        .join(","),
    ),
  ].join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = "finops-" + page + "-" + $("#period").value + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
window.addEventListener("resize", draw);
render();
