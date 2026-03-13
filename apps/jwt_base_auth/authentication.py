import logging

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import AuthenticationFailed

logger = logging.getLogger("django")


class CustomJWTAuthentication(JWTAuthentication):  # 关键点：继承自 JWTAuthentication
    def authenticate(self, request):
        # 先尝试从标准 Authorization 头获取令牌
        auth_header = request.headers.get("Authorization")
        if auth_header:
            try:
                return super().authenticate(request)  # 调用父类 JWTAuthentication 的认证逻辑
            except AuthenticationFailed:
                # 清理无效头避免干扰后续处理
                if "HTTP_AUTHORIZATION" in request.META:
                    del request.META["HTTP_AUTHORIZATION"]

        # 如果标准头不存在或验证失败，尝试从 Token 头获取
        header_data = request.data.get("header")
        if header_data:
            token_header = header_data.get("token")
            if token_header:
                # 模拟标准 Authorization 头（注意添加 Bearer 前缀）
                request.META["HTTP_AUTHORIZATION"] = f"Bearer {token_header}"
                try:
                    return super().authenticate(request)
                except AuthenticationFailed:
                    # 清理无效头
                    if "HTTP_AUTHORIZATION" in request.META:
                        del request.META["HTTP_AUTHORIZATION"]
                    return None

        # 无有效令牌
        return None
