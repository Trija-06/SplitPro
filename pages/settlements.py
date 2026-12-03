import streamlit as st
from auth import require_login
from settlements import get_names, get_suggestions, get_group_settlements, mark_as_paid, mark_as_received, confirm_settlement, cancel_settlement
from ui import pick_group, money, show_flash, set_flash

user=require_login()
uid=user["id"]

@st.dialog("Confirm payment")
def paid_dialog(group_id,to_user,to_name,amount):
    st.write("Mark **"+money(amount)+"** as paid to **"+to_name+"**?")
    st.caption("The balance changes only after "+to_name+" confirms the payment.")
    c1,c2=st.columns(2)
    if c1.button("Yes, I paid",type="primary"):
        ok,msg=mark_as_paid(group_id,uid,to_user,amount)
        set_flash(ok,msg)
        st.rerun()
    if c2.button("Cancel"):
        st.rerun()

@st.dialog("Confirm payment received")
def received_dialog(group_id,from_user,from_name,amount):
    st.write("Confirm that you received **"+money(amount)+"** from **"+from_name+"**?")
    c1,c2=st.columns(2)
    if c1.button("Yes, I received it",type="primary"):
        ok,msg=mark_as_received(group_id,uid,from_user,amount)
        set_flash(ok,msg)
        st.rerun()
    if c2.button("Cancel"):
        st.rerun()

@st.dialog("Confirm receipt")
def confirm_dialog(settlement):
    st.write("Confirm that you received **"+money(settlement["amount"])+"** from **"+settlement["from_name"]+"**?")
    c1,c2=st.columns(2)
    if c1.button("Yes, confirm",type="primary"):
        ok,msg=confirm_settlement(settlement["id"],uid)
        set_flash(ok,msg)
        st.rerun()
    if c2.button("Cancel"):
        st.rerun()

st.title("Settlements")
show_flash()

group_id=pick_group(uid,"settlement_group")
names=get_names(group_id)
pending=get_group_settlements(group_id,uid,"pending")
pending_pairs=[(p["from_user"],p["to_user"]) for p in pending]

suggest_tab,pending_tab,history_tab=st.tabs(["Suggested payments","Pending","History"])

with suggest_tab:
    suggestions=get_suggestions(group_id,uid)
    if not suggestions:
        st.success("Everyone in this group is settled up.")
    st.caption("Suggested payments use the fewest transactions. Only completed settlements reduce the balances.")
    for i,s in enumerate(suggestions):
        from_name=names.get(s["from_user"],"Former member")
        to_name=names.get(s["to_user"],"Former member")
        with st.container(border=True):
            c1,c2=st.columns([3,1])
            c1.write("**"+from_name+"** pays **"+to_name+"** "+money(s["amount"]))
            if (s["from_user"],s["to_user"]) in pending_pairs:
                c2.caption("Pending confirmation")
            elif s["from_user"]==uid:
                if c2.button("Mark as paid",key="paid_"+str(i)):
                    paid_dialog(group_id,s["to_user"],to_name,s["amount"])
            elif s["to_user"]==uid:
                if c2.button("Mark as received",key="received_"+str(i)):
                    received_dialog(group_id,s["from_user"],from_name,s["amount"])

with pending_tab:
    if not pending:
        st.info("No pending settlements.")
    for p in pending:
        with st.container(border=True):
            c1,c2,c3=st.columns([3,1,1])
            c1.write("**"+p["from_name"]+"** paid **"+p["to_name"]+"** "+money(p["amount"])+" (waiting for confirmation)")
            if p["to_user"]==uid:
                if c2.button("Confirm",key="confirm_"+str(p["id"])):
                    confirm_dialog(p)
            if uid in (p["from_user"],p["to_user"]):
                if c3.button("Cancel",key="cancel_"+str(p["id"])):
                    ok,msg=cancel_settlement(p["id"],uid)
                    set_flash(ok,msg)
                    st.rerun()

with history_tab:
    history=get_group_settlements(group_id,uid)
    if not history:
        st.info("No settlement history yet.")
    else:
        rows=[]
        for h in history:
            rows.append({"From":h["from_name"],"To":h["to_name"],"Amount":money(h["amount"]),"Status":h["status"].capitalize(),"Created":h["created_at"],"Settled":h["settled_at"]})
        st.dataframe(rows,hide_index=True)
