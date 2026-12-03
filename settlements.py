from decimal import Decimal
from mysql.connector import Error
from database import fetch_all, fetch_one, transaction
from groups import is_member
from expenses import calculate_group_balances
from debt_algorithm import simplify_debts

def get_names(group_id):
    rows=fetch_all("SELECT u.id,u.name FROM group_members gm JOIN users u ON u.id=gm.user_id WHERE gm.group_id=%s",(group_id,))
    names={}
    for r in rows:
        names[r["id"]]=r["name"]
    return names

def get_suggestions(group_id,user_id,cur=None):
    if not is_member(group_id,user_id):
        return []
    balances=calculate_group_balances(group_id,cur)
    return simplify_debts(balances)

def get_group_settlements(group_id,user_id,status=None):
    if not is_member(group_id,user_id):
        return []
    sql="""SELECT s.id,s.from_user,s.to_user,f.name AS from_name,t.name AS to_name,s.amount,s.status,s.created_at,s.settled_at
        FROM settlements s JOIN users f ON f.id=s.from_user JOIN users t ON t.id=s.to_user WHERE s.group_id=%s"""
    params=[group_id]
    if status:
        sql+=" AND s.status=%s"
        params.append(status)
    sql+=" ORDER BY s.created_at DESC,s.id DESC"
    return fetch_all(sql,tuple(params))

def get_recent_settlements(user_id,limit=5):
    return fetch_all("""SELECT s.id,g.name AS group_name,f.name AS from_name,t.name AS to_name,s.amount,s.status,s.created_at
        FROM settlements s JOIN `groups` g ON g.id=s.group_id JOIN users f ON f.id=s.from_user JOIN users t ON t.id=s.to_user
        WHERE s.group_id IN (SELECT group_id FROM group_members WHERE user_id=%s)
        ORDER BY s.created_at DESC,s.id DESC LIMIT %s""",(user_id,limit))

def check_payment(group_id,from_user,to_user,amount,cur):
    if from_user==to_user:
        return "You cannot pay yourself"
    if amount<=0:
        return "Amount must be greater than zero"
    suggestions=get_suggestions(group_id,from_user,cur)
    ok=False
    for s in suggestions:
        if s["from_user"]==from_user and s["to_user"]==to_user and amount<=s["amount"]:
            ok=True
    if not ok:
        return "This payment is not part of the current suggested settlements"
    pending=fetch_one("SELECT id FROM settlements WHERE group_id=%s AND from_user=%s AND to_user=%s AND status='pending'",(group_id,from_user,to_user),cur)
    if pending:
        return "A pending payment already exists for these two members"
    return None

def lock_group(cur,group_id):
    cur.execute("SELECT id FROM `groups` WHERE id=%s FOR UPDATE",(group_id,))
    cur.fetchall()

def mark_as_paid(group_id,user_id,to_user,amount):
    amount=Decimal(amount)
    if not is_member(group_id,user_id) or not is_member(group_id,to_user):
        return False,"Both users must be members of the group"
    try:
        with transaction() as cur:
            lock_group(cur,group_id)
            error=check_payment(group_id,user_id,to_user,amount,cur)
            if error:
                return False,error
            cur.execute("INSERT INTO settlements (group_id,from_user,to_user,amount,status) VALUES (%s,%s,%s,%s,'pending')",(group_id,user_id,to_user,amount))
    except Error:
        return False,"Could not save the payment"
    return True,"Payment marked as paid. It will count once the receiver confirms it."

def mark_as_received(group_id,user_id,from_user,amount):
    amount=Decimal(amount)
    if not is_member(group_id,user_id) or not is_member(group_id,from_user):
        return False,"Both users must be members of the group"
    try:
        with transaction() as cur:
            lock_group(cur,group_id)
            error=check_payment(group_id,from_user,user_id,amount,cur)
            if error:
                return False,error
            cur.execute("""INSERT INTO settlements (group_id,from_user,to_user,amount,status,settled_at)
                VALUES (%s,%s,%s,%s,'completed',NOW())""",(group_id,from_user,user_id,amount))
    except Error:
        return False,"Could not save the payment"
    return True,"Payment recorded as received"

def confirm_settlement(settlement_id,user_id):
    try:
        with transaction() as cur:
            row=fetch_one("SELECT id,group_id,from_user,to_user,amount,status FROM settlements WHERE id=%s",(settlement_id,),cur)
            if not row or not is_member(row["group_id"],user_id):
                return False,"Settlement not found"
            lock_group(cur,row["group_id"])
            row=fetch_one("SELECT id,group_id,from_user,to_user,amount,status FROM settlements WHERE id=%s FOR UPDATE",(settlement_id,),cur)
            if row["to_user"]!=user_id:
                return False,"Only the receiver can confirm this payment"
            if row["status"]!="pending":
                return False,"This payment is already "+row["status"]
            balances=calculate_group_balances(row["group_id"],cur)
            if balances.get(row["from_user"],Decimal("0"))>-row["amount"] or balances.get(row["to_user"],Decimal("0"))<row["amount"]:
                return False,"The amount is more than the current outstanding balance"
            cur.execute("UPDATE settlements SET status='completed',settled_at=NOW() WHERE id=%s AND status='pending'",(settlement_id,))
            if cur.rowcount!=1:
                return False,"This payment was already updated"
    except Error:
        return False,"Could not confirm the payment, nothing was changed"
    return True,"Payment confirmed and balances updated"

def cancel_settlement(settlement_id,user_id):
    try:
        with transaction() as cur:
            row=fetch_one("SELECT id,group_id,from_user,to_user,status FROM settlements WHERE id=%s FOR UPDATE",(settlement_id,),cur)
            if not row or user_id not in (row["from_user"],row["to_user"]):
                return False,"Settlement not found"
            if row["status"]!="pending":
                return False,"Only pending payments can be cancelled"
            cur.execute("UPDATE settlements SET status='cancelled' WHERE id=%s AND status='pending'",(settlement_id,))
    except Error:
        return False,"Could not cancel the payment"
    return True,"Pending payment cancelled"
