from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from projects.models import InterFace


class FreeStyleResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "pageSize"
    page_query_param = "pageNum"
    max_page_size = 10000
