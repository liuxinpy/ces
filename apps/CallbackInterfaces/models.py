from django.core.exceptions import ValidationError
from django.db import models


class CallbackInterfaces(models.Model):
    name = models.CharField("回调地址名称", max_length=100, help_text="回调地址名称")
    path = models.CharField("自定义回调路径", max_length=100, unique=True)
    method = models.CharField(
        "请求方法", max_length=20, help_text="请求方法", null=True, blank=True
    )
    status_code = models.CharField(
        "响应状态码", max_length=20, null=True, blank=True, default="200"
    )
    medium = models.ForeignKey(
        "medium.Medium",
        on_delete=models.CASCADE,
        related_name="medium_CallbackInterfaces",
        verbose_name="关联的媒体",
        help_text="关联的媒体",
    )
    feishu_host = models.CharField(
        "飞书host", max_length=100, null=True, blank=True, help_text="飞书host"
    )
    feishu_secret = models.CharField(
        "飞书secret", max_length=100, null=True, blank=True, help_text="飞书secret"
    )
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "tb_CallbackInterfaces"
        verbose_name = "回调接口表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class ConditionLogic(models.Model):
    name = models.CharField("配置名称", max_length=100)
    callback_interface = models.ForeignKey(
        CallbackInterfaces, on_delete=models.CASCADE, related_name="condition_logic"
    )
    response_data = models.JSONField("预期响应体", default=dict, null=True, blank=True)
    response_headers = models.JSONField(
        "预期响应头", default=dict, null=True, blank=True
    )
    status = models.BooleanField("开关", default=False)
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "tb_ConditionLogic"
        verbose_name = "判断逻辑表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"ConditionLogic for {self.callback_interface.name} : {self.name}"


class HeaderCondition(models.Model):
    LOGIC_CHOICES = (
        ("等于", "=="),
        ("不等于", "!="),
    )

    logic = models.ForeignKey(
        ConditionLogic,
        on_delete=models.CASCADE,
        related_name="Header_logics",
        null=True,
        blank=True,
    )

    logic_type = models.CharField(
        "逻辑关系",
        max_length=10,
        choices=LOGIC_CHOICES,
        help_text="逻辑关系",
        default="==",
    )
    field_name = models.CharField(
        "字段名称", max_length=100, help_text="要检查的字段名称"
    )
    field_value = models.CharField("字段值", max_length=500, help_text="要检查的字段值")
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "tb_HeaderCondition"
        verbose_name = "Header条件表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.logic.name


class QueryCondition(models.Model):
    LOGIC_CHOICES = (
        ("等于", "=="),
        ("不等于", "!="),
    )

    logic = models.ForeignKey(
        ConditionLogic,
        on_delete=models.CASCADE,
        related_name="Query_logics",
        null=True,
        blank=True,
    )

    logic_type = models.CharField(
        "逻辑关系",
        max_length=10,
        choices=LOGIC_CHOICES,
        help_text="逻辑关系",
        default="==",
    )
    field_name = models.CharField(
        "字段名称", max_length=100, help_text="要检查的字段名称"
    )
    field_value = models.CharField("字段值", max_length=500, help_text="要检查的字段值")

    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "tb_QueryCondition"
        verbose_name = "Query条件表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.logic.name


class BodyCondition(models.Model):
    LOGIC_CHOICES = (
        ("等于", "=="),
        ("不等于", "!="),
    )

    logic = models.ForeignKey(
        ConditionLogic,
        on_delete=models.CASCADE,
        related_name="Body_logics",
        null=True,
        blank=True,
    )
    logic_type = models.CharField(
        "逻辑关系",
        max_length=10,
        choices=LOGIC_CHOICES,
        help_text="逻辑关系",
        default="==",
    )
    field_name = models.CharField(
        "字段名称", max_length=100, help_text="要检查的字段名称"
    )
    field_value = models.CharField("字段值", max_length=500, help_text="要检查的字段值")

    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "tb_BodyCondition"
        verbose_name = "Body条件表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.logic.name
