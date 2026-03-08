import json
import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.decorators import action

from testplans.feishu_secret import data_to_card, request_body_work
from .models import GameCircle
from .serializers import GameCircleSerializer

logger = logging.getLogger("django")
feishu_host = (
    "https://open.feishu.cn/open-apis/bot/v2/hook/ef67df06-0418-48c7-bed7-8868124d4b51"
)
feishu_secret = "R0eoY7qiMVH0zygtMHK8ze"
# feishu_host = 'https://open.feishu.cn/open-apis/bot/v2/hook/3a9d054e-0c74-46f8-834c-119355a6293d'
# feishu_secret = 'j6id0ggmXf2p5DGhbSys3c'


class GameCircleViewSet(ModelViewSet):
    queryset = GameCircle.objects.all()
    serializer_class = GameCircleSerializer

    def perform_create(self, serializer):
        logger.info(self.request.data)

        data_to_card(self.request.data, feishu_host, feishu_secret)
        super().perform_create(serializer)

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)

        # 根据状态码修改返回数据
        if response.status_code == status.HTTP_201_CREATED:
            data = {"code": 0, "msg": "成功", "traceId": "4c9ddf9b"}
            response.data = data

        return response

    @action(methods=["get", "post"], detail=False)
    def callback(self, request):
        if request.method == "POST":
            meta = request.META.get("HTTP_SDKAPIVERSION")
            data = json.loads(request.body)

            logger.info(f"post请求回调接口的参数：{request.data},新老规则：{meta}")
            data_to_card(data, feishu_host, feishu_secret, meta)
        elif request.method == "GET":
            meta = request.META.get("HTTP_SDKAPIVERSION")
            logger.info(f"get请求回调接口的参数：{request.data},新老规则：{meta}")
            new_query_dict = request.GET.copy()
            new_query_dict._mutable = True
            request_body_work(new_query_dict, feishu_host, feishu_secret, meta)
        return Response({"msg": "ok"}, status=200)
