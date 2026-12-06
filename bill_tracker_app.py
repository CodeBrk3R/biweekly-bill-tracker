"""Biweekly Bill Tracker — Streamlit UI (per-user version).

Run with:  streamlit run bill_tracker_app.py
(Install:  pip install -r requirements.txt)

Per-user storage: each visitor's bills live ONLY in their own
browser's localStorage (their cache), under the key
"bill_tracker_data". Nothing is written to a shared file on the
server, so visitors never see or overwrite each other's bills.
A new visitor starts with a blank tracker. Use Export / Import
in the sidebar to back up or move your bills to another browser.
"""

import json
from datetime import date

import streamlit as st
from streamlit_extras.local_storage_manager import local_storage_manager

import bill_tracker_model as m

st.set_page_config(page_title="Biweekly Bill Tracker", layout="wide")

# Browser localStorage for THIS visitor only. Must be created on
# every run; ready() is False on the very first run while the
# browser syncs, so stop and let Streamlit rerun once it is ready.
_storage = local_storage_manager(key="bill_tracker_storage")
if not _storage.ready():
    st.stop()


# ---------------------------------------------------------------------------
# Data loading / saving
# ---------------------------------------------------------------------------

def load() -> m.TrackerData:
    if "data" not in st.session_state:
        payload = _storage.get("bill_tracker_data")
        if payload:
            try:
                st.session_state.data = m.from_dict(payload)
            except Exception:
                st.session_state.data = m.empty_data()
        else:
            st.session_state.data = m.empty_data()
    return st.session_state.data


def save(data: m.TrackerData) -> None:
    # Writes to this browser's localStorage only — never to the server.
    _storage["bill_tracker_data"] = m.to_dict(data)


def purge_checkbox_state() -> None:
    """Drop persisted checkbox widget state so boxes re-render from data.

    Streamlit keeps a checkbox's value in session state by key across
    reruns, so changing the data alone would leave old checkmarks visible.
    """
    for k in [k for k in st.session_state.keys()
              if k.startswith(("bill_", "groc_", "recv_"))]:
        del st.session_state[k]


def checkbox_epoch() -> int:
    """Epoch baked into every paid/received checkbox key.

    Deleting a widget's key is not enough on its own: a real browser can
    re-send the checkbox's old (checked) value for the same key on the
    next run, which resurrects the checkmark — and the toggle handler
    then saves it back as paid. Bumping the epoch gives every checkbox
    a brand-new key, so the browser has no old value to send and the
    boxes render from the data.
    """
    return st.session_state.get("checkbox_epoch", 0)


def bump_checkbox_epoch() -> None:
    st.session_state.checkbox_epoch = checkbox_epoch() + 1


data = load()
settings = data.settings


# ---------------------------------------------------------------------------
# Month navigation
# ---------------------------------------------------------------------------

if "view_year" not in st.session_state or "view_month" not in st.session_state:
    today = date.today()
    st.session_state.view_year, st.session_state.view_month = today.year, today.month

vy, vm = st.session_state.view_year, st.session_state.view_month
month_label = date(vy, vm, 1).strftime("%B %Y")

st.title("💸 Biweekly Bill Tracker")

nav_l, nav_c, nav_r = st.columns([1, 3, 1])
with nav_l:
    if st.button("◀ Prev", use_container_width=True):
        if vm == 1:
            st.session_state.view_year, st.session_state.view_month = vy - 1, 12
        else:
            st.session_state.view_month = vm - 1
        st.rerun()
with nav_c:
    st.markdown(f"<h3 style='text-align:center'>{month_label}</h3>",
                unsafe_allow_html=True)
with nav_r:
    if st.button("Next ▶", use_container_width=True):
        if vm == 12:
            st.session_state.view_year, st.session_state.view_month = vy + 1, 1
        else:
            st.session_state.view_month = vm + 1
        st.rerun()

vy, vm = st.session_state.view_year, st.session_state.view_month
paydays = m.paydays_in_month(data, vy, vm)


