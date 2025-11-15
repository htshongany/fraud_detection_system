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
from blockchain import (
    Blockchain, 
    log_server_event, 
    save_replication_status, 
    get_replication_status,
    get_current_log_paths
)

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

audit_config = config['audit']
audit_config['schema'] = os.getenv("DB_SCHEMA")

if not all([mysql_config['user'], mysql_config['password'], audit_config['schema']]):
    print("❌ CRITICAL: Database credentials (DB_USER, DB_PASSWORD, DB_SCHEMA) not found in .env file.")
    sys.exit(1)

# --- Schema Mapping ---
schema_mapping = {}

def get_schema_mapping():
    """Connects to MySQL to get column names for monitored tables."""
    print("🔍 Fetching table schemas for column name mapping...")
    try:
        conn = pymysql.connect(host=mysql_config['host'], user=mysql_config['user'], password=mysql_config['password'], database=audit_config['schema'])
        with conn.cursor() as cursor:
            for table_name in audit_config['monitored_tables']:
                sql = "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION;"
                cursor.execute(sql, (audit_config['schema'], table_name))
                schema_mapping[table_name] = [row[0] for row in cursor.fetchall()]
        conn.close()
        print("✅ Schema mapping complete.")
        return True
    except pymysql.err.OperationalError as e:
        print(f"❌ CRITICAL: Could not connect to MySQL to fetch schemas. Error: {e}")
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
    for i, (key, value) in enumerate(values_dict.items()):
        if i < len(column_names):
            mapped_values[column_names[i]] = value
        else:
            mapped_values[key] = value
    return mapped_values

def format_event_data(event) -> list:
    """Formats a binlog event into a list of structured dictionaries."""
    entries = []
    operation_type = "UNKNOWN"

    if isinstance(event, WriteRowsEvent): operation_type = "INSERT"
    elif isinstance(event, UpdateRowsEvent): operation_type = "UPDATE"
    elif isinstance(event, DeleteRowsEvent): operation_type = "DELETE"
    else: return []

    for row in event.rows:
        changes, raw_new_values, raw_old_values = {}, {}, {}

        if operation_type == "INSERT":
            raw_new_values = row['values']
            changes = {'new_values': map_column_names(event.table, raw_new_values)}
        elif operation_type == "UPDATE":
            raw_old_values, raw_new_values = row['before_values'], row['after_values']
            changes = {
                'old_values': map_column_names(event.table, raw_old_values),
                'new_values': map_column_names(event.table, raw_new_values),
            }
        elif operation_type == "DELETE":
            # For DELETE events, the 'values' key contains the data of the deleted row.
            raw_old_values = row['values']
            changes = {'deleted_values': map_column_names(event.table, raw_old_values)}

        # Get Primary Key (simplistic: assumes first column is PK)
        pk_val = next(iter(raw_new_values.values() if raw_new_values else raw_old_values.values()), None)

        entry = {
            'operation': operation_type, 'schema': event.schema, 'table': event.table,
            'timestamp': datetime.fromtimestamp(event.timestamp).isoformat(),
            'primary_key_values': [pk_val] if pk_val is not None else [], **changes
        }
        entries.append(entry)
    return entries

