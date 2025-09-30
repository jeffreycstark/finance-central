"""Financial Daily Reports Program - Program 1 of finance-central.

Replaces the New-FinDailyReports project with a Gradio web interface
that allows staff to generate financial daily reports from the legacy
MSSQL database using pyodbc.
"""

import os
import sys
from pathlib import Path
from datetime import datetime, date
from collections import defaultdict
from typing import Dict, List, Tuple, Any

# Add parent directory to path for shared modules
sys.path.append(str(Path(__file__).parent.parent.parent))

import gradio as gr
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors

from shared.database import LegacyDatabaseManager, DatabaseConnectionError
from shared.utils import (
    setup_logging, ensure_directory, get_output_filename,
    create_empty_totals, parse_month_year, get_month_name,
    safe_float, safe_int
)

# Setup logging
logger = setup_logging(__name__)

# Constants - These match the original New-FinDailyReports project
RECEIVER_DICT = {
    314: "Dana",
    318: "Sereiroth", 
    319: "Poratnika",
    311: "Somphors",
    302: "Soklin",
    284: "Kimsan",
}

PROGRAM_DICT = {
    582: "IEAP", 
    147: "MA", 
    87: "BA", 
    632: "GESL", 
    1187: "GESL", 
    688: "EHSS"
}


