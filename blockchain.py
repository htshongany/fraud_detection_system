"""
Handles the blockchain simulation and server status logging.
"""
import json
import hashlib
from datetime import datetime
from typing import Dict, List, Any, Optional

STATUS_FILE = 'blockchain_status.json'

class Blockchain:
    """
    Manages the blockchain data and its integrity.
    """
    def __init__(self, storage_file: str):
        self.storage_file = storage_file
        self.chain = self._load_chain()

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
            # Filter by table
            if table and data.get('table') != table:
                continue
            # Filter by record_id
            if record_id is not None:
                pk_values = data.get('primary_key_values', [])
                if str(record_id) not in [str(val) for val in pk_values]:
                    continue
            
            history.append({
                'block_index': block['index'],
                'timestamp': block['timestamp'],
                'hash': block['hash'],
                **data
            })
        return history

# --- Status Management Functions ---

def get_status_data() -> Dict:
    """Reads the full status data from the file."""
    try:
        with open(STATUS_FILE, 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def write_status_data(data: Dict):
    """Writes the full status data to the file."""
    data['last_update'] = datetime.now().isoformat()
    with open(STATUS_FILE, 'w') as f:
        json.dump(data, f, indent=2, default=str)

def log_server_event(status: str, message: str):
    """Logs a server event like startup or shutdown."""
    status_data = get_status_data()
    if 'events' not in status_data:
        status_data['events'] = []
    
    status_data['last_status'] = status
    status_data['events'].append({
        'timestamp': datetime.now().isoformat(),
        'status': status,
        'message': message,
    })
    status_data['events'] = status_data['events'][-100:] # Keep last 100
    write_status_data(status_data)

def save_replication_status(log_file: str, log_pos: int):
    """Saves the last processed binlog position."""
    status_data = get_status_data()
    status_data['replication_status'] = {
        'log_file': log_file,
        'log_pos': log_pos
    }
    write_status_data(status_data)

def get_replication_status() -> Dict:
    """Retrieves the last saved replication status."""
    status_data = get_status_data()
    return status_data.get('replication_status', {})

def get_server_status() -> Dict:
    """Retrieves the server's status for the client."""
    return get_status_data()
