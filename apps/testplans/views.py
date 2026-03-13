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

import importlib
import json
import os
import logging
import re
import time
import uuid
from datetime import datetime, timedelta

import requests
from collections import defaultdict
from django.db.models import Max
from django.http import FileResponse
from django.conf import settings
from jsonpath import jsonpath
from rest_framework import status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.filters import OrderingFilter, SearchFilter

# from process_management.miigo_interfaces.base_interfaces import MiigoKeyWordsManager
from projects.models import Project
# from projects.nacos_link import EwanNacos
from .aotu_jacoco_kwargs import get_gitlab_url, get_iteration_id, get_service_info, get_story_info
# from .miigo_interface import MiigoInterFaceManager
from .models import (
    TestStep,
    UploadFile,
    TestSceneData,
    TestScene,
    TestPlan,
    CrontabTask,
    SuperJacocoReportUser,
    SonarProjectArea,
    SonarReportRecord,
    ClassDetail, AreaBugSummary, LokiMeegoStory
)
from .serializers import (
    TestStepSerializers,
    TestStepRetrieveSerializer,
    UploadFieldSerializer,
    TestSceneDataSerializer,
    TestSceneSerializer,
    TestPlanSerializer,
    CrontabTaskSerializer,
    SuperJacocoReportUserSerializer,
    SonarReportSerializer,
    SonarProjectAreaSerializer,
    ClassDetailSerializer, AreaBugSummarySerializer, LokiMeegoStorySerializer
)

from aotu_test import settings
from .tasks import (
    run_test_step,
    run_test_scene,
    run_test_plan,
    run_cicd_test_plan,
    run_sonar_report, get_sonar_report_task, send_jacoco_reporter_for_weak, create_loki_meego_story,
    create_jacoco_report,
)
from reports.serializers import RecordSerializer
from .pagenation import FreeStyleResultsSetPagination

KW = None
# KW = MiigoKeyWordsManager()

logger = logging.getLogger("celery")
# 示例使用
nacos = None
# try:
#     nacos = EwanNacos()
# except ValueError as e:
#     print(e)


def get_miigo_name(id):
    if KW is None:
        return None
    queries = [
        {
            'project_key': '646db58ed9f5ced7a00069f6',
            'work_item_type_key': '646eb7bd2de5922858fc6178',
            'work_item_ids': [id]
        },
        {
            'project_key': '646db58ed9f5ced7a00069f6',
            'work_item_type_key': 'story',
            'work_item_ids': [id]
        }
    ]

    for query in queries:
        try:
            resp = getattr(KW, '根据ID搜索迭代信息')(**query)
            name = resp.get('data', [{}])[0].get('name')
            if name:
                return name
        except Exception:
            continue

    raise ValueError("无法找到指定ID的迭代信息")


class TestStepViewSet(ModelViewSet):
    queryset = TestStep.objects.all()
    serializer_class = TestStepSerializers
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return TestStepRetrieveSerializer
        return super().get_serializer_class()

    def create(self, request, *args, **kwargs):
        request.data['create_user_name'] = request.user.username
        request.data['update_user_name'] = request.user.username
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        request.data['update_user_name'] = request.user.username
        return super().update(request, *args, **kwargs)

    @action(methods=["post"], detail=False)
    def run(self, request):
        case = request.data.get("data")
        logger.info(case)
        env_id = request.data.get("env")
        if not (case and env_id):
            return Response({"msg": "case和env必传", "data": None}, status=400)
        res = run_test_step(case, env_id)
        print()
        return Response(res)


