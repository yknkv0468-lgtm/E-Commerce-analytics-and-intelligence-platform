"""Inference for the trusted, locally trained v2 bundle."""

import json
from pathlib import Path
from math import comb
import numpy as np
import pandas as pd
from scipy.special import expit, logit


def load_delivery_bundle(directory="artifacts"):
    folder = Path(directory)
    cfg = json.loads((folder / "inference_config.json").read_text())
    file = folder / cfg["model_file"]
    family = cfg["winner_family"]
    if family == "XGBoost":
        from xgboost import XGBClassifier

        model = XGBClassifier(n_jobs=1)
        model.load_model(str(file))
    elif family == "LightGBM":
        from lightgbm import Booster

        model = Booster(model_file=str(file))
    elif family == "CatBoost":
        from catboost import CatBoostClassifier

        model = CatBoostClassifier().load_model(str(file))
    else:
        import joblib

        model = joblib.load(file)
    return dict(
        cfg=cfg, model=model, bg=pd.read_csv(folder / cfg["shap_background_file"])
    )


def engineer(order, cfg):
    look = cfg["lookups"]
    d = look["defaults"] | order
    pair = d["origin"] + "_" + d["region"]
    route = look["routes"].get(pair, {})
    seller = look["sellers"].get(d.get("seller_id"), {})
    d = look["defaults"] | route | seller | order
    if "approved" in d:
        date = pd.Timestamp(d["approved"])
        month, dow = date.month, date.dayofweek
    else:
        month, dow = d["purchase_month"], d["weekday"] - 1
    km = d.get("km", route.get("median_km"))
    volume = d.get("volume")
    d.update(km_missing=float(pd.isna(km)), volume_missing=float(pd.isna(volume)))
    if pd.isna(km):
        km = 500.0
    if pd.isna(volume):
        volume = 5000.0
    ratio = order["freight"] / d["goods"] if "freight" in order else d["ratio"]
    items = d.get("items", 1)
    d.update(
        route_pair=pair,
        same_state=float(d["origin"] == d["region"]),
        km=km,
        volume=volume,
        items=items,
        km_per_day=km / max(d["days"], 1),
        ratio=ratio,
        freight=ratio * d["goods"],
        density=d["kg"] / max(volume / 1000, 0.001),
        kg_per_item=d["kg"] / items,
        vol_per_item=volume / items,
        month_sin=np.sin(2 * np.pi * month / 12),
        month_cos=np.cos(2 * np.pi * month / 12),
        dow_sin=np.sin(2 * np.pi * dow / 7),
        dow_cos=np.cos(2 * np.pi * dow / 7),
        is_weekend=float(dow >= 5),
        promise_buffer_route=d["days"] - d["route_mean_days_60d"],
        promise_buffer_seller=d["days"] - d["seller_mean_days_60d"],
    )
    for col in cfg["num_cols"]:
        if col.startswith("log_"):
            d[col] = np.log1p(max(0, d[col[4:]]))
    return {k: d[k] for k in cfg["all_features"]}


def score(frame, bundle):
    cfg = bundle["cfg"]
    x = frame[cfg["all_features"]].copy()
    for k, levels in cfg["cat_categories"].items():
        x[k] = pd.Categorical(x[k], categories=levels)
    for col in cfg["num_cols"]:
        x[col] = x[col].astype(float)
    if cfg["winner_family"] == "LightGBM":
        return bundle["model"].predict(x)
    return bundle["model"].predict_proba(x)[:, 1]


def predict_batch(orders, bundle):
    if isinstance(orders, pd.DataFrame):
        orders = orders.to_dict("records")
    return score(pd.DataFrame([engineer(o, bundle["cfg"]) for o in orders]), bundle)


def group_contributions(row, bundle):
    groups = bundle["cfg"]["feature_groups"]
    bg = bundle["bg"]
    mixed = pd.concat([bg] * 32, ignore_index=True)
    masks = np.repeat(np.arange(32), len(bg))
    for i, cols in enumerate(groups.values()):
        for col in cols:
            mixed[col] = np.where(masks & (1 << i), row[col], mixed[col])
    v = score(mixed, bundle).astype(float).reshape(32, -1).mean(axis=1)
    phi = {
        key: sum(
            (v[s | (1 << i)] - v[s]) / (5 * comb(4, s.bit_count()))
            for s in range(32)
            if not s & (1 << i)
        )
        for i, key in enumerate(groups)
    }
    return v[0], phi


def predict_delivery_risk(order, bundle, explain=True, policy="top10"):
    cfg = bundle["cfg"]
    row = engineer(order, cfg)
    p = float(score(pd.DataFrame([row]), bundle)[0])
    rate = order.get("platform_late_30d", cfg["latest_platform_late_30d"])
    adj = float(
        expit(
            logit(np.clip(p, 1e-6, 1 - 1e-6))
            + logit(np.clip(rate, 1e-6, 1 - 1e-6))
            - logit(cfg["train_base_rate"])
        )
    )
    cut = cfg["thresholds"][
        "bayes_cost_cutoff" if policy == "cost" else policy + "_score_cutoff"
    ]
    result = dict(
        raw_probability=p,
        adjusted_probability=adj,
        threshold=cut,
        flag=(adj if policy == "cost" else p) >= cut,
    )
    if explain:
        base, phi = group_contributions(row, bundle)
        assert np.isclose(base + sum(phi.values()), p, atol=1e-6)
        result.update(reference=float(base), contributions=phi)
    return result
