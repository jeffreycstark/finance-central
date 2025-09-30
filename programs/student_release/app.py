"""Student Release from Blacklist - Program 3 of finance-central.

Removes debt markers ($$ prefix/suffix) from student names and cleans up
the BlockedForNonpayment table when students have paid their debts.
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
import openpyxl

from shared.database import LegacyDatabaseManager, DatabaseConnectionError
from shared.utils import setup_logging

# Setup logging
logger = setup_logging(__name__)


class StudentReleaseManager:
    """Manages student release from blacklist operations."""
    
    def __init__(self):
        self.db_manager = None
        self.cached_student_ids = []  # Cache for uploaded IDs
    
    def _initialize_database(self) -> bool:
        """Initialize database connection."""
        try:
            if self.db_manager is None:
                self.db_manager = LegacyDatabaseManager()
            return True
        except DatabaseConnectionError as e:
            logger.error(f"Database initialization failed: {e}")
            return False
    
    def search_blacklisted_students(self, search_term: str) -> Tuple[str, pd.DataFrame]:
        """Search for students with debt markers.
        
        Args:
            search_term: Student ID, name, or partial search term
            
        Returns:
            Tuple of (status_message, results_dataframe)
        """
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - generating sample blacklisted students")
            return self._generate_demo_blacklisted_students(search_term)
        
        if not self._initialize_database():
            return "❌ Database connection failed", pd.DataFrame()
        
        if not search_term or not search_term.strip():
            return "❌ Please enter a search term (Student ID or name)", pd.DataFrame()
        
        try:
            search_term = search_term.strip()
            
            # Query to find students with debt markers
            query = """
            SELECT 
                s.ID,
                s.name as StudentName,
                rh.name as ReceiptHeaderName,
                CASE 
                    WHEN s.name LIKE '%$$%' OR rh.name LIKE '%$$%' THEN 'Yes'
                    ELSE 'No'
                END as HasDebtMarker,
                CASE 
                    WHEN b.ID IS NOT NULL THEN 'Yes'
                    ELSE 'No'
                END as InBlockedTable
            FROM Students s
            LEFT JOIN Receipt_Headers rh ON s.ID = rh.ID
            LEFT JOIN BlockedForNonpayment b ON s.ID = b.ID
            WHERE (
                s.ID LIKE ? OR 
                s.name LIKE ? OR 
                rh.name LIKE ?
            ) AND (
                s.name LIKE '%$$%' OR 
                rh.name LIKE '%$$%' OR
                b.ID IS NOT NULL
            )
            ORDER BY s.ID
            """
            
            search_pattern = f"%{search_term}%"
            params = (search_pattern, search_pattern, search_pattern)
            
            df = self.db_manager.execute_query_to_dataframe(query, params)
            
            if df.empty:
                status = f"No blacklisted students found matching '{search_term}'"
            else:
                status = f"✅ Found {len(df)} blacklisted student records matching '{search_term}'"
            
            return status, df
            
        except Exception as e:
            logger.error(f"Search query failed: {e}")
            return f"❌ Search failed: {e}", pd.DataFrame()
    
    def preview_student_release(self, student_ids: str) -> Tuple[str, pd.DataFrame]:
        """Preview what will happen when releasing students.
        
        Args:
            student_ids: Comma-separated list of student IDs
            
        Returns:
            Tuple of (status_message, preview_dataframe)
        """
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - generating release preview")
            return self._generate_demo_release_preview(student_ids)
        
        if not self._initialize_database():
            return "❌ Database connection failed", pd.DataFrame()
        
        if not student_ids or not student_ids.strip():
            return "❌ Please enter student IDs", pd.DataFrame()
        
        try:
            # Parse student IDs
            ids = [id.strip().strip("'\""for id in student_ids.split(',') if id.strip()]
            if not ids:
                return "❌ No valid student IDs provided", pd.DataFrame()
            
            # Create IN clause for query
            placeholders = ','.join(['?' for _ in ids])
            
            # Query to show current state and what will change
            query = f"""
            SELECT 
                s.ID,
                s.name as Current_Student_Name,
                REPLACE(REPLACE(s.name, '$$ ', ''), ' $$', '') as New_Student_Name,
                rh.name as Current_Receipt_Name,
                REPLACE(REPLACE(rh.name, '$$ ', ''), ' $$', '') as New_Receipt_Name,
                CASE 
                    WHEN b.ID IS NOT NULL THEN 'Will be removed'
                    ELSE 'Not in blocked table'
                END as BlockedStatus
            FROM Students s
            LEFT JOIN Receipt_Headers rh ON s.ID = rh.ID
            LEFT JOIN BlockedForNonpayment b ON s.ID = b.ID
            WHERE s.ID IN ({placeholders})
            ORDER BY s.ID
            """
            
            df = self.db_manager.execute_query_to_dataframe(query, tuple(ids))
            
            if df.empty:
                status = f"❌ No students found with IDs: {', '.join(ids)}"
            else:
                # Count how many will actually be changed
                changes = 0
                for _, row in df.iterrows():
                    if (row['Current_Student_Name'] != row['New_Student_Name'] or 
                        row['Current_Receipt_Name'] != row['New_Receipt_Name'] or
                        row['BlockedStatus'] == 'Will be removed'):
                        changes += 1
                
                status = f"✅ Preview: {len(df)} students found, {changes} will have changes applied"
            
            return status, df
            
        except Exception as e:
            logger.error(f"Preview query failed: {e}")
            return f"❌ Preview failed: {e}", pd.DataFrame()
    
    def release_students_from_blacklist(self, student_ids: str, confirm: bool = False) -> str:
        """Execute the student release operations.
        
        Args:
            student_ids: Comma-separated list of student IDs
            confirm: Whether user has confirmed the operation
            
        Returns:
            Status message with results
        """
        if not confirm:
            return "❌ You must confirm the operation before executing"
        
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - simulating student release")
            return "🎭 DEMO MODE: Student release operations simulated successfully (no actual changes made)"
        
        if not self._initialize_database():
            return "❌ Database connection failed"
        
        if not student_ids or not student_ids.strip():
            return "❌ Please enter student IDs"
        
        try:
            # Parse student IDs
            ids = [id.strip().strip("'\""for id in student_ids.split(',') if id.strip()]
            if not ids:
                return "❌ No valid student IDs provided"
            
            # Create IN clause for queries
            placeholders = ','.join(['?' for _ in ids])
            
            # Execute the release operations in sequence
            results = []
            total_affected = 0
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                
                try:
                    # 1. Update Students table - remove '$$ ' prefix
                    query1 = f"UPDATE Students SET name = REPLACE(name, '$$ ', '') WHERE ID IN ({placeholders})"
                    cursor.execute(query1, tuple(ids))
                    rows1 = cursor.rowcount
                    results.append(f"Students prefix removal: {rows1} rows")
                    total_affected += rows1
                    
                    # 2. Update Students table - remove ' $$' suffix  
                    query2 = f"UPDATE Students SET name = REPLACE(name, ' $$', '') WHERE ID IN ({placeholders})"
                    cursor.execute(query2, tuple(ids))
                    rows2 = cursor.rowcount
                    results.append(f"Students suffix removal: {rows2} rows")
                    total_affected += rows2
                    
                    # 3. Update Receipt_Headers table - remove '$$ ' prefix
                    query3 = f"UPDATE Receipt_Headers SET name = REPLACE(name, '$$ ', '') WHERE ID IN ({placeholders})"
                    cursor.execute(query3, tuple(ids))
                    rows3 = cursor.rowcount
                    results.append(f"Receipt_Headers prefix removal: {rows3} rows")
                    total_affected += rows3
                    
                    # 4. Update Receipt_Headers table - remove ' $$' suffix
                    query4 = f"UPDATE Receipt_Headers SET name = REPLACE(name, ' $$', '') WHERE ID IN ({placeholders})"
                    cursor.execute(query4, tuple(ids))
                    rows4 = cursor.rowcount
                    results.append(f"Receipt_Headers suffix removal: {rows4} rows")
                    total_affected += rows4
                    
                    # 5. Delete from BlockedForNonpayment table
                    query5 = f"DELETE FROM BlockedForNonpayment WHERE ID IN ({placeholders})"
                    cursor.execute(query5, tuple(ids))
                    rows5 = cursor.rowcount
                    results.append(f"BlockedForNonpayment removal: {rows5} rows")
                    total_affected += rows5
                    
                    # Commit all changes
                    conn.commit()
                    
                    logger.info(f"Student release completed for IDs: {', '.join(ids)} - Total affected rows: {total_affected}")
                    
                    result_summary = "\\n".join(results)
                    return f"""✅ Student release completed successfully!

