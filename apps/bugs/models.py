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

from django.db import models


# Create your models here.
class Bugs(models.Model):
    CHOICE = [
        ("未处理", "未处理"),
        ("处理中", "处理中"),
        ("处理完", "处理完"),
        ("无效BUG", "无效BUG"),
    ]
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        verbose_name="关联的项目",
        related_name="project_bugs",
    )
    interface = models.ForeignKey(
        "projects.InterFace",
        on_delete=models.CASCADE,
        verbose_name="关联的接口",
        related_name="project_interfaces",
    )
    plan = models.ForeignKey(
        "testplans.TestPlan",
        on_delete= models.CASCADE,
        verbose_name="关联的测试计划",
        related_name="plan_bugs",
        blank=True,
        null=True
    )
    info = models.JSONField("测试报告", default=dict, blank=True)
    desc = models.TextField("bug描述", max_length=3000, blank=True, help_text="bug描述")
    status = models.CharField("bug状态", choices=CHOICE, default="1", max_length=40)
    user = models.CharField("提交人", max_length=50, blank=True)
    create_time = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "tb_bugs"
        verbose_name = "bug表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.desc


class BugsHandle(models.Model):
    bugs = models.ForeignKey(
        "Bugs",
        on_delete=models.CASCADE,
        related_name="handles",
        verbose_name="关联的bug",
    )
    handle = models.TextField("处理操作", blank=True)
    update_user = models.CharField("操作人", blank=True, max_length=50)
    create_time = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "tb_bug_handle"
        verbose_name = "bug操作表"
        verbose_name_plural = verbose_name
