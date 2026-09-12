# app/__init__.py
import time

from flask import Flask, g


def create_app():
    app = Flask(__name__)

    @app.route("/")
    def index():
        return "WELCOME TO THE HOME PAGE THIS IS ALL THE FRONTEND WE HAVE FOR NOW"

    @app.before_request
    def start_timer():
        g.start_time = time.time()

    @app.after_request
    def add_response_time_header(response):
        elapsed_ms = (time.time() - g.start_time) * 1000
        response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
        return response

    from app.health.routes import health_bp
    from app.samples.routes import samples_bp
    app.register_blueprint(health_bp, url_prefix="/health")
    app.register_blueprint(samples_bp, url_prefix="/samples")

    return app