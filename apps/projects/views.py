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

import datetime
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

import gitlab
import redis
import requests
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django_filters.rest_framework import DjangoFilterBackend

from requests.auth import HTTPBasicAuth
from rest_framework import status
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response

from testplans.feishu_secret import sonar_report_list, send_sonar_report_vchart
from testplans.sonar_report_to_feishu_bot import SonarReport, process_history_data
from .Aes_encrypt import encrypt
from .filters import InterFacesFilterSet
# from .jenkins_interface import JenkinsApi
# from .nacos_link import EwanNacos
from .pagenation import FreeStyleResultsSetPagination
from rest_framework.filters import OrderingFilter, SearchFilter

from .models import Project, InterFace, TestEnvi, InterfaceModule
from .serialazers import (
    ProjectSerializers,
    ProjectDetailSerializers,
    InterFaceSerializers,
    TestEnviSerializers, InterfaceModuleSerializers,
)
from .sonar_requset import tread_run
from users.models import User
from .permissions import UserPermissions
from .tasks import GitLabSshUrl, key_name

jenkins = None
# jenkins = JenkinsApi()
r = redis.from_url(settings.CELERY_BROKER_URL)


def _get_ssh_urls_from_cache():
    if r.exists(key_name):
        cached_data = r.lrange(key_name, 0, -1)
        if cached_data:
            return json.loads(cached_data[0])
    return None


