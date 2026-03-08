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

import json
from datetime import datetime
import logging

from croniter import croniter
from django.db import models, transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from django_celery_beat.models import PeriodicTask, CrontabSchedule

# Create your models here.
SETUP_SCRIPT = """# 前置脚本(python):
# global_tools:全局工具函数
# data:用例数据 
# env: 局部环境
# ENV: 全局环境
# db: 数据库操作对象
"""

TEARDOWN_SCRIPT = """# 后置脚本(python):
# global_tools:全局工具函数
# data:用例数据 
# response:响应对象response 
# env: 局部环境
# ENV: 全局环境
# db: 数据库操作对象
"""

django_logging = logging.getLogger("django")


class TestStep(models.Model):
    """测试用例表"""

    title = models.CharField("测试用例名称", max_length=200, help_text="测试用例")
    interface = models.ForeignKey(
        "projects.InterFace", verbose_name="所属接口", on_delete=models.CASCADE
    )
    request = models.JSONField("请求参数", default=dict, blank=True)
    headers = models.JSONField("请求头", default=dict, blank=True)
    file = models.JSONField("上传文件参数", default=list, blank=True)
    setup_script = models.TextField("前置脚本", default=SETUP_SCRIPT, blank=True)
    teardown_script = models.TextField("后置脚本", default=TEARDOWN_SCRIPT, blank=True)
    create_user_name = models.CharField("创建人", help_text="记录创建人字段", max_length=255, default='')
    update_user_name = models.CharField("修改人", help_text="记录创建人字段", max_length=255, default='')
    create_time = models.DateTimeField("创建时间", auto_now_add=True, null=True, blank=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)

    class Meta:
        db_table = "tb_test_step"
        verbose_name = "测试用例表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.title


class TestScene(models.Model):
    """测试场景表"""

    name = models.CharField("测试场景", max_length=100, help_text="测试场景")
    steps = models.ManyToManyField(
        "TestStep", verbose_name="测试用例ID", through="TestSceneData"
    )
    project = models.ForeignKey(
        "projects.Project",
        verbose_name="项目ID",
        on_delete=models.PROTECT,
        related_name="test_scenes",
    )
    create_user_name = models.CharField("创建人", help_text="记录创建人字段", max_length=255, default='')
    update_user_name = models.CharField("修改人", help_text="记录创建人字段", max_length=255, default='')
    create_time = models.DateTimeField("创建时间", auto_now_add=True, null=True, blank=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)

    class Meta:
        db_table = "tb_test_scene"
        verbose_name = "测试场景表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

    # def step(self):
    #     return [{'id': item.id, 'title': item.title} for item in self.steps.all()]


class TestSceneData(models.Model):
    step = models.ForeignKey(
        "TestStep", on_delete=models.CASCADE, verbose_name="测试用例ID"
    )
    scene = models.ForeignKey(
        "TestScene", on_delete=models.PROTECT, verbose_name="场景ID"
    )
    sort = models.IntegerField("执行顺序", blank=True, default=0)

    class Meta:
        db_table = "tb_scene_data"
        verbose_name = "场景步骤"
        verbose_name_plural = verbose_name

    def __str__(self):
        return str(self.id)


class TestPlan(models.Model):
    scenes = models.ManyToManyField(
        "TestScene", verbose_name="包含的测试场景", blank=True
    )
    project = models.ForeignKey(
        "projects.Project",
        verbose_name="项目ID",
        on_delete=models.PROTECT,
        related_name="test_plans",
    )
    name = models.CharField("测试计划名称", max_length=100, help_text="测试计划名称")

    create_time = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "tb_test_plan"
        verbose_name = "测试计划"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class UploadFile(models.Model):
    file = models.FileField("文件", help_text="文件")
    info = models.JSONField("数据", help_text="数据", default=list, blank=True)

    def __str__(self):
        return self.file.name

    class Meta:
        db_table = "tb_upload_file"
        verbose_name = "上传文件"
        verbose_name_plural = verbose_name


