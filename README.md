# Finance Central

A collection of financial tools and reporting applications for PUCSR (Pannasastra University of Cambodia - School of Rehabilitation), designed to access and process data from legacy MSSQL 2012 databases using pyodbc.

## Overview

Finance Central replaces and modernizes several existing financial reporting projects by providing a unified platform with web-based interfaces for staff to generate reports and perform financial operations.

## Programs

### Program 1: Financial Daily Reports
- **Purpose**: Generate PDF financial daily reports by month
- **Replaces**: New-FinDailyReports project
- **Interface**: Gradio web interface
- **Features**:
  - Interactive month/year selection
  - Generates separate PDF reports for each TermID
  - Daily breakdowns by receiver and program
  - Comprehensive subtotals and grand totals
  - Professional PDF formatting

### Future Programs
- Program 2: [To be implemented]
- Program 3: [To be implemented] 
- Program 4: [To be implemented]

## Technical Architecture

### Database Connection
- Uses `pyodbc` for MSSQL 2012 compatibility (Mac-friendly)
- Follows the same connection patterns as established in naga-monorepo-v2/backend/scripts/legacy_imports/sis_tools
- Configurable via environment variables
- Requires ODBC Driver 17 for SQL Server on Mac

### Project Structure
```
finance-central/
├── main.py                     # Program launcher/selector
├── shared/                     # Shared utilities
│   ├── database.py            # Database connection utilities (pyodbc)
│   └── utils.py               # Common utility functions
├── programs/                   # Individual programs
│   └── daily_reports/         # Program 1: Financial Daily Reports
│       ├── app.py            # Main application
│       └── __init__.py
├── templates/                  # Jinja2 templates
│   └── financial_report.html # Report template
├── outputs/                    # Generated files output
└── pyproject.toml             # Project configuration
```

## Installation

1. **Prerequisites**:
   - Python 3.11+
   - Access to MSSQL 2012 legacy database
   - ODBC Driver 17 for SQL Server
   - Required system packages for WeasyPrint (for PDF generation)

2. **Install system dependencies** (macOS):
   ```bash
   # For WeasyPrint PDF generation
   brew install cairo pango gdk-pixbuf libffi
   
   # For ODBC SQL Server connectivity
   brew install unixodbc
   
   # Install Microsoft ODBC Driver 17 for SQL Server
   # Download from: https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server
   # Or use:
   brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release
   brew update
   HOMEBREW_ACCEPT_EULA=Y brew install msodbcsql17 mssql-tools
   ```

3. **Install Python dependencies using uv**:
   ```bash
   cd /Volumes/Projects/key/finance-central
   uv sync  # Install dependencies from pyproject.toml
   ```

   Or to add new dependencies:
   ```bash
   uv add package_name
   ```

## Configuration

### Environment Setup (Office vs Home)

The system automatically configures different database connections:

- **Office Environment** (Default): `192.168.36.250:1433` (Internal network - for staff)
- **Home Environment**: `96.9.90.64:1500` (External IP - for remote access)

**Simple Usage with --jeff Parameter:**

```bash
# Office environment (default - no parameter needed)
uv run python main.py

# Jeff's home environment
uv run python main.py --jeff
```

**Manual Environment Variables (Optional):**

You can also set environment variables manually if needed:

```bash
# For OFFICE environment (default)
export FINANCE_ENVIRONMENT="office"
export LEGACY_DB_SERVER="192.168.36.250,1433"   

# For HOME environment  
export FINANCE_ENVIRONMENT="home"
export LEGACY_DB_SERVER="96.9.90.64,1500"       
```

For Mac users, ensure you have ODBC Driver 17 for SQL Server installed. You can test your ODBC connection with:

```bash
# List available ODBC drivers
odbcinst -q -d

# Test connection (replace with your actual connection details)
isql -v "DRIVER={ODBC Driver 17 for SQL Server};SERVER=96.9.90.64,1500;DATABASE=New_PUCDB;UID=sa;PWD=123456"
```

## Usage

### Interactive Mode (Recommended)
```bash
# Office environment (staff)
uv run python main.py

# Jeff's home environment
uv run python main.py --jeff
```

This launches an interactive menu where you can select which program to run.

### Direct Program Execution
```bash
# Office environment
uv run python main.py --program 1    

# Jeff's home environment
uv run python main.py --program 1 --jeff
```

### List Available Programs
```bash
uv run python main.py --list
```

## Program 1: Financial Daily Reports Usage

1. Run the program (via main.py or directly)
2. Access the Gradio web interface at http://localhost:7860
3. Enter the closing month in format MM/YYYY (e.g., "08/2025")
4. Click "Generate Reports"
5. Download the generated PDF files

### Report Features
- **Individual TermID Reports**: Separate PDF for each TermID found in the month
- **Daily Breakdown**: Transactions grouped by date
- **Receiver Analysis**: Subtotals by payment receiver (Dana, Sereiroth, etc.)
- **Program Analysis**: Subtotals by academic program (IEAP, MA, BA, etc.)
- **Financial Totals**: Net amounts, discounts, late fees
- **Professional Formatting**: Clean, printable PDF layout

## Database Schema Expectations

The system expects a `ReceiptHeaders` table with the following structure (following sis_tools pattern):

```sql
CREATE TABLE ReceiptHeaders (
    TermID VARCHAR(100),
    PmtDate DATETIME,
    Receiver INTEGER,
    Program INTEGER, 
    ID VARCHAR(50),
    name VARCHAR(120),
    Deleted INTEGER,
    ReceiptNo INTEGER,
    NetAmount DECIMAL(10,2),
    NetDiscount DECIMAL(10,2),
    LateFee DECIMAL(10,2)
    -- other columns...
);
```

## Troubleshooting

### Database Connection Issues
1. **Check environment configuration:**
   ```bash
   uv run python configure_environment.py
   ```

2. **Verify server connectivity:**
   ```bash
   # For office environment
   telnet 192.168.36.250 1433
   
   # For home environment  
   telnet 96.9.90.64 1500
   ```

3. **Test ODBC connection:**
   ```bash
   # Office environment
   isql -v "DRIVER={ODBC Driver 17 for SQL Server};SERVER=192.168.36.250,1433;DATABASE=New_PUCDB;UID=sa;PWD=123456"
   
   # Home environment
   isql -v "DRIVER={ODBC Driver 17 for SQL Server};SERVER=96.9.90.64,1500;DATABASE=New_PUCDB;UID=sa;PWD=123456"
   ```

4. Check credentials and database name
5. Ensure ODBC Driver 17 for SQL Server is installed on Mac
6. Review logs for specific error messages
7. Check that unixodbc is properly installed: `brew list unixodbc`

### PDF Generation Issues
1. Verify WeasyPrint system dependencies are installed
2. Check template file exists and is readable
3. Ensure output directory has write permissions

### No Data Found
1. Verify the month/year format is correct
2. Check if data exists in the database for that period
3. Confirm the `Deleted != 1` filter is appropriate

## Development

To add new programs:

1. Create a new directory under `programs/`
2. Implement the program with a `main()` function
3. Add entry to `PROGRAMS` dictionary in `main.py`
4. Follow the established patterns for database access and error handling

## Dependencies

- **gradio**: Web interface framework
- **pandas**: Data processing and analysis
- **pyodbc**: MSSQL database connectivity (Mac compatible)
- **jinja2**: Template engine for HTML generation
- **weasyprint**: HTML to PDF conversion
- **System dependencies**: ODBC Driver 17 for SQL Server, unixodbc

## License

Internal use only - PUCSR Finance Department