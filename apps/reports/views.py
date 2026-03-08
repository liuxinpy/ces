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

from rest_framework.pagination import PageNumberPagination
from rest_framework.viewsets import ReadOnlyModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response

from .serializers import RecordSerializer, ReportSerializer
from .models import Record
from .filters import RecordFiltersSet


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 100
    page_size_query_param = "page_size"
    max_page_size = 1000


class RecordViewSet(ReadOnlyModelViewSet):
    queryset = (
        Record.objects.all().order_by("-create_time").select_related("test_env", "plan")
    )
    serializer_class = RecordSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = RecordFiltersSet
    pagination_class = StandardResultsSetPagination

    @action(methods=["get"], detail=True)
    def report(self, request, pk, format=None):
        # 1.拿到对象
        obj = self.get_object()
        # 2.系列化
        serializer = ReportSerializer(instance=obj.report)
        # 3.返回响应
        return Response(serializer.data)
