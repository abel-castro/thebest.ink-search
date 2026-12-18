"""The four steps of a discovery run.

1. find_businesses: search the map for the chosen business type and place.
2. fetch_details: ask the map provider for the website, phone and country of each one.
3. extract_professionals: read each website and let a language model return the
   business description and the people who work there.
4. publish: mark the businesses that went through step 3 and their people as listed.

Each step only touches businesses that are still DISCOVERED, so a business that
was listed, rejected or opted out is never changed by a later run.
"""

import logging
from dataclasses import dataclass

import pycountry
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction

from business_types import BusinessType, get_business_type
from directory.models import Business, Category, Professional, VisibilityStatus
from discovery.extraction import BusinessData, Extractor, ProfessionalData
from discovery.models import (
    PUBLISHABLE_RESULTS,
    DiscoveryRun,
    DiscoveryRunResult,
    LogAction,
    ResultStatus,
)
from maps.interface import InvalidCoordinates, MapsProvider
from scraping.fetch import PageFetcher
from scraping.links import find_team_page_url
from scraping.text import (
    contains_any_keyword,
    has_bot_protection,
    html_to_text,
    is_social_media_url,
)

logger = logging.getLogger(__name__)


@dataclass
class PipelineServices:
    """The outside services a run talks to. Tests pass fakes here."""

    maps: MapsProvider
    fetcher: PageFetcher
    extractor: Extractor


def run_pipeline(run: DiscoveryRun, services: PipelineServices) -> dict[str, int]:
    business_type = get_business_type(run.business_type)
    businesses = find_businesses(run, business_type, services.maps)
    with_website = fetch_details(run, businesses, services.maps)
    results = extract_professionals(run, business_type, with_website, services)
    listed = publish(run, results)
    return {
        "found": len(businesses),
        "with_website": len(with_website),
        "listed": listed,
    }


def find_businesses(
    run: DiscoveryRun, business_type: BusinessType, maps: MapsProvider
) -> list[Business]:
    """Step 1. Returns only the businesses that are new in the database."""
    created: list[Business] = []
    for place in maps.search(business_type.query_for(run.place)):
        if not place.provider_id or place.location is None:
            continue
        try:
            location = place.location.to_point()
        except InvalidCoordinates:
            continue
        if Business.objects.filter(
            provider_type=maps.provider_type, provider_id=place.provider_id
        ).exists():
            continue

        try:
            with transaction.atomic():
                business = Business.objects.create(
                    business_type=business_type.key,
                    name=place.name,
                    address=place.address,
                    country_code=country_code_from_address(place.address) or "",
                    location=location,
                    provider_type=maps.provider_type,
                    provider_id=place.provider_id,
                )
        except IntegrityError:
            continue  # created by someone else since the check above
        run.log(
            business,
            LogAction.FOUND_ON_MAP,
            f"{maps.provider_type} id {place.provider_id}",
        )
        created.append(business)

    logger.info("Run %s: %s new businesses.", run.pk, len(created))
    return created


def fetch_details(
    run: DiscoveryRun, businesses: list[Business], maps: MapsProvider
) -> list[Business]:
    """Step 2. Returns the businesses that have a website, because step 3 needs one."""
    with_website: list[Business] = []
    for business in businesses:
        details = maps.details(business.provider_id)
        if details is None or not details.website:
            run.log(business, LogAction.DETAILS_MISSING)
            continue

        business.website = details.website
        business.phone = details.phone
        if details.country_code:
            business.country_code = details.country_code
        business.save(update_fields=["website", "phone", "country_code", "updated_at"])
        run.log(business, LogAction.DETAILS_FETCHED, details.website)
        with_website.append(business)
    return with_website


def extract_professionals(
    run: DiscoveryRun,
    business_type: BusinessType,
    businesses: list[Business],
    services: PipelineServices,
) -> list[DiscoveryRunResult]:
    """Step 3. Returns one result per business."""
    categories = list(
        Category.objects.filter(business_type=business_type.key).values_list(
            "name", flat=True
        )
    )
    results = []
    for business in businesses:
        business.refresh_from_db()
        status = _process_business(run, business_type, business, categories, services)
        results.append(
            DiscoveryRunResult.objects.create(run=run, business=business, status=status)
        )
    return results


