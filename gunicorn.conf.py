import multiprocessing

# workers = multiprocessing.cpu_count() * 2 + 1  # 配置worker进程为cpu核心的两倍+1
workers = 3
bind = "0.0.0.0:8000"
reload = False  # 调试模式设置为TRUE，每当代码更新时，会自动重启
pidfile = "/tmp/gunicorn.pid"
accesslog = "/data/logs/gunicorn_acess.log"
errorlog = "/data/logs/gunicorn_error.log"
loglevel = "info"  # 日志级别，可以根据需要调整
worker_class = "uvicorn.workers.UvicornWorker"  # 使用 Uvicorn worker 以支持 ASGI


