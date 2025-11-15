"""
Handles the blockchain simulation, status logging, and management of
versioned audit log files.
"""
import os
import re
import json
import hashlib
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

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

    audit_pattern = re.compile(r"^blockchain_audit-(\d+)\.json$")
    status_pattern = re.compile(r"^blockchain_status-(\d+)\.json$")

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
    audit_file = os.path.join(AUDIT_DIR, f"blockchain_audit-{log_num:03d}.json")
    status_file = os.path.join(AUDIT_DIR, f"blockchain_status-{log_num:03d}.json")
    return audit_file, status_file

# --- Blockchain Class ---

class Blockchain:
    """
    Manages the blockchain data and its integrity for a given file.
    """
    def __init__(self, storage_file: str):
        self.storage_file = storage_file
        self.chain = self._load_chain()
        if not os.path.exists(os.path.dirname(storage_file)) and os.path.dirname(storage_file):
            os.makedirs(os.path.dirname(storage_file))

    def _load_chain(self) -> List[Dict]:
        try:
            with open(self.storage_file, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save_chain(self):
        with open(self.storage_file, 'w') as f:
            json.dump(self.chain, f, indent=2, default=str)

    def add_block(self, data: Dict) -> str:
        """Adds a new block to the blockchain."""
        previous_hash = self.chain[-1]['hash'] if self.chain else '0' * 64
        
        block = {
            'index': len(self.chain),
            'timestamp': datetime.now().isoformat(),
            'data': data,
            'previous_hash': previous_hash,
        }
        
        block_string = json.dumps(block, sort_keys=True, default=str)
        block['hash'] = hashlib.sha256(block_string.encode()).hexdigest()
        
        self.chain.append(block)
        self._save_chain()
        
        return block['hash']

    def verify_integrity(self) -> bool:
        """Verifies the integrity of the entire blockchain."""
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]
            
            if current_block['previous_hash'] != previous_block['hash']:
                print(f"❌ Integrity check failed: Mismatched hash at Block {current_block['index']}.")
                return False
            
            block_copy = current_block.copy()
            stored_hash = block_copy.pop('hash')
            block_string = json.dumps(block_copy, sort_keys=True, default=str)
            calculated_hash = hashlib.sha256(block_string.encode()).hexdigest()
            
            if stored_hash != calculated_hash:
                print(f"❌ Integrity check failed: Corrupted data at Block {current_block['index']}.")
                return False
        
        return True

    def get_history(self, table: Optional[str] = None, record_id: Optional[Any] = None) -> List[Dict]:
        """Retrieves audit history from the blockchain."""
        history = []
        for block in self.chain:
            data = block['data']
            if table and data.get('table') != table:
                continue
            if record_id is not None:
                pk_values = data.get('primary_key_values', [])
                if str(record_id) not in [str(val) for val in pk_values]:
                    continue
            
            history.append({'block_index': block['index'], 'timestamp': block['timestamp'], 'hash': block['hash'], **data})
        return history

# --- Status Management Functions (now require file path) ---

def get_status_data(status_file: str) -> Dict:
    """Reads the full status data from the specified file."""
    try:
        with open(status_file, 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def write_status_data(status_file: str, data: Dict):
    """Writes the full status data to the specified file."""
    # Ensure the directory exists before writing the file
    dir_name = os.path.dirname(status_file)
    if dir_name and not os.path.exists(dir_name):
        os.makedirs(dir_name)
        
    data['last_update'] = datetime.now().isoformat()
    with open(status_file, 'w') as f:
        json.dump(data, f, indent=2, default=str)

def log_server_event(status: str, message: str):
    """Logs a server event like startup or shutdown to the current status file."""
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