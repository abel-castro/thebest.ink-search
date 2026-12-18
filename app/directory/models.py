from uuid import uuid4

from django.contrib.gis.db import models as geomodels
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import models
from django.utils.text import slugify

from business_types import business_type_choices


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)

    class Meta:
        abstract = True


class VisibilityStatus(models.TextChoices):
    # Found by the pipeline but not checked yet. Not shown by the API.
    DISCOVERED = "discovered", "Discovered"
    # Shown by the API.
    LISTED = "listed", "Listed"
    # The website did not look like this trade. Later runs skip it.
    REJECTED = "rejected", "Rejected"
    # The business asked to be removed. Later runs skip it.
    OPTED_OUT = "opted_out", "Opted out"


def unique_slug(model: type[models.Model], value: str, exclude_pk=None) -> str:
    base = slugify(value) or "item"
    slug = base
    counter = 1
    while model._default_manager.filter(slug=slug).exclude(pk=exclude_pk).exists():
        counter += 1
        slug = f"{base}-{counter}"
    return slug


class Category(UUIDModel):
    """Something a professional specialises in, for example a tattoo style."""

    business_type = models.CharField(max_length=40, choices=business_type_choices())
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ("business_type", "name")
        verbose_name_plural = "categories"
        constraints = [
            models.UniqueConstraint(
                fields=["business_type", "name"], name="unique_category_name"
            )
        ]

    def __str__(self):
        return self.name


class BusinessQuerySet(models.QuerySet):
    def listed(self):
        return self.filter(visibility_status=VisibilityStatus.LISTED)

    def discovered(self):
        return self.filter(visibility_status=VisibilityStatus.DISCOVERED)

    def nearby(self, point: Point, radius_km: float):
        return (
            self.filter(location__distance_lte=(point, D(km=radius_km)))
            .annotate(distance=Distance("location", point))
            .order_by("distance", "name")
        )


class Business(UUIDModel):
    """A place found on the map, for example a tattoo studio or a dental practice."""

    business_type = models.CharField(
        max_length=40, choices=business_type_choices(), db_index=True
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    address = models.CharField(max_length=255, blank=True)
    country_code = models.CharField(
        max_length=2, blank=True, db_index=True, help_text="ISO 3166-1 alpha-2 code"
    )
    location = geomodels.PointField(geography=True, srid=4326, null=True, blank=True)
    website = models.URLField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    about = models.TextField(blank=True)

    provider_type = models.CharField(max_length=20, blank=True)
    provider_id = models.CharField(
        max_length=255,
        blank=True,
        help_text="The id of the business at the map provider. Google calls it place_id.",
    )

    visibility_status = models.CharField(
        max_length=20,
        choices=VisibilityStatus.choices,
        default=VisibilityStatus.DISCOVERED,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = BusinessQuerySet.as_manager()

    class Meta:
        ordering = ("name",)
        verbose_name_plural = "businesses"
        constraints = [
            models.UniqueConstraint(
                fields=["provider_type", "provider_id"],
                condition=~models.Q(provider_id=""),
                name="unique_provider_id",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Business, self.name, exclude_pk=self.pk)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProfessionalQuerySet(models.QuerySet):
    def listed(self):
        return self.filter(
            visibility_status=VisibilityStatus.LISTED,
            business__visibility_status=VisibilityStatus.LISTED,
        )


class Professional(UUIDModel):
    """A person who works at a business, for example a tattoo artist or a dentist."""

    business = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name="professionals"
    )
    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)
    slug = models.SlugField(max_length=320, unique=True, blank=True)
    about = models.TextField(blank=True)
    # Contact data as published on the business website.
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    instagram = models.URLField(blank=True)
    facebook = models.URLField(blank=True)
    active_since = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="The year the person started working in the trade.",
    )
    categories = models.ManyToManyField(
        Category, blank=True, related_name="professionals"
    )

    visibility_status = models.CharField(
        max_length=20,
        choices=VisibilityStatus.choices,
        default=VisibilityStatus.DISCOVERED,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProfessionalQuerySet.as_manager()

    class Meta:
        ordering = ("first_name", "last_name")

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(
                Professional,
                f"{self.full_name} {self.business.slug}",
                exclude_pk=self.pk,
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return self.full_name or str(self.pk)


class Place(UUIDModel):
    """A city or town, used by clients to turn a typed place name into coordinates."""

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    country_code = models.CharField(max_length=2)
    location = geomodels.PointField(geography=True, srid=4326)
    is_featured = models.BooleanField(default=False)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name
