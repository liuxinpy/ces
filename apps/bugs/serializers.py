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

from rest_framework import serializers

from .models import Bugs, BugsHandle


class BugsSerializer(serializers.ModelSerializer):
    interface_url = serializers.CharField(source="interface.url", read_only=True)

    class Meta:
        model = Bugs
        fields = "__all__"


class BugHandleSerializer(serializers.ModelSerializer):
    class Meta:
        model = BugsHandle
        fields = "__all__"


