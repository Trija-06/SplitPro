import streamlit as st
from auth import require_login
from groups import get_user_groups
from expenses import CATEGORIES
from reports import get_expense_rows, get_member_spending, to_frame, monthly_bar, category_pie, trend_line, group_bar, paid_owed_chart, member_chart
from ui import money, show_flash

user=require_login()
uid=user["id"]

st.title("Reports")
show_flash()

groups=get_user_groups(uid)
if not groups:
    st.info("Join or create a group to see reports.")
    st.stop()

names={0:"All groups"}
for g in groups:
    names[g["id"]]=g["name"]

f1,f2=st.columns(2)
group_id=f1.selectbox("Group",list(names.keys()),format_func=lambda x:names[x])
category=f2.selectbox("Category",["All"]+CATEGORIES)
use_dates=st.checkbox("Filter by date range")
start=None
end=None
if use_dates:
    d1,d2=st.columns(2)
    start=d1.date_input("From",key="report_from")
    end=d2.date_input("To",key="report_to")

group_filter=group_id or None
category_filter=None if category=="All" else category
rows=get_expense_rows(uid,group_filter,category_filter,start,end)
df=to_frame(rows)

if df.empty:
    st.info("No expenses match these filters.")
    st.stop()

m1,m2,m3,m4=st.columns(4)
with m1.container(border=True):
    st.metric("Expenses",len(df))
with m2.container(border=True):
    st.metric("Total spending",money(df["amount"].sum()))
with m3.container(border=True):
    st.metric("You paid",money(df["my_paid"].sum()))
with m4.container(border=True):
    st.metric("Your share",money(df["my_share"].sum()))

overview_tab,paid_tab,group_tab,people_tab,history_tab=st.tabs(["Overview","Paid vs owed","Group-wise","Individual spending","Expense history"])

with overview_tab:
    c1,c2=st.columns(2)
    c1.plotly_chart(monthly_bar(df))
    c2.plotly_chart(category_pie(df))
    st.plotly_chart(trend_line(df))

with paid_tab:
    st.plotly_chart(paid_owed_chart(df))

with group_tab:
    st.plotly_chart(group_bar(df))
    table=df.groupby("group_name")["amount"].agg(["count","sum"]).reset_index()
    table.columns=["Group","Expenses","Total (₹)"]
    st.dataframe(table,hide_index=True)

with people_tab:
    people=get_member_spending(uid,group_filter,category_filter,start,end)
    if people.empty:
        st.info("No data.")
    else:
        st.plotly_chart(member_chart(people))
        st.dataframe(people,hide_index=True)

with history_tab:
    table=df[["expense_date","group_name","description","category","amount","paid_by_name","my_share"]].copy()
    table["expense_date"]=table["expense_date"].dt.strftime("%Y-%m-%d")
    table.columns=["Date","Group","Description","Category","Amount","Paid by","My share"]
    st.dataframe(table,hide_index=True)
    st.download_button("Download CSV",table.to_csv(index=False),file_name="expense_report.csv",mime="text/csv")
