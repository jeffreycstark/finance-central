"""Blacklist Report - Program 4 of finance-central.

Simple report showing all students with debt markers ($$ prefix/suffix) in their names.
Displays student IDs and names in a clean, printable format.
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Any, Optional
import re

# Add parent directory to path for shared modules
sys.path.append(str(Path(__file__).parent.parent.parent))

import gradio as gr
import pandas as pd

from shared.database import LegacyDatabaseManager, DatabaseConnectionError
from shared.utils import setup_logging

# Setup logging
logger = setup_logging(__name__)


class BlacklistReportManager:
    """Manages blacklist reporting operations."""
    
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
    
    def _validate_student_id(self, student_id: str) -> bool:
        """Validate that student ID is 5-digit numeric string.
        
        Args:
            student_id: Student ID to validate
            
        Returns:
            True if valid, False otherwise
        """
        if not student_id:
            return False
        
        # Remove any whitespace
        student_id = student_id.strip()
        
        # Must be exactly 5 digits
        if len(student_id) != 5:
            return False
        
        # Must be all digits
        if not student_id.isdigit():
            return False
        
        return True
    
    def _format_student_id(self, student_id: str) -> str:
        """Format student ID to 5-digit zero-padded string.
        
        Args:
            student_id: Raw student ID
            
        Returns:
            Formatted 5-digit student ID
        """
        student_id = str(student_id).strip()
        
        # If it's already valid, return as-is
        if self._validate_student_id(student_id):
            return student_id
        
        # If it's a number, try to zero-pad to 5 digits
        if student_id.isdigit():
            return student_id.zfill(5)
        
        # Return as-is if we can't format it
        return student_id
    
    def generate_full_blacklist_report(self) -> Tuple[str, pd.DataFrame, str]:
        """Generate a complete report of all blacklisted students.
        
        Returns:
            Tuple of (status_message, results_dataframe, summary_text)
        """
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - generating sample blacklist report")
            return self._generate_demo_blacklist_report()
        
        if not self._initialize_database():
            return "❌ Database connection failed", pd.DataFrame(), ""
        
        try:
            # Query to find all students with debt markers
            query = """
            SELECT DISTINCT
                s.ID as Student_ID,
                s.name as Student_Name,
                rh.name as Receipt_Header_Name,
                CASE 
                    WHEN s.name LIKE '$$ %' AND s.name LIKE '% $$' THEN 'Both prefix and suffix'
                    WHEN s.name LIKE '$$ %' THEN 'Prefix only'
                    WHEN s.name LIKE '% $$' THEN 'Suffix only'
                    ELSE 'Other marker pattern'
                END as Marker_Type,
                CASE 
                    WHEN b.ID IS NOT NULL THEN 'Yes'
                    ELSE 'No'
                END as In_Blocked_Table
            FROM Students s
            LEFT JOIN Receipt_Headers rh ON s.ID = rh.ID
            LEFT JOIN BlockedForNonpayment b ON s.ID = b.ID
            WHERE (
                s.name LIKE '$$ %' OR 
                s.name LIKE '% $$' OR 
                rh.name LIKE '$$ %' OR 
                rh.name LIKE '% $$'
            )
            ORDER BY s.ID
            """
            
            df = self.db_manager.execute_query_to_dataframe(query)
            
            if df.empty:
                status = "✅ No students found with debt markers in the database"
                summary = "🎉 Great news! No students are currently blacklisted."
            else:
                # Generate summary statistics
                total_students = len(df)
                students_in_blocked_table = len(df[df['In_Blocked_Table'] == 'Yes'])
                students_with_prefix = len(df[df['Marker_Type'].str.contains('prefix')])
                students_with_suffix = len(df[df['Marker_Type'].str.contains('suffix')])
                
                status = f"✅ Found {total_students} blacklisted students"
                
                summary = f"""📊 BLACKLIST REPORT SUMMARY
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Total blacklisted students: {total_students}
• In BlockedForNonpayment table: {students_in_blocked_table}
• With $$ prefix: {students_with_prefix}
• With $$ suffix: {students_with_suffix}