class CrontabTask(models.Model):
    name = models.CharField("定时任务名称", max_length=100)
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        verbose_name="相关项目",
        related_name="crontab_tasks",
    )
    plan = models.ForeignKey(
        "TestPlan", on_delete=models.PROTECT, verbose_name="相关计划"
    )
    env = models.ForeignKey(
        "projects.TestEnvi", on_delete=models.PROTECT, verbose_name="相关测试环境"
    )
    rule = models.CharField("定时任务规则", max_length=80, default="* * * * *")
    tester = models.CharField("测试人", max_length=50, blank=True)
    status = models.BooleanField("是否开启", default=False)
    feishu_host = models.CharField(
        "飞书机器人webhook", max_length=200, blank=True, null=True, default=""
    )
    feishu_key = models.CharField(
        "飞书机器人key", max_length=200, blank=True, null=True, default=""
    )
    plan_args = models.CharField(
        "定时任务其他参数", max_length=500, blank=True, null=True, default=""
    )
    is_open_feishu_report = models.BooleanField("是否开启飞书通知", default=False)
    task = models.CharField(
        "注册的任务", max_length=100, default="testplans.tasks.run_crontab_test_plan"
    )
    create_time = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "tb_crontab_task"
        verbose_name = "定时任务"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

    # 当创建一个CrontabTask的对象时，需要同步创建一个PeriodicTask对象
    # 当修改一个CrontabTask的对象时，需要同步修改对应的PeriodicTask对象
    # 当删除一个CrontabTask的对象时，需要同步删除对应的PeriodicTask对象
    # 可以再两个地方去实现
    # 1. 在视图中
    # 2. 在模型中

    def clean(self):
        # 验证 cron 表达式是否有效
        if not croniter.is_valid(self.rule):
            raise ValidationError({"rule": "无效的cron表达式"})

    def save(self, *args, **kwargs):
        try:
            self.clean()
            with transaction.atomic():
                super().save(*args, **kwargs)
                self.save_or_create_PeriodicTask()
        except ValidationError as e:
            raise e
        except Exception as e:
            logging.error(f"Error saving CrontabTask: {e}")
            raise ValidationError("新建定时任务失败，请稍后尝试")

    def delete(self, *args, **kwargs):
        try:
            with transaction.atomic():
                self.delete_PeriodicTask()
                super().delete(*args, **kwargs)

        except:
            raise ValidationError("删除定时任务失败，请稍后尝试")

    def save_or_create_PeriodicTask(self):
        queryset = PeriodicTask.objects.filter(name=self.id)
        feishu_config = (
            None
            if not self.is_open_feishu_report
            else {
                "feishu_host": self.feishu_host,
                "feishu_key": self.feishu_key,
                "plan_args": self.plan_args,
            }
        )
        django_logging.info("feishu_config:{}".format(feishu_config))
        kwargs = json.dumps(
            {
                "env_id": self.env.id,
                "pk": self.plan.id,
                "tester": self.tester,
                "feishu_config": feishu_config,
            }
        )
        if queryset:
            task = queryset.first()
            task.crontab = self.get_crontab()
            task.enabled = self.status
            task.kwargs = kwargs
            task.save()
        else:
            PeriodicTask.objects.create(
                name=self.id,
                task=self.task,
                crontab=self.get_crontab(),
                kwargs=kwargs,
                enabled=self.status,
            )

    def delete_PeriodicTask(self):
        queryset = PeriodicTask.objects.filter(name=self.id)
        if queryset:
            queryset.first().delete()

    def get_crontab(self):
        crontab = self.rule.split(" ")
        crontab_dict = {
            "minute": crontab[0],
            "hour": crontab[1],
            "day_of_week": crontab[2],
            "day_of_month": crontab[3],
            "month_of_year": crontab[4],
        }
        queryset = CrontabSchedule.objects.filter(**crontab_dict)
        if queryset:
            crontab = queryset.first()
        else:
            crontab = CrontabSchedule.objects.create(**crontab_dict)
        return crontab


