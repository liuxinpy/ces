

from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/rar_handler/', consumers.RarHandlerConsumer.as_asgi()),
]