🔍 All student IDs are validated as 5-digit numeric format.
📋 This report shows all students who need to pay outstanding debts."""
            
            logger.info(f"Generated blacklist report with {len(df)} students")
            return status, df, summary
            
        except Exception as e:
            logger.error(f"Blacklist report generation failed: {e}")
            return f"❌ Report generation failed: {e}", pd.DataFrame(), ""
    
    def search_specific_student(self, student_id: str) -> Tuple[str, pd.DataFrame]:
        """Search for a specific student by ID.
        
        Args:
            student_id: Student ID to search for
            
        Returns:
            Tuple of (status_message, student_details_dataframe)
        """
        if not student_id or not student_id.strip():
            return "❌ Please enter a student ID", pd.DataFrame()
        
        # Validate and format student ID
        formatted_id = self._format_student_id(student_id)
        
        if not self._validate_student_id(formatted_id):
            return f"❌ Invalid student ID format. Must be 5 digits (e.g., 13101). You entered: '{student_id}'", pd.DataFrame()
        
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - generating sample student search")
            return self._generate_demo_student_search(formatted_id)
        
        if not self._initialize_database():
            return "❌ Database connection failed", pd.DataFrame()
        
        try:
            # Query to find specific student
            query = """
            SELECT 
                s.ID as Student_ID,
                s.name as Student_Name,
                rh.name as Receipt_Header_Name,
                CASE 
                    WHEN s.name LIKE '$$ %' OR s.name LIKE '% $$' THEN 'YES - Has debt markers'
                    ELSE 'NO - Clean'
                END as Student_Has_Markers,
                CASE 
                    WHEN rh.name LIKE '$$ %' OR rh.name LIKE '% $$' THEN 'YES - Has debt markers'
                    ELSE 'NO - Clean'
                END as Receipt_Has_Markers,
                CASE 
                    WHEN b.ID IS NOT NULL THEN 'YES - Currently blocked'
                    ELSE 'NO - Not blocked'
                END as Is_Blocked,
                CASE 
                    WHEN s.name LIKE '$$ %' OR s.name LIKE '% $$' OR rh.name LIKE '$$ %' OR rh.name LIKE '% $$' OR b.ID IS NOT NULL THEN '🔴 ON BLACKLIST'
                    ELSE '✅ NOT ON BLACKLIST'
                END as Blacklist_Status
            FROM Students s
            LEFT JOIN Receipt_Headers rh ON s.ID = rh.ID
            LEFT JOIN BlockedForNonpayment b ON s.ID = b.ID
            WHERE s.ID = ?
            """
            
            df = self.db_manager.execute_query_to_dataframe(query, (formatted_id,))
            
            if df.empty:
                status = f"❌ Student ID '{formatted_id}' not found in database"
            else:
                student_name = df.iloc[0]['Student_Name']
                blacklist_status = df.iloc[0]['Blacklist_Status']
                status = f"✅ Student {formatted_id}: {student_name} - {blacklist_status}"
            
            return status, df
            
        except Exception as e:
            logger.error(f"Student search failed: {e}")
            return f"❌ Search failed: {e}", pd.DataFrame()
    
    def export_blacklist_csv(self) -> Tuple[str, str]:
        """Export blacklist to CSV file.
        
        Returns:
            Tuple of (status_message, file_path)
        """
        try:
            # Get the full blacklist report
            status, df, summary = self.generate_full_blacklist_report()
            
            if df.empty:
                return "❌ No blacklisted students to export", ""
            
            # Create filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"blacklist_report_{timestamp}.csv"
            file_path = Path(__file__).parent.parent.parent / "outputs" / filename
            
            # Export to CSV
            df.to_csv(file_path, index=False)
            
            logger.info(f"Exported blacklist report to {file_path}")
            return f"✅ Exported {len(df)} records to {filename}", str(file_path)
            
        except Exception as e:
            logger.error(f"CSV export failed: {e}")
            return f"❌ Export failed: {e}", ""
    
    def _generate_demo_blacklist_report(self) -> Tuple[str, pd.DataFrame, str]:
        """Generate demo blacklist report data."""
        import random
        
        demo_data = []
        demo_ids = ['13101', '13102', '13456', '13789', '14201', '14305', '15001', '15234']
        
        for student_id in demo_ids:
            marker_types = ['$$ ', ' $$', '$$ ', ' $$']
            marker = random.choice(marker_types)
            
            if random.choice([True, False]):  # Some students have markers on both ends
                name = f"$$ STUDENT NAME {student_id} $$"
                marker_type = "Both prefix and suffix"
            else:
                name = f"{marker}STUDENT NAME {student_id}" if marker == '$$ ' else f"STUDENT NAME {student_id}{marker}"
                marker_type = "Prefix only" if marker == '$$ ' else "Suffix only"
            
            demo_data.append({
                'Student_ID': student_id,
                'Student_Name': name,
                'Receipt_Header_Name': name,
                'Marker_Type': marker_type,
                'In_Blocked_Table': random.choice(['Yes', 'No'])
            })
        
        df = pd.DataFrame(demo_data)
        
        total_students = len(df)
        status = f"🎭 DEMO MODE: Generated {total_students} sample blacklisted students"
        
        summary = f"""📊 DEMO BLACKLIST REPORT SUMMARY
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Total blacklisted students: {total_students}
• This is sample data for demonstration
• Real data will show actual student information
• All student IDs are 5-digit numeric format

