"""Version 1 of the REST API, mounted at ``/api/v1``."""

from flask import Blueprint

from app.api.v1 import health, users

api_v1 = Blueprint("api_v1", __name__)
api_v1.register_blueprint(health.bp)
api_v1.register_blueprint(users.bp)