# --- Main Logic ---
def main():
    """Main function to run the audit log reader in a polling loop."""
    print("🚀 Starting Blockchain Audit Log Reader...")
    log_server_event("STARTUP", "Reader process started.")
    
    if not get_schema_mapping():
        sys.exit(1)

    # This main loop makes the script a stable, polling server.
    try:
        while True:
            stream = None
            events_processed_this_cycle = 0
            try:
                # 1. Determine which log files to use for this cycle
                audit_file, status_file = get_current_log_paths()
                print(f"📖 Using audit log: '{audit_file}'")

                # 2. Determine starting position
                replication_status = get_replication_status(status_file)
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
                                print("✅ No binary logs found. Nothing to process. Waiting...")
                                time.sleep(10)
                                continue # Restart the main while loop
                        conn.close()
                    except pymysql.err.OperationalError as e:
                        print(f"❌ CRITICAL: Could not connect to MySQL. Error: {e}")
                        time.sleep(10)
                        continue # Restart the main while loop
                    print(f"   (Processing historical events from {log_file})")

                # 3. Process all available events in a single batch
                blockchain = Blockchain(audit_file)
                stream = BinLogStreamReader(
                    connection_settings=mysql_config, server_id=101,
                    only_events=[WriteRowsEvent, UpdateRowsEvent, DeleteRowsEvent],
                    blocking=False, log_file=log_file, log_pos=log_pos, resume_stream=True
                )

                print(f"👂 Reading events from {log_file} at position {log_pos}...")
                
                for binlogevent in stream:
                    if binlogevent.schema != audit_config['schema'] or \
                       binlogevent.table not in audit_config['monitored_tables']:
                        continue

                    audit_entries = format_event_data(binlogevent)
                    
                    for audit_entry in audit_entries:
                        is_fraud_alert = 'fraud_alert' in audit_entry or \
                                         (audit_entry['operation'] == 'UPDATE' and audit_entry['table'] in audit_config.get('no_update_tables', []))
                        if is_fraud_alert and 'fraud_alert' not in audit_entry:
                            audit_entry['fraud_alert'] = 'UPDATE attempted on a no-update table'

                        block_hash = blockchain.add_block(audit_entry)
                        events_processed_this_cycle += 1
                        
                        op, table = audit_entry['operation'], audit_entry['table']
                        pk_list = audit_entry.get('primary_key_values', [])
                        pk = pk_list[0] if pk_list else 'N/A'

                        log_prefix = "🚨 [FRAUD ALERT]" if is_fraud_alert else "🔗"
                        print(f"{log_prefix} [{op}] {table} (ID: {pk}) → Blockchain | Hash: {block_hash[:16]}...")

                # 4. Save the final position for this cycle
                if stream and hasattr(stream, 'log_file') and hasattr(stream, 'log_pos'):
                    final_log_file, final_log_pos = stream.log_file, stream.log_pos
                    save_replication_status(status_file, final_log_file, final_log_pos)
                    if events_processed_this_cycle > 0:
                        print(f"\n✅ Processed {events_processed_this_cycle} events. Reached end of log at:")
                        print(f"   File: {final_log_file}, Position: {final_log_pos}")
                    else:
                        print(f"✅ No new events found. Position: {final_log_pos}")

            except (pymysql.err.OperationalError, pymysql.err.InternalError) as e:
                if e.args and e.args[0] == 1236:
                    print("\n❌ ERROR: Invalid starting position in MySQL binary log (RESET MASTER or purged log).")
                    print("   This audit log is now complete. Automatically rolling over to a new log file...")
                    log_server_event("ERROR", f"Binlog gap detected (error 1236). Closing audit file '{audit_file}'.")
                    if os.path.exists(status_file):
                        os.remove(status_file)
                    continue # Immediately restart the main loop to create the new file
                else:
                    print(f"\n⚠️ MySQL connection lost or error. Retrying in 10 seconds... Error: {e}")
            except Exception as e:
                print(f"\n❌ An unexpected error occurred: {e}. Retrying in 10 seconds...")
            finally:
                if stream:
                    stream.close()
            
            # 5. Wait before starting the next cycle
            print("\n---\nWaiting for new events... (Press Ctrl+C to stop)\n---")
            time.sleep(10)

    except KeyboardInterrupt:
        print("\n👋 Ctrl+C received. Shutting down.")
    
    log_server_event("SHUTDOWN", f"Reader process stopped by user.")
    print("🛑 Blockchain Audit Log Reader finished.")

if __name__ == "__main__":

    # mainloop + ctrl-c 
    
    main()