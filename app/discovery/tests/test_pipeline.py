from unittest import mock

import httpx
import pytest
from django.core.management import call_command

from directory.models import Business, Professional, VisibilityStatus
from discovery.extraction import BusinessData, ProfessionalData
from discovery.models import (
    AnotherRunIsRunning,
    DiscoveryRun,
    LogAction,
    ResultStatus,
    RunStatus,
)
from discovery.pipeline import country_code_from_address, run_pipeline

pytestmark = pytest.mark.django_db


def new_run(
    business_type="tattoo", place="Salzburg, Austria", status=RunStatus.RUNNING
):
    return DiscoveryRun.objects.create(
        business_type=business_type, place=place, status=status
    )


def results_by_business(run):
    return {
        result.business.name: result.status
        for result in run.results.select_related("business")
    }


def test_full_run_lists_relevant_businesses_with_their_people(
    demo_services, tattoo_categories
):
    run = new_run()

    summary = run_pipeline(run, demo_services)

    assert summary == {"found": 4, "with_website": 3, "listed": 2}
    assert results_by_business(run) == {
        "Inkwell Tattoo Collective": ResultStatus.WITH_PROFESSIONALS,
        "Black Pine Tattoo": ResultStatus.WITH_PROFESSIONALS,
        "Silver Ring Piercing": ResultStatus.NOT_RELEVANT,
    }

    inkwell = Business.objects.get(name="Inkwell Tattoo Collective")
    assert inkwell.visibility_status == VisibilityStatus.LISTED
    assert inkwell.country_code == "AT"
    assert inkwell.email == "hello@inkwell-tattoo.example"
    assert sorted(p.full_name for p in Professional.objects.listed()) == [
        "Jonas Feldner",
        "Lena Hofer",
        "Mara Lindqvist",
    ]
    mara = Professional.objects.get(first_name="Mara")
    assert sorted(mara.categories.values_list("slug", flat=True)) == [
        "fine-line-minimalist",
        "script-lettering",
    ]

    piercing = Business.objects.get(name="Silver Ring Piercing")
    assert piercing.visibility_status == VisibilityStatus.REJECTED
    no_website = Business.objects.get(name="Studio Without Website")
    assert no_website.visibility_status == VisibilityStatus.DISCOVERED
    assert run.logs.filter(
        business=no_website, action=LogAction.DETAILS_MISSING
    ).exists()


def test_second_run_does_not_create_the_same_businesses_again(demo_services):
    run_pipeline(new_run(), demo_services)
    DiscoveryRun.objects.update(status=RunStatus.COMPLETED)

    summary = run_pipeline(new_run(), demo_services)

    assert summary == {"found": 0, "with_website": 0, "listed": 0}
    assert Business.objects.filter(business_type="tattoo").count() == 4


def test_team_page_is_read_together_with_the_home_page(demo_services):
    extractor = mock.Mock(wraps=demo_services.extractor)
    demo_services.extractor = extractor

    run_pipeline(new_run(), demo_services)

    texts = [call.kwargs["text"] for call in extractor.extract.call_args_list]
    inkwell_text = next(text for text in texts if "Inkwell" in text)
    assert "Mara Lindqvist" in inkwell_text  # only on /team/


def test_extraction_error_marks_the_business_failed_and_keeps_it_hidden(demo_services):
    demo_services.extractor = mock.Mock()
    demo_services.extractor.extract.side_effect = RuntimeError("model is down")
    run = new_run()

    summary = run_pipeline(run, demo_services)

    assert summary["listed"] == 0
    assert results_by_business(run)["Inkwell Tattoo Collective"] == ResultStatus.FAILED
    assert run.logs.filter(
        action=LogAction.EXTRACTION_FAILED, details="model is down"
    ).exists()
    assert not Business.objects.listed().exists()


def test_people_without_name_or_contact_are_skipped(demo_services):
    demo_services.extractor = mock.Mock()
    demo_services.extractor.extract.return_value = BusinessData(
        professionals=[
            ProfessionalData(first_name="", last_name="", email="a@b.test"),
            ProfessionalData(first_name="Quiet", last_name="Person"),
            ProfessionalData(
                first_name="Reachable", email="not an email", phone="0662 1"
            ),
        ]
    )

    run_pipeline(new_run(), demo_services)

    assert list(Professional.objects.values_list("first_name", "email").distinct()) == [
        ("Reachable", "")
    ]


def test_business_listed_without_people_when_none_were_found(demo_services):
    demo_services.extractor = mock.Mock()
    demo_services.extractor.extract.return_value = BusinessData(about="A studio.")
    run = new_run()

    run_pipeline(run, demo_services)

    assert (
        results_by_business(run)["Black Pine Tattoo"]
        == ResultStatus.WITHOUT_PROFESSIONALS
    )
    assert (
        Business.objects.get(name="Black Pine Tattoo").visibility_status
        == VisibilityStatus.LISTED
    )


def test_start_refuses_a_second_running_run():
    new_run(status=RunStatus.RUNNING)
    pending = new_run(status=RunStatus.PENDING)

    with pytest.raises(AnotherRunIsRunning):
        pending.start()

    pending.refresh_from_db()
    assert pending.status == RunStatus.PENDING


def test_task_marks_run_failed_when_a_service_breaks(settings):
    settings.MAPS_PROVIDER = "google"
    settings.GOOGLE_MAPS_KEY = ""
    run = new_run(status=RunStatus.PENDING)

    run.start()

    run.refresh_from_db()
    assert run.status == RunStatus.FAILED
    assert "GOOGLE_MAPS_KEY" in run.error_message


def test_command_runs_the_demo_end_to_end(settings, capsys, monkeypatch):
    settings.MAPS_PROVIDER = "demo"
    settings.SCRAPING_PROVIDER = "demo"
    settings.EXTRACTION_MODEL = "demo"
    settings.RESPECT_ROBOTS_TXT = False
    monkeypatch.setattr(
        "scraping.fetch.httpx.Client.get",
        mock.Mock(side_effect=httpx.ConnectError("offline")),
    )

    call_command("run_discovery", "dentist", "Salzburg, Austria")

    run = DiscoveryRun.objects.get()
    assert run.status == RunStatus.COMPLETED
    assert sorted(p.full_name for p in Professional.objects.listed()) == [
        "Paul Eder",
        "Sofia Brandner",
    ]
    assert "Mönchsberg Dental: With professionals" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("Linzer Gasse 1, 5020 Salzburg, Austria", "AT"),
        ("Calle Mayor 1, 28013 Madrid, Spain", "ES"),
        ("Hauptstraße 1, 10115 Berlin, Germany", "DE"),
        ("Somewhere without a country", None),
        ("", None),
    ],
)
def test_country_code_from_address(address, expected):
    assert country_code_from_address(address) == expected
