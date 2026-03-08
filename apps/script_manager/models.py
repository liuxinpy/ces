import json
import logging

from django.utils import timezone
from django.db import models, transaction
from croniter import croniter
from django.core.exceptions import ValidationError
from django_celery_beat.models import PeriodicTask, CrontabSchedule

django_logging = logging.getLogger("django")


class ScriptModule(models.Model):
    name = models.CharField('脚本管理器模块名', max_length=255)
    project = models.ForeignKey('projects.Project', verbose_name='关联的项目', on_delete=models.CASCADE,
                                related_name='projects_module')
    is_deleted = models.IntegerField('是否删除', default=0)
    create_user_name = models.CharField("创建人", help_text="记录创建人字段", max_length=255, default='')
    update_user_name = models.CharField("修改人", help_text="记录修改人字段", max_length=255, default='')
    create_time = models.DateTimeField("创建时间", auto_now_add=True, null=True, blank=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)

    class Meta:
        db_table = "tb_ScriptModule"
        verbose_name = "脚本模块"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class ScriptManager(models.Model):
    name = models.CharField('脚本名字', max_length=255, help_text='脚本的名字')
    project = models.ForeignKey('projects.Project', verbose_name='关联的项目', on_delete=models.CASCADE,
                                related_name='projects_scripts')
    module = models.ForeignKey('ScriptModule', on_delete=models.CASCADE, verbose_name='关联的模块',
                               related_name='module_scripts')
    ssh_url = models.CharField('ssh地址', max_length=500)
    branch = models.CharField('分支', max_length=255)
    commit = models.CharField('版本号', max_length=500, blank=True, null=True)
    is_deleted = models.IntegerField('是否删除', default=0)
    create_user_name = models.CharField("创建人", help_text="记录创建人字段", max_length=255, default='')
    update_user_name = models.CharField("修改人", help_text="记录修改人字段", max_length=255, default='')
    create_time = models.DateTimeField("创建时间", auto_now_add=True, null=True, blank=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)

    class Meta:
        db_table = "tb_ScriptManager"
        verbose_name = "脚本信息表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class ScriptArgs(models.Model):
    name = models.CharField('参数命名', max_length=500, help_text='给命名参数起个名字')
    script = models.ForeignKey('ScriptManager', verbose_name='关联的脚本', on_delete=models.CASCADE,
                               related_name='scripts_args')
    module = models.ForeignKey('ScriptModule', verbose_name='关联的模块', on_delete=models.CASCADE,
                               related_name='module_args')
    args = models.JSONField('参数', default=dict, blank=True)
    py_name = models.CharField('脚本名', default='main', blank=True, max_length=255)
    method = models.CharField('方法', default='main', blank=True, max_length=255)
    env_var = models.JSONField('环境变量', default=dict, blank=True)
    log_path = models.CharField('日志路径', default='', blank=True, max_length=1024)
    is_deleted = models.IntegerField('是否删除', default=0)
    create_user_name = models.CharField("创建人", help_text="记录创建人字段", max_length=255, default='')
    update_user_name = models.CharField("修改人", help_text="记录修改人字段", max_length=255, default='')
    create_time = models.DateTimeField("创建时间", auto_now_add=True, null=True, blank=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)

    class Meta:
        db_table = "tb_ScriptArgs"
        verbose_name = "脚本参数表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class ScriptLog(models.Model):
    script = models.ForeignKey('ScriptManager', verbose_name='关联的脚本', on_delete=models.CASCADE,
                               related_name='scripts_log')
    script_args = models.ForeignKey('ScriptArgs', verbose_name='执行LOG', on_delete=models.CASCADE,
                                    related_name='scripts_args_log')
    log_text = models.TextField(verbose_name='日志', default='')
    result = models.BooleanField(verbose_name='执行是否成功', default=0)
    tester = models.CharField('测试人', max_length=255, default='admin')
    create_time = models.DateTimeField("创建时间", auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = "tb_ScriptLog"
        verbose_name = "脚本执行日志表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.script


class ScriptCrontabTask(models.Model):
    name = models.CharField("定时任务名称", max_length=100)
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        verbose_name="相关项目",
        related_name="script_crontab_tasks",
    )
    script = models.ForeignKey(
        "ScriptManager", on_delete=models.PROTECT, verbose_name="相关脚本", null=True, blank=True
    )
    module = models.ForeignKey(
        "ScriptModule", on_delete=models.CASCADE, verbose_name="相关模块", null=True, blank=True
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
    args = models.ForeignKey(
        "ScriptArgs", on_delete=models.PROTECT, verbose_name="相关脚本", related_name='args_crontab_tasks'
    )
    is_open_feishu_report = models.BooleanField("是否开启飞书通知", default=False)
    task = models.CharField(
        "注册的任务", max_length=100, default="script_manager.tasks.run_crontab_scrips"
    )
    is_deleted = models.BooleanField("是否删除", default=0)
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("修改时间", default=timezone.now)
    create_user_name = models.CharField("创建人", help_text="记录创建人字段", max_length=255, default='', blank=True)
    update_user_name = models.CharField("修改人", help_text="记录修改人字段", max_length=255, default='', blank=True)

    class Meta:
        db_table = "tb_script_crontab_task"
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
        queryset = PeriodicTask.objects.filter(name=f"{self.name}_{self.id}")
        feishu_config = (
            None
            if not self.is_open_feishu_report
            else {
                "feishu_host": self.feishu_host,
                "feishu_key": self.feishu_key,
            }
        )
        django_logging.info("feishu_config:{}".format(feishu_config))
        kwargs = json.dumps(
            {
                "args_pk": self.args.id,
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
                name=f"{self.name}_{self.id}",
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
