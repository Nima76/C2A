import logging
import os
from flask import Flask, jsonify

from app.common.config import config
from app.common.kafka_utils import start_consumer_thread
from app.common.logging_utils import setup_logging
from .service import map_controls
from concurrent.futures import ThreadPoolExecutor


setup_logging()
logger = logging.getLogger(__name__)

app = Flask(__name__)

MAPPER_WORKERS = int(os.getenv("MAPPER_WORKERS", "4"))
_executor = ThreadPoolExecutor(max_workers=MAPPER_WORKERS)


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": config.service_name})


def _handle_message(msg: dict):
    def _job():
        try:
            out = map_controls(msg)
            if not out or not isinstance(out, dict) or not out.get("job_id"):
                logger.warning(f"Mapper produced no output for message: {msg}")
        except Exception:
            logger.exception(f"Mapper handler error for message: {msg}")

    _executor.submit(_job)

def _start_consumer():
    start_consumer_thread(
        topic=config.kafka.topic_mapper_requests,
        group_id=f"{config.service_name}-group",
        handler=_handle_message,
        name=f"{config.service_name}-consumer",
    )


if __name__ == "__main__":
    _start_consumer()
    logger.info(f"{config.service_name} started")
    port = int(os.getenv("PORT", "8002"))
    app.run(host="0.0.0.0", port=port)
