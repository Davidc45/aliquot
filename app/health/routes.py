# app/health/routes.py
from app.health import health_bp  # Import the blueprint from your __init__.py


# Because you register this blueprint with a prefix in your main app factory,
# setting the route to "/" here means it will map to "/health" in your browser.
@health_bp.route("/", strict_slashes=False)
def health():
    return {"status": "OK"}, 200
