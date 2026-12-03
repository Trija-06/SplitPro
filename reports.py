import pandas as pd
import plotly.express as px
from database import fetch_all
from groups import get_user_groups
from expenses import calculate_group_balances

COLOR="#4F46E5"

def filter_sql(group_id=None,category=None,start=None,end=None):
    sql=""
    params=[]
    if group_id:
        sql+=" AND e.group_id=%s"
        params.append(group_id)
    if category:
        sql+=" AND e.category=%s"
        params.append(category)
    if start:
        sql+=" AND e.expense_date>=%s"
        params.append(start)
    if end:
        sql+=" AND e.expense_date<=%s"
        params.append(end)
    return sql,params

def get_expense_rows(user_id,group_id=None,category=None,start=None,end=None):
    extra,params=filter_sql(group_id,category,start,end)
    sql="""SELECT e.id,g.name AS group_name,e.description,e.category,e.amount,u.name AS paid_by_name,e.expense_date,
        COALESCE(s.owed_amount,0) AS my_share,
        CASE WHEN e.paid_by=%s THEN e.amount ELSE 0 END AS my_paid
        FROM expenses e
        JOIN `groups` g ON g.id=e.group_id
        JOIN users u ON u.id=e.paid_by
        JOIN group_members gm ON gm.group_id=e.group_id AND gm.user_id=%s
        LEFT JOIN expense_splits s ON s.expense_id=e.id AND s.user_id=%s
        WHERE 1=1"""+extra+" ORDER BY e.expense_date DESC,e.id DESC"
    return fetch_all(sql,tuple([user_id,user_id,user_id]+params))

def get_member_spending(user_id,group_id=None,category=None,start=None,end=None):
    extra,params=filter_sql(group_id,category,start,end)
    member_filter=" AND e.group_id IN (SELECT group_id FROM group_members WHERE user_id=%s)"
    paid=fetch_all("SELECT u.id,u.name,SUM(e.amount) AS paid FROM expenses e JOIN users u ON u.id=e.paid_by WHERE 1=1"+member_filter+extra+" GROUP BY u.id,u.name",tuple([user_id]+params))
    owed=fetch_all("""SELECT u.id,u.name,SUM(s.owed_amount) AS owed FROM expense_splits s
        JOIN expenses e ON e.id=s.expense_id JOIN users u ON u.id=s.user_id WHERE 1=1"""+member_filter+extra+" GROUP BY u.id,u.name",tuple([user_id]+params))
    people={}
    for r in paid:
        people[r["id"]]={"Member":r["name"],"Paid":float(r["paid"]),"Owed":0.0}
    for r in owed:
        if r["id"] not in people:
            people[r["id"]]={"Member":r["name"],"Paid":0.0,"Owed":0.0}
        people[r["id"]]["Owed"]=float(r["owed"])
    return pd.DataFrame(list(people.values()))

def get_summary(user_id):
    groups=get_user_groups(user_id)
    total_paid=fetch_all("SELECT COALESCE(SUM(e.amount),0) AS total FROM expenses e WHERE e.paid_by=%s AND e.group_id IN (SELECT group_id FROM group_members WHERE user_id=%s)",(user_id,user_id))[0]["total"]
    you_owe=0
    owed_to_you=0
    for g in groups:
        balance=calculate_group_balances(g["id"]).get(user_id,0)
        if balance<0:
            you_owe+=-balance
        elif balance>0:
            owed_to_you+=balance
    return {"groups":len(groups),"paid":total_paid,"you_owe":you_owe,"owed_to_you":owed_to_you}

def to_frame(rows):
    df=pd.DataFrame(rows)
    if df.empty:
        return df
    for col in ["amount","my_share","my_paid"]:
        df[col]=df[col].astype(float)
    df["expense_date"]=pd.to_datetime(df["expense_date"])
    df["month"]=df["expense_date"].dt.strftime("%Y-%m")
    return df

def monthly_bar(df):
    data=df.groupby("month")["amount"].sum().reset_index().sort_values("month")
    fig=px.bar(data,x="month",y="amount",title="Monthly expenses",labels={"month":"Month","amount":"Total (₹)"},color_discrete_sequence=[COLOR])
    return fig

def category_pie(df):
    data=df.groupby("category")["amount"].sum().reset_index()
    return px.pie(data,names="category",values="amount",title="Expenses by category")

def trend_line(df):
    data=df.groupby("month")["my_share"].sum().reset_index().sort_values("month")
    fig=px.line(data,x="month",y="my_share",markers=True,title="My monthly spending",labels={"month":"Month","my_share":"My share (₹)"},color_discrete_sequence=[COLOR])
    return fig

def group_bar(df):
    data=df.groupby("group_name")["amount"].sum().reset_index()
    return px.bar(data,x="group_name",y="amount",title="Group-wise spending",labels={"group_name":"Group","amount":"Total (₹)"},color_discrete_sequence=[COLOR])

def paid_owed_chart(df):
    data=df.groupby("group_name")[["my_paid","my_share"]].sum().reset_index()
    data=data.rename(columns={"my_paid":"Paid by me","my_share":"My share (owed)"})
    data=data.melt(id_vars="group_name",var_name="Type",value_name="Amount")
    return px.bar(data,x="group_name",y="Amount",color="Type",barmode="group",title="Amount paid vs amount owed",labels={"group_name":"Group","Amount":"Amount (₹)"},color_discrete_sequence=[COLOR,"#16A34A"])

def member_chart(df):
    data=df.melt(id_vars="Member",var_name="Type",value_name="Amount")
    return px.bar(data,x="Member",y="Amount",color="Type",barmode="group",title="Individual spending",labels={"Amount":"Amount (₹)"},color_discrete_sequence=[COLOR,"#DC2626"])

def balance_chart(names,balances):
    data=pd.DataFrame({"Member":[names.get(u,str(u)) for u in balances],"Net balance":[float(b) for b in balances.values()]})
    data["Status"]=data["Net balance"].apply(lambda x:"Gets back" if x>0 else ("Owes" if x<0 else "Settled"))
    return px.bar(data,x="Member",y="Net balance",color="Status",title="Net balances",color_discrete_map={"Gets back":"#16A34A","Owes":"#DC2626","Settled":"#6B7280"})
