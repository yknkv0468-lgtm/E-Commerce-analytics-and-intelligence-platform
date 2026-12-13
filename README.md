# Olist | Sales and delivery analysis

[Open the interactive report](https://olist-sales-delivery.vercel.app/) · [Nine SQL questions](sql/questions.sql) · [Power BI project](PowerBI/) · [Delivery model](notebooks/03_Delivery_Prediction.ipynb) · [Customer segments](src/customer_model.py) · [Gemini endpoint](api/ask.js)

**Business question.** Where should a Brazilian marketplace focus its efforts to improve buyer satisfaction while sales are rising?

[Explore customer segments](https://olist-sales-delivery.vercel.app/#segments) · [Estimate delivery risk](https://olist-sales-delivery.vercel.app/#risk) · [Ask the dashboard](https://olist-sales-delivery.vercel.app/#ask)

Use **All categories** in Overview or choose a category to filter the cards, monthly sales and orders, delivery ratings, and CSV export. The category view ranks buyer states. [Category SQL](sql/category_overview.sql) counts each delivered order once per matching category and sums only matching items. Mixed orders can appear in several categories, so order counts are not additive. Other tabs remain independent of this filter.

![Sales overview](data/overview.png)

## Notebooks

All three notebooks include saved outputs and charts for reading on GitHub. Start with the first notebook to follow one DuckDB connection from raw CSVs through the final charts.

| Study order | What to investigate |
| --- | --- |
| [01 · Data understanding, cleaning and EDA](notebooks/01_Data_Understanding_Cleaning_and_EDA.ipynb) | Inspect tables, avoid double counting, reconcile sales, explain growth, flag unusual baskets and interpret a correlation heatmap. |
| [02 · Customer segmentation](notebooks/02_Customer_Segmentation.ipynb) | Compare K-Means, Gaussian mixtures and hierarchical clustering, check bootstrap stability and measure purchases over the next 90 days. |
| [03 · Delivery prediction](notebooks/03_Delivery_Prediction.ipynb) | Tune five model families, compare training periods and alert policies, explain predictions with grouped SHAP and export the scoring bundle. |

To run locally, use Python 3.12 in a virtual environment from the repository root.

```sh
python -m pip install -r notebooks/requirements.txt
python -m jupyter lab
```

To rerun any notebook from a GitHub checkout, extract the [original Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) directly into `data/raw/`. Keep the original filenames. Notebook 03 and the full rebuild require the geolocation CSV. The study ZIP includes all nine files. Open any notebook and choose **Restart Kernel and Run All Cells**. Notebook 03 writes the fitted model and supporting files to `artifacts/`. Compare results with **Full dataset** on the website.

## Three findings

Choose **Full dataset** in the browser for the following numbers. The dashboard starts with January 2017 through August 2018 to omit unusually sparse boundary months.

- **Sales.** The 96,478 delivered orders contained R$13,221,498.11 in merchandise. The mean basket was R$137.04, while the median was R$86.57. A few expensive orders pull the average up. Merchandise value excludes freight and does not measure marketplace profit.
- **Customers.** Of 93,358 distinct buyers with deliveries, 2,801 placed multiple delivered orders. The observed repeat share was 3.00%. Buyers who joined near the end had less time to return. Compare equal observation windows before using this as a retention KPI.
- **Delivery.** Of 96,470 dated deliveries, 6,534 arrived late. Mean ratings were 4.29 for on-time orders (89,443 ratings) and 2.27 for late ones (6,381 ratings). Seller mix, product quality and survey response may also affect the difference.

**Recommendation.** Pilot proactive updates on orders approaching their promised deadline. Randomly assign eligible orders to the current process or the new updates. Compare low-rating share, review response and support workload. The historical results do not measure the effect of that intervention.

## How to follow the work

1. **[sql/prepare.sql](sql/prepare.sql)** joins products, sellers and English category labels to each order line. It aggregates items, payments and reviews separately before joining to orders. Two items and two payments would create four joined rows if matched directly. The resulting sales table has one row per delivered order.
2. **[sql/questions.sql](sql/questions.sql)** answers nine questions using a view called selected. The Python script changes its date range for each report. Categories use the actual price of each item. A seller is counted once per order. Shared orders carry the same delivery outcome and rating for all participating sellers. Split payments are assigned to the largest payment part.
3. **[src/analyze.py](src/analyze.py)** reads Olist CSVs with DuckDB, checks totals, prints a pandas summary, and writes a flat Power BI file plus the small web report. Missing ratings (646 orders) and missing delivery outcomes (8) stay blank. Buyer counts use customer_unique_id across purchases.
4. **[Notebook 03](notebooks/03_Delivery_Prediction.ipynb)** trains the delay model from [sql/delivery.sql](sql/delivery.sql). An order is late if the actual delivery date exceeds the promised date. Only prior outcomes enter the history features. [src/delivery_inference.py](src/delivery_inference.py) handles scoring and explanations.
5. **[Period segmentation](src/customer_model.py)** groups customers with K-Means. **[src/assistant.py](src/assistant.py)** prepares the question index and computes answers from each report.
6. **[app.py](app.py)** displays the results in Streamlit. The public website in public/ uses the same numbers, model coefficients and question index. Gemini answers questions through the server with a local fallback.

## Which buyers could we invite back?

[Try the customer simulator](https://olist-sales-delivery.vercel.app/#segments). Enter days since last purchase, delivered orders and merchandise spend through 31 May 2018. The simulator compares standardized distances to four centers, explains the assignment against the runner-up and highlights the profile on a PCA map. PCA is for display only.

**Finding** • Out of 73,046 buyers, 395 bought again between 1 June and 29 August. The repeat-buyer group returned at 1.88% (40 of 2,129), compared with 0.54% overall. Just five of 2,035 high spenders returned. Consider testing replenishment reminders on repeat buyers with a randomized holdout. Historical differences do not establish marketing lift.

[Customer SQL](sql/customer.sql) constructs 15 measures using deliveries and review answers available at each cutoff. The [experiment](src/customer_model.py) tried 648 settings in February. Six had only one label on the silhouette sample, leaving [642 scored settings](artifacts/customer_search.csv). We shortlisted three to six groups with each covering 2–75% of sampled buyers. Standardized RFM K-Means led the combined ranking on silhouette, Davies–Bouldin and Calinski–Harabasz. Other behavioural features help describe the groups. The bootstrap adjusted Rand index averaged 0.982. February and May fits agreed less closely on fixed February profiles (0.639), so refresh the model and reassess boundaries before applying it to new periods.

With the raw files installed, run `python -m src.customer_model` to rebuild the search and customer snapshot (public/customers.json), then `python -m unittest discover -s tests`. Notebook 02 uses saved search results by default and can recompute them with `rerun=True`. It rewrites public/customers.json. The file contains aggregates and sampled component coordinates without buyer IDs.

### Separate period-specific benchmark

Open [Customers](https://olist-sales-delivery.vercel.app/#customers) and choose **Full dataset**. The 33,193 higher-spend one-time buyers accounted for 35.6% of buyers and 62.3% of merchandise sales. They spent R$248.29 on average. That concentration makes them an interesting group for a campaign test. It tells us nothing yet about how they will respond.

**How to explain it in an interview**

1. Start with one row per unique buyer. For each reporting period, compute recency (days between the last purchase and period end), frequency (number of delivered orders) and monetary value (total item spend). An order containing three products counts once.
2. Use log(1 + x) to reduce the influence of unusually large values. Standardize the three columns so spending measured in reais cannot dominate simply because its numbers are larger.
3. K-Means assigns buyers to the nearest group center and recomputes the centers until assignments stabilize. We chose four groups for a manageable campaign comparison and used 15 initializations. The model received no customer labels. We named the groups afterwards using their average behavior.
4. Check the result. The full-period silhouette score was 0.374 on a random sample of 1,500 buyers. Scores near one indicate well-separated groups, while scores near zero suggest overlap. Here the boundaries are imperfect. Four is a practical choice and other values may work.
5. To measure impact, randomly offer a portion of eligible buyers a second-purchase incentive. Compare the share who purchase again within 60 days against a control group. Account for discount costs before recommending expansion.

The groups are fitted separately for each date range. A one-time buyer has one delivered purchase **in that window**. Comparing group sizes across windows does not track people moving between groups. The data checks in src/customer_model.py stop the rebuild if the observed split between repeat and one-time buyers changes. Revisit the group names if applying the code to new data.

## How Ask data works

[Ask data](https://olist-sales-delivery.vercel.app/#ask) uses Gemini Flash-Lite through the [Vercel function](api/ask.js). Ask about sales, late deliveries, categories, state comparisons, 90-day follow-up or review policies. Only the selected period’s aggregate facts, fixed historical evaluations and the current and preceding questions are sent to Gemini. Keep personal data out of prompts. Changing the period clears the conversation.

Gemini returns up to three fact indices and a short interpretation. The server validates indices and retrieves the matching figures from local reports. AI interpretations can still be incorrect. No arbitrary SQL is generated. API failures trigger visibly labeled local matching using the original TF-IDF index. The browser also has saved answers for the suggested questions. The Streamlit client calls the hosted API when you submit.

Deploy the repository root with vercel.json and add GEMINI_API_KEY as a sensitive Production variable in Vercel. Redeploy whenever it changes. Never commit a key or put it in public/. Run `node --test tests/test_ask.js` for offline checks. A static HTTP server only supports local answers. Request limits are five per IP and twenty total per minute per warm instance. These reset on cold starts and are not account-wide spending caps. Set provider quotas independently.

## Prediction results

Open the [risk estimator](https://olist-sales-delivery.vercel.app/#risk). Try changing the promised days and watch the risk score and explanation. Change the review policy to see the trade-off between catching delays and raising false alerts.

### Inputs and training

The notebook starts with 95,927 eligible delivered orders from a single origin state. The highest-priced line supplies the category and seller. It calculates 35 predictors in five groups.

| Group | What the model uses |
| --- | --- |
| Route | Origin, destination, state pair, same-state flag, distance and missing-distance flag |
| Timing | Days promised, required distance per day, approval month and weekday cycles, weekend flag |
| Basket | Category, weight, volume, missing volume, item count, per-item weight and volume, density |
| Value and freight | Goods, freight and freight-to-goods ratio |
| History and backlog | Prior late rates, 60-day transit times and delivery counts, days promised minus historical transit times, recent order counts |

The model search evaluated 76 configurations across four monthly validation folds from August through November 2017. See [all results](artifacts/cv_results.json). Random Forest scored 0.09938 mean average precision, just ahead of scaled logistic regression at 0.09934. This narrow gap is consistent with a near tie. The forest uses 250 trees, maximum depth 16, 30% of features per split and at least 40 examples per leaf. The other families were spline logistic regression, HistGradientBoosting and XGBoost. Optional LightGBM and CatBoost were unavailable.

The notebook refits the winner on 63,706 orders approved through March 2018 and delivered before May. In the May–August test period, 4.42% of 25,408 orders arrived late. A higher average precision indicates better ranking of late orders.

| Model | ROC-AUC | Average precision |
| --- | ---: | ---: |
| Original 5 | 0.7093 | 0.0967 |
| Original 15 | 0.7328 | 0.1089 |
| 35, earlier training window | 0.7448 | 0.1107 |
| 35, refreshed and deployed | 0.7519 | 0.1194 |

The dashboard follows the notebook’s refreshed export. These results apply to a historical dataset restricted to delivered orders.

### Review decisions

The single-order form uses the May–August score distribution to approximate capacity targets. The fixed thresholds are retrospective. An exact monthly queue sorts each month separately, so its results differ. The illustrative cost rule uses a 9.09% threshold after adjusting the score for the prior 30 days’ observed late rate. It assumes R$50 per miss and R$5 per false alert.

| Rule | Reviewed | Caught | False alerts | Missed | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Top 10% at 16.02% | 2,541 | 313 | 2,228 | 811 | 12.32% | 27.85% |
| Top 15% at 13.38% | 3,812 | 451 | 3,361 | 673 | 11.83% | 40.12% |
| Top 20% at 11.92% | 5,081 | 584 | 4,497 | 540 | 11.49% | 51.96% |
| Adjusted cost | 5,889 | 442 | 5,447 | 682 | 7.51% | 39.32% |
| Monthly top 10% | 2,539 | 274 | 2,265 | 850 | 10.79% | 24.38% |

The demo uses the latest historical snapshot for each route and seller. Unknown histories start at a 5% late rate, 12 transit days and zero counts. For backtesting, pass the true history at each approval. Calendar inputs change the seasonal features only. The cost rule uses the latest historical platform rate for the demo and each order’s preceding rate for evaluation.

**Grouped SHAP** explains the raw score. It compares all 32 subsets of the five groups against 128 training orders. Each contribution is measured in percentage points. These associations cannot establish what would happen if a deadline changed.

### Rebuild the estimator

Run notebook 03 with the notebook dependencies and raw files. Then run `python -m src.export_web` and `python -m unittest discover -s tests`. The browser export supports the fitted Random Forest pipeline and fails explicitly if a different family wins. Only load trusted model files. Running `src/analyze.py` refreshes the analytics tables independently.

## Run it

The prepared report is included. From the project folder with Python 3.12, run:

```sh
python -m http.server 8500 --directory public
```

Open http://localhost:8500. Opening index.html directly may block data requests. To run Streamlit instead, use a virtual environment and run:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

To rebuild, extract the [original Olist files](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) to data/raw/ and run `python -m src.analyze data/raw`. The full study download already includes the input CSVs. Keep the geolocation file in this folder for distance calculations.

## Power BI Desktop

Open **PowerBI/Olist.pbip** with a recent Windows release of Power BI Desktop with PBIP/PBIR support. Click Refresh and select anonymous access for the public GitHub CSV if prompted. The three report pages cover sales, customers and delivery. The year slicer defaults to all years. Compare it with Full dataset in the web report.

The model reads [data/orders.csv](data/orders.csv) from this branch. For offline refresh replace the Web.Contents call in Transform Data > Orders > Advanced Editor with File.Contents pointing to the absolute local CSV path. The [semantic model](PowerBI/Olist.SemanticModel/model.bim) contains the Power Query source and DAX measures. The report JSON was validated against Microsoft schemas. Rendering and refresh have not been tested in Power BI Desktop.

## Attribution

Independent educational project developed with AI assistance. Source data © Olist, [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Adaptations include translated categories, numeric customer keys, aggregated results and risk estimates. Data and derived educational materials are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Plotly.js is distributed under its [MIT license](public/plotly.LICENSE.txt).

