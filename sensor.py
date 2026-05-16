"""Sensor entities exposing energy prices in c€/kWh."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

SENSORS: list[SensorEntityDescription] = [
    SensorEntityDescription(
        key="belpex",
        name="Belpex price",
        native_unit_of_measurement="c€/kWh",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:currency-eur",
        suggested_display_precision=3,
    ),
    SensorEntityDescription(
        key="contract_price",
        name="Contract price",
        native_unit_of_measurement="c€/kWh",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:file-sign",
        suggested_display_precision=3,
    ),
    SensorEntityDescription(
        key="contract_injection",
        name="Contract injection",
        native_unit_of_measurement="c€/kWh",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:solar-power",
        suggested_display_precision=3,
    ),
    SensorEntityDescription(
        key="imbalance",
        name="Imbalance price",
        native_unit_of_measurement="c€/kWh",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:scale-balance",
        suggested_display_precision=3,
    ),
    SensorEntityDescription(
        key="net_injection",
        name="Net injection price",
        native_unit_of_measurement="c€/kWh",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:transmission-tower-export",
        suggested_display_precision=3,
    ),
    SensorEntityDescription(
        key="afnameprijs",
        name="Afnameprijs",
        native_unit_of_measurement="c€/kWh",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:transmission-tower-import",
        suggested_display_precision=3,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        PriceSensor(coordinator, desc, entry.entry_id) for desc in SENSORS
    )


class PriceSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(
        self, coordinator, description: SensorEntityDescription, entry_id: str
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry_id}_{description.key}"

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict | None:
        if self.entity_description.key != "belpex":
            return None
        data = self.coordinator.data
        if data is None:
            return None
        return {
            "daily_prices": data.get("belpex_daily", []),
            "daily_prices_tomorrow": data.get("belpex_daily_tomorrow", []),
            "resolution": data.get("resolution"),
        }
