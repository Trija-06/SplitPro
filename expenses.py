from datetime import date
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from mysql.connector import Error
from database import fetch_all, fetch_one, transaction
from groups import is_admin, is_member

CATEGORIES=["Food","Travel","Accommodation","Shopping","Entertainment","Other"]
METHODS=["Equal","Unequal","Percentage"]
CENT=Decimal("0.01")
MAX_AMOUNT=Decimal("10000000")

def equal_split(amount,user_ids):
    n=len(user_ids)
    base=(amount/n).quantize(CENT,rounding=ROUND_DOWN)
    splits={}
    for uid in user_ids:
        splits[uid]=base
    left=amount-base*n
    i=0
    while left>0:
        splits[user_ids[i]]+=CENT
        left-=CENT
        i+=1
    return splits

def build_splits(amount,method,user_ids,values,member_ids):
    if amount<=0 or amount>MAX_AMOUNT:
        return None,"Amount must be greater than zero"
    if amount!=amount.quantize(CENT):
        return None,"Amount can have only 2 decimal places"
    if not user_ids:
        return None,"Select at least one member for the split"
    if len(set(user_ids))!=len(user_ids):
        return None,"A member is selected twice"
    for uid in user_ids:
        if uid not in member_ids:
            return None,"Only group members can be part of a split"

    if method=="Equal":
        return equal_split(amount,user_ids),None

    if method=="Unequal":
        splits={}
        for uid in user_ids:
            value=values.get(uid,Decimal("0"))
            if value<0 or value!=value.quantize(CENT):
                return None,"Each amount must be positive with at most 2 decimal places"
            splits[uid]=value
        total=sum(splits.values(),Decimal("0"))
        if total!=amount:
            return None,"Amounts add up to "+str(total)+" but the expense is "+str(amount)
        return splits,None

    if method=="Percentage":
        percents={}
        for uid in user_ids:
            value=values.get(uid,Decimal("0"))
            if value<0 or value!=value.quantize(CENT):
                return None,"Each percentage must be positive with at most 2 decimal places"
            percents[uid]=value
        total=sum(percents.values(),Decimal("0"))
        if total!=100:
            return None,"Percentages add up to "+str(total)+" but must be 100"
        splits={}
        for uid in user_ids:
            splits[uid]=(amount*percents[uid]/100).quantize(CENT,rounding=ROUND_HALF_UP)
        diff=amount-sum(splits.values(),Decimal("0"))
        biggest=max(splits,key=lambda u:splits[u])
        splits[biggest]+=diff
        return splits,None

    return None,"Invalid split method"

def get_member_ids(group_id,cur=None):
    rows=fetch_all("SELECT user_id FROM group_members WHERE group_id=%s",(group_id,),cur)
    return [r["user_id"] for r in rows]

def check_expense_input(description,category,method):
    if not description.strip():
        return "Description is required"
    if category not in CATEGORIES:
        return "Invalid category"
    if method not in METHODS:
        return "Invalid split method"
    return None

def add_expense(group_id,user_id,description,amount,category,paid_by,expense_date,method,user_ids,values):
    error=check_expense_input(description,category,method)
    if error:
        return False,error
    member_ids=get_member_ids(group_id)
    if user_id not in member_ids:
        return False,"You are not a member of this group"
    if paid_by not in member_ids:
        return False,"The payer must be a group member"
    splits,error=build_splits(amount,method,user_ids,values,member_ids)
    if error:
        return False,error
    try:
        with transaction() as cur:
            cur.execute("""INSERT INTO expenses (group_id,description,amount,category,paid_by,expense_date,split_method)
                VALUES (%s,%s,%s,%s,%s,%s,%s)""",(group_id,description.strip(),amount,category,paid_by,expense_date,method))
            expense_id=cur.lastrowid
            for uid,owed in splits.items():
                cur.execute("INSERT INTO expense_splits (expense_id,user_id,owed_amount) VALUES (%s,%s,%s)",(expense_id,uid,owed))
    except Error:
        return False,"Could not save the expense, nothing was changed"
    return True,"Expense added"

def can_modify(expense,user_id):
    return expense["paid_by"]==user_id or is_admin(expense["group_id"],user_id)

