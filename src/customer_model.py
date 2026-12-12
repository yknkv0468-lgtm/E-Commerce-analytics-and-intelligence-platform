"""Point-in-time customer segmentation experiments. Run from the repository root."""

from datetime import date, timedelta
from pathlib import Path
import json
import duckdb
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler, RobustScaler
from sklearn.metrics import (
    silhouette_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    adjusted_rand_score,
)
from sklearn.decomposition import PCA

DEV = date(2018, 2, 28)
TEST = date(2018, 5, 31)
RFM = ["recency", "frequency", "monetary"]
SETS = {
    "RFM": RFM,
    "Basket": RFM + ["basket", "installments"],
    "Experience": RFM
    + ["basket", "installments", "freight_ratio", "rating", "delivery_days"],
}


def segment(db, end):
    """Fit the legacy log-RFM benchmark for one dashboard period."""
    buyers = db.execute(
        """
        SELECT buyer, CAST(? AS DATE) - MAX(purchased) AS recency,
               COUNT(*) AS frequency, SUM(goods) AS monetary
        FROM selected GROUP BY buyer ORDER BY buyer
    """,
        [end],
    ).df()
    inputs = buyers[["recency", "frequency", "monetary"]]
    # Compress large values, then put days, orders and reais on the same scale.
    x = StandardScaler().fit_transform(np.log1p(inputs))
    model = KMeans(n_clusters=4, n_init=15, random_state=42)
    buyers["group"] = model.fit_predict(x)
    groups = buyers.groupby("group").agg(
        buyers=("buyer", "size"),
        days=("recency", "mean"),
        orders=("frequency", "mean"),
        spend=("monetary", "mean"),
        sales=("monetary", "sum"),
        repeat=("frequency", lambda s: (s > 1).sum()),
    )
    # Cluster IDs have no natural order. Name them from the observed means.
    repeat = groups.orders.idxmax()
    singles = groups.drop(repeat)
    assert (
        groups.loc[repeat, "repeat"] == groups.loc[repeat, "buyers"]
        and singles["repeat"].sum() == 0
    )
    recent = singles.days.idxmin()
    high, low = singles.drop(recent).spend.sort_values(ascending=False).index
    groups = groups.loc[[high, recent, low, repeat]].copy()
    groups.insert(
        0,
        "name",
        [
            "Higher-spend singles",
            "Recent singles",
            "Lower-spend singles",
            "Repeat buyers",
        ],
    )
    score = silhouette_score(x, model.labels_, sample_size=1500, random_state=42)
    return {
        "end": end,
        "silhouette": round(float(score), 3),
        "groups": groups.round(2).to_dict(orient="records"),
    }


def connect():
    db = duckdb.connect()
    for f in sorted(Path("data/raw").glob("*.csv")):
        db.read_csv(str(f)).create_view(
            f.stem.removeprefix("olist_").removesuffix("_dataset")
        )
    db.execute(Path("sql/prepare.sql").read_text())
    return db


def snapshot(db, day):
    x = (
        db.execute(Path("sql/customer.sql").read_text(), {"asof": day})
        .df()
        .set_index("buyer")
        .astype(float)
    )
    assert x.index.is_unique and x.shape[1] == 15 and x.recency.min() >= 0
    return x


def future(db, day, index):
    y = (
        db.execute(
            "SELECT buyer,sum(goods)::DOUBLE revenue FROM sales WHERE purchased>? AND purchased<=? GROUP BY buyer",
            [day, day + timedelta(days=90)],
        )
        .df()
        .set_index("buyer")
    )
    y["returned"] = 1
    return y.reindex(index).fillna(0)


def transform(df, features, method):
    raw = df[SETS[features]]
    med = raw.median()
    t = raw.fillna(med)
    if method.startswith("log"):
        t = np.log1p(t)
    scaler = RobustScaler() if "robust" in method else StandardScaler()
    return scaler.fit_transform(t), scaler, med


