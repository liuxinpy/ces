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

from .models import Record, Report


class RecordSerializer(serializers.ModelSerializer):
    env_name = serializers.StringRelatedField(source="test_env")
    plan_name = serializers.StringRelatedField(source="plan")

    class Meta:
        model = Record
        fields = "__all__"


class ReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Report
        fields = "__all__"
