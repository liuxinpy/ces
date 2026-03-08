from django.db import transaction
from rest_framework import viewsets, status, pagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import (
    CallbackInterfaces,
    ConditionLogic,
    HeaderCondition,
    QueryCondition,
    BodyCondition,
)
from .serializers import (
    CallbackInterfacesSerializer,
    ConditionLogicSerializer,
    ConditionLogicRetrieveSerializer,
    HeaderConditionSerializer,
    QueryConditionSerializer,
    BodyConditionSerializer,
    CallbackInterfacesRetrieveSerializer,
)
from .pagenation import FreeStyleResultsSetPagination


class ConditionLogicPagination(pagination.PageNumberPagination):
    page_size = 10  # 每页显示的数据条数
    page_size_query_param = "page_size"
    max_page_size = 100


class CallbackInterfacesViewSets(viewsets.ModelViewSet):
    queryset = CallbackInterfaces.objects.all().order_by("-id")
    serializer_class = CallbackInterfacesSerializer
    filterset_fields = ["medium"]
    pagination_class = FreeStyleResultsSetPagination

    def get_queryset(self):
        query_set = self.queryset
        medium_id = self.request.query_params.get("medium")
        if medium_id:
            query_set = query_set.filter(medium_id=medium_id)
        return query_set

    def get_serializer_class(self):
        conditions = [
            self.action == "retrieve",
            self.action == "update",
            self.action == "partial_update",
        ]
        if any(conditions):
            return CallbackInterfacesRetrieveSerializer
        return super().get_serializer_class()


class ConditionLogicViewSets(viewsets.ModelViewSet):
    queryset = ConditionLogic.objects.all().order_by("-id")
    serializer_class = ConditionLogicSerializer
    pagination_class = ConditionLogicPagination
    filterset_fields = ["callback_interface"]

    @action(methods=["post"], detail=False)
    def create_condition(self, request):
        name = request.data.get("name")
        callback_pk = request.data.get("intid")
        serializer_dict = {
            "Header_type": HeaderConditionSerializer,
            "Query_type": QueryConditionSerializer,
            "Body_type": BodyConditionSerializer,
        }

        condition_data = {
            "name": name,
            "callback_interface": callback_pk,
            "response_data": request.data.get("response_data"),
            "response_headers": request.data.get("response_headers"),
        }

        condition_serializer = ConditionLogicSerializer(data=condition_data)
        if condition_serializer.is_valid():
            condition_instance = condition_serializer.save()

            rule_list = []
            for rule_data in request.data.get("ruleForm", []):
                rule_data["logic"] = rule_data.get("logic")
                rule_data["field_name"] = rule_data.get("field_name")
                rule_data["field_value"] = rule_data.get("field_value")
                rule_data["logic"] = condition_instance.id

                rule_serializer = serializer_dict.get(rule_data.get("type_name"))(
                    data=rule_data
                )
                if rule_serializer.is_valid():
                    rule_instance = rule_serializer.save()
                    rule_list.append(rule_serializer.data)
            return Response(
                {
                    "condition": ConditionLogicSerializer(condition_instance).data,
                    "rules": rule_list,
                }
            )
        else:
            return Response(
                condition_serializer.errors, status=status.HTTP_400_BAD_REQUEST
            )

    @action(methods=["post"], detail=False)
    def update_condition(self, request):
        with transaction.atomic():
            condition_id = request.data.get("condition_id")
            condition_instance = ConditionLogic.objects.get(pk=condition_id)

            # 更新ConditionLogic实例的字段
            condition_instance.name = request.data.get("name")
            condition_instance.callback_interface = CallbackInterfaces.objects.get(
                pk=request.data.get("intid")
            )
            condition_instance.response_data = request.data.get("response_data")
            condition_instance.response_headers = request.data.get("response_headers")
            condition_instance.save()

            serializer_dict = {
                "Header_type": HeaderConditionSerializer,
                "Query_type": QueryConditionSerializer,
                "Body_type": BodyConditionSerializer,
            }
            model_dict = {
                "Header_type": HeaderCondition,
                "Query_type": QueryCondition,
                "Body_type": BodyCondition,
            }

            rule_identifiers = [
                (rule_data.get("type_name"), rule_data.get("id"))
                for rule_data in request.data.get("ruleForm", [])
            ]

            for model_key, model in model_dict.items():
                relevant_rule_ids = [
                    rule_id
                    for rule_type, rule_id in rule_identifiers
                    if rule_type == model_key
                ]
                model.objects.filter(logic=condition_instance).exclude(
                    pk__in=relevant_rule_ids
                ).delete()
            rule_list = []
            for rule_data in request.data.get("ruleForm", []):
                # 删除不需要直接设置的字段

                model = model_dict.get(rule_data.get("type_name"))
                rule_serializer_class = serializer_dict.get(rule_data.get("type_name"))
                rule_data.pop("type_name", None)
                rule_data.pop("create_time", None)
                rule_data.pop("update_time", None)
                rule_id = rule_data.get("id")

                # 获取或创建规则实例
                instance, created = model.objects.update_or_create(
                    pk=rule_id,
                    defaults={
                        **rule_data,
                        "logic": condition_instance,
                    },  # 在这里传递 ConditionLogic 实例
                )

                # 序列化实例
                serializer = rule_serializer_class(instance)
                rule_list.append(serializer.data)

            # 组织数据并返回
            return Response(
                {
                    "condition": ConditionLogicSerializer(condition_instance).data,
                    "rules": rule_list,
                }
            )

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ConditionLogicRetrieveSerializer
        return super().get_serializer_class()


class HeaderConditionViewSets(viewsets.ModelViewSet):
    queryset = HeaderCondition.objects.all()
    serializer_class = HeaderConditionSerializer


class QueryConditionViewSets(viewsets.ModelViewSet):
    queryset = QueryCondition.objects.all()
    serializer_class = QueryConditionSerializer


class BodyConditionViewSets(viewsets.ModelViewSet):
    queryset = BodyCondition.objects.all()
    serializer_class = BodyConditionSerializer
