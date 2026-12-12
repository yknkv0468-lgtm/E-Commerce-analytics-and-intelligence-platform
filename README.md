# Olist | Sales and delivery analysis

[Open the interactive report](https://olist-sales-delivery.vercel.app/) · [Nine SQL questions](questions.sql) · [Power BI project](PowerBI/) · [Model](train.py)

**Business question.** Where should a Brazilian marketplace focus its efforts to improve buyer satisfaction while sales are rising?

![Sales overview](overview.png)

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
4. **[train.py](train.py)** fits one logistic regression. The inputs are seller state, buyer state, promised days after approval, kilograms and freight divided by item value. The label is actual arrival date later than promised date. Arrival and reviews are excluded from the inputs.
5. **[app.py](app.py)** is the short Streamlit version. The public website in public/ uses the same summaries and fitted coefficients. It runs in the browser without a backend, credentials or AI calls.

## Prediction results

The classifier uses eligible single-origin orders with known outcomes and usable inputs. Training used 67,968 earlier orders both approved and delivered before 1 May 2018. Testing used 25,408 later approvals, including 1,124 late deliveries. Orders crossing the cutoff were left out of training.

| Metric | Later orders |
| --- | ---: |
| Late share | 4.42% |
| ROC-AUC | 0.700 |
| Average precision | 0.097 |

ROC-AUC evaluates ranking. A score of 0.700 means that a randomly chosen late order tends to rank above a randomly chosen on-time order about 70% of the time. Individual estimates have not been calibrated. This is an exploratory tool for prioritizing investigation. Changing the promised window in the calculator does not demonstrate an operational improvement.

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

To rebuild, extract the [original Olist files](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) to data/raw/ and run `python analyze.py data/raw`. The full study download already includes the input CSVs. Geolocation coordinates are unnecessary for this state-level analysis.

## Power BI Desktop

Open **PowerBI/Olist.pbip** with a recent Windows release of Power BI Desktop with PBIP/PBIR support. Click Refresh and select anonymous access for the public GitHub CSV if prompted. The three report pages cover sales, customers and delivery. The year slicer defaults to all years. Compare it with Full dataset in the web report.

The model reads [data/orders.csv](data/orders.csv) from this branch. For offline refresh replace the Web.Contents call in Transform Data > Orders > Advanced Editor with File.Contents pointing to the absolute local CSV path. [Orders.pq](PowerBI/Orders.pq) and [Measures.dax](PowerBI/Measures.dax) are readable copies of the query and formulas. The report JSON was validated against Microsoft schemas. Rendering and refresh have not been tested in Power BI Desktop.

## Attribution

Independent educational project developed with AI assistance. Source data © Olist, [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Adaptations include translated categories, numeric customer keys, aggregated results and risk estimates. Data and derived educational materials are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Plotly.js is distributed under its [MIT license](public/plotly.LICENSE.txt).

