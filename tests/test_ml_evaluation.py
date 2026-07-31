"""Unit tests for ml.evaluation — pure metric functions, no DB/model needed."""

import numpy as np

from ml.evaluation import (
    classification_metrics,
    clustering_metrics,
    hit_rate_at_k,
    regression_metrics,
)


def test_regression_metrics_perfect_prediction():
    y_true = np.array([10, 20, 30])
    y_pred = np.array([10, 20, 30])
    metrics = regression_metrics(y_true, y_pred)
    assert metrics["mae"] == 0
    assert metrics["rmse"] == 0
    assert metrics["mape_pct"] == 0


def test_regression_metrics_excludes_zero_actuals_from_mape():
    y_true = np.array([0, 10])
    y_pred = np.array([5, 12])
    metrics = regression_metrics(y_true, y_pred)
    assert metrics["mape_excluded_zero_actuals"] == 1
    assert metrics["mape_pct"] == 20.0  # only the second pair (10 -> 12) contributes


def test_classification_metrics_perfect_prediction():
    y_true = np.array([0, 1, 1, 0])
    y_pred = np.array([0, 1, 1, 0])
    y_proba = np.array([0.1, 0.9, 0.8, 0.2])
    metrics = classification_metrics(y_true, y_pred, y_proba)
    assert metrics["accuracy"] == 1.0
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["roc_auc"] == 1.0


def test_classification_metrics_single_class_skips_roc_auc():
    y_true = np.array([1, 1, 1])
    y_pred = np.array([1, 1, 1])
    y_proba = np.array([0.9, 0.8, 0.95])
    metrics = classification_metrics(y_true, y_pred, y_proba)
    assert metrics["roc_auc"] is None


def test_clustering_metrics_well_separated_clusters():
    X = np.array([[0, 0], [0, 1], [10, 10], [10, 11]])
    labels = np.array([0, 0, 1, 1])
    metrics = clustering_metrics(X, labels)
    assert metrics["n_clusters"] == 2
    assert metrics["silhouette_score"] > 0.9


def test_clustering_metrics_single_cluster_returns_none():
    X = np.array([[0, 0], [1, 1]])
    labels = np.array([0, 0])
    metrics = clustering_metrics(X, labels)
    assert metrics["silhouette_score"] is None


def test_hit_rate_at_k_computes_ratio():
    result = hit_rate_at_k(hits=3, total=10, k=5)
    assert result["hit_rate_at_k"] == 0.3
    assert result["eligible_trials"] == 10


def test_hit_rate_at_k_zero_trials_returns_none():
    result = hit_rate_at_k(hits=0, total=0, k=5)
    assert result["hit_rate_at_k"] is None