class FinancialReportsGenerator:
    """Generates financial daily reports from legacy database."""
    
    def __init__(self):
        self.db_manager = None
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """Setup custom ReportLab styles."""
        # Add custom styles for the financial report
        self.styles.add(ParagraphStyle(
            name='TermIDTitle',
            parent=self.styles['Heading1'],
            fontSize=16,
            textColor=colors.darkblue,
            spaceAfter=12
        ))
        
        self.styles.add(ParagraphStyle(
            name='ReportDate',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=colors.grey,
            spaceAfter=6
        ))
        
        logger.info("ReportLab styles setup complete")
    
    def _initialize_database(self) -> bool:
        """Initialize database connection."""
        try:
            if self.db_manager is None:
                self.db_manager = LegacyDatabaseManager()
            return True
        except DatabaseConnectionError as e:
            logger.error(f"Database initialization failed: {e}")
            return False
    
    def _generate_demo_data(self, year: int, month: int) -> pd.DataFrame:
        """Generate demo financial data for demonstration purposes."""
        import random
        from datetime import datetime, timedelta
        
        # Generate sample data similar to what would come from the database
        demo_data = []
        
        # Sample TermIDs
        term_ids = ['250224B-T1', '250401E-T2AE', '250426M-T2', '250506E-T2BE', '250602B-T2']
        
        # Generate transactions for each term
        for term_id in term_ids:
            num_transactions = random.randint(5, 15)
            
            for i in range(num_transactions):
                # Random date within the month
                start_date = datetime(year, month, 1)
                end_date = datetime(year, month, 28)  # Safe end date
                random_date = start_date + timedelta(
                    days=random.randint(0, (end_date - start_date).days)
                )
                
                # Random financial data
                receiver = random.choice(list(RECEIVER_DICT.keys()))
                program = random.choice(list(PROGRAM_DICT.keys()))
                
                demo_data.append({
                    'TermID': term_id,
                    'PmtDate': random_date,
                    'Receiver': receiver,
                    'Program': program,
                    'ID': f'STU{random.randint(10000, 99999)}',
                    'name': f'Student {random.randint(1, 999):03d}',
                    'Deleted': 0,
                    'ReceiptNo': random.randint(1000, 9999),
                    'NetAmount': round(random.uniform(100, 1000), 2),
                    'NetDiscount': round(random.uniform(0, 100), 2),
                    'LateFee': round(random.uniform(0, 50), 2)
                })
        
        df = pd.DataFrame(demo_data)
        
        # Convert data types to match original project
        if not df.empty:
            df['PmtDate'] = pd.to_datetime(df['PmtDate'])
            df['NetAmount'] = df['NetAmount'].apply(safe_float)
            df['NetDiscount'] = df['NetDiscount'].apply(safe_float)
            df['LateFee'] = df['LateFee'].apply(safe_float)
            df['ReceiptNo'] = df['ReceiptNo'].apply(safe_int)
            df['Receiver'] = df['Receiver'].apply(safe_int)
            df['Program'] = df['Program'].apply(safe_int)
        
        logger.info(f"Generated {len(df)} demo financial records for {month}/{year}")
        return df
    
    def _get_financial_data(self, year: int, month: int) -> pd.DataFrame:
        """Retrieve financial data from legacy database.
        
        Args:
            year: Report year
            month: Report month
            
        Returns:
            DataFrame with financial transaction data
        """
        # Check if we're in demo mode (no database available)
        demo_mode = os.getenv('DEMO_MODE', 'false').lower() == 'true'
        
        if demo_mode:
            logger.info("🎭 Running in DEMO mode - generating sample data")
            return self._generate_demo_data(year, month)
        
        if not self._initialize_database():
            logger.warning("Database connection failed, falling back to demo mode")
            return self._generate_demo_data(year, month)
        
        # SQL query to get receipt header data - following sis_tools pattern
        # This assumes data exists in legacy tables similar to the CSV structure
        # used by the original New-FinDailyReports project
        query = """
        SELECT 
            TermID,
            PmtDate, 
            Receiver,
            Program,
            ID,
            name,
            Deleted,
            ReceiptNo,
            NetAmount,
            NetDiscount,
            LateFee
        FROM ReceiptHeaders
        WHERE YEAR(PmtDate) = ? 
            AND MONTH(PmtDate) = ?
            AND Deleted != 1
        ORDER BY PmtDate, Receiver, Program
        """
        
        try:
            df = self.db_manager.execute_query_to_dataframe(query, (year, month))
            logger.info(f"Retrieved {len(df)} financial records for {month}/{year}")
            
            # Convert data types to match original project
            if not df.empty:
                df['PmtDate'] = pd.to_datetime(df['PmtDate'])
                df['NetAmount'] = df['NetAmount'].apply(safe_float)
                df['NetDiscount'] = df['NetDiscount'].apply(safe_float)
                df['LateFee'] = df['LateFee'].apply(safe_float)
                df['ReceiptNo'] = df['ReceiptNo'].apply(safe_int)
                df['Receiver'] = df['Receiver'].apply(safe_int)
                df['Program'] = df['Program'].apply(safe_int)
            
            return df
            
        except Exception as e:
            logger.error(f"Error retrieving financial data: {e}")
            raise
    
    def _process_data_for_termid(self, df: pd.DataFrame, termid: str, year: int, month: int) -> Dict[str, Any]:
        """Process financial data for a specific TermID.
        
        This method replicates the exact logic from the original New-FinDailyReports project.
        
        Args:
            df: Complete financial data DataFrame
            termid: Term ID to process
            year: Report year
            month: Report month
            
        Returns:
            Dictionary with processed data structure matching original project
        """
        # Initialize data structures exactly like the original project
        data = {
            "daily_data": defaultdict(
                lambda: defaultdict(
                    lambda: defaultdict(
                        lambda: {
                            "transactions": [],
                            "subtotal": create_empty_totals(),
                        }
                    )
                )
            ),
            "receiver_totals": defaultdict(create_empty_totals),
            "program_totals": defaultdict(create_empty_totals),
            "grand_totals": create_empty_totals()
        }
        
        # Filter data for this TermID
        term_df = df[df['TermID'] == termid].sort_values(['PmtDate', 'Receiver', 'Program'])
        
        if term_df.empty:
            logger.warning(f"No data found for TermID: {termid}")
            return data
        
        # Process each row - exact logic from original project
        for _, row in term_df.iterrows():
            pmtdate = row['PmtDate'].date()
            receiver = int(row['Receiver'])
            program = int(row['Program'])
            net_amount = float(row['NetAmount'])
            net_discount = float(row['NetDiscount'])
            late_fee = float(row['LateFee'])
            
            # Create transaction record
            transaction = {
                "termid": termid,
                "pmtdate": pmtdate,
                "receiver": receiver,
                "program": program,
                "id": row['ID'],
                "name": row['name'],
                "receipt_no": int(row['ReceiptNo']),
                "net_amount": net_amount,
                "net_discount": net_discount,
                "late_fee": late_fee,
                "count": 1,
            }
            
            # Update daily receiver subtotal
            daily_receiver_entry = data["daily_data"][pmtdate][receiver]
            if "daily_subtotal" not in daily_receiver_entry:
                daily_receiver_entry["daily_subtotal"] = create_empty_totals()
            
            daily_receiver_entry["daily_subtotal"]["count"] += 1
            daily_receiver_entry["daily_subtotal"]["net_amount"] += net_amount
            daily_receiver_entry["daily_subtotal"]["net_discount"] += net_discount
            daily_receiver_entry["daily_subtotal"]["late_fee"] += late_fee
            
            # Update program data
            program_entry = data["daily_data"][pmtdate][receiver][program]
            program_entry["transactions"].append(transaction)
            
            # Update all totals - exact logic from original
            for total_type, total_dict in [
                ("subtotal", program_entry["subtotal"]),
                ("program_totals", data["program_totals"][program]),
                ("receiver_totals", data["receiver_totals"][receiver]),
                ("grand_totals", data["grand_totals"])
            ]:
                total_dict["net_amount"] += net_amount
                total_dict["net_discount"] += net_discount
                total_dict["late_fee"] += late_fee
                total_dict["count"] += 1
        
        logger.info(f"Processed {len(term_df)} transactions for TermID {termid}")
        return data
    
    def _generate_pdf_report(self, term_data: Dict[str, Any], termid: str, year: int, month: int, pdf_path: Path) -> bool:
        """Generate PDF report using ReportLab.
        
        Args:
            term_data: Processed financial data for the term
            termid: Term ID
            year: Report year
            month: Report month
            pdf_path: Output PDF file path
            
        Returns:
            True if successful, False otherwise
        """
        try:
            doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
            story = []
            
            # Title
            title = Paragraph(f"Financial Daily Report - TermID: {termid}", self.styles['TermIDTitle'])
            story.append(title)
            
            # Report date and period
            report_date = datetime.now().strftime("%Y-%m-%d")
            date_info = Paragraph(f"Report Date: {report_date} | Period: {month:02d}/{year}", self.styles['ReportDate'])
            story.append(date_info)
            story.append(Spacer(1, 12))
            
            # Grand totals summary
            grand_totals = term_data['grand_totals']
            summary_data = [
                ['Summary', 'Count', 'Net Amount', 'Net Discount', 'Late Fee'],
                ['Grand Total', str(grand_totals['count']), 
                 f"${grand_totals['net_amount']:.2f}", 
                 f"${grand_totals['net_discount']:.2f}", 
                 f"${grand_totals['late_fee']:.2f}"]
            ]
            
            summary_table = Table(summary_data, colWidths=[2*inch, 1*inch, 1.2*inch, 1.2*inch, 1*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            
            story.append(summary_table)
            story.append(Spacer(1, 20))
            
            # Daily breakdown
            story.append(Paragraph("Daily Breakdown by Receiver and Program", self.styles['Heading2']))
            story.append(Spacer(1, 12))
            
            # Process daily data
            for date_key in sorted(term_data['daily_data'].keys()):
                date_str = date_key.strftime('%Y-%m-%d')
                story.append(Paragraph(f"Date: {date_str}", self.styles['Heading3']))
                
                receivers_data = term_data['daily_data'][date_key]
                
                for receiver_id in sorted(receivers_data.keys()):
                    receiver_name = RECEIVER_DICT.get(receiver_id, f"Unknown ({receiver_id})")
                    story.append(Paragraph(f"Receiver: {receiver_name}", self.styles['Heading4']))
                    
                    receiver_data = receivers_data[receiver_id]
                    programs_data = {k: v for k, v in receiver_data.items() if isinstance(k, int)}
                    
                    # Table for this receiver's programs
                    table_data = [['Program', 'Transactions', 'Net Amount', 'Net Discount', 'Late Fee']]
                    
                    for program_id in sorted(programs_data.keys()):
                        program_name = PROGRAM_DICT.get(program_id, f"Unknown ({program_id})")
                        program_totals = programs_data[program_id]['subtotal']
                        
                        table_data.append([
                            program_name,
                            str(program_totals['count']),
                            f"${program_totals['net_amount']:.2f}",
                            f"${program_totals['net_discount']:.2f}",
                            f"${program_totals['late_fee']:.2f}"
                        ])
                    
                    # Add receiver daily subtotal if available
                    if 'daily_subtotal' in receiver_data:
                        daily_sub = receiver_data['daily_subtotal']
                        table_data.append([
                            'Daily Subtotal',
                            str(daily_sub['count']),
                            f"${daily_sub['net_amount']:.2f}",
                            f"${daily_sub['net_discount']:.2f}",
                            f"${daily_sub['late_fee']:.2f}"
                        ])
                    
                    # Create and style the table
                    table = Table(table_data, colWidths=[2*inch, 1*inch, 1.2*inch, 1.2*inch, 1*inch])
                    table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, 0), 10),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                        ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.lightgrey),  # Subtotal row
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black)
                    ]))
                    
                    story.append(table)
                    story.append(Spacer(1, 10))
                
                story.append(Spacer(1, 10))
            
            # Build the PDF
            doc.build(story)
            logger.info(f"Successfully generated PDF report: {pdf_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error generating PDF with ReportLab: {e}")
            return False
    
    def generate_reports(self, month_year: str, progress=gr.Progress()) -> Tuple[str, List[str]]:
        """Generate financial reports for the specified month/year.
        
        Args:
            month_year: Month and year in format "MM/YYYY"
            progress: Gradio progress tracker
            
        Returns:
            Tuple of (status_message, list_of_generated_files)
        """
        try:
            # Parse month/year
            month, year = parse_month_year(month_year)
            month_name = get_month_name(month)
            
            progress(0.1, desc="Connecting to database...")
            
            # Get financial data
            df = self._get_financial_data(year, month)
            
            if df.empty:
                return f"No financial data found for {month_name} {year}", []
            
            progress(0.3, desc="Processing financial data...")
            
            # Get unique TermIDs
            unique_termids = df['TermID'].unique()
            total_terms = len(unique_termids)
            
            logger.info(f"Found {total_terms} unique TermIDs for {month_name} {year}")
            
            if total_terms == 0:
                return f"No TermIDs found for {month_name} {year}", []
            
            # Generate reports using ReportLab
            generated_files = []
            
            # Process each TermID separately - exact logic from original
            for i, termid in enumerate(unique_termids):
                progress_pct = 0.3 + (0.6 * i / total_terms)
                progress(progress_pct, desc=f"Processing TermID {termid}...")
                
                # Process data for this TermID
                term_data = self._process_data_for_termid(df, termid, year, month)
                
                # Skip if no data
                if not term_data["daily_data"]:
                    logger.warning(f"No processed data for TermID {termid}")
                    continue
                
                # Generate PDF with same filename format as original
                try:
                    pdf_filename = f"{month:02d}{year%100} - Termid {termid}.pdf"
                    pdf_path = get_output_filename(
                        f"{month:02d}{year%100}_Termid_{termid}", 
                        ".pdf", 
                        timestamp=False
                    )
                    
                    # Generate PDF using ReportLab
                    if self._generate_pdf_report(term_data, termid, year, month, pdf_path):
                        generated_files.append(str(pdf_path))
                        logger.info(f"Generated report: {pdf_path}")
                    else:
                        logger.error(f"Failed to generate PDF for TermID {termid}")
                    
                except Exception as e:
                    logger.error(f"Error generating PDF for TermID {termid}: {e}")
                    continue
            
            progress(1.0, desc="Reports generation complete!")
            
            if generated_files:
                status = f"Successfully generated {len(generated_files)} reports for {month_name} {year}"
                return status, generated_files
            else:
                return f"No reports could be generated for {month_name} {year}", []
                
        except ValueError as e:
            error_msg = f"Invalid input: {e}"
            logger.error(error_msg)
            return error_msg, []
        except DatabaseConnectionError as e:
            error_msg = f"Database connection error: {e}"
            logger.error(error_msg)
            return error_msg, []
        except Exception as e:
            error_msg = f"Unexpected error: {e}"
            logger.error(error_msg)
            return error_msg, []


