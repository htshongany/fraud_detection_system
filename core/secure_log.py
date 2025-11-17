"""
Contains the SecureLog class, which manages a chain of log entries in a single
file, ensuring integrity through cryptographic hashing. This is a replacement
for the previous 'Blockchain' concept, focused on creating a verifiable,
append-only log.
"""
import os
import json
import hashlib
from datetime import datetime
from typing import Dict, List, Any, Optional

class SecureLog:
    """
    Manages the secure log data and its integrity for a given file.
    """
    def __init__(self, storage_file: str):
        self.storage_file = storage_file
        self.log_chain = self._load_chain()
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
            json.dump(self.log_chain, f, indent=2, default=str)

    def add_entry(self, data: Dict) -> str:
        """Adds a new entry to the secure log."""
        previous_hash = self.log_chain[-1]['hash'] if self.log_chain else '0' * 64
        
        entry = {
            'index': len(self.log_chain),
            'timestamp': datetime.now().isoformat(),
            'data': data,
            'previous_hash': previous_hash,
        }
        
        entry_string = json.dumps(entry, sort_keys=True, default=str)
        entry['hash'] = hashlib.sha256(entry_string.encode()).hexdigest()
        
        self.log_chain.append(entry)
        self._save_chain()
        
        return entry['hash']

    def verify_integrity(self) -> bool:
        """Verifies the integrity of the entire log chain."""
        for i in range(1, len(self.log_chain)):
            current_entry = self.log_chain[i]
            previous_entry = self.log_chain[i - 1]
            
            if current_entry['previous_hash'] != previous_entry['hash']:
                print(f"❌ Integrity check failed: Mismatched hash at Entry {current_entry['index']}.")
                return False
            
            entry_copy = current_entry.copy()
            stored_hash = entry_copy.pop('hash')
            entry_string = json.dumps(entry_copy, sort_keys=True, default=str)
            calculated_hash = hashlib.sha256(entry_string.encode()).hexdigest()
            
            if stored_hash != calculated_hash:
                print(f"❌ Integrity check failed: Corrupted data at Entry {current_entry['index']}.")
                return False
        
        return True

    def get_history(self, table: Optional[str] = None, record_id: Optional[Any] = None) -> List[Dict]:
        """Retrieves audit history from the log."""
        history = []
        for entry in self.log_chain:
            data = entry['data']
            if table and data.get('table') != table:
                continue
            if record_id is not None:
                pk_values = data.get('primary_key_values', [])
                if str(record_id) not in [str(val) for val in pk_values]:
                    continue
            
            history.append({'entry_index': entry['index'], 'timestamp': entry['timestamp'], 'hash': entry['hash'], **data})
        return history
