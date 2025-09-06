#!/usr/bin/env python3
"""
RL Database Initialization Script

This script initializes the reinforcement learning database schema and
creates the necessary tables for the RL system to operate.

Usage:
    python scripts/init_rl_db.py [--force] [--validate-only]

Options:
    --force         Force recreation of tables (drops existing)
    --validate-only Only validate schema without creating tables
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings
from app.core.logging import get_logger
from app.database.connection import database_manager
import asyncpg

logger = get_logger(__name__)


class RLDatabaseInitializer:
    """
    Handles RL database schema initialization and validation.
    """
    
    def __init__(self, force: bool = False, validate_only: bool = False):
        self.force = force
        self.validate_only = validate_only
        self.engine = None
        
    async def initialize(self):
        """Main initialization process"""
        try:
            logger.info("Starting RL database initialization")
            
            # Initialize database manager
            await database_manager.initialize()
            self.engine = database_manager.engine
            
            # Validate database connection
            await self._validate_connection()
            
            # Check existing schema
            existing_tables = await self._get_existing_tables()
            logger.info(f"Found {len(existing_tables)} existing tables")
            
            # Check RL tables
            rl_tables = await self._get_rl_tables()
            
            if self.validate_only:
                await self._validate_schema_only(rl_tables)
                return
            
            # Create or update RL schema
            await self._create_rl_schema(existing_tables, rl_tables)
            
            # Validate final schema
            await self._validate_final_schema()
            
            logger.info("RL database initialization completed successfully")
            
        except Exception as e:
            logger.error("RL database initialization failed", error=str(e))
            raise
        finally:
            if self.engine:
                await database_manager.close()
    
    async def _validate_connection(self):
        """Validate database connection"""
        try:
            async with database_manager.get_connection() as conn:
                result = await conn.fetchval("SELECT 1")
            logger.info("Database connection validated successfully")
        except Exception as e:
            logger.error("Database connection validation failed", error=str(e))
            raise
    
    async def _get_existing_tables(self) -> list:
        """Get list of existing tables"""
        try:
            async with database_manager.get_connection() as conn:
                result = await conn.fetch("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public'
                """)
                tables = [row['table_name'] for row in result]
                return tables
        except Exception as e:
            logger.error("Failed to get existing tables", error=str(e))
            raise
    
    async def _get_rl_tables(self) -> list:
        """Get list of RL-specific tables"""
        return [
            'rl_models',
            'rl_training_sessions', 
            'simple_rl_observations',
            'simple_rl_decisions',
            'feature_store',
            'rl_performance_metrics'
        ]
    
    async def _validate_schema_only(self, rl_tables: list):
        """Validate schema without making changes"""
        logger.info("Validating RL schema (read-only mode)")
        
        async with database_manager.get_connection() as conn:
            validation_results = {}
            
            for table in rl_tables:
                try:
                    # Check if table exists
                    result = await conn.fetchval(f"""
                        SELECT COUNT(*) FROM information_schema.tables 
                        WHERE table_name = '{table}' AND table_schema = 'public'
                    """)
                    exists = result > 0
                    
                    if exists:
                        # Validate table structure
                        result = await conn.fetch(f"""
                            SELECT column_name, data_type 
                            FROM information_schema.columns 
                            WHERE table_name = '{table}' AND table_schema = 'public'
                            ORDER BY ordinal_position
                        """)
                        columns = result
                        validation_results[table] = {
                            'exists': True,
                            'columns': len(columns),
                            'column_details': [(row['column_name'], row['data_type']) for row in columns]
                        }
                    else:
                        validation_results[table] = {'exists': False}
                        
                except Exception as e:
                    validation_results[table] = {'exists': False, 'error': str(e)}
        
        # Report validation results
        for table, result in validation_results.items():
            if result['exists']:
                logger.info(f"✓ Table '{table}' exists with {result['columns']} columns")
            else:
                logger.warning(f"✗ Table '{table}' does not exist")
                if 'error' in result:
                    logger.error(f"  Error: {result['error']}")
        
        # Summary
        existing_count = sum(1 for r in validation_results.values() if r['exists'])
        total_count = len(validation_results)
        logger.info(f"Schema validation complete: {existing_count}/{total_count} RL tables exist")
    
    async def _create_rl_schema(self, existing_tables: list, rl_tables: list):
        """Create or update RL schema"""
        logger.info("Creating/updating RL database schema")
        
        # Check which RL tables already exist
        existing_rl_tables = [table for table in rl_tables if table in existing_tables]
        missing_rl_tables = [table for table in rl_tables if table not in existing_tables]
        
        if existing_rl_tables and not self.force:
            logger.info(f"Found existing RL tables: {existing_rl_tables}")
            logger.info("Use --force flag to recreate existing tables")
            
            if missing_rl_tables:
                logger.info(f"Creating missing RL tables: {missing_rl_tables}")
                await self._create_missing_tables_only(missing_rl_tables)
        else:
            if self.force and existing_rl_tables:
                logger.warning(f"Force mode: dropping existing RL tables: {existing_rl_tables}")
                await self._drop_rl_tables(existing_rl_tables)
            
            # Read and execute the complete schema
            await self._execute_rl_schema()
    
    async def _create_missing_tables_only(self, missing_tables: list):
        """Create only the missing RL tables"""
        logger.info(f"Creating missing tables: {missing_tables}")
        
        # Read the full schema file
        schema_file = project_root / "app" / "database" / "rl_tables_simple.sql"
        
        if not schema_file.exists():
            # Fallback to main schema file
            schema_file = project_root / "app" / "database" / "schema.sql"
            
        if not schema_file.exists():
            raise FileNotFoundError(f"Schema file not found: {schema_file}")
        
        schema_content = schema_file.read_text()
        
        # Extract only the RL section if it's the main schema file
        if schema_file.name == "schema.sql":
            rl_section_start = "-- ====================================="
            rl_section_marker = "-- REINFORCEMENT LEARNING TABLES"
            
            if rl_section_marker in schema_content:
                rl_start = schema_content.find(rl_section_start)
                if rl_start != -1:
                    schema_content = schema_content[rl_start:]
        
        # Execute the RL schema
        async with database_manager.get_connection() as conn:
            try:
                await conn.execute(schema_content)
                logger.info("Missing RL tables created successfully")
            except Exception as e:
                logger.error("Failed to create missing RL tables", error=str(e))
                raise
    
    async def _drop_rl_tables(self, tables_to_drop: list):
        """Drop existing RL tables"""
        logger.warning(f"Dropping RL tables: {tables_to_drop}")
        
        async with database_manager.get_connection() as conn:
            for table in tables_to_drop:
                try:
                    await conn.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
                    logger.info(f"Dropped table: {table}")
                except Exception as e:
                    logger.error(f"Failed to drop table {table}", error=str(e))
                    # Continue with other tables
    
    async def _execute_rl_schema(self):
        """Execute the complete RL schema"""
        logger.info("Executing complete RL schema")
        
        # Try RL-specific schema first
        schema_file = project_root / "app" / "database" / "rl_tables_simple.sql"
        
        if not schema_file.exists():
            # Fallback to main schema file
            schema_file = project_root / "app" / "database" / "schema.sql"
            
        if not schema_file.exists():
            raise FileNotFoundError(f"Schema file not found: {schema_file}")
        
        schema_content = schema_file.read_text()
        
        # Extract only the RL section if it's the main schema file
        if schema_file.name == "schema.sql":
            rl_section_start = "-- ====================================="
            rl_section_marker = "-- REINFORCEMENT LEARNING TABLES"
            
            if rl_section_marker in schema_content:
                rl_start = schema_content.find(rl_section_start)
                if rl_start != -1:
                    schema_content = schema_content[rl_start:]
        
        async with database_manager.get_connection() as conn:
            try:
                await conn.execute(schema_content)
                logger.info("RL schema executed successfully")
            except Exception as e:
                logger.error("Failed to execute RL schema", error=str(e))
                raise
    
    async def _validate_final_schema(self):
        """Validate the final schema after creation"""
        logger.info("Validating final RL schema")
        
        rl_tables = await self._get_rl_tables()
        
        async with database_manager.get_connection() as conn:
            validation_success = True
            
            for table in rl_tables:
                try:
                    # Check table exists
                    result = await conn.fetchval(f"""
                        SELECT COUNT(*) FROM information_schema.tables 
                        WHERE table_name = '{table}' AND table_schema = 'public'
                    """)
                    exists = result > 0
                    
                    if exists:
                        # Test basic operations
                        await conn.fetchval(f"SELECT COUNT(*) FROM {table}")
                        logger.info(f"✓ Table '{table}' is accessible")
                    else:
                        logger.error(f"✗ Table '{table}' was not created")
                        validation_success = False
                        
                except Exception as e:
                    logger.error(f"✗ Table '{table}' validation failed", error=str(e))
                    validation_success = False
            
            # Test views
            views_to_test = ['rl_model_performance_view', 'recent_rl_decisions_view']
            for view in views_to_test:
                try:
                    await conn.fetchval(f"SELECT COUNT(*) FROM {view}")
                    logger.info(f"✓ View '{view}' is accessible")
                except Exception as e:
                    logger.warning(f"⚠ View '{view}' validation failed (may not exist)", error=str(e))
        
        if validation_success:
            logger.info("✓ Final schema validation completed successfully")
        else:
            logger.error("✗ Final schema validation failed")
            raise RuntimeError("Schema validation failed")
    
    async def get_schema_info(self) -> dict:
        """Get information about the current schema"""
        try:
            await database_manager.initialize()
            
            async with database_manager.get_connection() as conn:
                # Get table information
                result = await conn.fetch("""
                    SELECT 
                        t.table_name,
                        COUNT(c.column_name) as column_count
                    FROM information_schema.tables t
                    LEFT JOIN information_schema.columns c ON t.table_name = c.table_name
                    WHERE t.table_schema = 'public'
                    AND t.table_name LIKE '%rl_%'
                    GROUP BY t.table_name
                    ORDER BY t.table_name
                """)
                tables = {row['table_name']: row['column_count'] for row in result}
                
                # Get view information
                result = await conn.fetch("""
                    SELECT table_name 
                    FROM information_schema.views 
                    WHERE table_schema = 'public'
                    AND table_name LIKE '%rl_%'
                """)
                views = [row['table_name'] for row in result]
                
                await database_manager.close()
                
                return {
                    'tables': tables,
                    'views': views,
                    'total_tables': len(tables),
                    'total_views': len(views)
                }
        except Exception as e:
            logger.error("Failed to get schema info", error=str(e))
            return {'error': str(e)}


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Initialize RL database schema",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/init_rl_db.py                    # Create missing RL tables
  python scripts/init_rl_db.py --force            # Recreate all RL tables
  python scripts/init_rl_db.py --validate-only    # Only validate existing schema
        """
    )
    
    parser.add_argument(
        '--force', 
        action='store_true',
        help='Force recreation of existing RL tables (destructive operation)'
    )
    
    parser.add_argument(
        '--validate-only',
        action='store_true', 
        help='Only validate schema without making changes'
    )
    
    parser.add_argument(
        '--info',
        action='store_true',
        help='Show current RL schema information and exit'
    )
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.force and args.validate_only:
        print("Error: --force and --validate-only cannot be used together")
        sys.exit(1)
    
    try:
        initializer = RLDatabaseInitializer(
            force=args.force,
            validate_only=args.validate_only
        )
        
        if args.info:
            # Just show schema info
            schema_info = await initializer.get_schema_info()
            
            if 'error' in schema_info:
                print(f"Error getting schema info: {schema_info['error']}")
                sys.exit(1)
            
            print("\nRL Database Schema Information:")
            print(f"  Tables: {schema_info['total_tables']}")
            for table, columns in schema_info['tables'].items():
                print(f"    {table} ({columns} columns)")
            
            print(f"  Views: {schema_info['total_views']}")
            for view in schema_info['views']:
                print(f"    {view}")
        else:
            # Run initialization
            await initializer.initialize()
            print("\n✓ RL database initialization completed successfully!")
    
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())