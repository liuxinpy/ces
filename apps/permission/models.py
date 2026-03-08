from django.db import models

from users.models import User


class Menu(models.Model):
    routers = models.CharField(
        "路由", max_length=30, unique=True, null=False, blank=False
    )
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("修改时间", auto_now=True)
    create_by = models.CharField("创建人", max_length=20, blank=True, null=True)
    update_by = models.CharField("修改人", max_length=20, blank=True, null=True)

    class Meta:
        db_table = "tb_menu"
        verbose_name = "菜单表"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.routers


class Permission(models.Model):
    tester = models.ForeignKey(
        "users.User",
        verbose_name="账号",
        on_delete=models.CASCADE,
        related_name="permisson_tester",
        blank=True,
        null=True,
    )
    menu = models.ForeignKey(
        "Menu",
        on_delete=models.CASCADE,
        related_name="menus",
        verbose_name="菜单",
        blank=True,
        null=True,
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="permisson_projects",
        verbose_name="项目权限",
        blank=True,
        null=True,
    )
    get_permission = models.BooleanField("查看列表权限", default=False)
    retrieve_permission = models.BooleanField("查看明细权限", default=False)
    post_permission = models.BooleanField("创建权限", default=False)
    put_or_patch_permission = models.BooleanField("修改权限", default=False)
    delete_permission = models.BooleanField("删除权限", default=False)
    create_time = models.DateTimeField("创建时间", auto_now_add=True)
    update_time = models.DateTimeField("修改时间", auto_now=True)
    create_by = models.CharField("创建人", max_length=20)
    update_by = models.CharField("修改人", max_length=20)

    class Meta:
        db_table = "tb_permissons"
        verbose_name = "权限表"
        verbose_name_plural = verbose_name
        unique_together = ("tester", "menu", "project")

    def __str__(self):
        return User.objects.filter(pk=self.tester_id).first().username
