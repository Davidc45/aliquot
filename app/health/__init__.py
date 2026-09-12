# app/health/__init__.py
from flask import Blueprint

# 1. Declare the Blueprint here once
health_bp = Blueprint("health", __name__)

# 2. Import the routes at the bottom so Flask registers them
from app.health import routes as routes
