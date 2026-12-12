"""Local question retrieval. Match a question to a known calculation, never invent figures."""

import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

questions = {
    "target": [
        "Which segment should we target?",
        "Who should we encourage to buy again?",
        "What campaign should we test?",
    ],
    "largest": [
        "Which customer segment is largest?",
        "Which group has the most customers?",
        "biggest buyer group",
    ],
    "spend": [
        "Which segment spends the most per buyer?",
        "highest average spend per customer group",
        "Which group spends the most?",
    ],
    "repeats": [
        "How many buyers returned?",
        "repeat purchase rate",
        "How many customers bought again?",
        "repeat customers",
        "How many repeat buyers?",
    ],
    "ratings": [
        "How do delays affect ratings?",
        "late vs on time reviews",
        "How did delivery affect reviews?",
        "delivery delay and customer satisfaction",
    ],
    "late": [
        "How many orders arrived late?",
        "late delivery rate",
        "percentage delayed shipments",
    ],
    "category": [
        "Which category leads sales?",
        "best selling product category",
        "top category by revenue",
    ],
    "month": [
        "Which month had the highest sales?",
        "peak month by revenue",
        "best sales month",
    ],
    "buyers": ["How many unique buyers?", "total customers", "number of buyers"],
    "aov": ["What was the average order value?", "AOV", "average basket size"],
    "total": [
        "What were total sales?",
        "total revenue",
        "What was our revenue?",
        "How much did we sell?",
        "total orders",
        "how many orders were delivered",
    ],
}


def index():
    corpus = [
        (topic, phrase) for topic, phrases in questions.items() for phrase in phrases
    ]
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform([phrase for topic, phrase in corpus])
    terms = vectorizer.get_feature_names_out()
    return dict(
        allowed=sorted(
            set(
                re.findall(
                    "[a-z]+",
                    " ".join(t for _, t in corpus).lower()
                    + " how do show me please give us tell period during this percentage number focus on our for popular by was are there were is did what we my of the an and had delayed purchased group groups with highest buyers came can that has in customer segment segments leads makes much rate see",
                )
            )
        ),
        idf=dict(zip(terms, vectorizer.idf_)),
        examples=[
            dict(
                topic=topic,
                text=phrase,
                weights={terms[i]: v for i, v in zip(row.indices, row.data)},
            )
            for (topic, phrase), row in zip(corpus, matrix)
        ],
    )


def match(text, model):
    words = re.findall("[a-z]+", text.lower())
    if re.search(r"\d", text) or any(w not in model["allowed"] for w in words):
        return None
    vector = {w: words.count(w) * model["idf"][w] for w in words if w in model["idf"]}
    length = np.linalg.norm(list(vector.values()))
    if not length:
        return None
    scores = {}
    for ex in model["examples"]:
        score = sum(v * vector.get(k, 0) for k, v in ex["weights"].items()) / length
        scores[ex["topic"]] = max(scores.get(ex["topic"], 0), score)
    best, second = sorted(scores, key=scores.get, reverse=True)[:2]
    return (
        best if scores[best] >= 0.54 and scores[best] - scores[second] > 0.06 else None
    )


def answers(r):
    s = r["summary"][0]
    groups = r["rfm"]["groups"]
    high, _, _, repeat = groups
    largest = max(groups, key=lambda g: g["buyers"])
    spend = max(groups, key=lambda g: g["spend"])
    on, late = r["service"]
    top = r["categories"][0]
    month = max(r["months"], key=lambda t: t["sales"])
    return {
        "target": f"Test a second-purchase offer with a sample of the {high['buyers']:,} higher-spend single buyers. They averaged R$ {high['spend']:,.2f} per buyer. Compare repeat purchases with an untreated group before expanding.",
        "largest": f"{largest['name']} form the largest group with {largest['buyers']:,} buyers ({largest['buyers'] / s['buyers']:.1%} of the period total).",
        "spend": f"{spend['name']} had the highest average spend at R$ {spend['spend']:,.2f} per buyer across {spend['buyers']:,} people.",
        "repeats": f"{repeat['buyers']:,} of {s['buyers']:,} buyers ({repeat['buyers'] / s['buyers']:.2%}) placed at least two delivered orders in the selected period.",
        "ratings": f"On-time orders averaged {on['rating']:.2f}/5 versus {late['rating']:.2f}/5 for late orders. The gap is {on['rating'] - late['rating']:.2f} stars. Other factors may contribute.",
        "late": f"{s['delayed']:,.0f} of {s['dated']:,} dated deliveries were late ({s['delayed'] / s['dated']:.2%}). Orders without a known delivery date are excluded.",
        "category": f"{top['category'].replace('_', ' ').title()} led product sales at R$ {top['sales']:,.2f}, excluding shipping.",
        "month": f"{month['month']} was the highest sales month at R$ {month['sales']:,.2f} across {month['orders']:,} delivered orders.",
        "buyers": f"There were {s['buyers']:,} distinct buyers with at least one delivered order.",
        "aov": f"Average order value was R$ {s['aov']:,.2f}, excluding freight.",
        "total": f"Product sales totaled R$ {s['sales']:,.2f} across {s['orders']:,} delivered orders. Freight is excluded.",
    }
