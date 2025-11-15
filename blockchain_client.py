import yaml
import json
from blockchain import Blockchain, get_server_status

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
    # Load configuration to get storage file path
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    storage_file = config['blockchain']['storage_file']
    blockchain = Blockchain(storage_file)

    print("="*80)
    print("🔗 BLOCKCHAIN AUDIT CLIENT")
    print("="*80)

    while True:
        print("\nOptions:")
        print("  1. View full audit history")
        print("  2. View history for a specific table")
        print("  3. Verify blockchain integrity")
        print("  4. View server status")
        print("  5. Scan for Fraud Alerts")
        print("  6. Quit")
        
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
            print("\n📊 Server Status")
            status = get_server_status()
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
            print("\n👋 Goodbye!")
            break
        else:
            print("Invalid choice, please try again.")

if __name__ == "__main__":
    main()
