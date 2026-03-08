from django.db import models


# Create your models here.
from django.utils import timezone


class GameCircle(models.Model):
    actCode = models.CharField(max_length=64, verbose_name="活动码", help_text="活动码")
    appId = models.CharField(max_length=64, verbose_name="游戏ID", help_text="游戏ID")
    cpRewardId = models.CharField(
        max_length=64, verbose_name="CP奖励ID", help_text="CP奖励ID"
    )
    userRewardId = models.CharField(
        max_length=64, verbose_name="用户奖励ID", help_text="用户奖励ID"
    )
    timestamp = models.CharField(
        max_length=64, verbose_name="时间戳", help_text="时间戳"
    )
    sign = models.CharField(max_length=64, verbose_name="签名", help_text="签名")
    create_time = models.DateTimeField("创建时间", auto_now_add=True)

    def create_time_local(self):
        # 将UTC时间转换为本地时间
        create_time_local = timezone.localtime(self.create_time)
        return create_time_local.strftime("%Y-%m-%d %H:%M:%S")

    class Meta:
        db_table = "game_circle"
        verbose_name = "游戏圈"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.actCode
