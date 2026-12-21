"""The background worker process: queue consumption, the supervisor loop and job handlers.

The lifecycle itself (claim, heartbeat, finish, recover) lives in ``app.application``; this package
is the shell that runs it inside RQ and keeps the sweepers going. Start it with
``python -m app.workers``.
"""