class ProjectViewSet(ModelViewSet):
    queryset = Project.objects.all()
    serializer_class = ProjectSerializers
    permission_classes = [IsAuthenticated, UserPermissions]

    # 当获取项目详情时，使用ProjectDetailSerializers
    # 可以通过复写方法get_serializer_class来实现
    # 视图集有一个属性，叫action，它的值就是
    # list,retrieve,create,update,destroy分别和对应的请求对应

    def get_serializer_class(self):
        # 如果本次请求是获取详情则返回ProjectDetailSerializers序列化器
        if self.action == "retrieve":
            return ProjectDetailSerializers
        return super().get_serializer_class()

    def get_queryset(self):
        if self.request.user.is_superuser:
            return Project.objects.all()
        get = (
            User.objects.filter(pk=self.request.user.id)
            .first()
            .permisson_tester.all()
            .filter(menu__routers="allProject")
            .filter(get_permission=True)
        )
        if get:
            has_permission_project = [
                i.project_id
                for i in User.objects.filter(pk=self.request.user.id)
                .first()
                .permisson_tester.all()
            ]
            return self.queryset.filter(id__in=has_permission_project)
        else:
            return []

    # # 在视图集中，复写此方法，实现自定义的创建
    # def perform_create(self, serializer):
    #     serializer.save(leader=self.request.user)
    #  实现通过创建人过滤项目，只给创建项目的人看自己的项目
    # def get_queryset(self):
    #     return Project.objects.filter(leader=self.request.user)
    @action(methods=["get"], detail=False)
    def jenkins_search_project(self, request):
        query = request.GET.get("query")
        if jenkins is None:
            return Response({"msg": "Jenkins API not configured"})
        results = jenkins.jenkins_pro_query(query)
        return Response(results)

    @action(methods=["post"], detail=False)
    def stat_sonar_bugs_by_comments(self, request):
        keys = request.data.get('keys')
        sonar_report = SonarReport(keys)
        results = sonar_report.main()
        total_present = 0
        total_ago = 0

        for key, value in results.items():
            present_num_str = value[0].get('bugs', None) if len(value) > 0 else None
            ago_num_str = value[1].get('bugs', None) if len(value) > 1 else present_num_str
            present_num = int(present_num_str) if present_num_str else 0
            ago_num = int(ago_num_str) if ago_num_str else 0
            total_present += present_num
            total_ago += ago_num

            results[key].append({
                'total_present': present_num,
                'total_ago': ago_num,
                'change': present_num - ago_num
            })
        results['total_present'] = total_present
        results['total_ago'] = total_ago
        results['total_change'] = total_present - total_ago

        return Response(results, status=status.HTTP_200_OK)

    @action(methods=["get"], detail=False)
    def sonar(self, request):
        SONAR_SERVER = settings.SONAR_SERVER
        SONAR_USER = settings.SONAR_USER
        SONAR_PASSWORD = settings.SONAR_PASSWORD
        project_id = request.GET.get("project_id")
        jenkins_name_list = self.queryset.get(id=project_id).jenkins_pro_name
        res = requests.get(
            f"{SONAR_SERVER}/api/projects/search?p=1&ps=500",
            auth=HTTPBasicAuth(f"{SONAR_USER}", f"{SONAR_PASSWORD}"),
        ).json()
        if request.user.is_superuser:
            filtered_data = res.get("components")
        else:
            filtered_data = [
                item
                for item in res.get("components")
                if any(re.search(name, item["name"]) for name in jenkins_name_list)
            ]
        page = int(request.GET.get("page", 1))  # 第几页，默认第1页
        size = int(request.GET.get("size", 10))  # 一页多少条数据，默认10条数据
        total = len(filtered_data)
        res = filtered_data[(page - 1) * size: page * size]
        keys = ",".join([item.get("key") for item in res])
        sonar_report = SonarReport(keys)
        history_results = [v[0] for k, v in sonar_report.main().items()]
        # sonar_response = tread_run(SONAR_SERVER, SONAR_USER, SONAR_PASSWORD, res)
        resp = {"total": total, "results": history_results}

        return Response(json.loads(json.dumps(resp, cls=DjangoJSONEncoder)), status=200)

    @action(methods=["get"], detail=False)
    def get_sonar_report_all_data(self, request):
        key = request.GET.get("key")
        historys = SonarReport.get_project_history_func(key)
        history_results = process_history_data(historys)
        resp = {"msg": "success", "results": history_results}

        return Response(json.loads(json.dumps(resp, cls=DjangoJSONEncoder)), status=200)

    @action(methods=["get"], detail=False)
    def get_class_over_1000_rows(self, request):
        key = request.GET.get('key')
        res = SonarReport.get_file_metrics(key)
        return Response({'results': res}, status=status.HTTP_200_OK)

    @action(methods=["post"], detail=False)
    def test_1(self, request):
        # keys = "meta-data-api,aggregate-meta-data-admin,game-distribute-admin,aggre-api-app,aggre-api-gateway,skyeye-user-center,skyeye-ehr,skyeye-user-center,skyeye-ad-global-xmp,skyeye-ad-advert,skyeye-srm,skyeye-ams"
        # key_list = [i for i in keys.split(',')]
        #
        # for key in key_list:
        #     sonar_report = SonarReport(key)
        #     history_results_for_sonar_card = [v for k, v in sonar_report.main().items()]
        #     historys = SonarReport.get_project_history_func(key)
        #     history_results = process_history_data(historys)
        #     sonar_report_list(key,history_results_for_sonar_card, history_results,
        #                       'https://open.feishu.cn/open-apis/bot/v2/hook/d0ffabec-5bae-4744-b9bc-ca3260cbe8aa',
        #                       'I4EY0k2ERtimvOifQn4Wsh')
        feishu_config = request.data.get("feishu_config")
        if not feishu_config:
            return "请传入飞书机器人配置"
        # sonar_report = SonarReport("universal-sdk:sdk,universal-sdk:superh5,supersdk:Android,XCSuperSDK")
        sonar_report = SonarReport(feishu_config.get("plan_args"))
        history_results = sonar_report.main()
        error_list = []
        for project_key, histories in history_results.items():
            historys_table = SonarReport.get_project_history_func(project_key)
            history_results_table = process_history_data(historys_table)
            history_timestamp = int(
                datetime.datetime.strptime(
                    histories[0]["date"], "%Y-%m-%d %H:%M:%S"
                ).timestamp()
            )
            # sign = check_uuid_in_redis_for_sonar(history_timestamp)
            # if not sign: continue
            try:
                res = sonar_report_list(
                    project_key,
                    histories,
                    history_results_table,
                    feishu_config.get("feishu_host"),
                    feishu_config.get("feishu_key"),
                )
            except Exception as e:
                error_list.append(e)
                break
        return Response({"msg": error_list}, status=status.HTTP_200_OK)
        # if res.get('StatusCode') == 0:
        #     r.lpush(sonar_report_list_redis, history_timestamp)

        # logger.info('history_results', history_results)

        return Response({"msg": "success"}, status=status.HTTP_204_NO_CONTENT)

    @action(methods=["post"], detail=False)
    def clear_redis(self, request):
        redis_key = request.data.get("key")
        uri = settings.CELERY_BROKER_URL
        r = redis.from_url(uri)

        # 清空指定的 Redis 键
        deleted_count = r.delete(redis_key)
        return Response({"msg": f"{deleted_count}"}, status=status.HTTP_200_OK)

    @action(methods=["get"], detail=False)
    def aes_encrypt(self, request):
        ts = int(time.time())
        data = f'{{"token": "{request.auth.token.decode()}", "ts": {ts}}}'
        key_str = f"oWTpYLDw4QJ1Bvyo"
        # key_str = key_str[-16:].zfill(16)
        encrypted_data = encrypt(key=key_str, raw=data)
        return Response({"aes": encrypted_data}, status=200)

    @action(methods=["get"], detail=False)
    def get_gitlab_detail(self, request):

        ssh_urls_dict = _get_ssh_urls_from_cache()

        if not ssh_urls_dict:
            ssh_urls_dict = GitLabSshUrl().ssh_urls_dict

        return Response({"ssh_urls": ssh_urls_dict}, status=status.HTTP_200_OK)

    @action(methods=['get'], detail=False)
    def push_ssh_data_to_redis(self, request):
        obj = GitLabSshUrl()
        return Response({'msg': 'success', 'code': 0}, status=status.HTTP_200_OK)

    @action(methods=["get"], detail=False)
    def get_namespace_list(self, request):
        return Response({"msg": "Nacos not configured"}, status=200)
        # space_list = EwanNacos().namespace_list
        # return Response(space_list, status=200)

    @action(methods=["get"], detail=False)
    def service_list(self, request):
        return Response({"msg": "Nacos not configured"}, status=200)
        # services = EwanNacos().get_service_list(request.GET.get("space_name"))
        # return Response(services, status=200)

    @action(methods=["get"], detail=False)
    def get_service_detail(self, request):
        return Response({"msg": "Nacos not configured"}, status=200)
        # instance_detail = EwanNacos().get_service_detail(
        #     request.GET.get("service_name"), request.GET.get("space_name")
        # )
        # return Response(instance_detail, status=200)


