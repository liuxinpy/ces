from django.db import models


def default_rules():
    rules = [
        # {
        #     # 所属业务线
        #     "param_key": "field_68fa25",
        #     "value": [
        #         "65kzjhdic"
        #     ],
        #     "operator": "="
        # },
        {
            # 状态:1.待开启.2.进行中.3.已完成
            "param_key": "sub_stage",
            "value": ["1"],
            "operator": "!=",
        },
        {
            #   所属系统
            "param_key": "field_a15a33",
            "value": [3009700071],
            "operator": "=",
        },
    ]
    return rules


class ProcessManagementRecord(models.Model):
    name = models.CharField("record名称", max_length=100, help_text="record名称")
    tester = models.ForeignKey(
        "users.User", on_delete=models.CASCADE, related_name="process_users"
    )
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    sign = models.BooleanField(
        "是否需要执行已上线的检查", default=False, help_text="是否需要执行已上线的检查"
    )
    project_key = models.CharField("miigo的空间ID", max_length=50)
    work_item_type_key = models.CharField("miigo的work_item_type_key", max_length=50)
    rules = models.JSONField("miggo筛选规则", default=default_rules, blank=True)

    def __str__(self):
        return str(self.name)

    class Meta:
        db_table = "tb_ProcessManagementRecord"
        verbose_name = "执行记录表"
        verbose_name_plural = verbose_name


class ProcessReport(models.Model):
    record = models.ForeignKey(
        "ProcessManagementRecord",
        on_delete=models.CASCADE,
        related_name="record_report",
    )
    information = models.TextField("执行信息", blank=True, null=True, max_length=10000)
    run_user = models.CharField("执行人", max_length=50, null=True, blank=True)
    create_time = models.DateTimeField("创建时间", auto_now_add=True)

    def __str__(self):
        return str(self.record.name)

    class Meta:
        db_table = "tb_ProcessReport"
        verbose_name = "执行信息表"
        verbose_name_plural = verbose_name
