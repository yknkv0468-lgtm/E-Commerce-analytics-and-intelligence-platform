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
          '<span class="icon"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="' +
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
function bars(rows, max, teal = false) {
  return (
    '<div class="bars ' +
    (teal ? "teal" : "") +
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
        line: { color: "#255be1", width: 3 },
        marker: {
          size: series.map((d) => (d === peak ? 10 : 6)),
          color: series.map((d) => (d === peak ? "#009a88" : "#255be1")),
        },
        fill: "tozeroy",
        fillcolor: "rgba(37,91,225,.09)",
        hovertemplate:
          "%{x|%b %Y}<br>" +
          (sales ? "R$ %{y:,.2f}" : "%{y:,} orders") +
          "<extra></extra>",
      },
    ],
    {
      margin: { t: 17, r: 19, b: 34, l: 47 },
      font: { family: "Arial", size: 11, color: "#516781" },
      xaxis: {
        type: "date",
        showgrid: false,
        nticks: 6,
        tickformat: "%b '%y",
        fixedrange: true,
      },
      yaxis: {
        gridcolor: "#e9eef6",
        zeroline: false,
        rangemode: "tozero",
        fixedrange: true,
      },
      hovermode: "x",
      hoverlabel: { bgcolor: "#102844", font: { color: "white" } },
    },
    { responsive: true, displayModeBar: false },
  );
}
function overview(s) {
  const r = report,
    [on, late] = r.service;
  exportsForPage = ["months", "categories"];
  return (
    cards([
      ["Product sales", short(s.sales), "Excludes freight"],
      ["Delivered orders", num(s.orders), "By purchase date"],
      ["Average order", money(s.aov), "Per delivered order"],
      [
        "Late deliveries",
        pct(s.delayed, s.dated),
        num(s.delayed) + " orders late",
      ],
    ]) +
    '<div class="grid"><section><div class="row"><h2>Monthly performance</h2><div class="tabs"><button data-metric="sales">Sales</button><button data-metric="orders">Orders</button></div></div><p id="peak"></p><div class="chart" id="trend"></div></section>' +
    '<section><div class="row"><h2>Top categories</h2><span class="pill">By sales</span></div><p>Based on individual product lines</p>' +
    bars(
      r.categories
        .slice(0, 6)
        .map((c) => [clean(c.category), c.sales, money(Math.round(c.sales))]),
      r.categories[0].sales,
      true,
    ) +
    "</section></div>" +
    note(
      "Late orders averaged " +
        (on.rating - late.rating).toFixed(2) +
        " fewer stars",
      "Buyers rated on-time orders " +
        on.rating.toFixed(2) +
        "/5 and late orders " +
        late.rating.toFixed(2) +
        '/5. Review delivery performance before expanding sales promotions. <a href="#delivery">Explore deliveries →</a>',
    ) +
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
          money(x.sales / x.orders),
        ]),
    ) +
    "</section>"
  );
}
function segmentation(r) {
  const groups = r.rfm.groups,
    s = r.summary[0];
  return `<section class="clusters">
   <div class="row"><h2>Buyer segments</h2><span class="pill">K-Means · 4 groups</span></div>
   <p>Grouped by days since last purchase, delivered order count and total spend. “Singles” bought once in this period.</p>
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

function askPage() {
  const items = data.assistant.examples.filter(
    (e, i, a) => a.findIndex((x) => x.topic === e.topic) === i,
  );
  return `<div class="grid"><section class="ask"><span class="pill">Local NLP · No external API</span>
 <h2>Ask about this period</h2><p>Ask one question at a time. Choose dates with the period menu above.</p>
 <form id="ask"><input type="text" aria-label="Business question" placeholder="Which group spends the most?" maxlength="160" required><button>Ask</button></form>
 <div id="reply" aria-live="polite"></div>
 <details><summary>How answers work</summary><p>TF-IDF gives distinctive words more weight. Cosine similarity matches your question to an example. The answer uses figures already calculated from this period's data. Check the matched question to make sure it captures your intent.</p><p>This is local retrieval, without generative AI. It supports the topics listed here. It cannot estimate profit, forecast sales or answer for individual locations.</p></details></section>
 <section><h2>Questions to try</h2><div class="suggestions">${items.map((i) => `<button>${i.text}</button>`).join("")}</div></section></div>`;
}
let lastQuestion = "Which segment should we target?";
function enableAsk() {
  const input = $("#ask input"),
    index = data.assistant;
  function answer(q) {
    lastQuestion = q;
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
    const panel = $("#reply");
    panel.innerHTML = "<small></small><h3></h3><p></p><div></div>";
    panel.querySelector("small").textContent = $("#period").value;
    panel.querySelector("h3").textContent = q;
    panel.querySelector("p").textContent = matched
      ? report.answers[top.topic]
      : "I could not match that reliably. Pick a suggested question or rephrase it without dates or extra filters.";
    if (matched)
      panel.querySelector("div").textContent = "Matched question: " + top.text;
  }
  $("#ask").onsubmit = (e) => {
    e.preventDefault();
    if (input.value.trim()) answer(input.value.trim());
  };
  document.querySelectorAll(".suggestions button").forEach(
    (b) =>
      (b.onclick = () => {
        input.value = b.textContent;
        answer(input.value);
        $("#reply").scrollIntoView({ block: "nearest" });
      }),
  );
  answer(lastQuestion);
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
  const dropdown = (id, label, initial) =>
    "<label>" +
    label +
    '<select name="' +
    id +
    '">' +
    Object.keys(m.weights)
      .filter((k) => k.startsWith(id + "_"))
      .map((k) => k.split("_")[1])
      .map(
        (code) =>
          '<option value="' +
          code +
          '" ' +
          (initial === code ? "selected" : "") +
          ">" +
          states[code] +
          " (" +
          code +
          ")</option>",
      )
      .join("") +
    "</select></label>";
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
    '<div class="grid"><section><h2>Order details</h2><p>15 predictors · Edit the order or expand the additional assumptions.</p><form id="inputs"><div class="grid equal">' +
    dropdown("origin", "Seller state", "SP") +
    dropdown("region", "Buyer state", "RJ") +
    field("days", "Days from approval to deadline", 14, 1, 90) +
    field("kg", "Total weight (kg)", 2, 0.01, 100) +
    field("goods", "Item total (R$)", 150, 1, 15000) +
    field("freight", "Freight (R$)", 23, 0, 1500) +
    '</div><details><summary>Route, basket and history</summary><p>These example inputs stay fixed when you change states. Adjust them to match your order. Distance is straight-line. Use the highest-priced item for category and seller.</p><div class="grid equal">' +
    field("km", "Distance (km)", 360, 0, 5000) +
    field("volume", "Total volume (cm³)", 5000, 1, 10000000) +
    field("items", "Item count", 1, 1, 100).replace('step="any"', 'step="1"') +
    options(
      "category",
      "Category",
      Object.keys(m.weights)
        .filter((k) => k.startsWith("category_"))
        .map((k) => [k.slice(9), clean(k.slice(9))]),
      "health_beauty",
    ) +
    calendar(
      "month",
      "Purchase month",
      "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec",
      5,
    ) +
    calendar("weekday", "Purchase day", "Mon Tue Wed Thu Fri Sat Sun", 1) +
    field("seller", "Seller late rate (%)", 5, 0, 100) +
    field("route", "State pair late rate (%)", 5, 0, 100) +
    '</div><p>Use deliveries in the 60 days before approval. Each rate is 100 × (delays + 1) / (deliveries + 20). With no history, use 5%.</p></details><button type="reset">Reset example</button></form></section>' +
    `<section class="result"><h2>Late delivery risk</h2>
<strong id="score" aria-live="polite"></strong><div id="decision"></div>
<hr><p>Estimated chance of arriving after the promised date. Use this as a guide for reviewing orders. Unusual orders may have unreliable estimates.</p></section></div>
<section><div class="row"><h2>Why this prediction?</h2><span class="pill">SHAP</span></div>
<p id="equation"></p><div id="drivers"></div>
<p>Orange increases estimated risk. Teal decreases it. Each value is a change in percentage points (pp) relative to the reference prediction.</p>
<details><summary>How the explanation works</summary><p>We start with the average score for 128 sampled training orders. For each factor, we average its contribution across all possible orders of adding the five groups. The exact calculation covers all 32 combinations. Route combines both states, same-state status and distance. Timing includes promised days, month and weekday. Basket covers weight, volume, category and units. Value combines item total and freight ratio. History combines both late rates. Rounding can affect displayed sums.</p><p>These are model associations. Changing a deadline in the calculator does not prove that changing the real deadline prevents a delay. Some combinations may be uncommon.</p></details></section>
<section><h2>How reliable is this estimate?</h2>
<p>Of ${num(m.test)} orders approved from May 2018 onward, ${pct(m.baseline, 1)} were late. The model estimated ${pct(m.rawMean, 1)} on average. We selected the most precise cutoff that caught at least half of delays in each validation month. On later orders it caught ${pct(m.metrics.recall,1)} of delays, below that target. Scores at or above the cutoff trigger review.</p>
${table(["Accuracy", "Precision", "Recall", "F1", "ROC-AUC", "Avg. precision"], [[pct(m.metrics.accuracy, 1), pct(m.metrics.precision, 1), pct(m.metrics.recall, 1), m.metrics.f1.toFixed(3), m.auc.toFixed(3), m.ap.toFixed(3)]])}
<p>${num(m.metrics.tp)} late orders identified · ${num(m.metrics.fp)} false alerts · ${num(m.metrics.fn)} missed delays</p>
<p>The former 11.86% cutoff flagged 1,264 orders. The new cutoff flags 3,805, catching 234 additional delays at the cost of 2,307 more false alerts.</p>
<p>Predicting every delivery on time would score ${pct(1 - m.baseline, 1)} accuracy and miss all delays.</p>
<details><summary>How we selected logistic regression</summary>
<p>We compared ordinary and class-balanced models across four monthly validation folds. Mean average precision measures how well late orders rank near the top.</p>
${table(
  ["Model", "Ordinary", "Balanced"],
  [
    ["Logistic regression", "0.0903", "0.0839"],
    ["Random Forest", "0.0815", "0.0822"],
    ["XGBoost", "0.0802", "0.0760"],
  ],
)}
<p>Testing 12 logistic regression settings selected C = 0.1 (mean average precision 0.0950) with ordinary weights. The final fit used ${num(m.train)} orders approved before December 2017. Cutoff selection used ${num(m.tune)} January–March 2018 approvals. Only outcomes known before May entered development. April allowed time for deliveries.</p></details></section>`
  );
}
// Exact interventional SHAP for five grouped features. Bit i selects this order's
// value instead of the reference order's value. Average over the sampled orders.
function explainRisk(m, parts) {
  const values = Array.from({ length: 32 }, (_, mask) => {
    let sum = 0;
    for (const ref of m.background) {
      let z = m.intercept;
      parts.forEach((v, i) => {
        z += mask & (1 << i) ? v : ref[i];
      });
      sum += 1 / (1 + Math.exp(-z));
    }
    return sum / m.background.length;
  });
  const phi = parts.map((_, i) => {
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
    m = data.model,
    w = m.weights;
  if (!form.checkValidity()) {
    if (form.querySelector("details :invalid"))
      form.querySelector("details").open = true;
    $("#score").textContent = "—";
    $("#decision").textContent = "Check the input ranges.";
    for (const s of ["#drivers", "#equation"]) $(s).textContent = "";
    return;
  }
  const x = Object.fromEntries(new FormData(form)),
    ratio = x.freight / x.goods;
  const parts = [
    w["origin_" + x.origin] +
      w["region_" + x.region] +
      w.same_state * Number(x.origin === x.region) +
      w.km * Math.log1p(+x.km),
    (w.days * x.days) / 10 +
      w["purchase_month_" + x.month] +
      w["weekday_" + x.weekday],
    w.kg * Math.log1p(+x.kg) +
      w.volume * Math.log1p(+x.volume) +
      w.items * Math.log1p(+x.items) +
      w["category_" + x.category],
    w.ratio * Math.log1p(ratio) + w.goods * Math.log1p(+x.goods),
    (w.seller_rate * x.seller + w.route_rate * x.route) / 10,
  ];
  const z = parts.reduce((a, b) => a + b, m.intercept);
  const score = 1 / (1 + Math.exp(-z)),
    cut = m.rawThreshold;
  $("#score").textContent = pct(score, 1);
  $("#decision").textContent =
    (score >= cut ? "Flag for review" : "Below review cutoff") +
    " · Review cutoff " +
    pct(cut, 1);
  const { base, phi } = explainRisk(m, parts);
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
  const labels = [
    "Route · " + x.origin + " → " + x.region,
    "Timing · " + num(x.days) + " days",
    "Basket · " + num(x.kg) + " kg",
    "Value and freight",
    "Delivery history",
  ];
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

function show() {
  screen = Math.max(
    0,
    ["overview", "customers", "delivery", "risk", "ask"].indexOf(
      location.hash.slice(1),
    ),
  );
  report = data.periods[$("#period").value];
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
  ][screen];
  $("#filters").hidden = screen === 3;
  $("#download").hidden = screen === 4;
  if ($("#trend")) Plotly.purge("trend");
  $("#report").innerHTML =
    [overview, customers, delivery, estimator, askPage][screen](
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
  a.download = "olist-" + pages[screen] + "-" + $("#period").value + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
};
$("nav").onclick = (e) => {
  if (e.target.dataset.tab)
    location.hash = ["overview", "customers", "delivery", "risk", "ask"][
      e.target.dataset.tab
    ];
};
$("#period").onchange = show;
fetch("data.json")
  .then((r) => r.json())
  .then((d) => {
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
