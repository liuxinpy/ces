from rest_framework.pagination import PageNumberPagination


class FreeStyleResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "pageSize"
    max_page_size = 10000
    page_query_param = "pageNum"
