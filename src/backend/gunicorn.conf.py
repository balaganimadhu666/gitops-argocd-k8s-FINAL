"""Gunicorn settings. Gunicorn is the production web server inside the container.

Start it with:  gunicorn --config gunicorn.conf.py "app:create_app()"
"""

import os

# Listen on all interfaces so traffic from outside the container can reach it.
bind = f"0.0.0.0:{os.environ.get('PORT', '8080')}"

# One process with several threads. The request counters live in memory, so one
# process keeps them correct. Scaling out is done with more Pods, not more workers.
worker_class = "gthread"
workers = 1
threads = int(os.environ.get("GUNICORN_THREADS", "4"))

# Close the connection after every response. Each new connection can then be
# sent to a different Pod by the Kubernetes Service, which lets the dashboard
# show all Pods instead of sticking to one.
keepalive = 0

# Give in-flight requests time to finish. Kubernetes waits 30 seconds by default
# before it force-kills a Pod, so the grace period stays below that.
timeout = 30
graceful_timeout = 20

# Worker heartbeat files go to memory, so the container's root filesystem can be
# read-only (see securityContext in k8s/deployment.yaml).
worker_tmp_dir = "/dev/shm"

# Gunicorn 25+ can open a control socket for runtime management (the gunicornc
# tool). It needs a writable home folder, and a container has no use for it, so
# it is switched off. Without this line the log shows a "Control server error".
control_socket_disable = True

# Logs go to stdout and stderr, where "kubectl logs" and "docker logs" read them.
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("LOG_LEVEL", "info")
