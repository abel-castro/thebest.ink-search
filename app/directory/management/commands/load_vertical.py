from django.core.management.base import BaseCommand, CommandError

from directory.models import Category
from verticals import VERTICALS, get_vertical


class Command(BaseCommand):
    help = (
        "Create or update the categories of a vertical, for example the tattoo styles."
    )

    def add_arguments(self, parser):
        parser.add_argument("vertical", choices=sorted(VERTICALS))

    def handle(self, *args, vertical: str, **options):
        try:
            definition = get_vertical(vertical)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        for seed in definition.categories():
            Category.objects.update_or_create(
                slug=seed.slug,
                defaults={
                    "vertical": definition.key,
                    "name": seed.name,
                    "description": seed.description,
                },
            )
        count = Category.objects.filter(vertical=definition.key).count()
        self.stdout.write(self.style.SUCCESS(f"{count} categories for '{vertical}'."))
