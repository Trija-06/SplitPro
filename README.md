# SplitWise Pro

Group expense management and debt settlement platform built with Python, Streamlit and MySQL.

## Problem statement

Friends, roommates and travel groups share many expenses. Tracking who paid, who owes and how to settle up usually ends in confusion and too many small payments. SplitWise Pro records shared expenses, calculates every member's balance from the data and suggests the smallest set of payments that settles the group.

## Main features

- Register and login (hashed passwords, session based login, logout)
- Dashboard with summary cards, recent expenses, recent settlements, my groups and Plotly charts
- Groups with categories, admin and member roles, add or remove members by email
- Expenses with equal, unequal (exact amounts) and percentage splits, edit and delete
- Balances calculated from expenses, splits and completed settlements
- Greedy debt simplification (fewest payments)
- Settlements: suggested payments, pending payments, confirmation, history
- Reports with filters (date, group, category), 4 chart types and CSV export
- Profile page (change name and password)

## Technology stack

| Part | Technology |
|---|---|
| Language | Python |
| Frontend and app logic | Streamlit |
| Database | MySQL with mysql-connector-python |
| Charts | Plotly |
| Passwords | Werkzeug hashing |
| Configuration | python-dotenv |

pandas is also listed in requirements because Plotly and the reports use it.

## Application architecture

- `app.py` checks the database connection, shows login or register, then builds the sidebar navigation with `st.navigation`.
- `pages/` contains only user interface code. Each page calls `require_login()` first.
- `auth.py`, `groups.py`, `expenses.py`, `settlements.py`, `reports.py` contain the logic and all SQL.
- `database.py` has the connection, helper query functions and a `transaction()` helper.
- `debt_algorithm.py` is the pure Python debt simplification code.
- `ui.py` has small shared helpers (expense form, group picker, messages).

Security notes: every query is parameterized. Login state is kept in session state, but every sensitive function (add member, add or edit expense, confirm payment and so on) checks group membership and role in MySQL using the logged in user id. Balances are never stored, they are always calculated.

## Database structure

Tables: `users`, `groups`, `group_members`, `expenses`, `expense_splits`, `settlements` (see `database/database.sql`).

- `groups` is a reserved word in MySQL 8, so it is written with backticks in every query.
- Money columns are `DECIMAL(12,2)`.
- `group_members` has a unique key on (group_id, user_id). `expense_splits` has a unique key on (expense_id, user_id).
- I added `split_method` to `expenses` (used to pre-fill the edit form) and a `cancelled` status for settlements.
- Foreign keys have no cascade delete, so financial history is never deleted by accident. Deleting an expense removes its splits in one transaction.

## Balance formula

```
Net balance = amount paid - amount owed + settlements paid - settlements received
```

Only settlements with status `completed` are counted. Positive means the member gets money, negative means the member must pay. Example: Rahul owes Arun 1000 and completes a 400 payment, so Rahul now owes 600 and Arun is owed 600.

## Debt simplification algorithm

Written in `debt_algorithm.py`:

1. Take every member's net balance.
2. Put members with a negative balance in the debtors list and members with a positive balance in the creditors list (zero balances are ignored).
3. Pick the debtor with the highest debt and the creditor with the highest receivable.
4. The payment amount is the smaller of the two.
5. Record the payment and reduce both amounts.
6. Remove anyone who reaches zero and repeat until nobody is left.

Example: Arun +1500, Priya 0, Rahul -1500 gives one payment: Rahul pays Arun 1500. For n members with a non-zero balance this needs at most n-1 payments.

## Settlement flow

1. Suggestions are calculated from the balances (completed settlements only).
2. The person who owes clicks **Mark as paid** and confirms in a dialog. This creates a **pending** settlement. Balances do not change yet.
3. The receiver opens the Pending tab and clicks **Confirm**. The settlement becomes **completed** and balances update. Either person can cancel a pending payment.
4. A receiver can also click **Mark as received** on a suggestion to record a completed payment directly.

Confirming runs in a transaction, locks the group row, checks that only the receiver confirms, that the payment is still pending (no double confirmation) and that the amount does not exceed the outstanding balance.

## Rules worth knowing

- The group creator is the admin. Only the admin can add or remove members.
- A member who has paid or been part of any expense, or has any settlement in the group, cannot be removed. This keeps old records correct.
- Only the payer of an expense or the group admin can edit or delete it.

## Project structure

```
splitwise-pro/
|-- app.py
|-- database.py
|-- auth.py
|-- groups.py
|-- expenses.py
|-- settlements.py
|-- reports.py
|-- debt_algorithm.py
|-- ui.py
|-- pages/
|   |-- dashboard.py
|   |-- my_groups.py
|   |-- add_expense.py
|   |-- expense_history.py
|   |-- balances.py
|   |-- settlements.py
|   |-- reports.py
|   |-- profile.py
|-- database/database.sql
|-- tests/test_logic.py
|-- .streamlit/config.toml
|-- .env.example
|-- requirements.txt
|-- README.md
```

## Setup

### 1. Install Python and MySQL

- Python 3.9 or newer: https://www.python.org/downloads/
- MySQL Server 8: https://dev.mysql.com/downloads/mysql/ (or `sudo apt install mysql-server` on Ubuntu)

### 2. Install dependencies

```
pip install -r requirements.txt
```

### 3. Create the database

Open a terminal and run (enter your MySQL password when asked):

```
mysql -u root -p < database/database.sql
```

This creates the `splitwise_pro` database and all tables. You can also paste the file into MySQL Workbench.

### 4. Configure environment variables

Copy `.env.example` to `.env` and edit it:

```
cp .env.example .env
```

```
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=splitwise_pro
SECRET_KEY=any_random_string
```

### 5. Run the application

```
streamlit run app.py
```

Open http://localhost:8501 in your browser.

### 6. Run the tests (no database needed)

```
python tests/test_logic.py
```

## Example usage

1. Register three accounts (Arun, Priya, Rahul), using a different browser or private window for each.
2. Log in as Arun, open My Groups, create a group "Goa Trip" and add Priya and Rahul by email.
3. Open Add Expense. Arun adds "Hotel" for 3000 split equally between all three.
4. Priya adds "Food" for 1500 split equally between all three.
5. Open Balances. Arun is +1500, Priya is 0 and Rahul is -1500.
6. Open Settlements as Rahul, click Mark as paid for the 1500 payment to Arun.
7. Log in as Arun, open Settlements, Pending tab, click Confirm. Everyone is now settled.
8. Open Reports to see charts and download the CSV.
