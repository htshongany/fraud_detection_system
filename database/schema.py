"""
Handles fetching table schema information from the database.
This is designed to be extensible for different database types.
"""
import pymysql
from typing import Dict, List

def get_schema_mapping(db_config: Dict, tables: List[str]) -> Dict:
    """
    Connects to MySQL to get column names and primary key info for monitored tables.
    
    Args:
        db_config: Dictionary with connection details (host, user, password, etc.).
        tables: A list of table names to fetch schema for.

    Returns:
        A dictionary mapping table names to their schema details, including an
        ordered list of columns and a list of primary key columns.
        Example: {'my_table': {'columns': ['id', 'name'], 'primary_key': ['id']}}
    """
    print("🔍 Fetching table schemas and primary keys...")
    schema_mapping = {table: {'columns': [], 'primary_key': []} for table in tables}
    
    try:
        conn = pymysql.connect(**db_config)
        with conn.cursor() as cursor:
            for table_name in tables:
                # 1. Get ordered column names
                sql_columns = "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION;"
                cursor.execute(sql_columns, (db_config['db'], table_name))
                columns = [row[0] for row in cursor.fetchall()]
                schema_mapping[table_name]['columns'] = columns

                # 2. Get primary key column(s)
                sql_pk = """
                    SELECT k.COLUMN_NAME
                    FROM information_schema.table_constraints t
                    JOIN information_schema.key_column_usage k
                    USING(constraint_name, table_schema, table_name)
                    WHERE t.constraint_type = 'PRIMARY KEY'
                      AND t.table_schema = %s
                      AND t.table_name = %s;
                """
                cursor.execute(sql_pk, (db_config['db'], table_name))
                pk_columns = [row[0] for row in cursor.fetchall()]
                schema_mapping[table_name]['primary_key'] = pk_columns

        conn.close()
        print("✅ Schema mapping complete.")
        return schema_mapping
    except pymysql.err.OperationalError as e:
        print(f"❌ CRITICAL: Could not connect to MySQL to fetch schemas. Error: {e}")
        raise
    except Exception as e:
        print(f"⚠️ Could not fetch schema mapping. Error: {e}")
        raise

def map_column_names(table_name: str, values_dict: Dict, schema_mapping: Dict) -> Dict:
    """Maps column index-based keys to real column names."""
    if table_name not in schema_mapping:
        return values_dict
        
    mapped_values = {}
    # Access the 'columns' list from the new schema structure
    column_names = schema_mapping.get(table_name, {}).get('columns', [])
    
    if not column_names:
        return values_dict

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