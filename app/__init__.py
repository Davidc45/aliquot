# app/__init__.py
import os
import time

from flask import Flask, g, jsonify, redirect, url_for

from app.config import config_mapping
from app.errors import APIError
from app.extensions import db, migrate
from app.integrations.webhooks import webhooks_bp


def create_app(config_name=None):

    if not config_name:
        config_name = os.environ.get("FLASK_ENV", "development")

    app = Flask(__name__)

    selected_config = config_mapping[config_name]

    app.config.from_object(selected_config)

    selected_config.init_app(app)

    db.init_app(app)

    from app.orders.models import Customer, KitOrder
    from app.samples.models import CustodyEvent, Sample
    from app.storage.models import StorageLocation


    migrate.init_app(app,db)

    @app.route("/")
    def index():
        return redirect(url_for("docs.swagger_ui"))

    @app.before_request
    def start_timer():
        g.start_time = time.time()

    @app.after_request
    def add_response_time_header(response):
        elapsed_ms = (time.time() - g.start_time) * 1000
        response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
        return response


    from app.docs import docs_bp
    from app.health.routes import health_bp
    from app.samples.routes import samples_bp
    app.register_blueprint(docs_bp, url_prefix="/docs")
    app.register_blueprint(health_bp, url_prefix="/health")
    app.register_blueprint(samples_bp, url_prefix="/api/v1/samples")
    app.register_blueprint(webhooks_bp, url_prefix="/api/v1/webhooks")

    @app.errorhandler(APIError)
    def handle_api_error(error):
        return jsonify(error.to_dict()), error.status_code

    return app