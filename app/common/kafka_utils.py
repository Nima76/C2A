import json
import logging
import threading
import time
from typing import Any, Callable, Optional

from kafka import KafkaProducer, KafkaConsumer
from kafka.errors import NoBrokersAvailable, KafkaError

from .config import config

logger = logging.getLogger(__name__)


def _retry(build_fn: Callable[[], Any], *, name: str, initial_delay: float = 1.0, max_delay: float = 30.0) -> Any:
    """Retry helper that keeps attempting until success with exponential backoff."""
    delay = initial_delay
    attempt = 0
    while True:
        attempt += 1
        try:
            obj = build_fn()
            if attempt > 1:
                logger.info(f"{name}: connected after {attempt} attempts")
            return obj
        except (NoBrokersAvailable, KafkaError) as e:
            logger.warning(f"{name}: Kafka not ready (attempt {attempt}); retrying in {delay:.1f}s...")
            time.sleep(delay)
            delay = min(max_delay, delay * 2)
        except Exception:
            logger.exception(f"{name}: unexpected error; retrying in {delay:.1f}s...")
            time.sleep(delay)
            delay = min(max_delay, delay * 2)


def create_producer() -> KafkaProducer:
    return _retry(
        lambda: KafkaProducer(
            bootstrap_servers=config.kafka.bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: (k or "").encode("utf-8"),
            acks="all",
            retries=5,
        ),
        name="producer",
    )


def send(producer: KafkaProducer, topic: str, value: Any, key: Optional[str] = None) -> None:
    producer.send(topic, key=key, value=value)
    # Ensure message is flushed promptly; for higher throughput, consider batching without flush here.
    producer.flush()


def start_consumer_thread(
    *,
    topic: str,
    group_id: str,
    handler: Callable[[dict], None],
    name: str,
) -> threading.Thread:
    def _build_consumer() -> KafkaConsumer:
        return KafkaConsumer(
            topic,
            bootstrap_servers=config.kafka.bootstrap_servers,
            group_id=group_id,
            auto_offset_reset="earliest",
            enable_auto_commit=True,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            key_deserializer=lambda k: k.decode("utf-8") if k else None,
        )

    def _loop():
        while True:
            consumer = _retry(_build_consumer, name=f"{name}-consumer")
            logger.info(f"{name}: consuming from {topic}")
            try:
                for msg in consumer:
                    try:
                        handler(msg.value)
                    except Exception:
                        logger.exception(f"{name}: error handling message")
            except Exception:
                logger.exception(f"{name}: consumer crashed; rebuilding in 2s")
                time.sleep(2.0)
                continue

    t = threading.Thread(target=_loop, name=name, daemon=True)
    t.start()
    return t
