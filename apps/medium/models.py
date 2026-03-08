# models.py


from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

from projects.models import Project


class Medium(models.Model):
    GLOBAL_FUNC_TEXT = '''"""
自定义全局工具函数
============================
        """
from apitestengine.core.tools import *'''
    name = models.CharField("媒体名称", max_length=50)
    leader_id = models.ForeignKey(
        "users.User",
        verbose_name="负责人",
        related_name="medium_leaders",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    leader = models.CharField("负责人", max_length=50)
    global_func = models.TextField(
        "全局工具函数", default=GLOBAL_FUNC_TEXT, blank=True, null=True
    )
    project_id = models.OneToOneField(
        "projects.Project", on_delete=models.CASCADE, verbose_name="对应的项目"
    )

    create_time = models.DateTimeField("创建时间", auto_now_add=True)

    # 其他字段根据需求添加

    class Meta:
        app_label = "medium"
        db_table = "tb_medium"
        verbose_name = "配置表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name
