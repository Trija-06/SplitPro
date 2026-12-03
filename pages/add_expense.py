import streamlit as st
from auth import require_login
from groups import get_members
from expenses import add_expense
from ui import pick_group, expense_form, show_flash, set_flash

user=require_login()
uid=user["id"]

st.title("Add Expense")
show_flash()

group_id=pick_group(uid,"add_expense_group")
members=get_members(group_id,uid)

if "form_id" not in st.session_state:
    st.session_state["form_id"]=0

data=expense_form(members,"add_"+str(group_id)+"_"+str(st.session_state["form_id"]))
if data:
    ok,msg=add_expense(group_id,uid,data["description"],data["amount"],data["category"],data["paid_by"],data["expense_date"],data["method"],data["user_ids"],data["values"])
    if ok:
        st.session_state["form_id"]+=1
    set_flash(ok,msg)
    st.rerun()
