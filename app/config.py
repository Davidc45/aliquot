import os


class Config: 
    """Base Configuration shared across all environments"""
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get("SECRET_KEY")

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
    # ensure a secret key is set 
    if not Config.SECRET_KEY:
        raise RuntimeError("FATAL CRASH: SECRET_KEY environment var is missing in prod")
    # ensure a database string is explicitly provided
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
    if not SQLALCHEMY_DATABASE_URI:
        raise RuntimeError("FATAL CRASH: DATABASE_URL environment variable is missing in Production!")


config_mapping = {
     "development" : DevelopmentConfig,
     "testing" : TestingConfig,
     "production" : ProductionConfig
 }