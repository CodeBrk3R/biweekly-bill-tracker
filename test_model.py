"""Tests for bill_tracker_model.py — run with: python3 test_model.py"""
import csv
import io
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bill_tracker_model as m


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print(f"  ok: {msg}")


print("== seed data ==")
d = m.seed_data()
check(len(d.bills) == 11, "11 bills seeded")
check(d.settings.paycheck_amount_cents == 270000, "paycheck $2,700")
check(d.settings.payday_anchor == "2026-10-08", "anchor Thu Oct 8 2026")
check(d.settings.checking_balance_cents == 38500, "checking $385")
check(d.settings.credit_card_debt_cents == 120500, "cc debt $1,205")
check(d.settings.grocery_amount_cents == 50000, "groceries $500/paycheck")

print("== payday math ==")
pds = m.paydays_in_month(d, 2026, 10)
check(pds == [date(2026, 10, 8), date(2026, 10, 22)],
      f"Oct 2026 paydays = {pds}")
check(date(2026, 10, 8).weekday() == 3, "Oct 8 2026 is a Thursday")
pds_nov = m.paydays_in_month(d, 2026, 11)
check(pds_nov == [date(2026, 11, 5), date(2026, 11, 19)],
      f"Nov 2026 paydays = {pds_nov}")
pds_sep = m.paydays_in_month(d, 2026, 9)
check(pds_sep == [date(2026, 9, 10), date(2026, 9, 24)],
      f"Sep 2026 paydays = {pds_sep}")

print("== bill assignment (Oct 2026) ==")
by_name = {b.name: b for b in d.bills}
check(m.assign_bill(by_name["Rent"], pds, 2026, 10) == 1, "Rent -> paycheck 2")
check(m.assign_bill(by_name["Nelnet"], pds, 2026, 10) == 1, "Nelnet -> paycheck 2")
check(m.assign_bill(by_name["Diapers"], pds, 2026, 10) == 0, "Diapers (due 1) -> paycheck 1")
check(m.assign_bill(by_name["K loans"], pds, 2026, 10) == 0, "K loans (due 1) -> paycheck 1")
check(m.assign_bill(by_name["Fidium"], pds, 2026, 10) == 0, "Fidium (due 21) -> paycheck 1")
check(m.assign_bill(by_name["Sprint"], pds, 2026, 10) == 1, "Sprint (due 30) -> paycheck 2")
check(m.assign_bill(by_name["Peleton"], pds, 2026, 10) == 1, "Peleton (due 25) -> paycheck 2")
check(m.assign_bill(by_name["Apple storage"], pds, 2026, 10) == 1,
      "Apple storage (due 25) -> paycheck 2")
check(m.assign_bill(by_name["Heat"], pds, 2026, 10) == 0, "Heat (due 1) -> paycheck 1")

p1 = m.bills_for_paycheck(d, pds, 0, 2026, 10)
p2 = m.bills_for_paycheck(d, pds, 1, 2026, 10)
p1_total = sum(b.amount_cents for b in p1)
p2_total = sum(b.amount_cents for b in p2)
check(p1_total == 8500 + 94000 + 39806 + 30000 + 5000 + 8500,
      f"paycheck 1 bills = {m.cents_to_str(p1_total)}")
check(p2_total == 12500 + 9400 + 140000 + 1500 + 400,
      f"paycheck 2 bills = {m.cents_to_str(p2_total)}")

print("== groceries ==")
g = m.grocery_items(d, pds[0])
check(len(g) == 2 and g[0]["amount_cents"] == 25000 and g[1]["amount_cents"] == 25000,
      "two $250 grocery items")
check(g[0]["paid"] is False, "groceries start unpaid")
d2 = m.seed_data()
check(any(x["paid"] for x in m.grocery_items(d2, date(2026, 10, 22))),
      "seeded grocery:2026-10-22:1 shows paid")
check(m.is_bill_paid(d2, 2) and m.is_bill_paid(d2, 4)
      and m.is_bill_paid(d2, 7) and m.is_bill_paid(d2, 11),
      "seeded paid bills (2,4,7,11)")

print("== paycheck summary ==")
s0 = m.paycheck_summary(d2, pds, 0, 2026, 10)
check(s0["expenses_cents"] == p1_total + 50000, "p1 expenses = bills + $500 groceries")
check(s0["remaining_cents"] == 270000 - (p1_total + 50000),
      f"p1 planned surplus = {m.cents_to_str(s0['remaining_cents'])}")
# unpaid p1: Diapers 85 paid, Heat 398.06 paid, Dog food 50 paid; groceries unpaid
unpaid_p1 = (94000 + 30000 + 8500) + 50000
check(s0["unpaid_cents"] == unpaid_p1, f"p1 outstanding = {m.cents_to_str(unpaid_p1)}")

print("== monthly cash flow ==")
today = date(2026, 10, 7)  # before first payday: both paychecks count
# October's own checking/debt (months start at 0 until entered)
m.set_month_finances(d2, 2026, 10, 38500, 120500)
cf = m.monthly_cash_flow(d2, pds, 2026, 10, today)
check(cf["income_cents"] == 540000, "income = 2 x $2,700 while both upcoming")
unpaid_bills_all = (p1_total - (8500 + 39806 + 5000)) + (p2_total - 400)
check(cf["unpaid_bills_cents"] == unpaid_bills_all,
      f"unpaid bills = {m.cents_to_str(unpaid_bills_all)}")
