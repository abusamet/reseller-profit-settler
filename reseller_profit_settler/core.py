# SPDX-License-Identifier: MIT
"""Offline supplier-to-reseller profit settlement.

Profit is credited only after delivery, held for a seller-set number of
days (late returns/exchanges), reduced by the reseller's agreed share of
return charges, and compared with payouts already sent. No network, no
wallet access, no payment is ever sent by this tool.
"""
from __future__ import annotations
import csv, re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

def _fmt(d): return format(Decimal(d).normalize(),"f") if Decimal(d)!=0 else "0"
BN_DIGITS=str.maketrans("০১২৩৪৫৬৭৮৯","0123456789")
DELIVERED={"delivered","delivery_done","completed","complete","success"}
RETURNED={"returned","return","refused","rto","failed_delivery"}
CANCELLED={"cancelled","canceled","cancel"}
PENDING={"pending","shipped","in_transit","confirmed","processing","placed",""}

def parse_money(value) -> Decimal:
    if value is None: return Decimal("0")
    s=str(value).translate(BN_DIGITS).strip().replace(",","")
    s=re.sub(r"(?i)\b(tk|bdt|taka)\b","",s).replace("৳","").replace("টাকা","").strip()
    if s in ("","-"): return Decimal("0")
    try: return Decimal(s)
    except InvalidOperation: raise ValueError(f"invalid money value: {value!r}")

def parse_date(value):
    s=str(value or "").strip()
    if not s: return None
    return date.fromisoformat(s[:10])

def mask_account(value) -> str:
    s=re.sub(r"\D","",str(value or ""))
    if len(s)<=4: return "****" if s else ""
    return "*"*(len(s)-4)+s[-4:]

@dataclass(frozen=True)
class Policy:
    hold_days:int=3
    min_withdrawal:Decimal=Decimal("500")
    return_charge_share_pct:Decimal=Decimal("100")
    high_return_rate:Decimal=Decimal("40")
    high_return_min_orders:int=5

@dataclass
class Order:
    order_id:str; reseller_id:str; reseller_name:str; product:str
    selling_price:Decimal; supplier_price:Decimal; status:str
    delivered_date:date|None; return_charge:Decimal; extra_cost:Decimal=Decimal("0")
    @property
    def profit(self): return self.selling_price-self.supplier_price-self.extra_cost

@dataclass
class Payout:
    payout_id:str; reseller_id:str; amount:Decimal; paid_date:date|None
    method:str; account:str; reference:str

def _rows(path):
    with Path(path).open(newline="",encoding="utf-8-sig") as f:
        return [{(k or "").strip().lower():(v or "").strip() for k,v in r.items()} for r in csv.DictReader(f)]

def load_orders(path):
    out=[]
    for r in _rows(path):
        out.append(Order(r.get("order_id",""),r.get("reseller_id",""),r.get("reseller_name",""),
            r.get("product",""),parse_money(r.get("selling_price")),parse_money(r.get("supplier_price")),
            r.get("status","").lower().replace(" ","_"),parse_date(r.get("delivered_date")),
            parse_money(r.get("return_charge")),parse_money(r.get("extra_cost"))))
    return out

def load_payouts(path):
    if not path: return []
    return [Payout(r.get("payout_id",""),r.get("reseller_id",""),parse_money(r.get("amount")),
        parse_date(r.get("date") or r.get("paid_date")),r.get("method",""),r.get("account",""),
        r.get("reference","")) for r in _rows(path)]

def classify(order, as_of, policy, seen):
    if not order.reseller_id: return "MISSING_RESELLER"
    if order.order_id and order.order_id in seen: return "DUPLICATE_ORDER"
    if order.status in CANCELLED: return "CANCELLED"
    if order.status in RETURNED: return "RETURNED_CHARGE"
    if order.status in DELIVERED:
        if order.profit < 0: return "NEGATIVE_MARGIN"
        if order.delivered_date is None: return "DELIVERED_NO_DATE"
        if as_of < order.delivered_date+timedelta(days=policy.hold_days): return "ON_HOLD"
        return "PAYABLE"
    return "PENDING_DELIVERY"

