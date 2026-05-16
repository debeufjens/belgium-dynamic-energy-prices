# Energy Prices

Home Assistant integration for Belgian dynamic electricity tariffs.

Pulls the **ENTSO-e day-ahead price** for the Belgian bidding zone and the
**Elia imbalance price**, then computes:

- `contract_price` — `belpex × factor + constant` (your supplier formula)
- `contract_injection` — same shape, separate coefficients
- `net_injection` — `contract_injection − imbalance`
- `afnameprijs` — `contract_price + imbalance`

All values exposed in **c€/kWh**, compatible with HA long-term statistics
and Apex Charts (today + tomorrow as attributes on the Belpex sensor).

Configuration is UI-only — add an **ENTSO-e API key** and your contract
coefficients. See the full README for details.