# unpaid groceries: all 4 items except grocery:2026-10-22:1
check(cf["unpaid_groceries_cents"] == 75000, "unpaid groceries = $750")
expected_net = 540000 + 38500 - 120500 - unpaid_bills_all - 75000
check(cf["net_cents"] == expected_net,
      f"net cash flow = {m.cents_to_str(expected_net)}")

# past paychecks drop out
cf_late = m.monthly_cash_flow(d2, pds, 2026, 10, date(2026, 10, 9))
check(cf_late["income_cents"] == 270000,
      "after Oct 8, only the Oct 22 paycheck counts")

# already-received paycheck is subtracted from income
d3 = m.seed_data()
m.toggle_paycheck_received(d3, date(2026, 10, 8))
cf_recv = m.monthly_cash_flow(d3, pds, 2026, 10, today)
check(cf_recv["income_cents"] == 270000,
      "received Oct 8 paycheck subtracted from income total")

print("== per-month finances ==")
d5 = m.seed_data()
check(m.get_month_finances(d5, 2026, 10) == (0, 0),
      "fresh month starts at $0 checking / $0 debt")
check(m.get_month_finances(d5, 2026, 11) == (0, 0),
      "next month also starts at 0")
m.set_month_finances(d5, 2026, 11, 50000, 10000)
check(m.get_month_finances(d5, 2026, 11) == (50000, 10000),
      "November keeps its own values")
check(m.get_month_finances(d5, 2026, 10) == (0, 0),
      "October untouched by November's values")
pds_nov = m.paydays_in_month(d5, 2026, 11)
cf_nov = m.monthly_cash_flow(d5, pds_nov, 2026, 11, date(2026, 11, 1))
check(cf_nov["checking_cents"] == 50000 and cf_nov["debt_cents"] == 10000,
      "November cash flow uses November's finances")
cf_oct = m.monthly_cash_flow(d5, pds, 2026, 10, today)
check(cf_oct["checking_cents"] == 0 and cf_oct["debt_cents"] == 0,
      "October cash flow still starts at 0")
with tempfile.TemporaryDirectory() as td:
    path = os.path.join(td, "data.json")
    m.save_data(d5, path)
    back = m.load_data(path)
    check(back.monthly_finances.get("2026-11")
          == {"checking_cents": 50000, "debt_cents": 10000},
          "monthly finances survive round-trip")
    check(m.get_month_finances(back, 2026, 10) == (0, 0),
          "unsaved month still 0 after reload")

print("== CRUD ==")
d4 = m.seed_data()
b = m.add_bill(d4, "Test bill", 9999, 15, m.ASSIGN_FIRST, True)
check(b.id == 12 and b.name == "Test bill", "add_bill assigns next id")
check(m.assign_bill(b, pds, 2026, 10) == 0, "explicit first-paycheck assignment")
m.update_bill(d4, 12, amount_cents=10000)
check(next(x for x in d4.bills if x.id == 12).amount_cents == 10000,
      "update_bill works")
m.toggle_bill_paid(d4, 12)
check(m.is_bill_paid(d4, 12), "toggle on")
m.delete_bill(d4, 12)
check(all(x.id != 12 for x in d4.bills) and not m.is_bill_paid(d4, 12),
      "delete_bill removes bill and its paid state")

print("== persistence round-trip ==")
with tempfile.TemporaryDirectory() as td:
    path = os.path.join(td, "data.json")
    m.save_data(d4, path)
    back = m.load_data(path)
    check(len(back.bills) == len(d4.bills), "bills survive round-trip")
    check(back.paid_keys == d4.paid_keys, "paid keys survive round-trip")
    check(back.settings.payday_anchor == d4.settings.payday_anchor,
          "settings survive round-trip")
    check(m.load_data(os.path.join(td, "missing.json")).bills != [],
          "missing file -> seeded data")

print("== money helpers ==")
check(m.cents_to_str(39806) == "$398.06", "cents_to_str")
check(m.cents_to_str(-120500) == "-$1,205.00", "cents_to_str negative")
check(m.parse_money_to_cents("$1,234.56") == 123456, "parse with $ and comma")
check(m.parse_money_to_cents("85") == 8500, "parse whole dollars")
try:
    m.parse_money_to_cents("abc")
    raise SystemExit("parse should have raised")
except ValueError:
    print("  ok: parse rejects junk")

print("== CSV export ==")
csv_text = m.build_csv(d2, 2026, 10, today)
rows = list(csv.reader(io.StringIO(csv_text)))
check(rows[0] == ["Type", "Paycheck", "Pay date", "Item", "Amount",
                  "Due day", "Autopay", "Paid"], "CSV header")
bill_rows = [r for r in rows if r and r[0] == "Bill"]
groc_rows = [r for r in rows if r and r[0] == "Grocery"]
check(len(bill_rows) == 11, "11 bill rows in CSV")
check(len(groc_rows) == 4, "4 grocery rows in CSV")
rent_row = next(r for r in bill_rows if r[3] == "Rent")
check(rent_row[1] == "Paycheck 2" and rent_row[4] == "1400.00",
      "Rent row correct")
summ_rows = [r for r in rows if r and r[0] == "Summary"]
net_row = next(r for r in summ_rows if r[1] == "Net cash flow")
check(float(net_row[4]) == expected_net / 100, "CSV net cash flow matches")

print("\nALL MODEL TESTS PASSED")
