"""
Handles reading and parsing events from a MySQL binary log.
This is the MySQL-specific implementation of a database event reader.
"""
import pymysql
from datetime import datetime
from typing import List, Dict, Any, Tuple
from pymysqlreplication import BinLogStreamReader
from pymysqlreplication.row_event import (
    WriteRowsEvent,
    UpdateRowsEvent,
    DeleteRowsEvent,
)

from database.schema import map_column_names

class MySQLBinLogReader:
    """
    A class to connect to MySQL and read data modification events from the binlog.
    """
    def __init__(self, connection_settings: Dict, server_id: int, schema_mapping: Dict):
        self.connection_settings = connection_settings
        self.server_id = server_id
        self.schema_mapping = schema_mapping
        self.stream = None

    def _format_event_data(self, event) -> list:
        """Formats a binlog event into a list of structured dictionaries."""
        entries = []
        operation_type = "UNKNOWN"

        if isinstance(event, WriteRowsEvent): operation_type = "INSERT"
        elif isinstance(event, UpdateRowsEvent): operation_type = "UPDATE"
        elif isinstance(event, DeleteRowsEvent): operation_type = "DELETE"
        else: return []

        table_schema = self.schema_mapping.get(event.table)
        if not table_schema:
            return [] # Skip if we don't have schema info

        for row in event.rows:
            mapped_new_values, mapped_old_values = {}, {}
            changes = {}

            if operation_type == "INSERT":
                mapped_new_values = map_column_names(event.table, row['values'], self.schema_mapping)
                changes = {'new_values': mapped_new_values}
            elif operation_type == "UPDATE":
                mapped_old_values = map_column_names(event.table, row['before_values'], self.schema_mapping)
                mapped_new_values = map_column_names(event.table, row['after_values'], self.schema_mapping)
                changes = {
                    'old_values': mapped_old_values,
                    'new_values': mapped_new_values,
                }
            elif operation_type == "DELETE":
                mapped_old_values = map_column_names(event.table, row['values'], self.schema_mapping)
                changes = {'deleted_values': mapped_old_values}

            # --- New Primary Key Logic ---
            pk_columns = table_schema.get('primary_key', [])
            pk_values = []
            
            # Use new values for INSERT/UPDATE, old values for DELETE
            source_values = mapped_new_values if operation_type in ["INSERT", "UPDATE"] else mapped_old_values
            
            if pk_columns:
                for pk_col in pk_columns:
                    if pk_col in source_values:
                        pk_values.append(source_values[pk_col])
            
            # Fallback for tables without a defined primary key
            if not pk_values and source_values:
                # Revert to old behavior: use the first value as a fallback identifier
                pk_values.append(next(iter(source_values.values()), None))


            entry = {
                'operation': operation_type, 'schema': event.schema, 'table': event.table,
                'timestamp': datetime.fromtimestamp(event.timestamp).isoformat(),
                'primary_key_values': pk_values, **changes
            }
            entries.append(entry)
        return entries

    def read_events(self, monitored_schema: str, monitored_tables: List[str], log_file: str, log_pos: int) -> Tuple[List[Dict], str, int]:
        """
        Reads all available events from the binlog from the given position and stops.
        """
        events = []
        
        self.stream = BinLogStreamReader(
            connection_settings=self.connection_settings,
            server_id=self.server_id,
            only_events=[WriteRowsEvent, UpdateRowsEvent, DeleteRowsEvent],
            blocking=False,  # Set to False to read available events and then stop
            log_file=log_file,
            log_pos=log_pos,
            resume_stream=True
        )

        print(f"👂 Reading events from {log_file} at position {log_pos}...")
        
        for binlogevent in self.stream:
            if binlogevent.schema != monitored_schema or binlogevent.table not in monitored_tables:
                continue
            
            formatted_entries = self._format_event_data(binlogevent)
            events.extend(formatted_entries)
        
        final_log_file = self.stream.log_file
        final_log_pos = self.stream.log_pos
        
        self.stream.close()
        
        return events, final_log_file, final_log_pos

    @staticmethod
    def get_master_status(connection_settings: Dict) -> Tuple[str, int]:
        """Gets the current binary log file and position from the master."""
        try:
            conn = pymysql.connect(**connection_settings)
            with conn.cursor() as cursor:
                cursor.execute("SHOW MASTER STATUS")
                status = cursor.fetchone()
                if status:
                    return status[0], status[1]
                
                # If empty, try to find the first available log
                cursor.execute("SHOW BINARY LOGS")
                logs = cursor.fetchall()
                if logs:
                    return logs[0][0], 4 # Default starting position
            conn.close()
        except pymysql.err.OperationalError as e:
            print(f"❌ CRITICAL: Could not connect to MySQL to get master status. Error: {e}")
            raise
        
        return None, None

    @staticmethod
    def get_first_binlog_file(connection_settings: Dict) -> str:
        """Gets the name of the first available binary log file."""
        try:
            conn = pymysql.connect(**connection_settings)
            with conn.cursor() as cursor:
                cursor.execute("SHOW BINARY LOGS")
                logs = cursor.fetchall()
                if logs:
                    return logs[0][0]
            conn.close()
        except pymysql.err.OperationalError as e:
            print(f"❌ CRITICAL: Could not connect to MySQL to get binary logs. Error: {e}")
            raise
        
        return None
