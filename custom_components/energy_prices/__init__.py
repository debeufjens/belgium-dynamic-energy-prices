"""ENTSO-e day-ahead & Imbalance prices with contract calculations."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_API_KEY,
    CONF_CONSTANT,
    CONF_CONTRACT_INJECTION,
    CONF_CONTRACT_PRICE,
    CONF_FACTOR,
    CONF_INTERVAL,
    CONF_USE_QUARTER_HOUR,
    DEFAULT_INTERVAL,
    DEFAULT_USE_QUARTER_HOUR,
    DOMAIN,
)
from .coordinator import PricesCoordinator

_LOGGER = logging.getLogger(__name__)
PLATFORMS: list[str] = ["sensor"]


def _coordinator_from_config(hass: HomeAssistant, conf: dict) -> PricesCoordinator:
    price_factor = float(conf.get(CONF_CONTRACT_PRICE, {}).get(CONF_FACTOR, 1.0))
    price_const = float(conf.get(CONF_CONTRACT_PRICE, {}).get(CONF_CONSTANT, 0.0))
    inj_factor = float(conf.get(CONF_CONTRACT_INJECTION, {}).get(CONF_FACTOR, 1.0))
    inj_const = float(conf.get(CONF_CONTRACT_INJECTION, {}).get(CONF_CONSTANT, 0.0))

    interval = timedelta(seconds=int(conf.get(CONF_INTERVAL, DEFAULT_INTERVAL)))

    return PricesCoordinator(
        hass,
        update_interval=interval,
        api_key=str(conf[CONF_API_KEY]),
        use_quarter_hour=bool(
            conf.get(CONF_USE_QUARTER_HOUR, DEFAULT_USE_QUARTER_HOUR)
        ),
        price_factor=price_factor,
        price_constant=price_const,
        inj_factor=inj_factor,
        inj_constant=inj_const,
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    _LOGGER.debug("Energy Prices setup via config entries")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    conf = {**entry.data, **entry.options}
    coordinator = _coordinator_from_config(hass, conf)

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "unsub": entry.add_update_listener(_update_listener),
    }
    await coordinator.async_config_entry_first_refresh()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entry_data = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if entry_data:
            entry_data["unsub"]()
    return unload_ok


async def _update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
