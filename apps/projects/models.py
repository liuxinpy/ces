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

from django.utils import timezone

from django.db import models

from reports.models import Record


# Create your models here.


class InterfaceModule(models.Model):
    name = models.CharField("模块名称", max_length=255, help_text="管理接口的模块层级")
    project = models.ForeignKey("Project", verbose_name="项目实例", help_text="外键关联的项目实例",
                                on_delete=models.CASCADE, related_name="project_module",null=True,blank=True)
    create_user_name = models.CharField("创建人", help_text="记录创建人字段", max_length=255, default='')
    update_user_name = models.CharField("修改人", help_text="记录创建人字段", max_length=255, default='')
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)

    class Meta:
        db_table = "tb_InterfaceModule"
        verbose_name = "模块表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

class Project(models.Model):
    """项目表"""

    name = models.CharField("项目名称", max_length=100, help_text="项目名称")
    leader = models.CharField("项目负责人", max_length=20, help_text="项目负责人")
    git_url = models.JSONField(
        "git地址", default=list, null=True, blank=True, help_text="git地址"
    )
    jenkins_pro_name = models.JSONField(
        "jenkins项目名称",
        null=True,
        blank=True,
        help_text="jenkins项目名",
        default=list,
    )
    is_related_medium = models.BooleanField("是否关联媒体", default=False)
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)

    class Meta:
        db_table = "tb_project"
        verbose_name = "项目表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

    def info(self):
        return [
            {"name": "执行环境", "value": self.test_envis.count()},
            {"name": "测试场景", "value": self.test_scenes.count()},
            {"name": "执行计划", "value": self.test_plans.count()},
            {"name": "接口数量", "value": self.interfaces.count()},
            {"name": "定时任务", "value": self.crontab_tasks.count()},
            {
                "name": "执行记录",
                "value": Record.objects.filter(plan__project=self).count(),
            },
        ]

    def bugs(self):
        return [
            {
                "name": "未处理bug",
                "value": self.project_bugs.filter(status="未处理").count(),
            },
            {
                "name": "处理中bug",
                "value": self.project_bugs.filter(status="处理中").count(),
            },
            {
                "name": "处理完bug",
                "value": self.project_bugs.filter(status="处理完").count(),
            },
            {
                "name": "无效bug",
                "value": self.project_bugs.filter(status="无效BUG").count(),
            },
        ]


class TestEnvi(models.Model):
    """环境表"""

    GLOBAL_FUNC_TEXT = '''"""
自定义全局工具函数
============================
"""
from apitestengine.core.tools import *'''
    project = models.ForeignKey(
        "Project",
        verbose_name="项目ID",
        help_text="项目ID",
        on_delete=models.CASCADE,
        related_name="test_envis",
    )
    name = models.CharField("环境名称", max_length=150, help_text="环境名称")
    host = models.CharField(
        "base_url地址", max_length=150, help_text="base_url地址", blank=True
    )
    headers = models.JSONField("全局请求头", default=dict, null=True, blank=True)
    global_variable = models.JSONField(
        "全局变量", default=dict, null=True, blank=True, help_text="全局变量"
    )
    debug_global_variable = models.JSONField(
        "debug模式全局变量",
        default=dict,
        null=True,
        blank=True,
        help_text="debug模式全局变量",
    )
    db = models.JSONField(
        "数据库配置", default=list, blank=True, null=True, help_text="数据库配置"
    )
    global_func = models.TextField(
        "全局工具函数", default=GLOBAL_FUNC_TEXT, blank=True, null=True
    )

    class Meta:
        db_table = "tb_test_envi"
        verbose_name = "测试环境表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class InterFace(models.Model):
    """接口表"""

    CHOICE = [("1", "项目接口"), ("2", "第三方接口")]
    project = models.ForeignKey(
        "Project",
        verbose_name="项目ID",
        help_text="项目ID",
        on_delete=models.CASCADE,
        related_name="interfaces",
    )
    module = models.ForeignKey(
        "projects.InterfaceModule",
        verbose_name="模块实例",
        help_text="外键关联的模块实例",
        on_delete=models.CASCADE,
        related_name="interfaces",
        null=True,
        blank=True
    )
    name = models.CharField("接口名称", max_length=100, help_text="接口名称")
    method = models.CharField("请求方法", max_length=50, help_text="接口的请求方法")
    url = models.CharField("请求路径", max_length=100, help_text="接口的请求路径")
    type = models.CharField(
        "接口类型", choices=CHOICE, help_text="接口类型", default="1", max_length=50
    )
    create_user_name = models.CharField("创建人", help_text="记录创建人字段", max_length=255, default='')
    update_user_name = models.CharField("修改人", help_text="记录创建人字段", max_length=255, default='')
    create_time = models.DateTimeField("创建时间", auto_now_add=True, null=True, blank=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)

    class Meta:
        db_table = "tb_interface"
        verbose_name = "接口表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

    def steps(self):
        return [item for item in self.teststep_set.values("id", "title")]



