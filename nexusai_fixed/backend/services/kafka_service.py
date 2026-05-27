"""
Kafka Streaming Layer
Uses kafka-python to produce/consume research papers in real-time.
Gracefully falls back to in-memory simulation if Kafka is unavailable.
"""
import json
import time
import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

KAFKA_BOOTSTRAP = "localhost:9092"
TOPIC = "research_papers"
GROUP_ID = "nexusai-consumers"

# In-memory fallback buffer (used when Kafka is unavailable)
_fallback_buffer: List[Dict] = []


def _check_kafka_available(timeout: int = 5) -> bool:
    """Quick check if Kafka broker is reachable."""
    try:
        from kafka import KafkaAdminClient
        admin = KafkaAdminClient(
            bootstrap_servers=KAFKA_BOOTSTRAP,
            client_id="nexusai-health-check",
            request_timeout_ms=timeout * 1000,
        )
        admin.close()
        return True
    except Exception as e:
        logger.debug(f"Kafka not available: {e}")
        return False


def wait_for_kafka(timeout: int = 45) -> bool:
    """Wait until Kafka broker is available."""
    print(f"Waiting for Kafka broker at {KAFKA_BOOTSTRAP}...")
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _check_kafka_available(timeout=3):
            print("Kafka broker is ready")
            return True
        time.sleep(2)
    print(f"Kafka broker not available after {timeout}s - will use in-memory fallback")
    return False


def ensure_topic_exists() -> bool:
    """Create Kafka topic if it doesn't exist."""
    try:
        from kafka import KafkaAdminClient
        from kafka.admin import NewTopic
        from kafka.errors import TopicAlreadyExistsError
        admin = KafkaAdminClient(bootstrap_servers=KAFKA_BOOTSTRAP, client_id="nexusai-admin")
        topic = NewTopic(name=TOPIC, num_partitions=3, replication_factor=1)
        try:
            admin.create_topics([topic], validate_only=False)
            print(f"Kafka topic '{TOPIC}' created (3 partitions)")
        except TopicAlreadyExistsError:
            print(f"Kafka topic '{TOPIC}' already exists")
        admin.close()
        return True
    except Exception as e:
        print(f"Topic creation warning: {e}")
        return False


def push_to_kafka(papers: List[Dict]) -> None:
    """
    Push research papers to Kafka topic.
    Falls back to in-memory buffer if Kafka is unavailable - pipeline continues normally.
    """
    global _fallback_buffer
    # Always store in fallback buffer so consume can use it if needed
    _fallback_buffer = list(papers)

    if not _check_kafka_available(timeout=5):
        print(f"Kafka unavailable - buffering {len(papers)} papers in memory (pipeline continues)")
        return

    ensure_topic_exists()
    try:
        from kafka import KafkaProducer
        producer = KafkaProducer(
            bootstrap_servers=KAFKA_BOOTSTRAP,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            acks="all",
            retries=3,
            linger_ms=10,
            batch_size=16384,
            compression_type="gzip",
        )
        futures = []
        for i, paper in enumerate(papers):
            key = str(paper.get("id", f"paper_{i}"))
            future = producer.send(TOPIC, key=key, value=paper)
            futures.append(future)
            if (i + 1) % 10 == 0:
                print(f"  Streamed {i+1}/{len(papers)} papers to Kafka...")
        producer.flush()
        errors = 0
        for f in futures:
            try:
                f.get(timeout=10)
            except Exception as e:
                errors += 1
                logger.warning(f"Delivery error: {e}")
        producer.close()
        print(f"Pushed {len(papers) - errors}/{len(papers)} papers to Kafka topic '{TOPIC}'")
    except Exception as e:
        print(f"Kafka push failed ({e}) - papers already buffered in memory, pipeline continues")


def consume_from_kafka(timeout_ms: int = 8000) -> List[Dict]:
    """
    Consume all available papers from Kafka topic.
    Returns in-memory buffer if Kafka is unavailable.
    """
    global _fallback_buffer

    if not _check_kafka_available(timeout=3):
        print(f"Kafka unavailable - returning {len(_fallback_buffer)} buffered papers")
        return list(_fallback_buffer)

    try:
        from kafka import KafkaConsumer
        consumer = KafkaConsumer(
            TOPIC,
            bootstrap_servers=KAFKA_BOOTSTRAP,
            group_id=GROUP_ID,
            auto_offset_reset="earliest",
            enable_auto_commit=True,
            value_deserializer=lambda x: json.loads(x.decode("utf-8")),
            consumer_timeout_ms=timeout_ms,
            max_poll_records=500,
            fetch_max_bytes=52428800,
            session_timeout_ms=30000,
        )
        papers = []
        try:
            for message in consumer:
                papers.append(message.value)
        except Exception as e:
            logger.debug(f"Consumer finished: {e}")
        finally:
            consumer.close()
        print(f"Consumed {len(papers)} messages from Kafka topic '{TOPIC}'")
        # If Kafka returned empty, fall back to buffer
        if not papers and _fallback_buffer:
            print(f"Kafka returned 0 messages - returning {len(_fallback_buffer)} buffered papers")
            return list(_fallback_buffer)
        return papers
    except Exception as e:
        print(f"Kafka consume failed ({e}) - returning {len(_fallback_buffer)} buffered papers")
        return list(_fallback_buffer)


def stream_papers_realtime(callback, max_papers: int = 100, timeout_ms: int = 10000):
    """Real-time streaming consumer with fallback."""
    global _fallback_buffer
    if not _check_kafka_available(timeout=3):
        for paper in _fallback_buffer[:max_papers]:
            callback(paper)
        return min(len(_fallback_buffer), max_papers)
    try:
        from kafka import KafkaConsumer
        consumer = KafkaConsumer(
            TOPIC,
            bootstrap_servers=KAFKA_BOOTSTRAP,
            group_id=f"{GROUP_ID}-stream",
            auto_offset_reset="latest",
            enable_auto_commit=True,
            value_deserializer=lambda x: json.loads(x.decode("utf-8")),
            consumer_timeout_ms=timeout_ms,
        )
        count = 0
        try:
            for message in consumer:
                callback(message.value)
                count += 1
                if count >= max_papers:
                    break
        finally:
            consumer.close()
        return count
    except Exception as e:
        print(f"Realtime stream failed ({e}), falling back to buffer")
        for paper in _fallback_buffer[:max_papers]:
            callback(paper)
        return min(len(_fallback_buffer), max_papers)


def kafka_health() -> dict:
    """Returns Kafka broker health status."""
    try:
        from kafka import KafkaAdminClient
        admin = KafkaAdminClient(bootstrap_servers=KAFKA_BOOTSTRAP, client_id="nexusai-health")
        topics = admin.list_topics()
        admin.close()
        return {
            "status": "healthy",
            "broker": KAFKA_BOOTSTRAP,
            "topics": list(topics),
            "target_topic": TOPIC,
            "topic_exists": TOPIC in topics,
        }
    except Exception as e:
        return {
            "status": "unavailable",
            "broker": KAFKA_BOOTSTRAP,
            "error": str(e),
            "note": "Pipeline uses in-memory fallback - results are unaffected",
        }
