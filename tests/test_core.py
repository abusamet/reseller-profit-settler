import json, subprocess, sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from reseller_profit_settler.core import Order, Payout, Policy, audit, mask_account, parse_money, statement
ROOT=Path(__file__).resolve().parents[1]
def o(oid="A1",rid="R1",sell="1450",sup="1050",status="delivered",d=date(2026,12,18),rc="0"):
    return Order(oid,rid,"Demo Reseller","Demo",Decimal(sell),Decimal(sup),status,d,Decimal(rc))
def run(orders,payouts=(),**kw): return audit(orders,payouts,date(2026,12,23),Policy(**kw))
def test_profit_only_after_delivery():
    r=run([o(status="shipped",d=None)]); s=r["resellers"][0]
    assert s["payable"]=="0" and s["pending_profit"]=="400" and s["verdict"]=="SETTLED"
def test_hold_period():
    r=run([o(d=date(2026,12,22))]); assert r["orders"][0]["verdict"]=="ON_HOLD"
    assert r["resellers"][0]["on_hold"]=="400"
def test_hold_releases_on_boundary():
    r=run([o(d=date(2026,12,20))]); assert r["orders"][0]["verdict"]=="PAYABLE"
def test_return_charge_full_share():
    r=run([o(),o("A2",status="returned",d=None,rc="130")])
    assert r["resellers"][0]["balance_due"]=="270"
def test_return_charge_partial_share():
    r=run([o(),o("A2",status="returned",d=None,rc="130")],return_charge_share_pct=Decimal("50"))
    assert r["resellers"][0]["return_charges_due"]=="65"
def test_paid_before_delivery_is_overpaid():
    p=Payout("P1","R1",Decimal("400"),date(2026,12,19),"bKash","01700000001","REF1")
    r=run([o(status="returned",d=None,rc="0")],[p])
    assert r["resellers"][0]["verdict"]=="OVERPAID" and r["has_problems"]
def test_duplicate_payout_reference_excluded():
    p=[Payout("P1","R1",Decimal("100"),None,"bKash","01700000001","REF1"),
       Payout("P2","R1",Decimal("100"),None,"bKash","01700000001","REF1")]
    r=run([o(),o("A2")],p); assert r["resellers"][0]["already_paid"]=="100"
    assert r["totals"]["duplicate_payouts"]==1
def test_duplicate_order_excluded():
    r=run([o(),o()]); assert r["resellers"][0]["payable"]=="400"
def test_negative_margin_flagged_not_paid():
    r=run([o(sell="900",sup="1050")]); assert r["orders"][0]["verdict"]=="NEGATIVE_MARGIN"
    assert r["has_problems"]
def test_below_minimum_and_ready():
    assert run([o()])["resellers"][0]["verdict"]=="BELOW_MINIMUM"
    assert run([o(),o("A2")])["resellers"][0]["verdict"]=="READY_TO_PAY"
def test_high_return_rate_flag():
    orders=[o(f"A{i}",status="returned",d=None) for i in range(3)]+[o("A9"),o("A10")]
    assert any("high return rate" in f for f in run(orders)["resellers"][0]["flags"])
def test_multiple_accounts_flag_and_masking():
    p=[Payout("P1","R1",Decimal("10"),None,"bKash","01700000001","R1"),
       Payout("P2","R1",Decimal("10"),None,"Nagad","01800000002","R2")]
    s=run([o(),o("A2")],p)["resellers"][0]
    assert "01700000001" not in json.dumps(s) and len(s["accounts_masked"])==2
    assert mask_account("01700000001").endswith("0001")
def test_bangla_digits_and_taka():
    assert parse_money("১,৪৫০ টাকা")==Decimal("1450")
def test_cancelled_earns_nothing():
    r=run([o(status="cancelled",d=None)]); assert r["resellers"][0]["balance_due"]=="0"
def test_delivered_without_date_held():
    r=run([o(d=None)]); assert r["orders"][0]["verdict"]=="DELIVERED_NO_DATE"
def test_missing_reseller():
    r=run([o(rid="")]); assert r["orders"][0]["verdict"]=="MISSING_RESELLER"
def test_statement_en_bn():
    s=run([o(),o("A2")])["resellers"][0]
    assert "800" in statement(s,"en") and "800" in statement(s,"bn")
def test_cli_example_json():
    out=subprocess.run([sys.executable,"-m","reseller_profit_settler","audit","examples/orders.csv",
        "--payouts","examples/payouts.csv","--as-of","2026-12-23","--format","json"],
        cwd=ROOT,capture_output=True,text=True)
    assert out.returncode==0; data=json.loads(out.stdout)
    assert data["totals"]["resellers"]==2
def test_cli_strict_exit():
    out=subprocess.run([sys.executable,"-m","reseller_profit_settler","audit","examples/orders.csv",
        "--as-of","2026-12-23","--strict"],cwd=ROOT,capture_output=True,text=True)
    assert out.returncode==0
