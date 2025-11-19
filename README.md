# Immutable Audit Log System for MySQL

This project provides a robust auditing solution for a MySQL database. It uses a script to read the database's binary log (binlog), capturing all data modifications (`INSERT`, `UPDATE`, `DELETE`) on specified tables since the last run. These events are recorded in an immutable, verifiable, blockchain-like log file, ensuring a high-integrity audit trail.

A separate client application allows for inspecting the audit trail, verifying its integrity, and scanning for potential fraud alerts.

## Core Features

*   **Catch-up Processing:** Captures all database changes that have occurred since the last time the script was run.
*   **Complete Persistence:** The script saves its position after every run. If you make changes while the script is offline, it will automatically catch up on all missed events upon the next execution, ensuring **no data is ever lost**.
*   **Secure Configuration:** Database credentials and other secrets are managed securely via a standard `.env` file, keeping them out of version control.
*   **High-Integrity Audit Trail:** Events are stored in a blockchain-like structure. Each block is cryptographically hashed and chained to the previous one. The client can verify this chain to ensure the log has not been tampered with.
*   **Accurate Record Identification:** The script dynamically fetches table schemas, including primary keys, to map raw binlog data to a human-readable format. This ensures that each audited operation is precisely linked to the correct database record using its actual primary key, not just generic placeholders or inferred values.
*   **Fraud Detection:** Allows configuration of "no-update" tables (e.g., finalized payments). Any `UPDATE` operation on these tables is flagged as a fraud alert for easy review.
*   **Batch Processing:** Correctly processes all rows from efficient, multi-row `INSERT` statements.

---

## 1. Prerequisite: MySQL Configuration

For the audit script to function, you **must** enable the binary log on your MySQL server.

1.  Locate your MySQL configuration file (e.g., `my.ini` on Windows or `my.cnf` on Linux).
2.  Add or edit the following lines under the `[mysqld]` section:

    ```ini
    [mysqld]
    server-id        = 1
    log_bin          = mysql-bin
    binlog_format    = ROW
    ```
3.  **Restart the MySQL server** for the changes to take effect.

---

## 2. Configuration

Configuration is managed in two files: `.env` for secrets and `config.yaml` for settings.

### Step 1: Create your `.env` file

This file holds your database credentials. It is **never** committed to Git.

1.  Copy the template file: `cp .env.example .env`
2.  Edit the `.env` file with your actual database credentials:

    ```dotenv
    # Database connection settings
    DB_HOST="localhost"
    DB_PORT="3306"
    DB_USER="your_db_user"
    DB_PASSWORD="your_db_password"
    DB_SCHEMA="your_db_schema"
    ```

### Step 2: Review `config.yaml`

This file holds non-sensitive settings, such as which tables are being monitored.

```yaml
# Configuration for the audit process
audit:
  # A unique ID (1-2^32-1) for this audit instance.
  # Each recorder connecting to the same MySQL server must have a unique ID.
  server_id: 101
  
  # Exact table names in the database to monitor
  monitored_tables:
    - users
    - transactions
    - accounts
    - orders
    - payments
  
  # Tables that should NEVER be updated.
  no_update_tables:
    - payments
    - orders

  # Tables that should NEVER have records inserted.
  no_insert_tables:
    - payments

  # Tables that should NEVER have records deleted.
  no_delete_tables:
    - payments
```

---

## 3. How to Use the System

The main script (`audit_recorder.py`) is a "run-once" tool. You run it to process all new events, and then it exits.

### Step 1: Complete System Reset (Optional)

To start from a truly clean slate, run the `full_reset.bat` script. This is the easiest way to test the system from the beginning. It will:
1.  Delete the old `audit_data` directory.
2.  Reset the MySQL binary log.
3.  Recreate the database with a large set of clean initial data (~50 records) using `reset_and_setup.sql`.

```bash
# From the sql-scripts directory
.\full_reset.bat
```

### Step 2: Run the Audit Recorder

After the reset, run the audit script. It will process the ~50 initial records and then exit.

```bash
# From the project root directory
uv run audit_recorder.py
```
> You will see the 50 `INSERT` events being processed.

### `demonstration.sql`

This script simulates a day of mixed activity on the database. It adds approximately **70 new operations** (including `INSERT`, `UPDATE`, `DELETE` statements) on top of the initial setup. Crucially, it intersperses **20 fraud alerts** throughout these operations, simulating a realistic scenario where illicit activities are hidden among legitimate ones.

**Usage (after running `full_reset.bat` and the first `audit_recorder.py` run):**
```bash
mysql -u root -p < demonstration.sql
```

### Step 4: Run the Audit Recorder Again to Catch Up

Run the audit script again. This time, it will start where it left off and process only the ~70 new events from the demonstration script.

```bash
# From the project root directory
uv run audit_recorder.py
```
> You will see the ~70 new events, including the `🚨 [FRAUD ALERT]` messages.

### Step 5: Inspect the Audit Log

Use the inspector application to view the complete history, verify the chain's integrity, or scan specifically for fraud alerts.

```bash
uv run audit_inspector.py
```

---

## 4. The Audit Log Files

The audit trail is stored in versioned JSON files within the `audit_data/` directory (e.g., `audit_log-001.json`, `audit_log-002.json`). These files are the heart of the audit trail. They are not encrypted, but their integrity is secured by cryptographic hashes.

Each "block" in a log file represents a single database operation (one row `INSERT`, `UPDATE`, or `DELETE`) and has the following structure:

```json
{
  "index": 120,
  "timestamp": "2025-11-14T15:30:00.123Z",
  "data": {
    "operation": "UPDATE",
    "schema": "existing_db",
    "table": "payments",
    "primary_key_values": [ 1 ],
    "fraud_alert": "UPDATE attempted on a no-update table",
    "old_values": { "amount": 1500.00 },
    "new_values": { "amount": 1.01 }
  },
  "previous_hash": "a9f86...",
  "hash": "e3b0c..."
}
```

*   **`hash`**: This is a unique `SHA-256` hash of the block's contents (index, timestamp, data, and previous_hash).
*   **`previous_hash`**: This field contains the `hash` of the block that came before it.

This creates an unbroken chain. If a malicious actor were to change any data in a previous block (e.g., change the `amount` in block #50), its hash would no longer match the `previous_hash` stored in block #51. Running the "Verify blockchain integrity" option in the inspector application would immediately detect this mismatch and alert you that the log has been tampered with.