# ---------------------------------------------------------------------------
# Sidebar: settings + CSV export
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("⚙️ Settings")

    paycheck = st.number_input("Paycheck amount ($)", min_value=0.0,
                               value=settings.paycheck_amount_cents / 100,
                               step=50.0, format="%.2f")
    grocery = st.number_input("Groceries per paycheck ($)", min_value=0.0,
                              value=settings.grocery_amount_cents / 100,
                              step=25.0, format="%.2f")
    anchor = st.text_input("Payday anchor (YYYY-MM-DD)",
                           value=settings.payday_anchor)

    if st.button("Save settings"):
        settings.paycheck_amount_cents = round(paycheck * 100)
        settings.grocery_amount_cents = round(grocery * 100)
        settings.payday_anchor = anchor.strip()
        save(data)
        st.success("Settings saved.")
        st.rerun()

    st.divider()
    st.header(f"📅 {month_label}")
    st.caption("Checking and credit card debt are tracked per month — "
               "a new month starts at $0. Changes save automatically.")
    m_check, m_debt = m.get_month_finances(data, vy, vm)

    def _save_month_finances():
        # on_change runs before the script re-executes; the widget's new
        # value is already in session state under its key.
        m.set_month_finances(
            data, vy, vm,
            round(st.session_state[f"mcheck_{vy}-{vm}"] * 100),
            round(st.session_state[f"mdebt_{vy}-{vm}"] * 100))
        save(data)

    st.number_input("Checking balance ($)",
                    value=m_check / 100,
                    step=50.0, format="%.2f",
                    key=f"mcheck_{vy}-{vm}",
                    on_change=_save_month_finances)
    st.number_input("Credit card debt ($)", min_value=0.0,
                    value=m_debt / 100,
                    step=50.0, format="%.2f",
                    key=f"mdebt_{vy}-{vm}",
                    on_change=_save_month_finances)

    st.divider()
    st.header("📥 Export")
    csv_text = m.build_csv(data, vy, vm, date.today())
    fname = f"bill_tracker_{vy}-{vm:02d}.csv"
    st.download_button("Save to CSV", data=csv_text, file_name=fname,
                       mime="text/csv", use_container_width=True)

    st.divider()
    st.header("💾 Your data")
    st.caption("Saved in this browser only — other visitors can't see it. "
               "Clearing browser data will erase it, so export a backup.")
    json_text = json.dumps(m.to_dict(data), indent=2)
    st.download_button("Export my bills (JSON)", data=json_text,
                       file_name="my-bills.json", mime="application/json",
                       use_container_width=True)
    uploaded = st.file_uploader("Import my bills (JSON)", type=["json"],
                                key="import_bills")
    if uploaded is not None:
        try:
            imported = m.from_dict(json.load(uploaded))
            st.session_state.data = imported
            save(imported)
            st.success("Imported — these bills are now saved in this browser.")
            st.rerun()
        except Exception as e:
            st.error(f"Couldn't import that file: {e}")
    if st.button("Erase my bills from this browser", use_container_width=True):
        try:
            del _storage["bill_tracker_data"]
        except KeyError:
            pass
        st.session_state.data = m.empty_data()
        purge_checkbox_state()
        bump_checkbox_epoch()
        st.rerun()

    st.divider()
    st.header("🗑 Data")
    if st.session_state.get("confirm_clear"):
        st.warning("Delete ALL bills and clear every paid checkmark? "
                   "Settings are kept.")
        cc1, cc2 = st.columns(2)
        if cc1.button("Yes, clear", use_container_width=True):
            data.bills = []
            data.paid_keys = set()
            data.received_paychecks = set()
            save(data)
            purge_checkbox_state()
            bump_checkbox_epoch()
            st.session_state.confirm_clear = False
            st.rerun()
        if cc2.button("Cancel", use_container_width=True):
            st.session_state.confirm_clear = False
            st.rerun()
    elif st.session_state.get("confirm_uncheck"):
        st.warning("Uncheck every bill, grocery item, and 'already received' "
                   "box? Bills and settings stay put.")
        uc1, uc2 = st.columns(2)
        if uc1.button("Yes, uncheck all", use_container_width=True):
            data.paid_keys = set()
            data.received_paychecks = set()
            save(data)
            purge_checkbox_state()
            bump_checkbox_epoch()
            st.session_state.confirm_uncheck = False
            st.rerun()
        if uc2.button("Cancel", use_container_width=True):
            st.session_state.confirm_uncheck = False
            st.rerun()
    else:
        if st.button("Clear all checkmarks", use_container_width=True):
            st.session_state.confirm_uncheck = True
            st.rerun()
        if st.button("Clear all bills", use_container_width=True):
            st.session_state.confirm_clear = True
            st.rerun()


# ---------------------------------------------------------------------------
# Monthly cash flow
# ---------------------------------------------------------------------------

cf = m.monthly_cash_flow(data, paydays, vy, vm, date.today())
st.subheader("Monthly cash flow")
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Upcoming income", m.cents_to_str(cf["income_cents"]))
c2.metric("Checking", m.cents_to_str(cf["checking_cents"]))
c3.metric("CC debt", m.cents_to_str(-cf["debt_cents"]))
c4.metric("Unpaid bills", m.cents_to_str(-cf["unpaid_bills_cents"]))
c5.metric("Unpaid groceries", m.cents_to_str(-cf["unpaid_groceries_cents"]))
net = cf["net_cents"]
c6.metric("Net cash flow", m.cents_to_str(net),
          delta="OK" if net >= 0 else "OVER", delta_color="normal" if net >= 0 else "inverse")
st.divider()


# ---------------------------------------------------------------------------
# Paycheck columns
# ---------------------------------------------------------------------------

assign_labels = {m.ASSIGN_FIRST: "First paycheck",
                 m.ASSIGN_SECOND: "Second paycheck",
                 m.ASSIGN_DUE: "By due date"}

