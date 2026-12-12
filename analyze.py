"""Refresh the dashboard. Run python analyze.py data/raw from this directory."""

import json
from pathlib import Path
import sys
import duckdb
import pandas as pd
from train import train
from segments import segment
import assistant

root = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")
db = duckdb.connect()
for file in root.glob("*.csv"):
    name = file.stem.removeprefix("olist_").removesuffix("_dataset")
    db.read_csv(str(file)).create_view(name)
db.execute(Path("prepare.sql").read_text())
assert db.sql(
    "SELECT COUNT(*) = COUNT(DISTINCT order_id) AND COUNT(*)=96478 FROM sales"
).fetchone()[0]

# Save a simple flat file for Power BI. Local numeric buyer IDs preserve repeat orders.
db.execute("""COPY (
 SELECT purchased, dense_rank() OVER (ORDER BY buyer) AS customer, region, goods, late, rating
 FROM sales ORDER BY purchased,order_id
) TO 'data/orders.csv' (HEADER)""")
data = pd.read_csv("data/orders.csv")
print("Missing values by field:", data.isna().sum().to_dict())
print(data[["goods", "rating"]].describe().round(2))
assert round(data.goods.sum(), 2) == 13221498.11

periods = {
    "Jan 2017 – Aug 2018": ("2017-01-01", "2018-08-31"),
    "Jan – Aug 2017": ("2017-01-01", "2017-08-31"),
    "Jan – Aug 2018": ("2018-01-01", "2018-08-31"),
    "Full dataset": ("2016-09-04", "2018-10-17"),
}
queries = Path("questions.sql").read_text().strip().rstrip(";").split(";")
reports = {}
for label, (start, end) in periods.items():
    db.execute(
        f"CREATE OR REPLACE VIEW selected AS SELECT * FROM sales WHERE purchased BETWEEN '{start}' AND '{end}'"
    )
    report = {}
    for key, query in zip(
        [
            "summary",
            "months",
            "categories",
            "segments",
            "states",
            "payments",
            "service",
            "sellers",
            "delays",
        ],
        queries,
        strict=True,
    ):
        report[key] = json.loads(
            db.sql(query).df().to_json(orient="records", double_precision=4)
        )
    totals = report["summary"][0]
    assert round(sum(r["sales"] for r in report["categories"]), 2) == totals["sales"]
    assert sum(r["buyers"] for r in report["segments"]) == totals["buyers"]
    print(label, totals, report["service"])
    report["rfm"] = segment(db, end)
    groups = report["rfm"]["groups"]
    assert sum(g["buyers"] for g in groups) == totals["buyers"]
    assert round(sum(g["sales"] for g in groups), 2) == totals["sales"]
    report["answers"] = assistant.answers(report)
    reports[label] = report

output = {"periods": reports, "model": train(db), "assistant": assistant.index()}
Path("public/data.json").write_text(json.dumps(output, ensure_ascii=False))
