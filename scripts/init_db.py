#!/usr/bin/env python3
"""
Database initialization script for NIFTY 50 Trading System

This script initializes the PostgreSQL database with the required schema.
Run this before starting the application for the first time.

Usage:
    python scripts/init_db.py [--reset] [--method=sqlalchemy|sql]
    
Options:
    --reset: Drop all existing tables before creating new ones
    --method: Choose initialization method (default: sqlalchemy)
"""

import asyncio
import sys
import argparse
from pathlib import Path

# Add the app directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.database.connection import database_manager, Base
from app.database.migrations import migrator
from app.core.logging import setup_logging, get_logger
from app.core.config import settings

# Import all models to ensure they're registered with Base
from app.models.database import (
    CandleData, ConsolidationBox, Trade, 
    Indicator, TradingSignal, SystemEvent
)

# Setup logging
setup_logging()
logger = get_logger(__name__)

async def init_with_sqlalchemy(reset: bool = False):
    """Initialize database using SQLAlchemy create_all method"""
    try:
        logger.info("Initializing database with SQLAlchemy...")
        
        # Initialize database manager
        await database_manager.initialize()
        
        if reset:
            logger.warning("Dropping all existing tables...")
            async with database_manager.engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
            logger.info("All tables dropped")
        
        # Create all tables
        logger.info("Creating database tables...")
        async with database_manager.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        
        # Verify tables exist
        table_names = [
            'candles', 'consolidation_boxes', 'trades',
            'indicators', 'trading_signals', 'system_events'
        ]
        
        missing_tables = []
        async with database_manager.get_connection() as conn:
            for table_name in table_names:
                exists = await conn.fetchval(
                    """
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_schema = 'public' 
                        AND table_name = $1
                    )
                    """,
                    table_name
                )
                if not exists:
                    missing_tables.append(table_name)
        
        if missing_tables:
            raise Exception(f"Failed to create tables: {missing_tables}")
        
        # Get table counts
        counts = {}
        async with database_manager.get_connection() as conn:
            for table_name in table_names:
                count = await conn.fetchval(f"SELECT COUNT(*) FROM {table_name}")
                counts[table_name] = count
        
        logger.info("SQLAlchemy initialization completed successfully!")
        logger.info(f"Table counts: {counts}")
        
        return counts
        
    except Exception as e:
        logger.error("SQLAlchemy initialization failed", error=str(e))
        raise

async def init_with_sql_schema(reset: bool = False):
    """Initialize database using schema.sql file"""
    try:
        logger.info("Initializing database with SQL schema...")
        
        if reset:
            await migrator.reset_database()
        else:
            await migrator.initialize_database()
        
        # Get table counts for verification
        table_counts = await migrator.get_table_counts()
        
        logger.info("SQL schema initialization completed successfully!")
        logger.info(f"Table counts: {table_counts}")
        
        return table_counts
        
    except Exception as e:
        logger.error("SQL schema initialization failed", error=str(e))
        raise

async def test_database_connection():
    """Test the database connection"""
    try:
        logger.info("Testing database connection...")
        
        success = await database_manager.test_connection()
        if success:
            logger.info("✅ Database connection test successful")
            return True
        else:
            logger.error("❌ Database connection test failed")
            return False
            
    except Exception as e:
        logger.error("Database connection test failed", error=str(e))
        return False

async def show_database_info():
    """Show database information"""
    try:
        async with database_manager.get_connection() as conn:
            # Get PostgreSQL version
            version = await conn.fetchval("SELECT version()")
            
            # Get database size
            db_size = await conn.fetchval(
                "SELECT pg_size_pretty(pg_database_size($1))",
                settings.DATABASE_NAME
            )
            
            # Get table information
            tables_info = await conn.fetch(
                """
                SELECT 
                    schemaname,
                    tablename,
                    tableowner,
                    tablespace
                FROM pg_tables 
                WHERE schemaname = 'public'
                ORDER BY tablename
                """
            )
            
            print("\n" + "="*50)
            print("DATABASE INFORMATION")
            print("="*50)
            print(f"Database: {settings.DATABASE_NAME}")
            print(f"Host: {settings.DATABASE_HOST}:{settings.DATABASE_PORT}")
            print(f"User: {settings.DATABASE_USER}")
            print(f"Size: {db_size}")
            print(f"PostgreSQL Version: {version.split()[1]}")
            
            print("\nTABLES:")
            for table in tables_info:
                print(f"  - {table['tablename']} (owner: {table['tableowner']})")
            
            print("="*50)
            
    except Exception as e:
        logger.error("Failed to get database info", error=str(e))

async def main():
    """Main initialization function"""
    parser = argparse.ArgumentParser(description='Initialize NIFTY 50 Trading System Database')
    parser.add_argument('--reset', action='store_true', 
                       help='Drop all existing tables before creating new ones')
    parser.add_argument('--method', choices=['sqlalchemy', 'sql'], 
                       default='sqlalchemy',
                       help='Choose initialization method (default: sqlalchemy)')
    parser.add_argument('--test-only', action='store_true',
                       help='Only test database connection without initializing')
    parser.add_argument('--info', action='store_true',
                       help='Show database information')
    
    args = parser.parse_args()
    
    try:
        print("🚀 NIFTY 50 Trading System - Database Initialization")
        print("="*55)
        
        # Test connection first
        if not await test_database_connection():
            print("❌ Cannot connect to database. Please check your configuration.")
            sys.exit(1)
        
        if args.info:
            await show_database_info()
            return
        
        if args.test_only:
            print("✅ Database connection test completed successfully!")
            return
        
        # Show configuration
        print(f"Database: {settings.DATABASE_NAME}")
        print(f"Method: {args.method}")
        print(f"Reset: {'Yes' if args.reset else 'No'}")
        print("-" * 55)
        
        # Initialize database
        if args.method == 'sqlalchemy':
            table_counts = await init_with_sqlalchemy(reset=args.reset)
        else:
            table_counts = await init_with_sql_schema(reset=args.reset)
        
        # Display results
        print("\n✅ Database initialization completed successfully!")
        print("\n📊 TABLE SUMMARY:")
        print("-" * 30)
        for table, count in table_counts.items():
            print(f"{table:<20}: {count:>8} records")
        
        print("\n🎯 NEXT STEPS:")
        print("1. Start the application: python -m app.main")
        print("2. Access web interface: http://localhost:8000")
        print("3. Configure Zerodha credentials in .env file")
        print("4. Test the OAuth flow in the System tab")
        
    except Exception as e:
        logger.error("Database initialization failed", error=str(e))
        print(f"❌ Database initialization failed: {str(e)}")
        sys.exit(1)
    
    finally:
        # Close database connections
        await database_manager.close()

if __name__ == "__main__":
    asyncio.run(main())