def audit(orders, payouts=(), as_of=None, policy=None):
    as_of=as_of or date.today(); policy=policy or Policy()
    seen=set(); lines=[]; resellers={}
    def bucket(rid,name=""):
        return resellers.setdefault(rid,{"reseller_id":rid,"reseller_name":name,"orders":0,
            "delivered":0,"returned":0,"payable":Decimal(0),"on_hold":Decimal(0),
            "pending_profit":Decimal(0),"return_charges_due":Decimal(0),"paid":Decimal(0),
            "accounts":set(),"flags":[]})
    for o in orders:
        verdict=classify(o,as_of,policy,seen)
        if o.order_id: seen.add(o.order_id)
        share=(o.return_charge*policy.return_charge_share_pct/Decimal(100)).quantize(Decimal("0.01")) if verdict=="RETURNED_CHARGE" else Decimal(0)
        lines.append({"order_id":o.order_id,"reseller_id":o.reseller_id,"product":o.product,
            "status":o.status,"verdict":verdict,"profit":_fmt(o.profit),"return_charge_due":_fmt(share)})
        if not o.reseller_id: continue
        b=bucket(o.reseller_id,o.reseller_name)
        if o.reseller_name and not b["reseller_name"]: b["reseller_name"]=o.reseller_name
        if verdict=="DUPLICATE_ORDER":
            b["flags"].append(f"duplicate order {o.order_id} excluded"); continue
        b["orders"]+=1
        if verdict in ("PAYABLE","ON_HOLD","DELIVERED_NO_DATE","NEGATIVE_MARGIN"): b["delivered"]+=1
        if verdict=="RETURNED_CHARGE": b["returned"]+=1; b["return_charges_due"]+=share
        if verdict=="PAYABLE": b["payable"]+=o.profit
        elif verdict in ("ON_HOLD","DELIVERED_NO_DATE"): b["on_hold"]+=max(o.profit,Decimal(0))
        elif verdict=="PENDING_DELIVERY": b["pending_profit"]+=max(o.profit,Decimal(0))
        elif verdict=="NEGATIVE_MARGIN": b["flags"].append(f"negative margin on {o.order_id}: {o.profit} taka")
    refs=set(); payout_lines=[]
    for p in payouts:
        b=bucket(p.reseller_id); dup=bool(p.reference and p.reference in refs)
        if p.reference: refs.add(p.reference)
        if dup: b["flags"].append(f"duplicate payout reference {p.reference} excluded")
        else: b["paid"]+=p.amount
        if p.account: b["accounts"].add(mask_account(p.account))
        payout_lines.append({"payout_id":p.payout_id,"reseller_id":p.reseller_id,
            "amount":_fmt(p.amount),"method":p.method,"account_masked":mask_account(p.account),
            "reference":p.reference,"duplicate":dup})
    summaries=[]
    for b in resellers.values():
        balance=b["payable"]-b["return_charges_due"]-b["paid"]
        settled=b["delivered"]+b["returned"]
        rate=(Decimal(b["returned"]*100)/settled).quantize(Decimal("0.1")) if settled else Decimal(0)
        if balance<0: verdict="OVERPAID"
        elif balance==0: verdict="SETTLED"
        elif balance<policy.min_withdrawal: verdict="BELOW_MINIMUM"
        else: verdict="READY_TO_PAY"
        if settled>=policy.high_return_min_orders and rate>=policy.high_return_rate:
            b["flags"].append(f"high return rate {rate}%")
        if len(b["accounts"])>1: b["flags"].append("multiple payout accounts seen")
        summaries.append({"reseller_id":b["reseller_id"],"reseller_name":b["reseller_name"],
            "orders":b["orders"],"delivered":b["delivered"],"returned":b["returned"],
            "return_rate_pct":str(rate),"payable":_fmt(b["payable"]),"on_hold":_fmt(b["on_hold"]),
            "pending_profit":_fmt(b["pending_profit"]),"return_charges_due":_fmt(b["return_charges_due"]),
            "already_paid":_fmt(b["paid"]),"balance_due":_fmt(balance),"verdict":verdict,
            "accounts_masked":sorted(b["accounts"]),"flags":b["flags"]})
    summaries.sort(key=lambda x: Decimal(x["balance_due"]),reverse=True)
    totals={"resellers":len(summaries),"orders":len(lines),
        "ready_to_pay_taka":str(sum(Decimal(s["balance_due"]) for s in summaries if s["verdict"]=="READY_TO_PAY")),
        "on_hold_taka":str(sum(Decimal(s["on_hold"]) for s in summaries)),
        "overpaid_taka":str(-sum(Decimal(s["balance_due"]) for s in summaries if Decimal(s["balance_due"])<0)),
        "duplicate_payouts":sum(1 for p in payout_lines if p["duplicate"])}
    problems=any(s["verdict"]=="OVERPAID" or any("duplicate" in f or "negative" in f for f in s["flags"]) for s in summaries)
    return {"as_of":as_of.isoformat(),"policy":{"hold_days":policy.hold_days,
        "min_withdrawal":str(policy.min_withdrawal),
        "return_charge_share_pct":str(policy.return_charge_share_pct)},
        "totals":totals,"resellers":summaries,"orders":lines,"payouts":payout_lines,
        "has_problems":problems}

def statement(summary, lang="en"):
    b=summary["balance_due"]
    if lang=="bn":
        return (f"আসসালামু আলাইকুম {summary['reseller_name'] or summary['reseller_id']}, "
            f"আপনার ডেলিভারি সম্পন্ন অর্ডারের লাভ {summary['payable']} টাকা, রিটার্ন চার্জ {summary['return_charges_due']} টাকা, "
            f"আগে পাঠানো হয়েছে {summary['already_paid']} টাকা। এখন পাওনা {b} টাকা। "
            f"হোল্ডে আছে {summary['on_hold']} টাকা। কোনো অমিল থাকলে অর্ডার নম্বরসহ জানাবেন।")
    return (f"Hello {summary['reseller_name'] or summary['reseller_id']}, delivered-order profit is "
        f"{summary['payable']} taka, return charges {summary['return_charges_due']} taka, already paid "
        f"{summary['already_paid']} taka. Balance due: {b} taka. On hold: {summary['on_hold']} taka. "
        "Please reply with the order ID if anything does not match.")
