"""Constants for Energy Prices."""
from __future__ import annotations

DOMAIN = "energy_prices"

CONF_INTERVAL = "interval"
CONF_API_KEY = "api_key"
CONF_USE_QUARTER_HOUR = "use_quarter_hour"

CONF_CONTRACT_PRICE = "contract_price"
CONF_CONTRACT_INJECTION = "contract_injection"
CONF_FACTOR = "factor"
CONF_CONSTANT = "constant"

DEFAULT_INTERVAL = 300  # seconds
DEFAULT_FACTOR = 1.0
DEFAULT_CONSTANT = 0.0
DEFAULT_USE_QUARTER_HOUR = True

# Elia (imbalance)
ELIA_API_URL = "https://opendata.elia.be/api/explore/v2.1/catalog/datasets/ods161/records"

# ENTSO-e (day-ahead)
ENTSOE_API_URLS = (
    "https://web-api.tp.entsoe.eu/api",
    "https://external-api.tp.entsoe.eu/api",
)
ENTSOE_AREA_BE = "10YBE----------2"
