"""One logistic regression. Fit on earlier known deliveries, evaluate on later approvals."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    precision_recall_curve,
    brier_score_loss,
    confusion_matrix,
)
from scipy.special import expit


def orders(db):
    return db.sql("""
        SELECT approved, arrived, late, origin, region, promised-approved AS days,
               grams/1000 AS kg, freight/goods AS ratio
        FROM sales WHERE origins=1 AND approved IS NOT NULL AND late IS NOT NULL
          AND grams IS NOT NULL AND goods>0 AND promised>=approved
        ORDER BY approved,order_id
    """).df()


def features(rows):
    return pd.get_dummies(
        rows[["days", "kg", "ratio", "origin", "region"]], dtype=float
    )


def split(frame):
    # Simulate building on May 1. Reserve April for observing March deliveries.
    known = frame[(frame.approved < "2018-04-01") & (frame.arrived < "2018-05-01")]
    fit = known[known.approved < "2017-11-01"]
    cal = known[known.approved.between("2017-11-01", "2017-12-31")]
    tune = known[known.approved >= "2018-01-01"]
    test = frame[frame.approved >= "2018-05-01"]
    return fit, cal, tune, test


def optimize(y, p):
    precision, recall, thresholds = precision_recall_curve(y, p)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-15)
    return thresholds[np.argmax(f1[:-1])], thresholds, f1[:-1]


def evaluate(y, p, threshold):
    tn, fp, fn, tp = confusion_matrix(y, p >= threshold, labels=[0, 1]).ravel().tolist()
    return dict(
        tn=tn,
        fp=fp,
        fn=fn,
        tp=tp,
        precision=tp / max(tp + fp, 1),
        recall=tp / max(tp + fn, 1),
        f1=2 * tp / max(2 * tp + fp + fn, 1),
    )


def train(db):
    fit, cal, tune, test = split(orders(db))
    x = features(fit)
    xc, xv, xt = [
        features(r).reindex(columns=x.columns, fill_value=0) for r in [cal, tune, test]
    ]
    clf = LogisticRegression(max_iter=1500).fit(x, fit.late)
    # Platt scaling fits a second sigmoid on held-out raw log odds.
    scaler = LogisticRegression(C=1e6).fit(clf.decision_function(xc)[:, None], cal.late)
    slope, offset = scaler.coef_[0, 0], scaler.intercept_[0]
    assert slope > 0

    def calibrated(rows):
        return expit(offset + slope * clf.decision_function(rows))

    threshold, _, _ = optimize(tune.late, calibrated(xv))
    raw = clf.predict_proba(xt)[:, 1]
    p = calibrated(xt)
    w = dict(zip(x.columns, clf.coef_[0]))
    intercept = clf.intercept_[0]
    # Store only the five score components per sampled order, without IDs.
    background = [
        parts(w, r.origin, r.region, r.days, r.kg, r.ratio)
        for r in fit.sample(128, random_state=42).itertuples()
    ]
    return dict(
        weights=w,
        intercept=intercept,
        slope=slope,
        offset=offset,
        train=len(fit),
        cal=len(cal),
        tune=len(tune),
        test=len(test),
        threshold=threshold,
        rawThreshold=optimize(tune.late, clf.predict_proba(xv)[:,1])[0],
        auc=roc_auc_score(test.late, p),
        ap=average_precision_score(test.late, p),
        baseline=test.late.mean(),
        late=int(test.late.sum()),
        rawBrier=brier_score_loss(test.late, raw),
        brier=brier_score_loss(test.late, p),
        rawMean=raw.mean(),
        mean=p.mean(),
        metrics=evaluate(test.late, p, threshold),
        background=background,
    )


def parts(w, origin, region, days, kg, ratio):
    return [
        w["origin_" + origin],
        w["region_" + region],
        w["days"] * days,
        w["kg"] * kg,
        w["ratio"] * ratio,
    ]


def explain(model, values, calibrated=True):
    """Exact grouped interventional SHAP in probability units for this background."""
    from math import comb

    # A bit selects the input order's feature. Other features come from one reference row.
    masks = np.arange(32)[:, None] & (1 << np.arange(5))
    mixed = np.where(masks[:, None, :], values, np.asarray(model["background"]))
    logits = model["intercept"] + mixed.sum(axis=2)
    if calibrated:
        logits = model["offset"] + model["slope"] * logits
    v = expit(logits).mean(axis=1)
    phi = np.zeros(5)
    for i in range(5):
        for subset in range(32):
            if not subset & (1 << i):
                gain = v[subset | (1 << i)] - v[subset]
                phi[i] += gain / (5 * comb(4, subset.bit_count()))
    assert np.isclose(v[0] + phi.sum(), v[-1])
    return v[0], phi, v[-1]
