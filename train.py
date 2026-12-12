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


from pathlib import Path


def orders(db):
    return db.sql(Path(__file__).with_name("delivery.sql").read_text()).df()


def features(rows):
    data = rows[
        [
            "origin",
            "region",
            "category",
            "days",
            "kg",
            "ratio",
            "km",
            "same_state",
            "volume",
            "goods",
            "purchase_month",
            "weekday",
            "items",
            "seller_rate",
            "route_rate",
        ]
    ].copy()
    data["km"] = data.km.fillna(500)
    data["volume"] = data.volume.fillna(5000)
    for col in ["kg", "ratio", "km", "volume", "goods", "items"]:
        data[col] = np.log1p(data[col])
    data.days = data.days / 10
    data.same_state = data.same_state.astype(float)
    data.seller_rate *= 10
    data.route_rate *= 10
    return pd.get_dummies(
        data,
        columns=["origin", "region", "category", "purchase_month", "weekday"],
        dtype=float,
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


def review_cutoff(y, scores, dates):
    """Maximize pooled precision subject to monthly validation recall >= 50%."""
    previous, table = choose_cutoff(y, scores)
    table["f2"] = (
        5 * table.precision * table.recall / (4 * table.precision + table.recall)
    )
    columns = []
    for month in sorted(dates.dt.to_period("M").unique()):
        late_scores = np.sort(scores[(dates.dt.to_period("M") == month) & (y == 1)])
        if not len(late_scores):
            raise ValueError("Monthly recall requires at least one late delivery")
        col = str(month)
        columns.append(col)
        table[col] = (len(late_scores) - late_scores.searchsorted(table.cutoff)) / len(
            late_scores
        )
    feasible = table[table[columns].min(axis=1) >= 0.50]
    selected = feasible.loc[feasible.precision.idxmax(), "cutoff"]
    # Illustrative loss per order, in reais.
    flagged = np.searchsorted(-np.sort(scores)[::-1], -table.cutoff, side="right")
    caught = np.rint(table.recall * y.sum())
    table["loss"] = (50 * (y.sum() - caught) + 5 * (flagged - caught)) / len(y)
    cuts = {
        "Default": 0.5,
        "Previous": previous,
        "Max F1": table.loc[table.f1.idxmax(), "cutoff"],
        "Max F2": table.loc[table.f2.idxmax(), "cutoff"],
        "Example cost": table.loc[table.loss.idxmin(), "cutoff"],
        "Monthly recall": selected,
    }
    return cuts, table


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
    clf = estimator("Logistic", False, fit.late, C=0.1).fit(x, fit.late)
    threshold = review_cutoff(tune.late, clf.predict_proba(xv)[:, 1], tune.approved)[0][
        "Monthly recall"
    ]
    p = clf.predict_proba(xt)[:, 1]
    w = dict(zip(x.columns, clf.coef_[0]))
    intercept = clf.intercept_[0]
    # Store only the five score components per sampled order, without IDs.
    background = [
        row_parts(w, r) for r in fit.sample(128, random_state=42).itertuples()
    ]
    check = np.array([sum(row_parts(w, r)) for r in test.itertuples()])
    np.testing.assert_allclose(expit(check + intercept), p, atol=1e-10)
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


GROUPS = ["Route", "Timing", "Basket", "Value and freight", "Delivery history"]


def parts(
    w,
    origin,
    region,
    days,
    kg,
    ratio,
    km,
    volume,
    goods,
    category,
    purchase_month,
    weekday,
    items,
    seller_rate,
    route_rate,
):
    return [
        w.get("origin_" + origin, 0)
        + w.get("region_" + region, 0)
        + w["same_state"] * (origin == region)
        + w["km"] * np.log1p(km if pd.notna(km) else 500),
        w["days"] * days / 10
        + w.get(f"purchase_month_{purchase_month}", 0)
        + w.get(f"weekday_{weekday}", 0),
        w["kg"] * np.log1p(kg)
        + w["volume"] * np.log1p(volume if pd.notna(volume) else 5000)
        + w["items"] * np.log1p(items)
        + w.get("category_" + category, 0),
        w["ratio"] * np.log1p(ratio) + w["goods"] * np.log1p(goods),
        10 * (w["seller_rate"] * seller_rate + w["route_rate"] * route_rate),
    ]


def row_parts(w, r):
    return parts(
        w,
        r.origin,
        r.region,
        r.days,
        r.kg,
        r.ratio,
        r.km,
        r.volume,
        r.goods,
        r.category,
        r.purchase_month,
        r.weekday,
        r.items,
        r.seller_rate,
        r.route_rate,
    )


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
