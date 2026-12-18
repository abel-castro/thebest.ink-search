from django.db import models, transaction
from django.utils import timezone

from business_types import business_type_choices
from directory.models import Business, UUIDModel


class RunStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    RUNNING = "running", "Running"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"


class LogAction(models.TextChoices):
    FOUND_ON_MAP = "found_on_map", "Found on the map"
    DETAILS_FETCHED = "details_fetched", "Details fetched from the map provider"
    DETAILS_MISSING = "details_missing", "No website from the map provider"
    WEBSITE_ERROR = "website_error", "Website could not be read"
    NOT_RELEVANT = "not_relevant", "Website does not match the business type"
    PROFESSIONAL_CREATED = "professional_created", "Professional created"
    PROFESSIONAL_SKIPPED = "professional_skipped", "Professional skipped"
    EXTRACTION_FAILED = "extraction_failed", "Extraction failed"
    BUSINESS_UPDATED = "business_updated", "Business data updated from the website"
    LISTED = "listed", "Marked as listed"


class ResultStatus(models.TextChoices):
    WITH_PROFESSIONALS = "with_professionals", "With professionals"
    WITHOUT_PROFESSIONALS = "without_professionals", "Without professionals"
    SKIPPED_ALREADY_LISTED = "skipped_already_listed", "Skipped, already listed"
    SKIPPED_OPTED_OUT = "skipped_opted_out", "Skipped, opted out"
    SKIPPED_REJECTED = "skipped_rejected", "Skipped, rejected before"
    NOT_RELEVANT = "not_relevant", "Website does not match the business type"
    FAILED = "failed", "Failed"


# A business with one of these results is shown by the API after the run.
PUBLISHABLE_RESULTS = {
    ResultStatus.WITH_PROFESSIONALS,
    ResultStatus.WITHOUT_PROFESSIONALS,
}


class AnotherRunIsRunning(Exception):
    pass


class DiscoveryRun(UUIDModel):
    """A search for one business type in one place, such as tattoo studios in Salzburg."""

    business_type = models.CharField(max_length=40, choices=business_type_choices())
    place = models.CharField(
        max_length=255,
        help_text="City or region sent to the map provider, for example 'Salzburg, Austria'.",
    )
    status = models.CharField(
        max_length=20, choices=RunStatus.choices, default=RunStatus.PENDING
    )
    task_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.business_type} in {self.place} [{self.status}]"

    def start(self) -> str:
        """Mark the run as running and queue the pipeline task. Returns the task id.

        Only one run may be running at a time: two runs for the same place
        would create the same businesses twice and pay twice for every request.
        """
        from discovery.tasks import discovery_run_task

        with transaction.atomic():
            run = DiscoveryRun.objects.select_for_update().get(pk=self.pk)
            if run.status != RunStatus.PENDING:
                raise ValueError(f"Run {self.pk} is '{run.status}', not pending.")
            if DiscoveryRun.objects.filter(status=RunStatus.RUNNING).exists():
                raise AnotherRunIsRunning("Another discovery run is already running.")
            run.status = RunStatus.RUNNING
            run.started_at = timezone.now()
            run.save(update_fields=["status", "started_at"])

        # Queue the task only after the commit, so the worker sees the run as running.
        try:
            result = discovery_run_task.delay(str(self.pk))
        except Exception as exc:
            self.refresh_from_db()
            if self.status == RunStatus.RUNNING:
                self.mark_failed(f"Could not start the task: {exc}")
            raise
        DiscoveryRun.objects.filter(pk=self.pk).update(task_id=result.id or "")
        self.refresh_from_db()
        return result.id

    def mark_completed(self):
        self.status = RunStatus.COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at"])

    def mark_failed(self, error_message: str):
        self.status = RunStatus.FAILED
        self.completed_at = timezone.now()
        self.error_message = error_message
        self.save(update_fields=["status", "completed_at", "error_message"])

    def log(
        self, business: Business, action: LogAction, details: str = ""
    ) -> "DiscoveryRunLog":
        return DiscoveryRunLog.objects.create(
            run=self, business=business, action=action, details=details
        )


class DiscoveryRunLog(UUIDModel):
    """One thing that happened to one business during a run. Read it in the admin to debug a run."""

    run = models.ForeignKey(DiscoveryRun, on_delete=models.CASCADE, related_name="logs")
    business = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name="discovery_logs"
    )
    action = models.CharField(max_length=40, choices=LogAction.choices)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)

    def __str__(self):
        return f"{self.business} - {self.get_action_display()}"


class DiscoveryRunResult(UUIDModel):
    """The final outcome of a run for one business."""

    run = models.ForeignKey(
        DiscoveryRun, on_delete=models.CASCADE, related_name="results"
    )
    business = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name="discovery_results"
    )
    status = models.CharField(max_length=40, choices=ResultStatus.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)

    def __str__(self):
        return f"{self.business} - {self.get_status_display()}"
