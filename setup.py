#!/usr/bin/env python3
"""
NIFTY 50 Trading System Setup Script
Automates the initial setup and configuration of the trading system
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def print_banner():
    """Print welcome banner"""
    print("=" * 70)
    print("🚀 NIFTY 50 ALGORITHMIC TRADING SYSTEM SETUP")
    print("=" * 70)
    print("This script will help you set up the trading system")
    print("Please ensure you have Python 3.8+ and PostgreSQL installed")
    print("-" * 70)

def check_requirements():
    """Check system requirements"""
    print("\n📋 Checking System Requirements...")
    
    # Check Python version
    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ required. Current version:", sys.version)
        sys.exit(1)
    else:
        print("✅ Python version:", sys.version.split()[0])
    
    # Check if PostgreSQL is available
    try:
        subprocess.run(["psql", "--version"], capture_output=True, check=True)
        print("✅ PostgreSQL is available")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("⚠️  PostgreSQL not found. Please install PostgreSQL 12+")
    
    # Check if git is available
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
        print("✅ Git is available")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("⚠️  Git not found. Install git for version control")

def setup_virtual_environment():
    """Create and activate virtual environment"""
    print("\n🐍 Setting up Virtual Environment...")
    
    venv_path = Path("venv")
    if venv_path.exists():
        print("✅ Virtual environment already exists")
        return
    
    try:
        subprocess.run([sys.executable, "-m", "venv", "venv"], check=True)
        print("✅ Virtual environment created successfully")
        
        # Provide activation instructions
        if os.name == 'nt':  # Windows
            activate_cmd = r"venv\Scripts\activate"
        else:  # Linux/macOS
            activate_cmd = "source venv/bin/activate"
        
        print(f"📝 To activate: {activate_cmd}")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to create virtual environment: {e}")
        sys.exit(1)

def install_dependencies():
    """Install Python dependencies"""
    print("\n📦 Installing Dependencies...")
    
    if not Path("requirements.txt").exists():
        print("❌ requirements.txt not found")
        return
    
    try:
        # Use pip from virtual environment if available
        if os.name == 'nt':  # Windows
            pip_cmd = r"venv\Scripts\pip"
        else:  # Linux/macOS
            pip_cmd = "venv/bin/pip"
        
        if not Path(pip_cmd).exists():
            pip_cmd = "pip"  # Fallback to system pip
        
        subprocess.run([pip_cmd, "install", "-r", "requirements.txt"], check=True)
        print("✅ Dependencies installed successfully")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        print("💡 Try: pip install -r requirements.txt")

def setup_environment_file():
    """Set up environment configuration"""
    print("\n⚙️  Setting up Environment Configuration...")
    
    env_file = Path(".env")
    env_example = Path(".env.example")
    
    if env_file.exists():
        print("✅ .env file already exists")
        return
    
    if env_example.exists():
        shutil.copy(env_example, env_file)
        print("✅ Created .env file from template")
        print("📝 Please edit .env file with your configuration")
        print("   Required: Database settings, Zerodha API credentials")
    else:
        print("⚠️  .env.example not found. Create .env manually")

def setup_database():
    """Set up PostgreSQL database"""
    print("\n🗄️  Database Setup...")
    
    db_name = input("Enter database name (default: nifty_trading): ").strip() or "nifty_trading"
    
    try:
        # Check if database exists
        result = subprocess.run(
            ["psql", "-lqt"], 
            capture_output=True, 
            text=True
        )
        
        if db_name in result.stdout:
            print(f"✅ Database '{db_name}' already exists")
        else:
            # Create database
            subprocess.run(["createdb", db_name], check=True)
            print(f"✅ Database '{db_name}' created successfully")
            
    except subprocess.CalledProcessError as e:
        print(f"❌ Database setup failed: {e}")
        print("💡 Please create database manually:")
        print(f"   createdb {db_name}")

def initialize_database():
    """Initialize database with tables"""
    print("\n🔧 Initializing Database Schema...")
    
    init_script = Path("scripts/init_db.py")
    if not init_script.exists():
        print("⚠️  Database initialization script not found")
        return
    
    try:
        if os.name == 'nt':  # Windows
            python_cmd = r"venv\Scripts\python"
        else:  # Linux/macOS
            python_cmd = "venv/bin/python"
        
        if not Path(python_cmd).exists():
            python_cmd = "python"  # Fallback to system python
        
        subprocess.run([python_cmd, str(init_script)], check=True)
        print("✅ Database schema initialized")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Database initialization failed: {e}")
        print("💡 Try: python scripts/init_db.py")

def run_tests():
    """Run basic tests to verify setup"""
    print("\n🧪 Running Basic Tests...")
    
    try:
        if os.name == 'nt':  # Windows
            python_cmd = r"venv\Scripts\python"
        else:  # Linux/macOS
            python_cmd = "venv/bin/python"
        
        if not Path(python_cmd).exists():
            python_cmd = "python"  # Fallback to system python
        
        # Test imports
        test_script = """
try:
    from app.core.config import settings
    from app.strategies.consolidation_breakout import consolidation_breakout_strategy
    print("✅ Core modules import successfully")
except ImportError as e:
    print(f"❌ Import error: {e}")
"""
        
        result = subprocess.run(
            [python_cmd, "-c", test_script],
            capture_output=True,
            text=True
        )
        
        print(result.stdout.strip() if result.stdout else result.stderr.strip())
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Test failed: {e}")

def print_next_steps():
    """Print next steps for user"""
    print("\n" + "=" * 70)
    print("🎉 SETUP COMPLETED!")
    print("=" * 70)
    print("📝 Next Steps:")
    print()
    print("1. 📝 Configure your settings:")
    print("   • Edit .env file with your Zerodha API credentials")
    print("   • Update database connection settings")
    print("   • Adjust trading parameters as needed")
    print()
    print("2. 🚀 Start the application:")
    if os.name == 'nt':  # Windows
        print("   • Activate environment: venv\\Scripts\\activate")
    else:  # Linux/macOS
        print("   • Activate environment: source venv/bin/activate")
    print("   • Start server: python -m app.main")
    print()
    print("3. 🌐 Access the system:")
    print("   • Web Dashboard: http://localhost:8000")
    print("   • API Documentation: http://localhost:8000/docs")
    print()
    print("4. 📊 Monitor your trading:")
    print("   • Check strategy status via web interface")
    print("   • Review logs for system health")
    print("   • Monitor active trades and signals")
    print()
    print("⚠️  IMPORTANT:")
    print("   • Test in paper trading mode first")
    print("   • Verify all configurations before live trading")
    print("   • Monitor system performance regularly")
    print()
    print("🔗 Resources:")
    print("   • Documentation: README.md")
    print("   • API Docs: http://localhost:8000/docs")
    print("   • GitHub: https://github.com/himanshusdeshmukh2106/algo")
    print()
    print("Happy Trading! 📈💰")
    print("=" * 70)

def main():
    """Main setup function"""
    try:
        print_banner()
        
        # Run setup steps
        check_requirements()
        setup_virtual_environment()
        install_dependencies()
        setup_environment_file()
        setup_database()
        initialize_database()
        run_tests()
        
        print_next_steps()
        
    except KeyboardInterrupt:
        print("\n\n❌ Setup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Setup failed with error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()