from mysql.connector import Error, IntegrityError
from database import fetch_all, fetch_one, execute, transaction

CATEGORIES=["Trip","Roommates","College","Food","Other"]

def create_group(user_id,name,description,category):
    name=name.strip()
    if not name:
        return None,"Group name is required"
    if category not in CATEGORIES:
        return None,"Invalid group category"
    try:
        with transaction() as cur:
            cur.execute("INSERT INTO `groups` (name,description,category,created_by) VALUES (%s,%s,%s,%s)",(name,description.strip(),category,user_id))
            group_id=cur.lastrowid
            cur.execute("INSERT INTO group_members (group_id,user_id,role) VALUES (%s,%s,'admin')",(group_id,user_id))
    except Error:
        return None,"Could not create the group"
    return group_id,"Group created"

def get_role(group_id,user_id):
    row=fetch_one("SELECT role FROM group_members WHERE group_id=%s AND user_id=%s",(group_id,user_id))
    if row:
        return row["role"]
    return None

def is_member(group_id,user_id):
    return get_role(group_id,user_id) is not None

def is_admin(group_id,user_id):
    return get_role(group_id,user_id)=="admin"

def get_user_groups(user_id):
    return fetch_all("""SELECT g.id,g.name,g.description,g.category,g.created_at,gm.role,
        (SELECT COUNT(*) FROM group_members WHERE group_id=g.id) AS members
        FROM group_members gm JOIN `groups` g ON g.id=gm.group_id
        WHERE gm.user_id=%s ORDER BY g.created_at DESC,g.id DESC""",(user_id,))

def get_group(group_id,user_id):
    if not is_member(group_id,user_id):
        return None
    return fetch_one("SELECT id,name,description,category,created_by,created_at FROM `groups` WHERE id=%s",(group_id,))

def get_members(group_id,user_id):
    if not is_member(group_id,user_id):
        return []
    return fetch_all("""SELECT u.id,u.name,u.email,gm.role,gm.joined_at
        FROM group_members gm JOIN users u ON u.id=gm.user_id
        WHERE gm.group_id=%s ORDER BY gm.role,u.name""",(group_id,))

def add_member(group_id,admin_id,email):
    if not is_admin(group_id,admin_id):
        return False,"Only the group admin can add members"
    user=fetch_one("SELECT id,name FROM users WHERE email=%s",(email.strip().lower(),))
    if not user:
        return False,"No registered user found with this email"
    if is_member(group_id,user["id"]):
        return False,"This user is already in the group"
    try:
        execute("INSERT INTO group_members (group_id,user_id,role) VALUES (%s,%s,'member')",(group_id,user["id"]))
    except IntegrityError:
        return False,"This user is already in the group"
    except Error:
        return False,"Could not add the member"
    return True,user["name"]+" added to the group"

def remove_member(group_id,admin_id,member_id):
    if not is_admin(group_id,admin_id):
        return False,"Only the group admin can remove members"
    role=get_role(group_id,member_id)
    if role is None:
        return False,"This user is not in the group"
    if role=="admin":
        return False,"The group admin cannot be removed"
    row=fetch_one("""SELECT
        (SELECT COUNT(*) FROM expenses WHERE group_id=%s AND paid_by=%s)
        +(SELECT COUNT(*) FROM expense_splits s JOIN expenses e ON e.id=s.expense_id WHERE e.group_id=%s AND s.user_id=%s)
        +(SELECT COUNT(*) FROM settlements WHERE group_id=%s AND (from_user=%s OR to_user=%s)) AS n""",
        (group_id,member_id,group_id,member_id,group_id,member_id,member_id))
    if row["n"]>0:
        return False,"This member has expenses or settlements in the group, so they cannot be removed without breaking the records"
    try:
        execute("DELETE FROM group_members WHERE group_id=%s AND user_id=%s",(group_id,member_id))
    except Error:
        return False,"Could not remove the member"
    return True,"Member removed"
