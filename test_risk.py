"""Run python test_risk.py to check the published model against all 120 feature orders."""

from itertools import permutations
from pathlib import Path
import json
import numpy as np
from scipy.special import expit
from train import explain, parts

m = json.loads(Path("public/data.json").read_text(encoding="utf-8"))["model"]
for order in [("SP", "RJ", 14, 2, 23 / 150), ("SP", "AM", 50, 2, 0.1)]:
    values = parts(
        m["weights"], *order, 360, 5000, 150, "health_beauty", 5, 1, 1, 0.05, 0.05
    )

    def predict(rows):
        z = m["intercept"] + rows.sum(axis=1)
        return expit(z).mean()

    # Independently average marginal gains over permutations, without subset weights.
    base, phi, score = explain(m, values)
    gains = np.zeros(5)
    for sequence in permutations(range(5)):
        rows = np.array(m["background"])
        previous = predict(rows)
        for i in sequence:
            rows[:, i] = values[i]
            current = predict(rows)
            gains[i] += current - previous
            previous = current
    np.testing.assert_allclose(phi, gains / 120, atol=1e-12)
    np.testing.assert_allclose(base + phi.sum(), predict(np.array([values])))
    threshold = m["rawThreshold"]
    assert (score >= threshold) == (order[1] == "RJ")
print("Passed both sides of the cutoff.")

# Check the monthly constraint against brute-force decisions, including tied scores.
import pandas as pd
from train import review_cutoff

dates = pd.Series(pd.date_range("2018-01-01", periods=3, freq="MS").repeat(5))
labels = pd.Series([1, 1, 0, 0, 0] * 3)
scores = np.array(
    [0.9, 0.6, 0.6, 0.2, 0.1, 0.7, 0.5, 0.8, 0.1, 0.2, 0.4, 0.3, 0.7, 0.3, 0.1]
)
cuts, sweep = review_cutoff(labels, scores, dates)
feasible = []
for row in sweep.itertuples():
    flags = scores >= row.cutoff
    recalls = pd.Series(flags)[labels == 1].groupby(dates).mean()
    if recalls.min() >= 0.5:
        feasible.append((labels[flags].mean(), row.cutoff))
    cost = 50 * labels[~flags].sum() + 5 * (1 - labels[flags]).sum()
    assert np.isclose(row.loss, cost / len(labels))
assert cuts["Monthly recall"] == max(feasible)[1]
print("Passed monthly recall, precision and cost checks.")
