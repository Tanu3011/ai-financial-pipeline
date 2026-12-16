import sqlite3
import pandas as pd

DB_PATH = "output/financial_warehouse.db"


def get_connection(db_path: str = DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str = DB_PATH):
    """Create normalized relational tables with primary and foreign keys."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            account_id TEXT PRIMARY KEY,
            account_holder TEXT NOT NULL,
            account_type TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            txn_id TEXT PRIMARY KEY,
            date TEXT NOT NULL,
            account_id TEXT NOT NULL,
            category TEXT NOT NULL,
            original_amount REAL NOT NULL,
            currency TEXT NOT NULL,
            amount_inr REAL NOT NULL,
            status TEXT NOT NULL,
            processed_at TEXT NOT NULL,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS anomaly_alerts (
            alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
            txn_id TEXT UNIQUE NOT NULL,
            account_id TEXT NOT NULL,
            amount_inr REAL NOT NULL,
            account_avg_inr REAL NOT NULL,
            reason TEXT NOT NULL,
            flagged_at TEXT NOT NULL,
            FOREIGN KEY (txn_id) REFERENCES transactions(txn_id)
        )
    """)

    conn.commit()
    conn.close()


def generate_sql_reports(db_path: str = DB_PATH):
    """Run multi-table JOIN queries and export CSV summary reports."""
    conn = get_connection(db_path)

    portfolio_query = """
        SELECT 
            a.account_type,
            t.category,
            COUNT(t.txn_id) AS txn_count,
            ROUND(SUM(t.amount_inr), 2) AS total_volume_inr,
            ROUND(AVG(t.amount_inr), 2) AS avg_ticket_inr
        FROM transactions t
        JOIN accounts a ON t.account_id = a.account_id
        GROUP BY a.account_type, t.category
        ORDER BY total_volume_inr DESC;
    """
    portfolio_df = pd.read_sql_query(portfolio_query, conn)
    portfolio_df.to_csv("output/portfolio_summary_report.csv", index=False)

    anomaly_query = """
        SELECT 
            al.txn_id,
            a.account_holder,
            a.account_type,
            al.amount_inr,
            ROUND(al.account_avg_inr, 2) AS normal_avg_inr,
            al.reason
        FROM anomaly_alerts al
        JOIN accounts a ON al.account_id = a.account_id
        ORDER BY al.amount_inr DESC;
    """
    anomaly_df = pd.read_sql_query(anomaly_query, conn)
    anomaly_df.to_csv("output/anomaly_alerts_report.csv", index=False)

    conn.close()
    return portfolio_df, anomaly_df
