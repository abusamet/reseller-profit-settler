# Automation workflow — weekly reseller settlement

1. Export orders (order_id, reseller_id, selling_price, supplier_price, status, delivered_date, return_charge) and payouts (payout_id, reseller_id, amount, date, method, account, reference) to CSV.
2. Run: `python -m reseller_profit_settler audit orders.csv --payouts payouts.csv --hold-days 3 --min-withdrawal 500 --return-share 100 --strict`
3. If strict mode exits non-zero, resolve OVERPAID / duplicate / negative-margin rows before paying anyone.
4. Send each READY_TO_PAY reseller their EN/BN statement draft; wait for dispute replies with order IDs.
5. A human sends payouts, records the new reference, and re-runs the audit to confirm SETTLED.
6. Review high-return-rate resellers monthly: coach, require advance on risky orders, or pause — a human decides.
