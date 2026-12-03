import streamlit as st
from auth import require_login
from groups import get_members
from expenses import get_balance_details
from debt_algorithm import simplify_debts
from reports import balance_chart
from ui import pick_group, money, show_flash

user=require_login()
uid=user["id"]

st.title("Balances")
show_flash()

group_id=pick_group(uid,"balances_group")
names={}
for m in get_members(group_id,uid):
    names[m["id"]]=m["name"]

details=get_balance_details(group_id)
mine=details.get(uid)
if mine:
    c1,c2,c3=st.columns(3)
    with c1.container(border=True):
        st.metric("You paid",money(mine["paid"]))
    with c2.container(border=True):
        st.metric("Your share",money(mine["owed"]))
    with c3.container(border=True):
        net=mine["net"]
        if net>0:
            st.metric("Net balance",money(net),"You get back")
        elif net<0:
            st.metric("Net balance",money(net),"You owe",delta_color="inverse")
        else:
            st.metric("Net balance",money(net),"Settled",delta_color="off")

rows=[]
balances={}
for member_id,d in details.items():
    balances[member_id]=d["net"]
    if d["net"]>0:
        status="Gets back"
    elif d["net"]<0:
        status="Owes"
    else:
        status="Settled"
    rows.append({"Member":names.get(member_id,"Former member"),"Paid":money(d["paid"]),"Owed":money(d["owed"]),
        "Settlements paid":money(d["sent"]),"Settlements received":money(d["received"]),"Net balance":money(d["net"]),"Status":status})
st.subheader("Member balances")
st.caption("Net balance = amount paid - amount owed + settlements paid - settlements received (completed settlements only)")
st.dataframe(rows,hide_index=True)

if balances:
    st.plotly_chart(balance_chart(names,balances))

st.subheader("Who owes whom")
payments=simplify_debts(balances)
if payments:
    for p in payments:
        st.write("**"+names.get(p["from_user"],"Former member")+"** pays **"+names.get(p["to_user"],"Former member")+"** "+money(p["amount"]))
else:
    st.success("Everyone in this group is settled up.")
