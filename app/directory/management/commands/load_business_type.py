from django.core.management.base import BaseCommand, CommandError

from business_types import BUSINESS_TYPES, get_business_type
from directory.models import Category


class Command(BaseCommand):
    help = "Create or update categories for a business type, such as tattoo styles."

    def add_arguments(self, parser):
        parser.add_argument("business_type", choices=sorted(BUSINESS_TYPES))

    def handle(self, *args, business_type: str, **options):
        try:
            definition = get_business_type(business_type)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        for seed in definition.categories():
            Category.objects.update_or_create(
                slug=seed.slug,
                defaults={
                    "business_type": definition.key,
                    "name": seed.name,
                    "description": seed.description,
                },
            )
        count = Category.objects.filter(business_type=definition.key).count()
        self.stdout.write(
            self.style.SUCCESS(f"{count} categories for '{business_type}'.")
        )
