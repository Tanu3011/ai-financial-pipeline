# Automated Financial Data Pipeline & AI SQL Reporting Engine

An end-to-end Python ETL pipeline, relational SQL reporting engine, and AI-powered Natural Language-to-SQL assistant built for financial transaction processing.

## Key Features
- **Live REST API Integration:** Fetches real-time USD/INR exchange rates to normalize multi-currency transactions into INR.
- **Automated Data Cleaning & Validation:** Deduplicates transaction IDs, standardizes asset categories, validates date formats, and filters failed records using Pandas.
- **Normalized Relational Schema:** Stores master account data, cleaned transactions, and anomaly alerts in SQLite with primary/foreign key constraints.
- **Rule-Based Anomaly Detection:** Automatically flags transactions exceeding 3x an account's baseline median volume.
- **AI Text-to-SQL Assistant:** Converts natural language business questions into read-only SQLite `SELECT` queries using the Gemini API.

## How to Run
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Run the ETL & SQL reporting pipeline:
   ```bash
   python pipeline.py
   ```
3. Launch the AI SQL assistant:
   ```bash
   python ai_sql_agent.py
   ```
