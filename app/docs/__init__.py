# app/docs/__init__.py
from pathlib import Path

from flask import Blueprint, send_from_directory

docs_bp = Blueprint("docs", __name__)

DOCS_DIR = Path(__file__).parent


# Registered with url_prefix="/docs", so this serves both /docs and /docs/.
@docs_bp.route("/", strict_slashes=False)
def swagger_ui():
    return send_from_directory(DOCS_DIR, "swagger.html")


@docs_bp.route("/openapi.json")
def openapi_spec():
    return send_from_directory(DOCS_DIR, "openapi.json")
