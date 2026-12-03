import streamlit as st
from auth import require_login
from groups import get_members
from expenses import CATEGORIES, get_group_expenses, get_expense_details, update_expense, delete_expense, can_modify
from ui import pick_group, expense_form, money, show_flash, set_flash

user=require_login()
uid=user["id"]

@st.dialog("Edit expense")
def edit_dialog(expense,splits):
    members=get_members(expense["group_id"],uid)
    data=expense_form(members,"edit_"+str(expense["id"]),expense,splits,"Update expense")
    if data:
        ok,msg=update_expense(expense["id"],uid,data["description"],data["amount"],data["category"],data["paid_by"],data["expense_date"],data["method"],data["user_ids"],data["values"])
        if ok:
            set_flash(ok,msg)
            st.rerun()
        else:
            st.error(msg)

@st.dialog("Delete expense")
def delete_dialog(expense):
    st.warning("Delete '"+expense["description"]+"' ("+money(expense["amount"])+")? This changes the group balances and cannot be undone.")
    c1,c2=st.columns(2)
    if c1.button("Yes, delete",type="primary"):
        ok,msg=delete_expense(expense["id"],uid)
        set_flash(ok,msg)
        st.rerun()
    if c2.button("Cancel"):
        st.rerun()

st.title("Expense History")
show_flash()

group_id=pick_group(uid,"history_group")

f1,f2=st.columns(2)
category=f1.selectbox("Category",["All"]+CATEGORIES)
use_dates=f2.checkbox("Filter by date range")
start=None
end=None
if use_dates:
    d1,d2=st.columns(2)
    start=d1.date_input("From",key="history_from")
    end=d2.date_input("To",key="history_to")

expenses=get_group_expenses(group_id,uid,None if category=="All" else category,start,end)
if not expenses:
    st.info("No expenses found.")
    st.stop()

rows=[]
for e in expenses:
    rows.append({"ID":e["id"],"Date":e["expense_date"],"Description":e["description"],"Category":e["category"],"Amount":money(e["amount"]),"Paid by":e["paid_by_name"],"Split":e["split_method"]})
st.dataframe(rows,hide_index=True)

labels={}
for e in expenses:
    labels[e["id"]]="#"+str(e["id"])+" - "+e["description"]+" - "+money(e["amount"])
expense_id=st.selectbox("View expense details",list(labels.keys()),format_func=lambda x:labels[x])
expense,splits=get_expense_details(expense_id,uid)
if not expense:
    st.error("Expense not found")
    st.stop()

with st.container(border=True):
    st.markdown("**"+expense["description"]+"**")
    st.write("Amount: "+money(expense["amount"])+" | Category: "+expense["category"]+" | Date: "+str(expense["expense_date"]))
    st.write("Paid by: "+expense["paid_by_name"]+" | Split: "+expense["split_method"])
    split_rows=[]
    for s in splits:
        split_rows.append({"Member":s["name"],"Owes":money(s["owed_amount"])})
    st.dataframe(split_rows,hide_index=True)
    if can_modify(expense,uid):
        b1,b2=st.columns(2)
        if b1.button("Edit expense"):
            edit_dialog(expense,splits)
        if b2.button("Delete expense"):
            delete_dialog(expense)
    else:
        st.caption("Only the payer or the group admin can edit or delete this expense.")
