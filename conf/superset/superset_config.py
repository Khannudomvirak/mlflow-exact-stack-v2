"""Superset settings for the local lakehouse demo.

Kept in a file rather than a dozen SUPERSET__* environment variables: the
metadata URI and the secret key are the only two things that must be right, and
both are read from the environment so nothing secret is committed.
"""

import os

SECRET_KEY = os.environ.get("SUPERSET_SECRET_KEY", "lakehouse-superset-dev-key")

# Superset's own metadata lives in the Postgres the stack already runs. This is
# not the analytics database; the marts Airflow writes are a separate database
# on the same server.
SQLALCHEMY_DATABASE_URI = os.environ.get(
    "SUPERSET_METADATA_URI",
    "postgresql+psycopg2://lakehouse:lakehouse@postgres:5432/superset",
)

# Demo box: one worker, no Redis, no Celery. Charts run on the web process with
# a short timeout, which is all a 2,500-row table needs.
ROW_LIMIT = 5000
SUPERSET_WEBSERVER_TIMEOUT = 120
WTF_CSRF_ENABLED = True
TALISMAN_ENABLED = False
# The dashboard is served over plain HTTP on localhost; a secure cookie would
# never be sent back and every API call after login would 401.
SESSION_COOKIE_SECURE = False
SESSION_COOKIE_SAMESITE = "Lax"
ENABLE_PROXY_FIX = True
