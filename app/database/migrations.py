"""
Database migration utilities for the NIFTY 50 Trading System

This module handles database schema creation, migrations, and initialization.
"""

import asyncio
from pathlib import Path
from typing import List
import asyncpg

from app.core.config import settings
from app.core.logging import get_logger
from app.database.connection import database_manager

logger = get_logger(__name__)

class DatabaseMigrator:
    """Handles database migrations and schema management"""
    
    def __init__(self):
        self.schema_file = Path(__file__).parent / "schema.sql"
    
    async def create_database_if_not_exists(self):
        """Create the database if it doesn't exist"""
        try:
            # Connect to postgres database to create our target database
            postgres_url = settings.DATABASE_URL.replace(
                f"/{settings.DATABASE_NAME}", "/postgres"
            ).replace("+asyncpg", "")
            
            conn = await asyncpg.connect(postgres_url)
            
            # Check if database exists
            db_exists = await conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1",
                settings.DATABASE_NAME
            )
            
            if not db_exists:
                # Create database
                await conn.execute(f'CREATE DATABASE "{settings.DATABASE_NAME}"')
                logger.info(f"Created database: {settings.DATABASE_NAME}")
            else:
                logger.info(f"Database {settings.DATABASE_NAME} already exists")
            
            await conn.close()
            
        except Exception as e:
            logger.error("Failed to create database", error=str(e))
            raise
    
    async def run_schema_migration(self):
        """Run the schema migration from SQL file"""
        try:
            if not self.schema_file.exists():
                raise FileNotFoundError(f"Schema file not found: {self.schema_file}")
            
            # Read schema SQL
            schema_sql = self.schema_file.read_text()
            
            # Execute schema creation
            async with database_manager.get_connection() as conn:
                await conn.execute(schema_sql)
            
            logger.info("Database schema migration completed successfully")
            
        except Exception as e:
            logger.error("Schema migration failed", error=str(e))
            raise
    
    async def verify_schema(self) -> bool:
        """Verify that all required tables exist"""
        required_tables = [
            'candles',
            'consolidation_boxes', 
            'trades',
            'indicators',
            'trading_signals',
            'system_events'
        ]
        
        try:
            async with database_manager.get_connection() as conn:
                for table in required_tables:
                    exists = await conn.fetchval(
                        """
                        SELECT EXISTS (
                            SELECT FROM information_schema.tables 
                            WHERE table_schema = 'public' 
                            AND table_name = $1
                        )
                        """,
                        table
                    )
                    
                    if not exists:
                        logger.error(f"Required table missing: {table}")
                        return False
                
                logger.info("All required tables verified successfully")
                return True
                
        except Exception as e:
            logger.error("Schema verification failed", error=str(e))
            return False
    
    async def get_table_counts(self) -> dict:
        """Get record counts for all tables"""
        tables = [
            'candles', 'consolidation_boxes', 'trades', 
            'indicators', 'trading_signals', 'system_events'
        ]
        
        counts = {}
        
        try:
            async with database_manager.get_connection() as conn:
                for table in tables:
                    count = await conn.fetchval(f"SELECT COUNT(*) FROM {table}")
                    counts[table] = count
            
            return counts
            
        except Exception as e:
            logger.error("Failed to get table counts", error=str(e))
            return {}
    
    async def initialize_database(self):
        """Complete database initialization process"""
        try:
            logger.info("Starting database initialization...")
            
            # Step 1: Create database if needed
            await self.create_database_if_not_exists()
            
            # Step 2: Initialize connection manager
            await database_manager.initialize()
            
            # Step 3: Run schema migration
            await self.run_schema_migration()
            
            # Step 4: Verify schema
            if not await self.verify_schema():
                raise Exception("Schema verification failed")
            
            # Step 5: Log table counts
            counts = await self.get_table_counts()
            logger.info("Database initialization completed", table_counts=counts)
            
            return True
            
        except Exception as e:
            logger.error("Database initialization failed", error=str(e))
            raise
    
    async def reset_database(self):
        """Reset database by dropping and recreating all tables"""
        try:
            logger.warning("Resetting database - all data will be lost!")
            
            drop_tables_sql = """
            DROP TABLE IF EXISTS system_events CASCADE;
            DROP TABLE IF EXISTS trading_signals CASCADE;
            DROP TABLE IF EXISTS indicators CASCADE;
            DROP TABLE IF EXISTS trades CASCADE;
            DROP TABLE IF EXISTS consolidation_boxes CASCADE;
            DROP TABLE IF EXISTS candles CASCADE;
            DROP VIEW IF EXISTS active_trades_view CASCADE;
            DROP VIEW IF EXISTS daily_trading_stats CASCADE;
            DROP FUNCTION IF EXISTS update_updated_at_column() CASCADE;
            """
            
            async with database_manager.get_connection() as conn:
                await conn.execute(drop_tables_sql)
            
            logger.info("All tables dropped successfully")
            
            # Recreate schema
            await self.run_schema_migration()
            
            logger.info("Database reset completed")
            
        except Exception as e:
            logger.error("Database reset failed", error=str(e))
            raise

# Global migrator instance
migrator = DatabaseMigrator()

async def init_database():
    """Initialize database - convenience function"""
    await migrator.initialize_database()

async def reset_database():
    """Reset database - convenience function"""
    await migrator.reset_database()

if __name__ == "__main__":
    # Run database initialization
    asyncio.run(init_database())