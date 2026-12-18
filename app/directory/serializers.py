from django.conf import settings
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from business_types import business_type_choices
from directory.models import Business, Category, Place, Professional


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["name", "slug", "description", "business_type"]


class CoordinatesSerializer(serializers.Serializer):
    lat = serializers.FloatField()
    long = serializers.FloatField()


@extend_schema_field(CoordinatesSerializer)
class LocationField(serializers.Field):
    def to_representation(self, value):
        return {"lat": value.y, "long": value.x}


class BusinessSummarySerializer(serializers.ModelSerializer):
    location = LocationField()

    class Meta:
        model = Business
        fields = [
            "name",
            "slug",
            "business_type",
            "address",
            "country_code",
            "location",
        ]


class ProfessionalSerializer(serializers.ModelSerializer):
    categories = CategorySerializer(many=True)
    business = BusinessSummarySerializer()
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = Professional
        fields = [
            "first_name",
            "last_name",
            "slug",
            "about",
            "email",
            "phone",
            "instagram",
            "facebook",
            "active_since",
            "categories",
            "business",
            "distance_km",
        ]

    def get_distance_km(self, obj) -> float | None:
        distance = getattr(obj, "distance", None)
        return round(distance.km, 2) if distance is not None else None


class ProfessionalInBusinessSerializer(ProfessionalSerializer):
    class Meta(ProfessionalSerializer.Meta):
        fields = [
            field for field in ProfessionalSerializer.Meta.fields if field != "business"
        ]


class BusinessSerializer(serializers.ModelSerializer):
    location = LocationField()
    professionals = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = [
            "name",
            "slug",
            "business_type",
            "address",
            "country_code",
            "location",
            "website",
            "phone",
            "email",
            "about",
            "professionals",
            "distance_km",
        ]

    @extend_schema_field(ProfessionalInBusinessSerializer(many=True))
    def get_professionals(self, obj):
        listed = getattr(obj, "listed_professionals", None)
        if listed is None:
            listed = Professional.objects.listed().filter(business=obj)
        return ProfessionalInBusinessSerializer(
            listed, many=True, context=self.context
        ).data

    def get_distance_km(self, obj) -> float | None:
        distance = getattr(obj, "distance", None)
        return round(distance.km, 2) if distance is not None else None


class PlaceSerializer(serializers.ModelSerializer):
    location = LocationField()

    class Meta:
        model = Place
        fields = ["name", "slug", "country_code", "location", "is_featured"]


class DirectoryFilterSerializer(serializers.Serializer):
    """Query parameters shared by the list endpoints."""

    business_type = serializers.ChoiceField(
        choices=business_type_choices(), required=False
    )
    country_code = serializers.CharField(min_length=2, max_length=2, required=False)
    styles = serializers.CharField(
        required=False, help_text="Comma separated category slugs. Matches any of them."
    )

    def validate_country_code(self, value: str) -> str:
        return value.upper()

    def validate_styles(self, value: str) -> list[str]:
        return [slug.strip() for slug in value.split(",") if slug.strip()]


class NearbyQuerySerializer(DirectoryFilterSerializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    long = serializers.FloatField(min_value=-180, max_value=180)
    radius = serializers.FloatField(
        required=False,
        help_text="Radius in kilometres.",
    )

    def validate_radius(self, value: float) -> float:
        if not settings.MIN_RADIUS <= value <= settings.MAX_RADIUS:
            raise serializers.ValidationError(
                f"The radius must be between {settings.MIN_RADIUS} and {settings.MAX_RADIUS} km."
            )
        return value
