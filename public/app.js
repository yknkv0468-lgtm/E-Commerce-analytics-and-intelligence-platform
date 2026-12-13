const $ = (selector) => document.querySelector(selector);
const num = (n) =>
  Number(n).toLocaleString("en-US", { maximumFractionDigits: 2 });
const money = (n) => "R$ " + num(n);
const pct = (part, whole = 100) => ((100 * part) / whole).toFixed(2) + "%";
const short = (n) => "R$ " + (n / 1e6).toFixed(2) + "M";
const clean = (s) =>
  s
    .replaceAll("_", " ")
    .replace(/^./, (v) => v.toUpperCase())
    .replace("Boleto", "Bank slip")
    .replace("Sports leisure", "Sports & leisure")
    .replace("Furniture decor", "Furniture & decor")
    .replace("Computers accessories", "Computers & accessories")
    .replace("Bed bath table", "Bed, bath & table")
    .replace("Health beauty", "Health & beauty")
    .replace("Watches gifts", "Watches & gifts");
const states = {
  AC: "Acre",
  AL: "Alagoas",
  AM: "Amazonas",
  AP: "Amapá",
  BA: "Bahia",
  CE: "Ceará",
  DF: "Federal District",
  ES: "Espírito Santo",
  GO: "Goiás",
  MA: "Maranhão",
  MG: "Minas Gerais",
  MS: "Mato Grosso do Sul",
  MT: "Mato Grosso",
  PA: "Pará",
  PB: "Paraíba",
  PE: "Pernambuco",
  PI: "Piauí",
  PR: "Paraná",
  RJ: "Rio de Janeiro",
  RN: "Rio Grande do Norte",
  RO: "Rondônia",
  RR: "Roraima",
  RS: "Rio Grande do Sul",
  SC: "Santa Catarina",
  SE: "Sergipe",
  SP: "São Paulo",
  TO: "Tocantins",
};
const pages = [
  "Overview",
  "Customers",
  "Delivery",
  "Risk estimator",
  "Ask data",
  "Segments",
];
const icons = [
  "M3 18V6h18v12z M3 10h18 M7 14h3",
  "M4 7l8-4 8 4v10l-8 4-8-4z M4 7l8 4 8-4 M12 11v10",
  "M4 19V9 M10 19V4 M16 19v-6 M2 19h20",
  "M12 3a9 9 0 1 0 .1 0 M12 7v6l4 2",
];
let data,
  report,
  screen = 0,
  metric = "sales",
  exportsForPage = [];
function cards(items) {
  return (
    '<div class="cards">' +
    items
      .map(
        ([label, value, detail], i) =>
          '<section><div class="row">' +
          label +
          '<span class="icon' +
          (label.startsWith("Late ") ? " late" : "") +
          '"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="' +
          icons[i] +
          '"/></svg></span></div><strong>' +
          value +
          "</strong><small>" +
          detail +
          "</small></section>",
      )
      .join("") +
    "</div>"
  );
}
function bars(rows, max, delivery = false) {
  return (
    '<div class="bars ' +
    (delivery ? "delivery" : "") +
    '">' +
    rows
      .map(
        ([label, value, display]) =>
          '<div class="row"><span>' +
          label +
          "</span><b>" +
          display +
          '</b></div><div class="track"><div class="fill" style="width:' +
          (100 * value) / max +
          '%"></div></div>',
      )
      .join("") +
    "</div>"
  );
}
function table(headers, rows) {
  return (
    '<div class="scroll"><table><thead><tr>' +
    headers.map((v) => "<th>" + v + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (row) =>
          "<tr>" + row.map((v) => "<td>" + v + "</td>").join("") + "</tr>",
      )
      .join("") +
    "</tbody></table></div>"
  );
}
const note = (title, body) =>
  '<div class="note"><h3>' + title + "</h3><p>" + body + "</p></div>";
