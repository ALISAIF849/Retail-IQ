"""CLI entry point for the RetailIQ ETL pipeline.

Usage:
    python -m etl.run_etl                 # incremental load (default)
    python -m etl.run_etl --full-refresh  # ignore watermarks, reload everything
"""

from __future__ import annotations

import argparse
import logging
import sys

from configs.logging_config import setup_logging
from etl.loader import get_engine
from etl.pipeline import run_all

logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the RetailIQ ETL pipeline.")
    parser.add_argument(
        "--full-refresh",
        action="store_true",
        help=(
            "Ignore watermarks and reload all source rows, "
            "not just those changed since the last run."
        ),
    )
    args = parser.parse_args()

    setup_logging()
    logger.info("Starting RetailIQ ETL run (full_refresh=%s)", args.full_refresh)

    engine = get_engine()
    results = run_all(engine, full_refresh=args.full_refresh)

    logger.info("ETL run summary:")
    for result in results:
        logger.info("  %s", result)

    failures = [r for r in results if r.status == "FAILED"]
    if failures:
        logger.error("%d pipeline(s) failed: %s", len(failures), [r.entity for r in failures])
        return 1

    logger.info("ETL run complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
