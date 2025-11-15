import yaml
import json
from blockchain import Blockchain, get_status_data, get_latest_log_number

def display_history(history: list):
    """Formats and prints a list of history entries."""
    if not history:
        print("No entries found for this query.")
        return

    for entry in history:
        print("\n" + "-"*60)
        print(f"Block #{entry['block_index']} | {entry['timestamp']}")
        print(f"Hash: {entry['hash']}")
        print(f"Operation: {entry['operation']} on table '{entry['table']}'")
        
        if 'fraud_alert' in entry:
            print(f"🚨 FRAUD ALERT: {entry['fraud_alert']} 🚨")

        if entry['operation'] == 'INSERT':
            print("New Values:")
            print(json.dumps(entry.get('new_values', {}), indent=2, default=str))
        elif entry['operation'] == 'UPDATE':
            print("Old Values:")
            print(json.dumps(entry.get('old_values', {}), indent=2, default=str))
            print("New Values:")
            print(json.dumps(entry.get('new_values', {}), indent=2, default=str))
        elif entry['operation'] == 'DELETE':
            print("Deleted Values:")
            print(json.dumps(entry.get('deleted_values', {}), indent=2, default=str))
        print("-" * 60)

def main():
    """Main function to run the blockchain client CLI."""
    import os
    import re
    from blockchain import get_latest_log_number, get_status_data

    AUDIT_DIR = "audit_data"
    
    print("="*80)
    print("🔗 BLOCKCHAIN AUDIT CLIENT")
    print("="*80)

    # --- Log File Selection ---
    if not os.path.exists(AUDIT_DIR):
        print(f"❌ Audit data directory '{AUDIT_DIR}' not found.")
        return

    # Find all available audit logs
    log_pattern = re.compile(r"^blockchain_audit-(\d+)\.json$")
    
    log_files = []
    for f in os.listdir(AUDIT_DIR):
        match = log_pattern.match(f)
        if match:
            log_files.append({'name': f, 'num': int(match.group(1))})
    
    # Sort by number, descending
    log_files = sorted(log_files, key=lambda x: x['num'], reverse=True)

    if not log_files:
        print("❌ No audit log files found in 'audit_data/'.")
        print("   Run the audit_server.py script first to generate a log.")
        return

    print("\nPlease select an audit log to inspect:")
    current_log_num = get_latest_log_number()

    for i, log in enumerate(log_files):
        label = "(Current)" if log['num'] == current_log_num else "(Archived)"
        print(f"  {i+1}. {log['name']} {label}")

    # Get user choice
    while True:
        try:
            choice_index = int(input(f"\nEnter choice (1-{len(log_files)}): ").strip()) - 1
            if 0 <= choice_index < len(log_files):
                selected_log = log_files[choice_index]['name']
                selected_log_num = log_files[choice_index]['num']
                break
            else:
                print("   Invalid number.")
        except ValueError:
            print("   Please enter a valid number.")
            
    storage_file = os.path.join(AUDIT_DIR, selected_log)
    status_file = os.path.join(AUDIT_DIR, f"blockchain_status-{selected_log_num:03d}.json")
    
    print(f"\n🔍 Loading audit log: '{storage_file}'...")
    blockchain = Blockchain(storage_file)
    print("="*80)


    # --- Main Action Loop ---
    while True:
        print("\nOptions:")
        print("  1. View full audit history")
        print("  2. View history for a specific table")
        print("  3. Verify blockchain integrity")
        print("  4. View server status (for this log)")
        print("  5. Scan for Fraud Alerts")
        print("  6. Choose a different log file")
        print("  7. Quit")
        
        choice = input("\nChoix: ").strip()

        if choice == '1':
            print("\n📜 Full Audit History")
            history = blockchain.get_history()
            display_history(history)

        elif choice == '2':
            table_name = input("Enter table name: ").strip()
            record_id = input("Enter record ID (optional, press Enter to skip): ").strip()
            record_id = record_id if record_id else None
            
            print(f"\n📜 Audit History for table '{table_name}'")
            history = blockchain.get_history(table=table_name, record_id=record_id)
            display_history(history)

        elif choice == '3':
            print("\nVerifying blockchain integrity...")
            if blockchain.verify_integrity():
                print("✅ Blockchain integrity is intact.")
            else:
                print("⚠️ ALERT: Blockchain has been compromised or is corrupt!")

        elif choice == '4':
            print(f"\n📊 Server Status for log '{selected_log}'")
            status = get_status_data(status_file)
            if not status:
                print("   No status file found for this audit log.")
            for key, value in status.items():
                if key == 'events':
                    print("Recent Events:")
                    for event in value[-5:]: # Show last 5 events
                        print(f"  - [{event['timestamp']}] {event['status']}: {event['message']}")
                else:
                    print(f"{key.replace('_', ' ').title()}: {value}")

        elif choice == '5':
            print("\n🚨 Scanning for Fraud Alerts...")
            history = blockchain.get_history()
            alerts = [entry for entry in history if 'fraud_alert' in entry]
            if not alerts:
                print("✅ No fraud alerts found in the blockchain.")
            else:
                print(f"⚠️ Found {len(alerts)} fraud alert(s):")
                display_history(alerts)
        
        elif choice == '6':
            main() # Restart the main function to re-select
            return # Exit the current instance

        elif choice == '7':
            print("\n👋 Goodbye!")
            break
        else:
            print("Invalid choice, please try again.")

if __name__ == "__main__":
    main()