class SuperJacocoReportUser(models.Model):
    uuid = models.CharField("uuid唯一键", max_length=50, db_index=True)
    reporter = models.CharField("提交人", max_length=20, null=True, blank=True)
    gitUrl = models.CharField("git地址", max_length=100, blank=True, null=True)
    type = models.CharField(
        "类型", max_length=10, blank=True, null=True
    )  # 1为全量，2为增量
    baseVersion = models.CharField("基线分支", max_length=50, blank=True, null=True)
    nowVersion = models.CharField("当前分支", max_length=50, blank=True, null=True)
    reportUrl = models.CharField("报告地址", max_length=350, blank=True, null=True)
    branchCoverage = models.FloatField("分支覆盖率", blank=True, null=True)
    lineCoverage = models.FloatField("行覆盖率", blank=True, null=True)
    coverStatus = models.IntegerField(
        "覆盖状态", blank=True, null=True
    )  # 0进行中，1成功，-1失败
    errMsg = models.CharField(
        "错误消息", max_length=1000, blank=True, null=True
    )  # 假设错误消息不会超过255个字符，并允许为空
    address = models.CharField("容器地址", max_length=30, blank=True, null=True)
    port = models.CharField("端口号", max_length=30, blank=True, null=True)
    projectId = models.IntegerField("项目id", blank=True, null=True)
    is_delete = models.BooleanField("是否删除", default=0)
    nacos_space_name = models.CharField(
        "NACOS空间名", max_length=50, null=True, blank=True
    )
    nacos_service_name = models.CharField(
        "NACOS服务名", max_length=50, null=True, blank=True
    )
    miigo_name = models.CharField("miigo对应的工作项名称", max_length=100, null=True, blank=True)
    miigoId = models.CharField('miigo对应的工作项id', max_length=100, null=True, blank=True)
    blockClass = models.JSONField('用户指定屏蔽的类', default=list, null=True, blank=True)
    isLocked = models.BooleanField('是否锁定报告', default=False)
    updateTime = models.DateTimeField("更新时间", blank=True, null=True)
    create_time = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "tb_super_jacoco_reporter"
        verbose_name = "jacoco创建人记录表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"{self.reporter}+{self.uuid}"


class SonarProjectArea(models.Model):
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        db_table = "tb_Sonar_Area"
        verbose_name = "sonar领域"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class SonarReportRecord(models.Model):
    project = models.CharField(max_length=255, unique=True)
    bugs = models.IntegerField()
    code_smells = models.IntegerField()
    coverage = models.FloatField()
    duplicated_lines_density = models.FloatField()
    ncloc = models.IntegerField()
    reliability_rating = models.FloatField()
    security_rating = models.FloatField()
    sqale_index = models.IntegerField()
    sqale_rating = models.FloatField()
    vulnerabilities = models.IntegerField()
    date = models.DateTimeField()
    area = models.ForeignKey('SonarProjectArea', related_name='projects', on_delete=models.CASCADE)

    class Meta:
        db_table = "tb_Sonar_Project_Record"
        verbose_name = "sonar报告"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.project


class ClassDetail(models.Model):
    project = models.ForeignKey('SonarReportRecord', related_name='classes', on_delete=models.CASCADE)
    file_path = models.CharField(max_length=355)
    ncloc = models.IntegerField()
    lines = models.IntegerField()
    class_count = models.IntegerField()

    class Meta:
        db_table = "tb_Class_Detail"
        verbose_name = "sonar超过1000行的类信息"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.file_path


class AreaBugSummary(models.Model):
    area = models.ForeignKey('SonarProjectArea', related_name='bug_summaries', on_delete=models.CASCADE)
    total_bugs = models.IntegerField()
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "tb_Area_Bug_Summary"
        verbose_name = "领域BUG统计"
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"{self.area.name} - {self.total_bugs} Bugs at {self.timestamp}"


class LokiMeegoStory(models.Model):
    meego_id = models.CharField('meego的ID', max_length=355)
    meego_story_name = models.CharField('meego需求的name', max_length=500)
    loki_app_name = models.CharField('meego需求的app_name', max_length=355)
    loki_error_type = models.CharField('loki日志的错误类型', max_length=128)
    loki_error_start_time = models.DateTimeField('loki日志查询的开始时间')
    tester_meego_id = models.CharField("测试人的meego_id", max_length=355)
    error_count = models.CharField('loki日志appname下的错误统计', max_length=128)
    is_create_success = models.BooleanField('是否创建成功', default=True)
    work_item_type = models.CharField('meego工作项类别', max_length=128, default='story')

    class Meta:
        db_table = "tb_loki_meego_story"
        verbose_name = "loki日志创建需求表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.meego_story_name
