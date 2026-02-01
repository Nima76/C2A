import logging
import os
from flask import Flask, jsonify, request

from app.common.config import config
from app.common.kafka_utils import start_consumer_thread
from app.common.logging_utils import setup_logging
from .service import handle_kafka_message
from .caldera_client import CalderaClient


setup_logging()
logger = logging.getLogger(__name__)

app = Flask(__name__)


# @app.get("/health")
# def health():
#     return jsonify({"status": "ok", "service": config.service_name, "mode": "connector"})

# @app.get("/caldera/agents")
# def caldera_agents():
#     cal = CalderaClient()
#     return jsonify(cal.list_agents())

# @app.get("/caldera/abilities")
# def caldera_abilities():
#     cal = CalderaClient()
#     items = cal.list_abilities() or []
#     tech = (request.args.get("technique_id") or "").strip()
#     q = (request.args.get("q") or "").strip().lower()
#     if tech:
#         items = [ab for ab in items if (ab.get("technique_id") or ab.get("technique")) == tech]
#     if q:
#         def _match(ab):
#             return (
#                 q in (ab.get("name") or "").lower()
#                 or q in (ab.get("description") or "").lower()
#                 or q in (ab.get("ability_id") or ab.get("id") or "").lower()
#             )
#         items = [ab for ab in items if _match(ab)]
#     return jsonify(items)

# @app.get("/caldera/ability/<ability_id>")
# def caldera_ability_get(ability_id: str):
#     cal = CalderaClient()
#     ab = cal.get_ability(ability_id)
#     if not ab:
#         return jsonify({"error": "not_found"}), 404
#     return jsonify(ab)

@app.post("/caldera/ability")
def caldera_ability_create():
    payload = request.get_json(force=True, silent=True) or {}
    cal = CalderaClient()
    abid = cal.create_ability(payload)
    if not abid:
        return jsonify({"error": "create_failed"}), 500
    return jsonify({"ability_id": abid})

@app.patch("/caldera/ability/<ability_id>")
def caldera_ability_patch(ability_id: str):
    body = request.get_json(force=True, silent=True) or {}
    executor = body.get("executor")
    command = body.get("command")
    platform = body.get("platform")
    if not executor or not command:
        return jsonify({"error": "executor_and_command_required"}), 400
    cal = CalderaClient()
    result = cal.update_ability_executor_command(
        ability_id=ability_id,
        executor=executor,
        platform=platform,
        command=command,
    )
    status = 200 if result.get("ok") else 500
    return jsonify(result), status

@app.get("/caldera/planners")
def caldera_planners():
    cal = CalderaClient()
    return jsonify(cal.list_planners())

@app.get("/caldera/sources")
def caldera_sources():
    cal = CalderaClient()
    return jsonify(cal.list_sources())

@app.get("/caldera/objectives")
def caldera_objectives():
    cal = CalderaClient()
    return jsonify(cal.list_objectives())

def _start_consumer():
    start_consumer_thread(
        topic=config.kafka.topic_connector_requests,
        group_id=f"{config.service_name}-group",
        handler=handle_kafka_message,
        name=f"{config.service_name}-consumer",
    )

if __name__ == "__main__":
    _start_consumer()
    logger.info(f"{config.service_name} started")
    port = int(os.getenv("PORT", "8003"))
    app.run(host="0.0.0.0", port=port)
