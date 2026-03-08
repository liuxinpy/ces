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
class Record(models.Model):
    """运行记录表"""

    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    plan = models.ForeignKey(
        "testplans.TestPlan",
        verbose_name="测试计划",
        on_delete=models.CASCADE,
        related_name="plan_records",
    )

    all = models.IntegerField("用例总数", help_text="用例总数", blank=True, default=0)
    success = models.IntegerField(
        "成功用例", help_text="成功用例", blank=True, default=0
    )
    fail = models.IntegerField("失败用例", help_text="失败用例", blank=True, default=0)
    error = models.IntegerField("错误用例", help_text="错误用例", blank=True, default=0)
    pass_rate = models.CharField(
        "执行通过率", help_text="执行通过率", max_length=20, blank=True, default=0
    )
    tester = models.CharField("执行者", help_text="执行者", max_length=20, blank=True)
    test_env = models.ForeignKey(
        "projects.TestEnvi",
        on_delete=models.PROTECT,
        verbose_name="测试环境",
        related_name="env_records",
    )
    is_cicd_run = models.BooleanField(
        "是否是CI/CD运行", help_text="是否是CI/CD运行", default=False
    )
    task_id = models.CharField(
        "任务ID", help_text="任务ID", max_length=100, blank=True, default=""
    )
    status = models.CharField(
        help_text="执行状态1", verbose_name="执行状态", max_length=100
    )
    report_url = models.CharField(
        "报告地址", help_text="报告地址", max_length=100, blank=True, default=""
    )
    sonar_url = models.CharField(
        "sonar扫描项目地址",
        help_text="sonar扫描项目地址",
        max_length=100,
        blank=True,
        default="",
    )

    def __str__(self):
        return str(self.id)

    class Meta:
        db_table = "tb_record"
        verbose_name = "运行记录表"
        verbose_name_plural = verbose_name


class Report(models.Model):
    """测试报告"""

    info = models.JSONField(
        "测试报告", help_text="测试报告详细信息", default=dict, blank=True
    )
    record = models.OneToOneField(
        "Record",
        help_text="测试记录",
        verbose_name="测试记录",
        on_delete=models.CASCADE,
    )

    def __str__(self):
        return str(self.id)

    class Meta:
        db_table = "tb_report"
        verbose_name = "报告表"
        verbose_name_plural = verbose_name
