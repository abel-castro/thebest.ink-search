from django.urls import path
from rest_framework import routers

from directory.views import (
    BusinessViewSet,
    CategoryViewSet,
    PlaceSearchViewSet,
    ProfessionalViewSet,
)

# The paths keep the names from TheBest.Ink, where businesses were tattoo studios,
# professionals were artists and categories were styles.
router = routers.DefaultRouter()
router.register("studios", BusinessViewSet, basename="studio")
router.register("artists", ProfessionalViewSet, basename="artist")
router.register("styles", CategoryViewSet, basename="style")

urlpatterns = [
    path(
        "places/search/",
        PlaceSearchViewSet.as_view({"get": "list"}),
        name="place-search",
    ),
    *router.urls,
]
