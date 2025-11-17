"""
Audit Log Archiver

This script finds all versioned, archived audit logs in the 'audit_data'
directory (e.g., 'audit_log-001.json'), compresses them into a
single timestamped .zip file, and then offers to delete the original
JSON files to save space.
"""
import os
import re
import zipfile
from datetime import datetime

# Import from the new modular structure
from core.log_manager import get_latest_log_number, AUDIT_DIR

ARCHIVE_DIR = "archives" # Let's store archives in their own sub-directory

def main():
    """Main function to find, zip, and clean up archived logs."""
    print("📦 Starting Audit Log Archiver...")

    if not os.path.exists(AUDIT_DIR):
        print(f"❌ Directory '{AUDIT_DIR}' not found. Nothing to archive.")
        return

    # 1. Determine the current active log number
    current_log_num = get_latest_log_number()
    print(f"ℹ️ Current active log number is: {current_log_num:03d}. Archiving all older logs.")

    # 2. Find all log files with a number LESS than the current one
    archive_pattern = re.compile(r"^audit_log-(\d+)\.json$")
    files_to_archive = []
    for f in os.listdir(AUDIT_DIR):
        match = archive_pattern.match(f)
        if match:
            log_num = int(match.group(1))
            if log_num < current_log_num:
                files_to_archive.append({'name': f, 'num': log_num})

    if not files_to_archive:
        print("✅ No older audit logs found to archive.")
        return

    print(f"🔍 Found {len(files_to_archive)} log(s) to archive:")
    files_to_archive = sorted(files_to_archive, key=lambda x: x['num']) # Sort them for good measure
    for f in files_to_archive:
        print(f"  - {f['name']}")

    # 3. Create the archives directory if it doesn't exist
    if not os.path.exists(ARCHIVE_DIR):
        os.makedirs(ARCHIVE_DIR)
        print(f"📁 Created '{ARCHIVE_DIR}' directory for zip files.")

    # 4. Create the zip file
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    zip_filename = os.path.join(ARCHIVE_DIR, f"audit_archive_{timestamp}.zip")

    try:
        with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zf:
            for file_info in files_to_archive:
                file_path = os.path.join(AUDIT_DIR, file_info['name'])
                zf.write(file_path, arcname=file_info['name'])
        
        print(f"\n✅ Successfully created archive: '{zip_filename}'")

    except Exception as e:
        print(f"\n❌ Failed to create zip file. Error: {e}")
        return

    # 5. Ask user for confirmation to delete original files
    print("\n🗑️ The original JSON log files can now be deleted to save space.")
    while True:
        choice = input("   Delete the original JSON files? (y/n): ").lower().strip()
        if choice in ['y', 'n']:
            break
        print("   Invalid choice. Please enter 'y' or 'n'.")

    if choice == 'y':
        print("   Deleting original files...")
        deleted_count = 0
        for file_info in files_to_archive:
            try:
                # Delete audit file
                audit_filepath = os.path.join(AUDIT_DIR, file_info['name'])
                os.remove(audit_filepath)
                
                # Construct and delete corresponding status file
                status_filename = f"audit_status-{file_info['num']:03d}.json"
                status_filepath = os.path.join(AUDIT_DIR, status_filename)
                if os.path.exists(status_filepath):
                    os.remove(status_filepath)

                deleted_count += 1
            except Exception as e:
                print(f"   ⚠️ Could not delete {file_info['name']}. Error: {e}")
        print(f"   ✅ Deleted {deleted_count} log set(s).")
    else:
        print("   OK. Original JSON log files have been kept.")

    print("\n🛑 Archiver finished.")

if __name__ == "__main__":
    main()
