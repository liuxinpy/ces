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
from rest_framework import status
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet
from rest_framework.permissions import IsAuthenticated

from reports.models import Report, Record
from .models import Bugs, BugsHandle
from .serializers import BugsSerializer, BugHandleSerializer
from .permisson import SuperUserCanDeleteBugs


class BugsViewSet(ModelViewSet):
    queryset = Bugs.objects.all()
    permission_classes = [IsAuthenticated, SuperUserCanDeleteBugs]
    serializer_class = BugsSerializer
    filterset_fields = ["project", "interface"]

    # bug的操作日志，应该是在bug创建，修改状态时产生的
    def perform_create(self, serializer):
        # 1。先保存BUG，再在该BUG的BUGHandle加状态
        request = self.request.data.copy()
        report_id = request.get('report_id')
        if not report_id:
            return Response({'msg': 'report_id为必填'}, status=status.HTTP_400_BAD_REQUEST)
        query_set = Record.objects.filter(pk=report_id).first()
        plan = query_set.plan
        if not plan:
            return Response({'msg': '无效的 report_id'}, status=status.HTTP_400_BAD_REQUEST)
        request['plan'] = plan.id
        request.pop('report_id')
        serializer = self.get_serializer(data=request)
        if serializer.is_valid():
            bug = serializer.save()
            BugsHandle.objects.create(
                bugs=bug,
                handle=f"提交bug,状态为【{bug.status}】",
                update_user=self.request.user.username,
            )
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def perform_update(self, serializer):
        # 1。先保存BUG，再在该BUG的BUGHandle加状态
        bug = serializer.save()
        # 2.搜索到该条BUG，加状态
        BugsHandle.objects.create(
            bugs=bug,
            handle=f"处理bug,状态为【{bug.status}】",
            update_user=self.request.user.username,
        )



class BugHandleViewSet(ReadOnlyModelViewSet):
    queryset = BugsHandle.objects.all()
    serializer_class = BugHandleSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = [
        "bugs",
    ]
