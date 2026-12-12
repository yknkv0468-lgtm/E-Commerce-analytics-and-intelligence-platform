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
