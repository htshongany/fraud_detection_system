"""
Handles fetching table schema information from the database.
This is designed to be extensible for different database types.
"""
import pymysql
from typing import Dict, List

def get_schema_mapping(db_config: Dict, tables: List[str]) -> Dict:
    """
    Connects to MySQL to get column names for monitored tables.
    
    Args:
        db_config: Dictionary with connection details (host, user, password, etc.).
        tables: A list of table names to fetch schema for.

    Returns:
        A dictionary mapping table names to a list of their column names.
    """
    print("🔍 Fetching table schemas for column name mapping...")
    schema_mapping = {}
    
    # This is the MySQL-specific implementation.
    # To support other databases, this part could be abstracted further.
    try:
        conn = pymysql.connect(**db_config)
        with conn.cursor() as cursor:
            for table_name in tables:
                sql = "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION;"
                cursor.execute(sql, (db_config['db'], table_name))
                schema_mapping[table_name] = [row[0] for row in cursor.fetchall()]
        conn.close()
        print("✅ Schema mapping complete.")
        return schema_mapping
    except pymysql.err.OperationalError as e:
        print(f"❌ CRITICAL: Could not connect to MySQL to fetch schemas. Error: {e}")
        raise  # Re-raise the exception to be handled by the caller
    except Exception as e:
        print(f"⚠️ Could not fetch schema mapping. Error: {e}")
        raise

def map_column_names(table_name: str, values_dict: Dict, schema_mapping: Dict) -> Dict:
    """Maps column index-based keys to real column names."""
    if table_name not in schema_mapping:
        return values_dict
        
    mapped_values = {}
    column_names = schema_mapping.get(table_name, [])
    
    # This handles cases where the binlog gives us a dictionary with integer keys
    # or when it's just a list of values. We'll be defensive.
    if isinstance(values_dict, dict):
        value_items = values_dict.values()
    elif isinstance(values_dict, (list, tuple)):
        value_items = values_dict
    else:
        return values_dict # Cannot map

    for i, value in enumerate(value_items):
        if i < len(column_names):
            mapped_values[column_names[i]] = value
        else:
            # Fallback for safety, though this shouldn't happen with correct schemas
            mapped_values[f"UNKNOWN_COL_{i}"] = value
            
    return mapped_values
