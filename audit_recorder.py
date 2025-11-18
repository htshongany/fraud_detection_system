"""
Audit Recorder

This script connects to a MySQL database's binary log, reads all available
data modification events (INSERT, UPDATE, DELETE), and records them in a
secure, chained log file.

This script is designed to be run as a single execution, making it suitable
for schedulers like cron or Windows Task Scheduler. It does not loop.
"""
import yaml
import sys
import os
import logging
import pymysql
from dotenv import load_dotenv

# Import from the new modular structure
from core.secure_log import SecureLog
import core.log_manager as log_manager
from database.schema import get_schema_mapping
from database.binlog_reader import MySQLBinLogReader

# --- Setup ---
load_dotenv()
logging.getLogger('pymysqlreplication').setLevel(logging.ERROR)

# --- Configuration Loading ---
def load_configuration():
    """Loads and validates configuration from YAML and .env files."""
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
    except FileNotFoundError:
        print("❌ CRITICAL: config.yaml not found. Please create it based on the README.")
        sys.exit(1)

    mysql_config = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", 3306)),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "db": os.getenv("DB_SCHEMA") # 'db' is the key expected by pymysql
    }

    if not all([mysql_config['user'], mysql_config['password'], mysql_config['db']]):
        print("❌ CRITICAL: DB_USER, DB_PASSWORD, and DB_SCHEMA must be set in the .env file.")
        sys.exit(1)
        
    return config['audit'], mysql_config

# --- Main Logic ---
def main():
    """Main function to run the audit recording process."""
    # Check for command-line arguments
    rescan_mode = '--rescan' in sys.argv
    
    print("🚀 Starting Audit Recorder...")
    log_manager.log_recorder_event("STARTUP", f"Recorder process started. Rescan mode: {rescan_mode}")
    
    audit_config, mysql_config = load_configuration()
    
    try:
        # 1. Get schema mapping for the tables we are monitoring
        schema_map = get_schema_mapping(mysql_config, audit_config['monitored_tables'])

        # 2. Determine which log files to use and where to start reading from
        audit_file, status_file = log_manager.get_current_log_paths()
        print(f"📖 Using audit log: '{audit_file}'")

        replication_status = log_manager.get_replication_status(status_file)
        
        # Decide if we should start from the beginning
        first_run = not replication_status.get('log_file') or not replication_status.get('log_pos')
        
        if rescan_mode or first_run:
            if first_run:
                print("📜 No saved position found. Starting from the beginning of the logs.")
            if rescan_mode:
                print("🔄 RESCAN MODE: Ignoring saved position and starting from the beginning of the logs.")
                if os.path.exists(audit_file):
                    os.remove(audit_file)
                    print(f"   - Deleted existing log file: {audit_file}")

            log_file = MySQLBinLogReader.get_first_binlog_file(mysql_config)
            log_pos = 4 # Position 4 is the start of the first event
        else:
            log_file, log_pos = replication_status.get('log_file'), replication_status.get('log_pos')

        if not log_file:
            print("✅ No binary logs found. Nothing to process.")
            log_manager.log_recorder_event("SHUTDOWN", "No binary logs found.")
            sys.exit(0)

        # 3. Initialize the reader and read all available events
        reader = MySQLBinLogReader(
            connection_settings=mysql_config,
            server_id=audit_config.get('server_id', 101),
            schema_mapping=schema_map
        )
        
        events, final_log_file, final_log_pos = reader.read_events(
            monitored_schema=mysql_config['db'],
            monitored_tables=audit_config['monitored_tables'],
            log_file=log_file,
            log_pos=log_pos
        )

        # 4. Process and record the events
        if not events:
            print("✅ No new events found.")
        else:
            secure_log = SecureLog(audit_file)
            no_update_tables = audit_config.get('no_update_tables', [])
            no_insert_tables = audit_config.get('no_insert_tables', [])
            no_delete_tables = audit_config.get('no_delete_tables', [])
            
            for entry in events:
                # Check for fraud alerts
                is_fraud_alert = False
                if entry['operation'] == 'UPDATE' and entry['table'] in no_update_tables:
                    is_fraud_alert = True
                    entry['fraud_alert'] = 'UPDATE attempted on a no-update table'
                elif entry['operation'] == 'INSERT' and entry['table'] in no_insert_tables:
                    is_fraud_alert = True
                    entry['fraud_alert'] = 'INSERT attempted on a no-insert table'
                elif entry['operation'] == 'DELETE' and entry['table'] in no_delete_tables:
                    is_fraud_alert = True
                    entry['fraud_alert'] = 'DELETE attempted on a no-delete table'

                # Add entry to the secure log
                entry_hash = secure_log.add_entry(entry)
                
                op, table = entry['operation'], entry['table']
                pk_list = entry.get('primary_key_values', [])
                pk = pk_list[0] if pk_list else 'N/A'
                log_prefix = "🚨 [FRAUD ALERT]" if is_fraud_alert else "🔗"
                print(f"{log_prefix} [{op}] {table} (ID: {pk}) → Logged | Hash: {entry_hash[:16]}...")

            print(f"\n✅ Processed {len(events)} events.")

        # 5. Save the final position for the next run
        log_manager.save_replication_status(status_file, final_log_file, final_log_pos)
        print(f"📌 Next starting position saved: {final_log_file}, pos {final_log_pos}")

    except (pymysql.err.OperationalError, pymysql.err.InternalError) as e:
        if e.args and e.args[0] == 1236:
            print("\n❌ ERROR: Invalid starting position in MySQL binary log (likely purged).")
            print("   This may indicate a gap in the audit trail. Rolling over to a new log file.")
            log_manager.log_recorder_event("ERROR", f"Binlog gap detected (error 1236). Closing audit file.")
            # By removing the status file, the next run will start a new log file.
            _, status_file = log_manager.get_current_log_paths()
            if os.path.exists(status_file):
                os.remove(status_file)
        else:
            print(f"\n⚠️ A MySQL error occurred: {e}")
        log_manager.log_recorder_event("ERROR", f"MySQL error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {e}")
        log_manager.log_recorder_event("ERROR", f"Unexpected error: {e}")
        sys.exit(1)

    log_manager.log_recorder_event("SHUTDOWN", "Recorder process finished.")
    print("🛑 Audit Recorder finished.")

if __name__ == "__main__":
    main()
