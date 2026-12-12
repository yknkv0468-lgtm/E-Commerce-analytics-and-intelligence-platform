"""Verify the published May snapshot against raw orders and future purchases."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
from customer_model import connect, DEV, snapshot, stability, build, predict


def test_customers():
    db = connect()
    scores = pd.read_csv("artifacts/customer_search.csv", dtype={"setting": str})
    dev = snapshot(db, DEV)
    finalists = stability(dev, scores)
    report, frame, labels, y = build(db, dev, finalists)
    published = json.loads(Path("public/customers.json").read_text())
    np.testing.assert_allclose(published["centers"], report["centers"], atol=1e-9)
    assert [
        predict(row, published)[0]
        for row in frame[["recency", "frequency", "monetary"]].to_numpy()
    ] == labels.tolist()
    assert len(frame) == 73046 and y.returned.sum() == 395
    for actual, expected in zip(report["groups"], published["groups"]):
        assert actual["name"] == expected["name"]
        for k, v in actual.items():
            if not isinstance(v, str):
                np.testing.assert_allclose(v, expected[k])
    # Withhold every post-snapshot review and purchase. Input features must be identical.
    db.execute(
        "CREATE TEMP TABLE early_reviews AS SELECT * FROM order_reviews WHERE review_answer_timestamp::DATE<='2018-05-31'"
    )
    db.execute("CREATE OR REPLACE VIEW order_reviews AS SELECT * FROM early_reviews")
    db.execute("DELETE FROM sales WHERE purchased>'2018-05-31' OR arrived>'2018-05-31'")
    from customer_model import TEST

    pd.testing.assert_frame_equal(frame, snapshot(db, TEST))
    print("Snapshot, all assignments, future outcomes and cutoff checks passed.")


if __name__ == "__main__":
    test_customers()
