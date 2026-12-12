"""A short Python version of the portfolio dashboard. Run streamlit run app.py."""

import json
from pathlib import Path
from src.delivery_inference import load_delivery_bundle, predict_delivery_risk
import pandas as pd
import streamlit as st
from src import assistant

st.set_page_config(page_title="Olist Analytics", layout="wide")
data = json.loads(Path("public/data.json").read_text(encoding="utf-8"))
st.title("Olist | Sales and delivery")
st.caption("Brazil • Delivered orders • Item value in reais, excluding freight")
period = st.selectbox("Purchase period", list(data["periods"]))
r = data["periods"][period]
s = r["summary"][0]
a, b, c, d = st.columns(4)
a.metric("Product sales", f"R$ {s['sales']:,.2f}")
b.metric("Orders", f"{s['orders']:,}")
c.metric("Average order", f"R$ {s['aov']:,.2f}")
d.metric("Late", f"{s['delayed'] / s['dated']:.2%}")
overview, buyers, service, risk, ask, profiles = st.tabs(
    ["Sales", "Customers", "Delivery", "Risk estimator", "Ask data", "Segments"]
)

with overview:
    st.subheader("Monthly sales")
    st.line_chart(pd.DataFrame(r["months"]), x="month", y="sales")
    st.subheader("Categories ranked by item sales")
    st.dataframe(r["categories"], hide_index=True)
with buyers:
    st.subheader("Buyer segments · K-Means")
    st.caption(
        "Days since last purchase, orders and spend are group averages within this period."
    )
    groups = pd.DataFrame(r["rfm"]["groups"])
    st.dataframe(
        groups[["name", "buyers", "days", "orders", "spend", "sales"]], hide_index=True
    )
    st.info(r["answers"]["target"])
    st.subheader("Purchases per buyer within this period")
    st.dataframe(r["segments"], hide_index=True)
    st.subheader("Buyer states")
    st.dataframe(r["states"], hide_index=True)
    st.subheader("Primary payment method")
    st.dataframe(r["payments"], hide_index=True)
with service:
    st.subheader("Delivery delays and ratings")
    st.dataframe(r["delays"], hide_index=True)
    st.caption(
        "Compare ratings by delay length. The association does not establish cause."
    )
    st.subheader("Top 20 sellers by sales")
    st.dataframe(r["sellers"], hide_index=True)


@st.cache_resource
def delivery_bundle():
    return load_delivery_bundle()


with risk:
    bundle = delivery_bundle()
    cfg = bundle["cfg"]
    look = cfg["lookups"]
    ui = look["ui_options"]
    st.subheader("Late delivery estimator")
    st.caption(
        "35 predictors • Historical demo independent of the sales period. Route and seller history use the latest available snapshots."
    )

    def choose(label, key, default):
        return st.selectbox(label, ui[key], index=ui[key].index(default))

    left, right = st.columns(2)
    with left:
        origin = choose("Seller state", "origins", "SP")
        days = st.number_input("Days from approval to deadline", 1.0, 90.0, 14.0)
        goods = st.number_input("Item total (R$)", 1.0, 15000.0, 150.0)
    with right:
        region = choose("Buyer state", "regions", "RJ")
        kg = st.number_input("Total weight (kg)", 0.01, 100.0, 2.0)
        freight = st.number_input("Freight (R$)", 0.0, 1500.0, 23.0)
    with st.expander("Route, basket and history"):
        km = st.number_input("Distance (km)", 0.0, 5000.0, 360.0)
        volume = st.number_input("Volume (cm³)", 1.0, 10000000.0, 5000.0)
        items = st.number_input("Item count", 1, 100, 1)
        category = choose("Category", "categories", "health_beauty")
        month = st.selectbox("Approval month", range(1, 13), index=4)
        weekday = st.selectbox(
            "Approval weekday",
            range(1, 8),
            format_func=lambda x: "Mon Tue Wed Thu Fri Sat Sun".split()[x - 1],
        )
        seller = st.selectbox(
            "Seller history",
            [""] + sorted(look["sellers"]),
            format_func=lambda x: x[:10] or "No history",
        )
        history = (
            look["defaults"]
            | look["routes"].get(origin + "_" + region, {})
            | look["sellers"].get(seller, {})
        )
        st.caption(
            f"60-day late rates • Route {history['route_rate']:.2%} · Seller {history['seller_rate']:.2%}. Unknown histories use 5%."
        )
    policies = {
        "top10": "Top 10%",
        "top15": "Top 15%",
        "top20": "Top 20%",
        "cost": "Cost rule • R$50 per miss / R$5 per false alert",
    }
    policy = st.selectbox("Review policy", list(policies), format_func=policies.get)
    order = dict(
        origin=origin,
        region=region,
        days=days,
        kg=kg,
        goods=goods,
        freight=freight,
        km=km,
        volume=volume,
        items=items,
        category=category,
        purchase_month=month,
        weekday=weekday,
        seller_id=seller,
    )
    result = predict_delivery_risk(order, bundle, policy=policy)
    st.metric("Model risk score", f"{result['raw_probability']:.2%}")
    decision = "Flag for review" if result["flag"] else "Below review cutoff"
    st.write(f"{decision} · Cutoff {result['threshold']:.2%}")
    if policy == "cost":
        st.caption(
            f"Decision uses the adjusted score of {result['adjusted_probability']:.2%} based on the latest historical 30-day late rate. Costs are illustrative."
        )
    else:
        st.caption(
            "Single-order cutoffs approximate the highest scores from May–August 2018. Monthly queues rank each month separately."
        )
    st.subheader("Why this prediction?")
    st.caption(
        f"Grouped SHAP explains the raw score relative to {result['reference']:.2%} across 128 training orders. Changes are in percentage points."
    )
    st.bar_chart(
        pd.Series(result["contributions"], name="Change (pp)") * 100, horizontal=True
    )
    st.subheader("Historical performance • May–August 2018")
    st.caption(
        f"On {cfg['test_size']:,} orders, {cfg['test_rate']:.2%} arrived late. Mean raw score {cfg['mean_score']:.2%}. ROC-AUC {cfg['test_metrics_fresh']['ROC_AUC']:.4f}."
    )
    review = cfg["review"][policy]
    rows = {"Adjusted cost" if policy == "cost" else "Fixed cutoff": review}
    if "monthly" in review:
        rows["Monthly queue"] = review["monthly"]
    st.table(
        pd.DataFrame.from_dict(rows, orient="index")[
            ["tp", "fp", "fn", "precision", "recall"]
        ].rename(columns={"tp": "Caught", "fp": "False alerts", "fn": "Missed"})
    )
