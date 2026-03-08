import logging

from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.decorators import action, permission_classes
from rest_framework.response import Response
from rest_framework import status

from testplans.tasks import process_management_task
from .models import ProcessManagementRecord, ProcessReport
from .pagenations import FreeStyleResultsSetPagination
from .serializers import ProcessManagementRecordSerializer, ProcessReportSerializer
from .tasks import run_check

logger = logging.getLogger('django')


# 3009700071
class ProcessManagementRecordViewSet(ModelViewSet):
    queryset = ProcessManagementRecord.objects.all().order_by("-create_time")
    serializer_class = ProcessManagementRecordSerializer
    permission_classes = (IsAuthenticated,)
    pagination_class = FreeStyleResultsSetPagination

    def get_permissions(self):
        if self.action == 'feishu_webhook':
            self.permission_classes = [AllowAny]
        else:
            self.permission_classes = [IsAuthenticated]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(tester=self.request.user)

    def perform_update(self, serializer):
        serializer.save(tester=self.request.user)

    @action(methods=["post"], detail=True)
    def check_task(self, request, pk):
        instance = self.queryset.get(pk=pk)
        run_user = self.request.user.username
        project_key = instance.project_key
        work_item_type_key = instance.work_item_type_key
        # system_id = instance.system_id  3009700071
        serializer = ProcessReportSerializer(
            data={"run_user": run_user, "record": instance.pk}
        )
        serializer.is_valid(raise_exception=True)
        report = serializer.save()
        sign = instance.sign
        rules = instance.rules
        run_check.delay(project_key, work_item_type_key, rules, report.pk, sign)
        return Response({"msg": "success"}, status=status.HTTP_200_OK)

    @action(methods=["post"], detail=False)
    def run_check(self, request):
        feishu_config = request.data.get('feishu_config')
        process_management_task(feishu_config=feishu_config, pk=None, env_id=None, tester=None)
        return Response({"msg": "success"}, status=status.HTTP_200_OK)

    @action(methods=["post"], detail=False)
    def feishu_webhook(self, request):
        logger.info(f'飞书请求参数为:{request}')
        return Response({"msg": "Webhook received"}, status=status.HTTP_200_OK)


class ProcessReportViewSet(ModelViewSet):
    queryset = ProcessReport.objects.all()
    serializer_class = ProcessReportSerializer
    permission_classes = (IsAuthenticated,)