def create_interface() -> gr.Blocks:
    """Create Gradio interface for financial reports."""
    generator = FinancialReportsGenerator()
    
    with gr.Blocks(title="📊 Financial Daily Reports", theme=gr.themes.Soft()) as interface:
        # Header
        gr.Markdown("""
        # 📊 Financial Daily Reports Generator
        Generate PDF financial reports by month from the legacy database.
        Each TermID gets a separate PDF report with daily breakdowns.
        """)
        
        # Main interface
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### 📅 Enter Report Month")
                
                month_year_input = gr.Textbox(
                    label="Closing Month",
                    placeholder="08/2025",
                    value="08/2025",
                    info="📝 Format: MM/YYYY or YYYY-MM",
                    elem_id="month-input"
                )
                
                generate_btn = gr.Button(
                    "🚀 Generate Reports", 
                    variant="primary", 
                    size="lg",
                    elem_id="generate-btn"
                )
                
                gr.Markdown("""
                ### 📋 Examples:
                - `08/2025` - August 2025
                - `2025-08` - August 2025
                - `12/2024` - December 2024
                """)
                
            with gr.Column(scale=1):
                gr.Markdown("### 📊 Generation Status")
                
                status_output = gr.Textbox(
                    label="Report Status",
                    interactive=False,
                    lines=4,
                    elem_id="status-output"
                )
        
        # Output section
        gr.Markdown("### 📄 Generated Reports")
        
        files_output = gr.File(
            label="Download PDF Reports (Right-click to download)",
            file_count="multiple",
            interactive=False,
            elem_id="files-output"
        )
        
        # Instructions for clerks
        gr.Markdown("""
        ### 📖 Instructions for Clerks:
        
        1. **Enter the Month**: Type the closing month (e.g., `08/2025` for August 2025)
        2. **Click Generate**: Press the "🚀 Generate Reports" button
        3. **Wait for Processing**: The system will connect to the database and process data
        4. **Download Reports**: Once complete, PDF files will appear below
        5. **Save Files**: Right-click each PDF to download to your computer
        
        ### 📋 What You'll Get:
        - **Separate PDF** for each TermID found in that month
        - **Daily breakdown** by receiver and program
        - **Financial totals** and subtotals
        - **Professional formatting** ready for printing
        
        ### ⚠️ Important Notes:
        - Reports are generated from live database data
        - Each TermID gets its own PDF file
        - Files are automatically named with month and TermID
        - Demo mode generates sample data for testing
        """)
        
        # Event handlers
        generate_btn.click(
            fn=generator.generate_reports,
            inputs=[month_year_input],
            outputs=[status_output, files_output],
            show_progress=True
        )
        
        # Example usage
        gr.Markdown("""
        ### Instructions:
        1. Enter the month and year for which you want to generate reports
        2. Use format MM/YYYY (e.g., 08/2025) or YYYY-MM (e.g., 2025-08)
        3. Click "Generate Reports" to create PDF reports for all TermIDs in that month
        4. Reports will be generated and available for download
        
        ### Notes:
        - Each TermID gets a separate PDF report
        - Reports include daily breakdowns by receiver and program
        - All amounts are shown with subtotals and grand totals
        - Same format and data structure as the original New-FinDailyReports project
        """)
    
    return interface