// Plotly needs resolved colors rather than CSS variable names.
const theme = getComputedStyle(document.documentElement);
const color = (name) => theme.getPropertyValue("--" + name).trim();
function plot() {
  const series = report.months,
    sales = metric === "sales";
  const peak = series.reduce((a, b) => (a[metric] > b[metric] ? a : b));
  const month = new Date(peak.month + "-01T12:00Z").toLocaleString("en-US", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
  $("#peak").textContent =
    "Peak in " +
    month +
    " · " +
    (sales ? money(peak.sales) : num(peak.orders) + " orders");
  document
    .querySelectorAll(".tabs button")
    .forEach((b) => b.classList.toggle("active", b.dataset.metric === metric));
  Plotly.react(
    "trend",
    [
      {
        type: "scatter",
        mode: "lines+markers",
        x: series.map((d) => d.month),
        y: series.map((d) => d[metric]),
        line: { color: color("accent-primary"), width: 3 },
        marker: {
          opacity: 1,
          line: { color: color("bg-surface"), width: 1 },
          size: series.map((d) => (d === peak ? 10 : 6)),
          color: series.map((d) =>
            d === peak ? color("hero-bg-start") : color("accent-chart-secondary"),
          ),
        },
        fill: "tozeroy",
        fillcolor: color("accent-chart-fill"),
        hovertemplate:
          "%{x|%b %Y}<br>" +
          (sales ? "R$ %{y:,.2f}" : "%{y:,} orders") +
          "<extra></extra>",
      },
    ],
    {
      margin: { t: 17, r: 19, b: 34, l: 47 },
      font: { family: "Arial", size: 11, color: color("text-muted") },
      xaxis: {
        type: "date",
        showgrid: false,
        nticks: 6,
        tickformat: "%b '%y",
        fixedrange: true,
      },
      yaxis: {
        gridcolor: color("border-subtle"),
        zeroline: false,
        rangemode: "tozero",
        fixedrange: true,
      },
      hovermode: "x",
      hoverlabel: { bgcolor: color("hero-bg-start"), font: { color: color("bg-surface") } },
    },
    { responsive: true, displayModeBar: false },
  );
}
function overview(s) {
  const r = report,
    [on, late] = r.service;
  const filtered = !!$("#category").value;
  const ranking = filtered ? r.states : r.categories;
  exportsForPage = ["months", filtered ? "states" : "categories"];
  return (
    cards([
      [
        "Product sales",
        s.sales >= 1e6 ? short(s.sales) : money(s.sales),
        "Excludes freight",
      ],
      ["Delivered orders", num(s.orders), "By purchase date"],
      [
        "Average order",
        money(s.aov),
        filtered ? "Category items only" : "Per delivered order",
      ],
      [
        "Late deliveries",
        s.dated ? pct(s.delayed, s.dated) : "—",
        num(s.delayed) + " orders late",
      ],
    ]) +
    '<div class="grid"><section><div class="row"><h2>Monthly performance</h2><div class="tabs"><button data-metric="sales">Sales</button><button data-metric="orders">Orders</button></div></div><p id="peak"></p><div class="chart" id="trend"></div></section>' +
    `<section><div class="row"><h2>${filtered ? "Top buyer states" : "Top categories"}</h2><span class="pill">By sales</span></div><p>${filtered ? clean($("#category").value) : "Based on individual product lines"}</p>` +
    bars(
      ranking
        .slice(0, 6)
        .map((c) => [
          filtered ? states[c.region] : clean(c.category),
          c.sales,
          money(Math.round(c.sales)),
        ]),
      ranking[0].sales,
    ) +
    "</section></div>" +
    (on.rating == null || late.rating == null
      ? note(
          "Delivery ratings",
          "There are too few reviews to compare on-time and late deliveries for this selection.",
        )
      : note(
          "Delivery ratings",
          `Buyers rated on-time orders ${on.rating.toFixed(2)}/5 and late orders ${late.rating.toFixed(2)}/5. ` +
            (filtered
              ? "Ratings cover the whole order. Sales include only items in this category. Mixed orders can appear in multiple categories."
              : '<a href="#delivery">Explore deliveries →</a>'),
        )) +
    "<section><h2>Monthly breakdown</h2>" +
    table(
      ["Month", "Product sales", "Orders", "Average order"],
      r.months
        .slice()
        .reverse()
        .map((x) => [
          x.month,
          money(x.sales),
          num(x.orders),
          x.orders ? money(x.sales / x.orders) : "—",
        ]),
    ) +
    "</section>"
  );
}
const buyerColors = [
  color("accent-primary"),
  color("text-secondary"),
  color("hero-icon-color"),
  color("text-muted"),
];
const buyerKeys = [
  "Days since purchase",
  "Delivered orders",
  "Total spend (R$)",
];
function buyerPage() {
  const m = data.customers;
  return `<p>31 May 2018 snapshot · ${num(m.size)} buyers · Four K-Means segments. Change the example to see which group fits best.</p>
<div class="grid equal"><section><h2>Customer profile</h2>
<form id="buyerForm">
<div class="grid equal">
<label>Days since last purchase<input type="number" name="days" min="0" max="${m.maxDays}" value="90" required></label>
<label>Delivered orders<input type="number" name="orders" min="1" max="${m.maxOrders}" value="2" required></label></div>
<label>Total item spend (R$)<input type="number" name="spend" min="0.01" max="${m.maxSpend}" step="0.01" value="240" required></label>
<p>Use the full purchase history through 31 May. Exclude freight.</p>
<div class="examples">${["Recent", "Older", "High spend", "Repeat"].map((v, i) => `<button type="button" data-sample="${i}">${v}</button>`).join("")}</div></form></section>
<section class="result" id="buyerResult" aria-live="polite"></section></div>
<section><div class="row"><h2>Why this group?</h2><span class="pill">Nearest center</span></div>
<div id="buyerReason"></div></section>
<section><h2>Who bought again within 90 days?</h2>
<p>From 1 June to 29 August 2018, ${pct(m.rate, 1)} of buyers returned. Each buyer generated ${money(m.avgRevenue)} in new item sales on average, including buyers with no new orders.</p>
${table(
  [
    "Segment",
    "Buyers",
    "Sales share",
    "Returned",
    "Repeat rate",
    "95% interval",
    "New sales / buyer",
  ],
  m.groups.map((g, i) => [
    `<span style="color:${buyerColors[i]}">●</span> ${g.name}`,
    num(g.buyers),
    pct(
      g.sales,
      m.groups.reduce((s, a) => s + a.sales, 0),
    ),
    num(g.returns),
    pct(g.return_rate, 1),
    pct(g.low, 1) + " – " + pct(g.high, 1),
    money(g.revenue90),
  ]),
)}
<p>Only five high spenders returned. The interval shows uncertainty in that estimate. Test any campaign against a randomized holdout before attributing sales to outreach.</p>
<details><summary>Compare shopping behaviour</summary>
${table(
  [
    "Segment",
    "Items / order",
    "Installments",
    "Categories",
    "Rating",
    "Late share",
    "Delivery days",
  ],
  m.groups.map((g) => [
    g.name,
    num(g.basket),
    num(g.installments),
    num(g.diversity),
    num(g.rating),
    pct(g.late_rate, 1),
    num(g.delivery_days),
  ]),
)}
</details></section>
<section><h2>Customer map</h2><p>Two principal components explain ${pct(m.variance[0] + m.variance[1], 1)} of the variation. Explore 1,400 sampled buyers and the current example. Group assignment uses all three standardized inputs.</p>
<div id="buyerMap"></div>
<details><summary>How we chose the model</summary>
<p>We compared 642 scored configurations using February data. Four groups on standardized recency, frequency and spend had the strongest combined separation ranking. Ten bootstrap fits gave mean adjusted Rand index ${m.ari.toFixed(3)}. Agreement between February and May models on fixed February profiles was ${m.temporal.toFixed(3)}. One means perfect agreement.</p>
${table(
  ["Family", "Inputs", "Scaling", "Groups", "Silhouette", "Stability"],
  m.finalists.map((f) => [
    f.family,
    f.features,
    f.scale,
    f.k,
    f.silhouette.toFixed(3),
    f.ari.toFixed(3),
  ]),
)}
<p>Basket adds items per order and installments. Experience also includes freight ratio, review score and delivery time. The Customers tab uses a separate log-scaled benchmark fitted for each date filter.</p></details></section>`;
}
function buyerPrediction(m, x) {
  const z = x.map((v, i) => (v - m.mean[i]) / m.scale[i]);
  const sorted = m.centers
    .map((center, i) => {
      const parts = center.map((v, j) => (v - z[j]) ** 2);
      return { i, parts, total: parts.reduce((a, b) => a + b, 0) };
    })
    .sort((a, b) => a.total - b.total);
  return { z, first: sorted[0], next: sorted[1] };
}
function enableBuyer() {
  const m = data.customers,
    form = $("#buyerForm");
  const traces = m.groups.map((g, i) => {
    const points = m.points.filter((p) => p[2] === i);
    return {
      type: "scatter",
      mode: "markers",
      name: g.name,
      x: points.map((p) => p[0]),
      y: points.map((p) => p[1]),
      marker: { color: buyerColors[i], size: 6, opacity: 0.55 },
      hovertemplate: g.name + "<extra></extra>",
    };
  });
  traces.push({
    type: "scatter",
    mode: "markers",
    name: "Your example",
    x: [],
    y: [],
    marker: {
      symbol: "star",
      size: 16,
      color: color("text-primary"),
      line: { width: 1, color: color("bg-surface") },
    },
    hovertemplate: "Your example<extra></extra>",
  });
  Plotly.newPlot(
    "buyerMap",
    traces,
    {
      margin: { l: 42, r: 12, t: 10, b: 40 },
      legend: { orientation: "h", y: -0.22 },
      font: { color: color("text-muted") },
      xaxis: {
        title: { text: "PC 1" },
        gridcolor: "transparent",
        zerolinecolor: "transparent",
      },
      yaxis: {
        title: { text: "PC 2" },
        gridcolor: color("border-subtle"),
        zerolinecolor: color("border-subtle"),
      },
    },
    { responsive: true, displayModeBar: false },
  );
  function update() {
    const panel = $("#buyerResult"),
      reason = $("#buyerReason");
    if (!form.checkValidity()) {
      panel.textContent =
        "Enter valid values within the observed ranges. Days 0–" +
        m.maxDays +
        ", orders 1–" +
        m.maxOrders +
        ", spend R$0.01–" +
        num(m.maxSpend) +
        ".";
      reason.textContent = "Complete the profile to see the explanation.";
      Plotly.restyle("buyerMap", { x: [[]], y: [[]] }, [4]);
      return;
    }
    const x = [...new FormData(form).values()].map(Number);
    const { z, first, next } = buyerPrediction(m, x),
      g = m.groups[first.i],
      runner = m.groups[next.i];
    const margin = next.parts.map((v, i) => v - first.parts[i]);
    const key = margin.indexOf(Math.max(...margin));
    panel.innerHTML = `<h2>Closest segment</h2><strong>${g.name}</strong><div>${num(g.buyers)} buyers · ${money(g.monetary)} average spend</div><hr><p>${pct(g.return_rate, 1)} bought again within 90 days. This is the group’s observed rate, not an individual probability.</p><b>${g.action}</b>`;
    const means = [g.recency, g.frequency, g.monetary];
    reason.innerHTML =
      `<p>${buyerKeys[key]} gave the biggest advantage over <b>${runner.name}</b>. Positive values favour ${g.name} and negative values favour the runner-up.</p>` +
      table(
        [
          "Measure",
          "Example",
          "Group mean",
          "All buyers",
          "Distance advantage",
        ],
        buyerKeys.map((k, i) => [
          k,
          num(x[i]),
          num(means[i]),
          num(m.mean[i]),
          (margin[i] > 0 ? "+" : "") + margin[i].toFixed(3),
        ]),
      ) +
      "<p>Each value is the difference in squared distance to the two centers after scaling. The nearest center wins.</p>";
    const pc = m.axes.map((a) =>
      a.reduce((s, c, i) => s + c * (z[i] - m.offset[i]), 0),
    );
    Plotly.restyle("buyerMap", { x: [[pc[0]]], y: [[pc[1]]] }, [4]);
  }
  form.onsubmit = (e) => e.preventDefault();
  form.oninput = update;
  form.onclick = (e) => {
    const idx = e.target.dataset.sample;
    if (idx === undefined) return;
    const g = m.groups[idx];
    form.elements.days.value = Math.round(g.recency);
    form.elements.orders.value = Math.round(g.frequency);
    form.elements.spend.value = g.monetary.toFixed(2);
    update();
  };
  update();
}

function segmentation(r) {
  const groups = r.rfm.groups,
    s = r.summary[0];
  return `<section class="clusters">
   <div class="row"><h2>Buyer segments by period</h2><span class="pill">K-Means · 4 groups</span></div>
   <p><a href="#segments">Try the segment predictor and see 90-day results →</a></p><p>Grouped by days since last purchase, delivered order count and total spend. “Singles” bought once in this period.</p>
   <div class="legend"><span>Buyer share</span><span>Sales share</span></div>
   <div class="clusterGrid">${groups
     .map((g) => {
       const share = (100 * g.buyers) / s.buyers,
         value = (100 * g.sales) / s.sales;
       return `<article><h3>${g.name}</h3>
        <small>${num(g.buyers)} buyers · ${money(g.spend)} average spend</small>
        <div class="pair"><div><div style="width:${share}%"></div></div>${share.toFixed(1)}%</div>
        <div class="pair green"><div><div style="width:${value}%"></div></div>${value.toFixed(1)}%</div></article>`;
     })
     .join("")}</div>
   <details><summary>Inspect group averages and method</summary>
   ${table(
     [
       "Buyer group",
       "Days since purchase",
       "Orders per buyer",
       "Spend per buyer",
       "Total sales",
     ],
     groups.map((g) => [
       g.name,
       num(g.days),
       num(g.orders),
       money(g.spend),
       money(g.sales),
     ]),
   )}
   <p>Days are measured from the last purchase to ${r.rfm.end}. All three inputs are log-transformed and standardized. A new model fits each period. Group names describe averages, so buyers can change groups across periods.</p>
   <p>Silhouette score on 1,500 sampled buyers: ${r.rfm.silhouette.toFixed(3)}. Scores closer to 1 indicate better separation. This does not predict who will buy again.</p></details>
   </section>`;
}

const askExamples = [
  "Summarize sales and delivery performance.",
  "Which segment should we target?",
  "Which states had the highest late rates?",
  "Compare the 10% and 20% delivery review cutoffs.",
  "Who bought again within 90 days?",
  "Which category led sales?",
  "How do delays relate to ratings?",
];
function askPage() {
  return (
    '<div class="grid"><section class="ask"><div class="row"><span class="pill" id="askMode">Dashboard assistant</span><button id="restart">New chat</button></div><h2>Ask about your data</h2><p>Choose a period above. Ask a question or follow up on the last one.</p><form id="ask"><input type="text" aria-label="Business question" placeholder="Which group spends the most?" maxlength="300" required><button>Ask</button></form><p class="privacy">Questions and aggregate metrics go to Gemini. Leave out personal details and API keys.</p><div id="reply" aria-live="polite" hidden></div><details><summary>How answers work</summary><p>Gemini selects relevant facts from the dashboard. Numbers come from saved reports. AI interpretations can be wrong. Check the evidence before acting.</p><p>Delivery tests and 90-day follow-ups have fixed dates. Changing periods clears the chat. If Gemini is unavailable, local matching supports common questions about this period.</p></details></section><section><h2>Questions to try</h2><div class="suggestions">' +
    askExamples.map((q) => "<button>" + q + "</button>").join("") +
    "</div></section></div>"
  );
}
function enableAsk() {
  const form = $("#ask"),
    input = form.querySelector("input"),
    panel = $("#reply"),
    period = $("#period").value,
    index = data.assistant;
  let previous = "",
    pending;
  async function local(q) {
    const a = report.answers;
    switch (askExamples.indexOf(q)) {
      case 0:
        return [a.total, a.late, a.ratings].join(" ");
      case 1:
        return a.target;
      case 2:
        return (
          "Highest late rates • " +
          [...report.states]
            .sort((a, b) => b.late_pct - a.late_pct)
            .slice(0, 3)
            .map(
              (s) =>
                states[s.region] +
                " " +
                s.late_pct.toFixed(2) +
                "% (" +
                num(s.orders) +
                " orders)",
            )
            .join(", ")
        );
      case 3: {
        try {
          const risk =
            data.model || (await fetch("risk.json").then((r) => r.json()));
          return (
            "May–August 2018 fixed cutoffs • " +
            [10, 20]
              .map((n) => {
                const r = risk.review["top" + n];
                return (
                  "Top " +
                  n +
                  "% caught " +
                  num(r.tp) +
                  " delays with " +
                  num(r.fp) +
                  " false alerts."
                );
              })
              .join(" ")
          );
        } catch {
          return "See the Risk estimator tab for delivery review results.";
        }
      }
      case 4:
        return (
          "31 May 2018 snapshot • " +
          data.customers.groups
            .map((g) => g.name + " " + pct(g.return_rate, 1))
            .join(" · ") +
          ". Overall, " +
          pct(data.customers.rate, 1) +
          " bought again within 90 days."
        );
      case 5:
        return a.category;
      case 6:
        return a.ratings;
    }
    const vector = new Map();
    for (const word of q.toLowerCase().match(/[a-z]+/g) || []) {
      if (Object.hasOwn(index.idf, word))
        vector.set(word, (vector.get(word) || 0) + index.idf[word]);
    }
    const length = Math.hypot(...vector.values());
    const best = {};
    for (const item of index.examples) {
      const score =
        Object.entries(item.weights).reduce(
          (sum, [term, v]) => sum + v * (vector.get(term) || 0),
          0,
        ) / (length || 1);
      if (!best[item.topic] || score > best[item.topic].score)
        best[item.topic] = { ...item, score };
    }
    const [top, next] = Object.values(best).sort((a, b) => b.score - a.score);
    const unsupported =
      /\d/.test(q) ||
      (q.toLowerCase().match(/[a-z]+/g) || []).some(
        (word) => !index.allowed.includes(word),
      );
    const matched =
      !unsupported && top.score >= 0.54 && top.score - next.score > 0.06;
    return matched
      ? report.answers[top.topic] + " Matched question • " + top.text
      : "Local matching could not answer this. Try “Which group spends the most?” or “Which category led sales?”";
  }
  function busy(state) {
    for (const b of document.querySelectorAll(
      "#ask button,.suggestions button",
    ))
      b.disabled = state;
    input.disabled = state;
  }
  function line(box, tag, value) {
    const el = document.createElement(tag);
    el.textContent = value;
    box.append(el);
    return el;
  }
  async function answer(q) {
    if (!q || pending) return;
    const ctrl = new AbortController();
    pending = ctrl;
    const timer = setTimeout(() => ctrl.abort(), 18000);
    busy(true);
    input.value = "";
    panel.hidden = false;
    const box = document.createElement("article");
    panel.prepend(box);
    if (panel.children.length > 6) panel.lastElementChild.remove();
    const status = line(box, "small", "Checking the dashboard…");
    line(box, "h3", q);
    try {
      const r = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ period, question: q, previous }),
        signal: ctrl.signal,
      });
      if (!r.ok) throw Error(String(r.status));
      const result = await r.json();
      if (pending !== ctrl || !panel.isConnected) return;
      if (
        result.source !== "Gemini" ||
        result.period !== period ||
        !Array.isArray(result.evidence)
      )
        throw Error("format");
      $("#askMode").textContent = "Gemini · Flash-Lite";
      status.textContent = "Gemini · " + period;
      if (!result.evidence.length)
        line(
          box,
          "p",
          "The available reports do not cover that question. Try a sales, customer or delivery metric.",
        );
      else {
        for (const v of result.evidence) line(box, "p", v);
        if (result.insight)
          line(box, "div", "AI interpretation · " + result.insight);
        previous = q;
      }
    } catch (e) {
      if (pending !== ctrl || !panel.isConnected) return;
      status.textContent =
        (e.message === "429"
          ? "Request limit reached. Try again in a minute."
          : "Gemini unavailable.") +
        " Local answer · " +
        period;
      $("#askMode").textContent = "Local fallback";
      line(box, "p", await local(q));
      previous = "";
    } finally {
      clearTimeout(timer);
      if (pending === ctrl) {
        pending = null;
        busy(false);
        input.placeholder = previous ? "Ask a follow-up…" : "Ask a question…";
      }
    }
  }
  form.onsubmit = (e) => {
    e.preventDefault();
    answer(input.value.trim());
  };
  document.querySelectorAll(".suggestions button").forEach(
    (b) =>
      (b.onclick = () => {
        answer(b.textContent);
        panel.scrollIntoView({ block: "nearest" });
      }),
  );
  $("#restart").onclick = () => {
    pending?.abort();
    pending = null;
    previous = "";
    busy(false);
    input.value = "";
    input.placeholder = "Ask a question…";
    panel.replaceChildren();
    panel.hidden = true;
    input.focus();
  };
}
function customers(s) {
  const r = report,
    one = r.segments[0],
    repeat = s.buyers - one.buyers;
  exportsForPage = ["groups", "segments", "states", "payments"];
  return (
    cards([
      ["Unique buyers", num(s.buyers), "Across delivered orders"],
      ["Repeat buyers", num(repeat), "Two or more orders"],
      ["Repeat share", pct(repeat, s.buyers), "Of buyers in period"],
      ["Spend per buyer", money(s.sales / s.buyers), "Excludes freight"],
    ]) +
    segmentation(r) +
    note("A campaign to test", r.answers.target) +
    '<div class="grid"><section><h2>Purchase frequency</h2><p>One buyer can place multiple orders.</p>' +
    table(
      ["Segment", "Buyers", "Share", "Sales"],
      r.segments.map((x) => [
        x.segment,
        num(x.buyers),
        pct(x.buyers, s.buyers),
        money(x.sales),
      ]),
    ) +
    "<small>Segments use the unique buyer ID and purchases within the selected dates.</small></section>" +
    "<section><h2>Payment methods</h2><p>Order share by largest payment part</p>" +
    bars(
      r.payments.map((x) => [
        clean(x.method),
        x.orders,
        pct(x.orders, s.orders),
      ]),
      s.orders,
    ) +
    "</section></div>" +
    "<section><h2>Buyer states</h2>" +
    table(
      ["State", "Delivered orders", "Sales", "Late share"],
      r.states.map((x) => [
        states[x.region],
        num(x.orders),
        money(x.sales),
        pct(x.late_pct),
      ]),
    ) +
    "</section>"
  );
}
function delivery(s) {
  const r = report,
    [on, late] = r.service;
  exportsForPage = ["service", "delays", "sellers"];
  return (
    cards([
      ["On time", pct(on.orders, s.dated), num(on.orders) + " orders"],
      [
        "Late deliveries",
        num(s.delayed),
        pct(s.delayed, s.dated) + " of dated orders",
      ],
      [
        "On-time rating",
        on.rating.toFixed(2) + " / 5",
        num(on.rated) + " rated orders",
      ],
      [
        "Late rating",
        late.rating.toFixed(2) + " / 5",
        num(late.rated) + " rated orders",
      ],
    ]) +
    '<div class="grid equal"><section><h2>Rating by delivery delay</h2><p>Average rating out of five stars</p>' +
    bars(
      r.delays.map((x) => [
        x.delay + " · " + num(x.rated) + " ratings",
        x.rating,
        x.rating.toFixed(2),
      ]),
      5,
      true,
    ) +
    "</section>" +
    "<section><h2>Low ratings</h2><p>Share of rated orders with 1 or 2 stars</p>" +
    bars(
      r.service.map((x) => [x.delivery, x.poor_pct, pct(x.poor_pct)]),
      100,
      true,
    ) +
    "<p>" +
    num(s.orders - s.dated) +
    " orders without a delivery date are excluded. Each rated order counts once.</p></section></div>" +
    note(
      "Prioritize overdue shipments",
      "Start by testing early customer updates for orders approaching their promised date. Delays and low ratings are associated, but these data alone cannot establish causation.",
    ) +
    "<section><h2>Top 20 sellers by sales</h2><p>Seller ID prefix and dispatch state. Each seller receives their own item sales. All sellers on a shared order inherit its delivery outcome and rating.</p>" +
    table(
      ["Seller", "State", "Orders", "Sales", "Late share", "Rating"],
      r.sellers.map((x) => [
        x.seller,
        x.state,
        num(x.orders),
        money(x.sales),
        pct(x.late_pct),
        x.rating.toFixed(2),
      ]),
    ) +
    "</section>"
  );
}
function estimator() {
  const m = data.model;
  const options = (key, label, choices, initial) =>
    `<label>${label}<select name="${key}">${choices.map(([v, t]) => `<option value="${v}" ${v === initial ? "selected" : ""}>${t}</option>`).join("")}</select></label>`;
  const calendar = (id, label, names, initial) =>
    options(
      id,
      label,
      names.split(" ").map((v, i) => [i + 1, v]),
      initial,
    );

  const { origins, regions, categories } = m.lookups.ui_options;
  const dropdown = (key, label, initial) =>
    options(
      key,
      label,
      (key === "origin" ? origins : regions).map((v) => [
        v,
        states[v] + " (" + v + ")",
      ]),
      initial,
    );
  const field = (key, name, value, min, max) =>
    "<label>" +
    name +
    '<input name="' +
    key +
    '" type="number" step="any" required min="' +
    min +
    '" max="' +
    max +
    '" value="' +
    value +
    '"></label>';
  return (
    '<div class="grid"><section><h2>Order details</h2><p>35 predictors · Change an input to update the estimate.</p><form id="inputs"><div class="grid equal">' +
    dropdown("origin", "Seller state", "SP") +
    dropdown("region", "Buyer state", "RJ") +
    field("days", "Days from approval to deadline", 14, 1, 90) +
    field("kg", "Total weight (kg)", 2, 0.01, 100) +
    field("goods", "Item total (R$)", 150, 1, 15000) +
    field("freight", "Freight (R$)", 23, 0, 1500) +
    '</div><details><summary>Route, basket and history</summary><p>Use the highest-priced item for category and seller. Distance is straight-line and stays fixed when you change states. History uses the last available Olist snapshot per seller and route.</p><div class="grid equal">' +
    field("km", "Distance (km)", 360, 0, 5000) +
    field("volume", "Total volume (cm³)", 5000, 1, 10000000) +
    field("items", "Item count", 1, 1, 100).replace('step="any"', 'step="1"') +
    options(
      "category",
      "Category",

      categories.map((k) => [k, clean(k)]),
      "health_beauty",
    ) +
    calendar(
      "month",
      "Approval month",
      "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec",
      5,
    ) +
    calendar("weekday", "Approval day", "Mon Tue Wed Thu Fri Sat Sun", 1) +
    options(
      "seller_id",
      "Seller history",
      [
        ["", "No history"],
        ...Object.keys(m.lookups.sellers)
          .sort()
          .map((id) => [id, id.slice(0, 10)]),
      ],
      "",
    ) +
    '</div><p id="history"></p></details>' +
    options(
      "policy",
      "Review policy",
      [
        ["top10", "Top 10% • focused review"],
        ["top15", "Top 15% • wider review"],
        ["top20", "Top 20% • broad review"],
        ["cost", "Cost rule • R$50 miss / R$5 false alert"],
      ],
      "top10",
    ) +
    '<button type="reset">Reset example</button></form></section>' +
    `<section class="result"><h2>Model risk score</h2>
<strong id="score" aria-live="polite"></strong><div id="decision"></div>
<hr><p>Higher scores indicate a greater risk of missing the promised date. Scores can overestimate actual risk.</p><p id="rule"></p><hr><p id="impact"></p></section></div>
<section><div class="row"><h2>Why this prediction?</h2><span class="pill">SHAP</span></div>
<p id="equation"></p><div id="drivers"></div>
<p>Orange increases estimated risk. Teal decreases it. Each value is a change in percentage points (pp) relative to the reference prediction.</p>
<details><summary>How the explanation works</summary><p>We start with the average score for 128 sampled training orders. For each factor, we average its contribution across all possible orders of adding the five groups. The exact calculation covers all 32 combinations. Route combines both states, same-state status and distance. Timing includes promised days, required speed, approval month and weekday. Basket covers weight, volume, category and units. Value combines item total, freight and their ratio. History includes late rates, transit times, promise buffers and recent order counts. Rounding can affect displayed sums.</p><p>These are model associations. Changing a deadline in the calculator does not prove that changing the real deadline prevents a delay. Some combinations may be uncommon.</p></details></section>

<section><h2>How did this policy perform?</h2>
<p>May–August 2018 · ${num(m.test_size)} orders · ${pct(m.test_rate, 1)} arrived late. The average raw score was ${pct(m.mean_score, 1)}.</p>
<div id="outcomes"></div>
<details><summary>Model comparison</summary>
<p>Four chronological validation folds selected Random Forest (250 trees) by average precision. The notebook refits it on ${num(m.train_size)} orders approved through March and delivered before May 2018. Higher average precision means better ranking of delays.</p>
${table(
  ["Training version", "ROC-AUC", "Average precision"],
  Object.values(m.comparison).map((r, i) => [
    [
      "5 predictors",
      "15 predictors",
      "35 predictors · earlier fit",
      "35 predictors · refreshed (in use)",
    ][i],
    r.ROC_AUC.toFixed(4),
    r.PR_AUC_AP.toFixed(4),
  ]),
)}
</details></section>`
  );
}
// The exporter stores a signed feature index, right child and float64
// threshold (or leaf probability) per node. A left child follows its parent.
function forestScore(m, row) {
  let total = 0;
  const { indices, values, roots } = m;
  for (let i = 0; i < roots.length; i++) {
    let j = roots[i],
      k;
    while ((k = indices[j * 4]) >= 0) {
      j = row[k] <= values[2 * j + 1] ? j + 1 : indices[4 * j + 1];
    }
    total += values[2 * j + 1];
  }
  return total / roots.length;
}
function encodeOrder(m, d) {
  const row = new Float32Array(m.width);
  for (const key of m.cat_cols) {
    const i = m.levels[key][d[key]];
    if (i !== undefined) row[i] = 1;
  }
  m.num_cols.forEach((k, i) => (row[m.width - m.num_cols.length + i] = d[k]));
  return row;
}
// Compute the 32 coalitions for exact five-group interventional SHAP.
function explainRisk(m, row) {
  const mixed = new Float32Array(m.width);
  const values = Array.from({ length: 32 }, (_, mask) => {
    if (mask === 31) return forestScore(m, row);
    let sum = 0;
    for (const ref of m.background) {
      for (let i = 0; i < m.width; i++)
        mixed[i] = mask & (1 << m.group_index[i]) ? row[i] : ref[i];
      sum += forestScore(m, mixed);
    }
    return sum / m.background.length;
  });
  const phi = Object.keys(m.feature_groups).map((_, i) => {
    let delta = 0;
    for (let mask = 0; mask < 32; mask++) {
      if (mask & (1 << i)) continue;
      const size = mask.toString(2).split("1").length - 1;
      delta +=
        (values[mask | (1 << i)] - values[mask]) / [5, 20, 30, 20, 5][size];
    }
    return delta;
  });
  return { base: values[0], phi };
}
function predict() {
  const form = $("#inputs"),
    m = data.model;
  if (!form.checkValidity()) {
    if (form.querySelector("details :invalid"))
      form.querySelector("details").open = true;
    $("#score").textContent = "—";
    $("#decision").textContent = "Check the input ranges.";
    for (const s of [
      "#drivers",
      "#equation",
      "#history",
      "#rule",
      "#impact",
      "#outcomes",
    ])
      $(s).textContent = "";
    return;
  }

  const x = Object.fromEntries(new FormData(form));
  for (const k of [
    "days",
    "goods",
    "freight",
    "items",
    "kg",
    "volume",
    "km",
    "month",
    "weekday",
  ])
    x[k] = Number(x[k]);
  const pair = x.origin + "_" + x.region,
    route = m.lookups.routes[pair],
    seller = m.lookups.sellers[x.seller_id];
  const d = {
    ...m.lookups.defaults,
    ...route,
    ...seller,
    ...x,
    route_pair: pair,
    same_state: Number(x.origin === x.region),
    km_missing: 0,
    volume_missing: 0,
    km_per_day: x.km / Math.max(x.days, 1),
    ratio: x.freight / x.goods,
    density: x.kg / Math.max(x.volume / 1000, 0.001),
    kg_per_item: x.kg / x.items,
    vol_per_item: x.volume / x.items,
    month_sin: Math.sin((2 * Math.PI * x.month) / 12),
    month_cos: Math.cos((2 * Math.PI * x.month) / 12),
    dow_sin: Math.sin((2 * Math.PI * (x.weekday - 1)) / 7),
    dow_cos: Math.cos((2 * Math.PI * (x.weekday - 1)) / 7),
    is_weekend: Number(x.weekday >= 6),
  };
  for (const name of ["route", "seller"])
    d["promise_buffer_" + name] = d.days - d[name + "_mean_days_60d"];
  for (const k of m.num_cols)
    if (k.startsWith("log_")) d[k] = Math.log1p(Math.max(0, d[k.slice(4)]));
  $("#history").textContent =
    "60-day late rates • Route " +
    pct(d.route_rate, 1) +
    (route ? "" : " (default)") +
    " · Seller " +
    pct(d.seller_rate, 1) +
    (seller ? "" : " (default)") +
    ". Recent orders (7 days) • Route " +
    num(d.route_orders_7d) +
    " · Seller " +
    num(d.seller_orders_7d) +
    ". Expected transit • Route " +
    num(d.route_mean_days_60d) +
    " days · Seller " +
    num(d.seller_mean_days_60d) +
    " days.";
  const row = encodeOrder(m, d);
  const score = forestScore(m, row),
    cost = x.policy === "cost";
  const cut =
    m.thresholds[cost ? "bayes_cost_cutoff" : x.policy + "_score_cutoff"];
  const logit = (p) => Math.log(p / (1 - p));
  const adjusted =
    1 /
    (1 +
      Math.exp(
        -logit(Math.min(1 - 1e-6, Math.max(score, 1e-6))) -
          logit(m.latest_platform_late_30d) +
          logit(m.train_base_rate),
      ));
  $("#score").textContent = pct(score, 1);
  $("#decision").textContent =
    ((cost ? adjusted : score) >= cut
      ? "Flag for review"
      : "Below review cutoff") +
    " · " +
    (cost ? "Adjusted score " + pct(adjusted, 1) + " · " : "") +
    "Cutoff " +
    pct(cut, 1);
  $("#rule").textContent = cost
    ? "The decision adjusts the raw score using the latest historical 30-day late rate (" +
      pct(m.latest_platform_late_30d, 1) +
      "). Costs are illustrative. SHAP explains the raw score."
    : "The cutoff approximates the highest " +
      x.policy.slice(3) +
      "% of scores in May–August 2018. A fixed cutoff cannot guarantee a monthly review count.";
  const r = m.review[x.policy];
  $("#impact").textContent =
    "On historical orders, this rule caught " +
    num(r.tp) +
    " of " +
    num(r.tp + r.fn) +
    " delays with " +
    num(r.fp) +
    " false alerts.";
  function results(name, v) {
    return [
      name,
      num(v.tp + v.fp),
      num(v.tp),
      num(v.fp),
      num(v.fn),
      pct(v.precision, 1),
      pct(v.recall, 1),
    ];
  }
  $("#outcomes").innerHTML =
    table(
      [
        "Rule",
        "Reviewed",
        "Caught",
        "False alerts",
        "Missed",
        "Precision",
        "Recall",
      ],
      [
        results(cost ? "Adjusted cost" : "Fixed cutoff", r),
        ...(cost ? [] : [results("Monthly queue", r.monthly)]),
      ],
    ) +
    "<p>" +
    (cost
      ? "Historical decisions used the 30-day late rate known at each approval."
      : "The fixed cutoff uses the full period’s score distribution. The monthly queue ranks each month separately and reviews its highest scores.") +
    " These are retrospective results.</p>";
  const { base, phi } = explainRisk(m, row);
  const signed = (n) =>
    (n < 0 ? "−" : "+") + Math.abs(100 * n).toFixed(2) + " pp";
  $("#equation").textContent =
    "Reference " +
    pct(base, 1) +
    "  " +
    signed(score - base) +
    "  =  " +
    pct(score, 1) +
    " estimated risk";
  const labels = Object.keys(m.feature_groups);
  const max = Math.max(...phi.map(Math.abs), 1e-10);
  $("#drivers").innerHTML = phi
    .map((value, i) => ({ value, label: labels[i] }))
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
    .map(
      ({ value, label }) =>
        `<div class="driver"><span>${label}</span><div class="axis"><i style="width:${(49 * Math.abs(value)) / max}%;${value < 0 ? "right:50%" : "left:50%"}"></i></div><b>${signed(value)}</b></div>`,
    )
    .join("");
}

