# ml/

**Sprint 6 — Machine Learning Module**

Four models, all trained directly off the PostgreSQL warehouse (Sprint 2): demand forecasting, customer churn prediction, customer segmentation, and a recommendation engine. No API integration yet (Sprint 7).

## The honest starting point: this project has almost no data

The warehouse currently holds **30 transactions across 15 customers** (2 orders each, Jan–Jun 2025), and **every order is a single line item** — there is no multi-product-basket data at all. That's not a code problem to engineer around; it's a real pilot-stage data volume, the same situation a data scientist joining a 6-month-old retail analytics effort would actually face. Every design choice below responds to that constraint honestly rather than hiding it:

- **Leave-One-Out cross-validation for churn** (not a single train/test split) — with 15 rows, an 80/20 split leaves 3 test customers, and the resulting metric would be almost pure noise depending on which 3 landed in the split.
- **No market-basket analysis for recommendations** — there's no within-order co-occurrence to mine (every order is one item), so the recommendation engine uses item-based collaborative filtering across each customer's purchase *history* instead, which works with this data's actual shape.
- **A configurable `as_of_date`** for churn/segmentation (`ml/data_access.py`'s `get_customer_behavior`) — real production code needs "as of today," but the sample data's most recent sale is over a year stale relative to this environment's system clock, and a churn model naively using `CURRENT_DATE` would call *every* customer churned, which is a true statement about 2026 and a useless one about the pilot data from 2025. This isn't a demo hack: backtesting a churn/segmentation model "as of N months ago" against what actually happened afterward is standard ML practice regardless.
- **Metrics are reported as measured, not polished.** Where a model doesn't beat its baseline, or a metric is undefined for the current split, that's logged and persisted in the metadata exactly as it happened.

## Models

| Model | Type | Technique | Evaluation |
|---|---|---|---|
| `demand_forecasting.py` | Regression | RandomForestRegressor + lag/calendar features, vs. a naive baseline | MAE/RMSE/MAPE, time-based train/test split |
| `churn_prediction.py` | Classification | LogisticRegression (balanced class weights) | Leave-One-Out CV: accuracy/precision/recall/F1/ROC-AUC |
| `customer_segmentation.py` | Clustering | KMeans on RFM features, k chosen by silhouette score | Silhouette score, cluster profiling |
| `recommendation_engine.py` | Collaborative filtering | Item-item cosine similarity over customer purchase history | Leave-one-out Hit Rate@5 (no-leakage: similarity recomputed per trial) |

### Why segmentation (KMeans) isn't redundant with Sprint 4's `mv_customer_rfm`

The SQL materialized view assigns 1-5 scores per RFM dimension independently via `NTILE` — a fixed, rule-based scheme, simple and instantly explainable. KMeans here looks at all three dimensions *jointly* and lets the data decide where group boundaries actually fall, which can surface segments a fixed per-dimension rule wouldn't (e.g. "high frequency but low monetary" as its own natural cluster). Worth having both, for different audiences: NTILE for a dashboard a non-technical stakeholder reads directly, KMeans for an analyst asking "are there natural customer groups we haven't named yet."

## Real results from this sprint's validation run

Run against the live warehouse (`--as-of-date 2025-07-15`, chosen because it's shortly after the sample data's last sale — see the `as_of_date` note above):

```
Demand forecasting  — baseline (naive) MAE: 1.5   |  RandomForest MAE: 0.81   (beats baseline)
Churn prediction    — 15 customers, 20% churn rate
                       LOO-CV: accuracy=0.733 precision=0.4 recall=0.667 f1=0.5 roc_auc=0.833
Segmentation         — k=3 (silhouette=0.504), profile: 9 customers @ $6,905 avg,
                        5 @ $3,596, 1 @ $2,181 — a coherent high/mid/low-value split
Recommendation engine — leave-one-out Hit Rate@5: 0.30 (9/30 trials), vs. ~0.25 baseline
                         for randomly guessing 5 of 20 products
```

None of these are production-grade numbers — 15-30 samples is not enough data to claim otherwise, and the code says so explicitly (see `InsufficientDataError` below). They're real, honestly-measured outputs from real code running against real (if sparse) data, which is the actual point of this sprint: prove the pipeline is correct end-to-end, so results improve automatically as more data flows in through Sprint 3's ETL — no retraining logic to rewrite, no feature engineering to redo.

## `InsufficientDataError`: skip, don't crash or fake it

Every model defines a minimum viable sample size (`MIN_WEEKS`, `MIN_CUSTOMERS`, `MIN_INTERACTIONS`) and raises `ml.exceptions.InsufficientDataError` below it — caught by `train.py` and reported as a **skipped** model, not a crash. This happened for real during this sprint's first validation run: with `CURRENT_DATE` (no `as_of_date` override), every customer's recency exceeded the churn threshold, `y.nunique() < 2` correctly fired, and churn was skipped cleanly while the other 3 models still trained. That's the defensive check working exactly as designed, not a bug — see the "as_of_date" explanation above for why it happened and how it's addressed for meaningful evaluation.

## Architecture

```
ml/
├── data_access.py          -- SQL pulls from the warehouse (own queries, not analytics/'s views — see below)
├── evaluation.py           -- shared metric functions: regression/classification/clustering/hit-rate
├── persistence.py          -- joblib + JSON metadata sidecar (trained_at, metrics, params)
├── exceptions.py           -- InsufficientDataError
├── demand_forecasting.py   -- feature engineering + train, one file per model (matches etl/'s flat layout)
├── churn_prediction.py
├── customer_segmentation.py
├── recommendation_engine.py
├── train.py                -- CLI: python -m ml.train [--model NAME] [--as-of-date YYYY-MM-DD]
└── artifacts/               -- persisted models (gitignored; .joblib + _metadata.json per model)
```

**Why `ml/` queries the warehouse directly instead of going through `analytics/`'s views/materialized views:** the same reasoning as Sprint 5's Power BI semantic model — ML needs different shapes (rolling windows, per-customer interaction matrices, a parameterizable `as_of_date`) than what a view built for SQL analysts or BI happens to expose, and a hard dependency on analytics/'s objects would mean ML breaks if that layer's views ever change for reasons that have nothing to do with ML.

## Running it

```bash
python -m ml.train                              # train all 4 models
python -m ml.train --model churn                 # train just one
python -m ml.train --as-of-date 2025-07-15        # backtest churn/segmentation from a fixed reference date
```

## Testing

`tests/test_ml_*.py` — 25 unit tests covering every pure-logic layer with no database required: feature engineering (`build_demand_features`, `build_churn_features`, `build_segmentation_features`), the recommendation engine's matrix/similarity/ranking functions, every metric in `evaluation.py`, and a full save/load round trip for `persistence.py`. The `train()` orchestration functions (DB-dependent by nature) are validated by the live run documented above, not mocks — consistent with every prior sprint's testing philosophy: a mocked database connection wouldn't have caught the JSON-serialization bug below.

```bash
pytest tests/test_ml_*.py -q
pytest --cov=ml --cov-report=term-missing   # ML coverage specifically
```

## A real bug found by running this against real data

`customer_segmentation.py`'s cluster profile is built with a two-level `.agg(["mean", "count"])`, producing a `MultiIndex` column like `("recency_days", "mean")`. Serializing that straight to the metadata JSON crashed:

```
TypeError: keys must be str, int, float, bool or None, not tuple
```

`json.dumps` rejects tuple dict keys outright — pandas' `.to_dict()` preserves the MultiIndex tuples as-is. Fixed by flattening the column MultiIndex to strings (`"recency_days_mean"`) specifically for the JSON sidecar, while the DataFrame returned in `TrainingResult` keeps its real, more-readable MultiIndex for anyone working with it in Python. A unit test with a synthetic DataFrame would only have caught this if it happened to use a two-level `.agg()` too — this one surfaced by actually running training against real data and looking at what came out, the same pattern every earlier sprint's real bugs followed.

## Common mistakes this design avoids

- Evaluating a classifier on 15 rows with a single train/test split and reporting the number as if it meant something.
- Attempting market-basket analysis on data that structurally has no multi-item transactions to mine.
- A recommendation evaluation that reuses the full-data similarity matrix during leave-one-out testing — that leaks the held-out interaction straight back into the thing being evaluated.
- Hardcoding `CURRENT_DATE` in a churn query with no way to override it for backtesting or for demo data anchored to a different era than "now."
- A model training function that crashes instead of degrading gracefully when a class is entirely absent from the data (`y.nunique() < 2`).

## Interview questions this sprint prepares you for

1. "How do you evaluate a model when you only have a few dozen data points?" — Leave-One-Out CV, and being explicit that a single train/test split would be closer to noise than a measurement.
2. "How would you build a recommendation system without user ratings or multi-item transactions?" — implicit-feedback collaborative filtering from purchase history, Hit Rate@K instead of RMSE.
3. "What's data leakage, and give a concrete example from a churn model." — including the recency-based label's own source column as a feature.
4. "Why would you evaluate a time series model with a time-based split instead of a random one?"
5. "What's the difference between a materialized view's rule-based segmentation and a clustering model's segmentation, and when would you want each?"
