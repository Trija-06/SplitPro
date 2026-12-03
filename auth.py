import re
import streamlit as st
from mysql.connector import Error, IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from database import fetch_one, execute

def valid_email(email):
    return re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$",email) is not None

def register_user(name,email,password,confirm):
    name=name.strip()
    email=email.strip().lower()
    if not name:
        return False,"Name is required"
    if not valid_email(email):
        return False,"Enter a valid email address"
    if len(password)<6:
        return False,"Password must be at least 6 characters"
    if password!=confirm:
        return False,"Passwords do not match"
    if fetch_one("SELECT id FROM users WHERE email=%s",(email,)):
        return False,"This email is already registered"
    try:
        execute("INSERT INTO users (name,email,password_hash) VALUES (%s,%s,%s)",(name,email,generate_password_hash(password)))
    except IntegrityError:
        return False,"This email is already registered"
    except Error:
        return False,"Could not create the account, please try again"
    return True,"Account created. You can log in now."

def login_user(email,password):
    user=fetch_one("SELECT id,name,email,password_hash FROM users WHERE email=%s",(email.strip().lower(),))
    if user and check_password_hash(user["password_hash"],password):
        return {"id":user["id"],"name":user["name"],"email":user["email"]}
    return None

def update_name(user_id,name):
    name=name.strip()
    if not name:
        return False,"Name cannot be empty"
    execute("UPDATE users SET name=%s WHERE id=%s",(name,user_id))
    return True,"Name updated"

def change_password(user_id,old_password,new_password,confirm):
    user=fetch_one("SELECT password_hash FROM users WHERE id=%s",(user_id,))
    if not user or not check_password_hash(user["password_hash"],old_password):
        return False,"Current password is wrong"
    if len(new_password)<6:
        return False,"New password must be at least 6 characters"
    if new_password!=confirm:
        return False,"Passwords do not match"
    execute("UPDATE users SET password_hash=%s WHERE id=%s",(generate_password_hash(new_password),user_id))
    return True,"Password changed"

def is_logged_in():
    return "user" in st.session_state

def require_login():
    if "user" not in st.session_state:
        st.warning("Please log in to continue.")
        st.stop()
    user=fetch_one("SELECT id,name,email,created_at FROM users WHERE id=%s",(st.session_state["user"]["id"],))
    if not user:
        st.session_state.clear()
        st.error("Account not found. Please log in again.")
        st.stop()
    return user

def logout():
    st.session_state.clear()
    st.rerun()

def show_auth_page():
    st.title("SplitWise Pro")
    st.caption("Split group expenses and settle debts with the fewest payments")
    login_tab,register_tab=st.tabs(["Login","Register"])

    with login_tab:
        with st.form("login_form"):
            email=st.text_input("Email")
            password=st.text_input("Password",type="password")
            submitted=st.form_submit_button("Login",type="primary")
        if submitted:
            user=login_user(email,password)
            if user:
                st.session_state["user"]=user
                st.rerun()
            else:
                st.error("Wrong email or password")

    with register_tab:
        with st.form("register_form"):
            name=st.text_input("Full name")
            email=st.text_input("Email",key="register_email")
            password=st.text_input("Password",type="password",key="register_password")
            confirm=st.text_input("Confirm password",type="password")
            submitted=st.form_submit_button("Create account",type="primary")
        if submitted:
            ok,msg=register_user(name,email,password,confirm)
            if ok:
                st.success(msg)
            else:
                st.error(msg)
