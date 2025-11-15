"""
Blockchain Audit Log Reader

This script connects to a MySQL database's binary log, reads all available
data modification events (INSERT, UPDATE, DELETE), and records them as blocks
in a JSON-based blockchain file. It then exits.
"""
import yaml
import sys
import pymysql
import time
import logging
import os
from datetime import datetime
from pymysqlreplication import BinLogStreamReader
from pymysqlreplication.row_event import (
    WriteRowsEvent,
    UpdateRowsEvent,
    DeleteRowsEvent,
)
from blockchain import Blockchain, log_server_event, save_replication_status, get_replication_status

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Suppress warnings from the replication library
logging.getLogger('pymysqlreplication').setLevel(logging.ERROR)

# --- Configuration ---
try:
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    print("❌ CRITICAL: config.yaml not found. Please create it based on the README.")
    sys.exit(1)

# Build database configuration from environment variables
mysql_config = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD")
}

blockchain_config = config['blockchain']
audit_config = config['audit']
# Add schema from environment to the audit config
audit_config['schema'] = os.getenv("DB_SCHEMA")

# Validate that all necessary env vars were loaded
if not all([mysql_config['user'], mysql_config['password'], audit_config['schema']]):
    print("❌ CRITICAL: Database credentials (DB_USER, DB_PASSWORD, DB_SCHEMA) not found in .env file.")
    sys.exit(1)

# --- Schema Mapping ---
schema_mapping = {}

def get_schema_mapping():
    """Connects to MySQL to get column names for monitored tables."""
    print("🔍 Fetching table schemas for column name mapping...")
    try:
        conn = pymysql.connect(
            host=mysql_config['host'],
            user=mysql_config['user'],
            password=mysql_config['password'],
            database=audit_config['schema']
        )
        with conn.cursor() as cursor:
            for table_name in audit_config['monitored_tables']:
                sql = f"""
                SELECT COLUMN_NAME 
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                ORDER BY ORDINAL_POSITION;
                """
                cursor.execute(sql, (audit_config['schema'], table_name))
                schema_mapping[table_name] = [row[0] for row in cursor.fetchall()]
        conn.close()
        print("✅ Schema mapping complete.")
        return True
    except pymysql.err.OperationalError as e:
        print(f"❌ CRITICAL: Could not connect to MySQL to fetch schemas.")
        print(f"   Error: {e}")
        return False
    except Exception as e:
        print(f"⚠️ Could not fetch schema mapping. Error: {e}")
        return False

def map_column_names(table_name, values_dict):
    """Maps UNKNOWN_COL names to real column names."""
    if table_name not in schema_mapping:
        return values_dict
    
    mapped_values = {}
    column_names = schema_mapping.get(table_name, [])
    # This assumes the order of columns in the event matches the schema.
    # It's generally true for binlog ROW format.
    for i, (key, value) in enumerate(values_dict.items()):
        if i < len(column_names):
            mapped_values[column_names[i]] = value
        else:
            # Fallback for columns not in schema map (should not happen often)
            mapped_values[key] = value
    return mapped_values

def format_event_data(event) -> list:
    """
    Formats a binlog event, which may contain multiple rows, into a list
    of structured dictionaries, one for each row.
    """
    entries = []
    operation_type = "UNKNOWN"

    if isinstance(event, WriteRowsEvent):
        operation_type = "INSERT"
    elif isinstance(event, UpdateRowsEvent):
        operation_type = "UPDATE"
    elif isinstance(event, DeleteRowsEvent):
        operation_type = "DELETE"
    else:
        return []

    for row in event.rows:
        changes = {}
        raw_new_values = {}
        raw_old_values = {}

        if operation_type == "INSERT":
            raw_new_values = row['values']
            changes = {'new_values': map_column_names(event.table, raw_new_values)}
        elif operation_type == "UPDATE":
            raw_old_values = row['before_values']
            raw_new_values = row['after_values']
            changes = {
                'old_values': map_column_names(event.table, raw_old_values),
                'new_values': map_column_names(event.table, raw_new_values),
            }
        elif operation_type == "DELETE":
            raw_deleted_values = row['values']
            changes = {'deleted_values': map_column_names(event.table, raw_deleted_values)}

        # Get Primary Key (simplistic: assumes first column is PK)
        pk_val = None
        if raw_new_values:
            pk_val = next(iter(raw_new_values.values()), None)
        elif raw_old_values: # For DELETEs
            pk_val = next(iter(raw_old_values.values()), None)
        elif 'deleted_values' in changes: # Fallback for DELETE
             pk_val = next(iter(changes['deleted_values'].values()), None)


        entry = {
            'operation': operation_type,
            'schema': event.schema,
            'table': event.table,
            'timestamp': datetime.fromtimestamp(event.timestamp).isoformat(),
            'primary_key_values': [pk_val] if pk_val is not None else [],
            **changes
        }
        entries.append(entry)
        
    return entries