# Single Add bill form (used to be one per paycheck column).
with st.expander("➕ Add bill"):
    with st.form("add_bill"):
        name = st.text_input("Name")
        amount = st.text_input("Amount ($)", value="0.00")
        due_day = st.number_input("Due day of month", min_value=1,
                                  max_value=31, value=1)
        assignment = st.selectbox("Paycheck",
                                  options=list(assign_labels),
                                  format_func=assign_labels.get)
        autopay = st.checkbox("Autopay")
        if st.form_submit_button("Add"):
            try:
                cents = m.parse_money_to_cents(amount)
                m.add_bill(data, name or "Untitled", cents,
                           int(due_day), assignment, autopay)
                save(data)
                st.success(f"Added {name}.")
                st.rerun()
            except ValueError as e:
                st.error(f"Bad amount: {e}")

cols = st.columns(len(paydays)) if paydays else []

for i, payday in enumerate(paydays):
    summ = m.paycheck_summary(data, paydays, i, vy, vm)
    with cols[i]:
        st.markdown(f"### Paycheck {i + 1} — {payday.strftime('%a %b %d')}")
        st.caption(f"Income: {m.cents_to_str(summ['income_cents'])}")

        recv = st.checkbox("Already received",
                           value=summ["received"],
                           key=f"recv_{checkbox_epoch()}_{vy}-{vm}-{payday.isoformat()}")
        if recv != summ["received"]:
            m.toggle_paycheck_received(data, payday)
            save(data)
            st.rerun()

        st.markdown("**Bills**")
        for b in summ["bills"]:
            paid = m.is_bill_paid(data, b.id)
            badge = " 🔁" if b.is_autopay else ""
            label = f"{b.name}{badge} — {m.cents_to_str(b.amount_cents)} (due {b.due_day})"
            new_val = st.checkbox(label, value=paid,
                                  key=f"bill_{checkbox_epoch()}_{vy}-{vm}-{payday.isoformat()}-{b.id}")
            if new_val != paid:
                m.toggle_bill_paid(data, b.id)
                save(data)
                st.rerun()

        st.markdown("**Groceries**")
        for g_idx, g in enumerate(summ["groceries"]):
            glabel = f"{g['label']} — {m.cents_to_str(g['amount_cents'])}"
            new_val = st.checkbox(glabel, value=g["paid"],
                                  key=f"groc_{checkbox_epoch()}_{vy}-{vm}-{payday.isoformat()}-{g_idx}")
            if new_val != g["paid"]:
                m.toggle_grocery_paid(data, payday, g_idx)
                save(data)
                st.rerun()

        st.markdown("---")
        st.write(f"Expenses: **{m.cents_to_str(summ['expenses_cents'])}**")
        st.write(f"Paid: {m.cents_to_str(summ['paid_cents'])} · "
                 f"Outstanding: {m.cents_to_str(summ['unpaid_cents'])}")
        rem = summ["remaining_cents"]
        st.write(f"Planned surplus: "
                 f"{':green[' if rem >= 0 else ':red['}"
                 f"{m.cents_to_str(rem)}]")


# ---------------------------------------------------------------------------
# Manage bills (edit / delete)
# ---------------------------------------------------------------------------

st.divider()
with st.expander("🛠 Manage bills (edit / delete)"):
    if not data.bills:
        st.write("No bills yet.")
    for b in sorted(data.bills, key=lambda x: x.id):
        with st.expander(f"{b.name} — {m.cents_to_str(b.amount_cents)}"):
            with st.form(f"edit_{b.id}"):
                name = st.text_input("Name", value=b.name)
                amount = st.text_input("Amount ($)",
                                       value=f"{b.amount_cents / 100:.2f}")
                due_day = st.number_input("Due day of month", min_value=1,
                                          max_value=31, value=b.due_day)
                assignment = st.selectbox(
                    "Paycheck", options=list(assign_labels),
                    index=list(assign_labels).index(b.assignment),
                    format_func=assign_labels.get)
                autopay = st.checkbox("Autopay", value=b.is_autopay)
                c_save, c_del = st.columns(2)
                do_save = c_save.form_submit_button("Save changes")
                do_del = c_del.form_submit_button("Delete bill")
                if do_save:
                    try:
                        m.update_bill(data, b.id, name=name.strip() or b.name,
                                      amount_cents=m.parse_money_to_cents(amount),
                                      due_day=int(due_day),
                                      assignment=assignment, is_autopay=autopay)
                        save(data)
                        st.success("Saved.")
                        st.rerun()
                    except ValueError as e:
                        st.error(f"Bad amount: {e}")
                if do_del:
                    m.delete_bill(data, b.id)
                    save(data)
                    st.success(f"Deleted {b.name}.")
                    st.rerun()

st.caption("Your bills auto-save in this browser only — each visitor sees only their own bills.")
