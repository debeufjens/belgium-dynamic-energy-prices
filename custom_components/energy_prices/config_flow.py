"""Config flow for Energy Prices."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries

from .const import (
    CONF_API_KEY,
    CONF_CONSTANT,
    CONF_CONTRACT_INJECTION,
    CONF_CONTRACT_PRICE,
    CONF_FACTOR,
    CONF_INTERVAL,
    CONF_USE_QUARTER_HOUR,
    DEFAULT_CONSTANT,
    DEFAULT_FACTOR,
    DEFAULT_INTERVAL,
    DEFAULT_USE_QUARTER_HOUR,
    DOMAIN,
)

CONF_PRICE_FACTOR = "price_factor"
CONF_PRICE_CONSTANT = "price_constant"
CONF_INJ_FACTOR = "inj_factor"
CONF_INJ_CONSTANT = "inj_constant"


def _build_entry_data(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_API_KEY: str(user_input[CONF_API_KEY]).strip(),
        CONF_INTERVAL: int(user_input[CONF_INTERVAL]),
        CONF_USE_QUARTER_HOUR: bool(user_input[CONF_USE_QUARTER_HOUR]),
        CONF_CONTRACT_PRICE: {
            CONF_FACTOR: float(user_input[CONF_PRICE_FACTOR]),
            CONF_CONSTANT: float(user_input[CONF_PRICE_CONSTANT]),
        },
        CONF_CONTRACT_INJECTION: {
            CONF_FACTOR: float(user_input[CONF_INJ_FACTOR]),
            CONF_CONSTANT: float(user_input[CONF_INJ_CONSTANT]),
        },
    }


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_API_KEY, default=defaults.get(CONF_API_KEY, "")
            ): str,
            vol.Required(
                CONF_INTERVAL,
                default=defaults.get(CONF_INTERVAL, DEFAULT_INTERVAL),
            ): vol.Coerce(int),
            vol.Required(
                CONF_USE_QUARTER_HOUR,
                default=defaults.get(
                    CONF_USE_QUARTER_HOUR, DEFAULT_USE_QUARTER_HOUR
                ),
            ): bool,
            vol.Required(
                CONF_PRICE_FACTOR,
                default=defaults.get(CONF_PRICE_FACTOR, DEFAULT_FACTOR),
            ): vol.Coerce(float),
            vol.Required(
                CONF_PRICE_CONSTANT,
                default=defaults.get(CONF_PRICE_CONSTANT, DEFAULT_CONSTANT),
            ): vol.Coerce(float),
            vol.Required(
                CONF_INJ_FACTOR,
                default=defaults.get(CONF_INJ_FACTOR, DEFAULT_FACTOR),
            ): vol.Coerce(float),
            vol.Required(
                CONF_INJ_CONSTANT,
                default=defaults.get(CONF_INJ_CONSTANT, DEFAULT_CONSTANT),
            ): vol.Coerce(float),
        }
    )


def _flatten(data: dict[str, Any]) -> dict[str, Any]:
    contract_price = data.get(CONF_CONTRACT_PRICE, {})
    contract_inj = data.get(CONF_CONTRACT_INJECTION, {})
    return {
        CONF_API_KEY: data.get(CONF_API_KEY, ""),
        CONF_INTERVAL: data.get(CONF_INTERVAL, DEFAULT_INTERVAL),
        CONF_USE_QUARTER_HOUR: data.get(
            CONF_USE_QUARTER_HOUR, DEFAULT_USE_QUARTER_HOUR
        ),
        CONF_PRICE_FACTOR: contract_price.get(CONF_FACTOR, DEFAULT_FACTOR),
        CONF_PRICE_CONSTANT: contract_price.get(CONF_CONSTANT, DEFAULT_CONSTANT),
        CONF_INJ_FACTOR: contract_inj.get(CONF_FACTOR, DEFAULT_FACTOR),
        CONF_INJ_CONSTANT: contract_inj.get(CONF_CONSTANT, DEFAULT_CONSTANT),
    }


class EnergyPricesConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Energy Prices."""

    VERSION = 2

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            if not str(user_input.get(CONF_API_KEY, "")).strip():
                errors[CONF_API_KEY] = "required"
            else:
                return self.async_create_entry(
                    title="Energy Prices",
                    data=_build_entry_data(user_input),
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(_flatten({})),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        return EnergyPricesOptionsFlowHandler(config_entry)


class EnergyPricesOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for Energy Prices."""

    def __init__(self, entry: config_entries.ConfigEntry) -> None:
        self.entry = entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            if not str(user_input.get(CONF_API_KEY, "")).strip():
                errors[CONF_API_KEY] = "required"
            else:
                return self.async_create_entry(data=_build_entry_data(user_input))

        defaults = _flatten({**self.entry.data, **self.entry.options})
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(defaults),
            errors=errors,
        )
