from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.measure import D
from django.db.models import Prefetch, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from directory.models import Business, Category, Place, Professional
from directory.serializers import (
    BusinessSerializer,
    CategorySerializer,
    DirectoryFilterSerializer,
    NearbyQuerySerializer,
    PlaceSerializer,
    ProfessionalSerializer,
)
from maps.interface import Coordinates

FILTER_PARAMETERS = [
    OpenApiParameter(
        "business_type", str, description="For example 'tattoo' or 'dentist'."
    ),
    OpenApiParameter(
        "country_code", str, description="ISO 3166-1 alpha-2 code, for example 'AT'."
    ),
    OpenApiParameter("styles", str, description="Comma separated category slugs."),
]
NEARBY_PARAMETERS = [
    OpenApiParameter(
        "lat", float, required=True, description="Latitude, for example 47.8"
    ),
    OpenApiParameter(
        "long", float, required=True, description="Longitude, for example 13.04"
    ),
    OpenApiParameter("radius", float, description="Kilometres. The default is 30."),
    *FILTER_PARAMETERS,
]


def _validated(serializer_class, request) -> dict:
    serializer = serializer_class(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class DirectoryViewSet(viewsets.ReadOnlyModelViewSet):
    lookup_field = "slug"
    # Field paths from this viewset's model to the business and to the categories.
    business_path: str
    categories_path: str

    def filter_queryset(self, queryset):
        filters = _validated(DirectoryFilterSerializer, self.request)
        return self.apply_filters(queryset, filters)

    def apply_filters(self, queryset, filters: dict):
        prefix = f"{self.business_path}__" if self.business_path else ""
        if business_type := filters.get("business_type"):
            queryset = queryset.filter(**{f"{prefix}business_type": business_type})
        if country := filters.get("country_code"):
            queryset = queryset.filter(**{f"{prefix}country_code": country})
        if categories := filters.get("styles"):
            queryset = queryset.filter(
                **{f"{self.categories_path}__slug__in": categories}
            )
            queryset = queryset.distinct()
        return queryset

    def nearby_response(self, request):
        query = _validated(NearbyQuerySerializer, request)
        point = Coordinates(lat=query["lat"], long=query["long"]).to_point()
        radius = query.get("radius", settings.DEFAULT_RADIUS)

        queryset = self.nearby_queryset(point, radius)
        if query.get("styles"):
            # Filter on ids so DISTINCT does not clash with the ORDER BY distance.
            matching = self.apply_filters(self.get_queryset(), query).values("pk")
            queryset = queryset.filter(pk__in=matching)
        else:
            queryset = self.apply_filters(queryset, query)

        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)


@extend_schema(parameters=FILTER_PARAMETERS)
class BusinessViewSet(DirectoryViewSet):
    """Listed businesses with the listed professionals who work there."""

    serializer_class = BusinessSerializer
    business_path = ""
    categories_path = "professionals__categories"

    def get_queryset(self):
        return Business.objects.listed().prefetch_related(
            Prefetch(
                "professionals",
                queryset=Professional.objects.listed().prefetch_related("categories"),
                to_attr="listed_professionals",
            )
        )

    def nearby_queryset(self, point, radius):
        return self.get_queryset().nearby(point, radius)

    @extend_schema(
        parameters=NEARBY_PARAMETERS, responses=BusinessSerializer(many=True)
    )
    @action(detail=False, methods=["get"])
    def nearby(self, request):
        """Businesses within the radius, nearest first."""
        return self.nearby_response(request)


@extend_schema(parameters=FILTER_PARAMETERS)
class ProfessionalViewSet(DirectoryViewSet):
    """Listed professionals with the business they work at."""

    serializer_class = ProfessionalSerializer
    business_path = "business"
    categories_path = "categories"

    def get_queryset(self):
        return (
            Professional.objects.listed()
            .select_related("business")
            .prefetch_related("categories")
        )

    def nearby_queryset(self, point, radius):
        return (
            self.get_queryset()
            .filter(business__location__distance_lte=(point, D(km=radius)))
            .annotate(distance=Distance("business__location", point))
            .order_by("distance", "first_name", "last_name")
        )

    @extend_schema(
        parameters=NEARBY_PARAMETERS, responses=ProfessionalSerializer(many=True)
    )
    @action(detail=False, methods=["get"])
    def nearby(self, request):
        """Professionals who work at a business within the radius, nearest first."""
        return self.nearby_response(request)


@extend_schema(parameters=[OpenApiParameter("business_type", str)])
class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CategorySerializer
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        queryset = Category.objects.all()
        if business_type := self.request.query_params.get("business_type"):
            queryset = queryset.filter(business_type=business_type)
        return queryset


@extend_schema(
    parameters=[
        OpenApiParameter(
            "q", str, required=True, description="Part of the place name."
        ),
        OpenApiParameter("limit", int, description="1 to 25, the default is 10."),
    ]
)
class PlaceSearchViewSet(viewsets.ViewSet):
    """Find a place by name, for example to turn "salz" into the coordinates of Salzburg."""

    serializer_class = PlaceSerializer

    def list(self, request):
        query = request.query_params.get("q", "").strip()
        if not query:
            raise ValidationError({"q": "This query parameter is required."})
        try:
            limit = max(1, min(int(request.query_params.get("limit", 10)), 25))
        except ValueError:
            raise ValidationError({"limit": "Must be a number."}) from None

        places = Place.objects.filter(
            Q(name__icontains=query) | Q(slug__icontains=query)
        ).order_by("-is_featured", "name")[:limit]
        return Response(PlaceSerializer(places, many=True).data)
