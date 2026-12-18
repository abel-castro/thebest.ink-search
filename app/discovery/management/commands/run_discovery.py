from django.core.management.base import BaseCommand, CommandError

from business_types import BUSINESS_TYPES
from discovery.models import AnotherRunIsRunning, DiscoveryRun, RunStatus


class Command(BaseCommand):
    help = 'Run the discovery pipeline, for example: run_discovery tattoo "Salzburg, Austria"'

    def add_arguments(self, parser):
        parser.add_argument("business_type", choices=sorted(BUSINESS_TYPES))
        parser.add_argument(
            "place", help="City or region, for example 'Salzburg, Austria'."
        )

    def handle(self, *args, business_type: str, place: str, **options):
        run = DiscoveryRun.objects.create(business_type=business_type, place=place)
        try:
            run.start()
        except AnotherRunIsRunning as exc:
            raise CommandError(str(exc)) from exc

        run.refresh_from_db()
        if run.status == RunStatus.RUNNING:
            self.stdout.write(
                f"Run {run.pk} was queued. A Celery worker will process it."
            )
            return

        self.stdout.write(f"Run {run.pk}: {run.status}")
        if run.error_message:
            self.stdout.write(self.style.ERROR(run.error_message))
        for result in run.results.select_related("business"):
            self.stdout.write(
                f"  {result.business.name}: {result.get_status_display()}"
            )
        for log in run.logs.select_related("business"):
            self.stdout.write(
                f"    [{log.get_action_display()}] {log.business.name} {log.details}".rstrip()
            )
