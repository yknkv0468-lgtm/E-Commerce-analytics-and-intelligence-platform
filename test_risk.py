"""Run python test_risk.py to compare the native and browser exports."""

from itertools import permutations
import json
from pathlib import Path
import numpy as np
from export_web import NODE
from delivery_inference import engineer, load_delivery_bundle, predict_delivery_risk


def test_risk():
    bundle = load_delivery_bundle()
    m = json.loads(Path("public/risk.json").read_text())
    for key in bundle["cfg"]:
        assert m[key] == bundle["cfg"][key], (
            f"Run python export_web.py to refresh {key}"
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
        example | dict(region="AM", category="unknown", volume=None, km=None, days=50),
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
            assert sum(outcomes[k] for k in ["tp", "tn", "fp", "fn"]) == m["test_size"]


if __name__ == "__main__":
    test_risk()
    print("Browser export, grouped SHAP and review rules passed.")