class InterFaceViewSet(ModelViewSet):
    queryset = InterFace.objects.all().order_by("id")
    serializer_class = InterFaceSerializers
    permission_classes = [IsAuthenticated]
    filterset_fields = ['project', 'type', 'module']
    pagination_class = FreeStyleResultsSetPagination
    filter_backends = [DjangoFilterBackend, OrderingFilter, SearchFilter]
    search_fields = ["name"]
    filterset_class = InterFacesFilterSet

    def perform_create(self, serializer):
        module_id = self.request.data.get('module')
        module = InterfaceModule.objects.get(pk=module_id)
        username = self.request.user.username
        serializer.save(module=module, create_user_name=username, update_user_name=username)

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

    @action(methods=['post'], detail=False)
    def batch_migrate(self, request):
        ids = request.data.get('interfaceIds')
        module_id = request.data.get('moduleId')

        if not ids or not module_id:
            return Response({"detail": "非法参数"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            module = InterfaceModule.objects.get(pk=module_id)
        except InterfaceModule.DoesNotExist:
            return Response({"detail": "找不到该模块"}, status=status.HTTP_404_NOT_FOUND)

        interfaces = InterFace.objects.filter(id__in=ids)
        interfaces.update(module=module)

        return Response({"detail": "批量迁移成功"}, status=status.HTTP_200_OK)

    def perform_update(self, serializer):
        username = self.request.user.username
        serializer.save(update_user_name=username)


class TestEnviViewSet(ModelViewSet):
    queryset = TestEnvi.objects.all()
    serializer_class = TestEnviSerializers
    permission_classes = [IsAuthenticated]
    filterset_fields = [
        "project",
    ]


class InterfaceModuleViewSet(ModelViewSet):
    queryset = InterfaceModule.objects.all()
    serializer_class = InterfaceModuleSerializers
    permission_classes = [IsAuthenticated]
    filterset_fields = [
        "project",
    ]

    def perform_create(self, serializer):
        username = self.request.user.username
        serializer.save(create_user_name=username, update_user_name=username)

    def perform_update(self, serializer):
        username = self.request.user.username
        serializer.save(update_user_name=username)


