<p align="center"><img src="assets/banner.svg" alt="reseller-profit-settler banner" width="100%"></p>

<h1 align="center">reseller-profit-settler</h1>
<p align="center"><strong>Pay Bangladesh F-commerce reseller profit only after delivery — and prove every taka.</strong></p>

<p align="center">
<img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-yellow.svg">
<img alt="CI" src="https://github.com/abusamet/reseller-profit-settler/actions/workflows/ci.yml/badge.svg">
<img alt="Version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-blue.svg">
<img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-blue.svg">
<img alt="PRs Welcome" src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg">
</p>

## Why This Exists

In Bangladesh's reseller/dropshipping economy, the supplier ships COD and the reseller earns the gap between selling price and supplier price. Payouts are where trust breaks: profit paid at order placement for parcels that later return, balances kept in two different notebooks, dozens of hand-sent bKash/Nagad transfers with no reference, and late payouts that send active resellers to another supplier. Platform wallet modules solve this inside their own systems; a supplier running on sheets and Messenger has no offline way to audit the same rules. This tool is that audit.

## Key Features

- **Delivered-only credit** — pending/shipped orders earn nothing yet; cancelled orders earn nothing ever.
- **Hold period** — delivered profit stays `ON_HOLD` for your late-return window (default 3 days); delivered-without-date is held, never guessed.
- **Return-charge sharing** — deduct the reseller's agreed share (0–100%) of each return charge.
- **Payout reconciliation** — already-paid amounts subtracted; duplicate payout references and duplicate orders excluded and flagged.
- **Verdicts** — `READY_TO_PAY`, `BELOW_MINIMUM`, `SETTLED`, `OVERPAID` per reseller, with ready/on-hold/overpaid taka totals.
- **Risk flags** — negative margin, high return rate, multiple payout accounts; account numbers always masked.
- **EN/BN statement drafts** per reseller, Bangla-digit and taka-format parsing, text/JSON/CSV output, `--strict` exit code for automation.
- Fully offline, standard library only. It never sends money.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Settlement flow diagram" width="100%"></p>

Orders CSV → delivered check → hold-period check → return-charge deduction → payout reconciliation → per-reseller balance and verdict. All money maths uses `Decimal`.

## Quick Start

```bash
git clone https://github.com/abusamet/reseller-profit-settler.git
cd reseller-profit-settler
python -m reseller_profit_settler audit examples/orders.csv --payouts examples/payouts.csv --as-of 2026-12-23
```

Expected output (fictional sample data):

```text
Reseller profit settlement as of 2026-12-23
Resellers: 2  Orders: 5  Ready to pay: 0 taka  On hold: 400 taka  Overpaid: 0 taka

[BELOW_MINIMUM] R02 Fictional Reseller Two balance 450 taka (payable 450, hold 0, returns 0, paid 0, return rate 0.0%)
  Hello Fictional Reseller Two, delivered-order profit is 450 taka, return charges 0 taka, already paid 0 taka. Balance due: 450 taka. On hold: 0 taka. Please reply with the order ID if anything does not match.
[BELOW_MINIMUM] R01 Fictional Reseller One balance 70 taka (payable 400, hold 400, returns 130, paid 200, return rate 33.3%)
  Hello Fictional Reseller One, delivered-order profit is 400 taka, return charges 130 taka, already paid 200 taka. Balance due: 70 taka. On hold: 400 taka. Please reply with the order ID if anything does not match.
```

Your own files:

```bash
python -m reseller_profit_settler audit orders.csv --payouts payouts.csv \
  --hold-days 3 --min-withdrawal 500 --return-share 100 --lang bn --strict
python -m reseller_profit_settler audit orders.csv --format json
python -m pytest -q
```

Orders CSV columns: `order_id,reseller_id,reseller_name,product,selling_price,supplier_price,status,delivered_date,return_charge,extra_cost`
Payouts CSV columns: `payout_id,reseller_id,amount,date,method,account,reference`

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for a settlement assistant that never quotes a balance without the audit and never sends money.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — weekly settlement runbook with a human approval gate before payout.

## Limitations

- It audits the CSVs you give it; wrong statuses or prices produce wrong balances. It does not connect to couriers, wallets, or marketplaces.
- Delivery-charge profit/loss is only counted if you record it in `extra_cost`.
- Policy values (hold days, minimum, return share) are yours to set — defaults are starting points, not advice.
- Not published on PyPI; install from source.

## Roadmap

- Per-product supplier-price history checks
- Exchange-adjusted profit (kept-item repricing)
- Monthly reseller scorecards

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Fictional sample data only — never commit real reseller or wallet data.

## License

MIT — Copyright (c) 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
