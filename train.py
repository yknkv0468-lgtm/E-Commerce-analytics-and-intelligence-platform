"""One logistic regression. Fit on earlier known deliveries, evaluate on later approvals."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score


def train(db):
    frame = db.sql("""
        SELECT approved, arrived, late, origin, region, promised-approved AS days,
               grams/1000 AS kg, freight/goods AS ratio
        FROM sales WHERE origins=1 AND approved IS NOT NULL AND late IS NOT NULL
          AND grams IS NOT NULL AND goods>0 AND promised>=approved
        ORDER BY approved,order_id
    """).df()
    cutoff = "2018-05-01"
    earlier = frame[(frame.approved < cutoff) & (frame.arrived < cutoff)]
    later = frame[frame.approved >= cutoff]

    def features(rows):
        return pd.get_dummies(
            rows[["days", "kg", "ratio", "origin", "region"]], dtype=float
        )

    x = features(earlier)
    xt = features(later).reindex(columns=x.columns, fill_value=0)
    clf = LogisticRegression(max_iter=1500).fit(x, earlier.late)
    prob = clf.predict_proba(xt)[:, 1]
    # The browser needs just the intercept and weights, with no online Python server.
    weights = dict(zip(x.columns, clf.coef_[0]))
    assert np.allclose(prob, 1 / (1 + np.exp(-(xt @ clf.coef_[0] + clf.intercept_[0]))))
    return dict(
        weights=weights,
        intercept=clf.intercept_[0],
        train=len(x),
        test=len(xt),
        auc=roc_auc_score(later.late, prob),
        ap=average_precision_score(later.late, prob),
        baseline=later.late.mean(),
        late=int(later.late.sum()),
    )