def update_expense(expense_id,user_id,description,amount,category,paid_by,expense_date,method,user_ids,values):
    expense=fetch_one("SELECT id,group_id,paid_by FROM expenses WHERE id=%s",(expense_id,))
    if not expense or not is_member(expense["group_id"],user_id):
        return False,"Expense not found"
    if not can_modify(expense,user_id):
        return False,"Only the payer or the group admin can edit this expense"
    error=check_expense_input(description,category,method)
    if error:
        return False,error
    member_ids=get_member_ids(expense["group_id"])
    if paid_by not in member_ids:
        return False,"The payer must be a group member"
    splits,error=build_splits(amount,method,user_ids,values,member_ids)
    if error:
        return False,error
    try:
        with transaction() as cur:
            cur.execute("""UPDATE expenses SET description=%s,amount=%s,category=%s,paid_by=%s,expense_date=%s,split_method=%s
                WHERE id=%s""",(description.strip(),amount,category,paid_by,expense_date,method,expense_id))
            cur.execute("DELETE FROM expense_splits WHERE expense_id=%s",(expense_id,))
            for uid,owed in splits.items():
                cur.execute("INSERT INTO expense_splits (expense_id,user_id,owed_amount) VALUES (%s,%s,%s)",(expense_id,uid,owed))
    except Error:
        return False,"Could not update the expense, nothing was changed"
    return True,"Expense updated"

def delete_expense(expense_id,user_id):
    expense=fetch_one("SELECT id,group_id,paid_by FROM expenses WHERE id=%s",(expense_id,))
    if not expense or not is_member(expense["group_id"],user_id):
        return False,"Expense not found"
    if not can_modify(expense,user_id):
        return False,"Only the payer or the group admin can delete this expense"
    try:
        with transaction() as cur:
            cur.execute("DELETE FROM expense_splits WHERE expense_id=%s",(expense_id,))
            cur.execute("DELETE FROM expenses WHERE id=%s",(expense_id,))
    except Error:
        return False,"Could not delete the expense, nothing was changed"
    return True,"Expense deleted"

def get_group_expenses(group_id,user_id,category=None,start=None,end=None):
    if not is_member(group_id,user_id):
        return []
    sql="""SELECT e.id,e.description,e.amount,e.category,e.paid_by,u.name AS paid_by_name,e.expense_date,e.split_method
        FROM expenses e JOIN users u ON u.id=e.paid_by WHERE e.group_id=%s"""
    params=[group_id]
    if category:
        sql+=" AND e.category=%s"
        params.append(category)
    if start:
        sql+=" AND e.expense_date>=%s"
        params.append(start)
    if end:
        sql+=" AND e.expense_date<=%s"
        params.append(end)
    sql+=" ORDER BY e.expense_date DESC,e.id DESC"
    return fetch_all(sql,tuple(params))

def get_expense_details(expense_id,user_id):
    expense=fetch_one("""SELECT e.id,e.group_id,e.description,e.amount,e.category,e.paid_by,u.name AS paid_by_name,
        e.expense_date,e.split_method FROM expenses e JOIN users u ON u.id=e.paid_by WHERE e.id=%s""",(expense_id,))
    if not expense or not is_member(expense["group_id"],user_id):
        return None,[]
    splits=fetch_all("""SELECT s.user_id,u.name,s.owed_amount FROM expense_splits s JOIN users u ON u.id=s.user_id
        WHERE s.expense_id=%s ORDER BY u.name""",(expense_id,))
    return expense,splits

def get_balance_details(group_id,cur=None):
    people={}
    def person(uid):
        if uid not in people:
            people[uid]={"paid":Decimal("0"),"owed":Decimal("0"),"sent":Decimal("0"),"received":Decimal("0")}
        return people[uid]

    for row in fetch_all("SELECT user_id FROM group_members WHERE group_id=%s",(group_id,),cur):
        person(row["user_id"])
    for row in fetch_all("SELECT paid_by AS user_id,SUM(amount) AS total FROM expenses WHERE group_id=%s GROUP BY paid_by",(group_id,),cur):
        person(row["user_id"])["paid"]=row["total"]
    for row in fetch_all("""SELECT s.user_id,SUM(s.owed_amount) AS total FROM expense_splits s
        JOIN expenses e ON e.id=s.expense_id WHERE e.group_id=%s GROUP BY s.user_id""",(group_id,),cur):
        person(row["user_id"])["owed"]=row["total"]
    for row in fetch_all("SELECT from_user AS user_id,SUM(amount) AS total FROM settlements WHERE group_id=%s AND status='completed' GROUP BY from_user",(group_id,),cur):
        person(row["user_id"])["sent"]=row["total"]
    for row in fetch_all("SELECT to_user AS user_id,SUM(amount) AS total FROM settlements WHERE group_id=%s AND status='completed' GROUP BY to_user",(group_id,),cur):
        person(row["user_id"])["received"]=row["total"]

    for uid in people:
        p=people[uid]
        p["net"]=p["paid"]-p["owed"]+p["sent"]-p["received"]
    return people

def calculate_group_balances(group_id,cur=None):
    details=get_balance_details(group_id,cur)
    balances={}
    for uid in details:
        balances[uid]=details[uid]["net"]
    return balances
