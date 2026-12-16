import os
import re
import sqlite3
import pandas as pd
from database import DB_PATH

SCHEMA_PROMPT = """
You are a SQLite SQL expert for a financial services database.
Convert the user's natural language question into a valid, read-only SQLite SELECT query.
Return ONLY the raw SQL query—no markdown, no backticks, no explanation.

Database Schema:
1. accounts(account_id, account_holder, account_type)
2. transactions(txn_id, date, account_id, category, original_amount, currency, amount_inr, status, processed_at)
3. anomaly_alerts(alert_id, txn_id, account_id, amount_inr, account_avg_inr, reason, flagged_at)
"""


def generate_sql_from_question(question: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY")

    if api_key:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"{SCHEMA_PROMPT}\n\nUser Question: {question}"
        )
        sql = response.text.strip()
        sql = re.sub(r"^```sql|```$", "", sql, flags=re.MULTILINE).strip()
        return sql

    q = question.lower()
    if "anomaly" in q or "alert" in q or "suspicious" in q or "fraud" in q:
        return "SELECT * FROM anomaly_alerts;"
    elif "category" in q or "asset" in q:
        return "SELECT category, COUNT(*) AS txns, ROUND(SUM(amount_inr), 2) AS total_inr FROM transactions GROUP BY category ORDER BY total_inr DESC;"
    elif "account" in q or "holder" in q or "customer" in q:
        return "SELECT a.account_holder, a.account_type, ROUND(SUM(t.amount_inr), 2) AS total_inr FROM transactions t JOIN accounts a ON t.account_id = a.account_id GROUP BY a.account_id ORDER BY total_inr DESC;"
    else:
        return "SELECT txn_id, date, account_id, category, amount_inr, status FROM transactions ORDER BY amount_inr DESC;"


def ask_database(question: str):
    sql = generate_sql_from_question(question)

    if not sql.upper().startswith("SELECT"):
        print("Blocked unsafe query. Only SELECT queries are permitted.")
        return

    print(f"\n[Generated SQL]: {sql}")
    conn = sqlite3.connect(DB_PATH)
    try:
        result_df = pd.read_sql_query(sql, conn)
        print("\n[Query Result]:")
        print(result_df.to_string(index=False))
    except Exception as e:
        print(f"SQL Execution Error: {e}")
    finally:
        conn.close()


if __name__ == "__main__":
    print("=== AI Financial SQL Assistant ===")
    print("Ask questions in plain English (type 'exit' to quit).")
    print("Examples:")
    print(" - Show total volume by asset category")
    print(" - Which transactions were flagged as anomalies?")
    print(" - Who are the top account holders by total INR volume?\n")

    while True:
        user_q = input("Ask a question > ").strip()
        if user_q.lower() in {"exit", "quit"}:
            break
        if user_q:
            ask_database(user_q)
