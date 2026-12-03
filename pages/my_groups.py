import streamlit as st
from auth import require_login
from groups import CATEGORIES, create_group, get_user_groups, get_group, get_members, add_member, remove_member
from expenses import get_group_expenses, calculate_group_balances
from ui import money, show_flash, set_flash

user=require_login()
uid=user["id"]

st.title("My Groups")
show_flash()

with st.expander("Create a new group"):
    with st.form("create_group_form",clear_on_submit=True):
        name=st.text_input("Group name")
        description=st.text_input("Description")
        category=st.selectbox("Category",CATEGORIES)
        submitted=st.form_submit_button("Create group",type="primary")
    if submitted:
        group_id,msg=create_group(uid,name,description,category)
        set_flash(group_id is not None,msg)
        st.rerun()

groups=get_user_groups(uid)
if not groups:
    st.info("You are not in any group yet. Create your first group above.")
    st.stop()

table=[]
for g in groups:
    table.append({"Group":g["name"],"Category":g["category"],"Members":g["members"],"Your role":g["role"].capitalize(),"Created":g["created_at"]})
st.dataframe(table,hide_index=True)

names={}
for g in groups:
    names[g["id"]]=g["name"]
group_id=st.selectbox("Open a group",list(names.keys()),format_func=lambda x:names[x])
group=get_group(group_id,uid)
if not group:
    st.error("You cannot access this group")
    st.stop()

st.subheader(group["name"])
if group["description"]:
    st.caption(group["description"])

members_tab,expenses_tab,balances_tab=st.tabs(["Members","Expenses","Balances"])

with members_tab:
    members=get_members(group_id,uid)
    is_admin=any(m["id"]==uid and m["role"]=="admin" for m in members)
    rows=[]
    for m in members:
        rows.append({"Name":m["name"],"Email":m["email"],"Role":m["role"].capitalize(),"Joined":m["joined_at"]})
    st.dataframe(rows,hide_index=True)

    if is_admin:
        with st.form("add_member_form",clear_on_submit=True):
            email=st.text_input("Add member by registered email")
            added=st.form_submit_button("Add member")
        if added:
            ok,msg=add_member(group_id,uid,email)
            set_flash(ok,msg)
            st.rerun()

        removable={}
        for m in members:
            if m["role"]!="admin":
                removable[m["id"]]=m["name"]
        if removable:
            who=st.selectbox("Remove a member",list(removable.keys()),format_func=lambda x:removable[x])
            if st.button("Remove member"):
                ok,msg=remove_member(group_id,uid,who)
                set_flash(ok,msg)
                st.rerun()
    else:
        st.caption("Only the group admin can add or remove members.")

with expenses_tab:
    expenses=get_group_expenses(group_id,uid)
    if expenses:
        rows=[]
        for e in expenses:
            rows.append({"Date":e["expense_date"],"Description":e["description"],"Category":e["category"],"Amount":money(e["amount"]),"Paid by":e["paid_by_name"],"Split":e["split_method"]})
        st.dataframe(rows,hide_index=True)
    else:
        st.info("No expenses in this group yet.")

with balances_tab:
    balances=calculate_group_balances(group_id)
    member_names={}
    for m in get_members(group_id,uid):
        member_names[m["id"]]=m["name"]
    rows=[]
    for member_id,balance in balances.items():
        if balance>0:
            status="Gets back"
        elif balance<0:
            status="Owes"
        else:
            status="Settled"
        rows.append({"Member":member_names.get(member_id,"Former member"),"Net balance":money(balance),"Status":status})
    st.dataframe(rows,hide_index=True)
