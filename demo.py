#!/usr/bin/env python3
"""Finance Central Demo Script.

This script demonstrates the Finance Central system without requiring
a database connection by using generated sample data.
"""

import os
import sys
import subprocess
from pathlib import Path

def print_banner():
    """Print demo banner."""
    print("="*60)
    print("🎭 FINANCE CENTRAL - INTERACTIVE DEMO")
    print("="*60)
    print("This demo shows the Finance Central system with sample data.")
    print("No database connection required!")
    print("="*60)

def show_demo_menu():
    """Show demo options menu."""
    print("\n📋 Demo Options:")
    print("1. Show program list")
    print("2. Launch Financial Daily Reports (Demo Mode)")
    print("3. Show environment detection (Office vs Home)")
    print("4. Show command-line options")
    print("5. Exit demo")

def run_demo_command(cmd):
    """Run a demo command and show output."""
    print(f"\n🚀 Running: {' '.join(cmd)}")
    print("-" * 40)
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print("Errors:", result.stderr)
        print("-" * 40)
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        print("⏰ Command timed out")
        return False
    except Exception as e:
        print(f"❌ Error running command: {e}")
        return False

def demo_program_list():
    """Demo the program list functionality."""
    print("\n📋 Demonstrating program list...")
    run_demo_command(["uv", "run", "python", "main.py", "--demo", "--list"])

def demo_environment_detection():
    """Demo environment detection."""
    print("\n🏢 Office Environment (Default):")
    run_demo_command(["uv", "run", "python", "main.py", "--demo", "--list"])
    
    print("\n🏠 Jeff's Home Environment:")
    run_demo_command(["uv", "run", "python", "main.py", "--jeff", "--demo", "--list"])

def demo_command_options():
    """Show command-line options."""
    print("\n📖 Command-line options:")
    run_demo_command(["uv", "run", "python", "main.py", "--help"])

def launch_gradio_demo():
    """Launch the Gradio interface in demo mode."""
    print("\n🎭 Launching Financial Daily Reports in Demo Mode...")
    print("This will open a web browser with the Gradio interface.")
    print("You can generate sample PDF reports without a database!")
    print("Press Ctrl+C to stop the web server when done.")
    
    input("\n Press Enter to continue or Ctrl+C to cancel...")
    
    try:
        # Run in demo mode
        os.environ['DEMO_MODE'] = 'true'
        subprocess.run(["uv", "run", "python", "main.py", "--program", "1", "--demo"])
    except KeyboardInterrupt:
        print("\n👋 Demo stopped by user")

def main():
    """Main demo function."""
    print_banner()
    
    while True:
        show_demo_menu()
        
        try:
            choice = input("\nSelect option (1-5): ").strip()
            
            if choice == '1':
                demo_program_list()
            elif choice == '2':
                launch_gradio_demo()
            elif choice == '3':
                demo_environment_detection()
            elif choice == '4':
                demo_command_options()
            elif choice == '5':
                print("\n👋 Thank you for trying Finance Central!")
                break
            else:
                print("❌ Invalid option. Please choose 1-5.")
            
            if choice in ['1', '3', '4']:
                input("\nPress Enter to continue...")
                
        except KeyboardInterrupt:
            print("\n\n👋 Demo ended. Thank you!")
            break
        except EOFError:
            print("\n\n👋 Demo ended. Thank you!")
            break

if __name__ == "__main__":
    # Ensure we're in the right directory
    script_dir = Path(__file__).parent
    os.chdir(script_dir)
    
    main()