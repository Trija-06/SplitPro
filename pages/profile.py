import streamlit as st
from auth import require_login, update_name, change_password
from ui import show_flash, set_flash

user=require_login()

st.title("Profile")
show_flash()

with st.container(border=True):
    st.write("**Name:** "+user["name"])
    st.write("**Email:** "+user["email"])
    st.write("**Member since:** "+str(user["created_at"])[:10])

with st.form("name_form"):
    name=st.text_input("Full name",value=user["name"])
    saved=st.form_submit_button("Update name")
if saved:
    ok,msg=update_name(user["id"],name)
    if ok:
        st.session_state["user"]["name"]=name.strip()
    set_flash(ok,msg)
    st.rerun()

with st.form("password_form",clear_on_submit=True):
    old=st.text_input("Current password",type="password")
    new=st.text_input("New password",type="password")
    confirm=st.text_input("Confirm new password",type="password")
    changed=st.form_submit_button("Change password")
if changed:
    ok,msg=change_password(user["id"],old,new,confirm)
    set_flash(ok,msg)
    st.rerun()