def fit(x, family, k, setting, seed=42):
    if family == "KMeans":
        return KMeans(n_clusters=k, n_init=int(setting), random_state=seed).fit(x)
    if family == "GMM":
        return GaussianMixture(
            k, covariance_type=setting, reg_covar=1e-4, random_state=seed, n_init=2
        ).fit(x)
    return AgglomerativeClustering(n_clusters=k, linkage=setting).fit(x)


def search(frame):
    sample = frame.sample(3000, random_state=42)
    results = []
    for features in SETS:
        for method in ("standard", "robust", "log-standard", "log-robust"):
            x, _, _ = transform(sample, features, method)
            for family, settings in [
                ("KMeans", ["5", "15"]),
                ("GMM", ["diag", "full"]),
                ("Hierarchical", ["ward", "average"]),
            ]:
                for setting in settings:
                    for k in range(2, 11):
                        model = fit(x, family, k, setting)
                        labels = model.predict(x) if family == "GMM" else model.labels_
                        size = np.bincount(labels, minlength=k)
                        if len(np.unique(labels[:900])) < 2:
                            continue
                        row = dict(
                            features=features,
                            scale=method,
                            family=family,
                            setting=setting,
                            k=k,
                            smallest=size.min() / len(x),
                            largest=size.max() / len(x),
                            silhouette=silhouette_score(x[:900], labels[:900]),
                            db=davies_bouldin_score(x, labels),
                            ch=calinski_harabasz_score(x, labels),
                        )
                        if family == "GMM":
                            row.update(
                                bic=model.bic(x),
                                aic=model.aic(x),
                                converged=model.converged_,
                            )
                        results.append(row)
    return pd.DataFrame(results)


def refit(data, probe, spec, seed):
    x, scaler, med = transform(data, spec.features, spec.scale)
    q = probe[SETS[spec.features]].fillna(med)
    z = scaler.transform(np.log1p(q) if spec.scale.startswith("log") else q)
    model = fit(x, spec.family, int(spec.k), spec.setting, seed)
    if spec.family == "Hierarchical":
        means = np.array([x[model.labels_ == j].mean(0) for j in range(spec.k)])
        return ((z[:, None, :] - means) ** 2).sum(2).argmin(1)
    return model.predict(z)


def stability(frame, scores):
    # Comparable, nontrivial campaign sizes. Keep a finalist per family and feature set.
    valid = scores.query("3<=k<=6 and smallest>=0.02 and largest<=0.75").copy()
    valid = valid[valid.converged.ne(False)]
    valid["rank"] = (
        sum(
            valid[col].rank(ascending=(col == "db"), pct=True)
            for col in ("db", "silhouette", "ch")
        )
        / 3
    )
    best = valid.sort_values("rank").drop_duplicates(["features", "family"]).copy()
    train = frame.sample(3000, random_state=42)
    probe = frame.drop(train.index).sample(1500, random_state=7)
    rows = []
    for s in best.itertuples():
        base = refit(train, probe, s, 42)
        ari = [
            adjusted_rand_score(
                base,
                refit(
                    train.sample(frac=1, replace=True, random_state=i),
                    probe,
                    s,
                    100 + i,
                ),
            )
            for i in range(10)
        ]
        rows.append([np.mean(ari), np.std(ari), min(ari)])
    best[["ari", "sd", "min_ari"]] = rows
    return best.sort_values("rank")


def summarize(frame, labels, outcomes):
    a = frame.assign(cluster=labels).join(outcomes)
    g = a.groupby("cluster")
    table = g[frame.columns.tolist()].mean()
    table["buyers"] = g.size()
    table["sales"] = g.monetary.sum()
    table["returns"] = g.returned.sum().astype(int)
    table["return_rate"] = g.returned.mean()
    table["revenue90"] = g.revenue.mean()
    # Wilson 95% intervals for the observed share with a future purchase.
    p, n = table.return_rate, table.buyers
    w = 1.96**2 / n
    half = 1.96 * np.sqrt((p * (1 - p) + w / 4) / n)
    table["low"] = (p + w / 2 - half) / (1 + w)
    table["high"] = (p + w / 2 + half) / (1 + w)
    assert table.buyers.sum() == len(frame) and np.isclose(
        table.sales.sum(), frame.monetary.sum()
    )
    return table


