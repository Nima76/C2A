import logging
import os
from flask import Flask

from app.common.config import config
from app.common.kafka_utils import start_consumer_thread
from app.common.logging_utils import setup_logging
from .service import parse_standard


setup_logging()
logger = logging.getLogger(__name__)

app = Flask(__name__)


def _handle_message(msg: dict):
    # Detach: only parse and update DB; do not auto-trigger mapper.
    try:
        out = parse_standard(msg)
        if out:
            logger.info(f"Parser produced output")
    except Exception:
        logger.exception("Parser handler error")


def _start_consumer():
    start_consumer_thread(
        topic=config.kafka.topic_parser_requests,
        group_id=f"{config.service_name}-group",
        handler=_handle_message,
        name=f"{config.service_name}",
    )


if __name__ == "__main__":
    _start_consumer()
    logger.info(f"{config.service_name} started")
    port = int(os.getenv("PORT", "8001"))
    app.run(host="0.0.0.0", port=port)
