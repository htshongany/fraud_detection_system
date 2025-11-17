"""
Handles the management of versioned audit log files, including file paths,
log rotation, and the status of the audit process (e.g., replication position).
"""
import os
import re
import json
from datetime import datetime
from typing import Dict, Tuple

AUDIT_DIR = "audit_data"

# --- Log File Management ---

def get_latest_log_number() -> int:
    """
    Scans the audit directory to find the highest log number.
    If a status file is missing for the latest audit log, it implies
    a rollover, so we return the next number.
    """
    if not os.path.exists(AUDIT_DIR):
        return 1

    audit_pattern = re.compile(r"^audit_log-(\d+)\.json$")
    status_pattern = re.compile(r"^audit_status-(\d+)\.json$")

    audit_nums = {int(audit_pattern.match(f).group(1)) for f in os.listdir(AUDIT_DIR) if audit_pattern.match(f)}
    status_nums = {int(status_pattern.match(f).group(1)) for f in os.listdir(AUDIT_DIR) if status_pattern.match(f)}

    if not audit_nums:
        return 1

    latest_audit_num = max(audit_nums)

    # If the latest audit log has a corresponding status file, we continue with it.
    # If not, it means a rollover is needed.
    if latest_audit_num in status_nums:
        return latest_audit_num
    else:
        return latest_audit_num + 1

def get_current_log_paths() -> Tuple[str, str]:
    """
    Determines the file paths for the current audit and status logs.
    """
    log_num = get_latest_log_number()
    audit_file = os.path.join(AUDIT_DIR, f"audit_log-{log_num:03d}.json")
    status_file = os.path.join(AUDIT_DIR, f"audit_status-{log_num:03d}.json")
    return audit_file, status_file

# --- Status Management Functions ---

def get_status_data(status_file: str) -> Dict:
    """Reads the full status data from the specified file."""
    try:
        with open(status_file, 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def write_status_data(status_file: str, data: Dict):
    """Writes the full status data to the specified file."""
    dir_name = os.path.dirname(status_file)
    if dir_name and not os.path.exists(dir_name):
        os.makedirs(dir_name)
        
    data['last_update'] = datetime.now().isoformat()
    with open(status_file, 'w') as f:
        json.dump(data, f, indent=2, default=str)

def log_recorder_event(status: str, message: str):
    """Logs a recorder event like startup or shutdown to the current status file."""
    _, status_file = get_current_log_paths()
    status_data = get_status_data(status_file)
    if 'events' not in status_data:
        status_data['events'] = []
    
    status_data['last_status'] = status
    status_data['events'].append({'timestamp': datetime.now().isoformat(), 'status': status, 'message': message})
    status_data['events'] = status_data['events'][-100:] # Keep last 100
    write_status_data(status_file, status_data)

def save_replication_status(status_file: str, log_file: str, log_pos: int):
    """Saves the last processed binlog position to the specified status file."""
    status_data = get_status_data(status_file)
    status_data['replication_status'] = {'log_file': log_file, 'log_pos': log_pos}
    write_status_data(status_file, status_data)

def get_replication_status(status_file: str) -> Dict:
    """Retrieves the last saved replication status from the specified status file."""
    status_data = get_status_data(status_file)
    return status_data.get('replication_status', {})