NAMES = ["Recent buyers", "Older purchases", "High spenders", "Repeat buyers"]
ACTIONS = [
    "Test a follow-up with complementary products.",
    "Test a small reactivation offer against a no-contact group.",
    "Test premium aftercare before offering a discount.",
    "Test a replenishment reminder against a holdout group.",
]


def build(db, dev, finalists):
    spec = finalists.iloc[0]
    assert (spec.family, spec.features, spec.scale, spec.k) == (
        "KMeans",
        "RFM",
        "standard",
        4,
    ), "Review the new winner before publishing"
    frame = snapshot(db, TEST)
    x, scale, _ = transform(frame, spec.features, spec.scale)
    model = fit(x, spec.family, 4, spec.setting)
    centers = scale.inverse_transform(model.cluster_centers_)
    high = int(centers[:, 2].argmax())
    repeat = int(centers[:, 1].argmax())
    rest = sorted({0, 1, 2, 3} - {high, repeat}, key=lambda i: centers[i, 0])
    order = rest + [high, repeat]
    assert len(order) == 4 and min(np.bincount(model.labels_)) >= 0.02 * len(x)
    labels = np.argsort(order)[model.labels_]
    # Temporal agreement on exactly the same profiles isolates model drift.
    old = refit(dev, dev, spec, 42)
    transferred = model.predict(scale.transform(dev[RFM]))
    drift = adjusted_rand_score(old, transferred)
    outcomes = future(db, TEST, frame.index)
    groups = summarize(frame, labels, outcomes)
    groups["name"] = NAMES
    groups["action"] = ACTIONS
    pca = PCA(2).fit(x)
    ids = np.random.default_rng(42).choice(len(x), 1400, replace=False)
    sample = np.column_stack((pca.transform(x[ids]), labels[ids])).round(4)
    report = dict(
        groups=groups.to_dict("records"),
        size=len(x),
        rate=outcomes.returned.mean(),
        avgRevenue=outcomes.revenue.mean(),
        mean=scale.mean_.tolist(),
        scale=scale.scale_.tolist(),
        centers=model.cluster_centers_[order].tolist(),
        points=sample.tolist(),
        axes=pca.components_.tolist(),
        offset=pca.mean_.tolist(),
        variance=pca.explained_variance_ratio_.tolist(),
        maxDays=int(frame.recency.max()),
        maxOrders=int(frame.frequency.max()),
        maxSpend=float(frame.monetary.max()),
        ari=float(spec.ari),
        temporal=drift,
        silhouette=silhouette_score(x, labels, sample_size=2000, random_state=42),
        finalists=finalists[
            ["family", "features", "scale", "k", "silhouette", "ari"]
        ].to_dict("records"),
    )
    assert all(
        predict(row, report)[0] == label
        for row, label in zip(frame[RFM].to_numpy(), labels)
    )
    return report, frame, labels, outcomes


def predict(values, report):
    z = (np.asarray(values) - report["mean"]) / report["scale"]
    parts = (np.array(report["centers"]) - z) ** 2
    first, second = parts.sum(axis=1).argsort(kind="stable")[:2]
    return int(first), int(second), parts[second] - parts[first]


def save(report):
    Path("public/customers.json").write_text(
        json.dumps(report, separators=(",", ":"), allow_nan=False)
    )


if __name__ == "__main__":
    db = connect()
    dev = snapshot(db, DEV)
    scores = search(dev)
    scores.to_csv("artifacts/customer_search.csv", index=False)
    selected = stability(dev, scores)
    report, *_ = build(db, dev, selected)
    save(report)
