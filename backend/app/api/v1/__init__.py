"""Version 1 of the REST API, mounted at ``/api/v1``."""

from flask import Blueprint

from app.api.v1 import analyses, github, graph, health, jobs, usage, users

api_v1 = Blueprint("api_v1", __name__)
api_v1.register_blueprint(health.bp)
api_v1.register_blueprint(users.bp)
api_v1.register_blueprint(analyses.bp)
api_v1.register_blueprint(graph.bp)
api_v1.register_blueprint(jobs.bp)
api_v1.register_blueprint(usage.bp)
api_v1.register_blueprint(github.bp)