# --- Main Logic ---
def main():
    """Main function to run the audit log reader."""
    print("🚀 Starting Blockchain Audit Log Reader...")
    log_server_event("STARTUP", "Reader process started.")
    
    if not get_schema_mapping():
        sys.exit(1)

    # Determine starting position
    replication_status = get_replication_status()
    log_file, log_pos = replication_status.get('log_file'), replication_status.get('log_pos')
    
    if not log_file or not log_pos:
        print("📜 No saved position found. Attempting to start from the beginning of the binlog history.")
        try:
            conn = pymysql.connect(host=mysql_config['host'], user=mysql_config['user'], password=mysql_config['password'])
            with conn.cursor() as cursor:
                cursor.execute("SHOW BINARY LOGS")
                logs = cursor.fetchall()
                if logs:
                    log_file, log_pos = logs[0][0], 4
                else:
                    print("✅ No binary logs found. Nothing to process.")
                    sys.exit(0)
            conn.close()
        except pymysql.err.OperationalError as e:
            print(f"❌ CRITICAL: Could not connect to MySQL to get binlog position. Error: {e}")
            sys.exit(1)
        print(f"   (Processing historical events from {log_file})")

    # --- Process Events ---
    events_processed = 0
    stream = None
    try:
        blockchain = Blockchain(blockchain_config['storage_file'])
        stream = BinLogStreamReader(
            connection_settings=mysql_config,
            server_id=101, # Use a different server_id for one-shot script
            only_events=[WriteRowsEvent, UpdateRowsEvent, DeleteRowsEvent],
            blocking=False, # Read all available events and then stop
            log_file=log_file,
            log_pos=log_pos,
            resume_stream=True
        )

        print(f"👂 Reading events from {log_file} at position {log_pos}...")
        for binlogevent in stream:
            if binlogevent.schema != audit_config['schema'] or \
               binlogevent.table not in audit_config['monitored_tables']:
                continue

            # A single event can contain multiple row changes
            audit_entries = format_event_data(binlogevent)
            
            for audit_entry in audit_entries:
                is_fraud_alert = False
                if audit_entry['operation'] == 'UPDATE' and audit_entry['table'] in audit_config.get('no_update_tables', []):
                    audit_entry['fraud_alert'] = 'UPDATE attempted on a no-update table'
                    is_fraud_alert = True

                block_hash = blockchain.add_block(audit_entry)
                events_processed += 1
                
                op, table = audit_entry['operation'], audit_entry['table']
                pk = audit_entry.get('primary_key_values', [None])[0] or 'N/A'
                log_prefix = "🚨 [FRAUD ALERT]" if is_fraud_alert else "🔗"
                print(f"{log_prefix} [{op}] {table} (ID: {pk}) → Blockchain | Hash: {block_hash[:16]}...")

        # Save the final position
        final_log_file, final_log_pos = stream.log_file, stream.log_pos
        save_replication_status(final_log_file, final_log_pos)
        print(f"\n✅ Processed {events_processed} events. Reached end of log at:")
        print(f"   File: {final_log_file}, Position: {final_log_pos}")

    except (pymysql.err.OperationalError, pymysql.err.InternalError) as e:
        if e.args[0] == 1236:
            print("\n❌ ERROR: Invalid starting position. The MySQL binary log was likely reset.")
            print("   To fix this, delete the 'blockchain_status.json' file and run again.")
        else:
            print(f"\n❌ ERROR: MySQL connection failed. Error: {e}")
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {e}")
    finally:
        if stream:
            stream.close()
        log_server_event("SHUTDOWN", f"Reader process finished. Processed {events_processed} events.")
        print("🛑 Blockchain Audit Log Reader finished.")

if __name__ == "__main__":

    # mainloop + ctrl-c 
    
    main()