"""WSGI entry point.

Development: ``flask --app app.wsgi run``. Container: ``gunicorn app.wsgi:app``.
"""

from app import create_app

app = create_app()