let modelRequest;
function loadForest() {
  if (!modelRequest)
    modelRequest = Promise.all([
      fetch("risk.json").then((r) => r.json()),
      fetch("forest.bin").then((r) => r.arrayBuffer()),
    ]).then(([m, buffer]) => {
      if (buffer.byteLength !== 16 * m.node_count)
        throw Error("Unexpected forest size");
      m.indices = new Int32Array(buffer);
      m.values = new Float64Array(buffer);
      m.background = m.background.map((r) => Float32Array.from(r));
      return m;
    });
  return modelRequest;
}
function show() {
  screen = Math.max(
    0,
    ["overview", "customers", "delivery", "risk", "ask", "segments"].indexOf(
      location.hash.slice(1),
    ),
  );
  report = data.periods[$("#period").value];
  const category = $("#category");
  category.hidden = screen !== 0;
  if (screen === 0 && category.value)
    report = data.categories[$("#period").value][category.value];
  $("nav").innerHTML = pages
    .map(
      (p, i) =>
        '<button class="' +
        (i === screen ? "active" : "") +
        '" data-tab="' +
        i +
        '">' +
        p +
        "</button>",
    )
    .join("");
  $("#title").textContent = [
    "Sales overview",
    "Customer behavior",
    "Delivery & satisfaction",
    "Late delivery estimator",
    "Ask the dashboard",
    "Customer segmentation",
  ][screen];
  $("#filters").hidden = screen === 3 || screen === 5;
  if ($("#buyerMap")) Plotly.purge("buyerMap");
  $("#download").hidden = screen === 4;
  if ($("#trend")) Plotly.purge("trend");
  if (!report) {
    $("#download").hidden = true;
    $("#report").innerHTML = note(
      "No delivered orders",
      "Choose another period or category to see sales for this selection.",
    );
    return;
  }
  if (screen === 3 && !data.model) {
    $("#report").textContent = "Loading the delivery model…";
    loadForest()
      .then((m) => {
        data.model = m;
        if (screen === 3) show();
      })
      .catch(() => {
        modelRequest = null;
        if (screen === 3)
          $("#report").textContent =
            "Could not load the delivery model. Refresh to retry.";
      });
    return;
  }
  $("#report").innerHTML =
    [overview, customers, delivery, estimator, askPage, buyerPage][screen](
      report.summary[0],
    ) +
    (screen >= 3
      ? ""
      : "<details><summary>Data and definitions</summary><p>Filters use purchase date. Delivered orders only. Product sales sum item prices, excluding freight. Missing arrival dates are omitted from late rates. Ratings are averaged per reviewed order. The full dataset runs from September 2016 to October 2018 with sparse boundary months. Select the two January–August periods for like-for-like comparisons.</p></details>");
  if (screen === 0) {
    plot();
    $(".tabs").onclick = (e) => {
      if (e.target.dataset.metric) {
        metric = e.target.dataset.metric;
        plot();
      }
    };
  }
  if (screen === 5) enableBuyer();
  if (screen === 4) enableAsk();
  if (screen === 3) {
    $("#inputs").oninput = predict;
    $("#inputs").onreset = () => {
      setTimeout(predict, 0);
    };
    $("#inputs").onsubmit = (e) => e.preventDefault();
    predict();
  }
}
$("#download").onclick = () => {
  const lines = ["group,label,metric,value"];
  for (const key of exportsForPage)
    for (const row of key === "groups" ? report.rfm.groups : report[key]) {
      const [label, ...values] = Object.entries(row);
      for (const [k, v] of values) lines.push([key, label[1], k, v].join(","));
    }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([lines.join("\n")], { type: "text/csv" }),
  );
  a.download =
    "olist-" +
    pages[screen] +
    "-" +
    $("#period").value +
    (screen === 0 && $("#category").value ? "-" + $("#category").value : "") +
    ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
};
$("nav").onclick = (e) => {
  if (e.target.dataset.tab)
    location.hash = [
      "overview",
      "customers",
      "delivery",
      "risk",
      "ask",
      "segments",
    ][e.target.dataset.tab];
};
$("#category").onchange = show;
$("#period").onchange = show;
Promise.all(
  ["data.json", "customers.json", "categories.json"].map((url) =>
    fetch(url).then((r) => r.json()),
  ),
)
  .then(([d, customers, categories]) => {
    d.categories = categories;
    $("#category").add(new Option("All categories", ""));
    for (const key of [
      ...new Set(Object.values(categories).flatMap(Object.keys)),
    ].sort())
      $("#category").add(new Option(clean(key), key));
    d.customers = customers;
    data = d;
    $("#period").innerHTML = Object.keys(d.periods)
      .map((p) => "<option>" + p + "</option>")
      .join("");
    window.onhashchange = () => {
      show();
      window.scrollTo(0, 0);
    };
    show();
  })
  .catch(
    () =>
      ($("#report").textContent =
        "Unable to load report. Refresh the page to try again."),
  );
