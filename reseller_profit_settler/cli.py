# SPDX-License-Identifier: MIT
from __future__ import annotations
import argparse, csv, io, json, sys
from datetime import date
from decimal import Decimal
from .core import Policy, audit, load_orders, load_payouts, parse_money, statement

def render_text(r, lang):
    t=r["totals"]; out=[f"Reseller profit settlement as of {r['as_of']}",
        f"Resellers: {t['resellers']}  Orders: {t['orders']}  Ready to pay: {t['ready_to_pay_taka']} taka  "
        f"On hold: {t['on_hold_taka']} taka  Overpaid: {t['overpaid_taka']} taka",""]
    for s in r["resellers"]:
        out.append(f"[{s['verdict']}] {s['reseller_id']} {s['reseller_name']} balance {s['balance_due']} taka "
            f"(payable {s['payable']}, hold {s['on_hold']}, returns {s['return_charges_due']}, paid {s['already_paid']}, "
            f"return rate {s['return_rate_pct']}%)")
        for f in s["flags"]: out.append(f"  ! {f}")
        out.append("  "+statement(s,lang))
    return "\n".join(out)

def render_csv(r):
    buf=io.StringIO(); fields=["reseller_id","reseller_name","verdict","balance_due","payable","on_hold",
        "pending_profit","return_charges_due","already_paid","return_rate_pct"]
    wr=csv.DictWriter(buf,fieldnames=fields); wr.writeheader()
    for s in r["resellers"]: wr.writerow({k:s[k] for k in fields})
    return buf.getvalue().strip()

def main(argv=None):
    p=argparse.ArgumentParser(prog="reseller-profit-settler",description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("audit",help="audit reseller orders and payouts from CSV")
    a.add_argument("orders"); a.add_argument("--payouts")
    a.add_argument("--as-of",default=date.today().isoformat())
    a.add_argument("--hold-days",type=int,default=3)
    a.add_argument("--min-withdrawal",default="500")
    a.add_argument("--return-share",default="100",help="percent of return charge borne by reseller")
    a.add_argument("--format",choices=["text","json","csv"],default="text")
    a.add_argument("--lang",choices=["en","bn"],default="en")
    a.add_argument("--strict",action="store_true",help="exit 2 on overpayment/duplicates/negative margin")
    args=p.parse_args(argv)
    policy=Policy(args.hold_days,parse_money(args.min_withdrawal),parse_money(args.return_share))
    r=audit(load_orders(args.orders),load_payouts(args.payouts),date.fromisoformat(args.as_of),policy)
    print(json.dumps(r,ensure_ascii=False,indent=2) if args.format=="json"
          else render_csv(r) if args.format=="csv" else render_text(r,args.lang))
    return 2 if args.strict and r["has_problems"] else 0

if __name__=="__main__": sys.exit(main())
