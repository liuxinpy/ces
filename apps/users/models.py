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

import re

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.exceptions import ValidationError


def validate_mobile(value):
    if not re.match(r"1[3-9]\d{9}", value):
        raise ValidationError("手机号码格式不对")


# Create your models here.
class User(AbstractUser):
    mobile = models.CharField(
        verbose_name="电话号码",
        null=True,
        unique=True,
        blank=True,
        max_length=11,
        error_messages={"unique": "电话号码已注册"},
        validators=[validate_mobile],
    )
    nickname = models.CharField(
        verbose_name="昵称", max_length=20, null=True, blank=True
    )

    def __str__(self):
        return self.username

    class Meta:
        db_table = "tb_user"
        verbose_name = "用户表"
        verbose_name_plural = verbose_name

    REQUIRED_FIELDS = ["mobile"]  # 当通过createsuperuser创建命令会提示输入mobile字段
