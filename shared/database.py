"""Database connection utilities for accessing legacy MSSQL 2012 systems.

Provides standardized database connections and query utilities
for finance-central applications using pyodbc (cross-platform compatible).
Uses different ODBC drivers based on environment (OLDSIS2 for home, SQL Server drivers for office).
"""

import os
import logging
from contextlib import contextmanager
from typing import Dict, Any, Optional, List, Union
import pyodbc
import pandas as pd

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseConnectionError(Exception):
    """Custom exception for database connection issues."""
    pass


class LegacyDatabaseManager:
    """Manages connections to legacy MSSQL 2012 databases using pyodbc with environment-specific drivers."""
    
    def __init__(self, connection_string: Optional[str] = None):
        """Initialize database manager.
        
        Args:
            connection_string: Optional custom connection string.
                              If not provided, will use environment variables.
        """
        self.connection_string = connection_string or self._build_connection_string()
        self._test_connection()
    
    def _build_connection_string(self) -> str:
        """Build pyodbc connection string based on environment."""
        # Try to get connection details from environment
        # Support different servers for office vs home environments
        environment = os.getenv('FINANCE_ENVIRONMENT', 'office').lower()  # Default to office for broader compatibility
        
        if environment == 'home':
            # Home environment - use OLDSIS2 driver which you have configured
            server = os.getenv('LEGACY_DB_SERVER_HOME', '96.9.90.64,1500')
            driver = 'OLDSIS2'  # Your custom configured driver for home
        else:
            # Office environment - use standard SQL Server drivers
            server = os.getenv('LEGACY_DB_SERVER_OFFICE', '192.168.36.250,1433')
            # Try multiple drivers in order of preference
            available_drivers = pyodbc.drivers()
            driver = None
            
            # Preference order for office environment
            preferred_drivers = ['ODBC Driver 18 for SQL Server', 'ODBC Driver 17 for SQL Server', 'FreeTDS']
            for pref_driver in preferred_drivers:
                if pref_driver in available_drivers:
                    driver = pref_driver
                    break
            
            if not driver:
                # Fallback to first available driver
                driver = available_drivers[0] if available_drivers else 'ODBC Driver 17 for SQL Server'
        
        # Get other connection parameters
        server = os.getenv('LEGACY_DB_SERVER', server)
        database = os.getenv('LEGACY_DB_NAME', 'New_PUCDB')
        username = os.getenv('LEGACY_DB_USER', 'sa')
        password = os.getenv('LEGACY_DB_PASSWORD', '123456')
        
        # Build connection string
        if environment == 'home' and driver == 'OLDSIS2':
            # Simple connection string for your custom OLDSIS2 driver
            connection_string = f'DRIVER={{{driver}}};SERVER={server};DATABASE={database};UID={username};PWD={password};'
        else:
            # Standard connection string with SSL/encryption settings
            connection_string = (
                f'DRIVER={{{driver}}};'
                f'SERVER={server};'
                f'DATABASE={database};'
                f'UID={username};'
                f'PWD={password};'
                f'TrustServerCertificate=yes;'
                f'Encrypt=no;'
                f'Timeout=30;'
            )
        
        logger.info(f"Environment: {environment.upper()} | Server: {server} | Database: {database} | Driver: {driver}")
        return connection_string
    
    def _test_connection(self) -> None:
        """Test the database connection."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
                logger.info("✓ Database connection test successful")
        except Exception as e:
            logger.error(f"✗ Database connection test failed: {e}")
            raise DatabaseConnectionError(f"Cannot connect to legacy database: {e}")
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = None
        try:
            # Use pyodbc.connect() with connection string
            conn = pyodbc.connect(self.connection_string, timeout=30)
            yield conn
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            raise DatabaseConnectionError(f"Connection failed: {e}")
        finally:
            if conn:
                conn.close()
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        """Execute a query and return results as a list of dictionaries.
        
        Args:
            query: SQL query to execute
            params: Optional parameters for the query
            
        Returns:
            List of dictionaries with column names as keys
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            # Get column names
            columns = [desc[0] for desc in cursor.description]
            
            # Fetch all results and convert to dictionaries
            results = []
            for row in cursor.fetchall():
                results.append(dict(zip(columns, row)))
            
            logger.info(f"Query executed successfully, returned {len(results)} rows")
            return results
    
    def execute_query_to_dataframe(self, query: str, params: Optional[tuple] = None) -> pd.DataFrame:
        """Execute a query and return results as a pandas DataFrame.
        
        Args:
            query: SQL query to execute
            params: Optional parameters for the query
            
        Returns:
            pandas DataFrame with results
        """
        with self.get_connection() as conn:
            if params:
                df = pd.read_sql(query, conn, params=params)
            else:
                df = pd.read_sql(query, conn)
            
            logger.info(f"Query executed successfully, returned {len(df)} rows")
            return df
    
    def execute_scalar(self, query: str, params: Optional[tuple] = None) -> Any:
        """Execute a query and return a single value.
        
        Args:
            query: SQL query to execute
            params: Optional parameters for the query
            
        Returns:
            Single value from the query result
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            result = cursor.fetchone()
            return result[0] if result else None
    
    def execute_update(self, query: str, params: Optional[tuple] = None, commit: bool = True) -> int:
        """Execute an UPDATE, INSERT, or DELETE query.
        
        Args:
            query: SQL query to execute (INSERT, UPDATE, DELETE)
            params: Optional parameters for the query
            commit: Whether to commit the transaction (default: True)
            
        Returns:
            Number of rows affected
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            try:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                rows_affected = cursor.rowcount
                
                if commit:
                    conn.commit()
                    logger.info(f"Update query executed successfully, {rows_affected} rows affected (committed)")
                else:
                    logger.info(f"Update query executed successfully, {rows_affected} rows affected (not committed)")
                
                return rows_affected
                
            except Exception as e:
                conn.rollback()
                logger.error(f"Update query failed, transaction rolled back: {e}")
                raise
            finally:
                cursor.close()
    
    def execute_batch_update(self, query: str, params_list: List[tuple], commit: bool = True) -> int:
        """Execute a batch of UPDATE, INSERT, or DELETE queries.
        
        Args:
            query: SQL query to execute (INSERT, UPDATE, DELETE)
            params_list: List of parameter tuples for batch execution
            commit: Whether to commit the transaction (default: True)
            
        Returns:
            Total number of rows affected
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            try:
                cursor.executemany(query, params_list)
                rows_affected = cursor.rowcount
                
                if commit:
                    conn.commit()
                    logger.info(f"Batch update executed successfully, {rows_affected} rows affected (committed)")
                else:
                    logger.info(f"Batch update executed successfully, {rows_affected} rows affected (not committed)")
                
                return rows_affected
                
            except Exception as e:
                conn.rollback()
                logger.error(f"Batch update failed, transaction rolled back: {e}")
                raise
            finally:
                cursor.close()
    
    def get_table_info(self, table_name: str) -> List[Dict[str, Any]]:
        """Get column information for a table.
        
        Args:
            table_name: Name of the table to inspect
            
        Returns:
            List of dictionaries with column information
        """
        query = """
        SELECT 
            COLUMN_NAME,
            DATA_TYPE,
            IS_NULLABLE,
            COLUMN_DEFAULT,
            CHARACTER_MAXIMUM_LENGTH
        FROM INFORMATION_SCHEMA.COLUMNS 
        WHERE TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
        """
        
        return self.execute_query(query, (table_name,))
    
    def get_table_list(self, schema: str = 'dbo') -> List[str]:
        """Get list of tables in the database.
        
        Args:
            schema: Database schema to query (default: 'dbo')
            
        Returns:
            List of table names
        """
        query = """
        SELECT TABLE_NAME 
        FROM INFORMATION_SCHEMA.TABLES 
        WHERE TABLE_SCHEMA = ? AND TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME
        """
        
        results = self.execute_query(query, (schema,))
        return [row['TABLE_NAME'] for row in results]


# Global database manager instance
_db_manager = None


def get_database_manager() -> LegacyDatabaseManager:
    """Get a global database manager instance."""
    global _db_manager
    if _db_manager is None:
        _db_manager = LegacyDatabaseManager()
    return _db_manager


# Convenience functions
def execute_query(query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
    """Convenience function to execute a query."""
    return get_database_manager().execute_query(query, params)


def query_to_dataframe(query: str, params: Optional[tuple] = None) -> pd.DataFrame:
    """Convenience function to execute a query and return DataFrame."""
    return get_database_manager().execute_query_to_dataframe(query, params)


def execute_scalar(query: str, params: Optional[tuple] = None) -> Any:
    """Convenience function to execute a scalar query."""
    return get_database_manager().execute_scalar(query, params)


def execute_update(query: str, params: Optional[tuple] = None, commit: bool = True) -> int:
    """Convenience function to execute an UPDATE/INSERT/DELETE query."""
    return get_database_manager().execute_update(query, params, commit)


def execute_batch_update(query: str, params_list: List[tuple], commit: bool = True) -> int:
    """Convenience function to execute a batch of UPDATE/INSERT/DELETE queries."""
    return get_database_manager().execute_batch_update(query, params_list, commit)
