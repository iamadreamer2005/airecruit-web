# Gunicorn configuration for production deployment
# Run with: gunicorn -c gunicorn.conf.py app:app

import os
import multiprocessing

# Server socket (honours PORT injected by Render/Railway/Fly when GUNICORN_BIND is unset)
bind = os.environ.get("GUNICORN_BIND") or f"0.0.0.0:{os.environ.get('PORT', '5000')}"
backlog = 2048

# Worker processes
workers = int(os.environ.get("GUNICORN_WORKERS", min(2, multiprocessing.cpu_count() or 1)))
worker_class = os.environ.get("GUNICORN_WORKER_CLASS", "sync")
worker_connections = 1000
timeout = 30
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

def when_ready(server):
    server.log.info("AIRecruit server ready. Listening on %s", bind)

def worker_int(worker):
    worker.log.info("Worker %d received INT signal", worker.pid)

def pre_fork(server, worker):
    server.log.info("Pre-fork: worker %d", worker.pid)

def post_fork(server, worker):
    server.log.info("Post-fork: worker %d", worker.pid)