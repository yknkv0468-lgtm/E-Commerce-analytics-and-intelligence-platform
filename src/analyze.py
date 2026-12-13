"""Refresh the dashboard. Run python -m src.analyze data/raw from this directory."""

import json
from pathlib import Path
import sys
import duckdb
import pandas as pd
from src.customer_model import segment
from src import assistant

root = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")
db = duckdb.connect()
for file in root.glob("*.csv"):
    name = file.stem.removeprefix("olist_").removesuffix("_dataset")
    db.read_csv(str(file)).create_view(name)
db.execute(Path("sql/prepare.sql").read_text())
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
queries = Path("sql/questions.sql").read_text().strip().rstrip(";").split(";")


def category_overview(report):
    result = {}
    for category, month, region, sales, orders, dated, delayed, on, late in db.sql(
        Path("sql/category_overview.sql").read_text()
    ).fetchall():
        group = result.setdefault(category, {"months": {}, "states": []})
        values = {"sales": float(sales), "orders": orders}
        if month:
            group["months"][month] = values
        elif region:
            group["states"].append({"region": region, **values})
        else:
            group["summary"] = [
                {
                    **values,
                    "aov": float(sales / orders),
                    "dated": dated,
                    "delayed": delayed,
                }
            ]
            group["service"] = [{"rating": on}, {"rating": late}]
    for row in report["categories"]:
        group = result[row["category"]]
        assert group["summary"][0]["sales"] == row["sales"]
        months = group["months"]
        assert (
            sum(m["orders"] for m in months.values()) == group["summary"][0]["orders"]
        )
        group["months"] = [
            {"month": m["month"], **months.get(m["month"], {"orders": 0, "sales": 0})}
            for m in report["months"]
        ]
    return result


category_reports = {}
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
    category_reports[label] = category_overview(report)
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

output = {"periods": reports, "assistant": assistant.index()}
Path("public/data.json").write_text(json.dumps(output, ensure_ascii=False))
Path("public/categories.json").write_text(
    json.dumps(category_reports, separators=(",", ":"), ensure_ascii=False)
)
