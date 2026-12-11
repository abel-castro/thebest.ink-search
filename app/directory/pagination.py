from rest_framework.pagination import LimitOffsetPagination


class CappedLimitOffsetPagination(LimitOffsetPagination):
    """Limit/offset pagination with an upper bound, so one request cannot ask for every row."""

    max_limit = 100
