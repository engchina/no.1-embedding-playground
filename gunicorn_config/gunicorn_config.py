"""Gunicorn configuration - same pattern as reference."""

import os

bind = os.environ.get("GUNICORN_BIND", "0.0.0.0:5001")
workers = 2
worker_class = "gevent"
timeout = 300
keepalive = 5
accesslog = "-"
errorlog = "-"
loglevel = "info"