class UploadViewSet(ModelViewSet):
    queryset = UploadFile.objects.all()
    serializer_class = UploadFieldSerializer

    # permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        size = self.request.data.get("file").size
        name = self.request.data.get("file").name
        name = name.replace(" ", "").replace("(", "").replace(")", "")
        self.request.data.get("file").name = name
        file_type = self.request.data.get("file").content_type
        path = str(settings.MEDIA_ROOT / name)
        info = [name, path, file_type]
        # if size > 1024 * 300:
        #     raise ValidationError('文件超过300KB，不允许上传')
        if os.path.isfile(path):
            raise ValidationError("同名文件限制上传")
        serializer.save(info=info)

    def perform_destroy(self, instance):
        os.remove(instance.file.path)
        instance.delete()

    @action(methods=["get"], detail=False)
    def run(self, request):
        id = self.request.query_params.get("id")
        path = self.queryset.get(pk=id).info[1]
        name = self.queryset.get(pk=id).info[0]
        file = open(path, "rb")
        response = FileResponse(file)
        # response['Content-Disposition'] = 'attachment;filename="{}.{}"'.format(name, "zip")
        return response


class TestSceneViewSet(ModelViewSet):
    """测试场景视图集"""

    queryset = TestScene.objects.all()
    serializer_class = TestSceneSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "testplan"]

    @action(methods=["post"], detail=True)
    def run(self, request, pk):
        # 获取前端传递的参数
        # 获取env_id
        env_id = request.data.get("env")
        res = run_test_scene(env_id, pk)
        return Response(res)

    def perform_create(self, serializer):
        username = self.request.user.username
        serializer.save(create_user_name=username, update_user_name=username)

    def perform_update(self, serializer):
        username = self.request.user.username
        serializer.save(update_user_name=username)


class TestSceneDataViewSet(ModelViewSet):
    """测试场景步骤视图集"""

    queryset = TestSceneData.objects.all().order_by("sort")
    serializer_class = TestSceneDataSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["scene"]
    pagination_class = FreeStyleResultsSetPagination
    filter_backends = [OrderingFilter, SearchFilter]
    search_fields = ["step__title"]

    @action(methods=["put"], detail=False)
    def order(self, request):
        for item in request.data:
            obj = TestSceneData.objects.get(id=item.get("id"))
            obj.sort = item.get("sort")
            obj.save()
        return Response(request.data)

    def get_queryset(self):
        query_set = self.queryset
        scene = self.request.query_params.get("scene")
        # search_fields = self.request.query_params.get('search')

        if scene:
            query_set = query_set.filter(scene=scene)
            # if search_fields:
            #     query_set = query_set.filter(step__title__contains='点赞')

        else:
            query_set = super().get_queryset()
        return query_set


class TestPlanViewSet(ModelViewSet):
    """测试计划视图集"""

    queryset = TestPlan.objects.all()
    serializer_class = TestPlanSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project"]

    @action(methods=["post"], detail=True)
    def run(self, request, pk):
        # 1.获取参数
        env_id = request.data.get("env")
        tester = request.user.username

        # 2.创建测试记录,先创建'test_env'，'tester'，'status'，'plan'
        serializer = RecordSerializer(
            data={"test_env": env_id, "tester": tester, "status": "执行中", "plan": pk}
        )
        # 验证序列化器
        serializer.is_valid(raise_exception=True)
        record = serializer.save()
        # 返回res 同步执行
        # res = run_test_plan(pk, env_id, record.id, tester)
        # 异步执行
        run_test_plan.delay(pk, env_id, record.id, tester)
        return Response(serializer.data)

    @action(methods=["post"], detail=True)
    def cicd_run(self, request, pk):
        # 1.获取参数
        plan_obj = TestPlan.objects.get(pk=pk)
        env_id = request.data.get("env")
        # tester = request.user.username
        tester = plan_obj.project.leader
        feishu_host = request.data.get("feishu_host")
        feishu_secret = request.data.get("feishu_secret")
        sonar_url = request.data.get("sonar_url", "")

        # 2.创建测试记录,先创建'test_env'，'tester'，'status'，'plan'
        serializer = RecordSerializer(
            data={
                "test_env": env_id,
                "tester": tester,
                "status": "执行中",
                "plan": pk,
                "is_cicd_run": True,
                "report_url": "",
                "sonar_url": sonar_url,
            }
        )
        # 验证序列化器
        serializer.is_valid(raise_exception=True)
        record = serializer.save()
        # 返回res 同步执行
        # res = run_test_plan(pk, env_id, record.id, tester)
        # 异步执行
        # task = run_cicd_test_plan.delay(pk, env_id, record.id, tester)
        task = run_cicd_test_plan.apply_async(
            args=[pk, env_id, record.id, tester, feishu_host, feishu_secret]
        )
        record.task_id = task.id
        record.save()
        return Response(serializer.data)


