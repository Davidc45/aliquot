import os


class Config: 
    """Base Configuration shared across all environments"""
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get("SECRET_KEY")
    WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET")
    API_KEY = os.environ.get("API_KEY")

    @staticmethod
    def init_app(app):
        """Hook for pre-config setup. Base does nothing"""

class DevelopmentConfig(Config):
    """FAIL-SOFT: Forgiving configuration for local development
       If environment variables are missing, it silently fallbacks
       to local defaults"""
    DEBUG = True
    ENV = "development"

    #Fallback to a local SQLite database if DATABASE_URL isn't set
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "postgresql://localhost:5432/aliquot_dev"
    )

class TestingConfig(Config):
    """Isolated environment configs for running automated tests"""
    DEBUG = True
    TESTING = True

    #Use a separate, isolated postgres database file or an in-memory DB
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql://localhost:5432/aliquot_test"
    )

class ProductionConfig(Config):
    """FAIL-FAST: Strict and brittle configuration for live deployment
    If critical variables are missing, the server will intentionally
    crash on startup"""
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")

    @classmethod
    def init_app(cls, app):
        super().init_app(app)
        required = ["SECRET_KEY", "DATABASE_URL", "WEBHOOK_SECRET"]
        missing = [key for key in required if not os.environ.get(key)]
        if missing:
            raise RuntimeError(
                f"FATAL CRASH: missing required env vars in production: {', '.join(missing)}"
            )

config_mapping = {
     "development" : DevelopmentConfig,
     "testing" : TestingConfig,
     "production" : ProductionConfig
 }