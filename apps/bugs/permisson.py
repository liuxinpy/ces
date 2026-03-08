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

from rest_framework import permissions


class SuperUserCanDeleteBugs(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method not in ["DELETE"]:
            return True
        if request.user.is_superuser:
            return True
