"""Shared evaluation metrics — one implementation per metric family, reused
across all 4 models instead of each model computing its own ad-hoc version.
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    precision_score,
    recall_score,
    roc_auc_score,
    silhouette_score,
)


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """MAE, RMSE, and MAPE. MAPE is undefined divide-by-zero-prone when
    y_true contains zeros (a real risk here — plenty of weeks could have
    genuinely zero sales) so it's computed only over the non-zero subset,
    with the excluded count reported rather than silently dropped.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    mae = mean_absolute_error(y_true, y_pred)
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))

    nonzero = y_true != 0
    if nonzero.sum() > 0:
        mape = float(np.mean(np.abs((y_true[nonzero] - y_pred[nonzero]) / y_true[nonzero])) * 100)
    else:
        mape = None

    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "mape_pct": round(mape, 2) if mape is not None else None,
        "mape_excluded_zero_actuals": int((~nonzero).sum()),
    }


def classification_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, y_proba: np.ndarray | None = None
) -> dict:
    """Accuracy/precision/recall/F1, plus ROC-AUC when probabilities and both
    classes are present in y_true (undefined otherwise — reported as None,
    not a crash, since a tiny-N split can easily end up single-class).
    """
    metrics = {
        "accuracy": round(accuracy_score(y_true, y_pred), 3),
        "precision": round(precision_score(y_true, y_pred, zero_division=0), 3),
        "recall": round(recall_score(y_true, y_pred, zero_division=0), 3),
        "f1": round(f1_score(y_true, y_pred, zero_division=0), 3),
    }
    if y_proba is not None and len(set(y_true)) > 1:
        metrics["roc_auc"] = round(roc_auc_score(y_true, y_proba), 3)
    else:
        metrics["roc_auc"] = None
    return metrics


def clustering_metrics(X: np.ndarray, labels: np.ndarray) -> dict:
    """Silhouette score — undefined (and not attempted) for fewer than 2
    clusters or when every point landed in a single cluster.
    """
    n_clusters = len(set(labels))
    if n_clusters < 2 or n_clusters >= len(X):
        return {"silhouette_score": None, "n_clusters": n_clusters}
    return {
        "silhouette_score": round(float(silhouette_score(X, labels)), 3),
        "n_clusters": n_clusters,
    }


def hit_rate_at_k(hits: int, total: int, k: int) -> dict:
    """Recommendation-quality metric for implicit feedback (no explicit
    ratings to compute RMSE against): out of `total` leave-one-out trials,
    how often did the held-out product appear in the top-K recommendations.
    """
    return {
        "hit_rate_at_k": round(hits / total, 3) if total > 0 else None,
        "k": k,
        "eligible_trials": total,
        "hits": hits,
    }
