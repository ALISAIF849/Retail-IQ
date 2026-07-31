"""Unit tests for ml.recommendation_engine — pure pandas/sklearn logic, no DB."""

import pandas as pd
import pytest

from ml.recommendation_engine import (
    build_interaction_matrix,
    compute_item_similarity,
    recommend_for_customer,
)


@pytest.fixture
def interactions() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "customer_key": [1, 1, 2, 2, 3, 3],
            "product_key": [101, 102, 101, 103, 102, 103],
            "total_quantity": [2, 1, 3, 1, 2, 2],
        }
    )


def test_build_interaction_matrix_shape_and_values(interactions):
    matrix = build_interaction_matrix(interactions)
    assert matrix.shape == (3, 3)  # 3 customers x 3 products
    assert matrix.loc[1, 101] == 2
    assert matrix.loc[1, 103] == 0  # customer 1 never bought product 103


def test_compute_item_similarity_is_symmetric_with_unit_diagonal(interactions):
    matrix = build_interaction_matrix(interactions)
    similarity = compute_item_similarity(matrix)

    assert similarity.shape == (3, 3)
    for product in similarity.index:
        assert similarity.loc[product, product] == pytest.approx(1.0)
    assert similarity.loc[101, 102] == pytest.approx(similarity.loc[102, 101])


def test_recommend_excludes_already_purchased_products(interactions):
    matrix = build_interaction_matrix(interactions)
    similarity = compute_item_similarity(matrix)

    recommendations = recommend_for_customer(1, matrix, similarity, k=5)

    purchased = {101, 102}
    assert not purchased.intersection(recommendations)
    assert 103 in recommendations  # the only product customer 1 hasn't bought


def test_recommend_unknown_customer_returns_empty_list(interactions):
    matrix = build_interaction_matrix(interactions)
    similarity = compute_item_similarity(matrix)

    assert recommend_for_customer(9999, matrix, similarity) == []


def test_recommend_respects_k_limit(interactions):
    matrix = build_interaction_matrix(interactions)
    similarity = compute_item_similarity(matrix)

    recommendations = recommend_for_customer(1, matrix, similarity, k=1)

    assert len(recommendations) <= 1
