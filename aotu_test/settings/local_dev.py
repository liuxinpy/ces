"""
本地开发环境 - 使用 SQLite
"""
from datetime import timedelta
import pymysql
pymysql.install_as_MySQLdb()

from .dev import *

# 覆盖为本地 SQLite 数据库
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# 移除远程 Redis 配置
CELERY_BROKER_URL = None
CELERY_RESULT_BACKEND = None
