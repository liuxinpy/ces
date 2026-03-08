from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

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
from projects.models import InterFace


class FreeStyleResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "pageSize"
    max_page_size = 10000

    def get_paginated_response(self, data):
        project = self.request.query_params.get("project")
        return Response(
            {
                "results": data,
                "pagenation": self.page.paginator.count,
                "page_size": self.page.paginator.per_page,
                "page": self.page.start_index(),
                "total": {
                    "total_xiangmu": (
                        InterFace.objects.all()
                        .filter(type=1, project_id=project)
                        .count()
                        if project
                        else InterFace.objects.all().filter(type=1).count()
                    ),
                    "total_waibu": (
                        InterFace.objects.all()
                        .filter(type=2, project_id=project)
                        .count()
                        if project
                        else InterFace.objects.all().filter(type=2).count()
                    ),
                },
            }
        )
