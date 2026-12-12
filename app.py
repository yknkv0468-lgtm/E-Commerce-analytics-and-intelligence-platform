"""A short Python version of the portfolio dashboard. Run streamlit run app.py."""

import json
from pathlib import Path
from math import exp
import pandas as pd
import streamlit as st
import assistant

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
overview, buyers, service, risk, ask = st.tabs(
    ["Sales", "Customers", "Delivery", "Risk estimator", "Ask data"]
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
with risk:
    st.caption(
        "One logistic regression model for all periods. The example is independent of the filter."
    )
    model = data["model"]
    w = model["weights"]

    def choose(prefix, label, default):
        states = [k.split("_")[1] for k in w if k.startswith(prefix + "_")]
        return st.selectbox(label, states, index=states.index(default))

    origin = choose("origin", "Seller state", "SP")
    region = choose("region", "Buyer state", "RJ")
    days = st.slider("Days until promised delivery", 1, 90, 14)
    kg = st.number_input("Weight in kg", 0.01, 100.0, 2.0)
    goods = st.number_input("Item value in reais", 1.0, 15000.0, 150.0)
    freight = st.number_input("Freight in reais", 0.0, 1500.0, 23.0)
    z = model["intercept"] + w["origin_" + origin] + w["region_" + region]
    z += w["days"] * days + w["kg"] * kg + w["ratio"] * freight / goods
    st.metric("Estimated late delivery risk", f"{1 / (1 + exp(-z)):.2%}")
    st.caption(
        f"Later test orders: {model['test']:,} • ROC-AUC {model['auc']:.3f}. Illustrative probability only."
    )
with ask:
    st.subheader("Ask about this period")
    st.caption("Local TF-IDF retrieval. Choose dates with the period filter.")
    example = st.selectbox(
        "Example", [items[0] for items in assistant.questions.values()]
    )
    prompt = st.text_input("Or enter one question", max_chars=160)
    topic = assistant.match(prompt.strip() or example, data["assistant"])
    if topic:
        st.caption("Matched topic: " + assistant.questions[topic][0])
        st.info(r["answers"][topic])
    else:
        st.warning("No reliable match. Try one of the example questions.")
st.caption("Olist Brazilian E-Commerce Public Dataset • CC BY-NC-SA 4.0")
