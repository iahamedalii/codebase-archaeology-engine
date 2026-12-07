"""Gunicorn settings for the container image (ADR-0010).

Gunicorn reads this file before it imports the application, which is the one place that may look at
platform-provided variables. ``app.config.Settings`` stays the only reader of ``CAE_*`` values.
"""

import os

# Hosts such as Render tell the process which port to bind through PORT; 8000 is the local default.
# A container must listen on all interfaces to be reachable through the platform's proxy.
bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
# Free-tier instances have 512 MB of RAM; two synchronous workers fit comfortably.
workers = int(os.environ.get("CAE_WEB_WORKERS", "2"))
accesslog = "-"

# Gunicorn 25.1+ opens a management "control socket" (for the `gunicornc` tool) under
# $XDG_RUNTIME_DIR or $HOME/.gunicorn. We never use it, and the container's non-root user
# deliberately has no home directory (`useradd --no-create-home`), so it logged
# "Control server error: [Errno 13] Permission denied: '/home/cae'" at startup. Disabling it removes
# the need for any writable directory and one unused local management endpoint (ADR-0010).
control_socket_disable = True

# Render exposes the deployed commit as RENDER_GIT_COMMIT. Surface it as the API's own setting so
# /api/v1/health can report it, unless an explicit CAE_BUILD_COMMIT was given.
if not os.environ.get("CAE_BUILD_COMMIT") and os.environ.get("RENDER_GIT_COMMIT"):
    os.environ["CAE_BUILD_COMMIT"] = os.environ["RENDER_GIT_COMMIT"]
