import streamlit as st

st.set_page_config(page_title="SplitWise Pro",page_icon="💸",layout="wide")

from database import check_connection
from auth import is_logged_in, show_auth_page, logout

ok,error=check_connection()
if not ok:
    st.error("Could not connect to MySQL. Check your .env file and make sure MySQL is running and database.sql was imported.")
    st.caption(error)
    st.stop()

if not is_logged_in():
    show_auth_page()
    st.stop()

pages=[
    st.Page("pages/dashboard.py",title="Dashboard",icon="📊",default=True),
    st.Page("pages/my_groups.py",title="My Groups",icon="👥"),
    st.Page("pages/add_expense.py",title="Add Expense",icon="➕"),
    st.Page("pages/expense_history.py",title="Expense History",icon="🧾"),
    st.Page("pages/balances.py",title="Balances",icon="⚖️"),
    st.Page("pages/settlements.py",title="Settlements",icon="🤝"),
    st.Page("pages/reports.py",title="Reports",icon="📈"),
    st.Page("pages/profile.py",title="Profile",icon="🙍"),
]
nav=st.navigation(pages)

with st.sidebar:
    st.write("Logged in as **"+st.session_state["user"]["name"]+"**")
    if st.button("Logout"):
        logout()

nav.run()
