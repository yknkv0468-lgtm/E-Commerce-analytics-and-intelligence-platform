# Olist | Sales and delivery analysis

[Open the interactive report](https://olist-sales-delivery.vercel.app/) · [Nine SQL questions](questions.sql) · [Power BI project](PowerBI/) · [Delivery model](train.py) · [Customer segments](segments.py) · [Ask data](assistant.py)

**Business question.** Where should a Brazilian marketplace focus its efforts to improve buyer satisfaction while sales are rising?

![Sales overview](overview.png)

## Notebooks

All three notebooks include saved outputs and charts for reading on GitHub. Start with the first notebook to follow one DuckDB connection from raw CSVs through the final charts.

| Study order | What to investigate |
| --- | --- |
| [01 · Data understanding, cleaning and EDA](notebooks/01_Data_Understanding_Cleaning_and_EDA.ipynb) | Inspect tables, avoid double counting, reconcile sales, explain growth, flag unusual baskets and interpret a correlation heatmap. |
| [02 · Customer segmentation](notebooks/02_Customer_Segmentation.ipynb) | Compare two through six clusters and design a campaign test. |
| [03 · Delivery prediction](notebooks/03_Delivery_Prediction.ipynb) | Compare class weights and three models, tune the leading family with time-based cross-validation, test calibration and explain predictions with SHAP. |

To run locally, use Python 3.12 in a virtual environment from the repository root.

```sh
python -m pip install -r requirements-notebooks.txt
python -m jupyter lab
```

To rerun any notebook from a GitHub checkout, extract the [original Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) directly into `data/raw/`. Keep the original filenames. Notebook 03 and the full rebuild require the geolocation CSV. The study ZIP includes all nine files. Open any notebook and choose **Restart Kernel and Run All Cells**. The notebooks read local files without changing dashboard data. Compare results with **Full dataset** on the website.

## Three findings

Choose **Full dataset** in the browser for the following numbers. The dashboard starts with January 2017 through August 2018 to omit unusually sparse boundary months.

- **Sales.** The 96,478 delivered orders contained R$13,221,498.11 in merchandise. The mean basket was R$137.04, while the median was R$86.57. A few expensive orders pull the average up. Merchandise value excludes freight and does not measure marketplace profit.
- **Customers.** Of 93,358 distinct buyers with deliveries, 2,801 placed multiple delivered orders. The observed repeat share was 3.00%. Buyers who joined near the end had less time to return. Compare equal observation windows before using this as a retention KPI.
- **Delivery.** Of 96,470 dated deliveries, 6,534 arrived late. Mean ratings were 4.29 for on-time orders (89,443 ratings) and 2.27 for late ones (6,381 ratings). Seller mix, product quality and survey response may also affect the difference.

**Recommendation.** Pilot proactive updates on orders approaching their promised deadline. Randomly assign eligible orders to the current process or the new updates. Compare low-rating share, review response and support workload. The historical results do not measure the effect of that intervention.

## How to follow the work

1. **[prepare.sql](prepare.sql)** joins products, sellers and English category labels to each order line. It aggregates items, payments and reviews separately before joining to orders. Two items and two payments would create four joined rows if matched directly. The resulting sales table has one row per delivered order.
2. **[questions.sql](questions.sql)** answers nine questions using a view called selected. The Python script changes its date range for each report. Categories use the actual price of each item. A seller is counted once per order. Shared orders carry the same delivery outcome and rating for all participating sellers. Split payments are assigned to the largest payment part.
3. **[analyze.py](analyze.py)** reads Olist CSVs with DuckDB, checks totals, prints a pandas summary, and writes a flat Power BI file plus the small web report. Missing ratings (646 orders) and missing delivery outcomes (8) stay blank. Buyer counts use customer_unique_id across purchases.
4. **[train.py](train.py)** fits logistic regression. The 15 inputs come from [delivery.sql](delivery.sql), described below. The label is actual arrival date later than promised date. Arrival and reviews are excluded from the inputs.
5. **[segments.py](segments.py)** groups customers with K-Means. **[assistant.py](assistant.py)** prepares the question index and computes answers from each report.
6. **[app.py](app.py)** displays the results in Streamlit. The public website in public/ uses the same numbers, model coefficients and question index. The browser handles questions locally. No API key is required.

## Which buyers could we invite back?

Open [Customers](https://olist-sales-delivery.vercel.app/#customers) and choose **Full dataset**. The 33,193 higher-spend one-time buyers accounted for 35.6% of buyers and 62.3% of merchandise sales. They spent R$248.29 on average. That concentration makes them an interesting group for a campaign test. It tells us nothing yet about how they will respond.

**How to explain it in an interview**

1. Start with one row per unique buyer. For each reporting period, compute recency (days between the last purchase and period end), frequency (number of delivered orders) and monetary value (total item spend). An order containing three products counts once.
2. Use log(1 + x) to reduce the influence of unusually large values. Standardize the three columns so spending measured in reais cannot dominate simply because its numbers are larger.
3. K-Means assigns buyers to the nearest group center and recomputes the centers until assignments stabilize. We chose four groups for a manageable campaign comparison and used 15 initializations. The model received no customer labels. We named the groups afterwards using their average behavior.
4. Check the result. The full-period silhouette score was 0.374 on a random sample of 1,500 buyers. Scores near one indicate well-separated groups, while scores near zero suggest overlap. Here the boundaries are imperfect. Four is a practical choice and other values may work.
5. To measure impact, randomly offer a portion of eligible buyers a second-purchase incentive. Compare the share who purchase again within 60 days against a control group. Account for discount costs before recommending expansion.

The groups are fitted separately for each date range. A one-time buyer has one delivered purchase **in that window**. Comparing group sizes across windows does not track people moving between groups. The data checks in segments.py stop the rebuild if the observed split between repeat and one-time buyers changes. Revisit the group names if applying the code to new data.

## How Ask data works

Try “Which group spends the most?” on [Ask data](https://olist-sales-delivery.vercel.app/#ask). The assistant uses TF-IDF to give distinctive words more weight, then cosine similarity to compare your question with 39 example phrases covering 11 topics. The nearest topic must score at least 0.54 and beat the next topic by more than 0.06. These are matching rules, not probabilities. Unrecognized terms and typed dates are rejected. Use the dashboard menu to choose the period.

Each answer uses the selected report's calculated values. The assistant shows its match because similar wording can still lead to the wrong topic. It cannot run arbitrary SQL or generate free-form analysis. Both the browser and Streamlit have these features. The Power BI file covers the original descriptive analysis.

## Prediction results

Open [Risk estimator](https://olist-sales-delivery.vercel.app/#risk) and expand **Route, basket and history**. The example scores 12.34%, above the 7.61% review cutoff. Scenario inputs such as distance and historical rates must be set manually. They stay fixed when you change states.

### Fifteen predictors at approval

| SHAP group | Inputs |
| --- | --- |
| Route | Seller state, buyer state, same-state flag, Haversine distance |
| Timing | Days from approval to promised date, purchase month, weekday |
| Basket | Total kilograms, total cubic centimeters, category, item count |
| Value and freight | Item total, freight divided by item total |
| Delivery history | Seller delay rate, origin–destination state pair delay rate |

Use the highest-priced line for seller, seller ZIP and category. The smallest line number breaks ties. Distance uses median coordinates for each ZIP prefix and represents straight-line distance. For 475 unmatched orders we assume 500 km. The same 95,927 orders qualify for both experiments. We also changed preprocessing by log-transforming skewed fields and rescaling days and rates. Encoded categories absent during fitting have zero coefficients.

For each approval, count eligible arrivals in the preceding 60 calendar days. Exclude approval day itself and later arrivals. The smoothed rate equals (late deliveries + 1) / (deliveries + 20), giving a 5% starting assumption. History updates as past deliveries become known, including during the test period. Notebook 03 checks the SQL rates against independent date searches for every order.

### Model selection

Average precision (AP) averaged over four monthly validation folds from August to November 2017 was the selection metric. Class weights were computed separately on each training fold. The best initial family was logistic regression. Of 12 tuning configurations, ordinary logistic regression with C = 0.1 led at 0.0950 mean AP. The five-input model scored 0.0931. The two tree ensembles were benchmarked at fixed settings.

| Before tuning | Ordinary AP | Balanced AP |
| --- | ---: | ---: |
| Logistic regression | 0.0903 | 0.0839 |
| Random Forest | 0.0815 | 0.0822 |
| XGBoost | 0.0802 | 0.0760 |

The final fit uses 37,469 approvals before December 2017 delivered by year end. December approvals are reserved for testing Platt scaling in the notebook. Scaling worsened Brier error from 0.04099 to 0.04594 on later orders. Only original probabilities appear in the dashboard. The average score was 4.68% versus 4.42% actually late.

### Compare policies on 25,408 May–August 2018 orders

The 15-feature model and its SHAP values stay fixed. The former rule prioritized accuracy subject to 30% pooled recall. To catch more delays, choose the highest precision among cutoffs reaching at least 50% recall in **each** validation month. This illustrative minimum gave January, February and March recall of 55.22%, 51.93% and 50.04%. April allows extra time for outcomes. The later months were examined before, so independent confirmation requires fresh orders.

| Metric | Previous cutoff | Monthly recall rule |
| --- | ---: | ---: |
| Cutoff | 11.86% | 7.61% |
| Precision | 14.48% | 10.96% |
| Recall | 16.28% | 37.10% |
| F1 | 0.153 | 0.169 |
| Accuracy | 92.04% | 83.88% |
| True alerts | 183 | 417 |
| False alerts | 1,081 | 3,388 |
| Missed delays | 941 | 707 |

The extra 234 delays identified come with 2,307 additional false alerts. This policy requires reviewing 3,805 of 25,408 orders. The validation recall floor did not carry over. ROC-AUC stays at 0.733 and average precision at 0.1089. Notebook 03 also compares F1, F2, a 50% cutoff and hypothetical costs. Actual review capacity and costs should guide deployment.

**SHAP.** The estimator computes exact grouped interventional contributions across all 32 subsets of five groups using 128 training examples. The reference mean plus the contributions equals the displayed risk before rounding. These associations depend on the reference sample and do not establish causality.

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

To rebuild, extract the [original Olist files](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) to data/raw/ and run `python analyze.py data/raw`. The full study download already includes the input CSVs. Keep the geolocation file in this folder for distance calculations.

## Power BI Desktop

Open **PowerBI/Olist.pbip** with a recent Windows release of Power BI Desktop with PBIP/PBIR support. Click Refresh and select anonymous access for the public GitHub CSV if prompted. The three report pages cover sales, customers and delivery. The year slicer defaults to all years. Compare it with Full dataset in the web report.

The model reads [data/orders.csv](data/orders.csv) from this branch. For offline refresh replace the Web.Contents call in Transform Data > Orders > Advanced Editor with File.Contents pointing to the absolute local CSV path. [Orders.pq](PowerBI/Orders.pq) and [Measures.dax](PowerBI/Measures.dax) are readable copies of the query and formulas. The report JSON was validated against Microsoft schemas. Rendering and refresh have not been tested in Power BI Desktop.

## Attribution

Independent educational project developed with AI assistance. Source data © Olist, [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Adaptations include translated categories, numeric customer keys, aggregated results and risk estimates. Data and derived educational materials are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Plotly.js is distributed under its [MIT license](public/plotly.LICENSE.txt).

