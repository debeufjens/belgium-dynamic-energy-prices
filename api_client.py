"""Minimal ENTSO-e client for Belgian day-ahead prices (EUR/MWh, 15-min)."""
from __future__ import annotations

import asyncio
import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import aiohttp
from aiohttp import ClientError, ClientResponseError

from .const import ENTSOE_API_URLS, ENTSOE_AREA_BE

_LOGGER = logging.getLogger(__name__)

_DATETIMEFORMAT = "%Y%m%d%H00"
_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=15, connect=5)


class EntsoeException(Exception):
    """Raised when the ENTSO-e API cannot be reached."""


class EntsoeClient:
    """Fetch and parse Belgian day-ahead prices from the ENTSO-e API."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError("ENTSO-e API key cannot be empty")
        self._api_key = api_key

    async def async_get_be_day_ahead(
        self,
        session: aiohttp.ClientSession,
        start: datetime,
        end: datetime,
    ) -> dict[datetime, float]:
        """Return {quarter_hour: price_eur_mwh} for the Belgian bidding zone."""
        # ENTSO-e expects UTC in the periodStart/periodEnd parameters.
        params = {
            "securityToken": self._api_key,
            "documentType": "A44",
            "in_Domain": ENTSOE_AREA_BE,
            "out_Domain": ENTSOE_AREA_BE,
            "periodStart": start.astimezone(timezone.utc).strftime(_DATETIMEFORMAT),
            "periodEnd": end.astimezone(timezone.utc).strftime(_DATETIMEFORMAT),
        }

        last_exc: Exception | None = None
        for url in ENTSOE_API_URLS:
            try:
                async with session.get(
                    url, params=params, timeout=_REQUEST_TIMEOUT
                ) as resp:
                    resp.raise_for_status()
                    return self._parse(await resp.text())
            except ClientResponseError as exc:
                if exc.status == 401:
                    raise
                last_exc = exc
            except (ClientError, asyncio.TimeoutError) as exc:
                last_exc = exc

        raise EntsoeException(f"All ENTSO-e endpoints failed: {last_exc}")

    @staticmethod
    def _strip_namespace(tree: ET.Element) -> ET.Element:
        for elem in tree.iter():
            if "}" in elem.tag:
                elem.tag = elem.tag.split("}", 1)[1]
        return tree

    def _parse(self, document: str) -> dict[datetime, float]:
        """Parse the A44 document into quarter-hour prices (local tz)."""
        root = self._strip_namespace(ET.fromstring(document))
        quarters: dict[datetime, float] = {}

        for period in root.findall(".//TimeSeries/Period"):
            resolution = period.findtext(".//resolution")
            if resolution in ("PT60M", "PT1H"):
                step_minutes = 60
            elif resolution == "PT15M":
                step_minutes = 15
            else:
                continue

            start_text = period.findtext(".//timeInterval/start")
            if not start_text:
                continue
            period_start = (
                datetime.strptime(start_text, "%Y-%m-%dT%H:%MZ")
                .replace(tzinfo=timezone.utc)
                .astimezone()
                .replace(second=0, microsecond=0)
            )
            # Snap the first slot down to the nearest quarter in case the
            # interval does not start exactly on :00.
            period_start -= timedelta(minutes=period_start.minute % 15)

            points = sorted(
                (
                    int(p.findtext(".//position")),
                    float(p.findtext(".//price.amount")),
                )
                for p in period.findall(".//Point")
            )
            if not points:
                continue

            # ENTSO-e only sends a Point when the price changes; fill gaps
            # by carrying the last known price forward.
            last_price = points[0][1]
            idx = 0
            for pos in range(points[0][0], points[-1][0] + 1):
                if idx < len(points) and pos == points[idx][0]:
                    last_price = points[idx][1]
                    idx += 1
                slot_start = period_start + timedelta(
                    minutes=(pos - 1) * step_minutes
                )
                for off in range(0, step_minutes, 15):
                    quarters[slot_start + timedelta(minutes=off)] = round(
                        last_price, 4
                    )

        return dict(sorted(quarters.items()))
