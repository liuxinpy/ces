import functools
import json
import logging
import os
import time

from django.http import HttpResponse, JsonResponse
from django.urls import resolve, Resolver404
from django.conf import settings

from CallbackInterfaces.models import CallbackInterfaces, ConditionLogic
from medium.conditions import RunCase
from medium.run_logs import CaseRunLog
from testplans.feishu_secret import FeiShuBot

mock_uri = (
    "http://test-qa-platform.ewan.cn"
    if os.environ.get("ENV") == "Test"
    else "http://dev-qa-platform.ewan.cn"
)

logger = logging.getLogger("django")
def timing_decorator(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        response = func(*args, **kwargs)
        end_time = time.time()
        run_time = end_time - start_time
        if isinstance(response, (HttpResponse, JsonResponse)):
            content = json.loads(response.content)
            content["run_time"] = run_time
            response.content = json.dumps(content)
        return response

    return wrapper


@timing_decorator
class MockPlatform:
    def __init__(self, request):
        # logger.info('path_info',request.path_info)
        self.call_back_path = CallbackInterfaces.objects.get(path=request.path_info)
        if self.call_back_path:
            if str(self.call_back_path) =='压测mock接口':
                time.sleep(5)
            self.run = RunCase()
            midware = CustomEndpointMiddleware
            self.headers = midware.get_headers(request)
            self.body = midware.get_body(request)
            self.query = midware.get_query(request)
            self.query_string = (
                "&".join(
                    [
                        f"{key}={','.join(value)}"
                        for key, value in dict(self.query).items()
                    ]
                )
                if self.query
                else ""
            )
            self.url = (
                f"{mock_uri}{self.call_back_path.path}?{self.query_string}"
                if self.query_string
                else f"{mock_uri}{self.call_back_path.path}"
            )
            self.method = self.call_back_path.method
            self.status_code = self.call_back_path.status_code

    def mock_server(self):
        try:
            self.logic_instances = ConditionLogic.objects.filter(
                callback_interface=self.call_back_path, status=True
            ).order_by("-id")
            if self.logic_instances:
                response_data = self.run.main(
                    self.logic_instances,
                    self.call_back_path,
                    self.headers,
                    self.body,
                    self.query,
                )
                return self.success_response(response_data)
            else:
                return self.fail_response()
        except Exception as e:
            return self.exception_response(e)

    def success_response(self, response_data):
        state = (
            "fail"
            if response_data == {"msg": "所有条件断言失败or无断言选项"}
            else "success"
        )
        # 不需要预先序列化 response_data，JsonResponse 会处理
        response_content = {
            "url": self.url,
            "method": self.method,
            "status_code": int(self.status_code),
            "requests_header": self.headers,
            "response_body": response_data,  # 直接使用 response_data
            "requests_body": self.body,
            "state": state,
            "log_data": self.run.logs,
        }
        send_feishu_msg(self.call_back_path, response_content)
        return JsonResponse(response_content.get("response_body"), status=200)

    def fail_response(self):
        response_content = {
            "url": self.url,
            "method": self.method,
            "status_code": int(self.status_code),
            "requests_header": self.headers,
            "response_body": json.dumps({"msg": "请设置预期响应"}, ensure_ascii=False),
            "requests_body": self.body,
            "response_header": json.dumps(
                {"msg": "请设置预期响应头"}, ensure_ascii=False
            ),
            "state": "success",
            "log_data": self.run.logs,
        }
        send_feishu_msg(self.call_back_path, response_content)
        return JsonResponse(response_content.get("response_body"), status=200)

    def exception_response(self, e):
        state = "fail"
        response_content = {
            "url": self.url,
            "method": self.method,
            "status_code": int(self.status_code),
            "requests_header": self.headers,
            "response_body": str(e),
            "requests_body": self.body,
            "response_header": self.logic_instances.first().response_headers,
            "state": state,
            "log_data": self.run.logs,
        }
        send_feishu_msg(self.call_back_path, response_content)
        return JsonResponse(response_content.get("response_body"), status=200)


class CustomEndpointMiddleware(CaseRunLog):
    def __init__(self, get_response):
        super().__init__()
        self.get_response = get_response
        self.case_run_log = CaseRunLog()  # 创建 CaseRunLog 的实例

    def __call__(self, request):
        path = request.path_info
        # logger.info(f'请求头:{request.headers}')
        if request.headers.get('upgrade', '').lower() == 'websocket':
            # logger.info(f'websocket请求:{request.headers}')
            return self.get_response(request)  # 忽略 WebSocket 请求
        try:
            resolve(path)
            return self.get_response(request)
        except Resolver404:
            try:
                return MockPlatform(request).mock_server()
            except CallbackInterfaces.DoesNotExist:
                error_message = "error, 该路径不存在"
                response_content = json.dumps({"msg": error_message, "code": -1})
                return HttpResponse(
                    response_content, content_type="application/json", status=404
                )

    @staticmethod
    def get_headers(request):
        return {
            k.replace("HTTP_", "").lower(): v
            for k, v in request.META.items()
            if k.startswith("HTTP_")
        }

    @staticmethod
    def get_body(request):
        if request.method == "POST":
            # 确保请求体不为空
            if request.body:
                try:
                    # 尝试解析JSON数据
                    body_data = json.loads(request.body.decode("utf-8"), strict=False)
                    return body_data if body_data is not None else {}
                except json.JSONDecodeError:
                    # 如果JSON解析失败，则返回原始数据或空字符串
                    return request.body.decode("utf-8") or {}
            else:
                # 如果请求体为空，则返回一个空字典或其他默认值
                return {}

    @staticmethod
    def get_query(request):
        return request.GET


def send_feishu_msg(call_back_path, response_content):
    if call_back_path.feishu_host and call_back_path.feishu_secret:

        instance = FeiShuBot(call_back_path.feishu_secret)

        header = {
            k.replace("HTTP_", ""): v
            for k, v in response_content.get("requests_header").items()
        }
        query_string = response_content.get("url")
        data = {
            "msg_type": "text",
            "content": {
                "text": f"""
    name : {call_back_path.name}
    
    is_mock: True
    
    URI : {call_back_path.path}
    
    header : {header}
    
    query : {query_string}
    
    body : {response_content.get('requests_body')}
    
    resp : {response_content.get('response_body')}
                    """
            },
        }
        instance.send_msg(url=call_back_path.feishu_host, content=data)
    else:
        return 1