🎭 This is DEMO MODE - no real database access."""
        
        return status, df, summary
    
    def _generate_demo_student_search(self, student_id: str) -> Tuple[str, pd.DataFrame]:
        """Generate demo student search data."""
        demo_data = [{
            'Student_ID': student_id,
            'Student_Name': f'$$ STUDENT NAME {student_id} $$',
            'Receipt_Header_Name': f'$$ STUDENT NAME {student_id} $$',
            'Student_Has_Markers': 'YES - Has debt markers',
            'Receipt_Has_Markers': 'YES - Has debt markers',
            'Is_Blocked': 'YES - Currently blocked',
            'Blacklist_Status': '🔴 ON BLACKLIST'
        }]
        
        df = pd.DataFrame(demo_data)
        status = f"🎭 DEMO MODE: Student {student_id} - $$ STUDENT NAME {student_id} $$ - 🔴 ON BLACKLIST"
        return status, df


def create_interface() -> gr.Blocks:
    """Create Gradio interface for blacklist reporting."""
    manager = BlacklistReportManager()
    
    with gr.Blocks(title="Blacklist Report") as interface:
        gr.Markdown("# 📋 Student Blacklist Report")
        gr.Markdown("View all students with debt markers ($$ prefix/suffix) in their names.")
        
        with gr.Tab("Full Blacklist Report"):
            with gr.Row():
                with gr.Column():
                    generate_report_btn = gr.Button("Generate Full Blacklist Report", variant="primary")
                    export_csv_btn = gr.Button("Export to CSV", variant="secondary")
                
                with gr.Column():
                    report_status = gr.Textbox(
                        label="Report Status",
                        interactive=False,
                        lines=2
                    )
            
            report_summary = gr.Textbox(
                label="Report Summary",
                interactive=False,
                lines=8
            )
            
            blacklist_results = gr.DataFrame(
                label="Blacklisted Students",
                interactive=False
            )
        
        with gr.Tab("Search Individual Student"):
            with gr.Row():
                with gr.Column():
                    student_search_input = gr.Textbox(
                        label="Student ID",
                        placeholder="13101",
                        info="Enter 5-digit student ID (e.g., 13101)"
                    )
                    search_student_btn = gr.Button("Search Student", variant="primary")
                
                with gr.Column():
                    search_status = gr.Textbox(
                        label="Search Status",
                        interactive=False,
                        lines=3
                    )
            
            student_details = gr.DataFrame(
                label="Student Details",
                interactive=False
            )
        
        # Instructions
        gr.Markdown("""
        ### Instructions:
        
        **Full Report:**
        - Click "Generate Full Blacklist Report" to see all students with debt markers
        - Use "Export to CSV" to download the report
        
        **Individual Search:**
        - Enter a 5-digit student ID (e.g., 13101)
        - System validates that IDs are numeric and exactly 5 digits
        - Shows detailed status for that specific student
        
        ### Student ID Format:
        - Must be exactly **5 digits**
        - **Numbers only** (no letters)
        - System will zero-pad shorter numbers (e.g., 123 → 00123)
        
        ### Debt Markers:
        - `$$ ` prefix indicates debt
        - ` $$` suffix indicates debt  
        - Students may have both markers
        """)
        
        # Event handlers
        generate_report_btn.click(
            fn=manager.generate_full_blacklist_report,
            inputs=[],
            outputs=[report_status, blacklist_results, report_summary]
        )
        
        search_student_btn.click(
            fn=manager.search_specific_student,
            inputs=[student_search_input],
            outputs=[search_status, student_details]
        )
        
        export_csv_btn.click(
            fn=manager.export_blacklist_csv,
            inputs=[],
            outputs=[report_status, gr.File()]
        )
    
    return interface


def main():
    """Main function to run the application."""
    logger.info("Starting Student Blacklist Report")
    
    # Create and launch interface
    interface = create_interface()
    
    # Launch with configuration
    interface.launch(
        server_name="0.0.0.0",
        server_port=7863,  # Different port from other programs
        share=False,
        show_api=False
    )


if __name__ == "__main__":
    main()