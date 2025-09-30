"""Database Update Operations - Program 2 of finance-central.

Template for database update programs that modify data in the legacy MSSQL database.
Provides secure interface for running UPDATE/INSERT/DELETE operations with proper
transaction handling and rollback capabilities.
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Any, Optional

# Add parent directory to path for shared modules
sys.path.append(str(Path(__file__).parent.parent.parent))

import gradio as gr
import pandas as pd

from shared.database import LegacyDatabaseManager, DatabaseConnectionError, execute_update, execute_query
from shared.utils import setup_logging

# Setup logging
logger = setup_logging(__name__)


class DatabaseUpdateManager:
    """Manages database update operations with safety checks and transaction control."""
    
    def __init__(self):
        self.db_manager = None
    
    def _initialize_database(self) -> bool:
        """Initialize database connection."""
        try:
            if self.db_manager is None:
                self.db_manager = LegacyDatabaseManager()
            return True
        except DatabaseConnectionError as e:
            logger.error(f"Database initialization failed: {e}")
            return False
    
    def preview_update_query(self, query: str, params: Optional[str] = None) -> Tuple[str, pd.DataFrame]:
        """Preview what records would be affected by an update query.
        
        Args:
            query: UPDATE/DELETE query to preview
            params: Optional parameters (comma-separated string)
            
        Returns:
            Tuple of (status_message, preview_dataframe)
        """
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - generating sample preview")
            return self._generate_demo_preview(query, params)
        
        if not self._initialize_database():
            return "❌ Database connection failed", pd.DataFrame()
        
        try:
            # Parse parameters if provided
            param_values = None
            if params and params.strip():
                param_values = [p.strip() for p in params.split(',')]
                param_values = tuple(param_values)
            
            # Convert UPDATE to SELECT to preview affected rows
            preview_query = self._convert_to_preview_query(query)
            
            if not preview_query:
                return "❌ Unable to convert query to preview format", pd.DataFrame()
            
            # Execute preview query
            df = self.db_manager.execute_query_to_dataframe(preview_query, param_values)
            
            status = f"✅ Preview: {len(df)} rows would be affected"
            return status, df
            
        except Exception as e:
            logger.error(f"Preview query failed: {e}")
            return f"❌ Preview failed: {e}", pd.DataFrame()
    
    def execute_update_query(self, query: str, params: Optional[str] = None, confirm: bool = False) -> str:
        """Execute an update query with confirmation.
        
        Args:
            query: UPDATE/INSERT/DELETE query to execute
            params: Optional parameters (comma-separated string)
            confirm: Whether user has confirmed the operation
            
        Returns:
            Status message
        """
        if not confirm:
            return "❌ You must confirm the operation before executing"
        
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - simulating update")
            return "🎭 DEMO MODE: Update operation simulated successfully (no actual changes made)"
        
        if not self._initialize_database():
            return "❌ Database connection failed"
        
        try:
            # Parse parameters if provided
            param_values = None
            if params and params.strip():
                param_values = [p.strip() for p in params.split(',')]
                param_values = tuple(param_values)
            
            # Execute the update query
            rows_affected = self.db_manager.execute_update(query, param_values)
            
            logger.info(f"Update query executed: {rows_affected} rows affected")
            return f"✅ Update successful: {rows_affected} rows affected"
            
        except Exception as e:
            logger.error(f"Update query failed: {e}")
            return f"❌ Update failed: {e}"
    
    def _convert_to_preview_query(self, update_query: str) -> Optional[str]:
        """Convert UPDATE/DELETE query to SELECT for preview."""
        query = update_query.strip().upper()
        
        if query.startswith('UPDATE'):
            # Convert UPDATE table SET ... WHERE ... to SELECT * FROM table WHERE ...
            try:
                # Simple parsing - this could be made more sophisticated
                parts = update_query.split()
                table_name = parts[1]
                
                # Find WHERE clause
                where_idx = -1
                for i, part in enumerate(parts):
                    if part.upper() == 'WHERE':
                        where_idx = i
                        break
                
                if where_idx > 0:
                    where_clause = ' '.join(parts[where_idx:])
                    return f"SELECT * FROM {table_name} {where_clause}"
                else:
                    return f"SELECT * FROM {table_name}"
                    
            except Exception as e:
                logger.error(f"Error converting UPDATE to preview: {e}")
                return None
        
        elif query.startswith('DELETE'):
            # Convert DELETE FROM table WHERE ... to SELECT * FROM table WHERE ...
            try:
                # Simple parsing
                delete_part = update_query.upper().replace('DELETE FROM', 'SELECT * FROM')
                return delete_part
            except Exception as e:
                logger.error(f"Error converting DELETE to preview: {e}")
                return None
        
        elif query.startswith('INSERT'):
            # For INSERT, we can't really preview, but we can show the structure
            return "SELECT TOP 0 * FROM " + self._extract_table_from_insert(update_query)
        
        return None
    
    def _extract_table_from_insert(self, insert_query: str) -> str:
        """Extract table name from INSERT query."""
        try:
            parts = insert_query.strip().split()
            # Look for "INSERT INTO table_name"
            for i, part in enumerate(parts):
                if part.upper() == 'INTO' and i + 1 < len(parts):
                    return parts[i + 1]
        except:
            pass
        return "unknown_table"
    
    def _generate_demo_preview(self, query: str, params: Optional[str]) -> Tuple[str, pd.DataFrame]:
        """Generate demo preview data."""
        import random
        
        # Create sample data showing what would be affected
        demo_data = []
        num_rows = random.randint(1, 10)
        
        for i in range(num_rows):
            demo_data.append({
                'ID': random.randint(1000, 9999),
                'Name': f'Sample Record {i+1}',
                'Value': random.randint(100, 1000),
                'LastModified': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
        
        df = pd.DataFrame(demo_data)
        status = f"🎭 DEMO MODE: {len(df)} sample rows shown (actual query would affect different data)"
        
        return status, df


def create_interface() -> gr.Blocks:
    """Create Gradio interface for database updates."""
    manager = DatabaseUpdateManager()
    
    with gr.Blocks(title="Database Update Operations") as interface:
        gr.Markdown("# Database Update Operations")
        gr.Markdown("⚠️ **WARNING**: This tool modifies database records. Use with extreme caution!")
        
        with gr.Row():
            with gr.Column():
                gr.Markdown("### SQL Query")
                query_input = gr.Textbox(
                    label="SQL Query (UPDATE, INSERT, DELETE)",
                    placeholder="UPDATE table_name SET column = value WHERE condition",
                    lines=5,
                    info="Enter your UPDATE, INSERT, or DELETE query"
                )
                
                params_input = gr.Textbox(
                    label="Parameters (optional)",
                    placeholder="param1, param2, param3",
                    info="Comma-separated parameters for ? placeholders in query"
                )
                
                with gr.Row():
                    preview_btn = gr.Button("Preview Changes", variant="secondary")
                    execute_btn = gr.Button("Execute Query", variant="primary")
                
                confirm_checkbox = gr.Checkbox(
                    label="I confirm I want to execute this query",
                    info="⚠️ Check this box to enable query execution"
                )
            
            with gr.Column():
                status_output = gr.Textbox(
                    label="Status",
                    interactive=False,
                    lines=3
                )
        
        # Preview section
        gr.Markdown("### Preview of Affected Records")
        preview_output = gr.DataFrame(
            label="Records that would be affected",
            interactive=False
        )
        
        # Safety instructions
        gr.Markdown("""
        ### ⚠️ Safety Instructions:
        
        1. **Always preview first**: Use "Preview Changes" to see what records will be affected
        2. **Use parameters**: Use ? placeholders and the Parameters field for dynamic values
        3. **Test on small sets**: Start with WHERE clauses that limit to a few records
        4. **Backup important data**: Consider backing up tables before major changes
        5. **Demo mode**: Run with `--demo` flag to test without affecting real data
        
        ### Examples:
        ```sql
        UPDATE Students SET Status = 'Active' WHERE StudentID = ?
        DELETE FROM TempTable WHERE CreatedDate < ?
        INSERT INTO AuditLog (Action, Timestamp) VALUES (?, ?)
        ```
        """)
        
        # Event handlers
        preview_btn.click(
            fn=manager.preview_update_query,
            inputs=[query_input, params_input],
            outputs=[status_output, preview_output]
        )
        
        execute_btn.click(
            fn=manager.execute_update_query,
            inputs=[query_input, params_input, confirm_checkbox],
            outputs=[status_output]
        )
    
    return interface


def main():
    """Main function to run the application."""
    logger.info("Starting Database Update Operations")
    
    # Create and launch interface
    interface = create_interface()
    
    # Launch with configuration
    interface.launch(
        server_name="0.0.0.0",
        server_port=7861,  # Different port from daily reports
        share=False,
        show_api=False
    )


if __name__ == "__main__":
    main()