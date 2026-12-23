# Gunicorn configuration for production deployment
# Run with: gunicorn -c gunicorn.conf.py app:app

import os
import multiprocessing

# Server socket (honours PORT injected by Render/Railway/Fly when GUNICORN_BIND is unset)
bind = os.environ.get("GUNICORN_BIND") or f"0.0.0.0:{os.environ.get('PORT', '5000')}"
backlog = 2048

# Worker processes — 1 by default keeps memory usage safe on 512 MB free tiers;
# override with GUNICORN_WORKERS on larger hosts.
workers = int(os.environ.get("GUNICORN_WORKERS", 1))
worker_class = os.environ.get("GUNICORN_WORKER_CLASS", "sync")
worker_connections = 1000
# Allow slower LLM / transcription calls to complete without being killed.
timeout = int(os.environ.get("GUNICORN_TIMEOUT", 120))
keepalive = 2

# Restart workers after this many requests (prevents memory leaks)
max_requests = 1000
max_requests_jitter = 50

# Logging
accesslog = os.environ.get("GUNICORN_ACCESS_LOG", "-")
errorlog = os.environ.get("GUNICORN_ERROR_LOG", "-")
loglevel = os.environ.get("GUNICORN_LOG_LEVEL", "info")
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'

# Process naming
proc_name = "airecruit"

# Security
limit_request_fields = 100
limit_request_field_size = 8190
limit_request_line = 4094

# Preload app for better memory usage
preload_app = True

# Graceful shutdown
graceful_timeout = 30