with ask:
    import urllib.request

    st.subheader("Ask about this period")
    st.caption(
        "Questions and aggregate metrics go to Gemini through the deployed Olist service. Leave out personal details and keys."
    )
    if st.session_state.get("chat_period") != period:
        st.session_state.chat_period = period
        st.session_state.chat = []
    if st.button("New chat"):
        st.session_state.chat = []
    with st.form("question", clear_on_submit=True):
        prompt = st.text_input(
            "Business question",
            max_chars=300,
            placeholder="Which group spends the most?",
        )
        submit = st.form_submit_button("Ask")
    if submit and prompt.strip():
        question = prompt.strip()
        last = st.session_state.chat[-1] if st.session_state.chat else None
        previous = last[0] if last and last[1] == "Gemini" else ""
        payload = json.dumps(
            dict(period=period, question=question, previous=previous)
        ).encode()
        req = urllib.request.Request(
            "https://olist-sales-delivery.vercel.app/api/ask",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with (
                st.spinner("Checking the dashboard…"),
                urllib.request.urlopen(req, timeout=18) as response,
            ):
                result = json.load(response)
            source = "Gemini"
            lines = result["evidence"] or [
                "The available reports do not cover that question."
            ]
            if result.get("insight"):
                lines.append("AI interpretation · " + result["insight"])
        except (OSError, ValueError, KeyError, TypeError):
            source = "Gemini unavailable · Local answer"
            topic = assistant.match(question, data["assistant"])
            lines = [
                r["answers"][topic]
                if topic
                else "No reliable match. Try asking which group spends the most."
            ]
        st.session_state.chat = (st.session_state.chat + [(question, source, lines)])[
            -6:
        ]
    for q, source, lines in reversed(st.session_state.chat):
        with st.container(border=True):
            st.caption(source + " · " + period)
            st.text(q)
            for line in lines:
                st.text(line)
st.caption("Olist Brazilian E-Commerce Public Dataset • CC BY-NC-SA 4.0")

with profiles:
    from src.customer_model import predict as assign_segment

    m = json.loads(Path("public/customers.json").read_text())
    st.subheader("Customer segmentation")
    st.caption(
        "Fixed snapshot through 31 May 2018, independent of the sales filter. Include delivered orders and exclude freight."
    )
    cols = st.columns(3)
    inputs = [
        cols[0].number_input("Days since last purchase", 0, m["maxDays"], 90),
        cols[1].number_input("Delivered orders", 1, m["maxOrders"], 2),
        cols[2].number_input("Total spend (R$)", 0.01, m["maxSpend"], 240.0),
    ]
    first, second, adv = assign_segment(inputs, m)
    g = m["groups"][first]
    st.subheader(g["name"])
    st.info(
        f"{g['return_rate']:.2%} of these buyers bought again within 90 days. {g['action']}"
    )
    st.caption(
        f"Positive squared distance differences favour this group over {m['groups'][second]['name']}."
    )
    st.table(
        pd.DataFrame(
            {
                "Profile": inputs,
                "Group mean": [g["recency"], g["frequency"], g["monetary"]],
                "All buyers": m["mean"],
                "Advantage": adv,
            },
            index=["Days", "Orders", "Spend"],
        ).round(3)
    )
    st.subheader("90-day outcomes")
    groups = pd.DataFrame(m["groups"]).set_index("name")
    groups["Bought again"] = groups.return_rate.map("{:.2%}".format)
    st.table(groups[["buyers", "returns", "Bought again", "revenue90"]].round(2))
    st.caption(
        "Revenue90 is average new item sales in reais across all members. Historical rates do not measure campaign impact."
    )
    dots = pd.DataFrame(m["points"], columns=["PC1", "PC2", "Segment"])
    dots["Segment"] = dots.Segment.map(groups.index.to_series().reset_index(drop=True))
    st.scatter_chart(dots, x="PC1", y="PC2", color="Segment")
    with st.expander("Compare models and behaviour"):
        st.dataframe(m["finalists"])
        st.dataframe(
            groups[["basket", "rating", "installments", "delivery_days", "late_rate"]]
        )
