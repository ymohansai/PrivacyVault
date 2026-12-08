import multiprocessing
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
workers = int(os.environ.get("WEB_CONCURRENCY", max(2, multiprocessing.cpu_count())))
threads = 2
timeout = 60               # uploads are capped at MAX_UPLOAD_BYTES
graceful_timeout = 30
accesslog = "-"
errorlog = "-"
forwarded_allow_ips = "*"  # only safe behind your platform's trusted proxy; also set TRUSTED_PROXY_COUNT
