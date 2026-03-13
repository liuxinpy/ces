"""
============================
Project: HttpTest
Author:益世界- 弗拉格
Time:2023/6/19 14:02
E-mail:fulage@ewan.cn
Company:益世界
Site: https://www.yiworld.com/
============================
"""

# 开发环境
from datetime import timedelta

from .base import *

print("本地环境")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": "qa_platform",  # 注意是下划线，不是连字符
        "USER": "root",
        "PASSWORD": "pythonvip",
        "HOST": "localhost",
        "PORT": "3306",
    }
}
# jwt配置
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=5000),  # token过期时间
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),  # 刷新token过期时间
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),  # 需要身份验证的视图将接受的授权头类型。
    "AUTH_HEADER_NAME": "HTTP_AUTHORIZATION",  # 用于身份验证的授权头名称。HTTP_xxxx 请求头则为xxxx
}
# cors的配置
CORS_ALLOW_ALL_ORIGINS = True
# celery的配置

CELERY_BROKER_URL = "redis://127.0.0.1:6379/7"
CELERY_RESULT_BACKEND = "redis://127.0.0.1:6379/8"
# 飞书secret
FEISHU_SE = "j6id0ggmXf2p5DGhbSys3c"
FEISHU_URL = (
    "https://open.feishu.cn/open-apis/bot/v2/hook/3a9d054e-0c74-46f8-834c-119355a6293d"
)

MOCK_URI = "http://dev-qa-platform.ewan.cn"
APP_SECRET = "4uqI8NZONmjZNPBzAHvDqdz0Lvb6MolR"

FEISHU_HOST = "https://open.feishu.cn"
APP_ID = "cli_a5df1565a0ba500c"
