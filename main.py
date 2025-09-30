#!/usr/bin/env python3
"""Finance Central - Main Program Launcher.

A collection of financial tools and reports for PUCSR,
accessing legacy MSSQL 2012 databases.
"""

import os
import sys
import argparse
from pathlib import Path
from typing import Dict, Callable

# Add shared modules to path
sys.path.append(str(Path(__file__).parent))

from shared.utils import setup_logging

# Setup logging
logger = setup_logging(__name__)

# Available programs
PROGRAMS = {
    "1": {
        "name": "Financial Daily Reports", 
        "description": "Generate PDF financial reports by month from legacy database",
        "module": "programs.daily_reports.app",
        "function": "main"
    },
    "2": {
        "name": "Add Students to Blacklist",
        "description": "⚠️ Add debt markers ($$ prefix/suffix) to student names for non-payment",
        "module": "programs.database_updates.app", 
        "function": "main"
    },
    "3": {
        "name": "Release Students from Blacklist",
        "description": "✅ Remove debt markers and unblock students who have paid their debts",
        "module": "programs.student_release.app",
        "function": "main"
    },
    "4": {
        "name": "Blacklist Report",
        "description": "📋 Simple report showing all students with debt markers ($$ prefix/suffix)",
        "module": "programs.blacklist_report.app",
        "function": "main"
    },
}


def show_program_menu():
    """Display available programs menu."""
    print("\n" + "="*60)
    print("🏦 FINANCE CENTRAL - Program Selector")
    print("="*60)
    print("Available Programs:")
    print()
    
    for key, program in PROGRAMS.items():
        print(f"  {key}. {program['name']}")
        print(f"     {program['description']}")
        print()
    
    print("  q. Quit")
    print("="*60)


def run_program(program_key: str) -> bool:
    """Run the selected program.
    
    Args:
        program_key: Key of program to run
        
    Returns:
        True if program ran successfully, False otherwise
    """
    if program_key not in PROGRAMS:
        print(f"❌ Invalid program selection: {program_key}")
        return False
    
    program = PROGRAMS[program_key]
    
    try:
        print(f"\n🚀 Starting {program['name']}...")
        
        # Dynamic import and execution
        module_path = program["module"]
        function_name = program["function"]
        
        # Import the module
        module = __import__(module_path, fromlist=[function_name])
        
        # Get the function
        func = getattr(module, function_name)
        
        # Execute the program
        func()
        
        return True
        
    except ImportError as e:
        logger.error(f"Failed to import program module {module_path}: {e}")
        print(f"❌ Failed to load program: {e}")
        return False
    except AttributeError as e:
        logger.error(f"Function {function_name} not found in module {module_path}: {e}")
        print(f"❌ Program function not found: {e}")
        return False
    except Exception as e:
        logger.error(f"Error running program {program_key}: {e}")
        print(f"❌ Program error: {e}")
        return False


def interactive_mode():
    """Run in interactive mode with menu selection."""
    while True:
        show_program_menu()
        
        try:
            choice = input("Select a program (1-4, q to quit): ").strip().lower()
            
            if choice == 'q' or choice == 'quit':
                print("\n👋 Goodbye!")
                break
            
            if choice in PROGRAMS:
                success = run_program(choice)
                if success:
                    print(f"\n✅ Program completed successfully!")
                else:
                    print(f"\n❌ Program failed to run.")
                
                input("\nPress Enter to continue...")
            else:
                print(f"\n❌ Invalid selection: {choice}")
                input("Press Enter to continue...")
                
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except EOFError:
            print("\n\n👋 Goodbye!")
            break


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Finance Central - Financial Tools Collection",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                              # Interactive menu
  %(prog)s --list                       # List all programs
  %(prog)s --program 1 --month 08/2025  # Generate August 2025 reports (CLI mode)
  %(prog)s --program 4                  # Run blacklist report
  %(prog)s --jeff                       # Home environment
  %(prog)s --demo                       # Demo mode for testing
        """
    )
    
    parser.add_argument(
        "--program",
        "-p",
        choices=list(PROGRAMS.keys()),
        help="Run a specific program directly"
    )
    
    parser.add_argument(
        "--list",
        "-l",
        action="store_true",
        help="List all available programs and exit"
    )
    
    parser.add_argument(
        "--jeff",
        action="store_true",
        help="Use Jeff's home environment (external IP). Default is office environment (internal IP)"
    )
    
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run in demo mode with generated sample data (no database connection required)"
    )

    parser.add_argument(
        "--month",
        type=str,
        help="For Program 1 (Daily Reports): month to run, format MM/YYYY or YYYY-MM (e.g., 08/2025)"
    )
    
    args = parser.parse_args()
    
    # Set up environment based on --jeff parameter
    if args.jeff:
        # Jeff's home environment - external IP
        os.environ['FINANCE_ENVIRONMENT'] = 'home'
        os.environ['LEGACY_DB_SERVER'] = '96.9.90.64,1500'
        print("🏠 Using Jeff's HOME environment (96.9.90.64:1500)")
    else:
        # Office environment - internal IP
        os.environ['FINANCE_ENVIRONMENT'] = 'office' 
        os.environ['LEGACY_DB_SERVER'] = '192.168.36.250,1433'
        print("🏢 Using OFFICE environment (192.168.36.250:1433)")
    
    # Set demo mode if requested
    if args.demo:
        os.environ['DEMO_MODE'] = 'true'
        print("🎭 Running in DEMO MODE (no database connection required)")
    
    # Set common database settings
    os.environ.setdefault('LEGACY_DB_NAME', 'New_PUCDB')
    os.environ.setdefault('LEGACY_DB_USER', 'sa')
    os.environ.setdefault('LEGACY_DB_PASSWORD', '123456')
    
    # Handle list option
    if args.list:
        show_program_menu()
        return
    
    # Handle direct program execution
    if args.program:
        # Special handling for Program 1 CLI month input
        if args.program == "1" and args.month:
            # Pass CLI mode flags via environment so the module can read them
            os.environ['REPORT_MODE'] = 'cli'
            os.environ['REPORT_MONTH'] = args.month
        success = run_program(args.program)
        sys.exit(0 if success else 1)
    
    # Default to interactive mode
    interactive_mode()


if __name__ == "__main__":
    main()