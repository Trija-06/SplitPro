import streamlit as st
from auth import require_login
from groups import get_user_groups
from reports import get_summary, get_expense_rows, to_frame, monthly_bar, category_pie, trend_line
from settlements import get_recent_settlements
from ui import money, show_flash

user=require_login()
uid=user["id"]

st.title("Dashboard")
st.caption("Welcome back, "+user["name"])
show_flash()

summary=get_summary(uid)
cols=st.columns(4)
with cols[0].container(border=True):
    st.metric("Total groups",summary["groups"])
with cols[1].container(border=True):
    st.metric("Total paid by you",money(summary["paid"]))
with cols[2].container(border=True):
    st.metric("You owe",money(summary["you_owe"]))
with cols[3].container(border=True):
    st.metric("Others owe you",money(summary["owed_to_you"]))

st.subheader("Quick actions")
a,b,c=st.columns(3)
if a.button("Create a group"):
    st.switch_page("pages/my_groups.py")
if b.button("Add an expense"):
    st.switch_page("pages/add_expense.py")
if c.button("Settle up"):
    st.switch_page("pages/settlements.py")

rows=get_expense_rows(uid)
df=to_frame(rows)

st.subheader("Overall spending summary")
s1,s2,s3=st.columns(3)
if df.empty:
    s1.metric("Expenses in your groups",0)
    s2.metric("Total group spending",money(0))
    s3.metric("Your total share",money(0))
else:
    s1.metric("Expenses in your groups",len(df))
    s2.metric("Total group spending",money(df["amount"].sum()))
    s3.metric("Your total share",money(df["my_share"].sum()))

left,right=st.columns(2)
with left:
    st.subheader("Recent expenses")
    if rows:
        recent=[]
        for r in rows[:5]:
            recent.append({"Date":r["expense_date"],"Group":r["group_name"],"Description":r["description"],"Amount":money(r["amount"]),"Paid by":r["paid_by_name"]})
        st.dataframe(recent,hide_index=True)
    else:
        st.info("No expenses yet.")
with right:
    st.subheader("Recent settlements")
    settlements=get_recent_settlements(uid,5)
    if settlements:
        recent=[]
        for s in settlements:
            recent.append({"Group":s["group_name"],"From":s["from_name"],"To":s["to_name"],"Amount":money(s["amount"]),"Status":s["status"].capitalize()})
        st.dataframe(recent,hide_index=True)
    else:
        st.info("No settlements yet.")

st.subheader("My groups")
groups=get_user_groups(uid)
if groups:
    table=[]
    for g in groups:
        table.append({"Group":g["name"],"Category":g["category"],"Members":g["members"],"Your role":g["role"].capitalize()})
    st.dataframe(table,hide_index=True)
else:
    st.info("You are not in any group yet.")

if not df.empty:
    st.subheader("Spending charts")
    c1,c2=st.columns(2)
    c1.plotly_chart(monthly_bar(df))
    c2.plotly_chart(category_pie(df))
    st.plotly_chart(trend_line(df))
