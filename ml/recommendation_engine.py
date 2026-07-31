"""Recommendation engine: item-based collaborative filtering.

Not market-basket analysis ("frequently bought together in the same
order") — every order in the current warehouse is a single line item (see
ml/README.md), so there's no within-order co-occurrence signal to mine at
all. Instead, similarity is computed from each customer's purchase history
ACROSS their separate orders: two products are "similar" if the same
customers tend to buy both, whether in the same visit or six weeks apart.
This is the right tool for this data's actual shape, not a workaround.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.engine import Engine

from ml import evaluation, persistence
from ml.data_access import get_customer_product_interactions
from ml.exceptions import InsufficientDataError

logger = logging.getLogger(__name__)

MODEL_NAME = "recommendation_engine"
MIN_INTERACTIONS = 20
TOP_K = 5


@dataclass
class TrainingResult:
    model_name: str
    n_interactions: int
    n_customers: int
    n_products: int
    hit_rate_metrics: dict
    artifact_path: str


def build_interaction_matrix(interactions_df: pd.DataFrame) -> pd.DataFrame:
    """customer_key (rows) x product_key (columns), values = total quantity
    purchased, 0 where never purchased."""
    return interactions_df.pivot_table(
        index="customer_key", columns="product_key", values="total_quantity", fill_value=0
    )


def compute_item_similarity(interaction_matrix: pd.DataFrame) -> pd.DataFrame:
    """product x product cosine similarity, from the interaction matrix's
    columns (each product represented by the vector of how much every
    customer bought of it)."""
    similarity = cosine_similarity(interaction_matrix.T)
    return pd.DataFrame(
        similarity, index=interaction_matrix.columns, columns=interaction_matrix.columns
    )


def recommend_for_customer(
    customer_key: int,
    interaction_matrix: pd.DataFrame,
    similarity_matrix: pd.DataFrame,
    k: int = TOP_K,
) -> list[int]:
    """Top-k product_keys for one customer, ranked by summed similarity to
    products they've already bought (weighted by how much they bought),
    excluding products they've already bought."""
    if customer_key not in interaction_matrix.index:
        return []

    customer_purchases = interaction_matrix.loc[customer_key]
    purchased_products = customer_purchases[customer_purchases > 0].index

    if len(purchased_products) == 0:
        return []

    scores = (
        similarity_matrix[purchased_products]
        .mul(customer_purchases[purchased_products], axis=1)
        .sum(axis=1)
    )
    scores = scores.drop(index=purchased_products, errors="ignore")
    return scores.sort_values(ascending=False).head(k).index.tolist()


def _evaluate_leave_one_out(interactions_df: pd.DataFrame, k: int = TOP_K) -> dict:
    """For every customer with >=2 distinct purchased products, hide one
    interaction, rebuild the interaction/similarity matrices from the
    REMAINING data only (recomputing from scratch each trial — not reusing
    the full-data similarity matrix, which would leak the held-out
    interaction straight back into the thing being evaluated), and check
    whether the held-out product reappears in that customer's top-k
    recommendations.
    """
    eligible = interactions_df.groupby("customer_key").filter(lambda g: len(g) >= 2)
    hits = 0
    total = 0

    for _, held_out_row in eligible.iterrows():
        customer_key = held_out_row["customer_key"]
        held_out_product = held_out_row["product_key"]

        remaining = interactions_df.drop(held_out_row.name)
        matrix = build_interaction_matrix(remaining)
        similarity = compute_item_similarity(matrix)

        recommendations = recommend_for_customer(customer_key, matrix, similarity, k=k)
        total += 1
        if held_out_product in recommendations:
            hits += 1

    return evaluation.hit_rate_at_k(hits, total, k)


def train(engine: Engine) -> TrainingResult:
    interactions_df = get_customer_product_interactions(engine)

    if len(interactions_df) < MIN_INTERACTIONS:
        raise InsufficientDataError(
            f"Only {len(interactions_df)} customer-product interaction(s) — need at least "
            f"{MIN_INTERACTIONS} for item similarity to be based on more than a handful of "
            "overlaps."
        )

    hit_rate_metrics = _evaluate_leave_one_out(interactions_df, k=TOP_K)
    logger.info("Recommendation engine — leave-one-out hit rate@%d: %s", TOP_K, hit_rate_metrics)

    # Final matrices built on ALL data for persistence — the leave-one-out
    # loop above was for honest evaluation only.
    interaction_matrix = build_interaction_matrix(interactions_df)
    similarity_matrix = compute_item_similarity(interaction_matrix)

    artifact_path = persistence.save_model(
        {"interaction_matrix": interaction_matrix, "similarity_matrix": similarity_matrix},
        MODEL_NAME,
        {
            "n_interactions": len(interactions_df),
            "n_customers": int(interactions_df["customer_key"].nunique()),
            "n_products": int(interactions_df["product_key"].nunique()),
            "top_k": TOP_K,
            "evaluation_method": (
                "Leave-one-out hit rate (recompute similarity per trial, no leakage)"
            ),
            "hit_rate_metrics": hit_rate_metrics,
        },
    )

    return TrainingResult(
        model_name=MODEL_NAME,
        n_interactions=len(interactions_df),
        n_customers=int(interactions_df["customer_key"].nunique()),
        n_products=int(interactions_df["product_key"].nunique()),
        hit_rate_metrics=hit_rate_metrics,
        artifact_path=str(artifact_path),
    )
