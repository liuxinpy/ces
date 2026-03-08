from rest_framework.pagination import PageNumberPagination
from django.core.paginator import EmptyPage, Page
from rest_framework.response import Response

class FreeStyleResultsSetPagination(PageNumberPagination):
    page_size = 5
    page_size_query_param = "pageSize"
    max_page_size = 10000

    def paginate_queryset(self, queryset, request, view=None):
        page_size = self.get_page_size(request)
        if not page_size:
            return None

        paginator = self.django_paginator_class(queryset, page_size)
        page_number = request.query_params.get(self.page_query_param, 1)

        try:
            page_number = int(page_number)
        except ValueError:
            page_number = 1

        try:
            self.page = paginator.page(page_number)
        except EmptyPage:
            self.page = Page([], number=page_number, paginator=paginator)

        if paginator.num_pages > 1 and self.template is not None:
            self.display_page_controls = True

        self.request = request
        return list(self.page)

    def get_paginated_response(self, data):
        try:
            next_link = self.get_next_link()
            previous_link = self.get_previous_link()
        except EmptyPage:
            next_link = None
            previous_link = None

        return Response({
            'count': self.page.paginator.count,
            'next': next_link,
            'previous': previous_link,
            'results': data
        })
