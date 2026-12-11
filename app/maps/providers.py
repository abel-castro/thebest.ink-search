from django.conf import settings

from maps.interface import MapsProvider


def get_maps_provider() -> MapsProvider:
    """Build the provider named in settings.MAPS_PROVIDER."""
    name = settings.MAPS_PROVIDER

    if name == "google":
        if not settings.GOOGLE_MAPS_KEY:
            raise RuntimeError("MAPS_PROVIDER=google needs GOOGLE_MAPS_KEY.")
        import googlemaps

        from maps.google import GoogleMapsProvider

        return GoogleMapsProvider(
            client=googlemaps.Client(key=settings.GOOGLE_MAPS_KEY)
        )

    if name == "demo":
        from maps.demo import DemoMapsProvider

        return DemoMapsProvider()

    raise RuntimeError(f"Unknown MAPS_PROVIDER '{name}'. Use 'google' or 'demo'.")
