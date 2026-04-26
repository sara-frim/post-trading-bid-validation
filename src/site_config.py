import asyncio
from datetime import date

from site_config.api import SiteConfigClient
from site_config.models.availability import AvailabilityGranularity, SiteAvailabilityStepsResponse
from site_config.models.datetime import DateTime
from site_config.models.sites.bess import BessSiteResponse

SITE_CONFIG_URL = "https://site-config-api-722853169198.europe-north1.run.app"


async def _fetch_bess_sites() -> list[BessSiteResponse]:
    async with SiteConfigClient(base_url=SITE_CONFIG_URL, env="local") as client:
        return await client.get_v2_bess_sites()


async def _fetch_all_availability(
    site_ids: list[str],
    date_from: date,
    date_to: date,
) -> dict[str, SiteAvailabilityStepsResponse]:
    start = DateTime.fromisoformat(f"{date_from}T00:00:00+00:00")
    end = DateTime.fromisoformat(f"{date_to}T23:59:59+00:00")
    async with SiteConfigClient(base_url=SITE_CONFIG_URL, env="local") as client:
        results = await asyncio.gather(
            *[
                client.get_site_availability_steps(
                    site_id=site_id,
                    start_time=start,
                    end_time=end,
                    granularity=AvailabilityGranularity.HOUR,
                )
                for site_id in site_ids
            ],
            return_exceptions=True,
        )
    return {
        site_id: result
        for site_id, result in zip(site_ids, results)
        if not isinstance(result, Exception)
    }


def get_bess_sites() -> dict[str, BessSiteResponse]:
    sites = asyncio.run(_fetch_bess_sites())
    return {s.site_id: s for s in sites}


def get_availability_by_site(
    site_ids: list[str],
    date_from: date,
    date_to: date,
) -> dict[str, SiteAvailabilityStepsResponse]:
    return asyncio.run(_fetch_all_availability(site_ids, date_from, date_to))
