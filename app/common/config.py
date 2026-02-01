import os
from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class LLMConfig:
    enabled: bool = os.getenv("USE_LLM", "false").lower() in ("1", "true", "yes")
    # Default to a local endpoint to avoid accidental calls to remote/untrusted hosts
    model_url: str = os.getenv("MODEL_URL", "http://localhost:11434/api/generate")
    model: str = os.getenv("LLM_MODEL", "gemma3:1b")

@dataclass
class ControlConfig:
    control_framework: str = os.getenv("CONTROL_FRAMEWORK", "NIST 800-53")
    control_framework_version: str = os.getenv("CONTROL_FRAMEWORK_VERSION", "rev5")
	
@dataclass
class KafkaConfig:
    bootstrap_servers: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    topic_parser_requests: str = os.getenv("TOPIC_PARSER_REQUESTS", "parser.requests")
    topic_mapper_requests: str = os.getenv("TOPIC_MAPPER_REQUESTS", "mapper.requests")
    topic_connector_requests: str = os.getenv("TOPIC_CONNECTOR_REQUESTS", "connector.requests")
    topic_platform_events: str = os.getenv("TOPIC_PLATFORM_EVENTS", "platform.events")


@dataclass
class CalderaConfig:
    base_url: Optional[str] = os.getenv("CALDERA_BASE_URL")
    api_key: Optional[str] = os.getenv("CALDERA_API_KEY")
    verify_ssl: bool = os.getenv("CALDERA_VERIFY_SSL", "false").lower() in ("1", "true", "yes")
    api_key_red: Optional[str] = os.getenv("CALDERA_API_KEY_RED")


@dataclass
class ServiceConfig:
    service_name: str = os.getenv("SERVICE_NAME", "unknown")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    kafka: KafkaConfig = field(default_factory=KafkaConfig)
    caldera: CalderaConfig = field(default_factory=CalderaConfig)
    # Base URL for the connector service HTTP API (internal Docker DNS by default)
    connector_base_url: str = os.getenv("CONNECTOR_BASE_URL", "http://connector:8003")
    mongo_uri: str = os.getenv("MONGO_URI", "mongodb://mongo:27017")
    mongo_db: str = os.getenv("MONGO_DB", "pride")
    mongo_jobs_collection: str = os.getenv("MONGO_JOBS_COLLECTION", "jobs")
    llm: LLMConfig = field(default_factory=LLMConfig)
    control: ControlConfig = field(default_factory=ControlConfig)

@dataclass
class AuthConfig:
    issuer: Optional[str] = os.getenv("AUTH_ISSUER")
    audience: Optional[str] = os.getenv("AUTH_AUDIENCE")
    jwks_url: Optional[str] = os.getenv("AUTH_JWKS_URL")
    enabled: bool = os.getenv("AUTH_ENABLED", "false").lower() in ("1","true","yes")
    api_keys: List[str] = field(default_factory=lambda: [k.strip() for k in os.getenv("API_KEYS", "").split(",") if k.strip()])
    api_key_header: str = os.getenv("API_KEY_HEADER", "X-API-KEY")

ServiceConfig.auth = AuthConfig()  # attach dynamically to avoid changing existing instantiation


config = ServiceConfig()
