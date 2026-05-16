"""Coordinator fetching ENTSO-e day-ahead + Elia imbalance; computes contract values."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from aiohttp import ClientError, ClientResponseError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api_client import EntsoeClient, EntsoeException
from .const import ELIA_API_URL

_LOGGER = logging.getLogger(__name__)

_EUR_MWH_TO_CENT_KWH = 0.1
_QUARTER_MINUTES = 15

# A day has 96 quarters; 80 is "enough" to avoid re-fetching over a few gaps.
_MIN_QUARTERS_PER_DAY = 80
_TOMORROW_PUBLISH_HOUR = 13
# Upstream guard: at most N ENTSO-e calls per rolling 15-min window.
_MAX_FETCHES_PER_QUARTER = 3


def _to_cents_per_kwh(value: float | None) -> float | None:
    """EUR/MWh -> c€/kWh (multiply by 0.1)."""
    return None if value is None else round(value * _EUR_MWH_TO_CENT_KWH, 3)


def _bucket_quarter(ts: datetime) -> datetime:
    return ts.replace(
        minute=ts.minute - (ts.minute % _QUARTER_MINUTES),
        second=0,
        microsecond=0,
    )


def _bucket_hour(ts: datetime) -> datetime:
    return ts.replace(minute=0, second=0, microsecond=0)


def _quarters_to_hourly(
    quarters: dict[datetime, float],
) -> dict[datetime, float]:
    """Average quarter-hour prices into hourly buckets."""
    buckets: dict[datetime, list[float]] = {}
    for ts, price in quarters.items():
        buckets.setdefault(_bucket_hour(ts), []).append(price)
    return {h: sum(ps) / len(ps) for h, ps in buckets.items()}


class PricesCoordinator(DataUpdateCoordinator):
    """Fetch ENTSO-e + Imbalance (EUR/MWh), compute contract values, expose in c€/kWh."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        update_interval,
        api_key: str,
        use_quarter_hour: bool,
        price_factor: float,
        price_constant: float,
        inj_factor: float,
        inj_constant: float,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name="Energy Prices",
            update_interval=update_interval,
        )
        self.session = async_get_clientsession(hass)
        self._entsoe = EntsoeClient(api_key)
        self.use_quarter_hour = use_quarter_hour
        self.price_factor = price_factor
        self.price_constant = price_constant
        self.inj_factor = inj_factor
        self.inj_constant = inj_constant

        self._quarters: dict[datetime, float] = {}
        self._recent_fetches: list[datetime] = []

    # ── ENTSO-e cache management ─────────────────────────────────────────

    @staticmethod
    def _today() -> datetime:
        return dt_util.now().replace(hour=0, minute=0, second=0, microsecond=0)

    def _needs_fetch(self, now: datetime) -> bool:
        if not self._quarters:
            return True
        today = now.date()
        tomorrow = (now + timedelta(days=1)).date()
        today_q = sum(1 for ts in self._quarters if ts.date() == today)
        if today_q < _MIN_QUARTERS_PER_DAY:
            return True
        tomorrow_q = sum(1 for ts in self._quarters if ts.date() == tomorrow)
        return (
            tomorrow_q < _MIN_QUARTERS_PER_DAY
            and now.hour >= _TOMORROW_PUBLISH_HOUR
        )

    def _rate_limit_ok(self, now: datetime) -> bool:
        cutoff = now - timedelta(minutes=_QUARTER_MINUTES)
        self._recent_fetches = [t for t in self._recent_fetches if t > cutoff]
        if len(self._recent_fetches) >= _MAX_FETCHES_PER_QUARTER:
            return False
        return True

    async def _refresh_entsoe(self, now: datetime) -> None:
        """Refresh ENTSO-e cache if stale and rate limit allows."""
        if not (self._needs_fetch(now) and self._rate_limit_ok(now)):
            return
        self._recent_fetches.append(now)
        start = self._today() - timedelta(days=1)
        end = start + timedelta(hours=71)
        try:
            fresh = await self._entsoe.async_get_be_day_ahead(
                self.session, start, end
            )
        except ClientResponseError as exc:
            if exc.status == 401:
                raise ConfigEntryAuthFailed("Invalid ENTSO-e API key") from exc
            if not self._quarters:
                raise UpdateFailed(f"ENTSO-e fetch failed: {exc}") from exc
            _LOGGER.warning("ENTSO-e fetch failed (%s); reusing cached data", exc)
            return
        except (EntsoeException, asyncio.TimeoutError) as exc:
            if not self._quarters:
                raise UpdateFailed(f"ENTSO-e fetch failed: {exc}") from exc
            _LOGGER.warning("ENTSO-e fetch failed (%s); reusing cached data", exc)
            return

        self._quarters.update(fresh)
        cutoff = self._today() - timedelta(days=1)
        self._quarters = {
            ts: price for ts, price in self._quarters.items() if ts >= cutoff
        }

    # ── Elia imbalance ───────────────────────────────────────────────────

    async def _fetch_imbalance(self) -> float | None:
        """Fetch latest imbalance price from Elia (EUR/MWh)."""
        try:
            params = {
                "order_by": "datetime DESC",
                "limit": 1,
                "timezone": "Europe/Brussels",
            }
            async with asyncio.timeout(10):
                async with self.session.get(ELIA_API_URL, params=params) as resp:
                    resp.raise_for_status()
                    data = await resp.json()
                    return float(data["results"][0]["imbalanceprice"])
        except (
            ClientError,
            asyncio.TimeoutError,
            KeyError,
            IndexError,
            ValueError,
        ) as exc:
            _LOGGER.warning("Failed to fetch imbalance price: %s", exc)
            return None

    # ── Price lookups ────────────────────────────────────────────────────

    def _current_day_ahead_eur(self, now: datetime) -> float | None:
        """Price for the current slot in EUR/MWh (quarter or hourly avg)."""
        if not self._quarters:
            return None
        if self.use_quarter_hour:
            return self._quarters.get(_bucket_quarter(now))
        hourly = _quarters_to_hourly(self._quarters)
        return hourly.get(_bucket_hour(now))

    def _prices_on(self, day) -> list[dict[str, Any]]:
        """Prices for the given date in c€/kWh, quarter-hour or hourly."""
        slots = (
            self._quarters
            if self.use_quarter_hour
            else _quarters_to_hourly(self._quarters)
        )
        return [
            {
                "timestamp": ts.isoformat(),
                "price": round(price * _EUR_MWH_TO_CENT_KWH, 3),
            }
            for ts, price in sorted(slots.items())
            if ts.date() == day
        ]

    # ── Main update ──────────────────────────────────────────────────────

    async def _async_update_data(self) -> dict[str, Any]:
        now = dt_util.now()
        try:
            _, imbalance_eur = await asyncio.gather(
                self._refresh_entsoe(now),
                self._fetch_imbalance(),
            )

            prev = self.data or {}
            result: dict[str, Any] = {}

            day_ahead_eur = self._current_day_ahead_eur(now)
            if day_ahead_eur is not None:
                result["belpex"] = _to_cents_per_kwh(day_ahead_eur)
                result["contract_price"] = _to_cents_per_kwh(
                    day_ahead_eur * self.price_factor + self.price_constant
                )
                result["contract_injection"] = _to_cents_per_kwh(
                    day_ahead_eur * self.inj_factor + self.inj_constant
                )
            else:
                result["belpex"] = prev.get("belpex")
                result["contract_price"] = prev.get("contract_price")
                result["contract_injection"] = prev.get("contract_injection")

            if imbalance_eur is not None:
                result["imbalance"] = _to_cents_per_kwh(imbalance_eur)
            else:
                result["imbalance"] = prev.get("imbalance")

            contract_price = result.get("contract_price")
            contract_inj = result.get("contract_injection")
            imbalance = result.get("imbalance")

            if contract_inj is not None and imbalance is not None:
                result["net_injection"] = round(contract_inj - imbalance, 3)
            else:
                result["net_injection"] = prev.get("net_injection")

            if contract_price is not None and imbalance is not None:
                result["afnameprijs"] = round(contract_price + imbalance, 3)
            else:
                result["afnameprijs"] = prev.get("afnameprijs")

            today = now.date()
            tomorrow = (now + timedelta(days=1)).date()
            daily = self._prices_on(today)
            result["belpex_daily"] = daily or prev.get("belpex_daily", [])
            result["belpex_daily_tomorrow"] = self._prices_on(tomorrow)
            result["resolution"] = "PT15M" if self.use_quarter_hour else "PT60M"

            return result
        except (ConfigEntryAuthFailed, UpdateFailed):
            raise
        except Exception as exc:
            _LOGGER.exception("Unexpected error during update")
            raise UpdateFailed(f"Update failed: {exc}") from exc
