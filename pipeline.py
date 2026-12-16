import os
import logging
import requests
import pandas as pd
from datetime import datetime
from database import init_db, get_connection, generate_sql_reports, DB_PATH

os.makedirs("output", exist_ok=True)

logging.basicConfig(
    filename="output/pipeline.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

INPUT_CSV = "data/raw_transactions.csv"


def fetch_live_usd_to_inr() -> float:
    """Fetch live USD -> INR exchange rate from a public REST API with fallback."""
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        rate = response.json()["rates"]["INR"]
        logging.info(f"Fetched live USD/INR exchange rate: {rate}")
        return float(rate)
    except Exception as e:
        fallback_rate = 84.50
        logging.warning(f"API unreachable ({e}). Using fallback USD/INR rate: {fallback_rate}")
        return fallback_rate


def extract_and_transform(file_path: str, usd_inr_rate: float) -> pd.DataFrame:
    """Clean, deduplicate, validate, and normalize multi-currency transactions."""
    df = pd.read_csv(file_path)
    raw_count = len(df)

    df = df.drop_duplicates(subset=["txn_id"], keep="first").copy()
    df["category"] = df["category"].fillna("Uncategorized").str.strip().str.title()
    df["status"] = df["status"].str.strip().str.upper()
    df["currency"] = df["currency"].str.strip().str.upper()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")

    df = df[(df["amount"] > 0) & (df["status"] == "COMPLETED")]

    df["amount_inr"] = df.apply(
        lambda r: round(r["amount"] * usd_inr_rate, 2) if r["currency"] == "USD" else round(r["amount"], 2),
        axis=1
    )
    df["processed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    logging.info(f"ETL cleaned records: {raw_count} raw -> {len(df)} valid.")
    return df


def load_data(df: pd.DataFrame, db_path: str = DB_PATH):
    """Upsert normalized accounts and transactions into SQLite."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    accounts = df[["account_id", "account_holder", "account_type"]].drop_duplicates()
    for _, acc in accounts.iterrows():
        cursor.execute("""
            INSERT OR REPLACE INTO accounts (account_id, account_holder, account_type)
            VALUES (?, ?, ?)
        """, (acc["account_id"], acc["account_holder"], acc["account_type"]))

    for _, txn in df.iterrows():
        cursor.execute("""
            INSERT OR REPLACE INTO transactions
            (txn_id, date, account_id, category, original_amount, currency, amount_inr, status, processed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            txn["txn_id"], txn["date"], txn["account_id"], txn["category"],
            txn["amount"], txn["currency"], txn["amount_inr"], txn["status"], txn["processed_at"]
        ))

    conn.commit()
    conn.close()
    logging.info("Loaded normalized records into SQLite database.")


def detect_anomalies(db_path: str = DB_PATH):
    """Flag transactions exceeding 3x an account's baseline median."""
    conn = get_connection(db_path)
    df = pd.read_sql_query("SELECT * FROM transactions", conn)

    baselines = df.groupby("account_id")["amount_inr"].median().to_dict()
    cursor = conn.cursor()
    flagged_count = 0

    for _, row in df.iterrows():
        baseline = baselines[row["account_id"]]
        if row["amount_inr"] > (3 * baseline) and row["amount_inr"] > 50000:
            reason = f"Spike detected: INR {row['amount_inr']:,.2f} is >3x account median (INR {baseline:,.2f})"
            cursor.execute("""
                INSERT OR IGNORE INTO anomaly_alerts
                (txn_id, account_id, amount_inr, account_avg_inr, reason, flagged_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                row["txn_id"], row["account_id"], row["amount_inr"],
                baseline, reason, datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
            flagged_count += 1

    conn.commit()
    conn.close()
    logging.info(f"Anomaly detection completed: {flagged_count} alert(s) logged.")


def run_pipeline():
    print("1. Initializing relational SQLite database...")
    init_db(DB_PATH)

    print("2. Fetching live USD/INR exchange rate via REST API...")
    rate = fetch_live_usd_to_inr()
    print(f"   -> Live Rate: 1 USD = INR {rate}")

    print("3. Extracting, cleaning, and normalizing financial records...")
    clean_df = extract_and_transform(INPUT_CSV, rate)

    print("4. Loading data into normalized SQL tables...")
    load_data(clean_df, DB_PATH)

    print("5. Running automated anomaly detection rules...")
    detect_anomalies(DB_PATH)

    print("6. Generating SQL analytical reports...")
    portfolio_df, anomaly_df = generate_sql_reports(DB_PATH)

    print("\n=== PORTFOLIO SUMMARY REPORT (SQL JOIN) ===")
    print(portfolio_df.to_string(index=False))

    print("\n=== FLAGGED ANOMALY ALERTS ===")
    print(anomaly_df.to_string(index=False))
    print("\nPipeline complete! All outputs saved in 'output/'.")


if __name__ == "__main__":
    run_pipeline()
