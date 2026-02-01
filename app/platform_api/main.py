import logging
import os
from flask import Flask, jsonify

from app.common.config import config
from app.common.logging_utils import setup_logging
from .api import bp as api_bp


setup_logging()
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.register_blueprint(api_bp, url_prefix="/api")


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": config.service_name})

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)
else:
    @app.get("/")
    def root_redirect():
        from flask import redirect
        return redirect("/api/")
