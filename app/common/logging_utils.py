import logging
from .config import config
import os

def setup_logging() -> None:
    """Configure root logging (level and format) without any selective filtering.

    This function intentionally does not attach filters or change levels for
    specific libraries so that all logs (subject to the configured `LOG_LEVEL`)
    are emitted.
    """
    level = getattr(logging, config.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    # Quiet noisy libraries (override with envs if needed)
    kafka_level = getattr(logging, os.getenv("KAFKA_CLIENT_LOG_LEVEL", "ERROR").upper(), logging.ERROR)
    logging.getLogger("kafka").setLevel(kafka_level)
    logging.getLogger("kafka.conn").setLevel(kafka_level)
    logging.getLogger("kafka.client").setLevel(kafka_level)
    logging.getLogger("kafka.coordinator").setLevel(kafka_level)
    logging.getLogger("kafka.producer").setLevel(kafka_level)
    logging.getLogger("kafka.consumer").setLevel(kafka_level)

    pymongo_level = getattr(logging, os.getenv("PYMONGO_LOG_LEVEL", "WARNING").upper(), logging.WARNING)
    logging.getLogger("pymongo").setLevel(pymongo_level)

    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.INFO)  # set to WARNING to hide access lines