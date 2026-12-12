"""Compare on expanding time windows, tune the winner and export the selected estimator."""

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


from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import accuracy_score
from sklearn.model_selection import ParameterGrid


def split(frame):
    # Leave December for the notebook calibration experiment.
    fit = frame[(frame.approved < "2017-12-01") & (frame.arrived < "2018-01-01")]
    cal = frame[
        (frame.approved >= "2017-12-01")
        & (frame.approved < "2018-01-01")
        & (frame.arrived < "2018-05-01")
    ]
    tune = frame[
        (frame.approved >= "2018-01-01")
        & (frame.approved < "2018-04-01")
        & (frame.arrived < "2018-05-01")
    ]
    test = frame[frame.approved >= "2018-05-01"]
    return fit, cal, tune, test


def folds(fit):
    for start in pd.date_range("2017-08-01", "2017-11-01", freq="MS"):
        # Let labels mature for a month. No future outcome enters the fitting rows.
        past = fit[
            (fit.approved < start - pd.DateOffset(months=1)) & (fit.arrived < start)
        ]
        future = fit[
            (fit.approved >= start) & (fit.approved < start + pd.DateOffset(months=1))
        ]
        x = features(past)
        yield (
            start.month,
            x,
            past.late,
            features(future).reindex(columns=x.columns, fill_value=0),
            future.late,
        )


def estimator(name, balanced, y, **params):
    weight = "balanced" if balanced else None
    if name == "Logistic":
        return LogisticRegression(max_iter=1500, class_weight=weight, **params)
    if name == "Forest":
        options = dict(n_estimators=80, max_depth=8, min_samples_leaf=15)
        return RandomForestClassifier(
            random_state=42, n_jobs=2, class_weight=weight, **(options | params)
        )
    from xgboost import XGBClassifier

    ratio = (y == 0).sum() / (y == 1).sum() if balanced else 1
    options = dict(n_estimators=80, max_depth=4, learning_rate=0.08)
    return XGBClassifier(
        tree_method="hist",
        random_state=42,
        n_jobs=2,
        scale_pos_weight=ratio,
        **(options | params),
    )


def compare(cv, name, balanced, **params):
    records = []
    for month, x, y, xv, yv in cv:
        clf = estimator(name, balanced, y, **params).fit(x, y)
        p = clf.predict_proba(xv)[:, 1]
        records.append(
            dict(
                month=month,
                ap=average_precision_score(yv, p),
                auc=roc_auc_score(yv, p),
                accuracy=accuracy_score(yv, p >= 0.5),
            )
        )
    scores = pd.DataFrame(records)
    return dict(
        name=name,
        balanced=balanced,
        **params,
        **scores[["ap", "auc", "accuracy"]].mean().to_dict(),
        **{f"AP_{k}": v for k, v in zip(scores.month, scores.ap)},
    )


def benchmark(cv):
    results = [
        compare(cv, n, b)
        for n in ["Logistic", "Forest", "XGBoost"]
        for b in [False, True]
    ]
    return pd.DataFrame(results).sort_values("ap", ascending=False, ignore_index=True)


def tune_winner(cv, name):
    grids = {
        "Logistic": dict(C=[0.001, 0.01, 0.1, 1.0, 10.0, 100.0]),
        "Forest": dict(max_depth=[5, 8, 12], min_samples_leaf=[5, 15]),
        "XGBoost": dict(max_depth=[2, 4, 6], learning_rate=[0.04, 0.08]),
    }
    grid = ParameterGrid(dict(**grids[name], balanced=[False, True]))
    results = [compare(cv, name, **params) for params in grid]
    return pd.DataFrame(results).sort_values("ap", ascending=False, ignore_index=True)


def choose_cutoff(y, scores, min_recall=0.30):
    # Evaluate each distinct cutoff, including all orders tied at that score.
    order = np.argsort(-scores)
    sorted_scores = scores[order]
    labels = np.asarray(y)[order]
    ends = np.r_[sorted_scores[:-1] != sorted_scores[1:], True]
    tp = labels.cumsum()[ends]
    fp = (1 - labels).cumsum()[ends]
    fn = labels.sum() - tp
    table = pd.DataFrame(
        dict(
            cutoff=sorted_scores[ends],
            accuracy=1 - (fp + fn) / len(y),
            recall=tp / labels.sum(),
            precision=tp / (tp + fp),
            f1=2 * tp / (2 * tp + fp + fn),
        )
    )
    valid = table[table.recall >= min_recall]
    return valid.loc[valid.accuracy.idxmax(), "cutoff"], table


def evaluate(y, p, threshold):
    tn, fp, fn, tp = confusion_matrix(y, p >= threshold, labels=[0, 1]).ravel().tolist()
    return dict(
        accuracy=(tp + tn) / len(y),
        tn=tn,
        fp=fp,
        fn=fn,
        tp=tp,
        precision=tp / max(tp + fp, 1),
        recall=tp / max(tp + fn, 1),
        f1=2 * tp / max(2 * tp + fp + fn, 1),
    )


def train(db):
    fit, _, tune, test = split(orders(db))
    x = features(fit)
    xv, xt = [
        features(r).reindex(columns=x.columns, fill_value=0) for r in [tune, test]
    ]
    # Frozen winner from notebook 03. Refit without repeating the search on each refresh.
    clf = estimator("Logistic", False, fit.late, C=1.0).fit(x, fit.late)
    threshold = choose_cutoff(tune.late, clf.predict_proba(xv)[:, 1])[0]
    p = clf.predict_proba(xt)[:, 1]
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
        train=len(fit),
        tune=len(tune),
        test=len(test),
        rawThreshold=threshold,
        auc=roc_auc_score(test.late, p),
        ap=average_precision_score(test.late, p),
        baseline=test.late.mean(),
        late=int(test.late.sum()),
        rawBrier=brier_score_loss(test.late, p),
        rawMean=p.mean(),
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


def explain(model, values):
    """Exact grouped interventional SHAP in probability units for this background."""
    from math import comb

    # A bit selects the input order's feature. Other features come from one reference row.
    masks = np.arange(32)[:, None] & (1 << np.arange(5))
    mixed = np.where(masks[:, None, :], values, np.asarray(model["background"]))
    logits = model["intercept"] + mixed.sum(axis=2)
    v = expit(logits).mean(axis=1)
    phi = np.zeros(5)
    for i in range(5):
        for subset in range(32):
            if not subset & (1 << i):
                gain = v[subset | (1 << i)] - v[subset]
                phi[i] += gain / (5 * comb(4, subset.bit_count()))
    assert np.isclose(v[0] + phi.sum(), v[-1])
    return v[0], phi, v[-1]
