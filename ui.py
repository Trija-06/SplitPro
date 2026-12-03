from datetime import date
from decimal import Decimal
import streamlit as st
from groups import get_user_groups
from expenses import CATEGORIES, METHODS

def money(x):
    return "₹{:,.2f}".format(float(x))

def to_decimal(x):
    return Decimal(str(round(x,2)))

def set_flash(ok,msg):
    st.session_state["flash"]=(ok,msg)

def show_flash():
    flash=st.session_state.pop("flash",None)
    if flash:
        if flash[0]:
            st.success(flash[1])
        else:
            st.error(flash[1])

def pick_group(user_id,key):
    groups=get_user_groups(user_id)
    if not groups:
        st.info("You are not in any group yet. Create one on the My Groups page.")
        st.stop()
    names={}
    for g in groups:
        names[g["id"]]=g["name"]+" ("+g["category"]+")"
    return st.selectbox("Group",list(names.keys()),format_func=lambda x:names[x],key=key)

def expense_form(members,key,expense=None,splits=None,button_text="Save expense"):
    names={}
    for m in members:
        names[m["id"]]=m["name"]
    ids=list(names.keys())
    old=expense or {}

    description=st.text_input("Description",value=old.get("description",""),key=key+"_desc")
    c1,c2=st.columns(2)
    amount=c1.number_input("Amount (₹)",min_value=0.0,max_value=10000000.0,value=float(old.get("amount",0)),step=1.0,format="%.2f",key=key+"_amount")
    category=c2.selectbox("Category",CATEGORIES,index=CATEGORIES.index(old["category"]) if old else 0,key=key+"_category")
    c3,c4=st.columns(2)
    paid_index=ids.index(old["paid_by"]) if old.get("paid_by") in ids else 0
    paid_by=c3.selectbox("Paid by",ids,index=paid_index,format_func=lambda x:names[x],key=key+"_paid_by")
    expense_date=c4.date_input("Date",value=old.get("expense_date",date.today()),key=key+"_date")
    method=st.selectbox("Split method",METHODS,index=METHODS.index(old["split_method"]) if old else 0,key=key+"_method")
    default_users=[s["user_id"] for s in splits] if splits else ids
    involved=st.multiselect("Members involved",ids,default=default_users,format_func=lambda x:names[x],key=key+"_involved")

    old_owed={}
    for s in splits or []:
        old_owed[s["user_id"]]=s["owed_amount"]

    values={}
    if method=="Equal":
        if involved and amount>0:
            st.caption("Each person pays about "+money(amount/len(involved)))
    else:
        total=0.0
        for uid in involved:
            default=0.0
            if uid in old_owed and old.get("split_method")==method:
                if method=="Unequal":
                    default=float(old_owed[uid])
                else:
                    default=round(float(old_owed[uid])/float(old["amount"])*100,2)
            label=names[uid]+(" owes (₹)" if method=="Unequal" else " share (%)")
            value=st.number_input(label,min_value=0.0,max_value=10000000.0,value=default,step=1.0,format="%.2f",key=key+"_"+method+"_"+str(uid))
            values[uid]=to_decimal(value)
            total+=value
        if method=="Unequal":
            st.caption("Total entered: "+money(total)+" of "+money(amount))
        else:
            st.caption("Total entered: "+str(round(total,2))+"% of 100%")

    if st.button(button_text,type="primary",key=key+"_save"):
        return {"description":description,"amount":to_decimal(amount),"category":category,"paid_by":paid_by,
                "expense_date":expense_date,"method":method,"user_ids":involved,"values":values}
    return None