class CronTabTasksViewSet(ModelViewSet):
    queryset = CrontabTask.objects.all()
    serializer_class = CrontabTaskSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "plan", "task"]
    pagination_class = FreeStyleResultsSetPagination

    def perform_create(self, serializer):
        serializer.save(tester=self.request.user.username)

    @action(methods=["post"], detail=False)
    def manually_scheduled_tasks(self, request):
        crontab_task_id = request.data.get("crontab_task_id")
        task_type = request.data.get("type")
        open_feishu_msg_sign = request.data.get('openFeishuMsg', None)

        try:
            _instance = CrontabTask.objects.get(pk=crontab_task_id)
        except CrontabTask.DoesNotExist:
            return Response({"error": "CrontabTask not found"}, status=status.HTTP_404_NOT_FOUND)

        payload = {
            "pk": crontab_task_id if task_type == 'process' else _instance.plan.id,
            "env_id": _instance.env_id,
            "tester": _instance.tester,
            "feishu_config": {
                "feishu_host": _instance.feishu_host,
                "feishu_key": _instance.feishu_key,
                "plan_args": _instance.plan_args,
            },
            **({"open_feishu_msg_sign": open_feishu_msg_sign} if open_feishu_msg_sign else {})
        }

        module_path, function_name = _instance.task.rsplit(".", 1)
        try:
            module = importlib.import_module(module_path)
            process_management_task = getattr(module, function_name)
        except (ImportError, AttributeError) as e:
            return Response(
                {"msg": f"Failed to import task: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        if hasattr(process_management_task, 'delay') and task_type != 'process':
            result = process_management_task.delay(**payload)
            return Response({"msg": "任务执行中"}, status=status.HTTP_200_OK)
        else:
            result = process_management_task(**payload)
            return Response(
                {"msg": "success", "report_id": result.get("report", "") if result else None},
                status=status.HTTP_200_OK,
            )


def get_address_from_nacos(data):
    if nacos is None:
        return data.get("address")
    if data.get("nacos_service_name") and data.get("nacos_space_name"):
        address = nacos.get_service_detail(
            data.get("nacos_service_name"), data.get("nacos_space_name")
        )
        if not address:
            raise IndexError("nacos has no this project address")
        return address[0].get("value")
    return data.get("address")





class SuperJacocoReportUserViewSet(ModelViewSet):
    queryset = SuperJacocoReportUser.objects.all()
    serializer_class = SuperJacocoReportUserSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["uuid", "reporter", "miigoId"]
    pagination_class = FreeStyleResultsSetPagination

    @action(methods=['get', 'post'], detail=False)
    def auto_create_jacoco_report(self, request):

        print()
        work_item_id = request.data.get("payload").get("id")
        create_jacoco_report(work_item_id)

        return Response({"message": "success", "code": 0}, status=status.HTTP_200_OK)

    @action(methods=['get'], detail=False)
    def get_miigo_list(self, request):
        # 首先，使用 annotate 和 Max 来获取每个 miigoId 的最新 id
        latest_ids = self.queryset.filter(is_delete=0).values('miigoId').annotate(
            latest_id=Max('id')
        ).values('latest_id')
        # 然后，使用这些最新的 id 来获取实际的记录
        miigo_list = self.queryset.filter(id__in=[item['latest_id'] for item in latest_ids]).order_by('-id').values(
            'miigoId',
            'miigo_name',
            'gitUrl')
        # 过滤掉 miigo_name 为 None 的记录
        miigo_list = [miigo for miigo in miigo_list if miigo['miigo_name'] is not None]
        # if not self.request.user.is_superuser:
        #     project_id = request.query_params.get('projectId')
        #     git_url_list = Project.objects.get(pk=project_id).git_url
        #     miigo_list = [item for item in miigo_list if item['gitUrl'] in git_url_list]
        return Response(miigo_list)

    def perform_update(self, serializer):
        # Get the initial data from the request
        data = self.request.data.copy()

        # Process blockClass field if it exists
        block_class_data = data.get('blockClass', [])
        if block_class_data and any(item.strip() for item in block_class_data):
            if not isinstance(block_class_data, list):
                block_class_data = [block_class_data]

            def handle_block_class(data):
                block_classes = [f"src/main/java/{item.replace('.', '/')}" for item in data if item != ""]
                return block_classes

            processed_block_class = handle_block_class(block_class_data)
            data['blockClass'] = processed_block_class

        # Update the serializer with the processed data
        serializer.save(**data)

    def get_jacoco_report(self, project_id):
        token = self.request.auth
        url = "http://test-jacoco.ewan.cn/cov/getEnvCoverResultList/"
        headers = {"Authorization": f"Bearer {token}"}
        params = {"projectId": project_id}
        # logger.info(f"headers:{headers}")
        # logger.info(f"url:{url}")
        # logger.info(f"params:{params}")
        res = requests.request("get", url=url, headers=headers, params=params)

        # logger.info(f'jacoco服务的响应:{res.text}')
        if res.json().get("code") == 200:
            try:
                # logger.info(f"报告数据：{res.text}")
                return res.json().get("data")[0:200]
            except Exception as e:
                return {}
        return {"msg": res.json()}

    from django.db.models import F

    def list(self, request, *args, **kwargs):
        project_id = request.query_params.get("projectId")
        if project_id:
            reports = self.get_jacoco_report(project_id)
            if isinstance(reports, dict):
                reports.get('msg')['msg'] = '没权限or【jacoco服务器问题，请联系管理员】'
                return Response(
                    reports, status=status.HTTP_403_FORBIDDEN)

            # 只处理最近的200条记录
            reports = reports[:200]

            # 分页获取数据
            page_size = 50  # 可以根据需要调整每页的大小
            for start in range(0, len(reports), page_size):
                paged_reports = reports[start:start + page_size]
                report_uuids = [report.get("uuid") for report in paged_reports]

                existing_records = SuperJacocoReportUser.objects.filter(uuid__in=report_uuids)
                existing_uuids = set(existing_records.values_list("uuid", flat=True))

                to_create = []
                to_update_map = {record.uuid: record for record in existing_records}

                for report in paged_reports:
                    uuid = report.get("uuid")
                    if uuid in existing_uuids:
                        record = to_update_map[uuid]
                        record.gitUrl = report.get("gitUrl", "")
                        record.type = report.get("type", "")
                        record.baseVersion = report.get("baseVersion", "")
                        record.nowVersion = report.get("nowVersion", "")
                        record.reportUrl = report.get("reportUrl")
                        record.branchCoverage = report.get("branchCoverage")
                        record.lineCoverage = report.get("lineCoverage")
                        record.coverStatus = report.get("coverStatus")
                        record.errMsg = report.get("errMsg")
                        record.updateTime = report.get("updateTime")
                        record.create_time = report.get("createTime")
                    else:
                        to_create.append(
                            SuperJacocoReportUser(
                                uuid=uuid,
                                gitUrl=report.get("gitUrl", ""),
                                type=report.get("type", ""),
                                baseVersion=report.get("baseVersion", ""),
                                nowVersion=report.get("nowVersion", ""),
                                reportUrl=report.get("reportUrl"),
                                branchCoverage=report.get("branchCoverage"),
                                lineCoverage=report.get("lineCoverage"),
                                coverStatus=report.get("coverStatus"),
                                errMsg=report.get("errMsg"),
                                updateTime=report.get("updateTime"),
                                create_time=report.get("createTime"),
                            )
                        )

                if to_create:
                    SuperJacocoReportUser.objects.bulk_create(to_create)

                if to_update_map:
                    update_fields = [
                        "gitUrl",
                        "type",
                        "baseVersion",
                        "nowVersion",
                        "reportUrl",
                        "branchCoverage",
                        "lineCoverage",
                        "coverStatus",
                        "errMsg",
                        "updateTime",
                        "create_time",
                    ]
                    SuperJacocoReportUser.objects.bulk_update(
                        to_update_map.values(), update_fields
                    )

        queryset = self.get_queryset().filter(is_delete=False, reporter__isnull=False)

        # 获取最新记录的ID
        latest_ids = queryset.values(
            'miigoId', 'gitUrl', 'baseVersion', 'nowVersion'
        ).annotate(latest_id=Max('id')).values_list('latest_id', flat=True)

        # 使用最新记录的ID过滤查询集
        queryset = queryset.filter(id__in=latest_ids)

        queryset = self.filter_queryset(queryset.order_by("-id"))

        # 调用分页器进行分页
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(methods=["get"], detail=False)
    def get_history_report(self, request):
        miigoId = request.query_params.get('miigoId')
        git_url = request.query_params.get('gitUrl')
        now_version = request.query_params.get('nowVersion')
        base_version = request.query_params.get('baseVersion')
        if not miigoId:
            return Response({'results': []})
        query_set = self.queryset.filter(miigoId=miigoId, gitUrl=git_url, nowVersion=now_version,
                                         baseVersion=base_version).order_by('-create_time')

        # 使用分页器进行分页
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(query_set, request)

        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = self.get_serializer(query_set, many=True)
        return Response(serializer.data)

    @action(methods=["post"], detail=False)
    def make_jacoco_report(self, request):
        def verify_report_duplicate(data):
            filters = {key: data.get(key) for key in ['miigoId', 'gitUrl', 'type', 'baseVersion', 'nowVersion']}
            filters['is_delete'] = 0
            return self.queryset.filter(**filters).exists()

        if verify_report_duplicate(request.data):
            return Response({"code": 1, "msg": "不能重复创建相同的报告"}, status=status.HTTP_400_BAD_REQUEST)
        miigoId = request.data.get('miigoId')

        def handle_block_class(data):
            block_classes = [f"src/main/java/{item.replace('.', '/')}" for item in data if item != ""]
            return block_classes

        try:
            address = get_address_from_nacos(request.data)
            blockClass = handle_block_class(request.data.get('blockClass'))
        except IndexError as e:
            return Response({"code": 1, "msg": "NACOS找不到该项目的IP"}, status=status.HTTP_400_BAD_REQUEST)
        if blockClass:
            request.data["blockClass"] = blockClass
        if address:
            # logger.info(f'【{request.data.get("uuid")}】使用nacos地址扫描')
            request.data["address"] = address
        res = self.make_report(request.data)
        if res:
            request.data["reporter"] = self.request.user.username
            try:
                miigo_name = get_miigo_name(miigoId)
            except ValueError as e:
                return Response({"code": -1, "msg": "找不到对应的迭代或者需求"},
                                status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            request.data['miigo_name'] = miigo_name
            serializer = SuperJacocoReportUserSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response({"code": 0})
            else:
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({"code": -1}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def make_report(self, data):
        token = self.request.auth
        url = "http://test-jacoco.ewan.cn/cov/triggerEnvCov"
        headers = {"Authorization": f"Bearer {token}"}

        res = requests.request("post", url=url, headers=headers, json=data)
        if res.json().get("code") == 200:
            return res.json()
        # logger.info(f"执行扫描结果报错：{res.text}")
        return 0

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_delete = 1
        instance.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(methods=["post"], detail=True)
    def refresh_report(self, request, pk):
        project_id = request.data.get("project_id")
        instance = SuperJacocoReportUser.objects.get(pk=pk)
        data = {
            "uuid": str(int(time.time() * 1000)),
            "type": instance.type,
            "gitUrl": instance.gitUrl,
            "baseVersion": instance.baseVersion,
            "nowVersion": instance.nowVersion,
            "address": instance.address,
            "port": instance.port,
            "refresh": False,
            "projectId": project_id,
            "nacos_space_name": instance.nacos_space_name,
            "nacos_service_name": instance.nacos_service_name,
            "miigoId": instance.miigoId,
            "miigo_name": instance.miigo_name,
            "blockClass": instance.blockClass
        }
        try:
            address = get_address_from_nacos(data)
        except IndexError as e:
            return Response({"code": 1, "msg": "NACOS找不到该项目的IP"}, status=status.HTTP_400_BAD_REQUEST)
        if address:
            # logger.info(f"【{instance}】使用nacos地址扫描")
            data["address"] = address
        res = self.make_report(data)
        if res:
            data["reporter"] = self.request.user.username
            serializer = SuperJacocoReportUserSerializer(data=data)
            if serializer.is_valid():
                instance.is_delete = 1
                instance.save()
                new_ins = serializer.save()
                return Response(serializer.data)
            else:
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({"code": -1}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(methods=["post"], detail=True)
    def related_miigo(self, request, pk):
        miigoId = request.data.get('miigoId')
        if not miigoId:
            return Response({"code": -1}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        try:
            name = get_miigo_name(miigoId)
        except Exception as e:
            return Response({"code": -1, "msg": "迭代ID有误"}, status=status.HTTP_400_BAD_REQUEST)
        else:
            if not name:
                return Response({"code": -1}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            obj = self.queryset.get(pk=pk)
            obj.miigo_name = name
            obj.miigoId = miigoId
            obj.save()
            return Response({"code": 0}, status=status.HTTP_201_CREATED)


class SonarProjectRecordViewSets(ModelViewSet):
    queryset = SonarReportRecord.objects.all()
    serializer_class = SonarReportSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = FreeStyleResultsSetPagination
    filterset_fields = ['area']

    @action(methods=['post'], detail=False)
    def fetch_all_record(self, request):
        get_sonar_report_task()
        return Response({'code': 0, 'msg': 'success'}, status=status.HTTP_200_OK)

    def get_queryset(self):
        project_id = self.request.query_params.get('project_id')
        if not project_id:
            return self.queryset.none()
        jenkins_name_list = Project.objects.get(id=project_id).jenkins_pro_name
        if not self.request.user.is_superuser:
            queryset = [item for item in self.queryset if
                        any(re.search(name, item.project) for name in jenkins_name_list)]
            if queryset:
                ids = [item.id for item in queryset]
                queryset = self.queryset.model.objects.filter(id__in=ids)
            else:
                queryset = self.queryset.none()

            return queryset
        return super().get_queryset()

    @action(detail=False, methods=['get'])
    def list_grouped_by_area(self, request):
        if not self.request.user.is_superuser:
            project_id = request.query_params.get('project_id')
            if not project_id:
                return Response({'detail': 'project_id is required'}, status=status.HTTP_400_BAD_REQUEST)

            jenkins_name_list = Project.objects.get(id=project_id).jenkins_pro_name
            queryset = [item for item in self.queryset if
                        any(re.search(name, item.project) for name in jenkins_name_list)]
            if queryset:
                ids = [item.id for item in queryset]
                queryset = self.queryset.model.objects.filter(id__in=ids)
            else:
                queryset = self.queryset.none()
        else:
            queryset = self.queryset

        # 按 area 分组
        areas = SonarProjectArea.objects.all()
        area_data = []
        for area in areas:
            area_records = queryset.filter(area=area)
            if area_records.exists():
                serializer = SonarReportSerializer(area_records, many=True)
                area_data.append({
                    'id': area.id,
                    'name': area.name,
                    'projects': serializer.data
                })

        return Response(area_data, status=status.HTTP_200_OK)


class SonarAreaViewSet(ModelViewSet):
    queryset = SonarProjectArea.objects.all()
    serializer_class = SonarProjectAreaSerializer
    permission_classes = [IsAuthenticated]

    @action(methods=['POST'], detail=False)
    def send_test(self, request):
        send_jacoco_reporter_for_weak()
        return Response({"msg": "success", "code": 0}, status=status.HTTP_200_OK)


class AreaBugSummaryViewSet(ModelViewSet):
    queryset = AreaBugSummary.objects.all()
    serializer_class = AreaBugSummarySerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def chart_data(self, request):
        # 获取查询参数
        area_id = request.query_params.get('area', None)

        # 根据 area_id 过滤数据，如果没有提供 area_id 则返回所有数据
        if area_id:
            queryset = AreaBugSummary.objects.filter(area_id=area_id).order_by('timestamp')
        else:
            queryset = AreaBugSummary.objects.all().order_by('timestamp')

        # 提取 xAxisData 和 seriesData
        timestamps = queryset.values_list('timestamp', flat=True)
        xAxisData = sorted(list(set(timestamps)))

        # 格式化 xAxisData 中的时间，并加上8小时
        xAxisData = [(ts + timedelta(hours=8)).strftime('%Y-%m-%d %H:%M:%S') for ts in xAxisData]

        areas = queryset.values_list('area__name', flat=True).distinct()

        seriesData = []
        for area in areas:
            area_data = queryset.filter(area__name=area)
            data = [entry.total_bugs for entry in area_data]
            seriesData.append({
                'name': area,
                'data': data
            })

        response_data = {
            'xAxisData': xAxisData,
            'seriesData': seriesData[0:1]
        }

        return Response(response_data, status=status.HTTP_200_OK)


class LokiMeegoStoryViewSet(ModelViewSet):
    queryset = LokiMeegoStory.objects.all()
    serializer_class = LokiMeegoStorySerializer
    permission_classes = [IsAuthenticated]

    @action(methods=["post"], detail=False)
    def loki_task(self, request):
        feishu_config = request.data.get("feishu_config")
        create_loki_meego_story.delay(feishu_config=feishu_config)
        return Response({"msg": "loki日志收集中", "code": 0}, status=status.HTTP_200_OK)

    @action(methods=["post"], detail=False)
    def compensate_create_story(self, request):
        day_from = request.data.pop("from")
        meego = None
        # meego = MiigoInterFaceManager()
        if meego is None:
            return Response({"msg": "Miigo interface not configured", "code": 0}, status=status.HTTP_200_OK)
        results = meego.create_loki_story(request.data, day_from)
        if results.get("code"):
            return Response({"msg": "补偿成功", "code": 1}, status=status.HTTP_201_CREATED)
        return Response({"msg": "补偿失败", "code": 1}, status=status.HTTP_200_OK)


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def destroy_story(request):
    work_item_id = request.data.get("payload", {}).get("id")
    queryset = LokiMeegoStory.objects.filter(meego_id=work_item_id)
    if queryset.exists():
        obj = queryset.first()
        obj.delete()
    logger.info(f"该需求ID找不到,id:{work_item_id}")
    return Response({"msg": "success", "code": 0}, status=status.HTTP_200_OK)


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def destroy_issue(request):
    work_item_id = request.data.get("payload", {}).get("id")
    queryset = LokiMeegoStory.objects.filter(meego_id=work_item_id)
    if queryset.exists():
        obj = queryset.first()
        obj.delete()
    logger.info(f"该缺陷ID找不到,id:{work_item_id}")
    return Response({"msg": "success", "code": 0}, status=status.HTTP_200_OK)
