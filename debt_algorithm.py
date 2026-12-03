from decimal import Decimal

def simplify_debts(balances):
    debtors=[]
    creditors=[]
    for user,balance in balances.items():
        balance=Decimal(balance)
        if balance<0:
            debtors.append([user,-balance])
        elif balance>0:
            creditors.append([user,balance])

    payments=[]
    while debtors and creditors:
        debtors.sort(key=lambda x:x[1],reverse=True)
        creditors.sort(key=lambda x:x[1],reverse=True)
        debtor=debtors[0]
        creditor=creditors[0]
        amount=min(debtor[1],creditor[1])
        payments.append({"from_user":debtor[0],"to_user":creditor[0],"amount":amount})
        debtor[1]-=amount
        creditor[1]-=amount
        if debtor[1]==0:
            debtors.pop(0)
        if creditor[1]==0:
            creditors.pop(0)
    return payments
