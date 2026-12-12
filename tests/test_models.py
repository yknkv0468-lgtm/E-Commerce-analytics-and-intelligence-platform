"""Run from the repository root with python -m unittest discover -s tests."""

import json
from itertools import permutations
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
from src.customer_model import connect, DEV, TEST, snapshot, stability, build, predict
from src.export_web import NODE
from src.delivery_inference import engineer, load_delivery_bundle, predict_delivery_risk


class ModelTests(unittest.TestCase):
    def test_risk(self):
        bundle = load_delivery_bundle()
        m = json.loads(Path("public/risk.json").read_text())
        for key in bundle["cfg"]:
            assert m[key] == bundle["cfg"][key], (
                f"Run python -m src.export_web to refresh {key}"
            )
        example = dict(
            origin="SP",
            region="RJ",
            category="health_beauty",
            days=14,
            kg=2.0,
            goods=150.0,
            freight=23.0,
            km=360.0,
            volume=5000.0,
            items=1,
            purchase_month=5,
            weekday=1,
        )
        for order in [
            example,
            example
            | dict(
                region="SP",
                seller_id=next(iter(m["lookups"]["sellers"])),
                days=5,
                items=3,
                weekday=7,
            ),
            example
            | dict(region="AM", category="unknown", volume=None, km=None, days=50),
        ]:
            row = engineer(order, m)
            # Reproduce the browser's one-hot indexing and forest traversal.
            values = np.zeros(m["width"], np.float32)
            for key, levels in m["levels"].items():
                if row[key] in levels:
                    values[levels[row[key]]] = 1
            values[-len(m["num_cols"]) :] = [row[k] for k in m["num_cols"]]
            nodes = np.fromfile("public/forest.bin", dtype=NODE)

            def predict(vector):
                total = 0
                for i in m["roots"]:
                    while nodes["feature"][i] >= 0:
                        i = (
                            i + 1
                            if vector[nodes["feature"][i]] <= nodes["value"][i]
                            else nodes["right"][i]
                        )
                    total += nodes["value"][i]
                return total / len(m["roots"])

            bg = np.array(m["background"], dtype=np.float32)
            np.testing.assert_allclose(
                [predict(ref) for ref in bg],
                bundle["model"]["clf"].predict_proba(bg)[:, 1],
                atol=1e-12,
            )
            # Independently verify all 120 permutations of the five groups.
            groups = np.array(m["group_index"])
            mixed = np.vstack(
                [np.where(mask & (1 << groups), values, bg) for mask in range(32)]
            )
            scores = (
                bundle["model"]["clf"]
                .predict_proba(mixed)[:, 1]
                .reshape(32, -1)
                .mean(axis=1)
            )
            result = predict_delivery_risk(order, bundle)
            gains = np.zeros(5)
            for sequence in permutations(range(5)):
                mask = 0
                for i in sequence:
                    gains[i] += scores[mask | (1 << i)] - scores[mask]
                    mask |= 1 << i
            np.testing.assert_allclose(
                list(result["contributions"].values()), gains / 120, atol=1e-12
            )
            np.testing.assert_allclose(
                result["raw_probability"], predict(values), atol=1e-12
            )
            for key in ("top10", "top15", "top20", "cost"):
                r = predict_delivery_risk(order, bundle, policy=key, explain=False)
                assert r["flag"] == (
                    r["adjusted_probability" if key == "cost" else "raw_probability"]
                    >= r["threshold"]
                )
                outcomes = m["review"][key]
                assert (
                    sum(outcomes[k] for k in ["tp", "tn", "fp", "fn"]) == m["test_size"]
                )

    def test_customers(self):
        db = connect()
        scores = pd.read_csv("artifacts/customer_search.csv", dtype={"setting": str})
        dev = snapshot(db, DEV)
        finalists = stability(dev, scores)
        report, frame, labels, y = build(db, dev, finalists)
        published = json.loads(Path("public/customers.json").read_text())
        np.testing.assert_allclose(published["centers"], report["centers"], atol=1e-9)
        assert [
            predict(row, published)[0]
            for row in frame[["recency", "frequency", "monetary"]].to_numpy()
        ] == labels.tolist()
        assert len(frame) == 73046 and y.returned.sum() == 395
        for actual, expected in zip(report["groups"], published["groups"]):
            assert actual["name"] == expected["name"]
            for k, v in actual.items():
                if not isinstance(v, str):
                    np.testing.assert_allclose(v, expected[k])
        # Withhold every post-snapshot review and purchase. Input features must be identical.
        db.execute(
            "CREATE TEMP TABLE early_reviews AS SELECT * FROM order_reviews WHERE review_answer_timestamp::DATE<='2018-05-31'"
        )
        db.execute(
            "CREATE OR REPLACE VIEW order_reviews AS SELECT * FROM early_reviews"
        )
        db.execute(
            "DELETE FROM sales WHERE purchased>'2018-05-31' OR arrived>'2018-05-31'"
        )

        pd.testing.assert_frame_equal(frame, snapshot(db, TEST))
        print("Snapshot, all assignments, future outcomes and cutoff checks passed.")