def _process_business(
    run: DiscoveryRun,
    business_type: BusinessType,
    business: Business,
    categories: list[str],
    services: PipelineServices,
) -> ResultStatus:
    skipped = {
        VisibilityStatus.LISTED: ResultStatus.SKIPPED_ALREADY_LISTED,
        VisibilityStatus.OPTED_OUT: ResultStatus.SKIPPED_OPTED_OUT,
        VisibilityStatus.REJECTED: ResultStatus.SKIPPED_REJECTED,
    }
    if business.visibility_status in skipped:
        return skipped[business.visibility_status]

    if is_social_media_url(business.website):
        run.log(
            business, LogAction.WEBSITE_ERROR, "The website is a social media profile."
        )
        return ResultStatus.FAILED

    home = services.fetcher.fetch(business.website)
    if not home.html:
        run.log(business, LogAction.WEBSITE_ERROR, f"{home.fetched_with}: {home.error}")
        return ResultStatus.FAILED

    text = html_to_text(home.html)
    if not text or has_bot_protection(text):
        run.log(business, LogAction.WEBSITE_ERROR, "Empty page or bot protection page.")
        return ResultStatus.FAILED

    if not contains_any_keyword(text, business_type.relevance_keywords):
        business.visibility_status = VisibilityStatus.REJECTED
        business.save(update_fields=["visibility_status", "updated_at"])
        run.log(
            business,
            LogAction.NOT_RELEVANT,
            "The home page contains no keywords for this business type.",
        )
        return ResultStatus.NOT_RELEVANT

    team_url = find_team_page_url(
        home.html, business.website, business_type.team_page_patterns
    )
    if team_url:
        team = services.fetcher.fetch(team_url)
        if team.html:
            text = f"{text}\n\n{html_to_text(team.html)}"

    try:
        data = services.extractor.extract(
            text=text, business_type=business_type, categories=categories
        )
    except Exception as exc:
        logger.exception("Extraction failed for %s", business)
        run.log(business, LogAction.EXTRACTION_FAILED, str(exc))
        return ResultStatus.FAILED

    _update_business(run, business, data)
    created = sum(
        _create_professional(run, business, person) for person in data.professionals
    )
    return (
        ResultStatus.WITH_PROFESSIONALS
        if created
        else ResultStatus.WITHOUT_PROFESSIONALS
    )


def _update_business(run: DiscoveryRun, business: Business, data: BusinessData) -> None:
    changed = []
    if data.about:
        business.about = data.about
        changed.append("about")
    if data.email:
        business.email = data.email
        changed.append("email")
    if changed:
        business.save(update_fields=[*changed, "updated_at"])
        run.log(business, LogAction.BUSINESS_UPDATED, ", ".join(changed))


def _create_professional(
    run: DiscoveryRun, business: Business, person: ProfessionalData
) -> bool:
    name = f"{person.first_name} {person.last_name}".strip()
    if not person.first_name and not person.last_name:
        run.log(business, LogAction.PROFESSIONAL_SKIPPED, "No name.")
        return False
    # A profile nobody can contact is of no use to a visitor.
    if not person.email and not person.instagram and not person.phone:
        run.log(
            business, LogAction.PROFESSIONAL_SKIPPED, f"{name}: no contact channel."
        )
        return False
    if business.professionals.filter(
        first_name=person.first_name, last_name=person.last_name
    ).exists():
        run.log(business, LogAction.PROFESSIONAL_SKIPPED, f"{name}: already exists.")
        return False

    professional = Professional.objects.create(
        business=business,
        first_name=person.first_name,
        last_name=person.last_name,
        about=person.about,
        email=_valid_email(person.email),
        phone=person.phone[:50],
        instagram=person.instagram,
        facebook=person.facebook,
        active_since=person.active_since,
    )
    professional.categories.set(
        Category.objects.filter(
            business_type=business.business_type, name__in=person.categories
        )
    )
    run.log(business, LogAction.PROFESSIONAL_CREATED, name)
    return True


def publish(run: DiscoveryRun, results: list[DiscoveryRunResult]) -> int:
    """Step 4. Returns the number of businesses that are now listed."""
    business_ids = [
        result.business_id for result in results if result.status in PUBLISHABLE_RESULTS
    ]
    with transaction.atomic():
        businesses = list(Business.objects.discovered().filter(pk__in=business_ids))
        for business in businesses:
            business.visibility_status = VisibilityStatus.LISTED
            business.save(update_fields=["visibility_status", "updated_at"])
            business.professionals.filter(
                visibility_status=VisibilityStatus.DISCOVERED
            ).update(visibility_status=VisibilityStatus.LISTED)
            run.log(business, LogAction.LISTED)
    return len(businesses)


def country_code_from_address(address: str) -> str | None:
    """Read the country from the last part of an address like "Street 1, 5020 Salzburg, Austria"."""
    country_name = address.rsplit(",", 1)[-1].strip()
    if not country_name:
        return None
    country = pycountry.countries.get(name=country_name) or pycountry.countries.get(
        alpha_2=country_name.upper()
    )
    if country is None:
        try:
            country = pycountry.countries.search_fuzzy(country_name)[0]
        except LookupError:
            return None
    return country.alpha_2


def _valid_email(value: str) -> str:
    try:
        validate_email(value)
    except ValidationError:
        return ""
    return value
