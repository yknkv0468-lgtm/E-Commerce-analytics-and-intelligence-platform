"""Export sklearn's fitted one-hot encoder and forest for browser inference."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
from src.delivery_inference import load_delivery_bundle

NODE = np.dtype([("feature", "<i4"), ("right", "<i4"), ("value", "<f8")])


def export():
    bundle = load_delivery_bundle()
    m = bundle["cfg"]
    if m["winner_family"] != "RandomForest":
        raise ValueError("This browser exporter requires a fitted Random Forest.")
    prep, forest = bundle["model"]["prep"], bundle["model"]["clf"]
    encoder = prep.named_transformers_["cat"]
    # Fit no new levels. Record the exact one-hot index, including pooled rare categories.
    cats = m["cat_cols"]
    blank = dict.fromkeys(cats, "__unknown__")
    pairs = [(k, x) for k, xs in zip(cats, encoder.categories_) for x in xs]
    encoded = encoder.transform(pd.DataFrame([blank | {k: x} for k, x in pairs]))
    assert np.all(encoded.getnnz(axis=1) == 1)
    m["levels"] = {k: {} for k in cats}
    for (k, x), idx in zip(pairs, encoded.indices):
        m["levels"][k][x] = int(idx)
    start = encoded.shape[1]
    m["width"] = int(forest.n_features_in_)
    assert m["width"] == start + len(m["num_cols"])
    groups = {k: i for i, cols in enumerate(m["feature_groups"].values()) for k in cols}
    m["group_index"] = [-1] * start + [groups[k] for k in m["num_cols"]]
    for k, levels in m["levels"].items():
        for idx in levels.values():
            m["group_index"][idx] = groups[k]
    assert -1 not in m["group_index"]
    m["background"] = prep.transform(bundle["bg"]).toarray().astype(np.float32).tolist()
    roots = []
    offset = 0
    with Path("public/forest.bin").open("wb") as out:
        for estimator in forest.estimators_:
            tree = estimator.tree_
            nodes = np.empty(tree.node_count, dtype=NODE)
            branch = tree.children_left >= 0
            # Nodes in depth-first order. Left branch is always the next node.
            assert np.all(tree.children_left[branch] == np.flatnonzero(branch) + 1)
            nodes["feature"] = tree.feature
            nodes["right"] = tree.children_right + offset
            nodes["value"] = np.where(
                branch,
                tree.threshold,
                tree.value[:, 0, 1] / tree.value.sum(axis=2)[:, 0],
            )
            nodes.tofile(out)
            roots.append(offset)
            offset += tree.node_count
    m.update(roots=roots, node_count=offset)
    Path("public/risk.json").write_text(
        json.dumps(m, separators=(",", ":"), allow_nan=False)
    )


if __name__ == "__main__":
    export()
