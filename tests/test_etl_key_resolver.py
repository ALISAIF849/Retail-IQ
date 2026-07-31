"""Unit tests for etl.key_resolver.

KeyResolver only hits the database inside refresh()/refresh_sales() — resolve()
itself is pure dict lookup, so it's tested here by populating the cache
directly, with no database required.
"""

from datetime import date

import pytest

from etl.exceptions import DataQualityError
from etl.key_resolver import KeyResolver


def _resolver_with_cache(**caches) -> KeyResolver:
    resolver = KeyResolver(engine=None)
    resolver._caches = caches
    return resolver


def test_date_to_key_matches_yyyymmdd_format():
    assert KeyResolver.date_to_key(date(2025, 6, 15)) == 20250615
    assert KeyResolver.date_to_key(date(2025, 1, 5)) == 20250105


def test_resolve_returns_surrogate_key():
    resolver = _resolver_with_cache(customer={"CUS-001": 42})
    assert resolver.resolve("customer", "CUS-001") == 42


def test_resolve_missing_natural_key_raises_data_quality_error():
    resolver = _resolver_with_cache(product={"PRD-001": 1})
    with pytest.raises(DataQualityError, match="PRD-999"):
        resolver.resolve("product", "PRD-999")


def test_resolve_without_refresh_raises_runtime_error():
    resolver = KeyResolver(engine=None)
    with pytest.raises(RuntimeError):
        resolver.resolve("customer", "CUS-001")


def test_resolve_sale_returns_cached_original_sale():
    resolver = KeyResolver(engine=None)
    resolver._sales_cache = {("SO-0001", 1): {"sales_key": 7, "unit_price": 100.0}}

    sale = resolver.resolve_sale("SO-0001", 1)

    assert sale["sales_key"] == 7


def test_resolve_sale_missing_raises_data_quality_error():
    resolver = KeyResolver(engine=None)
    resolver._sales_cache = {}
    with pytest.raises(DataQualityError, match="SO-9999"):
        resolver.resolve_sale("SO-9999", 1)