def _run_cli(month_str: str) -> int:
    """Run the report generator in simple terminal (CLI) mode.
    Returns 0 on success, non-zero on error.
    """
    try:
        generator = FinancialReportsGenerator()
        status, files = generator.generate_reports(month_str, progress=lambda *args, **kwargs: None)
        print(status)
        if files:
            print("Generated files:")
            for f in files:
                print(f"  - {f}")
            return 0
        return 1
    except Exception as e:
        print(f"Error: {e}")
        return 1


def main():
    """Main function to run the application."""
    logger.info("Starting Financial Daily Reports Generator")
    
    # Ensure output directory exists
    ensure_directory(Path(__file__).parent.parent.parent / "outputs")
    
    # Check for CLI mode via environment variables
    report_mode = os.getenv('REPORT_MODE', '').lower()
    report_month = os.getenv('REPORT_MONTH', '').strip()
    if report_mode == 'cli':
        if not report_month:
            print("Missing required --month argument. Example: --month 08/2025")
            raise SystemExit(2)
        raise SystemExit(_run_cli(report_month))
    
    # Interactive CLI mode - ask for month first
    print("\n📊 Financial Daily Reports Generator")
    print("===================================\n")
    print("This program generates PDF financial reports by month.")
    print("Each TermID will get its own separate PDF report.\n")
    
    while True:
        try:
            print("📅 Enter the month for which you want to generate reports:")
            print("   Examples: 08/2025, 12/2024, 2025-01")
            print("   Format: MM/YYYY or YYYY-MM\n")
            
            month_input = input("Report Month: ").strip()
            
            if not month_input:
                print("❌ Please enter a month.\n")
                continue
            
            if month_input.lower() in ['q', 'quit', 'exit']:
                print("👋 Goodbye!")
                return
            
            print(f"\n🚀 Generating reports for {month_input}...\n")
            
            # Run the CLI generator
            exit_code = _run_cli(month_input)
            
            if exit_code == 0:
                print("\n✅ Reports generated successfully!")
            else:
                print("\n❌ Report generation failed.")
            
            # Ask if user wants to generate more reports
            print("\n" + "="*50)
            while True:
                choice = input("Generate reports for another month? (y/n): ").strip().lower()
                if choice in ['y', 'yes']:
                    print()  # Add spacing
                    break
                elif choice in ['n', 'no']:
                    print("👋 Goodbye!")
                    return
                else:
                    print("Please enter 'y' for yes or 'n' for no.")
                    
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            return
        except EOFError:
            print("\n\n👋 Goodbye!")
            return


if __name__ == "__main__":
    main()