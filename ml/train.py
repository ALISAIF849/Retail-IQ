"""CLI entry point for training RetailIQ's ML models.

Usage:
    python -m ml.train                              # train all 4 models
    python -m ml.train --model churn                # train just one
    python -m ml.train --as-of-date 2025-07-15       # backtest churn/segmentation from a past date
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime

from configs.logging_config import setup_logging
from etl.loader import get_engine
from ml import churn_prediction, customer_segmentation, demand_forecasting, recommendation_engine
from ml.exceptions import InsufficientDataError

logger = logging.getLogger(__name__)

MODELS = {
    "demand": demand_forecasting,
    "churn": churn_prediction,
    "segmentation": customer_segmentation,
    "recommend": recommendation_engine,
}
# churn/segmentation both key off customer recency, so both accept an
# as_of_date override (see ml/data_access.py's get_customer_behavior) —
# demand forecasting and the recommendation engine use full history
# regardless of "today," so passing as_of_date to them isn't meaningful.
MODELS_ACCEPTING_AS_OF_DATE = {"churn", "segmentation"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Train RetailIQ's ML models.")
    parser.add_argument("--model", choices=[*MODELS, "all"], default="all")
    parser.add_argument(
        "--as-of-date",
        type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(),
        default=None,
        help=(
            "Reference date (YYYY-MM-DD) for churn/segmentation recency calculations. "
            "Defaults to today. Useful for backtesting against older sample data."
        ),
    )
    args = parser.parse_args()

    setup_logging()
    targets = list(MODELS) if args.model == "all" else [args.model]

    logger.info(
        "Starting ML training run: %s (as_of_date=%s)", targets, args.as_of_date or date.today()
    )
    engine = get_engine()

    results = []
    failures = []
    for name in targets:
        logger.info("=== Training %s ===", name)
        try:
            if name in MODELS_ACCEPTING_AS_OF_DATE:
                result = MODELS[name].train(engine, as_of_date=args.as_of_date)
            else:
                result = MODELS[name].train(engine)
            results.append(result)
        except InsufficientDataError as exc:
            logger.warning("Skipped %s: %s", name, exc)
            failures.append((name, str(exc)))

    logger.info("Training run summary:")
    for result in results:
        logger.info("  %s -> %s", result.model_name, result.artifact_path)
    for name, reason in failures:
        logger.info("  %s -> SKIPPED (%s)", name, reason)

    if failures and not results:
        logger.error("Every requested model was skipped — nothing trained.")
        return 1

    logger.info("ML training run complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
