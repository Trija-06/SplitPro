import os
from contextlib import contextmanager
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

def get_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST","localhost"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        connection_timeout=10)

def check_connection():
    try:
        conn=get_connection()
        conn.close()
        return True,""
    except mysql.connector.Error as e:
        return False,str(e)

def fetch_all(sql,params=(),cur=None):
    if cur is not None:
        cur.execute(sql,params)
        return cur.fetchall()
    conn=get_connection()
    try:
        c=conn.cursor(dictionary=True)
        c.execute(sql,params)
        rows=c.fetchall()
        c.close()
        return rows
    finally:
        conn.close()

def fetch_one(sql,params=(),cur=None):
    rows=fetch_all(sql,params,cur)
    if rows:
        return rows[0]
    return None

def execute(sql,params=()):
    conn=get_connection()
    try:
        c=conn.cursor()
        c.execute(sql,params)
        conn.commit()
        new_id=c.lastrowid
        c.close()
        return new_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

@contextmanager
def transaction():
    conn=get_connection()
    cur=conn.cursor(dictionary=True)
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()
