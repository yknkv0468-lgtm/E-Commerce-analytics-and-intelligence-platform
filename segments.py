"""Cluster each period's buyers using only their purchases within that period."""

import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score


def segment(db, end):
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
