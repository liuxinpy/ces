import logging
import os
import shutil
import time
import uuid
from datetime import datetime

import redis
from celery import current_app
from celery.app.control import Inspect
from django.conf import settings
from django.http import HttpResponse, Http404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action

from .filter import ScriptFilterSet, ModuleFilterSet, ScriptCrontabFilterSet, ArgsFileterSet
from .models import ScriptManager, ScriptArgs, ScriptLog, ScriptModule, ScriptCrontabTask
from .scripts_run import GitLabHandler
from .serializers import ScriptsManagerSerializer, ScriptArgsSerializer, ScriptLogSerializer, ScriptModuleSerializer, \
    ScriptCrontabTaskSerializer
from .tasks import run_script, run_crontab_scripts, check_pending_tasks
from rest_framework.filters import OrderingFilter, SearchFilter

redis_client = redis.from_url(settings.CELERY_BROKER_URL)
logger = logging.getLogger("django")


def destroy_verify(obj, related_name):
    query_set = getattr(obj, related_name).all().filter(is_deleted=0)
    return not query_set.exists()


class FreeStyleResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "pageSize"
    max_page_size = 10000


class ScriptsManagerViewSet(ModelViewSet):
    queryset = ScriptManager.objects.all().filter(is_deleted=0).order_by('-id')
    serializer_class = ScriptsManagerSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['project', 'module']
    pagination_class = FreeStyleResultsSetPagination
    filter_backends = [DjangoFilterBackend, OrderingFilter, SearchFilter]
    search_fields = ["name"]
    filterset_class = ScriptFilterSet

    # @action(methods=['post'], detail=False)
    # def test_01(self, request):
    #     data = {"args_pk": 18, "tester": "", "feishu_config": None}
    #     run_crontab_scripts(**data)
    #     check_pending_tasks()
    #     return Response({"status": "task started"})

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        # Check if pagination is disabled via query parameter
        if self.request.query_params.get('no_page', '').lower() == 'true':
            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data)

        # Default pagination behavior
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(methods=['get'], detail=True)
    def download_files(self, request, pk=None):
        try:
            script = self.get_object()
            response = HttpResponse(script.file_content, content_type=script.mime_type)
            response['Content-Disposition'] = f'attachment; filename={script.custom_filename}'
            return response
        except ScriptManager.DoesNotExist:
            raise Http404

    def perform_create(self, serializer):
        username = self.request.user.username
        serializer.save(create_user_name=username, update_user_name=username)

    def perform_update(self, serializer):
        username = self.request.user.username
        serializer.save(update_user_name=username)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if not destroy_verify(instance, 'scripts_args'):
            return Response({"msg": "该脚本下面还有参数没删除"}, status=status.HTTP_400_BAD_REQUEST)
        instance.is_deleted = 1
        instance.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(methods=['post'], detail=True)
    def execute_script(self, request, pk=None):
        try:
            args_pk = request.data.get('args')
            script = ScriptManager.objects.get(pk=pk)
            base_dir = str(settings.BASE_DIR)  # 确保 BASE_DIR 是字符串
            log_dir = os.path.join(os.path.dirname(base_dir), 'script_logs')  # 需要构建一个管理log的路径
            if not os.path.exists(log_dir):
                os.makedirs(log_dir)
            base_extract_to = os.path.join(os.path.dirname(log_dir), f"a_{str(uuid.uuid4()).replace('-', '_')}")

            timestamp = time.time()
            log_file_name = f'out_put_{pk}_{args_pk}_{timestamp}.log'
            log_file_path = os.path.join(log_dir, log_file_name)
            data = {
                "ssh_url": script.ssh_url,
                "branch": script.branch,
                "args_pk": args_pk,
                "log_file_path": log_file_path,
                "script_id": pk,
                "base_extract_to": base_extract_to,
                "tester": self.request.user.username
            }
            task = run_script.delay(**data)
            data['task_id'] = task.id

            return Response({"message": "success", "msg": data}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



    @action(methods=['post'], detail=False)
    def stop_script(self, request):
        try:
            # data_base_log = getattr(GitLabHandler,'log')
            task_id = request.data.get('task_id')
            base_extract_to = request.data.get('base_extract_to')
            log_path = request.data.get('log_path')
            logger.info(f'task_id: {task_id}')
            if not task_id:
                return Response({'status': 'task_id_missing'}, status=status.HTTP_400_BAD_REQUEST)

            # Ensure the Celery app is initialized
            app = current_app._get_current_object()
            i = Inspect(app=app)
            active_tasks = i.active()
            logger.info(f"active_tasks: {active_tasks}")

            if not active_tasks:
                return Response({'status': 'no_active_tasks'}, status=status.HTTP_400_BAD_REQUEST)

            for worker, tasks in active_tasks.items():
                for task in tasks:
                    if task['id'] == task_id:
                        worker_pid = task.get('worker_pid')
                        logger.info('worker_pid:', worker_pid)
                        if worker_pid:
                            try:
                                os.kill(worker_pid, 9)
                                with open(log_path, 'a') as log_file:
                                    terminal_info = (
                                        "\n====================\n"
                                        "<strong>Task Termination Log</strong>\n"
                                        "====================\n"
                                        f"Task ID: <strong>{task_id}</strong>\n"
                                        f"Worker PID: <strong>{worker_pid}</strong>\n"
                                        "<strong>Status: Terminated</strong>\n"
                                        "<strong>Exit Code: -1</strong>\n"
                                        f"Timestamp: <strong>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</strong>\n"
                                        "====================\n"
                                    )
                                    log_file.write(terminal_info)
                                    # data_base_log.info_log(terminal_info)
                                shutil.rmtree(base_extract_to)
                                return Response({'status': 'stopped'}, status=status.HTTP_200_OK)
                            except OSError as e:
                                logger.error(f"Error stopping task: {e}")
                                return Response({'status': 'error', 'message': str(e)},
                                                status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                            except Exception as e:
                                logger.error(f"Unexpected error: {e}")
                                return Response({'status': 'error', 'message': str(e)},
                                                status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            logger.exception(f'Error stopping script: {e}')
            return Response({'status': -1, "msg": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({'status': 'no_script_running'}, status=status.HTTP_400_BAD_REQUEST)

    @action(methods=['post'], detail=False)
    def batch_migrate(self, request):
        ids = request.data.get('interfaceIds')
        module_id = request.data.get('module')
        if not ids or not module_id:
            return Response({"detail": "非法参数"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            module = ScriptModule.objects.get(pk=module_id)
        except ScriptModule.DoesNotExist:
            return Response({"detail": "找不到该模块"}, status=status.HTTP_404_NOT_FOUND)

        scripts = self.queryset.filter(id__in=ids)
        scripts.update(module=module)

        return Response({"detail": "批量迁移成功"}, status=status.HTTP_200_OK)


class ScriptArgsViewSet(ModelViewSet):
    queryset = ScriptArgs.objects.all().filter(is_deleted=0).order_by('-id')
    serializer_class = ScriptArgsSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = ArgsFileterSet

    def perform_create(self, serializer):
        username = self.request.user.username
        serializer.save(create_user_name=username, update_user_name=username)

    def perform_update(self, serializer):
        username = self.request.user.username
        serializer.save(update_user_name=username)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if not destroy_verify(instance, 'args_crontab_tasks'):
            return Response({"msg": "该参数下面还有未删除的定时任务"}, status=status.HTTP_400_BAD_REQUEST)
        instance.is_deleted = 1
        instance.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ScriptLogViewSet(ReadOnlyModelViewSet):
    queryset = ScriptLog.objects.all().order_by('-id')
    serializer_class = ScriptLogSerializer
    permission_classes = [IsAuthenticated]


class ScriptModuleViewSet(ModelViewSet):
    queryset = ScriptModule.objects.all().filter(is_deleted=0).order_by('-id')
    serializer_class = ScriptModuleSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = ModuleFilterSet

    def perform_create(self, serializer):
        username = self.request.user.username
        serializer.save(create_user_name=username, update_user_name=username)

    def perform_update(self, serializer):
        username = self.request.user.username
        serializer.save(update_user_name=username)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if not destroy_verify(instance, 'module_scripts'):
            return Response({"msg": "该模块下面还有未删除的脚本"}, status=status.HTTP_400_BAD_REQUEST)
        instance.is_deleted = 1
        instance.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ScriptCrontabTaskVieSet(ModelViewSet):
    queryset = ScriptCrontabTask.objects.all().filter(is_deleted=0).order_by('-id')
    serializer_class = ScriptCrontabTaskSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = ScriptCrontabFilterSet
    pagination_class = FreeStyleResultsSetPagination

    @action(methods=['post'], detail=False)
    def batch_migrate(self, request):
        ids = request.data.get('schedulerIds')
        module_id = request.data.get('module')
        if not ids or not module_id:
            return Response({"detail": "非法参数"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            module = ScriptModule.objects.get(pk=module_id)
        except ScriptModule.DoesNotExist:
            return Response({"detail": "找不到该模块"}, status=status.HTTP_404_NOT_FOUND)

        scheduler = self.queryset.filter(id__in=ids)
        scheduler.update(module=module)
        return Response({"detail": "批量迁移成功"}, status=status.HTTP_200_OK)

    def perform_create(self, serializer):
        username = self.request.user.username
        serializer.save(create_user_name=username, update_user_name=username, tester=username)

    def perform_update(self, serializer):
        username = self.request.user.username
        serializer.save(update_user_name=username)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        # Check if pagination is disabled via query parameter
        if self.request.query_params.get('no_page', '').lower() == 'true':
            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data)

        # Default pagination behavior
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        args_id = request.data.get('args')
        request.data['script'] = ScriptArgs.objects.get(pk=args_id).script.id
        request.data['module'] = ScriptArgs.objects.get(pk=args_id).module.id
        request.data['create_user_name'] = request.user.username
        request.data['update_user_name'] = request.user.username
        return super().create(request, *args, **kwargs)
