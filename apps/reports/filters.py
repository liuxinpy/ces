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

from django_filters import rest_framework as filters

from .models import Record


class RecordFiltersSet(filters.FilterSet):
    project = filters.NumberFilter(field_name="plan__project")
    env = filters.NumberFilter(field_name="test_env")

    class Meta:
        model = Record
        # 需要筛选的字段
        fields = ["plan", "project", "env"]
