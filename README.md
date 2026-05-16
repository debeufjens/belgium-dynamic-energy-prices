# Energy Prices (ENTSO-e Day-Ahead, Imbalance, Contract)

Custom Home Assistant integration for Belgian electricity market prices. Fetches real-time ENTSO-e day-ahead prices (Belgian bidding zone) and Elia imbalance prices, then computes contract-based offtake and injection values.

All sensor values are exposed in **c€/kWh** (euro cents per kilowatt-hour).

## Features

- **Day-ahead price (Belgium)** — fetched from the ENTSO-e Transparency Platform, in quarter-hour or hourly resolution. Exposed as `sensor.belpex_price`.
- **Elia imbalance price** — fetched from the Elia Open Data API (dataset `ods161`).
- **Contract price** — computed using your supplier's formula: `belpex × factor + constant` (EUR/MWh).
- **Contract injection price** — computed with separate injection coefficients.
- **Net injection price** — `contract_injection − imbalance`, useful for automating battery/solar export decisions.
- **Afnameprijs** — `contract_price + imbalance`, the effective offtake price after imbalance settlement (mirror of net injection).
- **Daily price series** — full price curve for today (and tomorrow once published) as an attribute on the Belpex sensor.
- **Resilient updates** — if one API call fails, last-known values are preserved instead of going `unknown`.
- **Parallel fetching** — ENTSO-e and Imbalance are fetched concurrently for faster updates.

## Installation

### HACS (recommended)

1. Open HACS → Integrations → Custom Repositories.
2. Add this repository URL and select "Integration".
3. Install **Energy Prices** and restart Home Assistant.

### Manual

1. Copy this folder to `config/custom_components/energy_prices/`.
2. Restart Home Assistant.

## Configuration

Configuration is done entirely through the UI — YAML is not supported.

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Energy Prices**.
3. Enter your parameters:

| Parameter            | Description                                       | Default |
| -------------------- | ------------------------------------------------- | ------- |
| API key              | ENTSO-e Transparency Platform security token      | —       |
| Update interval      | Polling interval in seconds                       | 300     |
| Use quarter hour     | Use 15-min slots; otherwise hourly averages       | true    |
| Price factor         | Multiplier for the contract offtake formula       | 1.0     |
| Price constant       | Constant added (EUR/MWh) to contract offtake      | 0.0     |
| Injection factor     | Multiplier for the injection formula              | 1.0     |
| Injection constant   | Constant added (EUR/MWh) to injection             | 0.0     |

Parameters can be changed later via the integration's **Options** dialog.

### Contract formulas

Commodity formulas in EUR/MWh, then converted to c€/kWh (÷ 10):

```
contract_price      = belpex × price_factor + price_constant     (EUR/MWh)
contract_injection  = belpex × inj_factor   + inj_constant       (EUR/MWh)
```

Combined formulas, already in c€/kWh:

```
net_injection       = contract_injection − imbalance             (c€/kWh)
afnameprijs         = contract_price     + imbalance             (c€/kWh)
```

`net_injection` is the effective injection revenue after imbalance is settled; `afnameprijs` is the effective offtake price after imbalance is settled (its sign-mirror).

## Sensors

| Entity ID                       | Description                         | Icon                            |
| ------------------------------- | ----------------------------------- | ------------------------------- |
| `sensor.belpex_price`           | Current day-ahead price (BE)        | `mdi:currency-eur`              |
| `sensor.contract_price`         | Computed contract offtake price     | `mdi:file-sign`                 |
| `sensor.contract_injection`     | Computed contract injection price   | `mdi:solar-power`               |
| `sensor.imbalance_price`        | Latest Elia imbalance price         | `mdi:scale-balance`             |
| `sensor.net_injection_price`    | Contract injection minus imbalance  | `mdi:transmission-tower-export` |
| `sensor.afnameprijs`            | Contract price plus imbalance       | `mdi:transmission-tower-import` |

All sensors report in **c€/kWh** with `state_class: measurement`, making them compatible with long-term statistics and HA history graphs.

### Belpex daily prices attribute

The **Belpex price** sensor exposes three attributes: `daily_prices`, `daily_prices_tomorrow` and `resolution` (`PT15M` or `PT60M`). Each price entry has the form:

```json
[
  {"timestamp": "2026-02-26T00:00:00+01:00", "price": 8.536},
  {"timestamp": "2026-02-26T01:00:00+01:00", "price": 7.210}
]
```

Use this with [ApexCharts Card](https://github.com/RomRider/apexcharts-card) or similar to visualize today's price curve.

## Automation examples

### Trigger on negative net injection price (profitable export)

```yaml
automation:
  - alias: "Start battery export on negative net injection"
    trigger:
      - platform: numeric_state
        entity_id: sensor.net_injection_price
        below: 0
    action:
      - service: switch.turn_on
        target:
          entity_id: switch.battery_export
```

### Notify on high Belpex price

```yaml
automation:
  - alias: "Alert high Belpex"
    trigger:
      - platform: numeric_state
        entity_id: sensor.belpex_price
        above: 25
    action:
      - service: notify.mobile_app
        data:
          message: "Belpex price is {{ states('sensor.belpex_price') }} c€/kWh"
```

### Template sensor using net injection price

```yaml
template:
  - sensor:
      - name: "Export profitable"
        state: "{{ states('sensor.net_injection_price') | float(0) < 0 }}"
```

## Troubleshooting

- Check Home Assistant logs for warnings from `energy_prices` if values show as `unknown`.
- If day-ahead values stop updating, verify your ENTSO-e API key is still valid (`ConfigEntryAuthFailed` indicates a 401 response).
- The integration preserves last-known values when an API call temporarily fails, so sensors stay available for automations.
- If `sensor.net_injection_price` or `sensor.afnameprijs` shows `unknown`, it means both the day-ahead and Imbalance sources failed on initial startup — check network connectivity.

## Data sources

- **Day-ahead**: [ENTSO-e Transparency Platform](https://transparency.entsoe.eu/)
- **Imbalance**: [Elia Open Data](https://opendata.elia.be/) — dataset `ods161`