Student IDs processed: {', '.join(ids)}

Details:
{result_summary}

Total rows affected: {total_affected}

Students have been released from blacklist."""
                    
                except Exception as e:
                    conn.rollback()
                    logger.error(f"Student release failed, transaction rolled back: {e}")
                    raise
            
        except Exception as e:
            logger.error(f"Student release operation failed: {e}")
            return f"❌ Release operation failed: {e}"
    
    def verify_student_release(self, student_ids: str) -> Tuple[str, pd.DataFrame]:
        """Verify that students have been properly released.
        
        Args:
            student_ids: Comma-separated list of student IDs
            
        Returns:
            Tuple of (status_message, verification_dataframe)
        """
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - generating verification results")
            return self._generate_demo_verification(student_ids)
        
        if not self._initialize_database():
            return "❌ Database connection failed", pd.DataFrame()
        
        if not student_ids or not student_ids.strip():
            return "❌ Please enter student IDs", pd.DataFrame()
        
        try:
            # Parse student IDs
            ids = [id.strip().strip("'\""for id in student_ids.split(',') if id.strip()]
            if not ids:
                return "❌ No valid student IDs provided", pd.DataFrame()
            
            # Create IN clause for query
            placeholders = ','.join(['?' for _ in ids])
            
            # Query to verify release
            query = f"""
            SELECT 
                s.ID,
                s.name as Student_Name,
                rh.name as Receipt_Header_Name,
                CASE 
                    WHEN s.name LIKE '%$$%' OR rh.name LIKE '%$$%' THEN '❌ Still has markers'
                    ELSE '✅ Clean'
                END as Name_Status,
                CASE 
                    WHEN b.ID IS NOT NULL THEN '❌ Still blocked'
                    ELSE '✅ Not blocked'
                END as Blocked_Status,
                CASE 
                    WHEN (s.name NOT LIKE '%$$%' AND rh.name NOT LIKE '%$$%' AND b.ID IS NULL) THEN '✅ Fully Released'
                    ELSE '❌ Needs attention'
                END as Overall_Status
            FROM Students s
            LEFT JOIN Receipt_Headers rh ON s.ID = rh.ID
            LEFT JOIN BlockedForNonpayment b ON s.ID = b.ID
            WHERE s.ID IN ({placeholders})
            ORDER BY s.ID
            """
            
            df = self.db_manager.execute_query_to_dataframe(query, tuple(ids))
            
            if df.empty:
                status = f"❌ No students found with IDs: {', '.join(ids)}"
            else:
                fully_released = len(df[df['Overall_Status'] == '✅ Fully Released'])
                status = f"✅ Verification complete: {fully_released}/{len(df)} students fully released"
            
            return status, df
            
        except Exception as e:
            logger.error(f"Verification query failed: {e}")
            return f"❌ Verification failed: {e}", pd.DataFrame()
    
    def process_file_upload(self, file_path: str) -> Tuple[str, str]:
        """Process uploaded CSV/Excel file to extract student IDs.
        
        Args:
            file_path: Path to uploaded file
            
        Returns:
            Tuple of (status_message, extracted_ids_as_string)
        """
        if not file_path:
            return "❌ No file uploaded", ""
        
        try:
            # Determine file type and read accordingly
            if file_path.lower().endswith('.csv'):
                df = pd.read_csv(file_path)
            elif file_path.lower().endswith(('.xlsx', '.xls')):
                df = pd.read_excel(file_path)
            else:
                return "❌ Unsupported file format. Please use CSV or Excel files.", ""
            
            if df.empty:
                return "❌ File is empty", ""
            
            # Extract student IDs from first column
            first_column = df.iloc[:, 0]
            
            # Convert to string and clean up
            student_ids = []
            for value in first_column:
                if pd.notna(value):
                    # Convert to string and clean
                    id_str = str(value).strip()
                    # Remove any decimal points if it's a number (Excel sometimes adds .0)
                    if id_str.endswith('.0'):
                        id_str = id_str[:-2]
                    if id_str:
                        student_ids.append(id_str)
            
            if not student_ids:
                return "❌ No valid student IDs found in first column", ""
            
            # Cache the IDs and return as comma-separated string
            self.cached_student_ids = student_ids
            ids_string = ', '.join(student_ids)
            
            return f"✅ Extracted {len(student_ids)} student IDs from file", ids_string
            
        except Exception as e:
            logger.error(f"File processing failed: {e}")
            return f"❌ Error processing file: {e}", ""
    
    def confirm_student_details(self, student_id: str) -> Tuple[str, pd.DataFrame]:
        """Show student details for confirmation before release.
        
        Args:
            student_id: Single student ID to confirm
            
        Returns:
            Tuple of (status_message, student_details_dataframe)
        """
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - generating sample student details")
            return self._generate_demo_student_confirmation(student_id)
        
        if not self._initialize_database():
            return "❌ Database connection failed", pd.DataFrame()
        
        if not student_id or not student_id.strip():
            return "❌ Please enter a student ID", pd.DataFrame()
        
        try:
            student_id = student_id.strip().strip("'\"")
            
            # Query to get detailed student information
            query = """
            SELECT 
                s.ID,
                s.name as Current_Student_Name,
                REPLACE(REPLACE(s.name, '$$ ', ''), ' $$', '') as New_Student_Name,
                rh.name as Current_Receipt_Name,
                REPLACE(REPLACE(rh.name, '$$ ', ''), ' $$', '') as New_Receipt_Name,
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
                    WHEN s.name LIKE '$$ %' OR s.name LIKE '% $$' OR rh.name LIKE '$$ %' OR rh.name LIKE '% $$' OR b.ID IS NOT NULL THEN 'NEEDS RELEASE'
                    ELSE 'ALREADY CLEAN'
                END as Action_Needed
            FROM Students s
            LEFT JOIN Receipt_Headers rh ON s.ID = rh.ID
            LEFT JOIN BlockedForNonpayment b ON s.ID = b.ID
            WHERE s.ID = ?
            """
            
            df = self.db_manager.execute_query_to_dataframe(query, (student_id,))
            
            if df.empty:
                status = f"❌ Student ID '{student_id}' not found in database"
            else:
                student_name = df.iloc[0]['Current_Student_Name']
                action_needed = df.iloc[0]['Action_Needed']
                status = f"✅ Student found: {student_name} - {action_needed}"
            
            return status, df
            
        except Exception as e:
            logger.error(f"Student confirmation query failed: {e}")
            return f"❌ Lookup failed: {e}", pd.DataFrame()
    
    def release_single_student(self, student_id: str, confirm: bool = False) -> str:
        """Release a single student after confirmation.
        
        Args:
            student_id: Student ID to release
            confirm: Whether user has confirmed the operation
            
        Returns:
            Status message with results
        """
        if not confirm:
            return "❌ You must confirm this is the correct student before releasing"
        
        # Use the existing release method but for a single student
        return self.release_students_from_blacklist(student_id, confirm)
    
    def release_students_with_transaction_safety(self, student_ids: str, confirm: bool = False) -> str:
        """Execute student release with full transaction safety and rollback capability.
        
        This method provides enhanced safety for bulk operations by:
        1. Starting an explicit transaction
        2. Performing all operations in sequence
        3. Providing detailed progress reporting
        4. Rolling back completely if ANY operation fails
        
        Args:
            student_ids: Comma-separated list of student IDs
            confirm: Whether user has confirmed the operation
            
        Returns:
            Status message with detailed results
        """
        if not confirm:
            return "❌ You must confirm the operation before executing"
        
        # Check if we're in demo mode
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - simulating transaction-safe release")
            return "🎭 DEMO MODE: Transaction-safe student release simulated successfully (no actual changes made)"
        
        if not self._initialize_database():
            return "❌ Database connection failed"
        
        if not student_ids or not student_ids.strip():
            return "❌ Please enter student IDs"
        
        try:
            # Parse student IDs
            ids = [id.strip().strip("'\""for id in student_ids.split(',') if id.strip()]
            if not ids:
                return "❌ No valid student IDs provided"
            
            logger.info(f"Starting transaction-safe bulk release for {len(ids)} students: {', '.join(ids)}")
            
            # Use explicit transaction control
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                operation_log = []
                
                try:
                    # Begin explicit transaction
                    conn.autocommit = False
                    operation_log.append("✅ Transaction started")
                    
                    total_affected = 0
                    
                    # Create IN clause for all queries
                    placeholders = ','.join(['?' for _ in ids])
                    params = tuple(ids)
                    
                    # Operation 1: Update Students table - remove '$$ ' prefix
                    query1 = f"UPDATE Students SET name = REPLACE(name, '$$ ', '') WHERE ID IN ({placeholders})"
                    cursor.execute(query1, params)
                    rows1 = cursor.rowcount
                    total_affected += rows1
                    operation_log.append(f"✅ Students prefix removal: {rows1} rows updated")
                    
                    # Operation 2: Update Students table - remove ' $$' suffix
                    query2 = f"UPDATE Students SET name = REPLACE(name, ' $$', '') WHERE ID IN ({placeholders})"
                    cursor.execute(query2, params)
                    rows2 = cursor.rowcount
                    total_affected += rows2
                    operation_log.append(f"✅ Students suffix removal: {rows2} rows updated")
                    
                    # Operation 3: Update Receipt_Headers table - remove '$$ ' prefix
                    query3 = f"UPDATE Receipt_Headers SET name = REPLACE(name, '$$ ', '') WHERE ID IN ({placeholders})"
                    cursor.execute(query3, params)
                    rows3 = cursor.rowcount
                    total_affected += rows3
                    operation_log.append(f"✅ Receipt_Headers prefix removal: {rows3} rows updated")
                    
                    # Operation 4: Update Receipt_Headers table - remove ' $$' suffix
                    query4 = f"UPDATE Receipt_Headers SET name = REPLACE(name, ' $$', '') WHERE ID IN ({placeholders})"
                    cursor.execute(query4, params)
                    rows4 = cursor.rowcount
                    total_affected += rows4
                    operation_log.append(f"✅ Receipt_Headers suffix removal: {rows4} rows updated")
                    
                    # Operation 5: Delete from BlockedForNonpayment table
                    query5 = f"DELETE FROM BlockedForNonpayment WHERE ID IN ({placeholders})"
                    cursor.execute(query5, params)
                    rows5 = cursor.rowcount
                    total_affected += rows5
                    operation_log.append(f"✅ BlockedForNonpayment removal: {rows5} rows deleted")
                    
                    # All operations successful - commit the transaction
                    conn.commit()
                    operation_log.append("✅ ALL OPERATIONS COMMITTED SUCCESSFULLY")
                    
                    logger.info(f"Transaction-safe bulk release completed successfully for {len(ids)} students")
                    
                    # Format the detailed response
                    log_summary = "\n".join(operation_log)
                    return f"""🎉 BULK STUDENT RELEASE COMPLETED SUCCESSFULLY!

