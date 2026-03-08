import os
from celery import Celery

from django.conf import settings

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "aotu_test.settings")

app = Celery("aotu_test")
app.config_from_object("django.conf:settings", namespace="CELERY")

# 确保任务在重启时不会丢失
app.conf.task_acks_late = True
# 调整任务预取设置
app.conf.worker_prefetch_multiplier = 4
app.conf.worker_concurrency = 8

# 使用 celery-once 进行任务去重
app.conf.ONCE = {
    'backend': 'celery_once.backends.Redis',
    'settings': {
        'url': settings.CELERY_BROKER_URL,
        'default_timeout': 60 * 60
    }
}

# 使用 django-celery-beat 持久化 Celery Beat 状态
app.conf.beat_scheduler = 'django_celery_beat.schedulers:DatabaseScheduler'

app.autodiscover_tasks()
