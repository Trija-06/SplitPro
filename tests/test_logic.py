import os
import sys
from decimal import Decimal as D

sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import expenses
from debt_algorithm import simplify_debts

def apply_payments(balances,payments):
    result=dict(balances)
    for p in payments:
        result[p["from_user"]]+=p["amount"]
        result[p["to_user"]]-=p["amount"]
    return result

def make_fake(members,expense_rows,split_rows,settlement_rows):
    def total_by(pairs):
        totals={}
        for user,amount in pairs:
            totals[user]=totals.get(user,D("0"))+D(amount)
        return [{"user_id":u,"total":t} for u,t in totals.items()]

    def fake_fetch_all(sql,params=(),cur=None):
        if "FROM group_members" in sql:
            return [{"user_id":m} for m in members]
        if "FROM expenses WHERE" in sql:
            return total_by(expense_rows)
        if "FROM expense_splits" in sql:
            return total_by(split_rows)
        done=[s for s in settlement_rows if s[3]=="completed"]
        if "GROUP BY from_user" in sql:
            return total_by([(s[0],s[2]) for s in done])
        if "GROUP BY to_user" in sql:
            return total_by([(s[1],s[2]) for s in done])
        raise Exception("unexpected sql "+sql)
    return fake_fetch_all

def balances_for(members,expense_rows,split_rows,settlement_rows):
    expenses.fetch_all=make_fake(members,expense_rows,split_rows,settlement_rows)
    return expenses.calculate_group_balances(1)

ARUN,PRIYA,RAHUL,MEERA=1,2,3,4

def test_one_debtor_one_creditor():
    result=simplify_debts({ARUN:D("1500"),PRIYA:D("0"),RAHUL:D("-1500")})
    assert result==[{"from_user":RAHUL,"to_user":ARUN,"amount":D("1500")}]

def test_example_from_brief_through_balance_function():
    paid=[(ARUN,"3000"),(PRIYA,"1500")]
    owed=[]
    for amount in [D("3000"),D("1500")]:
        for uid,share in expenses.equal_split(amount,[ARUN,PRIYA,RAHUL]).items():
            owed.append((uid,share))
    balances=balances_for([ARUN,PRIYA,RAHUL],paid,owed,[])
    assert balances=={ARUN:D("1500"),PRIYA:D("0"),RAHUL:D("-1500")}
    assert simplify_debts(balances)==[{"from_user":RAHUL,"to_user":ARUN,"amount":D("1500")}]

def test_multiple_debtors_and_creditors():
    balances={1:D("50"),2:D("30"),3:D("-45"),4:D("-35")}
    payments=simplify_debts(balances)
    assert len(payments)<=3
    assert all(v==0 for v in apply_payments(balances,payments).values())
    assert all(p["amount"]>0 for p in payments)

def test_zero_balance_member_gets_no_payment():
    payments=simplify_debts({1:D("20"),2:D("-20"),3:D("0")})
    assert len(payments)==1
    assert all(3 not in (p["from_user"],p["to_user"]) for p in payments)

def test_everyone_settled_gives_no_payments():
    assert simplify_debts({1:D("0"),2:D("0")})==[]

def test_multiple_expenses_same_group():
    members=[ARUN,PRIYA,RAHUL]
    paid=[(ARUN,"900"),(PRIYA,"300"),(RAHUL,"600")]
    owed=[]
    for amount in [D("900"),D("300"),D("600")]:
        for uid,share in expenses.equal_split(amount,members).items():
            owed.append((uid,share))
    balances=balances_for(members,paid,owed,[])
    assert balances=={ARUN:D("300"),PRIYA:D("-300"),RAHUL:D("0")}
    assert sum(balances.values())==0

def test_partially_completed_settlement():
    members=[ARUN,RAHUL]
    paid=[(ARUN,"2000")]
    owed=[(ARUN,"1000"),(RAHUL,"1000")]
    settlements=[(RAHUL,ARUN,"400","completed")]
    balances=balances_for(members,paid,owed,settlements)
    assert balances[RAHUL]==D("-600")
    assert balances[ARUN]==D("600")
    assert simplify_debts(balances)==[{"from_user":RAHUL,"to_user":ARUN,"amount":D("600")}]

def test_pending_settlement_is_not_counted():
    members=[ARUN,RAHUL]
    balances=balances_for(members,[(ARUN,"2000")],[(ARUN,"1000"),(RAHUL,"1000")],[(RAHUL,ARUN,"400","pending")])
    assert balances[RAHUL]==D("-1000")

def test_fully_completed_settlement():
    members=[ARUN,RAHUL]
    balances=balances_for(members,[(ARUN,"2000")],[(ARUN,"1000"),(RAHUL,"1000")],[(RAHUL,ARUN,"1000","completed")])
    assert balances=={ARUN:D("0"),RAHUL:D("0")}
    assert simplify_debts(balances)==[]

def test_decimal_amounts():
    members=[ARUN,PRIYA,RAHUL]
    split=expenses.equal_split(D("100.01"),members)
    assert sum(split.values())==D("100.01")
    balances=balances_for(members,[(ARUN,"100.01")],list(split.items()),[])
    assert sum(balances.values())==0
    payments=simplify_debts(balances)
    assert all(v==0 for v in apply_payments(balances,payments).values())

def test_equal_split_adds_up():
    for amount in ["100","100.01","0.05","999.99","10"]:
        split=expenses.equal_split(D(amount),[1,2,3])
        assert sum(split.values())==D(amount)

def test_unequal_split():
    ok,error=expenses.build_splits(D("100"),"Unequal",[1,2],{1:D("60"),2:D("40")},[1,2,3])
    assert error is None and ok=={1:D("60"),2:D("40")}
    bad,error=expenses.build_splits(D("100"),"Unequal",[1,2],{1:D("60"),2:D("30")},[1,2,3])
    assert bad is None and error

def test_percentage_split():
    ok,error=expenses.build_splits(D("100"),"Percentage",[1,2,3],{1:D("33.33"),2:D("33.33"),3:D("33.34")},[1,2,3])
    assert error is None and sum(ok.values())==D("100")
    ok,error=expenses.build_splits(D("100.01"),"Percentage",[1,2,3],{1:D("33.33"),2:D("33.33"),3:D("33.34")},[1,2,3])
    assert error is None and sum(ok.values())==D("100.01")
    bad,error=expenses.build_splits(D("100"),"Percentage",[1,2],{1:D("50"),2:D("40")},[1,2])
    assert bad is None and error

def test_split_validations():
    assert expenses.build_splits(D("0"),"Equal",[1],{},[1])[0] is None
    assert expenses.build_splits(D("-5"),"Equal",[1],{},[1])[0] is None
    assert expenses.build_splits(D("10"),"Equal",[1,9],{},[1,2])[0] is None
    assert expenses.build_splits(D("10"),"Equal",[],{},[1,2])[0] is None
    assert expenses.build_splits(D("10"),"Weird",[1],{},[1])[0] is None

if __name__=="__main__":
    tests=[(name,fn) for name,fn in sorted(globals().items()) if name.startswith("test_")]
    for name,fn in tests:
        fn()
        print("passed",name)
    print(len(tests),"tests passed")