📊 Summary:
• Students processed: {len(ids)} ({', '.join(ids)})
• Total database rows affected: {total_affected}
• All operations completed in a single transaction

📝 Detailed Log:
{log_summary}

✅ All students have been released from blacklist.
💾 Changes have been permanently saved to database."""
                    
                except Exception as e:
                    # Something went wrong - rollback the entire transaction
                    conn.rollback()
                    operation_log.append(f"❌ ERROR OCCURRED: {str(e)}")
                    operation_log.append("🔄 ENTIRE TRANSACTION ROLLED BACK - NO CHANGES MADE")
                    
                    logger.error(f"Bulk release failed, entire transaction rolled back: {e}")
                    
                    log_summary = "\n".join(operation_log)
                    return f"""❌ BULK RELEASE FAILED - NO CHANGES MADE

⚠️ An error occurred during the operation:
{str(e)}

🔄 TRANSACTION ROLLBACK:
All operations have been rolled back. The database is in its original state.
No student records were modified.

📝 Operation Log:
{log_summary}"""
                
                finally:
                    # Ensure autocommit is restored
                    conn.autocommit = True
                    cursor.close()
            
        except Exception as e:
            logger.error(f"Critical error in transaction-safe release: {e}")
            return f"❌ Critical error: {e}\n\n🔄 No database changes were made."
    
    def _generate_demo_blacklisted_students(self, search_term: str) -> Tuple[str, pd.DataFrame]:
        """Generate demo blacklisted students data."""
        import random
        
        demo_data = []
        ids = ['13101', '13102', '13103', '13456', '13789']
        
        for student_id in ids:
            if search_term.lower() in student_id or search_term == '':
                marker_type = random.choice(['$$ ', ' $$', '$$ ', ' $$'])
                demo_data.append({
                    'ID': student_id,
                    'StudentName': f'{marker_type}Student Name {student_id}',
                    'ReceiptHeaderName': f'{marker_type}Student Name {student_id}',
                    'HasDebtMarker': 'Yes',
                    'InBlockedTable': random.choice(['Yes', 'No'])
                })
        
        df = pd.DataFrame(demo_data)
        status = f"🎭 DEMO MODE: {len(df)} sample blacklisted students"
        return status, df
    
    def _generate_demo_release_preview(self, student_ids: str) -> Tuple[str, pd.DataFrame]:
        """Generate demo release preview data."""
        ids = [id.strip().strip("'\"") for id in student_ids.split(',') if id.strip()]
        
        demo_data = []
        for student_id in ids[:5]:  # Limit to 5 for demo
            demo_data.append({
                'ID': student_id,
                'Current_Student_Name': f'$$ Student Name {student_id}',
                'New_Student_Name': f'Student Name {student_id}',
                'Current_Receipt_Name': f'$$ Student Name {student_id}',
                'New_Receipt_Name': f'Student Name {student_id}',
                'BlockedStatus': 'Will be removed'
            })
        
        df = pd.DataFrame(demo_data)
        status = f"🎭 DEMO MODE: Preview for {len(df)} students"
        return status, df
    
    def _generate_demo_verification(self, student_ids: str) -> Tuple[str, pd.DataFrame]:
        """Generate demo verification data."""
        ids = [id.strip().strip("'\"") for id in student_ids.split(',') if id.strip()]
        
        demo_data = []
        for student_id in ids[:5]:  # Limit to 5 for demo
            demo_data.append({
                'ID': student_id,
                'Student_Name': f'Student Name {student_id}',
                'Receipt_Header_Name': f'Student Name {student_id}',
                'Name_Status': '✅ Clean',
                'Blocked_Status': '✅ Not blocked',
                'Overall_Status': '✅ Fully Released'
            })
        
        df = pd.DataFrame(demo_data)
        status = f"🎭 DEMO MODE: {len(df)} students verified as released"
        return status, df
    
    def _generate_demo_student_confirmation(self, student_id: str) -> Tuple[str, pd.DataFrame]:
        """Generate demo student confirmation data."""
        student_id = student_id.strip().strip("'\"")
        
        demo_data = [{
            'ID': student_id,
            'Current_Student_Name': f'$$ STUDENT NAME {student_id} $$',
            'New_Student_Name': f'STUDENT NAME {student_id}',
            'Current_Receipt_Name': f'$$ STUDENT NAME {student_id} $$',
            'New_Receipt_Name': f'STUDENT NAME {student_id}',
            'Student_Has_Markers': 'YES - Has debt markers',
            'Receipt_Has_Markers': 'YES - Has debt markers',
            'Is_Blocked': 'YES - Currently blocked',
            'Action_Needed': 'NEEDS RELEASE'
        }]
        
        df = pd.DataFrame(demo_data)
        status = f"✅ Student found: $$ STUDENT NAME {student_id} $$ - NEEDS RELEASE"
        return status, df


def create_interface() -> gr.Blocks:
    """Create Gradio interface for student release operations."""
    manager = StudentReleaseManager()
    
    with gr.Blocks(title="Student Release from Blacklist") as interface:
        gr.Markdown("# Student Release from Blacklist")
        gr.Markdown("Remove debt markers ($$ prefix/suffix) from student names and unblock students who have paid their debts.")
        
        with gr.Tab("Search Blacklisted Students"):
            with gr.Row():
                with gr.Column():
                    search_input = gr.Textbox(
                        label="Search Term",
                        placeholder="Enter Student ID or name (e.g., 13101)",
                        info="Search for students with debt markers"
                    )
                    search_btn = gr.Button("Search", variant="primary")
                
                with gr.Column():
                    search_status = gr.Textbox(
                        label="Search Status",
                        interactive=False,
                        lines=2
                    )
            
            search_results = gr.DataFrame(
                label="Blacklisted Students Found",
                interactive=False
            )
        
        with gr.Tab("Single Student Release"):
            gr.Markdown("### 👥 Release Individual Student")
            gr.Markdown("Enter a single student ID to confirm their details before release.")
            
            with gr.Row():
                with gr.Column():
                    single_student_id = gr.Textbox(
                        label="Student ID",
                        placeholder="13101",
                        info="Enter a single student ID to look up"
                    )
                    
                    confirm_student_btn = gr.Button("Confirm Student Details", variant="secondary")
                    
                    release_single_btn = gr.Button("Release This Student", variant="primary")
                    
                    confirm_single_release = gr.Checkbox(
                        label="This is the correct student - proceed with release",
                        info="⚠️ Check this after confirming student details"
                    )
                
                with gr.Column():
                    single_student_status = gr.Textbox(
                        label="Status",
                        interactive=False,
                        lines=3
                    )
            
            single_student_details = gr.DataFrame(
                label="Student Details for Confirmation",
                interactive=False
            )
        
        with gr.Tab("Bulk Release"):
            gr.Markdown("### 📄 Bulk Student Release")
            gr.Markdown("Upload a file or enter multiple student IDs for bulk processing.")
            
            with gr.Row():
                with gr.Column():
                    gr.Markdown("**Option 1: Upload File**")
                    file_upload = gr.File(
                        label="Upload CSV or Excel File",
                        file_types=[".csv", ".xlsx", ".xls"]
                    )
                    gr.Markdown("*Student IDs should be in the first column*")
                    process_file_btn = gr.Button("Extract IDs from File", variant="secondary")
                    
                    gr.Markdown("**Option 2: Manual Entry**")
                    bulk_student_ids = gr.Textbox(
                        label="Student IDs for Bulk Release",
                        placeholder="13101, 13102, 13103",
                        info="Comma-separated list of student IDs",
                        lines=5
                    )
                    
                    with gr.Row():
                        bulk_preview_btn = gr.Button("Preview Bulk Release", variant="secondary")
                        bulk_release_btn = gr.Button("Release All Students", variant="primary")
                    
                    confirm_bulk_release = gr.Checkbox(
                        label="I confirm I want to release ALL these students from blacklist",
                        info="⚠️ This will process multiple students at once"
                    )
                
                with gr.Column():
                    bulk_status = gr.Textbox(
                        label="Status",
                        interactive=False,
                        lines=6
                    )
            
            bulk_preview_results = gr.DataFrame(
                label="Bulk Release Preview - Changes to be Made",
                interactive=False
            )
        
        with gr.Tab("Verify Release"):
            with gr.Row():
                with gr.Column():
                    verify_ids_input = gr.Textbox(
                        label="Student IDs to Verify",
                        placeholder="13101, 13102, 13103",
                        info="Comma-separated list of student IDs to verify"
                    )
                    verify_btn = gr.Button("Verify Release", variant="primary")
                
                with gr.Column():
                    verify_status = gr.Textbox(
                        label="Verification Status",
                        interactive=False,
                        lines=3
                    )
            
            verify_results = gr.DataFrame(
                label="Verification Results",
                interactive=False
            )
        
        # Instructions
        gr.Markdown("""
        ### Instructions:
        
        **For Single Student:**
        1. Enter student ID → Confirm details → Release
        
        **For Multiple Students:**
        1. Upload CSV/Excel file OR enter IDs manually
        2. Preview ALL students at once
        3. Confirm all details are correct
        4. Execute batch release
        
        ### What this tool does:
        - Removes '$$ ' prefix and ' $$' suffix from student names
        - Updates both Students and Receipt_Headers tables  
        - Removes records from BlockedForNonpayment table
        
        ### File Format:
        - CSV or Excel files supported
        - Student IDs should be in the **first column**
        - Other columns are ignored
        """)
        
        # Event handlers
        # Search tab
        search_btn.click(
            fn=manager.search_blacklisted_students,
            inputs=[search_input],
            outputs=[search_status, search_results]
        )
        
        # Single student tab
        confirm_student_btn.click(
            fn=manager.confirm_student_details,
            inputs=[single_student_id],
            outputs=[single_student_status, single_student_details]
        )
        
        release_single_btn.click(
            fn=manager.release_single_student,
            inputs=[single_student_id, confirm_single_release],
            outputs=[single_student_status]
        )
        
        # Bulk release tab
        process_file_btn.click(
            fn=manager.process_file_upload,
            inputs=[file_upload],
            outputs=[bulk_status, bulk_student_ids]
        )
        
        bulk_preview_btn.click(
            fn=manager.preview_student_release,
            inputs=[bulk_student_ids],
            outputs=[bulk_status, bulk_preview_results]
        )
        
        bulk_release_btn.click(
            fn=manager.release_students_with_transaction_safety,
            inputs=[bulk_student_ids, confirm_bulk_release],
            outputs=[bulk_status]
        )
        
        # Verify tab
        verify_btn.click(
            fn=manager.verify_student_release,
            inputs=[verify_ids_input],
            outputs=[verify_status, verify_results]
        )
    
    return interface


def main():
    """Main function to run the application."""
    logger.info("Starting Student Release from Blacklist")
    
    # Create and launch interface
    interface = create_interface()
    
    # Launch with configuration
    interface.launch(
        server_name="0.0.0.0",
        server_port=7862,  # Different port from other programs
        share=False,
        show_api=False
    )


if __name__ == "__main__":
    main()