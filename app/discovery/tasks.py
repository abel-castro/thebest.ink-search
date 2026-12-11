import logging

from celery import shared_task

from discovery.models import DiscoveryRun, RunStatus

logger = logging.getLogger(__name__)


def default_services():
    from discovery.extraction import get_extractor
    from discovery.pipeline import PipelineServices
    from maps.providers import get_maps_provider
    from scraping.fetch import get_page_fetcher

    return PipelineServices(
        maps=get_maps_provider(),
        fetcher=get_page_fetcher(),
        extractor=get_extractor(),
    )


@shared_task
def discovery_run_task(run_id: str) -> None:
    from discovery.pipeline import run_pipeline

    run = DiscoveryRun.objects.get(pk=run_id)
    if run.status != RunStatus.RUNNING:
        logger.error("Run %s is '%s', not running. Nothing to do.", run_id, run.status)
        return

    try:
        summary = run_pipeline(run, default_services())
    except Exception as exc:
        logger.exception("Run %s failed.", run_id)
        run.mark_failed(str(exc))
        return

    run.mark_completed()
    logger.info("Run %s completed: %s", run_id, summary)
